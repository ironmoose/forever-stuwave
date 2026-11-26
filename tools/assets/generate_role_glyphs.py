#!/usr/bin/env python3
"""Generates the role glyphs of the raid and party cells (the Cells group, Role tag Style: Glyph).

    role_glyph_tank.tga   16 x 16  a shield, white mask
    role_glyph_heal.tga   16 x 16  a cross, white mask
    role_glyph_dps.tga    16 x 16  a blade (point up), white mask

White masks tinted in Lua with the role colour. One texel per physical px, hard edges: a pixel is lit when its centre is
inside the shape, so nothing is soft. The polygons are the mockup's clip paths (unit-frame-customize, group 11).
Pure stdlib. Output: 18-byte header, image type 2, descriptor 0x28 (top-left origin, 8 alpha bits), BGRA top-to-bottom.

    python3 tools/assets/generate_role_glyphs.py      (FS_ASSET_OUTPUT_DIR overrides the .tga directory)
"""

import os
import struct

SIZE = 16

# polygons in percent of the glyph box, as the mockup's clip-path lists them
SHAPES = {
    "tank": [(0, 0), (100, 0), (100, 55), (50, 100), (0, 55)],
    "heal": [(35, 0), (65, 0), (65, 35), (100, 35), (100, 65), (65, 65), (65, 100), (35, 100), (35, 65), (0, 65), (0, 35), (35, 35)],
    "dps": [(45, 0), (55, 0), (60, 62), (85, 62), (85, 72), (60, 72), (60, 100), (40, 100), (40, 72), (15, 72), (15, 62), (40, 62)],
}


def inside(poly, x, y):
    """Even odd test of the point (x, y), in percent, against the polygon."""
    hit = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            if x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                hit = not hit
    return hit


def rows(poly):
    out = []
    for py in range(SIZE):
        row = []
        for px in range(SIZE):
            cx, cy = (px + 0.5) / SIZE * 100, (py + 0.5) / SIZE * 100
            row.append(255 if inside(poly, cx, cy) else 0)
        out.append(row)
    return out


def write(path, data):
    body = bytearray()
    for row in data:
        for a in row:
            body += bytes((255, 255, 255, a))
    header = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, SIZE, SIZE, 32, 0x28)
    with open(path, "wb") as fh:
        fh.write(header + bytes(body))


def main():
    out = os.environ.get("FS_ASSET_OUTPUT_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "forever-stuwave", "Media", "Textures"))
    os.makedirs(out, exist_ok=True)
    for name, poly in SHAPES.items():
        write(os.path.join(out, "role_glyph_" + name + ".tga"), rows(poly))


if __name__ == "__main__":
    main()
