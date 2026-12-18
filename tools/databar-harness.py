#!/usr/bin/env python3
"""Headless check of DataBar.lua's STATUS segment (the ForeverStatusStrip lattice drawn inside the bar).

Runs the real addons/forever-stuwave/DataBar.lua under lupa against a small mock WoW API (a
layout harness: widgets record size, anchors, shown state and HookScript lists; every other
widget method is a no-op). It pins the behaviour the bar promises:

  * no ForeverStatusStripFrame, or one that is hidden: the segments share the full width equally,
    no gap, STATUS hidden (the bar lays out exactly as it did before STATUS existed);
  * bridge shown: STATUS sits between BAGS and TIME, takes the label + the bridge's PHYSICAL
    footprint converted to bar units at the bar's effective scale, and the other segments share
    the remainder equally; /fsstrip hide|show (the bridge's OnHide/OnShow) flips it live;
  * the width follows a UI scale change, and a bar too short for the lattice logs once;
  * COMBAT: the bar is restricted (the XP bar is anchored to it, the control deck chassis to the XP bar, and the deck
    hosts secure buttons), so a rescale or a /fsstrip show|hide in combat resizes, re-anchors, shows and hides nothing,
    and PLAYER_REGEN_ENABLED replays it from the state current then;
  * TIME tooltip: hovering the TIME segment (and only it) shows a GameTooltip headed "Time" with a "Local" line (the
    text the bar shows) and a "Realm" line (GetGameTime, 12-hour like the bar), anchored at the mouse (ANCHOR_CURSOR),
    refreshed when a minute rolls over, hidden on leave and on hide, never taking a tooltip another frame owns.

  * REP and PROF (E2): the watched faction as a meter plus its short name ("none" when nothing is watched), the two
    primary professions as "BS 142  MIN 150", their tooltips, both off by default, refreshed on UPDATE_FACTION and
    SKILL_LINES_CHANGED; a left click opens the window for DUR, TIME, GOLD, REP and PROF (out of combat only, in combat
    nothing happens and the tooltip says so), BAGS delegates to the stock backpack button through a secure overlay.
  * SETTINGS (E1): databar.order, databar.seg.<key> and databar.title.<key> pick, order and rename the segments; a
    change re-lays the bar out live (no reload), hidden segments stop updating, the STATUS slot keeps its rule (before
    TIME, at the end without TIME), defaults leave the bar as it was (minus MEM and CPU, which start off), at least one
    segment always stays on, titles are at most 10 characters, an empty one shows only the value, a long one is clipped
    before the value, a change in combat waits for regen; FS.DataBarSegments is the API the config page calls.

  * LVL (the data bar's level estimate, LevelEta.lua and the ETA table in DataBar.lua): off by default and listed after
    REST; a kill message adds a sample and a quest XP message does not; kills left comes from the last three kills; the
    tally draws one skull per kill left and folds over twenty; the counter lights min(n, 20) of its cells; a dropped pace
    turns the skulls and the time amber; "--" before any kill and "MAX" at the top level; a secret or unmatched message
    falls back to the XP change; the look setting switches the bar live; a kill flashes the front skull; the tooltip.

    python3 tools/databar-harness.py

Exit 0 = every check passed; otherwise the number of failures.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaRuntime, lua_type
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

ADDON = Path(__file__).resolve().parent.parent / "forever-stuwave"
DATABAR = Path(os.environ.get("DATABAR_LUA", ADDON / "Modules/DataBars/DataBar.lua"))   # DATABAR_LUA: a mutated scratch copy
LEVELETA = Path(os.environ.get("LEVELETA_LUA", ADDON / "Modules/DataBars/LevelEta.lua"))   # LEVELETA_LUA: the same for the LVL figures
SCREEN_W, PHYS_H = 2560, 1440
LABEL_W = 39.0          # the mock's GetStringWidth for "STATUS"
PAD_X, LABEL_GAP, LINK_END_PAD_PX, RECESS_PAD_PX = 8, 6, 4, 4

MOCK = r"""
local W, H = ...
__frames, __logs, __rescale, __themeCalls = {}, {}, {}, {}
__combat, __blocked = false, {}
-- A frame flagged `restricted` refuses size, anchor and show/hide in combat, logged in __blocked (ADDON_ACTION_BLOCKED).
local function refused(self, what)
    if __combat and self.restricted then
        __blocked[#__blocked + 1] = tostring(self.name) .. ":" .. what
        return true
    end
    return false
end
local Region = {}
-- Unlisted widget METHODS (capitalised) are no-ops; plain fields read as nil.
Region.__index = function(t, k)
    if Region[k] then return Region[k] end
    if type(k) == "string" and k:match("^%u") then return function() end end
end
local function new(kind, parent, name)
    local r = setmetatable({ kind = kind, parent = parent, name = name, shown = true, w = 0, h = 0, scale = 1, hooks = {} }, Region)
    __frames[#__frames + 1] = r
    return r
end
local function runHooks(self, which) for _, fn in ipairs(self.hooks[which] or {}) do fn(self) end end
function Region:SetSize(w, h) if refused(self, "SetSize") then return end self.w, self.h = w, h end
function Region:SetWidth(w) if refused(self, "SetWidth") then return end self.w = w end
function Region:SetHeight(h) self.h = h end
function Region:GetWidth() return self.w end
function Region:SetPoint(point, rel, relPoint, x, y)
    if refused(self, "SetPoint") then return end
    self.pt = { point = point, rel = rel, relPoint = relPoint or point, x = x or 0, y = y or 0 }
    self.pts = self.pts or {}; self.pts[point] = { x = x or 0, y = y or 0 }   -- every anchor, for the meter fill inset
end
function Region:ClearAllPoints() if refused(self, "ClearAllPoints") then return end self.pt = nil; self.pts = nil end
function Region:Show() if refused(self, "Show") then return end local was = self.shown; self.shown = true; if not was then runHooks(self, "OnShow") end end
function Region:Hide()
    if refused(self, "Hide") then return end
    local was = self.shown
    self.shown = false
    if was then
        runHooks(self, "OnHide")
        if self.scripts and self.scripts.OnHide then self.scripts.OnHide(self) end
    end
end
function Region:SetShown(v) if v then self:Show() else self:Hide() end end
function Region:IsShown() return self.shown end
function Region:HookScript(which, fn) self.hooks[which] = self.hooks[which] or {}; table.insert(self.hooks[which], fn) end
function Region:SetScript(which, fn) self.scripts = self.scripts or {}; self.scripts[which] = fn end
function Region:RegisterEvent(e) self.events = self.events or {}; self.events[e] = true end
function Region:GetEffectiveScale() return self.scale * (self.parent and self.parent:GetEffectiveScale() or 1) end
function Region:CreateTexture() return new("texture", self) end
function Region:CreateFontString() return new("fontstring", self) end
function Region:SetText(t) self.text = t end
function Region:SetValue(v) self.value = v end
-- A secure button's attributes are protected in combat: a write then is refused and logged (ADDON_ACTION_BLOCKED).
__attrBlocked = {}
function Region:SetAttribute(k, v)
    if __combat and self.kind == "Button" then __attrBlocked[#__attrBlocked + 1] = tostring(k); return end
    self.attrs = self.attrs or {}; self.attrs[k] = v
end
function Region:SetTexture(t) self.texture = t end
function Region:SetVertexColor(r, g, b, a) self.vc = { r, g, b, a } end
function Region:SetTextColor(r, g, b, a) self.tc = { r, g, b, a } end
function Region:SetColorTexture(r, g, b, a) self.ct = { r, g, b, a } end
function Region:SetTexCoord(...) self.texcoord = { ... } end
function Region:SetSnapToPixelGrid(v) self.snap = v end
function Region:GetHeight() return self.h end
function Region:RegisterForClicks(...) self.clicks = { ... } end
function Region:SetFormattedText(f, ...) self.text = string.format(f, ...) end
function Region:GetStringWidth() return #(self.text or "") * 6.5 end   -- "STATUS" = 39
function Region:GetStatusBarTexture() return new("texture", self) end

UIParent = new("frame", nil, "UIParent")
UIParent.w = W
function CreateFrame(kind, name, parent)
    local f = new(kind, parent, name)
    if name then _G[name] = f end
    return f
end
function Region:EnableMouse(v) self.mouse = v and true or false end
function __setUiScale(s) UIParent.scale = s end
function __setScreenH(h) H = h end
function GetPhysicalScreenSize() return W, H end
function GetScreenWidth() return W end
function InCombatLockdown() return __combat end
-- A fixed local clock where a test asks for one (__date["%I"] = "03" ...), the real one otherwise.
__date = {}
date = function(fmt) return __date[fmt] or os.date(fmt) end
-- The realm clock: GetGameTime answers 24-hour (hour, minute); __realm = false takes the function away.
__realm = { 16, 12 }
function GetGameTime() return __realm[1], __realm[2] end
-- GameTooltip, recording what was put in it and who owns it.
GameTooltip = { lines = {}, shown = false, owner = nil, clears = 0, hides = 0 }
function GameTooltip:SetOwner(o, anchor) self.owner, self.anchor, self.lines, self.shown = o, anchor, {}, false end
function GameTooltip:IsOwned(o) return self.owner == o end
function GameTooltip:ClearLines() self.lines = {}; self.clears = self.clears + 1 end
function GameTooltip:SetText(t, r, g, b) self.lines = { { left = t, color = { r, g, b } } } end
function GameTooltip:AddDoubleLine(l, r, lr, lg, lb, rr, rg, rb)
    self.lines[#self.lines + 1] = { left = l, right = r, leftColor = { lr, lg, lb }, rightColor = { rr, rg, rb } }
end
function GameTooltip:Show() self.shown = true end
function GameTooltip:Hide() self.shown = false; self.hides = self.hides + 1 end
-- Stands in for FrameHelpers.AnchorTooltip: puts the tooltip on the owner and records who asked.
__anchored = {}
GetFramerate = function() return 60 end
GetMoney = function() return 0 end
C_Container = { GetContainerNumFreeSlots = function() return __bagFree or 10 end, GetContainerNumSlots = function() return 20 end }
unpack = unpack or table.unpack

local noop = function() end
-- FS.Config as Config.lua behaves: defaults, a value equal to its default stored as nothing, key callbacks (new, old, key)
-- when the effective value changes (tables compare by reference), Set refused while __cfgReadOnly.
local cfgDefaults, cfgSettings, cfgCallbacks = {}, {}, {}
__cfg = { defaults = cfgDefaults, settings = cfgSettings }
local function cfgEffective(key) local v = cfgSettings[key]; if v == nil then return cfgDefaults[key] end return v end
local Config = {
    RegisterDefault = function(key, value) cfgDefaults[key] = value end,
    Get = cfgEffective,
    Set = function(key, value)
        if __cfgReadOnly then return false end
        local old = cfgEffective(key)
        if value == cfgDefaults[key] then value = nil end
        cfgSettings[key] = value
        local new = cfgEffective(key)
        if old ~= new then for _, fn in ipairs(cfgCallbacks[key] or {}) do fn(new, old, key) end end
        return true
    end,
    OnChange = function(key, fn) cfgCallbacks[key] = cfgCallbacks[key] or {}; table.insert(cfgCallbacks[key], fn) end,
}
local FS = {
    Config = Config,
    IsSecret = function(v) return v == 99 end,   -- 99 stands in for a secret number
    FrameHelpers = { AnchorTooltip = function(owner) __anchored[#__anchored + 1] = owner; GameTooltip:SetOwner(owner, "ANCHOR_NONE") end },
    Layout = { OnRescale = function(fn) __rescale[#__rescale + 1] = fn end },
    LogDegradeOnce = function(key, msg) __logs[#__logs + 1] = key end,
    Theme = {
        ApplyFontGeneric = function(fs, font, size) fs.font, fs.size = font, size end,
        ApplyMono = function(fs, size) fs.size = size end,
        AddRoundedFill = function(_, _, rad) __themeCalls[#__themeCalls + 1] = { fn = "AddRoundedFill", rad = rad } end,
        AddGradientBorder = function(_, _, _, rad) __themeCalls[#__themeCalls + 1] = { fn = "AddGradientBorder", rad = rad } end,
        AddPillCaps = function(_, _, _, rad, height)
            __themeCalls[#__themeCalls + 1] = { fn = "AddPillCaps", rad = rad, height = height }
            return { textures = { new("texture"), new("texture"), new("texture"), new("texture") }, SetShown = noop }
        end,
        AddCutPillCaps = function(_, _, _, rad, height)
            __themeCalls[#__themeCalls + 1] = { fn = "AddCutPillCaps", rad = rad, height = height }
            return { textures = { new("texture"), new("texture"), new("texture"), new("texture") }, SetShown = noop }
        end,
        CHROME_CORNERS = "cut",
        -- SnapCut / CutSize mirror Theme.SnapCut / Theme.CutSize in Theme.lua.
        SnapCut = function(r) if not r or r <= 0 then return 0 end; local best = 2; for _, c in ipairs({ 2, 3, 4, 6 }) do if c <= r then best = c end end; return best end,
        CutSize = function(h) return __FS.Theme.SnapCut(math.min(math.max(math.floor(h / 3), 2), 6, math.floor(h / 2))) end,
        COLOR_TEXT_WHITE = { 1, 1, 1 }, COLOR_BG = { 0, 0, 0, 1 }, COLOR_POWER = { 0, 1, 1 },
        FONT_ORBITRON = "orbitron", FLAT_TEXTURE = "flat",
    },
}
__FS = FS

function __load(src, name)
    local chunk = assert(loadstring(src, "@" .. (name or "DataBar.lua")))
    chunk("forever-stuwave", FS)
end
function __event(e, ...)
    for _, f in ipairs(__frames) do
        if f.events and f.events[e] and f.scripts and f.scripts.OnEvent then f.scripts.OnEvent(f, e, ...) end
    end
end
-- The segment keys this client's globals can build, in SEGMENT_DEFS order (mirrors each def's `available`).
function __createdKeys()
    local has = {
        fps = GetFramerate ~= nil, mem = UpdateAddOnMemoryUsage ~= nil, cpu = GetAddOnCPUUsage ~= nil,
        latency = GetNetStats ~= nil, rested = GetXPExhaustion ~= nil, durability = GetInventoryItemDurability ~= nil,
        bags = (C_Container and C_Container.GetContainerNumFreeSlots) ~= nil, time = date ~= nil or GetGameTime ~= nil,
        eta = UnitXP ~= nil and UnitXPMax ~= nil,
        gold = GetMoney ~= nil, rep = (C_Reputation and C_Reputation.GetWatchedFactionData) ~= nil,
        prof = GetProfessions ~= nil and GetProfessionInfo ~= nil,
    }
    local out = {}
    for _, k in ipairs({ "fps", "mem", "cpu", "latency", "rested", "eta", "durability", "bags", "time", "gold", "rep", "prof" }) do
        if has[k] then out[#out + 1] = k end
    end
    return out
end
-- The bar's segment frames (every built segment, placed or parked) in creation order, then the STATUS slot, as
-- { name, key, x, w, shown, placed } with the parts a settings test reads: divider shown, label text/shown/width and
-- the anchor of what follows the title.
function __children()
    local out, keys, n = {}, __createdKeys(), 0
    for _, f in ipairs(__frames) do
        if f.parent == _G.ForeverSTUwaveDataBar and f.kind ~= "texture" and f.kind ~= "fontstring" then
            local row = { name = f.name, shown = f.shown, placed = f.pt ~= nil, x = f.pt and f.pt.x, w = f.w }
            if f.name ~= "ForeverSTUwaveDataBarStatus" then
                n = n + 1
                row.key = keys[n]
                local textures, fonts, frames = {}, {}, {}
                for _, c in ipairs(__frames) do
                    if c.parent == f then
                        if c.kind == "texture" then textures[#textures + 1] = c
                        elseif c.kind == "fontstring" then fonts[#fonts + 1] = c
                        else frames[#frames + 1] = c end
                    end
                end
                local label, value, divider = fonts[1], fonts[2], textures[1]
                row.dividerShown = divider and divider.shown or false
                row.label, row.labelShown, row.labelW = label.text, label.shown, label.w
                local first = value                       -- what follows the title: the value, the meter, or the first coin
                if frames[1] then first = frames[1] elseif keys[n] == "gold" then first = textures[2] end
                row.firstPt = first.pt and { point = first.pt.point, rel = first.pt.rel == label and "label"
                    or (first.pt.rel == f and "segment" or "other"), relPoint = first.pt.relPoint, x = first.pt.x, y = first.pt.y }
                row.value = value.text
            end
            out[#out + 1] = row
        end
    end
    return out
end
-- The STATUS slot's own parts: its label, its recess, and where each is anchored.
function __linkParts()
    local link = _G.ForeverSTUwaveDataBarStatus
    local label, recess
    for _, f in ipairs(__frames) do
        if f.parent == link and f.kind == "fontstring" and f.text == "STATUS" then label = f end
        if f.parent == link and f.kind == "Frame" then recess = f end
    end
    return { link = link, label = label, recess = recess,
             labelAnchored = label.pt.point == "LEFT" and label.pt.rel == link and label.pt.relPoint == "LEFT"
                 and label.pt.x == 8 and label.pt.y == 0,
             recessAnchored = recess.pt.point == "LEFT" and recess.pt.rel == label and recess.pt.relPoint == "RIGHT"
                 and recess.pt.x == 6 and recess.pt.y == 0 }
end
-- A segment's frame and its value text, found by the label it was built with ("TIME"): the frame is the label's parent,
-- the value is the next font string created in that frame.
function __segment(label)
    local frame, value
    for _, f in ipairs(__frames) do
        if f.kind == "fontstring" and f.text == label and f.parent and f.parent.parent == _G.ForeverSTUwaveDataBar then
            frame = f.parent
        end
    end
    for _, f in ipairs(__frames) do
        if frame and f.kind == "fontstring" and f.parent == frame and f.text ~= label and not value then value = f end
    end
    return frame, value
end
-- The PROF segment's icon buttons, left to right: { button, icon (the texture on it), number (the text beside it), x,
-- shown (placed and not hidden) }. The number is the font string seated PROF_NUMBER_DX right of its button.
function __profCells()
    __profSeg = __profSeg or (__segment("PROF"))   -- found by its title once; a title cleared later hides the label it is found by
    local seg = __profSeg
    local out = {}
    for _, f in ipairs(__frames) do
        if f.kind == "Button" and f.parent == seg then
            local tex, number
            for _, t in ipairs(__frames) do if t.kind == "texture" and t.parent == f then tex = t end end
            if f.pt then
                for _, n in ipairs(__frames) do
                    if n.kind == "fontstring" and n.parent == seg and n.pt and n.pt.x == f.pt.x + 19 then number = n end
                end
            end
            out[#out + 1] = { button = f, icon = tex and tex.texture, number = number and number.text, x = f.pt and f.pt.x,
                              shown = (f.shown and f.pt ~= nil) and true or false, numberShown = number and number.shown }
        end
    end
    table.sort(out, function(a, b) return (a.x or 1e9) < (b.x or 1e9) end)
    return out
end
-- The LVL segment's regions: every skull (a texture wearing eta_skull), every counter cell (a 4 by 2 texture), the font strings in
-- creation order (title, value, the fold count, KILLS, the counter's count) and the strip frame the skulls hang from.
function __etaView()
    local seg = __etaSeg or (__segment("LVL"))
    local out = { skulls = {}, cells = {}, fonts = {}, strip = false }
    local function rel(pt)
        if not (pt and pt.rel) then return nil end
        if pt.rel.kind == "fontstring" then return "font:" .. tostring(pt.rel.text) end
        return pt.rel.kind
    end
    for _, f in ipairs(__frames) do
        if f.parent == seg then
            local pt = f.pt
            if f.kind == "texture" and tostring(f.texture or ""):find("eta_skull", 1, true) then
                out.skulls[#out.skulls + 1] = { shown = f.shown, vc = f.vc, x = pt and pt.x, y = pt and pt.y, w = f.w, h = f.h,
                    texcoord = f.texcoord, snap = f.snap, texture = f.texture, point = pt and pt.point, rel = rel(pt) }
            elseif f.kind == "texture" and f.w == 4 and f.h == 2 then
                out.cells[#out.cells + 1] = { shown = f.shown, ct = f.ct, x = pt and pt.x, y = pt and pt.y }
            elseif f.kind == "fontstring" then
                out.fonts[#out.fonts + 1] = { text = f.text, shown = f.shown, tc = f.tc, size = f.size, x = pt and pt.x, y = pt and pt.y,
                    point = pt and pt.point, relPoint = pt and pt.relPoint, rel = rel(pt) }
            elseif f.kind == "Frame" then
                out.strip = { x = pt and pt.x, y = pt and pt.y, w = f.w, h = f.h, rel = rel(pt), point = pt and pt.point }
            end
        end
    end
    return out
end
function __etaStrip()
    local seg = __etaSeg or (__segment("LVL"))
    for _, f in ipairs(__frames) do if f.parent == seg and f.kind == "Frame" then return f end end
end
function __makeBridge(shown, footprint)
    local b = CreateFrame("Frame", "ForeverStatusStripFrame", UIParent)
    b.shown = shown
    b.footprint = footprint
    return b
end
"""

FAILURES: list[str] = []
CHECKS = 0


def check(cond: bool, label: str, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(f"{label}: {detail}" if detail else label)
        print(f"    FAIL  {label}" + (f"  [{detail}]" if detail else ""))


class Bar:
    def __init__(self, ui_scale: float = 0.5333, phys_h: int = PHYS_H, corners: str = "cut", pre: str = "",
                 config: bool = True) -> None:
        """`pre` is Lua run after the mock and before DataBar.lua loads (the module reads the client's API at load);
        `config` False loads the module without FS.Config."""
        self.rt = LuaRuntime(unpack_returned_tuples=False)
        self.rt.eval("function(src, ...) assert(loadstring(src))(...) end")(MOCK, SCREEN_W, phys_h)
        self.rt.execute(f'__FS.Theme.CHROME_CORNERS = "{corners}"')
        self.rt.execute(f"__setUiScale({ui_scale})")
        if not config:
            self.rt.execute("__FS.Config = nil")
        if pre:
            self.rt.execute(pre)
        self.rt.eval("__load")(LEVELETA.read_text(encoding="utf-8"), "LevelEta.lua")
        self.rt.eval("__load")(DATABAR.read_text(encoding="utf-8"))

    def run(self, code: str):
        return self.rt.execute(code)

    def login(self) -> None:
        self.rt.execute('__event("PLAYER_LOGIN")')

    def children(self) -> list[dict]:
        """Every segment frame (placed or parked, in creation order) then the STATUS slot, as plain dicts."""
        out = []
        for c in self.rt.eval("__children()").values():
            row = {k: (str(v) if isinstance(v, bytes) else v) for k, v in dict(c).items()}
            if row.get("firstPt") is not None:
                row["firstPt"] = {k: (str(v) if isinstance(v, bytes) else v) for k, v in dict(row["firstPt"]).items()}
            row["key"] = "link" if row.get("name") == "ForeverSTUwaveDataBarStatus" else row.get("key")
            out.append(row)
        return out

    def layout(self) -> list[dict]:
        """The placed segments (and STATUS while shown) left to right as {key, x, w, ...}; key is 'link' or the
        segment's SEGMENT_DEFS key."""
        return sorted((k for k in self.children() if k["placed"] and (k["key"] != "link" or k["shown"])),
                      key=lambda k: k["x"])

    def seg(self, key: str) -> dict:
        return next(k for k in self.children() if k["key"] == key)

    def theme_calls(self) -> list[dict]:
        """Meter chrome calls (track fill, track border, fill caps) in order, as plain dicts."""
        return [{k: (str(v) if isinstance(v, str) else v) for k, v in c.items()}
                for c in self.rt.eval("__themeCalls").values()]

    def meter_fill_points(self) -> dict:
        """Anchor offsets {POINT: (x, y)} recorded on the meter fill (the StatusBar frame)."""
        pts = self.rt.eval("function() for _, f in ipairs(__frames) do if f.kind == 'StatusBar' then return f.pts end end end")()
        return {str(k): (v["x"], v["y"]) for k, v in pts.items()}

    def logs(self) -> list[str]:
        return [str(v) for v in self.rt.eval("__logs").values()]


def keys(layout: list[dict]) -> list[str]:
    return [k["key"] for k in layout]


def contiguous(layout: list[dict]) -> bool:
    return all(abs(a["x"] + a["w"] - b["x"]) < 1e-6 for a, b in zip(layout, layout[1:])) \
        and abs(layout[-1]["x"] + layout[-1]["w"] - SCREEN_W) < 1e-6 and layout[0]["x"] == 0


def link_width(ppu: float, cells_w: float = 228) -> float:
    return PAD_X + LABEL_W + LABEL_GAP + (cells_w + 2 * RECESS_PAD_PX) / ppu + LINK_END_PAD_PX / ppu


def test_equal_without_bridge() -> None:
    print("\n== no bridge: the bar lays out exactly as before")
    b = Bar()
    b.login()
    lay = b.layout()
    check(keys(lay) == ["fps", "bags", "time", "gold"], "no bridge: four segments, no STATUS", str(keys(lay)))
    check(all(abs(k["w"] - SCREEN_W / 4) < 1e-6 for k in lay) and contiguous(lay),
          "no bridge: equal widths filling the bar with no gap", str([(k["key"], k["w"]) for k in lay]))
    seg_w = SCREEN_W / 4
    check(all(k["x"] == i * seg_w for i, k in enumerate(lay)),
          "no bridge: segment i sits at exactly (i - 1) * segWidth (no tolerance, the original formula)",
          str([(k["key"], k["x"]) for k in lay]))
    check(b.rt.eval("ForeverSTUwaveDataBar.linkSlot == ForeverSTUwaveDataBarStatus")
          and not b.rt.eval("ForeverSTUwaveDataBarStatus:IsShown()"), "STATUS slot is built but hidden, exported as linkSlot")

    b.run("__makeBridge(false)")
    b.rt.execute('__event("PLAYER_ENTERING_WORLD")')
    check(keys(b.layout()) == ["fps", "bags", "time", "gold"], "bridge present but hidden: still no STATUS")


def test_link_between_bags_and_time() -> None:
    print("\n== bridge shown: STATUS between BAGS and TIME, then back with /fsstrip hide|show")
    for ui, phys_h in ((0.5333, 1440), (0.64, 1440), (1.1, 1080)):
        ppu = ui * phys_h / 768
        tag = f"ui {ui} at {phys_h} high (px per unit {ppu:.3f})"
        b = Bar(ui_scale=ui, phys_h=phys_h)
        b.run("__makeBridge(true)")          # exists before the bar is built, as when both addons load
        b.login()
        lay = b.layout()
        check(keys(lay) == ["fps", "bags", "link", "time", "gold"], f"{tag}: STATUS between BAGS and TIME", str(keys(lay)))
        link = next(k for k in lay if k["key"] == "link")
        check(abs(link["w"] - link_width(ppu)) < 1e-6, f"{tag}: STATUS width is label + recess + pads from physical pixels",
              f"{link['w']} want {link_width(ppu)}")
        others = [k for k in lay if k["key"] != "link"]
        want = (SCREEN_W - link["w"]) / 4
        check(all(abs(k["w"] - want) < 1e-6 for k in others) and contiguous(lay),
              f"{tag}: the other segments share the remainder equally", str([(k["key"], round(k["w"], 2)) for k in lay]))

    b = Bar()
    b.login()                                  # bar first, bridge appears later
    b.run("__makeBridge(true)")
    b.rt.execute('__event("PLAYER_ENTERING_WORLD")')
    check("link" in keys(b.layout()), "bridge created after login: STATUS appears on PLAYER_ENTERING_WORLD")
    b.run("ForeverStatusStripFrame:Hide()")
    lay = b.layout()
    check(keys(lay) == ["fps", "bags", "time", "gold"] and all(abs(k["w"] - SCREEN_W / 4) < 1e-6 for k in lay),
          "bridge hidden (OnHide): equal segments again", str(keys(lay)))
    b.run("ForeverStatusStripFrame:Show()")
    check(keys(b.layout()) == ["fps", "bags", "link", "time", "gold"], "bridge shown again (OnShow): STATUS back")


def test_recess_geometry() -> None:
    print("\n== STATUS recess: anchored after the label, sized footprint + 4 px each side, so the cells centre in it")
    for ui, phys_h in ((0.5333, 1440), (0.64, 1440), (1.1, 1080)):
        ppu = ui * phys_h / 768
        tag = f"ui {ui} at {phys_h} high"
        b = Bar(ui_scale=ui, phys_h=phys_h)
        b.run("__makeBridge(true, { w = 228, h = 18 })")
        b.login()
        parts = b.rt.eval("__linkParts()")
        link, label, recess = parts["link"], parts["label"], parts["recess"]
        check(parts["labelAnchored"], f"{tag}: label anchors LEFT to the slot's LEFT, PAD_X in, vertically centred")
        check(parts["recessAnchored"],
              f"{tag}: recess anchors LEFT to the label's RIGHT, LABEL_GAP away, vertically centred")
        want_w = (228 + 2 * RECESS_PAD_PX) / ppu           # footprint + 4 physical px each side, in bar units
        check(abs(recess.w - want_w) < 1e-9 and recess.h == 18,
              f"{tag}: recess is footprint + 4 px each side wide, bar height minus the 1 unit rails tall",
              f"{recess.w} x {recess.h} want {want_w} x 18")
        # The recess ends END_PAD short of the slot's right edge, so its centre is a fixed offset from the
        # slot edge: the cell field (centred on the recess) has the same 4 px of ground each side.
        right_gap = link.w - (PAD_X + LABEL_W + LABEL_GAP + recess.w)
        check(abs(right_gap - LINK_END_PAD_PX / ppu) < 1e-9, f"{tag}: slot ends END_PAD past the recess", str(right_gap))


def test_hooks_installed_once() -> None:
    print("\n== the bridge's OnShow/OnHide are hooked exactly once")
    b = Bar()
    b.run("__makeBridge(true)")
    b.login()
    for _ in range(3):
        b.rt.execute('__event("PLAYER_ENTERING_WORLD")')
    n = b.rt.eval("function() local h = ForeverStatusStripFrame.hooks; return { #(h.OnShow or {}), #(h.OnHide or {}) } end")()
    check((n[1], n[2]) == (1, 1), "OnShow and OnHide hooked once across login and repeated PLAYER_ENTERING_WORLD",
          f"OnShow {n[1]}, OnHide {n[2]}")


def test_rescale_and_footprint() -> None:
    print("\n== rescale, published footprint, short bar")
    b = Bar(ui_scale=0.64)
    b.run("__makeBridge(true, { w = 300, h = 18 })")
    b.login()
    link = next(k for k in b.layout() if k["key"] == "link")
    check(abs(link["w"] - link_width(0.64 * PHYS_H / 768, 300)) < 1e-6, "STATUS uses the footprint the bridge publishes",
          str(link["w"]))
    b.run("__setUiScale(0.5333333333); for _, fn in ipairs(__rescale) do fn() end")
    link = next(k for k in b.layout() if k["key"] == "link")
    check(abs(link["w"] - link_width(0.5333333333 * PHYS_H / 768, 300)) < 1e-6, "UI scale change: STATUS width recomputed on rescale",
          str(link["w"]))
    check(b.logs() == [], "a bar tall enough for the lattice logs nothing")

    b = Bar(ui_scale=0.4)                       # 20 units = 15 px < 18 + 2
    b.run("__makeBridge(true)")
    b.login()
    b.run("for _, fn in ipairs(__rescale) do fn() end")
    check("link" in keys(b.layout()), "short bar: STATUS is still placed (it may overhang)")
    check(b.logs() == ["databar_link_short"], "short bar: logged once under databar_link_short", str(b.logs()))


def test_meter_corners() -> None:
    print("\n== meter chrome: cut path chamfers the track and uses cut caps, round path is unchanged")
    b = Bar(corners="cut")
    b.login()
    calls = b.theme_calls()
    names = [c["fn"] for c in calls]
    check(names == ["AddRoundedFill", "AddGradientBorder", "AddCutPillCaps"],
          "cut: BAGS meter builds track fill, track border, then AddCutPillCaps (no AddPillCaps)", str(names))
    tracks = [c for c in calls if c["fn"] in ("AddRoundedFill", "AddGradientBorder")]
    check(tracks and all(c["rad"] == 3 for c in tracks),
          "cut: track fill and border chamfer is CutSize(9) = 3", str(tracks))
    caps = [c for c in calls if c["fn"] == "AddCutPillCaps"]
    check(caps and caps[0]["rad"] == 3 and caps[0]["height"] == 7,
          "cut: fill caps chamfer 3 (matches the track) at fill height 7", str(caps))
    pts = b.meter_fill_points()
    check(pts.get("TOPLEFT") == (4, -1) and pts.get("BOTTOMRIGHT") == (-4, 1),
          "cut: fill inset is METER_INSET + chamfer = 4 on each side (x +4 left, -4 right)", str(pts))

    b = Bar(corners="round")
    b.login()
    calls = b.theme_calls()
    names = [c["fn"] for c in calls]
    check(names == ["AddRoundedFill", "AddGradientBorder", "AddPillCaps"],
          "round: BAGS meter still builds AddPillCaps, never AddCutPillCaps", str(names))
    tracks = [c for c in calls if c["fn"] in ("AddRoundedFill", "AddGradientBorder")]
    check(all(c["rad"] == 5 for c in tracks), "round: track radius stays 5", str(tracks))
    caps = [c for c in calls if c["fn"] == "AddPillCaps"]
    check(caps and caps[0]["rad"] == 3.5 and caps[0]["height"] == 7,
          "round: pill caps radius 3.5 at fill height 7 (today's call)", str(caps))
    pts = b.meter_fill_points()
    check(pts.get("TOPLEFT") == (4.5, -1) and pts.get("BOTTOMRIGHT") == (-4.5, 1),
          "round: fill inset stays METER_INSET + pill radius = 4.5 on each side", str(pts))


def test_combat() -> None:
    print("\n== combat: the restricted bar is not resized, re-anchored, shown or hidden; regen replays it")
    b = Bar()
    b.run("__makeBridge(true, { w = 228, h = 18 })")
    b.login()
    b.run("ForeverSTUwaveDataBar.restricted = true")     # the XP bar -> deck chassis -> secure bag buttons chain
    before = b.layout()
    check(keys(before) == ["fps", "bags", "link", "time", "gold"], "combat: set up with STATUS shown", str(keys(before)))
    width = b.rt.eval("ForeverSTUwaveDataBar.w")

    b.run("__combat = true")
    b.run("UIParent.w = 1920; __setUiScale(0.64); for _, fn in ipairs(__rescale) do fn() end")
    b.run("ForeverStatusStripFrame:Hide()")           # /fsstrip hide in combat: the OnHide hook runs Rescale
    b.rt.execute('__event("PLAYER_ENTERING_WORLD")')   # a zone change in combat: Rescale again
    check(b.rt.eval("#__blocked") == 0, "combat: a rescale, a /fsstrip hide and a zone change block nothing",
          str(list(b.rt.eval("__blocked").values())))
    check(b.rt.eval("ForeverSTUwaveDataBar.w") == width, "combat: the bar keeps its width", str(b.rt.eval("ForeverSTUwaveDataBar.w")))
    after = b.layout()
    check([(k["key"], k["x"], k["w"]) for k in after] == [(k["key"], k["x"], k["w"]) for k in before],
          "combat: the segments (and STATUS) keep their seats and widths", str([(k["key"], k["x"]) for k in after]))

    b.run("__combat = false")
    b.rt.execute('__event("PLAYER_REGEN_ENABLED")')
    check(b.rt.eval("#__blocked") == 0, "regen: replaying blocks nothing", str(list(b.rt.eval("__blocked").values())))
    check(b.rt.eval("ForeverSTUwaveDataBar.w") == 1920, "regen: the bar takes the screen width current now",
          str(b.rt.eval("ForeverSTUwaveDataBar.w")))
    lay = b.layout()
    check(keys(lay) == ["fps", "bags", "time", "gold"], "regen: the bridge hidden in combat takes STATUS away", str(keys(lay)))
    check(all(abs(k["w"] - 1920 / 4) < 1e-6 for k in lay) and abs(lay[-1]["x"] + lay[-1]["w"] - 1920) < 1e-6,
          "regen: the segments share the new width equally", str([(k["key"], round(k["w"], 2)) for k in lay]))

    # With nothing pending, a regen leaves the bar alone (no resize per combat end).
    b.run("ForeverSTUwaveDataBar.w = 1234")
    b.rt.execute('__event("PLAYER_REGEN_ENABLED")')
    check(b.rt.eval("ForeverSTUwaveDataBar.w") == 1234, "regen with nothing pending does not re-run the layout")

    # Out of combat a rescale is still immediate.
    b.run("UIParent.w = 1600; for _, fn in ipairs(__rescale) do fn() end")
    check(b.rt.eval("ForeverSTUwaveDataBar.w") == 1600, "out of combat a rescale still applies at once")


def test_bags_gradient_colors_are_reused() -> None:
    print("\n== bags meter: the per-tick gradient reuses its colour objects")
    b = Bar()
    b.login()
    b.run("""
__colors = 0
CreateColor = function(r, g, bl, a) __colors = __colors + 1; return { r = r, g = g, b = bl, a = a } end
__gradients, __lastGradient = 0, nil
for _, f in ipairs(__frames) do
    if f.kind == "StatusBar" then
        f.GetStatusBarTexture = function()
            return { SetGradient = function(_, dir, left, right)
                __gradients = __gradients + 1; __lastGradient = { dir = dir, left = left, right = right }
            end }
        end
    end
end
local bar = ForeverSTUwaveDataBar
function __tick(free) __bagFree = free; bar.scripts.OnUpdate(bar, 100); return __lastGradient end
-- 20 slots per bag: free 10 = half used (OK), 4 = 80% (WARN, from 75%), 1 = 95% (FULL, from 90%)
__ok1, __warn1, __full1 = __tick(10), __tick(4), __tick(1)
__colors = 0
__ok2, __warn2, __full2 = __tick(10), __tick(4), __tick(1)
""")
    for label, var, rgb in (("OK", "ok", (0.133, 1, 0.463)), ("WARN", "warn", (1, 0.714, 0.282)),
                            ("FULL", "full", (1, 0.180, 0.592))):
        got = [b.rt.eval(f"__{var}1.left.{k}") for k in ("r", "g", "b", "a")]
        check(got == [*rgb, 1], f"bags {label}: gradient colour is the state's colour", str(got))
        check(b.rt.eval(f"__{var}1.dir") == "HORIZONTAL", f"bags {label}: gradient runs HORIZONTAL")
        check(b.rt.eval(f"__{var}1.left == __{var}1.right"), f"bags {label}: both gradient ends are the same object")
        check(b.rt.eval(f"__{var}2.left == __{var}1.left"), f"bags {label}: revisiting the state returns the same object")
    check(b.rt.eval("__ok1.left ~= __warn1.left and __warn1.left ~= __full1.left"), "bags: each state has its own colour object")
    check(b.rt.eval("__colors") == 0, "revisiting every state created no new colour objects", str(b.rt.eval("__colors")))


def lines(b: Bar) -> list[tuple]:
    """GameTooltip's lines as (left, right) python strings, header first."""
    return [(str(v["left"]), str(v["right"]) if v["right"] is not None else None)
            for v in b.rt.eval("GameTooltip.lines").values()]


def hover(b: Bar, label: str = "TIME") -> None:
    b.run(f'local f = __segment("{label}"); f.scripts.OnEnter(f)')


def test_time_tooltip() -> None:
    print("\n== TIME tooltip: local and realm time in GameTooltip on hover, only on the TIME segment")
    b = Bar()
    b.run('__date["%I"], __date["%M"], __date["%p"] = "03", "12", "PM"; __realm = { 16, 12 }')
    b.login()
    frame = b.rt.eval('(__segment("TIME"))')
    assert frame is not None, "no TIME segment was built"
    check(b.rt.eval('select(2, __segment("TIME")).text') == "3:12 PM",
          "the bar shows the local time, 12-hour, no leading zero", str(b.rt.eval('select(2, __segment("TIME")).text')))
    check(b.rt.eval('(__segment("TIME")).mouse') is True and callable(b.rt.eval('(__segment("TIME")).scripts.OnEnter')),
          "the TIME segment takes the mouse and has an OnEnter")
    others = [b.rt.eval(f'(__segment("{lbl}")).mouse') for lbl in ("FPS", "BAGS")]
    check(all(m in (None, False) for m in others)
          and all(b.rt.eval(f'(__segment("{lbl}")).scripts == nil') for lbl in ("FPS", "BAGS")),
          "no other segment takes the mouse or has scripts (click-through as before)", str(others))
    check(b.rt.eval("GameTooltip.shown") is False, "nothing shows before the mouse is on the segment")

    hover(b)
    got = lines(b)
    check(got == [("Time", None), ("Local", "3:12 PM"), ("Realm", "4:12 PM")],
          'hover: header "Time", then "Local 3:12 PM" and "Realm 4:12 PM"', str(got))
    check(b.rt.eval("GameTooltip.shown") is True and b.rt.eval('GameTooltip.owner == (__segment("TIME"))'),
          "hover: the tooltip is shown and owned by the TIME segment")
    check(b.rt.eval('GameTooltip.anchor') == "ANCHOR_CURSOR" and b.rt.eval('#__anchored == 0'),
          "hover: the tooltip sits at the mouse (ANCHOR_CURSOR), not at the tooltip seat")
    check(got[1][1] == str(b.rt.eval('select(2, __segment("TIME")).text')),
          "hover: the Local line is exactly the text the bar shows", str(got))
    cols = b.rt.eval("GameTooltip.lines[2].leftColor[1] == 0.60 and GameTooltip.lines[2].rightColor[1] == 1 "
                     "and GameTooltip.lines[1].color[2] == 1")
    check(cols is True, "hover: header cyan, labels muted, times white")
    texts = " ".join(f"{l} {r or ''}" for l, r in got).lower()
    check(not any(w in texts for w in ("bot", "automat", "macro", "macros")), "client text stays neutral", texts)

    b.run('local f = __segment("TIME"); f.scripts.OnLeave(f)')
    check(b.rt.eval("GameTooltip.shown") is False, "leave: the tooltip hides")
    b.run('GameTooltip:SetOwner(UIParent, "ANCHOR_CURSOR"); GameTooltip:Show(); local f = __segment("TIME"); f.scripts.OnLeave(f)')
    check(b.rt.eval("GameTooltip.shown") is True, "leave: another frame's tooltip is left alone")

    hover(b)
    b.run('local f = __segment("TIME"); f.scripts.OnHide(f)')
    check(b.rt.eval("GameTooltip.shown") is False, "hide with the mouse on it (no OnLeave comes): the tooltip hides")


def test_time_tooltip_formats() -> None:
    print("\n== TIME tooltip: realm time is 12-hour, the way the bar formats local time")
    cases = [((0, 5), "12:05 AM"), ((1, 0), "1:00 AM"), ((9, 30), "9:30 AM"), ((12, 0), "12:00 PM"),
             ((13, 7), "1:07 PM"), ((16, 12), "4:12 PM"), ((23, 59), "11:59 PM")]
    for (hour, minute), want in cases:
        b = Bar()
        b.run(f'__date["%I"], __date["%M"], __date["%p"] = "03", "12", "PM"; __realm = {{ {hour}, {minute} }}')
        b.login()
        hover(b)
        got = lines(b)
        check(len(got) == 3 and got[2] == ("Realm", want), f"realm {hour:02d}:{minute:02d} reads {want}", str(got))
    # local: %I's leading zero goes, midnight and noon read 12, the same call the bar makes
    for (i, m, p), want in ((("01", "05", "AM"), "1:05 AM"), (("12", "00", "AM"), "12:00 AM"), (("11", "45", "PM"), "11:45 PM")):
        b = Bar()
        b.run(f'__date["%I"], __date["%M"], __date["%p"] = "{i}", "{m}", "{p}"')
        b.login()
        hover(b)
        bar_text = str(b.rt.eval('select(2, __segment("TIME")).text'))
        got = lines(b)
        check(got[1] == ("Local", want) and bar_text == want, f"local {i}:{m} {p}: tooltip and bar both read {want}",
              f"{got} bar {bar_text}")
    # no realm clock, or a secret or odd one: the Realm line says so and nothing throws
    for name, pre, setup in (("no GetGameTime", "GetGameTime = nil", ""), ("nil hour", "", "__realm = { nil, 5 }"),
                             ("a secret hour", "", "__realm = { 99, 5 }"), ("a string minute", "", '__realm = { 4, "x" }')):
        b = Bar(pre=pre)
        b.run('__date["%I"], __date["%M"], __date["%p"] = "03", "12", "PM"; ' + setup)
        b.login()
        hover(b)
        got = lines(b)
        check(got == [("Time", None), ("Local", "3:12 PM"), ("Realm", "--")], f"{name}: Local still reads, Realm shows --", str(got))


def test_time_tooltip_refresh() -> None:
    print("\n== TIME tooltip: stays right while the mouse is on it, and never takes another frame's tooltip")
    b = Bar()
    b.run('__date["%I"], __date["%M"], __date["%p"] = "03", "12", "PM"; __realm = { 16, 12 }')
    b.login()
    hover(b)
    clears = b.rt.eval("GameTooltip.clears")
    b.run("local bar = ForeverSTUwaveDataBar; bar.scripts.OnUpdate(bar, 100)")
    check(lines(b)[1:] == [("Local", "3:12 PM"), ("Realm", "4:12 PM")] and b.rt.eval("GameTooltip.clears") == clears,
          "a tick in the same minute rewrites nothing", str(lines(b)))
    b.run('__date["%M"] = "13"; __realm = { 16, 13 }; local bar = ForeverSTUwaveDataBar; bar.scripts.OnUpdate(bar, 100)')
    got = lines(b)
    check(got == [("Time", None), ("Local", "3:13 PM"), ("Realm", "4:13 PM")] and b.rt.eval("GameTooltip.shown") is True,
          "a minute rolling over while hovering updates both lines", str(got))
    check(b.rt.eval('GameTooltip.owner == (__segment("TIME"))') and b.rt.eval("#__anchored") == 0,
          "the refresh keeps the tooltip where it was (no new anchor)")
    b.run('GameTooltip:SetOwner(UIParent, "ANCHOR_CURSOR"); GameTooltip:SetText("Other"); GameTooltip:Show()')
    b.run('__date["%M"] = "14"; __realm = { 16, 14 }; local bar = ForeverSTUwaveDataBar; bar.scripts.OnUpdate(bar, 100)')
    check(lines(b) == [("Other", None)] and b.rt.eval("GameTooltip.owner == UIParent"),
          "another frame's tooltip is never overwritten by the tick", str(lines(b)))
    b.run('__date["%M"] = "15"; __realm = { 16, 15 }; local bar = ForeverSTUwaveDataBar; bar.scripts.OnUpdate(bar, 100)')
    check(lines(b) == [("Other", None)], "and the segment forgets the hover until the mouse comes back")
    hover(b)
    check(lines(b) == [("Time", None), ("Local", "3:15 PM"), ("Realm", "4:15 PM")], "hovering again shows it afresh", str(lines(b)))

    # no FrameHelpers: the tooltip still sits at the mouse
    b = Bar()
    b.run('__FS.FrameHelpers = nil; __date["%I"], __date["%M"], __date["%p"] = "03", "12", "PM"')
    b.login()
    hover(b)
    check(b.rt.eval("GameTooltip.anchor") == "ANCHOR_CURSOR" and b.rt.eval('GameTooltip.owner == (__segment("TIME"))')
          and len(lines(b)) == 3, "without FrameHelpers the tooltip is still shown, at the mouse")


def test_time_tooltip_unavailable() -> None:
    print("\n== TIME tooltip: a client without GameTooltip loses the tooltip and nothing else")
    b = Bar()
    b.run("GameTooltip = nil")
    b.login()
    try:
        hover(b)
        b.run('local f = __segment("TIME"); f.scripts.OnLeave(f); f.scripts.OnHide(f)')
        ok = True
    except Exception as exc:   # noqa: BLE001 - the check is that nothing throws
        ok = False
        print(f"    raised {exc}")
    check(ok, "hover, leave and hide without a GameTooltip raise nothing")


DUR_PRE = """
__dur = { [1] = { 40, 50 }, [5] = { 30, 100 }, [16] = { 9, 60 } }
function GetInventoryItemDurability(slot) local d = __dur[slot]; if d then return d[1], d[2] end end
function GameTooltip:AddLine(t, r, g, b) self.lines[#self.lines + 1] = { left = t, color = { r, g, b } } end
"""


def test_durability_tooltip() -> None:
    print("\n== DUR tooltip: each equipped piece's durability percent on hover, at the mouse")
    b = Bar(pre=DUR_PRE)
    b.login()
    check(b.rt.eval('(__segment("DUR")).mouse') is True, "the DUR segment takes the mouse")
    hover(b, "DUR")
    got = lines(b)
    check(got == [("Durability", None), ("Head", "80%"), ("Chest", "30%"), ("Main Hand", "15%")],
          "header, then one line per piece in slot order with its percent", str(got))
    check(b.rt.eval('GameTooltip.anchor') == "ANCHOR_CURSOR" and b.rt.eval('GameTooltip.owner == (__segment("DUR"))'),
          "at the mouse, owned by the DUR segment")
    cols = b.rt.eval("GameTooltip.lines[2].rightColor[2] == 1 and GameTooltip.lines[3].rightColor[3] < 0.3 "
                     "and GameTooltip.lines[4].rightColor[2] < 0.2")
    check(cols is True, "white when fine, amber under half, pink under a fifth")
    clears = b.rt.eval("GameTooltip.clears")
    b.run("local bar = ForeverSTUwaveDataBar; bar.scripts.OnUpdate(bar, 100)")
    check(b.rt.eval("GameTooltip.clears") == clears, "a tick with nothing changed rewrites nothing")
    b.run("__dur[16] = { 60, 60 }; local bar = ForeverSTUwaveDataBar; bar.scripts.OnUpdate(bar, 100)")
    check(lines(b)[3] == ("Main Hand", "100%"), "a repair while hovering updates the line", str(lines(b)))
    b.run('local f = __segment("DUR"); f.scripts.OnLeave(f)')
    check(b.rt.eval("GameTooltip.shown") is False, "leave: the tooltip hides")
    b.run("__dur = {}")
    hover(b, "DUR")
    check(lines(b) == [("Durability", None), ("Nothing equipped wears down.", None)], "no gear: one muted line",
          str(lines(b)))


def test_durability_shared_data() -> None:
    print("\n== DUR shared data: the export the durability figure reads, and a secret slot is skipped, never compared")
    b = Bar(pre=DUR_PRE)
    b.login()
    check(b.rt.eval("__FS.DataBarDurability.WARN") == 50 and b.rt.eval("__FS.DataBarDurability.LOW") == 20,
          "the wear steps are 50 and 20 percent")
    names = b.rt.eval("__FS.DataBarDurability.SLOT_NAMES[1] .. '|' .. __FS.DataBarDurability.SLOT_NAMES[16]")
    check(names == "Head|Main Hand", "the slot names are the tooltip's", str(names))
    got = b.rt.eval("function() local o = {} for _, p in ipairs(__FS.DataBarDurability.Pieces()) do "
                    "o[#o + 1] = p.slot .. ':' .. p.name .. ':' .. p.cur .. '/' .. p.max .. ':' .. p.pct end return table.concat(o, ' ') end")()
    check(got == "1:Head:40/50:80 5:Chest:30/100:30 16:Main Hand:9/60:15", "Pieces: slot, name, cur, max and percent per piece", str(got))
    # 99 stands in for a secret number in this mock: a secret slot is left out of the list, the tooltip and the sum
    b.run("__dur = { [1] = { 99, 50 }, [5] = { 30, 100 }, [16] = { 9, 99 } }; local bar = ForeverSTUwaveDataBar; bar.scripts.OnUpdate(bar, 100)")
    got = b.rt.eval("function() local o = {} for _, p in ipairs(__FS.DataBarDurability.Pieces()) do o[#o + 1] = p.slot end return table.concat(o, ',') end")()
    check(got == "5", "a slot with a secret value is skipped", str(got))
    hover(b, "DUR")
    check(lines(b) == [("Durability", None), ("Chest", "30%")], "the tooltip skips it too", str(lines(b)))
    check(value_of(b, "DUR") == "30%", "the sum skips it too", value_of(b, "DUR"))


GOLD_PRE = """
__money = 1234567
GetMoney = function() return __money end
function UnitGUID() return "Player-91-AAA" end
function GetUnitName() return "Stu Shockalaka" end
function GetRealmName() return "Forever" end
function UnitClass() return "Shaman", "SHAMAN" end
function time() return 1000 end
RAID_CLASS_COLORS = { SHAMAN = { r = 0, g = 0.44, b = 0.87 }, WARRIOR = { r = 0.78, g = 0.61, b = 0.43 } }
ForeverSTUwaveDB = { gold = { ["Player-91-BBB"] = { name = "Stu Moolah", class = "WARRIOR", copper = 50000 },
                              ["Player-91-CCC"] = { name = "Stu Bank", copper = 9999999 } } }
"""


def test_gold_tooltip() -> None:
    print("\n== GOLD tooltip: every character's gold, richest first, with a total")
    b = Bar(pre=GOLD_PRE)
    b.login()
    b.run("local bar = ForeverSTUwaveDataBar; bar.scripts.OnUpdate(bar, 100)")
    row = b.rt.eval('ForeverSTUwaveDB.gold["Player-91-AAA"]')
    check(row is not None and row["copper"] == 1234567 and str(row["name"]) == "Stu Shockalaka"
          and str(row["class"]) == "SHAMAN", "the character on is recorded by GUID with full name and class")
    hover(b, "GOLD")
    got = lines(b)
    names = [g[0] for g in got]
    check(names[0] == "Gold" and names[1] == "Stu Bank" and names[2].startswith("Stu Shockalaka")
          and names[3] == "Stu Moolah" and names[4] == "Total", "header, richest first, then a total", str(got))
    check("<" in names[2], "the character you are on is marked", names[2])
    check("999" in got[1][1] and "g" in got[1][1] and "5" in got[3][1], "money text per row", str(got))
    check("1128" in got[4][1], "total of all rows (1128g)", got[4][1])
    col = b.rt.eval("GameTooltip.lines[4].leftColor")
    check(col is not None and abs(col[1] - 0.78) < 1e-6, "names in class colour")
    clears = b.rt.eval("GameTooltip.clears")
    b.run("local bar = ForeverSTUwaveDataBar; bar.scripts.OnUpdate(bar, 100)")
    check(b.rt.eval("GameTooltip.clears") == clears, "a tick with nothing changed rewrites nothing")
    b.run("__money = 20000000; local bar = ForeverSTUwaveDataBar; bar.scripts.OnUpdate(bar, 100)")
    check(lines(b)[1][0].startswith("Stu Shockalaka"), "new money while hovering re-sorts", str(lines(b)))


# ---------------------------------------------------------------------------------------------------------------
# Settings (E1): which segments show, in what order, under what title
# ---------------------------------------------------------------------------------------------------------------

TEN = ["fps", "mem", "cpu", "latency", "rested", "eta", "durability", "bags", "time", "gold"]   # what FULL_PRE builds
ALL = ["fps", "mem", "cpu", "latency", "rested", "eta", "durability", "bags", "time", "gold", "rep", "prof"]   # every row of the page
DEFAULT_SHOWN = ["fps", "latency", "rested", "durability", "bags", "time", "gold"]   # MEM and CPU start off
LABELS = {"fps": "FPS", "mem": "FS MEM", "cpu": "FS CPU", "latency": "MS", "rested": "REST", "eta": "LVL", "durability": "DUR",
          "bags": "BAGS", "time": "TIME", "gold": "GOLD", "rep": "REP", "prof": "PROF"}
TIPS = {
    "fps": "Frames per second.",
    "mem": "Memory this addon uses. For bug reports; most players leave it off.",
    "cpu": "Share of one CPU core this addon uses. For bug reports.",
    "latency": "Home and world latency.",
    "rested": "Rested XP as a meter.",
    "eta": "How far you are from the next level, worked out from the XP of your recent kills (quest and other XP are left out). "
           "Hover for the figures.",
    "durability": "Durability across all your gear, as one percent. Hover for each piece.",
    "bags": "Free bag slots.",
    "time": "Realm and local time.",
    "gold": "Gold on this character; the tooltip lists your other characters.",
    "rep": "Your watched faction and its standing.",
    "prof": "Profession skill levels.",
}
LOCK = "At least one segment stays on."

# Every API the ten segments read, so all ten can be built.
FULL_PRE = """
GetNetStats = function() return 0, 0, 40, 55 end
GetXPExhaustion = function() return nil end
UnitXPMax = function() return 1000 end
UnitXP = function() return 0 end
__dur = { [1] = { 40, 50 }, [5] = { 30, 100 } }
function GetInventoryItemDurability(slot) local d = __dur[slot]; if d then return d[1], d[2] end end
__fpsCalls, __memCalls, __cpuCalls = 0, 0, 0
GetFramerate = function() __fpsCalls = __fpsCalls + 1; return 60 end
UpdateAddOnMemoryUsage = function() __memCalls = __memCalls + 1 end
GetAddOnMemoryUsage = function() return 2048 end
UpdateAddOnCPUUsage = function() __cpuCalls = __cpuCalls + 1 end
GetAddOnCPUUsage = function() return 0 end
GetCVar = function() return "0" end
GetTime = function() return 1000 end
GetMoney = function() return 1234567 end
function GameTooltip:AddLine(t, r, g, b) self.lines[#self.lines + 1] = { left = t, color = { r, g, b } } end
"""


def full(pre: str = "", **kw) -> Bar:
    return Bar(pre=FULL_PRE + pre, **kw)


def placed(b: Bar) -> list[str]:
    """The segment keys on the bar, left to right (STATUS left out)."""
    return [k["key"] for k in b.layout() if k["key"] != "link"]


def tick(b: Bar) -> None:
    b.run("local bar = ForeverSTUwaveDataBar; bar.scripts.OnUpdate(bar, 100)")


def api(b: Bar, call: str) -> tuple:
    """Calls FS.DataBarSegments.<call> and answers (ok, reason-or-second-value)."""
    t = b.rt.eval(f"function() local a, b = __FS.DataBarSegments.{call}; return {{ a, b }} end")()
    return t[1], t[2]


def model(b: Bar) -> list[dict]:
    return [dict(r) for r in b.rt.eval("__FS.DataBarSegments.Model()").values()]


def stored(b: Bar, key: str):
    return b.rt.eval(f'__cfg.settings["{key}"]')


def shares_equally(lay: list[dict], width: float = SCREEN_W) -> bool:
    segs = [k for k in lay if k["key"] != "link"]
    return bool(segs) and all(abs(k["w"] - segs[0]["w"]) < 1e-9 for k in segs) and (
        "link" in keys(lay) or contiguous(lay) or abs(segs[-1]["x"] + segs[-1]["w"] - width) < 1e-6)


def test_settings_defaults() -> None:
    print("\n== settings: defaults leave today's bar (minus MEM and CPU, which start off)")
    b = full()
    b.login()
    lay = b.layout()
    check(keys(lay) == DEFAULT_SHOWN, "default order and visibility", str(keys(lay)))
    want_w = SCREEN_W / len(DEFAULT_SHOWN)
    check(all(abs(k["w"] - want_w) < 1e-9 for k in lay) and contiguous(lay),
          "the seven share the width equally (widths re-shared as before), no gap", str([(k["key"], k["w"]) for k in lay]))
    check(all(k["x"] == i * want_w for i, k in enumerate(lay)), "segment i sits at exactly (i - 1) * segWidth",
          str([(k["key"], k["x"]) for k in lay]))
    check([b.seg(k)["dividerShown"] for k in DEFAULT_SHOWN] == [False] + [True] * 6,
          "the first segment has no divider, every other one has", str([b.seg(k)["dividerShown"] for k in DEFAULT_SHOWN]))
    for key in ("mem", "cpu"):
        seg = b.seg(key)
        check(seg["shown"] is False and seg["placed"] is False, f"{key} is built but parked (hidden, no anchors)", str(seg))
    check(all(b.seg(k)["label"] == LABELS[k] for k in TEN), "every default title is today's label",
          str({k: b.seg(k)["label"] for k in TEN}))
    check(all(b.seg(k)["labelShown"] for k in DEFAULT_SHOWN) and all(b.seg(k)["labelW"] == 0 for k in DEFAULT_SHOWN),
          "default titles are shown at their natural width (no clip)")
    check(all(b.seg(k)["firstPt"] == {"point": "LEFT", "rel": "label", "relPoint": "RIGHT", "x": 6, "y": 0}
              for k in DEFAULT_SHOWN), "what follows each title is anchored LABEL_GAP right of it, as always",
          str({k: b.seg(k)["firstPt"] for k in DEFAULT_SHOWN}))
    check(stored(b, "databar.order") is None and stored(b, "databar.seg.fps") is None
          and stored(b, "databar.title.fps") is None, "defaults store nothing")

    # hidden segments are not read, shown ones are
    tick(b)
    tick(b)
    check(b.rt.eval("__memCalls") == 0 and b.rt.eval("__cpuCalls") == 0,
          "MEM and CPU (off) are never read", f"mem {b.rt.eval('__memCalls')} cpu {b.rt.eval('__cpuCalls')}")
    check(b.rt.eval("__fpsCalls") >= 2, "FPS (on) is read every tick")


def test_settings_model() -> None:
    print("\n== settings: Model() rows for the config page")
    b = full()
    b.login()
    rows = model(b)
    check([r["key"] for r in rows] == ALL, "one row per segment in default order, REP and PROF last",
          str([r["key"] for r in rows]))
    check(all(r["label"] == LABELS[r["key"]] and r["title"] == LABELS[r["key"]] and r["titleIsDefault"] for r in rows),
          "label and title are today's label")
    check(all(r["tip"] == TIPS[r["key"]] for r in rows), "tips are the row texts (no click sentence without the toggles)",
          str([r["tip"] for r in rows]))
    check([r["on"] for r in rows] == [k in DEFAULT_SHOWN for k in ALL], "on follows the defaults", str([r["on"] for r in rows]))
    check(all(r["available"] and r.get("reason") is None and r.get("lock") is None for r in rows[:10]),
          "the ten this mock can build are available and unlocked")
    check([r["available"] for r in rows[10:]] == [False, False] and all(r["lock"] == r["reason"] for r in rows[10:]),
          "REP and PROF are unavailable here (no reputation or profession API): disabled with the reason")
    check([r["canUp"] for r in rows] == [False] + [True] * 11 and [r["canDown"] for r in rows] == [True] * 11 + [False],
          "the first row cannot go up and the last cannot go down")
    texts = " ".join(r["tip"] for r in rows).lower()
    check(not any(w in texts for w in ("bot", "automat", "macro")), "tips stay neutral", texts)

    # an unavailable segment: row disabled with a reason, not built, never shown
    b = Bar()                                   # the base mock has no latency, rested, durability, mem or cpu API
    b.login()
    rows = {r["key"]: r for r in model(b)}
    check([k for k in rows] == ALL, "unavailable segments still have a row", str(list(rows)))
    for key in ("mem", "cpu", "latency", "rested", "eta", "durability", "rep", "prof"):
        r = rows[key]
        check(r["available"] is False and r["on"] is False and r["reason"] and r["lock"] == r["reason"],
              f"{key}: unavailable, off, and the lock text names why", str(r))
    check("report" in rows["latency"]["reason"], "the reason says what the client lacks", rows["latency"]["reason"])
    check(api(b, 'SetEnabled("latency", true)')[0] is False and stored(b, "databar.seg.latency") is None,
          "switching an unavailable segment on is refused and stores nothing")
    check(len([c for c in b.children() if c["key"] not in (None, "link")]) == 4, "only the four available segments were built")


def test_settings_order_live() -> None:
    print("\n== settings: order changes re-lay the bar out at once")
    b = full()
    b.login()
    ok, _ = api(b, 'SetOrder({"gold", "fps"})')
    check(ok is True, "SetOrder accepts a partial list")
    check(placed(b) == ["gold", "fps", "latency", "rested", "durability", "bags", "time"],
          "named keys first, the rest in default order, no reload", str(placed(b)))
    lay = b.layout()
    check(all(abs(k["w"] - SCREEN_W / 7) < 1e-9 for k in lay) and contiguous(lay), "widths unchanged by a reorder")
    check(b.seg("gold")["dividerShown"] is False and b.seg("fps")["dividerShown"] is True,
          "the divider follows the position: GOLD first has none, FPS now has one")
    check(len(stored(b, "databar.order")) == 12, "the stored order lists every segment")
    check([r["key"] for r in model(b)][:3] == ["gold", "fps", "mem"], "Model follows the order", str([r["key"] for r in model(b)]))

    ok, _ = api(b, 'SetOrder(__FS.DataBarSegments.Order())')
    check(ok is True and placed(b)[0] == "gold", "SetOrder(Order()) changes nothing")
    api(b, 'SetOrder({"fps","mem","cpu","latency","rested","eta","durability","bags","time","gold","rep","prof"})')
    check(placed(b) == DEFAULT_SHOWN and stored(b, "databar.order") is None,
          "the default order is stored as nothing and comes back as it was", str(placed(b)))

    b = full()
    b.login()
    check(api(b, 'Move("gold", -1)')[0] is True and placed(b)[-2:] == ["gold", "time"], "Move left swaps with the neighbour",
          str(placed(b)))
    check(api(b, 'Move("fps", -1)')[0] is False, "Move refuses at the left end")
    ok, why = api(b, 'Move("prof", 1)')
    check(ok is False, "Move refuses at the right end", str(why))
    check(api(b, 'Move("nope", 1)')[0] is False, "Move refuses an unknown key")
    # hidden segments move too: MEM sits between FPS and CPU even though it is off
    api(b, 'Move("mem", 1)')
    check([r["key"] for r in model(b)][:3] == ["fps", "cpu", "mem"], "a hidden segment moves in the full list",
          str([r["key"] for r in model(b)]))
    check("mem" not in placed(b), "and stays off the bar")


def test_settings_visibility_live() -> None:
    print("\n== settings: switches show and hide segments live; a hidden segment stops updating")
    b = full()
    b.login()
    tick(b)
    ok, _ = api(b, 'SetEnabled("fps", false)')
    lay = b.layout()
    check(ok is True and keys(lay) == DEFAULT_SHOWN[1:], "FPS off: gone from the bar at once", str(keys(lay)))
    check(all(abs(k["w"] - SCREEN_W / 6) < 1e-9 for k in lay) and contiguous(lay),
          "the six left share the width", str([(k["key"], round(k["w"], 1)) for k in lay]))
    check(b.seg("latency")["dividerShown"] is False, "MS is first now and loses its divider")
    seg = b.seg("fps")
    check(seg["shown"] is False and seg["placed"] is False, "the hidden segment is hidden and parked", str(seg))
    before = b.rt.eval("__fpsCalls")
    tick(b)
    tick(b)
    check(b.rt.eval("__fpsCalls") == before, "a hidden segment is not read", f"{before} -> {b.rt.eval('__fpsCalls')}")

    api(b, 'SetEnabled("fps", true)')
    check(placed(b) == DEFAULT_SHOWN and b.rt.eval("__fpsCalls") == before + 1,
          "switched back on: back in its place and read at once, not on the next tick", str(placed(b)))
    check(b.seg("fps").get("value") == "60", "its value is on the bar", str(b.seg("fps").get("value")))

    api(b, 'SetEnabled("mem", true)')
    check(placed(b)[:2] == ["fps", "mem"] and b.rt.eval("__memCalls") == 1, "MEM on: between FPS and MS, read once",
          f"{placed(b)} {b.rt.eval('__memCalls')}")
    check(b.seg("mem").get("value") == "2.0M", "MEM shows its value", str(b.seg("mem").get("value")))
    api(b, 'SetEnabled("mem", false)')
    check("mem" not in placed(b), "MEM off again")

    # a tooltip held by a segment that goes off the bar is let go (the OnHide script runs)
    hover(b, "DUR")
    check(b.rt.eval("GameTooltip.shown") is True, "DUR tooltip is up")
    api(b, 'SetEnabled("durability", false)')
    check(b.rt.eval("GameTooltip.shown") is False, "DUR switched off with the mouse on it: the tooltip hides")


def test_settings_last_segment_stays() -> None:
    print("\n== settings: at least one segment always stays on")
    b = Bar()                                   # fps, bags, time, gold available
    b.login()
    for key in ("fps", "bags", "time"):
        check(api(b, f'SetEnabled("{key}", false)')[0] is True, f"{key} can go off while others stay")
    check(placed(b) == ["gold"], "one left", str(placed(b)))
    ok, why = api(b, 'SetEnabled("gold", false)')
    check(ok is False and why == LOCK, "the last one refuses to go off, and says why", f"{ok} {why}")
    check(stored(b, "databar.seg.gold") is None and placed(b) == ["gold"], "it stays on the bar")
    rows = {r["key"]: r for r in model(b)}
    check(rows["gold"]["on"] is True and rows["gold"]["lock"] == LOCK, "Model locks the last switch with the text",
          str(rows["gold"]))
    check(rows["fps"].get("lock") is None and rows["fps"]["on"] is False, "the others stay free to switch on")
    check(shares_equally(b.layout()) and abs(b.layout()[0]["w"] - SCREEN_W) < 1e-9, "the one left takes the whole bar")
    api(b, 'SetEnabled("fps", true)')
    check(api(b, 'SetEnabled("gold", false)')[0] is True and placed(b) == ["fps"], "with a second one on, the first may go")

    # a save that has every switch off (or turned off by hand) still shows one
    b = full()
    b.run('for _, k in ipairs({"fps","mem","cpu","latency","rested","durability","bags","time","gold"}) do '
          '__cfg.settings["databar.seg." .. k] = false end')
    b.login()
    check(placed(b) == ["fps"] and abs(b.layout()[0]["w"] - SCREEN_W) < 1e-9,
          "every switch off in the save: the first segment in order shows", str(placed(b)))
    row = {r["key"]: r for r in model(b)}["fps"]
    check(row["on"] is True and row["lock"] == LOCK, "Model shows what the bar shows: FPS on and locked", str(row))


def test_settings_bad_saves() -> None:
    print("\n== settings: a hand edited save is read safely")
    b = full()
    b.run('__cfg.settings["databar.order"] = { "gold", "gold", "bogus", 7, "fps" }')
    b.login()
    check(placed(b) == ["gold", "fps", "latency", "rested", "durability", "bags", "time"],
          "repeats, unknown keys and non-text entries are dropped; the rest follow in default order", str(placed(b)))
    b = full()
    b.run('__cfg.settings["databar.order"] = "gold"; __cfg.settings["databar.seg.fps"] = "yes"; '
          '__cfg.settings["databar.title.fps"] = 123; __cfg.settings["databar.title.time"] = "ABCDEFGHIJKLMNO"')
    b.login()
    check(placed(b) == DEFAULT_SHOWN, "an order that is not a list is the default; a switch that is not a boolean is its default",
          str(placed(b)))
    check(b.seg("fps")["label"] == "FPS", "a title that is not text is the default label")
    check(b.seg("time")["label"] == "ABCDEFGHIJ", "a saved title longer than ten characters shows its first ten",
          b.seg("time")["label"])
    # no FS.Config at all: defaults, and the setters say so
    b = full(config=False)
    b.login()
    check(placed(b) == DEFAULT_SHOWN and model(b)[0]["title"] == "FPS", "without FS.Config the bar and the model use the defaults")
    check(api(b, 'SetEnabled("fps", false)')[0] is False and api(b, 'SetTitle("fps", "X")')[0] is False
          and api(b, 'SetOrder({"gold"})')[0] is False and placed(b) == DEFAULT_SHOWN,
          "and the setters refuse without changing anything")
    b = full()
    b.login()
    b.run("__cfgReadOnly = true")
    check(api(b, 'SetEnabled("fps", false)')[0] is False and api(b, 'SetTitle("fps", "X")')[0] is False
          and api(b, 'Move("gold", -1)')[0] is False and placed(b) == DEFAULT_SHOWN, "read only settings: every setter refuses")


def test_settings_titles() -> None:
    print("\n== settings: segment titles (default, custom, empty, at most 10 characters)")
    b = full()
    b.login()
    ok, clean = api(b, 'SetTitle("time", "CLOCK")')
    check(ok is True and clean == "CLOCK" and b.seg("time")["label"] == "CLOCK", "typing renames the title live",
          f"{ok} {clean} {b.seg('time')['label']}")
    check(stored(b, "databar.title.time") == "CLOCK", "stored per segment under databar.title.<seg>")
    row = {r["key"]: r for r in model(b)}["time"]
    check(row["title"] == "CLOCK" and row["label"] == "TIME" and row["titleIsDefault"] is False,
          "Model: the title is CLOCK, the label (the row's own name) stays TIME", str(row))
    check(b.seg("gold")["label"] == "GOLD", "other segments keep theirs")
    check(keys(b.layout()) == DEFAULT_SHOWN, "a rename does not move anything")

    ok, clean = api(b, 'SetTitle("time", "ABCDEFGHIJKLMN")')
    check(clean == "ABCDEFGHIJ" and b.seg("time")["label"] == "ABCDEFGHIJ", "at most ten characters", clean)
    ok, clean = api(b, 'SetTitle("time", "ééééééééééXYZ")')
    check(clean == "é" * 10, "ten characters means ten letters, an accented one counts once", clean)
    ok, clean = api(b, 'SetTitle("time", "|cffff0000HI|r")')
    check("|" not in clean and clean == "cffff0000H", "escape bars are stripped (then cut to ten)", clean)

    # empty: only the value, which moves up to PAD_X
    for key in ("fps", "bags", "gold"):                # a plain value, a meter, and the coins
        api(b, f'SetTitle("{key}", "")')
        seg = b.seg(key)
        check(seg["labelShown"] is False and seg["label"] == "", f"{key}: an empty title hides the label", str(seg))
        check(seg["firstPt"] == {"point": "LEFT", "rel": "segment", "relPoint": "LEFT", "x": 8, "y": 0},
              f"{key}: and the value starts at PAD_X in the segment", str(seg["firstPt"]))
    check(b.seg("fps").get("value") == "60", "the value is untouched")
    check(model(b)[0]["title"] == "" and model(b)[0]["titleIsDefault"] is False, "Model: empty is a title of its own")
    check(stored(b, "databar.title.fps") == "", "an empty title is stored as empty, not as nothing")
    api(b, 'SetTitle("fps", "   ")')
    check(b.seg("fps")["labelShown"] is False, "spaces only count as empty")
    ok, clean = api(b, 'SetTitle("fps", "FPS")')
    check(b.seg("fps")["labelShown"] is True and stored(b, "databar.title.fps") is None
          and b.seg("fps")["firstPt"]["rel"] == "label", "typing the default label back stores nothing and seats the title again",
          str(b.seg("fps")))
    check(api(b, "SetTitle(\"fps\", nil)")[0] is False and api(b, 'SetTitle("nope", "X")')[0] is False,
          "a title that is not text, or for an unknown segment, is refused")

    # a hidden segment keeps its title for when it comes back
    api(b, 'SetTitle("mem", "RAM")')
    check(b.seg("mem")["label"] == "RAM" and "mem" not in placed(b), "a hidden segment is retitled and stays off the bar")
    api(b, 'SetEnabled("mem", true)')
    check(b.seg("mem")["label"] == "RAM" and b.seg("mem")["labelShown"] is True, "and shows the new title when switched on")

    # saved titles apply at login
    b = full()
    b.run('__cfg.settings["databar.title.fps"] = "FRAMES"; __cfg.settings["databar.title.bags"] = ""')
    b.login()
    check(b.seg("fps")["label"] == "FRAMES" and b.seg("bags")["labelShown"] is False, "saved titles are on the bar at login")


def test_settings_title_clipped() -> None:
    print("\n== settings: a long title is clipped before the value, never over it")
    # four segments on a 450 wide bar: 112.5 each; a 10 character title is 65 wide in the mock (6.5 a letter)
    b = Bar(pre="UIParent.w = 450")
    b.login()
    room = 112.5 - 8 - 6 - 40 - 4                      # plain value segment: title room beside a 40 wide value
    api(b, 'SetTitle("fps", "WWWWWWWWWW")')
    seg = b.seg("fps")
    check(seg["labelShown"] is True and abs(seg["labelW"] - room) < 1e-9,
          "a title wider than the room is cut to the room", f"{seg['labelW']} want {room}")
    check(seg["firstPt"]["rel"] == "label", "the value stays anchored to the (clipped) label, so it cannot be overlapped")
    api(b, 'SetTitle("fps", "AB")')
    check(b.seg("fps")["labelW"] == 0, "a title that fits goes back to its natural width", str(b.seg("fps")["labelW"]))
    api(b, 'SetTitle("fps", "WWWWWWWWWW")')
    b.run("UIParent.w = 2560; for _, fn in ipairs(__rescale) do fn() end")
    check(b.seg("fps")["labelW"] == 0, "more room (a rescale): clip lifted")
    b.run("UIParent.w = 450; for _, fn in ipairs(__rescale) do fn() end")
    check(abs(b.seg("fps")["labelW"] - room) < 1e-9, "less room (a rescale): clipped again")

    # a meter has less room still: no room at all drops the title and the value moves up to PAD_X
    api(b, 'SetTitle("bags", "WW")')
    seg = b.seg("bags")
    check(seg["labelShown"] is False and seg["firstPt"]["rel"] == "segment",
          "no room beside the meter and its value: the typed title is dropped, the meter starts at PAD_X", str(seg))
    # but a default title is never touched, at any width (a bar at its defaults lays out as it always did)
    check(b.seg("time")["labelShown"] is True and b.seg("gold")["labelShown"] is True
          and b.seg("time")["labelW"] == 0 and b.seg("gold")["labelW"] == 0,
          "default titles are never clipped or dropped", str((b.seg("time"), b.seg("gold"))))
    api(b, 'SetTitle("bags", "BAGS")')
    check(b.seg("bags")["labelShown"] is True, "typing the default back brings it back at this width too")


def test_settings_link_slot() -> None:
    print("\n== settings: the STATUS slot keeps its rule (before TIME, or at the end without TIME)")
    b = full()
    b.run("__makeBridge(true)")
    b.login()
    check(keys(b.layout()) == ["fps", "latency", "rested", "durability", "bags", "link", "time", "gold"],
          "defaults: STATUS before TIME", str(keys(b.layout())))
    api(b, 'SetOrder({"time", "gold", "fps"})')
    check(keys(b.layout())[:2] == ["link", "time"], "TIME first: STATUS before it, at the left end", str(keys(b.layout())))
    api(b, 'SetOrder({"fps", "time", "gold"})')
    check(keys(b.layout())[:3] == ["fps", "link", "time"], "TIME second: STATUS between FPS and TIME", str(keys(b.layout())))
    api(b, 'SetEnabled("time", false)')
    lay = b.layout()
    check(keys(lay)[-1] == "link" and "time" not in keys(lay), "TIME off: STATUS goes to the end", str(keys(lay)))
    segs = [k for k in lay if k["key"] != "link"]
    check(all(abs(k["w"] - segs[0]["w"]) < 1e-9 for k in segs) and contiguous(lay),
          "the others share the remainder equally and the bar is full", str([(k["key"], round(k["w"], 1)) for k in lay]))
    api(b, 'SetEnabled("time", true)')
    check("link" in keys(b.layout()) and keys(b.layout()).index("link") == keys(b.layout()).index("time") - 1,
          "TIME back: STATUS before it again", str(keys(b.layout())))
    b.run("ForeverStatusStripFrame:Hide()")
    check("link" not in keys(b.layout()) and shares_equally(b.layout()), "strip hidden: no STATUS, equal shares again")


def test_settings_combat() -> None:
    print("\n== settings: in combat a layout change waits for regen (titles are text and apply)")
    b = full()
    b.login()
    b.run("ForeverSTUwaveDataBar.restricted = true")
    before = [(k["key"], k["x"], k["w"]) for k in b.layout()]
    b.run("__combat = true")
    api(b, 'SetEnabled("fps", false)')
    api(b, 'Move("gold", -1)')
    api(b, 'SetTitle("gold", "COIN")')
    check(b.rt.eval("#__blocked") == 0, "nothing restricted is touched in combat", str(list(b.rt.eval("__blocked").values())))
    check([(k["key"], k["x"], k["w"]) for k in b.layout()] == before, "the segments keep their seats until combat ends")
    check(b.seg("gold")["label"] == "COIN", "a retitle (text only) shows at once")
    b.run("__combat = false")
    b.rt.execute('__event("PLAYER_REGEN_ENABLED")')
    check(placed(b) == ["latency", "rested", "durability", "bags", "gold", "time"] and b.rt.eval("#__blocked") == 0,
          "regen replays both changes", str(placed(b)))
    check(shares_equally(b.layout()), "and the six share the width")


def test_settings_failed_segment() -> None:
    print("\n== settings: a segment whose read throws drops off the bar at the next layout")
    b = full("function GetNetStats() error('boom') end")
    b.run("print = function() end")      # the module says once that the segment failed
    b.login()
    lay_before = placed(b)
    check("latency" in lay_before, "MS still has its slot until the layout runs again", str(lay_before))
    b.run("for _, fn in ipairs(__rescale) do fn() end")
    check(placed(b) == [k for k in DEFAULT_SHOWN if k != "latency"] and shares_equally(b.layout()),
          "the next layout closes the gap and re-shares the width", str(placed(b)))
    row = {r["key"]: r for r in model(b)}["latency"]
    check(row["available"] is False and row["on"] is False and row["lock"], "Model shows it unavailable", str(row))
    check(api(b, 'SetEnabled("latency", true)')[0] is False, "and it cannot be switched on")


def test_settings_gold_record_off_bar() -> None:
    print("\n== settings: this character's gold is still recorded with GOLD off the bar")
    b = full(GOLD_PRE)
    b.login()
    tick(b)
    api(b, 'SetEnabled("gold", false)')
    b.run("__money = 777777")
    b.rt.execute('__event("PLAYER_MONEY")')
    row = b.rt.eval('ForeverSTUwaveDB.gold["Player-91-AAA"]')
    check(row is not None and row["copper"] == 777777, "PLAYER_MONEY records the new total", str(row))
    b.run("__money = 888888")
    tick(b)
    check(b.rt.eval('ForeverSTUwaveDB.gold["Player-91-AAA"].copper') == 777777, "a hidden segment is not read by the tick")
    api(b, 'SetEnabled("gold", true)')
    check(b.rt.eval('ForeverSTUwaveDB.gold["Player-91-AAA"].copper') == 888888, "back on the bar it is read at once")
    b.run("__money = 999999")
    b.rt.execute('__event("PLAYER_MONEY")')
    check(b.rt.eval('ForeverSTUwaveDB.gold["Player-91-AAA"].copper') == 888888,
          "on the bar, PLAYER_MONEY leaves the recording to the segment (no second path)")


# ---------------------------------------------------------------------------------------------------------------
# REP and PROF segments, click to open (E2)
# ---------------------------------------------------------------------------------------------------------------

REPPROF_PRE = """
FACTION_STANDING_LABEL4, FACTION_STANDING_LABEL5, FACTION_STANDING_LABEL8 = "Neutral", "Friendly", "Exalted"
__repCalls = 0
__watched = { name = "Thunder Bluff", factionID = 81, reaction = 4, currentReactionThreshold = 0,
              nextReactionThreshold = 3000, currentStanding = 1250 }
C_Reputation = { GetWatchedFactionData = function() __repCalls = __repCalls + 1; return __watched end }
-- GetProfessions answers slot numbers (nil where the character has none); GetProfessionInfo(slot) the details.
__profSlots = { 1, 2, 3, 4 }
__profInfo = { { "Blacksmithing", 142, 150, 164 }, { "Mining", 150, 150, 186 }, { "Cooking", 75, 150, 185 },
               { "First Aid", 40, 150, 129 } }
__profCalls = 0
function GetProfessions() __profCalls = __profCalls + 1; return __profSlots[1], __profSlots[2], __profSlots[3], __profSlots[4], __profSlots[5], __profSlots[6] end
function GetProfessionInfo(i) local p = __profInfo[i]; return p[1], "icon:" .. p[1], p[2], p[3], 0, 0, p[4] end
C_Spell = { GetSpellName = function(id) if id == 2656 then return "Smelting" end end }   -- 2656 is Smelting
"""

OPEN_PRE = """
__opened = {}
function ToggleCharacter(tab) __opened[#__opened + 1] = tab end
function ToggleCalendar() __opened[#__opened + 1] = "calendar" end
function ToggleProfessionsBook() __opened[#__opened + 1] = "professions" end
"""

ADD_LINE = "function GameTooltip:AddLine(t, r, g, bl) self.lines[#self.lines + 1] = { left = t, color = { r, g, bl } } end"
CLICK_TIPS = {
    "durability": " Click opens the character window.", "bags": " Click opens your bags.", "time": " Click opens the calendar.",
    "gold": " Click opens currencies.", "rep": " Click opens reputation.", "prof": " Click opens the profession book.",
}


def rep_pro(extra: str = "", **kw) -> Bar:
    """A bar with every API, REP and PROF switched on and the open calls defined; `extra` is more Lua before the load."""
    b = Bar(pre=FULL_PRE + REPPROF_PRE + OPEN_PRE + extra, **kw)
    b.run('__cfg.settings["databar.seg.rep"] = true; __cfg.settings["databar.seg.prof"] = true')
    return b


def meter_value(b: Bar, label: str):
    return b.rt.eval('function() local f = __segment("%s"); for _, c in ipairs(__frames) do '
                     'if c.kind == "StatusBar" and c.parent and c.parent.parent == f then return c.value end end end' % label)()


def value_of(b: Bar, label: str) -> str:
    return str(b.rt.eval(f'select(2, __segment("{label}")).text'))


def click(b: Bar, label: str, button: str = "LeftButton") -> None:
    b.run(f'local f = __segment("{label}"); f.scripts.OnMouseUp(f, "{button}")')


def S(v):
    return str(v) if isinstance(v, bytes) else v


def prof_cells(b: Bar) -> list[dict]:
    """The PROF icon buttons, left to right, as {icon, number, x, shown}."""
    return [{"icon": S(c["icon"]), "number": S(c["number"]), "x": c["x"], "shown": bool(c["shown"])}
            for c in b.rt.eval("__profCells()").values()]


def prof_shown(b: Bar) -> list[tuple]:
    """(icon, number) for each icon showing on the bar, left to right."""
    return [(c["icon"], c["number"]) for c in prof_cells(b) if c["shown"]]


def prof_attrs(b: Bar, icon: str):
    """The secure attributes on the button wearing `icon` (None when there is no such button)."""
    got = b.rt.eval('function(icon) for _, c in ipairs(__profCells()) do if c.icon == icon then '
                    'return c.button.attrs or {} end end end')(icon)
    return None if got is None else {S(k): S(v) for k, v in dict(got).items()}


def prof_click(b: Bar, icon: str, button: str = "LeftButton") -> None:
    """What a click does after the secure handler: the button's PostClick hooks, as the client runs them."""
    b.rt.eval('function(icon, btn) for _, c in ipairs(__profCells()) do if c.icon == icon then '
              'for _, fn in ipairs(c.button.hooks.PostClick or {}) do fn(c.button, btn) end end end end')(icon, button)


def prof_hover(b: Bar, icon: str, leave: bool = False) -> None:
    b.rt.eval('function(icon, leave) for _, c in ipairs(__profCells()) do if c.icon == icon then '
              'local f = c.button; if leave then f.scripts.OnLeave(f) else f.scripts.OnEnter(f) end end end end')(icon, leave)


def opened(b: Bar) -> list[str]:
    return [S(v) for v in b.rt.eval("__opened").values()]


def blocked(b: Bar) -> list[str]:
    return [S(v) for v in b.rt.eval("__attrBlocked").values()]


def test_rep_segment() -> None:
    print("\n== REP: the watched faction as a meter and its short name")
    b = rep_pro()
    b.login()
    check(placed(b)[-2:] == ["rep", "prof"] and len(placed(b)) == 9, "REP and PROF on (set in the save): last on the bar", str(placed(b)))
    check(value_of(b, "REP") == "Thunder", "the value is the faction's short name, whole words that fit in ten letters",
          value_of(b, "REP"))
    check(abs(meter_value(b, "REP") - 1250 / 3000) < 1e-9, "the meter is progress within the standing (1250 / 3000)",
          str(meter_value(b, "REP")))
    for name, want in (("Stormwind", "Stormwind"), ("Honor Hold", "Honor Hold"), ("Argent Dawn", "Argent"),
                       ("Bloodsail Buccaneers", "Bloodsail"), ("Gadgetzanwolfpack", "Gadgetzanw")):
        b.run(f'__watched.name = "{name}"')
        tick(b)
        check(value_of(b, "REP") == want, f"short name of {name}", value_of(b, "REP"))
    b.run('__watched = nil')
    tick(b)
    check(value_of(b, "REP") == "none" and meter_value(b, "REP") == 0, "nothing watched: the value reads none, the meter is empty")
    b.run('__watched = { name = "Orgrimmar", factionID = 76, reaction = 8, currentReactionThreshold = 42000, '
          'nextReactionThreshold = 42000, currentStanding = 42999 }')
    tick(b)
    check(meter_value(b, "REP") == 1 and value_of(b, "REP") == "Orgrimmar", "at the top standing the meter is full")
    b.run('__watched = { name = "Orgrimmar", factionID = 76, reaction = 4, currentReactionThreshold = 0, '
          'nextReactionThreshold = 3000, currentStanding = 99 }')      # 99 stands in for a secret number
    tick(b)
    check(meter_value(b, "REP") == 0 and value_of(b, "REP") == "Orgrimmar", "a secret standing shows an empty meter, no error")
    b.run('__watched = { name = "x", factionID = 0 }')
    tick(b)
    check(value_of(b, "REP") == "none", "a faction id of 0 is nothing watched")
    b.run('__watched = "junk"')
    tick(b)
    check(value_of(b, "REP") == "none" and b.seg("rep")["shown"] is True, "an answer that is not a table reads as nothing, nothing throws")

    # off by default: not on the bar, not read
    b = Bar(pre=FULL_PRE + REPPROF_PRE)
    b.login()
    tick(b)
    check("rep" not in placed(b) and b.rt.eval("__repCalls") == 0 and b.rt.eval("__profCalls") == 0,
          "REP and PROF are off until switched on, and are not read", str(placed(b)))
    api(b, 'SetEnabled("rep", true)')
    check(placed(b)[-1] == "rep" and value_of(b, "REP") == "Thunder", "switched on: read at once", str(placed(b)))
    check(stored(b, "databar.seg.rep") is True, "stored under databar.seg.rep")


def hover_lines(b: Bar, label: str) -> list[tuple]:
    hover(b, label)
    return lines(b)


def test_rep_tooltip() -> None:
    print("\n== REP tooltip: faction, standing, current / max")
    b = rep_pro(ADD_LINE)
    b.login()
    got = hover_lines(b, "REP")
    check(got[:3] == [("Thunder Bluff", None), ("Standing", "Neutral"), ("Progress", "1250 / 3000")],
          "header the faction, then its standing and progress", str(got))
    check(b.rt.eval("GameTooltip.anchor") == "ANCHOR_CURSOR" and b.rt.eval('GameTooltip.owner == (__segment("REP"))'),
          "at the mouse, owned by the segment")
    clears = b.rt.eval("GameTooltip.clears")
    tick(b)
    check(b.rt.eval("GameTooltip.clears") == clears, "a tick with nothing changed rewrites nothing")
    b.run("__watched.currentStanding = 1500")
    b.rt.execute('__event("UPDATE_FACTION")')
    check(lines(b)[2] == ("Progress", "1500 / 3000"), "a reputation gain while hovering updates the line", str(lines(b)))
    b.run('__watched = { name = "Orgrimmar", factionID = 76, reaction = 8, currentReactionThreshold = 42000, '
          'nextReactionThreshold = 42000, currentStanding = 42999 }')
    b.rt.execute('__event("UPDATE_FACTION")')
    check(lines(b) == [("Orgrimmar", None), ("Standing", "Exalted"), ("Progress", "Max")], "the top standing reads Max", str(lines(b)))
    b.run("__watched = nil")
    b.rt.execute('__event("UPDATE_FACTION")')
    check(lines(b) == [("Reputation", None), ("No faction is watched.", None)], "nothing watched says so", str(lines(b)))
    b.run('local f = __segment("REP"); f.scripts.OnLeave(f)')
    check(b.rt.eval("GameTooltip.shown") is False, "leave hides it")
    texts = " ".join(f"{l} {r or ''}" for l, r in got).lower()
    check(not any(w in texts for w in ("bot", "automat", "macro")), "client text stays neutral", texts)


def test_prof_segment_and_tooltip() -> None:
    print("\n== PROF: an icon and a number for each profession on the bar, every profession in the tooltip")
    b = rep_pro(ADD_LINE)
    b.login()
    want = [("icon:Blacksmithing", "142"), ("icon:Mining", "150"), ("icon:Cooking", "75"), ("icon:First Aid", "40")]
    check(prof_shown(b) == want, "one icon per profession, each with its skill number, the two primaries first",
          str(prof_shown(b)))
    check(b.rt.eval('select(2, __segment("PROF")).shown') is False, "with icons up the text value is hidden")
    got = hover_lines(b, "PROF")
    check(got == [("Professions", None), ("Blacksmithing", "142 / 150"), ("Mining", "150 / 150"), ("Cooking", "75 / 150"),
                  ("First Aid", "40 / 150")], "the tooltip lists all of them with their max, primaries first", str(got))
    b.run("__profInfo[1][2] = 143")
    b.rt.execute('__event("SKILL_LINES_CHANGED")')
    check(prof_shown(b)[0] == ("icon:Blacksmithing", "143") and lines(b)[1] == ("Blacksmithing", "143 / 150"),
          "a skill up (SKILL_LINES_CHANGED) updates the number and the open tooltip at once", f"{prof_shown(b)} {lines(b)}")
    b.run('__profSlots = { 1 }')
    tick(b)
    check(prof_shown(b) == [("icon:Blacksmithing", "143")], "one profession reads as one icon", str(prof_shown(b)))
    b.run('__profSlots = {}')
    tick(b)
    check(prof_shown(b) == [] and value_of(b, "PROF") == "none" and b.rt.eval('select(2, __segment("PROF")).shown') is True,
          "none learned reads none and no icon", f"{prof_shown(b)} {value_of(b, 'PROF')}")
    check(lines(b) == [("Professions", None), ("No professions learned.", None)], "and the tooltip says so", str(lines(b)))
    b.run('__profInfo = { { "Herbalism", 300, 300, 182 }, { "Zzzz Craft", 12, 75, 0 } }; __profSlots = { 1, 2 }')
    tick(b)
    check(prof_shown(b) == [("icon:Herbalism", "300"), ("icon:Zzzz Craft", "12")],
          "an unknown profession still gets its own icon", str(prof_shown(b)))
    b.run('GetProfessionInfo = function() return "Mining", "icon", 98, 150 end; __profSlots = { 1 }')   # no skill line
    tick(b)
    check(prof_shown(b) == [("icon", "98")], "the name stands in when the skill line is missing", str(prof_shown(b)))
    b.run('GetProfessionInfo = function() return "Mining", "icon", 98, nil end')
    tick(b)
    hover(b, "PROF")
    check(lines(b)[1] == ("Mining", "98"), "a missing max shows the skill alone", str(lines(b)))
    b.run('GetProfessionInfo = function() return "Mining", "icon", 99, 150 end')       # 99 is the mock's secret number
    tick(b)
    check(prof_shown(b) == [] and value_of(b, "PROF") == "none" and b.seg("prof")["shown"] is True,
          "a secret skill reads as nothing, no throw", f"{prof_shown(b)} {value_of(b, 'PROF')}")


PROF_ICON, PROF_STEP = 16, 48          # an icon is the bar height less 2 units clear above and below; a cell is 48 wide
FIRST_X = 8 + 26 + 6                   # PAD_X, the "PROF" title (the mock's 6.5 a letter), LABEL_GAP


def test_prof_icons_geometry() -> None:
    print("\n== PROF icons: crisp, bar height, fixed cells, only as many as fit")
    b = rep_pro(ADD_LINE)
    b.login()
    cells = prof_cells(b)
    check([c["x"] for c in cells] == [FIRST_X + i * PROF_STEP for i in range(4)],
          "the icons stand after the title, one fixed cell apart", str([c["x"] for c in cells]))
    sized = b.rt.eval('function() local out = {} for _, c in ipairs(__profCells()) do out[#out + 1] = { c.button.w, c.button.h } end '
                      'return out end')()
    check(all(v[0] == PROF_ICON and v[1] == PROF_ICON for v in (list(x.values()) for x in sized.values())),
          "each button is 16 by 16 (the bar is 20: the rails and 2 units of room each side)", str(sized))
    tex = b.rt.eval('function() for _, c in ipairs(__profCells()) do for _, t in ipairs(__frames) do '
                    'if t.kind == "texture" and t.parent == c.button then return { t.snap, t.texcoord[1], t.texcoord[2], '
                    't.texcoord[3], t.texcoord[4] } end end end end')()
    check(list(tex.values()) == [True, 0.07, 0.93, 0.07, 0.93],
          "the icon is pixel snapped and cropped of its baked border like every other icon here", str(list(tex.values())))
    # a number growing from 2 to 3 digits never moves an icon: the cell is as wide as 3 digits
    b.run("__profInfo[3][2] = 5")
    tick(b)
    before = [c["x"] for c in prof_cells(b)]
    b.run("__profInfo[3][2] = 375")
    tick(b)
    check([c["x"] for c in prof_cells(b)] == before, "a longer number moves nothing", str(before))
    check(prof_shown(b)[2] == ("icon:Cooking", "375"), "and shows as typed", str(prof_shown(b)))

    # six professions on a bar of eleven segments: only the cells that fit whole are shown
    b = rep_pro(ADD_LINE)
    b.run('__profInfo = { { "Blacksmithing", 142, 150, 164 }, { "Mining", 150, 150, 186 }, { "Cooking", 75, 150, 185 }, '
          '{ "First Aid", 40, 150, 129 }, { "Herbalism", 12, 75, 182 }, { "Fishing", 7, 75, 356 } }; '
          '__profSlots = { 1, 2, 3, 4, 5, 6 }')
    b.login()
    check(len(prof_shown(b)) == 5 and len(prof_cells(b)) == 6,
          "six professions, nine segments: five whole cells show", f"{len(prof_shown(b))} of {len(prof_cells(b))}")
    for key in ("mem", "cpu"):
        api(b, f'SetEnabled("{key}", true)')
    shown = prof_shown(b)
    right = max(c["x"] for c in prof_cells(b) if c["shown"]) + 40
    seg_w = SCREEN_W / 11
    check(len(shown) == 4 and right <= seg_w - 4 + 1e-6, "eleven segments: four fit, and none runs past its slot",
          f"{len(shown)} right edge {right} slot {seg_w}")
    api(b, 'SetTitle("prof", "")')
    check(prof_cells(b)[0]["x"] == 8, "no title: the icons start at PAD_X", str(prof_cells(b)[0]["x"]))
    api(b, 'SetTitle("prof", "PROF")')
    check(prof_cells(b)[0]["x"] == FIRST_X, "the title back moves them back", str(prof_cells(b)[0]["x"]))
    api(b, 'SetTitle("prof", "PROFESSION")')
    check(prof_cells(b)[0]["x"] == 8 + 65 + 6, "a longer title pushes the icons along", str(prof_cells(b)[0]["x"]))


def test_prof_icons_actions() -> None:
    print("\n== PROF icons: a secure spell for the crafts and Smelting, the professions book for the rest")
    b = rep_pro(ADD_LINE)
    b.login()
    for icon, spell in (("icon:Blacksmithing", "Blacksmithing"), ("icon:Mining", "Smelting"), ("icon:Cooking", "Cooking"),
                        ("icon:First Aid", "First Aid")):
        a = prof_attrs(b, icon)
        check(a is not None and a.get("type") == "spell" and a.get("spell") == spell and a.get("useOnKeyDown") is False,
              f"{icon}: type spell, spell {spell}, up clicks", str(a))
        b.run("__opened = {}")
        prof_click(b, icon)
        check(opened(b) == [], f"{icon}: the click after the secure cast opens nothing of its own", str(opened(b)))
    check(b.rt.eval('function() for _, c in ipairs(__profCells()) do return c.button.clicks[1] end end')() == "LeftButtonUp",
          "left button, on release, only")
    check(b.rt.eval('function() for _, c in ipairs(__profCells()) do return c.button.parent == (__segment("PROF")) end end')(),
          "the buttons are children of the PROF segment")
    check(b.rt.eval('(__segment("PROF")).scripts.OnMouseUp == nil'), "a click on the segment itself opens nothing")

    # Herbalism, Skinning and Fishing have no window of their own: the professions book
    b.run('__profInfo = { { "Herbalism", 300, 300, 182 }, { "Skinning", 90, 150, 393 }, { "Fishing", 7, 75, 356 } }; '
          '__profSlots = { 1, 2, 3 }')
    b.rt.execute('__event("SKILL_LINES_CHANGED")')
    for icon in ("icon:Herbalism", "icon:Skinning", "icon:Fishing"):
        a = prof_attrs(b, icon)
        check(a is not None and a.get("type") is None and a.get("spell") is None, f"{icon}: no secure action", str(a))
        b.run("__opened = {}")
        prof_click(b, icon)
        check(opened(b) == ["professions"], f"{icon}: a click opens the professions book", str(opened(b)))
        b.run("__opened = {}")
        prof_click(b, icon, "RightButton")
        check(opened(b) == [], f"{icon}: a right click does nothing")
    b.run("__combat = true; __opened = {}")
    prof_click(b, "icon:Fishing")
    check(opened(b) == [], "in combat the book is not opened")
    b.run("__combat = false")
    # the earlier icons are still there, hidden, and keep their spells
    check(prof_attrs(b, "icon:Blacksmithing") is not None and prof_attrs(b, "icon:Blacksmithing").get("spell") == "Blacksmithing",
          "a profession that left the bar keeps its button, hidden")
    check(not any(c["shown"] and c["icon"] == "icon:Blacksmithing" for c in prof_cells(b)), "and does not show")

    # an unknown profession is a book opener too, never a guessed spell
    b = rep_pro(ADD_LINE)
    b.run('__profInfo = { { "Zzzz Craft", 12, 75, 0 } }; __profSlots = { 1 }')
    b.login()
    check(prof_attrs(b, "icon:Zzzz Craft").get("type") is None, "an unknown profession casts nothing")
    prof_click(b, "icon:Zzzz Craft")
    check(opened(b) == ["professions"], "and opens the book", str(opened(b)))

    # no Smelting name on this client: Mining opens the book instead of casting a guess
    b = rep_pro(ADD_LINE + "\nC_Spell = nil")
    b.login()
    check(prof_attrs(b, "icon:Mining").get("type") is None, "without a Smelting name Mining casts nothing")
    prof_click(b, "icon:Mining")
    check(opened(b) == ["professions"], "and opens the book", str(opened(b)))
    # the older spell name call answers too
    b = rep_pro(ADD_LINE + "\nC_Spell = nil; function GetSpellInfo(id) if id == 2656 then return 'Schmelzen' end end")
    b.login()
    check(prof_attrs(b, "icon:Mining").get("spell") == "Schmelzen", "GetSpellInfo names Smelting on a client without C_Spell")

    # the profession book is the spell book's profession page, or the skill pane, whichever this client has
    b = rep_pro("ToggleProfessionsBook = nil; BOOKTYPE_PROFESSION = 7; function ToggleSpellBook(t) __opened[#__opened + 1] = 'book' .. t end")
    b.run('__profInfo = { { "Fishing", 7, 75, 356 } }; __profSlots = { 1 }')
    b.login()
    prof_click(b, "icon:Fishing")
    check(opened(b) == ["book7"], "no professions book: the spell book's profession page", str(opened(b)))
    b = rep_pro("ToggleProfessionsBook = nil; ToggleSpellBook = nil; SkillFrame = {}")
    b.run('__profInfo = { { "Fishing", 7, 75, 356 } }; __profSlots = { 1 }')
    b.login()
    prof_click(b, "icon:Fishing")
    check(opened(b) == ["SkillFrame"], "neither: the character window's skill pane", str(opened(b)))
    b = rep_pro("ToggleProfessionsBook = nil; ToggleSpellBook = nil")
    b.run('__profInfo = { { "Fishing", 7, 75, 356 } }; __profSlots = { 1 }')
    b.login()
    prof_click(b, "icon:Fishing")
    check(opened(b) == [], "no way to open it on this client: nothing happens")
    rows = {r["key"]: r for r in model(b)}
    check(rows["prof"]["tip"] == TIPS["prof"], "and the row tip drops the click sentence", rows["prof"]["tip"])


def test_prof_icons_combat() -> None:
    print("\n== PROF icons: attributes, icons and seats change out of combat only")
    # logged in during a fight: nothing is built or written until it ends
    b = rep_pro(ADD_LINE + "\n__combat = true")
    b.login()
    check(prof_cells(b) == [] and blocked(b) == [], "login in combat: no button, no attribute write attempted",
          f"{prof_cells(b)} {blocked(b)}")
    b.run("__combat = false")
    b.rt.execute('__event("PLAYER_REGEN_ENABLED")')
    check(len(prof_shown(b)) == 4 and prof_attrs(b, "icon:Blacksmithing").get("spell") == "Blacksmithing" and blocked(b) == [],
          "combat over: the icons come up bound", f"{prof_shown(b)} {blocked(b)}")

    # a fight with the bar up: numbers move, nothing else does
    b = rep_pro(ADD_LINE)
    b.login()
    x0 = [c["x"] for c in prof_cells(b)]
    b.run("__combat = true; __profInfo[1][2] = 144")
    b.rt.execute('__event("SKILL_LINES_CHANGED")')
    check(prof_shown(b)[0] == ("icon:Blacksmithing", "144"), "a skill up in combat shows at once", str(prof_shown(b)))
    b.run("__profSlots = { 2, 3 }")          # Blacksmithing and First Aid are dropped mid fight
    tick(b)
    check(len(prof_shown(b)) == 4 and [c["x"] for c in prof_cells(b)] == x0 and blocked(b) == [],
          "the set changing in combat is held: same icons, same seats, no write", f"{prof_shown(b)} {blocked(b)}")
    api(b, 'SetTitle("prof", "PROFESSION")')
    check([c["x"] for c in prof_cells(b)] == x0 and blocked(b) == [], "a retitle in combat moves no icon", str([c["x"] for c in prof_cells(b)]))
    b.run("__combat = false")
    b.rt.execute('__event("PLAYER_REGEN_ENABLED")')
    check([i for i, _ in prof_shown(b)] == ["icon:Mining", "icon:Cooking"] and prof_cells(b)[0]["x"] == 8 + 65 + 6
          and blocked(b) == [], "combat over: the held set and the new title land", f"{prof_shown(b)} {blocked(b)}")

    # learning one out of combat binds it on the spot
    b.run('__profInfo[5] = { "Alchemy", 1, 75, 171 }; __profSlots = { 2, 3, 5 }')
    b.rt.execute('__event("SKILL_LINES_CHANGED")')
    a = prof_attrs(b, "icon:Alchemy")
    check(a is not None and a.get("spell") == "Alchemy" and len(prof_shown(b)) == 3 and blocked(b) == [],
          "a newly learned profession gets a bound icon", f"{a} {prof_shown(b)}")
    # and only ever once per profession: re-reading builds no second button
    n = len(prof_cells(b))
    tick(b); tick(b)
    b.rt.execute('__event("SKILL_LINES_CHANGED")')
    check(len(prof_cells(b)) == n, "re-reading makes no second button", f"{n} -> {len(prof_cells(b))}")
    b.run("__profSlots = { 2, 3 }")
    b.rt.execute('__event("SKILL_LINES_CHANGED")')
    check([i for i, _ in prof_shown(b)] == ["icon:Mining", "icon:Cooking"], "an unlearned one goes", str(prof_shown(b)))
    b.run("__profSlots = { 2, 3, 5 }")
    b.rt.execute('__event("SKILL_LINES_CHANGED")')
    check(prof_attrs(b, "icon:Alchemy").get("spell") == "Alchemy" and len(prof_shown(b)) == 3 and blocked(b) == [],
          "and comes back with its spell when learned again")


def test_prof_icons_hover() -> None:
    print("\n== PROF icons: the profession tooltip, and nothing of the data bar reaches above the bar")
    b = rep_pro(ADD_LINE)
    b.login()
    prof_hover(b, "icon:Mining")
    got = lines(b)
    check(got[0] == ("Professions", None) and ("Mining", "150 / 150") in got, "pointing at an icon shows the profession list", str(got))
    check(b.rt.eval("GameTooltip.anchor") == "ANCHOR_CURSOR" and b.rt.eval('GameTooltip.owner == (__segment("PROF"))'),
          "at the mouse, owned by the segment")
    b.run("__profInfo[2][2] = 149")
    b.rt.execute('__event("SKILL_LINES_CHANGED")')
    check(("Mining", "149 / 150") in lines(b), "a skill change while the pointer is on the icon updates it", str(lines(b)))
    prof_hover(b, "icon:Mining", leave=True)
    check(b.rt.eval("GameTooltip.shown") is False, "leaving the icon hides it")
    b.run("__combat = true")
    prof_hover(b, "icon:Mining")
    check(lines(b)[-1] == ("Opens after combat.", None), "in combat the tooltip says the click opens after it", str(lines(b)))
    texts = " ".join(f"{l} {r or ''}" for l, r in lines(b)).lower()
    check(not any(w in texts for w in ("bot", "automat", "macro")), "client text stays neutral", texts)

    # the data bar's own frames stay inside its 20 units: nothing of it can take the pointer from the XP bar above
    b = rep_pro(ADD_LINE)
    b.login()
    over = b.rt.eval('function() local out = {} for _, f in ipairs(__frames) do '
                     'if f.mouse and f.parent and (f.parent == ForeverSTUwaveDataBar or f.parent.parent == ForeverSTUwaveDataBar) then '
                     'local y, h = f.pt and f.pt.y or 0, f.h or 0 '
                     'if y > 0 or h > 20 or (f.pt and f.pt.relPoint ~= "TOPLEFT" and f.pt.relPoint ~= "LEFT") then '
                     'out[#out + 1] = tostring(f.name) .. ":" .. f.kind .. ":" .. y .. ":" .. h end end end return out end')()
    check(len(over) == 0, "every frame of the bar that takes the mouse sits at or under its top edge and is at most 20 high",
          str(list(over.values())))
    check(b.rt.eval("ForeverSTUwaveDataBar.mouse") in (None, False), "the bar itself takes no mouse")


def test_event_refresh() -> None:
    print("\n== REP and PROF: refreshed on their events only while on the bar")
    b = Bar(pre=FULL_PRE + REPPROF_PRE + OPEN_PRE)
    b.login()                                    # REP and PROF are off
    check(b.rt.eval("__repCalls") == 0 and b.rt.eval("__profCalls") == 0, "off: nothing read at login")
    b.rt.execute('__event("UPDATE_FACTION")')
    b.rt.execute('__event("SKILL_LINES_CHANGED")')
    check(b.rt.eval("__repCalls") == 0 and b.rt.eval("__profCalls") == 0, "off: the events read nothing")
    registered = b.rt.eval("function() local out = {} for _, f in ipairs(__frames) do if f.events then "
                           "for e in pairs(f.events) do out[#out + 1] = e end end end return out end")()
    registered = [str(v) for v in registered.values()]
    check("UPDATE_FACTION" in registered and "SKILL_LINES_CHANGED" in registered, "both events are registered", str(registered))
    api(b, 'SetEnabled("rep", true)')
    n = b.rt.eval("__repCalls")
    b.run("__watched.currentStanding = 2000")
    b.rt.execute('__event("UPDATE_FACTION")')
    check(b.rt.eval("__repCalls") == n + 1 and abs(meter_value(b, "REP") - 2000 / 3000) < 1e-9,
          "on: UPDATE_FACTION reads it once and moves the meter", f"{n} -> {b.rt.eval('__repCalls')}")
    check(b.rt.eval("__profCalls") == 0, "and does not read PROF")
    # a client that refuses the event names: the bar still loads
    b = Bar(pre=FULL_PRE + REPPROF_PRE + "local real = __FS.FrameHelpers; __FS.FrameHelpers = { RegisterEvent = function() return false end }")
    b.login()
    check(placed(b) == DEFAULT_SHOWN, "a refused event name is skipped and the bar loads as usual")


def test_click_opens() -> None:
    print("\n== click: DUR, TIME, GOLD, REP and PROF open their window out of combat")
    b = rep_pro(ADD_LINE)
    b.login()
    for label, want in (("DUR", "PaperDollFrame"), ("TIME", "calendar"), ("GOLD", "TokenFrame"), ("REP", "ReputationFrame")):
        b.run("__opened = {}")
        click(b, label)
        got = [str(v) for v in b.rt.eval("__opened").values()]
        check(got == [want], f"{label}: a left click calls {want}", str(got))
        b.run("__opened = {}")
        click(b, label, "RightButton")
        check(len(b.rt.eval("__opened")) == 0, f"{label}: a right click does nothing")
    check(b.rt.eval('(__segment("FPS")).scripts == nil'), "FPS stays click-through, no scripts")
    rows = {r["key"]: r for r in model(b)}
    check(all(rows[k]["tip"] == TIPS[k] + CLICK_TIPS[k] for k in ("durability", "time", "gold", "rep", "prof")),
          "the row tips end with the click sentence", str({k: rows[k]["tip"] for k in ("durability", "time", "gold", "rep", "prof")}))
    check(len(b.rt.eval("__opened")) == 0 and b.rt.eval('(__segment("PROF")).scripts.OnMouseUp == nil'),
          "PROF opens from its icons, not from the segment")
    check(rows["bags"]["tip"] == TIPS["bags"], "BAGS has no click sentence while there is no stock backpack button")

    # a toggle that throws, or is missing, is harmless
    b.run('function ToggleCalendar() error("nope") end')
    try:
        click(b, "TIME")
        ok = True
    except Exception as exc:  # noqa: BLE001
        ok = False
        print(f"    raised {exc}")
    check(ok, "a toggle that throws never throws out of the click")
    b = rep_pro("ToggleCalendar = nil; ToggleCharacter = nil")
    b.login()
    for label in ("TIME", "DUR", "GOLD", "REP"):
        click(b, label)
    check(len(b.rt.eval("__opened")) == 0, "a client without the toggles: the click does nothing")
    rows = {r["key"]: r for r in model(b)}
    check(all(rows[k]["tip"] == TIPS[k] for k in ("durability", "time", "gold", "rep")),
          "and the row tips drop the click sentence", str({k: rows[k]["tip"] for k in ("durability", "time", "gold", "rep")}))


def test_click_in_combat() -> None:
    print("\n== click in combat: nothing opens, the tooltip says when")
    b = rep_pro(ADD_LINE)
    b.login()
    b.run("__combat = true")
    for label in ("DUR", "TIME", "GOLD", "REP"):
        click(b, label)
    check(len(b.rt.eval("__opened")) == 0, "no window is opened in combat")
    for label, head in (("TIME", "Time"), ("DUR", "Durability"), ("GOLD", "Gold"), ("REP", "Thunder Bluff"), ("PROF", "Professions")):
        got = hover_lines(b, label)
        check(got[0][0] == head and got[-1] == ("Opens after combat.", None), f"{label}: the tooltip's last line says it opens after combat",
              str(got))
    # leaving combat while the mouse stays on it: the next tick drops the line and the click works
    hover(b, "TIME")
    b.run("__combat = false")
    tick(b)
    check(all(l[0] != "Opens after combat." for l in lines(b)), "combat over: the line goes at the next tick", str(lines(b)))
    click(b, "TIME")
    check([str(v) for v in b.rt.eval("__opened").values()] == ["calendar"], "and the click opens it")
    # no AddLine on the tooltip (an old client): no throw
    b = rep_pro()
    b.login()
    b.run("__combat = true")
    try:
        hover(b, "TIME")
        ok = True
    except Exception as exc:  # noqa: BLE001
        ok = False
        print(f"    raised {exc}")
    check(ok, "a tooltip without AddLine takes no note and throws nothing")


def test_bags_secure_click() -> None:
    print("\n== BAGS: the click is a secure delegate to the stock backpack button, never an addon call")
    stock = 'MainMenuBarBackpackButton = { Click = function() end }'
    b = Bar(pre=stock + "\nfunction ToggleAllBags() __opened = (__opened or 0) + 1 end")
    b.login()
    btn = b.rt.eval('function() for _, f in ipairs(__frames) do if f.kind == "Button" then return f end end end')()
    check(btn is not None, "a secure button is laid over the BAGS segment")
    attrs = b.rt.eval('function() for _, f in ipairs(__frames) do if f.kind == "Button" then return f.attrs end end end')()
    check(attrs["type"] == "click" and attrs["useOnKeyDown"] is False
          and b.rt.eval('function() for _, f in ipairs(__frames) do if f.kind == "Button" then return f.attrs.clickbutton == MainMenuBarBackpackButton end end end')(),
          "type click, clickbutton the stock backpack button, up clicks", str(dict(attrs)))
    check(b.rt.eval('function() for _, f in ipairs(__frames) do if f.kind == "Button" then return f.parent == (__segment("BAGS")) end end end')(),
          "it is a child of the BAGS segment")
    check(b.rt.eval('(__segment("BAGS")).scripts == nil') and b.rt.eval("__opened") is None,
          "the segment itself keeps no script and no addon call opens a bag")
    check({r["key"]: r for r in model(b)}["bags"]["tip"] == TIPS["bags"] + CLICK_TIPS["bags"], "the row tip carries the click sentence")

    # no stock button: no overlay, no sentence
    b = Bar()
    b.login()
    check(b.rt.eval('function() for _, f in ipairs(__frames) do if f.kind == "Button" then return true end end return false end')() is False,
          "without the stock button there is no overlay")

    # login in combat: SetAttribute is protected, so the overlay is bound once combat ends
    b = Bar(pre=stock + "\n__combat = true")
    b.login()
    bound = b.rt.eval('function() for _, f in ipairs(__frames) do if f.kind == "Button" and f.attrs then return true end end return false end')()
    check(bound is False, "in combat nothing is bound")
    b.run("__combat = false")
    b.rt.execute('__event("PLAYER_REGEN_ENABLED")')
    check(b.rt.eval('function() for _, f in ipairs(__frames) do if f.kind == "Button" and f.attrs and f.attrs.type == "click" then return true end end return false end')(),
          "PLAYER_REGEN_ENABLED binds it")
    b.run("local n = 0; for _, f in ipairs(__frames) do if f.kind == 'Button' then n = n + 1 end end; __buttons = n")
    b.rt.execute('__event("PLAYER_ENTERING_WORLD")')
    b.run("local n = 0; for _, f in ipairs(__frames) do if f.kind == 'Button' then n = n + 1 end end; __buttons2 = n")
    check(b.rt.eval("__buttons") == 1 and b.rt.eval("__buttons2") == 1, "binding again makes no second overlay")


# ---------------------------------------------------------------------------------------------------------------
# LVL: kills and time to level from the XP of recent kills (LevelEta.lua figures, the ETA table draws them)
# ---------------------------------------------------------------------------------------------------------------

# A client that reports XP: UnitXP / UnitXPMax read __xp / __xpMax, GetTime reads __now, the kill wording is the game's own
# format, and "SECRET" stands for a secret string (99 stays the secret number). __matched stays false while no pattern was
# ever tried on a secret message.
ETA_PRE = """
__xp, __xpMax, __now = 0, 1000, 1000
UnitXP = function() return __xp end
UnitXPMax = function() return __xpMax end
GetTime = function() return __now end
COMBATLOG_XPGAIN_FIRSTPERSON = "%s dies, you gain %d experience."
COMBATLOG_XPGAIN_FIRSTPERSON_UNNAMED = "You gain %d experience."
__FS.IsSecret = function(v) return v == 99 or v == "SECRET" end
__matched = false
do
    local match, find, gmatch = string.match, string.find, string.gmatch
    string.match = function(s, ...) if s == "SECRET" then __matched = true end return match(s, ...) end
    string.find = function(s, ...) if s == "SECRET" then __matched = true end return find(s, ...) end
    string.gmatch = function(s, ...) if s == "SECRET" then __matched = true end return gmatch(s, ...) end
end
"""
CYAN, AMBER, PINK, MUTED, UNLIT = (0, 1, 1), (1, 0.7137, 0.2824), (1, 0.180, 0.592), (0.6157, 0.5765, 0.7686), (0.1451, 0.0824, 0.2902)
WHITE = (1, 1, 1)


def plain_lua(v):
    """A Lua table as a python list (keys 1..n) or dict, strings as str."""
    if isinstance(v, bytes):
        return v.decode()
    if lua_type(v) == "table":
        items = {k: plain_lua(x) for k, x in v.items()}
        if items and all(isinstance(k, (int, float)) for k in items) and sorted(items) == list(range(1, len(items) + 1)):
            return [items[i] for i in range(1, len(items) + 1)]
        return {(k.decode() if isinstance(k, bytes) else k): x for k, x in items.items()}
    return v


def eta_bar(extra: str = "", on: bool = True, look: str | None = None, **kw) -> Bar:
    """A bar whose client reports XP, logged in, with the LVL segment on the bar (the default is off) in the given look."""
    b = full(ETA_PRE + extra, **kw)
    b.login()
    b.run('__etaSeg = __segment("LVL")')
    if look:
        b.run(f'__FS.Config.Set("databar.eta.look", "{look}")')
    if on:
        api(b, 'SetEnabled("eta", true)')
    return b


def eta_flashing(b: Bar) -> bool:
    return bool(b.rt.eval("function() local s = __etaStrip(); return s.scripts ~= nil and s.scripts.OnUpdate ~= nil end")())


def eta_kill(b: Bar, xp: int, advance: float = 0, name: str = "Boar", update: bool = True, settle: bool = True) -> None:
    """One kill: time moves on, the XP rises, the game's message comes, then the XP update that follows it. A flash the kill
    starts is run out (a second of frames) unless `settle` is off."""
    b.run(f"__now = __now + {advance}; __xp = __xp + {xp}")
    b.run(f'__event("CHAT_MSG_COMBAT_XP_GAIN", "{name} dies, you gain {xp} experience.")')
    if update:
        b.run('__event("PLAYER_XP_UPDATE", "player")')
    if settle and eta_flashing(b):
        b.run("local s = __etaStrip(); s.scripts.OnUpdate(s, 1)")


def eta_view(b: Bar) -> dict:
    return plain_lua(b.rt.eval("__etaView()"))


def eta_shown_skulls(b: Bar) -> list[int]:
    return [i + 1 for i, k in enumerate(eta_view(b)["skulls"]) if k["shown"]]


def eta_samples(b: Bar) -> list[float]:
    return [k["xp"] for k in plain_lua(b.rt.eval("__FS.DataBarEta.kills"))] if b.rt.eval("#__FS.DataBarEta.kills") else []


def near(rgb, want, tol: float = 0.001) -> bool:
    return rgb is not None and all(abs(a - b) <= tol for a, b in zip(rgb, want))


def eta_value(b: Bar) -> tuple[str, list]:
    f = eta_view(b)["fonts"][1]
    return f["text"], f["tc"]


def test_eta_segment_listing() -> None:
    print("\n== LVL: listed after REST, off by default, built only where the client reports XP, always listening")
    b = Bar()                                   # the base mock has no UnitXP
    b.login()
    rows = {r["key"]: r for r in model(b)}
    check([r["key"] for r in model(b)].index("eta") == [r["key"] for r in model(b)].index("rested") + 1,
          "LVL sits right after REST in the default order")
    check(rows["eta"]["label"] == "LVL" and rows["eta"]["on"] is False and rows["eta"]["available"] is False
          and rows["eta"]["lock"] == rows["eta"]["reason"] == "This client does not report XP.",
          "without UnitXP LVL is a disabled row, off, not built, and the lock says why", str(rows["eta"]))
    check(api(b, 'SetEnabled("eta", true)')[0] is False and stored(b, "databar.seg.eta") is None,
          "switching it on there is refused and stores nothing")
    b = eta_bar(on=False)
    rows = {r["key"]: r for r in model(b)}
    check(rows["eta"]["available"] is True and rows["eta"]["on"] is False and rows["eta"]["label"] == "LVL",
          "with UnitXP and UnitXPMax LVL is available and starts off", str(rows["eta"]))
    check(placed(b) == DEFAULT_SHOWN, "off, it is not on the default bar", str(placed(b)))
    api(b, 'SetEnabled("eta", true)')
    check(placed(b) == ["fps", "latency", "rested", "eta", "durability", "bags", "time", "gold"],
          "switched on it takes its place after REST", str(placed(b)))
    registered = {str(e) for e in b.rt.eval("function() local out = {} for _, f in ipairs(__frames) do if f.events then "
                  "for e in pairs(f.events) do out[#out + 1] = e end end end return out end")().values()}
    check({"CHAT_MSG_COMBAT_XP_GAIN", "PLAYER_XP_UPDATE", "PLAYER_LEVEL_UP"} <= registered,
          "the three XP events are registered", str(sorted(registered)))
    check(b.rt.eval('__cfg.defaults["databar.eta.look"]') == "tally", "the look defaults to tally")
    tip = rows["eta"]["tip"]
    check(tip == TIPS["eta"] and not any(w in tip.lower() for w in ("bot", "automat", "macro", "farm")),
          "the segment's tip is the row text and stays neutral", tip)
    b = Bar(config=False, pre=FULL_PRE + ETA_PRE)
    b.login()
    check("eta" in [k["key"] for k in b.children() if k["key"]], "without FS.Config the segment still builds")


def test_eta_dashes_before_any_kill() -> None:
    print("\n== LVL: '--' before any kill (tally: no skulls; counter: '--' and an empty strip)")
    b = eta_bar()
    text, color = eta_value(b)
    view = eta_view(b)
    check(text == "--" and color[3] < 1, "tally: the value is a dim '--'", f"{text} {color}")
    check(eta_shown_skulls(b) == [] and view["fonts"][2]["shown"] is False, "tally: no skull and no fold count")
    seg = b.seg("eta")
    check(seg["labelShown"] is True and seg["label"] == "LVL", "tally keeps the title")
    check(view["strip"]["rel"] == "font:LVL" and view["strip"]["x"] == 6, "the skull row starts LABEL_GAP right of the title",
          str(view["strip"]))
    check(view["fonts"][1]["rel"] == "Frame" and view["fonts"][1]["x"] == 0, "with no skull the time sits at the row's start",
          str(view["fonts"][1]))
    b.run('__FS.Config.Set("databar.eta.look", "counter")')
    view = eta_view(b)
    count, kills, value = view["fonts"][4], view["fonts"][3], view["fonts"][1]
    check(count["text"] == "--" and count["shown"] and kills["shown"] and kills["text"] == "KILLS" and value["shown"] is False,
          "counter: '--', KILLS, no time", str((count, kills, value)))
    check(len(view["cells"]) == 20 and all(c["shown"] and near(c["ct"], UNLIT) for c in view["cells"]),
          "counter: all twenty cells show unlit", str(view["cells"][:2]))
    check(eta_shown_skulls(b) == [], "counter: no skulls")


def test_eta_kill_messages_and_quest_xp() -> None:
    print("\n== LVL: a kill message adds a sample, quest XP does not")
    b = eta_bar()
    eta_kill(b, 50, 5)
    check(eta_samples(b) == [50], "the kill's XP is one sample", str(eta_samples(b)))
    b.run('__xp = __xp + 300; __event("CHAT_MSG_COMBAT_XP_GAIN", "You gain 300 experience."); __event("PLAYER_XP_UPDATE", "player")')
    check(eta_samples(b) == [50], "a quest style message (no 'dies') is not a kill", str(eta_samples(b)))
    b.run('__xp = __xp + 70; __event("CHAT_MSG_COMBAT_XP_GAIN", "Boar dies, you gain 62 experience. (+8 exp Rested bonus)")')
    check(eta_samples(b) == [50, 62], "the rested bonus text after a kill is ignored, the kill's own XP counts", str(eta_samples(b)))
    b.run('__event("PLAYER_XP_UPDATE", "player")')
    check(eta_samples(b) == [50, 62], "the XP update after a readable message adds nothing (one kill, one sample)")
    b.run('__event("PLAYER_XP_UPDATE", "target")')
    check(eta_samples(b) == [50, 62], "another unit's XP update is not ours")
    b.run('__event("PLAYER_LEVEL_UP", 2)')
    check(eta_samples(b) == [50, 62], "a level up keeps the samples")
    b = eta_bar()
    b.run('__event("CHAT_MSG_COMBAT_XP_GAIN", 12)')
    check(eta_samples(b) == [] and b.rt.eval("__FS.DataBarEta.sync.armedAt") is not None,
          "a message that is not a string is not read as a kill (it waits for the XP change)")
    # the event reaches a kill even with the segment off the bar, and shows once it is on
    b = eta_bar(on=False)
    eta_kill(b, 100, 2)
    check(eta_samples(b) == [100], "a kill is recorded while LVL is off the bar")
    api(b, 'SetEnabled("eta", true)')
    check(eta_shown_skulls(b) == list(range(1, 10)) and eta_value(b)[0] == "9m",
          "switched on, it shows that kill at once (900 left over 100 is nine kills, 9 minutes)", f"{eta_shown_skulls(b)} {eta_value(b)}")


def test_eta_pattern() -> None:
    print("\n== LVL: the kill pattern is built from the client's own wording")
    b = eta_bar()
    got = b.rt.eval('function() local p, n = __FS.DataBarEta.BuildPattern("%s dies, you gain %d experience."); return { p, n } end')()
    check(got[1] == r"^(.-) dies, you gain (%d+) experience%." and got[2] == 2, "%s and %d become captures, the dot is escaped", str(list(got.values())))
    got = b.rt.eval('function() local p, n = __FS.DataBarEta.BuildPattern("(%2$d) XP [%1$s] 100%% +"); return { p, n } end')()
    check(got[1] == r"^%((%d+)%) XP %[(.-)%] 100%% %+" and got[2] == 1, "numbered forms and magic characters are handled", str(list(got.values())))
    check(b.rt.eval('__FS.DataBarEta.BuildPattern("no number here")') is None and b.rt.eval("__FS.DataBarEta.BuildPattern(nil)") is None,
          "a wording with no number gives no pattern")
    b = eta_bar("COMBATLOG_XPGAIN_FIRSTPERSON = nil")
    eta_kill(b, 40, 1, update=False)
    check(eta_samples(b) == [], "no wording on this client: the message is not read as a kill")
    b = eta_bar('COMBATLOG_XPGAIN_FIRSTPERSON = "%s dies, you gain %d experience. (Mr. Boar)"')
    b.run('__event("CHAT_MSG_COMBAT_XP_GAIN", "Mr. Smith dies, you gain 7 experience. (Mr. Boar)")')
    check(eta_samples(b) == [7], "a name with a dot still reads", str(eta_samples(b)))


def test_eta_kills_left_from_the_last_three() -> None:
    print("\n== LVL: kills left is the XP to level over the average of the last three kills")
    b = eta_bar()
    eta_kill(b, 30, 10)
    eta_kill(b, 60, 10)
    check(eta_value(b)[0] != "--" and eta_view(b)["fonts"][2]["text"] == "x21",
          "two kills: their average (45) over 910 left is 21 kills, so the tally is folded", str(eta_view(b)["fonts"][2]))
    eta_kill(b, 90, 10)
    # remaining 820, last three 30, 60, 90 -> avg 60 -> ceil(13.67) = 14
    check(eta_shown_skulls(b) == list(range(1, 15)), "three kills: average of all three, 14 skulls", str(eta_shown_skulls(b)))
    eta_kill(b, 120, 10)
    # remaining 700, last three 60, 90, 120 -> avg 90 -> ceil(7.78) = 8
    check(eta_shown_skulls(b) == list(range(1, 9)), "a fourth kill: the first one drops out of the average, 8 skulls",
          str(eta_shown_skulls(b)))
    check(eta_samples(b) == [30, 60, 90, 120], "all four samples stay for the pace")


def test_eta_tally_row_and_fold() -> None:
    print("\n== LVL tally: one skull per kill left, folded to one skull and a count over twenty")
    b = eta_bar()
    eta_kill(b, 50, 30)                      # 950 left over 50 = 19
    check(eta_shown_skulls(b) == list(range(1, 20)), "19 left: 19 skulls", str(eta_shown_skulls(b)))
    skulls = eta_view(b)["skulls"]
    first, third = skulls[0], skulls[2]
    check(first["w"] == 7 and first["h"] == 7 and first["x"] == 0 and first["y"] == 0 and first["point"] == "TOPLEFT"
          and first["rel"] == "Frame", "the skull is 7 by 7, hung from the row's top left", str(first))
    check(third["x"] == 18, "skulls are 9 apart", str(third))
    check(near(first["texcoord"], (0, 7 / 8, 0, 7 / 8)) and first["snap"] is True
          and str(first["texture"]).endswith("Media\\Textures\\eta_skull.tga"),
          "the 7 by 7 art is cropped from its 8 texel canvas, pixel snapped", str(first))
    value = eta_view(b)["fonts"][1]
    check(value["x"] == 19 * 9 + 4 and value["point"] == "LEFT" and value["rel"] == "Frame",
          "the time follows the last skull by the title gap", str(value))
    check(all(near(k["vc"][:3], CYAN) and k["vc"][3] == 1 for k in skulls[:19]), "skulls are cyan",
          str([k["vc"] for k in skulls[:2]]))
    check(eta_value(b)[0] == "19m" and near(eta_value(b)[1][:3], WHITE), "the time reads in white", str(eta_value(b)))
    # 20 is still a row, 21 folds
    b = eta_bar()
    eta_kill(b, 50, 30)
    b.run("__xp = 0")                        # 1000 left over 50 = 20
    b.run('__event("PLAYER_XP_UPDATE", "player")')
    tick(b)
    check(eta_shown_skulls(b) == list(range(1, 21)), "20 left: all twenty skulls, still a row", str(eta_shown_skulls(b)))
    b = eta_bar()
    eta_kill(b, 49, 30)                      # 951 left over 49 = 20 ... then 21
    b.run("__xp = 0")                        # 1000 over 49 = 21
    tick(b)
    view = eta_view(b)
    fold, value = view["fonts"][2], view["fonts"][1]
    check(eta_shown_skulls(b) == [1] and fold["shown"] and fold["text"] == "x21" and near(fold["tc"][:3], WHITE),
          "21 left: one skull and 'x21' in white", f"{eta_shown_skulls(b)} {fold}")
    check(fold["x"] == 10 and fold["rel"] == "Frame", "the count sits 3 right of the lone skull", str(fold))
    check(value["rel"] == "font:" + "x21" and value["x"] == 6 and near(value["tc"][:3], MUTED),
          "the time follows the count in the muted colour", str(value))
    b.run("__xp = 100")                      # 900 over 49 = 19: the row returns
    tick(b)
    check(eta_shown_skulls(b) == list(range(1, 19 + 1)) and eta_view(b)["fonts"][2]["shown"] is False
          and near(eta_value(b)[1][:3], WHITE), "back at 19 the row returns, the count goes, the time is white again",
          f"{eta_shown_skulls(b)} {eta_value(b)}")


def test_eta_counter_look() -> None:
    print("\n== LVL counter: count, KILLS and time over a strip of twenty cells, min(kills left, 20) lit")
    b = eta_bar(look="counter")
    eta_kill(b, 100, 60)                     # 900 left over 100 = 9
    view = eta_view(b)
    count, kills, value = view["fonts"][4], view["fonts"][3], view["fonts"][1]
    check(count["text"] == "9" and near(count["tc"][:3], WHITE) and count["size"] == 12, "the count is 9, white, 12 point",
          str(count))
    check(kills["text"] == "KILLS" and kills["shown"] and kills["size"] == 9, "KILLS in 9 point", str(kills))
    check(value["shown"] and value["text"] == "9m" and near(value["tc"][:3], MUTED) and value["size"] == 11,
          "the time follows in the muted colour", str(value))
    check(count["rel"] == "Frame" and count["y"] == 2 and kills["rel"] == "font:9" and kills["x"] == 4
          and value["rel"] == "font:KILLS" and value["x"] == 4, "count, KILLS and time sit in a line, 4 apart, above the strip",
          str((count, kills, value)))
    cells = view["cells"]
    check(len(cells) == 20 and all(c["shown"] for c in cells), "twenty cells")
    check([near(c["ct"], CYAN) for c in cells] == [True] * 9 + [False] * 11 and all(near(c["ct"], UNLIT) for c in cells[9:]),
          "nine lit cyan, eleven unlit", str([c["ct"] for c in cells[8:11]]))
    check(cells[0]["x"] == 8 and cells[1]["x"] == 13 and cells[0]["y"] == -15, "cells are 4 wide, 1 apart, from the left padding",
          str(cells[:2]))
    check(b.seg("eta")["labelShown"] is False and b.seg("eta")["firstPt"]["rel"] == "segment" and b.seg("eta")["firstPt"]["x"] == 8,
          "the counter has no title: the strip starts at the left padding", str(b.seg("eta")))
    check(eta_shown_skulls(b) == [], "no skulls in the counter look")
    # over twenty: every cell lit
    b.run("__xp = 0; __xpMax = 5000")
    tick(b)
    view = eta_view(b)
    check(view["fonts"][4]["text"] == "50" and all(near(c["ct"], CYAN) for c in view["cells"]),
          "50 left: the count says 50 and all twenty cells are lit", str(view["fonts"][4]))
    b.run("__xp = 0; __xpMax = 2000")
    tick(b)
    check(sum(near(c["ct"], CYAN) for c in eta_view(b)["cells"]) == 20 and eta_view(b)["fonts"][4]["text"] == "20",
          "exactly twenty left lights twenty")
    b.run("__xp = 1900; __xpMax = 2000")
    tick(b)
    check(sum(near(c["ct"], CYAN) for c in eta_view(b)["cells"]) == 1 and eta_view(b)["fonts"][4]["text"] == "1",
          "one left lights one cell")


def test_eta_pace_drop_turns_amber() -> None:
    print("\n== LVL: a dropped pace turns the skulls and the time amber")
    b = eta_bar("__xpMax = 100000")
    eta_kill(b, 100, 0)
    skulls = eta_view(b)["skulls"]
    check(eta_shown_skulls(b) == [1] and eta_view(b)["fonts"][2]["shown"], "a long way to go folds to one skull")
    check(near(skulls[0]["vc"][:3], CYAN), "a fresh kill: cyan", str(skulls[0]["vc"]))
    # three minutes without a kill is a drop
    b.run("__now = __now + 179"); tick(b)
    check(near(eta_view(b)["skulls"][0]["vc"][:3], CYAN), "179 seconds without a kill: not yet a drop")
    b.run("__now = __now + 1"); tick(b)
    view = eta_view(b)
    check(near(view["skulls"][0]["vc"][:3], AMBER) and near(view["fonts"][1]["tc"][:3], AMBER),
          "180 seconds without a kill: skulls and time amber", f"{view['skulls'][0]['vc']} {view['fonts'][1]['tc']}")
    check(near(view["fonts"][2]["tc"][:3], WHITE), "the count stays white")

    # the last three minutes against the window's pace, once there are three minutes of samples
    b = eta_bar("__xpMax = 100000")
    for i in range(15):                       # a kill every 20 seconds for 280 seconds
        eta_kill(b, 100, 0 if i == 0 else 20)
    check(near(eta_view(b)["skulls"][0]["vc"][:3], CYAN), "a steady pace of 15 kills in 280 seconds is not a drop")
    eta_kill(b, 100, 170)                     # then one kill after 170 seconds
    view = eta_view(b)
    check(near(view["skulls"][0]["vc"][:3], AMBER), "the last 3 minutes under 60 percent of the window's pace: amber",
          str(view["skulls"][0]["vc"]))
    check(near(view["fonts"][1]["tc"][:3], AMBER), "and so is the time")

    # fewer than three minutes of samples never compares
    b = eta_bar("__xpMax = 100000")
    eta_kill(b, 1000, 0)
    eta_kill(b, 10, 120)
    check(near(eta_view(b)["skulls"][0]["vc"][:3], CYAN), "under 3 minutes of samples: no drop, however slow the last kill")


def test_eta_time_text() -> None:
    print("\n== LVL: the time reads 38m, 1h02, >9h")
    b = eta_bar()
    cases = [(30, "1m"), (60, "1m"), (61, "2m"), (37.2 * 60, "38m"), (59 * 60 + 1, "1h00"), (62 * 60, "1h02"), (9 * 3600, "9h00"),
             (9 * 3600 + 1, ">9h"), (30 * 3600, ">9h")]
    for seconds, want in cases:
        got = b.rt.eval(f"__FS.DataBarEta.FormatTime({seconds})")
        check(got == want, f"{seconds} seconds reads {want}", str(got))
    check(b.rt.eval("__FS.DataBarEta.FormatTime(0 / 0)") is None and b.rt.eval("__FS.DataBarEta.FormatTime(-1)") is None
          and b.rt.eval("__FS.DataBarEta.FormatTime(99)") is None and b.rt.eval("__FS.DataBarEta.FormatTime(nil)") is None,
          "no time for nan, a negative, a secret or nothing")
    # on the bar: 100 XP in 100 seconds is 1 XP a second; 3720 left is 62 minutes
    b = eta_bar("__xpMax = 3820")
    eta_kill(b, 100, 0)
    b.run("__now = __now + 100"); tick(b)
    check(eta_value(b)[0] == "1h02", "62 minutes at one XP a second", str(eta_value(b)))
    b = eta_bar("__xpMax = 100000")
    eta_kill(b, 100, 0)
    b.run("__now = __now + 100"); tick(b)
    check(eta_value(b)[0] == ">9h", "past nine hours", str(eta_value(b)))
    b = eta_bar()
    eta_kill(b, 100, 0)
    b.run("__now = __now + 100"); tick(b)
    check(eta_value(b)[0] == "15m", "900 left at one XP a second is 15 minutes", str(eta_value(b)))
    b = eta_bar()
    eta_kill(b, 100, 0)
    b.run("__now = __now + 10"); tick(b)
    check(eta_value(b)[0] == "9m", "a single early kill is not read as a flood (the span is at least 60 seconds): 900 left at 100 XP a minute",
          str(eta_value(b)))


def test_eta_max_level_and_disabled_xp() -> None:
    print("\n== LVL: MAX at the top level, '--' with XP gain turned off")
    b = eta_bar("__xpMax = 0")
    check(eta_value(b)[0] == "MAX" and eta_shown_skulls(b) == [], "no XP to the next level reads MAX (tally)", str(eta_value(b)))
    b.run('__FS.Config.Set("databar.eta.look", "counter")')
    view = eta_view(b)
    check(view["fonts"][4]["text"] == "MAX" and view["fonts"][3]["shown"] is False and view["fonts"][1]["shown"] is False
          and not any(c["shown"] for c in view["cells"]), "counter: MAX alone", str(view["fonts"][3:]))
    b = eta_bar("IsPlayerAtEffectiveMaxLevel = function() return true end")
    check(eta_value(b)[0] == "MAX", "the client's own max level answer reads MAX")
    b = eta_bar("GetMaxPlayerLevel = function() return 60 end; UnitLevel = function() return 60 end")
    check(eta_value(b)[0] == "MAX", "the player's level at the max level reads MAX")
    b = eta_bar("GetMaxPlayerLevel = function() return 60 end; UnitLevel = function() return 59 end")
    check(eta_value(b)[0] == "--", "below the max level it does not")
    b = eta_bar("IsXPUserDisabled = function() return true end")
    eta_kill(b, 50, 1)
    check(eta_value(b)[0] == "--" and eta_shown_skulls(b) == [], "XP gain turned off reads '--'", str(eta_value(b)))
    b = eta_bar("IsXPUserDisabled = function() return false end")
    eta_kill(b, 50, 1)
    check(eta_value(b)[0] != "--", "XP gain on reads the estimate")
    b = eta_bar("UnitXPMax = function() return 99 end")
    check(eta_value(b)[0] == "--", "a secret XP maximum reads '--' without error")
    b = eta_bar("UnitXP = function() return 99 end")
    eta_kill(b, 50, 1)
    check(eta_value(b)[0] == "--" and not any("eta" in l for l in b.logs()), "a secret XP reads '--' without error")


def test_eta_unreadable_message_falls_back_to_the_xp_change() -> None:
    print("\n== LVL: a secret or unmatched message falls back to the next XP change")
    b = eta_bar()
    b.run('__xp = 80; __event("CHAT_MSG_COMBAT_XP_GAIN", "SECRET"); __event("PLAYER_XP_UPDATE", "player")')
    check(eta_samples(b) == [80], "a secret message then the XP update: one kill of the XP that moved", str(eta_samples(b)))
    check(b.rt.eval("__matched") is False, "the secret message is never matched or searched")
    b.run('__now = __now + 10; __xp = __xp + 40; __event("PLAYER_XP_UPDATE", "player"); __event("CHAT_MSG_COMBAT_XP_GAIN", "SECRET")')
    check(eta_samples(b) == [80, 40], "the XP update first, then the secret message: the same kill", str(eta_samples(b)))
    b.run('__now = __now + 10; __xp = __xp + 5; __event("PLAYER_XP_UPDATE", "player")')
    check(eta_samples(b) == [80, 40], "an XP change with no message beside it is not a kill (quest XP, exploring)")
    b.run('__now = __now + 60; __event("CHAT_MSG_COMBAT_XP_GAIN", "SECRET"); __now = __now + 5; __xp = __xp + 7; '
          '__event("PLAYER_XP_UPDATE", "player")')
    check(eta_samples(b) == [80, 40], "an update later than the claim window does not join a message")
    check(eta_value(b)[0] != "--", "and the bar still reads")
    # no wording: same path
    b = eta_bar("COMBATLOG_XPGAIN_FIRSTPERSON = nil")
    b.run('__xp = 25; __event("CHAT_MSG_COMBAT_XP_GAIN", "Boar dies, you gain 25 experience."); __event("PLAYER_XP_UPDATE", "player")')
    check(eta_samples(b) == [25], "no wording to match against: the XP change is the kill", str(eta_samples(b)))
    # a level up wraps: 900 of 1000, a kill of 150 rolls over to 50 of 1200
    b = eta_bar("__xp = 900")
    b.run('__event("PLAYER_ENTERING_WORLD")')
    b.run('__event("CHAT_MSG_COMBAT_XP_GAIN", "SECRET"); __xp = 50; __xpMax = 1200; __event("PLAYER_LEVEL_UP", 2); '
          '__event("PLAYER_XP_UPDATE", "player")')
    check(eta_samples(b) == [150], "a level up adds the old level's spent XP back: 50 + 100 = 150", str(eta_samples(b)))
    eta_kill(b, 30, 5)
    check(eta_samples(b) == [150, 30], "the samples survive the level up")
    check(eta_view(b)["skulls"] and eta_shown_skulls(b), "and the tally reads on the new level")


def test_eta_samples_stay_bounded() -> None:
    print("\n== LVL: the samples are a bounded ring")
    b = eta_bar("__xpMax = 10000000")
    b.run("for i = 1, 400 do __FS.DataBarEta.AddKill(10, 1000 + i * 0.01) end")
    check(b.rt.eval("#__FS.DataBarEta.kills") == 300, "400 kills in a window leave the newest 300",
          str(b.rt.eval("#__FS.DataBarEta.kills")))
    b.run("__FS.DataBarEta.AddKill(10, 5000)")
    check(b.rt.eval("#__FS.DataBarEta.kills") == 3, "kills older than the window go, the latest three stay whatever their age",
          str(b.rt.eval("#__FS.DataBarEta.kills")))


def test_eta_look_switches_live() -> None:
    print("\n== LVL: the look setting changes the bar at once")
    b = eta_bar()
    eta_kill(b, 100, 30)
    check(len(eta_shown_skulls(b)) == 9 and b.seg("eta")["labelShown"], "tally: nine skulls and the title")
    b.run('__FS.Config.Set("databar.eta.look", "counter")')
    view = eta_view(b)
    check(eta_shown_skulls(b) == [] and b.seg("eta")["labelShown"] is False and view["fonts"][4]["text"] == "9"
          and view["fonts"][4]["shown"], "counter: no skulls, no title, the count shows", str(view["fonts"][4]))
    b.run('__FS.Config.Set("databar.eta.look", "tally")')
    check(len(eta_shown_skulls(b)) == 9 and b.seg("eta")["labelShown"] and eta_view(b)["fonts"][4]["shown"] is False
          and not any(c["shown"] for c in eta_view(b)["cells"]) and eta_view(b)["fonts"][1]["shown"],
          "tally again: the skulls and the title are back, the counter's parts are gone")
    check(eta_view(b)["fonts"][1]["x"] == 9 * 9 + 4 and eta_view(b)["fonts"][1]["rel"] == "Frame",
          "and the time is seated after the skulls again", str(eta_view(b)["fonts"][1]))
    b.run("__cfg.settings['databar.eta.look'] = 'sideways'")
    tick(b)
    check(b.rt.eval("__FS.DataBarEta.Look()") == "tally" and len(eta_shown_skulls(b)) == 9, "an unknown saved look reads as tally")
    check(b.rt.eval("__cfg.defaults['databar.eta.look']") == "tally", "the default is tally")


def test_eta_flash_on_a_kill() -> None:
    print("\n== LVL tally: a kill flashes the front skull white then pink, then the row loses one")
    b = eta_bar()
    eta_kill(b, 200, 30)                      # 800 left over 200 = 4
    check(eta_shown_skulls(b) == [1, 2, 3, 4], "four skulls")
    strip = "__etaStrip()"
    check(not eta_flashing(b), "no flash running")
    eta_kill(b, 200, 5, settle=False)         # 600 left over 200 = 3
    check(eta_flashing(b), "a kill starts the flash")
    view = eta_view(b)
    check(eta_shown_skulls(b) == [1, 2, 3, 4] and near(view["skulls"][0]["vc"][:3], WHITE) and view["skulls"][0]["vc"][3] == 1,
          "the row is held at four, the front skull white", f"{eta_shown_skulls(b)} {view['skulls'][0]['vc']}")
    check(near(view["skulls"][1]["vc"][:3], CYAN), "the other skulls keep their colour")
    b.run(f"{strip}.scripts.OnUpdate({strip}, 0.05)")
    check(near(eta_view(b)["skulls"][0]["vc"][:3], WHITE), "still white before 0.12 seconds")
    b.run(f"{strip}.scripts.OnUpdate({strip}, 0.10)")           # 0.15 in
    vc = eta_view(b)["skulls"][0]["vc"]
    check(near(vc[:3], PINK) and 0.8 < vc[3] < 1, "then pink, starting to fade", str(vc))
    b.run(f"{strip}.scripts.OnUpdate({strip}, 0.15)")           # 0.30 in
    vc = eta_view(b)["skulls"][0]["vc"]
    check(near(vc[:3], PINK) and 0.2 < vc[3] < 0.6, "fading", str(vc))
    check(eta_shown_skulls(b) == [1, 2, 3, 4], "the row still holds four")
    b.run(f"{strip}.scripts.OnUpdate({strip}, 0.15)")           # 0.45 in: over
    check(eta_shown_skulls(b) == [1, 2, 3], "after 0.4 seconds the row has one fewer", str(eta_shown_skulls(b)))
    check(near(eta_view(b)["skulls"][0]["vc"][:3], CYAN) and eta_view(b)["skulls"][0]["vc"][3] == 1,
          "the front skull is cyan again")
    check(not eta_flashing(b), "and the flash stops ticking")
    check(eta_view(b)["fonts"][1]["x"] == 3 * 9 + 4, "the time moved up with the row", str(eta_view(b)["fonts"][1]))
    # a kill while folded flashes nothing; so does one with the segment off the bar or in the counter look
    b = eta_bar("__xpMax = 100000")
    eta_kill(b, 100, 1)
    eta_kill(b, 100, 1)
    check(not eta_flashing(b), "a folded tally has no skull row to flash")
    b = eta_bar(look="counter")
    eta_kill(b, 100, 1)
    eta_kill(b, 100, 1)
    check(not eta_flashing(b), "the counter look does not flash")
    b = eta_bar(on=False)
    eta_kill(b, 100, 1)
    eta_kill(b, 100, 1)
    check(eta_samples(b) == [100, 100], "off the bar the kills still count")
    api(b, 'SetEnabled("eta", true)')
    check(not eta_flashing(b) and eta_shown_skulls(b) == list(range(1, 9)), "and switching on starts with no flash")
    # a second kill during a flash starts it over and the row still lands on the right count
    b = eta_bar()
    eta_kill(b, 200, 30)
    eta_kill(b, 200, 1, settle=False)
    b.run(f"{strip}.scripts.OnUpdate({strip}, 0.3)")
    eta_kill(b, 200, 1, settle=False)
    check(near(eta_view(b)["skulls"][0]["vc"][:3], WHITE) and eta_shown_skulls(b) == [1, 2, 3, 4], "a second kill restarts the flash on the held row",
          f"{eta_shown_skulls(b)}")
    b.run(f"{strip}.scripts.OnUpdate({strip}, 0.5)")
    check(eta_shown_skulls(b) == [1, 2], "the row ends at what is left (1000 - 600 = 400 over 200 = 2)", str(eta_shown_skulls(b)))


def test_eta_tooltip() -> None:
    print("\n== LVL tooltip: kills left, XP per kill, XP per hour, time to level and the look")
    b = eta_bar()
    hover(b, "LVL")
    got = lines(b)
    check(got[0] == ("Level", None) and ("Look", "Kill tally") in got and len(got) == 3 and got[1][0].startswith("No kills"),
          "before a kill: a plain line and the look", str(got))
    b.run('local f = __segment("LVL"); f.scripts.OnLeave(f)')
    eta_kill(b, 100, 0)
    b.run("__now = __now + 100")
    hover(b, "LVL")
    got = dict(lines(b))
    check(list(got)[:5] == ["Level", "Kills left", "XP per kill (last 3)", "XP per hour", "Time to level"],
          "header then the four figures", str(list(got)))
    check(got["Kills left"] == "9" and got["XP per kill (last 3)"] == "100" and got["XP per hour"] == "3600"
          and got["Time to level"] == "15m" and got["Look"] == "Kill tally", "the figures", str(got))
    clears = b.rt.eval("GameTooltip.clears")
    tick(b)
    check(b.rt.eval("GameTooltip.clears") == clears, "a tick with nothing changed rewrites nothing")
    eta_kill(b, 100, 0)
    tick(b)
    check(dict(lines(b))["Kills left"] == "8", "a kill while hovering rewrites it", str(lines(b)))
    b.run('__FS.Config.Set("databar.eta.look", "counter")')
    tick(b)
    check(dict(lines(b))["Look"] == "Kill counter", "and so does a change of look", str(lines(b)))
    b.run("__now = __now + 400"); tick(b)
    texts = " ".join(f"{l} {r or ''}" for l, r in lines(b)).lower()
    check(any(c["left"] and "pace" in str(c["left"]) for c in plain_lua(b.rt.eval("GameTooltip.lines"))),
          "a dropped pace gets its line", str(lines(b)))
    check(not any(w in texts for w in ("bot", "automat", "macro", "farm", "grind")), "client text stays neutral", texts)
    b.run('local f = __segment("LVL"); f.scripts.OnLeave(f)')
    check(b.rt.eval("GameTooltip.shown") is False, "leave: the tooltip hides")
    b = eta_bar("__xpMax = 0")
    hover(b, "LVL")
    check(lines(b)[1][0].startswith("You are at the highest level") and ("Look", "Kill tally") in lines(b), "at the top level it says so",
          str(lines(b)))




def guarded(test) -> None:
    """Runs one test; a crash is one failure (with where it stopped), so the rest still run."""
    try:
        test()
    except Exception as err:   # noqa: BLE001 - any error in a test body is a failed check, not a harness crash
        check(False, f"{test.__name__} stopped", f"{type(err).__name__}: {err}")


def main() -> int:
    test_equal_without_bridge()
    test_link_between_bags_and_time()
    test_recess_geometry()
    test_hooks_installed_once()
    test_rescale_and_footprint()
    test_meter_corners()
    test_combat()
    test_bags_gradient_colors_are_reused()
    test_time_tooltip()
    test_time_tooltip_formats()
    test_time_tooltip_refresh()
    test_time_tooltip_unavailable()
    test_durability_tooltip()
    test_durability_shared_data()
    test_gold_tooltip()
    test_settings_defaults()
    test_settings_model()
    test_settings_order_live()
    test_settings_visibility_live()
    test_settings_last_segment_stays()
    test_settings_bad_saves()
    test_settings_titles()
    test_settings_title_clipped()
    test_settings_link_slot()
    test_settings_combat()
    test_settings_failed_segment()
    test_settings_gold_record_off_bar()
    test_rep_segment()
    test_rep_tooltip()
    test_prof_segment_and_tooltip()
    test_prof_icons_geometry()
    test_prof_icons_actions()
    test_prof_icons_combat()
    test_prof_icons_hover()
    test_event_refresh()
    test_click_opens()
    test_click_in_combat()
    test_bags_secure_click()
    for test in (test_eta_segment_listing, test_eta_dashes_before_any_kill, test_eta_kill_messages_and_quest_xp,
                 test_eta_pattern, test_eta_kills_left_from_the_last_three, test_eta_tally_row_and_fold,
                 test_eta_counter_look, test_eta_pace_drop_turns_amber, test_eta_time_text,
                 test_eta_max_level_and_disabled_xp, test_eta_unreadable_message_falls_back_to_the_xp_change,
                 test_eta_samples_stay_bounded, test_eta_look_switches_live, test_eta_flash_on_a_kill, test_eta_tooltip):
        guarded(test)
    print(f"\n{CHECKS} checks, {len(FAILURES)} failed")
    for f in FAILURES:
        print(f"  - {f}")
    return min(len(FAILURES), 255)


if __name__ == "__main__":
    sys.exit(main())
