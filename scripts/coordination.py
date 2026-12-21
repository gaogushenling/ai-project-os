"""Optional execution metadata. It conveys responsibility, never permission."""
from __future__ import annotations

import re

EVENTS = ("claim", "delegate", "takeover", "needs_input", "needs_approval", "interrupted", "paused")
EXTRA = {"attempt", "event", "owner", "return_to", "review"}
WAITING = {"needs_input", "needs_approval", "paused"}


def validate(data, safe_text):
    if "attempt" in data and (type(data["attempt"]) is not int or not 1 <= data["attempt"] <= 2**31 - 1):
        raise ValueError("Use a positive execution number up to 2147483647")
    if "owner" in data:
        safe_text(data["owner"])
    if "event" in data:
        if data["event"] not in EVENTS or data["result"] != "pending":
            raise ValueError("Coordination events require a pending result")
        if data["event"] in EVENTS[:3] and not {"attempt", "owner"} <= data.keys():
            raise ValueError("Assigning an owner requires an execution number")
    if "return_to" in data:
        key = data["return_to"]
        safe_text(key)
        if data["result"] != "failed" or key == data["task"] or not re.fullmatch(r"[\w#][\w.#/-]{0,127}", key):
            raise ValueError("Only failed reviews can return work to another task")
    if "review" in data:
        anchor = data["review"]
        if (not isinstance(anchor, dict) or set(anchor) != {"file", "line", "end_line", "sha256"}
                or anchor["file"] not in data["files"] or anchor["sha256"] != data["files"][anchor["file"]]
                or any(type(anchor[k]) is not int for k in ("line", "end_line"))
                or not 1 <= anchor["line"] <= anchor["end_line"] <= 2**31 - 1):
            raise ValueError("A review needs a valid line range and an exact evidence file")


def returns(rows, order, require, position):
    ancestors = {}
    for key in order:
        row = rows[key]
        deps = row["depends_on"]
        ancestors[key] = set(deps).union(*(ancestors[d] for d in deps))
        for target, location in row.pop("_returns").items():
            # A superseded plan may no longer include an older dependency.
            if target not in ancestors[key] and target != row.get("return_to"):
                continue
            require(target in ancestors[key], "A failed review may only return work to its own dependencies")
            dest = rows[target]
            if dest["source"]:
                path, line = position(dest)
                if (path.rsplit("/", 1)[-1], line) > location and dest["status"] == "current":
                    continue
            dest["rework_from"].append(key)
            if dest["status"] == "current":
                dest["status"] = "rework"
