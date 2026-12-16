#!/usr/bin/env python3
"""Inspect local adoption without changing the project or contacting a remote."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import REQUIRED_FILES, layer_hint, report_language  # noqa: E402
from bridge import codex_connected  # noqa: E402
from validate_project_os import validate  # noqa: E402


def git(root: Path, *args: str, data: bytes | None = None) -> bytes | None:
    """Use the chosen root's Git context, never inherited worktree overrides."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    try:
        result = subprocess.run(
            ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
            cwd=root, env=env, input=data, stdin=subprocess.DEVNULL if data is None else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout if result.returncode == 0 else None


def records_status(root: Path) -> str:
    files = [*REQUIRED_FILES, ".gitignore"]
    logs = "docs/ai/logs"
    paths = [*files, logs]
    tree = git(root, "ls-tree", "-r", "-z", "--name-only", "HEAD", "--", *paths)
    if tree is None:
        return "no_commit"
    committed = set(tree.split(b"\0"))
    required = {name.encode() for name in files}
    required.update(p.relative_to(root).as_posix().encode() for p in (root / logs).glob("*.md"))
    if not required.issubset(committed):
        return "pending"
    # Git status can execute a clean/process filter even when no files are written.
    # Include staged additions as well as existing files under the records path.
    tracked = git(root, "ls-files", "-z", "--", *paths)
    filters = git(root, "check-attr", "-z", "--stdin", "filter", data=tracked) if tracked else None
    if not filters or any(value not in (b"unspecified", b"unset") for value in filters.split(b"\0")[2::3]):
        return "unconfirmed"
    changes = git(root, "status", "--porcelain=v1", "-z", "-uno", "--ignore-submodules=all", "--", *paths)
    if changes is None:
        return "unconfirmed"
    return "pending" if changes else "committed"


def linked(root: Path) -> bool:
    loader = ".agents/skills/project-memory/SKILL.md"
    try:
        return (
            codex_connected((root / "AGENTS.md").read_text(encoding="utf-8-sig"))
            and "docs/ai/routes.json" in (root / loader).read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return False


def inspect_project(root: Path) -> dict:
    checks = {}
    actions = []
    try:
        findings = validate(root)
        errors = sum(item.level == "ERROR" for item in findings)
        warnings = sum(item.level == "WARNING" for item in findings)
        # Findings may contain local paths or user-controlled strings. Return codes only.
        checks["data"] = {
            "status": "failed" if errors else "warnings" if warnings else "passed",
            "errors": errors, "warnings": warnings, "codes": sorted({f.code for f in findings}),
        }
    except (OSError, ValueError, TypeError, AttributeError, RuntimeError):
        checks["data"] = {"status": "unconfirmed"}
    if checks["data"]["status"] != "passed":
        actions.append("Review validate_project_os.py --target <root> --strict locally and resolve outstanding findings.")

    checks["entry"] = {"status": "linked" if linked(root) else "unconfirmed"}
    if checks["entry"]["status"] != "linked":
        actions.append("Preserve native instructions. Preview python scripts/aios.py bridge --tool codex --target <root> and check the loader references docs/ai/routes.json.")

    owns_root = git(root, "rev-parse", "--is-inside-work-tree", "--show-prefix") == b"true\n\n"
    checks["git"] = {"status": "root" if owns_root else "unconfirmed"}
    if not owns_root:
        actions.append("Confirm Git availability and the intended collaboration root. An ancestor repository does not establish ownership.")
    checks["records"] = {"status": records_status(root) if owns_root else "unconfirmed"}
    if checks["records"]["status"] != "committed":
        actions.append("Review the core layer, ignore rules and daily logs in the owning repository. Record only approved files in a commit.")
    return {
        "status": "partial" if actions else "ready", "checks": checks, "actions": actions,
        "scope": "Local files and Git only. Links are textual. Agent loading, runtime and product acceptance were not tested.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=Path("."))
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--check-parents", action="store_true",
                        help="Check parent directories for layer markers without opening their files")
    parser.add_argument("--deep", action="store_true", help="Check relay routes, local memory, tools and context")
    parser.add_argument("--task", help="Check the latest handoff for this exact task ID")
    parser.add_argument("--budget", type=int, help="Estimated context tokens per reading batch")
    parser.add_argument("--html", type=Path, help="Create a new standalone local .html report")
    parser.add_argument("--lang", choices=("zh", "en", "ja", "ru"), help="HTML language (default: project preference or zh)")
    args = parser.parse_args()
    if args.budget is not None and args.budget < 1:
        parser.error("--budget must be positive")
    if args.task is not None and not args.task.strip():
        parser.error("--task requires a nonempty task ID")
    root = args.target.resolve()
    report = inspect_project(root)
    levels, hint = layer_hint(root, args.check_parents)
    if hint:
        # With no local layer, a bridge or route repair would be premature.
        report["actions"] = [hint]
        if levels:
            report["ancestor_levels"] = levels
        else:
            report["parent_check"] = "unconfirmed" if args.check_parents else "not_requested"
    if args.deep or args.task or args.budget or args.html:
        from _report import attention, insights, relay_contract, relay_details, render
        relay = relay_contract(root)
        report["checks"]["relay"] = relay
        if relay["status"] != "passed":
            report["status"] = "partial"
            if not hint:
                missing = relay_details(relay)
                advice = ("Restore required gates in docs/ai/routes.json. " + missing + "." if missing else
                          "Check docs/ai/routes.json for invalid gates, linked or private paths and inputs over 32 MiB.")
                report["actions"].append(advice + " Compare with assets/project-os/docs/ai/routes.json, "
                                         "keep local rules and rerun doctor --deep.")
        extra = insights(root, args.task, args.budget or 4096)
        report["insights"] = extra
        report["review"] = attention(extra)
        if args.html:
            if args.html.suffix.lower() != ".html":
                parser.error("Choose a new .html file")
            try:
                html = render(report, report_language(root, args.lang))
                with args.html.open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(html)
            except OSError:
                parser.error("Cannot create report. Choose an unused path in a writable directory.")
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(f"Adoption: {report['status']}")
        for name, result in report["checks"].items():
            print(f"{name}: {result['status']}", *result.get("codes", []))
        if "insights" in report:
            for key in ("handoff", "memory", "context", "profile"):
                print(f"{key}:", json.dumps(extra[key], ensure_ascii=False))
            if report["review"]:
                print("Review:", ", ".join(report["review"]))
            if args.html:
                print("Local HTML report created.")
        print(report["scope"])
        for action in report["actions"]:
            print(f"- {action}")
    return int(report["status"] != "ready")


if __name__ == "__main__":
    raise SystemExit(main())
