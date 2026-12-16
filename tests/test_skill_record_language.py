"""The guide a user reads must not choose the language their project records use."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class SkillRecordLanguageTests(unittest.TestCase):
    def test_preview_and_init_in_each_edition_accept_the_same_independent_choice(self):
        command = "python scripts/init_project_os.py --target <project-root>"
        option = " --lang <record-language>"
        for suffix, choice in (("", "ja"), ("_en", "ru"), ("_ja", "en"), ("_ru", "zh")):
            with self.subTest(edition=suffix, language=choice), tempfile.TemporaryDirectory() as tmp:
                guide = (ROOT / f"SKILL{suffix}.md").read_text(encoding="utf-8")
                examples = [line for line in guide.splitlines() if line.startswith("python scripts/init_project_os.py ")]
                self.assertEqual([command + " --dry-run" + option, command + option], examples)
                target = Path(tmp) / "my project"
                for line in examples:
                    values = {"<project-root>": str(target), "<record-language>": choice}
                    args = [values.get(part, part) for part in line.split()[2:]]
                    result = subprocess.run(
                        [sys.executable, "-B", "-X", "utf8", "scripts/init_project_os.py", *args],
                        cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=15,
                    )
                    self.assertEqual(0, result.returncode, result.stderr)
                    self.assertIn(f"record_language = {choice}", result.stdout)
                    if "--dry-run" in args:
                        self.assertFalse(target.exists())
                facts = json.loads((target / "docs/ai/project.json").read_bytes())
                self.assertEqual(choice, facts["record_language"])
