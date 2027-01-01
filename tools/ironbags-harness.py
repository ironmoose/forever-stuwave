#!/usr/bin/env python3
"""Checks for the iron themes' (Viking, Runestone) bag window, single bag window, bag bar and item slots.

Runs the real Theme.lua, ThemeTokens.lua, ThemeChromeData.lua, ThemeMaterials.lua, Core/ItemSlotSkins.lua (with the kit files it
leans on) and the real Modules/Bags/Bags.lua and BagBar.lua headless against a RECORDING stub of the client
(tools/ironbags_support.py over tools/themeiron_support.py: every texture keeps its file, anchors, size, tint and slice margins;
NOT the client; the stock bag frames are stand-ins), and composites the recorded regions with the real baked TGAs. Pins:

  * SYNTHWAVE IS UNTOUCHED: the combined window (plain, with the pointer on a slot, with a bag lit and the currency strip up), the
    single bag window and the bag bar hash to what they drew before the iron work (every texture, anchor, size, tint, margin and
    text)
  * EVERY PICKED THEME FOLLOWS ITS TOKENS: Shades, Ice, Fire and Minimalist (cut and square) draw no Synthwave purple, pink or cyan
    in the window, the single bag window or the bag bar, and an iron theme draws none of the neon of any theme
  * THE WINDOW SEATS CLEAR OF THE FRAME LINE: the search field, the sort and close keys, the footer count and money and the
    currency strip sit 8 physical pixels in from the plate (the footer count and money 14), the footer band is
    tall enough that its text sits clear of the bottom line, at 0.78, 1 and 1.2 pixels a unit; the single bag window the same
  * THE ITEM SLOTS WEAR THE GEAR SLOT'S LOOK: the small plate (2 pixel step) for face, ring and well, the iron line colour for the
    ring of an empty or Common slot, the rune glow for the pointer (ring, brackets) and no cyan wash
  * NO NEON: no additive region, no glow file and nothing in the Synthwave or the theme's own cyan / pink / green is drawn by any
    of the scenes (item quality colours are item identity and stay)
  * THE BAG BAR: the small plate, the iron ink fill, the iron line colour for the idle ring, the rune glow for hover, open, drop
    target and pressed, a flat LED
  * THE BANK: its item buttons wear the same small plate, ring and rune glow, its money line the theme's coins, and a picked
    theme draws none of Synthwave's neon there
  * ICE AND FIRE: the footer count and money (and the currency strip) sit above the band along the plate's foot, the frost dots
    and the fire heat, so the text is not drawn over it; every other theme keeps the approved footer
  * a preview PNG per theme (debug/iron-bags-2026-11-28/)

    python3 tools/ironbags-harness.py          (--pins prints the pin table)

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
PREVIEW_DIR = ROOT / "debug" / "iron-bags-2026-11-28"


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


B = _load("ironbags_support", "ironbags_support.py")
S = B.S
TM = B.TM
TT = B.TT

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


IRON = ("viking", "runestone", "classic", "keep", "tome")
OTHER_PICKS = {"synth": ("synth", None), "shades": ("shades", None), "ice": ("ice", None), "fire": ("fire", None),
               "mini": ("mini", None), "minisq": ("mini", {"square": True})}
PPUS = (0.78, 1.0, 1.2)
EPS = 1e-3

# What the scenes drew before the iron work (themeiron_support.scene_sha of the recorded scene: every shown region in draw order
# with its file, colour, tint, anchors, size, margins and text).
SCENES = {
    "window": lambda pick, toggles: B.window_scene(pick, toggles)[1],
    "hover": lambda pick, toggles: B.window_scene(pick, toggles, hover_slot=2)[1],
    "lit": lambda pick, toggles: B.window_scene(pick, toggles, tokens=True, hover_bag=1, coins=True)[1],
    "solo": lambda pick, toggles: B.solo_scene(pick, toggles)[1],
    "bar": lambda pick, toggles: B.bar_scene(pick, toggles)[1],
    "bank": lambda pick, toggles: B.bank_scene(pick, toggles)[1],
    "bank_hover": lambda pick, toggles: B.bank_scene(pick, toggles, hover_slot=2)[1],
}
PINS = {
    "synth": {
        "window": "f24c6f83322991e1160cc06ade2f3da0a4214c8429847ad09dcc88b596c0eb1a",
        "hover": "418e7090ccc4cfd502ec2cfea32328c05b0a7eb8a3f858e080fa63b8b09bd661",
        "lit": "732b6e21ac8712664e20e70b57af91ca64ff71ecbd0e2a0d63acd3d7f217c3b8",
        "solo": "5caac4849595535b3c618c3623ac7b11114b52aa767b802a280e7cf41b62546f",
        "bar": "012130157b08738c401b2013fab96910f6b4523ab5e9928ed05522e7452b213c",
        "bank": "f73425aa156d7cc2209a3f955617a844a03dca649c81f63a961cd209af09bfcc",
        "bank_hover": "fdb2a3479da28a571bd8c4649ccda2a214f4038456380eb599992971cbfc71b6",
    },
}


# ---- helpers ------------------------------------------------------------------------------------------------------------------

def name_of(entry) -> str:
    f = entry.get("file")
    return Path(f.replace("\\", "/")).name if isinstance(f, str) else ""


def token(lua, name: str) -> list:
    return [float(lua.eval(f"Theme.{name}[{i}]")) for i in (1, 2, 3)]


def rune(lua) -> list:
    return [float(lua.eval(f"Mats.RUNES[Theme.materialsId].glow[{i}]")) for i in (1, 2, 3)]


def tint(entry) -> list:
    """The colour a region is drawn in: its colour times its vertex colour times its own alpha (a text, its text colour)."""
    if entry.get("kind") == "FontString":
        c = entry["tcolor"] or [1, 1, 1, 1]
        return [c[0], c[1], c[2], c[3] * (entry["alpha"] if entry["alpha"] is not None else 1)]
    c = entry["color"] or [1, 1, 1, 1]
    v = entry["vc"] or [1, 1, 1, 1]
    a = entry["alpha"] if entry["alpha"] is not None else 1
    return [c[0] * v[0], c[1] * v[1], c[2] * v[2], c[3] * v[3] * a]


def rgb_eq(a, b, tol: float = 0.004) -> bool:
    return a is not None and all(abs(x - y) <= tol for x, y in zip(a[:3], b[:3]))


def shown(entries) -> list:
    return [e for e in entries if e["shown"]]


def visible(entries) -> list:
    """The shown regions that put something on the screen (a region at zero alpha, the iron plates' muted glows, does not)."""
    return [e for e in shown(entries) if tint(e)[3] > 0.02]


def at(entries, rect, prefix: str | None = None, tol: float = 0.01) -> list:
    """The shown regions laid exactly over `rect` (left, top, width, height), optionally of a file whose name starts `prefix`."""
    out = []
    for e in shown(entries):
        if e.get("kind") == "FontString":
            continue
        if all(abs(a - b) <= tol for a, b in zip((e["l"], e["t"], e["w"], e["h"]), rect)):
            if prefix is None or name_of(e).startswith(prefix):
                out.append(e)
    return out


def within(entries, rect, tol: float = 0.01) -> list:
    """The shown regions that are not text and lie inside `rect` (left, top, width, height)."""
    l, t, w, h = rect
    return [e for e in shown(entries) if e.get("kind") != "FontString" and e["l"] >= l - tol and e["t"] >= t - tol
            and e["l"] + e["w"] <= l + w + tol and e["t"] + e["h"] <= t + h + tol]


def texts(entries) -> list:
    return [e for e in shown(entries) if e.get("kind") == "FontString" and e["text"]]


def count_text(entries):
    return next(e for e in texts(entries) if re.fullmatch(r"\d+/\d+", e["text"]))


def money_text(entries):
    return next(e for e in texts(entries) if "|cff" in e["text"])


def escape_colours(text: str) -> list:
    return [[int(m.group(1)[i:i + 2], 16) / 255 for i in (2, 4, 6)] for m in re.finditer(r"\|c([0-9a-fA-F]{8})", text)]


def px(units: float, ppu: float) -> float:
    return units * ppu


def slot_rects(lua, n: int) -> list:
    return [B.rect_of(lua, f"ContainerFrameCombinedBags.Items[{i}]") for i in range(1, n + 1)]


def synth_palette() -> list:
    """The Synthwave neons the bag files hold as literals (Theme.lua's own values)."""
    return [[0.133, 0.878, 1], [1, 0.18, 0.592], [0.659, 0.333, 0.969], [0.224, 1, 0.078], [1, 0.302, 0.847], [0.078, 0.039, 0.141],
            [0.627, 0.424, 1], [1, 0.42, 0.55], [0.78, 0.93, 1]]


def neon_of(lua) -> list:
    return [token(lua, n) for n in ("COLOR_POWER", "COLOR_HEALTH", "COLOR_CARET_HEALTH", "COLOR_CARET_POWER")] + synth_palette()


def neon_in(lua, entries) -> list:
    """Every shown region (and every escape of a shown text) in a colour the iron look does not use, as (region, colour)."""
    bad = []
    neons = neon_of(lua)
    for e in shown(entries):
        c = tint(e)
        if c[3] > 0.02 and any(rgb_eq(c, n, 0.02) for n in neons):
            bad.append((name_of(e) or e.get("text") or e.get("kind"), c))
        if e.get("kind") == "FontString" and e["text"]:
            for c in escape_colours(e["text"]):
                if any(rgb_eq(c, n, 0.02) for n in neons):
                    bad.append((e["text"], c))
    return bad


# ---- checks: Synthwave is untouched -----------------------------------------------------------------------------------


@check
def synthwave_draws_the_bags_it_drew_before():
    for scene, build in SCENES.items():
        got = S.scene_sha(build("synth", None))
        assert got == PINS["synth"][scene], f"synth {scene}: the scene moved ({got})"


@check
def the_scenes_are_deterministic():
    for pick, toggles in (("synth", None), ("viking", None)):
        for scene, build in SCENES.items():
            a, b = S.scene_sha(build(pick, toggles)), S.scene_sha(build(pick, toggles))
            assert a == b, (pick, scene)


@check
def the_scenes_build_without_a_degrade():
    for pick in ("synth",) + IRON:
        lua, _, _ = B.window_scene(pick, tokens=True, hover_bag=1, hover_slot=2)
        assert not B.degrades(lua), (pick, B.degrades(lua))
        lua, _, _ = B.solo_scene(pick)
        assert not B.degrades(lua), (pick, B.degrades(lua))
        lua, _, _ = B.bar_scene(pick)
        assert [d for d in B.degrades(lua) if not d.startswith("bagbar_nodeck")] == [], (pick, B.degrades(lua))


# ---- checks: the window seats clear of the frame line ------------------------------------------------------------------------


def clear_px(inner: tuple, outer: tuple, ppu: float) -> dict:
    """Physical pixels from each side of `inner` to the same side of `outer` (rects are left, top, width, height)."""
    il, it, iw, ih = inner
    ol, ot, ow, oh = outer
    return {"left": (il - ol) * ppu, "top": (it - ot) * ppu, "right": (ol + ow - il - iw) * ppu, "bottom": (ot + oh - it - ih) * ppu}


def text_box(e) -> tuple:
    """The glyph box of a text in UI units: its width, and its font size tall, centred on the stub's box."""
    size = e["size"] or 12
    return (e["l"], e["t"] + (e["h"] - size) / 2, e["w"], size)


@check
def an_iron_window_seats_its_header_and_footer_clear_of_the_frame_line_and_the_stair():
    for pick in IRON:
        for ppu in PPUS:
            lua, entries, got = B.window_scene(pick, ppu=ppu, tokens=True)
            chrome = got["chrome"]
            for key in ("searchPlate", "sortPlate", "closePlate", "rule", "tokensPlate"):
                d = clear_px(got[key], chrome, ppu)
                assert d["left"] >= 8 - EPS and d["right"] >= 8 - EPS, (pick, ppu, key, d)
            for key in ("searchPlate", "sortPlate", "closePlate"):
                assert clear_px(got[key], chrome, ppu)["top"] >= 8 - EPS, (pick, ppu, key)
            assert clear_px(got["tokensPlate"], chrome, ppu)["bottom"] >= 8 - EPS, (pick, ppu, "tokens bottom")
            for label, e in (("count", count_text(entries)), ("money", money_text(entries))):
                d = clear_px(text_box(e), chrome, ppu)
                assert d["bottom"] >= 8 - EPS, (pick, ppu, label, "the text sits on the bottom line", d)
            d = clear_px(text_box(count_text(entries)), chrome, ppu)
            assert d["left"] >= 14 - EPS, (pick, ppu, "the count sits well in from the frame line", d)
            d = clear_px(text_box(money_text(entries)), chrome, ppu)
            assert d["right"] >= 14 - EPS, (pick, ppu, "the money ends well in from the frame line", d)


@check
def an_iron_window_without_the_currency_strip_keeps_the_band_for_the_footer_text():
    for pick in IRON:
        for ppu in PPUS:
            lua, entries, got = B.window_scene(pick, ppu=ppu)
            chrome = got["chrome"]
            band = (chrome[1] + chrome[3]) - (got["rule"][1] + got["rule"][3])
            assert band * ppu >= 24 - EPS, (pick, ppu, "the footer band is tall enough for the text to clear both lines", band * ppu)


@check
def an_iron_single_bag_window_seats_clear_of_the_frame_line_and_the_stair():
    for pick in IRON:
        for ppu in PPUS:
            lua, entries, got = B.solo_scene(pick, ppu=ppu)
            frame = got["frame"]
            d = clear_px(got["close"], frame, ppu)
            assert d["right"] >= 8 - EPS and d["top"] >= 8 - EPS, (pick, ppu, "close", d)
            d = clear_px(got["rule"], frame, ppu)
            assert d["left"] >= 8 - EPS and d["right"] >= 8 - EPS, (pick, ppu, "rule", d)
            e = count_text(entries)
            d = clear_px(text_box(e), frame, ppu)
            assert d["left"] >= 14 - EPS and d["bottom"] >= 8 - EPS, (pick, ppu, "count", d)


# ---- checks: the footer of the Ice and Fire plates sits above the band at the plate's foot ---------------------------------------

# Units from a plate's bottom edge to where its foot band ends (tools/assets/generate_theme_materials.py, Core/ThemeMaterials.lua):
# Ice's frost mist is ten rows of dots laid 2 units up, so it ends 12 up; Fire's heat ramp has fallen under 40 % alpha 19 up.
# (Fire's ember cracks climb 43 and are thin lines, so a footer under that height cannot clear them all.)
FOOT_BAND = {"ice": 13, "fire": 19}


@check
def an_ice_or_fire_window_seats_its_footer_text_above_the_band_at_the_plate_foot():
    for pick in ("ice", "fire"):
        for ppu in PPUS:
            lua, entries, got = B.window_scene(pick, ppu=ppu)
            chrome = got["chrome"]
            for label, e in (("count", count_text(entries)), ("money", money_text(entries))):
                d = clear_px(text_box(e), chrome, ppu)
                assert d["bottom"] / ppu >= FOOT_BAND[pick] - EPS, (pick, ppu, label, "the text sits in the foot band", d["bottom"] / ppu)
            lua, entries, got = B.window_scene(pick, ppu=ppu, tokens=True)
            chrome = got["chrome"]
            d = clear_px(got["tokensPlate"], chrome, ppu)
            assert d["bottom"] / ppu >= FOOT_BAND[pick] - EPS, (pick, ppu, "the currency strip sits in the foot band", d["bottom"] / ppu)
            lua, entries, got = B.solo_scene(pick, ppu=ppu)
            d = clear_px(text_box(count_text(entries)), got["frame"], ppu)
            assert d["bottom"] / ppu >= FOOT_BAND[pick] - EPS, (pick, ppu, "solo count sits in the foot band", d["bottom"] / ppu)


@check
def a_theme_with_no_foot_band_keeps_the_approved_footer():
    synth_lua, synth_entries, synth_got = B.window_scene("synth")
    want = clear_px(text_box(count_text(synth_entries)), synth_got["chrome"], 1.0)["bottom"]
    for pick in ("shades", "mini", "minisq"):
        base, toggles = OTHER_PICKS[pick]
        lua, entries, got = B.window_scene(base, toggles)
        d = clear_px(text_box(count_text(entries)), got["chrome"], 1.0)["bottom"]
        assert abs(d - want) <= EPS, (pick, "the footer sits where Synthwave's does", d, want)


@check
def the_layout_adds_a_foot_below_everything_and_moves_nothing_else():
    lua = B.world("synth", files=("Modules/Bags/Bags",))
    B.ready(lua)
    for es in PPUS:
        plain = TM.py(lua.eval(f"FS.BagsWindow.Layout(252, 100, {es}, {{ search = true, sort = true, tokens = true }})"))
        foot = TM.py(lua.eval(f"FS.BagsWindow.Layout(252, 100, {es}, {{ search = true, sort = true, tokens = true, foot = 12 }})"))
        assert abs((foot["height"] - plain["height"]) * es - round(12 * es)) <= EPS, (es, "the window grows by the foot", foot["height"], plain["height"])
        for key in ("rule", "count", "money", "grid", "close", "tokens"):
            assert foot[key] == plain[key], (es, key, "stays where it was", foot[key], plain[key])


@check
def the_layout_asks_for_the_iron_margins_only_when_told_to():
    lua = B.world("synth", files=("Modules/Bags/Bags",))
    B.ready(lua)
    for es in PPUS:
        plain = TM.py(lua.eval(f"FS.BagsWindow.Layout(252, 100, {es}, {{ search = true, sort = true }})"))
        iron = TM.py(lua.eval(f"FS.BagsWindow.Layout(252, 100, {es}, {{ search = true, sort = true, iron = true }})"))
        assert iron["grid"]["left"] * es >= 8 - EPS, (es, "the grid is 8 pixels in", iron["grid"])
        assert iron["close"]["y"] * es >= 8 - EPS and (iron["width"] - iron["close"]["x"] - iron["close"]["w"]) * es >= 8 - EPS, (es, iron["close"])
        assert (iron["height"] - iron["grid"]["bottom"]) * es >= 44 - EPS, (es, "the footer is 44 pixels", iron["height"], iron["grid"])
        assert plain["grid"]["left"] * es <= max(round(7 * es), 1) + EPS, (es, "the plain margin is the approved one", plain["grid"])
        assert (plain["height"] - plain["grid"]["bottom"]) * es < 33, (es, "the plain footer is the approved one")


# ---- checks: the item slots wear the gear slot's look -----------------------------------------------------------------------


@check
def an_iron_bag_slot_wears_the_small_plate_for_face_ring_and_well():
    for pick in IRON:
        lua, entries, got = B.window_scene(pick)
        for i, rect in enumerate(slot_rects(lua, 16), start=1):
            names = {name_of(e) for e in at(entries, rect)}
            assert "slice_cut2_button_c2.tga" in names, (pick, i, "the face", sorted(names))
            assert "slice_cut2_outline_c2.tga" in names, (pick, i, "the ring", sorted(names))
            for big in ("slice_cut2_button.tga", "slice_cut2_outline.tga", "slice_cut2_erase_c6.tga", "slice_cut2_glow.tga"):
                assert big not in names, (pick, i, "the 6 pixel plate is not drawn", big)


@check
def an_iron_empty_or_common_bag_slot_wears_the_iron_line_colour_for_its_ring():
    for pick in IRON:
        lua, entries, got = B.window_scene(pick)
        line = token(lua, "COLOR_BORDER")
        rects = slot_rects(lua, 16)
        for i in (1, 4, 13):   # Common, empty, empty
            ring = [e for e in at(entries, rects[i - 1], "slice_cut2_outline_c2")]
            assert ring and rgb_eq(tint(ring[0]), line), (pick, i, ring and tint(ring[0]), line)


@check
def an_iron_item_slot_wears_the_rune_glow_under_the_pointer_and_no_cyan_wash():
    for pick in IRON:
        lua, entries, got = B.window_scene(pick, hover_slot=2)
        glow = rune(lua)
        flat = [e for e in shown(entries) if e.get("kind") == "Texture" and not e.get("file") and rgb_eq(tint(e), glow, 0.004)]
        # the header glyphs already wear the rune glow, so the brackets are the extra pieces the pointer adds
        _, plain, _ = B.window_scene(pick)
        base = [e for e in shown(plain) if e.get("kind") == "Texture" and not e.get("file") and rgb_eq(tint(e), glow, 0.004)]
        assert len(flat) - len(base) >= 8, (pick, "the lock-on brackets wear the rune glow", len(flat), len(base))
        rect = slot_rects(lua, 2)[1]
        edge = [e for e in at(entries, rect, "slice_cut2_outline_c2") if rgb_eq(tint(e), glow, 0.004)]
        assert edge, (pick, "the 2 pixel edge wears the rune glow")
        power = token(lua, "COLOR_POWER")
        assert not [e for e in shown(entries) if e.get("kind") == "Texture" and rgb_eq(tint(e), power, 0.01) and tint(e)[3] > 0.02], (
            pick, "no cyan wash or bracket")


@check
def an_iron_bag_hover_lights_the_covered_slots_with_a_rune_ring_and_no_glow():
    for pick in IRON:
        lua, entries, got = B.window_scene(pick, hover_bag=1)
        glow = rune(lua)
        rects = slot_rects(lua, 16)
        for i in (9, 10, 11, 12):   # bag 1's slots
            rings = [e for e in at(entries, rects[i - 1], "slice_cut2_outline_c2") if rgb_eq(tint(e), glow, 0.004)]
            assert rings, (pick, i, "a ring in the rune glow")
        for i in (1, 2):
            rings = [e for e in at(entries, rects[i - 1], "slice_cut2_outline_c2") if rgb_eq(tint(e), glow, 0.004)]
            assert not rings, (pick, i, "another bag's slot is not lit")
        assert not [e for e in visible(entries) if e["blend"] == "ADD" or "glow" in name_of(e)], (pick, "no additive glow")


@check
def an_iron_scene_draws_no_additive_region_no_glow_file_and_no_neon():
    for pick in IRON:
        for scene, build in (("window", lambda: B.window_scene(pick, hover_slot=2, coins=True)), ("lit", lambda: B.window_scene(
                pick, tokens=True, hover_bag=1, coins=True)), ("solo", lambda: B.solo_scene(pick)), ("bar", lambda: B.bar_scene(pick))):
            lua, entries, _ = build()
            add = [name_of(e) or e.get("kind") for e in visible(entries) if e["blend"] == "ADD"]
            assert not add, (pick, scene, "additive regions", add)
            glows = [name_of(e) for e in visible(entries) if "glow" in name_of(e) or name_of(e) == "deck_led.tga"]
            assert not glows, (pick, scene, glows)
            bad = neon_in(lua, entries)
            assert not bad, (pick, scene, bad[:6])


TOKEN_NAMES = ("COLOR_BG", "COLOR_BORDER", "COLOR_BAR_TRACK", "COLOR_BAR_BORDER", "COLOR_HEALTH", "COLOR_POWER", "COLOR_CARET_HEALTH",
               "COLOR_CARET_POWER", "COLOR_TARGET", "COLOR_GOLD", "COLOR_MUTED", "COLOR_MENU_TEXT", "COLOR_CAST_INTERRUPTIBLE")


def synth_neon_in(lua, entries) -> list:
    """Every shown region (and text escape) in a Synthwave literal the picked theme does not own: the palette of synth_palette()
    minus every colour the theme's own tokens happen to share with it."""
    own = [token(lua, n) for n in TOKEN_NAMES]
    foreign = [n for n in synth_palette() if not any(rgb_eq(n, o, 0.02) for o in own)]
    bad = []
    for e in shown(entries):
        c = tint(e)
        if c[3] > 0.02 and any(rgb_eq(c, n, 0.02) for n in foreign):
            bad.append((name_of(e) or e.get("text") or e.get("kind"), [round(x, 3) for x in c]))
        if e.get("kind") == "FontString" and e["text"]:
            for c in escape_colours(e["text"]):
                if any(rgb_eq(c, n, 0.02) for n in foreign):
                    bad.append((e["text"], c))
    return bad


@check
def a_picked_theme_draws_no_synthwave_purple_pink_or_cyan_in_the_bags():
    for pick in ("shades", "ice", "fire", "mini", "minisq"):
        base, toggles = OTHER_PICKS[pick]
        scenes = (("window", lambda: B.window_scene(base, toggles, hover_slot=2, coins=True)),
                  ("lit", lambda: B.window_scene(base, toggles, tokens=True, hover_bag=1, coins=True, focus_search=True)),
                  ("solo", lambda: B.solo_scene(base, toggles)), ("bar", lambda: B.bar_scene(base, toggles)))
        for scene, build in scenes:
            lua, entries, _ = build()
            bad = synth_neon_in(lua, entries)
            assert not bad, (pick, scene, bad[:6])


@check
def a_theme_without_glow_draws_no_additive_region_in_the_bags():
    for pick in ("mini", "minisq"):
        base, toggles = OTHER_PICKS[pick]
        for scene, build in (("window", lambda: B.window_scene(base, toggles, hover_slot=2, coins=True)), ("solo", lambda: B.solo_scene(base, toggles)),
                             ("bar", lambda: B.bar_scene(base, toggles))):
            lua, entries, _ = build()
            add = [name_of(e) or e.get("kind") for e in visible(entries) if e["blend"] == "ADD"]
            assert not add, (pick, scene, "additive regions", add[:6])


@check
def an_iron_window_draws_its_footer_and_search_in_the_iron_palette():
    for pick in IRON:
        lua, entries, got = B.window_scene(pick, coins=True)
        accent = token(lua, "COLOR_MENU_TEXT")
        assert rgb_eq(tint(count_text(entries)), accent), (pick, "the slot count wears the plate's text colour", tint(count_text(entries)))
        rule = next(e for e in at(entries, got["rule"]) if not e.get("file"))
        assert rgb_eq(tint(rule), token(lua, "COLOR_BORDER")), (pick, "the footer rule wears the line colour")
        line = token(lua, "COLOR_BORDER")
        for key in ("searchPlate", "sortPlate", "closePlate"):
            ring = [e for e in at(entries, got[key], "slice_cut2_outline")]
            assert ring and rgb_eq(tint(ring[0]), line), (pick, key, "the ring wears the iron line colour", ring and tint(ring[0]))


@check
def an_iron_close_key_and_the_sort_arrow_wear_the_rune_glow():
    for pick in IRON:
        lua, entries, got = B.window_scene(pick)
        glow = rune(lua)
        close = got["closePlate"]
        cells = [e for e in shown(entries) if e.get("kind") == "Texture" and not e.get("file") and rgb_eq(tint(e), glow, 0.004)
                 and close[0] <= e["l"] <= close[0] + close[2] and close[1] <= e["t"] <= close[1] + close[3]]
        assert len(cells) >= 10, (pick, "the X is drawn in the rune glow", len(cells))
        sort = got["sortPlate"]
        arrow = [e for e in shown(entries) if e.get("kind") == "Texture" and not e.get("file") and rgb_eq(tint(e), glow, 0.004)
                 and sort[0] <= e["l"] <= sort[0] + sort[2] and sort[1] <= e["t"] <= sort[1] + sort[3]]
        assert len(arrow) >= 6, (pick, "the sort arrow is drawn in the rune glow", len(arrow))


@check
def an_iron_search_field_takes_the_rune_glow_while_it_has_focus():
    for pick in IRON:
        lua, entries, got = B.window_scene(pick, focus_search=True)
        glow = rune(lua)
        ring = at(entries, got["searchPlate"], "slice_cut2_outline")
        assert ring and rgb_eq(tint(ring[0]), glow, 0.004), (pick, ring and tint(ring[0]))


@check
def an_iron_money_line_wears_gold_silver_and_copper_without_the_neon_pink():
    for pick in IRON:
        lua, entries, got = B.window_scene(pick)
        colours = escape_colours(money_text(entries)["text"])
        assert len(colours) == 3, (pick, colours)
        assert rgb_eq(colours[0], token(lua, "COLOR_GOLD"), 0.01), (pick, "gold is the theme's gold", colours[0])
        lua2, entries2, _ = B.window_scene("synth")
        assert [c for c in escape_colours(money_text(entries2)["text"])] != colours, "the coins differ from Synthwave's under iron"


@check
def an_iron_coin_dot_is_a_flat_square_and_not_an_additive_glow():
    for pick in IRON:
        lua, entries, got = B.window_scene(pick, coins=True)
        money = B.rect_of(lua, "ContainerFrameCombinedBags.MoneyFrame")
        # the stand-in money frame is 120 wide and the gold dot, left of its number, sits just outside it: look 12 units wider
        wide = (money[0] - 12, money[1], money[2] + 12, money[3])
        dots = [e for e in within(entries, wide) if not e.get("file") and 3 <= e["w"] <= 6 and 3 <= e["h"] <= 6]
        assert len(dots) >= 3, (pick, "a flat dot per coin button", len(dots))
        assert all(e["blend"] != "ADD" for e in dots), pick


# ---- checks: the bank ------------------------------------------------------------------------------------------------------------


@check
def an_iron_bank_wears_the_small_plate_the_iron_ring_the_rune_glow_and_no_neon():
    for pick in IRON:
        lua, entries, frame = B.bank_scene(pick, hover_slot=2)
        glow, line = rune(lua), token(lua, "COLOR_BORDER")
        rects = B.bank_slot_rects(lua, 14)
        for i, rect in enumerate(rects, start=1):
            names = {name_of(e) for e in at(entries, rect)}
            assert "slice_cut2_button_c2.tga" in names and "slice_cut2_outline_c2.tga" in names, (pick, i, "the small plate", sorted(names))
            for big in ("slice_cut2_button.tga", "slice_cut2_outline.tga", "slice_cut2_erase_c6.tga", "slice_cut2_glow.tga"):
                assert big not in names, (pick, i, "the 6 pixel plate is not drawn", big)
        for i in (1, 4, 8):   # Common, empty, empty: the iron line colour
            ring = at(entries, rects[i - 1], "slice_cut2_outline_c2")
            assert ring and rgb_eq(tint(ring[0]), line), (pick, i, "the idle ring", ring and tint(ring[0]))
        edge = [e for e in at(entries, rects[1], "slice_cut2_outline_c2") if rgb_eq(tint(e), glow, 0.004)]
        assert edge, (pick, "the pointer lights the ring in the rune glow")
        assert not [e for e in visible(entries) if e["blend"] == "ADD" or "glow" in name_of(e)], (pick, "no additive glow")
        bad = neon_in(lua, entries)
        assert not bad, (pick, bad[:6])
        dots = [e for e in shown(entries) if e.get("kind") == "Texture" and not e.get("file") and 3 <= e["w"] <= 6 and 3 <= e["h"] <= 6
                and e["blend"] != "ADD"]
        assert len(dots) >= 3, (pick, "a flat dot per coin button", len(dots))
        gold = token(lua, "COLOR_GOLD")
        assert any(e.get("kind") == "FontString" and e["text"] == "123" and rgb_eq(tint(e), gold, 0.004) for e in shown(entries)), (
            pick, "the gold amount wears the gold token")


@check
def a_picked_theme_draws_no_synthwave_purple_pink_or_cyan_in_the_bank():
    for pick in ("shades", "ice", "fire", "mini", "minisq"):
        base, toggles = OTHER_PICKS[pick]
        lua, entries, _ = B.bank_scene(base, toggles, hover_slot=2)
        bad = synth_neon_in(lua, entries)
        assert not bad, (pick, bad[:6])
        if base == "mini":
            add = [name_of(e) or e.get("kind") for e in visible(entries) if e["blend"] == "ADD"]
            assert not add, (pick, "additive regions", add[:6])


# ---- checks: the bag bar ---------------------------------------------------------------------------------------------------------


def bar_edges(lua, entries) -> dict:
    out = {}
    n = int(lua.eval("#FS.BagBar.slots"))
    for i in range(1, n + 1):
        key = str(lua.eval(f"FS.BagBar.slots[{i}].key"))
        rect = B.rect_of(lua, f"FS.BagBar.slots[{i}].button")
        edge = [e for e in at(entries, rect) if name_of(e).startswith("slice_cut2_outline") or name_of(e).startswith("slice_cut2_border")]
        out[key] = (rect, edge[0] if edge else None, at(entries, rect))
    return out


@check
def an_iron_bag_bar_slot_wears_the_small_plate_ink_fill_and_a_flat_led():
    for pick in IRON:
        lua, entries, rect = B.bar_scene(pick)
        ink = token(lua, "COLOR_BAR_TRACK")
        for key, (r, edge, parts) in bar_edges(lua, entries).items():
            names = {name_of(e) for e in parts}
            assert "slice_cut2_fill_c2.tga" in names, (pick, key, "the small ink fill", sorted(names))
            fill = next(e for e in parts if name_of(e) == "slice_cut2_fill_c2.tga")
            assert rgb_eq(tint(fill), ink), (pick, key, "the fill is the iron ink", tint(fill))
            assert edge is not None and name_of(edge).endswith("_c2.tga"), (pick, key, "the ring is the small step", edge and name_of(edge))
            assert not names & {"slice_cut2_fill.tga", "slice_cut2_outline.tga", "slice_cut2_glow.tga", "deck_led.tga"}, (pick, key, sorted(names))
            led = [e for e in within(entries, r) if not e.get("file") and e["h"] <= 3 and e["w"] > 6]
            assert led, (pick, key, "a flat LED line")


@check
def an_iron_bag_bar_edges_follow_the_slot_state_in_the_iron_palette():
    for pick in IRON:
        lua, entries, rect = B.bar_scene(pick)
        edges = bar_edges(lua, entries)
        line, glow = token(lua, "COLOR_BORDER"), rune(lua)
        for key in ("backpack", "bag1", "bag4", "keyring"):   # open, hover, drop target, pressed
            assert rgb_eq(tint(edges[key][1]), glow, 0.004), (pick, key, tint(edges[key][1]), glow)
        assert rgb_eq(tint(edges["bag3"][1]), line), (pick, "an empty bag wears the iron line", tint(edges["bag3"][1]))
        assert rgb_eq(tint(edges["reagent"][1]), line), (pick, "an idle slot wears the iron line", tint(edges["reagent"][1]))


@check
def an_iron_bag_bar_count_wears_the_plates_text_colour():
    for pick in IRON:
        lua, entries, rect = B.bar_scene(pick)
        accent = token(lua, "COLOR_MENU_TEXT")
        counts = [e for e in texts(entries) if re.fullmatch(r"\d+", e["text"])]
        assert counts and all(rgb_eq(tint(e), accent) for e in counts), (pick, [tint(e) for e in counts], accent)


# ---- checks: previews and source rules --------------------------------------------------------------------------------------


@check
def a_preview_renders_for_each_iron_theme_and_synthwave():
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("      (Pillow missing: no previews)")
        return
    for pick in ("synth",) + IRON:
        for path in B.render_set(pick, PREVIEW_DIR, "after"):
            assert path.is_file() and path.stat().st_size > 2000, path


@check
def no_dash_no_personal_name_and_neutral_client_text_in_the_changed_files():
    banned = [chr(0x2014), chr(0x2013)]
    files = [HERE / "ironbags-harness.py", HERE / "ironbags_support.py", ADDON / "Modules/Bags/Bags.lua", ADDON / "Modules/Bags/BagBar.lua",
             ADDON / "Core/ItemSlotSkins.lua"]
    for path in files:
        text = path.read_text(encoding="utf-8")
        for b in banned:
            assert b not in text, f"a dash in {path.name}"
    for path in files[2:]:
        low = path.read_text(encoding="utf-8").lower()
        for word in (r"bots?", r"automation", r"macros?", r"scripted"):
            for m in re.finditer(r"\b" + word + r"\b", low):
                line = low[low.rfind("\n", 0, m.start()) + 1:low.find("\n", m.end())]
                if "--" not in line.split(m.group(0))[0] and "setattribute(" not in line:
                    raise AssertionError(f"client visible word {word} in {path.name}: {line.strip()}")


@check
def the_toc_stays_crlf():
    raw = TT.TOC.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n"), "the toc stays CRLF"


def main() -> int:
    if "--pins" in sys.argv:
        print("PINS = {")
        for name, (pick, toggles) in OTHER_PICKS.items():
            print(f'    "{name}": {{')
            for scene, build in SCENES.items():
                print(f'        "{scene}": "{S.scene_sha(build(pick, toggles))}",')
            print("    },")
        print("}")
        return 0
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
