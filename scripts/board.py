#!/usr/bin/env python3
"""Read one Relay v1 report per declared task. Never execute a plan or grant approval."""

from __future__ import annotations

import argparse
from collections import defaultdict
from graphlib import TopologicalSorter
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import unicodedata

if __package__:
    from . import coordination
    from . import capture, feedback, handoff, metrics, observations, plan, relay
    from ._common import RECORD_LANGUAGES, plain_target, report_language
    from .find_handoffs import LOGS, MAX_FILES, portable_path, safe_text, unique_keys
    from .board_report import localize_example, markdown
else:
    import coordination
    import capture, feedback, handoff, metrics, observations, plan, relay
    from _common import RECORD_LANGUAGES, plain_target, report_language
    from find_handoffs import LOGS, MAX_FILES, portable_path, safe_text, unique_keys
    from board_report import localize_example, markdown


MAX_PLAN_BYTES = 256 * 1024
MAX_TASKS = 64


class PlanError(ValueError):
    """Only fixed, non-sensitive messages can be shown on stderr."""


def require(condition, reason):
    if not condition:
        raise PlanError(reason)


def task_id(value):
    safe_text(value)
    require(re.fullmatch(r"[\w#][\w.#/-]{0,127}", value), "Invalid task ID")
    return value


def path_key(path):
    # A plan can be shared between case-sensitive and case-insensitive systems.
    return unicodedata.normalize("NFC", path).casefold()


def paths(items):
    require(isinstance(items, list) and len(items) <= MAX_FILES, "Expected at most 32 file paths")
    names = [portable_path(name) for name in items]
    require(len(set(map(path_key, names))) == len(names), "Duplicate file path in task")
    return names


def parse_plan(data):
    require(isinstance(data, dict) and set(data) == {"schema_version", "task", "goal", "tasks"}
            and type(data["schema_version"]) is int and data["schema_version"] == 1,
            "Expected board schema version 1 with task, goal and tasks")
    parent = task_id(data["task"])
    safe_text(data["goal"])
    items = data["tasks"]
    require(isinstance(items, list) and 1 <= len(items) <= MAX_TASKS, "Expected 1 to 64 tasks")
    tasks = {}
    for item in items:
        require(isinstance(item, dict) and set(item) - {"depends_on"} ==
                {"id", "owner", "check", "files", "writes"}, "Check required fields in each task")
        key = task_id(item["id"])
        require(key != parent and key not in tasks, "Parent and child IDs must be distinct")
        safe_text(item["owner"])
        safe_text(item["check"])
        files, writes = paths(item["files"]), paths(item["writes"])
        require(files and set(writes).issubset(files), "Declare files including all writes")
        deps = item.get("depends_on", [])
        require(isinstance(deps, list) and len(deps) < MAX_TASKS and
                len(set(map(task_id, deps))) == len(deps), "Invalid dependencies")
        tasks[key] = {**item, "files": files, "writes": writes, "depends_on": deps}
    graph = {key: item["depends_on"] for key, item in tasks.items()}
    require(all(dep in tasks for deps in graph.values() for dep in deps), "Unknown dependency")
    return tasks, tuple(TopologicalSorter(graph).static_order())


def usage(root, tasks, budget):
    # Local data stays opt-in. Count a meter exactly once and never fold in replays.
    keys = [observations.task_key(key) for key in tasks]
    require(len(set(keys)) == len(keys), "Task IDs alias the same usage stream")
    meters = defaultdict(list)
    for row in observations.load(root):
        if row["kind"] == "observed" and "usage" in row:
            meters[observations.task_key(row["task"])].append(row["usage"])
    groups = defaultdict(list)
    for key in keys:
        for meter in meters[key]:
            groups[meter["source"]].append(meter)
    # The client and the provider may be reporting the very same work.
    totals = {source: metrics.utilization(group) for source, group in sorted(groups.items())}
    return {"by_source": totals, "token_budget": budget,
            "budget_reached": [key for key, total in totals.items()
                               if budget is not None and total["tokens"] >= budget],
            "unmetered": [key for key, stream in zip(tasks, keys) if not meters[stream]]}


def log_versions(root):
    versions = {}
    for path in (root / LOGS).iterdir():
        if path.suffix.lower() == ".md" and len(path.stem) == 10:
            info = plain_target(root, LOGS / path.name).stat()
            versions[path.name] = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
    return versions


def measured_tasks(root):
    # Old handoff-only workspaces and the offline demo need no Git checkout.
    # A writer lock or damaged local ledger cannot be treated as absent evidence.
    require(not plain_target(root, capture.LOCK).exists(), "A check is running. Retry after it finishes.")
    if not plain_target(root, capture.LEDGER).exists():
        return {}, None
    rows = feedback.journal(root)
    return {observations.task_key(entry["task"]): entry["evidence"] for entry in rows}, rows[-1]["evidence"] if rows else None


def measurement(root, key, measured, routes, action, risks):
    if observations.task_key(key) not in measured:
        return {"status": "unknown", "next_step": "run_checks", "authorized": False,
                "requires_confirmation": None, "formal": None, "checks": {}}
    # Recompute the binding from the recipient's routes and workspace. Only
    # summaries leave the local journal, never command output or diagnostic IDs.
    report = feedback.review(root, key, routes, action=action, risks=risks)
    return {"status": report["status"], "next_step": report["next_step"], "authorized": False,
            "requires_confirmation": report["requires_confirmation"], "formal": report["formal"],
            "checks_sha256": plan.digest([report["bind"], report["checks"], report["formal"],
                                         measured[observations.task_key(key)]]),
            "checks": {entry["id"]: entry["state"] for entry in report["checks"]}}


def snapshot(root, tasks, routes, action, risks):
    # A writer can append a failure to an earlier task while we are checking
    # another. Retry the entire set once instead of mixing log generations.
    for _ in range(2):
        before = log_versions(root)
        measured, generation = measured_tasks(root)
        rows = {}
        for key, item in tasks.items():
            row = inspect_task(root, item)
            row["feedback"] = measurement(root, key, measured, routes, action, risks)
            rows[key] = row
        # The last evidence digest covers the entire append-only chain.
        latest, final = measured_tasks(root)
        require(measured.keys() <= latest.keys(), "Local checks disappeared during inspection")
        if before == log_versions(root) and generation == final:
            return rows
    raise PlanError("Logs changed during inspection. Retry after the writers finish.")


def inspect_task(root, item):
    returns = {}
    status, source, report = relay.latest(root, item["id"], returns=returns)
    report = report or {}
    if report and (report["check"] != item["check"] or not set(item["files"]) <= report["files"].keys()):
        status = "mismatch"
    risks = set().union(*(plan.infer(name) for name in item["files"]))
    return {**item, "status": status, "source": source, "summary": report.get("summary"),
            "next": report.get("next") or None, "changed_files": report.get("changed_files", []),
            "unavailable_files": report.get("unavailable_files", []),
            "report_sha256": hashlib.sha256(relay.canonical(report).encode()).hexdigest() if report else None,
            "owner": report.get("owner", item["owner"]), "rework_from": [], "_returns": returns,
            **{name: report.get(name) for name in sorted(coordination.EXTRA - {"owner"})},
            "suggested_checks": sorted(risks)}


def position(row):
    # Same ordering as Relay: dated log, then line. No filesystem timestamps.
    source = row["source"]
    return source["path"], source["line"]


def build(root, data, *, include_usage=False, token_budget=None, routes=None, action="change",
          risks=None, require_verified=False):
    tasks, order = parse_plan(data)
    writers = defaultdict(list)
    for key, item in tasks.items():
        for name in item["writes"]:
            writers[path_key(name)].append(key)
    conflicts = [{"file": name, "tasks": ids} for name, ids in sorted(writers.items()) if len(ids) > 1]
    disputed = {key for conflict in conflicts for key in conflict["tasks"]}
    rows = snapshot(root, tasks, routes or ["verify"], action, risks)
    coordination.returns(rows, order, require, position)
    for key in order:
        row = rows[key]
        row["blocked_by"] = [dep for dep in row["depends_on"] if not rows[dep]["current"]]
        row["conflict"] = key in disputed
        if row["status"] == "current" and not row["blocked_by"]:
            if any(position(row) < position(rows[dep]) for dep in row["depends_on"]):
                row["status"] = "outdated"
        check = row["feedback"]["status"]
        eligible = check == "verified" or (check == "unknown" and not require_verified)
        row["current"] = eligible and row["status"] == "current" and not row["blocked_by"] and not row["conflict"]
    result = {"schema_version": 1, "task": data["task"], "goal": data["goal"], "advisory_only": True,
              "require_verified": require_verified,
              "status": "ready_for_review" if all(row["current"] for row in rows.values()) else "blocked",
              "tasks": list(rows.values()), "conflicts": conflicts,
              "attention": [{"task": key, "owner": row["owner"],
                             "reason": "rework" if row["rework_from"] else row["event"] or row["status"]}
                            for key, row in rows.items()
                            if row["rework_from"] or row["event"] or row["status"] == "failed"],
              "actionable": [key for key, row in rows.items()
                             if row["event"] not in coordination.WAITING
                             and not row["current"] and not row["blocked_by"] and not row["conflict"]]}
    if include_usage or token_budget is not None:
        result["usage"] = usage(root, tasks, token_budget)
    return result


def demo(lang, *, require_verified=False):
    """Replay two simulated handoffs. Never look up a project in the caller's directory."""
    path = Path(__file__).resolve().parents[1] / "examples" / "board.json"
    data = json.loads(path.read_bytes(), object_pairs_hook=unique_keys)
    next_step = localize_example(data, lang)
    with tempfile.TemporaryDirectory(prefix="aios-board-") as tmp:
        root = Path(tmp).resolve()
        (root / LOGS).mkdir(parents=True)
        tasks, _ = parse_plan(data)
        for item in tasks.values():
            for name in item["files"]:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch()
        for key, result in (("EXPORT-1-ui", "pending"), ("EXPORT-1-api", "passed")):
            item = tasks[key]
            handoff.record_handoff(root, key, "Simulated report", item["files"], item["check"], result,
                                   next_step if result == "pending" else "")
        return {**build(root, data, require_verified=require_verified), "source": "demo"}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true", help="Try simulated handoffs in a temporary project")
    mode.add_argument("--plan", type=Path, help="Explicit local JSON file, relative to the caller")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--lang", choices=RECORD_LANGUAGES)
    parser.add_argument("--require-current", action="store_true", help="Exit 1 when any declared item blocks review")
    parser.add_argument("--require-verified", action="store_true",
                        help="Also block missing local checks. Exit 1 unless all tasks are verified and current")
    parser.add_argument("--route", action="append", help="Receiver's feedback route(s), default verify")
    parser.add_argument("--action", choices=sorted(plan.ACTIONS), help="Feedback action, default change")
    parser.add_argument("--risk", choices=sorted(plan.RISKS), action="append", help="Repeat declared feedback risks")
    parser.add_argument("--usage", action="store_true", help="Include observed local usage of these task IDs")
    parser.add_argument("--token-budget", type=int, help="Warn when observed tokens reach this advisory limit")
    args = parser.parse_args()
    if args.token_budget is not None and args.token_budget < 1:
        parser.error("Expected a positive token budget")
    if args.demo and (args.target or args.usage or args.token_budget or args.route or args.action or args.risk):
        parser.error("Demo mode does not read a target or its usage")
    root = None
    if args.demo:
        result = demo(args.lang or 'zh', require_verified=args.require_verified)
    else:
        root = args.target or Path(".")
        try:
            result = from_file(args, root)
        except PlanError as exc:
            parser.error(str(exc))
        except (ValueError, TypeError, OSError, RuntimeError, KeyError):
            parser.error("Check plan fields, distinct IDs, acyclic dependencies, file paths, routes and local records")
    print(markdown(result, report_language(root, args.lang)) if args.format == "markdown"
          else json.dumps(result, ensure_ascii=False, indent=2))
    return int((args.require_current or args.require_verified) and result["status"] != "ready_for_review")


def from_file(args, root):
    require(args.plan.is_file(), "Expected a regular plan file")
    with args.plan.open("rb") as stream:
        raw = stream.read(MAX_PLAN_BYTES + 1)
    require(len(raw) <= MAX_PLAN_BYTES, "Plan exceeds 256 KiB")
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    return build(root.resolve(strict=True), data, include_usage=args.usage, token_budget=args.token_budget,
                 routes=args.route, action=args.action or "change", risks=args.risk,
                 require_verified=args.require_verified)


if __name__ == "__main__":
    sys.exit(main())
