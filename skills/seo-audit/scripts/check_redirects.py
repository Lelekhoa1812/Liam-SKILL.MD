#!/usr/bin/env python3
"""Check a URL migration's redirect map: one permanent hop to the right page.

The map is a CSV of old,new URL pairs (absolute URLs, or paths resolved against
--base). Responses come from one of two places:

  --responses FILE  a JSON response map, for offline checks and tests
  --live            HEAD requests (GET when HEAD is refused) to the hosts named
                    with --allow-host; only after the site owner agrees

Redirects are followed by hand, one hop at a time, and a host that is not
allowed is never contacted. Reported per row: chains, loops, codes other than
301 or 308, wrong final targets, targets that do not answer 200, old URLs that
do not redirect, redirects to hosts that are not allowed, and unknown or failed
responses. The map itself is checked for duplicate sources, self-redirects and
rows whose target is another row's source.

Exit codes: 0 every row passed, 1 findings, 2 bad input or refused request.
Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urljoin, urlsplit, urlunsplit

PERMANENT = {301, 308}
HEADER_WORDS = {"old", "from", "source", "old_url", "old url", "src"}
USER_AGENT = "redirect-check/1.0 (+site owner requested)"

Lookup = Callable[[str], "Optional[tuple[int, Optional[str]]]"]


class InputError(Exception):
    """Bad arguments or unreadable input; exit code 2."""


def host_of(url: str) -> str:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    port = parts.port
    if port and not (parts.scheme == "http" and port == 80) and not (parts.scheme == "https" and port == 443):
        host = f"{host}:{port}"
    return host


def normalise(url: str, slash_equal: bool = False) -> str:
    """Canonical spelling for comparison: lowercase scheme and host, no default port, no fragment."""
    parts = urlsplit(url)
    path = parts.path or "/"
    if slash_equal and len(path) > 1:
        path = path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), host_of(url), path, parts.query, ""))


def absolute(value: str, base: Optional[str], where: str) -> str:
    value = value.strip()
    parts = urlsplit(value)
    if parts.scheme:
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise InputError(f"{where}: only http and https URLs are supported: {value}")
        if parts.username or parts.password:
            raise InputError(f"{where}: URLs with credentials are refused: {value}")
        try:
            host_of(value)
        except ValueError as error:
            raise InputError(f"{where}: malformed URL {value}: {error}") from error
        return value
    if not base:
        raise InputError(f"{where}: '{value}' is a path; pass --base to resolve it")
    if not value.startswith("/"):
        raise InputError(f"{where}: paths must start with '/': {value}")
    return urljoin(base, value)


def read_map(path: Path, base: Optional[str], slash_equal: bool) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise InputError(f"cannot read {path}: {error}") from error
    rows = []
    for number, cells in enumerate(csv.reader(text.splitlines()), 1):
        cells = [c.strip() for c in cells]
        if not any(cells) or cells[0].startswith("#"):
            continue
        if not rows and cells[0].lower() in HEADER_WORDS:
            continue
        if len(cells) < 2 or not cells[0] or not cells[1]:
            raise InputError(f"{path.name} line {number}: expected old,new")
        old = absolute(cells[0], base, f"{path.name} line {number}")
        new = absolute(cells[1], base, f"{path.name} line {number}")
        rows.append({"line": number, "old": old, "new": new,
                     "old_key": normalise(old, slash_equal), "new_key": normalise(new, slash_equal)})
    if not rows:
        raise InputError(f"{path.name} has no redirect rows")
    return rows


def map_problems(rows: list[dict]) -> list[dict]:
    """Problems visible in the map alone, before any response is looked at."""
    problems = []
    by_old: dict[str, dict] = {}
    for row in rows:
        if row["old_key"] == row["new_key"]:
            problems.append({"kind": "self-redirect", "line": row["line"], "old": row["old"],
                             "detail": "the row redirects a URL to itself"})
        first = by_old.get(row["old_key"])
        if first is None:
            by_old[row["old_key"]] = row
        elif first["new_key"] == row["new_key"]:
            problems.append({"kind": "duplicate", "line": row["line"], "old": row["old"],
                             "detail": f"repeats line {first['line']}"})
        else:
            problems.append({"kind": "conflict", "line": row["line"], "old": row["old"],
                             "detail": f"line {first['line']} sends it to {first['new']}, this line to {row['new']}"})
    for row in rows:
        if row["old_key"] == row["new_key"] or by_old.get(row["old_key"]) is not row:
            continue
        seen = [row["old_key"]]
        target = row["new_key"]
        while target in by_old and target not in seen:
            seen.append(target)
            target = by_old[target]["new_key"]
        if len(seen) > 1:
            if target in seen:
                problems.append({"kind": "map-loop", "line": row["line"], "old": row["old"],
                                 "detail": "following the map from this row returns to a URL already visited"})
            else:
                problems.append({"kind": "map-chain", "line": row["line"], "old": row["old"],
                                 "detail": f"target is another row's source; point it straight at {target}"})
    return problems


def load_responses(path: Path, base: Optional[str], slash_equal: bool) -> Lookup:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise InputError(f"cannot read response map {path}: {error}") from error
    if not isinstance(data, dict):
        raise InputError("the response map must be a JSON object keyed by URL")
    table: dict[str, tuple[int, Optional[str]]] = {}
    for key, value in data.items():
        if not isinstance(value, dict) or not isinstance(value.get("status"), int):
            raise InputError(f"response for {key} needs an integer 'status'")
        location = value.get("location")
        if location is not None and not isinstance(location, str):
            raise InputError(f"response for {key}: 'location' must be a string")
        table[normalise(absolute(key, base, "response map"), slash_equal)] = (value["status"], location)

    def lookup(url: str) -> Optional[tuple[int, Optional[str]]]:
        return table.get(normalise(url, slash_equal))

    return lookup


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def live_lookup(timeout: float) -> Lookup:
    opener = urllib.request.build_opener(_NoRedirect)

    def request(url: str, method: str) -> tuple[int, Optional[str]]:
        req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
        try:
            with opener.open(req, timeout=timeout) as response:
                return response.status, response.headers.get("Location")
        except urllib.error.HTTPError as error:
            return error.code, error.headers.get("Location")

    def lookup(url: str) -> Optional[tuple[int, Optional[str]]]:
        try:
            status, location = request(url, "HEAD")
            if status in (405, 501):
                status, location = request(url, "GET")
            return status, location
        except Exception:  # network failures become a reported row, not a crash
            return 0, None

    return lookup


def trace(start: str, lookup: Lookup, allowed: set[str], max_hops: int, slash_equal: bool) -> dict:
    hops: list[dict] = []
    seen = {normalise(start, slash_equal)}
    current = start
    while True:
        if host_of(current) not in allowed:
            return {"hops": hops, "end": "off-host", "url": current}
        response = lookup(current)
        if response is None:
            return {"hops": hops, "end": "unknown", "url": current}
        status, location = response
        hops.append({"url": current, "status": status, "location": location})
        if status == 0:
            return {"hops": hops, "end": "failed", "url": current}
        if not 300 <= status < 400:
            return {"hops": hops, "end": "final", "url": current, "status": status}
        if not location:
            return {"hops": hops, "end": "no-location", "url": current}
        nxt = urljoin(current, location)
        if urlsplit(nxt).scheme not in ("http", "https"):
            return {"hops": hops, "end": "off-host", "url": nxt}
        if normalise(nxt, slash_equal) in seen:
            return {"hops": hops, "end": "loop", "url": nxt}
        if len(hops) >= max_hops:
            return {"hops": hops, "end": "too-many", "url": nxt}
        seen.add(normalise(nxt, slash_equal))
        current = nxt


def judge(row: dict, result: dict, slash_equal: bool) -> list[str]:
    hops, end = result["hops"], result["end"]
    redirects = [h for h in hops if 300 <= h["status"] < 400]
    issues = []
    if end == "loop":
        return [f"loop: returns to {result['url']} after {len(hops)} hop(s)"]
    if end == "too-many":
        return [f"too many hops: stopped after {len(hops)}"]
    if end == "off-host":
        issues.append(f"off-host: redirects to {result['url']}, whose host is not allowed")
    elif end == "unknown":
        issues.append(f"unknown: no recorded response for {result['url']}")
    elif end == "failed":
        issues.append(f"request failed: {result['url']}")
    elif end == "no-location":
        issues.append(f"redirect without a Location header at {result['url']}")
    if not redirects and end == "final":
        status = result["status"]
        issues.append(f"not redirected: old URL answers {status}" + (" and still serves a page" if status == 200 else ""))
        return issues
    codes = sorted({h["status"] for h in redirects} - PERMANENT)
    if codes:
        issues.append(f"not permanent: uses {', '.join(str(c) for c in codes)}; use 301 or 308")
    if len(redirects) > 1:
        path = " -> ".join(f"{h['url']} ({h['status']})" for h in hops)
        issues.append(f"chain: {len(redirects)} hops: {path}")
    if end == "final":
        if normalise(result["url"], slash_equal) != row["new_key"]:
            issues.append(f"wrong target: ends at {result['url']}, expected {row['new']}")
        if result["status"] != 200:
            issues.append(f"target status: {result['url']} answers {result['status']}, expected 200")
    return issues


def check(rows: list[dict], lookup: Lookup, allowed: set[str], max_hops: int, slash_equal: bool) -> dict:
    results = []
    for row in rows:
        result = trace(row["old"], lookup, allowed, max_hops, slash_equal)
        issues = judge(row, result, slash_equal)
        results.append({"line": row["line"], "old": row["old"], "new": row["new"],
                        "hops": result["hops"], "issues": issues, "ok": not issues})
    problems = map_problems(rows)
    failed = sum(1 for r in results if not r["ok"])
    return {"rows": len(results), "passed": len(results) - failed, "failed": failed,
            "map_problems": problems, "results": results, "findings": failed + len(problems)}


def render_text(report: dict) -> str:
    lines = [f"Rows: {report['rows']}; passed: {report['passed']}; failed: {report['failed']}"]
    for result in report["results"]:
        if result["ok"]:
            continue
        lines.append(f"FAIL line {result['line']}: {result['old']} -> {result['new']}")
        lines.extend(f"  {issue}" for issue in result["issues"])
    if report["map_problems"]:
        lines.append(f"Map problems: {len(report['map_problems'])}")
        lines.extend(f"  line {p['line']} {p['kind']}: {p['old']}: {p['detail']}" for p in report["map_problems"])
    lines.append(f"Result: {report['findings']} finding(s)")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check that each old URL redirects in one 301 or 308 hop to its mapped new URL.",
        epilog="Exit codes: 0 every row passed, 1 findings, 2 bad input or refused request.",
    )
    parser.add_argument("--map", required=True, type=Path, help="CSV with old,new columns (header row optional)")
    parser.add_argument("--base", help="origin used to resolve paths in the map and response map, e.g. https://old.example")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--responses", type=Path, help="JSON map of URL to {status, location} (offline)")
    source.add_argument("--live", action="store_true",
                        help="send HEAD requests to the allowed hosts; only after the site owner agrees")
    parser.add_argument("--allow-host", dest="allow_host", metavar="HOST", action="append", default=[],
                        help="host (host:port for a non-default port) that may be contacted or redirected to; "
                             "required with --live, optional extra hosts offline")
    parser.add_argument("--max-hops", type=int, default=10, help="stop following after this many hops (default 10)")
    parser.add_argument("--timeout", metavar="SECONDS", type=float, default=10.0,
                        help="time limit for each live request (default 10)")
    parser.add_argument("--trailing-slash-equal", action="store_true", help="treat /a and /a/ as the same URL")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    return parser


def run(args: argparse.Namespace, lookup: Optional[Lookup] = None) -> dict:
    if args.base:
        absolute(args.base, None, "--base")
    if args.max_hops < 1:
        raise InputError("--max-hops must be at least 1")
    rows = read_map(args.map, args.base, args.trailing_slash_equal)
    extra = {h.strip().lower() for h in args.allow_host if h.strip()}
    if args.live:
        if not extra:
            raise InputError("--live needs at least one --allow-host, named by the site owner")
        refused = sorted({host_of(r["old"]) for r in rows} - extra)
        if refused:
            raise InputError(f"old URLs on hosts not in --allow-host: {', '.join(refused)}")
        allowed = extra
        lookup = lookup or live_lookup(args.timeout)
    else:
        allowed = {host_of(r["old"]) for r in rows} | {host_of(r["new"]) for r in rows} | extra
        lookup = lookup or load_responses(args.responses, args.base, args.trailing_slash_equal)
    return check(rows, lookup, allowed, args.max_hops, args.trailing_slash_equal)


def main(argv: Optional[list[str]] = None, lookup: Optional[Lookup] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = run(args, lookup)
    except InputError as error:
        sys.stderr.write(f"error: {error}\n")
        return 2
    if args.json:
        sys.stdout.write(json.dumps(report, indent=2) + "\n")
    else:
        sys.stdout.write(render_text(report) + "\n")
    return 0 if report["findings"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
