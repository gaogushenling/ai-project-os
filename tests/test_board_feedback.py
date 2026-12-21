"""Progress reports and machine evidence can disagree in the same checkout."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import board
import capture
import feedback
import handoff
import init_project_os

TASK = "DOC-1"
ROW = dict(id=TASK, owner="Writer", check="Review guide", files=["Guide.md"], writes=["Guide.md"])
REVIEW = dict(id="DOC-2", owner="Reviewer", check="Inspect final guide", files=["Guide.md"],
              writes=[], depends_on=[TASK])


class BoardFeedbackTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "fixture"
        self.root.mkdir()
        init_project_os.initialize(self.root, date="2026-01-18")
        self.doc = self.root / "Guide.md"
        self.doc.write_text("Example\n", encoding="utf8")
        for item in (ROW, REVIEW):
            handoff.record_handoff(self.root, item["id"], "Reported", item["files"], item["check"], "passed")
        for args in [("init", "-q"), ("add", "-A"), ("commit", "-qm", "test")]:
            self.git(*args)
        self.plan = {"schema_version": 1, "task": "DOC", "goal": "Review guide", "tasks": [ROW]}

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=Example", "-c", "user.email=example@example.org",
                        "-c", "core.autocrlf=false", *args], cwd=self.root, check=True, capture_output=True,
                       env={k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")})

    def inspect(self, *options, code=0):
        path = self.root.parent / "plan.json"
        path.write_text(json.dumps(self.plan), encoding="utf8")
        proc = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/aios.py"),
                               "board", "--plan", str(path), *options], cwd=self.root,
                              capture_output=True, timeout=45)
        self.assertEqual(code, proc.returncode, (proc.stdout[:200], proc.stderr))
        self.assertNotIn(b"Traceback", proc.stderr)
        if code == 2:
            self.assertFalse(proc.stdout)
            return
        return json.loads(proc.stdout)

    def run_check(self, key, binding, code, *options):
        proc = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/aios.py"), "capture",
                               "--task", TASK, "--check", key, "--bind", binding, "--apply", "--run",
                               *options, "--", sys.executable, "-I", "-B", "-c", "raise SystemExit(%d)" % code],
                              cwd=self.root, capture_output=True, timeout=30)
        self.assertEqual(code, proc.returncode, proc.stderr)

    def passing(self):
        binding = feedback.review(self.root, TASK, ["verify"])["bind"]
        for check in ("native", "docs"):
            self.run_check(check, binding, 0)
        return binding

    def test_old_project_keeps_report_semantics_until_verification_is_required(self):
        normal = self.inspect("--require-current")
        self.assertEqual("ready_for_review", normal["status"])
        self.assertEqual("unknown", normal["tasks"][0]["feedback"]["status"])
        strict = self.inspect("--require-verified", code=1)
        self.assertEqual("blocked", strict["status"])
        self.assertEqual([TASK], strict["actionable"])
        self.assertIn("Run checks", board.markdown(strict, "en"))
        self.assertFalse((self.root / capture.LEDGER).exists())

    def test_new_formal_outcome_changes_review_fingerprint(self):
        binding = self.passing()
        self.run_check("release", binding, 0, "--formal")
        before = self.inspect("--require-verified")["tasks"][0]["feedback"]
        self.run_check("release", binding, 1, "--formal")
        self.run_check("release", binding, 0, "--formal")
        after = self.inspect("--require-verified")["tasks"][0]["feedback"]
        self.assertEqual("verified", after["status"])
        self.assertNotEqual(before["checks_sha256"], after["checks_sha256"])

    def test_failure_beats_current_handoff_then_recovers(self):
        binding = self.passing()
        before = self.inspect("--require-verified")
        self.assertEqual("verified", before["tasks"][0]["feedback"]["status"])
        self.run_check("docs", binding, 1)
        self.plan["tasks"].append(REVIEW)
        red = self.inspect("--require-current", code=1)
        item, review = red["tasks"]
        self.assertEqual("current", item["status"])
        self.assertEqual(("stop", "repair_check"), (item["feedback"]["status"], item["feedback"]["next_step"]))
        self.assertEqual([TASK], review["blocked_by"])
        self.assertEqual([TASK], red["actionable"])
        self.assertFalse(item["feedback"]["authorized"])
        for lang, fail in (("zh", "失败"), ("en", "Failed"), ("ja", "失敗"), ("ru", "Ошибка")):
            self.assertIn(fail, board.markdown(red, lang))
        self.assertIn("Diagnose the failure", board.markdown(red, "en"))
        self.run_check("docs", binding, 0)
        self.assertEqual("ready_for_review", self.inspect("--require-current")["status"])
        self.assertEqual([REVIEW["id"]], self.inspect("--require-verified", code=1)["actionable"])

    def test_changing_route_or_workspace_cannot_reuse_prior_pass(self):
        self.passing()
        shifted = self.inspect("--route", "verify", "--route", "operate", "--require-current", code=1)
        measured = shifted["tasks"][0]["feedback"]
        self.assertTrue(measured["requires_confirmation"])
        self.assertIn("stale", measured["checks"].values())
        self.git("commit", "--allow-empty", "-qm", "new HEAD")
        stale = self.inspect("--require-current", code=1)
        self.assertIn("Stale checks", board.markdown(stale, "en"))
        (self.root / "scratch.md").write_text("draft", encoding="utf8")
        dirty = self.inspect("--require-current", code=1)
        self.assertEqual("review_workspace", dirty["tasks"][0]["feedback"]["next_step"])

    def test_formal_rejection_remains_visible(self):
        binding = self.passing()
        self.run_check("formal", binding, 1, "--formal")
        stopped = self.inspect("--require-current", code=1)
        self.assertEqual("failed", stopped["tasks"][0]["feedback"]["formal"])
        self.assertEqual("stop", stopped["tasks"][0]["feedback"]["status"])

    def test_lock_and_corruption_do_not_revert_to_report_only(self):
        lock = self.root / capture.LOCK
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.touch()
        self.inspect(code=2)
        lock.unlink()
        (self.root / capture.LEDGER).write_bytes(b"invalid\n")
        self.inspect(code=2)

    def test_first_capture_arriving_between_task_reads_is_not_missed(self):
        self.plan["tasks"].append(REVIEW)
        binding = feedback.review(self.root, TASK, ["verify"])["bind"]
        inspect_task = board.inspect_task
        captured = False

        def append(root, item):
            nonlocal captured
            if item["id"] == REVIEW["id"] and not captured:
                self.run_check("native", binding, 1)
                captured = True
            return inspect_task(root, item)

        with patch.object(board, "inspect_task", append):
            report = board.build(self.root, self.plan)
        self.assertEqual("blocked", report["status"])
        self.assertEqual("stop", report["tasks"][0]["feedback"]["status"])
