#!/usr/bin/env python3
"""Static lint for common frontend craft defects in HTML, CSS, SCSS, JSX and TSX.

It reads source text only. It cannot see computed styles, runtime class names,
component props resolved at build time or what the browser finally renders, so
a clean run is a floor, not proof of quality. Each finding names a file and line.

Rules:
  focus-outline-removed     outline set to none/0 with no focus-visible style near it
  click-on-static-element   div/span (and similar) with a click handler but no role and tabindex
  tabindex-positive         tabindex greater than zero
  transition-all            transition on "all" properties
  motion-no-reduced-query   stylesheet animates movement but never queries prefers-reduced-motion
  img-missing-dimensions    <img> without both width and height (or an inline aspect-ratio)
  token-drift               font family, border radius or motion time not in the saved baseline

Suppress one line with a comment on that line or the line above:
  /* ui-lint: ignore transition-all */   or   <!-- ui-lint: ignore -->

Standard library only. Reads files; writes only the file named by --save-baseline.
Exit codes: 0 no findings, 1 findings, 2 usage error.
"""
from __future__ import annotations

import argparse
import bisect
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Set, Tuple

MARKUP_EXT = {".html", ".htm", ".jsx", ".tsx"}
STYLE_EXT = {".css", ".scss"}
SCANNED_EXT = MARKUP_EXT | STYLE_EXT
SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next", "out", "coverage", "vendor"}

RULES: Dict[str, str] = {
    "focus-outline-removed": "focus outline removed with no :focus-visible replacement nearby",
    "click-on-static-element": "click handler on a non-interactive element without role and tabindex",
    "tabindex-positive": "positive tabindex overrides the natural focus order",
    "transition-all": "transition on 'all' animates layout and colour properties you did not intend",
    "motion-no-reduced-query": "stylesheet animates movement but has no prefers-reduced-motion query",
    "img-missing-dimensions": "<img> has no width and height, so the layout shifts when it loads",
    "token-drift": "value is not in the design-token baseline",
}

STATIC_TAGS = {"div", "span", "p", "li", "td", "section", "article", "header", "footer", "main", "img"}
MOVING_PROPS = {
    "all", "transform", "translate", "rotate", "scale", "top", "right", "bottom", "left",
    "width", "height", "max-height", "min-height", "max-width", "min-width", "background-position",
}
MOVING_PREFIXES = ("margin", "inset", "offset")
TIMING_WORDS = {
    "ease", "ease-in", "ease-out", "ease-in-out", "step-start", "step-end", "infinite",
    "alternate", "alternate-reverse", "normal", "reverse", "forwards", "backwards", "both",
    "running", "paused", "allow-discrete",
}
GLOBAL_KEYWORDS = {"inherit", "initial", "unset", "revert", "revert-layer"}
TIME_RE = re.compile(r"(?<![\w.-])(\d*\.?\d+)(ms|s)\b", re.IGNORECASE)
SUPPRESS_RE = re.compile(r"ui-lint:\s*ignore\b([^\n]*)")
DEFAULT_FOCUS_WINDOW = 40


class Finding:
    __slots__ = ("path", "line", "rule", "message")

    def __init__(self, path: str, line: int, rule: str, message: str) -> None:
        self.path, self.line, self.rule, self.message = path, line, rule, message

    def as_dict(self) -> Dict[str, object]:
        return {"path": self.path, "line": self.line, "rule": self.rule, "message": self.message}

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.rule}: {self.message}"


# --------------------------------------------------------------------------- text helpers


def _blank(match: "re.Match[str]") -> str:
    """Replace matched text with spaces, keeping newlines so offsets and lines survive."""
    return re.sub(r"[^\n]", " ", match.group(0))


def strip_comments(text: str, ext: str) -> str:
    text = re.sub(r"<!--.*?-->", _blank, text, flags=re.DOTALL)
    text = re.sub(r"/\*.*?\*/", _blank, text, flags=re.DOTALL)
    if ext in {".jsx", ".tsx", ".scss"}:
        # Line comments only where "//" starts the line or follows whitespace and is not a URL.
        text = re.sub(r"(?m)(?:^|(?<=[\s;{}]))(?<!:)//[^\n]*", _blank, text)
    return text


def open_style_attributes(text: str) -> str:
    """Expose style="..." attribute bodies as CSS: blank the wrapper, end the body with ';'."""
    def fix(m: "re.Match[str]") -> str:
        return re.sub(r"[^\n]", " ", m.group(1)) + " " + m.group(3) + ";"

    return re.sub(r"(\bstyle\s*=\s*)([\"'])(.*?)\2", fix, text, flags=re.DOTALL | re.IGNORECASE)


class LineIndex:
    def __init__(self, text: str) -> None:
        self.starts = [0] + [m.end() for m in re.finditer(r"\n", text)]

    def line(self, offset: int) -> int:
        return bisect.bisect_right(self.starts, offset)


def _scan_value(text: str, start: int) -> Optional[str]:
    """Return the raw value from start to the first ; } or newline outside quotes, or None for a selector."""
    quote = ""
    i = start
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "'\"`":
            quote = ch
        elif ch in ";}\n":
            break
        elif ch == "{":
            return None  # "a:hover {" is a selector, not a declaration
        i += 1
    return text[start:i]


def _unwrap_js(value: str) -> str:
    """Turn a JS style-object value ('none', or 0, color: 'red') into its CSS value."""
    value = value.strip()
    quoted = re.match(r"^(['\"`])(.*?)\1\s*(,.*)?$", value, re.DOTALL)
    if quoted and (not quoted.group(3) or re.match(r",\s*([\w$]+\s*:|$)", quoted.group(3))):
        return quoted.group(2)
    cut = re.search(r",\s*[A-Za-z_$][\w$]*\s*:", value)
    if cut:
        value = value[:cut.start()]
    return value.rstrip(", ")


def declarations(text: str, names: str) -> Iterator[Tuple[int, str, str]]:
    """Yield (offset, property, value) for CSS declarations or JS style-object keys.

    names is a regex alternation of property names, for example "font-family|fontFamily".
    """
    pattern = re.compile(r"(?<![\w$-])(" + names + r")\s*:\s*", re.IGNORECASE)
    for m in pattern.finditer(text):
        value = _scan_value(text, m.end())
        if value is None:
            continue
        yield m.start(), m.group(1), _unwrap_js(value).strip()


def _clean_value(value: str) -> str:
    value = re.sub(r"!important", "", value, flags=re.IGNORECASE)
    return value.strip().strip("'\"`").strip()


def enclosing_rule(text: str, offset: int) -> Tuple[str, str]:
    """Return (selector, block body) of the innermost CSS rule around offset."""
    open_brace = text.rfind("{", 0, offset)
    close_before = text.rfind("}", 0, offset)
    if open_brace == -1 or close_before > open_brace:
        return "", ""
    sel_start = max(text.rfind(c, 0, open_brace) for c in "{};") + 1
    close_after = text.find("}", offset)
    body = text[open_brace + 1:close_after if close_after != -1 else len(text)]
    return text[sel_start:open_brace].strip(), body


# --------------------------------------------------------------------------- tag scanning


class Tag:
    __slots__ = ("name", "offset", "raw", "attrs", "has_spread")

    def __init__(self, name: str, offset: int, raw: str, attrs: Set[str], has_spread: bool) -> None:
        self.name, self.offset, self.raw, self.attrs, self.has_spread = name, offset, raw, attrs, has_spread


def iter_tags(text: str, jsx: bool) -> Iterator[Tag]:
    """Yield opening tags, walking quotes (and braces in JSX) so '>' inside values is skipped."""
    for m in re.finditer(r"<([A-Za-z][\w-]*)(?=[\s/>])", text):
        i = m.end()
        depth, quote = 0, ""
        masked: List[str] = []
        limit = min(len(text), i + 8000)
        while i < limit:
            ch = text[i]
            if quote:
                if ch == quote:
                    quote = ""
                masked.append(" " if ch != "\n" else ch)
            elif ch in "'\"" or (ch == "`" and depth):
                quote = ch
                masked.append(" ")
            elif jsx and ch == "{":
                depth += 1
                masked.append(" ")
            elif jsx and ch == "}":
                depth = max(0, depth - 1)
                masked.append(" ")
            elif ch == ">" and depth == 0:
                break
            else:
                masked.append(ch if depth == 0 else " ")
            i += 1
        else:
            continue
        raw = text[m.start():i + 1]
        attrs = {a.lower() for a in re.findall(r"(?<![\w:.@-])([A-Za-z_:@][\w:.@-]*)\s*=", "".join(masked))}
        attrs |= {a.lower() for a in re.findall(r"(?<![\w:.@=-])([A-Za-z_][\w-]*)(?=\s|/?$)", "".join(masked))}
        has_spread = bool(re.search(r"\{\s*\.\.\.", raw)) if jsx else False
        yield Tag(m.group(1), m.start(), raw, attrs, has_spread)


# --------------------------------------------------------------------------- rules


def check_focus(text: str, ext: str, index: LineIndex, window: int) -> Iterator[Tuple[int, str, str]]:
    lines_with_focus_visible = {index.line(m.start()) for m in re.finditer(r"focus-visible", text)}

    def near(line: int) -> bool:
        return any(abs(line - other) <= window for other in lines_with_focus_visible)

    for offset, _prop, value in declarations(text, r"outline|outline-style|outlineStyle"):
        tokens = _clean_value(value).lower().split()
        if not tokens or not set(tokens) <= {"none", "0", "0px"}:
            continue
        line = index.line(offset)
        selector, body = enclosing_rule(text, offset)
        if "focus-visible" in selector:
            continue
        if ":focus" in selector and re.search(r"(box-shadow|border(-color)?|text-decoration)\s*:\s*(?!none)", body):
            continue
        if near(line):
            continue
        yield line, "focus-outline-removed", f"outline: {_clean_value(value)} (selector '{selector or 'inline'}') has no :focus-visible style within {window} lines"

    # Utility classes in class/className strings: "outline-none" needs a focus-visible: partner.
    for m in re.finditer(r"\bclass(?:Name)?\s*=\s*\{?\s*([\"'`])(.*?)\1", text, re.DOTALL):
        classes = m.group(2).split()
        if not any(c in {"outline-none", "focus:outline-none", "outline-0"} for c in classes):
            continue
        replaced = any(c.startswith("focus-visible:") or (c.startswith("focus:") and "outline" not in c) for c in classes)
        if not replaced:
            yield index.line(m.start()), "focus-outline-removed", "class list removes the outline with no focus-visible: or focus: replacement class"


def check_tags(text: str, ext: str, index: LineIndex) -> Iterator[Tuple[int, str, str]]:
    jsx = ext in {".jsx", ".tsx"}
    for tag in iter_tags(text, jsx):
        name = tag.name if jsx else tag.name.lower()
        line = index.line(tag.offset)
        attrs = tag.attrs
        if name in STATIC_TAGS and not tag.has_spread and "onclick" in attrs:
            missing = [a for a in ("role", "tabindex") if a not in attrs]
            if missing:
                yield line, "click-on-static-element", f"<{name}> has a click handler but no {' or '.join(missing)}; use a <button> or add role, tabindex and key handling"
        if name == "img" and not tag.has_spread:
            has_size = "width" in attrs and "height" in attrs
            if not has_size and not re.search(r"aspect-?ratio", tag.raw, re.IGNORECASE):
                yield line, "img-missing-dimensions", "<img> needs width and height attributes (or an aspect-ratio) to reserve its space"
    for m in re.finditer(r"(?<![\w-])tabindex\s*=\s*[\"'{]?\s*\{?\s*(-?\d+)", text, re.IGNORECASE):
        if int(m.group(1)) > 0:
            yield index.line(m.start()), "tabindex-positive", f"tabindex={m.group(1)}; use 0 or -1 and fix the source order instead"


def _transition_properties(value: str) -> List[str]:
    props = []
    for item in _split_commas(_clean_value(value)):
        words = item.split()
        prop = "all"
        for w in words:
            lw = w.lower()
            if TIME_RE.fullmatch(lw) or lw in TIMING_WORDS or lw.startswith(("cubic-bezier(", "steps(", "var(")):
                continue
            prop = lw
            break
        props.append(prop)
    return props


def _split_commas(value: str) -> List[str]:
    parts, depth, current = [], 0, []
    for ch in value:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
    parts.append("".join(current))
    return [p.strip() for p in parts if p.strip()]


def check_transition_all(text: str, index: LineIndex) -> Iterator[Tuple[int, str, str]]:
    for offset, prop, value in declarations(text, r"transition|transition-property|transitionProperty"):
        cleaned = _clean_value(value).lower()
        if cleaned in {"none"} | GLOBAL_KEYWORDS or "var(" in cleaned:
            continue
        if "property" in prop.lower():
            hit = "all" in [p.strip() for p in cleaned.split(",")]
        else:
            hit = "all" in _transition_properties(cleaned)
        if hit:
            how = "names 'all'" if re.search(r"(^|[\s,])all\b", cleaned) else "names no property, so it means 'all'"
            yield index.line(offset), "transition-all", f"transition: {_clean_value(value)} {how}; list the properties that should animate"
    for m in re.finditer(r"\bclass(?:Name)?\s*=\s*\{?\s*([\"'`])(.*?)\1", text, re.DOTALL):
        if "transition-all" in m.group(2).split():
            yield index.line(m.start()), "transition-all", "class 'transition-all'; name the properties that should animate"


def _is_moving(prop: str) -> bool:
    return prop in MOVING_PROPS or prop.startswith(MOVING_PREFIXES)


def _balanced_body(text: str, open_brace: int) -> str:
    depth = 0
    for i in range(open_brace, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace + 1:i]
    return text[open_brace + 1:]


def _keyframes(text: str) -> Dict[str, Tuple[int, bool]]:
    """Map keyframes name -> (offset, moves content)."""
    found: Dict[str, Tuple[int, bool]] = {}
    for m in re.finditer(r"@(?:-webkit-)?keyframes\s+([\w-]+)\s*\{", text):
        body = _balanced_body(text, m.end() - 1)
        props = {p.lower() for p in re.findall(r"([\w-]+)\s*:", body)}
        found[m.group(1)] = (m.start(), any(_is_moving(p) for p in props))
    return found


def _animation_names(value: str) -> List[str]:
    names = []
    for item in _split_commas(value):
        for word in item.split():
            lw = word.lower()
            if TIME_RE.fullmatch(lw) or lw in TIMING_WORDS or re.fullmatch(r"[\d.]+", lw) or "(" in lw:
                continue
            names.append(word)
            break
    return names


def check_reduced_motion(text: str, index: LineIndex) -> Iterator[Tuple[int, str, str]]:
    """Flag the first moving animation or transition in a file with no reduced-motion query.

    Fades and colour changes are not motion for this purpose, so opacity-only keyframes
    and colour transitions pass. An animation whose keyframes live in another file counts.
    """
    if "prefers-reduced-motion" in text:
        return
    frames = _keyframes(text)
    candidates: List[Tuple[int, str]] = []
    for name, (offset, moving) in frames.items():
        if moving:
            candidates.append((offset, f"@keyframes {name}"))
    for offset, prop, value in declarations(text, r"animation|animation-name|animationName"):
        cleaned = _clean_value(value)
        if cleaned.lower() in {"none"} | GLOBAL_KEYWORDS:
            continue
        for name in _animation_names(cleaned):
            if name not in frames or frames[name][1]:
                candidates.append((offset, f"{prop}: {cleaned}"))
                break
    for offset, prop, value in declarations(text, r"transition|transition-property|transitionProperty"):
        cleaned = _clean_value(value).lower()
        if cleaned in {"none"} | GLOBAL_KEYWORDS:
            continue
        props = [p.strip() for p in cleaned.split(",")] if "property" in prop.lower() else _transition_properties(cleaned)
        if any(_is_moving(p) for p in props):
            candidates.append((offset, f"{prop}: {_clean_value(value)}"))
    if candidates:
        offset, what = min(candidates)
        yield index.line(offset), "motion-no-reduced-query", f"{what} moves content but the file has no @media (prefers-reduced-motion) rule"


# --------------------------------------------------------------------------- token baseline


def _norm_number(token: str) -> str:
    def fix(m: "re.Match[str]") -> str:
        num = m.group(1)
        if num.startswith("."):
            num = "0" + num
        if "." in num:
            num = num.rstrip("0").rstrip(".")
        return num + m.group(2)

    return re.sub(r"(?<![\w.])(\d*\.?\d+)([a-z%]*)", fix, token)


def _to_ms(number: str, unit: str) -> str:
    value = float(number) * (1000 if unit.lower() == "s" else 1)
    return f"{int(value) if value.is_integer() else round(value, 3)}ms"


def _is_token_reference(value: str) -> bool:
    return bool(re.fullmatch(r"var\([^)]*\)|\$[\w-]+|theme\([^)]*\)", value.strip()))


def collect_tokens(text: str, index: LineIndex) -> Iterator[Tuple[str, str, int]]:
    """Yield (category, normalised value, line) for the values the baseline tracks."""
    for offset, _p, value in declarations(text, r"font-family|fontFamily"):
        for family in _split_commas(_clean_value(value)):
            fam = family.strip().strip("'\"").strip().lower()
            if fam and fam not in GLOBAL_KEYWORDS and not _is_token_reference(fam):
                yield "font-families", re.sub(r"\s+", " ", fam), index.line(offset)
    radius_names = r"border-radius|border-(?:top|bottom|start|end)-(?:left|right|start|end)-radius|borderRadius|border(?:Top|Bottom)(?:Left|Right)Radius"
    for offset, _p, value in declarations(text, radius_names):
        cleaned = _clean_value(value).lower()
        if not cleaned or cleaned in GLOBAL_KEYWORDS or _is_token_reference(cleaned):
            continue
        if re.fullmatch(r"\d+(\.\d+)?", cleaned):
            cleaned += "px"  # a bare number in a JS style object means pixels
        yield "border-radii", _norm_number(re.sub(r"\s+", " ", cleaned)), index.line(offset)
    time_names = r"transition|transition-duration|transition-delay|transitionDuration|transitionDelay|animation|animation-duration|animation-delay|animationDuration|animationDelay"
    for offset, _p, value in declarations(text, time_names):
        for m in TIME_RE.finditer(_clean_value(value)):
            yield "durations", _to_ms(m.group(1), m.group(2)), index.line(offset)


CATEGORIES = ("font-families", "border-radii", "durations")
CATEGORY_LABEL = {"font-families": "font family", "border-radii": "border radius", "durations": "motion time"}


def load_baseline(path: str) -> Dict[str, Set[str]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(isinstance(data.get(c, []), list) for c in CATEGORIES):
        raise ValueError("baseline must be a JSON object with list values for " + ", ".join(CATEGORIES))
    return {c: set(data.get(c, [])) for c in CATEGORIES}


# --------------------------------------------------------------------------- driver


def suppressed(raw_lines: List[str], line: int, rule: str) -> bool:
    for candidate in (line, line - 1):
        if 1 <= candidate <= len(raw_lines):
            m = SUPPRESS_RE.search(raw_lines[candidate - 1])
            if m:
                named = {w for w in re.split(r"[\s,]+", m.group(1)) if w in RULES}
                if not named or rule in named:
                    return True
    return False


def lint_text(text: str, ext: str, path: str = "<text>", focus_window: int = DEFAULT_FOCUS_WINDOW,
              disabled: Iterable[str] = ()) -> Tuple[List[Finding], List[Tuple[str, str, int]]]:
    """Lint one file's text. Returns (findings, tokens)."""
    ext = ext.lower()
    code = strip_comments(text, ext)
    css = open_style_attributes(code) if ext in {".html", ".htm"} else code
    index = LineIndex(code)
    raw: List[Tuple[int, str, str]] = []
    raw += check_focus(css, ext, index, focus_window)
    raw += check_transition_all(css, index)
    if ext in MARKUP_EXT:
        raw += check_tags(code, ext, index)
    if ext in STYLE_EXT or ext in {".html", ".htm"}:
        raw += check_reduced_motion(css, index)
    off = set(disabled)
    raw_lines = text.splitlines()
    findings = [Finding(path, line, rule, msg) for line, rule, msg in raw
                if rule not in off and not suppressed(raw_lines, line, rule)]
    tokens = list(collect_tokens(css, index))
    return findings, tokens


def discover(paths: List[str]) -> List[Path]:
    found: List[Path] = []
    for p in paths:
        path = Path(p)
        if path.is_file():
            found.append(path)
        elif path.is_dir():
            for root, dirs, files in os.walk(path):
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
                for name in sorted(files):
                    if Path(name).suffix.lower() in SCANNED_EXT:
                        found.append(Path(root) / name)
    return found


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Lint HTML, CSS, SCSS, JSX and TSX for focus, keyboard, motion, image-size and token-drift defects.",
        epilog="Rules: " + "; ".join(f"{k} ({v})" for k, v in RULES.items()) + ". Exit 0 clean, 1 findings, 2 usage error.",
    )
    parser.add_argument("paths", nargs="*", help="files or folders to scan (folders are walked; node_modules, dist and build are skipped)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--baseline", metavar="FILE", help="report font families, radii and motion times not recorded in FILE")
    group.add_argument("--save-baseline", metavar="FILE", help="record the font families, radii and motion times in use to FILE")
    parser.add_argument("--disable", action="append", default=[], metavar="RULE", help="skip a rule (repeatable)")
    parser.add_argument("--focus-window", type=int, default=DEFAULT_FOCUS_WINDOW, metavar="N",
                        help=f"lines either side in which a :focus-visible rule counts as the replacement (default {DEFAULT_FOCUS_WINDOW})")
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    parser.add_argument("--list-rules", action="store_true", help="print the rule ids and exit")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    if args.list_rules:
        for rule, text in RULES.items():
            print(f"{rule}: {text}")
        return 0
    if not args.paths:
        print("ui_lint: give at least one file or folder", file=sys.stderr)
        return 2
    unknown = [r for r in args.disable if r not in RULES]
    if unknown:
        print(f"ui_lint: unknown rule(s): {', '.join(unknown)}", file=sys.stderr)
        return 2
    missing = [p for p in args.paths if not Path(p).exists()]
    if missing:
        print(f"ui_lint: not found: {', '.join(missing)}", file=sys.stderr)
        return 2
    baseline: Optional[Dict[str, Set[str]]] = None
    if args.baseline:
        try:
            baseline = load_baseline(args.baseline)
        except (OSError, ValueError) as exc:
            print(f"ui_lint: cannot read baseline {args.baseline}: {exc}", file=sys.stderr)
            return 2
    files = discover(args.paths)
    if not files:
        print("ui_lint: no .html, .htm, .css, .scss, .jsx or .tsx files found", file=sys.stderr)
        return 2

    findings: List[Finding] = []
    seen: Dict[str, Set[str]] = {c: set() for c in CATEGORIES}
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print(f"ui_lint: cannot read {path}: {exc}", file=sys.stderr)
            continue
        file_findings, tokens = lint_text(text, path.suffix, str(path), args.focus_window, args.disable)
        findings += file_findings
        raw_lines = text.splitlines()
        for category, value, line in tokens:
            seen[category].add(value)
            if baseline is not None and "token-drift" not in args.disable and value not in baseline[category]:
                if not suppressed(raw_lines, line, "token-drift"):
                    findings.append(Finding(str(path), line, "token-drift", f"new {CATEGORY_LABEL[category]} '{value}' is not in the baseline"))

    if args.save_baseline:
        payload = {"tool": "ui_lint", "version": 1}
        payload.update({c: sorted(seen[c]) for c in CATEGORIES})
        try:
            Path(args.save_baseline).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"ui_lint: cannot write baseline {args.save_baseline}: {exc}", file=sys.stderr)
            return 2
        counts = ", ".join(f"{len(seen[c])} {c}" for c in CATEGORIES)
        print(f"ui_lint: saved baseline to {args.save_baseline} ({counts})", file=sys.stderr)

    findings.sort(key=lambda f: (f.path, f.line, f.rule))
    if args.json:
        print(json.dumps({"files": len(files), "findings": [f.as_dict() for f in findings]}, indent=2))
    else:
        for f in findings:
            print(f)
        print(f"ui_lint: {len(findings)} finding(s) in {len(files)} file(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
