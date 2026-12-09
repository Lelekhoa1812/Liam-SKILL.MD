#!/usr/bin/env python3
"""Choose which CI lanes to run for a list of changed files, falling back to the full lane.

The lane map is JSON:

    {
      "full_lane": "full",
      "always": ["lint"],
      "full_triggers": [".github/**", "**/package-lock.json"],
      "lanes": {
        "docs": ["docs/**", "**/*.md"],
        "api": ["services/api/**", "libs/shared/**"]
      }
    }

Patterns match the whole repository-relative path: '*' stays inside one folder, '?'
is one character, '**/' is any number of folders and a trailing '**' is everything
below. A pattern without a folder ('*.md') matches only at the top level.

The choice is conservative. The output is the full lane when:
- the base revision is missing (--base-missing, or --base empty or all zeros);
- the changed-file list is empty or cannot be read;
- a path is absolute or climbs out of the repository with '..';
- a path matches a full trigger;
- a path matches no lane;
- the lane map is missing, not JSON, or malformed, or anything else goes wrong.

Output: one lane per line (or --json). Reasons for a fallback go to stderr.
Exit codes: 0 a choice was printed (including the fallback), 2 usage error.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


class MapError(ValueError):
    """The lane map is unusable."""


def glob_to_regex(pattern: str) -> re.Pattern:
    out: list[str] = []
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def load_map(text: str) -> dict:
    data = json.loads(text)
    if not isinstance(data, dict):
        raise MapError("lane map must be a JSON object")
    lanes = data.get("lanes")
    if not isinstance(lanes, dict) or not lanes:
        raise MapError("lane map needs a non-empty 'lanes' object")
    for name, patterns in lanes.items():
        if not isinstance(patterns, list) or not patterns or not all(isinstance(p, str) and p for p in patterns):
            raise MapError(f"lane '{name}' must list at least one pattern")
    for key in ("always", "full_triggers"):
        value = data.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) and v for v in value):
            raise MapError(f"'{key}' must be a list of strings")
    full_lane = data.get("full_lane", "full")
    if not isinstance(full_lane, str) or not full_lane:
        raise MapError("'full_lane' must be a non-empty string")
    return {
        "full_lane": full_lane,
        "always": list(data.get("always", [])),
        "full_triggers": [glob_to_regex(p) for p in data.get("full_triggers", [])],
        "lanes": {name: [glob_to_regex(p) for p in pats] for name, pats in lanes.items()},
    }


def normalise(path: str) -> str | None:
    path = path.strip().replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    if not path or path.startswith("/") or re.match(r"^[A-Za-z]:/", path):
        return None
    if ".." in path.split("/"):
        return None
    return path


def choose(changed: list[str], lane_map: dict) -> tuple[list[str], list[str]]:
    """Return (lanes, fallback reasons). Any reason means the full lane."""
    full = lane_map["full_lane"]
    paths = [line for line in (c.strip() for c in changed) if line]
    if not paths:
        return [full], ["no changed files listed; the diff may have failed"]
    selected: set[str] = set()
    for raw in paths:
        path = normalise(raw)
        if path is None:
            return [full], [f"path outside the repository or absolute: {raw}"]
        if any(rx.match(path) for rx in lane_map["full_triggers"]):
            return [full], [f"full trigger matched: {path}"]
        hits = {name for name, rxs in lane_map["lanes"].items() if any(rx.match(path) for rx in rxs)}
        if not hits:
            return [full], [f"no lane claims {path}"]
        selected |= hits
    selected |= set(lane_map["always"])
    return sorted(selected), []


def base_is_missing(base: str | None) -> bool:
    if base is None:
        return False
    stripped = base.strip()
    return not stripped or set(stripped) == {"0"}


def emit(lanes: list[str], reasons: list[str], as_json: bool, full_lane: str) -> None:
    for reason in reasons:
        print(f"ci_scope: falling back to '{full_lane}': {reason}", file=sys.stderr)
    if as_json:
        print(json.dumps({"lanes": lanes, "full": bool(reasons) or lanes == [full_lane], "reasons": reasons}))
    else:
        for lane in lanes:
            print(lane)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Print the CI lanes to run for a list of changed files. Unknown paths, a missing "
        "base revision or any classifier error fall back to the full lane.",
        epilog="Exit codes: 0 a choice was printed (the full-lane fallback included), 2 usage error.",
    )
    parser.add_argument("--map", required=True, help="lane map JSON file")
    parser.add_argument("--changed", default="-", help="file with one changed path per line ('-' for stdin, the default)")
    parser.add_argument("--base", help="base revision used for the diff; empty or all zeros means missing")
    parser.add_argument("--base-missing", action="store_true", help="the base revision could not be found")
    parser.add_argument("--full-lane", default=None, help="name of the full lane if the map cannot be read (default 'full')")
    parser.add_argument("--json", action="store_true", help="print {lanes, full, reasons} as JSON")
    args = parser.parse_args(argv)

    full_lane = args.full_lane or "full"
    try:
        lane_map = load_map(Path(args.map).read_text(encoding="utf-8"))
        full_lane = args.full_lane or lane_map["full_lane"]
        lane_map["full_lane"] = full_lane
        if args.base_missing or base_is_missing(args.base):
            lanes, reasons = [full_lane], ["base revision missing"]
        else:
            if args.changed == "-":
                changed = sys.stdin.read().splitlines()
            else:
                changed = Path(args.changed).read_text(encoding="utf-8").splitlines()
            lanes, reasons = choose(changed, lane_map)
    except Exception as exc:  # any classifier failure must widen, never narrow
        lanes, reasons = [full_lane], [f"classifier error: {exc.__class__.__name__}: {exc}"]
    emit(lanes, reasons, args.json, full_lane)
    return 0


if __name__ == "__main__":
    sys.exit(main())
