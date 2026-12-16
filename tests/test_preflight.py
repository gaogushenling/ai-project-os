"""Preflight checks use scoped facts and distinguish retries from reopened issues."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import preflight


def events(*results):
    return [{"run": f"job-{i}", "result": result, "date": "2026-01-01", "evidence": f"{i:064x}"}
            for i, result in enumerate(results, 1)]


def example(*history):
    return {
        "as_of": "2026-02-01", "repo": "store", "platform": "linux", "action": "test",
        "facts": {"timeout": 90, "service": "local", "isolated": True},
        "rules": [{"id": "checkout", "repo": "store", "platform": "linux", "action": "test",
                   "require": {"timeout": 90, "service": "local", "isolated": True},
                   "advice": "Check the isolated test environment.", "history": events(*history)}],
    }


def check(request):
    return preflight.evaluate(request)["checks"][0]


class PreflightTests(unittest.TestCase):
    def invoke(self, raw, *args, code=0):
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/preflight.py"), *args],
                                  input=raw, capture_output=True, cwd=tmp, timeout=20)
            self.assertEqual([], list(Path(tmp).iterdir()))
        self.assertEqual(code, proc.returncode, proc.stderr)
        self.assertNotIn(b"Traceback", proc.stderr)
        self.assertNotIn(b"private-sample", proc.stdout + proc.stderr)
        return None if code == 2 else json.loads(proc.stdout)

    def test_read_only_demo_and_strict_exit_codes(self):
        demo = self.invoke(b"", "--demo")
        self.assertTrue(demo["demo"])
        self.assertEqual("stop", demo["status"])
        self.assertEqual(demo, self.invoke(b"", "--demo", "--strict", code=1))
        for source, verdict in ((example(), "review"), (example("passed"), "ready")):
            raw = b"\xef\xbb\xbf" + json.dumps(source).encode()
            data = self.invoke(raw, "--strict", "--stdin", code=int(verdict != "ready"))
            self.assertFalse(data["demo"])
            self.assertEqual(verdict, data["status"])

    def test_scope_is_exact_and_uncovered_is_never_ready(self):
        for field in ("repo", "platform", "action"):
            data = example("passed")
            data[field] += "2"
            report = preflight.evaluate(data)
            self.assertEqual((1, 0, "review"), (report["total"], report["matched"], report["status"]))
            data["rules"][0][field] = "*"
            self.assertEqual("ready", preflight.evaluate(data)["status"])
            data[field] = "*"
            with self.assertRaises(ValueError):
                preflight.evaluate(data)
        self.assertEqual("review", preflight.evaluate(dict(example(), rules=[]))["status"])

    def test_all_matching_rules_apply_and_order_is_irrelevant(self):
        data = example("passed")
        data["rules"].append(dict(data["rules"][0], id="other", repo="*", require={"cache": True}))
        self.assertEqual("review", preflight.evaluate(data)["status"])
        data["facts"]["isolated"] = False
        report = preflight.evaluate(data)
        self.assertEqual("stop", report["status"])
        data["rules"].reverse()
        self.assertEqual(report, preflight.evaluate(data))

    def test_exact_scalar_types_missing_and_no_fact_values_leaked(self):
        data = example("passed")
        data["facts"] = {"timeout": True, "isolated": 1, "service": "private-sample"}
        result = self.invoke(json.dumps(data).encode())["checks"][0]
        self.assertEqual(["isolated", "service", "timeout"], result["violations"])
        data["facts"] = {"timeout": 120, "isolated": None}
        self.assertEqual(["isolated", "service"], check(data)["missing"])
        self.assertEqual("review", check(data)["status"])
        data["facts"]["timeout"] = 89
        self.assertEqual("stop", check(data)["status"])

    def test_failure_history_needs_fresh_verification(self):
        for verdicts, expected in [((), "unknown"), (("failed",), "first"), (("failed", "failed"), "repeated"),
                                   (("passed", "unknown"), "unknown"), (("failed", "passed", "failed"), "recurred")]:
            result = check(example(*verdicts))
            self.assertEqual((expected, "review"), (result["state"], result["status"]))
        data = example("passed")
        data["as_of"] = "2026-04-01"
        self.assertEqual("verified", check(data)["state"])
        data["as_of"] = "2026-04-02"
        self.assertEqual(("stale", "review"), (check(data)["state"], check(data)["status"]))

    def test_retry_pass_does_not_inflate_clean_runs_or_hide_a_relapse(self):
        data = example("failed", "failed", "passed", "failed", "failed")
        history = data["rules"][0]["history"]
        for event, run in zip(history, ("first", "first", "first", "second", "second")):
            event["run"] = run
        result = check(data)
        self.assertEqual(("recurred", 2, 3, 1, 0),
                         (result["state"], result["incidents"], result["retries"],
                          result["recurrences"], result["success_streak"]))
        self.assertEqual(history[-1]["evidence"], result["evidence"])
        history[-1]["result"] = "passed"
        self.assertEqual(("verified", 0), (check(data)["state"], check(data)["success_streak"]))

    def test_quiet_only_suppresses_advice_while_requirements_still_pass(self):
        data = example("passed", "passed", "passed", "passed")
        history = data["rules"][0]["history"]
        for event in history[1:]:
            event["run"] = history[0]["run"]
        self.assertEqual(("verified", 1), (check(data)["state"], check(data)["success_streak"]))
        data["rules"][0]["history"] = events("passed", "passed", "passed")
        self.assertEqual(("quiet", None), (check(data)["state"], check(data)["advice"]))
        del data["facts"]["service"]
        self.assertEqual("review", check(data)["status"])
        self.assertTrue(check(data)["advice"])
        data["facts"]["timeout"] = 0
        self.assertEqual("stop", check(data)["status"])
        self.assertTrue(check(data)["advice"])

    def test_reject_aliases_tampered_history_and_ambiguous_conditions(self):
        data = example("failed", "passed", "failed")
        rule = data["rules"][0]
        cases = [dict(data, rules=[rule, rule]), dict(data, facts={"mode": []}),
                 dict(data, extra=True), dict(data, rules=[dict(rule, require={})]),
                 dict(data, rules=[dict(rule, require={"x": None})]),
                 dict(data, rules=[dict(rule, require={"x": 1.5})]),
                 dict(data, rules=[dict(rule, advice="token=private-sample")])]
        for index, changes in [(1, {"evidence": "1".zfill(64)}), (1, {"date": "2026-02-02"}),
                               (2, {"date": "2025-12-31"}), (2, {"run": "job-1"}),
                               (1, {"extra": 0}), (1, {"result": "skip"})]:
            copy = deepcopy(data)
            copy["rules"][0]["history"][index].update(changes)
            cases.append(copy)
        for case in cases:
            with self.assertRaises(ValueError):
                preflight.evaluate(case)
        self.invoke(json.dumps(data).replace("{", '{"repo":"private-sample",', 1).encode(), code=2)
        self.invoke(b"{", code=2)


if __name__ == "__main__":
    unittest.main()
