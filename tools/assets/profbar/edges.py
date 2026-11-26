"""The fill edge strips: what rides on the leading edge of the fill (a glow line, sparks, and each profession's prop: the
needle, the pick, the bandage roll, the ladle, a dust puff, a bobber ripple) and the skill up bursts.

A strip is EW x 18 transparent texels with the fill edge at column AX: columns left of AX lie over the fill, columns from AX on
over the dim track. The game seats one strip texture at the edge and crops it to the bar. Ported from compose() in
mockups/profession-skill-bar-8bit-r2-2026-11-25.html; coordinates are the mockup's with the 1 px frame removed."""

import math

from lib import GOLD, INK, NF, PL, TAU, WHITE, Img, clamp, dith, fl, frac, hash_, hexc, jround, rng
from scenes import LN, oil_level

EW, EH = 96, 18        # strip size in texels
AX = 48                # the fill edge column
CY = 9                 # the mockup's cy (its oy + 10) in strip rows

sin, cos = math.sin, math.cos
EN = PL(["#07030e", "#14082a", "#24104a", "#3d1a80", "#6d32c8", "#a855f7", "#ff4dd8", "#ffc4f0"])
LW = PL(["#07030e", "#1a0e08", "#34190c", "#5c2e14", "#8a4a1e", "#b8702e", "#e0a060", "#ffe0b0"])
SK = PL(["#07030e", "#101420", "#1c2434", "#2e3a50", "#4c5a74", "#7a88a4", "#b4c0d8", "#eef4ff"])
TL = EN
GN = hexc("#39ff14")

# n, vx, vy, g, lf, cols, flags: the spark table of the mockup, one row per profession key
SPARKS = {
    "T": (12, (2, 16), (-7, 7), 0, (0.3, 0.5), [WHITE, TL[6], TL[7]], "stitch"),
    "B": (16, (8, 28), (-12, -2), 24, (0.25, 0.5), [WHITE, hexc("#ffe27a"), hexc("#ffa028"), hexc("#ff5a14")], "big"),
    "H": (9, (-4, 12), (-9, -2), -6, (0.4, 0.7), [hexc("#ecffb0"), hexc("#a6f070"), hexc("#52c84a")], ""),
    "A": (9, (0, 8), (-14, -4), 0, (0.3, 0.55), [hexc("#d8ffe8"), hexc("#39ff9a"), hexc("#14b890")], ""),
    "F": (7, (4, 12), (-10, -4), 26, (0.3, 0.5), [WHITE, hexc("#8aeeff"), hexc("#22c0e0")], "ripple"),
    "E": (20, (3, 24), (-9, 9), 3, (0.4, 0.7), [WHITE, EN[7], EN[6], EN[5]], "puff"),
    "G": (16, (2, 22), (-20, -6), 42, (0.3, 0.55), [WHITE, hexc("#22e0ff"), hexc("#ff4dd8"), hexc("#39ff9a")], "big surf"),
    "L": (6, (3, 12), (-6, -1), 8, (0.3, 0.5), [WHITE, LW[7], LW[6]], "needle"),
    "M": (0, (0, 1), (0, 1), 0, (0.3, 0.5), [WHITE], "mine"),
    "S": (9, (4, 12), (-8, -1), -3, (0.4, 0.7), [WHITE, SK[7], SK[6]], ""),
    "K": (10, (0, 10), (-12, -3), 16, (0.3, 0.5), [hexc("#fff0a8"), hexc("#ffb648"), hexc("#d08030")], "ladle"),
    "I": (6, (0, 10), (-9, -2), -4, (0.4, 0.7), [WHITE, hexc("#efe4c4"), GN], "roll"),
}


def _rc(im, x, y, w, h, c):
    for j in range(h):
        for i in range(w):
            im.P(jround(x + i), jround(y + j), c)


def edge_frame(key, acc, accL, f):
    """One frame of the loop strip for profession `key` (the mockup's letter), f in 0..23."""
    im = Img(EW, EH)
    T = f / NF
    hx = AX
    im.R(AX - 1, 0, 1, EH, WHITE)
    im.R(AX - 2, 0, 1, EH, acc)
    lift = 2 if f % 4 < 2 else 0
    for i, a in enumerate([0.8, 0.55, 0.38, 0.24, 0.14]):
        for y in range(EH):
            im.DP(AX - 3 - i, y, acc, a * (1 if i < 2 + lift else 0.5))
    for i, a in enumerate([0.5, 0.25]):
        for y in range(EH):
            im.DP(AX + i, y, acc, a)
    n, vx, vy, g, lf, cols, flags = SPARKS[key]
    flags = flags.split()
    if "surf" in flags:
        n = 0   # Engineering's splash is its own strip (splash_frame), seated on the oil surface at the fill edge in the game
    r = rng(900 + ord(key))
    scy = CY
    for i in range(n):
        ph = r()
        life = lf[0] + r() * (lf[1] - lf[0])
        sx = vx[0] + r() * (vx[1] - vx[0])
        sy = vy[0] + r() * (vy[1] - vy[0])
        cs = r()
        age = frac(T - ph)
        if age >= life:
            continue
        u = age / life
        x = AX + sx * u
        y = scy + sy * u + g * u * u * 0.5
        col = cols[min(len(cols) - 1, fl(u * len(cols)))]
        if y < 0 or y > EH - 1:
            continue
        im.DP(x, y, col, (1 - u) / 0.3 if u > 0.7 else 1)
        if "big" in flags and cs > 0.5:
            im.DP(x + 1, y, col, 0.6)
        if "stitch" in flags and i % 2 == 0:
            im.DP(x + 1, y, col, 0.7)
    if "needle" in flags:
        p = cos(TAU * T * 3)
        tip_y = CY + 4 * p
        nx = hx + 3
        for k in range(8):
            xp = hx + 7 + k * 8
            im.P(xp, CY, INK)
            im.P(xp, CY - 1, hexc("#b8702e"))
            im.P(xp - 1, CY, hexc("#5c2e14"))
        top_y = tip_y - 6
        eye_x = nx + 11
        slack = 0 if p > 0.3 else 2.5
        for i in range(17):
            t = i / 16
            x = hx - 4 + (eye_x - (hx - 4)) * t
            y = CY + (top_y - CY) * t + slack * sin(math.pi * t) * (1 - t)
            if 0 <= y < EH:
                im.P(x, y, hexc("#ffe0b0"))
                if p < 0.3 and y + 1 < EH:
                    im.P(x, y + 1, hexc("#b8702e"))
        for k in range(13):
            c = WHITE if k == 0 else hexc("#e8eeff") if k < 4 else hexc("#a8b4d0")
            x, y = nx + k * 0.9, tip_y - k * 0.5
            for ddx in (0, 1):
                if 0 <= y < EH:
                    im.P(x + ddx, y, hexc("#56668c") if ddx else c)
        ey = tip_y - 6
        if 0 <= ey < EH:
            im.P(nx + 11, ey, INK)
            im.P(nx + 11, ey + 1, INK)
    if "mine" in flags:
        beat = frac(T * 3)
        hold = 0.66
        q = 0 if beat < 0.55 else (beat - 0.55) / (hold - 0.55) if beat < hold else 1 if beat < 0.8 else 1 - (beat - 0.8) / 0.2
        ax_, ay_ = hx - 10, CY - 9
        px = ax_ + (hx - ax_) * q
        py = ay_ + (CY - ay_) * q + (sin(T * TAU * 3) * 0.6 if q == 0 else 0)
        im.line(px - 13, py - 10, px, py, hexc("#8a4a1e"))
        im.line(px - 13, py - 9, px, py + 1, hexc("#5c2e14"))
        im.line(px - 2, py - 4, px + 2, py + 3, hexc("#8d93a6"))
        im.line(px - 1, py - 4, px + 3, py + 3, hexc("#ccced7"))
        im.P(px + 3, py + 3, WHITE)
        im.P(px + 2, py + 4, WHITE)
        ca = frac(T * 3 - hold)
        if ca < 0.34:
            if ca < 0.1:
                for k in range(-4, 5):
                    im.P(hx + k, CY, WHITE)
                    im.P(hx, CY + k, WHITE)
                im.R(hx - 1, CY - 1, 3, 3, hexc("#fff3b0"))
            length = 2 + ca * 30
            for i, (dx, dy) in enumerate([(1, 0), (1, 0.8), (1, -0.8), (0.7, 1.4), (0.7, -1.4), (0, 1), (0, -1)]):
                ln = length * (0.6 + 0.4 * hash_(i + 700))
                im.line(hx, CY, hx + dx * ln, CY + dy * ln, hexc("#ffd23f") if i % 3 == 0 else INK)
            for i in range(12):
                cvx, cvy = -4 + hash_(i + 710) * 30, -24 + hash_(i + 720) * 14
                t = ca * 2.2
                x, y = hx + cvx * t, CY + cvy * t + 60 * t * t
                ore = hash_(i + 730) > 0.55
                c = [hexc("#ffd23f"), hexc("#c0702a"), hexc("#22e0ff")][i % 3] if ore else hexc("#8a7a80")
                sh = (f + i) % 3
                if 0 <= y < EH:
                    im.P(x, y, c)
                    if sh != 1:
                        im.P(x + 1, y, c)
                    if sh == 0:
                        im.P(x, y + 1, c)
            rr = 2 + ca * 20
            for dy in range(-8, 9):
                for dx in range(-6, 11):
                    d = math.hypot(dx * 0.8, dy)
                    if rr - 3 < d < rr and dith(dx + 40, dy + 40, 0.45 * (1 - ca / 0.34)):
                        im.P(hx + 2 + dx, CY + dy, hexc("#8a7a80"))
    if "roll" in flags:
        rr = 8
        for dy in range(-9, 10):
            for dx in range(-9, 10):
                d = math.hypot(dx, dy)
                if d > rr + 1:
                    continue
                if d > rr:
                    c = LN[1]
                elif d > rr - 1.1:
                    c = LN[3]
                elif d < 1.6:
                    c = LN[0]
                else:
                    a = math.atan2(dy, dx)
                    sp = 2.4
                    w = (((d + a / TAU * sp - T * sp * 2) % sp) + sp) % sp
                    c = (LN[7] if dx + dy < -2 else LN[6]) if w < 1.2 else (LN[5] if dx + dy < -2 else LN[4])
                    if w < 0.35:
                        c = LN[3]
                im.P(hx + dx, CY + dy, c)
    if "ladle" in flags:
        lx = hx + 2
        a = TAU * T * 3
        bx, by = lx + 3 * cos(a), 10 + 2 * sin(a)
        for i in range(22):
            gg = -a + i * TAU / 22
            if dith(i, 1, 0.75):
                im.P(bx + 7 * cos(gg), by + 3.4 * sin(gg), hexc("#fff0a8") if i % 2 else hexc("#ffb648"))
        im.line(bx + 2, by - 2, bx + 16, 0, hexc("#8a4a1e"))
        im.line(bx + 2, by - 1, bx + 16, 1, hexc("#5c2e14"))
        _rc(im, bx - 3, by - 1, 7, 1, hexc("#ccced7"))
        _rc(im, bx - 3, by, 7, 2, hexc("#56668c"))
        _rc(im, bx - 2, by + 2, 5, 1, hexc("#2e3a58"))
        _rc(im, bx - 2, by, 5, 1, hexc("#a8581e"))
    if "puff" in flags:
        pr = 6 + (2 if f % 6 < 3 else 0)
        px0 = hx + 2
        for dy in range(-pr, pr + 1):
            for dx in range(-pr, pr + 5):
                d = math.hypot(dx * 0.7, dy * 1.3)
                if d < pr and dith(dx + 30, dy + 30, (1 - d / pr) * 0.55):
                    im.P(px0 + dx, CY + dy, acc if (dx + dy + f) % 3 == 0 else EN[5])
    if "ripple" in flags:
        for q in range(3):
            u = frac(T + q / 3)
            rr = 2 + u * 9
            a = 1 - u
            for dy in range(-5, 6):
                dx = jround(math.sqrt(max(0, rr * rr - dy * dy * (rr * rr / 36))) * 0.55)
                if dith(dy + 20, q, a):
                    im.P(AX + dx, CY + dy, accL)
    return im


SW, SH, SB = EW, 36, 18   # the splash strip: 96 x 36 with the oil surface on row 18


def splash_frame(f):
    """Engineering: the splash that leaves the oil at the fill edge, frame f of the loop. Drawn relative to the surface (row
    SB), so the game can seat the strip on the live surface height at the fill edge."""
    im = Img(SW, SH)
    T = f / NF
    n, vx, vy, g, lf, cols, flags = SPARKS["G"]
    r = rng(900 + ord("G"))
    for i in range(n):
        ph = r()
        life = lf[0] + r() * (lf[1] - lf[0])
        sx = vx[0] + r() * (vx[1] - vx[0])
        sy = vy[0] + r() * (vy[1] - vy[0])
        cs = r()
        age = frac(T - ph)
        if age >= life:
            continue
        u = age / life
        x = AX + sx * u
        y = SB + sy * u + g * u * u * 0.5
        col = cols[min(len(cols) - 1, fl(u * len(cols)))]
        im.DP(x, y, col, (1 - u) / 0.3 if u > 0.7 else 1)
        if cs > 0.5:
            im.DP(x + 1, y, col, 0.6)
    return im


def burst_frame(key, acc, k, gold=False):
    """Skill up frame k (0..8, 125 ms each) for profession `key`: the 16 particle burst, plus (not gold) the profession's own
    skill up moment: the needle flash, the thrown chunk of ore, the bandage snap, the chunk flipped out of the pot."""
    im = Img(EW, EH)
    up_age = k * 125 + 62
    if up_age < 900:
        u = up_age / 900
        cols = [WHITE, GOLD] if gold else [WHITE, acc]
        for i in range(16):
            a = TAU * i / 16 + hash_(i + 5) * 0.4
            rr = 6 + hash_(i + 9) * 12
            im.DP(AX + cos(a) * rr * u * 1.4, CY + sin(a) * rr * u * 0.8 + 7 * u * u, cols[i % 2], 1 - u)
    if gold:
        return im
    hx = AX
    if key == "L" and k < 4:
        flip = k % 2 == 0
        im.R(hx - 5, CY, 6, 1, WHITE)
        im.R(hx - 5, CY - 1, 6, 1, WHITE if flip else hexc("#ffe0b0"))
        im.P(hx - 2, CY - 3, WHITE)
        im.P(hx - 2, CY + 2, WHITE)
        im.P(hx - 6, CY, WHITE)
        im.P(hx + 1, CY, WHITE)
    if key == "M" and k < 9:
        t = up_age / 1000
        x = hx + 4 + 34 * t
        y = CY - 6 + (-16 * t + 46 * t * t)
        for dy in range(6):
            for dx in range(6):
                im.P(x + dx, y + dy, hexc("#c0b0b0") if dx + dy < 4 else (GOLD if dx > 2 and dy > 2 else hexc("#5a4e58")))
    if key == "I" and k < 4:
        rr = 8
        for x in range(hx - 30, hx - rr):
            im.P(x, CY, WHITE if k % 2 else LN[7])
        im.P(hx - rr - 3, CY - 3, WHITE)
        im.P(hx - rr - 3, CY + 3, WHITE)
    if key == "K" and k < 9:
        lx = hx + 2
        t = clamp(up_age / 900)
        cx2, cy3 = lx + 4 + 22 * t, 8 - 13 * sin(math.pi * t)
        _rc(im, cx2, cy3, 6, 4, hexc("#a8583c"))
        _rc(im, cx2, cy3, 6, 1, hexc("#d89070"))
        _rc(im, cx2 + 1, cy3 + 2, 2, 1, hexc("#6a3220"))
    return im
