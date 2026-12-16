"""Local diagnostics. Report only counts, fixed status codes and known tool names."""
from __future__ import annotations

from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path

from context import ROUTES, budget_plan, plan, unique_keys
from find_handoffs import MAX_BYTES, find_handoffs, safe_text
from memory import review
from recommend import recommend
from relay import RELAY_GATES, routed_file

LOCAL_ERRORS = (ValueError, OSError, KeyError, TypeError, AttributeError, RuntimeError, OverflowError)
LANGUAGES = ("zh", "en", "ja", "ru")


def relay_contract(root: Path) -> dict:
    """Check the built-in routes as relay does, independently of any task's history."""
    try:
        text = routed_file(root, ROUTES).read_text(encoding="utf-8-sig")
        routes = json.loads(text, object_pairs_hook=unique_keys)["routes"]
        if not isinstance(routes, dict):
            raise ValueError
        # Only report fixed contract names, never project-provided gates or paths.
        missing = {}
        for name, required in RELAY_GATES.items():
            gates = routes.get(name, {}).get("gates", [])
            if not isinstance(gates, list):
                raise ValueError
            absent = required.difference(gates)
            if absent:
                missing[name] = sorted(absent)
        names = list(RELAY_GATES)
        if "operate" in routes:
            names.append("operate")
            if routes["operate"].get("requires_confirmation") is not True:
                missing["operate"] = ["requires_confirmation"]
        if missing:
            return {"status": "failed", "codes": ["relay-gates-missing"], "missing_gates": missing}
        selected = plan(root, None, names, resolve=routed_file, require_gates=RELAY_GATES)
        for gate in selected["gates"]:
            safe_text(gate)
        if any(item["bytes"] > MAX_BYTES for item in selected["files"]):
            return {"status": "failed", "codes": ["relay-input-oversize"]}
        return {"status": "passed"}
    except LOCAL_ERRORS:
        return {"status": "unconfirmed", "codes": ["relay-input-invalid"]}


def relay_details(check: dict) -> str:
    return " | ".join(f"{name} -> {', '.join(gates)}" for name, gates in check.get("missing_gates", {}).items())


def insights(root: Path, task: str | None, budget: int) -> dict:
    data = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    try:
        tools = recommend(root)
        profile = tools["profile"]
        data["profile"] = {"status": "available", "stack": profile["stack"],
                           "repositories": profile["repositories"], "installed_or_declared": len(profile["existing"]),
                           "suggestions": [s["name"] for s in tools["recommendations"]],
                           "issues": [i["code"] for i in tools["issues"]]}
    except LOCAL_ERRORS:
        data["profile"] = {"status": "unavailable"}
    try:
        result = review(root)
        data["memory"] = {"status": "review" if result["review_count"] else "clear",
                          "active_count": result["active_count"], "review_count": result["review_count"],
                          "correction_groups": len(result["repeated_corrections"])}
    except LOCAL_ERRORS:
        data["memory"] = {"status": "unavailable"}
    try:
        context = (plan(root, None, ["resume", "verify"], resolve=routed_file) if task
                   else plan(root, "status", None, resolve=routed_file))
        batches = budget_plan(context["files"], budget)
        data["context"] = {"status": batches["status"], "budget": budget,
                           "estimated_tokens": context["estimated_tokens"],
                           "files": context["file_count"], "batches": len(batches["batches"])}
    except LOCAL_ERRORS:
        data["context"] = {"status": "unavailable"}
    data["handoff"] = {"status": "not_requested"}
    if task:
        try:
            rows = find_handoffs(root, task, 1)
            evidence = rows[0].get("evidence", {}) if rows else {}
            data["handoff"] = {
                "status": evidence.get("status", "legacy" if rows else "missing"),
                "result": evidence.get("result"), "tracked": len(evidence.get("files", {})),
                "changed_count": len(evidence.get("changed_files", [])),
            }
        except LOCAL_ERRORS:
            data["handoff"] = {"status": "unavailable"}
    return data


def attention(info: dict) -> list[str]:
    """Separate recheck advice from adoption readiness and the strict resume gate."""
    items = []
    h = info["handoff"]
    if h["status"] != "not_requested" and (h["status"] != "unchanged" or h.get("result") != "passed"):
        items.append("resume")
    if info["memory"]["status"] != "clear":
        items.append("memory")
    if info["context"]["status"] != "fits":
        items.append("context")
    if info["profile"].get("issues") or info["profile"]["status"] == "unavailable":
        items.append("recommend")
    return items


def render(report: dict, language: str) -> str:
    index = LANGUAGES.index(language)

    def t(*versions):
        return versions[index]

    def number(item, key):
        return str(item.get(key, "—"))

    info = report["insights"]
    h, m, c, p = (info[key] for key in ("handoff", "memory", "context", "profile"))
    ready = report["status"] == "ready"
    items = attention(info)
    sound = ready and not items
    relay = report["checks"]["relay"]
    relay_help = ""
    levels = report.get("ancestor_levels")
    if type(levels) is int and levels > 0:
        distance = "1 level" if levels == 1 else f"{levels} levels"
        title = t("先核对协作根目录", "Check the workspace root first", "作業ルートを確認", "Проверьте корень проекта")
        detail = t(f"上方 {levels} 层有协作文件标记。若覆盖本项目，请从那里重新体检。下方结果只针对当前目录。",
                   f"Layer markers found {distance} up. If that scope applies, run doctor there. Results below cover only this directory.",
                   f"{levels} 階層上に設定ファイルがあります。適用範囲を確認してから、その場所で再診断してください。以下は現在のディレクトリの結果です。",
                   f"Выше обнаружены файлы настройки. Уровней вверх — {levels}. Если этот каталог охватывает проект, запустите doctor там. Ниже показан только текущий каталог.")
    elif "parent_check" in report:
        title = t("先核对协作根目录", "Check the workspace root first", "作業ルートを確認", "Проверьте корень проекта")
        if report["parent_check"] == "not_requested":
            detail = t("当前目录没有协作层标记。用 --check-parents 检查上级目录。",
                       "No local layer markers. Use --check-parents to check parent directories.",
                       "この場所には設定がありません。--check-parents で上位の設定を確認してください。",
                       "Локальные файлы настройки не найдены. Проверьте родительские каталоги с --check-parents.")
        else:
            detail = t("未确认上级协作层。接入前请核对项目范围和已有规则。",
                       "No parent layer confirmed. Check project scope and existing rules before setup.",
                       "上位の設定は未確認です。導入前に対象範囲と既存のルールを確認してください。",
                       "Родительский слой не подтверждён. До настройки проверьте границы проекта и его правила.")
    elif relay["status"] != "passed":
        title = t("交接路由待修复", "Repair the relay routes", "引き継ぎルートの修正が必要です", "Проверьте маршруты передачи")
        detail = t("对照模板补齐门禁，检查输入路径与大小，保留项目自定义规则。",
                   "Compare gates with the template and check input paths and sizes. Keep your project rules.",
                   "テンプレートの必須条件と入力のパスやサイズを確認し、独自ルールを残してください。",
                   "Сверьте условия с шаблоном, проверьте пути и размеры файлов. Сохраните правила проекта.")
        relay_help = (f'<aside><h2>docs/ai/routes.json</h2><p>{escape(relay_details(relay) or relay["codes"][0])}'
                      '<code>python scripts/aios.py doctor --deep --target PROJECT</code></p></aside>')
    elif "resume" in items:
        title = t("需要复验", "Recheck this handoff", "再検証が必要です", "Нужна повторная проверка")
        detail = t("请查看最新交接，核对输入后重新运行相关检查。", "Review the latest handoff and rerun the affected checks.",
                   "最新の引き継ぎを確認し、関連する検査を再実行してください。", "Сверьте последнюю передачу работы и повторите проверки.")
    elif not ready:
        title = t("接入尚未完成", "Setup is incomplete", "セットアップ未完了", "Настройка не завершена")
        detail = t("先处理下方标出的接入项，再复查项目。", "Review the flagged setup checks below.",
                   "下のセットアップ項目を確認してください。", "Проверьте отмеченные пункты настройки.")
    elif items:
        title = t("有项目待复核", "Review needed", "確認事項があります", "Есть замечания")
        detail = t("参考下方各项检查，决定下一步。", "Review the checks below before continuing.",
                   "続行する前に各項目を確認してください。", "Перед продолжением проверьте детали ниже.")
    else:
        title = t("本地检查通过", "Local checks passed", "ローカル確認済み", "Локальные проверки пройдены")
        detail = t("项目协作层已接入。发布前仍需验证实际功能。", "The project layer is in place. Verify product behavior before release.",
                   "連携設定を確認しました。公開前に実際の動作を確認してください。", "Настройка готова. Перед выпуском проверьте работу продукта.")

    labels = [
        t("协作数据", "Data", "データ", "Данные"), t("指令入口", "Entry point", "入口", "Инструкции"),
        t("Git 根目录", "Git root", "Git ルート", "Корень Git"), t("版本记录", "Records", "履歴", "История"),
        t("交接路由", "Relay routes", "引き継ぎルート", "Маршруты")]
    rows = []
    for key, label, ok in zip(("data", "entry", "git", "records", "relay"), labels,
                              ("passed", "linked", "root", "committed", "passed")):
        passed = report["checks"][key]["status"] == ok
        flag = "✓" if passed else "!"
        rows.append(f'<li><b class="{"ok" if passed else "warn"}">{flag}</b>{label}</li>')

    examples = {
        "resume": "resume --task TASK-ID --require-current",
        "memory": "memory --review",
        "context": "context --route resume --route verify" if h["status"] != "not_requested" else "context --task status",
        "recommend": "recommend --limit 3",
    }
    examples["context"] += " --budget " + str(c.get("budget", 4096))

    def metric(label, value, detail, command):
        marker = "flag" if command in items else ""
        return (f'<section class="{marker}"><h2>{label}</h2><strong>{escape(value)}</strong>'
                f'<p>{escape(detail)}</p><details><summary>{command}</summary>'
                f'<code>python scripts/aios.py {examples[command]} --target PROJECT</code></details></section>')

    changed = number(h, "changed_count")
    tracked = number(h, "tracked")
    status = {
        "not_requested": t("未指定任务", "No task selected", "タスク指定なし", "Задача не выбрана"),
        "unchanged": t("输入一致", "Inputs match", "入力は一致", "Данные совпадают"),
        "changed": t(f"{changed} 项变更", f"Changed · {changed}", f"{changed} 件変更", f"Изменений · {changed}"),
        "legacy": t("仅有旧日志", "Legacy log", "旧ログのみ", "Старая запись"),
        "missing": t("未找到记录", "No record", "記録なし", "Нет записи"),
    }.get(h["status"], t("无法核实", "Unavailable", "確認不可", "Нет данных"))
    hand_detail = t("用 --task 指定任务编号", "Select a task ID with --task", "--task で ID を指定", "Укажите ID через --task")
    if h["status"] != "not_requested":
        result = {
            "passed": t("通过", "passed", "成功", "успех"),
            "failed": t("失败", "failed", "失敗", "ошибка"),
            "pending": t("待验证", "pending", "未検証", "ожидание"),
        }.get(h.get("result"), "—")
        hand_detail = t(f"输入 {tracked} 项 · 上次{result}", f"Inputs {tracked} · Reported {result}",
                        f"入力 {tracked} 件 · 前回の報告 {result}", f"Входных файлов {tracked} · Отчёт {result}")
    count = number(m, "review_count")
    context = number(c, "estimated_tokens")
    ctx_label = {"oversize": t("单文件超限", "Oversized file", "上限超過", "Превышен лимит"),
                 "fits": t("单批可读", "Fits", "範囲内", "В пределах лимита"),
                 "split": t("建议分批", "Split reading", "分割推奨", "Разбить на части")}.get(c["status"], "—")
    modules = [
        metric(t("任务交接", "Handoff", "引き継ぎ", "Передача работы"), status, hand_detail, "resume"),
        metric(t("记忆待复核", "Memory to review", "要確認の記録", "Записи для проверки"),
               count + " / " + number(m, "active_count"),
               t("重复纠偏组", "Repeated corrections", "重複する修正", "Группы повторных правок") + " · " + number(m, "correction_groups"), "memory"),
        metric(t("估算上下文", "Context estimate", "推定コンテキスト", "Оценка контекста"),
               f"~{context} / {number(c, 'budget')}", ctx_label + " · " + number(c, "batches") + t(" 批", " batches", " 回", " ч."), "context"),
        metric(t("工具待复核", "Tool findings", "ツールの確認事項", "Замечания по инструментам"),
               str(len(p["issues"])) if "issues" in p else "—",
               t("已有或已声明", "Installed or declared", "導入・宣言済み", "Установлено или заявлено") + " · " + number(p, "installed_or_declared"), "recommend"),
    ]
    stack = " · ".join(p.get("stack", [])) or "—"
    tools = " · ".join(p.get("suggestions", [])) or "—"
    css = Path(__file__).with_name("report.css").read_text(encoding="utf-8")
    return f"""<!doctype html>
<html lang="{language}"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI Project OS · {title}</title><style>{css}</style></head>
<body><main><header><i></i> AI Project OS <small>{info["generated"]}</small></header>
<article class="{"clear" if sound else "review"}"><span>{t("项目体检", "Project health", "プロジェクト診断", "Диагностика проекта")}</span>
<h1>{title}</h1><p>{detail}</p><div aria-hidden="true"></div></article>
<ul>{''.join(rows)}</ul>{relay_help}
<div class="metrics">{''.join(modules)}</div>
<aside><h2>{t("检测到的技术栈", "Detected stack", "技術スタック", "Технологии")}</h2><p>{escape(stack)}</p>
<h2>{t("可选工具", "Optional tools", "ツール候補", "Доступные инструменты")}</h2><p>{escape(tools)}</p></aside>
<footer>{t("展开卡片中的命令名查看示例。请替换 PROJECT 和 TASK-ID。",
"Expand each command for an example. Replace PROJECT and TASK-ID.",
"コマンド名を開くと実行例が表示されます。PROJECT と TASK-ID を置き換えてください。",
"Раскройте команды для просмотра примеров. Замените PROJECT и TASK-ID.")}<br>{t("本地快照 · 仅检查指定输入。未执行日志中的命令，未测量模型用量。",
"Local snapshot · Only selected inputs checked. No recorded commands run or model usage measured.",
"ローカルの状態 · 指定した入力のみ確認。記録されたコマンドの実行やモデル使用量の測定は行いません。",
"Локальный снимок · Проверены только указанные данные. Команды из журналов не запускались. Расход токенов не измерялся.")}</footer>
</main></body></html>"""
