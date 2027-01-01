#!/usr/bin/env python3
"""Checks for the theme coverage of Modules/UnitFrames, Modules/CastBars and the Console palette.

Runs the real Theme.lua, Layout.lua, Config.lua and ThemeTokens.lua headless (the themetokens harness's world), plus the shared
laser rail from Core/FrameHelpers.lua, NOT the client:

  * the laser rail's bloom strips and spark (party and raid health and power bars) are hidden for Minimalist and for the glow
    switch off, and stay as they were for Synthwave
  * the file scope colour copies that equal a token are bound to it (source rule), and a bound copy follows a picked theme
  * the Console reads its palette again at build time (source rule)
  * the unit frame class glow, the cast bar glows and the threat pulse go through the glow and animation gates (source rule)
  * no em dash in the changed files

    python3 tools/themecov3-harness.py
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("themetokens_harness", HERE / "themetokens-harness.py")
TT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(TT)
from lupa.luajit21 import LuaError  # noqa: E402

ADDON = HERE.parent / "forever-stuwave"
UF = ADDON / "Modules/UnitFrames"

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


def src(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def rail_world(theme: str, **toggles):
    settings = '{ ["theme.id"] = "%s"' % theme
    for k, v in toggles.items():
        settings += ', ["theme.%s"] = %s' % (k, "true" if v else "false")
    settings += " }"
    lua = TT.new_lua()
    lua.globals().helpers_src = src(ADDON / "Core/FrameHelpers.lua")
    lua.globals().src_theme = TT.read(TT.THEME)
    lua.globals().src_layout = TT.read(TT.LAYOUT)
    lua.globals().src_config = TT.read(TT.CONFIG)
    lua.globals().src_tokens = TT.read(TT.TOKENS)
    lua.globals().src_chrome = TT.read(TT.CHROME)
    lua.execute(
        f"""
        local db = {TT.profile(settings)}
        local files = {{ {{ "Theme.lua", src_theme }}, {{ "Layout.lua", src_layout }}, {{ "Config.lua", src_config }},
            {{ "ThemeChromeData.lua", src_chrome }}, {{ "ThemeTokens.lua", src_tokens }}, {{ "FrameHelpers.lua", helpers_src }} }}
        files[#files + 1] = {{ "ADDON_LOADED" }}
        FS = __boot(files, db)
        Theme = FS.Theme
        """
    )
    return lua


def rail_muted(lua) -> list:
    out = lua.eval(
        """
        (function()
            local rawCreate = CreateFrame
            CreateFrame = function(...)
                local f = rawCreate(...)
                f.GetFrameLevel = function() return 1 end
                f.GetHeight = function() return 6 end
                local rawTex = f.CreateTexture
                f.CreateTexture = function(self, ...)
                    local t = rawTex(self, ...)
                    return setmetatable({ shown = true }, { __index = function(_, k)
                        if k == "fsGlowMuted" then return nil end
                        return t[k]
                    end, __newindex = function(self2, k, v) rawset(self2, k, v) end })
                end
                return f
            end
            local parent = CreateFrame("Frame")
            local bar = FS.FrameHelpers.CreateLaserRail(parent, { coreHeight = 6, bloomSize = 4, sparkWidth = 16, sparkHeight = 16, color = { 1, 0.18, 0.59, 1 } })
            local r = bar.fsRail
            local out = {}
            for i, t in ipairs({ r.bloomTop, r.bloomBottom, r.spark }) do
                t:SetVertexColor(1, 0, 0, 0.9)
                t:SetAlpha(1)
                t:Show()
                out[i] = (t.fsGlowMuted == true) and 1 or 0
            end
            return out
        end)()
        """
    )
    return [out[1], out[2], out[3]]


@check
def the_laser_rail_glows_follow_the_glow_gate():
    try:
        synth = rail_muted(rail_world("synth"))
        mini = rail_muted(rail_world("mini"))
        off = rail_muted(rail_world("synth", glow=False))
    except LuaError as err:
        raise AssertionError("laser rail did not build in the harness world: %s" % err)
    assert synth == [0, 0, 0], synth
    # the spark (third) is the laser head, the look itself: the bloom follows the gate, and the spark stays on every glowless
    # theme but Minimalist, where a flat bar has no glow ball at its tip
    assert mini == [1, 1, 1], mini
    assert off == [1, 1, 0], off


TOKEN_COPIES = {
    "FrameStyles.lua": [("VIOLET", "COLOR_BORDER"), ("PINK", "COLOR_HEALTH"), ("CYAN", "COLOR_MANA"), ("MUTED", "COLOR_MUTED")],
    "FrameParts.lua": [("VIOLET", "COLOR_BORDER"), ("CYAN", "COLOR_POWER")],
    "FrameExtras.lua": [("PINK", "COLOR_HEALTH")],
    "FrameAuras.lua": [("OWN", "COLOR_CARET_POWER")],
    "FrameAurasEngine.lua": [("OWN_COLOR", "COLOR_CARET_POWER")],
    "UnitFrames.lua": [("COLOR_REACTION_FRIEND", "COLOR_FRIEND")],
}


@check
def file_scope_token_copies_are_bound():
    for name, pairs in TOKEN_COPIES.items():
        text = src(UF / name)
        for var, token in pairs:
            assert re.search(r'^local %s\s*= Bind\(\{[^}]*\}, "%s"\)' % (var, token), text, re.M), (name, var)
        assert 'T.bound) == "table"' in text, name


@check
def a_bound_copy_follows_the_token_and_synthwave_keeps_its_numbers():
    early = (
        'files[#files + 1] = { "copy.lua", "local _, FS = ...; COPY = FS.Theme.Bind({ 1, 0.302, 0.847, 1 }, \'COLOR_CARET_POWER\')" }'
    )
    lua = TT.world(TT.profile('{ ["theme.id"] = "viking" }'), extra=early)
    lua.execute(
        """
        local c = Theme.COLOR_CARET_POWER
        near(COPY[1], c[1]) near(COPY[2], c[2]) near(COPY[3], c[3]) eq(COPY[4], 1)
        """
    )
    lua = TT.world(TT.profile('{ ["theme.id"] = "synth" }'), extra=early)
    lua.execute("eq(COPY[1], 1) eq(COPY[2], 0.302) eq(COPY[3], 0.847)")


@check
def the_console_reads_its_palette_again_at_build_time():
    text = src(ADDON / "Modules/ActionBars/Console.lua")
    m = re.search(r"local function Build\(g\)\n    if built then return end\n(.*?)\n    local stack", text, re.S)
    assert m, "Build header"
    body = m.group(1)
    for line in ("VR, VG, VB = Tok(Theme.COLOR_BORDER",
                 'PR, PG, PB = Tok((Theme.paletteId or Theme.materialsId) == "classic" and Theme.COLOR_GOLD or Theme.COLOR_HEALTH', "MR, MG, MB = Tok(Theme.COLOR_MUTED"):
        assert line in body, line


@check
def unit_frame_and_cast_bar_glows_and_the_threat_pulse_use_the_gates():
    assert "FS.Theme.MuteGlow(glow)" in src(UF / "UnitFrames.lua")
    assert "Theme.MuteGlow(glow)" in src(ADDON / "Modules/CastBars/CastBars.lua")
    assert 'Theme.MuteAnim(x.pulse, "anim")' in src(UF / "FrameParts.lua")
    helpers = src(ADDON / "Core/FrameHelpers.lua")
    # the spark is muted for Minimalist alone, never for the glowless themes at large
    assert "Theme.MuteGlow(bloomTop)" in helpers and "Theme.MuteMinimal(spark)" in helpers and "Theme.MuteGlow(spark)" not in helpers


@check
def the_data_bar_and_xp_bar_take_the_theme():
    xp = src(ADDON / "Modules/DataBars/XPBar.lua")
    assert 'Bind({ 0.659, 0.333, 0.969 }, "COLOR_BORDER")' in xp and 'Bind({ 1.000, 0.180, 0.592 }, "COLOR_HEALTH")' in xp
    m = re.search(r"local function Build\(\)\n    if bar then return bar end\n    ThemeColours\(\)", xp)
    assert m, "Build reads the theme colours"
    assert 'T.themeId == "synth"' in xp, "Synthwave keeps its numbers"
    assert "themed ~= FLAT_TEXTURE" in xp
    db = src(ADDON / "Modules/DataBars/DataBar.lua")
    assert 'Bind({ COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3], 0.40 }, "COLOR_POWER")' in db
    assert 'Bind({ COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3], 1 }, "COLOR_POWER")' in db
    assert "FS.FrameHelpers.ThemeFill(fill)" in db


@check
def square_shapes_bake_the_tab_ends_and_the_untapered_bars():
    media = "Interface\\\\AddOns\\\\forever-stuwave\\\\Media\\\\Textures\\\\"
    names = ["tab_slant.tga"] + ["%s_%s%s.tga" % (b, p, s) for b in ("fg_hp", "fg_mp") for p in ("track", "edge", "fill") for s in ("", "_r")]
    # the cut Minimalist keeps Synthwave's tab ends and bars; its square corners option ("minisq") bakes the square ones
    for theme, folder, baked in (("synth", None, False), ("viking", None, False), ("runestone", None, False),
                                 ("ice", None, False), ("shades", None, False), ("fire", "fire", True),
                                 ("mini", None, False), ("minisq", "minisq", True)):
        settings = '{ ["theme.id"] = "mini", ["theme.square"] = true }' if theme == "minisq" else '{ ["theme.id"] = "%s" }' % theme
        lua = TT.world(TT.profile(settings))
        for name in names:
            got = lua.eval('Theme.Tex("%s%s")' % (media, name))
            if baked:
                assert "themes" in got and got.endswith(name), (theme, name, got)
                assert (ADDON / "Media/Textures/themes" / folder / name).exists(), (theme, name)
            else:
                assert got == media.replace("\\\\", "\\") + name, (theme, name, got)


@check
def the_cast_tab_the_fighting_bars_the_aggro_swatch_and_the_xp_tooltip_read_the_theme():
    assert "Theme.Tex(TAB_SLANT_TEXTURE)" in src(ADDON / "Modules/CastBars/CastBars.lua")
    assert "Theme.Tex(path)" in src(UF / "FrameStyles.lua")
    assert src(ADDON / "Modules/Chat/ChatTabs.lua").count("FS.Theme.Tex(TAB_SLANT_TEXTURE)") == 2
    assert "Theme.Tex(TEX.slant)" in src(ADDON / "Modules/ActionBars/Console.lua")
    cfg = src(ADDON / "Modules/Config/ConfigPageBars.lua")
    assert 'T.Bind(AGGRO_PINK, "COLOR_HEALTH")' in cfg and "{ AGGRO_PINK, \"has aggro\" }" in cfg
    xp = src(ADDON / "Modules/DataBars/XPBar.lua")
    for needle in ("TIP_BG[1], TIP_BG[2], TIP_BG[3]", "TIP_MUTED[1]", "SLOT_OUTLINE_MILE[1]"):
        assert needle in xp, needle


@check
def no_em_dash_in_the_changed_files():
    paths = [HERE / "themecov3-harness.py", ADDON / "Modules/ActionBars/Console.lua", ADDON / "Core/FrameHelpers.lua"]
    paths += [ADDON / "Modules/CastBars/CastBars.lua", ADDON / "Modules/DataBars/XPBar.lua", ADDON / "Modules/DataBars/DataBar.lua"] + [UF / n for n in TOKEN_COPIES]
    for path in paths:
        assert chr(0x2014) not in src(path), path.name


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, LuaError) as err:
            print(f"FAIL  {fn.__name__}: {str(err)[:600]}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
