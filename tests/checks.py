"""Check the scripts which decide whether the tests passed."""
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest
from unittest.mock import patch

from apt import refuses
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

    def test_publisher(self):
        control = FAULTS[0][1]
        with self.assertRaisesRegex(RuntimeError, "127"):
            outcome(control, "exit 127")
        self.assertEqual(outcome(control, "> index"), "no packages")
        self.assertEqual(outcome(control, "exit 1"), "stops")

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
