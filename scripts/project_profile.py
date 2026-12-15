#!/usr/bin/env python3
"""Inspect local dependency links and Skill/MCP health offline. No project commands or writes."""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

from recommend import Manifest, inspect_project

LIMITATIONS = [
    "Bounded marker scan to depth two. Samples, linked files and build directories are excluded.",
    "Manifest reads stop at 1 MiB per file. Oversized dependency graphs are marked limited.",
    "Links are manifest evidence, not resolved installations. Name matches require verification.",
    "npm lock checks compare root declarations in adjacent package-lock.json v2/v3 only.",
    "Capability hashes cover installed skills and managed MCP blocks. Local MCP artifact locks are metadata only.",
    "Runtime and upstream remain unchecked.",
]


def named_target(item: Manifest, dependency: str, spec: str):
    """Map only static references to package identities found by the same scan."""
    if item.source.name == "package.json":
        if spec.startswith("workspace:"):
            value = spec.removeprefix("workspace:")
            if re.fullmatch(r"[\d.xX*^~<>=| +\-]*", value):
                return "workspace", ("package.json", dependency)
            return "workspace", None
        # Do not guess the target of npm aliases, repositories, URLs, or arbitrary tags.
        if re.fullmatch(r"[\d.xX*^~<>=| +\-]*", spec):
            return "name-candidate", ("package.json", dependency)
    if item.source.name in ("pyproject.toml", "requirements.txt") and "@" not in spec:
        return "name-candidate", ("pyproject.toml", dependency)
    if item.source.name == "pom.xml" and "$" not in dependency:
        return "name-candidate", ("pom.xml", dependency)
    return None, None


def file_target(item: Manifest, spec: str):
    """Compare simple relative npm paths to known markers, without opening a path from a manifest."""
    path = spec.partition(":")[2]
    if not path or path.startswith("/") or "\\" in path or ":" in path:
        return None
    parent = item.source.parent
    entered = False
    for part in path.split("/"):
        if part == "..":
            if entered or not parent.parts:
                return None
            parent = parent.parent
        elif part not in ("", "."):
            parent /= part
            entered = True
    return parent / "package.json"


def dependency_map(manifests: list[Manifest], show_paths: bool):
    by_name = defaultdict(list)
    by_path = {}
    nodes, edges, findings = [], set(), []
    for number, item in enumerate(manifests, 1):
        uid = f"M{number}"
        by_path[item.source] = uid
        if item.package:
            by_name[item.source.name, item.package].append(uid)
        count = None if item.dependencies is None else len(item.dependencies)
        marker = "scripts/*.py" if item.source.name == "*.py" else item.source.name
        node = {"id": uid, "manifest": marker, "status": item.status,
                "stack": list(item.stack), "dependency_count": count}
        if show_paths:
            path = item.source.as_posix()
            node["source"] = path if path.isprintable() else "(hidden)"
        if item.status == "limited":
            findings.append({"id": uid, "code": "graph-limit",
                             "message": "Graph limit reached. Inspect a smaller project or this manifest separately."})
        if item.status == "unreadable":
            findings.append({"id": uid, "code": "unreadable-manifest",
                             "message": "Check file encoding, syntax and size before trusting dependencies."})
        if item.npm_lock:
            node["npm_lock"] = item.npm_lock
            if item.npm_lock != "match":
                findings.append({"id": uid, "code": "npm-lock-" + item.npm_lock,
                                 "message": "Review this package and its adjacent lock declarations."})
        nodes.append(node)

    for item in manifests:
        uid = by_path[item.source]
        unresolved = ambiguous = 0
        for dep, spec in (item.dependencies or {}).items():
            if item.source.name == "package.json" and spec.startswith(("file:", "link:")):
                basis = "relative-path"
                dest = by_path.get(file_target(item, spec))
                matches = [dest] if dest else []
            else:
                basis, identity = named_target(item, dep, spec)
                if not basis:
                    continue
                matches = by_name.get(identity, [])
            if len(matches) > 1:
                ambiguous += 1
            elif matches and matches[0] != uid:
                edges.add((uid, matches[0], basis))
            elif basis != "name-candidate":
                unresolved += 1
        if ambiguous:
            findings.append({"id": uid, "code": "ambiguous-reference",
                             "message": f"{ambiguous} dependency names match multiple local manifests."})
        if unresolved:
            findings.append({"id": uid, "code": "unresolved-reference",
                             "message": f"Check {unresolved} explicit local references outside the simple match rules."})

    links = [{"from": src, "to": dst, "basis": basis} for src, dst, basis in sorted(edges)]
    return nodes, links, findings


def profile(root: Path, task: str = "", *, show_paths: bool = False) -> dict:
    report, manifests = inspect_project(root, task)
    components, links, findings = dependency_map(manifests, show_paths)
    report.update(components=components, links=links, limitations=LIMITATIONS)
    report["issues"].extend(findings)
    return report


def render(report):
    print("Offline project profile")
    stack = report["profile"]
    print("Stack:", ", ".join(stack["stack"]) or "no recognized markers")
    print("Git roots:", stack["repositories"], "| CI markers:", stack["ci"])
    for node in report["components"]:
        name = node.get("source", node["manifest"])
        count = node["dependency_count"]
        lock = " | npm lock " + node["npm_lock"] if "npm_lock" in node else ""
        print(f'{node["id"]} {name} [{node["status"]}] {", ".join(node["stack"])}'
              + (f" | {count} dependencies" if count is not None else "") + lock)
    for edge in report["links"]:
        print(f'{edge["from"]} -> {edge["to"]} [{edge["basis"]}]')
    print("Known capabilities:", ", ".join(stack["existing"]) or "none detected")
    health = report["health"]
    print(f'{health["declarations"]} declared collections/servers | {health["locks"]} locks | '
          f'{health["skill_hashes_matched"]} skill and {health["mcp_hashes_matched"]} MCP hashes matched')
    if health["mcp_local_artifact_locks"]:
        print(f'{health["mcp_local_artifact_locks"]} local MCP artifact locks (metadata only)')
    for issue in report["issues"]:
        print(f'! {issue["code"]} [{issue["id"]}] {issue["message"]}')
    for row in report["recommendations"]:
        print(f'+ {row["id"]} [{row["tier"]}] {row["reason"]}')
        print("  Alternatives:", ", ".join(row["alternatives"]))
    for note in report["limitations"]:
        print("-", note)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."), help="Project directory (default: current)")
    parser.add_argument("--task", default="", help="Optional task for up to three recommendations")
    parser.add_argument("--show-paths", action="store_true", help="Include local project-relative manifest paths")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    try:
        report = profile(args.target, args.task, show_paths=args.show_paths)
    except (OSError, RuntimeError, ValueError):
        parser.error("Check the target directory and bundled catalog")
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        render(report)


if __name__ == "__main__":
    main()
