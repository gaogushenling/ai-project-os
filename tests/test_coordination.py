"""Retry ordering and review ownership on the same durable task IDs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from scripts import capture

from scripts import board, handoff, relay


class CoordinationTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        (self.root / handoff.LOGS).mkdir(parents=True)
        self.data = json.loads((Path(__file__).resolve().parents[1] / "examples/board.json").read_bytes())
        self.items = board.parse_plan(self.data)[0]
        for item in self.items.values():
            for name in item["files"]:
                path = self.root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"line one\nline two\n")

    def add(self, name, result="passed", **kwargs):
        item = self.items["EXPORT-1-" + name]
        return handoff.record_handoff(self.root, item["id"], "Report", item["files"],
                                      item["check"], result, **kwargs)

    def view(self):
        return board.build(self.root, self.data)

    def test_late_receipt_cannot_replace_active_round(self):
        self.add("api", "failed", attempt=2)
        self.add("api", attempt=1)
        self.assertEqual("failed", relay.latest(self.root, "EXPORT-1-api")[0])
        self.assertEqual(2, self.view()["tasks"][0]["attempt"])
        self.add("api", attempt=2)
        self.assertEqual("current", relay.latest(self.root, "EXPORT-1-api")[0])

    def test_review_targets_owner_then_returns_to_reviewer(self):
        self.add("api")
        self.add("ui")
        self.add("review", "failed", return_to="EXPORT-1-api", why="Missing filter",
                 review_file="api/export.py", line=1, end_line=2)
        first = self.view()
        self.assertEqual(["EXPORT-1-api"], first["actionable"])
        self.assertTrue(first["tasks"][1]["current"])
        self.assertEqual(["EXPORT-1-review"], first["tasks"][0]["rework_from"])
        self.assertEqual(2, first["tasks"][2]["review"]["end_line"])
        self.add("api", attempt=2)
        self.assertEqual(["EXPORT-1-review"], self.view()["actionable"])
        self.add("review")
        self.assertEqual("ready_for_review", self.view()["status"])

    def test_malformed_tip_blocks_and_lower_attempt_does_not_reappear(self):
        self.add("ui", "failed", attempt=4)
        info = self.add("ui", attempt=2)
        with (self.root / info["path"]).open("ab") as f:
            f.write(b"- [handoff:EXPORT-1-ui] @aios-v1 {\n")
        self.assertEqual("unavailable", relay.latest(self.root, "EXPORT-1-ui")[0])

    def test_takeover_and_attention_are_advisory(self):
        self.add("api", "pending", attempt=2, owner="B", event="takeover")
        self.add("api", "pending", attempt=2, owner="B", event="needs_approval")
        self.add("api", attempt=1, owner="A")
        view = self.view()
        self.assertEqual("B", view["tasks"][0]["owner"])
        self.assertEqual("needs_approval", view["attention"][0]["reason"])
        self.assertFalse(view["tasks"][0]["feedback"]["authorized"])
        self.assertNotIn("EXPORT-1-api", view["actionable"])

    def test_unattributed_or_contested_round_fails_closed(self):
        self.add("api", attempt=1, owner="A")
        self.add("api", attempt=1, owner="B")
        self.assertEqual("unavailable", relay.latest(self.root, "EXPORT-1-api")[0])
        self.add("api", attempt=2, owner="B")
        self.add("api")
        self.add("api", attempt=1, owner="A")
        self.assertEqual("unavailable", relay.latest(self.root, "EXPORT-1-api")[0])
        self.add("api", attempt=3, owner="B")
        self.assertEqual("current", relay.latest(self.root, "EXPORT-1-api")[0])

    def test_measured_review_skips_clean_drivers_and_submodules(self):
        for results in ([b"H 100644 object 0\tfile\0", b"file\0filter\0external\0"],
                        [b"H 160000 object 0\tmodule\0"]):
            with patch.object(capture, "git", side_effect=[b"a" * 40 + b"\n", *results]) as git:
                with self.assertRaises(capture.CaptureError):
                    capture.state(self.root)
                self.assertFalse(any("status" in call.args for call in git.call_args_list))

    def test_review_cannot_approve_its_own_unresolved_return(self):
        self.add("api", "pending", event="takeover", owner="B", attempt=2)
        self.add("api", attempt=2)
        self.add("ui")
        self.add("review", "failed", attempt=2, return_to="EXPORT-1-api")
        self.add("review", attempt=3)
        self.assertEqual(["EXPORT-1-api"], self.view()["actionable"])
        self.assertEqual("B", self.view()["tasks"][0]["owner"])
        self.add("api", attempt=3)
        self.assertEqual(["EXPORT-1-review"], self.view()["actionable"])
        self.add("review", attempt=4)
        self.add("review", "failed", attempt=2, return_to="EXPORT-1-ui")
        self.assertEqual("ready_for_review", self.view()["status"])

    def test_review_rejects_hidden_index_entries(self):
        for flag in (b"S ", b"h "):
            with patch.object(capture, "git", side_effect=[b"a" * 40 + bytes([10]), flag + b"file" + bytes(1)]):
                with self.assertRaisesRegex(capture.CaptureError, "hidden-index"):
                    capture.state(self.root)

    def test_invalid_ownership_or_anchor(self):
        for opts in (dict(attempt=True), dict(attempt=0), dict(attempt=-1),
                     dict(return_to="EXPORT-1-api"), dict(event="needs_input"),
                     dict(review_file="api/export.py", line=3),
                     dict(review_file="web/export.tsx", line=1), dict(line=1)):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                self.add("api", **opts)
        self.add("api", "failed", return_to="EXPORT-1-ui")
        with self.assertRaises(board.PlanError):
            self.view()
