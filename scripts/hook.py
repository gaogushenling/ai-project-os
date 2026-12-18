#!/usr/bin/env python3
"""Read a Codex or Claude Code command-hook event. Never install hooks or run payload commands."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

if __package__:
    from . import board, feedback
    from ._common import RECORD_LANGUAGES, report_language
    from .find_handoffs import unique_keys
else:
    import board
    import feedback
    from _common import RECORD_LANGUAGES, report_language
    from find_handoffs import unique_keys


MAX_EVENT = 1024 * 1024
MESSAGES = {
    "zh": ("已核对 {n} 项，{left} 项尚未核实，{stop} 项需要先处理。请核对项目要求和当前授权。",
           "请只读查看未解决的检查并说明阻塞原因。不要自动重试、改文件或扩大授权。"),
    "en": ("Checked {n} items. {left} still need verification, {stop} require attention first. Check project rules and permissions.",
           "Review the unresolved checks and report blockers. Do not retry, edit files or expand permissions."),
    "ja": ("全{n}件のうち未確認は{left}件、優先して対処する項目は{stop}件です。規則と権限を確認してください。",
           "未解決の項目を読み取り専用で確認し、原因を報告してください。再試行、編集、権限の拡大は行わないでください。"),
    "ru": ("Проверено задач — {n}. Осталось подтвердить — {left}. Требуют внимания в первую очередь — {stop}. Сверьте правила и права.",
           "Просмотрите проверки и сообщите о препятствиях. Не повторяйте запуск, не правьте файлы и не расширяйте права."),
}


def summarize(root, task, plan, routes):
    if task:
        result = feedback.review(root, task, routes)
        return 1, int(result["status"] != "verified"), int(result["status"] == "stop" or result["relay"] == "failed")
    if plan is None or not plan.is_file():
        raise ValueError
    with plan.open("rb") as stream:
        raw = stream.read(board.MAX_PLAN_BYTES + 1)
    if len(raw) > board.MAX_PLAN_BYTES:
        raise ValueError
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    items = board.build(root, data, routes=routes, require_verified=True)["tasks"]
    return (len(items), sum(not row["current"] for row in items),
            sum(row["conflict"] or row["feedback"]["status"] == "stop" or row["status"] == "failed"
                for row in items))


def respond(event, root, *, task=None, plan=None, routes=None, lang=None, block_once=False):
    # The payload never chooses a repository, plan, task, check, permission or command.
    if not isinstance(event, dict) or event.get("hook_event_name") not in ("SessionStart", "Stop"):
        raise ValueError
    cwd = event.get("cwd")
    if not isinstance(cwd, str) or not Path(cwd).is_absolute() or not root.is_absolute():
        raise ValueError
    if os.path.normcase(os.path.normpath(cwd)) != os.path.normcase(str(root)):
        raise ValueError
    name = event["hook_event_name"]
    if name == "Stop" and type(event.get("stop_hook_active")) is not bool:
        raise ValueError
    root = root.resolve(strict=True)
    n, left, stop = summarize(root, task, plan, routes or ["verify"])
    template, reason = MESSAGES[report_language(root, lang)]
    notice = "AI Project OS · " + template.format(n=n, left=left, stop=stop)
    if name == "SessionStart":
        return {"hookSpecificOutput": {"hookEventName": name, "additionalContext": notice}}
    if block_once and stop and not event["stop_hook_active"]:
        return {"decision": "block", "reason": notice + " " + reason}
    return {"systemMessage": notice} if left else {}


class EventParser(argparse.ArgumentParser):
    def error(self, message):
        # Hook hosts may treat argparse's usual exit code 2 as an instruction to continue.
        raise ValueError


def main():
    parser = EventParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", required=True, type=Path, help="Trusted absolute project root, must match event cwd")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--task", help="Exact task set in trusted configuration")
    group.add_argument("--plan", type=Path, help="Trusted board plan, use an absolute path")
    parser.add_argument("--route", action="append", help="Repeat as needed, default verify")
    parser.add_argument("--lang", choices=RECORD_LANGUAGES)
    parser.add_argument("--block-once", action="store_true", help="Ask for one read-only review on Stop for failures")
    try:
        args = parser.parse_args()
        if args.task is not None and not args.task.strip():
            raise ValueError
        raw = sys.stdin.buffer.read(MAX_EVENT + 1)
        if len(raw) > MAX_EVENT or (args.plan and not args.plan.is_absolute()):
            raise ValueError
        event = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
        output = respond(event, args.target, task=args.task, plan=args.plan, routes=args.route,
                         lang=args.lang, block_once=args.block_once)
    except (ValueError, OSError, RuntimeError, KeyError, TypeError):
        # Exit 2 has special continuation semantics on Stop. Never use it for bad input.
        print("AI Project OS: check hook event, absolute paths, task and local evidence.", file=sys.stderr)
        return 1
    print(json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
