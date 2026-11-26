#!/usr/bin/env python3
"""Runs BarLayout.lua, BarFade.lua and the free layout half of ActionBars.lua headless over the action bar harness's mock
WoW API (tools/actionbars-harness.py supplies `boot` and the mock).

Pins: the defaults and clamps of a bar, the geometry (dims, seats, zones), the alpha rule, the four presets, the hub-on
default being untouched (no extra bars built, nothing seated by the free layout), the free layout seating and its
combat deferral, bars 7 and 8 feature detection, the guarded ForceDetached call, the strings (no em dashes) and the toc
order.

    python3 tools/barlayout-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaError
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

ROOT = Path(__file__).resolve().parent.parent
ADDON = ROOT / "forever-stuwave"

spec = importlib.util.spec_from_file_location("actionbars_harness", ROOT / "tools" / "actionbars-harness.py")
AB = importlib.util.module_from_spec(spec)
sys.modules["actionbars_harness"] = AB
spec.loader.exec_module(AB)

# The mock Config lacks what BarLayout reads (IsStored, OnAnyChange, OnProfileChange); the cursor and timers too.
PRELUDE = r"""
do
    local store = {}
    local base = FS.Config
    local rawGet, rawSet = base.Get, base.Set
    base.IsStored = function(key) return rawGet(key) ~= nil and store[key] ~= nil end
    base.Set = function(key, value)
        store[key] = value
        return rawSet(key, value)
    end
    local any = {}
    base.OnAnyChange = function(fn) any[#any + 1] = fn end
    local set = base.Set
    base.Set = function(key, value)
        local r = set(key, value)
        for _, fn in ipairs(any) do fn(key, value) end
        return r
    end
    base.OnProfileChange = function() end
end
__timers = {}
C_Timer = { After = function(_, fn) __timers[#__timers + 1] = fn end }
function __runTimers()
    local run = __timers
    __timers = {}
    for _, fn in ipairs(run) do fn() end
end
__cursor = { x = 0, y = 0, info = nil }
function GetCursorPosition() return __cursor.x, __cursor.y end
function GetCursorInfo() return __cursor.info end
"""

EXTRA = ("Modules/ActionBars/BarLayout.lua", "Modules/ActionBars/BarFade.lua")

CHECKS = r"""
local T = {}
local function eq(a, b, msg)
    if a ~= b then error((msg or "mismatch") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end
local function yes(v, msg) if not v then error(msg or "expected true", 2) end end
local function no(v, msg) if v then error(msg or "expected false", 2) end end
local BL = function() return FS.BarLayout end
local Cfg = function() return FS.Config end

function T.defaults_are_todays_hub_layout()
    yes(BL(), "BarLayout loaded")
    yes(BL().HubOn(), "hub is on by default")
    no(BL().Free(), "not free by default")
    for n = 1, 6 do yes(BL().Bar(n).on, "bar " .. n .. " on") end
    no(BL().Bar(7).on, "bar 7 off")
    no(BL().Bar(8).on, "bar 8 off")
    eq(BL().Bar(1).count, 12); eq(BL().Bar(1).per, 12)
    eq(BL().Bar(1).look, "cut")
    yes(BL().Bar(1).idle and BL().Bar(1).combat, "always shown")
    yes(BL().StanceShown(), "stance shown"); yes(BL().MicroShown(), "micro shown")
    yes(BL().KeysOn(), "keys on"); yes(BL().CooldownNumbersOn(), "cd numbers on")
end

function T.bar_settings_clamp()
    Cfg().Set("actionbars.bar.2.count", 99)
    eq(BL().Bar(2).count, 12, "count clamps")
    Cfg().Set("actionbars.bar.2.count", -4)
    eq(BL().Bar(2).count, 1, "count floor")
    Cfg().Set("actionbars.bar.2.size", 400)
    yes(BL().Bar(2).size <= 64, "size ceiling")
    Cfg().Set("actionbars.bar.2.look", "weird")
    eq(BL().Bar(2).look, "cut", "unknown look falls back")
    Cfg().Set("actionbars.bar.2.edge", "Z")
    eq(BL().Bar(2).edge, "B", "unknown edge falls back")
end

function T.alpha_rule()
    local cfg = { idle = true, over = false, combat = false }
    yes(BL().Wanted(cfg, false, false), "idle shows out of combat")
    no(BL().Wanted(cfg, true, false), "idle only hides in combat")
    cfg = { idle = false, over = true, combat = false }
    no(BL().Wanted(cfg, false, false), "faded at rest")
    yes(BL().Wanted(cfg, false, true), "mouseover brings it up")
    yes(BL().Wanted({ idle = false, over = false, combat = true }, true, false), "combat shows it")
    yes(BL().CanFade({ idle = true, combat = false}), "can fade")
    no(BL().CanFade({ idle = true, combat = true }), "always shown never fades")
end

function T.dims_and_offsets()
    local d = BL().Dims({ size = 36, gap = 4, plate = false, per = 12, count = 12 })
    eq(d.rows, 1); eq(d.per, 12)
    local d2 = BL().Dims({ size = 36, gap = 4, plate = false, per = 6, count = 12 })
    eq(d2.rows, 2, "two rows of six")
    local x1, y1 = BL().ButtonOffset(d2, 1)
    local x7, y7 = BL().ButtonOffset(d2, 7)
    eq(x1, x7, "button 7 starts the second row"); yes(y7 > y1, "second row is lower")
    local col = BL().Dims({ size = 36, gap = 4, plate = false, per = 1, count = 12 })
    eq(col.rows, 12, "per 1 makes a column")
end

function T.seats_stack_by_edge_and_keep_a_dragged_seat()
    local seats = BL().Seats()
    yes(seats[1] and seats[2], "bars 1 and 2 have seats")
    yes(seats[1].oy ~= seats[2].oy, "bottom bars stack")
    Cfg().Set("actionbars.bar.3.edge", "R")
    local s3 = BL().Seats()[3]
    yes(s3.ox > -200, "a right column sits at the right edge")
    Cfg().Set("actionbars.bar.3.x", -300); Cfg().Set("actionbars.bar.3.y", -500)
    local d = BL().Seats()[3]
    eq(d.ox, -300, "dragged seat wins"); eq(d.oy, -500)
    yes(BL().HasSeat(3)); BL().ClearSeat(3); no(BL().HasSeat(3))
    Cfg().Set("actionbars.bar.3.idle", false); Cfg().Set("actionbars.bar.3.over", true)
    local z = BL().Zones(BL().Seats(), 14)
    yes(z.R ~= nil, "a faded right column has a reveal zone")
    yes(z.R.right > z.R.left and z.R.top > z.R.bottom, "the zone has an area")
    eq(z.B, nil, "bottom bars that never fade have none")
end

function T.add_and_remove_bar()
    local n = BL().AddBar()
    eq(n, nil, "all six on and 7 and 8 unavailable in the mock until the client has them")
    BL().RemoveBar(4)
    no(BL().Bar(4).on, "bar 4 removed")
    eq(BL().AddBar(), 4, "the lowest off bar comes back")
    no(BL().RemoveBar(1), "bar 1 never goes")
end

function T.presets_write_the_hub_and_bars()
    for _, key in ipairs({ "low", "split", "side", "minimal" }) do
        yes(BL().ApplyPreset(key), key)
        no(BL().HubOn(), key .. " turns the hub off")
        yes(BL().Bar(1).on, key .. " keeps bar 1")
    end
    yes(BL().ApplyPreset("low"))
    eq(BL().Bar(1).look, "borderless"); eq(BL().Bar(1).size, 48)
    no(BL().Bar(2).idle, "low: bar 2 faded at rest"); yes(BL().Bar(2).combat)
    yes(BL().ApplyPreset("side"))
    eq(BL().Bar(2).per, 1, "side: a column"); eq(BL().Bar(2).edge, "R"); eq(BL().Bar(4).edge, "L")
    yes(BL().ApplyPreset("split"))
    eq(BL().Bar(1).per, 6); yes(BL().HasSeat(1) and BL().HasSeat(2), "split seats both")
    yes(BL().ApplyPreset("minimal")); eq(BL().PieceMode("pet"), "hidden")
    yes(BL().ApplyPreset("hub")); yes(BL().HubOn())
    no(BL().ApplyPreset("nope"), "unknown preset")
end

function T.hub_on_never_enters_the_free_layout()
    local ab = FS.ActionBars
    no(ab.IsFree and ab.IsFree(), "hub on is not free")
    __cursor.x, __cursor.y = 10, 10
    __runTimers()
    no(ab.IsFree and ab.IsFree(), "still not free after timers")
    eq(#(ab.Headers and ab.Headers() or {}) >= 6, true, "the six hub headers exist")
    for _, h in ipairs(ab.Headers()) do
        if h.fsId and h.fsId >= 7 then no(h:IsShown(), "extra bar " .. h.fsId .. " not drawn") end
    end
end

function T.hub_off_seats_bars_one_by_one()
    local ab = FS.ActionBars
    Cfg().Set("actionbars.hub", false)
    __runTimers()
    yes(ab.IsFree(), "free after the hub goes off")
    yes(ab.seats and ab.seats[1], "bar 1 seated")
    Cfg().Set("actionbars.hub", true)
    __runTimers()
    no(ab.IsFree(), "back to the hub")
end

function T.combat_defers_layout_changes()
    local ab = FS.ActionBars
    __combat = true
    Cfg().Set("actionbars.hub", false)
    __runTimers()
    no(ab.IsFree(), "nothing is seated in combat")
    __combat = false
    __fire_event("PLAYER_REGEN_ENABLED")
    __runTimers()
    yes(ab.IsFree(), "seated when combat ends")
end

function T.force_detached_is_guarded_and_called_once()
    local calls = {}
    FS.ClassTabs = { ForceDetached = function(on) calls[#calls + 1] = on end }
    Cfg().Set("actionbars.hub", false)
    __runTimers()
    eq(calls[#calls], true, "told the tabs the hub is off")
    Cfg().Set("actionbars.hub", true)
    __runTimers()
    eq(calls[#calls], false, "told them it is back")
end

function T.hidden_bar_alpha_only_in_combat()
    local fade = FS.BarFade
    yes(fade, "BarFade loaded")
    Cfg().Set("actionbars.hub", false)
    Cfg().Set("actionbars.bar.2.idle", false); Cfg().Set("actionbars.bar.2.over", false)
    __runTimers()
    local header
    for _, h in ipairs(FS.ActionBars.Headers()) do if h.fsId == 2 then header = h end end
    yes(header, "bar 2 header")
    fade.Settle()
    yes(header:GetAlpha() < 0.5, "bar 2 faded at rest")
    __cursor.info = "spell"
    fade.Refresh(); fade.Settle()
    eq(header:GetAlpha(), 1, "shown while something is on the cursor")
end

function T.minimal_look_is_an_option_and_the_theme_flag_makes_it_the_default()
    eq(BL().Bar(1).look, "cut", "today's look without the flag")
    Cfg().Set("actionbars.bar.1.look", "minimal")
    eq(BL().Bar(1).look, "minimal")
    Cfg().Set("actionbars.bar.1.look", "borderless")
    eq(BL().Bar(1).look, "borderless")
    Cfg().Set("actionbars.bar.1.look", nil)
    FS.Theme.minimal = true
    eq(BL().Bar(1).look, "minimal", "the Minimalist theme flips the default")
    FS.Theme.minimal = false
    eq(BL().Bar(1).look, "cut")
    BL().ApplyPreset("minimal")
    eq(BL().Bar(1).look, "minimal", "the minimal preset uses it")
end

function T.minimal_look_drops_the_glow_and_keeps_the_edge()
    Cfg().Set("actionbars.hub", false)
    Cfg().Set("actionbars.bar.1.look", "minimal")
    __runTimers()
    local b
    for _, h in ipairs(FS.ActionBars.Headers()) do
        if h.fsId == 1 then b = h.buttons[1] end
    end
    yes(b, "a bar 1 button")
    eq(b.fsLook, "minimal")
    if b.fsSkin and b.fsSkin.glow then eq(b.fsSkin.glow:GetAlpha(), 0, "glow off") end
    if b.fsBg then eq(b.fsBg:GetAlpha(), 1, "fill stays") end
end

function T.hub_off_stance_and_micro_switches()
    Cfg().Set("actionbars.stance.show", false)
    no(BL().StanceShown())
    Cfg().Set("actionbars.micro.show", false)
    no(BL().MicroShown())
end

return T
"""


def static_checks() -> list[tuple[str, str | None]]:
    out: list[tuple[str, str | None]] = []
    files = [
        "Modules/ActionBars/BarLayout.lua", "Modules/ActionBars/BarFade.lua", "Modules/ActionBars/BarEdit.lua",
        "Modules/Config/ConfigPageActionBars.lua",
    ]
    bad = [f for f in files if "—" in (ADDON / f).read_text(encoding="utf-8")]
    out.append(("no_em_dashes_in_the_new_files", f"em dash in {bad}" if bad else None))
    toc = (ADDON / "forever-stuwave.toc").read_text(encoding="utf-8").replace("\r", "").splitlines()
    order = [line.strip() for line in toc if line.strip() and not line.startswith("#")]

    def idx(name):
        for i, line in enumerate(order):
            if line.endswith(name):
                return i
        return -1

    want = [
        "Modules\\ActionBars\\ActionBars.lua", "Modules\\ActionBars\\Console.lua", "Modules\\ActionBars\\BarLayout.lua",
        "Modules\\ActionBars\\BarFade.lua",
    ]
    ids = [idx(w.replace("\\", "/")) if idx(w.replace("\\", "/")) >= 0 else idx(w) for w in want]
    ok = all(i >= 0 for i in ids) and ids == sorted(ids)
    out.append(("toc_loads_barlayout_and_barfade_after_actionbars_and_console", None if ok else f"order {ids}"))
    cfg = idx("ConfigPageActionBars.lua"), idx("ConfigPageScreen.lua")
    out.append(("toc_loads_the_action_bars_page_after_the_screen_page",
                None if cfg[0] > cfg[1] >= 0 else f"order {cfg}"))
    return out


def main() -> int:
    failed = 0
    total = 0
    lua = AB.boot(PRELUDE, EXTRA)
    lua.execute("__checks = (function() " + CHECKS.replace("local T = {}", "local T = {}", 1) + " end)()")
    names = sorted(k for k in lua.eval("__checks").keys())
    for name in names:
        total += 1
        lua = AB.boot(PRELUDE, EXTRA)
        lua.execute("__checks = (function() " + CHECKS + " end)()")
        try:
            lua.eval("__checks")[name]()
            print(f"ok    {name}")
        except LuaError as err:
            failed += 1
            print(f"FAIL  {name}: {err}")
    for name, err in static_checks():
        total += 1
        if err:
            failed += 1
            print(f"FAIL  {name}: {err}")
        else:
            print(f"ok    {name}")
    print(f"{total - failed}/{total} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
