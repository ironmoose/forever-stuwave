#!/usr/bin/env python3
"""Generates portrait_mosaic_grid.tga: the Mosaic portrait's grid.

WoW cannot pixelate a live portrait, so the Mosaic look lays this tile over the face: a dark line on the right and bottom
edge of every 8 x 8 cell (the rest is clear). The engine tiles it (SetHorizTile / SetVertTile with the REPEAT wrap), so the
face reads as chunky blocks. Pure stdlib like the other generators.

    python portrait_mosaic_grid.py
"""

import os
import struct

SIZE = 8


def main() -> None:
    out_dir = os.environ.get("FS_ASSET_OUTPUT_DIR") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "..", "forever-stuwave", "Media", "Textures"
    )
    os.makedirs(out_dir, exist_ok=True)
    pixels = bytearray()
    for y in range(SIZE):
        for x in range(SIZE):
            line = x == SIZE - 1 or y == SIZE - 1
            pixels += bytes((0, 0, 0, 120 if line else 0))
    header = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, SIZE, SIZE, 32, 0x28)
    with open(os.path.join(out_dir, "portrait_mosaic_grid.tga"), "wb") as fh:
        fh.write(header + bytes(pixels))


if __name__ == "__main__":
    main()
