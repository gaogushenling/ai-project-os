#!/usr/bin/env python3
"""Initialize the minimal AI Project OS layer at a project or workspace root.

Template and protocol files can be refreshed with --force. Project data
files under docs/ai, including custom routes and daily logs, are never
overwritten once they exist. Merge new route definitions explicitly.

Reuse an existing ancestor layer by default. A separate child layer requires
an explicit --allow-nested choice; --force does not bypass this boundary.

This script only generates files: it does not create a Git repository or
stage, commit, or push changes. Complete adoption also verifies Git ownership
and records the reviewed collaboration layer in version history.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ASSET_ROOT = ROOT / "assets" / "project-os"
GITIGNORE_ASSET = ASSET_ROOT / ".gitignore.append"

# Project-owned data files: never overwritten by the initializer, even
# with --force. They accumulate user-filled facts and install state.
STATE_FILES = {
    Path("docs/ai/project.json"),
    Path("docs/ai/routes.json"),
    Path("docs/ai/memory.json"),
    Path("docs/ai/capabilities.json"),
    Path("docs/ai/capabilities.lock.json"),
}

sys.path.insert(0, str(ROOT / "scripts"))
from _common import RECORD_LANGUAGES, SECRET_PATTERNS, plain_target, saved_language  # noqa: E402
from record_templates import log_text, project_text  # noqa: E402
from bridge import codex_connected  # noqa: E402


def assert_safe_asset(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    if any(pattern.search(text) for pattern in SECRET_PATTERNS):
        raise ValueError(f"Refusing sensitive template asset: {path}")


def render_path(relative: Path, date: str) -> Path:
    return Path(*(part.replace("{{date}}", date) for part in relative.parts))


def render_text(text: str, *, date: str, project_name: str) -> str:
    escaped_name = json.dumps(project_name, ensure_ascii=False)[1:-1]
    return text.replace("{{date}}", date).replace("{{project_name}}", escaped_name)


def normalize_date(value: str) -> str:
    try:
        normalized = dt.date.fromisoformat(value).isoformat()
    except ValueError as error:
        raise ValueError("date must use YYYY-MM-DD") from error
    if value != normalized:
        raise ValueError("date must use YYYY-MM-DD")
    return normalized


def date_argument(value: str) -> str:
    try:
        return normalize_date(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def asset_files() -> list[Path]:
    files = [path for path in ASSET_ROOT.rglob("*") if path.is_file() and path != GITIGNORE_ASSET]
    for path in files:
        assert_safe_asset(path)
    return sorted(files)


def find_ancestor_layer(target: Path) -> Path | None:
    """Find the nearest existing layer, including across nested Git roots."""
    for ancestor in target.parents:
        if all(
            (ancestor / relative).is_file()
            for relative in ("docs/ai/project.json", "docs/ai/routes.json")
        ):
            return ancestor
    return None


def update_gitignore(target: Path, *, dry_run: bool) -> str:
    assert_safe_asset(GITIGNORE_ASSET)
    block = GITIGNORE_ASSET.read_text(encoding="utf-8").strip() + "\n"
    path = target / ".gitignore"
    original = path.read_bytes() if path.exists() else b""
    try:
        existing = original.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("Existing .gitignore must be UTF-8. Review its encoding before initialization.") from error
    if block.strip() in existing.replace("\r\n", "\n"):
        return "skipped"
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        separator = "" if not existing or existing.endswith("\n") else "\n"
        newline = "\r\n" if "\r\n" in existing else "\n"
        with path.open("ab") as stream:
            stream.write((separator + block).replace("\n", newline).encode("utf-8"))
    return "appended"


def check_root(target: Path, allow_nested: bool) -> Path:
    resolved = target.resolve()
    ancestor = find_ancestor_layer(resolved)
    if ancestor is not None and not allow_nested:
        raise ValueError(
            f"AI Project OS already exists at ancestor root: {ancestor}. "
            "Reuse that workspace layer instead of initializing another copy here. "
            "Use --allow-nested only when an independent child layer has been "
            "explicitly chosen; --force does not bypass this check."
        )
    return resolved


def language_choice(saved: str | None, requested: str | None) -> str:
    if requested is not None and requested not in RECORD_LANGUAGES:
        raise ValueError("Choose zh, en, ja or ru")
    if saved and requested and saved != requested:
        raise ValueError(f"Project records use {saved}. To change future records, edit record_language in "
                         "docs/ai/project.json. Initialization preserves that file even with --force.")
    return saved or requested or "zh"


def ask_language() -> str | None:
    labels = []
    choices = {"": "zh"}
    for n, (code, label) in enumerate(RECORD_LANGUAGES.items(), 1):
        labels.append(f"{n}. {label} ({code})")
        for key in (str(n), code, label.casefold()):
            choices[key] = code
    print("项目日志、记忆和交接记录使用哪种语言？ / Project record language?")
    print("  ".join(labels))
    while True:
        try:
            answer = input("选择 / Choose [1] · q 取消 / cancel: ").strip().casefold()
        except EOFError:
            return None
        if answer in {"q", "quit", "cancel", "取消", "キャンセル", "отмена"}:
            return None
        if answer in choices:
            return choices[answer]
        print("请输入 1–4 或语言代码 / Enter 1–4 or zh, en, ja, ru.")


def initialize(
    target: Path,
    *,
    date: str,
    force: bool = False,
    dry_run: bool = False,
    allow_nested: bool = False,
    lang: str | None = None,
) -> list[tuple[str, str]]:
    date = normalize_date(date)
    resolved = check_root(target, allow_nested)
    language = language_choice(saved_language(resolved), lang)
    results: list[tuple[str, str]] = []
    sources = [(source, render_path(source.relative_to(ASSET_ROOT), date)) for source in asset_files()]
    # Reject redirected destinations before creating any part of the layer.
    plain_target(resolved, Path(".gitignore"))
    for _, relative in sources:
        plain_target(resolved, relative)
    # Verify local rules before creating protocol or state files.
    ignore_action = update_gitignore(resolved, dry_run=dry_run)
    for source, relative in sources:
        destination = resolved / relative
        exists = destination.exists()
        if exists and (relative in STATE_FILES or relative.is_relative_to("docs/ai/logs")):
            action = "protected"
        elif exists and not force:
            action = "skipped"
        else:
            action = "overwritten" if exists else "created"
            if not dry_run:
                destination.parent.mkdir(parents=True, exist_ok=True)
                text = source.read_text(encoding="utf-8")
                if relative == Path("docs/ai/project.json"):
                    text = project_text(text, language)
                elif relative.is_relative_to("docs/ai/logs"):
                    text = log_text(date, language)
                rendered = render_text(text, date=date, project_name=resolved.name)
                destination.write_text(rendered, encoding="utf-8", newline="\n")
        results.append((action, relative.as_posix()))

    results.append((ignore_action, ".gitignore"))
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default=".", help="Target project or workspace root")
    parser.add_argument(
        "--date",
        default=dt.date.today().isoformat(),
        type=date_argument,
        help="Date for the initial log (YYYY-MM-DD)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing")
    parser.add_argument("--lang", choices=RECORD_LANGUAGES,
                        help="Language of new project records. First terminal setup asks. Unattended default: zh.")
    parser.add_argument("--interactive", action="store_true",
                        help="Show the plan and require yes before creating any files")
    parser.add_argument("--force", action="store_true", help="Refresh protocol templates, preserving project data, routes and logs")
    parser.add_argument(
        "--allow-nested",
        action="store_true",
        help="Explicitly create an independent layer below an existing workspace layer",
    )
    args = parser.parse_args()

    target = Path(args.target)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    if args.interactive and args.force:
        parser.error("Interactive setup preserves existing instructions. Use upgrade to review replacements.")
    try:
        root = check_root(target, args.allow_nested)
        saved = saved_language(root)
        language = language_choice(saved, args.lang)
        terminal = sys.stdin is not None and sys.stdin.isatty() and sys.stdout.isatty()
        if args.interactive and not args.dry_run and sys.stdin is None:
            print("Cancelled. No files changed.")
            return 0
        if args.interactive and not terminal:
            for stream in (sys.stdin, sys.stdout):
                if hasattr(stream, "reconfigure") and not stream.isatty():
                    stream.reconfigure(encoding="utf-8")
        if not args.dry_run and not saved and not args.lang and (terminal or args.interactive):
            language = ask_language()
            if language is None:
                print("已取消 / Cancelled. No files changed.")
                return 0
        print(f"record_language = {language}")
        if not saved and (root / "docs/ai/project.json").exists():
            print("Existing project.json is protected. Set record_language there to persist this preference.")
        options = dict(date=args.date, allow_nested=args.allow_nested, lang=language)
        if args.interactive and not args.dry_run:
            preview = initialize(root, **options, dry_run=True)
            print(f"Preview for {root}")
            for action, relative in preview:
                print(f"{action:11} {relative}")
            print("Only the listed files change. No Git operations or software installation.")
            confirm = {
                "zh": "按预演创建文件并更新忽略规则？",
                "en": "Create the planned files and update ignore rules?",
                "ja": "表示したファイルを作成し、除外設定を更新しますか？",
                "ru": "Создать указанные файлы и обновить правила игнорирования?",
            }
            try:
                answer = input(f"{confirm[language]} [yes/N] ")
            except EOFError:
                answer = ""
            if answer.strip().casefold() not in {"yes", "y", "是", "はい", "да"}:
                print("Cancelled. No files changed.")
                return 0
            if (root != target.resolve() or saved != saved_language(root)
                    or preview != initialize(root, **options, dry_run=True)):
                raise ValueError("The plan changed during preview. Inspect the target again.")
        results = initialize(root, **options, force=args.force, dry_run=args.dry_run)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    mode = "DRY RUN" if args.dry_run else "INITIALIZED"
    print(f"AI Project OS {mode}: {target.resolve()}")
    for action, relative in results:
        print(f"{action:11} {relative}")
    if ("skipped", "AGENTS.md") in results:
        entry = target / "AGENTS.md"
        try:
            connected = (entry.resolve().is_relative_to(target.resolve())
                         and codex_connected(entry.read_text(encoding="utf-8-sig")))
        except (OSError, ValueError):
            connected = False
        if not connected:
            print("Review the existing AGENTS.md. Preview a minimal bridge with "
                  "python scripts/aios.py bridge --tool codex --target <project-root>")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
