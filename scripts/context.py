#!/usr/bin/env python3
"""Plan context from project routes without reading or printing routed file bodies."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path, PureWindowsPath

ROUTES = "docs/ai/routes.json"
ENTRY = ("AGENTS.md", ".agents/skills/project-memory/SKILL.md", ROUTES, "docs/ai/project.json")


def matches(task: str, signal: str) -> bool:
    """Match whole English words, including phrases adjacent to Chinese text."""
    term = signal.strip().casefold()
    left = r"(?<![a-z0-9_])" if re.match(r"[a-z0-9_]", term) else ""
    right = r"(?![a-z0-9_])" if re.search(r"[a-z0-9_]$", term) else ""
    pattern = r"\s+".join(map(re.escape, term.split()))
    return bool(term and re.search(left + pattern + right, task.casefold()))


def unique_keys(pairs: list[tuple]) -> dict:
    result = dict(pairs)
    if len(pairs) != len(result):
        raise ValueError("Duplicate JSON keys")
    return result


def local_file(root: Path, name: str) -> Path:
    if PureWindowsPath(name).anchor:
        raise ValueError("Expected project-relative paths")
    path = (root / name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("Missing file or path outside the project")
    return path


def validate(route: dict) -> None:
    if not isinstance(route, dict) or "read" not in route:
        raise ValueError("Missing route read list")
    for field in ("read", "signals", "gates"):
        terms = route.get(field, [])
        if not isinstance(terms, list) or any(not isinstance(s, str) or not s.strip() for s in terms):
            raise ValueError("Expected lists of non-blank strings")
    if not isinstance(route.get("requires_confirmation", False), bool):
        raise ValueError("Invalid confirmation flag")


def select(routes: dict, task: str) -> list[str]:
    if not task.strip():
        raise ValueError("Expected a task description")
    # Older templates list "continue work" and "继续处理" but omit numbered handoffs.
    numbered_resume = re.search(
        r"(?i)(?:\bcontinue\s+|继续[^\n，。]{0,24}?)(?:#\d+|[a-z][a-z0-9_]*-\d+)(?![a-z0-9_])",
        task,
    )
    scores = {}
    for name, route in routes.items():
        hits = {s.casefold() for s in route.get("signals", []) if matches(task, s)}
        if name == "resume" and (numbered_resume or "继续处理" in task or "续办" in task):
            hits.add("resume")
        if hits:
            priority = 2 if route.get("gates") else 1 if route.get("requires_confirmation") else 0
            scores[name] = (priority, name != "understand", len(hits), max(map(len, hits)))
    if not scores:
        return ["default"]
    # Retain the action alongside a handoff, and never hide a confirmation gate.
    actions = [name for name in scores if name != "resume"]
    best = max(actions, key=scores.get) if actions else None
    return [name for name in scores if name in ("resume", best)
            or routes[name].get("requires_confirmation")
            or ("resume" in scores and routes[name].get("gates"))]


def plan(root: Path, task: str | None, explicit: list[str] | None, *,
         resolve=local_file, require_gates: dict | None = None) -> dict:
    root = root.resolve()
    data = json.loads(resolve(root, ROUTES).read_text(encoding="utf-8-sig"),
                      object_pairs_hook=unique_keys)
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ValueError("Unsupported route schema")
    routes = data.get("routes")
    if not isinstance(routes, dict) or not routes or "default" in routes:
        raise ValueError("Expected named routes and a separate default")
    validate(data.get("default"))
    for route in routes.values():
        validate(route)
    names = list(dict.fromkeys(explicit)) if explicit else select(routes, task or "")
    routes["default"] = data["default"]
    if any(name not in routes for name in names):
        raise ValueError("Unknown route")
    if require_gates is not None:
        for name in names:
            route = routes[name]
            if require_gates.get(name, set()).difference(route.get("gates", [])):
                raise ValueError("Incomplete route gates")
            if name == "operate" and not route.get("requires_confirmation"):
                raise ValueError("Missing operation confirmation")
    selected = [routes[name] for name in names]
    gates = list(dict.fromkeys(g for route in selected for g in route.get("gates", [])))
    paths = [*ENTRY, *(name for route in selected for name in route["read"])]
    unique = dict.fromkeys(resolve(root, name) for name in paths)
    files = [{"path": p.relative_to(root).as_posix(), "bytes": p.stat().st_size} for p in unique]
    total = sum(f["bytes"] for f in files)
    return {
        "routes": names,
        "gates": gates,
        "requires_confirmation": any(route.get("requires_confirmation") for route in selected),
        "files": files,
        "file_count": len(files),
        "total_bytes": total,
        "estimated_tokens": (total + 3) // 4,
        "estimate_method": "ceil(total_bytes / 4)",
        "telemetry": None,
    }


def budget_plan(files: list[dict], limit: int) -> dict:
    """Group complete files in route order. Never trim a guard or silently omit a file."""
    if limit < 1:
        raise ValueError("Expected a positive token budget")
    batches, oversize = [], []
    for item in files:
        size = item["bytes"]
        if size > 4 * limit:
            oversize.append(item["path"])
        if not batches or batches[-1]["bytes"] + size > 4 * limit:
            batches.append({"files": [], "bytes": 0})
        batch = batches[-1]
        batch["files"].append(item["path"])
        batch["bytes"] += size
        batch["estimated_tokens"] = (batch["bytes"] + 3) // 4
    return {
        "limit": limit, "batches": batches, "oversize": oversize,
        "status": "oversize" if oversize else "split" if len(batches) > 1 else "fits",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."))
    choose = parser.add_mutually_exclusive_group(required=True)
    choose.add_argument("--task", help="Match configured signals in a task description")
    choose.add_argument("--route", action="append", help="Exact route name, repeat to combine gates")
    parser.add_argument("--format", choices=("json", "text"), default="text")
    parser.add_argument("--budget", type=int, help="Estimated tokens per batch, in reading order")
    args = parser.parse_args()
    if args.budget is not None and args.budget < 1:
        parser.error("--budget must be positive")
    try:
        result = plan(args.target, args.task, args.route)
        if args.budget is not None:
            result["budget"] = budget_plan(result["files"], args.budget)
    except (OSError, RuntimeError, ValueError):
        parser.error("Check the task, route names, JSON contract and in-project file paths")
    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        print("Routes:", ", ".join(result["routes"]))
        print("Gates:", ", ".join(result["gates"]) or "none listed")
        print("Requires confirmation:", result["requires_confirmation"])
        if "budget" in result:
            budget = result["budget"]
            print("Budget:", budget["status"], "• estimated tokens per batch:", budget["limit"])
            for i, batch in enumerate(budget["batches"], 1):
                print(f"Batch {i} (~{batch['estimated_tokens']}):", ", ".join(batch["files"]))
            if budget["oversize"]:
                print("Read in sections before acting:", ", ".join(budget["oversize"]))
        for file in result["files"]:
            print(f'{file["bytes"]:>9}  {file["path"]}')
        print(f'{result["file_count"]} files, {result["total_bytes"]} bytes, '
              f'~{result["estimated_tokens"]} tokens (4 bytes/token estimate, no telemetry)')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
