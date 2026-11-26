#!/usr/bin/env python3
"""Bakes the profession skill bar art: per profession a scene flipbook and an edge strip flipbook, plus the shared glint,
band and seam textures, and the manifest Modules/Skins/ProfessionBarArt.lua.

    python tools/assets/profbar/bake.py write [--out DIR]     write every texture and the manifest (FS_ASSET_OUTPUT_DIR works too)
    python tools/assets/profbar/bake.py check [--full]        exit 1 unless the committed files are current (sampled frames, or all)
    python tools/assets/profbar/bake.py preview OUT.png [scale] [frames]   contact sheet of every profession at three fills

Scene sheet  <id>_scene.tga : 24 frames of 441 x 18 (8 fps, 3 s loop), 1 texel gutter, 2 across x 12 down in 1024 x 256.
Engineering also has engineering_snap.tga (the scene with the cogs stepped, 2 levels x 24 frames, 1024 x 512) and
engineering_splash.tga (its oil splash, 24 strips of 96 x 36 with the surface on row 18). ripple.tga: the smooth reaching-max ripple.
Edge sheet   <id>_edge.tga  : 96 x 18 strips, 10 across in 1024 x 128: frames 0..23 the loop, 24..32 the skill up moment, 33..41
                              the gold burst at the end of the bar (reaching max). The fill edge is column 48 of a strip.
glints.tga   : 24 frames of 441 x 18, transparent, the few gold glints of a maxed bar (same layout as a scene sheet).
band.tga     : 32 x 32, the dithered sweep band (white, alpha) tinted by the game; seam.tga: 512 x 32, the Mining node's split.
The scenes are scenes.py and the edges edges.py, both ported from mockups/profession-skill-bar-8bit-r2-2026-11-25.html.
Pure Python (stdlib only), deterministic."""

import argparse
import multiprocessing
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import edges  # noqa: E402
import lib  # noqa: E402
import scenes  # noqa: E402
from lib import H, NF, W, Img, Sheet, dith, fl, frac, hash_, jround, q8, write_tga  # noqa: E402

ROOT = HERE.parent.parent.parent
TEXTURES = ROOT / "forever-stuwave" / "Media" / "Textures"
MANIFEST = ROOT / "forever-stuwave" / "Modules" / "Skins" / "ProfessionBarArt.lua"
SUBDIR = "profbar"

SCENE_SHEET = (1024, 256)
SCENE_CELL = (W + 2, H + 2)
SCENE_COLS = 2
EDGE_SHEET = (1024, 128)
EDGE_CELL = (edges.EW + 2, edges.EH + 2)
EDGE_COLS = 10
EDGE_UP, EDGE_UPN, EDGE_GOLD, EDGE_GOLDN = NF, 9, NF + 9, 9
EDGE_FRAMES = NF + 9 + 9
SNAP_SHEET = (1024, 512)      # Engineering's skill up cog step: 2 levels x 24 frames of the scene, same cell layout
SPLASH_SHEET = (1024, 128)    # Engineering's splash: 24 strips of 96 x 36, 10 across
SPLASH_CELL = (edges.SW + 2, edges.SH + 2)
RIPPLE = (32, 32)

# id (the file stem and the Lua key), mockup letter, scene builder, the skill line ids the profession window reports, the
# lower case name fragments tried when no id matches, and how much brighter a maxed bar is (the ADD overlay alpha; First Aid is
# already pale linen, so it gets a smaller lift: the "maxed too pale" nit)
PROFS = [
    ("alchemy", "A", "alchemy", (171,), ("alchemy",), 0.25),
    ("blacksmithing", "B", "blacksmithing", (164,), ("blacksmith",), 0.25),
    ("enchanting", "E", "enchanting", (333,), ("enchant",), 0.25),
    ("engineering", "G", "engineering", (202,), ("engineer",), 0.25),
    ("herbalism", "H", "herbalism", (182,), ("herbal",), 0.25),
    ("leatherworking", "L", "leatherworking", (165,), ("leatherwork",), 0.25),
    ("mining", "M", "mining", (186,), ("mining",), 0.25),
    ("skinning", "S", "skinning", (393,), ("skinning",), 0.25),
    ("tailoring", "T", "tailoring", (197,), ("tailor",), 0.25),
    ("cooking", "K", "cooking", (185,), ("cooking",), 0.25),
    ("firstaid", "I", "firstaid", (129,), ("first aid", "firstaid"), 0.07),
    ("fishing", "F", "fishing", (356,), ("fishing",), 0.25),
]


def cell_origin(f, cell, cols):
    return (f % cols) * cell[0] + 1, (f // cols) * cell[1] + 1


def scene_cell_bytes(name, f):
    sc = scenes.BUILD[name]()
    buf = scenes.render(sc, f)
    out = bytearray()
    for c in buf:
        out += bytes((q8(c[0]), q8(c[1]), q8(c[2]), 255))
    return bytes(out)


def scene_cell_bytes_snap(name, f, snap):
    sc = scenes.BUILD[name]()
    out = bytearray()
    for c in scenes.render(sc, f, snap=snap):
        out += bytes((q8(c[0]), q8(c[1]), q8(c[2]), 255))
    return bytes(out)


def bake_prof(args):
    """(scene sheet bytes, edge sheet bytes) of one profession."""
    pid, key, name = args[0], args[1], args[2]
    sc = scenes.BUILD[name]()
    sheet = Sheet(*SCENE_SHEET)
    for f in range(NF):
        buf = scenes.render(sc, f)
        im = Img(W, H)
        for i, c in enumerate(buf):
            px = im.d[i]
            px[0], px[1], px[2], px[3] = c[0], c[1], c[2], 255.0
        sheet.put(im, *cell_origin(f, SCENE_CELL, SCENE_COLS))
    esheet = Sheet(*EDGE_SHEET)
    acc, accL = sc["acc"], sc["accL"]
    for f in range(NF):
        esheet.put(edges.edge_frame(key, acc, accL, f), *cell_origin(f, EDGE_CELL, EDGE_COLS))
    for k in range(EDGE_UPN):
        esheet.put(edges.burst_frame(key, acc, k), *cell_origin(EDGE_UP + k, EDGE_CELL, EDGE_COLS))
    for k in range(EDGE_GOLDN):
        esheet.put(edges.burst_frame(key, acc, k, gold=True), *cell_origin(EDGE_GOLD + k, EDGE_CELL, EDGE_COLS))
    extras = {}
    if name == "engineering":
        snap = Sheet(*SNAP_SHEET)
        for level in (1, 2):
            for f in range(NF):
                buf = scenes.render(sc, f, snap=level)
                im = Img(W, H)
                for i, c in enumerate(buf):
                    px = im.d[i]
                    px[0], px[1], px[2], px[3] = c[0], c[1], c[2], 255.0
                snap.put(im, *cell_origin((level - 1) * NF + f, SCENE_CELL, SCENE_COLS))
        spl = Sheet(*SPLASH_SHEET)
        for f in range(NF):
            spl.put(edges.splash_frame(f), *cell_origin(f, SPLASH_CELL, EDGE_COLS))
        extras = {"engineering_snap": (SNAP_SHEET, bytes(snap.buf)), "engineering_splash": (SPLASH_SHEET, bytes(spl.buf))}
    return pid, bytes(sheet.buf), bytes(esheet.buf), extras


def glints_sheet():
    sheet = Sheet(*SCENE_SHEET)
    gold, white = lib.GOLD, lib.WHITE
    for f in range(NF):
        im = Img(W, H)
        T = f / NF
        for i in range(9):
            ph = hash_(i + 300)
            px = fl(hash_(i + 310) * W)
            py = 1 + fl(hash_(i + 320) * 14)
            a = frac(T * 2 - ph)
            if a < 0.25:
                im.P(px, py, white)
                if a > 0.08:
                    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        im.P(px + dx, py + dy, gold)
        sheet.put(im, *cell_origin(f, SCENE_CELL, SCENE_COLS))
    return bytes(sheet.buf)


def ripple_sheet():
    """The reaching-max ripple: white, smooth alpha falling from 85% at column 16 to 0 at 8 texels either side, rows 0..17."""
    sheet = Sheet(*RIPPLE)
    for y in range(18):
        for x in range(32):
            d = abs(x - 16)
            if d < 8:
                i = (y * 32 + x) * 4
                sheet.buf[i:i + 4] = bytes((255, 255, 255, q8((1 - d / 8) * 0.85 * 255)))
    return bytes(sheet.buf)


def band_sheet():
    """The sweep: a white dithered band 24 wide (alpha 0 or 255), its centre at column 16, in the top 18 rows."""
    im = Img(32, 32)
    for y in range(18):
        for x in range(32):
            d = abs(x - 16)
            if d < 12 and dith(x, y, (1 - d / 12) * 0.8):
                im.P(x, y, lib.WHITE)
    sheet = Sheet(32, 32)
    sheet.put(im, 0, 0)
    return bytes(sheet.buf)


def seam_sheet():
    """The Mining node split along a bright seam: the mockup's wavy line (white core, cyan edge, ink rim), 441 x 18 in 512 x 32."""
    import math
    im = Img(512, 32)
    for x in range(W):
        y = 9 + jround(2.6 * math.sin(x / 9) + 1.5 * math.sin(x / 4.3))
        for dy in (-2, -1, 0, 1, 2):
            c = lib.WHITE if dy == 0 else lib.hexc("#22e0ff") if abs(dy) == 1 else lib.INK
            im.P(x, y + dy, c)
    sheet = Sheet(512, 32)
    sheet.put(im, 0, 0)
    return bytes(sheet.buf)


def lua_color(c):
    return "{ %.3f, %.3f, %.3f }" % (c[0] / 255, c[1] / 255, c[2] / 255)


def manifest_text():
    lines = [
        "-- Forever STUwave: the profession skill bar art manifest.",
        "-- GENERATED by tools/assets/profbar/bake.py; do not edit (profbar-harness.py checks it).",
        "-- Scene sheets hold FRAMES cells of W x H texels at pitch CW x CH (one texel gutter round each), COLS across; edge sheets",
        "-- hold strips of EDGE.W x EDGE.H with the fill edge at column EDGE.AX: LOOP frames, then the UP skill up frames, then the",
        "-- GOLD burst frames. profs[id] names a profession's two sheets, its accent colours, the maxed brightness lift, the skill",
        "-- line ids and the lower case name fragments the profession window can be matched by.",
        "",
        "local _, FS = ...",
        "",
        "FS.ProfessionBarArt = {",
        "    W = %d, H = %d, CW = %d, CH = %d, COLS = %d, SHEET_W = %d, SHEET_H = %d, FRAMES = %d, FPS = 8," % (
            W, H, SCENE_CELL[0], SCENE_CELL[1], SCENE_COLS, SCENE_SHEET[0], SCENE_SHEET[1], NF),
        "    EDGE = { W = %d, H = %d, AX = %d, CW = %d, CH = %d, COLS = %d, SHEET_W = %d, SHEET_H = %d, LOOP = %d, UP = %d, UPN = %d, GOLD = %d, GOLDN = %d }," % (
            edges.EW, edges.EH, edges.AX, EDGE_CELL[0], EDGE_CELL[1], EDGE_COLS, EDGE_SHEET[0], EDGE_SHEET[1], 0, EDGE_UP,
            EDGE_UPN, EDGE_GOLD, EDGE_GOLDN),
        '    SNAP = { SHEET_H = %d }, SPLASH = { W = %d, H = %d, BASE = %d, CW = %d, CH = %d, COLS = %d, SHEET_W = %d, SHEET_H = %d },' % (
            SNAP_SHEET[1], edges.SW, edges.SH, edges.SB, SPLASH_CELL[0], SPLASH_CELL[1], EDGE_COLS, SPLASH_SHEET[0], SPLASH_SHEET[1]),
        '    glints = "%s/glints", band = { file = "%s/band", w = 32, h = 32, cx = 16, bw = 24 }, ripple = { file = "%s/ripple", w = 32, h = 32, cx = 16 },' % (SUBDIR, SUBDIR, SUBDIR),
        '    seam = { file = "%s/seam", w = 512, h = 32, sw = %d, sh = 18 },' % (SUBDIR, W),
        "    profs = {",
    ]
    for pid, key, name, ids, frags, gain in PROFS:
        sc = scenes.BUILD[name]()
        ids_t = ", ".join(str(i) for i in ids)
        frag_t = ", ".join('"%s"' % f for f in frags)
        lines.append(
            '        %s = { scene = "%s/%s_scene", edge = "%s/%s_edge", acc = %s, accL = %s, gain = %.2f,%s ids = { %s }, names = { %s } },' % (
                pid, SUBDIR, pid, SUBDIR, pid, lua_color(sc["acc"]), lua_color(sc["accL"]), gain,
                " seam = true," if pid == "mining" else (
                    ' snap = "%s/engineering_snap", splash = "%s/engineering_splash",' % (SUBDIR, SUBDIR) if pid == "engineering" else ""),
                ids_t, frag_t))
    lines += ["    },", "}", ""]
    return "\n".join(lines)


def outputs(workers=None):
    """{relative file name: bytes} of everything the bake writes (TGA files as full file bytes)."""
    import struct

    def tga(w, h, rgba):
        out = bytearray(struct.pack("<BBBHHBHHHHBB", 0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 0x28))
        bgra = bytearray(len(rgba))
        bgra[0::4], bgra[1::4], bgra[2::4], bgra[3::4] = rgba[2::4], rgba[1::4], rgba[0::4], rgba[3::4]
        return bytes(out + bgra)
    files = {}
    jobs = [(p[0], p[1], p[2]) for p in PROFS]
    with multiprocessing.Pool(workers) as pool:
        for pid, scene, edge, extras in pool.imap_unordered(bake_prof, jobs):
            files["%s/%s_scene.tga" % (SUBDIR, pid)] = tga(*SCENE_SHEET, scene)
            files["%s/%s_edge.tga" % (SUBDIR, pid)] = tga(*EDGE_SHEET, edge)
            for name, (size, data) in extras.items():
                files["%s/%s.tga" % (SUBDIR, name)] = tga(*size, data)
    files["%s/glints.tga" % SUBDIR] = tga(*SCENE_SHEET, glints_sheet())
    files["%s/band.tga" % SUBDIR] = tga(32, 32, band_sheet())
    files["%s/ripple.tga" % SUBDIR] = tga(*RIPPLE, ripple_sheet())
    files["%s/seam.tga" % SUBDIR] = tga(512, 32, seam_sheet())
    return files


def out_dir(arg):
    if arg:
        return Path(arg)
    env = os.environ.get("FS_ASSET_OUTPUT_DIR")
    return Path(env) if env else TEXTURES


def cmd_write(a):
    out = out_dir(a.out)
    (out / SUBDIR).mkdir(parents=True, exist_ok=True)
    for name, data in sorted(outputs().items()):
        (out / name).write_bytes(data)
        print("wrote", out / name, len(data))
    manifest = MANIFEST if out == TEXTURES else out / "ProfessionBarArt.lua"
    manifest.write_text(manifest_text(), encoding="utf-8")
    print("wrote", manifest)


def tga_cell(path, f, cell, cols, w, h):
    data = Path(path).read_bytes()
    sheet_w = int.from_bytes(data[12:14], "little")
    ox, oy = cell_origin(f, cell, cols)
    out = bytearray()
    for y in range(h):
        row = 18 + ((oy + y) * sheet_w + ox) * 4
        seg = data[row:row + w * 4]
        for i in range(0, len(seg), 4):
            out += bytes((seg[i + 2], seg[i + 1], seg[i], seg[i + 3]))
    return bytes(out)


def cmd_check(a):
    bad = []
    if not MANIFEST.exists() or MANIFEST.read_text(encoding="utf-8") != manifest_text():
        bad.append("manifest ProfessionBarArt.lua")
    if a.full:
        for name, data in sorted(outputs().items()):
            p = TEXTURES / name
            if not p.exists() or p.read_bytes() != data:
                bad.append(name)
    else:
        for pid, key, name, *_ in PROFS:
            sc = scenes.BUILD[name]()
            scene_p, edge_p = TEXTURES / SUBDIR / (pid + "_scene.tga"), TEXTURES / SUBDIR / (pid + "_edge.tga")
            if not scene_p.exists() or not edge_p.exists():
                bad.append(pid + " sheets missing")
                continue
            for f in (0, 13):
                want = scene_cell_bytes(name, f)
                if tga_cell(scene_p, f, SCENE_CELL, SCENE_COLS, W, H) != want:
                    bad.append("%s scene frame %d" % (pid, f))
            for idx, im in ((5, edges.edge_frame(key, sc["acc"], sc["accL"], 5)), (EDGE_UP + 2, edges.burst_frame(key, sc["acc"], 2)),
                            (EDGE_GOLD + 1, edges.burst_frame(key, sc["acc"], 1, gold=True))):
                sh = Sheet(edges.EW, edges.EH)
                sh.put(im, 0, 0)
                got = tga_cell(edge_p, idx, EDGE_CELL, EDGE_COLS, edges.EW, edges.EH)
                if got != bytes(sh.buf):
                    bad.append("%s edge frame %d" % (pid, idx))
    if not a.full:
        p = TEXTURES / SUBDIR / "engineering_splash.tga"
        sh = Sheet(edges.SW, edges.SH)
        sh.put(edges.splash_frame(5), 0, 0)
        if not p.exists() or tga_cell(p, 5, SPLASH_CELL, EDGE_COLS, edges.SW, edges.SH) != bytes(sh.buf):
            bad.append("engineering_splash")
        p = TEXTURES / SUBDIR / "engineering_snap.tga"
        if not p.exists() or tga_cell(p, NF + 13, SCENE_CELL, SCENE_COLS, W, H) != scene_cell_bytes_snap("engineering", 13, 2):
            bad.append("engineering_snap")
    if bad:
        print("profession bar art is stale:", ", ".join(bad))
        sys.exit(1)
    print("profession bar art is current")


def compose(pid, f, fx, maxed, scale=1):
    """A preview of the bar at fill width fx (low res px): track, fill, maxed lift and glints, edge strip, frame. Returns
    (w, h, rgb bytes) of the 443 x 20 bar scaled by `scale`."""
    prow = next(p for p in PROFS if p[0] == pid)
    key, name, gain = prow[1], prow[2], prow[5]
    sc = scenes.BUILD[name]()
    scene = scenes.render(sc, f)
    ink = lib.INK
    px = [[ink for _ in range(W)] for _ in range(H)]
    for y in range(H):
        for x in range(W):
            c = scene[y * W + x]
            if x < fx:
                if maxed:
                    c = (c[0] * (1 + gain) + 3 * gain * 4, c[1] * (1 + gain) + 3 * gain * 4, c[2] * (1 + gain) + 3 * gain * 4)
                if y == 0:
                    c = lib.mix(c, lib.WHITE, 0.14)
                px[y][x] = c
            else:
                px[y][x] = lib.mix(ink, c, 0.14)
    if not maxed and fx > 0:
        im = edges.edge_frame(key, sc["acc"], sc["accL"], f)
        for y in range(H):
            for x in range(edges.EW):
                p = im.d[y * edges.EW + x]
                tx = fx - edges.AX + x
                if p[3] > 0 and 0 <= tx < W:
                    px[y][tx] = lib.mix(px[y][tx], (p[0], p[1], p[2]), p[3] / 255)
    gl = Img(W, H)
    if maxed:
        T = f / NF
        for i in range(9):
            ph = hash_(i + 300)
            gx, gy = fl(hash_(i + 310) * W), 1 + fl(hash_(i + 320) * 14)
            a = frac(T * 2 - ph)
            if a < 0.25:
                px[gy][gx] = lib.WHITE
                if a > 0.08:
                    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        if 0 <= gx + dx < W and 0 <= gy + dy < H:
                            px[gy + dy][gx + dx] = lib.GOLD
    frame = lib.GOLD if maxed else lib.VIOLET
    full = [[frame for _ in range(W + 2)] for _ in range(H + 2)]
    for y in range(H):
        for x in range(W):
            full[y + 1][x + 1] = px[y][x]
    out = bytearray()
    for row in full:
        line = bytearray()
        for c in row:
            line += bytes((q8(c[0]), q8(c[1]), q8(c[2]))) * scale
        out += bytes(line) * scale
    return (W + 2) * scale, (H + 2) * scale, bytes(out)


def cmd_preview(a):
    from PIL import Image
    f = int(a.frames.split(",")[0])
    states = [(1, 75, False), (40, 75, False), (75, 75, True)]
    ims = []
    for p in PROFS:
        for skill, mx, maxed in states:
            w, h, rgb = compose(p[0], f, IN_FX(skill, mx), maxed, a.scale)
            ims.append(Image.frombytes("RGB", (w, h), rgb))
    cw, ch = ims[0].size
    sheet = Image.new("RGB", (cw + 8, (ch + 3) * len(ims) + 5), (13, 6, 32))
    for i, im in enumerate(ims):
        sheet.paste(im, (4, 4 + i * (ch + 3)))
    sheet.save(a.out)
    print("wrote", a.out)


def IN_FX(skill, mx):
    return 0 if skill <= 0 else W if skill >= mx else max(3, fl(W * skill / mx))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write")
    w.add_argument("--out")
    c = sub.add_parser("check")
    c.add_argument("--full", action="store_true")
    p = sub.add_parser("preview")
    p.add_argument("out")
    p.add_argument("scale", nargs="?", type=int, default=2)
    p.add_argument("frames", nargs="?", default="6")
    a = ap.parse_args()
    {"write": cmd_write, "check": cmd_check, "preview": cmd_preview}[a.cmd](a)


if __name__ == "__main__":
    main()
