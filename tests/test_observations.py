"""Local observations must never mix tasks, count a meter twice or write shared files."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import observations as obs


def event(key="private-run", **fields):
    return {"v": 1, "id": key, "task": "private-item", "date": "2026-01-01",
            "kind": "observed", "evidence": "a" * 64, "failures": [], **fields}


def encoded(row):
    return json.dumps(row).encode()


class ObservationDataTests(unittest.TestCase):
    def test_utf8_bom_and_order_preserved_with_no_first_attempt(self):
        rows = [
            event("last", date="2026-03-31", failures=["wrong-tool"],
                  acceptance={"attempt": 3, "result": "failed"}),
            event("start", date="2026-01-02", acceptance={"attempt": 2, "result": "pending"},
                  usage={"id": "meter.1", "tokens": 1500, "source": "client"}),
            event("end", date="2026-01-02", kind="replay", acceptance={"attempt": 2, "result": "passed"},
                  resume={"expected": "closed", "actual": "pending"},
                  usage={"id": "meter.2", "source": "provider", "tokens": 0,
                         "cost_micros": 0, "currency": "USD"}),
            event("alt", kind="demo", usage={"id": "meter.3", "tokens": 20, "source": "goal"}),
        ]
        data = b"\xef\xbb\xbf" + b"\r\n".join(map(encoded, rows))
        self.assertEqual(rows, obs.parse_lines(data))
        self.assertEqual(rows, obs.validate_rows(rows))
        self.assertEqual([], obs.parse_lines(b""))

    def test_reject_partial_batches_duplicates_and_malformed_json(self):
        one = encoded(event())
        for bad in (b"{", b"\xff", b"\n", b"[]", b"null", b"[" * 1500,
                    one.replace(b'"v": 1', b'"v": 1, "v": 1'),
                    one.replace(b'[]', b'[NaN]'), one + b" " * obs.MAX_RECORD):
            with self.assertRaises(ValueError):
                obs.parse_lines(encoded(event("first")) + b"\n" + bad)
        with patch.object(obs, "MAX_BYTES", len(one) - 1), self.assertRaises(ValueError):
            obs.parse_lines(one)

    def test_empty_incomplete_and_mistyped_fields_are_invalid(self):
        for row in (
            None, {k: v for k, v in event().items() if k != "failures"},
            event(v=True), event(v=2), event(kind="generated"), event(command="private-body"),
            event(evidence="A" * 64), event(evidence="f" * 63), event(date="2026-02-29"),
            event(date="20260101"), event(task="../escape"), event("b" * 81),
            event(resume={"expected": "closed", "actual": "bad value"}),
            event(resume={"expected": "yes"}), event(failures=None), event(failures=["x", "x"]),
            event(failures=[[]]), event(failures=["ghp_" + "K" * 24]),
            event(acceptance={"attempt": 0, "result": "passed"}),
            event(acceptance={"attempt": True, "result": "passed"}),
            event(acceptance={"attempt": 1, "result": "maybe"}),
            event(acceptance={"attempt": 1, "result": "pending", "detail": "private-body"}),
        ):
            with self.subTest(row=row), self.assertRaises(ValueError):
                obs.validate_rows([row])

    def test_usage_requires_real_source_and_complete_money_units(self):
        base = dict(id="meter", source="provider", tokens=1)
        for patch_data in (
            {"tokens": True}, {"tokens": -1}, {"tokens": 1.0}, {"tokens": 2**53},
            {"source": "estimate"}, {"source": []}, {"id": ""}, {"cost_micros": 1}, {"currency": "USD"},
            {"cost_micros": False, "currency": "USD"}, {"cost_micros": 1, "currency": "usd"},
            {"cost_micros": 0.2, "currency": "USD"}, {"note": "private-text"},
        ):
            with self.subTest(fields=patch_data), self.assertRaises(ValueError):
                obs.validate_rows([event(usage={**base, **patch_data})])

    def test_ids_and_meters_are_global_but_attempts_belong_to_one_kind_and_task(self):
        attempt = {"attempt": 1, "result": "passed"}
        usage = {"id": "meter", "source": "goal", "tokens": 40}
        row = event(acceptance=attempt, usage=usage)
        for other in (event(kind="demo"), event("y", acceptance=attempt),
                      event("z", task="other", kind="demo", usage=usage)):
            with self.assertRaises(ValueError):
                obs.validate_rows([row, other])
        valid = [row, event("y", task="other", acceptance=attempt), event("z", kind="demo", acceptance=attempt)]
        self.assertEqual(valid, obs.validate_rows(valid))


class LocalLedgerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.ledger = self.root / obs.LEDGER
        self.lock = self.root / obs.LOCK

    def repository(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root / ".gitignore").write_text("/.agents/local/\n", encoding="utf-8")

    def cli(self, data, *options, code=0, env=None):
        process = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/aios.py"), "observe",
                                  "--target", self.root, *options], env=env, input=data, capture_output=True)
        self.assertEqual(code, process.returncode, process.stderr + process.stdout)
        for private in (b"private-", b"Traceback", b"a" * 64):
            self.assertNotIn(private, process.stdout + process.stderr)
        return json.loads(process.stdout)

    def test_preview_and_missing_history_are_read_only(self):
        self.assertEqual([], obs.load(self.root))
        self.assertEqual({"status": "preview", "count": 1}, self.cli(encoded(event())))
        self.assertEqual([], list(self.root.iterdir()))
        self.assertEqual("blocked", self.cli(encoded(event()), "--apply", code=1)["status"])
        self.assertFalse(self.ledger.parent.exists())

    def test_cli_preserves_history_and_rejects_repeat_or_extra_lines(self):
        self.repository()
        first = b"\xef\xbb\xbf" + encoded(event())
        self.ledger.parent.mkdir(parents=True)
        self.ledger.write_bytes(first)
        second = encoded(event("second"))
        passed = self.cli(second + b"\r\n", "--apply", env={**os.environ, "GIT_DIR": "invalid"})
        self.assertEqual({"status": "applied", "count": 2}, passed)
        self.assertEqual([event(), event("second")], obs.load(self.root))
        saved = self.ledger.read_bytes()
        self.assertTrue(saved.startswith(first + b"\n"))
        for bad in (second, b"", b"private-content", encoded(event("new")) + b"\n" + second):
            self.assertEqual("blocked", self.cli(bad, "--apply", code=1)["status"])
            self.assertEqual(saved, self.ledger.read_bytes())
        self.assertFalse(self.lock.exists())

    def test_tracked_path_or_unignored_staging_file_is_blocked(self):
        self.repository()
        rules = self.root / ".gitignore"
        rules.write_text("/.agents/local/observations.jsonl\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            obs.observe(self.root, event(), apply=True)
        self.assertFalse(self.ledger.exists())
        rules.write_text("/.agents/local/\n", encoding="utf-8")
        self.ledger.parent.mkdir(parents=True, exist_ok=True)
        self.ledger.write_bytes(encoded(event()))
        subprocess.run(["git", "add", "-f", "--", obs.LEDGER], cwd=self.root, check=True)
        with self.assertRaises(ValueError):
            obs.observe(self.root, event("second"), apply=True)
        self.assertEqual(encoded(event()), self.ledger.read_bytes())

    def test_existing_lock_bad_history_and_concurrent_change_remain_untouched(self):
        self.repository()
        self.ledger.parent.mkdir(parents=True)
        self.lock.write_bytes(b"private-work")
        with self.assertRaisesRegex(ValueError, "writer-lock-exists"):
            obs.observe(self.root, event(), apply=True)
        self.assertEqual(b"private-work", self.lock.read_bytes())
        self.lock.unlink()
        self.ledger.write_bytes(b"private-content")
        self.cli(encoded(event()), "--apply", code=1)
        self.assertEqual(b"private-content", self.ledger.read_bytes())
        self.ledger.write_bytes(encoded(event()))
        changed = encoded(event("raced"))
        with patch.object(obs.os, "fsync", side_effect=lambda _: self.ledger.write_bytes(changed)):
            with self.assertRaisesRegex(ValueError, "concurrent-change"):
                obs.observe(self.root, event("second"), apply=True)
        self.assertEqual(changed, self.ledger.read_bytes())
        self.assertFalse(self.lock.exists())

    def test_failed_publication_keeps_original_and_allows_retry(self):
        self.repository()
        obs.observe(self.root, event(), apply=True)
        first = self.ledger.read_bytes()
        with patch.object(obs.os, "replace", side_effect=OSError), self.assertRaises(OSError):
            obs.observe(self.root, event("second"), apply=True)
        self.assertFalse(self.lock.exists())
        self.assertEqual(first, self.ledger.read_bytes())
        self.assertEqual(2, obs.observe(self.root, event("second"), apply=True)["count"])

    def test_git_directory_gitfile_and_hard_links_are_blocked(self):
        self.repository()
        self.ledger.parent.mkdir(parents=True)
        marker = self.ledger.parent / ".git"
        marker.mkdir()
        with self.assertRaises(ValueError):
            obs.observe(self.root, event(), apply=True)
        marker.rmdir()
        marker.write_text("gitdir: ../../.git\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            obs.load(self.root)
        marker.unlink()
        original = self.root / "source"
        original.write_bytes(encoded(event()))
        self.ledger.hardlink_to(original)
        with self.assertRaises(ValueError):
            obs.observe(self.root, event("other"), apply=True)
        self.assertEqual(encoded(event()), original.read_bytes())

    def test_redirected_local_storage_is_blocked_even_when_empty(self):
        self.repository()
        real = self.root / "real"
        real.mkdir()
        link = self.ledger.parent
        link.parent.mkdir()
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(real), str(link))
        else:
            link.symlink_to(real, target_is_directory=True)
        with self.assertRaises(ValueError):
            obs.observe(self.root, event(), apply=True)
        self.assertEqual([], list(real.iterdir()))


if __name__ == "__main__":
    unittest.main()
