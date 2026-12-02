#!/usr/bin/env python3
"""Runs the real FrameStyle.lua, FrameExtras.lua, FrameStyles.lua, UnitFrames.lua and the Style tab headless to pin the whole frame styles.

Player, target, focus and boss can wear one of five whole frame looks (bars.<frame>.frameStyle). These checks pin:

  * og (the default) changes nothing: no style pieces are built, the frame is the 73 high panel it always was;
  * each style sets its own frame height (fighting 64, ring 120, minimal and arcade from their rows and the power bar);
  * leaving a style puts the OG frame back (height, chrome shown, style pieces hidden);
  * arcade: Background None hides the plate, Background opacity touches only the plate, the numbers default to percent;
  * a stored text format wins over a style's default, and the thin power bars carry no text;
  * minimal's power line is off until switched on and hides the power bar when off;
  * the damage trail and the ring take the bar values without any compare (secret stand-ins pass through);
  * the ring lights one engine curve read per dash, and never reads when the client has no curve API;
  * Mirror forces either side; Auto keeps the frame's own;
  * the Style tab rows: the Frame style section is first, style rows show only for their style, bar rows grey out under a style.

The frames, Theme and FrameHelpers are recording stubs. This is NOT the real client.

    python3 tools/framestyles-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaError, LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("bars_harness", HERE / "bars-harness.py")
BH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BH)
CWH = BH.CWH

STYLES_FILE = BH.ADDON / "Modules/UnitFrames/FrameStyles.lua"
OPTIONS_FILE = BH.ADDON / "Modules/UnitFrames/FrameOptions.lua"

SESSION = BH.SESSION.replace(
    '''if opts.noStyle ~= true then assert(load(src.extras, "@FrameExtras.lua"))("forever-stuwave", FS) end''',
    '''if opts.noStyle ~= true then assert(load(src.extras, "@FrameExtras.lua"))("forever-stuwave", FS) end
    if opts.noStyles ~= true then assert(load(src.styles, "@FrameStyles.lua"))("forever-stuwave", FS) end
    if opts.noOptions ~= true then assert(load(src.options, "@FrameOptions.lua"))("forever-stuwave", FS) end''',
)
assert SESSION != BH.SESSION

CHECKS = r"""
local T = {}
local function eq(a, b, msg)
    if a ~= b then error((msg or "mismatch") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end
local function yes(v, msg) if not v then error(msg or "expected true", 2) end end
local function boot(opts)
    opts = opts or {}
    if opts.curves then
        C_CurveUtil = { CreateCurve = function() return { SetType = function() end, AddPoint = function() end } end }
        Enum = Enum or {}
        Enum.LuaCurveType = { Step = 1 }
    end
    __session(__src, opts)
    return FS.FrameStyle, FS.Config, FS.FrameStyles
end

function T.og_is_the_default_and_builds_no_style_pieces()
    local S, C, St = boot()
    eq(S.Get("target", "frameStyle"), "og")
    eq(St.Of(FS.target), "og")
    eq(FS.target.fsx, nil, "no style pieces")
    eq(FS.target.visual:GetHeight(), 73)
    yes(not C.IsStored("bars.target.frameStyle"))
    eq(St.Height(FS.target, true), nil)
end

function T.each_style_sets_its_own_frame_height()
    local S = boot()
    S.Set("target", "frameStyle", "fighting"); eq(FS.target.visual:GetHeight(), 64)
    S.Set("target", "frameStyle", "ring"); eq(FS.target.visual:GetHeight(), 120)
    S.Set("target", "frameStyle", "minimal"); eq(FS.target.visual:GetHeight(), 22 + 4 + 3 + 2)
    S.Set("target", "mlPower", true); eq(FS.target.visual:GetHeight(), 22 + 4 + 3 + 2 + 2 + 2)
    S.Set("target", "mlThick", 5); eq(FS.target.visual:GetHeight(), 22 + 4 + 5 + 2 + 2 + 4)
    S.Set("target", "frameStyle", "arcade"); eq(FS.target.visual:GetHeight(), 16 + 16 + 6 + 14 + 5 + 14)
    S.Set("target", "mpH", 0); eq(FS.target.visual:GetHeight(), 16 + 16 + 6 + 14)
end

function T.leaving_a_style_puts_the_og_frame_back()
    local S = boot()
    S.Set("target", "frameStyle", "arcade")
    yes(FS.target.fsx.ar.root:IsShown(), "the arcade plate root shows")
    eq(FS.target.fillHost:IsShown(), false)
    S.Set("target", "frameStyle", "og")
    eq(FS.target.visual:GetHeight(), 73)
    eq(FS.target.fsx.ar.root:IsShown(), false)
    eq(FS.target.fillHost:IsShown(), true); eq(FS.target.borderHost:IsShown(), true)
    eq(FS.target.health.fsPillHeight, 16)
end

function T.arcade_background_and_opacity_touch_only_the_plate()
    local S = boot()
    S.Set("player", "frameStyle", "arcade")
    local ar = FS.player.fsx.ar
    yes(ar.plate:IsShown()); eq(ar.plate:GetAlpha(), 1)
    S.Set("player", "arBgAlpha", 60)
    eq(ar.plate:GetAlpha(), 0.6); eq(FS.player.visual:GetAlpha(), 1, "the frame is not dimmed"); eq(FS.player.health:GetAlpha(), 1)
    S.Set("player", "arBg", "none"); eq(ar.plate:IsShown(), false)
    S.Set("player", "arBg", "glass"); yes(ar.plate:IsShown())
    S.Set("player", "arBg", "bezel"); yes(ar.bezel[1]:IsShown())
end

function T.a_style_defaults_the_numbers_to_percent_and_a_stored_pick_wins()
    local S, _, St = boot()
    eq(St.Fmt(FS.target, "hpFmt"), "number", "og keeps its number")
    S.Set("target", "frameStyle", "arcade")
    eq(St.Fmt(FS.target, "hpFmt"), "percent"); eq(St.Fmt(FS.target, "mpFmt"), "percent")
    S.Set("target", "hpFmt", "both"); eq(St.Fmt(FS.target, "hpFmt"), "both")
    S.Set("target", "frameStyle", "fighting"); eq(St.Fmt(FS.target, "mpFmt"), "none", "the thin power bar carries no text")
    S.Set("target", "frameStyle", "minimal"); eq(St.Fmt(FS.target, "mpFmt"), "none")
end

function T.minimal_power_line_is_off_until_switched_on()
    local S, _, St = boot()
    __exists.target = true
    S.Set("target", "frameStyle", "minimal")
    eq(St.PowerHeight(FS.target), 0); eq(FS.target.power.shell:IsShown(), false)
    S.Set("target", "mlPower", true)
    eq(St.PowerHeight(FS.target), 2); eq(FS.target.power.shell:IsShown(), true)
end

function T.the_trail_and_the_ring_take_secret_values_without_a_compare()
    local S, _, St = boot({ curves = true })
    __exists.target = true
    S.Set("target", "frameStyle", "fighting"); S.Set("target", "fgTrail", true)
    St.OnHealth(FS.target, __SECRET, __SECRET)
    yes(FS.target.fsx.fg.trail:IsShown(), "the trail shows")
    eq(FS.target.fsx.fg.trail.max, __SECRET, "the secret max reaches the bar untouched")
    S.Set("target", "frameStyle", "ring")
    St.OnHealth(FS.target, __SECRET, __SECRET)
    eq(__errors[1], nil)
end

function T.the_ring_lights_one_curve_read_per_dash()
    local S, _, St = boot({ curves = true })
    __exists.target = true
    S.Set("target", "frameStyle", "ring")
    __pctCalls = {}
    St.Update(FS.target)
    local health, power = 0, 0
    for _, c in ipairs(__pctCalls) do if c[1] == "health" then health = health + 1 else power = power + 1 end end
    eq(health, 28, "outer dashes"); eq(power, 20, "inner dashes")
    eq(FS.target.fsx.rg.hpLit[1]:GetAlpha(), 50, "the engine's answer goes straight to the dash")
end

function T.without_a_curve_api_the_ring_makes_no_reads()
    local S, _, St = boot()
    __exists.target = true
    S.Set("target", "frameStyle", "ring")
    __pctCalls = {}
    St.Update(FS.target)
    eq(#__pctCalls, 0)
end

function T.mirror_forces_either_side_and_auto_keeps_the_frames_own()
    local S = boot()
    eq(FS.player.mirrored, false); eq(FS.target.mirrored, true)
    S.Set("player", "mirror", "on"); eq(FS.player.mirrored, true)
    S.Set("target", "mirror", "off"); eq(FS.target.mirrored, false)
    S.Set("player", "mirror", "auto"); eq(FS.player.mirrored, false)
end

function T.a_style_on_the_player_leaves_the_target_alone()
    local S = boot()
    S.Set("player", "frameStyle", "minimal")
    eq(FS.target.visual:GetHeight(), 73); eq(FS.target.fsx, nil)
end

function T.the_preview_draws_the_style()
    local S = boot()
    S.Set("target", "frameStyle", "fighting")
    local p = FS.UnitFrames.NewPreview(UIParent, "target")
    eq(p.visual:GetHeight(), 64)
    S.Set("target", "frameStyle", "og")
    p.Restyle()
    eq(p.visual:GetHeight(), 73)
end

function T.the_style_tab_has_its_rows_in_order_and_gates_them_by_style()
    local S = boot()
    local Bars = FS.ConfigBars
    eq(Bars.SECTIONS[1].title, "Frame style")
    local function row(suffix)
        for _, sec in ipairs(Bars.SECTIONS) do
            for _, r in ipairs(sec.rows) do if r.suffix == suffix then return r end end
        end
    end
    eq(row("frameStyle").options, S.FRAME_STYLES)
    eq(row("arBg").styles[1], "arcade"); eq(row("fgTrail").styles[1], "fighting"); eq(row("mlPower").styles[1], "minimal")
    yes(row("hpH").og and row("mpH").og and row("fh").og and row("glow").og and row("hpStyle").og, "bar rows are og only")
    yes(not row("hpTs").og, "text rows stay")
end

function T.copy_style_brings_the_look_and_keeps_the_size()
    local S = boot()
    S.Set("player", "frameStyle", "arcade"); S.Set("player", "hpColor", "class"); S.Set("player", "w", 300)
    S.Set("target", "w", 220)
    local ok = FS.FrameOptions.Copy("player", "target")
    yes(ok)
    eq(S.Get("target", "frameStyle"), "arcade"); eq(S.Get("target", "hpColor"), "class")
    eq(S.Get("target", "w"), 220, "width stays")
    eq(FS.target.visual:GetHeight(), 16 + 16 + 6 + 14 + 5 + 14, "the target redrew in the copied style")
    eq(FS.FrameOptions.Copy("player", "player"), false)
end

function T.reset_frame_puts_every_setting_back_and_leaves_other_frames()
    local S = boot()
    S.Set("target", "frameStyle", "ring"); S.Set("target", "fade", "combat"); S.Set("player", "frameStyle", "minimal")
    yes(FS.FrameOptions.ResetFrame("target"))
    eq(S.Get("target", "frameStyle"), "og"); eq(S.Get("target", "fade"), "off")
    eq(FS.target.visual:GetHeight(), 73)
    eq(S.Get("player", "frameStyle"), "minimal")
    yes(not FS.Config.IsStored("bars.target.frameStyle"))
end

function T.health_colour_takes_class_and_reaction_and_keeps_the_default_otherwise()
    local S = boot()
    local o = FS.FrameOptions
    UnitClass = function() return "Shaman", "SHAMAN" end
    RAID_CLASS_COLORS = { SHAMAN = { r = 0, g = 0.44, b = 0.87 } }
    UnitReaction = function() return 2 end
    local painted
    FS.target.health.SetStatusBarColor = function(_, r, g, b) painted = { r, g, b } end
    eq(o.OnHealth(FS.target), false, "default paints nothing")
    S.Set("target", "hpColor", "class"); yes(o.OnHealth(FS.target)); eq(painted[3], 0.87)
    S.Set("target", "hpColor", "reaction"); yes(o.OnHealth(FS.target)); eq(painted[1], 1)
    UnitReaction = function() return nil end
    eq(o.OnHealth(FS.target), false, "no reaction keeps the STUwave colour")
end

function T.fade_out_of_combat_dims_and_full_health_fade_uses_an_engine_curve()
    local S = boot({ curves = true })
    local o = FS.FrameOptions
    UnitAffectingCombat = function() return false end
    S.Set("target", "fade", "combat"); S.Set("target", "fadeAmt", 50)
    eq(FS.target.visual:GetAlpha(), 0.5)
    UnitAffectingCombat = function() return true end
    o.ApplyFade(FS.target); eq(FS.target.visual:GetAlpha(), 1)
    S.Set("target", "fade", "full")
    UnitExists = function() return false end
    __pctCalls = {}
    o.ApplyFade(FS.target)
    eq(#__pctCalls, 0, "no target: no curve read, and the fade is not latched off")
    UnitExists = function() return true end
    o.ApplyFade(FS.target)
    eq(#__pctCalls, 1, "one curve read")
    S.Set("target", "fade", "off"); eq(FS.target.visual:GetAlpha(), 1)
end

function T.the_new_sections_sit_after_the_power_bar_and_before_data()
    boot()
    local at = {}
    for i, sec in ipairs(FS.ConfigBars.SECTIONS) do at[sec.title] = i end
    yes(at["Power bar"] < at["Colours"] and at["Colours"] < at["Fade"] and at["Fade"] < at["Copy style"] and at["Copy style"] < at["Data"])
end

return T
"""


def boot():
    lua = LuaRuntime(unpack_returned_tuples=True, register_eval=False)
    lua.execute(CWH.MOCK)
    lua.execute(BH.PRELUDE)
    lua.globals().__session = lua.eval(SESSION)
    src = BH.sources()
    src["styles"] = STYLES_FILE.read_text(encoding="utf-8")
    src["options"] = OPTIONS_FILE.read_text(encoding="utf-8")
    lua.globals().__src = CWH.to_lua(lua, src)
    lua.globals().__protoPet = CWH.to_lua(lua, BH.proto_pet_rows())
    lua.globals().__checks = lua.execute(CHECKS)
    return lua


def main() -> int:
    names = sorted(boot().eval("__checks").keys())
    failed = 0
    for name in names:
        try:
            lua = boot()
            lua.eval("__checks")[name]()
            leaked = list(lua.eval("__errors").values())
            if leaked:
                raise LuaError(f"errors were forwarded to the error handler: {leaked}")
            print(f"ok    {name}")
        except LuaError as err:
            failed += 1
            print(f"FAIL  {name}: {err}")
    print(f"{len(names) - failed}/{len(names)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
