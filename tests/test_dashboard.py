"""Offline workbench generation and untrusted data boundaries."""
from pathlib import Path
import json
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scripts import dashboard, init_project_os, handoff

ROOT = Path(__file__).resolve().parents[1]


class DashboardTests(unittest.TestCase):
    def test_translated_example_is_deterministic_and_usable(self):
        for lang in ("zh", "en", "ja", "ru"):
            report = dashboard.demo(lang)
            page = dashboard.html(report, lang)
            self.assertEqual(page, dashboard.html(dashboard.demo(lang), lang))
            self.assertIn('lang="' + lang + '"', page)
            self.assertNotIn("innerHTML", page)
            self.assertNotIn("fetch(", page)
            self.assertIn("default-src 'none'", page)
            self.assertEqual(["current", "pending", "waiting"], [r["state"] for r in report["tasks"]])
            self.assertFalse(report["authorized"])
            self.assertNotIn("href=", page)
            public = (ROOT / "docs" / ("" if lang == "zh" else lang)
                      / "workbench/index.html").read_text(encoding="utf8")
            # Only page discovery metadata and public navigation may differ.
            stripped = re.sub(r'  <link rel="(?:canonical|alternate|sitemap)" [^>]+>\n', "", public)
            stripped = re.sub(r'<nav id="workbench-links".*?</nav>\n', "", stripped, flags=re.S)
            self.assertEqual(page, stripped)

    def test_inert_data_including_script_end(self):
        report = dashboard.demo("en")
        report["goal"] = "</script><img src=x onerror=alert(1)>&"
        page = dashboard.html(report, "en")
        self.assertNotIn("<img", page)
        text = page.split('id="payload">', 1)[1].split("</script>")[0]
        self.assertEqual(json.loads(text)[0], report)
        self.assertEqual(2, page.count("</script>"))

    def test_real_project_and_explicit_plan(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            init_project_os.initialize(root, lang="zh", date="2026-01-02")
            self.assertEqual([], dashboard.build(root)["tasks"])
            self.assertFalse(dashboard.build(root)["demo"])
            result = dashboard.build(root, plan=ROOT / "examples/flow.json",
                                     compare=ROOT / "examples/trial.json", require_verified=True)
            self.assertEqual("blocked", result["plan_status"])
            self.assertEqual("demo", result["trial"]["status"])
            self.assertEqual(3, len(result["tasks"]))
            self.assertTrue(all(r["measured"] == "unknown" for r in result["tasks"]))
            page = dashboard.html(result, "zh")
            self.assertNotIn(str(root), page)
            self.assertNotIn("href=", page)
            with self.assertRaises(ValueError):
                dashboard.build(root, require_verified=True)

    def test_recent_is_opt_in_and_does_not_infer_dependencies(self):
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            init_project_os.initialize(root, lang="en", date="2026-01-02")
            for key in ("T1", "T2"):
                row = handoff.record_handoff(root, key, "Update", ["AGENTS.md"], "Inspect", "passed")
            with (root / row["path"]).open("a", encoding="utf8") as stream:
                stream.write("~~~\n- [handoff:EXAMPLE] Ignored\n~~~\n")
            self.assertFalse(dashboard.build(root)["tasks"])
            data = dashboard.build(root, history=1)
            self.assertEqual(["T2"], [t["id"] for t in data["tasks"]])
            self.assertFalse(data["tasks"][0]["actionable"])
            with self.assertRaises(ValueError):
                dashboard.build(root, history=65)

    def test_non_clobbering_and_private_errors(self):
        with TemporaryDirectory() as td:
            path = Path(td) / "private.html"
            def run(*args):
                return subprocess.run([sys.executable, "-B", str(ROOT / "scripts/aios.py"), "dashboard", *args],
                                      cwd=td, capture_output=True)
            self.assertEqual(0, run("--demo", "--html", path).returncode)
            path.write_bytes(b"preserve me")
            fail = run("--demo", "--html", path)
            self.assertEqual(2, fail.returncode)
            self.assertEqual(b"preserve me", path.read_bytes())
            self.assertNotIn(b"private.html", fail.stderr)
            self.assertEqual(2, run("--demo", "--worktrees").returncode)
            self.assertEqual(2, run("--target", td, "--plan", path).returncode)
            self.assertEqual([path], list(Path(td).iterdir()))
