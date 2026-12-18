#!/usr/bin/env python3
"""Recommend checks for a declared change or Git snapshot. Never run checks or grant approval."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

if __package__:
    from . import observations, workspace
    from .context import unique_keys
    from .doctor import git
else:
    import observations
    import workspace
    from context import unique_keys
    from doctor import git


MAX_INPUT = 2 * 1024 * 1024
ACTIONS = {"change", "fix", "review", "publish", "deploy", "delete", "migrate"}
RISKS = {"ui", "boundary", "contract", "data", "security", "dependencies", "automation", "recovery"}
EXPECT = {
    "native": "Check the actual change against repository policy. Verify every required native gate and approval.",
    "docs": "Resolve changed links and anchors. Check every changed example against the documented version.",
    "focused": "Run the smallest affected suite. Verify the intended result and one unchanged adjacent behavior.",
    "regression": "Reproduce the original defect, then run the same case on the fix and keep both outcomes.",
    "boundary": "Try missing, empty, limit minus one, exact limit and limit plus one. Verify invalid input causes no write.",
    "contract": "Exercise existing consumers and the new contract. Compare accepted fields, error shapes and defaults.",
    "ui": "Measure layout at narrow, reference and wide widths. Check overflow, keyboard focus and empty and long lists.",
    "data": "On isolated fixtures, compare counts and invariants before and after. Test retry and rollback.",
    "security": "Check authorized and unauthorized behavior with test identities. Verify logs exclude sensitive values.",
    "dependencies": "Check the manifest against the lockfile. Reproduce a clean build with the supported runtimes.",
    "automation": "Exercise a passing fixture and a failing fixture. Confirm the failure is visible to the parent job.",
    "recovery": "Resume in a fresh process. Test unchanged, missing and changed inputs against independent expectations.",
    "integration": "Trace one scenario across every affected boundary. Verify the actual versions and one failure path.",
    "rollback": "Confirm the target and authority before action. Rehearse recovery on an isolated copy and verify state.",
    "review": "Obtain an independent review of the final inputs, scope, risks and evidence. Resolve blocking findings.",
}


def require(ok):
    if not ok:
        raise ValueError("Invalid planning input")


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def sha256(value):
    return isinstance(value, str) and bool(re.fullmatch("[0-9a-f]{64}", value))


def valid_path(path):
    # Names are classification inputs only. Never read file content or echo a path.
    return (isinstance(path, str) and 0 < len(path) <= 4096 and path.isprintable()
            and not set("\\:").intersection(path) and not {"", ".", "..", ".git"}.intersection(path.lower().split("/")))


def infer(path):
    name = path.casefold().split("/")[-1]
    words = set(re.findall("[a-z0-9]+", re.sub("([a-z])([A-Z])", r"\1 \2", path).casefold()))
    found = set()
    if name.endswith((".vue", ".svelte", ".tsx", ".jsx", ".css", ".scss", ".html")) or words & {
            "ui", "frontend", "components", "views", "styles", "layout"}:
        found.add("ui")
    if words & {"validators", "validator", "validate", "validation", "parser", "limits", "limit", "length", "input"}:
        found.add("boundary")
    if name.endswith((".proto", ".graphql", ".gql")) or words & {
            "api", "openapi", "contract", "contracts", "schema", "schemas", "endpoints", "dto"}:
        found.add("contract")
    if name.endswith(".sql") or words & {"db", "database", "migration", "migrations", "migrate", "flyway", "liquibase"}:
        found.add("data")
    if name.startswith(".env") or name.endswith((".pem", ".key", ".p12", ".pfx")) or words & {
            "auth", "authorization", "permissions", "permission", "secrets", "credentials", "security", "oauth", "iam"}:
        found.add("security")
    if name in {"package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "pom.xml", "go.mod", "go.sum",
                "pyproject.toml", "cargo.toml", "gradle.properties", "build.gradle", "build.gradle.kts"} or \
            name.endswith(".lock") or name.startswith("requirements") and name.endswith(".txt"):
        found.add("dependencies")
    if words & {"ci", "hooks", "husky", "workflows", "deploy", "deployment", "pipeline"} or name == "jenkinsfile":
        found.add("automation")
    if words & {"recovery", "resume", "relay", "handoff", "handoffs", "checkpoint"}:
        found.add("recovery")
    return found


def assess(evidence, expected, binding):
    """Treat submitted digests as reports. There is no implicit execution or verification of their contents."""
    require(isinstance(evidence, list))
    received, failed, stale = set(), set(), set()
    for row in evidence:
        require(isinstance(row, dict) and set(row) == {"id", "result", "plan_sha256", "sha256"})
        key = row["id"]
        require(key in expected and key not in received and row["result"] in ("passed", "failed"))
        require(sha256(row["plan_sha256"]) and sha256(row["sha256"]))
        received.add(key)
        if row["plan_sha256"] != binding:
            stale.add(key)
        elif row["result"] == "failed":
            failed.add(key)
    missing = sorted(set(expected) - received)
    status = "blocked" if failed or stale else "unverified" if missing else "reported"
    return dict(status=status, missing=missing, failed=sorted(failed), stale=sorted(stale))


def build(payload, *, snapshot=None, demo=False):
    require(isinstance(payload, dict) and not set(payload) - {
        "task", "paths", "action", "risks", "repositories", "independent", "input_sha256", "evidence"})
    task = payload.get("task")
    observations._identifier(task)
    paths = payload.get("paths")
    require(isinstance(paths, list) and 1 <= len(paths) <= 10000 and all(map(valid_path, paths)))
    require(len(set(paths)) == len(paths))
    action = payload.get("action", "change")
    explicit = payload.get("risks", [])
    require(action in ACTIONS and isinstance(explicit, list) and set(explicit) <= RISKS)
    repos = payload.get("repositories", 1)
    independent = payload.get("independent", False)
    require(type(repos) is int and 1 <= repos <= 10000 and type(independent) is bool)
    if "input_sha256" in payload:
        require(sha256(payload["input_sha256"]))

    docs = [p for p in paths if p.casefold().endswith((".md", ".rst", ".adoc", ".mdx"))]
    code = set(paths) - set(docs)
    detected = set().union(*(infer(p) for p in code))
    risks = detected.union(explicit)
    if action == "migrate":
        risks.add("data")
    sensitive = action in {"publish", "deploy", "delete", "migrate"} or bool(risks & {"security", "data", "automation"})
    complex_change = repos > 1 or len(risks) >= 2 or len(code) >= 8
    simple = not code and not risks and action == "change"
    level = "sensitive" if sensitive else "complex" if complex_change else "simple" if simple else "standard"
    parallel = level == "complex" and independent and (repos > 1 or len(paths) > 1)
    resources = {
        "parallel": parallel, "independent_review": level != "simple",
        "mode": "confirm_first" if sensitive else "parallel_review" if parallel else
                "direct" if level == "simple" else "independent_review",
    }
    ids = ["native"]
    if docs:
        ids.append("docs")
    if code:
        ids.append("focused")
    if action == "fix":
        ids.append("regression")
    ids.extend(sorted(risks))
    if complex_change:
        ids.append("integration")
    if sensitive:
        ids.append("rollback")
    if level != "simple":
        ids.append("review")
    checks = [{"id": key, "expect": EXPECT[key]} for key in ids]
    source = "demo" if demo else snapshot["source"] if snapshot else "declared"
    result = {
        "schema_version": 1, "source": source, "action": action, "level": level,
        "paths_count": len(paths), "repositories": repos, "risks": sorted(risks),
        "inferred_risks": sorted(detected), "resources": resources, "checks": checks,
        "requires_confirmation": sensitive, "advisory_only": True, "preserve_native_gates": True,
    }
    if snapshot:
        result["snapshot"] = snapshot
    # Path-only declarations cannot attest to file content. Supply an independent digest to bind it.
    result["plan_sha256"] = digest([result, observations.task_key(task), sorted(paths), sorted(set(explicit)),
                                    independent, payload.get("input_sha256")])
    result.update(assess(payload.get("evidence", []), ids, result["plan_sha256"]))
    return result


def changes(root, base):
    """Use object IDs and modes, including both sides of renames, never file bodies or Git diff drivers."""
    root = root.resolve(strict=True)
    head, error = workspace.probe(root, set())
    require(not error and head)
    if base is not None:
        require(len(base) == len(head) and re.fullmatch("[0-9a-f]+", base))
        require(git(root, "--no-replace-objects", "rev-parse", "--verify", base + "^{commit}") == (base + "\n").encode())
    revisions = (base, head) if base is not None else ("--cached", head)
    raw = git(root, "--no-replace-objects", "diff", "--raw", "-z", "--no-abbrev", "--no-renames",
              "--no-ext-diff", "--no-textconv", "--ignore-submodules=none", *revisions, "--")
    require(raw and len(raw) <= MAX_INPUT and raw.endswith(b"\0"))
    parts = raw[:-1].split(b"\0")
    require(len(parts) % 2 == 0)
    paths = []
    for header, path in zip(parts[::2], parts[1::2]):
        require(header.startswith(b":") and header.split()[-1] in (b"A", b"D", b"M", b"T"))
        paths.append(path.decode("utf-8"))
    snapshot = {"source": "committed" if base is not None else "staged", "base": base, "head": head,
                "diff_sha256": hashlib.sha256(raw).hexdigest()}
    return paths, snapshot


def read_input():
    raw = sys.stdin.buffer.read(MAX_INPUT + 1)
    require(len(raw) <= MAX_INPUT)
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)


def assignments(result):
    """Allocate existing checks without changing their evidence digest or authorizing any action."""
    groups = {}
    for check in result["checks"]:
        key = check["id"]
        role = {"ui": "visual_review", "review": "independent_review",
                "integration": "integration_review"}.get(key, "implementation")
        groups.setdefault(role, []).append(key)
    return [{"role": role, "checks": checks, "read_only": role != "implementation"}
            for role, checks in groups.items()]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--stdin", action="store_true", help="Read a task and relative paths as a JSON object")
    source.add_argument("--demo", action="store_true", help="Plan the bundled example")
    source.add_argument("--staged", action="store_true", help="Only changes staged against HEAD")
    source.add_argument("--base", help="Only committed changes from the full base commit ID to HEAD")
    parser.add_argument("--target", type=Path, help="Explicit Git root for --staged or --base")
    parser.add_argument("--task", help="Task ID for a Git change")
    parser.add_argument("--action", choices=sorted(ACTIONS))
    parser.add_argument("--risk", choices=sorted(RISKS), action="append")
    parser.add_argument("--independent", action="store_true", help="Work streams can be split without overlapping edits")
    parser.add_argument("--roles", action="store_true", help="Group acceptance checks by responsibility")
    parser.add_argument("--evidence-stdin", action="store_true", help="Read check reports as a JSON array for Git mode")
    parser.add_argument("--require-evidence", action="store_true", help="Exit 1 for missing, stale or failed reports")
    args = parser.parse_args(argv)
    try:
        if args.stdin or args.demo:
            require(not any((args.target, args.task, args.action, args.risk, args.independent, args.evidence_stdin)))
            data = (json.loads((Path(__file__).resolve().parents[1] / "examples/plan.json").read_bytes(),
                               object_pairs_hook=unique_keys) if args.demo else read_input())
            result = build(data, demo=args.demo)
        else:
            require(args.target and args.task)
            paths, snapshot = changes(args.target, args.base)
            data = dict(task=args.task, paths=paths, action=args.action or "change", risks=args.risk or [],
                        independent=args.independent, evidence=read_input() if args.evidence_stdin else [])
            result = build(data, snapshot=snapshot)
    except (ValueError, TypeError, RecursionError, OSError, RuntimeError):
        parser.error("Check task, paths, declared risks, check reports, and nonempty Git snapshot at the selected root")
    if args.roles:
        result["assignments"] = assignments(result)
    print(json.dumps(result, indent=2))
    return int(args.require_evidence and result["status"] != "reported")


if __name__ == "__main__":
    sys.exit(main())
