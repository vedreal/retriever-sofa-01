#!/usr/bin/env python3
"""Deny Everything: The Golden Retriever Sofa.

Pure-stdlib editorial cartoon renderer. Draws one 1024x1024 PNG of a golden
retriever sitting proudly in exploded sofa-cushion fluff, denying everything,
to /output/entry.png (or argv[1] when given, for local tests).

Rendering: shapes are scanline-filled on a 2x supersampled RGB canvas, then
box-downsampled for clean anti-aliased edges. No third-party libraries.
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024
SS = 2
CW, CH = W * SS, H * SS

# Palette: limited and punchy.
CREAM = (255, 243, 214)
RAY = (255, 231, 188)
FLOOR = (240, 198, 150)
RUG = (232, 106, 90)
RUG_D = (205, 82, 70)
TEAL = (23, 128, 133)
TEAL_D = (16, 96, 103)
TEAL_L = (47, 157, 160)
INK = (59, 36, 22)
GOLD = (238, 172, 74)
GOLD_D = (205, 132, 46)
GOLD_L = (250, 205, 120)
CREAM_FUR = (255, 236, 196)
FLUFF = (255, 255, 255)
FLUFF_SH = (214, 228, 238)
CORAL = (240, 96, 74)
PINK = (244, 150, 140)

canvas = bytearray(bytes(CREAM) * (CW * CH))


def _span(y, x0, x1, color):
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(x0))
    x1 = min(CW - 1, int(x1))
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    n = x1 - x0 + 1
    canvas[i:i + n * 3] = bytes(color) * n


def rect(x0, y0, x1, y1, color):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        _span(y, x0 * SS, x1 * SS, color)


def ellipse(cx, cy, rx, ry, color):
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        y = yy / SS
        t = (y - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, (cx - dx) * SS, (cx + dx) * SS, color)


def ellipse_pts(cx, cy, rx, ry, rot=0.0, n=48):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + x * math.cos(rot) - y * math.sin(rot),
                    cy + x * math.sin(rot) + y * math.cos(rot)))
    return pts


def polygon(pts, color):
    """Even-odd scanline fill."""
    ys = [p[1] for p in pts]
    y_lo, y_hi = int(min(ys) * SS), int(max(ys) * SS)
    n = len(pts)
    for yy in range(y_lo, y_hi + 1):
        y = yy / SS
        xs = []
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, xs[i] * SS, xs[i + 1] * SS, color)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def thick_line(p0, p1, width, color):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    polygon([(p0[0] + nx, p0[1] + ny), (p1[0] + nx, p1[1] + ny),
             (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)], color)
    circle(p0[0], p0[1], width / 2, color)
    circle(p1[0], p1[1], width / 2, color)


def polyline(pts, width, color, closed=False):
    seq = list(pts) + ([pts[0]] if closed else [])
    for a, b in zip(seq, seq[1:]):
        thick_line(a, b, width, color)


def arc(cx, cy, rx, ry, a0, a1, width, color, n=24):
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
            cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    polyline(pts, width, color)


def rounded_rect(x0, y0, x1, y1, r, color):
    rect(x0 + r, y0, x1 - r, y1, color)
    rect(x0, y0 + r, x1, y1 - r, color)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, color)


def outlined_ellipse(cx, cy, rx, ry, fill, lw=7, rot=0.0, line=INK):
    polygon(ellipse_pts(cx, cy, rx + lw / 2, ry + lw / 2, rot), line)
    polygon(ellipse_pts(cx, cy, rx - lw / 2, ry - lw / 2, rot), fill)


def outlined_rrect(x0, y0, x1, y1, r, fill, lw=7, line=INK):
    rounded_rect(x0 - lw / 2, y0 - lw / 2, x1 + lw / 2, y1 + lw / 2, r + lw / 2, line)
    rounded_rect(x0 + lw / 2, y0 + lw / 2, x1 - lw / 2, y1 - lw / 2, max(2, r - lw / 2), fill)


def fluff_cloud(circles, shade=True):
    """Overlapping white puffs: soft shadow pass, then white pass."""
    for cx, cy, r in circles:
        circle(cx, cy + r * 0.10, r, FLUFF_SH)
    for cx, cy, r in circles:
        circle(cx, cy, r * 0.94, FLUFF)


def tuft(cx, cy, s):
    fluff_cloud([(cx, cy, s), (cx - s * 0.75, cy + s * 0.25, s * 0.7),
                 (cx + s * 0.75, cy + s * 0.25, s * 0.7),
                 (cx, cy - s * 0.45, s * 0.72)])


# Stroke glyphs on a 4x6 grid, only the letters the bubble needs.
GLYPHS = {
    "I": [[(0, 0), (4, 0)], [(2, 0), (2, 6)], [(0, 6), (4, 6)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3.2, 3)]],
    "X": [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    "P": [[(0, 6), (0, 0), (3, 0), (4, 1.2), (4, 2.3), (3, 3.2), (0, 3.2)]],
    "L": [[(0, 0), (0, 6), (4, 6)]],
    "O": [[(1, 0), (3, 0), (4, 1.5), (4, 4.5), (3, 6), (1, 6), (0, 4.5), (0, 1.5), (1, 0)]],
    "D": [[(0, 6), (0, 0), (2.4, 0), (4, 1.8), (4, 4.2), (2.4, 6), (0, 6)]],
    "B": [[(0, 6), (0, 0), (2.8, 0), (4, 1), (4, 2), (2.8, 3), (0, 3)],
          [(2.8, 3), (4, 4), (4, 5), (2.8, 6), (0, 6)]],
    "Y": [[(0, 0), (2, 2.8), (4, 0)], [(2, 2.8), (2, 6)]],
    "S": [[(4, 1), (3, 0), (1, 0), (0, 1.2), (0, 2.4), (1, 3.2), (3, 3.8),
           (4, 4.6), (4, 5.4), (3, 6), (1, 6), (0, 5)]],
    "F": [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3.2, 3)]],
    ".": [[(2, 5.6), (2, 6)]],
    " ": [],
}


def text(s, cx, cy, size, color=INK, width=9):
    """Centred stroke text; size = glyph height in px."""
    unit = size / 6.0
    adv = 5.4 * unit
    x = cx - adv * len(s) / 2 + 0.7 * unit
    y = cy - size / 2
    for ch in s:
        for stroke in GLYPHS[ch]:
            polyline([(x + gx * unit, y + gy * unit) for gx, gy in stroke],
                     width, color)
        x += adv


def draw():
    # Wall with subtle sunburst rays behind the sofa.
    rect(0, 0, W, H, CREAM)
    for i in range(12):
        a0 = i * math.pi / 6
        a1 = a0 + math.pi / 12
        polygon([(512, 560),
                 (512 + 900 * math.cos(a0), 560 + 900 * math.sin(a0)),
                 (512 + 900 * math.cos(a1), 560 + 900 * math.sin(a1))], RAY)
    # Floor and rug.
    rect(0, 838, W, H, FLOOR)
    polyline([(0, 838), (W, 838)], 6, INK)
    ellipse(512, 930, 470, 92, RUG_D)
    ellipse(512, 922, 470, 92, RUG)
    ellipse(512, 922, 380, 66, RUG_D)
    ellipse(512, 922, 380, 60, RUG)

    # Tilted picture frame on the wall, knocked askew by the blast.
    fx, fy, fr = 150, 205, -0.16
    def rotp(x, y):
        return (fx + x * math.cos(fr) - y * math.sin(fr),
                fy + x * math.sin(fr) + y * math.cos(fr))
    polygon([rotp(-95, -75), rotp(95, -75), rotp(95, 75), rotp(-95, 75)], INK)
    polygon([rotp(-82, -62), rotp(82, -62), rotp(82, 62), rotp(-82, 62)], (190, 224, 232))
    circle(*rotp(38, -30), 22, (250, 205, 90))
    polygon([rotp(-82, 62), rotp(-30, 2), rotp(12, 62)], TEAL)
    polygon([rotp(-6, 62), rotp(40, 14), rotp(82, 62)], TEAL_D)
    # Crack across the glass.
    polyline([rotp(-64, -54), rotp(-34, -22), rotp(-48, 8), rotp(-22, 40)], 4, INK)
    polyline([rotp(-34, -22), rotp(2, -30)], 4, INK)
    polyline([rotp(-48, 8), rotp(-76, 18)], 4, INK)

    # Sofa: back, cushions, arms, base, legs.
    for lx in (150, 874):
        rect(lx - 16, 828, lx + 16, 886, INK)
    outlined_rrect(96, 408, 928, 716, 64, TEAL, 8)
    outlined_rrect(128, 436, 372, 660, 44, TEAL_L, 6)
    outlined_rrect(652, 436, 896, 660, 44, TEAL_L, 6)
    # Centre back cushion: burst open, dark hole with jagged torn edges.
    outlined_rrect(388, 436, 636, 660, 44, TEAL_L, 6)
    hole = [(512, 462), (566, 492), (612, 486), (596, 544), (624, 592),
            (566, 610), (548, 652), (496, 622), (448, 648), (438, 592),
            (402, 560), (440, 522), (420, 482), (474, 498)]
    polygon(hole, (10, 62, 68))
    polyline(hole, 6, INK, closed=True)
    # Torn fabric flaps curling out of the hole.
    for flap in ([(452, 500), (392, 452), (428, 540)],
                 [(580, 496), (646, 448), (606, 544)],
                 [(500, 622), (468, 690), (548, 656)]):
        polygon(flap, TEAL_D)
        polyline(flap, 5, INK, closed=True)
    # Impact starbursts around the burst seam.
    for sx, sy in ((372, 452), (656, 452), (512, 418)):
        for k in range(4):
            a = k * math.pi / 2 + 0.4
            thick_line((sx + 14 * math.cos(a), sy + 14 * math.sin(a)),
                       (sx + 34 * math.cos(a), sy + 34 * math.sin(a)), 7, CORAL)
    outlined_rrect(96, 660, 928, 852, 40, TEAL_D, 8)
    outlined_rrect(56, 540, 224, 848, 72, TEAL, 8)
    outlined_rrect(800, 540, 968, 848, 72, TEAL, 8)
    arc(140, 612, 52, 44, math.pi, 2 * math.pi, 6, TEAL_D)
    arc(884, 612, 52, 44, math.pi, 2 * math.pi, 6, TEAL_D)
    # Intact side seat cushions peeking out; centre one is gone.
    outlined_rrect(216, 648, 392, 726, 34, TEAL_L, 6)
    outlined_rrect(632, 648, 808, 726, 34, TEAL_L, 6)

    # Deflated cushion shell slumped on the left seat, stuffing spilling.
    shell = [(232, 700), (300, 664), (372, 688), (356, 728), (268, 736), (238, 724)]
    polygon(shell, TEAL_D)
    polyline(shell, 6, INK, closed=True)
    polyline([(262, 700), (330, 692)], 5, INK)

    # The great fluff mound burying the centre seat.
    mound = [(512, 648, 150), (392, 676, 118), (632, 676, 118),
             (300, 724, 104), (724, 724, 104), (428, 742, 126),
             (596, 742, 126), (512, 770, 140), (240, 792, 88),
             (784, 792, 88), (356, 812, 104), (668, 812, 104),
             (512, 838, 122)]
    fluff_cloud(mound)
    # Fluff drifts on the floor and rug.
    fluff_cloud([(150, 902, 52), (216, 920, 42), (104, 932, 38)])
    fluff_cloud([(884, 896, 56), (818, 922, 44), (934, 930, 40)])
    tuft(300, 952, 34)
    tuft(724, 958, 30)

    # Torn cushion fabric chunks half-buried in the mound, stuffing spilling
    # out of each: the wreckage must read even with the dog centre frame.
    for chunk, flip in (([(196, 700), (300, 648), (330, 724), (252, 776),
                          (206, 748)], 1),
                        ([(828, 700), (724, 648), (694, 724), (772, 776),
                          (818, 748)], -1)):
        polygon(chunk, TEAL)
        polyline(chunk, 7, INK, closed=True)
        cx = sum(p[0] for p in chunk) / len(chunk)
        cy = sum(p[1] for p in chunk) / len(chunk)
        for k in range(4):  # dashed seam stitching
            thick_line((cx - 44 * flip + k * 26 * flip, cy - 26),
                       (cx - 32 * flip + k * 26 * flip, cy - 26), 5, CREAM)
        tuft(cx, cy + 34, 30)
    # Jagged fabric flaps bursting out beside the dog's shoulders.
    for flap in ([(330, 566), (238, 512), (262, 612), (322, 626)],
                 [(694, 566), (786, 512), (762, 612), (702, 626)]):
        polygon(flap, TEAL_D)
        polyline(flap, 6, INK, closed=True)
    # Soft scallop shading inside the mound so it reads as stuffing, not cloud.
    for ax, ay, ar in ((330, 760, 52), (512, 812, 60), (694, 760, 52),
                       (420, 716, 40), (604, 716, 40)):
        arc(ax, ay, ar, ar * 0.62, 0.15 * math.pi, 0.85 * math.pi, 6, FLUFF_SH)

    # Tail sweeping low out of the fluff on the right, cream tip, feathered.
    polyline([(656, 796), (742, 806), (820, 748), (848, 700)], 58, INK)
    polyline([(656, 796), (742, 806), (820, 748), (848, 700)], 44, GOLD)
    outlined_ellipse(852, 694, 28, 34, CREAM_FUR, 6, rot=0.5)
    polyline([(760, 788), (800, 752)], 5, GOLD_D)
    polyline([(724, 800), (766, 772)], 5, GOLD_D)

    # Dog body, sitting proudly upright in the mound.
    outlined_ellipse(512, 612, 196, 218, GOLD, 8)
    outlined_ellipse(512, 648, 118, 158, CREAM_FUR, 0)
    # Haunches.
    outlined_ellipse(362, 762, 84, 92, GOLD, 7, rot=0.35)
    outlined_ellipse(662, 762, 84, 92, GOLD, 7, rot=-0.35)
    # Front legs planted straight down into the fluff, paws on top.
    for lx in (442, 582):
        outlined_ellipse(lx, 716, 38, 112, GOLD, 7)
        outlined_ellipse(lx, 822, 52, 34, GOLD_L, 7)
        for toe in (-18, 0, 18):
            thick_line((lx + toe, 806), (lx + toe, 830), 5, INK)
    # Chest fluff ruff.
    fluff_cloud([(512, 520, 52), (462, 540, 40), (562, 540, 40)])

    # Ears: long, darker, floppy.
    outlined_ellipse(352, 392, 62, 138, GOLD_D, 8, rot=0.28)
    outlined_ellipse(672, 392, 62, 138, GOLD_D, 8, rot=-0.28)
    outlined_ellipse(360, 404, 34, 100, GOLD, 0, rot=0.28)
    outlined_ellipse(664, 404, 34, 100, GOLD, 0, rot=-0.28)

    # Head, chin up.
    outlined_ellipse(512, 368, 182, 164, GOLD, 8)
    outlined_ellipse(512, 292, 120, 66, GOLD_L, 0)
    # Muzzle.
    outlined_ellipse(512, 452, 104, 72, CREAM_FUR, 7)
    outlined_ellipse(512, 420, 42, 30, INK, 0)
    ellipse(498, 410, 13, 8, (255, 255, 255))
    # Smug asymmetric smile, one corner lifted higher.
    arc(478, 452, 40, 30, 0.25, 1.75, 8, INK)
    arc(552, 446, 38, 30, 1.35, 2.95, 8, INK)
    thick_line((512, 448), (512, 466), 7, INK)
    # Tongue tip peeking out, unbothered.
    outlined_ellipse(560, 492, 24, 30, PINK, 6, rot=-0.3)
    thick_line((560, 472), (562, 502), 4, CORAL)

    # Eyes: heavy-lidded side-eye, glancing away from the wreckage.
    for ex in (436, 588):
        outlined_ellipse(ex, 356, 34, 38, (255, 255, 255), 6)
        circle(ex - 15, 364, 15, INK)
        circle(ex - 20, 358, 5, (255, 255, 255))
        # Heavy upper lid covering the top of the eye = unbothered calm.
        polygon(ellipse_pts(ex, 340, 36, 26)[:25] +
                [(ex + 36, 344), (ex - 36, 344)], GOLD)
        arc(ex, 344, 36, 30, math.pi * 1.02, math.pi * 1.98, 8, INK)
        thick_line((ex - 34, 344), (ex + 34, 344), 7, INK)
    # Raised innocent brows.
    arc(436, 302, 44, 26, math.pi * 1.12, math.pi * 1.88, 10, INK)
    arc(588, 302, 44, 26, math.pi * 1.12, math.pi * 1.88, 10, INK)
    # Cheek blush.
    ellipse(392, 438, 30, 18, PINK)
    ellipse(632, 438, 30, 18, PINK)

    # Evidence he cannot explain: fluff hat, chin tuft, paw tuft.
    tuft(438, 216, 44)
    tuft(578, 500, 24)
    tuft(442, 792, 26)

    # Airborne tufts still settling.
    for tx, ty, ts in ((262, 352, 30), (760, 330, 34), (180, 500, 26),
                       (848, 486, 28), (330, 250, 24), (700, 238, 22)):
        tuft(tx, ty, ts)

    # Speech bubble: the denial itself.
    polygon([(640, 196), (664, 322), (724, 208)], FLUFF)
    polyline([(640, 196), (664, 322)], 7, INK)
    polyline([(664, 322), (724, 208)], 7, INK)
    outlined_rrect(448, 42, 976, 212, 52, FLUFF, 8)
    text("IT EXPLODED", 712, 98, 46, INK, 8)
    text("BY ITSELF.", 712, 162, 46, CORAL, 8)


def downsample():
    out = bytearray(W * H * 3)
    src = canvas
    for y in range(H):
        r0 = (2 * y) * CW * 3
        r1 = (2 * y + 1) * CW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[j + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            out[j + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    rgb = downsample()
    if len(sys.argv) > 1:
        out = sys.argv[1]
    else:
        out = "/output/entry.png"
        try:
            os.makedirs("/output", exist_ok=True)
        except OSError:
            out = "entry.png"
    size = write_png(out, rgb)
    print(f"wrote {out} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
