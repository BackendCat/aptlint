"""Check the scripts which decide whether the tests passed."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from unittest.mock import patch

from apt import compare, refuses
from tools import FAULTS, outcome

ROOT = Path(__file__).resolve().parents[1]


class Checks(unittest.TestCase):
    def test_refusals(self):
        for code in (0, 1, 2, -11):
            with patch("subprocess.run", return_value=subprocess.CompletedProcess([], code, stderr=b"test")):
                if code in (0, 1):
                    self.assertEqual(refuses("aptlint", "index"), code == 1)
                else:
                    with self.assertRaisesRegex(RuntimeError, f"exited {code}"):
                        refuses("aptlint", "index")

    def test_apt_comparison(self):
        for title, result in [("empty Depends", "0 0 0 100"), ("empty Depends", "100 0 0 0"),
                              ("empty Depends", "0 139 0 0"), ("untouched", "0 139 1 0")]:
            row = title + "\t" + result.replace(" ", "\t") + "\t\n"
            with self.subTest(title=title, result=result), redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(SystemExit, title):
                    compare({title: False}, row)

    def test_script_directories(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for script in ["tests/archive.sh", "tests/refused/run.sh"]:
                with self.subTest(script=script):
                    for name in ("right", "wrong"):
                        (root / name / script).parent.mkdir(parents=True, exist_ok=True)
                    # Stop as soon as the script has chosen the tree to test.
                    before, cd = (ROOT / script).read_text().split('cd "$(dirname', 1)
                    (root / "right" / script).write_text(before + 'cd "$(dirname' + cd.splitlines()[0] + "\npwd\n")
                    run = subprocess.run(["bash", script], cwd=root / "right", capture_output=True,
                                         env=os.environ | {"CDPATH": str(root / "wrong")}, timeout=10, check=True)
                    self.assertEqual(run.stdout.decode().splitlines(), [str(root / "right")])

    def test_release_checkout(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            other = root / "other"
            for checkout in [root, other]:
                (checkout / "tools").mkdir(parents=True)
            for name in ["release.sh", "licenses.sh"]:
                shutil.copy(ROOT / "tools" / name, root / "tools")
            (root / "MODULE.bazel").write_text('    version = "1.2.3",\n')
            git = root / "git"
            git.write_text("#!/bin/sh\nexit 53\n")
            git.chmod(0o755)
            env = os.environ | {"PATH": folder + os.pathsep + os.environ["PATH"]}
            for cdpath in ["", str(other)]:
                with self.subTest(cdpath=cdpath):
                    run = subprocess.run(["bash", "tools/release.sh", "1.2.3", "./missing"], cwd=root,
                                         capture_output=True, env=env | {"CDPATH": cdpath}, timeout=10)
                    self.assertEqual(run.returncode, 53, run)
            # The first licence is enough to distinguish the two trees.
            upstream = root / ".cache/upstream"
            upstream.mkdir(parents=True)
            (upstream / "LICENSE").write_text("From the intended source tree.\n")
            run = subprocess.run(["bash", "tools/licenses.sh"], cwd=root, capture_output=True,
                                 env=env | {"CDPATH": str(other)}, timeout=10)
            self.assertIn(b"From the intended source tree.", run.stdout)

    def test_publisher(self):
        control = FAULTS[0][1]
        with self.assertRaisesRegex(RuntimeError, "127"):
            outcome(control, "exit 127")
        self.assertEqual(outcome(control, "> index"), "no packages")
        self.assertEqual(outcome(control, "exit 1"), "stops")

    def test_interrupted_mutation(self):
        patch_name = "tests/refused/tests/empty-repository-is-fine.patch"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ["cli", "src", "proofs", "specs"]:
                shutil.copytree(ROOT / name, root / name)
            (root / patch_name).parent.mkdir(parents=True)
            for name in ["BUILD.bazel", patch_name, "tests/refused/run.sh", "tests/refused/expected"]:
                shutil.copy(ROOT / name, root / name)
            # A clean baseline, followed by the simulated outcome for the mutant.
            fake = root / "python3"
            fake.write_text('#!/bin/bash\n'
                            'cmp -s cli/src/main.rt tests/refused/work/src/main.rt && exit 0\n'
                            'echo "$REPORT"\nexit "$STATUS"\n')
            fake.chmod(0o755)
            env = os.environ | {"PATH": folder + os.pathsep + os.environ["PATH"], "RATTLE_BUILD": "/usr/bin/true"}
            report = "FAIL: test_nothing_at_all (Program.test_nothing_at_all)\nFAILED (failures=1)"
            for status, output, expected in [(130, report, 1), (1, "", 1), (1, report, 0),
                                             (1, report.replace("nothing_at_all", "staged"), 1)]:
                run = subprocess.run([root / "tests/refused/run.sh", patch_name], cwd=root, capture_output=True,
                                     env=env | {"STATUS": str(status), "REPORT": output}, timeout=15)
                self.assertEqual(run.returncode, expected, run)

    def test_producer_names_the_set(self):
        # A retry of a native job may use answers recorded in a previous attempt.
        text = (ROOT / ".github/workflows/unproved.yml").read_text()
        text = re.sub(r"(^| +)#.*", "", text, flags=re.M)
        blocks = re.findall(r"^( +)([a-z-]+):\n((?:\1 +.*\n| *\n)+)", text, re.M)
        jobs = {name: [line.strip() for line in body.splitlines()] for _, name, body in blocks}
        self.assertIn("answers: ${{ steps.record.outputs.answers }}", jobs["answers"])
        self.assertIn("- id: record", jobs["answers"])
        for job, needs in [("native", {"answers"}), ("attest-extras", {"answers", "native"}),
                           ("attach-extras", {"answers", "attest-extras"})]:
            line, = (line for line in jobs[job] if line.startswith("needs:"))
            self.assertLessEqual(needs, set(re.findall(r"[\w-]+", line.removeprefix("needs:"))))
            self.assertIn("answers: ${{ needs.answers.outputs.answers }}", jobs[job])
        pins = re.findall(r"uses: BackendCat/rattle-prebuilt/portable[^@\n]*@(\S+)", text)
        self.assertEqual(len(set(pins)), 1)
        self.assertRegex(pins[0], r"^[0-9a-f]{40}$")
        self.assertNotIn("run_attempt", text)

    def test_apt_failure_reaches_workflow(self):
        workflow = (ROOT / ".github/workflows/proved.yml").read_text()
        step, = (part for part in workflow.split("\n      - ") if "tests/apt.py " in part)
        script = textwrap.dedent(step.split("run: ", 1)[1].removeprefix("|\n").split("\n\n", 1)[0])
        with tempfile.TemporaryDirectory() as folder:
            summary = Path(folder) / "summary"
            run = subprocess.run(["bash", "-e", "-c", 'python() { echo table; return 37; }\n' + script],
                                 env=os.environ | {"GITHUB_STEP_SUMMARY": str(summary)}, capture_output=True)
            self.assertEqual(summary.read_text(), "table\n")
            self.assertEqual(run.returncode, 37)


if __name__ == "__main__":
    unittest.main()
