#!/usr/bin/env python3
"""Check the ticket tree of a planning folder: initiatives, epics, stories and dependencies.

plan_check.py checks each file on its own. This script checks how the pieces hang
together, which is where a plan breaks when work is replanned:

  * every `Depends on:` id names a story that exists, and the dependencies have no cycle;
  * no story is further along than a story it depends on (a `done` story cannot depend
    on a `ready` one) and no `ready` story waits on a `draft` one;
  * when `initiatives.md` exists, every epic names one `Initiative:` that exists, and every
    initiative has a `Measure:` line and at least one epic;
  * `--order` prints the order to build the stories in, and the stories that can start now;
  * `--impact ID` lists everything a change to a requirement, story or epic touches,
    including the stories that depend on it, so replanning starts from the full list.

Formats (see references/ticket-tree.md):
  initiatives.md   "## Initiative I-<n>: title", then "Goal: ..." and "Measure: ..."
  epics/*.md       optional "Initiative: I-<n>" line under "# Epic: title"
  story sections   optional "Depends on: S-a-1, S-b-2" line

Usage:
  tree_check.py <planning-folder>                 check the tree
  tree_check.py <planning-folder> --order         also print the build order
  tree_check.py <planning-folder> --impact CAP-03 list what a change touches
  tree_check.py <planning-folder> --json          machine-readable output

Exit codes: 0 PASS, 1 CONCERNS (warnings only), 3 FAIL (errors), 2 usage error.
Standard library only (Python 3.8+). Reads markdown files and writes nothing.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set

STATUS_RANK = {"draft": 0, "ready": 1, "built": 2, "done": 3}
EPIC_TITLE = re.compile(r"^# Epic:\s*(.+?)\s*$")
COVERS = re.compile(r"^Covers:\s*(.+?)\s*$")
INITIATIVE_LINE = re.compile(r"^Initiative:\s*(.+?)\s*$")
STORY_HEADING = re.compile(r"^## Story (S-[A-Za-z0-9-]+):\s*(.+?)\s*$")
STATUS_LINE = re.compile(r"^Status:\s*(\S+)\s*$")
DEPENDS_LINE = re.compile(r"^Depends on:\s*(.*?)\s*$", re.IGNORECASE)
INITIATIVE_HEADING = re.compile(r"^## Initiative (I-[A-Za-z0-9-]+):\s*(.+?)\s*$")
MEASURE_LINE = re.compile(r"^Measure:\s*(\S.*?)\s*$")
GOAL_LINE = re.compile(r"^Goal:\s*(\S.*?)\s*$")
CAP_ID = re.compile(r"\bCAP-\d{2,}\b")
STORY_ID = re.compile(r"^S-[A-Za-z0-9-]+$")
NONE_WORDS = {"", "none", "-", "n/a"}


class Report:
    def __init__(self) -> None:
        self.errors: List[str] = []
        self.warnings: List[str] = []

    def error(self, where: str, msg: str) -> None:
        self.errors.append(f"{where}: {msg}")

    def warn(self, where: str, msg: str) -> None:
        self.warnings.append(f"{where}: {msg}")

    def verdict(self) -> str:
        if self.errors:
            return "FAIL"
        return "CONCERNS" if self.warnings else "PASS"


def parse_initiatives(path: Path, rep: Report) -> Dict[str, dict]:
    initiatives: Dict[str, dict] = {}
    current: Optional[dict] = None
    for line in path.read_text(encoding="utf-8").splitlines():
        heading = INITIATIVE_HEADING.match(line)
        if heading:
            iid = heading.group(1)
            if iid in initiatives:
                rep.error("initiatives.md", f"{iid} is defined twice")
            current = {"id": iid, "title": heading.group(2), "goal": None, "measure": None, "epics": []}
            initiatives[iid] = current
            continue
        if current is not None:
            if current["goal"] is None and GOAL_LINE.match(line):
                current["goal"] = GOAL_LINE.match(line).group(1)
            if current["measure"] is None and MEASURE_LINE.match(line):
                current["measure"] = MEASURE_LINE.match(line).group(1)
    if not initiatives:
        rep.error("initiatives.md", "no '## Initiative I-<n>: title' headings")
    return initiatives


def parse_epics(folder: Path, rep: Report) -> Dict[str, dict]:
    epics: Dict[str, dict] = {}
    for path in sorted((folder / "epics").glob("*.md")):
        lines = path.read_text(encoding="utf-8").splitlines()
        epic = {"file": path.name, "title": path.stem, "covers": [], "initiative": None, "stories": []}
        story: Optional[dict] = None
        for line in lines:
            if EPIC_TITLE.match(line) and epic["title"] == path.stem:
                epic["title"] = EPIC_TITLE.match(line).group(1)
            elif COVERS.match(line) and story is None:
                epic["covers"] = CAP_ID.findall(COVERS.match(line).group(1))
            elif INITIATIVE_LINE.match(line) and story is None:
                epic["initiative"] = INITIATIVE_LINE.match(line).group(1).strip()
            elif STORY_HEADING.match(line):
                match = STORY_HEADING.match(line)
                story = {"id": match.group(1), "title": match.group(2), "status": None, "depends": [], "epic": path.name}
                epic["stories"].append(story)
            elif story is not None and story["status"] is None and STATUS_LINE.match(line):
                story["status"] = STATUS_LINE.match(line).group(1)
            elif story is not None and DEPENDS_LINE.match(line):
                raw = DEPENDS_LINE.match(line).group(1)
                if raw.strip().lower() in NONE_WORDS:
                    continue
                for item in (part.strip() for part in raw.split(",")):
                    if not STORY_ID.match(item):
                        rep.error(f"{path.name} {story['id']}", f"'Depends on:' item '{item}' is not a story id (S-<epic>-<n>)")
                    elif item == story["id"]:
                        rep.error(f"{path.name} {story['id']}", "a story cannot depend on itself")
                    elif item not in story["depends"]:
                        story["depends"].append(item)
        epics[path.name] = epic
    return epics


def find_cycle(graph: Dict[str, List[str]]) -> Optional[List[str]]:
    """Return one dependency cycle as a list of ids, or None. Iterative, so deep plans do not recurse."""
    colour: Dict[str, int] = {node: 0 for node in graph}
    for start in sorted(graph):
        if colour[start]:
            continue
        stack = [(start, iter(graph[start]))]
        path = [start]
        colour[start] = 1
        while stack:
            node, children = stack[-1]
            advanced = False
            for child in children:
                if child not in colour:
                    continue
                if colour[child] == 1:
                    return path[path.index(child):] + [child]
                if colour[child] == 0:
                    colour[child] = 1
                    path.append(child)
                    stack.append((child, iter(sorted(graph[child]))))
                    advanced = True
                    break
            if not advanced:
                colour[node] = 2
                path.pop()
                stack.pop()
    return None


def build_order(stories: Dict[str, dict]) -> List[str]:
    """Dependencies first; ties broken by id so the order is stable. Assumes no cycle."""
    remaining = {sid: set(d for d in s["depends"] if d in stories) for sid, s in stories.items()}
    order: List[str] = []
    while remaining:
        free = sorted(sid for sid, deps in remaining.items() if not deps)
        if not free:
            break
        for sid in free:
            order.append(sid)
            del remaining[sid]
        for deps in remaining.values():
            deps.difference_update(free)
    return order


def startable(stories: Dict[str, dict]) -> List[str]:
    """`ready` stories whose every dependency is built or done."""
    out = []
    for sid, story in sorted(stories.items()):
        if story["status"] != "ready":
            continue
        if all(stories.get(dep, {}).get("status") in ("built", "done") for dep in story["depends"]):
            out.append(sid)
    return out


def impact(target: str, epics: Dict[str, dict], stories: Dict[str, dict]) -> Optional[dict]:
    """Everything a change to a requirement, story, epic file or initiative touches."""
    direct: Set[str] = set()
    touched_epics: Set[str] = set()
    if CAP_ID.fullmatch(target):
        for name, epic in epics.items():
            if target in epic["covers"]:
                touched_epics.add(name)
                direct.update(s["id"] for s in epic["stories"])
    elif target in stories:
        direct.add(target)
        touched_epics.add(stories[target]["epic"])
    elif target in epics or f"{target}.md" in epics:
        name = target if target in epics else f"{target}.md"
        touched_epics.add(name)
        direct.update(s["id"] for s in epics[name]["stories"])
    elif target.startswith("I-"):
        for name, epic in epics.items():
            if epic["initiative"] == target:
                touched_epics.add(name)
                direct.update(s["id"] for s in epic["stories"])
    else:
        return None
    dependants: Set[str] = set()
    frontier = set(direct)
    while frontier:
        nxt = {sid for sid, s in stories.items() if set(s["depends"]) & frontier} - direct - dependants
        dependants.update(nxt)
        frontier = nxt
    for sid in dependants:
        touched_epics.add(stories[sid]["epic"])
    reopen = sorted(sid for sid in direct | dependants if stories[sid]["status"] in ("built", "done"))
    return {
        "target": target,
        "stories": sorted(direct),
        "dependent_stories": sorted(dependants),
        "epics": sorted(touched_epics),
        "built_or_done_to_recheck": reopen,
    }


def check_tree(folder: Path) -> dict:
    rep = Report()
    if not (folder / "epics").is_dir():
        rep.error("epics/", "folder is missing")
        return {"report": rep, "epics": {}, "stories": {}, "initiatives": {}}
    epics = parse_epics(folder, rep)
    stories: Dict[str, dict] = {}
    for epic in epics.values():
        for story in epic["stories"]:
            if story["id"] in stories:
                rep.error(epic["file"], f"{story['id']} is also defined in {stories[story['id']]['epic']}")
                continue
            stories[story["id"]] = story

    for sid, story in sorted(stories.items()):
        where = f"{story['epic']} {sid}"
        for dep in story["depends"]:
            if dep not in stories:
                rep.error(where, f"depends on {dep}, which no epic defines")
                continue
            mine, theirs = STATUS_RANK.get(story["status"] or ""), STATUS_RANK.get(stories[dep]["status"] or "")
            if mine is None or theirs is None:
                continue
            if mine >= STATUS_RANK["built"] and theirs < mine:
                rep.error(where, f"is {story['status']} but depends on {dep}, which is only {stories[dep]['status']}")
            elif story["status"] == "ready" and stories[dep]["status"] == "draft":
                rep.warn(where, f"is ready but depends on {dep}, which is still draft; settle {dep} first or mark this draft")
            if stories[dep]["epic"] != story["epic"] and stories[dep]["status"] == "draft" and mine >= STATUS_RANK["ready"]:
                rep.warn(where, f"waits on a draft story in another epic ({dep} in {stories[dep]['epic']})")

    cycle = find_cycle({sid: list(s["depends"]) for sid, s in stories.items()})
    if cycle:
        rep.error("dependencies", "cycle: " + " -> ".join(cycle))

    initiatives: Dict[str, dict] = {}
    init_path = folder / "initiatives.md"
    if init_path.exists():
        initiatives = parse_initiatives(init_path, rep)
        for name, epic in sorted(epics.items()):
            if not epic["initiative"]:
                rep.warn(name, "names no 'Initiative: I-<n>'; every epic should roll up to an outcome")
            elif epic["initiative"] not in initiatives:
                rep.error(name, f"'Initiative: {epic['initiative']}' is not defined in initiatives.md")
            else:
                initiatives[epic["initiative"]]["epics"].append(name)
        for iid, item in sorted(initiatives.items()):
            if not item["measure"]:
                rep.error(f"initiatives.md {iid}", "missing 'Measure:' line; state how you will know the outcome happened")
            if not item["goal"]:
                rep.warn(f"initiatives.md {iid}", "missing 'Goal:' line")
            if not item["epics"]:
                rep.warn(f"initiatives.md {iid}", "no epic rolls up to this initiative")
    else:
        stray = sorted(name for name, epic in epics.items() if epic["initiative"])
        if stray:
            rep.error(stray[0], "names an initiative but initiatives.md does not exist")
    return {"report": rep, "epics": epics, "stories": stories, "initiatives": initiatives, "cycle": cycle}


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check how initiatives, epics, stories and dependencies fit together.")
    parser.add_argument("folder", type=Path, help="the planning folder (the one holding epics/)")
    parser.add_argument("--order", action="store_true", help="print the build order and the stories that can start now")
    parser.add_argument("--impact", metavar="ID", help="CAP-nn, S-<epic>-<n>, an epic file name or I-<n>: list what a change touches")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)
    if not args.folder.is_dir():
        print(f"error: {args.folder} is not a folder", file=sys.stderr)
        return 2
    result = check_tree(args.folder)
    rep: Report = result["report"]
    stories = result["stories"]
    out: dict = {"verdict": rep.verdict(), "errors": rep.errors, "warnings": rep.warnings,
                 "stories": len(stories), "epics": len(result["epics"]), "initiatives": len(result["initiatives"])}
    if args.order and not result.get("cycle"):
        out["order"] = build_order(stories)
        out["can_start_now"] = startable(stories)
    if args.impact:
        found = impact(args.impact, result["epics"], stories)
        if found is None:
            print(f"error: {args.impact} matches no requirement, story, epic or initiative", file=sys.stderr)
            return 2
        out["impact"] = found
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        print(f"{out['initiatives']} initiatives, {out['epics']} epics, {out['stories']} stories")
        for line in rep.errors:
            print(f"ERROR {line}")
        for line in rep.warnings:
            print(f"WARN  {line}")
        if "order" in out:
            print("build order: " + (", ".join(out["order"]) or "(none)"))
            print("can start now: " + (", ".join(out["can_start_now"]) or "(none)"))
        if "impact" in out:
            imp = out["impact"]
            print(f"impact of {imp['target']}:")
            print("  stories: " + (", ".join(imp["stories"]) or "(none)"))
            print("  dependent stories: " + (", ".join(imp["dependent_stories"]) or "(none)"))
            print("  epics: " + (", ".join(imp["epics"]) or "(none)"))
            print("  built or done, recheck: " + (", ".join(imp["built_or_done_to_recheck"]) or "(none)"))
        print(f"verdict: {out['verdict']}")
    return {"PASS": 0, "CONCERNS": 1, "FAIL": 3}[out["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
