#!/usr/bin/env python3
"""Checks for the iron review of 2026-11-29: Viking and Runestone, surface by surface.

Runs the real theme files, the real controls kit and the real module files headless against the RECORDING stub of the client,
through the supports and scenes of the earlier iron passes (every texture keeps its file, anchors, size, tint and slice margins;
NOT the client). What this pass pins:

  * THE IRON ONLY BLOOM MUTE (ThemeMaterials.MuteIronGlow): a region handed to it is muted under Viking and Runestone and left
    exactly as it was under every other theme, Minimalist and a Glow-off pick included
  * THE SMALL BLOOMS the iron plates draw none of (the ammo tab's LED copy, the heal tips of the player, target and party bars,
    the raid cell tick halo, the shaman head glow, the config power button glow) go through that mute
  * NO SURFACE OF ANY EARLIER PASS DRAWS A GLOW under Viking or Runestone but the two on purpose: the rune soft glow on the console
    tab (behind the Rune switch) and the laser rail's spark head
  * A LIT CHECK OR RADIO under the iron themes wears the plate's own line and the accent, never the rune glow (red in Runestone:
    a list of enabled addons read as a column of errors); a failed addon row and a Requires Reload tag keep the one red every
    theme has; Synthwave keeps its pink
  * THE PET DOCK CHROME follows the screen: the iron panel's insets are physical pixels (PetLayout.Pad), so a resolution or UI scale
    change resized the panel and left the chrome at the old size. The chrome is built again at the new size (the mode, the fill
    alpha and the edge retint kept, the old art hidden), DockRight answers the live width, and every other theme
    builds nothing again
  * THE LED STRIP IN THE IRON FRAME (a party row whose bars wear a flat or LED look): the pair sits 9 physical pixels in from the
    plate's inner frame line (4 clear of it, the room the sides have) with the row that much taller, the laser rails keep their
    6.7, every other theme is as it was; and the power type tints are the plate palette's muted red, gold and green, not rage
    crimson, pure yellow and happiness green
  * THE CHROME ACCENT: the rails, rules, key text and labels of the minimap, the bars, the tracker, the chat, the loot and alert
    panels and the popups were drawn in the exact mana blue under Viking and Runestone (the accent of the controls kit, HOT, is
    the iron themes' own: pale stone or bronze). Each of those files takes it from the kit; the bars' fills keep the mana blue
    and every other theme and Synthwave draw exactly what they drew (the same scene, with and without the kit, is one picture)

    python3 tools/ironreview-harness.py                     (--renders PREFIX writes the review sheets)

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
PREVIEW_DIR = ROOT / "debug" / "iron-review-2026-11-29"
sys.path.insert(0, str(HERE))


def _load(name: str, file: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


LAST = _load("ironlast_harness", "ironlast-harness.py")      # every scene of the earlier passes (ring_scenes), the pet world
F = LAST.F
HUD, HS, R, S = LAST.HUD, F.HS, F.R, F.S
import ironwindows_support as IW  # noqa: E402

ALL, IRON, PICKED = F.ALL, F.IRON, F.PICKED
CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


def read(rel: str) -> str:
    return (ADDON / rel).read_text(encoding="utf-8")


# ---- the iron only bloom mute --------------------------------------------------------------------------------------------------

MUTE_PROBE = """
local t = UIParent:CreateTexture(nil, "OVERLAY")
t:SetBlendMode("ADD")
local back = FS.ThemeMaterials.MuteIronGlow(t)
t:SetVertexColor(1, 0.5, 0.2, 0.6)
t:SetAlpha(0.8)
t:Show()
return back == t, t.fsGlowMuted == true, t.vc[4], t.alpha, t.shown and true or false
"""


@check
def the_bloom_mute_takes_the_iron_themes_and_leaves_every_other_theme_as_it_was():
    for pick in ALL:
        w = HS.World(pick)
        w.swap()
        assert not w.errors, w.errors
        same, muted, vc, alpha, shown = w.lua.execute(MUTE_PROBE)
        assert same, (pick, "the region comes back")
        if pick in IRON:
            assert muted and vc == 0 and alpha == 0 and not shown, (pick, "muted, and its setters keep it muted", muted, vc, alpha, shown)
        else:
            assert not muted and abs(vc - 0.6) < 1e-6 and abs(alpha - 0.8) < 1e-6 and shown, (pick, "left alone", muted, vc, alpha, shown)
    # Minimalist and a Glow-off pick have no glow of their own to draw, yet their blooms are not this pass's to change
    for pick, toggles in (("mini", None), ("synth", {"glow": False})):
        w = HS.World(pick, toggles)
        w.swap()
        assert not w.lua.execute(MUTE_PROBE)[1], (pick, toggles, "an iron only mute")


# every small bloom site: file, the variable its ADD region is held in
BLOOMS = (
    ("Modules/ActionBars/AmmoTab.lua", "gl"),
    ("Modules/UnitFrames/UnitFrames.lua", "healGlow"),
    ("Modules/UnitFrames/PartyFrames.lua", "glow"),
    ("Modules/UnitFrames/RaidFrames.lua", "halo"),
    ("Modules/CombatHud/GunsightShaman.lua", "p.headGlow"),
    ("Modules/Config/ConfigModules.lua", "b.fsGlow"),
)


@check
def every_small_bloom_goes_through_the_iron_mute_right_after_it_is_made_additive():
    for rel, var in BLOOMS:
        text = read(rel)
        at = text.find(f'{var}:SetBlendMode("ADD")')
        assert at >= 0, (rel, var, "the additive region moved")
        near = text[at:at + 600]
        assert re.search(r"MuteIronGlow\(\s*" + re.escape(var) + r"\s*\)", near), (rel, var, "not muted under the iron themes")


# ---- no surface of any earlier pass draws a glow --------------------------------------------------------------------------------

SPARK_MAX = 24      # a bar's spark head: one round bloom at most this wide, in the bar's own colour (kept on purpose)


def stray_glows(entries: list) -> list:
    """The glows a scene draws that are neither the rune soft glow nor a spark head."""
    clean = [e for e in entries if isinstance(e, dict) and "kind" in e]
    for e in clean:
        for key, default in (("color", None), ("vc", None), ("alpha", 1), ("file", None), ("blend", None), ("shown", True)):
            e.setdefault(key, default)
    found = HUD.washed_not_glowing(clean) + HUD.soft_regions(clean)
    out = []
    for e in found:
        name = HUD.name_of(e)
        if name.startswith("m_runes_glow"):
            continue
        if name == "glow_round.tga" and max(e["w"] or 0, e["h"] or 0) <= SPARK_MAX:
            continue
        out.append(e)
    return out


@check
def no_surface_of_any_earlier_pass_draws_a_stray_glow_under_the_iron_themes():
    bad = []
    for pick in IRON:
        for name, entries in LAST.ring_scenes(pick).items():
            found = stray_glows(entries)
            if found:
                bad.append(f"{pick} {name}: " + ", ".join(sorted({HUD.name_of(e) or e['kind'] for e in found})))
    assert not bad, "a glow still drawn: " + "; ".join(bad[:10])


# ---- the lit check and radio ----------------------------------------------------------------------------------------------------


def hexcolor(pick: str, key: str) -> tuple:
    block = re.search(r"\n    " + pick + r" = \{.*?hex = \{(.*?)\},\n", read("Core/ThemeTokens.lua"), re.S).group(1)
    value = re.search(key + r' = "#([0-9a-fA-F]{6})"', block).group(1)
    return tuple(int(value[i:i + 2], 16) / 255 for i in (0, 2, 4))


RUNE_GLOW = {"viking": (1, 0.812, 0.353), "runestone": (1, 0.290, 0.322)}
COLOR_RED = (1, 0.2314, 0.3059)
_OPS: dict = {}


def addon_ops(pick: str) -> list:
    if pick not in _OPS:
        mod = IW.load_harness("settingsskin-harness")
        h = IW.with_pick(mod.H, pick)
        _OPS[pick] = IW.ops_of(h, mod.SCENES["addons"])
    return _OPS[pick]


def near(a, b, tol=0.004) -> bool:
    return a is not None and all(abs(x - y) <= tol for x, y in zip(a[:3], b[:3]))


def lit_boxes(ops: list) -> list:
    """The checkbox plates drawn on (a 16 px ring in the lit ink: its fill is the selected wash, a lighter face than an off box)."""
    out = []
    for i, o in enumerate(ops):
        if o.get("kind") == "ring" and abs((o["r"] - o["l"]) - 16) < 0.5 and abs((o["b"] - o["t"]) - 16) < 0.5:
            fill = ops[i - 1]
            if fill.get("kind") == "fill" and fill["rgba"][0] > 0.14 and o["rgba"][3] >= 1:
                out.append((fill, o))
    return out


@check
def a_lit_box_wears_the_line_and_the_accent_under_the_iron_themes_never_the_rune_glow():
    for pick in IRON:
        ops = addon_ops(pick)
        rune, line, accent = RUNE_GLOW.get(pick), hexcolor(pick, "line"), hexcolor(pick, "acc")
        assert not rune or not [o for o in ops if o.get("rgba") and near(o["rgba"], rune)], (pick, "the rune glow is drawn on the addon list")
        boxes = lit_boxes(ops)
        assert len(boxes) >= 3, (pick, "the enabled addons draw lit boxes", len(boxes))
        for fill, ring in boxes:
            assert near(ring["rgba"], line), (pick, "a lit box rings in the plate's line colour", ring["rgba"])
        leds = [o for o in ops if o.get("kind") == "flat" and abs((o["r"] - o["l"]) - 3) < 0.2 and abs((o["b"] - o["t"]) - 3) < 0.2]
        assert leds and all(near(o["rgba"], accent) for o in leds), (pick, "the LED is the accent", [o["rgba"] for o in leds])
    # Synthwave keeps its pink on the edge and on the LED (the controls skin harness pins the rest)
    pink = hexcolor("synth", "hp")
    syn = addon_ops("synth")
    assert any(near(o["rgba"], pink) for _, o in lit_boxes(syn)), "Synthwave: a lit box rings pink"


@check
def a_failed_addon_row_and_a_reload_tag_keep_the_one_red_under_the_iron_themes():
    for pick in IRON:
        texts = {o["text"]: o["rgba"] for o in addon_ops(pick) if o.get("kind") == "text"}
        for name in ("Broken Thing", "Requires Reload"):
            assert near(texts[name], COLOR_RED), (pick, name, "the red every theme has", texts[name])
    pink = hexcolor("synth", "hp")
    texts = {o["text"]: o["rgba"] for o in addon_ops("synth") if o.get("kind") == "text"}
    assert near(texts["Broken Thing"], pink) and near(texts["Requires Reload"], pink), ("synth", "pink as before")


# ---- the pet dock chrome follows the screen ---------------------------------------------------------------------------------------


def screen_at(lua, physical_h: int):
    """The client at `physical_h` pixels high, as ironlast-harness.pad_at puts it: the layout scale stays, a unit is physical_h / 768."""
    lua.execute(f"FS.Layout.Scale = function() return 768 / 1440 end FS.FrameHelpers.PixelsPerUnit = function() return {physical_h} / 768 end")


DOCK_BUILD = """
local c = CreateFrame("Frame", "FSPetDockProbe", UIParent)
c:SetSize(348, 68)
FS.PetDock.Build(c)
"""

DOCK_RESCALE = """
local before = FS.PetDock._shoulder()
for _, fn in ipairs(FS.Layout._rescaleCallbacks) do pcall(fn) end
local s = FS.PetDock._shoulder()
return s.W, s.H, FS.PetDock.DockRight(), s ~= before, before.art:IsShown() and true or false
"""


def physical_pad_grow(physical_h: int) -> tuple:
    k = 1440 / physical_h
    plain = {"l": 6, "t": 5, "r": 6, "b": 4}
    px = {"l": 7, "t": 6, "r": 7, "b": 6}
    pad = {s: max(plain[s], px[s] * k) for s in plain}
    return (pad["l"] + pad["r"]) - 12, (pad["t"] + pad["b"]) - 9


@check
def the_iron_pet_dock_chrome_is_built_again_at_the_size_the_panel_is_after_a_screen_change():
    for pick in IRON:
        lua = R.build_scene("pet", pick)[0]
        screen_at(lua, 1440)
        lua.execute(DOCK_BUILD)
        lua.execute('FS.PetDock.SetEdgeColor(0.2, 0.9, 0.4, 0.5, 0.3) FS.PetDock.SetFillAlpha(0.5)')
        w0, h0 = lua.execute("local s = FS.PetDock._shoulder() return s.W, s.H")
        assert (w0, h0) == (350, 71), (pick, "built at the 1440 high panel", w0, h0)
        for physical_h in (1080, 2160, 1440, 1200):
            screen_at(lua, physical_h)
            gw, gh = physical_pad_grow(physical_h)
            w, h, right, rebuilt, old_shown = lua.execute(DOCK_RESCALE)
            assert abs(w - (348 + gw)) < 1e-6 and abs(h - (68 + gh)) < 1e-6, (pick, physical_h, "the chrome is the panel's size", w, h, 348 + gw, 68 + gh)
            assert abs(right - (24 + 348 + gw)) < 1e-6, (pick, physical_h, "DockRight is the panel's right edge", right)
            assert not old_shown, (pick, physical_h, "the old art is hidden")
            span = lua.execute("return FS.PetDock.GapSpan()")
            assert abs(span[1] - (24 + 348 + gw + 10 - 1)) < 1e-6, (pick, physical_h, "the Console gap follows the width", span[1])
            # what was set on the old chrome is on the new
            color, fill_a = lua.execute("local s = FS.PetDock._shoulder() return s.color[1], s.fill[1].vc[4]")
            assert abs(color - 0.2) < 1e-6 and abs(fill_a - 0.5) < 1e-6, (pick, physical_h, "edge retint and fill alpha kept", color, fill_a)
        # a screen the size did not change on builds nothing
        assert not lua.execute(DOCK_RESCALE)[3], (pick, "an unchanged size builds nothing again")


@check
def every_other_theme_keeps_its_dock_chrome_whatever_the_screen_does():
    for pick in ("synth", "shades", "ice", "fire", "mini"):
        lua = R.build_scene("pet", pick)[0]
        screen_at(lua, 1440)
        lua.execute(DOCK_BUILD)
        first = lua.execute("return FS.PetDock._shoulder() ~= nil")
        assert first, pick
        for physical_h in (1080, 2160):
            screen_at(lua, physical_h)
            w, h, right, rebuilt, old_shown = lua.execute(DOCK_RESCALE)
            assert (w, h) == (348, 68) and not rebuilt and right == 372, (pick, physical_h, w, h, rebuilt, right)


@check
def a_screen_change_in_combat_waits_for_regen_and_the_chrome_then_catches_up():
    lua = R.build_scene("pet", "runestone")[0]
    screen_at(lua, 1440)
    lua.execute(DOCK_BUILD)
    screen_at(lua, 1080)
    lua.execute("__combat = true InCombatLockdown = function() return true end")
    w, _, right, rebuilt, _ = lua.execute(DOCK_RESCALE)
    assert w == 350 and not rebuilt, ("in combat the protected container is left alone and so is the chrome", w, rebuilt)
    gw, gh = physical_pad_grow(1080)
    assert abs(right - (24 + 348 + gw)) < 1e-6, ("DockRight is live even then", right)
    lua.execute("InCombatLockdown = function() return false end")
    lua.execute(
        'for _, f in ipairs(__frames) do if f._events and f._events.PLAYER_REGEN_ENABLED and f._scripts.OnEvent then '
        'pcall(f._scripts.OnEvent, f, "PLAYER_REGEN_ENABLED") end end'
    )
    w2 = lua.execute("return FS.PetDock._shoulder().W")
    assert abs(w2 - (348 + gw)) < 1e-6, ("regen builds the chrome the panel needs", w2)


# ---- the chrome accent ---------------------------------------------------------------------------------------------------------

ACCENT_FILES = (
    "Modules/Minimap/Minimap.lua", "Modules/Minimap/InstanceBanner.lua", "Modules/DataBars/DataBar.lua", "Modules/DataBars/XPBar.lua",
    "Modules/Tracker/Tracker.lua", "Modules/Compat/Questie.lua", "Modules/Skins/HudText.lua", "Modules/Skins/HudAlerts.lua",
    "Modules/Skins/DamageMeter.lua", "Modules/Skins/Loot.lua", "Modules/Skins/Popups.lua", "Modules/Chat/ChatTabs.lua",
    "Modules/Chat/ChatTermBar.lua", "Modules/Chat/ChatFrameSkin.lua", "Modules/Chat/ChatEditBox.lua", "Modules/Config/ConfigPageDataBar.lua",
    "Modules/Diagnostics/BugReport.lua",
)


@check
def every_chrome_accent_file_takes_the_accent_from_the_kit():
    for rel in ACCENT_FILES:
        text = read(rel)
        assert ".HOT" in text, (rel, "no kit accent")


MANA = (0.435, 0.620, 0.753)


def kit_scene(name: str, pick: str, kit: bool) -> list:
    """A rest scene as the toc runs it: the controls kit loaded before the module (kit False: the scene as the earlier passes
    pinned it, which has no kit)."""
    sc = R.SCENES[name]
    p, toggles = R.PICKS[pick]
    files = (("Core/ControlKit",) if kit else ()) + tuple(sc["files"])
    lua, errors = R.world(p, toggles, files=files, pre=sc.get("pre", ""))
    assert not errors, (name, pick, errors)
    R.login(lua)
    lua.execute(sc["setup"])
    return R.dump_all(lua)


def tints_of(entries: list, want: tuple, tol=0.012) -> list:
    out = []
    for e in entries:
        if e.get("shown") is False or not (e.get("color") or e.get("vc")):
            continue
        c = HUD.tint(e)
        if c[3] > 0.05 and near(c, want, tol):
            out.append(e)
    return out


@check
def the_minimap_and_the_bugreport_draw_no_mana_blue_chrome_under_the_iron_themes():
    for pick in IRON:
        for name in ("minimap", "bugreport"):
            entries = kit_scene(name, pick, True)
            texts = [e for e in entries if e.get("kind") == "text" and e.get("tcolor") and near(e["tcolor"], MANA, 0.012)]
            assert not tints_of(entries, MANA) and not texts, (pick, name, [HUD.name_of(e) for e in tints_of(entries, MANA)][:4])


@check
def the_bars_keep_the_mana_blue_in_their_fills_alone_and_the_rails_wear_the_accent():
    for pick in IRON:
        entries = kit_scene("bars", pick, True)
        meter_only = [e for e in tints_of(entries, MANA) if not (e["t"] >= 1425 and e["h"] <= 7)]
        assert not meter_only, (pick, "chrome in the mana blue", [(HUD.name_of(e), e["l"], e["t"], e["w"]) for e in meter_only][:4])
        rails = [e for e in entries if e.get("w") == 2560 and e.get("h") == 1 and e.get("t") in (1408, 1420, 1439)]
        assert len(rails) >= 3, (pick, "the rails", len(rails))
        colours = {tuple(round(v, 3) for v in HUD.tint(e)[:3]) for e in rails}
        assert len(colours) == 1, (pick, "the XP bar rail and the data bar rails are one colour", colours)


@check
def the_kit_accent_changes_nothing_for_synthwave_and_every_other_theme():
    for pick in ("synth", "shades", "ice", "fire", "mini"):
        for name in ("minimap", "bars", "bugreport"):
            with_kit, without = kit_scene(name, pick, True), kit_scene(name, pick, False)
            assert R.scene_sha(with_kit) == R.scene_sha(without), (pick, name, "the kit changed the picture")


# ---- the LED strip in the iron frame ------------------------------------------------------------------------------------------

BASE_POWER = ((0.77, 0.12, 0.23), (0.71, 0.43, 0.27), (1.0, 1.0, 0.0), (0.0, 0.66, 0.11))


@check
def the_power_type_tints_are_the_plate_palettes_under_the_iron_themes_and_unchanged_elsewhere():
    for pick in ALL:
        lua, _ = S.frames_world(pick)
        if pick != "synth":
            lua.execute("FS.Theme.RebindColors()")
        got = [tuple(float(lua.eval(f"FS.FrameHelpers.POWER_COLORS[{i}][{k}]")) for k in (1, 2, 3)) for i in (1, 2, 3, 4)]
        if pick in IRON:
            hp = tuple(float(lua.eval(f"FS.Theme.COLOR_HEALTH[{k}]")) for k in (1, 2, 3))
            gold = tuple(float(lua.eval(f"FS.Theme.COLOR_GOLD[{k}]")) for k in (1, 2, 3))
            assert near(got[0], hp, 1e-6) and near(got[2], gold, 1e-6), (pick, "rage is the plate red, energy its gold", got)
            assert got[1] == BASE_POWER[1], (pick, "focus is an earth brown already", got[1])
            assert got[3][1] < 0.7 and got[3][0] > 0.3, (pick, "happiness is a muted green", got[3])
            # (Classic's gold is the game's own #ffd100, nearer to yellow than the plate golds)
            assert not near(got[2], BASE_POWER[2], 0.1 if pick == "classic" else 0.2), (pick, "no pure yellow")
        else:
            for want, have in zip(BASE_POWER, got):
                assert near(have, want, 1e-6), (pick, "left as it was", have, want)


def party_row(pick: str, styles: dict, ppu: float | None = None):
    """A party style preview under `pick` with the party settings in `styles`: (box, health bar, power bar) regions and the row height."""
    lua, _ = S.frames_world(pick)
    if pick != "synth":
        lua.execute("FS.Theme.RebindColors()")
    if ppu is not None:
        lua.execute("FS.FrameHelpers.PixelsPerUnit = function() return %r end" % ppu)
    for key, value in styles.items():
        lua.execute(f'FS.FrameStyle.Set("party", "{key}", {value!r})' if isinstance(value, str) else f'FS.FrameStyle.Set("party", "{key}", {value})')
    lua.execute("ROWP = FS.PartyFrames.NewStylePreview(UIParent, 1) ROW = ROWP.frame if ROWP.Restyle then ROWP.Restyle() end")
    lua.execute("for _, f in ipairs(__frames) do if f.fillTex then f.clips = true end end")
    entries = S.dump(lua, "ROW")
    box = next(e for e in entries if e["shown"] and HUD.name_of(e) == "slice_cut2_fill.tga")
    health = [e for e in entries if e["shown"] and HUD.name_of(e) == "WHITE8x8" and e["h"] == styles["hpH"] and e["w"] > 100]
    power = [e for e in entries if e["shown"] and HUD.name_of(e) == "bar_led_tile.tga"]
    assert health and power, ("the two bars", len(health), len(power))
    return box, (min(e["t"] for e in health), max(e["t"] + e["h"] for e in power)), float(lua.eval("ROW.visual:GetHeight()")), entries


def party_row_seat(pick: str, styles: dict) -> tuple:
    """(row height, the health bar's offset under the name row) of a party style preview under `pick`."""
    lua, _ = S.frames_world(pick)
    if pick != "synth":
        lua.execute("FS.Theme.RebindColors()")
    for key, value in styles.items():
        lua.execute(f'FS.FrameStyle.Set("party", "{key}", {value!r})' if isinstance(value, str) else f'FS.FrameStyle.Set("party", "{key}", {value})')
    lua.execute("ROWP = FS.PartyFrames.NewStylePreview(UIParent, 1) ROW = ROWP.frame if ROWP.Restyle then ROWP.Restyle() end")
    return float(lua.eval("ROW.visual:GetHeight()")), float(lua.eval("ROW.health.shell.points[1][5]"))


@check
def a_flat_or_led_party_row_sits_clear_of_the_iron_frame_line_and_the_laser_rows_keep_theirs():
    flat = {"hpStyle": "flat", "mpStyle": "led", "hpH": 20, "mpH": 5}
    for pick in IRON:
        for ppu in (1.0, 0.75, 1.5):
            box, (top, bottom), height, entries = party_row(pick, flat, ppu)
            blue = {HUD.name_of(e) for e in tints_of(entries, MANA)}
            assert blue <= {"bar_led_tile.tga"}, (pick, ppu, "chrome in the mana blue (the class tile ring, the box)", blue)
            want = max(6.7, 9 / ppu)   # never under the room the laser rails keep
            assert abs((top - box["t"]) - want) < 1e-3 and abs((box["t"] + box["h"]) - bottom - want) < 1e-3, (
                pick, ppu, "the pair sits 9 physical pixels in on both sides (6.7 units at least)", top - box["t"], box["t"] + box["h"] - bottom)
            assert abs(height - (52.4 + (20 + 4 + 5 - 22) + 2 * (want - 6.7))) < 1e-3, (pick, ppu, "the row is taller by what the pair moved", height)
        height, offset = party_row_seat(pick, {"hpH": 9, "mpH": 9})
        assert abs(height - 52.4) < 1e-6 and abs(offset + 7.7) < 1e-6, (pick, "the laser rows keep their height and seat", height, offset)
    for pick in ("synth", "shades", "ice", "fire", "mini"):
        height, offset = party_row_seat(pick, flat)
        assert abs(height - (52.4 + 7)) < 1e-6 and abs(offset + 7.7) < 1e-6, (pick, "unchanged", height, offset)


# ---- the files of this pass ------------------------------------------------------------------------------------------------------

CHANGED = (
    "forever-stuwave/Core/ThemeMaterials.lua", "forever-stuwave/Core/CheckSkins.lua", "forever-stuwave/Modules/Skins/System.lua",
    "forever-stuwave/Modules/Pet/PetDock.lua", "forever-stuwave/Modules/Pet/PetLayout.lua", "forever-stuwave/Modules/ActionBars/AmmoTab.lua",
    "forever-stuwave/Modules/UnitFrames/UnitFrames.lua", "forever-stuwave/Modules/UnitFrames/PartyFrames.lua",
    "forever-stuwave/Modules/UnitFrames/RaidFrames.lua", "forever-stuwave/Modules/CombatHud/GunsightShaman.lua",
    "forever-stuwave/Modules/Config/ConfigModules.lua", "forever-stuwave/Core/FrameHelpers.lua", "tools/ironreview-harness.py",
) + tuple("forever-stuwave/" + rel for rel in ACCENT_FILES)


@check
def no_dash_in_the_files_of_this_pass():
    for rel in CHANGED:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for ch, what in ((chr(0x2014), "an em dash"), (chr(0x2013), "an en dash")):
            assert ch not in text, f"{rel} has {what}"


# ---- renders -------------------------------------------------------------------------------------------------------------------------


def write_sheets(prefix: str) -> list:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    mod = IW.load_harness("settingsskin-harness")
    for pick in ("synth", "viking", "runestone"):
        h = IW.with_pick(mod.H, pick)
        h.render(str(PREVIEW_DIR / f"{prefix}-{pick}"), {"addons": mod.SCENES["addons"]})
        out.append(PREVIEW_DIR / f"{prefix}-{pick}-addons.png")
    return out


@check
def an_addon_list_sheet_renders_for_each_theme():
    for path in write_sheets("check"):
        assert path.stat().st_size > 2000, path
        path.unlink()


# ---- main ------------------------------------------------------------------------------------------------------------------------


def main() -> int:
    if "--renders" in sys.argv:
        prefix = sys.argv[sys.argv.index("--renders") + 1]
        for path in write_sheets(prefix):
            print(path)
        return 0
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, S.LuaError, FileNotFoundError, KeyError, IndexError, ValueError, StopIteration, TypeError,
                AttributeError) as err:
            import traceback

            text = str(err)[:900] if isinstance(err, AssertionError) else traceback.format_exc()[-1300:]
            print(f"FAIL  {fn.__name__}: {text}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
