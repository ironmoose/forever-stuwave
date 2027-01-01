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

  Viking       carved Norse interlace on dark ground with Elder Futhark runes worked in, all glowing gold (Hearth, the iron
               and gold colourway; folder themes/viking/). Three pictures, picked by VIKING_FLOOR: "rings" (the default: a
               lattice of linked rings, a rune in each), "chain" (waves woven over and under across the floor, a rune in
               every eye) and "band" (twisted rope near the horizon and near the viewer, a channel of big runes between)
  Runestone    the same floor with red runes (Viking's other colourway; its own folder themes/runestone/, the same chrome as
               Viking)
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


# Viking and Runestone: carved Norse interlace laid on the floor plane. Each picture is one repeat of knotwork drawn in plane CSS px
# (a strand is a polyline; every crossing is settled by naming the strand that passes over, which is laid again through a disc
# around the crossing), then put on the perspective plane by sampling, so the knots recede to the horizon with the rest of the
# floor. Runes are worked into the same repeat. Gold (Viking) and red (Runestone) share every pixel of geometry; only the look
# dictionary differs.
RUNES_RED = dict(under="#3a1012", glow="#b3262e", core="#ff6a5a", horizon="#b3262e", horizon_core="#ffb0a0")
RUNES_GOLD = dict(under="#3a2a0e", glow="#d9b45a", core="#f3dc9a", horizon="#d9b45a", horizon_core="#f3dc9a")

KNOT_RES = 5              # repeat pixels per CSS px
KNOT_CASING = 1.7         # the dark outline each side of a strand, CSS px
KNOT_DARK = "#060507"


class _KnotTile:
    """A canvas over [x0, x1] x [y0, y1] CSS px of the plane, drawn strand by strand, then cropped to one repeat."""

    def __init__(self, x0, x1, y0, y1, look):
        self.x0, self.y0 = x0, y0
        self.nx, self.ny = int(round((x1 - x0) * KNOT_RES)), int(round((y1 - y0) * KNOT_RES))
        xs = x0 + (np.arange(self.nx) + 0.5) / KNOT_RES
        ys = y0 + (np.arange(self.ny) + 0.5) / KNOT_RES
        self.X, self.Y = np.meshgrid(xs.astype(np.float32), ys.astype(np.float32))
        self.rgb = np.zeros((self.ny, self.nx, 3), np.float32)      # premultiplied
        self.a = np.zeros((self.ny, self.nx), np.float32)
        self.halo = np.zeros((self.ny, self.nx), np.float32)
        self.look = {k: np.array(_rgb(look[k]), np.float32) for k in ("under", "glow", "core")}

    def _window(self, lo, hi):
        """The pixel slice covering the CSS box [lo, hi], or None when it is off the canvas."""
        xa, xb = max(int((lo[0] - self.x0) * KNOT_RES), 0), min(int((hi[0] - self.x0) * KNOT_RES) + 1, self.nx)
        ya, yb = max(int((lo[1] - self.y0) * KNOT_RES), 0), min(int((hi[1] - self.y0) * KNOT_RES) + 1, self.ny)
        return None if xa >= xb or ya >= yb else (slice(ya, yb), slice(xa, xb))

    def _near(self, lines, reach):
        """The pixel window around `lines` (a list of polylines) and the distance to the nearest of them in it."""
        pts = np.concatenate(lines)
        sl = self._window(pts.min(axis=0) - reach, pts.max(axis=0) + reach)
        if sl is None:
            return None
        d = np.full((sl[0].stop - sl[0].start, sl[1].stop - sl[1].start), 1e9, np.float32)
        for line in lines:
            for i in range(0, len(line) - 1, 12):                    # a dozen segments at a time, over their own small window
                part = line[i:i + 13]
                sub = self._window(part.min(axis=0) - reach, part.max(axis=0) + reach)
                if sub is None:
                    continue
                ys = slice(max(sub[0].start, sl[0].start), min(sub[0].stop, sl[0].stop))
                xs = slice(max(sub[1].start, sl[1].start), min(sub[1].stop, sl[1].stop))
                if ys.start >= ys.stop or xs.start >= xs.stop:
                    continue
                X, Y = self.X[ys, xs], self.Y[ys, xs]
                dd = np.full(X.shape, 1e9, np.float32)
                for (x0, y0), (x1, y1) in zip(part[:-1], part[1:]):
                    dx, dy = x1 - x0, y1 - y0
                    l2 = dx * dx + dy * dy
                    if l2 == 0:
                        continue
                    t = np.clip(((X - x0) * dx + (Y - y0) * dy) / l2, 0, 1)
                    np.minimum(dd, np.hypot(X - x0 - t * dx, Y - y0 - t * dy), out=dd)
                tgt = d[ys.start - sl[0].start:ys.stop - sl[0].start, xs.start - sl[1].start:xs.stop - sl[1].start]
                np.minimum(tgt, dd, out=tgt)
        return sl, d

    @staticmethod
    def _over(rgb, a, cov, col):
        """`col` at coverage `cov` over the premultiplied (rgb, a)."""
        cov = np.clip(cov, 0, 1)
        rgb[:] = rgb * (1 - cov[..., None]) + col * cov[..., None]
        a[:] = a * (1 - cov) + cov

    def strand(self, lines, hw, casing=KNOT_CASING, halo=3.0, halo_a=0.45, rune=False):
        """One strand (or glyph) as a detached layer (window, rgb, a, halo): a dark casing, a body shaded like a rounded ridge and
        a bright inlay down its middle. A glyph is the same with a bright body and a stronger halo."""
        near = self._near(lines, hw + casing + halo * 2.2)
        if near is None:
            return None
        sl, d = near
        rgb = np.zeros(d.shape + (3,), np.float32)
        a = np.zeros(d.shape, np.float32)
        hl = np.exp(-(np.maximum(d - hw, 0) / halo) ** 2) * halo_a
        self._over(rgb, a, (hw + casing - d) * KNOT_RES + 0.5, np.array(_rgb(KNOT_DARK), np.float32))
        t = np.clip(d / hw, 0, 1)[..., None]
        glow, core = self.look["glow"], self.look["core"]
        if rune:
            col = core + (glow - core) * t ** 2
        else:
            mid, edge = glow * 0.5, glow * 0.16
            col = mid + (edge - mid) * t ** 2.2 + glow * 0.3 * np.exp(-((t - 0.8) / 0.12) ** 2)
        self._over(rgb, a, (hw - d) * KNOT_RES + 0.5, col)
        if not rune:
            self._over(rgb, a, (0.2 * hw - d) * KNOT_RES + 0.5, core * 0.9)
        return sl, rgb, a, hl

    def put(self, layer, disc=None):
        """Lays a strand over what is there; with `disc` = (x, y, radius), only inside that disc (the over-pass of a crossing)."""
        if layer is None:
            return
        sl, rgb, a, hl = layer
        if disc is not None:
            cx, cy, r = disc
            sub = self._window((cx - r - 1, cy - r - 1), (cx + r + 1, cy + r + 1))
            if sub is None:
                return
            ys = slice(max(sub[0].start, sl[0].start), min(sub[0].stop, sl[0].stop))
            xs = slice(max(sub[1].start, sl[1].start), min(sub[1].stop, sl[1].stop))
            if ys.start >= ys.stop or xs.start >= xs.stop:
                return
            li = (slice(ys.start - sl[0].start, ys.stop - sl[0].start), slice(xs.start - sl[1].start, xs.stop - sl[1].start))
            rgb, a, hl, sl = rgb[li], a[li], hl[li] * 0, (ys, xs)
            m = np.clip((r - np.hypot(self.X[sl] - cx, self.Y[sl] - cy)) * KNOT_RES + 0.5, 0, 1)
        else:
            m = 1.0
        am = a * m
        self.rgb[sl] = self.rgb[sl] * (1 - am)[..., None] + rgb * (m if disc is None else m[..., None])
        self.a[sl] = self.a[sl] * (1 - am) + am
        self.halo[sl] = np.maximum(self.halo[sl], hl)

    def glyph(self, idx, x, y, w, h, hw):
        """Elder Futhark rune `idx` in the box (x, y, w, h), as a bright inlay."""
        strokes = [np.array([[x + x0 * w, y + y0 * h], [x + x1 * w, y + y1 * h]]) for (x0, y0), (x1, y1) in RUNES[idx % len(RUNES)]]
        self.put(self.strand(strokes, hw, casing=1.1, halo=2.6, halo_a=0.8, rune=True))

    def crop(self, xa, xb, ya, yb):
        """The finished repeat over [xa, xb) x [ya, yb): the glow under the strands, then the strands (premultiplied rgb, alpha)."""
        i0, i1 = int(round((xa - self.x0) * KNOT_RES)), int(round((xb - self.x0) * KNOT_RES))
        j0, j1 = int(round((ya - self.y0) * KNOT_RES)), int(round((yb - self.y0) * KNOT_RES))
        rgb, a, hl = self.rgb[j0:j1, i0:i1], self.a[j0:j1, i0:i1], self.halo[j0:j1, i0:i1]
        under = hl * 0.5
        return rgb + self.look["glow"] * (under * (1 - a))[..., None], a + under * (1 - a)


def _acute_reach(reach, angle):
    """How far from a crossing the two strands still overlap: reach over the sine of half the acute angle between them."""
    acute = angle if angle <= np.pi / 2 else np.pi - angle
    return reach / max(np.sin(acute / 2), 0.3)


def _wave_knot(tile, rows, period, pitch, amp, hw, x_range, y0=0.0, runes=None, box=(12, 18), rune_hw=1.5):
    """Strands v = y0 + j*pitch + (-1)^j * amp * sin(2 pi u / period) for each j in `rows`. Neighbours cross twice a period and the
    over-under alternates along every strand (the lower strand is over where cos > 0). pitch 0 is a plain two strand twist.
    `runes(j, n)` names the glyph set in the lens of row pair j in period n."""
    u = np.linspace(x_range[0], x_range[1], int((x_range[1] - x_range[0]) * 1.5))
    k = 2 * np.pi / period
    layers = {j: tile.strand([np.stack([u, y0 + j * pitch + (-1) ** j * amp * np.sin(k * u)], axis=1)], hw) for j in rows}
    for j in rows:
        tile.put(layers[j])
    a = np.arcsin(min(pitch / (2 * amp), 1.0))
    reach = (hw + KNOT_CASING) * 1.1
    n0, n1 = int(np.floor(x_range[0] / period)) - 1, int(np.ceil(x_range[1] / period)) + 1
    for j in rows:
        if j + 1 not in layers:
            continue
        for n in range(n0, n1 + 1):
            for th in ([a, np.pi - a] if j % 2 == 0 else [np.pi + a, 2 * np.pi - a]):
                ux = (th + 2 * np.pi * n) / k
                if x_range[0] < ux < x_range[1]:
                    ang = 2 * np.arctan(abs(amp * k * np.cos(th)))
                    yy = y0 + j * pitch + (-1) ** j * amp * np.sin(th)
                    tile.put(layers[j if np.cos(th) > 0 else j + 1], (ux, yy, _acute_reach(reach, ang)))
        if runes is not None:
            for n in range(n0, n1 + 1):
                cx = period * (n + (0.25 if j % 2 == 0 else 0.75))
                if x_range[0] + period * 0.3 < cx < x_range[1] - period * 0.3:
                    tile.glyph(runes(j, n), cx - box[0] / 2, y0 + (j + 0.5) * pitch - box[1] / 2, box[0], box[1], rune_hw)


def _ring_knot(tile, pitch, radius, hw, cells, runes=None, box=(14, 24), rune_hw=1.7):
    """A lattice of rings `pitch` apart, each linked to its four neighbours. Round a ring the crossings alternate over, under
    (sin 4t is the height), so every pair of neighbours is hooked through one another. `cells` is the (i, j) of each ring;
    `runes(i, j)` names the glyph in its middle."""
    th0 = np.arccos(pitch / (2 * radius))
    t = np.linspace(0, 2 * np.pi, 180)
    layers = {}
    for i, j in cells:
        layers[(i, j)] = tile.strand([np.stack([i * pitch + radius * np.cos(t), j * pitch + radius * np.sin(t)], axis=1)], hw)
        tile.put(layers[(i, j)])
    reach = (hw + KNOT_CASING) * 1.1
    for i, j in cells:
        for q in range(4):
            phi = q * np.pi / 2 + th0                                # the over side of each of the four links
            px_, py_ = i * pitch + radius * np.cos(phi), j * pitch + radius * np.sin(phi)
            nx_, ny_ = i * pitch + pitch * np.cos(q * np.pi / 2), j * pitch + pitch * np.sin(q * np.pi / 2)
            phi2 = np.arctan2(py_ - ny_, px_ - nx_)
            dot = abs(-np.sin(phi) * -np.sin(phi2) + np.cos(phi) * np.cos(phi2))
            tile.put(layers[(i, j)], (px_, py_, _acute_reach(reach, np.arccos(min(dot, 1.0)))))
        if runes is not None:
            w, h = box
            tile.glyph(runes(i, j), i * pitch - w / 2, j * pitch - h / 2, w, h, rune_hw)


def _rail(tile, x_range, y, hw):
    return tile.put(tile.strand([np.array([[x_range[0], y], [x_range[1], y]])], hw, halo=2.0, halo_a=0.3))


@functools.lru_cache(maxsize=8)
def _tile_chain(look_key):
    """Variant A, Kells chain: waves woven across the whole floor, a rune glowing in every eye."""
    look = dict(look_key)
    period, pitch = 84.0, 46.0
    tile = _KnotTile(-110, 370, -72, 165, look)
    ids = [0, 3, 5, 1, 6, 9]
    _wave_knot(tile, range(-3, 5), period, pitch, 0.85 * pitch, 4.0, (-100, 360),
               runes=lambda j, n: ids[(j % 2) * 3 + n % 3], box=(12, 19), rune_hw=1.5)
    return tile.crop(0, 3 * period, 0, 2 * pitch) + (3 * period, 2 * pitch)


@functools.lru_cache(maxsize=8)
def _tile_rings(look_key):
    """Variant C, linked rings: a lattice of hooked circles, a large rune in the middle of each."""
    look = dict(look_key)
    pitch = 60.0
    tile = _KnotTile(-100, 290, -100, 220, look)
    ids = [0, 3, 5, 1, 6, 9]
    cells = [(i, j) for i in range(-2, 6) for j in range(-2, 5)]
    _ring_knot(tile, pitch, 0.66 * pitch, 3.8, cells, runes=lambda i, j: ids[(j % 2) * 3 + i % 3], box=(15, 25), rune_hw=1.8)
    return tile.crop(0, 3 * pitch, 0, 2 * pitch) + (3 * pitch, 2 * pitch)


@functools.lru_cache(maxsize=8)
def _tile_band(look_key):
    """Variant B, rope bands and a rune channel: a twisted rope near the horizon and one near the viewer, a carved channel of
    big runes between them, a stud at every join."""
    look = dict(look_key)
    period, rune_w = 56.0, 56.0
    xr = (-60, 620)
    tile = _KnotTile(xr[0], xr[1], 0, 190, look)
    for y in (32.0, 142.0):
        _wave_knot(tile, range(0, 2), period, 0.0, 9.5, 3.0, (xr[0] + 5, xr[1] - 5), y0=y)
    for y in (57.0, 119.0):
        _rail(tile, xr, y, 1.6)
    ids = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
    for k in range(-1, 12):
        cx = k * rune_w + rune_w / 2
        tile.glyph(ids[k % 10], cx - 11, 88 - 20, 22, 40, 2.1)
        sx = k * rune_w
        diamond = np.array([[sx, 88 - 7], [sx + 4.5, 88], [sx, 88 + 7], [sx - 4.5, 88], [sx, 88 - 7]])
        tile.put(tile.strand([diamond], 1.1, halo=2.0, halo_a=0.4))
    return tile.crop(0, 560, 0, 190) + (560.0, 190.0)


KNOT_FLARE = 0.4          # how much of the plane's sideways flare the knots keep (1 = the true plane, which shears them at the edges)


def _knot_floor(look, make, wrap_v, u_off=0.0, v_off=0.0, flare=KNOT_FLARE):
    """The floor: dark ground, the repeat from `make` sampled onto the plane (wrapping across, and down if `wrap_v`), faded in
    from the horizon, a glowing horizon on top."""
    c = _Canvas()
    p = c.p
    c.wash(_rgb("#0b0b0d"), _rgb("#141417"), 0.7, glow=_rgb(look["under"]), glow_a=0.25)
    rgb, a, w_css, h_css = make(tuple(sorted(look.items())))
    ny, nx = a.shape
    theta = np.radians(ROTATE_X_DEG)
    scale = 1.0 / (1.0 - p.dv * np.sin(theta) / (PERSPECTIVE_OVER_HEIGHT * p.h))      # the plane's sideways magnification here
    tx = (((p.sx - 0.5 * p.w) / scale ** flare) / p.px + u_off) * KNOT_RES - 0.5
    ty = (p.dv / p.px + v_off) * KNOT_RES - 0.5
    x0, y0 = np.floor(tx).astype(np.int64), np.floor(ty).astype(np.int64)
    fx, fy = (tx - x0).astype(np.float32), (ty - y0).astype(np.float32)
    xi = (x0 % nx, (x0 + 1) % nx)
    yi = ((y0 % ny, (y0 + 1) % ny) if wrap_v else (np.clip(y0, 0, ny - 1), np.clip(y0 + 1, 0, ny - 1)))
    sa = np.zeros(p.shape, np.float32)
    srgb = np.zeros(p.shape + (3,), np.float32)
    for dy, wy in ((0, 1 - fy), (1, fy)):
        for dx, wx in ((0, 1 - fx), (1, fx)):
            wgt = wy * wx
            sa += a[yi[dy], xi[dx]] * wgt
            srgb += rgb[yi[dy], xi[dx]] * wgt[..., None]
    f = (p.fade * (p.on & p.below)).astype(np.float32)
    c.rgb = c.rgb * (1 - sa * f)[..., None] + srgb * f[..., None]
    c.a = c.a * (1 - sa * f) + sa * f
    c.horizon(_rgb(look["horizon"]), core=_rgb(look["horizon_core"]), inner=10, outer=26, ki=0.6, ko=0.35)
    return c.bgra()


def floor_viking_chain(look):
    """Kells chain: two rows of waves woven over and under across the whole floor, a rune in every eye."""
    return _knot_floor(look, _tile_chain, True, v_off=14.0)


def floor_viking_band(look):
    """Rope bands and a rune channel: twisted rope near the horizon and near the viewer, big runes between, studs at the joins."""
    return _knot_floor(look, _tile_band, False)


def floor_viking_rings(look):
    """Linked rings: a lattice of hooked circles, a large rune in the middle of each."""
    return _knot_floor(look, _tile_rings, True, v_off=10.0)


VIKING_FLOORS = {"chain": floor_viking_chain, "band": floor_viking_band, "rings": floor_viking_rings}
VIKING_FLOOR = "band"         # the one Viking and Runestone wear; the others stay selectable here


def floor_viking_runes(look, variant=None):
    return VIKING_FLOORS[variant or VIKING_FLOOR](look)


def floor_shades_quiet():
    """Synthwave's grid with the volume down: the same cyan rails and pink rows, desaturated and dim, a soft violet wash."""
    c = _Canvas()
    p = c.p
    c.wash(_rgb("#0c0818"), _rgb("#1e1430"), 0.55, glow=_rgb("#6a4a9a"), glow_a=0.2)
    c.over(_lines(p, p.dv, 40, 2, 0.55) * p.fade, _rgb("#9a5a80"))
    c.over(_lines(p, p.u, 46, 2, 0.6) * p.fade, _rgb("#5a9fb0"))
    c.horizon(_rgb("#5a9fb0"), core=_rgb("#c8d8e0"), inner=10, outer=24, ki=0.5, ko=0.25)
    return c.bgra()


def floor_neon(neon):
    """Synthwave's floor (build_rgba) and the Shades floor mixed texel by texel, Shades by 1 - neon / 100."""
    t = 1 - neon / 100
    synth = build_rgba().astype(np.float64)
    shades = floor_shades_quiet().astype(np.float64)
    return np.clip(np.rint(synth + (shades - synth) * t), 0, 255).astype(np.uint8)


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


def _hash01(i, j, seed):
    """A steady 0..1 number per integer cell (i, j)."""
    n = (i.astype(np.int64) * 374761393 + j.astype(np.int64) * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def _soft_noise(x, y, cell, seed):
    """Smooth value noise, 0..1, one lattice step per `cell` (the unit x and y are in)."""
    x, y = x / cell, y / cell
    i, j = np.floor(x), np.floor(y)
    fx, fy = x - i, y - j
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _hash01(i, j, seed), _hash01(i + 1, j, seed)
    c, d = _hash01(i, j + 1, seed), _hash01(i + 1, j + 1, seed)
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


CLASSIC_FLARE = 0.6


def _torchlight(p):
    """Pools of warm light along the floor, 0..1: the brightest under the vanishing point, four fainter ones out to the sides."""
    x = p.sx / p.w
    light = np.zeros(p.shape)
    for at, width, strength in ((0.5, 0.17, 1.0), (0.24, 0.09, 0.6), (0.76, 0.09, 0.6), (0.05, 0.07, 0.45), (0.95, 0.07, 0.45)):
        light = np.maximum(light, strength * np.exp(-((x - at) / width) ** 2))
    return light * (1 - 0.35 * p.t)


def _stone_floor(tile_fn, opacity):
    """A paved floor: `tile_fn(p, u, v)` answers (stone rgb 0..255 as three arrays, joint coverage, gold coverage). The stones are
    laid at `opacity`, so the world reads through them, and they thin out toward the horizon and the foot."""
    c = _Canvas()
    p = c.p
    theta = np.radians(ROTATE_X_DEG)
    scale = 1.0 / (1.0 - p.dv * np.sin(theta) / (PERSPECTIVE_OVER_HEIGHT * p.h))
    # the knot floors' gentler flare: at the true plane's the slabs out at the sides shear into long slivers
    u, v = (p.sx - 0.5 * p.w) / scale ** CLASSIC_FLARE / p.px, p.dv / p.px
    (r, g, b), joint, gold = tile_fn(p, u, v)
    light = _torchlight(p)
    lit = 0.85 + 0.75 * light
    ground = np.where(p.on & p.below, opacity * (0.55 + 0.45 * p.fade), 0.0)
    for ch, (col, warm) in enumerate(((r, 1.0), (g, 0.88), (b, 0.70))):
        c.rgb[..., ch] = np.clip(col * lit * (1 - light * (1 - warm)), 0, 255) * ground
    c.a = ground
    c.over(joint * p.fade * 0.8, _rgb("#0c0a08"))
    c.over(gold * p.fade * (0.45 + 0.55 * light), _rgb("#d9a05a"))
    c.horizon(_rgb("#8a683f"), core=_rgb("#e0b37a"), inner=8, outer=24, ki=0.55, ko=0.3)
    return c.bgra()


def _joint(d, width, p):
    return np.clip(width * 0.5 + 0.5 / p.px - d, 0, 1.0 / p.px) * p.px


def _flagstones(p, u, v):
    """Castle flags: courses of uneven slabs, a lit top edge on each."""
    course, slab = 51.0, 74.0
    row = np.floor(v / course)
    shift = u + row * 31.0 + _hash01(row, row * 0, 3) * 40
    col = np.floor(shift / slab)
    cut = lambda k: (k + 0.30 * (_hash01(k, row, 5) - 0.5)) * slab                                       # noqa: E731
    col = np.where(shift < cut(col), col - 1, np.where(shift >= cut(col + 1), col + 1, col))
    dl, dr = shift - cut(col), cut(col + 1) - shift
    dt, db = v - row * course, (row + 1) * course - v
    joint = np.maximum(_joint(np.minimum(dl, dr), 2.6, p), _joint(np.minimum(dt, db), 4.5, p))
    tone = 74 + 46 * _hash01(col, row, 9) + 34 * (_soft_noise(u, v, 15, 2) - 0.5) + 22 * (_soft_noise(u, v, 4, 7) - 0.5)
    tone = tone + 34 * np.clip(1 - (dt - 2.2) / 5.0, 0, 1) * (dt > 2.2) - 24 * np.clip(1 - (db - 2.2) / 6.0, 0, 1)
    return (tone * 1.02, tone, tone * 1.0), joint, np.zeros(p.shape)


def _cathedral(p, u, v):
    """Cathedral tiles: light and dark squares set on the point, a gold inlay line between them."""
    size = 62.0
    a, b = (u + v * 1.25) / size, (u - v * 1.25) / size
    ia, ib = np.floor(a), np.floor(b)
    da = np.minimum(a - ia, ia + 1 - a) * size * 0.75
    db = np.minimum(b - ib, ib + 1 - b) * size * 0.75
    near = np.minimum(da, db)
    dark = (ia + ib) % 2 == 0
    tone = np.where(dark, 38, 118) + 26 * (_hash01(ia, ib, 4) - 0.5) + 30 * (_soft_noise(u, v, 18, 2) - 0.5) + 12 * (_soft_noise(u, v, 4, 6) - 0.5)
    return (tone, tone, tone * 1.04), _joint(near, 4.6, p), _joint(near, 1.5, p) * 0.85


def _hall(p, u, v):
    """The great hall: flagstones, and through the middle course a run of gold inlaid lozenges between two gold rails."""
    (r, g, b), joint, _ = _flagstones(p, u, v)
    mid, half = 85.0, 34.0
    inside_band = np.abs(v - mid) < half
    k = 84.0
    x = np.mod(u, k) - k / 2
    diamond = np.abs(x) / (k / 2) + np.abs(v - mid) / half
    slab = 44 + 26 * (_soft_noise(u, v, 13, 12) - 0.5)
    inner = np.where(diamond < 0.62, 96 + 30 * (_soft_noise(u, v, 9, 14) - 0.5), slab)
    red = diamond < 0.34
    r = np.where(inside_band, np.where(red, 150, inner), r)
    g = np.where(inside_band, np.where(red, 34, inner), g)
    b = np.where(inside_band, np.where(red, 26, inner), b)
    joint = np.where(inside_band, 0, joint)
    rail = np.maximum(_joint(np.abs(v - mid - half), 3.6, p), _joint(np.abs(v - mid + half), 3.6, p))
    slope = 25.0
    line = np.maximum(_joint(np.abs(diamond - 0.98) * slope, 1.8, p), _joint(np.abs(diamond - 0.62) * slope, 1.3, p)) * inside_band
    return (r, g, b), joint, np.maximum(rail, line)


CLASSIC_FLOORS = {
    "flags": lambda: _stone_floor(_flagstones, 0.62), "cathedral": lambda: _stone_floor(_cathedral, 0.6),
    "hall": lambda: _stone_floor(_hall, 0.62),
}
CLASSIC_FLOOR = "hall"        # the one Classic wears; the others stay selectable here


def floor_classic(variant=None):
    """Castle stone in torchlight, see through like every other floor."""
    return CLASSIC_FLOORS[variant or CLASSIC_FLOOR]()


def _keep_floor(p, u, v):
    """The castle hall: flagstones with a crimson runner laid along them, a gold edge and a woven diamond border."""
    (r, g, b), joint, _ = _flagstones(p, u, v)
    r, g, b = r * 1.0, g * 0.94, b * 0.86
    mid, half = 85.0, 36.0
    off = np.abs(v - mid)
    cloth = off < half
    weave = 1 + 0.20 * (_soft_noise(u, v, 14, 21) - 0.5) + 0.16 * (_soft_noise(u, v, 3, 22) - 0.5)
    k = 46.0
    x = np.mod(u, k) - k / 2
    diamond = np.abs(x) / 15.0 + off / 13.0
    r = np.where(cloth, 150 * weave, r)
    g = np.where(cloth, 22 * weave, g)
    b = np.where(cloth, 30 * weave, b)
    dark = cloth & (off > half - 9)
    r, g, b = np.where(dark, r * 0.55, r), np.where(dark, g * 0.55, g), np.where(dark, b * 0.55, b)
    gold = np.maximum(_joint(np.abs(off - half), 3.4, p), _joint(np.abs(off - half + 9), 1.8, p))
    gold = np.maximum(gold, _joint(np.abs(diamond - 1.0) * 10.0, 2.0, p) * cloth)
    gold = np.maximum(gold, np.clip((0.34 - diamond) * 10 + 0.5, 0, 1) * cloth)
    return (r, g, b), np.where(cloth, 0, joint), gold


def _tome_floor(p, u, v):
    """Tooled leather: a gold lattice, a small lozenge in every field, on dark oxblood."""
    size = 64.0
    a, b = (u + v * 1.3) / size, (u - v * 1.3) / size
    fa, fb = a - np.floor(a), b - np.floor(b)
    da, db = np.minimum(fa, 1 - fa), np.minimum(fb, 1 - fb)
    edge = np.minimum(da, db) * size * 0.78
    heart = np.maximum(np.abs(fa - 0.5), np.abs(fb - 0.5))
    tone = 1 + 0.5 * (_soft_noise(u, v, 20, 31) - 0.5) + 0.3 * (_soft_noise(u, v, 4, 32) - 0.5) + 0.25 * (0.5 - heart)
    knot = np.hypot(da, db) * size * 0.78
    gold = np.maximum(_joint(edge, 2.6, p), _joint(np.abs(edge - 5.0), 1.1, p) * 0.7)
    gold = np.maximum(gold, np.clip((0.085 - heart) * 30 + 0.5, 0, 1))
    gold = np.maximum(gold, _joint(np.abs(heart - 0.16) * size * 0.78, 1.2, p) * 0.8)
    gold = np.maximum(gold, np.clip(5.0 - knot, 0, 1))
    return (92 * tone, 27 * tone, 24 * tone), np.zeros(p.shape), gold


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
    "classic": {"grid.tga": floor_classic},
    "keep": {"grid.tga": lambda: _stone_floor(_keep_floor, 0.62)},
    "tome": {"grid.tga": lambda: _stone_floor(_tome_floor, 0.62)},
    "shades": {"grid.tga": floor_shades_quiet},
    # Synthwave's Neon steps (generate_theme_chrome.py NEON_STEPS): Synthwave's floor faded toward the Shades floor
    "neon25": {"grid.tga": lambda: floor_neon(25)},
    "neon50": {"grid.tga": lambda: floor_neon(50)},
    "neon75": {"grid.tga": lambda: floor_neon(75)},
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
