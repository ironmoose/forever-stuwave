#!/usr/bin/env python3
"""Checks for the last iron pass (Iron pass 10): the leftovers of the earlier passes, and the audit renders of every theme.

Runs the real Theme / ThemeTokens / ThemeChromeData / ThemeMaterials files and the real module files headless against the
RECORDING stub of the client, through the supports of the earlier passes (tools/ironbars_support.py, tools/ironhud_support.py,
tools/ironbags_support.py, tools/mailiron_support.py on tools/themeiron_support.py: every texture keeps its file, anchors, size,
tint and slice margins; NOT the client). Pins:

  * SYNTHWAVE IS UNTOUCHED: the scenes this pass reaches (the docked class shoulder and the Console it stands on, the controls
    kit's cut plate, the text button, the console keys, the cast bar, the loot plates, the game menu, the party row's laser rails,
    the unit frame) hash to what they drew before this pass
  * A DOCKED CLASS SHOULDER under Viking and Runestone draws ONE stair stroke at its top left, unbroken; the chrome of a docked
    shoulder is the same in every iron theme
  * THE CONTROLS KIT PLATE under the iron themes is one stroke at the iron stair (the ring sliced past the stair, no inner ring),
    in the kit itself, so no skin patches it
  * THE TEXT BUTTON under a picked theme: the iron themes ring it in the line colour with no halo; the others in their own
    tokens, the halo only where the theme keeps a glow (a third of it in Shades)
  * ICE AND FIRE: the cast bar, the loot plates and the party box corners draw clean corners (nothing of the plate art's cap
    outside the stroke)
  * THE CONSOLE KEYS' amber is the theme's gold in a picked theme, the same amber in Synthwave
  * THE LASER RAIL's bloom and spark follow the glow scale (a third in Shades), the same everywhere else
  * THE PET PANEL under Viking and Runestone: the chip and the end buttons clear the stair and the frame line (the panel is 350 by
    71, every other theme 348 by 68, the dock chrome the same size), the chip is the small iron plate, the buttons the small key plate
  * THE GUNSIGHT (the target box and its tags, the cast tile, the KICK tab, the tapes, the class module plate): no Synthwave violet
    fill in a picked theme (the panels follow the bar track), the small tags, tiles and tab wear the small plate under Viking,
    Runestone (the iron border) and Ice (its thin outline) and the cut plate everywhere else, the class module plate is the iron
    plate in the line colour with no glow, and the Synthwave Gunsight builds the same regions it built before (shown ones by the
    scene pin, hidden ones by the built pin)
  * THE LAYOUT EDITOR (/fsedit: the DONE panel, the position panel, the right click menu, the handles and the grid): no Synthwave
    colour under a picked theme, and the three panels are the iron plate under Viking and Runestone
  * the audit: every scene of every pass renders for every theme into debug/iron-final-2026-11-28/

    python3 tools/ironfinal-harness.py          (--pins prints the Synthwave hashes)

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
PREVIEW_DIR = ROOT / "debug" / "iron-final-2026-11-28"


def _load(name: str, file: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


B = _load("ironbars_support", "ironbars_support.py")      # keys, stance, console, shoulder, unit frame and party row scenes
S = B.S                                                    # the recorder, the dump, the compositor
HS = _load("ironhud_support", "ironhud_support.py")        # the HUD and skin scenes (module_scene builds any file over faked frames)
R = _load("ironrest_support", "ironrest_support.py")        # the pet panel scene (the Style tab's preview, built by the real PetFrame)
TI = _load("themeiron_harness", "themeiron-harness.py")     # stair_clear: the stair and frame line clearance rule
TM = S.TM
TT = S.TT

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


IRON = B.IRON
PICKS = B.PICKS
OTHERS = B.OTHERS
EPS = 1e-6
name_of = B.name_of

# What Synthwave drew before this pass (themeiron_support.scene_sha of each scene: every shown region in draw order with its
# file, colour, tint, anchors, size, margins and text).
SYNTH_PINS = {
    "plates": "a25c2c113078e05406f95542202b284a0b3f26526faf95a1dc820074f8132b45",
    "text buttons": "44d31e05339042b56a647a4080f7fae31a73e3c4dd4c162ba97d42f1509b95e7",
    "text buttons hovered": "399d845c8fe1043736883a5e15961090a0f9318d9f85ff48c4668eac33ceae89",
    "keys": "d3cac0fc7b66c79f265f65e3fa5522196604a419f0dc917fa64b88b934a8d9b4",
    "keys hovered": "d16de382881a4087d0a5e543c124fdab24dfcaa3f494b923bc181be6c8b2bccd",
    "cast bar": "ca976d61d5fda2e205afac17f2b4406729b0d09ba8a3f4ac58a2e2421ec66291",
    "loot": "98318eee9cc02b5daab05dca35bc32053dd779428295a693819c39092131ea9b",
    "menu": "b94355d4f1516f424c11c56a450e83b8680d96e4a317f749897a092c16248797",
    "gunsight": "a3bf94f71e8ca0acdf4198bfbc0f79183a520ee3f5d569e6cb1aed771daf16f6",  # every region draws as before; the horizon lines sit under their own side
    "console": "f20e5756730a0a70d53920cc58ae2bcbf7c905d1d2297128a0acaf24ea81f9ad",
    "class shoulder": "89397ea61a81a0d4a4d103e558989c3528a648997edb1fb42daccc47a3c5deca",
    "unit frame": "b8e61c4f4cdb0d85e78e60458d0b35970d70bfb5d4a897b9bcc6970046e61039",
    "party row": "9a653e027bd43172928de4744cde0cb3455da14e914f3346c3ca700549acdfa9",
}


GUNSIGHT_BUILT_PIN = "baf5b856bbf5c137913e16abb683ed82bc6bcdbe6162f1c57751daaf58170a11"  # 2026-12-01: plate inner pad


# ---- scenes ----------------------------------------------------------------------------------------------------------------

PLATE_AFTER = r"""
PLATES = __fake("Frame", nil, nil, 0, 0, 340, 150)
local Kit = FS.ControlKit
local rows = { { 3, 40, 26, 1 }, { 4, 110, 34, 1 }, { 6, 200, 46, 2 }, { 2, 60, 20, 2 } }
local x, y = 10, 10
for i, r in ipairs(rows) do
    local host = __fake("Frame", nil, PLATES, x, y, r[2], r[3])
    local plate = Kit.Plate(host, r[1], r[2], r[3])
    Kit.PaintPlate(plate, Theme.COLOR_CTRL_INK, 1, Theme.COLOR_BORDER, 1, r[4])
    PLATES["p" .. i] = plate
    y = y + r[3] + 8
    if i == 3 then x, y = 230, 10 end
end
"""


def plate_scene(pick: str, toggles: dict | None = None):
    """Four of the controls kit's cut plates (chamfers 3, 4, 6 and 2, a one and a two pixel edge): (lua, entries, rect)."""
    return HS.module_scene(pick, toggles, [], "", "", "PLATES", (0, 0, 340, 150), PLATE_AFTER)


TEXTBTN_AFTER = r"""
BUTTONS = __fake("Frame", nil, nil, 0, 0, 250, 130)
for i, acc in ipairs({ "violet", "cyan", "pink" }) do
    local b = __fake("Button", "TextBtn" .. i, BUTTONS, 20, 10 + (i - 1) * 38, 200, 30)
    b.label = b:CreateFontString(nil, "ARTWORK")
    b.label:SetText(acc)
    b.label:SetPoint("CENTER", b, "CENTER", 0, 0)
    function b:GetFontString() return self.label end
    FS.ButtonSkins.SkinTextButton(b, { accent = acc })
end
"""


def textbutton_scene(pick: str, toggles: dict | None = None, hover: bool = False):
    """Three text buttons (the violet, cyan and pink accents) skinned by the real ButtonSkins: (lua, entries, rect)."""
    after = TEXTBTN_AFTER + ("__run(_G.TextBtn1, 'OnEnter') __run(_G.TextBtn3, 'OnEnter') __run(_G.TextBtn3, 'OnMouseDown')" if hover else "")
    return HS.module_scene(pick, toggles, [], "", "", "BUTTONS", (0, 0, 250, 130), after)


def shoulder_scene(pick: str):
    """The Console and the docked class shoulder on it (tools/ironbars_support): (lua, entries of both, shoulder entries)."""
    lua, con, sh = B.console_scene(pick)
    return lua, con + sh, sh


GUNSIGHT_FILES = (
    "Core/ChevronCastBar", "Modules/CastBars/CastBars", "Modules/CombatHud/HudSpells", "Modules/CombatHud/HudProfiles",
    "Modules/CombatHud/HudLogic", "Modules/CombatHud/Gunsight", "Modules/CombatHud/GunsightAreas", "Modules/CombatHud/GunsightFrame",
    "Modules/CombatHud/GunsightBoxes", "Modules/CombatHud/GunsightTape", "Modules/CombatHud/GunsightTags",
    "Modules/CombatHud/GunsightMyBuffs",
)
GUNSIGHT_PRE = """
function UnitClass() return "Shaman", "SHAMAN" end
function UnitExists(u) return u == "player" or u == "target" end
function UnitName(u) return u == "target" and "Falkor" or "Stu" end
function UnitHealth() return 80 end
function UnitHealthMax() return 100 end
function UnitLevel() return 22 end
function UnitCanAttack() return true end
function UnitIsDead() return false end
RegisterUnitWatch = function() end
FS.HasTarget = function() return true end
"""
GUNSIGHT_CLASS = """
FS.GunsightAreas.RegisterModule("class", { classes = { "SHAMAN" }, build = function(host)
    local f = CreateFrame("Frame", nil, host) f:SetAllPoints(host) return f end, seat = function() end })
"""
_GUNSIGHT: dict = {}


def built_sha(entries: list) -> str:
    """The hash of every region a scene BUILT, hidden ones too (the cast tile, the KICK tab and the proc icons wait for a cast):
    kind, file, tint, colour, layer, seat, size and slice margins in build order. scene_sha pins only what is shown."""
    import hashlib
    h = hashlib.sha256()
    for e in entries:
        row = (e["kind"], file_name(e), [round(v, 4) for v in (e.get("vc") or [])], [round(v, 4) for v in (e.get("color") or [])],
               e.get("layer"), round(e["l"], 2), round(e["t"], 2), round(e["w"] or 0, 2), round(e["h"] or 0, 2), e.get("slice"))
        h.update(repr(row).encode())
    return h.hexdigest()


def gunsight_scene(pick: str, toggles: dict | None = None):
    """The Gunsight (frame, tapes, both boxes, the tags, the class module plate) built by the real files on a shown target:
    (lua, every entry (hidden ones too), the rect the shown ones cover). The cast tile, the KICK tab and the proc icons are built
    and hidden until a cast, so their regions are in the entries with their seat."""
    key = (pick, tuple(sorted((toggles or {}).items())))
    if key not in _GUNSIGHT:
        w = HS.World(pick, toggles)
        w.lua.execute(GUNSIGHT_PRE)
        w.load(list(GUNSIGHT_FILES))
        w.swap()
        w.lua.execute(GUNSIGHT_CLASS)
        w.lua.execute("__fire('PLAYER_LOGIN') __fire('PLAYER_ENTERING_WORLD') __fire('PLAYER_TARGET_CHANGED')")
        entries = HS.dump(w.lua, "UIParent")
        sh = [e for e in entries if e["shown"] and e["w"] and e["h"] and e["w"] < 2000]
        x0, y0 = min(e["l"] for e in sh), min(e["t"] for e in sh)
        x1, y1 = max(e["l"] + e["w"] for e in sh), max(e["t"] + e["h"] for e in sh)
        _GUNSIGHT[key] = (w.lua, entries, (int(x0) - 6, int(y0) - 6, int(x1 - x0) + 12, int(y1 - y0) + 12))
    return _GUNSIGHT[key]


EDIT_IDS = ("player", "target", "chat", "minimap", "party", "action", "petcontainer", "tooltip")
_EDIT: dict = {}


def edit_scene(pick: str, toggles: dict | None = None):
    """The /fsedit overlay built by the real LayoutEdit.lua over eight applied pieces, the target selected and its right click menu
    open: (lua, every entry, None). The DONE panel is at the top of the screen, the position panel under it, the menu at the cursor."""
    key = (pick, tuple(sorted((toggles or {}).items())))
    if key not in _EDIT:
        w = HS.World(pick, toggles)
        w.load(["Core/LayoutEdit"])
        w.swap()
        assert not w.errors, w.errors
        ids = "{" + ",".join(f'"{i}"' for i in EDIT_IDS) + "}"
        w.lua.execute(
            """
            UnitAffectingCombat = function() return false end
            InCombatLockdown = function() return false end
            for _, id in ipairs(%s) do
                local L = FS.Layout[id]
                local f = CreateFrame("Frame", nil, UIParent)
                if L and L.noSize then f:SetSize(L.w, L.h) end
                if L then FS.Layout.Apply(f, id) end
            end
            assert(FS.LayoutEdit.Enter(), "the editor refused to start")
            FS.LayoutEdit.Select("target")
            FS.LayoutEdit.OpenMenu("target")
            """ % ids
        )
        _EDIT[key] = (w.lua, HS.dump(w.lua, "UIParent"), None)
    return _EDIT[key]


SCENES = {
    # name: (builder(pick) -> (lua, entries, ...), region (l, t, w, h), zoom) for the audit sheets
    "keys": (lambda p: HS.keys_scene(p), None, 3),
    "keys_hover": (lambda p: HS.keys_scene(p, hover="f"), None, 3),
    "cast": (lambda p: HS.cast_scene(p), None, 3),
    "loot": (lambda p: HS.loot_scene(p), None, 2),
    "menu": (lambda p: HS.menu_scene(p), None, 2),
    "plates": (lambda p: plate_scene(p), (0, 0, 340, 150), 4),
    "textbuttons": (lambda p: textbutton_scene(p), (0, 0, 250, 130), 4),
    "textbuttons_hover": (lambda p: textbutton_scene(p, hover=True), (0, 0, 250, 130), 4),
    "gunsight": (lambda p: gunsight_scene(p), (1000, 500, 830, 490), 1),
    "edit_panel": (lambda p: edit_scene(p), (1060, 0, 460, 70), 3),
    "edit_position": (lambda p: edit_scene(p), (270, 1450, 400, 70), 3),
    "edit_menu": (lambda p: edit_scene(p), (1240, 700, 260, 160), 3),
}


def pin_scenes(pick: str) -> dict:
    """The scenes the pins and checks read, by name, for one theme: the recorded entries."""
    out = {}
    out["plates"] = plate_scene(pick)[1]
    out["text buttons"] = textbutton_scene(pick)[1]
    out["text buttons hovered"] = textbutton_scene(pick, hover=True)[1]
    out["keys"] = HS.keys_scene(pick)[1]
    out["keys hovered"] = HS.keys_scene(pick, hover="f")[1]
    out["cast bar"] = HS.cast_scene(pick)[1]
    out["loot"] = HS.loot_scene(pick)[1]
    out["menu"] = HS.menu_scene(pick)[1]
    out["gunsight"] = gunsight_scene(pick)[1]
    _, out["console"], out["class shoulder"] = B.console_scene(pick)
    _, out["unit frame"], out["party row"], _, _ = B.frames_scene(pick)
    return out


_CACHE: dict = {}


def scenes_of(pick: str) -> dict:
    if pick not in _CACHE:
        _CACHE[pick] = pin_scenes(pick)
    return _CACHE[pick]


# ---- rendering -------------------------------------------------------------------------------------------------------------

LABELS = {"synth": ("synth", None), "viking": ("viking", None), "runestone": ("runestone", None), "classic": ("classic", None), "keep": ("keep", None), "tome": ("tome", None), "shades": ("shades", None),
          "ice": ("ice", None), "fire": ("fire", None), "mini": ("mini", None), "minisq": ("mini", {"square": True})}


def shown(entries: list) -> list:
    return [e for e in entries if e["shown"]]


def bounds_of(entries: list, pad: int = 8) -> tuple:
    sh = [e for e in shown(entries) if e["w"] and e["h"]]
    x0, y0 = min(e["l"] for e in sh), min(e["t"] for e in sh)
    x1, y1 = max(e["l"] + e["w"] for e in sh), max(e["t"] + e["h"] for e in sh)
    return (int(x0) - pad, int(y0) - pad, int(x1 - x0) + 2 * pad, int(y1 - y0) + 2 * pad)


def render_scene(name: str, label: str):
    """One scene of the registry under one theme label, as an image (the whole scene unless the registry names a region)."""
    build, region, zoom = SCENES[name]
    pick, toggles = LABELS[label]
    res = build(pick) if toggles is None else build_toggled(name, pick, toggles)
    entries = res[1]
    rect = region or (res[2] if len(res) > 2 and isinstance(res[2], tuple) else bounds_of(entries))
    return S.render_region(entries, tuple(int(v) for v in rect), zoom).convert("RGBA")


def build_toggled(name: str, pick: str, toggles: dict):
    """A registry scene under a theme with toggles (the square Minimalist): the builders that take them."""
    table = {
        "keys": lambda: HS.keys_scene(pick, toggles), "keys_hover": lambda: HS.keys_scene(pick, toggles, hover="f"),
        "cast": lambda: HS.cast_scene(pick, toggles), "loot": lambda: HS.loot_scene(pick, toggles),
        "menu": lambda: HS.menu_scene(pick, toggles), "plates": lambda: plate_scene(pick, toggles),
        "textbuttons": lambda: textbutton_scene(pick, toggles),
        "textbuttons_hover": lambda: textbutton_scene(pick, toggles, hover=True),
        "gunsight": lambda: gunsight_scene(pick, toggles),
        "edit_panel": lambda: edit_scene(pick, toggles), "edit_position": lambda: edit_scene(pick, toggles),
        "edit_menu": lambda: edit_scene(pick, toggles),
    }
    return table[name]()


def theme_sheet(name: str, labels=tuple(LABELS), columns: int = 2):
    """One scene under several themes, labelled, side by side."""
    from PIL import Image, ImageDraw
    tiles = []
    for label in labels:
        im = render_scene(name, label)
        tile = Image.new("RGBA", (im.width, im.height + 14), (16, 12, 24, 255))
        tile.paste(im, (0, 14))
        ImageDraw.Draw(tile).text((2, 1), label, fill=(255, 255, 255, 255))
        tiles.append(tile)
    return S.sheet(tiles, columns)


# ---- checks ----------------------------------------------------------------------------------------------------------------

ALL = ("synth", "viking", "runestone", "classic", "keep", "tome", "shades", "ice", "fire", "mini")
PICKED = ALL[1:]
WIDE = ("viking", "runestone", "classic", "keep", "tome", "ice", "fire")          # the themes whose stroke art reaches one texel past its chamfer
STAIR = ("viking", "runestone", "ice")                 # the themes that step all four corners
AMBER = (1.0, 0xB6 / 255, 0x48 / 255)


def file_name(entry: dict) -> str:
    return (entry.get("file") or "").replace("\\", "/").split("/")[-1]


def near(a, b, eps: float = 1e-3) -> bool:
    return bool(a) and bool(b) and all(abs(x - y) < eps for x, y in zip(a[:3], b[:3]))


def token(lua, name: str) -> list:
    return [lua.eval(f"FS.Theme.{name}[{i}]") for i in (1, 2, 3)]


_EXTENT: dict = {}
FAINT = 64   # an alpha of 64 or less is the soft tail of an anti-aliased diagonal (Synthwave's c6 outline has a 21), not a column of art


def corner_extent(path: str) -> int:
    """How far from its corner a baked ring's art leaves the straight edge: the most of the four corners, in texels (the first
    column and row from the corner that differ from the plain edge, counted to the last one that does)."""
    if path not in _EXTENT:
        from PIL import Image
        im = Image.open(TM.on_disk(path)).convert("RGBA")
        w, h = im.size
        best = 0
        for flip_x in (False, True):
            for flip_y in (False, True):
                c = im
                if flip_x:
                    c = c.transpose(Image.FLIP_LEFT_RIGHT)
                if flip_y:
                    c = c.transpose(Image.FLIP_TOP_BOTTOM)
                px = c.load()
                mx, my = w // 2, h // 2
                for x in range(mx):
                    if [px[x, y][3] > FAINT for y in range(h // 2)] != [px[mx, y][3] > FAINT for y in range(h // 2)]:
                        best = max(best, x + 1)
                for y in range(my):
                    if [px[x, y][3] > FAINT for x in range(w // 2)] != [px[x, my][3] > FAINT for x in range(w // 2)]:
                        best = max(best, y + 1)
        _EXTENT[path] = best
    return _EXTENT[path]


RING_FILE = re.compile(r"^slice_cut2_(outline|border)(_c\d+)?\.tga$")


def rings_of(entries: list) -> list:
    """The nine-sliced stroke rings a scene draws: shown, sliced, one of the baked outline or border files."""
    return [e for e in shown(entries) if e["slice"] and RING_FILE.match(file_name(e))]


def short_ring(entries: list) -> list:
    out = []
    for e in rings_of(entries):
        need = corner_extent(e["file"])
        if min(e["slice"]) < need:
            out.append(f'{file_name(e)} sliced at {min(e["slice"])} < art corner {need} ({e["w"]:g}x{e["h"]:g} at {e["l"]:g},{e["t"]:g})')
    return out


def party_entries(pick: str) -> list:
    _, _, party, _, _ = B.frames_scene(pick)
    return party


@check
def synthwave_draws_every_scene_it_drew_before():
    sc = scenes_of("synth")
    for name, want in SYNTH_PINS.items():
        got = S.scene_sha(sc[name])
        assert got == want, f"synth: the {name} scene moved ({got})"


@check
def a_stroke_ring_is_sliced_past_the_whole_corner_of_its_art():
    """The engine draws a sliced texel one pixel each; art that leaves the straight edge past the margin has its last column or
    row stretched along the side, the chunky cap. Every ring of every scene of every theme keeps its whole corner."""
    bad = []
    for pick in PICKED:
        for name, entries in scenes_of(pick).items():
            bad += [f"{pick} {name}: {line}" for line in short_ring(entries)]
    assert not bad, "\n" + "\n".join(bad[:14]) + (f"\n... {len(bad)} in all" if len(bad) > 14 else "")


@check
def synthwave_builds_every_gunsight_region_it_built_before():
    _, entries, _ = gunsight_scene("synth")
    got = built_sha(entries)
    assert got == GUNSIGHT_BUILT_PIN, f"synth: the Gunsight's built regions moved ({got})"


@check
def synthwave_rings_keep_their_margin():
    for name, entries in scenes_of("synth").items():
        for e in rings_of(entries):
            assert min(e["slice"]) == max(e["slice"]) and min(e["slice"]) <= 6, (name, file_name(e), e["slice"])


def corner_mask(entries: list, left: float, top: float, size: int):
    from PIL import Image
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    TM.draw_entries(canvas, entries, -left, -top, 1)
    px = canvas.load()
    return {(x, y) for y in range(size) for x in range(size) if px[x, y][3] > 0}


@check
def a_docked_shoulder_draws_one_unbroken_stair_stroke_at_its_top_left():
    from PIL import Image
    for pick in STAIR:
        _, _, sh = shoulder_scene(pick)
        piece = next(e for e in shown(sh) if file_name(e) == "border_cut_c6_t1.tga")
        stroke = [e for e in shown(sh) if e["layer"] == "BORDER"]
        art = Image.open(TM.on_disk(piece["file"])).convert("RGBA").load()
        want = {(x, y) for y in range(8) for x in range(8) if art[x, y][3] > 0}
        got = corner_mask(stroke, piece["l"], piece["t"], 8)
        assert got == want, f"{pick}: the stroke's top left is not the stair, missing {sorted(want - got)} extra {sorted(got - want)}"


@check
def the_controls_kit_plate_is_one_stroke_in_the_iron_themes_and_clean_in_the_rest():
    for pick in ("viking", "runestone"):
        lua, entries, _ = plate_scene(pick)
        rings = [e for e in rings_of(entries) if e["l"] < 100]
        assert len(rings) == 3, (pick, "one ring per plate in the left column, no inner ring", [(file_name(e), e["l"], e["t"]) for e in rings])
    for pick in WIDE:
        _, entries, _ = plate_scene(pick)
        for e in rings_of(entries):
            assert min(e["slice"]) >= corner_extent(e["file"]), (pick, file_name(e), e["slice"])
    for rel in ("Modules/Skins/Loot.lua", "Modules/Skins/HudAlerts.lua", "Modules/Skins/LootRolls.lua"):
        text = (ADDON / rel).read_text(encoding="utf-8")
        assert "SeatIron" not in text, f"{rel} still patches the kit's plate"


def ring_and_halo(entries: list) -> tuple:
    """(ring entries, halo entries) of the three text buttons: the outline files and the glow files they draw."""
    rings = [e for e in shown(entries) if RING_FILE.match(file_name(e)) and "outline" in file_name(e)]
    halos = [e for e in entries if e["slice"] and file_name(e).startswith("slice_cut2_glow")]
    return rings, halos


@check
def a_text_button_wears_the_line_colour_and_no_halo_under_iron_and_its_tokens_elsewhere():
    for pick in ("viking", "runestone"):
        lua, entries, _ = textbutton_scene(pick)
        line = token(lua, "COLOR_BORDER")
        rings, halos = ring_and_halo(entries)
        assert len(rings) == 3, (pick, len(rings))
        for e in rings:
            assert near(e["vc"], line), (pick, "ring is not the line colour", e["vc"])
        for e in halos:
            assert not e["shown"] or (e["vc"] or [0, 0, 0, 1])[3] * (e["alpha"] if e["alpha"] is not None else 1) < EPS, (pick, "a halo is drawn", e["vc"])
    for pick in ("shades", "ice", "fire", "mini"):
        lua, entries, _ = textbutton_scene(pick)
        want = [token(lua, "COLOR_BORDER"), token(lua, "COLOR_POWER"), token(lua, "COLOR_HEALTH")]
        rings, halos = ring_and_halo(entries)
        rings.sort(key=lambda e: e["t"])
        assert [near(e["vc"], w) for e, w in zip(rings, want)] == [True] * 3, (pick, [e["vc"] for e in rings], want)
        glow_on = bool(lua.eval("FS.Theme.FxOn('glow')"))
        scale = lua.eval("(FS.Theme.fx and FS.Theme.fx.glowScale) or 1")
        live = [e for e in halos if e["shown"]]
        assert bool(live) == glow_on, (pick, "halo shown", bool(live), "glow", glow_on)
        for e in live:
            assert abs(e["vc"][3] - 0.35 * scale) < 1e-6, (pick, "halo alpha", e["vc"][3], 0.35 * scale)


@check
def the_text_button_hover_follows_the_same_rules():
    for pick in ("viking", "runestone"):
        lua, entries, _ = textbutton_scene(pick, hover=True)
        line = token(lua, "COLOR_BORDER")
        rings, halos = ring_and_halo(entries)
        for e in rings:
            assert near(e["vc"], line), (pick, "hovered ring", e["vc"])
        for e in halos:
            assert not e["shown"] or (e["vc"] or [0, 0, 0, 1])[3] < EPS, (pick, "hovered halo")


@check
def ice_and_fire_cast_loot_and_party_plates_draw_clean_corners():
    for pick in ("ice", "fire"):
        for label, entries in (("cast bar", scenes_of(pick)["cast bar"]), ("loot", scenes_of(pick)["loot"]),
                               ("party row", scenes_of(pick)["party row"]), ("unit frame", scenes_of(pick)["unit frame"])):
            bad = short_ring(entries)
            assert not bad, (pick, label, bad[:3])


@check
def the_console_keys_amber_is_the_themes_gold_in_a_picked_theme():
    syn_amber = syn_gold = 0
    lua, ents, _ = HS.keys_scene("synth")
    gold = token(lua, "COLOR_GOLD")
    for e in shown(ents):
        syn_amber += near(e["vc"], AMBER) or near(e.get("color"), AMBER) or near(e.get("tcolor"), AMBER)
        syn_gold += near(e["vc"], gold) or near(e.get("color"), gold) or near(e.get("tcolor"), gold)
    assert syn_amber >= 2, "Synthwave draws its amber keys"
    for pick in PICKED:
        lua, ents, _ = HS.keys_scene(pick)
        gold = token(lua, "COLOR_GOLD")
        own = {tuple(round(v, 3) for v in c) for c in HS.theme_colours(pick)}
        n_gold = sum(1 for e in shown(ents) if near(e["vc"], gold) or near(e.get("color"), gold) or near(e.get("tcolor"), gold))
        assert n_gold >= syn_gold + syn_amber, (pick, "the procs and quests keys are not the theme's gold", n_gold)
        if tuple(round(v, 3) for v in AMBER) not in own:
            n_amber = sum(1 for e in shown(ents) if near(e["vc"], AMBER) or near(e.get("color"), AMBER) or near(e.get("tcolor"), AMBER))
            assert n_amber == 0, (pick, "synth amber is left on the keys", n_amber)


@check
def a_laser_rails_bloom_and_spark_follow_the_glow_scale():
    for pick in ALL:
        lua, _, party, _, _ = B.frames_scene(pick)
        scale = lua.eval("(FS.Theme.fx and FS.Theme.fx.glowScale) or 1")
        if pick in ("viking", "runestone", "classic", "keep", "tome"):
            scale = 0   # the iron plates draw no blooms: the rail's tip read as a white blob on Viking (live 2026-11-29)
        for e in shown(party):
            name = file_name(e)
            if name == "glow_round.tga" and e["layer"] == "OVERLAY" and e["w"] == 16:
                assert abs(e["vc"][3] - 0.9 * scale) < 1e-6, (pick, "spark alpha", e["vc"][3])
            if name == "glow_edge.tga" and e["h"] == 4 and e["vc"] and abs(e["vc"][3] - 0.45) < 1e-6 + 0.45 * (1 - scale) + (1e-6 if scale == 0 else 0):
                assert abs(e["vc"][3] - 0.45 * scale) < 1e-6, (pick, "bloom alpha", e["vc"][3])



def pet_entries(pick: str) -> list:
    _, entries, errors, failure = R.build_scene("pet", pick)
    assert not errors and not failure, (pick, errors, failure)
    return entries


def pet_parts(entries: list) -> tuple:
    """(panel rect, chip rect or None, the button plates' rects) of the pet panel scene."""
    ring = next(e for e in shown(entries) if file_name(e) == "slice_cut2_border_c6.tga")
    panel = (ring["l"], ring["t"], ring["w"], ring["h"])
    face = next(e for e in shown(entries) if file_name(e) == "Ability_Hunter_BeastCall")
    chip = (face["l"] - 2, face["t"] - 2, face["w"] + 4, face["h"] + 4)
    plates = [(e["l"], e["t"], e["w"], e["h"]) for e in shown(entries) if file_name(e) in ("slice_cut2_button.tga", "slice_cut2_button_c2.tga")]
    return panel, chip, plates


@check
def an_iron_pet_panels_chip_and_end_buttons_clear_the_stair_and_the_frame_line():
    for pick in IRON:
        panel, chip, plates = pet_parts(pet_entries(pick))
        assert len(plates) >= 6, (pick, "the button row is built", len(plates))
        ok, gaps = TI.stair_clear(chip, panel)
        assert ok, (pick, "the chip sits in the stair cell or on the frame line", gaps)
        for rect in (min(plates, key=lambda r: r[0]), max(plates, key=lambda r: r[0])):
            ok, gaps = TI.stair_clear(rect, panel)
            assert ok, (pick, "an end button sits in the stair cell or on the frame line", rect, gaps)
        row = [r for r in plates if abs(r[1] - plates[0][1]) < 1]
        for rect in row:
            ok, gaps = TI.stair_clear(rect, panel)
            assert ok, (pick, "a button too close to the frame line", rect, gaps)


@check
def an_iron_pet_panels_chip_wears_the_small_iron_plate():
    for pick in IRON:
        entries = pet_entries(pick)
        _, chip, _ = pet_parts(entries)
        fills = [e for e in shown(entries) if file_name(e) == "slice_cut2_fill_c2.tga" and (e["l"], e["t"], e["w"], e["h"]) == chip]
        strokes = [e for e in shown(entries) if file_name(e) == "slice_cut2_border_c2.tga" and (e["l"], e["t"], e["w"], e["h"]) == chip]
        assert len(fills) == 1 and len(strokes) == 1, (pick, "the chip is one small fill and one small stroke", len(fills), len(strokes))
        assert all(round(m) == 3 for m in strokes[0]["slice"][:4]), (pick, strokes[0]["slice"])
        square = [e for e in shown(entries) if (e["l"], e["t"], e["w"], e["h"]) == chip and file_name(e) == "" and e.get("color")]
        assert not square, (pick, "no square plate or edge lines under the chip", len(square))
    for pick in ("synth", "shades", "ice", "fire", "mini"):
        entries = pet_entries(pick)
        assert not [e for e in shown(entries) if file_name(e).endswith("_c2.tga")], (pick, "the small plate is the iron themes' own")


@check
def an_iron_pet_panels_buttons_wear_the_small_key_plate_like_every_other_key():
    for pick in IRON:
        entries = pet_entries(pick)
        _, _, plates = pet_parts(entries)
        faces = [e for e in shown(entries) if file_name(e) == "slice_cut2_button_c2.tga"]
        assert len(faces) == len(plates) >= 6, (pick, "every button face is the small plate", len(faces), len(plates))
        assert not [e for e in shown(entries) if file_name(e) == "slice_cut2_button.tga"], (pick, "a 6 pixel stair face is left")
        corners = [e for e in shown(entries) if file_name(e) == "m_key_corner.tga"]
        assert len(corners) == len(faces), (pick, "the key's decorated corners on each button", len(corners))
    for pick in ("synth", "shades", "ice", "fire", "mini"):
        entries = pet_entries(pick)
        assert not [e for e in shown(entries) if file_name(e) in ("slice_cut2_button_c2.tga", "m_key_corner.tga")], pick


@check
def an_iron_pet_panel_is_as_big_as_its_dock_chrome_and_every_other_theme_keeps_348_by_68():
    for pick in ALL:
        lua, _, _, _ = R.build_scene("pet", pick)
        gw, gh = lua.eval("FS.PetLayout.Grow()")
        want = (2, 3) if pick in IRON else (0, 0)
        assert (gw, gh) == want, (pick, gw, gh)
        for docked in (True, False):
            w, h = lua.eval(f"FS.PetFrame.Plan({'true' if docked else 'false'}, true).panelW"), lua.eval(f"FS.PetFrame.Plan({'true' if docked else 'false'}, true).panelH")
            assert (w, h) == (348 + want[0], 68 + want[1]), (pick, docked, w, h)
        # the dock chrome (a shoulder built once at the panel's size) is the size the panel is seated at
        sw, sh = lua.execute(
            'local c = CreateFrame("Frame", "FSPetDockProbe", UIParent) c:SetSize(348, 68) FS.PetDock.Build(c) '
            'local s = FS.PetDock._shoulder() return s.W, s.H')
        assert (sw, sh) == (348 + want[0], 68 + want[1]), (pick, "the dock chrome", sw, sh)

VIOLET = (13 / 255, 6 / 255, 32 / 255)     # Synthwave's panel ground, the literal the Gunsight kept in every theme
SMALL = 37                                  # a Gunsight plate narrower than this and under 150 long is a tag, a tile or a tab (the tapes are 38 wide, the cast bar 262 long)


def plate_files(entries: list, names: tuple) -> list:
    """Every entry (shown or not: the tile, the tab and the proc icons are built hidden until their cast) drawing one of the files."""
    return [e for e in entries if file_name(e) in names and e["w"] and e["h"]]


@check
def the_gunsight_keeps_no_synthwave_violet_in_a_picked_theme():
    lua, entries, _ = gunsight_scene("synth")
    syn = [e for e in plate_files(entries, ("slice_cut2_fill.tga", "slice_cut2_fill_c4.tga")) if near(e["vc"], VIOLET)]
    assert len(syn) >= 4, ("Synthwave draws its violet panels", len(syn))
    for pick in PICKED:
        lua, entries, _ = gunsight_scene(pick)
        left = [(file_name(e), round(e["w"]), round(e["h"]), [round(v, 2) for v in e["vc"]]) for e in entries
                if e["w"] and e["h"] and near(e["vc"], VIOLET, 0.004)]
        assert not left, (pick, "synth violet on the Gunsight", left[:4])
        track = token(lua, "COLOR_BAR_TRACK")
        fills = [e for e in plate_files(entries, ("slice_cut2_fill.tga", "slice_cut2_fill_c2.tga", "slice_cut2_fill_c4.tga"))
                 if e["w"] > 30 and e["vc"][3] < 0.99]
        assert fills and all(near(e["vc"], track, 0.006) or e["vc"][3] > 0.9 for e in fills), (pick, "panels follow the bar track")


@check
def a_small_gunsight_plate_is_the_small_plate_under_the_stair_themes_and_the_cut_plate_elsewhere():
    for pick in IRON:
        _, entries, _ = gunsight_scene(pick)
        big = [(file_name(e), round(e["w"]), round(e["h"])) for e in plate_files(entries, ("slice_cut2_fill.tga", "slice_cut2_outline.tga"))
               if min(e["w"], e["h"]) < SMALL and max(e["w"], e["h"]) < 150]
        assert not big, (pick, "a tag, tile or tab on the 6 pixel stair", big[:5])
        fills = plate_files(entries, ("slice_cut2_fill_c2.tga",))
        assert len(fills) >= 7, (pick, "level, health, target of target, class badge, cast tile (two), KICK tab", len(fills))
        for f in fills:
            rect = (f["l"], f["t"], f["w"], f["h"])
            strokes = [e for e in plate_files(entries, ("slice_cut2_border_c2.tga",)) if (e["l"], e["t"], e["w"], e["h"]) == rect]
            assert strokes, (pick, "a small plate with no small stroke", rect)
            assert all(round(m) == 3 for e in strokes for m in e["slice"][:4]), (pick, [e["slice"] for e in strokes])
    # Ice steps its corners too: its own fill and thin outline at the same step, not the iron border
    _, entries, _ = gunsight_scene("ice")
    big = [(file_name(e), round(e["w"]), round(e["h"])) for e in plate_files(entries, ("slice_cut2_fill.tga", "slice_cut2_outline.tga"))
           if min(e["w"], e["h"]) < SMALL and max(e["w"], e["h"]) < 150]
    assert not big, ("ice", "a tag, tile or tab on the 6 pixel stair", big[:5])
    fills = plate_files(entries, ("slice_cut2_fill_c2.tga",))
    assert len(fills) >= 7, ("ice", len(fills))
    assert not plate_files(entries, ("slice_cut2_border_c2.tga",)), ("ice", "the heavy iron border is the iron themes' own")
    for f in fills:
        rect = (f["l"], f["t"], f["w"], f["h"])
        rings = [e for e in plate_files(entries, ("slice_cut2_outline_c2.tga",)) if (e["l"], e["t"], e["w"], e["h"]) == rect]
        assert rings and all(round(m) == 3 for e in rings for m in e["slice"][:4]), ("ice", rect, [e["slice"] for e in rings])
    for pick in ("synth", "shades", "fire", "mini"):
        _, entries, _ = gunsight_scene(pick)
        assert not plate_files(entries, ("slice_cut2_fill_c2.tga", "slice_cut2_border_c2.tga", "slice_cut2_outline_c2.tga")), (pick, "the small plate is the stair themes' own")


@check
def the_gunsight_proc_icon_ring_keeps_the_whole_corner_of_its_art():
    for pick in PICKED:
        _, entries, _ = gunsight_scene(pick)
        bad = []
        for e in entries:
            if e["slice"] and e["w"] and e["h"] and RING_FILE.match(file_name(e)) and min(e["slice"]) < corner_extent(e["file"]):
                bad.append(f'{file_name(e)} sliced at {min(e["slice"])} < art corner {corner_extent(e["file"])} ({e["w"]:g}x{e["h"]:g})')
        assert not bad, (pick, bad[:3])


@check
def the_class_module_plate_is_the_iron_plate_in_the_line_colour_with_no_glow_under_iron():
    for pick in ALL:
        lua, entries, _ = gunsight_scene(pick)
        w, h = lua.execute('local p = FS.GunsightAreas.Plate("lower") return p:GetWidth(), p:GetHeight()')
        rect = [e for e in entries if e["w"] and e["h"] and abs(e["w"] - w) < 0.6 and abs(e["h"] - h) < 0.6]
        glow = [e for e in entries if e["w"] and e["h"] and abs(e["w"] - w - 8) < 1.2 and abs(e["h"] - h - 8) < 1.2
                and file_name(e).startswith("slice_cut2_glow")]
        if pick in IRON:
            line = token(lua, "COLOR_BORDER")
            strokes = [e for e in rect if file_name(e) == "slice_cut2_border_c6.tga"]
            fills = [e for e in rect if e["layer"] == "BACKGROUND" and file_name(e).startswith("slice") and "fill" in file_name(e)]
            # both areas (upper and lower) carry a plate of the same size
            assert len(strokes) == 2 and all(near(e["vc"], line) for e in strokes), (pick, "one stroke per plate in the line colour", [(file_name(e), e["vc"]) for e in rect])
            assert len(fills) == 2, (pick, "one fill per plate", [(file_name(e), e["layer"]) for e in rect])
            assert not glow, (pick, "the iron plate has no glow", len(glow))
            assert all(near(f["vc"], token(lua, "COLOR_BG")) for f in fills), (pick, "the fill is the plate colour", [f["vc"] for f in fills])
        else:
            assert [e for e in rect if file_name(e) == "slice_cut2_outline.tga" or file_name(e).startswith("slice_cut2_outline")], (pick, "keeps its ring")
            assert not [e for e in rect if file_name(e) == "slice_cut2_border_c6.tga"], (pick, "the iron stroke is the iron themes' own")


@check
def the_layout_editor_draws_no_synthwave_colour_in_a_picked_theme_and_wears_the_iron_plate_under_iron():
    _, syn, _ = edit_scene("synth")

    def colours(entries):
        out = {}
        for e in entries:
            if not e["shown"] or not e["w"]:
                continue
            for key in ("vc", "color", "tcolor"):
                c = e.get(key)
                if c and len(c) >= 3:
                    rgb = tuple(round(v, 2) for v in c[:3])
                    if rgb not in ((1, 1, 1), (0, 0, 0)):
                        out.setdefault(rgb, f"{file_name(e) or e['kind']} {round(e['w'])}x{round(e['h'])}")
        return out

    synth_only = colours(syn)
    assert len(synth_only) >= 8, ("Synthwave draws the editor in its own colours", len(synth_only))
    for pick in PICKED:
        lua, entries, _ = edit_scene(pick)
        own = {tuple(round(v, 2) for v in c[:3]) for c in HS.theme_colours(pick)}
        left = {rgb: what for rgb, what in colours(entries).items() if rgb in synth_only and rgb not in own}
        assert not left, (pick, "a Synthwave colour in the layout editor", dict(list(left.items())[:4]))
        if pick in IRON:
            line = token(lua, "COLOR_BORDER")
            strokes = [e for e in shown(entries) if file_name(e) == "slice_cut2_border_c6.tga" and near(e["vc"], line)]
            assert len(strokes) >= 3, (pick, "the DONE panel, the position panel and the menu are iron plates", len(strokes))
            glow = [e for e in shown(entries) if file_name(e).startswith("slice_cut2_glow") and (e["vc"] or [0, 0, 0, 0])[3] * (e["alpha"] if e["alpha"] is not None else 1) > EPS]
            assert not glow, (pick, "an iron panel has no glow", len(glow))


# The files this pass changed in the addon and its tools: no em or en dash in any, as everywhere in the repo.
CHANGED = (
    "forever-stuwave/Core/Theme.lua", "forever-stuwave/Core/ThemeMaterials.lua", "forever-stuwave/Core/ControlKit.lua",
    "forever-stuwave/Core/ButtonSkins.lua", "forever-stuwave/Core/FrameHelpers.lua",
    "forever-stuwave/Modules/Pet/PetDock.lua", "forever-stuwave/Modules/Pet/PetFrame.lua", "forever-stuwave/Modules/Pet/PetLayout.lua",
    "forever-stuwave/Modules/Pet/PetActionBar.lua", "forever-stuwave/Modules/ActionBars/ConsoleKeys.lua",
    "forever-stuwave/Modules/Skins/Loot.lua", "forever-stuwave/Modules/Skins/HudAlerts.lua", "forever-stuwave/Modules/Skins/LootRolls.lua",
    "forever-stuwave/Modules/Skins/Popups.lua", "forever-stuwave/Modules/Minimap/InstanceBanner.lua",
    "forever-stuwave/Modules/CombatHud/GunsightAreas.lua", "forever-stuwave/Modules/CombatHud/GunsightBoxes.lua",
    "forever-stuwave/Modules/CombatHud/GunsightTape.lua", "forever-stuwave/Modules/CombatHud/GunsightTags.lua",
    "forever-stuwave/Modules/CombatHud/GunsightMyBuffs.lua", "forever-stuwave/Modules/CombatHud/GunsightFrame.lua",
    "tools/ironfinal-harness.py",
)


@check
def no_dash_in_the_files_of_this_pass_and_the_toc_stays_crlf():
    for rel in CHANGED:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for ch, what in (("\u2014", "an em dash"), ("\u2013", "an en dash")):
            assert ch not in text, f"{rel} has {what}"
    toc = (ADDON / "forever-stuwave.toc").read_bytes()
    assert toc.count(b"\r\n") == toc.count(b"\n"), "the toc has a bare LF line"


@check
def a_preview_renders_for_every_scene_under_every_theme():
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for name in SCENES:
        out = PREVIEW_DIR / f"final-{name}.png"
        theme_sheet(name, tuple(LABELS), 2).save(out)
        assert out.stat().st_size > 2000, out
    # the docked shoulder's top left corner, the console and shoulder, enlarged, one tile per theme
    from PIL import Image, ImageDraw
    tiles = []
    for label in LABELS:
        pick, toggles = LABELS[label]
        _, ents, sh = shoulder_scene(pick)
        piece = next((e for e in shown(sh) if file_name(e) == "border_cut_c6_t1.tga"), None)
        left, top = (piece["l"], piece["t"]) if piece else (330, 65)
        im = S.render_region(ents, (int(left) - 4, int(top) - 4, 24, 24), 12).convert("RGBA")
        tile = Image.new("RGBA", (im.width, im.height + 14), (16, 12, 24, 255))
        tile.paste(im, (0, 14))
        ImageDraw.Draw(tile).text((2, 1), label, fill=(255, 255, 255, 255))
        tiles.append(tile)
    out = PREVIEW_DIR / "final-shoulder-corner.png"
    S.sheet(tiles, 4).save(out)
    assert out.stat().st_size > 2000


# ---- main ------------------------------------------------------------------------------------------------------------------


def main() -> int:
    if "--pins" in sys.argv:
        sc = scenes_of("synth")
        print("SYNTH_PINS = {")
        for name, entries in sc.items():
            print(f'    "{name}": "{S.scene_sha(entries)}",')
        print("}")
        print(f'GUNSIGHT_BUILT_PIN = "{built_sha(gunsight_scene("synth")[1])}"')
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
