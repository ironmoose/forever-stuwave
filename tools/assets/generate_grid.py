#!/usr/bin/env python3
"""Bakes grid.tga: the synthwave perspective floor that sits behind the action
bars, matching the design mockup rather than approximating it.

WoW cannot do CSS 3D transforms, so the mockup's construction is reproduced by
inverse-mapping every texture pixel back through the same transform the browser
applies and asking "is this pixel on a grid line". The mockup builds the grid
from THREE stacked layers (full CSS in the design mockup):

  .gridgrad    violet radial wash + vertical gradient, below the horizon
  .gridlines   cyan VERTICAL + pink HORIZONTAL lines, rotateX(76deg) under
               perspective:520px with perspective-origin 50% 0%
  .gridhorizon a 2px WHITE bar with a heavy cyan bloom -- the horizon itself

The previous grid.tga had none of the perspective convergence, no pink
horizontals and no glowing horizon, which is what "missing the coolest parts"
referred to.

CSS transform chain, reproduced exactly
---------------------------------------
Working in .gridwrap coordinates (W x H = the whole texture):

  .gridlines spans x in [-0.60W, 1.60W], y in [0.35H, 1.60H]
  transform-origin: top center      -> (0.5W, 0.35H)
  perspective-origin: 50% 0%        -> (0.5W, 0)
  transform: rotateX(76deg)

For a plane point (u, v), with dv = v - 0.35H and theta = 76deg, CSS rotateX
gives y' = dv*cos(theta), z' = dv*sin(theta) (+z is toward the viewer, so the
bottom of the floor swings toward the camera and is magnified -- a receding
floor). The perspective divide about the perspective-origin is then:

  scale = d / (d - z')
  sx    = 0.5W + (u - 0.5W) * scale
  sy    = (0.35H + dv*cos(theta)) * scale

Rasterising needs the inverse. Solving the sy equation for dv:

  sy*(d - dv*s) = (a + dv*c)*d        where a = 0.35H, c = cos, s = sin
  dv = d*(sy - a) / (c*d + sy*s)

then scale follows and u = 0.5W + (sx - 0.5W)/scale. Pixels above the horizon
(dv <= 0) or past the vanishing point are simply not on the floor.

On the one resolution-dependent constant
----------------------------------------
The mockup hardcodes `perspective: 520px` in CSS pixels while the grid element
itself is sized as a percentage of the planner canvas, so the rendered look
genuinely changes with browser window size -- there is no single pixel-exact
answer to match. PERSPECTIVE_OVER_HEIGHT below pins the ratio that actually
governs the shape, derived for a typical planner canvas (screen element approx
1600px wide for the 2560px virtual screen, making the 183px-tall grid section
render about 114px tall, so 520/114 ~= 4.5). Line DENSITY has the same
dependency, hence CSS_CANVAS_W. Both are named and isolated here: if the player
says the convergence or the line spacing reads wrong against the mockup, these
two numbers are the tuning surface and nothing else needs to move.

Pure stdlib except numpy, which the repo already depends on; numpy keeps the
inverse map and the 3x supersample readable and fast. Output matches the other
generators: 18-byte header, image type 2, descriptor 0x28 (top-left origin,
8 alpha bits), BGRA top-to-bottom, no footer.

The floor of each theme
-----------------------
The other themes draw their own floor on the SAME plane: the same transform, the same
2048x256 canvas, the same horizon row, so the Console's geometry never moves with the
theme. Only the surface changes (FLOORS below, one function per picture):

  Viking       loose stones on dark ground, glowing gold runes on some (Hearth, the iron and
               gold colourway; folder themes/viking/)
  Runestone    the same floor with red runes (Viking's other colourway; its own
               folder themes/runestone/, the same chrome as Viking)
  Shades       Synthwave's grid with the volume down
  Ice          a frozen lake: cracks and a sheen
  Fire         lava: glowing cracks over heat
  Minimalist   one hairline on the horizon and no floor

Synthwave is the code above, untouched, and stays byte for byte what it was
(tools/themefloors-harness.py pins its SHA-256). A static texture carries the glow and
the sheen; nothing here animates.

    python generate_grid.py                  # Media/Textures/grid.tga (Synthwave)
    python generate_grid.py --theme ice      # Media/Textures/themes/ice/grid.tga
    python generate_grid.py --theme all      # every themed floor

tools/assets/generate_theme_chrome.py bakes the themed floors itself and lists them in
Core/ThemeChromeData.lua, which is what makes Theme.Tex answer them; run that generator
after adding a floor here.
"""

import argparse
import functools
import os
import struct
from types import SimpleNamespace

import numpy as np

# --- output -----------------------------------------------------------------
# WoW silently refuses to render a file texture whose dimensions are not powers
# of two. The first version of this was 2048x146 -- chosen to match the frame's
# 2560x183 aspect -- and drew absolutely nothing in game, with no error. Every
# other texture in media/ is power-of-two (128x128, 4x128, 64x64); this one has
# to be too.
#
# So the texture is 2048x256, but the perspective is still solved for the shape
# the frame ACTUALLY displays (FS.Layout.grid, 2560x183). DISPLAY_H is that
# aspect expressed at our texture width; the raster samples display space and
# writes it stretched across 256 rows, which WoW then squashes back to 183 when
# it fills the frame. Net result: correct geometry on screen, legal dimensions
# on disk.
OUT_W = 2048
OUT_H = 256
SUPERSAMPLE = 3

GRID_FRAME_W = 2560.0   # FS.Layout.grid.w
GRID_FRAME_H = 183.0    # FS.Layout.grid.h
DISPLAY_H = OUT_W * (GRID_FRAME_H / GRID_FRAME_W)

# --- transform (from the CSS above) -----------------------------------------
ROTATE_X_DEG = 76.0
HORIZON_FRAC = 0.35          # .gridlines top / .gridhorizon top
PLANE_LEFT = -0.60           # .gridlines left:-60%
PLANE_RIGHT = 1.60           # .gridlines right:-60%  -> extends to 160%
PLANE_BOTTOM = 1.60          # .gridlines bottom:-60%
PERSPECTIVE_OVER_HEIGHT = 4.5

# --- line density (CSS px, converted via CSS_CANVAS_W) ----------------------
CSS_CANVAS_W = 1600.0        # rendered width of the 2560px virtual screen
VERT_PERIOD_CSS = 46.0       # repeating-linear-gradient(90deg, ... 2px 46px)
VERT_WIDTH_CSS = 2.0
HORIZ_PERIOD_CSS = 40.0      # repeating-linear-gradient(0deg, ... 2px 40px)
HORIZ_WIDTH_CSS = 2.0

# --- palette (exact values from the mockup CSS) -----------------------------
CYAN = (34, 224, 255)        # rgba(34,224,255,.95) verticals
PINK = (255, 46, 151)        # rgba(255,46,151,.9) horizontals
VERT_ALPHA = 0.95
HORIZ_ALPHA = 0.90
GRAD_TOP = (12, 6, 32)       # #0c0620
GRAD_MID = (27, 11, 48)      # #1b0b30
GRAD_BOT = (37, 15, 66)      # #250f42
GRAD_OPACITY = 0.60          # .gridgrad opacity:.6
VIOLET = (124, 58, 237)      # radial-gradient(... rgba(124,58,237,.35) ...)
VIOLET_ALPHA = 0.35
HORIZON_GLOW_CYAN = (34, 224, 255)


def _plane_coords(sx, sy, w, h):
    """Inverse of the CSS transform: screen pixel -> (u, v) on the floor plane.

    Returns (u, dv, on_plane) where dv is depth below the horizon in plane
    space. on_plane is False above the horizon and beyond the vanishing point.
    """
    theta = np.radians(ROTATE_X_DEG)
    c, s = np.cos(theta), np.sin(theta)
    a = HORIZON_FRAC * h
    d = PERSPECTIVE_OVER_HEIGHT * h

    denom = c * d + sy * s
    # denom == 0 is the vanishing point; guard so the divide is quiet.
    safe = np.where(np.abs(denom) < 1e-9, 1e-9, denom)
    dv = d * (sy - a) / safe

    z = dv * s
    scale_denom = d - z
    ok = (dv > 0) & (scale_denom > 1e-6) & (dv <= PLANE_BOTTOM * h)
    scale = d / np.where(scale_denom > 1e-6, scale_denom, 1e-6)

    u = 0.5 * w + (sx - 0.5 * w) / scale
    on_plane = ok & (u >= PLANE_LEFT * w) & (u <= PLANE_RIGHT * w)
    return u, dv, on_plane


def _line_mask(coord, period, width):
    """Coverage in [0,1] for a repeating line pattern, with 1px soft edges so
    the supersampled result does not alias into dashes at the horizon."""
    phase = np.mod(coord, period)
    dist = np.minimum(phase, period - phase)
    return np.clip((width * 0.5 + 0.5 - dist), 0.0, 1.0)


def build_rgba():
    w, rows = OUT_W * SUPERSAMPLE, OUT_H * SUPERSAMPLE
    ys, xs = np.mgrid[0:rows, 0:w]
    sx = (xs + 0.5).astype(np.float64)

    # Every geometric term below works in DISPLAY space (the 2560x183 shape the
    # frame is drawn at), not texture space, so the perspective is right on
    # screen rather than right on disk.
    h = DISPLAY_H * SUPERSAMPLE
    sy = (ys + 0.5).astype(np.float64) * (h / rows)

    px_per_css = (OUT_W * SUPERSAMPLE) / CSS_CANVAS_W
    vert_period = VERT_PERIOD_CSS * px_per_css
    vert_width = VERT_WIDTH_CSS * px_per_css
    horiz_period = HORIZ_PERIOD_CSS * px_per_css
    horiz_width = HORIZ_WIDTH_CSS * px_per_css

    rgb = np.zeros((rows, w, 3), dtype=np.float64)
    alpha = np.zeros((rows, w), dtype=np.float64)

    horizon_y = HORIZON_FRAC * h

    # --- .gridgrad: vertical gradient + violet radial, below the horizon ----
    below = sy >= horizon_y
    t = np.clip((sy - horizon_y) / max(h - horizon_y, 1.0), 0.0, 1.0)
    # linear-gradient(180deg, #0c0620 0%, #1b0b30 60%, #250f42 100%)
    grad = np.zeros((rows, w, 3))
    lo = t < 0.60
    for ch in range(3):
        first = GRAD_TOP[ch] + (GRAD_MID[ch] - GRAD_TOP[ch]) * (t / 0.60)
        second = GRAD_MID[ch] + (GRAD_BOT[ch] - GRAD_MID[ch]) * ((t - 0.60) / 0.40)
        grad[:, :, ch] = np.where(lo, first, second)

    # radial-gradient(120% 140% at 50% 0%, rgba(124,58,237,.35), transparent 60%)
    rx = (sx - 0.5 * w) / (1.20 * w * 0.5)
    ry = (sy - 0.0) / (1.40 * h)
    rr = np.sqrt(rx * rx + ry * ry)
    violet_a = np.clip(1.0 - rr / 0.60, 0.0, 1.0) * VIOLET_ALPHA
    for ch in range(3):
        grad[:, :, ch] = grad[:, :, ch] * (1 - violet_a) + VIOLET[ch] * violet_a

    grad_a = np.where(below, GRAD_OPACITY, 0.0)
    rgb = grad * grad_a[:, :, None]
    alpha = grad_a.copy()

    # --- .gridlines: cyan verticals + pink horizontals on the tilted plane --
    u, dv, on_plane = _plane_coords(sx, sy, w, h)
    vert = _line_mask(u, vert_period, vert_width) * VERT_ALPHA
    horiz = _line_mask(dv, horiz_period, horiz_width) * HORIZ_ALPHA
    vert = np.where(on_plane, vert, 0.0)
    horiz = np.where(on_plane, horiz, 0.0)

    for cov, color in ((horiz, PINK), (vert, CYAN)):
        for ch in range(3):
            rgb[:, :, ch] = rgb[:, :, ch] * (1 - cov) + color[ch] * cov
        alpha = alpha * (1 - cov) + cov

    # --- .gridhorizon: white 2px bar + 0 0 12px 3px and 0 0 28px 8px bloom --
    dist = np.abs(sy - horizon_y)
    core_half = 1.0 * px_per_css
    core = np.clip(core_half + 0.5 - dist, 0.0, 1.0)
    inner = np.exp(-((dist / (12.0 * px_per_css)) ** 2)) * 0.85
    outer = np.exp(-((dist / (28.0 * px_per_css)) ** 2)) * 0.50

    for bloom in (outer, inner):
        for ch in range(3):
            rgb[:, :, ch] = rgb[:, :, ch] * (1 - bloom) + HORIZON_GLOW_CYAN[ch] * bloom
        alpha = np.maximum(alpha, bloom)
    for ch in range(3):
        rgb[:, :, ch] = rgb[:, :, ch] * (1 - core) + 255.0 * core
    alpha = np.maximum(alpha, core)

    # --- downsample the supersample --------------------------------------
    rgb = rgb.reshape(OUT_H, SUPERSAMPLE, OUT_W, SUPERSAMPLE, 3).mean(axis=(1, 3))
    alpha = alpha.reshape(OUT_H, SUPERSAMPLE, OUT_W, SUPERSAMPLE).mean(axis=(1, 3))

    out = np.zeros((OUT_H, OUT_W, 4), dtype=np.uint8)
    out[:, :, 0] = np.clip(rgb[:, :, 2], 0, 255)  # B
    out[:, :, 1] = np.clip(rgb[:, :, 1], 0, 255)  # G
    out[:, :, 2] = np.clip(rgb[:, :, 0], 0, 255)  # R
    out[:, :, 3] = np.clip(alpha * 255.0, 0, 255)
    return out


def write_tga(path, bgra):
    header = struct.pack(
        "<BBBHHBHHHHBB",
        0, 0, 2, 0, 0, 0, 0, 0, OUT_W, OUT_H, 32, 0x28,
    )
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(header)
        fh.write(bgra.tobytes())


# --- the other themes' floors -----------------------------------------------
# Everything above is Synthwave and is not touched. Below, each floor is built on the same plane (_plane_coords with the same
# constants) and composited with the same premultiplied "over" the Synthwave floor uses, so a themed floor looks, in WoW's
# blend, exactly as it did in the approved preview: the colour channels hold colour * coverage and the alpha holds coverage.

def _rgb(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


@functools.lru_cache(maxsize=1)
def _plane():
    """The floor's coordinates on the supersampled raster, built once per process (each array is about 38 MB)."""
    w, rows = OUT_W * SUPERSAMPLE, OUT_H * SUPERSAMPLE
    ys, xs = np.mgrid[0:rows, 0:w]
    sx = xs + 0.5
    h = DISPLAY_H * SUPERSAMPLE
    sy = (ys + 0.5) * (h / rows)
    u, dv, on = _plane_coords(sx, sy, w, h)
    px = w / CSS_CANVAS_W        # supersample pixels per CSS pixel (the mockup's units for every width below)
    horizon_y = HORIZON_FRAC * h
    return SimpleNamespace(
        shape=sx.shape, sx=sx, sy=sy, w=w, h=h, u=u, dv=dv, on=on, px=px, horizon_y=horizon_y,
        below=sy >= horizon_y,
        t=np.clip((sy - horizon_y) / max(h - horizon_y, 1.0), 0, 1),    # 0 at the horizon, 1 at the bottom edge
        fade=np.clip(dv / (60 * px), 0, 1),                              # lines and cracks fade in from the horizon
    )


class _Canvas:
    """A premultiplied RGB + coverage raster on the floor plane, drawn back to front."""

    def __init__(self):
        self.p = _plane()
        self.rgb = np.zeros(self.p.shape + (3,))
        self.a = np.zeros(self.p.shape)

    def over(self, cov, color):
        cov = np.clip(cov, 0, 1)
        for ch in range(3):
            self.rgb[..., ch] = self.rgb[..., ch] * (1 - cov) + color[ch] * cov
        self.a = self.a * (1 - cov) + cov

    def wash(self, top, bot, opacity, glow=None, glow_a=0.0):
        """The ground below the horizon: a vertical gradient with an optional soft radial glow under the vanishing point."""
        p = self.p
        g = np.zeros(p.shape + (3,))
        for ch in range(3):
            g[..., ch] = top[ch] + (bot[ch] - top[ch]) * p.t
        if glow:
            rx = (p.sx - 0.5 * p.w) / (1.2 * p.w * 0.5)
            ry = p.sy / (1.4 * p.h)
            ga = np.clip(1 - np.sqrt(rx * rx + ry * ry) / 0.6, 0, 1) * glow_a
            for ch in range(3):
                g[..., ch] = g[..., ch] * (1 - ga) + glow[ch] * ga
        a = np.where(p.below, opacity, 0.0)
        self.rgb = g * a[..., None]
        self.a = a

    def horizon(self, color, core, inner=12, outer=28, ki=0.85, ko=0.5, core_px=1.0):
        """The horizon bar: two gaussian blooms (widths in CSS px) and a hard core `core_px` CSS px each side of the line."""
        p = self.p
        d = np.abs(p.sy - p.horizon_y)
        blooms = [(outer, ko), (inner, ki)] if ki or ko else []     # outer first, so the inner one sits on top of it
        for width, strength in blooms:
            bloom = np.exp(-((d / (width * p.px)) ** 2)) * strength
            for ch in range(3):
                self.rgb[..., ch] = self.rgb[..., ch] * (1 - bloom) + color[ch] * bloom
            self.a = np.maximum(self.a, bloom)
        c = np.clip(core_px * p.px + 0.5 - d, 0, 1)
        for ch in range(3):
            self.rgb[..., ch] = self.rgb[..., ch] * (1 - c) + core[ch] * c
        self.a = np.maximum(self.a, c)

    def bgra(self):
        """The downsampled texture as the BGRA rows write_tga expects (the same tail as build_rgba)."""
        rgb = self.rgb.reshape(OUT_H, SUPERSAMPLE, OUT_W, SUPERSAMPLE, 3).mean(axis=(1, 3))
        alpha = self.a.reshape(OUT_H, SUPERSAMPLE, OUT_W, SUPERSAMPLE).mean(axis=(1, 3))
        out = np.zeros((OUT_H, OUT_W, 4), dtype=np.uint8)
        out[..., 0] = np.clip(rgb[..., 2], 0, 255)  # B
        out[..., 1] = np.clip(rgb[..., 1], 0, 255)  # G
        out[..., 2] = np.clip(rgb[..., 0], 0, 255)  # R
        out[..., 3] = np.clip(alpha * 255.0, 0, 255)
        return out


def _lines(p, coord, period, width, alpha):
    """Repeating lines in plane space; period and width in CSS px."""
    return np.where(p.on, _line_mask(coord, period * p.px, width * p.px) * alpha, 0.0)


def _voronoi_edges(p, cell, width, seed, shift=0.0):
    """Cracks: the distance to the nearest border of a jittered cell field on the floor, as a [0, 1] coverage for a line
    `width` CSS px wide, plus the distance itself (plane units). `shift` slides the field sideways, in CSS px, so a second
    field over the same plane does not line up with the first."""
    cell *= p.px
    rng = np.random.default_rng(seed)
    jit = rng.random((64, 64, 2))
    cu, cv = (p.u + shift * p.px) / cell, p.dv / cell
    iu, iv = np.floor(cu).astype(int), np.floor(cv).astype(int)
    d1 = np.full(p.shape, 1e9)
    d2 = np.full(p.shape, 1e9)
    for du in (-1, 0, 1):
        for dvv in (-1, 0, 1):
            nu, nv = iu + du, iv + dvv
            j = jit[nu % 64, nv % 64]
            pu, pv = nu + j[..., 0], nv + j[..., 1]
            d = np.sqrt((cu - pu) ** 2 + (cv - pv) ** 2)
            d2 = np.where(d < d1, d1, np.minimum(d2, d))
            d1 = np.minimum(d1, d)
    edge = (d2 - d1) * cell
    return np.where(p.on, np.clip(width * p.px * 0.5 + 0.5 - edge, 0, 1), 0.0), edge


# Elder Futhark shapes as strokes in a 0..1 cell (x right, y down): a staff plus its branches.
RUNES = [
    [((0.35, 0.05), (0.35, 0.95)), ((0.35, 0.05), (0.7, 0.25)), ((0.35, 0.35), (0.7, 0.55))],          # fehu
    [((0.3, 0.95), (0.3, 0.05)), ((0.3, 0.05), (0.7, 0.3)), ((0.7, 0.3), (0.7, 0.95))],                 # uruz
    [((0.4, 0.05), (0.4, 0.95)), ((0.4, 0.3), (0.7, 0.5)), ((0.7, 0.5), (0.4, 0.7))],                   # thurisaz
    [((0.5, 0.05), (0.5, 0.95)), ((0.5, 0.3), (0.25, 0.1)), ((0.5, 0.3), (0.75, 0.1))],                 # algiz
    [((0.5, 0.05), (0.5, 0.95)), ((0.5, 0.05), (0.25, 0.3)), ((0.5, 0.05), (0.75, 0.3))],               # tiwaz
    [((0.25, 0.05), (0.75, 0.95)), ((0.75, 0.05), (0.25, 0.95))],                                       # gebo
    [((0.3, 0.05), (0.3, 0.95)), ((0.7, 0.05), (0.7, 0.95)), ((0.3, 0.35), (0.7, 0.6))],                # hagalaz
    [((0.5, 0.05), (0.5, 0.95)), ((0.3, 0.35), (0.7, 0.65))],                                           # naudiz
    [((0.5, 0.05), (0.2, 0.5)), ((0.2, 0.5), (0.5, 0.95)), ((0.5, 0.95), (0.8, 0.5)), ((0.8, 0.5), (0.5, 0.05))],  # ingwaz
    [((0.3, 0.05), (0.3, 0.95)), ((0.3, 0.05), (0.7, 0.3)), ((0.7, 0.3), (0.3, 0.5)), ((0.3, 0.5), (0.7, 0.75)), ((0.7, 0.75), (0.3, 0.95))],  # berkano
]


ROCK_SQUASH = 0.6         # a rock's height over its width on screen: seen from a low angle, but never a flat pancake


def _stone_field(p, cell, seed):
    """Scattered stones on the floor: each cell of a jittered field on the plane holds one stone, placed by the perspective
    but DRAWN in screen space, so it keeps one shape everywhere (only its size follows the depth). Laid flat on the plane a
    stone shears out to the sides and smears into a wide pancake near the bottom edge. Returns, per pixel, the nearest stone's
    hash in [0, 1) (1.0 where no stone is near), the offset from its centre in cell units at its own scale (x, and y over
    ROCK_SQUASH), None for the old border distance, and the distance to the centre in CSS px."""
    theta = np.radians(ROTATE_X_DEG)
    c, s = np.cos(theta), np.sin(theta)
    a = HORIZON_FRAC * p.h
    dd = PERSPECTIVE_OVER_HEIGHT * p.h
    cell_px = cell * p.px
    rng = np.random.default_rng(seed)
    jit = 0.15 + 0.7 * rng.random((64, 64, 2))
    rnd = rng.random((64, 64))
    hid = np.ones(p.shape)
    ou = np.zeros(p.shape)
    ov = np.zeros(p.shape)
    best = np.full(p.shape, 9e9)
    rows, cols = p.shape
    nu0, nu1 = int(np.floor(PLANE_LEFT * p.w / cell_px)) - 1, int(np.ceil(PLANE_RIGHT * p.w / cell_px)) + 1
    for nv in range(0, int(np.ceil(PLANE_BOTTOM * p.h / cell_px)) + 1):
        for nu in range(nu0, nu1):
            if rnd[nu % 64, nv % 64] >= ROCK_SHARE:
                continue
            j = jit[nu % 64, nv % 64]
            su, sv = (nu + j[0]) * cell_px, (nv + j[1]) * cell_px
            if dd - sv * s <= 1e-6:
                continue
            k = dd / (dd - sv * s)
            cx = 0.5 * p.w + (su - 0.5 * p.w) * k
            cy = dd * (a + sv * c) / (dd - sv * s)
            if cy <= a:
                continue
            unit = cell_px * k                                       # one cell at this stone's depth, in raster px
            reach = 0.8 * unit                                        # the rock, its glow and its shadow fit in this
            x0, x1 = max(int(cx - reach), 0), min(int(cx + reach) + 1, cols)
            per_row = rows / p.h                                      # raster rows per display px (the texture is taller)
            y0 = max(int((cy - reach * ROCK_SQUASH) * per_row), 0)
            y1 = min(int((cy + reach * ROCK_SQUASH) * per_row) + 1, rows)
            if x0 >= x1 or y0 >= y1:
                continue
            bx = (p.sx[y0:y1, x0:x1] - cx) / unit
            by = (p.sy[y0:y1, x0:x1] - cy) / (unit * ROCK_SQUASH)
            dist = np.sqrt(bx * bx + by * by)
            win = dist < best[y0:y1, x0:x1]
            best[y0:y1, x0:x1] = np.where(win, dist, best[y0:y1, x0:x1])
            hid[y0:y1, x0:x1] = np.where(win, rnd[nu % 64, nv % 64], hid[y0:y1, x0:x1])
            ou[y0:y1, x0:x1] = np.where(win, bx, ou[y0:y1, x0:x1])
            ov[y0:y1, x0:x1] = np.where(win, by, ov[y0:y1, x0:x1])
    return hid, ou, ov, None, np.minimum(best, 99.0) * cell


def _rune_on_stones(p, hid, ou, ov, cell, width, share):
    """One rune carved into roughly `share` of the stones, centred on the stone, a random glyph at a random tilt and size.
    Returns the stroke coverage and a soft glow (width in CSS px)."""
    carved = (hid < share) & p.on
    k = np.floor((hid / max(share, 1e-6)) * 997).astype(int)
    pick = k % len(RUNES)
    tilt = ((k * 37) % 100 / 100.0 - 0.5) * 0.9                 # about +-25 degrees
    size = 0.26 + ((k * 53) % 100) / 100.0 * 0.1                 # glyph height in cell units
    ca, sa = np.cos(tilt), np.sin(tilt)
    ru, rv = ou * ca - ov * sa, ou * sa + ov * ca
    gx, gy = ru / (size * 0.62) + 0.5, rv / size + 0.5
    inside = carved & (gx >= -0.8) & (gx <= 1.8) & (gy >= -0.8) & (gy <= 1.8)
    d = np.full(p.shape, 9e9)
    scale = cell                                                    # cell units to CSS px
    for g, strokes in enumerate(RUNES):
        at = np.nonzero(inside & (pick == g))
        if not at[0].size:
            continue
        gxk, gyk, sk = gx[at], gy[at], size[at]
        dk = np.full(gxk.shape, 9.0)
        for (x0, y0), (x1, y1) in strokes:
            dx, dy = x1 - x0, y1 - y0
            t = np.clip(((gxk - x0) * dx + (gyk - y0) * dy) / (dx * dx + dy * dy), 0, 1)
            dk = np.minimum(dk, np.hypot((gxk - (x0 + t * dx)) * 0.62, gyk - (y0 + t * dy)) * sk * scale)
        d[at] = dk
    core = np.clip((width * 0.5 - d) / 0.6 + 0.5, 0, 1)
    glow = np.exp(-(d / (width * 2.4)) ** 2)
    return core, glow


# Viking: dark ground with loose rocks of uneven size, shape and tone scattered over it; a rune glows on some of them, each at
# its own tilt. Runestone is red; Hearth, the iron and gold colourway, has the same floor with the runes and the horizon in
# gold (the palette's #d9b45a), the ground's own glow warmed to match.
RUNES_RED = dict(under="#3a1012", glow="#b3262e", core="#ff6a5a", horizon="#b3262e", horizon_core="#ffb0a0")
RUNES_GOLD = dict(under="#3a2a0e", glow="#d9b45a", core="#f3dc9a", horizon="#d9b45a", horizon_core="#f3dc9a")
STONE_CELL = 78           # CSS px between rock centres on the plane
ROCK_SHARE = 0.55         # share of cells that hold a rock
RUNE_SHARE = 0.5          # share of rocks that carry a rune


def floor_viking_runes(look):
    c = _Canvas()
    p = c.p
    c.wash(_rgb("#0b0b0d"), _rgb("#141417"), 0.8, glow=_rgb(look["under"]), glow_a=0.25)
    hid, ou, ov, edge, centre = _stone_field(p, STONE_CELL, 5)
    rock_h = hid / ROCK_SHARE                                      # [0, 1) on cells that hold a rock
    has = (hid < ROCK_SHARE) & p.below
    radius = STONE_CELL * (0.2 + 0.16 * ((rock_h * 7.31) % 1.0))   # rocks vary in size
    lumpy = radius * (1 + 0.18 * np.sin(np.arctan2(ov, ou) * 3 + rock_h * 40))   # and are not round
    shape = lumpy - centre
    stone = np.where(has, np.clip(shape / 1.5, 0, 1), 0.0)
    tone = 0.7 + 0.6 * ((rock_h * 3.7) % 1.0)
    base = _rgb("#34343a")
    cov = stone * p.fade
    for ch in range(3):
        c.rgb[..., ch] = c.rgb[..., ch] * (1 - cov) + base[ch] * tone * cov
    c.a = c.a * (1 - cov) + cov
    rim = np.where(has, np.exp(-((shape - 2.0) / 1.6) ** 2) * (ov < 0), 0.0)     # a lit far edge on each rock
    c.over(rim * p.fade * 0.3, _rgb("#55555e"))
    shade = np.where(has, np.exp(-((shape - 2.0) / 1.6) ** 2) * (ov > 0), 0.0)   # a dark near edge
    c.over(shade * p.fade * 0.4, _rgb("#050506"))
    core, glow = _rune_on_stones(p, np.where(has, rock_h, 1.0), ou, ov, STONE_CELL, 2.6, RUNE_SHARE)
    core = core * np.clip(shape / 3.0, 0, 1)
    glow = glow * np.clip((shape + 8.0) / 8.0, 0, 1)               # the glow stays on and just around its rock
    c.over(glow * p.fade * 0.5, _rgb(look["glow"]))
    c.over(core * p.fade, _rgb(look["core"]))
    c.horizon(_rgb(look["horizon"]), core=_rgb(look["horizon_core"]), inner=10, outer=26, ki=0.6, ko=0.35)
    return c.bgra()


def floor_shades_quiet():
    """Synthwave's grid with the volume down: the same cyan rails and pink rows, desaturated and dim, a soft violet wash."""
    c = _Canvas()
    p = c.p
    c.wash(_rgb("#0c0818"), _rgb("#1e1430"), 0.55, glow=_rgb("#6a4a9a"), glow_a=0.2)
    c.over(_lines(p, p.dv, 40, 2, 0.55) * p.fade, _rgb("#9a5a80"))
    c.over(_lines(p, p.u, 46, 2, 0.6) * p.fade, _rgb("#5a9fb0"))
    c.horizon(_rgb("#5a9fb0"), core=_rgb("#c8d8e0"), inner=10, outer=24, ki=0.5, ko=0.25)
    return c.bgra()


def floor_ice_lake():
    """A frozen lake: a pale radial glow, a slow diagonal sheen, fine hairline cracks under bold ones."""
    c = _Canvas()
    p = c.p
    c.wash(_rgb("#0a1628"), _rgb("#1d3f66"), 0.7, glow=_rgb("#9fdcff"), glow_a=0.22)
    cracks, _ = _voronoi_edges(p, 140, 2.2, 7)
    fine, _ = _voronoi_edges(p, 46, 1.0, 11, shift=900)
    sheen = np.where(p.on, np.clip(1 - np.abs(np.mod(p.u - p.dv * 1.8, 520 * p.px) - 260 * p.px) / (40 * p.px), 0, 1) * 0.12, 0)
    c.over(sheen * p.fade, _rgb("#e6f7ff"))
    c.over(fine * p.fade * 0.35, _rgb("#9fdcff"))
    c.over(cracks * p.fade * 0.9, _rgb("#e6f7ff"))
    c.horizon(_rgb("#bfeaff"), core=(255, 255, 255), inner=14, outer=34, ki=0.8, ko=0.45)
    return c.bgra()


def floor_fire_lava():
    """Lava: a red glow under dark rock, bright cracks with a heat halo, a hot horizon."""
    c = _Canvas()
    p = c.p
    c.wash(_rgb("#120503"), _rgb("#2a0904"), 0.8, glow=_rgb("#ff3d1f"), glow_a=0.25)
    cracks, edge = _voronoi_edges(p, 90, 3.0, 3)
    heat = np.where(p.on, np.exp(-(edge / (7 * p.px)) ** 2) * 0.4, 0)
    c.over(heat * p.fade, _rgb("#ff3d1f"))
    c.over(cracks * p.fade, _rgb("#ffb648"))
    c.horizon(_rgb("#ff6a1f"), core=_rgb("#fff1b0"), inner=14, outer=34, ki=0.85, ko=0.55)
    return c.bgra()


# Minimalist hairline is the Tokyo Night line colour of its palette (#565f89, Core/ThemeTokens.lua THEMES.mini.hex.line). It was
# #3b4261 until that palette landed.
MINI_LINE = "#565f89"


def floor_mini_line():
    """One hairline on the horizon and nothing else: no wash, no floor, no bloom."""
    c = _Canvas()
    c.horizon((0, 0, 0), core=_rgb(MINI_LINE), ki=0, ko=0, core_px=0.6)
    return c.bgra()


# { theme folder: { file name: build() -> BGRA rows } }. The folder is Media/Textures/themes/<theme>/, the file name is the one
# Theme.Tex finds (Synthwave's "grid.tga", so a theme with its own simply takes its place). generate_theme_chrome.py reads this to
# bake the files and to list them in Core/ThemeChromeData.lua.
FLOORS = {
    "viking": {"grid.tga": lambda: floor_viking_runes(RUNES_GOLD)},        # Hearth
    "runestone": {"grid.tga": lambda: floor_viking_runes(RUNES_RED)},      # Runestone
    "shades": {"grid.tga": floor_shades_quiet},
    "ice": {"grid.tga": floor_ice_lake},
    "fire": {"grid.tga": floor_fire_lava},
    "mini": {"grid.tga": floor_mini_line},
}


def output_root():
    return os.environ.get(
        "FS_ASSET_OUTPUT_DIR",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "forever-stuwave", "Media", "Textures"),
    )


def bake_floor(theme, name, path):
    """Builds FLOORS[theme][name] and writes it as a TGA at `path`."""
    write_tga(path, FLOORS[theme][name]())


def main(argv=None):
    parser = argparse.ArgumentParser(description="Bakes the perspective floor behind the action bars.")
    parser.add_argument(
        "--theme", default="synth", choices=["synth", "all", *FLOORS],
        help="synth (the default) is Media/Textures/grid.tga; a theme writes Media/Textures/themes/<theme>/; all is every theme",
    )
    args = parser.parse_args(argv)
    root = output_root()
    if args.theme == "synth":
        path = os.path.join(root, "grid.tga")
        write_tga(path, build_rgba())
        print(f"wrote {path} ({OUT_W}x{OUT_H}, {os.path.getsize(path)} bytes)")
        return
    for theme in (FLOORS if args.theme == "all" else [args.theme]):
        for name in FLOORS[theme]:
            path = os.path.join(root, "themes", theme, name)
            bake_floor(theme, name, path)
            print(f"wrote {path} ({OUT_W}x{OUT_H}, {os.path.getsize(path)} bytes)")


if __name__ == "__main__":
    main()
