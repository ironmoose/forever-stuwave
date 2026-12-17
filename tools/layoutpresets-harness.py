#!/usr/bin/env python3
"""Whole screen layout presets: Core/LayoutPresetData.lua (the table), Core/LayoutPresets.lua (the engine) and the Layouts page
of /fsconfig (Modules/Config/ConfigPageLayouts.lua).

Runs the REAL Layout.lua, Config.lua, ProfileCodec.lua, BarLayout.lua, ClassTabs.lua and the two preset files headless on the
config window harness's frame mock, and pins:

  * STUwave on a default profile is a no-op: the saved profile is the same table afterwards, no setting callback fires and
    nothing is re-seated; applied over another preset it brings every key the presets own back to the default, and leaves
    every key they do not own alone;
  * Floating tabs sets the hub off, every class tab detached (framed) and the closest built bar preset (STUwave minimal), with
    the three Shaman tabs seated clear of the chat;
  * the six v2 layouts (STUwave, Healer, Compact, Wings, Classic, Floating tabs) write what the v2 notes say, and the findings
    are handled in the preset data, not in the bar presets: Wings clears the Gunsight rails, the Healer edge columns clear the
    tracker and the chat, the short chats keep their bottom edge, optional frames (party, boss, pet, stance) are never switched
    off by a preset;
  * an apply in combat queues until PLAYER_REGEN_ENABLED (and says so), a second request replaces it, a profile change or
    Cancel drops it, and nothing is written while it waits;
  * the layout survives layout-only export and import (frame seats only, never settings), for every preset;
  * adding a preset needs only table data: a table with a key is listed, applied, validated and reset by the next preset, and a
    `ship = false` one stays out of the list but still applies;
  * the Layouts page (over the config window mock, with a stand-in engine): one row per listed preset with its `?` tip and an
    Apply button that asks first, the standing combat note and the waiting one, the Share pointer, the nav place (Look group,
    after Backgrounds), and no page at all where the engine is absent;
  * text and files: no dashes, no developer words, no personal names, the .toc order and its CRLF line ends.

Not the real client: how the layouts look on screen, whether a hub switch redraws the Console and whether the loose tabs stand
where the numbers say are checks to make in the game.

    python3 tools/layoutpresets-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import os
import re
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaError, LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"
TOC = ADDON / "forever-stuwave.toc"
# The *_LUA variables point the harness at a mutant copy (a check must fail on a broken one).
DATA = Path(os.environ.get("LAYOUTPRESETDATA_LUA", ADDON / "Core/LayoutPresetData.lua"))
ENGINE = Path(os.environ.get("LAYOUTPRESETS_LUA", ADDON / "Core/LayoutPresets.lua"))
PAGE = Path(os.environ.get("CONFIGPAGELAYOUTS_LUA", ADDON / "Modules/Config/ConfigPageLayouts.lua"))


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The frame mock, the config window session and the page check helpers are shared with the window's own harness.
cw = _load("configwindow_harness", "configwindow-harness.py")

# What the engine world loads, in .toc order, each with the path the check reads it from.
WORLD = [
    ("Core/Layout.lua", ADDON / "Core/Layout.lua"),
    ("Core/Config.lua", ADDON / "Core/Config.lua"),
    ("Core/ProfileCodec.lua", ADDON / "Core/ProfileCodec.lua"),
    ("Modules/ActionBars/BarLayout.lua", ADDON / "Modules/ActionBars/BarLayout.lua"),
    ("Modules/ActionBars/ClassTabs.lua", ADDON / "Modules/ActionBars/ClassTabs.lua"),
    ("Core/LayoutPresetData.lua", DATA),
    ("Core/LayoutPresets.lua", ENGINE),
]

PRELUDE = r"""
__timers = {}
C_Timer = { After = function(_, fn) __timers[#__timers + 1] = fn end }
function __runTimers()
    local run = __timers
    __timers = {}
    for _, fn in ipairs(run) do fn() end
end
"""

CHECKS = r"""
local T = {}
local function eq(a, b, msg)
    if a ~= b then error((msg or "mismatch") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end
local function near(a, b, msg)
    if type(a) ~= "number" or math.abs(a - b) > 0.01 then error((msg or "mismatch") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end
local function yes(v, msg) if not v then error(msg or "expected true", 2) end end
local function no(v, msg) if v then error(msg or "expected false", 2) end end

local function same(a, b, path)
    path = path or "$"
    if type(a) ~= type(b) then return path .. ": " .. type(a) .. " vs " .. type(b) end
    if type(a) == "table" then
        for k, v in pairs(a) do
            local d = same(v, b[k], path .. "." .. tostring(k))
            if d then return d end
        end
        for k in pairs(b) do
            if a[k] == nil then return path .. "." .. tostring(k) .. ": extra (" .. tostring(b[k]) .. ")" end
        end
        return nil
    end
    if a ~= b then return path .. ": " .. tostring(a) .. " vs " .. tostring(b) end
end
local function eqt(a, b, msg)
    local d = same(a, b)
    if d then error((msg or "tables differ") .. " at " .. d, 2) end
end
local function copy(v)
    if type(v) ~= "table" then return v end
    local c = {}
    for k, x in pairs(v) do c[k] = copy(x) end
    return c
end

-- The world: the real files in .toc order, the neighbours the engine talks to as counters.
local function boot(opts)
    opts = opts or {}
    ALL, __printed, __errors, __combat, __timers = {}, {}, {}, false, {}
    ALL[1], ALL[2] = UIParent, GameTooltip
    FS = {}
    ForeverSTUwaveDB = opts.db
    local n = { reseat = 0, chat = 0, edit = 0, changes = 0 }
    FS.Chat = { ReassertPrimaryChat = function() n.chat = n.chat + 1 end }
    FS.LayoutEdit = { RefreshHandles = function() n.edit = n.edit + 1 end, IsEditing = function() return true end }
    for _, name in ipairs(__order) do
        assert(load(__src[name], "@" .. name))("forever-stuwave", FS)
    end
    Fire("ADDON_LOADED", "forever-stuwave")
    Fire("PLAYER_LOGIN")
    -- the chat module's own defaults (ChatWindowState.lua is not loaded here)
    FS.Config.RegisterDefault("chat.w", 677)
    FS.Config.RegisterDefault("chat.h", 373)
    -- the frame, minimap and tracker sizes Compact writes, at their modules' defaults (FrameStyle.lua, Minimap.lua and
    -- Tracker.lua are not loaded here), only where nothing registered them
    local SIZES = {
        ["raid.scale"] = 100, ["minimap.scale"] = 100, ["tracker.scale"] = 100, ["tracker.alpha"] = 100, ["chat.bgAlpha"] = 85,
        ["bg.all"] = 100,
        ["bars.party.w"] = 187, ["bars.party.hpH"] = 9, ["bars.party.mpH"] = 9, ["bars.party.nameSize"] = 10.5,
        ["bars.party.hpTs"] = 14, ["bars.party.iconSize"] = 16, ["bars.party.levelSize"] = 8.5,
    }
    for _, frame in ipairs({ "player", "target", "focus", "boss" }) do
        SIZES["bars." .. frame .. ".w"] = ({ focus = 190, boss = 210 })[frame] or 260
        SIZES["bars." .. frame .. ".hpH"], SIZES["bars." .. frame .. ".mpH"] = 16, 16
    end
    for key, value in pairs(SIZES) do
        if FS.Config.GetDefault(key) == nil then FS.Config.RegisterDefault(key, value) end
    end
    local reseatAll = FS.Layout.ReseatAll
    FS.Layout.ReseatAll = function(...) n.reseat = n.reseat + 1; return reseatAll(...) end
    FS.Config.OnAnyChange(function() n.changes = n.changes + 1 end)
    return n
end

local function profile()
    local p = ForeverSTUwaveDB.profiles[FS.Config.ActiveProfile()]
    return p
end
local function snap()
    local p = profile()
    return copy({ settings = p.settings, frames = p.layout.frames })
end
local function LP() return FS.LayoutPresets end
local function Cfg(key) return FS.Config.Get(key) end
local function applied(key)
    local ok, why = LP().Apply(key)
    if ok ~= true then error("Apply(" .. key .. ") answered " .. tostring(ok) .. " " .. tostring(why), 2) end
end
local function seat(id)
    local frames = profile().layout.frames
    return frames[id]
end
local function say() return table.concat(__printed, "\n") end

-- A bar's rect in screen px from the top left (what the Gunsight rails and the chat are measured in).
local function barRect(n)
    local s = FS.BarLayout.Seats()[n]
    if not s then error("bar " .. n .. " is not on", 2) end
    local W = FS.BarLayout.ScreenSize()
    return { left = W + s.ox - s.w, top = -s.oy, right = W + s.ox, bottom = -s.oy + s.h }
end
local function overlap(a, b)
    return a.left < b.right and b.left < a.right and a.top < b.bottom and b.top < a.bottom
end
-- The chat's visible rect: the frame plus the chrome round it (visible top = frame top - 67.5, bottom = frame bottom + 37.5).
local function chatRect()
    local entry = FS.Layout.chat
    local h = FS.Config.Get("chat.h")
    local top = 720 - entry.y - h / 2
    return { top = top - 67.5, bottom = top + h + 37.5, h = h, frameTop = top }
end
local RAIL = { left = 1010, right = 1064, top = 636, bottom = 978 }
local RAIL_R = { left = 2560 - 1064, right = 2560 - 1010, top = 636, bottom = 978 }
local TRACKER = { left = 2236, right = 2500, top = 358, bottom = 498 }

local ids = { "stuwave", "healer", "compact", "wings", "classic", "floating" }

-------------------------------------------------------------------------------
-- The default profile
-------------------------------------------------------------------------------

function T.stuwave_on_a_default_profile_is_a_no_op()
    local n = boot()
    local before = snap()
    local seats = copy({ chat = FS.Layout.chat, raid25 = FS.Layout.raid25, tab = FS.Layout.classtab_shaman })
    applied("stuwave")
    eqt(snap(), before, "the saved profile")
    eqt(copy({ chat = FS.Layout.chat, raid25 = FS.Layout.raid25, tab = FS.Layout.classtab_shaman }), seats, "the live seats")
    eq(n.changes, 0, "no setting callback fires")
    eq(n.reseat, 0, "nothing is re-seated")
    eq(n.chat, 0, "the chat is not asked to re-seat")
    yes(FS.BarLayout.HubOn(), "the hub is on")
    applied("stuwave")
    eqt(snap(), before, "a second apply")
end

function T.stuwave_after_another_layout_brings_every_owned_key_back_and_leaves_the_rest()
    boot()
    local pristine = snap()
    FS.Config.Set("demo.keep", 5)
    FS.Config.Set("actionbars.keys", false)
    FS.Config.Set("actionbars.splitGap", 100)
    FS.Layout.SetOverride("minimap", 1000, 500)
    local mine = snap()
    for _, key in ipairs({ "healer", "compact", "wings", "classic", "floating" }) do
        applied(key)
        applied("stuwave")
        local now = snap()
        now.settings["layouts.saved"] = nil   -- the other layout's own copy, kept for when the player switches back
        eqt(now, mine, "after " .. key .. " then STUwave")
    end
    eq(Cfg("demo.keep"), 5)
    eq(Cfg("actionbars.keys"), false)
    eq(Cfg("actionbars.splitGap"), 100)
    eq(seat("minimap").x, 1000, "a seat no preset mentions stays where the player put it")
    FS.Config.Set("demo.keep", nil)
    FS.Config.Set("actionbars.keys", nil)
    FS.Config.Set("actionbars.splitGap", nil)
    FS.Layout.ClearOverride("minimap")
    FS.Config.Set("layouts.saved", nil)
    eqt(snap(), pristine, "back to a default profile")
end

function T.a_customised_owned_key_is_replaced_by_stuwave()
    boot()
    local pristine = snap()
    FS.Config.Set("actionbars.bar.1.size", 50)
    FS.Config.Set("actionbars.bar.3.on", false)
    FS.Config.Set("actionbars.piece.pet", "hidden")
    FS.Config.Set("tabs.show.shaman", false)
    FS.Config.Set("tabs.detach.shaman", true)
    FS.Config.Set("tabs.look.shaman", "mini")
    FS.Config.Set("chat.h", 250)
    FS.Layout.SetOverride("chat", -800, -300)
    FS.Layout.SetOverride("classtab_shaman", 300, 300)
    FS.Layout.SetOverride("raid25", -100, 100)
    applied("stuwave")
    -- the player's own look setting stays; everything else is back to the pristine profile
    eq(Cfg("chat.h"), 250)
    FS.Config.Set("chat.h", nil)
    eqt(snap(), pristine)
end

-- Each layout keeps its own copy: the player's STUwave look comes back after trying another layout.
function T.stuwave_comes_back_as_the_player_left_it()
    boot()
    FS.Config.Set("bars.party.w", 148)
    FS.Config.Set("bars.party.hpH", 23)
    FS.Config.Set("chat.h", 250)
    FS.Layout.SetOverride("party", -408, -80)
    applied("compact")
    eq(Cfg("bars.party.w"), 150)          -- Compact's own
    applied("stuwave")
    eq(Cfg("bars.party.w"), 148)
    eq(Cfg("bars.party.hpH"), 23)
    eq(Cfg("chat.h"), 250)
    eq(seat("party").x, -408)
    eq(LP().Current(), "stuwave")
end

-- A tweak made on a layout stays that layout's, and comes back when the player returns to it.
function T.a_tweak_on_a_layout_comes_back_with_it()
    boot()
    applied("compact")
    FS.Config.Set("bars.party.w", 160)
    FS.Layout.SetOverride("chat", -700, -300)
    applied("healer")
    eq(LP().HasSaved("compact"), true)
    applied("compact")
    eq(Cfg("bars.party.w"), 160)
    eq(seat("chat").x, -700)
    eq(LP().HasSaved("compact"), false)    -- the live profile is Compact's copy again
end

-- A layout seen for the first time takes the player's STUwave look for what it does not name, never another layout's.
function T.a_new_layout_takes_the_base_look_not_the_last_layouts()
    boot()
    FS.Config.Set("bars.party.w", 148)
    applied("compact")
    eq(Cfg("bars.party.w"), 150)
    applied("healer")
    eq(Cfg("bars.party.w"), 148)
end

-- Apply on the layout in use starts it over from its table.
function T.applying_the_layout_in_use_starts_it_over()
    boot()
    applied("compact")
    FS.Config.Set("bars.party.w", 160)
    applied("compact")
    eq(Cfg("bars.party.w"), 150)
end

-- Back on STUwave with nothing changed, the profile is the pristine one plus the other layout's saved copy.
function T.trying_a_layout_and_coming_back_leaves_only_its_copy()
    boot()
    local pristine = snap()
    applied("compact")
    applied("stuwave")
    local now = snap()
    eq(type(now.settings["layouts.saved"]), "table")
    eq(type(now.settings["layouts.saved"].compact), "table")
    now.settings["layouts.saved"] = nil
    eqt(now, pristine)
end

-------------------------------------------------------------------------------
-- Floating tabs
-------------------------------------------------------------------------------

function T.floating_is_see_through_and_fades_the_bars_out_of_combat()
    boot()
    applied("floating")
    eq(Cfg("bg.all"), 40); eq(Cfg("chat.bgAlpha"), 30); eq(Cfg("tracker.alpha"), 70)
    for n = 1, 3 do
        local bar = FS.BarLayout.Bar(n)
        eq(bar.idle, false, "bar " .. n .. " hidden at rest"); yes(bar.over and bar.combat, "bar " .. n .. " shows on mouseover and in combat")
    end
    no(Cfg("actionbars.hub"), "hub off")
    no(FS.BarLayout.HubOn())
    local one = FS.BarLayout.Bar(1)
    eq(one.size, 40); eq(one.gap, 4); eq(one.look, "minimal"); eq(one.plate, false); eq(one.per, 12)
    yes(FS.BarLayout.Bar(2).on and FS.BarLayout.Bar(3).on, "three rows")
    no(FS.BarLayout.Bar(4).on, "no fourth bar")
    eq(FS.BarLayout.PieceMode("pet"), "hidden", "the minimal preset hides the pet bar")
    eq(FS.BarLayout.PieceMode("keys"), "hidden", "quick keys hidden")
    for _, tab in ipairs(FS.ClassTabs.LIST) do
        yes(FS.ClassTabs.IsDetachedSetting(tab.key), tab.key .. " detached")
        yes(FS.ClassTabs.IsShown(tab.key), tab.key .. " still shown")
        eq(FS.ClassTabs.Mode(tab.key), "loose", tab.key .. " mode")
        eq(FS.ClassTabs.Look(tab.key), "framed", tab.key .. " look")
    end
    near(seat("classtab_shaman").x, 1018); near(seat("classtab_shaman").y, 225)
    near(seat("classtab_shamanbuff").x, 1383.5)
    near(seat("classtab_fivesecond").x, 1492.5)
end

function T.no_two_tabs_one_class_can_show_share_a_seat()
    boot()
    -- a class's own tabs plus the ammo tab and the regen box: any two on one seat draw on top of each other
    local CLASS = {
        warrior = { "warrior", "warriorclap", "ammo" }, hunter = { "hunter", "ammo", "fivesecond" },
        rogue = { "rogue", "ammo" }, shaman = { "shaman", "shamanbuff", "fivesecond" },
        mage = { "mage", "mageconjure", "fivesecond" },
    }
    for _, preset in ipairs(FS.LayoutPresetData) do
        local seats = preset.seats or {}
        for class, keys in pairs(CLASS) do
            for i = 1, #keys do
                for j = i + 1, #keys do
                    local a, b = seats["classtab_" .. keys[i]], seats["classtab_" .. keys[j]]
                    if a and b then
                        no(a.x == b.x and a.y == b.y, (preset.key or "?") .. ": " .. class .. " " .. keys[i] .. " and " .. keys[j] .. " share a seat")
                    end
                end
            end
        end
    end
end

function T.floating_tabs_keep_the_three_tabs_off_the_chat_and_the_bars()
    boot()
    applied("floating")
    local c = chatRect()
    local chat = { left = 24, right = 730, top = c.top, bottom = c.bottom }
    for _, id in ipairs({ "classtab_shaman", "classtab_shamanbuff", "classtab_fivesecond" }) do
        local s = seat(id)
        local tab = { left = s.x, right = s.x + (id == "classtab_shaman" and 349.6 or 92.8), top = 1440 - s.y - 49, bottom = 1440 - s.y }
        no(overlap(tab, chat), id .. " clear of the chat")
        for n = 1, 3 do no(overlap(tab, barRect(n)), id .. " clear of bar " .. n) end
    end
end

-------------------------------------------------------------------------------
-- The other layouts
-------------------------------------------------------------------------------

function T.healer_puts_the_group_bars_and_tabs_round_the_character()
    boot()
    applied("healer")
    no(FS.BarLayout.HubOn())
    eq(FS.BarLayout.Bar(1).look, "borderless"); eq(FS.BarLayout.Bar(1).size, 44)
    eq(FS.BarLayout.Bar(3).edge, "R"); eq(FS.BarLayout.Bar(4).edge, "L")
    -- bar 2 is a second always on row of heals, straight above bar 1
    local two = FS.BarLayout.Bar(2)
    eq(two.edge, "B"); eq(two.per, 12); eq(two.size, 44); eq(two.idle, true); eq(two.combat, true)
    near(barRect(2).left, 994); near(barRect(2).top, 1280); yes(barRect(2).bottom <= 1328, "bar 2 sits above bar 1")
    eq(FS.BarLayout.Bar(3).idle, false); eq(FS.BarLayout.Bar(3).over, true)
    -- the group under the character: the raid grid of every size with its top at screen y 980 (just under the Gunsight
    -- rails), centred on the character (x 1280), and the party stack the same (a CENTER seat: its middle 147 below 980)
    for _, id in ipairs({ "raid5", "raid10", "raid15", "raid20", "raid25", "raid40" }) do
        local L = FS.Layout[id]
        near(seat(id).y, -260, id .. " top")
        near(seat(id).x + L.w / 2, 0, id .. " centred")
    end
    near(seat("party").x, 0, "party centred"); near(seat("party").y, -407, "party top at 980")
    -- the party stack ends above bar 2; the class tabs stand right of the group, the tank side left of it
    yes(1274 <= barRect(2).top, "the party stack ends above bar 2")
    near(seat("classtab_shaman").x, 1530); near(seat("classtab_shaman").y, 320)
    near(seat("classtab_shamanbuff").x, 1530); near(seat("classtab_fivesecond").x, 1650)
    eq(FS.BarLayout.PieceMode("keys"), "hidden")
    for _, tab in ipairs(FS.ClassTabs.LIST) do
        yes(FS.ClassTabs.IsShown(tab.key), tab.key .. " shown")
        yes(FS.ClassTabs.IsDetachedSetting(tab.key), tab.key .. " detached")
    end
    eq(FS.ClassTabs.Look("shaman"), "framed")
    eq(Cfg("chat.h"), 225); near(seat("chat").y, -524)
    local c = chatRect()
    near(c.top, 1064); near(c.bottom, 1394)
end

function T.healer_columns_clear_the_chat_and_the_tracker()
    boot()
    applied("healer")
    local c = chatRect()
    local chat = { left = 24, right = 730, top = c.top, bottom = c.bottom }
    for n = 3, 4 do
        local r = barRect(n)
        no(overlap(r, chat), "bar " .. n .. " clear of the chat")
        no(overlap(r, TRACKER), "bar " .. n .. " clear of the tracker")
    end
    near(barRect(3).right, 2536); near(barRect(4).left, 24)
    -- the finding is only true of the shipped Side columns, which stay as built
    FS.BarLayout.ApplyPreset("side")
    FS.BarLayout.ClearSeat(2); FS.BarLayout.ClearSeat(3); FS.BarLayout.ClearSeat(4)
    yes(overlap(barRect(4), { left = 24, right = 730, top = 916, bottom = 1394 }), "the shipped left column overlaps the shipped chat")
    yes(overlap(barRect(2), TRACKER), "the shipped right column overlaps the tracker")
end

function T.compact_makes_everything_smaller()
    boot()
    applied("compact")
    no(FS.BarLayout.HubOn())
    for n = 1, 3 do
        local bar = FS.BarLayout.Bar(n)
        eq(bar.size, 36, "bar " .. n .. " size"); eq(bar.gap, 3); eq(bar.look, "borderless"); eq(bar.plate, false)
    end
    yes(FS.BarLayout.Bar(1).idle and FS.BarLayout.Bar(2).idle, "bars 1 and 2 always up")
    eq(FS.BarLayout.Bar(3).idle, false); eq(FS.BarLayout.Bar(3).combat, false)
    for n = 1, 3 do print(("bar %d %d %d %d %d"):format(n, barRect(n).left, barRect(n).top, barRect(n).right, barRect(n).bottom)) end
    yes(math.abs(barRect(1).left - 1047.5) <= 1, "bar 1 centred")
    -- every frame is smaller than its default
    for _, k in ipairs({ "bars.party.w", "bars.party.hpH", "bars.player.w", "bars.target.w", "bars.focus.w", "bars.boss.w",
            "raid.scale", "minimap.scale", "tracker.scale", "chat.w", "chat.h" }) do
        yes(Cfg(k) < FS.Config.GetDefault(k), k .. " smaller")
    end
    -- the chat keeps its bottom left corner (left 18.5, bottom 1394)
    local c = chatRect()
    near(c.bottom, 1394); near(1280 + seat("chat").x - Cfg("chat.w") / 2, 18.5)
    for _, tab in ipairs(FS.ClassTabs.LIST) do
        yes(FS.ClassTabs.IsShown(tab.key), tab.key .. " shown")
        yes(FS.ClassTabs.IsDetachedSetting(tab.key), tab.key .. " detached")
    end
    eq(FS.ClassTabs.Look("shaman"), "mini")
    eq(FS.BarLayout.PieceMode("keys"), "hidden")
    -- the tab row stands above the third bar
    yes(1440 - seat("classtab_shaman").y <= barRect(3).top, ("tabs above the bars: tab bottom %s, bars 1..3 top %s %s %s"):format(1440 - seat("classtab_shaman").y, barRect(1).top, barRect(2).top, barRect(3).top))
end

function T.wings_mirrors_everything_round_the_character_and_keeps_the_bottom_clear()
    boot()
    applied("wings")
    no(FS.BarLayout.HubOn())
    local one, two = FS.BarLayout.Bar(1), FS.BarLayout.Bar(2)
    eq(one.size, 44); eq(one.per, 6); eq(two.size, 44); eq(two.per, 6)
    yes(FS.BarLayout.Bar(3).on and FS.BarLayout.Bar(4).on, "bars 3 and 4 hang under the wings")
    eq(FS.BarLayout.Bar(3).size, 34); eq(FS.BarLayout.Bar(3).idle, false); eq(FS.BarLayout.Bar(4).idle, false)
    local r = {}
    for n = 1, 4 do r[n] = barRect(n) end
    local say = ("bars: %d,%d-%d,%d  %d,%d-%d,%d  %d,%d-%d,%d  %d,%d-%d,%d"):format(r[1].left, r[1].top, r[1].right, r[1].bottom,
        r[2].left, r[2].top, r[2].right, r[2].bottom, r[3].left, r[3].top, r[3].right, r[3].bottom, r[4].left, r[4].top, r[4].right, r[4].bottom)
    for n = 1, 4 do
        no(overlap(r[n], RAIL), "bar " .. n .. " clear of the left rail " .. say)
        no(overlap(r[n], RAIL_R), "bar " .. n .. " clear of the right rail " .. say)
    end
    -- mirrored: the wings sit the same distance either side of the character, the small rows under them
    near(1280 - r[1].right, r[2].left - 1280, "the wings mirror " .. say)
    near(1280 - (r[3].left + r[3].right) / 2, (r[4].left + r[4].right) / 2 - 1280, "the small rows mirror " .. say)
    yes(r[3].top >= r[1].bottom and r[4].top >= r[2].bottom, "the small rows hang under the wings " .. say)
    -- the bottom middle stays clear: nothing below screen y 1100 between the wings
    for n = 1, 4 do yes(r[n].bottom <= 1100, "bar " .. n .. " above the bottom " .. say) end
    local c = chatRect()
    no(overlap(r[3], { left = 24, right = 730, top = c.top, bottom = c.bottom }), "the left small row clear of the chat " .. say)
    for _, tab in ipairs(FS.ClassTabs.LIST) do
        yes(FS.ClassTabs.IsShown(tab.key), tab.key .. " shown")
        yes(FS.ClassTabs.IsDetachedSetting(tab.key), tab.key .. " detached")
    end
    eq(FS.ClassTabs.Look("shaman"), "mini")
    near(seat("classtab_shaman").x, 1064); near(seat("classtab_shaman").y, 400)
    -- the shipped Split preset is untouched: it still sits on the rail
    FS.BarLayout.ApplyPreset("split")
    yes(overlap(barRect(1), RAIL), "the shipped Split still sits on the rail")
end

function T.classic_is_the_original_game_arrangement()
    boot()
    applied("classic")
    no(FS.BarLayout.HubOn())
    local r = {}
    for n = 1, 4 do r[n] = barRect(n) end
    local say = ("bars: %d,%d-%d,%d  %d,%d-%d,%d  %d,%d-%d,%d  %d,%d-%d,%d"):format(r[1].left, r[1].top, r[1].right, r[1].bottom,
        r[2].left, r[2].top, r[2].right, r[2].bottom, r[3].left, r[3].top, r[3].right, r[3].bottom, r[4].left, r[4].top, r[4].right, r[4].bottom)
    for n = 1, 4 do
        local bar = FS.BarLayout.Bar(n)
        eq(bar.look, "minimal", "bar " .. n); yes(bar.idle, "bar " .. n .. " always up")
    end
    -- two rows at the bottom centre, bar 2 on bar 1
    eq(FS.BarLayout.Bar(2).edge, "B"); eq(FS.BarLayout.Bar(2).per, 12)
    yes(math.abs((r[1].left + r[1].right) / 2 - 1280) <= 1, "bar 1 centred " .. say)
    yes(math.abs((r[2].left + r[2].right) / 2 - 1280) <= 1, "bar 2 centred " .. say)
    yes(r[2].bottom <= r[1].top, "bar 2 above bar 1 " .. say)
    -- the two columns on the right edge, under the quest list
    eq(FS.BarLayout.Bar(3).edge, "R"); eq(FS.BarLayout.Bar(4).edge, "R")
    for n = 3, 4 do no(overlap(r[n], TRACKER), "bar " .. n .. " clear of the tracker " .. say) end
    near(r[3].right, 2536)
    -- party and raid down the left side under the corner frames
    near(seat("party").x, 20 + FS.Layout.party.w / 2 - 1280, "party left 20")
    for _, id in ipairs({ "raid5", "raid40" }) do near(seat(id).x, 20 - 1280, id .. " left") end
    for _, tab in ipairs(FS.ClassTabs.LIST) do
        yes(FS.ClassTabs.IsShown(tab.key), tab.key .. " shown")
        yes(FS.ClassTabs.IsDetachedSetting(tab.key), tab.key .. " detached")
    end
    eq(FS.ClassTabs.Look("shaman"), "buttons")
    yes(1440 - seat("classtab_shaman").y <= r[2].top, "the tab buttons stand above bar 2 " .. say)
    eq(FS.BarLayout.PieceMode("keys"), "hidden")
    eq(Cfg("chat.h"), 289); near(seat("chat").y, -492)
    local c = chatRect()
    near(c.top, 1000); near(c.bottom, 1394)
end

function T.no_layout_switches_off_an_optional_frame()
    boot()
    local keys = {}
    for _, key in ipairs(LP().OwnedKeys().settings) do keys[key] = true end
    for key in pairs(keys) do
        no(key:find("^party") or key:find("^boss") or key:find("^focus") or key:find("^pet%.") or key:find("^unitFrames")
            or (key:find("^raid%.") and key ~= "raid.scale") or key:find("^actionbars%.stance") or key:find("^actionbars%.micro"), key .. " is owned by a layout")
    end
    -- a preset that does not hide the pet bar leaves its piece alone
    for _, key in ipairs({ "healer", "compact", "wings" }) do
        applied(key)
        eq(FS.BarLayout.PieceMode("pet"), "own", key .. " leaves the pet bar")
    end
    for _, key in ipairs(ids) do
        applied(key)
        yes(FS.BarLayout.StanceShown() and FS.BarLayout.MicroShown(), key .. " leaves the stance bar and micro menu")
    end
end

-------------------------------------------------------------------------------
-- Combat
-------------------------------------------------------------------------------

function T.apply_in_combat_queues_until_combat_ends_and_writes_nothing_meanwhile()
    boot()
    local before = snap()
    __combat = true
    eq(LP().Apply("healer"), "queued")
    eq(LP().Pending(), "healer")
    eqt(snap(), before, "nothing written in combat")
    yes(say():find("combat", 1, true), "the chat says it waits")
    __combat = false
    Fire("PLAYER_REGEN_ENABLED")
    eq(LP().Pending(), nil, "the queue is empty")
    no(FS.BarLayout.HubOn()); eq(Cfg("chat.h"), 225)
    yes(say():find("Healer", 1, true), "the chat says what applied")
end

function T.a_second_request_in_combat_replaces_the_first_and_still_in_combat_keeps_waiting()
    boot()
    __combat = true
    eq(LP().Apply("healer"), "queued")
    eq(LP().Apply("classic"), "queued")
    eq(LP().Pending(), "classic")
    Fire("PLAYER_REGEN_ENABLED")
    eq(LP().Pending(), "classic", "a regen event while still locked down applies nothing")
    yes(FS.BarLayout.HubOn())
    __combat = false
    Fire("PLAYER_REGEN_ENABLED")
    eq(Cfg("chat.h"), 289)
    eq(LP().Pending(), nil)
end

function T.a_profile_change_or_cancel_drops_the_queue()
    boot()
    __combat = true
    eq(LP().Apply("healer"), "queued")
    LP().Cancel()
    eq(LP().Pending(), nil)
    eq(LP().Apply("healer"), "queued")
    yes(FS.Config.NewProfile("Other"))
    yes(FS.Config.SetActiveProfile("Other"))
    eq(LP().Pending(), nil, "a profile change drops it")
    __combat = false
    Fire("PLAYER_REGEN_ENABLED")
    yes(FS.BarLayout.HubOn(), "nothing applied to the new profile")
end

function T.listeners_hear_a_queue_an_apply_and_a_cancel()
    boot()
    local heard = 0
    LP().OnChanged(function() heard = heard + 1 end)
    __combat = true
    LP().Apply("healer")
    eq(heard, 1)
    LP().Cancel()
    eq(heard, 2)
    __combat = false
    applied("healer")
    yes(heard >= 3)
end

function T.a_read_only_profile_is_refused_with_a_reason()
    boot({ db = "not a table" })
    yes(FS.Config.IsReadOnly())
    local ok, why = LP().Apply("healer")
    eq(ok, false); yes(type(why) == "string" and why ~= "", "a reason")
    eq(LP().Pending(), nil)
    __combat = true
    eq(LP().Apply("healer"), false, "a read-only profile does not queue either")
    eq(LP().Pending(), nil)
end

function T.an_unknown_key_is_refused_with_a_reason()
    boot()
    local before = snap()
    local ok, why = LP().Apply("nope")
    eq(ok, false); yes(type(why) == "string" and why ~= "")
    eqt(snap(), before)
end

-------------------------------------------------------------------------------
-- Export and import
-------------------------------------------------------------------------------

function T.every_layout_survives_a_layout_only_export_and_import()
    for _, key in ipairs(ids) do
        boot()
        applied(key)
        local frames = copy(profile().layout.frames)
        local before = snap()
        local text, info = FS.ProfileCodec.Export("layout")
        yes(text, key .. ": the layout exports")
        local clean = FS.ProfileCodec.Read(text)
        yes(clean, key .. ": the string reads back")
        eq(clean.payload.settings, nil, key .. ": a layout string carries no settings")
        eqt(clean.payload.layout.frames, frames, key .. ": the frames in the string")
        yes(FS.Config.ImportProfile("Copy", clean.payload))
        eqt(ForeverSTUwaveDB.profiles.Copy.layout.frames, frames, key .. ": the imported frames")
        eqt(ForeverSTUwaveDB.profiles.Copy.settings, {}, key .. ": an imported layout brings no settings")
        yes(FS.Config.SetActiveProfile("Copy"))
        for id, pos in pairs(frames) do
            near(FS.Layout[id].x, pos.x, key .. ": " .. id .. " x on the new profile")
            near(FS.Layout[id].y, pos.y, key .. ": " .. id .. " y on the new profile")
        end
        yes(FS.Config.SetActiveProfile("Default"))
        eqt(snap(), before, key .. ": the source profile is untouched")
    end
end

function T.the_page_only_promises_seats_in_a_layout_export_and_names_the_rest()
    boot()
    applied("healer")
    local text = FS.ProfileCodec.Export("layout")
    local clean = FS.ProfileCodec.Read(text)
    local n = 0
    for _ in pairs(clean.payload.layout.frames) do n = n + 1 end
    yes(n >= 8, "chat, six raid grids and the regen tab")
    local settings = FS.ProfileCodec.Export("all")
    local both = FS.ProfileCodec.Read(settings)
    yes(both.payload.settings["actionbars.hub"] == false, "an All export carries the hub switch")
end

-------------------------------------------------------------------------------
-- The table
-------------------------------------------------------------------------------

local function ownedSeats() return LP().OwnedKeys().seats end

function T.the_six_layouts_are_listed_in_order_and_ship_by_default()
    boot()
    local list = LP().List()
    eq(#list, 6)
    for i, key in ipairs(ids) do
        eq(list[i].key, key)
        yes(type(list[i].label) == "string" and list[i].label ~= "")
        yes(type(list[i].tip) == "string" and list[i].tip ~= "" and not list[i].tip:find("\n"), "a one line tip")
        yes(list[i].ship ~= false)
    end
    eq(list[6].label, "Floating")
    eq(LP().Get("wings").key, "wings")
    eq(LP().Get("nope"), nil)
end

function T.every_preset_in_the_table_is_valid_and_a_broken_one_is_named()
    boot()
    for _, preset in ipairs(FS.LayoutPresetData) do
        eq(LP().Validate(preset), nil, preset.key)
    end
    local function bad(change)
        local p = { key = "x", label = "X", tip = "A layout.", bars = "low", hub = false }
        change(p)
        local problem = LP().Validate(p)
        yes(type(problem) == "string" and problem ~= "", "expected a problem")
    end
    bad(function(p) p.bars = "nope" end)
    bad(function(p) p.key = "" end)
    bad(function(p) p.label = nil end)
    bad(function(p) p.tip = "A layout \226\128\148 with a dash." end)
    bad(function(p) p.seats = { notaframe = { x = 1, y = 2 } } end)
    bad(function(p) p.seats = { chat = { x = 0 / 0, y = 2 } } end)
    bad(function(p) p.seats = { chat = { left = 10 } } end)
    bad(function(p) p.seats = { player = { left = 10, top = 10 } } end)
    bad(function(p) p.pieces = { nope = "hidden" } end)
    bad(function(p) p.pieces = { keys = "gone" } end)
    bad(function(p) p.tabs = { hide = { "nope" } } end)
    bad(function(p) p.tabs = { look = "wide" } end)
    bad(function(p) p.settings = { ["no.such.setting"] = 1 } end)
    bad(function(p) p.barSeats = { [9] = { left = 1, top = 1 } } end)
    bad(function(p) p.hub = "yes" end)
end

function T.adding_a_preset_needs_only_table_data()
    boot()
    local pristine = snap()
    local n = #LP().List()
    table.insert(FS.LayoutPresetData, {
        key = "extra", label = "Extra", tip = "A layout added by data alone.", bars = "low", hub = false,
        pieces = { keys = "hidden" },
        tabs = { hide = { "shaman" }, look = "buttons" },
        settings = { ["chat.h"] = 300 },
        barSeats = { [1] = { cx = 1280, bottom = 1300 } },
        seats = { chat = { x = -900, y = -400 }, minimap = { x = 1000, y = 500 } },
    })
    eq(#LP().List(), n + 1, "listed")
    eq(LP().Validate(LP().Get("extra")), nil)
    applied("extra")
    eq(FS.BarLayout.Bar(1).size, 48, "the bar preset")
    eq(Cfg("chat.h"), 300)
    near(seat("chat").x, -900); near(seat("minimap").x, 1000)
    no(FS.ClassTabs.IsShown("shaman"))
    eq(FS.ClassTabs.Look("druid"), "buttons")
    eq(FS.BarLayout.PieceMode("keys"), "hidden")
    local r = barRect(1)
    near((r.left + r.right) / 2, 1280); near(r.bottom, 1300)
    -- the next layout takes back everything the new one owns, seats too
    applied("stuwave")
    local now = snap()
    now.settings["layouts.saved"] = nil
    eqt(now, pristine, "STUwave resets what the new preset wrote")
    yes(LP().OwnedKeys().settings[1] ~= nil)
    local seen = false
    for _, id in ipairs(ownedSeats()) do if id == "minimap" then seen = true end end
    yes(seen, "its seat is owned from now on")
end

function T.a_ship_flag_of_false_keeps_a_layout_off_the_list_but_not_out_of_reach()
    boot()
    FS.LayoutPresetData[2].ship = false
    local listed = {}
    for _, p in ipairs(LP().List()) do listed[p.key] = true end
    no(listed.healer, "Healer is off the list")
    yes(listed.stuwave and listed.compact)
    yes(LP().Get("healer"), "still there by key")
    applied("healer")
    no(FS.BarLayout.HubOn())
end

function T.a_failing_neighbour_is_isolated_and_reported_once()
    boot()
    FS.Chat.ReassertPrimaryChat = function() error("boom") end
    local ok = LP().Apply("healer")
    eq(ok, true, "the layout still applied")
    yes(#__errors >= 1, "the failure reached the error handler")
end

-------------------------------------------------------------------------------
-- Text
-------------------------------------------------------------------------------

function T.the_words_the_player_reads_are_plain_and_neutral()
    boot()
    local words = { "bot", "bots", "automation", "automated", "automatic", "macro", "macros", "script", "scripts", "hack", "cheat",
        "harness", "probe", "python", "fsdev", "pixel", "pixels", "beacon" }
    local function scan(s, where)
        yes(not s:find("\226\128\148") and not s:find("\226\128\147"), where .. ": a dash")
        for _, w in ipairs(words) do
            yes(not s:lower():find("%f[%a]" .. w .. "%f[%A]"), where .. ": the word " .. w)
        end
    end
    for _, p in ipairs(FS.LayoutPresetData) do
        scan(p.label, p.key .. " label"); scan(p.tip, p.key .. " tip")
    end
    applied("healer")
    scan(say(), "the chat line")
    __combat = true
    LP().Apply("classic")
    scan(say(), "the chat line")
end

return T
"""

# ---- the page: over the window harness's own frame mock, with a stand-in engine ------------------------------------------

PAGE_CHECKS = r"""
-- A stand-in for the engine: the page only needs List, Get, Apply, Pending and OnChanged from it.
local function stand(opts)
    opts = opts or {}
    local rec = { applied = {}, pending = nil, listeners = {} }
    local presets = {
        { key = "aaa", label = "Alpha", tip = "The first layout." },
        { key = "bbb", label = "Beta", tip = "The second layout." },
        { key = "ccc", label = "Gamma", tip = "The third layout." },
    }
    FS.LayoutPresets = {
        List = function() return presets end,
        Get = function(key) for _, p in ipairs(presets) do if p.key == key then return p end end end,
        Apply = function(key)
            rec.applied[#rec.applied + 1] = key
            if __combat then rec.pending = key; for _, fn in ipairs(rec.listeners) do fn() end return "queued" end
            return true
        end,
        Pending = function() return rec.pending end,
        OnChanged = function(fn) rec.listeners[#rec.listeners + 1] = fn end,
    }
    return rec
end
local function pageEntries()
    local out = {}
    for _, e in ipairs(FS.ConfigWindow.Rows()) do if e.page == "layouts" then out[#out + 1] = e end end
    return out
end

function T.the_layouts_page_lists_every_listed_layout_with_its_tip_and_an_apply_button()
    local rec
    local W = boot({ preWindow = function() rec = stand() end })
    W.Open("layouts")
    local entries = pageEntries()
    local seen = {}
    for _, e in ipairs(entries) do
        if e.label then seen[e.label] = e end
    end
    for _, want in ipairs({ { "Alpha", "The first layout." }, { "Beta", "The second layout." }, { "Gamma", "The third layout." } }) do
        local e = seen[want[1]]
        yes(e, want[1] .. " has a row")
        eq(e.tip, want[2], want[1] .. " tip")
        local b = e.row.control
        yes(b and b.fsLabel, "an Apply button")
        eq(b.fsLabel:GetText(), "Apply")
    end
    eq(#rec.applied, 0, "building the page applies nothing")
end

function T.apply_asks_first_and_runs_only_on_confirm()
    local rec
    local W = boot({ preWindow = function() rec = stand() end })
    W.Open("layouts")
    local b = row("Beta").control
    b.scripts.OnClick(b, "LeftButton")
    yes(dialog():IsVisible(), "a question first")
    yes(hasText(dialog(), "Beta"), "it names the layout")
    eq(#rec.applied, 0, "nothing yet")
    click("Cancel", dialog())
    eq(#rec.applied, 0, "cancel applies nothing")
    b.scripts.OnClick(b, "LeftButton")
    click("Confirm", dialog())
    eq(#rec.applied, 1); eq(rec.applied[1], "bbb")
end

function T.the_note_says_a_layout_waits_for_combat_and_names_the_one_that_is_queued()
    local rec
    local W = boot({ preWindow = function() rec = stand() end })
    W.Open("layouts")
    yes(hasText(nil, "waits until combat ends"), "the standing line about combat")
    no(hasText(nil, "applies when combat ends"), "no waiting line yet")
    __combat = true
    local b = row("Gamma").control
    b.scripts.OnClick(b, "LeftButton")
    click("Confirm", dialog())
    local named = false
    for _, t in ipairs(texts()) do
        if t:find("Gamma", 1, true) and t:find("applies when combat ends", 1, true) then named = true end
    end
    yes(named, "the waiting line names the layout")
    __combat = false
    rec.pending = nil
    for _, fn in ipairs(rec.listeners) do fn() end
    yes(hasText(nil, "waits until combat ends"), "back to the standing line")
    no(hasText(nil, "applies when combat ends"), "the waiting line is gone")
end

function T.the_page_points_at_the_profile_export_and_import_and_the_layout_editor()
    local rec
    local W = boot({ preWindow = function() rec = stand() end })
    W.Open("layouts")
    local calls = { export = 0, import = 0 }
    W.Share = W.Share or {}
    W.Share.OpenExport = function() calls.export = calls.export + 1 end
    W.Share.OpenImport = function() calls.import = calls.import + 1 end
    click("EXPORT"); click("IMPORT")
    eq(calls.export, 1); eq(calls.import, 1)
    local seen
    for _, e in ipairs(pageEntries()) do
        if e.label == "Share a layout" then seen = e end
    end
    yes(seen and seen.tip and seen.tip:find("Layout", 1, true), "the tip says to pick Layout in the Share box")
    yes(findText("Open layout editor"), "a way into the layout editor")
end

function T.the_page_sits_in_the_look_group_and_needs_no_reload()
    local W = boot({ preWindow = function() stand() end })
    local mine
    for _, c in ipairs(W.Categories()) do
        if c.key == "layouts" then mine = c end
    end
    yes(mine, "the page is registered")
    eq(mine.group, "LOOK")
    eq(mine.label, "Layouts")
    eq(#mine.tabs, 1)
    W.Open("layouts")
    for _, e in ipairs(pageEntries()) do
        eq(e.reload, nil, tostring(e.label) .. " asks for no reload")
    end
end

function T.no_page_without_the_engine()
    local W = boot()
    for _, c in ipairs(W.Categories()) do no(c.key == "layouts", "a Layouts page without the engine") end
end

function T.the_page_text_is_plain()
    local W = boot({ preWindow = function() stand() end })
    W.Open("layouts")
    for _, t in ipairs(texts()) do
        yes(not t:find("\226\128\148") and not t:find("\226\128\147"), "a dash in '" .. t .. "'")
    end
    for _, e in ipairs(pageEntries()) do
        yes(not (e.tip or ""):find("\226\128\148"), "a dash in a tip")
    end
end
"""


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def lua_runtime() -> "LuaRuntime":
    lua = LuaRuntime(unpack_returned_tuples=True, register_eval=False)
    lua.execute(cw.MOCK)
    lua.execute(PRELUDE)
    src = lua.table()
    order = lua.table()
    for i, (name, path) in enumerate(WORLD, 1):
        src[name] = read(path)
        order[i] = name
    lua.globals().__src = src
    lua.globals().__order = order
    lua.globals().__checks = lua.execute(CHECKS)
    return lua


def run_engine_checks() -> tuple[int, int]:
    names = sorted(re.findall(r"^function T\.([a-z0-9_]+)\(", CHECKS, re.M))
    failed = 0
    for name in names:
        try:
            lua = lua_runtime()
            lua.eval("__checks")[name]()
            leaked = [] if name in EXPECTS_ERRORS else list(lua.eval("__errors").values())
            if leaked:
                raise LuaError(f"errors were forwarded to the error handler: {leaked}")
            print(f"ok    {name}")
        except (LuaError, FileNotFoundError) as err:
            failed += 1
            print(f"FAIL  {name}: {' '.join(str(err).splitlines()[:3])[:700]}")
    return len(names), failed


# Checks that provoke an error on purpose; every other check must forward none.
EXPECTS_ERRORS = {"a_failing_neighbour_is_isolated_and_reported_once"}


def run_page_checks() -> tuple[int, int]:
    names = sorted(re.findall(r"^function T\.([a-z0-9_]+)\(", PAGE_CHECKS, re.M))
    original = cw.CHECKS
    cw.CHECKS = original.replace("__checks = T", PAGE_CHECKS + "\n__checks = T")
    failed = 0
    try:
        for name in names:
            try:
                lua = cw.boot()
                lua.eval("__checks")[name]()
                leaked = list(lua.eval("__errors").values())
                if leaked:
                    raise LuaError(f"errors were forwarded to the error handler: {leaked}")
                print(f"ok    {name}")
            except (LuaError, FileNotFoundError) as err:
                failed += 1
                print(f"FAIL  {name}: {' '.join(str(err).splitlines()[:3])[:700]}")
    finally:
        cw.CHECKS = original
    return len(names), failed


def source_checks() -> list[tuple[str, str | None]]:
    out: list[tuple[str, str | None]] = []
    for label, path in (("data", DATA), ("engine", ENGINE), ("page", PAGE)):
        if not path.exists():
            out.append((f"{label}_file_exists", f"{path} does not exist"))
            continue
        src = read(path)
        out.append((f"{label}_file_has_no_em_or_en_dash", "a dash character is in the file" if re.search("[–—]", src) else None))
    raw = TOC.read_bytes()
    lines = raw.split(b"\n")
    bad = [i + 1 for i, line in enumerate(lines[:-1]) if not line.endswith(b"\r")]
    out.append(("toc_keeps_its_crlf_line_ends", f"lines without CR: {bad[:5]}" if bad else None))
    toc = [ln.strip() for ln in raw.decode("utf-8").splitlines() if ln.strip() and not ln.startswith("##")]
    problems = []
    for want in ("Core/LayoutPresetData.lua", "Core/LayoutPresets.lua", "Modules/Config/ConfigPageLayouts.lua"):
        if want not in toc:
            problems.append(f"{want} is not in the .toc")
    if not problems:
        at = toc.index
        for before in ("Core/Layout.lua", "Core/Config.lua", "Modules/ActionBars/BarLayout.lua", "Modules/ActionBars/ClassTabs.lua"):
            if at(before) > at("Core/LayoutPresets.lua"):
                problems.append(f"LayoutPresets.lua must load after {before}")
        if at("Core/LayoutPresetData.lua") > at("Core/LayoutPresets.lua"):
            problems.append("the data must load before the engine")
        if at("Modules/Config/ConfigPageLayouts.lua") < at("Modules/Config/ConfigWindow.lua"):
            problems.append("the page must load after the window")
        if at("Modules/Config/ConfigPageLayouts.lua") < at("Core/LayoutPresets.lua"):
            problems.append("the page must load after the engine")
        if at("Modules/Config/ConfigPageLayouts.lua") < at("Modules/Config/ConfigPageBackgrounds.lua"):
            problems.append("the page loads after Backgrounds, its neighbour in the nav")
    out.append(("toc_order", "; ".join(problems) or None))
    nav = None
    if PAGE.exists():
        mine = re.search(r'group = "([A-Z]+)", order = (\d+)', read(PAGE))
        theirs = re.search(r'group = "([A-Z]+)", order = (\d+)', read(ADDON / "Modules/Config/ConfigPageBackgrounds.lua"))
        if not (mine and theirs):
            nav = "a page's group and order could not be read"
        elif mine.group(1) != theirs.group(1) or int(mine.group(2)) <= int(theirs.group(2)):
            nav = "the Layouts page belongs in the same nav group as Backgrounds, right after it"
    out.append(("nav_place_is_the_look_group_after_backgrounds", nav))
    if ENGINE.exists():
        code = "\n".join(line.split("--", 1)[0] for line in read(ENGINE).splitlines())
        out.append(("engine_reads_no_health_or_power",
                    "UnitHealth or UnitPower in the engine" if re.search(r"UnitHealth|UnitPower|UnitGetTotal", code) else None))
        out.append(("engine_writes_through_config_and_layout_only",
                    "the engine writes the saved variable directly" if re.search(r"ForeverSTUwaveDB\s*\.\s*profiles", code) else None))
    return out


def main() -> int:
    total = failed = 0
    count, bad = run_engine_checks()
    total, failed = total + count, failed + bad
    count, bad = run_page_checks()
    total, failed = total + count, failed + bad
    for name, problem in source_checks():
        total += 1
        if problem:
            failed += 1
            print(f"FAIL  {name}: {problem}")
        else:
            print(f"ok    {name}")
    print(f"{total - failed}/{total} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
