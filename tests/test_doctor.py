"""Exercise adoption status separately from project data validation."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class DoctorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "sample"
        self.root.mkdir()

    def run_cli(self, command, *args):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / command), "--target", str(self.root), *args],
            capture_output=True, text=True,
        )

    def doctor(self, status="partial"):
        result = self.run_cli("doctor.py", "--format", "json")
        self.assertEqual(result.returncode, 0 if status == "ready" else 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], status)
        self.assertNotIn(str(self.root), result.stdout)
        self.assertTrue(report["actions"] or status == "ready")
        return report["checks"]

    def git(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        subprocess.run(
            ["git", "-c", "user.name=Tester", "-c", "user.email=test@example.org",
             "-c", "commit.gpgSign=false", "-c", "core.hooksPath=disabled-hooks", *args],
            cwd=self.root, capture_output=True, check=True, env=env,
        )

    def test_missing_layer_and_preserved_native_entry(self):
        self.assertEqual(self.doctor()["data"]["status"], "failed")
        entry = self.root / "AGENTS.md"
        entry.write_text("private-marker", encoding="utf-8")
        self.run_cli("init_project_os.py").check_returncode()
        checks = self.doctor()
        self.assertEqual(checks["entry"]["status"], "unconfirmed")
        self.assertEqual(checks["data"]["status"], "warnings")
        self.assertNotIn("private-marker", str(checks))
        self.assertIn("aios.py bridge", self.run_cli("doctor.py").stdout)
        self.assertEqual(entry.read_bytes(), b"private-marker")

    @unittest.skipUnless(shutil.which("git"), "Git required")
    def test_own_root_commit_and_unrecorded_edits(self):
        self.git("init", "-q", "..")
        self.run_cli("init_project_os.py").check_returncode()
        project = self.root / "docs/ai/project.json"
        facts = json.loads(project.read_bytes())
        facts["project"]["summary"] = "Example"
        facts["commands"] = {"test": "python -m unittest"}
        facts["quality_gates"] = ["unit tests"]
        project.write_text(json.dumps(facts), encoding="utf-8")
        checks = self.doctor()
        self.assertEqual(checks["data"]["status"], "passed")
        self.assertEqual(checks["entry"]["status"], "linked")
        self.assertNotEqual(checks["git"]["status"], "root")
        self.git("init", "-q")
        self.git("add", "AGENTS.md")
        self.git("commit", "-qm", "entry only")
        self.assertEqual(self.doctor()["records"]["status"], "pending")
        self.git("add", ".gitignore", ".agents", "docs")
        self.assertEqual(self.doctor()["records"]["status"], "pending")
        self.git("commit", "-qm", "layer")
        (self.root / "unrelated.txt").write_text("unrelated", encoding="utf-8")
        self.assertEqual(self.doctor("ready")["records"]["status"], "committed")
        log = self.root / "docs/ai/logs/2001-01-01.md"
        log.write_text("new note", encoding="utf-8")
        self.assertEqual(self.doctor()["records"]["status"], "pending")
        self.git("add", "docs")
        self.git("commit", "-qm", "log")
        log.write_text("changed", encoding="utf-8")
        self.assertEqual(self.doctor()["records"]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
