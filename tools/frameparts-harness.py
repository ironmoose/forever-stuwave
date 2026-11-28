#!/usr/bin/env python3
"""Runs the real FrameStyle.lua, FrameExtras.lua, FrameStyles.lua, FrameOptions.lua, FrameParts.lua, UnitFrames.lua and the Style tab headless to pin the option groups of the cut corner frame.

Portrait (01), Shape (02), Text tags (04), Power bar (07) and Effects (08) pin:

  * every default builds nothing: no parts table, the frame is the 73 high panel, the sections and rows exist;
  * Tall is 100 by 190 with both bars vertical and the power bar beside the health bar, and Stacked brings the frame back;
  * the power bar as a line or a side strip takes no height of its own; Only for hides it by power type read as plain values;
  * Corners swaps the plate for another cut and back;
  * the portrait: slab seats the data row beside it, hanging sits outside, a ring or the mosaic look in the row takes the
    portrait over from the row's own, glyph needs no face, and a portrait outside the row leaves the class icon showing;
  * Big number gets a band and a taller frame, Name bar puts the name on the health bar, name colour and case, the info line;
  * Effects: the aggro brackets, the low health wash is one engine curve read whose answer goes straight to SetAlpha, the
    execute tick sits at the picked fraction, target arrows follow the target;
  * Aggro: the border is 2 thick until Border thickness says otherwise (edges and corner brackets), and the Aggro % takes a
    side and a size, with today's place and size as the defaults;
  * a secret health value reaches the bars and the text untouched (nothing compares it);
  * the Style tab rows: sections in order, the og only rows, a row that needs another.

The frames, Theme and FrameHelpers are recording stubs. This is NOT the real client.

    python3 tools/frameparts-harness.py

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
PARTS_FILE = BH.ADDON / "Modules/UnitFrames/FrameParts.lua"

SESSION = BH.SESSION.replace(
    '''if opts.noStyle ~= true then assert(load(src.extras, "@FrameExtras.lua"))("forever-stuwave", FS) end''',
    '''if opts.noStyle ~= true then assert(load(src.extras, "@FrameExtras.lua"))("forever-stuwave", FS) end
    if opts.noStyles ~= true then assert(load(src.styles, "@FrameStyles.lua"))("forever-stuwave", FS) end
    if opts.noOptions ~= true then assert(load(src.options, "@FrameOptions.lua"))("forever-stuwave", FS) end
    if opts.noParts ~= true then assert(load(src.parts, "@FrameParts.lua"))("forever-stuwave", FS) end''',
)
assert SESSION != BH.SESSION


CHECKS = r"""
local T = {}
local function eq(a, b, msg)
    if a ~= b then error((msg or "mismatch") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end
local function yes(v, msg) if not v then error(msg or "expected true", 2) end end
local function orient(bar) bar.SetOrientation = function(self, o) self.orientation = o end; bar.orientation = "HORIZONTAL" end
local function boot(opts)
    opts = opts or {}
    if opts.curves then
        C_CurveUtil = { CreateCurve = function() return { SetType = function() end, AddPoint = function() end } end }
        Enum = Enum or {}
        Enum.LuaCurveType = { Step = 1 }
    end
    __session(__src, opts)
    for _, id in ipairs({ "player", "target", "focus" }) do
        if FS[id] then orient(FS[id].health); orient(FS[id].power) end
    end
    return FS.FrameStyle, FS.Config, FS.FrameParts
end

function T.every_default_builds_nothing_and_the_frame_is_73_high()
    local S, C = boot()
    __exists.target = true
    eq(FS.target.fp, nil, "no parts")
    eq(FS.target.visual:GetHeight(), 73)
    for _, k in ipairs({ "layout", "corners", "hpWhere", "mpPos", "lowFx", "threatFx", "ptPlace" }) do
        yes(not C.IsStored("bars.target." .. k), k .. " stores nothing")
    end
    local p = FS.UnitFrames.NewPreview(UIParent, "player")
    eq(p.fp, nil, "the preview builds nothing either")
end

function T.tall_is_a_100_by_190_column_with_vertical_bars_and_stacked_brings_it_back()
    local S = boot()
    __exists.target = true
    S.Set("target", "layout", "tall")
    eq(FS.target.visual:GetHeight(), 190)
    eq(FS.target:GetWidth(), 100)
    eq(FS.target.health.orientation, "VERTICAL"); eq(FS.target.power.orientation, "VERTICAL")
    yes(FS.target.fp.barsOn)
    S.Set("target", "layout", "stacked")
    eq(FS.target.visual:GetHeight(), 73); eq(FS.target:GetWidth(), 260)
    eq(FS.target.health.orientation, "HORIZONTAL"); eq(FS.target.power.orientation, "HORIZONTAL")
end

function T.a_line_or_a_side_strip_takes_no_height_of_its_own()
    local S = boot()
    __exists.target = true
    S.Set("target", "mpPos", "line")
    eq(FS.target.visual:GetHeight(), 35 + 16)
    S.Set("target", "mpThick", 6)
    eq(FS.target.power.fsPillHeight, 6)
    S.Set("target", "mpPos", "side")
    eq(FS.target.visual:GetHeight(), 35 + 16)
    eq(FS.target.power.orientation, "VERTICAL"); eq(FS.target.health.orientation, "HORIZONTAL")
    S.Set("target", "mpPos", "under")
    eq(FS.target.visual:GetHeight(), 73)
    eq(FS.target.power.orientation, "HORIZONTAL")
end

function T.only_for_hides_the_power_bar_by_power_type_with_plain_reads()
    local S = boot()
    __exists.target = true
    S.Set("target", "mpOnly", "mana")
    local P = FS.FrameParts
    UnitPowerType = function() return 1 end
    eq(P.PowerHeight(FS.target), 0, "a rage user gets none")
    UnitPowerType = function() return 0 end
    eq(P.PowerHeight(FS.target), nil, "a mana user keeps today's bar")
    UnitPowerType = function() return __SECRET end
    eq(P.PowerHeight(FS.target), nil, "a secret type keeps the bar and compares nothing")
    S.Set("target", "mpOnly", "me")
    eq(P.PowerHeight(FS.target), 0); eq(P.PowerHeight(FS.player), nil)
end

function T.power_colour_by_type_sets_the_colour_and_default_restores_it()
    local S = boot()
    __exists.target = true
    FS.FrameHelpers.POWER_COLORS = { [1] = { 1, 0, 0 } }
    UnitPowerType = function() return 1 end
    local painted
    FS.target.power.SetStatusBarColor = function(_, r) painted = r end
    S.Set("target", "mpColor", "type")
    FS.FrameParts.Update(FS.target)
    eq(painted, 1)
    S.Set("target", "mpColor", "default")
    FS.FrameParts.Update(FS.target)
    eq(painted, FS.Theme.COLOR_POWER[1])
end

function T.corners_swap_the_plate_and_cut_brings_it_back()
    local S = boot()
    S.Set("player", "corners", "square")
    eq(FS.player.fillHost:IsShown(), false); eq(FS.player.borderHost:IsShown(), false)
    yes(FS.player.fp.alt.square.fill:IsShown())
    S.Set("player", "corners", "slant")
    yes(FS.player.fp.alt.slant.fill:IsShown()); eq(FS.player.fp.alt.square.fill:IsShown(), false)
    S.Set("player", "bgAlpha", 40)
    eq(FS.player.fp.alt.slant.fill:GetAlpha(), 0.4)
    S.Set("player", "corners", "cut")
    yes(FS.player.fillHost:IsShown()); eq(FS.player.fp.alt.slant.fill:IsShown(), false)
end

function T.a_whole_style_is_not_touched_by_the_plate_swap()
    local S = boot()
    S.Set("player", "frameStyle", "minimal"); S.Set("player", "corners", "square")
    eq(FS.player.fp, nil)
end

function T.a_slab_portrait_seats_the_data_row_beside_it_and_leaves_the_class_icon()
    local S = boot()
    __exists.player = true
    S.Set("player", "portrait", true); S.Set("player", "ptPlace", "slab")
    local pt = FS.player.fp.pt
    yes(pt.host:IsShown()); eq(pt.host:GetWidth(), 62)
    eq(FS.player.fp.rowInset, 68)
    eq(FS.FrameParts.Detached(FS.player), true)
    S.Set("player", "ptPlace", "row")
    eq(pt.host:IsShown(), false, "the plain face in the row is the row's own again")
    eq(FS.player.fp.rowInset, 0)
end

function T.a_ring_or_the_mosaic_look_in_the_row_takes_the_portrait_over()
    local S = boot()
    __exists.target = true
    S.Set("target", "portrait", true)
    FS.FrameExtras.Update(FS.target)
    yes(FS.target.extras.portrait:IsShown(), "the row's own portrait draws a plain face")
    S.Set("target", "ptRing", "violet")
    yes(FS.target.fp.pt.host:IsShown())
    FS.FrameExtras.Update(FS.target)
    eq(FS.target.extras.portrait:IsShown(), false)
    S.Set("target", "ptStyle", "mosaic")
    yes(FS.target.fp.pt.grid:IsShown()); eq(FS.target.fp.pt.glyph:IsShown(), false)
    S.Set("target", "ptStyle", "glyph")
    yes(FS.target.fp.pt.glyph:IsShown()); eq(FS.target.fp.pt.face:IsShown(), false)
end

function T.a_tall_frame_keeps_the_portrait_in_the_row()
    local S = boot()
    S.Set("target", "portrait", true); S.Set("target", "ptPlace", "hanging"); S.Set("target", "layout", "tall")
    eq(FS.FrameParts.Place(FS.target), "row")
end

function T.the_big_number_gets_a_band_and_a_taller_frame()
    local S = boot()
    __exists.target = true
    S.Set("target", "hpWhere", "big")
    eq(FS.target.visual:GetHeight(), 73 + 40)
    yes(FS.target.fp.band:IsShown()); eq(FS.target.fp.band:GetHeight(), 40)
    S.Set("target", "hpBig", 20)
    eq(FS.target.visual:GetHeight(), 73 + 22)
    S.Set("target", "hpWhere", "bar")
    eq(FS.target.visual:GetHeight(), 73); eq(FS.target.fp.band:IsShown(), false)
    eq(S.FrameHeight("target"), 73)
end

function T.the_name_bar_puts_the_name_on_the_health_bar_and_gives_the_row_back_its_height()
    local S = boot()
    __exists.target = true
    S.Set("target", "hpWhere", "namebar")
    yes(FS.target.fp.nameMoved)
    eq(S.RowHeight("target"), 22, "the icon and level keep the row")
    S.Set("target", "classIcon", false); S.Set("target", "level", false); S.Set("target", "raidMark", false)
    eq(S.RowHeight("target"), 0)
    S.Set("target", "hpWhere", "bar")
    eq(FS.target.fp.nameMoved, false)
end

function T.the_name_bar_slots_take_the_name_the_number_or_nothing()
    local S = boot()
    __exists.target = true
    S.Set("target", "hpWhere", "namebar")
    eq(FS.target.health.text:GetAlpha(), 1)
    S.Set("target", "tagL", "hp"); S.Set("target", "tagR", "name")
    eq(FS.target.health.text:GetAlpha(), 1)
    yes(FS.target.name:IsShown())
    S.Set("target", "tagR", "none")
    eq(FS.target.name:IsShown(), false)
    S.Set("target", "tagL", "name"); S.Set("target", "tagR", "none")
    yes(FS.target.name:IsShown()); eq(FS.target.health.text:GetAlpha(), 0, "an empty number slot clears the text")
    S.Set("target", "hpWhere", "bar")
    eq(FS.target.health.text:GetAlpha(), 1)
    yes(FS.target.name:IsShown())
end

function T.name_case_and_colour_and_the_info_line()
    local S = boot()
    __exists.target = true
    FS.GetFullUnitName = function() return "Doc Brown" end
    UnitClass = function() return "Shaman", "SHAMAN" end
    RAID_CLASS_COLORS = { SHAMAN = { r = 0, g = 0.44, b = 0.87 } }
    S.Set("target", "nameCase", "caps")
    FS.FrameParts.Update(FS.target)
    eq(FS.target.name.text, "DOC BROWN")
    S.Set("target", "nameColor", "class")
    FS.FrameParts.Update(FS.target)
    S.Set("target", "infoLine", "class")
    FS.FrameParts.Update(FS.target)
    eq(FS.target.fp.info.text, "Shaman")
    FS.GetFullUnitName = function() return __SECRET end
    FS.FrameParts.Update(FS.target)
    eq(__errors[1], nil, "a secret name goes to SetText untouched")
end

function T.the_aggro_brackets_replace_the_edges()
    local S = boot()
    __exists.target = true
    S.Set("target", "threat", true)
    S.Set("target", "threatFx", "brackets")
    local ex = FS.target.extras
    eq(ex.edges[1]:IsShown(), false)
    eq(#FS.target.fp.brackets, 8)
    yes(FS.target.fp.brackets[1]:IsShown())
    S.Set("target", "threatFx", "border")
    yes(ex.edges[1]:IsShown()); eq(FS.target.fp.brackets[1]:IsShown(), false)
end

function T.the_aggro_border_is_two_thick_until_the_thickness_setting_says_otherwise()
    local S, C = boot()
    __exists.target = true
    local ex = FS.target.extras
    eq(S.Get("target", "threatW"), 2, "today's thickness is the default")
    yes(not C.IsStored("bars.target.threatW"), "the default stores nothing")
    eq(ex.edges[1].h, 2); eq(ex.edges[2].h, 2); eq(ex.edges[3].w, 2); eq(ex.edges[4].w, 2)
    S.Set("target", "threatW", 6)
    eq(ex.edges[1].h, 6, "top"); eq(ex.edges[2].h, 6, "bottom"); eq(ex.edges[3].w, 6, "left"); eq(ex.edges[4].w, 6, "right")
    S.Set("target", "threatW", 1)
    eq(ex.edges[1].h, 1); eq(ex.edges[4].w, 1)
    S.Reset("target", "threatW")
    eq(ex.edges[1].h, 2); eq(ex.edges[3].w, 2)
    -- every frame page: the player and the boss frame wear it too, and a preview follows the setting
    S.Set("player", "threatW", 5)
    eq(FS.player.extras.edges[1].h, 5)
    local p = FS.UnitFrames.NewPreview(UIParent, "target")
    S.Set("target", "threatW", 4)
    p.Restyle()
    eq(p.extras.edges[2].h, 4, "the preview")
end

function T.the_aggro_corner_brackets_are_ten_long_and_two_thick_and_grow_with_the_thickness()
    local S = boot()
    __exists.target = true
    S.Set("target", "threat", true)
    S.Set("target", "threatFx", "brackets")
    local list = FS.target.fp.brackets
    eq(list[1].w, 10, "arm length today"); eq(list[1].h, 2, "thickness today")
    eq(list[2].w, 2); eq(list[2].h, 10)
    S.Set("target", "threatW", 6)
    eq(list[1].h, 6); eq(list[2].w, 6)
    yes(list[1].w >= 10 and list[2].h >= 10 and list[1].w > list[1].h, "an arm stays longer than it is thick")
    S.Set("target", "threatW", nil)
    eq(list[1].w, 10); eq(list[1].h, 2)
end

function T.the_aggro_percent_sits_top_right_at_size_ten_until_the_side_and_size_say_otherwise()
    local S, C = boot()
    __exists.target = true
    local x, v = FS.target.extras, FS.target.visual
    eq(S.Get("target", "threatSide"), "right"); eq(S.Get("target", "threatSize"), 10)
    yes(not C.IsStored("bars.target.threatSide") and not C.IsStored("bars.target.threatSize"), "defaults store nothing")
    eq(#x.pct.points, 1)
    local at = x.pct.points[1]
    eq(at.point, "BOTTOMRIGHT"); eq(at.rel, v); eq(at.relPoint, "TOPRIGHT"); eq(at.x, 0); eq(at.y, 2)
    eq(x.pct.fontSize, 10)
    S.Set("target", "threatSide", "left")
    eq(#x.pct.points, 1)
    at = x.pct.points[1]
    eq(at.point, "BOTTOMLEFT"); eq(at.rel, v); eq(at.relPoint, "TOPLEFT"); eq(at.y, 2)
    S.Set("target", "threatX", 12)
    eq(x.pct.points[1].x, 12, "the offset still moves it to the right, below 0 to the left")
    S.Set("target", "threatSize", 18)
    eq(x.pct.fontSize, 18)
    S.Set("target", "threatSide", "right"); S.Set("target", "threatX", 0); S.Reset("target", "threatSize")
    at = x.pct.points[1]
    eq(at.point, "BOTTOMRIGHT"); eq(at.x, 0); eq(x.pct.fontSize, 10)
end

function T.the_aggro_rows_have_a_tip_and_wait_for_their_switch()
    boot()
    local rows = {}
    for _, sec in ipairs(FS.ConfigBars.SECTIONS) do
        if sec.title == "Aggro" then for _, r in ipairs(sec.rows) do if r.suffix then rows[r.suffix] = r end end end
    end
    for _, k in ipairs({ "threatW", "threatSide", "threatSize" }) do
        yes(rows[k], "row " .. k); yes(type(rows[k].tip) == "string" and #rows[k].tip > 0, k .. " has a ? tip")
    end
    eq(rows.threatW.needs, "threat"); eq(rows.threatW.min, 1); eq(rows.threatW.max, 6)
    eq(rows.threatSide.needs, "threatPct"); eq(rows.threatSize.needs, "threatPct")
    local function has(row, frame) for _, f in ipairs(row.frames) do if f == frame then return true end end return false end
    yes(has(rows.threatW, "player") and has(rows.threatW, "party") and has(rows.threatW, "raid") and not has(rows.threatW, "pet"))
    yes(not has(rows.threatSide, "player") and has(rows.threatSide, "party") and has(rows.threatSize, "raid"))
end

function T.the_low_health_wash_is_one_curve_read_and_its_answer_goes_to_set_alpha()
    local S = boot({ curves = true })
    __exists.target = true
    S.Set("target", "lowFx", "wash")
    __pctCalls = {}
    FS.FrameParts.OnHealth(FS.target)
    eq(#__pctCalls, 1, "one read")
    eq(FS.target.fp.wash:GetAlpha(), 50, "the engine's answer")
    S.Set("target", "lowFx", "off")
    eq(FS.target.fp.wash:IsShown(), false)
end

function T.without_a_curve_api_the_wash_stays_clear()
    local S = boot()
    __exists.target = true
    S.Set("target", "lowFx", "wash")
    __pctCalls = {}
    FS.FrameParts.OnHealth(FS.target)
    eq(#__pctCalls, 0); eq(FS.target.fp.wash:GetAlpha(), 0)
end

function T.the_execute_tick_sits_at_the_picked_fraction()
    local S = boot()
    S.Set("target", "execTick", true); S.Set("target", "execAt", 25)
    local tick = FS.target.fp.tick
    yes(tick:IsShown())
    S.Set("target", "execTick", false)
    eq(tick:IsShown(), false)
end

function T.target_arrows_follow_the_unit_you_target()
    local S = boot()
    __exists.focus = true
    S.Set("focus", "arrows", true)
    UnitIsUnit = function() return false end
    FS.FrameParts.Update(FS.focus)
    eq(FS.focus.fp.arrows.host:IsShown(), false)
    UnitIsUnit = function() return true end
    FS.FrameParts.Update(FS.focus)
    yes(FS.focus.fp.arrows.host:IsShown())
    UnitIsUnit = function() return __SECRET end
    FS.FrameParts.Update(FS.focus)
    eq(FS.focus.fp.arrows.host:IsShown(), false, "a secret answer shows nothing and compares nothing")
end

function T.the_preview_draws_each_part()
    local S = boot()
    S.Set("target", "lowFx", "wash"); S.Set("target", "execTick", true); S.Set("target", "infoLine", "type")
    S.Set("target", "mpPos", "line")
    local p = FS.UnitFrames.NewPreview(UIParent, "target")
    yes(p.fp.wash:IsShown()); yes(p.fp.tick:IsShown()); eq(p.fp.info.text, "Humanoid")
    eq(p.visual:GetHeight(), 35 + 16)
end

function T.the_style_tab_has_its_sections_in_order_and_its_rows()
    boot()
    local at, rows = {}, {}
    for i, sec in ipairs(FS.ConfigBars.SECTIONS) do
        at[sec.title] = i
        for _, r in ipairs(sec.rows) do if r.suffix then rows[r.suffix] = r end end
    end
    yes(at["Frame"] < at["Shape"] and at["Shape"] < at["Health bar"], "Shape after Frame")
    yes(at["Colours"] < at["Text tags"] and at["Text tags"] < at["Effects"] and at["Effects"] < at["Fade"])
    for _, k in ipairs({ "layout", "corners", "mirror", "ptStyle", "ptPlace", "ptSize", "ptRing", "hpWhere", "tagL", "tagR", "hpBig", "nameColor",
        "nameCase", "infoLine", "mpPos", "mpThick", "mpColor", "mpOnly", "threatFx", "lowFx", "lowAt", "execTick", "execAt", "arrows" }) do
        yes(rows[k], "row " .. k)
    end
    yes(rows.layout.og and rows.corners.og and rows.mpPos.og and rows.hpWhere.og and rows.ptPlace.og, "og only rows")
    yes(not rows.lowFx.og and not rows.arrows.og and not rows.mirror.og, "effects and mirror work in every style")
    eq(rows.ptPlace.needs, "portrait"); eq(rows.hpBig.only[2], "big"); eq(rows.threatFx.needs, "threat")
    eq(#FS.ConfigBars.SECTIONS[at["Shape"]].rows, 3)
    local count = 0
    for _, sec in ipairs(FS.ConfigBars.SECTIONS) do for _, r in ipairs(sec.rows) do if r.suffix == "portrait" then count = count + 1 end end end
    eq(count, 1, "one Portrait switch, no duplicate")
end

function T.copy_style_brings_the_new_looks()
    local S = boot()
    S.Set("player", "corners", "square"); S.Set("player", "lowFx", "wash"); S.Set("player", "mpPos", "line")
    yes(FS.FrameOptions.Copy("player", "target"))
    eq(S.Get("target", "corners"), "square"); eq(S.Get("target", "lowFx"), "wash"); eq(S.Get("target", "mpPos"), "line")
    FS.FrameOptions.ResetFrame("target")
    eq(S.Get("target", "corners"), "cut"); eq(FS.target.visual:GetHeight(), 73)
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
    src["parts"] = PARTS_FILE.read_text(encoding="utf-8")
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
