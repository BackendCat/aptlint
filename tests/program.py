"""Runs the program on good, broken and damaged indexes.

  APTLINT=path/to/aptlint python3 -B tests/program.py
Without APTLINT it takes bazel-bin/cli/cli. The seeds are fixed, APTLINT_SEED changes them.
"""
import bz2
import gzip
import lzma
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
import zlib

from cases import BAD_RELATIONS, BASE, GOOD_RELATIONS, LOST_RELATIONS, before_depends, cases
from contents import Contents

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = os.path.abspath(os.environ.get("APTLINT", ROOT / "bazel-bin/cli/cli"))
SEED = int(os.environ.get("APTLINT_SEED", "1"))
FORMS = [("", bytes), (".gz", gzip.compress), (".xz", lzma.compress)]


class Program(Contents, unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.folder = Path(self.temporary.name)
        self.addCleanup(self.temporary.cleanup)

    def run_on(self, *paths, given=b""):
        return subprocess.run([PROGRAM, *paths], input=given, capture_output=True, timeout=30, cwd=self.folder)

    def expect(self, status, *paths, given=b""):
        run = self.run_on(*paths, given=given)
        self.assertEqual(run.returncode, status, run.stderr)
        self.assertEqual(bool(run.stderr), status != 0)
        return run.stderr.decode()

    def check(self, content, status=0):
        return self.expect(status, "-", given=content)

    def put(self, path, content):
        path = self.folder / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    # What is taken

    def test_directory_named_after_index(self):
        for suffix in ("", ".gz", ".xz"):
            d = self.folder / "root" / ("Packages" + suffix)
            d.mkdir(parents=True)
            self.put("root/other/Packages.gz", gzip.compress(BASE))
            for flags in ([], ["--staged"], ["--staged", "--contents"]):
                self.assertIn("regular file", self.expect(2, *flags, "root"))
            d.rmdir()

    def test_overlapping_inputs(self):
        self.put("root/Packages", BASE)
        self.put("root/Packages.gz", gzip.compress(BASE))
        self.expect(0, "root/Packages", "root")
        self.expect(0, "root", "root/Packages")
        self.expect(0, "root", "root")

    def test_index_order_across_aliases(self):
        for name in ("one", "two", "three"):
            self.put(name + "/Packages", BASE)
        (self.folder / "alias").symlink_to("one")
        run = self.run_on("two", "alias/Packages", "one", "three", "./two/Packages")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout, b"two/Packages: 1 package\nalias/Packages: 1 package\nthree/Packages: 1 package\n")

    def test_aliases_of_one_index(self):
        self.put("root/Packages", BASE)
        self.put("root/Packages.gz", gzip.compress(BASE.replace(b"1.0", b"1.1")))
        (self.folder / "alias").symlink_to("root")
        for other in ["./root/Packages.gz", "alias/Packages.gz", self.folder / "root/Packages.gz"]:
            self.assertIn("not what", self.expect(1, "root/Packages", other))
        (self.folder / "root/Packages.gz").rename(self.folder / "packed")
        (self.folder / "root/Packages.gz").symlink_to("../packed")
        self.assertIn("not what", self.expect(1, "root"))
        self.put("other/Packages.gz", gzip.compress(BASE.replace(b"1.0", b"1.1")))
        self.expect(0, "root/Packages", "other/Packages.gz")
        self.put("root/Packages.gz", gzip.compress(BASE))
        run = self.run_on("root", "alias", "./root/Packages")
        self.assertEqual((run.returncode, run.stdout), (0, b"root/Packages: 1 package, the same in Packages.gz\n"))

    def test_good_records(self):
        for content in [BASE, BASE.rstrip(), b"\n\n" + BASE + b"\n" + BASE,
                        before_depends(b"\tDepends: part of description\n .\n \xc3\xa9"),
                        before_depends(b"X-Extra:\n line with colon: yes"),
                        before_depends(b"!: x\n~: y\nA#-: z"),
                        BASE.replace(b"SHA256: " + b"a" * 64, b"sha512: " + b"b" * 128),
                        BASE.replace(b"Size: 17", b"Size: 18446744073709551615")]:
            with self.subTest(content=content):
                self.check(content)

    def test_what_working_repositories_do(self):
        # HashiCorp, Grafana, GitHub CLI and Caddy have empty fields, Charm has another first field, Jenkins has a record twice.
        self.check(before_depends(b"Section:\nPriority: "))
        self.check(BASE.replace(b"Depends: needed", b"Depends:"))
        self.check(BASE.replace(b"Package: example\nVersion: 1.0\n", b"Version: 1.0\nPackage: example\n"))
        self.check(BASE + BASE)
        self.check(BASE + BASE.replace(b"Version: 1.0\nArchitecture: amd64", b"architecture: amd64\nVersion:\t1.0 "))

    def test_counts(self):
        self.put("Packages", BASE + BASE.replace(b"1.0", b"1.1"))
        self.put("Packages.gz", gzip.compress(BASE + BASE.replace(b"1.0", b"1.1")))
        self.assertEqual(self.run_on(".").stdout, b"./Packages: 2 packages, the same in Packages.gz\n")
        self.assertEqual(self.run_on("-", given=BASE).stdout, b"standard input: 1 package\n")

    def test_no_count_for_incomplete_copies(self):
        self.put("good/Packages", BASE)
        self.put("bad/Packages", BASE)
        self.put("bad/Packages.gz", b"cut")
        for paths in [("bad",), ("bad/Packages.gz", "bad/Packages")]:
            run = self.run_on(*paths, "good")
            self.assertEqual((run.returncode, run.stdout), (2, b"good/Packages: 1 package\n"))
        sibling = self.folder / "bad/Packages.gz"
        sibling.unlink()
        sibling.symlink_to("missing")
        run = self.run_on("bad")
        self.assertEqual((run.returncode, run.stdout), (2, b""))

    def test_incomplete_index_across_arguments(self):
        self.put("good/Packages", BASE)
        self.put("bad/Packages", BASE)
        (self.folder / "alias").symlink_to("bad")
        (self.folder / "bad/Packages.xz").symlink_to("missing")
        for other in ("bad", "bad/Packages.xz", "bad/Packages.gz"):
            for pair in [("alias/Packages", other), (other, "alias/Packages")]:
                with self.subTest(pair=pair):
                    run = self.run_on(*pair, "good")
                    self.assertEqual((run.returncode, run.stdout), (2, b"good/Packages: 1 package\n"))
        (self.folder / "bad/Packages.xz").unlink()
        (self.folder / "bad/Packages.xz").mkdir()
        run = self.run_on("alias/Packages", "bad", "good")
        self.assertEqual((run.returncode, run.stdout), (2, b"good/Packages: 1 package\n"))

    def test_no_count_beside_a_problem(self):
        self.put("Packages", BASE)
        for content in [BASE + b"Broken\n", BASE.replace(b"Size: 17", b"Size: x")]:
            self.put("Packages.gz", gzip.compress(content))
            for paths in [["."], ["Packages.gz"], ["-"]]:
                run = self.run_on(*paths, given=content)
                self.assertEqual((run.returncode, run.stdout), (1, b""), content)

    # What is refused

    def test_cases(self):
        for title, content, line in cases():
            with self.subTest(title=title):
                self.assertIn(f"standard input:{line}: package ", self.check(content, 1))

    def test_message(self):
        self.put("Packages", before_depends(b"unindented text"))
        self.assertEqual(self.expect(1, "Packages"), """\
Packages:6: package example: this line has no `Name:`, so APT can lose the field below it. If it belongs to the text above \
it, put a space in front of it
    unindented text
aptlint: 1 problem. Do not publish this.
An index is copied from the control files in the .deb files. Repair or remove the package, then make the index again.
""")

    def test_needed_fields(self):
        for name in [b"Package", b"Version", b"Architecture", b"Size", b"Filename", b"SHA256"]:
            for change in [b"", name + b":\n", name.upper() + b": \t\n"]:
                with self.subTest(name=name, change=change):
                    lines = [change if line.startswith(name + b":") else line + b"\n" for line in BASE.split(b"\n")[:-2]]
                    self.check(b"".join(lines), 1)

    def test_values(self):
        for name, value in [(b"Size", b"0"), (b"Size", b"+1"), (b"Size", b"17 B"), (b"Size", b"18446744073709551616"),
                            (b"Version", b"\n anything"), (b"Version", b"1.0 beta"), (b"Architecture", b"amd64 all"),
                            (b"Package", b"two words"), (b"Filename", b"a\n b"), (b"SHA256", b"A" * 64), (b"SHA256", b"g" * 64)]:
            with self.subTest(name=name, value=value):
                self.check(b"\n".join(name + b": " + value if line.startswith(name + b":") else line
                                      for line in BASE.split(b"\n")), 1)
        for line in [b"MD5sum: a", b"SHA1: z", b"SHA512: a", b"Description-md5: abc"]:
            self.check(before_depends(line), 1)

    def test_relations(self):
        for name in [b"Depends", b"Pre-Depends", b"Recommends", b"Suggests", b"Enhances", b"Conflicts", b"Breaks", b"Replaces",
                     b"Provides", b"pRE-dEPENDS"]:
            for values, status in [(BAD_RELATIONS + LOST_RELATIONS, 1), (GOOD_RELATIONS, 0)]:
                for value in values:
                    with self.subTest(name=name, value=value):
                        self.check(BASE.replace(b"Depends: needed", name + b": " + value), status)
            self.check(BASE.replace(b"Depends: needed", name + b": \t"), 1 if name == b"Provides" else 0)
        # APT doesn't look for names in these.
        for name in [b"Built-Using", b"Section", b"X-Depends"]:
            self.check(before_depends(name + b": needed,, other"))

    def test_carriage_return_position(self):
        self.assertIn("dos2unix", self.check(BASE.replace(b"\n", b"\r\n"), 1))
        for index in (BASE.replace(b"sample", b"sam\rple"), BASE.rstrip() + b"\r"):
            said = self.check(index, 1)
            self.assertIn("control byte 13", said)
            self.assertNotIn("dos2unix", said)

    def test_package_case_in_conflicts(self):
        alias = BASE.replace(b"Package: example", b"Package: Example")
        self.check(BASE + alias)
        changed = alias.replace(b"needed", b"other")
        for pair in [BASE + changed, changed + BASE]:
            self.assertIn("another depends", self.check(pair, 1))

    def test_same_version_twice(self):
        for field, other in [(b"example", b"second"), (b"1.0", b"1.1"), (b"amd64", b"all")]:
            self.check(BASE + BASE.replace(field, other).replace(b"needed", b"else"))
        self.assertIn(":11: package example: this version stands in line 1 already, with another depends",
                      self.check(BASE + BASE.replace(b"needed", b"else"), 1))
        self.assertIn("another sha256", self.check(BASE + BASE.replace(b"a" * 64, b"b" * 64), 1))
        for pair in [BASE + before_depends(b"Multi-Arch: foreign"), before_depends(b"Multi-Arch: foreign") + BASE]:
            self.assertIn("another multi-arch", self.check(pair, 1))

    def test_debian_versions(self):
        # Each pair was checked with dpkg --compare-versions LEFT eq RIGHT.
        equal = [(b"1", b"1-0"), (b"1", b"0:01-000"), (b"2:01.001-09", b"02:1.1-9"),
                 (b"1~rc0", b"1~rc"), (b"1.0a", b"1.00a"), (b"1.2-3-0", b"1.2-03-00")]
        different = [(b"1", b"1.0"), (b"1", b"1:1"), (b"1", b"1-1"),
                     (b"1.0a", b"1.a"), (b"1.2-3-0", b"1.2-3")]
        for left, right in equal + different:
            with self.subTest(left=left, right=right):
                first = BASE.replace(b"1.0", left)
                second = BASE.replace(b"1.0", right)
                self.check(first + second)
                changed = first + second.replace(b"needed", b"else")
                if (left, right) in equal:
                    self.assertIn("another depends", self.check(changed, 1))
                else:
                    self.check(changed)

    def test_report_limit_in_help(self):
        self.assertIn(b"first 20", self.run_on("--help").stdout)
        self.assertIn("and 30 more", self.check(b"".join(
            BASE.replace(b"example", str(i).encode()).replace(b"Size: 17\n", b"") for i in range(50)), 1))

    def test_long_run_of_conflicts(self):
        message = self.check((BASE + BASE.replace(b"needed", b"else")) * 50, 1)
        self.assertEqual(message.count("stands in line"), 20)
        self.assertIn("and 79 more", message)
        self.assertIn("99 problems", message)

    def test_first_fault(self):
        for content, line in [(before_depends(b"Broken\nOther: \xff"), 6), (before_depends(b"Other: \xff\nBroken"), 6),
                              (before_depends(b"VERSION: 99\nBroken"), 6), (BASE[:-1] + b"NoColon", 10), (BASE[:-1] + b" \t", 10)]:
            with self.subTest(content=content):
                self.assertIn(f":{line}: package example:", self.check(content, 1))

    def test_all_problems_of_contents(self):
        bad = BASE.replace(b"Size: 17\n", b"").replace(b"Version: 1.0", b"Version:")
        message = self.check(BASE + bad, 1)
        self.assertIn(":11: package example: no Version", message)
        self.assertIn(":11: package example: no Size", message)
        self.assertIn("2 problems", message)
        many = b"".join(BASE.replace(b"1.0", b"%d" % i).replace(b"Size: 17\n", b"") for i in range(50))
        message = self.check(many, 1)
        self.assertEqual(message.count("no Size"), 20)
        self.assertIn("and 30 more", message)
        self.assertIn("50 problems", message)

    def test_package_of_a_problem(self):
        bad = before_depends(b"unindented text")
        self.assertIn(":16: package second: ", self.check(BASE + bad.replace(b"example", b"second"), 1))
        self.assertIn(":11: package without a name: ", self.check(BASE + b" orphan", 1))
        self.assertIn(":1: package ex?ample: ", self.check(BASE.replace(b"example", b"ex\x1bample"), 1))
        late = bad.replace(b"Package: example\n", b"").replace(b"\n\n", b"\nPackage: late\n\n")
        self.assertIn(":5: package late: ", self.check(late, 1))

    def test_no_control_bytes_in_messages(self):
        message = self.check(before_depends(b"\x1b[2J\x07" + b"long " * 1000), 1)
        self.assertTrue(all(letter.isprintable() or letter == "\n" for letter in message))
        self.assertLess(len(message), 700)
        name = "\x1b[31mred"
        self.put(name, b"x")
        self.assertNotIn("\x1b", self.expect(1, name))

    def test_direction_controls_in_messages(self):
        controls = "\u061c\u200e\u200f\u2028\u2029\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
        name = "caf\u00e9" + controls + "index"
        safe = "caf\u00e9" + "?" * len(controls) + "index"
        self.put(name, b"x")
        self.assertIn(safe, self.expect(1, name))
        self.assertIn(safe, self.check(name.encode(), 1))

    def test_nothing_at_all(self):
        for content in [b"", b"\n\n", gzip.compress(b""), lzma.compress(b"")]:
            self.assertIn("no package", self.check(content, 1))
        # An empty index beside others is usual: a repository often has nothing for one processor.
        self.put("dists/a/Packages", b"")
        self.assertIn("no package", self.expect(1, "."))
        self.put("dists/b/Packages", BASE)
        self.expect(0, ".")

    def test_large(self):
        many = b"".join(BASE.replace(b"1.0", b"%d" % i) for i in range(9000))
        self.check(many)
        self.assertIn("in line 1 already", self.check(many + BASE.replace(b"1.0", b"0").replace(b"needed", b"other"), 1))
        self.assertIn(":90006:", self.check(many + before_depends(b"wrong"), 1))
        self.check(before_depends(b" " + b"x" * 1500000))
        extras = b"\n".join(b"X-%d: ok" % i for i in range(2000))
        self.check(before_depends(extras) + BASE.replace(b"1.0", b"2"))
        self.assertIn(":2006: package example: ", self.check(before_depends(extras + b"\nx-0: changed"), 1))

    # Files and folders

    def test_each_form(self):
        for suffix, pack in FORMS:
            name = "Packages" + suffix
            self.put(name, pack(BASE))
            self.expect(0, name)
            self.check(pack(BASE))
            self.put(name, pack(before_depends(b"lost")))
            self.assertIn(f"{name}:6: package example:", self.expect(1, name))
            if suffix:
                self.put(name, pack(BASE)[:-4])
                self.assertIn("damaged", self.expect(2, name))
                self.put(name, pack(BASE) + pack(before_depends(b"broken")))
                self.assertIn(":16:", self.expect(1, name))
                self.put(name, BASE)
                self.expect(2, name)
                self.put("Packages", pack(BASE))
                self.assertIn("its name doesn't say so", self.expect(2, "Packages"))

    def test_staged(self):
        self.put("stage/dists/test/Packages.gz", gzip.compress(BASE.replace(b"Filename: pool", b"fILEname: ./pool")))
        self.expect(0, "stage")
        self.assertIn("Packages.gz:7: package example: cannot find", self.expect(1, "--staged", "stage"))
        self.put("stage/pool/example.deb", b"a" * 17)
        self.expect(0, "--staged", "stage")
        self.assertEqual(self.run_on("--staged", "stage").stdout, self.run_on("stage").stdout)
        for size in (0, 16, 18):
            self.put("stage/pool/example.deb", b"x" * size)
            self.expect(0, "stage")
            self.assertIn(f"Size says 17 bytes but the staged file has {size}", self.expect(1, "--staged", "stage"))
        self.put("stage/pool/example.deb", b"a" * 17)
        self.put("stage/dists/test/Packages.gz", gzip.compress(BASE + BASE.replace(b"1.0", b"1.1").replace(b"pool/", b"other/")))
        self.assertIn("Packages.gz:17:", self.expect(1, "--staged", "stage"))

    def test_staged_root(self):
        self.put("stage-two/file", b"x" * 17)
        self.put("stage/pool/name", b"x" * 17)
        (self.folder / "stage/inside").symlink_to("pool/name")
        (self.folder / "stage/other").symlink_to("../stage-two/file")
        for target, reason in [(b"inside", ""), (b"other", "outside"), (b"pool", "regular file"),
                               (b"pool/../inside", "relative"), (b"/pool/name", "relative")]:
            with self.subTest(target=target):
                self.put("stage/Packages", BASE.replace(b"pool/example.deb", target))
                self.assertIn(reason, self.expect(int(bool(reason)), "--staged", "stage"))
        for args in [[], ["stage", "stage"], ["stage/Packages"], ["-"], ["absent"]]:
            self.expect(2, "--staged", *args)

    def test_staged_indexes(self):
        self.put("stage/pool/example.deb", b"x" * 17)
        self.put("stage-two/Packages", BASE)
        self.put("stage/index", BASE)
        index = self.folder / "stage/Packages"
        index.symlink_to("../stage-two/Packages")
        self.expect(0, "stage")
        self.assertIn("outside", self.expect(2, "--staged", "stage"))
        index.unlink()
        link = self.folder / "stage/link"
        link.symlink_to("../stage-two")
        self.assertIn("outside", self.expect(2, "--staged", "stage"))
        link.unlink()
        link.symlink_to(".")
        index.symlink_to("index")
        self.expect(0, "--staged", "stage")
        index.unlink()
        os.mkfifo(index)
        self.assertIn("regular file", self.expect(2, "--staged", "stage"))
        for arg in ("--help", "-h", "--version"):
            self.expect(2, "--staged", arg)
            self.expect(0, arg)

    def test_help_cannot_skip_an_index(self):
        for arg in ("--help", "-h", "--version"):
            for args in [("absent", arg), (arg, "absent")]:
                self.assertIn("on its own", self.expect(2, *args))

    def test_a_whole_repository(self):
        for suite in ["stable", "testing"]:
            for processor in ["amd64", "arm64"]:
                for suffix, pack in FORMS:
                    self.put(f"dists/{suite}/main/binary-{processor}/Packages{suffix}", pack(BASE))
        self.put("dists/stable/main/binary-amd64/by-hash/SHA256/00", b"not looked at")
        self.put("pool/example.deb", b"nor this")
        run = self.run_on(".")
        self.assertEqual((run.returncode, run.stdout.count(b"\n")), (0, 4), run.stderr)
        self.put("dists/testing/main/binary-arm64/Packages", before_depends(b"wrong"))
        self.assertIn("./dists/testing/main/binary-arm64/Packages:6: ", self.expect(1, "."))

    def test_an_old_packed_form(self):
        # `gzip -k` doesn't replace a file that is there, and APT prefers the packed one.
        for suffix, pack in FORMS[1:]:
            self.put("Packages", BASE.replace(b"1.0", b"1.1"))
            self.put("Packages" + suffix, pack(BASE))
            self.assertIn(f"Packages{suffix}: this is not what ./Packages holds", self.expect(1, "."))
            self.assertIn(": this is not what Packages holds.", self.expect(1, "Packages", "Packages" + suffix))
            (self.folder / ("Packages" + suffix)).unlink()

    def test_folders_without_an_index(self):
        self.put("pool/example.deb", b"")
        self.assertIn("no Packages file", self.expect(2, "."))
        self.put("a/Packages.bz2", bz2.compress(BASE))
        self.assertIn("can't be read here", self.expect(2, "."))
        self.expect(2, "a/Packages.bz2")
        self.put("a/Packages", BASE)
        self.expect(0, ".")

    def test_links(self):
        self.put("dists/trixie/Packages", BASE)
        (self.folder / "dists/stable").symlink_to("trixie")
        (self.folder / "dists/trixie/up").symlink_to("..")
        run = self.run_on("dists")
        self.assertEqual((run.returncode, run.stdout.count(b"\n")), (0, 1), run.stderr)
        self.put("elsewhere/Packages", before_depends(b"wrong"))
        (self.folder / "dists/other").symlink_to("../elsewhere")
        self.expect(1, "dists")
        (self.folder / "dists/other").unlink()
        (self.folder / "dists/Packages").symlink_to("nowhere")
        self.expect(2, "dists")

    def test_unreachable_suite(self):
        self.put("repo/dists/testing/Packages", BASE)
        self.put("repo/pool/example.deb", b"x" * 17)
        self.put("locked/stable/Packages", before_depends(b"wrong"))
        suite = self.folder / "repo/dists/stable"
        suite.symlink_to("../../locked/stable")
        locked = self.folder / "locked"
        if os.geteuid() != 0:
            locked.chmod(0)
            try:
                self.assertIn("dists/stable", self.expect(2, "repo"))
            finally:
                locked.chmod(0o700)
        suite.unlink()
        suite.symlink_to("gone")
        for args in [("repo",), ("repo/dists",), ("--staged", "repo"), ("--staged", "--contents", "repo")]:
            with self.subTest(args=args):
                self.assertIn("dists/stable", self.expect(2, *args))

    def test_suite_seen_first_by_another_name(self):
        self.put("repo/archive/testing/Packages", BASE)
        (self.folder / "repo/dists").symlink_to("archive")
        self.expect(0, "repo")
        (self.folder / "repo/archive/stable").symlink_to("gone")
        self.assertIn("dists/stable", self.expect(2, "repo"))

    def test_broken_compressed_index_outside_dists(self):
        self.put("repo/current/Packages", BASE)
        other = self.folder / "repo/old"
        other.mkdir()
        for suffix in ("bz2", "lzma", "lz4", "zst"):
            with self.subTest(suffix=suffix):
                broken = other / ("Packages." + suffix)
                broken.symlink_to("gone")
                self.assertIn("old/" + broken.name, self.expect(2, "repo"))
                broken.unlink()
        self.expect(0, "repo")

    def test_missing_link_outside_dists(self):
        self.put("repo/Packages", BASE)
        self.put("repo/pool/example.deb", b"x" * 17)
        (self.folder / "repo/pool/old").symlink_to("gone")
        self.expect(0, "repo")
        self.assertIn("pool/old", self.expect(2, "--staged", "repo"))
        (self.folder / "repo/dists").mkdir()
        self.expect(0, "repo/dists/..")
        (self.folder / "repo/dists").rmdir()
        (self.folder / "repo/dists").symlink_to("gone")
        self.assertIn("repo/dists", self.expect(2, "repo"))

    def test_unreadable(self):
        self.expect(2, "missing")
        self.put("dists/Packages", BASE)
        (self.folder / "dists/closed").mkdir()
        (self.folder / "dists/closed").chmod(0)
        if os.geteuid() != 0:
            self.expect(2, "dists")
        (self.folder / "dists/closed").chmod(0o700)
        # One that can't be read isn't hidden by one that is fine, nor by one that is wrong.
        self.put("bad", before_depends(b"wrong"))
        self.expect(2, "dists/Packages", "missing", "bad")

    def test_calls(self):
        for words in [(), ("--check",), ("-x", "Packages"), ("",)]:
            self.expect(2, *words)
        for words in [("--help",), ("-h",), ("--version",)]:
            self.assertTrue(self.run_on(*words).stdout)
            self.expect(0, *words)

    def test_output_that_nobody_takes(self):
        self.put("Packages", BASE)
        self.put("bad", before_depends(b"wrong"))
        for name, status in [("Packages", 0), ("bad", 1)]:
            for redirect in [">/dev/full 2>&1", ">&- 2>&-", ">/dev/null 2>&1 </dev/null"]:
                run = subprocess.run(["bash", "-c", f'"$1" "$2" {redirect}', "bash", PROGRAM, name], cwd=self.folder, timeout=20)
                self.assertEqual(run.returncode, status, (name, redirect))

    def test_a_pipe_that_breaks_off(self):
        run = subprocess.run(["bash", "-o", "pipefail", "-c", '(cat && exit 17) | "$1" -', "bash", PROGRAM],
                             input=BASE, capture_output=True, timeout=20)
        self.assertEqual(run.returncode, 17)

    # gzip and xz

    def contents(self):
        chance = random.Random(SEED)
        words = [chance.randbytes(chance.randrange(1, 12)) for _ in range(300)]
        yield chance.randbytes(200000)
        yield b"".join(chance.choice(words) for _ in range(60000))
        yield b"a" * 300000 + chance.randbytes(70000) + b"ab" * 100000
        yield BASE * 3000

    def check_equal(self, plain, run, name):
        # A refusal must be caused by the plain input, with exactly the same diagnostics.
        self.assertEqual(run.returncode, plain.returncode, run)
        self.assertEqual(run.stderr, plain.stderr)
        if plain.returncode == 0:
            self.assertEqual(run.stdout, plain.stdout.rstrip(b"\n") + b", the same in " + name.encode() + b"\n")
        else:
            self.assertEqual(plain.returncode, 1, plain)
            self.assertRegex(plain.stderr, rb"^Packages:[0-9]+: package ")
            self.assertFalse(run.stdout)

    def same(self, packed, content, name):
        """The program compares the unpacked bytes with the plain file."""
        self.put("Packages", content)
        self.put(name, packed)
        self.check_equal(self.run_on("Packages"), self.run_on("Packages", name), name)
        (self.folder / name).unlink()

    def test_gzip_as_others_write_it(self):
        for content in self.contents():
            for level in [1, 6, 9]:
                self.same(gzip.compress(content, level), content, "Packages.gz")
            self.same(gzip.compress(content[:1000]) + gzip.compress(content[1000:]) + bytes(777), content, "Packages.gz")
            named = subprocess.run(["bash", "-c", "gzip -c Packages"], cwd=self.folder, capture_output=True, check=True).stdout
            self.same(named, content, "Packages.gz")

    def test_gzip_header_crc(self):
        body = gzip.compress(BASE)[10:]
        for flags, extra in [(2, b""), (31, b"\3\0abcname\0comment\0")]:
            header = b"\x1f\x8b\x08" + bytes([flags]) + bytes(6) + extra
            crc = (zlib.crc32(header) & 0xffff).to_bytes(2, "little")
            member = header + crc + body
            self.same(member, BASE, "Packages.gz")
            for at in [4, len(header) - 2, len(header), len(header) + 1]:
                bad = bytearray(member)
                bad[at] ^= 1
                for prefix in [b"", gzip.compress(b"")]:
                    self.put("Packages.gz", prefix + bad)
                    self.assertIn("damaged", self.expect(2, "Packages.gz"))
            self.put("Packages.gz", header + crc[:1])
            self.expect(2, "Packages.gz")

    @unittest.skipUnless(sys.platform == "linux", "needs Linux address space limits")
    def test_gzip_memory(self):
        import resource
        from speed import entry

        def run(limit, pipe=False):
            def restrict():
                resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
                resource.setrlimit(resource.RLIMIT_AS, (limit << 20, limit << 20))
            data = (self.folder / "Packages.gz").read_bytes() if pipe else None
            return subprocess.run([PROGRAM, "-" if pipe else "Packages.gz"], cwd=self.folder,
                                  preexec_fn=restrict, input=data, capture_output=True, timeout=30)

        with gzip.GzipFile(self.folder / "Packages.gz", "wb", compresslevel=1, mtime=0) as stream:
            for i in range(75_000):
                stream.write(entry(i))
        good = run(448)
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertIn(b"75000 packages", good.stdout)

        # The proved Linux executable maps 256 MiB for runtime tables. The
        # smaller limits leave too little for the output or the byte roles.
        for limit, pipe in ((268, False), (270, True), (304, False), (352, False)):
            with self.subTest(limit=limit, pipe=pipe):
                failed = run(limit, pipe)
                self.assertEqual(failed.returncode, 2, failed.stderr)
                self.assertIn(b"memory", failed.stderr)
                self.assertFalse(failed.stdout)

        # Neither padding nor another member leaves the first size at EOF.
        packed = (self.folder / "Packages.gz").read_bytes()
        for suffix in (bytes(777), gzip.compress(b"")):
            self.put("Packages.gz", packed + suffix)
            good = run(448)
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertIn(b"75000 packages", good.stdout)

    def test_many_gzip_members(self):
        # Each empty member takes 20 bytes. Only the last one holds a record.
        self.put("Packages.gz", gzip.compress(b"") * 300_000 + gzip.compress(BASE))
        self.expect(0, "Packages.gz")

        # A large last member says nothing about the size of the earlier ones.
        pieces = gzip.compress(BASE[:8]) + gzip.compress(b"") * 20_000
        tail = gzip.compress(BASE[8:] + b"\n" * (1 << 20))
        self.check(pieces + tail)
        self.check(pieces + tail[:-1], 2)

    def test_xz_dictionary(self):
        # Copy from 6001 bytes back. Advertise only 4096 bytes of history.
        word = random.Random(4).randbytes(3000).hex().encode()
        text = BASE.replace(b"sample", word + b" " + word)
        packed = bytearray(lzma.compress(text))
        self.assertEqual(packed[12:16], bytes([2, 0, 0x21, 1]))
        self.check(packed)
        packed[16] = 0
        packed[20:24] = zlib.crc32(packed[12:20]).to_bytes(4, "little")
        with self.assertRaises(lzma.LZMAError):
            lzma.decompress(packed)
        self.assertIn("damaged", self.check(packed, 2))
        self.check(lzma.compress(text, filters=[{"id": lzma.FILTER_LZMA2, "dict_size": 4096}]))

    def test_xz_as_others_write_it(self):
        chance = random.Random(SEED)
        for content in self.contents():
            for preset in [0, 6, 9 | lzma.PRESET_EXTREME]:
                for check in [lzma.CHECK_NONE, lzma.CHECK_CRC32, lzma.CHECK_CRC64]:
                    self.same(lzma.compress(content, preset=preset, check=check), content, "Packages.xz")
            for _ in range(8):
                lc = chance.randrange(5)
                options = {"id": lzma.FILTER_LZMA2, "lc": lc, "lp": chance.randrange(5 - lc), "pb": chance.randrange(5),
                           "dict_size": 1 << chance.randrange(12, 22), "nice_len": chance.randrange(4, 273)}
                self.same(lzma.compress(content, filters=[options]), content, "Packages.xz")
            self.same(lzma.compress(content[:5000]) + bytes(8) + lzma.compress(content[5000:]) + bytes(4), content, "Packages.xz")
            self.put("Packages", content)
            blocks = subprocess.run(["xz", "-c", "-T2", "--block-size=50000", "Packages"], cwd=self.folder, capture_output=True,
                                    check=True).stdout
            self.same(blocks, content, "Packages.xz")
        for options in [{"check": lzma.CHECK_SHA256}, {"filters": [{"id": lzma.FILTER_X86}, {"id": lzma.FILTER_LZMA2}]}]:
            self.put("Packages.xz", lzma.compress(BASE, **options))
            self.assertIn("ake it with", self.expect(2, "Packages.xz"))

    def test_damaged_archives(self):
        """Cut or changed anywhere, an archive is refused, or still unpacks to the same."""
        chance = random.Random(SEED)
        # Random bytes don't get smaller, so xz stores them as they are, and only its check value shows a change.
        for content in [b"".join(BASE.replace(b"1.0", b"%d" % i) for i in range(40)), chance.randbytes(3000)]:
            self.put("Packages", content)
            plain = self.run_on("Packages")
            for suffix, pack in FORMS[1:]:
                whole = pack(content)
                self.same(whole, content, "Packages" + suffix)
                for _ in range(300):
                    broken = bytearray(whole)
                    if chance.random() < 0.3:
                        del broken[chance.randrange(len(broken)):]
                    else:
                        broken[chance.randrange(len(broken))] ^= 1 << chance.randrange(8)
                    self.put("Packages" + suffix, bytes(broken))
                    run = self.run_on("Packages", "Packages" + suffix)
                    if run.returncode != 2:
                        self.check_equal(plain, run, "Packages" + suffix)

    def test_growth(self):
        """A small file may not fill the memory. Up to 512 MiB of content are read, as one member or as two."""
        most = 512 << 20
        lines = bytes(1 << 20).replace(b"\0", b"\n")

        def packed(pack, size):
            parts = [pack.compress(BASE)] + [pack.compress(lines) for _ in range((size - len(BASE)) >> 20)]
            return b"".join(parts) + pack.compress(b"\n" * ((size - len(BASE)) % (1 << 20))) + pack.flush()

        for name, new in [("Packages.gz", lambda: zlib.compressobj(6, zlib.DEFLATED, 31)), ("Packages.xz", lambda: lzma.LZMACompressor(preset=0))]:
            half = packed(new(), most // 2)
            for content, status in [(half + half, 0), (packed(new(), most), 0), (packed(new(), most + 1), 2), (half + packed(new(), most // 2 + 1), 2)]:
                self.assertLess(len(content), 1_100_000)
                self.put(name, content)
                said = self.expect(status, name)
                self.assertEqual("this unpacks to more than 512 MiB, so it was not read" in said, status == 2, said)
                self.assertNotIn("No index is that large", said)


if __name__ == "__main__":
    unittest.main()
