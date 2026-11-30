#!/usr/bin/env python3
"""Checks for iron pass 11: the eight leftovers of the audit of every theme.

Runs the real Theme / ThemeTokens / ThemeChromeData / ThemeMaterials files and the real module files headless against the
RECORDING stub of the client, through the supports and scenes of the earlier passes (tools/ironfinal-harness.py and the files it
loads: every texture keeps its file, anchors, size, tint and slice margins; NOT the client). Pins:

  * SYNTHWAVE IS UNTOUCHED: the layout editor, the pet panel, the Console with its docked class shoulder, and every theme this pass
    does not change (the shoulder of Viking, Runestone, Shades and Minimalist, the cast bar of Shades, Ice, Fire and Minimalist)
    hash to what they drew before this pass
  * THE CLASS SHOULDER'S HALO follows the corner it stands on: under Ice (stair corner) and Fire (square corner) no halo is painted
    over the plate and every pixel outside the stroke that touches it carries the halo (no terrain showing in a stair notch, no
    lit triangle over a square fill)
  * THE CAST TAB under Viking and Runestone is the small iron plate (fill and one stroke in the iron line colour, no slanted
    wedge), and every other theme keeps the slanted tab
  * EVERY STROKE RING of every scene of every pass (mail, bags, HUD, rest and the final scenes) is sliced past the whole corner of
    its art: the Ice buttons, slots and boxes show no corner "ears"
  * THE LAYOUT EDITOR'S PET HANDLE is as big as the pet panel: 350 by 71 under Viking and Runestone, 348 by 68 elsewhere, before the
    panel is sized and after
  * THE PET PANEL'S IRON INSETS are physical pixels (7 along the sides, 6 above and below), the same at every screen height and
    never under the plain insets
  * A SHORT TEXT BUTTON (the editor's DONE button, 24 tall) wears the small step plate under the stair themes and the 6 pixel
    plate elsewhere, as before
  * THE PARTY BOX GLOW follows the theme's glow scale (a third in Shades), whatever state paints it

    python3 tools/ironlast-harness.py                     (--pins prints the Synthwave hashes, --renders PREFIX writes the item sheets)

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
PREVIEW_DIR = ROOT / "debug" / "iron-last-2026-11-28"


def _load(name: str, file: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


F = _load("ironfinal_harness", "ironfinal-harness.py")      # the scenes, the compositor and the helpers of the last pass
MI = _load("mailiron_support", "mailiron_support.py")        # the mail windows
BAGS = _load("ironbags_harness", "ironbags-harness.py")      # the bag windows
HUD = _load("ironhud_harness", "ironhud-harness.py")         # the HUD scenes
S, TM, HS, B, R = F.S, F.TM, F.HS, F.B, F.R

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


ALL, PICKED, IRON, STAIR = F.ALL, F.PICKED, F.IRON, F.STAIR
shown, file_name, near, token = F.shown, F.file_name, F.near, F.token

# What Synthwave (and the themes this pass leaves alone) drew before this pass: S.scene_sha of the scene.
SYNTH_PINS = {
    "edit": "2c59cde61e64008b0805bce292f73c55da3955de70c310bc8ac94e7194c719bd",
    "pet panel": "1b6c0d86cb91ca9d5a7635a8acd3731c34c44ff1ba15809bff37a98297be7889",
    "shoulder": "ffb25c2ac83ced8cc7d19c31b58d265ef10c6dac932619d7713d413d669444ff",
}
KEPT_PINS = {
    ("shoulder", "viking"): "bc886933a3e84e2227abfc9a673666e288188fb8c430245e7ae242e4124f884b",
    ("shoulder", "runestone"): "c8aef7f46031ed375daf7ae442ebce1fb9531280ea25a31345f28b3201e40eee",
    ("shoulder", "shades"): "5d6ea50423a674d8f29c365fe1e8b107b978dc970c5bb68a4768e7dc7f771d83",
    ("shoulder", "mini"): "e4c5037bf9fa5fd0c715eba99160585e270ff22be1cbaaee8d729b4955ee3250",
    ("cast", "shades"): "200028d481c6fe22babb562c4118e1c7d9397f9908598ffc295bdc173f4d9d86",
    ("cast", "ice"): "6f37ffa2bde696bbb11202dfdf23cb230aec54406f23f7fc6ebcb31fb6041dd3",
    ("cast", "fire"): "5ccde28833663a035d32ce6ccf64a3031cc2b5a40fd4e9b04710c32a0bd11ea2",
    ("cast", "mini"): "69461aa6c79c7218e06270ef26a5cc1466b17dabfbc2537d88600bd0d7d52eba",
}


def kept_scene(kind: str, pick: str) -> list:
    if kind == "shoulder":
        return F.shoulder_scene(pick)[1]
    return HS.cast_scene(pick)[1]


def pet_panel_entries(pick: str) -> list:
    return R.build_scene("pet", pick)[1]


@check
def synthwave_draws_every_scene_this_pass_reaches_as_it_drew_it():
    got = {
        "edit": S.scene_sha(F.edit_scene("synth")[1]),
        "pet panel": S.scene_sha(pet_panel_entries("synth")),
        "shoulder": S.scene_sha(F.shoulder_scene("synth")[1]),
    }
    for name, want in SYNTH_PINS.items():
        assert got[name] == want, f"synth: the {name} scene moved ({got[name]})"


@check
def the_themes_this_pass_does_not_change_draw_what_they_drew():
    for (kind, pick), want in KEPT_PINS.items():
        got = S.scene_sha(kept_scene(kind, pick))
        assert got == want, f"{pick}: the {kind} scene moved ({got})"


# ---- items 1 and 2: the class shoulder's halo at its top left corner ---------------------------------------------------------

HALO_FILES = ("shoulder_glow.tga", "console_glow_c14.tga")
WINDOW_PAD = 11                  # texels left of and above the plate the window starts
WINDOW = WINDOW_PAD + 16         # and the plate's first 16 columns and rows


def shoulder_layers(pick: str):
    """(left, top, halo, fill, stroke): the shoulder's shown regions by layer, and the plate's top left in design px."""
    _, _, sh = F.shoulder_scene(pick)
    sh = [e for e in shown(sh) if e["w"] and e["h"]]
    stroke = [e for e in sh if e["layer"] == "BORDER"]
    halo = [e for e in sh if file_name(e) in HALO_FILES]
    fill = [e for e in sh if e["layer"] == "BACKGROUND" and file_name(e) not in HALO_FILES]
    left, top = min(e["l"] for e in stroke), min(e["t"] for e in stroke)
    return left, top, halo, fill, stroke


def alpha_grid(entries: list, left: float, top: float) -> dict:
    """{(x, y): alpha 0-255} for the window around the plate's top left, x and y from the plate's own corner (the window starts
    WINDOW_PAD texels before it)."""
    from PIL import Image
    canvas = Image.new("RGBA", (WINDOW, WINDOW), (0, 0, 0, 0))
    TM.draw_entries(canvas, entries, -(left - WINDOW_PAD), -(top - WINDOW_PAD), 1)
    px = canvas.load()
    return {(x - WINDOW_PAD, y - WINDOW_PAD): px[x, y][3] for y in range(WINDOW) for x in range(WINDOW)}


HALO_AT_THE_EDGE = 100   # the Console's profile peaks at 139 of 255 beside the stroke


def corner_faults(pick: str) -> list:
    left, top, halo, fill, stroke = shoulder_layers(pick)
    h, f, s = alpha_grid(halo, left, top), alpha_grid(fill, left, top), alpha_grid(stroke, left, top)
    plate = {p for p in h if f[p] > 0 or s[p] > 0}
    faults = []
    over = sorted(p for p in plate if 0 <= p[0] < 15 and 0 <= p[1] < 15 and h[p] > 2)
    if over:
        faults.append(f"halo painted over the plate at {over[:6]}{' ...' if len(over) > 6 else ''}")
    bare = []
    for (x, y), a in s.items():
        if a <= 0 or x > 9 or y > 9:
            continue
        for q in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if q in h and q not in plate and -3 <= q[0] < 10 and -3 <= q[1] < 10 and h[q] < HALO_AT_THE_EDGE:
                bare.append(q)
    bare = sorted(set(bare))
    if bare:
        faults.append(f"no halo beside the stroke at {bare[:6]}{' ...' if len(bare) > 6 else ''}")
    return faults


@check
def a_shoulders_halo_follows_the_corner_it_stands_on_in_ice_and_fire():
    for pick in ("ice", "fire"):
        faults = corner_faults(pick)
        assert not faults, f"{pick}: " + "; ".join(faults)


# ---- item 3: the cast bar's tab -----------------------------------------------------------------------------------------------

TAB_H = 15


def cast_parts(pick: str):
    lua, entries, _ = HS.cast_scene(pick)
    sh = shown(entries)
    strokes = [e for e in sh if file_name(e) == "slice_cut2_border_c2.tga"]
    frame = [e for e in strokes if e["w"] > 200]
    tab = [e for e in strokes if abs(e["h"] - TAB_H) < 0.6]
    fills = [e for e in sh if file_name(e) == "slice_cut2_fill_c2.tga" and abs(e["h"] - TAB_H) < 0.6]
    wedges = [e for e in sh if file_name(e) == "tab_slant.tga"]
    return lua, frame, tab, fills, wedges


@check
def an_iron_cast_tab_is_the_small_iron_plate_and_every_other_theme_keeps_the_slanted_tab():
    for pick in IRON:
        lua, frame, tab, fills, wedges = cast_parts(pick)
        assert len(frame) == 1, (pick, "the bar's own small stroke", len(frame))
        assert not wedges, (pick, "a slanted wedge is left on the tab", len(wedges))
        assert len(tab) == 1 and len(fills) == 1, (pick, "the tab is one small fill and one small stroke", len(tab), len(fills))
        line = token(lua, "COLOR_BORDER")
        assert near(tab[0]["vc"], line), (pick, "the tab stroke is the iron line colour", tab[0]["vc"])
        assert all(round(m) == 3 for m in tab[0]["slice"][:4]), (pick, tab[0]["slice"])
        assert (fills[0]["l"], fills[0]["t"], fills[0]["w"], fills[0]["h"]) == (tab[0]["l"], tab[0]["t"], tab[0]["w"], tab[0]["h"]), (pick, "fill and stroke seat together")
        fr, tb = frame[0], tab[0]
        assert fr["l"] <= tb["l"] and tb["l"] + tb["w"] <= fr["l"] + fr["w"], (pick, "the tab stands inside the bar's width")
        meet = tb["t"] - (fr["t"] + fr["h"])
        assert -2.01 <= meet <= 0.01, (pick, "the tab's top line lies on the bar's bottom line, not a gap or a gulf", meet)
    for pick in ("synth", "shades", "ice", "fire", "mini"):
        _, frame, tab, fills, wedges = cast_parts(pick)
        assert len(wedges) == 4 and not tab, (pick, "the slanted tab: two stroke wedges and two fill wedges", len(wedges), len(tab))


# ---- item 4: stroke rings sliced past their art's corner (the Ice ears) ----------------------------------------------------


def region_size(e: dict) -> str:
    w = e["w"] if e.get("w") is not None else e["r"] - e["l"]
    h = e["h"] if e.get("h") is not None else e["b"] - e["t"]
    return f"{w:g}x{h:g}"


def ring_problems(entries: list) -> list:
    out = []
    for e in entries:
        if not e.get("shown", True) or not e.get("file") or not e.get("slice") or not F.RING_FILE.match(file_name(e)):
            continue
        sl = e["slice"]
        sl = min(sl) if isinstance(sl, (list, tuple)) else sl
        need = F.corner_extent(e["file"])
        if sl < need:
            out.append(f'{file_name(e)} sliced at {sl:g} < art corner {need} ({region_size(e)})')
    return out


MAIL_KINDS = ("inbox", "letter", "receipt", "states", "send")
_RING_SCENES: dict = {}


def ring_scenes(pick: str) -> dict:
    if pick not in _RING_SCENES:
        P, T = F.LABELS[pick]
        out = {}
        for name, fn in HUD.SCENES.items():
            out["hud/" + name] = fn(P, T)[1]
        for name, fn in BAGS.SCENES.items():
            out["bags/" + name] = fn(P, T)
        for name in R.SCENES:
            out["rest/" + name] = R.build_scene(name, pick)[1]
        for kind in MAIL_KINDS:
            out["mail/" + kind] = MI.scene(P, kind)[0]
        for name, entries in F.scenes_of(P).items():
            out["final/" + name] = entries
        _RING_SCENES[pick] = out
    return _RING_SCENES[pick]


@check
def every_stroke_ring_of_every_scene_keeps_the_whole_corner_of_its_art_in_every_theme():
    bad = []
    for pick in PICKED:
        for name, entries in ring_scenes(pick).items():
            bad += [f"{pick} {name}: {line}" for line in sorted(set(ring_problems(entries)))]
    assert not bad, "\n" + "\n".join(bad[:16]) + (f"\n... {len(bad)} in all" if len(bad) > 16 else "")


# ---- item 5: the pet handle of the layout editor ---------------------------------------------------------------------------

HANDLE_PROBE = """
UnitAffectingCombat = function() return false end
InCombatLockdown = function() return false end
FS.Layout.petcontainer.noSize = true   -- what PetFrame.lua does: the panel's own size is the handle's
for _, id in ipairs(%s) do
    local L = FS.Layout[id]
    local f = CreateFrame("Frame", nil, UIParent)
    if L and L.noSize then
        if id ~= "petcontainer" then
            f:SetSize(L.w, L.h)
        elseif %s then
            local gw, gh = FS.PetLayout.Grow()
            f:SetSize(L.w + gw, L.h + gh)
        else
            f:SetSize(0, 0)   -- the client's answer for a frame nobody has sized
        end
    end
    if L then FS.Layout.Apply(f, id) end
    -- the recording stub answers a frame with no point at its parent's size; a seated frame answers the size it was given
    if id == "petcontainer" then f:ClearAllPoints() f:SetPoint("CENTER", UIParent, "CENTER", 0, 0) end
end
assert(FS.LayoutEdit.Enter(), "the editor refused to start")
"""


# The client answers the size a frame was given before it is seated; the recording stub answers its parent's. Patched in for a scene
# whose code reads a size at build time (the DONE button's height, at the moment it is skinned).
SIZE_AS_GIVEN = """
local seen = {}
for _, kind in ipairs({ "Frame", "Button" }) do
    local mt = getmetatable(CreateFrame(kind, nil, UIParent))
    if not seen[mt] then
        seen[mt] = true
        local width, height = mt.GetWidth, mt.GetHeight
        mt.GetWidth = function(self) if #self.points == 0 and self.w then return self.w end return width(self) end
        mt.GetHeight = function(self) if #self.points == 0 and self.h then return self.h end return height(self) end
    end
end
"""


def edit_world(pick: str, panel: str, as_given: bool = False):
    """The /fsedit overlay over eight applied pieces. `panel` "none" leaves the pet panel's frame without a size (before PetFrame has
    built it), "real" sizes it as PetFrame does (the layout entry plus PetLayout.Grow). `as_given` answers an unseated frame the size
    it was given, as the client does."""
    w = HS.World(pick)
    w.load(["Modules/Pet/PetLayout", "Core/LayoutEdit"])
    w.swap()
    assert not w.errors, w.errors
    ids = "{" + ",".join(f'"{i}"' for i in F.EDIT_IDS) + "}"
    if as_given:
        w.lua.execute(SIZE_AS_GIVEN)
    w.lua.execute(HANDLE_PROBE % (ids, "true" if panel == "real" else "false"))
    return w


def pet_handle(pick: str, panel: str) -> tuple:
    w = edit_world(pick, panel)
    return tuple(w.lua.execute('local h = FS.LayoutEdit.GetHandle("petcontainer") return h:GetWidth(), h:GetHeight()'))


@check
def the_pet_handle_is_as_big_as_the_pet_panel_in_every_theme():
    for pick in ALL:
        want = (350, 71) if pick in IRON else (348, 68)
        for panel in ("none", "real"):
            got = pet_handle(pick, panel)
            assert got == want, (pick, f"the handle with the panel {panel}", got, want)


# ---- item 6: the pet panel's iron insets in physical pixels ---------------------------------------------------------------

PLAIN_PAD = {"l": 6, "t": 5, "r": 6, "b": 4}
IRON_PX = {"l": 7, "t": 6, "r": 7, "b": 6}


def pad_at(pick: str, physical_h: int) -> tuple:
    """(Pad as a dict, Grow) with the client at `physical_h` pixels high: UIParent is 768 units high (the client's own at scale 1) and
    a unit is physical_h / 768 pixels, so a design pixel (a 1440th of the screen) is physical_h / 1440 of one."""
    w = HS.World(pick)
    w.load(["Modules/Pet/PetLayout"])
    w.swap()
    assert not w.errors, w.errors
    # The stub's UIParent is always 2560 by 1440 (SetSize does not move it), so the two numbers the client answers are set by hand.
    w.lua.execute(f"FS.Layout.Scale = function() return 768 / 1440 end FS.FrameHelpers.PixelsPerUnit = function() return {physical_h} / 768 end")
    pad = {k: float(w.lua.eval(f"FS.PetLayout.Pad().{k}")) for k in "ltrb"}
    gw, gh = w.lua.execute("return FS.PetLayout.Grow()")
    return pad, (float(gw), float(gh))


@check
def the_pet_panels_iron_insets_are_physical_pixels_at_every_screen_height():
    for physical_h in (1080, 1440, 2160):
        k = 1440 / physical_h          # design pixels in one physical pixel
        for pick in ("viking", "runestone"):
            pad, (gw, gh) = pad_at(pick, physical_h)
            for side in "ltrb":
                want = max(PLAIN_PAD[side], IRON_PX[side] * k)
                assert abs(pad[side] - want) < 1e-6, (pick, physical_h, side, pad[side], want)
                if physical_h <= 1440:
                    assert pad[side] / k >= IRON_PX[side] - 1e-6, (pick, physical_h, side, "the pixels the stair needs", pad[side] / k)
            assert abs(gw - (pad["l"] + pad["r"] - 12)) < 1e-6 and abs(gh - (pad["t"] + pad["b"] - 9)) < 1e-6, (pick, physical_h, gw, gh)
        for pick in ("synth", "shades", "ice", "fire", "mini"):
            pad, grow = pad_at(pick, physical_h)
            assert pad == {k_: float(v) for k_, v in PLAIN_PAD.items()} and grow == (0.0, 0.0), (pick, physical_h, pad, grow)


# ---- item 7: a short text button wears the small step plate -----------------------------------------------------------------

def done_button(pick: str) -> list:
    """The DONE button's plate: the cut fill and ring in the editor's top panel to the right of its grid controls (the panel seats the
    button 58 by 18, under the 24 the button is made at)."""
    entries = HS.dump(edit_world(pick, "real", as_given=True).lua, "UIParent")
    return [e for e in shown(entries) if e["t"] < 80 and e["l"] > 1400 and 40 < e["w"] < 100 and e["h"] <= 24
            and file_name(e).startswith(("slice_cut2_outline", "slice_cut2_fill"))]


@check
def the_short_done_button_wears_the_small_step_plate_under_the_stair_themes_and_the_cut_plate_elsewhere():
    for pick in STAIR:
        names = sorted(file_name(e) for e in done_button(pick))
        assert names == ["slice_cut2_fill_c2.tga", "slice_cut2_outline_c2.tga"], (pick, names)
        ring = next(e for e in done_button(pick) if "outline" in file_name(e))
        assert all(round(m) == 3 for m in ring["slice"][:4]), (pick, ring["slice"])
    for pick in ("synth", "shades", "fire", "mini"):
        names = sorted(file_name(e) for e in done_button(pick))
        assert names == ["slice_cut2_fill.tga", "slice_cut2_outline.tga"], (pick, names)


# ---- item 8: the party box glow in Shades ------------------------------------------------------------------------------------

BOX_GLOW = 0.5


@check
def the_party_box_glow_follows_the_themes_glow_scale():
    for pick in ALL:
        lua = B.frames_scene(pick)[0]
        scale = float(lua.eval("(FS.Theme.fx and FS.Theme.fx.glowScale) or 1"))
        glows = [e for e in shown(F.party_entries(pick)) if file_name(e).startswith("slice_cut2_glow")]
        assert glows or pick in IRON or pick == "mini", (pick, "the party row draws a box glow")
        for e in glows:
            assert e["vc"][3] <= BOX_GLOW * scale + 1e-6, (pick, "a glow past the theme's scale", file_name(e), round(e["vc"][3], 4), BOX_GLOW * scale)
    assert any(abs(e["vc"][3] - BOX_GLOW / 3) < 0.01 for e in shown(F.party_entries("shades")) if file_name(e) == "slice_cut2_glow.tga"), \
        "the Shades box edge is a third of the plain glow"


# ---- the files of this pass ----------------------------------------------------------------------------------------------------

CHANGED = (
    "forever-stuwave/Modules/Pet/PetDock.lua", "forever-stuwave/Modules/Pet/PetLayout.lua", "forever-stuwave/Modules/CastBars/CastBars.lua",
    "forever-stuwave/Modules/Skins/Mail.lua", "forever-stuwave/Core/ItemSlotSkins.lua", "forever-stuwave/Core/LayoutEdit.lua",
    "forever-stuwave/Core/ButtonSkins.lua", "forever-stuwave/Modules/UnitFrames/PartyFrames.lua",
    "forever-stuwave/Modules/Bags/Bags.lua", "forever-stuwave/Modules/Pet/PetFrame.lua",
    "tools/assets/generate_shoulder_glow.py", "tools/assets/test_tga_generators.py", "tools/ironlast-harness.py",
)


@check
def no_dash_in_the_files_of_this_pass_and_the_toc_stays_crlf():
    for rel in CHANGED:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for ch, what in ((chr(0x2014), "an em dash"), (chr(0x2013), "an en dash")):
            assert ch not in text, f"{rel} has {what}"
    toc = (ADDON / "forever-stuwave.toc").read_bytes()
    assert toc.count(b"\r\n") == toc.count(b"\n"), "the toc has a bare LF line"


# ---- the item sheets (renders) -------------------------------------------------------------------------------------------------


def tile(im, label: str):
    from PIL import Image, ImageDraw
    out = Image.new("RGBA", (im.width, im.height + 14), (16, 12, 24, 255))
    out.paste(im, (0, 14))
    ImageDraw.Draw(out).text((2, 1), label, fill=(255, 255, 255, 255))
    return out


def shoulder_corner_sheet(labels=("synth", "ice", "fire", "shades", "viking", "runestone")):
    tiles = []
    for label in labels:
        pick, _ = F.LABELS[label]
        _, ents, _ = F.shoulder_scene(pick)
        left, top, _, _, _ = shoulder_layers(pick)
        tiles.append(tile(S.render_region(ents, (int(left) - 12, int(top) - 12, 28, 28), 10).convert("RGBA"), label))
    return S.sheet(tiles, 3)


def mail_sheet(pick: str, prefix: str):
    """The mail send window's buttons and cargo row, enlarged: the Ice ears are at their corners."""
    from PIL import Image
    entries, _ = MI.scene(pick, "send")
    path = PREVIEW_DIR / f"{prefix}-mail-{pick}-full.png"
    MI.render(entries, path, 3)
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    crops = [im.crop((int(w * 0.46), int(h * 0.84), w - int(w * 0.04), int(h * 0.92))),
             im.crop((int(w * 0.08), int(h * 0.575), w - int(w * 0.08), int(h * 0.66))),
             im.crop((int(w * 0.08), int(h * 0.22), int(w * 0.40), int(h * 0.30)))]
    path.unlink()
    return S.sheet([tile(c, pick) for c in crops], 1)


def cast_sheet():
    return F.theme_sheet("cast", ("synth", "viking", "runestone", "ice"), 2)


def edit_sheet():
    """The DONE button and the grid controls beside it, up close, as the client builds them (the button is made 64 by 24 and the panel
    seats it 58 by 18)."""
    tiles = []
    for pick in ("synth", "viking", "runestone", "ice", "fire"):
        ents = HS.dump(edit_world(pick, "real", as_given=True).lua, "UIParent")
        tiles.append(tile(S.render_region(ents, (1300, 24, 230, 44), 4).convert("RGBA"), pick))
    return S.sheet(tiles, 1)


def handle_sheet():
    tiles = []
    for pick in ("synth", "viking", "runestone"):
        w = edit_world(pick, "none")
        ents = HS.dump(w.lua, "UIParent")
        tiles.append(tile(S.render_region(ents, (722, 1080, 390, 100), 2).convert("RGBA"), pick))
    return S.sheet(tiles, 1)


def party_sheet():
    tiles = []
    for label in ("synth", "shades"):
        pick, _ = F.LABELS[label]
        ents = F.party_entries(pick)
        tiles.append(tile(S.render_region(ents, F.bounds_of(ents, 10), 3).convert("RGBA"), label))
    return S.sheet(tiles, 2)


def write_sheets(prefix: str) -> list:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    sheets = {
        f"{prefix}-1-2-shoulder-corner.png": shoulder_corner_sheet,
        f"{prefix}-3-cast-tab.png": cast_sheet,
        f"{prefix}-4-mail-ice.png": lambda: mail_sheet("ice", prefix),
        f"{prefix}-4-mail-fire.png": lambda: mail_sheet("fire", prefix),
        f"{prefix}-5-pet-handle.png": handle_sheet,
        f"{prefix}-7-done-button.png": edit_sheet,
        f"{prefix}-8-party-glow.png": party_sheet,
    }
    out = []
    for name, build in sheets.items():
        path = PREVIEW_DIR / name
        build().save(path)
        out.append(path)
    return out


@check
def an_item_sheet_renders_for_every_item():
    for path in write_sheets("after"):
        assert path.stat().st_size > 2000, path


# ---- main ------------------------------------------------------------------------------------------------------------------------


def main() -> int:
    if "--pins" in sys.argv:
        print(f'    "edit": "{S.scene_sha(F.edit_scene("synth")[1])}",')
        print(f'    "pet panel": "{S.scene_sha(pet_panel_entries("synth"))}",')
        print(f'    "shoulder": "{S.scene_sha(F.shoulder_scene("synth")[1])}",')
        return 0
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
        except (AssertionError, S.LuaError, FileNotFoundError, KeyError, IndexError, ValueError, StopIteration, TypeError) as err:
            import traceback

            text = str(err)[:900] if isinstance(err, AssertionError) else traceback.format_exc()[-1300:]
            print(f"FAIL  {fn.__name__}: {text}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
