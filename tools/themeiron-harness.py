#!/usr/bin/env python3
"""Checks for the iron themes' (Viking, Runestone) chat window and nameplate chrome.

Runs the real Theme.lua, ThemeTokens.lua, ThemeChromeData.lua, ThemeMaterials.lua and the real chat files (Modules/Chat/*)
headless against a RECORDING stub of the client (tools/themeiron_support.py: every texture keeps its file, anchors, size, tint
and slice margins; NOT the client), and composites the recorded regions with the real baked TGAs (the themematerials harness'
compositor, one texel a pixel). Pins:

  * EVERY OTHER THEME IS UNTOUCHED: the chat scene of Synthwave, Shades, Ice, Fire and Minimalist (cut and square) and the
    nameplate chrome of the same hash to what they drew before the iron work (every texture, anchor, size, tint, margin)
  * THE CHAT TABS: the user count chip and the two tabs, the title row, the rules and the prompt sit INSIDE the plate's inner
    frame line (4 physical pixels in, at 0.78, 1 and 1.2 pixels a unit), wear the plate's own line colours (idle edge, lit
    edge) and no Synthwave tab art; the prompt and the friends glyph start where the message text does; the minimised bar
    fits inside the plate
  * THE CHAT CORNERS: the inner frame line and its corners are nine-sliced pieces over the plate rect (margins 10 and 12), the
    outer stroke is sliced one texel wider (7) so no stair riser sits in the stretched band, and the baked art is crisp,
    mirrored, has a corner piece that is the frame's own pixels and nothing in a stretched band that is not uniform
  * THE NAMEPLATE CORNERS: an iron plate wears the one pixel step (chamfer 2) so the bar's square fill never pokes out past
    the stroke, and the corner erase and the mid-plate bite (opaque track colour, shaped for the Synthwave cut) are not built:
    nothing is drawn outside the stroke at any corner, the plate is not holed, no track coloured pixel sits in the fill
  * a preview PNG of the chat and of the nameplates per theme (debug/lanes-2026-11-27/) for a person to read

    python3 tools/themeiron-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"
THEMES_DIR = ADDON / "Media/Textures/themes"
PREVIEW_DIR = ROOT / "debug" / "lanes-2026-11-27"


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


S = _load("themeiron_support", "themeiron_support.py")
TM = S.TM
TT = S.TT

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


IRON = ("viking", "runestone")
EPS = 1e-6

# What each other theme's chat and nameplate chrome drew before the iron work (themeiron_support.scene_sha of the recorded
# scene: every shown region in draw order, with its file, colour, tint, anchors, size, margins and text).
CHAT_PINS = {
    "synth": "46d61ab143ea97b2a4b59f30563a0062a1c32e0efb5f97276174041e4ac49fb4",
    "shades": "a9accd2110ad3ceb90684cce9cd4fa1503f8a8175af25b92fbc6f2e87879d2c2",
    "ice": "d65f67864eea35569292dcece9ff2cec8e5367ebe4c07e5b40f7c5c4ae0fad44",
    "fire": "83f4d787b3a0014c7bd033b488df3b8e910a8f83b1212e4a460accf8634d9929",
    "mini": "086d812d8f254c52c5d3bea1731cb27aa74e9b989b008602e451f391ec567c01",
    "minisq": "0cffecc07dfb4353596663f9783b39e47f769fb76b0b8f276b3d1bcae4813d07",
}
PLATE_PINS = {
    "synth-grown": "673d26f25b235690b66fd3cea3ed87be240bbca2dedce0ee3ce85991b79af90b",
    "synth-flat": "36503fcb143fb8346871007d672829c2488cece7c450c74514b9c606377c8e44",
    "shades-grown": "8f825d44ee98c31af614fd8afab214d641beb4250a377e8f576a975044d213bb",
    "shades-flat": "77a4a4a741533cdc5942fd1842a00ae1d00f26b7104e0d315725d158c808ec22",
    "ice-grown": "f3b0a19479bd1e5708a30fa78e123999ce5e4e01b2f05c4d97c526f9398c7664",
    "ice-flat": "202275b7061ab166d22cdfa96587264d5755f531301092a193e86152d8c31f89",
    "fire-grown": "9947db17d8005ef4b88bac53dd6a4a1e88920577620531e003ca0aa85eba61bf",
    "fire-flat": "9f54854094b553ea9f865e9acd0a077490e0aa86e53db7ff7959d9e254a73096",
    "mini-grown": "acd6f757f1184bddb4ecce69ed206e9901c2d739e05357a239d496832f731288",
    "mini-flat": "0ff0f38323a77fca6a9e4a361b900b8dd83d67f1fe2c74dd01b65504fbc0fe42",
    "minisq-grown": "74846b60e648c0ec00122170ba084d7c82601e8d2f6a555179c9eff44893a3f1",
    "minisq-flat": "5554f71c77607055743675b0b3f20aed3e972c89870a43ea2eead5e17f3e9358",
}
OTHER_PICKS = {"synth": ("synth", None), "shades": ("shades", None), "ice": ("ice", None), "fire": ("fire", None),
               "mini": ("mini", None), "minisq": ("mini", {"square": True})}


# ---- helpers ------------------------------------------------------------------------------------------------------------------

def name_of(entry) -> str:
    f = entry.get("file")
    return Path(f.replace("\\", "/")).name if isinstance(f, str) else ""


def chat(pick: str, ppu: float | None = None, minimised: bool = False, toggles: dict | None = None):
    """The chat built under `pick`, with the pixels a unit is worth (the client's own answer) set to `ppu` when given."""
    lua = S.chat_world(pick, toggles)
    if ppu is not None:
        lua.execute("FS.FrameHelpers = { PixelsPerUnit = function() return %r end }" % ppu)
    S.build_chat(lua, S.CHAT_RECT)
    if minimised:
        lua.execute("Chat.windowState = 'min' Chat.ApplyDockState()")
    return lua, S.dump(lua, "FS.chatTerminal")


def plate_rect(entries) -> tuple:
    """The plate's own rect (left, top, width, height): that of its outer stroke."""
    stroke = next(e for e in entries if e["shown"] and name_of(e).startswith("slice_cut2_border"))
    return stroke["l"], stroke["t"], stroke["w"], stroke["h"]


def chrome_of(entries) -> list:
    """Everything the chat draws on the plate that is not the plate's own art: the title row, the tab strip, the prompt."""
    stroke = next(e for e in entries if e["shown"] and name_of(e).startswith("slice_cut2_border"))
    return [e for e in entries if e["shown"] and e["depth"] != stroke["depth"]]


def token(lua, name: str) -> list:
    return [float(lua.eval(f"Theme.{name}[{i}]")) for i in (1, 2, 3)]


def rgb_eq(a, b, tol: float = 1e-4) -> bool:
    return a is not None and all(abs(x - y) <= tol for x, y in zip(a[:3], b[:3]))


def tint(entry):
    """The colour a flat texture is drawn in: its colour times its vertex colour (a white texture tinted by a vertex colour is
    the chat's tab edge)."""
    c = entry["color"] or [1, 1, 1, 1]
    v = entry["vc"] or [1, 1, 1, 1]
    return [c[0] * v[0], c[1] * v[1], c[2] * v[2], c[3] * v[3]]


# ---- checks: every other theme is untouched ---------------------------------------------------------------------------------


@check
def other_themes_draw_the_chat_they_drew_before():
    for name, (pick, toggles) in OTHER_PICKS.items():
        lua = S.chat_world(pick, toggles)
        S.build_chat(lua, S.CHAT_RECT)
        got = S.scene_sha(S.dump(lua, "FS.chatTerminal"))
        assert got == CHAT_PINS[name], f"{name}: the chat scene moved ({got})"


@check
def other_themes_draw_the_nameplate_corners_they_drew_before():
    for name, (pick, toggles) in OTHER_PICKS.items():
        for grown in (True, False):
            lua = S.plate_world(pick, grown, toggles)
            key = f"{name}-{'grown' if grown else 'flat'}"
            got = S.scene_sha(S.dump(lua, "__plateRoot"))
            assert got == PLATE_PINS[key], f"{key}: the plate scene moved ({got})"


@check
def the_scene_is_deterministic():
    lua = S.chat_world("viking")
    S.build_chat(lua, S.CHAT_RECT)
    a = S.scene_sha(S.dump(lua, "FS.chatTerminal"))
    lua = S.chat_world("viking")
    S.build_chat(lua, S.CHAT_RECT)
    assert a == S.scene_sha(S.dump(lua, "FS.chatTerminal"))


# ---- checks: the chat tabs, title row and prompt -------------------------------------------------------------------------


@check
def the_iron_inset_is_four_physical_pixels_at_any_scale():
    for pick in IRON:
        lua = S.chat_world(pick)
        for ppu in (0.78, 1.0, 1.2, 2.0):
            lua.execute("FS.FrameHelpers = { PixelsPerUnit = function() return %r end }" % ppu)
            got = float(lua.eval("FS.ThemeMaterials.IronInset(UIParent)"))
            assert abs(got * ppu - 4.0) < 1e-9, (pick, ppu, got)
            assert abs(float(lua.eval("FS.Chat.ChromeInset(UIParent)")) * ppu - 4.0) < 1e-9, (pick, ppu)
        lua.execute("FS.FrameHelpers = nil")
        assert float(lua.eval("FS.ThemeMaterials.IronInset(UIParent)")) == 4.0, "no pixel answer: a unit is a pixel"
        lua.execute("FS.FrameHelpers = { PixelsPerUnit = function() return 0 end }")
        assert float(lua.eval("FS.ThemeMaterials.IronInset(UIParent)")) == 4.0, "a bad answer is a unit a pixel"
    for name, (pick, toggles) in OTHER_PICKS.items():
        lua = S.chat_world(pick, toggles)
        lua.execute("FS.FrameHelpers = { PixelsPerUnit = function() return 0.78 end }")
        assert float(lua.eval("FS.Chat.ChromeInset(UIParent)")) == 1.0, f"{name} keeps its 1 unit inset"
        assert not lua.eval("FS.Chat.IsIron()"), name


@check
def the_iron_title_row_tab_strip_and_prompt_sit_inside_the_frame_line():
    for pick in IRON:
        for ppu in (0.78, 1.0, 1.2):
            lua, entries = chat(pick, ppu)
            pl, pt, pw, ph = plate_rect(entries)
            inset = 4.0 / ppu
            chrome = chrome_of(entries)
            assert any(e["kind"] == "FontString" and e["text"] == "general" for e in chrome), "the tab strip is built"
            assert any(e["kind"] == "FontString" and e["text"] == ">" for e in chrome), "the prompt is built"
            for e in chrome:
                what = (pick, ppu, e["kind"], name_of(e) or e["text"] or e["color"])
                assert e["l"] >= pl + inset - EPS, (what, "left of the frame line", e["l"], pl + inset)
                assert e["l"] + e["w"] <= pl + pw - inset + EPS, (what, "right of the frame line")
                assert e["t"] >= pt + inset - EPS, (what, "above the frame line", e["t"], pt + inset)
                assert e["t"] + e["h"] <= pt + ph - inset + EPS, (what, "below the frame line")


@check
def the_iron_prompt_and_friends_glyph_start_where_the_message_text_does():
    for pick in IRON:
        lua, entries = chat(pick)
        pl, pt, pw, ph = plate_rect(entries)
        pad = float(lua.eval("FS.Chat.PAD_X"))
        carets = [e for e in entries if e["shown"] and e["kind"] == "FontString" and e["text"] == ">"]
        assert carets, "a prompt"
        for c in carets:
            assert abs(c["l"] - (pl + pad)) < EPS, (pick, "the prompt starts at the text edge", c["l"], pl + pad)
        glyph = next(e for e in entries if e["shown"] and name_of(e) == "icon_social.tga")
        assert abs(glyph["l"] - (pl + pad)) < EPS, (pick, "the friends glyph starts at the text edge", glyph["l"], pl + pad)
        text = float(lua.eval("ChatFrame1.rect.l"))
        assert abs(text - (pl + pad)) < EPS, "the message text starts PAD_X in"


@check
def the_iron_tab_cells_wear_the_plates_line_colours_and_no_synthwave_art():
    for pick in IRON:
        lua, entries = chat(pick)
        line, edge = token(lua, "COLOR_BORDER"), token(lua, "COLOR_BAR_BORDER")
        chrome = chrome_of(entries)
        files = {name_of(e) for e in chrome if name_of(e)}
        assert files <= {"icon_minimize.tga", "icon_maximize.tga", "icon_social.tga"}, (pick, "tab art that is not the plate's", files)
        # the 1 px lines of the strip: flat white textures tinted to the line colours
        lines = [e for e in chrome if not e["file"] and not e["kind"] == "FontString" and min(e["w"], e["h"]) == 1]
        assert lines, "the strip draws its lines"
        for e in lines:
            c = tint(e)
            assert rgb_eq(c, line) or rgb_eq(c, edge), (pick, "a line that is neither the plate's lit nor idle edge", c)
        lit = [e for e in lines if rgb_eq(tint(e), line)]
        idle = [e for e in lines if rgb_eq(tint(e), edge)]
        assert len(lit) == 4, (pick, "the lit tab is boxed by four edges", len(lit))
        assert all(abs(tint(e)[3] - 1.0) < EPS for e in lit), "the lit edge is the stroke's alpha"
        assert all(abs(tint(e)[3] - float(lua.eval("FS.Chat.IRON_LINE_ALPHA"))) < EPS for e in idle), "the idle edge wears the frame line's alpha"
        assert len(idle) >= 6, (pick, "the idle cell, the strip rule and the title rule", len(idle))
        # the lit cell has a faint lift in the line colour and no other flat fill is drawn behind a label
        for e in chrome:
            if e["kind"] == "Texture" and not e["file"] and min(e["w"], e["h"]) > 1:
                assert tint(e)[3] <= 0.15, (pick, "a tab body is a faint tint at most", tint(e))
        # the text: the lit tab wears the accent, the idle one the muted ink
        accent, muted = token(lua, "COLOR_MENU_TEXT"), token(lua, "COLOR_MUTED")
        inks = {e["text"]: e["tcolor"] for e in chrome if e["kind"] == "FontString" and e["text"] in ("general", "combat log")}
        assert rgb_eq(inks["general"], accent) and rgb_eq(inks["combat log"], muted), (pick, inks)


@check
def the_iron_minimised_bar_fits_inside_the_plate():
    for pick in IRON:
        for ppu in (0.78, 1.0, 1.2):
            lua, entries = chat(pick, ppu, minimised=True)
            pl, pt, pw, ph = plate_rect(entries)
            inset = 4.0 / ppu
            chrome = [e for e in chrome_of(entries) if not (e["kind"] == "FontString" and e["text"] == ">")]
            assert chrome, "the title row is drawn minimised"
            assert not any(e["kind"] == "FontString" and e["text"] == "general" for e in chrome), "no tab strip minimised"
            for e in chrome:
                assert e["l"] >= pl + inset - EPS and e["l"] + e["w"] <= pl + pw - inset + EPS, (pick, ppu, "across", name_of(e))
                assert e["t"] >= pt + inset - EPS and e["t"] + e["h"] <= pt + ph - inset + EPS, (pick, ppu, "down", name_of(e), e["t"], pt + inset, e["t"] + e["h"], pt + ph - inset)


# ---- checks: the chat corners --------------------------------------------------------------------------------------------------


@check
def the_iron_chat_plate_wears_the_sliced_frame_and_corners_and_no_glow():
    for pick in IRON:
        lua, entries = chat(pick)
        pl, pt, pw, ph = plate_rect(entries)
        shown = [e for e in entries if e["shown"]]
        for name, margin in (("m_frame2.tga", 10), ("m_corner.tga", 12), ("m_corner_hi.tga", 12)):
            piece = [e for e in shown if name_of(e) == name]
            assert len(piece) == 1, (pick, name)
            p = piece[0]
            assert (p["l"], p["t"], p["w"], p["h"]) == (pl, pt, pw, ph), (pick, name, "covers the plate")
            assert p["slice"] and all(round(m) == margin for m in p["slice"][:4]), (pick, name, p["slice"])
        stroke = next(e for e in shown if name_of(e).startswith("slice_cut2_border"))
        assert all(round(m) == 7 for m in stroke["slice"][:4]), (pick, "the stroke is sliced one texel wider", stroke["slice"])
        assert not any(name_of(e) == "m_bracket.tga" for e in shown), "no fixed sprite at a corner"
        for e in shown:
            if name_of(e).startswith("slice_cut2_glow"):
                assert (e["vc"] or [1, 1, 1, 0])[3] == 0, (pick, "the plate throws no glow")
    for name, (other, toggles) in OTHER_PICKS.items():
        lua = S.chat_world(other, toggles)
        S.build_chat(lua, S.CHAT_RECT)
        stroke = next(e for e in S.dump(lua, "FS.chatTerminal") if e["shown"] and name_of(e).startswith("slice_cut2_border"))
        assert all(round(m) == 6 for m in stroke["slice"][:4]), (name, "keeps its own margin", stroke["slice"])


def tga(path: Path):
    from PIL import Image
    return Image.open(path).convert("RGBA")


def alpha_grid(img) -> list:
    px = img.load()
    w, h = img.size
    return [[px[x, y][3] for x in range(w)] for y in range(h)]


@check
def the_baked_frame_and_corner_art_is_crisp_mirrored_and_one_set_of_pixels():
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("      (Pillow missing: no art checks)")
        return
    for pick in IRON:
        d = THEMES_DIR / pick
        frame, corner, hi = (alpha_grid(tga(d / f"{n}.tga")) for n in ("m_frame2", "m_corner", "m_corner_hi"))
        for name, grid in (("m_frame2", frame), ("m_corner", corner), ("m_corner_hi", hi)):
            assert {v for row in grid for v in row} <= {0, 255}, (pick, name, "a soft edge")
            assert grid == [row[::-1] for row in grid], (pick, name, "mirrors left to right")
            assert grid == grid[::-1], (pick, name, "mirrors top to bottom")
        # the corner piece is the frame's own pixels, kept inside the four 12 px corner cells
        m = 12
        for y in range(32):
            for x in range(32):
                if corner[y][x]:
                    assert frame[y][x], (pick, "a corner pixel that is not on the frame line", x, y)
                    assert (x < m or x >= 32 - m) and (y < m or y >= 32 - m), (pick, "a corner pixel outside the corner cells", x, y)
                if hi[y][x]:
                    assert corner[y][x], (pick, "a lit pixel that is not a corner pixel", x, y)
        assert sum(map(sum, corner)) > 0 and sum(map(sum, hi)) > 0


def band_problems(grid: list, margin: int, name: str) -> list:
    """What is wrong with a nine slice of `margin` texels: a stretched band must be one value along its stretch (a feature in
    it smears over the whole edge), and the stretched middle must be one value."""
    size = len(grid)
    inner = range(margin, size - margin)
    bad = []
    for y in range(size):
        row = {grid[y][x] for x in inner}
        if (y < margin or y >= size - margin) and len(row) > 1:
            bad.append(f"{name}: row {y} is not uniform across the stretched top or bottom band")
    for x in range(size):
        col = {grid[y][x] for y in inner}
        if (x < margin or x >= size - margin) and len(col) > 1:
            bad.append(f"{name}: column {x} is not uniform down the stretched left or right band")
    middle = {grid[y][x] for y in inner for x in inner}
    if len(middle) > 1:
        bad.append(f"{name}: the stretched middle is not one value")
    return bad


@check
def nothing_in_a_stretched_band_of_the_iron_art_smears():
    try:
        import PIL  # noqa: F401
    except ImportError:
        return
    problems = []
    for pick in IRON:
        d = THEMES_DIR / pick
        for name, margin in (("m_frame2", 10), ("m_corner", 12), ("m_corner_hi", 12), ("slice_cut2_border_c6", 7),
                             ("slice_cut2_border_c2", 3), ("slice_cut2_fill_c2", 2)):
            problems += band_problems(alpha_grid(tga(d / f"{name}.tga")), margin, f"{pick}/{name}")
    assert not problems, "\n      ".join(problems[:8])


# ---- checks: the nameplate corners ---------------------------------------------------------------------------------------------


def stroke_mask(entries, box: tuple, size: tuple):
    """Alpha of the plate's stroke alone, on a canvas of `size` with `box` = (left, top) the unit that lands on pixel 2."""
    from PIL import Image
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    stroke = [e for e in entries if e["shown"] and name_of(e).startswith("slice_cut2_border")]
    TM.draw_entries(canvas, stroke, 2 - box[0], 2 - box[1], 1)
    return canvas.getchannel("A").load()


def composite(entries, box: tuple, size: tuple):
    """The plate's recorded layout over nothing (no terrain, so a pixel nobody drew is transparent). A region drawn at no alpha
    (the iron plate's glow) is left out: the ADD path of the compositor reads the canvas as opaque."""
    from PIL import Image
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    seen = []
    for e in entries:
        vc = e["vc"] or [1, 1, 1, 1]
        if e["shown"] and vc[3] * (e["alpha"] if e["alpha"] is not None else 1) > 0:
            seen.append(e)
    TM.draw_entries(canvas, seen, 2 - box[0], 2 - box[1], 1)
    return canvas


def outside_of(mask, size: tuple) -> set:
    """The pixels the stroke fences off from the edge of the canvas (a 4 neighbour flood from the edge that stops at the stroke)."""
    w, h = size
    todo = [(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)]
    seen = set()
    while todo:
        x, y = todo.pop()
        if (x, y) in seen or not (0 <= x < w and 0 <= y < h) or mask[x, y] > 0:
            continue
        seen.add((x, y))
        todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return seen


@check
def an_iron_plate_draws_nothing_outside_its_stroke_and_has_no_hole_inside_it():
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("      (Pillow missing: no pixel checks)")
        return
    for pick in IRON:
        for grown in (True, False):
            lua = S.plate_world(pick, grown)
            entries = S.dump(lua, "__plateRoot")
            root = TM.py(lua.eval("__rectOf(__plateRoot)"))
            l, t, w, h = root["l"], root["t"], root["w"], root["h"]
            assert l == int(l) and t == int(t), "the scene lays the plate on whole pixels"
            size = (int(w) + 4, int(h) + 4)
            mask = stroke_mask(entries, (l, t), size)
            canvas = composite(entries, (l, t), size)
            px = canvas.load()
            outside = outside_of(mask, size)
            where = (pick, "grown" if grown else "flat")
            for x, y in sorted(outside):
                assert px[x, y][3] == 0, (where, "a pixel outside the stroke is drawn", (x - 2, y - 2), px[x, y])
            for y in range(2, size[1] - 2):
                for x in range(2, size[0] - 2):
                    if (x, y) not in outside and mask[x, y] == 0:
                        assert px[x, y][3] > 0, (where, "a hole inside the stroke", (x - 2, y - 2))
            # the stroke is one pixel everywhere along the top edge: no stretched riser
            top = [mask[x, 2] for x in range(size[0] // 2 - 8, size[0] // 2 + 8)]
            assert all(v > 0 for v in top) and all(mask[x, 3] == 0 for x in range(size[0] // 2 - 8, size[0] // 2 + 8)), where


@check
def an_iron_plate_wears_the_one_pixel_step_and_builds_no_corner_erase_or_bite():
    track = None
    for pick in IRON:
        for grown in (True, False):
            lua = S.plate_world(pick, grown)
            entries = [e for e in S.dump(lua, "__plateRoot") if e["shown"]]
            track = token(lua, "COLOR_BAR_TRACK")
            names = {name_of(e) for e in entries}
            where = (pick, "grown" if grown else "flat")
            assert "slice_cut2_fill_c2.tga" in names and "slice_cut2_border_c2.tga" in names, (where, names)
            assert not any(n.startswith("slice_cut2_erase") or n.startswith("anti_cut") or n.startswith("fill_cut") for n in names), (where, names)
            assert not names & {"m_frame2.tga", "m_corner.tga", "m_corner_hi.tga", "m_bracket.tga"}, (where, "no frame line under the bars", names)
            fill = next(e for e in entries if name_of(e) == "slice_cut2_fill_c2.tga")
            border = next(e for e in entries if name_of(e) == "slice_cut2_border_c2.tga")
            assert all(round(m) == 2 for m in fill["slice"][:4]), (where, fill["slice"])
            assert all(round(m) == 3 for m in border["slice"][:4]), (where, border["slice"])
            for e in entries:
                if tint(e) and rgb_eq(tint(e), track, 1e-3) and e["kind"] == "Texture":
                    raise AssertionError((where, "a track coloured piece in the plate", name_of(e)))
    assert track


@check
def the_nameplate_file_still_makes_the_calls_the_corner_scene_mirrors():
    text = (ADDON / "Modules/Nameplates/Nameplates.lua").read_text(encoding="utf-8")
    for needle in (
        "FS.Theme.AddPanelChrome(root, {",
        'bg = "plates"',
        "theme.AddCutFillErase(cornerMask, root, theme.COLOR_BAR_TRACK)",
        "pcall(theme.AddGatedCutCorner, cornerMask, bar, theme.COLOR_BAR_TRACK, radius)",
        "theme.AddFillCorners(cornerMask, bar, theme.COLOR_BAR_TRACK, radius)",
        'healthBar:SetPoint("TOPLEFT", root, "TOPLEFT", inset, -inset)',
        'powerBar:SetPoint("TOPLEFT", healthBar, "BOTTOMLEFT", 0, -POWER_BAR_GAP)',
        "AddRoundedFillMask(root, healthBar, fillHeight)",
        "AddRoundedFillMask(root, powerBar, math.max(1, S.mpH), true)",
        "RaisePlateStroke(root)",
        "PlateChamfer",
    ):
        assert needle in text, f"Nameplates.lua no longer has: {needle}"
    # the scene's plate constants are the file's
    assert "local PLATE_OUTER_PAD = 2" in text and "local POWER_BAR_GAP = 1" in text


# ---- checks: source rules ---------------------------------------------------------------------------------------------------------


@check
def no_dash_no_personal_name_and_neutral_client_text_in_the_changed_files():
    banned = [chr(0x2014), chr(0x2013)]
    files = [HERE / "themeiron-harness.py", HERE / "themeiron_support.py", HERE / "assets/generate_theme_materials.py",
             ADDON / "Core/ThemeMaterials.lua", ADDON / "Core/Theme.lua", ADDON / "Modules/Nameplates/Nameplates.lua"]
    files += sorted((ADDON / "Modules/Chat").glob("*.lua"))
    for path in files:
        text = path.read_text(encoding="utf-8")
        for b in banned:
            assert b not in text, f"a dash in {path.name}"
    for path in [ADDON / "Core/ThemeMaterials.lua"] + sorted((ADDON / "Modules/Chat").glob("*.lua")):
        low = path.read_text(encoding="utf-8").lower()
        for word in (r"bots?", r"automation", r"macros?", r"scripted"):
            for m in re.finditer(r"\b" + word + r"\b", low):
                line = low[low.rfind("\n", 0, m.start()) + 1:low.find("\n", m.end())]
                if "--" not in line.split(m.group(0))[0]:
                    raise AssertionError(f"client visible word {word} in {path.name}: {line.strip()}")


@check
def the_toc_stays_crlf():
    raw = TT.TOC.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n"), "the toc stays CRLF"


# ---- previews ------------------------------------------------------------------------------------------------------------------


@check
def a_preview_renders_for_the_chat_and_the_nameplate_of_each_iron_theme_and_synthwave():
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("      (Pillow missing: no previews)")
        return
    for pick in ("synth",) + IRON:
        S.render_chat(pick, PREVIEW_DIR / f"chat-{pick}-build.png")
        S.render_plate(pick, PREVIEW_DIR / f"plate-{pick}-build.png")
        for kind in ("chat", "plate"):
            path = PREVIEW_DIR / f"{kind}-{pick}-build.png"
            assert path.is_file() and path.stat().st_size > 2000, path


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, S.LuaError, FileNotFoundError, KeyError, IndexError, ValueError, StopIteration, TypeError) as err:
            import traceback

            text = str(err)[:700] if isinstance(err, AssertionError) else traceback.format_exc()[-1100:]
            print(f"FAIL  {fn.__name__}: {text}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
