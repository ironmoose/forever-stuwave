#!/usr/bin/env python3
"""Checks for the theme coverage helpers in Core/Theme.lua (FxA, MuteGlow, MuteAnim, Bind) and the cut helpers that follow the
picked shape (AddCutPillCaps, AddGatedCutCorner).

Runs the real Theme.lua, Layout.lua, Config.lua and ThemeTokens.lua headless (the themetokens harness's world), NOT the client:

  * Synthwave answers every helper with today's value: FxA returns the alpha untouched, MuteGlow and MuteAnim leave the
    region and the group alone, a bound colour keeps its numbers
  * Minimalist (and a switch off) zero the alpha, hide a glow and keep it hidden through later colour, alpha and show calls,
    and a muted group's Play does nothing
  * a themed scanline strength scales a module's scanline alpha
  * a bound colour follows the token for a picked theme and keeps its own alpha
  * the cut pill caps keep four pieces under Synthwave and take the per corner layout under a shaped theme
  * the nameplate wedge is built for Synthwave and not for a shape with no bottom-right cut
  * source rules: no em dash in the new code, the module files read the helpers through a guard

    python3 tools/themecov-harness.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("themetokens_harness", HERE / "themetokens-harness.py")
TT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(TT)
from lupa.luajit21 import LuaError  # noqa: E402

ADDON = HERE.parent / "forever-stuwave"

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


BIND_FILE = (
    'files[#files + 1] = { "bind.lua", "local _, FS = ...; '
    "BOUND = FS.Theme.Bind({ 0.133, 0.878, 1, 0.8 }, 'COLOR_POWER'); BOUND_ID = BOUND\" }"
)


def pick(theme: str, extra: str = "", **toggles) -> "TT.LuaRuntime":
    settings = '{ ["theme.id"] = "%s"' % theme
    for k, v in toggles.items():
        settings += ', ["theme.%s"] = %s' % (k, "true" if v else "false")
    settings += " }"
    return TT.world(TT.profile(settings), extra=extra)


TEX = """
function __tex()
    local t = { alpha = 1, shown = true, rgba = {} }
    function t:SetVertexColor(r, g, b, a) self.rgba = { r, g, b, a } end
    function t:SetAlpha(a) self.alpha = a end
    function t:Show() self.shown = true end
    function t:Hide() self.shown = false end
    function t:SetShown(v) self.shown = v end
    return t
end
function __group()
    local g = { played = 0 }
    function g:Play() self.played = self.played + 1 end
    function g:Stop() end
    return g
end
"""


@check
def synthwave_answers_every_helper_with_todays_value():
    lua = pick("synth", extra=BIND_FILE)
    lua.execute(TEX)
    lua.execute(
        """
        eq(Theme.FxA("scan", 0.4), 0.4) eq(Theme.FxA("glow", 0.55), 0.55) eq(Theme.FxA("blink", 1), 1)
        local t = __tex()
        ok(Theme.MuteGlow(t) == t, "same region")
        t:SetVertexColor(1, 1, 1, 0.5) eq(t.rgba[4], 0.5) t:SetAlpha(0.7) eq(t.alpha, 0.7) t:Show() eq(t.shown, true)
        ok(t.fsGlowMuted == nil, "not muted")
        local g = __group()
        ok(Theme.MuteAnim(g, "march") == g, "same group")
        g:Play() eq(g.played, 1)
        eq(BOUND[1], 0.133) eq(BOUND[2], 0.878) eq(BOUND[4], 0.8)
        """
    )


@check
def minimalist_zeroes_the_alpha_hides_a_glow_and_stops_a_group():
    lua = pick("mini")
    lua.execute(TEX)
    lua.execute(
        """
        eq(Theme.FxA("scan", 0.4), 0) eq(Theme.FxA("glow", 0.55), 0) eq(Theme.FxA("caret", 1), 0)
        local t = __tex()
        Theme.MuteGlow(t)
        eq(t.shown, false)
        t:SetVertexColor(1, 0, 0, 0.9) eq(t.rgba[4], 0)
        t:SetAlpha(1) eq(t.alpha, 0)
        t:Show() eq(t.shown, false) t:SetShown(true) eq(t.shown, false)
        local g = __group()
        Theme.MuteAnim(g, "march")
        g:Play() eq(g.played, 0)
        """
    )


@check
def a_single_switch_off_mutes_only_its_own():
    lua = pick("synth", glow=False)
    lua.execute(TEX)
    lua.execute(
        """
        eq(Theme.FxA("glow", 0.5), 0) eq(Theme.FxA("scan", 0.4), 0.4)
        local t = __tex() Theme.MuteGlow(t) eq(t.shown, false)
        local g = __group() Theme.MuteAnim(g, "blink") g:Play() eq(g.played, 1)
        """
    )
    lua = pick("synth", scan=False)
    lua.execute(
        """
        eq(Theme.FxA("scan", 0.4), 0) eq(Theme.FxA("glow", 0.5), 0.5)
        """
    )


@check
def a_themed_scanline_strength_scales_a_module_alpha():
    lua = pick("shades")
    lua.execute(
        """
        local want = 0.4 * (Theme.SCANLINE_ALPHA / 0.25)
        ok(Theme.SCANLINE_ALPHA > 0, "shades keeps a scanline")
        near(Theme.FxA("scan", 0.4), want, "scaled")
        """
    )


@check
def a_bound_colour_follows_the_token_and_keeps_its_alpha():
    lua = pick("viking", extra=BIND_FILE)
    lua.execute(
        """
        local c = Theme.COLOR_POWER
        near(BOUND[1], c[1]) near(BOUND[2], c[2]) near(BOUND[3], c[3])
        eq(BOUND[4], 0.8)
        ok(math.abs(BOUND[1] - 0.133) > 0.01 or math.abs(BOUND[3] - 1) > 0.01, "differs from Synthwave cyan")
        """
    )


@check
def the_cut_pill_caps_follow_the_shape():
    # Minimalist is cut like Synthwave by default; its square corners option is the one with no cut at all
    for theme, square, shaped in (("synth", False, False), ("viking", False, True), ("mini", False, False),
                                  ("mini", True, True), ("fire", False, True)):
        lua = pick(theme, square=True) if square else pick(theme)
        n = lua.eval(
            """
            (function()
                local parent, bar = CreateFrame("Frame"), CreateFrame("StatusBar")
                local caps = Theme.AddCutPillCaps(parent, bar, { 1, 1, 1, 1 }, 6, 16)
                caps.SetColor(1, 0, 0, 1) caps.SetDesaturated(true) caps.SetRadius(4, 12) caps.SetShown(true)
                return #caps.textures
            end)()
            """
        )
        assert n == (10 if shaped else 4), (theme, square, n)


@check
def the_nameplate_wedge_needs_a_bottom_right_cut():
    lua = pick("synth")
    assert lua.eval('Theme.AddGatedCutCorner(CreateFrame("Frame"), CreateFrame("Frame"), { 0, 0, 0, 1 }, 6) ~= nil')
    for theme, square, built in (("mini", True, False), ("mini", False, True), ("fire", False, False), ("viking", False, True)):
        lua = pick(theme, square=True) if square else pick(theme)
        got = lua.eval('Theme.AddGatedCutCorner(CreateFrame("Frame"), CreateFrame("Frame"), { 0, 0, 0, 1 }, 6) ~= nil')
        assert got == built, (theme, square, got)


@check
def a_file_loaded_before_theme_queues_its_colours_and_the_swap_reaches_them():
    early = (
        'table.insert(files, 1, { "early.lua", "local _, FS = ...; EARLY = { 1, 0.18, 0.592, 0.5 }; '
        "FS.themeBindQueue = { { EARLY, 'COLOR_HEALTH' } }\" })"
    )
    lua = pick("viking", extra=early)
    lua.execute(
        """
        local c = Theme.COLOR_HEALTH
        near(EARLY[1], c[1]) near(EARLY[2], c[2]) near(EARLY[3], c[3]) eq(EARLY[4], 0.5)
        ok(math.abs(EARLY[2] - 0.18) > 0.005 or math.abs(EARLY[3] - 0.592) > 0.005, "viking pink differs")
        """
    )
    lua = pick("synth", extra=early)
    lua.execute("eq(EARLY[1], 1) eq(EARLY[2], 0.18) eq(EARLY[3], 0.592)")


@check
def square_top_left_themes_bake_the_totem_piece_and_the_minimap_mask():
    media = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
    names = ["totem_piece_fill.tga", "totem_piece_scan.tga", "totem_piece_glow.tga", "totem_piece_edge.tga", "mask_minimap_tl.tga"]
    # square corners are Minimalist's option: the cut Minimalist keeps Synthwave's pieces, "minisq" bakes its own
    for theme, folder, baked in (("synth", None, False), ("viking", None, False), ("ice", None, False), ("fire", "fire", True),
                                 ("mini", None, False), ("minisq", "minisq", True)):
        lua = pick("mini", square=True) if theme == "minisq" else pick(theme)
        for name in names:
            got = lua.eval('Theme.Tex("%s%s")' % (media.replace("\\", "\\\\"), name))
            if theme == "viking" and name == "mask_minimap_tl.tga":
                # the iron themes bake a stepped map mask of their own
                assert "themes" in got and got.endswith(name), (theme, name, got)
                continue
            if baked:
                assert "themes" in got and got.endswith(name), (theme, name, got)
                assert (ADDON / "Media/Textures/themes" / folder / name).exists(), (theme, name)
            else:
                assert got == media + name, (theme, name, got)


@check
def the_pet_dock_minimap_and_totem_piece_read_the_shape():
    dock = (ADDON / "Modules/Pet/PetDock.lua").read_text(encoding="utf-8")
    assert "TopLeftCut()" in dock and dock.count("TopLeftCut() > 0") >= 2 and "MuteGlow" in dock
    mini = (ADDON / "Modules/Minimap/Minimap.lua").read_text(encoding="utf-8")
    assert "T.Tex(MASK_MINIMAP_TEXTURE)" in mini
    piece = (ADDON / "Modules/ActionBars/TotemPiece.lua").read_text(encoding="utf-8")
    assert "FS.Theme.Tex(path)" in piece


@check
def the_module_files_read_the_helpers_through_a_guard_and_hold_no_em_dash():
    bad = []
    for path in ADDON.rglob("*.lua"):
        text = path.read_text(encoding="utf-8")
        for needle in ("Theme.MuteGlow(", "Theme.MuteAnim(", "Theme.FxA("):
            for line in text.splitlines():
                s = line.strip()
                if needle in s and not s.startswith("--") and "function Theme." not in s:
                    guarded = ("MuteGlow" in s and "if " in s) or ("MuteAnim" in s and "if " in s) or "and" in s or "or " in s
                    if not guarded and path.name not in ("Theme.lua",):
                        bad.append((path.name, s[:80]))
    assert not bad, bad[:3]
    for path in (HERE / "themecov-harness.py", ADDON / "Core/Theme.lua"):
        assert chr(0x2014) not in path.read_text(encoding="utf-8"), path.name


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
