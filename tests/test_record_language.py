"""Check first-use language selection through both supported setup commands."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
TITLES = {"zh": "AI 操作日志", "en": "AI operation log", "ja": "AI 操作ログ", "ru": "Журнал работы ИИ"}
DAY = "2026-01-10"


class RecordLanguageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name).resolve()
        self.root = self.cwd / "app"

    def init(self, *args, root=None, stdin="", direct=False, terminal=False, day=DAY, code=0):
        entry = [str(SCRIPTS / "init_project_os.py")] if direct else [str(SCRIPTS / "aios.py"), "init"]
        if terminal:
            # Exercise the normal terminal path even on Windows runners with redirected standard streams.
            entry = ["-c", "import runpy, sys; sys.argv.pop(0); sys.stdin.isatty = sys.stdout.isatty = lambda: True; "
                     "runpy.run_path(sys.argv[0], run_name='__main__')", *entry]
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", *entry, "--target", str(root or self.root), "--date", day, *args],
            input=stdin, capture_output=True, encoding="utf-8", cwd=self.cwd, timeout=15,
        )
        self.assertEqual(code, result.returncode, result.stderr + result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def assert_records(self, root, lang, day=DAY):
        data = json.loads((root / "docs/ai/project.json").read_bytes())
        self.assertEqual(lang, data["record_language"])
        self.assertEqual(root.name, data["project"]["name"])
        log = (root / f"docs/ai/logs/{day}.md").read_text(encoding="utf-8")
        self.assertEqual(f"# {TITLES[lang]} — {day}", log.splitlines()[0])

    def test_choices_precede_confirmation_and_accept_codes_numbers_and_native_names(self):
        for number, (lang, label) in enumerate(zip(TITLES, ("中文", "English", "日本語", "Русский")), 1):
            for index, answer in enumerate((lang, str(number), label)):
                with self.subTest(answer=answer):
                    root = self.cwd / f"app-{lang}-{index}"
                    self.init("--interactive", root=root, stdin=f"{answer}\nyes\n")
                    self.assert_records(root, lang)

    def test_default_and_invalid_answers(self):
        self.init("--interactive", stdin="\nyes\n")
        self.assert_records(self.root, "zh")
        other = self.cwd / "another"
        self.init("--interactive", root=other, stdin="unknown\nja\nyes\n", direct=True)
        self.assert_records(other, "ja")

    def test_cancellation_eof_and_preview_leave_no_files(self):
        for reply in ("", "en\n", "ru\n\n", "ja\nno\n"):
            with self.subTest(reply=reply):
                self.init("--interactive", stdin=reply)
                self.assertFalse(self.root.exists())
        self.init("--lang", "fr", code=2)
        self.assertFalse(self.root.exists())
        for flags in ((), ("--interactive",)):
            preview = self.init("--dry-run", *flags, direct=True, terminal=True)
            self.assertIn("docs/ai/project.json", preview)
            self.assertFalse(self.root.exists())

    def test_terminal_asks_automatically_but_unattended_setup_uses_chinese(self):
        self.init(direct=True, terminal=True, stdin="en\nyes\n")
        self.assert_records(self.root, "en")
        unattended = self.cwd / "pipeline"
        self.init(root=unattended, stdin="ru\nyes\n")
        self.assert_records(unattended, "zh")

    def test_explicit_and_saved_choices_skip_only_the_language_question(self):
        self.init("--interactive", "--lang", "ru", stdin="no\n")
        self.assertFalse(self.root.exists())
        self.init("--interactive", "--lang", "ru", stdin="yes\n", direct=True)
        self.assert_records(self.root, "ru")
        tomorrow = "2026-01-11"
        self.init("--interactive", day=tomorrow, stdin="yes\n")
        self.assert_records(self.root, "ru", day=tomorrow)

    def test_force_cannot_replace_preferences_commands_or_history(self):
        self.init("--lang", "ja")
        project = self.root / "docs/ai/project.json"
        log = self.root / f"docs/ai/logs/{DAY}.md"
        data = json.loads(project.read_bytes())
        data["commands"]["test"] = "python -m unittest"
        log.write_bytes(b"Local notes\r\n")
        entry = self.root / "AGENTS.md"
        entry.write_bytes(b"Project rules\n")
        project.write_bytes(json.dumps(data, ensure_ascii=False).encode("utf-8"))
        before = {path: path.read_bytes() for path in (project, log, entry)}
        self.init("--lang", "en", "--force", code=2)
        for path, raw in before.items():
            self.assertEqual(raw, path.read_bytes())
        self.init("--force")
        self.assertEqual(before[project], project.read_bytes())
        self.assertEqual(before[log], log.read_bytes())
        del data["record_language"]
        legacy = json.dumps(data).encode("utf-8")
        project.write_bytes(legacy)
        self.init("--force")
        self.assertEqual(legacy, project.read_bytes())
        self.assertEqual(before[log], log.read_bytes())

    def test_existing_project_locale_is_used_without_rewriting_the_file(self):
        project = self.root / "docs/ai/project.json"
        project.parent.mkdir(parents=True)
        raw = b'\xef\xbb\xbf{"project": {"language": "ja-JP"}}\r\n'
        project.write_bytes(raw)
        self.init("--interactive", stdin="yes\n")
        self.assertEqual(raw, project.read_bytes())
        log = self.root / f"docs/ai/logs/{DAY}.md"
        self.assertEqual(f"# {TITLES['ja']} — {DAY}", log.read_text(encoding="utf-8").splitlines()[0])

    def test_invalid_saved_language_stops_before_any_file_changes(self):
        project = self.root / "docs/ai/project.json"
        project.parent.mkdir(parents=True)
        for raw in (b'{"record_language": "xx"}', b'{"record_language": ["en"]}',
                    b'{"record_language": "ja", "record_language": "en"}'):
            with self.subTest(raw=raw):
                project.write_bytes(raw)
                self.init("--force", code=2)
                self.assertEqual(raw, project.read_bytes())
                self.assertEqual([project], [p for p in self.root.rglob("*") if p.is_file()])

    def test_preference_follows_project_reports_but_not_standalone_demos(self):
        self.init("--lang", "ja")
        project = self.root / "docs/ai/project.json"
        before = project.read_bytes()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run(["git", "-c", "core.autocrlf=false", "add", "--", "AGENTS.md", ".gitignore", "docs/ai", ".agents/skills"],
                       check=True, cwd=self.root)
        subprocess.run(["git", "-c", "user.name=Example", "-c", "user.email=ci@example.org",
                        "-c", "commit.gpgsign=false", "commit", "-qm", "fixture"], check=True, cwd=self.root)
        ledger = self.root / ".agents/local/observations.jsonl"
        ledger.parent.mkdir()
        row = dict(v=1, kind="observed", id="sample-1", task="LANG", date=DAY, evidence="a" * 64,
                   acceptance={"attempt": 1, "result": "passed"})
        ledger.write_text(json.dumps(row) + "\n", encoding="utf-8")
        for index, (language, rc, args) in enumerate((
            ("ja", 1, ("doctor", "--target", ".")),
            ("ja", 0, ("feedback", "--target", ".", "--task", "LANG", "--route", "verify")),
            ("ja", 0, ("insights", "--target", ".")),
            ("ru", 1, ("doctor", "--target", ".", "--lang", "ru")),
            ("zh", 0, ("feedback", "--demo")),
        )):
            with self.subTest(args=args):
                name = f"page{index}.html"
                result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "aios.py"), *args, "--html", name],
                                        cwd=self.root, capture_output=True, timeout=30)
                self.assertEqual(rc, result.returncode, result.stderr)
                self.assertIn(f'lang="{language}"', (self.root / name).read_text(encoding="utf-8"))
        self.assertEqual(before, project.read_bytes())

    def test_generated_instructions_and_validation_cover_record_language(self):
        self.init("--lang", "en")
        for name in ("AGENTS.md", ".agents/skills/project-memory/SKILL.md"):
            text = (self.root / name).read_text(encoding="utf-8")
            self.assertIn("record_language", text)
            self.assertIn("ask once", text)
        project = self.root / "docs/ai/project.json"
        data = json.loads(project.read_bytes())
        data["record_language"] = ["ru"]
        project.write_bytes(json.dumps(data).encode())
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "aios.py"), "validate",
                                 "--target", str(self.root), "--format", "json"], capture_output=True, timeout=15)
        self.assertEqual(1, result.returncode)
        self.assertIn(b"record-language-invalid", result.stdout)

    def test_project_validation_and_setup_agree_on_bom_and_duplicate_preference(self):
        self.init("--lang", "ru")
        project = self.root / "docs/ai/project.json"
        raw = b"\xef\xbb\xbf" + project.read_bytes()
        for contents, code in ((raw, 0), (raw.replace(b'{', b'{"record_language":"en",', 1), 1)):
            project.write_bytes(contents)
            result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "aios.py"), "validate",
                                     "--target", str(self.root), "--format", "json"], capture_output=True, timeout=15)
            self.assertEqual(code, result.returncode, result.stdout)
            self.assertEqual(bool(code), b"json-invalid" in result.stdout)
            self.assertEqual(contents, project.read_bytes())
