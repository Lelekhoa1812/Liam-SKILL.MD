#!/usr/bin/env python3
"""Check WCAG contrast ratios of chart colours against a background.

Standard library only (Python 3.8+). Uses the WCAG 2.x relative luminance and
contrast ratio formulas referenced by SC 1.4.3 (text) and SC 1.4.11 (non-text).

Usage:
  contrast_check.py [--background HEX] [--text | --large | --min RATIO] COLOUR [COLOUR ...]
  contrast_check.py --self-test

Thresholds:
  default  3.0:1  graphical objects and UI parts (chart marks, lines, legend
                  swatches, focus rings) under WCAG 2.2 SC 1.4.11
  --text   4.5:1  text such as axis labels, data labels and tooltip text
                  under SC 1.4.3 (normal text)
  --large  3.0:1  large text: at least 18 pt (24 px) regular or 14 pt (about
                  18.7 px) bold, such as a chart title or a big stat number,
                  under SC 1.4.3. Axis labels and tooltips are not large text.
  --min R  custom threshold

The comparison uses the unrounded ratio, so 2.999:1 fails a 3:1 threshold.

Exit status: 0 all colours pass, 1 at least one colour is below threshold,
2 bad input.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from typing import Tuple

RGB = Tuple[int, int, int]

HEX_RE = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def parse_hex(value: str) -> RGB:
    """Parse #RGB or #RRGGBB (the leading # is optional)."""
    match = HEX_RE.match(value.strip())
    if not match:
        raise ValueError(f"not a hex colour: {value!r}")
    digits = match.group(1)
    if len(digits) == 3:
        digits = "".join(ch * 2 for ch in digits)
    return tuple(int(digits[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _linearise(channel_8bit: int) -> float:
    c = channel_8bit / 255.0
    if c <= 0.03928:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: RGB) -> float:
    r, g, b = (_linearise(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(first: RGB, second: RGB) -> float:
    """Return the WCAG contrast ratio, from 1.0 (identical) to 21.0 (black on white)."""
    l1, l2 = relative_luminance(first), relative_luminance(second)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def display_ratio(ratio: float, threshold: float) -> str:
    """Format a ratio for printing so the printed number never contradicts PASS or FAIL.

    The comparison uses the unrounded ratio. The printed value is truncated (never
    rounded up), and gets one more decimal place whenever two decimals would make it
    look on the wrong side of the threshold. So 2.99984 prints as 2.99, not 3.00.
    """
    for places in (2, 3, 4):
        scale = 10 ** places
        shown = math.floor(ratio * scale) / scale
        if (shown >= threshold) == (ratio >= threshold):
            return f"{shown:.{places}f}"
    return f"{ratio:.6f}"


def self_test() -> int:
    checks = [
        ("black on white", contrast_ratio((0, 0, 0), (255, 255, 255)), 21.0, 21.0),
        ("white on white", contrast_ratio((255, 255, 255), (255, 255, 255)), 1.0, 1.0),
        # #767676 is the commonly cited lightest grey that reaches 4.5:1 on white.
        ("#767676 on white", contrast_ratio(parse_hex("#767676"), (255, 255, 255)), 4.5, 4.6),
        # Just below 3:1 must not be shown as 3.00 (it fails the 3:1 threshold).
        ("#52A390 on white", contrast_ratio(parse_hex("#52A390"), (255, 255, 255)), 2.995, 2.9999),
    ]
    display_checks = [
        (display_ratio(2.99984, 3.0), "2.99"),
        (display_ratio(3.0, 3.0), "3.00"),
        (display_ratio(4.4999, 4.5), "4.49"),
        (display_ratio(3.0051, 3.005), "3.005"),
        (display_ratio(21.0, 3.0), "21.00"),
    ]
    for shown, expected in display_checks:
        failed_display = shown != expected
        print(f"{'FAIL' if failed_display else 'PASS'}  display {shown:<8} expected {expected}")
    failed = sum(1 for shown, expected in display_checks if shown != expected)
    for name, value, low, high in checks:
        ok = low <= value <= high
        failed += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'}  {name:<18} {value:9.5f}  expected {low}..{high}")
    print("self-test passed" if not failed else f"self-test: {failed} check(s) failed")
    return 0 if not failed else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check chart colours against a background (WCAG contrast).")
    parser.add_argument("colours", nargs="*", help="hex colours to check, e.g. #1B6CA8")
    parser.add_argument("--background", default="#FFFFFF", help="background hex colour (default #FFFFFF)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--text", action="store_true", help="use the 4.5:1 text threshold")
    group.add_argument("--large", action="store_true", help="use the 3:1 large-text threshold (18 pt regular or 14 pt bold and up)")
    group.add_argument("--min", type=float, dest="minimum", help="custom threshold, e.g. 3.0")
    parser.add_argument("--self-test", action="store_true", help="run built-in checks and exit")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.colours:
        parser.error("give at least one colour, or use --self-test")

    if args.minimum is not None:
        threshold = args.minimum
    else:
        threshold = 4.5 if args.text else 3.0  # --large and the default are both 3:1

    try:
        background = parse_hex(args.background)
        colours = [(text, parse_hex(text)) for text in args.colours]
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    kind = "text" if args.text else "large text" if args.large else "custom" if args.minimum is not None else "graphics"
    print(f"background {args.background.upper()}  threshold {threshold:g}:1 ({kind})")
    failed = 0
    for label, rgb in colours:
        ratio = contrast_ratio(rgb, background)
        ok = ratio >= threshold
        failed += 0 if ok else 1
        shown = display_ratio(ratio, threshold)
        print(f"{label.upper():<10} {shown:>6}:1  {'PASS' if ok else 'FAIL'}")
    print(f"{failed} of {len(colours)} below {threshold:g}:1")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
