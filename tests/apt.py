"""What APT itself does with each file that aptlint refuses, and with some that it takes.

Each case is a small repository with one real .deb, read by apt-get in a container of Debian without a network:
  APTLINT=path/to/aptlint python3 -B tests/apt.py [IMAGE]          prints a table
It fails if APT goes wrong with one that aptlint takes. The package needs `needed`, which is not there. So
to ask for it is the right answer, and to go on without it means that the dependency was lost.
"""
import gzip
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

from cases import cases, more

RUN = r"""
set -u
mkdir -p /tmp/a/lists/partial /tmp/a/cache/archives/partial /tmp/a/state
for case in /repo/*/; do
    echo "deb [trusted=yes] file:$case ./" > /tmp/a/sources
    rm -rf /tmp/a/lists/* /tmp/a/cache/*; mkdir -p /tmp/a/lists/partial /tmp/a/cache/archives/partial
    apt="apt-get -qq -o Dir::Etc::SourceList=/tmp/a/sources -o Dir::Etc::SourceParts=/dev/null -o Dir::State::Lists=/tmp/a/lists
         -o Dir::Cache=/tmp/a/cache -o APT::Sandbox::User=root -o APT::Architecture=amd64 -o APT::Install-Recommends=false"
    cd /tmp/a/cache
    $apt update > /tmp/u 2>&1; update=$?
    ${apt/-qq/-q} install --simulate example > /tmp/i 2>&1; install=$?
    $apt download example > /tmp/d 2>&1; download=$?
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(cat "$case/title")" $update $install $(grep -c 'Depends:* needed' /tmp/i) $download \
        "$(grep -h '^E:' /tmp/u /tmp/d | tail -n 1 | sed "s#file:$case##" | cut -c4-120)"
done
"""


CONTROL = (b"Package: example\nVersion: 1.0\nArchitecture: amd64\nMaintainer: Example <example@example.org>\n"
           b"Depends: needed\nDescription: sample\n")


def deb(control):
    """A .deb with this control file and nothing else. dpkg-deb would refuse to build most broken ones."""
    def packed(files):
        out = io.BytesIO()
        with tarfile.open(fileobj=out, mode="w", format=tarfile.GNU_FORMAT) as tar:
            for name, data in files:
                item = tarfile.TarInfo(name)
                item.size = len(data)
                tar.addfile(item, io.BytesIO(data))
        return gzip.compress(out.getvalue(), mtime=0)

    members = [(b"debian-binary", b"2.0\n"), (b"control.tar.gz", packed([("./control", control)])),
               (b"data.tar.gz", packed([]))]
    out = b"!<arch>\n"
    for name, data in members:
        out += b"%-16s%-12d%-6d%-6d%-8s%-10d`\n" % (name, 0, 0, 0, b"100644", len(data)) + data + b"\n" * (len(data) % 2)
    return out


def refuses(program, index, cwd=None):
    """Only status 1 is evidence that aptlint found a fault."""
    run = subprocess.run([program, index], cwd=cwd, capture_output=True, timeout=30)
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{program} {index} exited {run.returncode}: {run.stderr!r}")
    return run.returncode == 1


def main():
    image = sys.argv[1] if len(sys.argv) > 1 else "debian:trixie-slim"
    package = deb(CONTROL)
    digest = hashlib.sha256(package).hexdigest().encode()

    def real(index):
        # The cases have made-up numbers. APT compares them with the .deb.
        index = index.replace(b"pool/example", b"example").replace(b"a" * 64, digest).replace(b"A" * 64, digest.upper())
        index = index.replace(b"a" * 63, digest[:63]).replace(b"b" * 32, hashlib.md5(package).hexdigest().encode())
        return index.replace(b" 17", b" %d" % len(package)).replace(b" 017", b" 0%d" % len(package))

    verdicts = {}
    with tempfile.TemporaryDirectory() as folder:
        for number, (title, index) in enumerate([(title, index) for title, index, _ in cases()] + list(more())):
            case = Path(folder) / f"{number:02}"
            case.mkdir()
            (case / "title").write_text(title)
            (case / "Packages").write_bytes(real(index))
            program = os.environ.get("APTLINT", "bazel-bin/cli/cli")
            verdicts[title] = refuses(program, case / "Packages")
            if title == "untouched" and verdicts[title]:
                sys.exit("aptlint refused the unchanged package")
            (case / "example.deb").write_bytes(package)
            (case / "example 1.deb").write_bytes(package)
        Path(folder).chmod(0o755)
        run = subprocess.run(["docker", "run", "--rm", "--network=none", "--volume", f"{folder}:/repo:ro", image, "bash", "-c", RUN],
                             stdout=subprocess.PIPE, text=True, errors="replace", timeout=600, check=True)
    compare(verdicts, run.stdout)


def compare(verdicts, results):
    print("| Change | aptlint | apt-get update | install | download | What APT says |\n|---|---|---|---|---|---|")
    wrong = []
    for line in results.splitlines():
        title, update, install, needed, download, words = line.split("\t")
        refused = verdicts.pop(title)
        asks = install == "100" and int(needed) > 0
        installs = "asks for `needed`" if asks else "fails" if install != "0" else "**goes on without `needed`**"
        print(f"| {title} | {'refuses' if refused else 'takes'} | {'ok' if update == '0' else 'fails'} | {installs} "
              f"| {'ok' if download == '0' else 'fails'} | {words} |")
        expected = install == "0" if title == "empty Depends" else asks
        if not refused and not (expected and update == download == "0"):
            wrong.append(title)
    if verdicts:
        sys.exit(f"missing APT results for {list(verdicts)}")
    if wrong:
        sys.exit(f"aptlint takes what APT can't read: {wrong}")


if __name__ == "__main__":
    main()
