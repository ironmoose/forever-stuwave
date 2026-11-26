"""Shared helpers for the profession skill bar scenes: the mockup's hash, value noise, Bayer dither and palette ramp,
ported from mockups/profession-skill-bar-8bit-r2-2026-11-25.html so a scene here draws the same pixels the page does.

Colours are (r, g, b) tuples of 0..255 floats until a frame is written. Deterministic: only hash_, h2, rng, tn, breathe."""

import math
import struct

W, H = 441, 18          # the bar's inner box, low res pixels (the page's IN x IH)
NF = 24                 # frames in a loop (3 s at 8 fps)
TAU = math.pi * 2
fl = math.floor
M32 = 0xFFFFFFFF


def hexc(h):
    return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16))


def PL(items):
    return [hexc(h) for h in items]


def clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def frac(v):
    return v - math.floor(v)


def jround(v):
    return math.floor(v + 0.5)


def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


INK = hexc("#07030e")
WHITE = (255, 255, 255)
GOLD = hexc("#ffd23f")
AMBER = hexc("#ffb648")
VIOLET = hexc("#a855f7")


def _imul(a, b):
    return (a * b) & M32


def hash_(n):
    n = int(n) & M32
    h = _imul(n, 0x9E3779B1) ^ 0x85EBCA6B
    h = _imul(h ^ (h >> 15), 0x2C1B3C6D)
    h = _imul(h ^ (h >> 12), 0x297A2D39)
    h ^= h >> 15
    return (h & M32) / 4294967296


def h2(x, y, s):
    return hash_(_imul(int(x) & M32, 73856093) ^ _imul(int(y) & M32, 19349663) ^ _imul((int(s) + 1) & M32, 83492791))


def rng(seed):
    s = [seed & M32]

    def nxt():
        s[0] = (s[0] * 1664525 + 1013904223) & M32
        return s[0] / 4294967296
    return nxt


BAY = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def dith(x, y, v):
    return v * 16 > BAY[int(y) & 3][int(x) & 3] + 0.5


_LAT = {}


def _lat(px, py, s):
    k = (px, py, s)
    v = _LAT.get(k)
    if v is None:
        v = [h2(ix, iy, s) for iy in range(py) for ix in range(px)]
        _LAT[k] = v
    return v


def tn(x, y, px, py, s):
    v = _lat(px, py, s)
    x0, y0 = fl(x), fl(y)
    fx, fy = x - x0, y - y0
    ix, iy = x0 % px, y0 % py
    jx = 0 if ix + 1 == px else ix + 1
    jy = 0 if iy + 1 == py else iy + 1
    a, b, c, d = v[iy * px + ix], v[iy * px + jx], v[jy * px + ix], v[jy * px + jx]
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy


def breathe(x, y, px, py, T, s):
    m = 0.5 - 0.5 * math.cos(TAU * T)
    return tn(x, y, px, py, s) * (1 - m) + tn(x, y, px, py, s + 7) * m


def rp(pal, v, x, y):
    k = clamp(v) * (len(pal) - 1)
    lo = fl(k)
    f = k - lo
    if lo >= len(pal) - 1:
        return pal[-1]
    return pal[lo + 1] if dith(x, y, f) else pal[lo]


def plist(seed, n, y0, y1, lf):
    r = rng(seed)
    out = []
    for _ in range(n):
        x = r() * W
        y = y0 + r() * (y1 - y0)
        ph = r()
        life = lf[0] + r() * (lf[1] - lf[0])
        sw = r()
        big = r() > 0.7
        k = 1 + fl(r() * 2)
        c = r()
        out.append({"x": x, "y": y, "ph": ph, "lf": life, "sw": sw, "big": big, "k": k, "c": c})
    return out


def write_tga(path, w, h, rgba):
    """18 byte header, image type 2, descriptor 0x28 (top left origin, 8 alpha bits), BGRA top to bottom.
    `rgba` is a bytearray of w * h * 4 in RGBA order."""
    out = bytearray(struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 0x28))
    bgra = bytearray(len(rgba))
    bgra[0::4], bgra[1::4], bgra[2::4], bgra[3::4] = rgba[2::4], rgba[1::4], rgba[0::4], rgba[3::4]
    out += bgra
    with open(path, "wb") as f:
        f.write(out)


def q8(v):
    v = int(jround(v))
    return 0 if v < 0 else 255 if v > 255 else v


class Img:
    """An RGBA image the edge effects draw into; P blends like the page's P (alpha below 1 mixes the colour)."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.d = [[0.0, 0.0, 0.0, 0.0] for _ in range(w * h)]

    def P(self, x, y, c, a=1.0):
        x, y = fl(x), fl(y)
        if x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        px = self.d[y * self.w + x]
        if a >= 1 or px[3] == 0:
            px[0], px[1], px[2] = c
            px[3] = 255.0 if a >= 1 else a * 255.0
            return
        px[0] += (c[0] - px[0]) * a
        px[1] += (c[1] - px[1]) * a
        px[2] += (c[2] - px[2]) * a

    def R(self, x, y, w, h, c, a=1.0):
        for j in range(h):
            for i in range(w):
                self.P(x + i, y + j, c, a)

    def DP(self, x, y, c, a):
        if dith(fl(x), fl(y), a):
            self.P(x, y, c)

    def line(self, x0, y0, x1, y1, c):
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        i = 0
        while i <= n:
            self.P(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, c)
            i += 1


class Sheet:
    """A flat RGBA texture the frames are copied into."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 4)

    def put(self, img, ox, oy):
        for y in range(img.h):
            row = (oy + y) * self.w + ox
            for x in range(img.w):
                px = img.d[y * img.w + x]
                i = (row + x) * 4
                self.buf[i] = q8(px[0])
                self.buf[i + 1] = q8(px[1])
                self.buf[i + 2] = q8(px[2])
                self.buf[i + 3] = q8(px[3])
