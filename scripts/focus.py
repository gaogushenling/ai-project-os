#!/usr/bin/env python3
"""Plan exact local line ranges for project-approved reference material."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re

if __package__:
    from . import context, relay
    from .find_handoffs import MAX_BYTES, safe_text
else:
    import context
    import relay
    from find_handoffs import MAX_BYTES, safe_text


def local_counter():
    """Only use an already provisioned standard o200k_base cache."""
    directory = os.environ.get("TIKTOKEN_CACHE_DIR")
    if not directory:
        raise ValueError("No explicit tokenizer cache")
    url = b"https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken"
    cached = Path(directory) / hashlib.sha1(url, usedforsecurity=False).hexdigest()
    expected = "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"
    if not cached.is_file() or hashlib.sha256(cached.read_bytes()).hexdigest() != expected:
        raise ValueError("Missing or invalid tokenizer data")
    import tiktoken
    encoding = tiktoken.get_encoding("o200k_base")
    return lambda raw: len(encoding.encode_ordinary(raw.decode("utf-8")))


def references(root: Path, selected: list[str], doc: dict) -> set[Path]:
    """A full read always wins when several routes refer to the same file."""
    protected = {root / name for name in (*context.ENTRY, "docs/ai/memory.json")}
    full = protected.copy()
    lookup = set()
    for name in selected:
        route = doc["default"] if name == "default" else doc["routes"][name]
        optional = route.get("lookup", [])
        if not isinstance(optional, list) or any(path not in route["read"] for path in optional):
            raise ValueError("lookup must be a subset of read")
        for item in route["read"]:
            path = relay.routed_file(root, item)
            if item in optional:
                if path in protected:
                    raise ValueError("Protected entry")
                if path.suffix.lower() not in {".md", ".yaml", ".yml"}:
                    raise ValueError("Use a Markdown or YAML reference")
                lookup.add(path)
            else:
                full.add(path)
    return lookup - full


def select_lines(lines: list[bytes], terms: list[str], markdown: bool) -> tuple[list[tuple[int, int]], str]:
    """Conservative outlines, not a YAML parser. Keep preamble and section ancestry."""
    outline = []
    ancestors = []
    in_fence = None
    for index, raw in enumerate(lines):
        line = raw.decode("utf-8-sig").rstrip("\r\n")
        if markdown:
            fence = re.match(r"^ {0,3}(\x60{3,}|~{3,})", line)
            if fence:
                if not in_fence:
                    in_fence = fence[1]
                elif fence[1].startswith(in_fence) and not line[fence.end():].strip():
                    in_fence = None
            heading = not in_fence and re.match(r"^(#{1,6})\s", line)
            if not heading:
                continue
            depth = len(heading[1])
        else:
            if re.match(r"^[\w.-]+:", line):
                depth = 1
            elif re.match(r"^  - id:\s", line):
                depth = 2
            else:
                continue
        while ancestors and ancestors[-1][0] >= depth:
            ancestors.pop()
        outline.append((index, [item[1] for item in ancestors]))
        ancestors.append((depth, len(outline) - 1))

    starts = [pos for pos, _ in outline] + [len(lines)]
    hits = set()
    if not markdown:
        # Keep the metadata preceding the first list of records.
        first = next((parents[-1] for _, parents in outline if parents), None)
        if first is None:
            return [(0, len(lines))], "fallback"
        hits.update(range(first))
    found = set()
    for i, (_, parents) in enumerate(outline):
        section = b"".join(lines[starts[i]:starts[i + 1]]).decode("utf-8").casefold()
        matched = {term for term in terms if term in section}
        if matched:
            found.update(matched)
            hits.update([i, *parents])
            # Include subsections when their parent contains a match.
            for j in range(i + 1, len(outline)):
                if i not in outline[j][1]:
                    break
                hits.add(j)
    if not outline or found != set(terms) or in_fence:
        return [(0, len(lines))], "fallback"
    spans = [(0, starts[0])] if starts[0] else []
    for i in sorted(hits):
        if spans and spans[-1][1] == starts[i]:
            spans[-1] = (spans[-1][0], starts[i + 1])
        else:
            spans.append((starts[i], starts[i + 1]))
    return spans, "matched"


def focus(root: Path, task: str | None, routes: list[str] | None, queries: list[str], count=None) -> dict:
    root = root.resolve(strict=True)
    for text in queries:
        safe_text(text)
    terms = list(dict.fromkeys(q.strip().casefold() for q in queries))
    if not 1 <= len(terms) <= 16:
        raise ValueError("Supply 1–16 search terms")
    route_file = relay.routed_file(root, context.ROUTES)
    source = route_file.read_bytes()
    data = context.plan(root, task, routes, resolve=relay.routed_file, require_gates=relay.RELAY_GATES)
    allowed = references(root, data["routes"], json.loads(source.decode("utf-8-sig"),
                                                        object_pairs_hook=context.unique_keys))
    full_bytes = selected_bytes = full_tokens = selected_tokens = 0
    for item in data["files"]:
        path = relay.routed_file(root, item["path"])
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES or len(raw) != item["bytes"] or b"\0" in raw:
            raise ValueError("Invalid reference file or concurrent change")
        raw.decode("utf-8")
        # Use only LF/CRLF boundaries, keeping terminators in byte and token counts.
        if b"\r" in raw.replace(b"\r\n", b""):
            raise ValueError("Expected LF or CRLF lines")
        lines = raw.splitlines(keepends=True)
        spans, mode = [(0, len(lines))], "full"
        if path in allowed:
            spans, mode = select_lines(lines, terms, path.suffix.lower() == ".md")
        chunks = [b"".join(lines[a:b]) for a, b in spans if a < b]
        item.update(mode=mode, sha256=hashlib.sha256(raw).hexdigest(),
                    ranges=[[a + 1, b] for a, b in spans if a < b],
                    selected_bytes=sum(map(len, chunks)))
        full_bytes += len(raw)
        selected_bytes += item["selected_bytes"]
        if count:
            full_tokens += count(raw)
            selected_tokens += sum(map(count, chunks))
    if route_file.read_bytes() != source:
        raise ValueError("Routing changed")
    return {**data, "selected_bytes": selected_bytes, "omitted_bytes": full_bytes - selected_bytes,
            "selected_estimated_tokens": (selected_bytes + 3) // 4,
            "token_counts": {"encoding": "o200k_base", "full": full_tokens,
                             "selected": selected_tokens, "unit": "per-file vs per-range"} if count else None}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path("."))
    choose = parser.add_mutually_exclusive_group(required=True)
    choose.add_argument("--route", action="append")
    choose.add_argument("--task")
    parser.add_argument("--query", action="append", required=True, help="Literal term, repeat to keep all hits")
    parser.add_argument("--tokenizer", choices=["o200k_base"], help="Requires local tiktoken and TIKTOKEN_CACHE_DIR")
    args = parser.parse_args()
    try:
        count = local_counter() if args.tokenizer else None
    except (ImportError, OSError, ValueError, RuntimeError):
        parser.error("Provide local tiktoken with a verified o200k_base cache or omit --tokenizer")
    try:
        data = focus(args.target, args.task, args.route, args.query, count)
    except (KeyError, TypeError, ValueError, OSError, RuntimeError):
        parser.error("Check query, UTF-8 inputs, routes, gates and lookup declarations")
    print(json.dumps(data, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
