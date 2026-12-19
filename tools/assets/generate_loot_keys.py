#!/usr/bin/env python3
"""Bakes the group loot roll keys' two sprites (Modules/Skins/LootRolls.lua): the NEED die and the GREED coin.

    loot_keys.tga   64 x 32  need_die at x = 1, y = 1 and greed_coin at x = 33, y = 1, each 18 x 18, full colour

Both sprites are the approved pixel art, loaded as they are from loot_keys_art/ (need_die.png, greed_coin.png: 18 x 18 RGBA, a
cyan isometric die with pips and a gold coin with a diamond). Nothing is drawn or recoloured here: a key shows them untinted
(a roll the player cannot make is desaturated and dimmed in Lua). The atlas is two 32 x 32 cells; a sprite sits one texel in from
its cell's top left, so every sprite has a clear gutter of at least one texel on every side (the 64 x 32 canvas is a power of two,
a file texture of any other size draws nothing). The texcoords LootRolls.lua uses are x / 64 and y / 32 of these positions.
It draws at one texel per physical pixel with nearest sampling, so every edge is a whole pixel.

Needs Pillow and the shared TGA writer of generate_warrior_powerups.py. Deterministic: the same art writes the same bytes.
Output: 18-byte header, image type 2, descriptor 0x28 (top-left origin, 8 alpha bits), BGRA top-to-bottom.

    python3 tools/assets/generate_loot_keys.py      (FS_ASSET_OUTPUT_DIR overrides the .tga directory,
                                                       FS_ASSETS_DIR the folder holding the shared writer and loot_keys_art/,
                                                       FS_LOOT_KEYS_ART_DIR the art folder)
"""

from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("FS_ASSETS_DIR") or _HERE)
import generate_warrior_powerups as W  # noqa: E402  (the shared TGA writer)

ART_DIR = os.environ.get("FS_LOOT_KEYS_ART_DIR") or os.path.join(os.environ.get("FS_ASSETS_DIR") or _HERE, "loot_keys_art")
ATLAS_W, ATLAS_H = 64, 32
SIZE = 18
# (art file, x, y) of each sprite in the atlas, in sprite id order
SPRITES = (("need_die", 1, 1), ("greed_coin", 33, 1))


def sprite(name):
    """The art as straight RGBA bytes, checked to be the 18 x 18 the keys draw."""
    from PIL import Image

    img = Image.open(os.path.join(ART_DIR, name + ".png")).convert("RGBA")
    assert img.size == (SIZE, SIZE), f"{name}.png is {img.size}, the keys draw {SIZE} x {SIZE}"
    return (SIZE, SIZE, img.tobytes())


def main():
    out = os.environ.get("FS_ASSET_OUTPUT_DIR", os.path.join(_HERE, "..", "..", "forever-stuwave", "Media", "Textures"))
    sprites = [sprite(name) for name, _, _ in SPRITES]
    placed = [(sid, x, y) for sid, (_, x, y) in enumerate(SPRITES, 1)]
    os.makedirs(out, exist_ok=True)
    W.write_tga(os.path.join(out, "loot_keys.tga"), (ATLAS_W, ATLAS_H, placed), sprites)


if __name__ == "__main__":
    main()
