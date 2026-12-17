#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

One-frame picture bounty entry. A big orange tabby sits on the keyboard,
caught mid-crime, wide green eyes and raised brows ("who, me?"), one paw
still planted on the keys, while the monitor behind glows with the
gibberish it just typed. One keycap ("K") has popped off and is flying
away; the red coffee mug did not survive.

Pure visual gag -- no caption, no speech bubble.

Self-contained: Python stdlib only (math/os/struct/zlib), no network,
deterministic. Writes one 1024x1024 PNG to /output/entry.png.
A small 2x-supersampled vector rasterizer plus a hand-made PNG encoder.
"""

import math
import os
import struct
import zlib

W = 1024            # output size
SS = 2              # supersample factor
SW = W * SS         # raster buffer size (2048)

buf = bytearray(SW * SW * 3)


# ---------------------------------------------------------------- colors
def C(hexs):
    return (int(hexs[0:2], 16), int(hexs[2:4], 16), int(hexs[4:6], 16))


WALL = C("f3e2c2")
WALL_DARK = C("e8d3ae")
DESK = C("8a5a30")
DESK_DARK = C("6e4523")
MONITOR_FRAME = C("1c1f24")
SCREEN = C("0c1210")
SCREEN_GLOW = C("7dffa0")
SCREEN_GLOW_DIM = C("4fd67e")
FUR = C("e8913a")
FUR_DARK = C("c96f1e")
FUR_LIGHT = C("f2b264")
CREAM = C("f7e3c2")
STRIPE = C("b45f16")
PINK = C("e0788a")
PINK_DARK = C("c85a6e")
EYE_GREEN = C("3fae5a")
EYE_DARK = C("1e6b34")
WHITE = C("ffffff")
BLACK = C("141414")
KEY_BASE = C("23262b")
KEY_TOP = C("4a5058")
KEY_TOP_DARK = C("33373d")
KEY_LETTER = C("e8e8e8")
SOCKET = C("0e0f11")
MUG_RED = C("c0392b")
MUG_DARK = C("96281b")
COFFEE = C("4a2c14")
WHISKER = C("fff6e0")


# ------------------------------------------------------- low-level raster
def _span(y, x0, x1, rgb):
    """Fill one supersampled row span [x0, x1) with rgb (tuple)."""
    if y < 0 or y >= SW or x1 <= x0:
        return
    x0 = max(0, x0)
    x1 = min(SW, x1)
    if x1 <= x0:
        return
    n = x1 - x0
    i0 = (y * SW + x0) * 3
    buf[i0:i0 + n * 3] = bytes(rgb) * n


def fill_rect(x0, y0, x1, y1, rgb):
    """Axis-aligned rect in 1024-space coords (floats ok)."""
    y0s = max(0, int(math.floor(y0 * SS)))
    y1s = min(SW, int(math.ceil(y1 * SS)))
    x0s = int(math.floor(x0 * SS))
    x1s = int(math.ceil(x1 * SS))
    for y in range(y0s, y1s):
        _span(y, x0s, x1s, rgb)


def circle(cx, cy, r, rgb):
    """Filled circle, 1024-space coords."""
    r *= SS
    cx *= SS
    cy *= SS
    y0 = max(0, int(math.floor(cy - r)))
    y1 = min(SW - 1, int(math.ceil(cy + r)))
    for y in range(y0, y1 + 1):
        dy = y + 0.5 - cy
        d2 = r * r - dy * dy
        if d2 <= 0:
            continue
        dx = int(math.sqrt(d2))
        _span(y, int(math.ceil(cx - dx)), int(math.floor(cx + dx)) + 1, rgb)


def ellipse(cx, cy, rx, ry, rgb):
    """Filled ellipse, 1024-space coords."""
    rx *= SS
    ry *= SS
    cx *= SS
    cy *= SS
    y0 = max(0, int(math.floor(cy - ry)))
    y1 = min(SW - 1, int(math.ceil(cy + ry)))
    for y in range(y0, y1 + 1):
        dy = (y + 0.5 - cy) / ry
        d2 = 1.0 - dy * dy
        if d2 <= 0:
            continue
        dx = int(rx * math.sqrt(d2))
        _span(y, int(math.ceil(cx - dx)), int(math.floor(cx + dx)) + 1, rgb)


def poly(points, rgb):
    """Filled polygon, 1024-space coords (list of (x, y))."""
    pts = [(x * SS, y * SS) for (x, y) in points]
    if len(pts) < 3:
        return
    ys = [p[1] for p in pts]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(SW - 1, int(math.ceil(max(ys))))
    n = len(pts)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= yc < y2p) or (y2p <= yc < y1p):
                t = (yc - y1p) / (y2p - y1p)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(math.ceil(xs[i])), int(math.floor(xs[i + 1])) + 1, rgb)


def thick_line(x0, y0, x1, y1, w, rgb):
    """Thick line segment, 1024-space coords, width w."""
    dx = x1 - x0
    dy = y1 - y0
    ln = math.hypot(dx, dy)
    if ln < 1e-6:
        circle(x0, y0, w / 2.0, rgb)
        return
    nx = -dy / ln * w / 2.0
    ny = dx / ln * w / 2.0
    poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
          (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], rgb)
    circle(x0, y0, w / 2.0, rgb)
    circle(x1, y1, w / 2.0, rgb)


def thick_polyline(points, w, rgb):
    for i in range(len(points) - 1):
        thick_line(points[i][0], points[i][1],
                   points[i + 1][0], points[i + 1][1], w, rgb)


def rrect(x0, y0, x1, y1, r, rgb):
    """Filled rounded rect, 1024-space coords."""
    fill_rect(x0 + r, y0, x1 - r, y1, rgb)
    fill_rect(x0, y0 + r, x1, y1 - r, rgb)
    circle(x0 + r, y0 + r, r, rgb)
    circle(x1 - r, y0 + r, r, rgb)
    circle(x0 + r, y1 - r, r, rgb)
    circle(x1 - r, y1 - r, r, rgb)


def arc(cx, cy, r, a0, a1, w, rgb, steps=24):
    """Thick arc (angles in radians), 1024-space coords."""
    pts = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    thick_polyline(pts, w, rgb)


# ------------------------------------------------------------- bitmap font
# 5x7 glyphs, rows top to bottom, '#' = on.
GLYPHS = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    'X': ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    '0': ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    '1': ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    '2': ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    '3': ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    '4': ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    '5': ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    '6': ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    '7': ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    '8': ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    '9': ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    ';': ("00000", "00100", "00000", "00000", "00100", "00100", "01000"),
    ':': ("00000", "00100", "00000", "00000", "00100", "00100", "00000"),
    '.': ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ',': ("00000", "00000", "00000", "00000", "00100", "00100", "01000"),
    '/': ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '!': ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def draw_text(x, y, scale, text, rgb):
    """Draw text at 1024-space (x, y) top-left; scale = px per glyph pixel."""
    cx = x
    for ch in text:
        g = GLYPHS.get(ch.upper(), GLYPHS[' '])
        for row in range(7):
            bits = g[row]
            for col in range(5):
                if bits[col] == '1':
                    fill_rect(cx + col * scale, y + row * scale,
                              cx + (col + 1) * scale, y + (row + 1) * scale,
                              rgb)
        cx += 6 * scale


def text_width(text, scale):
    return len(text) * 6 * scale - scale


# ------------------------------------------------------------ PNG encoding
def _chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(path, rgb_rows):
    """rgb_rows: list of W rows, each a bytes of W*3 RGB pixels."""
    raw = b"".join(b"\x00" + row for row in rgb_rows)
    ihdr = struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) +
           _chunk(b"IDAT", zlib.compress(raw, 9)) + _chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def downsample():
    """Box-average the 2x buffer into 1024x1024 rows of RGB bytes."""
    rows = []
    for y in range(W):
        row = bytearray(W * 3)
        y0 = (y * SS) * SW * 3
        y1 = y0 + SW * 3
        for x in range(W):
            i00 = y0 + (x * SS) * 3
            i01 = i00 + 3
            i10 = y1 + (x * SS) * 3
            i11 = i10 + 3
            for c in range(3):
                row[x * 3 + c] = (buf[i00 + c] + buf[i01 + c] +
                                  buf[i10 + c] + buf[i11 + c] + 2) // 4
        rows.append(bytes(row))
    return rows


# ------------------------------------------------------------------- scene
def draw_room():
    fill_rect(0, 0, W, W, WALL)
    # soft warm band near the top, subtle wall shading
    fill_rect(0, 0, W, 26, WALL_DARK)
    # desk
    fill_rect(0, 800, W, W, DESK)
    fill_rect(0, 800, W, 812, DESK_DARK)
    # desk plank lines
    for yy in (872, 944):
        fill_rect(0, yy, W, yy + 3, DESK_DARK)


def draw_monitor():
    # frame + screen
    rrect(70, 50, 954, 480, 18, MONITOR_FRAME)
    rrect(92, 72, 932, 458, 10, SCREEN)
    # screen glow edge
    fill_rect(92, 72, 932, 78, SCREEN_GLOW_DIM)
    # gibberish the cat typed -- kept to the visible bands of the screen
    # (the cat's head covers the middle; nothing important hides behind it)
    draw_text(130, 100, 4, "ASDFGHJKL;", SCREEN_GLOW)
    draw_text(130, 152, 4, "QWERTY MRRP", SCREEN_GLOW)
    draw_text(130, 204, 4, "ZXCVBNM 12345", SCREEN_GLOW)
    draw_text(130, 256, 4, "JK;LK", SCREEN_GLOW)
    # right side, clear of the ears: the cat's own verdict
    draw_text(724, 256, 4, "MRRP", SCREEN_GLOW)
    fill_rect(724 + text_width("MRRP", 4) + 8, 256, 724 + text_width("MRRP", 4) + 22, 256 + 28, SCREEN_GLOW)
    # lower right line, clear of the head
    draw_text(724, 400, 4, "MRRP!", SCREEN_GLOW_DIM)
    # stand (behind the cat body)
    fill_rect(486, 480, 538, 560, MONITOR_FRAME)
    ellipse(512, 566, 78, 14, MONITOR_FRAME)


def draw_flying_key():
    # the popped-off "K" keycap, mid-air at upper left, with motion lines
    # trailing back toward the empty socket on the keyboard
    cx, cy = 185, 335
    s = 74.0
    a = math.radians(-18)
    ca, sa = math.cos(a), math.sin(a)

    def rot(px, py):
        return (cx + px * ca - py * sa, cy + px * sa + py * ca)

    pts = [rot(-s / 2, -s / 2), rot(s / 2, -s / 2),
           rot(s / 2, s / 2), rot(-s / 2, s / 2)]
    poly(pts, KEY_TOP_DARK)
    inner = [rot(-s / 2 + 7, -s / 2 + 7), rot(s / 2 - 7, -s / 2 + 7),
             rot(s / 2 - 7, s / 2 - 7), rot(-s / 2 + 7, s / 2 - 7)]
    poly(inner, KEY_TOP)
    # letter K, drawn upright-ish on the tilted cap
    kx, ky = rot(-11, -13)
    draw_text(kx, ky, 4, "K", KEY_LETTER)
    # motion lines trailing down-right toward the keyboard
    thick_line(250, 330, 330, 372, 7, SCREEN_GLOW_DIM)
    thick_line(246, 366, 322, 402, 7, SCREEN_GLOW_DIM)
    thick_line(258, 402, 326, 432, 7, SCREEN_GLOW_DIM)


def draw_tail():
    # tail curling out to the right in a clear hook, beside the body
    pts = [(760, 790), (830, 830), (885, 800), (895, 735), (860, 690),
           (820, 685)]
    thick_polyline(pts, 38, FUR)
    # stripe bands across the tail
    thick_line(822, 812, 850, 846, 12, STRIPE)
    thick_line(876, 780, 902, 812, 12, STRIPE)
    thick_line(872, 712, 902, 742, 12, STRIPE)
    # rounded tip
    circle(820, 685, 19, FUR)


def draw_cat_body():
    ellipse(512, 720, 272, 172, FUR)
    # tabby stripes on the shoulders
    for (sx, sy, ex, ey) in ((300, 620, 340, 660), (330, 600, 364, 648),
                             (694, 620, 664, 660), (724, 600, 690, 648)):
        thick_line(sx, sy, ex, ey, 12, STRIPE)
    # cream chest
    ellipse(512, 770, 150, 108, CREAM)


def draw_cat_head():
    # ears (behind the head ellipse)
    poly([(352, 372), (382, 252), (458, 332)], FUR)
    poly([(672, 372), (642, 252), (566, 332)], FUR)
    poly([(378, 348), (392, 282), (432, 326)], PINK)
    poly([(646, 348), (632, 282), (592, 326)], PINK)
    # head
    ellipse(512, 470, 196, 168, FUR)
    # forehead tabby stripes
    thick_line(470, 330, 462, 372, 11, STRIPE)
    thick_line(512, 322, 512, 366, 11, STRIPE)
    thick_line(554, 330, 562, 372, 11, STRIPE)
    # cheek stripes
    thick_line(330, 470, 366, 486, 10, STRIPE)
    thick_line(332, 510, 366, 520, 10, STRIPE)
    thick_line(694, 470, 658, 486, 10, STRIPE)
    thick_line(692, 510, 658, 520, 10, STRIPE)
    # raised "who, me?" eyebrows -- inner ends lifted high
    thick_line(388, 392, 468, 366, 11, FUR_DARK)
    thick_line(636, 392, 556, 366, 11, FUR_DARK)
    # wide innocent eyes
    ellipse(436, 448, 44, 50, WHITE)
    ellipse(588, 448, 44, 50, WHITE)
    circle(436, 452, 27, EYE_GREEN)
    circle(588, 452, 27, EYE_GREEN)
    circle(436, 452, 24, EYE_DARK)
    circle(588, 452, 24, EYE_DARK)
    circle(436, 452, 13, BLACK)
    circle(588, 452, 13, BLACK)
    circle(427, 440, 7, WHITE)
    circle(579, 440, 7, WHITE)
    # cream muzzle
    ellipse(512, 560, 96, 62, CREAM)
    # pink nose
    poly([(488, 516), (536, 516), (512, 546)], PINK)
    # little "o" mouth of a cat caught red-pawed
    arc(512, 552, 16, math.radians(20), math.radians(160), 6, FUR_DARK)
    # whiskers
    for (x0, y0, x1, y1) in ((428, 540, 330, 516), (430, 562, 334, 556),
                             (432, 584, 342, 600), (596, 540, 694, 516),
                             (594, 562, 690, 556), (592, 584, 682, 600)):
        thick_line(x0, y0, x1, y1, 4, WHISKER)


KEY_ROWS = [
    (["Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"], 750),
    (["A", "S", "D", "F", "G", "H", "J", None, "L", ";"], 812),
    (["Z", "X", "C", "V", "B", "N", "M", ",", ".", "/"], 874),
]
KEY_W = 72
KEY_H = 50
KEY_GAP = 7
KEY_X0 = 70


def draw_keyboard():
    rrect(55, 735, 868, 992, 14, KEY_BASE)
    for letters, y in KEY_ROWS:
        for i, letter in enumerate(letters):
            x = KEY_X0 + i * (KEY_W + KEY_GAP)
            if letter is None:
                # empty socket where the K key used to be
                rrect(x, y, x + KEY_W, y + KEY_H, 8, SOCKET)
                continue
            pressed = (letter == "F")
            dy = 6 if pressed else 0
            top = KEY_TOP_DARK if pressed else KEY_TOP
            rrect(x, y + dy, x + KEY_W, y + KEY_H + dy, 8, top)
            if letter:
                tw = text_width(letter, 3)
                draw_text(x + (KEY_W - tw) / 2, y + 14 + dy, 3, letter,
                          KEY_LETTER)
    # space bar row
    rrect(268, 936, 636, 978, 8, KEY_TOP)
    rrect(70, 936, 150, 978, 8, KEY_TOP)
    rrect(700, 936, 780, 978, 8, KEY_TOP)


def draw_paws():
    # front paws planted on the keys -- left paw presses F, right rests on J
    for (px, py) in ((343, 828), (580, 828)):
        ellipse(px, py, 62, 42, FUR)
        ellipse(px, py - 6, 58, 34, FUR_LIGHT)
        # toe lines
        for dx in (-28, 0, 28):
            thick_line(px + dx, py + 14, px + dx, py + 34, 5, FUR_DARK)
        # pink toe beans
        for dx in (-28, 0, 28):
            circle(px + dx, py + 36, 7, PINK_DARK)


def draw_mug():
    # tipped-over red mug lying on its side at the right end of the desk,
    # coffee spilled out in front of it
    ellipse(905, 946, 105, 17, COFFEE)
    circle(812, 938, 11, COFFEE)
    circle(840, 956, 8, COFFEE)
    # mug body: horizontal capsule, opening on the left
    rrect(880, 856, 984, 920, 16, MUG_RED)
    # rim + dark coffee inside the opening
    ellipse(882, 888, 10, 30, MUG_DARK)
    ellipse(882, 888, 6, 22, COFFEE)
    # handle: ring on the right end, sticking up
    circle(984, 872, 20, MUG_RED)
    circle(984, 872, 11, DESK)
    # drips running from the mug mouth to the puddle
    thick_line(884, 916, 890, 934, 8, COFFEE)
    thick_line(920, 920, 922, 936, 8, COFFEE)


def draw_scene():
    draw_room()
    draw_monitor()
    draw_tail()
    draw_cat_body()
    draw_cat_head()
    draw_flying_key()
    draw_keyboard()
    draw_paws()
    draw_mug()


def main():
    draw_scene()
    os.makedirs("/output", exist_ok=True)
    size = write_png("/output/entry.png", downsample())
    print("wrote /output/entry.png (%d bytes)" % size)


if __name__ == "__main__":
    main()
