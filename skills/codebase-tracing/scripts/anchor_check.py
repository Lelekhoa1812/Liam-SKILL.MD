#!/usr/bin/env python3
"""Check codebase-tracing notes: every claim cites code that exists and still says it.

A notes file is Markdown (format in references/notes-format.md). Each bullet,
numbered item and table body row is a claim. The checker reports:

- a claim with no evidence mark ([read], [run], [inferred] or [open]), an unknown
  mark, or two different marks in one claim;
- a claim with no `path:line` or `path:start-end` anchor (open questions excepted);
- an anchor whose file is missing, is a directory, lies outside --root, or is
  given as an absolute path;
- a line number of 0, past the end of the file, or a range whose start is after
  its end, or a range wider than --max-span lines (too wide to check);
- the same anchor twice in one claim, or overlapping ranges in one file;
- a backticked symbol that does not appear in any line the claim cites
  (a stale anchor: the code moved or was renamed), unless --no-symbols;
- an [inferred] claim worded as certain ("always", "guarantees", "confirmed"),
  or one that names no check that would confirm it;
- a [run] claim that names nothing that was run or observed;
- a claim of absence ("no callers", "unused", "only writer") that does not name
  the search behind it;
- the same claim twice, no claims at all, or no `Revision:` line naming the commit
  the anchors refer to (unless --no-revision).

A passing check means the anchors exist and point at the named symbols. It does
not mean the claims are true.

Usage:
  python3 anchor_check.py notes.md --root <repo>
  python3 anchor_check.py notes/*.md --root <repo> --json

Exit codes: 0 no findings, 1 findings, 2 usage error or unreadable input.
Standard library only; no network access.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

MARKS = ("read", "run", "inferred", "open")
EXTENSIONLESS = {
    "Makefile", "Dockerfile", "Procfile", "Rakefile", "Gemfile", "Jenkinsfile",
    "Justfile", "Vagrantfile", "Containerfile", "Brewfile", "BUILD", "WORKSPACE",
    "Taskfile", "Earthfile", "Caddyfile",
}
FILE_EXTS = {
    "py", "pyi", "js", "mjs", "cjs", "jsx", "ts", "tsx", "go", "rs", "java", "kt",
    "kts", "scala", "rb", "php", "cs", "c", "h", "cc", "cpp", "hpp", "m", "mm",
    "swift", "dart", "ex", "exs", "erl", "clj", "lua", "pl", "r", "md", "json",
    "yaml", "yml", "toml", "ini", "cfg", "conf", "sql", "sh", "bash", "zsh",
    "html", "css", "scss", "xml", "lock", "txt", "env", "proto", "graphql", "gql",
    "tf", "hcl", "vue", "svelte",
}
LITERALS = {"true", "false", "null", "none", "nil", "undefined", "self", "this", "nan"}

ANCHOR = re.compile(
    r"(?<![\w./@+~-])"
    r"((?:\.{1,2}/)*(?:[\w@+.-]+/)*[\w@+.-]+)"
    r":(\d+)(?:\s?[-–]\s?(\d+))?(?::\d+)?"
    r"(?![\w-]|:\d|\.\d)"
)
ABSOLUTE = re.compile(r"(?<![\w.])((?:~|[A-Za-z]:)?(?:/[\w@+.-]+)+/?[\w@+.-]*):(\d+)")
MARK_TOKEN = re.compile(r"\[(read|run|inferred|open)\]", re.I)
LEADING_BRACKET = re.compile(r"^\s*\[([^\]]+)\]")
CHECKBOX = re.compile(r"^\s*\[[ xX]\]\s*")
LIST_ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.*)$")
TABLE_ROW = re.compile(r"^\s*\|.*\|\s*$")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")
BACKTICK = re.compile(r"`([^`\n]+)`")
REVISION = re.compile(r"^\s*(?:[-*]\s+)?\**revision\**\s*:\s*\**\s*(\S.*)$", re.I)
OPEN_SECTION = re.compile(
    r"\b(open questions?|unknowns?|questions|not (yet )?checked|unresolved|next checks?|to ?do|gaps)\b",
    re.I,
)
IDENT = re.compile(r"^[A-Za-z_$][\w$]*(?:(?:\.|::|#|->)[A-Za-z_$~][\w$]*)*$")
PLACEHOLDER = re.compile(r"^\s*(tbd|tbc|todo|n/?a|none|unknown|\?+|-+|<[^>]*>)\s*$", re.I)

CERTAIN = re.compile(
    r"\b(always|never|definitely|certainly|guarantee[sd]?|confirmed|verified|proven|proves"
    r"|ensures|must|cannot|can't|impossible|undoubtedly|clearly|obviously|all callers"
    r"|every caller)\b",
    re.I,
)
NEGATED = re.compile(r"\b(not|n't|yet to be|isn't|wasn't|un)\s*(yet\s+)?(been\s+)?$", re.I)
CONFIRM_STEP = re.compile(
    r"\b(confirm\w*|check\w*|verif\w*|would (show|tell|prove|settle)|to (test|prove|settle)"
    r"|next step|by (running|starting|adding|querying|reading|calling|setting|tracing))\b",
    re.I,
)
RUN_EVIDENCE = re.compile(
    r"\b(ran|output|printed|logged|logs?|trace[ds]?|debugger|breakpoint|stack"
    r"|tests?|request|response|observed|exit (code|status)|returned|profil\w*|curl|executed)\b",
    re.I,
)
ABSENCE = re.compile(
    r"\b(no (other )?(callers?|call sites?|references?|usages?|uses|consumers?|readers?|writers?"
    r"|subscribers?|importers?|implementations?)"
    r"|not (called|used|referenced|imported|reachable|invoked)"
    r"|never (called|used|invoked|reached|imported)"
    r"|nothing (calls|uses|imports|reads|writes|references)"
    r"|unused|dead code|unreachable"
    r"|(only|sole) (caller|call site|writer|reader|consumer|entry point|implementation|place))\b",
    re.I,
)
SEARCH_NAMED = re.compile(
    r"\b(search\w*|grep\w*|rg|ripgrep|find[- ]references|find[- ]usages|git grep|quer(y|ied)"
    r"|codesearch|indexed)\b",
    re.I,
)


@dataclass
class Claim:
    line: int
    text: str
    section: str
    kind: str  # "item" or "row"


@dataclass
class Anchor:
    raw: str
    path: str
    start: int
    end: int


@dataclass
class Report:
    findings: list = field(default_factory=list)
    claims: int = 0
    marks: dict = field(default_factory=lambda: {m: 0 for m in MARKS})

    def add(self, line: int, kind: str, message: str) -> None:
        self.findings.append({"line": line, "kind": kind, "message": message})


def plausible_path(path: str) -> bool:
    """Reject times, versions and hosts that only look like path:line."""
    name = path.rsplit("/", 1)[-1]
    if re.fullmatch(r"[\d.]+", name) or path.lower().startswith(("http", "www.")):
        return False
    if "/" in path:
        return True
    if name in EXTENSIONLESS:
        return True
    if "." in name.strip("."):
        ext = name.rsplit(".", 1)[-1].lower()
        return ext in FILE_EXTS or bool(re.fullmatch(r"[a-z]{1,6}", ext))
    return False


def find_anchors(text: str) -> list[Anchor]:
    anchors = []
    for match in ANCHOR.finditer(text):
        path = match.group(1)
        if not plausible_path(path):
            continue
        start = int(match.group(2))
        end = int(match.group(3)) if match.group(3) else start
        anchors.append(Anchor(match.group(0), path, start, end))
    return anchors


def find_absolute(text: str) -> list[str]:
    return [m.group(0) for m in ABSOLUTE.finditer(text) if plausible_path(m.group(1).lstrip("~"))]


def strip_code(text: str) -> str:
    """Remove backtick spans and anchors so wording checks read only the prose."""
    text = BACKTICK.sub(" ", text)
    return ANCHOR.sub(" ", text)


def table_cells(row: str) -> list[str]:
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def marks_of(claim: Claim) -> list[str]:
    found = [m.lower() for m in MARK_TOKEN.findall(claim.text)]
    if claim.kind == "row":
        found += [c.lower() for c in table_cells(claim.text) if c.lower() in MARKS]
    unique = []
    for mark in found:
        if mark not in unique:
            unique.append(mark)
    return unique


def symbols_of(text: str) -> list[str]:
    symbols = []
    for span in BACKTICK.findall(text):
        token = span.strip()
        if "(" in token:
            token = token.split("(", 1)[0].strip()
        if not token or "/" in token or " " in token or not IDENT.match(token):
            continue
        if find_anchors(span):
            continue
        last = re.split(r"\.|::|#|->", token)[-1].lstrip("~")
        if last.lower() in FILE_EXTS and "." in token:
            continue
        if last.lower() in LITERALS or len(last) < 2:
            continue
        if last not in symbols:
            symbols.append(last)
    return symbols


def parse_notes(text: str) -> tuple[str | None, list[Claim]]:
    lines = text.splitlines()
    revision = None
    claims: list[Claim] = []
    section = ""
    in_fence = False
    current: Claim | None = None
    current_indent = 0

    def flush() -> None:
        nonlocal current
        if current is not None:
            claims.append(current)
            current = None

    for index, raw in enumerate(lines):
        number = index + 1
        if FENCE.match(raw):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if revision is None:
            rev = REVISION.match(raw)
            if rev and not PLACEHOLDER.match(rev.group(1).strip("*` ")):
                revision = rev.group(1).strip("*` ")
                flush()
                continue
            if rev:
                flush()
                continue
        heading = HEADING.match(raw)
        if heading:
            flush()
            section = heading.group(2)
            continue
        if not raw.strip():
            flush()
            continue
        if TABLE_ROW.match(raw):
            flush()
            if TABLE_SEP.match(raw):
                continue
            next_line = lines[index + 1] if index + 1 < len(lines) else ""
            if TABLE_SEP.match(next_line):
                continue  # header row
            claims.append(Claim(number, raw.strip(), section, "row"))
            continue
        item = LIST_ITEM.match(raw)
        if item:
            flush()
            body = CHECKBOX.sub("", item.group(2))
            current = Claim(number, body.strip(), section, "item")
            current_indent = len(item.group(1))
            continue
        if current is not None and len(raw) - len(raw.lstrip()) > current_indent:
            current.text += " " + raw.strip()
            continue
        flush()
    flush()
    return revision, claims


class LineCache:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.cache: dict[str, list[str] | str] = {}

    def lines(self, path: str) -> list[str] | str:
        """Return the file's lines, or a string naming why it cannot be read."""
        if path in self.cache:
            return self.cache[path]
        target = (self.root / path).resolve()
        try:
            target.relative_to(self.root)
        except ValueError:
            result: list[str] | str = "outside"
        else:
            if not target.exists():
                result = "missing"
            elif not target.is_file():
                result = "not-a-file"
            else:
                try:
                    result = target.read_text(encoding="utf-8", errors="replace").splitlines()
                except OSError:
                    result = "unreadable"
        self.cache[path] = result
        return result


def check_claim(claim: Claim, cache: LineCache, report: Report, *, symbols: bool, slack: int,
                max_span: int) -> None:
    exempt = bool(OPEN_SECTION.search(claim.section))
    marks = marks_of(claim)
    anchors = find_anchors(claim.text)
    prose = strip_code(MARK_TOKEN.sub(" ", claim.text))

    leading = LEADING_BRACKET.match(claim.text)
    if leading and leading.group(1).strip().lower() not in MARKS:
        report.add(claim.line, "unknown-mark",
                   f"unknown mark [{leading.group(1).strip()}]; use [read], [run], [inferred] or [open]")
    elif not marks and not exempt:
        report.add(claim.line, "no-mark",
                   "claim has no evidence mark; start it with [read], [run], [inferred] or [open]")
    if len(marks) > 1:
        report.add(claim.line, "mixed-marks",
                   f"claim carries marks {', '.join(marks)}; split it so each part has one")
    for mark in marks:
        report.marks[mark] += 1

    is_open = exempt or marks == ["open"]
    for absolute in find_absolute(claim.text):
        report.add(claim.line, "absolute-path",
                   f"{absolute} is an absolute path; cite it relative to the repository root")
    if not anchors and not is_open:
        report.add(claim.line, "unanchored",
                   "claim cites no path:line anchor; add the lines that show it, or move it to Open questions")

    seen: list[Anchor] = []
    good_lines: list[str] = []
    for anchor in anchors:
        duplicate = next((a for a in seen if a.path == anchor.path
                          and a.start <= anchor.end and anchor.start <= a.end), None)
        if duplicate is not None:
            what = "cited twice" if (duplicate.start, duplicate.end) == (anchor.start, anchor.end) \
                else f"overlaps {duplicate.raw}"
            report.add(claim.line, "duplicate-anchor", f"{anchor.raw} {what} in one claim")
        seen.append(anchor)
        content = cache.lines(anchor.path)
        if isinstance(content, str):
            reason = {
                "missing": "does not exist under the root",
                "not-a-file": "is a directory, not a file",
                "outside": "points outside the root",
                "unreadable": "could not be read",
            }[content]
            report.add(claim.line, "bad-path", f"{anchor.raw}: {anchor.path} {reason}")
            continue
        total = len(content)
        if anchor.start < 1:
            report.add(claim.line, "out-of-range", f"{anchor.raw}: line numbers start at 1")
            continue
        if anchor.start > anchor.end:
            report.add(claim.line, "bad-range", f"{anchor.raw}: range starts after it ends")
            continue
        if anchor.end > total:
            report.add(claim.line, "out-of-range",
                       f"{anchor.raw}: {anchor.path} has {total} lines")
            continue
        if anchor.end - anchor.start + 1 > max_span:
            report.add(claim.line, "wide-range",
                       f"{anchor.raw} spans {anchor.end - anchor.start + 1} lines (max {max_span}); "
                       "cite the lines that show the claim")
        low = max(1, anchor.start - slack)
        high = min(total, anchor.end + slack)
        good_lines.extend(content[low - 1:high])

    if symbols and good_lines:
        cited = "\n".join(good_lines)
        for symbol in symbols_of(claim.text):
            if not re.search(rf"(?<![\w$]){re.escape(symbol)}(?![\w$])", cited):
                report.add(claim.line, "stale-symbol",
                           f"`{symbol}` does not appear in the cited lines; the anchor is stale "
                           "or cites the wrong lines")

    if "inferred" in marks:
        for match in CERTAIN.finditer(prose):
            if not NEGATED.search(prose[max(0, match.start() - 16):match.start()]):
                report.add(claim.line, "inferred-certain",
                           f"inferred claim says '{match.group(0)}'; hedge it or confirm it and mark it [read] or [run]")
                break
        if not CONFIRM_STEP.search(prose):
            report.add(claim.line, "inferred-no-check",
                       "inferred claim names no check that would confirm it")
    if "run" in marks and not RUN_EVIDENCE.search(prose) \
            and not any(" " in span.strip() for span in BACKTICK.findall(claim.text)):
        report.add(claim.line, "run-no-evidence",
                   "[run] claim names nothing that was run or observed (command, test, log, breakpoint)")
    if ABSENCE.search(prose) and not SEARCH_NAMED.search(prose) \
            and not any(" " in span.strip() for span in BACKTICK.findall(claim.text)):
        report.add(claim.line, "absence-unbacked",
                   "claim of absence names no search; say what was searched and which dynamic paths were ruled out")


def check_notes(text: str, root: Path, *, symbols: bool = True, slack: int = 0, max_span: int = 60,
                require_revision: bool = True) -> Report:
    report = Report()
    revision, claims = parse_notes(text)
    cache = LineCache(root)
    if require_revision and revision is None:
        report.add(1, "no-revision", "no 'Revision: <commit>' line; anchors drift unless the notes name the commit")
    if not claims:
        report.add(1, "no-claims", "no claims found; write each claim as a list item or table row")
    seen_text: dict[str, int] = {}
    for claim in claims:
        report.claims += 1
        key = re.sub(r"\s+", " ", claim.text.strip().lower())
        if key in seen_text:
            report.add(claim.line, "duplicate-claim", f"same claim as line {seen_text[key]}")
        else:
            seen_text[key] = claim.line
        check_claim(claim, cache, report, symbols=symbols, slack=slack, max_span=max_span)
    report.findings.sort(key=lambda f: (f["line"], f["kind"]))
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check that every claim in codebase-tracing notes cites path:line anchors that "
                    "exist, still show the named symbols, and carry an evidence mark.",
    )
    parser.add_argument("notes", nargs="+", type=Path, help="Markdown notes file(s) to check")
    parser.add_argument("--root", type=Path, default=Path("."),
                        help="repository root that anchors are relative to (default: current directory)")
    parser.add_argument("--json", action="store_true", help="print a JSON report")
    parser.add_argument("--no-symbols", action="store_true",
                        help="skip checking that backticked symbols appear in the cited lines")
    parser.add_argument("--slack", type=int, default=0,
                        help="lines of tolerance around each anchor for the symbol check (default 0)")
    parser.add_argument("--max-span", type=int, default=60,
                        help="widest range, in lines, an anchor may cite (default 60)")
    parser.add_argument("--no-revision", action="store_true",
                        help="do not require a 'Revision:' line")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.slack < 0 or args.max_span < 1:
        parser.print_usage(sys.stderr)
        print("anchor_check: --slack must be >= 0 and --max-span >= 1", file=sys.stderr)
        return 2
    if not args.root.is_dir():
        print(f"anchor_check: root {args.root} is not a directory", file=sys.stderr)
        return 2
    results = []
    for path in args.notes:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            print(f"anchor_check: cannot read {path}: {error}", file=sys.stderr)
            return 2
        report = check_notes(text, args.root, symbols=not args.no_symbols, slack=args.slack,
                             max_span=args.max_span, require_revision=not args.no_revision)
        results.append((path, report))

    total = sum(len(r.findings) for _, r in results)
    if args.json:
        payload = {
            "ok": total == 0,
            "files": [
                {
                    "file": str(path),
                    "claims": report.claims,
                    "marks": report.marks,
                    "findings": report.findings,
                }
                for path, report in results
            ],
        }
        print(json.dumps(payload, indent=2))
    else:
        for path, report in results:
            for finding in report.findings:
                print(f"{path}:{finding['line']}: {finding['kind']}: {finding['message']}")
            marks = ", ".join(f"{k} {v}" for k, v in report.marks.items())
            print(f"{path}: {report.claims} claims ({marks}), {len(report.findings)} findings")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
