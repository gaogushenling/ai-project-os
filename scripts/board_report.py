"""Short human-readable companion to the machine-readable board."""
import re

if __package__:
    from .feedback_report import ACTIONS, LANGUAGES
else:
    from feedback_report import ACTIONS, LANGUAGES


LABELS = {
    "zh": ("可提交复核", "还有待办", "子任务", "负责人", "验收要求", "交接记录", "下一步",
           "等待", "写入冲突", "可先处理", "已记录用量", "无计量记录", "已达到预算",
           "实测列来自本机检查记录。请另行确认实际效果和操作授权。",
           "用真实页面检查窄屏和宽屏、键盘焦点、空列表与长列表，保留截图和问题。"),
    "en": ("Ready for review", "Open items", "Task", "Owner", "Acceptance check", "Handoff", "Next",
           "Waiting for", "Conflicting writes", "Start with", "Recorded usage", "No meter", "Budget reached",
           "Checks come from local records. Verify the outcome and permissions separately.",
           "Open the page at narrow and wide widths. Check focus, empty and long lists. Keep screenshots and findings."),
    "ja": ("レビュー可能", "未解決の項目あり", "作業", "担当", "確認条件", "引き継ぎ", "次の作業",
           "先行作業", "書き込み競合", "着手可能", "記録済み使用量", "計測なし", "予算に到達",
           "実測欄はローカルの検証記録に基づきます。実際の動作と権限は別途確認してください。",
           "実画面で狭い幅と広い幅、フォーカス、空の一覧と長い一覧を確認し、画像と指摘事項を残します。"),
    "ru": ("Можно проверять", "Остались задачи", "Задача", "Ответственный", "Критерий", "Передача", "Далее",
           "Ожидает", "Конфликт записи", "С чего начать", "Расход по записям", "Нет замеров", "Бюджет исчерпан",
           "Проверки взяты из локальных записей. Отдельно проверьте результат и права доступа.",
           "Проверьте страницу на узком и широком экранах, фокус, пустые и длинные списки. Сохраните снимки и замечания."),
}

CHECKS = {
    "header": ("本机实测", "Local checks", "ローカル実測", "Локальные проверки"),
    "unknown": ("无记录", "No local record", "記録なし", "Нет записи"),
    "verified": ("通过", "Passed", "合格", "Пройдены"),
    "stop": ("失败", "Failed", "失敗", "Ошибка"),
    "review": ("需复核", "Review needed", "要確認", "Нужна сверка"),
    "incomplete": ("未完成", "Incomplete", "未完了", "Не завершены"),
    "stale": ("实测已过期", "Stale checks", "古い記録", "Проверки устарели"),
}

STATES = {
    "rework": ("退回修改", "Changes requested", "修正依頼", "На доработку"),
    "current": ("记录有效", "Current", "有効", "Актуально"),
    "changed": ("输入已变", "Inputs changed", "入力変更", "Входные данные изменены"),
    "missing": ("尚未记录", "No report", "記録なし", "Нет записи"),
    "failed": ("未通过", "Failed", "失敗", "Ошибка"),
    "pending": ("待完成", "Pending", "保留", "В работе"),
    "mismatch": ("验收要求不符", "Check or files differ", "確認条件が不一致", "Критерии не совпадают"),
    "outdated": ("前置任务有更新", "Dependency updated", "先行作業が更新済み", "Зависимость обновлена"),
    "legacy": ("仅文字记录", "Text only", "テキストのみ", "Только текст"),
    "unavailable": ("无法核对", "Unavailable", "照合不可", "Сверка недоступна"),
}


# Only the built-in example is translated. Never rewrite the user's own check strings.
DEMO = {
    "zh": ("下载的 CSV 应当只包含筛选后显示的行", "接口", "导出内容符合筛选条件", "页面",
           "宽度 390 px 时可以导出", "复核", "逐行比对文件和页面", "用窄屏浏览器试一次下载"),
    "en": ("Download a CSV containing only the filtered rows", "Backend", "Exclude filtered-out rows",
           "Frontend", "Export works at 390px", "Reviewer", "Compare CSV with visible rows",
           "Try downloading in a narrow browser"),
    "ja": ("絞り込み後に表示された行だけを CSV でダウンロードする", "API", "対象外の行を除く",
           "画面", "幅 390 px で出力できる", "確認担当", "CSV と一覧を行ごとに照合", "狭い画面でダウンロードを試す"),
    "ru": ("Скачать CSV только с отфильтрованными строками", "Сервер", "Исключить скрытые строки",
           "Интерфейс", "Экспорт при ширине 390 px", "Проверка", "Сверить CSV со списком",
           "Скачать файл в узком окне"),
}


def localize_example(data, lang):
    goal, api, api_check, ui, ui_check, review, review_check, next_step = DEMO[lang]
    data["goal"] = goal
    by_id = {row["id"]: row for row in data["tasks"]}
    by_id["EXPORT-1-api"].update(owner=api, check=api_check)
    by_id["EXPORT-1-ui"].update(owner=ui, check=ui_check)
    by_id["EXPORT-1-review"].update(owner=review, check=review_check)
    return next_step


def literal(value):
    """Escape markup in untrusted log text, including table delimiters and link syntax."""
    return re.sub(r"[&<>|\\\x60*\[\]~]", lambda m: f"&#{ord(m[0])};", value)


def markdown(result, lang):
    (ready, blocked, task, owner, check, status, follow, waiting, conflict,
     first, usage, unknown, limit, note, visual) = LABELS[lang]
    index = LANGUAGES.index(lang)
    title = ready if result["status"] == "ready_for_review" else blocked
    prefix = ("模拟演示 · ", "Demo · ", "デモ · ", "Демо · ")[index] if result.get("source") == "demo" else ""
    lines = [f"## {prefix}{literal(result['task'])} · {title}", "", literal(result["goal"]), ""]
    for item in result["conflicts"]:
        lines.append(f"- **{conflict}** · {literal(item['file'])} · {', '.join(map(literal, item['tasks']))}")
    if result["actionable"]:
        lines.append(f"- **{first}** · {', '.join(map(literal, result['actionable']))}")
    measured = CHECKS["header"][index]
    lines += ["", f"| {task} · {owner} | {check} | {status} | {measured} | {follow} |", "|---|---|---|---|---|"]
    for row in result["tasks"]:
        state = STATES[row["status"]][index]
        if row.get("attempt"):
            state += f" · #{row['attempt']}"
        if row.get("event"):
            state += " · " + row["event"]
        if row.get("rework_from"):
            state += " ← " + ", ".join(map(literal, row["rework_from"]))
        if row.get("review"):
            anchor = row["review"]
            state += f" · {literal(anchor['file'])} L{anchor['line']}–{anchor['end_line']}"
        if row["conflict"]:
            state += " · " + conflict
        if row["blocked_by"]:
            state += f" · {waiting} " + ", ".join(map(literal, row["blocked_by"]))
        local = row["feedback"]
        outcome = local["status"]
        if outcome == "incomplete" and ("stale" in local["checks"].values() or local["formal"] == "stale"):
            outcome = "stale"
        follow_up = row["next"] or "—"
        if row["status"] == "current" and row["id"] in result["actionable"]:
            follow_up = ACTIONS[local["next_step"]][index]
        lines.append(f"| {literal(row['id'])} · {literal(row['owner'])} | {literal(row['check'])} "
                     f"| {state} | {CHECKS[outcome][index]} | {literal(follow_up)} |")
    ui = [literal(row["id"]) for row in result["tasks"] if "ui" in row["suggested_checks"]]
    if ui:
        lines += ["", f"**{', '.join(ui)}** · {visual}"]
    if "usage" in result:
        data = result["usage"]
        for source, total in data["by_source"].items():
            count = str(total["tokens"])
            if data["token_budget"]:
                count += f" / {data['token_budget']}"
            lines += ["", f"**{usage}** · {source} · {count} tokens" +
                      (f" · {limit}" if source in data["budget_reached"] else "")]
        if data["unmetered"]:
            lines += ["", f"{unknown} · {', '.join(map(literal, data['unmetered']))}"]
    return "\n".join([*lines, "", note])
