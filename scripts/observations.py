#!/usr/bin/env python3
"""Preview one observation from stdin or atomically append it to the local Git-ignored ledger."""

from __future__ import annotations

import argparse
from datetime import date
from io import BytesIO
import hashlib
import json
import os
from pathlib import Path
import re
import sys

if __package__:
    from ._common import require_owned
    from .context import unique_keys
    from .find_handoffs import safe_text
else:
    from _common import require_owned
    from context import unique_keys
    from find_handoffs import safe_text


LEDGER = Path(".agents/local/observations.jsonl")
LOCK = LEDGER.with_suffix(".jsonl.lock")
MAX_BYTES = 32 * 1024 * 1024
MAX_RECORD = 8192
_REQUIRED = {"v", "id", "task", "date", "kind", "evidence"}
_METRICS = {"acceptance", "failures", "resume", "usage"}


class ObservationError(ValueError):
    """Only expose fixed reason codes. Never include the input, a path or an identifier."""


def task_key(key: str) -> str:
    """Use the same opaque task identity across first-attempt and recovery checks."""
    if re.fullmatch(r"task-[0-9a-f]{64}", key):
        return key
    return "task-" + hashlib.sha256(b"ai-project-os/outcomes/task/v1\0" + key.encode("utf-8")).hexdigest()


def _identifier(value) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", value):
        raise ObservationError("invalid-identifier")
    try:
        safe_text(value)
    except ValueError:
        raise ObservationError("invalid-identifier") from None


def _number(value, minimum=0) -> None:
    if type(value) is not int or not minimum <= value < 2**53:
        raise ObservationError("invalid-count")


def _validate(row: dict) -> None:
    if (not isinstance(row, dict) or set(row) - _METRICS != _REQUIRED
            or not _METRICS.intersection(row)):
        raise ObservationError("invalid-fields")
    if type(row["v"]) is not int or row["v"] != 1:
        raise ObservationError("unsupported-version")
    if row["kind"] not in ("observed", "replay", "demo"):
        raise ObservationError("invalid-kind")
    for key in ("id", "task"):
        _identifier(row[key])
    try:
        if not isinstance(row["date"], str) or date.fromisoformat(row["date"]).isoformat() != row["date"]:
            raise ValueError
    except ValueError:
        raise ObservationError("invalid-date") from None
    if not isinstance(row["evidence"], str) or not re.fullmatch(r"[0-9a-f]{64}", row["evidence"]):
        raise ObservationError("invalid-evidence")

    if "acceptance" in row:
        item = row["acceptance"]
        if (not isinstance(item, dict) or set(item) != {"attempt", "result"}
                or item["result"] not in ("passed", "failed", "pending")):
            raise ObservationError("invalid-acceptance")
        _number(item["attempt"], minimum=1)
    if "failures" in row:
        failures = row["failures"]
        if not isinstance(failures, list):
            raise ObservationError("invalid-failures")
        for key in failures:
            _identifier(key)
        if len(set(failures)) != len(failures):
            raise ObservationError("duplicate-failure")
    if "resume" in row:
        item = row["resume"]
        if not isinstance(item, dict) or set(item) != {"expected", "actual"}:
            raise ObservationError("invalid-resume")
        for key in ("expected", "actual"):
            _identifier(item[key])
    if "usage" in row:
        item = row["usage"]
        fields = {"id", "source", "tokens"}
        if (not isinstance(item, dict) or set(item) not in (fields, fields | {"cost_micros", "currency"})
                or item["source"] not in ("provider", "client", "goal")):
            raise ObservationError("invalid-usage")
        _identifier(item["id"])
        _number(item["tokens"])
        if "cost_micros" in item:
            _number(item["cost_micros"])
            if not isinstance(item["currency"], str) or not re.fullmatch("[A-Z]{3}", item["currency"]):
                raise ObservationError("invalid-currency")


def validate_rows(rows: list[dict]) -> list[dict]:
    """Validate all identities before filtering. Preserve the input order, including ties."""
    if not isinstance(rows, list):
        raise ObservationError("invalid-list")
    ids, attempts, meters = set(), set(), set()
    for row in rows:
        _validate(row)
        if row["id"] in ids:
            raise ObservationError("duplicate-event")
        ids.add(row["id"])
        if "acceptance" in row:
            attempt = (row["kind"], task_key(row["task"]), row["acceptance"]["attempt"])
            if attempt in attempts:
                raise ObservationError("duplicate-attempt")
            attempts.add(attempt)
        if "usage" in row:
            meter = row["usage"]["id"]
            if meter in meters:
                raise ObservationError("duplicate-usage")
            meters.add(meter)
    return rows


def parse_lines(raw: bytes) -> list[dict]:
    """Read bounded UTF-8 JSONL, rejecting the full batch on a malformed or partial row."""
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        raise ObservationError("invalid-size")
    rows = []
    for number, line in enumerate(BytesIO(raw)):
        line = line.removesuffix(b"\n").removesuffix(b"\r")
        if b"\r" in line:
            raise ObservationError("invalid-jsonl")
        if len(line) > MAX_RECORD:
            raise ObservationError("record-too-large")
        try:
            rows.append(json.loads(line.decode("utf-8-sig" if number == 0 else "utf-8"),
                                   object_pairs_hook=unique_keys))
        except (ValueError, RecursionError):
            raise ObservationError("invalid-jsonl") from None
    return validate_rows(rows)


def _snapshot(root: Path) -> bytes | None:
    path = require_owned(root, root / LEDGER)
    try:
        with path.open("rb") as source:
            data = source.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return None
    if len(data) > MAX_BYTES:
        raise ObservationError("invalid-size")
    return data


def load(root: Path) -> list[dict]:
    """Read a local ledger without creating it. A missing ledger has no observations."""
    try:
        return parse_lines(_snapshot(root.resolve(strict=True)) or b"")
    except ObservationError:
        raise
    except (OSError, RuntimeError, ValueError):
        raise ObservationError("ledger-unavailable") from None


def _destination(root: Path) -> tuple[Path, Path]:
    # An inherited hook environment must not select another Git worktree or index.
    if __package__:
        from .doctor import git
    else:
        from doctor import git
    paths = tuple(require_owned(root, root / relative) for relative in (LEDGER, LOCK))
    if git(root, "rev-parse", "--is-inside-work-tree", "--show-prefix") != b"true\n\n":
        raise ObservationError("git-root-required")
    for path in (LEDGER, LOCK):
        # Check each name separately. With several names git succeeds if just one is ignored.
        if git(root, "check-ignore", "--quiet", "--", path.as_posix()) is None:
            raise ObservationError("ignored-ledger-required")
    return paths


def _publish(root: Path, old: bytes | None, data: bytes) -> None:
    """The exclusive sibling is both a writer lock and a recoverable staged ledger."""
    path, lock = _destination(root)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    require_owned(root, lock)
    flags = os.O_WRONLY | os.O_EXCL | os.O_CREAT | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(lock, flags, 0o600)
    except FileExistsError:
        raise ObservationError("writer-lock-exists") from None
    identity = os.fstat(fd)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        _destination(root)
        if not os.path.samestat(identity, lock.lstat()) or _snapshot(root) != old:
            raise ObservationError("concurrent-change")
        os.replace(lock, path)
    finally:
        # On success another writer may already have acquired the same lock name.
        try:
            if os.path.samestat(identity, lock.lstat()):
                lock.unlink()
        except FileNotFoundError:
            pass


def observe(root: Path, row: dict, *, apply: bool = False) -> dict:
    root = root.resolve(strict=True)
    old = _snapshot(root)
    existing = parse_lines(old or b"")
    rows = validate_rows([*existing, row])
    record = json.dumps(row, separators=(",", ":"), allow_nan=False).encode("ascii")
    if len(record) > MAX_RECORD:
        raise ObservationError("record-too-large")
    data = (old or b"") + (b"\n" if old and not old.endswith(b"\n") else b"") + record + b"\n"
    if len(data) > MAX_BYTES:
        raise ObservationError("invalid-size")
    if apply:
        _publish(root, old, data)
    return {"status": "applied" if apply else "preview", "count": len(rows)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."))
    parser.add_argument("--apply", action="store_true", help="Write the observation after validation")
    args = parser.parse_args(argv)
    try:
        entries = parse_lines(sys.stdin.buffer.read(MAX_RECORD + 3))
        if len(entries) != 1:
            raise ObservationError("one-event-required")
        result = observe(args.target, entries[0], apply=args.apply)
    except ObservationError as exc:
        result = {"status": "blocked", "code": str(exc)}
    except (OSError, ValueError, RuntimeError):
        result = {"status": "blocked", "code": "ledger-unavailable"}
    print(json.dumps(result))
    return int(result["status"] == "blocked")


if __name__ == "__main__":
    raise SystemExit(main())
