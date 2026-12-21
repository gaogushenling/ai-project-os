"""Verify read-only stage plans against real Relay handoffs in isolated projects."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import board, flow, handoff


KIT = Path(__file__).resolve().parents[1]


class FlowTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / handoff.LOGS).mkdir(parents=True)
        self.data = flow.template("bugfix")
        self.first, self.second, self.last = self.data["stages"]
        self.stages = self.data["stages"]
        for name in ("src/export.py", "tests/test_export.py"):
            path = self.root / name
            path.parent.mkdir()
            path.write_bytes(b"example\n")
        self.enterContext(patch.object(handoff, "root_revision", return_value=None))

    def record(self, key, result="passed", **kwargs):
        row = next(task for task in self.data["tasks"] if task["id"] == key)
        return handoff.record_handoff(self.root, key, "Observed", row["files"], row["check"], result, **kwargs)

    def view(self):
        return flow.build(self.root, self.data)

    def accept(self, key):
        report = self.view()
        self.assertIn(key, report["awaiting_review"])
        item = next(row for row in report["tasks"] if row["id"] == key)
        self.stages[key]["reviewed"] = {"by": "QA", "key": item["review_key"]}

    def cli(self, *args, code=0):
        cmd = [sys.executable, "-B", str(KIT / "scripts/aios.py"), "flow", *args]
        result = subprocess.run(cmd, cwd=self.root, capture_output=True, timeout=30)
        self.assertEqual(code, result.returncode, (result.stdout, result.stderr))
        self.assertNotIn(b"Traceback", result.stderr)
        if code == 2:
            self.assertFalse(result.stdout)
        return result.stdout.decode("utf-8")

    def test_examples_and_localized_templates_round_trip(self):
        self.assertEqual(self.data, flow.read(KIT / "examples/flow.json"))
        for name in ("feature", "bugfix", "refactor", "review"):
            for lang in ("zh", "en", "ja", "ru"):
                with self.subTest(name=name, lang=lang):
                    data = flow.template(name, lang)
                    report = flow.build(self.root, data)
                    self.assertIn(data["goal"], flow.markdown(report, lang))
                    self.assertFalse(report["authorized"])
                    self.assertEqual(2 if name == "review" else 1, len(report["actionable"]))
                    self.assertEqual([], report["conflicts"])
                    base = flow.board_plan(data)
                    self.assertNotIn("stages", base)
                    self.assertEqual(board.build(self.root, base)["actionable"], report["actionable"])

    def test_read_only_cli_and_board_compatibility(self):
        sample = self.cli("--template", "bugfix")
        self.assertEqual(self.data, json.loads(sample))
        path = self.root / "flow.json"
        path.write_text(sample, encoding="utf-8-sig")
        base = json.loads(self.cli("--input", path.name, "--format", "board"))
        self.assertEqual(flow.board_plan(self.data), base)
        for key in self.stages:
            self.record(key)
        # A plain board has no additional manual review gate.
        self.assertEqual("ready_for_review", flow.build(self.root, base)["status"])
        strict = json.loads(self.cli("--input", path.name, "--require-current", code=1))
        self.assertEqual([self.last], strict["awaiting_review"])
        self.accept(self.last)
        path.write_text(json.dumps(self.data), encoding="utf-8")
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertIn("Ready for review", self.cli("--input", path.name, "--require-current",
                                                  "--format", "markdown", "--lang", "en"))
        verified = json.loads(self.cli("--input", path.name, "--require-verified", code=1))
        self.assertEqual([self.first], verified["actionable"])
        self.assertIsNone(verified["tasks"][-1]["review_key"])
        text = flow.markdown(verified, "zh")
        self.assertIn("本机实测", text)
        self.assertIn("补跑", text)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_review_binds_upstream_receipts_stage_definitions_and_checks(self):
        for key in self.stages:
            self.record(key)
        self.accept(self.last)
        self.assertEqual("ready_for_review", self.view()["status"])
        for key, field, value in ((self.first, "skills", []), (self.second, "mcp", ["codegraph"]),
                                  (self.last, "deliverable", "New report"), (self.first, "role", "New role")):
            with self.subTest(field=field):
                data = deepcopy(self.data)
                data["stages"][key][field] = value
                row = flow.build(self.root, data)["tasks"][-1]
                self.assertEqual("needs_review", row["state"])
                self.assertTrue(row["review_stale"])
                self.assertIsNone(row["reviewed_by"])

        with patch.object(board, "measurement", return_value={"status": "verified", "checks_sha256": "a"}):
            self.accept(self.last)
            self.assertEqual([], self.view()["awaiting_review"])
        with patch.object(board, "measurement", return_value={"status": "verified", "checks_sha256": "b"}):
            self.assertEqual([self.last], self.view()["awaiting_review"])
        self.accept(self.last)
        # Replace a receipt in place. The same file, line and summary no longer suffice.
        path, = (self.root / handoff.LOGS).glob("*.md")
        edited = path.read_bytes().replace(b'"revision":null', b'"revision":"' + b"a" * 40 + b'"', 1)
        path.write_bytes(edited)
        self.assertTrue(self.view()["tasks"][-1]["review_stale"])

    def test_rework_resumes_at_its_owner_and_never_reuses_review(self):
        for key in self.stages:
            self.record(key)
        self.accept(self.last)
        self.record(self.last, "failed", return_to=self.second)
        result = self.view()
        self.assertEqual([self.second], result["actionable"])
        self.assertEqual(["current", "rework", "waiting"], [row["state"] for row in result["tasks"]])
        self.record(self.second, attempt=2)
        self.assertEqual([self.last], self.view()["actionable"])
        self.record(self.last, attempt=2)
        self.assertEqual([self.last], self.view()["awaiting_review"])
        self.assertTrue(self.view()["tasks"][-1]["review_stale"])
        self.accept(self.last)
        (self.root / "src/export.py").write_bytes(b"changed")
        self.assertEqual([self.second], self.view()["actionable"])
        self.assertIsNone(self.view()["tasks"][-1]["review_key"])

    def test_hold_and_review_only_block_descendants(self):
        self.data = flow.template("review")
        self.stages = self.data["stages"]
        one, two, final = self.stages
        self.data["tasks"].reverse()
        self.stages[one].update(paused=True, review_required=True)
        self.record(one)
        self.assertEqual([one], self.view()["paused"])
        self.assertEqual([two], self.view()["actionable"])
        self.stages[one]["paused"] = False
        self.assertEqual([one], self.view()["awaiting_review"])
        self.accept(one)
        self.record(two)
        self.assertEqual([final], self.view()["actionable"])
        self.record(two, "pending", event="needs_approval")
        self.assertEqual([], self.view()["actionable"])
        self.assertEqual([two], self.view()["paused"])
        self.assertEqual("current", self.view()["tasks"][-1]["state"])
        self.record(two, "pending", event="interrupted")
        self.assertEqual([two], self.view()["actionable"])

    def test_conflicts_and_markup_are_preserved_safely(self):
        self.data["tasks"][1]["writes"].append("tests/test_export.py")
        self.stages[self.first]["role"] = "<img> | [x]"
        report = self.view()
        self.assertEqual([], report["actionable"])
        self.assertEqual("conflict", report["tasks"][0]["state"])
        text = flow.markdown(report, "zh")
        self.assertIn("写入冲突", text)
        self.assertNotIn("<img>", text)

    def test_bad_plans_are_rejected_before_reading_project(self):
        for mutation in (dict(paused=1), dict(review_required="yes"), dict(skills=["a", "a"]),
                         dict(mcp=["run tool"]), dict(command="start"), dict(reviewed=True),
                         dict(reviewed={"by": "Reviewer", "key": "123"}), dict(role="bad\nrole")):
            data = deepcopy(self.data)
            data["stages"][self.last].update(mutation)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                flow.board_plan(data)
        for stages in (None, {}, [], {**self.stages, "UNKNOWN": {}}):
            with self.subTest(stages=stages), self.assertRaises(ValueError):
                flow.board_plan({**self.data, "stages": stages})
        path = self.root / "invalid.json"
        for text in ('{"task":"A","task":"B"}', " " * (board.MAX_PLAN_BYTES + 1)):
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(ValueError):
                flow.read(path)
        self.cli("--input", path.name, code=2)
        self.cli("--template", "review", "--require-current", code=2)


if __name__ == "__main__":
    unittest.main()
