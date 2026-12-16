"""Prevent false success across live checks, caller-supplied scopes and independent Git roots."""

from datetime import datetime, timezone
import json
import unittest

if __package__:
    from . import test_feedback as base
else:
    import test_feedback as base


class FeedbackEdgeTests(unittest.TestCase):
    # Reuse the real checkout and CLI harness without rediscovering the original tests.
    setUp = base.FeedbackTests.setUp
    git = base.FeedbackTests.git
    commit = base.FeedbackTests.commit
    record = base.FeedbackTests.record
    invoke = base.FeedbackTests.invoke
    summary = base.FeedbackTests.summary
    capture = base.FeedbackTests.capture

    def ready(self):
        plan = self.summary("--strict", code=1)
        for check in plan["checks"]:
            self.capture(check["id"], plan["bind"], 0)
        self.assertEqual("verified", self.summary("--strict")["status"])
        return plan["bind"]

    def test_extra_failure_stops_until_rechecked_without_exposing_its_name(self):
        binding = self.ready()
        self.capture("private-lint", binding, 1)
        page = self.root / ".agents/local/report.html"
        report = self.summary("--strict", "--html", str(page), code=1)
        self.assertEqual("stop", report["status"])
        self.assertEqual(1, report["extra"]["failed"])
        self.assertNotIn("private-", page.read_text(encoding="utf-8"))
        self.capture("private-lint", binding, 0)
        recovered = self.summary("--strict")
        self.assertEqual("verified", recovered["status"])
        self.assertEqual(0, recovered["extra"]["failed"])

    def test_busy_journal_cannot_reuse_last_completed_pass(self):
        self.ready()
        lock = self.root / ".agents/local/checks.jsonl.lock"
        lock.write_bytes(b"in progress")
        self.summary("--strict", code=2)
        self.assertEqual(b"in progress", lock.read_bytes())

    def test_scope_must_match_each_independently_supplied_dimension(self):
        day = datetime.now(timezone.utc).date().isoformat()
        scope = {"repo": "app", "platform": "linux", "action": "change"}
        rule = {**scope, "id": "suite", "require": {"ok": True}, "advice": "Check suite",
                "history": [{"run": "r1", "date": day, "result": "passed", "evidence": "a" * 64}]}
        data = json.dumps({**scope, "as_of": day, "facts": {"ok": True}, "rules": [rule]}).encode()
        valid = self.summary("--preflight-stdin", "--scope", *scope.values(), data=data)
        self.assertEqual("ready", valid["preflight"])
        for key in scope:
            with self.subTest(key=key):
                mismatch = {**scope, key: "other"}
                self.summary("--preflight-stdin", "--scope", *mismatch.values(), data=data, code=2)

    def test_unrelated_child_commit_invalidates_checks_with_identical_selected_bytes(self):
        child = self.root / "component"
        child.mkdir()
        self.git("-C", child, "init", "-q")
        guide = child / "Guide.md"
        guide.write_bytes(b"Selected evidence\n")
        self.git("-C", child, "add", "Guide.md")
        self.git("-C", child, "commit", "-qm", "base")
        with (self.root / ".gitignore").open("a", encoding="utf-8") as rules:
            rules.write("\n/component/\n")
        project = self.root / "docs/ai/project.json"
        data = json.loads(project.read_bytes())
        data["repositories"].append({"path": "component", "role": "independent_repository"})
        project.write_text(json.dumps(data), encoding="utf-8")
        base.handoff.record_handoff(self.root, base.TASK, "private-followup", ["Guide.md", "component/Guide.md"],
                                    "private-check", "passed")
        self.commit()
        before = self.summary()
        self.assertEqual("current", before["relay"])
        self.assertEqual(2, before["repositories"])
        self.assertIn("integration", [row["id"] for row in before["checks"]])
        self.capture("native", before["bind"], 0)
        self.assertEqual("passed", self.summary()["checks"][0]["state"])
        (child / "other.txt").write_bytes(b"New content in an unrelated file\n")
        dirty = self.summary("--strict", code=1)
        self.assertTrue(dirty["dirty"])
        self.assertNotEqual(before["bind"], dirty["bind"])
        self.capture("native", dirty["bind"], 0)
        self.capture("extra", dirty["bind"], 0)
        self.capture("accept", dirty["bind"], 0, "--formal")
        check = self.summary("--strict", code=1)
        self.assertEqual(("review", "pending", 1), (check["status"], check["formal"], check["extra"]["pending"]))
        row = check["checks"][0]
        self.assertEqual(("pending", "passed"), (row["state"], row["observed_result"]))
        self.git("-C", child, "add", "other.txt")
        self.git("-C", child, "commit", "-qm", "next")
        after = self.summary("--strict", code=1)
        self.assertEqual("current", after["relay"])
        self.assertFalse(after["dirty"])
        self.assertNotEqual(before["bind"], after["bind"])
        self.assertNotEqual(dirty["bind"], after["bind"])
        self.assertEqual("stale", after["checks"][0]["state"])


if __name__ == "__main__":
    unittest.main()
