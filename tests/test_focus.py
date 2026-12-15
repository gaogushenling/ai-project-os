"""Exact reads, consent, cache absence and reporting boundaries for focus."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FocusTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copytree(ROOT / "assets/project-os", self.root, dirs_exist_ok=True)
        self.routes = self.root / "docs/ai/routes.json"
        self.data = json.loads(self.routes.read_bytes())
        self.verify = self.data["routes"]["verify"]
        self.ref = "docs/ai/notes.yaml"
        self.verify["read"].append(self.ref)
        self.verify["lookup"] = [self.ref]
        self.raw = "version: 1\r\nrules:\r\n  - id: abc\r\n    details: 私密标记\r\n  - id: xyz\r\n".encode()
        (self.root / self.ref).write_bytes(self.raw)

    def invoke(self, *args, bad=False):
        self.routes.write_text(json.dumps(self.data), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/aios.py"), "focus", "--target", str(self.root),
             "--route", "verify", "--query", "私密标记", *args],
            capture_output=True, text=True, encoding="utf-8", env={**os.environ, "TIKTOKEN_CACHE_DIR": ""})
        self.assertNotIn("私密标记", result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(2 if bad else 0, result.returncode, result.stderr)
        if not bad:
            return json.loads(result.stdout)

    def test_preserves_raw_crlf_bytes_gates_and_confirmation(self):
        data = self.invoke("--route", "resume", "--route", "operate")
        item = next(i for i in data["files"] if i["path"] == self.ref)
        self.assertEqual([[1, 4]], item["ranges"])
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), item["sha256"])
        self.assertEqual(len(b"  - id: xyz\r\n"), data["omitted_bytes"])
        self.assertEqual(data["total_bytes"] - data["omitted_bytes"], data["selected_bytes"])
        self.assertEqual(sum(i["selected_bytes"] for i in data["files"]), data["selected_bytes"])
        self.assertTrue(data["requires_confirmation"])
        self.assertIn("check_latest_task_evidence", data["gates"])
        self.assertIn("engineering_verification", data["gates"])
        self.assertIsNone(data["telemetry"])
        self.assertIsNone(data["token_counts"])

    def test_fallback_missing_match_and_full_read_precedence(self):
        result = self.invoke("--query", "not-in-file")
        self.assertEqual(0, result["omitted_bytes"])
        self.assertEqual("fallback", result["files"][-1]["mode"])
        self.data["routes"]["resume"]["read"].append(self.ref)
        self.assertEqual(0, self.invoke("--route", "resume")["omitted_bytes"])
        self.verify.pop("lookup")
        self.assertEqual(0, self.invoke()["omitted_bytes"])

    def test_explicit_counter_uses_complete_raw_files_and_separate_ranges(self):
        from scripts.focus import focus
        self.routes.write_text(json.dumps(self.data), encoding="utf-8")
        seen = []

        def measure(raw):
            seen.append(raw)
            return len(raw) + 1

        data = focus(self.root, None, ["verify"], ["xyz"], measure)
        self.assertIn(self.raw, seen)
        self.assertIn(b"  - id: xyz\r\n", seen)
        self.assertEqual(data["total_bytes"] + len(data["files"]), data["token_counts"]["full"])
        spans = sum(len(item["ranges"]) for item in data["files"])
        self.assertEqual(data["selected_bytes"] + spans, data["token_counts"]["selected"])

    def test_unstructured_yaml_keeps_all_text(self):
        (self.root / self.ref).write_text("version: 1\nlabel: 私密标记\n", encoding="utf-8")
        self.assertEqual(0, self.invoke()["omitted_bytes"])

    def test_markdown_keeps_parent_and_protects_fences(self):
        md = "docs/ai/guide.md"
        (self.root / md).write_text(
            "# Parent\n## Other\nx\n## Topic\n~~~\n# 私密标记\n~~~\n### Detail\nx\n# End", encoding="utf-8")
        self.verify["read"].append(md)
        self.verify["lookup"] = [md]
        item = self.invoke()["files"][-1]
        self.assertEqual([[1, 1], [4, 9]], item["ranges"])

    def test_rejects_redirection_unknown_core_missing_gates_and_uncached_tokenizer(self):
        self.invoke("--tokenizer", "o200k_base", bad=True)
        for name in ["docs/ai/memory.json", "AGENTS.md", "../file.md", "docs/ai/absent.yaml"]:
            self.verify["lookup"] = [name]
            self.invoke(bad=True)
        self.verify["lookup"] = [self.ref]
        self.verify["gates"] = []
        self.invoke(bad=True)


if __name__ == "__main__":
    unittest.main()
