"""Offline behavior and safety checks for project recommendations."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import recommend
from _common import tree_hash


class Recommendations(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        self.root.mkdir()

    def write(self, relative, data):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")

    def inventory(self, entries, locks):
        self.write("docs/ai/capabilities.json", {"schema_version": 1, "capabilities": entries})
        self.write("docs/ai/capabilities.lock.json", {"schema_version": 1, "capabilities": locks})

    def report(self, task="", limit=3, include_production_risk=False):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with patch("subprocess.Popen", side_effect=AssertionError("no commands")), \
                patch("socket.socket", side_effect=AssertionError("no networking")):
            report = recommend.recommend(self.root, task, limit, include_production_risk)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        self.assertNotIn("private-material", json.dumps(report))
        self.assertTrue(report["offline"])
        self.assertLessEqual(len(report["recommendations"]), limit)
        return report

    def ids(self, task="", limit=3):
        return [row["id"] for row in self.report(task, limit)["recommendations"]]

    def test_empty_root_and_bilingual_task_priority(self):
        self.assertEqual(self.ids(), [])
        for task in ("定位跨文件调用链和影响范围", "Trace cross-file dependencies", "codegraph"):
            self.assertEqual(self.ids(task, 1), ["codegraph"])
        self.assertEqual(self.ids("排查异常根因", 1), ["systematic-debugging"])

    def test_stack_evidence_and_alternatives_do_not_echo_manifests(self):
        self.write("private-material/package.json", {"dependencies": {"react": "18", "pg": "8"},
                  "scripts": {"test": "echo private-material"}})
        self.write("api/pom.xml", "<project/>")
        self.write("services/api/pyproject.toml", "[project]\nname='private-material'")
        self.write("compose.yaml", "services:\n  db:\n    image: postgres:15")
        self.write(".github/workflows/test.yml", "  run: npm test private-material")
        result = self.report()
        profile = result["profile"]
        self.assertTrue({"node", "react", "postgresql", "docker", "java", "python"} <= set(profile["stack"]))
        self.assertTrue(profile["ci"])
        self.assertIn("package.json", profile["evidence"])
        self.assertIn("react-best-practices", self.ids())
        self.assertTrue(all(r["reason"] and r["alternatives"] for r in result["recommendations"]))
        self.assertEqual(self.ids("优化数据库慢查询 private-material", 1), ["sql-optimizer"])
        self.assertEqual(self.ids("Docker container setup", 1), ["docker-helper"])

    def test_vue_browser_and_performance_choose_one_tool(self):
        self.write("package.json", {"dependencies": {"vue": "3"}})
        self.assertNotIn("react-best-practices", self.ids("review UI"))
        for task, choice in (("浏览器端到端测试", "playwright-cli"),
                             ("persistent browser session", "playwright-mcp"),
                             ("Chrome performance trace", "chrome-devtools-mcp")):
            selected = self.ids(task)
            self.assertEqual(selected[0], choice)
            self.assertEqual(len(set(selected) & {"playwright-cli", "playwright-mcp", "chrome-devtools-mcp"}), 1)

    def test_existing_files_config_and_overlap(self):
        self.write(".agents/skills/docker-helper/SKILL.md", "private-material")
        self.write(".codex/config.toml", '[mcp_servers.playwright-mcp]\ncommand="private-material"\n')
        self.assertNotIn("docker-helper", self.ids("Docker"))
        self.assertNotIn("playwright-cli", self.ids("browser testing"))
        self.write(".agents/skills/playwright-cli/SKILL.md", "local")
        self.assertIn("overlap", {i["code"] for i in self.report()["issues"]})

    def test_local_drift_source_changes_and_opaque_ids(self):
        location = ".agents/skills/sql-optimizer"
        self.write(location + "/SKILL.md", "original")
        skill = {"id": "sql-optimizer", "installed_path": location}
        entry = {"id": "terminal-skills", "type": "skill-project", "selected_skills": [skill],
                 "source_url": "https://example.invalid/private-material"}
        lock = {**entry, "selected_skills": [{**skill, "content_sha256": tree_hash(self.root / location)}]}
        self.inventory([entry, {"id": "private-material"}], [lock])
        first = self.report("SQL performance")
        self.assertNotIn("sql-optimizer", self.ids("SQL performance"))
        codes = {issue["code"] for issue in first["issues"]}
        self.assertTrue({"source-migration", "lock-drift"} <= codes)
        self.assertNotIn("hash-drift", codes)
        self.write(location + "/SKILL.md", "changed")
        self.assertIn("hash-drift", {i["code"] for i in self.report()["issues"]})

    def test_unsafe_locked_path_and_mcp_hash(self):
        skill = {"id": "private-material", "installed_path": "../outside"}
        entry = {"id": "terminal-skills", "type": "skill-project", "selected_skills": [skill]}
        mcp = {"id": "context7", "type": "mcp-server", "config_path": ".codex/config.toml"}
        self.inventory([entry, mcp], [entry, {**mcp, "config_sha256": "stale"}])
        self.write(mcp["config_path"], "# BEGIN AI PROJECT OS MCP context7\n"
                   '[mcp_servers.context7]\ncommand="private-material"\n# END AI PROJECT OS MCP context7\n')
        codes = {i["code"] for i in self.report()["issues"]}
        self.assertTrue({"unsafe-path", "hash-drift"} <= codes)

    def test_no_production_by_accident_and_cli_is_read_only(self):
        self.write("Dockerfile", "FROM private-material\n")
        for task in ("", "SQL query", "do not deploy to Vercel", "检查生产日志"):
            self.assertFalse(any(r["tier"] == "production-risk" for r in self.report(task)["recommendations"]))
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "recommend.py"),
                                 "--target", str(self.root), "--limit", "1", "--format", "json"],
                                capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout)["recommendations"][0]["id"], "docker-helper")

    def test_java_python_and_other_existing_alternatives(self):
        self.write("build.gradle.kts", 'plugins { java }')
        self.write("pyproject.toml", '[tool.pytest.ini_options]\naddopts = "private-material"')
        row = self.report()["recommendations"][0]
        self.assertIn("python -m pytest", row["alternatives"])
        self.assertIn("java", row["reason"])
        self.assertEqual(self.ids("AWS Python SDK integration", 1), ["aws-sdk-python-usage"])

    def test_stale_project_and_selected_skill_metadata(self):
        self.inventory([{"id": "sentry-agent-skills"}], [{"id": "sentry-agent-skills"}])
        self.assertIn("source-migration", {row["code"] for row in self.report()["issues"]})
        entry = {"id": "playwright-cli", "type": "skill-project", "selected_skills": [{
            "id": "playwright-cli", "installed_path": ".agents/skills/playwright-cli",
            "source_url": "https://example.invalid/private-material"}]}
        self.inventory([entry], [entry])
        self.assertIn("source-migration", {row["code"] for row in self.report()["issues"]})

    def test_redirected_skill_tree_rejected_without_hashing(self):
        folder = self.root / ".agents/skills/link"
        folder.parent.mkdir(parents=True)
        outside = self.root.parent / "outside"
        outside.mkdir()
        (outside / "SKILL.md").write_text("private-material", encoding="utf-8")
        if sys.platform == "win32":
            import _winapi
            _winapi.CreateJunction(str(outside), str(folder))
        else:
            folder.symlink_to(outside, target_is_directory=True)
        item = {"id": "superpowers", "type": "skill-project", "selected_skills": [{
            "id": "link", "installed_path": ".agents/skills/link", "content_sha256": "no"}]}
        self.inventory([item], [item])
        with patch.object(recommend, "matches_tree_hash", side_effect=AssertionError("linked tree")):
            result = recommend.recommend(self.root)
        self.assertIn("unsafe-path", {row["code"] for row in result["issues"]})

    def test_named_deployment_only_and_dedicated_provider(self):
        self.write("wrangler.toml", "private-material")
        self.assertNotIn("deploy-to-vercel", self.ids("don't deploy to Vercel"))
        self.assertNotIn("deploy-to-vercel", self.ids("compare options to deploy to Vercel or Cloudflare"))
        self.assertNotIn("cloudflare-wrangler", self.ids("review Cloudflare configuration"))
        for task in ("deploy to Vercel", "部署到 Cloudflare"):
            self.assertFalse(any(x["tier"] == "production-risk" for x in self.report(task)["recommendations"]))
        for task in ("don't deploy to Vercel", "不部署到 Vercel", "避免部署到Vercel", "How to deploy to Vercel?"):
            result = self.report(task, include_production_risk=True)
            self.assertFalse(any(x["tier"] == "production-risk" for x in result["recommendations"]))
        self.assertEqual(self.report("部署到 Cloudflare", 1, True)["recommendations"][0]["id"], "cloudflare-wrangler")
        self.assertEqual(self.report("deploy to Vercel", 1, True)["recommendations"][0]["id"], "deploy-to-vercel")

    def test_goal_and_evidence_have_priority_over_generic_fallback(self):
        self.write("package.json", {"devDependencies": {"@playwright/test": "1"}, "dependencies": {"react": "19"}})
        self.assertEqual(self.ids("查 React API 文档", 1), ["context7"])
        self.assertEqual(self.ids("优化首屏 Core Web Vitals", 1), ["cloudflare-web-perf"])
        self.assertEqual(self.ids("实现 MCP server", 1), ["mcp-builder"])
        self.assertIn("@playwright/test", self.report("浏览器测试")["recommendations"][0]["alternatives"])

    def test_hardlinked_manifest_is_not_opened_by_detection(self):
        outside = self.root.parent / "external"
        outside.write_text('{"dependencies":{"react":"private-material"}}', encoding="utf-8")
        (self.root / "package.json").hardlink_to(outside)
        with patch.object(recommend.detect, "read_small", side_effect=AssertionError("linked file read")):
            self.assertEqual(recommend.recommend(self.root)["profile"]["stack"], [])

    def test_risky_cli_requires_a_flag_and_affirmative_request(self):
        args = [sys.executable, "-B", str(SCRIPTS / "recommend.py"), "--target", str(self.root),
                "--task", "deploy to Vercel", "--format", "json"]
        default = subprocess.run(args, check=True, capture_output=True)
        self.assertEqual(json.loads(default.stdout)["recommendations"], [])
        explicit = subprocess.run(args + ["--include-production-risk"], check=True, capture_output=True)
        self.assertEqual(json.loads(explicit.stdout)["recommendations"][0]["id"], "deploy-to-vercel")

    def test_examples_do_not_profile_the_host_but_can_be_targeted(self):
        self.write("examples/web/package.json", {"dependencies": {"react": "18", "pg": "8"},
                                                "scripts": {"test": "echo private-material"}})
        self.write("samples/pyproject.toml", "[tool.pytest.ini_options]")
        self.write("services/__fixtures__/Dockerfile", "FROM scratch")
        self.write("fixtures/.github/workflows/demo.yml", "run: npm test")
        self.write("fixtures/.git", "gitdir: private-material")
        self.write("Examples/schema.sql", "-- example")
        self.assertEqual(self.report()["profile"], {"stack": [], "evidence": [], "ci": False,
                                                  "repositories": 0, "existing": []})
        self.assertEqual(self.ids(), [])
        for sample in (self.root / "examples", self.root / "examples/web"):
            report = recommend.recommend(sample)
            self.assertIn("react", report["profile"]["stack"])
            self.assertIn("react-best-practices", [item["id"] for item in report["recommendations"]])
        self.assertTrue(any("examples/web/" in f["source"] for f in recommend.detect.detect(self.root)["evidence"]))

    def test_real_service_keeps_its_own_markers_and_checks(self):
        self.write("services/orders/.git", "gitdir: project")
        self.write("services/orders/pom.xml", "<project/>")
        self.write("examples/project/package.json", {"scripts": {"test": "npm test"}})
        self.write("fixtures/pyproject.toml", "[tool.pytest.ini_options]")
        result = self.report()
        self.assertEqual(result["profile"]["stack"], ["java"])
        self.assertEqual(result["profile"]["repositories"], 1)
        self.assertEqual(result["recommendations"][0]["alternatives"], ["mvn test"])

    def test_scripts_infer_python_without_reading_code_or_following_links(self):
        self.write("scripts/nested/hidden.py", "not a top-level script")
        outside = self.root.parent / "external.py"
        outside.write_text("linked", encoding="utf-8")
        (self.root / "scripts/linked.py").hardlink_to(outside)
        self.assertEqual(self.ids(), [])
        self.write("scripts/private-material.py", "raise SystemExit(1)")
        with patch.object(recommend.detect, "read_small", side_effect=AssertionError("script body read")):
            result = self.report()
        self.assertEqual(result["profile"]["stack"], ["python"])
        self.assertEqual(result["profile"]["evidence"], ["scripts/*.py"])
