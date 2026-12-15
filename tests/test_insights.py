"""Known denominators, chronological isolation and optional checks."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import first_attempts
import insights
import metrics
import observations


class InsightTests(unittest.TestCase):
    def run_cli(self, *args, code=0, data=b""):
        p = subprocess.run([sys.executable, "-B", ROOT / "scripts/aios.py", "insights", *args],
                           input=data, capture_output=True, timeout=30)
        self.assertEqual(code, p.returncode, p.stderr)
        self.assertNotIn(b"Traceback", p.stderr)
        self.assertNotIn(b"private-", p.stderr + p.stdout)
        return json.loads(p.stdout) if p.stdout else None

    def test_adjacent_windows_no_lookahead_and_repeated_error_direction(self):
        rows = metrics.demo_rows()
        report = insights.insights(rows, "demo", days=2, minimum=1)
        self.assertEqual("2026-01-02", report["previous"]["end"])
        self.assertEqual("2026-01-03", report["current"]["start"])
        self.assertEqual({"status": "worse", "delta_pp": 50.0}, report["changes"]["repeat_error"])
        self.assertEqual("improved", report["changes"]["first_pass"]["status"])
        self.assertEqual(50, report["changes"]["recovery"]["delta_pp"])
        self.assertIn("test_recurrence", report["actions"])
        self.assertIn("verify_cost", report["actions"])
        self.assertIn("compare_like_for_like", report["actions"])
        self.assertEqual(insights.insights(rows, "demo", until="2026-01-02", days=2, minimum=1)["current"],
                         report["previous"])

    def test_small_samples_keep_counts_and_suppress_conclusions(self):
        report = self.run_cli("--demo", "--days", "2")
        self.assertEqual("not_requested", report["checks"]["status"])
        self.assertTrue(all(item["delta_pp"] is None for item in report["changes"].values()))
        self.assertEqual(1, report["current"]["first_pass"]["denominator"])
        result = self.run_cli("--demo", "--min-first-pass", "0", code=1)
        self.assertEqual("insufficient", result["checks"]["status"])
        self.assertEqual("insufficient", result["checks"]["items"][0]["status"])
        empty = self.run_cli("--stdin", "--max-repeat-error", "1", "--minimum", "1", code=1)
        self.assertEqual("insufficient", empty["checks"]["status"])
        self.assertIn("measure_usage", empty["actions"])

    def test_numeric_bounds_compare_fractions_not_rounded_values(self):
        self.assertEqual("failed", self.run_cli("--demo", "--minimum", "1", "--max-repeat-error",
                                              "0.333333", code=1)["checks"]["status"])
        result = self.run_cli("--demo", "--minimum", "1", "--max-repeat-error", "0.333334",
                              "--min-recovery", "0.75", "--min-first-pass", "0.5")
        self.assertEqual("passed", result["checks"]["status"])
        self.assertEqual(3, len(result["checks"]["items"]))
        for opts in (("--until", "0001-01-01"), ("--until", "20260101"), ("--days", "0"),
                     ("--days", "3661"), ("--minimum", "0"), ("--min-first-pass", "NaN"),
                     ("--max-repeat-error", "1.01")):
            self.run_cli("--demo", *opts, code=2)

    def test_meters_and_receipts_never_escape_aggregate(self):
        rows = metrics.demo_rows()
        rows[0]["kind"] = "observed"
        rows[0]["id"] = rows[0]["task"] = "private-test"
        data = b"\n".join(json.dumps(row).encode("ascii") for row in rows)
        report = self.run_cli("--stdin", data=data)
        self.assertEqual("2026-01-01", report["current"]["end"])
        self.assertEqual(1, report["current"]["rows"])
        self.assertIn("investigate_mismatch", report["actions"])
        self.assertEqual(0, report["previous"]["rows"])
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "result.html"
            self.run_cli("--stdin", "--html", str(dest), data=data)
            content = dest.read_bytes()
            self.assertNotIn(b"private-test", content)
            self.assertNotIn(b"<script", content.lower())
            self.run_cli("--demo", "--html", str(dest), code=2)
            self.assertEqual(content, dest.read_bytes())
            self.run_cli("--demo", "--html", str(dest.with_suffix(".txt")), code=2)

    def test_import_and_manual_alias_cannot_turn_a_first_failure_into_a_pass(self):
        task = "APP-1"
        raw = dict(task=task, repo="app", at="2026-01-02T00:23:00+08:00", attempt=1,
                   result="failed", evidence="a" * 64)
        imported = first_attempts.convert([raw])["observations"][0]
        self.assertEqual("2026-01-01", imported["date"])
        manual = dict(imported, id="manual", task=task, acceptance={"attempt": 1, "result": "passed"})
        with self.assertRaisesRegex(ValueError, "duplicate-attempt"):
            insights.insights([imported, manual], minimum=2, limits={"first_pass": 0.5})
        manual["acceptance"]["attempt"] = 2
        self.assertEqual(1, metrics.summarize([imported, manual])["tasks"])
        self.assertEqual(0, metrics.summarize([imported, manual])["first_pass"]["rate"])
        retried = dict(raw, task=imported["task"], result="passed", at="2026-01-03T00:11:25Z")
        self.assertEqual([imported], first_attempts.convert([raw, retried])["observations"])

    def test_review_queue_is_explicit_bounded_and_accounts_for_prior_history(self):
        self.assertNotIn("review", self.run_cli("--demo"))
        raw = metrics.demo_rows()
        data = self.run_cli("--demo", "--days", "2", "--review-ids")
        queue = data["review"]
        self.assertEqual(1, queue["recurring_families"])
        self.assertEqual(1, queue["recurring"][0]["prior"])
        self.assertEqual(1, queue["recurring"][0]["repeated"])
        self.assertEqual("sample-3", queue["recurring"][0]["latest"]["event"])
        self.assertEqual([], queue["failed_first_attempts"])
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "report.html"
            report = self.run_cli("--demo", "--review-ids", "--html", str(dest))
            event = report["review"]["recovery_misses"][0]
            self.assertEqual(raw[0]["evidence"], event["evidence"])
            self.assertEqual("sample-1", report["review"]["failed_first_attempts"][0]["event"])
            self.assertNotIn(event["evidence"], dest.read_text(encoding="utf-8"))
            self.assertNotIn("sample-1", dest.read_text(encoding="utf-8"))

    def test_same_project_task_is_not_counted_twice(self):
        from recovery_check import check
        from unittest.mock import patch
        key = "TASK-9"
        row = first_attempts.convert([dict(task=key, repo="web", at="2026-01-01T12:00:00Z", attempt=1,
                                           result="passed", evidence="e" * 64)])["observations"][0]
        with tempfile.TemporaryDirectory() as tmp, patch("recovery_check.relay.packet",
                                                       return_value={"status": "current"}):
            measured = check(Path(tmp), task=key, routes=["verify"], expect="current",
                             kind="observed", event="test")["observation"]
        self.assertEqual(observations.task_key(key), measured["task"])
        self.assertEqual(1, metrics.summarize([row, measured])["tasks"])


if __name__ == "__main__":
    unittest.main()
