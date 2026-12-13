#!/usr/bin/env python3
"""Check the image layers of a parallax scene: real transparency, one canvas, weight, provenance.

Usage:
    python3 layer_check.py <file-or-folder> [<file-or-folder> ...]
        [--manifest assets.json] [--aspect 16:9] [--opaque NAME ...]
        [--max-mp 4] [--max-kb 200] [--max-total-kb 1000] [--max-total-mib 96]
        [--alpha-min 16] [--max-analyse-mp 12] [--strict] [--json]

An image model that is asked for a transparent layer often returns something else: a flat
background, a checkerboard painted into the pixels, a fringe of the key colour, or alpha
values of 1 to 5 that leave a ghost edge. A layer that looks right in a viewer on a white page
can fail in the browser. This script reads the real pixels of PNG files (standard library
only: struct and zlib) and reports what it finds, so the check does not depend on how the
layer looks.

What it checks, per layer:
- the file decodes, and its format can carry transparency (JPEG cannot);
- a layer meant to be see-through has an alpha channel, that channel is not all opaque, and
  it is not empty;
- trace alpha (values 1 to 5), a checkerboard under transparent pixels, a green or white
  fringe on edges (heuristics: they flag, a person decides);
- a foreground layer that covers the whole canvas was not really separated;
- decoded size (width x height x 4 bytes), file weight, and the sum over all layers;
across layers: one canvas size, and an optional aspect ratio; and, with --manifest, that each
generated layer records its model, date, prompt, licence, terms version, provenance state and
cost, that no licence reads non-commercial, and that no one removed a watermark.

A layer named like a background (bg, background, plate, sky) or listed with role "plate" is
expected to be opaque. Pass --opaque NAME to add others.

Exit codes: 0 no errors (and no warnings with --strict), 1 findings, 2 a path does not exist
or no image was found. Layers it could not analyse are reported as "incomplete", never as
"pass". Standard library only; no network access.
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif"}
PLATE_NAME = re.compile(r"(^|[^a-z])(bg|background|plate|sky|backdrop)([^a-z]|$)", re.I)
NON_COMMERCIAL = re.compile(r"non[- ]?commercial|cc[- ]by[- ]nc|research[- ]only|not for commercial", re.I)
REMOVED = re.compile(r"\b(remov|strip|scrub|crop(ped)? out|cleaned off)\w*", re.I)
MANIFEST_FIELDS = ("model", "date", "prompt", "licence", "terms_version", "provenance", "cost")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


class ImageError(Exception):
    """The file is not a readable image."""


class NotAnalysed(ImageError):
    """The file is a readable image this script does not analyse (reported as incomplete)."""


def finding(rule: str, severity: str, where: str, message: str) -> dict:
    return {"rule": rule, "severity": severity, "file": where, "message": message}


# --- format sniffing -------------------------------------------------------------------

def image_info(data: bytes) -> dict:
    """Return format, width, height and whether the format declares an alpha channel."""
    if data.startswith(PNG_SIGNATURE):
        if len(data) < 33 or data[12:16] != b"IHDR":
            raise ImageError("PNG has no IHDR chunk")
        width, height, depth, ctype, _comp, _filt, interlace = struct.unpack(">IIBBBBB", data[16:29])
        if width == 0 or height == 0 or ctype not in CHANNELS:
            raise ImageError("PNG header is invalid")
        return {"format": "png", "width": width, "height": height, "bit_depth": depth,
                "colour_type": ctype, "interlace": interlace, "alpha": ctype in (4, 6)}
    if data[:3] == b"\xff\xd8\xff":
        return {**jpeg_size(data), "format": "jpeg", "alpha": False}
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return {**webp_size(data), "format": "webp"}
    if data[:6] in (b"GIF87a", b"GIF89a"):
        width, height = struct.unpack("<HH", data[6:10])
        return {"format": "gif", "width": width, "height": height, "alpha": None}
    if data[4:8] == b"ftyp" and data[8:12] in (b"avif", b"avis"):
        return {**avif_size(data), "format": "avif", "alpha": None}
    raise ImageError("not a PNG, JPEG, WebP, GIF or AVIF file")


def jpeg_size(data: bytes) -> dict:
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = struct.unpack(">H", data[i + 2:i + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            return {"width": width, "height": height}
        i += 2 + length
    raise ImageError("JPEG has no frame header")


def webp_size(data: bytes) -> dict:
    chunk = data[12:16]
    if chunk == b"VP8X" and len(data) >= 30:
        flags = data[20]
        width = 1 + int.from_bytes(data[24:27], "little")
        height = 1 + int.from_bytes(data[27:30], "little")
        return {"width": width, "height": height, "alpha": bool(flags & 0x10)}
    if chunk == b"VP8L" and len(data) >= 25 and data[20] == 0x2F:
        bits = int.from_bytes(data[21:25], "little")
        return {"width": 1 + (bits & 0x3FFF), "height": 1 + ((bits >> 14) & 0x3FFF), "alpha": bool((bits >> 28) & 1)}
    if chunk == b"VP8 " and len(data) >= 30:
        width, height = struct.unpack("<HH", data[26:30])
        return {"width": width & 0x3FFF, "height": height & 0x3FFF, "alpha": False}
    raise ImageError("WebP header not recognised")


def avif_size(data: bytes) -> dict:
    index = data.find(b"ispe")
    if index < 0 or index + 16 > len(data):
        raise ImageError("AVIF has no ispe box")
    width, height = struct.unpack(">II", data[index + 8:index + 16])
    return {"width": width, "height": height}


# --- PNG pixels ------------------------------------------------------------------------

def png_chunks(data: bytes):
    pos = 8
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if len(body) < length:
            raise ImageError("PNG is truncated")
        yield kind, body
        pos += 12 + length
        if kind == b"IEND":
            return


def unfilter(raw: bytes, width: int, height: int, channels: int, depth: int):
    """Yield each scanline as bytes after reversing the PNG row filters."""
    bytes_per_pixel = max(1, channels * depth // 8)
    row_len = (width * channels * depth + 7) // 8
    stride = row_len + 1
    if len(raw) < stride * height:
        raise ImageError("PNG pixel data is shorter than its header says")
    previous = bytearray(row_len)
    for y in range(height):
        kind = raw[y * stride]
        row = bytearray(raw[y * stride + 1:(y + 1) * stride])
        if kind == 1:
            for i in range(bytes_per_pixel, row_len):
                row[i] = (row[i] + row[i - bytes_per_pixel]) & 255
        elif kind == 2:
            for i in range(row_len):
                row[i] = (row[i] + previous[i]) & 255
        elif kind == 3:
            for i in range(row_len):
                left = row[i - bytes_per_pixel] if i >= bytes_per_pixel else 0
                row[i] = (row[i] + ((left + previous[i]) >> 1)) & 255
        elif kind == 4:
            for i in range(row_len):
                a = row[i - bytes_per_pixel] if i >= bytes_per_pixel else 0
                b = previous[i]
                c = previous[i - bytes_per_pixel] if i >= bytes_per_pixel else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                predictor = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                row[i] = (row[i] + predictor) & 255
        elif kind != 0:
            raise ImageError(f"PNG uses an unknown row filter ({kind})")
        yield bytes(row)
        previous = row


def analyse_png(data: bytes, info: dict, alpha_min: int) -> dict:
    """Return alpha statistics, or raise ImageError when the file cannot be analysed here."""
    ctype, depth, width, height = info["colour_type"], info["bit_depth"], info["width"], info["height"]
    if info["interlace"]:
        raise NotAnalysed("interlaced PNG is not analysed; re-save it without interlacing")
    idat = b"".join(body for kind, body in png_chunks(data) if kind == b"IDAT")
    palette_alpha = None
    colour_key = False
    for kind, body in png_chunks(data):
        if kind == b"tRNS":
            if ctype == 3:
                palette_alpha = bytes(body) + b"\xff" * (256 - len(body))
            elif ctype in (0, 2):
                colour_key = True
    if ctype in (0, 2) and not colour_key:
        return {"channel": False}
    if colour_key:
        raise NotAnalysed("colour-key transparency is not analysed; save the layer as RGBA")
    if ctype == 3 and palette_alpha is None:
        return {"channel": False}
    if depth not in (8, 16) or (ctype == 3 and depth != 8):
        raise NotAnalysed(f"{depth}-bit colour type {ctype} is not analysed; save the layer as 8-bit RGBA")
    try:
        raw = zlib.decompress(idat)
    except zlib.error as exc:
        raise ImageError(f"PNG pixel data is corrupt ({exc})") from exc

    channels = CHANNELS[ctype]
    step = depth // 8
    pixel_bytes = channels * step
    histogram: Counter = Counter()
    left, right = width, -1
    top = bottom = None
    transparent_rgb: Counter = Counter()
    transparent_sampled = 0
    fringe_total = fringe_green = fringe_white = 0
    lowest = re.escape(bytes([alpha_min]))
    any_pattern = re.compile(b"[" + lowest + rb"-\xff]")
    low_run = re.compile(rb"[\x00-" + re.escape(bytes([alpha_min - 1])) + b"]+")
    edge_run = re.compile(b"[" + lowest + rb"-\xef]+") if alpha_min <= 0xEF else re.compile(rb"(?!)")

    for y, row in enumerate(unfilter(raw, width, height, channels, depth)):
        if ctype == 6:
            alpha = row[3 * step::pixel_bytes] if depth == 8 else row[6::8]
            rgb = (row[0::pixel_bytes], row[step::pixel_bytes], row[2 * step::pixel_bytes]) if depth == 8 else None
        elif ctype == 4:
            alpha = row[1::2] if depth == 8 else row[2::4]
            rgb = (row[0::2],) * 3 if depth == 8 else None
        else:
            alpha = row.translate(palette_alpha)
            rgb = None
        histogram.update(alpha)
        first = any_pattern.search(alpha)
        if first:
            last = len(alpha) - 1 - any_pattern.search(alpha[::-1]).start()
            left, right = min(left, first.start()), max(right, last)
            top = y if top is None else top
            bottom = y
        if rgb is not None and transparent_sampled < 20000:
            for run in low_run.finditer(alpha):
                for x in range(run.start(), run.end(), 3):
                    transparent_rgb[(rgb[0][x], rgb[1][x], rgb[2][x])] += 1
                    transparent_sampled += 1
        if rgb is not None:
            for run in edge_run.finditer(alpha):
                for x in range(run.start(), run.end()):
                    r, g, b = rgb[0][x], rgb[1][x], rgb[2][x]
                    fringe_total += 1
                    if g > r + 60 and g > b + 60:
                        fringe_green += 1
                    elif r > 240 and g > 240 and b > 240:
                        fringe_white += 1

    total = width * height
    empty = sum(count for value, count in histogram.items() if value < alpha_min)
    opaque = histogram.get(255, 0)
    trace = sum(histogram.get(value, 0) for value in range(1, 6))
    stats = {
        "channel": True,
        "min_alpha": min(histogram) if histogram else 0,
        "max_alpha": max(histogram) if histogram else 0,
        "empty_fraction": round(empty / total, 4),
        "opaque_fraction": round(opaque / total, 4),
        "trace_pixels": trace,
        "trace_fraction": round(trace / total, 6),
        "bbox": None if right < 0 else [left, top, right, bottom],
        "coverage": 0.0 if right < 0 else round(((right - left + 1) * (bottom - top + 1)) / total, 4),
        "checkerboard": looks_like_checkerboard(transparent_rgb, transparent_sampled),
        "fringe_pixels": fringe_total,
        "green_fringe": round(fringe_green / fringe_total, 4) if fringe_total else 0.0,
        "white_fringe": round(fringe_white / fringe_total, 4) if fringe_total else 0.0,
    }
    return stats


def looks_like_checkerboard(colours: Counter, sampled: int) -> bool:
    """Two or three neutral grey or white values dominate the pixels that are meant to be empty."""
    if sampled < 64:
        return False
    visible = {rgb: n for rgb, n in colours.items() if rgb != (0, 0, 0)}
    if sum(visible.values()) / sampled < 0.2 or len(visible) > 4:
        return False
    if any(max(rgb) - min(rgb) > 8 for rgb in visible):
        return False
    levels = sorted({rgb[0] for rgb in visible})
    return len(levels) >= 2 and levels[-1] - levels[0] >= 20


# --- checks ----------------------------------------------------------------------------

OPAQUE_ROLES = {"plate", "frame"}


def is_plate(path: Path, opaque_names: list[str], manifest_role: str | None) -> bool:
    """True when the file is meant to be opaque: a plate, a frame of an opaque sequence, or named as opaque."""
    if any(name.lower() in path.name.lower() for name in opaque_names):
        return True
    if manifest_role:
        return manifest_role.lower() in OPAQUE_ROLES
    return bool(PLATE_NAME.search(path.stem))


def check_layer(path: Path, args, plate: bool) -> tuple[dict, list[dict]]:
    where = str(path)
    out: list[dict] = []
    report: dict = {"file": where, "bytes": path.stat().st_size, "status": "pass", "plate": plate}
    try:
        data = path.read_bytes()
        info = image_info(data)
    except (OSError, ImageError) as exc:
        out.append(finding("LC001", "error", where, f"cannot read the image: {exc}"))
        report["status"] = "fail"
        return report, out
    report.update({key: info[key] for key in ("format", "width", "height")})
    megapixels = info["width"] * info["height"] / 1e6
    report["megapixels"] = round(megapixels, 2)
    report["decoded_mib"] = round(info["width"] * info["height"] * 4 / (1024 * 1024), 3)
    if megapixels > args.max_mp:
        out.append(finding("LC030", "warning", where,
                           f"{megapixels:.1f} megapixels decoded; {args.max_mp:g} or fewer keeps phone memory safe"))
    if report["bytes"] > args.max_kb * 1000:
        out.append(finding("LC031", "warning", where,
                           f"{report['bytes'] / 1000:.0f} KB; about {args.max_kb:g} KB per layer keeps a scene light on mobile"))
    if plate:
        return finish(report, out)
    if info["format"] == "jpeg":
        out.append(finding("LC010", "error", where, "JPEG cannot carry transparency; a see-through layer must be PNG, WebP or AVIF"))
        return finish(report, out)
    if info["format"] != "png":
        if info.get("alpha") is False:
            out.append(finding("LC010", "error", where, f"this {info['format']} file has no alpha channel"))
        else:
            out.append(finding("LC002", "warning", where,
                               f"alpha in {info['format']} is not analysed here; check it in the browser or convert a copy to PNG"))
            report["status"] = "incomplete"
        return finish(report, out)
    if megapixels > args.max_analyse_mp:
        out.append(finding("LC002", "warning", where,
                           f"{megapixels:.0f} megapixels is above --max-analyse-mp; analyse a downscaled copy"))
        report["status"] = "incomplete"
        return finish(report, out)
    try:
        stats = analyse_png(data, info, args.alpha_min)
    except NotAnalysed as exc:
        out.append(finding("LC002", "warning", where, str(exc)))
        report["status"] = "incomplete"
        return finish(report, out)
    except ImageError as exc:
        out.append(finding("LC001", "error", where, f"cannot read the image: {exc}"))
        return finish(report, out)
    report["alpha"] = stats
    if not stats["channel"]:
        out.append(finding("LC010", "error", where, "no alpha channel: the layer is fully opaque and will hide everything behind it"))
        return finish(report, out)
    if stats["bbox"] is None:
        out.append(finding("LC012", "error", where, f"every pixel is below alpha {args.alpha_min}: the layer is empty"))
        return finish(report, out)
    if stats["min_alpha"] == 255:
        out.append(finding("LC011", "error", where, "the alpha channel is all 255: nothing is transparent, so a background was painted"))
    if stats["coverage"] >= 0.97 and stats["empty_fraction"] < 0.02:
        out.append(finding("LC017", "warning", where, "the layer fills the whole canvas; a foreground or midground layer should leave room for the plane behind it"))
    if stats["trace_fraction"] > 0.0001:
        out.append(finding("LC013", "warning", where,
                           f"{stats['trace_pixels']} pixels have alpha 1 to 5, which leaves a faint ghost edge; zero them"))
    if stats["checkerboard"]:
        out.append(finding("LC014", "warning", where, "the pixels under transparency look like a painted checkerboard; remove it before compositing"))
    if stats["fringe_pixels"] >= 50 and stats["green_fringe"] > 0.02:
        out.append(finding("LC015", "warning", where, f"{stats['green_fringe']:.0%} of edge pixels are green; a key-colour fringe remained after cut-out"))
    if stats["fringe_pixels"] >= 50 and stats["white_fringe"] > 0.35:
        out.append(finding("LC016", "warning", where, f"{stats['white_fringe']:.0%} of edge pixels are near white; expect a bright halo on dark backgrounds"))
    return finish(report, out)


def finish(report: dict, out: list[dict]) -> tuple[dict, list[dict]]:
    if any(f["severity"] == "error" for f in out):
        report["status"] = "fail"
    return report, out


def check_set(reports: list[dict], args, out: list[dict]) -> None:
    sized = [r for r in reports if "width" in r]
    canvases = {(r["width"], r["height"]) for r in sized if not r["plate"] or args.plate_registers}
    if len(canvases) > 1:
        listing = ", ".join(f"{Path(r['file']).name} {r['width']}x{r['height']}" for r in sized)
        out.append(finding("LC020", "error", "set", f"layers do not share one canvas size ({listing}); they will not register"))
    if args.aspect:
        try:
            w, h = (float(part) for part in args.aspect.split(":"))
        except ValueError:
            w = h = 0.0
        for r in sized:
            if w > 0 and h > 0 and abs(r["width"] / r["height"] - w / h) > 0.01:
                out.append(finding("LC021", "warning", r["file"],
                                   f"aspect {r['width']}x{r['height']} differs from the requested {args.aspect}"))
    total_bytes = sum(r["bytes"] for r in reports)
    total_mib = sum(r.get("decoded_mib", 0) for r in reports)
    if total_bytes > args.max_total_kb * 1000:
        out.append(finding("LC032", "warning", "set",
                           f"{total_bytes / 1000:.0f} KB across {len(reports)} layers (budget {args.max_total_kb:g} KB)"))
    if total_mib > args.max_total_mib:
        out.append(finding("LC033", "warning", "set",
                           f"about {total_mib:.0f} MiB of decoded pixels (budget {args.max_total_mib:g} MiB); phones can run out of memory"))


def load_manifest(path: Path) -> dict[str, dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    entries = data.get("layers") if isinstance(data, dict) else data
    if not isinstance(entries, list):
        raise ValueError("manifest must be a list or an object with a 'layers' list")
    return {Path(str(e["file"])).name: e for e in entries if isinstance(e, dict) and e.get("file")}


def check_manifest(entries: dict[str, dict], present: set[str], out: list[dict]) -> None:
    for name in sorted(present - set(entries)):
        out.append(finding("LC041", "warning", name, "no manifest entry: record where this layer came from"))
    for name in sorted(set(entries) - present):
        out.append(finding("LC045", "warning", name, "listed in the manifest but not found among the checked layers"))
    for name, entry in sorted(entries.items()):
        missing = [f for f in MANIFEST_FIELDS if str(entry.get(f, "")).strip() == ""]
        if missing and name in present:
            out.append(finding("LC042", "warning", name, f"manifest entry lacks {', '.join(missing)}"))
        licence = str(entry.get("licence", "")) + " " + str(entry.get("terms_version", ""))
        if NON_COMMERCIAL.search(licence):
            out.append(finding("LC043", "warning", name, "the licence reads non-commercial; do not ship this layer without a commercial agreement"))
        provenance = str(entry.get("provenance", ""))
        if REMOVED.search(provenance) and not re.search(r"\b(not|never|no)\b.{0,12}\b(remov|strip)", provenance, re.I):
            out.append(finding("LC044", "error", name, "provenance says a watermark or content credential was removed; keep it and do not remove it"))


def collect(paths: list[str]) -> list[Path]:
    found: list[Path] = []
    for raw in paths:
        path = Path(raw)
        if not path.exists():
            raise FileNotFoundError(raw)
        if path.is_dir():
            found.extend(sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS))
        elif path.suffix.lower() in IMAGE_EXTENSIONS:
            found.append(path)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check parallax layer images.")
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--manifest")
    parser.add_argument("--aspect", help="expected aspect ratio such as 16:9")
    parser.add_argument("--opaque", nargs="*", default=[], help="name fragments of layers that are meant to be opaque")
    parser.add_argument("--plate-registers", action="store_true", help="also require the opaque plate to share the canvas size")
    parser.add_argument("--max-mp", type=float, default=4.0)
    parser.add_argument("--max-kb", type=float, default=200.0)
    parser.add_argument("--max-total-kb", type=float, default=1000.0)
    parser.add_argument("--max-total-mib", type=float, default=96.0)
    parser.add_argument("--alpha-min", type=int, default=16)
    parser.add_argument("--max-analyse-mp", type=float, default=12.0)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not 1 <= args.alpha_min <= 255:
        print("--alpha-min must be between 1 and 255", file=sys.stderr)
        return 2
    try:
        files = collect(args.paths)
    except FileNotFoundError as exc:
        print(f"path does not exist: {exc}", file=sys.stderr)
        return 2
    if not files:
        print("no PNG, JPEG, WebP, GIF or AVIF files found", file=sys.stderr)
        return 2
    manifest: dict[str, dict] = {}
    if args.manifest:
        try:
            manifest = load_manifest(Path(args.manifest))
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            print(f"cannot read the manifest: {exc}", file=sys.stderr)
            return 2

    findings: list[dict] = []
    reports: list[dict] = []
    for path in files:
        entry = manifest.get(path.name, {})
        report, found = check_layer(path, args, is_plate(path, args.opaque, entry.get("role")))
        reports.append(report)
        findings.extend(found)
    check_set(reports, args, findings)
    if args.manifest:
        check_manifest(manifest, {p.name for p in files}, findings)

    errors = any(f["severity"] == "error" for f in findings)
    warnings = any(f["severity"] == "warning" for f in findings)
    incomplete = any(r["status"] == "incomplete" for r in reports)
    status = "fail" if errors else ("incomplete" if incomplete else "pass")
    if args.json:
        print(json.dumps({"status": status, "layers": reports, "findings": findings}, indent=2))
    else:
        for r in reports:
            size = f"{r['width']}x{r['height']}" if "width" in r else "?"
            print(f"{r['status'].upper():10} {r['file']}  {size}  {r['bytes'] / 1000:.0f} KB")
        for f in findings:
            print(f"  {f['severity'].upper():7} {f['rule']} {f['file']}: {f['message']}")
        print(f"{len(reports)} layer(s): {status}")
    return 1 if errors or (args.strict and (warnings or incomplete)) else 0


if __name__ == "__main__":
    sys.exit(main())
