#!/usr/bin/env python3
"""Brewed to Perfection: a tiny sleepy owl barista pours a crooked heart.

Pure-stdlib storybook illustration rendered with signed-distance shapes
and analytic anti-aliasing onto a 1024x1024 canvas, encoded as PNG.
"""
import math
import os
import struct
import zlib

W = H = 1024
canvas = bytearray(W * H * 3)


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def put(x, y, col, a):
    if a <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    i = (y * W + x) * 3
    if a >= 1.0:
        canvas[i], canvas[i + 1], canvas[i + 2] = col
    else:
        b = 1.0 - a
        canvas[i] = int(canvas[i] * b + col[0] * a)
        canvas[i + 1] = int(canvas[i + 1] * b + col[1] * a)
        canvas[i + 2] = int(canvas[i + 2] * b + col[2] * a)


def cover(dist):
    """Coverage from a signed distance (negative = inside)."""
    return clamp(0.5 - dist)


def ellipse(cx, cy, rx, ry, col, alpha=1.0, rot=0.0):
    reach = max(rx, ry) + 2
    x0, x1 = max(0, int(cx - reach)), min(W - 1, int(cx + reach))
    y0, y1 = max(0, int(cy - reach)), min(H - 1, int(cy + reach))
    ca, sa = math.cos(rot), math.sin(rot)
    m = min(rx, ry)
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            d = (math.sqrt(u * u + v * v) - 1.0) * m
            if d < 0.5:
                put(x, y, col, cover(d) * alpha)


def circle(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha)


def seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    t = clamp((wx * vx + wy * vy) / (vx * vx + vy * vy or 1.0))
    dx, dy = wx - t * vx, wy - t * vy
    return math.hypot(dx, dy)


def capsule(ax, ay, bx, by, width, col, alpha=1.0):
    r = width / 2.0
    x0 = max(0, int(min(ax, bx) - r - 2))
    x1 = min(W - 1, int(max(ax, bx) + r + 2))
    y0 = max(0, int(min(ay, by) - r - 2))
    y1 = min(H - 1, int(max(ay, by) + r + 2))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            d = seg_dist(x, y, ax, ay, bx, by) - r
            if d < 0.5:
                put(x, y, col, cover(d) * alpha)


def polyline(pts, width, col, alpha=1.0):
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        capsule(ax, ay, bx, by, width, col, alpha)


def bezier(p0, p1, p2, width, col, alpha=1.0, steps=28, taper=0.0):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        s = 1.0 - t
        pts.append((s * s * p0[0] + 2 * s * t * p1[0] + t * t * p2[0],
                    s * s * p0[1] + 2 * s * t * p1[1] + t * t * p2[1]))
    for i, ((ax, ay), (bx, by)) in enumerate(zip(pts, pts[1:])):
        w = width * (1.0 - taper * i / steps)
        capsule(ax, ay, bx, by, w, col, alpha)


def polygon(pts, col, alpha=1.0):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1 = max(0, int(min(xs)) - 2), min(W - 1, int(max(xs)) + 2)
    y0, y1 = max(0, int(min(ys)) - 2), min(H - 1, int(max(ys)) + 2)
    n = len(pts)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            inside = False
            dmin = 1e9
            for i in range(n):
                ax, ay = pts[i]
                bx, by = pts[(i + 1) % n]
                if (ay > y) != (by > y):
                    if x < (bx - ax) * (y - ay) / (by - ay) + ax:
                        inside = not inside
                d = seg_dist(x, y, ax, ay, bx, by)
                if d < dmin:
                    dmin = d
            dist = -dmin if inside else dmin
            if dist < 0.5:
                put(x, y, col, cover(dist) * alpha)


def rounded_rect(x, y, w, h, r, col, alpha=1.0):
    polygon([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
             (x + w - r, y + h), (x + r, y + h), (x, y + h - r),
             (x, y + r)], col, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, col, alpha=1.0, steps=36):
    pts = []
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    polyline(pts, width, col, alpha)


def crooked_heart(cx, cy, scale_x, scale_y, col, alpha=1.0):
    """Parametric heart, deliberately lopsided: fat left lobe, pinched
    right lobe, and a tip that bends sideways like it gave up."""
    pts = []
    for i in range(90):
        t = 2.0 * math.pi * i / 90
        hx = 16.0 * math.sin(t) ** 3
        hy = (13.0 * math.cos(t) - 5.0 * math.cos(2 * t)
              - 2.0 * math.cos(3 * t) - math.cos(4 * t))
        # Asymmetry: stretch the left lobe, squash the right one.
        hx = hx * 1.12 if hx < 0 else hx * 0.78
        # Bend: lower half shears rightwards, so the point flops over.
        bend = clamp((-hy - 2.0) / 14.0) ** 1.5 * 6.5
        pts.append((cx + (hx + bend) * scale_x, cy - hy * scale_y))
    polygon(pts, col, alpha)


def gradient(top, bottom):
    for y in range(H):
        t = y / (H - 1)
        col = bytes(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        row = col * W
        canvas[y * W * 3:(y + 1) * W * 3] = row


# Palette: warm cream cafe, caramel browns, sage-teal apron, terracotta.
CREAM = (250, 231, 199)
PEACH = (244, 205, 160)
WALL_DARK = (226, 178, 128)
WOOD = (146, 96, 58)
WOOD_DARK = (112, 70, 40)
WOOD_LIGHT = (178, 124, 78)
BROWN = (122, 82, 52)
BROWN_DARK = (84, 55, 34)
FEATHER = (160, 112, 72)
FEATHER_LIGHT = (196, 148, 98)
BELLY = (252, 238, 210)
TEAL = (62, 128, 120)
TEAL_DARK = (44, 98, 94)
TEAL_LIGHT = (92, 156, 146)
TERRA = (196, 96, 64)
TERRA_DARK = (158, 72, 46)
TERRA_LIGHT = (222, 128, 92)
COFFEE = (92, 54, 32)
COFFEE_LIGHT = (128, 80, 46)
FOAM = (253, 243, 222)
MILK = (255, 252, 244)
STEEL = (176, 188, 196)
STEEL_DARK = (124, 140, 150)
STEEL_LIGHT = (222, 232, 238)
INK = (52, 36, 26)
ORANGE = (238, 150, 52)
BLUSH = (244, 156, 138)
SKY = (196, 226, 228)
SUN = (255, 226, 156)


def draw_background():
    gradient(CREAM, PEACH)
    # Soft morning glow pooling from the upper left.
    ellipse(210, 210, 360, 320, SUN, alpha=0.35)
    ellipse(210, 210, 220, 195, SUN, alpha=0.35)

    # Arched window, upper left, kept simple so the owl owns the frame.
    rounded_rect(66, 84, 262, 372, 120, WOOD_DARK)
    rounded_rect(82, 100, 230, 340, 104, SKY)
    ellipse(168, 196, 96, 82, SUN, alpha=0.85)
    circle(168, 196, 44, (255, 240, 190))
    ellipse(250, 330, 56, 26, (255, 250, 238), alpha=0.8)
    ellipse(168, 392, 72, 24, (255, 250, 238), alpha=0.65)
    capsule(197, 104, 197, 436, 13, WOOD_DARK)
    capsule(86, 278, 308, 278, 13, WOOD_DARK)
    rounded_rect(52, 440, 290, 24, 10, WOOD)
    # A tiny plant on the sill.
    polygon([(268, 440), (306, 440), (298, 408), (276, 408)], TERRA)
    for dx, dy, rot in ((-16, -26, -0.6), (0, -36, 0.0), (16, -26, 0.6)):
        ellipse(287 + dx, 408 + dy, 10, 24, TEAL, rot=rot)

    # Shelf with three tiny cups, upper right, deliberately quiet.
    rounded_rect(672, 196, 292, 18, 8, WOOD)
    capsule(700, 214, 700, 238, 10, WOOD_DARK)
    capsule(936, 214, 936, 238, 10, WOOD_DARK)
    for i, col in enumerate((TERRA, TEAL, (232, 178, 92))):
        x = 706 + i * 88
        rounded_rect(x, 152, 52, 44, 9, col)
        arc(x + 56, 174, 15, 14, -1.2, 1.2, 7, col)
        ellipse(x + 26, 154, 24, 6, COFFEE)

    # Hanging lamp between window and shelf, warm pool of light.
    capsule(512, 0, 512, 92, 7, INK)
    ellipse(512, 196, 138, 112, SUN, alpha=0.30)
    polygon([(464, 150), (560, 150), (536, 92), (488, 92)], TEAL_DARK)
    ellipse(512, 152, 48, 10, TEAL)
    circle(512, 162, 16, (255, 238, 184))

    # Wooden counter across the lower third.
    polygon([(0, 742), (W, 742), (W, H), (0, H)], WOOD)
    polygon([(0, 712), (W, 712), (W, 752), (0, 752)], WOOD_LIGHT)
    capsule(0, 712, W, 712, 7, WOOD_DARK)
    for x in range(90, W, 170):
        capsule(x, 770, x - 14, 1010, 6, WOOD_DARK, alpha=0.45)
    capsule(0, 880, W, 880, 5, WOOD_DARK, alpha=0.35)
    # Saucer waiting at far left, small storytelling prop.
    ellipse(118, 742, 76, 17, TERRA_DARK)
    ellipse(118, 736, 76, 17, TERRA_LIGHT)
    ellipse(118, 736, 46, 10, TERRA)
    # Scattered coffee beans near the saucer.
    for bx, by, rot in ((228, 752, 0.5), (258, 766, -0.4), (206, 772, 1.1)):
        ellipse(bx, by, 13, 9, COFFEE, rot=rot)
        capsule(bx - 8, by - 3, bx + 8, by + 3, 3, COFFEE_LIGHT)


def draw_owl():
    # Soft shadow where the tiny barista stands on the counter.
    ellipse(392, 756, 205, 26, WOOD_DARK, alpha=0.35)

    # Ear tufts and ruffled feathers sticking out every which way:
    # this owl woke up five minutes ago and it shows.
    polygon([(262, 392), (196, 262), (338, 330)], BROWN_DARK)
    polygon([(262, 386), (216, 288), (326, 334)], FEATHER)
    polygon([(512, 392), (574, 268), (438, 330)], BROWN_DARK)
    polygon([(512, 386), (556, 292), (448, 334)], FEATHER)
    for cx, cy, rot in ((352, 312, -0.5), (392, 300, 0.0), (432, 312, 0.5)):
        ellipse(cx, cy, 17, 44, FEATHER, rot=rot)
        ellipse(cx, cy - 6, 9, 30, FEATHER_LIGHT, rot=rot)
    for cx, cy, rot in ((206, 452, 1.15), (200, 528, 1.35), (212, 606, 1.1),
                         (570, 452, -1.15), (576, 528, -1.35)):
        ellipse(cx, cy, 20, 46, FEATHER, rot=rot)

    # Raised wing reaching up to the milk pitcher (drawn before the
    # body so the shoulder tucks in; the tip reappears past the edge).
    capsule(520, 560, 632, 452, 92, BROWN_DARK)
    capsule(520, 560, 632, 452, 80, FEATHER)
    for i in range(3):
        capsule(560 + i * 26, 528 - i * 26, 592 + i * 26, 500 - i * 26,
                9, BROWN, alpha=0.55)

    # Round fluffy body with a darker storybook outline.
    ellipse(388, 532, 194, 218, BROWN_DARK)
    ellipse(388, 528, 186, 210, FEATHER)
    ellipse(388, 452, 168, 150, FEATHER_LIGHT, alpha=0.55)
    # Scalloped chest feathers peeking above the apron bib.
    for cx in (322, 362, 402, 442):
        arc(cx, 500, 24, 18, 0.15, math.pi - 0.15, 6, BROWN, alpha=0.5)
    ellipse(388, 622, 122, 126, BELLY)

    # Cafe apron: bib, neck straps, waist tie, pocket with a spoon.
    capsule(332, 452, 312, 516, 17, TEAL_DARK)
    capsule(444, 452, 464, 516, 17, TEAL_DARK)
    polygon([(300, 502), (476, 502), (512, 742), (264, 742)], TEAL_DARK)
    polygon([(308, 510), (468, 510), (500, 734), (276, 734)], TEAL)
    polygon([(308, 510), (388, 510), (388, 734), (276, 734)],
            TEAL_LIGHT, alpha=0.35)
    capsule(276, 606, 500, 606, 13, TEAL_DARK)
    circle(388, 606, 13, TEAL_DARK)
    ellipse(350, 632, 26, 13, TEAL_DARK, rot=0.6)
    ellipse(426, 632, 26, 13, TEAL_DARK, rot=-0.6)
    rounded_rect(298, 656, 84, 62, 12, TEAL_DARK)
    rounded_rect(306, 664, 68, 46, 9, TEAL_LIGHT)
    crooked_heart(340, 690, 0.85, 0.85, FOAM, alpha=0.9)
    circle(330, 540, 8, FOAM)
    circle(446, 540, 8, FOAM)

    # Other wing stretched right across the apron to steady the mug:
    # total concentration, zero coordination.
    # Tapered teardrop wing, fat at the shoulder, narrow at the tip.
    polygon([(262, 570), (400, 622), (540, 688), (568, 714),
             (542, 738), (398, 692), (278, 660), (238, 614)], BROWN_DARK)
    polygon([(270, 580), (402, 630), (536, 694), (558, 714),
             (536, 730), (400, 684), (286, 652), (250, 614)], FEATHER)
    ellipse(292, 616, 42, 38, FEATHER_LIGHT, alpha=0.7, rot=0.4)
    for i in range(3):
        bezier((322 + i * 64, 632 + i * 24), (356 + i * 64, 640 + i * 24),
               (388 + i * 64, 630 + i * 24), 8, BROWN, alpha=0.55)
        arc(340 + i * 64, 618 + i * 24, 26, 17, 0.3, math.pi - 0.3, 6,
            FEATHER_LIGHT, alpha=0.65)
    ellipse(558, 716, 28, 20, FEATHER_LIGHT, rot=0.35)

    # Little orange feet gripping the counter edge.
    for fx in (318, 458):
        ellipse(fx, 750, 40, 15, ORANGE)
        for dx in (-24, 0, 24):
            capsule(fx + dx, 744, fx + dx * 1.25, 760, 11, ORANGE)
            capsule(fx + dx, 744, fx + dx * 1.25, 758, 5, (214, 118, 34))

    # Heart-shaped facial disc.
    ellipse(316, 420, 86, 92, BELLY)
    ellipse(460, 420, 86, 92, BELLY)
    polygon([(300, 470), (476, 470), (388, 552)], BELLY)

    # Blush: embarrassed in advance about the latte art.
    ellipse(262, 492, 34, 19, BLUSH, alpha=0.75, rot=0.25)
    ellipse(514, 492, 34, 19, BLUSH, alpha=0.75, rot=-0.25)

    # LEFT eye: half-shut under a heavy droopy lid, lashes sagging.
    ellipse(318, 416, 54, 58, (255, 255, 255))
    circle(332, 440, 27, (96, 58, 34))
    circle(336, 444, 14, INK)
    circle(344, 436, 6, (255, 255, 255))
    ellipse(318, 388, 58, 46, FEATHER_LIGHT)
    ellipse(318, 378, 52, 36, FEATHER, alpha=0.22)
    # Sagging lid line: a tired hammock curve, not an angry slash.
    bezier((264, 408), (318, 452), (372, 406), 8, BROWN_DARK)
    for lx, ly in ((286, 430), (318, 440), (350, 428)):
        capsule(lx, ly, lx - 3, ly + 14, 6, BROWN_DARK)
    # Faint droopy brow above the sleepy eye, ends melting downward.
    bezier((272, 350), (318, 338), (362, 354), 8, BROWN, alpha=0.75)

    # RIGHT eye: wide open and earnest, locked onto the mug below.
    ellipse(460, 416, 56, 62, (255, 255, 255))
    circle(478, 438, 31, (96, 58, 34))
    circle(484, 444, 16, INK)
    circle(494, 432, 8, (255, 255, 255))
    circle(470, 456, 4, (255, 255, 255))
    arc(460, 412, 58, 64, math.pi * 1.08, math.pi * 1.92, 10, BROWN_DARK)
    for lx, ly in ((508, 378), (520, 398)):
        capsule(lx, ly, lx + 16, ly - 12, 7, BROWN_DARK)
    # Raised, trying-so-hard brow.
    bezier((412, 338), (462, 318), (510, 340), 11, BROWN_DARK)

    # Tiny beak, slightly open, tongue-tip of concentration.
    polygon([(362, 472), (414, 472), (388, 502)], ORANGE)
    polygon([(372, 500), (404, 500), (388, 518)], (214, 118, 34))
    ellipse(388, 506, 10, 6, (240, 140, 150))

    # Two sleepy z's drifting off the droopy side.
    for zx, zy, s, a in ((150, 540, 34, 0.85), (104, 478, 24, 0.6)):
        polyline([(zx, zy), (zx + s, zy), (zx, zy + s), (zx + s, zy + s)],
                 10, TEAL_DARK, alpha=a)


def draw_mug_and_pour():
    # Oversized mug in the foreground: the owl is tiny, the task is not.
    ellipse(738, 922, 224, 30, WOOD_DARK, alpha=0.35)
    ellipse(738, 912, 216, 30, TERRA_DARK)
    ellipse(738, 904, 216, 30, TERRA_LIGHT)
    ellipse(738, 904, 150, 19, TERRA)

    # Handle on the owl's side, where the stretched wing is holding on.
    arc(566, 768, 56, 76, math.pi * 0.5, math.pi * 1.5, 40, TERRA_DARK)
    arc(566, 768, 56, 76, math.pi * 0.5, math.pi * 1.5, 27, TERRA)

    # Mug body with a soft left highlight and darker foot.
    polygon([(548, 646), (922, 646), (888, 908), (582, 908)], TERRA_DARK)
    polygon([(560, 646), (910, 646), (878, 896), (592, 896)], TERRA)
    polygon([(560, 646), (648, 646), (636, 896), (592, 896)],
            TERRA_LIGHT, alpha=0.55)
    polygon([(830, 646), (910, 646), (878, 896), (822, 896)],
            TERRA_DARK, alpha=0.45)
    ellipse(735, 892, 143, 20, TERRA_DARK, alpha=0.7)
    # A cheerful stripe and one brave foam drip escaping down the side.
    polygon([(568, 800), (902, 800), (896, 836), (574, 836)], FOAM,
             alpha=0.9)
    capsule(858, 664, 850, 742, 17, FOAM)
    circle(849, 756, 13, FOAM)

    # Coffee surface, tilted toward the viewer so the gag is readable.
    ellipse(735, 646, 182, 57, TERRA_DARK)
    ellipse(735, 642, 182, 57, TERRA_LIGHT)
    ellipse(735, 644, 164, 48, COFFEE)
    ellipse(700, 632, 118, 32, COFFEE_LIGHT, alpha=0.55)

    # THE crooked heart: one fat lobe, one pinched lobe, flopped tip,
    # and a drip making a break for the rim. Earnest effort, tragic art.
    crooked_heart(728, 648, 4.3, 2.7, COFFEE_LIGHT, alpha=0.8)
    crooked_heart(724, 644, 4.3, 2.7, FOAM)
    circle(838, 668, 11, FOAM)
    circle(866, 680, 7, FOAM)
    arc(628, 624, 30, 11, 2.6, 5.6, 6, FOAM, alpha=0.8)

    # Wing-tip feathers gripping the handle, over the ceramic.
    ellipse(556, 716, 36, 25, FEATHER, rot=0.35)
    ellipse(548, 710, 24, 15, FEATHER_LIGHT, rot=0.35)
    for dx in (-14, 4, 22):
        capsule(556 + dx, 706, 550 + dx, 730, 7, BROWN, alpha=0.6)

    # Thin milk stream arcing from spout to the heart's crooked dip.
    bezier((756, 428), (792, 528), (742, 640), 15, MILK, taper=0.3)
    bezier((752, 428), (784, 528), (738, 638), 6, (255, 255, 255),
           taper=0.3)
    for dx, dy, r in ((-24, 4, 9), (22, 2, 8), (-8, -8, 7), (12, -10, 6)):
        circle(742 + dx, 642 + dy, r, FOAM)
    # Stray droplets: aim is aspirational.
    for dx, dy, r in ((66, 566, 7), (96, 612, 6), (-52, 590, 6),
                      (128, 660, 7)):
        circle(742 + dx, dy, r, MILK, alpha=0.9)

    # Steel milk pitcher, tilted hard, gripped by the raised wing.
    arc(606, 452, 42, 52, math.pi * 0.45, math.pi * 1.55, 17, STEEL_DARK)
    polygon([(592, 424), (722, 386), (704, 510), (618, 534)], STEEL_DARK)
    polygon([(600, 420), (714, 386), (696, 500), (624, 524)], STEEL)
    polygon([(600, 420), (646, 408), (640, 516), (624, 524)],
            STEEL_LIGHT, alpha=0.8)
    polygon([(714, 386), (764, 420), (706, 444)], STEEL)
    polygon([(714, 386), (764, 420), (728, 424)], STEEL_LIGHT)
    ellipse(657, 404, 74, 25, STEEL_DARK, rot=-0.42)
    ellipse(657, 402, 62, 19, MILK, rot=-0.42)
    ellipse(640, 398, 34, 11, (255, 255, 255), rot=-0.42)
    # Feather fingers wrapped over the pitcher handle.
    for i, (fx, fy) in enumerate(((596, 428), (588, 458), (596, 488))):
        ellipse(fx, fy, 24, 13, FEATHER, rot=0.45 - i * 0.3)
        ellipse(fx - 3, fy - 2, 15, 7, FEATHER_LIGHT, rot=0.45 - i * 0.3)

    # Steam curls rising past the lamp light.
    for sx, phase in ((848, 0.0), (896, 1.4)):
        pts = []
        for i in range(25):
            t = i / 24
            pts.append((sx + 22 * math.sin(phase + t * 5.2),
                        612 - t * 150))
        polyline(pts, 11, (255, 250, 240), alpha=0.55)

    # Milk splashes puddled on the counter: evidence.
    ellipse(606, 930, 62, 13, MILK, alpha=0.9)
    ellipse(884, 938, 48, 11, MILK, alpha=0.85)
    for dx, dy, r in ((-84, 918, 8), (96, 922, 7), (-40, 946, 6)):
        circle(738 + dx, dy, r, MILK, alpha=0.9)


def save_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += canvas[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw_background()
    draw_owl()
    draw_mug_and_pour()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    save_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
