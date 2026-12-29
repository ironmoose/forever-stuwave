#!/usr/bin/env python3
"""Module power (ticket B5): the switch store, the load gate API and the power buttons in the /fsconfig nav.

Runs the real Core/ModuleSwitch.lua, Core/Config.lua and every Modules/Config/Config*.lua headless in the mock frame
tree of tools/configwindow-harness.py (not the client). The checks pin:

  * Register / On / Wanted / WhenOn / Built / MarkBuilt / Set, and the 16 keys, labels, pages and live flags equal the
    prototype (mockups/proto-src-2026-11-25/proto-pages.js: NAV entries with `m`, the Modules page rows)
  * WhenOn runs at this addon's ADDON_LOADED (after SavedVariables, before PLAYER_LOGIN), once, only for a module that is
    on; a late call runs at once; a throwing gate is forwarded and the others still run
  * Set writes the active profile's store (profile.modules, off stored as false, on as nothing); a normal module
    marks a reload pending until the switch is turned back, a live one applies at once and calls its change callbacks
  * requires: turning one off turns its dependents off, turning one on pulls its requirements in; ALL ON turns every
    switch of the profile in use back on
  * per profile storage: a new profile starts with every module on, a copy carries the switches, Reset clears them, a
    relog loads the switches of the character's profile; the old account wide table (ForeverSTUwaveDB.modules) is copied
    into EVERY existing profile exactly once (and the older nameplates.enabled key of each profile with it)
  * a profile change (switch, copy, reset, the character resolving late at login) is compared with what the session built:
    a module that differs is pending (footer count, hot Reload button, Modules list, nav buttons repaint) and ONE chat line
    names the count; a change that matches says nothing; a live module (Nameplates) follows at once and is never counted
  * a profile string imported with the Modules box ticked puts its switches into the NEW profile (never the one in use)
  * every module page of the nav gets a power button (PWR x PWR from the SPEC, PWR_R from the nav item edge), the pages
    without a module get none; pink glyph on, dim off, cyan on hover; the nav text mutes when off
  * an off module shows the off card on its page with the prototype's wording; its big button turns the module back on
  * a changed switch that needs a reload marks the list row, the Modules nav item and the registry (entry.reload); turning
    it back clears all three
  * turning off a module another module requires asks once, naming it, and a ? on the power button names the dependents
  * the Profiles Modules section's ALL ON button, read-only settings, the changed dot and reset of a list row
  * B5d gate rows: the Chat switch (off leaves the game's chat untouched through every way into the module, on is built as
    before) and the Data bar switch (both bars; the control deck keeps its screen seat with the strip gone), and a source audit
    that all sixteen switches are read and marked built by module code. GATE_ONLY=<text> runs only the gate rows whose name
    holds the text.

The glyph art and the card are pending the owner's review; this proves behaviour, not looks.

    python3 tools/moduleswitch-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"
MOCKUPS = Path(os.environ.get("FS_MOCKUPS_DIR", ROOT / "mockups"))

spec = importlib.util.spec_from_file_location("configwindow_harness", HERE / "configwindow-harness.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
LuaError = base.LuaError

MS_FILE = ADDON / "Core" / "ModuleSwitch.lua"
MODULES_FILE = ADDON / "Modules" / "Config" / "ConfigModules.lua"


# ---- the prototype's module list --------------------------------------------------------------------------------------

def proto_modules() -> dict:
    """The Modules page rows and the NAV entries that carry a power button, from the prototype source."""
    src = (MOCKUPS / "proto-src-2026-11-25" / "proto-pages.js").read_text(encoding="utf-8")
    page = src.split(" {key:'modules'", 1)[1].split("\n];", 1)[0]
    rows = re.findall(r"\{ty:'sw',k:'(m\.[a-z]+)',l:'([^']*)',d:true(,reload:1)?\}", page)
    nav_text = src.split("const NAV=[", 1)[1].split("NAV.forEach", 1)[0]
    nav = re.findall(r"\{k:'([a-z]+)',l:'([^']*)',m:'(m\.[a-z]+)'\}", nav_text)
    return {
        "modules": [{"key": k, "label": label, "reload": bool(reload)} for k, label, reload in rows],
        "nav": [{"page": p, "label": label, "m": m} for p, label, m in nav],
    }


# ---- Lua checks -------------------------------------------------------------------------------------------------------

CHECKS = r"""
-- Loads Core/ModuleSwitch.lua between Config.lua and the window files, as the .toc does.
local function msboot(opts)
    opts = opts or {}
    local pre = opts.preWindow
    opts.preWindow = function()
        assert(load(__msSrc, "@ModuleSwitch.lua"))("forever-stuwave", FS)
        if pre then pre() end
    end
    return boot(opts)
end
local function MS() return FS.ModuleSwitch end
local function near(a, b) return math.abs(a - b) < 0.001 end
local function sameColor(c, want) return c and near(c[1], want[1]) and near(c[2], want[2]) and near(c[3], want[3]) end
local function navButton(W, page)
    for _, r in ipairs(W.NavRows()) do if r.key == page then return r.button end end
end
local function glyphColor(button)
    return button.fsGlyph.textures[1].color
end
local function press(button) button.scripts.OnClick(button, "LeftButton") end
local function hover(button, on)
    local fn = button.scripts[on and "OnEnter" or "OnLeave"]
    if fn then fn(button) end
end
local function visibleText(text, root)
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and o:GetText() == text and (root == nil or under(root, o)) then return o end
    end
end
local function anyText(needle)
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and o:GetText():find(needle, 1, true) then return o end
    end
end
local function dialogText()
    local d = _G.ForeverSTUwaveConfigDialog
    if not (d and d:IsVisible()) then return nil end
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and under(d, o) and o:GetText():find("Turning off", 1, true) then return o:GetText() end
    end
end
local function confirmDialog()
    local d = _G.ForeverSTUwaveConfigDialog
    eq(d ~= nil and d:IsVisible(), true, "the confirm is open")
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and under(d, o) and o:GetText() == "Confirm" then
            local b = owner(o)
            b.scripts.OnClick(b, "LeftButton")
            return
        end
    end
    error("no Confirm button")
end
local function errorsClean() eq(#__errors, 0, "no error forwarded: " .. table.concat(__errors, " | ")) end
-- The saved module switches of a profile (the one in use by default): { [key] = false } for each module that is off.
local function stored(key, name) return ForeverSTUwaveDB.profiles[name or FS.Config.ActiveProfile()].modules[key] end
local function emptyProfile(modules)
    return { settings = {}, layout = { v = 1, frames = {} }, modules = modules or {} }
end

-- ---- core ---------------------------------------------------------------------------------------------------------

function T.the_sixteen_keys_labels_pages_and_live_flags_equal_the_prototype()
    msboot()
    local keys = MS().Keys()
    eq(#PROTO.modules, 16, "the prototype lists sixteen modules")
    eq(#keys, 18, "ModuleSwitch registers the sixteen, Loot and Meters")
    eq(keys[17], "m.loot", "Loot comes after the prototype's sixteen")
    eq(keys[18], "m.meters", "Meters comes after Loot")
    eq(MS().Page("m.loot"), "loot", "m.loot page")
    eq(MS().IsLive("m.loot"), false, "m.loot takes a reload")
    eq(MS().Page("m.meters"), "meters", "m.meters page")
    eq(MS().IsLive("m.meters"), false, "m.meters takes a reload")
    for i, m in ipairs(PROTO.modules) do
        eq(keys[i], m.key, "order at " .. i)
        eq(MS().Label(m.key), m.label, m.key .. " label")
        eq(MS().IsLive(m.key), not m.reload, m.key .. " live flag (only Nameplates turns off at once)")
        eq(MS().On(m.key), true, m.key .. " defaults on")
    end
    for _, n in ipairs(PROTO.nav) do eq(MS().Page(n.m), n.page, n.m .. " page") end
    eq(#PROTO.nav, 16, "sixteen nav entries carry a power button")
end

function T.before_the_addon_loads_every_switch_answers_on_and_nothing_is_written()
    msboot({ noLogin = true })
    eq(MS().Loaded(), false)
    eq(MS().On("m.cast"), true); eq(MS().Wanted("m.cast"), true)
    eq(MS().IsWritable(), false, "no writes before the saved variables are in")
    local ok = MS().Set("m.cast", false)
    eq(ok, false)
end

function T.a_saved_off_switch_is_off_for_the_session_and_in_the_store()
    msboot({ db = { modules = { ["m.cast"] = false, ["m.mini"] = false } } })
    eq(MS().Loaded(), true)
    eq(MS().On("m.cast"), false); eq(MS().Wanted("m.cast"), false)
    eq(MS().On("m.mini"), false)
    eq(MS().On("m.uf"), true)
    eq(MS().Pending("m.cast"), false, "off at load and still off: nothing waits")
    eq(MS().PendingCount(), 0)
end

function T.bad_saved_values_fail_open()
    msboot({ db = { profiles = { Default = emptyProfile({ ["m.cast"] = "no", ["m.mini"] = 0, ["m.bags"] = false }) } } })
    eq(MS().On("m.cast"), true, "only the value false turns a module off")
    eq(MS().On("m.mini"), true)
    eq(MS().On("m.bags"), false)
    msboot({ db = { profiles = { Default = { settings = {}, layout = { v = 1, frames = {} }, modules = "garbage" } } } })
    eq(MS().On("m.bags"), true, "a profile store that is not a table reads as all on")
    yes(MS().Set("m.bags", false), "and is replaced on the first write")
    eq(type(ForeverSTUwaveDB.profiles.Default.modules), "table")
    eq(stored("m.bags"), false)
    msboot({ db = { modules = "garbage" } })
    eq(MS().On("m.bags"), true, "an old account wide table that is not a table reads as all on")
    eq(ForeverSTUwaveDB.modules, nil, "and is dropped")
    yes(MS().Set("m.bags", false))
    eq(stored("m.bags"), false)
end

function T.when_on_runs_at_addon_loaded_after_saved_variables_and_before_login()
    local order, seen = {}, {}
    msboot({
        noLogin = true,
        db = { modules = { ["m.mini"] = false } },
        beforeLogin = function()
            MS().WhenOn("m.cast", function() order[#order + 1] = "cast"; seen.cast = MS().On("m.cast") end)
            MS().WhenOn("m.mini", function() order[#order + 1] = "mini" end)
            MS().WhenOn("m.bags", function() order[#order + 1] = "bags" end)
            local f = CreateFrame("Frame")
            f:RegisterEvent("PLAYER_LOGIN")
            f:SetScript("OnEvent", function() order[#order + 1] = "login" end)
        end,
    })
    eq(#order, 0, "nothing runs while the files load")
    Fire("ADDON_LOADED", "some-other-addon")
    eq(#order, 0, "another addon's ADDON_LOADED does not open the gate")
    Fire("ADDON_LOADED", "forever-stuwave")
    eq(table.concat(order, ","), "cast,bags", "in call order, the off module skipped, all before PLAYER_LOGIN")
    eq(seen.cast, true, "On answers the saved value inside the gate")
    Fire("PLAYER_LOGIN")
    eq(table.concat(order, ","), "cast,bags,login")
    Fire("ADDON_LOADED", "forever-stuwave")
    eq(table.concat(order, ","), "cast,bags,login", "once")
    errorsClean()
end

function T.a_late_when_on_call_runs_at_once_for_an_on_module_and_never_for_an_off_one()
    msboot({ db = { modules = { ["m.mini"] = false } } })
    local ran = {}
    MS().WhenOn("m.cast", function() ran[#ran + 1] = "cast" end)
    MS().WhenOn("m.mini", function() ran[#ran + 1] = "mini" end)
    eq(table.concat(ran, ","), "cast")
    no(MS().WhenOn("m.cast", "nope"), "a gate must be a function")
end

function T.a_throwing_gate_is_forwarded_and_the_others_still_run()
    local ran = {}
    msboot({
        noLogin = true,
        beforeLogin = function()
            MS().WhenOn("m.cast", function() error("boom") end)
            MS().WhenOn("m.bags", function() ran[#ran + 1] = "bags" end)
            MS().WhenOn("m.nope", function() ran[#ran + 1] = "nope" end)
        end,
    })
    Fire("ADDON_LOADED", "forever-stuwave")
    eq(table.concat(ran, ","), "bags,nope", "the later gates ran; an unknown key fails open")
    local text = table.concat(__errors, " | ")
    yes(text:find("boom", 1, true), "the throw was forwarded: " .. text)
    yes(text:find("m.nope", 1, true), "the unknown key was named: " .. text)
end

function T.set_writes_the_store_and_marks_a_reload_for_a_normal_module()
    msboot()
    eq(MS().Pending("m.cast"), false)
    yes(MS().Set("m.cast", false))
    eq(stored("m.cast"), false, "off is stored as false in the profile in use")
    eq(MS().Wanted("m.cast"), false)
    eq(MS().On("m.cast"), true, "the session value does not move until a reload")
    eq(MS().Pending("m.cast"), true)
    eq(MS().PendingCount(), 1)
    eq(table.concat(MS().PendingKeys(), ","), "m.cast")
    yes(MS().Set("m.mini", false))
    eq(table.concat(MS().PendingKeys(), ","), "m.cast,m.mini", "in registration order")
end

function T.turning_a_switch_back_before_the_reload_clears_the_pending_mark()
    msboot()
    MS().Set("m.cast", false)
    MS().Set("m.cast", true)
    eq(stored("m.cast"), nil, "on is stored as nothing")
    eq(MS().Pending("m.cast"), false)
    eq(MS().PendingCount(), 0)
    -- off at load, turned on now: it waits for a reload to be built
    msboot({ db = { modules = { ["m.cast"] = false } } })
    MS().Set("m.cast", true)
    eq(MS().On("m.cast"), false); eq(MS().Pending("m.cast"), true)
    MS().Set("m.cast", false)
    eq(MS().Pending("m.cast"), false)
end

function T.a_live_module_applies_at_once_and_calls_its_change_callbacks()
    msboot()
    local log, any = {}, {}
    MS().OnChange("m.np", function(new, old, key) log[#log + 1] = tostring(new) .. "/" .. tostring(old) .. "/" .. key end)
    MS().OnAnyChange(function(key, new, old) any[#any + 1] = key .. "=" .. tostring(new) end)
    yes(MS().Set("m.np", false))
    eq(MS().On("m.np"), false, "a live module's session value follows the store")
    eq(MS().Pending("m.np"), false, "and never waits for a reload")
    eq(MS().PendingCount(), 0)
    eq(table.concat(log, ","), "false/true/m.np")
    yes(MS().Set("m.np", false), "setting the same value is not an error")
    eq(#log, 1, "and calls nothing")
    MS().Set("m.cast", false)
    eq(table.concat(any, ","), "m.np=false,m.cast=false", "the any callback sees every change")
    errorsClean()
end

function T.a_throwing_change_callback_is_forwarded_and_does_not_block_the_write()
    msboot()
    MS().OnChange("m.cast", function() error("cb boom") end)
    local seen
    MS().OnAnyChange(function(key) seen = key end)
    yes(MS().Set("m.cast", false))
    eq(seen, "m.cast", "the next callback still ran")
    yes(table.concat(__errors, " "):find("cb boom", 1, true))
end

function T.set_refuses_unknown_keys_bad_values_and_read_only_settings()
    msboot()
    local ok, why = MS().Set("m.nope", false)
    eq(ok, false); yes(why and why ~= "")
    ok = MS().Set("m.cast", "off")
    eq(ok, false, "the value must be a boolean")
    eq(MS().Wanted("m.cast"), true)
    -- unreadable saved settings: read-only
    msboot({ db = { profilesVersion = 99 } })
    eq(FS.Config.IsReadOnly(), true)
    eq(MS().IsWritable(), false)
    ok, why = MS().Set("m.cast", false)
    eq(ok, false); yes(why:find("read-only", 1, true))
    eq(ForeverSTUwaveDB.modules, nil, "nothing was written")
    eq(ForeverSTUwaveDB.profiles, nil, "and no profile was made")
end

function T.built_follows_mark_built()
    msboot()
    eq(MS().Built("m.cast"), false)
    MS().MarkBuilt("m.cast")
    eq(MS().Built("m.cast"), true)
    eq(MS().Built("m.mini"), false)
end

function T.requires_and_dependents_cascade_both_ways()
    msboot()
    yes(MS().Register({ key = "m.party", requires = { "m.uf" } }), "re-registering merges and keeps the label")
    eq(MS().Label("m.party"), "Party frames")
    MS().Register({ key = "m.raid", requires = { "m.party" } })
    eq(table.concat(MS().Requires("m.raid"), ","), "m.party")
    eq(table.concat(MS().Dependents("m.uf"), ","), "m.party,m.raid", "transitive, in registration order")
    eq(table.concat(MS().Dependents("m.party"), ","), "m.raid")
    eq(#MS().Dependents("m.cast"), 0)
    local changed = MS().SetWithDeps("m.uf", false)
    eq(table.concat(changed, ","), "m.party,m.raid,m.uf")
    eq(MS().Wanted("m.party"), false); eq(MS().Wanted("m.raid"), false)
    eq(#MS().Dependents("m.uf"), 0, "an off module is not a dependent")
    changed = MS().SetWithDeps("m.raid", true)
    eq(table.concat(changed, ","), "m.uf,m.party,m.raid", "turning one on pulls its requirements in first")
    -- a requirement loop cannot hang
    MS().Register({ key = "m.uf", requires = { "m.raid" } })
    eq(#MS().Dependents("m.uf") >= 0, true)
    MS().SetWithDeps("m.uf", false)
    local none = MS().SetWithDeps("m.cast", false)
    eq(table.concat(none, ","), "m.cast")
end

function T.turn_all_on_clears_every_switch_and_marks_a_reload()
    msboot({ db = { modules = { ["m.cast"] = false, ["m.mini"] = false, ["m.future"] = false } } })
    MS().Set("m.uf", false)
    eq(MS().PendingCount(), 1)
    local log = {}
    MS().OnAnyChange(function(key, new) log[#log + 1] = key .. "=" .. tostring(new) end)
    eq(MS().TurnAllOn(), 3, "three were off")
    for _, key in ipairs(MS().Keys()) do eq(MS().Wanted(key), true, key) end
    eq(stored("m.future"), false, "a key this version does not know is left alone")
    eq(stored("m.cast"), nil)
    eq(table.concat(MS().PendingKeys(), ","), "m.cast,m.mini", "off at load and on now: a reload builds them; m.uf is back to what loaded")
    eq(#log, 3)
    eq(MS().TurnAllOn(), 0)
end

function T.the_switches_are_stored_in_the_profile_and_a_new_profile_starts_with_every_module_on()
    msboot()
    local C = FS.Config
    MS().Set("m.cast", false)
    eq(stored("m.cast"), false, "off is stored in the profile in use")
    eq(ForeverSTUwaveDB.modules, nil, "there is no account wide table")
    yes(C.NewProfile("Alt"))
    eq(stored("m.cast", "Alt"), nil, "a new profile holds no switch: every module on")
    eq(MS().Wanted("m.cast"), false, "making a profile does not switch to it")
    yes(C.SetActiveProfile("Alt"))
    eq(MS().Wanted("m.cast"), true, "Alt has Cast bars on")
    MS().Set("m.mini", false)
    eq(stored("m.mini", "Alt"), false)
    eq(stored("m.mini", "Default"), nil, "Default is untouched by a write made in Alt")
    yes(C.SetActiveProfile("Default"))
    eq(MS().Wanted("m.cast"), false); eq(MS().Wanted("m.mini"), true)
    for name, profile in pairs(ForeverSTUwaveDB.profiles) do
        eq(profile.settings.modules, nil, name .. " keeps its module switches out of the settings")
        for key in pairs(profile.settings) do eq(tostring(key):find("^m%.") == nil, true, "no m.* setting in " .. name) end
    end
    errorsClean()
end

function T.a_copy_a_reset_and_a_profile_made_as_a_copy_carry_or_clear_the_switches()
    msboot()
    local C = FS.Config
    MS().Set("m.cast", false)
    MS().Set("m.mini", false)
    yes(C.NewProfile("Twin", "Default"))
    eq(stored("m.cast", "Twin"), false, "a profile made as a copy carries the switches")
    eq(stored("m.mini", "Twin"), false)
    stored("m.cast", "Twin")
    ForeverSTUwaveDB.profiles.Twin.modules["m.cast"] = nil
    eq(stored("m.cast", "Default"), false, "and the copy is its own table")
    yes(C.NewProfile("Blank"))
    yes(C.SetActiveProfile("Blank"))
    yes(C.CopyProfile("Default"))
    eq(MS().Wanted("m.cast"), false, "Copy from replaces the module switches too")
    eq(MS().Wanted("m.mini"), false)
    yes(C.ResetProfile())
    eq(MS().Wanted("m.cast"), true, "Reset turns every module back on")
    eq(next(ForeverSTUwaveDB.profiles.Blank.modules), nil)
    eq(stored("m.cast", "Default"), false, "the other profile is untouched")
    errorsClean()
end

function T.a_relog_loads_the_switches_of_the_profile_the_character_uses()
    local db = {
        profileKeys = { [__guid] = "Alt" },
        profiles = { Default = emptyProfile(), Alt = emptyProfile({ ["m.cast"] = false, ["m.np"] = false }) },
    }
    msboot({ db = db })
    eq(FS.Config.ActiveProfile(), "Alt")
    eq(MS().On("m.cast"), false, "the session loads Alt's switch")
    eq(MS().On("m.np"), false)
    eq(MS().On("m.mini"), true)
    eq(MS().PendingCount(), 0, "what loaded is what the profile wants")
    msboot({ db = { profiles = { Default = emptyProfile(), Alt = emptyProfile({ ["m.cast"] = false }) } } })
    eq(MS().On("m.cast"), true, "the same data, for a character on Default")
end

function T.the_switches_read_the_saved_profile_even_when_this_files_loader_runs_before_configs()
    local db = { profileKeys = { [__guid] = "Alt" }, profiles = { Default = emptyProfile(), Alt = emptyProfile({ ["m.cast"] = false }) } }
    msboot({ noLogin = true, db = db })
    -- every ADDON_LOADED listener in the opposite order: ModuleSwitch's loader now runs before Config's
    local at = {}
    for i, f in ipairs(ALL) do
        if f.events and f.events.ADDON_LOADED and f.scripts and f.scripts.OnEvent then at[#at + 1] = i end
    end
    yes(#at >= 2, "both loaders are there")
    for a = 1, math.floor(#at / 2) do
        local b = #at - a + 1
        ALL[at[a]], ALL[at[b]] = ALL[at[b]], ALL[at[a]]
    end
    Fire("ADDON_LOADED", "forever-stuwave")
    eq(MS().Loaded(), true)
    eq(FS.Config.ActiveProfile(), "Alt")
    eq(MS().On("m.cast"), false, "the profile was read first, whichever loader ran first")
    eq(MS().Wanted("m.cast"), false)
    errorsClean()
end

-- ---- migration of the old account wide table ----------------------------------------------------------------------------

function T.the_account_wide_switches_are_copied_into_every_profile_once()
    local db = {
        modules = { ["m.cast"] = false, ["m.future"] = false, ["m.mini"] = true, ["junk"] = "x", [3] = false },
        profileKeys = { [__guid] = "Alt" },
        profiles = { Default = emptyProfile(), Alt = emptyProfile(), Third = { settings = {}, layout = { v = 1, frames = {} } } },
    }
    msboot({ db = db })
    for _, name in ipairs({ "Default", "Alt", "Third" }) do
        eq(stored("m.cast", name), false, name .. " got Cast bars off")
        eq(stored("m.future", name), false, name .. " got a key this version does not know")
        eq(stored("m.mini", name), nil, name .. ": only an off switch is copied")
        eq(stored("junk", name), nil, name .. ": a value that is not false is not copied")
    end
    eq(ForeverSTUwaveDB.modules, nil, "the account wide table is gone")
    eq(ForeverSTUwaveDB.modulesMigrated, true, "and marked done")
    eq(MS().On("m.cast"), false, "the session loads the copy in the profile in use")
    eq(MS().PendingCount(), 0, "so nothing waits on upgrade")
    -- once: a switch changed since, and a table that turns up later, are not copied again
    MS().Set("m.cast", true)
    ForeverSTUwaveDB.modules = { ["m.chat"] = false }
    local saved = ForeverSTUwaveDB
    msboot({ db = saved })
    eq(MS().Wanted("m.cast"), true, "the second login copies nothing back")
    eq(stored("m.chat", "Alt"), nil)
    eq(stored("m.cast", "Third"), false, "the profile that was not in use keeps its own copy")
    errorsClean()
end

function T.a_profile_made_after_the_migration_starts_with_every_module_on()
    msboot({ db = { modules = { ["m.cast"] = false } } })
    yes(FS.Config.NewProfile("After"))
    eq(stored("m.cast", "After"), nil)
    yes(FS.Config.SetActiveProfile("After"))
    eq(MS().Wanted("m.cast"), true)
end

function T.a_fresh_install_has_no_switch_stored_and_is_marked_migrated()
    msboot()
    eq(ForeverSTUwaveDB.modulesMigrated, true)
    eq(next(ForeverSTUwaveDB.profiles.Default.modules), nil)
    eq(MS().PendingCount(), 0)
end

function T.a_profile_that_saved_the_older_nameplates_key_off_keeps_its_plates_off()
    local function off() return { settings = { ["nameplates.enabled"] = false }, layout = { v = 1, frames = {} } } end
    local db = { profiles = { Default = emptyProfile(), Alt = off(), Third = off() } }
    msboot({ db = db })
    eq(stored("m.np", "Default"), nil, "a profile that never turned the plates off keeps them on")
    eq(stored("m.np", "Alt"), false, "the saved off became the module switch of that profile")
    eq(stored("m.np", "Third"), false, "in every profile that saved it, not only the one in use")
    eq(ForeverSTUwaveDB.nameplatesSwitchMigrated, true)
    -- a build that already moved it (the account wide table was the authority) does not read the older key again
    local db2 = { nameplatesSwitchMigrated = true, profiles = { Default = emptyProfile(), Alt = off() } }
    msboot({ db = db2 })
    eq(stored("m.np", "Alt"), nil, "a stale older key does not turn the plates off after the first read")
end

-- ---- a profile change against what this session built ------------------------------------------------------------------

local function chatLines()
    local lines = {}
    for _, line in ipairs(__printed) do
        if line:find("for a reload", 1, true) then lines[#lines + 1] = line end
    end
    return lines
end

local function twoProfiles(altOff)
    local modules = {}
    for _, key in ipairs(altOff or {}) do modules[key] = false end
    return { profileKeys = { [__guid] = "Default" }, profiles = { Default = emptyProfile(), Alt = emptyProfile(modules) } }
end

function T.a_profile_switch_that_differs_from_what_is_built_waits_for_a_reload_and_says_so_once()
    local W = msboot({ db = twoProfiles({ "m.cast", "m.mini" }) })
    W.Open("modules")
    local C = FS.Config
    local any, heard = {}, {}
    MS().OnAnyChange(function(key, new, old) any[#any + 1] = key .. "=" .. tostring(new) end)
    MS().OnProfileChange(function(pending, moved) heard[#heard + 1] = tostring(pending) .. ":" .. table.concat(moved, ",") end)
    __printed = {}
    yes(C.SetActiveProfile("Alt"))
    eq(MS().Wanted("m.cast"), false); eq(MS().On("m.cast"), true, "what is built does not move until a reload")
    eq(MS().PendingCount(), 2)
    eq(table.concat(MS().PendingKeys(), ","), "m.cast,m.mini")
    eq(table.concat(heard, "|"), "2:m.cast,m.mini", "one profile callback with the count and the moved keys")
    eq(table.concat(any, ","), "m.cast=false,m.mini=false", "the any callback saw both moves")
    local lines = chatLines()
    eq(#lines, 1, "one chat line: " .. table.concat(__printed, " | "))
    eq(lines[1], "|cffff4488Forever STUwave|r: 2 modules wait for a reload. Use Reload UI in /fsconfig.", "the footer's wording")
    -- the footer counts them and the hot Reload button lights; the Modules list marks both rows
    local pending = W.Footer.Pending()
    eq(#pending, 2); eq(pending[1].label, "Cast bars"); eq(pending[2].label, "Minimap")
    eq(W.Footer.reload.fsCount, 2, "the Reload UI count")
    eq(W.Footer.reload.fsHot, true, "the Reload button is hot")
    eq(W.RowByKey("m.cast", "modules").reload(), "Takes a Reload UI.")
    -- and every part of the window shows the new profile at once
    eq(navButton(W, "cast").fsPower.fsOn, false, "the nav power button is off")
    eq(navButton(W, "mini").fsPower.fsOn, false)
    eq(navButton(W, "unit").fsPower.fsOn, true)
    eq(W.RowByKey("m.cast", "modules").row.control.fsChecked, false, "the Modules list toggle follows")
    eq(W.RowByKey("m.uf", "modules").row.control.fsChecked, true)
    yes(visibleText("RELOAD"), "the list tags the rows that wait")
    errorsClean()
end

function T.a_profile_switch_that_matches_what_is_built_says_nothing_and_waits_for_nothing()
    local W = msboot({ db = twoProfiles({}) })
    W.Open("modules")
    local heard = {}
    MS().OnProfileChange(function(pending, moved) heard[#heard + 1] = pending .. ":" .. #moved end)
    __printed = {}
    yes(FS.Config.SetActiveProfile("Alt"))
    eq(MS().PendingCount(), 0)
    eq(#chatLines(), 0, "no chat line")
    eq(table.concat(heard, "|"), "0:0", "the profile callback still ran, with nothing to wait for")
    eq(#W.Footer.Pending(), 0)
    eq(W.Footer.reload.fsHot ~= true, true, "the Reload button stays quiet")
    -- a profile that turns a module off, then a profile that matches the build again: the wait ends
    FS.Config.SetActiveProfile("Default")
    FS.Config.SetActiveProfile("Alt")
    ForeverSTUwaveDB.profiles.Alt.modules["m.cast"] = false
    yes(FS.Config.SetActiveProfile("Default"))
    eq(MS().PendingCount(), 0, "back on the profile that matches the build")
    errorsClean()
end

function T.a_profile_switch_that_turns_a_module_that_is_off_at_load_on_waits_for_a_reload_too()
    msboot({ db = { profileKeys = { [__guid] = "Alt" }, profiles = { Default = emptyProfile(), Alt = emptyProfile({ ["m.chat"] = false }) } } })
    eq(MS().On("m.chat"), false)
    __printed = {}
    yes(FS.Config.SetActiveProfile("Default"))
    eq(MS().Wanted("m.chat"), true); eq(MS().On("m.chat"), false)
    eq(MS().Pending("m.chat"), true)
    local lines = chatLines()
    eq(#lines, 1)
    yes(lines[1]:find(": 1 module waits for a reload. Use Reload UI in /fsconfig.", 1, true), lines[1])
end

function T.a_live_module_follows_a_profile_switch_at_once_and_is_not_counted()
    msboot({ db = twoProfiles({ "m.np", "m.cast" }) })
    local log = {}
    MS().OnChange("m.np", function(new, old, key) log[#log + 1] = tostring(new) .. "/" .. tostring(old) .. "/" .. key end)
    __printed = {}
    yes(FS.Config.SetActiveProfile("Alt"))
    eq(MS().On("m.np"), false, "Nameplates follows the profile now")
    eq(MS().Pending("m.np"), false)
    eq(table.concat(log, ","), "false/true/m.np", "its change callback applied it")
    eq(table.concat(MS().PendingKeys(), ","), "m.cast", "only the module that needs a reload waits")
    yes(chatLines()[1]:find(": 1 module waits for a reload.", 1, true), table.concat(__printed, " | "))
    eq(#chatLines(), 1)
    -- and back: the live module is on again, still nothing for it to wait on
    __printed = {}
    yes(FS.Config.SetActiveProfile("Default"))
    eq(MS().On("m.np"), true)
    eq(MS().PendingCount(), 0)
    eq(#chatLines(), 0, "back on the profile that matches the build: no line")
    eq(table.concat(log, ","), "false/true/m.np,true/false/m.np")
    errorsClean()
end

function T.a_swap_from_the_head_band_picker_lights_reload_ui_and_says_so_once_like_the_profiles_page()
    local W = msboot({ db = twoProfiles({ "m.cast", "m.mini" }) })
    W.Open("modules")
    local picker
    for _, o in ipairs(ALL) do if o.fsProfilePicker then picker = o end end
    yes(picker, "the picker is in the head band")
    local function pick(name)
        picker.control.scripts.OnClick(picker.control)
        local entry
        for _, o in ipairs(ALL) do
            if o.kind == "FontString" and o:IsVisible() and under(_G.ForeverSTUwaveConfigMenu, o) and o:GetText() == name then entry = o end
        end
        local b = entry.parent
        while b and not b.scripts.OnClick do b = b.parent end
        b.scripts.OnClick(b)
    end
    __printed = {}
    pick("Alt")
    eq(FS.Config.ActiveProfile(), "Alt")
    eq(table.concat(MS().PendingKeys(), ","), "m.cast,m.mini", "the modules Alt turns off wait for a reload")
    eq(#chatLines(), 1, "one chat line, not one per module")
    yes(chatLines()[1]:find(": 2 modules wait for a reload. Use Reload UI in /fsconfig.", 1, true), chatLines()[1])
    eq(W.Footer.reload.fsCount, 2, "the footer's Reload UI count")
    eq(W.Footer.reload.fsHot, true, "the hot Reload button")
    eq(picker.control.fsLabel:GetText(), "Alt", "the picker names the new profile")
    -- back to the profile that matches the build: the wait ends, nothing is said
    __printed = {}
    pick("Default")
    eq(MS().PendingCount(), 0)
    eq(#chatLines(), 0, "a swap that matches the build says nothing")
    eq(W.Footer.reload.fsHot ~= true, true, "the Reload button goes quiet")
    errorsClean()
end

function T.a_copy_and_a_reset_count_like_a_switch()
    msboot({ db = twoProfiles({ "m.cast", "m.raid" }) })
    local C = FS.Config
    __printed = {}
    yes(C.CopyProfile("Alt"))
    eq(table.concat(MS().PendingKeys(), ","), "m.raid,m.cast", "in registration order")
    eq(#chatLines(), 1, "Copy from says it once")
    yes(chatLines()[1]:find(": 2 modules wait for a reload.", 1, true))
    __printed = {}
    yes(C.ResetProfile())
    eq(MS().PendingCount(), 0, "Reset puts every module back on: it matches what is built")
    eq(#chatLines(), 0)
    -- a reset of a profile whose modules were off at load waits for them to come back
    msboot({ db = { profiles = { Default = emptyProfile({ ["m.cast"] = false }) } } })
    __printed = {}
    yes(FS.Config.ResetProfile())
    eq(MS().Pending("m.cast"), true)
    eq(#chatLines(), 1)
end

function T.the_character_resolving_late_at_login_counts_as_a_profile_change()
    -- the GUID was not readable at ADDON_LOADED, so Default was in use; PLAYER_LOGIN resolves the character's own profile
    local db = { profileKeys = { [__guid] = "Alt" }, profiles = { Default = emptyProfile(), Alt = emptyProfile({ ["m.cast"] = false }) } }
    local real = UnitGUID
    UnitGUID = function() return nil end
    msboot({ db = db, noLogin = true })
    Fire("ADDON_LOADED", "forever-stuwave")
    eq(FS.Config.ActiveProfile(), "Default")
    eq(MS().On("m.cast"), true, "the session was built from Default")
    eq(MS().PendingCount(), 0)
    UnitGUID = real
    __printed = {}
    Fire("PLAYER_LOGIN")
    eq(FS.Config.ActiveProfile(), "Alt")
    eq(MS().Pending("m.cast"), true, "Alt turns Cast bars off, so it waits for a reload")
    eq(#chatLines(), 1)
    UnitGUID = real
end

function T.a_profile_change_in_read_only_mode_does_nothing_and_a_throwing_listener_does_not_stop_the_line()
    msboot({ db = twoProfiles({ "m.cast" }) })
    MS().OnProfileChange(function() error("listener boom") end)
    __printed = {}
    yes(FS.Config.SetActiveProfile("Alt"))
    yes(table.concat(__errors, " "):find("listener boom", 1, true), "the throw was forwarded")
    eq(#chatLines(), 1, "the chat line is not lost to another listener")
    __errors = {}
    msboot({ db = { profilesVersion = 99 } })
    eq(MS().IsWritable(), false)
    eq(MS().PendingCount(), 0)
end

function T.all_on_acts_on_the_profile_in_use_only()
    msboot({ db = twoProfiles({ "m.cast" }) })
    local C = FS.Config
    ForeverSTUwaveDB.profiles.Default.modules["m.mini"] = false
    ForeverSTUwaveDB.profiles.Default.modules["m.chat"] = false
    eq(MS().TurnAllOn(), 2, "two were off in Default")
    eq(stored("m.mini", "Default"), nil)
    eq(stored("m.cast", "Alt"), false, "the other profile is untouched")
    yes(C.SetActiveProfile("Alt"))
    eq(MS().Wanted("m.cast"), false)
    eq(MS().TurnAllOn(), 1)
    eq(stored("m.cast", "Alt"), nil)
end

function T.snapshot_lists_every_switch()
    msboot({ db = { modules = { ["m.cast"] = false } } })
    local snap = MS().Snapshot()
    local n = 0
    for key, on in pairs(snap) do n = n + 1; eq(on, key ~= "m.cast", key) end
    eq(n, 18)
end

-- ---- the nav, the card and the list -------------------------------------------------------------------------------

function T.the_modules_page_lists_every_switch_between_profiles_and_help()
    local W = msboot()
    local cats = W.Categories()
    local at = {}
    for i, c in ipairs(cats) do at[c.key] = i end
    yes(at.modules, "the Modules page is registered")
    eq(cats[at.modules].group, "GENERAL")
    yes(at.profiles < at.modules and at.modules < at.help, "after Profiles, before Help")
    W.Open("modules")
    local page, tab = W.Current()
    eq(page, "modules"); eq(tab, "all")
    for _, m in ipairs(PROTO.modules) do
        local entry = W.RowByKey(m.key, "modules")
        yes(entry, m.key .. " has a row")
        eq(entry.label, m.label, m.key)
        eq(entry.kind, "switch")
        yes(visibleText(m.label), m.label .. " is on screen")
        eq(type(entry.reload), "function", m.key .. " exposes its reload line to the footer")
        eq(entry.reload(), nil, "nothing pending yet")
    end
    errorsClean()
end

function T.every_module_page_gets_a_power_button_and_the_others_get_none()
    local W = msboot()
    W.Open("unit")
    local S = W.Spec
    for _, n in ipairs(PROTO.nav) do
        local b = navButton(W, n.page)
        yes(b, n.page .. " has a nav button")
        eq(b.fsLabel:GetText(), n.label, n.page .. " label equals the prototype")
        local p = b.fsPower
        yes(p, n.page .. " has a power button")
        eq(p.w, S.PWR, "PWR wide"); eq(p.h, S.PWR, "PWR tall")
        eq(p.fsKey, n.m)
        local slot = W.NavSlot(n.page)
        eq(p.parent, slot, "seated in the nav slot")
        eq(slot.points[1].x, -S.PWR_R, "PWR_R from the item edge")
    end
    for _, page in ipairs({ "classmod", "role", "profiles", "help", "modules" }) do
        local b = navButton(W, page)
        yes(b, page .. " exists")
        eq(b.fsPower, nil, page .. " has no power button")
    end
    errorsClean()
end

function T.the_power_glyph_is_pink_when_on_dim_when_off_and_cyan_on_hover()
    local W = msboot()
    W.Open("cast")
    local C = W.C
    local p = navButton(W, "cast").fsPower
    yes(#p.fsGlyph.textures >= 5, "the glyph is a set of rects")
    yes(sameColor(glyphColor(p), C.pink), "on: pink")
    hover(p, true)
    yes(sameColor(glyphColor(p), C.cyan), "hover: cyan")
    hover(p, false)
    yes(sameColor(glyphColor(p), C.pink))
    press(p)
    eq(MS().Wanted("m.cast"), false, "a click on the nav power button turns it off")
    local dim = glyphColor(p)
    yes(not sameColor(dim, C.pink) and not sameColor(dim, C.cyan), "off: a dim glyph")
    yes(dim[1] < 0.5 and dim[2] < 0.5, "dimmer than the on state")
    hover(p, true)
    yes(sameColor(glyphColor(p), C.cyan), "hover over an off module: cyan")
    hover(p, false)
    press(p)
    eq(MS().Wanted("m.cast"), true, "and back on")
    yes(sameColor(glyphColor(p), C.pink))
    hover(p, true)
    local tip = table.concat(TOOLTIP.history, " | ")
    yes(tip:find("Turn off Cast bars", 1, true), tip)
    yes(tip:find("Reload UI", 1, true), "the tooltip says a reload applies it: " .. tip)
    errorsClean()
end

function T.the_nav_text_mutes_when_off_and_stays_muted_when_the_nav_repaints()
    local W = msboot()
    W.Open("cast")
    local C = W.C
    local b = navButton(W, "cast")
    b.fsLabel:SetTextColor(C.cyan[1], C.cyan[2], C.cyan[3], 1)
    yes(sameColor(b.fsLabel.textColor, C.cyan), "on and selected: cyan")
    MS().Set("m.cast", false)
    local c = b.fsLabel.textColor
    yes(c and c[1] < 0.5 and c[2] > 0.4, "off and selected: a dim cyan, got " .. tostring(c and c[1]) .. "," .. tostring(c and c[2]))
    b.fsLabel:SetTextColor(C.cyan[1], C.cyan[2], C.cyan[3], 1)      -- what the nav does on every select
    c = b.fsLabel.textColor
    yes(c[1] < 0.5, "a repaint by the nav stays muted")
    b.fsSelected = false
    b.fsLabel:SetTextColor(C.muted[1], C.muted[2], C.muted[3], 1)
    c = b.fsLabel.textColor
    yes(c[1] < C.muted[1] - 0.1, "off and not selected: dimmer than the muted nav text")
    MS().Set("m.cast", true)
    c = b.fsLabel.textColor
    yes(sameColor(c, C.muted), "back on: the nav colour returns")
end

function T.an_off_module_shows_the_off_card_on_its_page()
    local W = msboot({ db = { modules = { ["m.cast"] = false } } })
    W.Open("cast")
    yes(visibleText("Cast bars is off."), "the card says the module is off")
    yes(visibleText("Blizzard's own shows instead. Turning it on takes a Reload UI."))
    no(visibleText("No settings yet. The power button in the list turns cast bars off."), "the page body is covered")
    local card = _G.ForeverSTUwaveConfigOffCard
    yes(card and card:IsShown(), "the card is shown")
    -- the page's tab page is hidden underneath, so nothing under the card is hovered or scrolled
    local rec = W.I.ui.tabRec
    eq(rec.page:IsShown(), false)
    -- a different page is unaffected
    W.Open("mini")
    no(card:IsShown(), "no card on a page whose module is on")
    yes(W.I.ui.tabRec.page:IsShown())
    W.Open("cast")
    yes(card:IsShown(), "and back")
    -- a module turned off this session is still running until the reload
    MS().Set("m.mini", false)
    W.Open("mini")
    yes(visibleText("Minimap turns off at the next Reload UI."), "running now, off after the reload")
    errorsClean()
end

function T.the_off_card_for_a_live_module_says_where_to_turn_it_on()
    local W = msboot()
    W.Open("plates")
    MS().Set("m.np", false)
    yes(visibleText("Nameplates is off."), "a live module is simply off")
    yes(visibleText("Blizzard's own shows instead. Turn it on with the power button here or in the list."))
    errorsClean()
end

function T.the_card_power_button_turns_the_module_back_on()
    local W = msboot({ db = { modules = { ["m.cast"] = false } } })
    W.Open("cast")
    local card = _G.ForeverSTUwaveConfigOffCard
    yes(card:IsShown())
    local big = card.fsBig
    yes(big and big.w == 64 and big.h == 64, "a 64 unit button")
    yes(sameColor(glyphColor(big), W.C.line) == false and glyphColor(big)[1] < 0.5, "dim glyph while off")
    hover(big, true)
    yes(sameColor(glyphColor(big), W.C.cyan), "hover: cyan")
    hover(big, false)
    press(big)
    eq(MS().Wanted("m.cast"), true)
    no(card:IsShown(), "the card closes")
    yes(W.I.ui.tabRec.page:IsShown(), "and the page is back")
    eq(MS().Pending("m.cast"), true, "it was off at load, so a reload builds it")
    errorsClean()
end

-- The Pet bar off card carries a ? (questions 180, 183): the game's pet unit frame comes back while the pet bar is off.
function T.the_pet_bar_off_card_has_a_help_icon_saying_the_pet_unit_frame_belongs_to_unit_frames()
    local W = msboot({ db = { modules = { ["m.pet"] = false } } })
    W.Open("pet")
    local card = _G.ForeverSTUwaveConfigOffCard
    yes(card and card:IsShown(), "the card is shown")
    local help = card.fsHelp
    yes(help and help:IsShown(), "a ? on the card")
    local tip = help.fsTip
    yes(tip:find("pet unit frame", 1, true) and tip:find("comes back", 1, true), "the tip says the game's pet frame comes back: " .. tostring(tip))
    help.scripts.OnEnter(help)
    eq(TOOLTIP.text, tip, "hovering the ? shows it")
    -- seated on the second line, right of where its centred text ends
    local pt = help.points[1]
    eq(pt.rel, card.fsLine2, "anchored to the second line")
    yes(pt.x >= card.fsLine2:GetStringWidth() / 2, "right of the text, not on it")
    yes(visibleText("Pet bar is off."), "the card still says the module is off")
    yes(visibleText("Blizzard's own shows instead. Turning it on takes a Reload UI."), "and keeps its two lines")
    errorsClean()
end

function T.the_pet_bar_help_icon_follows_the_page_and_no_other_off_card_has_one()
    local W = msboot({ db = { modules = { ["m.pet"] = false, ["m.cast"] = false } } })
    W.Open("pet")
    local card = _G.ForeverSTUwaveConfigOffCard
    yes(card.fsHelp and card.fsHelp:IsShown(), "the Pet bar card has its ?")
    W.Open("cast")
    yes(card:IsShown(), "the Cast bars card is up")
    no(card.fsHelp and card.fsHelp:IsShown(), "no ? on a card with nothing to add")
    W.Open("pet")
    yes(card.fsHelp:IsShown(), "and it is back on the Pet bar card")
    -- a module turned back on closes the card, the ? with it
    MS().Set("m.pet", true)
    no(card:IsShown())
    errorsClean()
end

function T.a_pending_reload_marks_the_row_the_nav_count_and_the_registry_and_clears_when_turned_back()
    local W = msboot()
    W.Open("modules")
    local entry = W.RowByKey("m.cast", "modules")
    no(visibleText("RELOAD"), "no tag yet")
    local nav = navButton(W, "modules")
    local function chip()
        for _, o in ipairs(ALL) do
            if o.kind == "FontString" and o:IsVisible() and under(nav, o) and o:GetText():match("^%d+$") then return o end
        end
    end
    no(chip(), "no count yet")
    yes(press_label("Cast bars"))
    eq(MS().Wanted("m.cast"), false)
    yes(visibleText("RELOAD"), "the row carries the reload tag")
    eq(entry.reload(), "Takes a Reload UI.")
    yes(chip() and chip():GetText() == "1", "the Modules nav item counts one")
    yes(press_label("Minimap"))
    eq(chip():GetText(), "2")
    yes(press_label("Cast bars"))
    eq(MS().PendingCount(), 1)
    eq(entry.reload(), nil, "turning it back clears the registry line")
    eq(chip():GetText(), "1")
    yes(press_label("Minimap"))
    no(visibleText("RELOAD"), "turning both back clears the tag")
    no(chip(), "and the count")
    errorsClean()
end

function T.a_live_row_has_no_reload_tag()
    local W = msboot()
    W.Open("modules")
    yes(press_label("Nameplates"))
    eq(MS().Wanted("m.np"), false)
    no(visibleText("RELOAD"))
    eq(W.RowByKey("m.np", "modules").reload(), nil)
end

function T.turning_off_a_module_others_need_asks_once_and_names_them()
    local W = msboot()
    MS().Register({ key = "m.party", requires = { "m.uf" } })
    MS().Register({ key = "m.raid", requires = { "m.uf" } })
    W.Open("unit")
    local p = navButton(W, "unit").fsPower
    press(p)
    eq(MS().Wanted("m.uf"), true, "nothing changed before the answer")
    eq(dialogText(), "Turning off Unit frames also turns off Party frames and Raid frames.")
    confirmDialog()
    eq(MS().Wanted("m.uf"), false); eq(MS().Wanted("m.party"), false); eq(MS().Wanted("m.raid"), false)
    -- cancel leaves everything on
    press(p)   -- turning it back on needs no question
    eq(MS().Wanted("m.uf"), true)
    eq(dialogText(), nil, "turning on never asks")
    press(navButton(W, "party").fsPower)
    eq(MS().Wanted("m.party"), true, "party was pulled back by its parent only when asked; now it is still off or on as set")
    errorsClean()
end

function T.a_cancelled_confirm_changes_nothing()
    local W = msboot()
    MS().Register({ key = "m.party", requires = { "m.uf" } })
    W.Open("unit")
    press(navButton(W, "unit").fsPower)
    local d = _G.ForeverSTUwaveConfigDialog
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and under(d, o) and o:GetText() == "Cancel" then
            local b = owner(o); b.scripts.OnClick(b, "LeftButton")
        end
    end
    eq(MS().Wanted("m.uf"), true); eq(MS().Wanted("m.party"), true)
end

function T.a_help_mark_on_the_power_button_names_the_dependents()
    local W = msboot()
    W.Open("unit")
    local b = navButton(W, "unit")
    no(b.fsPowerHelp:IsShown(), "no mark while nothing needs it")
    MS().Register({ key = "m.party", requires = { "m.uf" } })
    MS().Register({ key = "m.raid", requires = { "m.uf" } })
    W.RefreshAll()
    -- a registration alone does not repaint the nav; any switch change does
    MS().Set("m.chat", false)
    yes(b.fsPowerHelp:IsShown(), "a ? beside the power button")
    local tip = b.fsPowerHelp.fsTip
    yes(tip:find("Party frames", 1, true) and tip:find("Raid frames", 1, true), tip)
    MS().SetWithDeps("m.uf", false)
    no(b.fsPowerHelp:IsShown(), "no mark once the dependents are off")
end

function T.all_on_in_profiles_turns_every_module_back_on_and_marks_a_reload()
    local W = msboot({ db = { modules = { ["m.cast"] = false, ["m.mini"] = false } } })
    MS().Set("m.uf", false)
    W.Open("profiles")
    yes(visibleText("MODULES"), "a Modules section on the Profiles page")
    local entry = W.RowByKey("allon", "profiles") or (function()
        for _, e in ipairs(W.Rows()) do if e.label == "Turn every module back on" then return e end end
    end)()
    yes(entry, "the ALL ON row")
    eq(entry.page, "profiles")
    local b = entry.row.control
    yes(visibleText("ALL ON"))
    local tip = entry.row.fsHelp and entry.row.fsHelp.fsTip or ""
    eq(tip, "Every power button in the list back on, for the profile in use. Takes a Reload UI.")
    press(b)
    for _, key in ipairs(MS().Keys()) do eq(MS().Wanted(key), true, key) end
    eq(table.concat(MS().PendingKeys(), ","), "m.cast,m.mini", "the two that were off at load wait for a reload")
    errorsClean()
end

function T.read_only_settings_disable_the_power_buttons()
    local W = msboot({ db = { profilesVersion = 99 } })
    W.Open("cast")
    local p = navButton(W, "cast").fsPower
    press(p)
    eq(MS().Wanted("m.cast"), true, "nothing changed")
    yes(p.alpha < 1, "the disabled look")
    local said = table.concat(__printed, " | ")
    yes(said:find("read-only", 1, true), "the player is told: " .. said)
end

function T.a_list_row_shows_the_changed_dot_and_its_reset_turns_the_module_on()
    local W = msboot()
    W.Open("modules")
    local entry = W.RowByKey("m.cast", "modules")
    no(entry.row.fsDot:IsShown(), "no dot while on")
    MS().Set("m.cast", false)
    W.RefreshAll()
    yes(entry.row.fsDot:IsShown(), "a pink dot while off (not the default)")
    yes(W.ChangedKeys("modules")[1] == "m.cast")
    W.ResetKeys({ "m.cast" })
    eq(MS().Wanted("m.cast"), true)
    no(entry.row.fsDot:IsShown())
end

function T.the_list_toggle_and_the_power_button_stay_in_step()
    local W = msboot()
    W.Open("modules")
    local row = W.RowByKey("m.mini", "modules").row
    row.control.scripts.OnClick(row.control, "LeftButton")
    eq(MS().Wanted("m.mini"), false)
    yes(sameColor(glyphColor(navButton(W, "mini").fsPower), W.C.pink) == false, "the nav button followed")
    press(navButton(W, "mini").fsPower)
    eq(MS().Wanted("m.mini"), true)
    eq(row.control.fsChecked, true, "and the list toggle followed")
end

function T.the_list_asks_before_turning_off_a_module_others_need()
    local W = msboot()
    MS().Register({ key = "m.party", requires = { "m.uf" } })
    W.Open("modules")
    local row = W.RowByKey("m.uf", "modules").row
    row.control.scripts.OnClick(row.control, "LeftButton")
    eq(MS().Wanted("m.uf"), true)
    eq(dialogText(), "Turning off Unit frames also turns off Party frames.")
    confirmDialog()
    eq(MS().Wanted("m.party"), false)
end

function T.a_window_without_the_switch_store_still_opens()
    -- the config harnesses run without Core/ModuleSwitch.lua: ConfigModules.lua must do nothing then
    local W = boot()
    W.Open("cast")
    for _, c in ipairs(W.Categories()) do no(c.key == "modules", "no Modules page without the store") end
    eq(#__errors, 0)
end

local CLASSMOD_TABS = { "general", "druid", "hunter", "mage", "paladin", "priest", "rogue", "shaman", "warlock", "warrior" }

-- the rows the window holds for a Class modules tab (page, tab) as a list of their kinds
local function classmodKinds(W, tab)
    W.Open("classmod", tab)
    local kinds = {}
    for _, e in ipairs(W.Rows()) do
        if e.page == "classmod" and e.tab == tab then kinds[#kinds + 1] = e.kind end
    end
    return kinds
end

function T.with_the_gunsight_off_every_class_modules_tab_says_so_in_place_of_its_rows()
    local W = msboot({ db = { modules = { ["m.gs"] = false } } })
    for _, tab in ipairs(CLASSMOD_TABS) do
        local kinds = classmodKinds(W, tab)
        eq(table.concat(kinds, ","), "note", "the " .. tab .. " tab holds the note and nothing else")
    end
    W.Open("classmod", "general")
    yes(anyText("Gunsight HUD is off. Turning it on takes a Reload UI."), "the off text")
    errorsClean()
end

function T.the_class_modules_note_follows_the_switch_turned_back_on_before_the_reload()
    local W = msboot({ db = { modules = { ["m.gs"] = false } } })
    W.Open("classmod", "general")
    yes(anyText("Gunsight HUD is off."))
    MS().Set("m.gs", true)
    W.RefreshAll()
    yes(anyText("Gunsight HUD turns on at the next Reload UI."), "switched back on, waiting for the reload")
    no(anyText("Gunsight HUD is off."), "the old line is gone")
    errorsClean()
end

function T.with_the_gunsight_on_the_class_modules_tabs_hold_their_rows()
    -- this window loads no class module, so only the General tab (the plate, which needs the Gunsight areas file) has rows
    local W = msboot()
    local kinds = classmodKinds(W, "general")
    yes(#kinds > 0, "the General tab has rows")
    for _, kind in ipairs(kinds) do no(kind == "note", "no off note on General") end
    for _, tab in ipairs(CLASSMOD_TABS) do
        W.Open("classmod", tab)
        no(anyText("Gunsight HUD is off."), "no off text on " .. tab .. " while the module is on")
    end
    errorsClean()
end

function T.zz_unused() end
"""

# press_label: a click on the switch row with this label (the list toggle), shared by several checks
HELPERS = r"""
local function press_label(label)
    local r = row(label)
    if not r then error("no visible row " .. label, 2) end
    local b = r.control
    if not b.enabled then return false end
    b.scripts.OnClick(b, "LeftButton")
    return true
end
"""

CHECK_NAMES: list[str] = []


def run_lua_checks() -> int:
    global CHECK_NAMES
    CHECK_NAMES = [n for n in re.findall(r"^function T\.([a-z0-9_]+)\(", CHECKS, re.M) if not n.startswith("zz_")]
    proto = proto_modules()
    base.CHECKS = base.CHECKS.replace("__checks = T", HELPERS + CHECKS + "\n__checks = T")
    failed = 0
    for name in CHECK_NAMES:
        try:
            lua = base.boot()
            lua.globals().__msSrc = MS_FILE.read_text(encoding="utf-8")
            lua.globals().PROTO = base.to_lua(lua, proto)
            lua.eval("__checks")[name]()
            print(f"ok    {name}")
        except LuaError as err:
            failed += 1
            print(f"FAIL  {name}: {' '.join(str(err).splitlines()[:2])[:500]}")
    return failed


# ---- the module gates (B5a): the real .toc in a tolerant mock client -------------------------------------------------------
#
# The checks above run Core/ModuleSwitch.lua inside the config window harness. These run EVERY file of the real .toc, in
# order, in a mock client whose frames accept any call, then fire ADDON_LOADED, PLAYER_LOGIN and PLAYER_ENTERING_WORLD.
# Each Blizzard frame a module may dim, hook or reparent is a stub that records every call that is not a read. A module
# that is off must build nothing of its own, leave every one of those stubs untouched and keep its API tables defined; the
# same module on must build and take over as before. One row per gated module.

GATE_WORLD = r"""
-- Gate world: a tolerant mock client for loading real module files and watching Blizzard frames.
__touched, __made, __errors, __printed, __evFrames, __timers = {}, {}, {}, {}, {}, {}
__phase, __loadFailed = "load", {}
local watched = {}                 -- stub -> label
local ownMT = {}

-- the files whose code is on the stack (the .toc path is each chunk's name)
local function stackFiles()
    local set, level = {}, 3
    while true do
        local info = debug.getinfo(level, "S")
        if not info then break end
        set[(info.source:gsub("^@", ""))] = true
        level = level + 1
    end
    return set
end
__touchedBy = {}
local function touch(entry)
    __touched[#__touched + 1] = entry
    __touchedBy[#__touched] = stackFiles()
end

local NUMBERS = {
    GetWidth = 250, GetHeight = 252, GetScale = 1, GetEffectiveScale = 1, GetLeft = 100, GetRight = 350,
    GetTop = 700, GetBottom = 450, GetAlpha = 1, GetFrameLevel = 1, GetNumPoints = 0, GetNumChildren = 0,
    GetEffectiveAlpha = 1, GetNumRegions = 0, GetStringWidth = 40, GetStringHeight = 10, GetValue = 0, GetID = 0, GetDrawLayer = nil,
}
local STRINGS = { GetFrameStrata = "MEDIUM", GetObjectType = "Frame", GetText = "", GetTexture = "", GetFont = "x" }

local function isRead(name)
    return name:find("^Get") or name:find("^Is") or name:find("^Has") or name:find("^Can") or name == "Hide" and false
end

local function Sponge(label, isWatched)
    local self = { _label = label, _scripts = {}, _events = {}, _hooks = {}, _regions = {}, _points = {} }
    if isWatched then watched[self] = label end
    return setmetatable(self, ownMT)
end

ownMT.__index = function(t, k)
    if type(k) ~= "string" or not k:find("^%u") then return nil end
    if k == "SetScript" then
        return function(self, name, fn)
            if watched[self] then touch(self._label .. ":SetScript") end
            self._scripts[name] = fn
        end
    elseif k == "HookScript" then
        return function(self, name, fn)
            if watched[self] then touch(self._label .. ":HookScript") end
            self._hooks[name] = self._hooks[name] or {}
            table.insert(self._hooks[name], fn)
        end
    elseif k == "GetScript" then
        return function(self, name) return self._scripts[name] end
    elseif k == "RegisterEvent" or k == "RegisterUnitEvent" then
        return function(self, event)
            if watched[self] then touch(self._label .. ":" .. k) end
            self._events[event] = true
            if not self._listed then self._listed = true; __evFrames[#__evFrames + 1] = self end
        end
    elseif k == "UnregisterEvent" then
        return function(self, event)
            if watched[self] then touch(self._label .. ":UnregisterEvent") end
            self._events[event] = nil
        end
    elseif k == "UnregisterAllEvents" then
        return function(self)
            if watched[self] then touch(self._label .. ":UnregisterAllEvents") end
            self._events = {}
        end
    elseif k == "GetName" then
        return function(self) return self._name end
    elseif k == "GetParent" then
        return function(self) return self._parent end
    elseif k == "GetChildren" or k == "GetRegions" then
        return function() end
    elseif k == "SetPoint" then
        return function(self, point, rel, relPoint, x, y)
            if watched[self] then touch(self._label .. ":SetPoint") end
            self._points[#self._points + 1] = { point, rel, relPoint, x, y }
        end
    elseif k == "ClearAllPoints" then
        return function(self)
            if watched[self] then touch(self._label .. ":ClearAllPoints") end
            self._points = {}
        end
    elseif k == "GetPoint" then
        return function(self, i)
            local p = self._points[i or 1]
            if p then return p[1], p[2], p[3], p[4], p[5] end
        end
    elseif k == "GetNumPoints" then
        return function(self) return #self._points end
    elseif k == "SetParent" then
        return function(self, p)
            if watched[self] then touch(self._label .. ":SetParent") end
            self._parent = p
        end
    elseif k == "Show" or k == "Hide" or k == "SetShown" then
        return function(self, v)
            if watched[self] then touch(self._label .. ":" .. k) end
            if k == "Show" then self._shown = true elseif k == "Hide" then self._shown = false else self._shown = v and true or false end
        end
    elseif k == "IsShown" or k == "IsVisible" then
        return function(self) return self._shown ~= false end
    elseif k:find("^Create") then
        return function(self, ...)
            local child = Sponge((self._label or "?") .. "." .. k)
            child._parent = self
            return child
        end
    elseif NUMBERS[k] ~= nil then
        return function() return NUMBERS[k] end
    elseif STRINGS[k] ~= nil then
        return function() return STRINGS[k] end
    elseif k:find("^Is") or k:find("^Has") or k:find("^Can") then
        return function() return false end
    elseif k:find("^Get") then
        return function() end
    end
    return function(self, ...)
        if watched[self] then touch(self._label .. ":" .. k) end
    end
end
ownMT.__newindex = function(t, k, v)
    -- a script field or method written on a watched Blizzard stub counts as a touch
    if watched[t] and type(k) == "string" and k:sub(1, 1) ~= "_" then
        touch(t._label .. ":write:" .. k)
    end
    rawset(t, k, v)
end

-- A Blizzard frame the module under test may only read: every non-read call on it is recorded.
function Watch(name, fields)
    local f = Sponge(name, true)
    f._name = name
    if fields then for k, v in pairs(fields) do rawset(f, k, v) end end
    _G[name] = f
    return f
end

function CreateFrame(kind, name, parent, template)
    local f = Sponge(name or ("(" .. tostring(kind) .. ")"))
    f._name, f._kind, f._parent = name, kind, parent
    __made[#__made + 1] = { name = name, phase = __phase, files = stackFiles() }
    f._madeBy = __made[#__made].files
    if name then _G[name] = f end
    return f
end

function hooksecurefunc(a, b, c)
    if type(a) == "string" then
        touch("hooksecurefunc:" .. a)
    elseif type(a) == "table" and watched[a] then
        touch(watched[a] .. ":hooksecurefunc:" .. tostring(b))
    end
end

UIParent = Sponge("UIParent")
UIParent._name = "UIParent"
Minimap = nil
function InCombatLockdown() return false end
function GetTime() return 100 end
function geterrorhandler() return function(e) __errors[#__errors + 1] = tostring(e) end end
function print(...) local t = {} for i = 1, select("#", ...) do t[#t + 1] = tostring((select(i, ...))) end __printed[#__printed + 1] = table.concat(t, " ") end
__tickers = {}
C_Timer = { After = function(_, fn) __timers[#__timers + 1] = fn end, NewTicker = function(_, fn)
    local t = { fn = fn, Cancel = function(self) self.cancelled = true end }
    __tickers[#__tickers + 1] = t
    return t
end }
function wipe(t) for k in pairs(t) do t[k] = nil end return t end
function tinsert(t, v) table.insert(t, v) end
function strtrim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end
function GetPhysicalScreenSize() return 2560, 1440 end
function GetScreenWidth() return 2560 end
function GetScreenHeight() return 1440 end
PixelUtil = { GetPixelToUIUnitFactor = function() return 768 / 1440 end }
function issecretvalue() return false end
function CopyTable(t) local c = {} for k, v in pairs(t) do c[k] = type(v) == "table" and CopyTable(v) or v end return c end
SlashCmdList = {}
Enum = {}
function InterfaceOptions_AddCategory() end
function GetCVar() return nil end
function IsLoggedIn() return false end
function UnitClass() return "Shaman", "SHAMAN", 7 end
function UnitName() return "Stu" end
function UnitExists() return false end
function RegisterUnitWatch() end
function UnitGUID() return "Player-1" end
time = os.time
function GetLocale() return "enUS" end
function GetAddOnMetadata() return "1.0.0" end
C_AddOns = { GetAddOnMetadata = function() return "1.0.0" end, IsAddOnLoaded = function() return false end }

function Fire(event, ...)
    local list = {}
    for i, f in ipairs(__evFrames) do list[i] = f end
    for _, f in ipairs(list) do
        if f._events[event] and f._scripts.OnEvent then
            local ok, err = pcall(f._scripts.OnEvent, f, event, ...)
            if not ok then __errors[#__errors + 1] = tostring(err) end
        end
    end
end

FS = {}
function __load(path, src)
    local fn, err = loadstring(src, "@" .. path)
    if not fn then error(err, 0) end
    return fn("forever-stuwave", FS)
end

-- assertions
function yes(v, msg) if not v then error(msg or "expected true", 2) end end
function no(v, msg) if v then error(msg or "expected false", 2) end end
function eq(a, b, msg) if a ~= b then error((msg or "") .. " expected " .. tostring(b) .. " got " .. tostring(a), 2) end end

-- The real .toc, in order, the way the client runs it: files, then the saved variables, then ADDON_LOADED and login.
-- opts.off = module keys the saved store holds as false; opts.watch = Blizzard frames to record every non-read call on.
function Boot(opts)
    opts = opts or {}
    for _, name in ipairs(opts.watch or {}) do Watch(name) end
    if opts.pre then opts.pre() end
    __phase = "load"
    for _, rel in ipairs(__toc) do
        local ok, err = pcall(__load, rel, __read(rel))
        if not ok then __loadFailed[rel] = tostring(err) end
    end
    local modules = {}
    for _, key in ipairs(opts.off or {}) do modules[key] = false end
    ForeverSTUwaveDB = { modules = modules }
    for k, v in pairs(opts.db or {}) do ForeverSTUwaveDB[k] = v end
    __phase = "run"
    Fire("ADDON_LOADED", "forever-stuwave")
    IsLoggedIn = function() return true end
    Fire("PLAYER_LOGIN")
    Fire("PLAYER_ENTERING_WORLD", true, false)
    local timers = __timers
    __timers = {}
    for _, fn in ipairs(timers) do pcall(fn) end
    if not opts.noRegen then Fire("PLAYER_REGEN_ENABLED") end
end

-- Child frames of a watched Blizzard frame ({ Child = { GrandChild = true } }): each is a stub that records its own touches
-- under "Parent.Child", and TouchesOn("Parent") reports them with the parent's own.
local function attach(parent, label, tree)
    for child, sub in pairs(tree) do
        local stub = Sponge(label .. "." .. child, true)
        rawset(parent, child, stub)
        if type(sub) == "table" then attach(stub, label .. "." .. child, sub) end
    end
end
function WatchTree(name, tree)
    attach(_G[name] or Watch(name), name, tree)
end

-- A Blizzard panel the way Theme.SkinPanel meets it: the art children a stripped panel is searched for are absent (false), so
-- the skin finds nothing to hide; `children` adds real (watched) child frames.
local CHROME_KEYS = { "NineSlice", "Bg", "BG", "Background", "TitleBg", "TitleContainer", "TopTileStreaks", "TopBorder",
    "BottomBorder", "LeftBorder", "RightBorder", "PortraitContainer", "PortraitFrame", "portrait", "PortraitOverlay",
    "Inset", "InsetFrame", "ScrollFrameInset", "ListInset", "CloseButton", "Close", "TitleText", "TitleBar" }
function WatchPanel(name, children)
    local f = _G[name] or Watch(name)
    for _, key in ipairs(CHROME_KEYS) do rawset(f, key, false) end
    if children then attach(f, name, children) end
    return f
end

-- every touch recorded on a watched Blizzard frame (and its watched children), as one string ("" when it was left alone);
-- `file` keeps the touches made by code of that file (a frame several modules hook, like EditModeManagerFrame)
function TouchesOn(label, file)
    local list = {}
    for i, t in ipairs(__touched) do
        if (t:find("^" .. label .. "[:.]") or t:find(label .. ":hooksecurefunc", 1, true)) and (file == nil or __touchedBy[i][file]) then
            list[#list + 1] = t
        end
    end
    return table.concat(list, ", ")
end

-- frames this file's code created after the files finished loading (at ADDON_LOADED, login or later); `except` names a
-- file (or a list of files) whose calls into this one do not count (another module using this module's API)
function BuiltBy(file, except)
    local skip = type(except) == "table" and except or { except }
    local n = 0
    for _, m in ipairs(__made) do
        if m.phase == "run" and m.files[file] then
            local excused = false
            for _, other in ipairs(skip) do
                if m.files[other] then excused = true end
            end
            if not excused then n = n + 1 end
        end
    end
    return n
end

function MadeNamed(name)
    for _, m in ipairs(__made) do if m.name == name then return true end end
    return false
end

-- errors the client's handler heard from this file (its chunk name is the .toc path)
function ErrorsFrom(file)
    local list = {}
    for _, e in ipairs(__errors) do
        if e:find(file, 1, true) then list[#list + 1] = e end
    end
    return table.concat(list, " | ")
end

"""

GATE_CHECKS = r"""
local T = {}
local TOCPATH = "forever-stuwave"

-- the whole load must not have thrown inside the files this lane gates
local function loaded(file)
    eq(__loadFailed[file], nil, file .. " loads")
    eq(ErrorsFrom(file), "", file .. " raised no error")
end

local CAST_FILE = "Modules/CastBars/CastBars.lua"
local CAST_BLIZZARD = { "PlayerCastingBarFrame", "TargetFrameSpellBar" }

function T.cast_bars_off_builds_none_of_its_frames_and_leaves_the_stock_bars_alone()
    Boot({ off = { "m.cast" }, watch = CAST_BLIZZARD })
    loaded(CAST_FILE)
    eq(FS.ModuleSwitch.On("m.cast"), false)
    eq(FS.ModuleSwitch.Built("m.cast"), false, "nothing was built")
    eq(BuiltBy(CAST_FILE, "Modules/CombatHud/GunsightTape.lua"), 0, "no frame made after the files loaded")
    no(MadeNamed("ForeverSTUwavePlayerCastBar"), "no player bar")
    no(MadeNamed("ForeverSTUwaveTargetCastBar"), "no target bar")
    eq(FS.playerCastBar, nil)
    eq(FS.targetCastBar, nil)
    for _, name in ipairs(CAST_BLIZZARD) do eq(TouchesOn(name), "", name .. " untouched") end
end

function T.cast_bars_off_keeps_the_api_so_a_reader_can_still_call_it()
    Boot({ off = { "m.cast" }, watch = CAST_BLIZZARD })
    local C = FS.CastBars
    eq(type(C), "table", "FS.CastBars stays defined")
    eq(C.SetIdleHint("player", "x"), false, "no bar to hint")
    eq(C.SetRestAlpha(0.5), true)
    C.SetIdleVisible(true)
    eq(type(C.IsStackActive()), "boolean")
    eq(FS.playerCastBar == nil and FS.targetCastBar == nil, true)
    loaded(CAST_FILE)
end

function T.cast_bars_off_still_lets_the_gunsight_tapes_take_the_cast_state_machine()
    Boot({ off = { "m.cast" }, watch = CAST_BLIZZARD })
    eq(FS.CastBars.IsStackActive(), false, "the tapes hold the view")
    eq(ErrorsFrom("Modules/CombatHud/GunsightTape.lua"), "")
    for _, name in ipairs(CAST_BLIZZARD) do eq(TouchesOn(name), "", name .. " untouched") end
end

function T.cast_bars_on_builds_both_bars_and_dims_the_stock_ones_as_before()
    Boot({ watch = CAST_BLIZZARD })
    loaded(CAST_FILE)
    eq(FS.ModuleSwitch.Built("m.cast"), true)
    yes(MadeNamed("ForeverSTUwavePlayerCastBar"), "player bar")
    yes(MadeNamed("ForeverSTUwaveTargetCastBar"), "target bar")
    yes(FS.playerCastBar and FS.targetCastBar, "exported")
    for _, name in ipairs(CAST_BLIZZARD) do yes(TouchesOn(name) ~= "", name .. " dimmed") end
end

local AURAS_FILE = "Modules/Auras/Buffs.lua"
local AURAS_BLIZZARD = { "BuffFrame", "DebuffFrame", "TemporaryEnchantFrame" }

function T.buffs_off_builds_none_of_its_frames_and_leaves_the_stock_frames_alone()
    Boot({ off = { "m.auras" }, watch = AURAS_BLIZZARD })
    loaded(AURAS_FILE)
    eq(FS.ModuleSwitch.Built("m.auras"), false)
    eq(BuiltBy(AURAS_FILE), 0, "no frame made after the files loaded")
    no(MadeNamed("ForeverSTUwaveBuffsContainer"))
    no(MadeNamed("ForeverSTUwaveDebuffsContainer"))
    eq(FS.buffsContainer, nil)
    eq(FS.debuffsContainer, nil)
    for _, name in ipairs(AURAS_BLIZZARD) do eq(TouchesOn(name), "", name .. " untouched") end
end

function T.buffs_off_keeps_the_snapshot_api_and_says_it_is_frozen_so_a_reader_never_sees_a_missing_buff()
    Boot({ off = { "m.auras" }, watch = AURAS_BLIZZARD })
    local A = FS.PlayerAuras
    eq(type(A), "table", "FS.PlayerAuras stays defined")
    local snap = A.Get()
    eq(type(snap), "table"); eq(#snap.buffs, 0); eq(#snap.debuffs, 0)
    eq(A.IsFrozen(), true, "never refreshed, so a reader must treat it as unknown")
    eq(A.IsEngineDrawn(), false)
    loaded(AURAS_FILE)
end

function T.buffs_on_builds_both_containers_and_dims_the_stock_frames_as_before()
    Boot({ watch = AURAS_BLIZZARD })
    loaded(AURAS_FILE)
    eq(FS.ModuleSwitch.Built("m.auras"), true)
    yes(MadeNamed("ForeverSTUwaveBuffsContainer"))
    yes(MadeNamed("ForeverSTUwaveDebuffsContainer"))
    yes(FS.buffsContainer and FS.debuffsContainer)
    for _, name in ipairs({ "BuffFrame", "DebuffFrame" }) do yes(TouchesOn(name) ~= "", name .. " dimmed") end
    eq(FS.PlayerAuras.IsFrozen(), false, "a built module is as frozen as the client says (readable here)")
end

function T.the_shaman_shield_tile_shows_unknown_not_missing_while_buffs_are_off()
    Boot({ off = { "m.auras" }, watch = AURAS_BLIZZARD })
    yes(type(FS.ShamanBuffs) == "table" and type(FS.ShamanBuffs.Update) == "function", "the reader is loaded")
    local view = FS.ShamanBuffs.Update(200)
    yes(view and view.shield, "a view")
    eq(view.shield.mode, "hollow", "a hollow ? while the snapshot is not kept")
    eq(view.shield.text, "?")
end

function T.the_shaman_shield_tile_still_says_missing_while_buffs_are_on()
    Boot({})
    local view = FS.ShamanBuffs.Update(200)
    eq(view.shield.mode, "warn", "unchanged with the module on")
end

local MINI_FILE = "Modules/Minimap/Minimap.lua"
local BANNER_FILE = "Modules/Minimap/InstanceBanner.lua"
local MINI_BLIZZARD = { "Minimap", "MinimapCluster", "MinimapBackdrop", "GameTimeFrame", "TimeManagerClockButton",
    "ExpansionLandingPageMinimapButton", "EditModeManagerFrame", "MinimapInstanceDifficulty" }
local function miniWorld(off)
    Boot({ off = off, watch = MINI_BLIZZARD, pre = function()
        rawset(MinimapCluster, "InstanceDifficulty", MinimapInstanceDifficulty)
        rawset(MinimapInstanceDifficulty, "ContentModes", {})
        WatchTree("MinimapCluster", { MinimapContainer = true, Tracking = true, BorderTop = true, DielFrame = true,
            IndicatorFrame = { MailFrame = true } })
    end })
    -- what the client does later: a rescale pass, a display change, the timers the build armed, the end of a fight
    Fire("UI_SCALE_CHANGED"); Fire("DISPLAY_SIZE_CHANGED"); Fire("EDIT_MODE_LAYOUTS_UPDATED"); Fire("PLAYER_REGEN_ENABLED")
    local timers = __timers
    __timers = {}
    for _, fn in ipairs(timers) do pcall(fn) end
end

function T.minimap_off_builds_nothing_and_leaves_every_blizzard_minimap_frame_alone()
    miniWorld({ "m.mini" })
    loaded(MINI_FILE); loaded(BANNER_FILE)
    eq(FS.ModuleSwitch.Built("m.mini"), false)
    eq(BuiltBy(MINI_FILE), 0, "no frame made after the files loaded")
    eq(BuiltBy(BANNER_FILE), 0, "no banner plate")
    eq(_G.GetMinimapShape, nil, "the round map keeps its round answer")
    for _, name in ipairs(MINI_BLIZZARD) do
        eq(TouchesOn(name, MINI_FILE), "", name .. " untouched by the map")
        eq(TouchesOn(name, BANNER_FILE), "", name .. " untouched by the banner")
    end
    eq(Minimap.fsBezel, nil)
    eq(Minimap.fsPlaced, nil)
end

function T.minimap_off_keeps_its_settings_and_coords_tables()
    miniWorld({ "m.mini" })
    local S = FS.MinimapSettings
    eq(type(S), "table")
    eq(S.Width(), S.w.default); eq(S.Height(), S.h.default); eq(S.Scale(), 1)
    eq(type(FS.MinimapCoords), "table")
    eq(FS.MinimapCoords.KEY, "minimap.coords")
    FS.Config.Set("minimap.scale", 150)
    FS.Config.Set("minimap.coords", false)
    eq(TouchesOn("Minimap"), "", "a changed setting does not reach the stock map")
    eq(TouchesOn("MinimapCluster"), "")
end

function T.minimap_on_builds_the_body_defines_the_shape_and_marks_itself_built()
    miniWorld({})
    loaded(MINI_FILE); loaded(BANNER_FILE)
    eq(FS.ModuleSwitch.Built("m.mini"), true)
    eq(type(_G.GetMinimapShape), "function")
    eq(_G.GetMinimapShape(), "SQUARE")
    yes(Minimap.fsPlaced, "the map was seated")
    yes(TouchesOn("Minimap") ~= "", "the stock map was reshaped")
    yes(TouchesOn("MinimapInstanceDifficulty") ~= "", "the banner was skinned")
end

local STOCK_FILE = "Modules/Minimap/StockButton.lua"
local STOCK_NAME = "ForeverSTUwaveMinimapButton"
local STOCK_KEY = "minimap.buttonAngle"
-- The stock minimap with one more addon's button on it (a watched stub: every call that is not a read is recorded), a LibStub
-- that records what it is asked for, and a config window whose Toggle counts. `extra` runs in `pre` after those.
local libAsked, toggles
local function stockWorld(off, opts)
    opts = opts or {}
    libAsked, toggles = {}, 0
    Boot({ off = off, noRegen = opts.noRegen, watch = { "Minimap", "MinimapCluster", "MinimapBackdrop", "GameTimeFrame",
        "TimeManagerClockButton", "ExpansionLandingPageMinimapButton", "EditModeManagerFrame", "MinimapInstanceDifficulty",
        "LibDBIcon10_SomeAddon", "SomeOtherAddonMinimapButton" }, pre = function()
        rawset(MinimapCluster, "InstanceDifficulty", MinimapInstanceDifficulty)
        rawset(MinimapInstanceDifficulty, "ContentModes", {})
        WatchTree("MinimapCluster", { MinimapContainer = true, Tracking = true, BorderTop = true, DielFrame = true,
            IndicatorFrame = { MailFrame = true } })
        LibStub = function(name) libAsked[#libAsked + 1] = tostring(name) end
        rawset(Minimap, "GetCenter", function() return 1000, 700 end)
        if opts.combat then InCombatLockdown = function() return true end end
    end })
    FS.ConfigWindow = { Toggle = function() toggles = toggles + 1 end }
    Fire("UI_SCALE_CHANGED"); Fire("DISPLAY_SIZE_CHANGED"); Fire("EDIT_MODE_LAYOUTS_UPDATED")
    local timers = __timers
    __timers = {}
    for _, fn in ipairs(timers) do pcall(fn) end
end
local function stockButton()
    local button = _G[STOCK_NAME]
    yes(button, "the STU button was made")
    return button
end
local function centreOf(button)
    local p = button._points[#button._points]
    eq(p[1], "CENTER"); eq(p[3], "CENTER")
    return p[2], p[4], p[5]
end

function T.minimap_off_puts_the_stu_button_on_the_stock_map_and_moves_nothing_of_blizzards()
    stockWorld({ "m.mini" })
    loaded(STOCK_FILE); loaded(MINI_FILE)
    eq(FS.ModuleSwitch.Built("m.mini"), false)
    eq(BuiltBy(STOCK_FILE), 1, "one frame: the button")
    local button = stockButton()
    eq(button._parent, Minimap, "a child of the stock map, like an addon's own button")
    eq(button._kind, "Button")
    local rel, x, y = centreOf(button)
    eq(rel, Minimap, "seated on the stock map's centre")
    local rad = math.rad(135)
    yes(math.abs(x - math.cos(rad) * 130) < 1e-6 and math.abs(y - math.sin(rad) * 131) < 1e-6, "on the rim, 5 outside the edge: " .. x .. ", " .. y)
    for _, name in ipairs({ "Minimap", "MinimapCluster", "MinimapBackdrop", "GameTimeFrame", "TimeManagerClockButton",
            "ExpansionLandingPageMinimapButton", "EditModeManagerFrame", "MinimapInstanceDifficulty" }) do
        eq(TouchesOn(name, STOCK_FILE), "", name .. " is only read by the button")
    end
    eq(ErrorsFrom(STOCK_FILE), "")
end

function T.minimap_off_leaves_the_other_addons_buttons_where_their_addons_put_them()
    stockWorld({ "m.mini" })
    eq(Minimap.fsTray, nil, "no addon tray")
    eq(Minimap.fsTrayToggle, nil)
    no(MadeNamed("ForeverSTUwaveMinimapTrayToggle"), "no tray toggle")
    no(MadeNamed("ForeverSTUwaveMinimapSTUKey"), "no key row key")
    eq(TouchesOn("LibDBIcon10_SomeAddon"), "", "a library button is never reparented, hidden, hooked or re-anchored")
    eq(TouchesOn("SomeOtherAddonMinimapButton"), "", "nor a stray *MinimapButton* frame")
    for _, asked in ipairs(libAsked) do no(asked:find("LibDBIcon", 1, true), "nobody asks for LibDBIcon: " .. asked) end
end

function T.minimap_on_builds_no_stock_button_and_keeps_the_tray_and_the_key_row()
    stockWorld({})
    loaded(STOCK_FILE)
    no(MadeNamed(STOCK_NAME), "the key row has the STU key: no second button on the rim")
    eq(BuiltBy(STOCK_FILE), 0)
    eq(_G[STOCK_NAME], nil)
    yes(Minimap.fsTray, "the addon tray is built")
    yes(MadeNamed("ForeverSTUwaveMinimapSTUKey"), "and the STU key")
    eq(TouchesOn("Minimap", STOCK_FILE), "")
end

function T.the_stu_button_is_built_even_when_the_login_is_in_combat()
    stockWorld({ "m.mini" }, { combat = true, noRegen = true })
    yes(_G[STOCK_NAME], "a plain frame of ours: no secure frame is touched, so a fight does not hold it back")
    eq(ErrorsFrom(STOCK_FILE), "")
end

function T.a_click_on_the_stock_map_button_opens_the_config_window()
    stockWorld({ "m.mini" })
    local button = stockButton()
    button._scripts.OnClick(button, "LeftButton")
    eq(toggles, 1, "the action of the STU key")
    eq(ErrorsFrom(STOCK_FILE), "")
end

function T.a_drag_saves_the_angle_in_the_profile_and_a_profile_switch_moves_the_button()
    stockWorld({ "m.mini" })
    local C = FS.Config
    local button = stockButton()
    eq(C.Get(STOCK_KEY), 135, "the default angle")
    button._scripts.OnDragStart(button)
    yes(button._scripts.OnUpdate, "the drag runs an update")
    GetCursorPosition = function() return 1000, 400 end   -- straight below the map's centre (1000, 700)
    IsMouseButtonDown = function() return true end
    button._scripts.OnUpdate(button, 0.016)
    local _, x, y = centreOf(button)
    yes(math.abs(x) < 1e-6 and math.abs(y + 131) < 1e-6, "the button follows the cursor round the rim: " .. x .. ", " .. y)
    eq(C.IsStored(STOCK_KEY), false, "nothing is saved while the button is held")
    button._scripts.OnDragStop(button)
    eq(C.Get(STOCK_KEY), 270, "the release saves the angle")
    eq(C.IsStored(STOCK_KEY), true)
    eq(ForeverSTUwaveDB.profiles[C.ActiveProfile()].settings[STOCK_KEY], 270, "in the profile in use")
    -- another profile has its own angle; coming back finds the saved one
    yes(C.NewProfile("Alt")); yes(C.SetActiveProfile("Alt"))
    local _, ax, ay = centreOf(button)
    local rad = math.rad(135)
    yes(math.abs(ax - math.cos(rad) * 130) < 1e-6 and math.abs(ay - math.sin(rad) * 131) < 1e-6, "Alt starts at the default angle")
    yes(C.SetActiveProfile("Default"))
    local _, bx, by = centreOf(button)
    yes(math.abs(bx) < 1e-6 and math.abs(by + 131) < 1e-6, "Default is where it was dropped")
    eq(ErrorsFrom(STOCK_FILE), "")
end

function T.the_stock_map_button_follows_a_scale_change_without_rebuilding()
    stockWorld({ "m.mini" })
    local button = stockButton()
    local made = BuiltBy(STOCK_FILE)
    Fire("UI_SCALE_CHANGED"); Fire("DISPLAY_SIZE_CHANGED")
    local timers = __timers
    __timers = {}
    for _, fn in ipairs(timers) do pcall(fn) end
    eq(BuiltBy(STOCK_FILE), made, "no second button")
    eq(_G[STOCK_NAME], button)
    -- a map of another size (Edit Mode, a scale change): the button is put on the new rim
    rawset(Minimap, "GetWidth", function() return 300 end); rawset(Minimap, "GetHeight", function() return 300 end)
    Fire("EDIT_MODE_LAYOUTS_UPDATED")
    local _, x, y = centreOf(button)
    local rad = math.rad(135)
    yes(math.abs(x - math.cos(rad) * 155) < 1e-6 and math.abs(y - math.sin(rad) * 155) < 1e-6, "on the new rim: " .. x .. ", " .. y)
    eq(ErrorsFrom(STOCK_FILE), "")
end

local TRACK_FILES = { "Modules/Tracker/Tracker.lua", "Modules/Tracker/TrackerSeat.lua", "Modules/Tracker/QuestTimer.lua",
    "Modules/ActionBars/ConsoleKeys.lua" }
local TRACK_BLIZZARD = { "ObjectiveTrackerFrame", "QuestTimerFrame", "RightManagedFrameContainer",
    "ObjectiveTrackerHeaderFont", "ObjectiveTrackerLineFont", "QuestObjectiveTracker", "CampaignQuestObjectiveTracker",
    "ScenarioObjectiveTracker", "ProfessionsRecipeTracker" }
local editModeSaves
local function trackWorld(off, extraWatch, boot)
    local watch = {}
    for _, n in ipairs(TRACK_BLIZZARD) do watch[#watch + 1] = n end
    for _, n in ipairs(extraWatch or {}) do watch[#watch + 1] = n end
    editModeSaves = 0
    boot = boot or {}
    Boot({ off = off, watch = watch, noRegen = boot.noRegen, pre = function()
        WatchPanel("QuestTimerFrame")
        if boot.combat then InCombatLockdown = function() return true end end
        WatchTree("ObjectiveTrackerFrame", { Header = { MinimizeButton = true, Background = true, Text = true }, NineSlice = true })
        for _, module in ipairs({ "QuestObjectiveTracker", "CampaignQuestObjectiveTracker", "ScenarioObjectiveTracker", "ProfessionsRecipeTracker" }) do
            WatchTree(module, { Header = { Background = true, Text = true, MinimizeButton = true } })
        end
        Enum.EditModeSystem = { ObjectiveTracker = 7 }
        Enum.EditModeLayoutType = { Preset = 0, Account = 1 }
        local system = { system = 7, isInDefaultPosition = true, anchorInfo = { point = "TOPRIGHT", relativeTo = "UIParent", relativePoint = "TOPRIGHT", offsetX = 0, offsetY = -200 } }
        local layout = { layoutType = 1, layoutName = "Mine", systems = { system } }
        C_EditMode = {
            GetLayouts = function() return { layouts = { layout }, activeLayout = 1 } end,
            SaveLayouts = function() editModeSaves = editModeSaves + 1 end,
            SetActiveLayout = function() end,
        }
        EditModePresetLayoutManager = { GetCopyOfPresetLayouts = function() return {} end }
        C_QuestLog = {
            GetNumQuestLogEntries = function() return 1 end,
            GetInfo = function() return { questID = 77, title = "Hurry", isHeader = false } end,
            GetTimeAllowed = function() return 600, 30 end,
        }
    end })
    Fire("QUEST_LOG_UPDATE"); Fire("UPDATE_QUEST_TIMERS"); if not boot.noRegen then Fire("PLAYER_REGEN_ENABLED") end; Fire("UI_SCALE_CHANGED")
    local timers = __timers
    __timers = {}
    for _, fn in ipairs(timers) do pcall(fn) end
end

function T.quest_tracker_off_builds_nothing_hooks_nothing_and_writes_no_edit_mode_layout()
    trackWorld({ "m.track" })
    for _, f in ipairs(TRACK_FILES) do loaded(f) end
    eq(FS.ModuleSwitch.Built("m.track"), false)
    eq(BuiltBy("Modules/Tracker/Tracker.lua"), 0, "no panel frame")
    eq(BuiltBy("Modules/Tracker/QuestTimer.lua"), 0, "no timer drawer, no event frame")
    no(MadeNamed("ForeverSTUwaveQuestTimer"))
    for _, name in ipairs(TRACK_BLIZZARD) do
        for _, f in ipairs(TRACK_FILES) do eq(TouchesOn(name, f), "", name .. " untouched by " .. f) end
    end
    eq(FS.Tracker.Panel(), nil)
    FS.Tracker.Refresh()
    eq(FS.TrackerSeat.Ready(), false, "no seat to report, so the layout editor shows no handle")
    eq(FS.TrackerSeat.Rect(), nil)
    local ok, why = FS.TrackerSeat.Move(10, -10)
    eq(ok, false); yes(why:find("off", 1, true), why)
    ok = FS.TrackerSeat.Reset()
    eq(ok, false)
    eq(editModeSaves, 0, "nothing saved into the Edit Mode layout")
end

function T.quest_tracker_off_keeps_its_api_and_settings_defined()
    trackWorld({ "m.track" })
    eq(type(FS.Tracker.SIZE), "table"); eq(type(FS.Tracker.SIZE_LOCKED), "string")
    eq(FS.Tracker.SIZE.scale.key, "tracker.scale")
    eq(type(FS.QuestTimer.Digits), "function")
    eq(FS.QuestTimer.Read(100) ~= nil, true)
    FS.Config.Set("tracker.scale", 150); FS.Config.Set("tracker.alpha", 50); FS.Config.Set("questTimer.shown", false)
    for _, name in ipairs(TRACK_BLIZZARD) do eq(TouchesOn(name), "", name .. " untouched by a changed setting") end
end

function T.quest_tracker_on_builds_the_panel_and_the_seat_writes_the_layout_as_before()
    trackWorld({})
    for _, f in ipairs(TRACK_FILES) do loaded(f) end
    eq(FS.ModuleSwitch.Built("m.track"), true)
    yes(FS.Tracker.Panel(), "the panel exists")
    yes(TouchesOn("ObjectiveTrackerFrame", "Modules/Tracker/Tracker.lua") ~= "", "the stock tracker is skinned")
    eq(FS.TrackerSeat.Ready(), true)
    eq(FS.TrackerSeat.Move(10, -10), true)
    eq(editModeSaves, 1)
end

function T.the_console_quests_key_does_not_hook_the_stock_tracker_while_the_quest_tracker_is_off()
    trackWorld({ "m.track" })
    eq(TouchesOn("ObjectiveTrackerFrame", "Modules/ActionBars/ConsoleKeys.lua"), "")
    trackWorld({})
    -- on: the key follows a collapse made some other way (a post-hook on SetCollapsed)
    yes(TouchesOn("ObjectiveTrackerFrame", "Modules/ActionBars/ConsoleKeys.lua"):find("SetCollapsed", 1, true), "hooked when on")
end

local function timerDrawer()
    local drawer = _G.ForeverSTUwaveQuestTimer
    yes(drawer, "the timer drawer was built")
    return drawer
end

function T.the_quest_timer_hangs_from_the_minimap_key_row_while_the_minimap_is_ours()
    trackWorld({}, { "Minimap" })
    local d = timerDrawer()
    eq(d._parent, Minimap.fsBezel, "a child of the key row, so it scales with the map")
    eq(d._points[1][2], Minimap.fsBezel)
    eq(d._points[1][3], "BOTTOMLEFT")
end

function T.the_quest_timer_falls_back_to_the_stock_minimap_while_the_minimap_module_is_off()
    trackWorld({ "m.mini" }, { "Minimap" })
    loaded("Modules/Tracker/QuestTimer.lua")
    local d = timerDrawer()
    eq(Minimap.fsBezel, nil)
    eq(d._parent, UIParent)
    eq(#d._points, 1)
    eq(d._points[1][1], "TOPRIGHT"); eq(d._points[1][2], Minimap); eq(d._points[1][3], "BOTTOMRIGHT")
    eq(TouchesOn("Minimap", "Modules/Tracker/QuestTimer.lua"), "", "anchored to, never written to")
end

function T.the_quest_timer_waits_for_a_minimap_that_is_ours_but_not_built_yet()
    -- logged in during a fight: the minimap's build waits for the end of it, and the timer must not seat under the stock map
    trackWorld({}, { "Minimap" }, { combat = true, noRegen = true })
    eq(Minimap.fsBezel, nil, "the map is not built yet")
    no(MadeNamed("ForeverSTUwaveQuestTimer"), "no drawer under the stock map while ours is coming")
    InCombatLockdown = function() return false end
    Fire("PLAYER_REGEN_ENABLED")
    yes(Minimap.fsBezel, "built at the end of the fight")
    FS.QuestTimer.Refresh()
    local d = timerDrawer()
    eq(d._parent, Minimap.fsBezel)
end

function T.the_quest_timer_lays_out_again_on_a_new_grid_when_the_minimap_scale_changes()
    trackWorld({}, { "Minimap" })
    local d = timerDrawer()
    local before = FS.QuestTimer.Pixels()
    yes(#__tickers > 0, "a paint ticker runs while a timer shows")
    rawset(d, "GetEffectiveScale", function() return 1.5 end)   -- the map's Scale is now 150%: the drawer inherits it
    for _, t in ipairs(__tickers) do if not t.cancelled then t.fn() end end
    local after = FS.QuestTimer.Pixels()
    eq(after.scale, 1.5)
    yes(math.abs(after.k / before.k - 1.5) < 0.001, "a design px is 1.5 times as many physical pixels: " .. after.k .. " vs " .. before.k)
    yes(after.n >= before.n)
end

local BAGS_FILES = { "Modules/Bags/Bags.lua", "Modules/Bags/BagBar.lua" }
local BAGS_BLIZZARD = { "MicroButtonAndBagsBar", "BagsBar", "MainMenuBarBackpackButton", "CharacterBag0Slot", "CharacterBag1Slot",
    "KeyRingButton", "BagBarExpandToggle", "ContainerFrame1", "ContainerFrameCombinedBags", "BankFrame" }
local bagCallbacks
local function bagsWorld(off)
    bagCallbacks = 0
    Boot({ off = off, watch = BAGS_BLIZZARD, pre = function()
        WatchPanel("ContainerFrame1"); WatchPanel("ContainerFrameCombinedBags"); WatchPanel("BankFrame")
        EventRegistry = { RegisterCallback = function() bagCallbacks = bagCallbacks + 1 end }
    end })
    Fire("BAG_UPDATE"); Fire("BAG_UPDATE_DELAYED"); Fire("GAME_PAD_ACTIVE_CHANGED"); Fire("PLAYER_REGEN_ENABLED"); Fire("PLAYER_MONEY")
    Fire("UI_SCALE_CHANGED")
end

function T.bags_off_builds_no_bar_hooks_no_bag_frame_and_dims_nothing()
    bagsWorld({ "m.bags" })
    for _, f in ipairs(BAGS_FILES) do loaded(f) end
    eq(FS.ModuleSwitch.Built("m.bags"), false)
    eq(BuiltBy("Modules/Bags/Bags.lua"), 0)
    eq(BuiltBy("Modules/Bags/BagBar.lua"), 0, "no bar, no secure slot buttons")
    no(MadeNamed("ForeverSTUwaveBagBar"))
    eq(bagCallbacks, 0, "no container open or close callback")
    for _, name in ipairs(BAGS_BLIZZARD) do
        for _, f in ipairs(BAGS_FILES) do eq(TouchesOn(name, f), "", name .. " untouched by " .. f) end
    end
end

function T.bags_off_keeps_its_tables_defined_and_inert()
    bagsWorld({ "m.bags" })
    eq(type(FS.BagBar), "table"); eq(FS.BagBar.bar, nil); eq(#FS.BagBar.slots, 0)
    FS.BagBar.Refresh()
    FS.BagBar.HideBlizzardBar()
    eq(type(FS.BagHighlight), "table")
    FS.BagHighlight.Set(1); FS.BagHighlight.Clear()
    eq(type(FS.BagsWindow), "table")
    -- (the bank window is also a Window skins frame, so only the bag files' own touches are counted)
    for _, name in ipairs(BAGS_BLIZZARD) do
        for _, f in ipairs(BAGS_FILES) do eq(TouchesOn(name, f), "", name .. " untouched by " .. f) end
    end
end

function T.bags_on_builds_the_bar_dims_the_stock_bag_bar_and_skins_the_bag_frames_as_before()
    bagsWorld({})
    for _, f in ipairs(BAGS_FILES) do loaded(f) end
    eq(FS.ModuleSwitch.Built("m.bags"), true)
    yes(MadeNamed("ForeverSTUwaveBagBar"))
    yes(FS.BagBar.bar and #FS.BagBar.slots > 0)
    yes(bagCallbacks > 0, "the open and close callbacks are installed")
    yes(TouchesOn("MicroButtonAndBagsBar", "Modules/Bags/BagBar.lua") ~= "", "the stock bag bar is dimmed")
    yes(TouchesOn("ContainerFrame1", "Modules/Bags/Bags.lua") ~= "", "the bag frames are skinned")
end

local SKINS_BLIZZARD = { "CharacterFrame", "InspectFrame", "MailFrame", "PlayerSpellsFrame", "QuestFrame", "GossipFrame",
    "MerchantFrame", "StaticPopup1", "GameTooltip", "LossOfControlFrame", "ChatAlertFrame", "ZoneTextFrame", "ErrorsFrame",
    "ShardTransferImminentFrame", "DamageMeter", "HelpTip", "WorldMapFrame", "AddonList", "FriendsFrame", "TokenFrame",
    "DurabilityFrame" }
local function skinsWorld(off)
    Boot({ off = off, watch = SKINS_BLIZZARD, pre = function()
        for _, name in ipairs({ "CharacterFrame", "InspectFrame", "MailFrame", "PlayerSpellsFrame", "QuestFrame", "GossipFrame",
            "MerchantFrame", "StaticPopup1", "WorldMapFrame", "AddonList", "FriendsFrame", "TokenFrame" }) do
            WatchPanel(name)
        end
        rawset(_G.GossipFrame, "GreetingPanel", false)   -- the game builds this child later; the skin tests it before use
        function GameTooltip_SetDefaultAnchor() end
        function PaperDollFrame_UpdateStats() end
        function EquipmentFlyout_Show() end
        function GetProfessions() return 1 end
        function GetProfessionInfo() return "Mining", "icon", 10, 75 end
    end })
    Fire("PLAYER_ENTERING_WORLD", false, false); Fire("PLAYER_REGEN_ENABLED"); Fire("MAIL_SHOW"); Fire("INSPECT_READY")
    Fire("UI_SCALE_CHANGED"); Fire("SKILL_LINES_CHANGED")
    for _, e in ipairs({ "Blizzard_PlayerSpells", "Blizzard_InspectUI", "Blizzard_Communities" }) do Fire("ADDON_LOADED", e) end
    local timers = __timers
    __timers = {}
    for _, fn in ipairs(timers) do pcall(fn) end
end

function T.window_skins_off_builds_none_hooks_nothing_and_touches_no_blizzard_window()
    skinsWorld({ "m.skins" })
    eq(FS.ModuleSwitch.Built("m.skins"), false)
    for _, f in ipairs(__skinFiles) do
        loaded(f)
        -- the run loot log is the Loot module's (m.loot, on here), not a window skin: its own case is below
        if f ~= "Modules/Skins/LootRunLog.lua" then eq(BuiltBy(f), 0, f .. " built nothing") end
        eq(TouchesOn("hooksecurefunc", f), "", f .. " hooked nothing")
        for _, name in ipairs(SKINS_BLIZZARD) do eq(TouchesOn(name, f), "", name .. " untouched by " .. f) end
    end
    no(MadeNamed("FSTooltipAnchor"), "no tooltip anchor")
    no(MadeNamed("ForeverSTUwaveProfessions"), "no professions panel")
    no(MadeNamed("ForeverSTUwaveDurability"), "no durability knight")
    eq(SlashCmdList["FSPROF"], nil, "no /fsprof while the panel is off")
end

function T.loot_off_builds_no_run_log()
    skinsWorld({ "m.loot" })
    loaded("Modules/Skins/LootRunLog.lua")
    eq(BuiltBy("Modules/Skins/LootRunLog.lua"), 0, "the run log built nothing")
end

function T.window_skins_off_keeps_the_shared_helpers_defined()
    skinsWorld({ "m.skins" })
    eq(type(FS.PanelSkins.DeferCombat), "function"); eq(type(FS.PanelSkins.WatchAddonLoad), "function")
    eq(type(FS.PanelSkins.WhenSkinsOn), "function"); eq(type(FS.PanelSkins.RegisterInspect), "function")
    eq(type(FS.TooltipAnchor.Repoint), "function"); eq(type(FS.TooltipAnchor.Install), "function")
    eq(type(FS.DamageMeterSkin), "table")
    FS.PanelSkins.DeferCombat(function() end)   -- a runtime call is not refused
    local ran = false
    FS.PanelSkins.WhenSkinsOn(function() ran = true end)
    eq(ran, true, "a call made after ADDON_LOADED runs at once")
    eq(TouchesOn("GameTooltip"), "")
end

function T.window_skins_on_builds_and_skins_the_game_windows_as_before()
    skinsWorld({})
    eq(FS.ModuleSwitch.Built("m.skins"), true)
    -- only the files this gate edits are held to a clean load here: the rest of the skin files are exercised against real
    -- window shapes by their own harnesses, and this world's stand-in windows are only deep enough for the first few
    for _, f in ipairs({ "Modules/Skins/Popups.lua", "Modules/Skins/Character.lua", "Modules/Skins/TooltipAnchor.lua",
        "Modules/Skins/Professions.lua", "Core/PanelSkins.lua" }) do loaded(f) end
    yes(MadeNamed("FSTooltipAnchor"), "the tooltip anchor")
    yes(TouchesOn("StaticPopup1", "Modules/Skins/Popups.lua") ~= "", "the popup is skinned")
    yes(TouchesOn("CharacterFrame", "Modules/Skins/Character.lua") ~= "", "the character window is skinned")
    yes(TouchesOn("hooksecurefunc", "Modules/Skins/TooltipAnchor.lua") ~= "", "the default anchor hook is installed")
    yes(MadeNamed("ForeverSTUwaveProfessions"), "the professions panel")
    eq(type(SlashCmdList["FSPROF"]), "function")
end

function T.window_skins_on_builds_the_durability_knight_and_holds_the_stock_doll()
    skinsWorld({})
    loaded("Modules/Skins/DurabilityKnight.lua")
    yes(MadeNamed("ForeverSTUwaveDurability"), "the durability frame")
    yes(TouchesOn("DurabilityFrame", "Modules/Skins/DurabilityKnight.lua") ~= "", "the stock doll is held")
end

function T.the_layout_editor_gives_the_tooltip_and_professions_no_handle_while_window_skins_are_off()
    skinsWorld({ "m.skins" })
    local LE = FS.LayoutEdit
    if type(LE) == "table" and type(LE.HasHandle) == "function" then
        eq(LE.HasHandle("tooltip"), false); eq(LE.HasHandle("professions"), false)
        eq(LE.HasHandle("durability"), false)
    end
end


-- ---- B5b: action bars (m.ab), addon tabs (m.class), Gunsight HUD (m.gs), pet bar (m.pet) -----------------------------------
--
-- The same tolerant client, with the stand-ins these four modules need to run to the end on: the action button fields, the
-- unit and action APIs. Every row then plays the events the modules answer (a fight, a form change, a pet, a rescale) and the
-- slash commands that act on the stock bars, so an "off" module has to stay silent through all of them, not only at load.

local B5B = {
    ["m.ab"] = {
        files = { "Modules/ActionBars/ActionBars.lua", "Modules/ActionBars/Console.lua", "Modules/ActionBars/ConsoleKeys.lua",
            "Modules/ActionBars/StanceBar.lua", "Modules/ActionBars/MicroBars.lua", "Modules/ActionBars/ClassShoulder.lua" },
        named = { "FSActionBarStack", "FSConsole", "FSConsoleTab", "FSStanceBar" },
        blizzard = { "MainActionBar", "MultiBarBottomLeft", "MultiBarBottomRight", "MultiBarRight", "MultiBarLeft", "MultiBar5",
            "MultiBar6", "MultiBar7", "OverrideActionBar", "MultiCastActionBarFrame", "StanceBar", "MicroMenu", "MicroMenuContainer" },
    },
    ["m.pet"] = {
        files = { "Modules/Pet/PetFrame.lua", "Modules/Pet/PetActionBar.lua", "Modules/Pet/PetCastBar.lua" },
        named = { "FSPetContainer" },
        blizzard = { "PetActionBar" },
    },
    ["m.class"] = {
        files = { "Modules/ActionBars/SealBar.lua", "Modules/ActionBars/ShapeshiftTab.lua", "Modules/ActionBars/CallPetTab.lua",
            "Modules/ActionBars/PortalsTab.lua", "Modules/ActionBars/ConjureTab.lua", "Modules/ActionBars/PoisonsTab.lua",
            "Modules/ActionBars/DemonTab.lua", "Modules/ActionBars/TotemBar.lua", "Modules/ActionBars/TotemDial.lua",
            "Modules/ActionBars/ShamanBuffs.lua", "Modules/ActionBars/BuffTab.lua", "Modules/ActionBars/FiveSecondTab.lua",
            "Modules/ActionBars/ThunderClapTab.lua", "Modules/ActionBars/AmmoTab.lua", "Modules/ActionBars/TotemAlert.lua" },
        named = { "FSShapeshiftTab", "FSCallPetTab", "FSPortalsTab", "FSConjureTab", "FSPoisonsTab", "FSDemonTab", "FSSealBar",
            "FSTotemBar", "FSBuffTab", "FSFiveSecondTab", "FSThunderClapTab", "FSAmmoTab", "FSTotemDialTicker",
            "FSTotemAlertCallout", "FSTotemAlertTicker" },
        blizzard = {},
    },
}
local B5B_HOOKED = { "ActionButtonDown", "ActionButtonUp", "MultiActionButtonDown", "MultiActionButtonUp", "MicroButtonPulse",
    "MicroButtonPulseStop" }
local B5B_EVENTS = {
    { "UI_SCALE_CHANGED" }, { "DISPLAY_SIZE_CHANGED" }, { "UPDATE_BINDINGS" }, { "ACTIONBAR_SLOT_CHANGED", 0 },
    { "ACTIONBAR_PAGE_CHANGED" }, { "UPDATE_BONUS_ACTIONBAR" }, { "UPDATE_SHAPESHIFT_FORM" }, { "UPDATE_SHAPESHIFT_FORMS" },
    { "PET_BAR_UPDATE" }, { "UNIT_PET", "player" }, { "UNIT_AURA", "player" }, { "PLAYER_TOTEM_UPDATE", 1 }, { "SPELLS_CHANGED" },
    { "PLAYER_TARGET_CHANGED" }, { "UNIT_HEALTH", "pet" }, { "UNIT_POWER_UPDATE", "player" }, { "PLAYER_ENTERING_WORLD", false, false },
}
local B5B_SLASH = { { "FSBARS", "blizz" }, { "FSBARS", "fs" }, { "FSTAINT", "stash" }, { "FSCONSOLE", "off" }, { "FSCONSOLE", "on" },
    { "FSPET", "unlock" }, { "FSPET", "reset" }, { "FSPET", "lock" } }

local function b5bStubs()
    date = os.date
    __combat = false
    InCombatLockdown = function() return __combat end
    for name, value in pairs({ UnitXP = 0, UnitXPMax = 100, UnitHealth = 100, UnitHealthMax = 100, UnitPower = 0, UnitPowerMax = 100,
        UnitLevel = 12, GetBindingText = "" }) do
        _G[name] = function() return value end
    end
    UnitPowerType = function() return 0, "MANA" end
    GetBindingKey = function() end
    Watch("Minimap")
    for _, n in ipairs({ "HasAction", "GetActionTexture", "GetActionInfo", "IsUsableAction", "IsActionInRange", "IsCurrentAction",
        "IsAutoRepeatAction", "IsAttackAction", "GetActionCooldown", "GetActionCount", "GetActionText", "IsConsumableAction",
        "IsStackableAction", "IsEquippedAction", "GetActionCharges", "GetActionLossOfControlCooldown", "IsPlayerSpell",
        "IsSpellKnown", "GetSpellInfo", "GetSpellTexture", "GetSpellCooldown", "GetNumShapeshiftForms", "GetShapeshiftForm",
        "GetShapeshiftFormInfo", "GetShapeshiftFormCooldown", "GetActionBarPage", "GetBonusBarOffset", "GetOverrideBarIndex",
        "HasOverrideActionBar", "HasVehicleActionBar", "HasBonusActionBar", "GetPetActionInfo", "GetPetActionCooldown",
        "GetPetActionsUsable", "PetHasActionBar", "UnitAffectingCombat", "GetTotemInfo", "GetItemCount", "GetItemInfo",
        "GetInventoryItemID", "GetInventorySlotInfo" }) do
        if _G[n] == nil then _G[n] = function() end end
    end
    for _, n in ipairs(B5B_HOOKED) do _G[n] = function() end end
    -- the pieces of an action button the stock template brings and the code reads as fields
    local base = CreateFrame
    CreateFrame = function(kind, name, parent, template)
        local f = base(kind, name, parent, template)
        rawset(f, "TextOverlayContainer", false)
        if template and tostring(template):find("ActionButtonTemplate") then
            for _, k in ipairs({ "NormalTexture", "PushedTexture", "HighlightTexture", "CheckedTexture", "QuickKeybindHighlightTexture" }) do
                rawset(f, k, f:CreateTexture())
            end
            for _, k in ipairs({ "HotKey", "Count", "Name" }) do rawset(f, k, f:CreateFontString()) end
            rawset(f, "UpdateFlyout", false)
        end
        return f
    end
end

-- every Blizzard frame any of the four modules may touch is watched; `off` is the saved store
local function b5bWorld(off, extra)
    local watch = {}
    for _, module in pairs(B5B) do
        for _, name in ipairs(module.blizzard) do watch[#watch + 1] = name end
    end
    Boot({ off = off, watch = watch, pre = function() b5bStubs(); if extra then extra() end end })
    for _, ev in ipairs(B5B_EVENTS) do Fire(unpack(ev)) end
    __combat = true
    Fire("PLAYER_REGEN_DISABLED"); Fire("UPDATE_SHAPESHIFT_FORM"); Fire("PET_BAR_UPDATE"); Fire("UNIT_PET", "player")
    __combat = false
    Fire("PLAYER_REGEN_ENABLED")
    for _, pair in ipairs(B5B_SLASH) do
        local fn = SlashCmdList[pair[1]]
        if fn then pcall(fn, pair[2]) end
    end
    local timers = __timers
    __timers = {}
    for _, fn in ipairs(timers) do pcall(fn) end
end

local function b5bClean(key)
    local module = B5B[key]
    for _, f in ipairs(module.files) do loaded(f) end
end

local function b5bNotBuilt(key)
    local module = B5B[key]
    eq(FS.ModuleSwitch.On(key), false)
    eq(FS.ModuleSwitch.Built(key), false, key .. " built nothing")
    for _, f in ipairs(module.files) do eq(BuiltBy(f), 0, f .. " made no frame after the files loaded") end
    for _, name in ipairs(module.named) do no(MadeNamed(name), name .. " exists") end
    for _, f in ipairs(module.files) do
        for _, name in ipairs(module.blizzard) do eq(TouchesOn(name, f), "", name .. " untouched by " .. f) end
        eq(TouchesOn("hooksecurefunc", f), "", f .. " hooked nothing")
    end
end

function T.action_bars_off_builds_nothing_and_leaves_every_stock_bar_alone()
    b5bWorld({ "m.ab" })
    b5bClean("m.ab")
    b5bNotBuilt("m.ab")
end

function T.action_bars_off_keeps_the_api_and_the_slash_commands_answer_without_touching_the_stock_bars()
    b5bWorld({ "m.ab" })
    local A = FS.ActionBars
    eq(type(A), "table", "FS.ActionBars stays defined")
    eq(type(A.OnGeometry), "function"); eq(type(A.SetConsoleActive), "function"); eq(type(A.LivePage), "function")
    eq(A.geometry, nil, "no stack, no geometry: the Console has nothing to follow")
    eq(type(FS.Console), "table"); eq(type(FS.StanceBar), "table"); eq(type(FS.ConsoleKeys), "table")
    eq(type(SlashCmdList["FSBARS"]), "function")
    yes(#__printed > 0)
    for _, f in ipairs(B5B["m.ab"].files) do
        for _, name in ipairs(B5B["m.ab"].blizzard) do eq(TouchesOn(name, f), "", name .. " untouched by " .. f) end
    end
end

function T.action_bars_on_builds_the_stack_dims_the_stock_bars_and_marks_itself_built()
    b5bWorld({})
    b5bClean("m.ab")
    eq(FS.ModuleSwitch.Built("m.ab"), true)
    for _, name in ipairs(B5B["m.ab"].named) do yes(MadeNamed(name), name .. " exists") end
    for _, name in ipairs({ "MainActionBar", "MultiBarBottomLeft", "StanceBar", "MicroMenu" }) do
        yes(TouchesOn(name) ~= "", name .. " dimmed")
    end
end

function T.pet_bar_off_builds_nothing_and_leaves_the_stock_pet_bar_alone()
    b5bWorld({ "m.pet" })
    b5bClean("m.pet")
    b5bNotBuilt("m.pet")
    eq(BuiltBy("Modules/Pet/PetDock.lua", "Modules/ActionBars/ClassShoulder.lua"), 0, "no dock chrome")
    eq(FS.PetFrame.container, nil)
    eq(FS.PetFrame.barSlot, nil)
end

function T.pet_bar_off_keeps_its_api_defined_and_the_pet_commands_say_so()
    b5bWorld({ "m.pet" })
    eq(type(FS.PetFrame), "table"); eq(type(FS.PetCastBar), "table"); eq(type(FS.PetDock), "table")
    eq(FS.PetFrame.SeatDocked(UIParent, 0), false, "nothing to dock")
    eq(FS.PetFrame.SeatFloat(), false)
    eq(FS.PetFrame.IsDocked(), false)
    eq(type(SlashCmdList["FSPET"]), "function")
    __printed = {}
    SlashCmdList["FSPET"]("reset")
    yes(#__printed > 0, "the command answers")
    eq(ErrorsFrom("Modules/Pet/PetFrame.lua"), "")
end

function T.pet_bar_on_builds_the_panel_dims_the_stock_pet_bar_and_marks_itself_built()
    b5bWorld({})
    b5bClean("m.pet")
    eq(FS.ModuleSwitch.Built("m.pet"), true)
    yes(MadeNamed("FSPetContainer"), "the pet panel")
    yes(FS.PetFrame.container and FS.PetFrame.barSlot and FS.PetFrame.castSlot, "exported")
    yes(TouchesOn("PetActionBar", "Modules/Pet/PetFrame.lua") ~= "", "the stock pet bar is hidden")
end

-- a Warlock's class tabs stand right of the pet panel's span; with the pet bar off there is no panel to clear
local function standingFrom(off)
    b5bWorld(off, function() UnitClass = function() return "Warlock", "WARLOCK", 9 end end)
    local least
    if FS.ClassShoulder and FS.ClassShoulder.EachStanding then
        FS.ClassShoulder.EachStanding(function(dx) if least == nil or dx < least then least = dx end end)
    end
    return least
end

function T.the_class_tabs_stand_close_to_the_console_edge_when_there_is_no_pet_bar_to_clear()
    local with = standingFrom({})
    local without = standingFrom({ "m.pet" })
    yes(with ~= nil, "a tab stands in this world")
    yes(without ~= nil, "a tab stands with the pet bar off")
    yes(without < with, "the tabs moved left by the pet span: " .. tostring(without) .. " against " .. tostring(with))
end

-- the tabs by class: what each class's tab is called when it stands (the mock client has no spells, so the host frame is the
-- evidence), and the class numbers
local B5B_CLASSES = {
    DRUID = { id = 11, host = "FSShapeshiftTab" }, HUNTER = { id = 3, host = "FSCallPetTab" }, MAGE = { id = 8, host = "FSPortalsTab" },
    PALADIN = { id = 2, host = "FSSealBar" }, ROGUE = { id = 4, host = "FSPoisonsTab" }, SHAMAN = { id = 7, host = "FSTotemBar" },
    WARLOCK = { id = 9, host = "FSDemonTab" }, WARRIOR = { id = 1, host = "FSThunderClapTab" },
}
local function classWorld(off, token)
    b5bWorld(off, function() UnitClass = function() return token, token, B5B_CLASSES[token].id end end)
end

local function tabsOffRow(token)
    classWorld({ "m.class" }, token)
    b5bClean("m.class")
    b5bNotBuilt("m.class")
    local standing = 0
    FS.ClassShoulder.EachStanding(function() standing = standing + 1 end)
    eq(standing, 0, "no class shoulder stands")
    eq(FS.ShapeshiftTab.OwnsForms(), false, "the Druid forms stay with the stance bar")
    eq(FS.SealBar.OwnsForms(), false, "the Paladin forms stay with the stance bar")
    eq(type(FS.TotemBar), "table"); eq(type(FS.BuffTab), "table"); eq(type(FS.FiveSecondTab), "table")
    eq(type(FS.AmmoTab), "table"); eq(type(FS.ThunderClapTab), "table"); eq(type(FS.TotemPresets), "table")
end

local function tabsOnRow(token)
    classWorld({}, token)
    b5bClean("m.class")
    eq(FS.ModuleSwitch.Built("m.class"), true)
    yes(MadeNamed(B5B_CLASSES[token].host), token .. " tab " .. B5B_CLASSES[token].host)
end

function T.addon_tabs_off_draw_nothing_for_a_druid() tabsOffRow("DRUID") end
function T.addon_tabs_off_draw_nothing_for_a_hunter() tabsOffRow("HUNTER") end
function T.addon_tabs_off_draw_nothing_for_a_mage() tabsOffRow("MAGE") end
function T.addon_tabs_off_draw_nothing_for_a_paladin() tabsOffRow("PALADIN") end
function T.addon_tabs_off_draw_nothing_for_a_rogue() tabsOffRow("ROGUE") end
function T.addon_tabs_off_draw_nothing_for_a_shaman() tabsOffRow("SHAMAN") end
function T.addon_tabs_off_draw_nothing_for_a_warlock() tabsOffRow("WARLOCK") end
function T.addon_tabs_off_draw_nothing_for_a_warrior() tabsOffRow("WARRIOR") end

function T.addon_tabs_on_draw_the_druid_tab() tabsOnRow("DRUID") end
function T.addon_tabs_on_draw_the_hunter_tab() tabsOnRow("HUNTER") end
function T.addon_tabs_on_draw_the_mage_tabs() tabsOnRow("MAGE"); yes(MadeNamed("FSConjureTab")) end
function T.addon_tabs_on_draw_the_paladin_seal_bar() tabsOnRow("PALADIN") end
function T.addon_tabs_on_draw_the_rogue_tab() tabsOnRow("ROGUE") end
function T.addon_tabs_on_draw_the_shaman_totem_and_buff_tabs() tabsOnRow("SHAMAN"); yes(MadeNamed("FSBuffTab")); yes(MadeNamed("FSTotemDialTicker")); yes(MadeNamed("FSTotemAlertTicker")) end
function T.addon_tabs_on_draw_the_warlock_tab() tabsOnRow("WARLOCK") end
function T.addon_tabs_on_draw_the_warrior_tab() tabsOnRow("WARRIOR") end

function T.the_mana_regen_and_ammo_tabs_follow_the_same_switch()
    classWorld({ "m.class" }, "HUNTER")
    no(MadeNamed("FSFiveSecondTab")); no(MadeNamed("FSAmmoTab"))
end

function T.the_stock_totem_bar_is_dimmed_only_while_the_totem_tab_stands_in_for_it()
    local AB = "Modules/ActionBars/ActionBars.lua"
    classWorld({ "m.class" }, "SHAMAN")
    eq(TouchesOn("MultiCastActionBarFrame", AB), "", "the stock totem bar stays as the game has it")
    eq(TouchesOn("MultiBarBottomLeft", AB) ~= "", true, "the other stock bars are still dimmed (Action bars are on)")
end

function T.the_stock_totem_bar_is_dimmed_when_the_totem_tab_is_on()
    classWorld({}, "SHAMAN")
    yes(TouchesOn("MultiCastActionBarFrame", "Modules/ActionBars/ActionBars.lua") ~= "", "dimmed, as before")
end

function T.addon_tabs_need_the_action_bars_because_every_tab_stands_on_the_console()
    Boot({})
    local list = FS.ModuleSwitch.Requires("m.class")
    eq(#list, 1); eq(list[1], "m.ab")
    local deps = FS.ModuleSwitch.Dependents("m.ab")
    local found = false
    for _, k in ipairs(deps) do if k == "m.class" then found = true end end
    yes(found, "turning the action bars off lists the tabs")
end

-- The Gunsight HUD is every file of Modules/CombatHud except HunterState, which the Hunter's ammo tab (Addon tabs) also runs
-- (ShamanTotems is the Shaman's totem state, which the Addon tabs' totem gone alert starts when the HUD is off).
local function hudFiles()
    local list = {}
    for _, rel in ipairs(__toc) do
        if rel:find("^Modules/CombatHud/") and rel ~= "Modules/CombatHud/HunterState.lua" then list[#list + 1] = rel end
    end
    return list
end
local B5B_GS_HOST = {
    DRUID = "ForeverSTUwaveGunsightDruid", HUNTER = "ForeverSTUwaveGunsightHunter", MAGE = "ForeverSTUwaveGunsightMage",
    PALADIN = "ForeverSTUwaveGunsightSeals", PRIEST = "ForeverSTUwaveGunsightPriest", ROGUE = "ForeverSTUwaveGunsightRogue",
    SHAMAN = "ForeverSTUwaveGunsightShaman", WARLOCK = "ForeverSTUwaveGunsightWarlock", WARRIOR = "ForeverSTUwaveGunsightWarrior",
}
B5B_CLASSES.PRIEST = { id = 5 }

local function gunsightNotBuilt()
    eq(FS.ModuleSwitch.On("m.gs"), false)
    eq(FS.ModuleSwitch.Built("m.gs"), false, "nothing was built")
    for _, f in ipairs(hudFiles()) do
        loaded(f)
        eq(BuiltBy(f, { "Modules/ActionBars/AmmoTab.lua", "Modules/ActionBars/TotemAlert.lua" }), 0,
            f .. " made no frame after the files loaded")
    end
    for _, name in pairs(B5B_GS_HOST) do no(MadeNamed(name), name .. " exists") end
    for _, name in ipairs({ "ForeverSTUwaveCombatHud", "ForeverSTUwaveWarriorPowerUps", "ForeverSTUwaveDruidClearcasting",
        "ForeverSTUwaveGunsightTargetSide", "ForeverSTUwaveGunsightTargetMenu", "ForeverSTUwaveGunsightMyBuffs" }) do
        no(MadeNamed(name), name .. " exists")
    end
end

local function gunsightOffRow(token)
    classWorld({ "m.gs" }, token)
    gunsightNotBuilt()
end

function T.gunsight_off_builds_nothing_for_a_druid() gunsightOffRow("DRUID") end
function T.gunsight_off_builds_nothing_for_a_hunter() gunsightOffRow("HUNTER") end
function T.gunsight_off_builds_nothing_for_a_mage() gunsightOffRow("MAGE") end
function T.gunsight_off_builds_nothing_for_a_paladin() gunsightOffRow("PALADIN") end
function T.gunsight_off_builds_nothing_for_a_priest() gunsightOffRow("PRIEST") end
function T.gunsight_off_builds_nothing_for_a_rogue() gunsightOffRow("ROGUE") end
function T.gunsight_off_builds_nothing_for_a_shaman() gunsightOffRow("SHAMAN") end
function T.gunsight_off_builds_nothing_for_a_warlock() gunsightOffRow("WARLOCK") end
function T.gunsight_off_builds_nothing_for_a_warrior() gunsightOffRow("WARRIOR") end

function T.gunsight_off_keeps_the_api_and_says_it_is_not_the_display()
    classWorld({ "m.gs" }, "SHAMAN")
    local G = FS.Gunsight
    eq(type(G), "table", "FS.Gunsight stays defined")
    eq(G.IsActive(), false, "the stack A cast bars are the display")
    eq(G.IsEnabled(), false)
    eq(type(G.OnReady), "function"); eq(type(G.OnActiveChanged), "function"); eq(type(G.SetPiece), "function")
    eq(type(FS.Hud), "table"); eq(type(FS.CombatHud), "table")
    eq(FS.CombatHud.IsEnabled(), false, "the classic combat HUD is part of the module and stays off too")
    eq(type(SlashCmdList["FSGUN"]), "function")
    __printed = {}
    SlashCmdList["FSGUN"]("on")
    SlashCmdList["FSHUD"]("on")
    yes(#__printed > 0, "the commands answer")
    eq(FS.CombatHud.IsEnabled(), false, "/fshud on does not build it")
    no(MadeNamed("ForeverSTUwaveCombatHud"))
end

function T.gunsight_off_leaves_the_console_keys_that_are_not_the_hud_standing()
    classWorld({ "m.gs" }, "PRIEST")
    yes(FS.ConsoleKeys.IsBuilt(), "the party, quest and chat keys are built")
    eq(FS.ConsoleKeys.ShownCount(), 3, "party, quests and chat: no HUD key is drawn")
    for _, k in ipairs(FS.ConsoleKeys.keys) do
        local hud = k.key ~= "party" and k.key ~= "quests" and k.key ~= "chat"
        if hud then no(k.shown, k.key .. " is a HUD key") end
    end
end

local function gunsightOnRow(token)
    classWorld({}, token)
    for _, f in ipairs(hudFiles()) do loaded(f) end
    eq(FS.ModuleSwitch.Built("m.gs"), true)
    eq(FS.Gunsight.IsEnabled(), true)
    yes(MadeNamed("ForeverSTUwaveGunsight"))
    yes(MadeNamed(B5B_GS_HOST[token]), B5B_GS_HOST[token])
end

function T.gunsight_on_builds_the_druid_pieces() gunsightOnRow("DRUID") end
function T.gunsight_on_builds_the_hunter_pieces() gunsightOnRow("HUNTER") end
function T.gunsight_on_builds_the_mage_pieces() gunsightOnRow("MAGE") end
function T.gunsight_on_builds_the_paladin_pieces() gunsightOnRow("PALADIN") end
function T.gunsight_on_builds_the_priest_pieces() gunsightOnRow("PRIEST") end
function T.gunsight_on_builds_the_rogue_pieces() gunsightOnRow("ROGUE") end
function T.gunsight_on_builds_the_shaman_pieces() gunsightOnRow("SHAMAN"); yes(BuiltBy("Modules/CombatHud/GunsightTape.lua") > 0, "the tapes") end
function T.gunsight_on_builds_the_warlock_pieces() gunsightOnRow("WARLOCK") end
function T.gunsight_on_builds_the_warrior_pieces() gunsightOnRow("WARRIOR"); yes(MadeNamed("ForeverSTUwaveWarriorPowerUps")) end

function T.the_hunter_ammo_tab_still_has_its_state_with_the_gunsight_off()
    classWorld({ "m.gs" }, "HUNTER")
    yes(MadeNamed("FSAmmoTab"), "the ammo tab is the Addon tabs module's, not the HUD's")
    eq(type(FS.HunterState), "table")
end

-- ---- every pair of the four off together ------------------------------------------------------------------------------
-- The two that are off build nothing, the two that are on build as they do alone, and no module file raises an error through
-- the fight, the shapeshift, the pet summon and the slash commands. A Hunter (pet, ammo tab) and a Shaman (totems, the drop)
-- are the two classes that reach the most of the four.
local B5B_PAIR_HOST = { m_ab = "FSActionBarStack", m_pet = "FSPetContainer", m_gs = "ForeverSTUwaveGunsight" }

local function pairRow(a, b, token)
    classWorld({ a, b }, token)
    local MS = FS.ModuleSwitch
    local function isOff(key) return key == a or key == b end
    for _, key in ipairs({ "m.ab", "m.class", "m.gs", "m.pet" }) do eq(MS.On(key), not isOff(key), key .. " switch") end
    b5bClean("m.ab"); b5bClean("m.class"); b5bClean("m.pet")
    for _, f in ipairs(hudFiles()) do loaded(f) end
    -- what is off is not built
    for _, key in ipairs({ "m.ab", "m.class", "m.pet" }) do
        if isOff(key) then b5bNotBuilt(key) end
    end
    if isOff("m.gs") then gunsightNotBuilt() end
    -- what is on is built as it is alone
    if not isOff("m.ab") then
        eq(MS.Built("m.ab"), true, "action bars built"); yes(MadeNamed("FSActionBarStack"), "the stack")
    end
    if not isOff("m.pet") then
        eq(MS.Built("m.pet"), true, "pet bar built"); yes(MadeNamed("FSPetContainer"), "the pet panel")
    end
    if not isOff("m.gs") then
        eq(MS.Built("m.gs"), true, "Gunsight built"); yes(MadeNamed("ForeverSTUwaveGunsight"), "the Gunsight root")
    end
    if not isOff("m.class") and not isOff("m.ab") then
        eq(MS.Built("m.class"), true, "tabs built"); yes(MadeNamed(B5B_CLASSES[token].host), "the " .. token .. " tab")
    end
    -- a tab with no action bars under it is never seated or shown (a store that turns the tabs on and the bars off by hand
    -- still builds the tab frames, empty and hidden), and the Console is not made
    if isOff("m.ab") then
        no(MadeNamed("FSConsole"), "no Console")
        local standing = 0
        FS.ClassShoulder.EachStanding(function() standing = standing + 1 end)
        eq(standing, 0, "no class shoulder stands without the Console")
        for _, f in ipairs(B5B["m.class"].files) do eq(ErrorsFrom(f), "", f .. " raised no error") end
    end
    -- the Blizzard frames of the off modules were never touched (the on modules dim theirs, as they do alone)
    for _, key in ipairs({ "m.ab", "m.pet" }) do
        if isOff(key) then
            for _, name in ipairs(B5B[key].blizzard) do
                for _, file in ipairs(B5B[key].files) do eq(TouchesOn(name, file), "", name .. " untouched by " .. file) end
            end
        end
    end
end

function T.pair_action_bars_and_addon_tabs_off_for_a_hunter() pairRow("m.ab", "m.class", "HUNTER") end
function T.pair_action_bars_and_gunsight_off_for_a_hunter() pairRow("m.ab", "m.gs", "HUNTER") end
function T.pair_action_bars_and_pet_bar_off_for_a_hunter() pairRow("m.ab", "m.pet", "HUNTER") end
function T.pair_addon_tabs_and_gunsight_off_for_a_hunter() pairRow("m.class", "m.gs", "HUNTER") end
function T.pair_addon_tabs_and_pet_bar_off_for_a_hunter() pairRow("m.class", "m.pet", "HUNTER") end
function T.pair_gunsight_and_pet_bar_off_for_a_hunter() pairRow("m.gs", "m.pet", "HUNTER") end
function T.pair_action_bars_and_addon_tabs_off_for_a_shaman() pairRow("m.ab", "m.class", "SHAMAN") end
function T.pair_action_bars_and_gunsight_off_for_a_shaman() pairRow("m.ab", "m.gs", "SHAMAN") end
function T.pair_action_bars_and_pet_bar_off_for_a_shaman() pairRow("m.ab", "m.pet", "SHAMAN") end
function T.pair_addon_tabs_and_gunsight_off_for_a_shaman() pairRow("m.class", "m.gs", "SHAMAN") end
function T.pair_addon_tabs_and_pet_bar_off_for_a_shaman() pairRow("m.class", "m.pet", "SHAMAN") end
function T.pair_gunsight_and_pet_bar_off_for_a_shaman() pairRow("m.gs", "m.pet", "SHAMAN") end

function T.all_four_off_together_still_loads_and_runs_clean()
    classWorld({ "m.ab", "m.class", "m.gs", "m.pet" }, "SHAMAN")
    for _, key in ipairs({ "m.ab", "m.class", "m.pet" }) do b5bClean(key); b5bNotBuilt(key) end
    for _, f in ipairs(hudFiles()) do loaded(f) end
    gunsightNotBuilt()
end

-- the Deck holds the micro bar (action bars) and the bag bar (bags): it is built while either is on, never when both are off
function T.the_deck_is_built_with_only_the_bags_on()
    classWorld({ "m.ab" }, "SHAMAN")
    yes(MadeNamed("ForeverSTUwaveDeck"), "the deck stands for the bag bar")
    loaded("Modules/ActionBars/Deck.lua")
end

function T.the_deck_is_built_with_only_the_action_bars_on()
    classWorld({ "m.bags" }, "SHAMAN")
    yes(MadeNamed("ForeverSTUwaveDeck"), "the deck stands for the micro bar")
    loaded("Modules/ActionBars/Deck.lua")
end

function T.the_deck_is_not_built_with_the_action_bars_and_the_bags_both_off()
    classWorld({ "m.ab", "m.bags" }, "SHAMAN")
    no(MadeNamed("ForeverSTUwaveDeck"), "no deck")
    no(MadeNamed("ForeverSTUwaveDeckMicroSlot")); no(MadeNamed("ForeverSTUwaveDeckBagSlot"))
    loaded("Modules/ActionBars/Deck.lua"); loaded("Modules/ActionBars/MicroBars.lua"); loaded("Modules/Bags/BagBar.lua")
end

function T.the_deck_is_built_with_both_on()
    classWorld({}, "SHAMAN")
    yes(MadeNamed("ForeverSTUwaveDeck"))
    loaded("Modules/ActionBars/Deck.lua")
end

-- ---- B5c: unit frames (m.uf), party frames (m.party), raid frames (m.raid), nameplates (m.np) ----------------------------
--
-- The same tolerant client with the unit APIs the frames read and a stand-in roster, so a row can join and leave a group and
-- fight. Every row plays the events these modules answer (target, focus, health, auras, the roster, a nameplate coming and
-- going, a fight), so an "off" module has to stay silent through all of them, not only at load.

local UF_FILE, AURAS_FILE = "Modules/UnitFrames/UnitFrames.lua", "Modules/Auras/TargetAuras.lua"
local PARTY_FILE, RAID_FILE = "Modules/UnitFrames/PartyFrames.lua", "Modules/UnitFrames/RaidFrames.lua"
local NP_FILE = "Modules/Nameplates/Nameplates.lua"
local EXTRAS_FILE = "Modules/UnitFrames/FrameExtras.lua"

local B5C = {
    ["m.uf"] = {
        files = { UF_FILE, AURAS_FILE },
        named = { "ForeverSTUwavePlayerFrame", "ForeverSTUwaveTargetFrame", "ForeverSTUwaveFocusFrame", "ForeverSTUwaveBoss1Frame" },
        blizzard = { "PlayerFrame", "TargetFrame", "FocusFrame", "Boss1TargetFrame", "Boss2TargetFrame", "Boss3TargetFrame",
            "Boss4TargetFrame", "Boss5TargetFrame" },
    },
    ["m.party"] = {
        files = { PARTY_FILE },
        named = { "ForeverSTUwavePartyContainer", "ForeverSTUwavePartyRow1" },
        blizzard = { "PartyFrame", "CompactPartyFrame", "CompactRaidFrameManager" },
    },
    ["m.raid"] = {
        files = { RAID_FILE },
        named = { "ForeverSTUwaveRaidContainer", "ForeverSTUwaveRaidCell1" },
        blizzard = { "CompactRaidFrameContainer", "CompactRaidFrame1" },
    },
}
local B5C_PET_FRAME = "PetFrame"

local function b5cNames(list)
    local out = {}
    for _, key in ipairs(list) do out[#out + 1] = key end
    return out
end

local function b5cStubs()
    __combat = false
    InCombatLockdown = function() return __combat end
    __units = { player = true }
    __inGroup, __inRaid, __groupCount = false, false, 1
    UnitExists = function(u) return __units[u] == true end
    IsInGroup = function() return __inGroup end
    IsInRaid = function() return __inRaid end
    GetNumGroupMembers = function() return __groupCount end
    GetNumSubgroupMembers = function() return math.max(0, __groupCount - 1) end
    for name, value in pairs({ UnitHealth = 100, UnitHealthMax = 100, UnitPower = 50, UnitPowerMax = 100, UnitLevel = 12,
        UnitIsConnected = true, UnitIsDeadOrGhost = false, UnitIsDead = false, UnitIsGhost = false, UnitIsPlayer = true,
        UnitCanAttack = false, UnitIsFriend = true, UnitIsPVP = false, UnitIsUnit = false, UnitInRange = true,
        UnitAffectingCombat = false, UnitInParty = true, UnitInRaid = false, UnitIsVisible = true, UnitIsGroupLeader = false,
        UnitGroupRolesAssigned = "NONE", UnitThreatSituation = 0, UnitClassification = "normal", UnitReaction = 5,
        GetRaidTargetIndex = 0, UnitHasVehicleUI = false, UnitIsEnemy = false, UnitInVehicle = false, UnitGetTotalAbsorbs = 0,
        UnitGetIncomingHeals = 0, UnitHealthPercent = 100, UnitSex = 2 }) do
        _G[name] = function() return value end
    end
    UnitPowerType = function() return 0, "MANA" end
    UnitName = function(u) return u == "player" and "Stu" or ("Mate" .. tostring(u)) end
    GetUnitName = function(u) return UnitName(u) end
    UnitClass = function() return "Shaman", "SHAMAN", 7 end
    GetRaidRosterInfo = function() return nil end
    UnitCastingInfo = function() end
    UnitChannelInfo = function() end
    UnitAura = function() end
    for _, n in ipairs({ "GetSpellInfo", "IsSpellKnown", "IsPlayerSpell", "GetBindingKey", "GetBindingText", "GetNumGroupMembers",
        "UnitXP", "UnitXPMax", "GetThreatStatusColor", "UnitDetailedThreatSituation", "UnitPlayerControlled", "UnitIsTapDenied",
        "UnitSelectionColor", "GetQuestLogTitle", "GetNumQuestLogEntries" }) do
        if _G[n] == nil then _G[n] = function() end end
    end
    -- a Blizzard nameplate and the client's list of the plates that are up
    __platesUp = {}
    for _, unit in ipairs({ "nameplate1", "nameplate2" }) do
        local plate = Watch("FakePlate_" .. unit)
        WatchTree(plate._name, { UnitFrame = true })
        rawset(plate, "namePlateUnitToken", unit)
    end
    C_NamePlate = {
        GetNamePlateForUnit = function(unit) return _G["FakePlate_" .. unit] end,
        GetNamePlates = function()
            local out = {}
            for unit in pairs(__platesUp) do out[#out + 1] = _G["FakePlate_" .. unit] end
            return out
        end,
    }
    local base = CreateFrame
    CreateFrame = function(kind, name, parent, template)
        local f = base(kind, name, parent, template)
        rawset(f, "TextOverlayContainer", false)
        -- a status bar owns the texture its fill is drawn with
        rawset(f, "GetStatusBarTexture", function(self)
            if not self._fillTexture then self._fillTexture = self:CreateTexture() end
            return self._fillTexture
        end)
        return f
    end
end

local B5C_EVENTS = {
    { "GROUP_ROSTER_UPDATE" }, { "PLAYER_TARGET_CHANGED" }, { "PLAYER_FOCUS_CHANGED" }, { "UNIT_HEALTH", "player" },
    { "UNIT_POWER_UPDATE", "player" }, { "UNIT_AURA", "target" }, { "UNIT_HEALTH", "party1" }, { "UNIT_AURA", "party1" },
    { "UNIT_PET", "player" }, { "PARTY_LEADER_CHANGED" }, { "INSTANCE_ENCOUNTER_ENGAGE_UNIT" }, { "UI_SCALE_CHANGED" },
    { "DISPLAY_SIZE_CHANGED" }, { "RAID_TARGET_UPDATE" }, { "QUEST_LOG_UPDATE" }, { "UNIT_FLAGS", "player" },
    { "PLAYER_ENTERING_WORLD", false, false },
}

-- Joins a party of `n` others, plays the roster and combat events, then (with `raid`) turns it into a raid, then leaves.
local function b5cGroupLife(raid)
    for i = 1, 4 do __units["party" .. i] = true end
    __inGroup, __groupCount = true, 5
    Fire("GROUP_ROSTER_UPDATE"); Fire("UNIT_HEALTH", "party1"); Fire("UNIT_AURA", "party1"); Fire("PARTY_MEMBER_ENABLE")
    __combat = true
    Fire("PLAYER_REGEN_DISABLED"); Fire("UNIT_HEALTH", "party2"); Fire("UNIT_AURA", "player"); Fire("GROUP_ROSTER_UPDATE")
    __combat = false
    Fire("PLAYER_REGEN_ENABLED")
    if raid then
        __inRaid, __groupCount = true, 10
        for i = 1, 9 do __units["raid" .. i] = true end
        Fire("GROUP_ROSTER_UPDATE"); Fire("RAID_ROSTER_UPDATE"); Fire("UNIT_HEALTH", "raid3")
    end
    __inRaid, __inGroup, __groupCount = false, false, 1
    for i = 1, 4 do __units["party" .. i] = false end
    for i = 1, 9 do __units["raid" .. i] = false end
    Fire("GROUP_ROSTER_UPDATE")
end

local function b5cFlush()
    local timers = __timers
    __timers = {}
    for _, fn in ipairs(timers) do pcall(fn) end
end

-- Every stock frame any of the modules may touch is watched; `off` is the saved store.
local function b5cWorld(off, opts)
    opts = opts or {}
    local watch = { B5C_PET_FRAME }
    for _, module in pairs(B5C) do
        for _, name in ipairs(module.blizzard) do watch[#watch + 1] = name end
    end
    Boot({ off = off, watch = watch, db = opts.db, pre = function() b5cStubs(); if opts.extra then opts.extra() end end })
    for _, ev in ipairs(B5C_EVENTS) do Fire(unpack(ev)) end
    b5cGroupLife(opts.raid ~= false)
    -- a target and a focus, a nameplate coming and going
    __units.target, __units.focus = true, true
    Fire("PLAYER_TARGET_CHANGED"); Fire("PLAYER_FOCUS_CHANGED"); Fire("UNIT_HEALTH", "target")
    __platesUp.nameplate1 = true
    Fire("NAME_PLATE_UNIT_ADDED", "nameplate1"); Fire("UNIT_HEALTH", "nameplate1"); Fire("UNIT_AURA", "nameplate1")
    Fire("PLAYER_TARGET_CHANGED")
    Fire("NAME_PLATE_UNIT_REMOVED", "nameplate1"); __platesUp.nameplate1 = nil
    __units.target, __units.focus = false, false
    b5cFlush()
    if not opts.noRegen then Fire("PLAYER_REGEN_ENABLED") end
    b5cFlush()
end

local function b5cClean(key)
    for _, f in ipairs(B5C[key].files) do loaded(f) end
end

local function b5cNotBuilt(key)
    local module = B5C[key]
    eq(FS.ModuleSwitch.On(key), false, key .. " switch")
    eq(FS.ModuleSwitch.Built(key), false, key .. " built nothing")
    for _, f in ipairs(module.files) do eq(BuiltBy(f), 0, f .. " made no frame after the files loaded") end
    for _, name in ipairs(module.named) do no(MadeNamed(name), name .. " exists") end
    for _, f in ipairs(module.files) do
        for _, name in ipairs(module.blizzard) do eq(TouchesOn(name, f), "", name .. " untouched by " .. f) end
        eq(TouchesOn("hooksecurefunc", f), "", f .. " hooked nothing")
    end
end

local function b5cBuilt(key)
    local module = B5C[key]
    eq(FS.ModuleSwitch.On(key), true, key .. " switch")
    eq(FS.ModuleSwitch.Built(key), true, key .. " built")
    for _, name in ipairs(module.named) do yes(MadeNamed(name), name .. " exists") end
end

-- a frame this file made listens to the event
local function b5cHears(event, file)
    for _, f in ipairs(__evFrames) do
        if f._events[event] and f._madeBy and f._madeBy[file] then return true end
    end
    return false
end

-- the file registered no plate event, or took them back
local function b5cNobodyHears(event)
    no(b5cHears(event, NP_FILE), "Nameplates.lua still listens to " .. event)
end

local function b5cSomebodyHears(event)
    yes(b5cHears(event, NP_FILE), "Nameplates.lua does not listen to " .. event)
end

local B5C_PLATE_EVENTS = { "NAME_PLATE_UNIT_ADDED", "NAME_PLATE_UNIT_REMOVED", "UNIT_HEALTH", "PLAYER_TARGET_CHANGED",
    "RAID_TARGET_UPDATE", "QUEST_LOG_UPDATE", "CVAR_UPDATE", "UNIT_THREAT_LIST_UPDATE", "UNIT_SPELLCAST_START" }

-- ---- unit frames ----

function T.unit_frames_off_builds_none_of_its_frames_and_leaves_the_stock_frames_alone()
    b5cWorld({ "m.uf" })
    b5cClean("m.uf")
    b5cNotBuilt("m.uf")
    eq(FS.player, nil); eq(FS.target, nil); eq(FS.focus, nil); eq(FS.boss, nil)
end

function T.unit_frames_off_keeps_what_the_other_files_read()
    b5cWorld({ "m.uf" })
    eq(type(FS.GetFullUnitName), "function", "file scope helper stays")
    eq(type(FS.UnitFrames), "table"); eq(type(FS.UnitFrames.IsHidden), "function")
    FS.UnitFrames.IsHidden("player")
    eq(type(SlashCmdList["FSFRAMES"]), "function")
    SlashCmdList["FSFRAMES"]("")
    yes(#__printed > 0, "the slash command answers")
    for _, name in ipairs(B5C["m.uf"].blizzard) do eq(TouchesOn(name, UF_FILE), "", name .. " untouched by the slash command") end
    b5cClean("m.uf")
end

function T.unit_frames_on_builds_the_frames_and_dims_the_stock_ones_as_before()
    b5cWorld({})
    b5cClean("m.uf")
    b5cBuilt("m.uf")
    for _, name in ipairs({ "PlayerFrame", "TargetFrame", "FocusFrame", "Boss1TargetFrame" }) do
        yes(TouchesOn(name, UF_FILE) ~= "", name .. " dimmed")
    end
    yes(BuiltBy(AURAS_FILE) > 0 or FS.player ~= nil, "the aura rows or the player frame exist")
end

function T.the_stock_pet_frame_stays_when_the_pet_bar_is_off()
    b5cWorld({ "m.pet" })
    eq(TouchesOn(B5C_PET_FRAME, UF_FILE), "", "pet bar off: the stock pet frame stays")
    yes(TouchesOn("PlayerFrame", UF_FILE) ~= "", "and the other stock frames are dimmed as before")
end

function T.the_stock_pet_frame_is_still_dimmed_behind_the_pet_panel_when_unit_frames_are_off()
    b5cWorld({ "m.uf" })
    yes(TouchesOn(B5C_PET_FRAME, UF_FILE) ~= "", "the pet panel is on, so the stock pet frame goes")
    eq(TouchesOn("PlayerFrame", UF_FILE), "", "the other stock frames stay")
end

function T.the_stock_pet_frame_is_dimmed_as_before_with_both_on()
    b5cWorld({})
    yes(TouchesOn(B5C_PET_FRAME, UF_FILE) ~= "", "both on: dimmed as before")
end

function T.the_stock_pet_frame_stays_with_both_off()
    b5cWorld({ "m.uf", "m.pet" })
    eq(TouchesOn(B5C_PET_FRAME, UF_FILE), "", "both off: nothing")
end

-- ---- party frames ----

function T.party_off_builds_no_row_and_leaves_the_stock_party_alone()
    b5cWorld({ "m.party" })
    b5cClean("m.party")
    b5cNotBuilt("m.party")
    no(MadeNamed("ForeverSTUwavePartyRow1"), "no row")
end

function T.party_off_keeps_the_shown_api_the_console_key_asks()
    b5cWorld({ "m.party" })
    local P = FS.PartyFrames
    eq(type(P), "table"); eq(type(P.IsShown), "function"); eq(type(P.SetShown), "function"); eq(type(P.OnShownChanged), "function")
    eq(type(P.shared), "table", "the raid grid reuses it")
    eq(P.IsShown(), false, "nothing is drawn, so nothing is shown")
    P.SetShown(true)
    eq(P.IsShown(), false, "the saved value changes, the answer waits for the switch")
    eq(type(SlashCmdList["FSPARTY"]), "function")
    SlashCmdList["FSPARTY"]("")
    SlashCmdList["FSPARTY"]("show")
    for _, name in ipairs(B5C["m.party"].blizzard) do eq(TouchesOn(name, PARTY_FILE), "", name .. " untouched by the slash command") end
    b5cClean("m.party")
end

function T.party_on_builds_the_rows_and_takes_the_stock_party_as_before()
    b5cWorld({})
    b5cClean("m.party")
    b5cBuilt("m.party")
    yes(TouchesOn("PartyFrame", PARTY_FILE) ~= "" or TouchesOn("CompactPartyFrame", PARTY_FILE) ~= "", "the stock party frames are dimmed")
    eq(FS.PartyFrames.IsShown(), true)
end

-- ---- raid frames ----

function T.raid_off_builds_no_cell_and_leaves_the_stock_raid_frames_alone()
    b5cWorld({ "m.raid" })
    b5cClean("m.raid")
    b5cNotBuilt("m.raid")
    no(MadeNamed("ForeverSTUwaveRaidCell1"), "no cell")
    eq(FS.RaidFrames.Preview.Show(), false, "the editor places no raid seat")
end

function T.raid_on_builds_the_container_as_before()
    b5cWorld({})
    b5cClean("m.raid")
    eq(FS.ModuleSwitch.Built("m.raid"), true)
    yes(MadeNamed("ForeverSTUwaveRaidContainer"), "the raid container")
end

function T.raid_does_not_need_party_frames_but_both_need_unit_frames()
    Boot({})
    local MS = FS.ModuleSwitch
    eq(table.concat(MS.Requires("m.party"), ","), "m.uf")
    eq(table.concat(MS.Requires("m.raid"), ","), "m.uf")
    local deps = table.concat(MS.Dependents("m.uf"), ",")
    yes(deps:find("m.party", 1, true) and deps:find("m.raid", 1, true), "turning Unit frames off lists both: " .. deps)
    local changed = MS.SetWithDeps("m.uf", false)
    eq(MS.Wanted("m.party"), false); eq(MS.Wanted("m.raid"), false)
    changed = MS.SetWithDeps("m.raid", true)
    eq(MS.Wanted("m.uf"), true, "turning raid on pulls Unit frames in")
    eq(MS.Wanted("m.party"), false, "and not Party frames")
end

function T.raid_frames_build_with_party_frames_off_because_the_shared_table_is_file_scope()
    b5cWorld({ "m.party" })
    b5cClean("m.raid"); b5cClean("m.party")
    eq(FS.ModuleSwitch.Built("m.raid"), true, "the raid grid is built")
    eq(FS.ModuleSwitch.Built("m.party"), false, "the party rows are not")
    yes(MadeNamed("ForeverSTUwaveRaidContainer"))
    no(MadeNamed("ForeverSTUwavePartyContainer"))
end

-- ---- pairs ----

local function b5cPair(a, b)
    b5cWorld({ a, b })
    local function isOff(key) return key == a or key == b end
    for _, key in ipairs({ "m.uf", "m.party", "m.raid" }) do
        b5cClean(key)
        eq(FS.ModuleSwitch.On(key), not isOff(key), key .. " switch")
        if isOff(key) then
            b5cNotBuilt(key)
        else
            eq(FS.ModuleSwitch.Built(key), true, key .. " built as it is alone")
        end
    end
    for _, f in ipairs({ NP_FILE, EXTRAS_FILE, "Modules/UnitFrames/FrameStyle.lua" }) do loaded(f) end
end

function T.pair_unit_frames_and_party_off() b5cPair("m.uf", "m.party") end
function T.pair_party_and_raid_off() b5cPair("m.party", "m.raid") end
function T.pair_unit_frames_and_raid_off() b5cPair("m.uf", "m.raid") end

function T.all_three_off_together_loads_and_runs_clean()
    b5cWorld({ "m.uf", "m.party", "m.raid" })
    for _, key in ipairs({ "m.uf", "m.party", "m.raid" }) do b5cClean(key); b5cNotBuilt(key) end
end

-- The config window's hover draws a sample of a frame whose module is off (ConfigFlash.lua) from the Style tab's own builders:
-- they are plain frames from file scope code, so they must work with the module not built, and must start nothing of it.
function T.the_style_samples_the_hover_draws_build_with_their_modules_off_and_start_nothing()
    local keys = { "m.uf", "m.party", "m.raid", "m.pet" }
    b5cWorld(keys)
    for _, key in ipairs(keys) do eq(FS.ModuleSwitch.Built(key), false, key .. " is not built") end
    local events, secure, named, touched, errors = #__evFrames, 0, 0, #__touched, #__errors
    local base = CreateFrame
    CreateFrame = function(kind, name, parent, template)
        if type(template) == "string" and template:find("Secure", 1, true) then secure = secure + 1 end
        if name then named = named + 1 end
        return base(kind, name, parent, template)
    end
    local made = {}
    for _, key in ipairs({ "player", "target", "focus", "boss" }) do
        made[#made + 1] = { key, FS.UnitFrames.NewPreview(UIParent, key) }
    end
    for _, pair in ipairs({ { "party", FS.PartyFrames.NewStylePreview }, { "party stack", FS.PartyFrames.NewSampleStack },
        { "raid", FS.RaidFrames.NewStylePreview },
        { "pet", FS.PetFrame.NewStylePreview } }) do
        local pv = pair[2](UIParent)
        yes(type(pv) == "table" and pv.frame and type(pv.Restyle) == "function", pair[1] .. " answers { frame, Restyle }")
        made[#made + 1] = { pair[1], pv.frame }
        local ok, err = pcall(pv.Restyle)
        yes(ok, pair[1] .. " restyles with its module off: " .. tostring(err))
    end
    CreateFrame = base
    for _, m in ipairs(made) do yes(type(m[2]) == "table", m[1] .. " sample is a frame") end
    eq(#__evFrames, events, "no sample frame registered an event")
    eq(secure, 0, "no sample frame is a secure button")
    eq(named, 0, "no sample frame took a global name a real frame owns")
    for _, key in ipairs(keys) do eq(FS.ModuleSwitch.Built(key), false, key .. " was not marked built by a sample") end
    -- touches the load and login of the other modules made are not the samples' (some skin hooks the raid manager anyway)
    local fresh = {}
    for i = touched + 1, #__touched do fresh[#fresh + 1] = __touched[i] end
    eq(table.concat(fresh, ", "), "", "the samples touched no Blizzard frame")
    for _, key in ipairs({ "m.uf", "m.party", "m.raid" }) do
        for _, name in ipairs(B5C[key].named) do no(MadeNamed(name), name .. " exists") end
    end
    eq(#__errors, errors, "the samples forwarded no error: " .. table.concat(__errors, " | ", errors + 1))
end

-- the group aura engine and the borrowed stock frames belong to the rows and cells, so with both off nothing is built or taken
function T.with_party_and_raid_off_the_group_aura_engine_builds_nothing_and_no_compact_frame_loses_its_events()
    b5cWorld({ "m.party", "m.raid" })
    loaded(EXTRAS_FILE)
    local Engine = FS.FrameExtras and FS.FrameExtras.Engine
    eq(type(Engine), "table", "the library is defined")
    eq(#Engine.list, 0, "no group engine was made")
    eq(BuiltBy(EXTRAS_FILE, UF_FILE), 0, "no frame made by the group aura code (the unit frames are on)")
    for _, name in ipairs({ "CompactRaidFrameContainer", "CompactRaidFrame1", "CompactPartyFrame", "PartyFrame", "CompactRaidFrameManager" }) do
        for _, f in ipairs({ PARTY_FILE, RAID_FILE, EXTRAS_FILE }) do eq(TouchesOn(name, f), "", name .. " untouched by " .. f) end
    end
end

-- the events the frames made by a file listen to ("" when none)
local function b5cListening(file)
    local out = {}
    for _, f in ipairs(__evFrames) do
        if f._madeBy and f._madeBy[file] then
            for event in pairs(f._events) do out[#out + 1] = event end
        end
    end
    table.sort(out)
    return table.concat(out, ",")
end

function T.every_module_that_is_off_listens_for_nothing()
    b5cWorld({ "m.uf", "m.party", "m.raid", "m.np" })
    eq(b5cListening(UF_FILE), "", "Unit frames off: UnitFrames.lua listens to")
    eq(b5cListening(AURAS_FILE), "", "Unit frames off: TargetAuras.lua listens to")
    eq(b5cListening(PARTY_FILE), "", "Party frames off: PartyFrames.lua listens to")
    eq(b5cListening(RAID_FILE), "", "Raid frames off: RaidFrames.lua listens to")
    eq(b5cListening(NP_FILE), "", "Nameplates off: Nameplates.lua listens to")
end

-- ---- nameplates (the live module) ----

function T.nameplates_on_listens_for_the_plate_events_and_builds_a_root_per_plate_as_before()
    b5cWorld({})
    loaded(NP_FILE)
    for _, e in ipairs(B5C_PLATE_EVENTS) do b5cSomebodyHears(e) end
    eq(FS.ModuleSwitch.On("m.np"), true)
    __platesUp.nameplate1 = true
    Fire("NAME_PLATE_UNIT_ADDED", "nameplate1")
    yes(FS.framesByUnit.nameplate1 ~= nil, "a root is built on the plate")
    yes(TouchesOn("FakePlate_nameplate1.UnitFrame") ~= "", "the stock plate frame is taken")
end

function T.nameplates_off_registers_no_plate_event_and_leaves_the_stock_plates_alone()
    b5cWorld({ "m.np" })
    loaded(NP_FILE)
    for _, e in ipairs(B5C_PLATE_EVENTS) do b5cNobodyHears(e) end
    eq(FS.ModuleSwitch.On("m.np"), false)
    __platesUp.nameplate1 = true
    Fire("NAME_PLATE_UNIT_ADDED", "nameplate1")
    eq(next(FS.framesByUnit), nil, "no root is built")
    eq(TouchesOn("FakePlate_nameplate1"), "", "the stock plate is untouched")
    eq(TouchesOn("hooksecurefunc", NP_FILE), "", "nothing hooked")
    eq(BuiltBy(NP_FILE), 0, "no frame made after load")
    eq(type(FS.Nameplates), "table", "the API stays defined")
end

function T.nameplates_switch_off_and_on_live_without_a_reload()
    b5cWorld({})
    local MS = FS.ModuleSwitch
    __platesUp.nameplate1 = true; __platesUp.nameplate2 = true
    Fire("NAME_PLATE_UNIT_ADDED", "nameplate1"); Fire("NAME_PLATE_UNIT_ADDED", "nameplate2")
    yes(FS.framesByUnit.nameplate1 and FS.framesByUnit.nameplate2, "both plates have roots")
    yes(MS.Set("m.np", false))
    eq(MS.On("m.np"), false, "a live module's session value follows at once")
    eq(MS.Pending("m.np"), false, "and nothing waits for a reload")
    eq(next(FS.framesByUnit), nil, "the roots are released")
    for _, e in ipairs(B5C_PLATE_EVENTS) do b5cNobodyHears(e) end
    -- a plate that comes and goes while off is not tracked, and nothing answers an event
    Fire("NAME_PLATE_UNIT_ADDED", "nameplate1"); Fire("UNIT_HEALTH", "nameplate1"); Fire("PLAYER_TARGET_CHANGED")
    eq(next(FS.framesByUnit), nil, "still nothing built while off")
    yes(MS.Set("m.np", true))
    for _, e in ipairs(B5C_PLATE_EVENTS) do b5cSomebodyHears(e) end
    yes(FS.framesByUnit.nameplate1 and FS.framesByUnit.nameplate2, "the plates that are up get their roots back")
    eq(ErrorsFrom(NP_FILE), "", "no error through the whole round trip")
end

function T.nameplates_loaded_off_switch_on_live_builds_from_then_on()
    b5cWorld({ "m.np" })
    local MS = FS.ModuleSwitch
    __platesUp.nameplate1 = true
    yes(MS.Set("m.np", true))
    eq(MS.On("m.np"), true)
    yes(FS.framesByUnit.nameplate1 ~= nil, "a plate that is up gets a root")
    __platesUp.nameplate2 = true
    Fire("NAME_PLATE_UNIT_ADDED", "nameplate2")
    yes(FS.framesByUnit.nameplate2 ~= nil, "a new plate gets one too")
    eq(ErrorsFrom(NP_FILE), "", "no error")
end

function T.nameplates_a_saved_off_of_the_older_key_becomes_the_profiles_module_switch_at_load_and_the_key_keeps_following()
    local db = { profiles = { Default = { settings = { ["nameplates.enabled"] = false }, layout = { v = 1, frames = {} } } } }
    b5cWorld({}, { db = db })
    local MS, C = FS.ModuleSwitch, FS.Config
    eq(MS.Wanted("m.np"), false, "the saved off became the module switch")
    eq(MS.On("m.np"), false, "from the first frame: the plates never start")
    eq(ForeverSTUwaveDB.nameplatesSwitchMigrated, true, "read once")
    for _, e in ipairs(B5C_PLATE_EVENTS) do b5cNobodyHears(e) end
    -- the older key is a view of the switch from now on: the module switch writes it, the row writes the switch
    MS.Set("m.np", true)
    eq(C.Get("nameplates.enabled"), true, "the module switch writes the older key")
    C.Set("nameplates.enabled", false)
    eq(MS.Wanted("m.np"), false, "the row writes the module switch")
    eq(MS.On("m.np"), false, "and the plates follow it")
    C.Set("nameplates.enabled", true)
    eq(MS.On("m.np"), true)
    for _, e in ipairs(B5C_PLATE_EVENTS) do b5cSomebodyHears(e) end
end

function T.nameplates_follow_a_profile_switch_live_and_the_older_key_follows_the_switch_of_the_profile()
    local function profile(modules, settings) return { settings = settings or {}, layout = { v = 1, frames = {} }, modules = modules } end
    local db = { nameplatesSwitchMigrated = true,
        profiles = { Default = profile({}), Alt = profile({ ["m.np"] = false }), Stale = profile({}, { ["nameplates.enabled"] = false }) } }
    b5cWorld({}, { db = db })
    local MS, C = FS.ModuleSwitch, FS.Config
    __platesUp.nameplate1 = true
    Fire("NAME_PLATE_UNIT_ADDED", "nameplate1")
    yes(FS.framesByUnit.nameplate1, "a plate has its root")
    yes(C.SetActiveProfile("Alt"))
    eq(MS.On("m.np"), false, "the switch of the profile now in use")
    eq(next(FS.framesByUnit), nil, "the roots are released at once, with no reload")
    for _, e in ipairs(B5C_PLATE_EVENTS) do b5cNobodyHears(e) end
    eq(C.Get("nameplates.enabled"), false, "the older key shows what the plates do")
    eq(MS.PendingCount(), 0, "a live module never waits")
    yes(C.SetActiveProfile("Default"))
    eq(MS.On("m.np"), true)
    yes(FS.framesByUnit.nameplate1, "the plate that is up gets its root back")
    for _, e in ipairs(B5C_PLATE_EVENTS) do b5cSomebodyHears(e) end
    eq(C.Get("nameplates.enabled"), true)
    -- a profile whose older key is stale (off) but whose module switch is on: the switch decides, the key is put back
    yes(C.SetActiveProfile("Stale"))
    eq(MS.On("m.np"), true, "a stale older key does not turn the plates off on a profile switch")
    eq(C.Get("nameplates.enabled"), true, "and is put back to the switch")
    eq(ErrorsFrom(NP_FILE), "", "no error")
end

-- ---- profile share: the modules a string carries land in the NEW profile, and switching to it waits for a reload ------------

function T.an_import_carries_the_modules_into_the_new_profile_only_when_ticked_and_switching_to_it_waits_for_a_reload()
    b5cWorld({})
    local MS, C, Share = FS.ModuleSwitch, FS.Config, FS.ConfigWindow.Share
    yes(Share and FS.ProfileCodec, "the share dialog and the codec are loaded")
    yes(MS.Set("m.cast", false)); yes(MS.Set("m.mini", false)); yes(MS.Set("m.np", false))
    local text = FS.ProfileCodec.Export("all")
    yes(text, "the profile exports with its module switches")
    eq(MS.TurnAllOn(), 3)
    local profiles = ForeverSTUwaveDB.profiles
    local info = Share.Inspect(text)
    yes(info.ok and info.hasModules, "the string carries module switches")
    eq(#info.moduleChanges, 3, "three would start off in the new profile")
    local ok, plain = Share.Apply(text, "Plain", false)
    yes(ok, tostring(plain))
    eq(next(profiles.Plain.modules), nil, "unticked: the new profile starts with every module on")
    ok = Share.Apply(text, "Carried", true)
    yes(ok)
    eq(profiles.Carried.modules["m.cast"], false); eq(profiles.Carried.modules["m.mini"], false); eq(profiles.Carried.modules["m.np"], false)
    eq(MS.PendingCount(), 0, "the profile in use is untouched by an import")
    eq(C.ActiveProfile(), "Default", "and nothing is switched to")
    -- switching to it: Nameplates (live) follows at once, the other two wait for a reload and one line says so
    __printed = {}
    yes(C.SetActiveProfile("Carried"))
    eq(MS.On("m.np"), false)
    eq(table.concat(MS.PendingKeys(), ","), "m.cast,m.mini")
    local lines = {}
    for _, line in ipairs(__printed) do if line:find("for a reload", 1, true) then lines[#lines + 1] = line end end
    eq(#lines, 1, table.concat(__printed, " | "))
    yes(lines[1]:find(": 2 modules wait for a reload. Use Reload UI in /fsconfig.", 1, true), lines[1])
    yes(C.SetActiveProfile("Plain"))
    eq(MS.PendingCount(), 0, "Plain matches what was built")
    eq(MS.On("m.np"), true, "and Nameplates is on again at once")
    eq(ErrorsFrom(NP_FILE), "", "no error")
end

function T.nameplates_the_module_switch_wins_over_a_stale_older_key_after_the_first_read()
    local db = { nameplatesSwitchMigrated = true, profiles = { Default = { settings = { ["nameplates.enabled"] = false },
        layout = { v = 1, frames = {} } } } }
    b5cWorld({}, { db = db })
    eq(FS.ModuleSwitch.Wanted("m.np"), true, "the migration is not run twice")
end

-- ---- B5d: chat (m.chat), data bar and XP bar (m.data) -----------------------------------------------------------------------
--
-- Chat is the module most of the addon reads, so its rows play every way a reader can reach it: the events the chat files
-- answer, the slash commands, the Chat API the console key, the layout editor and the config page call, and a window size
-- written through the settings. The stock chat has to come through all of it untouched while the module is off.
-- The data bar and the XP bar are one module (one switch, one strip on screen); the control deck sits on top of them, so the
-- deck's seat is checked with the strip gone.

local CHAT_DIR = "Modules/Chat/"
local CHAT_STATE_FILE = CHAT_DIR .. "ChatWindowState.lua"
local CHAT_FILES = {}
for _, name in ipairs({ "ChatCore", "ChatTabs", "ChatEditBox", "ChatTermBar", "ChatWindowState", "ChatFrameSkin",
    "ChatSlashCommands", "ChatFormat" }) do
    CHAT_FILES[#CHAT_FILES + 1] = CHAT_DIR .. name .. ".lua"
end
local CHAT_SETTINGS_FILE = "Modules/Skins/ChatSettings.lua"
CHAT_FILES[#CHAT_FILES + 1] = CHAT_SETTINGS_FILE
local DATABAR_FILE, XPBAR_FILE, DECK_FILE = "Modules/DataBars/DataBar.lua", "Modules/DataBars/XPBar.lua", "Modules/ActionBars/Deck.lua"

local B5D = {
    ["m.chat"] = {
        files = CHAT_FILES,
        named = { "ForeverSTUwaveChatTerminal" },
        blizzard = { "ChatFrame1", "ChatFrame2", "ChatFrame3", "ChatFrame1Tab", "ChatFrame2Tab", "ChatFrame3Tab",
            "ChatFrame1EditBox", "ChatFrame2EditBox", "ChatFrame3EditBox", "GeneralDockManager" },
    },
    ["m.data"] = {
        files = { DATABAR_FILE, XPBAR_FILE },
        named = { "ForeverSTUwaveDataBar", "ForeverSTUwaveXPBar" },
        blizzard = { "StatusTrackingBarManager", "MainStatusTrackingBarContainer", "SecondaryStatusTrackingBarContainer" },
    },
}
local B5D_CHAT_FILTERS = { "FCF_SelectDockFrame", "FCF_Tab_OnClick", "FCF_SetButtonSide", "FCF_OpenTemporaryWindow",
    "FCF_OpenNewWindow", "ChatFrame_AddMessageEventFilter", "ChatFrame_RemoveMessageEventFilter", "SetChatColorNameByClass",
    "FCF_SetChatWindowFontSize", "SetChatWindowSize" }

local function b5dStubs()
    __chatCalls = {}
    __filterCalls = {}
    -- the stock chat: three windows, each with its tab and edit box, and the dock that holds the tabs
    for i = 1, 3 do
        for _, suffix in ipairs({ "", "Tab", "EditBox" }) do
            local f = _G["ChatFrame" .. i .. suffix]
            if f then rawset(f, "GetID", function() return i end) end
        end
        -- parts of a stock chat window the skin reads as fields (absent here)
        for _, field in ipairs({ "FontStringContainer", "ScrollBar", "ScrollToBottomButton", "ResizeButton", "ButtonFrame" }) do
            rawset(_G["ChatFrame" .. i], field, false)
        end
    end
    if EditModeManagerFrame then rawset(EditModeManagerFrame, "UpdateLayoutInfo", function() end) end
    local function Record(name) return function() __chatCalls[#__chatCalls + 1] = name end end
    FCFDock_GetChatFrames = function() return { ChatFrame1, ChatFrame2, ChatFrame3 } end
    FCF_GetCurrentChatFrame = function() return ChatFrame2 end
    for _, name in ipairs({ "FCF_SelectDockFrame", "FCF_Tab_OnClick", "FCF_SetButtonSide", "FCF_OpenTemporaryWindow",
        "FCF_OpenNewWindow", "FCF_SetChatWindowFontSize", "SetChatWindowSize", "SetChatColorNameByClass", "ChatEdit_UpdateHeader",
        "ChatEdit_ActivateChat" }) do
        _G[name] = Record(name)
    end
    ChatFrame_AddMessageEventFilter = function(event) __filterCalls[#__filterCalls + 1] = "add " .. tostring(event) end
    ChatFrame_RemoveMessageEventFilter = function(event) __filterCalls[#__filterCalls + 1] = "remove " .. tostring(event) end
    GetChatWindowInfo = function(id) return "Window " .. tostring(id), 0 end
    ChatTypeInfo = {}
    for _, key in ipairs({ "SAY", "YELL", "GUILD", "OFFICER", "PARTY", "RAID", "WHISPER", "EMOTE", "CHANNEL1", "CHANNEL2" }) do
        ChatTypeInfo[key] = { r = 0.5, g = 0.5, b = 0.5, colorNameByClass = false }
        _G["CHAT_" .. key .. "_GET"] = "%s " .. key .. ": "
    end
    __chatOriginals = {}
    for _, name in ipairs(B5D_CHAT_FILTERS) do __chatOriginals[name] = _G[name] end
    __chatOriginals.SAY = _G.CHAT_SAY_GET
    -- the data the strip reads, and the three pieces of the stock bar the XP bar takes
    GetFramerate = function() return 60 end
    GetNetStats = function() return 0, 0, 30, 30 end
    GetMoney = function() return 12345 end
    GetGameTime = function() return 12, 30 end
    UnitXP = function() return 50 end
    UnitXPMax = function() return 100 end
    UnitLevel = function() return 12 end
    GetMaxPlayerLevel = function() return 60 end
    GetXPExhaustion = function() return nil end
    -- the strip and the XP bar record the size they were given, so the stack they stand in can be measured
    local base = CreateFrame
    CreateFrame = function(kind, name, parent, template)
        local f = base(kind, name, parent, template)
        if name == "ForeverSTUwaveDataBar" or name == "ForeverSTUwaveXPBar" then
            rawset(f, "SetSize", function(self, w, h) self._w, self._h = w, h end)
            rawset(f, "SetHeight", function(self, h) self._h = h end)
            rawset(f, "GetHeight", function(self) return self._h end)
            rawset(f, "GetWidth", function(self) return self._w or 2560 end)
        end
        return f
    end
end

local B5D_EVENTS = {
    { "UPDATE_CHAT_WINDOWS" }, { "UPDATE_FLOATING_CHAT_WINDOWS" }, { "EDIT_MODE_LAYOUTS_UPDATED" }, { "UPDATE_CHAT_COLOR" },
    { "UI_SCALE_CHANGED" }, { "DISPLAY_SIZE_CHANGED" }, { "ADDON_LOADED", "Blizzard_EditMode" }, { "PLAYER_ENTERING_WORLD", true, false },
    { "PLAYER_MONEY" }, { "UPDATE_FACTION" }, { "SKILL_LINES_CHANGED" }, { "PLAYER_XP_UPDATE", "player" }, { "PLAYER_LEVEL_UP" },
    { "UPDATE_EXHAUSTION" }, { "DISABLE_XP_GAIN" }, { "ENABLE_XP_GAIN" },
    { "CHAT_MSG_COMBAT_XP_GAIN", "Boar dies, you gain 10 experience." },
}

-- Every way into the chat module from outside it: the API the console key, the layout editor and the config page call, the
-- settings the Chat page writes, and the slash commands. Each is its own pcall, so one that throws is counted, not hidden.
local function b5dPoke()
    __pokeErrors = {}
    local function Try(label, fn, ...)
        local ok, err = pcall(fn, ...)
        if not ok then __pokeErrors[#__pokeErrors + 1] = label .. ": " .. tostring(err) end
    end
    local Chat, Config = FS.Chat, FS.Config
    Try("ApplyWindowState", Chat.ApplyWindowState)
    Try("ToggleWindowState min", Chat.ToggleWindowState, "min")
    Try("ToggleWindowState max", Chat.ToggleWindowState, "max")
    Try("ToggleWindowState back", Chat.ToggleWindowState, "max")
    Try("ApplyDockState", Chat.ApplyDockState)
    Try("ReassertPrimaryChat", Chat.ReassertPrimaryChat)
    Try("SeatPrimaryChat", Chat.SeatPrimaryChat, _G.ChatFrame1, "poke")
    Try("SeatTerminalChrome", Chat.SeatTerminalChrome)
    Try("SetSize", Chat.SetSize, 500, 300)
    Try("GetSize", Chat.GetSize)
    Try("SyncSize", Chat.SyncSize)
    Try("ApplyAllFontSizes", Chat.ApplyAllFontSizes)
    Try("ApplyBackground", Chat.ApplyBackground)
    Try("bgAlpha", Config.Set, "chat.bgAlpha", 40)
    Try("bandAlpha", Config.Set, "chat.bandAlpha", 30)
    Try("lineBands", Config.Set, "chat.lineBands", false)
    Try("cycle", ForeverSTUwave_CycleChatTab)
    for _, msg in ipairs({ "", "levels", "paint", "size 16" }) do Try("/fschat " .. msg, SlashCmdList["FSCHAT"], msg) end
    for _, msg in ipairs({ "on", "off", "dump", "" }) do Try("/fschatfmt " .. msg, SlashCmdList["FSCHATFMT"], msg) end
    Try("ChatFormat.Enable", FS.ChatFormat.Enable)
    Try("ChatFormat.Disable", FS.ChatFormat.Disable)
end

local function b5dFlush()
    local timers = __timers
    __timers = {}
    for _, fn in ipairs(timers) do pcall(fn) end
end

-- Every stock frame the three modules may touch is watched, plus the ones the action bar modules do (the deck and the console
-- keys stand beside the two modules). `opts.db` seeds the saved store, `opts.combat` boots in a fight.
local function b5dWorld(off, opts)
    opts = opts or {}
    local watch = {}
    for _, module in pairs(B5B) do
        for _, name in ipairs(module.blizzard) do watch[#watch + 1] = name end
    end
    for _, module in pairs(B5D) do
        for _, name in ipairs(module.blizzard) do watch[#watch + 1] = name end
    end
    watch[#watch + 1] = "EditModeManagerFrame"
    Boot({ off = off, watch = watch, db = opts.db, noRegen = opts.combat,
        pre = function()
            b5bStubs(); b5dStubs(); __combat = opts.combat or false
            if opts.pre then opts.pre() end
            if opts.preDb then ForeverSTUwaveDB = opts.preDb end   -- a client that hands the saved store over before the files load
        end })
    for _, ev in ipairs(B5D_EVENTS) do Fire(unpack(ev)) end
    b5dFlush()
    if not opts.noPoke then b5dPoke() end
    b5dFlush()
    if opts.beforeRegen then opts.beforeRegen() end
    __combat = false
    Fire("PLAYER_REGEN_ENABLED")
    b5dFlush()
end

local function b5dClean(key)
    for _, f in ipairs(B5D[key].files) do loaded(f) end
end

local function b5dNotBuilt(key)
    local module = B5D[key]
    eq(FS.ModuleSwitch.On(key), false, key .. " switch")
    eq(FS.ModuleSwitch.Built(key), false, key .. " built nothing")
    for _, f in ipairs(module.files) do eq(BuiltBy(f), 0, f .. " made no frame after the files loaded") end
    for _, name in ipairs(module.named) do no(MadeNamed(name), name .. " exists") end
    for _, f in ipairs(module.files) do
        for _, name in ipairs(module.blizzard) do eq(TouchesOn(name, f), "", name .. " untouched by " .. f) end
        eq(TouchesOn("hooksecurefunc", f), "", f .. " hooked nothing")
    end
end

local function b5dBuilt(key)
    local module = B5D[key]
    eq(FS.ModuleSwitch.On(key), true, key .. " switch")
    eq(FS.ModuleSwitch.Built(key), true, key .. " built")
    for _, name in ipairs(module.named) do yes(MadeNamed(name), name .. " exists") end
end

-- the events the frames made by a file listen to ("" when none)
local function b5dListening(file)
    local out = {}
    for _, f in ipairs(__evFrames) do
        if f._madeBy and f._madeBy[file] then
            for event in pairs(f._events) do out[#out + 1] = event end
        end
    end
    table.sort(out)
    return table.concat(out, ",")
end

-- ---- chat ----

function T.chat_off_builds_nothing_and_leaves_the_stock_chat_alone()
    b5dWorld({ "m.chat" })
    b5dClean("m.chat")
    b5dNotBuilt("m.chat")
    for _, name in ipairs(B5D["m.chat"].blizzard) do eq(TouchesOn(name), "", name .. " untouched by anything") end
    eq(TouchesOn("EditModeManagerFrame", CHAT_STATE_FILE), "", "no Edit Mode hook")
    eq(FS.chatTerminal, nil, "no terminal frame")
    eq(FS.Chat.termPanel, nil)
    eq(#__pokeErrors, 0, "every way into the module answered without an error: " .. table.concat(__pokeErrors, " | "))
end

function T.chat_off_changes_no_global_and_registers_no_filter_of_the_games()
    b5dWorld({ "m.chat" })
    eq(#__filterCalls, 0, "no message filter added or removed: " .. table.concat(__filterCalls, ","))
    eq(#__chatCalls, 0, "no stock chat function called: " .. table.concat(__chatCalls, ","))
    for _, name in ipairs(B5D_CHAT_FILTERS) do eq(_G[name], __chatOriginals[name], name .. " is still the game's own") end
    eq(_G.CHAT_SAY_GET, __chatOriginals.SAY, "the say format is the game's")
    eq(ChatTypeInfo.SAY.colorNameByClass, false, "the class colour flag was not written")
end

function T.chat_off_writes_none_of_its_saved_state()
    b5dWorld({ "m.chat" })
    local db = ForeverSTUwaveDB
    for _, key in ipairs({ "chatSeatLog", "chatSeatLogPrev", "chatSelectedTab", "labelsAtApply", "chatWindowState", "chatLevels", "chatFormat" }) do
        eq(db[key], nil, key .. " written")
    end
    eq(FS.Chat.windowState, "normal", "the window state never left normal")
end

function T.chat_off_listens_for_nothing()
    b5dWorld({ "m.chat" })
    for _, f in ipairs(CHAT_FILES) do eq(b5dListening(f), "", f .. " listens to") end
end

function T.chat_off_keeps_the_api_defined_and_the_commands_say_so()
    b5dWorld({ "m.chat" }, { noPoke = true })
    local Chat = FS.Chat
    eq(type(Chat), "table"); eq(type(Chat.SIZE), "table"); eq(type(Chat.BG), "table")
    for _, fn in ipairs({ "SetSize", "GetSize", "SyncSize", "ApplyWindowState", "ToggleWindowState", "ApplyDockState",
        "ReassertPrimaryChat", "SeatPrimaryChat", "ApplyAllFontSizes", "ApplyBackground", "PlaceTermBarTooltip" }) do
        eq(type(Chat[fn]), "function", "Chat." .. fn)
    end
    eq(type(FS.ChatFormat), "table"); eq(type(FS.ChatFormat.BAND_SPEC), "table"); eq(type(FS.ChatFormat.Enable), "function")
    eq(FS.ChatFormat.IsApplied(), false)
    eq(type(ForeverSTUwave_CycleChatTab), "function")
    __printed = {}
    SlashCmdList["FSCHAT"]("")
    yes(#__printed > 0 and __printed[#__printed]:find("module is off", 1, true), "/fschat says the module is off")
    __printed = {}
    SlashCmdList["FSCHATFMT"]("on")
    yes(#__printed > 0 and __printed[#__printed]:find("module is off", 1, true), "/fschatfmt says the module is off")
    eq(FS.ChatFormat.IsApplied(), false, "and nothing was applied")
end

function T.chat_off_the_size_the_page_writes_does_not_reseat_the_stock_window()
    b5dWorld({ "m.chat" }, { noPoke = true })
    yes(FS.Config.Set("chat.w", 640) ~= false, "the setting still saves")
    eq(FS.Config.Get("chat.w"), 640)
    eq(TouchesOn("ChatFrame1"), "", "the stock window was not moved")
    eq(ErrorsFrom(CHAT_STATE_FILE), "")
end

function T.chat_off_the_layout_editor_has_no_chat_handle_and_the_console_has_no_chat_key()
    b5dWorld({ "m.chat" }, { noPoke = true })
    local LE = FS.LayoutEdit
    eq(type(LE), "table")
    yes(LE.Enter(), "the editor opens")
    eq(LE.GetHandle("chat"), nil, "no chat handle")
    LE.Exit()
    local keys = FS.ConsoleKeys
    yes(keys.IsBuilt(), "the keys are built")
    for _, k in ipairs(keys.keys) do
        if k.key == "chat" then no(k.shown, "the chat key is not drawn") end
    end
    eq(TouchesOn("ChatFrame1"), "", "the stock window untouched by the editor or the keys")
end

function T.chat_off_the_console_chat_key_does_nothing_if_asked()
    b5dWorld({ "m.chat" }, { noPoke = true })
    local k
    for _, key in ipairs(FS.ConsoleKeys.keys) do if key.key == "chat" then k = key end end
    yes(k, "the key record exists")
    eq(FS.Chat.windowState, "normal")
    local ok, err = pcall(function() k.btn._scripts.OnClick(k.btn) end)
    yes(ok, "the click answered: " .. tostring(err))
    eq(FS.Chat.windowState, "normal", "a click does not minimise a chat that is not ours")
    eq(TouchesOn("ChatFrame1"), "")
end

function T.chat_off_the_chat_settings_window_keeps_its_stock_look()
    b5dWorld({ "m.chat" })
    eq(BuiltBy(CHAT_SETTINGS_FILE), 0)
    eq(ErrorsFrom(CHAT_SETTINGS_FILE), "")
    eq(TouchesOn("ChatConfigFrame"), "")
end

function T.chat_on_builds_the_terminal_seats_the_stock_window_and_marks_itself_built()
    b5dWorld({}, { noPoke = true })
    b5dClean("m.chat")
    b5dBuilt("m.chat")
    eq(FS.chatTerminal, FS.Chat.termPanel)
    yes(TouchesOn("ChatFrame1") ~= "", "the stock window is seated and skinned")
    yes(TouchesOn("ChatFrame1", "Modules/Chat/ChatWindowState.lua") ~= "", "ChatFrame1 is hooked for the Edit Mode re-seat")
    yes(TouchesOn("GeneralDockManager", "Modules/Chat/ChatTabs.lua") ~= "", "the dock is reparented")
    yes(TouchesOn("EditModeManagerFrame", CHAT_STATE_FILE) ~= "", "UpdateLayoutInfo hooked")
    yes(TouchesOn("hooksecurefunc", "Modules/Chat/ChatTabs.lua") ~= "", "the tab selection is hooked")
    yes(b5dListening("Modules/Chat/ChatFormat.lua") ~= "", "the line format answers its events")
    yes(b5dListening("Modules/Chat/ChatSlashCommands.lua") ~= "", "the font watcher listens")
    yes(#__filterCalls > 0, "the line format registers its message filters")
end

function T.chat_on_every_way_in_answers_without_an_error()
    b5dWorld({})
    for _, f in ipairs(CHAT_FILES) do eq(ErrorsFrom(f), "", f) end
    -- the two diagnostic dumps read text colours and rects this mock client does not have; every other way in must answer
    local real = {}
    for _, line in ipairs(__pokeErrors) do
        if not line:find("/fschat levels", 1, true) and not line:find("/fschat paint", 1, true) then real[#real + 1] = line end
    end
    eq(#real, 0, table.concat(real, " | "))
end

function T.chat_on_the_window_state_still_minimises_and_restores()
    b5dWorld({}, { noPoke = true })
    local Chat = FS.Chat
    Chat.ToggleWindowState("min")
    eq(Chat.windowState, "min")
    eq(ForeverSTUwaveDB.chatWindowState, "min")
    Chat.ToggleWindowState("min")
    eq(Chat.windowState, "normal")
    eq(ForeverSTUwaveDB.chatWindowState, "normal")
end

function T.chat_on_the_size_the_page_writes_reseats_the_window()
    b5dWorld({}, { noPoke = true })
    yes(FS.Config.Set("chat.w", 640) ~= false)
    local w, h = FS.Chat.GetSize()
    eq(w, 640)
    eq(FS.Layout.chat.w, 640, "the layout entry follows the setting")
end

function T.chat_on_the_console_key_and_the_layout_editor_see_the_chat()
    b5dWorld({}, { noPoke = true })
    local keys = FS.ConsoleKeys
    local shown
    for _, k in ipairs(keys.keys) do if k.key == "chat" then shown = k.shown end end
    yes(shown, "the chat key is drawn")
end

-- The client hands the saved store over after the files load, so the window state is read when the chat starts, at
-- ADDON_LOADED, and a state saved last session is restored before the first paint.
function T.chat_on_the_saved_window_state_is_restored_at_login()
    b5dWorld({}, { db = { chatWindowState = "min" }, noPoke = true })
    eq(FS.Chat.windowState, "min", "a state saved last session is applied at login")
end

-- The console quick keys are remembered across a reload: a login, a press on every key but the tracker's own (the game keeps
-- that one), the saved store written out and read back as the client does, a second login that finds every key still off.
local function serialize(v)
    if type(v) == "table" then
        local out = {}
        for k, x in pairs(v) do out[#out + 1] = "[" .. (type(k) == "number" and tostring(k) or string.format("%q", k)) .. "]=" .. serialize(x) end
        return "{" .. table.concat(out, ",") .. "}"
    elseif type(v) == "string" then
        return string.format("%q", v)
    end
    return tostring(v)
end
local function pressKey(key)
    for _, k in ipairs(FS.ConsoleKeys.keys) do
        if k.key == key then
            local click = k.btn._scripts and k.btn._scripts.OnClick
            yes(click, key .. " key has no click")
            click(k.btn, "LeftButton")
            return
        end
    end
    error("no key " .. key)
end
-- The game's objectives tracker as the client has it: one Lua field holds the collapsed state, nothing saves it, and
-- SetCollapsed is the one call every route ends in (the header button's OnClick -> ToggleCollapsed -> SetCollapsed, the
-- game's own ForceExpand). hooksecurefunc post-hooks for real, which the rest of this harness does not need.
local trackerCalls
local function installTracker(collapsed)
    trackerCalls = {}
    WatchTree("ObjectiveTrackerFrame", { Header = { MinimizeButton = true, Background = true, Text = true }, NineSlice = true })
    local t = _G.ObjectiveTrackerFrame
    local state = collapsed == true
    rawset(t, "IsCollapsed", function() return state end)
    rawset(t, "SetCollapsed", function(_, value)
        state = value == true
        trackerCalls[#trackerCalls + 1] = state
    end)
    local watchedHook = hooksecurefunc
    hooksecurefunc = function(target, name, fn)
        local orig = type(target) == "table" and type(name) == "string" and rawget(target, name)
        if type(orig) == "function" then
            rawset(target, name, function(...) local r = orig(...); fn(...); return r end)
            return
        end
        return watchedHook(target, name, fn)
    end
end
-- what a press on the quests key does in the game: the minimise button's handler toggles the container
local function pressQuestsKey()
    local t = _G.ObjectiveTrackerFrame
    t:SetCollapsed(not t:IsCollapsed())
end
local function trackerCollapsed() return _G.ObjectiveTrackerFrame:IsCollapsed() end
local function keyIsOn(key)
    for _, k in ipairs(FS.ConsoleKeys.keys) do
        if k.key == key then return k.on end
    end
end

-- A fresh client over the saved store, as /reload does: what the client wrote is read back, the old world is gone, the files
-- load with NO saved table, and the table is handed over at ADDON_LOADED.
local function reload(opts)
    opts = opts or {}
    local saved = load("return " .. serialize(ForeverSTUwaveDB))()
    FS = {}
    __evFrames = {}
    __errors = {}
    ForeverSTUwaveDB = nil
    local want = opts.pre
    opts.pre = function() installTracker(opts.trackerCollapsed) if want then want() end end
    opts.db = saved
    opts.noPoke = true
    b5dWorld({}, opts)
    return saved
end

function T.console_keys_stay_off_across_a_reload()
    b5dWorld({}, { noPoke = true, pre = function() installTracker(false) end })
    local PRESS = { "you", "next", "shard", "buff", "tgt", "dot", "prc", "party", "chat" }
    for _, key in ipairs(PRESS) do pressKey(key) end
    pressQuestsKey()
    for _, key in ipairs(PRESS) do
        no(FS.ConsoleKeys.keys and FS.Gunsight.IsPieceOn(key) or false, key .. " is off after its press")
    end
    eq(FS.Chat.windowState, "min", "the chat key minimised the chat")
    yes(trackerCollapsed(), "the quests key collapsed the tracker")
    local oldChat = FS.Chat

    -- the next login: a fresh client, the game's tracker back to its default (expanded), the saved store handed over after the files load
    reload({ trackerCollapsed = false })
    yes(FS.Chat ~= oldChat, "the second login is a fresh client")
    eq(ForeverSTUwaveDB.profiles.Default.settings["gunsight.pieces.you"], false, "the saved store reached the second login")
    for _, key in ipairs({ "you", "next", "shard", "buff", "tgt", "dot", "prc" }) do
        no(FS.Gunsight.IsPieceOn(key), key .. " piece came back on after the reload")
    end
    no(FS.PartyFrames.IsShown(), "the party frames came back on after the reload")
    eq(FS.Chat.windowState, "min", "the chat window came back out of the minimised state after the reload")
    yes(trackerCollapsed(), "the quests tracker came back collapsed after the reload")
    no(keyIsOn("quests"), "the quests key reads off for a collapsed tracker")
end

function T.quests_key_saves_the_tracker_state_per_profile_and_puts_it_back_at_login()
    b5dWorld({}, { noPoke = true, pre = function() installTracker(false) end })
    eq(#trackerCalls, 0, "an expanded tracker with nothing saved is never touched")
    pressQuestsKey()
    eq(ForeverSTUwaveDB.profiles.Default.settings["tracker.collapsed"], true, "collapsing saves the state in the profile")
    pressQuestsKey()
    eq(ForeverSTUwaveDB.profiles.Default.settings["tracker.collapsed"], nil, "expanding stores nothing (the default)")
    pressQuestsKey()

    reload({ trackerCollapsed = false })
    yes(trackerCollapsed(), "collapsed again after the reload")
    eq(#trackerCalls, 1, "one SetCollapsed, out of combat")
    eq(trackerCalls[1], true)
    yes(FS.ModuleSwitch.Built("m.track"), "the tracker skin followed it")
    eq(#__errors, 0, table.concat(__errors, " | "))

    -- the player expands it, reloads: it stays expanded, and nothing calls the game's tracker
    pressQuestsKey()
    eq(ForeverSTUwaveDB.profiles.Default.settings["tracker.collapsed"], nil)
    reload({ trackerCollapsed = false })
    no(trackerCollapsed(), "expanded after the reload")
    eq(#trackerCalls, 0, "no call at all for an expanded tracker")
end

function T.quests_key_state_is_not_overwritten_by_the_game_before_the_first_restore()
    -- a saved collapsed state, a login in a fight: nothing is touched until the fight ends, and the game's own
    -- SetCollapsed(false) in between saves nothing
    b5dWorld({}, { noPoke = true, db = { profiles = { Default = { settings = { ["tracker.collapsed"] = true }, layout = { v = 1, frames = {} } } } },
        pre = function() installTracker(false) end, combat = true,
        beforeRegen = function()
            eq(#trackerCalls, 0, "nothing touched in the fight")
            _G.ObjectiveTrackerFrame:SetCollapsed(false)
            eq(ForeverSTUwaveDB.profiles.Default.settings["tracker.collapsed"], true, "the game's login state did not overwrite the saved one")
        end })
    yes(trackerCollapsed(), "restored when the fight ended")
end

function T.quests_key_follows_a_profile_switch_and_the_tracker_switch_off_leaves_it_alone()
    b5dWorld({}, { noPoke = true, pre = function() installTracker(false) end })
    pressQuestsKey()
    yes(FS.Config.NewProfile("Other"))
    yes(FS.Config.SetActiveProfile("Other"))
    no(trackerCollapsed(), "another profile, another state: expanded")
    pressQuestsKey()
    eq(ForeverSTUwaveDB.profiles.Other.settings["tracker.collapsed"], true)
    eq(ForeverSTUwaveDB.profiles.Default.settings["tracker.collapsed"], true)
    yes(FS.Config.SetActiveProfile("Default"))
    yes(trackerCollapsed())
    FS.Config.ResetProfile()
    no(trackerCollapsed(), "a reset profile holds the default, expanded")

    -- Quest tracker module off: no hook, no restore, no write
    FS = {}; __evFrames = {}; __errors = {}; ForeverSTUwaveDB = nil
    b5dWorld({ "m.track" }, { noPoke = true, db = { profiles = { Default = { settings = { ["tracker.collapsed"] = true }, layout = { v = 1, frames = {} } } } },
        pre = function() installTracker(false) end })
    eq(#trackerCalls, 0, "the module is off: the game's tracker is not touched")
    pressQuestsKey()
    eq(ForeverSTUwaveDB.profiles.Default.settings["tracker.collapsed"], true, "and nothing is saved")
end

-- The saved tab of the chat is read at the first dock pass (after the table arrived), not at file load.
function T.chat_on_the_selected_tab_and_the_comms_default_read_the_saved_table_at_login()
    b5dWorld({}, { noPoke = true, db = { chatSelectedTab = 3 } })
    eq(FS.Chat.pendingDefaultComms, false, "a saved tab means the comms default is not forced")
    eq(FS.Chat.pendingSelectedTab, nil, "the saved tab was consumed by the first dock pass")
    b5dWorld({}, { noPoke = true })
    eq(FS.Chat.pendingDefaultComms, nil, "no saved tab: the comms default ran in the first dock pass and cleared itself")
end

-- The saved store reaches the addon at ADDON_LOADED, after every file ran. A saved global read while the files load is
-- always nil in the client, and a Config.Get read then answers the default, never the saved value. Every read below is
-- either guarded and re-read at login or is a write guard whose result the client replaces; a new one fails this row.
local LOAD_READS_OK = {
    ["global ForeverSTUwaveErrorLog at Core/ErrorLog.lua:35"] = "the log is wiped at ADDON_LOADED (see the comment there)",
    ["global ForeverSTUwaveCharDB at Core/Role.lua:205"] = "a role asked for while the files load answers the default; Role loads the pick again at PLAYER_LOGIN",
    ["global ForeverSTUwaveDB at Core/Role.lua:194"] = "the same Role read: AccountTable answers nil without the table, and Role loads again at PLAYER_LOGIN",
    ["global ForeverSTUwaveDB at Core/FrameHelpers.lua:293"] = "an event noted while the files load waits (pendingUnknown) until the table exists",
    ["Config.Get(icons.microstyle)"] = "MicroBars re-reads it at PLAYER_LOGIN and on change",
    ["Config.Get(skins.damageMeterRows)"] = "DamageMeter re-reads it at PLAYER_LOGIN and on change",
}
function T.no_saved_global_or_setting_is_read_while_the_files_load()
    local hits = {}
    local function where()
        local out = {}
        for line in debug.traceback("", 3):gmatch("[^\n]+") do
            local f, n = line:match("([%w_/%.]+%.lua):(%d+):")
            if f and not f:find("Core/Config.lua", 1, true) then out[#out + 1] = f .. ":" .. n end
            if #out >= 2 then break end
        end
        return out
    end
    -- A name a file assigns while the files load (a write guard, `X = X or {}`) is kept off the real globals, so a LATER
    -- read in another file is still a read of nothing, as in the client where the table does not exist yet.
    local shadow = {}
    local function isSaved(k)
        return type(k) == "string" and k:find("^ForeverSTUwave")
            and (k:find("DB$") or k == "ForeverSTUwaveErrorLog" or k == "ForeverSTUwaveExport")
    end
    setmetatable(_G, {
        __index = function(_, k)
            if __phase == "load" and isSaved(k) then
                local at = where()
                hits[#hits + 1] = { text = "global " .. k .. " at " .. table.concat(at, " <- "), key = "global " .. k .. " at " .. (at[1] or "?") }
                return shadow[k]
            end
        end,
        __newindex = function(t, k, v)
            local source = debug.getinfo(2, "S").source
            if __phase == "load" and isSaved(k) and source:sub(1, 1) == "@" then shadow[k] = v else rawset(t, k, v) end
        end,
    })
    local realLoad = __load
    __load = function(path, src)
        local r = realLoad(path, src)
        local C = FS.Config
        if C and not C.__probed then
            C.__probed = true
            for _, name in ipairs({ "Get", "IsStored" }) do
                local fn = C[name]
                C[name] = function(key, ...)
                    if __phase == "load" then
                        hits[#hits + 1] = { text = "Config." .. name .. "(" .. tostring(key) .. ") at " .. table.concat(where(), " <- "),
                            key = "Config." .. name .. "(" .. tostring(key) .. ")" }
                    end
                    return fn(key, ...)
                end
            end
        end
        return r
    end
    b5dWorld({}, { noPoke = true })
    __load = realLoad
    setmetatable(_G, nil)
    local seen, list = {}, {}
    for _, h in ipairs(hits) do
        local ok = LOAD_READS_OK[h.key] or LOAD_READS_OK[h.key:gsub("^Config%.%w+", "Config.Get")]
        -- a Degrade line written while the files load (a missing game API) creates the table the client then replaces
        if h.text:find("Core/ErrorLog.lua:7", 1, true) then ok = true end
        if not ok and not seen[h.text] then seen[h.text] = true; list[#list + 1] = h.text end
    end
    eq(#list, 0, "read while the files load: " .. table.concat(list, " ;; "))
end

-- Nothing the addon does at login may overwrite what the last session saved. A session that touched every switch, setting and
-- state the addon stores is written out and read back; a second login with no player input must leave every saved value
-- as it was (the diagnostic logs are rewritten each session by design).
local LOGIN_MAY_REWRITE = { degradeLog = true, boot = true, bugreports = true, recon = true, inspect = true, fsprobe = true,
    fscheck = true, charTiming = true, allocOwners = true, allocSample = true, minimapSeatLog = true, minimapSeatLogPrev = true,
    minimapSeatLogFirst = true, chatSeatLog = true, chatSeatLogPrev = true, combinedBagsTrace = true, fontProbe = true,
    taintScan = true, hitch = true, inspectSkins = true, labelsAtApply = true, promptIdle = true, buffTabEngine = true,
    totemPresetState = true, questTimerState = true, unknownEvents = true, tt = true, p2 = true, profileLabels = true, taintLogCVar = true,
    gold = true,   -- the gold ledger is today's purse by design
    meterFights = true }   -- counts the logins: a fight's id is only good for the login it was made in
local function diffTables(a, b, path, out)
    for k, v in pairs(a) do
        local here = path .. "." .. tostring(k)
        if type(v) == "table" and type(b[k]) == "table" then diffTables(v, b[k], here, out)
        elseif b[k] ~= v then out[#out + 1] = here .. ": saved " .. tostring(v) .. " now " .. tostring(b[k]) end
    end
end
function T.a_login_with_no_input_rewrites_none_of_the_saved_player_state()
    b5dWorld({}, { noPoke = true, pre = function() installTracker(false) end })
    local Config = FS.Config
    for key, value in pairs({ ["tracker.w"] = 300, ["tracker.alpha"] = 70, ["chat.w"] = 640, ["chat.bgAlpha"] = 40, ["bars.party.w"] = 160 }) do
        Config.Set(key, value)
    end
    for _, key in ipairs({ "you", "next", "prc" }) do pressKey(key) end
    pressQuestsKey()
    pressKey("chat")
    local db = ForeverSTUwaveDB
    db.xpVariant = 2; db.consoleEnabled = false; db.minimapTrayOpen = true; db.chatFontSize = 15; db.chatLevels = true
    db.totemPicks = { ["Player-1"] = { earth = { id = 8075, name = "x" } } }
    db.gold = { ["Player-1"] = { copper = 5 } }
    Config.NewProfile("Other"); Config.SetActiveProfile("Other"); Config.Set("tracker.alpha", 50); Config.SetActiveProfile("Default")
    local saved = load("return " .. serialize(ForeverSTUwaveDB))()
    reload({ trackerCollapsed = false })
    local out = {}
    local now = ForeverSTUwaveDB
    for k, v in pairs(saved) do
        if not LOGIN_MAY_REWRITE[k] then
            if type(v) == "table" and type(now[k]) == "table" then diffTables(v, now[k], k, out)
            elseif now[k] ~= v then out[#out + 1] = k .. ": saved " .. tostring(v) .. " now " .. tostring(now[k]) end
        end
    end
    table.sort(out)
    eq(#out, 0, "rewritten at login: " .. table.concat(out, " ;; "))
end

function T.chat_on_in_a_fight_waits_for_the_fight_to_end()
    b5dWorld({}, { combat = true, noPoke = true, beforeRegen = function()
        eq(FS.ModuleSwitch.Built("m.chat"), false, "not built while the fight lasts")
    end })
    eq(FS.ModuleSwitch.Built("m.chat"), true, "built once the fight ended")
end

function T.chat_off_in_a_fight_waits_for_nothing()
    b5dWorld({ "m.chat" }, { combat = true })
    for _, f in ipairs(CHAT_FILES) do eq(b5dListening(f), "", f .. " listens to") end
    eq(FS.ModuleSwitch.Built("m.chat"), false)
    eq(TouchesOn("ChatFrame1"), "")
end

-- ---- data bar and XP bar ----

function T.data_bar_off_builds_neither_bar_and_leaves_the_stock_tracking_bars_alone()
    b5dWorld({ "m.data" })
    b5dClean("m.data")
    b5dNotBuilt("m.data")
    eq(FS.dataBar, nil, "no data bar")
    eq(TouchesOn("StatusTrackingBarManager"), "", "the stock bar is the game's")
    eq(ErrorsFrom(DECK_FILE), "")
end

function T.data_bar_off_listens_for_nothing_and_keeps_its_tables_and_commands()
    b5dWorld({ "m.data" })
    eq(b5dListening(DATABAR_FILE), "", "DataBar.lua listens to")
    eq(b5dListening(XPBAR_FILE), "", "XPBar.lua listens to")
    eq(type(FS.DataBarSegments), "table", "the config page reads these")
    eq(type(FS.xpVariants), "table")
    __printed = {}
    SlashCmdList["FSXP"]("2")
    yes(#__printed > 0 and __printed[#__printed]:find("module is off", 1, true), "/fsxp says the module is off")
    eq(ForeverSTUwaveDB.xpVariant, nil, "the look was not saved for a bar that is not drawn")
end

function T.data_bar_on_builds_both_bars_hides_the_stock_ones_and_marks_itself_built()
    b5dWorld({})
    b5dClean("m.data")
    b5dBuilt("m.data")
    yes(FS.dataBar ~= nil)
    for _, name in ipairs(B5D["m.data"].blizzard) do
        yes(TouchesOn(name, XPBAR_FILE) ~= "", name .. " hidden by the XP bar")
    end
    local dataBar, xpBar = _G.ForeverSTUwaveDataBar, _G.ForeverSTUwaveXPBar
    eq(dataBar._h + xpBar._h, 32, "today's stack: the data bar 20 plus the XP bar 12")
    local p = xpBar._points[1]
    eq(p[2], dataBar, "the XP bar stands on the data bar")
    eq(p[3], "TOP")
end

-- ---- the deck stays where it is ----

local function b5dDeckPoint()
    local points = FS.Deck.frame._points
    return points[#points]
end

function T.the_deck_stands_on_the_xp_bar_with_the_data_bar_on()
    b5dWorld({})
    local p = b5dDeckPoint()
    eq(p[1], "BOTTOMRIGHT")
    eq(p[2], _G.ForeverSTUwaveXPBar, "the chassis is anchored to the XP bar")
    eq(p[3], "TOPRIGHT")
    for _, line in ipairs(__printed) do no(line:find("control deck", 1, true), "the deck reported a problem: " .. line) end
end

function T.the_deck_keeps_its_screen_seat_with_the_data_bar_off()
    b5dWorld({ "m.data" })
    local p = b5dDeckPoint()
    eq(p[1], "BOTTOMRIGHT")
    eq(p[2], UIParent, "no strip to stand on: the chassis is anchored to the screen")
    eq(p[3], "BOTTOMRIGHT")
    eq(p[5], 32, "the same height above the screen bottom as the two bars made: 20 + 12")
    yes(p[4] < 0, "and the same distance from the right edge")
    for _, line in ipairs(__printed) do no(line:find("control deck", 1, true), "the deck reported a problem: " .. line) end
end

function T.the_deck_seat_is_the_same_spot_on_and_off_for_the_saved_xp_look()
    local db = { xpVariant = 3 }
    b5dWorld({ "m.data" }, { db = db })
    local off = b5dDeckPoint()
    eq(FS.xpVariants[3].barHeight, 16)
    eq(off[5], 36, "20 + the saved look's 16")
end

function T.the_deck_stands_on_the_xp_bar_of_the_saved_look_with_the_data_bar_on()
    b5dWorld({}, { db = { xpVariant = 3 } })
    eq(_G.ForeverSTUwaveDataBar._h + _G.ForeverSTUwaveXPBar._h, 36, "20 + 16")
    eq(b5dDeckPoint()[2], _G.ForeverSTUwaveXPBar)
end

-- ---- pairs and the whole set ----

function T.chat_and_the_data_bar_off_together_load_and_run_clean()
    b5dWorld({ "m.chat", "m.data" })
    for _, key in ipairs({ "m.chat", "m.data" }) do b5dClean(key); b5dNotBuilt(key) end
    eq(#__pokeErrors, 0, table.concat(__pokeErrors, " | "))
end

function T.the_data_bar_off_leaves_chat_on_and_the_other_way_round()
    b5dWorld({ "m.data" })
    b5dBuilt("m.chat")
    b5dWorld({ "m.chat" })
    b5dBuilt("m.data")
end

-- ---- Meters: the data layer, the pick list and the windows (Modules/Meters) ---------------------------------------------------

local METER_FILES = { "Modules/Meters/MeterData.lua", "Modules/Meters/MeterMenu.lua", "Modules/Meters/MeterWindow.lua" }
local METER_BLIZZARD = { "DamageMeter", "DamageMeterSessionWindow1" }

function T.meters_off_builds_no_frame_listens_to_nothing_and_leaves_the_games_meter_alone()
    Boot({ off = { "m.meters" }, watch = METER_BLIZZARD })
    for _, f in ipairs(METER_FILES) do
        loaded(f)
        eq(BuiltBy(f), 0, f .. " made no frame after the files loaded")
    end
    eq(FS.ModuleSwitch.On("m.meters"), false)
    eq(FS.ModuleSwitch.Built("m.meters"), false, "nothing was built")
    no(MadeNamed("ForeverSTUwaveMeter1"), "no window")
    eq(type(FS.MeterData), "table", "the data API stays defined"); eq(type(FS.MeterWindow), "table", "the window API stays defined")
    eq(FS.MeterWindow.Count(), 0)
    for _, e in ipairs({ "DAMAGE_METER_COMBAT_SESSION_UPDATED", "DAMAGE_METER_CURRENT_SESSION_UPDATED", "DAMAGE_METER_RESET" }) do
        for _, f in ipairs(__evFrames) do no(f._events[e], e .. " is heard") end
    end
    for _, name in ipairs(METER_BLIZZARD) do
        for _, f in ipairs(METER_FILES) do eq(TouchesOn(name, f), "", name .. " untouched by " .. f) end
    end
end

function T.meters_on_builds_the_default_window_in_the_real_chrome_without_a_throw()
    Boot({ watch = METER_BLIZZARD })
    for _, f in ipairs(METER_FILES) do loaded(f) end
    eq(FS.ModuleSwitch.On("m.meters"), true)
    eq(FS.ModuleSwitch.Built("m.meters"), true, "built")
    yes(MadeNamed("ForeverSTUwaveMeter1"), "the default window")
    eq(FS.MeterWindow.Count(), 1)
    local win = FS.MeterWindow.Get(1)
    yes(win and win.frame, "its frame")
    -- the three states a refresh meets: nothing recorded, unavailable, a fight's worth of rows
    win:Refresh()
    FS.MeterData.Read("damage", "current"); FS.MeterData.Read("hps", "overall"); FS.MeterData.Read("deaths", 3)
    win:SetMinimized(true); win:SetMinimized(false)
    yes(FS.MeterWindow.Add({ meter = "healing" }), "a second window")
    eq(FS.MeterWindow.Count(), 2)
    eq(FS.MeterWindow.Close(2), true)
    eq(ErrorsFrom("Modules/Meters/"), "", "no error from the Meters files")
    for _, name in ipairs(METER_BLIZZARD) do
        for _, f in ipairs(METER_FILES) do eq(TouchesOn(name, f), "", name .. " untouched by " .. f) end
    end
end

local ALL_KEYS = { "m.uf", "m.party", "m.raid", "m.pet", "m.cast", "m.np", "m.gs", "m.ab", "m.auras", "m.class", "m.chat",
    "m.mini", "m.bags", "m.track", "m.data", "m.skins", "m.loot", "m.meters" }

function T.all_sixteen_switches_are_registered()
    Boot({})
    local keys = FS.ModuleSwitch.Keys()
    eq(#keys, 18)
    for _, key in ipairs(ALL_KEYS) do
        local found = false
        for _, k in ipairs(keys) do if k == key then found = true end end
        yes(found, key .. " is registered")
    end
end

function T.with_all_sixteen_switches_off_nothing_is_built_and_no_module_file_raises()
    b5dWorld(ALL_KEYS)
    for _, key in ipairs(ALL_KEYS) do
        eq(FS.ModuleSwitch.On(key), false, key .. " switch")
        eq(FS.ModuleSwitch.Built(key), false, key .. " built nothing")
    end
    eq(ErrorsFrom("Modules/"), "", "a module file raised")
    eq(ErrorsFrom("Core/"), "", "a core file raised")
    for rel, err in pairs(__loadFailed) do error(rel .. " failed to load: " .. err) end
end

return T
"""

_TOC_SOURCES: dict[str, str] = {}
GATE_NAMES: list[str] = []


def toc_files() -> list[str]:
    return [ln.strip() for ln in (ADDON / "forever-stuwave.toc").read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("##") and ln.strip().endswith(".lua")]


def read_toc_file(rel: str) -> str:
    if rel not in _TOC_SOURCES:
        _TOC_SOURCES[rel] = (ADDON / rel).read_text(encoding="utf-8")
    return _TOC_SOURCES[rel]


def run_gate_checks() -> int:
    """Each gate row runs in a fresh mock client (the whole .toc loads in about 0.2 s). Returns the failure count."""
    global GATE_NAMES
    GATE_NAMES = re.findall(r"^function T\.([a-z0-9_]+)\(", GATE_CHECKS, re.M)
    failed = 0
    only = os.environ.get("GATE_ONLY")   # a substring: runs just the rows whose name holds it (while developing a row)
    for name in GATE_NAMES:
        if only and only not in name:
            continue
        try:
            lua = base.LuaRuntime(unpack_returned_tuples=True, register_eval=False)
            lua.execute(GATE_WORLD)
            lua.globals().__toc = lua.table_from(toc_files())
            lua.globals().__read = read_toc_file
            lua.globals().__skinFiles = lua.table_from([f for f in toc_files() if f.startswith("Modules/Skins/")])
            checks = lua.execute(GATE_CHECKS)
            checks[name]()
            print(f"ok    {name}")
        except LuaError as err:
            failed += 1
            print(f"FAIL  {name}: {' '.join(str(err).splitlines()[:2])[:500]}")
    return failed


# ---- python level checks ----------------------------------------------------------------------------------------------

def check_the_files_are_clean() -> list[str]:
    problems = []
    for path in (MS_FILE, MODULES_FILE):
        text = path.read_text(encoding="utf-8")
        if "\u2014" in text or "\u2013" in text:
            problems.append(f"{path.name}: an em or en dash")
        if re.search(r"\bReloadUI\s*\(", text):
            problems.append(f"{path.name}: calls ReloadUI (addon code cannot reload; the secure button does)")
        if re.search(r"\b(loadstring|setfenv)\b", text):
            problems.append(f"{path.name}: loadstring or setfenv")
        if re.search(r"\btape\b", text, re.I):
            problems.append(f"{path.name}: the word tape")
    return problems


def check_the_toc_loads_the_store_before_the_pages_that_gate_on_it() -> list[str]:
    toc = [ln.strip() for ln in (ADDON / "forever-stuwave.toc").read_text(encoding="utf-8").splitlines()
           if ln.strip() and not ln.startswith("##")]
    problems = []
    for want in ("Core/Config.lua", "Core/ModuleSwitch.lua", "Modules/Config/ConfigModules.lua"):
        if want not in toc:
            problems.append(f"{want} is not in the toc")
    if not problems:
        if toc.index("Core/Config.lua") > toc.index("Core/ModuleSwitch.lua"):
            problems.append("ModuleSwitch.lua must load after Config.lua (it reads Config.IsReadOnly)")
        gated = [t for t in toc if t.startswith("Modules/") and not t.startswith("Modules/Config/") and t != "Modules/Nameplates/Nameplates.lua"]
        late = [t for t in gated if toc.index(t) < toc.index("Core/ModuleSwitch.lua")]
        if late:
            problems.append(f"modules load before the store: {late}")
        if toc.index("Modules/Config/ConfigModules.lua") < toc.index("Modules/Config/ConfigWindow.lua"):
            problems.append("ConfigModules.lua loads before ConfigWindow.lua")
    return problems


def check_every_one_of_the_sixteen_switches_is_gated_by_a_module_file() -> list[str]:
    """No power button may be a dead one: each key is read by module code (not only the store, the layout editor or a config
    page), and a module that builds (every one but the live nameplates) says so with MarkBuilt."""
    rows = re.findall(r'\{\s*"(m\.[a-z]+)"\s*,\s*"[^"]*"\s*,\s*"[a-z]+"\s*(,\s*true)?\s*\}', MS_FILE.read_text(encoding="utf-8"))
    problems = []
    if len(rows) != 18:
        return [f"expected the eighteen definitions in ModuleSwitch.lua (the prototype's sixteen, Loot and Meters), found {len(rows)}"]
    files = [f for f in toc_files() if f not in ("Core/ModuleSwitch.lua", "Core/LayoutEdit.lua") and not f.startswith("Modules/Config/")]
    for key, live in rows:
        readers = [f for f in files if f'"{key}"' in read_toc_file(f)]
        if not readers:
            problems.append(f"{key}: no module file reads the switch")
            continue
        if not live and not any(f'MarkBuilt("{key}")' in read_toc_file(f) for f in files):
            problems.append(f"{key}: no module file marks it built")
    return problems


def check_the_footer_count_reads_the_pending_switches() -> list[str]:
    src = MODULES_FILE.read_text(encoding="utf-8")
    problems = []
    if "CW.AddReloadSource" not in src or "MS.PendingKeys()" not in src:
        problems.append("ConfigModules.lua must hand MS.PendingKeys() to the footer through CW.AddReloadSource")
    return problems


def main() -> int:
    failed = run_lua_checks()
    failed += run_gate_checks()
    py_checks = [
        ("the_files_are_clean", check_the_files_are_clean),
        ("the_footer_count_reads_the_pending_switches", check_the_footer_count_reads_the_pending_switches),
        ("every_one_of_the_sixteen_switches_is_gated_by_a_module_file", check_every_one_of_the_sixteen_switches_is_gated_by_a_module_file),
        ("the_toc_loads_the_store_before_the_pages_that_gate_on_it", check_the_toc_loads_the_store_before_the_pages_that_gate_on_it),
    ]
    total = len(CHECK_NAMES) + len(GATE_NAMES) + len(py_checks)
    for name, fn in py_checks:
        try:
            problems = fn()
        except Exception as err:  # noqa: BLE001 (report the failure, keep going)
            problems = [f"{type(err).__name__}: {err}"]
        if problems:
            failed += 1
            print(f"FAIL  {name}: {'; '.join(problems)[:600]}")
        else:
            print(f"ok    {name}")
    print(f"{total - failed}/{total} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
