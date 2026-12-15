"""Offline report for two outcome windows. Only render aggregate fields and known labels."""
from __future__ import annotations

from datetime import date
import math
import re


LANGUAGES = ("zh", "en", "ja", "ru")
RATES = ("first_pass", "repeat_error", "recovery")
SOURCES = ("provider", "client", "goal")
# Keep the same keys across languages. No observation or user-provided prose belongs in a report.
_LABELS = {
    "title": ("任务效果报告", "Task outcomes", "タスクの成果", "Результаты задач"),
    "demo": ("模拟演示", "Simulated demo", "デモデータ", "Демонстрация"),
    "observed": ("真实任务观测", "Observed tasks", "実タスクの記録", "Реальные наблюдения"),
    "replay": ("历史回放", "Historical replay", "履歴の再現", "Повторное воспроизведение"),
    "demo_note": (
        "仅含模拟记录。请勿用来评估真实项目。",
        "Synthetic records only. Do not use these results to evaluate a live project.",
        "架空の記録です。実際のプロジェクト評価には使えません。",
        "Здесь только учебные данные. По ним нельзя оценивать реальный проект.",
    ),
    "replay_note": (
        "仅反映历史样本在本次回放中的表现。真实会话需要另行观测。",
        "These results describe a replay of historical cases. Measure live sessions separately.",
        "過去の事例を再現した結果です。実際のセッションは別に測定します。",
        "Здесь показан результат воспроизведения прошлых случаев. Реальные сеансы оценивайте отдельно.",
    ),
    "observed_note": (
        "只统计已记录的观测。未记录的任务和成本不在结果内。",
        "Only recorded observations count. Unreported tasks and costs are outside this report.",
        "記録した観測だけを集計します。未記録のタスクや費用は対象外です。",
        "Учтены только зарегистрированные наблюдения. Пропущенные задачи и затраты в отчёт не входят.",
    ),
    "span": ("每期 {days} 天", "Days per period · {days}", "各期間 {days} 日間", "Дней в периоде — {days}"),
    "current": ("本期", "Current", "今期", "Текущий"),
    "previous": ("上期", "Previous", "前期", "Прошлый"),
    "sample": (
        "{rows} 条记录 · {tasks} 个任务", "Records {rows} · Tasks {tasks}",
        "記録 {rows} 件 · タスク {tasks} 件", "Записи {rows} · Задачи {tasks}",
    ),
    "minimum": (
        "比较两期变化时，各自的分母至少为 {minimum}。",
        "A comparison requires a denominator of at least {minimum} in each period.",
        "比較には各期間の分母がそれぞれ {minimum} 以上必要です。",
        "Для сравнения нужен знаменатель не менее {minimum} в каждом периоде.",
    ),
    "first_pass": ("首次验收通过率", "First-pass rate", "初回検収の合格率", "Приёмка с первой попытки"),
    "repeat_error": ("重复错误率", "Repeat error rate", "エラー再発率", "Доля повторных ошибок"),
    "recovery": ("恢复准确率", "Recovery accuracy", "再開判定の正確さ", "Точность возобновления"),
    "first_pass_note": (
        "首次通过的任务 / 首次验收已有结论的任务",
        "Passed on the first attempt / tasks with a conclusive first result",
        "初回に合格したタスク数 / 初回の合否が確定したタスク数",
        "Принято с первой попытки / задач с известным первым результатом",
    ),
    "repeat_error_note": (
        "同类错误再次出现的次数 / 记录的错误总次数，含本期前的历史比对",
        "Repeated incidents / recorded incidents. Earlier history counts when identifying repeats.",
        "過去にも発生したエラー数 / 記録したエラー総数。期間前の履歴も参照します。",
        "Повторы / зарегистрированные ошибки. Для поиска повторов учитывается предыстория.",
    ),
    "recovery_note": (
        "实测结果与独立预期一致的次数 / 有对照的恢复判断次数",
        "Results matching the expected outcome / recovery checks with a reference",
        "独立した期待値と一致した件数 / 照合できた再開判定の件数",
        "Совпадения с ожидаемым результатом / проверки с эталоном",
    ),
    "first_pass_coverage": (
        "待验 {pending} · 缺首轮 {missing_first} · 无验收 {tasks_without_acceptance}",
        "Pending {pending} · First attempt missing {missing_first} · No review {tasks_without_acceptance}",
        "保留 {pending} · 初回不明 {missing_first} · 検収なし {tasks_without_acceptance}",
        "Ожидают {pending} · Нет первой попытки {missing_first} · Без приёмки {tasks_without_acceptance}",
    ),
    "repeat_error_coverage": (
        "已查 {checked_rows} · 未查 {unchecked_rows} · 期前错误类别 {prior_families}",
        "Checked {checked_rows} · Unchecked {unchecked_rows} · Earlier error families {prior_families}",
        "確認済み {checked_rows} · 未確認 {unchecked_rows} · 過去の分類 {prior_families}",
        "Проверено {checked_rows} · Без проверки {unchecked_rows} · Прежние типы ошибок {prior_families}",
    ),
    "recovery_coverage": (
        "缺少对照结果 {rows_without_verdict} 条", "Without a verdict {rows_without_verdict}",
        "照合結果なし {rows_without_verdict} 件", "Без оценки {rows_without_verdict}",
    ),
    "up": ("越高越好", "Higher is better", "高い方が良い", "Чем выше, тем лучше"),
    "down": ("越低越好", "Lower is better", "低い方が良い", "Чем ниже, тем лучше"),
    "empty": ("暂无样本", "No sample", "サンプルなし", "Нет выборки"),
    "insufficient": ("样本不足", "Insufficient data", "標本不足", "Мало данных"),
    "improved": ("改善", "Improved", "改善", "Улучшение"),
    "worse": ("退步", "Worse", "悪化", "Ухудшение"),
    "unchanged": ("持平", "Unchanged", "変化なし", "Без изменений"),
    "pp": (" 个百分点", " pp", " ポイント", " п. п."),
    "check": ("本期阈值", "Current thresholds", "今期の基準", "Пороги текущего периода"),
    "passed": ("达标", "Met", "達成", "Выполнено"),
    "failed": ("未达标", "Missed", "未達成", "Не выполнено"),
    "not_requested": ("未设阈值", "No thresholds set", "基準未設定", "Пороги не заданы"),
    "meter": ("用量与费用", "Usage and cost", "使用量と費用", "Расход и затраты"),
    "source": ("来源", "Source", "計測元", "Источник"),
    "client": ("客户端", "Client", "クライアント", "Клиент"),
    "provider": ("服务商", "Provider", "プロバイダー", "Поставщик"),
    "goal": ("目标计量", "Goal", "ゴール", "Цель"),
    "tokens": ("词元", "tokens", "トークン", "токенов"),
    "coverage": (
        "有计量的记录 {count} / {rows}", "Metered records {count} / {rows}",
        "計測済み {count} / {rows} 件", "С измерениями {count} / {rows}",
    ),
    "readings": ("{n} 笔", "{n} recorded", "記録 {n} 件", "записей {n}"),
    "charges": (
        "含费用 {count} / {total}", "Cost recorded {count} / {total}",
        "費用あり {count} / {total} 件", "С данными о цене {count} / {total}",
    ),
    "no_cost": ("未记录费用", "Cost unknown", "費用未記録", "Стоимость неизвестна"),
    "no_meter": ("暂无计量", "No readings", "計測なし", "Нет измерений"),
    "usage_note": (
        "不同来源可能覆盖同一段工作。按来源和币种分别列出实录费用，缺失部分不作估算。",
        "Sources may overlap. Recorded amounts stay separate by source and currency. Missing fees are never estimated.",
        "同じ作業を複数の計測元が含むことがあります。記録額は計測元と通貨別に表示し、未記録の費用は推定しません。",
        "Источники могут пересекаться. Суммы разделены по источникам и валютам. Неизвестные затраты не оцениваются.",
    ),
    "next": ("建议复核", "Recommended checks", "次に確認すること", "Что проверить"),
    "clear": ("暂无建议", "No recommendations", "提案なし", "Рекомендаций нет"),
    "proof": ("样本指纹", "Sample fingerprints", "標本のハッシュ", "Хеши выборок"),
    "window": ("期内记录", "In period", "期間内", "За период"),
    "history": ("截至期末", "Through end date", "期末まで", "До конца периода"),
    "proof_note": (
        "SHA-256 可用于核对输入是否一致。指纹本身不能证明记录真实。",
        "SHA-256 checks input consistency. A matching fingerprint alone cannot verify a claim.",
        "SHA-256 で入力の一致を確認できます。記録の正しさは別途検証してください。",
        "SHA-256 позволяет сверить входные данные. Совпадение хешей не доказывает достоверность записей.",
    ),
}

_ACTIONS = {
    "collect_first_pass": (
        "补记首次验收的结果，保留后续重试记录。",
        "Record the first review result and keep retries separate.",
        "初回の検収結果を記録し、再試行とは区別します。",
        "Добавьте результат первой приёмки отдельно от повторных попыток.",
    ),
    "inspect_first_failure": (
        "查看首次验收失败的案例，核对遗漏的验收条件。",
        "Review failed first attempts for overlooked acceptance criteria.",
        "初回不合格の事例から見落とした検収条件を確認します。",
        "Проверьте, какие условия приёмки были упущены при первой неудаче.",
    ),
    "record_error_families": (
        "统一同类错误的分类，区分未检查和检查后无错误。",
        "Use consistent error categories and distinguish unchecked records from clean checks.",
        "エラーの分類を統一し、未確認とエラーなしを区別します。",
        "Унифицируйте типы ошибок и отличайте отсутствие проверки от отсутствия ошибок.",
    ),
    "test_recurrence": (
        "复现重复错误，再用回归测试验证修复。",
        "Reproduce recurring errors and check the fix with a regression test.",
        "再発したエラーを再現し、回帰テストで修正を確認します。",
        "Воспроизведите повторные ошибки и проверьте исправления регрессионными тестами.",
    ),
    "check_recovery": (
        "恢复任务前先从独立回执确定预期状态。",
        "Set the expected state from independent evidence before resuming.",
        "再開前に独立した記録から期待される状態を決めます。",
        "До возобновления установите ожидаемый статус по независимым данным.",
    ),
    "investigate_mismatch": (
        "逐项核对恢复判断与原始回执不一致的记录。",
        "Check recovery mismatches against their original records.",
        "再開判定の不一致を元の記録と照合します。",
        "Сверьте несовпадения при возобновлении с первичными записями.",
    ),
    "measure_usage": (
        "从可用的计量来源补充实际词元数。",
        "Add measured token counts from available usage records.",
        "利用可能な計測記録から実際のトークン数を補います。",
        "Добавьте фактическое число токенов из доступных измерений.",
    ),
    "verify_cost": (
        "对照账单核实费用和币种，缺少账单时保留未知。",
        "Confirm amounts and currencies against invoices. Leave unverified costs unknown.",
        "請求書で金額と通貨を確認し、不明な費用は未記録のままにします。",
        "Сверьте суммы и валюты со счетами. Неподтверждённые расходы оставьте неизвестными.",
    ),
    "compare_like_for_like": (
        "先核对两期的任务类型和记录覆盖，再解释变化。",
        "Compare the task mix and coverage before interpreting changes.",
        "変化を解釈する前に、両期間のタスク構成と記録範囲を確認します。",
        "Прежде чем объяснять изменения, сопоставьте состав задач и полноту записей.",
    ),
}

_STYLE = """
:root{--ink:#142d47;--dim:#556a7d;--teal:#09695f;--ochre:#87470a;--line:#d8e0e4;--cool:#eff4f6}
*{box-sizing:border-box}
body{margin:0;background:#f6f7f4;color:var(--ink);font:15px/1.5 system-ui,"Segoe UI","Microsoft YaHei",sans-serif;
     font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
main{max-width:1180px;margin:auto;padding:32px clamp(16px,4vw,54px) 48px}
h1,h2,h3,p,ol{margin:0}h1{font-size:clamp(30px,4vw,46px);line-height:1.18;letter-spacing:-.035em;margin:21px 0 8px}
h2{font-size:21px;line-height:1.3}h3{font-size:18px;line-height:1.3}
section,footer{margin-top:24px}
.brand,.heading,.periods,.source,.line,.change,.target{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.brand,.heading,.line,.target{justify-content:space-between}
.brand{border-bottom:2px solid var(--ink);padding-bottom:14px;letter-spacing:.02em}
.brand strong{display:inline-flex;gap:10px;align-items:center;font-size:17px}
.mark{display:inline-block;width:24px;height:19px;background:var(--teal);
      clip-path:polygon(0 100%,0 64%,25% 64%,25% 100%,37% 100%,37% 32%,62% 32%,62% 100%,75% 100%,75% 0,100% 0,100% 100%)}
.kind,.badge{font-size:13px;font-weight:700;padding:4px 10px;border-radius:5px;background:#e7ecf0;color:var(--dim)}
.kind{color:white;background:var(--ink)}.kind.demo{background:var(--ochre)}.kind.observed{background:var(--teal)}
p,small,.dim,dt{color:var(--dim)}small,.compact,dt{font-size:13px}small{display:block}
.periods{display:grid;grid-template-columns:1fr 1fr;margin:20px 0 10px;gap:1px;background:var(--line);border:1px solid var(--line)}
.periods>div{background:white;padding:13px 18px;border-top:3px solid var(--teal)}
.periods>div+div{border-color:#8599ab}.periods b{font-size:14px;color:var(--teal)}
.periods>div+div b{color:var(--dim)}.periods time{white-space:nowrap}
.periods strong{display:block;font-size:clamp(15px,2vw,19px);margin:2px 0}
.cards,.detail,.fingerprints{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
article,.panel{background:#fff;border:1px solid var(--line);padding:clamp(16px,2vw,25px);border-radius:9px;min-width:0}
article{display:flex;flex-direction:column}
article>small:first-child{color:var(--teal);font-weight:650;margin-bottom:6px}
.value{display:block;font-size:clamp(32px,4vw,46px);font-weight:650;letter-spacing:-.035em;line-height:1.23}
.value.absent{font-size:24px;color:var(--dim)}
.focus{margin:15px 0 0}.change{margin:8px 0 14px;gap:6px;font-size:13px;font-weight:600}
.good{color:var(--teal);background:#e2f4ef}.warn{color:var(--ochre);background:#fff0d9}
.line{font-size:13px;margin:10px 0 4px}.line b{font-weight:650}
.track{height:8px;background:#e9eef1;border-radius:3px;overflow:hidden}
.track span{height:100%;display:block;background:var(--teal)}
.previous .track span{background:#8599ab}
.formula{flex:1;margin-top:15px;padding-top:12px;border-top:1px solid var(--line);font-size:13px}
.formula small{margin-top:6px}
.target{border-top:1px solid var(--line);margin-top:15px;padding-top:10px;font-size:13px}
.target .badge{margin-left:auto}
.detail{grid-template-columns:minmax(0,1.65fr) minmax(0,1fr);align-items:start}
.panel h2{margin-bottom:14px}
.meters{display:grid;grid-template-columns:minmax(0,1fr) repeat(2,minmax(0,1.7fr));align-items:stretch}
.meters>div{padding:12px 8px;border-top:1px solid var(--line)}
.meters>div:nth-child(3n+1){padding-left:0}
.meters>div:nth-child(3n){padding-right:0}
.meters .col{font-size:14px;font-weight:650;background:var(--cool);padding:8px;border:0}
.meters .col:first-child{padding-left:8px}
.meters .col small{font-weight:400}
.meters strong{font-size:16px}.meters .cost{font-size:14px;margin-top:4px}
.meters .cell-label{display:none}.meter-note{margin-top:9px;font-size:13px}
ol{list-style:none;counter-reset:steps;padding:0}
li{counter-increment:steps;display:grid;grid-template-columns:24px 1fr;gap:11px;padding:11px 0;
   border-top:1px solid var(--line);font-size:14px}
li::before{content:counter(steps,decimal-leading-zero);font-weight:700;color:var(--teal)}
li:last-child{padding-bottom:0}
footer{border-top:2px solid var(--ink);padding-top:16px}footer h2{font-size:17px}
.fingerprints{grid-template-columns:1fr 1fr;gap:8px 22px}
dl{min-width:0;margin:9px 0 0}dt{font-weight:600}
dd{margin:3px 0 6px;font:12px/1.45 ui-monospace,Consolas,monospace;color:#334b60}
@media screen and (max-width:880px){
  .detail,.cards{grid-template-columns:minmax(0,1fr)}
  article{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.2fr);column-gap:20px}
  article>small,article>h3,.target,.formula{grid-column:1/-1}
}
@media screen and (max-width:560px){
  main{padding-top:20px}.periods,.fingerprints{grid-template-columns:minmax(0,1fr)}
  .periods>div{padding:10px 13px}.periods strong{font-size:16px}
  .brand strong{font-size:15px}.brand{gap:8px}.kind{font-size:12px}
  article{display:block}.value{font-size:38px}
  .meters{grid-template-columns:repeat(2,minmax(0,1fr))}
  .meters .col:first-child{display:none}.meters .col:nth-child(2){padding-left:8px}
  .meters .source{grid-column:1/-1;font-size:14px;padding:12px 0 0}
  .meters .cell{border-top:0;padding:6px 8px 12px 0}.meters .cell-label{display:block}
}
@page{size:auto;margin:12mm}
@media print{
  *{print-color-adjust:exact;-webkit-print-color-adjust:exact}
  body{background:white;font-size:10pt;line-height:1.32}main{padding:0}h1{font-size:24pt;margin:10px 0 4px}
  h2{font-size:13pt}h3{font-size:11pt}.brand{padding-bottom:6px}.periods{margin:10px 0 5px}
  .periods>div,article,.panel{padding:9px}.periods strong,.meters strong{font-size:10pt}
  section,footer{margin-top:12px}.cards,.detail{gap:8px}
  .value{font-size:22pt}.focus,.formula,.target{margin-top:8px}.change{margin:4px 0 6px}
  .line,.change,.compact,.formula,.kind,.badge,.target,small,dt,.meter-note,li,.meters .cost,.meters .col{font-size:8pt}
  .target,.formula,li,.meters>div{padding-top:5px;padding-bottom:5px}
  .panel h2{margin-bottom:6px}dd{font-size:7pt}
  .line{margin:5px 0 2px}.badge,.kind{padding:2px 6px}.fingerprints{gap:2px 16px}
  footer{padding-top:8px}dl{margin:6px 0 0}dd{margin:1px 0 2px}
  .track{outline:1px solid var(--line)}.cards,.panel,footer,li,.periods{break-inside:avoid}
  h1,h2,h3{break-after:avoid}
}
"""


def _number(value: int) -> str:
    if type(value) is not int or value < 0:
        raise ValueError("Invalid report count")
    return f"{value:,}".replace(",", "\u202f")


def _decimal(value: float, places: int) -> str:
    if type(value) not in (float, int) or not math.isfinite(value) or abs(value) > 100:
        raise ValueError("Invalid report percentage")
    return f"{value:.{places}f}".rstrip("0").rstrip(".")


def _charge(code: str, value: int) -> str:
    if not re.fullmatch(r"[A-Z]{3}", code) or type(value) is not int or value < 0:
        raise ValueError("Invalid cost")
    whole, part = divmod(value, 1_000_000)
    decimals = f"{part:06d}".rstrip("0").ljust(2, "0")
    return f"{code} {_number(whole)}.{decimals}"


def _badge(status: str, labels: dict) -> str:
    color = {"passed": "good", "failed": "warn", "improved": "good", "worse": "warn"}.get(status, "")
    return f'<span class="badge {color}">{labels[status]}</span>'


def _period(label: str, data: dict, labels: dict) -> str:
    dates = [date.fromisoformat(data[key]).isoformat() for key in ("start", "end")]
    count = labels["sample"].format(rows=_number(data["rows"]), tasks=_number(data["tasks"]))
    return (f'<div><b>{label}</b><strong><time>{dates[0]}</time> – <time>{dates[1]}</time></strong>'
            f'<small>{count}</small></div>')


def _reading(data: dict, labels: dict) -> tuple[str, str, float]:
    count, total = data["numerator"], data["denominator"]
    first, second = _number(count), _number(total)
    if count > total:
        raise ValueError("Invalid ratio")
    if not total:
        return labels["empty"], "", 0
    pct = count / total * 100
    text = _decimal(pct, 2)
    if count and text == "0":
        text = "&lt; 0.01"
    if count < total and text == "100":
        text = "&gt; 99.99"
    return text + "%", f"{first} / {second}", pct


def _card(name: str, report: dict, labels: dict) -> str:
    current = report["current"][name]
    change = report["changes"][name]
    direction = labels["down" if name == "repeat_error" else "up"]
    value, _, _ = _reading(current, labels)
    absent = " absent" if not current["denominator"] else ""
    delta = change["delta_pp"]
    diff = ""
    if delta is not None:
        sign = "+" if delta > 0 else ""
        diff = sign + _decimal(delta, 6) + labels["pp"]
        if not delta and change["status"] in ("improved", "worse"):
            diff = "&lt; 0.000001" + labels["pp"]

    bars = []
    for key in ("current", "previous"):
        shown, counts, width = _reading(report[key][name], labels)
        text = f"{counts} · {shown}" if counts else shown
        bars.append(
            f'<div class="{key}"><div class="line"><span>{labels[key]}</span><b>{text}</b></div>'
            f'<div aria-hidden="true" class="track"><span style="width:{width:.5f}%"></span></div></div>'
        )
    note = labels[name + "_coverage"].format(**{
        key: _number(val) for key, val in current.items() if type(val) is int
    })
    threshold = ""
    for item in report["checks"].get("items", []):
        if item["metric"] == name:
            op = {">=": "≥", "<=": "≤"}[item["op"]]
            limit = _decimal(item["limit"] * 100, 7)
            threshold = (f'<div class="target">{labels["check"]} {op} {limit}%'
                         f'{_badge(item["status"], labels)}</div>')
    return (
        f'<article><small>{direction}</small><h3>{labels[name]}</h3>'
        f'<div class="focus"><strong class="value{absent}">{value}</strong>'
        f'<div class="change">{_badge(change["status"], labels)}{diff}</div></div>'
        f'<div>{"".join(bars)}</div><div class="formula">{labels[name + "_note"]}'
        f'<small>{labels["current"]} · {note}</small></div>{threshold}</article>'
    )


def _meter_cell(meter: dict | None, labels: dict, key: str) -> str:
    start = f'<div class="cell"><small class="cell-label">{labels[key]}</small>'
    if not meter or not meter["measurements"]:
        return start + f'<span class="dim">{labels["no_meter"]}</span></div>'
    total = meter["measurements"]
    coverage = labels["charges"].format(count=_number(total - meter["missing_cost"]), total=_number(total))
    amounts = []
    for code, cost in sorted(meter["cost_by_currency"].items()):
        value = _charge(code, cost["micros"])
        readings = labels["readings"].format(n=_number(cost["measurements"]))
        amounts.append(f'<div class="cost">{value} <span class="dim">({readings})</span></div>')
    reported = "".join(amounts) or f'<small>{labels["no_cost"]}</small>'
    return (start + f'<strong>{_number(meter["tokens"])}</strong> {labels["tokens"]}'
            f'<small>{coverage}</small>{reported}</div>')


def _meters(report: dict, labels: dict) -> str:
    periods = ("current", "previous")
    grid = [f'<div class="col">{labels["source"]}</div>']
    for key in periods:
        rows = report[key]["rows"]
        count = rows - report[key]["usage"]["rows_without_meter"]
        text = labels["coverage"].format(count=_number(count), rows=_number(rows)) if rows else labels["empty"]
        grid.append(f'<div class="col">{labels[key]}<small>{text}</small></div>')
    for source in SOURCES:
        meters = [report[k]["usage"]["by_source"].get(source) for k in periods]
        if not any(meters):
            continue
        grid.append(f'<div class="source"><b>{labels[source]}</b></div>')
        grid.extend(_meter_cell(meter, labels, key) for meter, key in zip(meters, periods))
    empty = f'<p class="meter-note">{labels["no_meter"]}</p>' if len(grid) == 3 else ""
    return (f'<div class="panel"><h2>{labels["meter"]}</h2><div class="meters">{"".join(grid)}</div>'
            f'{empty}<p class="meter-note">{labels["usage_note"]}</p></div>')


def _proof(report: dict, labels: dict) -> str:
    hashes = []
    for key in ("current", "previous"):
        for field in ("window", "history"):
            value = report[key][field + "_sha256"]
            if not re.fullmatch(r"[a-f0-9]{64}", value):
                raise ValueError("Invalid fingerprint")
            hashes.append(f'<dl><dt>{labels[key]} · {labels[field]}</dt><dd>{value}</dd></dl>')
    return (f'<footer><h2>{labels["proof"]}</h2><p class="compact">{labels["proof_note"]}</p>'
            f'<div class="fingerprints">{"".join(hashes)}</div></footer>')


def render(report: dict, lang: str = "zh") -> str:
    """Return a self-contained print report. No file reads, user text, network calls or scripts."""
    if lang not in LANGUAGES or report.get("schema_version") != 1:
        raise ValueError("Unsupported language or report schema")
    kind = report["kind"]
    if kind not in ("demo", "replay", "observed"):
        raise ValueError("Unknown cohort")
    index = LANGUAGES.index(lang)
    labels = {key: phrases[index] for key, phrases in _LABELS.items()}
    span = labels["span"].format(days=_number(report["days"]))
    periods = "".join(_period(labels[k], report[k], labels) for k in ("current", "previous"))
    minimum = labels["minimum"].format(minimum=_number(report["minimum"]))
    cards = "".join(_card(name, report, labels) for name in RATES)
    actions = "".join(f"<li>{_ACTIONS[code][index]}</li>" for code in report["actions"] if code in _ACTIONS)
    suggestions = f"<ol>{actions}</ol>" if actions else f'<p>{labels["clear"]}</p>'
    status = _badge(report["checks"]["status"], labels)
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{labels["title"]} · {labels[kind]} · AI Project OS</title>
<style>{_STYLE}</style>
</head>
<body><main>
<header>
<div class="brand"><strong><span class="mark" aria-hidden="true"></span>AI Project OS</strong>
<span class="kind {kind}">{labels[kind]}</span></div>
<h1>{labels["title"]}</h1>
<p>{labels[kind + "_note"]}</p>
<div class="periods">{periods}</div>
<div class="heading compact"><p>{span} · {minimum}</p>{status}</div>
</header>
<section class="cards">{cards}</section>
<section class="detail">{_meters(report, labels)}
<div class="panel"><h2>{labels["next"]}</h2>{suggestions}</div></section>
{_proof(report, labels)}
</main></body></html>
"""
