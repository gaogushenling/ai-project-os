#!/usr/bin/env python3
"""Shared internals for the ai-project-os scripts.

The scripts stay dependency-free: everything here uses only the Python
standard library and travels with the package. Nothing in this module
performs side effects on import.
"""

from __future__ import annotations

import hashlib
import json
import re
import stat
from pathlib import Path

VERSION = "3.5.0"
# Only change this when shipping new managed templates and an upgrade baseline.
TEMPLATE_VERSION = "3.2.0"

REQUIRED_FILES = (
    "AGENTS.md",
    ".agents/skills/project-memory/SKILL.md",
    "docs/ai/capabilities.json",
    "docs/ai/capabilities.lock.json",
    "docs/ai/project.json",
    "docs/ai/routes.json",
    "docs/ai/memory.json",
)

REQUIRED_ROUTE_GATES = {
    "develop": {
        "define_user_outcome",
        "define_minimum_complete_scope",
        "check_relevant_product_risks",
        "define_acceptance_evidence",
    },
    "verify": {"engineering_verification", "user_flow_acceptance"},
}

AWS_KEY_PATTERN = re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")
OPENAI_KEY_PATTERN = re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")
PRIVATE_KEY_PATTERN = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")

# Credentials that must never be committed to project memory.
SECRET_PATTERNS = (
    AWS_KEY_PATTERN,
    OPENAI_KEY_PATTERN,
    PRIVATE_KEY_PATTERN,
    re.compile(
        r"(?i)\b(?:api[_-]?key|token|password|secret|private[_-]?key|connection[_-]?string)\b"
        r"\s*[:=]\s*[\"']?[^\s\"']{8,}"
    ),
)

# Narrower variant for CLI arguments, where words like "connection" can
# legitimately appear in commands or URLs.
CLI_SECRET_PATTERNS = (
    AWS_KEY_PATTERN,
    OPENAI_KEY_PATTERN,
    PRIVATE_KEY_PATTERN,
    re.compile(r"(?i)(?:api[_-]?key|token|password|secret)\s*[:=]\s*\S{8,}"),
)


def plain_target(root: Path, relative: Path) -> Path:
    """Check a fixed kit destination before creating or editing a project file."""
    if relative.is_absolute() or relative.anchor or ".." in relative.parts:
        raise ValueError(f"Expected a project-relative path: {relative}")
    path = root
    for part in relative.parts:
        path /= part
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"Review linked path manually: {relative}")
        if path == root / relative:
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError(f"Expected a single regular file: {relative}")
        elif not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"Expected a directory above {relative}")
    return path


def layer_hint(root: Path, check_parents: bool) -> tuple[int | None, str | None]:
    """Suggest a root to review without opening manifests or inheriting another layer."""
    if not root.is_dir():
        return None, None
    for depth, directory in enumerate((root, *root.parents)):
        if depth and not check_parents:
            return None, ("No local layer markers. Confirm the workspace root before setup. "
                          "Use --check-parents to look for a layer above this directory.")
        try:
            markers = [plain_target(directory, Path("docs/ai") / name).is_file()
                       for name in ("project.json", "routes.json")]
        except (OSError, ValueError):
            break  # An inaccessible or redirected component is a boundary.
        if any(markers):
            if depth and all(markers):
                distance = "1 level" if depth == 1 else f"{depth} levels"
                return depth, (f"Possible project layer {distance} up from the target. Confirm the scope. "
                               "If it covers this project, open that folder and run doctor there. "
                               "Results apply only to the requested target.")
            break  # Do not hide a partial or independent local layer.
    if depth:
        return None, ("No parent layer confirmed. Check workspace ownership and existing rules "
                      "before setting up this directory.")
    return None, None


def require_owned(root: Path, path: Path) -> Path:
    """Check an absolute file destination without crossing a nested Git boundary."""
    if not root.is_absolute() or not path.is_absolute():
        raise ValueError("Expected an absolute project root and destination")
    relative = path.relative_to(root)
    if not relative.parts or any(part.casefold() == ".git" for part in relative.parts):
        raise ValueError("Expected a project file outside Git metadata")
    plain_target(root, relative)
    parent = root
    for part in relative.parts[:-1]:
        parent /= part
        try:
            (parent / ".git").lstat()
        except FileNotFoundError:
            continue
        raise ValueError(f"Cannot write into a nested repository: {relative}")
    return path


RECORD_LANGUAGES = {"zh": "中文", "en": "English", "ja": "日本語", "ru": "Русский"}


def project_document(path: Path) -> object:
    """Read old UTF-8 BOMs without silently choosing between duplicate settings."""
    if __package__:
        from .context import unique_keys
    else:
        from context import unique_keys
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)


def saved_language(root: Path) -> str | None:
    """Return only a supported language code. Never infer one from free text or a log."""
    root = root.resolve()
    project = require_owned(root, root / "docs/ai/project.json")
    if not project.exists():
        return None
    try:
        data = project_document(project)
    except (ValueError, RecursionError) as error:
        raise ValueError("Cannot read the recording preference in docs/ai/project.json") from error
    if not isinstance(data, dict):
        raise ValueError("Expected an object in docs/ai/project.json")
    if "record_language" in data:
        lang = data["record_language"]
        if not isinstance(lang, str) or lang not in RECORD_LANGUAGES:
            raise ValueError("Expected record_language to be zh, en, ja or ru in docs/ai/project.json")
        return lang
    # Older workspaces sometimes carry an explicit locale, such as zh-CN.
    info = data.get("project")
    locale = info.get("language") if isinstance(info, dict) else None
    if isinstance(locale, str) and re.fullmatch(r"(zh|en|ja|ru)(?:[-_][A-Za-z]{2,4})?", locale, re.I):
        return locale[:2].lower()
    return None


def report_language(root: Path | None, override: str | None) -> str:
    """Keep offline previews independent of the current directory and diagnostics usable on bad input."""
    if override or root is None:
        return override or "zh"
    try:
        return saved_language(root) or "zh"
    except (OSError, ValueError, RuntimeError):
        return "zh"


def skill_selection(entry: dict) -> dict[str, str]:
    """Index a skill collection by ID without collapsing duplicate entries."""
    skills = entry.get("selected_skills", [])
    if entry.get("type") != "skill-project" or not isinstance(skills, list):
        raise ValueError("Expected a skill project with a list of selected skills")
    paths: dict[str, str] = {}
    for skill in skills:
        if not isinstance(skill, dict):
            raise ValueError("Expected an object for each selected skill")
        key, path = skill.get("id"), skill.get("installed_path")
        if not all(isinstance(value, str) and value.strip() for value in (key, path)):
            raise ValueError("Selected skills require an ID and an installed path")
        if key in paths or path in paths.values():
            raise ValueError("Duplicate selected skill ID or installed path")
        paths[key] = path
    return paths


def is_bytecode_cache(path: Path) -> bool:
    """Exclude only Python-generated bytecode in a cache directory."""
    return path.parent.name == "__pycache__" and path.suffix == ".pyc" and path.is_file()


def skill_files(path: Path) -> list[Path]:
    """Enumerate without following links or silently skipping unreadable directories."""
    files, pending = [], [path]
    while pending:
        item = pending.pop()
        info = item.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"Linked skill entry: {item.name}")
        if stat.S_ISDIR(info.st_mode):
            pending.extend(item.iterdir())
        elif item != path and stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
            files.append(item)
        else:
            raise ValueError(f"Expected plain skill content: {item.name}")
    return sorted(files)


def _update_file(digest, relative: bytes, content: bytes) -> None:
    for value in (relative, content):
        digest.update(len(value).to_bytes(8, "big"))
        digest.update(value)


def tree_hash(path: Path, *, include_bytecode: bool = False) -> str:
    """Preserve the v1.0 raw bytes and native Path ordering."""
    digest = hashlib.sha256()
    for item in skill_files(path):
        if include_bytecode or not is_bytecode_cache(item):
            _update_file(digest, item.relative_to(path).as_posix().encode(), item.read_bytes())
    return digest.hexdigest()


_TEXT_SUFFIXES = {
    ".md", ".txt", ".rst", ".csv", ".json", ".yaml", ".yml", ".toml", ".dot",
    ".py", ".sh", ".ps1", ".js", ".mjs", ".ts", ".html", ".css", ".svg",
}


def _portable_bytes(item: Path, content: bytes) -> bytes:
    """Only collapse CRLF in recognized UTF-8 text. Preserve lone CR and binary bytes."""
    if item.suffix and item.suffix.lower() not in _TEXT_SUFFIXES:
        return content
    if b"\r\n" not in content:
        return content
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        return content
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]|\r(?!\n)", text):
        return content
    return content.replace(b"\r\n", b"\n")


def portable_tree_hash(path: Path, expected: str, *, check_raw: bool = True) -> str:
    """Bind a path-sorted portable digest to an exact v1.0 lock, in one read per file."""
    if not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise ValueError("Expected a raw SHA-256 lock")
    raw = hashlib.sha256()
    leaves = []
    for item in skill_files(path):
        if is_bytecode_cache(item):
            continue
        relative = item.relative_to(path).as_posix().encode()
        content = item.read_bytes()
        if check_raw:
            _update_file(raw, relative, content)
        leaf = hashlib.sha256()
        _update_file(leaf, relative, _portable_bytes(item, content))
        leaves.append((relative, leaf.digest()))
    if check_raw and raw.hexdigest() != expected:
        raise ValueError(f"Raw skill hash mismatch for {path.name}. Migrate from the original verified checkout.")
    # Native Path ordering varies with the OS. Always order leaves by UTF-8 path bytes.
    digest = hashlib.sha256(b"ai-project-os/skill/utf8-lf/v1\0" + bytes.fromhex(expected))
    for _, leaf_hash in sorted(leaves):
        digest.update(leaf_hash)
    return digest.hexdigest()


def matches_tree_hash(path: Path, expected: str, *, lock: dict | None = None) -> bool:
    if lock is not None and "portable_sha256" in lock:
        if not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected):
            return False
        return portable_tree_hash(path, expected, check_raw=False) == lock["portable_sha256"]
    if tree_hash(path) == expected:
        return True
    # A pre-upgrade lock may include bytecode. Only an exact legacy match is safe.
    return any(is_bytecode_cache(p) for p in path.rglob("*.pyc")) and (
        tree_hash(path, include_bytecode=True) == expected
    )
