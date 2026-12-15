"""Read-only lifecycle checks against temporary project memory."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import memory


def entry(key, **fields):
    return {"id": key, "resolution": "private-resolution", "evidence": "private-evidence",
            "verified_at": "2026-01-01", "owner": "private-owner", "triggers": ["private-trigger"], **fields}


class MemoryReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.path = self.root / "docs/ai/memory.json"
        self.path.parent.mkdir(parents=True)
        self.data = json.loads((ROOT / "assets/project-os/docs/ai/memory.json").read_bytes())

    def save(self, *corrections):
        self.data["corrections"] = list(corrections)
        self.path.write_text(json.dumps(self.data), encoding="utf-8")

    def invoke(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/aios.py"), "memory", "--target", str(self.root),
             "--as-of", "2026-02-01", *args], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(code, result.returncode, result.stderr)
        self.assertNotIn("private-", result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def test_review_checks_expiry_and_raw_bytes_without_changing_memory(self):
        content = b"private-content\r\n"
        path = self.root / "private-config.txt"
        path.write_bytes(content)
        fingerprint = hashlib.sha256(content).hexdigest()
        self.data["tool_failures"] = [entry("old", triggers=["tool"], expires_at="2026-01-31")]
        self.data["regressions"] = [entry("file", triggers=["config"], expires_at="2026-02-01",
                                          file_sha256={path.name: fingerprint.upper()})]
        self.save(entry("other", triggers=[]))
        before = self.path.read_bytes()
        first = json.loads(self.invoke("--review", "--format", "json"))
        self.assertEqual(["old"], first["expired"])
        self.assertEqual(["old"], first["review_ids"])
        self.assertEqual([], first["changed_files"])
        self.assertEqual([], first["invalid_references"])
        path.write_bytes(b"private-content\n")
        output = self.invoke("--review", "--format", "json")
        self.assertNotIn(fingerprint, output.lower())
        self.assertNotIn(fingerprint, self.invoke("--review").lower())
        result = json.loads(output)
        self.assertEqual("review", result["action"])
        self.assertFalse(result["applied"])
        self.assertEqual(["file"], result["changed_files"])
        self.assertEqual(2, result["review_count"])
        self.assertEqual(["file", "old"], result["review_ids"])
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual([self.path], list(self.path.parent.iterdir()))

    def test_invalid_references_are_not_hashed_or_printed(self):
        target = self.root / "private-real"
        target.mkdir()
        (target / "ref.md").write_bytes(b"private-body")
        link = self.root / "private-link"
        if sys.platform == "win32":
            import _winapi
            _winapi.CreateJunction(str(target), str(link))
        else:
            link.symlink_to(target, target_is_directory=True)
        sha = "0" * 64
        invalid = [None, [], {"private-absent": sha}, {"../private-outside": sha},
                   {"C:/private-root/file": sha}, {"private-link/ref.md": sha}, {"private-real": sha},
                   {"private-real/ref.md": "bad"}, {"private-real/ref.md": 123}, {"": sha}]
        self.save(*(entry(str(i), file_sha256=value, triggers=[str(i)]) for i, value in enumerate(invalid)))
        original = Path.open

        def checked_open(path, *args, **kwargs):
            if path.resolve() == (target / "ref.md").resolve():
                raise AssertionError("invalid reference was opened")
            return original(path, *args, **kwargs)

        with patch.object(Path, "open", checked_open):
            result = memory.review(self.root)
        self.assertEqual(sorted(map(str, range(len(invalid)))), result["invalid_references"])
        self.assertEqual([], result["changed_files"])
        self.assertNotIn("private-", json.dumps(result))

    def test_review_refuses_private_files_even_if_digest_matches(self):
        (self.root / ".env").write_bytes(b"example")
        self.save(entry("private-ref", file_sha256={".env": hashlib.sha256(b"example").hexdigest()}))
        result = memory.review(self.root)
        self.assertEqual(["private-ref"], result["invalid_references"])

    def test_repeated_corrections_are_candidates_only_after_conflicts_are_resolved(self):
        self.save(entry("a"), entry("b", triggers=["  PRIVATE-trigger  "]))
        result = memory.review(self.root)
        self.assertEqual([["a", "b"]], result["repeated_corrections"])
        self.assertEqual(["a", "b"], result["review_ids"])
        self.assertIn("promote_correction", {s["kind"] for s in result["suggestions"]})
        for s in result["suggestions"]:
            self.assertTrue(s["ids"] and s["action"])
        for uncertain in ({"expires_at": "2026-01-10"}, {"file_sha256": {"private-missing": "0" * 64}}):
            self.save(entry("a"), entry("b", **uncertain))
            report = json.loads(self.invoke("--review", "--format", "json"))
            self.assertNotIn("promote_correction", {s["kind"] for s in report["suggestions"]})
        self.data["regressions"] = [entry("c", resolution="private-other")]
        self.save(entry("a"), entry("b"))
        report = json.loads(self.invoke("--review", "--format", "json"))
        self.assertEqual([["a", "b", "c"]], report["conflicts"])
        self.assertEqual(["a", "b", "c"], report["review_ids"])
        self.assertNotIn("promote_correction", {s["kind"] for s in report["suggestions"]})

    def test_scope_and_topic_avoid_shared_word_false_positives(self):
        self.save(entry("a", triggers=["shared", "when"]),
                  entry("b", triggers=["shared", "how"], resolution="other"),
                  entry("c", triggers=["shared", "how"], scope="another"))
        data = json.loads(self.invoke("--review", "--format", "json"))
        self.assertEqual([["a", "b"]], data["trigger_overlaps"])
        self.assertEqual([], data["conflicts"])
        self.assertEqual([], data["review_ids"])

    def test_conflict_and_recurrence_work_across_sections_without_matching_prose(self):
        self.data["tool_failures"] = [entry("t", failure_key="private-f", decision_key="private-d")]
        self.data["regressions"] = [entry("r", failure_key="private-f", resolution="other",
                                         decision_key="private-d", triggers=["different"])]
        self.save(entry("old", decision_key="private-d", expires_at="2026-01-01"),
                  entry("separate", decision_key="private-d", failure_key="private-f", scope="other"))
        data = json.loads(self.invoke("--review", "--format", "json"))
        self.assertEqual([["r", "t"]], data["conflicts"])
        self.assertEqual([["r", "t"]], data["recurring_failures"])
        self.assertEqual(["old"], data["stale_candidates"])
        self.assertEqual(["old", "r", "t"], data["review_ids"])
        self.assertNotIn("recurring_failure", {x["kind"] for x in data["suggestions"]})
        self.data["regressions"][0]["decision_key"] = "separate"
        self.save()
        data = memory.review(self.root)
        self.assertIn("recurring_failure", {x["kind"] for x in data["suggestions"]})
        self.assertEqual(["r", "t"], data["review_ids"])

    def test_untagged_and_ambiguous_entries_are_not_combined(self):
        self.save(entry("a", triggers=[]), entry("b", triggers=[]))
        self.assertFalse(memory.review(self.root)["duplicates"])
        for field in ("scope", "decision_key", "failure_key"):
            self.save(entry("a", **{field: ["private-key"]}))
            self.invoke("--review", code=2)

    def test_default_audit_and_archive_roundtrip_keep_optional_fields(self):
        self.save(entry("a", file_sha256={"private-missing": "0" * 64}))
        before = self.path.read_bytes()
        for args in (("--apply",), ("--archive", "a"), ("--restore", "a")):
            self.invoke("--review", *args, code=2)
        self.assertEqual(before, self.path.read_bytes())
        self.assertNotIn("review_ids", json.loads(self.invoke("--format", "json")))
        self.invoke("--archive", "a", "--apply")
        self.assertEqual(0, memory.review(self.root)["review_count"])
        self.invoke("--restore", "a", "--apply")
        self.assertEqual(self.data, json.loads(self.path.read_bytes()))
        self.assertEqual(["a"], memory.review(self.root)["invalid_references"])
