#!/usr/bin/env python3
"""Bakes the 8-bit look of the Warlock execute alert (Modules/CombatHud/WarlockExecute.lua).

    warlock_execute.tga   256 x 256, 1 texel per sprite px, full colour unless noted

        demon_range   the horned demon head shown while the target is in range, demon_range.png as it is
        demon_lit     the second head, shown while Soul Fire is lit, demon_lit.png as it is
        ring_vi/_gr   the two rings of the pop up's rune circle, violet and green, without the runes
        rune1..16     the sixteen runes, white (the module tints them and moves them round the circle)
        siderune      the rune beside the title, white with a black edge (tinted)
        t_exec        EXECUTE in violet
        t_fire        SOUL FIRE in green
        t_fire_am     SOUL FIRE in amber, for the last stretch of the drain bar

The two heads are approved pixel art in warlock_execute_art/ and are copied texel for texel: nothing is redrawn or recoloured.
The runes and words are the Warrior power-up alerts' own drawers (generate_warrior_powerups.py: its runes, title
font, letter, scanline pass and TGA writer), so the pop up is one family with them. X, L and F are added to the font here.

    python3 tools/assets/generate_warlock_execute.py   (FS_ASSET_OUTPUT_DIR overrides the .tga directory, FS_ASSETS_DIR the
                                                        folder holding generate_warrior_powerups.py and the art folder,
                                                        FS_WARLOCK_EXECUTE_ART_DIR the art folder)
Needs numpy and Pillow. Deterministic: the same source writes the same bytes.
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("FS_ASSETS_DIR") or _HERE)
import generate_warrior_powerups as W  # noqa: E402  (the shared bake machinery)

ART_DIR = os.environ.get("FS_WARLOCK_EXECUTE_ART_DIR") or os.path.join(
    os.environ.get("FS_ASSETS_DIR") or _HERE, "warlock_execute_art")
SIZE = 256
EXTRA_FONT = {
    "X": ["X...X", "X...X", ".X.X.", "..X..", ".X.X.", "X...X", "X...X"],
    "L": ["X....", "X....", "X....", "X....", "X....", "X....", "XXXXX"],
    "F": ["XXXXX", "X....", "X....", "XXXX.", "X....", "X....", "X...."],
}
PALETTES = {
    "xvio": (("#f3d0ff", "#c04cff", "#6a2aa0"), "#3a1d5c"),
    "xfel": (("#eaffe0", "#39ff14", "#1c8a0a"), "#0c3a04"),
    "xamb": (("#fff0c8", "#ffb648", "#9a5a10"), "#4a3008"),
}
RINGS = {"ring_vi": "#a855f7", "ring_gr": "#39ff14"}
RING_R = 35
TITLES = (("t_exec", "EXECUTE", "xvio"), ("t_fire", "SOUL FIRE", "xfel"), ("t_fire_am", "SOUL FIRE", "xamb"))
# the top left of each sprite in the atlas; the titles and rings keep a clear gutter round them
PLACE = {
    "demon_range": (1, 1), "demon_lit": (53, 1), "ring_vi": (102, 1), "ring_gr": (178, 1),
    "siderune": (122, 146), "t_exec": (1, 80), "t_fire": (1, 102), "t_fire_am": (1, 124),
}
PLACE.update({f"rune{i}": (1 + (i - 1) * 7, 146) for i in range(1, 17)})


def _compose(p, keep=lambda key: True):
    """The painted objects of `p` whose key passes `keep`, over one another on the 150 x 96 canvas."""
    from PIL import Image

    out = Image.new("RGBA", (W.GW, W.GH), (0, 0, 0, 0))
    for key, sid, x, y in p.items:
        if keep(key):
            w, h, data = p.sprites[sid - 1]
            out.alpha_composite(Image.frombytes("RGBA", (w, h), data), (x, y))
    return out


def _crop(img):
    """(sprite image, x, y): the drawn part and where it sits on the canvas."""
    box = img.getchannel("A").getbbox()
    return img.crop(box), box[0], box[1]


def _ring(color):
    """The Warrior circle's two rings, wide enough to hold a head. Drawn edge first and colour second over the whole circle, so
    neighbouring pixels never cover one another. No spokes: the head fills the middle."""
    p = W.Painter()
    p.memo_on = False

    def paint():
        for rr, th in ((RING_R, 2), (RING_R - 9, 1)):
            points = [(int(RING_R + 1 + round(math.cos(a) * rr)), int(RING_R + 1 + round(math.sin(a) * rr)))
                      for a in (i / (rr * 8) * math.tau for i in range(rr * 8))]
            for x, y in points:
                p.P(x - 1, y - 1, th + 2, th + 2, W.K["ink"])
            for x, y in points:
                p.P(x, y, th, th, color)
    W.obj(p, "ring", paint)
    img, _, _ = _crop(_compose(p))
    return img, None, None


def _title(text, pal):
    p = W.Painter()
    p.memo_on = False
    W.word(p, "x", text, W.WY, lambda i, ch, x, y, lw: {"x": x, "y": y, "pal": PALETTES[pal]})
    return _crop(_compose(p))


def _glyph(rows):
    from PIL import Image

    img = Image.new("RGBA", (5, 5), (0, 0, 0, 0))
    for j, row in enumerate(rows):
        for i, c in enumerate(row):
            if c == "X":
                img.putpixel((i, j), (255, 255, 255, 255))
    return img


def _side_rune():
    p = W.Painter()
    p.memo_on = False
    W.rune(p, "x", 1, 1, W.RUNE_T, "#ffffff")
    return _compose(p).crop((0, 0, 7, 9))


def sprites():
    """{name: (image, canvas x, canvas y)}; x, y are None for the sprites the module places itself."""
    from PIL import Image

    W.FONT.update({k: v for k, v in EXTRA_FONT.items() if k not in W.FONT})
    out = {}
    for name in ("demon_range", "demon_lit"):
        out[name] = (Image.open(os.path.join(ART_DIR, name + ".png")).convert("RGBA"), None, None)
    for name, color in RINGS.items():
        out[name] = _ring(color)
    for i, rows in enumerate(W.FUTH, 1):
        out[f"rune{i}"] = (_glyph(rows), None, None)
    out["siderune"] = (_side_rune(), None, None)
    for name, text, pal in TITLES:
        out[name] = _title(text, pal)
    return out


def layout():
    """{name: (tx, ty, w, h, canvas x or None, canvas y or None)}, the table WarlockExecute.lua mirrors."""
    return {name: (*PLACE[name], img.width, img.height, x, y) for name, (img, x, y) in sprites().items()}


def atlas():
    """The atlas as (SIZE, SIZE, 4) RGBA bytes."""
    px = np.zeros((SIZE, SIZE, 4), np.uint8)
    used = np.zeros((SIZE, SIZE), bool)
    for name, (img, _, _) in sprites().items():
        tx, ty = PLACE[name]
        w, h = img.size
        assert tx + w < SIZE and ty + h < SIZE and not used[ty:ty + h, tx:tx + w].any(), f"{name} does not fit"
        px[ty:ty + h, tx:tx + w] = np.asarray(img)
        used[ty:ty + h, tx:tx + w] = True
    return (SIZE, SIZE, px.tobytes())


def main():
    out = os.environ.get("FS_ASSET_OUTPUT_DIR", os.path.join(_HERE, "..", "..", "forever-stuwave", "Media", "Textures"))
    os.makedirs(out, exist_ok=True)
    W.write_tga(os.path.join(out, "warlock_execute.tga"), (SIZE, SIZE, [(1, 0, 0)]), [atlas()])


if __name__ == "__main__":
    main()
