"""Exercise only the fixed first-handoff recipe against a fresh, isolated project."""
from html import unescape
import json
from pathlib import Path
import re
import shlex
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
        for section in ("", "first-handoff/", "read-handoff/"):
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
            with self.subTest(lang=lang), tempfile.TemporaryDirectory() as tmp:
                folder = "" if lang == "zh" else lang
                suffix = "" if lang == "zh" else "_" + lang
                readme = (ROOT / f"README{suffix}.md").read_text(encoding="utf-8")
                page = (DOCS / folder / "first-handoff/index.html").read_text(encoding="utf-8")
                commands = dict(re.findall(r'<code id="([^"]+)">([^<]+)</code>', page))
                source = json.loads((ROOT / f"site/{lang}.json").read_bytes())
                summary = source["summary"]
                target = Path(tmp) / "notes"
                self.cli(target, "init", "--lang", lang)
                common = ["--target", "../notes", "--task", "LANG-1"]
                for step, status in (("start-task", "pending"), ("report-failed", "failed"),
                                     ("report-passed", "current")):
                    reported = "passed" if status == "current" else status
                    write = unescape(commands[step])
                    self.assertEqual(shlex.split(write), ["python", "scripts/aios.py", "handoff", *common,
                                     "--summary", summary, "--file", "docs/ai/project.json",
                                     "--check", "record_language", "--result", reported])
                    if status == "pending":
                        self.assertIn(write, readme)
                    self.assertEqual(shlex.split(commands["read-task"]),
                                     ["python", "scripts/aios.py", "relay", *common, "--route", "verify"])
                    self.assertIn(commands["read-task"], readme)
                    self.cli(target, "handoff", "--task", "LANG-1", "--summary", summary,
                             "--file", "docs/ai/project.json", "--check", "record_language", "--result", reported)
                    self.assert_status(target, status)
                project = target / "docs/ai/project.json"
                project.write_bytes(project.read_bytes() + b"\n")
                self.assert_status(target, "changed")

    @staticmethod
    def cli(target, action, *args):
        return subprocess.check_output([sys.executable, "-B", "-X", "utf8", "scripts/aios.py",
                                        action, "--target", str(target), *args], cwd=ROOT, timeout=30)

    def assert_status(self, target, status):
        packet = json.loads(self.cli(target, "relay", "--task", "LANG-1", "--route", "verify"))
        self.assertEqual(status, packet["status"])
        self.assertEqual(["docs/ai/project.json"] if status == "changed" else [], packet["report"]["changed_files"])
