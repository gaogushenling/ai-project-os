"""Pair independent evidence for a proposed rule. Never execute a proposal."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scripts import capture, learn, observations, trial


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "trial.json"


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def pair(task, kind="observed"):
    return {
        "task": task, "kind": kind, "bind": digest(task),
        "baseline": {"evidence": digest(task + "A"), "first_pass": False, "rework": 1},
        "candidate": {"evidence": digest(task + "B"), "first_pass": True, "rework": 0},
    }


class TrialTests(unittest.TestCase):
    def setUp(self):
        self.data = {
            "schema_version": 1, "demo": False, "proposal": learn.demo(3)["proposals"][0],
            "baseline": {"version": "v1", "sha256": digest("v1")},
            "candidate": {"version": "v2", "sha256": digest("v2")},
            "pairs": [pair(f"fixture-{i}") for i in range(3)],
        }
        self.rows = self.data["pairs"]

    def test_example_and_learn_shapes(self):
        example = trial.read_input(EXAMPLE)
        before = deepcopy(example)
        result = trial.evaluate(example)
        self.assertEqual(before, example)
        self.assertTrue(result["demo"])
        self.assertFalse(result["authorized"])
        self.assertTrue(result["advisory_only"])
        self.assertEqual(result["status"], "demo")
        self.assertIn(example["proposal"], learn.demo(3)["proposals"])
        for lang in ("zh", "en", "ja", "ru"):
            rendered = trial.markdown(result, lang)
            self.assertIn("v1", rendered)
            self.assertIn("v2", rendered)
            self.assertNotIn(example["pairs"][0]["task"], rendered)
        for draft in learn.demo(3)["proposals"]:
            self.data["proposal"] = draft
            self.assertEqual(trial.evaluate(self.data)["status"], "suggest_trial")

    def test_replay_never_promotes_or_pads_live_data(self):
        for row in self.rows:
            row["kind"] = "replay"
        result = trial.evaluate(self.data)
        self.assertEqual(result["status"], "replay_only")
        self.assertEqual(result["cohorts"]["observed"]["pairs"], 0)
        self.rows.append(pair("one"))
        self.assertEqual(trial.evaluate(self.data)["status"], "insufficient")
        self.rows.clear()
        self.assertEqual(trial.evaluate(self.data)["status"], "insufficient")

    def test_ties_and_missing_measurements(self):
        for row in self.rows:
            row["baseline"].update(first_pass=True, rework=0)
        self.rows[0]["baseline"]["tokens"] = 100
        self.rows[1]["baseline"]["duration_ms"] = 0
        self.rows[1]["candidate"]["duration_ms"] = 40
        group = trial.evaluate(self.data)["cohorts"]["observed"]
        self.assertEqual(group["measured"]["tokens"], 0)
        self.assertIsNone(group["candidate"]["tokens"])
        self.assertEqual(group["measured"]["duration_ms"], 1)
        self.assertEqual(group["status"], "regression")
        del self.rows[1]["candidate"]["duration_ms"]
        self.assertEqual(trial.evaluate(self.data)["status"], "no_gain")

    def test_meter_deltas_and_threshold(self):
        for row in self.rows:
            row["baseline"].update(duration_ms=60, tokens=100, tool_calls=2, cost_micros=5)
            row["candidate"].update(duration_ms=55, tokens=120, tool_calls=1, cost_micros=4)
        with self.assertRaises(ValueError):
            trial.evaluate(self.data)
        self.data["currency"] = "USD"
        result = trial.evaluate(self.data)
        group = result["cohorts"]["observed"]
        self.assertEqual(group["baseline"]["first_pass"]["rate"], 0)
        self.assertEqual(group["candidate"]["first_pass"]["rate"], 1)
        self.assertEqual(group["delta"]["rework"], -3)
        self.assertEqual(group["delta"]["tool_calls"], -3)
        self.assertEqual(group["delta"]["cost_micros"], -3)
        self.assertEqual(group["delta"]["duration_ms"], -15)
        self.assertEqual(group["status"], "suggest_trial")
        self.rows[0]["candidate"]["tokens"] += 1
        result = trial.evaluate(self.data)
        self.assertEqual(result["status"], "regression")
        self.assertIn("tokens", result["cohorts"]["observed"]["regressions"])

    def test_one_new_failure_outweighs_aggregate_gain(self):
        self.rows[0]["baseline"].update(first_pass=True, rework=0)
        self.rows[0]["candidate"].update(first_pass=False, rework=1)
        result = trial.evaluate(self.data)
        self.assertEqual(result["status"], "regression")
        self.assertEqual(result["cohorts"]["observed"]["lost_pairs"], [1])
        self.rows[0]["kind"] = "replay"
        self.assertEqual(trial.evaluate(self.data)["status"], "regression")
        self.rows[0]["kind"] = "watch"
        result = trial.evaluate(self.data)
        self.assertEqual(result["status"], "suggest_rollback")
        self.assertEqual(result["rollback_to"], self.data["baseline"])
        self.assertFalse(result["authorized"])
        self.rows[0]["candidate"].update(first_pass=True, rework=0)
        self.assertEqual(trial.evaluate(self.data)["status"], "insufficient")
        for row in self.rows:
            row["kind"] = "watch"
        self.assertEqual(trial.evaluate(self.data)["status"], "monitor")

    def test_input_evidence_and_task_independence(self):
        first = self.rows[0]
        for change in ({"task": first["task"]}, {"task": observations.task_key(first["task"])},
                       {"bind": first["bind"]}, {"kind": "demo"}, {"command": "run"}):
            data = deepcopy(self.data)
            data["pairs"][1].update(kind="watch")
            data["pairs"][1].update(change)
            with self.subTest(key=next(iter(change))), self.assertRaises(ValueError):
                trial.evaluate(data)
        for evidence in (first["baseline"]["evidence"], self.rows[1]["candidate"]["evidence"],
                         self.data["proposal"]["evidence"][0], "not-a-digest"):
            first["candidate"]["evidence"] = evidence
            with self.assertRaises(ValueError):
                trial.evaluate(self.data)

    def test_reject_malformed_or_unsafe_records(self):
        changes = [
            ([], "schema_version", True), ([], "demo", 1), ([], "currency", "usd"),
            (["candidate"], "sha256", digest("v1")), (["baseline"], "version", "v2"),
            (["proposal"], "requires_review", False), (["proposal"], "scope", {}),
            (["proposal"], "evidence", []), (["pairs", 0], "bind", None),
            (["pairs", 0, "baseline"], "first_pass", 1), (["pairs", 0, "baseline"], "tokens", -1),
            (["pairs", 0, "candidate"], "rework", True), (["pairs", 0, "candidate"], "tokens", 2**53),
            (["pairs", 0, "candidate"], "tool_calls", 1.5), (["pairs", 0, "baseline"], "exec", True),
        ]
        for path, key, value in changes:
            data = deepcopy(self.data)
            dest = data
            for field in path:
                dest = dest[field]
            dest[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                trial.evaluate(data)

    def test_retry_summary_has_its_own_labels_and_denominator(self):
        spec = trial.read_input(EXAMPLE)["retry_replay"]
        self.data["retry_replay"] = spec
        self.rows.clear()
        result = trial.evaluate(self.data)
        replay = result["retry_replay"]
        self.assertEqual("declared", replay["source"])
        self.assertEqual("replay_only", result["status"])
        self.assertEqual([1], replay["gained_cases"])
        self.assertEqual(1, replay["baseline"]["missed_pauses"])
        self.assertEqual(0, result["cohorts"]["observed"]["pairs"])
        self.assertEqual(0, result["cohorts"]["replay"]["pairs"])
        self.rows.extend(pair(f"other-{i}") for i in range(3))
        spec["cases"][0]["expected_pause"] = False
        result = trial.evaluate(self.data)
        self.assertEqual("regression", result["status"])
        self.assertEqual([1], result["retry_replay"]["lost_cases"])
        self.assertEqual(1, result["retry_replay"]["candidate"]["false_pauses"])
        for invalid in ({"expected_pause": 1}, {"streak": -1}, {"task": self.rows[0]["task"]},
                        {"evidence": self.rows[0]["candidate"]["evidence"]}):
            bad = deepcopy(self.data)
            bad["retry_replay"]["cases"][0].update(invalid)
            with self.assertRaises(ValueError):
                trial.evaluate(bad)

    def test_capture_replay_stops_at_selected_receipt(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
            (root / ".gitignore").write_text("/.agents/local/\n", encoding="utf8")
            for args in (["init", "-q"], ["add", ".gitignore"], ["commit", "-qm", "base"]):
                subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=t@example.invalid",
                                "-c", "core.hooksPath=.disabled", "-c", "commit.gpgSign=false", *args],
                               check=True, cwd=root, capture_output=True, env=env)
            for exit_code in (1, 1, 0):
                run = subprocess.run(
                    [sys.executable, "-B", ROOT / "scripts/aios.py", "capture", "--task", "holdout",
                     "--check", "ui", "--run", "--apply", "--bind", digest("holdout"),
                     "--", sys.executable, "-B", "-c", f"raise SystemExit({exit_code})"],
                    env=env, cwd=root, capture_output=True, timeout=30)
                self.assertEqual(exit_code, run.returncode, run.stdout)
            ledger = root / capture.LEDGER
            before = ledger.read_bytes()
            receipts = capture.load(root)
            case = {"evidence": receipts[1]["evidence"], "expected_pause": True}
            self.rows.clear()
            self.data["retry_replay"] = {"baseline_limit": 3, "candidate_limit": 2, "cases": [case]}
            result = trial.evaluate(self.data, target=root)
            self.assertEqual("capture", result["retry_replay"]["source"])
            self.assertEqual([1], result["retry_replay"]["gained_cases"])
            self.assertEqual("insufficient", result["status"])
            self.assertNotIn("holdout", json.dumps(result))
            self.assertEqual(before, ledger.read_bytes())
            with self.assertRaises(ValueError):
                trial.evaluate(self.data)
            case["streak"] = 999
            with self.assertRaises(ValueError):
                trial.evaluate(self.data, target=root)
            del case["streak"]
            case["evidence"] = digest("missing")
            with self.assertRaises(ValueError):
                trial.evaluate(self.data, target=root)
            case["evidence"] = receipts[1]["evidence"]
            ledger.write_bytes(before.replace(b"holdout", b"modified"))
            with self.assertRaises(ValueError):
                trial.evaluate(self.data, target=root)

    def test_cli_read_only_strict_and_private(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.json"
            secret = "private-input"
            self.data["proposal"]["draft"] = f"touch {secret}"
            self.rows[0]["candidate"]["rework"] = 5
            raw = json.dumps(self.data)
            path.write_text(raw, encoding="utf-8")

            def run(*args):
                return subprocess.run([sys.executable, "-B", "-X", "utf8", str(ROOT / "scripts/trial.py"),
                                       "--input", str(path), *args], cwd=tmp, capture_output=True, encoding="utf-8")

            result = run("--strict")
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(json.loads(result.stdout)["status"], "regression")
            self.assertNotIn(secret, result.stdout + result.stderr)
            self.assertNotIn(self.rows[0]["task"], result.stdout)
            self.assertEqual(list(Path(tmp).iterdir()), [path])
            self.assertEqual(path.read_text(encoding="utf-8"), raw)
            self.assertEqual(run("--format", "markdown", "--lang", "ja").returncode, 0)
            for invalid in (raw.replace('"demo":', '"demo": true, "demo":'), "[" * 3000, " " * (2**21 + 1)):
                path.write_text(invalid, encoding="utf-8")
                result = run()
                self.assertEqual(result.returncode, 2)
                self.assertNotIn(secret, result.stdout + result.stderr)
                self.assertNotIn(str(path), result.stdout + result.stderr)
                self.assertEqual(json.loads(result.stdout)["status"], "blocked")
