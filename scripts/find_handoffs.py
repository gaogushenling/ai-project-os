#!/usr/bin/env python3
"""Find recent handoff evidence for one exact task key in dated project logs."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import unicodedata

if __package__:
    from . import coordination
    from ._common import SECRET_PATTERNS, plain_target
else:
    import coordination
    from _common import SECRET_PATTERNS, plain_target


LOGS = Path("docs/ai/logs")
PREFIX = "@aios-v1 "
RESULTS = ("passed", "failed", "pending")
MAX_RECORD = 8192
MAX_FILES = 32
MAX_BYTES = 32 * 1024 * 1024
# Reject common leaks before copying a command or note into shared history.
PRIVATE = re.compile(
    r"(?i)(?:(?:\b|_)(?:api[_-]?key|token|password|secret|private[_-]?key|authorization|connection[_-]?string)"
    r"\b\s*(?:[:=]|\s+\S)|\bbearer\s+|\b(?:gh[pousr]_|github_pat_|glpat-|xox[baprs]-)\S+"
    r"|[a-z]+://|(?<![\w./-])(?:[A-Za-z]:[\\/]|[/\\]+[\w.]|~[/\\]))"
)


def safe_text(value: str, *, optional: bool = False) -> None:
    if (not isinstance(value, str) or (not optional and not value.strip())
            or len(value) > MAX_RECORD
            or any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value)
            or PRIVATE.search(value) or any(pattern.search(value) for pattern in SECRET_PATTERNS)):
        raise ValueError("Use a short single line without secrets, URLs or absolute paths")


def portable_path(name: str) -> str:
    """Normalize relative paths on either OS and reject private and self-referential inputs."""
    safe_text(name)
    path = PureWindowsPath(name)
    if (path.anchor or not path.parts or any(c in name for c in ':*?"<>|')
            or any(part == ".." or part.endswith((" ", ".")) for part in path.parts)):
        raise ValueError("Expected a portable project-relative file")
    normalized = path.as_posix()
    parts = tuple(p.casefold() for p in path.parts)
    if (set(parts) & {".git", ".ssh", ".aws", ".gnupg", ".netrc", ".npmrc", ".pypirc",
                      "local-secrets", "id_rsa", "id_ed25519", "credentials", "credentials.json"}
            or any(p.startswith(".env") for p in parts)
            or parts[-1].endswith((".key", ".pem", ".p12", ".pfx"))
            or any(pair in {(".agents", "local"), ("ai", "logs")} for pair in zip(parts, parts[1:]))
            or any(re.fullmatch(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", p) for p in parts)):
        raise ValueError("Private files, reserved paths and handoff logs cannot be evidence inputs")
    return normalized


def file_digest(root: Path, name: str) -> str:
    path = plain_target(root, Path(portable_path(name)))
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        remaining = MAX_BYTES
        while chunk := stream.read(min(remaining + 1, 128 * 1024)):
            remaining -= len(chunk)
            if remaining < 0:
                raise ValueError("Evidence files must be at most 32 MiB each")
            digest.update(chunk)
    return digest.hexdigest()


def validate_claim(data: dict, task: str) -> None:
    if not isinstance(data, dict) or set(data) - coordination.EXTRA - {"why", "tried"} != {
        "task", "summary", "source", "result", "check", "next", "revision", "files",
    }:
        raise ValueError("Invalid handoff record")
    safe_text(task)
    if (data["task"] != task or not re.fullmatch(r"[\w#][\w.#/-]{0,127}", task)
            or data["source"] != "reported" or data["result"] not in RESULTS):
        raise ValueError("Expected a stable task ID and a reported result")
    safe_text(data["summary"])
    safe_text(data["check"])
    safe_text(data["next"], optional=True)
    if "why" in data:
        safe_text(data["why"])
    if "tried" in data:
        if not isinstance(data["tried"], list) or not 1 <= len(data["tried"]) <= 8:
            raise ValueError("Provide 1 to 8 previous attempts")
        for attempt in data["tried"]:
            safe_text(attempt)
    rev = data["revision"]
    if rev is not None and not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", rev):
        raise ValueError("Invalid handoff revision")
    files = data["files"]
    if not isinstance(files, dict) or not 1 <= len(files) <= MAX_FILES:
        raise ValueError("Provide 1 to 32 evidence files")
    if len({name.casefold() for name in files}) != len(files):
        raise ValueError("Evidence paths must be distinct")
    for name, digest in files.items():
        if name != portable_path(name) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Expected a relative path and a SHA-256 digest")
    coordination.validate(data, safe_text)


def unique_keys(items: list) -> dict:
    data = dict(items)
    if len(data) != len(items):
        raise ValueError("Duplicate keys in evidence")
    return data


def entry(root: Path, path: Path, number: int, task: str, summary: str) -> dict:
    row = {"path": path.relative_to(root).as_posix(), "line": number, "summary": summary}
    if summary and not summary.startswith(PREFIX.rstrip()):
        return row  # Legacy summaries are opaque. Never infer a successful check from prose.
    if dt.date.fromisoformat(path.stem) > dt.date.today():
        return {**row, "summary": "Future-dated handoff",
                "evidence": {"status": "unavailable", "changed_files": []}}
    try:
        if not summary.startswith(PREFIX) or len(summary.encode("utf-8")) > MAX_RECORD:
            raise ValueError("Missing or oversized handoff")
        claim = json.loads(summary[len(PREFIX):], object_pairs_hook=unique_keys)
        validate_claim(claim, task)
    except (ValueError, TypeError, RecursionError):
        return {**row, "summary": "Invalid handoff evidence",
                "evidence": {"status": "unavailable", "changed_files": []}}
    changed = []
    unavailable = []
    for name, expected in claim["files"].items():
        try:
            if file_digest(root, name) != expected:
                changed.append(name)
        except FileNotFoundError:
            changed.append(name)
        except (OSError, ValueError):
            unavailable.append(name)
    status = "unavailable" if unavailable else "changed" if changed else "unchanged"
    row["summary"] = claim.pop("summary")
    del claim["task"]
    row["evidence"] = {**claim, "status": status, "changed_files": changed, "unavailable_files": unavailable}
    return row


def scan_log(path: Path, marker: str | None = None, *, discovered=None) -> tuple[list, int, str, str, bool]:
    """Collect unfenced matches and the information needed to append one visible line."""
    matches = []
    # A damaged latest entry must not reveal an older pass. Match only the exact
    # key, including a truncated closing bracket, then require canonical syntax.
    if marker:
        task = re.escape(marker.removeprefix("- [handoff:").removesuffix("] "))
        candidate = re.compile(r"^[\s\ufeff]*(?:[-*+]\s*)?\[\s*handoff\s*:\s*" + task + r"(?=\]|\s|$)")
    fence = ""
    fenced_match = 0
    number = 0
    newline = "\n"
    separator = ""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for number, line in enumerate(stream, start=1):
            if line.endswith(("\n", "\r")):
                newline = "\r\n" if line.endswith("\r\n") else line[-1]
                separator = ""
            else:
                separator = newline
            if fence:
                token = line.strip()
                if token.startswith(fence) and not token.strip(fence[0]):
                    fence = ""
                    fenced_match = 0
                elif marker and candidate.match(line):
                    fenced_match = number
                continue
            opener = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
            if opener:
                fence = opener[1]
            elif re.match(r"^(?:<{7,}|>{7,})(?:[ \t]|$)", line.rstrip("\r\n")):
                # Never pick a winner between two branches of an unresolved log.
                # A standalone ======= line can be an ordinary Markdown heading.
                raise ValueError("Resolve the Git merge conflict in the project log first")
            elif discovered is not None and (item := re.match(r"^- \[handoff:([\w#][\w.#/-]{0,127})\] ", line)):
                discovered.append(item[1])
            elif marker and candidate.match(line):
                summary = line[len(marker):].strip() if line.startswith(marker) else ""
                # Writers count the complete UTF-8 line, excluding its line ending.
                if summary.startswith(PREFIX.rstrip()) and len(line.rstrip("\r\n").encode("utf-8")) > MAX_RECORD:
                    summary = ""
                matches.append((number, summary))
    if fenced_match:
        # A damaged fence could hide a newer record. Closed examples stay ignored.
        matches.append((fenced_match, ""))
    return matches, number + 1, newline, separator, bool(fence)


def matching_lines(path: Path, marker: str) -> list[tuple[int, str]]:
    return scan_log(path, marker)[0]


def find_handoffs(root: Path, task: str, limit: int = 3, *, returns=None) -> list[dict]:
    """Check only the selected inputs, never infer task completion or run a logged command."""
    if not task.strip() or any(char in task for char in "[]\r\n"):
        raise ValueError("Provide a non-blank task key without brackets or line breaks")
    if limit < 1:
        raise ValueError("The limit must be positive")
    root = root.resolve()
    logs = root / LOGS
    if not logs.is_dir() or not logs.resolve().is_relative_to(root):
        raise ValueError("Expected docs/ai/logs inside the project root")
    marker = f"- [handoff:{task}] "
    candidates_by_time = []
    # Globs match .MD on Windows but typically not on Linux. Check the actual
    # spelling, including ties for the same date, before returning an older pass.
    candidates = (p for p in logs.iterdir() if p.suffix.casefold() == ".md" and len(p.stem) == 10)
    for path in sorted(candidates, key=lambda p: (p.stem, p.suffix != ".md"), reverse=True):
        try:
            date = dt.date.fromisoformat(path.stem)
        except ValueError:
            continue
        if date.isoformat() != path.stem:
            continue
        # A linked or unreadable newer log can mask a later failed check.
        plain_target(root, path.relative_to(root))
        matches = matching_lines(path, marker)
        if matches and path.suffix != ".md":
            raise ValueError("Use the lowercase .md extension for dated project logs")
        for number, summary in reversed(matches):
            candidates_by_time.append((path, number, summary))
    meta = {}
    selected = select_round(candidates_by_time, task, meta=meta, returns=returns)
    rows = [entry(root, path, number, task, summary) for path, number, summary in selected[:limit]]
    if meta.get("owner") and rows and rows[0].get("evidence", {}).get("attempt"):
        rows[0]["evidence"].setdefault("owner", meta["owner"])
    return rows


def header(summary, task):
    """Only parse reports here. Hash file inputs for selected entries, never for the whole history."""
    if not summary.startswith(PREFIX):
        return None
    try:
        claim = json.loads(summary[len(PREFIX):], object_pairs_hook=unique_keys)
        validate_claim(claim, task)
        return claim
    except (ValueError, TypeError, RecursionError):
        return None


def select_round(candidates, task, *, meta=None, returns=None):
    if not candidates:
        return []
    path, number, summary = candidates[0]
    if path.stem > dt.date.today().isoformat():
        return candidates
    claims = [header(row[2], task) for row in candidates]
    # A later review alone cannot clear a return. Keep the last request
    # per upstream task, disregarding reports already superseded on arrival.
    if returns is not None:
        active_round = 0
        for i in reversed(range(len(claims))):
            claim = claims[i]
            if not claim or claim.get("attempt", 0) < active_round:
                continue
            active_round = claim.get("attempt", 0)
            if target := claim.get("return_to"):
                returns[target] = (candidates[i][0].name, candidates[i][1])
    if not claims[0]:
        return candidates
    highest = max((c.get("attempt", 0) for c in claims if c), default=0)
    if not highest:
        return candidates
    active = [i for i, c in enumerate(claims) if c and c.get("attempt") == highest]
    index = active[0]
    owners = {claims[i]["owner"] for i in active if "owner" in claims[i]}
    # An older late receipt must never hide a damaged or unnumbered tip.
    # Two owners claiming the same round also require human resolution.
    if len(owners) > 1 or any(not c or "attempt" not in c for c in claims[:index]):
        return [(path, number, ""), *candidates[1:]]
    if meta is not None and owners:
        meta["owner"] = next(iter(owners))
    return [candidates[index], *candidates[:index], *candidates[index + 1:]]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."), help="Collaboration root")
    parser.add_argument("--task", required=True, help="Exact, case-sensitive task key")
    parser.add_argument("--limit", type=int, default=3, help="Maximum entries to return (default 3)")
    parser.add_argument("--require-current", action="store_true",
                        help="Exit 1 unless the newest claim reports passed and all selected bytes still match")
    args = parser.parse_args()
    try:
        records = find_handoffs(args.target, args.task, args.limit)
    except (OSError, ValueError, RuntimeError) as error:
        parser.error(str(error))
    print(json.dumps(records, indent=2))
    latest = records[0].get("evidence", {}) if records else {}
    if args.require_current and (latest.get("result") != "passed" or latest.get("status") != "unchanged"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
