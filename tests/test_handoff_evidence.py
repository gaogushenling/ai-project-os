from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class HandoffEvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "project"
        self.logs = self.root / "docs/ai/logs"
        self.logs.mkdir(parents=True)
        self.log = self.logs / f"{dt.date.today()}.md"
        self.cart = self.root / "cart.py"
        self.cart.write_bytes(b"price = 2\n")
        (self.root / "test_cart.py").write_bytes(b"assert True\n")

    def cli(self, script, *args, code=0):
        process = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / script), "--target", str(self.root), *args],
            capture_output=True, cwd=self.root,
        )
        self.assertEqual(code, process.returncode, process.stderr + process.stdout)
        self.assertNotIn(b"Traceback", process.stderr)
        if code != 2:
            return json.loads(process.stdout)

    def record(self, result="passed", task="CART-7", summary="总价已调整", file="cart.py",
               check="python -B test_cart.py", code=0):
        return self.cli("handoff.py", "--task", task, "--summary", summary, "--file", file,
                        "--file", "test_cart.py", "--result", result, "--check", check,
                        "--next", "复核订单", code=code)

    def resume(self, *args, code=0):
        return self.cli("find_handoffs.py", "--task", "CART-7", *args, code=code)

    def git(self, *args):
        result = subprocess.run(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.org",
             "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
            cwd=self.root, capture_output=True, check=True,
            env={k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")},
        )
        return result.stdout.decode().strip()

    def test_tracks_content_across_commits_local_edits_deletions_and_restores(self):
        self.git("init", "-q")
        self.git("add", "cart.py", "test_cart.py")
        self.git("commit", "-qm", "base")
        entry = self.record()
        ev = entry["evidence"]
        self.assertEqual(self.git("rev-parse", "HEAD"), ev["revision"])
        self.assertEqual("reported", ev["source"])
        self.assertEqual("unchanged", ev["status"])
        self.assertEqual("复核订单", ev["next"])
        self.assertEqual(["cart.py", "test_cart.py"], list(ev["files"]))
        self.assertRegex(ev["files"]["cart.py"], "^[0-9a-f]{64}$")
        self.git("add", "docs")
        self.git("commit", "-qm", "log only")
        self.assertEqual([entry], self.resume("--require-current"))
        original = self.log.read_bytes()
        self.cart.write_bytes(b"price = 3\n")
        for committed in (False, True):
            if committed:
                self.git("commit", "-qam", "new price")
            evidence = self.resume("--require-current", code=1)[0]["evidence"]
            self.assertEqual("changed", evidence["status"])
            self.assertEqual(["cart.py"], evidence["changed_files"])
        self.cart.unlink()
        self.assertEqual(["cart.py"], self.resume()[0]["evidence"]["changed_files"])
        self.cart.write_bytes(b"price = 2\n")
        self.assertEqual([entry], self.resume("--require-current"))
        self.assertEqual(original, self.log.read_bytes())

    def test_persists_claims_only_and_preserves_bom_crlf_and_legacy_shape(self):
        initial = b"\xef\xbb\xbf# log\r\n- [handoff:CART-7] old"
        self.log.write_bytes(initial)
        self.resume("--require-current", code=1)
        cmd = 'python -c "open(\'ran\', \'w\')"'
        record = self.record(check=cmd)
        self.assertFalse((self.root / "ran").exists())
        self.assertTrue(self.log.read_bytes().startswith(initial + b"\r\n"))
        self.assertTrue(self.log.read_bytes().endswith(b"\r\n"))
        self.assertNotIn(b"price = 2", self.log.read_bytes())
        self.assertNotIn(str(self.root), self.log.read_text(encoding="utf-8"))
        self.assertEqual(3, record["line"])
        self.assertEqual(cmd, record["evidence"]["check"])
        self.assertIsNone(record["evidence"]["revision"])
        self.assertEqual([record, {"path": record["path"], "line": 2, "summary": "old"}],
                         self.resume("--require-current"))

    def test_exact_task_and_only_latest_passed_counts(self):
        self.resume("--require-current", code=1)
        self.record()
        self.record(task="CART-70")
        for result in ("failed", "pending"):
            self.record(result)
            rows = self.resume("--require-current", code=1)
            self.assertEqual(result, rows[0]["evidence"]["result"])
            self.assertEqual("unchanged", rows[0]["evidence"]["status"])
        self.assertEqual(3, len(rows))
        final = self.record(summary="rechecked")
        self.assertEqual([final], self.resume("--limit", "1", "--require-current"))
        with self.log.open("ab") as stream:
            stream.write(b"- [handoff:CART-7] deferred\n")
        self.resume("--require-current", code=1)

    def test_rejects_unsafe_paths_text_and_overlong_input_before_writing(self):
        (self.root / ".env").write_bytes(b"local")
        (self.root.parent / "outside").write_bytes(b"out")
        for file in ("../outside", "..\\outside", str(self.cart), "C:/windows/a", ".git/config",
                     ".env", "cart.py:ads", "test_cart.py", "missing"):
            with self.subTest(file=file):
                self.record(file=file, code=2)
        for kwargs in ({"summary": "a\n- [handoff:CART-7] done"}, {"task": "x] fake"},
                       {"summary": "x" * 9000}, {"check": "cmd --token abcdef0123456789"},
                       {"check": "GITHUB_TOKEN=demo-credential-123 python check.py"},
                       {"summary": "password=demo-pass-123"}, {"summary": "see /home/me/private"},
                       {"summary": "see C:\\Users\\me\\private"}, {"summary": "a\u2028b"}):
            with self.subTest(case=list(kwargs)):
                self.record(code=2, **kwargs)
        self.assertEqual([], list(self.logs.iterdir()))

    def test_refuses_linked_file_and_log_and_does_not_follow_replaced_input(self):
        self.record()
        self.cart.unlink()
        try:
            os.link(self.root / "test_cart.py", self.cart)
        except OSError as exc:
            self.skipTest(str(exc))
        original = self.log.read_bytes()
        self.assertEqual("unavailable", self.resume("--require-current", code=1)[0]["evidence"]["status"])
        self.record(code=2)
        self.assertEqual(original, self.log.read_bytes())
        self.cart.unlink()
        self.cart.write_bytes(b"price = 2\n")
        os.link(self.log, self.root / "copy")
        self.record(code=2)
        self.assertEqual(original, self.log.read_bytes())

    def test_forged_and_truncated_evidence_never_pass(self):
        self.record()
        initial = self.log.read_text(encoding="utf-8")
        for broken in (initial.replace("cart.py", "../evil"), initial[:-6]):
            self.log.write_text(broken, encoding="utf-8")
            self.assertEqual("unavailable", self.resume("--require-current", code=1)[0]["evidence"]["status"])

    def test_no_silent_append_to_an_unclosed_fence_or_non_utf8_log(self):
        for initial in (b"~~~text\nexample\n", b"\xff"):
            self.log.write_bytes(initial)
            self.record(code=2)
            self.assertEqual(initial, self.log.read_bytes())

    def test_aios_round_trip_unicode_and_portable_paths(self):
        (self.root / "src").mkdir()
        name = "src/结算.py"
        (self.root / name).write_bytes(b"total = 2")
        summary = "修复 [CART-7] <详情>"
        def aios(command, *args):
            result = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS / "aios.py"), command, "--target", str(self.root),
                 "--task", "任务-1", *args], cwd=self.root.parent, capture_output=True, check=True,
            )
            return json.loads(result.stdout)
        saved = aios("handoff", "--summary", summary, "--file", "src\\结算.py", "--result", "passed",
                     "--check", "python -B test_cart.py")
        self.assertEqual([name], list(saved["evidence"]["files"]))
        self.assertEqual(summary, saved["summary"])
        self.assertEqual([saved], aios("resume", "--require-current"))
        self.assertNotIn("<详情>", self.log.read_text(encoding="utf-8"))
        (self.root / name).unlink()
        (self.root / name).mkdir()
        self.assertEqual([name], aios("resume")[0]["evidence"]["unavailable_files"])

    def test_rejects_symlink_parent_before_recording_or_replaying(self):
        outside = self.root.parent / "outside"
        outside.mkdir()
        (outside / "cart.py").write_bytes(self.cart.read_bytes())
        child = self.root / "src"
        child.mkdir()
        file = child / "cart.py"
        file.write_bytes(self.cart.read_bytes())
        self.record(file="src/cart.py")
        original = self.log.read_bytes()
        file.unlink()
        child.rmdir()
        if os.name == "nt":
            import _winapi
            try:
                _winapi.CreateJunction(str(outside), str(child))
            except PermissionError as exc:
                self.skipTest(str(exc))
        else:
            child.symlink_to(outside, target_is_directory=True)
        self.assertEqual("unavailable", self.resume("--require-current", code=1)[0]["evidence"]["status"])
        self.record(file="src/cart.py", code=2)
        self.assertEqual(original, self.log.read_bytes())

    def test_invalid_latest_entry_never_reuses_a_previous_pass(self):
        self.record()
        good = self.log.read_bytes()
        self.record(result="failed")
        failed = self.log.read_bytes()[len(good):]
        marker = b"- [handoff:CART-7]"
        for broken in (marker, marker + b" ", marker[:-1], marker + b"\t", failed[:-12],
                       b"  " + failed, failed.replace(marker + b" ", marker + b"\t"),
                       b"  " + good, good.replace(marker + b" ", marker + b"\t")):
            with self.subTest(prefix=broken[:30]):
                self.log.write_bytes(good + broken)
                rows = self.resume("--require-current", "--limit", "1", code=1)
                self.assertEqual(2, rows[0]["line"])
                self.assertEqual("unavailable", rows[0]["evidence"]["status"])

    def test_spacing_damage_blocks_previous_pass_without_matching_other_task_ids(self):
        self.record()
        good = self.log.read_bytes()
        self.record(result="failed")
        failed = self.log.read_bytes()[len(good):]
        for marker in (b"[handoff: CART-7]", b"[ handoff :\tCART-7 ]", b"[handoff:CART-7 ]"):
            with self.subTest(marker=marker):
                self.log.write_bytes(good + failed.replace(b"[handoff:CART-7]", marker))
                row = self.resume("--require-current", "--limit", "1", code=1)[0]
                self.assertEqual("unavailable", row["evidence"]["status"])
                self.assertEqual(2, row["line"])
        self.log.write_bytes(good + failed.replace(b"[handoff:CART-7]", b"[handoff: CART-70]"))
        self.assertEqual(1, self.resume("--require-current")[0]["line"])

    def test_read_limit_counts_full_utf8_record_without_crlf(self):
        self.record(summary="合计")
        line = self.log.read_bytes().rstrip(b"\r\n")
        at_limit = line.replace("合计".encode(), "合计".encode() + b"x" * (8192 - len(line)))
        self.log.write_bytes(at_limit + b"\r\n")
        self.assertEqual("unchanged", self.resume("--require-current")[0]["evidence"]["status"])
        self.log.write_bytes(at_limit + b"\r\n" + at_limit.replace(b"xxx", b"xxxx", 1) + b"\r\n")
        row = self.resume("--require-current", code=1)[0]
        self.assertEqual("unavailable", row["evidence"]["status"])
        self.assertEqual(2, row["line"])

    def test_conflicted_log_cannot_supply_or_accept_evidence(self):
        self.record()
        good = self.log.read_bytes()
        failed = good.replace(b'"passed"', b'"failed"')
        conflict = b"<<<<<<< HEAD\n" + failed + b"=======\n" + good + b">>>>>>> incoming\n"
        self.log.write_bytes(conflict)
        self.resume("--require-current", code=2)
        self.record(code=2)
        self.assertEqual(conflict, self.log.read_bytes())
        example = b"Example\n=======\nText mentions <<<<<<< HEAD\n~~~text\n" + conflict + b"~~~\n"
        self.log.write_bytes(good + example)
        self.assertEqual(1, self.resume("--require-current")[0]["line"])
        self.record(result="failed")
        self.assertEqual("failed", self.resume("--require-current", code=1)[0]["evidence"]["result"])

    def test_noncanonical_log_cannot_hide_a_newer_failure_on_any_platform(self):
        self.record()
        yesterday = self.logs / f"{dt.date.today() - dt.timedelta(days=1)}.md"
        self.log.rename(yesterday)
        wrong = self.log.with_suffix(".MD")
        wrong.write_bytes(yesterday.read_bytes().replace(b'"passed"', b'"failed"'))
        self.resume("--require-current", "--limit", "1", code=2)
        before = wrong.read_bytes()
        self.record(code=2)
        self.assertEqual(before, wrong.read_bytes())
        wrong.write_bytes(b"- [handoff:CART-70] unrelated\n")
        self.assertEqual("unchanged", self.resume("--require-current")[0]["evidence"]["status"])

    def test_future_entries_never_prove_current_state(self):
        self.record()
        tomorrow = self.logs / f"{dt.date.today() + dt.timedelta(days=1)}.md"
        tomorrow.write_bytes(self.log.read_bytes())
        self.record(result="failed")
        rows = self.resume("--require-current", code=1)
        self.assertEqual("unavailable", rows[0]["evidence"]["status"])
        self.assertEqual("failed", rows[1]["evidence"]["result"])
        tomorrow.write_bytes(b"- [handoff:CART-70] unrelated\n")
        self.assertEqual("failed", self.resume("--require-current", code=1)[0]["evidence"]["result"])

    def test_linked_log_cannot_hide_newer_entries_or_receive_appends(self):
        self.record()
        yesterday = self.logs / f"{dt.date.today() - dt.timedelta(days=1)}.md"
        self.log.rename(yesterday)
        victim = self.root.parent / "outside.md"
        victim.write_text("- [handoff:CART-7] deferred\n", encoding="utf-8")
        try:
            if os.name == "nt":
                os.link(victim, self.log)
            else:
                self.log.symlink_to(victim)
        except OSError as exc:
            self.skipTest(str(exc))
        self.resume("--require-current", code=2)
        self.record(code=2)
        self.assertEqual("- [handoff:CART-7] deferred\n", victim.read_text(encoding="utf-8"))

    def test_unclosed_fence_cannot_hide_a_later_failed_check(self):
        self.record()
        with self.log.open("ab") as stream:
            stream.write(b"~~~text\n- [handoff:CART-7] failed\n")
        self.assertEqual("unavailable", self.resume("--require-current", code=1)[0]["evidence"]["status"])
        with self.log.open("ab") as stream:
            stream.write(b"~~~\n")
        self.assertEqual("unchanged", self.resume("--require-current")[0]["evidence"]["status"])
