"""Aggregate real handoffs from a fresh client, independent of append order."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import board as workflow
from handoff import record_handoff


API = {"id": "P/api", "owner": "Backend", "check": "API check",
       "files": ["src/api.txt"], "writes": ["src/api.txt"]}
UI = {"id": "P/ui", "owner": "Frontend", "check": "UI check",
      "files": ["ui.txt"], "writes": ["ui.txt"]}
REVIEW = {"id": "QA-1", "owner": "Reviewer", "check": "Export works",
          "files": ["src/api.txt", "ui.txt"], "writes": [], "depends_on": ["P/api", "P/ui"]}


class BoardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "docs/ai/logs").mkdir(parents=True)
        (self.root / "src").mkdir()
        for name in REVIEW["files"]:
            (self.root / name).write_bytes(b"original\n")

    def record(self, row, result="passed", next_step=""):
        record_handoff(self.root, row["id"], row["owner"], row["files"],
                       row["check"], result, next_step)

    def cli(self, *args, code=0):
        cmd = [sys.executable, "-B", str(SCRIPTS / "aios.py"), "board", *args]
        p = subprocess.run(cmd, cwd=self.root, capture_output=True, timeout=20)
        self.assertEqual(code, p.returncode, (p.stdout, p.stderr))
        self.assertNotIn(b"Traceback", p.stderr)
        if code == 2:
            self.assertFalse(p.stdout)
        return p.stdout.decode("utf-8")

    def board(self, *rows, strict=False, code=0, options=()):
        plan = {"schema_version": 1, "task": "P", "goal": "Export", "tasks": rows}
        path = self.root / "plan.json"
        path.write_text(json.dumps(plan), encoding="utf-8")
        args = ["--target", str(self.root), "--plan", str(path), *options]
        if strict:
            args.append("--require-current")
        output = self.cli(*args, code=code)
        if code == 2:
            return
        report = json.loads(output)
        self.assertEqual([row["id"] for row in rows], [r["id"] for r in report["tasks"]])
        return report

    def test_last_writer_cannot_hide_a_blocked_sibling(self):
        self.record(API, "pending", "等待联调")
        self.record(UI)
        for strict in (False, True):
            result = self.board(API, UI, strict=strict, code=int(strict))
            self.assertEqual("blocked", result["status"])
            api, ui = result["tasks"]
            self.assertEqual(("pending", "等待联调", "current"), (api["status"], api["next"], ui["status"]))
            self.record(API, "pending", "等待联调")  # Reverse the two most recent reports.
        self.record(API)
        self.assertEqual("ready_for_review", self.board(API, UI, strict=True)["status"])
        self.record(UI, "failed")
        self.assertEqual("failed", self.board(API, UI, strict=True, code=1)["tasks"][1]["status"])

    def test_read_only_review_tracks_exact_dependencies_and_changed_inputs(self):
        self.record({**API, "id": "P/api-extra"})
        self.record(UI)
        api, ui, review = self.board(API, UI, REVIEW, strict=True, code=1)["tasks"]
        self.assertEqual(("missing", "current", "missing"), (api["status"], ui["status"], review["status"]))
        self.assertEqual(["P/api"], review["blocked_by"])
        self.record(API)
        self.record(REVIEW)
        ready = self.board(REVIEW, UI, API, strict=True)
        self.assertEqual("ready_for_review", ready["status"])
        self.assertEqual([], ready["conflicts"])
        (self.root / "src/api.txt").write_bytes(b"new\n")
        review, ui, api = self.board(REVIEW, UI, API, strict=True, code=1)["tasks"]
        self.assertEqual(("changed", "current"), (api["status"], ui["status"]))
        self.assertIn("P/api", review["blocked_by"])

    def test_previous_pass_must_cover_the_declared_check_and_files(self):
        self.record(API)
        for change in ({"check": "Another check"}, {"files": REVIEW["files"]}):
            with self.subTest(change=change):
                row = self.board({**API, **change}, strict=True, code=1)["tasks"][0]
                self.assertEqual("mismatch", row["status"])

    def test_two_current_writers_still_conflict_and_aliases_are_detected(self):
        self.record(API)
        self.record({**UI, "files": API["files"]})
        for name in ("src/api.txt", r"src\API.txt"):
            with self.subTest(name=name):
                result = self.board(API, {**UI, "files": [name], "writes": [name]}, strict=True, code=1)
                self.assertTrue(result["conflicts"])
                self.assertEqual("blocked", result["status"])

    def test_invalid_or_ambiguous_plan_fails_before_reporting(self):
        for rows in ((), (API, API), ({**API, "depends_on": ["unknown"]},),
                     ({**API, "depends_on": ["P/api"]},),
                     ({**API, "depends_on": ["P/ui"]}, {**UI, "depends_on": ["P/api"]}),
                     ({**API, "files": ["../outside"]},), ({**API, "writes": ["../outside"]},),
                     ({k: v for k, v in API.items() if k != "writes"},),
                     ({k: v for k, v in API.items() if k != "check"},)):
            with self.subTest(rows=rows):
                self.board(*rows, code=2)

    def test_new_upstream_report_invalidates_review_even_when_files_match(self):
        for row in (API, UI, REVIEW, API):
            self.record(row)
        result = self.board(REVIEW, API, UI, strict=True, code=1)
        self.assertEqual("outdated", result["tasks"][0]["status"])
        self.assertEqual([REVIEW["id"]], result["actionable"])
        self.record(REVIEW)
        self.assertEqual("ready_for_review", self.board(API, REVIEW, UI, strict=True)["status"])

    def test_recheck_whole_board_on_append_and_stop_if_logs_keep_changing(self):
        self.record(API)
        self.record(UI)
        plan = {"schema_version": 1, "task": "P", "goal": "Export", "tasks": [API, UI]}
        original = workflow.inspect_task

        def concurrent_append(root, item):
            nonlocal writes_left
            # Insert a real failure between the two reads without sleeps or threads.
            if item["id"] == UI["id"] and writes_left:
                self.record(API, "failed")
                writes_left -= 1
            return original(root, item)

        with patch.object(workflow, "inspect_task", concurrent_append):
            writes_left = 1
            result = workflow.build(self.root, plan)
            self.assertEqual("failed", result["tasks"][0]["status"])
            self.assertEqual("blocked", result["status"])
            writes_left = 2
            with self.assertRaisesRegex(workflow.PlanError, "Logs changed"):
                workflow.build(self.root, plan)

    def test_usage_is_opt_in_and_does_not_add_client_and_provider_totals(self):
        ledger = self.root / workflow.observations.LEDGER
        ledger.parent.mkdir(parents=True)
        rows = [{"v": 1, "id": name, "task": task, "evidence": "a" * 64, "date": "2026-01-01",
                 "kind": kind, "usage": {"id": name, "tokens": amount, "source": source}}
                for name, task, kind, amount, source in (
                    ("a", "api", "observed", 900, "provider"),
                    ("b", "api", "observed", 900, "client"),
                    ("c", "ui", "replay", 500, "client"),
                    ("d", "other", "observed", 500, "client"))]
        ledger.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        tasks = [{**API, "id": "api"}, {**UI, "id": "ui"}]
        self.assertNotIn("usage", self.board(*tasks))
        result = self.board(*tasks, options=("--token-budget", "1000"))["usage"]
        self.assertEqual({"provider": 900, "client": 900},
                         {k: v["tokens"] for k, v in result["by_source"].items()})
        self.assertEqual([], result["budget_reached"])
        self.assertEqual(["ui"], result["unmetered"])
        limit = self.board(*tasks, options=("--token-budget", "900"))["usage"]
        self.assertCountEqual(["client", "provider"], limit["budget_reached"])

    def test_demo_keeps_pending_ui_visible_in_each_language(self):
        demo = json.loads(self.cli("--demo", "--require-current", code=1))
        self.assertEqual("demo", demo["source"])
        rows = {row["id"]: row for row in demo["tasks"]}
        self.assertEqual("pending", rows["EXPORT-1-ui"]["status"])
        self.assertIn("ui", rows["EXPORT-1-ui"]["suggested_checks"])
        self.assertEqual(["EXPORT-1-ui"], rows["EXPORT-1-review"]["blocked_by"])
        for lang, title, hint in (("zh", "模拟演示", "窄屏"), ("en", "Demo", "narrow"),
                                  ("ja", "デモ", "狭い幅"), ("ru", "Демо", "узком")):
            with self.subTest(lang=lang):
                output = self.cli("--demo", "--format", "markdown", "--lang", lang)
                for text in (title, hint, "EXPORT-1-ui", "EXPORT-1-review"):
                    self.assertIn(text, output)

    def test_untrusted_next_step_cannot_insert_html_links_or_table_cells(self):
        note = "<img> | [open](file) & **bold**"
        self.record(UI, "pending", note)
        result = self.board(UI)
        self.assertEqual(note, result["tasks"][0]["next"])
        line = next(s for s in workflow.markdown(result, "en").splitlines() if "bold" in s)
        self.assertEqual(6, line.count("|"))
        for raw in ("<img>", "[open](", "**bold**"):
            self.assertNotIn(raw, line)
