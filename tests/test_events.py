"""The optional event adapter is a bounded local snapshot, not an action channel."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import events
from handoff import record_handoff


class EventTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "docs/ai/logs").mkdir(parents=True)
        self.plan = self.root / "private-plan.json"
        self.item = {"id": "PRIVATE-12", "owner": "private-person", "check": "private-check",
                     "files": ["private-file.md"], "writes": []}
        (self.root / self.item["files"][0]).write_text("private-content", encoding="utf-8")
        self.data = {"schema_version": 1, "task": "PRIVATE", "goal": "private-goal", "tasks": [self.item]}
        self.save()

    def save(self):
        self.plan.write_text(json.dumps(self.data), encoding="utf-8")

    def record(self, result="passed", **kwargs):
        record_handoff(self.root, self.item["id"], "private-summary", self.item["files"],
                       self.item["check"], result, **kwargs)

    def poll(self, **kwargs):
        return events.poll(self.root, self.plan, **kwargs)

    def cli(self, *args, code=0):
        out = io.StringIO()
        with redirect_stdout(out):
            result = events.main(["--target", str(self.root), "--plan", str(self.plan), *args])
        self.assertEqual(code, result)
        return out.getvalue()

    def test_same_cursor_suppresses_events_and_changes_recompute(self):
        self.record()
        first = self.poll()
        self.assertEqual("changed", first["status"])
        event, = first["events"]
        self.assertEqual(("board", "current", "unknown"), (event["source"], event["status"], event["feedback"]))
        self.assertEqual(first, self.poll())
        again = self.poll(since=first["digest"])
        self.assertEqual(("unchanged", [], first["digest"]), (again["status"], again["events"], again["digest"]))
        (self.root / self.item["files"][0]).write_text("new content", encoding="utf-8")
        latest = self.poll(since=first["digest"])
        changed, = latest["events"]
        self.assertEqual("changed", changed["status"])
        self.assertFalse(changed["current"])
        self.assertEqual(event["task_ref"], changed["task_ref"])
        self.assertNotEqual(event["event_id"], changed["event_id"])
        self.assertNotEqual(event["fingerprint"], changed["fingerprint"])
        self.assertNotEqual(first["digest"], latest["digest"])

    def test_flow_review_and_waiting_never_authorize(self):
        self.data["stages"] = {self.item["id"]: {"role": "qa", "skills": [], "mcp": [],
                                                 "deliverable": "private-report", "review_required": True}}
        self.save()
        self.record()
        event, = self.poll()["events"]
        self.assertEqual(("flow", "needs_review", False), (event["source"], event["state"], event["current"]))
        self.record("pending", next_step="private-next", event="needs_approval")
        waiting, = self.poll()["events"]
        self.assertEqual(("needs_approval", "paused"), (waiting["coordination"], waiting["state"]))
        self.assertFalse(waiting["authorized"])
        self.assertNotIn("private", json.dumps(waiting).lower())

    def test_strict_event_consumer_requires_measurement(self):
        self.record()
        report = self.poll()
        self.assertTrue(report["events"][0]["current"])
        strict = json.loads(self.cli("--require-verified", "--since", report["digest"]))
        self.assertTrue(strict["require_verified"])
        self.assertFalse(strict["events"][0]["current"])
        self.assertEqual("unknown", strict["events"][0]["feedback"])

    def test_jsonl_ends_with_cursor_and_exports_only_whitelisted_data(self):
        self.record()
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with patch("socket.socket", side_effect=AssertionError("No network")), \
             patch("subprocess.run", side_effect=AssertionError("No commands from a plan")):
            text = self.cli("--format", "jsonl")
        self.assertNotIn("private", text.lower())
        self.assertNotIn(str(self.root), text)
        event, meta = map(json.loads, text.splitlines())
        self.assertEqual(("task.state", "snapshot", 1), (event["kind"], meta["kind"], meta["count"]))
        self.assertEqual({"schema_version", "advisory_only", "authorized", "kind", "source", "task_ref", "event_id",
                          "fingerprint", "status", "state", "current", "feedback", "coordination", "blocked",
                          "conflict"}, set(event))
        for row in (event, meta):
            self.assertTrue(row["advisory_only"])
            self.assertFalse(row["authorized"])
        same = json.loads(self.cli("--format", "jsonl", "--since", meta["digest"]))
        self.assertEqual("unchanged", same["status"])
        named = json.loads(self.cli("--include-ids", "--since", meta["digest"]))
        self.assertEqual([{**event, "task_id": self.item["id"]}], named["events"])
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_reorder_does_not_create_events_and_failures_converge(self):
        self.data["tasks"].append({**self.item, "id": "PRIVATE-13"})
        self.save()
        first = self.poll()
        self.data["tasks"].reverse()
        self.save()
        self.assertEqual(first, self.poll())
        self.record("failed")
        failed = self.poll(since=first["digest"])
        self.assertEqual(2, len(failed["events"]))
        self.assertEqual({"failed", "missing"}, {event["status"] for event in failed["events"]})

        def ids(snapshot):
            return {event["event_id"] for event in snapshot["events"]}

        self.assertEqual(1, len(ids(first) & ids(failed)))
        self.assertEqual([], self.poll(since=failed["digest"])["events"])
        self.record()
        repaired = self.poll(since=failed["digest"])
        self.assertEqual({"current", "missing"}, {event["status"] for event in repaired["events"]})

    def test_path_like_or_credential_like_ids_cannot_be_exported(self):
        for key in ("private/branch", "private.env", "sk-private123"):
            self.item["id"] = key
            self.save()
            self.assertNotIn("private", self.cli().lower())
            error = self.poll(include_ids=True)
            self.assertEqual(("error", "unsafe-id", [], None),
                             (error["status"], error["error"], error["events"], error["digest"]))

    def test_invalid_data_emits_no_partial_snapshot_or_private_diagnostics(self):
        for args in (["--since", "private-token"], ["--since", "A" * 64]):
            result = json.loads(self.cli(*args, code=2))
            self.assertEqual("invalid-cursor", result["error"])
        for raw in ('{"private":0,"private":1}', '{"stages":[]}', 'null', "private"):
            self.plan.write_text(raw, encoding="utf-8")
            text = self.cli("--format", "jsonl", code=2)
            self.assertNotIn("private", text)
            error = json.loads(text)
            self.assertEqual(("error", None), (error["status"], error["digest"]))
        self.save()
        self.data["tasks"].append({**self.item, "id": "PRIVATE-13", "depends_on": ["PRIVATE-14"]})
        self.save()
        failed = self.poll()
        self.assertEqual(("error", None, []), (failed["status"], failed["digest"], failed["events"]))

    def test_rework_and_new_handoff_restore_owner_visibility(self):
        reviewer = {**self.item, "id": "PRIVATE-13", "depends_on": [self.item["id"]]}
        self.data["tasks"].append(reviewer)
        self.save()
        self.record()
        record_handoff(self.root, reviewer["id"], "private-feedback", reviewer["files"],
                       reviewer["check"], "failed", return_to=self.item["id"])
        report = self.poll(include_ids=True)
        rows = {item["task_id"]: item for item in report["events"]}
        self.assertEqual("rework", rows[self.item["id"]]["status"])
        self.assertTrue(rows[reviewer["id"]]["blocked"])
        self.assertFalse(any(item["authorized"] for item in report["events"]))
        self.record()
        latest = self.poll(include_ids=True, since=report["digest"])
        corrected = {item["task_id"]: item for item in latest["events"]}
        self.assertEqual("current", corrected[self.item["id"]]["status"])
        self.assertEqual("failed", corrected[reviewer["id"]]["status"])

    def test_local_lock_or_unexpected_state_cannot_leak_data(self):
        lock = self.root / ".agents/local/checks.jsonl.lock"
        lock.parent.mkdir(parents=True)
        lock.write_text("private-marker", encoding="utf-8")
        report = self.poll()
        self.assertEqual(("error", [], None), (report["status"], report["events"], report["digest"]))
        self.assertNotIn("private", json.dumps(report))
        self.assertTrue(lock.exists())
        invalid = {"task": "PRIVATE", "tasks": [{"id": "PRIVATE-12", "status": "private-body",
                                                  "feedback": {"status": "unknown"}}]}
        with patch.object(events.flow, "build", return_value=invalid):
            text = self.cli(code=2)
        self.assertNotIn("private", text.lower())
        self.assertEqual([], json.loads(text)["events"])

    def test_same_state_new_evidence_and_removed_tasks_replace_the_snapshot(self):
        self.record()
        self.data["tasks"].append({**self.item, "id": "PRIVATE-99"})
        self.save()
        before = self.poll()
        first = next(e for e in before["events"] if e["current"])
        record_handoff(self.root, self.item["id"], "private-replacement", self.item["files"],
                       self.item["check"], "passed")
        self.data["tasks"].pop()
        self.save()
        replaced = self.poll(since=before["digest"])
        last, = replaced["events"]
        self.assertEqual(1, replaced["count"])
        self.assertEqual(first["status"], last["status"])
        self.assertEqual(first["task_ref"], last["task_ref"])
        self.assertNotEqual(first["event_id"], last["event_id"])
        self.assertNotIn("private", json.dumps(replaced).lower())
