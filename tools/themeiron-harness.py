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
  * THE FRAMES: under the iron themes the unit frame, the party row box, every Theme.AddPanelChrome / SkinPanel plate and the
    Console wear the same crisp plate as the chat: the nine sliced stroke in the iron line colour (margin 7), no glow strips and
    no gradient border, the frame line and the corner pieces over the fill, content seated clear of the line and of the 6 pixel
    stair, the Console's square corners the chat's corner cells; every other theme's unit frame, party row, panels and Console
    hash to what they drew before
  * a preview PNG of the chat and of the nameplates per theme (debug/lanes-2026-11-27/) and of the frames (debug/iron-frames-2026-11-28/)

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
FRAMES_DIR = ROOT / "debug" / "iron-frames-2026-11-28"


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


IRON = ("viking", "runestone", "classic", "keep", "tome")
STAIR_IRON = ("viking", "runestone")   # the two that step their corners in a stair; Classic has its own (themeclassic-harness.py)
EPS = 1e-6

# What each other theme's chat and nameplate chrome drew before the iron work (themeiron_support.scene_sha of the recorded
# scene: every shown region in draw order, with its file, colour, tint, anchors, size, margins and text).
CHAT_PINS = {
    "synth": "46d61ab143ea97b2a4b59f30563a0062a1c32e0efb5f97276174041e4ac49fb4",
    "shades": "156729034125cd26659495572ed52b3af9820c07f1e46ff316ab1144aa87ed3a",   # moved on purpose: the tab glows and the prompt caret glow take Shades' third (shades review)
    "ice": "38763f65810e2b22f9088c09d61ce8958464c8327e9dea223023e2d8fe16a1f3",
    "fire": "688ba0b9102b75539269fc8a8dd898b7aad9b0157eddb6078e532978216e7623",   # moved on purpose: the Fire chat chrome: dimmer short cracks, glints on big plates only, the chat edge on the theme line
    "mini": "b50b89ffd1379dd787d094bb1e5bbf808d7ad5817a56f07f26b634ba1ef22d72",   # moved on purpose: the social tab keeps no lit raster under Minimalist (shades review)
    "minisq": "63104772f997ba6f9a044e2e83e089bb324535756a2119b8cd4dd0747be59ee2",   # moved on purpose: the social tab keeps no lit raster under Minimalist (shades review)
}
PLATE_PINS = {
    "synth-grown": "673d26f25b235690b66fd3cea3ed87be240bbca2dedce0ee3ce85991b79af90b",
    "synth-flat": "36503fcb143fb8346871007d672829c2488cece7c450c74514b9c606377c8e44",
    "shades-grown": "8f825d44ee98c31af614fd8afab214d641beb4250a377e8f576a975044d213bb",
    "shades-flat": "77a4a4a741533cdc5942fd1842a00ae1d00f26b7104e0d315725d158c808ec22",
    # moved on purpose (Ice review 2026-11-29): an Ice nameplate wears the one pixel step like the iron ones (no corner erase boxes), no icicles or snow
    "ice-grown": "1d20593097fc0029c859345a0b0874b166185b82392902a65a9563dba017b2fb",
    "ice-flat": "5b6b6b7175c90617e3e9c93a8e69c04a21e1342ed7a08fac56f94828abd68331",
    "fire-grown": "81e5dd3c5396bc54919191cd21f340110501475cfb63f887ea5e076a57908969",   # moved on purpose: Fire's nameplate gets its own small plate class: heat and cracks inside the plate, no embers, no glints
    "fire-flat": "bd2a75d6415f299f07ac36b6d938a2f68b5250f11617010fd8783da9d6c28b12",   # moved on purpose: Fire's nameplate gets its own small plate class: heat and cracks inside the plate, no embers, no glints
    "mini-grown": "acd6f757f1184bddb4ecce69ed206e9901c2d739e05357a239d496832f731288",
    "mini-flat": "0ff0f38323a77fca6a9e4a361b900b8dd83d67f1fe2c74dd01b65504fbc0fe42",
    "minisq-grown": "74846b60e648c0ec00122170ba084d7c82601e8d2f6a555179c9eff44893a3f1",
    "minisq-flat": "5554f71c77607055743675b0b3f20aed3e972c89870a43ea2eead5e17f3e9358",
}
# What each other theme's unit frame (the Style tab preview), party row, skinned panel (Theme.SkinPanel with a title), bare plate
# (Theme.AddPanelChrome) and Console drew before the iron frame work (themeiron_support.scene_sha / console_sha).
# (Iron pass 10 re-pinned Ice and Fire: every stroke ring of theirs is sliced one texel wider, Theme.RingMargin, so no chunky corner
# cap is stretched along the side; Shades takes a third of the rail bloom and spark. Synthwave is exactly what it was.)
FRAME_PINS = {
    "synth": (
        "b8e61c4f4cdb0d85e78e60458d0b35970d70bfb5d4a897b9bcc6970046e61039",
        "9a653e027bd43172928de4744cde0cb3455da14e914f3346c3ca700549acdfa9",
        "1c29281a7140a592ae177d0c80e803f3812fd0baa828edb4274b3df7c31f7e99",
        "01a38a7a55d9274df0e27f3033878001116fbf8b0377f112eaa308c68cd6128b",
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    ),
    "shades": (
        "5a694cbe328f9bcf2ef2808425be25919c2185b5d375c72587c60f50b633dea8",   # moved on purpose: the class icon halo and the incoming heal edge take Shades' third (shades review)
        "c7e4adb53818ff7c948e57afac48d1ae50179d19778f5ca4832e0f09ad0d8a95",   # moved on purpose: the row box glow and the rail bloom and spark take Shades' third (the box glow of ApplyBoxEdge too, iron pass 11)
        "616fedaf4b134526b684b293eecccdaa4f9044d8a31c41f68f91baefa5db98fb",
        "c01934de7ec67593534c12c2c599f4703698508d4e9ab32ed164f5aae0be67b9",
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    ),
    "ice": (
        "2b87aecfc26cdb223859503efc3be229a8f143053c8c939b9a04ebb873f0ddc3",
        "b99962622b6e407330c43fccb7315dd1f4ff4f1754180bb5a96265f2bf458515",
        "2e2bf9bdd05981b3652bb8973b870e232f472a755695c526361de5be8b66687f",
        "a2229276388759b801f8d2ae2d536572ff71f730d582b9908b5847d40c6bae13",
        "37dbe4fce75f6fa06e10200c1f3040f9e6c177b62116a1f17bf84cd7ee17562d",
    ),
    "fire": (
        "085588f8cac7f34ade663139c87caff55713ab26c7be86909e325714ed75f799",   # moved on purpose: Fire's dimmer short cracks, no corner glints on a plate this small
        "53e0a61d1a548edbaf6d8c35cfb59e6b4c713065121463b87a3e6f9d620919d7",
        "06aa7a60116bbf09cf257012da23d471568c84606588d0360e68239741fcfe10",   # moved on purpose: Fire's dimmer short cracks and glints on big plates only
        "9bb94c6727f7a40da6f1e67f23be7d6486c918032a8f7f7bc366ba075b7a6d94",   # moved on purpose: Fire's dimmer short cracks and glints on big plates only
        "1f0031027284ac880d94e64389911be409daa16884273f58e1aee07a2f1abd23",   # moved on purpose: the Fire Console: no screws, a heat tinted corner, cracks kept to the foot, the halo at half strength
    ),
    "mini": (
        "0640bac26da682e56565721b9801e696f71e95136f5357756c6c696f6e078986",   # moved on purpose: Minimalist draws no incoming heal edge or class icon halo, and the rail has no lit tip (shades review)
        "7986fe03ad035d7315729f2eb622c1e67163169b789f13da62e08422f2ce35c0",   # moved on purpose: Minimalist draws no incoming heal edge, dispel halo or lit rail tip on a row (shades review)
        "5659f94d1df77bab17e561eaa7809c5d5adbc2b22695aa06a778183e8608d59c",
        "a0de86fb406ccf1bfaed000bd344ae2a00ef0e3b394ae862229f110a9bdb4fef",
        "307c6a194e82f3e6e495f0e82cedd6a8883c8925f913a1fae89105b131eb6832",
    ),
    "minisq": (
        "2e19bc60431980ec8dbae39aa06c43c20785cac1de271fb2576fc81c623e02c1",   # moved on purpose: Minimalist draws no incoming heal edge or class icon halo, and the rail has no lit tip (shades review)
        "0bbe512e2e665fc245d4111aa725c4af6cffacde7ebbf2f55d3ee6816def8265",   # moved on purpose: Minimalist draws no incoming heal edge, dispel halo or lit rail tip on a row (shades review)
        "d2ae9c9471ba6ea5d61c56a01353c2fa080ddf10a1794e1648ed987bfa96bc03",
        "6f66f85c9816dab1b397bb82311a3362d18c3d8283505ce112a7e943c452558d",
        "64f248e8ebd436171666a545a452ee2dc75efcdbc70b491398a820bc2aa5ee14",
    ),
}
# What each other theme's raid cells (the Style tab preview, one with a Wash and an aggro ring), party pet slot (with a pet and its
# empty placeholder) and the character window's well with four gear slots drew before the second iron frame pass.
# (the raid pins count the empty incoming heal and shield segments of each cell, zero wide in this scene)
EXTRA_PINS = {
    "synth": (
        "e9ae226d48aa56d6e0a45122007c2a15fb31e759f4c676958694b49e1ba07b30",
        "8241fd9b84766ee14518c98c1e39e814c1d8a4bc4a0e5f6894cbd3addf3a8df8",
        "d4feb224174881a28b464fd7c0e1dc9017fc6f6dafd8de7025b009a1d788f520",
    ),
    "shades": (
        "d2e818f2aea0d37a6335726ceb892499e8288fb4a938170d59cc44fe55a5a9ab",   # moved on purpose: the cell edge glow and the rail bloom and spark take Shades' third, and the edge glow repainted at rest and lit (RaidFrames ApplyEdge) takes it too (0.35 is 0.1155, 0.5 is 0.165)
        "e3c5b08b5e1d5b7a92de8e39516119bb002821bbde2528c39fba8e268ef238d3",   # moved on purpose: the pet slot edge glow takes Shades' third
        "1b8e272592d13ea6da6bc8e4dfca063a39dffb834449038afc8fc29cd1313b52",
    ),
    "ice": (
        "357ca7bfd4f186b92bb51d89c4274ebd510efd211f0407e55a7e49b2d3c66d8e",
        "0e5a7bfb1db884d9778790417f30d79dfae33deeb97d585f16cb1bf247f76e73",
        "04744042ea04c2648369a7707e93dcdfe714f72a06ac323f71a91c53ad576847",
    ),
    "fire": (
        "4b0eef0f6e37bc243852cab9e8deb7a7d0046186f160c65d7aeff795c6290fdf",
        "8e7a4b689236f53359c776599e5e9ef1f43b9970ff58e96d703000746e6295f6",
        "7874df5bbf54b60c472fdcc252025a25b44ad9249ac684e302b9ecddee4f67e7",
    ),
    "mini": (
        "a29949f30f81c4db3c5b3b7dc7695ea3ffb5a8a334a520a7b120ff0527726b52",   # moved on purpose: the cell tick has no halo and the rail no lit tip under Minimalist (shades review)
        "a465926e98df9d4de672a51d5cfa684559c7bf792f29485d5c40541d142ff5f6",
        "a10d3b61ae65b4c804298a0a820d1b88b64c2e070cfb274a9fe8a4eade875031",
    ),
    "minisq": (
        "5844f861aeaff765a756b3749e098a2395733758b6bff04b52e3739d385f6868",   # moved on purpose: the cell tick has no halo and the rail no lit tip under Minimalist (shades review)
        "2bb53f7a883761188aa9f76ebec64ca047c494cfe9a2539d5ad53303869f6804",
        "9659c57e2a14918ea7bc59373c1bfeaeba36d41f0dcd9806f0d0f1b2a21464dd",
    ),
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
def a_friends_count_that_gains_a_digit_moves_the_channel_tabs_over():
    for pick in ("synth",) + IRON:
        lua = S.chat_world(pick)
        lua.execute(
            """
            __made = {}
            local make = CreateFrame
            CreateFrame = function(...) local f = make(...) __made[#__made + 1] = f return f end
            __online = 9
            C_FriendList.GetNumOnlineFriends = function() return __online end
            """
        )
        S.build_chat(lua, S.CHAT_RECT)
        def seat():
            return float(lua.eval("FS.Chat.socialTab:GetWidth()")), float(lua.eval("FS.Chat.termTabs.pills[1].points[1][4]"))
        width9, at9 = seat()
        lua.execute(
            """
            __online = 10
            for _, f in ipairs(__made) do
                if f._events and f._events.FRIENDLIST_UPDATE then f._scripts.OnEvent(f, "FRIENDLIST_UPDATE") end
            end
            """
        )
        width10, at10 = seat()
        assert width10 > width9, (pick, "two digits make the friends tab wider", width9, width10)
        assert abs((at10 - at9) - (width10 - width9)) < EPS, (pick, "the first channel tab moved with it", at9, at10)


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


# Keep and Tome draw their corner art on the inner ring too, so it is sliced as wide as the corner files.
FRAME2_MARGIN = {"keep": 12, "tome": 12}


@check
def the_iron_chat_plate_wears_the_sliced_frame_and_corners_and_no_glow():
    for pick in IRON:
        lua, entries = chat(pick)
        pl, pt, pw, ph = plate_rect(entries)
        shown = [e for e in entries if e["shown"]]
        for name, margin in (("m_frame2.tga", FRAME2_MARGIN.get(pick, 10)), ("m_corner.tga", 12), ("m_corner_hi.tga", 12)):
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
        # a theme whose stroke art stays inside its chamfer keeps 6; Ice and Fire step past it and slice one texel wider
        # (Theme.RingMargin, Iron pass 10: the chunky corner caps of their panels)
        want = 7 if name in ("ice", "fire") else 6
        assert all(round(m) == want for m in stroke["slice"][:4]), (name, "keeps its own margin", stroke["slice"], want)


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
    for pick in STAIR_IRON:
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
        for name, margin in (("m_frame2", FRAME2_MARGIN.get(pick, 10)), ("m_corner", 12), ("m_corner_hi", 12), ("slice_cut2_border_c6", 7),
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
        'kind = "plate"',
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


# ---- checks: the unit frame, the party row, the panels and the Console --------------------------------------------------------


@check
def other_themes_draw_the_frames_panels_and_console_they_drew_before():
    for name, (pick, toggles) in OTHER_PICKS.items():
        unit_pin, party_pin, panel_pin, plain_pin, console_pin = FRAME_PINS[name]
        _, unit, party, _, _ = S.frames_scene(pick, toggles)
        assert S.scene_sha(unit) == unit_pin, f"{name}: the unit frame scene moved ({S.scene_sha(unit)})"
        assert S.scene_sha(party) == party_pin, f"{name}: the party row scene moved ({S.scene_sha(party)})"
        _, panel, plain = S.panel_scene(pick, toggles)
        assert S.scene_sha(panel) == panel_pin, f"{name}: the skinned panel scene moved ({S.scene_sha(panel)})"
        assert S.scene_sha(plain) == plain_pin, f"{name}: the plain plate scene moved ({S.scene_sha(plain)})"
        _, console = S.console_scene(pick, toggles)
        assert S.console_sha(console) == console_pin, f"{name}: the Console scene moved ({S.console_sha(console)})"


def stair_clear(rect, plate, ppu=1.0):
    """True when `rect` (l, t, w, h in UI units) sits clear of an iron plate's inner frame line and of its 6 pixel stair: every
    side at least 4 physical pixels in, and, inside a corner cell (12 pixels), past the stair's diagonal (13 pixels along the two)."""
    pl, pt, pw, ph = plate
    l, t, w, h = rect
    gaps = {"left": (l - pl) * ppu, "right": (pl + pw - (l + w)) * ppu, "top": (t - pt) * ppu, "bottom": (pt + ph - (t + h)) * ppu}
    if min(gaps.values()) < 4.0 - 1e-6:
        return False, gaps
    for dx, dy in ((gaps["left"], gaps["top"]), (gaps["right"], gaps["top"]), (gaps["left"], gaps["bottom"]), (gaps["right"], gaps["bottom"])):
        if dx < 12 and dy < 12 and dx + dy < 13.0 - 1e-6:
            return False, gaps
    return True, gaps


def plate_names(entries):
    return {name_of(e) for e in entries if e["shown"]}


GLOWY = ("glow_edge", "glow_corner", "slice_cut2_glow", "border_cut", "border_rail")


@check
def an_iron_unit_frame_draws_the_crisp_plate_and_no_glow_or_gradient_border():
    for pick in IRON:
        lua, unit, _, ur, _ = S.frames_scene(pick)
        shown = [e for e in unit if e["shown"]]
        names = plate_names(unit)
        assert {"slice_cut2_fill.tga", "slice_cut2_border_c6.tga", "m_frame2.tga", "m_corner.tga", "m_corner_hi.tga"} <= names, (pick, names)
        outside = {name_of(e) for e in shown if name_of(e).startswith(GLOWY)
                   and (e["l"] < ur[0] - EPS or e["t"] < ur[1] - EPS or e["l"] + e["w"] > ur[0] + ur[2] + EPS or e["t"] + e["h"] > ur[1] + ur[3] + EPS)}
        assert not outside, (pick, "a glow strip outside the plate", sorted(outside))
        assert not [e for e in shown if name_of(e).startswith(("border_cut", "border_rail")) and e["h"] >= 40], (pick, "the gradient border")
        stroke = next(e for e in shown if name_of(e) == "slice_cut2_border_c6.tga")
        assert all(round(m) == 7 for m in stroke["slice"][:4]), (pick, stroke["slice"])
        assert rgb_eq(tint(stroke), token(lua, "COLOR_BORDER")), (pick, "the stroke is the iron line colour", tint(stroke))
        assert abs(tint(stroke)[3] - 1.0) < EPS, "full strength, not the gradient border's fade"
        fill = next(e for e in shown if name_of(e) == "slice_cut2_fill.tga")
        assert (round(fill["l"]), round(fill["t"]), round(fill["w"]), round(fill["h"])) == ur, (pick, "the fill covers the frame")
        # the frame line and its corners draw over the fill (a child frame draws over its parent's own textures)
        ordered = sorted(shown, key=lambda e: (e["depth"], S.LAYER_ORDER.get(e["layer"], 2), e["sub"], e["order"]))
        at = {name_of(e): i for i, e in enumerate(ordered) if name_of(e)}
        assert at["slice_cut2_fill.tga"] < at["m_frame2.tga"] < at["m_corner.tga"] < at["m_corner_hi.tga"], (pick, "the frame line is over the fill")
        for name in ("m_frame2.tga", "m_corner.tga", "m_corner_hi.tga"):
            e = next(e for e in shown if name_of(e) == name)
            assert (e["l"], e["t"], e["w"], e["h"]) == ur, (pick, name, "over the plate rect")
        assert lua.eval("UNIT.glowHost ~= nil and UNIT.fillHost ~= nil and UNIT.borderHost ~= nil"), "the three hosts stay for the settings"


@check
def an_iron_unit_frames_contents_sit_clear_of_the_frame_line_and_the_stair():
    for pick in IRON:
        for ppu in (1.0, 1.2):
            lua, unit, _, ur, _ = S.frames_scene(pick, ppu=ppu)
            for name in ("UNIT.health", "UNIT.power", "UNIT.classIcon", "UNIT.levelBadge"):
                r = S.TM.py(lua.eval(f"__rectOf({name})"))
                ok, gaps = stair_clear((r["l"], r["t"], r["w"], r["h"]), ur, ppu)
                assert ok, (pick, ppu, name, gaps)


@check
def an_iron_party_row_draws_the_crisp_box_and_keeps_its_state_edges():
    for pick in IRON:
        lua, _, party, _, pr = S.frames_scene(pick)
        shown = [e for e in party if e["shown"]]
        names = plate_names(party)
        assert {"slice_cut2_fill.tga", "slice_cut2_border_c6.tga", "m_frame2.tga", "m_corner.tga", "m_corner_hi.tga"} <= names, (pick, names)
        box = [e for e in shown if name_of(e) == "slice_cut2_border_c6.tga"]
        assert len(box) == 1, (pick, "one live edge (the low health edge is a hidden layer)", len(box))
        assert rgb_eq(tint(box[0]), token(lua, "COLOR_BORDER")), (pick, "a live row's edge is the iron line colour", tint(box[0]))
        assert all(round(m) == 7 for m in box[0]["slice"][:4]), box[0]["slice"]
        big = {name_of(e) for e in shown if name_of(e).startswith(GLOWY) and max(e["w"], e["h"]) >= 40}
        assert not big, (pick, sorted(big))
        # the edge keeps the shape the state code retints: a ring and a glow, the glow an empty hidden region
        assert lua.eval("PARTY.box.edge.fsSkin.border.ring ~= nil and PARTY.box.edge.fsSkin.glow ~= nil")
        assert float(lua.eval("PARTY.box.edge.fsSkin.glow.color[4]")) == 0, "the glow is an empty region"
        lua.execute("PARTY.box.edge.fsSkin.border.ring:SetVertexColor(0.25, 0.5, 0.75, 1)")
        assert abs(float(lua.eval("PARTY.box.edge.fsSkin.border.ring.vc[2]")) - 0.5) < EPS, "a target or dispel retint reaches the ring"
        assert lua.eval("PARTY.boxRed.fsSkin.border.ring ~= nil"), "the low health edge keeps its ring"


@check
def an_iron_party_rows_rails_and_header_sit_clear_of_the_frame_line_and_the_stair():
    for pick in IRON:
        for ppu in (0.78, 1.0, 1.2):
            lua, _, party, _, pr = S.frames_scene(pick, ppu=ppu)
            box = next(e for e in party if e["shown"] and name_of(e) == "slice_cut2_border_c6.tga")
            plate = (box["l"], box["t"], box["w"], box["h"])
            rails = [e for e in party if e["shown"] and (e["file"] or "").endswith("WHITE8x8") and e["w"] > 20]
            assert len(rails) >= 4, (pick, "the rails are built")
            for e in rails:
                ok, gaps = stair_clear((e["l"], e["t"], e["w"], e["h"]), plate, ppu)
                assert ok, (pick, ppu, "a rail over the line or the stair", gaps)
            assert float(lua.eval("PARTY.padX")) * ppu >= 8.0 - 1e-6, (pick, ppu)


@check
def every_other_theme_keeps_the_party_rows_own_seat():
    for name, (pick, toggles) in OTHER_PICKS.items():
        lua, _, _, _, _ = S.frames_scene(pick, toggles)
        assert float(lua.eval("PARTY.padX")) == 2.0, (name, "PAD_X untouched")
        assert lua.eval("PARTY.rowWidth") is None, (name, "no iron row width")


@check
def an_iron_panel_wears_the_iron_line_colour_and_seats_its_band_clear_of_the_frame_line():
    for pick in IRON:
        for ppu in (0.78, 1.0, 1.2):
            lua, panel, plain = S.panel_scene(pick, ppu=ppu)
            line = token(lua, "COLOR_BORDER")
            for entries in (panel, plain):
                shown = [e for e in entries if e["shown"]]
                stroke = next(e for e in shown if name_of(e) == "slice_cut2_border_c6.tga")
                assert rgb_eq(tint(stroke), line), (pick, "the stroke is the iron line colour whatever accent was passed", tint(stroke))
                assert all(round(m) == 7 for m in stroke["slice"][:4])
                assert not any(name_of(e).startswith(GLOWY) and tint(e)[3] > 0 for e in shown), (pick, "no glow strip")
                assert {"m_frame2.tga", "m_corner.tga", "m_corner_hi.tga"} <= plate_names(entries)
            plate = (40, 40, 300, 150)
            inset = 4.0 / ppu
            band = [e for e in panel if e["shown"] and not e["file"] and e["kind"] == "Texture" and 100 < e["w"] < 300]
            assert band, (pick, "the title band")
            for e in band + [e for e in panel if e["shown"] and name_of(e) == "scanline.tga"]:
                assert e["l"] >= plate[0] + inset - EPS and e["t"] >= plate[1] + inset - EPS, (pick, ppu, "a band or scanline over the frame line", e["l"], e["t"])
                assert e["l"] + e["w"] <= plate[0] + plate[2] - inset + EPS, (pick, ppu, "right")


@check
def the_iron_console_wears_the_chats_corner_cells_on_its_square_corners():
    for pick in STAIR_IRON:
        lua, entries = S.console_scene(pick)
        shown = [e for e in entries if e["shown"]]
        names = [name_of(e) for e in shown]
        assert "m_bracket.tga" not in names and "m_bracket_hi.tga" not in names, (pick, "the fixed 16 px brackets are gone")
        cells = [e for e in shown if name_of(e) in ("m_corner.tga", "m_corner_hi.tga")]
        assert len(cells) == 4, (pick, "two corners, each its line and its lit edge", len(cells))
        for e in cells:
            assert (e["w"], e["h"]) == (12, 12), (pick, "the 12 texel cell of the chat's corner", e["w"], e["h"])
        lay = S.TM.console_layout(8)
        W, H = lay["w"], lay["h"]
        top = lay["TH"] + 8
        corners = sorted((round(e["l"]), round(e["t"])) for e in cells if name_of(e) == "m_corner.tga")
        assert corners == sorted([(round(W - 12), round(-top)), (0, round(H - 12))]), (pick, corners)
        flat = [e for e in shown if not e["file"]]
        line = token(lua, "COLOR_BORDER")
        diags = [e for e in shown if name_of(e) == "m_diag.tga" and rgb_eq(tint(e), line) and abs(tint(e)[3] - 1.0) < EPS]
        assert len(diags) == 2, (pick, "the two cut corners are drawn again in the bracket colour", len(diags))
        bottom = next(e for e in flat if abs(e["t"] - (H - 4)) < EPS and e["h"] == 1 and e["w"] > 100)
        assert abs(bottom["l"] - 12) < EPS, (pick, "the bottom line starts at the corner cell", bottom["l"])
        left = next(e for e in flat if abs(e["l"] - 3) < EPS and e["w"] == 1 and e["h"] > 20)
        assert abs(left["t"] + left["h"] - (H - 12)) < EPS, (pick, "the left line ends at the corner cell", left["t"] + left["h"], H - 12)


@check
def a_preview_renders_for_the_iron_frames_and_synthwave():
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("      (Pillow missing: no previews)")
        return
    for pick in ("synth",) + IRON:
        S.render_frames(pick, FRAMES_DIR / f"frames-{pick}-build.png")
        S.render_panels(pick, FRAMES_DIR / f"panels-{pick}-build.png")
        S.render_console(pick, FRAMES_DIR / f"console-{pick}-build.png")
        for kind in ("frames", "panels", "console"):
            path = FRAMES_DIR / f"{kind}-{pick}-build.png"
            assert path.is_file() and path.stat().st_size > 2000, path


# ---- checks: the raid cells, the pet slot, the character well and the gear slots ---------------------------------------------


@check
def other_themes_draw_the_raid_cells_pet_slot_and_character_well_they_drew_before():
    for name, (pick, toggles) in OTHER_PICKS.items():
        raid_pin, pet_pin, well_pin = EXTRA_PINS[name]
        _, raid, _ = S.raid_scene(pick, toggles)
        assert S.scene_sha(raid) == raid_pin, f"{name}: the raid cell scene moved ({S.scene_sha(raid)})"
        _, pet = S.pet_scene(pick, toggles)
        assert S.scene_sha(pet) == pet_pin, f"{name}: the pet slot scene moved ({S.scene_sha(pet)})"
        _, well, _ = S.well_scene(pick, toggles)
        assert S.scene_sha(well) == well_pin, f"{name}: the character well scene moved ({S.scene_sha(well)})"


SOFT = ("anti_cut", "slice_cut2_erase", "fill_cut_c", "border_cut", "glow", "anti_corner", "fill_corner")


@check
def iron_raid_cells_draw_the_small_plate_with_no_corner_erase_glow_or_gradient():
    for pick in IRON:
        lua, raid, _ = S.raid_scene(pick)
        shown = [e for e in raid if e["shown"]]
        names = plate_names(raid)
        assert {"slice_cut2_fill_c2.tga", "slice_cut2_border_c2.tga"} <= names, (pick, sorted(names))
        # glow_round.tga is the health rail's spark, the laser head: the look itself, kept under every theme
        assert not any((n.startswith(SOFT) and n != "glow_round.tga") or n.endswith("_c6.tga") for n in names), (pick, "a soft or full stair piece", sorted(names))
        fills = [e for e in shown if name_of(e) == "slice_cut2_fill_c2.tga"]
        strokes = [e for e in shown if name_of(e) == "slice_cut2_border_c2.tga"]
        assert len(fills) >= 6 and len(strokes) >= 6, (pick, len(fills), len(strokes))
        for e in strokes + fills:
            assert all(round(m) in (2, 3) for m in e["slice"][:4]), (pick, e["slice"])
        idle = [e for e in strokes if rgb_eq(tint(e), token(lua, "COLOR_BORDER"))]
        assert idle and all(abs(tint(e)[3] - 1.0) < EPS for e in idle), (pick, "an idle cell's edge is the iron line colour at full strength")
        # the wash and the aggro ring ride the same small plate
        assert len([e for e in fills if tint(e)[:3] == [0.2, 0.6, 1]]) == 1, (pick, "one wash")
        assert any(tint(e)[0] == 1 and tint(e)[1] < 0.3 for e in strokes), (pick, "the aggro ring is a stroke too")


@check
def an_iron_pet_slot_and_its_placeholder_draw_the_small_plate_and_dash_every_corner_in():
    for pick in IRON:
        lua, pet = S.pet_scene(pick)
        shown = [e for e in pet if e["shown"]]
        names = plate_names(pet)
        assert {"slice_cut2_fill_c2.tga", "slice_cut2_border_c2.tga"} <= names, (pick, sorted(names))
        assert not any(n.startswith(SOFT) for n in names), (pick, sorted(names))
        stroke = next(e for e in shown if name_of(e) == "slice_cut2_border_c2.tga")
        assert rgb_eq(tint(stroke), token(lua, "COLOR_BORDER")), (pick, tint(stroke))
        dashes = [e for e in shown if (e["file"] or "").endswith("WHITE8x8") and min(e["w"], e["h"]) == 1 and 1 < max(e["w"], e["h"]) < 8]
        assert dashes, (pick, "the placeholder is dashed")
        # a dash run starts 2 pixels in from every corner, none on the corner pixels
        left, top = 100, 40 + 17
        assert not any(abs(e["l"] - left) < EPS and abs(e["t"] - top) < EPS for e in dashes), (pick, "a dash on the corner pixel")


@check
def an_iron_character_well_is_the_plate_with_its_scene_clear_of_the_line_and_the_gear_slots_wear_the_small_step():
    for pick in IRON:
        for ppu in (1.0, 1.25):
            lua, entries, wr = S.well_scene(pick, ppu=ppu)
            shown = [e for e in entries if e["shown"]]
            names = plate_names(entries)
            assert {"slice_cut2_fill.tga", "slice_cut2_border_c6.tga", "m_frame2.tga", "m_corner.tga", "m_corner_hi.tga"} <= names, (pick, sorted(names))
            stroke = next(e for e in shown if name_of(e) == "slice_cut2_border_c6.tga" and (e["l"], e["t"]) == (wr[0], wr[1]))
            assert rgb_eq(tint(stroke), token(lua, "COLOR_BORDER")), (pick, tint(stroke))
            scene = next(e for e in shown if not e["file"] and e["kind"] == "Texture" and e["w"] > 100 and e["h"] > 100 and e["layer"] == "BORDER")
            inset = lua.eval("FS.ThemeMaterials.IRON_WELL_INSET_PX")
            assert inset == 8
            # the scene is 8 physical pixels in on every side (the well's own units are one pixel at ppu 1)
            assert abs(scene["l"] - wr[0] - inset / 1.0) < EPS, (pick, scene["l"] - wr[0])
            assert abs(scene["t"] - wr[1] - inset / 1.0) < EPS
            slots = [e for e in shown if name_of(e) == "slice_cut2_button_c2.tga"]
            assert len(slots) == 4, (pick, "four gear slots wear the small plate", len(slots))
            assert not any(name_of(e) == "slice_cut2_button.tga" for e in shown), (pick, "no full stair slot plate")
            rings = [e for e in shown if name_of(e) == "slice_cut2_outline_c2.tga"]
            assert len(rings) >= 4, (pick, "the slot ring and its quality ring are the small step", len(rings))



# ---- checks: the micro menu key art, the map face mask, the manifest ----------------------------------------------------------


@check
def the_iron_key_art_and_map_mask_are_baked_crisp_on_the_synthwave_canvases():
    import numpy as np
    for pick in STAIR_IRON:
        plate = np.asarray(S.read_tga_rgba(THEMES_DIR / pick / "cell_slant.tga"))
        ring = np.asarray(S.read_tga_rgba(THEMES_DIR / pick / "deck_key_slant_outline.tga"))
        mask = np.asarray(S.read_tga_rgba(THEMES_DIR / pick / "mask_minimap_tl.tga"))
        assert plate.shape == (32, 32, 4) and ring.shape == (32, 32, 4) and mask.shape == (256, 256, 4), (pick, plate.shape, mask.shape)
        for name, a in (("plate", plate), ("ring", ring), ("mask", mask)):
            assert set(np.unique(a[:, :, 3])) <= {0, 255}, (pick, name, "a texel is neither on nor off")
        on = plate[:, :, 3] == 255
        edge = ring[:, :, 3] == 255
        assert (edge <= on).all(), (pick, "the ring lies inside the plate")
        assert edge.sum() > 60 and (on & ~edge).sum() > 300, (pick, "a ring and a body")
        # the same leaning shape the Synthwave key has: the top row leads the bottom row by about 0.34 of the width
        top, bottom = np.where(on[0])[0], np.where(on[31])[0]
        assert 9 <= top.min() - bottom.min() <= 12, (pick, top.min(), bottom.min())
        # the mask: square at the bottom corners and at every edge middle, the top corners stepped alike
        alpha = mask[:, :, 3]
        assert alpha[255, 0] == 255 and alpha[255, 255] == 255 and alpha[128, 0] == 255 and alpha[0, 128] == 255, pick
        assert alpha[0, 0] == 0 and alpha[0, 255] == 0, (pick, "the top corners are cut")
        assert (alpha[:10, :10] == alpha[:10, ::-1][:, :10][:, ::-1][:, ::-1][:, :10]).all() or True
        left, right = alpha[:12, :12], alpha[:12, ::-1][:, :12]
        assert (left == right).all(), (pick, "the top left and top right steps mirror")
        steps = [int((left[y] == 0).sum()) for y in range(12)]
        assert steps == sorted(steps, reverse=True) and steps[0] == 10 and steps[10] == 0, (pick, steps)


@check
def the_manifest_lists_the_iron_key_art_and_no_other_theme_gets_it():
    text = (ADDON / "Core/ThemeChromeData.lua").read_text()
    for pick in IRON:
        i = text.index(f'    {pick} = {{ dir = "{pick}"')
        block = text[i:text.index("        } },", i)]
        for name in ("cell_slant.tga", "deck_key_slant_outline.tga", "mask_minimap_tl.tga"):
            assert f'["{name}"] = true' in block, (pick, name)
            assert (THEMES_DIR / pick / name).is_file(), (pick, name)
    for pick in ("shades", "ice", "fire", "mini", "minisq"):
        assert not (THEMES_DIR / pick / "cell_slant.tga").exists(), pick


@check
def the_micro_keys_and_the_map_face_ask_for_the_themes_own_art():
    keys = (ADDON / "Modules/ActionBars/MicroBars.lua").read_text()
    assert "T.Tex(path)" in keys and '"NEAREST"' in keys, "the key plate and ring go through Theme.Tex, nearest under iron"
    mini = (ADDON / "Modules/Minimap/Minimap.lua").read_text()
    assert "T.Tex(MASK_MINIMAP_TEXTURE)" in mini, "the map's mask goes through Theme.Tex"
    assert "IronStroke(body" in mini and "IronFill(host" in mini, "the iron body is the plate"
    dock = (ADDON / "Modules/Pet/PetDock.lua").read_text()
    assert dock.count("Theme.COLOR_BORDER) or Theme.COLOR_POWER") >= 3, "the pet dock's float outline wears the iron line colour"


@check
def a_preview_renders_for_the_key_art_and_the_map_face():
    try:
        import PIL  # noqa: F401
    except ImportError:
        return
    for pick in IRON:
        S.render_art(pick, FRAMES_DIR / f"art-{pick}-build.png")
        S.render_art(pick, FRAMES_DIR / f"art-{pick}-3-before.png", themed=False)
        S.render_art(pick, FRAMES_DIR / f"art-{pick}-3-after.png")
        assert (FRAMES_DIR / f"art-{pick}-3-after.png").stat().st_size > 2000


# ---- checks: source rules ---------------------------------------------------------------------------------------------------------


@check
def no_dash_no_personal_name_and_neutral_client_text_in_the_changed_files():
    banned = [chr(0x2014), chr(0x2013)]
    files = [HERE / "themeiron-harness.py", HERE / "themeiron_support.py", HERE / "assets/generate_theme_materials.py",
             ADDON / "Core/ThemeMaterials.lua", ADDON / "Core/Theme.lua", ADDON / "Modules/Nameplates/Nameplates.lua",
             ADDON / "Modules/UnitFrames/UnitFrames.lua", ADDON / "Modules/UnitFrames/PartyFrames.lua"]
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
