"""Exercise only the fixed first-handoff recipe against a fresh, isolated project."""
from html import unescape
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ORIGIN = "https://gaogushenling.github.io/ai-project-os/"


class FirstHandoffTests(unittest.TestCase):
    def test_canonical_pages_and_translations(self):
        sitemap = ElementTree.parse(DOCS / "sitemap.xml")
        urls = [entry.text for entry in sitemap.findall(".//{*}loc")]
        prefixes = ["", "en/", "ja/", "ru/"]
        expected = []
        for section in ("", "first-handoff/", "first-handoff/skill/", "read-handoff/", "workbench/"):
            variants = [ORIGIN + prefix + section for prefix in prefixes]
            for prefix, url in zip(prefixes, variants):
                page = (DOCS / prefix / section / "index.html").read_text(encoding="utf-8")
                expected.append(url)
                self.assertIn(f'rel="canonical" href="{url}"', page)
                self.assertIn(f'hreflang="x-default" href="{variants[0]}"', page)
                for lang, other in zip(("zh", "en", "ja", "ru"), variants):
                    self.assertIn(f'hreflang="{lang}" href="{other}"', page)
                self.assertIn(f'href="{ORIGIN}sitemap.xml"', page)
                self.assertEqual(len(re.findall(' id="([^"]+)"', page)), len(set(re.findall(' id="([^"]+)"', page))))
        self.assertCountEqual(expected, urls)

    def test_single_file_skill_has_an_exit_before_any_command(self):
        repo = "https://github.com/gaogushenling/ai-project-os"
        for lang in ("zh", "en", "ja", "ru"):
            with self.subTest(lang=lang):
                suffix = "" if lang == "zh" else "_" + lang
                base = DOCS if lang == "zh" else DOCS / lang
                installed = (base / "first-handoff/skill/index.html").read_text(encoding="utf-8")
                before = installed.split('<section id="preflight">', 1)[0]
                self.assertEqual(1, before.count(f'href="{repo}/releases/latest"'))
                self.assertIn('href="../index.html"', before.split("assets/project-os/.agents/skills/project-memory/SKILL.md", 1)[-1])
                guide = (DOCS / f"getting-started{suffix}.md").read_text(encoding="utf-8")
                setup = guide.split('<a name="project-skill"></a>', 1)[1].split("```sh", 1)[0]
                for text in (before, setup):
                    self.assertIn("scripts/aios.py", text)
                    self.assertIn("assets/project-os/.agents/skills/project-memory/SKILL.md", text)
                    self.assertIn(repo + "/releases/latest", text)
                intro = (ROOT / f"SKILL{suffix}.md").read_text(encoding="utf-8").split("\n## ", 1)[0]
                self.assertIn(f"]({repo}/blob/main/SKILL{suffix}.md)", intro)
                separate = (base / "first-handoff/index.html").read_text(encoding="utf-8")
                self.assertNotIn(".agents/skills/ai-project-os/", separate)

    def test_reading_feedback_is_separate_from_project_adoption(self):
        issue = "https://github.com/gaogushenling/ai-project-os/issues/1"
        for lang in ("zh", "en", "ja", "ru"):
            with self.subTest(lang=lang):
                base = DOCS if lang == "zh" else DOCS / lang
                suffix = "" if lang == "zh" else "_" + lang
                page = (base / "read-handoff/index.html").read_text(encoding="utf-8")
                sample, answer = page.split('<details class="answer">', 1)
                result = answer.split("</details>", 1)[1]
                self.assertNotIn(issue, sample)
                self.assertEqual(result.count(f'href="{issue}"'), 1)
                self.assertIn("Claude Code", result)
                self.assertIn("Cursor", result)
                self.assertEqual(1, result.count('data-clip="outline"'))
                outline = unescape(re.search(r'<code id="outline">([^<]+)</code>', result).group(1))
                self.assertEqual(outline, json.loads((ROOT / f"site/{lang}.json").read_bytes())["trialOutline"])
                self.assertRegex(outline, r"(?m)^- A .+…$")
                self.assertRegex(outline, r"(?m)^- B .+…$")
                self.assertEqual(4, outline.count("…"))
                self.assertNotRegex(outline, r"changed|current|passed|failed|cart\.py|\[x\]")
                self.assertIn(f"issues/new?template=field-report{suffix}.md", result)
                for stem in ("README", "CONTRIBUTING"):
                    text = (ROOT / f"{stem}{suffix}.md").read_text(encoding="utf-8")
                    self.assertIn(f"]({issue})", text)

    def test_no_install_trial_shares_only_public_excerpts(self):
        trace = json.loads((ROOT / "examples/relay-roundtrip.json").read_bytes())
        steps = {row["step"]: row for row in trace["steps"]}
        for lang in ("zh", "en", "ja", "ru"):
            prefix = "" if lang == "zh" else lang + "/"
            suffix = "" if lang == "zh" else "_" + lang
            with self.subTest(lang=lang):
                base = DOCS / prefix
                page = (base / "read-handoff/index.html").read_text(encoding="utf-8")
                home = (base / "index.html").read_text(encoding="utf-8")
                self.assertIn('href="./read-handoff/index.html"', home)
                for stem in ("README", "CONTRIBUTING"):
                    text = (ROOT / f"{stem}{suffix}.md").read_text(encoding="utf-8")
                    self.assertIn(ORIGIN + prefix + "read-handoff/", text)
                self.assertEqual(1, page.count('data-clip="sample"'))
                self.assertIn("template=field-report" + suffix + ".md", page)
                self.assertNotIn("<form", page)
                self.assertNotIn("<input", page)
                source = json.loads((ROOT / f"site/{lang}.json").read_bytes())
                sample = unescape(re.search(r'<code id="sample">([^<]+)</code>', page).group(1))
                prompt, data = sample.split("\n\n", 1)
                self.assertEqual(prompt, source["trialQuestion"])
                self.assertIn("report.status", prompt)
                self.assertNotIn("cart.py", prompt)
                self.assertNotIn(source["answerA"], sample)
                self.assertNotIn(source["answerB"], sample)
                self.assertIn('<details class="answer">', page)
                entries = json.loads(data)
                self.assertEqual(list(entries), ["A", "B"])
                for key, step, state, proof in (("A", "local-edit", "changed", "changed"),
                                                ("B", "retested", "current", "unchanged")):
                    entry = entries[key]
                    self.assertEqual(entry, steps[step]["excerpt"])
                    self.assertEqual(set(entry), {"task", "status", "report"})
                    self.assertEqual((entry["task"], entry["status"]), ("CART-7", state))
                    self.assertEqual(entry["report"], {"result": "passed", "status": proof,
                                     "changed_files": steps[step]["changed_files"], "source": "reported"})
                self.assertEqual(entries["A"]["report"]["changed_files"], ["cart.py"])
                self.assertEqual(entries["B"]["report"]["changed_files"], [])

    def test_examples_go_from_pending_to_checked_and_detect_changes(self):
        for lang in ("zh", "en", "ja", "ru"):
            for installed in (False, True):
                with self.subTest(lang=lang, installed=installed), tempfile.TemporaryDirectory() as tmp:
                    self.exercise_recipe(Path(tmp) / "project space", lang, installed)

    def exercise_recipe(self, base, lang, installed):
        prefix = "" if lang == "zh" else lang + "/"
        suffix = "" if lang == "zh" else "_" + lang
        section = "first-handoff/" + ("skill/" if installed else "")
        page = (DOCS / prefix / section / "index.html").read_text(encoding="utf-8")
        commands = {key: unescape(value) for key, value in re.findall(r'<code id="([^"]+)">([^<]+)</code>', page)}
        source = json.loads((ROOT / f"site/{lang}.json").read_bytes())
        readme = (ROOT / f"README{suffix}.md").read_text(encoding="utf-8")
        other = "../index.html" if installed else "skill/index.html"
        self.assertIn(f'href="{other}"', page)
        self.assertEqual(page.count('class="location" aria-current="page"'), 1)
        target = base / "notes"
        target.mkdir(parents=True)
        if installed:
            cwd, dest = target, "."
            python = ["python", "-B", ".agents/skills/ai-project-os/scripts/aios.py"]
            kit = target / ".agents/skills/ai-project-os"
            # A project may already have an unrelated script with the same name.
            (target / "scripts").mkdir()
            (target / "scripts/aios.py").write_text("raise SystemExit(1)", encoding="utf-8")
            getting_started = (DOCS / f"getting-started{suffix}.md").read_text(encoding="utf-8")
            for entry in (readme, getting_started):
                self.assertIn(ORIGIN + prefix + section, entry)
            self.assertNotIn("../notes", page)
            self.assertIn("#project-skill", page)
        else:
            cwd, dest = base / "kit", "../notes"
            python = ["python", "scripts/aios.py"]
            kit = cwd
        shutil.copytree(ROOT / "scripts", kit / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "assets/project-os", kit / "assets/project-os")

        def snapshot(folder):
            return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

        def execute(argv):
            return subprocess.check_output([sys.executable, "-X", "utf8", *argv[1:]], cwd=cwd, timeout=30)

        # Follow the feedback link from the same directory as the handoff.
        template = f"field-report{suffix}.md"
        self.assertIn(f"issues/new?template={template}", page)
        report = (ROOT / ".github/ISSUE_TEMPLATE" / template).read_text(encoding="utf-8")
        version = [*python, "--version"]
        self.assertIn(" ".join(version), report.splitlines())
        before = snapshot(target)
        self.assertRegex(execute(version).decode().strip(), r"^AI Project OS \d+\.\d+\.\d+$")
        self.assertEqual(before, snapshot(target))

        common = ["--target", dest, "--task", "LANG-1"]
        relay = [*python, "relay", *common, "--route", "verify"]
        self.assertEqual(shlex.split(commands["read-task"]), relay)
        self.assertEqual(commands["check-id"], commands["read-task"])
        if not installed:
            self.assertIn(commands["read-task"], readme)
            self.assertIn(commands["start-task"], readme)

        def check_status(status):
            before = snapshot(target)
            packet = json.loads(execute(relay))
            self.assertEqual(before, snapshot(target))
            self.assertEqual(status, packet["status"])
            if status == "missing":
                self.assertIsNone(packet["report"])
            else:
                changed = ["docs/ai/project.json"] if status == "changed" else []
                self.assertEqual(changed, packet["report"]["changed_files"])

        initial = snapshot(kit)
        execute([*python, "init", "--target", dest, "--lang", lang])
        project = target / "docs/ai/project.json"
        self.assertEqual(json.loads(project.read_bytes())["record_language"], lang)
        check_status("missing")
        for step, status in (("start-task", "pending"), ("report-failed", "failed"), ("report-passed", "current")):
            reported = "passed" if status == "current" else status
            write = shlex.split(commands[step])
            self.assertEqual(write, [*python, "handoff", *common, "--summary", source["summary"],
                                     "--file", "docs/ai/project.json", "--check", "record_language",
                                     "--result", reported])
            execute(write)
            check_status(status)
        project.write_bytes(project.read_bytes() + b"\n")
        check_status("changed")
        if installed:
            self.assertEqual(initial, snapshot(kit))
