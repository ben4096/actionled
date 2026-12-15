"""A small animated-GIF writer with one palette for the whole film.

Pillow gives every frame after the first its own colour table, and shrinks the global one to the
colours of the first frame. The panel's decoder copes when the two tables are the same size, but a
film whose first frame is nearly black gets a 4- or 16-colour global table followed by 128-colour
local ones: the panel then shows the first frame and never moves on. Here every frame uses the
global table, which also saves 384 bytes per frame.
"""

from __future__ import annotations

import io
import sys
from collections.abc import Sequence

from PIL import Image, ImageSequence

TRANSPARENT = 127  # the films use at most 127 colours; this index is "keep the pixel as it was"
TABLE = 128


def _lzw(pixels: bytes, min_size: int) -> bytes:
    clear, end = 1 << min_size, (1 << min_size) + 1
    out = bytearray()
    acc = bits = 0

    def emit(code: int, size: int) -> None:
        nonlocal acc, bits
        acc |= code << bits
        bits += size
        while bits >= 8:
            out.append(acc & 0xFF)
            acc >>= 8
            bits -= 8

    size, next_code, table = min_size + 1, end + 1, {}
    emit(clear, size)
    prefix = pixels[0]
    for k in pixels[1:]:
        code = table.get((prefix, k))
        if code is not None:
            prefix = code
            continue
        emit(prefix, size)
        if next_code < 4095:
            table[(prefix, k)] = next_code
            next_code += 1
            if next_code > (1 << size) and size < 12:
                size += 1
        else:  # table full: start again
            emit(clear, size)
            size, next_code, table = min_size + 1, end + 1, {}
        prefix = k
    emit(prefix, size)
    emit(end, size)
    if bits:
        out.append(acc & 0xFF)
    blocks = bytearray([min_size])
    for i in range(0, len(out), 255):
        part = out[i : i + 255]
        blocks += bytes([len(part)]) + part
    return bytes(blocks + b"\x00")


def encode(width: int, height: int, palette: Sequence[tuple[int, int, int]], frames: Sequence[bytes],
           durations_ms: Sequence[int]) -> bytes:
    """frames: one palette index per pixel, row by row, every index below TRANSPARENT."""
    if not frames or len(palette) > TRANSPARENT:
        raise ValueError("need at least one frame and at most 127 colours")
    # identical frames are merged into one longer frame, as Pillow does
    merged: list[list] = []
    for data, ms in zip(frames, durations_ms):
        if len(data) != width * height or max(data) >= TRANSPARENT:
            raise ValueError("bad frame")
        if merged and merged[-1][0] == data:
            merged[-1][1] += ms
        else:
            merged.append([bytes(data), ms])

    colours = list(palette) + [(0, 0, 0)] * (TABLE - len(palette))
    out = bytearray(b"GIF89a")
    out += width.to_bytes(2, "little") + height.to_bytes(2, "little") + bytes([0x86, 0, 0])
    out += bytes(c for rgb in colours for c in rgb)
    out += b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"  # loop for ever
    shown = None
    for data, ms in merged:
        delay = max(1, round(ms / 10)).to_bytes(2, "little")
        if shown is None:
            x0, y0, x1, y1 = 0, 0, width, height
            pixels, flags = data, 0x00
        else:
            changed = [i for i in range(width * height) if data[i] != shown[i]]
            xs = [i % width for i in changed]
            ys = [i // width for i in changed]
            x0, x1, y0, y1 = min(xs), max(xs) + 1, min(ys), max(ys) + 1
            pixels = bytes(data[y * width + x] if data[y * width + x] != shown[y * width + x] else TRANSPARENT
                           for y in range(y0, y1) for x in range(x0, x1))
            flags = 0x01
        out += b"\x21\xf9\x04" + bytes([flags]) + delay + bytes([TRANSPARENT, 0])
        out += b"\x2c" + b"".join(v.to_bytes(2, "little") for v in (x0, y0, x1 - x0, y1 - y0)) + b"\x00"
        out += _lzw(pixels, 7)
        shown = data
    return bytes(out + b"\x3b")


def repack(data: bytes) -> bytes:
    """Rewrite any GIF with one palette, losslessly (it must hold at most 127 colours)."""
    im = Image.open(io.BytesIO(data))
    rgb, durations = [], []
    for frame in ImageSequence.Iterator(im):
        rgb.append(frame.convert("RGB").tobytes())
        durations.append(frame.info.get("duration", 50))
    colours: dict[tuple[int, int, int], int] = {}
    frames = []
    for raw in rgb:
        indices = bytearray()
        for i in range(0, len(raw), 3):
            c = (raw[i], raw[i + 1], raw[i + 2])
            if c not in colours:
                if len(colours) == TRANSPARENT:
                    raise ValueError(f"more than {TRANSPARENT} colours")
                colours[c] = len(colours)
            indices.append(colours[c])
        frames.append(bytes(indices))
    return encode(im.width, im.height, list(colours), frames, durations)


def local_tables(data: bytes) -> int:
    """How many frames carry their own colour table (0 for a film the panel can play)."""
    count, p = 0, 13 + (3 << ((data[10] & 7) + 1) if data[10] & 0x80 else 0)
    while p < len(data) and data[p] != 0x3B:
        if data[p] == 0x21:
            p += 2
            while data[p]:
                p += data[p] + 1
            p += 1
        else:
            flags = data[p + 9]
            count += bool(flags & 0x80)
            p += 10 + (3 << ((flags & 7) + 1) if flags & 0x80 else 0) + 1
            while data[p]:
                p += data[p] + 1
            p += 1
    return count


if __name__ == "__main__":  # python -m actionled.gif FILE.gif ...: rewrite films in place
    for name in sys.argv[1:]:
        with open(name, "rb") as f:
            old = f.read()
        if not local_tables(old):
            print(f"{name}: already fine")
            continue
        new = repack(old)
        with open(name, "wb") as f:
            f.write(new)
        print(f"{name}: {len(old) // 1024} -> {len(new) // 1024} KB")
