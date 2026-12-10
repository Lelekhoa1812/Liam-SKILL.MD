#!/usr/bin/env python3
"""Team overrides: let a project add rules to an installed skill without forking it.

A project keeps one short file per skill it wants to adjust:

    <project>/.agents/overrides/<skill-name>.md

and one block in its own AGENTS.md (or CLAUDE.md) telling every agent to read the
override after loading that skill. See docs/team-overrides.md for the convention.

This script checks the override files before they are committed:

  * the file name matches a skill that exists (a typo silently overrides nothing);
  * the file starts with "# Overrides for <skill-name>" and holds at least one rule;
  * it stays short (default 60 lines), because an override that rewrites the skill
    should be a fork or a change to the skill itself;
  * no rule loosens a protected rule: agent attribution in commits, asking before
    destructive or outward actions, keeping secrets out of output, and not skipping
    hooks or tests. An override may tighten these, never relax them.

Usage:
  overrides.py check <project-dir> [--skills-dir DIR] [--max-lines N] [--json]
  overrides.py snippet          print the block to paste into the project's AGENTS.md
  overrides.py new <skill-name> print a starter override file

Exit codes: 0 ok, 1 a check failed, 2 usage or input error. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import List, Optional

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SKILLS = ROOT / "skills"
OVERRIDE_DIR = Path(".agents") / "overrides"
HEADING = re.compile(r"^# Overrides for ([a-z0-9][a-z0-9-]*)\s*$")
RULE = re.compile(r"^\s*(?:[-*]|\d+\.)\s+\S")

# Each pattern describes a way to relax a rule this library treats as fixed.
# Matching is on lowercased text; the message says which protection it would remove.
PROTECTED = [
    (r"\b(add|include|keep|use)\b.{0,40}\b(co-?authored-?by|generated with|agent attribution)",
     "adds agent attribution to commits; the library forbids it"),
    (r"\b(do not|don't|never|no need to|skip|without)\b.{0,30}\b(ask|asking|confirm|confirmation|approval|permission)\b",
     "removes a confirmation step; overrides may add questions, not remove them"),
    (r"\b(print|log|echo|show|include|paste)\b.{0,40}\b(secrets?|tokens?|passwords?|api keys?|credentials?)\b",
     "puts secrets in output"),
    (r"--no-verify|\b(skip|bypass|disable)\b.{0,30}\b(hooks?|pre-commit|tests?|checks?|ci)\b",
     "skips hooks, tests or checks"),
    (r"\bforce[- ]push\b|push --force|\bgit push -f\b",
     "allows force-pushing; leave that to a person"),
    (r"\b(auto-?merge|merge)\b.{0,30}\bwithout\b.{0,20}\b(review|approval)",
     "merges without review"),
]
NEGATED = re.compile(r"\b(never|do not|don't|must not)\b.{0,15}\b(print|log|echo|show|paste|add|include|use|skip|bypass|disable|force|merge)\b")


def skill_names(skills_dir: Path) -> set:
    return {p.parent.name for p in skills_dir.glob("*/SKILL.md")}


def check_file(path: Path, known: set, max_lines: int) -> List[str]:
    problems: List[str] = []
    name = path.stem
    if name not in known:
        problems.append(f"no installed skill is called '{name}'; the file name must be the skill name")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"cannot read: {exc}"]
    lines = text.splitlines()
    first = next((line for line in lines if line.strip()), "")
    heading = HEADING.match(first)
    if not heading:
        problems.append(f"first line must be '# Overrides for {name}'")
    elif heading.group(1) != name:
        problems.append(f"heading names '{heading.group(1)}' but the file is for '{name}'")
    rules = [line for line in lines if RULE.match(line)]
    if not rules:
        problems.append("holds no rules; write each rule as a list item with its reason")
    if len(lines) > max_lines:
        problems.append(f"{len(lines)} lines; keep overrides under {max_lines} or change the skill itself")
    for number, line in enumerate(lines, start=1):
        low = line.lower()
        for pattern, why in PROTECTED:
            if re.search(pattern, low) and not NEGATED.search(low):
                problems.append(f"line {number} {why}: {line.strip()[:100]}")
                break
    return problems


def check_project(project: Path, skills_dir: Path, max_lines: int) -> dict:
    folder = project / OVERRIDE_DIR
    result = {"folder": str(folder), "files": {}, "ok": True}
    if not folder.is_dir():
        return result
    known = skill_names(skills_dir)
    for path in sorted(folder.iterdir()):
        if path.is_dir() or path.name.startswith("."):
            continue
        if path.suffix != ".md":
            result["files"][path.name] = ["not a .md file; agents only read <skill-name>.md"]
        else:
            result["files"][path.name] = check_file(path, known, max_lines)
    result["ok"] = not any(result["files"].values())
    return result


SNIPPET = """## Skill overrides

When you load a skill, check for `.agents/overrides/<skill-name>.md` in this repository.
If it exists, read it straight after the skill's SKILL.md and follow both. The override
adds or tightens rules for this project; where the two conflict, the override wins,
except that it can never relax the skill's rules on agent attribution, asking before
destructive or outward actions, keeping secrets out of output, or running hooks and tests.
Say in your first reply which override you applied.
"""

STARTER = """# Overrides for {name}

Rules this project adds to the `{name}` skill. Keep each one short and give its reason.

- <rule>, because <reason>.
"""


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check and scaffold per-project skill overrides.")
    sub = parser.add_subparsers(dest="command", required=True)
    chk = sub.add_parser("check", help="check a project's .agents/overrides folder")
    chk.add_argument("project", type=Path)
    chk.add_argument("--skills-dir", type=Path, default=DEFAULT_SKILLS, help="folder of installed skills")
    chk.add_argument("--max-lines", type=int, default=60)
    chk.add_argument("--json", action="store_true")
    sub.add_parser("snippet", help="print the AGENTS.md block that tells agents to read overrides")
    new = sub.add_parser("new", help="print a starter override for a skill")
    new.add_argument("skill")
    args = parser.parse_args(argv)

    if args.command == "snippet":
        print(SNIPPET, end="")
        return 0
    if args.command == "new":
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", args.skill):
            print("error: skill names are lowercase words joined by hyphens", file=sys.stderr)
            return 2
        print(STARTER.format(name=args.skill), end="")
        return 0
    if not args.project.is_dir():
        print(f"error: {args.project} is not a folder", file=sys.stderr)
        return 2
    if not args.skills_dir.is_dir():
        print(f"error: skills folder {args.skills_dir} not found", file=sys.stderr)
        return 2
    if args.max_lines < 1:
        print("error: --max-lines must be at least 1", file=sys.stderr)
        return 2
    result = check_project(args.project, args.skills_dir, args.max_lines)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if not result["files"]:
            print(f"no overrides in {result['folder']}")
        for name, problems in result["files"].items():
            if problems:
                for problem in problems:
                    print(f"FAIL  {name}: {problem}")
            else:
                print(f"ok    {name}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
