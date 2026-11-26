"""The twelve profession scenes: a 441 x 18 dithered picture per frame, 24 frames, periodic in T = f / 24.

Ported from the approved mockup (mockups/profession-skill-bar-8bit-r2-2026-11-25.html, V.T ... V.I). A scene is
base(x, y, T) -> colour for every pixel, then top(S, T, buf) draws the particles and props over it (S puts one pixel).
Nits fixed in the port: Engineering is calmer at 1x (fewer, bigger cogs, no spoke
cut outs, softer tooth highlights, dimmed under the oil), Cooking is brighter and denser at the left end (the part a
1/75 fill shows), First Aid carries its own lower maxed gain (see PROFS in bake.py)."""

import math

from lib import (AMBER, GOLD, H, INK, NF, PL, TAU, W, WHITE, breathe, clamp, dith, fl, frac, h2, hash_, hexc, jround,
                 mix, plist, rng, rp, tn)

sin, cos = math.sin, math.cos
IN, IH = W, H
SNAP = 0   # Engineering: the skill up snap, 0 none, 1 and 2 the two half tooth steps (set by render)


def _scene(name, acc, accL, base, top):
    return {"name": name, "acc": acc, "accL": accL, "base": base, "top": top}


# --- Tailoring: loom threads ---------------------------------------------------------------------------------------
def tailoring():
    TL = PL(["#07030e", "#14082a", "#24104a", "#3d1a80", "#6d32c8", "#a855f7", "#ff4dd8", "#ffc4f0"])
    CY = hexc("#22e0ff")
    TH = [{"p": 147, "a": 3.4, "y0": 6, "c": TL[6], "c2": TL[4], "d": 1},
          {"p": 147, "a": 2.4, "y0": 12, "c": CY, "c2": hexc("#0e6a8a"), "d": -1},
          {"p": 49, "a": 1.4, "y0": 9, "c": TL[5], "c2": None, "d": 1, "far": True}]
    LINT = plist(11, 34, 2, 18, [0.5, 0.9])

    def base(x, y, T):
        v = 0.36 + 0.42 * (x / IN) + 0.3 * (tn(x / 6 + T * 4, y / 3, 4, 6, 3) - 0.5)
        rb = max(0, sin(TAU * ((x - y * 3) / 90 - T)))
        v += 0.16 * rb * rb
        rb2 = max(0, sin(TAU * ((x + y * 2) / 46 + T * 2)))
        v += 0.07 * rb2
        if (((x - y - fl(T * 12)) % 6) + 6) % 6 == 0:
            v -= 0.1
        if (((x + y - fl(T * 12)) % 6) + 6) % 6 == 0:
            v += 0.08
        return rp(TL, v, x, y)

    def top(S, T, buf):
        for t in TH:
            for x in range(IN):
                yc = t["y0"] + t["a"] * sin(TAU * (x / t["p"] - t["d"] * T))
                if t.get("far") and (x & 1):
                    continue
                S(x, jround(yc), t["c"])
                if t["c2"]:
                    S(x, jround(yc) + 1, t["c2"])
        for e in LINT:
            age = frac(T - e["ph"])
            if age >= e["lf"]:
                continue
            u = age / e["lf"]
            x = e["x"] + 8 * u + 2 * sin(TAU * (u + e["sw"]))
            y = 17 - 17 * u
            a = u / 0.15 if u < 0.15 else (1 - u) / 0.4 if u > 0.6 else 1
            if dith(fl(x), fl(y), a):
                S(x, y, TL[7] if e["c"] > 0.5 else TL[6])
        if 0.35 <= T < 0.55:
            u = (T - 0.35) / 0.2
            hx = u * (IN + 20) - 10
            for k in range(8):
                S(hx - k, 3 + k * 0.6, WHITE if k < 2 else TL[7] if k < 5 else TL[6])
            S(hx + 1, 3, WHITE)
            S(hx, 2, TL[7])
            S(hx, 4, TL[7])
            S(hx + 2, 3, TL[7])
    return _scene("Tailoring", TL[6], TL[7], base, top)


# --- Blacksmithing: forge heat -------------------------------------------------------------------------------------
def blacksmithing():
    HT = PL(["#07030e", "#1a0814", "#3a0c18", "#7a1416", "#c02a14", "#ff5a14", "#ffa028", "#ffe27a", "#fff6c8"])
    EM = plist(21, 70, 6, 18, [0.5, 0.9])

    def base(x, y, T):
        yy = y / 17
        v = 0.12 + 0.58 * math.pow(yy, 1.1) * (0.62 + 0.38 * x / IN)
        v += 0.5 * (tn(x / 7, (y + T * 18) / 3, 64, 6, 5) - 0.3) * (yy + 0.3) + 0.2 * (tn(x / 15, (y + T * 18) / 5, 30, 6, 8) - 0.4)
        if y < 4:
            v -= 0.2 * (1 - y / 4)
        return rp(HT, v, x, y)

    def top(S, T, buf):
        for e in EM:
            age = frac(T - e["ph"])
            if age >= e["lf"]:
                continue
            u = age / e["lf"]
            x = e["x"] + 6 * u + 2.4 * sin(TAU * (e["k"] * u * 0.5 + e["sw"]))
            y = 17 - 16 * u
            col = HT[min(8, 5 + fl(u * 3.5))]
            a = u / 0.12 if u < 0.12 else (1 - u) / 0.38 if u > 0.62 else 1
            if dith(fl(x), fl(y), a):
                S(x, y, col)
                if e["big"]:
                    S(x + 1, y, HT[5])
    return _scene("Blacksmithing", hexc("#ffa028"), hexc("#ffe27a"), base, top)


# --- Herbalism: glade ----------------------------------------------------------------------------------------------
def herbalism():
    GR = PL(["#04100a", "#06200f", "#0b3a1c", "#14602a", "#25913a", "#52c84a", "#a6f070", "#ecffb0"])
    LV = plist(31, 9, 0, 1, [0.7, 1])
    PO = plist(32, 20, 1, 16, [0.4, 0.8])
    FF = [[60, 6], [150, 10], [240, 5], [330, 11], [410, 7]]

    def base(x, y, T):
        b = max(0, sin(TAU * ((x + y * 1.4) / 70 - T)))
        v = 0.22 + 0.36 * (x / IN) + 0.1 * (1 - y / 17) + 0.3 * b * b * b * (1 - y / 22) + 0.14 * (breathe(x / 9, y / 4, 50, 6, T, 9) - 0.5)
        return rp(GR, v, x, y)

    def top(S, T, buf):
        for x in range(IN):
            h = 2 + fl(hash_(fl(x / 2)) * 5) + jround(sin(TAU * (x / 37 + T)))
            for y in range(17 - h, 18):
                S(x, y, GR[3] if y == 17 - h else GR[0])
        for e in LV:
            age = frac(T - e["ph"])
            if age >= e["lf"]:
                continue
            u = age / e["lf"]
            x = e["x"] + 30 * u + 3 * sin(TAU * (2 * u + e["sw"]))
            y = -1 + 19 * u
            S(x, y, AMBER if e["c"] > 0.8 else GR[6])
            S(x + 1, y + 1, GR[5])
        for e in PO:
            age = frac(T - e["ph"])
            if age >= e["lf"]:
                continue
            u = age / e["lf"]
            x, y = e["x"] + 14 * u, e["y"] - 4 * u
            if sin(TAU * (3 * u + e["sw"])) > -0.2:
                S(x, y, hexc("#fff3a0") if e["c"] > 0.5 else GR[7])
        for i, f in enumerate(FF):
            ph = i / 5
            pu = 0.5 + 0.5 * sin(TAU * (2 * T + ph))
            if pu < 0.55:
                continue
            x, y = f[0] + 3 * cos(TAU * (T + ph)), f[1] + 2 * sin(TAU * (T + ph))
            S(x, y, hexc("#f4ff7a"))
            if pu > 0.85:
                S(x - 1, y, GR[6])
                S(x + 1, y, GR[6])
                S(x, y - 1, GR[6])
                S(x, y + 1, GR[6])
    return _scene("Herbalism", hexc("#a6f070"), hexc("#ecffb0"), base, top)


# --- Alchemy: bubbling brew ----------------------------------------------------------------------------------------
def alchemy():
    AL = PL(["#07030e", "#10062a", "#1c0c52", "#2c1678", "#0e6a5a", "#14b890", "#39ff9a", "#d8ffe8"])
    BU = []
    r = rng(41)
    for i in range(56):
        x = r() * IN
        ph = r()
        lf = 0.45 + r() * 0.5
        sw = r()
        BU.append({"x": x, "r": [1, 2, 2, 3, 3][i % 5], "ph": ph, "lf": lf, "sw": sw})

    def base(x, y, T):
        warp = 6 * sin(TAU * (T + y / 18))
        v = 0.3 + 0.46 * (x / IN) + 0.1 * (y / 17) + 0.36 * (breathe((x + warp) / 12, y / 4, 40, 6, T, 13) - 0.5)
        if y < 3:
            v += 0.12 * (1 - y / 3) * breathe(x / 10, y, 50, 4, T, 17)
        return rp(AL, v, x, y)

    def top(S, T, buf):
        for b in BU:
            age = frac(T - b["ph"])
            if age >= b["lf"]:
                continue
            u = age / b["lf"]
            x = b["x"] + 2 * sin(TAU * (2 * u + b["sw"]))
            rr = b["r"]
            y = 18 + rr - (18 + 2 * rr) * u
            c = AL[7] if b["sw"] > 0.5 else AL[6]
            if rr == 1:
                S(x, y, AL[7])
            else:
                o = [[-1, 0], [1, 0], [0, -1], [0, 1]] if rr == 2 else [[-2, -1], [-2, 0], [-2, 1], [2, -1], [2, 0], [2, 1], [-1, -2], [0, -2], [1, -2], [-1, 2], [0, 2], [1, 2]]
                for dx, dy in o:
                    S(x + dx, y + dy, c)
                S(x - 1, y - 1, WHITE)
    return _scene("Alchemy", hexc("#39ff9a"), hexc("#d8ffe8"), base, top)


# --- Fishing: tide -------------------------------------------------------------------------------------------------
def fishing():
    SE = PL(["#030a1e", "#06183a", "#0a2c5e", "#0e4a8a", "#1488b8", "#22c0e0", "#8aeeff", "#e8fcff"])
    BB = plist(51, 16, 3, 18, [0.5, 0.9])

    def base(x, y, T):
        v = 0.52 - 0.4 * (y / 17) + 0.12 * (x / IN) + 0.06 * (breathe(x / 10, y / 5, 50, 4, T, 19) - 0.5)
        n = breathe(x / 10, y / 5, 50, 4, T, 23)
        rr = 1 - abs(2 * n - 1)
        if rr > 0.8 and y > 2:
            v += 0.2
        w1 = 1 + 1.2 * sin(TAU * (x / 63 - T))
        w2 = 2 + 0.8 * sin(TAU * (x / 31 + T))
        if y <= jround(w1):
            v = 0.92
        elif y == jround(w1) + 1:
            v += 0.18
        if y == jround(w2) and y > w1 + 1:
            v += 0.12
        return rp(SE, v, x, y)

    def top(S, T, buf):
        for b in BB:
            age = frac(T - b["ph"])
            if age >= b["lf"]:
                continue
            u = age / b["lf"]
            x = b["x"] + 2 * sin(TAU * (2 * u + b["sw"]))
            y = 17 - 14 * u if b["y"] > 3 else 5
            S(x, y, SE[6])
        for i in range(10):
            ph = hash_(i + 60)
            x = hash_(i + 70) * IN
            if sin(TAU * (2 * T + ph)) > 0.8:
                S(x, 1, SE[7])
        if 0.1 <= T < 0.6:
            u = (T - 0.1) / 0.5
            fx = u * (IN + 30) - 15
            fy = 9 + jround(2 * sin(TAU * u * 3))
            d = SE[0]
            for i in range(5):
                S(fx + i, fy, d)
            for i in range(1, 4):
                S(fx + i, fy - 1, d)
                S(fx + i, fy + 1, d)
            S(fx - 1, fy - 1, d)
            S(fx - 2, fy - 2, d)
            S(fx - 1, fy + 1, d)
            S(fx - 2, fy + 2, d)
            S(fx + 4, fy - 1, SE[6])
            S(fx + 3, fy, SE[5])
    return _scene("Fishing", hexc("#22e0ff"), hexc("#e8fcff"), base, top)


# --- Enchanting: magical dust --------------------------------------------------------------------------------------
def enchanting():
    EN = PL(["#07030e", "#14082a", "#24104a", "#3d1a80", "#6d32c8", "#a855f7", "#ff4dd8", "#ffc4f0"])
    CY = hexc("#22e0ff")
    GL = [[70, 0], [190, 0.33], [300, 0.66], [400, 0.15]]
    FAR = [{"x": hash_(i + 1) * IN, "y": hash_(i + 2) * IH, "ph": hash_(i + 3)} for i in range(70)]
    MID = [{"x": hash_(i + 201) * IN, "y": hash_(i + 202) * IH, "ph": hash_(i + 203), "c": hash_(i + 204) > 0.5} for i in range(90)]
    NEAR = [{"x": 12 + hash_(i + 301) * (IN - 24), "y": 3 + hash_(i + 302) * 12, "ph": hash_(i + 303), "c": i % 3} for i in range(22)]
    TR = [{"x0": i * 92 + hash_(i + 401) * 30, "ph": hash_(i + 402), "a": 4 + hash_(i + 403) * 2, "k": 1 + (i % 2)} for i in range(5)]
    VX = [[96, 2.2, 1], [318, 3, -1]]

    def base(x, y, T):
        v = 0.3 + 0.28 * (x / IN) + 0.5 * (tn(x / 8 + T * 3, y / 5, 3, 4, 33) - 0.5) + 0.4 * (breathe(x / 14, y / 6, 40, 4, T, 37) - 0.5)
        for gx, gp in GL:
            g = math.exp(-(math.pow(x - gx, 2) / (2 * 16 * 16) + math.pow(y - 9, 2) / (2 * 5 * 5)))
            v += 0.34 * g * (0.55 + 0.45 * sin(TAU * (T + gp)))
        return rp(EN, v, x, y)

    def top(S, T, buf):
        for f in FAR:
            if sin(TAU * (T + f["ph"])) > 0.55:
                S(f["x"], f["y"], EN[4])
        for cx, sc, d in VX:
            for arm in range(3):
                for r in range(1, 14):
                    ang = arm * TAU / 3 + r * 0.42 - d * TAU * T
                    px, py = cx + r * sc * cos(ang), 9 + r * 0.62 * sin(ang)
                    c = EN[7] if r < 5 else EN[6] if r < 9 else EN[5]
                    if dith(fl(px), fl(py), 1 - r / 16):
                        S(px, py, c)
        for t in TR:
            u = frac(T + t["ph"])
            for k in range(16):
                w = u - k * 0.011
                x = t["x0"] + w * 86 + 2.4 * cos(TAU * w * 3)
                y = 9 + t["a"] * sin(TAU * (w * t["k"] + t["ph"])) + 1.5 * sin(TAU * w * 3)
                c = WHITE if k < 2 else EN[7] if k < 6 else EN[6] if k < 10 else EN[5]
                if k < 4 or dith(fl(x), fl(y), 1 - k / 18):
                    S(x, y, c)
        for m in MID:
            tw = sin(TAU * (2 * T + m["ph"]))
            if tw > 0:
                S(m["x"] + 4 * sin(TAU * (T + m["ph"])), m["y"], WHITE if tw > 0.8 else (EN[6] if m["c"] else EN[7]))
        for n in NEAR:
            tw = sin(TAU * (T + n["ph"]))
            if tw < 0.35:
                continue
            x, y = n["x"] + 5 * sin(TAU * (T + n["ph"])), n["y"] + 2 * cos(TAU * (T + n["ph"]))
            c = CY if n["c"] == 0 else EN[6] if n["c"] == 1 else EN[7]
            S(x, y, WHITE)
            S(x - 1, y, c)
            S(x + 1, y, c)
            S(x, y - 1, c)
            S(x, y + 1, c)
            if tw > 0.85:
                S(x - 2, y, EN[7])
                S(x + 2, y, EN[7])
                S(x, y - 2, EN[7])
                S(x, y + 2, EN[7])
    return _scene("Enchanting", EN[6], WHITE, base, top)


# --- Engineering: cogwork wall with sloshing oil -------------------------------------------------------------------
OIL = PL(["#05030a", "#090814", "#10102a", "#1a1a3c", "#2a2a54", "#4a4a86"])
RB = PL(["#ff4dd8", "#a855f7", "#22e0ff", "#39ff9a", "#ffd23f"])
# calmer steel than the mockup: no near white tip, a smaller step between lit and shaded face (the 1x nit)
ST = PL(["#0a0a16", "#1a2034", "#28324e", "#36456a", "#4e5e84", "#7a8aae", "#9aa8c8"])


def oil_level(x, T):
    return 10.6 + 3 * sin(TAU * T) * ((x / IN) - 0.5) * 2 + 1.3 * sin(TAU * (x / 46 - 2 * T)) + 0.6 * sin(TAU * (x / 19 + T))


def engineering():
    def gear(put, cx, cy, rot, off, n):
        r = 0.8 * n
        tip, root, hub = r + 1.3, r - 1.5, 2.6
        R = math.ceil(tip) + 1
        for dy in range(-R, R + 1):
            for dx in range(-R, R + 1):
                d = math.hypot(dx, dy)
                if d > tip + 0.6:
                    continue
                ang = math.atan2(dy, dx)
                th = cos(n * (ang - rot - off))
                rr = root + (tip - root) * clamp((th + 0.25) / 0.5, 0, 1)
                if d > rr:
                    continue
                lit = dx + dy < 0
                if d <= hub:
                    c = ST[1] if d < 1.2 else ST[3]
                elif d >= rr - 1.1:
                    c = ST[5] if lit else ST[3]
                else:
                    c = ST[3] if lit else ST[2]
                put(cx + dx, cy + dy, c)

    CL, CON = [], []
    seq = [10, 8, 10, 8, 10, 7]   # bigger, fewer teeth than the mockup's 6 to 11
    x, off, pn = -6.0, 0.0, 0
    i = 0
    while x < IN + 22:
        n = seq[i % len(seq)]
        if i > 0:
            x += 0.8 * (pn + n)
            off = math.pi - (math.pi + pn * off) / n
            CON.append(x - 0.8 * n)
        else:
            x += 0.8 * n - 4
        CL.append({"cx": x, "n": n, "off": off, "sg": -1 if i % 2 else 1})
        pn = n
        i += 1

    def base(x, y, T):
        v = 0.08 + 0.06 * (y / 17) + 0.08 * (tn(x / 9, y / 4, 50, 5, 93) - 0.5)
        return rp(OIL, v, x, y)

    def top(S, T, buf):
        def put(x, y, c):
            x, y = fl(x), fl(y)
            if 0 <= x < IN and 0 <= y < IH:
                buf[y * IN + x] = mix(buf[y * IN + x], c, 0.82)   # the cog layer sits a little back
        for g in CL:
            gear(put, g["cx"], 9, g["sg"] * (T * TAU * 2 + SNAP * 0.5) / g["n"], g["off"], g["n"])
        for k, cx in enumerate(CON):
            a = frac(T - hash_(k + 520))
            if a < 0.09 and k % 5 == 1 and oil_level(cx, T) > 12:   # sparser than the mockup (every 5th mesh, not every 3rd)
                S(cx, 9, WHITE)
                S(cx - 1, 8, hexc("#ffe27a"))
                S(cx + 1, 8, hexc("#ffb648"))
                S(cx, 7, hexc("#ffe27a"))
        for x in range(IN):
            L = oil_level(x, T)
            yL = jround(L)
            for y in range(max(0, yL), IH):
                under = buf[y * IN + x]
                depth = (y - L) / 8
                m = math.pow(max(0, sin(TAU * ((x + y * 1.2) / 120 - T))), 2)
                c = mix(under, OIL[1 + (0 if depth > 0.5 else 1)], 0.78)
                if m > 0.12 and dith(x, y, m * 0.95):
                    k = frac((x + y * 1.6) / 30 - T * 2)
                    c = mix(c, RB[fl(k * 5)], 0.5)
                buf[y * IN + x] = c
            if 0 <= yL < IH:
                k = frac(x / 24 - T * 2)
                buf[yL * IN + x] = RB[fl(k * 5)]
                if yL + 1 < IH:
                    buf[(yL + 1) * IN + x] = mix(OIL[5], WHITE, 0.35)
                if yL - 1 >= 0 and ((x + yL) & 1):
                    buf[(yL - 1) * IN + x] = mix(buf[(yL - 1) * IN + x], OIL[5], 0.5)
    return _scene("Engineering", hexc("#22e0ff"), hexc("#fff0a8"), base, top)


# --- Leatherworking: a piece being stitched ------------------------------------------------------------------------
def leatherworking():
    LW = PL(["#07030e", "#1a0e08", "#34190c", "#5c2e14", "#8a4a1e", "#b8702e", "#e0a060", "#ffe0b0"])

    def base(x, y, T):
        g = max(0, sin(TAU * ((x - y * 2) / 130 - T)))
        v = 0.36 + 0.3 * (x / IN) + 0.32 * (tn(x / 2.2, y / 2.2, 250, 10, 41) - 0.5) + 0.12 * (tn(x / 7, y / 5, 70, 4, 43) - 0.5) + 0.3 * math.pow(g, 6)
        if y <= 1 or y >= 16:
            v -= 0.16
        if (y <= 1 or y >= 16) and h2(x, y, 77) > 0.9:
            v += 0.3
        if y == 2 or y == 15:
            v += 0.08
        return rp(LW, v, x, y)

    def top(S, T, buf):
        for x in range(IN):
            if x % 4 < 2:
                S(x, 3, LW[6])
                S(x, 4, LW[2])
                S(x, 14, LW[6])
                S(x, 15, LW[2])
        for x in range(3, IN, 8):
            for k in range(5):
                S(x + k, 9, LW[7])
                S(x + k, 10, LW[2])
            S(x - 1, 9, LW[5])
            S(x + 5, 9, LW[5])
    return _scene("Leatherworking", LW[7], LW[7], base, top)


# --- Mining: a rock face and ore node ------------------------------------------------------------------------------
def mining():
    MN = PL(["#07030e", "#14101a", "#241c2a", "#3a3040", "#5a4e58", "#8a7a80", "#c0b0b0", "#fff0e0"])
    ORE = [hexc("#c0702a"), hexc("#c8d0d8"), hexc("#eef4ff"), hexc("#ffd23f"), hexc("#22e0ff")]
    CW, CH = 7, 6

    def chunk_at(x, y):
        gx, gy = fl(x / CW), fl(y / CH)
        b1 = b2 = 1e9
        bi = 0
        bpx = bpy = 0
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                cx, cy = gx + dx, gy + dy
                px = (cx + 0.15 + 0.7 * hash_(cx * 7 + cy * 131)) * CW
                py = (cy + 0.15 + 0.7 * hash_(cx * 13 + cy * 57 + 1)) * CH
                d = math.hypot(x - px, (y - py) * 1.15)
                if d < b1:
                    b2, b1, bi, bpx, bpy = b1, d, cx * 1000 + cy, px, py
                elif d < b2:
                    b2 = d
        return {"id": bi, "d": b2 - b1, "px": bpx, "py": bpy}

    ORES = []
    for gx in range(64):
        for gy in range(4):
            i = gx * 1000 + gy
            if hash_(i + 7) > 0.68:
                ORES.append({"px": (gx + 0.15 + 0.7 * hash_(gx * 7 + gy * 131)) * CW, "py": (gy + 0.15 + 0.7 * hash_(gx * 13 + gy * 57 + 1)) * CH, "id": i})
    CRK = [{"x0": 30 + k * 49 + hash_(k + 600) * 20, "d": 1 if hash_(k + 610) > 0.5 else -1, "k": k} for k in range(9)]

    def base(x, y, T):
        for c in CRK:
            dx = x - (c["x0"] + 2.4 * sin(y * 0.85 + c["k"] * 2) + y * 0.18 * c["d"])
            if abs(dx) < 0.8:
                return MN[0]
            if 0.8 <= dx < 1.8 and y % 2 == 0:
                return mix(MN[3], hexc("#ffd23f"), 0.5)
        ch = chunk_at(x, y)
        if ch["d"] < 1:
            return MN[1]
        i = ch["id"]
        ore = hash_(i + 7) > 0.68
        lit = (x - ch["px"]) + (y - ch["py"]) < -1
        sh = (x - ch["px"]) + (y - ch["py"]) > 2
        if ore:
            c = ORE[fl(hash_(i + 9) * 5)]
            return mix(c, WHITE, 0.35) if lit else mix(c, INK, 0.45) if sh else c
        v = 0.2 + 0.3 * hash_(i) + 0.14 * (x / IN) + (0.14 if lit else -0.1 if sh else 0) + 0.06 * (tn(x / 1.7, y / 1.7, 260, 12, 51) - 0.5)
        return rp(MN, v, x, y)

    def top(S, T, buf):
        for o in ORES:
            a = frac(T * 2 - hash_(o["id"] + 11))
            if a < 0.14:
                x, y = fl(o["px"]), fl(o["py"])
                S(x - 1, y - 1, WHITE)
                if a < 0.07:
                    S(x - 2, y - 1, WHITE)
                    S(x, y - 1, WHITE)
                    S(x - 1, y - 2, WHITE)
                    S(x - 1, y, WHITE)
    return _scene("Mining", MN[6], WHITE, base, top)


# --- Skinning: pelt and blade --------------------------------------------------------------------------------------
def skinning():
    SK = PL(["#07030e", "#101420", "#1c2434", "#2e3a50", "#4c5a74", "#7a88a4", "#b4c0d8", "#eef4ff"])

    def base(x, y, T):
        off = 2.2 * sin(TAU * (x / 80 - T) + y * 0.18)
        v = 0.28 + 0.3 * (x / IN) + 0.5 * (tn((x + off) / 1.5, y / 8, 300, 3, 61) - 0.5) + 0.1 * (tn(x / 9, y / 5, 50, 4, 63) - 0.5)
        r = max(0, sin(TAU * (x / 80 - T)))
        v += 0.08 * r
        return rp(SK, v, x, y)

    def top(S, T, buf):
        if 0.5 <= T < 0.64:
            u = (T - 0.5) / 0.14
            hx = u * (IN + 30) - 5
            for k in range(18):
                c = WHITE if k < 3 else SK[7] if k < 9 else SK[6]
                S(hx - k, 17 - k, c)
                if k < 6:
                    S(hx - k + 1, 17 - k, SK[5])
            S(hx + 1, 0, WHITE)
            S(hx - 1, 1, SK[7])
        for i in range(14):
            ph = hash_(i + 140)
            age = frac(T - ph)
            if age > 0.5:
                continue
            u = age / 0.5
            x, y = hash_(i + 150) * IN + 10 * u, 14 - 12 * u
            if dith(fl(x), fl(y), 1 - u):
                S(x, y, SK[7])
    return _scene("Skinning", SK[6], WHITE, base, top)


# --- Cooking: stew pot ---------------------------------------------------------------------------------------------
def cooking():
    BR = PL(["#1a0a06", "#2e1408", "#4a2410", "#7a3a14", "#a8581e", "#d08030", "#f0b060"])
    r = rng(901)
    IT = []
    for i in range(34):
        x, y, ph, dr = r() * IN, 8 + r() * 7, r(), 3 + r() * 3
        if i < 4:
            x = 3 + i * 8 + (i % 2) * 2   # the first chunks always sit in the leftmost 30 px, which a 1/75 fill shows
        IT.append({"x": x, "y": y, "t": i % 3, "ph": ph, "dr": dr if i >= 4 else 1.2})
    r = rng(902)
    BB = []
    for i in range(30):
        x = r() * IN
        ph, lf, sw = r(), 0.45 + r() * 0.5, r()
        if i < 5:
            x = 2 + i * 6
        BB.append({"x": x, "r": [1, 2, 2, 3, 3][i % 5], "ph": ph, "lf": lf, "sw": sw})
    SMP = plist(903, 16, 3, 6, [0.5, 0.9])
    DARK = PL(["#07030e", "#10062a"])

    def surf(x, T):
        return 6 + 1.2 * sin(TAU * (x / 50 - T)) + 0.5 * sin(TAU * (x / 17 + T))

    def base(x, y, T):
        s = surf(x, T)
        if y < s - 1:
            return rp(DARK, 0.2 + 0.3 * (1 - y / 6), x, y)
        if y < s:
            return hexc("#f0e0c0")
        # warmer and brighter at the left end, where a low skill fill shows (the 1/75 nit); the mockup was darkest there
        v = 0.46 - 0.2 * (x / IN) + 0.12 * ((y - 6) / 11) + 0.3 * (breathe(x / 10, y / 4, 45, 5, T, 71) - 0.5)
        if y >= 15:
            v += 0.28 * (y - 14) / 3
        if y == 17:
            return hexc("#2e3a58")
        return rp(BR, v, x, y)

    def top(S, T, buf):
        for it in IT:
            x = it["x"] + it["dr"] * sin(TAU * (T + it["ph"]))
            y = it["y"] + 1.3 * sin(TAU * (2 * T + it["ph"]))
            f = fl(((T * 2 + it["ph"]) % 1) * 4)

            def p(dx, dy, c):
                S(x + dx, y + dy, c)
            if y < surf(x, T) + 1:
                continue
            if it["t"] == 0:
                for dy in range(4):
                    for dx in range(6):
                        if dx in (0, 5) and dy in (0, 3):
                            continue
                        p(dx, dy, hexc("#d89070") if dy == 0 else hexc("#6a3220") if dy == 3 else hexc("#a8583c"))
                p(1 + f % 3, 1, hexc("#6a3220"))
            elif it["t"] == 1:
                w = 5 if f % 2 else 4
                for dy in range(3):
                    for dx in range(w):
                        p(dx, dy, hexc("#ffb648") if dy == 0 else hexc("#e07a1a"))
                p(1 + (f >> 1), 1, hexc("#ffe08a"))
            else:
                for dy in range(4):
                    for dx in range(5):
                        if dx in (0, 4) and dy in (0, 3):
                            continue
                        p(dx, dy, hexc("#f0d890") if dy == 0 else hexc("#c8a85a"))
                p(1 + f % 3, 2, hexc("#8a6a2a"))
        for b in BB:
            age = frac(T - b["ph"])
            if age >= b["lf"]:
                continue
            u = age / b["lf"]
            sy = surf(b["x"], T)
            x = b["x"] + 1.6 * sin(TAU * (2 * u + b["sw"]))
            y = 17 - (17 - sy) * u
            rr = b["r"]
            c = hexc("#ffe0a0")
            if u > 0.92:
                S(x - 2, sy - 1, c)
                S(x + 2, sy - 1, c)
                S(x, sy - 3, c)
                S(x - 1, sy - 2, c)
                S(x + 1, sy - 2, c)
                continue
            if rr == 1:
                S(x, y, c)
            else:
                o = [[-1, 0], [1, 0], [0, -1], [0, 1]] if rr == 2 else [[-2, -1], [-2, 0], [-2, 1], [2, -1], [2, 0], [2, 1], [-1, -2], [0, -2], [1, -2], [-1, 2], [0, 2], [1, 2]]
                for dx, dy in o:
                    S(x + dx, y + dy, c)
                S(x - 1, y - 1, WHITE)
        for x in range(IN):
            s = jround(surf(x, T))
            if (x + fl(T * 6)) % 7 < 2:
                S(x, s, hexc("#fff4d8"))
            if x % 23 == 0:
                S(x + 1, s + 1, hexc("#ffb648"))
        for e in SMP:
            age = frac(T - e["ph"])
            if age >= e["lf"]:
                continue
            u = age / e["lf"]
            x = e["x"] + 6 * u + 2 * sin(TAU * (u + e["sw"]))
            y = max(0, 5 - 5 * u)
            if dith(fl(x), fl(y), 0.9 * (1 - u)):
                for a in range(2):
                    S(x + a, y, hexc("#b0b8d0"))
    return _scene("Cooking", AMBER, hexc("#fff0a8"), base, top)


# --- First Aid: bandages -------------------------------------------------------------------------------------------
LN = PL(["#07030e", "#2a2218", "#4a3c2a", "#7a6a50", "#b0a07c", "#d8caa0", "#efe4c4", "#fffaf0"])


def firstaid():
    GN = hexc("#39ff14")
    RDS = hexc("#ff3b4e")
    MT = plist(131, 7, 6, 16, [0.5, 0.9])
    KN, PN, CR = [60, 200, 340], [130, 270, 410], [100, 240, 380]

    def base(x, y, T):
        u = ((((x + y * 1.2 + fl(T * 22)) % 22) + 22) % 22)
        v = 0.88 if u < 1.6 else 0.74 - 0.22 * (u / 22)
        if u >= 19.5:
            v = 0.34
        if u >= 21:
            v = 0.5
        v += 0.045 if (((x >> 1) + (y >> 1)) & 1) else -0.045
        if y % 4 == 0:
            v -= 0.03
        if y <= 1 and hash_(x * 3 + y * 17) > (0.45 if y == 0 else 0.8):
            return INK
        if y >= 16 and hash_(x * 5 + y * 11) > (0.45 if y == 17 else 0.8):
            return INK
        c = rp(LN, v, x, y)
        st = max(0, 1 - x / 110) * (0.5 + 0.5 * tn(x / 6, y / 5, 40, 4, 81))
        if st > 0.3 and dith(x, y, st * 0.8):
            c = mix(c, RDS, 0.3)
        return c

    def top(S, T, buf):
        for k in KN:
            for dy in range(-2, 2):
                for dx in range(-2, 2):
                    S(k + dx, 9 + dy, LN[4] if (dx + dy) % 2 == 0 else LN[3])
            S(k - 1, 8, LN[6])
            S(k, 8, LN[6])
            S(k - 3, 11, LN[5])
            S(k - 4, 12, LN[4])
            S(k + 2, 11, LN[5])
            S(k + 3, 12, LN[4])
            S(k - 2, 6, LN[3])
        pin, pin2 = hexc("#ccced7"), hexc("#8d93a6")
        for k in PN:
            for i in range(-4, 5):
                S(k + i, 9, pin)
            S(k - 4, 10, pin)
            S(k - 4, 8, pin)
            S(k - 5, 9, pin2)
            S(k + 4, 10, pin2)
            S(k + 5, 10, pin2)
            for i in range(-3, 4):
                S(k + i, 8, pin2)
        for k in CR:
            for yy in (7, 8):
                S(k, yy, RDS)
            S(k, 9, WHITE)
            S(k, 10, RDS)
            S(k, 11, RDS)
            for dx in (-2, -1, 1, 2):
                S(k + dx, 9, RDS)
        for e in MT:
            age = frac(T - e["ph"])
            if age >= e["lf"]:
                continue
            u = age / e["lf"]
            x = e["x"] + 2 * sin(TAU * (u + e["sw"]))
            y = 16 - 14 * u
            a = u / 0.15 if u < 0.15 else (1 - u) / 0.4 if u > 0.6 else 1
            if dith(fl(x), fl(y), a):
                for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
                    S(x + dx, y + dy, GN)
    return _scene("First Aid", hexc("#efe4c4"), WHITE, base, top)


ORDER = ["tailoring", "blacksmithing", "herbalism", "alchemy", "fishing", "enchanting", "engineering", "leatherworking",
         "mining", "skinning", "cooking", "firstaid"]
BUILD = {"tailoring": tailoring, "blacksmithing": blacksmithing, "herbalism": herbalism, "alchemy": alchemy,
         "fishing": fishing, "enchanting": enchanting, "engineering": engineering, "leatherworking": leatherworking,
         "mining": mining, "skinning": skinning, "cooking": cooking, "firstaid": firstaid}


def render(sc, f, snap=0):
    """The IN x IH colour list of frame f (snap: Engineering's skill up cog step, 0 to 2)."""
    global SNAP
    SNAP = snap
    T = f / NF
    base, top = sc["base"], sc["top"]
    buf = [base(x, y, T) for y in range(IH) for x in range(IN)]

    def S(x, y, c):
        x, y = fl(x), fl(y)
        if 0 <= x < IN and 0 <= y < IH:
            buf[y * IN + x] = c
    top(S, T, buf)
    return buf
