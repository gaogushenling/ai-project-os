import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import metrics


def event(i, **fields):
    return {"v": 1, "kind": "observed", "date": f"2026-02-{i:02d}",
            "id": f"private-{i}", "task": f"private-t{i}", "evidence": "e" * 64, **fields}


def attempt(i, result):
    return {"attempt": i, "result": result}


class MetricsTests(unittest.TestCase):
    def cli(self, *args, data=b"", exitcode=0):
        proc = subprocess.run([sys.executable, "-B", ROOT / "scripts/aios.py", "metrics", *args],
                              input=data, capture_output=True, timeout=20)
        self.assertEqual(exitcode, proc.returncode, proc.stderr)
        self.assertNotIn(b"private-", proc.stderr + proc.stdout)
        self.assertNotIn(b"Traceback", proc.stderr)
        if not exitcode:
            return json.loads(proc.stdout)

    def test_no_denominator_never_claims_perfection_or_zero_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.cli("--target", directory)
            self.assertEqual([], list(Path(directory).iterdir()))
        for rate in ("first_pass", "repeat_error", "recovery"):
            self.assertIsNone(result[rate]["rate"])
        self.assertEqual({}, result["usage"]["by_source"])

    def test_attempts_not_counted_as_new_tasks_and_missing_is_not_first(self):
        rows = [event(1, acceptance=attempt(1, "failed")),
                event(2, task="private-t1", acceptance=attempt(2, "passed")),
                event(3, acceptance=attempt(1, "pending")), event(4, acceptance=attempt(2, "passed")),
                event(5, acceptance=attempt(1, "passed")), event(6, failures=[])]
        result = metrics.summarize(rows)
        self.assertEqual(5, result["tasks"])
        self.assertEqual({"rate": 0.5, "numerator": 1, "denominator": 2, "pending": 1,
                          "missing_first": 1, "tasks_without_acceptance": 1}, result["first_pass"])
        self.assertEqual(2, metrics.summarize(rows, start="2026-02-02")["first_pass"]["missing_first"])

    def test_history_and_kind_are_isolated_and_input_sorted_by_day(self):
        rows = [event(3, failures=["private-a", "private-b", "private-c"]),
                event(1, failures=["private-a"]), event(2, kind="replay", failures=["private-b"]),
                event(4, failures=["private-c"])]
        result = metrics.summarize(rows, start="2026-02-03", end="2026-02-03")
        self.assertEqual(1, result["rows"])
        self.assertEqual(0.333333, result["repeat_error"]["rate"])
        self.assertEqual(1, result["repeat_error"]["prior_families"])
        self.assertNotEqual(result["history_sha256"], result["window_sha256"])
        self.assertEqual(2, metrics.summarize(rows)["repeat_error"]["numerator"])
        self.assertEqual(0, metrics.summarize(rows, "replay")["repeat_error"]["rate"])
        self.assertEqual(result, metrics.summarize(rows[:2], start="2026-02-03", end="2026-02-03"))

    def test_usage_never_merges_meters_or_currencies(self):
        def usage(i, source="provider", **fields):
            return event(i, usage={"tokens": i * 10, "source": source, "id": f"m{i}", **fields})
        rows = [usage(1, cost_micros=0, currency="USD"), usage(2, cost_micros=123, currency="EUR"),
                usage(3, "goal"), usage(4), event(5, failures=[])]
        result = self.cli("--stdin", data=b"\n".join(json.dumps(r).encode() for r in rows))
        self.assertEqual(1, result["usage"]["rows_without_meter"])
        provider = result["usage"]["by_source"]["provider"]
        self.assertEqual(70, provider["tokens"])
        self.assertEqual(1, provider["missing_cost"])
        self.assertEqual(0, provider["cost_by_currency"]["USD"]["micros"])
        self.assertEqual(123, provider["cost_by_currency"]["EUR"]["micros"])
        self.assertEqual({}, result["usage"]["by_source"]["goal"]["cost_by_currency"])
        self.assertNotIn("e" * 64, json.dumps(result))

    def test_demo_is_reproducible_and_does_not_mix_with_real_runs(self):
        result = self.cli("--demo")
        self.assertEqual(result, self.cli("--demo"))
        self.assertEqual("demo", result["kind"])
        self.assertEqual(0.75, result["recovery"]["rate"])
        self.assertEqual(0.5, result["first_pass"]["rate"])
        self.assertEqual(0.333333, result["repeat_error"]["rate"])
        self.assertEqual(0, metrics.summarize(metrics.demo_rows())["rows"])

    def test_invalid_dates_duplicate_meters_and_events_fail_closed(self):
        self.cli("--demo", "--kind", "observed", exitcode=2)
        self.cli("--demo", "--since", "2026-01-02", "--until", "2026-01-01", exitcode=2)
        self.cli("--demo", "--since", "2026-02-29", exitcode=2)
        data = json.dumps(event(1, failures=["private-err"])).encode()
        self.cli("--stdin", data=data + b"\n" + data, exitcode=2)
        self.cli("--stdin", data=b'{"private-key": 42}', exitcode=2)
        with self.assertRaises(ValueError):
            meter = {"source": "provider", "id": "m1", "tokens": 30}
            metrics.summarize([event(1, usage=meter), event(2, usage=meter)])


if __name__ == "__main__":
    unittest.main()
