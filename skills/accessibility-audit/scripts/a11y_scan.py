#!/usr/bin/env python3
"""Static first-pass accessibility scan of HTML files.

This is a FIRST PASS only. It reads markup and finds patterns that are wrong
regardless of how the page renders. It cannot see computed styles, JavaScript
state, focus behaviour, contrast, or what a screen reader actually announces.
A clean scan does not mean the page conforms to WCAG 2.2 AA.

Standard library only (Python 3.8+). Read-only: it never writes files and makes
no network requests. Files that cannot be read are reported on stderr.

Exit codes: 0 no findings, 1 findings, 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from html.parser import HTMLParser
from typing import Dict, List, Optional, Set

# rule id -> (WCAG success criterion, short description)
RULES = {
    "img-alt-missing": ("1.1.1", "img has no alt attribute (use alt=\"\" for decorative images)"),
    "input-label-missing": ("1.3.1", "form control has no programmatic label"),
    "control-name-missing": ("4.1.2", "button or link has no accessible name"),
    "html-lang-missing": ("3.1.1", "page does not declare a language on the html element"),
    "heading-level-skip": ("1.3.1", "heading level skips a level (for example h2 to h4)"),
    "tabindex-positive": ("2.4.3", "positive tabindex changes the natural focus order"),
    "duplicate-id": ("4.1.1 (removed in 2.2; impact under 1.3.1 and 4.1.2)", "id value is used more than once"),
    "viewport-zoom-disabled": ("1.4.4", "viewport meta element disables or limits zoom"),
    "iframe-title-missing": ("4.1.2", "iframe has no title"),
    "media-autoplay": ("1.4.2", "audio or video starts automatically"),
}

FORM_INPUT_SKIP_TYPES = {"hidden", "submit", "reset", "button", "image"}
LABEL_CONTROLS = {"input", "select", "textarea"}


class Finding:
    __slots__ = ("file", "line", "rule", "sc", "message")

    def __init__(self, file: str, line: int, rule: str, sc: str, message: str) -> None:
        self.file = file
        self.line = line
        self.rule = rule
        self.sc = sc
        self.message = message

    def as_dict(self) -> Dict[str, object]:
        return {"file": self.file, "line": self.line, "rule": self.rule, "sc": self.sc, "message": self.message}


def _attrs(attrs: List[tuple]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for name, value in attrs:
        if name not in out:  # first occurrence wins, as browsers do
            out[name] = (value or "").strip()
    return out


class _Scanner(HTMLParser):
    def __init__(self, file_label: str) -> None:
        super().__init__(convert_charrefs=True)
        self.file_label = file_label
        self.findings: List[Finding] = []
        # deferred checks that need the whole document
        self._label_for: Set[str] = set()
        self._controls: List[tuple] = []  # (line, tag, attrs-dict, wrapped_in_label)
        self._ids: Dict[str, List[int]] = {}
        self._label_depth = 0
        self._name_stack: List[dict] = []  # open button/a elements
        self._headings: List[int] = []
        self._heading_lines: List[int] = []
        self._saw_html = False
        self._html_lang_ok = False
        self._html_line = 1

    # helpers ---------------------------------------------------------------
    def _add(self, line: int, rule: str, message: str) -> None:
        sc, _ = RULES[rule]
        self.findings.append(Finding(self.file_label, line, rule, sc, message))

    def _line(self) -> int:
        return self.getpos()[0]

    # HTMLParser hooks ------------------------------------------------------
    def handle_starttag(self, tag: str, attrs: List[tuple]) -> None:
        line = self._line()
        a = _attrs(attrs)
        self._record_id(a, line)

        if tag == "html":
            self._saw_html = True
            self._html_line = line
            self._html_lang_ok = bool(a.get("lang"))

        if tag == "label":
            self._label_depth += 1
            if a.get("for"):
                self._label_for.add(a["for"])

        if tag == "img":
            # role="presentation" or role="none" marks an image decorative, like alt="".
            decorative_role = (a.get("role") or "").strip().lower() in ("presentation", "none")
            if "alt" not in a and not decorative_role and not a.get("aria-label") and not a.get("aria-labelledby"):
                self._add(line, "img-alt-missing", "img has no alt attribute")
            self._mark_named_if(a.get("alt", ""))

        if tag == "input" and a.get("type", "text").lower() == "image":
            if "alt" not in a or not a.get("alt"):
                self._add(line, "img-alt-missing", "input type=image has no alt text")

        if tag in LABEL_CONTROLS:
            kind = a.get("type", "text").lower() if tag == "input" else tag
            if not (tag == "input" and kind in FORM_INPUT_SKIP_TYPES):
                self._controls.append((line, tag, a, self._label_depth > 0))

        if tag == "input" and a.get("type", "").lower() in ("submit", "button", "reset"):
            if not (a.get("value") or a.get("aria-label") or a.get("aria-labelledby") or a.get("title")):
                self._add(line, "control-name-missing", f"input type={a.get('type')} has no accessible name")

        if tag in ("button", "a"):
            if tag == "button" or "href" in a:
                self._name_stack.append({"tag": tag, "line": line, "named": self._has_name_attr(a), "text": ""})

        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._headings.append(int(tag[1]))
            self._heading_lines.append(line)

        if "tabindex" in a:
            try:
                if int(a["tabindex"]) > 0:
                    self._add(line, "tabindex-positive", f"tabindex={a['tabindex']} on {tag} changes the focus order")
            except ValueError:
                pass

        if tag == "meta" and a.get("name", "").lower() == "viewport":
            self._check_viewport(a.get("content", ""), line)

        if tag == "iframe" and not a.get("title"):
            self._add(line, "iframe-title-missing", "iframe has no title attribute")

        if tag in ("audio", "video") and "autoplay" in a:
            self._add(line, "media-autoplay", f"{tag} has the autoplay attribute")

    def handle_startendtag(self, tag: str, attrs: List[tuple]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag == "label" and self._label_depth > 0:
            self._label_depth -= 1
        if tag in ("button", "a") and self._name_stack:
            for i in range(len(self._name_stack) - 1, -1, -1):
                if self._name_stack[i]["tag"] == tag:
                    rec = self._name_stack.pop(i)
                    named = rec["named"] or bool(rec["text"].strip())
                    if not named:
                        self._add(rec["line"], "control-name-missing",
                                  f"{tag} has no text, aria-label, aria-labelledby, title or named img")
                    break

    def handle_data(self, data: str) -> None:
        for rec in self._name_stack:
            rec["text"] += data

    # rule helpers ----------------------------------------------------------
    def _has_name_attr(self, a: Dict[str, str]) -> bool:
        return bool(a.get("aria-label") or a.get("aria-labelledby") or a.get("title"))

    def _mark_named_if(self, alt_text: str) -> None:
        if alt_text:
            for rec in self._name_stack:
                rec["named"] = True

    def _record_id(self, a: Dict[str, str], line: int) -> None:
        value = a.get("id", "")
        if value:
            self._ids.setdefault(value, []).append(line)

    def _check_viewport(self, content: str, line: int) -> None:
        parts = {}
        for item in content.split(","):
            if "=" in item:
                k, _, v = item.partition("=")
                parts[k.strip().lower()] = v.strip().lower()
        scalable = parts.get("user-scalable", "")
        if scalable in ("no", "0"):
            self._add(line, "viewport-zoom-disabled", "viewport sets user-scalable=no")
            return
        maximum = parts.get("maximum-scale", "")
        try:
            if maximum and float(maximum) < 2:
                self._add(line, "viewport-zoom-disabled", f"viewport sets maximum-scale={maximum}")
        except ValueError:
            pass

    # finish ----------------------------------------------------------------
    def finish(self) -> List[Finding]:
        for value, lines in self._ids.items():
            if len(lines) > 1:
                self._add(lines[1], "duplicate-id", f"id \"{value}\" is used {len(lines)} times (first on line {lines[0]})")

        for line, tag, a, wrapped in self._controls:
            if wrapped:
                continue
            if a.get("id") and a["id"] in self._label_for:
                continue
            if self._has_name_attr(a):
                continue
            self._add(line, "input-label-missing", f"{tag} has no label, aria-label, aria-labelledby or title")

        prev: Optional[int] = None
        heading_lines = self._heading_lines
        for idx, level in enumerate(self._headings):
            if prev is not None and level > prev + 1:
                self._add(heading_lines[idx], "heading-level-skip",
                          f"heading jumps from h{prev} to h{level}")
            prev = level

        if self._saw_html and not self._html_lang_ok:
            self._add(self._html_line, "html-lang-missing", "html element has no lang attribute")
        elif not self._saw_html:
            self._add(1, "html-lang-missing", "no html element, so no page language is declared")
        return self.findings


def _scan_one_file(path: str, label: str) -> List[Finding]:
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        source = handle.read()
    scanner = _Scanner(label)
    scanner.feed(source)
    scanner.close()
    findings = scanner.finish()
    return findings


def collect_files(targets: List[str]) -> List[str]:
    files: List[str] = []
    for target in targets:
        if os.path.isdir(target):
            for root, dirs, names in os.walk(target, followlinks=False):
                dirs.sort()
                for name in sorted(names):
                    if name.lower().endswith((".html", ".htm")):
                        files.append(os.path.join(root, name))
        elif os.path.isfile(target):
            files.append(target)
        else:
            raise FileNotFoundError(target)
    return sorted(set(files))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "First-pass static accessibility scan of .html files. Finds markup patterns that "
            "fail WCAG 2.2 regardless of rendering. Not a conformance check: manual checks are "
            "still required. Read-only; no network; writes nothing."
        ),
        epilog="Exit codes: 0 no findings, 1 findings, 2 usage error.",
    )
    parser.add_argument("paths", nargs="+", help=".html/.htm files or directories to scan (recursive)")
    parser.add_argument("--json", action="store_true", help="print findings as a JSON object")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse exits 0 for --help and 2 for usage errors
        return int(exc.code or 0)

    try:
        files = collect_files(args.paths)
    except FileNotFoundError as exc:
        print(f"error: path not found: {exc.args[0]}", file=sys.stderr)
        return 2
    if not files:
        print("error: no .html or .htm files found in the given paths", file=sys.stderr)
        return 2

    all_findings: List[Finding] = []
    for path in files:
        label = path
        try:
            all_findings.extend(_scan_one_file(path, label))
        except OSError as exc:
            print(f"warning: cannot read {path}: {exc.strerror}", file=sys.stderr)

    all_findings.sort(key=lambda f: (f.file, f.line, f.rule))

    if args.json:
        payload = {
            "tool": "a11y_scan",
            "first_pass_only": True,
            "files_scanned": len(files),
            "findings": [f.as_dict() for f in all_findings],
        }
        print(json.dumps(payload, indent=2))
    else:
        for f in all_findings:
            print(f"{f.file}:{f.line}: {f.rule} [WCAG {f.sc}] {f.message}")
        print(f"{len(all_findings)} finding(s) in {len(files)} file(s). First pass only; "
              "manual checks are still required.")

    return 1 if all_findings else 0


if __name__ == "__main__":
    sys.exit(main())
