"""A self-contained recheck report built from known labels, counts and one plan digest."""
from __future__ import annotations

import re


LANGUAGES = ("zh", "en", "ja", "ru")
LABELS = {
    "title": ("任务复验", "Task recheck", "タスクの再検証", "Повторная проверка"),
    "demo": ("模拟演示", "Simulated demo", "デモデータ", "Демонстрация"),
    "actual": ("本机记录", "Local records", "ローカル記録", "Локальные записи"),
    "sample": ("本页使用模拟数据，不能用于项目验收。", "Example data only. Do not use for acceptance.",
               "架空の記録です。実際の検収には使えません。", "Учебные данные. Не используйте их для приёмки."),
    "stop": ("需要先解除阻碍", "Resolve blockers", "先に問題を解消", "Есть препятствия"),
    "review": ("需要复核", "Review needed", "要確認", "Нужен анализ"),
    "incomplete": ("证据不完整", "Evidence incomplete", "証拠が不足", "Данных недостаточно"),
    "verified": ("复验通过", "Recheck passed", "再検証に合格", "Проверка пройдена"),
    "next": ("下一步", "Next step", "次の対応", "Следующий шаг"),
    "formal": ("正式裁决", "Formal verdict", "正式な判定", "Решение о приёмке"),
    "completed": ("可沿用的通过记录", "Reusable passes", "再利用可能な合格記録", "Зачтённые проверки"),
    "matched": ("交接输入相符", "Handoff inputs matched", "引き継ぎ入力の一致数", "Совпало входных данных"),
    "observed_pass": ("本次通过 · 待复核", "Passed · review needed", "今回合格 · 要確認", "Успех · нужна сверка"),
    "observed_fail": ("本次失败 · 待复核", "Failed · review needed", "今回失敗 · 要確認", "Сбой · нужна сверка"),
    "extra": ("计划外检查仍需处理", "Additional checks need attention", "計画外の確認事項が残っています", "Внеплановые проверки требуют внимания"),
    "scope": ("任务范围", "Scope", "タスク範囲", "Область проверки"),
    "simple": ("简单", "Simple", "簡易", "Простая"),
    "standard": ("常规", "Standard", "通常", "Стандартная"),
    "complex": ("复杂", "Complex", "複雑", "Сложная"),
    "sensitive": ("高风险", "Sensitive", "高リスク", "Высокий риск"),
    "approval": ("审批", "Approval", "承認", "Согласование"),
    "required": ("需要确认", "Confirmation required", "要承認", "Нужно подтверждение"),
    "policy": ("按项目规则", "Per project policy", "規約に従う", "По правилам проекта"),
    "preflight": ("执行前检查", "Preflight", "事前確認", "До запуска"),
    "ready": ("已就绪", "Ready", "準備完了", "Готово"),
    "not_provided": ("未提供", "Not supplied", "未提供", "Нет данных"),
    "relay": ("交接证据", "Handoff", "引き継ぎ", "Передача задачи"),
    "legacy": ("旧格式", "Legacy format", "旧形式", "Старый формат"),
    "current": ("输入一致", "Inputs match", "入力が一致", "Данные совпадают"),
    "changed": ("输入已变", "Inputs changed", "入力が変更済み", "Данные изменились"),
    "unavailable": ("无法核对", "Unavailable", "確認不可", "Недоступно"),
    "worktree": ("工作区", "Working tree", "作業ツリー", "Рабочее дерево"),
    "dirty": ("有未提交改动", "Uncommitted changes", "未コミットの変更あり", "Есть изменения"),
    "clean": ("无待提交改动", "Clean", "変更なし", "Без изменений"),
    "gates": ("项目门禁数", "Project gates", "必須ゲート数", "Обязательных условий"),
    "ledger": ("验收证据", "Check evidence", "検証記録", "Результаты проверок"),
    "recovered": ("失败后通过", "Recovered", "再試行で合格", "Исправлено"),
    "regressions": ("通过后失败", "Regressions", "再発", "Регрессии"),
    "passed": ("通过", "Passed", "合格", "Пройдено"),
    "failed": ("失败", "Failed", "不合格", "Ошибка"),
    "pending": ("待判定", "Pending", "保留", "Ожидает оценки"),
    "stale": ("需重新验证", "Out of date", "再確認が必要", "Устарело"),
    "missing": ("缺少记录", "Missing", "記録なし", "Нет записи"),
    "attempts": ("尝试次数", "Attempts", "試行回数", "Попыток"),
    "duration": ("最近耗时", "Latest run", "直近の所要時間", "Время запуска"),
    "unknown": ("未计时", "Not timed", "未計測", "Нет замера"),
    "ms": ("毫秒", "ms", "ミリ秒", "мс"),
    "empty": ("暂无检查项", "No checks", "検証項目なし", "Проверок нет"),
    "binding": ("计划指纹", "Plan fingerprint", "計画のハッシュ", "Хеш плана"),
    "note": ("仅用于核对当前计划的记录。发布或变更仍需满足项目门禁和审批。",
             "This report covers the current plan. Project gates and approvals still apply.",
             "この計画の検証記録です。リリースや変更にはプロジェクトの審査と承認が必要です。",
             "Отчёт относится к текущему плану. Все обязательные проверки и согласования остаются в силе."),
}
ACTIONS = {
    "resolve_preconditions": ("先修复未满足的前置条件，再重新检查。", "Fix unmet prerequisites and repeat preflight.",
                              "前提条件を満たしてから事前確認をやり直してください。", "Устраните причины блокировки и повторите предварительную проверку."),
    "review_preconditions": ("核对前置条件及其来源，补齐缺失证据。", "Review prerequisites and supply missing evidence.",
                             "前提条件と根拠を見直し、不足している記録を補ってください。", "Сверьте исходные условия и добавьте недостающие подтверждения."),
    "refresh_handoff": ("用当前输入复验，更新交接记录。", "Recheck current inputs and refresh the handoff.",
                        "現在の入力で再検証し、引き継ぎ記録を更新してください。", "Проверьте текущие данные и обновите запись о передаче задачи."),
    "repair_check": ("定位失败原因，修复后重跑受影响的检查。", "Diagnose the failure, fix it and rerun affected checks.",
                     "失敗の原因を特定し、修正後に関連項目を再検証してください。", "Устраните причину сбоя и повторите затронутые проверки."),
    "run_checks": ("按当前计划补跑缺少有效证据的检查。", "Run checks without current evidence against this plan.",
                   "有効な記録がない項目を現在の計画で検証してください。", "Выполните проверки, для которых нет актуальных результатов."),
    "confirm_scope": ("核对操作范围和审批，确认后再继续。", "Confirm scope and authorization before continuing.",
                      "作業範囲と承認を確認してから続けてください。", "Перед продолжением уточните объём работ и полномочия."),
    "inspect_result": ("对照验收条件核对最终结果。", "Inspect the result against acceptance criteria.",
                       "最終結果を受け入れ条件と照合してください。", "Сверьте результат с критериями приёмки."),
    "review_workspace": ("确认未提交改动的归属和影响范围。", "Review who owns uncommitted changes and what they affect.",
                         "未コミットの変更の担当者と影響範囲を確認してください。", "Уточните авторство и влияние незаписанных изменений."),
}
CHECKS = {
    "native": ("项目原生门禁", "Native project gates", "既存の必須チェック", "Проверки проекта"),
    "docs": ("文档与示例", "Documentation and examples", "文書と例", "Документация и примеры"),
    "focused": ("受影响功能", "Affected behavior", "影響範囲の動作", "Затронутые функции"),
    "regression": ("缺陷回归", "Defect regression test", "不具合の再発防止", "Проверка исправления"),
    "boundary": ("输入边界", "Input boundaries", "入力の境界値", "Границы ввода"),
    "contract": ("接口兼容性", "Contract compatibility", "契約の互換性", "Совместимость интерфейсов"),
    "ui": ("界面布局与交互", "Layout and interaction", "画面と操作", "Интерфейс и взаимодействие"),
    "data": ("数据一致性", "Data consistency", "データの整合性", "Согласованность данных"),
    "security": ("权限与安全", "Permissions and security", "権限と安全性", "Права и безопасность"),
    "dependencies": ("依赖与构建", "Dependencies and builds", "依存関係とビルド", "Зависимости и сборка"),
    "automation": ("自动化流程", "Automation", "自動化", "Автоматизация"),
    "recovery": ("跨会话恢复", "Session recovery", "セッションの再開", "Возобновление сеанса"),
    "integration": ("集成验收", "Integration", "結合テスト", "Интеграция"),
    "rollback": ("回退验证", "Rollback rehearsal", "ロールバックの検証", "Проверка отката"),
    "review": ("独立复核", "Independent review", "独立レビュー", "Независимая оценка"),
}

STYLE = """
*{box-sizing:border-box}
body{background:#f4f6f4;color:#172e30;font:16px/1.55 system-ui,"Segoe UI",sans-serif;margin:0;overflow-wrap:anywhere}
main{max-width:1040px;margin:auto;padding:26px clamp(14px,4vw,42px);font-variant-numeric:tabular-nums}
main>*{margin-bottom:18px}
.brand,.heading,.stats{display:flex;align-items:center;justify-content:space-between;gap:8px 14px;flex-wrap:wrap}
.brand strong{letter-spacing:.02em}
.mark{display:inline-block;width:15px;height:15px;border:4px solid #066655;transform:rotate(45deg);margin:0 12px 0 3px}
span,small,dt,p,footer{font-size:.9rem;color:#526564}
.tag{display:inline-block;border:1px solid currentColor;padding:3px 10px;border-radius:6px;font-weight:650}
.demo,.review,.incomplete,.pending,.stale{color:#884006;background:#fff4d9}
.failed,.stop,.warn{color:#982f27;background:#ffefeb}
.verified,.passed{color:#086151;background:#e0f4eb}
.missing,.actual{color:#465867;background:#eef2f5}
header,section,dl{border-radius:14px;border:1px solid #d5dfdb;background:white}
header{display:grid;grid-template-columns:1fr minmax(140px,26%);align-items:center;gap:20px;padding:22px}
header>div,.item>*{min-width:0}
h1,h2,p,ul,dd{margin:0}
h1{font-size:clamp(1.7rem,4vw,2.5rem);letter-spacing:-.025em;line-height:1.25;margin:6px 0 15px}
h2{font-size:1.14rem}
.next{color:#172e30;font-size:1.03rem}
.extra{margin:0 0 12px;border-left:4px solid currentColor;padding:5px 10px;background:white}
.extra strong{display:block}
.summary{border-left:1px solid #d5dfdb;padding-left:22px}
.summary b{display:block;font-size:2rem}
.summary span{display:block}
.summary p{margin-top:12px;border-top:1px solid #bccbc7;padding-top:10px}
.summary strong{display:inline-block;color:#172e30}
progress{accent-color:#086151;display:block;width:100%;height:12px;margin-top:6px}
dl{margin:0 0 18px;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px 24px;padding:18px 22px}
dd{font-weight:650}
section{padding:0 22px}
.heading{padding:16px 0}
ul{list-style:none;padding:0}
.item{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1.25fr) minmax(0,1fr) minmax(0,1.2fr);
align-items:center;gap:6px 18px;padding:11px 0;border-top:1px solid #dfe5e2;break-inside:avoid}
.item span{justify-self:start}
.item small{display:block}
.stats{font-size:.9rem}
.stats b{font-size:1rem;color:#172e30}
footer{display:grid;gap:4px;padding:0 4px}
code{color:#243d40;font-size:.85rem}
@media screen and (max-width:720px){
header{grid-template-columns:1fr;padding:16px;gap:12px}
.summary{border:0;border-top:1px solid #d5dfdb;padding:12px 0 0}
.summary b{font-size:1.5rem}
dl,.item{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
dl{padding:16px}
section{padding:0 16px}
.item span{justify-self:end;text-align:center}
}
@media print{
@page{size:A4;margin:10mm}
body{background:white;font-size:9.5pt;line-height:1.33}
main{padding:0}
main>*{margin-bottom:10px}
header,dl{padding:10px 14px;gap:8px}
section{padding:0 14px}
.heading{padding:8px 0}
.item{padding:4px 0}
.item small{display:inline;margin-right:5px}
h1{font-size:19pt;margin:3px 0}
h2,.next,.stats b{font-size:11pt}
span,small,dt,p,footer,code,.stats{font-size:9pt}
.tag{padding:1px 5px}
.item{grid-template-columns:1.5fr 1.4fr .9fr 1.3fr;gap:8px}
.summary p{padding-top:5px;margin-top:5px}
.summary b{font-size:17pt}
footer{break-inside:avoid}
}
"""


def count(value):
    if type(value) is not int or not 0 <= value < 2**53:
        raise ValueError("Expected a nonnegative count")
    return value


def extra_notice(report, text):
    if "extra" not in report:
        return ""
    extra = report["extra"]
    if not isinstance(extra, dict):
        raise ValueError("Expected additional check counts")
    totals = {state: count(extra.get(state)) for state in ("failed", "pending")}
    summary = " · ".join(f"{text[key]} {n}" for key, n in totals.items() if n)
    if not summary:
        return ""
    severity = "failed" if totals["failed"] else "pending"
    return f'<p class="extra {severity}"><strong>{text["extra"]}</strong>{summary}</p>'


def input_match(report, text):
    if "input_count" not in report and "matched_inputs" not in report:
        return ""
    total = count(report.get("input_count"))
    matched = count(report.get("matched_inputs"))
    if matched > total:
        raise ValueError("Invalid matched input count")
    value = f"{matched} / {total}" if total else text["not_provided"]
    return f'<p>{text["matched"]} · <strong>{value}</strong></p>'


def render(report: dict, lang: str = "zh") -> str:
    """Only render recognized checks and states. Never embed arbitrary input, including as markup."""
    if not isinstance(report, dict) or lang not in LANGUAGES:
        raise ValueError("Unsupported report or language")
    index = LANGUAGES.index(lang)
    text = {key: values[index] for key, values in LABELS.items()}
    for key, choices in (
        ("status", ("stop", "review", "incomplete", "verified")),
        ("level", ("simple", "standard", "complex", "sensitive")),
        ("preflight", ("ready", "stop", "review", "not_provided")),
        ("relay", ("missing", "legacy", "changed", "current", "unavailable", "failed", "pending")),
        ("next_step", tuple(ACTIONS)),
    ):
        if report.get(key) not in choices:
            raise ValueError("Unknown report state")
    if any(type(report.get(k)) is not bool for k in ("demo", "requires_confirmation", "dirty")):
        raise ValueError("Expected boolean flags")
    binding = report.get("bind")
    if not isinstance(binding, str) or not re.fullmatch("[a-f0-9]{64}", binding):
        raise ValueError("Invalid plan fingerprint")

    status, kind = report["status"], "demo" if report["demo"] else "actual"
    demo_note = f'<p>{text["sample"]}</p>' if report["demo"] else ""
    formal = report.get("formal")
    if formal not in (None, "passed", "failed", "pending", "stale"):
        raise ValueError("Unknown formal verdict")
    verdict = text["not_provided" if formal is None else formal]
    facts = [
        ("scope", text[report["level"]]),
        ("approval", text["required" if report["requires_confirmation"] else "policy"]),
        ("gates", count(report.get("gates"))),
        ("preflight", text[report["preflight"]]),
        ("relay", text[report["relay"]]),
        ("worktree", text["dirty" if report["dirty"] else "clean"]),
    ]
    facts_html = "".join(f'<div><dt>{text[k]}</dt><dd>{v}</dd></div>' for k, v in facts)
    stats = "".join(f'<span>{text[key]} <b>{count(report.get(key))}</b></span>' for key in ("recovered", "regressions"))
    if not isinstance(report.get("checks"), list):
        raise ValueError("Expected check list")
    order = ("failed", "stale", "missing", "pending", "passed")
    entries = []
    seen = set()
    passed = 0
    for row in report["checks"]:
        if not isinstance(row, dict) or row.get("state") not in order or row.get("id") not in tuple(CHECKS):
            raise ValueError("Unknown check or result")
        key, state = row["id"], row["state"]
        if key in seen:
            raise ValueError("Duplicate check")
        seen.add(key)
        observed = row.get("observed_result")
        if observed not in (None, "pending", "passed", "failed"):
            raise ValueError("Unknown observed result")
        if state == "passed" and observed not in (None, "passed"):
            raise ValueError("Conflicting check results")
        passed += state == "passed"
        # A successful run on an unreviewed tree is a useful observation, not a reusable pass.
        label, severity = text[state], state
        if state == "pending" and observed == "passed":
            label = text["observed_pass"]
        elif state == "pending" and observed == "failed":
            label, severity = text["observed_fail"], "failed"
        elapsed = row.get("duration_ms")
        duration = text["unknown"] if elapsed is None else f'{count(elapsed)} {text["ms"]}'
        entries.append((order.index(severity), f"""<li class="item"><b>{CHECKS[key][index]}</b>
<span class="tag {severity}">{label}</span>
<div><small>{text["attempts"]}</small>{count(row.get("attempts"))}</div>
<div><small>{text["duration"]}</small>{duration}</div></li>"""))
    total = len(entries)
    listing = "".join(html for _, html in sorted(entries, key=lambda x: x[0]))
    ratio = (f'<b>{passed} / {total}</b><progress aria-label="{text["completed"]}" max="{total}" value="{passed}"></progress>'
             if total else f'<b>{text["empty"]}</b>')
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{text["title"]} · {text[kind]} · AI Project OS</title>
<style>{STYLE}</style>
</head><body><main>
<div class="brand"><strong><i class="mark" aria-hidden="true"></i>AI Project OS</strong>
<span class="tag {kind}">{text[kind]}</span></div>
<header class="{status}"><div>{demo_note}<strong>{text["title"]}</strong>
<h1>{text[status]}</h1>{extra_notice(report, text)}<small>{text["next"]}</small>
<p class="next">{ACTIONS[report["next_step"]][index]}</p></div>
<div class="summary"><span>{text["completed"]}</span>{ratio}
{input_match(report, text)}<p>{text["formal"]} · <strong>{verdict}</strong></p></div></header>
<dl>{facts_html}</dl>
<section><div class="heading"><h2>{text["ledger"]}</h2><div class="stats">{stats}</div></div>
<ul>{listing}</ul></section>
<footer><strong>{text["binding"]} · SHA-256</strong><code>{binding}</code><p>{text["note"]}</p></footer>
</main></body></html>
"""
