#!/usr/bin/env python3
"""Build FSSegment-Regular.ttf: the 7-segment face of the Arcade readout frame style.

The glyph outlines are drawn here from nothing (rectangles with pointed ends, the usual lit-segment shape), so the font
derives from no licensed font and needs no notice in docs/THIRD_PARTY_NOTICES.md. It is a STATIC TrueType font on purpose:
WoW's renderer refuses variable fonts (see the wow-addon-bundled-font-not-loading note in docs/DEVELOPMENT.md).

Coverage: 0-9, A-Z (lower case maps to the same shapes), space, and  / % - + . : ' ?  (anything the readout can show,
including the dead / ghost / offline words). Every glyph is 600 units wide on a 1000 unit em; digits are 760 high.

Needs fonttools (a development dependency, not a runtime one):

    uv run python tools/assets/make_segment_font.py

Output: forever-stuwave/Media/Fonts/FSSegment-Regular.ttf (FS_ASSET_OUTPUT_DIR overrides the folder).
"""

from __future__ import annotations

import os
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import newTable
from fontTools.ttLib.tables import otTables

WIDTH = 600
X0, X1 = 70, 530          # outer left / right of a digit
Y0, Y1 = 0, 760           # bottom / top
T = 84                    # segment thickness
GAP = 14                  # gap between neighbouring segments
MID = (Y0 + Y1) // 2


def hseg(y_center: int, x_left: int, x_right: int):
    """A horizontal segment, pointed at both ends, centred on y_center."""
    h = T // 2
    return [(x_left, y_center), (x_left + h, y_center + h), (x_right - h, y_center + h),
            (x_right, y_center), (x_right - h, y_center - h), (x_left + h, y_center - h)]


def vseg(x_center: int, y_bottom: int, y_top: int):
    """A vertical segment, pointed at both ends, centred on x_center."""
    h = T // 2
    return [(x_center, y_bottom), (x_center + h, y_bottom + h), (x_center + h, y_top - h),
            (x_center, y_top), (x_center - h, y_top - h), (x_center - h, y_bottom + h)]


def segments():
    left, right = X0 + T // 2, X1 - T // 2
    lo, hi = Y0 + T // 2, Y1 - T // 2
    inner_l, inner_r = left + T // 2 + GAP, right - T // 2 - GAP
    return {
        "a": hseg(hi, inner_l - T // 2, inner_r + T // 2),
        "g": hseg(MID, inner_l - T // 2, inner_r + T // 2),
        "d": hseg(lo, inner_l - T // 2, inner_r + T // 2),
        "f": vseg(left, MID + GAP, hi - GAP),
        "b": vseg(right, MID + GAP, hi - GAP),
        "e": vseg(left, lo + GAP, MID - GAP),
        "c": vseg(right, lo + GAP, MID - GAP),
    }


LIT = {
    "0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "4": "bcfg", "5": "acdfg", "6": "acdefg", "7": "abc",
    "8": "abcdefg", "9": "abcdfg",
    "A": "abcefg", "B": "cdefg", "C": "adef", "D": "bcdeg", "E": "adefg", "F": "aefg", "G": "acdef", "H": "bcefg",
    "I": "ef", "J": "bcde", "K": "efg", "L": "def", "M": "abcef", "N": "ceg", "O": "abcdef", "P": "abefg",
    "Q": "abcfg", "R": "eg", "S": "acdfg", "T": "defg", "U": "bcdef", "V": "cde", "W": "cdeg", "X": "bcefg",
    "Y": "bcdfg", "Z": "abdeg",
    "-": "g", "?": "abeg", "'": "f", "_": "d", "=": "dg",
}


def box(x0, y0, x1, y1):
    return [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]


def extra_shapes():
    dot = 96
    shapes = {
        ".": [box(X0 + 150, Y0, X0 + 150 + dot, Y0 + dot)],
        ":": [box(X0 + 150, Y0 + 150, X0 + 150 + dot, Y0 + 150 + dot), box(X0 + 150, Y1 - 150 - dot, X0 + 150 + dot, Y1 - 150)],
        "/": [[(X0 + 40, Y0), (X0 + 40 + T + 20, Y0), (X1 - 40, Y1), (X1 - 40 - T - 20, Y1)]],
        "+": [box(X0 + 150, MID - T // 2, X1 - 150, MID + T // 2), box(WIDTH // 2 - T // 2, MID - 150, WIDTH // 2 + T // 2, MID + 150)],
        "%": [box(X0, Y1 - 190, X0 + 190, Y1), [(X0 + 40, Y0), (X0 + 40 + T + 20, Y0), (X1 - 40, Y1), (X1 - 40 - T - 20, Y1)],
              box(X1 - 190, Y0, X1, Y0 + 190)],
    }
    return shapes


def clockwise(points):
    """TrueType outer contours run clockwise (y up): reverse a counter clockwise one."""
    area = 0
    for i, (x1, y1) in enumerate(points):
        x2, y2 = points[(i + 1) % len(points)]
        area += x1 * y2 - x2 * y1
    return points if area < 0 else list(reversed(points))


def glyph(contours):
    pen = TTGlyphPen(None)
    for points in contours:
        pts = clockwise(points)
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
        pen.closePath()
    return pen.glyph()


def build(out_dir: Path) -> Path:
    segs = segments()
    chars: dict[str, list] = {" ": []}
    for ch, lit in LIT.items():
        chars[ch] = [segs[s] for s in lit]
    chars.update(extra_shapes())
    # lower case is the upper case shape
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        chars[ch.lower()] = chars[ch]

    names = [".notdef"] + [f"uni{ord(c):04X}" for c in sorted(chars)]
    cmap = {ord(c): f"uni{ord(c):04X}" for c in chars}
    glyphs = {".notdef": glyph([box(X0, Y0, X1, Y1), box(X0 + T, Y0 + T, X1 - T, Y1 - T)[::-1]])}
    for c, contours in chars.items():
        glyphs[f"uni{ord(c):04X}"] = glyph(contours)

    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({n: (WIDTH, 0) for n in names})
    fb.setupHorizontalHeader(ascent=800, descent=-120)
    fb.setupNameTable({
        "familyName": "FS Segment", "styleName": "Regular", "uniqueFontIdentifier": "FSSegment-Regular: Forever STUwave",
        "fullName": "FS Segment Regular", "psName": "FSSegment-Regular", "version": "Version 1.000",
        "description": "Seven segment digits and letters drawn for Forever STUwave. Original outlines.",
    })
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-120, usWinAscent=800, usWinDescent=120, achVendID="FSTU",
                version=4, fsType=0, fsSelection=0x40, sxHeight=700, sCapHeight=700, usMaxContext=0, usDefaultChar=0, usBreakChar=32)
    fb.setupPost()
    # The bundled faces the client loads carry a GDEF table and an OS/2 table of version 4; the ones it has refused have an
    # OS/2 table of version 3 and no GDEF. Outlines and metrics do not depend on either.
    gdef = newTable("GDEF")
    gdef.table = otTables.GDEF()
    gdef.table.Version = 0x00010000
    gdef.table.GlyphClassDef = otTables.GlyphClassDef()
    gdef.table.GlyphClassDef.classDefs = {n: 1 for n in names[1:]}
    gdef.table.AttachList = gdef.table.LigCaretList = gdef.table.MarkAttachClassDef = None
    fb.font["GDEF"] = gdef
    gasp = newTable("gasp")
    gasp.version, gasp.gaspRange = 1, {0xFFFF: 15}
    fb.font["gasp"] = gasp
    path = out_dir / "FSSegment-Regular.ttf"
    fb.save(str(path))
    return path


def main() -> None:
    default = Path(__file__).resolve().parents[2] / "forever-stuwave" / "Media" / "Fonts"
    out = Path(os.environ.get("FS_ASSET_OUTPUT_DIR", default))
    out.mkdir(parents=True, exist_ok=True)
    print(build(out))


if __name__ == "__main__":
    main()
