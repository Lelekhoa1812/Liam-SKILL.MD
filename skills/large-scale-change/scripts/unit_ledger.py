#!/usr/bin/env python3
"""Keep a ledger of every unit in a large code change and gate on its end state.

A unit is one file, or one matching line, that still uses the old thing (an old
function, logger, import, API or framework call). The ledger records each unit's
status, owner and reason, so the long tail cannot quietly disappear. This script
reads the tree; it never rewrites code.

Subcommands:

  init    search a tree for a regex or literal pattern and write a new ledger
  scan    search again and reconcile: new usages become `new`, units with no
          remaining match are listed (and marked `done` with --mark-done), and a
          `done` unit that matches again is reopened
  set     change the status of one or more units, with a reason; `skipped` and
          `exception` also need an owner; `done` is refused while the unit's file
          still matches
  report  counts per status and per directory, plus every exception and blocker
  gate    exit 1 while any unit is open, an exception lacks an owner or reason or
          has expired, or the pattern matches anywhere an allowed exception does
          not cover

Usage:

  unit_ledger.py init   --ledger change.json --root . --pattern 'legacyLog\\.write\\(' \\
                        --include 'src/*' --exclude '*/generated/*' [--per match]
  unit_ledger.py scan   --ledger change.json [--mark-done]
  unit_ledger.py set    --ledger change.json --status exception --reason "auditors parse this format" \\
                        --owner payments-team --until 2027-03-31 src/payments/export.ts
  unit_ledger.py report --ledger change.json [--depth 2] [--json]
  unit_ledger.py gate   --ledger change.json [--json]

The ledger is JSON (full history) or CSV (one row per unit, metadata in a
leading `# meta:` line), chosen by the file extension or --format.

Exit codes: 0 ok, 1 the gate or a `set done` check found problems,
2 usage or input error (bad pattern, unreadable ledger, unknown unit).
Standard library only; no network access.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import fnmatch
import hashlib
import io
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

VERSION = 1
STATUSES = ("pending", "new", "in-progress", "blocked", "done", "skipped", "exception")
NEEDS_REASON = {"blocked", "skipped", "exception"}
NEEDS_OWNER = {"skipped", "exception"}
OPEN = {"pending", "new", "in-progress", "blocked", "skipped"}
SKIP_DIRS = {".git", ".hg", ".svn"}
CSV_FIELDS = ["id", "path", "line", "text", "matches", "status", "owner", "reason", "until", "history"]
BINARY_PROBE = 8192


class UsageError(Exception):
    """Bad arguments or unreadable input: exit 2."""


# ---------------------------------------------------------------- searching


def compile_pattern(meta: dict) -> re.Pattern:
    text = meta["pattern"]
    if meta.get("literal"):
        text = re.escape(text)
    flags = re.IGNORECASE if meta.get("ignore_case") else 0
    try:
        return re.compile(text, flags)
    except re.error as exc:
        raise UsageError(f"invalid pattern {meta['pattern']!r}: {exc}") from exc


def selected(rel: str, include: list[str], exclude: list[str]) -> bool:
    """Globs match the whole path relative to the root; `*` crosses folders."""
    if include and not any(fnmatch.fnmatchcase(rel, g) for g in include):
        return False
    return not any(fnmatch.fnmatchcase(rel, g) for g in exclude)


def read_text(path: Path) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:BINARY_PROBE]:
        return None
    return data.decode("utf-8", errors="replace")


LEDGER_HEAD = re.compile(r'^(# meta: \{"version"|\{\s*"meta": \{\s*"version")')


def is_ledger(text: str) -> bool:
    """A ledger written by this script lists the old usages it tracks; never count it."""
    return bool(LEDGER_HEAD.match(text[:200]))


def match_key(rel: str, line_text: str, occurrence: int) -> str:
    digest = hashlib.sha1(line_text.strip().encode("utf-8")).hexdigest()[:10]
    return f"{rel}#{digest}" + (f"-{occurrence}" if occurrence else "")


def search(root: Path, meta: dict, skip: set[Path]) -> dict[str, dict]:
    """Return unit id -> {path, line, text, matches} for every current usage."""
    if not root.is_dir():
        raise UsageError(f"root is not a folder: {root}")
    pattern = compile_pattern(meta)
    include, exclude = meta.get("include") or [], meta.get("exclude") or []
    per_match = meta.get("per") == "match"
    found: dict[str, dict] = {}
    skip_resolved = {p.resolve() for p in skip}
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            path = Path(folder) / name
            if path.resolve() in skip_resolved:
                continue
            rel = path.relative_to(root).as_posix()
            if not selected(rel, include, exclude):
                continue
            text = read_text(path)
            if text is None or is_ledger(text):
                continue
            seen: Counter = Counter()
            hits = []
            for number, line in enumerate(text.splitlines(), 1):
                count = len(pattern.findall(line))
                if count:
                    hits.append((number, line, count))
            if not hits:
                continue
            if not per_match:
                first = hits[0]
                found[rel] = {
                    "path": rel,
                    "line": first[0],
                    "text": first[1].strip()[:200],
                    "matches": sum(h[2] for h in hits),
                }
                continue
            for number, line, count in hits:
                stripped = line.strip()
                key = match_key(rel, stripped, seen[stripped])
                seen[stripped] += 1
                found[key] = {"path": rel, "line": number, "text": stripped[:200], "matches": count}
    return found


# ---------------------------------------------------------------- ledger I/O


def ledger_format(path: Path, explicit: str | None) -> str:
    if explicit:
        return explicit
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return "csv"
    if suffix == ".json":
        return "json"
    raise UsageError(f"cannot tell the ledger format from {path.name}; use .json, .csv or --format")


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def load(path: Path, fmt: str | None = None) -> dict:
    fmt = ledger_format(path, fmt)
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise UsageError(f"ledger not found: {path} (run init first)") from exc
    except OSError as exc:
        raise UsageError(f"cannot read ledger {path}: {exc}") from exc
    if fmt == "json":
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise UsageError(f"ledger {path} is not valid JSON: {exc}") from exc
    else:
        data = load_csv(raw, path)
    return validate_ledger(data, path)


def load_csv(raw: str, path: Path) -> dict:
    lines = raw.splitlines(keepends=True)
    if not lines or not lines[0].startswith("# meta:"):
        raise UsageError(f"CSV ledger {path} has no leading '# meta:' line")
    try:
        meta = json.loads(lines[0][len("# meta:"):])
    except json.JSONDecodeError as exc:
        raise UsageError(f"CSV ledger {path} has an unreadable meta line: {exc}") from exc
    units = {}
    for row in csv.DictReader(io.StringIO("".join(lines[1:]))):
        if not row.get("id"):
            raise UsageError(f"CSV ledger {path} has a row with no id")
        try:
            history = json.loads(row.get("history") or "[]")
        except json.JSONDecodeError as exc:
            raise UsageError(f"CSV ledger {path}: unreadable history for {row['id']}") from exc
        units[row["id"]] = {
            "path": row.get("path") or "",
            "line": int(row["line"]) if (row.get("line") or "").isdigit() else 0,
            "text": row.get("text") or "",
            "matches": int(row["matches"]) if (row.get("matches") or "").isdigit() else 0,
            "status": row.get("status") or "",
            "owner": row.get("owner") or "",
            "reason": row.get("reason") or "",
            "until": row.get("until") or "",
            "history": history,
        }
    return {"meta": meta, "units": units}


def validate_ledger(data: object, path: Path) -> dict:
    if not isinstance(data, dict) or not isinstance(data.get("meta"), dict) or not isinstance(data.get("units"), dict):
        raise UsageError(f"ledger {path} must hold 'meta' and 'units' objects")
    meta = data["meta"]
    if not isinstance(meta.get("pattern"), str) or not meta["pattern"]:
        raise UsageError(f"ledger {path} has no pattern in meta")
    for uid, unit in data["units"].items():
        if not isinstance(unit, dict):
            raise UsageError(f"ledger {path}: unit {uid} is not an object")
        if unit.get("status") not in STATUSES:
            raise UsageError(f"ledger {path}: unit {uid} has unknown status {unit.get('status')!r}")
        unit.setdefault("history", [])
        for field in ("owner", "reason", "until", "text", "path"):
            unit[field] = unit.get(field) or ""
    return data


def save(ledger: dict, path: Path, fmt: str | None = None) -> None:
    fmt = ledger_format(path, fmt)
    ledger["units"] = dict(sorted(ledger["units"].items()))
    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "json":
        body = json.dumps(ledger, indent=2, ensure_ascii=False) + "\n"
    else:
        out = io.StringIO()
        out.write("# meta: " + json.dumps(ledger["meta"], ensure_ascii=False) + "\n")
        writer = csv.DictWriter(out, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for uid, unit in ledger["units"].items():
            row = {f: unit.get(f, "") for f in CSV_FIELDS}
            row["id"] = uid
            row["history"] = json.dumps(unit.get("history", []), ensure_ascii=False)
            writer.writerow(row)
        body = out.getvalue()
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(body, encoding="utf-8")
    os.replace(tmp, path)


def root_of(ledger: dict, ledger_path: Path, override: str | None) -> Path:
    if override:
        return Path(override)
    return (ledger_path.resolve().parent / ledger["meta"].get("root", ".")).resolve()


def record(unit: dict, status: str, reason: str, owner: str = "", until: str = "") -> None:
    unit["status"] = status
    unit["reason"] = reason
    if owner or status in NEEDS_OWNER:
        unit["owner"] = owner or unit.get("owner", "")
    if status != "exception":
        unit["until"] = ""
    elif until:
        unit["until"] = until
    entry = {"at": now(), "status": status, "reason": reason}
    if owner:
        entry["owner"] = owner
    unit["history"].append(entry)


# ---------------------------------------------------------------- rules


def parse_day(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise UsageError(f"not a YYYY-MM-DD date: {value!r}") from exc


def exception_problem(unit: dict, today: dt.date) -> str | None:
    """Why an exception is not allowed at the gate, or None when it is."""
    if not unit.get("reason", "").strip():
        return "exception has no reason"
    if not unit.get("owner", "").strip():
        return "exception has no owner"
    until = unit.get("until", "").strip()
    if until:
        try:
            if dt.date.fromisoformat(until) < today:
                return f"exception expired on {until}"
        except ValueError:
            return f"exception has an unreadable expiry {until!r}"
    return None


def directory_of(path: str, depth: int) -> str:
    parts = path.split("/")[:-1]
    return "/".join(parts[:depth]) if parts else "."


# ---------------------------------------------------------------- commands


def cmd_init(args: argparse.Namespace) -> int:
    ledger_path = Path(args.ledger)
    if ledger_path.exists() and not args.force:
        raise UsageError(f"{ledger_path} exists; re-running init would discard its statuses. Use scan, or --force.")
    root = Path(args.root).resolve()
    rel_root = os.path.relpath(root, ledger_path.resolve().parent)
    meta = {
        "version": VERSION,
        "pattern": args.pattern,
        "literal": args.literal,
        "ignore_case": args.ignore_case,
        "per": args.per,
        "include": args.include or [],
        "exclude": args.exclude or [],
        "root": Path(rel_root).as_posix(),
        "created": now(),
    }
    found = search(root, meta, {ledger_path})
    units = {}
    for uid, hit in found.items():
        units[uid] = {**hit, "status": "pending", "owner": "", "reason": "", "until": "",
                      "history": [{"at": meta["created"], "status": "pending", "reason": "inventory"}]}
    ledger = {"meta": meta, "units": units}
    save(ledger, ledger_path, args.format)
    total = sum(u["matches"] for u in units.values())
    emit(args, {"units": len(units), "matches": total, "ledger": str(ledger_path)},
         f"inventory: {len(units)} unit(s), {total} match(es) -> {ledger_path}")
    if not units:
        print("warning: the pattern matched nothing; check the pattern, root and globs before trusting an empty inventory",
              file=sys.stderr)
    return 0


def reconcile(ledger: dict, found: dict[str, dict], mark_done: bool) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {"new": [], "resolved": [], "reopened": [], "marked_done": []}
    units = ledger["units"]
    for uid, hit in found.items():
        unit = units.get(uid)
        if unit is None:
            units[uid] = {**hit, "status": "new", "owner": "", "reason": "", "until": "",
                          "history": [{"at": now(), "status": "new", "reason": "found by scan"}]}
            result["new"].append(uid)
            continue
        unit.update(hit)
        if unit["status"] == "done":
            record(unit, "pending", "reopened: the pattern matches this unit again")
            result["reopened"].append(uid)
    for uid, unit in units.items():
        if uid in found or unit["status"] == "done":
            continue
        result["resolved"].append(uid)
        unit["matches"] = 0
        if mark_done:
            record(unit, "done", "scan: no remaining match")
            result["marked_done"].append(uid)
    return result


def cmd_scan(args: argparse.Namespace) -> int:
    ledger_path = Path(args.ledger)
    ledger = load(ledger_path, args.format)
    found = search(root_of(ledger, ledger_path, args.root), ledger["meta"], {ledger_path})
    result = reconcile(ledger, found, args.mark_done)
    save(ledger, ledger_path, args.format)
    lines = [f"scan: {len(found)} unit(s) still match; {len(result['new'])} new, "
             f"{len(result['resolved'])} with no remaining match, {len(result['reopened'])} reopened"]
    for label in ("new", "reopened", "resolved"):
        for uid in result[label]:
            lines.append(f"  {label}: {uid}")
    if result["resolved"] and not args.mark_done:
        lines.append("  review the resolved units, then mark them done (set --status done, or scan --mark-done)")
    emit(args, result, "\n".join(lines))
    return 0


def resolve_ids(ledger: dict, selectors: list[str]) -> list[str]:
    chosen: list[str] = []
    for sel in selectors:
        if sel in ledger["units"]:
            hits = [sel]
        else:
            hits = [uid for uid, u in ledger["units"].items()
                    if fnmatch.fnmatchcase(uid, sel) or fnmatch.fnmatchcase(u.get("path", ""), sel)]
        if not hits:
            raise UsageError(f"no unit matches {sel!r}")
        chosen.extend(h for h in hits if h not in chosen)
    return chosen


def cmd_set(args: argparse.Namespace) -> int:
    status = args.status
    if not args.reason or not args.reason.strip():
        raise UsageError("every status change needs --reason")
    if status in NEEDS_OWNER and not (args.owner or "").strip():
        raise UsageError(f"status {status} needs --owner: a person or team who answers for it")
    if args.until:
        if status != "exception":
            raise UsageError("--until applies only to status exception")
        parse_day(args.until)
    ledger_path = Path(args.ledger)
    ledger = load(ledger_path, args.format)
    ids = resolve_ids(ledger, args.units)
    if status == "done" and not args.force:
        found = search(root_of(ledger, ledger_path, args.root), ledger["meta"], {ledger_path})
        per_match = ledger["meta"].get("per") == "match"
        still = [uid for uid in ids if (uid in found if per_match else ledger["units"][uid]["path"] in found)]
        if still:
            for uid in still:
                print(f"refused: {uid} still matches the pattern; finish it or record an exception", file=sys.stderr)
            return 1
    for uid in ids:
        record(ledger["units"][uid], status, args.reason.strip(), (args.owner or "").strip(), args.until or "")
    save(ledger, ledger_path, args.format)
    emit(args, {"updated": ids, "status": status}, f"set {len(ids)} unit(s) to {status}")
    return 0


def build_report(ledger: dict, depth: int, today: dt.date) -> dict:
    by_status = Counter(u["status"] for u in ledger["units"].values())
    by_dir: dict[str, Counter] = defaultdict(Counter)
    exceptions, blocked = [], []
    for uid, unit in ledger["units"].items():
        by_dir[directory_of(unit.get("path", uid), depth)][unit["status"]] += 1
        if unit["status"] == "exception":
            exceptions.append({"id": uid, "owner": unit["owner"], "reason": unit["reason"], "until": unit["until"],
                               "problem": exception_problem(unit, today)})
        elif unit["status"] in ("blocked", "skipped"):
            blocked.append({"id": uid, "status": unit["status"], "owner": unit["owner"], "reason": unit["reason"]})
    total = len(ledger["units"])
    return {
        "total": total,
        "done": by_status.get("done", 0),
        "by_status": {s: by_status.get(s, 0) for s in STATUSES},
        "by_directory": {d: dict(c) for d, c in sorted(by_dir.items())},
        "exceptions": exceptions,
        "blocked_or_skipped": blocked,
    }


def cmd_report(args: argparse.Namespace) -> int:
    ledger = load(Path(args.ledger), args.format)
    rep = build_report(ledger, args.depth, parse_day(args.today) if args.today else dt.date.today())
    lines = [f"{rep['done']}/{rep['total']} done"]
    lines.append("by status: " + ", ".join(f"{s} {n}" for s, n in rep["by_status"].items() if n))
    lines.append("by directory:")
    for folder, counts in rep["by_directory"].items():
        open_count = sum(n for s, n in counts.items() if s in OPEN)
        detail = ", ".join(f"{s} {n}" for s, n in sorted(counts.items()))
        lines.append(f"  {folder}: {detail}" + (f"  ({open_count} open)" if open_count else ""))
    for item in rep["exceptions"]:
        flag = f"  [{item['problem']}]" if item["problem"] else ""
        until = f" until {item['until']}" if item["until"] else ""
        lines.append(f"exception {item['id']}: owner {item['owner'] or '-'}{until}: {item['reason'] or '-'}{flag}")
    for item in rep["blocked_or_skipped"]:
        lines.append(f"{item['status']} {item['id']}: owner {item['owner'] or '-'}: {item['reason'] or '-'}")
    emit(args, rep, "\n".join(lines))
    return 0


def gate_findings(ledger: dict, found: dict[str, dict], today: dt.date) -> list[dict]:
    findings: list[dict] = []
    per_match = ledger["meta"].get("per") == "match"
    allowed: set[str] = set()
    for uid, unit in sorted(ledger["units"].items()):
        status = unit["status"]
        if status == "done":
            continue
        if status == "exception":
            problem = exception_problem(unit, today)
            if problem:
                findings.append({"id": uid, "kind": "exception", "detail": problem})
            else:
                allowed.add(uid)
            continue
        findings.append({"id": uid, "kind": "open", "detail": f"status {status}"
                         + (f": {unit['reason']}" if unit.get("reason") else "")})
    allowed_paths = {ledger["units"][uid]["path"] for uid in allowed}
    for uid, hit in sorted(found.items()):
        covered = uid in allowed if per_match else hit["path"] in allowed_paths
        if covered:
            continue
        known = ledger["units"].get(uid)
        if known is not None and known["status"] != "done":
            continue  # already reported as open or as a bad exception
        why = "matches again after being marked done" if known else "usage not in the ledger"
        findings.append({"id": uid, "kind": "match", "detail": f"{why} ({hit['path']}:{hit['line']}: {hit['text'][:80]})"})
    return findings


def cmd_gate(args: argparse.Namespace) -> int:
    ledger_path = Path(args.ledger)
    ledger = load(ledger_path, args.format)
    today = parse_day(args.today) if args.today else dt.date.today()
    found = search(root_of(ledger, ledger_path, args.root), ledger["meta"], {ledger_path})
    findings = gate_findings(ledger, found, today)
    total = len(ledger["units"])
    done = sum(1 for u in ledger["units"].values() if u["status"] == "done")
    result = {"passed": not findings, "total": total, "done": done, "findings": findings}
    if findings:
        lines = [f"gate: FAIL ({len(findings)} problem(s); {done}/{total} done)"]
        lines += [f"  {f['kind']}: {f['id']}: {f['detail']}" for f in findings]
    else:
        lines = [f"gate: pass ({done}/{total} done, {total - done} allowed exception(s))"]
    emit(args, result, "\n".join(lines))
    return 1 if findings else 0


# ---------------------------------------------------------------- CLI


def emit(args: argparse.Namespace, data: object, text: str) -> None:
    if getattr(args, "json", False):
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print(text)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ledger of units in a large code change, with a gate on the end state. Never rewrites code.",
        epilog="Exit codes: 0 ok, 1 gate or check failed, 2 usage or input error.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser, root: bool = True) -> None:
        p.add_argument("--ledger", required=True, help="ledger file (.json or .csv)")
        p.add_argument("--format", choices=("json", "csv"), help="ledger format when the extension does not say")
        if root:
            p.add_argument("--root", help="tree to search (default: the root stored in the ledger)")
        p.add_argument("--json", action="store_true", help="print machine-readable output")

    p = sub.add_parser("init", help="build a new ledger from a search")
    p.add_argument("--ledger", required=True, help="ledger file to create (.json or .csv)")
    p.add_argument("--format", choices=("json", "csv"))
    p.add_argument("--root", default=".", help="tree to search (default: current folder)")
    p.add_argument("--pattern", required=True, help="regex (or literal with --literal) for one old usage, matched per line")
    p.add_argument("--literal", action="store_true", help="treat the pattern as plain text")
    p.add_argument("--ignore-case", action="store_true")
    p.add_argument("--include", action="append", help="glob on the path relative to root; repeatable")
    p.add_argument("--exclude", action="append", help="glob on the path relative to root; repeatable")
    p.add_argument("--per", choices=("file", "match"), default="file", help="one unit per file (default) or per matching line")
    p.add_argument("--force", action="store_true", help="overwrite an existing ledger and its statuses")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("scan", help="search again and reconcile the ledger")
    common(p)
    p.add_argument("--mark-done", action="store_true", help="mark units with no remaining match as done")
    p.set_defaults(func=cmd_scan)

    p = sub.add_parser("set", help="change unit status with a reason")
    common(p)
    p.add_argument("units", nargs="+", help="unit ids, or globs on unit id or path")
    p.add_argument("--status", required=True, choices=STATUSES)
    p.add_argument("--reason", help="why (required)")
    p.add_argument("--owner", help="person or team who answers for it (required for skipped and exception)")
    p.add_argument("--until", help="YYYY-MM-DD review or expiry date for an exception")
    p.add_argument("--force", action="store_true", help="mark done even though the unit still matches")
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("report", help="counts per status and per directory")
    common(p, root=False)
    p.add_argument("--depth", type=int, default=1, help="directory levels to group by (default 1)")
    p.add_argument("--today", help="YYYY-MM-DD to judge exception expiry (default: today)")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("gate", help="exit 1 until the end state holds")
    common(p)
    p.add_argument("--today", help="YYYY-MM-DD to judge exception expiry (default: today)")
    p.set_defaults(func=cmd_gate)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, "depth", 1) < 1:
        print("error: --depth must be 1 or more", file=sys.stderr)
        return 2
    try:
        return args.func(args)
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
