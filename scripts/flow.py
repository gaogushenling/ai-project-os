#!/usr/bin/env python3
"""Plan reusable handoffs and inspect the next open stages. No actions are executed or authorized."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

if __package__:
    from . import board, board_report, coordination, plan
    from ._common import RECORD_LANGUAGES, report_language
    from .find_handoffs import safe_text, unique_keys
else:
    import board, board_report, coordination, plan
    from _common import RECORD_LANGUAGES, report_language
    from find_handoffs import safe_text, unique_keys


# Each example starts with a separate evidence file. Editing the implementation
# must not invalidate the earlier specification or reproduction.
TEMPLATES = {
    "feature": (
        ("交付筛选导出", "Ship filtered export", "絞り込み結果を出力する", "Добавить экспорт с фильтром"),
        ("spec", "docs/export.md", "writing-plans",
         ("需求", "Scope", "要件", "Требования"),
         ("导出规则", "Export contract", "出力仕様", "Правила экспорта"),
         ("写明空列表的处理方式", "Define empty results", "空の場合の動作を決める", "Указать поведение без данных")),
        ("build", "src/export.py", "test-driven-development",
         ("开发", "Build", "実装", "Разработка"),
         ("筛选导出", "Filtered export", "出力処理", "Экспорт с фильтром"),
         ("导出结果只含选中行", "Export only selected rows", "選択行だけを出力する", "Выгрузить только выбранные строки")),
        ("比对页面与导出文件", "Compare the file with the page", "画面とファイルを照合する", "Сверить файл с экраном"),
    ),
    "bugfix": (
        ("修复导出丢行", "Fix missing rows in exports", "出力時の行抜けを直す", "Исправить потерю строк при экспорте"),
        ("reproduce", "tests/test_export.py", "systematic-debugging",
         ("复现", "Reproduce", "再現", "Воспроизведение"),
         ("回归用例", "Regression test", "回帰テスト", "Регрессионный тест"),
         ("确认旧版漏掉最后一行", "Confirm the old version drops the last row",
          "旧版で最終行が欠けることを確認する", "Подтвердить потерю последней строки в старой версии")),
        ("fix", "src/export.py", "test-driven-development",
         ("修复", "Fix", "修正", "Исправление"),
         ("导出修复", "Export patch", "修正差分", "Исправленный экспорт"),
         ("回归用例通过", "Regression test passes", "回帰テストが通る", "Регрессионный тест проходит")),
        ("核对单行和多行导出", "Check single and multiple rows", "1 行と複数行の出力を確かめる", "Проверить одну и несколько строк"),
    ),
    "refactor": (
        ("拆分导出逻辑", "Extract export logic", "出力処理を分離する", "Выделить логику экспорта"),
        ("baseline", "tests/test_export.py", "test-driven-development",
         ("基线", "Baseline", "基準", "Исходное поведение"),
         ("行为测试", "Characterization tests", "既存仕様のテスト", "Тесты текущего поведения"),
         ("固定列顺序和编码", "Pin column order and encoding", "列順と文字コードを固定する", "Зафиксировать порядок столбцов и кодировку")),
        ("extract", "src/export.py", "refactor-plan",
         ("重构", "Refactor", "変更", "Рефакторинг"),
         ("独立导出函数", "Export function", "出力関数", "Функция экспорта"),
         ("保留调用接口", "Preserve the public API", "公開 API を維持する", "Сохранить публичный API")),
        ("逐字节比对输出", "Compare output byte for byte", "出力をバイト単位で照合する", "Побайтово сравнить результат"),
    ),
    "review": (
        ("评审导出变更", "Review export changes", "出力の変更を確認する", "Проверить изменения экспорта"),
        ("scope", "src/export.py", "acquire-codebase-knowledge",
         ("影响面", "Impact", "影響範囲", "Зона влияния"),
         ("调用方清单", "Caller list", "呼び出し元一覧", "Список мест вызова"),
         ("核对受影响的入口", "Check affected callers", "影響を受ける呼び出し元を確認する", "Проверить затронутые вызовы")),
        ("coverage", "tests/test_export.py", "verification-before-completion",
         ("覆盖范围", "Coverage", "テスト範囲", "Покрытие"),
         ("测试缺口", "Missing cases", "不足するケース", "Пробелы в тестах"),
         ("检查空列表用例", "Check the empty case", "空のケースを確認する", "Проверить пустой список")),
        ("逐项核对风险和依据", "Check evidence for each risk", "リスクごとに根拠を確認する", "Сверить обоснование каждого риска"),
    ),
}


def template(name, lang="zh"):
    """Return fresh, editable JSON. Only the example strings are translated."""
    index = board_report.LANGUAGES.index(lang)
    goal, first, second, final = TEMPLATES[name]
    parent = name.upper() + "-1"
    tasks, stages = [], {}

    def add(suffix, files, writes, deps, skill, role, deliverable, check, review=False):
        key = f"{parent}-{suffix}"
        tasks.append({"id": key, "owner": role[index], "check": check[index],
                      "files": files, "writes": writes, "depends_on": deps})
        stages[key] = {"role": role[index], "skills": [skill], "mcp": ["codegraph"] if suffix == "scope" else [],
                       "deliverable": deliverable[index], "paused": False, "review_required": review, "reviewed": None}
        return key

    ids, files = [], []
    for suffix, path, skill, role, output, check in (first, second):
        files.append(path)
        # Review has two independent, read-only branches. The other examples
        # use a chain in which the implementation depends on the first stage.
        parallel = name == "review"
        ids.append(add(suffix, [path] if parallel else list(files), [] if parallel else [path],
                       [] if parallel else list(ids), skill, role, output, check))
    add("review", files, [], ids, "verification-before-completion",
        ("复核", "Review", "レビュー", "Проверка"), ("评审结论", "Findings", "確認結果", "Заключение"), final, True)
    return {"schema_version": 1, "task": parent, "goal": goal[index], "tasks": tasks, "stages": stages}


def read(path):
    """Read one explicit JSON input, using the same limits as board."""
    path = Path(path)
    board.require(path.is_file() and not path.is_symlink(), "Expected a regular input file")
    with path.open("rb") as stream:
        raw = stream.read(board.MAX_PLAN_BYTES + 1)
    board.require(len(raw) <= board.MAX_PLAN_BYTES, "Input exceeds 256 KiB")
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)


def stage_fields(item):
    required = {"role", "skills", "mcp", "deliverable"}
    optional = {"paused", "review_required", "reviewed"}
    board.require(isinstance(item, dict) and set(item) - optional == required, "Invalid stage fields")
    stage = {"paused": False, "review_required": False, "reviewed": None, **item}
    for key in ("role", "deliverable"):
        safe_text(stage[key])
    for key in ("skills", "mcp"):
        names = stage[key]
        board.require(isinstance(names, list) and len(names) <= 32 and
                      all(isinstance(name, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,99}", name)
                          for name in names) and len(set(names)) == len(names), "Invalid capability IDs")
        for name in names:
            safe_text(name)
    board.require(all(type(stage[k]) is bool for k in ("paused", "review_required")), "Expected stage booleans")
    reviewed = stage["reviewed"]
    if reviewed is not None:
        board.require(stage["review_required"] and isinstance(reviewed, dict) and set(reviewed) == {"by", "key"}
                      and isinstance(reviewed["key"], str) and re.fullmatch("[a-f0-9]{64}", reviewed["key"]),
                      "A review requires the reviewer and an exact review key")
        safe_text(reviewed["by"])
    return stage


def parse(data):
    board.require(isinstance(data, dict), "Expected a board or flow plan")
    base = dict(data)
    extra = base.pop("stages", None)
    tasks, order = board.parse_plan(base)
    if "stages" not in data:
        extra = {key: {"role": task["owner"], "deliverable": task["check"], "skills": [], "mcp": []}
                 for key, task in tasks.items()}
    board.require(isinstance(extra, dict) and extra.keys() == tasks.keys(), "Declare exactly one stage per task")
    return base, tasks, order, {key: stage_fields(item) for key, item in extra.items()}


def board_plan(data):
    """Export only the dependency and write plan. Stage holds and reviews are flow-specific."""
    return parse(data)[0]


def build(root, data, *, require_verified=False):
    """Narrow board's ready set. Never turn a blocked report into a pass."""
    base, tasks, order, stages = parse(data)
    report = board.build(root, base, require_verified=require_verified)
    rows = {row["id"]: row for row in report["tasks"]}
    # Bind a human's note to this stage and its ancestors, including the actual
    # reports and measured checks. A parallel sibling must not reset a review.
    evidence = {}
    for key in order:
        row = rows[key]
        stage = stages[key]
        reviewed = stage.pop("reviewed")
        deps = row["depends_on"]
        row["blocked_by"] = [dep for dep in deps if not rows[dep]["current"]]
        paused = stage["paused"] or row["event"] in coordination.WAITING
        review_key = None
        if row["conflict"]:
            state = "conflict"
        elif paused:
            state = "paused"
        elif row["blocked_by"]:
            state = "waiting"
        elif row["rework_from"]:
            state = "rework"
        elif not row["current"]:
            state = "pending"
        else:
            fingerprint = plan.digest(["ai-project-os/flow/v1", base["task"], base["goal"], tasks[key], stage,
                                       row["source"], row["report_sha256"], row["feedback"],
                                       {dep: evidence[dep] for dep in deps}])
            if stage["review_required"]:
                review_key = fingerprint
            state = "current"
            if review_key and (not reviewed or reviewed["key"] != review_key):
                state = "needs_review"
            evidence[key] = plan.digest([fingerprint, reviewed])
        row.update(stage, state=state, current=state == "current", paused=paused, review_key=review_key,
                   reviewed_by=reviewed["by"] if reviewed and state == "current" else None,
                   review_stale=bool(reviewed and review_key != reviewed["key"]))
    report.update(authorized=False, status="ready_for_review" if all(r["current"] for r in rows.values()) else "blocked",
                  paused=[key for key in rows if rows[key]["paused"]],
                  awaiting_review=[key for key in rows if rows[key]["state"] == "needs_review"],
                  actionable=[key for key in report["actionable"] if rows[key]["state"] in {"pending", "rework"}])
    return report


LABELS = {
    "zh": ("阶段", "交付物", "进度", "暂停", "待人工复核", "原复核记录已失效",
           "Skill 和 MCP 仅标明可选范围。复核记录不能授予操作权限。"),
    "en": ("Stage", "Deliverable", "Progress", "Paused", "Human review needed", "Previous review is stale",
           "Skills and MCP tools are optional. A recorded review grants no permission to act."),
    "ja": ("工程", "成果物", "進捗", "一時停止", "人による確認待ち", "以前の確認は無効です",
           "Skill と MCP の利用は任意です。確認記録に操作を許可する効力はありません。"),
    "ru": ("Этап", "Результат", "Статус", "Приостановлено", "Нужна проверка человеком", "Проверка устарела",
           "Skill и MCP необязательны. Запись о проверке не даёт разрешения на действия."),
}


def markdown(report, lang):
    literal = board_report.literal
    index = board_report.LANGUAGES.index(lang)
    stage, output, progress, paused, review, stale, note = LABELS[lang]
    ready, blocked, task, owner, check, _, follow, waiting, conflict, first = board_report.LABELS[lang][:10]
    title = ready if report["status"] == "ready_for_review" else blocked
    lines = [f"## {literal(report['task'])} · {title}", "", literal(report["goal"]), ""]
    for label, ids in ((first, report["actionable"]), (review, report["awaiting_review"]), (paused, report["paused"])):
        if ids:
            lines.append(f"- **{label}** · {', '.join(map(literal, ids))}")
    for item in report["conflicts"]:
        lines.append(f"- **{conflict}** · {literal(item['file'])} · {', '.join(map(literal, item['tasks']))}")
    local = board_report.CHECKS["header"][index]
    lines += ["", f"| {task} · {stage} | {owner} | {output} · {check} | {progress} | {local} | {follow} |",
              "|---|---|---|---|---|---|"]
    states = {"conflict": conflict, "paused": paused, "needs_review": review, "waiting": waiting,
              "rework": board_report.STATES["rework"][index]}
    notes = []
    for row in report["tasks"]:
        key = literal(row["id"])
        state = states.get(row["state"], board_report.STATES[row["status"]][index])
        if row["blocked_by"]:
            state += " · " + ", ".join(map(literal, row["blocked_by"]))
        if row["event"] in coordination.WAITING:
            state += " · " + row["event"]
        if row["reviewed_by"]:
            state += " · " + literal(row["reviewed_by"])
        if row["review_stale"]:
            state += " · " + stale
        if row["state"] == "needs_review":
            notes.append(f"- {key} · review_key = {row['review_key']}")
        for label, names in (("Skill", row["skills"]), ("MCP", row["mcp"])):
            if names:
                notes.append(f"- {key} · {label} · {', '.join(map(literal, names))}")
        result = row["feedback"]
        measured = board_report.CHECKS[result["status"]][index]
        next_step = row["next"] or "—"
        if row["status"] == "current" and row["state"] == "pending":
            next_step = board_report.ACTIONS[result["next_step"]][index]
        if row["role"] != row["owner"]:
            key += " · " + literal(row["role"])
        criterion = literal(row["check"])
        if row["deliverable"] != row["check"]:
            criterion = literal(row["deliverable"]) + " · " + criterion
        lines.append(f"| {key} | {literal(row['owner'])} | {criterion} | {state} | {measured} | {literal(next_step)} |")
    return "\n".join([*lines, "", *notes, "", note])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--template", choices=tuple(TEMPLATES), help="Print an editable example as JSON")
    source.add_argument("--input", type=Path, help="Flow or board plan, relative to the caller")
    parser.add_argument("--target", type=Path, help="Collaboration root, default current directory")
    parser.add_argument("--format", choices=("json", "markdown", "board"), default="json",
                        help="board exports only task definitions, without pauses or reviews")
    parser.add_argument("--lang", choices=RECORD_LANGUAGES)
    parser.add_argument("--require-current", action="store_true", help="Exit 1 on open stages")
    parser.add_argument("--require-verified", action="store_true", help="Also require measured checks")
    args = parser.parse_args(argv)
    strict = args.require_current or args.require_verified
    if args.template and args.format == "markdown":
        parser.error("Templates use JSON. Use --input to inspect a workflow.")
    if (args.template or args.format == "board") and (args.target or strict):
        parser.error("Templates and board exports do not inspect a project")
    try:
        data = template(args.template, args.lang or "zh") if args.template else read(args.input)
        if args.format == "board":
            result = board_plan(data)
        elif args.template:
            result = data
        else:
            root = (args.target or Path(".")).resolve(strict=True)
            result = build(root, data, require_verified=args.require_verified)
    except board.PlanError as exc:
        parser.error(str(exc))
    except (ValueError, TypeError, OSError, RuntimeError, KeyError):
        parser.error("Check input, stage fields, dependencies and local evidence")
    print(markdown(result, report_language(root, args.lang)) if args.format == "markdown"
          else json.dumps(result, ensure_ascii=False, indent=2))
    return int(strict and result["status"] != "ready_for_review")


if __name__ == "__main__":
    sys.exit(main())
