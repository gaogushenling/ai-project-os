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
from typing import NamedTuple
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import detect
from _common import matches_tree_hash, plain_target, skill_selection
from install_project_integration import combined_skill_hash
from list_recommended_integrations import load_catalog
from validate_project_os import local_mcp_issue, mcp_managed_block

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


# Merge from right to left. npm optionalDependencies overrides a same-name dependency.
NODE_FIELDS = ("optionalDependencies", "dependencies", "devDependencies", "peerDependencies")
TEST_TOOLS = {"@playwright/test", "cypress", "pytest", "vitest", "jest"}
MAX_GRAPH_WEIGHT = 8 * detect.MAX_BYTES


class Manifest(NamedTuple):
    """Internal only. Never emit package names or version specifiers from the target."""

    source: Path
    package: str = ""
    dependencies: dict[str, str] | None = None
    stack: tuple[str, ...] = ()
    status: str = "marker"
    npm_lock: str | None = None


def node_sections(data):
    sections = {field: data[field] for field in NODE_FIELDS if field in data}
    if any(not isinstance(items, dict) or not all(isinstance(v, str) for v in items.values())
           for items in sections.values()):
        raise ValueError("Invalid Node dependencies")
    return {k: v for k, v in sections.items() if v}


def npm_lock(root, source, sections):
    """Compare local root declarations only. A parent workspace lock may cover this package."""
    try:
        path = plain_target(root, source.with_name("package-lock.json"))
        if not path.exists():
            return None
        lock = json.loads(detect.read_small(path), object_pairs_hook=detect.unique_keys)
        if not isinstance(lock, dict) or lock.get("lockfileVersion") not in (2, 3):
            return "unchecked"
        pinned = lock["packages"][""]
        if not isinstance(pinned, dict):
            return "unchecked"
        return "match" if node_sections(pinned) == sections else "drift"
    except (OSError, KeyError, ValueError, TypeError, RecursionError):
        return "unchecked"


def python_name(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def package_info(root, relative, text):
    name = relative.name
    if name == "package.json":
        data = json.loads(text, object_pairs_hook=detect.unique_keys)
        if not isinstance(data, dict):
            raise ValueError
        sections = node_sections(data)
        deps = {key: value for field in reversed(NODE_FIELDS)
                for key, value in sections.get(field, {}).items()}
        return data.get("name", ""), deps, npm_lock(root, relative, sections)
    if name in ("pyproject.toml", "requirements.txt"):
        project = tomllib.loads(text).get("project", {}) if name == "pyproject.toml" else {}
        lines = project.get("dependencies", []) if name == "pyproject.toml" else text.splitlines()
        if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
            raise ValueError
        deps = {}
        for line in lines:
            # Ignore options, URLs and paths. The name alone is only a candidate link.
            match = re.match(r"^\s*([A-Za-z0-9][\w.-]*)(?=\s|\[|[~=<>!;@]|$)", line)
            if match:
                deps[python_name(match[1])] = line[match.end():].strip()
        return python_name(project.get("name", "")), deps, None
    if name == "pom.xml":
        if "<!DOCTYPE" in text or "<!ENTITY" in text:
            raise ValueError
        project = ET.fromstring(text)
        if project.tag.split("}")[-1] != "project":
            raise ValueError
        group = project.findtext("{*}groupId") or project.findtext("{*}parent/{*}groupId") or ""
        artifact = project.findtext("{*}artifactId") or ""
        deps = {}
        for child in project.findall("{*}dependencies/{*}dependency"):
            owner, key = child.findtext("{*}groupId"), child.findtext("{*}artifactId")
            if owner and key:
                deps[f"{owner.strip()}:{key.strip()}"] = ""
        package = f"{group.strip()}:{artifact.strip()}" if group and artifact else ""
        return package, deps, None
    if name.startswith("build.gradle"):
        return "", dict.fromkeys(re.findall(r"""(?m)^\s*\w+\s*\(?\s*["'][\w.-]+:([\w.-]+)[:'"]""", text), ""), None
    images = re.findall(r'(?m)^\s*image:\s*["\x27]?([\w-]+)(?=[:@\s"\x27]|$)', text)
    return "", dict.fromkeys(images, ""), None


def analyze_marker(root, source, language, remaining):
    if source.name in {"Dockerfile", "schema.sql", "pytest.ini", "setup.py", "setup.cfg"}:
        return Manifest(source, stack=(language,))
    try:
        marker = plain_target(root, source)
        if marker.stat().st_size > remaining:
            return Manifest(source, stack=(language,), status="limited")
        package, deps, lock = package_info(root, source, detect.read_small(marker))
        if not isinstance(package, str):
            raise ValueError
    except (OSError, ValueError, TypeError, RecursionError, AttributeError, ET.ParseError):
        return Manifest(source, stack=(language,), status="unreadable")
    names = {key.rsplit(":", 1)[-1] for key in deps} if source.name == "pom.xml" else set(deps)
    stack = {language} | (names & TEST_TOOLS)
    if language == "node":
        stack.update(names & detect.FRAMEWORKS)
    if language == "java" and any(name.startswith("spring-boot-starter") for name in names):
        stack.add("spring-boot")
    stack.update(db for db, packages in DATABASES.items() if names & packages)
    if len(deps) > 4096:
        return Manifest(source, stack=tuple(sorted(stack)), status="limited", npm_lock=lock)
    return Manifest(source, package, deps, tuple(sorted(stack)), "parsed", lock)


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
    kinds = {"node": "node", "python": "python", "maven": "java", "compose": "docker"}
    markers = {Path(f["source"]): kinds[f["kind"]] for f in data["evidence"] if f["kind"] in kinds}
    for base in detect.directories(root, []):
        if in_sample(base.relative_to(root)):
            continue
        for marker in ("Dockerfile", "build.gradle", "build.gradle.kts", "schema.sql"):
            if detect.exists(base, marker):
                language = {"Dockerfile": "docker", "schema.sql": "sql"}.get(marker, "java")
                markers[(base / marker).relative_to(root)] = language
    # Retain only a bounded set of dependency strings across a multi-repository workspace.
    manifests, remaining = [], MAX_GRAPH_WEIGHT
    for source, language in sorted(markers.items()):
        item = analyze_marker(root, source, language, remaining)
        manifests.append(item)
        if item.dependencies is not None:
            remaining -= len(item.package) + sum(128 + len(k) + len(v) for k, v in item.dependencies.items())
    evidence = {path.name for path in markers}
    if "python" not in markers.values() and has_python_scripts(root):
        manifests.append(Manifest(Path("scripts/*.py"), stack=("python",)))
        evidence.add("scripts/*.py")
    stack = {name for item in manifests for name in item.stack}
    profile = {"stack": sorted(stack), "evidence": sorted(evidence), "repositories": len(data["repositories"]),
               "ci": any(f["kind"] == "ci" for f in data["evidence"])}
    # Detector emits canonical executable names, never project-provided arguments.
    checks = sorted({c["command"] for c in data["commands"] if c["name"] == "test"})
    return profile, checks, manifests


def relative_path(value):
    if not isinstance(value, str) or PureWindowsPath(value).anchor or ":" in value or not value.isprintable():
        raise ValueError("Invalid relative path")
    parts = value.replace("\\", "/").split("/")
    if any(not part or part.endswith((" ", ".")) or part.casefold() == ".git" for part in parts):
        raise ValueError("Expected plain project-relative components")
    return Path(*parts)


def local_file(root, relative):
    return plain_target(root, relative_path(relative))


def valid_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def skill_matches(root, relative, expected, *, folder=".agents/skills", skill_id=None, lock=None):
    """Only inspect a direct skill installation in the configured folder."""
    path = relative_path(relative)
    if path.parent != relative_path(folder) or (skill_id is not None and path.name != skill_id):
        raise ValueError("Unexpected skill installation")
    marker = plain_target(root, path / "SKILL.md")
    if not valid_digest(expected):
        return False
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
    return matches_tree_hash(marker.parent, expected, lock=lock)


def inventory(root, projects, choices, groups):
    issues, present = [], set()
    health = {"skill_hashes_matched": 0, "mcp_hashes_matched": 0, "mcp_local_artifact_locks": 0,
              "upstream": "unchecked", "runtime": "unchecked"}

    def warn(code, key, message):
        safe_id = key if key in projects or key in choices else "project"
        issues.append({"code": code, "id": safe_id, "message": message})

    def check_versions(key, entry, saved):
        if any(field in entry and entry[field] != saved.get(field)
               for field in ("version", "revision")):
            warn("version-drift", key, "Declared version or revision differs from the lock. Review both locally.")

    def read_manifest(name):
        try:
            path = local_file(root, "docs/ai/" + name)
            if not path.exists():
                return {}, {}
            doc = json.loads(detect.read_small(path), object_pairs_hook=detect.unique_keys)
            entries = doc["capabilities"]
            if (doc.get("schema_version") != 1 or not isinstance(entries, list)
                    or not all(isinstance(e["id"], str) and e["id"].strip() for e in entries)):
                raise ValueError
            indexed = {e["id"]: e for e in entries}
            if len(indexed) != len(entries):
                warn("lock-drift", "", "Duplicate capability IDs in " + name)
                return {}, {}
            return doc, indexed
        except (OSError, TypeError, KeyError, ValueError, RecursionError):
            warn("invalid-data", "", "Cannot safely inspect " + name)
            return {}, {}

    manifest, entries = read_manifest("capabilities.json")
    lock, locks = read_manifest("capabilities.lock.json")
    health.update(declarations=len(entries), locks=len(locks))
    if bool(manifest) != bool(lock):
        warn("lock-drift", "", "Missing manifest or lock file.")
    config = manifest.get("mcp_config", ".codex/config.toml")
    folder = manifest.get("skill_directory", ".agents/skills")
    def aligned(key):
        return key in entries and key in locks and all(
            entries[key].get(field) == locks[key].get(field) for field in ("type", "source_url", "license_id")
        )

    servers_to_check = {key for key in entries.keys() | locks.keys()
                        if any(doc.get(key, {}).get("type") == "mcp-server" for doc in (entries, locks))}
    approved = {key for key in servers_to_check if aligned(key) and valid_digest(locks[key].get("config_sha256"))
                and all(doc[key].get("config_path", config) == config for doc in (entries, locks))}
    text, configured = "", {}
    try:
        if relative_path(config).suffix.lower() != ".toml":
            raise ValueError
        path = local_file(root, config)
        if (not servers_to_check or approved) and path.is_file():
            config_text = detect.read_small(path).replace("\r\n", "\n")
            servers = tomllib.loads(config_text).get("mcp_servers", {})
            if not isinstance(servers, dict):
                raise ValueError
            text = config_text
            for name, server in servers.items():
                key = ALIASES.get(name, name)
                if key in configured:
                    warn("overlap", key, "Two MCP tables refer to the same catalog capability.")
                if not isinstance(server, dict):
                    warn("invalid-config", key, "Expected a server configuration table.")
                    continue
                configured[key] = server
                present.add(key)
                if server.get("enabled") is False and key not in entries:
                    warn("disabled", key, "MCP configuration is disabled. Review before enabling.")
                args = server.get("args", [])
                if isinstance(args, list) and any(isinstance(a, str) and a.endswith("@latest") for a in args):
                    warn("floating-version", key, "A launch argument uses @latest. A config hash cannot pin that package.")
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
        check_versions(key, entry, saved)
        kind = (entry or saved).get("type")
        # The catalog describes a server. A project may pin a local release artifact
        # instead of managing its client configuration through the installer.
        if project and kind != project["type"] and not (kind == "mcp-local" and project["type"] == "mcp-server"):
            warn("invalid-data", key, "Declared type disagrees with the bundled catalog.")
        if not aligned(key):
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
            if kind == "skill-project":
                current, pinned = (skill_selection(row) if row else {} for row in (entry, saved))
                present.update(current.keys() | pinned.keys())
                if current != pinned:
                    warn("lock-drift", key, "Selected skills or installation paths differ.")
                selected = saved.get("selected_skills", [])
                declared = {s["id"]: s for s in entry.get("selected_skills", [])}
                locked = {s["id"]: s for s in selected}
                for sid in sorted(current.keys() | pinned.keys()):
                    sources = [row["source_url"] for row in (declared.get(sid, {}), locked.get(sid, {}))
                               if "source_url" in row]
                    if len(sources) == 2 and sources[0] != sources[1]:
                        warn("lock-drift", key, "Selected skill source differs from the lock.")
                    if not project:
                        continue
                    if sid not in choices:
                        warn("catalog-unlisted", key, "A selected skill is outside this catalog. Review its source manually.")
                        continue
                    owner, candidate = choices[sid]
                    if owner != key or any(source != candidate["source_url"] for source in sources):
                        warn("source-migration", key, "Check selected skill locations against this catalog project.")
                revisions = {s["revision"] for s in selected if isinstance(s.get("revision"), str)}
                if len(revisions) > 1:
                    warn("mixed-revisions", key, "Skills in this collection have different source revisions.")
                if revisions and "revision" in saved:
                    expected = "mixed" if len(revisions) > 1 else next(iter(revisions))
                    if saved["revision"] != expected and all(s.get("revision") for s in selected):
                        warn("version-drift", key, "Collection and selected skill revision metadata disagree.")
                if not aligned(key) or current != pinned:
                    continue
                portable = any("portable_sha256" in s for s in selected)
                if ("content_sha256" in saved or portable) and (
                        not all(valid_digest(s.get("content_sha256")) for s in selected)
                        or combined_skill_hash(selected) != saved.get("content_sha256")):
                    warn("hash-drift", key, "The collection hash disagrees with the selected skill hashes.")
                    continue
                for skill in selected:
                    sid, relative = skill["id"], skill["installed_path"]
                    check_versions(sid, declared.get(sid, {}), skill)
                    if skill_matches(root, relative, skill.get("content_sha256"),
                                     folder=folder, skill_id=sid, lock=skill):
                        health["skill_hashes_matched"] += 1
                    else:
                        warn("hash-drift", sid, "Check the installed skill and its locked content hash.")
            elif kind == "mcp-local":
                present.add(key)
                if not aligned(key):
                    continue
                issue = local_mcp_issue(entry, saved)
                if issue:
                    warn(issue[0], key, issue[1])
                else:
                    # No artifact bytes or executables are accessed during inventory.
                    health["mcp_local_artifact_locks"] += 1
            elif kind == "mcp-server" or key in choices:
                present.add(key)
                if any(row.get("config_path", config) != config for row in (entry, saved)):
                    warn("lock-drift", key, "MCP configuration paths differ.")
                if key not in approved:
                    if saved and not valid_digest(saved.get("config_sha256")):
                        warn("hash-drift", key, "Expected a valid locked MCP configuration digest.")
                    continue
                block = mcp_managed_block(text, key) if key in configured else None
                if isinstance(state, dict) and isinstance(state.get("enabled"), bool):
                    active = configured.get(key, {}).get("enabled")
                    if active is not state["enabled"]:
                        warn("state-drift", key, "Manifest enablement is not confirmed by the MCP table.")
                if saved:
                    if block and hashlib.sha256(block.encode()).hexdigest() == saved.get("config_sha256"):
                        health["mcp_hashes_matched"] += 1
                    else:
                        warn("hash-drift", key, "Check the managed MCP block and its locked hash.")
        except (OSError, ValueError, TypeError, KeyError, RecursionError):
            warn("unsafe-path", key, "Review malformed entries, linked paths or large skill trees manually.")
    present &= choices.keys()
    for members in groups.values():
        overlap = sorted(present & members)
        if len(overlap) > 1:
            warn("overlap", overlap[0], "Check overlapping capabilities: " + ", ".join(overlap))
    return present, issues, health


def inspect_project(root: Path, task: str = "", limit: int = 3, include_production_risk: bool = False):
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
    profile, checks, manifests = profile_for(root)
    present, issues, health = inventory(root, projects, choices, groups)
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
    report = {"profile": profile, "recommendations": suggestions, "issues": issues,
              "health": health, "offline": True}
    return report, manifests


def recommend(root: Path, task: str = "", limit: int = 3, include_production_risk: bool = False) -> dict:
    report, _ = inspect_project(root, task, limit, include_production_risk)
    return report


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
