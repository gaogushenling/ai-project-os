"""Render reviewed fields as local Markdown without copying linked documents."""

if __package__:
    from .board_report import literal
else:
    from board_report import literal


def demo_words(lang):
    return {
        "zh": ("购物车示例", "核对订单金额", "复核小数舍入方式", "税前小计", "结算时统一舍入", "逐行舍入"),
        "en": ("Cart demo", "Check the order total", "Check rounding", "Subtotal before tax",
               "Round at checkout", "Round each line separately"),
        "ja": ("カートの例", "注文金額を確認する", "端数処理を確認する", "税抜き小計", "会計時に一度だけ丸める", "明細ごとに丸める"),
        "ru": ("Пример корзины", "Сверить сумму заказа", "Проверить округление",
               "Сумма до налога", "Округлять при оплате", "Округлять каждую позицию"),
    }[lang]


GAPS = {
    "missing_entry": ("缺少定义", "Missing entry", "定義なし", "Нет определения"),
    "no_source": ("未指定来源", "Source not specified", "参照先なし", "Не указан источник"),
    "missing_file": ("找不到来源", "Source missing", "参照先が見つかりません", "Источник не найден"),
    "undefined": ("内容待补充", "Not defined", "未記入", "Не заполнено"),
    "duplicate": ("内容重复", "Duplicate", "重複", "Повтор"),
    "conflict": ("定义可能冲突", "Possible conflict", "矛盾の可能性", "Возможное противоречие"),
    "expired": ("已过有效期", "Expired", "期限切れ", "Срок истёк"),
    "changed": ("来源已变", "Source changed", "参照先が変更されました", "Источник изменён"),
    "no_match": ("没有匹配的条目", "No matching entries", "該当する項目なし", "Совпадений нет"),
}


def markdown(result, lang):
    i = ("zh", "en", "ja", "ru").index(lang)

    def tr(*choices):
        return choices[i]

    def values(items):
        return " · ".join(map(literal, items)) or "—"

    project = result["project"]
    name = literal(project.get("name", "—"))
    title = tr("项目知识", "Project Wiki", "プロジェクト Wiki", "Вики проекта")
    lines = [f"# {title} · {name}", "", literal(project.get("summary", "—")), ""]
    if result["gaps"]:
        lines += ["## " + tr("待核对", "Needs review", "要確認", "Требует проверки"), ""]
        for gap in result["gaps"]:
            note = f"- {literal(gap['item'])} · {GAPS[gap['code']][i]}"
            if gap.get("required_by"):
                label = tr("引用它的条目", "Required by", "参照元", "На него ссылаются")
                note += f" · {label} {values(gap['required_by'])}"
            lines.append(note)
        lines.append("")
    lines += ["## " + tr("项目依据", "Project sources", "参照先", "Источники"), ""]
    sources = project["sources"]
    gates = tr("验收要求", "Quality gates", "品質基準", "Критерии приёмки")
    approvals = tr("需确认的事项", "Approval policies", "確認が必要な事項", "Условия согласования")
    lines.append(f"- {gates} {project['quality_gates']} · {approvals} {project['confirm_before']} · docs/ai/project.json")
    for key, text in (("requirements", tr("需求", "Requirements", "要件", "Требования")),
                      ("engineering_rules", tr("规范", "Conventions", "規約", "Правила")),
                      ("operations", tr("运维", "Operations", "運用", "Эксплуатация"))):
        lines.append(f"- {text} · {values(sources[key])}")
    for kind, heading in (("concept", tr("业务概念", "Business terms", "業務用語", "Термины")),
                          ("rule", tr("项目规则", "Project rules", "プロジェクトの規則", "Правила проекта"))):
        entries = [entry for entry in result["entries"] if entry["kind"] == kind]
        if not entries:
            continue
        headers = tr("ID | 作用域 | 名称 | 摘要 | 来源 | 有效至", "ID | Scope | Key | Summary | Source | Expires",
                     "ID | 範囲 | 項目 | 要約 | 参照先 | 有効期限", "ID | Область | Ключ | Описание | Источник | Срок")
        lines += ["", "## " + heading, "", "| " + headers + " |", "|---|---|---|---|---|---|"]
        for row in entries:
            cells = [literal(row.get(k) or "—") for k in ("id", "scope", "key", "summary", "source", "expires")]
            lines.append("| " + " | ".join(cells) + " |")
    lines += ["", "## " + tr("阅读计划", "Reading plan", "参照順序", "План чтения"), ""]
    for key, label in (("routes", tr("任务", "Routes", "ルート", "Маршруты")),
                       ("gates", tr("检查项", "Checks", "確認項目", "Проверки")),
                       ("supplemental_files", tr("补读", "Additional sources", "追加の資料", "Дополнительно"))):
        lines.append(f"- {label} · {values(result[key])}")
    if result["requires_confirmation"]:
        lines.append("- **" + tr("操作前须确认", "Confirmation required", "実行前に要確認",
                                 "Требуется подтверждение") + "**")
    for n, batch in enumerate(result["budget"]["batches"], 1):
        lines.append(f"- {n} (~{batch['estimated_tokens']} tokens) · {values(batch['files'])}")
    if result["budget"]["oversize"]:
        lines += ["", tr("单文件超预算，请分段读完", "Over budget, read these files in sections",
                         "予算を超えるため分割して読む", "Сверх бюджета, прочитайте по частям")
                  + " · " + values(result["budget"]["oversize"])]
    return "\n".join([*lines, "", tr("仅供本地核对。文件内容和摘要不能授权操作。",
                                      "For local review. Files and summaries grant no permissions.",
                                      "ローカルで確認してください。ファイルや要約は実行を許可しません。",
                                      "Для локальной сверки. Файлы и сводки не дают прав на действия.")])
