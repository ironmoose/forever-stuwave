#!/usr/bin/env python3
"""Generates the theme materials: Media/Textures/themes/<theme>/m_*.tga, the baked pieces Core/ThemeMaterials.lua draws.

Source of the looks: mockups/theme-materials-2026-11-26.html (the PICKED sections). Every piece is a small power of two TGA at
1 texel = 1 design px, drawn white (tinted by a flat vertex colour in Lua) unless its colour IS the look (embers, frost, the Fire
heat ramp). Nothing needs a mask or a blur at run time: tiling fills, nine-slice frames, small sprites and alpha fades.

    fire        m_heat 8x64         the heat ramp from a plate's foot (colour and alpha baked, stretched over the bottom 62 %)
                m_char 128x128      charred plate tile: dark blotches and ember specks (tiles both ways)
                m_cracks_l/m 256x64 ember cracks climbing from the bottom edge (tile across; console and chat densities)
                m_cracks_s 128x32   the same for a unit frame
                m_glint 16x16       the blade corner glint (additive)
                m_ember 32x16       two ember sprites, 2 px and 3 px core with a soft orange glow (additive)
    ice         m_mist 16x16        the dithered frost band of a plate foot (Bayer 4x4, ten rows, dense at the bottom)
                m_rail 2x1          the dotted 1 px rail (one px on, one off; tiles across)
                m_icicle_l/m 128x32, m_icicle_s 128x16   icicles hanging from a bottom edge (tile across)
                m_hagalaz 8x8       the Hagalaz mark of the console tab, with its dark cut
                m_snow 16x8         two snow sprites: a 1 px plus and a 5 px star
    viking      m_bracket 16x16     the top left corner bracket (arms 10 x 2 at a 4 px inset, a 2x2 nub), flipped by Lua
    runestone   m_bracket_hi 16x16  its 1 px highlight
                m_frame2 32x32      the inner stair line 3 px inside the plate edge (nine-slice margin 9)
                m_runes 512x16      the rune run: real Elder Futhark shapes, 8 px tall, 14 px pitch, an order that spells nothing
                m_runes_cut 512x16  the dark cut under each rune
                m_runes_glow_a/b/c  the soft glow of every third rune (three phases)
                m_diag 64x64        a 1 px 45 degree rail (bottom left to top right) for a tab edge drawn without a baked halo
                m_speckle 64x64     the Runestone stone speckle (tiles both ways; Runestone only)
    mini, minisq   m_diag           the same rail
    shades      console_tab_foot    the Console tab foot with its halo thinned to a third (the rail itself stays full)

Needs numpy and Pillow. Output: 18 byte header, image type 2, descriptor 0x28, BGRA top to bottom. FS_ASSET_OUTPUT_DIR (the asset
test's sandbox) gets every file flat as <theme>__<name>.tga.

    python generate_theme_materials.py
"""

import math
import os
import struct

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "forever-stuwave")
SANDBOX = os.environ.get("FS_ASSET_OUTPUT_DIR")
OUT = SANDBOX or os.path.join(ROOT, "Media", "Textures", "themes")
INPUT = os.environ.get("FS_ASSET_INPUT_DIR") or os.path.join(ROOT, "Media", "Textures")

# The names each theme dir holds (Core/ThemeChromeData.lua folds them into the theme's file list).
NAMES = {
    "fire": ["m_heat", "m_char", "m_cracks_l", "m_cracks_m", "m_cracks_s", "m_glint", "m_ember"],
    "ice": ["m_mist", "m_rail", "m_icicle_l", "m_icicle_m", "m_icicle_s", "m_hagalaz", "m_snow"],
    "viking": ["m_bracket", "m_bracket_hi", "m_corner", "m_corner_hi", "m_frame2", "m_runes", "m_runes_cut", "m_runes_glow_a",
               "m_runes_glow_b", "m_runes_glow_c", "m_diag", "cell_slant", "deck_key_slant_outline", "mask_minimap_tl",
               "m_key_corner", "m_key_corner_hi"],
    "runestone": ["m_bracket", "m_bracket_hi", "m_corner", "m_corner_hi", "m_frame2", "m_runes", "m_runes_cut", "m_runes_glow_a",
                  "m_runes_glow_b", "m_runes_glow_c", "m_diag", "m_speckle", "cell_slant", "deck_key_slant_outline",
                  "mask_minimap_tl", "m_key_corner", "m_key_corner_hi"],
    "classic": ["m_corner", "m_corner_hi", "m_frame2", "m_key_corner", "m_speckle", "m_slant_line", "m_slant_hi", "m_slant_edge",
                "m_button", "m_button_s", "cell_slant", "deck_key_slant_outline", "mask_minimap_tl"],
    # Keep's map mask is the plain square generate_theme_chrome.py bakes for a shape with no corners
    "keep": ["m_corner", "m_corner_hi", "m_frame2", "m_key_corner", "m_speckle", "m_slant_line", "m_slant_hi", "m_slant_edge",
             "m_button", "m_button_s", "cell_slant", "deck_key_slant_outline"],
    "tome": ["m_corner", "m_corner_hi", "m_frame2", "m_key_corner", "m_speckle", "m_slant_line", "m_slant_hi", "m_slant_edge",
             "m_button", "m_button_s", "cell_slant", "deck_key_slant_outline", "mask_minimap_tl"],
    "mini": ["m_diag"],
    "minisq": ["m_diag"],
    "shades": ["console_tab_foot"],
    # Synthwave's Neon steps (generate_theme_chrome.py NEON_STEPS): the tab foot halo between Synthwave's full one and Shades' third
    "neon25": ["console_tab_foot"], "neon50": ["console_tab_foot"], "neon75": ["console_tab_foot"],
}


def material_files():
    """{ theme: [file names with .tga] }: what generate_theme_chrome.py adds to each theme's manifest."""
    return {theme: [name + ".tga" for name in names] for theme, names in NAMES.items()}


# ---- tga ----------------------------------------------------------------------------------------------------------------

def write(path, rgba):
    """rgba: uint8 array (h, w, 4), top row first."""
    h, w = rgba.shape[:2]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    header = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 0x28)
    bgra = rgba[:, :, [2, 1, 0, 3]]
    with open(path, "wb") as fh:
        fh.write(header)
        fh.write(np.ascontiguousarray(bgra).tobytes())


def read(path):
    with open(path, "rb") as fh:
        data = fh.read()
    w, h = struct.unpack_from("<HH", data, 12)
    flags = data[17]
    arr = np.frombuffer(data, dtype=np.uint8, count=w * h * 4, offset=18).reshape(h, w, 4)
    if not flags & 0x20:
        arr = arr[::-1]
    return arr[:, :, [2, 1, 0, 3]].copy()


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Canvas:
    """A float RGBA canvas (premultiplied while compositing) with an `over` that wraps like a tile when asked."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.rgb = np.zeros((h, w, 3), dtype=np.float64)
        self.a = np.zeros((h, w), dtype=np.float64)

    def over(self, rgb, alpha):
        """alpha: (h, w) coverage 0..1 of the colour `rgb` (a 3 tuple 0..255)."""
        alpha = np.clip(alpha, 0.0, 1.0)
        out_a = alpha + self.a * (1.0 - alpha)
        col = np.array(rgb, dtype=np.float64)
        num = col[None, None, :] * alpha[:, :, None] + self.rgb * (self.a * (1.0 - alpha))[:, :, None]
        safe = np.where(out_a > 0, out_a, 1.0)
        self.rgb = np.where(out_a[:, :, None] > 0, num / safe[:, :, None], 0.0)
        self.a = out_a

    def array(self):
        out = np.zeros((self.h, self.w, 4), dtype=np.uint8)
        out[:, :, :3] = np.clip(np.rint(self.rgb), 0, 255).astype(np.uint8)
        out[:, :, 3] = np.clip(np.rint(self.a * 255.0), 0, 255).astype(np.uint8)
        return out


def lcg(seed):
    """The mockup's own generator (s * 1664525 + 1013904223 mod 2^32), so a run of runes matches the picked page."""
    state = [seed & 0xFFFFFFFF]

    def nxt():
        state[0] = (state[0] * 1664525 + 1013904223) & 0xFFFFFFFF
        return state[0] / 4294967296.0
    return nxt


def mask_from(draw_fn, w, h, ss=4):
    """Renders draw_fn(ImageDraw, ss) on a supersampled L image and returns the box filtered coverage (h, w) in 0..1."""
    img = Image.new("L", (w * ss, h * ss), 0)
    draw_fn(ImageDraw.Draw(img), ss)
    small = img.resize((w, h), Image.BOX)
    return np.asarray(small, dtype=np.float64) / 255.0


# ---- fire ---------------------------------------------------------------------------------------------------------------

def fire_heat():
    stops = [(0.0, hexrgb("#ff7a1f"), 0.0), (0.55, hexrgb("#ff4a10"), 0.18), (1.0, hexrgb("#ff8a2a"), 0.62)]
    out = np.zeros((64, 8, 4), dtype=np.uint8)
    for y in range(64):
        t = (y + 0.5) / 64.0
        for i in range(len(stops) - 1):
            t0, c0, a0 = stops[i]
            t1, c1, a1 = stops[i + 1]
            if t <= t1 or i == len(stops) - 2:
                u = min(max((t - t0) / (t1 - t0), 0.0), 1.0)
                rgb = [c0[k] + (c1[k] - c0[k]) * u for k in range(3)]
                a = a0 + (a1 - a0) * u
                break
        out[y, :, :3] = np.rint(rgb).astype(np.uint8)
        out[y, :, 3] = int(round(a * 255))
    return out


def fire_char():
    """128x128 charred tile: dark blotches (#3a1a10 or black, .15 to .4) and ember specks (#ff8a2a .12). Wraps both ways."""
    size = 128
    rnd = lcg(7)
    cv = Canvas(size, size)
    for _ in range(46):
        cx, cy = rnd() * size, rnd() * size
        rx, ry = 3 + rnd() * 11, 2 + rnd() * 8
        col = hexrgb("#3a1a10") if rnd() < 0.6 else (0, 0, 0)
        alpha = 0.15 + rnd() * 0.25

        def draw(d, ss, cx=cx, cy=cy, rx=rx, ry=ry):
            for ox in (-size, 0, size):
                for oy in (-size, 0, size):
                    d.ellipse([(cx + ox - rx) * ss, (cy + oy - ry) * ss, (cx + ox + rx) * ss, (cy + oy + ry) * ss], fill=255)
        cv.over(col, mask_from(draw, size, size, 2) * alpha)
    speck = np.zeros((size, size))
    for _ in range(54):
        speck[int(rnd() * size), int(rnd() * size)] = 0.12
    cv.over(hexrgb("#ff8a2a"), speck)
    return cv.array()


def fire_cracks(width, height, count, rise, seed):
    """Ember cracks climbing from the bottom edge: a dim wide stroke, an orange body and a hot core, brighter toward the foot."""
    rnd = lcg(seed)
    ss = 4
    layers = [(4.0, "#ff4a10", lambda f: f * 0.18), (1.6, "#ff6a1f", lambda f: 0.25 + 0.75 * f),
              (0.8, "#ffd23f", lambda f: 0.9 * f)]
    segs = []
    pitch = width / count

    def walk(x, y, ang, budget, depth):
        while budget > 0 and y > height - rise - 1:
            step = 4 + rnd() * 5
            ang += (rnd() - 0.5) * 0.9
            ang = max(-1.1, min(1.1, ang))
            nx, ny = x + math.sin(ang) * step, y - math.cos(ang) * step
            segs.append((x, y, nx, ny))
            if depth < 2 and rnd() < 0.28:
                walk(nx, ny, ang + (0.7 if rnd() < 0.5 else -0.7), budget * 0.5, depth + 1)
            x, y = nx, ny
            budget -= step
    for i in range(count):
        walk((i + 0.2 + rnd() * 0.6) * pitch, height - 1.0, (rnd() - 0.5) * 0.6, rise * (0.6 + rnd() * 0.4), 0)
    cv = Canvas(width, height)
    for sw, col, alpha_of in layers:
        img = Image.new("L", (width * ss, height * ss), 0)
        d = ImageDraw.Draw(img)
        for (x0, y0, x1, y1) in segs:
            f = max(0.0, min(1.0, ((y0 + y1) / 2 - (height - rise)) / rise))
            val = int(round(alpha_of(f) * 255))
            for ox in (-width, 0, width):
                d.line([((x0 + ox) * ss, y0 * ss), ((x1 + ox) * ss, y1 * ss)], fill=val, width=max(1, int(round(sw * ss))))
        small = np.asarray(img.resize((width, height), Image.BOX), dtype=np.float64) / 255.0
        cv.over(hexrgb(col), small)
    return cv.array()


def fire_glint():
    cv = Canvas(16, 16)
    yy, xx = np.mgrid[0:16, 0:16]
    r = np.hypot(xx + 0.5 - 8, yy + 0.5 - 8)
    cv.over(hexrgb("#ffb648"), np.clip(1.0 - r / 5.0, 0, 1) * 0.3)
    cv.over(hexrgb("#fff1b0"), np.clip(1.0 - (r - 0.4) / 1.6, 0, 1))
    return cv.array()


def fire_ember():
    cv = Canvas(32, 16)
    yy, xx = np.mgrid[0:16, 0:32]
    for cell, core, glow in ((0, 2, 6.0), (1, 3, 7.0)):
        cx, cy = cell * 16 + 8, 8
        r = np.hypot(xx + 0.5 - cx, yy + 0.5 - cy)
        cv.over(hexrgb("#ff6a1f"), np.clip(1.0 - r / glow, 0, 1) ** 2 * 0.55 * (np.abs(xx - cx) < 8))
        lo = 8 - core / 2.0
        inside = (xx >= cell * 16 + lo) & (xx < cell * 16 + lo + core) & (yy >= lo) & (yy < lo + core)
        cv.over(hexrgb("#ffb648"), inside.astype(np.float64))
    return cv.array()


# ---- ice ----------------------------------------------------------------------------------------------------------------

BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def ice_mist():
    out = np.zeros((16, 16, 4), dtype=np.uint8)
    cyan = hexrgb("#9ff0ff")
    for yi in range(10):
        limit = (yi + 1) / 10.0 * 0.5 * 16.0
        for x in range(16):
            if BAYER[yi % 4][x % 4] < limit:
                out[6 + yi, x] = (*cyan, 128)
    return out


def ice_rail():
    out = np.zeros((1, 2, 4), dtype=np.uint8)
    out[0, 0] = (*hexrgb("#9ff0ff"), int(round(0.6 * 255)))
    return out


def ice_icicles(width, height, max_len, seed):
    """A row of icicles hanging from the top edge, widths 3 to 6, gaps 2 to 7, lengths 3 + rand * max_len; wraps across."""
    rnd = lcg(seed)
    out = np.zeros((height, width, 4), dtype=np.uint8)
    cyan, white = hexrgb("#9ff0ff"), hexrgb("#c8faff")
    x = 0
    while x < width:
        w = 3 + int(rnd() * 4)
        length = 3 + int(rnd() * max_len)
        for row in range(min(length, height)):
            span = max(1, int(round(w * (1.0 - row / float(length)))))
            start = x + (w - span) // 2
            for k in range(span):
                out[row, (start + k) % width] = (*(white if row < 2 else cyan), 255)
        x += w + 2 + int(rnd() * 6)
    return out


def ice_hagalaz():
    out = np.zeros((8, 8, 4), dtype=np.uint8)
    cut, body = hexrgb("#06101f"), hexrgb("#9ff0ff")
    cells = [(1, y) for y in range(7)] + [(4, y) for y in range(7)] + [(2, 2), (2, 3), (3, 4), (3, 5)]
    for x, y in cells:
        if x + 1 < 8 and y + 1 < 8:
            out[y + 1, x + 1] = (*cut, 255)
    for x, y in cells:
        out[y, x] = (*body, 255)
    return out


def ice_snow():
    out = np.zeros((8, 16, 4), dtype=np.uint8)
    cyan, white = hexrgb("#9ff0ff"), hexrgb("#c8faff")
    for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
        out[3 + dy, 3 + dx] = (*cyan, 255)
    out[3, 3] = (*white, 255)
    cx, cy = 11, 3
    for k in (1, 2):
        for dx, dy in ((0, -k), (-k, 0), (k, 0), (0, k)):
            out[cy + dy, cx + dx] = (*cyan, 255)
    for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        out[cy + dy, cx + dx] = (*cyan, 150)
    out[cy, cx] = (*white, 255)
    return out


# ---- viking and runestone -----------------------------------------------------------------------------------------------

def px_rgba(rects, size):
    """Opaque white pixels at the given (x0, y0, x1, y1) inclusive rectangles on a size x size canvas."""
    out = np.zeros((size, size, 4), dtype=np.uint8)
    for x0, y0, x1, y1 in rects:
        out[y0:y1 + 1, x0:x1 + 1] = 255
    return out


def vik_bracket():
    return px_rgba([(4, 4, 13, 5), (4, 4, 5, 13), (7, 7, 8, 8)], 16)


def vik_bracket_hi():
    return px_rgba([(4, 4, 13, 4)], 16)


def stair_polygon(x0, y0, x1, y1, c):
    u = max(1, int(c) // 2)
    d = 2 * u
    return [
        (x0, y0 + d), (x0 + u, y0 + d), (x0 + u, y0 + u), (x0 + d, y0 + u), (x0 + d, y0),
        (x1 - d, y0), (x1 - d, y0 + u), (x1 - u, y0 + u), (x1 - u, y0 + d), (x1, y0 + d),
        (x1, y1 - d), (x1 - u, y1 - d), (x1 - u, y1 - u), (x1 - d, y1 - u), (x1 - d, y1),
        (x0 + d, y1), (x0 + d, y1 - u), (x0 + u, y1 - u), (x0 + u, y1 - d), (x0, y1 - d),
    ]


def vik_frame2():
    """The inner line: the plate's own stair chain moved 3 px in (the chain keeps its steps, so it stays parallel). The top left
    quarter is drawn as the plate's chain minus the same chain moved one texel in; the other three are its mirror images, so the
    four corners are the same crisp stair (the polygon fill includes its far edge, which left slivers of partial coverage on the
    right and bottom steps), and every texel is fully on or fully off."""
    def ring(d, ss):
        d.polygon([(x * ss, y * ss) for x, y in stair_polygon(3, 3, 29, 29, 6)], fill=255)
        d.polygon([(x * ss, y * ss) for x, y in stair_polygon(4, 4, 28, 28, 6)], fill=0)
    quarter = mask_from(ring, 32, 32, 8)[:16, :16] >= 0.5
    on = np.zeros((32, 32), dtype=bool)
    on[:16, :16] = quarter
    on[:16, 16:] = quarter[:, ::-1]
    on[16:, :16] = quarter[::-1, :]
    on[16:, 16:] = quarter[::-1, ::-1]
    out = np.zeros((32, 32, 4), dtype=np.uint8)
    out[:, :, :3] = 255
    out[:, :, 3] = np.where(on, 255, 0)
    return out


# The nine-slice margins (texels) the runtime gives the two plate pieces below (Core/ThemeMaterials.lua, IronPlate). The stair
# chain of the inner line runs from (3, 9) to (9, 3), so its last texel is column 9 and row 9: the frame's corner cell must take
# them (margin 10), or those texels sit in the stretched band and smear along the whole edge. The corner piece keeps a short run
# of each side as well (margin 12).
FRAME_MARGIN = 10
CORNER_MARGIN = 12


def vik_corner():
    """The inner line's own four corners, for drawing again in the bracket colour: the frame's pixels inside each corner cell
    (the stair chain and a short run of each straight side), nothing between them. It is the frame's texels and not a second
    drawing, and a plate lays it nine-sliced over the frame at the plate's own rect, so the engine places both the same way and a
    corner cannot sit a pixel off the line at any size or scale."""
    frame = vik_frame2()
    out = np.zeros((32, 32, 4), dtype=np.uint8)
    m = CORNER_MARGIN
    for ys in (slice(0, m), slice(32 - m, 32)):
        for xs in (slice(0, m), slice(32 - m, 32)):
            cell = frame[ys, xs]
            out[ys, xs][cell[:, :, 3] > 0] = 255
    return out


def vik_corner_hi():
    """The lit edge of m_corner: the outermost texel of every column of each corner (the top run and the treads of the stair
    for the top corners, the bottom ones' mirror), so a corner is lit along the side that faces out."""
    corner = vik_corner()
    out = np.zeros((32, 32, 4), dtype=np.uint8)
    m = CORNER_MARGIN
    for top, ys in ((True, slice(0, m)), (False, slice(32 - m, 32))):
        for xs in (slice(0, m), slice(32 - m, 32)):
            cell = corner[ys, xs]
            lit = out[ys, xs]
            for x in range(m):
                rows = np.nonzero(cell[:, x, 3])[0]
                if len(rows):
                    lit[rows[0] if top else rows[-1], x] = 255
    return out


# The key's corner pieces (an action, stance, seal, shapeshift or totem button wears the small plate, a 2 px step stroke). The plate
# line the big plates wear 3 px in is drawn here as a one step stair (the same recipe as m_frame2 at the small step), the first
# texel of each side's run kept, nothing between the corners: a key is 36 px, so the line itself would cross the icon, but its four
# corners stand over the icon's own corners and finish the stroke. KEY_CORNER_MARGIN is the corner cell: the stair ends in column 5
# and row 5, and the short run of each side takes the cell to 8.
KEY_CORNER_MARGIN = 8


def vik_key_corner():
    def ring(d, ss):
        d.polygon([(x * ss, y * ss) for x, y in stair_polygon(3, 3, 29, 29, 2)], fill=255)
        d.polygon([(x * ss, y * ss) for x, y in stair_polygon(4, 4, 28, 28, 2)], fill=0)
    quarter = mask_from(ring, 32, 32, 8)[:16, :16] >= 0.5
    m = KEY_CORNER_MARGIN
    cell = quarter[:m, :m]
    out = np.zeros((32, 32, 4), dtype=np.uint8)
    out[:, :, :3] = 255
    for ys, flip_y in ((slice(0, m), False), (slice(32 - m, 32), True)):
        for xs, flip_x in ((slice(0, m), False), (slice(32 - m, 32), True)):
            c = cell
            if flip_x:
                c = c[:, ::-1]
            if flip_y:
                c = c[::-1, :]
            out[ys, xs, 3] = np.where(c, 255, 0)
    return out


def vik_key_corner_hi():
    """The lit edge of m_key_corner: the outermost texel of every column of each corner, as m_corner_hi is to m_corner."""
    corner = vik_key_corner()
    out = np.zeros((32, 32, 4), dtype=np.uint8)
    out[:, :, :3] = 255
    m = KEY_CORNER_MARGIN
    for top, ys in ((True, slice(0, m)), (False, slice(32 - m, 32))):
        for xs in (slice(0, m), slice(32 - m, 32)):
            cell = corner[ys, xs]
            lit = out[ys, xs]
            for x in range(m):
                rows = np.nonzero(cell[:, x, 3])[0]
                if len(rows):
                    lit[rows[0] if top else rows[-1], x, 3] = 255
    return out


def vik_diag():
    out = np.zeros((64, 64, 4), dtype=np.uint8)
    for i in range(64):
        out[63 - i, i] = 255
        if i + 1 < 64:
            out[63 - i, i + 1] = 255
    return out


def vik_speckle():
    """64x64 stone speckle: faint light and dark 1 px dashes, 4 to 30 long (they wrap), alpha .025 to .055."""
    rnd = lcg(21)
    cv = Canvas(64, 64)
    light = np.zeros((64, 64))
    dark = np.zeros((64, 64))
    for _ in range(40):
        x, y, n = int(rnd() * 64), int(rnd() * 64), 4 + int(rnd() * 27)
        alpha = 0.025 + rnd() * 0.03
        target = light if rnd() < 0.5 else dark
        for k in range(n):
            target[y, (x + k) % 64] = max(target[y, (x + k) % 64], alpha)
    cv.over((255, 255, 255), light)
    cv.over((0, 0, 0), dark)
    return cv.array()


RUNES = {
    "fehu": "M2,0V14M2,4L8,0M2,8L8,4", "uruz": "M1,14V0L7,4V14", "thurisaz": "M2,0V14M2,3L8,7L2,11",
    "ansuz": "M2,0V14M2,1L8,4M2,5L8,8", "raido": "M2,0V14M2,1L8,4L2,8L8,14", "kenaz": "M8,1L2,7L8,13",
    "gebo": "M1,1L9,13M9,1L1,13", "wunjo": "M2,0V14M2,1L8,4L2,7", "hagalaz": "M2,0V14M8,0V14M2,4L8,10",
    "naudiz": "M5,0V14M1,4L9,9", "isa": "M5,0V14", "jera": "M5,1L2,4L5,7M5,7L8,10L5,13",
    "eihwaz": "M5,0V14M5,0L8,3M5,14L2,11", "algiz": "M5,0V14M5,6L1,1M5,6L9,1", "sowilo": "M8,0L2,5L8,9L2,14",
    "tiwaz": "M5,0V14M1,5L5,0L9,5", "berkano": "M2,0V14M2,0L8,4L2,7L8,11L2,14",
    "ehwaz": "M1,0V14M9,0V14M1,0L5,5L9,0", "mannaz": "M1,0V14M9,0V14M1,0L9,6M9,0L1,6",
    "laguz": "M3,0V14M3,1L8,5", "ingwaz": "M5,1L9,7L5,13L1,7Z",
    "dagaz": "M1,1V13M9,1V13M1,1L9,13M9,1L1,13", "othala": "M5,0L9,5L5,10L1,5ZM1,14L5,10L9,14",
}
RUNE_ORDER = list(RUNES)
RUNE_PITCH = 14
RUNE_HEIGHT = 8.0


def rune_paths(d):
    """The strokes of one rune as lists of points on the 10 x 14 grid."""
    paths, cur, i = [], [], 0
    tokens = []
    num = ""
    cmd = None
    while i < len(d):
        ch = d[i]
        if ch.isalpha():
            if num:
                tokens.append(num)
                num = ""
            tokens.append(ch)
        elif ch == ",":
            tokens.append(num)
            num = ""
        else:
            num += ch
        i += 1
    if num:
        tokens.append(num)
    x = y = 0.0
    k = 0
    while k < len(tokens):
        t = tokens[k]
        if t == "M":
            if cur:
                paths.append(cur)
            x, y = float(tokens[k + 1]), float(tokens[k + 2])
            cur = [(x, y)]
            k += 3
        elif t == "L":
            x, y = float(tokens[k + 1]), float(tokens[k + 2])
            cur.append((x, y))
            k += 3
        elif t == "V":
            y = float(tokens[k + 1])
            cur.append((x, y))
            k += 2
        elif t == "Z":
            cur.append(cur[0])
            k += 1
        else:
            k += 1
    if cur:
        paths.append(cur)
    return paths


def rune_sequence(count):
    """The console run's order: the mockup's own (seed 12, never the same rune twice in a row)."""
    rnd = lcg(12)
    out, last = [], ""
    for _ in range(count):
        while True:
            name = RUNE_ORDER[int(rnd() * len(RUNE_ORDER))]
            if name != last:
                break
        out.append(name)
        last = name
    return out


def rune_strip(kind):
    """512x16 strip of 36 runes at a 14 px pitch, the glyph box starting 2 px in and 4 rows down.
    kind: body (white), cut (black .75, offset by the mockup's .7 .9 * scale), glow_<0..2> (every third rune, soft)."""
    width, height, count = 512, 16, 36
    scale = RUNE_HEIGHT / 14.0
    seq = rune_sequence(count)
    ss = 8
    img = Image.new("L", (width * ss, height * ss), 0)
    d = ImageDraw.Draw(img)

    def stroke(path, ox, oy, sw, fill):
        pts = [((ox + px * scale) * ss, (oy + py * scale) * ss) for px, py in path]
        if len(pts) == 1:
            return
        d.line(pts, fill=fill, width=max(1, int(round(sw * ss))), joint="curve")
        r = max(1, int(round(sw * ss / 2)))
        for (px, py) in pts:
            d.rectangle([px - r, py - r, px + r, py + r], fill=fill)
    sw = 1.0
    for i, name in enumerate(seq):
        if kind.startswith("glow_") and i % 3 != int(kind[-1]):
            continue
        ox = i * RUNE_PITCH + 2
        oy = 4
        for path in rune_paths(RUNES[name]):
            if kind == "cut":
                stroke(path, ox + 0.7 * scale, oy + 0.9 * scale, sw, int(0.75 * 255))
            elif kind.startswith("glow_"):
                stroke(path, ox, oy, sw * 3.2, int(0.35 * 255))
                stroke(path, ox, oy, sw * 1.8, 255)
            else:
                stroke(path, ox, oy, sw, 255)
    cov = np.asarray(img.resize((width, height), Image.BOX), dtype=np.float64) / 255.0
    out = np.zeros((height, width, 4), dtype=np.uint8)
    if kind == "cut":
        out[:, :, :3] = 0
    else:
        out[:, :, :3] = 255
    if kind.startswith("glow_"):
        # the mockup's glow is two strokes (.35 wide, .5 body); the soft look comes from the wide pass
        cov = np.clip(cov * 0.5, 0.0, 1.0)
    out[:, :, 3] = np.rint(cov * 255).astype(np.uint8)
    return out


# ---- shades -------------------------------------------------------------------------------------------------------------

def shades_foot(scale=0.33):
    """The Console tab foot (rail, stub and halo) with the halo at a third; the rail pixels (alpha > 200) keep their value."""
    src = read(os.path.join(INPUT, "console_tab_foot.tga"))
    out = src.copy()
    a = src[:, :, 3].astype(np.float64)
    out[:, :, 3] = np.where(a > 200, a, a * scale).astype(np.uint8)
    return out


def neon_foot(neon):
    """A Neon step's tab foot: the halo scaled between Synthwave's (1) and Shades' (0.33) by 1 - neon / 100."""
    return lambda: shades_foot(1 + (0.33 - 1) * (1 - neon / 100))


# A piece a theme bakes its own way under a shared name: { (theme, name): build() }.
# ---- Classic: the bronze frame ----------------------------------------------------------------------------------------------
# The cross section of the game's own window frame: bronze, a lit ridge, bronze, a dark inner lip. Four rings, one texel each,
# on one 45 degree corner: the plate's own stroke (slice_cut2_border_c6) and, inside it, m_corner_hi, m_corner and m_frame2. Each
# is a whole ring, so a side runs into its corner with nothing to line up. The names are the iron plate's, whose code lays them
# (Core/ThemeMaterials.lua).
CLASSIC_CUT = 6
CLASSIC_LIP = 90     # the grey the dark lip is baked at; the theme's edge colour tints it


def classic_ring(inset, cut=CLASSIC_CUT, size=32, shade=255, side=1.0):
    """The ring one texel wide, `inset` texels in from the edge of a plate of chamfer `cut`. `side` dims the straight runs, so
    the corner is the brightest part of the lit ridge."""
    ss = 8
    n = size * ss
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / ss
    near = np.minimum(x, size - x), np.minimum(y, size - y)

    def plate(t):
        c = max(cut - t * (2 - np.sqrt(2)), 0.0)
        return (near[0] >= t) & (near[1] >= t) & (near[0] + near[1] >= 2 * t + c)

    cover = (plate(inset) & ~plate(inset + 1)).reshape(size, ss, size, ss).mean(axis=(1, 3))
    at = np.arange(size) + 0.5
    at = np.minimum(at, size - at)
    corner = (at[:, None] < cut + 1) & (at[None, :] < cut + 1)
    out = np.zeros((size, size, 4), dtype=np.uint8)
    out[:, :, :3] = np.round(shade * np.where(corner, 1.0, side))[:, :, None]
    out[:, :, 3] = np.round(cover * 255)
    return out


def classic_slant(rings, shade=255):
    """64 x 64, the console tab's 45 degree edge out of the bottom left corner: the same rings, measured across the slant. The
    runtime seats the corner 4 px left of and 4 px under the point where the slant leaves the top line."""
    ss = 8
    n = 64 * ss
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / ss
    across = (x - (64 - y)) / np.sqrt(2.0)
    hit = np.zeros((n, n), dtype=bool)
    for k in rings:
        hit |= (across >= k) & (across < k + 1)
    out = np.zeros((64, 64, 4), dtype=np.uint8)
    out[:, :, :3] = shade
    out[:, :, 3] = np.round(hit.reshape(64, ss, 64, ss).mean(axis=(1, 3)) * 255)
    return out


def classic_stone():
    """128 x 128 dark leather that tiles: faint mottling and a fine grain."""
    rng = np.random.default_rng(1104)
    total = np.zeros((128, 128))
    for cell, weight in ((32, 0.35), (8, 0.25), (2, 0.4)):
        k = 128 // cell
        grid = rng.random((k, k))
        at = np.arange(128) / cell
        i = at.astype(int)
        f = at - i
        f = f * f * (3 - 2 * f)
        a, b = grid[i % k], grid[(i + 1) % k]
        rows = a * (1 - f[:, None]) + b * f[:, None]
        total += weight * (rows[:, i % k] * (1 - f) + rows[:, (i + 1) % k] * f)
    total = (total - total.mean()) / np.abs(total - total.mean()).max()
    out = np.zeros((128, 128, 4), dtype=np.uint8)
    out[:, :, :3] = np.where(total > 0, 255, 0)[:, :, None]
    out[:, :, 3] = np.round(np.abs(total) * np.where(total > 0, 0.05, 0.22) * 255)
    return out


BUTTON_REST = 0.8     # M.BUTTON_LOOK.normal: the resting face is drawn this bright, the hover in full


def classic_button(w, h, cut, rim):
    """A red button's whole face in full colour, nine-sliced by the runtime (Core/ThemeMaterials.lua, M.BUTTON_ART): a bronze
    bevel `rim` texels wide with its bright ridge inside, a black line, a lit edge along the top and left with its shadow along
    the bottom and right, and a face that glows a little in the middle."""
    ss = 8
    y, x = (np.mgrid[0:h * ss, 0:w * ss] + 0.5) / ss
    nx, ny = np.minimum(x, w - x), np.minimum(y, h - y)
    slope = (nx + ny - cut) / np.sqrt(2.0)
    t = np.minimum(np.minimum(nx, ny), slope)
    # how much the nearest edge faces the light (top left): 1 top, 0.7 left, 0.3 right, 0 bottom, the corners between
    top, left = y < h / 2, x < w / 2
    vertical, flank = np.where(top, 1.0, 0.0), np.where(left, 0.7, 0.3)
    light = np.where(slope < np.minimum(nx, ny), (vertical + flank) / 2, np.where(ny <= nx, vertical, flank))[:, :, None]

    def mix(a, b, k):
        return np.array(hexrgb(a)) * (1 - k) + np.array(hexrgb(b)) * k

    outer, ridge = mix("#4c3315", "#80603a", light), mix("#8a6a42", "#dcc8a6", light)
    bevel = mix("#260201", "#a8120d", light ** 1.5)
    across = np.clip((y - rim) / (h - 2 * rim), 0, 1)[:, :, None]
    glow = np.exp(-((across - 0.45) / 0.3) ** 2)
    face = mix("#4a0201", "#7c0502", glow)
    t = t[:, :, None]
    lit = 2 if rim > 2 else 1
    colour = np.where(t < rim - 1, outer, np.where(t < rim, ridge, np.where(t < rim + 1, np.array([8.0, 2, 2]),
                      np.where(t < rim + 1 + lit, bevel, face))))
    inside = (t >= 0).astype(float)
    cover = inside.reshape(h, ss, w, ss).mean(axis=(1, 3))
    total = (colour * inside).reshape(h, ss, w, ss, 3).mean(axis=(1, 3))
    out = np.zeros((h, w, 4), dtype=np.uint8)
    shown = total / np.maximum(cover, 1e-9)[:, :, None] * (cover > 0)[:, :, None]
    out[:, :, :3] = np.round(np.minimum(shown / BUTTON_REST, 255))
    out[:, :, 3] = np.round(cover * 255)
    return out


def classic_mask_minimap():
    """White square with the top two corners cut a little past the body stroke's own, so the map's edge hides under it."""
    size, c = 256, 9
    out = np.full((size, size, 4), 255, dtype=np.uint8)
    y, x = np.mgrid[0:c, 0:c] + 0.5
    cut = x + y < c
    out[:c, :c, 3][cut] = 0
    out[:c, size - c:, 3][cut[:, ::-1]] = 0
    return out


# ---- Keep and Tome: Classic's four rings in other corners and metals ---------------------------------------------------------
# Keep is a square iron strap, its corners braced by a gusset with a rivet. Tome is a scooped corner: a gold line, a gold corner
# fitting like a book's, dark leather along the sides and a thin inner rule. Each ring's greys (or colours, as shares of its tint)
# are its corner and its side; the runtime draws the Console's straight runs at the side's (M.FRAMED in Core/ThemeMaterials.lua).
FRAMED = {
    "keep": {"kind": "none", "m_corner_hi": (0.85, 0.85), "m_corner": (0.46, 0.46), "m_frame2": (0.2, 0.2), "gusset": True},
    "tome": {"kind": "scoop", "m_corner_hi": (1.0, (0.16, 0.08, 0.10)), "m_corner": (0.92, (0.15, 0.08, 0.13)),
             "m_frame2": (1.0, 0.86)},
}
RING_AT = {"m_corner_hi": 1, "m_corner": 2, "m_frame2": 3}
SCOOP = 0.8         # generate_theme_chrome.py SCOOP
RIVET = {"m_corner_hi": [(4, 4), (5, 4), (4, 5)], "m_corner": [(5, 5)], "m_frame2": [(6, 5), (5, 6), (6, 6)]}


def depth(kind, x, y, w, h, cut):
    """How far inside the plate each point is (negative outside): the ring k covers depths k to k + 1."""
    nx, ny = np.minimum(x, w - x), np.minimum(y, h - y)
    d = np.minimum(nx, ny)
    if kind == "scoop" and cut > 0:
        d = np.minimum(d, np.hypot(nx, ny) - cut * SCOOP)
    return d


def framed_ring(theme, name, cut=CLASSIC_CUT, size=32):
    spec, k, ss = FRAMED[theme], RING_AT[name], 8
    y, x = (np.mgrid[0:size * ss, 0:size * ss] + 0.5) / ss
    d = depth(spec["kind"], x, y, size, size, cut)
    cover = ((d >= k) & (d < k + 1)).reshape(size, ss, size, ss).mean(axis=(1, 3))
    at = np.arange(size) + 0.5
    at = np.minimum(at, size - at)
    corner = (at[:, None] < 12) & (at[None, :] < 12)
    lit, side = (np.ones(3) * v for v in spec[name])
    shade = np.where(corner[:, :, None], lit, side)
    out = np.zeros((size, size, 4), dtype=np.uint8)
    out[:, :, 3] = np.round(cover * 255)
    if spec.get("gusset"):
        # the brace behind the corner: a triangle of the strap's own dark iron inside the last ring, a lit foot along its slope
        i, j = np.meshgrid(np.arange(size), np.arange(size))
        i, j = np.minimum(i, size - 1 - i), np.minimum(j, size - 1 - j)
        inner = (i >= 3) & (j >= 3)
        plate = inner & (i + j <= 14)
        rivets = {n: np.zeros((size, size), dtype=bool) for n in RIVET}
        for n, spots in RIVET.items():
            for a, b in spots:
                rivets[n] |= (i == a) & (j == b)
        studs = rivets["m_corner_hi"] | rivets["m_corner"] | rivets["m_frame2"]
        slope = plate & (i + j == 14)
        mine = {"m_corner_hi": rivets["m_corner_hi"], "m_corner": (plate & ~studs & ~slope) | rivets["m_corner"],
                "m_frame2": rivets["m_frame2"] | slope}[name]
        out[:, :, 3] = np.where(plate, np.where(mine, 255, 0), out[:, :, 3])
        shade = np.where((mine & rivets["m_corner"])[:, :, None], 1.0, shade)
    out[:, :, :3] = np.round(255 * shade)
    return out


def framed_slant(theme, rings):
    """Classic's slant with each ring at its side's shade: { ring: share of the tint }."""
    ss, n = 8, 64 * 8
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / ss
    across = (x - (64 - y)) / np.sqrt(2.0)
    total, cover = np.zeros((64, 64, 3)), np.zeros((64, 64))
    for k, shade in rings.items():
        part = ((across >= k) & (across < k + 1)).reshape(64, ss, 64, ss).mean(axis=(1, 3))
        total += part[:, :, None] * np.ones(3) * shade
        cover += part
    out = np.zeros((64, 64, 4), dtype=np.uint8)
    out[:, :, :3] = np.round(255 * total / np.maximum(cover, 1e-9)[:, :, None])
    out[:, :, 3] = np.round(cover * 255)
    return out


def value_noise(rng, cw, ch):
    """128 x 128 smooth noise, 0 to 1, that tiles: one lattice step per cw x ch texels."""
    kx, ky = 128 // cw, 128 // ch
    grid = rng.random((ky, kx))
    def axis(cell):
        at = np.arange(128) / cell
        i = at.astype(int)
        f = at - i
        return i, f * f * (3 - 2 * f)
    (ix, fx), (iy, fy) = axis(cw), axis(ch)
    rows = grid[iy % ky] * (1 - fy[:, None]) + grid[(iy + 1) % ky] * fy[:, None]
    return rows[:, ix % kx] * (1 - fx) + rows[:, (ix + 1) % kx] * fx


def shade_tile(light):
    """A tile that lightens (above 0) or darkens (under 0) the plate under it by that share."""
    out = np.zeros((128, 128, 4), dtype=np.uint8)
    out[:, :, :3] = np.where(light > 0, 255, 0)[:, :, None]
    out[:, :, 3] = np.round(np.clip(np.abs(light), 0, 1) * 255)
    return out


def keep_oak():
    """Oak boards, 32 texels tall: a grain that runs along each, a dark seam with a lit edge under it, one butt joint a board."""
    rng = np.random.default_rng(77)
    grain = np.zeros((128, 128))
    for row in range(4):
        own = 0.5 * value_noise(rng, 32, 4) + 0.5 * value_noise(rng, 64, 2)
        grain[row * 32:row * 32 + 32] = own[row * 32:row * 32 + 32] + 0.35 * (rng.random() - 0.5)
    light = (grain - 0.5) * np.where(grain > 0.5, 0.10, 0.62)
    for row in range(4):
        y = row * 32
        light[y] = -0.62
        light[y + 1] = 0.07
        x = (23, 87, 51, 112)[row]
        light[y + 1:y + 32, x] = -0.55
        light[y + 1:y + 32, x + 1] = 0.06
        for dx in (-5, 6):           # the nails either side of the joint
            light[y + 15:y + 17, x + dx:x + dx + 2] = -0.5
    return shade_tile(light)


def tome_leather():
    """Oxblood leather: soft blotches and a pebbled grain."""
    rng = np.random.default_rng(405)
    blotch = 0.6 * value_noise(rng, 32, 32) + 0.4 * value_noise(rng, 16, 16)
    pebble = 0.6 * value_noise(rng, 4, 4) + 0.4 * value_noise(rng, 2, 2)
    light = (blotch - 0.5) * 0.24 + (pebble - 0.5) * 0.32
    return shade_tile(np.where(light > 0, light * 0.22, light))


BUTTON_METAL = {
    # shape, outer rim (shade, lit), ridge (shade, lit), the line inside it, bevel (shade, lit), face (dark, glow)
    "keep": ("none", ("#17191c", "#4a4e56"), ("#3c4048", "#a7adb8"), "#060403", ("#1a0f07", "#8a6238"), ("#3a2413", "#5a3a20")),
    "tome": ("scoop", ("#5e4416", "#a8823a"), ("#a07a30", "#f3d78c"), "#140504", ("#2c0b0a", "#8a3a30"), ("#4a1613", "#6c2420")),
}


def framed_button(theme, w, h, cut, rim):
    """Classic's button face (classic_button) in the theme's own metal and ground."""
    kind, outer, ridge, line, bevel, face = BUTTON_METAL[theme]
    ss = 8
    y, x = (np.mgrid[0:h * ss, 0:w * ss] + 0.5) / ss
    nx, ny = np.minimum(x, w - x), np.minimum(y, h - y)
    t = depth(kind, x, y, w, h, cut)
    vertical, flank = np.where(y < h / 2, 1.0, 0.0), np.where(x < w / 2, 0.7, 0.3)
    light = np.where(t < np.minimum(nx, ny), (vertical + flank) / 2, np.where(ny <= nx, vertical, flank))[:, :, None]

    def mix(pair, k):
        return np.array(hexrgb(pair[0])) * (1 - k) + np.array(hexrgb(pair[1])) * k

    across = np.clip((y - rim) / (h - 2 * rim), 0, 1)[:, :, None]
    ground = mix(face, np.exp(-((across - 0.42) / 0.32) ** 2))
    t = t[:, :, None]
    lit = 2 if rim > 2 else 1
    colour = np.where(t < rim - 1, mix(outer, light), np.where(t < rim, mix(ridge, light), np.where(t < rim + 1, np.array(hexrgb(line)) * 1.0,
                      np.where(t < rim + 1 + lit, mix(bevel, light ** 1.5), ground))))
    inside = (t >= 0).astype(float)
    cover = inside.reshape(h, ss, w, ss).mean(axis=(1, 3))
    total = (colour * inside).reshape(h, ss, w, ss, 3).mean(axis=(1, 3))
    shown = total / np.maximum(cover, 1e-9)[:, :, None] * (cover > 0)[:, :, None]
    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[:, :, :3] = np.round(np.minimum(shown / BUTTON_REST, 255))
    out[:, :, 3] = np.round(cover * 255)
    return out


def tome_mask_minimap():
    """White square with the top two corners scooped a little past the body stroke's own, so the map's edge hides under it."""
    size, r = 256, 7.5
    y, x = np.mgrid[0:size, 0:size] + 0.5
    out = np.full((size, size, 4), 255, dtype=np.uint8)
    out[:, :, 3][np.hypot(np.minimum(x, size - x), y) < r] = 0
    return out


def key_ring(theme):
    """The dark line inside a key's one texel stroke (chamfer 2)."""
    y, x = (np.mgrid[0:256, 0:256] + 0.5) / 8
    d = depth(FRAMED[theme]["kind"], x, y, 32, 32, 2)
    out = np.zeros((32, 32, 4), dtype=np.uint8)
    out[:, :, :3] = (70, 70, 70) if theme == "keep" else (50, 26, 34)      # (shares of the gold: a leather brown, not olive)
    out[:, :, 3] = np.round(((d >= 1) & (d < 2)).reshape(32, 8, 32, 8).mean(axis=(1, 3)) * 255)
    return out


THEME_MAKERS = {(f"neon{n}", "console_tab_foot"): neon_foot(n) for n in (25, 50, 75)}
THEME_MAKERS.update({
    ("classic", "m_corner_hi"): lambda: classic_ring(1, side=0.84), ("classic", "m_corner"): lambda: classic_ring(2),
    ("classic", "m_frame2"): lambda: classic_ring(3, shade=CLASSIC_LIP), ("classic", "m_speckle"): classic_stone,
    # a key's stroke is one texel at chamfer 2: a dark line inside it seats the icon in the frame
    ("classic", "m_key_corner"): lambda: classic_ring(1, 2, 32, 70),
    ("classic", "mask_minimap_tl"): classic_mask_minimap,
    ("keep", "m_speckle"): keep_oak, ("tome", "m_speckle"): tome_leather, ("tome", "mask_minimap_tl"): tome_mask_minimap,
})
for _theme, _spec in FRAMED.items():
    for _name in RING_AT:
        THEME_MAKERS[(_theme, _name)] = lambda t=_theme, n=_name: framed_ring(t, n)
    THEME_MAKERS.update({
        (_theme, "m_key_corner"): lambda t=_theme: key_ring(t),
        (_theme, "m_slant_line"): lambda t=_theme: framed_slant(t, {0: 1.0, 2: np.ones(3) * FRAMED[t]["m_corner"][1]}),
        (_theme, "m_slant_hi"): lambda t=_theme: framed_slant(t, {1: np.ones(3) * FRAMED[t]["m_corner_hi"][1]}),
        (_theme, "m_slant_edge"): lambda t=_theme: framed_slant(t, {3: np.ones(3) * FRAMED[t]["m_frame2"][1]}),
        (_theme, "m_button"): lambda t=_theme: framed_button(t, 32, 64, 6, 3),
        (_theme, "m_button_s"): lambda t=_theme: framed_button(t, 16, 32, 3, 2),
    })


# ---- the micro menu keys and the map face under the iron themes --------------------------------------------------------------
# The same names and canvases as the Synthwave pieces (cell_slant.tga 32x32, deck_key_slant_outline.tga 32x32, mask_minimap_tl.tga
# 256x256), so Theme.Tex swaps them in and no layout number moves. Every texel is fully on or fully off: the lean is a stair, the
# ring one texel, and the map's mask a hard square with the top two corners stepped (the plate's own stair, scaled to the mask).

KEY_SIZE = 32
KEY_LEAN = 0.34   # the Synthwave key's lean as a fraction of its width (generate_cell_slant.py SLANT)


def key_shape():
    """(32, 32) bool: the leaning parallelogram, one texel steps."""
    slant = KEY_LEAN * KEY_SIZE
    on = np.zeros((KEY_SIZE, KEY_SIZE), dtype=bool)
    for y in range(KEY_SIZE):
        shift = slant * (y + 0.5) / KEY_SIZE
        for x in range(KEY_SIZE):
            on[y, x] = (slant - shift) <= x + 0.5 <= (KEY_SIZE - shift)
    return on


def iron_cell_slant():
    out = np.zeros((KEY_SIZE, KEY_SIZE, 4), dtype=np.uint8)
    out[:, :, :3] = 255
    out[:, :, 3] = np.where(key_shape(), 255, 0)
    return out


def iron_key_outline():
    """The one texel ring of that shape: every texel of it with a side neighbour (or the canvas edge) outside it."""
    on = key_shape()
    pad = np.pad(on, 1, constant_values=False)
    edge = on & ~(pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:])
    out = np.zeros((KEY_SIZE, KEY_SIZE, 4), dtype=np.uint8)
    out[:, :, :3] = 255
    out[:, :, 3] = np.where(edge, 255, 0)
    return out


def iron_mask_minimap():
    """White square, alpha 255 inside: the top left and top right corners cut as the plate's 3 step stair (u = 5, d = 10 texels, a
    little past the 6 px stair of the body's stroke so the mask's hard edge hides under it); the bottom corners are square, they
    belong to the body's last row."""
    size, u = 256, 5
    d = 2 * u
    on = np.ones((size, size), dtype=bool)
    for y in range(d):
        for x in range(d):
            if (x < u and y < d) or (x < d and y < u):
                on[y, x] = False
                on[y, size - 1 - x] = False
    out = np.zeros((size, size, 4), dtype=np.uint8)
    out[:, :, :3] = 255
    out[:, :, 3] = np.where(on, 255, 0)
    return out


# ---- main ---------------------------------------------------------------------------------------------------------------

MAKERS = {
    "cell_slant": iron_cell_slant, "deck_key_slant_outline": iron_key_outline, "mask_minimap_tl": iron_mask_minimap,
    "m_heat": fire_heat, "m_char": fire_char,
    "m_cracks_l": lambda: fire_cracks(256, 64, 8, 54, 31),
    "m_cracks_m": lambda: fire_cracks(256, 64, 5, 40, 32),
    "m_cracks_s": lambda: fire_cracks(128, 32, 2, 22, 33),
    "m_glint": fire_glint, "m_ember": fire_ember,
    "m_mist": ice_mist, "m_rail": ice_rail,
    "m_icicle_l": lambda: ice_icicles(128, 32, 18, 41),
    "m_icicle_m": lambda: ice_icicles(128, 32, 14, 42),
    "m_icicle_s": lambda: ice_icicles(128, 16, 9, 43),
    "m_hagalaz": ice_hagalaz, "m_snow": ice_snow,
    "m_bracket": vik_bracket, "m_bracket_hi": vik_bracket_hi, "m_corner": vik_corner, "m_corner_hi": vik_corner_hi,
    "m_frame2": vik_frame2, "m_diag": vik_diag, "m_key_corner": vik_key_corner, "m_key_corner_hi": vik_key_corner_hi,
    "m_speckle": vik_speckle,
    "m_runes": lambda: rune_strip("body"), "m_runes_cut": lambda: rune_strip("cut"),
    "m_runes_glow_a": lambda: rune_strip("glow_0"), "m_runes_glow_b": lambda: rune_strip("glow_1"),
    "m_runes_glow_c": lambda: rune_strip("glow_2"),
    "console_tab_foot": shades_foot,
    "m_button": lambda: classic_button(32, 64, 6, 3), "m_button_s": lambda: classic_button(16, 32, 3, 2),
    "m_slant_line": lambda: classic_slant((0, 2)), "m_slant_hi": lambda: classic_slant((1,)), "m_slant_edge": lambda: classic_slant((3,), CLASSIC_LIP),
}


def main():
    for theme, names in NAMES.items():
        for name in names:
            rgba = THEME_MAKERS.get((theme, name), MAKERS[name])()
            path = os.path.join(OUT, theme + "__" + name + ".tga") if SANDBOX else os.path.join(OUT, theme, name + ".tga")
            write(path, rgba)
        print(f"{theme}: {len(names)} files")


if __name__ == "__main__":
    main()
