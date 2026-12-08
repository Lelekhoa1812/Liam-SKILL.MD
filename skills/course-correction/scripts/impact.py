#!/usr/bin/env python3
"""List every requirement, epic and story that a changed ID touches.

Given a project-planner planning folder and one ID that changed, this prints
where that ID is defined and every place that refers to it, so the impact of a
change is read from the files and not guessed.

    CAP-nn            a requirement ID from requirements.md
    S-<epic>-<n>      a story ID from an epic file

For a CAP-nn the report lists the epics whose "Covers:" line names it, every
story in those epics (they must be re-checked), any other story whose text
names it, and any other line in the folder that names it. For an S-... ID it
lists the owning epic, the requirements that epic covers, and every other place
that names the story. Stories whose Status is built or done are flagged,
because they are the ones a change may force back open.

Standard library only (Python 3.8+). Reads files and writes nothing: no network,
no --out, no edits.

Exit codes: 0 references or a definition were found, 1 the ID is not defined
and not referenced anywhere (check the spelling), 2 usage error, 3 the folder
is not a readable planning folder.

Run: python3 impact.py <planning-folder> <CAP-nn | S-<epic>-<n>> [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

CAP_ID_RE = re.compile(r"^CAP-\d{2,}$")
STORY_ID_RE = re.compile(r"^S-[A-Za-z0-9-]+$")
CAP_IN_TEXT = re.compile(r"CAP-\d{2,}")
CAP_HEADING = re.compile(r"^### (CAP-\d{2,}):\s*(.+?)\s*$")
EPIC_TITLE = re.compile(r"^# Epic:\s*(.+?)\s*$")
COVERS = re.compile(r"^Covers:\s*(.+?)\s*$")
STORY_HEADING = re.compile(r"^## Story (S-[A-Za-z0-9-]+):\s*(.+?)\s*$")
STATUS_LINE = re.compile(r"^Status:\s*(\S+)\s*$")
ANY_HEADING = re.compile(r"^#{1,6}\s")
BUILT_OR_DONE = {"built", "done"}


@dataclass
class Story:
    id: str
    title: str
    file: str
    start: int
    end: int
    status: Optional[str] = None


@dataclass
class Epic:
    file: str
    title: str
    covers: List[str] = field(default_factory=list)
    stories: List[Story] = field(default_factory=list)

    def story_at(self, line_no: int) -> Optional[Story]:
        for story in self.stories:
            if story.start <= line_no <= story.end:
                return story
        return None


@dataclass
class Hit:
    file: str
    line: int
    kind: str  # defined | covers | story | epic | other
    story: Optional[str]
    text: str


def _read_lines(path: Path) -> List[str]:
    return path.read_text(encoding="utf-8").splitlines()


def parse_epic(path: Path, rel: str) -> Epic:
    lines = _read_lines(path)
    epic = Epic(file=rel, title=path.stem)
    current: Optional[Story] = None
    for number, line in enumerate(lines, start=1):
        story_match = STORY_HEADING.match(line)
        if story_match:
            if current is not None:
                current.end = number - 1
            current = Story(story_match.group(1), story_match.group(2), rel, number, len(lines))
            epic.stories.append(current)
            continue
        if ANY_HEADING.match(line):
            if current is not None:
                current.end = number - 1
            current = None
        if current is not None and current.status is None:
            status_match = STATUS_LINE.match(line)
            if status_match:
                current.status = status_match.group(1)
        title_match = EPIC_TITLE.match(line)
        if title_match and epic.title == path.stem:
            epic.title = title_match.group(1)
        covers_match = COVERS.match(line)
        if covers_match and not epic.covers:
            epic.covers = CAP_IN_TEXT.findall(covers_match.group(1))
    return epic


def _valid_id(value: str) -> Optional[str]:
    if CAP_ID_RE.match(value):
        return "cap"
    if STORY_ID_RE.match(value):
        return "story"
    return None


def _pattern(target: str) -> "re.Pattern[str]":
    return re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(target) + r"(?![A-Za-z0-9_-])")


def analyse(folder: Path, target: str, kind: str) -> dict:
    rel_paths = sorted(p for p in folder.rglob("*.md") if p.is_file() and not any(part.startswith(".") for part in p.relative_to(folder).parts))
    epics: Dict[str, Epic] = {}
    for path in rel_paths:
        rel = path.relative_to(folder).as_posix()
        if rel.startswith("epics/"):
            epics[rel] = parse_epic(path, rel)

    cap_title = None
    cap_defined_line = None
    requirements = folder / "requirements.md"
    if requirements.is_file():
        for number, line in enumerate(_read_lines(requirements), start=1):
            match = CAP_HEADING.match(line)
            if match and match.group(1) == target and cap_defined_line is None:
                cap_title, cap_defined_line = match.group(2), number

    pattern = _pattern(target)
    hits: List[Hit] = []
    for path in rel_paths:
        rel = path.relative_to(folder).as_posix()
        epic = epics.get(rel)
        for number, line in enumerate(_read_lines(path), start=1):
            if not pattern.search(line):
                continue
            story = epic.story_at(number) if epic else None
            story_id = story.id if story else None
            if kind == "cap" and rel == "requirements.md" and cap_defined_line == number:
                hits.append(Hit(rel, number, "defined", None, line))
            elif kind == "story" and epic and STORY_HEADING.match(line) and STORY_HEADING.match(line).group(1) == target:
                hits.append(Hit(rel, number, "defined", target, line))
            elif epic and COVERS.match(line):
                hits.append(Hit(rel, number, "covers", None, line))
            elif story_id:
                hits.append(Hit(rel, number, "story", story_id, line))
            elif epic:
                hits.append(Hit(rel, number, "epic", None, line))
            else:
                hits.append(Hit(rel, number, "other", None, line))

    all_stories = {s.id: s for e in epics.values() for s in e.stories}
    covering = [e for e in epics.values() if kind == "cap" and target in e.covers]
    owner = None
    if kind == "story":
        for e in epics.values():
            if any(s.id == target for s in e.stories):
                owner = e
                break

    impacted: List[dict] = []
    seen = set()
    if kind == "cap":
        for epic in covering:
            for story in epic.stories:
                if story.id not in seen:
                    seen.add(story.id)
                    impacted.append({"id": story.id, "status": story.status, "file": story.file, "line": story.start, "via": "covering epic " + epic.file})
    for hit in hits:
        if hit.kind == "story" and hit.story and hit.story != target and hit.story not in seen:
            story = all_stories[hit.story]
            seen.add(story.id)
            impacted.append({"id": story.id, "status": story.status, "file": story.file, "line": story.start, "via": "names " + target})

    if kind == "story" and target in all_stories:
        changed = all_stories[target]
        changed_info = {"id": target, "title": changed.title, "status": changed.status, "file": changed.file, "line": changed.start}
    else:
        changed_info = None

    return {
        "target": target,
        "kind": kind,
        "defined": ({"title": cap_title, "file": "requirements.md", "line": cap_defined_line} if kind == "cap" and cap_defined_line else
                    ({"title": changed_info["title"], "file": changed_info["file"], "line": changed_info["line"]} if changed_info else None)),
        "covering_epics": [{"file": e.file, "title": e.title, "covers": e.covers} for e in covering] if kind == "cap" else
                          ([{"file": owner.file, "title": owner.title, "covers": owner.covers}] if owner else []),
        "impacted_stories": impacted,
        "built_or_done": [s["id"] for s in impacted if (s["status"] or "").lower() in BUILT_OR_DONE],
        "other_references": [
            {"file": h.file, "line": h.line, "kind": h.kind, "story": h.story, "text": h.text.strip()}
            for h in hits
            if h.kind not in ("defined", "covers")  # shown above as the definition and covering epics
            and not (h.kind == "story" and (h.story in seen or h.story == target))  # shown above as impacted stories
        ],
        "hits": [{"file": h.file, "line": h.line, "kind": h.kind, "story": h.story} for h in hits],
    }


def _format(result: dict) -> str:
    out: List[str] = []
    out.append(f"Impact of {result['target']}")
    if result["defined"]:
        d = result["defined"]
        out.append(f"Defined: {d['file']}:{d['line']} ({d['title']})")
    else:
        out.append("Defined: not found as a heading in the folder (referenced only, or a typo)")
    if result["kind"] == "cap":
        if result["covering_epics"]:
            for e in result["covering_epics"]:
                out.append(f"Covered by: {e['file']} ({e['title']})")
        elif result["defined"]:
            out.append("Covered by: no epic; the change touches requirement text only")
        else:
            out.append("Covered by: n/a (the ID is not defined)")
    elif result["covering_epics"]:
        e = result["covering_epics"][0]
        out.append(f"Owning epic: {e['file']} ({e['title']}); it covers {', '.join(e['covers']) or 'nothing'}")
    out.append("")
    out.append("Stories to re-check (read each Verify line):")
    if result["impacted_stories"]:
        for s in result["impacted_stories"]:
            out.append(f"  {s['id']}  status={s['status'] or '?'}  {s['file']}:{s['line']}  via {s['via']}")
    else:
        out.append("  none")
    if result["built_or_done"]:
        out.append("Built or done (re-open through the change record if the change alters them): " + ", ".join(result["built_or_done"]))
    out.append("")
    out.append("Other references:")
    if result["other_references"]:
        for h in result["other_references"]:
            story = f" in {h['story']}" if h["story"] else ""
            out.append(f"  {h['file']}:{h['line']} [{h['kind']}{story}] {h['text']}")
    else:
        out.append("  none")
    out.append("")
    out.append(f"Totals: {len(result['covering_epics'])} epic(s), {len(result['impacted_stories'])} story(ies), {len(result['other_references'])} other reference(s)")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="List the requirements, epics and stories that a changed CAP-nn or S-<epic>-<n> ID touches. Read-only.")
    parser.add_argument("folder", help="the planning folder, for example planning/<slug>")
    parser.add_argument("id", help="the changed ID: CAP-nn or S-<epic>-<n>")
    parser.add_argument("--json", action="store_true", help="print a JSON report instead of text")
    args = parser.parse_args(argv)

    kind = _valid_id(args.id)
    if kind is None:
        print(f"error: '{args.id}' is not a CAP-nn or S-<epic>-<n> ID", file=sys.stderr)
        return 2

    folder = Path(args.folder)
    if not folder.is_dir() or not (folder / "requirements.md").is_file() or not (folder / "epics").is_dir():
        print(f"error: '{folder}' is not a planning folder (needs requirements.md and epics/)", file=sys.stderr)
        return 3
    try:
        result = analyse(folder, args.id, kind)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: cannot read the planning folder: {exc}", file=sys.stderr)
        return 3

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(_format(result))

    found = result["defined"] is not None or bool(result["hits"])
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main())
