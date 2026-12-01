#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy Art Jam.

Draws one square PNG (1024x1024) of the cutest tiny robot buddy holding a
cup of coffee, using only the Python 3 standard library (zlib + struct for
the PNG encoder, no third-party packages).

The program is fully deterministic: the same PNG bytes on every run, no
randomness, no clock, no network. It writes entry.png into the directory
named by MAKEFUN_OUTPUT_DIR (default /output). It never deletes that
directory itself: it creates it if missing and clears only its contents.
"""

import os
import shutil
import struct
import zlib
from math import cos, pi, sin, sqrt

WIDTH = HEIGHT = 1024
OUT_NAME = "entry.png"

# ---------------------------------------------------------------------------
# Tiny software rasterizer (RGB bytearray canvas)
# ---------------------------------------------------------------------------

buf = bytearray(WIDTH * HEIGHT * 3)


def put(x, y, color, alpha=255):
    """Blend one pixel."""
    if 0 <= x < WIDTH and 0 <= y < HEIGHT:
        i = (y * WIDTH + x) * 3
        if alpha >= 255:
            buf[i] = color[0]
            buf[i + 1] = color[1]
            buf[i + 2] = color[2]
        else:
            buf[i] = (color[0] * alpha + buf[i] * (255 - alpha)) // 255
            buf[i + 1] = (color[1] * alpha + buf[i + 1] * (255 - alpha)) // 255
            buf[i + 2] = (color[2] * alpha + buf[i + 2] * (255 - alpha)) // 255


def hline(x0, x1, y, color, alpha=255):
    """Fill a horizontal run of pixels."""
    if y < 0 or y >= HEIGHT:
        return
    x0 = max(x0, 0)
    x1 = min(x1, WIDTH - 1)
    for x in range(x0, x1 + 1):
        put(x, y, color, alpha)


def disc(cx, cy, r, color, alpha=255):
    """Filled circle."""
    for dy in range(-r, r + 1):
        dx = int(sqrt(max(r * r - dy * dy, 0)))
        hline(cx - dx, cx + dx, cy + dy, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255):
    """Filled ellipse."""
    for dy in range(-ry, ry + 1):
        t = 1.0 - (dy * dy) / float(ry * ry)
        dx = int(rx * sqrt(max(t, 0.0)))
        hline(cx - dx, cx + dx, cy + dy, color, alpha)


def rrect(x, y, w, h, r, color, alpha=255):
    """Filled rounded rectangle."""
    # Middle band.
    for yy in range(y + r, y + h - r):
        hline(x, x + w - 1, yy, color, alpha)
    # Top and bottom bands.
    for yy in range(y, y + r):
        hline(x + r, x + w - 1 - r, yy, color, alpha)
    for yy in range(y + h - r, y + h):
        hline(x + r, x + w - 1 - r, yy, color, alpha)
    # Four corner discs.
    disc(x + r, y + r, r, color, alpha)
    disc(x + w - 1 - r, y + r, r, color, alpha)
    disc(x + r, y + h - 1 - r, r, color, alpha)
    disc(x + w - 1 - r, y + h - 1 - r, r, color, alpha)


def line(x0, y0, x1, y1, width, color, alpha=255):
    """Thick line, drawn by stamping discs along it."""
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    r = max(width // 2, 1)
    for i in range(steps + 1):
        t = i / steps
        disc(int(round(x0 + (x1 - x0) * t)),
             int(round(y0 + (y1 - y0) * t)), r, color, alpha)


def arc(cx, cy, r, a0_deg, a1_deg, width, color, alpha=255):
    """Thick arc; angles in degrees, 0 = east, positive = clockwise (down)."""
    steps = max(int(abs(a1_deg - a0_deg) * r / 12.0), 8)
    for i in range(steps + 1):
        a = (a0_deg + (a1_deg - a0_deg) * i / steps) * pi / 180.0
        disc(int(round(cx + r * cos(a))), int(round(cy + r * sin(a))),
             max(width // 2, 1), color, alpha)


def poly(points, color, alpha=255):
    """Filled polygon (scanline fill)."""
    if len(points) < 3:
        return
    ys = [p[1] for p in points]
    for y in range(max(min(ys), 0), min(max(ys), HEIGHT - 1) + 1):
        xs = []
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                t = (y - y0) / float(y1 - y0)
                xs.append(x0 + t * (x1 - x0))
        if len(xs) >= 2:
            xs.sort()
            hline(int(round(xs[0])), int(round(xs[-1])), y, color, alpha)


def heart(cx, cy, s, color, alpha=255):
    """Small heart centred near (cx, cy); s is roughly its half-size."""
    disc(cx - s // 2, cy - s // 3, s // 2, color, alpha)
    disc(cx + s // 2, cy - s // 3, s // 2, color, alpha)
    poly([(cx - s, cy - s // 6), (cx + s, cy - s // 6),
          (cx, cy + s)], color, alpha)


def sparkle(cx, cy, s, color, alpha=255):
    """Four-point star sparkle."""
    line(cx - s, cy, cx + s, cy, 5, color, alpha)
    line(cx, cy - s, cx, cy + s, 5, color, alpha)
    disc(cx, cy, 4, color, alpha)


def lerp(a, b, t):
    return (int(a[0] + (b[0] - a[0]) * t),
            int(a[1] + (b[1] - a[1]) * t),
            int(a[2] + (b[2] - a[2]) * t))


# ---------------------------------------------------------------------------
# Palette (warm, cozy)
# ---------------------------------------------------------------------------

CREAM_TOP = (255, 246, 229)
CREAM_BOTTOM = (255, 227, 194)
HALO = (255, 217, 160)
GLOW = (255, 233, 184)
RUG = (240, 196, 158)
SHADOW = (201, 143, 95)
HEAD = (251, 246, 236)
HEAD_EDGE = (217, 198, 165)
EAR_INNER = (201, 187, 163)
BODY = (99, 166, 155)
BODY_EDGE = (63, 122, 114)
BELLY = (253, 243, 227)
DARK = (43, 43, 51)
INK = (74, 74, 85)
BLUSH = (242, 160, 160)
CUP = (201, 111, 74)
CUP_EDGE = (168, 84, 56)
COFFEE = (74, 46, 31)
COFFEE_SWIRL = (146, 94, 58)
HEART_RED = (228, 87, 74)
GOLD = (242, 183, 5)
BEAN = (107, 66, 38)
BEAN_LINE = (169, 124, 80)
WHITE = (255, 255, 255)
STEAM = (255, 255, 255)


# ---------------------------------------------------------------------------
# The picture
# ---------------------------------------------------------------------------

def draw():
    # Background: warm vertical gradient.
    for y in range(HEIGHT):
        c = lerp(CREAM_TOP, CREAM_BOTTOM, y / float(HEIGHT - 1))
        for x in range(WIDTH):
            i = (y * WIDTH + x) * 3
            buf[i] = c[0]
            buf[i + 1] = c[1]
            buf[i + 2] = c[2]

    # Soft sun glow and bokeh dots.
    disc(820, 180, 180, GLOW, 110)
    disc(180, 200, 26, HALO, 80)
    disc(880, 430, 18, HALO, 70)
    disc(150, 760, 22, HALO, 70)

    # Warm halo behind the robot.
    disc(512, 540, 310, HALO, 70)

    # Rug and ground shadow.
    ellipse(512, 800, 270, 58, RUG, 255)
    ellipse(512, 792, 190, 34, SHADOW, 120)

    # ---- Robot: antenna, ears, head ----
    line(512, 272, 512, 214, 10, INK)
    heart(512, 188, 20, HEART_RED)

    disc(336, 405, 26, HEAD_EDGE)
    disc(336, 405, 14, EAR_INNER)
    disc(688, 405, 26, HEAD_EDGE)
    disc(688, 405, 14, EAR_INNER)

    rrect(338, 266, 348, 278, 95, HEAD_EDGE)
    rrect(342, 270, 340, 270, 92, HEAD)

    # ---- Face ----
    # Eyebrows: happy raised arcs.
    arc(437, 375, 48, 205, 335, 9, INK)
    arc(587, 375, 48, 205, 335, 9, INK)
    # Big expressive eyes with shine.
    ellipse(437, 395, 36, 46, DARK)
    ellipse(587, 395, 36, 46, DARK)
    disc(425, 378, 13, WHITE)
    disc(575, 378, 13, WHITE)
    disc(448, 410, 5, WHITE)
    disc(598, 410, 5, WHITE)
    # Rosy cheeks.
    ellipse(398, 462, 32, 17, BLUSH, 150)
    ellipse(626, 462, 32, 17, BLUSH, 150)
    # Smile.
    arc(512, 432, 62, 35, 145, 12, DARK)

    # ---- Body ----
    rrect(418, 560, 188, 190, 48, BODY_EDGE)
    rrect(424, 556, 176, 186, 44, BODY)
    # Belly panel with a little heart.
    rrect(456, 645, 112, 80, 24, BELLY)
    heart(512, 682, 12, HEART_RED)

    # Feet.
    rrect(442, 742, 60, 40, 16, DARK)
    rrect(522, 742, 60, 40, 16, DARK)

    # ---- Coffee cup, held in front ----
    rrect(444, 556, 136, 108, 22, CUP_EDGE)
    rrect(448, 560, 128, 100, 20, CUP)
    # Coffee surface with a swirl.
    ellipse(512, 564, 54, 13, COFFEE)
    arc(512, 564, 30, 200, 330, 5, COFFEE_SWIRL)
    # Handle on the right.
    arc(584, 610, 24, -70, 70, 11, CUP)
    # Little heart on the mug.
    heart(512, 617, 13, (253, 243, 227))

    # ---- Arms reaching around the cup ----
    line(430, 640, 468, 612, 26, BODY)
    line(594, 640, 556, 612, 26, BODY)
    # Mitten hands gripping the cup.
    disc(468, 612, 19, HEAD)
    disc(556, 612, 19, HEAD)

    # ---- Steam curls rising from the coffee ----
    # Short curls that stop below the smile, so the mouth stays clean.
    for t_i in range(41):
        t = t_i / 40.0
        y = int(560 - 62 * t)
        x1 = int(488 + 10 * sin(t * 2 * pi))
        x2 = int(538 + 10 * sin(t * 2 * pi + 1.5))
        disc(x1, y, 4, STEAM, 140)
        disc(x2, y, 4, STEAM, 140)

    # ---- Cozy decorations ----
    heart(285, 320, 16, HEART_RED, 230)
    heart(740, 330, 14, HEART_RED, 230)
    heart(735, 690, 16, HEART_RED, 230)
    heart(290, 690, 13, HEART_RED, 230)
    # Coffee beans.
    ellipse(250, 520, 20, 13, BEAN)
    line(238, 520, 262, 520, 4, BEAN_LINE)
    ellipse(775, 540, 20, 13, BEAN)
    line(763, 540, 787, 540, 4, BEAN_LINE)
    # Sparkles.
    sparkle(700, 240, 16, GOLD, 220)
    sparkle(330, 250, 13, GOLD, 220)
    sparkle(800, 620, 14, GOLD, 220)
    sparkle(230, 640, 12, GOLD, 220)


# ---------------------------------------------------------------------------
# PNG encoding (stdlib only)
# ---------------------------------------------------------------------------

def png_bytes():
    raw = bytearray()
    stride = WIDTH * 3
    for y in range(HEIGHT):
        raw.append(0)  # filter: none
        raw += buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    # Create the output directory if missing, then clear only its contents
    # (never the directory itself).
    os.makedirs(out_dir, exist_ok=True)
    for name in os.listdir(out_dir):
        path = os.path.join(out_dir, name)
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.remove(path)

    draw()
    data = png_bytes()
    with open(os.path.join(out_dir, OUT_NAME), "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes, %dx%d)" % (
        os.path.join(out_dir, OUT_NAME), len(data), WIDTH, HEIGHT))


if __name__ == "__main__":
    main()
