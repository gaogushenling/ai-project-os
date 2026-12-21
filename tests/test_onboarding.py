from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/aios.py"


class OnboardingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.project = Path(self.tmp.name) / "my project"
        self.project.mkdir()

    def cli(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-B", str(CLI), *args], cwd=self.tmp.name,
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(code, result.returncode, result.stderr + result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def command(self, name, *args, **kwargs):
        return self.cli(name, "--target", str(self.project), *args, **kwargs)

    def install_in_project(self):
        kit = self.project / ".agents/skills/ai-project-os"
        shutil.copytree(ROOT / "scripts", kit / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "assets/project-os", kit / "assets/project-os")
        return kit

    def snapshot(self):
        return {p.relative_to(self.project): p.read_bytes() if p.is_file() else None
                for p in self.project.rglob("*")}

    def test_project_skill_preview_leaves_no_cache(self):
        kit = self.install_in_project()
        before = self.snapshot()
        for args in (["detect"], ["init", "--dry-run", "--lang", "zh"]):
            with self.subTest(args=args):
                # Match a first run without -B, even in CI with PYTHONDONTWRITEBYTECODE.
                result = subprocess.run(
                    [sys.executable, "-E", str(kit / "scripts/aios.py"), *args, "--target", "."],
                    cwd=self.project, capture_output=True,
                )
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertEqual(before, self.snapshot())

    def test_incomplete_skill_fails_before_writing_any_project_files(self):
        kit = self.install_in_project()
        missing = ".agents/skills/project-memory/SKILL.md"
        (kit / "assets/project-os" / missing).unlink()
        (self.project / "AGENTS.md").write_bytes(b"Keep these rules.\n")
        before = self.snapshot()
        for flags in (["--dry-run"], []):
            with self.subTest(flags=flags):
                result = subprocess.run(
                    [sys.executable, "-B", str(kit / "scripts/aios.py"), "init", "--target", ".",
                     "--lang", "en", *flags], cwd=self.project, capture_output=True,
                )
                self.assertEqual(2, result.returncode, result.stdout)
                self.assertIn(missing.encode(), result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)
                self.assertEqual(before, self.snapshot())

    def test_shared_entry_and_guidance(self):
        self.assertIn("doctor", self.cli("--help").stdout)
        self.command("init", "--dry-run")
        self.assertEqual([], list(self.project.iterdir()))
        self.command("init")
        text = (self.project / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("independent review", text)
        self.assertIn("acceptance check", text)
        self.assertIn("recheck", text)
        self.assertIn("AI Project OS 3.2.0", text)
        self.assertNotIn("bridge", self.command("init").stdout.lower())
        self.command("validate")
        self.cli("../init_project_os", code=2)

    def test_existing_project_receives_explicit_merge_guidance(self):
        entry = self.project / "AGENTS.md"
        old = b"# Project rules\r\nUse type hints.\r\n"
        entry.write_bytes(old)
        self.assertIn("bridge", self.command("init").stdout.lower())
        self.assertEqual(old, entry.read_bytes())
        self.command("bridge", "--tool", "codex")
        self.assertEqual(old, entry.read_bytes())
        self.command("bridge", "--tool", "codex", "--apply")
        after = entry.read_bytes()
        self.assertTrue(after.startswith(old))
        self.assertIn(b".agents/skills/project-memory/SKILL.md", after)
        self.command("bridge", "--tool", "codex", "--apply")
        self.assertEqual(after, entry.read_bytes())
        self.assertNotIn("bridge", self.command("init").stdout.lower())

    def test_adapter_pointers_are_opt_in_and_idempotent(self):
        self.command("init")
        paths = {"claude": "CLAUDE.md", "copilot": ".github/copilot-instructions.md",
                 "cursor": ".cursor/rules/ai-project-os.mdc"}
        for tool, relative in paths.items():
            path = self.project / relative
            self.command("bridge", "--tool", tool, "--dry-run")
            self.assertFalse(path.exists())
            self.command("bridge", "--tool", tool, "--apply")
            data = path.read_bytes()
            self.assertIn(b"AGENTS.md", data)
            self.assertLess(len(data), 550)
            self.command("bridge", "--tool", tool, "--apply")
            self.assertEqual(data, path.read_bytes())
        cursor = self.project / paths["cursor"]
        cursor.write_bytes(b"# Custom")
        self.command("bridge", "--tool", "cursor", "--apply", code=2)
        self.assertEqual(b"# Custom", cursor.read_bytes())

    def test_bridge_requires_layer_and_rejects_unmanaged_paths(self):
        self.command("bridge", "--tool", "claude", "--apply", code=2)
        self.assertFalse((self.project / "CLAUDE.md").exists())
        self.command("init")
        p = self.project / "CLAUDE.md"
        p.write_bytes(b"<!-- ai-project-os:begin -->\ncustom\n")
        self.command("bridge", "--tool", "claude", "--apply", code=2)
        self.assertIn(b"custom", p.read_bytes())

    def test_preflight_refuses_hardlinked_project_instructions(self):
        external = self.project.parent / "shared.md"
        external.write_bytes(b"team guidelines")
        try:
            (self.project / "AGENTS.md").hardlink_to(external)
        except PermissionError:
            self.skipTest("No hard link support")
        self.command("init", "--force", code=2)
        self.assertFalse((self.project / "docs").exists())
        self.assertEqual(b"team guidelines", external.read_bytes())
        (self.project / "AGENTS.md").unlink()
        self.command("init")
        (self.project / "CLAUDE.md").hardlink_to(external)
        self.command("bridge", "--tool", "claude", "--apply", code=2)
        self.assertEqual(b"team guidelines", external.read_bytes())

    def test_linked_adapter_directory_cannot_escape(self):
        self.command("init")
        try:
            (self.project / ".github").symlink_to(self.tmp.name, target_is_directory=True)
        except OSError:
            self.skipTest("No directory symlink support")
        self.command("bridge", "--tool", "copilot", "--apply", code=2)
        self.assertFalse((Path(self.tmp.name) / "copilot-instructions.md").exists())

    def test_quickstart_documents_real_commands_and_all_language_pairs(self):
        for name in ("README.md", "README_en.md", "README_ja.md", "README_ru.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("python scripts/aios.py demo", text[:1400])
            self.assertIn("python scripts/aios.py doctor", text)
            self.assertIn("examples/", text)
        for name in ("adoption", "maintenance", "upgrade", "tools", "examples"):
            directory = ROOT / ("examples" if name == "examples" else "docs")
            base = "README" if name == "examples" else name
            en, zh = directory / f"{base}_en.md", directory / f"{base}.md"
            self.assertIn(zh.name, en.read_text(encoding="utf-8"))
            self.assertIn(en.name, zh.read_text(encoding="utf-8"))
        self.assertEqual("AI Project OS 4.0.0", self.cli("--version").stdout.strip())
        self.assertIn("demo", self.cli("check", "--help").stdout)

    def test_examples_show_outcomes_without_touching_the_checkout(self):
        examples = ROOT / "examples"
        before = {p: p.read_bytes() for p in examples.rglob("*") if p.is_file()}
        records = json.loads(self.cli("demo", "--format", "json").stdout)
        self.assertEqual({"single-repository", "multi-repository", "existing-project"},
                         {r["scenario"] for r in records})
        for record in records:
            self.assertEqual("ready", record["after"])
            self.assertEqual("partial", record["before"])
            self.assertEqual("DEMO-7", record["handoff"])
            self.assertGreater(record["context_bytes"], 0)
            self.assertIn("verify", record["routes"])
            self.assertEqual("current", record["relay"])
        packet = json.loads(self.cli("demo", "--packet").stdout)
        self.assertEqual("ai-project-os/relay/v1", packet["protocol"])
        self.assertEqual("current", packet["status"])
        self.assertTrue(before)
        self.assertEqual(before, {p: p.read_bytes() for p in examples.rglob("*") if p.is_file()})
        self.assertEqual([], list(self.project.iterdir()))


if __name__ == "__main__":
    unittest.main()
