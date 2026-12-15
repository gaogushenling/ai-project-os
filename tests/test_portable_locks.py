from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import _common
import install_project_integration as installer
import portable_locks
from init_project_os import initialize
from validate_project_os import validate


class PortableLocksTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "project"
        self.source = Path(tmp.name) / "source"
        (self.source / "examples").mkdir(parents=True)
        self.original = {
            "SKILL.md": "日本語\n中文\n".encode(),
            "examples/test.py": b"print(1)\r\n",
            "LICENSE": b"license\n",
            "notes.bin": b"raw\r\n",
            "bad.md": b"\xff\r\n",
            "nul.md": b"data\0\r\n",
            "legacy.txt": b"x\ry\r\n",
        }
        for name, data in self.original.items():
            (self.source / name).write_bytes(data)
        initialize(self.root, date="2026-09-08")
        self.lock = self.root / installer.LOCK_PATH
        self.manifest = self.root / installer.MANIFEST_PATH
        self.skill = self.root / ".agents/skills/systematic-debugging"
        self.install("systematic-debugging")

    def install(self, skill_id):
        project = installer.find_integration(installer.read_json(installer.DEFAULT_CATALOG), "superpowers")
        skill = installer.find_skill(project, skill_id)
        root, manifest, lock = installer.ensure_project(self.root)
        installer.install_skill(root, manifest, lock, project, skill, source_dir=self.source, force=False)
        installer.write_json(self.manifest, manifest)
        installer.write_json(self.lock, lock)

    def codes(self):
        return {finding.code for finding in validate(self.root) if finding.level == "ERROR"}

    def cli(self, *args, expect=0):
        run = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/aios.py"), "portable-locks",
             "--target", str(self.root), "--json", *args],
            capture_output=True, encoding="utf-8",
        )
        self.assertEqual(expect, run.returncode, run.stderr + run.stdout)
        return json.loads(run.stdout)

    def test_explicit_migration_is_minimal_idempotent_and_legacy_compatible(self):
        before, manifest = self.lock.read_bytes(), self.manifest.read_bytes()
        self.assertEqual("preview", self.cli()["status"])
        self.assertEqual(before, self.lock.read_bytes())
        self.assertEqual("applied", self.cli("--apply")["status"])
        migrated = self.lock.read_bytes()
        data = json.loads(migrated)
        selection = data["capabilities"][0]["selected_skills"][0]
        self.assertRegex(selection.pop("portable_sha256"), r"^[a-f0-9]{64}$")
        self.assertEqual(json.loads(before), data)
        self.assertTrue(_common.matches_tree_hash(self.skill, selection["content_sha256"]))
        self.assertEqual(manifest, self.manifest.read_bytes())

        for name in ("SKILL.md", "LICENSE", "examples/test.py"):
            raw = self.original[name]
            (self.skill / name).write_bytes(raw.replace(b"\r\n", b"\n") if b"\r\n" in raw else raw.replace(b"\n", b"\r\n"))
        self.assertFalse(_common.matches_tree_hash(self.skill, selection["content_sha256"]))
        self.assertEqual(set(), self.codes())
        self.assertEqual("unchanged", self.cli("--apply")["status"])
        self.assertEqual(migrated, self.lock.read_bytes())

        # A newly selected skill starts with only a raw hash. Existing evidence is retained.
        self.install("test-driven-development")
        selected = installer.read_json(self.lock)["capabilities"][0]["selected_skills"]
        self.assertIn("portable_sha256", selected[0])
        self.assertNotIn("portable_sha256", selected[1])
        self.assertEqual(["superpowers/test-driven-development"], self.cli("--apply")["additions"])
        self.assertEqual(set(), self.codes())

    def test_no_relocking_unverified_raw_bytes_or_partial_migration(self):
        self.install("test-driven-development")
        before = self.lock.read_bytes()
        other = self.skill.parent / "test-driven-development" / "SKILL.md"
        other.write_bytes(other.read_bytes().replace(b"\n", b"\r\n"))
        self.assertIn("capability-hash-mismatch", self.codes())
        for args in ([], ["--apply"]):
            self.assertIn("Raw skill hash mismatch", self.cli(*args, expect=1)["error"])
            self.assertEqual(before, self.lock.read_bytes())

    def test_corrupt_evidence_never_falls_back_to_the_raw_digest(self):
        self.cli("--apply")
        before = self.lock.read_bytes()
        for field, value in (("portable_sha256", None), ("portable_sha256", "0" * 64), ("content_sha256", "1" * 64)):
            data = json.loads(before)
            entry = data["capabilities"][0]
            entry["selected_skills"][0][field] = value
            entry["content_sha256"] = installer.combined_skill_hash(entry["selected_skills"])
            installer.write_json(self.lock, data)
            self.assertIn("capability-hash-mismatch", self.codes())
            with self.assertRaises(ValueError):
                portable_locks.migrate(self.root, apply=True)

    def test_only_crlf_in_recognized_text_is_ignored(self):
        portable_locks.migrate(self.root, apply=True)
        for name in self.original:
            with self.subTest(name=name):
                path = self.skill / name
                raw = self.original[name]
                changed = raw.replace(b"\r\n", b"\n") if name in (
                    "notes.bin", "bad.md", "nul.md", "legacy.txt"
                ) else raw + b" "
                path.write_bytes(changed)
                self.assertIn("capability-hash-mismatch", self.codes())
                path.write_bytes(raw)
        (self.skill / "extra.md").write_bytes(b"")
        self.assertIn("capability-hash-mismatch", self.codes())

    def test_portable_hash_independent_of_native_path_order(self):
        expected = _common.tree_hash(self.skill)
        portable = _common.portable_tree_hash(self.skill, expected)
        reversed_files = list(reversed(_common.skill_files(self.skill)))
        with patch.object(_common, "skill_files", return_value=reversed_files):
            self.assertNotEqual(expected, _common.tree_hash(self.skill))
            self.assertEqual(portable, _common.portable_tree_hash(self.skill, expected, check_raw=False))

    def test_collection_mismatch_blocks_migration(self):
        data = installer.read_json(self.lock)
        data["capabilities"][0]["content_sha256"] = "0" * 64
        installer.write_json(self.lock, data)
        before = self.lock.read_bytes()
        with self.assertRaisesRegex(ValueError, "Collection hash mismatch"):
            portable_locks.migrate(self.root, apply=True)
        self.assertEqual(before, self.lock.read_bytes())

    def test_nested_repository_marker_blocks_apply_before_staging(self):
        before = self.lock.read_bytes()
        (self.root / ".git").mkdir()
        self.assertEqual("preview", self.cli()["status"])
        for marker in (self.root / "docs/.git", self.root / "docs/ai/.git"):
            with self.subTest(marker=marker):
                if marker.parent == self.lock.parent:
                    marker.write_bytes(b"gitdir: ../../.git\n")
                else:
                    marker.mkdir()
                with patch.object(portable_locks.tempfile, "TemporaryDirectory",
                                  side_effect=AssertionError("Must not stage in a child repository")):
                    with self.assertRaisesRegex(ValueError, "nested repository"):
                        portable_locks.migrate(self.root, apply=True)
                self.assertEqual(before, self.lock.read_bytes())
                if marker.is_dir():
                    marker.rmdir()
                else:
                    marker.unlink()
        self.assertEqual("applied", self.cli("--apply")["status"])

    def test_linked_git_marker_and_outside_paths_are_rejected(self):
        with self.assertRaises(ValueError):
            _common.require_owned(self.root, self.root.parent / "outside")
        marker = self.root / "docs/.git"
        if sys.platform == "win32":
            import _winapi
            _winapi.CreateJunction(str(self.source), str(marker))
        else:
            marker.symlink_to(self.root.parent / "missing", target_is_directory=True)
        self.assertIn("nested repository", self.cli("--apply", expect=1)["error"])

    def test_hardlinked_tree_and_lock_cannot_be_migrated(self):
        before = self.lock.read_bytes()
        for path in (self.skill / "examples/test.py", self.lock):
            with self.subTest(path=path):
                link = self.source / "alias"
                try:
                    link.hardlink_to(path)
                except OSError:
                    self.skipTest("Hard links unavailable")
                with self.assertRaises(ValueError):
                    portable_locks.migrate(self.root, apply=True)
                self.assertEqual(before, self.lock.read_bytes())
                link.unlink()

    def test_directory_links_are_rejected_even_when_inside_project(self):
        portable_locks.migrate(self.root, apply=True)
        try:
            if sys.platform == "win32":
                import _winapi
                _winapi.CreateJunction(str(self.skill / "examples"), str(self.skill / "alias"))
            else:
                (self.skill / "alias").symlink_to(self.skill / "examples", target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks unavailable")
        self.assertIn("capability-hash-mismatch", self.codes())
        with self.assertRaises(ValueError):
            portable_locks.migrate(self.root, apply=True)


if __name__ == "__main__":
    unittest.main()
