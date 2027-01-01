#!/usr/bin/env python3
"""Generates the per theme chrome: Media/Textures/themes/<theme>/*.tga and Core/ThemeChromeData.lua (the file manifest).

Synthwave is today's look and needs nothing here. Every other theme of mockups/ui-themes-2026-11-25.html gets the pieces its
chrome shape, bar fill and cast bar look call for, under the SAME file names the Synthwave pieces have, so Theme.lua can
swap a path for the themed one (Theme.Tex) and every nine-slice caller keeps its margins:

    shape     Shades      cut      (same cut as Synthwave: only the button face is re-baked for its violet)
              Viking      stair    all four corners stepped, the step box is the chamfer c (u = c // 2, d = 2u); Hearth is the
                                   folder viking and Runestone, its stone colourway, the folder runestone (own button faces)
              Ice         stair    the same steps in 1 px pixel art (crisp frost on navy)
              Fire        blade    top right and bottom left cut (the mirror of the Synthwave cut)
              Classic     bevel    all four corners cut at 45 degrees
              Minimalist  cut      Synthwave's cut; only the flat button face and a solid cast bar are baked (folder mini)
              Minimalist  none     the square option: square, 1 px flat edge (folder minisq)

    slice_cut2_{fill,button,outline,glow}[_c2|_c3|_c4].tga, slice_cut2_border_c{2,3,4,6}.tga, slice_cut2_erase_c{4,6}.tga
        32x32 nine-slice sets exactly as generate_cut_corner_outline.py and generate_cut_pieces.py make them (margin = c, glow
        margin = 4 + c, stroke 1.0, the button face a baked vertical gradient from the theme's panel colour)
    cast_chevron_{fill,outline,glow,burst,strip}.tga   the cast bar look of the theme (plank, diamond, flame, solid) on the same
        canvases as the chevron set (64 / 128 / 32x16, drawn pointing right, white with the shape in alpha)
    bar_fill.tga   the bar fill (iron ramp, shards, heat ramp); grey, tinted by the bar colour. Tiled when the
        manifest says so (a StatusBar fill the engine crops, never counted in Lua: health and power are secret numbers)
    grid.tga   the perspective floor behind the action bars: its own 2048x256 picture per theme (Viking gold runes, Runestone
        red runes), under Synthwave's file name, so ActionBars.lua asks Theme.Tex for grid.tga and gets the theme's. The
        pictures are drawn by generate_grid.py (FLOORS); this script bakes them and lists them in the manifest

The pieces a bar corner is built from (fill_cut, anti_cut, border_cut, glow_corner_cut) are not baked: they are tied to the
top left / bottom right cut in Theme.lua's code and stay the Synthwave cut (see themes.md, phase 2 leftovers).

Pure stdlib, like every generator here (a real run also imports generate_grid.py for the floors and
generate_theme_materials.py for the materials, which need numpy; the asset test's sandbox run imports neither). Output: 18 byte header, image type 2, descriptor 0x28, BGRA top to bottom.

    python generate_theme_chrome.py
"""

import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "forever-stuwave")
# FS_ASSET_OUTPUT_DIR (the asset test's sandbox) gets every file flat as <theme>__<name>.tga and no manifest, so a test run
# never touches the addon tree.
SANDBOX = os.environ.get("FS_ASSET_OUTPUT_DIR")
OUT = SANDBOX or os.path.join(ROOT, "Media", "Textures", "themes")
MANIFEST = os.environ.get("FS_THEME_MANIFEST") or (None if SANDBOX else os.path.join(ROOT, "Core", "ThemeChromeData.lua"))

SLICE = 32
GLOW_PAD = 4
STROKE = 1.0
SS = 5
CUTS = (2, 3, 4, 6)

# Viking's chrome: Hearth (folder viking, the iron and gold colourway) and Runestone (folder runestone, the red one) are two
# theme entries over the same stair shape, plank cast bar and iron fill, each with its own folder so Theme.Tex finds its own
# floor (generate_grid.py FLOORS) and its own key face.
VIKING = {"shape": "stair", "cast": "plank", "fill": "iron"}

# theme: shape kind, button gradient (top, bottom), cast look, bar fill.
THEMES = {
    # Shades keeps Synthwave's shapes, cast bar and fill: only the key face takes its muted blue
    "shades": {"shape": "cut", "grad": ((0x13, 0x25, 0x3f), (0x0e, 0x1a, 0x38)), "cast": None, "fill": None, "only_button": True},
    "viking": dict(VIKING, grad=((0x1e, 0x18, 0x12), (0x0f, 0x0e, 0x0d))),
    "runestone": dict(VIKING, grad=((0x2a, 0x2c, 0x32), (0x1d, 0x1e, 0x22))),
    "ice": {"shape": "stair", "grad": ((0x12, 0x31, 0x5a), (0x0a, 0x1a, 0x33)), "cast": "diamond", "fill": "shards"},
    "fire": {"shape": "blade", "grad": ((0x3a, 0x13, 0x08), (0x1c, 0x0a, 0x06)), "cast": "flame", "fill": "heat"},
    # Classic: four small cut corners, the glossy fill and a plain cast bar (the bronze frame is in generate_theme_materials.py)
    "classic": {"shape": "bevel", "grad": ((0x33, 0x24, 0x18), (0x17, 0x0e, 0x08)), "cast": "solid", "fill": "gloss"},
    # Keep: square corners and an oak key face; Tome: scooped (concave) corners and a leather one. Both share Classic's frame code.
    "keep": {"shape": "none", "grad": ((0x3a, 0x28, 0x18), (0x1a, 0x10, 0x09)), "cast": "solid", "fill": "gloss"},
    "tome": {"shape": "scoop", "grad": ((0x42, 0x1c, 0x18), (0x1e, 0x0b, 0x09)), "cast": "solid", "fill": "gloss"},
    # Minimalist is the Synthwave cut with a flat Tokyo Night key face; "minisq" is the square option (the old full set)
    "mini": {"shape": "cut", "grad": ((0x16, 0x16, 0x1e), (0x16, 0x16, 0x1e)), "cast": "solid", "fill": None, "only_button": True},
    "minisq": {"shape": "none", "grad": ((0x16, 0x16, 0x1e), (0x16, 0x16, 0x1e)), "cast": "solid", "fill": None},
}

# Synthwave's Neon slider (Core/ThemeTokens.lua theme.neon) blends every colour live, but a baked file cannot blend: the slider
# wears the nearest of these steps. neon<N> is Synthwave at N % neon, its key face the Synthwave face (#241640 to #160c2b,
# generate_cut_corner_outline.py) moved toward the Shades face by 1 - N / 100; 0 is Shades' own folder.
SYNTH_GRAD = ((0x24, 0x16, 0x40), (0x16, 0x0C, 0x2B))
NEON_STEPS = (25, 50, 75)


def neon_grad(neon):
    t = 1 - neon / 100
    shades = THEMES["shades"]["grad"]
    return tuple(tuple(int(round(a + (b - a) * t)) for a, b in zip(SYNTH_GRAD[i], shades[i])) for i in range(2))


for _step in NEON_STEPS:
    THEMES[f"neon{_step}"] = {"shape": "cut", "grad": neon_grad(_step), "cast": None, "fill": None, "only_button": True}


# ---- shapes -------------------------------------------------------------------------------------------------------------

SCOOP = 0.8     # a scoop's radius as a share of the chamfer, so the whole arc (and a stroke inside it) stays in the corner slice


def scoop_polygon(x0, y0, x1, y1, c, t=0.0):
    """The plate with a concave quarter circle out of each corner, inset by t. The circles keep their centres, so their radius
    grows by t and a ring between two insets is as thick round the corner as along the side."""
    r = c * SCOOP + t
    a0 = math.asin(min(1.0, t / r))
    steps = [a0 + (math.pi / 2 - 2 * a0) * i / 12.0 for i in range(13)]
    arc = [(r * math.cos(a), r * math.sin(a)) for a in steps]      # from the top edge round to the side
    return ([(x0 + x, y0 + y) for x, y in reversed(arc)] + [(x1 - x, y0 + y) for x, y in arc]
            + [(x1 - x, y1 - y) for x, y in reversed(arc)] + [(x0 + x, y1 - y) for x, y in arc])


def polygon(kind, x0, y0, x1, y1, c):
    """Vertices, clockwise in a y down raster, of the plate `kind` of chamfer c on the rect [x0,x1] x [y0,y1]."""
    if kind == "none" or c <= 0:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if kind == "scoop":
        return scoop_polygon(x0, y0, x1, y1, c)
    if kind == "stair":
        u = max(1, int(c) // 2)
        d = 2 * u
        return [
            (x0, y0 + d), (x0 + u, y0 + d), (x0 + u, y0 + u), (x0 + d, y0 + u), (x0 + d, y0),
            (x1 - d, y0), (x1 - d, y0 + u), (x1 - u, y0 + u), (x1 - u, y0 + d), (x1, y0 + d),
            (x1, y1 - d), (x1 - u, y1 - d), (x1 - u, y1 - u), (x1 - d, y1 - u), (x1 - d, y1),
            (x0 + d, y1), (x0 + d, y1 - u), (x0 + u, y1 - u), (x0 + u, y1 - d), (x0, y1 - d),
        ]
    cuts = {"cut": (c, 0, c, 0), "blade": (0, c, 0, c), "bevel": (c, c, c, c)}.get(kind)
    if kind == "crystal":
        h = max(1.0, c / 2.0)
        cuts = (c, h, c, h)
    tl, tr, br, bl = cuts
    pts = []
    pts += [(x0, y0 + tl), (x0 + tl, y0)] if tl else [(x0, y0)]
    pts += [(x1 - tr, y0), (x1, y0 + tr)] if tr else [(x1, y0)]
    pts += [(x1, y1 - br), (x1 - br, y1)] if br else [(x1, y1)]
    pts += [(x0 + bl, y1), (x0, y1 - bl)] if bl else [(x0, y1)]
    return pts


def inner_polygon(kind, t, size, c):
    """The same plate on the rect inset by t. A diagonal cut shrinks by t * (2 - sqrt 2) so the stroke stays t wide across
    it; a step keeps its size (the chain moves by (t, t), so every edge is t thick)."""
    if kind == "scoop":
        return scoop_polygon(0, 0, size, size, c, t)
    if kind in ("cut", "blade", "bevel", "crystal"):
        c = max(c - t * (2.0 - math.sqrt(2.0)), 0.0)
    return polygon(kind, t, t, size - t, size - t, c)


def inside(px, py, pts):
    """Even odd point in polygon."""
    hit = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
            hit = not hit
        j = i
    return hit


def coverage(x, y, pts, ss=SS):
    hits = 0
    for sy in range(ss):
        for sx in range(ss):
            if inside(x + (sx + 0.5) / ss, y + (sy + 0.5) / ss, pts):
                hits += 1
    return hits / (ss * ss)


def edge_distance(px, py, pts):
    best = float("inf")
    n = len(pts)
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        t = ((px - ax) * ex + (py - ay) * ey) / (ex * ex + ey * ey)
        t = min(max(t, 0.0), 1.0)
        best = min(best, math.hypot(px - (ax + t * ex), py - (ay + t * ey)))
    return best


# ---- tga ----------------------------------------------------------------------------------------------------------------

def write(path, rows, w, h):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    header = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 0x28)
    with open(path, "wb") as fh:
        fh.write(header)
        fh.write(bytes(rows))


def px(r, g, b, a):
    return bytes((int(b), int(g), int(r), int(round(max(0.0, min(1.0, a)) * 255))))


def white(a):
    return px(255, 255, 255, a)


# ---- nine slice sets ----------------------------------------------------------------------------------------------------

def slice_fill(kind, c, grad=None):
    pts = polygon(kind, 0, 0, SLICE, SLICE, c)
    rows = bytearray()
    for y in range(SLICE):
        if grad:
            t = y / (SLICE - 1)
            r, g, b = (round(grad[0][i] + (grad[1][i] - grad[0][i]) * t) for i in range(3))
        else:
            r = g = b = 255
        for x in range(SLICE):
            rows += px(r, g, b, coverage(x, y, pts))
    return rows


def slice_stroke(kind, c):
    outer = polygon(kind, 0, 0, SLICE, SLICE, c)
    inner = inner_polygon(kind, STROKE, SLICE, c)
    rows = bytearray()
    for y in range(SLICE):
        for x in range(SLICE):
            rows += white(max(coverage(x, y, outer) - coverage(x, y, inner), 0.0))
    return rows


def slice_glow(kind, c):
    pts = polygon(kind, GLOW_PAD, GLOW_PAD, SLICE - GLOW_PAD, SLICE - GLOW_PAD, c)
    rows = bytearray()
    for y in range(SLICE):
        for x in range(SLICE):
            cx, cy = x + 0.5, y + 0.5
            if inside(cx, cy, pts):
                a = 0.0
            else:
                d = edge_distance(cx, cy, pts)
                a = 0.0 if d >= GLOW_PAD else (1.0 - d / GLOW_PAD) ** 2
            rows += white(a)
    return rows


def slice_erase(kind, c):
    """An opaque wedge in each corner slice where the stroked plate is cut away (the nameplate's fill erase)."""
    inner = inner_polygon(kind, STROKE, SLICE, c)
    rows = bytearray()
    for y in range(SLICE):
        for x in range(SLICE):
            corner = (x < c or x >= SLICE - c) and (y < c or y >= SLICE - c)
            a = (1.0 - coverage(x, y, inner)) if corner else 0.0
            # only the part of the corner outside the stroke's inner edge, not the stroke itself
            rows += white(a if corner else 0.0)
    return rows


def chrome_files(theme, spec):
    kind = spec["shape"]
    out = {}
    names = lambda base, c: base if c == 6 else f"{base}_c{c}"  # noqa: E731
    for c in CUTS:
        out[names("slice_cut2_button", c) + ".tga"] = (lambda c=c: slice_fill(kind, c, spec["grad"]))
        if spec.get("only_button"):
            continue
        out[names("slice_cut2_fill", c) + ".tga"] = (lambda c=c: slice_fill(kind, c))
        out[names("slice_cut2_outline", c) + ".tga"] = (lambda c=c: slice_stroke(kind, c))
        out[names("slice_cut2_glow", c) + ".tga"] = (lambda c=c: slice_glow(kind, c))
        out[f"slice_cut2_border_c{c}.tga"] = (lambda c=c: slice_stroke(kind, c))
    if not spec.get("only_button"):
        for c in (4, 6):
            out[f"slice_cut2_erase_c{c}.tga"] = (lambda c=c: slice_erase(kind, c))
    return out


# ---- cast bar looks -----------------------------------------------------------------------------------------------------

def cast_polygon(look, s):
    """The shape of the cast bar piece in a box of s by s, pointing right."""
    k = s / 64.0
    shapes = {
        "plank": [(0, 0), (53, 0), (53, 64), (0, 64)],
        "diamond": [(32, 2), (62, 32), (32, 62), (2, 32)],
        "flame": [(0, 6), (30, 14), (22, 24), (58, 32), (22, 40), (30, 50), (0, 58)],
        "solid": [(0, 0), (64, 0), (64, 64), (0, 64)],
    }
    return [(x * k, y * k) for x, y in shapes[look]]


def cast_fill(look):
    pts = cast_polygon(look, 64)
    return bytearray(b"".join(white(coverage(x, y, pts)) for y in range(64) for x in range(64))), 64, 64


def cast_outline(look):
    outer = cast_polygon(look, 64)
    inner = [(64 / 2 + (x - 32) * 0.82, 64 / 2 + (y - 32) * 0.82) for x, y in outer]
    return bytearray(b"".join(white(max(coverage(x, y, outer) - coverage(x, y, inner), 0.0))
                              for y in range(64) for x in range(64))), 64, 64


def cast_glow(look, burst=False):
    box = cast_polygon(look, 64)
    pts = [(x + 32, y + 32) for x, y in box]
    rows = bytearray()
    for y in range(128):
        for x in range(128):
            cx, cy = x + 0.5, y + 0.5
            d = edge_distance(cx, cy, pts)
            a = max(0.0, 1.0 - d / 26.0) ** 2 * 0.9
            if burst and inside(cx, cy, pts):
                a = 1.0
            elif inside(cx, cy, pts):
                a = max(a, 0.0)
            rows += white(a)
    return rows, 128, 128


def cast_strip(look):
    """32x16, two pieces on a 16 texel pitch (the strip tiles with SetHorizTile)."""
    pts = [(x * 0.25 + 1, y * 0.25) for x, y in cast_polygon(look, 64)]
    pts = [(x * (13 / 15.0), y) for x, y in pts]
    rows = bytearray()
    for y in range(16):
        for x in range(32):
            a = coverage(x % 16, y, pts)
            rows += white(a)
    return rows, 32, 16


def cast_files(look):
    return {
        "cast_chevron_fill.tga": lambda: cast_fill(look),
        "cast_chevron_outline.tga": lambda: cast_outline(look),
        "cast_chevron_glow.tga": lambda: cast_glow(look),
        "cast_chevron_burst.tga": lambda: cast_glow(look, burst=True),
        "cast_chevron_strip.tga": lambda: cast_strip(look),
    }


# ---- bar fills ----------------------------------------------------------------------------------------------------------

def grey(v, a=1.0):
    v = int(round(v * 255))
    return px(v, v, v, a)


def bar_fill(kind):
    """Grey tiles the bar colour tints (white keeps the colour, darker greys are the seams and shade)."""
    rows = bytearray()
    if kind == "iron":        # 8 x 16 stretched, a soot ramp: bright on top, a darker foot (no planks, no seams)
        for y in range(16):
            for x in range(8):
                rows += grey(1.0 - 0.34 * y / 15.0)
        return rows, 8, 16, False
    if kind == "gloss":       # 8 x 16 stretched, the game's own bar shine: a bright band above the middle, an even body, a dark foot
        for v in (0.55, 0.84, 1.0, 1.0, 0.94, 0.80, 0.70, 0.66, 0.66, 0.66, 0.66, 0.66, 0.65, 0.62, 0.54, 0.42):
            rows += grey(v) * 8
        return rows, 8, 16, False
    if kind == "shards":      # 16 x 16, diagonal light strokes over a slightly darker body
        for y in range(16):
            for x in range(16):
                on = ((x + y) % 16) < 3
                rows += grey(1.0 if on else 0.80 + 0.08 * (1.0 - y / 15.0))
        return rows, 16, 16, True
    if kind == "heat":        # 64 x 16 stretched, dark to bright along the bar
        for y in range(16):
            for x in range(64):
                rows += grey(0.5 + 0.5 * x / 63.0)
        return rows, 64, 16, False
    for y in range(16):       # soft: 64 x 16 stretched, a quiet ramp
        for x in range(64):
            rows += grey(0.9 + 0.1 * x / 63.0)
    return rows, 64, 16, False


# ---- corner pieces -------------------------------------------------------------------------------------------------------
# The 16x16 TOP-LEFT pieces the bar and panel code places at a corner and flips for the others (fill_cut, anti_cut,
# anti_cut_br, border_cut, glow_corner_cut: the same names and canvas as generate_cut_pieces.py). A diagonal cut flips to any
# corner, so Blade, Bevel and Crystal use Synthwave's files; only the stair and the scoop need their own pieces.

PIECE = 16
BIG = 64.0


def corner_plate(kind, c, t=0):
    """The plate inset by t on a rect big enough that no other corner is in a 16 canvas."""
    return inner_polygon(kind, t, BIG, c)


def piece_rows(alpha_at):
    rows = bytearray()
    for y in range(PIECE):
        for x in range(PIECE):
            rows += white(alpha_at(x, y))
    return rows


def fill_piece(kind, c):
    pts = corner_plate(kind, c)
    return piece_rows(lambda x, y: coverage(x, y, pts))


def anti_piece(kind, c):
    """Erases the notch of a fill's square corner: opaque inside the notch down to the plate inset by one."""
    outer = corner_plate(kind, c)
    inner = corner_plate(kind, c, 1)
    d = 2 * max(1, int(c) // 2)

    def alpha(x, y):
        if x >= d + 1 or y >= d + 1:
            return 0.0
        return max(1.0 - coverage(x, y, inner), 0.0)

    return piece_rows(alpha)


def anti_piece_br(kind, c):
    src = anti_piece(kind, c)
    out = bytearray()
    for y in range(PIECE):
        for x in range(PIECE):
            at = ((PIECE - 1 - y) * PIECE + (PIECE - 1 - x)) * 4
            out += src[at:at + 4]
    return out


def border_piece(kind, c, t):
    outer = corner_plate(kind, c)
    inner = corner_plate(kind, c, t)
    return piece_rows(lambda x, y: max(coverage(x, y, outer) - coverage(x, y, inner), 0.0))


def glow_corner(kind):
    """32x32 halo of the top left corner: the box [-8, 6]^2 around the plate corner, 1 on the plate edge fading to 0 at 8."""
    c, g, size = 6, 8, 32
    scale = size / float(c + g)
    pts = corner_plate(kind, c)
    rows = bytearray()
    for y in range(size):
        for x in range(size):
            px_, py_ = (x + 0.5) / scale - g, (y + 0.5) / scale - g
            if inside(px_, py_, pts):
                a = 0.0
            else:
                d = edge_distance(px_, py_, pts)
                a = 0.0 if d >= g else (1.0 - d / g) ** 2
            rows += white(a)
    return rows, size, size


def piece_files(kind):
    """{ file name: () -> (rows, w, h) } for the shapes that need their own corner pieces."""
    if kind not in ("stair", "scoop"):
        return {}
    out = {}
    for c in CUTS:
        out[f"fill_cut_c{c}.tga"] = (lambda c=c: (fill_piece(kind, c), PIECE, PIECE))
        out[f"anti_cut_c{c}.tga"] = (lambda c=c: (anti_piece(kind, c), PIECE, PIECE))
        out[f"anti_cut_br_c{c}.tga"] = (lambda c=c: (anti_piece_br(kind, c), PIECE, PIECE))
        out[f"border_cut_c{c}_t1.tga"] = (lambda c=c: (border_piece(kind, c, 1), PIECE, PIECE))
    out["border_cut_c6_t2.tga"] = lambda: (border_piece(kind, 6, 2), PIECE, PIECE)
    out["glow_corner_cut.tga"] = lambda: glow_corner(kind)
    return out


# ---- the Shaman totem piece for a square top left corner -----------------------------------------------------------------

def totem_piece_files(shape):
    """The four layers of the totem tab's hover piece (Modules/ActionBars/TotemPiece.lua) for a shape whose top left corner
    is square (Blade, None): the piece's lower left edge is parallel to the button's top left chamfer, so with no chamfer it
    is a plain rectangle. Same file names and canvas as the Synthwave layers, baked by generate_totem_piece.py with its
    polygon swapped; shapes that cut the top left keep the Synthwave files."""
    # the asset test runs a lone copy of this script in a sandbox (no sibling generator, a fixed expected file set)
    if shape not in ("blade", "none") or SANDBOX:
        return {}
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import generate_totem_piece as gtp
    square = [(0.0, gtp.TOP), (gtp.BTN_W, gtp.TOP), (gtp.BTN_W, -gtp.SEAM), (0.0, -gtp.SEAM)]

    def layer(fn):
        def make(path):
            keep = gtp.PIECE
            gtp.PIECE = square
            try:
                gtp.write_tga(path, fn())
            finally:
                gtp.PIECE = keep
        return make
    def square_mask(path):
        # the minimap face's mask with no top left nick (generate_mask_minimap_tl.py bakes the Synthwave one): a solid square
        write(path, white(1.0) * (64 * 64), 64, 64)

    def square_tab_end(path):
        # the cast bar tab's end cap (tab_slant.tga is a 45 degree wedge): a solid block, so the tab has square ends
        write(path, white(1.0) * (32 * 32), 32, 32)

    import generate_frame_style_bars as gfb
    import shutil
    import tempfile

    def taper_free(name):
        # the Fighting game frame's bars (fg_hp_*, fg_mp_*) are leaning rectangles; with no lean they are plain rectangles
        def make(path):
            with tempfile.TemporaryDirectory() as tmp:
                gfb.make(tmp, "fg_hp", 188, 26, 0, 2, 256, 32)
                gfb.make(tmp, "fg_mp", 188, 10, 0, 1, 256, 16)
                shutil.copyfile(os.path.join(tmp, name), path)
        return make

    taper = {}
    for base in ("fg_hp", "fg_mp"):
        for part in ("track", "edge", "fill"):
            for suffix in ("", "_r"):
                name = "%s_%s%s.tga" % (base, part, suffix)
                taper[name] = taper_free(name)

    return {
        **taper,
        "tab_slant.tga": square_tab_end,
        "mask_minimap_tl.tga": square_mask,
        "totem_piece_fill.tga": layer(gtp.piece_fill), "totem_piece_scan.tga": layer(gtp.piece_scan),
        "totem_piece_glow.tga": layer(gtp.piece_glow), "totem_piece_edge.tga": layer(gtp.piece_edge),
    }


# ---- the floor behind the action bars -----------------------------------------------------------------------------------

def floor_files(theme):
    """{ file name: make(path) } for the floor pictures generate_grid.py draws for `theme` (none for a theme without one).
    The asset test runs a lone copy of this script in a sandbox with no sibling generator and a fixed expected file set, so
    the floors are baked (and covered by their own test) only in a real run."""
    if SANDBOX:
        return {}
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import generate_grid as gg

    def baker(name):
        return lambda path: gg.bake_floor(theme, name, path)
    return {name: baker(name) for name in gg.FLOORS.get(theme, {})}


# ---- the materials -------------------------------------------------------------------------------------------------------

# A file a theme shares with another theme's folder instead of baking twice: { theme: { file name: "<folder>/<file name>" } }.
# The square Minimalist wears the cut one's floor.
ALIASES = {"minisq": {"grid.tga": "mini/grid.tga"}}


def material_names(theme):
    """The m_*.tga pieces (and Shades' thinned tab foot) generate_theme_materials.py bakes for `theme`. The asset test runs this
    script alone in a sandbox with a fixed expected file set, so the materials are baked, and listed, only in a real run."""
    if SANDBOX:
        return []
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import generate_theme_materials as gtm
    return gtm.material_files().get(theme, [])


# ---- main ---------------------------------------------------------------------------------------------------------------

def main():
    manifest = {}
    if not SANDBOX:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import generate_theme_materials as gtm
        gtm.main()
    for theme, spec in THEMES.items():
        folder = os.path.join(OUT, theme)

        def at(name, theme=theme, folder=folder):
            return os.path.join(OUT, theme + "__" + name) if SANDBOX else os.path.join(folder, name)
        files = []
        for name, make in chrome_files(theme, spec).items():
            write(at(name), make(), SLICE, SLICE)
            files.append(name)
        for name, make in piece_files(spec["shape"]).items():
            rows, w, h = make()
            write(at(name), rows, w, h)
            files.append(name)
        for name, make in totem_piece_files(spec["shape"]).items():
            os.makedirs(os.path.dirname(at(name)), exist_ok=True)
            make(at(name))
            files.append(name)
        for name, make in floor_files(theme).items():
            make(at(name))
            files.append(name)
        files += material_names(theme)
        files += list(ALIASES.get(theme, {}))
        if spec["cast"]:
            for name, make in cast_files(spec["cast"]).items():
                rows, w, h = make()
                write(at(name), rows, w, h)
                files.append(name)
        fill = None
        if spec["fill"]:
            rows, w, h, tile = bar_fill(spec["fill"])
            write(at("bar_fill.tga"), rows, w, h)
            fill = tile
        manifest[theme] = (spec["shape"], sorted(files), fill, spec["cast"])
        print(f"{theme}: {len(files)} files")
    if not MANIFEST:
        return
    lines = [
        "-- GENERATED by tools/assets/generate_theme_chrome.py: do not edit. The per theme texture files under",
        "-- Media/Textures/themes/<dir>/ (same file names as the Synthwave pieces) and what each theme's fill and cast look are.",
        "local _, FS = ...",
        "FS.ThemeChrome = {",
    ]
    for theme, (shape, files, fill, cast) in manifest.items():
        lines.append(f'    {theme} = {{ dir = "{theme}", shape = "{shape}", cast = {"%r" % cast if cast else "nil"}, '.replace("'", '"')
                     + f'barFill = {"nil" if fill is None else ("true" if fill else "false")},')
        lines.append("        files = {")
        for name in files:
            alias = ALIASES.get(theme, {}).get(name)
            lines.append(f'            ["{name}"] = "{alias}",' if alias else f'            ["{name}"] = true,')
        lines.append("        } },")
    lines.append("}")
    with open(MANIFEST, "w", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    print("wrote", MANIFEST)


if __name__ == "__main__":
    main()
