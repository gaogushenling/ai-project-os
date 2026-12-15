"""Exercise a cross-checkout exchange through independent CLI processes."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/aios.py"
TASK = ("--task", "开发-7")
ROUTES = ("--route", "verify", "--route", "operate")


class RelayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name).resolve()
        self.root = self.work / "first"
        self.cli("init")
        (self.root / "input.py").write_bytes(b"ok\n")

    def cli(self, name, *args, data=None, code=0):
        p = subprocess.run([sys.executable, "-B", str(CLI), name, "--target", str(self.root), *args],
                           input=data, capture_output=True, cwd=self.work, timeout=20)
        self.assertEqual(code, p.returncode, (p.stdout, p.stderr))
        self.assertNotIn(b"Traceback", p.stderr)
        return p.stdout

    def record(self, result="passed", *args, code=0):
        self.cli("handoff", *TASK, "--summary", "校验", "--file", "input.py",
                 "--check", "never run this text", "--next", "review", "--result", result,
                 *args, code=code)

    def relay(self, *args, **kwargs):
        return self.cli("relay", *TASK, *ROUTES, *args, **kwargs)

    def test_second_checkout_and_changed_local_policy(self):
        self.record("passed", "--why", "保留原始格式", "--tried", "A [lost] \"precision\"", "--tried", "B slow")
        snapshot = self.relay("--require-current")
        item = json.loads(snapshot)
        self.assertEqual("ai-project-os/relay/v1", item["protocol"])
        self.assertEqual("current", item["status"])
        self.assertEqual("保留原始格式", item["report"]["why"])
        self.assertEqual(["A [lost] \"precision\"", "B slow"], item["report"]["tried"])
        self.assertEqual("review", item["report"]["next"])
        self.assertEqual(["resume", "verify", "operate"], item["routes"])
        self.assertTrue(item["requires_confirmation"])
        self.assertIn("engineering_verification", item["gates"])
        self.assertIn("check_latest_task_evidence", item["gates"])
        self.assertNotIn(str(self.root), str(item))
        self.assertEqual(set(item["context_sha256"]),
                         {p for batch in item["budget"]["batches"] for p in batch["files"]})
        self.root = shutil.copytree(self.root, self.work / "second checkout")
        self.assertEqual(snapshot, self.relay("--verify-stdin", data=json.dumps(item, indent=2).encode()))
        self.cli("relay", *TASK, "--route", "verify", "--verify-stdin", data=snapshot, code=1)
        self.relay("--verify-stdin", "--budget", "5", data=snapshot, code=1)
        (self.root / "unrelated.txt").write_bytes(b"no effect")
        self.assertEqual(snapshot, self.relay("--verify-stdin", data=snapshot))
        rules = self.root / "AGENTS.md"
        rules.write_bytes(rules.read_bytes().replace(b"Working", b"Testing"))
        self.assertEqual(b"", self.relay("--verify-stdin", data=snapshot, code=1))
        self.assertEqual("current", json.loads(self.relay())["status"])  # Evidence itself didn't change.

    def test_schema_shapes_for_every_state_and_optional_external_validator(self):
        schema = json.loads(self.cli("relay", "--schema"))
        self.assertEqual(json.loads((ROOT / "protocol/relay-v1.schema.json").read_bytes()), schema)
        try:
            from jsonschema import Draft202012Validator
        except ImportError:
            validator = None
        else:
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(schema)

        def observe(status):
            response = self.relay("--require-current", code=int(status != "current"))
            packet = json.loads(response)
            self.assertEqual(status, packet["status"])
            self.assertEqual(set(schema["required"]), set(packet))
            self.assertEqual(schema["properties"]["protocol"]["const"], packet["protocol"])
            for key, name in (("report", "report"), ("source", "location"), ("budget", "budget")):
                if packet[key] is not None:
                    self.assertEqual(set(schema["$defs"][name]["required"]), set(packet[key]))
            if validator:
                validator.validate(packet)
            return response

        observe("missing")
        for outcome in ("passed", "failed", "pending"):
            self.record(outcome)
            observe("current" if outcome == "passed" else outcome)
        self.record()
        (self.root / "input.py").unlink()
        stale = observe("changed")
        self.relay("--verify-stdin", data=stale, code=1)
        (self.root / "input.py").mkdir()
        observe("unavailable")
        log = max((self.root / "docs/ai/logs").glob("*.md"))
        with log.open("a", encoding="utf-8") as f:
            f.write("- [handoff:开发-7] never echo legacy contents\n")
        self.assertNotIn(b"never echo", observe("legacy"))
        with log.open("a", encoding="utf-8") as f:
            f.write("- [handoff:开发-7] @aios-v1 {\n")
        observe("unavailable")

    def test_untrusted_input_can_never_set_receiver_policy(self):
        self.record()
        snapshot = self.relay()
        for key, value in (("task", "other"), ("requires_confirmation", 1), ("gates", []),
                           ("extra", True), ("report", None)):
            obj = json.loads(snapshot)
            obj[key] = value
            self.relay("--verify-stdin", data=json.dumps(obj).encode(), code=1)
        for invalid in (b"[]", b"{", b" " * (1024 * 1024 + 1), b"\xff", b'{"task":0,' + snapshot[1:],
                        snapshot.replace(b"/v1", b"/v2"), snapshot.replace(b"4000", b"NaN")):
            self.relay("--verify-stdin", data=invalid, code=2)
        for args in ((), ("--route", "resume"), ("--route", "nonsense"), (*ROUTES, "--budget", "0")):
            self.cli("relay", *TASK, *args, code=2)

    def test_damaged_route_does_not_export_a_pass_even_when_another_route_has_its_gates(self):
        self.record()
        routes = self.root / "docs/ai/routes.json"
        original = routes.read_bytes()
        for name in ("resume", "verify", "develop", "operate"):
            doc = json.loads(original)
            config = doc["routes"][name]
            if name == "operate":
                config["requires_confirmation"] = False
            else:
                other = "resume" if name != "resume" else "verify"
                doc["routes"][other]["gates"] += config["gates"]
                config["gates"] = []
            routes.write_text(json.dumps(doc), encoding="utf-8")
            self.relay("--route", "develop", "--require-current", code=2)

    def test_private_notes_and_private_context_are_not_exported(self):
        for flags in (("--why", "password=example-private"), ("--tried", "line\nanother"),
                      ("--tried", "a") * 9):
            self.record("passed", *flags, code=2)
        routes = self.root / "docs/ai/routes.json"
        doc = json.loads(routes.read_bytes())
        (self.root / ".env").write_bytes(b"not-for-export")
        doc["routes"]["verify"]["read"].append(".env")
        routes.write_text(json.dumps(doc), encoding="utf-8")
        self.assertEqual(b"", self.relay(code=2))

    @unittest.skipUnless(shutil.which("node"), "Optional JavaScript reader requires Node")
    def test_four_bridges_and_independent_reader(self):
        self.record("passed", "--why", "可追溯", "--tried", "old path failed")
        expected = self.relay()
        for tool in ("codex", "claude", "cursor", "copilot"):
            self.cli("bridge", "--tool", tool, "--apply")
            self.assertEqual(expected, self.relay())
        node = ["node", str(ROOT / "examples/read-relay.mjs")]
        view = json.loads(subprocess.run(node, input=expected, check=True, capture_output=True).stdout)
        self.assertEqual("可追溯", view["decision"])
        self.assertTrue(view["requires_confirmation"])
        self.assertEqual("current", view["status"])
        obj = json.loads(expected)
        obj["report"]["result"] = "failed"
        for invalid in (expected.replace(b"/v1", b"/v2"), json.dumps(obj).encode()):
            self.assertEqual(2, subprocess.run(node, input=invalid, capture_output=True).returncode)


if __name__ == "__main__":
    unittest.main()
