#!/usr/bin/env python3
"""Screen a video for general flashes above the WCAG 2.3.1 threshold.

Given a video file, ffmpeg (if installed) decodes it to small RGB frames at a
sampled frame rate. For each frame the script computes the average relative
luminance (sRGB, as WCAG defines it), finds opposing luminance changes of at
least 0.10 where the darker frame of the pair is below 0.80, pairs them into
flashes, and reports any one-second window with more than three flashes.

Alternatively, --luminance reads a JSON list of per-frame values (0.0 to 1.0)
measured by another tool, with --fps giving their frame rate.

Limits (say these in the report):
  * whole-frame average only. WCAG measures flashing area against a quarter of
    a 10-degree visual field; a small flashing region can be diluted below the
    threshold here, and a large slow fade is not a flash at all. A pass is a
    screening result, not conformance.
  * the red flash threshold is NOT checked.
  * sampling below the video's frame rate can miss flashes; use --fps at or
    above the source rate.

Exit codes: 0 no window above three flashes, 1 at least one window above,
2 usage error, unreadable input, or ffmpeg missing. Standard library only.

  python3 flash_check.py intro.mp4
  python3 flash_check.py --luminance values.json --fps 30 --json
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

CHANGE = 0.10        # minimum opposing change, as a share of max relative luminance (1.0)
DARK_LIMIT = 0.80    # the darker frame of a transition must be below this
MAX_FLASHES = 3      # more than this many in any one-second window fails
FRAME_W, FRAME_H = 64, 36
EPSILON = 1e-9      # tolerate float rounding at the exact 0.10 boundary

MANUAL_FALLBACK = """\
ffmpeg is not installed, so the video cannot be decoded here.
Manual fallback for WCAG 2.3.1:
  1. Play the content and step through any part that blinks, strobes or cuts
     rapidly between light and dark (most players step frame by frame).
  2. Count light-dark-light (or dark-light-dark) cycles in any one second.
     More than three cycles in a second fails, unless the flashing area is
     small or the change is too slight to be a general flash.
  3. Treat saturated red flashing as failing unless a tool that measures the
     red flash threshold says otherwise; this script does not check it.
  4. Or install ffmpeg, or measure frame luminance with another tool and pass
     the values with --luminance <file.json> --fps <rate>.
Record the check as manual in the report."""


def _linear(code: int) -> float:
    c = code / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


LINEAR = [_linear(code) for code in range(256)]


def frame_luminance(rgb: bytes) -> float:
    """Average relative luminance of packed 8-bit RGB pixels."""
    pixels = len(rgb) // 3
    if pixels == 0:
        return 0.0
    r = sum(LINEAR[v] for v in rgb[0::3])
    g = sum(LINEAR[v] for v in rgb[1::3])
    b = sum(LINEAR[v] for v in rgb[2::3])
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / pixels


def transitions(values: list[float], change: float = CHANGE, dark_limit: float = DARK_LIMIT) -> list[dict]:
    """Return the qualifying luminance transitions in a series.

    The series is reduced to alternating extremes: a new extreme is confirmed
    only when the signal moves at least `change` back from the running one, so
    noise smaller than `change` never counts. Each move between consecutive
    extremes is a transition; it qualifies when the move is at least `change`
    and the darker end is below `dark_limit`. The frame index of a transition is
    the first frame where it reached its far extreme.
    """
    if len(values) < 2:
        return []
    change -= EPSILON
    # Until the first move of at least `change`, track the lowest and highest
    # frames seen so the first transition starts from the true extreme.
    low = high = (0, values[0])
    extremes: list[tuple[int, float]] = []
    direction = 0  # +1 rising, -1 falling, 0 not yet known
    for index in range(1, len(values)):
        value = values[index]
        if direction == 0:
            if value < low[1]:
                low = (index, value)
            if value > high[1]:
                high = (index, value)
            if value - low[1] >= change:
                extremes, direction = [low, (index, value)], 1
            elif high[1] - value >= change:
                extremes, direction = [high, (index, value)], -1
            continue
        last_value = extremes[-1][1]
        if (direction > 0 and value > last_value) or (direction < 0 and value < last_value):
            extremes[-1] = (index, value)  # still moving the same way: extend the extreme
        elif value == last_value:
            continue  # a plateau keeps the frame where the extreme was first reached
        elif abs(value - last_value) >= change:
            direction = -direction
            extremes.append((index, value))
    result = []
    for (i0, v0), (i1, v1) in zip(extremes, extremes[1:]):
        if abs(v1 - v0) >= change and min(v0, v1) < dark_limit:
            result.append({"frame": i1, "direction": "up" if v1 > v0 else "down",
                           "from": round(v0, 4), "to": round(v1, 4)})
    return result


def count_flashes(window: list[dict]) -> int:
    """Pair opposing transitions in order; each pair is one flash."""
    flashes, pending = 0, None
    for item in window:
        if pending is None:
            pending = item["direction"]
        elif item["direction"] != pending:
            flashes += 1
            pending = None
        # a same-direction transition replaces nothing: keep waiting for an opposite one
    return flashes


def analyse(values: list[float], fps: float, max_flashes: int = MAX_FLASHES) -> dict:
    """Analyse a per-frame luminance series sampled at `fps` frames per second."""
    if fps <= 0:
        raise ValueError("fps must be positive")
    found = transitions(values)
    frames_per_window = fps  # a window covers frames [start, start + fps)
    worst, worst_start = 0, None
    failing: list[float] = []
    for i, first in enumerate(found):
        start = first["frame"]
        window = [t for t in found[i:] if t["frame"] < start + frames_per_window]
        flashes = count_flashes(window)
        if flashes > worst:
            worst, worst_start = flashes, start
        if flashes > max_flashes:
            failing.append(round(start / fps, 3))
    return {
        "frames": len(values),
        "fps": fps,
        "duration_seconds": round(len(values) / fps, 3),
        "transitions": len(found),
        "max_flashes_in_one_second": worst,
        "worst_window_start_seconds": None if worst_start is None else round(worst_start / fps, 3),
        "failing_window_starts_seconds": failing,
        "exceeds_general_flash_threshold": worst > max_flashes,
        "red_flash_checked": False,
        "method": "whole-frame average relative luminance",
    }


def luminance_from_video(video: Path, fps: float, ffmpeg: str) -> list[float]:
    command = [
        ffmpeg, "-v", "error", "-nostdin", "-i", str(video),
        "-vf", f"fps={fps},scale={FRAME_W}:{FRAME_H}",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    frame_size = FRAME_W * FRAME_H * 3
    values: list[float] = []
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        assert proc.stdout is not None and proc.stderr is not None
        while True:
            chunk = proc.stdout.read(frame_size)
            if len(chunk) < frame_size:
                break
            values.append(frame_luminance(chunk))
        error = proc.stderr.read().decode("utf-8", "replace").strip()
        code = proc.wait()
    if code != 0:
        raise RuntimeError(f"ffmpeg failed (exit {code}): {error[:500]}")
    return values


def load_luminance(path: Path) -> list[float]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("luminance")
    if not isinstance(data, list) or not all(isinstance(v, (int, float)) for v in data):
        raise ValueError("expected a JSON list of numbers, or an object with a 'luminance' list")
    if any(v < 0 or v > 1 for v in data):
        raise ValueError("luminance values must be between 0.0 and 1.0")
    return [float(v) for v in data]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Screen a video for more than three general flashes in any one second (WCAG 2.3.1). "
                    "Does not check the red flash threshold.")
    parser.add_argument("video", nargs="?", type=Path, help="video file to decode with ffmpeg")
    parser.add_argument("--luminance", type=Path, help="JSON list of per-frame relative luminance values instead of a video")
    parser.add_argument("--fps", type=float, default=60.0,
                        help="frames per second to sample, or the rate of --luminance values (default 60)")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)

    if (args.video is None) == (args.luminance is None):
        print("flash_check: give either a video file or --luminance <file.json>", file=sys.stderr)
        return 2
    if args.fps <= 0:
        print("flash_check: --fps must be positive", file=sys.stderr)
        return 2
    try:
        if args.luminance is not None:
            values = load_luminance(args.luminance)
        else:
            if not args.video.is_file():
                print(f"flash_check: no such file: {args.video}", file=sys.stderr)
                return 2
            ffmpeg = shutil.which("ffmpeg")
            if ffmpeg is None:
                print(MANUAL_FALLBACK, file=sys.stderr)
                return 2
            values = luminance_from_video(args.video, args.fps, ffmpeg)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"flash_check: {exc}", file=sys.stderr)
        return 2
    if not values:
        print("flash_check: no frames were read", file=sys.stderr)
        return 2

    result = analyse(values, args.fps)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        verdict = "FAIL" if result["exceeds_general_flash_threshold"] else "PASS (screening only)"
        print(f"{verdict}: up to {result['max_flashes_in_one_second']} general flashes in one second "
              f"over {result['duration_seconds']} s ({result['frames']} frames at {args.fps:g} fps)")
        if result["failing_window_starts_seconds"]:
            starts = ", ".join(f"{s:g}s" for s in result["failing_window_starts_seconds"][:10])
            print(f"Windows above three flashes start at: {starts}")
        print("Not checked: red flash threshold; flashing area (whole-frame average only).")
    return 1 if result["exceeds_general_flash_threshold"] else 0


if __name__ == "__main__":
    sys.exit(main())
