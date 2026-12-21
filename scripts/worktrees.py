#!/usr/bin/env python3
"""Review path overlaps between registered local Git worktrees. Never merge or change a checkout."""

from __future__ import annotations

import argparse
from itertools import combinations
import json
from pathlib import Path
import re
import unicodedata

if __package__:
    from ._common import RECORD_LANGUAGES, report_language
    from .detect import regular
    from .doctor import git
else:
    from _common import RECORD_LANGUAGES, report_language
    from detect import regular
    from doctor import git


def _local(path: Path) -> bool:
    return (path.is_absolute() and not path.anchor.startswith(("\\\\", "//")) and ".." not in path.parts
            and all(regular(folder, True) for folder in (*reversed(path.parents), path)))


def _pointer(path: Path) -> str:
    if not regular(path) or path.stat().st_size > 8192:
        raise ValueError("invalid-pointer")
    return path.read_text(encoding="utf-8").rstrip("\n")


def _common_dir(path: Path, expected: Path | None = None) -> Path:
    """Check both sides of linked registrations before running Git in any other directory."""
    marker = path / ".git"
    if not _local(path):
        raise ValueError("invalid-root")
    if regular(marker, True):
        common = marker
    else:
        pointer = _pointer(marker)
        if not pointer.startswith("gitdir: "):
            raise ValueError("invalid-marker")
        admin = path / pointer[8:]
        common = admin.parent.parent
        if (admin.parent.name != "worktrees" or (expected and expected != common)
                or not _local(admin) or _pointer(admin / "commondir") != "../.."
                or admin / _pointer(admin / "gitdir") != marker):
            raise ValueError("invalid-registration")
    if expected and common != expected:
        raise ValueError("foreign-root")
    return common


def _inventory(root: Path) -> list:
    common = _common_dir(root)
    raw = git(root, "worktree", "list", "--porcelain", "-z")
    if not raw:
        raise ValueError("inventory")
    records = []
    seen = set()
    for entry in raw.rstrip(b"\0").split(b"\0\0"):
        try:
            fields = dict(line.decode().partition(" ")[::2] for line in entry.split(b"\0"))
            path = Path(fields["worktree"])
            if {"bare", "prunable"} & fields.keys() or path in seen:
                raise ValueError("unavailable")
            _common_dir(path, common)
            records.append((path, fields["HEAD"], fields.get("branch", "").removeprefix("refs/heads/") or None))
            seen.add(path)
        except (KeyError, OSError, ValueError):
            records.append((None, None, None))
    if root not in seen:
        raise ValueError("missing-target")
    return records


def _oid(raw: bytes | None) -> str | None:
    if raw and re.fullmatch(rb"(?:[a-f0-9]{40}|[a-f0-9]{64})\n", raw):
        return raw.strip().decode("ascii")
    return None


def _dirty(path: Path, tree: dict) -> list[str]:
    top = git(path, "rev-parse", "--show-toplevel")
    if not top or Path(top.removesuffix(b"\n").decode()) != path:
        return ["unconfirmed-root"]
    tracked = git(path, "ls-files", "-v", "--stage", "-z")
    if tracked is None:
        return ["index"]
    warnings = set()
    names = []
    for item in tracked.split(b"\0")[:-1]:
        info, name = item.split(b"\t", 1)
        names.append(name)
        if info.startswith(b"S ") or info[:1].islower():
            warnings.add("hidden-index-entries")
        if info[2:8] == b"160000":
            warnings.add("submodule")
    # Git status can invoke configured clean/process drivers even with optional locks disabled.
    if names:
        attrs = git(path, "check-attr", "-z", "--stdin", "filter", data=b"\0".join(names) + b"\0")
        values = attrs.split(b"\0")[2::3] if attrs else []
        if len(values) != len(names) or any(value not in (b"unspecified", b"unset") for value in values):
            return ["filter"]
    raw = git(path, "-c", "core.untrackedCache=false", "-c", "status.submoduleSummary=false",
              "-c", "filter.unspecified.clean=", "-c", "filter.unspecified.process=",
              "-c", "filter.unset.clean=", "-c", "filter.unset.process=",
              "status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all", "--ignore-submodules=all")
    if raw is None:
        return ["status"]
    for entry in raw.split(b"\0")[:-1]:
        name = entry[3:].decode()
        if entry[:2] == b"??":
            tree["untracked"].append(name)
            continue
        if b"U" in entry[:2] or entry[:2] in (b"AA", b"DD"):
            warnings.add("unmerged")
        if entry[:1] != b" ":
            tree["staged"].append(name)
        if entry[1:2] != b" ":
            tree["unstaged"].append(name)
    return sorted(warnings)


def _sources(tree: dict, committed: list[str]) -> dict:
    paths = {}
    for source in ("committed", "staged", "unstaged", "untracked"):
        files = committed if source == "committed" else tree[source]
        for file in files:
            key = unicodedata.normalize("NFC", file).casefold()
            entry = paths.setdefault(key, {"file": file, "sources": []})
            if source not in entry["sources"]:
                entry["sources"].append(source)
    return paths


def inspect_worktrees(root: Path, base: str | None = None) -> dict:
    """Report candidates, not merge verdicts. Branch deltas are relative to each pair's common ancestor."""
    report = {"status": "incomplete", "advisory_only": True, "worktrees": [], "issues": [],
              "comparisons": [], "conflicts": []}
    issues = report["issues"]
    try:
        root = root.resolve(strict=True)
        inventory = _inventory(root)
    except (OSError, ValueError, RuntimeError):
        issues.append({"reason": "inventory"})
        return report

    specified = None
    if base is not None:
        specified = _oid(git(root, "rev-parse", "--verify", "--end-of-options", base + "^{commit}"))
        if not specified:
            issues.append({"reason": "invalid-base"})

    for number, (path, head, branch) in enumerate(inventory, 1):
        tree = {"id": f"w{number}", "current": root == path, "branch": branch, "head": head,
                "staged": [], "unstaged": [], "untracked": [], "checked": False}
        report["worktrees"].append(tree)
        try:
            if path is None:
                warnings = ["unavailable"]
            else:
                warnings = _dirty(path, tree)
                actual = _oid(git(path, "rev-parse", "--verify", "HEAD^{commit}"))
                if not actual or actual != head:
                    warnings.append("unconfirmed-head")
                    tree["head"] = None
        except (ValueError, OSError):
            warnings = ["unreadable"]
        tree["checked"] = not warnings
        issues.extend({"worktree": tree["id"], "reason": reason} for reason in warnings)

    changes = {}
    for left, right in combinations(report["worktrees"], 2):
        ids = [left["id"], right["id"]]
        ancestor = None
        if left["head"] and right["head"]:
            if base is None:
                ancestor = _oid(git(root, "merge-base", "--all", left["head"], right["head"]))
            elif specified and all(git(root, "merge-base", "--is-ancestor", specified, item["head"]) == b""
                                   for item in (left, right)):
                ancestor = specified
            if not ancestor and (base is None or specified):
                issues.append({"worktrees": ids, "reason": "no-unique-common-base"})
        comparison = {"worktrees": ids, "base": ancestor, "committed": {}}
        report["comparisons"].append(comparison)
        paths = []
        for tree in (left, right):
            key = ancestor, tree["head"]
            if key not in changes:
                changes[key] = None
                if ancestor:
                    raw = git(root, "diff", "--no-ext-diff", "--no-textconv", "--no-renames",
                              "--name-only", "-z", ancestor, tree["head"], "--")
                    if raw is not None:
                        try:
                            changes[key] = raw.decode().split("\0")[:-1]
                        except UnicodeDecodeError:
                            pass
            if ancestor and changes[key] is None:
                issues.append({"worktree": tree["id"], "reason": "diff"})
            comparison["committed"][tree["id"]] = changes[key]
            paths.append(_sources(tree, changes[key] or []))
        for key in sorted(paths[0].keys() & paths[1].keys()):
            report["conflicts"].append({"file": paths[0][key]["file"], "worktrees": ids,
                                        "paths": {i: p[key]["file"] for i, p in zip(ids, paths)},
                                        "sources": {i: p[key]["sources"] for i, p in zip(ids, paths)}})

    if not issues:
        report["status"] = "review" if report["conflicts"] else "single" if len(inventory) == 1 else "no_overlap"
    return report


_LABELS = {
    "zh": ("工作树", "需核对同名改动", "检查不完整", "仅一个工作树", "已检查的路径未见重叠", "路径重叠不代表合并冲突。"),
    "en": ("Worktrees", "Review overlaps", "Incomplete", "Single worktree", "No observed overlaps",
           "Overlapping paths do not prove merge conflicts."),
    "ja": ("作業ツリー", "重複を確認", "確認未完了", "作業ツリーは一つ", "確認した範囲で重複なし", "同じパスでも競合するとは限りません。"),
    "ru": ("Рабочие деревья", "Проверьте пересечения", "Проверка неполная", "Одно рабочее дерево",
           "Пересечений не обнаружено", "Совпадение путей не означает конфликт слияния."),
}


def _literal(name: str) -> str:
    safe = json.dumps(name, ensure_ascii=False)[1:-1].replace("`", r"\u0060")
    return f"`{safe}`"


def markdown(report: dict, lang: str) -> str:
    title, review, incomplete, single, none, note = _LABELS[lang]
    label = {"review": review, "incomplete": incomplete, "single": single, "no_overlap": none}[report["status"]]
    lines = [f"## {title} · {label}", "", note, ""]
    for tree in report["worktrees"]:
        branch = _literal(tree['branch'] or 'HEAD')
        marker = " →" if tree["current"] else ""
        lines.append(f"- {tree['id']}{marker} {branch} {(tree['head'] or '?')[:10]}")
    for item in report["conflicts"]:
        source = " / ".join(f"{key} ({', '.join(value)})" for key, value in item["sources"].items())
        files = " / ".join(_literal(path) for path in dict.fromkeys(item["paths"].values()))
        lines.append(f"- {source} — {files}")
    for item in report["issues"]:
        lines.append(f"- {item.get('worktree', ', '.join(item.get('worktrees', [])))} — {item['reason']}")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."))
    parser.add_argument("--base", help="Optional shared ancestor ref. Defaults to the merge base of each pair.")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--lang", choices=RECORD_LANGUAGES)
    args = parser.parse_args(argv)
    report = inspect_worktrees(args.target, args.base)
    if args.format == "markdown":
        print(markdown(report, report_language(args.target, args.lang)))
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
