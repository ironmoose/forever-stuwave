#!/usr/bin/env python3
"""Generates the Fighting game frame style's tapered bars: fg_hp_* and fg_mp_* (track, edge, fill), each with an _r mirror.

The bar is a rectangle whose right end leans `/` (the left end for the mirrored frames). Health and power are secret
numbers, so the fill is an ordinary StatusBar whose fill texture is the tapered shape: the engine crops it at the value,
and at full the slanted tip shows, as in the mockup. Masks do not clip on this client, so the shape lives in the alpha
channel of white textures, tinted by SetVertexColor.

  fg_hp_*  188 x 26 design size (files 256 x 32, stretched), 2 px edge, the right end leans 18 px      (health)
  fg_mp_*  188 x 10 design size (files 256 x 16, stretched), 1 px edge, the right end leans 8 px       (power)
  *_track  the whole outer shape
  *_edge   the outer shape minus the same shape pulled in by the edge width (a ring)
  *_fill   the inner shape (pulled in by the edge width), cut to the inner rectangle
  *_r      the same, mirrored left to right

The pieces stretch together, so they agree at every frame width. Pure stdlib like the other generators.

    python generate_frame_style_bars.py
"""

import math
import os
import struct

SS = 6


def coverage(shape, px, py, cw=1.0, ch=1.0):
    hits = 0
    for sy in range(SS):
        for sx in range(SS):
            if shape(px + (sx + 0.5) / SS * cw, py + (sy + 0.5) / SS * ch):
                hits += 1
    return hits / (SS * SS)


def outer_shape(w, h, lean, inset):
    """Inside the leaning rectangle pulled in by `inset` pixels on every side (distance measured square to the edge)."""
    norm = math.hypot(h, lean)

    def inside(x, y):
        if x < inset or y < inset or y > h - inset:
            return False
        # the slanted edge runs (w, 0) to (w - lean, h); distance of (x, y) to it, positive inside
        dist = ((w - x) * h - y * lean) / norm
        return dist >= inset

    return inside


def write(path, w, h, alpha_rows, mirror):
    out = bytearray()
    for row in alpha_rows:
        cells = list(reversed(row)) if mirror else row
        for a in cells:
            out += bytes((255, 255, 255, a))
    header = struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 0x28)
    with open(path, "wb") as fh:
        fh.write(header + bytes(out))


def rows(tw, th, shape, ref_w, ref_h, ox=0, oy=0):
    """Rows of alpha for a tw x th texture that covers the reference rectangle (ref_w x ref_h) offset by (ox, oy)."""
    sx, sy = ref_w / tw, ref_h / th
    return [[int(round(coverage(shape, (x * sx) + ox, (y * sy) + oy, sx, sy) * 255)) for x in range(tw)] for y in range(th)]


def make(out, name, w, h, lean, edge, tw, th):
    """w x h is the shape's design size; the files are tw x th (powers of two, which the client needs) and stretch to fit."""
    outer = outer_shape(w, h, lean, 0)
    inner = outer_shape(w, h, lean, edge)
    ring = lambda x, y: outer(x, y) and not inner(x, y)
    pieces = {
        name + "_track": (tw, th, rows(tw, th, outer, w, h)),
        name + "_edge": (tw, th, rows(tw, th, ring, w, h)),
        # the fill texture covers the inner rectangle only
        name + "_fill": (tw, th, rows(tw, th, inner, w - 2 * edge, h - 2 * edge, edge, edge)),
    }
    for piece, (pw, ph, data) in pieces.items():
        write(os.path.join(out, piece + ".tga"), pw, ph, data, False)
        write(os.path.join(out, piece + "_r.tga"), pw, ph, data, True)


def main():
    out = os.environ.get("FS_ASSET_OUTPUT_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "forever-stuwave", "Media", "Textures"))
    os.makedirs(out, exist_ok=True)
    make(out, "fg_hp", 188, 26, 18, 2, 256, 32)
    make(out, "fg_mp", 188, 10, 8, 1, 256, 16)


if __name__ == "__main__":
    main()
