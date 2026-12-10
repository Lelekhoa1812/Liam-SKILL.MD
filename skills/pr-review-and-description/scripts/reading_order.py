#!/usr/bin/env python3
"""Propose a reading order for a change, so a human reviewer can walk through it.

Reads the changed files of a diff (from `git diff --numstat` output, a file, or a list
of paths) and sorts them into the order a reviewer understands fastest:

  1. contract   schemas, migrations, API specs, public types and interfaces
  2. core       the logic the change is about
  3. wiring     routes, configuration, dependency injection, entry points that call the core
  4. ui         templates, components and styles
  5. tests      tests and fixtures, read against the behaviour above
  6. docs       documentation and changelogs
  7. skim       generated files, lockfiles, snapshots and vendored code: check only that
                they were regenerated, not line by line

Within a group, larger changes come first, because they carry most of the risk. Files
that a reviewer cannot read meaningfully (generated, lockfiles, binary) are flagged so the
walkthrough says how they were produced instead.

Usage:
  git diff --numstat main...HEAD | reading_order.py -
  reading_order.py --numstat diff.txt
  reading_order.py --paths src/a.py src/b.py tests/test_a.py
  reading_order.py --json ...

Exit codes: 0 ok, 2 usage or input error. Standard library only. Runs no git commands.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import PurePosixPath
from typing import List, Optional

GROUPS = ["contract", "core", "wiring", "ui", "tests", "docs", "skim"]
WHY = {
    "contract": "read first: every other file depends on these shapes",
    "core": "the behaviour the change is about",
    "wiring": "how the core is reached: routes, config, entry points",
    "ui": "what a user sees",
    "tests": "check they pin the behaviour above, including the failure paths",
    "docs": "check they match what the code now does",
    "skim": "generated or vendored: confirm how it was produced, do not read line by line",
}

SKIM = [
    r"(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|Cargo\.lock|Gemfile\.lock|go\.sum|composer\.lock|uv\.lock)$",
    r"(^|/)(vendor|third_party|node_modules|dist|build|\.next|__generated__|generated)/",
    r"\.(min\.js|min\.css|map|snap|pb\.go|lock)$",
    r"(_pb2\.py|_pb2_grpc\.py|\.g\.dart|\.generated\.\w+)$",
]
TESTS = [
    r"(^|/)(tests?|__tests__|spec|specs|e2e|cypress|playwright|fixtures|testdata)/",
    r"(^|/)test_[^/]+\.py$", r"_test\.(py|go|rb|exs?)$", r"\.(test|spec)\.[cm]?[jt]sx?$", r"Test\.(java|kt|cs)$",
]
DOCS = [r"\.(md|mdx|rst|adoc|txt)$", r"(^|/)docs?/", r"(^|/)(CHANGELOG|README|LICENSE|NOTICE)[^/]*$"]
CONTRACT = [
    r"(^|/)(migrations?|db/migrate|alembic|schema|schemas|prisma)/", r"\.(sql|proto|graphql|gql|avsc|prisma)$",
    r"(^|/)(openapi|swagger)[^/]*\.(ya?ml|json)$", r"(^|/)(types?|interfaces?|contracts?|models?|dto|entities)(/|\.[a-z]+$)",
    r"\.d\.ts$", r"(^|/)[^/]*(schema|types)\.[a-z]+$",
]
WIRING = [
    r"(^|/)(routes?|router|urls|controllers?|handlers?|cmd|bin|config|settings|di|providers?|middleware)(/|\.[a-z]+$)",
    r"(^|/)(main|index|app|server|cli|wsgi|asgi|setup|manage)\.[a-z]+$",
    r"\.(ya?ml|toml|ini|cfg|conf|env\.example)$", r"(^|/)(Dockerfile|Makefile|Procfile|docker-compose[^/]*)$",
    r"(^|/)\.github/",
]
UI = [r"\.(tsx|jsx|vue|svelte|html|css|scss|sass|less|erb|hbs|njk)$", r"(^|/)(components?|views?|templates?|pages|screens|styles)/"]


def classify(path: str) -> str:
    p = path.replace("\\", "/")
    for group, patterns in (("skim", SKIM), ("tests", TESTS), ("docs", DOCS), ("contract", CONTRACT),
                            ("wiring", WIRING), ("ui", UI)):
        if any(re.search(rx, p, re.IGNORECASE) for rx in patterns):
            return group
    return "core"


def parse_numstat(text: str) -> List[dict]:
    """Parse `git diff --numstat` lines: added<TAB>deleted<TAB>path (binary shows '-')."""
    files = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            raise ValueError(f"line {number} is not numstat output (added<TAB>deleted<TAB>path): {line[:80]!r}")
        added, deleted, path = parts[0], parts[1], "\t".join(parts[2:])
        path = _rename_target(path)
        binary = added == "-" and deleted == "-"
        try:
            size = 0 if binary else int(added) + int(deleted)
        except ValueError as exc:
            raise ValueError(f"line {number}: counts must be numbers or '-': {line[:80]!r}") from exc
        files.append({"path": path, "changed": size, "binary": binary})
    return files


def _rename_target(path: str) -> str:
    """`a/{old => new}/f.py` and `old.py => new.py` both become the new path."""
    brace = re.match(r"^(.*)\{(.*) => (.*)\}(.*)$", path)
    if brace:
        return (brace.group(1) + brace.group(3) + brace.group(4)).replace("//", "/")
    if " => " in path:
        return path.split(" => ", 1)[1]
    return path


def order(files: List[dict]) -> List[dict]:
    out = []
    for item in files:
        group = "skim" if item.get("binary") else classify(item["path"])
        out.append({**item, "group": group})
    out.sort(key=lambda f: (GROUPS.index(f["group"]), -f.get("changed", 0), f["path"]))
    return out


def summary(ordered: List[dict]) -> dict:
    total = sum(f.get("changed", 0) for f in ordered if f["group"] != "skim")
    return {
        "files": len(ordered),
        "reviewable_lines": total,
        "skim_files": [f["path"] for f in ordered if f["group"] == "skim"],
        "no_tests": not any(f["group"] == "tests" for f in ordered) and any(f["group"] in ("core", "contract") for f in ordered),
        "large": total > 400,
    }


def render(ordered: List[dict], info: dict) -> str:
    lines = []
    step = 0
    for group in GROUPS:
        members = [f for f in ordered if f["group"] == group]
        if not members:
            continue
        lines.append(f"{group}: {WHY[group]}")
        for f in members:
            step += 1
            size = "binary" if f.get("binary") else f"{f.get('changed', 0)} lines"
            lines.append(f"  {step}. {f['path']} ({size})")
    lines.append(f"{info['files']} files, {info['reviewable_lines']} reviewable lines")
    if info["no_tests"]:
        lines.append("note: logic changed but no test file changed; ask how the behaviour is pinned")
    if info["large"]:
        lines.append("note: over 400 reviewable lines; consider splitting the walkthrough into sittings")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Propose a reading order for a change.")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("stdin", nargs="?", choices=["-"], help="read numstat output from standard input")
    src.add_argument("--numstat", metavar="FILE", help="a file holding `git diff --numstat` output")
    src.add_argument("--paths", nargs="+", metavar="PATH", help="changed paths, sizes unknown")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)
    try:
        if args.paths:
            files = [{"path": p, "changed": 0, "binary": False} for p in args.paths]
        elif args.numstat:
            with open(args.numstat, encoding="utf-8") as handle:
                files = parse_numstat(handle.read())
        else:
            files = parse_numstat(sys.stdin.read())
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not files:
        print("error: no changed files given", file=sys.stderr)
        return 2
    ordered = order(files)
    info = summary(ordered)
    if args.json:
        print(json.dumps({"order": ordered, **info}, indent=2))
    else:
        print(render(ordered, info))
    return 0


if __name__ == "__main__":
    sys.exit(main())
