#!/usr/bin/env python3
"""Poll local board/flow state once. No subscriptions, writes, HTTP or action dispatch."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

if __package__:
    from . import board, coordination, flow
    from .plan import digest
else:
    import board, coordination, flow
    from plan import digest


_BASE = {"schema_version": 1, "advisory_only": True, "authorized": False}
_HANDOFF = {"current", "changed", "missing", "failed", "pending", "mismatch", "outdated", "legacy",
            "unavailable", "rework"}
_FEEDBACK = {"verified", "unknown", "stop", "review", "incomplete"}
_STATES = {"current", "waiting", "paused", "needs_review", "conflict", "rework", "pending"}


def _error(code: str) -> dict:
    # A failed poll must never advance the cursor or emit a partial task set.
    return {**_BASE, "kind": "snapshot", "status": "error", "error": code, "digest": None, "events": []}


def _exportable(key: str) -> bool:
    # Board IDs may include slash-separated names. Even explicit ID export is narrower.
    board.task_id(key)
    return bool(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", key) and not re.match(
        r"(?:gh[pousr]_|github_pat_|glpat-|sk[-_]|AKIA|ASIA|xox[a-z]-)", key, re.I))


def _event(source: str, parent: str, row: dict, include_ids: bool) -> dict:
    """Hash local evidence, but only emit known enums, booleans and opaque references."""
    key = board.task_id(row["id"])
    task_ref = "task-" + digest(["ai-project-os/events/task/v1", parent, key])
    feedback = row["feedback"]["status"]
    if (row["status"] not in _HANDOFF or feedback not in _FEEDBACK or row["state"] not in _STATES
            or row["event"] not in (*coordination.EVENTS, None)
            or type(row["current"]) is not bool or type(row["conflict"]) is not bool):
        raise ValueError("Unsupported local state")
    state = {"status": row["status"], "state": row["state"], "feedback": feedback, "current": row["current"],
             "coordination": row["event"], "blocked": bool(row["blocked_by"]), "conflict": row["conflict"]}
    # Repeating the same handoff on another log line is not itself a state change.
    # A new verdict, evidence, check result or review binding is.
    fields = ("report_sha256", "attempt", "review_key", "review_required", "review_stale", "reviewed_by",
              "feedback", "check", "owner", "role", "skills", "mcp", "deliverable", "files", "writes", "depends_on")
    evidence = {name: row.get(name) for name in fields}
    fingerprint = digest(["ai-project-os/events/content/v1", state, evidence, sorted(row["blocked_by"]),
                          sorted(row["rework_from"])])
    event_id = digest(["ai-project-os/events/event/v1", source, task_ref, fingerprint])
    event = {**_BASE, "kind": "task.state", "source": source, "task_ref": task_ref, "event_id": event_id,
             "fingerprint": fingerprint, **state}
    if include_ids:
        event["task_id"] = key
    return event


def poll(root: Path, plan: Path, *, since: str | None = None, include_ids: bool = False,
         require_verified: bool = False) -> dict:
    """A matching cursor suppresses the entire batch. Otherwise replace the previous snapshot."""
    if since is not None and (not isinstance(since, str) or not re.fullmatch("[a-f0-9]{64}", since)):
        return _error("invalid-cursor")
    if type(require_verified) is not bool:
        return _error("invalid-input")
    if type(include_ids) is not bool:
        return _error("unsafe-id")
    try:
        if any(p.absolute().anchor.startswith(("\\\\", "//")) for p in (root, plan)):
            return _error("invalid-input")
        data = flow.read(plan)
        if not isinstance(data, dict):
            return _error("invalid-input")
        source = "flow" if "stages" in data else "board"
        report = flow.build(root.resolve(strict=True), data, require_verified=require_verified)
        rows = report["tasks"]
        if include_ids and any(not _exportable(row["id"]) for row in rows):
            return _error("unsafe-id")
        events = [_event(source, report["task"], row, include_ids) for row in rows]
        events.sort(key=lambda event: event["task_ref"])
        if not events or len({event["task_ref"] for event in events}) != len(events):
            return _error("invalid-input")
        cursor = digest(["ai-project-os/events/snapshot/v1", require_verified, events])
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, OverflowError):
        return _error("invalid-input")
    return {**_BASE, "kind": "snapshot", "source": source, "require_verified": require_verified, "digest": cursor, "count": len(events),
            "status": "unchanged" if since == cursor else "changed", "events": [] if since == cursor else events}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", required=True, type=Path)
    parser.add_argument("--plan", required=True, type=Path, help="Local board/flow plan, relative to the caller")
    parser.add_argument("--require-verified", action="store_true", help="Match the strict local evidence gate")
    parser.add_argument("--since", help="Digest of the last successfully consumed snapshot")
    parser.add_argument("--include-ids", action="store_true", help="Also export short, validated task IDs")
    parser.add_argument("--format", choices=("json", "jsonl"), default="json")
    args = parser.parse_args(argv)
    snapshot = poll(args.target, args.plan, since=args.since, include_ids=args.include_ids,
                    require_verified=args.require_verified)
    if args.format == "jsonl":
        # Only commit a new cursor after receiving the final snapshot line.
        for event in snapshot.pop("events"):
            print(json.dumps(event, sort_keys=True))
        print(json.dumps(snapshot, sort_keys=True))
    else:
        print(json.dumps(snapshot, indent=2, sort_keys=True))
    return 2 if snapshot["status"] == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
