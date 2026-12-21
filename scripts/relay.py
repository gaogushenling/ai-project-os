#!/usr/bin/env python3
"""Produce or verify a read-only handoff packet from the receiving project's current files."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

if __package__:
    from .coordination import EXTRA
    from . import context
    from ._common import REQUIRED_ROUTE_GATES, plain_target
    from .find_handoffs import file_digest, find_handoffs, portable_path, safe_text
else:
    from coordination import EXTRA
    import context
    from _common import REQUIRED_ROUTE_GATES, plain_target
    from find_handoffs import file_digest, find_handoffs, portable_path, safe_text

PROTOCOL = "ai-project-os/relay/v1"
SCHEMA = Path(__file__).resolve().parents[1] / "protocol" / "relay-v1.schema.json"
MAX_PACKET = 1024 * 1024
RELAY_GATES = {
    **REQUIRED_ROUTE_GATES,
    "resume": {"check_latest_task_evidence", "reconfirm_scope_from_current_instructions"},
}


def routed_file(root: Path, name: str) -> Path:
    # Check the declared path before resolution. No indirect reads through links.
    path = plain_target(root, Path(portable_path(name)))
    if not path.is_file():
        raise ValueError("Missing routed input")
    return path


def latest(root: Path, task: str, *, returns=None) -> tuple[str, dict | None, dict | None]:
    records = find_handoffs(root, task, 1, returns=returns)
    if not records:
        return "missing", None, None
    record = records[0]
    source = {"path": record["path"], "line": record["line"]}
    evidence = record.get("evidence")
    if not evidence:
        return "legacy", source, None  # Keep arbitrary prose in the local log.
    if "result" not in evidence:
        return "unavailable", source, None
    status = evidence["status"]
    if status == "unchanged":
        status = "current" if evidence["result"] == "passed" else evidence["result"]
    report = {
        "summary": record["summary"], "why": evidence.get("why"), "tried": evidence.get("tried", []),
        **evidence,
    }
    return status, source, report


def packet(root: Path, task: str, actions: list[str], budget: int) -> dict:
    """Never choose task, gates, paths or commands from a packet supplied by another tool."""
    root = root.resolve(strict=True)
    safe_text(task)
    if not re.fullmatch(r"[\w#][\w.#/-]{0,127}", task):
        raise ValueError("Expected an exact task key")
    if not actions or "resume" in actions or type(budget) is not int or not 1 <= budget < 2**53:
        raise ValueError("Choose the actual action routes and a positive budget")
    plan = context.plan(root, None, ["resume", *actions],
                        resolve=routed_file, require_gates=RELAY_GATES)
    for value in [*plan["routes"], *plan["gates"]]:
        safe_text(value)
    inputs = {item["path"]: file_digest(root, item["path"]) for item in plan["files"]}
    status, source, report = latest(root, task)
    # Preserve the closed Relay v1 wire schema. Coordination metadata is
    # available locally via resume and board. The selected source binds the round.
    if report:
        report = {k: v for k, v in report.items() if k not in EXTRA}
    return {
        "protocol": PROTOCOL, "task": task, "status": status,
        "source": source, "report": report, "routes": plan["routes"], "gates": plan["gates"],
        "requires_confirmation": plan["requires_confirmation"], "context_sha256": inputs,
        "budget": context.budget_plan(plan["files"], budget),
    }


def canonical(value: object) -> str:
    # Object order does not matter. JSON booleans must never compare equal to integers.
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def incoming() -> str:
    data = sys.stdin.buffer.read(MAX_PACKET + 1)
    if len(data) > MAX_PACKET:
        raise ValueError("Packet too large")
    value = json.loads(data.decode("utf-8-sig"), object_pairs_hook=context.unique_keys)
    if not isinstance(value, dict) or value.get("protocol") != PROTOCOL:
        raise ValueError("Unsupported packet version")
    return canonical(value)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."), help="Receiving collaboration root")
    parser.add_argument("--task", help="Exact task ID, supplied independently of the incoming packet")
    parser.add_argument("--route", action="append", help="Current action route, repeat to combine gates")
    parser.add_argument("--budget", type=int, default=4000, help="Estimated tokens per reading batch")
    parser.add_argument("--schema", action="store_true", help="Print the v1 JSON Schema and exit")
    parser.add_argument("--require-current", action="store_true", help="Exit 1 unless the latest pass still matches")
    parser.add_argument("--verify-stdin", action="store_true",
                        help="Require an identical v1 packet on stdin AND a current local report")
    args = parser.parse_args()
    if args.schema:
        if args.task or args.route or args.verify_stdin or args.require_current:
            parser.error("Use --schema on its own")
        print(SCHEMA.read_text(encoding="utf-8"), end="")
        return 0
    if not args.task or not args.route:
        parser.error("Provide --task and at least one --route (resume is included automatically)")
    try:
        expected = incoming() if args.verify_stdin else None
        current = packet(args.target, args.task, args.route, args.budget)
        data = canonical(current)
        if len(data) >= MAX_PACKET - 2:
            raise ValueError("Packet too large")
    except (OSError, ValueError, TypeError, RecursionError, RuntimeError):
        parser.error("Check packet version and size, task ID, action routes, budget and local project inputs")
    if expected is not None and expected != data:
        print("Packet mismatch. Read the current local relay and review its gates.", file=sys.stderr)
        return 1
    print(data)
    return int((args.require_current or args.verify_stdin) and current["status"] != "current")


if __name__ == "__main__":
    raise SystemExit(main())
