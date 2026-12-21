#!/usr/bin/env python3
"""Run a dependency-free smoke check of the complete skill package."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"

DOCUMENTS = (
    "README", "SKILL", "CONTRIBUTING", "CHANGELOG", "examples/README",
    "docs/getting-started", "docs/adoption", "docs/tools", "docs/maintenance",
    "docs/upgrade", "docs/workspace", "docs/outcomes", "docs/checks", "docs/feedback", "docs/practice", "docs/review", "references/recommended-integrations", "docs/protocol", "docs/team", "examples/history/README", "examples/cases/README",
)
LANGUAGES = {"": "中文", "_en": "English", "_ja": "日本語", "_ru": "Русский"}


def check_documentation() -> int:
    """Check navigation, language markers and relative links in the published guides."""
    markers = {"": r"[\u4e00-\u9fff]", "_ja": r"[ぁ-んァ-ン]", "_ru": r"[а-яА-Я]"}
    editions = {ROOT / f"{doc}{code}.md": code for doc in DOCUMENTS for code in LANGUAGES}
    for path, code in editions.items():
        if not path.is_file():
            raise ValueError(f"Missing document: {path.relative_to(ROOT)}")
        text = path.read_text(encoding="utf-8")
        name = path.stem.removesuffix(code)
        nav = " | ".join(
            f"**{label}**" if lang == code else f"[{label}](./{name}{lang}.md)"
            for lang, label in LANGUAGES.items()
        )
        if nav not in text[:900]:
            raise ValueError(f"Check language links: {path.relative_to(ROOT)}")
        body = text.replace(nav, "")
        if code in markers and len(re.findall(markers[code], body)) < 20:
            raise ValueError(f"Missing {LANGUAGES[code]} content in {path.name}")
        if code == "_en" and len(re.findall(r"[\u4e00-\u9fff]", body)) > 20:
            raise ValueError(f"Check English content in {path.name}")
        for link in re.findall(r"\]\((\.[^)\s]+)\)", body):
            dest = (path.parent / link.split("#")[0]).resolve()
            if not dest.is_relative_to(ROOT) or not dest.exists():
                raise ValueError(f"Broken link in {path.name}: {link}")
            if dest in editions and editions[dest] != code:
                raise ValueError(f"Wrong language in {path.name}: {link}")
    return len(editions)


def run(*args: str) -> None:
    subprocess.run(
        [sys.executable, "-B", *args],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="Also run all three offline Git examples")
    args = parser.parse_args()
    documents = check_documentation()
    run(str(SCRIPTS / "aios.py"), "board", "--demo", "--format", "markdown")
    run(str(SCRIPTS / "aios.py"), "knowledge", "--demo", "--format", "markdown")
    run(str(SCRIPTS / "aios.py"), "learn", "--demo")
    run(str(SCRIPTS / "aios.py"), "plan", "--demo")
    run(str(SCRIPTS / "aios.py"), "feedback", "--demo")
    run(str(SCRIPTS / "aios.py"), "preflight", "--demo")
    run(str(SCRIPTS / "aios.py"), "relay", "--schema")
    run(str(SCRIPTS / "aios.py"), "metrics", "--demo")
    run(str(SCRIPTS / "aios.py"), "insights", "--demo", "--days", "2", "--minimum", "1")

    for script in sorted(SCRIPTS.glob("*.py")):
        compile(script.read_bytes(), str(script), "exec")

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "smoke-project"
        skill_source = Path(tmp) / "systematic-debugging"
        skill_source.mkdir()
        (skill_source / "SKILL.md").write_text(
            "---\nname: systematic-debugging\ndescription: Smoke test skill.\n---\n",
            encoding="utf-8",
        )
        run(str(SCRIPTS / "init_project_os.py"), "--target", str(target), "--date", "2026-08-25")
        run(
            str(SCRIPTS / "install_project_integration.py"),
            "--target",
            str(target),
            "--id",
            "superpowers",
            "--skill",
            "systematic-debugging",
            "--source-dir",
            str(skill_source),
        )
        run(
            str(SCRIPTS / "install_project_integration.py"),
            "--target",
            str(target),
            "--id",
            "context7",
            "--command",
            "npx",
            "--arg=@upstash/context7-mcp",
        )
        run(str(SCRIPTS / "validate_project_os.py"), "--target", str(target))
        run(str(SCRIPTS / "aios.py"), "profile", "--target", str(target), "--format", "json")
        run(str(SCRIPTS / "aios.py"), "relay", "--target", str(target), "--task", "DEMO-7",
            "--route", "verify")

    if args.demo:
        run(str(SCRIPTS / "demo.py"))
        print("OFFLINE EXAMPLES CHECKED")
    print(f"{documents} DOCUMENTS CHECKED")
    print("PROJECT INTEGRATIONS CHECKED")
    print("SELF CHECK PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
