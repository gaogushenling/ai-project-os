"""Regression tests for the project template and the first handoff on a new day."""

import datetime as dt
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import find_handoffs
import handoff
import record_templates


class RecordTemplateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.logs = self.root / "docs/ai/logs"
        self.logs.mkdir(parents=True)
        self.facts = self.logs.parent / "project.json"
        self.log = self.logs / f"{dt.date.today()}.md"
        (self.root / "test.py").write_bytes(b"pass\n")

    def record(self, summary="交接 Original"):
        return handoff.record_handoff(self.root, "TASK-7", summary, ["test.py"], "python test.py", "passed")

    def test_only_example_prose_changes_in_project_template(self):
        raw = (ROOT / "assets/project-os/docs/ai/project.json").read_text(encoding="utf-8")
        source = json.loads(raw)
        for lang, word in (("zh", "产品"), ("en", "product"), ("ja", "製品"), ("ru", "продукт")):
            with self.subTest(lang=lang):
                data = json.loads(record_templates.project_text(raw, lang))
                self.assertEqual(lang, data.pop("record_language"))
                self.assertTrue(data["project"]["summary"].startswith("TODO"))
                self.assertIn(word, data["project"]["summary"])
                self.assertTrue(data["quality_gates"][0].startswith("TODO"))
                self.assertEqual(3, len(data["confirm_before"]))
                if lang != "en":
                    self.assertNotEqual(data["quality_gates"], source["quality_gates"])
                    self.assertTrue(set(data["confirm_before"]).isdisjoint(source["confirm_before"]))
                data["project"]["summary"] = source["project"]["summary"]
                for key in ("quality_gates", "confirm_before"):
                    data[key] = source[key]
                self.assertEqual(source, data)

    def test_new_log_uses_saved_language_once_and_preserves_the_claim(self):
        for lang in ("zh", "en", "ja", "ru"):
            with self.subTest(lang=lang):
                self.facts.write_bytes(json.dumps({"record_language": lang}).encode())
                header = record_templates.log_text(self.log.stem, lang).encode("utf-8")
                self.assertNotIn(b"\r", header)
                self.assertTrue(header.endswith(b"\n"))
                self.assertIn(b"[handoff:TASK-ID]", header)
                first = self.record()
                self.assertEqual(header.count(b"\n") + 1, first["line"])
                self.assertEqual("交接 Original", first["summary"])
                self.assertEqual("python test.py", first["evidence"]["check"])
                self.assertEqual([], find_handoffs.find_handoffs(self.root, "TASK-ID"))
                initial = self.log.read_bytes()
                self.assertTrue(initial.startswith(header + b"- [handoff:TASK-7] @aios-v1 "))
                second = self.record("проверено")
                self.assertTrue(self.log.read_bytes().startswith(initial))
                self.assertEqual(first["line"] + 1, second["line"])
                self.assertEqual([second, first], find_handoffs.find_handoffs(self.root, "TASK-7"))
                self.log.unlink()

    def test_explicit_legacy_locale_and_no_preference(self):
        self.facts.write_bytes(b'{"project":{"language":"ja-JP"}}')
        self.record()
        self.assertTrue(self.log.read_text(encoding="utf-8").startswith("# AI 操作ログ"))
        self.log.unlink()
        self.facts.write_bytes(b'{"project":{}}')
        self.assertEqual(1, self.record()["line"])
        self.assertTrue(self.log.read_bytes().startswith(b"- [handoff:TASK-7] "))

    def test_invalid_preference_and_oversized_claim_do_not_create_an_empty_header(self):
        self.facts.write_bytes(b'{"record_language":"unknown"}')
        with self.assertRaises(ValueError):
            self.record()
        self.assertFalse(self.log.exists())
        self.facts.write_bytes(b'{"record_language":"zh"}')
        with self.assertRaises(ValueError):
            self.record("字" * 3000)
        self.assertFalse(self.log.exists())
        # The existing limit applies to the individual UTF-8 claim alone.
        self.record("字" * 2600)
        self.assertGreater(self.log.stat().st_size, find_handoffs.MAX_RECORD)
        self.assertEqual("unchanged", find_handoffs.find_handoffs(self.root, "TASK-7")[0]["evidence"]["status"])
