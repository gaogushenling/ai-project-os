#!/usr/bin/env python3
"""Compare an independent expected state with a fresh Relay v1 read. Preview by default."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

if __package__:
    from . import observations, relay
else:
    import observations
    import relay


STATES = ("missing", "legacy", "unavailable", "changed", "failed", "pending", "current")
KINDS = ("replay", "observed")


def check(root: Path, *, task: str, routes: list[str], expect: str, event: str,
          budget: int = 4000, kind: str = "replay", apply: bool = False) -> dict:
    """Record a status comparison, including mismatches. A match never grants authorization."""
    if expect not in STATES or kind not in KINDS:
        raise ValueError("Invalid observation options")
    if re.search(r"(?<![a-z0-9])" + re.escape(task) + r"(?![a-z0-9])", event, re.IGNORECASE):
        raise ValueError("Use an opaque event ID independent of the task key")

    packet = relay.packet(root, task, routes, budget)
    actual = packet["status"]
    data = relay.canonical(packet).encode("ascii")
    if actual not in STATES or len(data) >= relay.MAX_PACKET - 2:
        raise ValueError("Unsupported or oversized packet")

    row = {
        "v": 1, "id": event, "date": datetime.now(timezone.utc).date().isoformat(), "kind": kind,
        "task": observations.task_key(task),
        "evidence": hashlib.sha256(data).hexdigest(),
        "resume": {"expected": expect, "actual": actual},
    }
    result = observations.observe(root, row, apply=apply)
    return {"status": result["status"], "matched": actual == expect, "observation": row}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # Argument errors can contain private task IDs and untrusted file names.
        raise ValueError("Invalid arguments")


def main(argv=None) -> int:
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."))
    parser.add_argument("--task", required=True, help="Exact task key, hashed in the observation")
    parser.add_argument("--route", dest="routes", required=True, action="append",
                        help="Action route, repeat to combine gates. Resume is automatic")
    parser.add_argument("--expect", choices=STATES, required=True,
                        help="State established independently before reading this handoff")
    parser.add_argument("--event", required=True, help="Unique opaque event ID unrelated to the task key")
    parser.add_argument("--budget", type=int, default=4000)
    parser.add_argument("--kind", choices=KINDS, default="replay",
                        help="Use observed only for a live recovery with independent ground truth")
    parser.add_argument("--apply", action="store_true", help="Record the outcome even if it differs from --expect")
    try:
        args = vars(parser.parse_args(argv))
        result = check(args.pop("target"), **args)
    except observations.ObservationError as error:
        print(json.dumps({"status": "blocked", "code": str(error)}))
        return 2
    except (ValueError, TypeError, KeyError, RuntimeError, OSError):
        print(json.dumps({"status": "blocked", "code": "invalid-request-or-input"}))
        return 2
    print(json.dumps(result))
    return 0 if result["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
