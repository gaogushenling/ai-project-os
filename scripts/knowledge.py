#!/usr/bin/env python3
"""Inspect a project and optional domain index. Only summaries and file metadata enter the Wiki."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date
import json
from pathlib import Path
import re
import stat
import sys
import tempfile

if __package__:
    from . import context, init_project_os, relay
    from ._common import RECORD_LANGUAGES, plain_target, report_language
    from .find_handoffs import MAX_BYTES, file_digest, portable_path, safe_text
    from .knowledge_report import demo_words, markdown
else:
    import context
    import init_project_os
    import relay
    from _common import RECORD_LANGUAGES, plain_target, report_language
    from find_handoffs import MAX_BYTES, file_digest, portable_path, safe_text
    from knowledge_report import demo_words, markdown


PROJECT = "docs/ai/project.json"
LIMIT = 1024 * 1024


def check(ok):
    if not ok:
        raise ValueError("Invalid knowledge input")


def read_json(path):
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    check(len(raw) <= LIMIT)
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=context.unique_keys)
    check(isinstance(data, dict) and type(data.get("schema_version")) is int and data["schema_version"] == 1)
    return data


def identifier(value):
    safe_text(value)
    check(re.fullmatch(r"[\w][\w.-]{0,99}", value))
    return value


def defined(value):
    return isinstance(value, str) and value.strip() and not value.strip().upper().startswith(("TODO", "{{"))


def index(data):
    """Treat missing definitions as gaps. Reject ambiguous fields rather than guessing."""
    check(set(data) == {"schema_version", "entries"} and type(data["schema_version"]) is int
          and data["schema_version"] == 1)
    check(isinstance(data["entries"], list) and len(data["entries"]) <= 256)
    entries = {}
    for entry in data["entries"]:
        check(isinstance(entry, dict) and set(entry) - {
            "summary", "source", "signals", "requires", "sha256", "expires"
        } == {"id", "kind", "scope", "key"})
        key = identifier(entry["id"])
        check(key not in entries and entry["kind"] in ("rule", "concept"))
        for field in ("scope", "key"):
            safe_text(entry[field])
            check(len(entry[field]) <= 120 and entry[field] == entry[field].strip())
        safe_text(entry.get("summary", ""), optional=True)
        for field in ("signals", "requires"):
            values = entry.get(field, [])
            check(isinstance(values, list) and len(values) <= 32)
            for value in values:
                if field == "requires":
                    identifier(value)
                else:
                    safe_text(value)
                    check(len(value) <= 120)
        if "expires" in entry:
            check(date.fromisoformat(entry["expires"]).isoformat() == entry["expires"])
        if "sha256" in entry:
            check(re.fullmatch("[a-f0-9]{64}", entry["sha256"]))
        if entry.get("source") != "" and "source" in entry:
            entry = {**entry, "source": portable_path(entry["source"])}
        entries[key] = entry
    return entries


def routes_for(root, task, failures, routes):
    # Each new signal can add a route, but never displace the original action or approvals.
    doc = read_json(plain_target(root, Path(context.ROUTES)))
    choices = doc["routes"]
    check(isinstance(choices, dict))
    # Use route names as whole-word signals without modifying the project configuration.
    signals = {}
    for name, route in choices.items():
        context.validate(route)
        signals[name] = {**route, "signals": [name, *route.get("signals", [])]}
    selected = list(routes)
    for signal in ([task] if task else []) + failures:
        selected.extend(context.select(signals, signal))
        # The normal router ranks one primary action. Compound tasks also need the
        # other actions' gates, even when a required gate was removed by mistake.
        for name, route in signals.items():
            guarded = (name in relay.RELAY_GATES or name == "operate"
                       or route.get("gates") or route.get("requires_confirmation"))
            if guarded and any(context.matches(signal, term) for term in route["signals"]):
                selected.append(name)
    if failures:
        selected.append("verify")
    plan = context.plan(root, None, selected or ["default"], resolve=relay.routed_file,
                        require_gates=relay.RELAY_GATES)
    for label in plan["routes"] + plan["gates"]:
        safe_text(label)
    check(doc == read_json(plain_target(root, Path(context.ROUTES))))
    return plan


def relevant(entries, task, failures, required, gaps):
    """Select by explicit signals, then follow references and include competing definitions."""
    selected = dict.fromkeys(required, "required")
    groups = defaultdict(list)
    for key, item in entries.items():
        group = (item["kind"], item["scope"].casefold(), item["key"].casefold())
        groups[group].append(key)
        terms = [key, item["scope"], item["key"], *item.get("signals", [])]
        if not (task or failures or required):
            selected[key] = "all"
        elif any(context.matches(text, term) for text in failures for term in terms):
            selected[key] = "failure"
        elif task and any(context.matches(task, term) for term in terms):
            selected.setdefault(key, "task")
    if not selected:
        gaps.append({"item": "entries", "code": "no_match"})
    peers = {key: group for group in groups.values() for key in group}
    queue = list(selected)
    for key in queue:
        if key not in entries:
            continue
        for linked in [*peers[key], *entries[key].get("requires", [])]:
            if linked not in selected:
                selected[linked] = "related"
                queue.append(linked)
    # Resolve owners only after expanding the graph. A later dependency may name the same missing term.
    owners = defaultdict(list)
    for key in selected:
        for other in entries.get(key, {}).get("requires", []):
            if other not in entries and key not in owners[other]:
                owners[other].append(key)
    for key in selected:
        if key not in entries:
            gaps.append({"item": key, "code": "missing_entry", "required_by": owners[key]})
    for group in groups.values():
        known = [key for key in group if key in selected and defined(entries[key].get("summary"))]
        if len(known) > 1:
            definitions = {entries[key]["summary"].strip() for key in known}
            code = "conflict" if len(definitions) > 1 else "duplicate"
            gaps.append({"item": ", ".join(known), "code": code})
    return {key: reason for key, reason in selected.items() if key in entries}


def project_info(root, gaps):
    doc = read_json(plain_target(root, Path(PROJECT)))
    facts = doc["project"]
    info = {}
    for field in ("name", "summary"):
        value = facts.get(field)
        if defined(value):
            safe_text(value)
            info[field] = value
        else:
            gaps.append({"item": "project." + field, "code": "undefined"})
    for field in ("quality_gates", "confirm_before"):
        values = doc.get(field, [])
        check(isinstance(values, list))
        # Count gate and approval declarations without reproducing any native instructions.
        info[field] = sum(1 for v in values if defined(v))
        if not info[field] or info[field] != len(values):
            gaps.append({"item": field, "code": "undefined"})
    sources = doc.get("fact_sources", {})
    check(isinstance(sources, dict))
    info["sources"] = {}
    for field in ("requirements", "engineering_rules", "operations"):
        declared = sources.get(field, [])
        check(isinstance(declared, list))
        if not declared:
            gaps.append({"item": field, "code": "no_source"})
        paths = info["sources"][field] = []
        for name in declared:
            path = portable_path(name)
            paths.append(path)
            # Directory references are allowed here, but never crawled or followed.
            p = root
            for part in Path(path).parts:
                p /= part
                try:
                    mode = p.lstat()
                except FileNotFoundError:
                    gaps.append({"item": path, "code": "missing_file"})
                    break
                check(not getattr(mode, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
                check(stat.S_ISDIR(mode.st_mode) or (p == root / path and stat.S_ISREG(mode.st_mode)
                                                     and mode.st_nlink == 1))
    return info


def build(root, *, data=None, task=None, failures=(), required=(), routes=(), budget=4000):
    root = root.resolve(strict=True)
    failures = list(failures)
    for term in ([task] if task is not None else []) + failures:
        safe_text(term)
    for key in required:
        identifier(key)
    gaps = []
    info = project_info(root, gaps)
    plan = routes_for(root, task, failures, routes)
    records = index(data) if data is not None else {}
    chosen = relevant(records, task, failures, required, gaps) if data is not None or required else {}
    required_files = {row["path"]: row["bytes"] for row in plan["files"]}
    files = dict(required_files)
    rows, digests = [], {}
    total = 0
    for key, reason in chosen.items():
        item = records[key]
        row = {k: v for k, v in item.items() if k != "signals"}
        rows.append({**row, "matched_by": reason})
        if not defined(item.get("summary")):
            gaps.append({"item": key, "code": "undefined"})
        if item.get("expires", "9999-12-31") < date.today().isoformat():
            gaps.append({"item": key, "code": "expired"})
        path = item.get("source")
        if not path:
            gaps.append({"item": key, "code": "no_source"})
            continue
        source = plain_target(root, Path(path))
        if not source.exists():
            gaps.append({"item": key, "code": "missing_file"})
            continue
        if path not in digests:
            size = source.stat().st_size
            total += size
            check(total <= MAX_BYTES * 4)
            files.setdefault(path, size)
            digests[path] = file_digest(root, path)
        rows[-1]["source_sha256"] = digests[path]
        if item.get("sha256") and item["sha256"] != digests[path]:
            gaps.append({"item": key, "code": "changed"})
    return {"schema_version": 1, "status": "review" if gaps else "ready", "advisory_only": True,
            "project": info, "entries": rows, "gaps": gaps, "routes": plan["routes"],
            "gates": plan["gates"], "requires_confirmation": plan["requires_confirmation"],
            "required_files": list(required_files),
            "supplemental_files": [path for path in files if path not in required_files],
            "budget": context.budget_plan([{"path": key, "bytes": value} for key, value in files.items()], budget)}


def demo(lang, options):
    sample = Path(__file__).resolve().parents[1] / "examples" / "knowledge.json"
    data = read_json(sample)
    title, goal, gate, *summaries = demo_words(lang)
    for item, summary in zip(data["entries"], summaries, strict=True):
        item["summary"] = summary
    with tempfile.TemporaryDirectory(prefix="aios-knowledge-") as temp:
        root = Path(temp).resolve()
        init_project_os.initialize(root, date=date.today().isoformat(), lang=lang)
        doc = read_json(root / PROJECT)
        doc.update(project={"name": title, "summary": goal}, quality_gates=[gate])
        doc["fact_sources"].update(requirements=["docs/cart.md"], operations=["AGENTS.md"])
        (root / PROJECT).write_text(json.dumps(doc), encoding="utf-8")
        (root / "docs/cart.md").write_text(goal, encoding="utf-8")
        return {**build(root, data=data, **options), "demo": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path)
    parser.add_argument("--plan", type=Path, help="Optional domain index JSON file, relative to the caller")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--task")
    parser.add_argument("--failure", action="append", default=[], help="Short failure signal, repeatable")
    parser.add_argument("--route", action="append", default=[])
    parser.add_argument("--require", action="append", default=[], help="Required entry ID, repeatable")
    parser.add_argument("--budget", type=int, default=4000, help="Estimated tokens per reading batch")
    parser.add_argument("--format", choices=["json", "markdown"], default="json")
    parser.add_argument("--lang", choices=RECORD_LANGUAGES)
    parser.add_argument("--strict", action="store_true", help="Exit 1 on unresolved gaps")
    args = parser.parse_args()
    if args.demo and (args.target or args.plan):
        parser.error("--demo does not read a project or a custom plan")
    options = dict(task=args.task, failures=args.failure, required=args.require, routes=args.route, budget=args.budget)
    try:
        lang = report_language(None if args.demo else args.target or Path("."), args.lang)
        if args.demo:
            report = demo(lang, options)
        else:
            data = None
            if args.plan:
                path = args.plan.absolute()
                data = read_json(plain_target(path.parent, Path(path.name)))
            report = build(args.target or Path("."), data=data, **options)
    except (KeyError, TypeError, OSError, RuntimeError, ValueError, AttributeError):
        parser.error("Check the project, routes, knowledge fields and source paths")
    print(markdown(report, lang) if args.format == "markdown" else json.dumps(report, ensure_ascii=False, indent=2))
    return int(args.strict and report["status"] != "ready")


if __name__ == "__main__":
    sys.exit(main())
