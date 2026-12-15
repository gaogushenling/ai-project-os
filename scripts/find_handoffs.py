#!/usr/bin/env python3
"""Find recent handoff evidence for one exact task key in dated project logs."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path


def matching_lines(path: Path, marker: str) -> list[tuple[int, str]]:
    """Ignore fenced Markdown examples and retain their original line offsets."""
    matches = []
    fence = ""
    with path.open(encoding="utf-8-sig") as stream:
        for number, line in enumerate(stream, start=1):
            if fence:
                token = line.strip()
                if token.startswith(fence) and not token.strip(fence[0]):
                    fence = ""
                continue
            opener = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
            if opener:
                fence = opener[1]
            elif line.startswith(marker):
                summary = line[len(marker):].strip()
                if summary:
                    matches.append((number, summary))
    return matches


def find_handoffs(root: Path, task: str, limit: int) -> list[dict]:
    """Return locations and summaries in reverse log order, without inferring status."""
    if not task.strip() or any(char in task for char in "[]\r\n"):
        raise ValueError("Provide a non-blank task key without brackets or line breaks")
    if limit < 1:
        raise ValueError("The limit must be positive")
    root = root.resolve()
    logs = root / "docs/ai/logs"
    if not logs.is_dir() or not logs.resolve().is_relative_to(root):
        raise ValueError("Expected docs/ai/logs inside the project root")
    marker = f"- [handoff:{task}] "
    results = []
    for path in sorted(logs.glob("????-??-??.md"), reverse=True):
        try:
            date = dt.date.fromisoformat(path.stem)
        except ValueError:
            continue
        if date.isoformat() != path.stem or not path.is_file() or path.is_symlink():
            continue
        for number, summary in reversed(matching_lines(path, marker)):
            results.append({"path": path.relative_to(root).as_posix(), "line": number, "summary": summary})
            if len(results) == limit:
                return results
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=Path("."), help="Collaboration root")
    parser.add_argument("--task", required=True, help="Exact, case-sensitive task key")
    parser.add_argument("--limit", type=int, default=3, help="Maximum entries to return (default 3)")
    args = parser.parse_args()
    try:
        records = find_handoffs(args.target, args.task, args.limit)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(records, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
