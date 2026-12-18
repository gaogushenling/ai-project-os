#!/usr/bin/env python3
"""Inspect one file in an existing CodeGraph SQLite index without starting the indexer."""
from __future__ import annotations

import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import sys
import time

if __package__:
    from ._common import plain_target
    from .find_handoffs import file_digest, portable_path, safe_text
else:
    from _common import plain_target
    from find_handoffs import file_digest, portable_path, safe_text


INDEX = Path(".codegraph/codegraph.db")
KINDS = ("calls", "imports", "extends", "implements", "instantiates", "references", "decorates")
MAX_SOURCE = 4 * 1024 * 1024


class Unavailable(ValueError):
    """A checked fallback reason. Never return raw database errors."""


def version(root):
    db = plain_target(root, INDEX)
    for ext in ("-wal", "-journal"):
        sidecar = plain_target(root, Path(str(INDEX) + ext))
        if sidecar.exists() and sidecar.stat().st_size:
            raise Unavailable("index_busy")
    try:
        stat = db.stat()
    except FileNotFoundError:
        raise Unavailable("not_indexed") from None
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def check_input(db, root, name):
    matches = db.execute("SELECT content_hash FROM files WHERE path=? LIMIT 2", (name,)).fetchall()
    if len(matches) != 1:
        return "unknown"
    item = matches[0]
    if not isinstance(item[0], str) or not re.fullmatch("[a-f0-9]{64}", item[0]):
        return "unknown"
    try:
        if plain_target(root, Path(name)).stat().st_size > MAX_SOURCE:
            return "unchecked"
        return "matched" if file_digest(root, name) == item[0] else "changed"
    except (OSError, ValueError):
        return "unavailable"


def relations(db, name, symbol, limit, incoming):
    left, right = ("target", "source") if incoming else ("source", "target")
    # The two column names are constants. All project inputs are bound parameters.
    sql = f"""SELECT n.name, e.kind, other.file_path, other.name, other.start_line
              FROM nodes n JOIN edges e ON n.id=e.{left}
              JOIN nodes other ON other.id=e.{right}
              WHERE n.file_path=? AND (? IS NULL OR n.name=?)
                AND other.file_path!=n.file_path AND e.kind IN ({','.join('?' for _ in KINDS)})
              LIMIT ?"""
    rows = db.execute(sql, (name, symbol, symbol, *KINDS, limit + 1)).fetchall()
    result, skipped = [], 0
    for local, kind, path, remote, line in rows[:limit]:
        try:
            path = portable_path(path)
            safe_text(local)
            safe_text(remote)
            if (not isinstance(line, int) or line < 1 or kind not in KINDS
                    or max(len(local), len(remote), len(path)) > 512):
                raise ValueError
        except (ValueError, TypeError):
            skipped += 1
            continue
        result.append({"symbol": local, "edge": kind, "file": path, "peer": remote, "line": line})
    return result, len(rows) > limit, skipped


def inspect(root: Path, name: str, symbol=None, limit=10):
    root = root.resolve(strict=True)
    if not root.is_dir() or not 1 <= limit <= 50:
        raise ValueError
    name = portable_path(name)
    if symbol is not None:
        safe_text(symbol)
    base = {"schema_version": 1, "advisory_only": True, "file": name, "symbol": symbol}
    try:
        before = version(root)
        path = (root / INDEX).as_uri() + "?mode=ro&immutable=1"
        with closing(sqlite3.connect(path, uri=True, timeout=1)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1024 * 1024)
            deadline = time.monotonic() + 5
            db.set_progress_handler(lambda: time.monotonic() > deadline, 10000)
            tables = db.execute("""SELECT name, type, sql FROM sqlite_schema
                                   WHERE name IN ('nodes','edges','files')""").fetchall()
            if len(tables) != 3 or any(t != "table" or "VIRTUAL" in sql.upper() for _, t, sql in tables):
                raise Unavailable("unsupported_schema")
            found = db.execute("""SELECT 1 FROM nodes WHERE file_path=?
                                  AND (? IS NULL OR name=?) LIMIT 1""", (name, symbol, symbol)).fetchone()
            if not found:
                raise Unavailable("no_match")
            hits = {}
            more, skipped = False, 0
            checked = {name: check_input(db, root, name)}
            for key in ("incoming", "outgoing"):
                rows, truncated, unsafe = relations(db, name, symbol, limit, key == "incoming")
                hits[key] = rows
                more |= truncated
                skipped += unsafe
                for row in rows:
                    peer = row["file"]
                    if peer not in checked:
                        checked[peer] = check_input(db, root, peer)
                    row["input"] = checked[peer]
        if before != version(root):
            raise Unavailable("index_changed")
    except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
        reason = str(exc) if isinstance(exc, Unavailable) else "unreadable_index"
        return {**base, "status": "unavailable", "reason": reason, "next": "search_source"}
    review = more or skipped or any(value != "matched" for value in checked.values())
    return {**base, **hits, "input": checked[name], "truncated": more, "omitted": skipped,
            "status": "review" if review else "matched", "next": "verify_in_source"}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."), help="One indexed repository root")
    parser.add_argument("--file", required=True, help="Project-relative indexed source path")
    parser.add_argument("--symbol", help="Exact node name in the selected file")
    parser.add_argument("--limit", type=int, default=10, help="1 to 50 cross-file edges per direction")
    parser.add_argument("--strict", action="store_true", help="Exit 1 on stale, incomplete or missing data")
    args = parser.parse_args()
    try:
        result = inspect(args.target, args.file, args.symbol, args.limit)
    except (ValueError, OSError, RuntimeError):
        parser.error("Check project root, relative file, symbol and limit")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(args.strict and result["status"] != "matched")


if __name__ == "__main__":
    sys.exit(main())
