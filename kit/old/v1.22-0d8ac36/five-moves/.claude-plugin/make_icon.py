#!/usr/bin/env python3
"""Draws the Five Moves icon, icon.png, beside this file. Python 3 standard library only: no
downloaded art, fonts or other files. Run:  python3 make_icon.py

The drawing (icon B, Grant's choice of 2026-12-04): a rounded square in a calm deep teal; in it,
two upright bars with only slightly rounded corners (the sign for a pause, the move a person sees
most; crisp enough to read at 16 px) and, above them, five small dots evenly spaced on a shallow
curve (the five moves). Every shape is drawn from its distance to the edge, so the edges are smooth without
drawing at a larger size first. The corners outside the rounded square are transparent, so the
icon sits on light and dark backgrounds alike.
"""
import math
import os
import struct
import zlib

SIZE = 1024
BACKGROUND = (36, 82, 90)      # deep teal
BARS = (244, 237, 224)         # warm off-white
DOTS = (231, 186, 108)         # muted gold


def rounded_box(px, py, cx, cy, half_w, half_h, radius):
    """Signed distance from a point to a rounded rectangle (negative inside)."""
    qx = abs(px - cx) - (half_w - radius)
    qy = abs(py - cy) - (half_h - radius)
    outside = math.hypot(max(qx, 0.0), max(qy, 0.0))
    inside = min(max(qx, qy), 0.0)
    return outside + inside - radius


def circle(px, py, cx, cy, r):
    return math.hypot(px - cx, py - cy) - r


def cover(d):
    """How much of a pixel a shape covers, from its distance to the shape's edge."""
    return min(1.0, max(0.0, 0.5 - d))


def shapes():
    s = SIZE
    bars = [(s * 0.405, s * 0.615), (s * 0.595, s * 0.615)]
    dots = []
    for i in range(5):
        t = (i - 2) / 2  # evenly across, on a shallow curve that drops at the two ends
        dots.append((s * (0.5 + (i - 2) * 0.112), s * (0.30 + 0.045 * t * t)))
    return bars, dots


def pixel(x, y, bars, dots):
    s = SIZE
    px, py = x + 0.5, y + 0.5
    base = cover(rounded_box(px, py, s / 2, s / 2, s / 2 - 2, s / 2 - 2, s * 0.22))
    if base <= 0.0:
        return (0, 0, 0, 0)
    r, g, b = BACKGROUND
    bar = max(cover(rounded_box(px, py, bx, by, s * 0.060, s * 0.160, s * 0.028)) for bx, by in bars)
    dot = max(cover(circle(px, py, dx, dy, s * 0.042)) for dx, dy in dots)
    for amount, colour in ((bar, BARS), (dot, DOTS)):
        r = r + (colour[0] - r) * amount
        g = g + (colour[1] - g) * amount
        b = b + (colour[2] - b) * amount
    return (round(r), round(g), round(b), round(255 * base))


def png(width, height, rows):
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + row for row in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    bars, dots = shapes()
    rows = []
    for y in range(SIZE):
        row = bytearray()
        for x in range(SIZE):
            row.extend(pixel(x, y, bars, dots))
        rows.append(bytes(row))
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.png")
    with open(out, "wb") as f:
        f.write(png(SIZE, SIZE, rows))
    print(out)


if __name__ == "__main__":
    main()
