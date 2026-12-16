#!/usr/bin/env python3
"""Compare explicitly selected files without setup, writing a log or running a test."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

if __package__:
    from . import plan
    from .find_handoffs import MAX_FILES, file_digest, portable_path
else:
    import plan
    from find_handoffs import MAX_FILES, file_digest, portable_path


PROMPT = {
    "zh": "已在内存中保存指纹。现在可以在编辑器中修改并保存所选文件，也可以保持原样。按回车比较，输入 q 取消。不会执行测试。",
    "en": "Snapshot in memory. Save an edit to a selected file or leave it alone. Press Enter to compare or type q to cancel. No tests run.",
    "ja": "指紋をメモリに保存しました。対象ファイルを編集して保存するか、そのままにして Enter で比較します。q で中止します。テストは実行しません。",
    "ru": "Снимок в памяти. Сохраните изменения в выбранном файле или оставьте его как есть. Enter для сравнения, q для отмены. Тесты не запускаются.",
}


def inspect_files(root: Path, files: list[str], *, compare=None, interactive=False, lang="zh") -> dict:
    """Use the same path-to-digest mapping as handoff and the same group digest as feedback."""
    if not 1 <= len(files) <= MAX_FILES or (compare is not None and (interactive or not plan.sha256(compare))):
        raise ValueError("Invalid selection or baseline")
    names = [portable_path(name) for name in files]
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("Select distinct files")
    root = root.resolve(strict=True)

    def read():
        return {name: file_digest(root, name) for name in names}

    current = read()
    report = {"checks_run": False}
    if interactive:
        before = current
        compare = plan.digest(before)
        print(PROMPT[lang], file=sys.stderr, flush=True)
        if input().strip():
            return {**report, "status": "cancelled"}
        current = read()
        report["changed_files"] = [name for name in names if current[name] != before[name]]

    fingerprint = plan.digest(current)
    if compare is None:
        status = "snapshot"
    else:
        report["baseline_sha256"] = compare
        status = "unchanged" if fingerprint == compare else "changed"
    return {**report, "status": status, "input_sha256": fingerprint, "files": current}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", required=True, type=Path, help="Directory containing the selected files")
    parser.add_argument("--file", required=True, action="append", help="Relative file path. Repeat up to 32 times")
    parser.add_argument("--interactive", action="store_true", help="Wait for Enter, compare again and name changes")
    parser.add_argument("--lang", choices=PROMPT, default="zh", help="Language of the interactive prompt")
    parser.add_argument("--compare", help="Compare the whole selection with an earlier input_sha256")
    args = parser.parse_args()
    if hasattr(sys.stderr, "reconfigure") and not sys.stderr.isatty():
        sys.stderr.reconfigure(encoding="utf-8")
    try:
        report = inspect_files(args.target, args.file, compare=args.compare,
                               interactive=args.interactive, lang=args.lang)
    except (EOFError, KeyboardInterrupt):
        report = {"status": "cancelled", "checks_run": False}
    except (OSError, ValueError, RuntimeError):
        report = {"status": "unavailable", "checks_run": False}
        print("Check target, file paths and sizes. Choose either --interactive or --compare with a SHA-256 digest.",
              file=sys.stderr)
    print(json.dumps(report, indent=2))
    return {"snapshot": 0, "unchanged": 0, "changed": 1}.get(report["status"], 2)


if __name__ == "__main__":
    raise SystemExit(main())
