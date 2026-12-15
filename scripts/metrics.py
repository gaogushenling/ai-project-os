#!/usr/bin/env python3
"""Summarize outcome observations without disclosing task text or evidence IDs."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path
import sys

if __package__:
    from . import observations
else:
    import observations


KINDS = ("observed", "replay", "demo")
LIMIT = 32 * 1024 * 1024


def ratio(numerator: int, denominator: int) -> dict:
    return {"numerator": numerator, "denominator": denominator,
            "rate": round(numerator / denominator, 6) if denominator else None}


def digest(rows: list[dict]) -> str:
    """Order matters for events on the same day."""
    content = json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(content.encode("ascii")).hexdigest()


def utilization(meters: list[dict]) -> dict:
    currencies = defaultdict(list)
    for meter in meters:
        if "cost_micros" in meter:
            currencies[meter["currency"]].append(meter["cost_micros"])
    return {
        "measurements": len(meters),
        "tokens": sum(m["tokens"] for m in meters),
        "missing_cost": sum("cost_micros" not in m for m in meters),
        "cost_by_currency": {
            code: {"micros": sum(values), "measurements": len(values)}
            for code, values in sorted(currencies.items())
        },
    }


def summarize(rows: list[dict], kind: str = "observed",
              start: str | None = None, end: str | None = None) -> dict:
    """Inclusive dates. Recurrence looks back through earlier events in the same stream."""
    observations.validate_rows(rows)
    for bound in (start, end):
        if bound is not None and date.fromisoformat(bound).isoformat() != bound:
            raise ValueError("Expected an ISO calendar date")
    if kind not in KINDS or (start and end and start > end):
        raise ValueError("Invalid cohort")
    eligible = [row for row in rows if row["kind"] == kind and (not end or row["date"] <= end)]
    eligible.sort(key=lambda r: r["date"])
    window = []
    prior, seen = set(), set()
    repeats = incidents = inspected = 0
    tasks, attempts, first = set(), set(), {}
    recoveries = []
    meters = defaultdict(list)
    for row in eligible:
        failures = row.get("failures", [])
        if start and row["date"] < start:
            prior.update(failures)
            seen.update(failures)
            continue
        window.append(row)
        task = observations.task_key(row["task"])
        tasks.add(task)
        if "acceptance" in row:
            outcome = row["acceptance"]
            attempts.add(task)
            if outcome["attempt"] == 1:
                first[task] = outcome["result"]
        if "failures" in row:
            inspected += 1
            repeats += sum(failure in seen for failure in failures)
            incidents += len(failures)
            seen.update(failures)
        if "resume" in row:
            resume = row["resume"]
            recoveries.append(resume["expected"] == resume["actual"])
        if "usage" in row:
            meter = row["usage"]
            meters[meter["source"]].append(meter)

    outcomes = Counter(first.values())
    return {
        "schema_version": 1, "kind": kind, "start": start, "end": end,
        "rows": len(window), "tasks": len(tasks),
        "window_sha256": digest(window), "history_sha256": digest(eligible),
        "first_pass": {**ratio(outcomes["passed"], outcomes["passed"] + outcomes["failed"]),
                       "pending": outcomes["pending"], "missing_first": len(attempts - first.keys()),
                       "tasks_without_acceptance": len(tasks - attempts)},
        "repeat_error": {**ratio(repeats, incidents), "checked_rows": inspected,
                         "prior_families": len(prior), "unchecked_rows": len(window) - inspected},
        "recovery": {**ratio(sum(recoveries), len(recoveries)),
                     "rows_without_verdict": len(window) - len(recoveries)},
        "usage": {"rows_without_meter": len(window) - sum(map(len, meters.values())),
                  "by_source": {source: utilization(group) for source, group in sorted(meters.items())}},
    }


def demo_rows() -> list[dict]:
    """Small, intentionally mixed outcomes. No user files or provider calls."""
    examples = [
        ("A", 1, "failed", ["format"], "stale", "current"),
        ("A", 2, "passed", [], "current", "current"),
        ("B", 1, "passed", ["format"], "missing", "missing"),
        ("C", 1, "pending", ["build"], "stale", "stale"),
    ]
    rows = []
    for index, (task, attempt, result, failures, expected, actual) in enumerate(examples, 1):
        row = {"v": 1, "kind": "demo", "id": f"sample-{index}", "task": task,
               "date": f"2026-01-0{index}", "evidence": digest([{"fixture": index}]),
               "acceptance": {"attempt": attempt, "result": result},
               "failures": failures, "resume": {"expected": expected, "actual": actual}}
        if index != 4:
            row["usage"] = {"id": f"demo-{index}", "source": "client", "tokens": 100 * index}
        rows.append(row)
    return rows


def source_args(parser: argparse.ArgumentParser) -> None:
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--target", type=Path, default=Path("."), help="Local collaboration root")
    group.add_argument("--stdin", action="store_true", help="Read UTF-8 observation JSONL from stdin only")
    group.add_argument("--demo", action="store_true", help="Use four simulated observations, without a project")
    parser.add_argument("--kind", choices=KINDS, help="One cohort only (default: observed)")


def read_source(args: argparse.Namespace) -> tuple[list[dict], str]:
    if args.demo:
        if args.kind not in (None, "demo"):
            raise ValueError("Conflicting data source")
        return demo_rows(), "demo"
    if args.stdin:
        raw = sys.stdin.buffer.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("Too many observations")
        rows = observations.parse_lines(raw)
    else:
        rows = observations.load(args.target.resolve(strict=True))
    return rows, args.kind or "observed"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source_args(parser)
    parser.add_argument("--since", metavar="YYYY-MM-DD")
    parser.add_argument("--until", metavar="YYYY-MM-DD")
    args = parser.parse_args()
    try:
        rows, kind = read_source(args)
        report = summarize(rows, kind, args.since, args.until)
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, OverflowError):
        parser.error("Check project, observation format, unique IDs, cohort and date bounds")
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
