#!/usr/bin/env python3
"""Find migration-number clashes across the main branch and open branches.

Inputs:
  --dir DIR         the migrations folder as it is on the main branch
  --branches FILE   migration names claimed on open branches, one per line, either
                    "<path-or-name>" or "<branch><TAB><path-or-name>"; blank lines and
                    lines starting with '#' are ignored. Use '-' to read standard input.

A migration's number is the run of digits at the start of its file name
("0042_add_index.sql" -> 42). The script reports:

- duplicates: one number used by two different migrations anywhere;
- out of order: a branch migration numbered at or below the highest number on main,
  so it would sort before migrations that have already run;
- placeholders: empty files on main, or names that say placeholder, reserve or noop;
- the next free number, after every number on main and on every branch, padded to
  the width the folder already uses.

Exit codes: 0 no problems, 1 problems found, 2 bad input. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

NUMBER = re.compile(r"^(\d+)(?=[_\-.]|[A-Za-z]|$)")
PLACEHOLDER_NAME = re.compile(r"placeholder|reserve[d]?|no-?op|dummy|skip(ped)?_number", re.I)
IGNORED_SUFFIXES = {".md", ".txt", ".keep", ".gitkeep"}


def parse_number(name: str) -> tuple[int, int] | None:
    """Return (number, digit width) for a migration file name, or None."""
    match = NUMBER.match(PurePosixPath(name).name)
    if not match:
        return None
    digits = match.group(1)
    return int(digits), len(digits)


def read_main(folder: Path) -> tuple[list[str], list[str]]:
    """Return (migration names, placeholder names) from the main-branch folder."""
    names: list[str] = []
    placeholders: list[str] = []
    for path in sorted(folder.iterdir()):
        if path.is_dir() or path.name.startswith(".") or path.suffix in IGNORED_SUFFIXES:
            continue
        names.append(path.name)
        if PLACEHOLDER_NAME.search(path.name) or path.stat().st_size == 0:
            placeholders.append(path.name)
    return names, placeholders


def read_branches(lines: list[str]) -> list[tuple[str, str]]:
    """Return (branch, file name) pairs from the branches list."""
    entries: list[tuple[str, str]] = []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "\t" in line:
            branch, _, name = line.partition("\t")
        else:
            branch, name = "(branch)", line
        entries.append((branch.strip(), PurePosixPath(name.strip()).name))
    return entries


def analyse(main_names: list[str], branch_entries: list[tuple[str, str]], placeholders: list[str]) -> dict:
    problems: list[str] = []
    owners: dict[int, set[str]] = defaultdict(set)
    where: dict[str, set[str]] = defaultdict(set)
    widths: Counter = Counter()
    unnumbered: list[str] = []

    for name in main_names:
        parsed = parse_number(name)
        if parsed is None:
            unnumbered.append(name)
            continue
        owners[parsed[0]].add(name)
        where[name].add("main")
        widths[parsed[1]] += 1
    main_numbers = [parse_number(n)[0] for n in main_names if parse_number(n)]
    main_max = max(main_numbers) if main_numbers else 0
    main_set = set(main_names)

    for branch, name in branch_entries:
        parsed = parse_number(name)
        if parsed is None:
            unnumbered.append(f"{branch}: {name}")
            continue
        owners[parsed[0]].add(name)
        where[name].add(branch)
        widths[parsed[1]] += 1
        if name not in main_set and parsed[0] <= main_max:
            problems.append(
                f"out of order: {name} on {branch} is numbered {parsed[0]}, at or below main's highest "
                f"({main_max}); renumber it before it merges"
            )
        if PLACEHOLDER_NAME.search(name):
            placeholders.append(f"{branch}: {name}")

    for number in sorted(owners):
        names = sorted(owners[number])
        if len(names) > 1:
            located = "; ".join(f"{n} ({', '.join(sorted(where[n]))})" for n in names)
            problems.append(f"duplicate number {number}: {located}")
    for item in placeholders:
        problems.append(f"placeholder migration: {item}; do not reserve numbers with empty migrations")

    highest = max(owners) if owners else 0
    width = widths.most_common(1)[0][0] if widths else 4
    next_free = str(highest + 1).zfill(width)
    return {
        "main_highest": main_max,
        "highest_claimed": highest,
        "next_free": next_free,
        "problems": problems,
        "unnumbered": unnumbered,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Report duplicate, out-of-order and placeholder migration numbers across main and "
        "open branches, and suggest the next free number.",
        epilog="Exit codes: 0 no problems, 1 problems found, 2 bad input. Example branches file line: "
        "'feature/invoices<TAB>db/migrations/0042_add_invoice_index.sql'.",
    )
    parser.add_argument("--dir", required=True, help="migrations folder on the main branch")
    parser.add_argument("--branches", help="file listing migration names on open branches ('-' for stdin)")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)

    folder = Path(args.dir)
    if not folder.is_dir():
        print(f"error: {folder} is not a folder", file=sys.stderr)
        return 2
    lines: list[str] = []
    if args.branches:
        try:
            if args.branches == "-":
                lines = sys.stdin.read().splitlines()
            else:
                lines = Path(args.branches).read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as exc:
            print(f"error: cannot read branches file: {exc}", file=sys.stderr)
            return 2
    else:
        print("warning: no --branches given; numbers claimed on open branches were not checked", file=sys.stderr)

    main_names, placeholders = read_main(folder)
    result = analyse(main_names, read_branches(lines), placeholders)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for problem in result["problems"]:
            print(f"FAIL {problem}")
        for item in result["unnumbered"]:
            print(f"note: no leading number: {item}")
        print(f"highest on main: {result['main_highest']}; highest claimed anywhere: {result['highest_claimed']}")
        print(f"next free number: {result['next_free']}")
    return 1 if result["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
