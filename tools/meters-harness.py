#!/usr/bin/env python3
"""Runs the real Modules/Meters files (data layer, menu, windows) headless in a mocked client.

The meter's numbers are SECRET in combat. Every secret in the mock is a table whose metatable throws on any comparison,
arithmetic, concatenation, index, call or tostring, and `issecretvalue` knows it, so a file that so much as compares one fails
the case. Pinned:

  * data layer: rows read from C_DamageMeter out of combat are plain and sorted (by the amount the type shows), the engine's
    order is kept as it comes whenever anything is secret (rank = index), a type, a segment (current, overall, a saved
    session) and the fight clock (our own when the engine's is secret); the game's meter being unavailable gives one honest
    row with the reason, never an empty list;
  * refresh: event driven, throttled, one OnUpdate on one frame and only while a refresh is owed; the data is read again about
    half a second after combat ends;
  * the game's own meter is hidden through its CVar, only out of combat (a change in a fight waits), and restored when the
    setting goes off; no Blizzard frame is touched;
  * the m.meters gate: switch off builds no frame, listens to nothing and touches no CVar, the API tables stay defined;
  * windows: a default Damage / Current window, any number (add, close, ids reused), kept in the profile and rebuilt from it;
    title (meter menu, segment menu, clock, minimise, close, plus), rows (rank, class icon, name, value, bar, own row pink,
    secret values only through the secret-safe setters), scroll range, the own row pinned at the bottom, the foot line, at most
    forty pooled rows; drag and resize saved; each window is a layout editor piece (Rect, Offsets, Move, Reset, inert once
    closed);
  * the Meters page's settings (the Look and Windows tabs): every key has a default that is today's look, a change applies
    live (row height and gap re-lay the rows and change how many fit, the three text sizes restyle every font, rank, class icon
    and fight clock switch off and give their room back, the window ground's opacity is its fill alpha), a saved value that is
    out of range or not a number is held to the range, a profile switch re-reads them; the numbers default (`meters.numbers`)
    is followed by every window until the window's own menu pick (kept, "both" included) overrides it; Reset positions puts
    every window back in its default seat.

    python3 tools/meters-harness.py

Exit 0 = every check passed. `python3 tools/meters-harness.py --png [DIR]` instead draws the four minimized looks (out of
combat, in combat with secret figures, in first place, alone) from the same mocked frame tree to DIR (default debug/) as
meters-min-<look>-<date>.png, to look at next to the mockup.
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaError, LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

ADDON = Path(__file__).resolve().parent.parent / "forever-stuwave"
FILES = ("Modules/Meters/MeterData.lua", "Modules/Meters/MeterMenu.lua", "Modules/Meters/MeterFights.lua", "Modules/Meters/MeterWindow.lua", "Modules/Meters/MeterMini.lua",
         "Modules/Meters/MeterTest.lua", "Modules/Meters/MeterPost.lua")
PAGE = "Modules/Config/ConfigPageMeters.lua"


def source(rel: str) -> str:
    path = ADDON / rel
    return path.read_text(encoding="utf-8") if path.exists() else ""


MOCK = r"""
jit.off()
SlashCmdList = {}
-- the gear's line `text`: its value, or clicked until it shows `want`
function Gear(win, text, want)
    local Menu = FS.MeterMenu
    Click(win.ui.gear)
    local value
    for _ = 1, 6 do
        local at
        for i, it in ipairs(Menu.Items()) do if it.text == text then at, value = i, it.value or true end end
        if want == nil or value == want then break end
        if not at then error("no line " .. text) end
        Menu.Choose(at)
        if not Menu.IsOpen() then return value end
    end
    Menu.Close()
    if want and value ~= want then error(text .. " never shows " .. want) end
    return value
end

-- ---- secret values: any use but passing them on throws ---------------------------------------------------------------
local SECRET_MT = {}
for _, op in ipairs({ "lt", "le", "add", "sub", "mul", "div", "mod", "pow", "unm", "concat", "len", "call", "index", "newindex", "tostring", "eq" }) do
    SECRET_MT["__" .. op] = function() error("a secret value was used in " .. op, 2) end
end
function Secret() return setmetatable({}, SECRET_MT) end
function issecretvalue(v) return getmetatable(v) == SECRET_MT end

UIW, UIH = 1920, 1080

-- ---- frames -----------------------------------------------------------------------------------------------------------
__frames = {}
local NOOP = function() end
local Obj = {}
Obj.__index = function(t, k)
    local m = rawget(Obj, k)
    if m ~= nil then return m end
    if type(k) == "string" and k:find("^%u") then return NOOP end
    return nil
end

local function Make(kind, parent)
    local o = setmetatable({ kind = kind, parent = parent, w = 0, h = 0, pts = {}, scripts = {}, hooks = {}, ev = {}, shown = true,
        kids = {}, regions = {}, alpha = 1 }, Obj)
    if parent and parent.kids then parent.kids[#parent.kids + 1] = o end
    return o
end

function Obj:SetPoint(point, rel, relPoint, x, y)
    if type(rel) ~= "table" then rel, relPoint, x, y = self.parent or UIParent, rel, relPoint, x end
    if type(relPoint) == "number" then x, y, relPoint = relPoint, x, nil end
    self.pts[#self.pts + 1] = { point = point, rel = rel, relPoint = relPoint or point, x = x or 0, y = y or 0 }
end
function Obj:ClearAllPoints() self.pts = {} end
function Obj:SetAllPoints(rel) self.pts = { { point = "TOPLEFT", rel = rel or self.parent, relPoint = "TOPLEFT", x = 0, y = 0 },
    { point = "BOTTOMRIGHT", rel = rel or self.parent, relPoint = "BOTTOMRIGHT", x = 0, y = 0 } }; self.allPoints = true end
function Obj:GetNumPoints() return #self.pts end
function Obj:GetPoint(i) local p = self.pts[i or 1]; if p then return p.point, p.rel, p.relPoint, p.x, p.y end end
function Obj:SetSize(w, h) self.w, self.h = w, h end
function Obj:SetWidth(w) self.w = w end
function Obj:SetHeight(h) self.h = h end
function Obj:GetWidth() return self.w end
function Obj:GetHeight() return self.h end

local Rect
function Rect(f)
    if f == UIParent then return 0, UIH, UIW, 0 end
    local p = f.pts[1]
    if not p or not p.rel then return nil end
    local L, T, R, B = Rect(p.rel)
    if not L then return nil end
    local ax = p.relPoint:find("LEFT") and L or p.relPoint:find("RIGHT") and R or (L + R) / 2
    local ay = p.relPoint:find("BOTTOM") and B or p.relPoint:find("TOP") and T or (T + B) / 2
    local x, y = ax + p.x, ay + p.y
    local fx = p.point:find("LEFT") and 0 or p.point:find("RIGHT") and f.w or f.w / 2
    local fy = p.point:find("BOTTOM") and 0 or p.point:find("TOP") and f.h or f.h / 2
    local left, bottom = x - fx, y - fy
    return left, bottom + f.h, left + f.w, bottom
end
function Obj:GetLeft() local l = Rect(self); return l end
function Obj:GetTop() local _, t = Rect(self); return t end
function Obj:GetRight() local _, _, r = Rect(self); return r end
function Obj:GetBottom() local _, _, _, b = Rect(self); return b end

function Obj:SetScript(name, fn) self.scripts[name] = fn end
function Obj:GetScript(name) return self.scripts[name] end
function Obj:HookScript(name, fn) self.hooks[name] = self.hooks[name] or {}; table.insert(self.hooks[name], fn) end
function Obj:RegisterEvent(e) self.ev[e] = true end
function Obj:RegisterUnitEvent(e) self.ev[e] = true end
function Obj:UnregisterEvent(e) self.ev[e] = nil end
function Obj:UnregisterAllEvents() self.ev = {} end
function Obj:Show() self.shown = true; if self.scripts.OnShow then self.scripts.OnShow(self) end end
function Obj:Hide() self.shown = false; if self.scripts.OnHide then self.scripts.OnHide(self) end end
function Obj:SetShown(v) if v then self:Show() else self:Hide() end end
function Obj:IsShown() return self.shown end
function Obj:IsVisible()
    local f = self
    while f do
        if not f.shown then return false end
        f = f.parent
    end
    return true
end
function Obj:SetAlpha(a) self.alpha = a end
function Obj:GetAlpha() return self.alpha end
function Obj:SetParent(p) self.parent = p end
function Obj:GetParent() return self.parent end
function Obj:GetObjectType() return self.kind end
function Obj:EnableMouse(v) self.mouse = v end
function Obj:EnableMouseWheel(v) self.wheel = v end
function Obj:IsMouseEnabled() return self.mouse end
function Obj:SetFrameStrata(s) self.strata = s end
function Obj:SetFrameLevel(l) self.level = l end
function Obj:GetFrameLevel() return self.level or 1 end
function Obj:SetMovable(v) self.movable = v end
function Obj:SetResizable(v) self.resizable = v end
function Obj:SetResizeBounds(a, b, c, d) self.bounds = { a, b, c, d } end
function Obj:SetClampedToScreen(v) self.clamped = v end
function Obj:SetToplevel(v) self.toplevel = v end
function Obj:StartMoving() self.moving = true end
function Obj:StartSizing(corner) self.sizing = corner end

-- A drag ends where the case says it did: __drag = { dx, dy } (screen units, y up) and __grow = { dw, dh }.
function Obj:StopMovingOrSizing()
    if self.moving then
        local left, top = Rect(self)
        local d = __drag or { 0, 0 }
        self.pts = { { point = "TOPLEFT", rel = UIParent, relPoint = "BOTTOMLEFT", x = left + d[1], y = top + d[2] } }
    end
    if __holdbounds and self.moving and self.bounds then self.h = math.max(self.bounds[2], self.h) end
    if self.sizing then
        local g = __grow or { 0, 0 }
        local b = self.bounds or { 0, 0, 99999, 99999 }
        self.w = math.max(b[1], math.min(b[3], self.w + g[1]))
        self.h = math.max(b[2], math.min(b[4], self.h + g[2]))
    end
    self.moving, self.sizing = nil, nil
end

function Obj:GetRegions() return unpack(self.regions) end
function Obj:CreateTexture(name, layer, template, sub)
    local t = Make("Texture", self)
    t.layer, t.sub = layer, sub
    self.regions[#self.regions + 1] = t
    return t
end
function Obj:CreateFontString(name, layer)
    local t = Make("FontString", self)
    t.layer = layer
    self.regions[#self.regions + 1] = t
    return t
end
function Obj:SetColorTexture(r, g, b, a) self.tex = "color"; self.color = { r, g, b, a } end
function Obj:SetTexture(t) self.tex = t end
function Obj:SetAtlas(a) self.atlas = a; self.tex = "atlas" end
function Obj:SetVertexColor(r, g, b, a) self.vc = { r, g, b, a } end
function Obj:SetTexCoord(...) self.tc = { ... } end
function Obj:SetGradient(o, a, b) self.grad = { o, a, b } end
function Obj:SetSnapToPixelGrid() end

function Obj:SetText(t) self.text = t; self.setter = "SetText"; self.fmt = nil end
function Obj:SetFormattedText(fmt, ...) self.fmt = fmt; self.args = { n = select("#", ...), ... }; self.setter = "SetFormattedText"; self.text = nil end
function Obj:GetText() return self.text end
function Obj:SetTextColor(r, g, b, a) self.tcolor = { r, g, b, a } end
function Obj:SetJustifyH(j) self.just = j end
function Obj:SetStatusBarColor(r, g, b, a) self.sbColor = { r, g, b, a } end
function Obj:SetFont(path, size, flags) self.font = { path, size, flags }; return true end
function Obj:GetStringWidth() return 40 end
function Obj:GetStringHeight() return 10 end

function Obj:SetMinMaxValues(a, b) self.minv, self.maxv = a, b end
function Obj:SetValue(v) self.value = v end
function Obj:GetStatusBarTexture()
    if not self.sbTex then self.sbTex = self:CreateTexture(nil, "ARTWORK"); self.sbTex.sbOwner = self end
    return self.sbTex
end
function Obj:SetStatusBarTexture(t) self:GetStatusBarTexture():SetTexture(t) end
function Obj:SetEnabled(v) self.enabled = v end

function CreateFrame(kind, name, parent, template)
    local f = Make(kind, parent or UIParent)
    f.name, f.template = name, template
    __frames[#__frames + 1] = f
    if name then _G[name] = f end
    return f
end

function Fire(event, ...)
    local list = {}
    for i, f in ipairs(__frames) do list[i] = f end
    for _, f in ipairs(list) do
        if f.ev[event] and f.scripts.OnEvent then f.scripts.OnEvent(f, event, ...) end
    end
end

-- every OnUpdate that is set right now gets `dt`; returns how many ran
function Pump(dt)
    local n = 0
    for _, f in ipairs({ unpack(__frames) }) do
        if f.scripts.OnUpdate then n = n + 1; f.scripts.OnUpdate(f, dt) end
    end
    return n
end
function UpdateFrames()
    local n = 0
    for _, f in ipairs(__frames) do if f.scripts.OnUpdate then n = n + 1 end end
    return n
end

function Click(f, button)
    local fn = f.scripts.OnClick
    assert(fn, "no OnClick on " .. tostring(f.name or f.kind))
    fn(f, button or "LeftButton")
end

-- ---- the client -------------------------------------------------------------------------------------------------------
function UIParentMake()
    UIParent = Make("Frame")
    UIParent.w, UIParent.h = UIW, UIH
    UIParent.name = "UIParent"
end

__now = 100
function GetTime() return __now end
__combat = false
function InCombatLockdown() return __combat end
__cvars, __cvarCalls = {}, {}
function GetCVar(k) return __cvars[k] end
function SetCVar(k, v) __cvarCalls[#__cvarCalls + 1] = { k, v }; __cvars[k] = tostring(v) end
function IsLoggedIn() return true end
-- an error the addon forwards fails the case that caused it
function geterrorhandler() return function(e) error("addon error: " .. tostring(e), 0) end end
function wipe(t) for k in pairs(t) do t[k] = nil end return t end
function CreateColor(r, g, b, a) return { r = r, g = g, b = b, a = a } end
RAID_CLASS_COLORS = {}
C_Texture = { GetAtlasInfo = function(name) if name:find("^classicon%-") then return { width = 64 } end end }
Enum = {
    DamageMeterType = { DamageDone = 0, Dps = 1, HealingDone = 2, Hps = 3, Absorbs = 4, Interrupts = 5, Dispels = 6, DamageTaken = 7,
        AvoidableDamageTaken = 8, Deaths = 9, EnemyDamageTaken = 10 },
    DamageMeterSessionType = { Overall = 0, Current = 1, Expired = 2 },
}

__timers, __tickers = {}, {}
C_Timer = {
    After = function(sec, fn) __timers[#__timers + 1] = { sec = sec, fn = fn } end,
    NewTicker = function(sec, fn)
        local t = { sec = sec, fn = fn, Cancel = function(self) self.cancelled = true end }
        __tickers[#__tickers + 1] = t
        return t
    end,
}
-- runs the timers owed so far (the ones they add wait for the next call)
function RunTimers()
    local list = __timers
    __timers = {}
    for _, t in ipairs(list) do t.fn() end
    return #list
end

__abbrSource = setmetatable({}, { __mode = "k" })
function AbbreviateLargeNumbers(v)
    if issecretvalue(v) then
        local out = Secret()
        __abbrSource[out] = v
        return out
    end
    if v >= 1e6 then return string.format("%.2fM", v / 1e6) end
    if v >= 1e3 then return string.format("%.1fK", v / 1e3) end
    return tostring(math.floor(v))
end

-- ---- C_DamageMeter ----------------------------------------------------------------------------------------------------
function DamageMeterReset()
    __dm = { available = true, reason = "", sessions = {}, list = {}, duration = {}, calls = 0 }
    C_DamageMeter = {
        IsDamageMeterAvailable = function() __dm.calls = __dm.calls + 1; return __dm.available, __dm.reason end,
        GetAvailableCombatSessions = function() __dm.calls = __dm.calls + 1; return __dm.list end,
        GetCombatSessionFromType = function(st, ty) __dm.calls = __dm.calls + 1; return __dm.sessions[st .. ":" .. ty] end,
        GetCombatSessionFromID = function(id, ty) __dm.calls = __dm.calls + 1; return __dm.sessions["id" .. id .. ":" .. ty] end,
        GetSessionDurationSeconds = function(st) __dm.calls = __dm.calls + 1; return __dm.duration[st] end,
    }
end
-- a session: sources = { { name, class, total, per, mine }, ... } in the order the engine hands them over
function Sources(list)
    local out = {}
    for i, s in ipairs(list) do
        out[i] = { name = s[1], classFilename = s[2], totalAmount = s[3], amountPerSecond = s[4], isLocalPlayer = s[5] == true,
            sourceGUID = "Player-" .. i }
    end
    return out
end
function SetSession(key, list, total, max, dur)
    __dm.sessions[key] = { combatSources = Sources(list), totalAmount = total or 0, maxAmount = max or 0, durationSeconds = dur }
end
TYPE_ID = Enum.DamageMeterType
SESSION_ID = Enum.DamageMeterSessionType
function CURRENT(ty) return SESSION_ID.Current .. ":" .. TYPE_ID[ty] end
function OVERALL(ty) return SESSION_ID.Overall .. ":" .. TYPE_ID[ty] end
function BYID(id, ty) return "id" .. id .. ":" .. TYPE_ID[ty] end

-- Blizzard's own meter: every touch is recorded, nothing may happen to it
__blizz = {}
local function BlizzardFrame(label)
    return setmetatable({}, {
        __index = function(_, k) return function() __blizz[#__blizz + 1] = label .. ":" .. tostring(k) end end,
        __newindex = function(_, k) __blizz[#__blizz + 1] = label .. ":write:" .. tostring(k) end,
    })
end

-- ---- the addon's own pieces the files lean on (stubs of the real ones) -------------------------------------------------
local function Color(r, g, b, a) return { r, g, b, a } end

local function ConfigStub(settings)
    local C = { defaults = {}, settings = settings, subs = {}, writes = 0 }
    function C.RegisterDefault(k, v) C.defaults[k] = v end
    local function eff(k) local v = C.settings[k]; if v == nil then v = C.defaults[k] end return v end
    function C.Get(k) return eff(k) end
    function C.GetDefault(k) return C.defaults[k] end
    function C.Set(k, v)
        local old = eff(k)
        if v == C.defaults[k] then v = nil end
        C.settings[k] = v
        C.writes = C.writes + 1
        local new = eff(k)
        if old ~= new then for _, fn in ipairs(C.subs[k] or {}) do fn(new, old, k) end end
        return true
    end
    function C.OnChange(k, fn) C.subs[k] = C.subs[k] or {}; table.insert(C.subs[k], fn) end
    -- a profile switch: the settings table is replaced and every key that differs is announced
    function C.Swap(new)
        local old = C.settings
        C.settings = new
        local keys = {}
        for k in pairs(old) do keys[k] = true end
        for k in pairs(new) do keys[k] = true end
        for k in pairs(keys) do
            local o, n = old[k], new[k]
            if o == nil then o = C.defaults[k] end
            if n == nil then n = C.defaults[k] end
            if o ~= n then for _, fn in ipairs(C.subs[k] or {}) do fn(n, o, k) end end
        end
    end
    return C
end

local function ThemeStub()
    local T = {
        COLOR_POWER = Color(0.133, 0.878, 1, 1), COLOR_HEALTH = Color(1, 0.18, 0.592, 1), COLOR_AMBER = Color(1, 0.69, 0, 1),
        COLOR_MUTED = Color(0.58, 0.54, 0.74, 1), COLOR_BAR_TRACK = Color(0.059, 0.031, 0.125, 1),
        COLOR_BAR_BORDER = Color(0.227, 0.129, 0.408, 1), COLOR_BORDER = Color(0.659, 0.333, 0.969, 1), COLOR_CTRL_DIS = Color(0.36, 0.33, 0.5, 1), COLOR_TEXT_WHITE = Color(1, 1, 1, 1), COLOR_BG = Color(0.03, 0.012, 0.1, 1),
        FLAT_TEXTURE = "flat", FONT_MONO = "mono.ttf", SLICE_MARGIN = 6, SLICE_FILL_TEXTURE = "slice",
        FILL_CUT_TEXTURES = { [6] = "fill_cut_6" }, chrome = 0,
    }
    function T.SnapCut(c) return c end
    function T.IsShaped() return false end
    function T.Bind(t) return t end
    function T.ApplyMono(fs, size, color) fs.font = { "mono", size }; if color then fs.tcolor = { color[1], color[2], color[3], color[4] } end end
    function T.SetFontChecked(fs, path, size, flags) fs.font = { path, size, flags }; return true end
    function T.AddPanelChrome(frame, opts)
        T.chrome = T.chrome + 1
        frame.chrome = opts
        local fill, glow, border = frame:CreateTexture(nil, "BACKGROUND"), frame:CreateTexture(nil, "BACKGROUND"), frame:CreateTexture(nil, "BORDER")
        local c = opts and opts.fillColor
        if c then fill:SetVertexColor(c[1], c[2], c[3], c[4] or 0.92) end
        if __iron then frame.ironRim = frame:CreateTexture(nil, "BORDER") end   -- an iron plate lays its rim over the three
        return fill, glow, border
    end
    function T.FxA(_, a) return a end
    return T
end

local function KitStub(Theme)
    local K = { LAYOUT_SCALE = 1, reseaters = {} }
    K.HOT = Theme.COLOR_POWER
    function K.Plain(v) if issecretvalue(v) then return nil end return v end
    function K.Try(fn, ...) local ok, a, b, c, d = pcall(fn, ...); if ok then return a, b, c, d end end
    function K.Ppu() return 1 end
    function K.U(_, n) return n end
    function K.Place(obj, ref, x, y, w, h, point, relPoint)
        obj:ClearAllPoints()
        obj:SetPoint(point or "TOPLEFT", ref, relPoint or "TOPLEFT", x, -y)
        if w then obj:SetSize(w, h) end
        obj.placed = { x = x, y = y, w = w, h = h }
        return obj
    end
    function K.Move(obj, x, y, w, h) K.Place(obj, obj.pts[1].rel, x, y, w, h, obj.pts[1].point, obj.pts[1].relPoint) end
    function K.Inset(obj, host, inset) obj:SetAllPoints(host); obj.inset = inset; return obj end
    function K.Snap() end
    function K.Mix(a, b, t) return { a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t } end
    function K.Rect(parent, x, y, w, h, color, alpha, layer, sub)
        local t = parent:CreateTexture(nil, layer or "ARTWORK", nil, sub or 0)
        t:SetColorTexture(color[1], color[2], color[3], alpha or color[4] or 1)
        return K.Place(t, parent, x, y, w, h)
    end
    function K.Label(parent, text, px, color, layer)
        local fs = parent:CreateFontString(nil, layer or "OVERLAY")
        fs.font = { "mono", px }
        fs.tcolor = color and { color[1], color[2], color[3], color[4] } or nil
        fs:SetText(text or "")
        return fs
    end
    function K.RestyleLabel(fs, host, px, color)
        fs.font = { "mono", px }
        if color then fs.tcolor = { color[1], color[2], color[3], color[4] } end
    end
    function K.Recolor(fs, color, alpha) fs.tcolor = { color[1], color[2], color[3], alpha or color[4] or 1 } end
    function K.Plate(host, c, w, h) local plate = { host = host, c = c, w = w, h = h }; host.plate = plate; return plate end
    function K.PaintPlate(plate, fill, fa, edge, ea) plate.fill, plate.edge, plate.edgeAlpha = fill, edge, ea end
    function K.OnReseat(fn) K.reseaters[#K.reseaters + 1] = fn end
    function K.Reseat() for _, fn in ipairs(K.reseaters) do fn() end end
    function K.HookScript(obj, script, fn) obj:HookScript(script, fn) end
    return K
end

local function LayoutEditStub()
    local LE = { pieces = {}, hidden = {}, order = {} }
    function LE.RegisterPiece(def)
        if not LE.pieces[def.id] then LE.order[#LE.order + 1] = def.id end
        LE.pieces[def.id] = def
        LE.hidden[def.id] = def.hiddenWhen
        return true
    end
    function LE.SetHiddenWhen(id, fn) LE.hidden[id] = fn end
    function LE.HasHandle(id)
        local def = LE.pieces[id]
        if not def then return false end
        if LE.hidden[id] and LE.hidden[id]() then return false end
        return def.provider.Ready() == true and def.provider.Rect() ~= nil
    end
    return LE
end

-- ---- the world --------------------------------------------------------------------------------------------------------
-- opts: off (the m.meters switch is off), settings (the profile's saved settings), combat, noBoot, pre
function World(opts)
    opts = opts or {}
    __frames, __cvars, __cvarCalls, __timers, __tickers, __blizz, __errors = {}, {}, {}, {}, {}, {}, {}
    __now, __combat, __drag, __grow = 100, opts.combat or false, nil, nil
    __cvars.damageMeterEnabled = "1"
    UIParentMake()
    DamageMeterReset()
    DamageMeter = BlizzardFrame("DamageMeter")
    DamageMeterSessionWindow1 = BlizzardFrame("DamageMeterSessionWindow1")
    ForeverSTUwaveDB = opts.db or {}
    local Theme = ThemeStub()
    local queue = {}
    FS = {
        Theme = Theme, ControlKit = KitStub(Theme), Config = ConfigStub(opts.settings or {}), LayoutEdit = LayoutEditStub(),
        IsSecret = function(v) return issecretvalue(v) end,
        DamageMeterSkin = { RAMPS = { SHAMAN = { { 0.125, 0.25, 1 }, { 0.25, 0.91, 1 } }, WARRIOR = { { 0.69, 0.38, 0.11 }, { 1, 0.88, 0.63 } } } },
    }
    __iron = opts.iron
    if opts.iron then
        FS.ThemeMaterials = { IsIron = function() return true end, IronPad = function(_, pad, px) return math.max(pad, px or 4) end }
    end
    local toneOf = {}
    function FS.DamageMeterSkin.Tones(ramp)
        if not toneOf[ramp] then
            local ink, mid = { 0.039, 0.016, 0.086 }, {}
            local t = { foot = {}, top = {}, rim = {}, line = mid, text = {} }
            for i = 1, 3 do
                mid[i] = (ramp[1][i] + ramp[2][i]) / 2
                t.text[i] = ramp[1][i] + (ramp[2][i] - ramp[1][i]) * 0.72
                t.foot[i], t.top[i], t.rim[i] = ink[i] + (mid[i] - ink[i]) * 0.20, ink[i] + (mid[i] - ink[i]) * 0.34, ink[i] + (mid[i] - ink[i]) * 0.45
            end
            toneOf[ramp] = t
        end
        return toneOf[ramp]
    end
    local MS = { on = {}, built = {} }
    FS.ModuleSwitch = MS
    function MS.On(key) if key == "m.meters" and opts.off then return false end return true end
    function MS.WhenOn(key, fn) queue[#queue + 1] = { key = key, fn = fn } end
    function MS.MarkBuilt(key) MS.built[key] = true end
    function MS.Built(key) return MS.built[key] == true end
    for _, rel in ipairs(__files) do
        local src = SOURCES[rel]
        assert(src and src ~= "", rel .. " is missing")
        local fn, err = loadstring(src, "@" .. rel)
        if not fn then error(err, 0) end
        fn("forever-stuwave", FS)
    end
    D, W, Menu, Mini = FS.MeterData, FS.MeterWindow, FS.MeterMenu, FS.MeterMini
    if opts.pre then opts.pre() end
    if not opts.noBoot then
        -- ADDON_LOADED: the queued gates run for the modules that are on
        for _, q in ipairs(queue) do if MS.On(q.key) then q.fn() end end
    end
end

-- the Sources of the spec: "Stu" (the player) in third of five, in a raid of classes
function FiveSources()
    return { { "Gruk", "WARRIOR", 9000, 90 }, { "Mira", "SHAMAN", 7000, 70 }, { "Stu", "SHAMAN", 5000, 50, true },
        { "Tam", "WARRIOR", 3000, 30 }, { "Ula", "SHAMAN", 1000, 10 } }
end

-- n sources, the first the largest; the player is the k-th
function ManySources(n, k)
    local list = {}
    for i = 1, n do list[i] = { "P" .. i, i % 2 == 0 and "SHAMAN" or "WARRIOR", (n - i + 1) * 100, (n - i + 1), i == k } end
    return list
end

function eq(a, b, msg)
    if a ~= b then error((msg or "") .. " expected " .. tostring(b) .. " got " .. tostring(a), 2) end
end
function yes(v, msg) if not v then error(msg or "expected true", 2) end end
function no(v, msg) if v then error(msg or "expected false", 2) end end
function same(a, b, msg) if not rawequal(a, b) then error((msg or "") .. " not the same value", 2) end end

LOOKS = { "plate", "scoreboard", "chase", "hud" }

-- one window minimised in `look` over the five players (the player third of five), painted
function MiniWin(look, sources)
    World({})
    SetSession(CURRENT("DamageDone"), sources or FiveSources(), 25000, 9000)
    local win = W.Get(1)
    win:SetMinLook(look)
    win:SetMinimized(true)
    return win
end

-- a fight in progress: n sources whose names and figures are secret, in the engine's order, the player the k-th
function SecretFight(n, k)
    local s = { names = {}, tots = {}, pers = {}, maxv = Secret(), sum = Secret() }
    local src = {}
    for i = 1, n do
        s.names[i], s.tots[i], s.pers[i] = Secret(), Secret(), Secret()
        src[i] = { name = s.names[i], classFilename = i % 2 == 0 and "SHAMAN" or "WARRIOR", totalAmount = s.tots[i],
            amountPerSecond = s.pers[i], isLocalPlayer = i == k }
    end
    __dm.sessions[CURRENT("DamageDone")] = { combatSources = src, maxAmount = s.maxv, totalAmount = s.sum, durationSeconds = Secret() }
    __combat = true
    Fire("PLAYER_REGEN_DISABLED")
    return s
end

-- the pip states of the scoreboard look, left to right, as one string
function PipStates(look)
    local out = {}
    for _, pip in ipairs(look.pips) do if pip:IsShown() then out[#out + 1] = pip.state end end
    return table.concat(out, ",")
end
"""

CASES: list[tuple[str, str]] = []


def case(name: str, body: str) -> None:
    CASES.append((name, body))


# ---- data layer -------------------------------------------------------------------------------------------------------------

case("gate_off_builds_nothing_and_leaves_the_api_defined", """
    World({ off = true })
    eq(FS.ModuleSwitch.Built("m.meters"), false, "built")
    eq(#__frames, 0, "a frame was made")
    eq(#__cvarCalls, 0, "a CVar was touched")
    eq(__dm.calls, 0, "the engine was asked")
    yes(type(D) == "table" and type(D.Read) == "function" and type(D.Start) == "function", "the data API is gone")
    yes(type(W) == "table" and type(W.Add) == "function", "the window API is gone")
    yes(type(W.LOOK) == "table" and type(W.SETTING_NUMBERS) == "table" and type(W.ResetPositions) == "function", "the page's API is gone")
    eq(FS.Config.GetDefault("meters.rowHeight"), 18, "the defaults are registered with the module off")
    eq(#__blizz, 0, "Blizzard's meter was touched")
""")

case("gate_on_marks_built_and_makes_the_default_window", """
    World({})
    eq(FS.ModuleSwitch.Built("m.meters"), true)
    eq(W.Count(), 1)
    yes(__frames[1] ~= nil)
""")

case("data_out_of_combat_rows_are_plain_and_sorted_by_the_shown_amount", """
    World({})
    -- the engine hands them over in the wrong order out of combat: ranks follow the amounts
    SetSession(CURRENT("DamageDone"), { { "Low", "SHAMAN", 100, 5 }, { "Top", "WARRIOR", 900, 1 }, { "Mid", "SHAMAN", 500, 9, true } }, 1500, 900)
    local r = D.Read("damage", "current")
    yes(r.ok, "ok")
    eq(#r.rows, 3)
    eq(r.rows[1].name, "Top"); eq(r.rows[2].name, "Mid"); eq(r.rows[3].name, "Low")
    eq(r.rows[1].rank, 1); eq(r.rows[3].rank, 3)
    eq(r.rows[2].mine, true, "own row")
    eq(r.rows[1].class, "WARRIOR")
    eq(r.secret, false, "nothing was secret")
    -- a per second type ranks by the per second figure
    SetSession(CURRENT("Dps"), { { "A", "SHAMAN", 900, 10 }, { "B", "WARRIOR", 100, 50 } }, 1000, 900)
    local d = D.Read("dps", "current")
    eq(d.rows[1].name, "B", "dps ranks by per second")
""")

case("data_in_combat_keeps_the_engines_order_and_never_computes_on_a_secret", """
    World({})
    local nameA, totA, perA = Secret(), Secret(), Secret()
    local nameB, totB, perB = Secret(), Secret(), Secret()
    local maxv, sum = Secret(), Secret()
    __dm.sessions[CURRENT("DamageDone")] = { combatSources = {
        { name = nameA, classFilename = "WARRIOR", totalAmount = totA, amountPerSecond = perA, isLocalPlayer = false, sourceGUID = Secret() },
        { name = nameB, classFilename = "SHAMAN", totalAmount = totB, amountPerSecond = perB, isLocalPlayer = true, sourceGUID = Secret() },
    }, maxAmount = maxv, totalAmount = sum, durationSeconds = Secret() }
    local r = D.Read("damage", "current")
    yes(r.ok and r.secret == true, "marked secret")
    eq(#r.rows, 2)
    same(r.rows[1].name, nameA); same(r.rows[2].name, nameB)
    same(r.rows[1].total, totA); same(r.rows[2].per, perB)
    eq(r.rows[1].rank, 1); eq(r.rows[2].rank, 2)
    eq(r.rows[2].mine, true, "the own row comes from the never secret flag")
    eq(r.rows[1].class, "WARRIOR")
    same(r.max, maxv); same(r.total, sum)
""")

case("data_one_secret_amount_keeps_the_whole_list_in_engine_order", """
    World({})
    local s = Secret()
    __dm.sessions[CURRENT("DamageDone")] = { combatSources = {
        { name = "First", classFilename = "WARRIOR", totalAmount = 10, amountPerSecond = 1, isLocalPlayer = false },
        { name = "Second", classFilename = "SHAMAN", totalAmount = s, amountPerSecond = 2, isLocalPlayer = false },
        { name = "Third", classFilename = "SHAMAN", totalAmount = 500, amountPerSecond = 3, isLocalPlayer = false },
    }, maxAmount = 500, totalAmount = 600 }
    local r = D.Read("damage", "current")
    eq(r.rows[1].name, "First"); eq(r.rows[2].name, "Second"); eq(r.rows[3].name, "Third")
""")

case("data_unavailable_says_the_reason_in_the_window", """
    World({})
    __dm.available, __dm.reason = false, "SomethingWentWrong"
    local r = D.Read("damage", "current")
    eq(r.ok, false); yes(r.reason and r.reason:find("SomethingWentWrong", 1, true), tostring(r.reason))
    local win = W.Get(1)
    win:Refresh()
    eq(win:RowCount(), 0, "no row")
    yes(win.ui.empty.text:find("SOMETHINGWENTWRONG", 1, true), "the window says why: " .. tostring(win.ui.empty.text))
    -- the game has no meter at all
    World({ pre = function() C_DamageMeter = nil end })
    local r2 = D.Read("damage", "current")
    eq(r2.ok, false); yes(type(r2.reason) == "string" and #r2.reason > 0, "a reason")
    local win2 = W.Get(1)
    win2:Refresh()
    eq(win2.ui.empty.text, r2.reason:upper(), "the same reason in the window")
    -- nothing recorded yet is a note, not an empty window
    World({})
    local r3 = D.Read("damage", "current")
    eq(r3.ok, true); eq(#r3.rows, 0); yes(r3.note, "a note")
    local w3 = W.Get(1); w3:Refresh()
    SetSession(CURRENT("DamageDone"), { { "Gruk", "WARRIOR", 9000, 90 } }, 9000, 9000)
    w3:Refresh(); eq(w3:RowCount(), 1); no(w3.ui.empty:IsShown() or w3.ui.mark[1]:IsShown(), "a list takes the note away")
    __dm.sessions = {}; w3:Refresh()
    eq(w3:RowCount(), 0); eq(w3.ui.empty.text, r3.note:upper()); yes(w3.ui.empty:IsShown() and w3.ui.mark[1]:IsShown())
""")

case("data_segments_current_overall_and_a_saved_session", """
    World({})
    SetSession(CURRENT("DamageDone"), { { "Cur", "SHAMAN", 10, 1 } }, 10, 10)
    SetSession(OVERALL("DamageDone"), { { "All", "WARRIOR", 99, 1 } }, 99, 99)
    SetSession(BYID(7, "DamageDone"), { { "Old", "SHAMAN", 55, 1 } }, 55, 55)
    eq(D.Read("damage", "current").rows[1].name, "Cur")
    eq(D.Read("damage", "overall").rows[1].name, "All")
    eq(D.Read("damage", 7).rows[1].name, "Old")
    __dm.list = { { sessionID = 7, name = "Boss", durationSeconds = 95 }, { sessionID = 8, name = "", durationSeconds = 12 } }
    local s = D.Sessions()
    eq(#s, 2); eq(s[1].id, 7); eq(s[1].name, "Boss"); eq(s[1].duration, 95)
    yes(s[2].name:find("8", 1, true), "a nameless one is numbered: " .. s[2].name)
""")

case("data_clock_is_our_own_in_combat_when_the_engines_is_secret", """
    World({})
    __dm.duration[SESSION_ID.Current] = 83
    eq(D.Clock("current"), 83, "out of combat the engine's")
    __combat = true
    Fire("PLAYER_REGEN_DISABLED")
    __dm.duration[SESSION_ID.Current] = Secret()
    __now = __now + 42
    eq(D.Clock("current"), 42, "our own clock")
    __dm.duration[SESSION_ID.Overall] = Secret()
    eq(D.Clock("overall"), nil, "a secret overall has no clock")
    __dm.list = { { sessionID = 3, name = "x", durationSeconds = 61 } }
    eq(D.Clock(3), 61)
""")

case("data_refresh_is_event_driven_throttled_and_idle_means_no_onupdate", """
    World({})
    local calls = 0
    D.Subscribe(function() calls = calls + 1 end)
    eq(UpdateFrames(), 0, "no OnUpdate at rest")
    Fire("DAMAGE_METER_COMBAT_SESSION_UPDATED")
    Fire("DAMAGE_METER_CURRENT_SESSION_UPDATED")
    eq(UpdateFrames(), 1, "one OnUpdate while a refresh is owed")
    eq(Pump(0.1), 1); eq(calls, 0, "throttled")
    Pump(0.1); eq(calls, 0, "still inside the throttle")
    Pump(0.1); eq(calls, 1, "once, with both events folded in")
    eq(UpdateFrames(), 0, "the OnUpdate is gone again")
    Fire("DAMAGE_METER_RESET")
    eq(UpdateFrames(), 1)
    Pump(0.3); eq(calls, 2)
    eq(UpdateFrames(), 0)
    -- the game's own events are the whole list
    local heard = {}
    for _, f in ipairs(__frames) do for e in pairs(f.ev) do heard[e] = true end end
    for _, e in ipairs({ "DAMAGE_METER_COMBAT_SESSION_UPDATED", "DAMAGE_METER_CURRENT_SESSION_UPDATED", "DAMAGE_METER_RESET",
        "PLAYER_REGEN_DISABLED", "PLAYER_REGEN_ENABLED" }) do yes(heard[e], e .. " is not heard") end
""")

case("data_rereads_half_a_second_after_combat_and_ticks_the_clock_only_in_combat", """
    World({})
    local calls = 0
    D.Subscribe(function() calls = calls + 1 end)
    __combat = true
    Fire("PLAYER_REGEN_DISABLED")
    local ticking = 0
    for _, t in ipairs(__tickers) do if not t.cancelled then ticking = ticking + 1 end end
    eq(ticking, 1, "a one second tick for the clock in a fight")
    __combat = false
    Fire("PLAYER_REGEN_ENABLED")
    for _, t in ipairs(__tickers) do yes(t.cancelled, "the tick stops with the fight") end
    local found
    for _, t in ipairs(__timers) do if t.sec == 0.5 then found = true end end
    yes(found, "a read half a second after combat")
    RunTimers()
    Pump(0.3)
    yes(calls >= 1, "the late read refreshed the windows")
""")

case("data_cvar_hides_the_games_meter_out_of_combat_only", """
    World({ combat = true })
    eq(#__cvarCalls, 0, "nothing in combat")
    __combat = false
    Fire("PLAYER_REGEN_ENABLED")
    eq(#__cvarCalls, 1); eq(__cvarCalls[1][1], "damageMeterEnabled"); eq(__cvarCalls[1][2], "0")
    Fire("PLAYER_REGEN_ENABLED")
    eq(#__cvarCalls, 1, "once")
    -- the setting off in a fight waits for the fight to end
    __combat = true
    FS.Config.Set("meters.hideStock", false)
    eq(#__cvarCalls, 1, "not in combat")
    __combat = false
    Fire("PLAYER_REGEN_ENABLED")
    eq(#__cvarCalls, 2); eq(__cvarCalls[2][2], "1", "the player's own value comes back")
    FS.Config.Set("meters.hideStock", true)
    eq(__cvarCalls[#__cvarCalls][2], "0", "on again, out of combat, at once")
    eq(#__blizz, 0, "no Blizzard frame was touched")
""")

case("data_cvar_is_left_alone_when_the_setting_is_off", """
    World({ settings = { ["meters.hideStock"] = false } })
    eq(#__cvarCalls, 0)
    eq(__cvars.damageMeterEnabled, "1")
""")

# ---- windows ---------------------------------------------------------------------------------------------------------------

case("window_default_is_one_damage_current_window", """
    World({})
    eq(W.Count(), 1)
    local win = W.Get(1)
    yes(win, "window 1")
    eq(win.cfg.meter, "damage"); eq(win.cfg.segment, "current")
    win:Refresh()
    eq(win.ui.title.text, "DAMAGE", "title text")
    eq(win.ui.segment.text, "CURRENT", "segment text")
    eq(win.frame.name, "ForeverSTUwaveMeter1")
""")

case("window_add_close_ids_persist_and_rebuild_from_the_profile", """
    local saved = {}
    World({ settings = saved })
    local w2 = W.Add({ meter = "healing", segment = "overall" })
    eq(w2.id, 2); eq(W.Count(), 2)
    local list = FS.Config.Get("meters.windows")
    eq(#list, 2, "two saved"); eq(list[2].meter, "healing"); eq(list[2].segment, "overall")
    eq(list[1].meter, "damage")
    -- a fresh session reads them back
    World({ settings = saved })
    eq(W.Count(), 2)
    eq(W.Get(2).cfg.meter, "healing"); eq(W.Get(2).cfg.segment, "overall")
    W.Close(1)
    eq(W.Count(), 1); eq(W.Get(1), nil)
    eq(#FS.Config.Get("meters.windows"), 1, "the close is saved")
    eq(W.Add({}).id, 1, "the lowest free id is reused")
    -- the last window cannot be closed (turning the module off is how they all go): the player is never left with no way back
    eq(W.Close(1), true); eq(W.Count(), 1)
    eq(W.Close(2), false, "the last one stays"); eq(W.Count(), 1)
    yes(W.Get(2), "still there")
    eq(#FS.Config.Get("meters.windows"), 1)
""")

case("window_stops_at_ten", """
    World({})
    for i = 2, 10 do yes(W.Add({}), "window " .. i) end
    eq(W.Count(), 10)
    eq(W.Add({}), nil, "no eleventh")
    eq(W.Count(), 10)
""")

case("window_a_profile_switch_rebuilds_the_windows", """
    World({ settings = {} })
    W.Add({ meter = "dps" })
    eq(W.Count(), 2)
    FS.Config.Swap({})
    eq(W.Count(), 1, "the other profile has the default one")
    FS.Config.Swap({ ["meters.windows"] = { { id = 3, meter = "hps", segment = "current", w = 262, h = 208 }, { id = 5, meter = "dps", segment = "overall", w = 300, h = 240 } } })
    eq(W.Count(), 2)
    yes(W.Get(3) and W.Get(5))
    eq(W.Get(5).cfg.w, 300)
""")

case("window_rows_show_rank_icon_name_value_and_the_own_row", """
    World({})
    SetSession(CURRENT("DamageDone"), FiveSources(), 25000, 9000)
    local win = W.Get(1)
    win:Refresh()
    eq(win:RowCount(), 5)
    local row = win.rows[3]
    eq(row.rank.text, "3"); eq(row.name.text, "Stu")
    eq(row.mine, true, "own row")
    eq(win.rows[1].mine, false)
    yes(row.icon.atlas == "classicon-shaman" or row.icon.tex ~= nil, "a class icon")
    eq(win.rows[1].bar.maxv, 9000); eq(win.rows[1].bar.value, 9000); eq(win.rows[2].bar.value, 7000)
    yes(win.rows[1].value.setter == "SetFormattedText" or win.rows[1].value.setter == "SetText", "value text set")
    yes(win.rows[4].shown, "shown")
    eq(win.ui.footL.text, "1-5 OF 5")
    -- the pink tab is the own row's alone, and no row wears a pink box
    yes(row.mark.shown, "a pink tab on the own row"); no(win.rows[1].mark.shown, "no tab elsewhere")
    eq(row.mark.placed.w, 3, "the tab's width"); eq(row.mark.placed.h, 18, "as tall as the row")
    yes(row.rimColor[1] < 0.9 or row.rimColor[3] < 0.4, "a class rim on the own row too")
    local tone = FS.DamageMeterSkin.Tones(FS.DamageMeterSkin.RAMPS.SHAMAN)
    eq(row.name.tcolor[2], tone.text[2], "the name in the class color")
    yes(row.line.shown, "the class line along the foot")
    eq(row.bar:GetStatusBarTexture().grad[3].g, tone.top[2], "the dark class tint")
""")

case("window_in_combat_rows_pass_secrets_only_through_the_safe_setters", """
    World({})
    local names, tots, pers = { Secret(), Secret() }, { Secret(), Secret() }, { Secret(), Secret() }
    local maxv, sum = Secret(), Secret()
    __dm.sessions[CURRENT("DamageDone")] = { combatSources = {
        { name = names[1], classFilename = "WARRIOR", totalAmount = tots[1], amountPerSecond = pers[1], isLocalPlayer = false },
        { name = names[2], classFilename = "SHAMAN", totalAmount = tots[2], amountPerSecond = pers[2], isLocalPlayer = true },
    }, maxAmount = maxv, totalAmount = sum, durationSeconds = Secret() }
    __combat = true
    Fire("PLAYER_REGEN_DISABLED")
    local win = W.Get(1)
    win:Refresh()
    eq(win:RowCount(), 2)
    for i = 1, 2 do
        local row = win.rows[i]
        same(row.name.text, names[i], "name " .. i)
        eq(row.name.setter, "SetText")
        eq(row.value.setter, "SetFormattedText", "value " .. i)
        yes(issecretvalue(row.value.args[1]), "the first figure is the engine's own")
        same(__abbrSource[row.value.args[1]], tots[i], "the total, abbreviated by the client")
        same(row.bar.maxv, maxv, "bar max"); same(row.bar.value, tots[i], "bar value")
    end
    eq(win.rows[2].mine, true)
    eq(win.ui.footL.text, "1-2 OF 2")
    eq(win.ui.footR.setter, "SetFormattedText"); same(__abbrSource[win.ui.footR.args[1]], sum, "the raid total")
    yes(win.ui.clock.text ~= nil or win.ui.clock.setter ~= nil)
""")

case("window_scroll_range_pin_and_foot", """
    World({})
    SetSession(CURRENT("DamageDone"), ManySources(40, 30), 99999, 4000)
    local win = W.Get(1)
    win:Refresh()
    local V = win:VisibleRows()
    yes(V >= 6 and V < 40, "visible rows " .. V)
    eq(win.offset, 0)
    eq(win:RowCount(), V - 1, "the last slot is kept for the pinned row")
    -- the own row (30th) is off screen: pinned at the bottom
    yes(win.pinned:IsShown(), "pinned")
    eq(win.pinned.name.text, "P30"); eq(win.pinned.rank.text, "30")
    eq(win.ui.footL.text, "1-" .. (V - 1) .. " OF 40", win.ui.footL.text)
    -- the wheel scrolls, one notch is a few rows, never past the ends
    win.frame.scripts.OnMouseWheel(win.frame, -1)
    yes(win.offset > 0, "scrolled")
    win.frame.scripts.OnMouseWheel(win.frame, 1)
    win.frame.scripts.OnMouseWheel(win.frame, 1)
    eq(win.offset, 0, "not above the top")
    for _ = 1, 60 do win.frame.scripts.OnMouseWheel(win.frame, -1) end
    local max = win.offset
    eq(max, win:MaxOffset())
    -- the last list row shown is the 40th
    eq(win.rows[win:ListSlots()].name.text, "P40", "the end of the list is reachable")
    -- scrolled until the own row is in the list: not pinned any more
    win:ScrollTo(30 - 2)
    yes(not win.pinned:IsShown(), "the own row is in view, no pin")
    -- the thumb follows
    yes(win.ui.thumb:IsShown(), "thumb shown while there is more to see")
    -- the setting off: no pin at all
    FS.Config.Set("meters.pinMine", false)
    win:ScrollTo(0)
    no(win.pinned:IsShown(), "pin off")
    eq(win:ListSlots(), V)
    eq(win:MaxOffset(), 40 - V)
    eq(win.ui.footL.text, "1-" .. V .. " OF 40")
    -- everything fits: no thumb, no scroll
    SetSession(CURRENT("DamageDone"), ManySources(3, 2), 1, 1)
    win:Refresh()
    no(win.ui.thumb:IsShown(), "no thumb when it all fits")
    eq(win:MaxOffset(), 0)
    no(win.pinned:IsShown())
""")

case("window_a_short_window_fills_every_slot_while_the_own_row_is_in_view_and_scrolls_to_everyone", """
    World({})
    local win = W.Get(1)
    win:SetSize(278, 112)
    for own = 1, 5 do
        SetSession(CURRENT("DamageDone"), ManySources(5, own), 99999, 4000)
        win:Refresh()
        local V, seen = win:VisibleRows(), {}
        eq(V, 3)
        win:ScrollTo(0)
        for off = 0, win:MaxOffset() do
            win:ScrollTo(off)
            eq(win.offset, off)
            local rows = win:RowCount() + (win.pinned:IsShown() and 1 or 0)
            eq(rows, 3, "own " .. own .. " offset " .. off .. ": an empty slot")
            for i = 1, win:RowCount() do
                seen[win.rows[i].name.text] = true
                if win.pinned:IsShown() then yes(win.rows[i].name.text ~= "P" .. own, "the own row twice") end
            end
            if win.pinned:IsShown() then seen["P" .. own] = true end
        end
        for i = 1, 5 do yes(seen["P" .. i], "own " .. own .. ": P" .. i .. " never shows") end
    end
""")

case("test_fight_fills_every_meter_moves_reads_as_test_and_leaves_nothing_behind", """
    World({})
    local T, D = FS.MeterTest, FS.MeterData
    local win = W.Get(1)
    SlashCmdList.FSMETERS("test")
    yes(T.Running(), "on")
    eq(win.ui.segment.text, "TEST")
    local base = GetTime()
    local now = base
    GetTime = function() return now end
    T.Start(false)
    for _, info in ipairs(D.TYPES) do
        local last = {}
        for sec = 0, 89 do
            now = base + sec
            local r = D.Read(info.key, "current")
            yes(r.ok and (#r.rows > 0 or r.note), info.key .. " at " .. sec)
            for i, row in ipairs(r.rows) do
                eq(row.rank, i)
                yes(row.total >= 0 and row.total == row.total, "a bad figure")
                if not info.threat and not info.deaths then
                    yes(row.total >= (last[row.name] or 0), info.key .. ": a total fell for " .. row.name)
                    last[row.name] = row.total
                end
            end
            win:SetMeter(info.key); win:Refresh()
        end
        local late = D.Read(info.key, "overall")
        yes(#late.rows > 0, info.key .. " is empty overall")
    end
    local warned, calm = false, false
    for sec = 0, 89 do
        now = base + sec
        local r = D.Read("threat")
        if r.warn then warned = true else calm = true end
        yes(r.mine.scaled < 100, "pulled")
    end
    yes(warned and calm, "the warning comes and goes")
    T.Start(true)
    now = base + 40
    eq(#D.Read("damage", "current").rows, 25)
    -- a window left on one of its saved fights
    win:SetMeter("damage"); win:SetSegment(D.Sessions()[3].id)
    yes(#win.data.rows == 25, "a saved test fight")
    Fire("PLAYER_REGEN_DISABLED")
    no(T.Running(), "a real fight did not end it")
    eq(win.cfg.segment, "current")
    T.Start(false)
    no(T.Running(), "started in a fight")
""")

case("iron_plate_pieces_go_down_with_the_box_in_a_group_and_in_the_hud_line", """
    World({ iron = true })
    local a = W.Get(1)
    yes(a.frame.ironRim:IsShown(), "a window on its own wears its rim")
    local b = W.Add({ meter = "threat" })
    W.Link(b, a, "below")
    no(a.frame.ironRim:IsShown() or b.frame.ironRim:IsShown(), "a rim inside the group's panel")
    b.cfg.minLook = "hud"; b:SetMinimized(true)
    no(b.frame.ironRim:IsShown(), "no rim round a HUD line in a group")
    local plain = FS.MeterMini.Height("hud")
    eq(b:Height(), plain + 5, "the last line has room over the group's bottom rim")
    local c = W.Add({ meter = "healing" })
    W.Link(c, b, "below")
    c.cfg.minLook = "hud"; c:SetMinimized(true)
    eq(b:Height(), plain, "a line between two others needs none")
    eq(c:Height(), plain + 5, "the new last line has it")
    W.Unlink(c)
    eq(b:Height(), plain + 5, "and the one before it again once it is gone")
    W.Unlink(b); b:Layout()
    no(b.frame.ironRim:IsShown(), "nor round one on its own")
    b:SetMinimized(false)
    yes(a.frame.ironRim:IsShown() and b.frame.ironRim:IsShown(), "both rims are back")
""")

case("gear_joins_splits_tests_hides_and_a_joined_window_has_one_too", """
    World({})
    local a = W.Get(1)
    eq(Gear(a, "Join into one panel"), nil, "one window has nothing to join")
    local b, c = W.Add({ meter = "threat" }), W.Add({ meter = "healing" })
    Gear(a, "Join into one panel", "")
    eq(#W.Members(a), 3); eq(a.cfg.axis, "v")
    yes(b.ui.gear:IsShown() and b.ui.chain:IsShown() and not b.ui.lock:IsShown(), "the gear beside the chain")
    eq(Gear(b, "Join into one panel"), nil)
    Gear(b, "Split the panel", "")
    eq(#W.Members(a), 1); eq(a.cfg.group, nil); eq(b.cfg.group, nil); eq(c.cfg.group, nil)
    eq(Gear(a, "Test fight"), "Off")
    Gear(a, "Test fight", "Raid of 25"); eq(#D.Read("threat").rows, 25)
    Gear(a, "Test fight", "Off"); no(FS.MeterTest.Running())
    Gear(a, "Hide the meters", ""); no(W.Shown())
""")

case("window_row_pool_never_passes_forty_rows", """
    World({})
    SetSession(CURRENT("DamageDone"), ManySources(100, 1), 1, 1)
    local win = W.Get(1)
    win:SetSize(262, 3000)
    win:Refresh()
    yes(win:VisibleRows() <= 40, "visible " .. win:VisibleRows())
    local made = 0
    for _, row in pairs(win.rows) do made = made + 1 end
    yes(made <= 40, "rows made " .. made)
""")

case("window_menus_pick_the_meter_and_the_segment_and_save_them", """
    World({})
    local win = W.Get(1)
    SetSession(CURRENT("HealingDone"), { { "Heal", "SHAMAN", 70, 7, true } }, 70, 70)
    -- the meter menu
    Click(win.ui.typeBtn)
    yes(Menu.IsOpen(), "menu open")
    local items = Menu.Items()
    local picked
    for i, it in ipairs(items) do
        if not it.header and not it.rule then yes(it.text and #it.text > 0, "item " .. i) end
        if it.text == "Healing Done" then picked = i end
    end
    yes(picked, "Healing Done is listed")
    local n = 0
    for _, it in ipairs(items) do if it.onClick then n = n + 1 end end
    eq(n, 12, "all eleven meter types and threat, nothing else")
    Menu.Choose(picked)
    no(Menu.IsOpen(), "closed on a pick")
    eq(win.cfg.meter, "healing")
    eq(FS.Config.Get("meters.windows")[1].meter, "healing")
    win:Refresh()
    eq(win.ui.title.text, "HEALING")
    eq(win.rows[1].name.text, "Heal")
    -- the numbers on the right: both by default, then only the total, then only the per second figure, saved per window
    local v = win.rows[1].value
    eq(v.fmt, "%s (%s)", "both figures by default")
    local function pickNumbers(label) Gear(win, "Numbers", label) end
    pickNumbers("Total")
    eq(win.cfg.numbers, "total")
    eq(FS.Config.Get("meters.windows")[1].numbers, "total")
    eq(v.fmt, "%s", "one figure"); eq(v.args[1], "70", "only the total")
    pickNumbers("Per second")
    eq(v.fmt, "%s", "one figure"); eq(v.args[1], "7", "only the per second figure")
    pickNumbers("Both")
    eq(win.cfg.numbers, "both", "a pick is kept, both included, so a later change of the default does not move the window")
    eq(FS.Config.Get("meters.windows")[1].numbers, "both")
    -- the segment menu: overall, current, the saved sessions
    __dm.list = { { sessionID = 4, name = "Boss", durationSeconds = 95 } }
    SetSession(BYID(4, "HealingDone"), { { "Old", "SHAMAN", 5, 1 } }, 5, 5)
    Click(win.ui.segBtn)
    local seg = Menu.Items()
    local texts = {}
    for _, it in ipairs(seg) do texts[#texts + 1] = it.text or "" end
    local all = table.concat(texts, "|")
    yes(all:find("Overall", 1, true) and all:find("Current", 1, true) and all:find("Boss", 1, true), all)
    for i, it in ipairs(seg) do if it.text and it.text:find("Boss", 1, true) then Menu.Choose(i) end end
    eq(win.cfg.segment, 4)
    win:Refresh()
    eq(win.rows[1].name.text, "Old")
    eq(win.ui.segment.text, "BOSS")
    -- the selected entry is marked and Escape style close works
    Click(win.ui.segBtn)
    local marked = 0
    for _, it in ipairs(Menu.Items()) do if it.selected then marked = marked + 1 end end
    eq(marked, 1, "exactly one marked")
    Menu.Close()
    no(Menu.IsOpen())
""")

case("window_buttons_close_plus_and_minimise", """
    World({})
    local win = W.Get(1)
    local h = win.cfg.h
    Gear(win, "New window", "")
    eq(W.Count(), 2, "New window opens a new window")
    Click(win.ui.min)
    eq(win.cfg.min, true)
    eq(win.frame:GetHeight(), Mini.Height("plate"), "shrunk to the minimized look, the plate by default")
    no(win.ui.body:IsShown(), "the rows are hidden")
    no(win.ui.titleBar:IsShown(), "the title bar is down")
    eq(FS.Config.Get("meters.windows")[1].min, true, "kept")
    win:SetMinimized(false)
    eq(win.frame:GetHeight(), h, "restored")
    yes(win.ui.body:IsShown()); yes(win.ui.titleBar:IsShown())
    Click(W.Get(2).ui.close)
    eq(W.Count(), 1)
    yes(not W.Get(2))
""")

case("window_the_fight_clock_is_amber_and_reads_minutes_and_seconds", """
    World({})
    local win = W.Get(1)
    __dm.duration[SESSION_ID.Current] = 102
    win:Refresh()
    eq(win.ui.clock.text, "1:42")
    local c = win.ui.clock.tcolor
    yes(c[1] > 0.9 and c[2] > 0.6 and c[3] < 0.3, "amber")
    __dm.duration[SESSION_ID.Current] = nil
    win:Refresh()
    eq(win.ui.clock.text, "", "no figure no clock")
""")

case("window_drag_and_resize_are_saved", """
    World({})
    local win = W.Get(1)
    local title = win.ui.titleBar
    __drag = { -30, 20 }
    local left0, top0 = win.frame:GetLeft(), win.frame:GetTop()
    title.scripts.OnDragStart(title)
    yes(win.frame.moving, "moving")
    title.scripts.OnDragStop(title)
    eq(win.frame:GetLeft(), left0 - 30); eq(win.frame:GetTop(), top0 + 20)
    local saved = FS.Config.Get("meters.windows")[1]
    yes(type(saved.x) == "number" and type(saved.y) == "number", "position saved")
    -- the grip
    __grow = { 40, 60 }
    local w0, h0 = win.frame:GetWidth(), win.frame:GetHeight()
    local grip = win.ui.grip
    grip.scripts.OnMouseDown(grip, "LeftButton")
    eq(win.frame.sizing, "BOTTOMRIGHT")
    grip.scripts.OnMouseUp(grip, "LeftButton")
    eq(win.frame:GetWidth(), w0 + 40); eq(win.frame:GetHeight(), h0 + 60)
    eq(FS.Config.Get("meters.windows")[1].w, w0 + 40); eq(FS.Config.Get("meters.windows")[1].h, h0 + 60)
    -- never smaller than the bounds
    __grow = { -5000, -5000 }
    grip.scripts.OnMouseDown(grip, "LeftButton"); grip.scripts.OnMouseUp(grip, "LeftButton")
    yes(win.frame:GetWidth() >= 120 and win.frame:GetHeight() >= win:TitleHeight() + 40, "bounded")
    -- a new session puts it back where it was left
    local left, top, width = win.frame:GetLeft(), win.frame:GetTop(), win.frame:GetWidth()
    World({ settings = FS.Config.settings })
    local again = W.Get(1)
    eq(again.frame:GetLeft(), left); eq(again.frame:GetTop(), top)
    eq(again.frame:GetWidth(), width)
""")

case("window_is_a_layout_edit_piece_and_goes_inert_when_closed", """
    World({})
    local def = FS.LayoutEdit.pieces["meters.1"]
    yes(def, "registered")
    local P = def.provider
    yes(P.Ready() == true, "ready")
    local win = W.Get(1)
    local left, top, w, h = P.Rect()
    eq(left, win.frame:GetLeft()); eq(top, win.frame:GetTop()); eq(w, win.frame:GetWidth()); eq(h, win.frame:GetHeight())
    local ox, oy = P.Offsets()
    eq(ox, win.frame:GetRight() - UIParent:GetRight()); eq(oy, win.frame:GetTop() - UIParent:GetTop())
    -- the editor moves it by the offsets from the top right of the screen
    yes(P.Move(ox - 100, oy - 50))
    eq(win.frame:GetRight(), UIParent:GetRight() + ox - 100)
    eq(win.frame:GetTop(), UIParent:GetTop() + oy - 50)
    local nx, ny = P.Offsets()
    eq(nx, ox - 100); eq(ny, oy - 50)
    yes(type(FS.Config.Get("meters.windows")[1].x) == "number", "saved with the profile")
    -- no move in a fight
    __combat = true
    local ok, why = P.Move(0, 0)
    eq(ok, false); eq(why, "combat")
    __combat = false
    -- reset: back to the seat it started in, nothing kept
    yes(P.Reset())
    eq(FS.Config.Get("meters.windows")[1].x, nil)
    eq(win.frame:GetRight(), left + w, "the default seat")
    -- a second window is a second piece, and each handle tracks its own window
    W.Add({})
    yes(FS.LayoutEdit.pieces["meters.2"], "the second piece")
    -- closing makes the piece inert (the editor has no way to drop one)
    W.Close(2)
    eq(FS.LayoutEdit.pieces["meters.2"].provider.Ready(), false)
    eq(FS.LayoutEdit.pieces["meters.2"].provider.Rect(), nil)
    yes(FS.LayoutEdit.hidden["meters.2"](), "no handle for a closed window")
    no(FS.LayoutEdit.HasHandle("meters.2"))
    yes(FS.LayoutEdit.HasHandle("meters.1"))
    W.Add({})
    eq(FS.LayoutEdit.pieces["meters.2"].provider.Ready(), true, "the same piece serves the id again")
    no(FS.LayoutEdit.hidden["meters.2"]())
""")

case("window_a_refresh_follows_the_data_events", """
    World({})
    SetSession(CURRENT("DamageDone"), { { "Stu", "SHAMAN", 10, 1, true } }, 10, 10)
    local win = W.Get(1)
    win:Refresh()
    eq(win.rows[1].name.text, "Stu")
    SetSession(CURRENT("DamageDone"), { { "Gruk", "WARRIOR", 50, 5 }, { "Stu", "SHAMAN", 10, 1, true } }, 60, 50)
    Fire("DAMAGE_METER_CURRENT_SESSION_UPDATED")
    Pump(0.3)
    eq(win.rows[1].name.text, "Gruk"); eq(win.rows[2].name.text, "Stu")
    eq(UpdateFrames(), 0, "idle again")
""")

case("window_chrome_is_the_cut_panel_and_a_title_bar", """
    World({})
    local win = W.Get(1)
    eq(FS.Theme.chrome >= 1, true, "the panel chrome was drawn")
    eq(win.frame.chrome.accent[1], FS.Theme.COLOR_POWER[1], "a cyan edge")
    yes(win.ui.titleBar, "title bar")
    eq(win.frame.strata, "MEDIUM", "under the dialogs")
    eq(win.frame.movable, true); eq(win.frame.resizable, true)
""")

case("window_closing_leaves_nothing_listening", """
    World({})
    local win = W.Get(1)
    W.Add({})
    W.Close(1)
    no(win.frame:IsShown(), "hidden")
    eq(W.Count(), 1)
    local calls = 0
    -- a refresh with no window left must not touch the dead one
    Fire("DAMAGE_METER_CURRENT_SESSION_UPDATED")
    Pump(0.3)
    eq(UpdateFrames(), 0)
""")


# ---- the Meters page's settings (look, numbers default, reset positions) ----------------------------------------------------

case("look_every_key_has_a_default_and_the_default_is_todays_look", """
    World({})
    local win = W.Get(1)
    local want = { nameSize = 11, numberSize = 11, titleSize = 11, rowHeight = 18, rowGap = 2, rank = true, icon = true,
        bgOpacity = 85, clock = true }
    for name, value in pairs(want) do
        local def = W.LOOK[name]
        yes(def, name .. " is a look setting")
        eq(def.default, value, name .. " default")
        eq(FS.Config.GetDefault(def.key), value, name .. " is registered")
        yes(def.label and #def.label > 0 and def.tip and #def.tip > 0, name .. " has a label and a tip")
        if type(value) == "number" then
            yes(def.min <= value and value <= def.max, name .. " range holds the default")
            eq(def.step, name == "bgOpacity" and 5 or 1, name .. " step")
        end
    end
    eq(FS.Config.GetDefault("meters.numbers"), "both")
    eq(W.SETTING_NUMBERS.default, "both")
    -- nothing moved: the geometry is the one the windows have always had
    SetSession(CURRENT("DamageDone"), FiveSources(), 25000, 9000)
    win:Refresh()
    local r1, r2 = win.rows[1], win.rows[2]
    eq(r1.placed.h, 18, "row height"); eq(r2.placed.y - r1.placed.y, 20, "row pitch")
    eq(r1.name.font[2], 11); eq(r1.rank.font[2], 11); eq(r1.value.font[2], 11)
    eq(win.ui.title.font[2], 11); eq(win.ui.segment.font[2], 11); eq(win.ui.clock.font[2], 11)
    eq(win:TitleHeight(), 21); eq(win:VisibleRows(), 8)
    eq(r1.name.pts[1].x, 39, "the name starts after the rank and the icon")
    eq(r1.icon.placed.w, 13)
    yes(r1.rank.shown and r1.icon.shown and win.ui.clock.shown, "rank, icon and clock are on")
    eq(win.ui.fill.vc[4], 0.85, "the ground keeps its alpha")
    eq(win.ui.close.placed.w, 13)
    eq(win.ui.clock.placed.w, 44)
    eq(win.ui.segBtn.placed.w, 262 - (7 + 4 * 15 + 2) - 44 - 6 - win.ui.segBtn.placed.x)
""")

case("look_row_height_and_gap_relay_the_rows_live", """
    World({})
    SetSession(CURRENT("DamageDone"), ManySources(12, 0), 5000, 1200)
    local win = W.Get(1)
    win:Refresh()
    eq(win:VisibleRows(), 8); eq(win:RowCount(), 8)
    FS.Config.Set("meters.rowHeight", 24)
    local r1, r2 = win.rows[1], win.rows[2]
    eq(r1.placed.h, 24, "the plate"); eq(r1.bar.placed.h, 22, "the bar inside the rim")
    eq(r1.rim[3].placed.h, 24, "the side rim")
    eq(r2.placed.y - r1.placed.y, 26, "the pitch follows the height")
    eq(win:VisibleRows(), 6, "fewer rows fit")
    eq(win:RowCount(), 6); no(win.rows[7]:IsShown(), "the rows past the room are hidden")
    eq(win.ui.footL.text, "1-6 OF 12")
    eq(r1.icon.placed.w, 19, "the icon grows with the row (three pixels inside the bar)")
    FS.Config.Set("meters.rowGap", 4)
    eq(win.rows[2].placed.y - win.rows[1].placed.y, 28, "the gap")
    eq(win:VisibleRows(), 5)
    eq(win.rows[3].placed.y, 4 + 2 * 28)
    -- a smaller row fits more, up to what the pool allows
    FS.Config.Set("meters.rowHeight", 12); FS.Config.Set("meters.rowGap", 0)
    eq(win:VisibleRows(), 13); eq(win:RowCount(), 12, "all twelve fit now")
    eq(win.rows[1].icon.placed.w, 7, "and never shrinks past a readable mark")
    -- back to the default: the very same geometry as before
    FS.Config.Set("meters.rowHeight", 18); FS.Config.Set("meters.rowGap", 2)
    eq(win:VisibleRows(), 8)
    eq(win.rows[2].placed.y - win.rows[1].placed.y, 20)
""")

case("look_text_sizes_restyle_every_font_live_and_new_rows_start_at_the_new_size", """
    World({})
    SetSession(CURRENT("DamageDone"), ManySources(3, 1), 500, 300)
    local win = W.Get(1)
    win:Refresh()
    FS.Config.Set("meters.nameSize", 14)
    for i = 1, 3 do
        eq(win.rows[i].name.font[2], 14, "name " .. i); eq(win.rows[i].rank.font[2], 14, "rank " .. i)
        eq(win.rows[i].value.font[2], 11, "the numbers keep their own size")
    end
    eq(win.pinned.name.font[2], 14, "the pinned row too")
    eq(win.rows[1].rank.placed.w, 18, "the rank column grows with the text")
    FS.Config.Set("meters.numberSize", 9)
    eq(win.rows[1].value.font[2], 9); eq(win.rows[1].name.font[2], 14)
    FS.Config.Set("meters.titleSize", 15)
    eq(win.ui.title.font[2], 15); eq(win.ui.segment.font[2], 15); eq(win.ui.clock.font[2], 15)
    eq(win.ui.min.glyph.font[2], 15); eq(win.ui.close.glyph.font[2], 15)
    eq(win:TitleHeight(), 25, "the title bar grows with its text")
    eq(win.ui.titleBar.h, 25)
    eq(win.ui.body.h, 208 - 25, "the body is what is left")
    eq(win.ui.close.placed.w, 17, "the buttons grow")
    -- a row built after the change starts at the new sizes
    win:SetSize(262, 400)
    SetSession(CURRENT("DamageDone"), ManySources(8, 0), 500, 300)
    win:Refresh()
    yes(win.rows[8], "a new row")
    eq(win.rows[8].name.font[2], 14); eq(win.rows[8].value.font[2], 9)
    -- smaller than today is allowed and the title bar never goes under its own height
    FS.Config.Set("meters.titleSize", 8)
    eq(win:TitleHeight(), 21); eq(win.ui.title.font[2], 8)
    -- the pixel scale changing re-sizes from the new px, not the old
    FS.ControlKit.Reseat()
    eq(win.rows[1].name.font[2], 14)
""")

case("look_rank_icon_and_clock_switch_off_and_give_their_room_back", """
    World({})
    SetSession(CURRENT("DamageDone"), FiveSources(), 25000, 9000)
    local win = W.Get(1)
    win:Refresh()
    local r = win.rows[1]
    eq(r.name.pts[1].x, 39)
    FS.Config.Set("meters.showRank", false)
    no(r.rank:IsShown(), "no rank"); yes(r.icon:IsShown())
    eq(r.name.pts[1].x, 21, "the icon moves into the rank column and the name follows")
    eq(r.icon.placed.x, 3)
    FS.Config.Set("meters.showIcon", false)
    no(r.icon:IsShown(), "no icon"); eq(r.name.pts[1].x, 3)
    FS.Config.Set("meters.showRank", true)
    yes(r.rank:IsShown()); eq(r.name.pts[1].x, 21, "the rank only")
    FS.Config.Set("meters.showIcon", true)
    yes(r.icon:IsShown()); eq(r.name.pts[1].x, 39)
    -- the rank and the icon are painted again on every row, the pinned one included
    for i = 1, 5 do yes(win.rows[i].rank:IsShown() and win.rows[i].icon:IsShown(), "row " .. i) end
    -- the clock: gone from the title bar, its room goes to the segment
    local segW = win.ui.segBtn.placed.w
    yes(win.ui.clock:IsShown())
    FS.Config.Set("meters.showClock", false)
    no(win.ui.clock:IsShown(), "no clock")
    eq(win.ui.segBtn.placed.w, segW + 44, "the segment takes the clock's room")
    FS.Config.Set("meters.showClock", true)
    yes(win.ui.clock:IsShown()); eq(win.ui.segBtn.placed.w, segW)
    -- a meter with no icon of its own keeps its icon column, as before
    win:SetMeter("enemy")
    SetSession(CURRENT("EnemyDamageTaken"), { { "Boss", nil, 100, 10 } }, 100, 100)
    win:Refresh()
    no(win.rows[1].icon:IsShown()); eq(win.rows[1].name.pts[1].x, 39)
""")

case("look_background_opacity_is_the_alpha_of_the_ground", """
    World({})
    local win = W.Get(1)
    local fill = win.ui.fill
    yes(fill, "the ground fill is kept")
    eq(fill.vc[4], 0.85, "today's alpha")
    local rgb = { fill.vc[1], fill.vc[2], fill.vc[3] }
    FS.Config.Set("meters.bgOpacity", 40)
    eq(fill.vc[4], 0.4)
    eq(fill.vc[1], rgb[1]); eq(fill.vc[2], rgb[2]); eq(fill.vc[3], rgb[3])
    FS.Config.Set("meters.bgOpacity", 0)
    eq(fill.vc[4], 0, "clear")
    FS.Config.Set("meters.bgOpacity", 100)
    eq(fill.vc[4], 1)
    -- a new window starts at the setting, not at the old default
    FS.Config.Set("meters.bgOpacity", 60)
    local second = W.Add({})
    eq(second.ui.fill.vc[4], 0.6)
""")

case("look_saved_values_are_held_to_their_range_and_junk_is_ignored", """
    World({})
    local win = W.Get(1)
    local C = FS.Config
    C.Set("meters.rowHeight", 5000); eq(W.Look().rowHeight, W.LOOK.rowHeight.max)
    C.Set("meters.rowHeight", -4); eq(W.Look().rowHeight, W.LOOK.rowHeight.min)
    C.Set("meters.rowHeight", "tall"); eq(W.Look().rowHeight, 18, "not a number: the default")
    C.Set("meters.rowHeight", 0 / 0); eq(W.Look().rowHeight, 18, "NaN: the default")
    C.Set("meters.nameSize", 99); eq(W.Look().nameSize, W.LOOK.nameSize.max)
    C.Set("meters.bgOpacity", 250); eq(W.Look().bgOpacity, 100)
    C.Set("meters.rowGap", 2.6); eq(W.Look().rowGap, 3, "whole pixels")
    C.Set("meters.showRank", "yes"); eq(W.Look().rank, true, "not a switch: the default")
    C.Set("meters.numbers", "lots"); eq(W.Look().numbers, "both")
    eq(win.rows[1] == nil or win.rows[1].placed.h <= W.LOOK.rowHeight.max, true)
    eq(win:VisibleRows() >= 1, true, "the window always shows a row")
""")

case("look_a_profile_switch_applies_the_other_profiles_look", """
    World({ settings = {} })
    SetSession(CURRENT("DamageDone"), FiveSources(), 25000, 9000)
    local win = W.Get(1)
    win:Refresh()
    eq(win.rows[1].placed.h, 18)
    FS.Config.Swap({ ["meters.rowHeight"] = 26, ["meters.showRank"] = false, ["meters.bgOpacity"] = 30, ["meters.nameSize"] = 13,
        ["meters.numbers"] = "total" })
    eq(win.rows[1].placed.h, 26); no(win.rows[1].rank:IsShown()); eq(win.ui.fill.vc[4], 0.3); eq(win.rows[1].name.font[2], 13)
    eq(win.rows[1].value.fmt, "%s", "the numbers default of that profile")
    FS.Config.Swap({})
    eq(win.rows[1].placed.h, 18); yes(win.rows[1].rank:IsShown()); eq(win.ui.fill.vc[4], 0.85)
    eq(win.rows[1].value.fmt, "%s (%s)")
""")

case("look_a_minimised_window_takes_the_change_when_it_opens_again", """
    World({})
    SetSession(CURRENT("DamageDone"), FiveSources(), 25000, 9000)
    local win = W.Get(1)
    win:Refresh()
    win:SetMinimized(true)
    FS.Config.Set("meters.rowHeight", 26); FS.Config.Set("meters.nameSize", 15); FS.Config.Set("meters.titleSize", 14)
    eq(win.frame:GetHeight(), Mini.Height("plate"), "the minimized plate follows the row height")
    eq(win.frame:GetHeight(), 36)
    eq(win:TitleHeight(), 24)
    win:SetMinimized(false)
    eq(win.rows[1].placed.h, 26); eq(win.rows[1].name.font[2], 15)
    eq(win.frame:GetHeight(), 208)
""")

case("numbers_default_is_followed_until_a_window_picks_its_own", """
    World({})
    SetSession(CURRENT("DamageDone"), { { "Heal", "SHAMAN", 70, 7, true } }, 70, 70)
    local a = W.Get(1)
    local b = W.Add({})
    a:Refresh(); b:Refresh()
    eq(a.rows[1].value.fmt, "%s (%s)", "both by default")
    -- the default changes: every window that has no pick of its own follows, live
    FS.Config.Set("meters.numbers", "total")
    eq(a.rows[1].value.fmt, "%s"); eq(a.rows[1].value.args[1], "70")
    eq(b.rows[1].value.fmt, "%s"); eq(b.rows[1].value.args[1], "70")
    eq(a.cfg.numbers, nil, "nothing was written to the window")
    -- a window's own pick wins over the default, both ways
    b:SetNumbers("per")
    eq(b.cfg.numbers, "per"); eq(b.rows[1].value.args[1], "7"); eq(a.rows[1].value.args[1], "70")
    FS.Config.Set("meters.numbers", "per")
    eq(a.rows[1].value.args[1], "7", "a follows"); eq(b.rows[1].value.args[1], "7")
    FS.Config.Set("meters.numbers", "both")
    eq(a.rows[1].value.fmt, "%s (%s)"); eq(b.rows[1].value.fmt, "%s", "b keeps its own pick")
    -- both is a pick like any other: it holds while the default moves
    b:SetNumbers("both")
    eq(b.cfg.numbers, "both")
    FS.Config.Set("meters.numbers", "total")
    eq(b.rows[1].value.fmt, "%s (%s)", "b keeps both"); eq(a.rows[1].value.fmt, "%s")
    -- no pick at all follows again
    b:SetNumbers(nil)
    eq(b.cfg.numbers, nil); eq(b.rows[1].value.fmt, "%s")
    b:SetNumbers("junk")
    eq(b.cfg.numbers, nil, "junk is no pick")
    -- the picks are saved with the windows
    b:SetNumbers("both")
    local list = FS.Config.Get("meters.windows")
    eq(list[1].numbers, nil); eq(list[2].numbers, "both")
    World({ settings = FS.Config.settings })
    eq(W.Get(2).cfg.numbers, "both"); eq(W.Get(1).cfg.numbers, nil)
    SetSession(CURRENT("DamageDone"), { { "Heal", "SHAMAN", 70, 7, true } }, 70, 70)
    W.Get(1):Refresh()
    eq(W.Get(1).rows[1].value.fmt, "%s", "the saved default is followed by the window with no pick")
    -- a default that is junk reads as both
    FS.Config.Set("meters.numbers", "lots")
    eq(W.Get(1).rows[1].value.fmt, "%s (%s)")
""")

case("numbers_the_menu_marks_what_the_window_shows_and_picks_are_kept", """
    World({})
    SetSession(CURRENT("DamageDone"), { { "Heal", "SHAMAN", 70, 7, true } }, 70, 70)
    local win = W.Get(1)
    win:Refresh()
    local function marked() return Gear(win, "Numbers") end
    eq(marked(), "Both", "the default shows as picked")
    FS.Config.Set("meters.numbers", "per")
    eq(marked(), "Per second", "a window with no pick shows the default's entry")
    local function pick(label) Gear(win, "Numbers", label) end
    pick("Total")
    eq(win.cfg.numbers, "total"); eq(marked(), "Total")
    pick("Per second")
    eq(win.cfg.numbers, "per", "even the pick that equals the default is the window's own")
    FS.Config.Set("meters.numbers", "both")
    eq(win.cfg.numbers, "per"); eq(marked(), "Per second")
""")

case("numbers_in_combat_the_default_hands_a_secret_only_to_the_setters", """
    World({})
    local tot, per = Secret(), Secret()
    __dm.sessions[CURRENT("DamageDone")] = { combatSources = {
        { name = Secret(), classFilename = "SHAMAN", totalAmount = tot, amountPerSecond = per, isLocalPlayer = true },
    }, maxAmount = Secret(), totalAmount = Secret(), durationSeconds = Secret() }
    __combat = true
    Fire("PLAYER_REGEN_DISABLED")
    local win = W.Get(1)
    win:Refresh()
    FS.Config.Set("meters.numbers", "per")
    local row = win.rows[1]
    eq(row.value.setter, "SetFormattedText"); eq(row.value.fmt, "%s")
    same(__abbrSource[row.value.args[1]], per, "the per second figure, abbreviated by the client")
    FS.Config.Set("meters.numbers", "total")
    same(__abbrSource[row.value.args[1]], tot)
    -- every look change in a fight lays out again without reading a secret
    FS.Config.Set("meters.rowHeight", 22); FS.Config.Set("meters.nameSize", 13); FS.Config.Set("meters.showRank", false)
    FS.Config.Set("meters.showIcon", false); FS.Config.Set("meters.showClock", false); FS.Config.Set("meters.bgOpacity", 55)
    eq(win.rows[1].placed.h, 22)
    same(__abbrSource[win.rows[1].value.args[1]], tot)
""")

# ---- the minimized looks -----------------------------------------------------------------------------------------------------

case("mini_the_default_and_a_windows_own_pick_are_saved_and_followed", """
    World({})
    eq(FS.Config.GetDefault("meters.minLook"), "plate", "plate is the default")
    eq(W.SETTING_MINLOOK.default, "plate")
    local values = {}
    for _, o in ipairs(W.SETTING_MINLOOK.options) do values[#values + 1] = o.value end
    eq(table.concat(values, ","), "plate,scoreboard,chase,hud")
    local win = W.Get(1)
    eq(win:MinLook(), "plate", "no pick follows the default")
    -- the default moves every window with no pick
    FS.Config.Set("meters.minLook", "scoreboard")
    eq(win:MinLook(), "scoreboard"); eq(win.cfg.minLook, nil, "nothing was written to the window")
    -- the window's own pick wins and is kept
    win:SetMinLook("hud")
    eq(win.cfg.minLook, "hud"); eq(win:MinLook(), "hud")
    eq(FS.Config.Get("meters.windows")[1].minLook, "hud", "saved with the window")
    FS.Config.Set("meters.minLook", "chase")
    eq(win:MinLook(), "hud", "the pick holds while the default moves")
    win:SetMinLook("chase")
    eq(win.cfg.minLook, "chase", "a pick that equals the default is still a pick")
    FS.Config.Set("meters.minLook", "plate")
    eq(win:MinLook(), "chase")
    -- junk and nil take the pick back
    win:SetMinLook("junk")
    eq(win.cfg.minLook, nil, "junk is no pick"); eq(win:MinLook(), "plate")
    win:SetMinLook("hud"); win:SetMinLook(nil)
    eq(win.cfg.minLook, nil); eq(FS.Config.Get("meters.windows")[1].minLook, nil)
    -- a default that is junk reads as the plate
    FS.Config.Set("meters.minLook", "lots")
    eq(win:MinLook(), "plate")
    -- the pick is saved with the profile and read back by a fresh session
    FS.Config.Set("meters.minLook", "plate")
    win:SetMinLook("scoreboard")
    World({ settings = FS.Config.settings })
    eq(W.Get(1).cfg.minLook, "scoreboard")
    -- junk in a saved file is dropped, a saved default is followed, a profile switch brings the other default in live
    World({ settings = { ["meters.windows"] = { { id = 1, meter = "damage", segment = "current", w = 262, h = 208, minLook = "bogus" } } } })
    eq(W.Get(1).cfg.minLook, nil)
    World({ settings = { ["meters.minLook"] = "hud" } })
    eq(W.Get(1):MinLook(), "hud", "a saved default is followed")
    FS.Config.Swap({ ["meters.minLook"] = "chase" })
    eq(W.Get(1):MinLook(), "chase")
""")

case("mini_the_gear_steps_through_the_minimized_looks_and_shows_the_windows_own", """
    World({})
    local win = W.Get(1)
    eq(Gear(win, "Minimized"), "Plate", "the default shows as the pick")
    FS.Config.Set("meters.minLook", "chase")
    eq(Gear(win, "Minimized"), "Chase", "a window with no pick shows the default's entry")
    for _, look in ipairs({ "HUD line", "Scoreboard", "Plate", "Chase" }) do eq(Gear(win, "Minimized", look), look) end
    Gear(win, "Minimized", "HUD line")
    eq(win.cfg.minLook, "hud")
    eq(FS.Config.Get("meters.windows")[1].minLook, "hud", "saved")
    Gear(win, "Minimized", "Chase")
    eq(win.cfg.minLook, "chase", "even the pick that equals the default is the window's own")
    FS.Config.Set("meters.minLook", "scoreboard")
    eq(Gear(win, "Minimized"), "Chase", "the window keeps its pick")
    -- a meter with one figure has no Numbers line and still has this one
    win:SetMeter("interrupts")
    eq(Gear(win, "Numbers"), nil); eq(Gear(win, "Minimized"), "Chase")
""")

case("mini_nothing_is_built_until_a_window_is_minimised_and_each_look_when_it_is_first_used", """
    World({})
    local win = W.Get(1)
    eq(win.mini, nil, "no mini frame yet")
    local before = #__frames
    win:SetMinimized(true)
    yes(win.mini and win.mini.frame, "built on the first minimise")
    yes(#__frames > before)
    yes(win.mini.looks.plate, "the plate")
    eq(win.mini.looks.scoreboard, nil); eq(win.mini.looks.chase, nil); eq(win.mini.looks.hud, nil)
    win:SetMinLook("scoreboard")
    yes(win.mini.looks.scoreboard, "built when first used")
    local n = #__frames
    win:SetMinLook("plate"); win:SetMinLook("scoreboard")
    eq(#__frames, n, "a look is built once")
""")

case("mini_plate_is_a_tab_and_your_own_row", """
    local win = MiniWin("plate")
    eq(win:IsMini(), true)
    local m = win.mini
    local p = m.looks.plate
    yes(m.frame:IsShown() and p.root:IsShown(), "the plate look is up")
    for _, name in ipairs({ "scoreboard", "chase", "hud" }) do no(m.looks[name] and m.looks[name].root:IsShown(), name .. " is not up") end
    eq(p.label.text, "DAMAGE", "the meter's short name on the tab")
    local row = p.row
    eq(row.rank.text, "#3", "your rank"); eq(row.name.text, "Stu")
    eq(row.value.fmt, "%s (%s)"); eq(row.value.args[1], "5.0K"); eq(row.value.args[2], "50")
    eq(row.bar.maxv, 9000); eq(row.bar.value, 5000, "the plate is filled by your figure over the top one")
    eq(row.mine, true)
    yes(row.mark.shown, "the pink tab of your own row")
    eq(row.icon.atlas, "classicon-shaman", "the class icon, as the full rows")
    yes(row.rank.shown, "the rank is shown")
    -- the full window's pieces are down and the window is the plate's size
    no(win.ui.body:IsShown()); no(win.ui.titleBar:IsShown()); no(win.ui.grip:IsShown())
    eq(win.frame:GetHeight(), Mini.Height("plate")); eq(win.frame:GetHeight(), 28)
    eq(win.frame:GetWidth(), 262, "the width stays the window's")
    -- rank numbers off in the look does not take your rank away
    FS.Config.Set("meters.showRank", false)
    yes(p.row.rank.shown); eq(p.row.rank.text, "#3")
    -- the class icon follows the look's switch, the figures follow the numbers choice
    FS.Config.Set("meters.showIcon", false)
    no(p.row.icon:IsShown())
    FS.Config.Set("meters.numbers", "per")
    eq(row.value.fmt, "%s"); eq(row.value.args[1], "50")
    -- the plate follows the row height and the text sizes
    FS.Config.Set("meters.rowHeight", 26); FS.Config.Set("meters.nameSize", 14); FS.Config.Set("meters.numberSize", 13)
    eq(win.frame:GetHeight(), 36); eq(row.placed.h, 26); eq(row.name.font[2], 14); eq(row.value.font[2], 13)
""")

case("mini_scoreboard_is_a_badge_pips_and_a_big_figure", """
    local win = MiniWin("scoreboard")
    local s = win.mini.looks.scoreboard
    yes(s.root:IsShown(), "up")
    eq(win.frame:GetHeight(), 42); eq(Mini.Height("scoreboard"), 42)
    eq(s.badgeText.text, "#3"); eq(s.label.text, "DAMAGE")
    local c = s.badgePlate.fill
    yes(c[1] < 0.5 and c[3] > 0.9, "a cyan badge below first place")
    eq(PipStates(s), "on,on,me,off,off", "one pip per player, lit to you, pink at you, dim after")
    eq(s.big.fmt, "%s"); eq(s.big.args[1], "5.0K", "the lead figure, big")
    eq(s.caption.fmt, "%s PER SEC"); eq(s.caption.args[1], "50", "the other figure and what it is")
    -- first place: a pink badge and the pink pip first
    SetSession(CURRENT("DamageDone"), { { "Stu", "SHAMAN", 9000, 90, true }, { "Gruk", "WARRIOR", 7000, 70 } }, 16000, 9000)
    win:Refresh()
    eq(s.badgeText.text, "#1")
    local p = s.badgePlate.fill
    yes(p[1] > 0.9 and p[2] < 0.4 and p[3] > 0.4, "a pink badge for first place")
    eq(PipStates(s), "me,off")
    -- one figure: the caption is its unit
    FS.Config.Set("meters.numbers", "per")
    eq(s.big.args[1], "90"); eq(s.caption.setter, "SetText"); eq(s.caption.text, "PER SEC")
    FS.Config.Set("meters.numbers", "total")
    eq(s.big.args[1], "9.0K"); eq(s.caption.text, "TOTAL")
    -- a big group: the pips are what the width has room for, the pink one at your standing
    SetSession(CURRENT("DamageDone"), ManySources(40, 20), 99999, 4000)
    win:Refresh()
    local n = 0
    for _, pip in ipairs(s.pips) do if pip:IsShown() then n = n + 1 end end
    yes(n >= 5 and n < 40, "pips " .. n)
    local states = PipStates(s)
    yes(states:find("me", 1, true) and not states:find("me.*me"), "one pink pip: " .. states)
    -- a meter with no second figure and the deaths meter
    win:SetMeter("interrupts")
    SetSession(CURRENT("Interrupts"), { { "Stu", "SHAMAN", 7, 0, true }, { "Gruk", "WARRIOR", 5, 0 } }, 12, 7)
    win:Refresh()
    eq(s.big.args[1], "7"); eq(s.caption.text, "INTERRUPTS")
""")

case("mini_chase_is_you_and_the_player_ahead", """
    local win = MiniWin("chase")
    local c = win.mini.looks.chase
    yes(c.root:IsShown(), "up")
    eq(win.frame:GetHeight(), 54); eq(Mini.Height("chase"), 54)
    eq(c.label.text, "DAMAGE")
    local top, bot = c.rows[1], c.rows[2]
    eq(top.name.text, "Mira"); eq(top.rank.text, "2", "the player just ahead")
    eq(top.value.args[1], "7.0K", "their figure, as text")
    eq(top.mine, false)
    eq(bot.name.text, "Stu"); eq(bot.rank.text, "3"); eq(bot.mine, true)
    eq(bot.value.args[1], "5.0K")
    eq(bot.bar.maxv, 9000); eq(bot.bar.value, 5000); eq(top.bar.value, 7000)
    eq(bot.bar:GetStatusBarTexture():GetAlpha(), 1); eq(top.bar:GetStatusBarTexture():GetAlpha(), 0.55, "the player ahead is the dimmer plate")
    eq(bot.gap.text, "-2.0K", "the gap to the player ahead")
    yes(bot.gap.tcolor[1] > 0.9 and bot.gap.tcolor[3] < 0.5, "amber when you are behind")
    eq(top.gap.text, "", "the gap is on your plate only")
    -- first place: you on top and the player just below
    SetSession(CURRENT("DamageDone"), { { "Stu", "SHAMAN", 9000, 90, true }, { "Gruk", "WARRIOR", 7000, 70 }, { "Mira", "SHAMAN", 100, 1 } }, 16100, 9000)
    win:Refresh()
    eq(top.name.text, "Stu"); eq(top.rank.text, "1"); eq(top.mine, true)
    eq(bot.name.text, "Gruk"); eq(bot.rank.text, "2")
    eq(top.gap.text, "+2.0K", "your lead over the one below"); eq(bot.gap.text, "")
    yes(top.gap.tcolor[1] < 0.5 and top.gap.tcolor[3] > 0.9, "cyan when you lead")
    -- alone: one plate
    SetSession(CURRENT("DamageDone"), { { "Stu", "SHAMAN", 9000, 90, true } }, 9000, 9000)
    win:Refresh()
    eq(top.name.text, "Stu"); no(bot:IsShown(), "no second plate"); eq(top.gap.text, "")
    eq(win.frame:GetHeight(), 54, "the window keeps its size")
    -- the numbers choice
    SetSession(CURRENT("DamageDone"), FiveSources(), 25000, 9000)
    FS.Config.Set("meters.numbers", "per")
    win:Refresh()
    eq(bot.value.args[1], "50"); eq(top.value.args[1], "70"); eq(bot.gap.text, "-20")
    -- the two controls of the mock: a new window and close (close closes the window it is on)
    yes(c.plus and c.close)
    eq(W.Count(), 1)
    Click(c.plus)
    eq(W.Count(), 2, "plus opens a new window")
    local mine = win.id
    Click(c.close)
    eq(W.Count(), 1, "close closes it")
    eq(W.Get(mine), nil, "the window it was on is gone"); yes(W.Get(2), "the new one is left")
""")

case("mini_hud_line_is_one_line_with_no_box", """
    local win = MiniWin("hud")
    local h = win.mini.looks.hud
    yes(h.root:IsShown(), "up")
    eq(win.frame:GetHeight(), 24); eq(Mini.Height("hud"), 24)
    eq(h.label.text, "DAMAGE"); eq(h.rank.text, "#3")
    eq(h.bar.maxv, 9000); eq(h.bar.value, 5000, "the thin share line")
    eq(h.big.fmt, "%s"); eq(h.big.args[1], "5.0K")
    yes(#win.ui.chrome == 3)
    for i, t in ipairs(win.ui.chrome) do no(t:IsShown(), "the box is down in the hud line " .. i) end
    -- the other looks have their box
    win:SetMinLook("plate")
    for i, t in ipairs(win.ui.chrome) do yes(t:IsShown(), "the box is up in the plate look " .. i) end
    no(h.root:IsShown(), "the hud line is down")
    win:SetMinLook("hud")
    for i, t in ipairs(win.ui.chrome) do no(t:IsShown(), "and gone again " .. i) end
    win:SetMinimized(false)
    for i, t in ipairs(win.ui.chrome) do yes(t:IsShown(), "the full window has its box back " .. i) end
""")

case("mini_in_combat_every_look_keeps_your_rank_and_hands_secrets_only_to_the_setters", """
    for _, look in ipairs(LOOKS) do
        World({})
        local s = SecretFight(3, 2)
        local win = W.Get(1)
        win:SetMinLook(look)
        win:SetMinimized(true)
        win:Refresh()
        local m = win.mini.looks[look]
        if look == "plate" then
            local row = m.row
            eq(row.rank.text, "#2", look)
            same(row.name.text, s.names[2]); eq(row.name.setter, "SetText")
            eq(row.value.setter, "SetFormattedText"); same(__abbrSource[row.value.args[1]], s.tots[2], "the figure, abbreviated by the client")
            same(row.bar.maxv, s.maxv); same(row.bar.value, s.tots[2])
        elseif look == "scoreboard" then
            eq(m.badgeText.text, "#2", look)
            eq(PipStates(m), "on,me,off", "the pips come from your place in the list, not from a figure")
            eq(m.big.setter, "SetFormattedText"); same(__abbrSource[m.big.args[1]], s.tots[2])
            eq(m.caption.setter, "SetFormattedText"); eq(m.caption.fmt, "%s PER SEC"); same(__abbrSource[m.caption.args[1]], s.pers[2])
        elseif look == "chase" then
            same(m.rows[1].name.text, s.names[1]); same(m.rows[2].name.text, s.names[2])
            eq(m.rows[1].rank.text, "1"); eq(m.rows[2].rank.text, "2")
            same(__abbrSource[m.rows[1].value.args[1]], s.tots[1], "the player ahead's figure is only text")
            same(m.rows[1].bar.value, s.tots[1]); same(m.rows[2].bar.value, s.tots[2]); same(m.rows[2].bar.maxv, s.maxv)
            eq(m.rows[2].gap.text, "", "no gap while the figures are secret")
        else
            eq(m.rank.text, "#2", look)
            same(m.bar.maxv, s.maxv); same(m.bar.value, s.tots[2])
            same(__abbrSource[m.big.args[1]], s.tots[2])
        end
        -- every change of look in a fight lays out again without reading a secret
        FS.Config.Set("meters.rowHeight", 22); FS.Config.Set("meters.nameSize", 13); FS.Config.Set("meters.showRank", false)
        FS.Config.Set("meters.showIcon", false); FS.Config.Set("meters.bgOpacity", 55); FS.Config.Set("meters.numbers", "per")
        for _, other in ipairs(LOOKS) do win:SetMinLook(other) end
        win:SetMinimized(false)
        win:SetMinimized(true)
    end
""")

case("mini_the_gap_shows_only_when_both_figures_are_plain_and_comes_back_after_the_fight", """
    World({})
    local s = SecretFight(3, 3)
    local win = W.Get(1)
    win:SetMinLook("chase")
    win:SetMinimized(true)
    local c = win.mini.looks.chase
    eq(c.rows[2].gap.text, "", "hidden while the figures are secret")
    -- the fight ends and the numbers turn plain a moment later
    __combat = false
    Fire("PLAYER_REGEN_ENABLED")
    SetSession(CURRENT("DamageDone"), FiveSources(), 25000, 9000)
    RunTimers(); Pump(0.3)
    eq(c.rows[2].gap.text, "-2.0K", "shown once the figures are plain")
    -- one secret figure in the pair keeps it down
    __dm.sessions[CURRENT("DamageDone")] = { combatSources = {
        { name = "Gruk", classFilename = "WARRIOR", totalAmount = Secret(), amountPerSecond = 9, isLocalPlayer = false },
        { name = "Stu", classFilename = "SHAMAN", totalAmount = 500, amountPerSecond = 5, isLocalPlayer = true },
    }, maxAmount = 500, totalAmount = 600 }
    win:Refresh()
    eq(c.rows[2].gap.text, "", "a secret on the other side hides it too")
    __dm.sessions[CURRENT("DamageDone")] = { combatSources = {
        { name = "Gruk", classFilename = "WARRIOR", totalAmount = 800, amountPerSecond = 9, isLocalPlayer = false },
        { name = "Stu", classFilename = "SHAMAN", totalAmount = Secret(), amountPerSecond = 5, isLocalPlayer = true },
    }, maxAmount = 800, totalAmount = 1300 }
    win:Refresh()
    eq(c.rows[2].gap.text, "", "and a secret on your side")
    -- a tie has no gap to show
    SetSession(CURRENT("DamageDone"), { { "Gruk", "WARRIOR", 500, 5 }, { "Stu", "SHAMAN", 500, 5, true } }, 1000, 500)
    win:Refresh()
    eq(c.rows[2].gap.text, "")
""")

case("mini_without_your_row_or_data_it_says_so", """
    for _, look in ipairs(LOOKS) do
        World({})
        SetSession(CURRENT("DamageDone"), { { "Gruk", "WARRIOR", 9000, 90 }, { "Mira", "SHAMAN", 7000, 70 } }, 16000, 9000)
        local win = W.Get(1)
        win:SetMinLook(look)
        win:SetMinimized(true)
        local m = win.mini.looks[look]
        local function rankText()
            if look == "plate" then return m.row.rank.text end
            if look == "scoreboard" then return m.badgeText.text end
            if look == "chase" then return m.rows[1].rank.text end
            return m.rank.text
        end
        eq(rankText(), "-", look .. ": you are not in the list")
        if look == "chase" then no(m.rows[2]:IsShown(), "one note row") end
        if look == "scoreboard" then eq(PipStates(m), "off,off", "no pink pip") end
        -- the game's meter unavailable, then nothing recorded
        __dm.available, __dm.reason = false, "Nope"
        win:Refresh()
        eq(rankText(), (look == "plate" or look == "chase") and "" or "-", look)
        __dm.available = true
        __dm.sessions = {}
        win:Refresh()
        eq(rankText(), (look == "plate" or look == "chase") and "" or "-", look)
    end
    -- the plate and the chase say why in words
    local win = MiniWin("plate", { { "Gruk", "WARRIOR", 9000, 90 } })
    eq(win.mini.looks.plate.row.name.text, "NOT LISTED")
    __dm.available, __dm.reason = false, "Nope"
    win:Refresh()
    yes(win.mini.looks.plate.row.name.text:find("NOPE", 1, true), win.mini.looks.plate.row.name.text)
""")

case("mini_a_click_restores_the_window_and_a_drag_moves_it", """
    local win = MiniWin("plate")
    local mini = win.mini.frame
    yes(mini.scripts.OnClick and mini.scripts.OnDragStart and mini.scripts.OnDragStop, "click and drag are wired")
    -- a drag moves it, saves the place, and the release is not a click
    __drag = { -30, 20 }
    local left0, top0 = win.frame:GetLeft(), win.frame:GetTop()
    mini.scripts.OnMouseDown(mini, "LeftButton")
    mini.scripts.OnDragStart(mini)
    yes(win.frame.moving, "moving")
    mini.scripts.OnDragStop(mini)
    eq(win.frame:GetLeft(), left0 - 30); eq(win.frame:GetTop(), top0 + 20)
    yes(type(FS.Config.Get("meters.windows")[1].x) == "number", "the place is saved")
    mini.scripts.OnClick(mini, "LeftButton")
    eq(win.cfg.min, true, "the click that ends a drag restores nothing")
    -- a plain click restores the full window where it stands
    local left, top = win.frame:GetLeft(), win.frame:GetTop()
    mini.scripts.OnMouseDown(mini, "LeftButton")
    Click(mini)
    eq(win.cfg.min, nil); no(win:IsMini())
    eq(win.frame:GetHeight(), 208); eq(win.frame:GetLeft(), left); eq(win.frame:GetTop(), top)
    yes(win.ui.body:IsShown() and win.ui.titleBar:IsShown() and win.ui.grip:IsShown(), "the full window is back")
    no(win.mini.frame:IsShown(), "the mini is down")
    eq(FS.Config.Get("meters.windows")[1].min, nil, "saved")
    -- the look the window had is the look it comes back to
    win:SetMinLook("hud"); win:SetMinimized(true)
    Click(win.mini.frame)
    win:SetMinimized(true)
    eq(win:MinLook(), "hud")
    yes(win.mini.looks.hud.root:IsShown())
""")

case("mini_keeps_its_place_and_is_still_a_layout_piece", """
    World({})
    local win = W.Get(1)
    local P = FS.LayoutEdit.pieces["meters.1"].provider
    yes(P.Move(-300, -90))
    local left, top = win.frame:GetLeft(), win.frame:GetTop()
    for _, look in ipairs(LOOKS) do
        win:SetMinLook(look)
        win:SetMinimized(true)
        eq(win.frame:GetLeft(), left, look .. " keeps its left"); eq(win.frame:GetTop(), top, look .. " keeps its top")
        local l, t, w, h = P.Rect()
        eq(l, left); eq(t, top); eq(w, 262); eq(h, Mini.Height(look))
        yes(P.Ready() and FS.LayoutEdit.HasHandle("meters.1"), look .. " has a handle")
        yes(P.Move(-320, -100), "the editor moves it")
        eq(win.frame:GetRight(), UIParent:GetRight() - 320)
        yes(P.Move(-300, -90))
        win:SetMinimized(false)
        eq(win.frame:GetLeft(), left, look .. " restored in place"); eq(win.frame:GetTop(), top)
        eq(win.frame:GetHeight(), 208)
    end
    -- a window that was never moved keeps its default seat while it is minimised
    World({})
    local w = W.Get(1)
    local right, topNow = w.frame:GetRight(), w.frame:GetTop()
    w:SetMinimized(true)
    eq(w.frame:GetRight(), right)
""")

case("mini_every_look_builds_at_the_smallest_and_widest_window_and_at_any_text_size", """
    for _, look in ipairs(LOOKS) do
        for _, width in ipairs({ 150, 262, 700 }) do
            World({})
            SetSession(CURRENT("DamageDone"), FiveSources(), 25000, 9000)
            local win = W.Get(1)
            win:SetSize(width, 208)
            win:SetMinLook(look)
            win:SetMinimized(true)
            eq(win.frame:GetWidth(), width, look .. " " .. width)
            eq(win.frame:GetHeight(), Mini.Height(look))
            for _, size in ipairs({ 8, 16 }) do
                FS.Config.Set("meters.nameSize", size); FS.Config.Set("meters.numberSize", size); FS.Config.Set("meters.titleSize", size)
            end
        end
    end
""")

case("mini_a_change_of_look_applies_live_to_a_minimised_window", """
    local win = MiniWin("plate")
    local other = W.Add({})
    other:SetMinLook("chase")
    other:SetMinimized(true)
    eq(win.frame:GetHeight(), 28)
    FS.Config.Set("meters.minLook", "hud")
    eq(win:MinLook(), "plate", "the window's own pick holds")
    win:SetMinLook(nil)
    eq(win.frame:GetHeight(), 24, "no pick: the default's look, live")
    yes(win.mini.looks.hud.root:IsShown()); no(win.mini.looks.plate.root:IsShown())
    eq(other.frame:GetHeight(), 54, "a window with its own pick keeps it")
    win:SetMinLook("scoreboard")
    eq(win.frame:GetHeight(), 42)
    yes(win.mini.looks.scoreboard.root:IsShown()); no(win.mini.looks.hud.root:IsShown())
    -- the text sizes reach the plate of a minimised window
    win:SetMinLook("plate")
    FS.Config.Set("meters.nameSize", 14)
    eq(win.mini.looks.plate.row.name.font[2], 14)
    -- a profile switch brings the other profile's look in
    FS.Config.Swap({ ["meters.minLook"] = "scoreboard" })
    eq(other:MinLook(), "chase")
""")

case("mini_the_window_menu_and_title_stay_usable_after_a_restore", """
    local win = MiniWin("scoreboard")
    win:SetMinimized(false)
    SetSession(CURRENT("DamageDone"), FiveSources(), 25000, 9000)
    win:Refresh()
    eq(win:RowCount(), 5, "the rows are back")
    eq(win.rows[3].name.text, "Stu")
    eq(win.ui.title.text, "DAMAGE")
    -- minimise by the title bar's glyph, restore by the glyph again (the window can be toggled either way)
    Click(win.ui.min)
    eq(win:IsMini(), true)
    win:SetMinimized(false)
    eq(win:IsMini(), false)
""")

case("reset_positions_puts_every_window_back_in_its_default_seat", """
    World({})
    W.Add({})
    local w1, w2 = W.Get(1), W.Get(2)
    local seat1 = { w1.frame:GetRight(), w1.frame:GetTop() }
    local seat2 = { w2.frame:GetRight(), w2.frame:GetTop() }
    yes(FS.LayoutEdit.pieces["meters.1"].provider.Move(-300, -90))
    yes(FS.LayoutEdit.pieces["meters.2"].provider.Move(-500, -140))
    yes(type(w1.cfg.x) == "number" and type(w2.cfg.x) == "number", "both were moved")
    yes(w1.frame:GetRight() ~= seat1[1])
    __combat = true
    eq(W.ResetPositions(), 2, "it answers how many windows it moved")
    __combat = false
    eq(w1.cfg.x, nil); eq(w1.cfg.y, nil); eq(w2.cfg.x, nil); eq(w2.cfg.y, nil)
    eq(w1.frame:GetRight(), seat1[1]); eq(w1.frame:GetTop(), seat1[2])
    eq(w2.frame:GetRight(), seat2[1]); eq(w2.frame:GetTop(), seat2[2])
    local list = FS.Config.Get("meters.windows")
    eq(#list, 2); eq(list[1].x, nil); eq(list[2].y, nil)
    -- size, meter and segment are left alone
    eq(w1.cfg.w, 262); eq(w1.cfg.meter, "damage")
    -- the profile keeps the reset: a fresh session seats them in the default places too
    World({ settings = FS.Config.settings })
    eq(W.Get(1).cfg.x, nil); eq(W.Get(1).frame:GetRight(), seat1[1])
""")

case("windows_the_page_can_count_the_open_ones_and_the_most_there_can_be", """
    World({})
    eq(W.Count(), 1); eq(W.LAY.MAX_WINDOWS, 10)
    eq(W.Running(), true, "the module is on")
    World({ off = true })
    eq(W.Running(), false, "the module is off: nothing started")
    eq(W.Count(), 0)
    -- with nothing running a reset has no window to move and must not write an empty list over the saved ones
    eq(W.ResetPositions(), 0)
    eq(FS.Config.writes, 0, "the profile was left alone")
""")


case("page_reads_what_the_module_exposes_and_leaves_none_of_it_out", """
    World({})
    local W, calls, page = FS.MeterWindow, nil, nil
    local UI = {}
    for _, name in ipairs({ "Section", "Slider", "Toggle", "Segmented", "Info", "ButtonRow", "Note" }) do
        UI[name] = function(content, o) calls[#calls + 1] = { name = name, o = o } end
    end
    FS.ConfigWindow = { UI = UI, RegisterCategory = function(spec) page = spec end }
    assert(loadstring(PAGE_SRC, "@ConfigPageMeters.lua"))("forever-stuwave", FS)
    eq(page.key, "meters", "the page key the module switch names"); eq(page.group, "PANELS"); eq(page.label, "Meters")
    eq(#page.tabs, 3); eq(page.tabs[1].key, "windows"); eq(page.tabs[2].key, "look"); eq(page.tabs[3].key, "threat")
    local function build(tab) calls = {}; page.tabs[tab].build({}); return calls end
    local function keyed(list, kind)
        local out = {}
        for _, c in ipairs(list) do if c.name == kind then out[c.o.key] = c.o end end
        return out
    end
    local function words(o)
        for _, field in ipairs({ "label", "tip", "reason", "confirm", "text" }) do
            local v = o[field]
            if type(v) == "string" then no(v:find("\\226\\128\\148"), "an em dash in " .. v) end
        end
    end
    -- Threat: every setting of D.THREAT once, with its own range, a tip, and its default registered
    do
        local th = build(3)
        local sl, sw = keyed(th, "Slider"), keyed(th, "Toggle")
        local count = 0
        for name, def in pairs(D.THREAT) do
            local row = sl[def.key] or sw[def.key]
            yes(row, "threat " .. name .. " has a row"); count = count + 1
            eq(row.label, def.label); words(row); words(def)
            if def.min then eq(row.min, def.min); eq(row.max, def.max) end
            eq(FS.Config.GetDefault(def.key), def.default, name .. " default")
            yes(def.tip and #def.tip > 0, name .. " tip")
        end
        eq(count, 4, "four threat settings")
    end
    -- Windows: the numbers default, the pin, the game's own meter, two buttons
    local win = build(1)
    local seg = keyed(win, "Segmented")[W.SETTING_NUMBERS.key]
    yes(seg, "the numbers default is a segmented row")
    local values = {}
    for _, o in ipairs(seg.options) do values[#values + 1] = o.value end
    eq(table.concat(values, ","), "both,total,per")
    eq(W.SETTING_NUMBERS.default, "both")
    local toggles = keyed(win, "Toggle")
    yes(toggles["meters.pinMine"] and toggles["meters.hideStock"], "the pin and the game's meter")
    eq(toggles["meters.pinMine"].label, W.SETTING_PIN.label); eq(toggles["meters.hideStock"].label, D.SETTING_HIDE.label)
    eq(FS.Config.GetDefault("meters.hideStock"), true)
    local buttons
    local testRow, fightRow
    local F = FS.MeterFights
    eq(keyed(win, "Segmented")[F.SETTING_RESET.key].label, F.SETTING_RESET.label); eq(keyed(win, "Slider")[F.SETTING_KEEP.key].max, 100)
    yes(keyed(win, "Toggle")[F.SETTING_TRASH.key] and keyed(win, "Toggle")[W.SETTING_TIPS.key], "the fights and the tooltip")
    for _, def in ipairs({ F.SETTING_RESET, F.SETTING_KEEP, F.SETTING_TRASH, W.SETTING_TIPS }) do words(def) end
    for _, c in ipairs(win) do
        if c.name == "ButtonRow" then if c.o[1].text == "New window" then buttons = c.o elseif c.o[1].text == "Party of 5" then testRow = c.o else fightRow = c.o end end
    end
    eq(#buttons, 2); eq(#fightRow, 2)
    for _, b in ipairs(fightRow) do yes(b.enabled and b.reason and b.confirm, b.text); words(b) end
    for _, b in ipairs(testRow) do yes(b.enabled and b.reason, b.text .. " names a reason for being off"); words(b) end
    eq(testRow[3].enabled(), false, "nothing to stop")
    testRow[1].onClick(); eq(testRow[3].enabled(), true, "the test runs")
    testRow[3].onClick(); eq(FS.MeterTest.Running(), false, "and stops")
    eq(buttons[1].text, "New window"); eq(buttons[2].text, "Reset positions")
    for _, b in ipairs(buttons) do yes(b.enabled and b.reason, b.text .. " names a reason for being off"); words(b) end
    yes(buttons[1].enabled() == true and buttons[2].enabled() == true, "both are live while the module runs")
    buttons[1].onClick()
    eq(W.Count(), 2, "New window adds one")
    W.Get(1).cfg.x, W.Get(1).cfg.y = 10, -10
    buttons[2].onClick()
    eq(W.Get(1).cfg.x, nil, "Reset positions resets")
    for i = 3, 10 do buttons[1].onClick() end
    eq(W.Count(), 10); eq(buttons[1].enabled(), false, "ten is the most")
    World({ off = true })
    -- (the module never started: the buttons are off, nothing was built)
    local W2 = FS.MeterWindow
    eq(W2.Running(), false)
    -- Look: every setting of W.LOOK is on the page once, with the module's own range
    local look = build(2)
    local sliders, switches = keyed(look, "Slider"), keyed(look, "Toggle")
    local seen = 0
    for name, def in pairs(FS.MeterWindow.LOOK) do
        local row = sliders[def.key] or switches[def.key]
        yes(row, name .. " has a row")
        seen = seen + 1
        eq(row.label, def.label, name); words(row)
        if def.min then
            yes(sliders[def.key], name .. " is a slider")
            eq(row.min, def.min); eq(row.max, def.max); eq(row.step, def.step)
        else
            yes(switches[def.key], name .. " is a switch")
        end
        eq(FS.Config.GetDefault(def.key), def.default, name .. " default is registered")
        yes(def.tip and #def.tip > 0, name .. " has a tip"); words(def)
    end
    eq(seen, 9, "nine look settings")
    local n = 0
    for _ in pairs(sliders) do n = n + 1 end
    for _ in pairs(switches) do n = n + 1 end
    eq(n, 9, "and nothing else on the tab")
    words(seg); words(W.SETTING_NUMBERS)
    -- the minimized look is one segmented row in a section of its own, between the rows and the window
    local ml = keyed(look, "Segmented")[W.SETTING_MINLOOK.key]
    yes(ml, "the minimized look is a segmented row on the Look tab")
    local mv = {}
    for _, o in ipairs(ml.options) do mv[#mv + 1] = o.value end
    eq(table.concat(mv, ","), "plate,scoreboard,chase,hud")
    eq(ml.label, W.SETTING_MINLOOK.label); eq(ml.tip, W.SETTING_MINLOOK.tip)
    yes(#ml.tip > 0 and #W.SETTING_MINLOOK.label > 0)
    eq(W.SETTING_MINLOOK.default, "plate"); eq(FS.Config.GetDefault("meters.minLook"), "plate", "registered with the module off")
    words(ml); words(W.SETTING_MINLOOK)
    local titles = {}
    for _, c in ipairs(look) do if c.name == "Section" then titles[#titles + 1] = c.o.title end end
    eq(table.concat(titles, ","), "Text,Rows,Minimized,Window")
    local at, minAt = 0, 0
    for i, c in ipairs(look) do
        if c.name == "Section" and c.o.title == "Minimized" then at = i end
        if c.name == "Segmented" and c.o.key == "meters.minLook" then minAt = i end
    end
    eq(minAt, at + 1, "the row sits right under its section head")
    -- the page leaves the row out when the module has no such setting (a stand in module without it)
    W.SETTING_MINLOOK = nil
    eq(keyed(build(2), "Segmented")["meters.minLook"], nil)
""")


# ---- the picture: `--png DIR` draws the minimized looks from the mocked frame tree ------------------------------------------
# The mock has no renderer of its own. This one solves the anchors of the real frame tree the Lua files built (the same one
# the checks above read), puts the text in a monospace face and draws rectangles, gradients and plates with PIL. It is a check
# of layout, colour and what each look says; the client's own art (nine sliced chrome, the class icons, its font hinting) is
# stood in for (a cut panel for the chrome, a colour swatch for a class icon).
RENDER_LUA = r"""
__reveal = setmetatable({}, { __mode = "k" })
local LAYER = { BACKGROUND = 1, BORDER = 2, ARTWORK = 3, OVERLAY = 4, HIGHLIGHT = 5 }

local function Reveal(v)
    if issecretvalue(v) then return __reveal[v] end
    return v
end

local function AbbrevPlain(v)
    if v >= 1e6 then return string.format("%.2fM", v / 1e6) end
    if v >= 1e3 then return string.format("%.1fK", v / 1e3) end
    return tostring(math.floor(v))
end

local function Str(v)
    if type(v) == "string" or type(v) == "number" then return tostring(v) end
    if issecretvalue(v) then
        local src = __abbrSource[v]
        if src then
            local n = Reveal(src)
            return n and AbbrevPlain(n) or "?"
        end
        local r = __reveal[v]
        return r ~= nil and tostring(r) or "?"
    end
    return tostring(v)
end

local function Display(fs)
    if fs.fmt and fs.fmt:find("%%d") then return fs.fmt:format(unpack(fs.args)) end
    if fs.fmt then
        local i = 0
        return (fs.fmt:gsub("%%s", function() i = i + 1; return Str(fs.args[i]) end))
    end
    if fs.text == nil then return "" end
    return Str(fs.text)
end

local Obj = getmetatable(UIParent)
function Obj:GetStringWidth() return #Display(self) * ADVANCE * (self.font and self.font[2] or 10) end

function Dump(win)
    local ops, cache, chrome = {}, {}, {}
    for i, t in ipairs(win.ui.chrome) do chrome[t] = ({ "fill", "glow", "border" })[i] end
    local function fraction(bar)
        local v, mx = Reveal(bar.value), Reveal(bar.maxv)
        if type(v) ~= "number" or type(mx) ~= "number" or mx <= 0 then return 0 end
        return math.max(0, math.min(1, v / mx))
    end
    local rect
    local function solve(o)
        if o == win.frame or chrome[o] then return 0, 0, win.frame.w, win.frame.h end
        if o.sbOwner then
            local l, t, w, h = rect(o.sbOwner)
            if not l then return nil end
            return l, t, w * fraction(o.sbOwner), h
        end
        local l, r, cx, t, b, cy
        for _, p in ipairs(o.pts) do
            local rl, rt, rw, rh = rect(p.rel)
            if not rl then return nil end
            local rp, q = p.relPoint, p.point
            local x = rl + (rp:find("LEFT") and 0 or rp:find("RIGHT") and rw or rw / 2) + p.x
            local y = rt + (rp:find("TOP") and 0 or rp:find("BOTTOM") and rh or rh / 2) - p.y
            if q:find("LEFT") then l = x elseif q:find("RIGHT") then r = x else cx = x end
            if q:find("TOP") then t = y elseif q:find("BOTTOM") then b = y else cy = y end
        end
        local w, h = o.w, o.h
        if l and r then w = r - l end
        if t and b then h = b - t end
        if o.kind == "FontString" then
            if not w or w == 0 then w = o:GetStringWidth() end
            if not h or h == 0 then h = (o.font and o.font[2] or 10) + 2 end
        end
        local left = l or (r and r - w) or (cx and cx - w / 2)
        local top = t or (b and b - h) or (cy and cy - h / 2)
        if not left or not top then return nil end
        return left, top, math.max(w, 0), h
    end
    function rect(o)
        local c = cache[o]
        if c == nil then
            local l, t, w, h = solve(o)
            c = l and { l, t, w, h } or false
            cache[o] = c
        end
        if not c then return nil end
        return c[1], c[2], c[3], c[4]
    end
    local function region(t, alpha)
        local l, tp, w, h = rect(t)
        if not l or not t.shown then return end
        local a = alpha * (t.alpha or 1)
        if chrome[t] then
            local c = t.vc or { 0.03, 0.012, 0.1, 0.85 }
            ops[#ops + 1] = { k = "panel", role = chrome[t], c = { c[1], c[2], c[3], (c[4] or 1) * a } }
        elseif t.kind == "FontString" then
            local text = Display(t)
            if text ~= "" then
                ops[#ops + 1] = { k = "text", l = l, t = tp, w = w, h = h, text = text, size = t.font and t.font[2] or 10,
                    c = t.tcolor or { 1, 1, 1, 1 }, just = t.just or "CENTER", a = a }
            end
        elseif t.atlas then
            ops[#ops + 1] = { k = "atlas", l = l, t = tp, w = w, h = h, atlas = t.atlas, a = a }
        elseif type(t.tex) == "string" and t.tex:find("^fill_cut") then
            local v = t.vc or { 1, 1, 1, 1 }
            ops[#ops + 1] = { k = "tri", l = l, t = tp, w = w, h = h, c = { v[1], v[2], v[3], (v[4] or 1) * a } }
        elseif t.tex == "color" or t.tex == "flat" then
            local c = t.color or t.vc or { 1, 1, 1, 1 }
            if t.sbOwner and t.sbOwner.sbColor then c = t.sbOwner.sbColor end
            local op = { k = "rect", l = l, t = tp, w = w, h = h, c = { c[1], c[2], c[3], (c[4] or 1) * a } }
            if t.grad then
                local g1, g2 = t.grad[2], t.grad[3]
                op.grad = { t.grad[1], { g1.r, g1.g, g1.b, g1.a * a }, { g2.r, g2.g, g2.b, g2.a * a } }
            elseif t.tex == "flat" and t.vc then
                op.c = { t.vc[1], t.vc[2], t.vc[3], (t.vc[4] or 1) * a }
            end
            ops[#ops + 1] = op
        end
    end
    local function walk(f, alpha)
        if not f.shown then return end
        local a = alpha * (f.alpha or 1)
        if f.plate and f.plate.fill then
            local l, t, w, h = rect(f)
            if l then
                local e = f.plate.edge
                ops[#ops + 1] = { k = "plate", l = l, t = t, w = w, h = h, c = f.plate.c, fill = f.plate.fill, edge = e or f.plate.fill, a = a }
            end
        end
        local list = {}
        for i, r in ipairs(f.regions) do list[#list + 1] = { r = r, rank = LAYER[r.layer] or 3, sub = r.sub or 0, i = i } end
        table.sort(list, function(x, y)
            if x.rank ~= y.rank then return x.rank < y.rank end
            if x.sub ~= y.sub then return x.sub < y.sub end
            return x.i < y.i
        end)
        for _, e in ipairs(list) do region(e.r, a) end
        for _, k in ipairs(f.kids) do
            if k.kind ~= "Texture" and k.kind ~= "FontString" then walk(k, a) end
        end
    end
    walk(win.frame, 1)
    return ops
end

-- a tiny JSON writer: tables of numbers, strings and booleans
function Json(v)
    local t = type(v)
    if t == "number" then return string.format("%.4f", v) end
    if t == "boolean" then return tostring(v) end
    if t == "string" then return '"' .. v:gsub('[%c"\\]', function(c) return string.format("\\u%04x", c:byte()) end) .. '"' end
    if t == "table" then
        local out = {}
        if #v > 0 then
            for _, x in ipairs(v) do out[#out + 1] = Json(x) end
            return "[" .. table.concat(out, ",") .. "]"
        end
        for k, x in pairs(v) do out[#out + 1] = Json(tostring(k)) .. ":" .. Json(x) end
        return "{" .. table.concat(out, ",") .. "}"
    end
    return "null"
end

-- a secret that the picture can read
local function Hide(v) local s = Secret(); __reveal[s] = v; return s end

-- One window minimised in `look`. state: plain (out of combat, the player third of five), fight (the same list in combat, every
-- name and figure secret), first (out of combat, the player first), alone (the player the only one listed).
function Scene(look, state, numbers)
    World({})
    local names = { "Gruk", "Mira", "Stu", "Tam", "Ula" }
    local classes = { "WARRIOR", "SHAMAN", "SHAMAN", "WARRIOR", "SHAMAN" }
    local tots, pers = { 9000, 7000, 5000, 3000, 1000 }, { 90, 70, 50, 30, 10 }
    local k = 3
    if state == "first" then
        names = { "Stu", "Gruk", "Mira", "Tam", "Ula" }
        classes = { "SHAMAN", "WARRIOR", "SHAMAN", "WARRIOR", "SHAMAN" }
        k = 1
    elseif state == "alone" then
        names, classes, tots, pers, k = { "Stu" }, { "SHAMAN" }, { 9000 }, { 90 }, 1
    end
    if numbers then FS.Config.Set("meters.numbers", numbers) end
    local win = W.Get(1)
    win:SetMinLook(look)
    local src = {}
    for i = 1, #names do
        if state == "fight" then
            src[i] = { name = Hide(names[i]), classFilename = classes[i], totalAmount = Hide(tots[i]), amountPerSecond = Hide(pers[i]),
                isLocalPlayer = i == k }
        else
            src[i] = { name = names[i], classFilename = classes[i], totalAmount = tots[i], amountPerSecond = pers[i], isLocalPlayer = i == k }
        end
    end
    local sum = 0
    for _, v in ipairs(tots) do sum = sum + v end
    if state == "fight" then
        __dm.sessions[CURRENT("DamageDone")] = { combatSources = src, maxAmount = Hide(tots[1]), totalAmount = Hide(sum), durationSeconds = Secret() }
        __combat = true
        Fire("PLAYER_REGEN_DISABLED")
    else
        __dm.sessions[CURRENT("DamageDone")] = { combatSources = src, maxAmount = tots[1], totalAmount = sum, durationSeconds = 41 }
    end
    win:SetMinimized(true)
    win:Refresh()
    return Json({ w = win.frame.w, h = win.frame.h, ops = Dump(win) })
end
"""


GROUP_LUA = """
-- windows joined together, drawn as one picture: axis "v" or "h"
function GroupScene(axis)
    World({})
    function UnitExists() return false end
    local function plain(ty, k)
        local src = {}
        for i, r in ipairs({ { "Gruk", "WARRIOR", 9000 }, { "Mira", "SHAMAN", 7000 }, { "Stu", "SHAMAN", 5000 }, { "Tam", "WARRIOR", 3000 } }) do
            src[i] = { name = r[1], classFilename = r[2], totalAmount = r[3] * k, amountPerSecond = r[3] * k / 100, isLocalPlayer = i == 3 }
        end
        __dm.sessions[CURRENT(ty)] = { combatSources = src, maxAmount = 9000 * k, totalAmount = 24000 * k, durationSeconds = 41 }
    end
    plain("Dps", 1); plain("HealingDone", 0.4)
    local a = W.Get(1)
    a:SetMeter("dps"); a:SetSize(262, 124)
    W.Link(W.Add({ meter = "threat", h = 80 }), a, axis == "v" and "below" or "right")
    if axis == "v" then W.Link(W.Add({ meter = "healing", h = 110 }), W.Get(2), "below") end
    W.RefreshAll()
    local list = W.Members(a)
    local p = W.panels[a.cfg.group]
    local ops = {}
    for _, role in ipairs({ "fill", "glow", "border" }) do ops[#ops + 1] = { k = "panel", role = role, c = { 0.027, 0.012, 0.102, 0.85 } } end
    local l0, t0 = a.frame:GetLeft(), a.frame:GetTop()
    for _, win in ipairs(list) do
        for _, op in ipairs(Dump(win)) do
            op.l, op.t = op.l + win.frame:GetLeft() - l0, op.t + t0 - win.frame:GetTop()
            ops[#ops + 1] = op
        end
    end
    return Json({ w = p.w, h = p.h, ops = ops })
end
"""


FIGHTS_LUA = """
-- one window clicked into a player ("spells"), or one of the frames it opens ("menu", "post", "ask")
function FightScene(what)
    World({})
    function time() return 1000000 end
    function print() end
    ForeverSTUwaveDB.meterFights = { login = 1, next = 20, list = {} }
    local list = ForeverSTUwaveDB.meterFights.list
    for i, f in ipairs({ { "Commander Mograine", 261, true }, { "Commander Mograine", 98, true, true }, { "Scarlet Monastery", 2290, nil, nil, true }, { "Scarlet Chaplain", 41 }, { "Scarlet Centurion", 22 } }) do
        list[i] = { n = i, name = f[1], dur = f[2], boss = f[3], wipe = f[4], run = f[5], at = 1000000 - (i == 2 and 172800 or 0), who = {}, rows = {} }
    end
    function GetChannelName(i) if i == 2 then return 2, "Trade - City" elseif i == 5 then return 5, "stuwavers" end return 0 end
    function IsInGuild() return true end
    function IsInGroup(c) return c == 1 end
    local win = W.Get(1)
    if what ~= "menu" then FS.MeterTest.Start(); __now = __now + 40 end
    win:SetSize(300, 190)
    win:Refresh()
    local f = win.frame
    if what == "spells" then
        win.rows[3].scripts.OnMouseUp(win.rows[3])
    elseif what == "menu" then
        win:OpenSegmentMenu(); f = ForeverSTUwaveMeterMenu
    elseif what == "post" then
        FS.MeterPost.Open(win); f = ForeverSTUwaveMeterMenu
    else
        Menu.Ask({ text = "Post to the channel", initial = "stuwavers", accept = "Post" }); f = Menu.ask
    end
    if f == win.frame then return Json(DumpScene and DumpScene(win) or { w = win.cfg.w, h = win:Height(), ops = Dump(win) }) end
    return Json({ w = f.w, h = f.h, ops = Dump({ frame = f, ui = { chrome = {} } }) })
end
"""

LOOK_NAMES = ("plate", "scoreboard", "chase", "hud")
STATES = (
    ("plain", None, "out of combat, you third of five"),
    ("fight", None, "in combat, every name and figure secret"),
    ("first", None, "out of combat, you in first place"),
    ("alone", None, "out of combat, you alone in the list"),
    ("plain", "per", "out of combat, numbers: per second"),
)
ICON_COLORS = {"classicon-shaman": (0, 112, 221), "classicon-warrior": (199, 156, 110)}
BACKDROP = (12, 7, 30, 255)
SCALE = 3


# ---- threat -------------------------------------------------------------------------------------------------------------------

THREAT_WORLD = """
    -- a party: Graxx (party1, tanking), Vexa (party2), Stu (the player), a hunter pet (partypet3 of Tolwin, party3)
    __units = {
        player = { name = "Stu", class = "SHAMAN" }, target = { name = "Bloodscalp Axe Thrower", enemy = true },
        party1 = { name = "Graxx", class = "WARRIOR" }, party2 = { name = "Vexa", class = "MAGE" },
        party3 = { name = "Tolwin", class = "HUNTER" }, partypet3 = { name = "Wolf", class = "?" },
    }
    __threat = { party1 = { true, 3, 100, 100, 1000 }, party2 = { false, 1, 64, 71, 710 }, player = { false, 1, 52.7, 58, 580 },
        partypet3 = { false, 0, 20, 22, 220 } }
    function UnitExists(u) return __units[u] ~= nil end
    function UnitCanAttack(a, u) return __units[u] ~= nil and __units[u].enemy == true end
    function UnitName(u) return __units[u] and __units[u].name end
    function UnitClass(u) local x = __units[u]; return x and x.class, x and x.class end
    function UnitIsUnit(a, b) return a == b end
    function IsInRaid() return false end
    function UnitDetailedThreatSituation(u, mob)
        local t = __threat[u]
        if not t then return nil end
        return t[1], t[2], t[3], t[4], t[5]
    end
    __sounds = 0
    function PlaySound() __sounds = __sounds + 1 end
"""

case("threat_reads_the_group_against_the_target_sorted_with_the_tank_at_100", THREAT_WORLD + """
    World({})
    local r = D.Read("threat", "current")
    yes(r.ok, "ok"); eq(r.note, nil)
    eq(r.mob, "Bloodscalp Axe Thrower")
    eq(#r.rows, 4)
    eq(r.rows[1].name, "Graxx"); eq(r.rows[1].total, 100); eq(r.rows[1].tanking, true)
    eq(r.rows[2].name, "Vexa"); eq(math.floor(r.rows[2].total + .5), 71)
    eq(r.rows[3].name, "Stu"); eq(r.rows[3].mine, true); eq(r.rows[3].rank, 3)
    eq(r.rows[4].name, "Wolf"); eq(r.rows[4].class, "HUNTER", "a pet takes its owner's class")
    -- your pull line: 580 is 52.7% of it, so it sits at 1100.6, 110% of the tank
    eq(math.floor(r.pull + .5), 110)
    yes(r.max >= r.pull, "the scale covers the pull line")
    eq(r.warn, false, "52.7% is under the default 80")
""")

case("threat_follows_what_a_friendly_target_is_fighting_and_says_when_there_is_nothing", THREAT_WORLD + """
    World({})
    __units.target = { name = "Graxx", enemy = false }
    eq(D.Read("threat", "current").note, "No target")
    __units.targettarget = { name = "Ogre", enemy = true }
    local r = D.Read("threat", "current")
    eq(r.mob, "Ogre"); eq(#r.rows, 4)
    __threat = {}
    eq(D.Read("threat", "current").note, "No threat yet")
""")

case("threat_names_carry_the_surname_and_fall_back_to_the_first_name", THREAT_WORLD + """
    World({})
    local function named(text)
        for _, r in ipairs(D.Read("threat", "current").rows) do if r.name == text then return true end end
    end
    FS.GetFullUnitName = function(u) return u == "player" and "Father Stu" or nil end
    yes(named("Father Stu")); yes(named("Vexa"), "no full name")
    FS.GetFullUnitName = function() return Secret() end
    yes(named("Vexa"), "a hidden full name")
""")

case("threat_a_secret_answer_drops_that_unit_and_is_never_computed_on", THREAT_WORLD + """
    World({})
    __threat.party2 = { Secret(), Secret(), Secret(), Secret(), Secret() }
    local r = D.Read("threat", "current")
    eq(#r.rows, 3, "Vexa dropped")
    for _, row in ipairs(r.rows) do no(row.name == "Vexa") end
    __threat = { player = { Secret(), Secret(), Secret(), Secret(), Secret() } }
    eq(D.Read("threat", "current").note, "Threat is hidden here")
""")

case("threat_warns_past_the_warn_point_once_with_the_sound_and_never_while_tanking", THREAT_WORLD + """
    World({ settings = { ["meters.threatSound"] = true } })
    __threat.player = { false, 1, 85, 90, 900 }
    local r = D.Read("threat", "current")
    eq(r.warn, true); eq(__sounds, 1)
    D.Read("threat", "current")
    eq(__sounds, 1, "once per crossing")
    __threat.player = { false, 1, 40, 50, 500 }
    eq(D.Read("threat", "current").warn, false)
    __threat.player = { false, 1, 85, 90, 900 }
    D.Read("threat", "current")
    eq(__sounds, 2, "again after dropping back")
    __threat.player = { true, 3, 100, 100, 2000 }
    local t = D.Read("threat", "current")
    eq(t.warn, false, "no warning while you tank"); eq(t.pull, nil, "no pull line while you tank")
    -- the warn point and the switch follow the page
    __threat.player = { false, 1, 85, 90, 900 }
    FS.Config.Set("meters.threatWarnAt", 90)
    eq(D.Read("threat", "current").warn, false, "85 is under 90")
    FS.Config.Set("meters.threatWarnAt", 80)
    FS.Config.Set("meters.threatWarn", false)
    eq(D.Read("threat", "current").warn, false, "the warning is off")
""")

case("threat_window_shows_the_mob_percents_tags_and_the_pull_tick", THREAT_WORLD + """
    World({})
    local win = W.Get(1)
    win:SetMeter("threat")
    eq(win.ui.title:GetText(), "THREAT")
    eq(win.ui.segment:GetText(), "BLOODSCALP AXE THROWER")
    eq(win.ui.clock:GetText(), "")
    local function shown(row) return row.value.fmt:format(unpack(row.value.args, 1, row.value.args.n)) end
    yes(shown(win.rows[1]):find("TANK") and shown(win.rows[1]):find("100%%"), shown(win.rows[1]))
    yes(shown(win.rows[2]):find("71%%"), shown(win.rows[2]))
    yes(shown(win.rows[3]):find("53%% OF PULL") and shown(win.rows[3]):find("58%%"), shown(win.rows[3]))
    -- the pull tick: on every bar at 110 of the scale, hidden with the setting off
    for i = 1, 4 do yes(win.rows[i].tick and win.rows[i].tick:IsShown(), "tick " .. i) end
    eq(win.ui.footR:GetText(), "", "no total for threat")
    FS.Config.Set("meters.threatTick", false)
    Pump(1)
    for i = 1, 4 do no(win.rows[i].tick:IsShown(), "tick off " .. i) end
    -- the segment menu has nothing to pick
    Click(win.ui.segBtn)
    local n = 0
    for _, it in ipairs(Menu.Items()) do if it.onClick then n = n + 1 end end
    eq(n, 0)
    -- the warning paints your rim amber
    __threat.player = { false, 1, 85, 90, 900 }
    win:Refresh()
    local own
    for _, row in ipairs(win.rows) do if row.shown and row.mine then own = row end end
    yes(own, "own row")
    eq(own.rimColor, FS.Theme.COLOR_AMBER, "amber rim")
    yes(shown(own):find("ffb648"), "amber tag")
""")

case("threat_minimized_looks_show_your_percent", THREAT_WORLD + """
    World({})
    local win = W.Get(1)
    win:SetMeter("threat")
    for _, look in ipairs(LOOKS) do
        win:SetMinLook(look)
        win:SetMinimized(true)
        win:Refresh()
        win:SetMinimized(false)
    end
    -- the HUD line's figure reads as a percent
    win:SetMinLook("hud")
    win:SetMinimized(true)
    local L = win.mini.looks.hud
    eq(L.big.fmt, "%s"); eq(L.big.args[1], "58%")
""")


# ---- moving, locking and snapping -----------------------------------------------------------------------------------------

SNAP_WORLD = """
    World({})
    __shift = false
    function IsShiftKeyDown() return __shift end
    -- drops window `win` with its top left at (x, y) from the top left of the screen, by a drag from its title text
    function DropAt(win, x, y, piece)
        piece = piece or win.ui.typeBtn
        local head = W.Members(win)[1]
        piece.scripts.OnMouseDown(piece, "LeftButton")
        __drag = { x - win.frame:GetLeft(), (UIH + y) - win.frame:GetTop() }
        piece.scripts.OnDragStart(piece)
        piece.scripts.OnDragStop(piece)
    end
    function At(win, x, y, msg)
        eq(win.frame:GetLeft(), x, (msg or "") .. " left"); eq(win.frame:GetTop() - UIH, y, (msg or "") .. " top")
    end
    A = W.Get(1)
    DropAt(A, 100, -100)
"""

case("move_every_part_of_the_window_drags_it_and_the_padlock_holds_it", SNAP_WORLD + """
    for i, key in ipairs({ "titleBar", "typeBtn", "segBtn" }) do
        DropAt(A, 100 + i * 50, -100, A.ui[key])
        At(A, 100 + i * 50, -100, key)
    end
    DropAt(A, 60, -60, A.frame)
    At(A, 60, -60, "the body")
    -- the release of a drag opens no menu, a plain click does
    A.ui.typeBtn.scripts.OnMouseDown(A.ui.typeBtn, "LeftButton")
    A.ui.typeBtn.scripts.OnClick(A.ui.typeBtn)
    yes(Menu.IsOpen(), "a drag by the body is over: the click counts") Menu.Close()
    DropAt(A, 100, -100)
    A.ui.typeBtn.scripts.OnClick(A.ui.typeBtn)
    no(Menu.IsOpen(), "the click that ends a drag opened the menu")
    A.ui.typeBtn.scripts.OnClick(A.ui.typeBtn)
    yes(Menu.IsOpen()) Menu.Close()
    -- one click locks: no move, no grip, saved; one click unlocks
    Click(A.ui.lock)
    eq(A.cfg.locked, true); no(A.ui.grip:IsShown(), "no grip while locked")
    eq(FS.Config.Get("meters.windows")[1].locked, true)
    DropAt(A, 400, -400)
    At(A, 100, -100, "locked")
    World({ settings = FS.Config.settings })
    A = W.Get(1)
    eq(A.cfg.locked, true, "a new session keeps the lock"); no(A.ui.grip:IsShown())
    Click(A.ui.lock)
    eq(A.cfg.locked, nil); yes(A.ui.grip:IsShown())
    DropAt(A, 400, -400)
    At(A, 400, -400, "unlocked")
""")

case("snap_a_window_dropped_under_another_joins_it_into_one_panel", SNAP_WORLD + """
    local B = W.Add({ w = 200, h = 120 })
    DropAt(B, 110, -(100 + 208 + 9))
    At(B, 100, -308, "flush under")
    eq(B.cfg.w, 262, "it takes the width of the window it joins"); eq(B.cfg.h, 120)
    local g = A.cfg.group
    yes(g and g == B.cfg.group and B:Under() and not A:Under(), "a stack")
    local p = W.panels[g]
    yes(p.shown); eq(p.w, 262); eq(p.h, 208 + 120)
    for _, w in ipairs({ A, B }) do for _, t in ipairs(w.ui.chrome) do no(t:IsShown(), "a box inside the panel") end end
    yes(B.ui.seam:IsShown() and not A.ui.seam:IsShown())
    yes(B:TitleHeight() < A:TitleHeight(), "a slim header")
    yes(B.ui.chain:IsShown() and not B.ui.lock:IsShown() and A.ui.lock:IsShown() and not A.ui.chain:IsShown())
    -- dragging either one takes both along
    DropAt(B, 500, -500)
    At(B, 500, -500); At(A, 500, -292, "the first came along")
    DropAt(A, 100, -100)
    At(A, 100, -100); At(B, 100, -308)
    -- a session later they are still one
    World({ settings = FS.Config.settings })
    A, B = W.Get(1), W.Get(2)
    At(A, 100, -100); At(B, 100, -308); yes(A.cfg.group and A.cfg.group == B.cfg.group)
    -- a third over the top: the stack keeps its place
    local C = W.Add({ h = 100 })
    DropAt(C, 95, -(100 - 100 + 4) )
    At(C, 100, 0); At(A, 100, -100); At(B, 100, -308)
    eq(W.Members(B)[1], C); eq(#W.Members(A), 3)
    -- minimizing the middle one closes the stack up, sizing one keeps the shared width
    A:SetMinimized(true)
    At(B, 100, -(100 + A:Height()), "closed up")
    A:SetMinimized(false)
    At(B, 100, -308)
    __grow = { 40, 10 }
    B.ui.grip.scripts.OnMouseDown(B.ui.grip, "LeftButton"); B.ui.grip.scripts.OnMouseUp(B.ui.grip, "LeftButton")
    eq(A.cfg.w, 302); eq(C.cfg.w, 302); eq(B.cfg.h, 130); eq(A.cfg.h, 208)
    At(B, 100, -308, "sized in place")
    eq(W.panels[A.cfg.group].w, 302)
""")

case("snap_three_minimized_windows_stay_on_their_panel_after_a_drag", SNAP_WORLD + """
    local B, C = W.Add({ h = 100 }), W.Add({ h = 100 })
    DropAt(B, 100, -308); DropAt(C, 100, -408)
    for _, w in ipairs({ A, B, C }) do w:SetMinLook("plate"); w:SetMinimized(true) end
    local h = A:Height()
    local function Flush(x, y, what)
        At(A, x, y, what); At(B, x, y - h, what); At(C, x, y - 2 * h, what)
        eq(W.panels[A.cfg.group].h, 3 * h, what)
    end
    Flush(100, -100, "minimized")
    -- an engine that holds a dragged frame to its resize bounds
    __holdbounds = true
    DropAt(C, 300, -300 - 2 * h)
    __holdbounds = nil
    eq(A.frame:GetHeight(), h, "the first window keeps its height")
    Flush(300, -300, "dragged")
    -- and a first frame left at another height does not push the others off the panel
    A.frame:SetHeight(h + 65)
    Flush(300, -300, "a stale frame")
    A:SetMinimized(false)
    At(B, 300, -300 - 208, "opened again")
""")

case("snap_a_row_side_by_side_shares_its_height_and_rows_and_stacks_do_not_mix", SNAP_WORLD + """
    local B = W.Add({ w = 200, h = 120 })
    DropAt(B, 100 + 262 + 5, -120)
    At(B, 362, -100, "beside"); eq(B.cfg.h, 208); eq(B.cfg.w, 200); eq(B.cfg.axis, "h")
    eq(B:TitleHeight(), A:TitleHeight(), "a row keeps its full titles")
    local C = W.Add({ h = 100 })
    DropAt(C, 100, -315)
    eq(C.cfg.group, nil, "no stack under a row"); At(C, 100, -315)
    -- to the left: the row keeps its place
    DropAt(A, 600, -100)
    DropAt(C, 600 - 262 - 3, -110)
    At(C, 338, -100); At(A, 600, -100); eq(W.Members(A)[1], C)
""")

case("snap_shift_and_the_chain_pull_a_window_out_and_the_setting_turns_it_off", SNAP_WORLD + """
    local B, C = W.Add({ h = 100 }), W.Add({ h = 100 })
    DropAt(B, 100, -308); DropAt(C, 100, -408)
    eq(#W.Members(A), 3)
    -- Shift pulls the middle one out and drops it without joining; the rest closes up
    __shift = true
    DropAt(B, 100, -520)
    __shift = false
    eq(B.cfg.group, nil); At(B, 100, -520); At(C, 100, -308); eq(#W.Members(A), 2)
    for _, t in ipairs(B.ui.chrome) do yes(t:IsShown(), "its own box is back") end
    -- the first one goes: the other stays where it stands and the group is over
    __shift = true
    DropAt(A, 900, -100)
    __shift = false
    eq(C.cfg.group, nil); At(C, 100, -308)
    for _, p in pairs(W.panels) do no(p.shown, "a panel with no group") end
    -- the chain
    DropAt(B, 100, -408)
    eq(#W.Members(C), 2)
    Click(B.ui.chain)
    eq(B.cfg.group, nil); yes(B.frame:GetLeft() > 100, "it steps aside")
    -- off, nothing joins
    FS.Config.Set("meters.snap", false)
    DropAt(B, 100, -410)
    eq(B.cfg.group, nil); At(B, 100, -410)
    -- the distance is the page's
    FS.Config.Set("meters.snap", true)
    DropAt(B, 100, -428)
    eq(B.cfg.group, nil, "20 is past 12")
    FS.Config.Set("meters.snapDistance", 24)
    DropAt(B, 100, -428)
    yes(B.cfg.group, "20 is within 24")
    -- closing one ends the pair, Reset positions ends every group
    W.Close(B.id)
    eq(C.cfg.group, nil); At(C, 100, -308)
    DropAt(A, 100, -90)
    yes(A.cfg.group)
    W.ResetPositions()
    eq(A.cfg.group, nil); eq(C.cfg.group, nil)
""")

case("snap_the_guide_shows_while_a_drag_is_near_and_the_lock_covers_the_group", SNAP_WORLD + """
    local B = W.Add({ h = 100 })
    DropAt(B, 600, -100)
    local tb = B.ui.titleBar
    tb.scripts.OnDragStart(tb)
    W.guide.scripts.OnUpdate(W.guide, 0.1)
    no(W.guide.line:IsShown(), "nothing near")
    B.frame.pts = { { point = "TOPLEFT", rel = UIParent, relPoint = "TOPLEFT", x = 104, y = -312 } }
    W.guide.scripts.OnUpdate(W.guide, 0.1)
    yes(W.guide.line:IsShown(), "the guide"); eq(W.guide.line.w, 262)
    __drag = { 0, 0 }
    tb.scripts.OnDragStop(tb)
    eq(W.guide.scripts.OnUpdate, nil, "nothing runs once the drag is over"); no(W.guide:IsShown())
    yes(B.cfg.group)
    Click(A.ui.lock)
    eq(B.cfg.locked, true); no(B.ui.grip:IsShown())
    DropAt(B, 700, -700)
    At(B, 100, -308, "the group is locked")
    -- the layout editor moves the group by any of its handles
    local P = FS.LayoutEdit.pieces["meters.2"].provider
    local x, y = P.Offsets()
    yes(P.Move(x + 50, y - 20))
    At(A, 150, -120); At(B, 150, -328)
""")

case("title_a_longer_meter_name_is_never_cut_to_the_width_of_the_last_one", THREAT_WORLD + """
    World({})
    local win = W.Get(1)
    -- the client's own answer: a text with a width set is measured cut to it
    win.ui.title.GetStringWidth = function(self)
        local w = 7 * #(self.text or "")
        return self.w > 0 and math.min(w, self.w) or w
    end
    win:SetMeter("dps")
    win:SetMeter("threat")
    yes(win.ui.title.placed.w >= 7 * 6, "THREAT has " .. win.ui.title.placed.w)
    no(win.ui.clock:IsShown(), "threat has no clock")
    win:SetMeter("dps")
    yes(win.ui.title.placed.w < 7 * 4); yes(win.ui.clock:IsShown())
""")

def _color(c, extra=1.0):
    a = c[3] if len(c) > 3 else 1.0
    return tuple(int(round(max(0.0, min(1.0, v)) * 255)) for v in (c[0], c[1], c[2])) + (int(round(max(0.0, min(1.0, a * extra)) * 255)),)


def _cut_polygon(left, top, w, h, c):
    """A box with its top left and bottom right corners cut by c (all in pixels already scaled)."""
    return [(left + c, top), (left + w, top), (left + w, top + h - c), (left + w - c, top + h), (left, top + h), (left, top + c)]


def _draw_ops(canvas, ox, oy, scene, font_path):
    from PIL import Image, ImageDraw, ImageFont

    S = SCALE
    W, H = scene["w"], scene["h"]
    fonts: dict[int, object] = {}

    def font(px: float):
        size = max(6, int(round(px * S)))
        if size not in fonts:
            fonts[size] = ImageFont.truetype(str(font_path), size)
        return fonts[size]

    def layer():
        return Image.new("RGBA", canvas.size, (0, 0, 0, 0))

    def box(op):
        return ox + op["l"] * S, oy + op["t"] * S, op["w"] * S, op["h"] * S

    out = canvas
    for op in scene["ops"]:
        k = op["k"]
        lay = layer()
        d = ImageDraw.Draw(lay)
        if k == "panel":
            c = 6 * S
            if op["role"] == "fill":
                d.polygon(_cut_polygon(ox, oy, W * S, H * S, c), fill=_color(op["c"]))
            else:
                cyan = (0.133, 0.878, 1.0, 1.0)
                pts = _cut_polygon(ox, oy, W * S - 1, H * S - 1, c)
                if op["role"] == "glow":
                    d.line(pts + [pts[0]], fill=_color(cyan, 0.16), width=3 * S, joint="curve")
                else:
                    d.line(pts + [pts[0]], fill=_color(cyan), width=S, joint="curve")
        elif k == "rect":
            l, t, w, h = box(op)
            x0, y0, x1, y1 = int(round(l)), int(round(t)), int(round(l + w)) - 1, int(round(t + h)) - 1
            if x1 < x0 or y1 < y0:
                continue
            if "grad" in op:
                orient, lo, hi = op["grad"]
                if orient == "VERTICAL":
                    n = max(1, y1 - y0)
                    for i in range(y1 - y0 + 1):
                        f = 1 - i / n  # the max colour is at the top
                        col = [lo[j] + (hi[j] - lo[j]) * f for j in range(4)]
                        d.line([(x0, y0 + i), (x1, y0 + i)], fill=_color(col))
                else:
                    n = max(1, x1 - x0)
                    for i in range(x1 - x0 + 1):
                        f = i / n
                        col = [lo[j] + (hi[j] - lo[j]) * f for j in range(4)]
                        d.line([(x0 + i, y0), (x0 + i, y1)], fill=_color(col))
            else:
                d.rectangle([x0, y0, x1, y1], fill=_color(op["c"]))
        elif k == "tri":
            l, t, w, h = box(op)
            d.polygon([(l, t + h), (l + w, t), (l + w, t + h)], fill=_color(op["c"]))
        elif k == "plate":
            l, t, w, h = box(op)
            d.polygon(_cut_polygon(l, t, w, h, op["c"] * S), fill=_color(op["fill"], op["a"]))
        elif k == "atlas":
            l, t, w, h = box(op)
            col = ICON_COLORS.get(op["atlas"], (64, 232, 255))
            cut = 3 * S
            d.polygon(_cut_polygon(l, t, w, h, cut), fill=(0, 0, 0, 255))
            d.polygon(_cut_polygon(l + S, t + S, w - 2 * S, h - 2 * S, cut - S), fill=col + (255,))
        elif k == "text":
            l, t, w, h = box(op)
            f = font(op["size"])
            text = op["text"]
            while text and f.getlength(text) > w + S:
                text = text[:-1]
            if not text:
                continue
            col = _color(op["c"], op["a"])
            cy = t + h / 2
            stroke = max(1, S // 2)
            if op["just"] == "LEFT":
                xy, anchor = (l, cy), "lm"
            elif op["just"] == "RIGHT":
                xy, anchor = (l + w, cy), "rm"
            else:
                xy, anchor = (l + w / 2, cy), "mm"
            d.text(xy, text, font=f, fill=col, anchor=anchor, stroke_width=stroke, stroke_fill=(0, 0, 0, col[3]))
        out = Image.alpha_composite(out, lay)
    return out


def render_pngs(outdir: Path) -> int:
    """Draws every look in every state to outdir/meters-min-<look>-<date>.png and prints the paths."""
    import datetime
    import json

    from PIL import Image, ImageDraw, ImageFont

    font_path = ADDON / "Media" / "Fonts" / "MononokiNerdFontMono-Bold.ttf"
    advance = ImageFont.truetype(str(font_path), 100).getlength("M") / 100
    rt = LuaRuntime(unpack_returned_tuples=False)
    rt.globals().SOURCES = rt.table_from({rel: source(rel) for rel in FILES})
    rt.globals().__files = rt.table_from(list(FILES))
    rt.globals().PAGE_SRC = source(PAGE)
    rt.globals().ADVANCE = advance
    rt.execute(MOCK)
    rt.execute("World({})")
    rt.execute(RENDER_LUA)
    rt.execute(GROUP_LUA)
    rt.execute(FIGHTS_LUA)
    scene = rt.eval("Scene")
    stamp = datetime.date.today().isoformat()
    outdir.mkdir(parents=True, exist_ok=True)
    caption_font = ImageFont.truetype(str(font_path), 11 * SCALE // 2)
    pad = 14 * SCALE
    for axis, name in (("v", "stack"), ("h", "row")):
        data = json.loads(rt.eval("GroupScene")(axis))
        canvas = Image.new("RGBA", (int(data["w"] * SCALE) + 2 * pad, int(data["h"] * SCALE) + 2 * pad), BACKDROP)
        path = outdir / f"meters-group-{name}-{stamp}.png"
        _draw_ops(canvas, pad, pad, data, font_path).convert("RGB").save(path)
        print(path)
    for what in ("spells", "menu", "post", "ask"):
        data = json.loads(rt.eval("FightScene")(what))
        canvas = Image.new("RGBA", (int(data["w"] * SCALE) + 2 * pad, int(data["h"] * SCALE) + 2 * pad), BACKDROP)
        path = outdir / f"meters-fights-{what}-{stamp}.png"
        _draw_ops(canvas, pad, pad, data, font_path).convert("RGB").save(path)
        print(path)
    for look in LOOK_NAMES:
        scenes = []
        for state, numbers, caption in STATES:
            data = json.loads(scene(look, state, numbers))
            scenes.append((caption, data))
        width = int(round(max(d["w"] for _, d in scenes) * SCALE)) + 2 * pad
        height = int(round(sum(d["h"] * SCALE + 2 * pad + 12 * SCALE for _, d in scenes)))
        canvas = Image.new("RGBA", (width, height), BACKDROP)
        y = 0
        for caption, data in scenes:
            ImageDraw.Draw(canvas).text((pad, y + 6 * SCALE), f"{look}: {caption}", font=caption_font, fill=(150, 140, 190, 255), anchor="lm")
            y += 12 * SCALE
            canvas = _draw_ops(canvas, pad, y + pad, data, font_path)
            y += data["h"] * SCALE + 2 * pad
        path = outdir / f"meters-min-{look}-{stamp}.png"
        canvas.convert("RGB").save(path)
        print(path)
    return 0


case("shown_one_switch_hides_every_window_and_group_panel_reads_nothing_and_comes_back", """
    World({})
    local W = FS.MeterWindow
    W.Add()
    local a, b = W.List()[1], W.List()[2]
    assert(a.frame:GetParent() == W.Stage() and b.frame:GetParent() == W.Stage(), 'a window outside the stage')
    assert(W.Shown() and W.Stage():IsShown(), 'not shown by default')
    W.Toggle()
    assert(not W.Shown() and not W.Stage():IsShown() and FS.Config.Get('meters.shown') == false, 'not hidden, or not kept')
    assert(#W.List() == 2 and a.frame:IsShown(), 'a window lost its own state')
    W.Toggle()
    assert(W.Shown() and W.Stage():IsShown(), 'did not come back')
    W.SetShown(false)
    W.Add()
    assert(W.Shown(), 'a new window stayed hidden')
""")

case("menu_is_as_wide_as_its_longest_line_and_goes_back_to_its_own_width", """
    World()
    local M = Menu
    local from = CreateFrame('Frame', nil, UIParent)
    local function open(text, value)
        M.Close()
        M.Open(from, { { text = 'Current', onClick = function() end }, { text = text, value = value, onClick = function() end } })
        return M.rows[2].placed.w
    end
    open('Overall')
    -- cut to a set width like the client, 7 a letter without one
    M.rows[1].label.GetStringWidth = function(self) local w = #(self.text or '') * 7; return (self.w or 0) > 0 and math.min(w, self.w) or w end
    local base = open('Overall')
    local long = '(!) High Inquisitor Longname [12:48]'
    local w = open(long)
    assert(w > base and w >= #long * 6.5, 'cut: ' .. w)
    assert(open(string.rep('x', 200)) <= 380, 'no limit')
    assert(open('Overall') == base, 'the width stuck')
""")

case("test_fight_plays_in_a_window_left_on_a_saved_fight_and_the_fight_comes_back", """
    World()
    __dm.list = { { sessionID = 83, name = "Boss", durationSeconds = 95 } }
    local win = W.List()[1]
    win:SetSegment(83)
    FS.MeterTest.Start()
    local function total()
        local res = D.Read(win.cfg.meter, win.cfg.segment)
        return res.rows[1].total, D.Clock(win.cfg.segment)
    end
    __now = __now + 10
    W.RefreshAll()
    eq(win.ui.segment:GetText(), "TEST")
    local a, clock = total()
    eq(clock, 10)
    __now = __now + 20
    local b = total()
    yes(b > a, "the window stands still")
    FS.MeterTest.Stop()
    eq(win.cfg.segment, 83, "the saved fight was dropped")
""")

case("test_fight_bars_are_as_long_as_each_fighters_share_of_the_top_one", """
    World()
    local win = W.List()[1]
    FS.MeterTest.Start()
    __now = __now + 40
    for _, key in ipairs({ "damage", "dps", "healing", "hps", "taken" }) do
        win:SetMeter(key)
        W.RefreshAll()
        local res = D.Read(key, win.cfg.segment)
        local top, sum = res.rows[1].total, 0
        for _, r in ipairs(res.rows) do sum = sum + r.total end
        eq(res.max, top, key); eq(res.total, sum, key)
        eq(win.rows[1].bar.value, win.rows[1].bar.maxv, key .. ": the top bar is full")
        yes(win.rows[2].bar.value < win.rows[2].bar.maxv, key .. ": the second bar is full too")
    end
""")


FIGHT_WORLD = """
    __time = 1000000
    function time() return __time end
    __place = { "Kalimdor", "none", 0, "", 0, 0, false, 1 }
    function GetInstanceInfo() return unpack(__place) end
    __printed = {}
    function print(s) __printed[#__printed + 1] = s end
    -- the game's fight `id`: its name, its length, the damage done by each of FiveSources times `k`
    function GameFight(id, name, dur, k)
        for i = #__dm.list, 1, -1 do if __dm.list[i].sessionID == id then table.remove(__dm.list, i) end end
        table.insert(__dm.list, { sessionID = id, name = name, durationSeconds = dur })
        local src = {}
        for i, s in ipairs(FiveSources()) do src[i] = { s[1], s[2], s[3] * k, s[4] * k, s[5] } end
        SetSession(BYID(id, "DamageDone"), src, 25000 * k, 9000 * k)
        SetSession(BYID(id, "Dps"), src, 25000 * k, 9000 * k)
    end
    -- a fight begins, happens and ends, and the timers after it run
    function Fight(id, name, dur, k, ended)
        __combat = true; Fire("PLAYER_REGEN_DISABLED")
        if ended then Fire("ENCOUNTER_END", 1, name, 1, 5, ended == "kill" and 1 or 0) end
        __combat = false; Fire("PLAYER_REGEN_ENABLED")
        GameFight(id, name, dur, k or 1)
        for _ = 1, 3 do RunTimers() end
    end
    function Enter(login, place)
        if place then __place = place end
        Fire("PLAYER_ENTERING_WORLD", login == true, false)
        for _ = 1, 3 do RunTimers() end
    end
    function BootFights(opts)
        World(opts)
        C_DamageMeter.ResetAllCombatSessions = function()
            __resets = (__resets or 0) + 1
            __dm.list, __dm.sessions = {}, {}
            Fire("DAMAGE_METER_RESET")
        end
        F, P = FS.MeterFights, FS.MeterPost
        __resets = 0
        Enter(true)
    end
    function Names(list)
        local out = {}
        for i, s in ipairs(list) do out[i] = s.name end
        return table.concat(out, "|")
    end
    function Item(text)
        for i, it in ipairs(Menu.Items()) do if it.text == text then return i, it end end
        error("no line " .. text, 2)
    end
"""

case("fights_are_copied_after_combat_and_outlive_the_games_own", FIGHT_WORLD + """
    BootFights()
    Fight(3, "Scarlet Monk", 41)
    local _, others = F.List()
    eq(#others, 1); eq(others[1].name, "Scarlet Monk"); eq(others[1].duration, 41); yes(F.Is(others[1].id))
    -- a new login: the game has nothing, its ids start over
    __dm.list, __dm.sessions = {}, {}
    __time = __time + 86400 * 2
    Enter(true)
    local seg = others[1].id
    local r = D.Read("damage", seg)
    eq(#r.rows, 5); eq(r.rows[1].name, "Gruk"); eq(r.rows[1].total, 9000); eq(r.rows[1].per, 90); eq(r.rows[1].class, "WARRIOR")
    eq(r.rows[3].mine, true); eq(r.max, 9000); eq(r.total, 25000); eq(r.rows[5].rank, 5)
    eq(D.Read("dps", seg).rows[1].key, 90); eq(D.Clock(seg), 41)
    eq(D.Read("healing", seg).note, "Nothing recorded")
    Fight(3, "Other mob", 12)
    _, others = F.List()
    eq(Names(others), "Other mob|Scarlet Monk, 2 days ago", "the same id in another login is another fight")
    eq(D.Read("damage", "fight:99").note, "This fight is no longer saved")
""")

case("fights_with_a_secret_wait_and_nothing_secret_is_saved", FIGHT_WORLD + """
    BootFights()
    GameFight(3, "Boss", 60, 1)
    __dm.sessions[BYID(3, "DamageDone")].combatSources[2].totalAmount = Secret()
    Fire("PLAYER_REGEN_ENABLED")
    for _ = 1, 20 do RunTimers() end
    eq(#ForeverSTUwaveDB.meterFights.list, 0, "nothing half read")
    eq(RunTimers(), 0, "it does not try for ever")
    GameFight(3, "Boss", 60, 1)
    Fire("DAMAGE_METER_COMBAT_SESSION_UPDATED")
    for _ = 1, 3 do RunTimers() end
    eq(#ForeverSTUwaveDB.meterFights.list, 1)
    local function walk(t) for k, v in pairs(t) do no(issecretvalue(v), "a secret was saved"); if type(v) == "table" then walk(v) end end end
    walk(ForeverSTUwaveDB.meterFights)
""")

case("fights_a_boss_is_known_marked_as_a_wipe_and_never_dropped", FIGHT_WORLD + """
    BootFights({ settings = { ["meters.keepFights"] = 5 } })
    Fight(1, "Gravelmaw", 60, 1, "wipe")
    Fight(2, "Gravelmaw", 90, 1, "kill")
    Fight(3, "(!) The Hollow King", 120)
    for i = 4, 15 do Fight(i, "Mob " .. i, 10 + i) end
    local bosses, others = F.List()
    eq(Names(bosses), "The Hollow King|Gravelmaw|Gravelmaw (wipe)")
    eq(ForeverSTUwaveDB.meterFights.list[1].name, "Mob 15")
    eq(select(2, F.Count()), 5); eq(F.Count(), 3)
    -- what was dropped stays dropped at the next sweep (the game still has it)
    Fire("PLAYER_REGEN_ENABLED"); for _ = 1, 3 do RunTimers() end
    eq(select(2, F.Count()), 5); eq(ForeverSTUwaveDB.meterFights.list[1].name, "Mob 15")
    -- the encounter's end can come after its fight was copied
    Fight(16, "Late One", 33)
    Fire("ENCOUNTER_END", 1, "Late One", 1, 5, 0); for _ = 1, 3 do RunTimers() end
    eq(Names((F.List())):sub(1, 15), "Late One (wipe)")
""")

case("fights_a_creature_named_like_the_boss_is_not_it_and_a_late_read_keeps_the_wipe", FIGHT_WORLD + """
    BootFights()
    Fight(1, "Gravelmaw Whelp", 20)
    __combat = true; Fire("PLAYER_REGEN_DISABLED"); Fire("ENCOUNTER_END", 1, "Gravelmaw", 1, 5, 0)
    __combat = false
    GameFight(2, "(!) Gravelmaw", 50, 1)
    __dm.sessions[BYID(2, "DamageDone")].combatSources[1].totalAmount = Secret()
    Fire("PLAYER_REGEN_ENABLED"); RunTimers()
    eq(F.Count(), 0)
    -- starting over now would lose it
    eq(F.ResetNow(), false); eq(__resets, 0); yes(__printed[#__printed]:find("after the fight", 1, true))
    GameFight(2, "(!) Gravelmaw", 50, 1)
    for _ = 1, 3 do RunTimers() end
    local bosses, others = F.List()
    eq(Names(bosses), "Gravelmaw (wipe)"); eq(Names(others), "Gravelmaw Whelp")
""")

case("fights_a_reload_inside_after_installing_keeps_the_run_and_a_dropped_number_goes_back_to_current", FIGHT_WORLD + """
    BootFights({ settings = { ["meters.keepTrash"] = false } })
    ForeverSTUwaveDB.meterFights.place = nil
    __place = { "Scarlet Monastery", "party", 1, "", 5, 0, false, 189 }
    Fire("PLAYER_ENTERING_WORLD", false, true); eq(__resets, 0)
    Fight(3, "Mob", 20)
    local win = W.Get(1)
    win:SetSegment(3); eq(win.cfg.segment, 3)
    yes(F.Reset()); eq(win.cfg.segment, "current")
    FS.Config.Get("meters.windows")[1].segment = 3
    W.Load(); eq(W.Get(1).cfg.segment, "current", "a number the game does not have")
""")

case("fights_other_fights_can_be_left_out", FIGHT_WORLD + """
    BootFights({ settings = { ["meters.keepTrash"] = false } })
    Fight(1, "Mob", 20)
    Fight(2, "(!) Boss", 40)
    local b, o = F.Count()
    eq(b, 1); eq(o, 0)
    local _, others = F.List()
    eq(#others, 1, "the game's own is still in the list"); eq(others[1].id, 1)
""")

case("fights_a_new_instance_starts_overall_over_and_the_run_is_one_entry", FIGHT_WORLD + """
    BootFights()
    Fight(1, "Boar", 9)
    local SM = { "Scarlet Monastery", "party", 1, "", 5, 0, false, 189 }
    Enter(false, SM)
    eq(__resets, 1); eq(select(2, F.Count()), 1, "the boar was kept")
    Fight(1, "Monk", 20)
    SetSession(OVERALL("DamageDone"), FiveSources(), 25000, 9000); __dm.duration[SESSION_ID.Overall] = 55
    Fight(2, "(!) Mograine", 35)
    local _, others = F.List()
    eq(others[1].name, "Scarlet Monastery (whole run)"); eq(others[1].duration, 55)
    -- out to repair and back: the same run; a reload inside: the same run
    Enter(false, { "Kalimdor", "none", 0, "", 0, 0, false, 1 }); __time = __time + 600; Enter(false, SM); Enter(false, SM)
    eq(__resets, 1)
    Fight(3, "Chaplain", 14)
    _, others = F.List()
    local runs = 0
    for _, s in ipairs(others) do if s.name:find("whole run") then runs = runs + 1 end end
    eq(runs, 1, "one entry for one run")
    -- a battleground is kept as one
    Enter(false, { "Warsong Gulch", "pvp", 0, "", 10, 0, false, 489 })
    eq(__resets, 2)
    SetSession(OVERALL("DamageDone"), FiveSources(), 25000, 9000)
    Fight(1, "Skirmish", 8); Fight(2, "Skirmish", 9)
    _, others = F.List()
    local wsg, sk = 0, 0
    for _, s in ipairs(others) do
        if s.name == "Warsong Gulch (whole battle)" then wsg = wsg + 1 end
        if s.name == "Skirmish" and F.Is(s.id) then sk = sk + 1 end
    end
    eq(wsg, 1); eq(sk, 0)
    -- by hand: nothing happens at the door
    FS.Config.Set("meters.newInstance", "hand"); Enter(false, SM); eq(__resets, 2)
    -- ask: only on the answer
    FS.Config.Set("meters.newInstance", "ask"); Enter(false, { "Gnomeregan", "party", 1, "", 5, 0, false, 90 }); eq(__resets, 2)
    yes(Menu.ask:IsShown()); Click(Menu.ask.yes); eq(__resets, 3); no(Menu.ask:IsShown())
""")

case("fights_menu_lists_bosses_and_others_and_clear_asks_before_the_bosses", FIGHT_WORLD + """
    BootFights()
    local win = W.Get(1)
    Fight(1, "(!) Boss", 90)
    for i = 2, 15 do Fight(i, "Mob " .. i, 10 + i) end
    Click(win.ui.segBtn)
    Item("BOSSES"); Item("OTHER FIGHTS"); Item("Mob 15")
    local at, more = Item("more..."); eq(more.value, "6")
    Menu.Choose(at); yes(Menu.IsOpen()); Item("Mob 2")
    local _, boss = Item("Boss"); eq(boss.value, "1:30")
    Menu.Choose((Item("Boss")))
    eq(win.ui.segment:GetText(), "BOSS"); eq(win.ui.clock:GetText(), "1:30"); eq(win.rows[1].name.text, "Gruk")
    eq(FS.Config.Get("meters.windows")[1].segment, win.cfg.segment, "the pick is saved")
    W.Load(); eq(W.Get(1).ui.segment:GetText(), "BOSS", "and comes back")
    win = W.Get(1)
    Click(win.ui.segBtn); Menu.Choose((Item("Clear saved fights")))
    local b, o = F.Count(); eq(b, 1); eq(o, 0)
    local _, others = F.List(); eq(#others, 0, "cleared ones do not come back from the game's list")
    yes(Menu.ask:IsShown(), "it asks"); Click(Menu.ask.no); eq(F.Count(), 1)
    Click(win.ui.segBtn); Menu.Choose((Item("Clear saved fights"))); Click(Menu.ask.yes)
    eq(F.Count(), 0); eq(win.cfg.segment, "current")
    Click(win.ui.segBtn); Menu.Choose((Item("Reset overall"))); Click(Menu.ask.yes); eq(__resets, 1)
""")

case("menu_a_long_list_scrolls_with_the_wheel", """
    World()
    local items, picked = {}, nil
    for i = 1, 60 do items[i] = { text = "L" .. i, onClick = function() picked = i end } end
    Menu.Open(CreateFrame("Frame", nil, UIParent), items)
    local shown = 0
    for _, r in ipairs(Menu.rows) do if r:IsShown() then shown = shown + 1 end end
    eq(shown, 28)
    local wheel = ForeverSTUwaveMeterMenu.scripts.OnMouseWheel
    wheel(nil, 1); eq(Menu.rows[1].label.text, "L1")
    for _ = 1, 40 do wheel(nil, -1) end
    eq(Menu.rows[28].label.text, "L60"); yes(ForeverSTUwaveMeterMenu.thumb:IsShown())
    Click(Menu.rows[28]); eq(picked, 60)
""")

SPELL_WORLD = FIGHT_WORLD + """
    C_Spell = { GetSpellName = function(id) return ({ [1] = "Bolt", [2] = "Shock", [3] = "Bite" })[id] end, GetSpellTexture = function(id) return 1000 + id end }
    __asked = nil
    function SpellApi()
        local function answer(guid)
            if issecretvalue(guid) then error("a secret was asked about") end
            return { combatSpells = { { spellID = 2, totalAmount = 1000, amountPerSecond = 10 }, { spellID = 1, totalAmount = 5000, amountPerSecond = 50 },
                { spellID = 3, totalAmount = 1000, amountPerSecond = 10, creatureName = "Wolf" } }, totalAmount = 7000, maxAmount = 5000 }
        end
        C_DamageMeter.GetCombatSessionSourceFromID = function(id, ty, guid) __asked = { id, ty, guid }; return answer(guid) end
        C_DamageMeter.GetCombatSessionSourceFromType = function(st, ty, guid) __asked = { st, ty, guid }; return answer(guid) end
    end
    function Up(row) row.scripts.OnMouseDown(row); row.scripts.OnMouseUp(row) end
"""

case("spells_a_click_on_a_player_lists_them_and_a_click_goes_back", SPELL_WORLD + """
    BootFights(); SpellApi()
    SetSession(CURRENT("DamageDone"), FiveSources(), 25000, 9000)
    local win = W.Get(1); win:Refresh()
    Up(win.rows[2])
    eq(win.ui.segment:GetText(), "< MIRA"); eq(__asked[3], "Player-2"); eq(win:RowCount(), 3)
    eq(win.rows[1].name.text, "Bolt"); eq(win.rows[1].icon.tex, 1001); eq(win.rows[3].name.text, "Bite (Wolf)")
    eq(win.rows[1].value.args[2], 71); eq(win.rows[1].bar.value, 5000); eq(win.rows[1].bar.maxv, 5000)
    Up(win.rows[1]); eq(win.rows[2].name.text, "Mira"); eq(win.rows[2].icon.tc[1], 0, "the class icon is whole again")
    Up(win.rows[2]); Click(win.ui.segBtn); eq(win.rows[2].name.text, "Mira"); no(Menu.IsOpen())
    -- a drag that ends on a row is no click
    local row = win.rows[2]
    row.scripts.OnMouseDown(row); row.scripts.OnDragStart(row); row.scripts.OnDragStop(row); row.scripts.OnMouseUp(row)
    eq(win.detail, nil)
    -- a fight takes it back to the list, and nothing can be clicked into while the figures are secret
    Up(win.rows[2]); yes(win.detail)
    SecretFight(5, 3); win:Refresh(); eq(win.detail, nil)
    Up(win.rows[2]); eq(win.detail, nil)
""")

case("spells_of_a_saved_fight_last_until_the_game_drops_it", SPELL_WORLD + """
    BootFights(); SpellApi()
    Fight(7, "(!) Boss", 60)
    local win = W.Get(1)
    win:SetSegment((F.List())[1].id)
    Up(win.rows[1]); eq(__asked[1], 7); eq(win.rows[1].name.text, "Bolt")
    __dm.list, __dm.sessions = {}, {}; Enter(true); win:Leave(); win:Refresh()
    eq(win.rows[1].name.text, "Gruk")
    Up(win.rows[1]); eq(win.ui.empty.text, D.NO_SPELLS:upper()); Click(win.ui.segBtn); eq(win.rows[1].name.text, "Gruk")
""")

case("spells_the_tooltip_has_the_share_and_the_top_ones_and_can_be_off", SPELL_WORLD + """
    BootFights(); SpellApi()
    local said = {}
    GameTooltip = { SetOwner = function() said = {} end, SetText = function(_, t) said[1] = t end, AddLine = function(_, t) said[#said + 1] = t end,
        AddDoubleLine = function(_, a, b) said[#said + 1] = a .. "=" .. b end, Show = function() end, Hide = function() said = {} end }
    SetSession(CURRENT("DamageDone"), FiveSources(), 25000, 9000)
    local win = W.Get(1); win:Refresh()
    local row = win.rows[1]
    row.scripts.OnEnter(row)
    local all = table.concat(said, "|")
    yes(all:find("Gruk|Damage Done=9.0K|Per second=90|Share=36.0%", 1, true) and all:find("Bolt=5.0K (71%)", 1, true), all); yes(row.hover:IsShown())
    row.scripts.OnLeave(row); eq(#said, 0); no(row.hover:IsShown())
    FS.Config.Set("meters.rowTips", false); row.scripts.OnEnter(row); eq(#said, 0)
""")

case("spells_the_test_fight_has_some_on_every_meter_that_can_be_clicked", SPELL_WORLD + """
    BootFights()
    local win = W.Get(1)
    FS.MeterTest.Start(); __now = __now + 40
    for _, key in ipairs({ "damage", "dps", "healing", "taken", "enemy", "interrupts" }) do
        win:SetMeter(key); Up(win.rows[1]); yes(win:RowCount() > 0, key .. " has none"); win:Leave()
    end
    eq(#ForeverSTUwaveDB.meterFights.list, 0, "nothing of it is saved")
""")

case("post_writes_the_window_as_plain_lines_where_it_is_told", SPELL_WORLD + """
    __sent = {}
    __locked = false
    C_ChatInfo = { InChatMessagingLockdown = function() return __locked end, SendChatMessage = function(m, k, _, t) __sent[#__sent + 1] = k .. (t and ":" .. t or "") .. " " .. m end }
    function IsInGroup(c) return c == 1 end
    function IsInRaid() return false end
    function IsInGuild() return true end
    function GetChannelName(i) if i == 2 or i == "Trade" then return 2, "Trade" elseif i == 5 or i == "stuwavers" then return 5, "stuwavers" end return 0 end
    BootFights()
    SetSession(CURRENT("DamageDone"), FiveSources(), 25000, 9000); __dm.duration[SESSION_ID.Current] = 74
    local win = W.Get(1); win:Refresh()
    local function open() Click(win.ui.gear); Menu.Choose((Item("Post to chat..."))) end
    open()
    Item("Party"); Item("Guild"); Item("2. Trade")
    for _, it in ipairs(Menu.Items()) do no(it.text == "Raid" or it.text == "Officer" or it.text == "Instance", "not in one") end
    Menu.Choose((Item("Lines"))); Menu.Choose((Item("Lines"))); eq(select(2, Item("Lines")).value, "Top 3")
    Menu.Choose((Item("Party")))
    eq(table.concat(__sent, "|"), "PARTY Damage Done, Current (1:14)|PARTY 1. Gruk 9.0K (90)|PARTY 2. Mira 7.0K (70)|PARTY 3. Stu 5.0K (50)")
    __sent = {}; open(); Menu.Choose((Item("5. stuwavers"))); eq(__sent[1], "CHANNEL:5 Damage Done, Current (1:14)")
    -- typed: a channel, a name
    __sent = {}; open(); Menu.Choose((Item("Other channel..."))); Menu.ask.box:SetText(" Trade "); Menu.ask.box.scripts.OnEnterPressed(); eq(#__sent, 4)
    yes(__sent[1]:find("^CHANNEL:2 "))
    __sent = {}; open(); Menu.Choose((Item("Other channel..."))); Menu.ask.box:SetText("nowhere"); Click(Menu.ask.yes); eq(#__sent, 0)
    open(); Menu.Choose((Item("Whisper..."))); Menu.ask.box:SetText("Mira"); Click(Menu.ask.yes); yes(__sent[1]:find("^WHISPER:Mira "))
    -- refused: chat locked, a fight on
    __sent = {}; __locked = true; no(P.Send(win, "SAY")); __locked = false
    SecretFight(5, 3); no(P.Send(win, "SAY")); eq(#__sent, 0)
    __combat = false; Fire("PLAYER_REGEN_ENABLED")
    -- the test fight is never sent
    FS.MeterTest.Start(); __now = __now + 30; yes(P.Send(win, "GUILD")); eq(#__sent, 0)
""")


def run_case(body: str) -> str | None:
    rt = LuaRuntime(unpack_returned_tuples=False)
    try:
        rt.globals().SOURCES = rt.table_from({rel: source(rel) for rel in FILES})
        rt.globals().__files = rt.table_from(list(FILES))
        rt.globals().PAGE_SRC = source(PAGE)
        rt.execute(MOCK)
        # a case that runs away fails at once (the instruction budget), it never hangs
        rt.execute('debug.sethook(function() error("case ran past its instruction budget", 2) end, "", 20000000)')
        rt.execute("local function main()\n" + body + "\nend\nreturn main()")
    except LuaError as exc:
        return str(exc)
    return None


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--png":
        return render_pngs(Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent / "debug")
    failures = 0
    for name, body in CASES:
        err = run_case(body)
        if err is None:
            print(f"ok    {name}")
        else:
            failures += 1
            print(f"FAIL  {name}: {' '.join(err.splitlines()[:2])[:400]}")
    print(f"{len(CASES) - failures}/{len(CASES)} meters checks passed")
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
