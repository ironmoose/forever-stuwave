#!/usr/bin/env python3
"""Generates the data bar LVL segment's skull (DataBar.lua, the tally look).

    eta_skull.tga   8 x 8  one white 7 x 7 pixel skull in the top left corner, the rest clear (tinted cyan or amber in Lua)

The skull is the one in the approved mockup (SK there): a rounded top, two eye sockets, a nose notch, a jaw with teeth.
It is drawn at one texel per bar unit with nearest sampling, so every edge is a whole pixel; the 8 texel canvas is a power
of two (a file texture of any other size draws nothing), and Lua crops it to 7 / 8 of each side.
Pure stdlib. Output: 18-byte header, image type 2, descriptor 0x28 (top-left origin, 8 alpha bits), BGRA top-to-bottom.

    python3 tools/assets/generate_eta_skull.py      (FS_ASSET_OUTPUT_DIR overrides the .tga directory)
"""

import os
import struct

CANVAS = 8
SKULL = (
    ".XXXXX.",
    "XXXXXXX",
    "X.XXX.X",
    "X.XXX.X",
    "XXX.XXX",
    ".XXXXX.",
    ".X.X.X.",
)


def pixels():
    px = []
    for y in range(CANVAS):
        for x in range(CANVAS):
            lit = y < len(SKULL) and x < len(SKULL[y]) and SKULL[y][x] == "X"
            px.append((255, 255, 255, 255) if lit else (255, 255, 255, 0))
    return px


def write(name, size, px, out):
    path = os.path.join(out, name)
    header = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, size, size, 32, 0x28)
    with open(path, "wb") as fh:
        fh.write(header)
        fh.write(bytes(b for r, g, bl, a in px for b in (bl, g, r, a)))
    print(f"wrote {path} ({size}x{size})")


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.environ.get("FS_ASSET_OUTPUT_DIR", os.path.join(here, "..", "..", "forever-stuwave", "Media", "Textures"))
    write("eta_skull.tga", CANVAS, pixels(), out)


if __name__ == "__main__":
    main()
