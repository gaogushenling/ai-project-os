"""First-attempt conversion is deterministic, scoped by repository, and read-only."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import first_attempts
import metrics
import observations


def check(task="private-task", repo="private-main", at="2026-02-01T15:00:00Z", attempt=1,
          result="passed", evidence="a" * 64):
    return {"task": task, "repo": repo, "at": at, "attempt": attempt, "result": result, "evidence": evidence}


class FirstAttemptTests(unittest.TestCase):
    def invoke(self, payload, *options, code=0):
        with tempfile.TemporaryDirectory() as tmp:
            before = list(Path(tmp).iterdir())
            command = [sys.executable, "-B", str(ROOT / "scripts/first_attempts.py"), *options]
            process = subprocess.run(command, cwd=tmp, input=payload, capture_output=True)
            self.assertEqual(before, list(Path(tmp).iterdir()))
        self.assertEqual(code, process.returncode, process.stderr)
        for value in (b"private-", b"a" * 64, b"Traceback"):
            self.assertNotIn(value, process.stdout + process.stderr)
        return process

    def test_coverage_is_not_pass_rate_and_does_not_hide_unassigned_rows(self):
        payload = [check(result="failed"), check("private-old", at=None, repo=None),
                   check("private-old", attempt=None), check(task=None)]
        result = self.invoke(json.dumps(payload).encode(), "--coverage")
        report = json.loads(result.stdout)
        self.assertNotIn("observations", report)
        coverage = report["coverage"]
        self.assertEqual(0.5, coverage["rate"])
        self.assertEqual(1, coverage["unassigned_rows"])
        self.assertEqual({"task": 1, "at": 1, "repo": 1, "attempt": 1, "evidence": 0, "result": 0},
                         coverage["missing_by_field"])
        self.assertIsNone(first_attempts.convert([])["coverage"]["rate"])
        self.invoke(b"[]", "--coverage", "--jsonl", code=2)

    def test_later_restarts_do_not_change_the_original_verdict_or_fingerprint(self):
        first = check(result="failed")
        data = [check(at="2026-02-01T18:00:00Z", evidence="e" * 64),
                check(at="2026-02-01T16:00:00Z", attempt=2), first]
        report = first_attempts.convert(data)
        self.assertEqual(report, first_attempts.convert(data[::-1]))
        self.assertEqual(1, report["counts"]["restarted_attempts"])
        self.assertEqual(1, report["counts"]["selected_rows"])
        events = report["observations"]
        self.assertEqual(events, first_attempts.convert([first])["observations"])
        self.assertEqual({"attempt": 1, "result": "failed"}, events[0]["acceptance"])
        self.assertEqual(0, metrics.summarize(events)["first_pass"]["rate"])
        edited = first_attempts.convert([{**first, "evidence": "b" * 64}])["observations"][0]
        self.assertNotEqual(edited["evidence"], events[0]["evidence"])
        self.assertEqual(edited["id"], events[0]["id"])

    def test_multi_repository_uses_last_first_utc_date_and_one_denominator(self):
        data = [check(at="2026-02-02T07:50:00+08:00"), check(repo="private-api", at="2026-02-01T17:05-07:00"),
                check(at="2026-02-04T01:00:00Z", attempt=2, result="failed"),
                check("private-b", result="pending"), check("private-b", "private-api"),
                check("private-c", result="pending"), check("private-c", "private-api", result="failed")]
        report = first_attempts.convert(data)
        self.assertEqual(3, report["counts"]["multi_repo_tasks"])
        self.assertEqual(6, report["counts"]["selected_rows"])
        self.assertEqual(0, report["counts"]["restarted_attempts"])
        self.assertEqual(report, first_attempts.convert(list(reversed(data))))
        verdicts = {row["acceptance"]["result"]: row["date"] for row in report["observations"]}
        self.assertEqual({"passed": "2026-02-02", "failed": "2026-02-01", "pending": "2026-02-01"}, verdicts)
        rate = metrics.summarize(report["observations"])["first_pass"]
        self.assertEqual((1, 2, 1), (rate["numerator"], rate["denominator"], rate["pending"]))

    def test_duplicate_utc_instant_requires_matching_evidence_and_verdict(self):
        first = check()
        equivalent = check(at="2026-02-01T16:00:00+0100")
        data = [first, equivalent, check("private-b"), check("private-b", evidence="e" * 64),
                check("private-c"), check("private-c", at=equivalent["at"], result="failed")]
        report = first_attempts.convert(data)
        self.assertEqual(1, report["counts"]["duplicate_rows"])
        self.assertEqual(2, report["counts"]["conflicting_time_tasks"])
        self.assertEqual(4, report["counts"]["excluded_rows"])
        self.assertEqual(first_attempts.convert([first])["observations"], report["observations"])

    def test_distinct_seven_digit_fractional_instants_stay_distinct(self):
        rows = [check(at="2026-02-01T15:00:00.0000002Z"),
                check(at="2026-02-01T15:00:00.0000001Z", result="failed")]
        report = first_attempts.convert(rows)
        self.assertEqual("failed", report["observations"][0]["acceptance"]["result"])
        self.assertEqual(0, report["counts"]["excluded_rows"])

    def test_incomplete_or_earlier_nonfirst_excludes_the_whole_identified_task(self):
        data = [check(), check(repo="private-other", evidence=None), check("private-b"),
                check("private-b", "private-other", attempt=2),
                check("private-b", "private-other", at="2026-02-02T15:00:00Z"),
                check("private-c"), check("private-d", repo=""), check(task=None), {}]
        report = first_attempts.convert(data)
        counts = report["counts"]
        self.assertEqual(9, counts["rows"])
        self.assertEqual(4, counts["tasks"])
        self.assertEqual(1, counts["included_tasks"])
        self.assertEqual(3, counts["excluded_tasks"])
        self.assertEqual(8, counts["excluded_rows"])
        self.assertEqual(2, counts["unassigned_rows"])
        self.assertEqual(2, counts["missing_fields_tasks"])
        self.assertEqual(1, counts["missing_first_tasks"])
        self.assertEqual(first_attempts.convert([check("private-c")])["observations"], report["observations"])

    def test_jsonl_contains_only_valid_observations_and_reports_exclusions_to_stderr(self):
        raw = b"\xef\xbb\xbf" + json.dumps([check(), check(task="")]).encode()
        result = self.invoke(raw, "--jsonl", "--kind", "replay")
        self.assertEqual(1, json.loads(result.stderr)["counts"]["unassigned_rows"])
        rows = observations.parse_lines(result.stdout)
        self.assertEqual("replay", rows[0]["kind"])
        self.assertEqual(0, metrics.summarize(rows)["rows"])
        cli = [sys.executable, "-B", str(ROOT / "scripts/aios.py"), "metrics", "--stdin", "--kind", "replay"]
        summary = json.loads(subprocess.check_output(cli, input=result.stdout))
        self.assertEqual(1, summary["first_pass"]["rate"])
        self.assertEqual(1, summary["repeat_error"]["unchecked_rows"])
        regular = json.loads(self.invoke(raw).stdout)
        self.assertEqual("observed", regular["observations"][0]["kind"])
        self.assertEqual(1, regular["counts"]["excluded_rows"])
        self.assertEqual(b"", self.invoke(b"[]", "--jsonl").stdout)

    def test_bad_values_and_duplicate_json_keys_reject_the_entire_batch(self):
        for row in (check(attempt=True), check(attempt=0), check(attempt=1.0), check(attempt=2**53),
                    check(result="unknown"), check(at="2026-02-02T12:34:56"), check(repo="private/path"),
                    check(at="2026-02-01T00:00:00+01:60"), check(at="0001-01-01T00:00:00+01:00"),
                    check(at="2026-02-29T12:00:00Z"), check(evidence="B" * 64), check(task=42),
                    {**check(), "note": "private-body"}, []):
            with self.subTest(row=row), self.assertRaises(ValueError):
                first_attempts.convert([check(), row])
        for raw in (b"{}", b"\xff", b'[{"task":"private-value","task":"private-other"}]',
                    json.dumps([check(), check(task="private-invalid", at="private-data")]).encode()):
            self.assertEqual(b"", self.invoke(raw, "--jsonl", code=2).stdout)


if __name__ == "__main__":
    unittest.main()
