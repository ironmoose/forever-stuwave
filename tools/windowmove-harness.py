#!/usr/bin/env python3
"""Runs the real Modules/Skins/WindowMove.lua against mock windows: drag, keep, re-seat, combat, reset. The mock is NOT the real client."""

import sys
from pathlib import Path

from lupa import LuaRuntime

SOURCE = Path(__file__).resolve().parents[1] / "forever-stuwave/Modules/Skins/WindowMove.lua"

WORLD = r"""
unpack = unpack or table.unpack
COMBAT, DOWN, CX, CY, FOCUS, PLAIN = false, false, 0, 0, nil, 0
frames, callbacks, store, defaults, profile = {}, {}, {}, {}, {}
local M = {}
M.__index = M
function CreateFrame(kind, name, parent, template)
    local f = setmetatable({ kind = kind, name = name, parent = parent, scripts = {}, events = {}, attrs = {}, refs = {}, shown = true,
        w = 300, h = 400, scale = 1, secure = template ~= nil }, M)
    frames[#frames + 1] = f
    if name then _G[name] = f end
    return f
end
function M:GetObjectType() return self.kind end
function M:GetName() return self.name end
function M:GetParent() return self.parent end
function M:IsForbidden() return false end
function M:IsProtected() return self.protected == true end
function M:IsVisible() return self.shown end
function M:Show() self.shown = true; if self.scripts.OnShow then self.scripts.OnShow(self) end end
function M:Hide() self.shown = false end
function M:SetScript(k, fn) self.scripts[k] = fn end
function M:GetScript(k) return self.scripts[k] end
function M:HookScript(k, fn) self.scripts[k] = fn end
function M:RegisterEvent(e) self.events[e] = true end
function M:UnregisterEvent(e) self.events[e] = nil end
function M:GetWidth() return self.w end
function M:GetHeight() return self.h end
function M:GetEffectiveScale() return self.scale end
function M:ClearAllPoints() self.p = nil end
function M:SetPoint(...)
    if self.protected and COMBAT then error("blocked") end
    if not SECURE then PLAIN = PLAIN + 1 end
    self.p = { ... }
end
function M:GetPoint() if self.p then return unpack(self.p, 1, 5) end end
local function at(self)
    local p, _, rp, x, y = unpack(self.p, 1, 5)
    assert(p == "TOPLEFT")
    return x, (rp == "TOPLEFT" and 1000 / self.scale or 0) + y
end
function M:GetLeft() return (at(self)) end
function M:GetTop() return (select(2, at(self))) end
function M:StopMovingOrSizing() end
function M:SetAttribute(k, v) self.attrs[k] = v end
function M:GetAttribute(k) return self.attrs[k] end
function M:SetFrameRef(k, f) assert(not COMBAT); self.refs[k] = f end
function M:GetFrameRef(k) return self.refs[k] end
function M:Execute(code)
    assert(self.secure and not COMBAT, "secure snippet in combat")
    SECURE = true
    local fn = (loadstring or load)("local self = ...; " .. code)
    local ok, err = pcall(fn, self)
    SECURE = false
    assert(ok, err)
end
function hooksecurefunc(t, k, fn)
    local old = t[k]
    t[k] = function(...) local r = { old(...) }; fn(...); return unpack(r) end
end
function InCombatLockdown() return COMBAT end
function GetMouseFoci() return { FOCUS } end
function GetCursorPosition() return CX, CY end
function IsMouseButtonDown() return DOWN end
UIParent = CreateFrame("Frame", "UIParent"); UIParent.w, UIParent.h = 2000, 1000
FS = { ControlKit = {
    Try = function(fn, ...) if type(fn) ~= "function" then return nil end local r = { pcall(fn, ...) } if r[1] then return unpack(r, 2, 6) end end,
    HookFunc = function(o, k, fn) if type(o[k]) == "function" then hooksecurefunc(o, k, fn) end end,
    TypeOf = function(o) return o:GetObjectType() end,
}, PanelSkins = { DeferCombat = function(fn) INIT = fn end, WatchAddonLoad = function(fn) LOADED = fn end },
Config = {
    RegisterDefault = function(k, v) defaults[k] = v end,
    Get = function(k) if store[k] ~= nil then return store[k] end return defaults[k] end,
    Set = function(k, v) store[k] = v; for _, fn in ipairs(callbacks[k] or {}) do fn(v) end end,
    OnChange = function(k, fn) callbacks[k] = callbacks[k] or {}; table.insert(callbacks[k], fn) end,
    OnProfileChange = function(fn) profile[#profile + 1] = fn end,
} }
function Fire(event, ...) for _, f in ipairs(frames) do if f.events[event] and f.scripts.OnEvent then f.scripts.OnEvent(f, event, ...) end end end
function Tick() for _, f in ipairs(frames) do if f.shown and f.scripts.OnUpdate then f.scripts.OnUpdate(f, 0.01) end end end
function Window(name)
    local w = CreateFrame("Frame", name, UIParent)
    w.p = { "TOPLEFT", UIParent, "TOPLEFT", 16, -100 }
    return w
end
function ClientSeats(w) w:ClearAllPoints(); w:SetPoint("TOPLEFT", "UIParent", "TOPLEFT", 16, -100) end
function Press(focus, x, y, button) FOCUS, CX, CY, DOWN = focus, x, y, true; Fire("GLOBAL_MOUSE_DOWN", button or "LeftButton") end
function Move(x, y) CX, CY = x, y; Tick() end
function Release() DOWN = false; Tick() end
function Drag(w, dx, dy) local x, y = w:GetLeft() * w.scale + 50, w:GetTop() * w.scale - 10; Press(w, x, y); Move(x + dx, y + dy); Release() end
function At(w, x, y, why)
    local l, t = w:GetLeft(), w:GetTop()
    assert(math.abs(l - x) < 0.2 and math.abs(t - y) < 0.2, (why or "place") .. ": " .. l .. "," .. t .. " not " .. x .. "," .. y)
end
vendor = Window("MerchantFrame")
map = Window("WorldMapFrame"); map.protected = true
"""

CASES = {
    "a drag by the title bar moves the window and it opens there again": """
        Drag(vendor, 200, 50); At(vendor, 216, 950)
        ClientSeats(vendor); At(vendor, 216, 950, 'the client took it back')
        assert(store['windows.places'].MerchantFrame == '216.0,950.0')""",
    "no plain anchor call is made on a window outside a fight": """
        Drag(vendor, 200, 50); assert(PLAIN == 0, 'plain SetPoint ' .. PLAIN)""",
    "a press below the title bar, on a button, on something else, or a plain click moves nothing": """
        local raw = vendor.SetPoint
        Press(vendor, 60, 800); Move(300, 700); Release()
        local b = CreateFrame('Button', nil, vendor); Press(b, 60, 890); Move(300, 700); Release()
        local o = CreateFrame('Frame', 'Other', UIParent); Press(o, 60, 890); Move(300, 700); Release()
        Press(vendor, 60, 890); Move(62, 889); Release()
        At(vendor, 16, 900); assert(not store['windows.places'] and vendor.SetPoint == raw, 'an unmoved window was hooked')""",
    "a frame inside the window passes its title bar press on": """
        local c = CreateFrame('Frame', nil, vendor); Press(c, 60, 890); Move(160, 890); Release(); At(vendor, 116, 900)""",
    "a scaled window follows the cursor one to one": """
        vendor.scale = 0.5; vendor.p[5] = -200
        Drag(vendor, 100, 0); At(vendor, 216, 1800)""",
    "the title bar cannot leave the screen": """
        Drag(vendor, 5000, 5000); At(vendor, 1940, 1000); Drag(vendor, -9000, -9000); At(vendor, -240, 26)""",
    "a fight: a plain window still moves, a protected one waits for the end": """
        Drag(map, 100, 0); At(map, 116, 900)
        COMBAT = true
        Drag(vendor, 100, 0); At(vendor, 116, 900); ClientSeats(vendor); At(vendor, 116, 900)
        Drag(map, 100, 0); At(map, 116, 900, 'moved in a fight')
        map.p = { 'TOPLEFT', UIParent, 'TOPLEFT', 16, -100 }
        COMBAT = false; Fire('PLAYER_REGEN_ENABLED'); At(map, 116, 900, 'not put back after the fight')""",
    "a fight that starts mid drag lets go of a protected window": """
        Press(map, 60, 890); Move(160, 890); COMBAT = true; Move(400, 890); At(map, 116, 900)
        assert(store['windows.places'].WorldMapFrame == '116.0,900.0')""",
    "a map filling the screen is left alone": """
        Drag(map, 100, 0); map.IsMaximized = function() return true end
        ClientSeats(map); At(map, 16, 900); Drag(map, 100, 0); At(map, 16, 900)""",
    "right click and the button put windows back": """
        Drag(vendor, 200, 50); Press(vendor, 230, 945, 'RightButton'); Release(); At(vendor, 16, 900)
        assert(FS.WindowMove.Count() == 0); ClientSeats(vendor); At(vendor, 16, 900)
        Drag(vendor, 200, 50); Drag(map, 200, 50); assert(FS.WindowMove.Count() == 2)
        FS.WindowMove.ResetAll(); At(vendor, 16, 900); At(map, 16, 900); assert(FS.WindowMove.Count() == 0)""",
    "the switch: off gives the windows back and stops the drag, on restores the places": """
        Drag(vendor, 200, 50); FS.Config.Set('windows.move', false); At(vendor, 16, 900)
        Drag(vendor, 100, 0); At(vendor, 16, 900); ClientSeats(vendor); At(vendor, 16, 900)
        FS.Config.Set('windows.move', true); At(vendor, 216, 950)""",
    "a window that loads later opens at its saved place; another profile swaps places": """
        store['windows.places'] = { MacroFrame = '500.0,600.0', Junk = 'x' }
        local m = Window('MacroFrame'); LOADED(); At(m, 500, 600)
        store['windows.places'] = {}; profile[1](); At(m, 16, 900)""",
    "a window the game drags itself is not dragged twice and its place is kept": """
        local bar = CreateFrame('Frame', nil, vendor); bar.scripts.OnDragStart = function() end
        Press(bar, 60, 890); Move(300, 890); At(vendor, 16, 900)
        vendor.p = { 'TOPLEFT', UIParent, 'TOPLEFT', 400, -300 }; vendor:StopMovingOrSizing(); Release()
        ClientSeats(vendor); At(vendor, 400, 700)""",
}


def main() -> int:
    failed = 0
    for name, body in CASES.items():
        lua = LuaRuntime(unpack_returned_tuples=True)
        try:
            lua.execute(WORLD)
            lua.eval("function(s) assert((loadstring or load)(s, 'WindowMove.lua'))('forever-stuwave', FS); INIT() end")(SOURCE.read_text())
            lua.execute(body)
            print("ok   ", name)
        except Exception as err:  # noqa: BLE001
            failed += 1
            print("FAIL ", name, "\n      ", err)
    print(f"{len(CASES) - failed}/{len(CASES)} window move checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
