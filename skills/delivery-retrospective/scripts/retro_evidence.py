#!/usr/bin/env python3
"""Measure plan against actual for finished work, and check retrospective action items.

Two modes.

measure: reads the commits of a revision range (or a date window) and, given a plan
file, reports commits per story id, stories no commit names, commits no story names,
ids in commits that the plan never listed, reverts and fix commits that landed after
a story first reached the mainline, possible follow-up fixes that name no story,
finished stories with no recorded acceptance evidence, the most-changed files, and
optional review-round and CI-failure counts. It never reads author names: the
retrospective is about the system, not about people.

    retro_evidence.py measure --repo <repo> --range <base>..<head> --plan <plan.md>
    retro_evidence.py measure --repo <repo> --since 2026-11-01 --until 2026-11-28 --plan <plan.json>
    retro_evidence.py measure --log <exported.log> --plan <plan.md> --forge <forge.json> --json

Export a log once (read-only) and reuse it, or hand it to someone without the repo:

    git -c core.quotePath=false log --reverse --no-renames --numstat \\
        '--format=%x1e%H%x1f%P%x1f%aI%x1f%s%x1f%b%x1f' <base>..<head> > retro.log

A JSON log (a list of {sha, parents, date, subject, body, files:[{path, added,
deleted}]}) is accepted too.

check-actions: validates an action-items file (Markdown list, Markdown table or
JSON). Each open item needs an id, one accountable owner (not "the team"), a due
date in YYYY-MM-DD form, and a check someone else can run. Done items need
evidence, dropped items need a reason, no item may be carried over twice without
a decision, and no more than --max-open items may be open. With --previous, every
open item of the previous retrospective must be followed up by id.

    retro_evidence.py check-actions <actions.md> --previous <last-actions.md> --max-open 3

Exit codes: 0 ok (measure: report written), 1 problems found (measure: only with
--strict and evidence gaps), 2 usage or input error. Standard library only; git is
only read, never written; no network access.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

RS = "\x1e"
US = "\x1f"
LOG_FORMAT = "--format=%x1e%H%x1f%P%x1f%aI%x1f%s%x1f%b%x1f"

SHA = re.compile(r"^[0-9a-f]{7,64}$")
ID_TOKEN = r"(?:#\d+|[A-Za-z][A-Za-z0-9]*(?:[-_.][A-Za-z0-9]+)+)"
DATE_ONLY = re.compile(r"^\d{4}-\d{2}-\d{2}$")

STATUS_MAP = {
    "done": "done", "closed": "done", "complete": "done", "completed": "done",
    "merged": "done", "shipped": "done", "accepted": "done", "resolved": "done",
    "built": "built", "delivered": "built", "in review": "built",
    "dropped": "dropped", "cancelled": "dropped", "canceled": "dropped",
    "removed": "dropped", "won't do": "dropped", "wont do": "dropped",
    "wontfix": "dropped", "descoped": "dropped", "de-scoped": "dropped",
}
FINISHED = {"done", "built"}

REVERT_SUBJECT = re.compile(r'^(revert\b|revert(\([^)]*\))?!?:)', re.I)
REVERTS_SHA = re.compile(r"This reverts commit ([0-9a-f]{7,64})", re.I)
FIX_SUBJECT = re.compile(
    r"^(fixup!|squash!|amend!|(fix|hotfix|bugfix)(\([^)]*\))?!?:|(fix|fixes|fixed|hotfix|hot-fix|bugfix)\b"
    r"|follow[- ]?up\b)",
    re.I,
)
FOLLOWUP_WORD = re.compile(r"\bfollow[- ]?up\b|\bregression\b", re.I)


class InputError(Exception):
    """Raised for unreadable or malformed input; maps to exit code 2."""


# --------------------------------------------------------------------------- utils


def parse_date(value: str, field: str) -> dt.datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError as exc:
        raise InputError(f"{field}: not an ISO date: {value!r}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed


def norm_status(raw: str | None) -> str:
    if raw is None:
        return "open"
    key = re.sub(r"\s+", " ", str(raw).strip().lower().strip("*`_ "))
    return STATUS_MAP.get(key, "open" if key else "open")


def id_pattern(story_id: str) -> re.Pattern:
    """Whole-id match: S-ui-1 must not match S-ui-10 or XS-ui-1."""
    escaped = re.escape(story_id)
    return re.compile(rf"(?<![A-Za-z0-9_]){escaped}(?![0-9A-Za-z_]|[-.][0-9A-Za-z])", re.I)


def id_prefix(story_id: str) -> str | None:
    match = re.match(r"^(.*?[-_.])\d+$", story_id)
    if match and re.search(r"[A-Za-z]", match.group(1)):
        return match.group(1)
    return None


# --------------------------------------------------------------------------- plan


FIELD_LINE = re.compile(
    r"^\s*(?:[-*]\s+)?\**\s*(status|verify|verified|evidence|origin|added|split from|split_from|estimate)"
    r"\s*\**\s*:\s*\**\s*(.*?)\s*$",
    re.I,
)
STORY_HEADING = re.compile(rf"^#{{2,5}}\s+(?:story\s+)?({ID_TOKEN})\s*(?::|-|–|—)\s*(.+?)\s*$", re.I)
STORY_ITEM = re.compile(
    rf"^\s*[-*]\s+(?:\[([ xX~\-])\]\s+)?(?:story\s+)?({ID_TOKEN})\s*(?::|-|–|—)\s*(.+?)\s*$", re.I
)
CHECKBOX = {" ": "open", "x": "done", "X": "done", "~": "dropped", "-": "dropped"}


def new_story(story_id: str, title: str) -> dict:
    return {"id": story_id, "title": title.strip(), "status": "open", "verify": "",
            "verified": "", "origin": "planned", "split_from": "", "estimate": None}


def apply_field(story: dict, key: str, value: str) -> None:
    key = key.lower().replace("_", " ")
    if key == "status":
        story["status"] = norm_status(value)
    elif key == "verify":
        story["verify"] = value
    elif key in {"verified", "evidence"}:
        story["verified"] = value
    elif key == "origin":
        story["origin"] = "added" if value.strip().lower().startswith("add") else "planned"
    elif key == "added":
        if value.strip().lower() not in {"", "no", "false", "n"}:
            story["origin"] = "added"
    elif key == "split from":
        story["split_from"] = value
    elif key == "estimate":
        number = re.match(r"^\s*(\d+(?:\.\d+)?)", value)
        story["estimate"] = float(number.group(1)) if number else None


def parse_plan_markdown(text: str) -> list[dict]:
    stories: list[dict] = []
    current: dict | None = None
    for line in text.splitlines():
        heading = STORY_HEADING.match(line)
        item = None if heading else STORY_ITEM.match(line)
        if heading:
            current = new_story(heading.group(1), heading.group(2))
            stories.append(current)
            continue
        if item:
            current = new_story(item.group(2), item.group(3))
            if item.group(1) is not None:
                current["status"] = CHECKBOX[item.group(1)]
            stories.append(current)
            continue
        if line.startswith("#"):
            current = None
            continue
        field = FIELD_LINE.match(line)
        if field and current is not None:
            apply_field(current, field.group(1), field.group(2))
    return stories


def parse_plan_json(data: object) -> list[dict]:
    items = data.get("stories") if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise InputError("plan JSON needs a list of stories or {\"stories\": [...]}")
    stories = []
    for index, raw in enumerate(items):
        if not isinstance(raw, dict) or not str(raw.get("id", "")).strip():
            raise InputError(f"plan story {index} has no id")
        story = new_story(str(raw["id"]).strip(), str(raw.get("title", "")))
        for key in ("status", "verify", "verified", "evidence", "origin", "split_from"):
            if raw.get(key) not in (None, ""):
                apply_field(story, key, str(raw[key]))
        if raw.get("added") is True:
            story["origin"] = "added"
        if isinstance(raw.get("estimate"), (int, float)):
            story["estimate"] = float(raw["estimate"])
        stories.append(story)
    return stories


def load_plan(path: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(f"cannot read plan {path}: {exc}") from exc
    if text.lstrip().startswith(("{", "[")):
        try:
            stories = parse_plan_json(json.loads(text))
        except json.JSONDecodeError as exc:
            raise InputError(f"plan {path} is not valid JSON: {exc}") from exc
    else:
        stories = parse_plan_markdown(text)
    if not stories:
        raise InputError(f"no stories with ids found in plan {path}; see references/input-formats.md")
    seen: set[str] = set()
    for story in stories:
        key = story["id"].lower()
        if key in seen:
            raise InputError(f"story id {story['id']} appears twice in the plan")
        seen.add(key)
    return stories


# --------------------------------------------------------------------------- log


def parse_numstat(lines: list[str], sha: str) -> list[dict]:
    files = []
    for line in lines:
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            raise InputError(f"commit {sha[:12]}: malformed numstat line {line!r}")
        added, deleted, path = parts[0], parts[1], "\t".join(parts[2:])
        try:
            files.append({
                "path": path,
                "added": None if added == "-" else int(added),
                "deleted": None if deleted == "-" else int(deleted),
            })
        except ValueError as exc:
            raise InputError(f"commit {sha[:12]}: malformed numstat line {line!r}") from exc
    return files


def parse_log_text(text: str) -> list[dict]:
    commits = []
    for chunk in text.split(RS):
        if not chunk.strip():
            continue
        parts = chunk.split(US)
        if len(parts) < 6:
            raise InputError("log record has too few fields; export it with the format in --help")
        sha, parents, date, subject, body = (p.strip() if i != 4 else p for i, p in enumerate(parts[:5]))
        commits.append(make_commit(sha, parents.split(), date, subject, body.strip(),
                                   parse_numstat(US.join(parts[5:]).splitlines(), sha)))
    return commits


def make_commit(sha: str, parents: list, date: str, subject: str, body: str, files: list) -> dict:
    sha = str(sha).strip().lower()
    if not SHA.match(sha):
        raise InputError(f"not a commit hash: {sha!r}")
    if not isinstance(parents, list):
        raise InputError(f"commit {sha[:12]}: parents must be a list")
    return {
        "sha": sha,
        "parents": [str(p).lower() for p in parents],
        "date": parse_date(str(date), f"commit {sha[:12]} date"),
        "subject": str(subject),
        "body": str(body or ""),
        "files": files,
    }


def parse_log_json(data: object) -> list[dict]:
    items = data.get("commits") if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise InputError("JSON log needs a list of commits or {\"commits\": [...]}")
    commits = []
    for raw in items:
        if not isinstance(raw, dict) or "sha" not in raw or "date" not in raw:
            raise InputError("each JSON commit needs at least sha and date")
        files = []
        for entry in raw.get("files", []) or []:
            if not isinstance(entry, dict) or "path" not in entry:
                raise InputError(f"commit {raw['sha']}: each file needs a path")
            files.append({"path": str(entry["path"]),
                          "added": entry.get("added") if isinstance(entry.get("added"), int) else None,
                          "deleted": entry.get("deleted") if isinstance(entry.get("deleted"), int) else None})
        commits.append(make_commit(raw["sha"], raw.get("parents", []) or [], raw["date"],
                                   raw.get("subject", ""), raw.get("body", ""), files))
    return commits


def load_log_file(path: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise InputError(f"cannot read log {path}: {exc}") from exc
    if text.lstrip().startswith(("{", "[")):
        try:
            return parse_log_json(json.loads(text))
        except json.JSONDecodeError as exc:
            raise InputError(f"log {path} is not valid JSON: {exc}") from exc
    if RS not in text:
        raise InputError(f"log {path} has no record separators; export it with the format in --help")
    return parse_log_text(text)


def read_git(repo: Path, rev_range: str | None, since: str | None, until: str | None) -> list[dict]:
    cmd = ["git", "-C", str(repo), "-c", "core.quotePath=false", "log", "--reverse",
           "--no-renames", "--numstat", LOG_FORMAT]
    if since:
        cmd.append(f"--since={since}")
    if until:
        cmd.append(f"--until={until}")
    cmd.append(rev_range or "HEAD")
    cmd.append("--")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=False,
                                encoding="utf-8", errors="replace")
    except OSError as exc:
        raise InputError(f"cannot run git: {exc}") from exc
    if result.returncode != 0:
        raise InputError(f"git log failed: {result.stderr.strip()}")
    return parse_log_text(result.stdout) if result.stdout.strip() else []


# --------------------------------------------------------------------------- analysis


def order_commits(commits: list[dict], notes: list[str]) -> list[dict]:
    if len(commits) > 1 and commits[0]["date"] > commits[-1]["date"]:
        notes.append("log was newest first; reversed to oldest first")
        return list(reversed(commits))
    return commits


def landing_positions(commits: list[dict]) -> dict[str, int]:
    """Position in the log at which each commit reached the mainline.

    The mainline is the first-parent chain from the newest commit. A commit on the
    mainline lands at its own position; a branch commit lands at the merge that
    brought it in. Commits outside the chain (a filtered date window or a partial
    JSON log) land at their own position.
    """
    pos = {c["sha"]: i for i, c in enumerate(commits)}
    by_sha = {c["sha"]: c for c in commits}
    mainline = []
    cursor = commits[-1]["sha"] if commits else None
    guard = set()
    while cursor in pos and cursor not in guard:
        guard.add(cursor)
        mainline.append(cursor)
        parents = by_sha[cursor]["parents"]
        cursor = parents[0] if parents else None
    mainline.reverse()
    landing: dict[str, int] = {}
    seen: set[str] = set()
    for sha in mainline:
        landing[sha] = pos[sha]
        seen.add(sha)
        for parent in by_sha[sha]["parents"][1:]:
            stack = [parent]
            while stack:
                cur = stack.pop()
                if cur not in pos or cur in seen:
                    continue
                seen.add(cur)
                landing[cur] = pos[sha]
                stack.extend(by_sha[cur]["parents"])
    for sha, index in pos.items():
        landing.setdefault(sha, index)
    return landing


def classify(commit: dict) -> str:
    if len(commit["parents"]) > 1:
        return "merge"
    if REVERT_SUBJECT.match(commit["subject"]) or REVERTS_SHA.search(commit["body"]):
        return "revert"
    if FIX_SUBJECT.match(commit["subject"]) or FOLLOWUP_WORD.search(commit["subject"]):
        return "fix"
    return "change"


def resolve_sha(prefix: str, shas: list[str]) -> str | None:
    matches = [s for s in shas if s.startswith(prefix.lower())]
    return matches[0] if len(matches) == 1 else None


def churn_table(commits: list[dict], story_files: dict[str, set], top: int) -> list[dict]:
    stats: dict[str, dict] = {}
    for commit in commits:
        if len(commit["parents"]) > 1:
            continue
        for entry in commit["files"]:
            row = stats.setdefault(entry["path"], {"path": entry["path"], "commits": 0, "added": 0,
                                                   "deleted": 0, "binary_revisions": 0, "stories": set()})
            row["commits"] += 1
            if entry["added"] is None or entry["deleted"] is None:
                row["binary_revisions"] += 1
            else:
                row["added"] += entry["added"]
                row["deleted"] += entry["deleted"]
    for story_id, paths in story_files.items():
        for path in paths:
            if path in stats:
                stats[path]["stories"].add(story_id)
    rows = sorted(stats.values(), key=lambda r: (-r["commits"], -(r["added"] + r["deleted"]), r["path"]))
    out = []
    for row in rows[:top]:
        row = dict(row)
        row["stories"] = sorted(row["stories"])
        out.append(row)
    return out


def analyse_forge(data: object, stories: list[dict], main_branch: str) -> dict:
    if not isinstance(data, dict):
        raise InputError("forge file must be a JSON object with pull_requests and/or ci_runs")
    prs = data.get("pull_requests")
    runs = data.get("ci_runs")
    prs = [] if prs is None else prs
    runs = [] if runs is None else runs
    if not isinstance(prs, list) or not isinstance(runs, list):
        raise InputError("pull_requests and ci_runs must be lists")
    patterns = {s["id"]: id_pattern(s["id"]) for s in stories}
    per_story: dict[str, dict] = {}
    heavy = []
    unlinked = []
    for pr in prs:
        if not isinstance(pr, dict):
            raise InputError("each pull request must be an object")
        rounds = pr.get("review_rounds", 0)
        if not isinstance(rounds, int) or rounds < 0:
            raise InputError(f"pull request {pr.get('number')}: review_rounds must be a whole number")
        text = " ".join(str(pr.get(k, "")) for k in ("title", "branch", "body"))
        linked = [sid for sid, pat in patterns.items() if pat.search(text)]
        if not linked:
            unlinked.append(pr.get("number"))
        for sid in linked:
            row = per_story.setdefault(sid, {"pull_requests": 0, "review_rounds": 0})
            row["pull_requests"] += 1
            row["review_rounds"] += rounds
        if rounds >= 3:
            heavy.append({"number": pr.get("number"), "review_rounds": rounds, "stories": linked})
    conclusions = Counter()
    main_conclusions = Counter()
    for run in runs:
        if not isinstance(run, dict):
            raise InputError("each CI run must be an object")
        conclusion = str(run.get("conclusion", "")).lower() or "unknown"
        if conclusion in {"timed_out", "timeout", "startup_failure", "error", "failed"}:
            conclusion = "failure"
        conclusions[conclusion] += 1
        if str(run.get("branch", "")) == main_branch:
            main_conclusions[conclusion] += 1

    def rate(counter: Counter) -> float | None:
        judged = counter["success"] + counter["failure"]
        return round(counter["failure"] / judged, 3) if judged else None

    return {
        "pull_requests": len(prs),
        "review_rounds_per_story": per_story,
        "pull_requests_with_3plus_rounds": heavy,
        "pull_requests_naming_no_story": unlinked,
        "ci_runs": sum(conclusions.values()),
        "ci_conclusions": dict(conclusions),
        "ci_failure_rate": rate(conclusions),
        "ci_failure_rate_main": rate(main_conclusions),
        "ci_note": "failure rate counts success and failure only; cancelled and skipped runs are left out",
    }


def measure(commits: list[dict], stories: list[dict], top: int = 10,
            forge: object = None, main_branch: str = "main") -> dict:
    notes: list[str] = []
    commits = order_commits(commits, notes)
    for story in stories:
        if re.fullmatch(r"[#\d.\-_]+", story["id"]):
            notes.append(f"story id {story['id']} has no letters; it may also match pull request "
                         "numbers or versions in commit messages, so check its matches by hand")
    landing = landing_positions(commits)
    shas = [c["sha"] for c in commits]
    patterns = {s["id"]: id_pattern(s["id"]) for s in stories}
    kinds = {c["sha"]: classify(c) for c in commits}

    named: dict[str, list[str]] = {}
    for commit in commits:
        text = commit["subject"] + "\n" + commit["body"]
        named[commit["sha"]] = [sid for sid, pat in patterns.items() if pat.search(text)]

    # A revert that names no story inherits the stories of what it reverts.
    reverted_of: dict[str, str] = {}
    for commit in commits:
        if kinds[commit["sha"]] != "revert":
            continue
        match = REVERTS_SHA.search(commit["body"])
        target = resolve_sha(match.group(1), shas) if match else None
        if target:
            reverted_of[commit["sha"]] = target
            if not named[commit["sha"]]:
                inherited = list(named[target])
                if kinds.get(target) == "merge" and not inherited:
                    for other in commits:
                        if landing[other["sha"]] == landing[target] and other["sha"] != target:
                            inherited.extend(named[other["sha"]])
                named[commit["sha"]] = sorted(set(inherited))

    by_story: dict[str, list[dict]] = defaultdict(list)
    for commit in commits:
        for sid in named[commit["sha"]]:
            by_story[sid].append(commit)

    # Commits that land in the same merge as a named commit belong to that story too.
    landing_groups: dict[int, set[str]] = defaultdict(set)
    for commit in commits:
        for sid in named[commit["sha"]]:
            landing_groups[landing[commit["sha"]]].add(sid)

    story_files: dict[str, set] = defaultdict(set)
    story_rows = []
    rework = []
    first_landing: dict[str, int] = {}
    for story in stories:
        own = by_story.get(story["id"], [])
        original = [c for c in own if kinds[c["sha"]] != "revert"] or own
        if original:
            first_landing[story["id"]] = min(landing[c["sha"]] for c in original)
    for story in stories:
        sid = story["id"]
        own = by_story.get(sid, [])
        group_commits = [c for c in commits
                         if kinds[c["sha"]] != "merge" and sid in landing_groups.get(landing[c["sha"]], set())
                         and not named[c["sha"]]]
        work = [c for c in own if kinds[c["sha"]] != "merge"] + group_commits
        for c in work:
            story_files[sid].update(f["path"] for f in c["files"])
        after = []
        before_fixes = 0
        for c in work:
            if kinds[c["sha"]] not in {"revert", "fix"}:
                continue
            if landing[c["sha"]] > first_landing.get(sid, landing[c["sha"]]):
                after.append(c)
            else:
                before_fixes += 1
        for c in after:
            rework.append({"story": sid, "sha": c["sha"][:12], "kind": kinds[c["sha"]],
                           "subject": c["subject"], "date": c["date"].date().isoformat()})
        dates = [c["date"] for c in work] or [c["date"] for c in own]
        added = sum(f["added"] or 0 for c in work for f in c["files"])
        deleted = sum(f["deleted"] or 0 for c in work for f in c["files"])
        story_rows.append({
            "id": sid, "title": story["title"], "status": story["status"], "origin": story["origin"],
            "split_from": story["split_from"], "estimate": story["estimate"],
            "commits": len(work), "merges": sum(1 for c in own if kinds[c["sha"]] == "merge"),
            "first_commit": min(dates).date().isoformat() if dates else None,
            "last_commit": max(dates).date().isoformat() if dates else None,
            "active_days": (max(dates).date() - min(dates).date()).days + 1 if dates else 0,
            "files": len(story_files[sid]), "lines_added": added, "lines_deleted": deleted,
            "fixes_before_merge": before_fixes,
            "rework_after_merge": len(after),
            "reverted": any(kinds[c["sha"]] == "revert" for c in own),
            "verify": story["verify"], "verified": story["verified"],
        })

    in_group = {c["sha"] for c in commits if landing_groups.get(landing[c["sha"]])}
    unplanned = [c for c in commits if kinds[c["sha"]] != "merge" and not named[c["sha"]]
                 and c["sha"] not in in_group]

    # Ids that look like plan ids but are not in the plan: work added without a plan entry.
    prefixes = {p for p in (id_prefix(s["id"]) for s in stories) if p}
    known = {s["id"].lower() for s in stories}
    unknown: dict[str, list[str]] = defaultdict(list)
    for prefix in sorted(prefixes):
        token = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(prefix)}\d+(?![0-9A-Za-z_])", re.I)
        for commit in commits:
            for found in token.findall(commit["subject"] + "\n" + commit["body"]):
                if found.lower() not in known and commit["sha"][:12] not in unknown[found.upper()]:
                    unknown[found.upper()].append(commit["sha"][:12])

    # Fix or revert commits naming no story that touch a landed story's files later.
    possible = []
    for c in unplanned:
        if kinds[c["sha"]] not in {"fix", "revert"}:
            continue
        paths = {f["path"] for f in c["files"]}
        hits = sorted(sid for sid, files in story_files.items()
                      if paths & files and landing[c["sha"]] > first_landing.get(sid, 10**9))
        if hits:
            possible.append({"sha": c["sha"][:12], "subject": c["subject"], "stories": hits,
                             "shared_files": sorted(paths & set().union(*(story_files[h] for h in hits)))})

    gaps = []
    for row in story_rows:
        if row["status"] in FINISHED and row["commits"] == 0 and row["merges"] == 0:
            gaps.append({"story": row["id"], "gap": "finished in the plan but no commit names it "
                         "(squash without the id, work elsewhere, or not done): find the change or say so"})
        if row["status"] in FINISHED and not row["verify"]:
            gaps.append({"story": row["id"], "gap": "finished with no acceptance check written"})
        elif row["status"] in FINISHED and not row["verified"]:
            gaps.append({"story": row["id"], "gap": "finished but no evidence that its acceptance check was run"})
        if row["status"] == "open" and row["commits"]:
            gaps.append({"story": row["id"], "gap": "commits landed but the story is still open in the plan"})
        if row["status"] == "dropped" and row["commits"]:
            gaps.append({"story": row["id"], "gap": "marked dropped but commits name it"})
        if row["reverted"]:
            gaps.append({"story": row["id"], "gap": "work was reverted; confirm what shipped in the end"})

    planned = [s for s in stories if s["origin"] == "planned"]
    non_merge = [c for c in commits if kinds[c["sha"]] != "merge"]
    summary = {
        "commits": len(commits),
        "merges": sum(1 for c in commits if kinds[c["sha"]] == "merge"),
        "stories_planned": len(planned),
        "stories_added": sum(1 for s in stories if s["origin"] == "added"),
        "ids_not_in_plan": len(unknown),
        "stories_split": sum(1 for s in stories if s["split_from"]),
        "stories_dropped": sum(1 for s in stories if s["status"] == "dropped"),
        "stories_done": sum(1 for s in stories if s["status"] == "done"),
        "stories_built_not_done": sum(1 for s in stories if s["status"] == "built"),
        "stories_open": sum(1 for s in stories if s["status"] == "open"),
        "stories_with_commits": sum(1 for r in story_rows if r["commits"] or r["merges"]),
        "stories_without_commits": sum(1 for r in story_rows if not r["commits"] and not r["merges"]),
        "unplanned_commits": len(unplanned),
        "unplanned_share": round(len(unplanned) / len(non_merge), 3) if non_merge else 0.0,
        "reverts": sum(1 for c in commits if kinds[c["sha"]] == "revert"),
        "rework_after_merge": len(rework),
        "possible_followups": len(possible),
        "evidence_gaps": len(gaps),
    }
    report = {
        "range": {
            "first": commits[0]["sha"][:12] if commits else None,
            "last": commits[-1]["sha"][:12] if commits else None,
            "from": commits[0]["date"].date().isoformat() if commits else None,
            "to": commits[-1]["date"].date().isoformat() if commits else None,
        },
        "notes": notes,
        "summary": summary,
        "stories": story_rows,
        "unplanned_commits": [{"sha": c["sha"][:12], "kind": kinds[c["sha"]], "subject": c["subject"]}
                              for c in unplanned],
        "ids_not_in_plan": {k: v for k, v in sorted(unknown.items())},
        "rework_after_merge": rework,
        "possible_followups": possible,
        "churn": churn_table(commits, story_files, top),
        "gaps": gaps,
    }
    if not commits:
        notes.append("no commits in the range: check the range or dates before reading anything else")
    if not stories:
        summary["unplanned_commits"] = None
        summary["unplanned_share"] = None
        report["unplanned_commits"] = []
    if forge is not None:
        report["forge"] = analyse_forge(forge, stories, main_branch)
    return report


def render_measure(report: dict) -> str:
    s = report["summary"]
    r = report["range"]
    lines = [f"Range: {r['first']}..{r['last']} ({r['from']} to {r['to']}), {s['commits']} commits, "
             f"{s['merges']} merges"]
    for note in report["notes"]:
        lines.append(f"Note: {note}")
    lines += [
        "",
        "Plan against actual",
        f"  planned {s['stories_planned']}, added {s['stories_added']}, ids in commits but not in plan "
        f"{s['ids_not_in_plan']}, split {s['stories_split']}, dropped {s['stories_dropped']}",
        f"  done {s['stories_done']}, built not done {s['stories_built_not_done']}, open {s['stories_open']}",
        f"  stories with commits {s['stories_with_commits']}, without {s['stories_without_commits']}",
        ("  unplanned commits: not measured without a plan" if s["unplanned_commits"] is None else
         f"  unplanned commits {s['unplanned_commits']} ({s['unplanned_share']:.0%} of non-merge commits)"),
        f"  reverts {s['reverts']}, rework after merge {s['rework_after_merge']}, "
        f"possible follow-ups {s['possible_followups']}",
        "",
        "Stories",
    ]
    for row in report["stories"]:
        est = "" if row["estimate"] is None else f", estimate {row['estimate']:g}"
        lines.append(f"  {row['id']} [{row['status']}{', added' if row['origin'] == 'added' else ''}] "
                     f"{row['commits']} commits over {row['active_days']} day(s){est}, "
                     f"rework after merge {row['rework_after_merge']}"
                     f"{', REVERTED' if row['reverted'] else ''}")
    if report["gaps"]:
        lines += ["", "Evidence gaps"]
        lines += [f"  {g['story']}: {g['gap']}" for g in report["gaps"]]
    if report["rework_after_merge"]:
        lines += ["", "Rework after merge"]
        lines += [f"  {x['story']} {x['sha']} {x['kind']}: {x['subject']}" for x in report["rework_after_merge"]]
    if report["possible_followups"]:
        lines += ["", "Possible follow-up fixes (no story id; confirm by reading the diff)"]
        lines += [f"  {x['sha']} -> {', '.join(x['stories'])}: {x['subject']}" for x in report["possible_followups"]]
    if report["ids_not_in_plan"]:
        lines += ["", "Ids in commits that the plan does not list"]
        lines += [f"  {k}: {', '.join(v)}" for k, v in report["ids_not_in_plan"].items()]
    if report["unplanned_commits"]:
        lines += ["", "Commits naming no story"]
        lines += [f"  {x['sha']} {x['kind']}: {x['subject']}" for x in report["unplanned_commits"]]
    if report["churn"]:
        lines += ["", "Most-changed files (non-merge commits)"]
        for row in report["churn"]:
            binary = f", {row['binary_revisions']} unmeasured" if row["binary_revisions"] else ""
            stories = f", stories {', '.join(row['stories'])}" if row["stories"] else ""
            lines.append(f"  {row['path']}: {row['commits']} commits, +{row['added']} -{row['deleted']}"
                         f"{binary}{stories}")
    if "forge" in report:
        f = report["forge"]
        rate = "n/a" if f["ci_failure_rate"] is None else f"{f['ci_failure_rate']:.0%}"
        main = "n/a" if f["ci_failure_rate_main"] is None else f"{f['ci_failure_rate_main']:.0%}"
        lines += ["", "Reviews and CI",
                  f"  pull requests {f['pull_requests']}, with 3+ review rounds "
                  f"{len(f['pull_requests_with_3plus_rounds'])}, naming no story {len(f['pull_requests_naming_no_story'])}",
                  f"  CI runs {f['ci_runs']}, failure rate {rate}, on main {main}"]
    return "\n".join(lines)


# --------------------------------------------------------------------------- actions


GROUP_OWNER = re.compile(
    r"^(the\s+)?(team|whole team|everyone|everybody|all|we|us|devs|developers|engineering|eng|"
    r"someone|somebody|anyone|nobody|tbd|tbc|todo|n/?a|none|unassigned|\?+|-+)\.?$",
    re.I,
)
VAGUE_ACTION = re.compile(
    r"\b(be (more )?(careful|mindful|aware|diligent)|try (to|harder)|remember to|communicate better|"
    r"improve communication|do better|pay (more )?attention|keep in mind|be vigilant)\b",
    re.I,
)
VAGUE_CHECK = re.compile(
    r"^\s*(it'?s? )?(done|better|improved|fixed|ok|okay|good|working|monitor(ed|ing)?|ongoing|as needed|"
    r"team agrees?|we feel|feels? better|people (are|feel)|everyone knows|discuss(ed)?|"
    r"see (how it goes|next retro)|tbd|tbc|n/?a|\?+)\.?\s*$",
    re.I,
)
CONCRETE = re.compile(
    r"`[^`]+`|\b\S+/\S+|\b\S+\.(md|py|ya?ml|json|toml|sh|js|ts|go|rb|java|cfg|ini|sql)\b|\d|"
    r"\b(test|tests|ci|job|pipeline|script|lint|linter|check|alert|dashboard|query|command|exit|exits|"
    r"fails?|passes|runs?|exists?|merged|template|rule|gate|hook|field|column|label|report|count|"
    r"zero|none of|every|each)\b",
    re.I,
)
ACTION_FIELDS = {
    "owner": "owner", "who": "owner", "owned by": "owner",
    "due": "due", "due date": "due", "when": "due", "by": "due",
    "check": "check", "verify": "check", "verification": "check", "done when": "check", "how we know": "check",
    "status": "status", "evidence": "evidence", "proof": "evidence",
    "reason": "reason", "carried over": "carried_over", "carried": "carried_over",
    "id": "id", "action": "action", "item": "action", "what": "action", "action item": "action",
}
ACTION_ITEM = re.compile(r"^\s*[-*]\s+(?:\[([ xX~\-])\]\s+)?(?:\*\*)?([A-Za-z]+[-_.]?\d+)(?:\*\*)?\s*[:.)\-–—]\s*(.+?)\s*$")
ACTION_HEADING = re.compile(r"^#{2,5}\s+([A-Za-z]+[-_.]?\d+)\s*[:.)\-–—]\s*(.+?)\s*$")
ACTION_FIELD = re.compile(r"^\s*(?:[-*]\s+)?\**([A-Za-z][A-Za-z ]{0,20}?)\**\s*:\s*\**\s*(.*?)\s*$")
ACTION_STATUS = {
    "open": "open", "todo": "open", "to do": "open", "in progress": "open", "not landed": "open",
    "not done": "open", "no evidence found": "open", "carried over": "open", "planned": "open",
    "done": "done", "landed": "done", "complete": "done", "completed": "done", "closed": "done",
    "dropped": "dropped", "cancelled": "dropped", "canceled": "dropped", "won't do": "dropped",
    "wont do": "dropped", "superseded": "dropped",
}


def new_action(action_id: str, text: str) -> dict:
    return {"id": action_id.strip(), "action": text.strip(), "owner": "", "due": "", "check": "",
            "status": "open", "evidence": "", "reason": "", "carried_over": 0}


def set_action_field(item: dict, key: str, value: str) -> bool:
    name = ACTION_FIELDS.get(key.strip().lower())
    if not name:
        return False
    value = value.strip()
    if name == "status":
        item["status"] = ACTION_STATUS.get(value.lower().strip("*`_ "), "open")
        item["status_text"] = value
    elif name == "carried_over":
        number = re.match(r"^\s*(\d+)", value)
        item["carried_over"] = int(number.group(1)) if number else (1 if value.lower() in {"yes", "y", "true"} else 0)
    else:
        item[name] = value
    return True


def parse_actions_table(lines: list[str]) -> list[dict]:
    header = [c.strip().lower() for c in lines[0].strip().strip("|").split("|")]
    items = []
    for line in lines[2:]:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != len(header):
            raise InputError(f"table row has {len(cells)} cells, header has {len(header)}: {line.strip()}")
        item = new_action("", "")
        for key, value in zip(header, cells):
            set_action_field(item, key, value)
        items.append(item)
    return items


def parse_actions_markdown(text: str) -> list[dict]:
    items: list[dict] = []
    current: dict | None = None
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{3,}", lines[i + 1]):
            block = [line]
            j = i + 1
            while j < len(lines) and lines[j].strip().startswith("|"):
                block.append(lines[j])
                j += 1
            header = [c.strip().lower() for c in line.strip().strip("|").split("|")]
            if any(ACTION_FIELDS.get(h) in {"owner", "action"} for h in header):
                items.extend(parse_actions_table(block))
            current = None
            i = j
            continue
        heading = ACTION_HEADING.match(line)
        entry = None if heading else ACTION_ITEM.match(line)
        if heading:
            current = new_action(heading.group(1), heading.group(2))
            items.append(current)
        elif entry:
            current = new_action(entry.group(2), entry.group(3))
            if entry.group(1) is not None:
                current["status"] = {"x": "done", "X": "done", "~": "dropped", "-": "dropped"}.get(entry.group(1), "open")
            items.append(current)
        elif line.startswith("#"):
            current = None
        elif current is not None:
            field = ACTION_FIELD.match(line)
            if field:
                set_action_field(current, field.group(1), field.group(2))
        i += 1
    return items


def load_actions(path: Path) -> tuple[list[dict], str | None]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(f"cannot read actions {path}: {exc}") from exc
    date = None
    if text.lstrip().startswith(("{", "[")):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise InputError(f"actions {path} is not valid JSON: {exc}") from exc
        raw_items = data.get("actions") if isinstance(data, dict) else data
        if isinstance(data, dict) and data.get("date"):
            date = str(data["date"])
        if not isinstance(raw_items, list):
            raise InputError("actions JSON needs a list or {\"actions\": [...]}")
        items = []
        for raw in raw_items:
            if not isinstance(raw, dict):
                raise InputError("each action must be an object")
            item = new_action(str(raw.get("id", "")), str(raw.get("action", raw.get("text", ""))))
            for key in ("owner", "due", "check", "status", "evidence", "reason"):
                if raw.get(key) not in (None, ""):
                    set_action_field(item, key, str(raw[key]))
            if isinstance(raw.get("carried_over"), int):
                item["carried_over"] = raw["carried_over"]
            items.append(item)
    else:
        items = parse_actions_markdown(text)
        match = re.search(r"^\s*date\s*:\s*(\d{4}-\d{2}-\d{2})\s*$", text, re.M | re.I)
        date = match.group(1) if match else None
    if not items:
        raise InputError(f"no action items found in {path}; see references/input-formats.md")
    return items, date


def check_actions(items: list[dict], today: dt.date, max_open: int = 3, horizon_days: int = 90,
                  previous: list[dict] | None = None) -> list[str]:
    findings: list[str] = []
    seen: Counter = Counter(i["id"].lower() for i in items if i["id"])
    for dup in sorted(k for k, n in seen.items() if n > 1):
        findings.append(f"{dup}: id used more than once; follow-up by id cannot tell them apart")
    for index, item in enumerate(items, 1):
        label = item["id"] or f"item {index}"
        if not item["id"]:
            findings.append(f"{label}: no id; the next retrospective cannot follow it up")
        if not item["action"].strip():
            findings.append(f"{label}: no action text")
        elif VAGUE_ACTION.search(item["action"]):
            findings.append(f"{label}: action is an intention ('{item['action']}'); name the change to a "
                            "check, file, template or process step instead")
        if item["status"] == "done":
            if not item["evidence"].strip():
                findings.append(f"{label}: marked done with no evidence (commit, file, run or link)")
            continue
        if item["status"] == "dropped":
            if not item["reason"].strip():
                findings.append(f"{label}: dropped with no reason recorded")
            continue
        owner = item["owner"].strip()
        if not owner:
            findings.append(f"{label}: no owner")
        elif GROUP_OWNER.match(owner) or re.search(r"\b(and|&)\b|,|/", owner):
            findings.append(f"{label}: owner '{owner}' is not one accountable person or role")
        due = item["due"].strip()
        if not due:
            findings.append(f"{label}: no due date")
        elif not DATE_ONLY.match(due):
            findings.append(f"{label}: due '{due}' is not a date in YYYY-MM-DD form")
        else:
            try:
                due_date = dt.date.fromisoformat(due)
            except ValueError:
                findings.append(f"{label}: due '{due}' is not a real date")
            else:
                if due_date < today:
                    findings.append(f"{label}: overdue (due {due}, today {today.isoformat()})")
                elif (due_date - today).days > horizon_days:
                    findings.append(f"{label}: due more than {horizon_days} days away; split it or drop it")
        check = item["check"].strip()
        if not check:
            findings.append(f"{label}: no check that shows it is done")
        elif VAGUE_CHECK.match(check) or not CONCRETE.search(check):
            findings.append(f"{label}: check '{check}' cannot be run or observed by someone else")
        if item["carried_over"] >= 2:
            findings.append(f"{label}: carried over {item['carried_over']} times; decide to fund it, "
                            "re-scope it or drop it with a reason")
    open_items = [i for i in items if i["status"] == "open"]
    if len(open_items) > max_open:
        findings.append(f"{len(open_items)} open action items; keep at most {max_open} so they get done "
                        "(drop or merge the rest, with a reason)")
    if previous is not None:
        current_ids = {i["id"].lower() for i in items if i["id"]}
        for old in previous:
            if old["status"] == "open" and old["id"] and old["id"].lower() not in current_ids:
                findings.append(f"{old['id']}: open in the previous retrospective and not followed up here "
                                "(record landed with evidence, not landed, or dropped with a reason)")
    return findings


# --------------------------------------------------------------------------- cli


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="retro_evidence.py",
        description="Measure plan against actual from git history, and check retrospective action items.",
        epilog="Exit codes: 0 ok, 1 problems found, 2 usage or input error.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="mode", metavar="{measure,check-actions}")
    m = sub.add_parser("measure", help="plan against actual from commits",
                       description="Plan against actual from commits. Read-only.",
                       epilog="Export format for --log:\n  git -c core.quotePath=false log --reverse --no-renames "
                              "--numstat '--format=%x1e%H%x1f%P%x1f%aI%x1f%s%x1f%b%x1f' <range> > retro.log",
                       formatter_class=argparse.RawDescriptionHelpFormatter)
    src = m.add_mutually_exclusive_group(required=True)
    src.add_argument("--repo", type=Path, help="git repository to read (read-only)")
    src.add_argument("--log", type=Path, help="pre-exported log file (git format above, or JSON)")
    m.add_argument("--range", dest="rev_range", help="revision range, for example v1.4.0..v1.5.0")
    m.add_argument("--since", help="start date (git --since), with --repo")
    m.add_argument("--until", help="end date (git --until), with --repo")
    m.add_argument("--plan", type=Path, help="plan file: Markdown stories or JSON with ids")
    m.add_argument("--forge", type=Path, help="JSON with pull_requests and ci_runs (optional)")
    m.add_argument("--main-branch", default="main", help="branch name for the mainline CI rate (default main)")
    m.add_argument("--top", type=int, default=10, help="how many most-changed files to list (default 10)")
    m.add_argument("--strict", action="store_true", help="exit 1 when evidence gaps are found")
    m.add_argument("--json", action="store_true", help="print JSON")
    a = sub.add_parser("check-actions", help="validate an action-items file",
                       description="Validate retrospective action items: owner, due date, check, count.")
    a.add_argument("actions", type=Path, help="action items (Markdown list or table, or JSON)")
    a.add_argument("--previous", type=Path, help="previous retrospective's action items, to check follow-up")
    a.add_argument("--max-open", type=int, default=3, help="most open items allowed (default 3)")
    a.add_argument("--horizon-days", type=int, default=90, help="flag due dates further out than this (default 90)")
    a.add_argument("--today", help="date to judge due dates against, YYYY-MM-DD (default: the file's date: line, else today)")
    a.add_argument("--json", action="store_true", help="print JSON")
    return parser


def run_measure(args: argparse.Namespace) -> int:
    if args.log and (args.rev_range or args.since or args.until):
        raise InputError("--range, --since and --until apply to --repo; export the log with the range instead")
    if args.top < 1:
        raise InputError("--top must be at least 1")
    stories = load_plan(args.plan) if args.plan else []
    forge = None
    if args.forge:
        try:
            forge = json.loads(args.forge.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise InputError(f"cannot read forge file {args.forge}: {exc}") from exc
    if args.repo:
        if not args.repo.exists():
            raise InputError(f"repository {args.repo} does not exist")
        commits = read_git(args.repo, args.rev_range, args.since, args.until)
    else:
        commits = load_log_file(args.log)
    report = measure(commits, stories, top=args.top, forge=forge, main_branch=args.main_branch)
    if not args.plan:
        report["notes"].append("no plan given: story counts, gaps and unplanned work are not measured")
    print(json.dumps(report, indent=2) if args.json else render_measure(report))
    return 1 if args.strict and report["gaps"] else 0


def run_check_actions(args: argparse.Namespace) -> int:
    if args.max_open < 1:
        raise InputError("--max-open must be at least 1")
    items, file_date = load_actions(args.actions)
    when = args.today or file_date
    try:
        today = dt.date.fromisoformat(when) if when else dt.date.today()
    except ValueError as exc:
        raise InputError(f"--today must be YYYY-MM-DD, got {when!r}") from exc
    previous = load_actions(args.previous)[0] if args.previous else None
    findings = check_actions(items, today, args.max_open, args.horizon_days, previous)
    if args.json:
        print(json.dumps({"items": len(items), "open": sum(1 for i in items if i["status"] == "open"),
                          "today": today.isoformat(), "findings": findings}, indent=2))
    else:
        open_count = sum(1 for i in items if i["status"] == "open")
        print(f"{len(items)} action items, {open_count} open, judged on {today.isoformat()}")
        if findings:
            print("\n".join(f"- {f}" for f in findings))
        else:
            print("OK: every open item has an owner, a due date and a check")
    return 1 if findings else 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.mode:
        parser.print_usage(sys.stderr)
        print("retro_evidence.py: error: choose a mode: measure or check-actions", file=sys.stderr)
        return 2
    try:
        return run_measure(args) if args.mode == "measure" else run_check_actions(args)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
