"""Exercise adoption status separately from project data validation."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class DoctorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "sample"
        self.root.mkdir()

    def run_cli(self, command, *args):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / command), "--target", str(self.root), *args],
            capture_output=True, text=True,
        )

    def doctor(self, status="partial"):
        result = self.run_cli("doctor.py", "--format", "json")
        self.assertEqual(result.returncode, 0 if status == "ready" else 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], status)
        self.assertNotIn(str(self.root), result.stdout)
        self.assertTrue(report["actions"] or status == "ready")
        return report["checks"]

    def git(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        subprocess.run(
            ["git", "-c", "user.name=Tester", "-c", "user.email=test@example.org",
             "-c", "commit.gpgSign=false", "-c", "core.hooksPath=disabled-hooks", *args],
            cwd=self.root, capture_output=True, check=True, env=env,
        )

    def test_parent_markers_are_opt_in_and_never_change_the_target(self):
        self.init_facts()
        parent = self.root
        self.root = parent / "src" / "service"
        self.root.mkdir(parents=True)
        (self.root / ".git").mkdir()
        for command in ("detect.py", "doctor.py"):
            result = self.run_cli(command, "--format", "json")
            self.assertNotIn("ancestor_levels", json.loads(result.stdout))
            self.assertIn("--check-parents", result.stdout)
            result = self.run_cli(command, "--format", "json", "--check-parents")
            self.assertEqual(result.returncode, 0 if command == "detect.py" else 1)
            info = json.loads(result.stdout)
            self.assertEqual(info["ancestor_levels"], 2)
            self.assertNotIn(str(parent), result.stdout)
            self.assertNotIn("Example", result.stdout)
            self.assertFalse((self.root / "docs").exists())
        report = parent / "report.html"
        result = self.run_cli("doctor.py", "--check-parents", "--html", str(report), "--lang", "en",
                              "--format", "json")
        self.assertEqual(result.returncode, 1)
        info = json.loads(result.stdout)
        self.assertEqual(info["status"], "partial")
        self.assertEqual(info["checks"]["data"]["status"], "failed")
        self.assertEqual(len(info["actions"]), 1)
        self.assertNotIn("bridge", info["actions"][0])
        self.assertIn("2", info["actions"][0])
        html = report.read_text(encoding="utf-8")
        self.assertIn("2 levels up", html)
        self.assertNotIn("Repair the relay routes", html)
        self.assertNotIn(str(parent), html)

    def test_empty_target_gets_root_advice_instead_of_a_broken_bridge(self):
        for state, flags in (("not_requested", []), ("unconfirmed", ["--check-parents"])):
            page = self.root.parent / (state + ".html")
            result = self.run_cli("doctor.py", "--html", str(page), "--lang", "en",
                                  "--format", "json", *flags)
            self.assertEqual(result.returncode, 1, result.stderr)
            info = json.loads(result.stdout)
            self.assertEqual(state, info["parent_check"])
            self.assertNotIn("bridge", str(info["actions"]))
            self.assertNotIn("Restore required gates", str(info["actions"]))
            html = page.read_text(encoding="utf-8")
            self.assertIn("Check the workspace root first", html)
            self.assertEqual("--check-parents" in html, not flags)
            self.assertNotIn("Repair the relay routes", html)

    def test_parent_hint_stops_at_partial_or_existing_local_layer(self):
        self.init_facts()
        self.root = self.root / "product"
        local = self.root / "docs/ai"
        local.mkdir(parents=True)
        for name in ("project.json", "routes.json"):
            (local / name).write_text("{}", encoding="utf-8")
            for script in ("doctor.py", "detect.py"):
                result = self.run_cli(script, "--format", "json", "--check-parents")
                self.assertNotIn("ancestor_levels", json.loads(result.stdout))

    def test_parent_hint_does_not_follow_a_redirected_marker(self):
        self.init_facts()
        docs = self.root / "docs"
        moved = self.root / "elsewhere"
        docs.rename(moved)
        try:
            docs.symlink_to(moved, target_is_directory=True)
        except OSError:
            self.skipTest("Directory symlinks unavailable")
        self.root = self.root / "child"
        self.root.mkdir()
        result = self.run_cli("detect.py", "--format", "json", "--check-parents")
        self.assertNotIn("ancestor_levels", json.loads(result.stdout))

    def test_missing_layer_and_preserved_native_entry(self):
        self.assertEqual(self.doctor()["data"]["status"], "failed")
        entry = self.root / "AGENTS.md"
        entry.write_text("private-marker", encoding="utf-8")
        self.run_cli("init_project_os.py").check_returncode()
        checks = self.doctor()
        self.assertEqual(checks["entry"]["status"], "unconfirmed")
        self.assertEqual(checks["data"]["status"], "warnings")
        self.assertNotIn("private-marker", str(checks))
        self.assertIn("aios.py bridge", self.run_cli("doctor.py").stdout)
        self.assertEqual(entry.read_bytes(), b"private-marker")

    def init_facts(self):
        self.run_cli("init_project_os.py").check_returncode()
        project = self.root / "docs/ai/project.json"
        facts = json.loads(project.read_bytes())
        facts["project"]["summary"] = "Example"
        facts["commands"] = {"test": "python -m unittest"}
        facts["quality_gates"] = ["unit tests"]
        project.write_text(json.dumps(facts), encoding="utf-8")

    @unittest.skipUnless(shutil.which("git"), "Git required")
    def test_deep_checks_relay_contract_independently_of_task_evidence(self):
        self.init_facts()
        self.git("init", "-q")
        path = self.root / "docs/ai/routes.json"
        data = json.loads(path.read_bytes())
        resume = data["routes"]["resume"]
        absent = resume["gates"].pop()
        resume["gates"].append("private-marker")
        path.write_text(json.dumps(data), encoding="utf-8")
        self.git("add", ".gitignore", "AGENTS.md", ".agents", "docs")
        self.git("commit", "-qm", "partial relay")
        self.assertEqual(self.doctor("ready")["data"]["status"], "passed")
        self.assertEqual(2, self.run_cli("relay.py", "--task", "APP-7", "--route", "verify").returncode)
        for lang in ("zh", "en", "ja", "ru"):
            output = self.root / (lang + ".html")
            cli = self.run_cli("doctor.py", "--deep", "--format", "json", "--lang", lang, "--html", str(output))
            self.assertEqual(1, cli.returncode, cli.stderr)
            report = json.loads(cli.stdout)
            self.assertEqual(report["status"], "partial")
            self.assertEqual(report["checks"]["relay"]["missing_gates"], {"resume": [absent]})
            self.assertIn(absent, str(report["actions"]))
            html = output.read_text(encoding="utf-8")
            self.assertIn(absent, html)
            self.assertNotIn("private-marker", cli.stdout + html)
        resume["gates"].append(absent)
        del data["routes"]["operate"]
        path.write_text(json.dumps(data), encoding="utf-8")
        self.git("add", "docs/ai/routes.json")
        self.git("commit", "-qm", "restore required relay gates")
        cli = self.run_cli("doctor.py", "--task", "APP-7", "--format", "json")
        self.assertEqual(0, cli.returncode, cli.stderr)
        report = json.loads(cli.stdout)
        self.assertEqual(report["checks"]["relay"]["status"], "passed")
        self.assertEqual(report["insights"]["handoff"]["status"], "missing")
        self.assertIn("resume", report["review"])

    def test_strict_validates_local_mcp_locks_without_accessing_an_artifact_or_config(self):
        self.init_facts()
        manifest = self.root / "docs/ai/capabilities.json"
        lock = self.root / "docs/ai/capabilities.lock.json"
        entry = {"id": "codegraph", "type": "mcp-local", "scope": "project"}
        declared = {**entry, "state": {"configured": True, "enabled": True, "installed": True, "verified": False}}
        saved = {**entry, "artifact": "private-marker.zip", "artifact_sha256": "e" * 64}
        data = json.loads(manifest.read_bytes())
        data["capabilities"] = [declared]
        manifest.write_text(json.dumps(data), encoding="utf-8")
        data = json.loads(lock.read_bytes())
        for changes in ({}, {"type": "mcp-server"}, {"artifact_sha256": "f" * 63}, {"scope": "global"},
                        {"artifact": ""}, {"artifact": ["private-marker"]}, {"source_url": "private-marker"}):
            with self.subTest(changes=changes):
                data["capabilities"] = [{**saved, **changes}]
                lock.write_text(json.dumps(data), encoding="utf-8")
                cli = self.run_cli("validate_project_os.py", "--strict", "--format", "json")
                self.assertEqual(cli.returncode, int(bool(changes)), cli.stderr + cli.stdout)
                self.assertNotIn("private-marker", cli.stdout + cli.stderr)

    def test_deep_rejects_missing_route_unsafe_input_and_unconfirmed_operations(self):
        self.init_facts()
        path = self.root / "docs/ai/routes.json"
        original = path.read_bytes()
        for name in ("resume", "operate", "verify", "develop"):
            data = json.loads(original)
            routes = data["routes"]
            if name == "resume":
                del routes[name]
            elif name == "operate":
                routes[name]["requires_confirmation"] = False
            elif name == "verify":
                routes[name]["gates"] = ["private-marker"]
            else:
                (self.root / ".env.private-marker").write_bytes(b"")
                routes[name]["read"] = [".env.private-marker"]
            with self.subTest(name=name):
                path.write_text(json.dumps(data), encoding="utf-8")
                cli = self.run_cli("doctor.py", "--deep", "--format", "json")
                self.assertEqual(1, cli.returncode, cli.stderr)
                self.assertNotEqual(json.loads(cli.stdout)["checks"]["relay"]["status"], "passed")
                self.assertNotIn("private-marker", cli.stdout + cli.stderr)

    @unittest.skipUnless(shutil.which("git"), "Git required")
    def test_own_root_commit_and_unrecorded_edits(self):
        self.git("init", "-q", "..")
        self.init_facts()
        checks = self.doctor()
        self.assertEqual(checks["data"]["status"], "passed")
        self.assertEqual(checks["entry"]["status"], "linked")
        self.assertNotEqual(checks["git"]["status"], "root")
        self.git("init", "-q")
        self.git("add", "AGENTS.md")
        self.git("commit", "-qm", "entry only")
        self.assertEqual(self.doctor()["records"]["status"], "pending")
        self.git("add", ".gitignore", ".agents", "docs")
        self.assertEqual(self.doctor()["records"]["status"], "pending")
        self.git("commit", "-qm", "layer")
        (self.root / "unrelated.txt").write_text("unrelated", encoding="utf-8")
        self.assertEqual(self.doctor("ready")["records"]["status"], "committed")
        log = self.root / "docs/ai/logs/2001-01-01.md"
        log.write_text("new note", encoding="utf-8")
        self.assertEqual(self.doctor()["records"]["status"], "pending")
        self.git("add", "docs")
        self.git("commit", "-qm", "log")
        log.write_text("changed", encoding="utf-8")
        self.assertEqual(self.doctor()["records"]["status"], "pending")

    @unittest.skipUnless(shutil.which("git"), "Git required")
    def test_review_does_not_invoke_git_filters_or_confirm_filtered_records(self):
        self.git("init", "-q")
        self.init_facts()
        self.git("add", ".gitignore", "AGENTS.md", ".agents", "docs/ai")
        self.git("commit", "-qm", "layer")
        (self.root / ".gitattributes").write_bytes(b"AGENTS.md filter=example\n")
        self.git("config", "filter.example.clean", "echo launched > filter-ran && cat")
        entry = self.root / "AGENTS.md"
        entry.write_bytes(entry.read_bytes().replace(b"Before", b"BEFORE", 1))
        self.assertEqual(self.doctor()["records"]["status"], "unconfirmed")
        self.assertFalse((self.root / "filter-ran").exists())


if __name__ == "__main__":
    unittest.main()
