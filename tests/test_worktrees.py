"""Exercise real Git histories in temporary ordinary clones, without registering worktrees."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import worktrees


@unittest.skipUnless(shutil.which("git"), "Git required")
class WorktreeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "sample one"
        self.root.mkdir()
        self.other = self.root.with_name("示例 two")
        self.git(self.root, "init", "-qb", "main")
        self.write(self.root, "共同.txt", "first")
        self.commit(self.root)
        self.base = self.git(self.root, "rev-parse", "HEAD")

    @staticmethod
    def git(folder, *args):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        return subprocess.run(
            ["git", "-c", "core.hooksPath=disabled-hooks", "-c", "user.name=Tester",
             "-c", "user.email=test@example.org", "-c", "commit.gpgSign=false", *args],
            cwd=folder, env=env, check=True, capture_output=True,
        ).stdout.strip().decode()

    @staticmethod
    def write(folder, name, data):
        (folder / name).write_text(data, encoding="utf-8")

    def commit(self, folder):
        self.git(folder, "add", "-A")
        self.git(folder, "commit", "-qm", "sample")

    def clone(self):
        shutil.copytree(self.root, self.other)
        self.git(self.other, "checkout", "-qb", "feature")

    def compare(self, base=None):
        shutil.copytree(self.other / ".git/objects", self.root / ".git/objects", dirs_exist_ok=True,
                        copy_function=lambda src, dst: dst if Path(dst).exists() else shutil.copy2(src, dst))
        inventory = [(self.root, self.git(self.root, "rev-parse", "HEAD"), "main"),
                     (self.other, self.git(self.other, "rev-parse", "HEAD"), "feature")]
        with patch.object(worktrees, "_inventory", return_value=inventory):
            return worktrees.inspect_worktrees(self.root, base)

    def test_real_deltas_and_dirty_paths(self):
        self.clone()
        for folder, content in ((self.root, "a"), (self.other, "b")):
            self.write(folder, "共同.txt", content)
            self.commit(folder)
        self.write(self.root, "A test.txt", "staged")
        self.git(self.root, "add", "A test.txt")
        self.write(self.root, "A test.txt", "edited")
        self.write(self.other, "a Test.txt", "untracked")
        report = self.compare()
        self.assertEqual("review", report["status"])
        self.assertEqual(self.base, report["comparisons"][0]["base"])
        files = {item["file"]: item for item in report["conflicts"]}
        self.assertEqual({"共同.txt", "A test.txt"}, set(files))
        self.assertEqual({"w1": ["committed"], "w2": ["committed"]}, files["共同.txt"]["sources"])
        self.assertEqual({"w1": ["staged", "unstaged"], "w2": ["untracked"]}, files["A test.txt"]["sources"])
        self.assertEqual("a Test.txt", files["A test.txt"]["paths"]["w2"])
        self.assertIn("a Test.txt", worktrees.markdown(report, "zh"))
        self.assertNotIn(str(self.root), str(report))

    def test_shared_history_excluded_and_explicit_base_is_respected(self):
        self.write(self.root, "共同.txt", "shared")
        self.commit(self.root)
        self.clone()
        self.write(self.other, "共同.txt", "local")
        self.assertEqual("no_overlap", self.compare()["status"])
        self.assertEqual("review", self.compare(self.base)["status"])
        self.assertEqual("incomplete", self.compare("--help")["status"])

    def test_git_inventory_and_detached_head_are_read_only(self):
        self.git(self.root, "checkout", "-q", "--detach")
        self.write(self.root, "改动.txt", "private-marker")
        index = self.root / ".git/index"
        before = index.read_bytes(), index.stat().st_mtime_ns
        with patch.dict(os.environ, {"GIT_DIR": str(self.other)}):
            report = worktrees.inspect_worktrees(self.root)
        self.assertEqual("single", report["status"])
        self.assertIsNone(report["worktrees"][0]["branch"])
        self.assertEqual(["改动.txt"], report["worktrees"][0]["untracked"])
        self.assertNotIn("private-marker", str(report))
        self.assertEqual(before, (index.read_bytes(), index.stat().st_mtime_ns))
        for lang in ("zh", "en", "ja", "ru"):
            self.assertIn("w1", worktrees.markdown(report, lang))

    def test_unrelated_and_missing_roots_not_inspected(self):
        self.clone()
        raw = b"".join(b"worktree " + path.as_posix().encode() + b"\0HEAD " + self.base.encode() +
                       b"\0detached\0\0" for path in (self.root, self.other, self.root / "missing"))
        real_git = worktrees.git

        def fake_git(folder, *args, **kwargs):
            self.assertEqual(self.root, folder)
            return raw if "worktree" in args else real_git(folder, *args, **kwargs)

        with patch.object(worktrees, "git", side_effect=fake_git):
            report = worktrees.inspect_worktrees(self.root)
        self.assertEqual("incomplete", report["status"])
        self.assertEqual(2, len(report["issues"]))
        self.assertNotIn(str(self.other), str(report))
        self.assertEqual("incomplete", worktrees.inspect_worktrees(self.root.parent)["status"])

    def test_filter_and_fsmonitor_never_run(self):
        self.write(self.root, ".gitattributes", "*.txt filter=probe\n")
        self.git(self.root, "config", "filter.probe.clean", "echo bad > ran; cat")
        self.git(self.root, "config", "core.fsmonitor", "echo bad > ran")
        self.write(self.root, "共同.txt", "force refresh")
        report = worktrees.inspect_worktrees(self.root)
        self.assertEqual("incomplete", report["status"])
        self.assertIn("filter", json.dumps(report["issues"]))
        self.assertFalse((self.root / "ran").exists())

    def test_hidden_index_entries_do_not_prove_cleanliness(self):
        self.git(self.root, "update-index", "--assume-unchanged", "共同.txt")
        self.write(self.root, "共同.txt", "local change")
        report = worktrees.inspect_worktrees(self.root)
        self.assertEqual("incomplete", report["status"])
        self.assertEqual("hidden-index-entries", report["issues"][0]["reason"])

    def test_linked_registration_requires_both_pointers(self):
        common = self.root / ".git"
        admin = common / "worktrees" / "sample"
        marker = self.other / ".git"
        pointers = {marker: "gitdir: " + admin.as_posix(), admin / "commondir": "../..",
                    admin / "gitdir": marker.as_posix()}
        with patch.object(worktrees, "_local", return_value=True), \
             patch.object(worktrees, "regular", return_value=False), \
             patch.object(worktrees, "_pointer", side_effect=pointers.__getitem__):
            self.assertEqual(common, worktrees._common_dir(self.other, common))
            pointers[admin / "gitdir"] = (self.root / ".git").as_posix()
            with self.assertRaises(ValueError):
                worktrees._common_dir(self.other, common)
