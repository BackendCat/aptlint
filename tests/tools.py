"""Which publishing tools let a broken .deb into an index. Run in a disposable Debian container with dpkg-dev, apt-utils,
aptly and reprepro, and the program on PATH as `aptlint`:
  python3 -B tests/tools.py
Each .deb has one fault in its control file, as tools that pack without dpkg-deb can make it. The table says whether the
publishing tool stops, and if it doesn't, whether aptlint refuses the index that it wrote.
"""
import os
from pathlib import Path
import subprocess
import tempfile

from apt import deb

HEAD = (b"Package: example\nVersion: 1.0\nArchitecture: amd64\nMaintainer: Example <example@example.org>\n"
        b"Section: misc\nPriority: optional\n")
TAIL = b"Description: sample\n more words\n"
FAULTS = [
    ("none", HEAD + b"Depends: needed\n" + TAIL),
    ("a line of the description not indented", HEAD + b"Description: sample\nmore words\nDepends: needed\n"),
    ("a comment", HEAD + b"# comment\nDepends: needed\n" + TAIL),
    ("Depends twice", HEAD + b"Depends: needed\nDepends: other\n" + TAIL),
    ("a line of only a blank", HEAD + b"Description: sample\n \n more\nDepends: needed\n"),
    ("CRLF", (HEAD + b"Depends: needed\n" + TAIL).replace(b"\n", b"\r\n")),
    ("Latin-1 letter", HEAD + b"Depends: needed\nDescription: caf\xe9\n"),
    ("no Version", (HEAD + b"Depends: needed\n" + TAIL).replace(b"Version: 1.0\n", b"")),
    ("no Architecture", (HEAD + b"Depends: needed\n" + TAIL).replace(b"Architecture: amd64\n", b"")),
    ("an empty Section", (HEAD + b"Depends: needed\n" + TAIL).replace(b"Section: misc", b"Section:")),
]
CALLS = {
    "dpkg-scanpackages": "dpkg-scanpackages pool > index",
    "apt-ftparchive": "apt-ftparchive packages pool > index",
    "aptly": "aptly repo create -distribution=sample -component=main ex && aptly repo add ex pool/bad.deb && "
             "aptly publish repo -skip-signing -architectures=amd64 ex priv && cp .aptly/public/priv/dists/sample/main/binary-amd64/Packages index",
    "reprepro": "mkdir -p rep/conf && printf 'Codename: sample\\nComponents: main\\nArchitectures: amd64\\n' > rep/conf/distributions && "
                "reprepro -b rep includedeb sample pool/bad.deb && cp rep/dists/sample/main/binary-amd64/Packages index",
    "dpkg-deb -f in a script": "{ dpkg-deb -f pool/bad.deb && echo Filename: pool/bad.deb && echo Size: $(stat -c %s pool/bad.deb) && "
                               "echo SHA256: $(sha256sum < pool/bad.deb | cut -c1-64); } > index",
}


def outcome(control, call):
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        (work / "pool").mkdir()
        (work / "pool/bad.deb").write_bytes(deb(control))
        run = subprocess.run(["bash", "-c", call], cwd=work, env=os.environ | {"HOME": folder}, capture_output=True, timeout=30)
        if run.returncode:
            return "stops"
        found = subprocess.run(["aptlint", "index"], cwd=work, capture_output=True, timeout=30)
        return "fine" if found.returncode == 0 else "**lets it through**, aptlint refuses"


if __name__ == "__main__":
    print("| Fault in the .deb |", " | ".join(CALLS), "|\n|---|" + "---|" * len(CALLS))
    for title, control in FAULTS:
        print(f"| {title} |", " | ".join(outcome(control, call) for call in CALLS.values()), "|")
