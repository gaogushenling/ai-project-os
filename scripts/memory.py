#!/usr/bin/env python3
"""Review project memory, or preview an explicit, reversible archive or restore."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

if __package__:
    from ._common import require_owned
    from .find_handoffs import file_digest, portable_path
    from .context import matches, unique_keys
else:
    from _common import require_owned
    from find_handoffs import file_digest, portable_path
    from context import matches, unique_keys

SECTIONS = ("tool_failures", "corrections", "regressions")


def snapshot(path: Path) -> bytes | None:
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("Redirected memory path")
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Expected a regular unlinked file")
    return path.read_bytes()


def decode(raw: bytes) -> dict:
    doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    if not isinstance(doc, dict) or doc.get("schema_version") != 1:
        raise ValueError("Invalid memory schema")
    return doc


def check_entry(entry: dict, required: list) -> None:
    if not isinstance(entry, dict) or any(not entry.get(field) for field in required):
        raise ValueError("Missing evidence or required fields")
    for field in ("id", "resolution", "verified_at"):
        if not isinstance(entry.get(field), str) or not entry[field].strip():
            raise ValueError("Expected verified entries with string IDs and resolutions")
    if not entry.get("evidence"):
        raise ValueError("Missing evidence")
    for field in ("verified_at", "expires_at"):
        if field in entry:
            date.fromisoformat(entry[field])
    for field in ("scope", "decision_key", "failure_key"):
        if field in entry and (not isinstance(entry[field], str) or not entry[field].strip()):
            raise ValueError("Invalid memory grouping key")
    signals = entry.get("triggers", [])
    if not isinstance(signals, list) or any(not isinstance(s, str) or not s.strip() for s in signals):
        raise ValueError("Invalid triggers")


def digest(record: dict) -> str:
    fields = {k: record[k] for k in ("section", "position", "entry")}
    return hashlib.sha256(json.dumps(fields, sort_keys=True, allow_nan=False).encode()).hexdigest()


def inspect(active: dict, archive: dict, today: date, task: str) -> dict:
    required = active["entry_contract"]["required"]
    if not isinstance(required, list) or any(not isinstance(k, str) for k in required):
        raise ValueError("Invalid entry contract")
    if not isinstance(archive["entries"], list):
        raise ValueError("Invalid archive")
    archived = []
    for record in archive["entries"]:
        if not isinstance(record, dict):
            raise ValueError("Invalid archived record")
        if record["section"] not in SECTIONS or type(record["position"]) is not int or record["position"] < 0:
            raise ValueError("Invalid archived section or position")
        if record.get("sha256") != digest(record):
            raise ValueError("Archive integrity check failed")
        check_entry(record["entry"], required)
        archived.append(record["entry"]["id"])
    if len(set(archived)) != len(archived):
        raise ValueError("Ambiguous archive IDs")

    entries = []
    for section in SECTIONS:
        if not isinstance(active[section], list):
            raise ValueError("Invalid memory section")
        for entry in active[section]:
            check_entry(entry, required)
            entries.append(entry)

    ids = Counter(e["id"] for e in entries)
    expired, relevant, untagged = [], [], []
    equivalent, decisions, shared = defaultdict(list), defaultdict(dict), defaultdict(dict)
    failures = defaultdict(set)
    for entry in entries:
        key = entry["id"]
        signals = frozenset(" ".join(t.casefold().split()) for t in entry.get("triggers", []))
        resolution = " ".join(entry["resolution"].split())
        scope = entry.get("scope", "").strip()
        decision = entry.get("decision_key", "").strip()
        failure = entry.get("failure_key", "").strip()
        # Prefer explicit identity. A word shared by two unrelated rules is a
        # search hint, not enough to declare a conflict or suggest a merge.
        subject = (scope, decision or signals)
        if decision or signals:
            equivalent[subject, failure, resolution].append(key)
        if failure:
            failures[scope, failure].add(key)
        if not signals:
            untagged.append(key)
        if "expires_at" in entry and date.fromisoformat(entry["expires_at"]) < today:
            expired.append(key)
            continue
        if decision or signals:
            decisions[subject][key] = resolution
        for term in signals:
            shared[scope, term][key] = subject
        if task and any(matches(task, term) for term in signals):
            relevant.append(key)
    groups = [sorted(keys) for keys in equivalent.values() if len(keys) > 1]
    conflicts = {tuple(sorted(group)) for group in decisions.values() if len(set(group.values())) > 1}
    overlaps = {tuple(sorted(group)) for group in shared.values() if len(set(group.values())) > 1}
    return {
        "as_of": today.isoformat(),
        "active_count": len(entries),
        "archived_ids": sorted(archived),
        "duplicate_ids": sorted(key for key, count in ids.items() if count > 1),
        "expired": sorted(expired),
        "duplicates": sorted(groups),
        "conflicts": sorted(conflicts),
        "trigger_overlaps": [list(g) for g in sorted(overlaps)],
        "recurring_failures": sorted(sorted(g) for g in failures.values() if len(g) > 1),
        "merge_suggestions": [{"ids": g, "review": "Compare scope and retain all evidence before consolidation"}
                              for g in sorted(groups) if all(ids[key] == 1 for key in g)],
        "relevant": sorted(relevant),
        "without_triggers": sorted(untagged),
    }


def replace_verified(path: Path, previous: bytes | None, value: bytes) -> None:
    """Flush a sibling temp file before switching a single document."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        pending = Path(tmp.name)
    try:
        with pending.open("wb") as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        if snapshot(path) != previous:
            raise ValueError("Concurrent changes")
        if previous is not None:
            pending.chmod(path.stat().st_mode & 0o777)
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)


def encode(doc: dict) -> bytes:
    return (json.dumps(doc, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode("utf-8")


def load_memory(active_file: Path, archive_file: Path) -> tuple[bytes, bytes | None, dict, dict]:
    old, backup = snapshot(active_file), snapshot(archive_file)
    if old is None:
        raise ValueError("No memory file")
    active = decode(old)
    archive = decode(backup) if backup is not None else {"schema_version": 1, "entries": []}
    return old, backup, active, archive


def check_references(root: Path, active: dict) -> tuple[list[str], list[str]]:
    """Check optional file_sha256 maps once per file. Return IDs only."""
    changed, invalid = set(), set()
    hashes = {}
    for section in SECTIONS:
        for entry in active[section]:
            key = entry["id"]
            refs = entry.get("file_sha256", {})
            if not isinstance(refs, dict):
                invalid.add(key)
                continue
            for name, expected in refs.items():
                if not isinstance(expected, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", expected):
                    invalid.add(key)
                    continue
                try:
                    path = portable_path(name)
                    if path not in hashes:
                        hashes[path] = file_digest(root, path)
                    if hashes[path] != expected.lower():
                        changed.add(key)
                except (OSError, ValueError):
                    invalid.add(key)
    return sorted(changed), sorted(invalid)


def review(root: Path, *, as_of: date | None = None, task: str = "") -> dict:
    """Suggest evidence checks and scoped regression coverage without writing project files."""
    root = root.resolve()
    directory = root / "docs/ai"
    _, _, active, archive = load_memory(directory / "memory.json", directory / "memory.archive.json")
    report = inspect(active, archive, as_of or date.today(), task)
    changed, invalid = check_references(root, active)
    corrections = {entry["id"] for entry in active["corrections"]}
    repeated = sorted(sorted(group) for ids in report["duplicates"]
                      if len(group := corrections.intersection(ids)) > 1)
    conflicts = [list(group) for group in report["conflicts"]]
    blocked = set(report["duplicate_ids"] + report["expired"] + changed + invalid)
    blocked.update(key for group in conflicts for key in group)
    pending = blocked.union(key for name in ("duplicates", "recurring_failures")
                            for group in report[name] for key in group)

    suggestions = []

    def suggest(kind: str, ids: list[str], action: str) -> None:
        if ids:
            suggestions.append({"kind": kind, "ids": ids, "action": action})

    suggest("duplicate_id", report["duplicate_ids"], "Assign unique IDs before reviewing or archiving entries.")
    suggest("invalid_reference", invalid,
            "Check each file_sha256 path and digest. Use regular project files and raw-byte SHA-256.")
    suggest("expired", report["expired"],
            "Re-run the recorded check before extending expiry. Preview archival if the advice is obsolete.")
    suggest("changed_file", changed,
            "Re-run the affected check. Update evidence, verified_at and hashes only if it still passes.")
    for ids in conflicts:
        suggest("conflict", ids, "Compare scope, owners and evidence. Narrow triggers or resolve conflicting advice.")
    for ids in report["recurring_failures"]:
        if blocked.isdisjoint(ids):
            suggest("recurring_failure", ids,
                    "Check whether the same cause recurred. Reproduce it and add a scoped regression test.")
    for ids in repeated:
        if blocked.isdisjoint(ids):
            suggest("promote_correction", ids,
                    "Confirm the same cause in separate cases. Add a failing regression test or propose a scoped "
                    "project rule with evidence and a verification step for owner review.")
    merges = [item for item in report["merge_suggestions"] if blocked.isdisjoint(item["ids"])]
    for item in merges:
        if not corrections.issuperset(item["ids"]):
            suggest("consolidate", item["ids"], item["review"])

    return {
        **report, "action": "review", "applied": False, "id": None,
        "stale_candidates": sorted(set(report["expired"] + changed + invalid)),
        "changed_files": changed, "invalid_references": invalid, "conflicts": conflicts,
        "repeated_corrections": repeated, "merge_suggestions": merges,
        "review_ids": sorted(pending), "review_count": len(pending), "suggestions": suggestions,
    }


def run(args: argparse.Namespace) -> dict:
    directory = args.target.resolve() / "docs/ai"
    active_file = directory / "memory.json"
    archive_file = directory / "memory.archive.json"
    old, backup, active, archive = load_memory(active_file, archive_file)
    report = inspect(active, archive, args.as_of, args.task)
    action = "archive" if args.archive is not None else "restore" if args.restore is not None else "audit"
    key = args.archive if args.archive is not None else args.restore
    if key is not None:
        if not key.strip() or report["duplicate_ids"]:
            raise ValueError("Ambiguous memory IDs")
        current = next(((section, index, entry) for section in SECTIONS
                        for index, entry in enumerate(active[section]) if entry["id"] == key), None)
        saved = next((r for r in archive["entries"] if r["entry"]["id"] == key), None)
        if action == "archive":
            if current is None:
                raise ValueError("Unknown active ID")
            section, index, entry = current
            if saved is None:
                record = {"section": section, "position": index, "entry": entry}
                archive["entries"].append({**record, "sha256": digest(record)})
            elif saved["section"] != section or encode(saved["entry"]) != encode(entry):
                raise ValueError("Archived evidence differs")
            active[section].pop(index)
        else:
            if saved is None or current is not None:
                raise ValueError("Missing archive ID or conflicting active ID")
            active[saved["section"]].insert(saved["position"], saved["entry"])

        if args.apply:
            proposed = encode(active)
            # Write evidence first. A failure in the second step leaves both copies.
            if saved is None:
                new_backup = encode(archive)
                replace_verified(archive_file, backup, new_backup)
                backup = new_backup
            if snapshot(archive_file) != backup:
                raise ValueError("Archive changed")
            replace_verified(active_file, old, proposed)
            report = inspect(active, archive, args.as_of, args.task)
    return {**report, "action": action, "id": key, "applied": args.apply}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."))
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    parser.add_argument("--task", default="", help="Match unexpired entries by trigger")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--review", action="store_true", help="Review file fingerprints and recurring corrections")
    actions.add_argument("--archive", action="append", metavar="ID")
    actions.add_argument("--restore", action="append", metavar="ID")
    parser.add_argument("--apply", action="store_true", help="Write the selected archive or restore")
    parser.add_argument("--format", choices=("json", "text"), default="text")
    args = parser.parse_args()
    if len(args.archive or args.restore or []) > 1:
        parser.error("Select exactly one ID per operation")
    args.archive = args.archive[0] if args.archive else None
    args.restore = args.restore[0] if args.restore else None
    if args.apply and args.archive is None and args.restore is None:
        parser.error("--apply requires --archive ID or --restore ID")
    try:
        if args.review:
            result = review(args.target, as_of=args.as_of, task=args.task)
        elif args.apply:
            directory = args.target.resolve() / "docs/ai"
            if directory.resolve() != directory:
                raise ValueError("Redirected directory")
            for name in ("memory.json", "memory.archive.json"):
                require_owned(args.target.resolve(), directory / name)
            lock = directory / ".memory-write.lock"
            lock.touch(exist_ok=False)
            try:
                result = run(args)
            finally:
                lock.unlink()
        else:
            result = run(args)
    except FileExistsError:
        parser.error("Writer lock exists. Check for another writer before retrying")
    except (OSError, RuntimeError, ValueError, KeyError, TypeError):
        parser.error("Check memory paths, entry contracts, active and archived IDs, and concurrent changes")
    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        for key, value in result.items():
            print(key + ": " + json.dumps(value))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
