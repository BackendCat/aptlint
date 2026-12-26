"""Times a program on an index of 47 MB with 75,000 made-up packages. Run it in a scratch directory.

  python3 -B speed.py PROGRAM -           the whole program
  python3 -B speed.py bazel-bin/tests/reader/reader       the library alone, by its own clock too
"""
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import tempfile
import time


def entry(index):
    return f"""Package: example-{index}
Version: 1.0-1
Architecture: amd64
Maintainer: Example <example@example.org>
Installed-Size: 2816
Depends: libc6 (>= 2.34), libgcc-s1, python3, python3-gi
Suggests: example-doc
Description: A small package for timing the index reader
 {'A line of text with spaces. ' * 4}
 .
 Another paragraph: colons are data.
Section: misc
Priority: optional
Filename: pool/main/e/example/example-{index}_1.0-1_amd64.deb
Size: 123456
MD5sum: {'a' * 32}
SHA256: {'b' * 64}

""".encode()


def measure(path, command):
    times = []
    cpu = []
    internal = []
    def used():
        r = resource.getrusage(resource.RUSAGE_CHILDREN)
        return r.ru_utime + r.ru_stime
    with path.open("rb") as source:
        for trial in range(6):
            source.seek(0)
            before = used()
            start = time.monotonic()
            result = subprocess.run(command, stdin=source, check=True, stdout=subprocess.PIPE)
            if trial:
                times.append(time.monotonic() - start)
                cpu.append(used() - before)
                if result.stdout.strip().isdigit():
                    internal.append(int(result.stdout) / 1e9)

    size = path.stat().st_size
    speed = size / statistics.median(times) / 1e6
    if internal:
        print("In-memory read", [round(t, 4) for t in internal],
              round(size / statistics.median(internal) / 1e6, 1), "MB/s")
    print("CPU seconds", [round(t, 4) for t in cpu])
    rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    print(size, "bytes", [round(t, 4) for t in times], round(speed, 1), "MB/s", rss, "KiB")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=".") as directory:
        path = Path(directory) / "Packages"
        with path.open("wb") as stream:
            for index in range(75000):
                stream.write(entry(index))
        measure(path, sys.argv[1:])
