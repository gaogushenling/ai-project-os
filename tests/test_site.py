"""Check that the public replay and the four static entry points match the CLI."""
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scenes, self.links, self.ids = [], [], []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "data-scene" in attrs:
            self.scenes.append(json.loads(attrs["data-scene"]))
        if "id" in attrs:
            self.ids.append(attrs["id"])
        for key in ("href", "src"):
            if key in attrs:
                self.links.append(attrs[key])


class SiteTests(unittest.TestCase):
    def test_homepage_leads_to_the_project_setup_request(self):
        for lang in ("zh", "en", "ja", "ru"):
            with self.subTest(lang=lang):
                base = DOCS if lang == "zh" else DOCS / lang
                home = (base / "index.html").read_text(encoding="utf-8")
                self.assertIn('<a class="solid" href="#adopt">', home)
                section = home.split('id="adopt"', 1)[1].split("</section>", 1)[0]
                self.assertIn('data-clip="request"', section)
                prompt = section.split('id="request">', 1)[1].split("</p>", 1)[0]
                self.assertIn("https://github.com/gaogushenling/ai-project-os", prompt)
                self.assertIn("AI Project OS", prompt)
                self.assertNotIn("aios.py benchmark", prompt)
                self.assertLess(home.index('id="request"'), home.index('id="commands"'))

    def test_public_workbench_connects_to_setup_and_local_instructions(self):
        for lang in ("zh", "en", "ja", "ru"):
            with self.subTest(lang=lang):
                base = DOCS if lang == "zh" else DOCS / lang
                home, workbench = Page(), Page()
                home.feed((base / "index.html").read_text(encoding="utf-8"))
                workbench.feed((base / "workbench/index.html").read_text(encoding="utf-8"))
                self.assertIn("./workbench/index.html", home.links)
                self.assertIn("../index.html#adopt", workbench.links)
                self.assertIn("adopt", home.ids)
                suffix = "" if lang == "zh" else "_" + lang
                guide = f"docs/team{suffix}.md"
                self.assertIn(f"https://github.com/gaogushenling/ai-project-os/blob/main/{guide}#dashboard",
                              workbench.links)
                self.assertIn('<a id="dashboard"></a>', (ROOT / guide).read_text(encoding="utf-8"))

    def test_localized_pages_match_the_real_cart(self):
        subprocess.run([sys.executable, "-B", "scripts/build_site.py", "--check"], cwd=ROOT, check=True)
        result = subprocess.check_output([sys.executable, "-B", "scripts/aios.py", "benchmark",
                                          "--format", "json"], cwd=ROOT, timeout=90)
        actual = json.loads(result)
        self.assertEqual(actual, json.loads((ROOT / "site/cart.json").read_bytes()))
        self.assertEqual((actual["history_only"]["false_reuse"], actual["checked"]["false_reuse"]), (3, 0))
        for lang in ("zh", "en", "ja", "ru"):
            base = DOCS if lang == "zh" else DOCS / lang
            page = Page()
            page.feed((base / "index.html").read_text(encoding="utf-8"))
            self.assertEqual(len(page.ids), len(set(page.ids)))
            self.assertEqual(len(page.scenes), 6)
            for scene, row in zip(page.scenes, actual["cases"]):
                self.assertEqual(scene["failed"], bool(row["test_exit"]))
                if row["changed_files"]:
                    self.assertEqual([scene["file"]], row["changed_files"])
                    self.assertIn(scene["file"], scene["signal"])
            self.assertTrue(any(x.endswith(f"demo.{lang}.vtt") for x in page.links))
            for link in page.links:
                if link.startswith("#"):
                    self.assertIn(link[1:], page.ids)
                elif link.startswith("https://github.com/gaogushenling/ai-project-os/blob/main/"):
                    relative, sep, anchor = link.split("/blob/main/", 1)[1].partition("#")
                    target = (ROOT / relative).resolve()
                    self.assertTrue(target.is_relative_to(ROOT) and target.is_file(), link)
                    if sep:
                        self.assertTrue(anchor, link)
                        self.assertIn(f'<a name="{anchor}"></a>', target.read_text(encoding="utf-8"), link)
                elif not link.startswith("https://"):
                    target = (base / link).resolve()
                    self.assertTrue(target.is_relative_to(DOCS) and target.is_file(), link)
