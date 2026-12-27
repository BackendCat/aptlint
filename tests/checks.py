"""Check the scripts which decide whether the tests passed."""
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Checks(unittest.TestCase):
    def test_apt_failure_reaches_workflow(self):
        workflow = (ROOT / ".github/workflows/proved.yml").read_text()
        step, = (part for part in workflow.split("\n      - ") if "tests/apt.py " in part)
        script = textwrap.dedent(step.split("run: ", 1)[1].removeprefix("|\n").split("\n\n", 1)[0])
        with tempfile.TemporaryDirectory() as folder:
            summary = Path(folder) / "summary"
            run = subprocess.run(["bash", "-e", "-c", 'python() { echo table; return 37; }\n' + script],
                                 env=os.environ | {"GITHUB_STEP_SUMMARY": str(summary)})
            self.assertEqual(summary.read_text(), "table\n")
            self.assertEqual(run.returncode, 37)


if __name__ == "__main__":
    unittest.main()
