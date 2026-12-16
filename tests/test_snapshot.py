"""Exercises the public read-only path before a project has any AI configuration."""
import hashlib
import io
from html import unescape
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import snapshot

ROOT = Path(__file__).resolve().parents[1]


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "my project"
        self.root.mkdir()
        self.file = self.root / "price.py"
        self.file.write_bytes(b"total = 6 * 3\n")
        self.note = self.root / "my notes.md"
        self.note.write_bytes(b"local context")
        self.script = ROOT / "scripts/aios.py"

    def cli(self, *args, code=0, stdin=b""):
        result = subprocess.run([sys.executable, "-E", str(self.script), "snapshot",
                                 "--target", str(self.root), *args],
                                input=stdin, capture_output=True, cwd=self.base, timeout=30)
        self.assertEqual(result.returncode, code, (result.stdout, result.stderr))
        self.assertNotIn(b"Traceback", result.stderr)
        self.assertNotIn(b"local context", result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertIs(report["checks_run"], False)
        self.assertNotIn("result", report)
        self.assertNotIn("source", report)
        self.assertNotIn(str(self.root), json.dumps(report, ensure_ascii=False))
        return report

    def test_snapshot_before_init_is_read_only_even_inside_project(self):
        kit = self.root / ".agents/skills/ai-project-os/scripts"
        shutil.copytree(ROOT / "scripts", kit, ignore=shutil.ignore_patterns("__pycache__"))
        self.script = kit / "aios.py"

        def state():
            return {p.relative_to(self.root): p.read_bytes() if p.is_file() else None
                    for p in self.root.rglob("*")}
        before = state()
        report = self.cli("--file", "price.py", "--file", self.note.name)
        self.assertEqual(report["status"], "snapshot")
        files = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in (self.file, self.note)}
        self.assertEqual(report["files"], files)
        raw = json.dumps(files, sort_keys=True, separators=(",", ":")).encode("ascii")
        self.assertEqual(report["input_sha256"], hashlib.sha256(raw).hexdigest())
        check = self.cli("--file", self.note.name, "--file", "./price.py", "--compare", report["input_sha256"])
        self.assertEqual(check["status"], "unchanged")
        self.assertEqual(state(), before)

    def test_fresh_process_observes_raw_bytes_and_selection(self):
        args = ("--file", "price.py")
        baseline = self.cli(*args)["input_sha256"]
        original = self.file.read_bytes()
        self.note.write_bytes(original)
        for name, content, status in (("price.py", original, "unchanged"),
                                      ("price.py", b"total = 6 + 3\n", "changed"),
                                      ("price.py", original.replace(b"\n", b"\r\n"), "changed"),
                                      ("price.py", original, "unchanged"),
                                      (self.note.name, original, "changed")):
            with self.subTest(name=name, content=content):
                self.file.write_bytes(content)
                row = self.cli("--file", name, "--compare", baseline, code=int(status == "changed"))
                self.assertEqual(row["status"], status)

    def test_interactive_reports_only_the_files_that_changed(self):
        def edit():
            self.file.write_bytes(b"total = 6 + 3\n")
            return ""
        with patch("builtins.input", side_effect=edit), patch("sys.stderr", io.StringIO()):
            result = snapshot.inspect_files(self.root, ["price.py", self.note.name], interactive=True)
        self.assertEqual(result["status"], "changed")
        self.assertEqual(result["changed_files"], ["price.py"])
        self.assertIs(result["checks_run"], False)
        self.assertNotEqual(result["input_sha256"], result["baseline_sha256"])

    def test_invalid_or_missing_inputs_cannot_look_unchanged(self):
        self.assertEqual(self.cli("--file", self.note.name, "--interactive", code=2)["status"], "cancelled")
        for args in (("--file", "../price.py"), ("--file", ".env"), ("--file", ".git/config"),
                     ("--file", "price.py", "--file", "PRICE.py"), ("--file", "subdir"),
                     ("--file", "price.py", "--compare", "bad-value"),
                     ("--file", "price.py", "--compare", "0" * 64, "--interactive"),
                     ("--file", "missing.py", "--compare", "0" * 64),
                     tuple(x for i in range(33) for x in ("--file", f"f{i}"))):
            with self.subTest(args=args):
                self.assertEqual(self.cli(*args, code=2)["status"], "unavailable")

    def test_unreadable_after_prompt_does_not_return_the_old_snapshot(self):
        argv = ["snapshot", "--target", str(self.root), "--file", "price.py", "--interactive"]
        for error in (FileNotFoundError, PermissionError, ValueError):
            with (self.subTest(error=error), patch.object(sys, "argv", argv),
                  patch("builtins.input", return_value=""), patch("sys.stderr", io.StringIO()),
                  patch("sys.stdout", new_callable=io.StringIO) as result,
                  patch.object(snapshot, "file_digest", side_effect=["0" * 64, error()])):
                self.assertEqual(2, snapshot.main())
                self.assertEqual(json.loads(result.getvalue()), {"status": "unavailable", "checks_run": False})

    def test_linked_file_cannot_be_compared(self):
        link = self.root / "linked.py"
        try:
            os.link(self.file, link)
        except OSError:
            self.skipTest("Hard links unavailable")
        self.assertEqual(self.cli("--file", link.name, code=2)["status"], "unavailable")

    def test_published_examples_are_runnable_in_all_languages(self):
        for lang in ("zh", "en", "ja", "ru"):
            suffix = "" if lang == "zh" else "_" + lang
            prefix = "" if lang == "zh" else lang
            page = (ROOT / "docs" / prefix / "index.html").read_text(encoding="utf-8")
            readme = (ROOT / f"README{suffix}.md").read_text(encoding="utf-8")
            command = unescape(re.search(r'<code id="snapshot-command">([^<]+)</code>', page).group(1))
            self.assertIn(command, readme)
            self.assertIn('data-clip="snapshot-command"', page)
            self.assertEqual(shlex.split(command), ["python", "scripts/aios.py", "snapshot", "--target", ".",
                                                     "--file", "README.md", "--interactive", "--lang", lang])
            out = subprocess.run([sys.executable, *shlex.split(command)[1:]], cwd=ROOT, timeout=30,
                                 input=b"\n", capture_output=True)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(json.loads(out.stdout)["status"], "unchanged")
            self.assertIn(snapshot.PROMPT[lang], out.stderr.decode("utf-8"))
