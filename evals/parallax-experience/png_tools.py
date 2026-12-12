"""A tiny PNG and image-header builder for the parallax-experience tests (standard library only)."""
from __future__ import annotations

import struct
import zlib


def chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else (b if pb <= pc else c)


def _filter(kind: int, row: bytes, previous: bytes, bpp: int) -> bytes:
    out = bytearray()
    for i, value in enumerate(row):
        left = row[i - bpp] if i >= bpp else 0
        up = previous[i]
        upleft = previous[i - bpp] if i >= bpp else 0
        if kind == 0:
            predictor = 0
        elif kind == 1:
            predictor = left
        elif kind == 2:
            predictor = up
        elif kind == 3:
            predictor = (left + up) >> 1
        else:
            predictor = _paeth(left, up, upleft)
        out.append((value - predictor) & 255)
    return bytes(out)


def make_png(width: int, height: int, pixel, colour_type: int = 6, depth: int = 8, filter_type: int = 0,
             palette: list[tuple[int, int, int]] | None = None, trns: bytes | None = None, interlace: int = 0) -> bytes:
    """Encode a PNG. `pixel(x, y)` returns a tuple of channel values (0-255 for 8-bit, 0-65535 for 16-bit)."""
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour_type]
    step = depth // 8
    bpp = max(1, channels * step)
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            values = pixel(x, y)
            if depth == 16:
                for v in values:
                    row += struct.pack(">H", v)
            else:
                row += bytes(values)
        rows.append(bytes(row))
    raw = bytearray()
    previous = bytes(len(rows[0]))
    for index, row in enumerate(rows):
        kind = filter_type if filter_type < 5 else index % 5
        raw.append(kind)
        raw += _filter(kind, row, previous, bpp)
        previous = row
    out = b"\x89PNG\r\n\x1a\n"
    out += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, colour_type, 0, 0, interlace))
    if palette is not None:
        out += chunk(b"PLTE", b"".join(bytes(c) for c in palette))
    if trns is not None:
        out += chunk(b"tRNS", trns)
    out += chunk(b"IDAT", zlib.compress(bytes(raw)))
    return out + chunk(b"IEND", b"")


def make_jpeg(width: int, height: int) -> bytes:
    sof = b"\xff\xc0\x00\x11\x08" + struct.pack(">HH", height, width) + b"\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01"
    return b"\xff\xd8" + sof + b"\xff\xd9"


def make_gif(width: int, height: int) -> bytes:
    return b"GIF89a" + struct.pack("<HH", width, height) + b"\x00\x00\x00;"


def make_webp(width: int, height: int, alpha: bool) -> bytes:
    flags = 0x10 if alpha else 0
    body = b"VP8X" + struct.pack("<I", 10) + bytes([flags, 0, 0, 0]) + (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
    return b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WEBP" + body


def make_avif(width: int, height: int) -> bytes:
    ftyp = struct.pack(">I", 16) + b"ftypavif" + b"\x00\x00\x00\x00"
    ispe = struct.pack(">I", 20) + b"ispe" + b"\x00\x00\x00\x00" + struct.pack(">II", width, height)
    return ftyp + ispe
