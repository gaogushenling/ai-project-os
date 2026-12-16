#!/usr/bin/env python3
"""Preview, apply or roll back template upgrades or additive links for two native entries."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from difflib import SequenceMatcher, unified_diff
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "scripts"))
from _common import TEMPLATE_VERSION, VERSION, saved_language  # noqa: E402
from bridge import CODEX_BLOCK, has_managed_block  # noqa: E402
from validate_project_os import validate  # noqa: E402

BASE = "be6078b"
PREVIOUS = ("0.2.0", "0.3.0", "1.0.0", "1.3.0", "1.4.0", "2.0.0", "2.3.0", "3.0.0", "3.0.1", "3.1.0")
PROTOCOLS = ("AGENTS.md", ".agents/skills/project-memory/SKILL.md")
HISTORY = ".agents/local/upgrades"

NATIVE_PREFIX = "<!-- ai-project-os:native"
# Version the small pointer contract separately from full template releases.
NATIVE_NOTES = {
    "zh": (
        "按项目原有规则读取 `.agents/skills/project-memory/SKILL.md`，保留所有必读材料、验收门禁和授权边界。",
        "从协作层根目录按 `docs/ai/routes.json` 选择任务路由。`focus` 仅辅助定位材料。"
        "跨仓前确认归属，复用记忆和交接结论前核对原始证据。",
    ),
    "en": (
        "Read `.agents/skills/project-memory/SKILL.md` under local rules. Keep all required reads, checks and permissions.",
        "Match `docs/ai/routes.json` at the collaboration root. Use `focus` only to locate evidence. "
        "Check repository ownership and verify memory and handoffs against their sources before reuse.",
    ),
    "ja": (
        "プロジェクトの規則に従って `.agents/skills/project-memory/SKILL.md` を読み、必読資料、検証条件、権限の範囲を守ります。",
        "共同作業ルートの `docs/ai/routes.json` でルートを選びます。`focus` は資料の検索だけに使います。"
        "リポジトリの管理範囲を確認し、メモリや引き継ぎを再利用する前に元の証拠と照合します。",
    ),
    "ru": (
        "Прочитайте `.agents/skills/project-memory/SKILL.md` по правилам проекта. "
        "Соблюдайте требования к чтению, проверкам и полномочиям.",
        "Выберите маршрут в `docs/ai/routes.json` от корня совместной работы. Используйте `focus` только для поиска. "
        "Уточните границы репозиториев и сверьте память и записи о передаче задач с первоисточниками.",
    ),
}


def native_block(note: str) -> str:
    return f"{NATIVE_PREFIX}:v1:begin -->\n{note}\n{NATIVE_PREFIX}:v1:end -->"


def native_plan(files: dict[str, bytes], lang: str | None) -> dict[str, tuple[bytes, bytes]]:
    """Append to two project-owned entries once. Never infer a template baseline."""
    existing = any(NATIVE_PREFIX.encode() in data for data in files.values())
    languages = {lang} if lang else set(NATIVE_NOTES)
    changes = {}
    for index, name in enumerate(PROTOCOLS):
        before = files[name]
        text = before.decode("utf-8-sig")
        normalized = text.replace("\r\n", "\n")
        if marker(normalized) or not normalized.strip() or "\0" in normalized:
            raise ValueError(f"{name}: --native requires two nonempty, unversioned project-owned entries")
        if name == "AGENTS.md":
            has_managed_block(normalized, CODEX_BLOCK, name)  # Refuse broken bridge pointers.
        if existing:
            languages = {key for key in languages
                         if f"\n{native_block(NATIVE_NOTES[key][index])}\n" in f"\n{normalized}\n"}
            if normalized.count(NATIVE_PREFIX) != 2 or not languages:
                raise ValueError(f"{name}: review incomplete, modified or mismatched native blocks")
            continue
        newline = "\r\n" if "\r\n" in text else "\n"
        padding = "\n" if text.endswith("\n") else "\n\n"
        suffix = padding + native_block(NATIVE_NOTES[lang or "zh"][index]) + "\n"
        changes[name] = before, before + suffix.replace("\n", newline).encode("utf-8")
    return changes


def merge(base: str, local: str, incoming: str) -> str:
    """Apply non-overlapping line edits. Retain unchanged local lines verbatim."""
    bom = "\ufeff" if local.startswith("\ufeff") else ""
    raw = local.removeprefix(bom).splitlines(keepends=True)
    original = base.replace("\r\n", "\n").splitlines(keepends=True)
    current = [line.replace("\r\n", "\n") for line in raw]
    new = incoming.replace("\r\n", "\n").splitlines(keepends=True)
    newline = "\r\n" if any(s.endswith("\r\n") for s in raw) else "\n"
    result = original.copy()
    edits = []
    ours = {}
    for tag, i, j, a, b in SequenceMatcher(None, original, current, autojunk=False).get_opcodes():
        if tag == "equal":
            result[i:j] = raw[a:b]
        else:
            ours[i, j] = current[a:b]
            edits.append((i, j, raw[a:b]))
    for tag, i, j, a, b in SequenceMatcher(None, original, new, autojunk=False).get_opcodes():
        if tag == "equal" or ours.get((i, j)) == new[a:b]:
            continue
        for start, end in ours:
            # An insertion at the edge of a replacement can coexist with it.
            if (start < j and i < end) or (i == j == start == end):
                raise ValueError(f"conflict near baseline line {i + 1}")
        edits.append((i, j, [line.replace("\n", newline) for line in new[a:b]]))
    for i, j, lines in sorted(edits, reverse=True):
        result[i:j] = lines
    return bom + "".join(result)


def safe(root: Path, name: str, *, selecting_root: bool = False) -> Path:
    """Reject links, reparse points and nested Git roots on protocol and backup paths."""
    path = root
    for part in Path(name).parts:
        path /= part
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"Refusing linked path: {path}")
        if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode) and info.st_nlink == 1):
            raise ValueError(f"Expected a single regular file or directory: {path}")
        if not selecting_root and stat.S_ISDIR(info.st_mode) and os.path.lexists(path / ".git"):
            raise ValueError(f"Refusing to cross a nested Git boundary: {path}")
    return path


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check(root: Path) -> None:
    findings = validate(root)
    errors = [f"{item.code} ({item.path})" for item in findings if item.level == "ERROR"]
    if errors:
        raise ValueError("Validation failed: " + ", ".join(errors))


def marker(text: str) -> str | None:
    """Recognize one complete version marker, never a substring in prose."""
    lines = re.findall(r"^[ \t]*<!--\s*AI Project OS\b[^\n]*", text, flags=re.MULTILINE)
    if not lines:
        return None
    match = re.fullmatch(r"<!-- AI Project OS (\S+) -->", lines[0].strip())
    if len(lines) != 1 or not match or match[1] not in (*PREVIOUS, TEMPLATE_VERSION):
        raise ValueError("unsupported or conflicting version markers")
    return match[1]


def plan(root: Path, from_version: str | None, native: bool = False,
         lang: str | None = None) -> dict[str, tuple[bytes, bytes]]:
    files = {name: safe(root, name).read_bytes() for name in PROTOCOLS}
    if native or any(NATIVE_PREFIX.encode() in data for data in files.values()):
        if from_version:
            raise ValueError("Native entries have no template baseline")
        if not lang and not any(NATIVE_PREFIX.encode() in data for data in files.values()):
            lang = saved_language(root)
        return native_plan(files, lang)
    changes = {}
    conflicts = []
    for name, before in files.items():
        local = before.decode("utf-8")
        normalized = local.removeprefix("\ufeff").replace("\r\n", "\n")
        try:
            version = marker(normalized)
            if version == TEMPLATE_VERSION:
                continue
            # A project-native entry connected by bridge is owned by the project.
            # Updating the managed skill must not rewrite its pointer or its rules.
            if version is None and name == "AGENTS.md" and has_managed_block(normalized, CODEX_BLOCK, name):
                continue
            origin = version or BASE
            base = (ROOT / "assets/baselines" / origin / (Path(name).name + ".txt")).read_text(encoding="utf-8")
            if not version and base not in normalized and from_version != BASE:
                raise ValueError(f"unknown baseline. Verify its origin before using --from-version {BASE}. "
                                 "For two project-owned entries preview --native --dry-run --diff.")
            incoming = (ROOT / "assets/project-os" / name).read_text(encoding="utf-8")
            merged = merge(base, local, incoming)
            if marker(merged.removeprefix("\ufeff").replace("\r\n", "\n")) != TEMPLATE_VERSION:
                raise ValueError("unexpected merged version")
            after = merged.encode("utf-8")
        except ValueError as error:
            conflicts.append(f"{name}: {error}")
            continue
        if after != before:
            changes[name] = (before, after)
    if conflicts:
        raise ValueError("\n".join(conflicts))
    return changes


def require_ignored_backup(backup: Path) -> None:
    """Check the exact prospective file using the nearest worktree's effective rules."""
    if not any(os.path.lexists(parent / ".git") for parent in backup.parents):
        return
    cwd = next(parent for parent in backup.parents if parent.is_dir())
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    message = "Cannot confirm that Git ignores the backup. Ensure .agents/local/ is ignored."
    try:
        result = subprocess.run(
            ["git", "--no-optional-locks", "-c", "core.fsmonitor=false",
             "check-ignore", "--quiet", "--", backup.relative_to(cwd).as_posix()],
            cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(message) from error
    if result.returncode != 0:
        raise ValueError(message)


def origins(changes: dict[str, tuple[bytes, bytes]]) -> str:
    if any(NATIVE_PREFIX.encode() in new for _, new in changes.values()):
        return "native"
    versions = {marker(old.decode("utf-8-sig").replace("\r\n", "\n")) or BASE
                for old, _ in changes.values()}
    return " + ".join(sorted(versions)) or TEMPLATE_VERSION


def save(root: Path, changes: dict[str, tuple[bytes, bytes]]) -> str:
    record = {
        "base": origins(changes),
        "version": TEMPLATE_VERSION,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "files": {name: {"original": old.decode("utf-8"), "after_sha256": digest(new)}
                  for name, (old, new) in changes.items()},
    }
    data = json.dumps(record, ensure_ascii=False, indent=2).encode("utf-8")
    key = digest(data)
    backup = safe(root, f"{HISTORY}/{key}.json")
    require_ignored_backup(backup)
    backup.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    flags = os.O_CREAT | os.O_WRONLY | os.O_EXCL | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(backup, flags, 0o600), "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return key


def restore_plan(root: Path, key: str) -> dict[str, tuple[bytes, bytes]]:
    if not re.fullmatch("[a-f0-9]{64}", key):
        raise ValueError("Expected the full rollback ID")
    data = safe(root, f"{HISTORY}/{key}.json").read_bytes()
    if digest(data) != key:
        raise ValueError("Backup checksum mismatch")
    record = json.loads(data)
    files = record.get("files") if isinstance(record, dict) else None
    if not isinstance(files, dict) or not files or not set(files).issubset(PROTOCOLS):
        raise ValueError("Invalid backup file list")
    changes = {}
    for name, item in files.items():
        if not isinstance(item, dict) or not isinstance(item.get("original"), str):
            raise ValueError(f"Invalid backup: {name}")
        current = safe(root, name).read_bytes()
        if digest(current) != item.get("after_sha256"):
            raise ValueError(f"Refusing rollback: {name} changed after upgrade")
        changes[name] = (current, item["original"].encode("utf-8"))
    return changes


def replace(path: Path, data: bytes) -> None:
    mode = stat.S_IMODE(path.stat().st_mode)
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.chmod(mode)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def write_checked(root: Path, changes: dict[str, tuple[bytes, bytes]]) -> None:
    written = []
    try:
        for name, (old, new) in changes.items():
            path = safe(root, name)
            if path.read_bytes() != old:
                raise ValueError(f"Concurrent change: {name}")
            replace(path, new)
            written.append(name)
        check(root)
    except BaseException:
        failures = []
        for name in reversed(written):
            old, new = changes[name]
            try:
                path = safe(root, name)
                if path.read_bytes() != new:
                    raise ValueError("file changed")
                replace(path, old)
            except (OSError, ValueError) as error:
                failures.append(f"{name}: {error}")
        if failures:
            raise ValueError("Manual recovery required: " + ", ".join(failures))
        raise


def run(target: Path, *, apply: bool = False, rollback: str | None = None,
        from_version: str | None = None, dry_run: bool = False, diff: bool = False,
        native: bool = False, lang: str | None = None) -> None:
    if native and (rollback is not None or from_version):
        raise ValueError("--native cannot be combined with --rollback or --from-version")
    if lang is not None and (not native or lang not in NATIVE_NOTES):
        raise ValueError("Choose --lang with --native only")
    preview = dry_run or not (apply or rollback is not None)
    if diff and not preview:
        raise ValueError("--diff requires a preview. Add --dry-run and omit --apply.")
    target = target.absolute()
    root = safe(target.parent, target.name, selecting_root=True).resolve(strict=True)
    for name in (*PROTOCOLS, HISTORY, ".gitignore"):
        safe(root, name)
    check(root)
    changes = restore_plan(root, rollback) if rollback is not None else plan(root, from_version, native, lang)
    if rollback:
        action = f"rollback {rollback}"
    elif not changes:
        action = "upgrade check (no protocol changes)"
    elif origins(changes) == "native":
        action = f"add native links (kit {VERSION})"
    else:
        action = f"upgrade {origins(changes)} -> {TEMPLATE_VERSION}"
    print(("DRY RUN " if preview else "") + action)
    for name in PROTOCOLS:
        print("change" if name in changes else "preserve", name)
    print("preserve docs/ai/ and .gitignore")
    if diff:
        for name, (before, after) in changes.items():
            for line in unified_diff(before.decode("utf-8").splitlines(), after.decode("utf-8").splitlines(),
                                     fromfile=f"a/{name}", tofile=f"b/{name}", lineterm=""):
                # Escape terminal controls from project-owned text.
                print("".join(c if c.isprintable() or c == "\t" else ascii(c)[1:-1] for c in line))
    if preview or not changes:
        return
    if rollback is None:
        key = save(root, changes)
        print(f"Rollback ID: {key}", flush=True)
    write_checked(root, changes)
    print("Validation completed without errors")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, type=Path, help="Existing collaboration root")
    parser.add_argument("--dry-run", action="store_true", help="Preview upgrade or rollback without writing")
    parser.add_argument("--diff", action="store_true",
                        help="Show local instruction text in a preview only. Keep the output private.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--apply", action="store_true", help="Apply an upgrade after checking both files")
    modes.add_argument("--rollback", metavar="ID", help="Restore an upgrade by ID unless --dry-run")
    parser.add_argument("--from-version", choices=[BASE], help="Confirmed origin for customized protocol files")
    parser.add_argument("--native", action="store_true",
                        help="Append managed links to two unversioned, project-owned entries")
    parser.add_argument("--lang", choices=NATIVE_NOTES, help="Language for new --native links (default: project preference or zh)")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure") and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    if args.apply and args.dry_run or args.rollback is not None and args.from_version:
        parser.error("Incompatible options")
    try:
        run(**vars(args))
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
