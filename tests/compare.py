"""Compares readers. Run it in Debian with python3-apt, python3-debian, dpkg and lintian, and PERL5LIB=/usr/share/lintian/lib."""
import io
import os
import subprocess
import tempfile

import apt_pkg
from debian.deb822 import Deb822
from cases import cases


def summary(values):
    seen = [value for value in values if value is not None]
    if not seen:
        return "lost"
    dep = ", ".join(seen).strip()
    if len(values) > 1:
        position = next(i for i, value in enumerate(values, 1) if value)
        return f"{dep} ({position}/{len(values)})"
    return dep


def apt(path):
    try:
        tags = apt_pkg.TagFile(path)
        values = []
        while tags.step():
            values.append(tags.section.get("Depends"))
        return summary(values)
    except (apt_pkg.Error, ValueError) as error:
        return type(error).__name__


def python_debian(content):
    try:
        paragraphs = Deb822.iter_paragraphs(io.BytesIO(content), use_apt_pkg=False)
        return summary([item.get("Depends") for item in paragraphs])
    except (ValueError, KeyError) as error:
        return type(error).__name__


def dpkg(path, directory):
    run = subprocess.run(["dpkg", "--admindir=" + directory, "--no-act", "--update-avail", path],
                         capture_output=True, timeout=4)
    if run.returncode:
        if b"parsing file" not in run.stderr:
            raise RuntimeError(run.stderr)
        return "refuse"
    return "warning" if run.stderr else "read"


def lintian(content):
    program = 'my @p=Lintian::Deb822::parse_dpkg_control_string(join("",<STDIN>));print scalar @p'
    run = subprocess.run(["perl", "-MLintian::Deb822", "-e", program],
                         input=content, capture_output=True, timeout=4)
    if run.returncode:
        if b"Can't locate" in run.stderr or b"Undefined subroutine" in run.stderr:
            raise RuntimeError(run.stderr)
        return "refuse"
    count = int(run.stdout)
    return "read" if count == 1 else f"{count} records"


with tempfile.TemporaryDirectory() as directory:
    path = os.path.join(directory, "Packages")
    for title, content, line in cases():
        with open(path, "wb") as stream:
            stream.write(content)
        cells = [title, str(line), apt(path), python_debian(content), dpkg(path, directory), lintian(content)]
        print("| " + " | ".join(cells) + " |")
