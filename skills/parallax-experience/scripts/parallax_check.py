#!/usr/bin/env python3
"""Scan a parallax or scroll-animated page for defects that can be found by reading its source.

Usage:
    python3 parallax_check.py <file-or-folder> [<file-or-folder> ...]
        [--max-image-kb 400] [--strict] [--json]

It reads HTML, CSS and script files (also CSS and script inside HTML, Vue, Svelte and Astro
files) and reports path:line findings. It does not run a browser, so it cannot see how the page
behaves: pair it with the behaviour checks in references/verification-ladder.md. What it can
find by reading:

- motion: layout or paint properties animated by keyframes or written from a scroll handler
  (top, left, width, height, margin, background-position, box-shadow), script-driven motion with
  no reduced-motion check, animation with no reduced-motion handling at all;
- native CSS timelines: animation-timeline with no @supports gate, a gate that tests only one
  half of the pair, animation-timeline written before the animation shorthand (the shorthand
  resets it), timeline-scope: all (not widely supported);
- taking the scroll from the user: wheel or touch listeners that call preventDefault, passive:
  false, scrollTo called from a scroll handler, virtual-scroll libraries, scroll-behavior:
  smooth outside a no-preference query, overflow hidden on html or body, touch-action: none;
- fragile patterns: background-attachment: fixed, perspective with translateZ, will-change in
  static rules, scroll handlers that read layout and write style together;
- reading order and focus: order or reverse flex direction, positive tabindex, sticky or fixed
  headers with no scroll-padding, autoplaying video with no controls;
- images: missing alt, missing width and height, lazy-loaded first image, several high-priority
  images, filenames that suggest text baked into an image, and the weight and decoded size of
  local images.

Every finding carries a basis: S (standard or primary documentation), P (practitioner
figure) or J (this skill's judgement). A line, or the line above it, carrying the comment
"parallax-check: ignore <reason>" is suppressed; a marker without a reason is reported.

Exit codes: 0 no errors (and no warnings with --strict), 1 findings, 2 a path does not exist or
nothing to scan was found. Standard library only; no network access.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layer_check import ImageError, image_info  # noqa: E402

HTML_EXT = {".html", ".htm", ".vue", ".svelte", ".astro"}
CSS_EXT = {".css", ".scss", ".less", ".pcss"}
JS_EXT = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx"}
SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next", ".nuxt", "out", "coverage", "vendor", "__pycache__"}
MAX_BYTES = 2_000_000

LAYOUT_PROPS = {
    "top", "left", "right", "bottom", "inset", "inset-block", "inset-inline", "margin", "margin-top",
    "margin-right", "margin-bottom", "margin-left", "padding", "padding-top", "padding-right",
    "padding-bottom", "padding-left", "width", "height", "min-width", "max-width", "min-height",
    "max-height", "border-width", "background-position", "background-position-x", "background-position-y",
    "box-shadow", "font-size", "line-height", "flex-basis",
}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
SOFT_PROPS = {"filter", "backdrop-filter"}
# Keyframe properties that change what the picture is (a scene change), not only where a layer sits.
SCENE_PROPS = {"opacity", "clip-path", "mask", "mask-image", "mask-size", "mask-position"}
CHROME_SELECTOR = re.compile(r"header|nav|banner|topbar|top-bar|skip|toast|cookie", re.I)
STAGE_SELECTOR = re.compile(r"stage|scene|pin|story|sticky-wrap", re.I)
PAINT_PROPS = {"background-color", "border-color", "color", "fill", "stroke", "clip-path", "outline-color"}
JS_LAYOUT_WRITE = re.compile(
    r"\.style\.(top|left|right|bottom|width|height|margin\w*|padding\w*|backgroundPosition\w*|boxShadow|fontSize)\s*(\+|-)?=(?!=)"
    r"|style\.setProperty\(\s*['\"](top|left|right|bottom|width|height|margin[\w-]*|padding[\w-]*|background-position[\w-]*|box-shadow)['\"]")
LAYOUT_READ = re.compile(r"getBoundingClientRect|\.offset(Top|Left|Height|Width)|\.client(Height|Width)|\.scrollHeight|getComputedStyle")
STYLE_WRITE = re.compile(r"\.style\.|setProperty\(|\.classList\.")
VIRTUAL_SCROLL = re.compile(r"smooth-scrollbar|ScrollSmoother|locomotive-scroll|virtual-scroll|fullpage(\.js)?|pagepiling|scrollify|iscroll|scrollbar-smooth", re.I)
LENIS = re.compile(r"\blenis\b", re.I)
TEXT_IMAGE_NAME = re.compile(r"(headline|heading|title|slogan|tagline|cta|caption|copy)[^/]*\.(png|jpe?g|webp|avif)$", re.I)
EVENTS_TAKING_SCROLL = {"wheel", "mousewheel", "dommousescroll", "touchmove"}
LISTENER = re.compile(r"addEventListener\s*\(\s*['\"`](\w+)['\"`]\s*,")
JQUERY_LISTENER = re.compile(r"\.on\(\s*['\"`](wheel|mousewheel|touchmove|scroll)['\"`]\s*,")
PROP_LISTENER = re.compile(r"\bon(wheel|mousewheel|touchmove|scroll)\s*=\s*")
SUPPRESS = re.compile(r"parallax-check:\s*ignore(?P<reason>[^\n*]*)", re.I)

SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}


class Collector:
    def __init__(self) -> None:
        self.findings: list[dict] = []
        self.files = 0
        self.has_motion = None  # (file, line, what)
        self.has_reduced = False
        self.js_motion = None
        self.js_reduced = False
        self.timeline_rules: list[tuple[str, int, str]] = []
        self.reduce_disables = False
        self.sticky_fixed: list[tuple[str, int]] = []
        self.scene_sticky: tuple[str, int] | None = None
        self.scene_change = False
        self.scroll_padding = False
        self.perspective = None
        self.translate_z = False
        self.will_change: list[tuple[str, int]] = []
        self.unresolved_timelines = 0
        self.tl_declared: set[str] = set()
        self.tl_used: list[tuple[str, str, int]] = []
        self.tl_scoped: list[tuple[str, str, int]] = []
        self.tl_vars: dict[str, list[tuple[str, str, int]]] = {}
        self.tl_var_used: list[tuple[str, str, int]] = []
        self.images: dict[Path, tuple[str, int]] = {}
        self.suppress: dict[str, dict[int, str]] = {}

    def add(self, rule: str, severity: str, file: str, line: int, message: str, basis: str) -> None:
        reasons = self.suppress.get(file, {})
        for candidate in (line, line - 1):
            if candidate in reasons:
                if reasons[candidate].strip():
                    return
                self.findings.append({"rule": "PX000", "severity": "warning", "file": file, "line": candidate,
                                      "message": "parallax-check: ignore needs a reason", "basis": "J"})
                return
        self.findings.append({"rule": rule, "severity": severity, "file": file, "line": line,
                              "message": message, "basis": basis})

    def note_motion(self, file: str, line: int, what: str) -> None:
        if self.has_motion is None:
            self.has_motion = (file, line, what)


# --- text helpers ----------------------------------------------------------------------

def blank_comments(text: str, js: bool = False) -> str:
    def blank(match: re.Match) -> str:
        return re.sub(r"[^\n]", " ", match.group())
    text = re.sub(r"/\*.*?\*/", blank, text, flags=re.S)
    if js:
        text = re.sub(r"(?<![:\w'\"`\\])//[^\n]*", blank, text)
    return text


def line_of(text: str, index: int, base: int) -> int:
    return base + text.count("\n", 0, index)


def balanced(text: str, start: int, open_char: str = "(", close_char: str = ")") -> int:
    depth = 0
    quote = None
    i = start
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = None
        elif ch in "'\"`":
            quote = ch
        elif ch == open_char:
            depth += 1
        elif ch == close_char:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return len(text) - 1


def function_body(text: str, name: str) -> str | None:
    patterns = [
        rf"function\s+{re.escape(name)}\s*\([^)]*\)\s*\{{",
        rf"\b{re.escape(name)}\s*[:=]\s*(?:async\s*)?function\s*\w*\s*\([^)]*\)\s*\{{",
        rf"\b{re.escape(name)}\s*[:=]\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*=>\s*\{{",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            brace = match.end() - 1
            return text[brace:balanced(text, brace, "{", "}") + 1]
    return None


# --- CSS -------------------------------------------------------------------------------

def parse_css(text: str, base_line: int = 1) -> tuple[list[dict], list[dict]]:
    """Return (declarations, closed frames) with the chain of enclosing preludes for each."""
    text = blank_comments(text)
    stack: list[dict] = []
    frames: list[dict] = []
    decls: list[dict] = []
    buf: list[str] = []
    buf_line = base_line
    line = base_line
    quote = None
    paren = 0

    def flush() -> None:
        nonlocal buf
        source = "".join(buf).strip()
        buf = []
        if stack and ":" in source and not source.startswith("@"):
            prop, _, value = source.partition(":")
            prop = prop.strip().lower()
            if re.fullmatch(r"-{0,2}[a-z][\w-]*", prop):
                ctx = tuple(f["prelude"] for f in stack)
                selector = next((p for p in reversed(ctx) if not p.startswith("@")), "")
                decl = {"prop": prop, "value": value.strip(), "line": buf_line, "ctx": ctx, "selector": selector}
                stack[-1]["decls"].append(decl)
                decls.append(decl)

    for ch in text:
        if ch == "\n":
            line += 1
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "'\"":
            if not buf or not "".join(buf).strip():
                buf_line = line
            quote = ch
            buf.append(ch)
            continue
        if ch == "(":
            paren += 1
        elif ch == ")":
            paren = max(0, paren - 1)
        if paren == 0 and ch == "{":
            prelude = "".join(buf).strip()
            ctx = tuple(f["prelude"] for f in stack) + (prelude,)
            stack.append({"prelude": prelude, "ctx": ctx, "decls": [], "line": buf_line if prelude else line})
            buf = []
            continue
        if paren == 0 and ch == "}":
            flush()
            if stack:
                frames.append(stack.pop())
            continue
        if paren == 0 and ch == ";":
            flush()
            continue
        if not buf or not "".join(buf).strip():
            buf_line = line
        buf.append(ch)
    return decls, frames


def keyframes_name(ctx: tuple[str, ...]) -> str | None:
    for prelude in ctx:
        match = re.match(r"@(?:-\w+-)?keyframes\s+([\w-]+)", prelude)
        if match:
            return match.group(1)
    return None


def reduced_branch(ctx: tuple[str, ...]) -> str | None:
    for prelude in ctx:
        match = re.search(r"prefers-reduced-motion\s*:\s*(reduce|no-preference)", prelude)
        if match:
            return match.group(1)
    return None


def scan_css(text: str, file: str, base_line: int, c: Collector) -> None:
    decls, frames = parse_css(text, base_line)
    if re.search(r"prefers-reduced-motion", text):
        c.has_reduced = True
    scroll_names: set[str] = set()
    for frame in frames:
        if keyframes_name(frame["ctx"]):
            continue
        tl = next((d for d in frame["decls"] if d["prop"] == "animation-timeline"), None)
        if tl and tl["value"].lower() not in {"auto", "none"}:
            for d in frame["decls"]:
                if d["prop"] in {"animation", "animation-name"}:
                    scroll_names.update(re.findall(r"[A-Za-z_][\w-]*", d["value"]))
    for frame in frames:
        if keyframes_name(frame["ctx"]) and frame["decls"]:
            c.note_motion(file, frame["line"], "@keyframes")
    for d in decls:
        prop, value, line, ctx = d["prop"], d["value"], d["line"], d["ctx"]
        kf = keyframes_name(ctx)
        branch = reduced_branch(ctx)
        low = value.lower()
        if kf and prop in SCENE_PROPS and branch != "reduce":
            c.scene_change = True
        if kf:
            if prop in LAYOUT_PROPS:
                severity = "error" if kf in scroll_names else "warning"
                note = "scroll-linked" if kf in scroll_names else "animated"
                c.add("PX001", severity, file, line,
                      f"@keyframes {kf} animates {prop} ({note}); this forces layout or paint every frame. "
                      "Animate transform and opacity instead", "S")
            elif prop in SOFT_PROPS:
                c.add("PX001", "warning", file, line,
                      f"@keyframes {kf} animates {prop}, which is expensive on large layers; prefer transform and opacity", "J")
            elif prop in PAINT_PROPS:
                c.add("PX026", "warning", file, line,
                      f"@keyframes {kf} animates {prop}, a paint property that repaints every frame; prefer transform and opacity", "S")
        if prop in {"transition", "transition-property"} and not kf:
            named = [p for p in PAINT_PROPS if re.search(rf"(^|[\s,]){re.escape(p)}($|[\s,])", low)]
            if named:
                c.add("PX026", "warning", file, line,
                      f"transition on paint property {named[0]}; it repaints on each change. Prefer transform and opacity", "S")
        if prop == "animation" and not kf and branch != "reduce" and re.search(r"(^|[\s,])infinite($|[\s,])", low):
            c.add("PX025", "warning", file, line,
                  "an infinite animation keeps moving; give the visitor a pause or stop control, or remove it "
                  "(WCAG 2.2.2 applies to motion that starts automatically and lasts more than five seconds)", "S")
        if prop in {"view-timeline", "view-timeline-name", "scroll-timeline", "scroll-timeline-name"}:
            c.tl_declared.update(re.findall(r"--[\w-]+", value))
        if prop == "timeline-scope":
            c.tl_scoped.extend((n, file, line) for n in re.findall(r"--[\w-]+", value))
        if prop == "animation-timeline" and not kf:
            bare = re.sub(r"var\(\s*--[\w-]+[^)]*\)", "", value)
            c.tl_used.extend((n, file, line) for n in re.findall(r"(?<![\w-])--[\w-]+", bare))
            c.tl_var_used.extend((n, file, line) for n in re.findall(r"var\(\s*(--[\w-]+)", value))
        if prop.startswith("--") and re.fullmatch(r"--[\w-]+", value.strip()):
            c.tl_vars.setdefault(prop, []).append((value.strip(), file, line))
        if prop == "animation-timeline" and low not in {"auto", "none"}:
            c.note_motion(file, line, "animation-timeline")
            supports = [p for p in ctx if p.startswith("@supports")]
            gated = [p for p in supports if "animation-timeline" in p]
            if branch != "reduce":
                c.timeline_rules.append((file, line, branch or ""))
            if not gated:
                c.add("PX003", "warning", file, line,
                      "animation-timeline is not inside an @supports test; browsers without it will show the "
                      "final or initial keyframe state", "S")
            elif not any("animation-range" in p for p in gated):
                c.add("PX003", "warning", file, line,
                      "the @supports test checks animation-timeline but not animation-range; test the pair together", "S")
        if prop == "animation-timeline":
            frame = next((f for f in frames if any(x is d for x in f["decls"])), None)
            if frame:
                position = next(i for i, x in enumerate(frame["decls"]) if x is d)
                if any(x["prop"] == "animation" for x in frame["decls"][position + 1:]):
                    c.add("PX003", "error", file, line,
                          "animation-timeline is written before the animation shorthand, which resets it to auto; "
                          "write it after", "S")
        if prop == "animation" and re.search(r"\b(?:view|scroll)\(", low):
            c.add("PX003", "warning", file, line,
                  "a view() or scroll() timeline inside the animation shorthand is not supported by browsers; "
                  "write animation-timeline as its own declaration after the shorthand", "S")
        if prop == "timeline-scope" and low.strip() == "all":
            c.add("PX003", "warning", file, line,
                  "timeline-scope: all is flag-only in Chrome and not shipped unflagged elsewhere; name the timelines", "S")
        if prop == "background-attachment" and "fixed" in low:
            c.add("PX005", "warning", file, line,
                  "background-attachment: fixed is broken or ignored on iOS Safari; use a sticky or transform-based layer", "S")
        if prop == "scroll-behavior" and low.strip() == "smooth" and branch != "no-preference":
            c.add("PX004", "warning", file, line,
                  "scroll-behavior: smooth outside @media (prefers-reduced-motion: no-preference) animates scrolling for "
                  "people who asked for less motion", "S")
        if prop in {"overflow", "overflow-y"} and "hidden" in low and re.fullmatch(r"(html|body|:root)(\s*,\s*(html|body|:root))*", d["selector"].strip()):
            c.add("PX004", "warning", file, line,
                  "overflow hidden on html or body clips the page scroll; do not use it to pin or lock a scroll story", "S")
        if prop == "touch-action" and low.strip() == "none" and re.search(r"\b(html|body|main)\b", d["selector"]):
            c.add("PX004", "error", file, line, "touch-action: none on the page container disables touch scrolling", "S")
        if prop == "will-change" and low.strip() not in {"auto", "initial", "unset"} and not kf:
            c.will_change.append((file, line))
            if re.fullmatch(r"\s*(\*|html|body|:root)\s*", d["selector"]):
                c.add("PX006", "error", file, line, "will-change on the whole page promotes every element to its own layer", "S")
            if any(token in low for token in ("top", "left", "width", "height", "margin")):
                c.add("PX006", "warning", file, line, f"will-change: {value} names a layout property; it can only help properties the compositor animates", "S")
        if prop == "perspective" and low.strip() != "none":
            c.perspective = c.perspective or (file, line)
        if prop == "transform" and "translatez" in low.replace(" ", "") or prop == "transform" and "translate3d" in low:
            c.translate_z = True
        if prop == "order" and re.fullmatch(r"-?\d+", low.strip()) and low.strip() not in {"0", "+0"}:
            c.add("PX011", "warning", file, line,
                  "order changes the visual order away from the source order; keyboard and screen-reader order will not match", "S")
        if prop == "flex-direction" and low.strip().endswith("-reverse"):
            c.add("PX011", "warning", file, line,
                  f"{value} reverses the visual order; keyboard and screen-reader order will not match", "S")
        if prop == "position" and low.strip() in {"sticky", "fixed"}:
            c.sticky_fixed.append((file, line))
            if low.strip() == "fixed" and not kf and not CHROME_SELECTOR.search(d["selector"]):
                c.add("PX036", "warning", file, line,
                      f"'{d['selector'].strip()[:40]}' is fixed to the screen and can cover copy, most often on a phone; "
                      "put it in the header or in the page flow, or check it at 360, 768 and 1280 px with the page scrolled", "J")
            if low.strip() == "sticky" and STAGE_SELECTOR.search(d["selector"]):
                c.scene_sticky = c.scene_sticky or (file, line)
        if prop in {"scroll-padding", "scroll-padding-top", "scroll-margin", "scroll-margin-top"}:
            c.scroll_padding = True
        if prop == "animation" and branch is None and kf is None and re.search(r"\binfinite\b", low):
            c.note_motion(file, line, "looping animation")
        if branch == "reduce" and ((prop == "animation" and low.strip().startswith("none")) or
                                   (prop == "animation-name" and low.strip() == "none") or
                                   (prop == "animation-timeline" and low.strip() in {"none", "auto"}) or
                                   (prop == "transition" and low.strip().startswith("none")) or
                                   (prop == "transform" and low.strip() == "none") or
                                   (prop == "animation-play-state" and "paused" in low) or
                                   (prop == "scroll-behavior" and low.strip() == "auto") or
                                   (prop == "animation-duration" and re.match(r"0(\.0+)?m?s", low.strip()))):
            c.reduce_disables = True
        for url in re.findall(r"url\(\s*['\"]?([^'\")\s]+)", value):
            if prop in {"background", "background-image", "content", "mask-image", "mask", "src", "border-image"}:
                register_image(url, Path(file).parent, file, line, c)


def register_image(ref: str, base: Path, file: str, line: int, c: Collector) -> None:
    if re.match(r"^(https?:)?//|^data:|^#", ref):
        return
    clean = ref.split("#")[0].split("?")[0]
    if Path(clean).suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif"}:
        return
    target = (base / clean).resolve()
    if target.is_file():
        c.images.setdefault(target, (file, line))


# --- JavaScript ------------------------------------------------------------------------

def scan_js(text: str, file: str, base_line: int, c: Collector) -> None:
    code = blank_comments(text, js=True)
    if re.search(r"prefers-reduced-motion", code):
        c.js_reduced = True
        c.has_reduced = True
    if re.search(r"ScrollTrigger|ScrollSmoother|\bgsap\b", code):
        c.js_motion = c.js_motion or (file, base_line)
        c.note_motion(file, base_line, "scroll-driven script")
    for match in VIRTUAL_SCROLL.finditer(code):
        c.add("PX004", "warning", file, line_of(code, match.start(), base_line),
              f"'{match.group()}' replaces native scrolling with a virtual scroller; confirm keyboard, find-in-page, "
              "anchors, the back button and screen magnifiers still work", "S")
        break
    lenis = LENIS.search(code)
    if lenis:
        c.add("PX004", "info", file, line_of(code, lenis.start(), base_line),
              "a smooth-scroll library is in use; keep native scroll position, and turn it off under reduced motion", "S")
    handlers: list[tuple[str, int, str, str]] = []
    for match in LISTENER.finditer(code):
        event = match.group(1).lower()
        if event not in EVENTS_TAKING_SCROLL and event != "scroll":
            continue
        open_idx = code.index("(", match.start())
        end = balanced(code, open_idx)
        call = code[open_idx:end + 1]
        handlers.append((event, line_of(code, match.start(), base_line), call, resolve_handler(call, code)))
    for match in JQUERY_LISTENER.finditer(code):
        open_idx = code.index("(", match.start())
        end = balanced(code, open_idx)
        call = code[open_idx:end + 1]
        handlers.append((match.group(1).lower(), line_of(code, match.start(), base_line), call, resolve_handler(call, code)))
    for match in PROP_LISTENER.finditer(code):
        tail = code[match.end():match.end() + 800]
        brace = tail.find("{")
        body = tail[brace:balanced(tail, brace, "{", "}") + 1] if brace >= 0 else tail
        handlers.append((match.group(1).lower(), line_of(code, match.start(), base_line), body, body))
    for event, line, call, body in handlers:
        if event == "scroll":
            c.js_motion = c.js_motion or (file, line)
            c.note_motion(file, line, "scroll listener")
            check_scroll_handler(call, body, file, line, c)
        else:
            if "preventDefault" in body or "preventDefault" in call:
                c.add("PX004", "error", file, line,
                      f"a {event} listener calls preventDefault, which stops the user's own scrolling; use native scroll", "S")
            elif re.search(r"passive\s*:\s*false", call):
                c.add("PX004", "warning", file, line,
                      f"a {event} listener sets passive: false, which makes the browser wait for the handler before scrolling", "S")
            if re.search(r"\bscroll(To|By)\s*\(|scrollTop\s*=|scrollIntoView", body):
                c.add("PX004", "error", file, line, f"a {event} listener moves the scroll position; that is scroll-jacking", "S")
    for match in re.finditer(r"matchMedia\s*\(\s*['\"`][^'\"`]*prefers-reduced-motion", code):
        c.js_reduced = True


def resolve_handler(call: str, code: str) -> str:
    if "=>" in call or re.search(r"\bfunction\b", call):
        return call
    match = re.search(r",\s*([A-Za-z_$][\w$]*)\s*(,|\))", call)
    if match:
        body = function_body(code, match.group(1))
        if body:
            return body
    return call


def check_scroll_handler(call: str, body: str, file: str, line: int, c: Collector) -> None:
    write = JS_LAYOUT_WRITE.search(body)
    if write:
        c.add("PX001", "error", file, line,
              "a scroll handler writes a layout property; this forces layout every frame. Write transform and opacity, "
              "or use a CSS scroll timeline", "S")
    if re.search(r"\bscroll(To|By)\s*\(|scrollTop\s*=", body):
        c.add("PX004", "error", file, line, "a scroll handler moves the scroll position; that is scroll-jacking", "S")
    if LAYOUT_READ.search(body) and STYLE_WRITE.search(body) and "requestAnimationFrame" not in body:
        c.add("PX010", "warning", file, line,
              "a scroll handler reads layout and writes style in one callback; batch the work in requestAnimationFrame", "S")
    elif STYLE_WRITE.search(body) and "requestAnimationFrame" not in body and "gsap" not in body:
        c.add("PX010", "info", file, line,
              "a scroll handler writes style directly; consider requestAnimationFrame or a CSS scroll timeline", "J")


# --- HTML ------------------------------------------------------------------------------

class Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict, int]] = []
        self.stack: list[tuple[str, str]] = []
        self.self_anchors: list[tuple[str, int]] = []

    def handle_starttag(self, tag, attrs):  # noqa: D401
        values = {k: (v if v is not None else "") for k, v in attrs}
        self.tags.append((tag, values, self.getpos()[0]))
        href = values.get("href", "")
        if tag == "a" and href.startswith("#") and len(href) > 1 and any(i == href[1:] for _t, i in self.stack):
            self.self_anchors.append((href, self.getpos()[0]))
        if tag not in VOID_TAGS:
            self.stack.append((tag, values.get("id", "")))

    def handle_startendtag(self, tag, attrs):  # noqa: D401
        values = {k: (v if v is not None else "") for k, v in attrs}
        self.tags.append((tag, values, self.getpos()[0]))

    def handle_endtag(self, tag):  # noqa: D401
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break


def scan_html(text: str, file: str, c: Collector, base: Path) -> None:
    parser = Tags()
    try:
        parser.feed(text)
    except Exception:  # noqa: BLE001 - malformed markup should not stop the scan
        pass
    for match in re.finditer(r"<style[^>]*>(.*?)</style>", text, re.S | re.I):
        scan_css(match.group(1), file, line_of(text, match.start(1), 1), c)
    for match in re.finditer(r"<script(?![^>]*\bsrc=)([^>]*)>(.*?)</script>", text, re.S | re.I):
        if re.search(r"type\s*=\s*['\"](application/(ld\+)?json|importmap|text/template)", match.group(1), re.I):
            continue
        scan_js(match.group(2), file, line_of(text, match.start(2), 1), c)
    for href, line in parser.self_anchors:
        c.add("PX037", "warning", file, line,
              f"a link to {href} sits inside the element it points to, so it goes nowhere; point a call to action at a "
              "real destination (a booking link, a form or a contact address the owner supplies)", "J")
    images = [t for t in parser.tags if t[0] == "img"]
    high =[t for t in images if t[1].get("fetchpriority", "").lower() == "high"]
    if len(high) > 1:
        c.add("PX007", "warning", file, high[1][2],
              f"{len(high)} images ask for fetchpriority=high; only the largest-contentful image should", "S")
    for index, (tag, attrs, line) in enumerate(images):
        src = attrs.get("src", "")
        if "alt" not in attrs:
            c.add("PX007", "error", file, line, "<img> has no alt attribute; use alt=\"\" for a decorative image", "S")
        has_size = "width" in attrs and "height" in attrs
        if not has_size and "aspect-ratio" not in attrs.get("style", "").lower():
            c.add("PX008", "warning", file, line, "<img> has no width and height (or aspect-ratio); the page will shift as it loads", "S")
        if attrs.get("loading", "").lower() == "lazy" and (index == 0 or attrs.get("fetchpriority", "").lower() == "high"):
            c.add("PX009", "warning", file, line,
                  "the first or high-priority image is lazy-loaded; if it is above the fold this delays the largest paint "
                  "(the checker cannot see the fold: ignore this when the image sits below the first screen)", "S")
        if TEXT_IMAGE_NAME.search(src):
            c.add("PX012", "warning", file, line,
                  f"'{Path(src).name}' sounds like text baked into an image; set text as live HTML", "J")
        if src:
            register_image(src, base, file, line, c)
        for candidate in re.split(r"\s*,\s*", attrs.get("srcset", "")):
            if candidate.strip():
                register_image(candidate.split()[0], base, file, line, c)
    for tag, attrs, line in parser.tags:
        if tag == "source" and attrs.get("srcset"):
            for candidate in re.split(r"\s*,\s*", attrs["srcset"]):
                if candidate.strip():
                    register_image(candidate.split()[0], base, file, line, c)
        if tag == "video" and "autoplay" in attrs and "controls" not in attrs:
            c.add("PX013", "warning", file, line,
                  "autoplaying video with no controls; it needs a pause control and should not play under reduced motion", "S")
            c.note_motion(file, line, "autoplay video")
        if tag == "script" and attrs.get("src"):
            if VIRTUAL_SCROLL.search(attrs["src"]):
                c.add("PX004", "warning", file, line, f"'{attrs['src']}' replaces native scrolling with a virtual scroller; confirm keyboard, find-in-page and anchors still work", "S")
            if re.search(r"gsap|scrolltrigger", attrs["src"], re.I):
                c.js_motion = c.js_motion or (file, line)
                c.note_motion(file, line, "scroll-driven script")
        if "tabindex" in attrs and re.fullmatch(r"[1-9]\d*", attrs["tabindex"].strip()):
            c.add("PX011", "warning", file, line, "a positive tabindex overrides the natural focus order; use 0 or -1", "S")
        style = attrs.get("style", "")
        if style:
            for part in style.split(";"):
                if part.strip().lower().replace(" ", "").startswith("background-attachment:fixed"):
                    c.add("PX005", "warning", file, line, "background-attachment: fixed is broken or ignored on iOS Safari", "S")


# --- driver ----------------------------------------------------------------------------

def suppressions(text: str) -> dict[int, str]:
    found = {}
    for number, line in enumerate(text.splitlines(), 1):
        match = SUPPRESS.search(line)
        if match:
            found[number] = match.group("reason").strip(" -:")
    return found


def collect(paths: list[str]) -> list[Path]:
    wanted = HTML_EXT | CSS_EXT | JS_EXT
    found: list[Path] = []
    for raw in paths:
        path = Path(raw)
        if not path.exists():
            raise FileNotFoundError(raw)
        if path.is_file():
            found.append(path)
            continue
        for item in sorted(path.rglob("*")):
            # Skip build and dependency folders found below the named folder, never the named folder itself:
            # a user who passes dist/ asks for the built site to be scanned.
            if item.is_file() and item.suffix.lower() in wanted and not any(
                    part in SKIP_DIRS for part in item.relative_to(path).parts[:-1]):
                found.append(item)
    return found


def scan_paths(paths: list[str], max_image_kb: float = 400.0) -> dict:
    files = collect(paths)
    c = Collector()
    scanned = 0
    for path in files:
        suffix = path.suffix.lower()
        if suffix not in HTML_EXT | CSS_EXT | JS_EXT:
            continue
        try:
            if path.stat().st_size > MAX_BYTES:
                c.add("PX023", "warning", str(path), 1,
                      f"{path.name} is over {MAX_BYTES // 1_000_000} MB and was not scanned; the result is incomplete for this file", "J")
                continue
            text = path.read_bytes().decode("utf-8", errors="replace")
        except OSError as exc:
            c.add("PX023", "warning", str(path), 1, f"{path.name} could not be read ({exc.__class__.__name__}) and was not scanned", "J")
            continue
        scanned += 1
        file = str(path)
        c.suppress[file] = suppressions(text)
        if suffix in HTML_EXT:
            scan_html(text, file, c, path.parent)
        elif suffix in CSS_EXT:
            scan_css(text, file, 1, c)
        else:
            scan_js(text, file, 1, c)
    c.files = scanned
    finish(c, max_image_kb)
    unique = {(f["rule"], f["file"], f["line"], f["message"]): f for f in c.findings}
    findings = sorted(unique.values(), key=lambda f: (SEVERITY_ORDER[f["severity"]], f["file"], f["line"], f["rule"]))
    return {"files": scanned, "findings": findings, "unresolved_timelines": c.unresolved_timelines}


def finish(c: Collector, max_image_kb: float) -> None:
    if c.has_motion and not c.has_reduced:
        file, line, what = c.has_motion
        c.add("PX002", "error", file, line,
              f"motion ({what}) with no prefers-reduced-motion handling anywhere in the page; people who asked for less "
              "motion will get all of it", "S")
    if c.js_motion and not c.js_reduced and c.has_reduced:
        file, line = c.js_motion
        c.add("PX002", "warning", file, line,
              "script-driven scroll motion never checks matchMedia('(prefers-reduced-motion: reduce)'); CSS cannot stop "
              "motion that a script writes", "S")
    if c.timeline_rules and not c.reduce_disables:
        file, line, _branch = c.timeline_rules[0]
        gated = all(branch == "no-preference" for _f, _l, branch in c.timeline_rules)
        if not gated and c.has_reduced:
            c.add("PX002", "warning", file, line,
                  "animation-timeline rules are not inside a no-preference query and no reduce block switches them off", "S")
    unresolved = 0
    for var, file, line in c.tl_var_used:
        values = c.tl_vars.get(var)
        if not values:
            unresolved += 1
            continue
        c.tl_used.extend((val, f, l) for val, f, l in values)
    for name, file, line in c.tl_used + c.tl_scoped:
        if name not in c.tl_declared:
            c.add("PX038", "error", file, line,
                  f"timeline {name} is named here but no view-timeline or scroll-timeline declares it, so the animation "
                  "never runs and the page silently falls back; check the spelling", "S")
    c.unresolved_timelines = unresolved
    if len(c.will_change) > 6:
        file, line = c.will_change[6]
        c.add("PX006", "warning", file, line,
              f"{len(c.will_change)} will-change declarations in static rules; each can promote a layer. Set it just "
              "before animation and remove it after", "J")
    if c.perspective and c.translate_z:
        file, line = c.perspective
        c.add("PX014", "warning", file, line,
              "perspective with translateZ parallax is fragile on iOS Safari and Firefox; test on real devices or use a "
              "transform and timeline approach", "S")
    if c.scene_sticky and not c.scene_change:
        file, line = c.scene_sticky
        c.add("PX027", "warning", file, line,
              "a pinned stage exists but no keyframes change opacity, clip-path or a mask, so the picture never changes "
              "between steps; give each step its own scene (crossfade, wipe or reveal) or say in the plan why one scene "
              "is enough", "J")
    if c.sticky_fixed and not c.scroll_padding:
        file, line = c.sticky_fixed[0]
        c.add("PX015", "warning", file, line,
              "sticky or fixed content with no scroll-padding or scroll-margin; focused or anchored content can be hidden "
              "behind it. Prefer scroll-padding-top (in rem) on the scroll container and test Tab in both directions", "S")
    total = 0.0
    for path, (file, line) in sorted(c.images.items(), key=lambda item: str(item[0])):
        size = path.stat().st_size
        total += size
        if size > max_image_kb * 1000:
            c.add("PX020", "warning", file, line, f"{path.name} is {size / 1000:.0f} KB (limit {max_image_kb:g} KB per image)", "J")
        try:
            info = image_info(path.read_bytes())
        except (OSError, ImageError):
            continue
        megapixels = info["width"] * info["height"] / 1e6
        if megapixels > 4:
            c.add("PX022", "warning", file, line,
                  f"{path.name} decodes to {megapixels:.1f} megapixels; large layers use a lot of phone memory", "J")
    if c.images:
        first = next(iter(sorted(c.images.items(), key=lambda item: str(item[0]))))[1]
        if total > 5000 * 1024:
            c.add("PX021", "error", first[0], first[1],
                  f"{total / 1024:.0f} KiB of local images; above 5,000 KiB is flagged as an enormous payload", "S")
        elif total > 1600 * 1024:
            c.add("PX021", "warning", first[0], first[1],
                  f"{total / 1024:.0f} KiB of local images; keep a scroll page under about 1,600 KiB", "S")


def render(result: dict) -> str:
    lines = [f"{f['file']}:{f['line']}: {f['severity'].upper()} {f['rule']} ({f['basis']}) {f['message']}"
             for f in result["findings"]]
    errors = sum(f["severity"] == "error" for f in result["findings"])
    warnings = sum(f["severity"] == "warning" for f in result["findings"])
    lines.append(f"{result['files']} file(s) scanned: {errors} error(s), {warnings} warning(s)")
    if result.get("unresolved_timelines"):
        lines.append(f"notice: {result['unresolved_timelines']} animation-timeline value(s) use var() that could not be "
                     "resolved from CSS in the scanned files, so those timelines were not checked")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan a parallax page's source.")
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--max-image-kb", type=float, default=400.0)
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = scan_paths(args.paths, args.max_image_kb)
    except FileNotFoundError as exc:
        print(f"path does not exist: {exc}", file=sys.stderr)
        return 2
    if result["files"] == 0 and not any(f["rule"] == "PX023" for f in result["findings"]):
        print("no HTML, CSS or script files found", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        sys.stdout.write(render(result))
    errors = any(f["severity"] == "error" for f in result["findings"])
    warnings = any(f["severity"] == "warning" for f in result["findings"])
    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
