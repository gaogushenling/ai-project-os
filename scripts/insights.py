#!/usr/bin/env python3
"""Compare adjacent windows and turn missing or adverse evidence into explicit next checks."""
from __future__ import annotations

import argparse
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path
import re

if __package__:
    from ._common import report_language
    from . import metrics, observations
else:
    from _common import report_language
    import metrics
    import observations

POLICY = {"first_pass": ">=", "repeat_error": "<=", "recovery": ">="}


def fraction(stat: dict) -> Fraction:
    return Fraction(stat["numerator"], stat["denominator"])


def compare(current: dict, previous: dict, minimum: int) -> dict:
    changes = {}
    for name, op in POLICY.items():
        now, then = current[name], previous[name]
        if min(now["denominator"], then["denominator"]) < minimum:
            changes[name] = {"status": "insufficient", "delta_pp": None}
            continue
        delta = fraction(now) - fraction(then)
        gain = delta if op == ">=" else -delta
        status = "improved" if gain > 0 else "worse" if gain < 0 else "unchanged"
        changes[name] = {"status": status, "delta_pp": round(float(delta * 100), 6)}
    return changes


def gates(current: dict, limits: dict, minimum: int) -> dict:
    """Evaluate raw fractions, never the display rounding. No policy enabled by default."""
    items = []
    for name, limit in limits.items():
        if name not in POLICY or not 0 <= limit <= 1:
            raise ValueError("Invalid outcome limit")
        row = current[name]
        op = POLICY[name]
        if row["denominator"] < minimum:
            state = "insufficient"
        else:
            value = fraction(row)
            bound = Fraction(str(limit))
            ok = value >= bound if op == ">=" else value <= bound
            state = "passed" if ok else "failed"
        items.append({"metric": name, "op": op, "limit": float(limit), "status": state})
    states = {i["status"] for i in items}
    overall = next((s for s in ("failed", "insufficient", "passed") if s in states), "not_requested")
    return {"status": overall, "items": items}


def actions(current: dict, changes: dict, minimum: int) -> list[str]:
    proposed = []
    first = current["first_pass"]
    if first["denominator"] > first["numerator"]:
        proposed.append("inspect_first_failure")
    error = current["repeat_error"]
    if error["numerator"]:
        proposed.append("test_recurrence")
    recovery = current["recovery"]
    if recovery["denominator"] > recovery["numerator"]:
        proposed.append("investigate_mismatch")
    if first["denominator"] < minimum or first["missing_first"] or first["pending"]:
        proposed.append("collect_first_pass")
    if error["checked_rows"] < minimum:
        proposed.append("record_error_families")
    if recovery["denominator"] < minimum:
        proposed.append("check_recovery")
    meters = current["usage"]["by_source"]
    if not meters:
        proposed.append("measure_usage")
    if any(m["missing_cost"] for m in meters.values()):
        proposed.append("verify_cost")
    if any(val["status"] in ("worse", "improved") for val in changes.values()):
        proposed.append("compare_like_for_like")
    return proposed


def insights(rows: list[dict], kind="observed", *, until=None, days=14, minimum=5, limits=None) -> dict:
    observations.validate_rows(rows)
    if type(days) is not int or not 1 <= days <= 3660 or type(minimum) is not int or minimum < 1:
        raise ValueError("Invalid window or sample size")
    # Default to the latest available day in this specific cohort. Show the
    # actual bounds so an old snapshot is never mistaken for today's activity.
    latest = max((r["date"] for r in rows if r["kind"] == kind), default=date.today().isoformat())
    stop = date.fromisoformat(until if until is not None else latest)
    if until is not None and stop.isoformat() != until:
        raise ValueError("Use an ISO calendar date")
    start = stop - timedelta(days=days - 1)
    current = metrics.summarize(rows, kind, start.isoformat(), stop.isoformat())
    previous = metrics.summarize(rows, kind, (start - timedelta(days=days)).isoformat(),
                                 (start - timedelta(days=1)).isoformat())
    changes = compare(current, previous, minimum)
    return {"schema_version": 1, "kind": kind, "days": days, "minimum": minimum,
            "current": current, "previous": previous, "changes": changes,
            "actions": actions(current, changes, minimum), "checks": gates(current, limits or {}, minimum)}


def review_queue(rows: list[dict], current: dict, cap: int = 10) -> dict:
    """Explicit local drill-down only. Never include these IDs in the HTML renderer."""
    from collections import defaultdict

    earlier, hits = defaultdict(int), defaultdict(list)
    rejected, mismatches = [], []
    eligible = [r for r in rows if r["kind"] == current["kind"] and r["date"] <= current["end"]]
    for row in sorted(eligible, key=lambda r: r["date"]):
        if row["date"] < current["start"]:
            for key in row.get("failures", []):
                earlier[key] += 1
            continue
        record = {"event": row["id"], "date": row["date"], "evidence": row["evidence"]}
        if row.get("acceptance") == {"attempt": 1, "result": "failed"}:
            rejected.append(record)
        if "resume" in row and row["resume"]["expected"] != row["resume"]["actual"]:
            mismatches.append(record)
        for key in row.get("failures", []):
            hits[key].append(record)
    groups = []
    for key, incidents in hits.items():
        repeated = len(incidents) - int(not earlier[key])
        if repeated:
            groups.append({"failure_key": key, "repeated": repeated, "prior": earlier[key],
                           "incidents": len(incidents), "latest": incidents[-1]})
    groups.sort(key=lambda item: (-item["repeated"], item["failure_key"]))
    return {"limit_per_list": cap, "recurring_families": len(groups), "recurring": groups[:cap],
            "failed_first_attempts": rejected[-cap:][::-1], "recovery_misses": mismatches[-cap:][::-1]}


def limit_value(value: str) -> Decimal:
    if not re.fullmatch(r"(?:0(?:\.\d{1,9})?|1(?:\.0{1,9})?)", value):
        raise argparse.ArgumentTypeError("Provide a fraction from 0 through 1, up to nine decimal places")
    return Decimal(value)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    metrics.source_args(parser)
    parser.add_argument("--days", type=int, default=14, help="Length of each adjacent window in calendar days")
    parser.add_argument("--until", help="Inclusive end, default: last event date in this cohort")
    parser.add_argument("--minimum", type=int, default=5, help="Minimum denominator per metric for a verdict")
    parser.add_argument("--min-first-pass", dest="first_pass", type=limit_value)
    parser.add_argument("--max-repeat-error", dest="repeat_error", type=limit_value)
    parser.add_argument("--min-recovery", dest="recovery", type=limit_value)
    parser.add_argument("--review-ids", action="store_true",
                        help="Include local event IDs, evidence hashes and recurring error keys in JSON only")
    parser.add_argument("--html", type=Path, help="Write a new offline HTML report, never overwrite")
    parser.add_argument("--lang", choices=("zh", "en", "ja", "ru"))
    args = parser.parse_args()
    bounds = {name: getattr(args, name) for name in POLICY if getattr(args, name) is not None}
    try:
        rows, kind = metrics.read_source(args)
        report = insights(rows, kind, until=args.until, days=args.days, minimum=args.minimum, limits=bounds)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, OverflowError):
        parser.error("Check source, observations, cohort, date bounds, limits and sample size")
    if args.html:
        if args.html.suffix.lower() != ".html":
            parser.error("Expected an unused .html path")
        if __package__:
            from .outcome_report import render
        else:
            from outcome_report import render
        try:
            root = None if args.stdin or args.demo else args.target
            content = render(report, report_language(root, args.lang))
            with args.html.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(content)
        except (OSError, ValueError):
            parser.error("Cannot create report. Choose an unused writable .html path")
    if args.review_ids:
        report["review"] = review_queue(rows, report["current"])
    print(json.dumps(report, indent=2, allow_nan=False))
    return int(report["checks"]["status"] in ("failed", "insufficient"))


if __name__ == "__main__":
    raise SystemExit(main())
