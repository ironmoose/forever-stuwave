#!/usr/bin/env python3
"""Runs the real Core/TaintTrace.lua headless against a mock taint model.

The mock keeps a set of (table, key) pairs an addon wrote; `issecurevariable` answers from it, and a write made while the
mock execution is "tainted" adds to it. `hooksecurefunc` wraps a table method the way the client does (original first,
then the hook). The checks:

  * nothing is armed or hooked without an opt in, and /fstrace with no root only reports;
  * /fstrace <root> arms at once: the walk covers the root's child frames and table fields and never a frame outside the
    root (a field pointing at UIParent), and the store keeps the root for the next login;
  * a method that writes a key while tainted gives one event naming the call, the new key and its addon, the calls before
    it (the ring), and the two sweeps (at arm and at the first write) list the addon-written keys of the tree;
  * a clean write, a getter and an "fs" marker give no event; the events stop at the cap;
  * /fstrace off clears the roots, and the next login arms nothing.

    python3 tools/tainttrace-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
SRC = (HERE.parent / "forever-stuwave" / "Core" / "TaintTrace.lua").read_text(encoding="utf-8")

WORLD = r"""
tainted = {}            -- [table][key] = addon
taintedNow = false      -- the mock execution state
function issecurevariable(t, k)
    local by = tainted[t] and tainted[t][k]
    if by then return false, by end
    return true, nil
end
local function W(t, k, v)
    rawset(t, k, v)
    if taintedNow then tainted[t] = tainted[t] or {}; tainted[t][k] = "forever-stuwave"
    elseif tainted[t] then tainted[t][k] = nil end
end
Write = W
hooks = 0
function hooksecurefunc(t, m, fn)
    local orig = t[m]
    assert(type(orig) == "function", "hook on a missing method " .. tostring(m))
    hooks = hooks + 1
    rawset(t, m, function(...) local r = { orig(...) }; fn(...); return unpack(r) end)
end
function debugstack() return "stack" end
function date() return "2026-12-26 18:00:00" end
function InCombatLockdown() return false end
printed = {}
function print(s) printed[#printed + 1] = s end
SlashCmdList = {}
C_Timer = { After = function(_, fn) fn() end }
local events = {}
function CreateFrame()
    return { RegisterEvent = function(self, e) events[e] = self end,
        SetScript = function(self, _, fn) self.onEvent = fn end }
end
function Fire(e) local f = events[e]; if f then f.onEvent(f, e) end end

local function Frame(parent)
    local f = { kids = {} }
    f.GetObjectType = function() return "Frame" end
    f.GetParent = function() return parent end
    f.GetChildren = function(self) return unpack(self.kids) end
    if parent then parent.kids[#parent.kids + 1] = f end
    return f
end
UIParent = Frame(nil)
UIParent.Outside = function(self) Write(self, "outsideKey", 1) end
Map = Frame(UIParent)
Map.Scroll = Frame(Map)
Map.Border = Frame(Map)
Map.home = UIParent                       -- a field that points outside the root
Map.pools = { Acquire = function(self) Write(self, "count", 1) end }
Map.Scroll.SetZoom = function(self) Write(self, "targetScale", 2) end
Map.Scroll.GetZoom = function(self) return 1 end
Map.OnShow = function(self) self.Scroll:SetZoom() end
Map.Mark = function(self) Write(self, "fsMark", true) end
_G.Map = Map
"""


def run() -> int:
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(WORLD)
    lua.execute("ForeverSTUwaveDB = {}")
    chunk = lua.eval("function(src) return assert(loadstring(src, '=TaintTrace.lua')) end")(SRC)
    chunk("forever-stuwave", lua.eval("{}"))
    failures = []

    def check(name: str, code: str) -> None:
        try:
            lua.execute(code)
            print(f"ok    {name}")
        except Exception as exc:  # noqa: BLE001
            failures.append(name)
            print(f"FAIL  {name}: {exc}")

    check("nothing is armed without an opt in", """
        Fire('PLAYER_LOGIN')
        assert(hooks == 0, 'hooks ' .. hooks)
        SlashCmdList.FSTRACE('')
        assert(printed[#printed]:find('trace off', 1, true), printed[#printed])
        assert(hooks == 0)
    """)

    check("/fstrace <root> arms the tree, stays inside the root and keeps the root", """
        Write(Map.Border, 'seed', 1)            -- written clean, then tainted below
        taintedNow = true; Write(Map.Border, 'seed', 2); taintedNow = false
        SlashCmdList.FSTRACE('Map')
        assert(ForeverSTUwaveDB.taintTrace.roots.Map == true)
        local rec = ForeverSTUwaveDB.taintTrace.log.Map
        assert(rec and rec.hooks > 0, 'no hooks')
        taintedNow = true; UIParent:Outside(); taintedNow = false
        assert(#rec.events == 0, 'a frame outside the root was traced')
        local seen = false
        for _, line in ipairs(rec.atArm) do if line == 'Map:child2.seed=forever-stuwave' or line == 'Map.Border.seed=forever-stuwave' then seen = true end end
        assert(seen, 'arm sweep ' .. table.concat(rec.atArm, ' | '))
    """)

    check("a clean write, a getter and an fs marker give no event", """
        local rec = ForeverSTUwaveDB.taintTrace.log.Map
        Map:OnShow()
        Map.Scroll:GetZoom()
        taintedNow = true; Map:Mark(); taintedNow = false
        assert(#rec.events == 0, 'events ' .. #rec.events)
    """)

    check("a tainted write names the call, the key, the addon, the calls before it and sweeps", """
        local rec = ForeverSTUwaveDB.taintTrace.log.Map
        taintedNow = true
        Map:OnShow()
        taintedNow = false
        local ev = rec.events[1]
        assert(ev, 'no event')
        assert(ev.call:find(':SetZoom', 1, true), ev.call)
        assert(ev.keys == 'targetScale=forever-stuwave', ev.keys)
        assert(ev.ring:find('Map:OnShow', 1, true) and ev.ring:find('SetZoom', 1, true), ev.ring)
        assert(ev.stack == 'stack' and ev.combat == false)
        local found = false
        for _, line in ipairs(rec.atFirst) do if line:find('targetScale=forever-stuwave', 1, true) then found = true end end
        assert(found, 'first sweep ' .. table.concat(rec.atFirst, ' | '))
        taintedNow = true; Map.pools:Acquire(); taintedNow = false
        assert(#rec.events == 2 and rec.events[2].keys == 'count=forever-stuwave', 'pool write')
    """)

    check("the events stop at the cap", """
        local rec = ForeverSTUwaveDB.taintTrace.log.Map
        local n = #rec.events
        for i = n + 1, 40 do
            rec.events[i] = { keys = 'x' }
        end
        taintedNow = true; Write(Map.Scroll, 'targetScale', nil); Map.Scroll:SetZoom(); taintedNow = false
        assert(#rec.events == 40, 'grew past the cap ' .. #rec.events)
    """)

    check("/fstrace off clears the roots and the next login arms nothing new", """
        SlashCmdList.FSTRACE('off')
        assert(next(ForeverSTUwaveDB.taintTrace.roots) == nil)
        assert(printed[#printed]:find('trace off', 1, true))
        local before = hooks
        Fire('PLAYER_LOGIN')
        assert(hooks == before)
    """)

    total = 6
    print(f"{total - len(failures)}/{total} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(run())
