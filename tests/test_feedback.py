"""Cross-process verification on a real disposable checkout and a separate local journal."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import feedback
import handoff
import init_project_os

CLI = ROOT / "scripts" / "aios.py"
TASK = "private-T8"


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "fixture"
        self.root.mkdir()
        init_project_os.initialize(self.root, date="2026-01-18")
        self.git("init", "-q")
        self.doc = self.root / "Guide.md"
        self.doc.write_text("Version 1\n", encoding="utf8")
        self.commit()
        self.record()
        self.commit()

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=Example", "-c", "user.email=ci@example.org",
                        "-c", "core.autocrlf=false", *args], cwd=self.root, check=True, capture_output=True,
                       env={k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")})

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "test")

    def record(self, result="passed"):
        handoff.record_handoff(self.root, TASK, "private-claim", ["Guide.md"], "private-check", result)

    def invoke(self, *args, code=0, data=None):
        proc = subprocess.run([sys.executable, "-B", str(CLI), *args], cwd=self.root, capture_output=True,
                              input=data, timeout=30)
        self.assertEqual(proc.returncode, code, (proc.stdout[:250], proc.stderr[:260]))
        self.assertNotIn(b"Traceback", proc.stderr)
        if args[0] == "feedback":
            self.assertNotIn(b"private-", proc.stdout + proc.stderr)
        return json.loads(proc.stdout) if proc.stdout else None

    def summary(self, *args, **kwargs):
        return self.invoke("feedback", "--task", TASK, "--route", "verify", *args, **kwargs)

    def capture(self, key, binding, result, *args):
        return self.invoke("capture", "--task", TASK, "--check", key, "--bind", binding, "--apply", "--run",
                           *args, "--", sys.executable, "-I", "-B", "-c", "raise SystemExit(%d)" % result, code=result)

    def test_new_session_keeps_latest_failure_and_requires_current_context(self):
        first = self.summary("--strict", code=1)
        binding = first["bind"]
        self.assertEqual(["native", "docs"], [c["id"] for c in first["checks"]])
        for key in ("native", "docs"):
            self.capture(key, binding, 0)
        report = self.summary("--strict")
        self.assertEqual("verified", report["status"])
        self.assertFalse(report["authorized"])
        self.capture("docs", binding, 1)
        red = self.summary("--strict", code=1)
        self.assertEqual(("stop", "repair_check", 1), (red["status"], red["next_step"], red["regressions"]))
        self.capture("docs", binding, 0)
        self.assertEqual(1, self.summary("--strict")["recovered"])
        self.capture("docs", "f" * 64, 0)
        stale = self.summary("--strict", code=1)
        self.assertEqual("stale", stale["checks"][1]["state"])
        self.doc.write_text("Changed\n", encoding="utf8")
        self.assertEqual("refresh_handoff", self.summary()["next_step"])
        self.assertNotEqual(binding, self.summary()["bind"])

    def test_dirty_success_is_visible_but_not_reusable_and_failure_still_blocks(self):
        (self.root / "unrelated.txt").write_bytes(b"local change")
        first = self.summary()
        self.assertEqual((1, 1), (first["input_count"], first["matched_inputs"]))
        self.assertIsNone(first["checks"][0]["observed_result"])
        binding = first["bind"]
        self.capture("native", binding, 0)
        current = self.summary("--strict", code=1)
        row = current["checks"][0]
        self.assertEqual(("review", "pending", "passed"),
                         (current["status"], row["state"], row["observed_result"]))
        self.capture("native", binding, 1)
        failed = self.summary("--strict", code=1)
        self.assertEqual(("stop", "failed"), (failed["status"], failed["checks"][0]["state"]))
        self.capture("native", binding, 0)
        self.capture("other", binding, 1)
        extra = self.summary("--strict", code=1)
        self.assertEqual(("stop", 1, 0), (extra["status"], extra["extra"]["failed"], extra["recovered"]))
        self.doc.write_bytes(b"changed")
        changed = self.summary("--strict", code=1)
        self.assertEqual((1, 0), (changed["input_count"], changed["matched_inputs"]))
        self.assertIsNone(changed["checks"][0]["observed_result"])
        self.doc.unlink()
        self.assertEqual(0, self.summary()["matched_inputs"])

    def test_latest_formal_failure_outweighs_passing_partial_checks(self):
        binding = self.summary()["bind"]
        self.capture("accept", binding, 1, "--formal")
        for key in ("native", "docs"):
            self.capture(key, binding, 0)
        report = self.summary("--strict", code=1)
        self.assertEqual("stop", report["status"])
        self.assertEqual("failed", report["formal"])

    def test_gate_changes_and_new_noncurrent_packets_no_fallback(self):
        plain = self.summary()
        elevated = self.summary("--route", "operate", "--action", "deploy")
        self.assertTrue(elevated["requires_confirmation"])
        self.assertNotEqual(plain["bind"], elevated["bind"])
        self.record("pending")
        self.assertEqual("pending", self.summary()["relay"])
        absent = self.invoke("feedback", "--task", "OTHER", "--route", "verify")
        self.assertEqual(("missing", []), (absent["relay"], absent["checks"]))

    def test_preflight_not_taken_from_a_report_or_a_past_approval(self):
        demo = json.loads((ROOT / "examples/preflight.json").read_bytes())
        result = self.summary("--preflight-stdin", data=json.dumps(demo).encode())
        self.assertEqual("stop", result["status"])
        demo["facts"]["timeout_seconds"] = 180
        self.assertEqual("review", self.summary("--preflight-stdin", data=json.dumps(demo).encode())["status"])
        for invalid in (b"null", b'{"status":"ready"}', b'{"status":"ready","status":"stop"}'):
            self.summary("--preflight-stdin", code=2, data=invalid)

    def test_offline_example_and_report_cannot_overwrite(self):
        result = self.invoke("feedback", "--demo", "--html", "review.html", "--lang", "ru")
        self.assertTrue(result["demo"])
        self.assertEqual((1, 1), (result["regressions"], result["recovered"]))
        self.invoke("feedback", "--demo", "--html", "review.html", code=2)
        self.assertIn('lang="ru"', (self.root / "review.html").read_text(encoding="utf8"))
        self.invoke("feedback", "--target", ".", "--demo", code=2)
        self.assertFalse((self.root / ".agents/local/checks.jsonl").exists())
