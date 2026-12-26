"""What APT itself does with each file that stanza refuses, and with some that it takes.

Each case is a small repository with one real .deb, read by apt-get in a container of Debian without a network:
  python3 -B tests/apt.py [IMAGE]          prints a table
The package needs `needed`, which is not there. So "refuses to install" is the right answer, and "installs" means that the
dependency was lost.
"""
import gzip
import hashlib
import io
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
    $apt install --simulate example > /tmp/i 2>&1; install=$?
    $apt download example > /tmp/d 2>&1; download=$?
    printf '%s\t%s\t%s\t%s\t%s\n' "$(cat "$case/title")" $update $install $download \
        "$(cat /tmp/u /tmp/i /tmp/d | grep -E '^[EW]:|Depends:' | grep -v Symlinking | head -n 2 | tr '\n\t' '  ' | cut -c1-230)"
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


def main():
    image = sys.argv[1] if len(sys.argv) > 1 else "debian:trixie-slim"
    package = deb(CONTROL)
    digest = hashlib.sha256(package).hexdigest().encode()

    def real(index):
        # The cases have made-up numbers. APT compares them with the .deb.
        index = index.replace(b"pool/example", b"example").replace(b"a" * 64, digest).replace(b"A" * 64, digest.upper())
        index = index.replace(b"a" * 63, digest[:63])
        return index.replace(b" 17", b" %d" % len(package)).replace(b" 017", b" 0%d" % len(package))

    with tempfile.TemporaryDirectory() as folder:
        for number, (title, index) in enumerate([(title, index) for title, index, _ in cases()] + list(more())):
            case = Path(folder) / f"{number:02}"
            case.mkdir()
            (case / "title").write_text(title)
            (case / "Packages").write_bytes(real(index))
            (case / "example.deb").write_bytes(package)
            (case / "example 1.deb").write_bytes(package)
        Path(folder).chmod(0o755)
        run = subprocess.run(["docker", "run", "--rm", "--network=none", "--volume", f"{folder}:/repo:ro", image, "bash", "-c", RUN],
                             stdout=subprocess.PIPE, text=True, errors="replace", timeout=600, check=True)
    print("| Change | apt-get update | install | download | First words of APT |\n|---|---|---|---|---|")
    for line in run.stdout.splitlines():
        title, update, install, download, words = line.split("\t")
        installs = "installs without `needed`" if install == "0" else "refuses" if "Depends:" in words or "needed" in words else "fails"
        print(f"| {title} | {'ok' if update == '0' else 'fails'} | {installs} | {'ok' if download == '0' else 'fails'} | {words} |")


if __name__ == "__main__":
    main()
