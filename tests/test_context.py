"""Black-box checks for the context planning CLI."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ContextTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.target = Path(tmp.name) / "project"
        shutil.copytree(ROOT / "assets/project-os", self.target)
        self.routes = self.target / "docs/ai/routes.json"

    def invoke(self, *args, fails=False):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/context.py"),
             "--target", str(self.target), "--format", "json", *args],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertNotIn("private-body", result.stdout + result.stderr)
        if fails:
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_bilingual_resume_keeps_action_gates_and_confirmation(self):
        for task in ("Resume work and DEPLOY", "继续处理任务并部署", "接手任务，发布"):
            with self.subTest(task=task):
                info = self.invoke("--task", task)
                self.assertEqual(set(info["routes"]), {"resume", "operate"})
                self.assertTrue(info["requires_confirmation"])
                self.assertIn("check_latest_task_evidence", info["gates"])
        combined = self.invoke("--task", "resume, test and release")
        self.assertIn("engineering_verification", combined["gates"])
        self.assertTrue(combined["requires_confirmation"])
        info = self.invoke("--route", "resume", "--route", "verify")
        self.assertIn("engineering_verification", info["gates"])
        self.assertIn("check_latest_task_evidence", info["gates"])

    def test_legacy_resume_signal_with_task_number(self):
        for task in ("继续 #123 并验证", "继续知识库 #1011，核对是否还需工作", "continue APP-1"):
            with self.subTest(task=task):
                self.assertIn("resume", self.invoke("--task", task)["routes"])
        self.assertIn("verify", self.invoke("--task", "继续 #123 并验证")["routes"])
        self.assertNotIn("resume", self.invoke("--task", "continue reading")["routes"])

    def test_action_outweighs_generic_project_keyword_with_custom_routes(self):
        doc = json.loads(self.routes.read_bytes())
        doc["routes"]["understand"]["signals"].append("项目")
        doc["routes"]["resume"]["signals"] = ["backlog"]
        self.routes.write_text(json.dumps(doc), encoding="utf-8")
        for task in ("继续处理项目交接并验证", "续办项目并验证", "backlog 项目验证"):
            self.assertEqual(set(self.invoke("--task", task)["routes"]), {"resume", "verify"})
        self.assertEqual(self.invoke("--task", "项目验证")["routes"], ["verify"])
        self.assertEqual(self.invoke("--task", "项目部署")["routes"], ["operate"])

    def test_default_and_word_boundaries(self):
        self.assertEqual(self.invoke("--task", "latest preview")["routes"], ["default"])
        self.assertEqual(self.invoke("--task", "修复登录问题")["routes"], ["develop"])
        self.invoke("--route", "unknown", fails=True)

    def test_deduplicates_entry_and_aliases_without_echoing_content(self):
        doc = json.loads(self.routes.read_bytes())
        (self.target / "notes.md").write_bytes("private-body 测试".encode())
        doc["routes"]["custom"] = {"signals": ["shortlist"], "read": [
            "notes.md", "./notes.md", "docs/../notes.md", "AGENTS.md"]}
        self.routes.write_text(json.dumps(doc), encoding="utf-8")
        info = self.invoke("--task", "shortlist private-body")
        files = {item["path"]: item["bytes"] for item in info["files"]}
        self.assertEqual(files["notes.md"], 19)
        self.assertEqual(len(files), info["file_count"])
        self.assertEqual(len(files), len(info["files"]))
        self.assertEqual(sum(files.values()), info["total_bytes"])
        self.assertIn("docs/ai/routes.json", files)
        self.assertIsNone(info["telemetry"])
        self.assertGreater(info["estimated_tokens"], 0)

    def test_fail_closed_on_unsafe_or_broken_route(self):
        outside = self.target.parent / "outside.md"
        outside.write_text("private-body", encoding="utf-8")
        doc = json.loads(self.routes.read_bytes())
        for target in ("../outside.md", str(outside), "missing.md"):
            doc["default"]["read"] = [target]
            self.routes.write_text(json.dumps(doc), encoding="utf-8")
            self.invoke("--route", "default", fails=True)
        doc["default"] = {"read": [], "requires_confirmation": "no"}
        self.routes.write_text(json.dumps(doc), encoding="utf-8")
        self.invoke("--route", "default", fails=True)

    def test_rejects_redirected_route_configuration(self):
        folder = self.routes.parent
        outside = folder.rename(self.target.parent / "external")
        if sys.platform == "win32":
            # A directory junction works even without Windows symlink privileges.
            import _winapi
            _winapi.CreateJunction(str(outside), str(folder))
        else:
            folder.symlink_to(outside, target_is_directory=True)
        self.invoke("--task", "review", fails=True)
