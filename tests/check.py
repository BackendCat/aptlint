"""Run against the installed launcher, including system gzip and xz."""
import gzip
import lzma
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from cases import BASE, before_depends, cases

COMMAND = Path(__file__).resolve().parents[1] / "stanza"


class Index(unittest.TestCase):
    def check(self, content, expected=0, *paths):
        run = subprocess.run([COMMAND, "check", *paths], input=content, capture_output=True, timeout=8)
        self.assertEqual(run.returncode, expected, run.stderr)
        self.assertFalse(run.stdout)
        self.assertEqual(bool(run.stderr), expected != 0)
        return run.stderr

    def test_good(self):
        for content in [b"", b"\n\n", BASE, BASE.rstrip(), b"\n" + BASE + b"\n" + BASE,
                        before_depends(b"\tDepends: part of description\n .\n \xc3\xa9"),
                        before_depends(b"X-Extra:\n line with colon: yes"),
                        before_depends(b"!: x\n~: y\nA#-: z"),
                        BASE.replace(b"SHA256: " + b"a" * 64, b"sha512: " + b"b" * 128),
                        BASE.replace(b"Size: 17", b"Size: 18446744073709551615")]:
            with self.subTest(content=content):
                self.check(content)

    def test_comparison(self):
        for case, content, line in cases():
            with self.subTest(case=case):
                self.assertIn(f"-:{line}: package ".encode(), self.check(content, 1, "-"))

    def test_first_error(self):
        inputs = [(before_depends(b"Broken\nOther: \xff"), 6),
                  (before_depends(b"Other: \xff\nBroken"), 6),
                  (before_depends(b"VERSION: 99\nBroken"), 6),
                  (before_depends(b"Empty:\nBroken"), 6),
                  (BASE[:-1] + b"Empty:\n", 10), (BASE[:-1] + b"NoColon", 10),
                  (BASE[:-1] + b" \t", 10)]
        for content, line in inputs:
            with self.subTest(content=content):
                self.assertIn(f"-:{line}: package example:".encode(), self.check(content, 1))

    def test_required(self):
        for name in [b"Package", b"Version", b"Architecture", b"Size", b"Filename", b"SHA256"]:
            with self.subTest(name=name):
                self.check(b"\n".join(line for line in BASE.split(b"\n") if not line.startswith(name + b":")), 1)
        self.check(b"Note: x\n" + BASE, 1)

    def test_scalar_shapes(self):
        for name, value in [(b"Size", b"0"), (b"Size", b"017"), (b"Size", b"+1"),
                            (b"Size", b"18446744073709551616"), (b"Version", b"\n anything"),
                            (b"Architecture", b"amd64 all"), (b"Filename", b"a\n b"),
                            (b"SHA256", b"A" * 64), (b"SHA256", b"g" * 64)]:
            with self.subTest(name=name, value=value):
                self.check(b"\n".join(name + b": " + value if line.startswith(name + b":") else line
                                      for line in BASE.split(b"\n")), 1)
        for line in [b"Description-md5: a", b"MD5sum: a", b"SHA1: z", b"SHA512: a", b"Installed-Size: -1"]:
            self.check(before_depends(line), 1)

    def test_identity(self):
        self.check(BASE + BASE.replace(b"Version: 1.0\nArchitecture: amd64",
                                       b"architecture: amd64\nVersion:\t1.0 "))
        for field, other in [(b"example", b"second"), (b"1.0", b"1.1"), (b"amd64", b"all")]:
            self.check(BASE + BASE.replace(field, other).replace(b"needed", b"else"))
        for change in [BASE.replace(b"needed", b"else"), BASE.replace(b"a" * 64, b"b" * 64)]:
            self.assertIn(b"same Package", self.check(BASE + change, 1))

    def test_file_and_decoders(self):
        with tempfile.TemporaryDirectory() as folder:
            for suffix, encode in [("", bytes), (".gz", gzip.compress), (".xz", lzma.compress)]:
                path = Path(folder) / ("Packages" + suffix)
                path.write_bytes(encode(BASE))
                self.check(b"", 0, path)
                path.write_bytes(encode(before_depends(b"lost")))
                self.assertIn(f"{path}:6: package example:".encode(), self.check(b"", 1, path))
                if suffix:
                    path.write_bytes(encode(BASE)[:-4])
                    self.check(b"", 2, path)
                    path.write_bytes(encode(BASE) + encode(before_depends(b"broken")))
                    self.check(b"", 1, path)

    def test_distant_records(self):
        many = BASE * 9000
        self.check(many)
        self.assertIn(b"same Package", self.check(many + BASE.replace(b"needed", b"other"), 1))
        damaged = before_depends(b"wrong")
        self.assertIn(b"-:6:", self.check(damaged + many + damaged, 1))
        self.assertIn(b"-:90006:", self.check(many + damaged, 1))
        huge = before_depends(b" " + b"x" * 1500000)
        self.check(huge)
        self.check(huge + b" orphan\n", 1)

    def test_publication_pipe(self):
        # A producer can fail after writing a syntactically complete prefix.
        run = subprocess.run(["bash", "-o", "pipefail", "-c",
                              '(cat && exit 17) | "$1" check -', "test", COMMAND],
                             input=BASE, capture_output=True, timeout=6)
        self.assertEqual(run.returncode, 17)
        self.assertFalse(run.stdout or run.stderr)

    def test_package_and_line(self):
        bad = before_depends(b"unindented text")
        self.check(before_depends(b" unindented text"))
        self.assertIn(b"-:16: package second: invalid name", self.check(
            BASE + bad.replace(b"example", b"second"), 1))
        self.assertIn(b"-:11: package ?: continuation", self.check(BASE + b" orphan", 1))
        self.assertIn(b"-:1: package ?: control", self.check(
            BASE.replace(b"example", b"ex\x1bample"), 1))
        self.assertIn(b"-:6: package example: empty field", self.check(
            before_depends(b"Empty:\nPackage: other"), 1))
        self.assertIn(b"-:6: package example: invalid UTF-8", self.check(
            before_depends(b"Bad: \xff\nMalformed"), 1))

    def test_many_names(self):
        extras = b"\n".join(b"X-%d: ok" % i for i in range(2000))
        self.check(before_depends(extras) + BASE.replace(b"example", b"other") * 100)
        repeated = before_depends(extras + b"\nx-0: changed")
        self.assertIn(b"-:2006: package example: repeated", self.check(repeated, 1))

    def test_io_status(self):
        with tempfile.TemporaryDirectory() as folder:
            self.check(b"", 2, Path(folder) / "missing")
            self.check(b"", 2, folder)
            self.check(b"", 2, "-", "-")
            with open(os.devnull, "rb") as source:
                run = subprocess.run([COMMAND, "other"], stdin=source, capture_output=True, timeout=5)
            self.assertEqual(run.returncode, 2)


if __name__ == "__main__":
    unittest.main()
