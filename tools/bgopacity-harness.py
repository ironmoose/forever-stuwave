#!/usr/bin/env python3
"""Checks for background opacity (Core/Backgrounds.lua, the Backgrounds page) and the empty slot opacity of the action bars.

Part 1 runs the real Theme.lua, Layout.lua, Config.lua and Backgrounds.lua headless in the themetokens harness's permissive
stub of the client (NOT the client), with a saved ForeverSTUwaveDB per check, and pins:

  * DEFAULTS CHANGE NOTHING: every surface answers 100%, an alpha asked through Theme.BgAlpha comes back exactly as given, a
    tagged fill is not written to at all, a Theme.BgSet fill gets exactly the alpha its owner gave it
  * the global setting scales the alpha of tagged fills only: an untouched region (a border, a bar) is never written to
  * a surface that sets its own value wins over the global one; its value is ignored while its switch is off
  * an existing per frame Background opacity multiplies under the global one (frame alpha times the surface's factor)
  * a change applies to every tagged fill at once, whether it came from the page or from a profile switch, and the surface's
    listeners hear it
  * a garbage value cannot make a fill invisible or brighter than its own alpha
  * the Theme helpers (AddPanelChrome, AddRoundedFill, AddCutSliceFill) tag what they draw when told which surface, tag a panel
    as Bags and panels by default, and leave a panel alone when it is asked to (the settings window, the layout editor)
  * the settings window and the layout editor keep their panels opaque, whatever the global value says
  * only alpha is ever written: Backgrounds.lua never shows, hides or reads health or power

Part 2 runs the real ActionBars.lua in the actionbars harness's mock client and pins the empty slot opacity: 30% by default on
every bar, 0 to 100 live, a filled slot untouched, an action dragged on or off follows at once, every slot shows while
something is on the cursor, combat changes alpha only (no Show, Hide or protected write), and the per bar Look and Hide
empty slots settings still work.

Part 3 pins where each surface's fills are routed (the source files name their surface), the toc order, the page's rows, and
that no em or en dash and no developer vocabulary got into the new files.

    python3 tools/bgopacity-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ADDON = HERE.parent / "forever-stuwave"

try:
    from lupa.luajit21 import LuaError
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")


def load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TT = load("themetokens_harness", "themetokens-harness.py")
ABH = load("actionbars_harness", "actionbars-harness.py")
BLH = load("barlayout_harness", "barlayout-harness.py")

SURFACES = ["console", "bars", "chat", "unit", "party", "pet", "databar", "panels", "tracker"]
BACKGROUNDS = ADDON / "Core/Backgrounds.lua"
PAGE = ADDON / "Modules/Config/ConfigPageBackgrounds.lua"
TOC = ADDON / "forever-stuwave.toc"

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# ---- part 1: the helper -------------------------------------------------------------------------------------------------

HELPERS = r"""
-- a fill or a border as the checks see it: SetAlpha is the only thing the helper may call
function region()
    local r = { alpha = 1, sets = 0, extra = 0 }
    function r:SetAlpha(a) self.alpha = a; self.sets = self.sets + 1 end
    function r:GetAlpha() return self.alpha end
    function r:Show() self.extra = self.extra + 1 end
    function r:Hide() self.extra = self.extra + 1 end
    return r
end
function Set(key, value) assert(Config.Set(key, value) == true, "Config.Set refused " .. key) end
function every(fn) for _, s in ipairs(SURFACES) do fn(s) end end
"""


def world(db: str = "nil") -> "TT.LuaRuntime":
    """Theme, Layout, Config and Backgrounds loaded in .toc order, ADDON_LOADED fired once, `db` the saved variable."""
    lua = TT.new_lua()
    lua.globals().src_theme = read(TT.THEME)
    lua.globals().src_layout = read(TT.LAYOUT)
    lua.globals().src_config = read(TT.CONFIG)
    lua.globals().src_bg = read(BACKGROUNDS)
    lua.execute(
        f"""
        local db = {db}
        local files = {{ {{ "Theme.lua", src_theme }}, {{ "Layout.lua", src_layout }}, {{ "Config.lua", src_config }},
            {{ "Backgrounds.lua", src_bg }}, {{ "ADDON_LOADED" }} }}
        FS = __boot(files, db)
        Theme = FS.Theme
        Config = FS.Config
        BG = FS.Backgrounds
        SURFACES = {{ {", ".join(f'"{s}"' for s in SURFACES)} }}
        """
    )
    lua.execute(HELPERS)
    return lua


def profile(settings: str) -> str:
    return TT.profile(settings)


@check
def the_helper_is_on_theme_and_every_surface_has_its_settings():
    lua = world(profile("{}"))
    lua.execute(
        """
        for _, name in ipairs({ "BgFactor", "BgAlpha", "BgSet", "BgTag", "BgOnChange" }) do
            ok(type(Theme[name]) == "function", "Theme." .. name)
        end
        eq(BG.GLOBAL_KEY, "bg.all")
        eq(Config.GetDefault("bg.all"), 100)
        eq(#BG.SURFACES, 9, "nine parts")
        every(function(s)
            eq(Config.GetDefault("bg." .. s .. ".own"), false, s .. " follows the global value until told")
            eq(Config.GetDefault("bg." .. s .. ".opacity"), 100, s)
        end)
        local seen = {}
        for _, row in ipairs(BG.SURFACES) do
            ok(type(row.label) == "string" and row.label ~= "" and type(row.tip) == "string" and row.tip ~= "", row.key)
            seen[row.key] = true
        end
        every(function(s) ok(seen[s], s .. " is listed") end)
        """
    )


@check
def defaults_change_nothing():
    lua = world(profile("{}"))
    lua.execute(
        """
        every(function(s)
            eq(BG.Percent(s), 100, s)
            eq(Theme.BgFactor(s), 1, s)
            eq(Theme.BgAlpha(s, 0.8), 0.8, s .. " alpha comes back exactly")
            eq(Theme.BgAlpha(s, 0.47), 0.47, s)
            eq(Theme.BgAlpha(s, 0.9375), 0.9375, s)
            local tagged = region()
            ok(Theme.BgTag(s, tagged) == tagged, "BgTag returns the region")
            eq(tagged.sets, 0, s .. ": a tagged fill is not written to at the default")
            local set = region()
            Theme.BgSet(s, set, 0.47)
            eq(set.alpha, 0.47, s .. ": a set fill wears its own alpha")
            eq(set.sets, 1)
        end)
        eq(Theme.BgFactor("a surface nobody listed"), 1)
        eq(Theme.BgAlpha("plates", 0.8), 0.8, "plates follow the global value only")
        """
    )


@check
def the_global_value_scales_fills_and_never_touches_a_border():
    lua = world(profile("{}"))
    lua.execute(
        """
        local border, text, bar = region(), region(), region()
        local fills = {}
        every(function(s)
            fills[s] = { tag = region(), set = region() }
            Theme.BgTag(s, fills[s].tag)
            Theme.BgSet(s, fills[s].set, 0.8)
        end)
        Set("bg.all", 50)
        every(function(s)
            near(Theme.BgFactor(s), 0.5, s)
            near(fills[s].tag.alpha, 0.5, s .. " tagged fill")
            near(fills[s].set.alpha, 0.4, s .. " fill with its own alpha")
            near(Theme.BgAlpha(s, 0.8), 0.4, s .. " asked alpha")
        end)
        Set("bg.all", 0)
        every(function(s) near(fills[s].tag.alpha, 0, s) near(fills[s].set.alpha, 0, s) end)
        Set("bg.all", 100)
        every(function(s) near(fills[s].tag.alpha, 1, s .. " back to the full alpha") near(fills[s].set.alpha, 0.8, s) end)
        eq(border.sets + text.sets + bar.sets, 0, "a region nobody tagged is never written to")
        """
    )


@check
def a_surface_with_its_own_value_wins_over_the_global_one():
    lua = world(profile("{}"))
    lua.execute(
        """
        local chat, unit = region(), region()
        Theme.BgTag("chat", chat)
        Theme.BgTag("unit", unit)
        Set("bg.all", 50)
        Set("bg.chat.opacity", 20)
        near(chat.alpha, 0.5, "the value is ignored while its switch is off")
        Set("bg.chat.own", true)
        near(chat.alpha, 0.2, "own value on")
        near(unit.alpha, 0.5, "another part keeps following the global value")
        near(Theme.BgFactor("chat"), 0.2)
        Set("bg.chat.opacity", 100)
        near(chat.alpha, 1, "an own value of 100 beats a lower global one")
        Set("bg.all", 10)
        near(chat.alpha, 1) near(unit.alpha, 0.1)
        Set("bg.chat.own", false)
        near(chat.alpha, 0.1, "back to following")
        Set("bg.all", 100)
        Set("bg.unit.own", true) Set("bg.unit.opacity", 0)
        near(unit.alpha, 0, "own value 0 hides that fill alone")
        near(chat.alpha, 1)
        """
    )


@check
def an_existing_frame_background_opacity_multiplies_under_the_global_value():
    lua = world(profile("{}"))
    lua.execute(
        """
        -- a unit frame's Background opacity 47% under a global 50%, then under its own 20%
        local fill = region()
        Theme.BgSet("unit", fill, 0.47)
        near(fill.alpha, 0.47)
        Set("bg.all", 50)
        near(fill.alpha, 0.235, "frame alpha times the global factor")
        Theme.BgSet("unit", fill, 0.8)
        near(fill.alpha, 0.4, "the frame's own setting changed: its new alpha times the same factor")
        Set("bg.unit.own", true) Set("bg.unit.opacity", 20)
        near(fill.alpha, 0.16, "frame alpha times the part's own factor")
        near(Theme.BgAlpha("chat", 0.85), 0.425, "chat fill 85% under the global 50%")
        -- a frame setting of 0 stays 0 whatever the global value is
        Theme.BgSet("unit", fill, 0)
        near(fill.alpha, 0)
        Set("bg.all", 100) Set("bg.unit.own", false)
        near(fill.alpha, 0)
        """
    )


@check
def a_change_reaches_every_fill_at_once_and_the_listeners_hear_it():
    lua = world(profile("{}"))
    lua.execute(
        """
        local heard = {}
        Theme.BgOnChange(function(surface) heard[#heard + 1] = surface or "all" end)
        local fills = {}
        for i = 1, 40 do fills[i] = region() Theme.BgTag("party", fills[i]) end
        Set("bg.all", 30)
        for i = 1, 40 do near(fills[i].alpha, 0.3) end
        eq(heard[#heard], "all")
        Set("bg.party.own", true)
        eq(heard[#heard], "party")
        Set("bg.party.opacity", 60)
        eq(heard[#heard], "party")
        near(fills[7].alpha, 0.6)
        Set("bg.chat.own", true)
        eq(heard[#heard], "chat")
        ok(#heard >= 4, "one call for each change")
        -- a listener that throws cannot stop the others or the write
        Theme.BgOnChange(function() error("a bad listener") end)
        local last
        Theme.BgOnChange(function(surface) last = surface or "all" end)
        Set("bg.all", 70)
        eq(last, "all")
        near(fills[1].alpha, 0.6, "party still follows its own value")
        near(Theme.BgFactor("unit"), 0.7)
        """
    )


@check
def a_saved_value_applies_at_login_and_a_profile_switch_reapplies():
    both = (
        "{ profiles = { Default = { settings = { [\"bg.all\"] = 40 }, layout = { v = 1, frames = {} }, modules = {} },"
        " Other = { settings = { [\"bg.all\"] = 80, [\"bg.chat.own\"] = true, [\"bg.chat.opacity\"] = 10 },"
        " layout = { v = 1, frames = {} }, modules = {} } },"
        " profileKeys = {}, profileLabels = {}, profilesVersion = 1, modulesMigrated = true }"
    )
    lua = world(both)
    lua.execute(
        """
        near(Theme.BgFactor("unit"), 0.4, "the saved profile is read at once")
        local chat, unit = region(), region()
        Theme.BgTag("chat", chat) Theme.BgTag("unit", unit)
        near(chat.alpha, 0.4) near(unit.alpha, 0.4)
        ok(Config.SetActiveProfile("Other"))
        near(unit.alpha, 0.8, "the other profile's global value")
        near(chat.alpha, 0.1, "and its own value for chat")
        ok(Config.SetActiveProfile("Default"))
        near(unit.alpha, 0.4) near(chat.alpha, 0.4)
        -- built before the saved settings were readable: the login pass paints it again
        local early = region()
        Theme.BgTag("tracker", early)
        early.alpha = 1
        __fire("PLAYER_LOGIN")
        near(early.alpha, 0.4, "the login pass")
        """
    )


@check
def a_garbage_value_cannot_make_a_fill_invisible_or_brighter():
    lua = world(profile("{}"))
    lua.execute(
        """
        local r = region()
        Theme.BgSet("chat", r, 0.8)
        for _, bad in ipairs({ 250, 1e9, 100.5 }) do
            Set("bg.all", bad)
            near(Theme.BgFactor("chat"), 1, tostring(bad) .. " is held to 100%")
            near(r.alpha, 0.8)
        end
        for _, bad in ipairs({ -5, -1e9 }) do
            Set("bg.all", bad)
            near(Theme.BgFactor("chat"), 0, tostring(bad) .. " is held to 0%")
        end
        Set("bg.all", "lots")
        near(Theme.BgFactor("chat"), 1, "text is the default")
        Set("bg.all", 0 / 0)
        near(Theme.BgFactor("chat"), 1, "NaN is the default")
        Set("bg.all", 100)
        Set("bg.chat.own", true)
        Set("bg.chat.opacity", 300)
        near(Theme.BgFactor("chat"), 1)
        Set("bg.chat.opacity", -3)
        near(Theme.BgFactor("chat"), 0)
        -- a base alpha that is not a number is treated as full
        local odd = region()
        Theme.BgSet("chat", odd, nil)
        near(odd.alpha, 0)
        Set("bg.chat.own", false)
        near(odd.alpha, 1)
        Theme.BgSet("chat", odd, "x")
        near(odd.alpha, 1)
        near(Theme.BgAlpha("chat", nil), 1)
        near(Theme.BgAlpha("chat", "x"), 1)
        """
    )


@check
def a_dead_region_is_dropped_and_a_region_with_no_setter_is_ignored():
    lua = world(profile("{}"))
    lua.execute(
        """
        local bad = { SetAlpha = function() error("gone") end }
        ok(Theme.BgTag("chat", bad) == bad)
        ok(Theme.BgTag("chat", nil) == nil)
        local plain = {}
        ok(Theme.BgSet("chat", plain, 0.5) == plain)
        local good = region()
        Theme.BgTag("chat", good)
        Set("bg.all", 50)
        near(good.alpha, 0.5, "one dead region does not stop the pass")
        Set("bg.all", 20)
        near(good.alpha, 0.2)
        """
    )


# the Theme helpers: a mock frame whose textures record every call
MOCK_FRAME = r"""
function newFrame()
    local f = { textures = {} }
    local meta = { __index = function(t, k) return function() return 1 end end }
    function f:CreateTexture()
        local t = setmetatable({ alpha = 1, sets = 0 }, meta)
        function t:SetAlpha(a) self.alpha = a; self.sets = self.sets + 1 end
        function t:GetAlpha() return self.alpha end
        function t:SetTextureSliceMargins() end
        function t:SetTextureSliceMode() end
        function t:SetBlendMode() end
        self.textures[#self.textures + 1] = t
        return t
    end
    function f:GetRegions() return unpack(self.textures) end
    return setmetatable(f, meta)
end
"""


@check
def the_theme_helpers_tag_what_they_draw_for_the_surface_they_are_told():
    lua = world(profile("{}"))
    lua.execute(MOCK_FRAME)
    lua.execute(
        """
        Set("bg.all", 50)
        -- AddPanelChrome: a panel is Bags and panels unless told otherwise
        local function chrome(opts)
            local frame = newFrame()
            local fill, glow, border = Theme.AddPanelChrome(frame, opts)
            return fill, glow, border
        end
        local fill, glow, border = chrome({})
        near(fill.alpha, 0.5, "default panel fill")
        eq(glow.sets, 0, "the glow is not a fill") eq(border.sets, 0, "the border is not a fill")
        Set("bg.panels.own", true) Set("bg.panels.opacity", 20)
        near(fill.alpha, 0.2, "the panels value reaches it live")
        Set("bg.panels.own", false)
        local chat = chrome({ bg = "chat" })
        near(chat.alpha, 0.5)
        Set("bg.chat.own", true) Set("bg.chat.opacity", 90)
        near(chat.alpha, 0.9) near(fill.alpha, 0.5)
        local plates = chrome({ bg = "plates" })
        near(plates.alpha, 0.5, "a name with no row of its own follows the global value")
        Set("bg.chat.own", false)
        -- bg = false: the settings window keeps its panel opaque
        local kept = chrome({ bg = false })
        eq(kept.sets, 0, "an opted out panel is never written to")
        eq(kept.alpha, 1)
        Set("bg.all", 0)
        eq(kept.alpha, 1, "even at 0%")
        near(fill.alpha, 0)
        -- SkinPanel hands the option on
        Set("bg.all", 50)
        local frame = newFrame()
        local made = Theme.SkinPanel(frame, { strip = false, scanline = false, bg = "unit" })
        ok(#made >= 1)
        near(frame.textures[1].alpha, 0.5, "SkinPanel's fill is the first texture it makes")
        local solid = newFrame()
        Theme.SkinPanel(solid, { strip = false, scanline = false, bg = false })
        eq(solid.textures[1].sets, 0)
        """
    )


@check
def add_rounded_fill_and_add_cut_slice_fill_tag_every_piece_when_given_a_surface():
    lua = world(profile("{}"))
    lua.execute(MOCK_FRAME)
    lua.execute(
        """
        Set("bg.all", 50)
        for _, rad in ipairs({ 3, 6 }) do
            local tagged = newFrame()
            Theme.AddRoundedFill(tagged, { 0.1, 0.1, 0.1, 1 }, rad, "unit")
            ok(#tagged.textures >= 3, "a fill is several pieces")
            for i, t in ipairs(tagged.textures) do near(t.alpha, 0.5, "piece " .. i .. " at radius " .. rad) end
            local plain = newFrame()
            Theme.AddRoundedFill(plain, { 0.1, 0.1, 0.1, 1 }, rad)
            for i, t in ipairs(plain.textures) do eq(t.sets, 0, "no surface, no write: piece " .. i) end
        end
        local square = newFrame()
        Theme.AddRoundedFill(square, { 0.1, 0.1, 0.1, 1 }, 0, "party")
        for _, t in ipairs(square.textures) do near(t.alpha, 0.5) end
        local sliced = newFrame()
        local tex = Theme.AddCutSliceFill(sliced, { 0.1, 0.1, 0.1, 1 }, 6, "party")
        ok(tex ~= nil)
        near(tex.alpha, 0.5)
        local unsliced = newFrame()
        local bare = Theme.AddCutSliceFill(unsliced, { 0.1, 0.1, 0.1, 1 }, 6)
        eq(bare.sets, 0)
        Set("bg.party.own", true) Set("bg.party.opacity", 100)
        near(tex.alpha, 1)
        near(bare.alpha, 1)
        """
    )


@check
def only_alpha_is_written_and_no_health_or_power_is_read():
    text = read(BACKGROUNDS)
    code = "\n".join(line.split("--", 1)[0] for line in text.splitlines())
    for word in ("UnitHealth", "UnitPower", "UnitGUID", "InCombatLockdown", ":Show(", ":Hide(", ".Show", ".Hide", "SetShown",
                 "SetAttribute", "SetVertexColor", "SetColorTexture"):
        assert word not in code, f"Backgrounds.lua uses {word}"
    assert "SetAlpha" in code
    assert chr(0x2014) not in text and chr(0x2013) not in text, "a dash in Backgrounds.lua"


# ---- part 2: empty slots ------------------------------------------------------------------------------------------------

EMPTY = r"""
local T = {}

local function eq(a, b, msg)
    if a ~= b then error((msg or "mismatch") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end
local function near(a, b, msg)
    if math.abs(a - b) > 1e-9 then error((msg or "near") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end

-- slots that count as holding an action; every other slot is empty
local filled
local function useFilled(...) filled = {} for _, s in ipairs({ ... }) do filled[s] = true end end
local function everythingFilled() filled = setmetatable({}, { __index = function() return true end }) end
HasAction = function(slot) return filled[slot] == true end
local function press(slot) __fire_event("ACTIONBAR_SLOT_CHANGED", slot) end
local function buttons() local out = {} for bar = 1, 6 do for i = 1, 12 do out[#out + 1] = __button(bar, i) end end return out end

function T.the_default_is_thirty_percent_and_the_setting_is_registered()
    eq(FS.Config.Get("actionbars.emptyOpacity"), 30)
    eq(FS.ActionBars.EMPTY.key, "actionbars.emptyOpacity")
    eq(FS.ActionBars.EMPTY.default, 30)
end

function T.an_empty_slot_draws_at_the_setting_on_every_bar_and_a_filled_one_does_not()
    local first = __button(1, 1)
    useFilled(__button(1, 2).action)
    press(0)
    near(first:GetAlpha(), 0.3, "empty button, bar 1")
    near(__button(1, 2):GetAlpha(), 1, "filled button")
    for bar = 1, 6 do
        for i = 1, 12 do
            local b = __button(bar, i)
            if b ~= __button(1, 2) then near(b:GetAlpha(), 0.3, ("bar %d button %d"):format(bar, i)) end
        end
    end
end

function T.the_setting_applies_live_from_0_to_100()
    local b = __button(2, 3)
    useFilled()
    press(0)
    for _, pair in ipairs({ { 60, 0.6 }, { 0, 0 }, { 100, 1 }, { 25, 0.25 } }) do
        FS.Config.Set("actionbars.emptyOpacity", pair[1])
        near(b:GetAlpha(), pair[2], "setting " .. pair[1])
    end
    FS.Config.Set("actionbars.emptyOpacity", 250)
    near(b:GetAlpha(), 1, "held to 100")
    FS.Config.Set("actionbars.emptyOpacity", -4)
    near(b:GetAlpha(), 0, "held to 0")
    FS.Config.Set("actionbars.emptyOpacity", "x")
    near(b:GetAlpha(), 0.3, "text is the default")
end

function T.an_action_dragged_on_or_off_follows_at_once()
    local b = __button(1, 5)
    local slot = b.action
    useFilled(slot)
    press(slot)
    near(b:GetAlpha(), 1, "an action is on it")
    useFilled()
    press(slot)
    near(b:GetAlpha(), 0.3, "dragged off: empty again")
    useFilled(slot)
    press(slot)
    near(b:GetAlpha(), 1, "dragged back on")
end

function T.every_slot_shows_while_something_is_on_the_cursor()
    useFilled()
    press(0)
    local b = __button(3, 1)
    near(b:GetAlpha(), 0.3)
    GetCursorInfo = function() return "spell" end
    __fire_event("ACTIONBAR_SHOWGRID")
    near(b:GetAlpha(), 1, "grid shown: the drop targets are fully visible")
    GetCursorInfo = function() return nil end
    __fire_event("ACTIONBAR_HIDEGRID")
    near(b:GetAlpha(), 0.3, "back to the setting when the cursor is empty")
end

function T.combat_changes_alpha_only()
    local b = __button(1, 1)
    local slot = b.action
    useFilled(slot)
    press(0)
    local shown = {}
    for _, x in ipairs(buttons()) do shown[x] = x:IsShown() end
    local calls = 0
    local isButton = {}
    for _, x in ipairs(buttons()) do isButton[x] = true end
    local show, hide = __Region.Show, __Region.Hide
    __Region.Show = function(self, ...) if isButton[self] then calls = calls + 1 end return show(self, ...) end
    __Region.Hide = function(self, ...) if isButton[self] then calls = calls + 1 end return hide(self, ...) end
    __combat = true
    local blocked = __blocked
    useFilled()
    press(slot)
    near(b:GetAlpha(), 0.3, "a slot emptied in combat")
    useFilled(slot)
    press(slot)
    near(b:GetAlpha(), 1, "a slot filled in combat")
    FS.Config.Set("actionbars.emptyOpacity", 70)
    useFilled()
    press(slot)
    near(b:GetAlpha(), 0.7, "the setting changed in combat")
    __combat = false
    __Region.Show, __Region.Hide = show, hide
    eq(calls, 0, "no button was shown or hidden")
    eq(__blocked, blocked, "no protected write was attempted")
    for _, x in ipairs(buttons()) do eq(x:IsShown(), shown[x], "shown state of " .. tostring(x:GetName())) end
end

function T.a_profile_switch_applies_the_other_profiles_value()
    local b = __button(1, 1)
    useFilled()
    press(0)
    near(b:GetAlpha(), 0.3)
    FS.Config.Set("actionbars.emptyOpacity", 80)
    FS.Config.SetActiveProfile("Other")
    near(b:GetAlpha(), 0.3, "the other profile holds the default")
    FS.Config.SetActiveProfile("Default")
    near(b:GetAlpha(), 0.8)
end

function T.the_cut_look_keeps_its_plate_and_the_borderless_look_still_blanks_it()
    local b = __button(1, 1)
    ok = b.fsBg ~= nil
    eq(ok, true, "the plate exists")
    eq(b.fsBg:GetAlpha(), 1, "cut: the plate is solid at the default")
    -- the look switch is the free layout's; its call is exercised by the actionbars harness, here the plate's own rule:
    -- a plate set to 0 by the borderless look stays 0 at any global value
    if FS.Theme.BgSet then
        FS.Theme.BgSet("bars", b.fsBg, 0)
        eq(b.fsBg:GetAlpha(), 0)
        FS.Config.Set("bg.all", 50)
        eq(b.fsBg:GetAlpha(), 0, "borderless stays blank")
        FS.Theme.BgSet("bars", b.fsBg, 1)
        near(b.fsBg:GetAlpha(), 0.5, "cut follows the global value")
    end
end

return T
"""


def empty_world(name: str, with_backgrounds: bool = False):
    extra = ("Core/Backgrounds.lua",) if with_backgrounds else ()
    lua = ABH.boot("", extra)
    lua.execute(EMPTY)
    return lua


def run_empty(name: str, with_backgrounds: bool = False):
    lua = ABH.boot("", ("Core/Backgrounds.lua",) if with_backgrounds else ())
    checks = lua.execute(EMPTY)
    checks[name]()


def make_empty_check(name: str, with_backgrounds: bool = False):
    def runner():
        run_empty(name, with_backgrounds)

    runner.__name__ = "empty_" + name
    return runner


_EMPTY_NAMES = re.findall(r"^function T\.(\w+)\(", EMPTY, re.M)
for _name in _EMPTY_NAMES:
    CHECKS.append(make_empty_check(_name, with_backgrounds=_name.startswith("the_cut_look")))


# The free layout (hub off): the layout editor, a bar that hides its empty slots and the borderless look, over BarLayout and
# BarFade in the bar layout harness's world.
FREE = r"""
local T = {}

local function eq(a, b, msg)
    if a ~= b then error((msg or "mismatch") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end
local function near(a, b, msg)
    if math.abs(a - b) > 1e-9 then error((msg or "near") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end

local filled = {}
HasAction = function(slot) return filled[slot] == true end
local function press() __fire_event("ACTIONBAR_SLOT_CHANGED", 0) end
local function bar(n)
    for _, h in ipairs(FS.ActionBars.Headers()) do if h.fsId == n then return h end end
    error("no bar " .. n)
end
local function free()
    FS.Config.Set("actionbars.hub", false)
    __runTimers()
    press()
end

function T.the_layout_editor_shows_every_slot()
    free()
    local b = bar(4).buttons[4]
    near(b:GetAlpha(), 0.3, "empty before the editor")
    FS.BarFade.ForceShow("editor", true)
    near(b:GetAlpha(), 1, "the editor is open")
    FS.BarFade.ForceShow("editor", false)
    near(b:GetAlpha(), 0.3, "the editor is closed")
end

function T.a_bar_that_hides_its_empty_slots_still_draws_nothing_there()
    filled[bar(1).buttons[1].action] = true
    FS.Config.Set("actionbars.bar.1.hideEmpty", true)
    free()
    near(bar(1).buttons[1]:GetAlpha(), 1, "a filled slot stays solid")
    near(bar(1).buttons[2]:GetAlpha(), 0, "an empty slot of that bar")
    near(bar(2).buttons[2]:GetAlpha(), 0.3, "another bar keeps the setting")
    FS.Config.Set("actionbars.emptyOpacity", 80)
    near(bar(1).buttons[2]:GetAlpha(), 0, "hidden stays hidden at any setting")
    near(bar(2).buttons[2]:GetAlpha(), 0.8)
    FS.Config.Set("actionbars.bar.1.hideEmpty", false)
    __runTimers()
    near(bar(1).buttons[2]:GetAlpha(), 0.8, "the bar shows its empty slots again")
end

function T.the_borderless_look_still_blanks_the_plate_whatever_the_global_value_is()
    FS.Config.Set("actionbars.bar.1.look", "borderless")
    free()
    local b = bar(1).buttons[1]
    eq(b.fsLook, "borderless")
    near(b.fsBg:GetAlpha(), 0, "no plate")
    FS.Config.Set("bg.all", 40)
    near(b.fsBg:GetAlpha(), 0, "still none at 40%")
    near(bar(2).buttons[1].fsBg:GetAlpha(), 0.4, "a cut bar's plate follows the global value")
    FS.Config.Set("actionbars.bar.1.look", "cut")
    __runTimers()
    near(b.fsBg:GetAlpha(), 0.4, "cut again: the plate is back at the global value")
end

return T
"""


def run_free(name: str):
    lua = ABH.boot(BLH.PRELUDE, ("Core/Backgrounds.lua", *BLH.EXTRA))
    checks = lua.execute(FREE)
    checks[name]()


def make_free_check(name: str):
    def runner():
        run_free(name)

    runner.__name__ = "free_" + name
    return runner


for _name in re.findall(r"^function T\.(\w+)\(", FREE, re.M):
    CHECKS.append(make_free_check(_name))


# ---- part 3: where the fills are routed, the toc and the page ---------------------------------------------------------

PINS = [
    # the Theme helpers
    ("Core/Theme.lua", "function Theme.AddRoundedFill(panel, color, rad, surface)"),
    ("Core/Theme.lua", "function Theme.AddCutSliceFill(panel, color, radius, surface)"),
    ("Core/Theme.lua", "Theme.BgTag"),
    # the Console and what stands on it
    ("Modules/ActionBars/Console.lua", 'BgTag("console"'),
    ("Modules/ActionBars/FiveSecondTab.lua", 'BgTag("console", hero.fsPlate)'),
    ("Modules/ActionBars/AmmoTab.lua", 'BgTag("console", hero.fsPlate)'),
    ("Modules/ActionBars/ClassTabs.lua", 'BgTag("console", art.plate)'),
    ("Modules/ActionBars/Deck.lua", '"console"'),
    # action bars
    ("Modules/ActionBars/ActionBars.lua", 'BgTag("bars", button.fsBg)'),
    ("Modules/ActionBars/ActionBars.lua", 'BgSet("bars", button.fsBg, a)'),
    ("Modules/ActionBars/ActionBars.lua", "BAR_RADIUS, \"bars\")"),
    # chat
    ("Modules/Chat/ChatFrameSkin.lua", 'bg = "chat"'),
    ("Modules/Chat/ChatTabs.lua", 'BgTag("chat", pill.wash)'),
    ("Modules/Chat/ChatTabs.lua", 'BgTag("chat", pill.capLeft)'),
    ("Modules/Chat/ChatTabs.lua", 'BgTag("chat", pill.capRight)'),
    ("Modules/Chat/ChatTabs.lua", 'BgTag("chat", mid)'),
    ("Modules/Chat/ChatTabs.lua", 'BgTag("chat", cap)'),
    ("Modules/Chat/ChatTermBar.lua", 'BgTag("chat", wash)'),
    # unit frames, party and raid, pet
    ("Modules/UnitFrames/UnitFrames.lua", 'BgSet("unit", f.fillHost'),
    ("Modules/UnitFrames/FrameParts.lua", 'BgSet("unit", alt.fill'),
    ("Modules/UnitFrames/FrameStyles.lua", 'BgTag("unit", part.fill)'),
    ("Modules/UnitFrames/PartyFrames.lua", 'BOX_CHAMFER, "party")'),
    ("Modules/UnitFrames/PartyFrames.lua", 'PET_CHAMFER, "party")'),
    ("Modules/UnitFrames/RaidFrames.lua", 'CHAMFER, "party")'),
    ("Modules/Pet/PetDock.lua", 'BgTag("pet", parts.float.fill)'),
    ("Modules/Pet/PetDock.lua", 'BgTag("pet", fill)'),
    # data bars, tracker, nameplates
    ("Modules/DataBars/DataBar.lua", 'BgTag("databar", fill)'),
    ("Modules/DataBars/XPBar.lua", 'BgTag("databar", ground)'),
    ("Modules/Tracker/Tracker.lua", 'bg = "tracker"'),
    ("Modules/Tracker/QuestTimer.lua", 'bg = "tracker"'),
    ("Modules/Nameplates/Nameplates.lua", 'bg = "plates"'),
    # the windows that must stay readable
    ("Modules/Config/ConfigWindow.lua", "bg = false"),
    ("Modules/Config/ConfigBuilders.lua", "bg = false"),
    ("Modules/Config/ConfigFooter.lua", "bg = false"),
    ("Modules/Config/ConfigShare.lua", "bg = false"),
    ("Core/LayoutEdit.lua", "bg = false"),
]


@check
def every_surface_is_routed_through_the_helper():
    missing = []
    for rel, needle in PINS:
        if needle not in read(ADDON / rel):
            missing.append(f"{rel}: {needle}")
    assert not missing, "not routed: " + "; ".join(missing)


@check
def the_config_window_and_the_layout_editor_pass_no_surface():
    text = read(ADDON / "Core/LayoutEdit.lua")
    assert len(re.findall(r"SkinPanel\([^\n]*bg = false", text)) == 3, "all three layout editor panels opt out"
    for rel in ("Modules/Config/ConfigWindow.lua", "Modules/Config/ConfigFooter.lua", "Modules/Config/ConfigShare.lua"):
        assert re.search(r"SkinPanel\([^\n]*bg = false", read(ADDON / rel)), rel
    assert len(re.findall(r"SkinPanel\([^\n]*bg = false", read(ADDON / "Modules/Config/ConfigBuilders.lua"))) == 2


@check
def the_toc_loads_the_helper_after_config_and_before_every_module_and_the_page_after_the_builders():
    toc = [ln.strip() for ln in read(TOC).splitlines() if ln.strip() and not ln.startswith("##")]
    at = toc.index("Core/Backgrounds.lua")
    assert toc.index("Core/Theme.lua") < toc.index("Core/Config.lua") < at
    assert at < toc.index("Core/FrameHelpers.lua")
    for rel in ("Modules/Chat/ChatCore.lua", "Modules/UnitFrames/UnitFrames.lua", "Modules/ActionBars/Console.lua",
                "Modules/DataBars/DataBar.lua", "Modules/Tracker/Tracker.lua", "Modules/Bags/Bags.lua"):
        assert at < toc.index(rel), rel
    page = toc.index("Modules/Config/ConfigPageBackgrounds.lua")
    assert toc.index("Modules/Config/ConfigBuilders.lua") < page < toc.index("Modules/Config/ConfigSearch.lua")


@check
def the_page_has_the_global_row_a_pair_of_rows_per_part_and_the_empty_slot_row():
    text = read(PAGE)
    for needle in ("Backgrounds.GLOBAL_KEY", "BG.SURFACES", "OwnKey", "ValueKey", "actionbars.emptyOpacity", 'group = "LOOK"',
                   "needs = ", "tip = "):
        assert needle in text, needle
    assert chr(0x2014) not in text and chr(0x2013) not in text
    # no developer vocabulary in the words the client shows
    for word in ("harness", "pixel", "bridge", "probe", "monitor", "automation", "python"):
        assert not re.search(rf'"[^"\n]*\b{word}\b[^"\n]*"', text, re.I), word


@check
def no_dash_and_no_developer_words_in_the_new_and_touched_runtime_text():
    for path in (BACKGROUNDS, PAGE):
        text = read(path)
        assert chr(0x2014) not in text and chr(0x2013) not in text, path.name
        strings = re.findall(r'"([^"\n]*)"', text)
        for s in strings:
            for word in ("harness", "pixel", "bridge", "probe", "recon", "beacon", "python", "fsdev"):
                assert not re.search(rf"\b{word}\b", s, re.I), f"{path.name}: {s}"


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, LuaError, FileNotFoundError, KeyError, ValueError) as err:
            failed += 1
            print(f"FAIL  {fn.__name__}: {str(err)[:700]}")
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
