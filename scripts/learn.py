#!/usr/bin/env python3
"""Turn local check history into reviewable suggestions. This report never executes or installs anything."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

if __package__:
    from . import capture, feedback, metrics, observations, plan
    from .context import unique_keys
else:
    import capture
    import feedback
    import metrics
    import observations
    import plan
    from context import unique_keys


# A check name tells us where to investigate, never why a command actually failed.
AREAS = {
    "ui": "interface", "contract": "contract", "integration": "integration", "docs": "knowledge",
    "security": "access", "dependencies": "environment", "automation": "automation",
    "boundary": "validation", "data": "data", "recovery": "handoff", "rollback": "recovery",
    "regression": "regression",
}


def diagnose(row):
    if row["head"] != row["end_head"] or row["dirty"] != row["end_dirty"]:
        return "workspace_changed", "observed", "repeat_on_stable_input"
    if row["timed_out"]:
        return "timeout", "observed", "inspect_runtime_and_timeout"
    if row["output_sha256"] is None:
        return "missing_output", "observed", "inspect_output_capture"
    if row["formal"] and row["dirty"]:
        return "dirty_formal_check", "observed", "review_worktree"
    if row["result"] == "passed":
        return None, None, None
    if row["check"] in AREAS:
        return AREAS[row["check"]], "hypothesis", "reproduce_before_changing_rules"
    return "unknown", "unknown", "inspect_original_failure"


def proposal(scope, area, evidence, check=None):
    """A read-only draft; keep the evidence and its applicability attached."""
    suggestion = {
        "timeout": "Record the runtime prerequisites and a measured time budget before retrying.",
        "workspace_changed": "Separate concurrent writers and recheck against stable inputs.",
        "missing_output": "Isolate the process that holds the output stream open.",
        "dirty_formal_check": "Require an inspected, clean revision for the formal verdict.",
        "unknown": "Isolate one failing case and confirm its cause before proposing a change.",
        "recurring": "Reproduce the reported family on distinct inputs. Keep one regression fixture.",
    }.get(area, "Reproduce the failure in isolation and add a targeted regression fixture.")
    return {"scope": scope, "area": area, "evidence": evidence, "draft": suggestion,
            "verify": plan.EXPECT.get(check, plan.EXPECT["regression"]),
            "rollback": "Revert only the proposed change if the control case fails. Retain the original evidence.",
            "requires_review": True}


def streams(rows, state, limit):
    histories = defaultdict(list)
    for row in rows:
        key = observations.task_key(row["task"]), row["check"], row["formal"]
        histories[key].append(row)
    checks, proposals = [], []
    for (task, check, formal), history in sorted(histories.items()):
        last = history[-1]
        candidate = {**last, **state}
        streak = capture.retry_streak(history, candidate)
        stale = any(last[name] != state[name] for name in ("head", "dirty"))
        area, confidence, action = diagnose(last)
        scope = {"task": task, "check": check, "formal": formal, "head": last["head"], "bind": last["bind"]}
        failures = sum(r["result"] == "failed" for r in history)
        checks.append({**scope, "result": last["result"], "stale": stale,
                       "attempts": len(history), "failures": failures,
                       "streak": streak, "pause": streak >= limit, "area": area, "confidence": confidence,
                       "next": "review_new_inputs" if stale else action, "evidence": last["evidence"]})
        if area and not stale:
            examples = history[-min(streak or 1, 3):]
            proposals.append(proposal(scope, area, [r["evidence"] for r in examples], check))
    return checks, proposals


def recurrence(records):
    # A copied observation with the same evidence cannot establish a second incident.
    groups = defaultdict(dict)
    for event in sorted(records, key=lambda row: row["date"]):
        for key in event.get("failures", []):
            groups[key][event["evidence"]] = observations.task_key(event["task"])
    recurring, proposals = [], []
    for key, incidents in sorted(groups.items()):
        if len(incidents) > 1:
            evidence = list(incidents)[-3:]
            recurring.append({"failure": key, "incidents": len(incidents),
                              "tasks": len(set(incidents.values())), "evidence": evidence})
            proposals.append(proposal({"failure": key}, "recurring", evidence))
    return recurring, proposals


def tools(data, rows, selected):
    """User-supplied associations, never an assertion of causality or activation."""
    if (not isinstance(data, dict) or set(data) != {"schema_version", "tools"}
            or type(data["schema_version"]) is not int or data["schema_version"] != 1
            or not isinstance(data["tools"], list) or len(data["tools"]) > 256):
        raise ValueError
    seen, reports = set(), []
    index = {r["evidence"]: r for r in rows}
    for item in data["tools"]:
        if not isinstance(item, dict) or set(item) != {"type", "id", "evidence"}:
            raise ValueError
        observations._identifier(item["id"])
        identity = (item["type"], item["id"])
        ids = item["evidence"]
        if (item["type"] not in ("skill", "mcp") or identity in seen or not isinstance(ids, list)
                or any(not isinstance(i, str) or i not in index for i in ids) or len(set(ids)) != len(ids)):
            raise ValueError
        seen.add(identity)
        group = [index[i] for i in ids if selected(index[i])]
        counts = Counter(r["result"] for r in group)
        measured = {observations.task_key(r["task"]) for r in group if r["result"] != "pending"}
        status = "unmeasured" if not measured else "low_sample" if len(measured) < 3 else "observed"
        reports.append({"type": item["type"], "id": item["id"], "coverage": status,
                        "measured_tasks": len(measured), "runs": len(group), "pending": counts["pending"],
                        "passed": counts["passed"], "failed": counts["failed"],
                        "pass_rate": metrics.ratio(counts["passed"], len(group) - counts["pending"]),
                        "duration_ms": sum(r["duration_ms"] for r in group) if group else None})
    return reports


def report(rows, events, state, mapping, *, task=None, limit=3, demo=False):
    key = observations.task_key(task) if task else None

    def selected(item):
        return key is None or observations.task_key(item["task"]) == key

    kind = "demo" if demo else "observed"
    eligible = [r for r in events if r["kind"] == kind and selected(r)]
    checks, drafts = streams([r for r in rows if selected(r)], state, limit)
    recurring, additions = recurrence(eligible)
    pause = any(check["pause"] for check in checks)
    attention = drafts or additions or any(check["stale"] for check in checks)
    status = "pause" if pause else "review" if attention else "no_findings" if checks else "unknown"
    return {"schema_version": 1, "kind": kind, "status": status, "retry_limit": limit,
            "checks": checks, "recurring": recurring, "proposals": drafts + additions,
            "tools": tools(mapping, rows, selected) if mapping is not None else [],
            "tool_attribution": "declared" if mapping is not None else "unmeasured",
            "advisory_only": True, "authorized": False}


def read_mapping(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError
    with path.open("rb") as stream:
        raw = stream.read(plan.MAX_INPUT + 1)
    if len(raw) > plan.MAX_INPUT:
        raise ValueError
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)


def demo(limit):
    mapping = read_mapping(Path(__file__).resolve().parents[1] / "examples" / "learn.json")
    state = {"head": "a" * 40, "dirty": False}
    rows = [{**state, "end_head": state["head"], "end_dirty": False, "formal": False, "task": "DEMO-1",
             "check": "contract", "bind": "c" * 64, "evidence": str(i) * 64, "result": "failed",
             "exit_code": 1, "output_sha256": "b" * 64, "duration_ms": 40, "timed_out": False}
            for i in range(1, 4)]
    events = [{"task": r["task"], "date": "2026-01-01", "kind": "demo",
               "evidence": r["evidence"], "failures": ["contract-change"]} for r in rows]
    return report(rows, events, state, mapping, limit=limit, demo=True)


def main(argv=None):
    parser = capture.Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, help="Git root with local checks and observations")
    parser.add_argument("--task", help="Limit findings to one task")
    parser.add_argument("--demo", action="store_true", help="Use simulated history")
    parser.add_argument("--tools", type=Path, help="JSON mapping from a Skill or MCP to local check evidence")
    parser.add_argument("--retry-limit", type=int, default=3, help="Consecutive matching bound failures")
    parser.add_argument("--strict", action="store_true", help="Exit 1 if any selected retry stream should pause")
    try:
        args = parser.parse_args(argv)
        if args.retry_limit <= 0:
            raise ValueError
        if args.demo:
            if args.tools or args.target or args.task is not None:
                raise ValueError
            result = demo(args.retry_limit)
        else:
            if args.task is not None:
                observations._identifier(args.task)
            root = (args.target or Path(".")).resolve(strict=True)
            state = capture.state(root)
            rows = feedback.journal(root)
            events = observations.load(root)
            mapping = read_mapping(args.tools) if args.tools else None
            result = report(rows, events, state, mapping, task=args.task, limit=args.retry_limit)
            if (capture.state(root) != state or feedback.journal(root) != rows or observations.load(root) != events):
                raise ValueError
    except (ValueError, TypeError, RuntimeError, OSError):
        print(json.dumps({"status": "blocked", "code": "check-arguments-git-root-and-local-evidence"}))
        return 2
    print(json.dumps(result, indent=2))
    return int(args.strict and result["status"] == "pause")


if __name__ == "__main__":
    raise SystemExit(main())
