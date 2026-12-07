#!/usr/bin/env python3
"""Render an A4 HTML page set to PDF with headless Chrome, run the production checks, rasterise for review.

Usage (from the skill folder, or give the full path to this file):
  python3 build/render.py <page.html> [--out DIR] [--pages N] [--fonts "Font Name"] [--dpi 80] [-v]

Checks (any FAIL gives exit code 1):
  svg viewBox   no inline SVG wider than the content width in pt (1 unit = 1 pt)
  pages         page count (and --pages if given), every page A4 portrait
  fonts         every font face embedded; with --fonts, each named family present and no fallback family
  min text      no text run under the floor (8 pt), on any page
  footer zone   lowest body text on each page sits above the footer zone
  margins       no text, shape or image past the side margins (shapes and images that reach the page edge count as bleed)

Outputs in --out (default: a render/ folder beside the HTML): <name>.pdf, pNN.png per page, contact.png.

Requirements:
  * Google Chrome. Set CHROME=/path/to/chrome if it is not in a standard location.
  * PyMuPDF for the checks and PNGs: pip install pymupdf
    (the checks need a PDF parser; the script does not download anything itself)
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

MM = 72 / 25.4
A4 = (595.28, 841.89)


def find_chrome():
    """Return a Chrome/Chromium executable path, or exit with a clear message."""
    if os.environ.get("CHROME"):
        if os.path.exists(os.environ["CHROME"]):
            return os.environ["CHROME"]
        sys.exit(f"CHROME is set to '{os.environ['CHROME']}' but that file does not exist.")
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"):
        p = shutil.which(n)
        if p:
            return p
    sys.exit("Google Chrome not found. Install Chrome, or set CHROME=/path/to/chrome and run again.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", help="the page set to render")
    ap.add_argument("--out", help="output folder (default: render/ beside the HTML)")
    ap.add_argument("--pages", type=int, help="expected page count")
    ap.add_argument("--fonts", help="comma list of font families that must be used (default: only check embedding)")
    ap.add_argument("--min-pt", type=float, default=8.0, help="smallest allowed text run in pt (default 8)")
    ap.add_argument("--margin-mm", type=float, default=18.0, help="side margin in mm (default 18)")
    ap.add_argument("--footer-mm", type=float, default=14.0, help="footer zone height from the page bottom, in mm")
    ap.add_argument("--footer-pattern", default=r"Page \d+ of \d+|^Prepared ", help="regex for footer text runs")
    ap.add_argument("--dpi", type=int, default=80, help="resolution of the page PNGs")
    ap.add_argument("--no-png", action="store_true", help="skip PNG and contact sheet output")
    ap.add_argument("-v", "--verbose", action="store_true", help="per-page detail")
    a = ap.parse_args()

    try:
        import pymupdf
    except ImportError:
        sys.exit("PyMuPDF is not installed. Run: pip install pymupdf   (needed for the checks and PNGs)")

    html = Path(a.html).resolve()
    if not html.is_file():
        sys.exit(f"HTML file not found: {html}")
    out = Path(a.out).resolve() if a.out else html.parent / "render"
    out.mkdir(parents=True, exist_ok=True)
    pdf = out / (html.stem + ".pdf")
    src = html.read_text(encoding="utf-8")
    results = []

    def report(ok, name, msg):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {name:<12} {msg}")

    # 1. Static lint: SVG viewBox width must not exceed the content width in pt
    content_pt = (210 - 2 * a.margin_mm) * MM
    widths = [float(m.split()[2]) for m in re.findall(r'<svg[^>]*viewBox="([^"]+)"', src)]
    wide = [w for w in widths if w > content_pt + 0.5]
    report(not wide, "svg viewBox", f"{len(widths)} diagrams, widest {max(widths) if widths else 0:.0f} (content width {content_pt:.0f} pt)"
           + (f"; too wide: {wide}" if wide else ""))

    # 2. Print with Chrome. Flags: local fonts and assets, time to load them, no Chrome header/footer.
    if pdf.exists():
        pdf.unlink()
    t0 = time.time()
    cmd = [find_chrome(), "--headless", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
           "--virtual-time-budget=8000", f"--print-to-pdf={pdf}", html.as_uri()]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    except subprocess.TimeoutExpired:
        sys.exit("Chrome did not finish within 180 s. Check the HTML for an endless script or a very large image.")
    if not pdf.exists():
        sys.exit("Chrome produced no PDF. Run the same command with the Chrome window visible to see the error.")
    print(f"render       {html.name} -> {pdf} ({time.time() - t0:.1f} s)")
    d = pymupdf.open(pdf)

    # 3. Pages
    sizes = {(round(p.rect.width), round(p.rect.height)) for p in d}
    ok = sizes == {(round(A4[0]), round(A4[1]))} and (a.pages is None or d.page_count == a.pages)
    report(ok, "pages", f"{d.page_count} pages" + (f" (expected {a.pages})" if a.pages else "") + f", sizes {sorted(sizes)}")

    # 4. Fonts: every face embedded; named families present when --fonts is given
    fonts = sorted({f[3] for p in d for f in p.get_fonts(full=True)})
    not_emb = sorted({f[3] for p in d for f in p.get_fonts(full=True) if f[1] in ("n/a", "")})
    expected = [x.strip() for x in a.fonts.split(",") if x.strip()] if a.fonts else []
    clean = lambda n: n.split("+")[-1]
    missing = [e for e in expected if not any(e.replace(" ", "").lower() in clean(f).replace("-", "").lower() for f in fonts)]
    stray = sorted({clean(f) for f in fonts if expected and not any(e.replace(" ", "").lower() in clean(f).replace("-", "").lower() for e in expected)})
    ok = not not_emb and not missing and not stray
    names = sorted({clean(f) for f in fonts})
    report(ok, "fonts", f"{len(names)} faces embedded: {', '.join(names) or 'none'}"
           + (f"; NOT embedded: {not_emb}" if not_emb else "") + (f"; missing {missing}" if missing else "")
           + (f"; fallback {stray}" if stray else ""))

    # 5-7. Text size, footer zone, margins
    fpat = re.compile(a.footer_pattern)
    small, low, over = [], [], []
    left_lim, tol = a.margin_mm * MM - 1, 1.5
    smallest = 99
    for i, p in enumerate(d):
        w, h = p.rect.width, p.rect.height
        right_lim = w - a.margin_mm * MM + tol
        zone = h - a.footer_mm * MM
        lowest, lowest_t = 0, ""
        for b in p.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    t = sp["text"].strip()
                    if not t:
                        continue
                    smallest = min(smallest, sp["size"])
                    if sp["size"] < a.min_pt - 0.05:
                        small.append(f"p{i+1} {sp['size']:.1f}pt '{t[:24]}'")
                    x0, y0, x1, y1 = sp["bbox"]
                    if x1 > right_lim or x0 < left_lim - tol:
                        over.append(f"p{i+1} text '{t[:24]}' x {x0:.0f}-{x1:.0f}")
                    if not fpat.search(t) and y1 > lowest:
                        lowest, lowest_t = y1, t[:24]
        if lowest > zone:
            low.append(f"p{i+1} '{lowest_t}' at {lowest:.0f} (zone {zone:.0f})")
        if a.verbose:
            print(f"      p{i+1:02d} lowest body text {lowest:.0f} pt, footer zone from {zone:.0f}")
        for dr in p.get_drawings():
            r = dr["rect"]
            if r.width <= 0 and r.height <= 0:
                continue
            if r.x0 <= 1 or r.x1 >= w - 1:  # reaches the page edge: deliberate bleed (cover, masthead, glow)
                continue
            if (r.x1 > right_lim or (r.x0 < left_lim - tol and r.x1 > 1)):
                over.append(f"p{i+1} shape x {r.x0:.0f}-{r.x1:.0f} y {r.y0:.0f}")
        # Raster check of the margin strips: catches anything visible, including images and clipped glows.
        # Rows whose two page edges are both paper colour are checked; bleed rows (cover, masthead) are skipped.
        pix = p.get_pixmap(dpi=72, colorspace=pymupdf.csRGB)
        W, n, smp = pix.width, pix.n, pix.samples
        px = lambda x, y: smp[(y * W + x) * n:(y * W + x) * n + 3]
        white = lambda c: min(c) >= 250
        strips = list(range(2, int(left_lim) - 2)) + list(range(int(right_lim) + 1, W - 3))
        for y in range(pix.height):
            if not (white(px(1, y)) and white(px(W - 2, y))):
                continue
            hit = next((x for x in strips if min(px(x, y)) < 240), None)
            if hit is not None:
                over.append(f"p{i+1} ink in margin at x {hit} y {y}")
                break
    report(not small, "min text", f"smallest run {smallest:.1f} pt (floor {a.min_pt:g})" + (f"; under: {small[:8]}" if small else ""))
    report(not low, "footer zone", f"body text clear of the bottom {a.footer_mm:g} mm on every page" if not low else "; ".join(low[:8]))
    report(not over, "margins", f"nothing past the {a.margin_mm:g} mm side margins" if not over else "; ".join(over[:8]))

    # 8. Rasterise for visual review, plus a contact sheet
    if not a.no_png:
        for i, p in enumerate(d):
            p.get_pixmap(dpi=a.dpi).save(out / f"p{i+1:02d}.png")
        cols, tw = 5, 220
        th = tw * A4[1] / A4[0]
        rows = (d.page_count + cols - 1) // cols
        sheet = pymupdf.open()
        pg = sheet.new_page(width=cols * (tw + 10) + 10, height=rows * (th + 10) + 10)
        for i in range(d.page_count):
            r = pymupdf.Rect(10 + (i % cols) * (tw + 10), 10 + (i // cols) * (th + 10), 0, 0)
            r.x1, r.y1 = r.x0 + tw, r.y0 + th
            pg.draw_rect(r, color=(0.8, 0.8, 0.8), width=0.5)
            pg.show_pdf_page(r, d, i)
        pg.get_pixmap(dpi=100).save(out / "contact.png")
        print(f"images       {d.page_count} pages at {a.dpi} dpi + contact.png in {out}")

    print("RESULT", "PASS" if all(results) else "FAIL")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
