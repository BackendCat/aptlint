"""Staged byte checks run as part of tests/program.py."""
import gzip
import hashlib
import lzma
import os
import unittest


def record(data, path="./file.deb", algorithms=("sha256", "sha512"), package="sample"):
    fields = [f"Package: {package}", "Version: 1", "Architecture: all",
              f"Filename: {path}", f"Size: {len(data)}"]
    for name in algorithms:
        fields.append(f"{name}: {hashlib.new(name.lower(), data).hexdigest()}")
    return ("\n".join(fields) + "\n\n").encode()


class Contents:

    def verify_contents(self, status):
        return self.expect(status, "--staged", "--contents", "stage")

    def test_full_staged_path(self):
        # The absolute path reaches the Linux limit although the relative name fits.
        n = 4096 - len(os.fsencode((self.folder / "ss").resolve())) - 1
        name = ("a" * 199 + "/") * ((n - 5) // 200) + "b" * ((n - 5) % 200 + 1) + ".deb"
        self.put("s/Packages", record(b"abc", name))
        self.put("s/" + name, b"abc")
        self.expect(0, "--staged", "--contents", "s")
        (self.folder / "s").rename(self.folder / "ss")
        self.assertIn("shorten", self.expect(1, "--staged", "--contents", "ss"))

    def test_size_width(self):
        self.put("stage/file.deb", b"abc")
        for width, status in [(99, 0), (100, 1), (101, 1)]:
            with self.subTest(width=width):
                index = record(b"abc").replace(b"Size: 3", b"Size: " + b"3".zfill(width))
                self.put("stage/Packages", index)
                self.check(index, status)
                message = self.verify_contents(status)
                if status:
                    self.assertIn("Size", message)
                    self.assertIn("leading zeros", message)

    def test_contents_same_size(self):
        self.put("stage/Packages", record(b"first"))
        self.put("stage/file.deb", b"other")
        self.expect(0, "stage")
        self.expect(0, "--staged", "stage")
        message = self.verify_contents(1)
        self.assertIn("Packages:4: package sample:", message)
        self.assertIn("SHA256", message)
        self.assertIn("Filename: ./file.deb", message)
        self.put("stage/file.deb", b"first")
        self.verify_contents(0)

    def test_contents_algorithms_and_layouts(self):
        data = bytes(range(256)) * 600 + b"last"
        self.put("stage/pool/s/sample.deb", data)
        for folder, pack, suffix in [("", bytes, ""), ("dists/stable/", gzip.compress, ".gz"),
                                     ("dists/stable/", lzma.compress, ".xz")]:
            index = self.folder / f"stage/{folder}Packages{suffix}"
            index.parent.mkdir(parents=True, exist_ok=True)
            for algorithms in [("SHA256",), ("sHa512",), ("sha512", "SHA256")]:
                with self.subTest(suffix=suffix, algorithms=algorithms):
                    content = record(data, "pool/s/sample.deb", algorithms)
                    index.write_bytes(pack(content))
                    self.verify_contents(0)
                    for name in algorithms:
                        digest = hashlib.new(name.lower(), data).hexdigest().encode()
                        index.write_bytes(pack(content.replace(digest, b"0" * len(digest))))
                        self.assertIn(name.upper(), self.verify_contents(1))
                    self.put("stage/pool/s/sample.deb", data[:-1] + b"x")
                    index.write_bytes(pack(content))
                    self.verify_contents(1)
                    self.put("stage/pool/s/sample.deb", data)
            index.unlink()

    def test_contents_same_version_twice(self):
        self.put("stage/a", b"a")
        self.put("stage/b", b"b")
        self.put("stage/Packages", record(b"a", "a") + record(b"b", "b").replace(b"Version: 1", b"Version: 1-0"))
        self.assertIn("this version stands in line 1 already", self.verify_contents(1))

    def test_contents_one_path_each_record(self):
        self.put("stage/file.deb", b"one")
        first = record(b"one", algorithms=("SHA256",))
        second = record(b"one", algorithms=("SHA512",), package="another")
        self.put("stage/Packages", first + second)
        self.verify_contents(0)
        self.put("stage/Packages", first + record(b"two", algorithms=("SHA256",), package="another"))
        self.assertIn("package another:", self.verify_contents(1))
        self.put("stage/Packages", first)
        self.put("stage/next/Packages.gz", gzip.compress(record(b"two")))
        self.assertIn("next/Packages.gz:4", self.verify_contents(1))

    def test_contents_evidence(self):
        self.put("stage/file.deb", b"one")
        for algorithms in [(), ("SHA1",), ("SHA384",)]:
            self.put("stage/Packages", record(b"one", algorithms=algorithms))
            self.assertIn("neither SHA256 nor SHA512", self.verify_contents(1))
        for name in ("SHA256", "SHA512"):
            other = "SHA512" if name == "SHA256" else "SHA256"
            for value in ("", "abc", "g" * 64):
                self.put("stage/Packages", record(b"one", algorithms=(other,)).rstrip()
                         + f"\n{name}: {value}\n\n".encode())
                self.assertIn(name, self.verify_contents(1))
        self.put("stage/Packages", record(b"one", algorithms=("SHA256", "sha256")))
        self.assertIn("twice", self.verify_contents(1))

    @unittest.skipIf(os.geteuid() == 0, "root can read mode 000")
    def test_contents_cannot_open(self):
        self.put("stage/Packages", record(b"one"))
        self.put("stage/file.deb", b"one")
        (self.folder / "stage/file.deb").chmod(0)
        self.expect(0, "--staged", "stage")
        self.assertIn("cannot open", self.verify_contents(1))

    def test_contents_paths(self):
        self.put("stage-two/file", b"one")
        self.put("stage/dir/file", b"one")
        root = self.folder / "stage"
        (root / "inside").symlink_to("dir/file")
        (root / "outside").symlink_to("../stage-two/file")
        os.mkfifo(root / "pipe")
        for path, reason in [("inside", ""), ("outside", "outside"), ("dir", "regular"),
                             ("dir/../inside", "relative"), ("/file", "relative"), ("pipe", "regular"),
                             ("absent", "cannot find")]:
            self.put("stage/Packages", record(b"one", path))
            self.assertIn(reason, self.verify_contents(int(bool(reason))))
        for data in (b"ab", b"abcd"):
            self.put("stage/file.deb", data)
            self.put("stage/Packages", record(b"one"))
            self.assertIn("Size", self.verify_contents(1))
        (root / "Packages").rename(self.folder / "stage-two/Packages")
        (root / "Packages").symlink_to("../stage-two/Packages")
        self.assertIn("outside", self.verify_contents(2))
        (root / "Packages").unlink()
        (root / "escape").symlink_to("../stage-two")
        self.assertIn("outside", self.verify_contents(2))
        (root / "escape").unlink()
        os.mkfifo(root / "Packages")
        self.assertIn("regular file", self.verify_contents(2))

    def test_contents_siblings(self):
        data = record(b"one")
        self.put("stage/file.deb", b"one")
        self.put("stage/Packages", data)
        self.put("stage/Packages.gz", gzip.compress(data))
        self.put("stage/Packages.xz", lzma.compress(data))
        self.verify_contents(0)
        self.put("stage/Packages.gz", gzip.compress(record(b"two")))
        self.assertIn("Make both again", self.verify_contents(1))
        self.put("stage/Packages.gz", gzip.compress(data))
        self.put("stage/Packages.zst", b"unsupported")
        self.expect(0, "--staged", "stage")
        self.assertIn("compression", self.verify_contents(2))

    def test_contents_call(self):
        self.put("stage/Packages", record(b"one"))
        self.expect(0, "stage")
        self.verify_contents(1)
        for args in [("--contents", "stage"), ("--contents", "--staged", "stage")]:
            with self.subTest(args=args):
                self.assertIn("aptlint --staged --contents ROOT", self.expect(2, *args))
        for args in [[], ["-"], ["--version"], ["--help"], ["stage/Packages"], ["stage", "stage"]]:
            self.expect(2, "--staged", "--contents", *args)
        self.put("stage/Packages", b"")
        self.verify_contents(1)

    def test_contents_unreadable_sibling(self):
        self.put("stage/file.deb", b"one")
        self.put("stage/Packages", record(b"one"))
        for name in ("Packages.gz", "Packages.bz2", "Packages.lz4", "Packages.lzma", "Packages.zst"):
            index = self.folder / "stage" / name
            index.symlink_to("missing")
            self.assertIn(name, self.verify_contents(2))
            index.unlink()
            index.mkdir()
            self.assertIn(name, self.verify_contents(2))
            index.rmdir()
