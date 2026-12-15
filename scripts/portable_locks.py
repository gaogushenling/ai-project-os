#!/usr/bin/env python3
"""Preview portable Skill lock evidence. Apply only in a checkout matching the original raw locks."""

from __future__ import annotations

import argparse
import json
import stat
import tempfile
from pathlib import Path

from _common import matches_tree_hash, plain_target, portable_tree_hash, require_owned, skill_selection
from install_project_integration import LOCK_PATH, MANIFEST_PATH, combined_skill_hash


def unique_fields(pairs: list[tuple]) -> dict:
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate JSON fields in capability data")
    return data


def inventory(document: dict) -> dict[str, dict]:
    items = document.get("capabilities")
    if not isinstance(items, list):
        raise ValueError("Expected a capability list")
    result = {}
    for item in items:
        key = item.get("id") if isinstance(item, dict) else None
        if not isinstance(key, str) or not key.strip() or key in result:
            raise ValueError("Missing or duplicate capability ID")
        result[key] = item
    return result


def prepare(manifest: dict, lock: dict, root: Path) -> tuple[int, list[str]]:
    if manifest.get("default_scope") != "project" or lock.get("scope") != "project":
        raise ValueError("Expected project-scoped capabilities")
    folder = manifest.get("skill_directory")
    if not isinstance(folder, str) or not folder.strip():
        raise ValueError("Expected a project skill directory")
    declared, locked = inventory(manifest), inventory(lock)
    if declared.keys() != locked.keys():
        raise ValueError("Capability IDs differ from the lock")

    checked = set()
    additions = []
    for key, entry in locked.items():
        if "skill-project" not in (entry.get("type"), declared[key].get("type")):
            continue
        if skill_selection(entry) != skill_selection(declared[key]):
            raise ValueError(f"Selected skills differ for {key}")
        selected = entry.get("selected_skills", [])
        if not selected or any(not isinstance(s.get("content_sha256"), str) for s in selected):
            raise ValueError(f"Missing selected skills or raw hashes for {key}")
        if combined_skill_hash(selected) != entry.get("content_sha256"):
            raise ValueError(f"Collection hash mismatch for {key}")

        for skill in selected:
            relative = Path(skill["installed_path"])
            skill_id = skill["id"]
            if relative.parent != Path(folder) or relative.name != skill_id or relative in checked:
                raise ValueError(f"Unexpected or duplicate installation for {key}/{skill_id}")
            marker = plain_target(root, relative / "SKILL.md")
            if not marker.is_file():
                raise ValueError(f"Missing SKILL.md for {key}/{skill_id}")
            expected = skill["content_sha256"]
            if "portable_sha256" in skill:
                if not matches_tree_hash(marker.parent, expected, lock=skill):
                    raise ValueError(f"Portable hash mismatch for {key}/{skill_id}")
            else:
                skill["portable_sha256"] = portable_tree_hash(marker.parent, expected)
                additions.append(f"{key}/{skill_id}")
            checked.add(relative)
    return len(checked), additions


def migrate(target: Path, *, apply: bool = False) -> dict:
    root = target.resolve()
    files = (MANIFEST_PATH, LOCK_PATH)
    before = {name: plain_target(root, name).read_bytes() for name in files}
    manifest, lock = (json.loads(before[name].decode("utf-8"), object_pairs_hook=unique_fields) for name in files)
    if not isinstance(manifest, dict) or not isinstance(lock, dict):
        raise ValueError("Expected capability objects")
    checked, additions = prepare(manifest, lock, root)
    status = "preview" if additions else "unchanged"
    if apply and additions:
        path = require_owned(root, root / LOCK_PATH)
        mode = stat.S_IMODE(path.stat().st_mode)
        newline = "\r\n" if b"\r\n" in before[LOCK_PATH] else "\n"
        with tempfile.TemporaryDirectory(dir=path.parent) as directory:
            staged = Path(directory) / path.name
            text = json.dumps(lock, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
            staged.write_text(text, encoding="utf-8", newline=newline)
            staged.chmod(mode)
            if any(plain_target(root, name).read_bytes() != before[name] for name in files):
                raise ValueError("Capability data changed during migration")
            staged.replace(require_owned(root, path))
        status = "applied"
    return {"status": status, "lock": LOCK_PATH.as_posix(), "checked": checked, "additions": additions}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."), help="Collaboration root")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview only (default)")
    mode.add_argument("--apply", action="store_true", help="Add evidence to capabilities.lock.json")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--json", dest="format", action="store_const", const="json")
    args = parser.parse_args(argv)
    try:
        result = migrate(args.target, apply=args.apply)
    except (ValueError, OSError) as error:
        result = {"status": "blocked", "error": str(error)}
    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif "error" in result:
        print(f"Blocked: {result['error']}")
    else:
        print(f"{result['status']}: {result['lock']} ({result['checked']} skills checked)")
        for skill in result["additions"]:
            print(f"  + portable_sha256 {skill}")
    return int("error" in result)


if __name__ == "__main__":
    raise SystemExit(main())
