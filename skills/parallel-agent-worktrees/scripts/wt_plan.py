#!/usr/bin/env python3
"""Plan parallel writer tasks: check independence, group into waves, print worktree commands.

Standard library only (Python 3.8+). Never runs git, never writes files, never
touches the network. The --commands output is text for a person or agent to
run themselves.

Input: a JSON file holding a list of tasks:

    [{"id": "api", "files": ["services/api/**"], "depends_on": [], "branch": "wt/api"},
     {"id": "ui",  "files": ["web/**"],          "depends_on": ["api"]}]

Fields: id (required, unique, letters digits . _ -), files (required, non-empty,
repo-relative glob patterns), depends_on (optional list of ids), branch (optional
git branch name; default wt/<id>).

Exit codes: 0 plan ok, 1 plan conflicts (any finding), 2 usage or input error.

Rules checked:
  DUPLICATE_ID     two tasks share an id
  UNKNOWN_DEP      depends_on names a task that does not exist
  CYCLE            dependencies form a loop (the loop is printed)
  DUPLICATE_BRANCH two tasks would use the same branch name
  OVERLAP          two tasks not ordered by dependency have globs that may match the same path
  SHARED_GENERATED a lockfile or migrations path is claimed by more than one task

Glob overlap is CONSERVATIVE: it can report an overlap that cannot happen, but it
does not miss one that can. Each glob is reduced to its literal prefix (the text
before the first wildcard or bracket). Two globs are flagged when one prefix is a
string prefix of the other, compared case-insensitively because macOS and Windows
file systems are usually case-insensitive. Any path matched by both globs starts
with both prefixes, so one prefix must extend the other; the reverse does not hold.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import shlex
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

EXIT_OK = 0
EXIT_CONFLICT = 1
EXIT_USAGE = 2

RISKY_BASENAMES = [
    "package-lock.json",
    "poetry.lock",
    "go.sum",
    "Cargo.lock",
    "yarn.lock",
    "pnpm-lock.yaml",
    "Gemfile.lock",
    "Pipfile.lock",
    "composer.lock",
]
RISKY_DIR_NAMES = ["migrations", "migrate"]

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
WILDCARD_CHARS = set("*?[\\")
BRANCH_BAD = re.compile(r"[\s~^:?*\[\\]|\.\.|@\{|//|\.lock$|/$|^/|^-")


class UsageError(Exception):
    """Input is malformed. Reported with exit code 2."""


class Task:
    def __init__(self, tid: str, files: List[str], deps: List[str], branch: str) -> None:
        self.id = tid
        self.files = files
        self.deps = deps
        self.branch = branch


def load_tasks(path: Path) -> List[Task]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise UsageError(f"cannot read {path}: {exc.strerror}")
    except json.JSONDecodeError as exc:
        raise UsageError(f"{path} is not valid JSON: {exc}")
    if not isinstance(raw, list):
        raise UsageError("top level must be a list of task objects")
    tasks: List[Task] = []
    for index, item in enumerate(raw):
        where = f"task #{index + 1}"
        if not isinstance(item, dict):
            raise UsageError(f"{where} must be an object")
        tid = item.get("id")
        if not isinstance(tid, str) or not ID_RE.match(tid):
            raise UsageError(f"{where}: id must be a string of letters, digits, '.', '_' or '-'")
        where = f"task '{tid}'"
        files = item.get("files")
        if not isinstance(files, list) or not files or not all(isinstance(f, str) and f for f in files):
            raise UsageError(f"{where}: files must be a non-empty list of glob strings")
        for pattern in files:
            clean = normalise(pattern)
            if clean.startswith("/") or ".." in clean.split("/"):
                raise UsageError(f"{where}: pattern '{pattern}' must be repo-relative with no '..'")
        deps = item.get("depends_on", [])
        if not isinstance(deps, list) or not all(isinstance(d, str) for d in deps):
            raise UsageError(f"{where}: depends_on must be a list of task ids")
        branch = item.get("branch", f"wt/{tid}")
        if not isinstance(branch, str) or not branch or BRANCH_BAD.search(branch):
            raise UsageError(f"{where}: branch '{branch}' is not a usable git branch name")
        tasks.append(Task(tid, [normalise(f) for f in files], deps, branch))
    return tasks


def normalise(pattern: str) -> str:
    out = pattern.replace("\\", "/")
    while out.startswith("./"):
        out = out[2:]
    return out


def literal_prefix(pattern: str) -> str:
    cut = len(pattern)
    for i, ch in enumerate(pattern):
        if ch in WILDCARD_CHARS:
            cut = i
            break
    return pattern[:cut].casefold()


def prefixes_may_overlap(a: str, b: str) -> bool:
    pa, pb = literal_prefix(a), literal_prefix(b)
    return pa.startswith(pb) or pb.startswith(pa)


def is_risky_pattern(pattern: str) -> Optional[str]:
    """Return the risky category a glob explicitly claims, or None.

    A glob claims a file when its own text names it: "package-lock.json",
    "*.lock" or "db/migrations/**". A bare "*" or "**" does not claim a lockfile;
    a tree that happens to contain one is covered by OVERLAP when another task
    claims the same tree. This keeps a plan like "web/**" plus "api/**" from
    failing on lockfiles it never names.
    """
    segments = pattern.split("/")
    basename = segments[-1]
    if basename not in ("*", "**", ""):
        for name in RISKY_BASENAMES:
            if fnmatch.fnmatchcase(name.casefold(), basename.casefold()):
                return f"lockfile {name}"
    for seg in segments[:-1] + [basename]:
        if seg in ("*", "**", ""):
            continue
        for name in RISKY_DIR_NAMES:
            if fnmatch.fnmatchcase(name.casefold(), seg.casefold()):
                return f"migrations directory '{name}'"
    return None


def ancestors(tasks: Dict[str, Task]) -> Dict[str, set]:
    result: Dict[str, set] = {}

    def walk(tid: str, stack: Tuple[str, ...]) -> set:
        if tid in result:
            return result[tid]
        found: set = set()
        for dep in tasks[tid].deps:
            if dep in tasks and dep not in stack:
                found.add(dep)
                found |= walk(dep, stack + (tid,))
        result[tid] = found
        return found

    for tid in tasks:
        walk(tid, ())
    return result


def find_cycle(tasks: Dict[str, Task]) -> Optional[List[str]]:
    state: Dict[str, int] = {}
    path: List[str] = []

    def visit(tid: str) -> Optional[List[str]]:
        state[tid] = 1
        path.append(tid)
        for dep in tasks[tid].deps:
            if dep not in tasks:
                continue
            if state.get(dep) == 1:
                start = path.index(dep)
                return path[start:] + [dep]
            if state.get(dep) is None:
                found = visit(dep)
                if found:
                    return found
        path.pop()
        state[tid] = 2
        return None

    for tid in tasks:
        if state.get(tid) is None:
            found = visit(tid)
            if found:
                return found
    return None


def plan(tasks: List[Task]) -> dict:
    findings: List[dict] = []
    seen: Dict[str, Task] = {}
    for task in tasks:
        if task.id in seen:
            findings.append({"rule": "DUPLICATE_ID", "tasks": [task.id], "detail": "id appears more than once"})
        seen.setdefault(task.id, task)
    by_id = seen

    branches: Dict[str, str] = {}
    for task in tasks:
        if task.branch in branches and branches[task.branch] != task.id:
            findings.append({"rule": "DUPLICATE_BRANCH", "tasks": [branches[task.branch], task.id],
                             "detail": f"both use branch '{task.branch}'"})
        branches.setdefault(task.branch, task.id)

    for task in by_id.values():
        for dep in task.deps:
            if dep not in by_id:
                findings.append({"rule": "UNKNOWN_DEP", "tasks": [task.id],
                                 "detail": f"depends on unknown task '{dep}'"})

    cycle = find_cycle(by_id)
    waves: Optional[List[List[str]]] = None
    merge_order: Optional[List[str]] = None
    if cycle:
        findings.append({"rule": "CYCLE", "tasks": cycle[:-1], "detail": " -> ".join(cycle)})
    else:
        level: Dict[str, int] = {}

        def depth(tid: str) -> int:
            if tid not in level:
                deps = [d for d in by_id[tid].deps if d in by_id]
                level[tid] = 0 if not deps else 1 + max(depth(d) for d in deps)
            return level[tid]

        for tid in by_id:
            depth(tid)
        layers: Dict[int, List[str]] = {}
        for task in tasks:
            if task.id in by_id and by_id[task.id] is task:
                layers.setdefault(level[task.id], []).append(task.id)
        waves = [layers[k] for k in sorted(layers)]
        merge_order = [tid for wave in waves for tid in wave]

    order = ancestors(by_id)
    unique = list(by_id.values())
    for i, a in enumerate(unique):
        for b in unique[i + 1:]:
            if b.id in order[a.id] or a.id in order[b.id]:
                continue
            for pa in a.files:
                for pb in b.files:
                    if prefixes_may_overlap(pa, pb):
                        findings.append({
                            "rule": "OVERLAP", "tasks": [a.id, b.id],
                            "detail": f"'{pa}' and '{pb}' may match the same path "
                                      f"(prefixes '{literal_prefix(pa)}' and '{literal_prefix(pb)}')"})

    claims: Dict[str, List[Tuple[str, str]]] = {}
    for task in tasks:
        if by_id.get(task.id) is not task:
            continue
        for pattern in task.files:
            category = is_risky_pattern(pattern)
            if category:
                claims.setdefault(category, []).append((task.id, pattern))
    for category, owners in claims.items():
        owner_ids = []
        for tid, _ in owners:
            if tid not in owner_ids:
                owner_ids.append(tid)
        if len(owner_ids) > 1:
            patterns = ", ".join(f"'{p}' ({t})" for t, p in owners)
            findings.append({"rule": "SHARED_GENERATED", "tasks": owner_ids,
                             "detail": f"{category} claimed by more than one task: {patterns}"})

    return {
        "verdict": "FAIL" if findings else "PASS",
        "findings": findings,
        "waves": waves,
        "merge_order": merge_order,
        "tasks": [{"id": t.id, "branch": t.branch, "files": t.files, "depends_on": t.deps}
                  for t in by_id.values()],
    }


def worktree_commands(result: dict, base: str, root: str) -> List[str]:
    lines: List[str] = []
    root_clean = root.rstrip("/")
    branch_of = {t["id"]: t["branch"] for t in result["tasks"]}
    lines.append("# Run from the main checkout. Printed only; nothing is executed.")
    lines.append("# Wave 0 can start now. Create each later wave only after the earlier waves are merged"
                 " into the base, so it starts from the merged base.")
    for wave_no, wave in enumerate(result["waves"] or []):
        lines.append(f"# wave {wave_no}: " + ", ".join(wave))
        for tid in wave:
            path = f"{root_clean}/{tid}"
            lines.append(
                "git worktree add -b " + shlex.quote(branch_of[tid]) + " "
                + shlex.quote(path) + " " + shlex.quote(base))
    lines.append("# merge order, run with the base branch checked out in the main checkout;"
                 " run the full test suite after each merge:")
    for tid in result["merge_order"] or []:
        lines.append("git merge --no-ff " + shlex.quote(branch_of[tid]) + "   # task " + tid)
    lines.append("# cleanup after each merge: git worktree remove <path>; git worktree prune; "
                 "git branch -d <branch>  (never -D without checking the merge)")
    return lines


def render_text(result: dict) -> str:
    out: List[str] = []
    out.append(f"verdict: {result['verdict']}")
    for f in result["findings"]:
        out.append(f"{f['rule']}: {f['detail']} [tasks: {', '.join(f['tasks'])}]")
    if result["waves"] is not None:
        out.append("waves:")
        for n, wave in enumerate(result["waves"]):
            out.append(f"  {n}: " + ", ".join(wave))
    else:
        out.append("waves: not computed (dependency cycle)")
    return "\n".join(out)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check parallel writer tasks for file overlap and dependency cycles, "
                    "group them into waves, and print (never run) git worktree commands.",
        epilog="Exit codes: 0 plan ok, 1 plan conflicts, 2 usage or input error.")
    parser.add_argument("tasks_json", help="JSON file holding a list of task objects")
    parser.add_argument("--json", action="store_true", help="print the plan as JSON")
    parser.add_argument("--commands", action="store_true",
                        help="also print git worktree add commands and the merge order (needs --base and --root)")
    parser.add_argument("--base", metavar="BRANCH", help="base commit-ish for every worktree")
    parser.add_argument("--root", metavar="DIR", help="directory that will hold one worktree per task")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return EXIT_OK if exc.code == 0 else EXIT_USAGE
    if args.commands and (not args.base or not args.root):
        print("error: --commands needs both --base and --root", file=sys.stderr)
        return EXIT_USAGE
    if (args.base or args.root) and not args.commands:
        print("error: --base and --root only apply with --commands", file=sys.stderr)
        return EXIT_USAGE
    try:
        tasks = load_tasks(Path(args.tasks_json))
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    result = plan(tasks)
    if args.commands:
        result["commands"] = None
        if not result["findings"] and result["waves"] is not None:
            result["commands"] = worktree_commands(result, args.base, args.root)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(render_text(result))
        if args.commands:
            if result["commands"] is None:
                print("commands: not printed because the plan has findings; fix them first")
            else:
                print("\n".join(result["commands"]))
    return EXIT_CONFLICT if result["findings"] else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
