"""Runs the script that README.md shows, on made-up packages, and compares the output. Needs apt-ftparchive (apt-utils).

  APTLINT=path/to/aptlint python3 -B tests/readme.py
In place of gpg it puts a program that only copies, so no key is needed.
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from apt import deb

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = Path(os.environ.get("APTLINT", ROOT / "bazel-bin/cli/cli")).resolve()
HEAD = "Package: {}\nVersion: 2.1\nArchitecture: amd64\nMaintainer: Example <example@example.org>\nSection: utils\nPriority: optional\n"
BAD = HEAD.format("backup-tool") + "Description: Copies files to another computer\nIt keeps old versions.\nDepends: rsync, openssh-client\n"
GOOD = BAD.replace("\nIt keeps", "\n It keeps")
OTHER = HEAD.format("other-tool") + "Depends: rsync\nDescription: Another one\n"


def block(readme, name):
    return re.search(rf"<!-- {name} -->\n```\w+\n(.*?)```\n", readme, re.DOTALL)[1]


def check_depends(program):
    for data, expected in [
        (b"Package: aa\nDepends: dd\n\n\nDepends: cc\nPackage: bb", b"aa needs dd\nbb needs cc\n"),
        (b"Package: aa\n\nDepends: cc\n", b"line 3 has Depends but no Package\n"),
    ]:
        run = subprocess.run([program], input=data, capture_output=True, timeout=10, check=True)
        if run.stdout != expected:
            sys.exit(f"unexpected dependencies: {run.stdout!r}")


def main():
    if len(sys.argv) > 1:
        check_depends(sys.argv[1])
    readme = (ROOT / "README.md").read_text()
    for name, first, last, shown in re.findall(r"<!-- example: (\S+) (\d+)-(\d+) -->\n```\w*\n(.*?)```\n",
                                               (ROOT / "docs/library.md").read_text(), re.DOTALL):
        lines = (ROOT / name).read_text().splitlines(keepends=True)
        if "".join(lines[int(first) - 1:int(last)]) != shown:
            sys.exit(f"docs/library.md does not show {name} as it is")

    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        (work / "bin").mkdir()
        (work / "bin/aptlint").symlink_to(PROGRAM)
        (work / "bin/gpg").write_text('#!/bin/sh\n[ "$*" = "--yes --clearsign --output InRelease Release" ] && cp Release InRelease\n')
        (work / "bin/gpg").chmod(0o755)
        (work / "staging/pool").mkdir(parents=True)
        (work / "staging/pool/other-tool_2.1_amd64.deb").write_bytes(deb(OTHER.encode()))
        script = block(readme, "publish").replace("/srv/staging", str(work / "staging"))
        for control, status in [(BAD, 1), (GOOD, 0)]:
            (work / "staging/pool/backup-tool_2.1_amd64.deb").write_bytes(deb(control.encode()))
            run = subprocess.run(["bash", "-c", script], env=os.environ | {"PATH": f"{work / 'bin'}:{os.environ['PATH']}"},
                                 capture_output=True, text=True, timeout=60)
            if run.returncode != status or (work / "staging/InRelease").exists() != (status == 0):
                sys.exit(f"the script ended with {run.returncode} instead of {status}: {run.stderr}")
            shown = block(readme, "publish says") if status else "./Packages: 2 packages, the same in Packages.gz\n"
            if shown not in readme or run.stdout + run.stderr != shown:
                sys.exit(f"README.md shows another output than this:\n{run.stdout}{run.stderr}")
    print("README.md and docs/library.md show the example as it is")


if __name__ == "__main__":
    main()
