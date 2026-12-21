#!/usr/bin/env python3
"""Capture an explicitly supplied check. Preview by default. No command is read from project files."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time

if __package__:
    from . import first_attempts, metrics, observations
    from ._common import require_owned
    from .context import unique_keys
    from .doctor import git
else:
    import first_attempts
    import metrics
    import observations
    from _common import require_owned
    from context import unique_keys
    from doctor import git


LEDGER = Path(".agents/local/checks.jsonl")
LOCK = LEDGER.with_suffix(".jsonl.lock")
FIELDS = {
    "v", "task", "check", "repo", "formal", "attempt", "at", "bind",
    "head", "dirty", "end_head", "end_dirty", "exit_code", "duration_ms",
    "timed_out", "output_sha256", "result", "previous", "evidence",
}


class CaptureError(ValueError):
    """Only codes from this module can be printed on failure."""


def require(condition, reason="invalid-history"):
    if not condition:
        raise CaptureError(reason)


def repo_id(root: Path) -> str:
    require(git(root, "rev-parse", "--is-inside-work-tree", "--show-prefix") == b"true\n\n",
            "git-root-required")
    # Stable only in this checkout. Do not reveal a remote URL or local directory.
    return "repo-" + hashlib.sha256(os.fsencode(os.path.normcase(root))).hexdigest()


def state(root: Path) -> dict:
    head = git(root, "--no-replace-objects", "rev-parse", "--verify", "HEAD^{commit}")
    require(head and re.fullmatch(rb"(?:[a-f0-9]{40}|[a-f0-9]{64})\n", head), "git-commit-required")
    # A read-only review must not launch a configured clean/process driver,
    # or recurse into an independently configured submodule.
    tracked = git(root, "ls-files", "-v", "--stage", "-z")
    require(tracked is not None, "status-unavailable")
    entries = tracked.split(b"\0")[:-1]
    require(not any(e.startswith(b"S ") or e[:1].islower() for e in entries), "hidden-index-entries")
    require(not any(e[2:].startswith(b"160000 ") for e in entries), "submodule-review-required")
    if entries:
        names = b"".join(e.partition(b"\t")[2] + b"\0" for e in entries)
        attrs = git(root, "check-attr", "-z", "--stdin", "filter", data=names)
        values = attrs.split(b"\0")[2::3] if attrs else []
        require(len(values) == len(entries) and all(v in (b"unspecified", b"unset") for v in values),
                "filter-review-required")
    status = git(root, "-c", "filter.unspecified.clean=", "-c", "filter.unspecified.process=",
                 "-c", "filter.unset.clean=", "-c", "filter.unset.process=",
                 "status", "--porcelain=v1", "-z", "--untracked-files=normal", "--ignore-submodules=all")
    require(status is not None, "status-unavailable")
    return {"head": head.decode().strip(), "dirty": bool(status)}


def destination(root: Path) -> tuple[Path, Path]:
    paths = tuple(require_owned(root, root / name) for name in (LEDGER, LOCK))
    for name in (LEDGER, LOCK):
        require(git(root, "check-ignore", "--quiet", "--", name.as_posix()) is not None,
                "ignored-journal-required")
    return paths


def snapshot(root: Path) -> bytes | None:
    path = require_owned(root, root / LEDGER)
    try:
        with path.open("rb") as source:
            data = source.read(observations.MAX_BYTES + 1)
    except FileNotFoundError:
        return None
    require(data and len(data) <= observations.MAX_BYTES and data.endswith(b"\n"))
    return data


def result(row: dict) -> str:
    if row["timed_out"] or row["output_sha256"] is None:
        return "pending"
    if row["head"] != row["end_head"] or row["dirty"] != row["end_dirty"]:
        return "pending"
    if row["formal"] and row["dirty"]:
        return "pending"
    return "passed" if row["exit_code"] == 0 else "failed"


def evidence(row: dict) -> str:
    content = {k: v for k, v in row.items() if k != "evidence"}
    return metrics.digest([content])


def validate(rows: list[dict], repo: str) -> None:
    previous = None
    counts = Counter()
    latest = {}
    for row in rows:
        require(isinstance(row, dict) and set(row) == FIELDS)
        require(type(row["v"]) is int and row["v"] == 1 and row["repo"] == repo)
        for key in ("task", "check"):
            observations._identifier(row[key])
        for key in ("formal", "dirty", "end_dirty", "timed_out"):
            require(type(row[key]) is bool)
        require(type(row["exit_code"]) is int and -(2**31) <= row["exit_code"] < 2**32)
        observations._number(row["duration_ms"])
        observations._number(row["attempt"], minimum=1)
        for key in ("head", "end_head"):
            require(isinstance(row[key], str) and re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", row[key]))
        require(isinstance(row["at"], str) and re.fullmatch(r".{19}\.\d{6}Z", row["at"]))
        first_attempts.utc(row["at"])
        for value in (row["output_sha256"], row["bind"]):
            require(value is None or isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value))
        stream = (observations.task_key(row["task"]), row["formal"])
        require(row["at"] > latest.get(stream, ""))
        latest[stream] = row["at"]
        counts[stream] += 1
        require(row["attempt"] == counts[stream] and row["result"] == result(row))
        require(row["previous"] == previous and row["evidence"] == evidence(row))
        previous = row["evidence"]


def parse(raw: bytes | None, repo: str) -> list[dict]:
    rows = []
    if raw:
        for line in BytesIO(raw):
            require(1 < len(line) <= observations.MAX_RECORD + 1)
            rows.append(json.loads(line.decode("utf-8"), object_pairs_hook=unique_keys))
        validate(rows, repo)
    return rows


def load(root: Path) -> list[dict]:
    """Read verified records for this checkout. Never execute or create files."""
    try:
        root = root.resolve(strict=True)
        repo = repo_id(root)
        if require_owned(root, root / LEDGER).exists():
            destination(root)
        return parse(snapshot(root), repo)
    except CaptureError:
        raise
    except (OSError, ValueError, RuntimeError, TypeError):
        raise CaptureError("journal-unavailable") from None


@contextmanager
def writer(root: Path):
    """Serialize the actual run and attempt allocation, not just the final append."""
    path, lock = destination(root)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    require_owned(root, lock)
    try:
        fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    except FileExistsError:
        raise CaptureError("writer-lock-exists") from None
    identity = os.fstat(fd)
    try:
        with os.fdopen(fd, "wb") as stream:
            old = snapshot(root)
            require(len(old or b"") + observations.MAX_RECORD + 1 <= observations.MAX_BYTES, "journal-full")
            yield old, stream
            stream.flush()
            os.fsync(stream.fileno())
        destination(root)
        require(os.path.samestat(identity, lock.lstat()) and snapshot(root) == old, "concurrent-change")
        os.replace(lock, path)
    finally:
        try:
            if os.path.samestat(identity, require_owned(root, lock).lstat()):
                lock.unlink()
        except FileNotFoundError:
            pass


def execute(root: Path, command: list[str], timeout: int) -> dict:
    """Hash combined output incrementally. Never send child output or argv to the journal."""
    # Resolve explicit relative paths in the target. Otherwise use the caller's PATH.
    program = str(root / command[0]) if os.path.dirname(command[0]) else command[0]
    binary = shutil.which(program)
    require(binary and not binary.lower().endswith((".cmd", ".bat")), "direct-executable-required")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    start = time.monotonic_ns()
    child = subprocess.Popen([str(Path(binary).absolute()), *command[1:]], shell=False, cwd=root, env=env,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0)
    hashes = []

    def drain():
        try:
            digest = hashlib.sha256()
            with child.stdout:
                while chunk := child.stdout.read(65536):
                    digest.update(chunk)
            hashes.append(digest.hexdigest())
        except OSError:
            pass

    # A descendant may outlive the direct child with an inherited pipe. Never wait
    # indefinitely for EOF or publish a partial digest as a complete output stream.
    reader = threading.Thread(target=drain, daemon=True)
    timed_out = False
    try:
        reader.start()
        try:
            child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            child.kill()
            child.wait()
        reader.join(timeout=2)
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
    return {"exit_code": child.returncode, "duration_ms": (time.monotonic_ns() - start) // 1_000_000,
            "timed_out": timed_out, "output_sha256": hashes[0] if hashes else None}


def failure_signature(row):
    """Only compare stable, bound failures. The output digest is a symptom, not a diagnosis."""
    if (not row["bind"] or row["end_head"] != row["head"]
            or row["end_dirty"] != row["dirty"]):
        return None
    if row["timed_out"]:
        return ("timeout",)
    if row["result"] == "failed":
        return ("exit", row["exit_code"], row["output_sha256"])
    return None


def retry_streak(stream, candidate):
    """Both callers supply one validated task and formality stream in append order."""
    signature = None
    count = 0
    for row in reversed(stream):
        if row["check"] != candidate["check"]:
            continue
        if any(row[key] != candidate[key] for key in ("bind", "head", "dirty")):
            break
        signal = failure_signature(row)
        if not signal or (signature and signature != signal):
            break
        signature = signal
        count += 1
    return count


def capture(root: Path, args, command: list[str]) -> dict:
    observations._identifier(args.task)
    observations._identifier(args.check)
    require(command and command[0] and not command[0].startswith("-"), "command-required")
    require(not args.apply or args.run, "run-required")
    require(not (args.run and args.formal and not args.apply), "formal-requires-apply")
    require(args.bind is None or re.fullmatch(r"[0-9a-f]{64}", args.bind), "invalid-binding")
    limit = getattr(args, "retry_limit", None)
    if limit is not None:
        require(limit > 0 and args.apply and args.bind, "retry-limit-requires-positive-value-apply-and-bind")
    timeout = args.timeout if args.timeout is not None else 900
    require(1 <= timeout <= 86400, "invalid-timeout")
    repo = repo_id(root)
    with writer(root) if args.apply else nullcontext() as locked:
        rows = parse(locked[0], repo) if locked else load(root)
        key = observations.task_key(args.task)
        stream = [r for r in rows if observations.task_key(r["task"]) == key and r["formal"] == args.formal]
        row = dict(v=1, repo=repo, task=args.task, check=args.check, formal=args.formal, bind=args.bind,
                   attempt=len(stream) + 1, previous=rows[-1]["evidence"] if rows else None, **state(root))
        if limit is not None:
            # The writer lock covers inspection, decision and execution. Raising here
            # discards the temporary stream without replacing the durable journal.
            require(retry_streak(stream, row) < limit, "retry-limit-reached")
        if not args.run:
            return {"status": "preview", "record": row}
        row["at"] = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
        require(not stream or row["at"] > stream[-1]["at"], "clock-not-advancing")
        row.update(execute(root, command, timeout))
        require(repo_id(root) == repo, "git-root-changed")
        row.update({"end_" + k: v for k, v in state(root).items()})
        row["result"] = result(row)
        row["evidence"] = evidence(row)
        validate([*rows, row], repo)
        if locked:
            old, output = locked
            line = json.dumps(row, separators=(",", ":")).encode("ascii")
            require(len(line) <= observations.MAX_RECORD, "record-too-large")
            output.write((old or b"") + line + b"\n")
    return {"status": "applied" if args.apply else "ran", "record": row}


def export(rows: list[dict]) -> list[dict]:
    return [{key: row[key] for key in sorted(first_attempts.FIELDS)} for row in rows if row["formal"]]


def summary(rows: list[dict]) -> dict:
    formal = export(rows)
    accepted = first_attempts.convert(formal)
    first = metrics.summarize(accepted["observations"])["first_pass"]
    return {
        "checks": len(rows), "ordinary": len(rows) - len(formal), "formal": len(formal),
        "formal_pending": sum(row["result"] == "pending" for row in formal),
        "first_verdict_coverage": metrics.ratio(first["denominator"], accepted["counts"]["tasks"]),
        "first_pass": first,
    }


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise CaptureError("invalid-arguments")


def main(argv=None) -> int:
    parser = Parser(description=__doc__, allow_abbrev=False,
                    epilog="Append -- EXECUTABLE [ARG ...]. Only run commands you trust. This is not a sandbox.")
    parser.add_argument("--target", type=Path, default=Path("."))
    parser.add_argument("--task", help="Opaque task ID")
    parser.add_argument("--check", help="Opaque check ID, never a command")
    parser.add_argument("--bind", help="Optional lowercase SHA-256 of the plan or input")
    parser.add_argument("--retry-limit", type=int, help="Pause after N identical bound failures (requires --run --apply --bind)")
    parser.add_argument("--timeout", type=int, help="Seconds for the direct process (default 900)")
    parser.add_argument("--formal", action="store_true", help="Count this as a formal attempt (requires --apply to run)")
    parser.add_argument("--run", action="store_true", help="Execute the explicitly supplied argument vector")
    parser.add_argument("--apply", action="store_true", help="Append the run to the Git-ignored checks journal")
    reads = parser.add_mutually_exclusive_group()
    reads.add_argument("--export", action="store_true", help="Output formal attempts for first-attempts")
    reads.add_argument("--summary", action="store_true", help="Summarize recorded checks and first verdict coverage")
    try:
        argv = sys.argv[1:] if argv is None else argv
        split = argv.index("--") if "--" in argv else len(argv)
        args = parser.parse_args(argv[:split])
        root = args.target.resolve(strict=True)
        if args.export or args.summary:
            require(split == len(argv) and not (args.run or args.apply or args.formal)
                    and all(x is None for x in (args.task, args.check, args.bind, args.timeout, args.retry_limit)), "read-only")
            rows = load(root)
            report = export(rows) if args.export else summary(rows)
        else:
            report = capture(root, args, argv[split + 1:])
            print(json.dumps(report))
            return int(report["status"] != "preview" and report["record"]["result"] != "passed")
    except (ValueError, RuntimeError, TypeError, OSError) as exc:
        print(json.dumps({"status": "blocked", "code": str(exc) if isinstance(exc, CaptureError)
                          else "check-inputs-or-repository"}))
        return 2
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
