from __future__ import annotations

import hashlib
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
import bridge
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

    def cli(self, *args, success=True, env=None):
        p = subprocess.run([sys.executable, "-B", str(SCRIPTS / "upgrade.py"),
                            "--target", str(self.root), *args],
                           env=env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(success, p.returncode == 0, p.stdout + p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        return p.stdout + p.stderr

    def test_kit_release_preserves_customized_320_layer_without_backup(self):
        for name, data in self.current.items():
            self.assertIn(b"<!-- AI Project OS 3.2.0 -->", data)
            (self.root / name).write_bytes(data + b"\nLocal agreement.\n")
        before = self.files()
        for mode in ("--dry-run", "--apply"):
            self.assertIn("no protocol changes", self.cli(mode))
            self.assertEqual(before, self.files())
            self.assertFalse(self.history.exists())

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

    @staticmethod
    def baseline(version, name):
        path = ROOT / "assets/baselines" / version / (Path(name).name + ".txt")
        return path.read_bytes().replace(b"\r\n", b"\n")

    def test_bundled_baselines_match_published_files(self):
        # LF-normalized git show <revision>:assets/project-os/<path>.
        # Pinned fixtures also work from an archive or depth-one checkout.
        digests = {
            "be6078b": (
                "2957cf494fb614959477e1cf975eb53b59b9887c3e55ed7d3b16fa6eee9e205c",
                "0d206a7604226ef8716abbb140c760c9a5aed6dd178644a90bb22df77c8378c2",
            ),
            "0.2.0": (  # 142461c
                "3b84668f88996891921de314af75c0281973851ac00d323fa4a30585dd917d01",
                "53cdbb164f5b50bde4a182c930a9640f836545773d1015981d3ab65f38f691ec",
            ),
            "0.3.0": (  # 56494f0
                "eec05479bb0176e32d1fe869a61c2d003bc52800c3967a4c4933264a26ca28c6",
                "ba7ed12d9f022cde44fc761e12a7cb25ce128e957844eec7764b98601c395e40",
            ),
            "1.0.0": (  # 63a4502
                "310600b935d25dbad52f317908fc781e3dda033cb152032a1b4f0a5235bd37fc",
                "760660a453d33c213243ffe599d9a7ee329710253d1e2829465d5e13f038c8ed",
            ),
            "1.3.0": (  # 9d03761
                "9e50cddecad8085d7010ff1d1b4e083c05cbe49076bcd20aec53f36f254e56ed",
                "9f1e39e87002f2a02e315a1d81db988131473af1485251fd4b76d8cf7cea7d25",
            ),
            "1.4.0": (  # 2dc69c0
                "c156a0712245748a0535a9298fa7ab71ca42b36da3502e5eccbff9e94feeb68b",
                "02253f382d00e3b5b03cb8cae3d66a1779eb3aa8207594f6a44049064b93cf23",
            ),
            "2.0.0": (  # a1a4732
                "93776ec7bd4a9aa28a5c5ae9801c8adfdb03acd3e64168f4ce63511f75f02868",
                "e2ea75c041b1297365a864398039803707363e9cc8059bf51a34e57c22076c54",
            ),
            "2.3.0": (  # de19534
                "190a3478499c9f1e01f49544efbe00152785d4e2c4514103bbbac334ad8bea17",
                "a601044a704118156ab22a7315e439b8f1d9ca92883b6663bee1862d8f3a0fb9",
            ),
            "3.0.0": (  # 5fbf358
                "96f1ec8828774ced4b2b507d0bb5c2d6f407d8ebf1816c1c7db168ffb4481a8c",
                "033d2780a9416d6ddaaf3dd87656d8319ba70dd85b2369eb71a8b3df1143fc56",
            ),
            "3.0.1": (  # a4a9c97
                "461b9a85f8f45374181df511ebfe4cf0fde7d5440280f613d370e37c40a45818",
                "028dec98f0415e7d9d0b28f04bfe3a90f1e2a371652ddc3a831d7857cc522b3d",
            ),
            "3.1.0": (  # a128d20
                "4f5187c3b0914749ea2d0838cbca0ae9016f038e7fc2924cbfa9b2777850d87a",
                "78cc0250e899c78758d93a125d9e02970e66103804658779c6e435554c07c73a",
            ),
        }
        self.assertEqual({upgrade.BASE, *upgrade.PREVIOUS}, set(digests))
        for version, pair in digests.items():
            for name, expected in zip((ENTRY, MEMORY), pair, strict=True):
                with self.subTest(version=version, file=name):
                    self.assertEqual(expected, hashlib.sha256(self.baseline(version, name)).hexdigest())

    def test_release_030_upgrade_with_custom_rules_and_exact_rollback(self):
        def customize(data):
            data = data.replace(b"## Working agreement", b"## Local working agreement")
            return b"\xef\xbb\xbf" + (data + b"\nLocal policy\n").replace(b"\n", b"\r\n")

        for name in (ENTRY, MEMORY):
            (self.root / name).write_bytes(customize(self.baseline("0.3.0", name)))
        before = self.files()
        self.assertIn(f"0.3.0 -> {upgrade.TEMPLATE_VERSION}", self.cli("--dry-run"))
        self.assertEqual(before, self.files())
        self.cli("--apply")
        backup, = self.history.glob("*.json")
        record = json.loads(backup.read_bytes())
        self.assertEqual("0.3.0", record["base"])
        self.assertEqual(upgrade.TEMPLATE_VERSION, record["version"])
        self.assertEqual({**before, **{k: customize(v) for k, v in self.current.items()}}, self.files())
        self.cli("--apply")
        self.assertEqual([backup], list(self.history.glob("*.json")))
        self.cli("--rollback", backup.stem)
        self.assertEqual(before, self.files())

    def test_release_100_upgrade_and_exact_rollback(self):
        for name in (ENTRY, MEMORY):
            data = self.baseline("1.0.0", name) + b"\nLocal acceptance rules\n"
            (self.root / name).write_bytes(data)
        before = self.files()
        self.assertIn(f"1.0.0 -> {upgrade.TEMPLATE_VERSION}", self.cli("--dry-run"))
        self.assertEqual(before, self.files())
        self.cli("--apply")
        self.assertEqual({**before, **{k: v + b"\nLocal acceptance rules\n" for k, v in self.current.items()}},
                         self.files())
        self.cli("--apply")
        backup, = self.history.glob("*.json")
        self.assertEqual("1.0.0", json.loads(backup.read_bytes())["base"])
        self.cli("--rollback", backup.stem)
        self.assertEqual(before, self.files())

    def test_from_130_preserves_local_observations_and_rules_through_rollback(self):
        local = self.root / ".agents/local/observations.jsonl"
        local.parent.mkdir(exist_ok=True)
        local.write_bytes(b'{"private":"must not be parsed or copied into the backup"}\r\n')

        def customized(data):
            return b"\xef\xbb\xbf" + (data + b"\nLocal project policy\n").replace(b"\n", b"\r\n")

        for name in (ENTRY, MEMORY):
            (self.root / name).write_bytes(customized(self.baseline("1.3.0", name)))
        before = self.files()
        preview = self.cli("--dry-run", "--diff")
        self.assertIn(f"1.3.0 -> {upgrade.TEMPLATE_VERSION}", preview)
        self.assertNotIn("must not be parsed", preview)
        self.assertEqual(before, self.files())
        self.assertFalse(self.history.exists())
        self.cli("--apply")
        after = {**before, **{name: customized(data) for name, data in self.current.items()}}
        self.assertEqual(after, self.files())
        self.cli("--apply")
        backup, = self.history.glob("*.json")
        self.assertNotIn(b"must not be parsed", backup.read_bytes())
        self.assertEqual("1.3.0", json.loads(backup.read_bytes())["base"])
        self.cli("--rollback", backup.stem, "--dry-run")
        self.assertEqual(after, self.files())
        self.cli("--rollback", backup.stem)
        self.assertEqual(before, self.files())

    def test_140_upgrade_and_reverse_two_steps_without_losing_observations(self):
        # Reproduce the published 1.4.0 backup layout. A 2.x kit must still be
        # able to undo the earlier migration after reverting its own changes.
        prior = {"base": "1.3.0", "version": "1.4.0", "created_at": "2026-01-01T00:00:00Z", "files": {}}
        self.history.mkdir(parents=True)
        appended = b"\nKeep project acceptance rules\n"
        for name in (ENTRY, MEMORY):
            old = self.baseline("1.3.0", name) + appended
            updated = self.baseline("1.4.0", name) + appended
            (self.root / name).write_bytes(updated)
            prior["files"][name] = {"original": old.decode(), "after_sha256": hashlib.sha256(updated).hexdigest()}
        raw = json.dumps(prior, ensure_ascii=False, indent=2).encode()
        first = self.history / (hashlib.sha256(raw).hexdigest() + ".json")
        first.write_bytes(raw)
        before = self.files()
        self.assertIn(f"1.4.0 -> {upgrade.TEMPLATE_VERSION}", self.cli("--dry-run"))
        self.assertEqual(before, self.files())
        self.cli("--apply")
        self.assertEqual({**before, **{k: v + appended for k, v in self.current.items()}}, self.files())
        second, = set(self.history.glob("*.json")) - {first}
        self.assertEqual("1.4.0", json.loads(second.read_bytes())["base"])
        ledger = self.root / ".agents/local/observations.jsonl"
        data = b'{"private":"added after upgrade"}\n'
        ledger.write_bytes(data)
        self.assertIn("changed after upgrade", self.cli("--rollback", first.stem, success=False))
        self.cli("--rollback", second.stem)
        self.assertEqual({**before, ".agents/local/observations.jsonl": data}, self.files())
        self.cli("--rollback", first.stem)
        for name in (ENTRY, MEMORY):
            self.assertEqual(self.baseline("1.3.0", name) + appended, (self.root / name).read_bytes())
        self.assertEqual(data, ledger.read_bytes())
        self.assertEqual(raw, first.read_bytes())

    def test_release_310_upgrade_keeps_language_logs_and_entry_customizations(self):
        extra = b"\nKeep local review rules.\n"
        for name in (ENTRY, MEMORY):
            (self.root / name).write_bytes(self.baseline("3.1.0", name) + extra)
        project = self.root / "docs/ai/project.json"
        facts = json.loads(project.read_bytes())
        facts["record_language"] = "ja"
        project.write_text(json.dumps(facts), encoding="utf-8")
        log = self.root / "docs/ai/logs/2026-08-25.md"
        log.write_bytes("# 作業記録\r\n\r\n履歴を保持\r\n".encode("utf-8"))
        before = self.files()
        preview = self.cli("--dry-run", "--diff")
        self.assertIn(f"3.1.0 -> {upgrade.TEMPLATE_VERSION}", preview)
        self.assertEqual(before, self.files())
        self.assertFalse(self.history.exists())
        self.cli("--apply")
        after = {**before, **{k: v + extra for k, v in self.current.items()}}
        self.assertEqual(after, self.files())
        self.cli("--apply")
        self.assertEqual(after, self.files())
        backup, = self.history.glob("*.json")
        self.assertEqual("3.1.0", json.loads(backup.read_bytes())["base"])
        self.cli("--rollback", backup.stem)
        self.assertEqual(before, self.files())

    def native_pair(self):
        self.entry.write_bytes(b"\xef\xbb\xbf# Local rules\r\nRun local checks and ask before release.")
        (self.root / MEMORY).write_bytes(
            b"---\nname: project-memory\ndescription: Team rules\n---\n\n# Local loader\n")
        return self.files()

    def test_native_pair_is_opt_in_additive_repeatable_and_reversible(self):
        child = self.root / "web"
        (child / ".git").mkdir(parents=True)
        (child / ENTRY).write_bytes(b"# Child policy\n")
        before = self.native_pair()
        self.assertIn("unknown baseline", self.cli("--apply", success=False))
        self.assertIn("DRY RUN", self.cli("--native"))
        diff = self.cli("--native", "--dry-run", "--diff")
        self.assertIn(MEMORY, diff)
        self.assertIn("docs/ai/routes.json", diff)
        self.assertEqual(before, self.files())
        self.assertFalse(self.history.exists())
        self.assertIn("native", self.cli("--native", "--apply"))
        after = self.files()
        self.assertEqual({ENTRY, MEMORY}, {k for k in after if after[k] != before.get(k)})
        for name in (ENTRY, MEMORY):
            self.assertTrue(after[name].startswith(before[name]))
            self.assertNotIn(b"<!-- AI Project OS ", after[name])
            self.assertIn(b"ai-project-os:native", after[name])
        self.assertNotIn(b"\n", after[ENTRY].replace(b"\r\n", b""))
        self.assertNotIn(b"\r", after[MEMORY])
        self.assertIn("Already referenced", bridge.bridge(self.root, "codex", apply=True))
        self.cli("--native", "--apply")
        self.cli("--apply")
        self.assertEqual(after, self.files())
        backup, = self.history.glob("*.json")
        self.assertEqual("native", json.loads(backup.read_bytes())["base"])
        self.cli("--dry-run", "--rollback", backup.stem)
        self.assertEqual(after, self.files())
        self.cli("--rollback", backup.stem)
        self.assertEqual(before, self.files())

    def test_native_language_is_consistent_and_retained_on_rerun(self):
        self.assertEqual({"zh", "en", "ja", "ru"}, set(upgrade.NATIVE_NOTES))
        for lang, notes in upgrade.NATIVE_NOTES.items():
            with self.subTest(lang=lang):
                before = self.native_pair()
                changes = upgrade.plan(self.root, None, native=True, lang=lang)
                for name, note in zip((ENTRY, MEMORY), notes, strict=True):
                    self.assertEqual(before[name], changes[name][0])
                    self.assertIn(note.encode("utf-8"), changes[name][1])
                    (self.root / name).write_bytes(changes[name][1])
                self.assertEqual({}, upgrade.plan(self.root, None))
                self.assertEqual({}, upgrade.plan(self.root, None, native=True, lang=lang))
                other = "zh" if lang != "zh" else "en"
                with self.assertRaisesRegex(ValueError, "mismatched"):
                    upgrade.plan(self.root, None, native=True, lang=other)

    def test_new_native_links_use_saved_language_only_when_creating_blocks(self):
        self.native_pair()
        project = self.root / "docs/ai/project.json"
        facts = json.loads(project.read_bytes())
        facts["record_language"] = "ru"
        project.write_text(json.dumps(facts), encoding="utf-8")
        self.cli("--native", "--apply")
        for name, note in zip((ENTRY, MEMORY), upgrade.NATIVE_NOTES["ru"], strict=True):
            self.assertIn(note.encode(), (self.root / name).read_bytes())
        facts["record_language"] = "ja"
        project.write_text(json.dumps(facts), encoding="utf-8")
        self.assertEqual({}, upgrade.plan(self.root, None, native=True))

    def test_native_explicit_language_and_missing_content(self):
        before = self.native_pair()
        self.cli("--lang", "en", "--apply", success=False)
        self.assertIn("Read ", self.cli("--lang", "en", "--native", "--diff"))
        self.assertEqual(before, self.files())
        for invalid in (b"\xef\xbb\xbf \n", b"\0", b"<!-- AI Project OS 1.0.0"):
            self.entry.write_bytes(invalid)
            self.cli("--native", "--apply", success=False)
            self.assertEqual(invalid, self.entry.read_bytes())
            self.assertFalse(self.history.exists())

    def test_native_keeps_bridge_and_later_edits_outside_its_block(self):
        self.native_pair()
        bridge.bridge(self.root, "codex", apply=True)
        original = self.entry.read_bytes()
        self.cli("--native", "--apply")
        self.assertTrue(self.entry.read_bytes().startswith(original))
        self.entry.write_bytes(self.entry.read_bytes() + b"\r\n# Another local rule\r\n")
        before = self.files()
        self.cli("--apply")
        self.cli("--native", "--apply")
        backup, = self.history.glob("*.json")
        self.assertIn("changed after upgrade", self.cli("--rollback", backup.stem, success=False))
        self.assertEqual(before, self.files())

    def test_native_partial_duplicate_or_edited_pair_fails_closed(self):
        original = self.native_pair()
        self.cli("--native", "--apply")
        skill = self.root / MEMORY
        data = skill.read_bytes()
        for broken in (original[MEMORY], data + data, data.replace(b"docs/ai/routes.json", b"other.json"),
                       data + b"\n<!-- AI Project OS 0.3.0 -->\n"):
            with self.subTest(broken=broken):
                skill.write_bytes(broken)
                before = self.files()
                self.cli("--apply", success=False)
                self.cli("--native", "--apply", success=False)
                self.assertEqual(before, self.files())
                self.assertEqual(1, len(list(self.history.glob("*.json"))))

    def test_native_refuses_template_markers_and_incompatible_flags(self):
        self.native_pair()
        (self.root / MEMORY).write_bytes(self.baseline("1.0.0", MEMORY))
        before = self.files()
        self.cli("--native", "--apply", success=False)
        self.cli("--native", "--from-version", upgrade.BASE, success=False)
        self.cli("--native", "--rollback", "a" * 64, success=False)
        self.assertEqual(before, self.files())
        self.assertFalse(self.history.exists())

    def test_nested_git_boundary_blocks_writes_and_rollback(self):
        self.native_pair()
        self.cli("--native", "--apply")
        backup, = self.history.glob("*.json")
        for folder in [self.root / ".agents/skills", self.history]:
            with self.subTest(folder=folder):
                nested = folder / ".git"
                nested.write_text("gitdir: elsewhere\n", encoding="utf-8")
                before = self.files()
                self.assertIn("nested Git", self.cli("--rollback", backup.stem, success=False))
                self.assertIn("nested Git", self.cli("--native", "--apply", success=False))
                self.assertEqual(before, self.files())
                nested.unlink()
        self.cli("--rollback", backup.stem)

    def test_each_file_uses_its_own_baseline(self):
        self.entry.write_bytes(self.baseline("0.2.0", ENTRY))
        (self.root / MEMORY).write_bytes(self.baseline("0.3.0", MEMORY))
        before = self.files()
        self.assertIn("0.2.0 + 0.3.0", self.cli("--apply"))
        backup, = self.history.glob("*.json")
        self.assertEqual("0.2.0 + 0.3.0", json.loads(backup.read_bytes())["base"])
        self.assertEqual({**before, **self.current}, self.files())
        self.cli("--rollback", backup.stem)
        self.assertEqual(before, self.files())

    def test_preserve_bridged_native_entry_and_upgrade_skill_only(self):
        self.entry.write_bytes(b"\xef\xbb\xbf# Native instructions\r\n")
        bridge.bridge(self.root, "codex", apply=True)
        (self.root / MEMORY).write_bytes(self.baseline("0.3.0", MEMORY))
        before = self.files()
        self.assertIn("preserve AGENTS.md", self.cli("--apply"))
        self.assertEqual({**before, MEMORY: self.current[MEMORY]}, self.files())
        backup, = self.history.glob("*.json")
        self.assertEqual([MEMORY], list(json.loads(backup.read_bytes())["files"]))
        self.cli("--rollback", backup.stem)
        self.assertEqual(before, self.files())
        self.entry.write_bytes(before[ENTRY].replace(b"Before project tasks", b"Rewritten"))
        self.assertIn("pointer", self.cli("--apply", success=False))
        self.assertEqual(before[MEMORY], (self.root / MEMORY).read_bytes())

    def test_diff_is_opt_in_and_only_for_preview(self):
        self.entry.write_bytes(self.baseline("0.3.0", ENTRY).replace(b"# AI collaboration", b"# Local \x1b[31m"))
        before = self.files()
        self.assertNotIn("# Local", self.cli("--dry-run"))
        diff = self.cli("--dry-run", "--diff")
        self.assertIn(r"# Local \x1b[31m", diff)
        self.assertNotIn("\x1b", diff)
        self.assertIn("-<!-- AI Project OS 0.3.0 -->", diff)
        self.assertIn(f"+<!-- AI Project OS {upgrade.TEMPLATE_VERSION} -->", diff)
        self.cli("--apply", "--diff", success=False)
        self.assertEqual(before, self.files())
        self.assertFalse(self.history.exists())
        self.cli("--apply")
        backup, = self.history.glob("*.json")
        updated = self.files()
        self.cli("--rollback", backup.stem, "--diff", success=False)
        reverse = self.cli("--rollback", backup.stem, "--dry-run", "--diff")
        self.assertIn("+<!-- AI Project OS 0.3.0 -->", reverse)
        self.assertEqual(updated, self.files())

    def test_incomplete_marker_prevents_unmarked_fallback(self):
        self.entry.write_bytes(self.entry.read_bytes() + b"\n<!-- AI Project OS 0.3.0\n")
        before = self.files()
        self.assertIn("conflicting version markers", self.cli("--apply", "--from-version", "be6078b", success=False))
        self.assertEqual(before, self.files())
        self.assertFalse(self.history.exists())

    def test_hardlinked_entry_never_copied_into_backup(self):
        (self.root.parent / "also elsewhere").hardlink_to(self.entry)
        before = self.files()
        self.assertIn("single regular file", self.cli("--apply", success=False))
        self.assertEqual(before, self.files())
        self.assertFalse(self.history.exists())

    def test_current_template_cannot_mask_conflicting_markers(self):
        # A complete copy of the incoming text must not bypass version validation.
        for version in ("9.9.9", upgrade.TEMPLATE_VERSION):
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
        nested = self.root / ".agents/.gitignore"
        nested.write_text("!local/\nlocal/upgrades/*.json\n!local/upgrades/*.json\n", encoding="utf-8")
        before = self.files()
        self.assertIn("ignored", self.cli("--apply", success=False, env=env))
        self.assertEqual(before, self.files())
        self.assertFalse(self.history.exists())
        # Only the actual JSON file is ignored, not the containing directory.
        nested.write_text("!local/\nlocal/upgrades/*.json\n", encoding="utf-8")
        self.cli("--apply", env=env)
        backup, = self.history.glob("*.json")
        subprocess.run(["git", "check-ignore", "-q", "--", backup.relative_to(self.root).as_posix()],
                       cwd=self.root, env=env, check=True)
        self.cli("--rollback", backup.stem, env=env)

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
