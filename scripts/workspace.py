#!/usr/bin/env python3
"""Map selected inputs to their actual local Git worktrees without traversing the workspace."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

if __package__:
    from . import context, relay
    from .detect import regular
    from .doctor import git
    from .find_handoffs import file_digest, portable_path
else:
    import context
    import relay
    from detect import regular
    from doctor import git
    from find_handoffs import file_digest, portable_path


PROJECT = "docs/ai/project.json"


def declarations(root: Path) -> list[Path]:
    project = json.loads(relay.routed_file(root, PROJECT).read_text(encoding="utf-8-sig"),
                         object_pairs_hook=context.unique_keys)
    entries = project.get("repositories") if isinstance(project, dict) else None
    if not isinstance(entries, list):
        raise ValueError("Expected repository declarations")
    paths = []
    for entry in entries:
        name = entry.get("path") if isinstance(entry, dict) else None
        path = Path(".") if name == "." else Path(portable_path(name))
        if path in paths:
            raise ValueError("Duplicate repository declaration")
        paths.append(path)
    return paths


def probe(path: Path, git_dirs: set[Path]) -> tuple[str | None, str | None]:
    """Never accept an ancestor Git repository or a redirected .git marker."""
    marker = path / ".git"
    if not (regular(marker) or regular(marker, directory=True)):
        return None, "missing-repository"
    if git(path, "rev-parse", "--is-inside-work-tree", "--show-prefix") != b"true\n\n":
        return None, "invalid-repository"
    # Worktrees share a common object store but have distinct Git directories.
    # Keep these machine-specific locations in memory only.
    location = git(path, "rev-parse", "--absolute-git-dir")
    if not location:
        return None, "invalid-repository"
    try:
        git_dir = Path(location.rstrip(b"\n").decode("utf-8"))
        if not git_dir.is_absolute():
            return None, "invalid-repository"
        git_dir = git_dir.resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        return None, "invalid-repository"
    if git_dir in git_dirs:
        return None, "duplicate-git-dir"
    git_dirs.add(git_dir)
    value = git(path, "rev-parse", "--verify", "HEAD^{commit}")
    if not value or not re.fullmatch(rb"(?:[a-f0-9]{40}|[a-f0-9]{64})\n", value):
        return None, "missing-head"
    return value.strip().decode("ascii"), None


def inspect_workspace(target: Path, files=(), routes=(), *, selected_only: bool = False) -> dict:
    """Inspect the full inventory by default, or just the ownership chain for selected inputs."""
    result = {"status": "ok", "repositories": [], "files": [], "issues": []}

    def issue(code: str, path: str | None = None) -> None:
        result["status"] = "blocked"
        finding = {"code": code, "path": path}
        if finding not in result["issues"]:
            result["issues"].append(finding)

    try:
        root = target.resolve(strict=True)
        declared = declarations(root)
    except (OSError, ValueError, RuntimeError):
        issue("invalid-project", PROJECT)
        return result

    requested = list(files)
    if routes:
        try:
            plan = context.plan(root, None, routes, resolve=relay.routed_file, require_gates=relay.RELAY_GATES)
            requested.extend(item["path"] for item in plan["files"])
        except (OSError, ValueError, RuntimeError):
            issue("invalid-route", context.ROUTES)

    # Walk only the ancestors of the requested files and declared roots. A broken
    # nested checkout is a boundary, even if Git could otherwise find a parent.
    inputs = {}
    selected = {Path(".")}
    for name in requested:
        safe_name = None
        try:
            safe_name = portable_path(name)
            if selected_only:
                # Preserve even a missing or invalid declared ancestor. A failed
                # file lookup must never make a child appear owned by its parent.
                selected.update(Path(safe_name).parents)
                selected.add(Path(safe_name))
            path = relay.routed_file(root, safe_name)
            relative = path.relative_to(root)
            inputs[relative] = relative.as_posix()
        except (OSError, ValueError, RuntimeError):
            issue("invalid-file", safe_name)

    if selected_only:
        # All declarations were syntax checked above. Only skip filesystem and
        # Git probes of unrelated roots. Continue discovering undeclared parents.
        declared = [path for path in declared if path in selected]
    repositories = dict.fromkeys([Path("."), *declared])
    for item in [*declared, *inputs]:
        for directory in reversed(item.parents):
            if not regular(root / directory, directory=True):
                break
            if directory in repositories:
                continue
            marker = root / directory / ".git"
            try:
                marker.lstat()
            except FileNotFoundError:
                continue
            except OSError:
                issue("invalid-repository", directory.as_posix())
            repositories[directory] = None

    git_dirs = set()
    for relative in sorted(repositories, key=lambda p: len(p.parts)):
        name = relative.as_posix()
        if relative not in declared:
            issue("undeclared-repository", name)
        path = root / relative
        if all(regular(root / p, directory=True) for p in [*reversed(relative.parents), relative]):
            head, error = probe(path, git_dirs)
        else:
            head, error = None, "missing-repository"
        if error:
            issue(error, name)
        entry = {"path": name, "head": head, "declared": relative in declared}
        repositories[relative] = entry
        result["repositories"].append(entry)

    verified = {}
    for relative, name in inputs.items():
        closest = next(parent for parent in relative.parents if parent in repositories)
        owner = repositories[closest]
        directory = root / relative.parent
        if owner["head"] and directory not in verified:
            # Also fail closed on bare repositories, mount boundaries or Git overrides.
            actual = git(directory, "rev-parse", "--show-toplevel")
            verified[directory] = bool(actual and Path(actual.rstrip(b"\n").decode("utf-8", "replace")) == root / closest)
        if owner["head"] and not verified[directory]:
            issue("unconfirmed-owner", name)
            owner = {"path": None, "head": None, "declared": False}
        try:
            digest = file_digest(root, name)
        except (OSError, ValueError, RuntimeError):
            issue("invalid-file", name)
            continue
        result["files"].append({
            "path": name, "sha256": digest,
            "repository": owner["path"] if owner["head"] else None,
            "head": owner["head"], "declared": owner["declared"],
        })
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."), help="Collaboration root")
    parser.add_argument("--file", action="append", default=[], help="Project-relative path, repeatable")
    parser.add_argument("--route", action="append", default=[], help="Include all inputs from each named route")
    args = parser.parse_args(argv)
    report = inspect_workspace(args.target, args.file, args.route)
    print(json.dumps(report, indent=2))
    return int(report["status"] != "ok")


if __name__ == "__main__":
    raise SystemExit(main())
