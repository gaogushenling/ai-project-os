from pathlib import Path
import re
import runpy
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
FAMILIES = (
    "README", "SKILL", "CONTRIBUTING", "CHANGELOG", "examples/README",
    "docs/getting-started", "docs/adoption", "docs/tools", "docs/maintenance",
    "docs/upgrade", "docs/workspace", "docs/outcomes", "docs/checks", "docs/feedback", "docs/practice", "docs/review", "references/recommended-integrations", "docs/protocol", "docs/team", "examples/history/README", "examples/cases/README",
)
LANGUAGES = {"": "中文", "_en": "English", "_ja": "日本語", "_ru": "Русский"}


class DocumentationTests(unittest.TestCase):
    def test_languages_link_the_same_document(self):
        for family in FAMILIES:
            for suffix, label in LANGUAGES.items():
                with self.subTest(document=family, language=label):
                    path = ROOT / f"{family}{suffix}.md"
                    self.assertTrue(path.is_file(), path.name)
                    body = path.read_text(encoding="utf-8")
                    nav = next(line for line in body.splitlines() if "**" + label + "**" in line)
                    self.assertIn(nav, body[:900])
                    for other, name in LANGUAGES.items():
                        if suffix != other:
                            self.assertIn(f"[{name}](./{Path(family).name}{other}.md)", nav)
                    self.assertGreater(len(body.splitlines()), 10)

    def test_previous_chinese_urls_still_reach_the_same_guide(self):
        for family in FAMILIES:
            with self.subTest(document=family):
                alias = (ROOT / f"{family}_zh.md").read_text(encoding="utf-8")
                self.assertIn(f"](./{Path(family).name}.md)", alias)

    def test_homepage_examples_and_navigation_stay_localized(self):
        for suffix in LANGUAGES:
            with self.subTest(suffix=suffix):
                home = (ROOT / f"README{suffix}.md").read_text(encoding="utf-8")
                self.assertIn("python scripts/aios.py demo", home[:1400])
                self.assertIn("python scripts/aios.py doctor", home)
                self.assertIn(f"](./examples/README{suffix}.md)", home)
                self.assertIn(f"](./docs/getting-started{suffix}.md)", home)
                self.assertIn(f"](./CONTRIBUTING{suffix}.md)", home)
                self.assertIn(f"](./CHANGELOG{suffix}.md)", home)
                self.assertIn("DEMO-7", home)
                self.assertIn("git clone https://github.com/gaogushenling/ai-project-os.git", home)
                self.assertIn("cd ai-project-os\npython scripts/aios.py demo\n", home)

    def test_command_reference_matches_the_cli_in_every_language(self):
        # Compare subcommands, not translated headings or descriptions.
        commands = runpy.run_path(str(ROOT / "scripts/aios.py"))["COMMANDS"]
        for suffix in LANGUAGES:
            with self.subTest(language=LANGUAGES[suffix]):
                text = (ROOT / f"README{suffix}.md").read_text(encoding="utf-8")
                start = text.index('id="cli-reference"')
                table = text[start:].split("</details>", 1)[0]
                entries = [
                    name
                    for row in table.splitlines() if row.startswith("|")
                    for name in re.findall(r"`([a-z][a-z-]*)`", row)
                ]
                self.assertCountEqual(entries, commands.keys())

    def test_translations_retain_executable_examples(self):
        def commands(path):
            lang = path.stem.rsplit("_", 1)[-1] if "_" in path.stem else "zh"
            text = path.read_text(encoding="utf-8")
            for line in text.splitlines():
                if line.startswith("python scripts/aios.py feedback --demo") and "--html" in line:
                    self.assertTrue(line.endswith("--lang " + lang), path)
            # The report command must select the edition's own language.
            for line in text.splitlines():
                if line.startswith("python scripts/aios.py insights --demo") and "--html" in line:
                    self.assertTrue(line.endswith("--lang " + lang), path)
            selected = "snapshot --target . --file README.md --interactive --lang "
            if path.stem.startswith(("README", "getting-started")) and selected in text:
                self.assertIn(selected + lang + "\n", text)
                text = text.replace(selected + lang, selected + "LANG")
            if path.stem.startswith("getting-started"):
                setup = "python scripts/init_project_os.py --target <project-root> --lang "
                self.assertEqual([line for line in text.splitlines() if line.startswith(setup.split(" --lang")[0])],
                                 [setup + lang + " --dry-run", setup + lang])
                text = text.replace(setup + lang, setup + "LANG")
            text = text.replace("--html feedback.html --lang " + lang, "--html feedback.html --lang LANG")
            return [re.split(r"\s+--task\s+", line.strip().replace("--html outcomes.html --lang " + lang,
                                                                     "--html outcomes.html --lang LANG"))[0]
                    for line in text.splitlines()
                    if re.match(r"^\s*(python (?:-B )?scripts/|git clone )", line)]

        for family in FAMILIES:
            reference = commands(ROOT / f"{family}.md")
            for suffix in ("_en", "_ja", "_ru"):
                with self.subTest(document=family, suffix=suffix):
                    self.assertCountEqual(reference, commands(ROOT / f"{family}{suffix}.md"))

    def test_release_workflow_is_discoverable_in_each_language(self):
        for suffix, lang in zip(LANGUAGES, ("zh", "en", "ja", "ru")):
            with self.subTest(language=lang):
                def read(family):
                    return (ROOT / f"{family}{suffix}.md").read_text(encoding="utf-8")
                for text in ("aios.py benchmark --html", "--interactive", "aios.py recommend",
                             f"examples/reports/cart-{lang}.png"):
                    self.assertIn(text, read("README"))
                for text in ("--require-current", "--budget", "file_sha256", "aios.py handoff"):
                    self.assertIn(text, read("docs/maintenance"))
                self.assertIn("--include-production-risk", read("references/recommended-integrations"))
                self.assertIn("benchmark --pairs", read("examples/README"))

    def test_start_and_feedback_work_in_the_selected_language(self):
        for suffix, lang in zip(LANGUAGES, ("zh", "en", "ja", "ru")):
            with self.subTest(language=lang):
                name = f"field-report{suffix}.md"
                template = (ROOT / ".github/ISSUE_TEMPLATE" / name).read_text(encoding="utf-8")
                self.assertIn("ZIP", template)
                self.assertEqual(template.count("- [ ]"), 5)
                self.assertNotIn("- [x]", template.lower())
                link = "https://github.com/gaogushenling/ai-project-os/issues/new?template=" + name
                for family in ("README", "CONTRIBUTING", "examples/cases/README"):
                    self.assertIn(link, (ROOT / f"{family}{suffix}.md").read_text(encoding="utf-8"))
                start = (ROOT / f"README{suffix}.md").read_text(encoding="utf-8").split("## ")[1]
                self.assertIn("ai-project-os-3.8.0.zip", start)
                self.assertIn("`python scripts/aios.py benchmark`", start)
                self.assertIn(link, start)
                base = ROOT / "docs" / (lang if suffix else "")
                home = (base / "index.html").read_text(encoding="utf-8")
                self.assertIn('data-clip="zip-command"', home)
                self.assertIn('data-clip="commands"', home)
                self.assertIn('<span id="zip-command">python scripts/aios.py benchmark</span>', home)
                self.assertIn("ai-project-os-3.8.0.zip", home)
                for page in (base / "index.html", base / "first-handoff/index.html",
                             base / "first-handoff/skill/index.html"):
                    self.assertIn(link, page.read_text(encoding="utf-8"))

    def test_standalone_skill_links_to_a_localized_exercise_and_the_full_kit(self):
        for suffix, lang in zip(LANGUAGES, ("zh", "en", "ja", "ru")):
            with self.subTest(language=lang):
                page = (ROOT / f"SKILL{suffix}.md").read_text(encoding="utf-8")
                self.assertLessEqual(len(page.splitlines()), 140)
                intro = page.split("\n## ", 1)[0]
                targets = re.findall(r"\]\((https://[^)]+)\)", intro)
                section = ("" if lang == "zh" else lang + "/") + "read-handoff/"
                self.assertIn("https://gaogushenling.github.io/ai-project-os/" + section, targets)
                self.assertTrue((ROOT / "docs" / section / "index.html").is_file())
                self.assertIn("https://github.com/gaogushenling/ai-project-os/releases/latest", targets)
                for path in ("scripts/aios.py", "assets/project-os/.agents/skills/project-memory/SKILL.md"):
                    self.assertIn(f"`{path}`", intro)
                    self.assertTrue((ROOT / path).is_file())

    def test_self_check_includes_four_languages(self):
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/self_check.py")],
                                capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn(f"{len(FAMILIES) * len(LANGUAGES)} DOCUMENTS CHECKED", result.stdout)


if __name__ == "__main__":
    unittest.main()
