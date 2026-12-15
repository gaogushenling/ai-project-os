from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class EntryEdgeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "project"
        self.root.mkdir()

    def cli(self, *args, code=0, encoding="utf-8", direct=False):
        script = SCRIPTS / ("init_project_os.py" if direct else "aios.py")
        result = subprocess.run(
            [sys.executable, "-B", str(script), *args, "--target", str(self.root)],
            env={**os.environ, "PYTHONIOENCODING": encoding},
            cwd=self.root.parent, capture_output=True,
        )
        self.assertEqual(code, result.returncode, result.stderr + result.stdout)
        self.assertNotIn(b"Traceback", result.stderr)
        return result

    def test_invalid_ignore_file_blocks_preview_and_writes(self):
        ignore = self.root / ".gitignore"
        original = b"# Windows \x96 rules\r\n*.log\r\n"
        ignore.write_bytes(original)
        for args in (("--dry-run",), (), ("--force",)):
            with self.subTest(flags=args):
                result = self.cli("init", *args, code=2)
                self.assertEqual([ignore], list(self.root.iterdir()))
                self.assertEqual(original, ignore.read_bytes())
                self.assertIn(b".gitignore", result.stderr)
                self.assertIn(b"UTF-8", result.stderr)

    def test_ignore_rules_preserve_original_bytes_and_line_endings(self):
        ignore = self.root / ".gitignore"
        for old in (b"# local\r\n*.log\r\n", b"\xef\xbb\xbf# local\r\n*.log", b"# local\n*.log"):
            with self.subTest(original=old):
                ignore.write_bytes(old)
                self.cli("init", "--dry-run")
                self.assertEqual(old, ignore.read_bytes())
                self.cli("init")
                data = ignore.read_bytes()
                self.assertTrue(data.startswith(old))
                nl = b"\r\n" if b"\r\n" in old else b"\n"
                self.assertIn(b"*.log" + nl + b"# AI Project OS", data)
                self.assertIn(b".agents/local/" + nl, data)
                self.cli("init")
                self.assertEqual(data, ignore.read_bytes())
                self.cli("validate")

    def test_non_ascii_target_with_windows_pipe_encoding(self):
        for direct in (False, True):
            with self.subTest(direct=direct):
                self.root = self.root.parent / f"project-\u77e5\u8bc6-\U0001f4c1-{direct}"
                args = () if direct else ("init",)
                output = self.cli(*args, direct=direct, encoding="cp1252")
                self.assertIn(b"INITIALIZED", output.stdout)
                project = json.loads((self.root / "docs/ai/project.json").read_bytes())
                self.assertEqual(self.root.name, project["project"]["name"])
                report = self.cli("validate", "--format", "json", encoding="cp1252")
                self.assertEqual(str(self.root), json.loads(report.stdout)["target"])

    def test_secondary_bridges_require_an_intact_main_pointer(self):
        entry = self.root / "AGENTS.md"
        entry.write_bytes(b"# Local instructions\r\n")
        self.cli("init")
        self.cli("bridge", "--tool", "codex", "--apply")
        valid = entry.read_bytes()
        for tool, edit, relative in (
            ("claude", valid.split(b"<!-- ai-project-os:end")[0], "CLAUDE.md"),
            ("copilot", valid.replace(b"Before project", b"Changed"), ".github/copilot-instructions.md"),
            ("cursor", valid + valid, ".cursor/rules/ai-project-os.mdc"),
        ):
            with self.subTest(tool=tool):
                entry.write_bytes(edit)
                result = self.cli("bridge", "--tool", tool, "--apply", code=2)
                self.assertIn(b"AGENTS.md", result.stderr)
                self.assertEqual(edit, entry.read_bytes())
                self.assertFalse((self.root / relative).exists())
                entry.write_bytes(valid)
                self.cli("bridge", "--tool", tool, "--apply")
                self.assertTrue((self.root / relative).is_file())
