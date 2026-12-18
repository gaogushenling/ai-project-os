"""Exercise the opt-in guard on an actual checkout and separate tool associations from outcomes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import capture
import learn
import observations


STATE = {"head": "a" * 40, "dirty": False}
BIND = "b" * 64


def row(i, **changes):
    return {**STATE, "end_head": STATE["head"], "end_dirty": False, "formal": False, "task": "T",
            "check": "ui", "bind": BIND, "evidence": f"{i:064x}", "output_sha256": "f" * 64,
            "result": "failed", "timed_out": False, "exit_code": 1, "duration_ms": 125, **changes}


class LearnTests(unittest.TestCase):
    def test_guard_prevents_execution_and_preserves_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
            (root / ".gitignore").write_text("/.agents/local/\n", encoding="utf8")
            for cmd in (["init", "-q"], ["add", ".gitignore"], ["commit", "-qm", "base"]):
                subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=t@example.invalid",
                                "-c", "core.hooksPath=.disabled", "-c", "commit.gpgSign=false", *cmd],
                               check=True, cwd=root, capture_output=True, env=env)

            def cli(*args, code=0):
                p = subprocess.run([sys.executable, "-B", ROOT / "scripts/aios.py", *args],
                                   cwd=root, capture_output=True, timeout=30, env=env)
                self.assertEqual(code, p.returncode, (p.stdout[:300], p.stderr[:220]))
                self.assertNotIn(b"Traceback", p.stderr)
                self.assertNotIn(b"private-marker", p.stdout)
                return json.loads(p.stdout)

            args = ("capture", "--task", "T", "--check", "ui", "--run", "--apply", "--retry-limit", "1")
            program = ("--", sys.executable, "-B", "-c")
            side_effect = "open('private-marker','w').close()"
            cli(*args, *program, side_effect, code=2)
            first = cli(*args, "--bind", BIND, *program, "raise SystemExit(1)", code=1)["record"]
            journal = root / capture.LEDGER
            original = journal.read_bytes()
            self.assertEqual("pause", cli("learn", "--retry-limit", "1", "--strict", code=1)["status"])
            blocked = cli(*args, "--bind", BIND, *program, side_effect, code=2)
            self.assertEqual("retry-limit-reached", blocked["code"])
            self.assertFalse((root / "private-marker").exists())
            self.assertFalse((root / capture.LOCK).exists())
            self.assertEqual(original, journal.read_bytes())
            cli(*args, "--bind", "d" * 64, *program, "pass")
            mapping = root / ".agents/local/tools.json"
            mapping.write_text(json.dumps({"schema_version": 1, "tools": [
                {"type": "skill", "id": "test", "evidence": [first["evidence"]]}]}), encoding="utf8")
            result = cli("learn", "--tools", mapping, "--retry-limit", "1", "--strict")
            self.assertEqual(1, result["tools"][0]["failed"])
            self.assertEqual((1, 0), (result["checks"][0]["failures"], result["checks"][0]["streak"]))
            journal.write_bytes(original.replace(b'"exit_code":1', b'"exit_code":3'))
            self.assertEqual("blocked", cli("learn", code=2)["status"])

    def test_retry_identity_and_unknown_causes(self):
        items = [row(i) for i in range(3)]

        def check(changes=None, state=STATE):
            rows = [*items, row(4, **changes)] if changes else items
            return learn.report(rows, [], state, None)

        self.assertEqual("pause", check()["status"])
        self.assertEqual("hypothesis", check()["checks"][0]["confidence"])
        self.assertTrue(check()["proposals"][0]["requires_review"])
        for change in ({"output_sha256": "d"*64}, {"exit_code": 4}, {"bind": None}, {"bind": "e"*64},
                       {"result": "passed", "exit_code": 0}, {"timed_out": True, "result": "pending"}):
            with self.subTest(change=change):
                self.assertNotEqual("pause", check(change)["status"])
        self.assertEqual("pause", check({"check": "native"})["status"])
        self.assertEqual("pause", check({"formal": True})["status"])
        self.assertEqual("review", check(state={**STATE, "head": "2"*40})["status"])
        self.assertEqual("review", check(state={**STATE, "dirty": True})["status"])
        self.assertEqual(("unknown", "unknown"), learn.diagnose(row(4, check="custom"))[:2])
        timeouts = [row(i, timed_out=True, result="pending") for i in range(3)]
        report = learn.report(timeouts, [], STATE, None)
        self.assertEqual(("pause", "timeout"), (report["status"], report["checks"][0]["area"]))

    def test_failure_families_ignore_copies_replays_and_demos(self):
        event = {"date": "2026-01-01", "task": "T", "kind": "observed",
                 "failures": ["ui-focus"], "evidence": "a" * 64}
        others = [event, event.copy(), {**event, "kind": "demo", "evidence": "b"*64},
                  {**event, "kind": "replay", "evidence": "c"*64}]
        self.assertFalse(learn.report([], others, STATE, None)["recurring"])
        others.append({**event, "task": observations.task_key("T"), "evidence": "d"*64})
        report = learn.report([], others, STATE, None, task="T")
        self.assertEqual(2, report["recurring"][0]["incidents"])
        self.assertEqual(1, report["recurring"][0]["tasks"])
        self.assertFalse(report["authorized"])
        self.assertTrue({"verify", "rollback", "scope", "evidence"} <= report["proposals"][0].keys())
        self.assertFalse(learn.report([], others, STATE, None, task="other")["proposals"])

    def test_tool_evidence_is_checked_and_retry_count_is_not_task_count(self):
        rows = [row(1), row(2, task="U"), row(3, task="V", result="pending"), row(4, result="passed")]
        tool = {"id": "browser", "type": "mcp", "evidence": [r["evidence"] for r in rows]}
        mapping = {"schema_version": 1, "tools": [tool, {"id": "review", "type": "skill", "evidence": []}]}
        browser, review = learn.report(rows, [], STATE, mapping)["tools"]
        self.assertEqual((2, 1, 1), (browser["failed"], browser["passed"], browser["pending"]))
        self.assertEqual((1, 3), (browser["pass_rate"]["numerator"], browser["pass_rate"]["denominator"]))
        self.assertEqual(("low_sample", 2), (browser["coverage"], browser["measured_tasks"]))
        self.assertEqual("unmeasured", review["coverage"])
        self.assertIsNone(review["duration_ms"])
        self.assertIsNone(review["pass_rate"]["rate"])
        self.assertEqual(2, learn.report(rows, [], STATE, mapping, task="T")["tools"][0]["runs"])
        rows[2]["result"] = "failed"
        self.assertEqual("observed", learn.report(rows, [], STATE, mapping)["tools"][0]["coverage"])
        for ids in (["a"*64], [rows[0]["evidence"]] * 2):
            with self.assertRaises(ValueError):
                learn.report(rows, [], STATE, {"schema_version": 1, "tools": [{**tool, "evidence": ids}]})

    def test_demo_is_separate(self):
        report = learn.demo(3)
        self.assertEqual("demo", report["kind"])
        self.assertEqual("pause", report["status"])
        self.assertEqual("low_sample", report["tools"][0]["coverage"])
        self.assertEqual("unmeasured", report["tools"][1]["coverage"])
