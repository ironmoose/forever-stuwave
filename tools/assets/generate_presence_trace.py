#!/usr/bin/env python3
"""Generates the friends window's presence traces (Modules/Skins/Social.lua, the neon terminal look of
mockups/social-2026-12-16.html, concept A).

presence_trace.tga (64 x 32): one period of a heartbeat line, white, 2 texels thick, on transparent. It tiles across a
friend card (the texture is set with REPEAT horizontally and the tex coords run past 1), and is tinted in Lua to the
friend's presence colour. An away friend draws it at half height, so the beat is flatter with the same texture.

presence_dots.tga (8 x 4): one dash of the dotted dead line of an offline friend, 2 texels lit of 8, centred vertically.

Hard pixels, no anti aliasing: the STUwave look is pixel snapped. Pure stdlib, as the other generators here. Output:
18 byte header, image type 2, descriptor 0x28 (top-left origin, 8 alpha bits), BGRA top to bottom.

    python generate_presence_trace.py
"""

import os
import struct

TRACE_W, TRACE_H = 64, 32
BASE = 18           # the flat line's row
THICK = 2           # line thickness in texels
# The heartbeat: (x, y) points of one period, flat, a sharp spike up, a deeper dip, a small rebound, flat again.
POINTS = [(0, BASE), (22, BASE), (25, BASE - 13), (29, BASE + 11), (32, BASE - 4), (34, BASE), (63, BASE)]

DOTS_W, DOTS_H = 8, 4


def out_dir():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.environ.get("FS_ASSET_OUTPUT_DIR", os.path.join(here, "..", "..", "forever-stuwave", "Media", "Textures"))


def line_cells(points):
    """Every texel the polyline passes through, one per column step and one per row step (a connected 1 texel line)."""
    cells = set()
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        dx, dy = x1 - x0, y1 - y0
        steps = max(abs(dx), abs(dy), 1)
        for i in range(steps + 1):
            cells.add((round(x0 + dx * i / steps), round(y0 + dy * i / steps)))
    return cells


def build_trace():
    grid = [[0] * TRACE_W for _ in range(TRACE_H)]
    for x, y in line_cells(POINTS):
        # a THICK x THICK brush, wrapped in x so the tile joins its neighbour without a seam
        for t in range(THICK):
            for u in range(THICK):
                if 0 <= y + t < TRACE_H:
                    grid[y + t][(x + u) % TRACE_W] = 255
    return grid


def build_dots():
    grid = [[0] * DOTS_W for _ in range(DOTS_H)]
    for y in (1, 2):
        for x in (0, 1):
            grid[y][x] = 255
    return grid


def write_tga(path, grid):
    h, w = len(grid), len(grid[0])
    header = bytes([0, 0, 2, 0, 0, 0, 0, 0]) + struct.pack("<HHHH", 0, 0, w, h) + bytes([32, 0x28])
    pixels = bytearray()
    for row in grid:
        for a in row:
            pixels += bytes([255, 255, 255, a])
    with open(path, "wb") as f:
        f.write(header)
        f.write(pixels)
    print(f"wrote {path}")


if __name__ == "__main__":
    write_tga(os.path.join(out_dir(), "presence_trace.tga"), build_trace())
    write_tga(os.path.join(out_dir(), "presence_dots.tga"), build_dots())
