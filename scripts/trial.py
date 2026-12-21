#!/usr/bin/env python3
"""Compare paired evidence for a learn proposal. Never run a rule or change project files."""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys

if __package__:
    from . import capture, feedback, learn, metrics, observations, plan
    from ._common import RECORD_LANGUAGES, report_language
    from .find_handoffs import safe_text
else:
    import capture
    import feedback
    import learn
    import metrics
    import observations
    import plan
    from _common import RECORD_LANGUAGES, report_language
    from find_handoffs import safe_text


KINDS = ("replay", "observed", "watch")
ARMS = ("baseline", "candidate")
METERS = ("duration_ms", "tokens", "tool_calls", "cost_micros")
MIN_PAIRS = 3
MAX_GROWTH_PERCENT = 20


def read_input(path: Path):
    """Use the same bounded, duplicate-key rejecting JSON reader as learn."""
    return learn.read_mapping(path)


def require(ok):
    if not ok:
        raise ValueError("invalid-trial")


def check_proposal(draft):
    require(isinstance(draft, dict) and set(draft) == {
        "scope", "area", "evidence", "draft", "verify", "rollback", "requires_review"
    } and draft["requires_review"] is True)
    for key in ("draft", "verify", "rollback"):
        safe_text(draft[key])
    observations._identifier(draft["area"])
    scope = draft["scope"]
    require(isinstance(scope, dict))
    if set(scope) == {"failure"}:
        observations._identifier(scope["failure"])
    else:
        require(set(scope) == {"task", "check", "formal", "head", "bind"})
        observations._identifier(scope["task"])
        observations._identifier(scope["check"])
        require(type(scope["formal"]) is bool and isinstance(scope["head"], str)
                and re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", scope["head"])
                and (scope["bind"] is None or plan.sha256(scope["bind"])))
    evidence = draft["evidence"]
    require(isinstance(evidence, list) and evidence and all(map(plan.sha256, evidence))
            and len(set(evidence)) == len(evidence))
    return set(evidence)


def historical_cases(root, cases, exclude):
    """Recover the streak at each selected receipt, without looking at later attempts."""
    labels = {}
    for case in cases:
        require(isinstance(case, dict) and set(case) == {"evidence", "expected_pause"}
                and plan.sha256(case["evidence"]) and type(case["expected_pause"]) is bool
                and case["evidence"] not in labels)
        labels[case["evidence"]] = case["expected_pause"]
    root = root.resolve(strict=True)
    journal = feedback.journal(root)
    streams, selected = {}, {}
    for row in journal:
        key = observations.task_key(row["task"]), row["formal"], row["check"]
        stream = streams.setdefault(key, [])
        stream.append(row)
        receipt = row["evidence"]
        if receipt in labels:
            require(row["bind"] and not any(r["evidence"] in exclude for r in stream))
            selected[receipt] = {
                "task": key[0], "bind": row["bind"], "evidence": receipt,
                "streak": capture.retry_streak(stream, row), "expected_pause": labels[receipt],
            }
    require(len(selected) == len(labels) and journal == feedback.journal(root))
    return [selected[key] for key in labels]


def retry_replay(spec, evidence, tasks, inputs, target):
    """Replay learn's fixed pause predicate against independently labelled historical cases."""
    require(isinstance(spec, dict) and set(spec) == {"baseline_limit", "candidate_limit", "cases"}
            and isinstance(spec["cases"], list) and spec["cases"])
    limits = [spec[arm + "_limit"] for arm in ARMS]
    for limit in limits:
        observations._number(limit, minimum=1)
    require(limits[0] != limits[1])
    cases = spec["cases"] if target is None else historical_cases(target, spec["cases"], evidence)
    output = {"cases": len(cases), "lost_cases": [], "gained_cases": [],
              "source": "declared" if target is None else "capture"}
    for arm, limit in zip(ARMS, limits):
        output[arm] = {"limit": limit, "false_pauses": 0, "missed_pauses": 0}
    for i, case in enumerate(cases, 1):
        require(isinstance(case, dict) and set(case) == {"task", "bind", "evidence", "streak", "expected_pause"}
                and type(case["expected_pause"]) is bool and plan.sha256(case["evidence"])
                and case["evidence"] not in evidence)
        register(case, tasks, inputs)
        evidence.add(case["evidence"])
        observations._number(case["streak"])
        matches = []
        for arm in ARMS:
            pause = case["streak"] >= output[arm]["limit"]
            correct = pause == case["expected_pause"]
            if not correct:
                output[arm]["false_pauses" if pause else "missed_pauses"] += 1
            matches.append(correct)
        if matches[0] != matches[1]:
            output["lost_cases" if matches[0] else "gained_cases"].append(i)
    if output["lost_cases"]:
        status = "regression"
    elif output["cases"] < MIN_PAIRS:
        status = "insufficient"
    else:
        status = "replay_only" if output["gained_cases"] else "no_gain"
    return {**output, "status": status}


def register(item, tasks, inputs):
    observations._identifier(item["task"])
    task = observations.task_key(item["task"])
    require(task not in tasks and plan.sha256(item["bind"]) and item["bind"] not in inputs)
    tasks.add(task)
    inputs.add(item["bind"])


def validate(data, target):
    required = {"schema_version", "demo", "proposal", "baseline", "candidate", "pairs"}
    require(isinstance(data, dict) and set(data) - {"currency", "retry_replay"} == required
            and type(data["schema_version"]) is int and data["schema_version"] == 1
            and type(data["demo"]) is bool and isinstance(data["pairs"], list))
    if "currency" in data:
        require(isinstance(data["currency"], str) and re.fullmatch("[A-Z]{3}", data["currency"]))
    evidence = check_proposal(data["proposal"])
    for arm in ARMS:
        rule = data[arm]
        require(isinstance(rule, dict) and set(rule) == {"version", "sha256"} and plan.sha256(rule["sha256"]))
        observations._identifier(rule["version"])
    require(all(data["baseline"][key] != data["candidate"][key] for key in ("version", "sha256")))

    # A pair declares one shared task and immutable input fingerprint for both arms.
    # Count each task, snapshot and receipt at most once across all three cohorts.
    tasks, inputs = set(), set()
    for pair in data["pairs"]:
        require(isinstance(pair, dict) and set(pair) == {"kind", "task", "bind", *ARMS}
                and pair["kind"] in KINDS)
        register(pair, tasks, inputs)
        for arm in ARMS:
            row = pair[arm]
            require(isinstance(row, dict) and set(row).difference(METERS) == {"evidence", "first_pass", "rework"}
                    and type(row["first_pass"]) is bool and plan.sha256(row["evidence"])
                    and row["evidence"] not in evidence and ("cost_micros" not in row or "currency" in data))
            evidence.add(row["evidence"])
            for key in {"rework", *METERS}.intersection(row):
                observations._number(row[key])
    if "retry_replay" in data:
        return retry_replay(data["retry_replay"], evidence, tasks, inputs, target)
    require(target is None)
    return None


def cohort(kind, pairs):
    rows = [pair for _, pair in pairs]
    count = len(rows)
    group = {"pairs": count, "measured": {}, "delta": {}, "regressions": [],
             "lost_pairs": [i for i, p in pairs if p["baseline"]["first_pass"] and not p["candidate"]["first_pass"]]}
    for arm in ARMS:
        passes = sum(p[arm]["first_pass"] for p in rows)
        group[arm] = {"first_pass": metrics.ratio(passes, count)}
    regressions = group["regressions"]
    if group["lost_pairs"]:
        regressions.append("first_pass")
    # Compare only matching meter coverage. Missing readings never become zero.
    for key in ("rework", *METERS):
        measured = [p for p in rows if all(key in p[arm] for arm in ARMS)]
        group["measured"][key] = len(measured)
        for arm in ARMS:
            group[arm][key] = sum(p[arm][key] for p in measured) if measured else None
        base, current = group["baseline"][key], group["candidate"][key]
        group["delta"][key] = current - base if measured else None
        limit = 0 if key == "rework" else MAX_GROWTH_PERCENT
        if measured and current * 100 > base * (100 + limit):
            regressions.append(key)
    if regressions:
        status = "suggest_rollback" if kind == "watch" else "regression"
    elif count < MIN_PAIRS:
        status = "insufficient"
    elif kind == "watch":
        status = "monitor"
    elif (group["candidate"]["first_pass"]["numerator"] > group["baseline"]["first_pass"]["numerator"]
          or group["delta"]["rework"] < 0):
        status = "suggest_trial" if kind == "observed" else "replay_only"
    else:
        status = "no_gain"
    return {**group, "status": status}


def evaluate(data, *, target=None):
    """Summarize declared results. A receipt digest is a reference, never proof of its origin."""
    replay = validate(data, target)
    groups = {kind: cohort(kind, [(i, p) for i, p in enumerate(data["pairs"], 1) if p["kind"] == kind])
              for kind in KINDS}
    focus = next((kind for kind in reversed(KINDS) if groups[kind]["pairs"]), "observed")
    decision = groups[focus]["status"]
    if replay and not data["pairs"]:
        decision = replay["status"]
    regression = any(g["regressions"] for g in groups.values()) or (replay and replay["lost_cases"])
    if decision != "suggest_rollback" and regression:
        decision = "regression"
    return {
        "schema_version": 1, "status": "demo" if data["demo"] else decision, "demo": data["demo"],
        "retry_replay": replay,
        "proposal_sha256": plan.digest(data["proposal"]), "input_sha256": plan.digest(data),
        "baseline": dict(data["baseline"]), "candidate": dict(data["candidate"]),
        "currency": data.get("currency"), "cohorts": groups, "minimum_pairs": MIN_PAIRS,
        "max_growth_percent": MAX_GROWTH_PERCENT, "evidence_source": "declared",
        "rollback_to": dict(data["baseline"]) if decision == "suggest_rollback" and not data["demo"] else None,
        "advisory_only": True, "authorized": False,
    }


TEXT = {
    "zh": ("规则对照", "样本", "配对数", "首轮通过", "返工次数", "建议", "历史回放", "实测", "上线观察",
           "模拟数据", "样本不足", "仅回放有改善", "建议小范围试用", "继续观察", "未见改善", "有退化", "建议回退",
           "按输入记录统计。请核对原始证据，规则未修改。"),
    "en": ("Rule comparison", "Source", "Pairs", "First pass", "Rework", "Advice", "Replay", "Observed", "Watch",
           "Demo", "Too few pairs", "Replay gain only", "Try on a limited scope", "Monitor", "No gain",
           "Regression", "Consider rollback", "Based on supplied records. Check the evidence. No rules changed."),
    "ja": ("ルール比較", "区分", "組数", "初回合格", "手戻り", "判断", "再現", "実測", "導入後",
           "模擬データ", "標本不足", "再現のみで改善", "限定的な試行を推奨", "観察を継続", "改善なし",
           "悪化あり", "切り戻しを推奨", "入力記録の集計です。元の証拠を確認してください。ルールの変更はありません。"),
    "ru": ("Сравнение правил", "Источник", "Пар", "С первого раза", "Доработки", "Совет",
           "Повтор", "Замеры", "После запуска", "Пример", "Мало пар", "Улучшение при повторе",
           "Пробный запуск", "Наблюдать", "Нет улучшения", "Ухудшение", "Рассмотреть откат",
           "Расчёт по входным данным. Проверьте исходные записи. Правила не изменены."),
}


REPLAY = {
    "zh": "重试阈值回放 · {n} 例 · 误停 {false} · 漏停 {missed}",
    "en": "Retry limit replay · {n} cases · False pauses {false} · Missed pauses {missed}",
    "ja": "再試行上限の再現 · {n} 件 · 誤停止 {false} · 停止漏れ {missed}",
    "ru": "Порог повторов · Случаев {n} · Ложные остановки {false} · Пропущенные остановки {missed}",
}


def markdown(report, lang):
    labels = TEXT[lang]
    codes = (*KINDS, "demo", "insufficient", "replay_only", "suggest_trial", "monitor",
             "no_gain", "regression", "suggest_rollback")
    text = dict(zip(codes, labels[6:-1], strict=True))
    versions = " → ".join(f"`{report[arm]['version']}`" for arm in ARMS)
    lines = [f"# {labels[0]} {versions}", "", f"**{text[report['status']]}**", "",
             "| " + " | ".join(labels[1:6]) + " |", "|---|---:|---:|---:|---|"]
    for kind, group in report["cohorts"].items():
        if group["pairs"]:
            passes = " → ".join(str(group[arm]["first_pass"]["numerator"]) for arm in ARMS)
            rework = " → ".join(str(group[arm]["rework"]) for arm in ARMS)
            advice = text[group["status"]]
            costs = [key for key in group["regressions"] if key in METERS]
            if costs:
                advice += " ↑ " + ", ".join(costs)
            lines.append(f"| {text[kind]} | {group['pairs']} | {passes} | {rework} | {advice} |")
    if replay := report["retry_replay"]:
        false = " → ".join(str(replay[a]["false_pauses"]) for a in ARMS)
        missed = " → ".join(str(replay[a]["missed_pauses"]) for a in ARMS)
        lines += ["", REPLAY[lang].format(n=replay["cases"], false=false, missed=missed), "",
                  text[replay["status"]]]
    return "\n".join([*lines, "", labels[-1]])


def main(argv=None):
    parser = capture.Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--input", type=Path, required=True, help="Paired records like examples/trial.json")
    parser.add_argument("--target", type=Path, help="Resolve replay labels against this checkout's capture journal")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--lang", choices=RECORD_LANGUAGES, help="Markdown language")
    parser.add_argument("--strict", action="store_true", help="Exit 1 on a regression or rollback warning")
    try:
        args = parser.parse_args(argv)
        result = evaluate(read_input(args.input), target=args.target)
    except (ValueError, TypeError, RuntimeError, OSError):
        print(json.dumps({"status": "blocked", "code": "check-trial-input"}))
        return 2
    if args.format == "markdown":
        print(markdown(result, report_language(None, args.lang)))
    else:
        print(json.dumps(result, indent=2))
    return int(args.strict and result["status"] in ("regression", "suggest_rollback"))


if __name__ == "__main__":
    sys.exit(main())
