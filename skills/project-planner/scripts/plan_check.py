#!/usr/bin/env python3
"""Check a planning folder against the project-planner format.

Standard library only (Python 3.8+). Reads markdown files and writes nothing.

Expected layout (see references/templates.md):

    <folder>/brief.md          why, for whom, goals, non-goals, success measures
    <folder>/requirements.md   ### CAP-nn: requirement headings, each with "shall"
    <folder>/design.md         shared UX and technical decisions and contracts
    <folder>/decisions.md      dated decision log: "- YYYY-MM-DD: decision"
    <folder>/questions.md      "- [open] question" or "- [open, blocking] question"
    <folder>/epics/*.md        "# Epic: title", "Covers: CAP-nn, ...", then
                               "## Story S-<epic>-<n>: title" with "Status:" and "Verify:"

Exit codes: 0 PASS, 1 CONCERNS (warnings only), 3 FAIL (errors), 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

REQUIRED_FILES = ["brief.md", "requirements.md", "design.md", "decisions.md", "questions.md"]
STATUSES = {"draft", "ready", "built", "done"}
MAX_STORIES_PER_EPIC = 8

CAP_HEADING = re.compile(r"^### (CAP-\d{2,}):\s*(.+?)\s*$")
EPIC_TITLE = re.compile(r"^# Epic:\s*(.+?)\s*$")
COVERS = re.compile(r"^Covers:\s*(.+?)\s*$")
STORY_HEADING = re.compile(r"^## Story (S-[A-Za-z0-9-]+):\s*(.+?)\s*$")
STATUS_LINE = re.compile(r"^Status:\s*(\S+)\s*$")
VERIFY_LINE = re.compile(r"^Verify:\s*(.+?)\s*$")
QUESTION = re.compile(r"^- \[(open|answered)(,\s*blocking)?\]\s+(.+?)\s*$")
DECISION = re.compile(r"^- \d{4}-\d{2}-\d{2}:\s+\S")
CAP_ID = re.compile(r"\bCAP-\d{2,}\b")
HOME_PATH = re.compile(r"/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/|[A-Za-z]:\\Users\\")


@dataclass
class Report:
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    summary: Dict[str, int] = field(default_factory=dict)

    def error(self, where: str, msg: str) -> None:
        self.errors.append(f"{where}: {msg}")

    def warn(self, where: str, msg: str) -> None:
        self.warnings.append(f"{where}: {msg}")

    @property
    def verdict(self) -> str:
        if self.errors:
            return "FAIL"
        if self.warnings:
            return "CONCERNS"
        return "PASS"


def _sections(lines: List[str], level_pattern: str) -> List[tuple]:
    """Split lines into (heading_match, body_lines) at headings that match level_pattern."""
    heading = re.compile(level_pattern)
    out: List[tuple] = []
    current: Optional[tuple] = None
    for line in lines:
        match = heading.match(line)
        if match:
            current = (match, [])
            out.append(current)
        elif line.startswith("## ") or line.startswith("# ") or line.startswith("### "):
            current = None
        elif current is not None:
            current[1].append(line)
    return out


def _requirements(path: Path, rep: Report) -> Dict[str, str]:
    caps: Dict[str, str] = {}
    lines = path.read_text(encoding="utf-8").splitlines()
    for match, body in _sections(lines, r"^### (CAP-\d{2,}):\s*(.+?)\s*$"):
        cap_id = match.group(1)
        if cap_id in caps:
            rep.error(path.name, f"{cap_id} is defined more than once")
            continue
        caps[cap_id] = match.group(2)
        if not any("shall" in line for line in body):
            rep.warn(path.name, f"{cap_id} has no line with 'shall'; write the requirement as 'The system shall ...'")
    if not caps:
        rep.error(path.name, "no '### CAP-nn: title' requirements are defined")
    return caps


def _questions(path: Path, rep: Report) -> None:
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.startswith("- "):
            continue
        match = QUESTION.match(line)
        if not match:
            rep.warn(f"{path.name}:{number}", "question line is not '- [open] ...' or '- [answered] ...'")
            continue
        state, blocking, text = match.group(1), match.group(2), match.group(3)
        if state == "open" and blocking:
            rep.warn(f"{path.name}:{number}", f"open blocking question: {text}")


def _decisions(path: Path, rep: Report) -> None:
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.startswith("- ") and not DECISION.match(line):
            rep.warn(f"{path.name}:{number}", "decision line should start with a date, e.g. '- 2026-01-31: decision'")


def _epic(path: Path, caps: Dict[str, str], seen_story_ids: Dict[str, str], covered: set, rep: Report) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = None
    covers_ids: List[str] = []
    covers_seen = False
    for line in lines:
        if title is None and EPIC_TITLE.match(line):
            title = EPIC_TITLE.match(line).group(1)
        if COVERS.match(line):
            covers_seen = True
            value = COVERS.match(line).group(1)
            leftover = CAP_ID.sub("", value).replace(",", "").replace(" ", "")
            if leftover:
                rep.error(path.name, f"'Covers:' holds text other than CAP-nn ids: '{leftover}'")
            covers_ids = CAP_ID.findall(value)
    if title is None:
        rep.error(path.name, "missing '# Epic: title' line")
        title = path.stem
    if not covers_seen or not covers_ids:
        rep.error(path.name, "missing 'Covers: CAP-nn, ...' line")
    for cap_id in covers_ids:
        if cap_id not in caps:
            rep.error(path.name, f"'Covers:' names {cap_id}, which requirements.md does not define")
        covered.add(cap_id)
    if re.search(r"\band\b", title, re.IGNORECASE):
        rep.warn(path.name, f"epic title '{title}' joins two things with 'and'; check it is one capability a user can see working alone")

    stories = _sections(lines, r"^## Story (S-[A-Za-z0-9-]+):\s*(.+?)\s*$")
    if not stories:
        rep.warn(path.name, "epic has no '## Story S-<epic>-<n>: title' sections")
    if len(stories) > MAX_STORIES_PER_EPIC:
        rep.warn(path.name, f"epic has {len(stories)} stories; more than {MAX_STORIES_PER_EPIC} usually means it should be split")
    for match, body in stories:
        story_id = match.group(1)
        if story_id in seen_story_ids:
            rep.error(path.name, f"{story_id} is also defined in {seen_story_ids[story_id]}")
        seen_story_ids[story_id] = path.name
        status = None
        verify = None
        for line in body:
            if status is None and STATUS_LINE.match(line):
                status = STATUS_LINE.match(line).group(1)
            if verify is None and VERIFY_LINE.match(line):
                verify = VERIFY_LINE.match(line).group(1)
        if status is None:
            rep.error(f"{path.name} {story_id}", "missing 'Status:' line")
        elif status not in STATUSES:
            rep.error(f"{path.name} {story_id}", f"Status '{status}' is not one of {sorted(STATUSES)}")
        if not verify:
            rep.error(f"{path.name} {story_id}", "missing 'Verify:' line; state how a person checks the story end to end")


def check_plan(root: Path) -> Report:
    rep = Report()
    if not root.is_dir():
        rep.error(str(root), "planning folder does not exist")
        return rep

    for name in REQUIRED_FILES:
        if not (root / name).is_file():
            rep.error(name, "required file is missing")
    epic_files = sorted((root / "epics").glob("*.md")) if (root / "epics").is_dir() else []
    if not epic_files:
        rep.error("epics/", "no epic files (epics/*.md) found")

    caps: Dict[str, str] = {}
    if (root / "requirements.md").is_file():
        caps = _requirements(root / "requirements.md", rep)
    if (root / "questions.md").is_file():
        _questions(root / "questions.md", rep)
    if (root / "decisions.md").is_file():
        _decisions(root / "decisions.md", rep)

    covered: set = set()
    seen_story_ids: Dict[str, str] = {}
    for epic in epic_files:
        _epic(epic, caps, seen_story_ids, covered, rep)
    for cap_id in caps:
        if epic_files and cap_id not in covered:
            rep.warn("requirements.md", f"{cap_id} is not covered by any epic")

    for md in sorted(root.rglob("*.md")):
        for number, line in enumerate(md.read_text(encoding="utf-8").splitlines(), start=1):
            if HOME_PATH.search(line):
                rep.error(f"{md.relative_to(root)}:{number}", "contains a local home-directory path")

    rep.summary = {
        "requirements": len(caps),
        "epics": len(epic_files),
        "stories": len(seen_story_ids),
        "covered_requirements": len(covered & set(caps)),
    }
    return rep


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check a planning folder: PASS, CONCERNS or FAIL.")
    parser.add_argument("folder", help="the planning folder, for example planning/<slug>")
    parser.add_argument("--json", action="store_true", help="print a JSON report")
    args = parser.parse_args(argv)

    rep = check_plan(Path(args.folder))
    verdict = rep.verdict
    if args.json:
        print(json.dumps({"verdict": verdict, "summary": rep.summary, "errors": rep.errors, "warnings": rep.warnings}, indent=2))
    else:
        for line in rep.errors:
            print(f"ERROR {line}")
        for line in rep.warnings:
            print(f"WARN  {line}")
        counts = ", ".join(f"{key} {value}" for key, value in rep.summary.items())
        print(f"{verdict}: {len(rep.errors)} error(s), {len(rep.warnings)} warning(s); {counts}")
    return {"PASS": 0, "CONCERNS": 1, "FAIL": 3}[verdict]


if __name__ == "__main__":
    sys.exit(main())
