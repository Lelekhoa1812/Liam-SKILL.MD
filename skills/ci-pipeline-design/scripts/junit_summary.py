#!/usr/bin/env python3
"""Summarise JUnit XML reports per shard and catch shards that hide missing tests.

Each positional argument is one shard: a JUnit XML file, or a folder whose *.xml
files (searched recursively) together make up that shard. The shard name is the
file or folder name, or NAME when given as NAME=PATH.

For every shard it counts test cases as passed, failed, errored or skipped, and it
reports these problems:
- a shard that ran zero tests (a green zero-test shard usually means a broken
  split, a wrong path or a crashed runner);
- a report that cannot be read or parsed, or a folder with no reports;
- the same test (classname and name) in more than one shard;
- a total that differs from --expected, the count from an unsharded run or listing.

Exit codes: 0 every test passed and no problems, 1 failures, errors or problems,
2 usage error. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path


def shard_files(path: Path) -> list[Path]:
    if path.is_dir():
        return sorted(p for p in path.rglob("*.xml") if p.is_file())
    return [path]


def parse_spec(spec: str) -> tuple[str, Path]:
    if "=" in spec and not Path(spec).exists():
        name, _, raw = spec.partition("=")
        return name, Path(raw)
    path = Path(spec)
    return path.stem if path.is_file() else path.name, path


def case_status(case: ET.Element) -> str:
    tags = {child.tag.split("}")[-1] for child in case}
    if "error" in tags:
        return "errors"
    if "failure" in tags:
        return "failures"
    if "skipped" in tags:
        return "skipped"
    return "passed"


def summarise(shards: list[tuple[str, Path]], expected: int | None) -> dict:
    problems: list[str] = []
    rows: list[dict] = []
    seen: dict[str, set[str]] = defaultdict(set)
    totals = {"tests": 0, "passed": 0, "failures": 0, "errors": 0, "skipped": 0}

    for name, path in shards:
        row = {"shard": name, "tests": 0, "passed": 0, "failures": 0, "errors": 0, "skipped": 0, "failed_tests": []}
        files = shard_files(path)
        if not path.exists():
            problems.append(f"shard {name}: {path} does not exist")
        elif not files:
            problems.append(f"shard {name}: no XML reports in {path}")
        for report in files:
            try:
                root = ET.parse(report).getroot()
            except (ET.ParseError, OSError) as exc:
                problems.append(f"shard {name}: cannot read {report.name}: {exc}")
                continue
            for case in root.iter():
                if case.tag.split("}")[-1] != "testcase":
                    continue
                status = case_status(case)
                row["tests"] += 1
                row[status] += 1
                test_id = f"{case.get('classname', '')}::{case.get('name', '')}"
                seen[test_id].add(name)
                if status in ("failures", "errors"):
                    row["failed_tests"].append(test_id)
        if path.exists() and files and row["tests"] == 0:
            problems.append(f"shard {name}: ran zero tests")
        rows.append(row)
        for key in totals:
            totals[key] += row[key]

    for test_id, owners in sorted(seen.items()):
        if len(owners) > 1:
            problems.append(f"test {test_id} ran in more than one shard: {', '.join(sorted(owners))}")
    if expected is not None and totals["tests"] != expected:
        gap = expected - totals["tests"]
        detail = f"{gap} missing" if gap > 0 else f"{-gap} extra"
        problems.append(f"shards ran {totals['tests']} tests but the unsharded count is {expected} ({detail})")
    return {"shards": rows, "totals": totals, "expected": expected, "problems": problems}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Summarise JUnit XML per shard; flag empty shards, unreadable reports, tests in "
        "two shards and totals that differ from the unsharded count.",
        epilog="Exit codes: 0 all passed and no problems, 1 failures or problems, 2 usage error.",
    )
    parser.add_argument("shards", nargs="+", help="one per shard: FILE, FOLDER or NAME=PATH")
    parser.add_argument("--expected", type=int, help="test count from an unsharded run or listing")
    parser.add_argument("--json", action="store_true", help="print the summary as JSON")
    args = parser.parse_args(argv)
    if args.expected is not None and args.expected < 0:
        parser.error("--expected must be zero or more")

    result = summarise([parse_spec(s) for s in args.shards], args.expected)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{'shard':<20} {'tests':>6} {'pass':>6} {'fail':>6} {'error':>6} {'skip':>6}")
        for row in result["shards"]:
            print(f"{row['shard']:<20} {row['tests']:>6} {row['passed']:>6} {row['failures']:>6} "
                  f"{row['errors']:>6} {row['skipped']:>6}")
        t = result["totals"]
        print(f"{'total':<20} {t['tests']:>6} {t['passed']:>6} {t['failures']:>6} {t['errors']:>6} {t['skipped']:>6}")
        for row in result["shards"]:
            for test_id in row["failed_tests"]:
                print(f"FAILED {row['shard']}: {test_id}")
        for problem in result["problems"]:
            print(f"PROBLEM {problem}")
    bad = result["problems"] or result["totals"]["failures"] or result["totals"]["errors"]
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
