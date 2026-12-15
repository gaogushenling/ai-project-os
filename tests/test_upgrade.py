from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import init_project_os
import upgrade

ENTRY = "AGENTS.md"
MEMORY = ".agents/skills/project-memory/SKILL.md"
HISTORY = ".agents/local/upgrades"


class UpgradeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "collaboration root"
        init_project_os.initialize(self.root, date="2026-08-25")
        self.current = {k: (self.root / k).read_bytes() for k in (ENTRY, MEMORY)}
        for key in self.current:
            base = ROOT / "assets/baselines/be6078b" / (Path(key).name + ".txt")
            (self.root / key).write_bytes(base.read_bytes())
        self.entry = self.root / ENTRY
        self.history = self.root / HISTORY

    def files(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file() and self.history not in p.parents}

    def cli(self, *args, success=True):
        p = subprocess.run([sys.executable, "-B", str(SCRIPTS / "upgrade.py"),
                            "--target", str(self.root), *args],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(success, p.returncode == 0, p.stdout + p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        return p.stdout + p.stderr

    def test_dry_run_apply_repeat_and_exact_rollback(self):
        routes = self.root / "docs/ai/routes.json"
        data = json.loads(routes.read_bytes())
        data["routes"]["review"]["signals"].append("ours")
        routes.write_text(json.dumps(data), encoding="utf-8")
        (self.root / "docs/ai/logs/2026-08-25.md").write_bytes(b"custom log\r\n")
        self.entry.write_bytes(self.entry.read_bytes().replace(b"\n", b"\r\n"))
        before = self.files()
        for args in ((), ("--dry-run",)):
            self.assertIn("DRY RUN", self.cli(*args))
            self.assertEqual(before, self.files())
            self.assertFalse(self.history.exists())
        result = self.cli("--apply")
        backup, = self.history.glob("*.json")
        self.assertIn(backup.stem, result)
        upgraded = self.files()
        self.assertEqual({**before, ENTRY: self.current[ENTRY].replace(b"\n", b"\r\n"),
                          MEMORY: self.current[MEMORY]}, upgraded)
        self.cli("--apply")
        self.assertEqual([backup], list(self.history.glob("*.json")))
        self.cli("--dry-run", "--rollback", backup.stem)
        self.assertEqual(upgraded, self.files())
        self.cli("--rollback", backup.stem)
        self.assertEqual(before, self.files())

    def test_non_overlapping_and_conflicting_edits(self):
        self.entry.write_bytes(b"# Local header\n\n" + self.entry.read_bytes() + b"\nLocal footer\n")
        self.cli("--apply", "--from-version", "be6078b")
        self.assertEqual(b"# Local header\n\n" + self.current[ENTRY] + b"\nLocal footer\n",
                         self.entry.read_bytes())
        self.assertEqual("a\nB\nC\n", upgrade.merge("a\nb\nc\n", "a\nB\nc\n", "a\nb\nC\n"))
        with self.assertRaises(ValueError):
            upgrade.merge("a\n", "local\n", "upstream\n")
        with self.assertRaises(ValueError):
            upgrade.merge("a\n", "a\nlocal\n", "a\nremote\n")

    def test_unknown_or_conflicting_base_blocks_every_write(self):
        self.entry.write_text("unrelated local instructions\n", encoding="utf-8")
        before = self.files()
        for args in ((), ("--from-version", "be6078b"), ("--from-version", "unknown")):
            self.cli("--apply", *args, success=False)
            self.assertEqual(before, self.files())
            self.assertFalse(self.history.exists())

    def test_rollback_refuses_new_edits_and_invalid_backups(self):
        self.cli("--apply")
        backup, = self.history.glob("*.json")
        original = self.entry.read_bytes()
        self.entry.write_bytes(original + b"later edit\n")
        before = self.files()
        for key in (backup.stem, "../../AGENTS", "0" * 64):
            self.cli("--rollback", key, success=False)
            self.assertEqual(before, self.files())
        self.entry.write_bytes(original)
        before = self.files()
        backup.write_bytes(backup.read_bytes() + b" ")
        self.cli("--rollback", backup.stem, success=False)
        self.assertEqual(before, self.files())

    def test_linked_protocol_and_history_refused(self):
        external = self.root.parent / "other"
        self.entry.rename(external)
        try:
            self.entry.symlink_to(external)
        except OSError as exc:
            if getattr(exc, "winerror", None) != 1314:
                raise
            # Developer Mode may be disabled on Windows. Exercise the junction guard
            # using the exact directory attributes returned by lstat in that case.
            external.rename(self.entry)
            self.history.mkdir(parents=True)
            stat_ = self.history.lstat()
            info = SimpleNamespace(st_mode=stat_.st_mode, st_file_attributes=0x410)
            original = Path.lstat
            with patch.object(Path, "lstat", lambda p: info if p == self.history else original(p)):
                with self.assertRaisesRegex(ValueError, "linked path"):
                    upgrade.run(self.root, apply=True)
            self.assertEqual([], list(self.history.iterdir()))
            return
        old = external.read_bytes()
        self.cli("--apply", success=False)
        self.assertEqual(old, external.read_bytes())
        self.entry.unlink()
        external.rename(self.entry)
        external.mkdir()
        self.history.parent.mkdir(parents=True, exist_ok=True)
        self.history.symlink_to(external, target_is_directory=True)
        before = self.files()
        self.cli("--apply", success=False)
        self.assertEqual([], list(external.iterdir()))
        self.assertEqual(before, self.files())

    def test_validation_failure_restores_before_images(self):
        before = self.files()
        def check(root):
            if self.entry.read_bytes() != before[ENTRY]:
                raise ValueError("post-write validation failed")
        with patch.object(upgrade, "check", side_effect=check), self.assertRaisesRegex(ValueError, "post-write"):
            upgrade.run(self.root, apply=True)
        self.assertEqual(before, self.files())

    def test_partial_write_restores_first_file(self):
        before = self.files()
        write = upgrade.replace
        def fail(path, data):
            if path.name == "SKILL.md":
                raise OSError("disk error")
            write(path, data)
        with patch.object(upgrade, "replace", side_effect=fail), self.assertRaisesRegex(OSError, "disk error"):
            upgrade.run(self.root, apply=True)
        self.assertEqual(before, self.files())

    def test_customized_protocol_preserves_bom_and_is_repeatable(self):
        self.entry.write_bytes(b"\xef\xbb\xbf" + self.entry.read_bytes().replace(
            b"## Working agreement", b"## Project-specific working agreement"))
        self.cli("--apply", "--from-version", "be6078b")
        updated = b"\xef\xbb\xbf" + self.current[ENTRY].replace(
            b"## Working agreement", b"## Project-specific working agreement")
        self.assertEqual(updated, self.entry.read_bytes())
        self.cli("--apply")
        self.assertEqual(updated, self.entry.read_bytes())
        self.assertEqual(1, len(list(self.history.glob("*.json"))))

    def test_conflict_in_second_protocol_leaves_first_alone(self):
        skill = self.root / MEMORY
        skill.write_bytes(skill.read_bytes().replace(b"9. Review related memory", b"9. Custom instruction"))
        before = self.files()
        self.assertIn("conflict", self.cli("--apply", "--from-version", "be6078b", success=False))
        self.assertEqual(before, self.files())
        self.assertFalse(self.history.exists())

    def test_previous_protocol_upgrade_keeps_native_rules_and_can_undo(self):
        for name in (ENTRY, MEMORY):
            old = ROOT / "assets/baselines/0.2.0" / (Path(name).name + ".txt")
            (self.root / name).write_bytes(old.read_bytes() + b"\nLocal policy\n")
        before = self.files()
        self.assertIn("0.2.0", self.cli("--dry-run"))
        self.assertEqual(before, self.files())
        self.cli("--apply")
        for name in (ENTRY, MEMORY):
            self.assertEqual(self.current[name] + b"\nLocal policy\n", (self.root / name).read_bytes())
        backup, = self.history.glob("*.json")
        self.assertEqual("0.2.0", json.loads(backup.read_bytes())["base"])
        self.cli("--rollback", backup.stem)
        self.assertEqual(before, self.files())

    def test_current_template_cannot_mask_conflicting_markers(self):
        # A complete copy of the incoming text must not bypass version validation.
        for version in ("9.9.9", upgrade.VERSION):
            with self.subTest(version=version):
                self.entry.write_bytes(self.current[ENTRY] + f"\n<!-- AI Project OS {version} -->\n".encode())
                before = self.files()
                self.assertIn("conflicting version markers", self.cli("--apply", success=False))
                self.assertEqual(before, self.files())
                self.assertFalse(self.history.exists())

    @unittest.skipUnless(shutil.which("git"), "Git required")
    def test_git_checks_effective_backup_ignore_before_writing(self):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        # The collaboration root can be inside a working tree, not just at its top.
        subprocess.run(["git", "init", "-q"], cwd=self.root.parent, env=env, check=True)
        with patch.dict(os.environ, env, clear=True):
            nested = self.root / ".agents/.gitignore"
            nested.write_text("!local/\nlocal/upgrades/*.json\n!local/upgrades/*.json\n", encoding="utf-8")
            before = self.files()
            self.assertIn("ignored", self.cli("--apply", success=False))
            self.assertEqual(before, self.files())
            self.assertFalse(self.history.exists())
            # Only the actual JSON file is ignored, not the containing directory.
            nested.write_text("!local/\nlocal/upgrades/*.json\n", encoding="utf-8")
            self.cli("--apply")
            backup, = self.history.glob("*.json")
            subprocess.run(["git", "check-ignore", "-q", "--", backup.relative_to(self.root).as_posix()],
                           cwd=self.root, env=env, check=True)
            self.cli("--rollback", backup.stem)

    def test_missing_ignore_rule_stops_backup(self):
        (self.root / ".gitignore").write_text(".env\n", encoding="utf-8")
        before = self.files()
        self.cli("--apply", success=False)
        self.assertFalse(self.history.exists())
        self.assertEqual(before, self.files())

    def test_rollback_checks_all_files_before_writing(self):
        self.cli("--apply")
        backup, = self.history.glob("*.json")
        skill = self.root / MEMORY
        skill.write_bytes(skill.read_bytes() + b"changed downstream\n")
        before = self.files()
        self.cli("--rollback", backup.stem, success=False)
        self.assertEqual(before, self.files())
