#!/usr/bin/env python3
"""Scan frontend source for risky rendering of model output and report path:line.

Usage:
    python3 render_safety_scan.py <path> [<path> ...] [--exclude <glob>] [--strict] [--json]

Model output, retrieved pages and tool results are untrusted. This scanner finds the
places where such text could become live HTML or code:

- raw HTML sinks: React dangerouslySetInnerHTML, Vue v-html, Svelte {@html}, Angular
  [innerHTML] bindings and bypassSecurityTrust*, innerHTML/outerHTML assignment,
  insertAdjacentHTML, document.write, createContextualFragment, iframe srcdoc;
- Markdown renderers with raw HTML switched on: a raw-HTML rehype plugin,
  allowDangerousHtml: true, html: true in a file that uses Markdown, escapeHtml: false
  or sanitize: false;
- code execution from strings: eval( and new Function(.

A finding is "high" unless a sanitiser call appears on the same line or the three lines
before it, in which case it is "review". Clearing an element (innerHTML = "") and
commented-out lines are ignored. A line (or the line above it) carrying the comment
"render-safety: ignore <reason>" is suppressed; a marker without a reason is reported.

Exit codes: 0 no high findings (or none at all with --strict), 1 findings, 2 a path
does not exist. Standard library only; no network access.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path

EXTENSIONS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".html", ".htm",
              ".astro", ".mdx"}
SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next", ".nuxt", ".svelte-kit", "out",
             "coverage", "vendor", ".turbo", ".cache", "__pycache__", ".output"}
MAX_BYTES = 2_000_000

RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("react-dangerous-html", re.compile(r"\bdangerouslySetInnerHTML\b"),
     "renders a string as HTML; render Markdown to elements or sanitise first"),
    ("vue-v-html", re.compile(r"(?<![\w-])v-html\s*="),
     "v-html renders a string as HTML"),
    ("svelte-html-tag", re.compile(r"\{@html\s"),
     "{@html} renders a string as HTML"),
    ("angular-html-binding", re.compile(r"\[(innerHTML|outerHTML)\]\s*="),
     "binds a string as HTML"),
    ("angular-trust-bypass", re.compile(r"\bbypassSecurityTrust(Html|Script|Style|Url|ResourceUrl)\s*\("),
     "turns off the framework's own sanitising"),
    ("dom-html-assignment", re.compile(r"\.(innerHTML|outerHTML)\s*\+?=(?!=)"),
     "assigns a string as HTML"),
    ("dom-insert-html", re.compile(r"\binsertAdjacentHTML\s*\("),
     "inserts a string as HTML"),
    ("document-write", re.compile(r"\bdocument\.write(ln)?\s*\("),
     "writes a string as HTML"),
    ("contextual-fragment", re.compile(r"\bcreateContextualFragment\s*\("),
     "parses a string as HTML"),
    ("iframe-srcdoc", re.compile(r"(\bsrcdoc\s*=\s*\{|:srcdoc\s*=|\[srcdoc\]\s*=|\.srcdoc\s*=(?!=))"),
     "loads a string as a whole HTML document"),
    ("markdown-raw-html-plugin", re.compile(r"\brehype[-_]?raw\b|\brehypeRaw\b"),
     "lets raw HTML inside Markdown through to the page"),
    ("markdown-dangerous-html", re.compile(r"\ballowDangerousHtml\s*:\s*true\b"),
     "keeps raw HTML when converting Markdown"),
    ("markdown-escape-off", re.compile(r"\b(escapeHtml|sanitize)\s*:\s*false\b"),
     "turns off HTML escaping or sanitising in the renderer"),
    ("code-from-string", re.compile(r"\bnew\s+Function\s*\(|(?<![\w.$])eval\s*\("),
     "executes a string as code"),
]
# html: true is only a Markdown risk in a file that uses a Markdown renderer.
HTML_OPTION = re.compile(r"\bhtml\s*:\s*true\b")
MARKDOWN_HINT = re.compile(r"markdown|\bmarked\b|remark|commonmark|showdown|\bmd\s*=|\bmd\.(render|use)\b", re.I)
CLEARING = re.compile(r"\.(innerHTML|outerHTML)\s*=\s*(''|\"\"|``)\s*;?\s*$")
SANITISER = re.compile(r"\bsanitiz\w*\s*\(|\bsanitis\w*\s*\(|\.sanitize\s*\(|purif(y|ied)\w*|"
                       r"\bescape(Html|HTML)?\s*\(", re.I)
COMMENT_LINE = re.compile(r"^\s*(//|/\*|\*|<!--|\{/\*)")
IGNORE = re.compile(r"render-safety:\s*ignore\b(.*)", re.I)
COMMENT_TAIL = re.compile(r"(\*/|-->|\*/\}|\})\s*$")


def ignore_reason(line: str) -> str | None:
    """Return the reason text after an ignore marker, '' for no reason, None for no marker."""
    match = IGNORE.search(line)
    if not match:
        return None
    reason = COMMENT_TAIL.sub("", match.group(1)).strip(" \t:-")
    return reason


def scan_text(text: str, rel: str) -> list[dict]:
    findings: list[dict] = []
    lines = text.splitlines()
    uses_markdown = bool(MARKDOWN_HINT.search(text))
    for index, line in enumerate(lines):
        if COMMENT_LINE.match(line):
            continue
        hits = [(rule, message) for rule, pattern, message in RULES if pattern.search(line)]
        if uses_markdown and HTML_OPTION.search(line):
            hits.append(("markdown-html-enabled", "enables raw HTML in the Markdown renderer"))
        if not hits:
            continue
        if CLEARING.search(line) and all(rule == "dom-html-assignment" for rule, _ in hits):
            continue
        # A marker counts on the line itself, or on a comment-only line just above it.
        reason = ignore_reason(line)
        if reason is None and index > 0 and COMMENT_LINE.match(lines[index - 1]):
            reason = ignore_reason(lines[index - 1])
        if reason:
            continue
        window = "\n".join(lines[max(0, index - 3): index + 1])
        severity = "review" if SANITISER.search(window) else "high"
        snippet = line.strip()
        if len(snippet) > 120:
            snippet = snippet[:117] + "..."
        for rule, message in hits:
            findings.append({"path": rel, "line": index + 1, "rule": rule, "severity": severity,
                             "message": message, "snippet": snippet})
        if reason == "":
            findings.append({"path": rel, "line": index + 1, "rule": "ignore-without-reason",
                             "severity": "high", "message": "render-safety: ignore needs a reason",
                             "snippet": snippet})
    return findings


def iter_files(root: Path, excludes: list[str]):
    if root.is_file():
        yield root, root.name
        return
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel_parts[:-1]):
            continue
        if path.suffix.lower() not in EXTENSIONS or path.name.endswith(".min.js"):
            continue
        rel = "/".join(rel_parts)
        if any(fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(path.name, pattern) for pattern in excludes):
            continue
        yield path, rel


def scan_paths(paths: list[Path], excludes: list[str] | None = None) -> tuple[list[dict], int, int]:
    """Return (findings, files scanned, files skipped as too large or unreadable)."""
    excludes = excludes or []
    findings: list[dict] = []
    scanned = skipped = 0
    for root in paths:
        for path, rel in iter_files(root, excludes):
            display = rel if root.is_dir() else str(path)
            try:
                if path.stat().st_size > MAX_BYTES:
                    skipped += 1
                    continue
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                skipped += 1
                continue
            scanned += 1
            findings.extend(scan_text(text, display))
    return findings, scanned, skipped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Scan frontend source for risky rendering of model output (raw HTML sinks, "
        "Markdown with raw HTML enabled, code from strings) and report path:line.")
    parser.add_argument("paths", nargs="+", help="files or folders to scan")
    parser.add_argument("--exclude", action="append", default=[],
                        help="glob of files to skip, matched on the relative path or file name (repeatable)")
    parser.add_argument("--strict", action="store_true", help="exit 1 on review findings too")
    parser.add_argument("--json", action="store_true", help="print results as JSON")
    args = parser.parse_args(argv)

    paths = [Path(p) for p in args.paths]
    missing = [str(p) for p in paths if not p.exists()]
    if missing:
        message = f"path not found: {', '.join(missing)}"
        if args.json:
            print(json.dumps({"ok": False, "error": message}))
        else:
            print(f"error: {message}", file=sys.stderr)
        return 2
    findings, scanned, skipped = scan_paths(paths, args.exclude)
    high = [f for f in findings if f["severity"] == "high"]
    failing = findings if args.strict else high
    if args.json:
        print(json.dumps({"ok": not failing, "scanned": scanned, "skipped": skipped,
                          "high": len(high), "review": len(findings) - len(high),
                          "findings": findings}, indent=2))
    else:
        for f in findings:
            print(f"{f['path']}:{f['line']}: {f['severity']}: {f['rule']}: {f['message']}\n    {f['snippet']}")
        print(f"{scanned} file(s) scanned, {skipped} skipped, {len(high)} high, "
              f"{len(findings) - len(high)} review")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
