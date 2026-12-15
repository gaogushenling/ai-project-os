#!/usr/bin/env python3
"""List verified public-source Skill projects and MCP recommendations."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "references" / "recommended-integrations.json"
TIER_ORDER = ["baseline", "scenario", "production-risk"]


def load_catalog() -> dict[str, Any]:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def select_items(
    catalog: dict[str, Any],
    *,
    integration_type: str | None,
    tier: str | None,
    tag: str | None,
    license_kind: str | None,
) -> list[dict[str, Any]]:
    items = [*catalog["skill_projects"], *catalog["mcp_servers"]]
    normalized_tag = tag.lower() if tag else None
    selected = []
    for item in items:
        if integration_type and item["type"] != integration_type:
            continue
        if license_kind and item["license_kind"] != license_kind:
            continue

        # A project-wide tag applies to every skill only if no child defines it.
        # When a child defines it, tier and tag must match that same child.
        skills = item.get("recommended_skills", [])
        candidates = skills or [item]
        if normalized_tag:
            tagged = [entry for entry in candidates if normalized_tag in entry["tags"]]
            if tagged or normalized_tag not in item["tags"]:
                candidates = tagged
        if tier:
            candidates = [entry for entry in candidates if entry["tier"] == tier]
        if candidates:
            selected.append({**item, "recommended_skills": candidates} if skills else item)
    return selected


def render_text(items: list[dict[str, Any]], verified_on: str) -> str:
    lines = [f"Sources reviewed {verified_on}. Recheck before installation."]
    if not items:
        lines.append("No verified recommendations match the filters.")
    for item in items:
        skills = item.get("recommended_skills", [])
        tiers = {entry["tier"] for entry in skills or [item]}
        tier_label = ", ".join(tier for tier in TIER_ORDER if tier in tiers)
        recommendation = skills[0] if len(skills) == 1 else item
        lines.extend([
            f"- {item['name']} [{item['type']} / {tier_label}] (--id {item['id']})",
            f"  When: {recommendation['recommend_when'][0]}",
            f"  Repository: {item['repository_url']}",
            f"  License: {item['license_id']} [{item['license_kind']}] ({item['license_url']})",
        ])
        for skill in skills:
            label = skill["tier"]
            if "license_id" in skill:
                label += f", {skill['license_id']}"
            lines.append(f"  --skill {skill['id']}  {skill['name']} [{label}]")
        for note in item.get("license_notes", []):
            lines.append(f"  {note}")
    lines.append("Nothing was installed or enabled.")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="List verified public-source Skill projects and MCP recommendations."
    )
    parser.add_argument("--type", choices=["skill-project", "mcp-server"])
    parser.add_argument(
        "--tier", choices=["baseline", "scenario", "production-risk"]
    )
    parser.add_argument("--tag", help="Match one exact catalog tag.")
    parser.add_argument(
        "--license-kind", choices=["open-source", "source-available"]
    )
    parser.add_argument("--format", choices=["text", "json"], default="text")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    catalog = load_catalog()
    items = select_items(
        catalog,
        integration_type=args.type,
        tier=args.tier,
        tag=args.tag,
        license_kind=args.license_kind,
    )

    if args.format == "json":
        print(
            json.dumps(
                {
                    "catalog_version": catalog["catalog_version"],
                    "verified_on": catalog["verified_on"],
                    "policy": catalog["policy"],
                    "count": len(items),
                    "items": items,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(render_text(items, catalog["verified_on"]), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
