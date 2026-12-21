#!/usr/bin/env python3
"""Build a local, offline project workbench. No server, authorization, or active integrations."""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import sys

if __package__:
    from . import board, board_report, flow, knowledge, memory, trial, worktrees
    from .find_handoffs import LOGS, scan_log
    from ._common import RECORD_LANGUAGES, plain_target, report_language
else:
    import board, board_report, flow, knowledge, memory, trial, worktrees
    from find_handoffs import LOGS, scan_log
    from _common import RECORD_LANGUAGES, plain_target, report_language


def tasks(report):
    rows = []
    for row in report["tasks"]:
        state = row.get("state") or ("current" if row["current"] else "waiting" if row["blocked_by"] else "pending")
        local = row["feedback"]
        rows.append({**{k: row.get(k) for k in ("id", "owner", "check", "depends_on", "blocked_by", "rework_from",
                                                 "next", "attempt", "status", "event", "deliverable", "reviewed_by",
                                                 "review_stale", "review", "changed_files", "unavailable_files")},
                     "review_key": row.get("review_key") if state == "needs_review" else None,
                     "state": state, "measured": local["status"], "verify": local["next_step"],
                     "actionable": row["id"] in report["actionable"]})
    return rows


def recent(root, limit):
    """List independent handoffs without inventing owners, dependencies or acceptance criteria."""
    if not 1 <= limit <= board.MAX_TASKS:
        raise ValueError("Invalid history window")
    versions = board.log_versions(root)
    measured, generation = board.measured_tasks(root)
    keys = {}
    for name in sorted(versions, reverse=True):
        try:
            stamp = date.fromisoformat(name[:-3])
        except ValueError:
            continue
        if stamp.isoformat() != name[:-3]:
            continue
        ids = []
        scan_log(plain_target(root, LOGS / name), discovered=ids)
        for task in reversed(ids):
            keys.setdefault(task, None)
            if len(keys) == limit:
                break
        if len(keys) == limit:
            break
    rows = []
    for key in keys:
        status, _, report = board.relay.latest(root, key)
        report = report or {}
        local = board.measurement(root, key, measured, ["verify"], "change", None)
        pending = report.get("event") in board.coordination.WAITING
        current = status == "current" and local["status"] in {"verified", "unknown"}
        state = "paused" if pending else "current" if current else "pending"
        rows.append({"id": key, "state": state, "current": current, "status": status, "feedback": local,
                     "depends_on": [], "blocked_by": [], "rework_from": [],
                     **{k: report.get(k) for k in ("check", "owner", "next", "attempt", "event", "review",
                                                  "changed_files", "unavailable_files")}})
    if board.log_versions(root) != versions or board.measured_tasks(root)[1] != generation:
        raise ValueError("History changed")
    # Without a plan, no task can be asserted actionable.
    return tasks({"tasks": rows, "actionable": []})


def build(root, *, plan=None, history=None, index=None, compare=None, trees=False, require_verified=False):
    root = root.resolve(strict=True)
    if (require_verified and not plan) or (plan and history is not None):
        raise ValueError("Choose a plan")
    if index is None:
        default = plain_target(root, Path("docs/ai/knowledge-index.json"))
        if default.exists():
            index = default
    data = knowledge.read_json(plain_target(index.absolute().parent, Path(index.name))) if index else None
    info = knowledge.build(root, data=data)
    facts = info["project"]
    result = {"schema_version": 1, "demo": False, "advisory_only": True, "authorized": False,
              "project": facts.get("name"), "goal": facts.get("summary"), "tasks": [],
              "plan_status": None, "require_verified": require_verified, "rules": [],
              "gaps": info["gaps"], "worktrees": None, "trial": None,
              "quality_gates": facts.get("quality_gates"), "confirm_before": facts.get("confirm_before")}
    for entry in info["entries"]:
        result["rules"].append({k: entry.get(k) for k in ("key", "kind", "summary", "source")})
    review = memory.review(root)
    result["memory"] = {k: review[k] for k in ("active_count", "review_count")}
    if plan:
        report = flow.build(root, flow.read(plan), require_verified=require_verified)
        result.update(tasks=tasks(report), plan_status=report["status"], goal=report["goal"])
    if history is not None:
        result.update(tasks=recent(root, history), plan_status="recent")
    if trees:
        git = worktrees.inspect_worktrees(root)
        result["worktrees"] = {"status": git["status"], "count": len(git["worktrees"]),
                               "overlaps": len(git["conflicts"]), "issues": len(git["issues"])}
    if compare:
        source = trial.read_input(compare)
        cases = source.get("retry_replay") if isinstance(source, dict) else None
        local = (isinstance(cases, dict) and isinstance(cases.get("cases"), list) and cases["cases"]
                 and isinstance(cases["cases"][0], dict) and "streak" not in cases["cases"][0])
        summary = trial.evaluate(source, target=root if local else None)
        result["trial"] = {"status": summary["status"], "demo": summary["demo"],
                           "cohorts": {k: group["pairs"] for k, group in summary["cohorts"].items()}}
    return result


def demo(lang):
    data = board.demo(lang)
    i = board_report.LANGUAGES.index(lang)
    topic, policy = (
        ("导出范围", "下载的文件仅包含筛选后的行，列顺序与列表一致。"),
        ("Export scope", "Only export filtered rows. Keep columns in the same order as the list."),
        ("出力対象", "絞り込み後の行だけを一覧と同じ列順で出力します。"),
        ("Экспорт", "В файл входят только отобранные строки. Порядок столбцов сохраняется."),
    )[i]
    return {"schema_version": 1, "demo": True, "advisory_only": True, "authorized": False,
            "project": "Atlas / CSV", "goal": data["goal"], "plan_status": data["status"],
            "tasks": tasks(data), "rules": [{"key": topic, "kind": "rule", "summary": policy, "source": None}],
            "memory": None, "quality_gates": None, "confirm_before": None, "require_verified": False,
            "worktrees": None, "gaps": [], "trial": None}


def html(report, lang):
    base = Path(__file__).resolve().parent
    index = board_report.LANGUAGES.index(lang)
    labels = json.loads((base / "dashboard.json").read_bytes())[lang]
    for source in (board_report.STATES, board_report.CHECKS, board_report.ACTIONS):
        for key, values in source.items():
            labels.setdefault(key, values[index])
    # Dynamic data is inert JSON. Never interpolate project strings into HTML,
    # script, attributes, CSS or URLs. The view uses textContent throughout.
    raw = json.dumps([report, labels], ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    raw = raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    page = (base / "dashboard.html").read_text(encoding="utf-8")
    return page.replace("@LANG@", lang).replace("@DATA@", raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--target", type=Path)
    source.add_argument("--demo", action="store_true", help="Offline example independent of the current directory")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--recent", type=int, help="Show 1 to 64 recent handoffs without a plan")
    mode.add_argument("--plan", type=Path, help="Board or workflow JSON file")
    parser.add_argument("--index", type=Path, help="Domain index, defaults to docs/ai/knowledge-index.json if present")
    parser.add_argument("--trial", type=Path, help="Independent paired trial file")
    parser.add_argument("--worktrees", action="store_true", help="Include counts from local linked worktrees")
    parser.add_argument("--require-verified", action="store_true", help="Mark tasks without measured evidence as open")
    parser.add_argument("--lang", choices=RECORD_LANGUAGES)
    parser.add_argument("--html", type=Path, help="Create a new HTML file instead of printing JSON")
    args = parser.parse_args(argv)
    if args.demo and (args.plan or args.recent is not None or args.index or args.trial or args.worktrees or args.require_verified):
        parser.error("Demo mode cannot read project data")
    try:
        lang = report_language(args.target, args.lang)
        report = demo(lang) if args.demo else build(args.target, plan=args.plan, index=args.index, history=args.recent,
            trees=args.worktrees, compare=args.trial, require_verified=args.require_verified)
        if args.html:
            if args.html.suffix.lower() != ".html":
                raise ValueError
            page = html(report, lang)
            with args.html.open("x", encoding="utf-8", newline="\n") as output:
                output.write(page)
        else:
            print(json.dumps(report, ensure_ascii=False, indent=2))
    except FileExistsError:
        print("Choose a new .html file. No existing file was replaced.", file=sys.stderr)
        return 2
    except (ValueError, KeyError, RuntimeError, TypeError, OSError):
        print("Check the project, plan, index, trial and output destination.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
