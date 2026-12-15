"""Exercise evidence-preserving memory maintenance against temporary projects."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def entry(key, resolution="Run build", **fields):
    return {"id": key, "resolution": resolution, "verified_at": "2025-01-10",
            "triggers": ["build", "构建"], "evidence": "private-body " + key, **fields}


class MemoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.target = Path(tmp.name)
        self.memory = self.target / "docs/ai/memory.json"
        self.memory.parent.mkdir(parents=True)
        self.archive = self.memory.with_name("memory.archive.json")
        self.data = json.loads((ROOT / "assets/project-os/docs/ai/memory.json").read_bytes())
        self.data["tool_failures"] = [entry("a", expires_at="2025-02-01", owner="qa")]
        self.data["corrections"] = [entry("b", expires_at="2025-02-02")]
        self.data["regressions"] = [entry("c", "Skip build")]
        self.save()

    def save(self):
        self.memory.write_text(json.dumps(self.data), encoding="utf-8")

    def invoke(self, *args, fails=False):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/memory.py"),
             "--target", str(self.target), "--as-of", "2025-02-02", "--format", "json", *args],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertNotIn("private-body", result.stdout + result.stderr)
        if fails:
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_audit_is_read_only_and_expiry_is_exclusive(self):
        before = self.memory.read_bytes()
        for task in ("构建项目", "BUILD app"):
            info = self.invoke("--task", task)
            self.assertEqual(info["expired"], ["a"])
            self.assertEqual(info["duplicates"], [["a", "b"]])
            self.assertTrue(info["conflicts"])
            self.assertTrue(info["merge_suggestions"])
            self.assertEqual(set(info["relevant"]), {"b", "c"})
            self.assertFalse(info["applied"])
        self.assertEqual(self.invoke("--task", "builder")["relevant"], [])
        self.assertEqual(before, self.memory.read_bytes())
        self.assertFalse(self.archive.exists())

    def test_preview_and_roundtrip_preserve_evidence_and_unknown_fields(self):
        self.data["extra"] = {"kept": True}
        self.save()
        before = self.memory.read_bytes()
        self.assertFalse(self.invoke("--archive", "a")["applied"])
        self.assertEqual(before, self.memory.read_bytes())
        self.assertFalse(self.archive.exists())
        archived = self.invoke("--archive", "a", "--apply")
        self.assertTrue(archived["applied"])
        self.assertIn("a", archived["archived_ids"])
        self.assertEqual(json.loads(self.memory.read_bytes())["tool_failures"], [])
        backup = self.archive.read_bytes()
        self.assertIn(b"private-body a", backup)
        self.invoke("--restore", "a")
        self.assertEqual(json.loads(self.memory.read_bytes())["tool_failures"], [])
        self.invoke("--restore", "a", "--apply")
        self.assertEqual(json.loads(self.memory.read_bytes()), self.data)
        self.assertEqual(backup, self.archive.read_bytes())

    def test_unknown_ambiguous_or_conflicting_ids_never_change_files(self):
        before = self.memory.read_bytes()
        self.invoke("--apply", fails=True)
        self.invoke("--archive", "missing", "--apply", fails=True)
        self.assertEqual(before, self.memory.read_bytes())
        self.data["corrections"].append(entry("a"))
        self.save()
        self.assertIn("a", self.invoke()["duplicate_ids"])
        self.invoke("--archive", "a", "--apply", fails=True)
        self.assertFalse(self.archive.exists())
        self.data["corrections"].pop()
        self.save()
        self.invoke("--archive", "a", "--apply")
        backup = self.archive.read_bytes()
        self.data["tool_failures"][0]["evidence"] = "amended"
        self.save()
        amended = self.memory.read_bytes()
        for option in ("--archive", "--restore"):
            self.invoke(option, "a", "--apply", fails=True)
        self.assertEqual(amended, self.memory.read_bytes())
        self.assertEqual(backup, self.archive.read_bytes())

    def test_malformed_backup_and_duplicate_keys_are_not_overwritten(self):
        before = self.memory.read_bytes()
        for invalid in (b"{", b"{}", b'{"entries": [], "entries": [], "schema_version": 1}'):
            self.archive.write_bytes(invalid)
            self.invoke("--archive", "a", "--apply", fails=True)
            self.assertEqual(self.archive.read_bytes(), invalid)
            self.assertEqual(self.memory.read_bytes(), before)

    def test_nested_git_boundaries_block_memory_writes(self):
        before = self.memory.read_bytes()
        for marker in (self.target / "docs" / ".git", self.memory.parent / ".git"):
            marker.write_text("gitdir: ../.git", encoding="utf-8")
            self.invoke("--archive", "a", "--apply", fails=True)
            self.assertFalse(self.archive.exists())
            self.assertEqual(before, self.memory.read_bytes())
            marker.unlink()

    def test_redirected_archive_is_not_written(self):
        folder = self.memory.parent
        outside = folder.rename(self.target / "elsewhere")
        if sys.platform == "win32":
            import _winapi
            _winapi.CreateJunction(str(outside), str(folder))
        else:
            folder.symlink_to(outside, target_is_directory=True)
        self.invoke("--archive", "a", "--apply", fails=True)
        self.assertFalse((outside / self.archive.name).exists())

    def test_multiple_targets_or_concurrent_writer_abort_before_changes(self):
        before = self.memory.read_bytes()
        self.invoke("--archive", "a", "--archive", "b", "--apply", fails=True)
        lock = self.memory.with_name(".memory-write.lock")
        lock.touch()
        self.invoke("--archive", "a", "--apply", fails=True)
        self.assertTrue(lock.exists())
        self.assertEqual(before, self.memory.read_bytes())
        self.assertFalse(self.archive.exists())

    def test_changed_backup_is_not_silently_restored(self):
        self.invoke("--archive", "a", "--apply")
        active = self.memory.read_bytes()
        changed = self.archive.read_bytes().replace(b"private-body a", b"altered")
        self.archive.write_bytes(changed)
        self.invoke("--restore", "a", "--apply", fails=True)
        self.assertEqual(self.memory.read_bytes(), active)
        self.assertEqual(self.archive.read_bytes(), changed)
