"""Recovery is an independently labeled comparison. A mismatch must stay in the denominator."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/aios.py"
TASK = "private-key-7"
COMMAND = ("--task", TASK, "--route", "verify", "--route", "operate")


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name).resolve()
        self.root = self.work / "private-checkout"
        self.invoke("init")
        self.source = self.root / "private-source.py"
        self.source.write_bytes(b"# private-contents\n")
        self.ledger = self.root / ".agents/local/observations.jsonl"

    def invoke(self, name, *args, code=0, data=None):
        p = subprocess.run([sys.executable, "-B", str(CLI), name, "--target", self.root, *args],
                           cwd=self.work, input=data, capture_output=True, timeout=25)
        self.assertEqual(code, p.returncode, (p.stdout, p.stderr))
        self.assertNotIn(b"Traceback", p.stderr)
        if name == "recovery-check":
            self.assertNotIn(b"private-", p.stdout + p.stderr)
            self.assertNotIn(b"docs/ai", p.stdout + p.stderr)
        return p.stdout

    def handoff(self, outcome="passed"):
        self.invoke("handoff", "--task", TASK, "--summary", "private-summary", "--file", self.source.name,
                    "--check", "private-command", "--result", outcome)

    def compare(self, expected, event, *args, code=0):
        return json.loads(self.invoke("recovery-check", *COMMAND, "--expect", expected,
                                      "--event", event, *args, code=code))

    def test_every_relay_state_including_correct_negative_verdicts(self):
        states = set()

        def compare(status):
            result = self.compare(status, "case")
            row = result["observation"]
            self.assertTrue(result["matched"])
            self.assertEqual("preview", result["status"])
            self.assertEqual({"expected": status, "actual": status}, row["resume"])
            self.assertEqual("replay", row["kind"])
            self.assertFalse(self.ledger.exists())
            states.add(status)

        compare("missing")
        for result in ("failed", "pending", "passed"):
            self.handoff(result)
            compare("current" if result == "passed" else result)
        self.source.write_bytes(self.source.read_bytes() + b"\n")
        compare("changed")
        self.source.unlink()
        self.source.mkdir()
        compare("unavailable")
        log = max((self.root / "docs/ai/logs").glob("*.md"))
        with log.open("a", encoding="utf-8") as stream:
            stream.write(f"- [handoff:{TASK}] private-legacy\n")
        compare("legacy")
        schema = json.loads((ROOT / "protocol/relay-v1.schema.json").read_bytes())
        self.assertEqual(set(schema["properties"]["status"]["enum"]), states)

    def test_preview_binds_full_canonical_packet_and_preserves_independent_expectation(self):
        self.handoff()
        packet = json.loads(self.invoke("relay", *COMMAND, "--budget", "100"))
        digest = hashlib.sha256(json.dumps(packet, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        self.assertTrue(packet["requires_confirmation"])
        before = datetime.now(timezone.utc).date().isoformat()
        result = self.compare("failed", "run-1", "--budget", "100", code=1)
        self.assertFalse(result["matched"])
        row = result["observation"]
        self.assertEqual(digest, row["evidence"])
        source = [{"task": TASK, "repo": "app", "attempt": 1, "result": "passed",
                   "at": "2026-01-01T12:00:00Z", "evidence": "1" * 64}]
        attempt = subprocess.check_output([sys.executable, "-B", str(CLI), "first-attempts", "--jsonl",
                                           "--kind", "replay"], input=json.dumps(source).encode(), timeout=20)
        task = json.loads(attempt)["task"]
        self.assertRegex(task, r"^task-[0-9a-f]{64}$")
        self.assertEqual(task, row["task"])
        combined = attempt + json.dumps(row).encode() + b"\n"
        metrics = json.loads(subprocess.check_output(
            [sys.executable, "-B", str(CLI), "metrics", "--stdin", "--kind", "replay"], input=combined, timeout=20))
        self.assertEqual(2, metrics["rows"])
        self.assertEqual(1, metrics["tasks"])
        self.assertIn(row["date"], (before, datetime.now(timezone.utc).date().isoformat()))
        self.assertEqual({"expected": "failed", "actual": "current"}, row["resume"])
        self.assertEqual("preview", json.loads(self.invoke("observe", data=json.dumps(row).encode()))["status"])
        rerun = self.compare("current", "run-2")["observation"]
        self.assertEqual(task, rerun["task"])
        self.assertNotEqual(digest, rerun["evidence"])
        self.assertFalse(self.ledger.parent.exists())

    @unittest.skipUnless(shutil.which("git"), "Git required")
    def test_mismatches_are_recorded_once_and_replays_are_separate(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.handoff()
        first = self.compare("current", "case-1", "--apply")
        self.source.write_bytes(b"changed\n")
        second = self.compare("current", "case-2", "--kind", "observed", "--apply", code=1)
        self.assertEqual("applied", second["status"])
        self.assertFalse(second["matched"])
        self.assertEqual("changed", second["observation"]["resume"]["actual"])
        self.assertEqual("observed", second["observation"]["kind"])
        previous = self.ledger.read_bytes()
        self.assertEqual([first["observation"], second["observation"]],
                         [json.loads(line) for line in previous.splitlines()])
        self.assertEqual("duplicate-event", self.compare("changed", "case-2", "--apply", code=2)["code"])
        self.assertEqual(previous, self.ledger.read_bytes())
        for cohort, expected in [("replay", 1), ("observed", 0)]:
            metric = json.loads(self.invoke("metrics", "--kind", cohort))["recovery"]
            self.assertEqual(1, metric["denominator"])
            self.assertEqual(expected, metric["numerator"])

    def test_bad_inputs_and_missing_confirmation_never_become_observations(self):
        for args in [("--kind", "demo"), ("--budget", "0"), ("--route", "resume"), ("--route", "private-bad")]:
            self.assertEqual("blocked", self.compare("missing", "case", *args, code=2)["status"])
        self.assertEqual("blocked", self.compare("private-invalid", "case", code=2)["status"])
        self.assertEqual("blocked", self.compare("missing", TASK, code=2)["status"])
        self.assertEqual("blocked", self.compare("missing", "private-bad/id", code=2)["status"])
        self.invoke("recovery-check", *COMMAND, "--event", "case", code=2)
        routes = self.root / "docs/ai/routes.json"
        data = json.loads(routes.read_bytes())
        data["routes"]["operate"]["requires_confirmation"] = False
        routes.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual("blocked", self.compare("missing", "case", code=2)["status"])
        self.assertFalse(self.ledger.exists())


if __name__ == "__main__":
    unittest.main()
