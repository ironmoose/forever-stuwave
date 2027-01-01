#!/usr/bin/env python3
"""Checks for the bars pass: the iron themes' (Viking, Runestone) action keys, stance keys, Console corners and unit frame bars,
and the picked themes' glows and colours on the same surfaces.

Runs the real Theme / ThemeTokens / ThemeChromeData / ThemeMaterials files and the real bar and frame files headless against the
RECORDING stub of the client (tools/ironbars_support.py on tools/themeiron_support.py: every texture keeps its file, anchors,
size, tint and slice margins; NOT the client), with the bar files loaded the way the client loads them (every file, then the
theme is applied). Pins:

  * SYNTHWAVE IS UNTOUCHED: the action keys (at rest, and hovered with a spell queued), the stance keys and their rail, the
    Console, the class shoulder, the unit frame and a party row hash to what they drew before this pass
  * THE IRON KEYS: an action key and a stance key wear the small step plate (chamfer 2) in the iron line colour, with the
    stepped corner pieces (m_key_corner, lit m_key_corner_hi) over the icon corners; no other theme wears either
  * NO GLOW WHERE THE THEME HAS NONE: an iron or Minimalist key, stance rail and shoulder draw no glow at rest, on hover or
    queued; Shades takes a third of every glow it draws (the stance and group frame writes included); Ice and Fire keep theirs
  * THE IRON CONSOLE CORNERS: the tab's top right and the bottom left (the square ones) wear the frame line's own stair as ONE
    outer stroke, the straight lines start where it ends, the fill is cut to it; the tab's top line sits on the tab top
  * THE IRON UNIT FRAME: the health and power shells and bars sit clear of the frame line and the 6 pixel stair
  * NO SYNTHWAVE COLOUR LEFT IN A PICKED THEME: no saturated colour that Synthwave draws on these surfaces is drawn in
    another theme unless it is one of that theme's own tokens
  * the baked key corner art is crisp, mirrored and has nothing in a stretched band; the manifest lists it for the iron
    themes only; a preview PNG per theme (debug/iron-bars-2026-11-28/)

    python3 tools/ironbars-harness.py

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
PREVIEW_DIR = ROOT / "debug" / "iron-bars-2026-11-28"


def _load(name: str, file: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


B = _load("ironbars_support", "ironbars_support.py")
S = B.S
TI = _load("themeiron_harness", "themeiron-harness.py")   # stair_clear, tga, alpha_grid, band_problems, rgb_eq, tint

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


IRON = B.IRON
STAIR_IRON = ("viking", "runestone")   # the two that step their corners in a stair; Classic has its own (themeclassic-harness.py)
OTHERS = B.OTHERS
EPS = 1e-6
name_of = B.name_of

# What Synthwave drew before this pass (themeiron_support.scene_sha of each recorded scene: every shown region in draw order
# with its file, colour, tint, anchors, size, margins and text).
SYNTH_PINS = {
    "keys": "9fc7a454a26805e1268583586001484643aa2549c799b244621d4c0669eecdb4",
    "keys hovered and queued": "87fac6a80a484aec1edcb4257842c9f38fb4e8ade222bb1ae09ecb1d1c4d004e",
    "stance keys and rail": "8bb3a7d7408dd006a1ac0bc996ce17617eb6b819ea833aa3661732926d0362c5",
    "console": "f20e5756730a0a70d53920cc58ae2bcbf7c905d1d2297128a0acaf24ea81f9ad",
    "class shoulder": "89397ea61a81a0d4a4d103e558989c3528a648997edb1fb42daccc47a3c5deca",
    "unit frame": "b8e61c4f4cdb0d85e78e60458d0b35970d70bfb5d4a897b9bcc6970046e61039",
    "party row": "9a653e027bd43172928de4744cde0cb3455da14e914f3346c3ca700549acdfa9",
}

ACTION_KEYS = ((20, 20), (66, 20))
STANCE_KEYS = ((10, 20), (56, 20), (102, 20))
KEY = 36


def scenes(pick: str) -> dict:
    """Every scene of `pick`, by name: the recorded entries (and the Lua state for the ones a check reads)."""
    out = {}
    lua, out["keys"] = B.keys_scene(pick)
    out["keys lua"] = lua
    lua, out["keys hovered and queued"] = B.keys_scene(pick, hot=True)
    lua, out["stance keys and rail"] = B.stance_scene(pick)
    out["stance lua"] = lua
    lua, out["console"], out["class shoulder"] = B.console_scene(pick)
    out["console lua"] = lua
    lua, out["unit frame"], out["party row"], out["unit rect"], out["party rect"] = B.frames_scene(pick)
    out["frames lua"] = lua
    return out


_CACHE: dict = {}


def scenes_of(pick: str) -> dict:
    if pick not in _CACHE:
        _CACHE[pick] = scenes(pick)
    return _CACHE[pick]


def token(lua, name: str) -> list:
    return [float(lua.eval(f"FS.Theme.{name}[{i}]")) for i in (1, 2, 3)]


def shown(entries: list) -> list:
    return [e for e in entries if e["shown"]]


def at_rect(entries: list, l: float, t: float, size: float = KEY) -> list:
    return [e for e in shown(entries) if abs(e["l"] - l) < EPS and abs(e["t"] - t) < EPS and abs(e["w"] - size) < EPS
            and abs(e["h"] - size) < EPS]


GLOWY = ("glow_edge", "glow_corner", "slice_cut2_glow")   # a halo (the round 8 px glow of a Minimalist rivet is not one)


def glows(entries: list) -> list:
    """Alphas of the shown glow regions, in draw order of the scene."""
    return [e["vc"][3] for e in shown(entries) if "glow" in name_of(e) and not name_of(e).startswith("m_runes")]


# ---- Synthwave is untouched -------------------------------------------------------------------------------------------------


@check
def synthwave_draws_the_bars_and_frames_it_drew_before():
    sc = scenes_of("synth")
    for name, pin in SYNTH_PINS.items():
        got = S.scene_sha(sc[name])
        assert got == pin, f"synth {name}: the scene moved ({got})"


@check
def the_bar_scenes_are_deterministic():
    _, a = B.keys_scene("viking")
    _, b = B.keys_scene("viking")
    assert S.scene_sha(a) == S.scene_sha(b)
    _, a, _ = B.console_scene("runestone")
    _, b, _ = B.console_scene("runestone")
    assert S.scene_sha(a) == S.scene_sha(b)


# ---- the iron keys ----------------------------------------------------------------------------------------------------------


def key_checks(pick: str, scene: str, spots: tuple, lua_name: str) -> None:
    sc = scenes_of(pick)
    lua = sc[lua_name]
    border, text = token(lua, "COLOR_BORDER"), token(lua, "COLOR_MENU_TEXT")
    margin = float(lua.eval("FS.ThemeMaterials.KEY_CORNER_MARGIN"))
    for l, t in spots:
        mine = at_rect(sc[scene], l, t)
        names = {name_of(e) for e in mine}
        assert {"slice_cut2_button_c2.tga", "slice_cut2_outline_c2.tga", "m_key_corner.tga", "m_key_corner_hi.tga"} <= names, (
            pick, scene, (l, t), "the small plate, its ring and the corner pieces", sorted(names))
        assert all(n.endswith("_c2.tga") for n in names if n.startswith("slice_cut2_")), (pick, scene, sorted(names), "only the step 2 art")
        assert not [n for n in names if "glow" in n], (pick, scene, sorted(names), "no glow")
        plate = next(e for e in mine if name_of(e) == "slice_cut2_button_c2.tga")
        ring = next(e for e in mine if name_of(e) == "slice_cut2_outline_c2.tga")
        corner = next(e for e in mine if name_of(e) == "m_key_corner.tga")
        lit = next(e for e in mine if name_of(e) == "m_key_corner_hi.tga")
        assert [round(m) for m in plate["slice"][:4]] == [2, 2, 2, 2], (pick, plate["slice"])
        # the step 2 stair ends a column and a row past its step: the ring is sliced one texel wider (Theme.RingMargin)
        assert [round(m) for m in ring["slice"][:4]] == [3, 3, 3, 3], (pick, ring["slice"])
        for e in (corner, lit):
            assert [round(m) for m in e["slice"][:4]] == [round(margin)] * 4, (pick, name_of(e), e["slice"])
            assert e["layer"] == "OVERLAY", (pick, name_of(e), "over the icon")
        assert TI.rgb_eq(TI.tint(ring), border), (pick, scene, "the ring wears the iron line colour", TI.tint(ring))
        assert TI.rgb_eq(TI.tint(corner), border), (pick, scene, "the corner pieces wear the line colour", TI.tint(corner))
        assert TI.rgb_eq(TI.tint(lit), text), (pick, scene, "the lit corner pixels", TI.tint(lit))
        assert lit["sub"] > corner["sub"] > ring["sub"], (pick, scene, "the lit pixels over the corner over the ring")


@check
def an_iron_action_key_wears_the_small_plate_and_the_stepped_corners():
    for pick in STAIR_IRON:
        key_checks(pick, "keys", ACTION_KEYS, "keys lua")


@check
def an_iron_stance_key_wears_the_small_plate_and_the_stepped_corners():
    for pick in STAIR_IRON:
        key_checks(pick, "stance keys and rail", STANCE_KEYS, "stance lua")


@check
def an_iron_keys_state_washes_follow_the_small_plate():
    for pick in IRON:
        sc = scenes_of(pick)
        hot = shown(sc["keys hovered and queued"])
        washes = [e for e in hot if "fill" in name_of(e) and e["l"] < 62 and e["layer"] == "OVERLAY"]
        assert washes, (pick, "the queued wash shows when asked")
        assert all(name_of(e) == "slice_cut2_fill_c2.tga" and [round(m) for m in e["slice"][:4]] == [2, 2, 2, 2] for e in washes), (
            pick, [(name_of(e), e["slice"]) for e in washes])
        # the hover wash (the highlight texture) is the same step, not the 6 pixel one the plate no longer has
        assert not [e for e in hot if name_of(e) in ("slice_cut2_fill.tga", "slice_cut2_button.tga", "slice_cut2_outline.tga")
                    and abs(e["w"] - KEY) < EPS], (pick, "a large step shape on a key")


@check
def no_other_theme_wears_the_key_corner_art_or_the_small_key_plate():
    for pick in ("synth",) + OTHERS:
        sc = scenes_of(pick)
        for scene in ("keys", "keys hovered and queued", "stance keys and rail"):
            names = {name_of(e) for e in shown(sc[scene])}
            assert not [n for n in names if n.startswith("m_key_corner")], (pick, scene, "the iron key corners")
            assert not [n for n in names if n.endswith("_c2.tga")], (pick, scene, "the iron step 2 plate", sorted(names))


# ---- glow: where the theme has none, and a third of it in Shades -------------------------------------------------------------


@check
def an_iron_or_minimalist_key_draws_no_glow_at_rest_on_hover_or_queued():
    for pick in IRON + ("mini",):
        sc = scenes_of(pick)
        for scene in ("keys", "keys hovered and queued", "stance keys and rail"):
            bad = [(name_of(e), e["vc"]) for e in shown(sc[scene]) if "glow" in name_of(e)]
            assert not bad, (pick, scene, bad)


@check
def the_stance_rail_carries_no_halo_where_the_theme_has_no_glow_and_a_thin_one_in_shades():
    scale = float(scenes_of("shades")["stance lua"].eval("FS.Theme.fx.glowScale"))
    for pick in IRON + ("mini",):
        lua = scenes_of(pick)["stance lua"]
        assert lua.eval("FS.__x.SB_Rail().glow.shown") is False, (pick, "the carriage's halo is hidden")
        lua.execute("FS.__x.SB_Rail().glow:Show() FS.__x.SB_Rail().glow:SetAlpha(1)")
        assert lua.eval("FS.__x.SB_Rail().glow.shown") is False, (pick, "and a retint or a show cannot bring it back")
    synth = scenes_of("synth")["stance lua"]
    assert synth.eval("FS.__x.SB_Rail().glow.shown") is True
    assert abs(float(synth.eval("FS.__x.SB_Rail().glow.color[4]")) - 0.3) < EPS
    shades = scenes_of("shades")["stance lua"]
    assert abs(float(shades.eval("FS.__x.SB_Rail().glow.color[4]")) - 0.3 * scale) < EPS, "Shades thins the rail's halo"
    for pick in ("ice", "fire"):
        assert abs(float(scenes_of(pick)["stance lua"].eval("FS.__x.SB_Rail().glow.color[4]")) - 0.3) < EPS, pick


@check
def shades_takes_a_third_of_every_key_glow_and_ice_and_fire_keep_theirs():
    scale = float(scenes_of("shades")["stance lua"].eval("FS.Theme.fx.glowScale"))
    for scene in ("keys", "keys hovered and queued", "stance keys and rail"):
        base = glows(scenes_of("synth")[scene])
        assert base, (scene, "Synthwave draws its glows")
        got = glows(scenes_of("shades")[scene])
        assert len(got) == len(base) and all(abs(g - b * scale) < 1e-6 for g, b in zip(got, base)), (scene, base, got)
        for pick in ("ice", "fire"):
            kept = glows(scenes_of(pick)[scene])
            assert len(kept) == len(base) and all(abs(g - b) < 1e-6 for g, b in zip(kept, base)), (pick, scene, base, kept)


@check
def the_class_shoulder_draws_no_halo_where_the_theme_has_no_glow():
    for pick in IRON + ("mini",):
        sc = scenes_of(pick)
        assert not [name_of(e) for e in shown(sc["class shoulder"]) if name_of(e).startswith(GLOWY)], pick
        console_glow = [name_of(e) for e in shown(sc["console"]) if name_of(e).startswith(GLOWY)]
        assert not console_glow, (pick, console_glow)
    src = (ADDON / "Modules/ActionBars/ClassShoulder.lua").read_text(encoding="utf-8")
    assert "FS.Theme.MuteGlow(tex)" in src and "FS.Theme.GlowScaled" in src, "ClassShoulder.Build mutes the dock's halo and thins it"


# ---- the iron Console corners ------------------------------------------------------------------------------------------------


def flat(e) -> bool:
    return not name_of(e) and not e.get("text")


def overlap(a, b) -> bool:
    return a["l"] < b["l"] + b["w"] - EPS and a["l"] + a["w"] > b["l"] + EPS and a["t"] < b["t"] + b["h"] - EPS and a["t"] + a["h"] > b["t"] + EPS


@check
def the_iron_console_squares_wear_one_stair_stroke_with_the_lines_and_the_fill_cut_to_it():
    for pick in STAIR_IRON:
        sc = scenes_of(pick)
        con = shown(sc["console"])
        lua = sc["console lua"]
        n = float(lua.eval("FS.ThemeMaterials.BORDER_MARGIN"))
        cells = [e for e in con if name_of(e) == "slice_cut2_border_c6.tga" and abs(e["w"] - n) < EPS and abs(e["h"] - n) < EPS]
        assert len(cells) == 2, (pick, "one stair cell at the tab's top right and one at the bottom left", len(cells))
        tr, bl = sorted(cells, key=lambda e: -e["l"])
        border = token(lua, "COLOR_BORDER")
        for cell in cells:
            assert TI.rgb_eq(TI.tint(cell), border), (pick, "the stroke is the iron line colour", TI.tint(cell))
        lines = [e for e in con if e["layer"] == "BORDER" and flat(e)]
        right = max((e for e in lines if abs(e["w"] - 1) < EPS and e["h"] > 100), key=lambda e: e["l"])
        left = min((e for e in lines if abs(e["w"] - 1) < EPS and e["h"] > 100), key=lambda e: e["l"])
        fills = [e for e in con if e["layer"] == "BACKGROUND"]
        top = min(e["t"] for e in fills)
        foot = max(e["t"] + e["h"] for e in fills)
        assert abs(tr["l"] + n - (right["l"] + 1)) < EPS and abs(tr["t"] - top) < EPS, (pick, "the top right cell sits on the tab's corner", tr)
        assert abs(bl["l"] - left["l"]) < EPS and abs(bl["t"] + n - foot) < EPS, (pick, "the bottom left cell sits on the corner", bl)
        for cell in cells:
            assert not [e for e in lines if overlap(e, cell)], (pick, "a straight line runs through the stair stroke")
            assert not [e for e in fills if flat(e) and overlap(e, cell)], (pick, "a square fill piece sits under the stair cell")
            cut = [e for e in fills if name_of(e) == "slice_cut2_fill.tga" and abs(e["l"] - cell["l"]) < EPS and abs(e["t"] - cell["t"]) < EPS]
            assert cut, (pick, "the fill's own stair cell sits under the stroke")


@check
def only_the_iron_consoles_wear_the_stair_stroke_cells():
    for pick in ("synth",) + OTHERS:
        sc = scenes_of(pick)
        cells = [e for e in shown(sc["console"]) if name_of(e) == "slice_cut2_border_c6.tga" and abs(e["w"] - 7) < EPS and abs(e["h"] - 7) < EPS]
        assert not cells, (pick, len(cells))


@check
def the_tab_top_line_sits_on_the_tab_top():
    for pick in STAIR_IRON + ("mini",):
        con = shown(scenes_of(pick)["console"])
        lines = [e for e in con if e["layer"] == "BORDER" and flat(e) and abs(e["h"] - 1) < EPS and e["w"] > 100]
        assert lines, (pick, "a tab top line is drawn")
        top = min(e["t"] for e in con if e["layer"] == "BACKGROUND")
        line = min(lines, key=lambda e: e["t"])
        assert abs(line["t"] - top) < EPS, (pick, "the tab's top line is on the tab top, not above or inside it", line["t"], top)


# ---- the iron unit frame -----------------------------------------------------------------------------------------------------


@check
def an_iron_unit_frames_bars_sit_clear_of_the_frame_line_and_the_stair():
    for pick in IRON:
        for ppu in (1.0, 1.2):
            lua, _, _, ur, _ = B.frames_scene(pick, ppu=ppu)
            for name in ("UNIT.health.shell", "UNIT.power.shell", "UNIT.health", "UNIT.power", "UNIT.classIcon", "UNIT.levelBadge"):
                r = S.TM.py(lua.eval(f"__rectOf({name})"))
                ok, gaps = TI.stair_clear((r["l"], r["t"], r["w"], r["h"]), ur, ppu)
                assert ok, (pick, ppu, name, {k: round(v, 2) for k, v in gaps.items()})


# ---- no Synthwave colour left in a picked theme ------------------------------------------------------------------------------


def rgb_of(e) -> tuple:
    c = e.get("color") or [1, 1, 1, 1]
    v = e.get("vc") or [1, 1, 1, 1]
    return (round(c[0] * v[0], 2), round(c[1] * v[1], 2), round(c[2] * v[2], 2))


def palette(pick: str) -> set:
    colours = set()
    for scene in ("keys", "keys hovered and queued", "stance keys and rail", "console", "class shoulder", "unit frame", "party row"):
        for e in shown(scenes_of(pick)[scene]):
            colours.add(rgb_of(e))
    return colours


def own_tokens(lua) -> set:
    names = lua.eval("(function() local t = {} for k, v in pairs(FS.Theme) do if type(k) == 'string' and k:find('^COLOR_') "
                     "and type(v) == 'table' then t[#t+1] = k end end return t end)()")
    tokens = set()
    for name in names.values():
        rgb = [lua.eval(f"FS.Theme.{name}[{i}]") for i in (1, 2, 3)]
        if all(isinstance(x, (int, float)) for x in rgb):
            tokens.add(tuple(round(float(x), 2) for x in rgb))
    return tokens


@check
def no_picked_theme_draws_a_synthwave_colour_on_the_bars_and_frames():
    synth = palette("synth")
    for pick in IRON + OTHERS:
        tokens = own_tokens(scenes_of(pick)["frames lua"])
        leaked = {}
        for scene in ("keys", "keys hovered and queued", "stance keys and rail", "console", "class shoulder", "unit frame", "party row"):
            for e in shown(scenes_of(pick)[scene]):
                c = rgb_of(e)
                if c in synth and c not in tokens and max(c) - min(c) > 0.12:
                    leaked.setdefault(c, []).append((scene, name_of(e) or "flat", round(e["l"]), round(e["t"])))
        assert not leaked, (pick, {c: v[:3] for c, v in leaked.items()})


# ---- the baked key corner art ------------------------------------------------------------------------------------------------


@check
def the_key_corner_art_is_crisp_mirrored_and_smears_nothing():
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("      (Pillow missing: no art checks)")
        return
    margin = 8
    for pick in STAIR_IRON:
        d = THEMES_DIR / pick
        corner, hi = (TI.alpha_grid(TI.tga(d / f"{n}.tga")) for n in ("m_key_corner", "m_key_corner_hi"))
        for name, grid in (("m_key_corner", corner), ("m_key_corner_hi", hi)):
            assert len(grid) == 32 and len(grid[0]) == 32, (pick, name, "32 x 32")
            assert {v for row in grid for v in row} <= {0, 255}, (pick, name, "a soft edge")
            assert grid == [row[::-1] for row in grid], (pick, name, "mirrors left to right")
            assert grid == grid[::-1], (pick, name, "mirrors top to bottom")
            problems = TI.band_problems(grid, margin, f"{pick} {name}")
            assert not problems, problems
        for y in range(32):
            for x in range(32):
                if corner[y][x]:
                    assert (x < margin or x >= 32 - margin) and (y < margin or y >= 32 - margin), (pick, "a corner pixel outside the corner cells", x, y)
                if hi[y][x]:
                    assert corner[y][x], (pick, "a lit pixel that is not a corner pixel", x, y)
        assert sum(map(sum, corner)) > 0 and sum(map(sum, hi)) > 0


@check
def the_manifest_lists_the_key_corner_art_for_the_iron_themes_only():
    text = (ADDON / "Core/ThemeChromeData.lua").read_text(encoding="utf-8")
    for pick in STAIR_IRON:
        i = text.index(f'    {pick} = {{ dir = "{pick}"')
        block = text[i:text.index("        } },", i)]
        for name in ("m_key_corner.tga", "m_key_corner_hi.tga"):
            assert f'["{name}"] = true' in block, (pick, name)
            assert (THEMES_DIR / pick / name).is_file(), (pick, name)
    for pick in ("synth", "shades", "ice", "fire", "mini", "minisq"):
        assert not (THEMES_DIR / pick / "m_key_corner.tga").exists(), pick


# ---- the changed files -------------------------------------------------------------------------------------------------------

CHANGED_LUA = [ADDON / p for p in (
    "Core/ThemeMaterials.lua", "Core/ThemeChromeData.lua", "Modules/ActionBars/ActionBars.lua", "Modules/ActionBars/Console.lua",
    "Modules/ActionBars/StanceBar.lua", "Modules/ActionBars/ShapeshiftTab.lua", "Modules/ActionBars/ClassShoulder.lua",
    "Modules/ActionBars/SealBar.lua", "Modules/ActionBars/TotemBar.lua", "Modules/UnitFrames/FrameStyle.lua",
    "Modules/UnitFrames/UnitFrames.lua", "Modules/UnitFrames/FrameStyles.lua", "Modules/UnitFrames/FrameParts.lua",
    "Modules/UnitFrames/PartyFrames.lua", "Modules/UnitFrames/RaidFrames.lua", "Modules/UnitFrames/FrameExtras.lua")]
CHANGED_TOOLS = [HERE / "ironbars-harness.py", HERE / "ironbars_support.py", HERE / "assets/generate_theme_materials.py"]


@check
def no_dash_and_no_personal_name_in_the_changed_files():
    banned = [chr(0x2014), chr(0x2013)]
    name = "par" + "ker"
    for path in CHANGED_LUA + CHANGED_TOOLS:
        text = path.read_text(encoding="utf-8")
        for b in banned:
            assert b not in text, f"a dash in {path.name}"
        assert name not in text.lower(), f"a personal name in {path.name}"


@check
def the_changed_runtime_files_pass_the_install_vocabulary_scan():
    stage = _load("stage_runtime", "stage_runtime.py")
    hits = []
    for path in CHANGED_LUA:
        src = path.read_bytes().decode("latin-1")
        _, strings, idents = stage.strip_lua(src)
        hits += stage.scan(path.name, "string", strings, stage.STRING_TERMS)
        hits += stage.scan(path.name, "identifier", idents, stage.CODE_TERMS)
    assert not hits, hits[:5]


@check
def the_toc_stays_crlf():
    raw = S.TT.TOC.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n"), "the toc stays CRLF"


# ---- previews ----------------------------------------------------------------------------------------------------------------


@check
def a_preview_renders_for_every_theme():
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("      (Pillow missing: no previews)")
        return
    for pick in B.PICKS:
        path = PREVIEW_DIR / f"build-{pick}.png"
        B.render_sheet(pick, path)
        assert path.is_file() and path.stat().st_size > 5000, path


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
