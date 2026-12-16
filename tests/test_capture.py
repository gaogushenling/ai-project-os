"""End-to-end checks against disposable repositories. No network, inherited Git overrides or shared logs."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import capture
import first_attempts
import observations


class CaptureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / capture.LEDGER
        self.lock = self.root / capture.LOCK
        self.marker = self.root / "executed"
        self.git("init", "-q")
        (self.root / ".gitignore").write_text("/.agents/local/\n", encoding="utf-8")
        self.git("add", ".gitignore")
        self.git("commit", "-qm", "base")

    def git(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        subprocess.run(["git", "-c", "user.name=Tester", "-c", "user.email=test@example.invalid",
                        "-c", "commit.gpgSign=false", "-c", "core.hooksPath=.test-hooks", *args],
                       env=env, cwd=self.root, check=True, capture_output=True)

    def cli(self, *args, code=0, cwd=None):
        proc = subprocess.run(
            [sys.executable, "-B", ROOT / "scripts/capture.py", "--target", cwd or self.root, *args],
            capture_output=True, timeout=25, env={**os.environ, "GIT_DIR": "not-the-real-repo"})
        output = proc.stdout + proc.stderr
        self.assertEqual(code, proc.returncode, output)
        for private in (b"never_print", b"Traceback", str(self.root).encode(), b"ghp_"):
            self.assertNotIn(private, output)
        self.assertEqual(proc.stderr, b"")
        return json.loads(proc.stdout)

    def check(self, *args, script="pass", code=0, task="T", name="native"):
        return self.cli("--task", task, "--check", name, *args, "--", sys.executable, "-B", "-c", script, code=code)

    def test_defaults_cannot_run_and_runs_cannot_write_implicitly(self):
        marker = "open('executed','a').close()"
        self.assertEqual("preview", self.check(script=marker)["status"])
        for args in (("--apply",), ("--formal", "--run"), ("--export", "--run"),
                     ("--run", "--timeout", "0"), ("--run", "--bind", "abc"),
                     ("--run", "--check", "ghp_" + "A" * 30)):
            self.assertEqual("blocked", self.check(*args, script=marker, code=2)["status"])
        self.cli("--task", "T", "--check", "X", "--run", sys.executable, "-c", marker, code=2)
        self.assertFalse(self.marker.exists())
        run = self.check("--run", script="import os; assert not os.getenv('GIT_DIR')")
        self.assertEqual("ran", run["status"])
        self.assertEqual([], capture.load(self.root))
        self.assertFalse(self.path.parent.exists())

    def test_export_keeps_failed_first_attempt_and_excludes_other_checks(self):
        plain = self.check("--run", "--apply")["record"]
        self.assertFalse(plain["formal"])
        formal = ("--formal", "--run", "--apply")
        first = self.check(*formal, "--bind", "b" * 64, code=1, script=(
            "import sys; sys.stderr.buffer.write(b'never_print'*100000); sys.exit(7)"
        ))["record"]
        self.assertEqual(("failed", 7, 1), (first["result"], first["exit_code"], first["attempt"]))
        self.assertEqual("b" * 64, first["bind"])
        self.assertEqual(hashlib.sha256(b"never_print" * 100000).hexdigest(), first["output_sha256"])
        self.assertTrue(first["at"].endswith("Z"))
        self.assertEqual(plain["evidence"], first["previous"])
        self.assertFalse(first["dirty"] or first["end_dirty"])
        original = self.path.read_bytes()
        self.assertNotIn(b"never_print", original)
        # A new check name, or an opaque alias spelling the same task, cannot restart round 1.
        second = self.check(*formal, task=observations.task_key("T"), name="review")["record"]
        self.assertEqual((2, "passed"), (second["attempt"], second["result"]))
        self.assertTrue(self.path.read_bytes().startswith(original))
        self.assertFalse(self.lock.exists())
        rows = self.cli("--export")
        self.assertEqual(2, len(rows))
        self.assertEqual("failed", first_attempts.convert(rows)["observations"][0]["acceptance"]["result"])
        summary = self.cli("--summary")
        self.assertEqual((3, 1, 2), (summary["checks"], summary["ordinary"], summary["formal"]))
        self.assertEqual(1, summary["first_verdict_coverage"]["rate"])
        self.assertEqual(0, summary["first_pass"]["rate"])

    def test_modified_inputs_and_dirty_retries_cannot_pass_formal_acceptance(self):
        options = ("--run", "--apply", "--formal")
        changed = self.check(*options, script="open('executed','a').close()", code=1)["record"]
        dirty = self.check(*options, code=1)["record"]
        self.assertFalse(changed["dirty"])
        self.assertTrue(changed["end_dirty"] and dirty["dirty"] and dirty["end_dirty"])
        self.assertEqual(["pending", "pending"], [changed["result"], dirty["result"]])
        self.assertEqual("pending", capture.result({**changed, "end_dirty": False, "end_head": "0" * 40}))
        summary = self.cli("--summary")
        self.assertEqual(0, summary["first_verdict_coverage"]["rate"])
        self.assertIsNone(summary["first_pass"]["rate"])

    def test_failed_launch_and_implicit_shell_do_not_create_a_false_pass(self):
        for name in ("never_print_missing", "never_print_script.cmd"):
            self.cli("--task", "T", "--check", "unit", "--run", "--apply", "--", name, code=2)
        self.assertFalse(self.lock.exists() or self.path.exists())
        args = ["--task", "T", "--check", "unit", "--run", "--", sys.executable, "-B", "-c",
                "import sys; assert sys.argv[1] == 'never_print & $x'", "never_print & $x"]
        self.assertEqual("passed", self.cli(*args)["record"]["result"])

    def test_direct_timeout_is_recorded_without_claiming_success(self):
        report = self.check("--run", "--apply", "--timeout", "1", code=1, script="import time; time.sleep(30)")
        row = report["record"]
        self.assertTrue(row["timed_out"])
        self.assertEqual("pending", row["result"])
        self.assertEqual([row], capture.load(self.root))

    def test_lock_unignored_tracked_and_invalid_history_stop_before_execution(self):
        def blocked():
            self.check("--run", "--apply", script="open('executed','a').close()", code=2)
            self.assertFalse(self.marker.exists())

        self.path.parent.mkdir(parents=True)
        self.lock.write_bytes(b"busy")
        blocked()
        self.assertEqual(b"busy", self.lock.read_bytes())
        self.lock.unlink()
        self.path.write_bytes(b"partial")
        blocked()
        self.assertEqual(b"partial", self.path.read_bytes())
        self.path.unlink()
        (self.root / ".gitignore").write_text("/.agents/local/checks.jsonl\n", encoding="utf-8")
        blocked()
        (self.root / ".gitignore").write_text("/.agents/local/\n", encoding="utf-8")
        self.path.write_bytes(b"tracked\n")
        self.git("add", "-f", "--", capture.LEDGER)
        self.assertEqual("ignored-journal-required", self.cli("--summary", code=2)["code"])
        blocked()

    def test_reject_ancestor_git_root_and_nested_repository(self):
        child = self.root / "child"
        child.mkdir()
        self.cli("--summary", code=2, cwd=child)
        self.path.parent.mkdir(parents=True)
        self.git("init", "-q", ".agents")
        self.check("--run", "--apply", code=2)
        self.assertFalse(self.path.exists())

    def test_hardlink_outside_ledger_and_concurrent_edit_are_never_overwritten(self):
        self.path.parent.mkdir(parents=True)
        self.marker.write_bytes(b"keep")
        try:
            os.link(self.marker, self.path)
        except OSError:
            # Some test sandboxes deny hard link creation. Exercise the same
            # metadata check with a regular file reporting two directory entries.
            self.path.write_bytes(b"keep")
            original = Path.lstat

            def linked(path):
                info = original(path)
                if path == self.path:
                    return SimpleNamespace(st_mode=info.st_mode, st_nlink=2)
                return info

            with patch.object(Path, "lstat", linked), self.assertRaisesRegex(ValueError, "regular file"):
                capture.destination(self.root)
        else:
            self.assertGreater(self.path.stat().st_nlink, 1)
            with self.assertRaisesRegex(ValueError, "regular file"):
                capture.destination(self.root)
        self.assertEqual(b"keep", self.marker.read_bytes())
        self.path.unlink()
        with self.assertRaisesRegex(capture.CaptureError, "concurrent-change"):
            with capture.writer(self.root) as (_, stream):
                stream.write(b"rejected")
                self.path.write_bytes(b"other writer\n")
        self.assertEqual(b"other writer\n", self.path.read_bytes())
        self.assertFalse(self.lock.exists())

    def test_tampered_metadata_restarts_duplicates_and_broken_chains_are_rejected(self):
        first = self.check("--run", "--apply")["record"]
        second = self.check("--run", "--apply")["record"]
        capture.validate([first, second], first["repo"])
        for patch_data in ({"attempt": 1}, {"previous": None}, {"result": "failed"},
                           {"at": first["at"]}, {"output_sha256": None},
                           {"formal": True}, {"exit_code": True}, {"output_sha256": ""}):
            bad = {**second, **patch_data}
            bad["evidence"] = capture.evidence(bad)
            with self.assertRaises(ValueError):
                capture.validate([first, bad], first["repo"])
        for rows in ([first, first], [second], [{**first, "duration_ms": first["duration_ms"] + 1}]):
            with self.assertRaises(ValueError):
                capture.validate(rows, first["repo"])
        with patch.object(observations, "MAX_BYTES", 1), self.assertRaises(ValueError):
            capture.load(self.root)


if __name__ == "__main__":
    unittest.main()
