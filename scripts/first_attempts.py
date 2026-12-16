#!/usr/bin/env python3
"""Convert a JSON array of repository checks on stdin to one first-attempt verdict per task."""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import re
import sys

if __package__:
    from . import observations
    from .context import unique_keys
else:
    import observations
    from context import unique_keys


FIELDS = {"task", "repo", "at", "attempt", "result", "evidence"}
KINDS = ("observed", "replay", "demo")
STAMP = re.compile(
    r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})(?::(\d{2})(?:[.,](\d{1,9}))?)?"
    r"(Z|[+-](?:[01]\d|2[0-3])(?::?[0-5]\d)?)", re.ASCII,
)


def utc(value: str) -> str:
    """Sort by instant, retaining sub-microsecond precision from the source."""
    match = STAMP.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise ValueError("Expected a date and time with a UTC offset")
    minute, second, fraction, zone = match.groups()
    try:
        whole = datetime.fromisoformat(minute + ":" + (second or "00") + zone).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise ValueError("Invalid date or offset") from None
    return whole.isoformat()[:19] + "." + (fraction or "").ljust(9, "0") + "Z"


def normalize(record: dict) -> dict:
    if not isinstance(record, dict) or set(record) - FIELDS:
        raise ValueError("Expected only repository acceptance fields")
    # Missing values disqualify the whole identifiable task. Malformed values block import.
    row = {key: value for key, value in record.items() if value is not None and value != ""}
    for key in ("task", "repo"):
        if key in row:
            observations._identifier(row[key])
    if "at" in row:
        row["at"] = utc(row["at"])
    if "attempt" in row:
        observations._number(row["attempt"], minimum=1)
    if "result" in row and row["result"] not in ("passed", "failed", "pending"):
        raise ValueError("Invalid verdict")
    if "evidence" in row and (not isinstance(row["evidence"], str) or
                              not re.fullmatch("[0-9a-f]{64}", row["evidence"])):
        raise ValueError("Invalid evidence digest")
    return row


def digest(domain: str, value) -> str:
    canonical = json.dumps(["aios-first-attempts-v1", domain, value], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def observation(task: str, kind: str, selected: list[dict]) -> dict:
    """Only the selected first records (in repository order) contribute evidence."""
    verdicts = {row["result"] for row in selected}
    verdict = "failed" if "failed" in verdicts else "pending" if "pending" in verdicts else "passed"
    return {
        "v": 1, "kind": kind, "id": "first-" + digest("event", [kind, task]),
        "task": observations.task_key(task),
        "date": max(row["at"] for row in selected)[:10],
        "acceptance": {"attempt": 1, "result": verdict},
        "evidence": digest("evidence", selected),
    }


def convert(rows: list[dict], kind: str = "observed") -> dict:
    if not isinstance(rows, list) or kind not in KINDS:
        raise ValueError("Expected one array and one measurement cohort")
    counts = {
        "rows": len(rows), "tasks": 0, "included_tasks": 0, "excluded_tasks": 0,
        "excluded_rows": 0, "unassigned_rows": 0, "selected_rows": 0,
        "restarted_attempts": 0, "multi_repo_tasks": 0, "duplicate_rows": 0,
        "missing_fields_tasks": 0, "conflicting_time_tasks": 0, "missing_first_tasks": 0,
    }
    groups = defaultdict(list)
    missing = {field: 0 for field in sorted(FIELDS)}
    for raw in rows:
        row = normalize(raw)
        for field in FIELDS - row.keys():
            missing[field] += 1
        if "task" in row:
            row["task"] = observations.task_key(row["task"])
            groups[row["task"]].append(row)
        else:
            counts["unassigned_rows"] += 1
            counts["excluded_rows"] += 1
    counts["tasks"] = len(groups)
    accepted = []
    for task, records in groups.items():
        repos = defaultdict(list)
        reasons = set()
        for row in records:
            if len(row) != len(FIELDS):
                reasons.add("missing_fields_tasks")
            else:
                repos[row["repo"]].append(row)
        if len({row["repo"] for row in records if "repo" in row}) > 1:
            counts["multi_repo_tasks"] += 1
        selected = []
        for name in sorted(repos):
            # Secondary keys stabilize duplicate counting only. A tied conflicting
            # time never selects an arbitrary winner, even after the first attempt.
            stream = sorted(repos[name], key=lambda r: (r["at"], r["attempt"], r["result"], r["evidence"]))
            previous = None
            for row in stream:
                if row == previous:
                    counts["duplicate_rows"] += 1
                    continue
                if previous and row["at"] == previous["at"]:
                    reasons.add("conflicting_time_tasks")
                if row["at"] > stream[0]["at"] and row["attempt"] == 1:
                    counts["restarted_attempts"] += 1
                previous = row
            if stream[0]["attempt"] != 1:
                reasons.add("missing_first_tasks")
            selected.append(stream[0])
        if reasons:
            counts["excluded_tasks"] += 1
            counts["excluded_rows"] += len(records)
            for reason in reasons:
                counts[reason] += 1
            continue
        counts["selected_rows"] += len(selected)
        accepted.append(observation(task, kind, selected))
    accepted.sort(key=lambda row: (row["date"], row["task"]))
    counts["included_tasks"] = len(accepted)
    # This is coverage among identifiable tasks, not an acceptance rate. A row
    # may be missing several fields. Preserve unassigned rows as a separate gap.
    coverage = {"numerator": len(accepted), "denominator": len(groups),
                "rate": round(len(accepted) / len(groups), 6) if groups else None,
                "missing_by_field": missing, "unassigned_rows": counts["unassigned_rows"]}
    return {"counts": counts, "coverage": coverage, "observations": observations.validate_rows(accepted)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--coverage", action="store_true", help="Print only coverage and exclusion counts")
    output.add_argument("--jsonl", action="store_true", help="Emit observations for metrics --stdin")
    parser.add_argument("--kind", choices=KINDS, default="observed")
    args = parser.parse_args(argv)
    try:
        raw = sys.stdin.buffer.read(observations.MAX_BYTES + 1)
        if len(raw) > observations.MAX_BYTES:
            raise ValueError("Oversized input")
        rows = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
        report = convert(rows, args.kind)
    except (ValueError, RecursionError, TypeError, OSError):
        parser.error("Check UTF-8 JSON array, fields, identifiers, timestamps with offsets, attempts and hashes")
    if args.coverage:
        print(json.dumps({key: report[key] for key in ("coverage", "counts")}, indent=2))
    elif args.jsonl:
        payload = b"".join(json.dumps(item, separators=(",", ":")).encode("ascii") + b"\n"
                           for item in report["observations"])
        if len(payload) > observations.MAX_BYTES:
            parser.error("Output exceeds the metrics input size limit")
        if report["counts"]["excluded_rows"]:
            print(json.dumps({"counts": report["counts"]}), file=sys.stderr)
        sys.stdout.buffer.write(payload)
    else:
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
