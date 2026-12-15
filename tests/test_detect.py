"""Discovery reads fixed manifests, never executes project commands."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class DetectTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "sample"
        self.root.mkdir()
        self.project = self.root / "docs/ai/project.json"

    def run_cli(self, script, *args):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / script), "--target", str(self.root), *args],
            capture_output=True, text=True,
        )

    def detect(self, *args):
        result = self.run_cli("detect.py", "--format", "json", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("private-marker", result.stdout)
        self.assertNotIn(str(self.root), result.stdout)
        return json.loads(result.stdout)

    def put(self, name, text=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_nested_roots_signals_and_non_execution(self):
        self.put("web/package.json", '{"scripts":{"test":"echo private-marker > executed"}}')
        self.put("web/pnpm-lock.yaml")
        (self.root / "web/.git").mkdir()
        self.put("services/api/pom.xml")
        self.put("services/api/.git", "gitdir: private-marker")
        self.put("pyproject.toml", "[tool.pytest.ini_options]\n")
        self.put("compose.yml", "private-marker")
        self.put(".github/workflows/ci.yml", "private-marker")
        self.put("AGENTS.md", "private-marker")
        self.put("node_modules/demo/package.json")
        before = set(self.root.rglob("*"))
        result = self.detect()
        self.assertEqual(before, set(self.root.rglob("*")))
        self.assertEqual({r["path"] for r in result["repositories"]}, {"web", "services/api"})
        evidence = {e["kind"] for e in result["evidence"]}
        self.assertTrue({"node", "python", "maven", "compose", "ci", "instructions"} <= evidence)
        self.assertIn("pnpm run test", {c["command"] for c in result["commands"]})
        self.assertTrue(all(c["cwd"] and c["source"] for c in result["commands"]))
        self.assertTrue(result["unknown"])
        self.assertNotIn("node_modules", str(result))

    def test_apply_is_opt_in_and_preserves_user_data(self):
        self.put("package.json", '{"scripts":{"test":"private-marker","build":"build"}}')
        self.put("package-lock.json")
        failed = self.run_cli("detect.py", "--apply", "--format", "json")
        self.assertEqual(failed.returncode, 1)
        self.assertFalse(self.project.exists())
        self.run_cli("init_project_os.py").check_returncode()
        data = json.loads(self.project.read_bytes())
        data["commands"]["test"] = {"command": "custom", "cwd": "web"}
        data["other"] = [True, "keep"]
        self.project.write_text(json.dumps(data), encoding="utf-8")
        before = self.project.read_bytes()
        self.assertFalse(self.detect()["applied"])
        self.assertEqual(self.project.read_bytes(), before)
        result = self.detect("--apply")
        self.assertEqual(result["applied"], ["commands.build"])
        data["commands"]["build"] = {"command": "npm run build", "cwd": "."}
        self.assertEqual(json.loads(self.project.read_bytes()), data)
        after = self.project.read_bytes()
        self.assertEqual(self.detect("--apply")["applied"], [])
        self.assertEqual(self.project.read_bytes(), after)

    def test_ambiguous_candidates_invalid_manifest_and_untrusted_links(self):
        self.run_cli("init_project_os.py").check_returncode()
        self.put("package.json", '{"scripts":{"test":"test"}}')
        self.put("package-lock.json")
        self.put("yarn.lock")
        self.put("child/package.json", "{private-marker")
        self.put("child/pom.xml")
        before = self.project.read_bytes()
        self.assertFalse(self.detect("--apply")["applied"])
        self.assertEqual(before, self.project.read_bytes())

    def test_read_only_framework_runtime_checks_and_service_count(self):
        self.put("package.json", json.dumps({
            "dependencies": {"react": "private-marker", "@internal/private-marker": "1"},
            "devDependencies": {"vite": "5.0"},
        }))
        self.put("pyproject.toml", '[project]\nrequires-python = ">=3.11, <4"\n')
        self.put(".github/workflows/check.yml",
                 "jobs:\n  check:\n    steps:\n      - run: npm run lint -- private-marker\n"
                 "      - run: |\n          python -m pytest -k private-marker\n          echo private-marker\n"
                 "      - run: echo npm run build\n")
        self.put("compose.yaml", "services:\n  private-marker:\n    image: private-marker\n"
                "  second:\n    environment:\n      KEY: private-marker\nvolumes:\n  data:\n")
        result = self.detect()
        facts = {item["source"]: item for item in result["evidence"]}
        self.assertEqual(facts["package.json"]["frameworks"], ["react", "vite"])
        self.assertEqual(facts["pyproject.toml"]["requires_python"], ">=3.11, <4")
        self.assertEqual(facts[".github/workflows/check.yml"]["checks"], ["lint", "test"])
        self.assertEqual(facts["compose.yaml"]["service_count"], 2)
        summary = self.run_cli("detect.py").stdout
        self.assertIn("requires_python", summary)
        self.assertIn("react", summary)
        self.assertNotIn("private-marker", summary)
        self.assertEqual(result["repositories"], [])
        self.assertFalse(result["applied"])

    def test_uncertain_shapes_do_not_emit_guesses(self):
        self.put("compose.yml", "services: {private-marker: {image: fake}}\n")
        self.put("pyproject.toml", '[project]\nrequires-python = "private-marker"\n')
        self.put(".github/workflows/check.yml", "name: private-marker\n# run: npm test\n")
        result = self.detect()
        for item in result["evidence"]:
            self.assertNotIn("service_count", item)
            self.assertNotIn("requires_python", item)
            self.assertFalse(item.get("checks"))

    def test_does_not_follow_external_file_links(self):
        outside = self.root.parent / "outside"
        outside.write_text('{"scripts":{"test":"private-marker"}}', encoding="utf-8")
        try:
            (self.root / "package.json").symlink_to(outside)
        except OSError:
            self.skipTest("symlinks unavailable")
        self.assertFalse(self.detect()["commands"])
        dest = self.root / "docs/ai"
        dest.mkdir(parents=True)
        self.project.symlink_to(outside)
        self.assertEqual(self.run_cli("detect.py", "--apply").returncode, 1)
        self.assertIn("private-marker", outside.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
