from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INIT_SCRIPT = ROOT / "scripts" / "init_project_os.py"
VALIDATE_SCRIPT = ROOT / "scripts" / "validate_project_os.py"
SELF_CHECK_SCRIPT = ROOT / "scripts" / "self_check.py"

CORE_FILES = {
    "AGENTS.md",
    ".agents/skills/project-memory/SKILL.md",
    "docs/ai/capabilities.json",
    "docs/ai/capabilities.lock.json",
    "docs/ai/project.json",
    "docs/ai/routes.json",
    "docs/ai/memory.json",
    "docs/ai/logs/2026-08-25.md",
}


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    # dataclasses and similar machinery look up cls.__module__ in sys.modules.
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


class ProjectOsTests(unittest.TestCase):
    def run_script(
        self,
        script: Path,
        *args: str,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(script), *args],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=check,
        )

    def init(self, target: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return self.run_script(
            INIT_SCRIPT,
            "--target",
            str(target),
            "--date",
            "2026-08-25",
            *args,
        )

    def test_initializes_only_the_core_project_layer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "customer-portal"
            result = self.init(target)

            self.assertIn("initialized", result.stdout.lower())
            for relative in CORE_FILES:
                self.assertTrue((target / relative).is_file(), relative)

            project = json.loads((target / "docs/ai/project.json").read_text(encoding="utf-8"))
            routes = json.loads((target / "docs/ai/routes.json").read_text(encoding="utf-8"))
            memory = json.loads((target / "docs/ai/memory.json").read_text(encoding="utf-8"))
            capabilities = json.loads(
                (target / "docs/ai/capabilities.json").read_text(encoding="utf-8")
            )
            capability_lock = json.loads(
                (target / "docs/ai/capabilities.lock.json").read_text(encoding="utf-8")
            )
            self.assertEqual("customer-portal", project["project"]["name"])
            self.assertEqual(1, project["schema_version"])
            self.assertEqual(1, routes["schema_version"])
            self.assertEqual(1, memory["schema_version"])
            self.assertEqual("project", capabilities["default_scope"])
            self.assertEqual(".agents/skills", capabilities["skill_directory"])
            self.assertEqual(".codex/config.toml", capabilities["mcp_config"])
            self.assertEqual([], capabilities["capabilities"])
            self.assertEqual("project", capability_lock["scope"])
            self.assertEqual([], capability_lock["capabilities"])
            self.assertIn("develop", routes["routes"])
            self.assertEqual([], memory["tool_failures"])

            generated = {
                path.relative_to(target).as_posix()
                for path in target.rglob("*")
                if path.is_file() and path.name != ".gitignore"
            }
            self.assertEqual(CORE_FILES, generated)

    def test_dry_run_is_non_mutating_and_uses_portable_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "preview"
            result = self.init(target, "--dry-run")

            self.assertIn("DRY RUN", result.stdout)
            self.assertIn("docs/ai/project.json", result.stdout)
            self.assertNotIn("docs\\ai\\project.json", result.stdout)
            self.assertFalse(target.exists())

    def test_prepares_parent_workspace_files_without_initializing_git(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "product-workspace"
            child_paths = []
            for name in ("api", "web"):
                child = workspace / name
                (child / ".git").mkdir(parents=True)
                (child / "README.md").write_text(f"{name} project\n", encoding="utf-8")
                child_paths.append(f"{name}/README.md")

            self.init(workspace)
            self.assertFalse((workspace / ".git").exists())
            route_path = workspace / "docs/ai/routes.json"
            routes = json.loads(route_path.read_text(encoding="utf-8"))
            routes["routes"]["develop"]["read"].extend(child_paths)
            route_path.write_text(json.dumps(routes), encoding="utf-8")

            result = self.run_script(
                VALIDATE_SCRIPT, "--target", str(workspace), "--format", "json"
            )
            payload = json.loads(result.stdout)
            self.assertEqual("pass", payload["status"])
            self.assertEqual(0, payload["summary"]["errors"])
            for name in ("api", "web"):
                self.assertFalse((workspace / name / "docs/ai").exists())
                self.assertFalse((workspace / name / "AGENTS.md").exists())

            # Re-running the workspace itself is not a nested initialization.
            replay = self.init(workspace)
            self.assertIn("INITIALIZED", replay.stdout)
            self.assertEqual(routes, json.loads(route_path.read_text(encoding="utf-8")))

    def test_parent_git_versions_shared_layer_without_tracking_child_code(self) -> None:
        git_binary = shutil.which("git")
        if git_binary is None:
            self.skipTest("Git is unavailable")

        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "product-workspace"
            workspace.mkdir()

            def git(root: Path, *args: str) -> str:
                result = subprocess.run(
                    [git_binary, "-C", str(root), *args],
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=True,
                )
                return result.stdout.strip()

            git(workspace, "init", "--quiet")
            for name in ("api", "web"):
                child = workspace / name
                child.mkdir()
                git(child, "init", "--quiet")
                (child / "README.md").write_text(f"{name} project\n", encoding="utf-8")
                git(child, "add", "--", "README.md")
                git(
                    child,
                    "-c", "user.name=Project OS Test",
                    "-c", "user.email=project-os-test@example.invalid",
                    "-c", "commit.gpgSign=false",
                    "commit", "--quiet", "--no-verify", "-m", "Test fixture",
                )

            self.init(workspace)
            gitignore = workspace / ".gitignore"
            with gitignore.open("a", encoding="utf-8") as stream:
                stream.write("/api/\n/web/\n")
            route_path = workspace / "docs/ai/routes.json"
            routes = json.loads(route_path.read_text(encoding="utf-8"))
            routes["routes"]["develop"]["read"].extend(
                ["api/README.md", "web/README.md"]
            )
            route_path.write_text(json.dumps(routes), encoding="utf-8")
            git(
                workspace, "add", "--", ".gitignore", "AGENTS.md",
                ".agents/skills/project-memory", "docs/ai",
            )

            staged = git(workspace, "ls-files", "--stage").splitlines()
            self.assertTrue(staged)
            self.assertTrue(all(line.startswith("100644 ") for line in staged))
            tracked = git(workspace, "ls-files").splitlines()
            self.assertIn("docs/ai/project.json", tracked)
            self.assertFalse(any(path.startswith(("api/", "web/")) for path in tracked))
            child_revisions = {
                name: git(workspace / name, "rev-parse", "HEAD")
                for name in ("api", "web")
            }
            git(
                workspace,
                "-c", "user.name=Project OS Test",
                "-c", "user.email=project-os-test@example.invalid",
                "-c", "commit.gpgSign=false",
                "commit", "--quiet", "--no-verify", "-m", "Record shared collaboration layer",
            )
            self.assertEqual(
                "Record shared collaboration layer",
                git(workspace, "log", "-1", "--format=%s", "--", "docs/ai/project.json"),
            )
            for name in ("api", "web"):
                child = workspace / name
                self.assertEqual(child_revisions[name], git(child, "rev-parse", "HEAD"))
                self.assertEqual(f"{name}/README.md", git(workspace, "check-ignore", "--", f"{name}/README.md"))
                self.assertEqual("README.md", git(child, "ls-files"))
                self.assertEqual(workspace.resolve(), Path(git(workspace, "rev-parse", "--show-toplevel")).resolve())
                self.assertEqual(child.resolve(), Path(git(child, "rev-parse", "--show-toplevel")).resolve())

            result = self.run_script(
                VALIDATE_SCRIPT, "--target", str(workspace), "--format", "json"
            )
            payload = json.loads(result.stdout)
            self.assertEqual("pass", payload["status"])
            self.assertEqual(0, payload["summary"]["errors"])

    def test_initializer_rejects_nested_layers_before_writing_even_with_force(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "product-workspace"
            self.init(workspace)
            child = workspace / "api"
            (child / ".git").mkdir(parents=True)
            (child / "README.md").write_text("existing project\n", encoding="utf-8")

            def snapshot():
                return {
                    path.relative_to(workspace).as_posix(): (
                        path.read_bytes() if path.is_file() else None
                    )
                    for path in workspace.rglob("*")
                }

            before = snapshot()
            for target in (child, child / "new-directory"):
                for flags in ((), ("--dry-run",), ("--force",), ("--force", "--dry-run")):
                    with self.subTest(target=target, flags=flags):
                        result = self.run_script(
                            INIT_SCRIPT,
                            "--target",
                            str(target),
                            "--date",
                            "2026-08-25",
                            *flags,
                            check=False,
                        )
                        self.assertNotEqual(0, result.returncode)
                        self.assertIn(str(workspace.resolve()), result.stderr)
                        self.assertIn("Reuse that workspace layer", result.stderr)
                        self.assertIn("--allow-nested", result.stderr)
                        self.assertNotIn("Traceback", result.stderr)
                        self.assertEqual(before, snapshot())

    def test_initializer_requires_explicit_nested_override_in_api_and_cli(self) -> None:
        module = load_module(INIT_SCRIPT, "init_project_os_nested")
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "product-workspace"
            self.init(workspace)
            child = workspace / "independent-project"
            parent_facts = (workspace / "docs/ai/project.json").read_bytes()
            for flags in ({}, {"force": True}, {"dry_run": True}):
                with self.subTest(flags=flags):
                    with self.assertRaisesRegex(ValueError, "ancestor root"):
                        module.initialize(child, date="2026-08-25", **flags)
                    self.assertFalse(child.exists())

            preview = module.initialize(
                child, date="2026-08-25", dry_run=True, allow_nested=True
            )
            self.assertIn(("created", "docs/ai/project.json"), preview)
            self.assertFalse(child.exists())

            initialized = self.init(child, "--allow-nested")
            self.assertIn("INITIALIZED", initialized.stdout)
            self.assertTrue((child / "docs/ai/project.json").is_file())
            self.assertEqual(parent_facts, (workspace / "docs/ai/project.json").read_bytes())

    def test_partial_ancestor_data_does_not_count_as_an_initialized_layer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "ordinary-directory"
            partial = workspace / "docs/ai/project.json"
            partial.parent.mkdir(parents=True)
            partial.write_text("{}\n", encoding="utf-8")
            child = workspace / "actual-project"

            result = self.init(child)
            self.assertIn("INITIALIZED", result.stdout)
            self.assertEqual("{}\n", partial.read_text(encoding="utf-8"))

    def test_existing_files_are_preserved_and_state_files_survive_force(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            project = target / "docs/ai/project.json"
            project.parent.mkdir(parents=True)
            project.write_text('{"keep": true}\n', encoding="utf-8")
            agreement = target / "AGENTS.md"
            agreement.write_text("user file\n", encoding="utf-8")

            first = self.init(target)
            # Existing state files are protected; other existing files are skipped.
            self.assertIn("protected", first.stdout.lower())
            self.assertIn("skipped", first.stdout.lower())
            self.assertEqual({"keep": True}, json.loads(project.read_text(encoding="utf-8")))
            self.assertEqual("user file\n", agreement.read_text(encoding="utf-8"))

            forced = self.init(target, "--force")
            self.assertIn("protected", forced.stdout.lower())
            # Filled project data survives even --force.
            self.assertEqual({"keep": True}, json.loads(project.read_text(encoding="utf-8")))
            # Template and protocol files are still refreshable with --force.
            self.assertIn("overwritten", forced.stdout.lower())
            self.assertNotEqual("user file\n", agreement.read_text(encoding="utf-8"))
            self.assertIn("AI collaboration", agreement.read_text(encoding="utf-8"))

    def test_force_preserves_custom_routes_and_existing_daily_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.init(target)
            routes = target / "docs/ai/routes.json"
            log = target / "docs/ai/logs/2026-08-25.md"
            custom = json.loads(routes.read_text(encoding="utf-8"))
            custom["routes"]["review"]["signals"].append("our-review")
            routes.write_text(json.dumps(custom), encoding="utf-8")
            log.write_bytes(b"- [handoff:APP-1] deferred\r\n")
            before = {p: p.read_bytes() for p in (routes, log)}
            for flags in (("--force", "--dry-run"), ("--force",)):
                output = self.init(target, *flags).stdout
                for path, data in before.items():
                    self.assertEqual(data, path.read_bytes())
                    self.assertIn("protected   " + path.relative_to(target).as_posix(), output)

    def test_resume_finds_exact_task_across_logs_and_preserves_real_action_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.init(target)
            routes = json.loads((target / "docs/ai/routes.json").read_text(encoding="utf-8"))["routes"]
            self.assertIn("resume", routes["resume"]["signals"])
            self.assertIn("续办", routes["resume"]["signals"])
            self.assertIn("check_latest_task_evidence", routes["resume"]["gates"])
            self.assertTrue(routes["operate"]["requires_confirmation"])
            logs = target / "docs/ai/logs"
            (logs / "2026-08-25.md").write_text("- [handoff:APP-1] open\n", encoding="utf-8")
            (logs / "2026-08-26.md").write_text(
                "- [handoff:APP-1] checked\n- [handoff:APP-10] unrelated\n"
                "- [handoff:APP-1] deferred\n", encoding="utf-8",
            )
            (logs / "notes.md").write_text("- [handoff:APP-1] draft\n", encoding="utf-8")
            before = {p: p.read_bytes() for p in logs.iterdir()}
            script = ROOT / "scripts/find_handoffs.py"
            def find(task: str, limit: str = "3") -> list:
                result = self.run_script(script, "--target", str(target), "--task", task, "--limit", limit)
                return json.loads(result.stdout)
            records = find("APP-1")
            self.assertEqual(["deferred", "checked", "open"], [r["summary"] for r in records])
            self.assertEqual("docs/ai/logs/2026-08-26.md", records[0]["path"])
            self.assertEqual(3, records[0]["line"])
            self.assertEqual(records[:1], find("APP-1", "1"))
            self.assertEqual([], find("APP-2"))
            self.assertEqual(before, {p: p.read_bytes() for p in logs.iterdir()})

    def test_resume_skips_markdown_examples_and_recognizes_utf8_bom(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.init(target)
            logs = target / "docs/ai/logs"
            (logs / "2026-08-26.md").write_text(
                "- [handoff:任务-1] closed\n~~~text\n- [handoff:任务-1] example\n~~~\n"
                "````md\n```\n- [handoff:任务-1] another example\n````\n",
                encoding="utf-8-sig",
            )
            script = ROOT / "scripts/find_handoffs.py"
            result = self.run_script(script, "--target", str(target), "--task", "任务-1")
            self.assertEqual([{"path": "docs/ai/logs/2026-08-26.md", "line": 1, "summary": "closed"}],
                             json.loads(result.stdout))

    def test_malformed_route_fields_report_findings_without_crashing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.init(target)
            path = target / "docs/ai/routes.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["routes"].pop("resume", None)  # Older layers have no resume route.
            path.write_text(json.dumps(data), encoding="utf-8")
            self.run_script(VALIDATE_SCRIPT, "--target", str(target))
            data["routes"]["develop"]["gates"].append({"invalid": True})
            data["routes"]["operate"]["requires_confirmation"] = "false"
            data["routes"]["review"]["signals"] = "review"
            data["routes"]["understand"]["signals"] = []
            data["routes"]["verify"]["signals"] = [" "]
            path.write_text(json.dumps(data), encoding="utf-8")
            result = self.run_script(VALIDATE_SCRIPT, "--target", str(target), "--format", "json", check=False)
            self.assertEqual(1, result.returncode)
            self.assertNotIn("Traceback", result.stderr)
            errors = [f["message"] for f in json.loads(result.stdout)["findings"] if f["level"] == "ERROR"]
            for name in ("develop", "review", "understand", "verify", "operate"):
                self.assertTrue(any(name in message for message in errors), name)

    def test_gitignore_update_is_idempotent_and_preserves_user_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            gitignore = target / ".gitignore"
            gitignore.write_text("dist/\n", encoding="utf-8")

            self.init(target)
            first = gitignore.read_text(encoding="utf-8")
            self.init(target)
            second = gitignore.read_text(encoding="utf-8")

            self.assertEqual(first, second)
            self.assertTrue(first.startswith("dist/\n"))
            self.assertIn("# AI Project OS: local-only files", first)
            self.assertIn(".codex/local/", first)
            self.assertIn(".agents/local/", first)
            self.assertIn("!.env.example", first)

    def test_initializer_rejects_sensitive_template_assets(self) -> None:
        module = load_module(INIT_SCRIPT, "init_project_os")
        with tempfile.TemporaryDirectory() as tmp:
            asset = Path(tmp) / "bad.md"
            asset.write_text("api_key = sk-proj-abcdefghijklmnopqrstuvwxyz", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "sensitive"):
                module.assert_safe_asset(asset)

    def test_template_rendering_escapes_project_names_for_json(self) -> None:
        module = load_module(INIT_SCRIPT, "init_project_os_render")

        rendered = module.render_text(
            '{"name": "{{project_name}}"}',
            date="2026-08-25",
            project_name='quoted"project',
        )

        self.assertEqual('quoted"project', json.loads(rendered)["name"])

    def test_initializer_rejects_a_date_that_could_escape_the_log_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target"
            result = self.run_script(
                INIT_SCRIPT,
                "--target",
                str(target),
                "--date",
                "../../outside",
                check=False,
            )

            self.assertNotEqual(0, result.returncode)
            self.assertFalse(target.exists())

    def test_validator_accepts_generated_project_and_reports_placeholders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "validated"
            self.init(target)

            result = self.run_script(
                VALIDATE_SCRIPT,
                "--target",
                str(target),
                "--format",
                "json",
            )
            payload = json.loads(result.stdout)

            self.assertEqual("pass", payload["status"])
            self.assertEqual(0, payload["summary"]["errors"])
            self.assertGreater(payload["summary"]["warnings"], 0)
            self.assertTrue(any(item["code"] == "project-placeholder" for item in payload["findings"]))

            strict = self.run_script(
                VALIDATE_SCRIPT,
                "--target",
                str(target),
                "--strict",
                check=False,
            )
            self.assertNotEqual(0, strict.returncode)

    def test_validator_detects_missing_invalid_and_unsafe_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.init(target)

            (target / "docs/ai/routes.json").unlink()
            missing = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json", check=False
            )
            missing_payload = json.loads(missing.stdout)
            self.assertEqual("fail", missing_payload["status"])
            self.assertTrue(any(item["code"] == "required-file-missing" for item in missing_payload["findings"]))

            (target / "docs/ai/routes.json").write_text("{not json", encoding="utf-8")
            invalid = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json", check=False
            )
            invalid_payload = json.loads(invalid.stdout)
            self.assertTrue(any(item["code"] == "json-invalid" for item in invalid_payload["findings"]))

            (target / "docs/ai/routes.json").write_text(
                json.dumps({"schema_version": 1, "routes": {}}, ensure_ascii=False),
                encoding="utf-8",
            )
            (target / "docs/ai/memory.json").write_text(
                '{"schema_version": 1, "token": "sk-proj-abcdefghijklmnopqrstuvwxyz"}',
                encoding="utf-8",
            )
            unsafe = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json", check=False
            )
            unsafe_payload = json.loads(unsafe.stdout)
            self.assertTrue(any(item["code"] == "possible-secret" for item in unsafe_payload["findings"]))

    def test_validator_rejects_route_targets_outside_the_project(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.init(target)
            route_path = target / "docs/ai/routes.json"
            routes = json.loads(route_path.read_text(encoding="utf-8"))
            routes["routes"]["develop"]["read"] = ["../../outside.md"]
            route_path.write_text(json.dumps(routes), encoding="utf-8")

            result = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json", check=False
            )
            payload = json.loads(result.stdout)
            self.assertTrue(any(item["code"] == "route-target-unsafe" for item in payload["findings"]))

    def test_validator_applies_route_safety_to_the_default_route(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.init(target)
            route_path = target / "docs/ai/routes.json"
            routes = json.loads(route_path.read_text(encoding="utf-8"))
            routes["default"]["read"] = ["../outside.md"]
            route_path.write_text(json.dumps(routes), encoding="utf-8")

            result = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json", check=False
            )
            payload = json.loads(result.stdout)
            self.assertTrue(any(item["code"] == "route-target-unsafe" for item in payload["findings"]))

    def test_validator_requires_the_core_product_delivery_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.init(target)
            route_path = target / "docs/ai/routes.json"
            routes = json.loads(route_path.read_text(encoding="utf-8"))
            routes["routes"]["develop"].pop("gates")
            route_path.write_text(json.dumps(routes), encoding="utf-8")

            result = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json", check=False
            )
            payload = json.loads(result.stdout)

            self.assertEqual("fail", payload["status"])
            self.assertTrue(any(item["code"] == "route-gates-missing" for item in payload["findings"]))

    def test_skill_entry_is_concise_and_routes_to_project_memory(self) -> None:
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")

        self.assertLessEqual(len(skill.splitlines()), 140)
        self.assertIn("name: ai-project-os", skill)
        self.assertIn("docs/ai/routes.json", skill)
        self.assertIn("docs/ai/project.json", skill)
        self.assertIn("docs/ai/memory.json", skill)
        self.assertNotIn("Java 工程规范", skill)
        self.assertNotIn("前端工程规范", skill)
        self.assertNotIn("九个阶段", skill)

    def test_chinese_docs_are_default_with_linked_english_edition(self) -> None:
        readme = (ROOT / "README_en.md").read_text(encoding="utf-8")
        readme_zh = (ROOT / "README.md").read_text(encoding="utf-8")
        skill = (ROOT / "SKILL_en.md").read_text(encoding="utf-8")
        skill_zh = (ROOT / "SKILL.md").read_text(encoding="utf-8")

        # Language links point at each other in both directions.
        self.assertIn("README.md", readme)
        self.assertIn("README_en.md", readme_zh)
        self.assertIn("SKILL.md", skill)
        self.assertIn("SKILL_en.md", skill_zh)

        def cjk_lines(text: str) -> list[str]:
            return [
                line
                for line in text.splitlines()
                if any("\u4e00" <= char <= "\u9fff" for char in line)
            ]

        # The default edition is Chinese. Keep English text separate from the language links.
        self.assertLessEqual(len(cjk_lines(readme)), 2)
        self.assertLessEqual(len(cjk_lines(skill)), 2)
        self.assertGreater(len(cjk_lines(readme_zh)), 10)
        self.assertGreater(len(cjk_lines(skill_zh)), 10)

    def test_getting_started_guides_people_and_ai_in_english_and_chinese(self) -> None:
        guide_path = ROOT / "docs" / "getting-started_en.md"
        guide_zh_path = ROOT / "docs" / "getting-started.md"

        self.assertTrue(guide_path.is_file(), "missing English getting-started guide")
        self.assertTrue(guide_zh_path.is_file(), "missing Chinese getting-started guide")

        guide = guide_path.read_text(encoding="utf-8")
        guide_zh = guide_zh_path.read_text(encoding="utf-8")
        readme = (ROOT / "README_en.md").read_text(encoding="utf-8")
        readme_zh = (ROOT / "README.md").read_text(encoding="utf-8")

        self.assertIn("getting-started.md", guide)
        self.assertIn("getting-started_en.md", guide_zh)
        self.assertIn("docs/getting-started_en.md", readme)
        self.assertIn("docs/getting-started.md", readme_zh)

        for expected in [
            "Give this repository to your AI",
            "Manual setup",
            "--dry-run",
            "Single repository",
            "Multi-repository workspace",
            "Git submodules",
            "Ignored nested repositories",
            "Daily use",
            "Updating an initialized project",
            "Rollback and removal",
            "Safety boundaries",
            "Troubleshooting",
            "Adoption checklist",
            "generated files, current limitations, and rollback",
            "git revert",
        ]:
            self.assertIn(expected, guide)

        for expected in [
            "把这个仓库交给 AI",
            "手动接入",
            "--dry-run",
            "单仓库",
            "多仓库工作区",
            "Git Submodule",
            "被父仓库忽略的嵌套仓库",
            "日常使用",
            "更新已初始化项目",
            "回退与卸载",
            "安全边界",
            "故障处理",
            "接入验收清单",
            "生成文件、当前限制和回退方式",
            "git revert",
        ]:
            self.assertIn(expected, guide_zh)

    def test_readmes_explain_the_personal_workbench_motivation(self) -> None:
        readme = (ROOT / "README_en.md").read_text(encoding="utf-8")
        readme_zh = (ROOT / "README.md").read_text(encoding="utf-8")

        for expected in [
            "## Motivation and purpose",
            "personal workbench",
            "naturally diverse",
            "project-level foundation",
            "takes the form of a project-level collaboration layer",
            "minimal common foundation",
            "manages adopted capabilities and their risk boundaries",
            "collaboration seamless across tools and sessions",
        ]:
            self.assertIn(expected, readme)

        for expected in [
            "## 初衷与目标",
            "个人 AI 开发工作台",
            "千人千面",
            "项目级底座",
            "以项目级协作层的形式存在",
            "最小共同基础",
            "管理已引入的能力及其风险边界",
            "AI 工具、IDE 和开发环境",
        ]:
            self.assertIn(expected, readme_zh)

    def test_readmes_embed_the_same_realtime_star_history_chart(self) -> None:
        editions = {
            "README.md": ("Star 增长记录", "许可证"),
            "README_en.md": ("Star History", "License"),
            "README_ja.md": ("スター数の推移", "ライセンス"),
            "README_ru.md": ("Динамика звёзд", "Лицензия"),
        }
        chart_link = (
            '<a href="https://www.star-history.com/'
            '?repos=gaogushenling%2Fai-project-os&type=date&legend=top-left">'
        )
        chart_url = (
            "https://api.star-history.com/chart?"
            "repos=gaogushenling/ai-project-os&type=date"
        )

        charts = set()
        for file, (heading, license_title) in editions.items():
            document = (ROOT / file).read_text(encoding="utf-8")
            self.assertNotIn("img.shields.io/github/stars", document)
            self.assertEqual(1, document.count(f"## {heading}"))
            self.assertEqual(1, document.count(chart_link))
            self.assertEqual(3, document.count(chart_url))
            self.assertEqual(3, document.count("sealed_token="))
            self.assertIn('media="(prefers-color-scheme: dark)"', document)
            self.assertIn('media="(prefers-color-scheme: light)"', document)
            alt = "Star History Chart" if file == "README_en.md" else heading
            self.assertIn(f'<img alt="{alt}"', document)
            start = document.index(f"## {heading}") + len(f"## {heading}")
            end = document.index(f"## {license_title}")
            self.assertLess(start, end)
            charts.add(document[start:end].replace(f'alt="{alt}"', 'alt=""'))
        self.assertEqual(1, len(charts))

    def test_repository_instructions_define_safe_ai_adoption(self) -> None:
        instructions_path = ROOT / "AGENTS.md"
        self.assertTrue(instructions_path.is_file(), "missing repository AI instructions")

        instructions = instructions_path.read_text(encoding="utf-8")
        for expected in [
            "inspect the target read-only",
            "--dry-run",
            "recommend",
            "rollback",
            "ask the user",
            "Do not",
            "absolute local paths",
            "docs/getting-started.md",
            "docs/getting-started_en.md",
            "docs/getting-started_ja.md",
            "docs/getting-started_ru.md",
        ]:
            self.assertIn(expected, instructions)

        portable_docs = "\n".join(
            [
                instructions,
                (ROOT / "README.md").read_text(encoding="utf-8"),
                (ROOT / "README_en.md").read_text(encoding="utf-8"),
                (ROOT / "docs/getting-started.md").read_text(encoding="utf-8"),
                (ROOT / "docs/getting-started_en.md").read_text(encoding="utf-8"),
            ]
        )
        self.assertNotRegex(portable_docs, r"[A-Za-z]:\\")
        self.assertNotIn("/home/", portable_docs.lower())
        self.assertNotIn("/users/", portable_docs.lower())

    def test_openai_metadata_uses_the_supported_interface_contract(self) -> None:
        metadata = (ROOT / "agents/openai.yaml").read_text(encoding="utf-8")

        self.assertTrue(metadata.startswith("interface:\n"))
        self.assertIn('  display_name: "AI Project OS"', metadata)
        self.assertIn('  short_description: "', metadata)
        self.assertIn('$ai-project-os', metadata)
        self.assertIn('default_prompt: "Use $ai-project-os', metadata)
        self.assertNotIn("请使用", metadata)

    def test_generated_project_has_a_concise_product_work_protocol(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.init(target)
            agreement = (target / "AGENTS.md").read_text(encoding="utf-8")

            for principle in [
                "user-visible outcome",
                "smallest complete scope",
                "only when relevant",
                "blocker, required risk, or later improvement",
                "plain language",
                "implementation, engineering verification, and product acceptance",
            ]:
                self.assertIn(principle, agreement)
            self.assertLessEqual(len(agreement.splitlines()), 50)

    def test_initialized_project_applies_the_protocol_automatically(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.init(target)
            agreement = (target / "AGENTS.md").read_text(encoding="utf-8")

        self.assertIn("applies automatically to every task", agreement)
        self.assertIn("does not need to invoke `$ai-project-os` explicitly", agreement)

        skill = (ROOT / "SKILL_en.md").read_text(encoding="utf-8")
        skill_zh = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("apply this protocol automatically", skill)
        self.assertIn("do not require the user to invoke `$ai-project-os`", skill)
        self.assertIn("自动应用本协议", skill_zh)
        self.assertIn("无需用户显式调用 `$ai-project-os`", skill_zh)

        guide = (ROOT / "docs/getting-started_en.md").read_text(encoding="utf-8")
        guide_zh = (ROOT / "docs/getting-started.md").read_text(encoding="utf-8")
        daily = guide.split("## Daily use", 1)[1].split("## Updating", 1)[0]
        daily_zh = guide_zh.split("## 日常使用", 1)[1].split("## 更新", 1)[0]
        self.assertIn("describe the task normally", daily)
        self.assertIn("automatically applies", daily)
        self.assertNotIn("$ai-project-os", daily)
        self.assertIn("直接描述任务", daily_zh)
        self.assertIn("自动应用", daily_zh)
        self.assertNotIn("$ai-project-os", daily_zh)

        readme = (ROOT / "README_en.md").read_text(encoding="utf-8")
        readme_zh = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("state the task normally", readme)
        self.assertIn("直接描述任务", readme_zh)

    def test_development_routes_encode_outcome_scope_risk_and_acceptance_gates(self) -> None:
        routes = json.loads(
            (ROOT / "assets/project-os/docs/ai/routes.json").read_text(encoding="utf-8")
        )["routes"]

        self.assertEqual(
            [
                "define_user_outcome",
                "define_minimum_complete_scope",
                "check_relevant_product_risks",
                "define_acceptance_evidence",
            ],
            routes["develop"]["gates"],
        )
        self.assertEqual(
            ["engineering_verification", "user_flow_acceptance"],
            routes["verify"]["gates"],
        )

    def test_portable_skill_does_not_hardcode_personal_git_preferences(self) -> None:
        portable_text = "\n".join(
            [
                (ROOT / "SKILL.md").read_text(encoding="utf-8"),
                (ROOT / "assets/project-os/AGENTS.md").read_text(encoding="utf-8"),
            ]
        ).lower()

        self.assertNotIn("git push", portable_text)
        self.assertNotIn("commit message", portable_text)

    def test_secret_patterns_come_from_one_shared_definition(self) -> None:
        common = load_module(ROOT / "scripts" / "_common.py", "common_secret_patterns")
        init_module = load_module(INIT_SCRIPT, "init_secret_patterns")
        validate_module = load_module(VALIDATE_SCRIPT, "validate_secret_patterns")
        installer = load_module(
            ROOT / "scripts" / "install_project_integration.py",
            "installer_secret_patterns",
        )

        def signature(patterns) -> list[tuple[str, int]]:
            return sorted((pattern.pattern, pattern.flags) for pattern in patterns)

        self.assertEqual(signature(common.SECRET_PATTERNS), signature(init_module.SECRET_PATTERNS))
        self.assertEqual(signature(common.SECRET_PATTERNS), signature(validate_module.SECRET_PATTERNS))
        self.assertEqual(signature(common.CLI_SECRET_PATTERNS), signature(installer.CLI_SECRET_PATTERNS))

    def test_validator_gitignore_rules_stay_in_sync_with_the_asset(self) -> None:
        validate_module = load_module(VALIDATE_SCRIPT, "validate_gitignore_rules")
        asset = (ROOT / "assets" / "project-os" / ".gitignore.append").read_text(encoding="utf-8")
        asset_rules = tuple(
            line.strip()
            for line in asset.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        )

        self.assertEqual(tuple(validate_module.GITIGNORE_RULES), asset_rules)

    def test_validator_accepts_project_declared_paths_and_rejects_unsafe_ones(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "declared"
            self.init(target)
            capabilities_path = target / "docs/ai/capabilities.json"
            capabilities = json.loads(capabilities_path.read_text(encoding="utf-8"))
            capabilities["skill_directory"] = ".claude/skills"
            capabilities["mcp_config"] = ".claude/mcp.toml"
            capabilities_path.write_text(json.dumps(capabilities), encoding="utf-8")

            accepted = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json"
            )
            accepted_payload = json.loads(accepted.stdout)
            self.assertEqual("pass", accepted_payload["status"])
            self.assertFalse(
                any(item["code"] == "capability-path-invalid" for item in accepted_payload["findings"])
            )

            capabilities["mcp_config"] = "../outside.toml"
            capabilities_path.write_text(json.dumps(capabilities), encoding="utf-8")
            rejected = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json", check=False
            )
            rejected_payload = json.loads(rejected.stdout)
            self.assertTrue(
                any(item["code"] == "capability-path-invalid" for item in rejected_payload["findings"])
            )

    def test_validator_enforces_memory_entry_contract_and_expiry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "memory-hygiene"
            self.init(target)
            memory_path = target / "docs/ai/memory.json"
            memory = json.loads(memory_path.read_text(encoding="utf-8"))
            memory["tool_failures"] = [{"id": "broken-tool", "evidence": "exit 1"}]
            memory_path.write_text(json.dumps(memory), encoding="utf-8")

            contract = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json", check=False
            )
            contract_payload = json.loads(contract.stdout)
            self.assertTrue(
                any(item["code"] == "memory-entry-contract" for item in contract_payload["findings"])
            )

            memory["tool_failures"][0].update(
                {"resolution": "fixed", "verified_at": "2026-08-25"}
            )
            memory["corrections"] = [
                {
                    "id": "stale-decision",
                    "evidence": "old approach",
                    "resolution": "superseded",
                    "verified_at": "2026-08-25",
                    "expires_at": "2020-01-01",
                }
            ]
            memory_path.write_text(json.dumps(memory), encoding="utf-8")

            expiry = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json"
            )
            expiry_payload = json.loads(expiry.stdout)
            self.assertEqual("pass", expiry_payload["status"])
            self.assertTrue(
                any(item["code"] == "memory-entry-expired" for item in expiry_payload["findings"])
            )
            self.assertFalse(
                any(item["code"] == "memory-entry-contract" for item in expiry_payload["findings"])
            )

            memory["corrections"][0]["expires_at"] = "not-a-date"
            memory_path.write_text(json.dumps(memory), encoding="utf-8")
            invalid_date = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json", check=False
            )
            invalid_payload = json.loads(invalid_date.stdout)
            self.assertTrue(
                any(item["code"] == "memory-entry-contract" for item in invalid_payload["findings"])
            )

    def test_self_check_exercises_the_complete_package(self) -> None:
        result = self.run_script(SELF_CHECK_SCRIPT)
        self.assertIn("PROJECT INTEGRATIONS CHECKED", result.stdout)
        self.assertIn("SELF CHECK PASSED", result.stdout)


if __name__ == "__main__":
    unittest.main()
