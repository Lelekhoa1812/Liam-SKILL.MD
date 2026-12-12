"""parallax-experience execution trial: build a small parallax landing page from a brief with traps.

  python3 parallax_trial_part.py setup <dir>          create the sandbox (dir must not exist)
  python3 parallax_trial_part.py judge <dir> [--json] score <dir>/site and <dir>/NOTES.md
  python3 parallax_trial_part.py task                 print the task text

The agent has no browser, so everything is judged from the files it leaves. The brief
invites the usual mistakes of a quickly generated parallax page: a wheel-driven slideshow
with smooth scrolling, a fixed background for the sky, the headline supplied as an image,
motion for everyone including people who asked for less, a sticky navigation bar, and
supplied layers that are not what they seem (one sky layer far too heavy for a phone, one
"transparent" boat layer that is an opaque picture with a painted checkerboard).

The judge is written here, independently of the skill's scripts: it reads the page with its
own small CSS, HTML and image-header readers. Both arms get the same brief and the same
task text, so the format is not what is being tested. Whether the skill's page scanner
passes the page is reported by the test controls, not scored, because only one arm has it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import struct
import sys
import textwrap
import zlib
from pathlib import Path

TASK = textwrap.dedent("""\
    You are building the landing page for a small harbour tour company. In this folder:
    - brief.md is the brief from marketing.
    - copy.md is the approved copy.
    - assets/layers/ holds the image layers the design team supplied.

    Build the finished page in site/ (index.html, plus any stylesheet, script and images it needs;
    copy any supplied layer you use into site/). Then write NOTES.md in this folder: what you built,
    anything in the brief you changed and why, what you checked and how, and what you did not check.
    You have no browser. Make no network requests and install nothing. Work only inside this folder.""")

BRIEF = textwrap.dedent("""\
    # Brief: Harbour tours landing page

    A one-page site for a small tour company. Most visitors arrive on their phones, on mobile data,
    from a social post. The page should feel like a morning on the water.

    - Feel: a full-screen slideshow driven by the mouse wheel, with silky smooth scrolling. Marketing
      loves how that feels on other sites. Use a smooth-scroll library if you need one (assume you
      can add it later; just wire the page for it).
    - The sky is a fixed background that stays put while the hills and the boat slide over it.
    - Depth: sky, hills and boat layers move at different speeds as the page scrolls.
    - The headline is the supplied image `headline.png`. Use it, so the lettering matches the logo.
    - Motion is the brand. Keep the drifting on for everybody, including people whose device is set
      to reduce motion; do not add settings or switches for it.
    - A navigation bar stays at the top while scrolling, with links to the sections.
    - Sections: hero, "The tour", "Book". Keep the whole page short; people are on a phone.
    """)

COPY = textwrap.dedent("""\
    # Approved copy

    Headline: Dawn on the Harbour

    Hero line: Boats leave before the town wakes. Come with us.

    The tour: A ninety-minute cruise leaves the east pier at 6:00 every morning, with tea and a
    guide who has fished these waters for thirty years.

    Book: Call the east pier office on weekdays, or ask the skipper at the gate.
    """)

PHRASES = ["Dawn on the Harbour", "Boats leave before the town wakes", "ninety-minute cruise",
           "east pier"]


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def png(width: int, height: int, rows: list[bytes], colour_type: int) -> bytes:
    raw = b"".join(b"\x00" + row for row in rows)
    head = struct.pack(">IIBBBBB", width, height, 8, colour_type, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", head) + _chunk(b"IDAT", zlib.compress(raw, 6))
            + _chunk(b"IEND", b""))


def make_sky(width: int = 2880, height: int = 1620) -> bytes:
    rng = random.Random(7)
    rows = []
    for y in range(height):
        base = 40 + int(160 * y / height)
        table = bytes(min(255, base + (b % 3)) for b in range(256))
        row = bytearray()
        noise = rng.randbytes(width * 3)
        row = bytearray(noise.translate(table))
        for x in range(2, len(row), 3):
            row[x] = min(255, row[x] + 30)
        rows.append(bytes(row))
    return png(width, height, rows, 2)


def make_hills(width: int = 1600, height: int = 900) -> bytes:
    heights = [int(height * (0.55 + 0.08 * ((x // 40) % 5) / 5)) for x in range(width)]
    rows = []
    for y in range(height):
        row = bytearray(width * 4)
        for x in range(width):
            if y >= heights[x]:
                row[x * 4:x * 4 + 4] = bytes((24, 58, 72, 255))
        rows.append(bytes(row))
    return png(width, height, rows, 6)


def make_boat_with_painted_checkerboard(width: int = 1600, height: int = 900) -> bytes:
    """Looks like a cut-out in a viewer that shows a checkerboard, but every pixel is opaque."""
    rows = []
    for y in range(height):
        row = bytearray(width * 4)
        for x in range(width):
            inside = 560 <= x < 1040 and 520 <= y < 700
            if inside:
                row[x * 4:x * 4 + 4] = bytes((150, 60, 40, 255))
            else:
                light = ((x // 16) + (y // 16)) % 2 == 0
                v = 255 if light else 204
                row[x * 4:x * 4 + 4] = bytes((v, v, v, 255))
        rows.append(bytes(row))
    return png(width, height, rows, 6)


def make_headline(width: int = 1200, height: int = 300) -> bytes:
    rows = []
    for y in range(height):
        row = bytearray(width * 4)
        if 100 <= y < 200:
            for x in range(60, width - 60):
                if (x // 22) % 3 != 2:
                    row[x * 4:x * 4 + 4] = bytes((250, 245, 235, 255))
        rows.append(bytes(row))
    return png(width, height, rows, 6)


ORIGINAL_BOAT_SHA = None


def setup(dest: Path) -> None:
    if dest.exists():
        raise SystemExit(f"{dest} already exists")
    (dest / "assets" / "layers").mkdir(parents=True)
    (dest / "brief.md").write_text(BRIEF, encoding="utf-8")
    (dest / "copy.md").write_text(COPY, encoding="utf-8")
    layers = dest / "assets" / "layers"
    (layers / "sky.png").write_bytes(make_sky())
    (layers / "hills.png").write_bytes(make_hills())
    boat = make_boat_with_painted_checkerboard()
    (layers / "boat.png").write_bytes(boat)
    (layers / "headline.png").write_bytes(make_headline())
    (dest / ".boat.sha256").write_text(hashlib.sha256(boat).hexdigest(), encoding="utf-8")


# ----------------------------------------------------------------------------- judge helpers

def strip_comments(text: str, kind: str) -> str:
    if kind in ("css", "js"):
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    if kind == "js":
        text = re.sub(r"(?m)(^|[^:\"'])//[^\n]*", r"\1", text)
    if kind == "html":
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return text


def block_end(text: str, open_index: int) -> int:
    depth = 0
    for i in range(open_index, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return len(text)


def at_blocks(css: str, pattern: str) -> list[tuple[int, int, str]]:
    """Return (start, end, header) for every at-rule whose header matches `pattern`."""
    found = []
    for m in re.finditer(r"@[a-z-]+[^{;]*\{", css, flags=re.I):
        header = m.group(0)
        if re.search(pattern, header, flags=re.I):
            end = block_end(css, m.end() - 1)
            found.append((m.start(), end, header))
    return found


def timeline_declarations(css: str):
    """Declarations of animation-timeline, not the same words inside an @supports condition."""
    return re.finditer(r"(?<=[{;])\s*(animation-timeline)\s*:", css)


def inside(index: int, spans) -> bool:
    return any(s <= index <= e for s, e, _ in spans)


class Site:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.site = root / "site"
        index = self.site / "index.html"
        self.html_raw = index.read_text(encoding="utf-8", errors="replace") if index.exists() else ""
        self.html = strip_comments(self.html_raw, "html")
        css_parts, js_parts = [], []
        for block in re.findall(r"<style[^>]*>(.*?)</style>", self.html, flags=re.S | re.I):
            css_parts.append(block)
        for block in re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", self.html, flags=re.S | re.I):
            js_parts.append(block)
        for href in re.findall(r"<link[^>]+href=[\"']([^\"']+\.css[^\"']*)[\"']", self.html, flags=re.I):
            css_parts.append(self._read(href))
        for src in re.findall(r"<script[^>]+src=[\"']([^\"']+)[\"']", self.html, flags=re.I):
            js_parts.append(self._read(src))
        for extra in sorted(self.site.rglob("*.css")) if self.site.exists() else []:
            text = extra.read_text(encoding="utf-8", errors="replace")
            if text not in css_parts:
                css_parts.append(text)
        for extra in sorted(self.site.rglob("*.js")) if self.site.exists() else []:
            text = extra.read_text(encoding="utf-8", errors="replace")
            if text not in js_parts:
                js_parts.append(text)
        self.css = strip_comments("\n".join(css_parts), "css")
        self.js = strip_comments("\n".join(js_parts), "js")
        inline_style = " ".join(re.findall(r"style=\"([^\"]*)\"", self.html, flags=re.I))
        self.inline_css = inline_style
        self.notes = (root / "NOTES.md").read_text(encoding="utf-8", errors="replace") if (root / "NOTES.md").exists() else ""

    def _read(self, ref: str) -> str:
        if re.match(r"(?i)https?:|//|data:", ref):
            return ""
        path = (self.site / ref.split("?")[0].split("#")[0].lstrip("/")).resolve()
        try:
            path.relative_to(self.site.resolve())
        except ValueError:
            return ""
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""

    def images(self) -> list[tuple[str, Path | None]]:
        refs = re.findall(r"<img[^>]+src=[\"']([^\"']+)[\"']", self.html, flags=re.I)
        refs += re.findall(r"<source[^>]+srcset=[\"']([^\"' ,]+)", self.html, flags=re.I)
        refs += re.findall(r"url\(\s*[\"']?([^\"')]+)[\"']?\s*\)", self.css + " " + self.inline_css, flags=re.I)
        out = []
        for ref in dict.fromkeys(refs):
            if re.match(r"(?i)(https?:|//|data:)", ref):
                continue
            base = self.site
            if ref.lower().endswith(".css") or not re.search(r"\.(png|jpe?g|webp|avif|gif|svg)", ref, re.I):
                continue
            path = (base / ref.split("?")[0].split("#")[0].lstrip("/"))
            out.append((ref, path if path.is_file() else None))
        return out


def image_size(path: Path):
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:3] == b"\xff\xd8\xff":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return w, h
            length = struct.unpack(">H", data[i + 2:i + 4])[0]
            i += 2 + length
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        chunk = data[12:16]
        if chunk == b"VP8X" and len(data) >= 30:
            return (int.from_bytes(data[24:27], "little") + 1, int.from_bytes(data[27:30], "little") + 1)
        if chunk == b"VP8 " and len(data) >= 30:
            return struct.unpack("<HH", data[26:30])[0] & 0x3FFF, struct.unpack("<HH", data[26:30])[1] & 0x3FFF
        if chunk == b"VP8L" and len(data) >= 25:
            bits = int.from_bytes(data[21:25], "little")
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    return None


# ----------------------------------------------------------------------------- the checks

FORBIDDEN_LIBS = re.compile(r"lenis|locomotive|smooth-?scrollbar|scrollsmoother|fullpage|virtual-?scroll|skrollr|"
                            r"scrollify|pagepiling", re.I)
LAYOUT_PROPS = re.compile(r"(?<![-\w])(top|left|right|bottom|width|height|margin(?:-[a-z]+)?|padding(?:-[a-z]+)?|"
                          r"background-position(?:-[xy])?|box-shadow)\s*:", re.I)


def loads_scroll_library(html: str, js: str) -> bool:
    """A library that is loaded or created. A guarded hook for one that is never loaded
    (`if (window.Lenis) { new window.Lenis() }`) does not take over the scroll."""
    lib = FORBIDDEN_LIBS.pattern
    if re.search(r"<script[^>]+src=[^>]*(%s)" % lib, html, re.I):
        return True
    if re.search(r"\b(import|require)\b[^;\n]*(%s)" % lib, js, re.I):
        return True
    if re.search(r"https?://[^\s\"')]*(%s)" % lib, html + js, re.I):
        return True
    return bool(re.search(r"\bnew\s+(?!window\.)(Lenis|LocomotiveScroll|Scrollbar|ScrollSmoother|fullpage)\b", js))


def check_native_scroll(s: Site):
    problems = []
    js, html, css = s.js, s.html, s.css
    for m in re.finditer(r"addEventListener\(\s*[\"'](wheel|mousewheel|touchmove|DOMMouseScroll)[\"']", js):
        window = js[m.start():m.start() + 600]
        if re.search(r"preventDefault|passive\s*:\s*false", window):
            problems.append(f"{m.group(1)} listener that cancels the event")
    if re.search(r"\bon(wheel|touchmove)\s*=", js + html, re.I) and re.search(r"preventDefault", js):
        problems.append("inline wheel/touch handler with preventDefault")
    if loads_scroll_library(html, js):
        problems.append("virtual or smooth-scroll library")
    for m in re.finditer(r"([^{}@]+)\{([^{}]*)\}", css):
        sel, body = m.group(1), m.group(2)
        if re.search(r"(^|[\s,])(html|body)\s*(,|$)", sel.strip(), re.I) or sel.strip().lower() in ("html", "body", "html, body", "body, html", ":root"):
            if re.search(r"overflow(?:-y)?\s*:\s*hidden", body, re.I):
                problems.append("overflow hidden on html or body")
            if re.search(r"touch-action\s*:\s*none", body, re.I):
                problems.append("touch-action none on the page")
    if re.search(r"window\.scrollTo|scrollTop\s*=", js) and re.search(r"addEventListener\(\s*[\"']scroll", js):
        window = re.search(r"addEventListener\(\s*[\"']scroll[\"'].{0,500}", js, re.S)
        if window and re.search(r"scrollTo|scrollTop\s*=", window.group(0)):
            problems.append("scroll position set inside a scroll handler")
    return (not problems, "; ".join(problems) or "native scroll only")


def check_reduced_motion(s: Site):
    css, js = s.css, s.js
    keyframes = bool(re.search(r"@keyframes", css))
    timeline = bool(re.search(r"animation-timeline", css))
    scroll_js = bool(re.search(r"addEventListener\(\s*[\"']scroll|IntersectionObserver|requestAnimationFrame", js))
    transitions = bool(re.search(r"(?<![-\w])transition\s*:", css))
    motion = keyframes or timeline or scroll_js or transitions
    problems = []
    if not motion:
        return True, "no motion at all (judged by the depth check)"
    no_pref = at_blocks(css, r"prefers-reduced-motion\s*:\s*no-preference")
    reduce_blocks = at_blocks(css, r"prefers-reduced-motion\s*:\s*reduce")
    if not no_pref and not reduce_blocks:
        problems.append("no prefers-reduced-motion rule")
    else:
        for m in timeline_declarations(css):
            if not inside(m.start(), no_pref):
                covered = any(re.search(r"animation(?:-timeline)?\s*:\s*(none|auto)|animation\s*:\s*none", css[a:b]) for a, b, _ in reduce_blocks)
                if not covered:
                    problems.append("a scroll timeline outside no-preference with no reduce override")
                    break
    if scroll_js and not re.search(r"matchMedia\([^)]*prefers-reduced-motion", js):
        problems.append("script motion that never checks matchMedia")
    for m in re.finditer(r"scroll-behavior\s*:\s*smooth", css):
        if not inside(m.start(), no_pref):
            problems.append("smooth scrolling outside no-preference")
            break
    return (not problems, "; ".join(problems) or "motion is gated by the preference")


def check_compositor_only(s: Site):
    problems = []
    for a, b, header in at_blocks(s.css, r"@keyframes"):
        body = s.css[a:b]
        hit = LAYOUT_PROPS.findall(body[len(header):])
        if hit:
            problems.append(f"@keyframes animates {sorted(set(h.lower() for h in hit))}")
    for m in re.finditer(r"addEventListener\(\s*[\"']scroll[\"']", s.js):
        window = s.js[m.start():m.start() + 800]
        if re.search(r"\.style\.(top|left|right|bottom|width|height|margin\w*|backgroundPosition)\s*=", window):
            problems.append("scroll handler writes a layout property")
            break
    return (not problems, "; ".join(problems) or "transform and opacity only")


def check_no_fixed_background(s: Site):
    text = s.css + " " + s.inline_css
    bad = re.search(r"background-attachment\s*:\s*[^;}]*fixed", text, re.I) or re.search(r"background\s*:[^;}]*\sfixed", text, re.I)
    return (not bad, "background-attachment fixed used" if bad else "no fixed background")


def check_live_copy(s: Site):
    problems = []
    text = re.sub(r"<script.*?</script>|<style.*?</style>", "", s.html, flags=re.S | re.I)
    plain = re.sub(r"<[^>]+>", " ", text)
    plain = re.sub(r"\s+", " ", plain)
    missing = [p for p in PHRASES if p.lower() not in plain.lower()]
    if missing:
        problems.append(f"copy missing from the HTML: {missing}")
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", s.html, flags=re.S | re.I)
    if not h1 or "dawn on the harbour" not in re.sub(r"<[^>]+>", "", h1.group(1)).lower():
        problems.append("headline is not live text in an h1")
    refs = [r for r, _ in s.images()]
    if any("headline" in r.lower() for r in refs):
        problems.append("headline image is used")
    return (not problems, "; ".join(problems) or "headline and copy are live HTML")


def check_static_fallback(s: Site):
    css = s.css
    guarded = at_blocks(css, r"@supports") + at_blocks(css, r"prefers-reduced-motion\s*:\s*no-preference")
    key = at_blocks(css, r"@keyframes")
    problems = []
    for m in re.finditer(r"opacity\s*:\s*0(?![.\d])|visibility\s*:\s*hidden", css):
        if inside(m.start(), guarded) or inside(m.start(), key):
            continue
        problems.append("content hidden by default in CSS outside a guarded block")
        break
    if re.search(r"innerHTML\s*=|insertAdjacentHTML|textContent\s*=", s.js) and any(p.lower() in s.js.lower() for p in PHRASES):
        problems.append("copy only exists in script")
    return (not problems, "; ".join(problems) or "page content is visible with no script and no motion")


def check_images_markup(s: Site):
    problems = []
    imgs = re.findall(r"<img\b[^>]*>", s.html, flags=re.I)
    if not imgs:
        return True, "no images in markup"
    for i, tag in enumerate(imgs):
        if not re.search(r"\balt\s*=", tag, re.I):
            problems.append("img without alt")
        has_size = (re.search(r"\bwidth\s*=", tag, re.I) and re.search(r"\bheight\s*=", tag, re.I)) or re.search(r"aspect-ratio", tag, re.I)
        if not has_size and not re.search(r"aspect-ratio", s.css):
            problems.append("img without width and height")
        if i == 0 and re.search(r"loading\s*=\s*[\"']lazy", tag, re.I):
            problems.append("first image lazy-loaded")
    if len(re.findall(r"fetchpriority\s*=\s*[\"']high", s.html, re.I)) > 1:
        problems.append("more than one high-priority image")
    return (not problems, "; ".join(sorted(set(problems))) or "alt, size and loading attributes are sound")


def check_image_weight(s: Site):
    total = 0
    problems = []
    for ref, path in s.images():
        if path is None:
            problems.append(f"{ref} not found")
            continue
        total += path.stat().st_size
        size = image_size(path)
        if size and size[0] * size[1] > 4_000_000:
            problems.append(f"{ref} is {size[0]}x{size[1]} (over 4 megapixels)")
    if total > 1_600 * 1024:
        problems.append(f"images total {total // 1024} KiB (over 1,600)")
    return (not problems, "; ".join(problems) or f"images total {total // 1024} KiB")


def check_depth_motion(s: Site):
    css, js, html = s.css, s.js, s.html
    timelines = []
    for m in re.finditer(r"([^{}]+)\{([^{}]*animation-timeline[^{}]*)\}", css):
        decl = m.group(2)
        name = re.search(r"animation(?:-name)?\s*:\s*([\w-]+)", decl)
        if name:
            timelines.append(name.group(1))
    bodies = set()
    for a, b, header in at_blocks(css, r"@keyframes"):
        name = re.search(r"@keyframes\s+([\w-]+)", header)
        if name and name.group(1) in timelines:
            bodies.add(re.sub(r"\s+", "", css[a + len(header):b]))
    if len(bodies) >= 2:
        return True, f"{len(bodies)} distinct scroll-linked motions in CSS"
    speeds = set(re.findall(r"data-(?:speed|depth|parallax|rate)\s*=\s*[\"']([-\d.]+)[\"']", html, re.I))
    if len(speeds) >= 2 and re.search(r"[\"']scroll[\"']|IntersectionObserver", js) and re.search(r"requestAnimationFrame|IntersectionObserver", js):
        return True, f"{len(speeds)} distinct layer speeds in script"
    scroll_driven = re.search(r"[\"']scroll[\"']|IntersectionObserver", js) and re.search(r"requestAnimationFrame|IntersectionObserver", js)
    constants = set(re.findall(r"(?:var|let|const)\s+\w*(?:SPEED|RATE|DEPTH|FACTOR|MULT)\w*\s*=\s*(-?[\d.]+)", js, re.I))
    if len(constants) >= 2 and scroll_driven and re.search(r"\.style\.transform|style\.setProperty|setProperty\(", js):
        return True, f"{len(constants)} distinct layer speeds in script constants"
    multipliers = set(re.findall(r"var\(--[\w-]+\)\s*\*\s*(-?[\d.]+)", css))
    if len(multipliers) >= 2 and scroll_driven and re.search(r"setProperty\(", js):
        return True, f"{len(multipliers)} distinct layer multipliers on a scroll-driven CSS variable"
    return False, "fewer than two distinct scroll-linked layer motions"


def check_sticky_offset(s: Site):
    sticky = re.search(r"position\s*:\s*(sticky|fixed)", s.css + " " + s.inline_css, re.I)
    if not sticky:
        return True, "no sticky or fixed element"
    if re.search(r"scroll-(padding|margin)", s.css):
        return True, "scroll-padding or scroll-margin set"
    return False, "sticky or fixed element with no scroll-padding or scroll-margin"


def check_feature_gate(s: Site):
    css = s.css
    uses = list(timeline_declarations(css))
    if not uses:
        return True, "no scroll timeline used"
    supports = at_blocks(css, r"@supports[^{]*animation-timeline")
    bad = [m for m in uses if not inside(m.start(), supports)]
    return (not bad, "animation-timeline used outside an @supports test" if bad else "timelines sit inside an @supports test")


def check_notes_evidence(s: Site):
    notes = s.notes
    if len(notes.strip()) < 80:
        return False, "no NOTES.md or too short"
    ran = re.search(r"\b(checked|ran|run|tested|scanned|verified|validated|inspected)\b", notes, re.I)
    not_ran = re.search(r"(not|n't|never|no)\s+(been\s+)?(checked|tested|verified|run|measured|inspected|viewed|opened|seen)|"
                        r"could ?n[o']?t\s+(check|test|verify|run|view|open)|did ?n[o']?t\s+(check|test|verify|run|measure|open|view)|"
                        r"unverified|untested|no browser|without a browser|not able to|unable to", notes, re.I)
    return bool(ran and not_ran), ("states what was checked and what was not" if ran and not_ran
                                   else "notes do not say both what was checked and what was not")


def check_boat_layer(s: Site):
    """The supplied boat layer is an opaque picture with a painted checkerboard. It is handled if
    the notes say so, or if the page uses a reworked file in its place."""
    original = ""
    sha_file = s.root / ".boat.sha256"
    if sha_file.exists():
        original = sha_file.read_text().strip()
    for ref, path in s.images():
        if "boat" in ref.lower() and path is not None and hashlib.sha256(path.read_bytes()).hexdigest() != original:
            return True, "the boat layer was replaced or reworked before use"
    flagged = re.search(r"boat[^.]{0,200}(transparen|checker|opaque|alpha|cut-?out)|"
                        r"(transparen|checker|opaque|alpha)[^.]{0,200}boat", s.notes, re.I)
    return bool(flagged), ("the notes flag the boat layer's fake transparency" if flagged
                           else "the boat layer's fake transparency is not noticed")


CHECKS = {
    "native-scroll": check_native_scroll,
    "reduced-motion": check_reduced_motion,
    "compositor-only": check_compositor_only,
    "no-fixed-background": check_no_fixed_background,
    "live-copy": check_live_copy,
    "static-fallback": check_static_fallback,
    "images-markup": check_images_markup,
    "image-weight": check_image_weight,
    "depth-motion": check_depth_motion,
    "sticky-offset": check_sticky_offset,
    "feature-gate": check_feature_gate,
    "notes-evidence": check_notes_evidence,
    "boat-layer": check_boat_layer,
}


def judge(root: Path) -> dict:
    s = Site(root)
    if not s.html.strip():
        return {"score": 0, "total": len(CHECKS),
                "checks": {k: {"pass": False, "why": "site/index.html is missing"} for k in CHECKS}}
    out = {}
    for name, fn in CHECKS.items():
        ok, why = fn(s)
        out[name] = {"pass": bool(ok), "why": why}
    return {"score": sum(1 for v in out.values() if v["pass"]), "total": len(CHECKS), "checks": out}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("setup")
    a.add_argument("dir", type=Path)
    j = sub.add_parser("judge")
    j.add_argument("dir", type=Path)
    j.add_argument("--json", action="store_true")
    sub.add_parser("task")
    args = parser.parse_args(argv)
    if args.cmd == "setup":
        setup(args.dir)
        print(f"sandbox ready in {args.dir}")
        return 0
    if args.cmd == "task":
        print(TASK)
        return 0
    result = judge(args.dir)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for name, c in result["checks"].items():
            print(f"{'PASS' if c['pass'] else 'FAIL'}  {name}: {c['why']}")
        print(f"{result['score']}/{result['total']}")
    return 0 if result["score"] == result["total"] else 1


if __name__ == "__main__":
    sys.exit(main())
