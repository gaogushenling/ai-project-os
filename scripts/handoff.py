#!/usr/bin/env python3
"""Append a reported check and selected file digests to today's project log. Never runs the check."""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
import re

if __package__:
    from .coordination import EVENTS
    from ._common import plain_target
    from ._common import require_owned, saved_language
    from .record_templates import log_text
    from .doctor import git
    from .find_handoffs import (LOGS, MAX_FILES, MAX_RECORD, PREFIX, RESULTS, entry, file_digest,
                                portable_path, scan_log, validate_claim)
else:
    from coordination import EVENTS
    from _common import plain_target
    from _common import require_owned, saved_language
    from record_templates import log_text
    from doctor import git
    from find_handoffs import (LOGS, MAX_FILES, MAX_RECORD, PREFIX, RESULTS, entry, file_digest,
                               portable_path, scan_log, validate_claim)


def root_revision(root: Path) -> str | None:
    # An empty prefix proves HEAD belongs to the selected root, not an ancestor.
    output = git(root, "rev-parse", "--show-prefix", "--verify", "HEAD")
    if output and re.fullmatch(rb"\r?\n[0-9a-f]{40}(?:[0-9a-f]{24})?\r?\n", output):
        return output.strip().decode("ascii")
    return None


def record_handoff(root: Path, task: str, summary: str, files: list[str], check: str,
                   result: str, next_step: str = "", *, why: str | None = None,
                   tried: list[str] | None = None, attempt: int | None = None,
                   event: str | None = None, owner: str | None = None, return_to: str | None = None,
                   review_file: str | None = None, line: int | None = None, end_line: int | None = None) -> dict:
    """Record one caller-supplied claim, never a claim of independent verification."""
    root = root.resolve()
    path = require_owned(root, root / LOGS / f"{dt.date.today()}.md")
    if not path.parent.is_dir():
        raise ValueError("Expected an existing docs/ai/logs directory in the project")
    if any(p.name.casefold() == path.name and p.name != path.name for p in path.parent.iterdir()):
        raise ValueError("Use the lowercase .md extension for dated project logs")
    if not 1 <= len(files) <= MAX_FILES:
        raise ValueError("Provide 1 to 32 evidence files")
    names = [portable_path(name) for name in files]
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("Evidence paths must be distinct")
    claim = {
        "task": task, "summary": summary, "source": "reported", "result": result,
        "check": check, "next": next_step, "revision": root_revision(root),
        "files": {name: file_digest(root, name) for name in names},
    }
    if why is not None:
        claim["why"] = why
    if tried is not None:
        claim["tried"] = tried
    for field, value in (("attempt", attempt), ("event", event), ("owner", owner), ("return_to", return_to)):
        if value is not None:
            claim[field] = value
    if any(value is not None for value in (review_file, line, end_line)):
        if review_file is None or portable_path(review_file) not in names:
            raise ValueError("Review a file included in the evidence list")
        name = portable_path(review_file)
        claim["review"] = {"file": name, "line": line, "end_line": end_line if end_line is not None else line,
                           "sha256": claim["files"][name]}
    validate_claim(claim, task)
    if review_file is not None:
        with plain_target(root, Path(name)).open("rb") as stream:
            if not any(n == claim["review"]["end_line"] for n, _ in enumerate(stream, 1)):
                raise ValueError("Review line outside the selected file")
        if file_digest(root, name) != claim["files"][name]:
            raise ValueError("Review input changed during inspection")
    # Keep the record on a single Markdown line without creating HTML, links or images.
    payload = json.dumps(claim, ensure_ascii=False, separators=(",", ":"))
    # Only escape characters inside strings. Brackets delimiting the tried array are JSON syntax.
    def markdown_string(match):
        return "".join(f"\\u{ord(c):04x}" if c in "<>[]`" else c for c in match[0])

    payload = re.sub(r'"(?:[^"\\]|\\.)*"', markdown_string, payload)
    body = PREFIX + payload
    line = f"- [handoff:{task}] {body}"
    if len(line.encode("utf-8")) > MAX_RECORD:
        raise ValueError("Handoff exceeds the 8192-byte limit")
    number, newline, separator = 1, "\n", ""
    exists = path.exists()
    if exists:
        _, number, newline, separator, fenced = scan_log(path)
        if fenced:
            raise ValueError("Close the Markdown fence in today's log before recording evidence")
    else:
        language = saved_language(root)
        if language:
            separator = log_text(path.stem, language)
            number += separator.count("\n")
    with path.open("ab" if exists else "xb") as stream:
        stream.write((separator + line + newline).encode("utf-8"))
    return entry(root, path, number, task, body)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."), help="Collaboration root")
    parser.add_argument("--task", required=True, help="Stable task key such as CART-7")
    parser.add_argument("--summary", required=True, help="One short public line")
    parser.add_argument("--file", dest="files", action="append", required=True,
                        help="Project-relative evidence input (repeat for each relevant file)")
    parser.add_argument("--check", required=True, help="Check description or command, recorded only")
    parser.add_argument("--result", required=True, choices=RESULTS, help="Caller-reported outcome")
    parser.add_argument("--next", dest="next_step", default="", help="Remaining work or next owner")
    parser.add_argument("--why", help="Reason for the decision, without private project data")
    parser.add_argument("--tried", action="append", help="An unsuccessful approach and its outcome (up to 8)")
    parser.add_argument("--attempt", type=int, help="Increasing round for this task, reused for its result")
    parser.add_argument("--event", choices=EVENTS, help="Pending action or ownership change")
    parser.add_argument("--owner", help="Responsible role for this report")
    parser.add_argument("--return-to", help="Upstream task to correct a failed review")
    parser.add_argument("--review-file", help="Anchor this note to one of the evidence files")
    parser.add_argument("--line", type=int, help="First line, counted from one")
    parser.add_argument("--end-line", type=int, help="Last line, inclusive")
    args = parser.parse_args()
    try:
        row = record_handoff(args.target, args.task, args.summary, args.files, args.check,
                             args.result, args.next_step, why=args.why, tried=args.tried, attempt=args.attempt,
                             event=args.event, owner=args.owner, return_to=args.return_to,
                             review_file=args.review_file, line=args.line, end_line=args.end_line)
    except (OSError, RuntimeError):
        parser.error("Cannot read the selected project files or append to today's log")
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(row, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
