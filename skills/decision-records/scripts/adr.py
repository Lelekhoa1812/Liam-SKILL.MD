#!/usr/bin/env python3
"""Create, lint and index architecture decision records (ADRs) in one folder.

Standard library only (Python 3.8+). No network.

Subcommands:
  new    --dir DIR --title T [--status S] [--supersedes N]
         Writes the next NNNN-slug.md. Refuses to overwrite. With --supersedes it
         also edits the old record: its status line becomes "superseded by NNNN"
         and one "Superseded by" link line is added. Nothing else in the old
         record changes, and the Decision text is never touched.
  lint   --dir DIR [--json] [--strict]
         Read-only. Checks filenames, numbers, required sections, status values,
         ISO dates and the two-way supersession links.
  index  --dir DIR [--json]
         Read-only. Prints a table of number, title, status and date.

Exit codes: 0 clean (warnings allowed unless --strict); 1 findings (errors, or
warnings with --strict); 2 usage error (bad arguments, missing folder, refused
write). Run `adr.py <subcommand> --help` for options.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

RECORD_NAME = re.compile(r"^(\d{4})-([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
META = re.compile(
    r"^\s*(?:[-*+]\s+)?(?:\*\*|__)?(status|date|deciders|supersedes)(?:\*\*|__)?\s*:\s*(.*?)\s*$",
    re.I,
)
SUPERSEDED_BY = re.compile(r"^superseded by\s+\[?(?:adr-?)?(\d{4})(?!\d)", re.I)
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BULLET_PREFIX = re.compile(r"^\s*(?:[-*+]\s+)?")
NEW_STATUSES = ("proposed", "accepted", "rejected", "deprecated")
SIMPLE_STATUSES = set(NEW_STATUSES)
README = "README.md"

# Heading names accepted for each canonical section. Nygard-style and MADR-style
# names both map here. See references/formats.md for the full mapping.
ALIASES = {
    "status": "status",
    "context": "context",
    "context and problem statement": "context",
    "decision": "decision",
    "decision outcome": "decision",
    "options considered": "options",
    "considered options": "options",
    "options": "options",
    "pros and cons of the options": "options",
    "consequences": "consequences",
    "links": "links",
    "more information": "links",
    "decision drivers": "drivers",
    "confirmation": "confirmation",
}

Finding = Tuple[str, str]  # (file name, message)


class UsageError(Exception):
    """Bad arguments or an operation that must not run; maps to exit code 2."""


def fence_mask(lines: List[str]) -> List[bool]:
    """True for each line that sits inside (or is) a fenced code block."""
    mask: List[bool] = []
    fenced = False
    for line in lines:
        if line.lstrip().startswith(("```", "~~~")):
            mask.append(True)
            fenced = not fenced
        else:
            mask.append(fenced)
    return mask


def parse_numbers(value: str) -> List[int]:
    """Numbers named in a Supersedes value. Link targets are removed first so that
    the four digits in a slug such as 0003-use-2024-api.md are not read as numbers."""
    without_targets = re.sub(r"\([^)]*\)", "", value)
    return sorted({int(n) for n in re.findall(r"(?<!\d)(\d{4})(?!\d)", without_targets)})


class Record:
    """One parsed record. Parsing never raises; lint reports what is missing."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.name = path.name
        match = RECORD_NAME.match(path.name)
        self.number: Optional[int] = int(match.group(1)) if match else None
        self.text = path.read_text(encoding="utf-8")
        self.lines = self.text.splitlines()
        self.title: Optional[str] = None
        self.meta: Dict[str, str] = {}
        self.meta_line: Dict[str, int] = {}
        self.sections: Dict[str, List[str]] = {}
        self.section_heads: Dict[str, int] = {}
        self.status_body_line: Optional[int] = None
        self._parse()

    def _parse(self) -> None:
        mask = fence_mask(self.lines)
        seen_h2 = False
        current: Optional[str] = None
        for i, line in enumerate(self.lines):
            if not mask[i]:
                heading = HEADING.match(line)
                if heading:
                    level = len(heading.group(1))
                    label = heading.group(2).strip()
                    if level == 1:
                        current = None
                        if self.title is None:
                            self.title = label
                        continue
                    if level in (2, 3):
                        if level == 2:
                            seen_h2 = True
                        canon = ALIASES.get(label.lower().rstrip(":"), "?" + label.lower())
                        current = canon
                        self.sections.setdefault(canon, [])
                        self.section_heads.setdefault(canon, i)
                        continue
                if current is None and not seen_h2:
                    meta = META.match(line)
                    if meta:
                        key = meta.group(1).lower()
                        self.meta.setdefault(key, meta.group(2).strip(" *_\t"))
                        self.meta_line.setdefault(key, i)
                        continue
            if current is not None:
                self.sections[current].append(line)
                if current == "status" and self.status_body_line is None and line.strip():
                    self.status_body_line = i

    def status_value(self) -> Optional[str]:
        """Lower-cased status, from the Status line or the first line of a Status section."""
        if "status" in self.meta:
            return self.meta["status"].lower()
        if "status" in self.sections:
            for line in self.sections["status"]:
                if line.strip():
                    return re.sub(r"^\s*[-*+]\s+", "", line).strip(" *_`.").lower()
            return ""
        return None

    def superseded_by(self) -> Optional[int]:
        match = SUPERSEDED_BY.match(self.status_value() or "")
        return int(match.group(1)) if match else None


def load_dir(folder: Path) -> Tuple[List[Record], List[str]]:
    """Return parsed records and the names of .md files that break the filename rule."""
    records: List[Record] = []
    invalid: List[str] = []
    for path in sorted(folder.glob("*.md")):
        if path.name.startswith(".") or path.name == README:
            continue
        if RECORD_NAME.match(path.name):
            records.append(Record(path))
        else:
            invalid.append(path.name)
    return records, invalid


def slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug[:60].rstrip("-")


def valid_date(value: str) -> bool:
    if not ISO_DATE.match(value):
        return False
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def check_record(rec: Record, errors: List[Finding], warnings: List[Finding]) -> None:
    f = rec.name
    if rec.title is None:
        errors.append((f, "missing title: a '# ' heading"))
    status = rec.status_value()
    if not status:
        errors.append((f, "missing status: a 'Status:' line or a '## Status' section"))
    elif status not in SIMPLE_STATUSES and rec.superseded_by() is None:
        errors.append((f, f"status '{status}' is not allowed; use proposed, accepted, rejected, "
                          "deprecated, or 'superseded by NNNN'"))
    date = rec.meta.get("date", "")
    if not date:
        errors.append((f, "missing Date line in ISO format YYYY-MM-DD"))
    elif not valid_date(date):
        errors.append((f, f"date '{date}' is not a valid ISO date YYYY-MM-DD"))
    for canon, label in (("context", "Context"), ("decision", "Decision"),
                         ("consequences", "Consequences")):
        if canon not in rec.sections:
            errors.append((f, f"missing {label} section"))
    if "options" not in rec.sections:
        warnings.append((f, "no options-considered section; list the alternatives weighed, "
                            "or state that none were"))
    if status == "accepted":
        deciders = rec.meta.get("deciders", "").strip()
        if not deciders or deciders.startswith("<"):
            warnings.append((f, "accepted record does not name who decided (Deciders line)"))
        if not re.search(r"\]\(|https?://", rec.text):
            warnings.append((f, "accepted record links no evidence (benchmark, incident, audit)"))


def lint_folder(folder: Path) -> Tuple[int, List[Finding], List[Finding]]:
    records, invalid = load_dir(folder)
    errors: List[Finding] = [(name, "filename must match NNNN-slug.md (four digits, "
                                    "lowercase words joined by hyphens)") for name in invalid]
    warnings: List[Finding] = []
    by_number: Dict[int, List[Record]] = {}
    for rec in records:
        if rec.number is not None:
            by_number.setdefault(rec.number, []).append(rec)
    for number, group in sorted(by_number.items()):
        if len(group) > 1:
            for rec in group:
                errors.append((rec.name, f"number {number:04d} is used by {len(group)} files"))
    for rec in records:
        check_record(rec, errors, warnings)

    unique = {n: group[0] for n, group in by_number.items() if len(group) == 1}
    if by_number:
        for n in range(min(by_number), max(by_number) + 1):
            if n not in by_number:
                warnings.append(("(folder)", f"gap: no record numbered {n:04d}"))
    for rec in records:
        if rec.number is None or rec.number not in unique:
            continue
        target = rec.superseded_by()
        if target is not None:
            if target == rec.number:
                errors.append((rec.name, "record is superseded by itself"))
            elif target not in unique:
                errors.append((rec.name, f"superseded by {target:04d}, which does not exist"))
            elif rec.number not in parse_numbers(unique[target].meta.get("supersedes", "")):
                errors.append((rec.name, f"superseded by {target:04d}, but that record's "
                                         "Supersedes line does not name this one"))
        for old in parse_numbers(rec.meta.get("supersedes", "")):
            if old == rec.number:
                errors.append((rec.name, "record supersedes itself"))
            elif old not in unique:
                errors.append((rec.name, f"supersedes {old:04d}, which does not exist"))
            elif unique[old].superseded_by() != rec.number:
                errors.append((rec.name, f"supersedes {old:04d}, but {unique[old].name} is not "
                                         f"marked 'superseded by {rec.number:04d}'"))
    return len(records), errors, warnings


TEMPLATE = """# {number:04d}. {title}

- Status: {status}
- Date: {today}
- Deciders: <names or roles of the people who made the decision>
- Supersedes: {supersedes}

## Context

<The forces behind the decision: technical, business, team and timing pressures. Link the evidence: benchmarks, incidents, audits.>

## Decision

<The decision in one or two sentences, in active voice, for example "We will ...".>

## Options considered

### <Option one>

- Good: <benefit>
- Bad: <cost or risk>

## Consequences

### Good

- <effect>

### Bad

- <effect, including the cost of living with the decision>

## Links

- Evidence: <benchmark, incident, audit or spike, as a link or path>
"""


def superseded_text(old: Record, new_number: int, new_name: str) -> str:
    """The old record's text with only its status line and one link line changed."""
    lines = list(old.lines)
    marker = f"superseded by {new_number:04d}"
    if "status" in old.meta_line:
        index = old.meta_line["status"]
        lines[index] = BULLET_PREFIX.match(lines[index]).group(0) + f"Status: {marker}"
    elif old.status_body_line is not None:
        index = old.status_body_line
        lines[index] = BULLET_PREFIX.match(lines[index]).group(0) + marker
    else:
        raise UsageError(f"cannot find the status line in {old.name}; edit it by hand first")

    link = f"- Superseded by: [{new_number:04d}]({new_name})"
    mask = fence_mask(old.lines)
    if "links" in old.section_heads:
        start = old.section_heads["links"]
        end = len(lines)
        for j in range(start + 1, len(lines)):
            if not mask[j] and HEADING.match(lines[j]) and len(HEADING.match(lines[j]).group(1)) <= 3:
                end = j
                break
        last = start
        for j in range(start + 1, end):
            if lines[j].strip():
                last = j
        lines.insert(last + 1, link)
    else:
        while lines and not lines[-1].strip():
            lines.pop()
        lines += ["", "## Links", "", link]
    return "\n".join(lines) + "\n"


def atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name("." + path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def require_folder(value: str) -> Path:
    folder = Path(value)
    if not folder.is_dir():
        raise UsageError(f"folder does not exist: {value}")
    return folder


def cmd_new(args: argparse.Namespace) -> int:
    folder = require_folder(args.dir)
    title = args.title.strip()
    slug = slugify(title)
    if not slug:
        raise UsageError("title must contain at least one letter or digit")
    if args.status not in NEW_STATUSES:
        raise UsageError("--status must be one of: " + ", ".join(NEW_STATUSES)
                         + " (use --supersedes to mark an old record superseded)")

    records, _invalid = load_dir(folder)
    numbered: Dict[int, List[Record]] = {}
    for rec in records:
        if rec.number is not None:
            numbered.setdefault(rec.number, []).append(rec)
    next_number = max(numbered) + 1 if numbered else 1
    if next_number > 9999:
        raise UsageError("no four-digit numbers left")

    old: Optional[Record] = None
    if args.supersedes is not None:
        if not re.fullmatch(r"\d{1,4}", args.supersedes.strip()):
            raise UsageError("--supersedes takes a record number such as 3 or 0003")
        number = int(args.supersedes)
        group = numbered.get(number, [])
        if not group:
            raise UsageError(f"no record numbered {number:04d} in {args.dir}")
        if len(group) > 1:
            raise UsageError(f"number {number:04d} is used twice; fix the duplicate first")
        old = group[0]
        if old.status_value() != "accepted":
            raise UsageError(f"{old.name} is '{old.status_value()}'; only an accepted record "
                             "can be superseded")

    new_name = f"{next_number:04d}-{slug}.md"
    new_path = folder / new_name
    if new_path.exists():
        raise UsageError(f"refusing to overwrite {new_path}")
    supersedes_line = f"[{old.number:04d}]({old.name})" if old else "none"
    body = TEMPLATE.format(number=next_number, title=title, status=args.status,
                           today=dt.date.today().isoformat(), supersedes=supersedes_line)
    old_text = superseded_text(old, next_number, new_name) if old else None

    with open(new_path, "x", encoding="utf-8") as handle:
        handle.write(body)
    print(f"created {new_path}")
    if old is not None:
        try:
            atomic_write(old.path, old_text)
        except OSError:
            new_path.unlink()
            raise
        print(f"superseded {old.path} by {next_number:04d}")
        if args.status == "proposed":
            print("note: the old record now says superseded while the new one is only proposed; "
                  "accept the new record as soon as the decision is final", file=sys.stderr)
    return 0


def report(errors: List[Finding], warnings: List[Finding], records: int, as_json: bool) -> None:
    if as_json:
        payload = {
            "records": records,
            "errors": [{"file": f, "message": m} for f, m in errors],
            "warnings": [{"file": f, "message": m} for f, m in warnings],
        }
        print(json.dumps(payload, indent=2))
        return
    for f, m in errors:
        print(f"ERROR {f}: {m}")
    for f, m in warnings:
        print(f"WARN  {f}: {m}")
    print(f"{records} record(s), {len(errors)} error(s), {len(warnings)} warning(s)")


def cmd_lint(args: argparse.Namespace) -> int:
    folder = require_folder(args.dir)
    records, errors, warnings = lint_folder(folder)
    report(errors, warnings, records, args.json)
    if errors or (args.strict and warnings):
        return 1
    return 0


def cmd_index(args: argparse.Namespace) -> int:
    folder = require_folder(args.dir)
    records, _invalid = load_dir(folder)
    records.sort(key=lambda r: (r.number is None, r.number or 0, r.name))
    if args.json:
        rows = [{
            "number": f"{r.number:04d}" if r.number is not None else None,
            "title": r.title,
            "status": r.status_value(),
            "date": r.meta.get("date"),
            "file": r.name,
        } for r in records]
        print(json.dumps(rows, indent=2))
        return 0
    print("| Number | Title | Status | Date |")
    print("| --- | --- | --- | --- |")
    for r in records:
        number = f"{r.number:04d}" if r.number is not None else "?"
        title = (r.title or "(untitled)").replace("|", "\\|")
        status = (r.status_value() or "").replace("|", "\\|")
        print(f"| {number} | [{title}]({r.name}) | {status} | {r.meta.get('date', '')} |")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="adr.py",
        description="Create, lint and index architecture decision records in one folder.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="{new,lint,index}")

    p_new = sub.add_parser("new", help="write the next numbered record from the template")
    p_new.add_argument("--dir", required=True, help="existing folder that holds the records")
    p_new.add_argument("--title", required=True, help="short title of the decision")
    p_new.add_argument("--status", default="proposed", help="proposed (default), accepted, "
                                                            "rejected or deprecated")
    p_new.add_argument("--supersedes", metavar="N", help="number of the accepted record this "
                                                         "one replaces; that record is edited")
    p_new.set_defaults(func=cmd_new)

    p_lint = sub.add_parser("lint", help="check the folder; read-only")
    p_lint.add_argument("--dir", required=True, help="folder that holds the records")
    p_lint.add_argument("--json", action="store_true", help="print findings as JSON")
    p_lint.add_argument("--strict", action="store_true", help="treat warnings as findings")
    p_lint.set_defaults(func=cmd_lint)

    p_index = sub.add_parser("index", help="print a table of records; read-only")
    p_index.add_argument("--dir", required=True, help="folder that holds the records")
    p_index.add_argument("--json", action="store_true", help="print the index as JSON")
    p_index.set_defaults(func=cmd_index)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse exits 2 on usage errors and 0 on --help
        return int(exc.code or 0)
    try:
        return args.func(args)
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
