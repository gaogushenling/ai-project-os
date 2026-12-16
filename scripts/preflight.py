#!/usr/bin/env python3
"""Check proposed facts against scoped local rules on stdin. Never execute advice or grant permission."""

from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import re
import sys

if __package__:
    from .context import unique_keys
    from .find_handoffs import safe_text
    from .observations import _identifier, _number
else:
    from context import unique_keys
    from find_handoffs import safe_text
    from observations import _identifier, _number


DEMO = Path(__file__).resolve().parents[1] / "examples" / "preflight.json"
MAX_BYTES = 4 * 1024 * 1024
SCOPE = ("repo", "platform", "action")
MAX_AGE_DAYS = 90
QUIET_AFTER = 3


def _fields(item, expected: set[str]) -> None:
    if not isinstance(item, dict) or set(item) != expected:
        raise ValueError("Check required fields and remove unknown keys")


def _day(value) -> date:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected a calendar date")
    return date.fromisoformat(value)


def _facts(items, *, required=False) -> None:
    if not isinstance(items, dict) or (required and not items):
        raise ValueError("Expected facts or nonempty conditions")
    for key, value in items.items():
        _identifier(key)
        if type(value) is bool or (value is None and not required):
            continue
        if type(value) is int:
            _number(value)
        else:
            safe_text(value)


def learn(history: list, as_of: date) -> dict:
    """Each run represents an independent check, with retries in event order."""
    if not isinstance(history, list):
        raise ValueError("Expected a history array")
    runs, evidence = set(), set()
    previous = last_failure = last_verified = last_result = None
    incidents = recurrences = streak = 0
    current_run = failure_state = None
    clean = True
    state = "unknown"
    # Reopening an issue requires evidence of a verified recovery between incidents.
    recovered = False
    for event in history:
        _fields(event, {"run", "date", "result", "evidence"})
        day, run, verdict, digest = (_day(event["date"]), event["run"], event["result"], event["evidence"])
        _identifier(run)
        if day > as_of or (previous is not None and day < previous):
            raise ValueError("History must be in date order through the evaluation date")
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest) or digest in evidence:
            raise ValueError("Expected a distinct SHA-256 digest per event within a rule")
        if verdict not in ("passed", "failed", "unknown"):
            raise ValueError("Unknown verdict")
        evidence.add(digest)
        new_run = run != current_run
        if new_run:
            if run in runs:
                raise ValueError("Retries of one run must be contiguous")
            runs.add(run)
            current_run = run
            failure_state = None
            clean = True
        if verdict == "failed":
            if failure_state is None:
                incidents += 1
                failure_state = "first" if incidents == 1 else "repeated"
                if recovered:
                    failure_state = "recurred"
                recurrences += int(recovered)
            state = failure_state
            recovered = False
            last_failure = day
        elif verdict == "passed":
            recovered = incidents > 0
            last_verified = day
            state = "verified"
        else:
            state = "unknown"
        if verdict != "passed":
            clean = False
            streak = 0
        elif clean and new_run:
            streak += 1
        previous, last_result = day, verdict

    age = (as_of - previous).days if previous else None
    if age is not None and age > MAX_AGE_DAYS:
        state = "stale"
    elif streak >= QUIET_AFTER:
        state = "quiet"
    return {
        "state": state, "incidents": incidents, "retries": len(history) - len(runs),
        "recurrences": recurrences, "success_streak": streak, "age_days": age,
        "last_seen": previous.isoformat() if previous else None, "last_result": last_result,
        "last_verified": last_verified.isoformat() if last_verified else None,
        "last_failure": last_failure.isoformat() if last_failure else None,
        "evidence": history[-1]["evidence"] if history else None,
    }


def _check(rule: dict, facts: dict, learned: dict) -> dict:
    missing, violations = [], []
    for field, expected in sorted(rule["require"].items()):
        actual = facts.get(field)
        if actual is None:
            missing.append(field)
        elif type(actual) is not type(expected) or (actual < expected if type(expected) is int else actual != expected):
            violations.append(field)

    if violations:
        status, step = "stop", "correct_facts"
    elif missing:
        status, step = "review", "collect_evidence"
    elif learned["state"] not in ("verified", "quiet"):
        status, step = "review", "revalidate"
    else:
        status, step = "ready", "quiet" if learned["state"] == "quiet" else "monitor"
    return {
        "id": rule["id"], "status": status, "next_step": step, **learned,
        "missing": missing, "violations": violations, "advice": rule["advice"] if step != "quiet" else None,
    }


def evaluate(payload: dict) -> dict:
    """Require all matching rules. An uncovered action needs review."""
    _fields(payload, {*SCOPE, "as_of", "facts", "rules"})
    as_of = _day(payload["as_of"])
    for key in SCOPE:
        _identifier(payload[key])
    _facts(payload["facts"])
    rules = payload["rules"]
    if not isinstance(rules, list):
        raise ValueError("Expected a rules array")
    checks, ids = [], set()
    for rule in rules:
        _fields(rule, {*SCOPE, "id", "require", "advice", "history"})
        _identifier(rule["id"])
        if rule["id"] in ids:
            raise ValueError("Duplicate rule ID")
        ids.add(rule["id"])
        for key in SCOPE:
            if rule[key] != "*":
                _identifier(rule[key])
        _facts(rule["require"], required=True)
        safe_text(rule["advice"])
        learned = learn(rule["history"], as_of)
        if all(rule[key] in ("*", payload[key]) for key in SCOPE):
            checks.append(_check(rule, payload["facts"], learned))
    checks.sort(key=lambda check: check["id"])
    statuses = {check["status"] for check in checks}
    status = "stop" if "stop" in statuses else "ready" if statuses == {"ready"} else "review"
    return {"as_of": as_of.isoformat(), "status": status, "matched": len(checks), "total": len(rules),
            "checks": checks}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--stdin", action="store_true", help="Read one UTF-8 JSON object (default)")
    group.add_argument("--demo", action="store_true", help="Use examples/preflight.json")
    parser.add_argument("--strict", action="store_true", help="Exit 1 for stop, review or no matching rule")
    args = parser.parse_args(argv)
    try:
        if args.demo:
            with DEMO.open("rb") as source:
                raw = source.read(MAX_BYTES + 1)
        else:
            raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("Input too large")
        report = evaluate(json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys))
    except (ValueError, TypeError, RecursionError, OSError):
        parser.error("Check preflight JSON, scope, conditions and dated history against examples/preflight.json")
    print(json.dumps({"demo": args.demo, **report}, indent=2))
    return 1 if args.strict and report["status"] != "ready" else 0


if __name__ == "__main__":
    raise SystemExit(main())
