from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import install_project_integration as installer

INIT_SCRIPT = ROOT / "scripts" / "init_project_os.py"
INSTALL_SCRIPT = ROOT / "scripts" / "install_project_integration.py"
VALIDATE_SCRIPT = ROOT / "scripts" / "validate_project_os.py"


class ProjectIntegrationTests(unittest.TestCase):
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

    def initialize(self, target: Path) -> None:
        self.run_script(
            INIT_SCRIPT,
            "--target",
            str(target),
            "--date",
            "2026-08-25",
        )

    def test_root_skill_location_requires_an_explicit_repository_skill_file(self) -> None:
        repo = "https://github.com/example/tool"
        project = {"repository_url": repo}
        for path, expected in (("blob/main/SKILL.md", ("main", ".")),
                               ("tree/v1/skills/ordinary", ("v1", "skills/ordinary"))):
            self.assertEqual(expected, installer.github_skill_location(project, {"source_url": f"{repo}/{path}"}))
        for path in ("blob/main/README.md", "blob/main/sub/SKILL.md", "blob//SKILL.md"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                installer.github_skill_location(project, {"source_url": f"{repo}/{path}"})

    def test_root_skill_installs_only_documents_from_local_or_cloned_repository(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            source = Path(tmp) / "source"
            self.initialize(target)
            project = installer.find_integration(installer.read_json(installer.DEFAULT_CATALOG), "agent-skill-eval")
            skill = installer.find_skill(project, "skill-eval")
            expected = {"SKILL.md", "LICENSE", "references/cli-reference.md", "references/sub/example.json"}
            for name in expected | {".git/config", "README.md", "src/main.py", "pyproject.toml",
                                    "references/.git/config", "references/run.py"}:
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(name, encoding="utf-8")

            def fake_git(command, **kwargs):
                if command[:2] == ["git", "clone"]:
                    self.assertEqual("main", command[command.index("--branch") + 1])
                    shutil.copytree(source, command[-1])
                else:
                    self.assertEqual(["rev-parse", "HEAD"], command[-2:])
                return subprocess.CompletedProcess(command, 0, stdout="a" * 40)

            for local in (True, False):
                root, manifest, lock = installer.ensure_project(target)
                with self.subTest(local=local), patch.object(subprocess, "run", side_effect=fake_git) as git:
                    installer.install_skill(root, manifest, lock, project, skill,
                                            source_dir=source if local else None, force=True)
                    self.assertEqual(0 if local else 2, git.call_count)
                    installed = target / ".agents/skills/skill-eval"
                    self.assertEqual(expected, {p.relative_to(installed).as_posix()
                                                for p in installed.rglob("*") if p.is_file()})
                    self.assertFalse((installed / ".git").exists())
                    self.assertEqual("local" if local else "a" * 40, lock["capabilities"][0]["revision"])

    def test_invalid_root_skill_cannot_replace_existing_installation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            source = Path(tmp) / "source"
            (source / "references").mkdir(parents=True)
            self.initialize(target)
            args = ("--target", str(target), "--id", "agent-skill-eval", "--skill", "skill-eval",
                    "--source-dir", str(source))
            (source / "SKILL.md").write_bytes(b"first")
            self.run_script(INSTALL_SCRIPT, *args)
            lock = target / "docs/ai/capabilities.lock.json"
            before = lock.read_bytes()
            (source / "SKILL.md").unlink()
            missing = self.run_script(INSTALL_SCRIPT, *args, "--force", check=False)
            self.assertIn("does not contain SKILL.md", missing.stderr)
            (source / "SKILL.md").write_bytes(b"second")
            outside = Path(tmp) / "outside.md"
            outside.write_bytes(b"outside")
            try:
                (source / "references/linked.md").hardlink_to(outside)
            except OSError:
                # Some sandboxed filesystems prohibit links even in temporary directories.
                (source / "LICENSE").mkdir()
            refused = self.run_script(INSTALL_SCRIPT, *args, "--force", check=False)
            self.assertNotEqual(0, refused.returncode)
            self.assertEqual(b"first", (target / ".agents/skills/skill-eval/SKILL.md").read_bytes())
            self.assertEqual(before, lock.read_bytes())
            self.run_script(VALIDATE_SCRIPT, "--target", str(target))

    def test_selected_skill_preserves_its_own_license_alongside_the_repository_license(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            self.initialize(target)
            source = Path(tmp) / "source"
            source.mkdir()
            (source / "SKILL.md").write_text("Example skill", encoding="utf-8")
            self.run_script(INSTALL_SCRIPT, "--target", str(target), "--id", "sentry-agent-plugin",
                            "--skill", "sentry-instrument", "--source-dir", str(source))
            for file in ("capabilities.json", "capabilities.lock.json"):
                entry = installer.read_json(target / "docs/ai" / file)["capabilities"][0]
                self.assertEqual("MIT", entry["license_id"])
                child = entry["selected_skills"][0]
                self.assertEqual("Apache-2.0", child["license_id"])
                self.assertTrue(child["license_url"].endswith("/skills/sentry-instrument/SKILL.md"))
            self.run_script(VALIDATE_SCRIPT, "--target", str(target))

    def test_selected_skill_is_installed_and_locked_at_project_scope(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "project"
            source = root / "systematic-debugging"
            source.mkdir(parents=True)
            (source / "SKILL.md").write_text(
                "---\nname: systematic-debugging\ndescription: Debug systematically.\n---\n",
                encoding="utf-8",
            )
            (source / "reference.md").write_text("evidence first\n", encoding="utf-8")
            (source / ".git").mkdir()
            (source / ".git/config").write_bytes(b"local checkout metadata")
            (source / "sub").mkdir()
            (source / "sub/.git").write_bytes(b"gitdir: elsewhere\n")
            self.initialize(target)

            result = self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "superpowers",
                "--skill",
                "systematic-debugging",
                "--source-dir",
                str(source),
            )

            installed = target / ".agents/skills/systematic-debugging"
            self.assertIn("project", result.stdout.lower())
            self.assertTrue((installed / "SKILL.md").is_file())
            self.assertTrue((installed / "reference.md").is_file())
            self.assertFalse((installed / ".git").exists())
            self.assertFalse((installed / "sub/.git").exists())
            self.assertEqual(b"local checkout metadata", (source / ".git/config").read_bytes())
            manifest = json.loads(
                (target / "docs/ai/capabilities.json").read_text(encoding="utf-8")
            )
            lock = json.loads(
                (target / "docs/ai/capabilities.lock.json").read_text(encoding="utf-8")
            )
            capability = manifest["capabilities"][0]
            locked = lock["capabilities"][0]
            self.assertEqual("project", capability["scope"])
            self.assertEqual("skill-project", capability["type"])
            self.assertTrue(capability["state"]["installed"])
            self.assertTrue(capability["state"]["enabled"])
            self.assertFalse(capability["state"]["verified"])
            self.assertEqual(
                ".agents/skills/systematic-debugging",
                capability["selected_skills"][0]["installed_path"],
            )
            self.assertEqual("local", locked["revision"])
            self.assertRegex(locked["content_sha256"], r"^[0-9a-f]{64}$")

    def test_bytecode_is_excluded_without_hiding_skill_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "project"
            source = root / "source"
            cache = Path("scripts/__pycache__/helper.cpython-312.pyc")
            (source / cache.parent).mkdir(parents=True)
            (source / cache).write_bytes(b"source cache")
            (source / cache.parent / "data.txt").write_bytes(b"tracked")
            (source / "SKILL.md").write_bytes(b"test")
            self.initialize(target)
            self.run_script(INSTALL_SCRIPT, "--target", str(target), "--id", "superpowers",
                            "--skill", "systematic-debugging", "--source-dir", str(source))
            installed = target / ".agents/skills/systematic-debugging"
            self.assertFalse((installed / cache).exists())
            self.assertEqual(b"tracked", (installed / cache.parent / "data.txt").read_bytes())
            (installed / cache).write_bytes(b"runtime cache")
            self.run_script(VALIDATE_SCRIPT, "--target", str(target))
            for extra in ("scripts/__pycache__/data.txt", "scripts/standalone.pyc", "SKILL.md"):
                with self.subTest(extra=extra):
                    path = installed / extra
                    previous = path.read_bytes() if path.exists() else None
                    path.write_bytes(b"modified")
                    result = self.run_script(VALIDATE_SCRIPT, "--target", str(target), check=False)
                    self.assertIn("capability-hash-mismatch", result.stdout)
                    if previous is None:
                        path.unlink()
                    else:
                        path.write_bytes(previous)

            # Pre-upgrade locks included every file, with length-prefixed paths and bytes.
            legacy = hashlib.sha256()
            for path in sorted(p for p in installed.rglob("*") if p.is_file()):
                for part in (path.relative_to(installed).as_posix().encode(), path.read_bytes()):
                    legacy.update(len(part).to_bytes(8, "big") + part)
            lock = target / "docs/ai/capabilities.lock.json"
            data = json.loads(lock.read_text(encoding="utf-8"))
            data["capabilities"][0]["selected_skills"][0]["content_sha256"] = legacy.hexdigest()
            lock.write_text(json.dumps(data), encoding="utf-8")
            before = lock.read_bytes()
            self.run_script(VALIDATE_SCRIPT, "--target", str(target))
            self.assertEqual(before, lock.read_bytes())
            (installed / "SKILL.md").write_bytes(b"changed")
            result = self.run_script(VALIDATE_SCRIPT, "--target", str(target), check=False)
            self.assertIn("capability-hash-mismatch", result.stdout)

    def test_installing_another_skill_cannot_relock_unrelated_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "project"
            source = root / "source"
            source.mkdir()
            (source / "SKILL.md").write_bytes(b"source")
            self.initialize(target)
            args = ("--target", str(target), "--id", "superpowers", "--source-dir", str(source))
            self.run_script(INSTALL_SCRIPT, *args, "--skill", "systematic-debugging")
            first = target / ".agents/skills/systematic-debugging/SKILL.md"
            first.write_bytes(b"unexpected change")
            lock = target / "docs/ai/capabilities.lock.json"
            before = lock.read_bytes()
            result = self.run_script(INSTALL_SCRIPT, *args, "--skill", "test-driven-development", check=False)
            self.assertNotEqual(0, result.returncode)
            self.assertIn("systematic-debugging", result.stderr)
            self.assertEqual(before, lock.read_bytes())
            self.assertFalse((target / ".agents/skills/test-driven-development").exists())
            first.write_bytes(b"source")
            # Old collection locks stored a single source revision at the top level.
            old = json.loads(lock.read_text(encoding="utf-8"))
            old["capabilities"][0]["revision"] = "a" * 40
            old["capabilities"][0]["selected_skills"][0].pop("revision", None)
            lock.write_text(json.dumps(old), encoding="utf-8")
            self.run_script(INSTALL_SCRIPT, *args, "--skill", "test-driven-development")
            self.run_script(VALIDATE_SCRIPT, "--target", str(target))
            project = json.loads(lock.read_text(encoding="utf-8"))["capabilities"][0]
            self.assertEqual("mixed", project["revision"])
            self.assertEqual({"systematic-debugging": "a" * 40, "test-driven-development": "local"},
                             {s["id"]: s["revision"] for s in project["selected_skills"]})

    def test_mismatched_skill_selections_block_validation_and_installation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "project"
            source = root / "source"
            source.mkdir()
            (source / "SKILL.md").write_bytes(b"source")
            self.initialize(target)
            args = ("--target", str(target), "--id", "superpowers", "--source-dir", str(source))
            self.run_script(INSTALL_SCRIPT, *args, "--skill", "systematic-debugging")
            path = target / "docs/ai/capabilities.lock.json"
            lock = json.loads(path.read_text(encoding="utf-8"))
            project = lock["capabilities"][0]
            first = project["selected_skills"][0]
            for selection in ([], [None], [first, first], [dict(first, installed_path="wrong")]):
                with self.subTest(selection=selection):
                    project["selected_skills"] = selection
                    path.write_text(json.dumps(lock), encoding="utf-8")
                    before = path.read_bytes()
                    result = self.run_script(VALIDATE_SCRIPT, "--target", str(target), check=False)
                    self.assertIn("capability-lock-drift", result.stdout)
                    result = self.run_script(INSTALL_SCRIPT, *args, "--skill", "test-driven-development", check=False)
                    self.assertNotEqual(0, result.returncode)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertEqual(before, path.read_bytes())
                    self.assertFalse((target / ".agents/skills/test-driven-development").exists())

    def test_force_install_rejects_same_source_and_both_nested_directions(self) -> None:
        for package, skill_id in (("superpowers", "systematic-debugging"), ("agent-skill-eval", "skill-eval")):
            with self.subTest(skill=skill_id), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / "project"
                self.initialize(target)
                destination = target / ".agents/skills" / skill_id
                child = destination / "inner"
                child.mkdir(parents=True)
                for source in (destination, child, destination.parent):
                    (source / "SKILL.md").write_bytes(source.name.encode())

                def snapshot():
                    return {p: p.read_bytes() for p in target.rglob("*") if p.is_file()}

                before = snapshot()
                for source in (destination, child, destination.parent):
                    result = self.run_script(
                        INSTALL_SCRIPT, "--target", str(target), "--id", package, "--skill", skill_id,
                        "--source-dir", str(source), "--force", check=False)
                    self.assertNotEqual(0, result.returncode)
                    self.assertIn("overlap", result.stderr)
                    self.assertEqual(before, snapshot())

    def test_force_install_preserves_previous_copy_after_copy_or_publish_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            source = Path(tmp) / "source"
            source.mkdir()
            self.initialize(target)
            (source / "SKILL.md").write_bytes(b"first")
            self.run_script(INSTALL_SCRIPT, "--target", str(target), "--id", "superpowers",
                            "--skill", "systematic-debugging", "--source-dir", str(source))
            (source / "SKILL.md").write_bytes(b"second")
            project = installer.find_integration(installer.read_json(installer.DEFAULT_CATALOG), "superpowers")
            skill = installer.find_skill(project, "systematic-debugging")
            root, manifest, lock = installer.ensure_project(target)
            destination = root / ".agents/skills/systematic-debugging"
            rename = Path.rename

            def fail_publication(path, new):
                if new == destination and (path / "SKILL.md").read_bytes() == b"second":
                    raise OSError("publish failed")
                return rename(path, new)

            def snapshot():
                return {p: p.read_bytes() for p in target.rglob("*") if p.is_file()}

            before = snapshot()
            for failure in (patch.object(shutil, "copytree", side_effect=OSError("copy failed")),
                            patch.object(Path, "rename", fail_publication)):
                with failure, self.assertRaisesRegex(OSError, "failed"):
                    installer.install_skill(root, manifest, lock, project, skill, source_dir=source, force=True)
                self.assertEqual(before, snapshot())
                self.assertEqual(b"second", (source / "SKILL.md").read_bytes())
                self.assertEqual({"project-memory", skill["id"]}, {p.name for p in destination.parent.iterdir()})

    def test_failed_recovery_retains_a_complete_previous_installation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = root / "source"
            destination = root / "skills/sample"
            source.mkdir()
            destination.mkdir(parents=True)
            (destination / "SKILL.md").write_bytes(b"original")
            (source / "SKILL.md").write_bytes(b"replacement")
            rename = Path.rename

            def fail_renames_to_destination(path, new):
                if new == destination:
                    raise PermissionError("directory locked")
                return rename(path, new)

            with patch.object(Path, "rename", fail_renames_to_destination), self.assertRaises(ValueError) as error:
                installer.stage_skill(root, source, destination, documents=False, force=True)
            backup, = destination.parent.glob("*/previous")
            self.assertIn(str(backup), str(error.exception))
            self.assertEqual(b"original", (backup / "SKILL.md").read_bytes())

    def test_installer_never_replaces_files_owned_by_a_nested_repository(self) -> None:
        for boundary in ("docs", "docs/ai", ".agents/skills", ".agents/skills/systematic-debugging",
                         ".agents/skills/systematic-debugging/examples", ".codex"):
            with self.subTest(boundary=boundary), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / "project"
                source = Path(tmp) / "source"
                source.mkdir()
                (source / "SKILL.md").write_bytes(b"new")
                self.initialize(target)
                marker = target / boundary / ".git"
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_bytes(b"gitdir: elsewhere\n")
                before = {p: p.read_bytes() for p in target.rglob("*") if p.is_file()}
                args = (("--id", "context7", "--command", "npx") if boundary == ".codex" else
                        ("--id", "superpowers", "--skill", "systematic-debugging", "--source-dir", str(source)))
                refused = self.run_script(INSTALL_SCRIPT, "--target", str(target), *args, "--force", check=False)
                self.assertNotEqual(0, refused.returncode)
                self.assertNotIn("Traceback", refused.stderr)
                self.assertEqual(before, {p: p.read_bytes() for p in target.rglob("*") if p.is_file()})

    def test_skill_install_does_not_overwrite_without_force(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "project"
            source = root / "skill"
            source.mkdir(parents=True)
            (source / "SKILL.md").write_text("first\n", encoding="utf-8")
            self.initialize(target)
            args = (
                "--target",
                str(target),
                "--id",
                "superpowers",
                "--skill",
                "systematic-debugging",
                "--source-dir",
                str(source),
            )
            self.run_script(INSTALL_SCRIPT, *args)
            (source / "SKILL.md").write_text("second\n", encoding="utf-8")

            refused = self.run_script(INSTALL_SCRIPT, *args, check=False)
            self.assertNotEqual(0, refused.returncode)
            self.assertEqual(
                "first\n",
                (target / ".agents/skills/systematic-debugging/SKILL.md").read_text(
                    encoding="utf-8"
                ),
            )

            self.run_script(INSTALL_SCRIPT, *args, "--force")
            self.assertEqual(
                "second\n",
                (target / ".agents/skills/systematic-debugging/SKILL.md").read_text(
                    encoding="utf-8"
                ),
            )

    def test_mcp_is_configured_in_project_disabled_and_without_secret_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            self.initialize(target)

            self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "context7",
                "--command",
                "npx",
                "--arg=-y",
                "--arg=@upstash/context7-mcp",
                "--env-var",
                "CONTEXT7_API_KEY",
            )

            config = (target / ".codex/config.toml").read_text(encoding="utf-8")
            self.assertIn("[mcp_servers.context7]", config)
            self.assertIn('command = "npx"', config)
            self.assertIn('args = ["-y", "@upstash/context7-mcp"]', config)
            self.assertIn('env_vars = ["CONTEXT7_API_KEY"]', config)
            self.assertIn("enabled = false", config)
            self.assertNotIn("api_key =", config.lower())

            manifest = json.loads(
                (target / "docs/ai/capabilities.json").read_text(encoding="utf-8")
            )
            state = manifest["capabilities"][0]["state"]
            self.assertFalse(state["installed"])
            self.assertFalse(state["enabled"])
            self.assertTrue(state["configured"])
            self.assertFalse(state["verified"])

    def test_mcp_can_be_explicitly_enabled_and_uses_environment_variable_names_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            self.initialize(target)

            enabled = self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "context7",
                "--url",
                "https://mcp.example.test/mcp",
                "--bearer-token-env-var",
                "CONTEXT7_TOKEN",
                "--enable",
            )
            self.assertIn("enabled", enabled.stdout.lower())
            config = (target / ".codex/config.toml").read_text(encoding="utf-8")
            self.assertIn('url = "https://mcp.example.test/mcp"', config)
            self.assertIn('bearer_token_env_var = "CONTEXT7_TOKEN"', config)
            self.assertIn("enabled = true", config)

            rejected = self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "context7",
                "--url",
                "https://mcp.example.test/mcp",
                "--bearer-token-env-var",
                "secret-value-not-a-name",
                "--force",
                check=False,
            )
            self.assertNotEqual(0, rejected.returncode)

            secret_arg = self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "context7",
                "--command",
                "context7",
                "--arg=--api-key=sk-proj-abcdefghijklmnopqrstuvwxyz",
                "--force",
                check=False,
            )
            self.assertNotEqual(0, secret_arg.returncode)

    def test_mcp_installer_preserves_user_config_and_rejects_an_unmanaged_duplicate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            self.initialize(target)
            config = target / ".codex/config.toml"
            config.parent.mkdir(parents=True)
            config.write_text(
                'model = "gpt-example"\n\n[mcp_servers.context7]\ncommand = "custom"\n',
                encoding="utf-8",
            )

            result = self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "context7",
                "--command",
                "npx",
                "--arg=@upstash/context7-mcp",
                check=False,
            )

            self.assertNotEqual(0, result.returncode)
            self.assertEqual(
                'model = "gpt-example"\n\n[mcp_servers.context7]\ncommand = "custom"\n',
                config.read_text(encoding="utf-8"),
            )

    def test_source_available_integration_requires_exact_license_acceptance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            self.initialize(target)

            refused = self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "sentry-mcp",
                "--url",
                "https://mcp.sentry.example/mcp",
                check=False,
            )
            self.assertNotEqual(0, refused.returncode)
            self.assertIn("FSL-1.1-Apache-2.0", refused.stderr)

            accepted = self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "sentry-mcp",
                "--url",
                "https://mcp.sentry.example/mcp",
                "--accept-license",
                "FSL-1.1-Apache-2.0",
            )
            self.assertEqual(0, accepted.returncode)
            manifest = json.loads(
                (target / "docs/ai/capabilities.json").read_text(encoding="utf-8")
            )
            self.assertEqual("source-available", manifest["capabilities"][0]["license_kind"])

    def test_installer_respects_project_declared_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "project"
            source = root / "skill"
            source.mkdir(parents=True)
            (source / "SKILL.md").write_text(
                "---\nname: systematic-debugging\ndescription: Debug systematically.\n---\n",
                encoding="utf-8",
            )
            self.initialize(target)
            manifest_path = target / "docs/ai/capabilities.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["skill_directory"] = ".claude/skills"
            manifest["mcp_config"] = ".claude/mcp.toml"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "superpowers",
                "--skill",
                "systematic-debugging",
                "--source-dir",
                str(source),
            )
            self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "context7",
                "--command",
                "npx",
                "--arg=@upstash/context7-mcp",
            )

            self.assertTrue((target / ".claude/skills/systematic-debugging/SKILL.md").is_file())
            self.assertTrue((target / ".claude/mcp.toml").is_file())
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            entries = {item["id"]: item for item in manifest["capabilities"]}
            self.assertEqual(
                ".claude/skills/systematic-debugging",
                entries["superpowers"]["selected_skills"][0]["installed_path"],
            )
            self.assertEqual(".claude/mcp.toml", entries["context7"]["config_path"])

            validated = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json"
            )
            payload = json.loads(validated.stdout)
            self.assertEqual("pass", payload["status"])
            self.assertFalse(
                any(item["code"] == "capability-path-invalid" for item in payload["findings"])
            )

    def test_installer_rejects_unsafe_declared_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            self.initialize(target)
            manifest_path = target / "docs/ai/capabilities.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["mcp_config"] = "../outside.toml"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            refused = self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "context7",
                "--command",
                "npx",
                "--arg=@upstash/context7-mcp",
                check=False,
            )

            self.assertNotEqual(0, refused.returncode)
            self.assertFalse(Path(tmp, "outside.toml").exists())

    def test_installer_rejects_a_missing_declared_path_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            self.initialize(target)
            manifest_path = target / "docs/ai/capabilities.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest.pop("skill_directory")
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            refused = self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "superpowers",
                "--skill",
                "systematic-debugging",
                "--source-dir",
                str(tmp),
                check=False,
            )

            self.assertNotEqual(0, refused.returncode)
            self.assertFalse((target / ".agents/skills/systematic-debugging").exists())

    def test_validator_rejects_non_project_scope_and_lock_drift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "project"
            self.initialize(target)
            manifest_path = target / "docs/ai/capabilities.json"
            lock_path = target / "docs/ai/capabilities.lock.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["default_scope"] = "global"
            manifest["capabilities"] = [
                {
                    "id": "context7",
                    "type": "mcp-server",
                    "scope": "global",
                    "state": {
                        "installed": False,
                        "enabled": False,
                        "configured": False,
                        "verified": False,
                    },
                }
            ]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            lock_path.write_text(
                json.dumps({"schema_version": 1, "scope": "project", "capabilities": []}),
                encoding="utf-8",
            )

            result = self.run_script(
                VALIDATE_SCRIPT,
                "--target",
                str(target),
                "--format",
                "json",
                check=False,
            )
            payload = json.loads(result.stdout)
            codes = {item["code"] for item in payload["findings"]}
            self.assertIn("capability-scope-invalid", codes)
            self.assertIn("capability-lock-drift", codes)


    def test_validator_detects_skill_content_and_mcp_config_drift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "project"
            source = root / "skill"
            source.mkdir(parents=True)
            (source / "SKILL.md").write_text(
                "---\nname: systematic-debugging\ndescription: Debug systematically.\n---\n",
                encoding="utf-8",
            )
            self.initialize(target)
            self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "superpowers",
                "--skill",
                "systematic-debugging",
                "--source-dir",
                str(source),
            )
            self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "context7",
                "--command",
                "npx",
                "--arg=@upstash/context7-mcp",
            )

            baseline = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json"
            )
            self.assertEqual("pass", json.loads(baseline.stdout)["status"])

            skill_md = target / ".agents/skills/systematic-debugging/SKILL.md"
            original_skill = skill_md.read_text(encoding="utf-8")
            skill_md.write_text(original_skill + "tampered\n", encoding="utf-8")
            skill_drift = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json", check=False
            )
            self.assertIn(
                "capability-hash-mismatch",
                {item["code"] for item in json.loads(skill_drift.stdout)["findings"]},
            )
            skill_md.write_text(original_skill, encoding="utf-8")

            config = target / ".codex/config.toml"
            original_config = config.read_text(encoding="utf-8")
            config.write_text(
                original_config.replace("enabled = false", "enabled = true"),
                encoding="utf-8",
            )
            config_drift = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json", check=False
            )
            self.assertIn(
                "capability-hash-mismatch",
                {item["code"] for item in json.loads(config_drift.stdout)["findings"]},
            )

            config.write_text("user-owned config\n", encoding="utf-8")
            block_missing = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json", check=False
            )
            self.assertIn(
                "capability-config-drift",
                {item["code"] for item in json.loads(block_missing.stdout)["findings"]},
            )

    def test_validator_warns_when_lock_hashes_are_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "project"
            source = root / "skill"
            source.mkdir(parents=True)
            (source / "SKILL.md").write_text(
                "---\nname: systematic-debugging\ndescription: Debug systematically.\n---\n",
                encoding="utf-8",
            )
            self.initialize(target)
            self.run_script(
                INSTALL_SCRIPT,
                "--target",
                str(target),
                "--id",
                "superpowers",
                "--skill",
                "systematic-debugging",
                "--source-dir",
                str(source),
            )
            lock_path = target / "docs/ai/capabilities.lock.json"
            lock = json.loads(lock_path.read_text(encoding="utf-8"))
            lock["capabilities"][0]["selected_skills"][0].pop("content_sha256")
            lock_path.write_text(json.dumps(lock, ensure_ascii=False), encoding="utf-8")

            result = self.run_script(
                VALIDATE_SCRIPT, "--target", str(target), "--format", "json"
            )
            payload = json.loads(result.stdout)

            self.assertEqual("pass", payload["status"])
            self.assertTrue(
                any(item["code"] == "capability-hash-missing" for item in payload["findings"])
            )


if __name__ == "__main__":
    unittest.main()
