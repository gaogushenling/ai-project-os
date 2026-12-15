#!/usr/bin/env python3
"""Suggest a short list of project capabilities from local evidence. No installs or upstream lookups."""

from __future__ import annotations

import argparse
import hashlib
from itertools import islice
import json
from pathlib import Path, PureWindowsPath
import re
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import detect
from _common import matches_tree_hash, plain_target, skill_selection
from list_recommended_integrations import load_catalog
from validate_project_os import mcp_managed_block

DATABASES = {
    "postgresql": {"pg", "postgres", "postgresql", "psycopg", "psycopg2", "psycopg2-binary", "asyncpg"},
    "mysql": {"mysql", "mysql2", "mysqlclient", "pymysql", "mysql-connector-java", "mysql-connector-j"},
    "sqlite": {"sqlite", "sqlite3", "sqlite-jdbc", "better-sqlite3", "aiosqlite"},
    "mariadb": {"mariadb", "mariadb-java-client"},
    "sql": {"sqlalchemy", "prisma", "sequelize", "mybatis", "spring-boot-starter-data-jpa"},
}
GROUPS = {
    "browser": {"playwright-cli", "playwright-mcp", "chrome-devtools-mcp"},
    "static-analysis": {"semgrep-mcp", "sonarqube-mcp"},
    "navigation": {"codegraph", "acquire-codebase-knowledge"},
    "ui": {"web-design-guidelines", "ui-ux-pro-max"},
}
ALIASES = {"playwright": "playwright-mcp", "github": "github-mcp-server",
           "chrome-devtools": "chrome-devtools-mcp", "semgrep": "semgrep-mcp"}


def dependencies(name, text):
    if name == "package.json":
        package = json.loads(text)
        return {key for field in ("dependencies", "devDependencies")
                if isinstance(package, dict) and isinstance(package.get(field), dict) for key in package[field]}
    if name == "pyproject.toml":
        lines = tomllib.loads(text).get("project", {}).get("dependencies", [])
    elif name == "requirements.txt":
        lines = text.splitlines()
    elif name == "pom.xml":
        return set(re.findall(r"<artifactId>\s*([\w.-]+)\s*</artifactId>", text))
    elif name.startswith("build.gradle"):
        return set(re.findall(r"""["'][\w.-]+:([\w.-]+)[:'"]""", text))
    else:
        return set(re.findall(r'(?m)^\s*image:\s*["\x27]?([\w-]+)', text))
    return {m[0].lower() for line in lines if isinstance(line, str) and (m := re.match(r"[\w.-]+", line.strip()))}


SAMPLE_DIRS = {"example", "examples", "fixture", "fixtures", "__fixtures__", "sample", "samples"}


def in_sample(relative: Path) -> bool:
    # Compare components below the selected root so an explicitly targeted example still works.
    return any(part.casefold() in SAMPLE_DIRS for part in relative.parts)


def has_python_scripts(root: Path) -> bool:
    if not detect.exists(root, "scripts", directory=True):
        return False
    try:
        return any(path.suffix == ".py" and detect.regular(path)
                   for path in islice((root / "scripts").iterdir(), 4096))
    except OSError:
        return False


def profile_for(root):
    data = detect.detect(root)
    for field in ("evidence", "repositories", "commands"):
        data[field] = [row for row in data[field] if not in_sample(Path(row["source"]).parent)]
    stack, evidence, deps = set(), set(), set()
    kinds = {"node": "node", "python": "python", "maven": "java", "compose": "docker"}
    manifests = set()
    for fact in data["evidence"]:
        if fact["kind"] in kinds:
            stack.add(kinds[fact["kind"]])
            stack.update(fact.get("frameworks", []))
            manifests.add(Path(fact["source"]))
    if "python" not in stack and has_python_scripts(root):
        stack.add("python")
        evidence.add("scripts/*.py")
    for base in detect.directories(root, []):
        if in_sample(base.relative_to(root)):
            continue
        for marker in ("Dockerfile", "build.gradle", "build.gradle.kts", "schema.sql"):
            if detect.exists(base, marker):
                stack.add({"Dockerfile": "docker", "schema.sql": "sql"}.get(marker, "java"))
                manifests.add((base / marker).relative_to(root))
    for relative in manifests:
        name = relative.name
        evidence.add(name)
        if name in ("Dockerfile", "schema.sql", "pytest.ini", "setup.py", "setup.cfg"):
            continue
        try:
            deps.update(dependencies(name, detect.read_small(plain_target(root, relative))))
        except (OSError, ValueError, TypeError, RecursionError, AttributeError):
            continue
    stack.update(db for db, packages in DATABASES.items() if deps & packages)
    stack.update(deps & {"@playwright/test", "cypress", "pytest", "vitest", "jest"})
    profile = {"stack": sorted(stack), "evidence": sorted(evidence), "repositories": len(data["repositories"]),
               "ci": any(f["kind"] == "ci" for f in data["evidence"])}
    # Detector emits canonical executable names, never project-provided arguments.
    checks = sorted({c["command"] for c in data["commands"] if c["name"] == "test"})
    return profile, checks


def local_file(root, relative):
    if not isinstance(relative, str) or not relative or PureWindowsPath(relative).anchor or ":" in relative:
        raise ValueError("Invalid relative file")
    return plain_target(root, Path(relative))


def skill_matches(root, relative, expected):
    """Do not let a linked file or subdirectory escape the lock's inspection boundary."""
    marker = local_file(root, relative + "/SKILL.md")
    if not marker.is_file():
        return False
    pending, count, size = [marker.parent], 0, 0
    while pending:
        for child in pending.pop().iterdir():
            count += 1
            if detect.regular(child, True):
                pending.append(child)
            else:
                size += plain_target(root, child.relative_to(root)).stat().st_size
            if count > 4096 or size > 32 * detect.MAX_BYTES:
                raise ValueError("Skill inspection limit")
    return matches_tree_hash(marker.parent, expected)


def inventory(root, projects, choices, groups):
    issues, present = [], set()

    def warn(code, key, message):
        safe_id = key if key in projects or key in choices else "project"
        issues.append({"code": code, "id": safe_id, "message": message})

    def read_manifest(name):
        try:
            path = local_file(root, "docs/ai/" + name)
            if not path.exists():
                return {}, {}
            doc = json.loads(detect.read_small(path), object_pairs_hook=detect.unique_keys)
            entries = doc["capabilities"]
            if not isinstance(entries, list) or not all(isinstance(e["id"], str) for e in entries):
                raise ValueError
            indexed = {e["id"]: e for e in entries}
            if len(indexed) != len(entries):
                warn("lock-drift", "", "Duplicate capability IDs in " + name)
            return doc, indexed
        except (OSError, TypeError, KeyError, ValueError, RecursionError):
            warn("invalid-data", "", "Cannot safely inspect " + name)
            return {}, {}

    manifest, entries = read_manifest("capabilities.json")
    lock, locks = read_manifest("capabilities.lock.json")
    if bool(manifest) != bool(lock):
        warn("lock-drift", "", "Missing manifest or lock file.")
    config = manifest.get("mcp_config", ".codex/config.toml")
    folder = manifest.get("skill_directory", ".agents/skills")
    text = ""
    try:
        path = local_file(root, config)
        if path.is_file():
            text = detect.read_small(path).replace("\r\n", "\n")
            servers = tomllib.loads(text).get("mcp_servers", {})
            if isinstance(servers, dict):
                present.update(ALIASES.get(k, k) for k in servers)
    except (ValueError, OSError, RecursionError):
        warn("invalid-config", "", "Check the MCP configuration path and TOML.")
    try:
        for key, (_, candidate) in choices.items():
            if candidate["type"] == "skill" and local_file(root, folder + "/" + key + "/SKILL.md").is_file():
                present.add(key)
    except (TypeError, ValueError, OSError):
        warn("unsafe-path", "", "Check the project skill directory and links.")

    for key in sorted(entries.keys() | locks.keys()):
        entry, saved = entries.get(key, {}), locks.get(key, {})
        project = projects.get(key)
        if not entry or not saved or any(entry.get(k) != saved.get(k) for k in ("type", "source_url", "license_id")):
            warn("lock-drift", key, "Manifest and lock disagree. Review both before installation.")
        if key == "sentry-agent-skills":
            warn("source-migration", "sentry-agent-plugin", "Review the retired Sentry skills against the current plugin.")
        elif not project:
            warn("catalog-unlisted", key, "An integration is outside this catalog. Review its source manually.")
        elif any(row.get("source_url", project["source_url"]) != project["source_url"] for row in (entry, saved)):
            warn("source-migration", key, "Local source differs from the bundled catalog. Review the migration.")
        if project and any(row.get("license_id", project["license_id"]) != project["license_id"]
                           for row in (entry, saved)):
            warn("license-drift", key, "Check local license metadata against the catalog before updating.")
        state = entry.get("state")
        if isinstance(state, dict) and state.get("enabled") is False:
            warn("disabled", key, "Already declared but disabled. Review before enabling.")
        try:
            if (entry or saved).get("type") == "skill-project":
                current, pinned = (skill_selection(row) if row else {} for row in (entry, saved))
                present.update(current.keys() | pinned.keys())
                if current != pinned:
                    warn("lock-drift", key, "Selected skills or installation paths differ.")
                for sid in current.keys() | pinned.keys():
                    source = choices[sid][1]["source_url"] if sid in choices and choices[sid][0] == key else None
                    if project and (not source or any(s.get("source_url", source) != source
                                                      for doc in (entry, saved)
                                                      for s in doc.get("selected_skills", []) if s["id"] == sid)):
                        warn("source-migration", key, "Check selected skill locations against this catalog project.")
                for skill in saved.get("selected_skills", []):
                    sid, relative = skill["id"], skill["installed_path"]
                    if not skill_matches(root, relative, skill.get("content_sha256")):
                        warn("hash-drift", sid, "Check the installed skill and its locked content hash.")
            elif (entry or saved).get("type") == "mcp-server" or key in choices:
                present.add(key)
                if any(row.get("config_path", config) != config for row in (entry, saved)):
                    warn("lock-drift", key, "MCP configuration paths differ.")
                block = mcp_managed_block(text, key)
                if saved and (not block or hashlib.sha256(block.encode()).hexdigest() != saved.get("config_sha256")):
                    warn("hash-drift", key, "Check the managed MCP block and its locked hash.")
        except (OSError, ValueError, TypeError, KeyError, RecursionError):
            warn("unsafe-path", key, "Review malformed entries, linked paths or large skill trees manually.")
    present &= choices.keys()
    for members in groups.values():
        overlap = sorted(present & members)
        if len(overlap) > 1:
            warn("overlap", overlap[0], "Check overlapping capabilities: " + ", ".join(overlap))
    return present, issues


def recommend(root: Path, task: str = "", limit: int = 3, include_production_risk: bool = False) -> dict:
    if not 1 <= limit <= 10:
        raise ValueError("Expected limit between 1 and 10")
    root = root.resolve()
    catalog = load_catalog()
    projects = {p["id"]: p for p in catalog["skill_projects"] + catalog["mcp_servers"]}
    choices, groups = {}, {name: set(ids) for name, ids in GROUPS.items()}
    for key, project in projects.items():
        for record in project.get("recommended_skills", [project]):
            choice = record if record is project else dict(record, type="skill")
            choices[record["id"]] = key, choice
            if record.get("exclusive_group"):
                groups.setdefault(record["exclusive_group"], set()).add(record["id"])
    profile, checks = profile_for(root)
    present, issues = inventory(root, projects, choices, groups)
    profile["existing"] = sorted(present)
    stack = set(profile["stack"])
    web = bool(stack & {"vue", "react", "nuxt", "next", "svelte", "@angular/core", "astro"})
    react = bool(stack & {"react", "next"})
    sql = stack & DATABASES.keys()
    browser = sorted(stack & {"@playwright/test", "cypress"}) or ["Existing browser tests or manual checks"]
    suggestions = []
    occupied = set(present)

    def offer(key, reason, alternatives, explicit=False):
        if key not in choices or len(suggestions) >= limit:
            return
        project_id, choice = choices[key]
        members = {key}
        for group in groups.values():
            if key in group:
                members |= group
        if occupied & members or (choice["tier"] == "production-risk" and not (explicit and include_production_risk)):
            return
        occupied.update(members)
        suggestions.append({
            **{k: choice[k] for k in ("id", "name", "type", "impacts", "tier")},
            "project_id": project_id, "reason": reason, "alternatives": alternatives,
            "license_id": choice.get("license_id", projects[project_id]["license_id"]),
        })

    def wants(pattern):
        return bool(re.search(pattern, task, re.I))

    # Risky integrations require one unambiguous, positive deployment request.
    deployment = re.fullmatch(r"\s*(?:please +deploy to|deploy to|请?部署到)\s*(vercel|cloudflare)[.!。！]?\s*", task, re.I)
    if deployment:
        if deployment[1].lower() == "vercel":
            key = "deploy-to-vercel"
        else:
            wrangler = any(detect.exists(root, n) for n in ("wrangler.toml", "wrangler.json", "wrangler.jsonc"))
            key = "cloudflare-wrangler" if wrangler else "cf-cli"
        offer(key, "Explicit provider deployment request. Confirm before use.", ["Existing release workflow"], True)
    if wants(r"core web vitals|首屏优化|页面加载性能|page.load performance"):
        offer("cloudflare-web-perf", "Page-load analysis requested", browser)
    if wants(r"(?:实现|编写|开发|build|implement|create).*mcp\s*(?:server|服务)"):
        offer("mcp-builder", "MCP server development requested", ["Official MCP SDK documentation"])
    if wants(r"\baws\b|boto3") and wants(r"sdk|boto3"):
        if "python" in stack and not wants(r"javascript|typescript|node"):
            offer("aws-sdk-python-usage", "Python project with an AWS SDK task", ["Boto3 documentation"])
        elif "node" in stack:
            offer("aws-sdk-js-v3-usage", "Node project with an AWS SDK task", ["AWS SDK for JavaScript documentation"])
    if wants(r"慢查询|索引优化|数据库|查询优化|\bsql\b|query plan|slow quer"):
        offer("sql-optimizer", "SQL task" + (" with " + ", ".join(sorted(sql)) if sql else ""), ["Database query plan tools"])
    if wants(r"docker|compose|容器"):
        offer("docker-helper", "Container task", ["Docker CLI and Compose checks"])
    if wants(r"跨文件|调用链|影响范围|cross.file|call graph|impact analysis|codegraph"):
        offer("codegraph", "Cross-file navigation or impact analysis", ["IDE references or repository search"])
    if wants(r"devtools|chrome.*(?:trace|performance)|性能追踪|性能剖析"):
        offer("chrome-devtools-mcp", "Browser trace requested", browser)
    if wants(r"persistent browser|playwright.mcp|持久.*浏览器|浏览器.*会话"):
        offer("playwright-mcp", "Persistent browser interaction requested", browser)
    if wants(r"浏览器|端到端|\be2e\b|playwright|browser|end.to.end"):
        offer("playwright-cli", "Browser automation requested", browser)
    if wants(r"根因|排障|调试|debug|root cause|\bbug\b"):
        offer("systematic-debugging", "Fault investigation requested", ["Existing logs and focused tests"])
    if wants(r"依赖文档|版本文档|库文档|context7|library doc|api docs|api\s*文档"):
        offer("context7", "Version-specific library documentation needed", ["Pinned project documentation"])
    if wants(r"安全审计|静态分析|static analysis|semgrep|security audit"):
        offer("semgrep-mcp", "Static analysis requested", ["Project lint and security checks"])
    if wants(r"github.*(?:issue|pr\b|pull request|action|审查)"):
        offer("github-mcp-server", "GitHub collaboration requested", ["GitHub CLI or web client"])
    if wants(r"无障碍|accessibility|界面审查|ui review"):
        offer("web-design-guidelines", "Web interface review requested", ["Browser accessibility inspector"])
    if wants(r"界面设计|设计系统|ui design|design system"):
        offer("ui-ux-pro-max", "UI design guidance requested", ["Project design system"])
    if wants(r"测试驱动|\btdd\b|test.driven"):
        offer("test-driven-development", "Test-driven implementation requested", ["Project test runner"])
    if wants(r"验收|验证|verification|acceptance"):
        offer("verification-before-completion", "Verification requested", checks or ["Project test commands"])
    if react:
        offer("react-best-practices", "React or Next.js in package.json", ["Existing React lint rules"])
    elif web:
        offer("web-design-guidelines", "Web framework in package.json", ["Browser accessibility inspector"])
    if "docker" in stack:
        offer("docker-helper", "Dockerfile or Compose manifest found", ["Docker CLI and Compose checks"])
    if sql:
        offer("sql-optimizer", "Database markers: " + ", ".join(sorted(sql)), ["Database query plan tools"])
    if not suggestions and (stack or profile["ci"]):
        basis = ", ".join(sorted(stack)) or "CI"
        offer("verification-before-completion", f"Review verification evidence for {basis}",
              checks or ["Existing CI checks" if profile["ci"] else "Project test commands"])
    return {"profile": profile, "recommendations": suggestions, "issues": issues, "offline": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."))
    parser.add_argument("--task", default="")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--include-production-risk", action="store_true",
                        help="Allow suggestions for a direct request to deploy to a named provider")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args()
    try:
        report = recommend(args.target, args.task, args.limit, args.include_production_risk)
    except (ValueError, OSError, RuntimeError):
        parser.error("Check target, catalog and limit (1 to 10)")
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print("Offline suggestions only. No upstream checks or installations.")
        for key, value in report["profile"].items():
            print(f"{key}: {', '.join(value) if isinstance(value, list) else value}")
        for row in report["recommendations"]:
            print(f"{row['id']} [{row['project_id']}, {row['tier']}, {row['license_id']}] {row['reason']}")
            print("  Alternatives:", ", ".join(row["alternatives"]))
        for issue in report["issues"]:
            print(f"{issue['code']} [{issue['id']}] {issue['message']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
