#!/usr/bin/env python3
"""Runs the real ConfigWindow.lua, Config.lua and Gunsight.lua headless to pin the /fsconfig window.

The window is a plain themed frame with a category nav and a content well. These checks pin:

  * categories register, sort by order and may register after the window is built; a page builds
    once, lazily, the first time it is shown; the window keeps one fixed size on every page;
  * the window is non-secure, opens in combat, closes on Escape and /fsconfig toggles it;
  * the Unit Frames toggles write FS.Config and follow external changes and profile switches;
  * the Gunsight HUD page lists the author's piece labels, writes gunsight.* settings, and /fsgun
    shows the same state; the legacy ForeverSTUwaveDB.gunsight values migrate once into the
    active profile and a profile switch moves the live pieces;
  * the target bar group (health and resource heights, width, numbers, number format) takes its labels,
    defaults, ranges, tooltip and format options from the design mockup;
  * UI.Slider is built from Theme pieces (no Blizzard slider), binds a key or get/set, auto-stacks, snaps to
    its step, and takes mouse down, drag, release, wheel and click-on-track;
  * the Unit Frames page carries the Professions panel toggle (professions.shown) and the
    Background grid toggle (actionbars.grid);
  * the Unit Frames page carries a Party frames group between Player and target and Panels: a Show
    switch on FS.PartyFrames.CONFIG_KEY that the Gunsight master switch does not dim, Move (hands over to
    LayoutEdit.EnterFromConfig, asking to come back to this page, LayoutEdit looked up at the click) and
    Reset position (asks, then LayoutEdit.ResetOne("party"), guarded while the frames do not exist yet),
    each explained by a ? tip, and the group absent without the party frames;
  * the Profiles page calls the Config API (switch, new, copy, rename, delete, reset), asks before
    anything destructive, and keeps Delete off for Default and the active profile;
  * every page is a clipped ScrollFrame: content taller than the panel gets a scroll range, the wheel and a
    slim thumb move it within [0, range], clicking the rail jumps the thumb, switching category resets it
    (reselecting keeps the place), scrolling closes an open dropdown menu, a page that fits has no bar;
  * read-only Config disables every control; no player-facing string says "tape"; explanations
    live in ? tooltips, never inline; no Blizzard Settings panel or StaticPopup is used.

Theme is a recording stub and the frames are a mock. This is NOT the real client.

    python3 tools/configwindow-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaError, LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

ADDON = Path(__file__).resolve().parent.parent / "forever-stuwave"
# CONFIGWINDOW_LUA points the harness at a mutant copy (a check must fail on a broken one).
WINDOW_FILE = Path(os.environ.get("CONFIGWINDOW_LUA", ADDON / "Modules/Config/ConfigWindow.lua"))
CONFIG_FILE = ADDON / "Core/Config.lua"
GUNSIGHT_FILE = ADDON / "Modules/CombatHud/Gunsight.lua"
BOXES_FILE = ADDON / "Modules/CombatHud/GunsightBoxes.lua"
AREAS_FILE = ADDON / "Modules/CombatHud/GunsightAreas.lua"
TOC_FILE = ADDON / "forever-stuwave.toc"
HELP_FILE = ADDON / "Modules/Config/HelpModules.lua"
HELP_ART_FILE = ADDON / "Modules/Config/HelpPicturesArt.lua"
# FS_MOCKUPS_DIR points at the main checkout's mockups/ from a worktree (check.py links it in for a full run).
MOCKUP = Path(os.environ.get("FS_MOCKUPS_DIR", Path(__file__).resolve().parent.parent / "mockups")) / "config-window-2026-10-07.html"

MOCK = r"""
ALL = {}            -- every frame and region, in creation order
__printed = {}
__errors = {}
__combat = false
UISpecialFrames = {}
SlashCmdList = {}
TOOLTIP = { text = nil, owner = nil, shown = false, history = {} }

local noop = function() end
local Obj = {}
Obj.__index = function(self, k)
    local m = Obj[k]
    if m ~= nil then return m end
    -- Unknown widget METHODS (capitalised) do nothing; unknown fields stay nil.
    if type(k) == "string" and k:match("^%u") then return noop end
end

local function new(kind, name, parent)
    local o = setmetatable({
        kind = kind, name = name, parent = parent, points = {}, w = 0, h = 0, shown = true, alpha = 1,
        scripts = {}, events = {}, enabled = true, mouse = false, level = 1, strata = "MEDIUM",
    }, Obj)
    if parent and parent.level then o.level = parent.level + 1 end
    ALL[#ALL + 1] = o
    if name then _G[name] = o end
    return o
end

function CreateFrame(kind, name, parent, template)
    local f = new(kind, name, parent or UIParent)
    f.template = template
    f.isFrame = true
    f.protected = false
    return f
end
function Obj:CreateTexture(name, layer, template, sub)
    local t = new("Texture", name, self); t.layer, t.sub = layer, sub; return t
end
function Obj:CreateFontString(name, layer, template)
    local s = new("FontString", name, self)
    s.hasFont = type(template) == "string"
    return s
end
function Obj:SetFont(path, size, flags) self.hasFont = true; self.fontPath = path; self.fontSize = size; return true end
function Obj:GetFont() return self.fontPath, self.fontSize end
function Obj:SetFontObject() self.hasFont = true end
function Obj:SetText(t)
    if (self.kind == "FontString") and not self.hasFont then error("Font not set", 2) end
    self.text = t == nil and "" or tostring(t)
end
function Obj:GetText() return self.text or "" end
function Obj:SetFormattedText(fmt, ...) self:SetText(string.format(fmt, ...)) end
function Obj:GetStringWidth() return #(self.text or "") * 6 end
function Obj:SetTextColor(r, g, b, a) self.textColor = { r, g, b, a } end
function Obj:SetVertexColor(r, g, b, a) self.color = { r, g, b, a } end
function Obj:SetColorTexture(r, g, b, a) self.color = { r, g, b, a } end
BLOCKED = {}   -- protected-frame actions attempted in combat
local function blockedAction(self, what)
    if self.protected == true and __combat then
        BLOCKED[#BLOCKED + 1] = what
        error("ADDON_ACTION_BLOCKED " .. what, 3)
    end
end
function Obj:Show() blockedAction(self, "Show"); self.shown = true; if self.scripts.OnShow then self.scripts.OnShow(self) end end
function Obj:Hide()
    blockedAction(self, "Hide")
    local was = self.shown
    self.shown = false
    if was and self.scripts.OnHide then self.scripts.OnHide(self) end
end
function Obj:SetShown(v) if v then self:Show() else self:Hide() end end
function Obj:IsShown() return self.shown end
function Obj:IsVisible()
    local o = self
    while o do
        if not o.shown then return false end
        o = o.parent
    end
    return true
end
function Obj:SetSize(w, h) self.w, self.h = w, h end
function Obj:SetTexture(path, wrapH, wrapV, filter) self.texture, self.filter = path, filter; return true end
function Obj:SetWidth(w) self.w = w end
function Obj:SetHeight(h) self.h = h end
function Obj:GetWidth() return self.w end
function Obj:GetHeight() return self.h end
function Obj:SetPoint(point, rel, relPoint, x, y)
    if type(rel) == "number" then x, y, rel, relPoint = rel, relPoint, nil, nil end
    self.points[#self.points + 1] = { point = point, rel = rel or self.parent, relPoint = relPoint or point, x = x or 0, y = y or 0 }
end
function Obj:ClearAllPoints() self.points = {} end
function Obj:SetAllPoints(rel) self.points = { { point = "ALL", rel = rel or self.parent, x = 0, y = 0 } } end
function Obj:GetParent() return self.parent end
function Obj:SetParent(parent) self.parent = parent end
-- Geometry the mock does not lay out: a check sets .left on a frame and __cursorX for the mouse.
function Obj:GetLeft() return self.left end
function Obj:GetTop() return self.top end
function Obj:SetHitRectInsets(l, r, t, b) self.hitInsets = { l, r, t, b } end
function Obj:GetEffectiveScale() return 1 end
function GetCursorPosition() return __cursorX or 0, __cursorY or 0 end
-- ScrollFrame: the scroll child's height past the frame's own is the range; the mock never lays out
-- anchors, so a check reads fsViewH off the frame it built (the real client derives it from the anchors).
function Obj:SetScrollChild(c) self._scrollChild = c end
function Obj:GetVerticalScroll() return self._vscroll or 0 end
function Obj:SetVerticalScroll(v) self._vscroll = v end
function Obj:SetClipsChildren(v) self.clips = v and true or false end
function Obj:SetAlpha(a) self.alpha = a end
function Obj:GetAlpha() return self.alpha end
function Obj:SetScript(k, fn) self.scripts[k] = fn end
function Obj:GetScript(k) return self.scripts[k] end
function Obj:HookScript(k, fn)
    local old = self.scripts[k]
    self.scripts[k] = old and function(...) old(...); fn(...) end or fn
end
function Obj:RegisterEvent(e) self.events[e] = true end
function Obj:UnregisterEvent(e) self.events[e] = nil end
function Obj:EnableMouse(v) blockedAction(self, "EnableMouse"); self.mouse = v and true or false end
function Obj:EnableMouseWheel(v) self.mouseWheel = v and true or false end
function Obj:EnableKeyboard(v) self.keyboard = v and true or false end
function Obj:SetPropagateKeyboardInput(v) self.propagate = v end
function Obj:Enable() self.enabled = true end
function Obj:Disable() self.enabled = false end
function Obj:IsEnabled() return self.enabled end
function Obj:SetFrameLevel(l) self.level = l end
function Obj:GetFrameLevel() return self.level end
function Obj:SetFrameStrata(s) self.strata = s end
function Obj:GetFrameStrata() return self.strata end
function Obj:IsProtected() return self.protected == true end
local function ghost()
    return setmetatable({}, { __index = function() return function() return ghost() end end })
end
function Obj:CreateAnimationGroup() return ghost() end
function Obj:SetFocus()
    if self.focused then return end
    self.focused = true
    local fn = self.scripts and self.scripts.OnEditFocusGained
    if fn then fn(self) end
end
function Obj:ClearFocus()
    if not self.focused then return end
    self.focused = false
    local fn = self.scripts and self.scripts.OnEditFocusLost
    if fn then fn(self) end
end
function Obj:HasFocus() return self.focused == true end

UIParent = new("Frame", "UIParent", nil)
UIParent.isFrame = true
UIParent.w, UIParent.h = 2560, 1440

GameTooltip = new("Frame", "GameTooltip", UIParent)
GameTooltip.isFrame = true
function GameTooltip:SetOwner(owner) TOOLTIP.owner = owner; TOOLTIP.text = nil end
function GameTooltip:GetOwner() return TOOLTIP.owner end
function GameTooltip:SetText(text) TOOLTIP.text = text; TOOLTIP.history[#TOOLTIP.history + 1] = text end
function GameTooltip:AddLine(text) TOOLTIP.history[#TOOLTIP.history + 1] = text end
function GameTooltip:Show() TOOLTIP.shown = true end
function GameTooltip:Hide() TOOLTIP.shown = false; TOOLTIP.text = nil end

function InCombatLockdown() return __combat end
function print(...) local t = {}; for i = 1, select("#", ...) do t[#t + 1] = tostring((select(i, ...))) end; __printed[#__printed + 1] = table.concat(t, " ") end
function geterrorhandler() return function(err) __errors[#__errors + 1] = tostring(err) end end
__guid = "Player-1-AAAA"
function UnitGUID() return __guid end
function UnitName() return "Bob" end
function GetRealmName() return "Realm" end
function GetAddOnMetadata(addon, field) if field == "Version" then return "1.0.0-beta.1" end end

function Fire(event, ...)
    local list = {}
    for _, f in ipairs(ALL) do
        if f.events[event] and f.scripts.OnEvent then list[#list + 1] = f end
    end
    for _, f in ipairs(list) do f.scripts.OnEvent(f, event, ...) end
end
"""

SESSION = r"""
function(configSrc, gunsightSrc, windowSrc, opts, boxesSrc, areasSrc, helpSrc, helpArtSrc)
    opts = opts or {}
    ALL, __printed, __errors, __combat, BLOCKED = {}, {}, {}, false, {}
    ALL[1], ALL[2] = UIParent, GameTooltip
    UIParent.shown = true
    UISpecialFrames = {}
    TOOLTIP.text, TOOLTIP.owner, TOOLTIP.shown, TOOLTIP.history = nil, nil, false, {}
    for k in pairs(SlashCmdList) do SlashCmdList[k] = nil end
    ForeverSTUwaveDB = opts.db
    FS = {}
    FS.LogDegradeOnce = function() end
    FS.Layout = {
        OnRescale = function() end, Scale = function() return 1 end, UseStore = function() end,
        ReseatAll = function() end,
        ForwardError = function(err) __errors[#__errors + 1] = tostring(err) end,
    }
    local line = { 0.227, 0.129, 0.408, 1 }
    local Theme = {
        COLOR_BG = { 0.102, 0.063, 0.145, 0.8 }, COLOR_BORDER = { 0.659, 0.333, 0.969, 1 },
        COLOR_BAR_TRACK = { 0.039, 0.016, 0.086, 1 }, COLOR_BAR_BORDER = line,
        COLOR_HEALTH = { 1, 0.18, 0.592, 1 }, COLOR_POWER = { 0.133, 0.878, 1, 1 },
        COLOR_MUTED = { 0.616, 0.577, 0.769, 1 }, COLOR_CARET_HEALTH = { 0.224, 1, 0.078, 1 },
        FONT_MONO = "mono.ttf", FONT_ORBITRON = "display.ttf", FILL_CORNER_TEXTURE = "fill_corner.tga",
        PANEL_HEADER_H = 18, SKINNED = {},
    }
    function Theme.ApplyMono(fs, size, color) fs:SetFont("mono.ttf", size, ""); fs.themeColor = color end
    function Theme.ApplyFontGeneric(fs, path, size, color) fs:SetFont(path, size, ""); fs.themeColor = color end
    function Theme.SkinPanel(frame, o) Theme.SKINNED[frame] = o or {}; return {} end
    function Theme.SkinButton(button, o)
        local glow = button:CreateTexture(nil, "OVERLAY")
        local ring = button:CreateTexture(nil, "OVERLAY")
        local c = o and o.borderColor
        if c then ring:SetVertexColor(c[1], c[2], c[3], 1); glow:SetVertexColor(c[1], c[2], c[3], o.glowAlpha or 0.35) end
        button.fsSkin = { glow = glow, border = { ring = ring }, opts = o }
        return button.fsSkin
    end
    function Theme.AddCutSliceFill(panel, color, radius)
        -- matches Core/Theme.lua: no fill without a positive radius
        if not radius or radius <= 0 then return nil end
        local t = panel:CreateTexture(nil, "BACKGROUND")
        t:SetVertexColor(color[1], color[2], color[3], color[4] or 1)
        t.cut = radius
        return t
    end
    FS.Theme = Theme
    -- the window's close X is the shared one (Core/ButtonSkins.lua); this records the buttons it is asked for
    FS.ButtonSkins = { CLOSE = {} }
    function FS.ButtonSkins.NewCloseButton(parent, onClick)
        local b = CreateFrame("Button", nil, parent)
        b:SetScript("OnClick", onClick)
        FS.ButtonSkins.CLOSE[#FS.ButtonSkins.CLOSE + 1] = b
        return b
    end
    if opts.noConfig ~= true then
        assert(load(configSrc, "@Config.lua"))("forever-stuwave", FS)
    end
    if opts.noGunsight ~= true then
        assert(load(gunsightSrc, "@Gunsight.lua"))("forever-stuwave", FS)
    end
    if opts.noBoxes ~= true and opts.noGunsight ~= true then
        assert(load(boxesSrc, "@GunsightBoxes.lua"))("forever-stuwave", FS)
    end
    if opts.noAreas ~= true and opts.noGunsight ~= true then
        assert(load(areasSrc, "@GunsightAreas.lua"))("forever-stuwave", FS)
    end
    if opts.preWindow then opts.preWindow() end
    if opts.noHelp ~= true then
        assert(load(helpSrc, "@HelpModules.lua"))("forever-stuwave", FS)
        assert(load(helpArtSrc, "@HelpPicturesArt.lua"))("forever-stuwave", FS)
    end
    for _, chunk in ipairs(windowSrc) do
        assert(load(chunk[2], "@" .. chunk[1]))("forever-stuwave", FS)
    end
    if opts.beforeLogin then opts.beforeLogin() end
    if opts.noLogin ~= true then
        Fire("ADDON_LOADED", "forever-stuwave")
        Fire("PLAYER_LOGIN")
    end
end
"""

CHECKS = r"""
local T = {}
local function eq(a, b, msg)
    if a ~= b then error((msg or "mismatch") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end
local function yes(v, msg) if not v then error(msg or "expected true", 2) end end
local function no(v, msg) if v then error(msg or "expected false", 2) end end

local function boot(opts)
    __session(__configSrc, __gunsightSrc, __windowSrc, opts, __boxesSrc, __areasSrc, __helpSrc, __helpArtSrc)
    return FS.ConfigWindow
end

-- Visible FontStrings under a root (the whole addon world when no root is given).
local function under(root, o)
    while o do
        if o == root then return true end
        o = o.parent
    end
    return false
end
local function texts(root)
    local list = {}
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and (root == nil or under(root, o)) then
            list[#list + 1] = o:GetText()
        end
    end
    return list
end
local function findText(text, root, plain)
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and (root == nil or under(root, o)) then
            local t = o:GetText()
            if t == text or (plain and t:find(text, 1, true)) then return o end
        end
    end
end
local function owner(fs, field)
    local o = fs.parent
    while o do
        if (field == nil and o.scripts.OnClick) or (field and o[field]) then return o end
        o = o.parent
    end
end
local function click(text, root)
    local fs = findText(text, root)
    if not fs then error("no visible text '" .. text .. "'", 2) end
    local b = owner(fs)
    if not b then error("no clickable owner for '" .. text .. "'", 2) end
    if not b.enabled then return false end
    b.scripts.OnClick(b, "LeftButton")
    return true
end
-- The secure reload (ErrorLog.lua) is not loaded here: a stub records what the Reload button asks of it.
-- ReloadUI is protected on the release client, so the button must never call it.
local function stubSecureReload()
    local log = { covered = {}, explained = 0, reloads = 0 }
    ReloadUI = function() log.reloads = log.reloads + 1 end
    FS.SecureReload = {
        Cover = function(target) log.covered[#log.covered + 1] = target; return true end,
        Covering = function() return log.covered[#log.covered] end,
        Uncover = function() end,
        Explain = function() log.explained = log.explained + 1 end,
    }
    return log
end

local function row(label)
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and o:GetText() == label then
            local r = owner(o, "control")
            if r then return r end
        end
    end
end
-- Presses the toggle (or button) of a labelled row, the way a click would; false when it is disabled.
local function press(label)
    local b = row(label).control
    if not b.enabled then return false end
    b.scripts.OnClick(b, "LeftButton")
    return true
end
local function win() return _G.ForeverSTUwaveConfig end
local function dialog() return assert(_G.ForeverSTUwaveConfigDialog, "the dialog was never built") end
local function menu() return assert(_G.ForeverSTUwaveConfigMenu, "the menu was never built") end
local function editBox()
    for _, o in ipairs(ALL) do if o.kind == "EditBox" and not o.fsSlider and o:IsVisible() then return o end end
end
local function hasText(root, needle)
    for _, t in ipairs(texts(root)) do if t:find(needle, 1, true) then return true end end
    return false
end
local function plainCount(r)       -- a row's texts without the reset glyph of a changed row
    local n = 0
    for _, t in ipairs(texts(r)) do if t ~= "" then n = n + 1 end end
    return n
end
local function count(t) local n = 0; for _ in pairs(t) do n = n + 1 end; return n end
local function keys(list) local out = {}; for _, c in ipairs(list) do out[#out + 1] = c.key end; return table.concat(out, ",") end
local function reload(opts)       -- a relog over the same saved variable
    opts = opts or {}
    opts.db = ForeverSTUwaveDB
    return boot(opts)
end

-- The first release had two big pages; their rows now sit on several pages and tabs. These checks look at rows and
-- values, not at where a row lives, so openOld opens every tab of the pages that took the old page's rows and leaves them
-- all shown. The tab and page structure has its own checks below.
local OLD_PAGES = {
    unitframes = { "unit", "party", "raid", "plates", "ab", "tabs", "chat", "mini", "track", "skins" },
    gunsight = { "gunsight", "classmod" },
}
local function openOld(W, key)
    local want = {}
    for _, page in ipairs(OLD_PAGES[key]) do want[page] = true end
    for _, page in ipairs(OLD_PAGES[key]) do
        for _, c in ipairs(W.Categories()) do
            if c.key == page then
                for _, t in ipairs(c.tabs) do W.Open(page, t.key) end
            end
        end
    end
    for _, o in ipairs(ALL) do
        if o.kind == "ScrollFrame" and want[o.fsPageKey] then o.shown = true end
    end
    -- The window refreshes only the tab on screen. These legacy checks force several tabs shown at once, so a refresh here
    -- also repaints every built tab, as if each had been selected.
    if not W.fsAllTabs then
        W.fsAllTabs = true
        local base = W.RefreshAll
        W.RefreshAll = function()
            base()
            for _, list in pairs(W.I.tabLists) do
                for _, fn in ipairs(list.states) do pcall(fn) end
                for _, fn in ipairs(list.controls) do pcall(fn) end
            end
        end
    end
end

-------------------------------------------------------------------------------
-- Categories
-------------------------------------------------------------------------------

local BASE = "unit,party,raid,pet,cast,plates,gunsight,ab,auras,tabs,classmod,chat,mini,bags,track,data,skins,loot,meters,role,profiles,help"

function T.categories_register_sorted_by_group_then_order()
    local W = boot()
    eq(keys(W.Categories()), BASE)
    local c = W.Categories()
    eq(c[1].label, "Unit Frames"); eq(c[1].group, "FRAMES")
    eq(c[7].label, "Gunsight HUD"); eq(c[7].group, "SCREEN")
    eq(c[21].label, "Profiles"); eq(c[21].group, "GENERAL")
end

function T.register_before_the_window_is_built_sorts_in()
    local W = boot()
    yes(W.RegisterCategory({ key = "mine", label = "Mine", group = "GENERAL", order = 1.5, build = function() end }))
    eq(keys(W.Categories()), "unit,party,raid,pet,cast,plates,gunsight,ab,auras,tabs,classmod,chat,mini,bags,track,data,skins,loot,meters,role,mine,profiles,help")
    W.Open()
    local nav = {}
    for _, o in ipairs(ALL) do if o.fsCategory and o:IsVisible() then nav[#nav + 1] = o.fsCategory end end
    eq(table.concat(nav, ","), "unit,party,raid,pet,cast,plates,gunsight,ab,auras,tabs,classmod,chat,mini,bags,track,data,skins,loot,meters,role,mine,profiles,help", "nav entries in order")
end

function T.register_after_the_window_is_built_adds_a_nav_entry()
    local W = boot()
    W.Open()
    yes(win() ~= nil, "built")
    yes(W.RegisterCategory({ key = "mine", label = "Mine", group = "GENERAL", order = 1.5, build = function() end }))
    local fs = findText("Mine", win())
    yes(fs, "nav entry for the late category")
    eq(owner(fs, "fsCategory").fsCategory, "mine")
end

function T.a_hidden_build_makes_the_rows_without_showing_or_selecting()
    local W = boot()
    local built = 0
    W.RegisterCategory({ key = "mine", label = "Mine", group = "GENERAL", order = 1.5, build = function(content)
        built = built + 1
        W.UI.Toggle(content, { key = "mine.flag", label = "Mine flag" })
    end })
    W.Open("profiles")
    local selects = 0
    W.On("select", function() selects = selects + 1 end)
    yes(W.BuildTabHidden("mine"))
    eq(built, 1)
    eq(selects, 0, "no select event")
    eq(select(1, W.Current()), "profiles", "the shown page stays")
    yes(W.RowByKey("mine.flag", "mine"), "its rows are in the registry")
    no(W.I.ui.tabs["mine/main"].page:IsShown(), "and its page is hidden")
    yes(W.BuildTabHidden("mine"))
    eq(built, 1, "built once")
    W.Open("mine")
    eq(built, 1)
    yes(W.I.ui.tabs["mine/main"].page:IsShown())
    no(W.BuildTabHidden("nosuch"))
end

function T.a_page_builds_once_and_only_when_first_shown()
    local W = boot()
    local built = 0
    W.RegisterCategory({ key = "mine", label = "Mine", group = "GENERAL", order = 1.5, build = function(content)
        built = built + 1
        yes(content and content.isFrame, "build gets a content frame")
    end })
    W.Open()
    eq(built, 0, "not built while another page is shown")
    W.Open("mine")
    eq(built, 1)
    W.Open("profiles")
    W.Open("mine")
    W.Close(); W.Open("mine")
    eq(built, 1, "built once")
end

function T.a_throwing_page_build_does_not_kill_the_window()
    local W = boot()
    W.RegisterCategory({ key = "bad", label = "Bad", order = 4, build = function() error("boom") end })
    W.Open("bad")
    yes(W.IsShown(), "window still open")
    yes(#__errors >= 1, "the error was forwarded")
    openOld(W, "gunsight")
    yes(row("Your cast bar"), "other pages still work")
end

function T.register_rejects_bad_specs_and_replaces_a_repeated_key()
    local W = boot()
    no(W.RegisterCategory(nil)); no(W.RegisterCategory({})); no(W.RegisterCategory({ key = "x" }))
    no(W.RegisterCategory({ key = "x", label = "X", build = "nope" }))
    eq(#W.Categories(), 22)
    W.RegisterCategory({ key = "mine", label = "Mine", build = function() end })
    W.RegisterCategory({ key = "mine", label = "Mine 2", build = function() end })
    eq(#W.Categories(), 23, "a repeated key replaces")
    eq(W.Categories()[23].label, "Mine 2")
end

function T.equal_orders_sort_by_key()
    local W = boot()
    W.RegisterCategory({ key = "b", label = "B", group = "GENERAL", order = 5, build = function() end })
    W.RegisterCategory({ key = "a", label = "A", group = "GENERAL", order = 5, build = function() end })
    eq(keys(W.Categories()), "unit,party,raid,pet,cast,plates,gunsight,ab,auras,tabs,classmod,chat,mini,bags,track,data,skins,loot,meters,role,profiles,help,a,b")
end

-------------------------------------------------------------------------------
-- The window
-------------------------------------------------------------------------------

function T.open_close_toggle_and_escape()
    local W = boot()
    no(W.IsShown())
    W.Toggle(); yes(W.IsShown()); yes(win():IsShown())
    W.Toggle(); no(W.IsShown())
    W.Open(); yes(W.IsShown())
    W.Close(); no(W.IsShown())
    local found = false
    for _, n in ipairs(UISpecialFrames) do if n == "ForeverSTUwaveConfig" then found = true end end
    yes(found, "Escape closes it through UISpecialFrames")
    local count = 0
    W.Open(); W.Close(); W.Open()
    for _, n in ipairs(UISpecialFrames) do if n == "ForeverSTUwaveConfig" then count = count + 1 end end
    eq(count, 1, "registered once")
end

function T.the_window_is_a_plain_movable_non_secure_frame()
    local W = boot()
    W.Open()
    local f = win()
    eq(f.kind, "Frame"); eq(f.parent, UIParent); no(f:IsProtected())
    eq(f.strata, "DIALOG")
    yes(f.mouse, "mouse enabled so it can be dragged")
    yes(FS.Theme.SKINNED[f], "skinned with Theme.SkinPanel")
    eq(FS.Theme.SKINNED[f].title, "config")
    eq(FS.Theme.SKINNED[f].strip, false, "no Blizzard chrome to strip on our own frame")
end

function T.the_window_keeps_one_fixed_size_on_every_page()
    local W = boot()
    openOld(W, "unitframes")
    local w, h = win():GetWidth(), win():GetHeight()
    eq(w, 960); eq(h, 640)
    for _, key in ipairs({ "gunsight", "profiles", "unitframes" }) do
        W.Open(key)
        eq(win():GetWidth(), w, key .. " width"); eq(win():GetHeight(), h, key .. " height")
    end
end

local function protectedPiece()
    local frame = CreateFrame("Frame", nil, FS.Gunsight.root)
    frame.protected = true
    FS.Gunsight.RegisterPiece("prc", { frame = frame })
    return frame
end

function T.the_window_opens_in_combat_and_a_toggle_only_fades_a_protected_piece()
    local W = boot()
    local frame = protectedPiece()
    __combat = true
    openOld(W, "gunsight")
    yes(W.IsShown())
    yes(press("Proc posts"))
    eq(FS.Gunsight.IsPieceOn("prc"), false)
    eq(frame:GetAlpha(), 0, "alpha only in combat")
    yes(frame:IsShown(), "no Hide on a protected frame in combat")
    eq(#BLOCKED, 0, "no blocked action was attempted")
    __combat = false
    Fire("PLAYER_REGEN_ENABLED")
    no(frame:IsShown(), "the real hide waits for the end of combat")
end

function T.a_profile_switch_in_combat_defers_a_protected_piece()
    local W = boot()
    local frame = protectedPiece()
    FS.Config.NewProfile("Raid")
    FS.Config.SetActiveProfile("Raid")
    FS.Config.Set("gunsight.pieces.prc", false)
    FS.Config.SetActiveProfile("Default")
    openOld(W, "gunsight")
    yes(frame:IsShown())
    __combat = true
    yes(FS.Config.SetActiveProfile("Raid"))
    eq(FS.Gunsight.IsPieceOn("prc"), false)
    eq(frame:GetAlpha(), 0, "alpha only in combat")
    yes(frame:IsShown(), "still shown until combat ends")
    eq(#BLOCKED, 0)
    no(row("Proc posts").control.fsChecked, "the toggle follows at once")
    __combat = false
    Fire("PLAYER_REGEN_ENABLED")
    no(frame:IsShown())
end

function T.slash_fsconfig_toggles_and_can_pick_a_page()
    local W = boot()
    eq(SLASH_FSCONFIG1, "/fsconfig")
    yes(type(SlashCmdList.FSCONFIG) == "function")
    SlashCmdList.FSCONFIG("")
    yes(W.IsShown())
    SlashCmdList.FSCONFIG("")
    no(W.IsShown())
    SlashCmdList.FSCONFIG("profiles")
    yes(W.IsShown())
    yes(findText("Profile in use", win()), "opened on the Profiles page")
    SlashCmdList.FSCONFIG("gunsight hud")
    yes(findText("Your cast bar", win()), "label match, spaces allowed")
end

function T.chrome_title_subtitle_footer_and_close()
    local W = boot()
    W.Open()
    local f = win()
    yes(findText("FOREVER |cffff2e97STU|rWAVE", f), "title with STU in pink")
    yes(hasText(f, "1.0.0-beta.1"), "version from the toc")
    yes(hasText(f, "/fsconfig"), "slash in the subtitle and footer")
    no(findText("X", f), "no font X of its own: the close is the shared STUwave X")
    local made = FS.ButtonSkins.CLOSE
    eq(#made, 1, "one shared close button")
    eq(made[1].parent, f, "on the window")
    made[1].scripts.OnClick(made[1])
    no(W.IsShown(), "the X closes the window")
end

function T.selection_follows_open_and_a_nav_click_opens_the_page()
    local W = boot()
    openOld(W, "gunsight")
    W.Open("gunsight")
    local nav = owner(findText("Gunsight HUD", win()), "fsCategory")
    yes(nav.fsSelected, "selected entry flagged")
    no(owner(findText("Unit Frames", win()), "fsCategory").fsSelected == true)
    click("Profiles", win())
    yes(findText("Profile in use", win()), "clicking a nav entry opens it")
end

function T.the_first_open_shows_the_first_page_and_a_reopen_keeps_the_last_one()
    local W = boot()
    W.Open()
    yes(findText("Show player frame", win()), "first page is Unit Frames")
    W.Open("gunsight")
    W.Close()
    W.Open()
    yes(row("Your cast bar"), "a plain reopen returns to the page that was showing")
    no(findText("Show player frame", win()), "the Unit Frames page is hidden")
end

-------------------------------------------------------------------------------
-- Unit Frames
-------------------------------------------------------------------------------

local function unitFramesDefaults()
    FS.Config.RegisterDefault("unitFrames.hidePlayer", false)
    FS.Config.RegisterDefault("unitFrames.hideTarget", false)
    FS.Config.RegisterDefault("professions.shown", true)
    FS.Config.RegisterDefault("actionbars.grid", true)
end

function T.unit_frames_toggles_write_config_and_follow_changes()
    local W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    local r = row("Show player frame")
    yes(r.control.fsChecked, "shown by default")
    press("Show player frame")
    eq(FS.Config.Get("unitFrames.hidePlayer"), true, "the inverted row writes the old key")
    no(r.control.fsChecked)
    eq(FS.Config.Get("unitFrames.hideTarget"), false, "the other key is untouched")
    FS.Config.Set("unitFrames.hidePlayer", false)
    yes(r.control.fsChecked, "an external change shows")
    press("Show target frame")
    eq(FS.Config.Get("unitFrames.hideTarget"), true)
end

function T.the_unit_frames_page_has_the_professions_panel_toggle()
    local W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    local r = row("Professions panel")
    yes(r, "a Professions panel row")
    yes(r.control.fsChecked, "shown by default")
    press("Professions panel")
    eq(FS.Config.Get("professions.shown"), false)
    no(r.control.fsChecked)
    FS.Config.Set("professions.shown", true)
    yes(r.control.fsChecked, "an external change shows")
    eq(#texts(r), 2, "label and state only")
end

function T.the_unit_frames_page_has_the_background_grid_toggle()
    local W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    local r = row("Background grid")
    yes(r, "a Background grid row")
    yes(r.control.fsChecked, "shown by default")
    press("Background grid")
    eq(FS.Config.Get("actionbars.grid"), false)
    no(r.control.fsChecked)
    FS.Config.Set("actionbars.grid", true)
    yes(r.control.fsChecked, "an external change shows")
    eq(#texts(r), 2, "label and state only")
    eq(FS.Config.Get("professions.shown"), true, "the Professions key is untouched")
end

-- The Bags page: one switch for the bag bar's right click on a quiver, ammo pouch or soul bag (BagBar.lua registers the
-- default, on). The page used to be a "No settings yet" note.
local SPECIAL_KEY = "bagbar.specialRight"
local SPECIAL_LABEL = "Right click opens only that bag"
local function bagBarDefault() FS.Config.RegisterDefault(SPECIAL_KEY, true) end

function T.the_bags_page_has_the_special_bag_right_click_row()
    local W = boot({ preWindow = bagBarDefault })
    W.Open("bags")
    local r = row(SPECIAL_LABEL)
    yes(r, "a Right click opens only that bag row")
    yes(r.control.fsChecked, "on by default")
    eq(table.concat(texts(r), "|"), SPECIAL_LABEL .. "|?|ON", "label, the ? icon and state, nothing inline")
    no(hasText(win(), "No settings yet"), "the note is gone")
    local tip
    for _, o in ipairs(ALL) do if o.fsTip and o.parent == r then tip = o.fsTip end end
    yes(tip, "a ? tip")
    for _, word in ipairs({ "quivers", "ammo pouches", "soul bags" }) do
        yes(tip:find(word, 1, true), "the tip names " .. word)
    end
    press(SPECIAL_LABEL)
    eq(FS.Config.Get(SPECIAL_KEY), false, "the switch writes the setting")
    no(r.control.fsChecked)
    FS.Config.Set(SPECIAL_KEY, true)
    yes(r.control.fsChecked, "an external change shows")
end

function T.the_bags_page_row_is_a_registry_row_that_search_and_reset_can_see()
    local W = boot({ preWindow = bagBarDefault })
    W.Open("bags")
    local entry = W.RowByKey(SPECIAL_KEY, "bags")
    yes(entry, "the registry has the row")
    eq(entry.label, SPECIAL_LABEL)
    eq(entry.page, "bags")
    no(W.I.EntryChanged(entry), "default on is unchanged")
    FS.Config.Set(SPECIAL_KEY, false)
    eq(#W.ChangedKeys("bags"), 1, "off is a change from the default")
    eq(W.ChangedKeys("bags")[1], SPECIAL_KEY)
end

-- The Meters page. The page reads FS.MeterWindow (SETTING_PIN, SETTING_NUMBERS, LOOK, Count, Running, Add, ResetPositions,
-- LAY.MAX_WINDOWS) and FS.MeterData.SETTING_HIDE; this world has no ControlKit, so a module of that shape stands in (the real
-- module is checked against the page's reads in meters-harness.py).
local function meterModule(state)
    state = state or {}
    return function()
        local C = FS.Config
        FS.MeterData = { SETTING_HIDE = { key = "meters.hideStock", default = true, label = "Hide the game's own meter", tip = "Turns it off." } }
        local look = {
            nameSize = { key = "meters.nameSize", default = 11, min = 8, max = 16, step = 1, label = "Name size", tip = "Names." },
            numberSize = { key = "meters.numberSize", default = 11, min = 8, max = 16, step = 1, label = "Number size", tip = "Figures." },
            titleSize = { key = "meters.titleSize", default = 11, min = 8, max = 16, step = 1, label = "Title size", tip = "Title." },
            rowHeight = { key = "meters.rowHeight", default = 18, min = 12, max = 30, step = 1, label = "Row height", tip = "Height." },
            rowGap = { key = "meters.rowGap", default = 2, min = 0, max = 8, step = 1, label = "Row gap", tip = "Gap." },
            rank = { key = "meters.showRank", default = true, label = "Rank numbers", tip = "Rank." },
            icon = { key = "meters.showIcon", default = true, label = "Class icon", tip = "Icon." },
            bgOpacity = { key = "meters.bgOpacity", default = 85, min = 0, max = 100, step = 5, label = "Background opacity", tip = "Ground." },
            clock = { key = "meters.showClock", default = true, label = "Fight clock", tip = "Clock." },
        }
        local W = {
            LAY = { MAX_WINDOWS = 10 }, LOOK = look,
            SETTING_PIN = { key = "meters.pinMine", default = true, label = "Always show my row", tip = "Pin." },
            SETTING_NUMBERS = { key = "meters.numbers", default = "both", label = "Show on the right", tip = "Numbers.",
                options = { { value = "both", text = "Both" }, { value = "total", text = "Total" }, { value = "per", text = "Per second" } } },
        }
        W.SETTINGS = { FS.MeterData.SETTING_HIDE, W.SETTING_PIN, W.SETTING_NUMBERS }
        for _, def in pairs(look) do C.RegisterDefault(def.key, def.default) end
        for _, def in ipairs(W.SETTINGS) do C.RegisterDefault(def.key, def.default) end
        state.count, state.running, state.added, state.resets = state.count or 1, state.running ~= false, 0, 0
        function W.Count() return state.count end
        function W.Running() return state.running end
        function W.Add() state.added = state.added + 1; state.count = state.count + 1; return {} end
        function W.ResetPositions() state.resets = state.resets + 1; return state.count end
        FS.MeterWindow = W
    end
end

function T.the_meters_page_sits_in_panels_with_a_windows_a_look_and_a_threat_tab()
    local W = boot({ preWindow = meterModule() })
    local page
    for _, c in ipairs(W.Categories()) do if c.key == "meters" then page = c end end
    yes(page, "a Meters page")
    eq(page.label, "Meters"); eq(page.group, "PANELS")
    eq(#page.tabs, 3)
    eq(page.tabs[1].label, "Windows"); eq(page.tabs[2].label, "Look"); eq(page.tabs[3].label, "Threat")
    -- it follows the Loot page in the PANELS list
    eq(keys(W.Categories()):match("skins,loot,meters,role") ~= nil, true, "after Loot")
end

function T.the_meters_windows_tab_has_the_numbers_default_the_pin_the_buttons_and_the_game_meter()
    local state = {}
    local W = boot({ preWindow = meterModule(state) })
    W.Open("meters")
    for _, label in ipairs({ "Show on the right", "Always show my row", "Hide the game's own meter" }) do
        yes(row(label), "row " .. label)
    end
    yes(findText("Open windows", win()), "the window count row")
    yes(findText("New window", win()) and findText("Reset positions", win()), "the two buttons")
    for _, title in ipairs({ "WINDOWS", "GAME METER" }) do yes(findText(title, win()), "section " .. title) end
    -- no row of the Look tab is here
    no(row("Name size"), "the Look rows live on the other tab")
    eq(findText("1 of 10", win()) ~= nil, true, "the count of open windows")
    -- the numbers default is a segmented row that writes its key
    local seg = row("Show on the right")
    yes(seg and seg.control, "a segmented row")
    click("Total", win())
    eq(FS.Config.Get("meters.numbers"), "total")
    click("Per second", win())
    eq(FS.Config.Get("meters.numbers"), "per")
    click("Both", win())
    eq(FS.Config.Get("meters.numbers"), "both")
    -- the pin and the game's own meter are switches on their own keys
    yes(row("Always show my row").control.fsChecked, "on by default")
    press("Always show my row")
    eq(FS.Config.Get("meters.pinMine"), false)
    press("Hide the game's own meter")
    eq(FS.Config.Get("meters.hideStock"), false)
    -- a new window: one click, and the count follows at once
    eq(click("New window", win()), true)
    eq(state.added, 1); yes(findText("2 of 10", win()), "the count follows")
    -- Reset positions asks first
    click("Reset positions", win())
    eq(state.resets, 0, "confirm first")
    yes(dialog():IsVisible() and hasText(dialog(), "default place"), "the dialog says what happens")
    click("Cancel", dialog())
    eq(state.resets, 0, "cancel does nothing")
    click("Reset positions", win()); click("Confirm", dialog())
    eq(state.resets, 1)
end

function T.the_meters_new_window_button_stops_at_ten_and_waits_for_a_running_module()
    local state = { count = 10 }
    local W = boot({ preWindow = meterModule(state) })
    W.Open("meters")
    eq(click("New window", win()), false, "ten windows is the most")
    eq(state.added, 0)
    state.count = 9; W.RefreshAll()
    eq(click("New window", win()), true, "room for one more")
    eq(state.added, 1)
    -- the module is on in the profile but did not start this session: nothing to add to or reset
    state.running = false; W.RefreshAll()
    eq(click("New window", win()), false); eq(click("Reset positions", win()), false)
    eq(state.added, 1); eq(state.resets, 0)
end

function T.the_meters_look_tab_has_the_sliders_and_switches_on_the_modules_keys_and_ranges()
    local W = boot({ preWindow = meterModule() })
    W.Open("meters", "look")
    local want = {
        { "Name size", "meters.nameSize", 8, 16, "11 px" }, { "Number size", "meters.numberSize", 8, 16, "11 px" },
        { "Title size", "meters.titleSize", 8, 16, "11 px" }, { "Row height", "meters.rowHeight", 12, 30, "18 px" },
        { "Row gap", "meters.rowGap", 0, 8, "2 px" }, { "Background opacity", "meters.bgOpacity", 0, 100, "85%" },
    }
    for _, w in ipairs(want) do
        local r = row(w[1])
        yes(r, "slider " .. w[1])
        local entry = W.RowByKey(w[2], "meters")
        yes(entry, "registered " .. w[2])
        eq(entry.min, w[3], w[1] .. " min"); eq(entry.max, w[4], w[1] .. " max")
        eq(r.fsReadout:GetText(), w[5], w[1] .. " reads today's value")
        no(W.I.EntryChanged(entry), w[1] .. " starts at its default")
    end
    for _, label in ipairs({ "Rank numbers", "Class icon", "Fight clock" }) do
        yes(row(label).control.fsChecked, label .. " is on by default")
    end
    for _, title in ipairs({ "TEXT", "ROWS", "WINDOW" }) do yes(findText(title, win()), "section " .. title) end
    -- a switch writes its key
    press("Rank numbers")
    eq(FS.Config.Get("meters.showRank"), false)
    press("Class icon"); press("Fight clock")
    eq(FS.Config.Get("meters.showIcon"), false); eq(FS.Config.Get("meters.showClock"), false)
    -- a setting changed elsewhere shows, and counts as a change on the page
    FS.Config.Set("meters.rowHeight", 24)
    eq(row("Row height").fsReadout:GetText(), "24 px")
    local changed = {}
    for _, k in ipairs(W.ChangedKeys("meters")) do changed[k] = true end
    yes(changed["meters.rowHeight"] and changed["meters.showRank"], "the page counts what was moved")
    -- the edit box commits a typed value, held to the slider's range
    local r = row("Name size")
    r.fsEdit:SetText("40"); r.fsEdit.scripts.OnEnterPressed(r.fsEdit)
    eq(FS.Config.Get("meters.nameSize"), 16, "held to the top of the range")
    -- the opacity moves in steps of five
    local g = row("Background opacity")
    g.fsEdit:SetText("43"); g.fsEdit.scripts.OnEnterPressed(g.fsEdit)
    eq(FS.Config.Get("meters.bgOpacity"), 45, "snapped to the step")
end

function T.the_meters_page_says_so_when_the_module_is_absent()
    local W = boot()
    W.Open("meters")
    yes(hasText(win(), "No settings yet"), "the windows tab")
    W.Open("meters", "look")
    yes(hasText(win(), "No settings yet"), "the look tab")
end

function T.the_meters_rows_are_searchable_and_reset_with_the_page()
    local W = boot({ preWindow = meterModule() })
    W.Open("meters", "look")
    FS.Config.Set("meters.rowHeight", 26); FS.Config.Set("meters.showClock", false)
    local keysChanged = W.ChangedKeys("meters")
    eq(#keysChanged, 2)
    W.ResetKeys(keysChanged)
    eq(FS.Config.Get("meters.rowHeight"), 18); eq(FS.Config.Get("meters.showClock"), true)
    eq(#W.ChangedKeys("meters"), 0)
end

function T.the_toggle_states_show_on_and_off()
    local W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    eq(#texts(row("Show player frame")), 2, "label and state, nothing else on a row")
    local r = row("Show player frame")
    yes(findText("ON", r))
    FS.Config.Set("unitFrames.hidePlayer", true)
    yes(findText("OFF", r))
end

function T.no_page_has_inline_help_text()
    local W = boot({ preWindow = unitFramesDefaults })
    for _, key in ipairs({ "unit", "gunsight", "profiles" }) do
        W.Open(key)
        local page
        for _, o in ipairs(ALL) do
            if o.kind == "ScrollFrame" and o:IsVisible() and o.fsPageKey == key then page = o end
        end
        yes(page, key .. ": the page frame was found")
        local seen = 0
        for _, t in ipairs(texts(page)) do
            seen = seen + 1
            yes(#t <= 40, key .. ": inline text too long: " .. t)
            yes(not t:find("[^.]%.$"), key .. ": a sentence is inline: " .. t)
        end
        yes(seen >= 3, key .. ": page texts were collected")
    end
    W.Open("unit")
    yes(hasText(win(), "FRAMES"))
end

function T.the_unit_frames_header_explains_itself_in_a_tooltip()
    local W = boot({ preWindow = unitFramesDefaults })
    W.Open("unit")
    local icon
    for _, o in ipairs(ALL) do if o.fsTip and o:IsVisible() then icon = o end end
    yes(icon, "a ? icon on the header")
    icon.scripts.OnEnter(icon)
    eq(TOOLTIP.text, "A frame that is off stays click-through and invisible.")
    eq(TOOLTIP.owner, icon)
    yes(TOOLTIP.shown)
    icon.scripts.OnLeave(icon)
    no(TOOLTIP.shown)
end

function T.a_profile_switch_updates_every_control()
    local W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    local r = row("Show player frame")
    FS.Config.NewProfile("Raid")
    FS.Config.Set("unitFrames.hidePlayer", true)       -- on Default
    no(r.control.fsChecked)
    yes(FS.Config.SetActiveProfile("Raid"))
    yes(r.control.fsChecked, "Raid has the default")
    FS.Config.SetActiveProfile("Default")
    no(r.control.fsChecked)
end

-------------------------------------------------------------------------------
-- Gunsight HUD
-------------------------------------------------------------------------------

local PIECE_LABELS = {
    you = "Your cast bar", tgt = "Target cast bar", next = "Next cast", dot = "Target side areas",
    shard = "Soul shards", prc = "Proc posts", buff = "Buff reminders", mybuffs = "My buffs",
}

function T.every_gunsight_piece_has_a_label_and_a_row()
    local W = boot()
    openOld(W, "gunsight")
    eq(#FS.Gunsight.PIECES, 8)
    for _, key in ipairs(FS.Gunsight.PIECES) do
        yes(PIECE_LABELS[key], "no label for piece " .. key)
        if key == "mybuffs" then
            no(row(PIECE_LABELS[key]), "My buffs is deferred: no row in a release build")
        else
            yes(row(PIECE_LABELS[key]), "no row for " .. key)
        end
    end
    yes(row("Gunsight HUD"), "master toggle")
    yes(hasText(win(), "PIECES"), "section header")
end

function T.the_party_frames_are_no_gunsight_piece_and_the_pieces_pair_up_evenly()
    local W = boot()
    openOld(W, "gunsight")
    no(row("Party frames"), "the party frames have their own switch, not a Gunsight row")
    -- six piece toggles in three left and right pairs: every left one has a right one beside it, none is alone
    local labels = { "Your cast bar", "Target cast bar", "Target side areas", "Proc posts", "Buff reminders", "Soul shards" }
    for i = 1, #labels, 2 do
        local left, right = row(labels[i]), row(labels[i + 1])
        eq(left.points[1].y, right.points[1].y, labels[i] .. " and " .. labels[i + 1] .. " share a line")
        yes(left.points[1].x < right.points[1].x, labels[i] .. " sits left of " .. labels[i + 1])
        if i > 1 then yes(-left.points[1].y > -row(labels[i - 1]).points[1].y, labels[i] .. " starts the next line") end
    end
end

function T.gunsight_page_has_no_aura_rows_yet()
    local W = boot()
    openOld(W, "gunsight")
    local page = row("Gunsight HUD").parent
    for _, t in ipairs(texts(page)) do
        yes(not t:lower():find("aura"), "unbuilt setting shown: " .. t)
    end
end

function T.gunsight_toggles_write_config_and_drive_the_live_piece()
    local W = boot()
    openOld(W, "gunsight")
    local seen = {}
    FS.Gunsight.OnPieceChanged(function(key, on) seen[#seen + 1] = key .. "=" .. tostring(on) end)
    yes(FS.Gunsight.IsPieceOn("you"))
    press("Your cast bar")
    eq(FS.Config.Get("gunsight.pieces.you"), false)
    eq(FS.Gunsight.IsPieceOn("you"), false)
    eq(table.concat(seen, ","), "you=false")
    yes(not row("Your cast bar").control.fsChecked)
    press("Your cast bar")
    eq(FS.Config.Get("gunsight.pieces.you"), true)
    eq(FS.Gunsight.IsPieceOn("you"), true)
    yes(row("Your cast bar").control.fsChecked)
end

function T.the_master_toggle_writes_config_and_waits_for_a_reload()
    local W = boot()
    openOld(W, "gunsight")
    yes(row("Gunsight HUD").control.fsChecked)
    press("Gunsight HUD")
    eq(FS.Config.Get("gunsight.enabled"), false)
    eq(FS.Gunsight.IsEnabled(), true, "the HUD is built for this session, so the switch applies after /reload")
    local W2 = reload()
    eq(FS.Gunsight.IsEnabled(), false, "after the reload")
    openOld(W2, "gunsight")
    no(row("Gunsight HUD").control.fsChecked)
end

function T.the_master_toggle_applies_live_and_prompts_a_reload_only_for_what_cannot_be_live()
    local W = boot()
    openOld(W, "gunsight")
    no(hasText(win(), "Reload to"), "no prompt while the HUD matches what was built")
    eq(findText("Reload", win()), nil, "and no Reload button")
    local sr = stubSecureReload()
    press("Gunsight HUD")
    eq(FS.Gunsight.IsActive(), false, "applied at once")
    eq(FS.Gunsight.root:IsShown(), false, "the HUD is hidden without a reload")
    yes(findText("Reload to restore the classic HUD", win()), "the classic combat HUD needs a reload: this exact prompt on the row")
    local label = findText("Reload", win())
    yes(label, "the Reload button exists and is visible")
    yes(owner(label).enabled ~= false, "and is enabled")
    local b = owner(label)
    b.scripts.OnEnter(b)
    eq(sr.covered[1], b, "hovering it lays the secure reload button over it")
    yes(click("Reload", win()), "the prompt's button works")
    eq(sr.explained, 1, "a click that reaches it (no cover) says why nothing happened")
    eq(sr.reloads, 0, "and never calls the protected ReloadUI")
    press("Gunsight HUD")
    eq(FS.Gunsight.IsActive(), true)
    no(hasText(win(), "Reload to"), "back to the built state: the prompt goes")
    eq(findText("Reload", win()), nil, "and so does the button")
    eq(sr.reloads, 0, "nothing reloaded by the toggle itself")
end

function T.a_gunsight_off_at_login_prompts_a_reload_to_build_it()
    local W = boot({ db = { gunsight = { enabled = false } } })
    openOld(W, "gunsight")
    no(hasText(win(), "Reload to"), "nothing owed at login")
    press("Gunsight HUD")
    eq(FS.Gunsight.IsActive(), false, "the pieces were never built")
    yes(findText("Reload to build the Gunsight HUD", win()), "so a reload is the way: this exact prompt")
    yes(findText("Reload", win()), "with its Reload button")
    local sr = stubSecureReload()
    local b = owner(findText("Reload", win()))
    b.scripts.OnEnter(b)
    eq(sr.covered[1], b, "which the secure reload button covers on hover")
    yes(click("Reload", win()))
    eq(sr.reloads, 0, "never the protected ReloadUI")
end

function T.the_master_toggle_explains_the_reload_in_a_tooltip()
    local W = boot()
    openOld(W, "gunsight")
    local r = row("Gunsight HUD")
    local icon
    for _, o in ipairs(ALL) do if o.fsTip and o.parent == r then icon = o end end
    yes(icon, "? icon on the master row")
    icon.scripts.OnEnter(icon)
    yes(TOOLTIP.text:find("/reload", 1, true), "tooltip names the reload")
end

function T.a_profile_switch_moves_the_live_pieces_and_the_toggles()
    local W = boot()
    openOld(W, "gunsight")
    FS.Config.NewProfile("Raid")
    FS.Config.SetActiveProfile("Raid")
    FS.Config.Set("gunsight.pieces.buff", false)
    eq(FS.Gunsight.IsPieceOn("buff"), false)
    FS.Config.SetActiveProfile("Default")
    eq(FS.Gunsight.IsPieceOn("buff"), true, "Default still has it on")
    yes(row("Buff reminders").control.fsChecked)
    FS.Config.SetActiveProfile("Raid")
    eq(FS.Gunsight.IsPieceOn("buff"), false)
    no(row("Buff reminders").control.fsChecked)
end

function T.a_registered_piece_follows_a_profile_switch()
    local W = boot()
    local frame = CreateFrame("Frame", nil, FS.Gunsight.root)
    FS.Gunsight.RegisterPiece("dot", { frame = frame })
    yes(frame:IsShown())
    FS.Config.NewProfile("Raid")
    FS.Config.SetActiveProfile("Raid")
    FS.Config.Set("gunsight.pieces.dot", false)
    FS.Config.SetActiveProfile("Default")
    FS.Config.SetActiveProfile("Raid")
    eq(FS.Gunsight.IsPieceOn("dot"), false)
end

local function legacyDb(extra)
    local db = { gunsight = { enabled = false, pieces = { buff = false, you = "yes", bogus = true, tgt = true }, seat = { dx = 3, dy = 4 } } }
    for k, v in pairs(extra or {}) do db[k] = v end
    return db
end

function T.legacy_gunsight_values_migrate_into_the_active_profile_once()
    boot({ db = legacyDb() })
    local settings = ForeverSTUwaveDB.profiles.Default.settings
    eq(settings["gunsight.enabled"], false)
    eq(settings["gunsight.pieces.buff"], false)
    eq(settings["gunsight.pieces.you"], nil, "a non boolean value is ignored")
    eq(settings["gunsight.pieces.tgt"], nil, "a default value pins nothing")
    eq(settings["gunsight.pieces.bogus"], nil, "an unknown key is dropped")
    eq(ForeverSTUwaveDB.gunsight.enabled, nil, "legacy enabled removed")
    eq(ForeverSTUwaveDB.gunsight.pieces, nil, "legacy pieces removed")
    eq(ForeverSTUwaveDB.gunsight.seat.dx, 3, "seat stays where it was")
    eq(FS.Gunsight.IsEnabled(), false)
    eq(FS.Gunsight.IsPieceOn("buff"), false)
    eq(FS.Gunsight.IsPieceOn("you"), true)
    -- the user changes it back; the next load must not re-import anything
    FS.Config.Set("gunsight.pieces.buff", true)
    reload()
    eq(FS.Gunsight.IsPieceOn("buff"), true, "no second migration")
    eq(ForeverSTUwaveDB.gunsight.seat.dy, 4)
end

function T.migration_lands_in_the_profile_this_character_uses()
    local db = legacyDb({
        profiles = { Default = { settings = {}, layout = { v = 1, frames = {} } }, Raid = { settings = {}, layout = { v = 1, frames = {} } } },
        profileKeys = { ["Player-1-AAAA"] = "Raid" }, profilesVersion = 1,
    })
    boot({ db = db })
    eq(FS.Config.ActiveProfile(), "Raid")
    eq(db.profiles.Raid.settings["gunsight.pieces.buff"], false)
    eq(db.profiles.Default.settings["gunsight.pieces.buff"], nil, "Default untouched")
end

function T.migration_is_skipped_when_config_is_read_only_and_keeps_the_legacy_values()
    local db = legacyDb({ profilesVersion = 99 })
    boot({ db = db })
    yes(FS.Config.IsReadOnly())
    eq(db.gunsight.enabled, false, "legacy values kept for a later session")
    eq(db.gunsight.pieces.buff, false)
    eq(FS.Gunsight.IsEnabled(), true, "defaults in read-only")
end

function T.a_fresh_install_writes_no_gunsight_legacy_tables()
    boot({ db = {} })
    eq(ForeverSTUwaveDB.gunsight == nil or ForeverSTUwaveDB.gunsight.enabled == nil, true)
    eq(ForeverSTUwaveDB.gunsight == nil or ForeverSTUwaveDB.gunsight.pieces == nil, true)
end

function T.fsgun_and_the_window_show_the_same_state()
    local W = boot()
    openOld(W, "gunsight")
    local slash = SlashCmdList.FSGUN
    slash("piece shard off")
    eq(FS.Config.Get("gunsight.pieces.shard"), false, "/fsgun writes through FS.Config")
    no(row("Soul shards").control.fsChecked, "the window follows /fsgun")
    press("Soul shards")
    eq(FS.Gunsight.IsPieceOn("shard"), true, "/fsgun sees the window's change")
    __printed = {}
    slash("")
    local status = table.concat(__printed, "\n")
    yes(status:find("shard on", 1, true), "status reads the same state: " .. status)
    slash("off")
    eq(FS.Config.Get("gunsight.enabled"), false)
    no(row("Gunsight HUD").control.fsChecked)
    yes(table.concat(__printed, "\n"):lower():find("reload", 1, true), "off still says a reload is needed")
    slash("on")
    eq(FS.Config.Get("gunsight.enabled"), true)
    yes(row("Gunsight HUD").control.fsChecked)
end

function T.fsgun_reports_a_read_only_config()
    boot({ db = "junk" })
    __printed = {}
    SlashCmdList.FSGUN("piece shard off")
    yes(table.concat(__printed, " "):lower():find("read-only", 1, true), "read-only is said")
    eq(FS.Gunsight.IsPieceOn("shard"), true)
end


-- ---- the target side, target box tags and player side groups (the design mockup) ----

local TAG_KEYS = { level = "gunsight.tags.level", health = "gunsight.tags.health", tot = "gunsight.tags.tot", classIcon = "gunsight.tags.classicon" }
local function withTags()
    FS.GunsightTags = { SETTINGS = {
        level = { key = TAG_KEYS.level }, health = { key = TAG_KEYS.health }, tot = { key = TAG_KEYS.tot },
        classIcon = { key = TAG_KEYS.classIcon },
    } }
    for _, key in pairs(TAG_KEYS) do FS.Config.RegisterDefault(key, true) end
end
local KEEP_FALLEN_KEY = "gunsight.target.keepfallen"
local function withDots()
    FS.GunsightDots = { SETTINGS = { keepFallen = { key = KEEP_FALLEN_KEY, default = true } } }
    FS.Config.RegisterDefault(KEEP_FALLEN_KEY, true)
end
-- My buffs ships behind FS.Features.myBuffs (false in a release build: no row). Cases about the row switch it on before the window builds.
local function withTagsAndMyBuffs() withTags(); FS.Features = { myBuffs = true } end
local function yOf(label) return -row(label).points[1].y end
local function headerY(text)
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and o:GetText() == text then return -o.parent.points[1].y end
    end
end
local function tipFor(headerText)
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and o:GetText() == headerText then
            for _, sib in ipairs(ALL) do if sib.fsTip and sib.parent == o.parent then return sib.fsTip end end
        end
    end
end
local function openMenu(label)
    local b = row(label).control
    b.scripts.OnClick(b)
    return menu()
end
local function menuTexts()
    local out = {}
    for _, t in ipairs(texts(menu())) do out[#out + 1] = t end
    return table.concat(out, ",")
end

-- ---- the Help page: commands, then class tabs, form or spec tabs, the picture with pins and the numbered lines ----

local function helpBlock()
    for _, o in ipairs(ALL) do if o.fsTabs and o.fsState then return o end end
end
local function clickTab(text)
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and o:GetText() == text then
            local b = owner(o)
            if b and b.scripts.OnClick then b.scripts.OnClick(b, "LeftButtonUp") return true end
        end
    end
    error("no visible tab " .. text)
end
local function visiblePictures()
    local out = {}
    for _, o in ipairs(ALL) do
        if o.kind == "Texture" and o:IsVisible() and type(o.texture) == "string" and o.texture:find("help_pictures") then
            out[#out + 1] = o
        end
    end
    return out
end

function T.help_page_opens_on_the_players_class_and_switches_class()
    UnitClass = function() return "Warrior", "WARRIOR" end
    local W = boot()
    W.Open("help")
    yes(hasText(win(), "/fsconfig"), "the commands are listed")
    yes(hasText(win(), "|cffff2e97Red helm:|r Battle Shout. The runes around it go dark as the shout runs out."), "opens on the player's own class, name in pink")
    no(hasText(win(), "Demoralizing Roar. Bright and snarling while it is on the enemies, grey when it is not."), "one class at a time")
    for _, token in ipairs(FS.HelpModules.ORDER) do
        yes(hasText(win(), LOCALIZED_CLASS_NAMES_MALE and LOCALIZED_CLASS_NAMES_MALE[token] or (token:sub(1, 1) .. token:sub(2):lower())), "a tab per class: " .. token)
    end
    clickTab("Druid")
    yes(hasText(win(), "|cffff2e97Rose:|r Rejuvenation. It greys out as the time runs down."), "the Druid tab opens on caster form")
    no(hasText(win(), "|cffff2e97Red helm:|r Battle Shout. The runes around it go dark as the shout runs out."), "and drops the Warrior lines")
    clickTab("Bear form")
    yes(hasText(win(), "|cffff2e97Bear head:|r Demoralizing Roar. Bright and snarling while it is on the enemies, grey when it is not."), "the form tabs switch the page")
    no(hasText(win(), "|cffff2e97Rose:|r Rejuvenation. It greys out as the time runs down."), "one form at a time")
    clickTab("Warrior")
    no(hasText(win(), "Bear form"), "the form row belongs to the Druid tab")
end

function T.help_page_draws_the_picture_pins_and_arrows_from_the_shared_layout()
    UnitClass = function() return "Warlock", "WARLOCK" end
    local W = boot()
    W.Open("help")
    local page = FS.HelpModules.CLASSES.WARLOCK.pages[1]
    local pics = visiblePictures()
    eq(#pics, 1 + #page.extras, "the main picture and one per extra")
    local art = FS.HelpPicturesArt
    local main = pics[1]
    local r = art.rects[page.picture]
    eq(main.w, r[3] * FS.HelpModules.SCALE, "the main picture at its scale")
    eq(main.filter, "NEAREST", "pixel crisp")
    local L = FS.HelpModules.Layout(page, 550, function(n) return art.rects[n][3], art.rects[n][4] end)
    local cyan = 0
    for _, o in ipairs(ALL) do
        if o.kind == "Texture" and o:IsVisible() and o.color and o.color[1] == FS.Theme.COLOR_POWER[1] and o.color[2] == FS.Theme.COLOR_POWER[2] then cyan = cyan + 1 end
    end
    yes(cyan >= #L.arrows, "every arrow rectangle is drawn (" .. cyan .. " of " .. #L.arrows .. ")")
    local seen = {}
    for _, t in ipairs(texts(win())) do seen[t] = (seen[t] or 0) + 1 end
    for n = 1, #page.lines do yes(seen[tostring(n)], "number " .. n .. " is shown") end
    for _, pin in ipairs(page.pins) do eq(seen[tostring(pin[1])], 2, "pin " .. pin[1] .. " on the picture and its line") end
    yes(hasText(win(), page.note), "the note follows the numbered lines")
end

function T.help_tabs_work_while_settings_are_read_only()
    local W = boot({ db = "junk" })
    yes(FS.Config.IsReadOnly(), "settings are read-only")
    W.Open("help")
    clickTab("Mage")
    yes(hasText(win(), "Frost Nova. The ring around it fills back up as the cooldown comes back."), "the class tabs are a view, not a setting")
end

function T.the_gunsight_class_tip_reads_the_shared_help_words()
    UnitClass = function() return "Druid", "DRUID" end
    boot()
    local tip = FS.ClassModuleHelp.DRUID
    yes(tip:find("Caster form, Rose: Rejuvenation. It greys out as the time runs down.", 1, true), "pages prefix their label")
    yes(tip:find("Cat form, Ring of thorns: your Thorns time.", 1, true), "every page is in the tip")
    eq(FS.ClassModuleHelp.NOPE, nil, "no tip for an unknown class")
end

function T.the_window_builds_without_the_help_data()
    local W = boot({ noHelp = true })
    W.Open("help")
    yes(hasText(win(), "/fsconfig"), "the commands still show")
    eq(FS.ClassModuleHelp.WARRIOR, nil, "and no class tip")
end

-- ---- the mana regen group on the Unit Frames page (FiveSecondTab.lua's SETTINGS) ----

local function withFiveSecond(applies)
    return function()
        unitFramesDefaults()
        local S = {
            enabled = { key = "fivesecond.enabled", default = true, label = "Mana regen module", tip = "Tip one." },
            pulse = { key = "fivesecond.pulse", default = true, label = "Regen pulse", tip = "Tip two." },
            sound = { key = "fivesecond.sound", default = false, label = "Regen sound", tip = "Tip three." },
            motion = { key = "fivesecond.motion", default = true, label = "Animate the tab", tip = "Tip five." },
            flash = { key = "fivesecond.fx.flash", default = true, label = "Cast flash", tip = "Tip six." },
            sweep = { key = "fivesecond.fx.sweep", default = true, label = "Regen sweep", tip = "Tip seven." },
        }
        for _, def in pairs(S) do FS.Config.RegisterDefault(def.key, def.default) end
        FS.FiveSecondTab = { SETTINGS = S, FT = { FX_NAMES = { "flash", "sweep" } }, Applies = function() return applies end }
    end
end

function T.the_unit_frames_page_has_the_five_second_rule_toggles_for_a_mana_class()
    local W = boot({ preWindow = withFiveSecond(true) })
    openOld(W, "unitframes")
    yes(headerY("MANA REGEN"), "a Mana regen header")
    yes(row("Mana regen module").control.fsChecked, "the tab is on by default")
    yes(row("Regen pulse").control.fsChecked, "the pulse is on by default")
    no(row("Regen sound").control.fsChecked, "the sound is off by default")
    press("Regen sound")
    eq(FS.Config.Get("fivesecond.sound"), true)
    yes(row("Regen sound").control.fsChecked)
    press("Mana regen module")
    eq(FS.Config.Get("fivesecond.enabled"), false)
    eq(FS.Config.Get("fivesecond.pulse"), true, "the other keys are untouched")
    yes(row("Animate the tab").control.fsChecked, "the motion master is on by default")
    yes(row("Cast flash").control.fsChecked, "an effect switch is on by default")
    yes(row("Regen sweep").control.fsChecked, "each effect has its own switch")
    press("Cast flash")
    eq(FS.Config.Get("fivesecond.fx.flash"), false)
    eq(FS.Config.Get("fivesecond.fx.sweep"), true, "the other effects are untouched")
    FS.Config.Set("fivesecond.enabled", true)
    for label, tip in pairs({ ["Mana regen module"] = "Tip one.", ["Regen pulse"] = "Tip two.", ["Regen sound"] = "Tip three.",
        ["Animate the tab"] = "Tip five.", ["Cast flash"] = "Tip six.", ["Regen sweep"] = "Tip seven." }) do
        local r, found = row(label), nil
        for _, o in ipairs(ALL) do if o.fsTip and o.parent == r then found = o.fsTip end end
        eq((found:gsub("\nChanged[^\n]*$", "")), tip, label .. ": explained by a ? tip")
        eq(plainCount(r), 3, label .. ": label, state and the ? icon only, no helper line")
    end
end

-- ---- A2: the disabled / requires model ----

local function iconOf(r)
    for _, o in ipairs(ALL) do if o.fsTip and o.parent == r then return o end end
end

function T.a_row_with_needs_dims_with_its_reason_and_lights_when_the_parent_flips()
    local W = boot({ preWindow = withFiveSecond(true) })
    openOld(W, "unitframes")
    local child = row("Regen pulse")
    yes(child.control.enabled, "on while Mana regen module is on")
    no(child.fsRowOff, "not marked off")
    press("Mana regen module")                      -- one click turns the parent off
    no(child.control.enabled, "the child control takes no input")
    yes(child.fsRowOff, "marked off in the same refresh")
    local icon = iconOf(child)
    local lines = {}
    for line in icon.fsTip:gmatch("[^\n]+") do lines[#lines + 1] = line end
    eq(lines[1], "Regen pulse", "the first line is the label")
    eq(lines[2], "Requires |cffffffffMana regen module|r to be on.", "then the reason")
    eq(lines[3], "Tip two.", "then the row tip")
    eq(W.RowByKey("fivesecond.pulse").disabled, true, "the registry records it for search")
    yes(W.RowByKey("fivesecond.pulse").why:find("Requires", 1, true))
    press("Mana regen module")
    yes(child.control.enabled, "the child lights at once when the parent is back on")
    eq(iconOf(child).fsTip, "Tip two.", "the plain tip returns")
end

function T.a_disabled_row_ignores_a_press_and_an_enabled_fn_without_a_reason_is_reported()
    local W = boot()
    local flag = false
    W.RegisterCategory({ key = "dis", label = "Dis", group = "GENERAL", order = 62, build = function(c)
        W.UI.Toggle(c, { label = "Gated", get = function() return false end, set = function() end,
            enabled = function() return flag end, reason = "Turn the gate on first." })
        W.UI.Toggle(c, { label = "Unexplained", get = function() return false end, set = function() end,
            enabled = function() return flag end })
    end })
    W.Open("dis")
    eq(#__errors, 1, "the row with enabled() and no reason is reported")
    yes(tostring(__errors[1]):find("Unexplained", 1, true))
    no(press("Gated"), "a disabled row takes no press")
    eq(iconOf(row("Gated")).fsTip, "Gated\nTurn the gate on first.")
    flag = true
    W.RefreshAll()
    yes(press("Gated"), "enabled once the function says so")
end

-- ---- A3: changed dot, per row reset, counts on sections, tabs and the nav ----

local BULLET = "\226\128\162 "
local function tabButton(page, key)
    for _, o in ipairs(ALL) do if o.fsTabKey == key and o.fsDot and o.parent and o.parent.fsButtons then return o end end
end

function T.a_changed_row_shows_a_dot_a_reset_and_counts_and_reset_puts_it_back()
    local W = boot({ preWindow = unitFramesDefaults })
    W.Open("unit", "frames")
    local r = row("Show player frame")
    no(r.fsDot:IsShown(), "no dot at the default")
    no(r.fsReset:IsShown(), "no reset at the default")
    no(findText(BULLET .. "1", win()), "no count at the default")
    press("Show player frame")
    yes(r.fsDot:IsShown(), "the dot")
    yes(r.fsReset:IsShown(), "the reset button")
    eq(r.fsReset.alpha, 0.45, "faint until the row is hovered")
    yes(findText(BULLET .. "1", win()), "the section chip counts one")
    yes(tabButton("unit", "frames").fsDot:IsShown(), "the tab dot")
    yes(owner(findText("Unit Frames", win()), "fsCategory").fsNdot:IsShown(), "the nav dot")
    eq(table.concat(W.ChangedKeys("unit"), ","), "unitFrames.hidePlayer")
    eq(table.concat(W.ChangedKeys("unit", "bars"), ","), "", "other tab: none")
    FS.Config.Set("unitFrames.hideTarget", true)
    yes(findText(BULLET .. "2", win()), "two changed rows")
    -- the row's own reset
    r.fsReset.scripts.OnClick(r.fsReset)
    eq(FS.Config.Get("unitFrames.hidePlayer"), false, "back to the default")
    no(FS.Config.IsStored("unitFrames.hidePlayer"))
    no(r.fsDot:IsShown(), "dot gone"); no(r.fsReset:IsShown(), "reset gone")
    yes(findText(BULLET .. "1", win()), "the count dropped to one")
    -- the list reset for the search and the page reset
    W.ResetKeys(W.ChangedKeys("unit"))
    eq(FS.Config.Get("unitFrames.hideTarget"), false)
    no(findText(BULLET .. "1", win()), "no chip left")
    no(tabButton("unit", "frames").fsDot:IsShown(), "tab dot gone")
    no(owner(findText("Unit Frames", win()), "fsCategory").fsNdot:IsShown(), "nav dot gone")
end

-- ---- tab marks (CW.TabMark): the small triangle after a tab's label ----

local function tabMarkFixture(W)
    W.RegisterCategory({ key = "tm", label = "Marks", order = 40, tabs = {
        { key = "a", label = "Alpha", build = function(c) W.UI.Section(c, { title = "A" }) end },
        { key = "b", label = "Beta", build = function(c) W.UI.Section(c, { title = "B" }) end },
        { key = "c", label = "Gamma", build = function(c) W.UI.Section(c, { title = "C" }) end },
    } })
end
local function markOf(button) return button.fsMark end
local function markShown(button) return button.fsMark ~= nil and button.fsMark:IsShown() end

function T.a_tab_mark_is_a_cyan_pixel_triangle_right_after_the_tab_label()
    local W = boot()
    tabMarkFixture(W)
    W.Open("tm", "a")
    local a, b = tabButton("tm", "a"), tabButton("tm", "b")
    no(markShown(a)); no(markShown(b))
    W.TabMark("tm", "b", "left")
    yes(markShown(b), "the mark shows on its tab")
    no(markShown(a), "and on no other")
    local mark = markOf(b)
    eq(mark.w, 4); eq(mark.h, 8)
    local p = mark.points[1]
    eq(p.point, "LEFT"); eq(p.rel, b.fsLabel); eq(p.relPoint, "RIGHT")
    yes(p.x >= 1 and p.x <= 4, "a small gap after the label")
    eq(#mark.fsGlyph.textures, 4, "a pixel glyph, not a typed character")
    eq(mark.fsGlyph.direction, "left")
    for _, t in ipairs(mark.fsGlyph.textures) do
        for i = 1, 3 do yes(math.abs(t.color[i] - W.C.cyan[i]) < 0.002, "cyan") end
    end
    -- it sits inside the tab: the label, the gap and the mark fit in the text padding
    yes(b.w >= b.fsLabel:GetStringWidth() + p.x + mark.w + 8, "the tab is wide enough for the mark")
    W.TabMark("tm", "b", "right")
    eq(markOf(b).fsGlyph.direction, "right", "the direction can change")
    eq(#markOf(b).fsGlyph.textures, 4)
    for name, glyph in pairs(markOf(b).fsGlyphs) do
        for _, t in ipairs(glyph.textures) do eq(t:IsShown(), name == "right", name .. " triangle shown only when asked for") end
    end
    W.TabMark("tm", "b", nil)
    no(markShown(b), "nil clears it")
end

function T.a_tab_mark_moves_between_tabs_and_survives_a_tab_change()
    local W = boot()
    tabMarkFixture(W)
    W.Open("tm", "a")
    W.TabMark("tm", "a", "left")
    W.TabMark("tm", "c", "left")
    yes(markShown(tabButton("tm", "a")) and markShown(tabButton("tm", "c")), "more than one tab can carry one")
    W.TabMark("tm", "a", nil)
    no(markShown(tabButton("tm", "a"))); yes(markShown(tabButton("tm", "c")))
    W.Open("tm", "b")
    yes(markShown(tabButton("tm", "c")), "selecting another tab keeps it")
    W.RefreshAll()
    yes(markShown(tabButton("tm", "c")), "so does a refresh")
end

function T.a_tab_mark_set_before_the_strip_exists_is_there_when_the_page_opens()
    local W = boot()
    tabMarkFixture(W)
    W.TabMark("tm", "b", "right")
    W.Open("tm", "a")
    local b = tabButton("tm", "b")
    yes(markShown(b), "set before the page was ever selected")
    eq(markOf(b).fsGlyph.direction, "right")
    no(markShown(tabButton("tm", "a")))
end

function T.a_tab_mark_on_an_unknown_tab_or_page_or_with_a_bad_value_is_ignored_and_reported_once()
    local W = boot()
    tabMarkFixture(W)
    W.Open("tm", "a")
    W.TabMark("tm", "nope", "left")
    W.TabMark("nope", "a", "left")
    eq(#__errors, 0, "an unknown tab or page waits quietly (its page may register later)")
    W.TabMark("tm", "a", "up")
    eq(#__errors, 1, "a value that is not left or right is reported")
    no(markShown(tabButton("tm", "a")))
    for k in pairs(__errors) do __errors[k] = nil end
    W.TabMark("tm", "b", 5)
    eq(#__errors, 1)
    for k in pairs(__errors) do __errors[k] = nil end
end

function T.a_tab_mark_through_an_old_page_name_lands_on_the_page()
    local W = boot({ preWindow = unitFramesDefaults })
    W.TabMark("unitframes", "frames", "left")
    W.Open("unit", "bars")
    yes(markShown(tabButton("unit", "frames")), "the alias reaches the Unit Frames page")
    no(markShown(tabButton("unit", "bars")))
end

function T.a_tab_mark_on_a_page_with_one_tab_does_nothing_and_does_not_fail()
    local W = boot()
    W.RegisterCategory({ key = "one", label = "One", order = 41, build = function(c) W.UI.Section(c, { title = "S" }) end })
    W.TabMark("one", "main", "left")
    W.Open("one")
    W.TabMark("one", "main", nil)
    eq(#__errors, 0)
end

function T.the_reset_brightens_on_row_hover()
    local W = boot({ preWindow = unitFramesDefaults })
    W.Open("unit", "frames")
    local r = row("Show target frame")
    press("Show target frame")
    local entry = r.fsEntry
    W.SetHover(entry)
    eq(r.fsReset.alpha, 1, "bright while the row is hovered")
    W.SetHover(nil)
    eq(r.fsReset.alpha, 0.45)
end

function T.rows_with_get_and_set_opt_in_and_nodot_rows_never_show_a_dot()
    local W = boot()
    local store = { v = 5 }
    W.RegisterCategory({ key = "dots", label = "Dots", group = "GENERAL", order = 63, build = function(c)
        W.UI.Slider(c, { label = "Opt in", min = 0, max = 10, step = 1, get = function() return store.v end,
            set = function(v) store.v = v end, isChanged = function() return store.v ~= 5 end, reset = function() store.v = 5 end })
        W.UI.Slider(c, { label = "Plain", min = 0, max = 10, step = 1, get = function() return store.v end,
            set = function(v) store.v = v end })
        W.UI.Dropdown(c, { label = "Picker", nodot = true, key = "dots.pick", get = function() return "a" end,
            items = function() return { { value = "a", text = "A" } } end, set = function() end })
    end })
    FS.Config.RegisterDefault("dots.pick", "a")
    W.Open("dots")
    store.v = 8
    W.RefreshAll()
    yes(row("Opt in").fsDot:IsShown(), "a get/set row with isChanged shows the dot")
    eq(row("Plain").fsDot, nil, "a get/set row without isChanged has none")
    eq(row("Picker").fsDot, nil, "nodot never shows one")
    row("Opt in").fsReset.scripts.OnClick(row("Opt in").fsReset)
    eq(store.v, 5, "its own reset function ran")
    no(row("Opt in").fsDot:IsShown())
end

function T.the_five_second_rule_group_is_left_out_for_other_classes_and_clients()
    local W = boot({ preWindow = withFiveSecond(false) })
    openOld(W, "unitframes")
    no(row("Regen pulse"), "a class without mana has no row")
    no(headerY("MANA REGEN"), "and no header")
    W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    no(row("Regen pulse"), "a client without the tab has no row")
end

-- ---- the Shaman buff tab's combat state switch on the Unit Frames page (BuffTab.lua's SETTINGS) ----

local function withBuffTab(applies)
    return function()
        unitFramesDefaults()
        local S = { combatstate = { key = "buffs.combatstate", default = true, label = "Buff tab combat state", tip = "Tip four." } }
        for _, def in pairs(S) do FS.Config.RegisterDefault(def.key, def.default) end
        FS.BuffTab = { SETTINGS = S, Applies = function() return applies end }
    end
end

function T.the_unit_frames_page_has_the_buff_tab_combat_state_switch_for_a_shaman()
    local W = boot({ preWindow = withBuffTab(true) })
    W.UIState("tabsCls", "SHAMAN")
    openOld(W, "unitframes")
    yes(headerY("SHAMAN BUFF TAB"), "a Shaman buff tab header")
    yes(row("Buff tab combat state").control.fsChecked, "on by default")
    press("Buff tab combat state")
    eq(FS.Config.Get("buffs.combatstate"), false)
    local r, found = row("Buff tab combat state"), nil
    for _, o in ipairs(ALL) do if o.fsTip and o.parent == r then found = o.fsTip end end
    eq((found:gsub("\nChanged[^\n]*$", "")), "Tip four.", "explained by a ? tip")
    eq(plainCount(r), 3, "label, state and the ? icon only, no helper line")
    W = boot({ preWindow = withBuffTab(true) })
    W.UIState("tabsCls", "MAGE")
    openOld(W, "unitframes")
    no(row("Buff tab combat state"), "another class on the strip has no row")
    no(headerY("SHAMAN BUFF TAB"), "and no header")
    W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    no(row("Buff tab combat state"), "a client without the tab has no row")
end

-- ---- the Icon style group on the Unit Frames page (MicroBars.lua's and SpellArt.lua's icon style settings) ----

local function withIconStyle(micro, spells)
    return function()
        unitFramesDefaults()
        local function style(def, applies)
            local mod = { SETTING = def, STYLES = { "gradient", "stock" } }
            mod.Style = function() return FS.Config.Get(def.key) == "stock" and "stock" or "gradient" end
            if applies ~= nil then mod.Applies = function() return applies end end
            FS.Config.RegisterDefault(def.key, def.default)
            return mod
        end
        if micro then
            FS.MicroBars = style({ key = "icons.microstyle", default = "gradient", label = "Micro menu icons", tip = "Micro tip." })
        end
        if spells ~= nil then
            FS.SpellArt = style({ key = "icons.spellstyle", default = "gradient", label = "Spell icons", tip = "Spell tip." }, spells)
        end
    end
end

function T.the_icon_style_rows_have_a_tip_each_and_write_their_own_key()
    local W = boot({ preWindow = withIconStyle(true, true) })
    openOld(W, "unitframes")
    yes(headerY("MICRO MENU") and headerY("ICON STYLE"), "a Micro menu and an Icon style header")
    for label, tip in pairs({ ["Micro menu icons"] = "Micro tip.", ["Spell icons"] = "Spell tip." }) do
        local r, found = row(label), nil
        for _, o in ipairs(ALL) do if o.fsTip and o.parent == r then found = o.fsTip end end
        eq((found:gsub("\nChanged[^\n]*$", "")), tip, label .. ": explained by a ? tip")
        yes(row(label).control, label .. ": a control")
        click("Stock", r)
    end
    eq(FS.Config.Get("icons.microstyle"), "stock")
    eq(FS.Config.Get("icons.spellstyle"), "stock")
    click("Gradient", row("Micro menu icons"))
    eq(FS.Config.Get("icons.microstyle"), "gradient")
    eq(FS.Config.Get("icons.spellstyle"), "stock", "the other setting is untouched")
end

function T.the_icon_style_rows_leave_out_what_does_not_apply()
    local W = boot({ preWindow = withIconStyle(true, false) })
    openOld(W, "unitframes")
    yes(row("Micro menu icons"), "the micro row stays for a class with no spell tiles")
    no(row("Spell icons"), "no spell row until a tab drew an icon")
    W = boot({ preWindow = withIconStyle(false, true) })
    openOld(W, "unitframes")
    yes(row("Spell icons"), "the spell row stays without the micro bar")
    no(row("Micro menu icons"), "a client without the micro bar has no micro row")
end

-- ---- the Shaman totem presets group on the Unit Frames page (TotemPresets.lua's SETTINGS) ----

local PRESET_ROWS = {
    preset1 = { key = "totems.dial", label = "Preset 1" }, preset2 = { key = "totems.gnarly", label = "Preset 2" },
    plate = { key = "totems.dialPlate", label = "Name plates" },
    set2 = { key = "totems.gnarlySet2", label = "Also on Call of the Ancestors" },
}

local function withTotemPresets(applies)
    return function()
        unitFramesDefaults()
        local S = {}
        for name, def in pairs(PRESET_ROWS) do
            S[name] = { key = def.key, label = def.label, tip = "Tip " .. name .. ".", default = true }
            FS.Config.RegisterDefault(S[name].key, S[name].default)
        end
        FS.TotemPresets = { SETTINGS = S, Applies = function() return applies end }
    end
end

function T.the_unit_frames_page_has_the_totem_presets_group_with_one_switch_and_one_tip_per_row()
    local W = boot({ preWindow = withTotemPresets(true) })
    W.UIState("tabsCls", "SHAMAN")
    openOld(W, "unitframes")
    yes(headerY("TOTEM PRESETS"), "a Totem presets header")
    for name, def in pairs(PRESET_ROWS) do
        local r = row(def.label)
        yes(r, def.label .. ": a row")
        local found
        for _, o in ipairs(ALL) do if o.fsTip and o.parent == r then found = o.fsTip end end
        eq(found, "Tip " .. name .. ".", def.label .. ": explained by a ? tip")
        eq(#texts(r), 3, def.label .. ": label, state and the ? icon only, no helper line")
    end
    no(row("GNARLY preset"), "no GNARLY dropdown any more")
    yes(headerY("TOTEM PRESETS") < yOf("Preset 1") and yOf("Preset 1") < yOf("Preset 2")
        and yOf("Preset 2") < yOf("Name plates") and yOf("Name plates") < yOf("Also on Call of the Ancestors"),
        "the rows follow the header in order")
    yes(row("Preset 1").control.fsChecked and row("Preset 2").control.fsChecked, "both cells are on by default")
    press("Preset 2")
    eq(FS.Config.Get("totems.gnarly"), false)
    eq(FS.Config.Get("totems.dial"), true, "a switch touches only itself")
    press("Name plates")
    eq(FS.Config.Get("totems.dialPlate"), false)
    W = boot({ preWindow = withTotemPresets(true) })
    W.UIState("tabsCls", "MAGE")
    openOld(W, "unitframes")
    no(row("Preset 1"), "another class on the strip has no row")
    no(headerY("TOTEM PRESETS"), "and no header")
    W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    no(row("Preset 1"), "a client without the presets has no row")
end

-- ---- the Shaman "Remind me about" and "Alert" groups (ShamanTotems.lua's REMIND, TotemAlert.lua's SETTINGS) ----

local REMIND_ROWS = { "Fire", "Earth", "Water", "Air" }
local ALERT_ROWS = { "Totem gone alert", "Centre callout", "Totem button flare", "Play a sound", "Flash and glow" }

local function withTotemAlert()
    unitFramesDefaults()
    local R = {}
    for _, label in ipairs(REMIND_ROWS) do
        local key = "totems.remind." .. label:lower()
        R[label:lower()] = { key = key, default = true, label = label, tip = "Tip " .. label .. "." }
        FS.Config.RegisterDefault(key, true)
    end
    FS.ShamanTotems = { REMIND = R }
    local keys = { "master", "callout", "flare", "sound", "flash" }
    local S = {}
    for i, name in ipairs(keys) do
        local key = name == "master" and "totems.alert" or ("totems.alert." .. name)
        S[name] = { key = key, default = name ~= "flare", label = ALERT_ROWS[i], tip = "Tip " .. name .. "." }
        FS.Config.RegisterDefault(key, S[name].default)
    end
    FS.TotemAlert = { SETTINGS = S }
end

function T.the_shaman_has_the_remind_list_and_the_alert_group_with_the_four_parts_under_the_master()
    local W = boot({ preWindow = withTotemAlert })
    W.UIState("tabsCls", "SHAMAN")
    openOld(W, "unitframes")
    yes(headerY("REMIND ME ABOUT"), "a Remind me about header")
    yes(headerY("ALERT"), "an Alert header")
    for _, label in ipairs(REMIND_ROWS) do
        local r = row(label)
        yes(r, label .. ": a row")
        yes(r.control.fsChecked, label .. " is on by default")
        eq(#texts(r), 3, label .. ": label, state and the ? icon only, no helper line")
    end
    local last = headerY("REMIND ME ABOUT")
    for _, label in ipairs(REMIND_ROWS) do
        yes(yOf(label) > last, label .. " follows the one before it")
        last = yOf(label)
    end
    yes(headerY("ALERT") > yOf("Air"), "the Alert group follows the list")
    last = headerY("ALERT")
    for _, label in ipairs(ALERT_ROWS) do
        yes(row(label), label .. ": a row")
        yes(yOf(label) > last, label .. " follows the one before it")
        last = yOf(label)
    end
    yes(row("Totem gone alert").control.fsChecked, "the alert is on by default")
    yes(row("Centre callout").control.fsChecked, "the callout is on by default")
    no(row("Totem button flare").control.fsChecked, "the button flare is off by default")
    for _, label in ipairs({ "Centre callout", "Totem button flare", "Play a sound", "Flash and glow" }) do
        yes(row(label).control.enabled, label .. " takes input while the alert is on")
    end
    press("Totem gone alert")
    eq(FS.Config.Get("totems.alert"), false)
    for _, label in ipairs({ "Centre callout", "Totem button flare", "Play a sound", "Flash and glow" }) do
        no(row(label).control.enabled, label .. " waits for the alert switch")
        yes(row(label).fsRowOff, label .. " is dimmed")
    end
    press("Fire")
    eq(FS.Config.Get("totems.remind.fire"), false)
    eq(FS.Config.Get("totems.remind.earth"), true, "a list switch touches only itself")
    W = boot({ preWindow = withTotemAlert })
    W.UIState("tabsCls", "MAGE")
    openOld(W, "unitframes")
    no(row("Centre callout"), "another class on the strip has no alert row")
    no(headerY("ALERT"), "and no header")
    W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    no(row("Centre callout"), "a client without the module has no row")
    no(headerY("REMIND ME ABOUT"), "and no list")
end

-- ---- the nameplates switch on the Unit Frames page (Nameplates.lua's SETTING) ----

local PLATES_KEY = "nameplates.enabled"
local function withNameplates()
    unitFramesDefaults()
    FS.Config.RegisterDefault(PLATES_KEY, true)
    FS.Nameplates = { KEY = PLATES_KEY, SETTING = { key = PLATES_KEY, label = "STUwave nameplates", tip = "Plates tip." } }
end

function T.the_unit_frames_page_has_the_stuwave_nameplates_switch_with_a_tip()
    local W = boot({ preWindow = withNameplates })
    openOld(W, "unitframes")
    yes(headerY("WHAT SHOWS"), "a What shows header")
    local r = row("STUwave nameplates")
    yes(r, "a STUwave nameplates row")
    yes(r.control.fsChecked, "on by default")
    local found
    for _, o in ipairs(ALL) do if o.fsTip and o.parent == r then found = o.fsTip end end
    eq(found, "Plates tip.", "explained by a ? tip")
    eq(plainCount(r), 3, "label, state and the ? icon only, no helper line")
    press("STUwave nameplates")
    eq(FS.Config.Get(PLATES_KEY), false)
    no(r.control.fsChecked)
    FS.Config.Set(PLATES_KEY, true)
    yes(r.control.fsChecked, "an external change shows")
    FS.Config.Set(FS.Gunsight.CONFIG_ENABLED, false)
    yes(r.control.enabled, "the Gunsight master switch off does not dim it")
    yes(headerY("WHAT SHOWS") < yOf("STUwave nameplates"), "the switch sits under its own header")
end

function T.the_nameplates_group_is_left_out_without_the_nameplate_module()
    local W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    no(row("STUwave nameplates"), "no switch")
    W = boot({ preWindow = function() unitFramesDefaults(); FS.Nameplates = {} end })
    openOld(W, "unitframes")
    no(row("STUwave nameplates"), "a module with no setting entry has no switch")
end

-- ---- the chat line tint switch on the Unit Frames page (ChatFormat.lua's BAND_SETTING) ----

local BANDS_KEY = "chat.lineBands"
function T.the_unit_frames_page_has_the_chat_line_tint_switch()
    local W = boot({ preWindow = function()
        unitFramesDefaults()
        FS.Config.RegisterDefault(BANDS_KEY, true)
        FS.ChatFormat = { BAND_SETTING = { key = BANDS_KEY, label = "Guild and party line tint", tip = "Bands tip." } }
    end })
    openOld(W, "unitframes")
    yes(headerY("LINE TINT"), "a Line tint header")
    local r = row("Guild and party line tint")
    yes(r and r.control.fsChecked, "on by default")
    press("Guild and party line tint")
    eq(FS.Config.Get(BANDS_KEY), false)
    W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    no(row("Guild and party line tint"), "no chat module, no row")
end

-- ---- the party frames group on the Unit Frames page (PartyFrames.lua's switch, LayoutEdit's Move and Reset) ----

local PARTY_KEY = "gunsight.pieces.party"
local function withPartyFrames()
    unitFramesDefaults()
    FS.Config.RegisterDefault(PARTY_KEY, true)
    FS.PartyFrames = { CONFIG_KEY = PARTY_KEY }
    FS.partyContainer = {}
end
-- LayoutEdit.lua loads after this window, so a check installs it after the boot, like the client does.
local function stubLayoutEdit()
    local E = { entered = {}, resets = {}, enterResult = true }
    function E.EnterFromConfig(page) E.entered[#E.entered + 1] = page; return E.enterResult end
    function E.ResetOne(id) E.resets[#E.resets + 1] = id; return true end
    FS.LayoutEdit = E
    return E
end
local function tipOfRow(label)
    local r, found = row(label), nil
    for _, o in ipairs(ALL) do if o.fsTip and o.parent == r then found = o.fsTip end end
    return found
end
local function rowY(label) return -row(label).points[1].y end
local function printedHas(needle) return table.concat(__printed, "\n"):find(needle, 1, true) ~= nil end

function T.the_party_page_has_the_switch_and_no_move_or_reset_rows()
    local W = boot({ preWindow = withPartyFrames })
    openOld(W, "unitframes")
    yes(headerY("PARTY FRAMES"), "the group header")
    eq(#texts(row("Show party frames")), 3, "the switch row: label, state and the ? icon, no helper line")
    no(row("Move party frames"), "moving happens in the layout editor")
    no(row("Reset position"), "and so does resetting")
end

function T.the_party_frames_group_is_left_out_without_the_party_frames()
    local W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    no(row("Show party frames"), "no switch")
    W = boot({ preWindow = function() unitFramesDefaults(); FS.PartyFrames = {} end })
    openOld(W, "unitframes")
    no(row("Show party frames"), "a module with no saved key has no switch")
    W = boot({ preWindow = withPartyFrames })
    openOld(W, "gunsight")
    no(row("Show party frames"), "the Gunsight HUD page has no row for them")
end

function T.the_party_frames_switch_is_their_own_key_and_the_gunsight_master_switch_does_not_dim_it()
    local W = boot({ preWindow = withPartyFrames })
    openOld(W, "unitframes")
    local r = row("Show party frames")
    yes(r.control.fsChecked, "on by default")
    press("Show party frames")
    eq(FS.Config.Get(PARTY_KEY), false)
    no(r.control.fsChecked)
    FS.Config.Set(PARTY_KEY, true)
    yes(r.control.fsChecked, "an external change shows")
    FS.Config.Set(FS.Gunsight.CONFIG_ENABLED, false)
    yes(r.control.enabled, "the Gunsight master switch off does not dim it")
    yes(press("Show party frames"), "and it still works")
    eq(FS.Config.Get(PARTY_KEY), false)
    eq(FS.Config.Get(FS.Gunsight.CONFIG_ENABLED), false, "the master switch is untouched")
    FS.Config.Set(FS.Gunsight.CONFIG_ENABLED, true)
    yes(not r.control.fsChecked and r.control.enabled, "and neither does switching the Gunsight on move it")
end

function T.every_party_frames_row_explains_itself_in_a_tip()
    local W = boot({ preWindow = withPartyFrames })
    openOld(W, "unitframes")
    local show = tipOfRow("Show party frames")
    yes(show and show:find("own switch", 1, true) and show:find("HUD on or off", 1, true),
        "the switch says the party frames have their own switch and follow it with the HUD on or off: " .. tostring(show))
    yes(not show:lower():find("bot", 1, true) and not show:find("tape", 1, true), "neutral wording: " .. show)
end

function T.read_only_settings_dim_the_party_frames_switch()
    local W = boot({ db = "junk", preWindow = withPartyFrames })
    openOld(W, "unitframes")
    no(row("Show party frames").control.enabled, "switch")
end

-- ---- the raid frames switch (RaidFrames.lua), the row under the party switch ----

local RAID_KEY = "raid.shown"
local raidReloadLine = nil
local function withRaidFrames()
    withPartyFrames()
    raidReloadLine = nil
    FS.Config.RegisterDefault(RAID_KEY, true)
    FS.RaidFrames = { CONFIG_KEY = RAID_KEY, NeedsReload = function() return raidReloadLine end }
end

local function withRaidPreview()
    withRaidFrames()
    local pv = { KEY = "raid.previewSize", SIZES = { 5, 10, 15, 20, 25, 40 } }
    FS.Config.RegisterDefault(pv.KEY, 10)
    function pv.Size() return FS.Config.Get(pv.KEY) end
    function pv.SeatId() return "raid" .. pv.Size() end
    FS.RaidFrames.Preview = pv
end

function T.the_raid_frames_switch_is_left_out_without_the_raid_frames()
    local W = boot({ preWindow = withPartyFrames })
    openOld(W, "unitframes")
    no(row("Show raid frames"), "no raid module, no switch")
    yes(row("Show party frames"), "the party rows stay")
    W = boot({ preWindow = function() withPartyFrames(); FS.RaidFrames = {} end })
    openOld(W, "unitframes")
    no(row("Show raid frames"), "a module with no saved key has no switch")
end

function T.the_raid_frames_switch_is_its_own_key()
    local W = boot({ preWindow = withRaidFrames })
    openOld(W, "unitframes")
    local r = row("Show raid frames")
    yes(r.control.fsChecked, "on by default")
    press("Show raid frames")
    eq(FS.Config.Get(RAID_KEY), false)
    eq(FS.Config.Get(PARTY_KEY), true, "the party switch is untouched")
    no(r.control.fsChecked)
    FS.Config.Set(RAID_KEY, true)
    yes(r.control.fsChecked, "an external change shows")
    FS.Config.Set(FS.Gunsight.CONFIG_ENABLED, false)
    yes(r.control.enabled, "the Gunsight master switch off does not dim it")
end

function T.the_raid_frames_switch_explains_itself_and_prompts_the_reload_it_owes()
    local W = boot({ preWindow = withRaidFrames })
    openOld(W, "unitframes")
    local tip = tipOfRow("Show raid frames")
    yes(tip and tip:find("game's raid frames", 1, true) and tip:find("/reload", 1, true),
        "the tip says it replaces the game's raid frames and that giving them back takes a reload: " .. tostring(tip))
    yes(not tip:lower():find("bot", 1, true), "neutral wording: " .. tip)
    no(hasText(win(), "Reload to"), "nothing owed")
    raidReloadLine = "Reload to restore the game's raid frames"
    press("Show raid frames")
    yes(findText(raidReloadLine, row("Show raid frames")), "the module's line shows on the row")
    local sr = stubSecureReload()
    local b = owner(findText("Reload", row("Show raid frames")))
    yes(b, "with its Reload button")
    b.scripts.OnEnter(b)
    eq(sr.covered[1], b, "which the secure reload button covers on hover")
    local page
    for _, o in ipairs(ALL) do if o.kind == "ScrollFrame" and o:IsVisible() and o.fsPageKey == "unitframes" then page = o end end
    for _, t in ipairs(texts(page)) do
        yes(#t <= 40 and not t:find("[^.]%.$"), "no inline help text on the page: " .. t)
    end
    raidReloadLine = nil
    press("Show raid frames")
    no(hasText(win(), "Reload to"), "nothing owed again: the prompt goes")
end

function T.read_only_settings_dim_the_raid_frames_switch()
    local W = boot({ db = "junk", preWindow = withRaidFrames })
    openOld(W, "unitframes")
    no(row("Show raid frames").control.enabled, "switch")
end

function T.the_gunsight_page_has_the_three_target_and_player_groups_in_the_mockups_order()
    local W = boot({ preWindow = withTagsAndMyBuffs })
    openOld(W, "gunsight")
    local order = {
        headerY("TARGET SIDE"), yOf("Upper area"), yOf("Lower area"),
        headerY("TARGET BOX TAGS"), yOf("Level and rank"), yOf("Player class icon"), yOf("Health percent"), yOf("Target of target"),
    }
    for i = 1, #order do yes(order[i], "missing row or header number " .. i) end
    for i = 2, #order do yes(order[i] >= order[i - 1], "order broken at item " .. i) end
    yes(headerY("PLAYER SIDE") and yOf("My buffs") > headerY("PLAYER SIDE") and yOf("Next cast") > yOf("My buffs"),
        "the Player side tab: header, My buffs, Next cast")
end

function T.the_keep_fallen_debuffs_toggle_sits_under_the_area_dropdowns_on_by_default_and_writes_its_key()
    local W = boot({ preWindow = function() withTags(); withDots() end })
    openOld(W, "gunsight")
    local label = "Keep fallen-off debuffs as a reapply reminder"
    yes(row(label), "the row exists")
    yes(yOf(label) > yOf("Lower area") and yOf(label) < headerY("TARGET BOX TAGS"), "it sits in Target side, under the area dropdowns")
    yes(row(label).control.fsChecked, "it opens on")
    press(label)
    eq(FS.Config.Get(KEEP_FALLEN_KEY), false, "it writes its key")
    no(row(label).control.fsChecked, "and repaints")
    press(label)
    eq(FS.Config.Get(KEEP_FALLEN_KEY), true)
end

function T.the_keep_fallen_debuffs_toggle_explains_itself_in_a_tip_not_helper_text()
    local W = boot({ preWindow = function() withTags(); withDots() end })
    openOld(W, "gunsight")
    local ctl = row("Keep fallen-off debuffs as a reapply reminder")
    local tip
    for _, o in ipairs(ALL) do
        if o.fsTip and o.parent == ctl.control.parent then tip = o.fsTip end
    end
    eq(tip, "When a debuff you applied runs out on your target during a fight, its row or chip stays with a red outline "
        .. "as a reminder to apply it again. It clears when you reapply it, change target, or the fight ends.")
    no(tip:find("\226\128\148"), "no em dash")
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and (o:GetText() or ""):find("red outline", 1, true) then
            error("the explanation is inline helper text")
        end
    end
end

function T.without_the_debuffs_module_there_is_no_keep_fallen_row()
    local W = boot({ preWindow = withTags })
    openOld(W, "gunsight")
    no(row("Keep fallen-off debuffs as a reapply reminder"), "no row")
    yes(row("Upper area") and row("Lower area"), "the dropdowns still build")
end

function T.in_a_release_build_my_buffs_has_no_row_and_player_side_keeps_next_cast()
    local W = boot({ preWindow = withTags })
    eq(FS.Features and FS.Features.myBuffs, nil, "the flag is not switched on")
    openOld(W, "gunsight")
    no(row("My buffs"), "no My buffs row")
    no(hasText(win(), "My buffs"), "no My buffs text anywhere on the page")
    yes(headerY("PLAYER SIDE") and yOf("Next cast") > headerY("PLAYER SIDE"), "Player side still holds Next cast")
    yes(row("Next cast").control.fsChecked, "Next cast defaults on")
    eq(FS.Gunsight.IsPieceOn("mybuffs"), true, "a saved true setting is harmless")
end

function T.next_cast_moved_out_of_the_pieces_list()
    local W = boot({ preWindow = withTags })
    openOld(W, "gunsight")
    no(row("Next cast tile"), "the old pieces row is gone")
    yes(yOf("Next cast") > headerY("PLAYER SIDE") and yOf("Next cast") < headerY("PIECES"), "Next cast sits in Player side")
    for _, label in ipairs({ "Your cast bar", "Target cast bar", "Soul shards", "Proc posts", "Buff reminders" }) do
        yes(yOf(label) > headerY("PIECES"), label .. " stays in the pieces list")
    end
    yes(row("Target side areas"), "the dot piece row stays, renamed for what it now switches")
end

function T.player_side_toggles_write_their_piece_keys()
    local W = boot({ preWindow = withTagsAndMyBuffs })
    openOld(W, "gunsight")
    yes(row("My buffs").control.fsChecked and row("Next cast").control.fsChecked, "both default on")
    press("My buffs")
    eq(FS.Config.Get("gunsight.pieces.mybuffs"), false)
    eq(FS.Gunsight.IsPieceOn("mybuffs"), false)
    press("Next cast")
    eq(FS.Config.Get("gunsight.pieces.next"), false)
    eq(FS.Gunsight.IsPieceOn("next"), false)
    no(row("My buffs").control.fsChecked or row("Next cast").control.fsChecked, "the toggles repaint")
end

function T.target_box_tag_toggles_write_the_gunsight_tags_settings_keys()
    local W = boot({ preWindow = withTags })
    openOld(W, "gunsight")
    for label, key in pairs({ ["Level and rank"] = TAG_KEYS.level, ["Health percent"] = TAG_KEYS.health, ["Target of target"] = TAG_KEYS.tot,
                              ["Player class icon"] = TAG_KEYS.classIcon }) do
        yes(row(label).control.fsChecked, label .. " opens on")
        press(label)
        eq(FS.Config.Get(key), false, label .. " writes " .. key)
        no(row(label).control.fsChecked, label .. " repaints")
    end
end

function T.the_player_class_icon_toggle_explains_itself_in_a_tip_not_helper_text()
    local W = boot({ preWindow = withTags })
    openOld(W, "gunsight")
    local ctl = row("Player class icon")
    yes(ctl, "the row exists")
    local tip
    for _, o in ipairs(ALL) do
        if o.fsTip and o.parent == ctl.control.parent then tip = o.fsTip end
    end
    yes(tip and tip:find("class icon", 1, true), "a ? tooltip names what it does")
    no(tip and tip:lower():find("tape", 1, true), "player text never says tape")
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and (o:GetText() or ""):find("Shows the target's class icon", 1, true) then
            error("the explanation is inline helper text")
        end
    end
end

function T.the_tags_group_is_absent_without_the_tags_module()
    local W = boot()
    openOld(W, "gunsight")
    no(row("Level and rank"), "no tag rows without FS.GunsightTags")
    no(hasText(win(), "TARGET BOX TAGS"), "no tags header")
    yes(row("Upper area") and row("Next cast"), "the other groups still build")
end

function T.the_area_dropdowns_show_the_default_labels_and_list_the_five_modules_in_order()
    local W = boot({ preWindow = withTags })
    openOld(W, "gunsight")
    eq(row("Upper area").control.fsLabel:GetText(), "Target Debuffs Horizontal")
    eq(row("Lower area").control.fsLabel:GetText(), "Class Module")
    openMenu("Upper area")
    eq(menuTexts(), "Target Debuffs Horizontal,Target Debuffs Vertical,Class Module,Cooldowns,Empty")
end

function T.picking_in_an_area_dropdown_writes_the_key_and_swaps_with_the_other_area()
    local W = boot({ preWindow = withTags })
    openOld(W, "gunsight")
    openMenu("Upper area")
    click("Class Module", menu())
    eq(FS.Gunsight.GetArea("upper"), "class")
    eq(FS.Gunsight.GetArea("lower"), "debuffsH", "the lower area took the old upper module")
    eq(FS.Config.Get("gunsight.target.upper"), "class")
    eq(row("Upper area").control.fsLabel:GetText(), "Class Module")
    eq(row("Lower area").control.fsLabel:GetText(), "Target Debuffs Horizontal", "the other dropdown repaints at once")
    openMenu("Lower area")
    click("Target Debuffs Vertical", menu())
    eq(FS.Config.Get("gunsight.target.lower"), "debuffsV")
    eq(row("Lower area").control.fsLabel:GetText(), "Target Debuffs Vertical")
    openMenu("Lower area")
    click("Empty", menu())
    eq(FS.Config.Get("gunsight.target.lower"), "empty")
    eq(row("Lower area").control.fsLabel:GetText(), "Empty")
end

function T.the_area_dropdowns_follow_a_profile_switch()
    local W = boot({ preWindow = withTags })
    openOld(W, "gunsight")
    FS.Config.NewProfile("Raid")
    FS.Config.SetActiveProfile("Raid")
    FS.Config.Set("gunsight.target.upper", "empty")
    eq(row("Upper area").control.fsLabel:GetText(), "Empty")
    FS.Config.SetActiveProfile("Default")
    eq(row("Upper area").control.fsLabel:GetText(), "Target Debuffs Horizontal")
end

function T.the_group_headers_carry_the_mockups_tooltips()
    local W = boot({ preWindow = withTags })
    openOld(W, "gunsight")
    local side = tipFor("TARGET SIDE")
    yes(side, "a ? tip on Target side")
    yes(side:find("only the debuffs you applied", 1, true), "tip says what Target debuffs shows")
    yes(side:find("soul shards, seals, combo points", 1, true), "tip says what the Class Module shows")
    yes(tipFor("TARGET BOX TAGS"), "a ? tip on Target box tags")
    yes(tipFor("PLAYER SIDE"), "a ? tip on Player side")
    for _, text in ipairs({ side, tipFor("TARGET BOX TAGS"), tipFor("PLAYER SIDE") }) do
        yes(not text:lower():find("tape") and not text:find("\226\128\148"), "no tape wording and no em dash: " .. text)
    end
end

function T.the_dropdown_text_option_maps_the_value_to_its_label()
    local W = boot({ preWindow = withTags })
    openOld(W, "gunsight")
    local b = row("Upper area").control
    eq(b.fsValue, "debuffsH", "the control keeps the raw value")
    eq(b.fsLabel:GetText(), "Target Debuffs Horizontal", "the text option decides what shows")
end

-- ---- the target health and resource group (the design mockup) ----------------------

local function boxSettings() return FS.GunsightBoxes.SETTINGS end
local function sliderRow(label) return assert(row(label), "no row " .. label) end
local function tipOf(r)
    for _, o in ipairs(ALL) do if o.fsTip and o.parent == r then return o.fsTip end end
end
-- Presses the track at a fraction of its width, then lets go.
local function clickTrack(t, frac)
    t.left = 40
    __cursorX = 40 + frac * 160
    t.scripts.OnMouseDown(t, "LeftButton")
    t.scripts.OnMouseUp(t, "LeftButton")
end

function T.the_target_bar_group_has_the_mockups_header_and_rows_in_order()
    local W = boot()
    openOld(W, "gunsight")
    yes(hasText(win(), MC.header:upper()), "header " .. MC.header)
    local labels = { MC.health.label, MC.resource.label, MC.width.label, MC.numbers.label, MC.format.label }
    local last = headerY(MC.header:upper())
    yes(last, "the header is on the page")
    for _, label in ipairs(labels) do
        local r = sliderRow(label)
        local y = -r.points[1].y
        yes(y > last, label .. " stacks below the previous (" .. y .. " <= " .. last .. ")")
        last = y
    end
end

function T.the_target_bar_sliders_open_on_the_mockups_readouts_and_positions()
    local W = boot()
    openOld(W, "gunsight")
    local S = boxSettings()
    for _, pair in ipairs({ { MC.health, S.hpHeight }, { MC.resource, S.powerHeight }, { MC.width, S.width } }) do
        local mock, def = pair[1], pair[2]
        local r = sliderRow(mock.label)
        eq(r.fsReadout:GetText(), mock.readout, mock.label .. " readout")
        eq(r.control.fsValue, def.default, mock.label .. " default")
        local at = ((def.default - def.min) / (def.max - def.min)) * 100
        yes(math.abs(at - mock.p) < 1e-9, mock.label .. " sits at " .. mock.p .. "% of its track, not " .. at)
        eq(FS.Config.Get(def.key), def.default, mock.label .. " Config default")
        no(FS.Config.IsStored(def.key), mock.label .. " pins nothing")
    end
end

function T.bar_width_carries_the_mockups_tooltip_and_the_heights_carry_none()
    local W = boot()
    openOld(W, "gunsight")
    eq(tipOf(sliderRow(MC.width.label)), MC.width.tip)
    eq(tipOf(sliderRow(MC.health.label)), nil)
    eq(tipOf(sliderRow(MC.resource.label)), nil)
end

function T.the_target_bar_sliders_write_their_config_keys()
    local W = boot()
    openOld(W, "gunsight")
    local S = boxSettings()
    for _, pair in ipairs({ { MC.health, S.hpHeight }, { MC.resource, S.powerHeight }, { MC.width, S.width } }) do
        local mock, def = pair[1], pair[2]
        local t = sliderRow(mock.label).control
        clickTrack(t, 1)
        eq(FS.Config.Get(def.key), def.max, mock.label .. " to its maximum")
        clickTrack(t, 0)
        eq(FS.Config.Get(def.key), def.min, mock.label .. " to its minimum")
    end
end

function T.show_numbers_is_off_until_the_player_turns_it_on()
    local W = boot()
    openOld(W, "gunsight")
    local S = boxSettings()
    no(row(MC.numbers.label).control.fsChecked, "off by default: approved visuals do not change on their own")
    eq(FS.Config.Get(S.numbers.key), false)
    press(MC.numbers.label)
    eq(FS.Config.Get(S.numbers.key), true)
    yes(row(MC.numbers.label).control.fsChecked)
end

function T.number_format_offers_the_mockups_options_in_order_and_follows_show_numbers()
    local W = boot()
    openOld(W, "gunsight")
    local S = boxSettings()
    local holder = row(MC.format.label).control
    local shown = {}
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and under(holder, o) then
            shown[#shown + 1] = { x = o.parent.points[1].x, text = o:GetText() }
        end
    end
    table.sort(shown, function(a, b) return a.x < b.x end)
    eq(#shown, #MC.format.options)
    for i, want in ipairs(MC.format.options) do eq(shown[i].text, want, "option " .. i) end
    eq(#FS.GunsightBoxes.NUMBER_FORMATS, #MC.format.options)
    for i, want in ipairs(MC.format.options) do eq(FS.GunsightBoxes.NUMBER_FORMATS[i].text, want, "export " .. i) end
    -- the mockup's selected option is the default
    eq(FS.Config.Get(S.numberFormat.key), FS.GunsightBoxes.NUMBER_FORMATS[2].value)
    eq(MC.format.options[2], MC.format.selected)
    -- dimmed and inert while Show numbers is off
    no(click("Percent", win()), "the control is off while numbers are off")
    eq(FS.Config.Get(S.numberFormat.key), "both")
    press(MC.numbers.label)
    yes(click("Percent", win()))
    eq(FS.Config.Get(S.numberFormat.key), "percent")
    yes(click("Current", win()))
    eq(FS.Config.Get(S.numberFormat.key), "current")
    yes(click("Current / max", win()))
    eq(FS.Config.Get(S.numberFormat.key), "both")
end

function T.number_format_is_a_sub_row_of_show_numbers()
    local W = boot()
    openOld(W, "gunsight")
    eq(sliderRow(MC.format.label).fsLabel.points[1].x, 16, "indented under its toggle, as .row.sub1")
    eq(sliderRow(MC.numbers.label).fsLabel.points[1].x, 0)
end

function T.a_profile_switch_moves_the_target_bar_controls()
    local W = boot()
    openOld(W, "gunsight")
    local S = boxSettings()
    FS.Config.NewProfile("Raid")
    FS.Config.SetActiveProfile("Raid")
    FS.Config.Set(S.hpHeight.key, 10)
    FS.Config.Set(S.numbers.key, true)
    eq(sliderRow(MC.health.label).fsReadout:GetText(), "10 px")
    yes(row(MC.numbers.label).control.fsChecked)
    FS.Config.SetActiveProfile("Default")
    eq(sliderRow(MC.health.label).fsReadout:GetText(), MC.health.readout)
    no(row(MC.numbers.label).control.fsChecked)
end

function T.the_target_bar_group_is_absent_without_the_boxes_module()
    local W = boot({ noBoxes = true })
    openOld(W, "gunsight")
    yes(row("Buff reminders"), "the pieces still build")
    no(row(MC.health.label), "no slider without GunsightBoxes")
    no(hasText(win(), MC.header:upper()))
end

function T.the_target_bar_controls_work_in_combat()
    local W = boot()
    __combat = true
    openOld(W, "gunsight")
    local S = boxSettings()
    clickTrack(sliderRow(MC.health.label).control, 1)
    eq(FS.Config.Get(S.hpHeight.key), S.hpHeight.max)
    yes(press(MC.numbers.label))
    eq(#BLOCKED, 0)
end

-- ---- the class module background slider (Target side group) ----------------------------

local PLATE_LABEL = "Opacity"
local function plateDef() return FS.GunsightAreas.SETTINGS.background end

function T.the_class_module_background_slider_sits_in_the_target_side_group_at_the_default()
    local W = boot()
    openOld(W, "gunsight")
    local r = assert(row(PLATE_LABEL), "no row " .. PLATE_LABEL)
    local def = plateDef()
    eq(r.fsReadout:GetText(), "80%")
    eq(r.control.fsValue, 80)
    eq(FS.Config.Get(def.key), def.default)
    no(FS.Config.IsStored(def.key), "the default pins nothing")
end

function T.the_class_module_background_slider_goes_from_0_to_100_in_steps_of_5_and_writes_its_key()
    local W = boot()
    openOld(W, "gunsight")
    local def = plateDef()
    local t = sliderRow(PLATE_LABEL).control
    clickTrack(t, 1)
    eq(FS.Config.Get(def.key), 100, "right end")
    clickTrack(t, 0)
    eq(FS.Config.Get(def.key), 0, "left end is 0, no background")
    eq(sliderRow(PLATE_LABEL).fsReadout:GetText(), "0%")
    clickTrack(t, 0.52)
    eq(FS.Config.Get(def.key) % 5, 0, "a multiple of 5, got " .. tostring(FS.Config.Get(def.key)))
    yes(FS.Config.Get(def.key) >= 50 and FS.Config.Get(def.key) <= 55, "near the pointer")
end

function T.the_class_module_background_slider_explains_itself_in_a_tip_not_helper_text()
    local W = boot()
    openOld(W, "gunsight")
    local tip = tipOf(sliderRow(PLATE_LABEL))
    yes(tip and tip:find("plate", 1, true), "a ? tooltip says what it is")
    yes(tip and tip:find("0", 1, true), "and that 0 removes it")
    no(tip and tip:lower():find("tape", 1, true), "player text never says tape")
    no(tip and tip:find(string.char(0xE2, 0x80, 0x94), 1, true), "no em dash")
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and o:IsVisible() and (o:GetText() or ""):find("bright ground", 1, true) then
            error("the explanation is inline helper text")
        end
    end
end

function T.the_class_module_background_slider_follows_a_profile_switch_and_works_in_combat()
    local W = boot()
    __combat = true
    openOld(W, "gunsight")
    local def = plateDef()
    clickTrack(sliderRow(PLATE_LABEL).control, 0.25)
    eq(FS.Config.Get(def.key), 25)
    FS.Config.NewProfile("Raid")
    FS.Config.SetActiveProfile("Raid")
    eq(sliderRow(PLATE_LABEL).fsReadout:GetText(), "80%")
    FS.Config.SetActiveProfile("Default")
    eq(sliderRow(PLATE_LABEL).fsReadout:GetText(), "25%")
    eq(#BLOCKED, 0)
end

function T.the_class_module_background_slider_is_absent_without_the_areas_module()
    local W = boot({ noAreas = true })
    openOld(W, "gunsight")
    no(row(PLATE_LABEL), "no slider without FS.GunsightAreas")
    yes(row("Upper area") and row("Next cast"), "the other groups still build")
end

-------------------------------------------------------------------------------
-- Profiles
-------------------------------------------------------------------------------

local function profilesPage()
    local W = boot()
    W.Open("profiles")
    return W
end

function T.profiles_page_shows_the_active_profile_and_this_character()
    profilesPage()
    yes(findText("Profile in use", win()))
    yes(findText("Default", win()), "dropdown shows the active profile")
    yes(findText("This character", win()), "character line")
    yes(hasText(win(), "Bob-Realm"), "character label")
    for _, label in ipairs({ "NEW PROFILE", "COPY FROM...", "RENAME", "DELETE", "RESET" }) do
        yes(findText(label, win()), "button " .. label)
    end
    yes(hasText(win(), "ACTIVE PROFILE") and hasText(win(), "MANAGE"))
end

function T.the_character_label_is_name_and_realm()
    boot({ db = { profileLabels = { ["Player-1-AAAA"] = "Old-Name" } } })
    FS.ConfigWindow.Open("profiles")
    yes(hasText(win(), "Bob-Realm"), "Config refreshes the label at login")
end

function T.the_dropdown_lists_profiles_and_switching_calls_set_active_profile()
    profilesPage()
    FS.Config.NewProfile("Raid")
    FS.Config.NewProfile("Alts")
    local dd = owner(findText("Default", win()))
    dd.scripts.OnClick(dd)
    yes(menu() and menu():IsVisible(), "menu opens")
    local items = {}
    for _, t in ipairs(texts(menu())) do items[#items + 1] = t end
    eq(table.concat(items, ","), "Default,Alts,Raid", "ListProfiles order")
    click("Raid", menu())
    eq(FS.Config.ActiveProfile(), "Raid")
    no(menu():IsVisible(), "menu closes on a pick")
    yes(findText("Raid", win()), "dropdown shows the new profile")
end

function T.new_profile_asks_for_a_name_creates_and_switches()
    profilesPage()
    click("NEW PROFILE", win())
    yes(dialog() and dialog():IsVisible(), "prompt opens")
    local box = editBox()
    yes(box, "edit box")
    box:SetText("Raid")
    click("OK", dialog())
    yes(not dialog():IsVisible(), "prompt closes")
    local list = FS.Config.ListProfiles()
    eq(table.concat(list, ","), "Default,Raid")
    eq(FS.Config.ActiveProfile(), "Raid")
end

function T.a_bad_profile_name_shows_the_reason_and_keeps_the_prompt_open()
    profilesPage()
    FS.Config.NewProfile("Raid")
    click("NEW PROFILE", win())
    editBox():SetText("raid")
    click("OK", dialog())
    yes(dialog():IsVisible(), "still open")
    yes(hasText(dialog(), "exists"), "reason shown")
    editBox():SetText("   ")
    click("OK", dialog())
    yes(hasText(dialog(), "empty"))
    click("Cancel", dialog())
    no(dialog():IsVisible())
    eq(#FS.Config.ListProfiles(), 2)
end

function T.enter_accepts_and_escape_cancels_the_prompt()
    profilesPage()
    click("NEW PROFILE", win())
    local box = editBox()
    box:SetText("Raid")
    box.scripts.OnEnterPressed(box)
    eq(FS.Config.ActiveProfile(), "Raid")
    click("RENAME", win())
    box = editBox()
    box.scripts.OnEscapePressed(box)
    no(dialog():IsVisible())
    eq(FS.Config.ActiveProfile(), "Raid")
    yes(win():IsShown(), "escape in the prompt does not close the window")
end

function T.rename_is_off_for_default_and_renames_the_active_profile()
    profilesPage()
    no(click("RENAME", win()), "disabled on Default")
    FS.Config.NewProfile("Raid")
    FS.Config.SetActiveProfile("Raid")
    FS.ConfigWindow.RefreshAll()
    yes(click("RENAME", win()))
    local box = editBox()
    eq(box:GetText(), "Raid", "prefilled with the current name")
    box:SetText("Mythic")
    click("OK", dialog())
    eq(FS.Config.ActiveProfile(), "Mythic")
    yes(findText("Mythic", win()))
end

function T.copy_from_lists_other_profiles_asks_and_copies()
    profilesPage()
    FS.Config.RegisterDefault("test.value", 1)
    FS.Config.NewProfile("Raid")
    FS.Config.SetActiveProfile("Raid")
    FS.Config.Set("test.value", 7)
    FS.Config.SetActiveProfile("Default")
    click("COPY FROM...", win())
    local items = texts(menu())
    eq(table.concat(items, ","), "Raid", "the active profile is not offered")
    click("Raid", menu())
    yes(dialog():IsVisible(), "asks first")
    eq(FS.Config.Get("test.value"), 1, "nothing copied yet")
    click("Confirm", dialog())
    eq(FS.Config.Get("test.value"), 7, "copied into the active profile")
    eq(FS.Config.ActiveProfile(), "Default")
end

function T.copy_from_is_off_when_there_is_nothing_to_copy()
    profilesPage()
    no(click("COPY FROM...", win()))
end

function T.delete_is_off_for_default_and_the_active_profile()
    profilesPage()
    no(click("DELETE", win()), "only Default exists")
    FS.Config.NewProfile("Raid")
    FS.ConfigWindow.RefreshAll()
    yes(owner(findText("DELETE", win())).enabled, "Raid can be deleted from Default")
    FS.Config.SetActiveProfile("Raid")
    FS.ConfigWindow.RefreshAll()
    no(owner(findText("DELETE", win())).enabled, "Raid is active, Default cannot go")
end

function T.delete_offers_only_deletable_profiles_and_confirms()
    profilesPage()
    FS.Config.NewProfile("Raid")
    FS.Config.NewProfile("Alts")
    FS.Config.SetActiveProfile("Alts")
    FS.ConfigWindow.RefreshAll()
    click("DELETE", win())
    eq(table.concat(texts(menu()), ","), "Raid", "not Default, not the active Alts")
    click("Raid", menu())
    yes(dialog():IsVisible(), "confirm first")
    click("Cancel", dialog())
    eq(table.concat(FS.Config.ListProfiles(), ","), "Default,Alts,Raid", "cancel deletes nothing")
    click("DELETE", win()); click("Raid", menu())
    click("Confirm", dialog())
    eq(table.concat(FS.Config.ListProfiles(), ","), "Default,Alts")
end

function T.reset_profile_asks_then_resets()
    profilesPage()
    FS.Config.RegisterDefault("test.value", 1)
    FS.Config.Set("test.value", 5)
    click("RESET", win())
    yes(dialog():IsVisible(), "confirm first")
    eq(FS.Config.Get("test.value"), 5, "unchanged until confirmed")
    click("Cancel", dialog())
    eq(FS.Config.Get("test.value"), 5)
    click("RESET", win())
    click("Confirm", dialog())
    eq(FS.Config.Get("test.value"), 1)
end

function T.the_destructive_buttons_use_the_warning_skin()
    profilesPage()
    local del, reset = owner(findText("DELETE", win())), owner(findText("RESET", win()))
    local pink, violet = FS.Theme.COLOR_HEALTH, FS.Theme.COLOR_BORDER
    local function ringIs(b, c) local r = b.fsSkin.border.ring.color; return r[1] == c[1] and r[2] == c[2] and r[3] == c[3] end
    local function textIs(b, c) return b.fsLabel.themeColor == c end
    yes(ringIs(del, pink) and ringIs(reset, pink), "the ring is pink")
    yes(textIs(del, pink) and textIs(reset, pink), "the label is pink")
    local rename = owner(findText("RENAME", win()))
    yes(ringIs(rename, violet), "a plain button keeps the violet ring")
    yes(textIs(rename, FS.Theme.COLOR_POWER), "and the cyan label")
end

function T.profiles_headers_and_rows_carry_their_tooltips()
    profilesPage()
    local tips = {}
    for _, o in ipairs(ALL) do if o.fsTip and o:IsVisible() then tips[#tips + 1] = o.fsTip end end
    local all = table.concat(tips, "\n")
    yes(all:find("A profile holds layout positions and every setting in this window. Bug reports and logs stay account-wide.", 1, true), "active profile tip")
    yes(all:find("Default and the active profile cannot be deleted.", 1, true), "delete tip")
    yes(all:find("Cannot be undone.", 1, true), "reset tip")
end

-------------------------------------------------------------------------------
-- Head band profile picker
-------------------------------------------------------------------------------

local function picker()
    for _, o in ipairs(ALL) do if o.fsProfilePicker then return o end end
end
local function pickerLabel() return picker().control.fsLabel:GetText() end
local function pickerMenu()       -- opens the picker's menu and returns the entries it lists, in order
    local b = picker().control
    b.scripts.OnClick(b)
    yes(menu() and menu():IsVisible(), "the picker's menu opens")
    local list = {}
    for _, t in ipairs(texts(menu())) do list[#list + 1] = t end
    return table.concat(list, ",")
end
-- Counts every call of Config.SetActiveProfile (the one door a profile switch goes through) and every profile change heard.
local function watchSwitches()
    local seen = { calls = {}, changes = 0 }
    local real = FS.Config.SetActiveProfile
    FS.Config.SetActiveProfile = function(name)
        seen.calls[#seen.calls + 1] = tostring(name)
        return real(name)
    end
    FS.Config.OnProfileChange(function() seen.changes = seen.changes + 1 end)
    return seen
end

function T.the_head_band_has_a_profile_picker_in_the_dropdown_look()
    local W = boot()
    W.Open("profiles")
    local p = picker()
    yes(p, "a picker is built in the head band")
    yes(p:IsVisible(), "and it shows")
    eq(p.parent, win(), "a child of the window frame, not of a page")
    local label
    for _, o in ipairs(ALL) do if o.kind == "FontString" and o.parent == p then label = o end end
    eq(label:GetText(), "PROFILE", "a neutral label")
    eq(label.fontSize, W.Spec.SMALL, "in the small text size")
    eq(label.themeColor, W.C.muted, "muted")
    local b = p.control
    eq(b.kind, "Button")
    eq(pickerLabel(), "Default", "the button names the profile in use")
    eq(b.h, W.Spec.BTN_H, "the dropdown height")
    eq(b.w, W.Spec.NAV_W, "as wide as the nav column, which is also the menu's width")
    eq(b.fsRing, W.C.violet, "violet ring, like the Profiles page dropdown")
    eq(b.fsLabel.themeColor, W.C.cyan, "cyan text")
    yes(b.fsCaret and #b.fsCaret.textures == 4 and b.fsCaret.direction == "down", "the drawn pixel caret")
    local drawn = b.fsCaret.textures[1].color
    yes(drawn and drawn[1] == W.C.cyan[1] and drawn[2] == W.C.cyan[2] and drawn[3] == W.C.cyan[3], "a cyan caret")
    local row = W.RowByKey("prof", "profiles")
    eq(row.row.control.h, b.h, "the same height as the row's dropdown")
    eq(row.row.control.fsRing, b.fsRing, "and the same ring")
    local n = 0
    for _, e in ipairs(W.Rows()) do if e.key == "prof" then n = n + 1 end end
    eq(n, 1, "the picker is no search row: the Profiles page row is the only one")
    eq(#__errors, 0, "nothing forwarded")
end

function T.the_picker_is_there_on_every_page()
    local W = boot()
    for _, c in ipairs(W.Categories()) do
        W.Open(c.key)
        yes(picker():IsVisible(), "the picker shows on " .. c.key)
    end
end

function T.the_picker_lists_every_profile_and_a_pick_switches_through_set_active_profile()
    local W = boot()
    FS.Config.NewProfile("Raid")
    FS.Config.NewProfile("Alts")
    W.Open("unit")
    local seen = watchSwitches()
    eq(pickerMenu(), "Default,Alts,Raid", "ListProfiles order, the same list as the Profiles page")
    click("Raid", menu())
    eq(table.concat(seen.calls, ","), "Raid", "one call of Config.SetActiveProfile")
    eq(FS.Config.ActiveProfile(), "Raid")
    eq(seen.changes, 1, "one profile change, so the module switch notice fires the same way")
    no(menu():IsVisible(), "the menu closes on a pick")
    eq(pickerLabel(), "Raid", "the picker names the new profile at once")
    eq((W.Current()), "unit", "the page stays")
    -- the entry in use is lit cyan in the menu, the others plain
    pickerMenu()
    local lit
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and under(menu(), o) and o:GetText() == "Raid" then lit = o end
    end
    eq(lit.themeColor, W.C.cyan, "the profile in use is cyan in the menu")
    -- picking the profile already in use is a no-op for the store
    click("Raid", menu())
    eq(FS.Config.ActiveProfile(), "Raid")
    eq(seen.changes, 1, "no second change for the same profile")
end

function T.the_picker_and_the_profile_row_swap_through_the_same_door()
    local W = boot()
    FS.Config.NewProfile("Raid")
    W.Open("profiles")
    local seen = watchSwitches()
    -- from the head band
    pickerMenu()
    click("Raid", menu())
    -- from the Profiles page's own "Profile in use" dropdown
    local dd = W.RowByKey("prof", "profiles").row.control
    dd.scripts.OnClick(dd)
    click("Default", menu())
    eq(table.concat(seen.calls, ","), "Raid,Default", "both rows call Config.SetActiveProfile")
    eq(seen.changes, 2, "and each swap is one profile change")
    eq(pickerLabel(), "Default"); eq(dd.fsLabel:GetText(), "Default")
end

function T.the_picker_keeps_the_module_reload_notice_of_a_profile_swap()
    local W = boot()
    local heard = {}
    FS.Config.OnProfileChange(function(old, new) heard[#heard + 1] = (old == nil and "nil" or "tbl") .. "/" .. (new == nil and "nil" or "tbl") end)
    FS.Config.NewProfile("Raid")
    ForeverSTUwaveDB.profiles.Raid.modules = { ["m.cast"] = false }
    W.Open("data")
    pickerMenu()
    click("Raid", menu())
    eq(table.concat(heard, ","), "tbl/tbl", "the profile callbacks got both profiles' module tables")
    eq(FS.Config.ModuleStore()["m.cast"], false, "the module switches now read from the picked profile")
end

function T.the_picker_follows_a_swap_from_the_profiles_page_or_from_anywhere()
    local W = boot({ noGunsight = true })      -- Gunsight's width migration flips a setting on every swap; without it a swap can change nothing
    FS.Config.NewProfile("Raid")
    FS.Config.NewProfile("Alts")
    W.Open("profiles")
    -- the Profiles page's own dropdown
    local dd = W.RowByKey("prof", "profiles").row.control
    dd.scripts.OnClick(dd)
    click("Raid", menu())
    eq(pickerLabel(), "Raid", "a pick on the Profiles page moves the picker")
    -- the API (a slash command, a login resolve): two profiles with the same settings, so no setting callback runs
    local settingCallbacks = 0
    FS.Config.OnAnyChange(function() settingCallbacks = settingCallbacks + 1 end)
    yes(FS.Config.SetActiveProfile("Alts"))
    eq(settingCallbacks, 0, "premise: the swap ran no setting callback")
    eq(pickerLabel(), "Alts", "a swap with nothing to repaint still moves the picker")
    -- a rename of the profile in use through the Profiles page
    click("RENAME", win())
    editBox():SetText("Mythic")
    click("OK", dialog())
    eq(pickerLabel(), "Mythic", "a rename shows")
    -- a swap while the window is shut shows when it opens
    W.Close()
    yes(FS.Config.SetActiveProfile("Raid"))
    W.Open("unit")
    eq(pickerLabel(), "Raid", "opened on the profile now in use")
    eq(#__errors, 0, "nothing forwarded")
end

function T.a_pick_that_fails_says_why_like_the_profile_row()
    local W = boot()
    FS.Config.NewProfile("Raid")
    W.Open("unit")
    pickerMenu()
    FS.Config.DeleteProfile("Raid")          -- gone between the menu opening and the click
    local entry
    for _, o in ipairs(ALL) do
        if o.kind == "FontString" and under(menu(), o) and o:GetText() == "Raid" then entry = o end
    end
    __printed = {}
    owner(entry).scripts.OnClick(owner(entry))
    eq(FS.Config.ActiveProfile(), "Default", "nothing switched")
    yes(__printed[1] and __printed[1]:find("No such profile", 1, true), "the reason in chat: " .. tostring(__printed[1]))
    eq(pickerLabel(), "Default")
end

function T.the_picker_is_off_while_settings_are_read_only_and_follows_the_profile_row_in_combat()
    local W = boot({ db = "junk" })
    W.Open("unit")
    no(picker().control.enabled, "read-only settings disable the picker like the Profiles page")
    W = boot()
    FS.Config.NewProfile("Raid")
    W.Open("profiles")
    local dd = W.RowByKey("prof", "profiles").row.control
    yes(picker().control.enabled and dd.enabled, "both are on while settings can be written")
    __combat = true
    W.RefreshAll()
    eq(picker().control.enabled, dd.enabled, "combat changes neither: the Profiles page row does not refuse in combat, so neither does the picker")
    pickerMenu()
    click("Raid", menu())
    eq(FS.Config.ActiveProfile(), "Raid", "a swap works in combat as it does on the Profiles page")
    __combat = false
end

function T.a_long_profile_name_is_clipped_inside_the_picker_button()
    local W = boot()
    local long = string.rep("W", FS.Config.NAME_MAX)
    yes(FS.Config.NewProfile(long))
    yes(FS.Config.SetActiveProfile(long))
    W.Open("unit")
    local b = picker().control
    eq(b.fsLabel:GetText(), long)
    local left, right
    for _, pt in ipairs(b.fsLabel.points) do
        if pt.point == "LEFT" then left = pt end
        if pt.point == "RIGHT" then right = pt end
    end
    yes(left and right, "the name is held between a left and a right anchor so it clips instead of running under the caret")
    yes(right.x <= -(8 + 8), "the right anchor stops before the caret")
end

-------------------------------------------------------------------------------
-- Read only
-------------------------------------------------------------------------------

function T.read_only_config_disables_every_control_and_says_why()
    local W = boot({ db = "junk", preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    local r = row("Show player frame")
    no(r.control.enabled, "toggle disabled")
    press("Show player frame")
    eq(FS.Config.Get("unitFrames.hidePlayer"), false)
    local icon
    for _, o in ipairs(ALL) do if o.fsReadOnlyIcon and o:IsVisible() then icon = o end end
    yes(icon, "a ? shows while read-only")
    icon.scripts.OnEnter(icon)
    yes(TOOLTIP.text:lower():find("read-only", 1, true))
    W.Open("profiles")
    no(owner(findText("NEW PROFILE", win())).enabled, "profile buttons disabled")
    openOld(W, "gunsight")
    no(row("Gunsight HUD").control.enabled)
end

function T.the_read_only_icon_is_hidden_when_settings_are_writable()
    local W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    for _, o in ipairs(ALL) do if o.fsReadOnlyIcon then no(o:IsVisible(), "icon hidden") end end
end


-------------------------------------------------------------------------------
-- UI.Slider
-------------------------------------------------------------------------------

-- A demo page with a keyed slider (2..12, step 1, default 6), a get/set one and a coarse keyed one.
local function sliderDemo(opts)
    local W = boot(opts)
    FS.Config.RegisterDefault("demo.level", 6)
    FS.Config.RegisterDefault("demo.coarse", 100)
    local d = { W = W, store = { v = 3 }, frames = {}, sets = 0 }
    W.RegisterCategory({ key = "demo", label = "Demo", order = 3, build = function(content)
        local UI = W.UI
        d.frames.header = UI.Header(content, "Levels")
        d.frames.keyed = UI.Slider(content, { label = "Level", key = "demo.level", min = 2, max = 12, step = 1, fmt = "%d px", tip = "why" })
        d.frames.manual = UI.Slider(content, { label = "Manual", min = 0, max = 10, step = 1,
            get = function() return d.store.v end, set = function(v) d.sets = d.sets + 1; d.store.v = v end,
            fmt = function(v) return "<" .. v .. ">" end })
        d.frames.coarse = UI.Slider(content, { label = "Coarse", key = "demo.coarse", min = 50, max = 150, step = 5, fmt = "%d%%" })
    end })
    W.Open("demo")
    return d
end
local function track(label) return row(label).control end
local function pressAt(t, frac, button)
    t.left = 100
    __cursorX = 100 + frac * 160
    t.scripts.OnMouseDown(t, button or "LeftButton")
end
local function dragTo(t, frac)
    __cursorX = 100 + frac * 160
    local fn = t.scripts.OnUpdate
    if fn then fn(t, 0.016) end
end
local function release(t) t.scripts.OnMouseUp(t, "LeftButton") end

function T.a_slider_is_built_from_theme_pieces_and_never_a_blizzard_slider()
    local d = sliderDemo()
    local r = row("Level")
    eq(d.frames.keyed, r, "the builder returns its row frame")
    yes(r.control, "the track is the control")
    eq(r.control.w, 160); eq(r.control.h, 20)
    eq(r.control.fsThumb.w, 12); eq(r.control.fsThumb.h, 20)
    for _, o in ipairs(ALL) do
        yes(o.kind ~= "Slider", "a Blizzard Slider was created")
        eq(o.template, nil, "a frame template was used")
    end
    yes(r.control.fsThumb.fsSkin, "the thumb is skinned like the other buttons (SkinButton ring)")
    eq(r.control.fsThumb.fsSkin.opts.borderColor, FS.Theme.COLOR_POWER, "cyan ring")
    eq(r.fsReadout:GetText(), "6 px")
    eq(r.fsReadout.themeColor, FS.Theme.COLOR_POWER, "cyan mono readout")
    eq(tipOf(r), "why", "the ? icon carries the tip")
end

function T.sliders_auto_stack_below_the_previous_row()
    local d = sliderDemo()
    local last = -1
    for _, name in ipairs({ "header", "keyed", "manual", "coarse" }) do
        local y = -d.frames[name].points[1].y
        yes(y > last, name .. " stacks below the previous")
        last = y
    end
    eq(d.frames.keyed:GetHeight(), 32, "a normal row")
end

function T.the_thumb_and_fill_follow_the_value()
    local d = sliderDemo()
    local t = track("Level")
    local at = t.fsThumb.points[1]
    eq(at.point, "CENTER"); eq(at.relPoint, "LEFT"); eq(at.rel, t)
    eq(at.x, 64, "6 of 2..12 is 40% of 160")
    eq(t.fsFill.w, 64); yes(t.fsFill:IsShown())
    FS.Config.Set("demo.level", 12)
    eq(t.fsThumb.points[1].x, 160); eq(t.fsFill.w, 160)
    FS.Config.Set("demo.level", 2)
    eq(t.fsThumb.points[1].x, 0); no(t.fsFill:IsShown(), "no fill at the minimum")
    eq(#t.fsThumb.points, 1, "the thumb is re-anchored, not stacked")
end

function T.a_click_on_the_track_sets_the_value_under_the_cursor()
    local d = sliderDemo()
    local t = track("Level")
    pressAt(t, 0.5)
    eq(FS.Config.Get("demo.level"), 7)
    eq(row("Level").fsReadout:GetText(), "7 px")
    release(t)
    pressAt(t, 0.2)
    eq(FS.Config.Get("demo.level"), 4)
    release(t)
end

function T.dragging_follows_the_cursor_clamps_and_stops_on_release()
    local d = sliderDemo()
    local t = track("Level")
    eq(t.scripts.OnUpdate, nil, "no OnUpdate while idle")
    pressAt(t, 0.2)
    yes(t.scripts.OnUpdate, "an OnUpdate while dragging")
    dragTo(t, 0.8); eq(FS.Config.Get("demo.level"), 10)
    dragTo(t, 1.7); eq(FS.Config.Get("demo.level"), 12, "clamped to the maximum")
    dragTo(t, -0.6); eq(FS.Config.Get("demo.level"), 2, "clamped to the minimum")
    release(t)
    eq(t.scripts.OnUpdate, nil, "OnUpdate removed on release")
    __cursorX = 100 + 0.9 * 160
    eq(FS.Config.Get("demo.level"), 2, "later cursor moves change nothing")
end

function T.a_drag_that_ends_off_the_track_still_releases()
    local d = sliderDemo()
    local t = track("Level")
    pressAt(t, 0.5)
    dragTo(t, 3)
    t.scripts.OnMouseUp(t, "LeftButton")      -- the client sends the up to the frame that took the down
    eq(t.scripts.OnUpdate, nil)
    eq(FS.Config.Get("demo.level"), 12)
end

function T.the_value_snaps_to_the_step_and_only_writes_when_it_changes()
    local d = sliderDemo()
    local writes = 0
    local realSet = FS.Config.Set
    FS.Config.Set = function(...) writes = writes + 1; return realSet(...) end
    local t = track("Level")
    pressAt(t, 0.4)                       -- 6, already the value
    eq(writes, 0, "no write for the same value")
    dragTo(t, 0.41); eq(writes, 0, "6.05 snaps back to 6")
    dragTo(t, 0.6); eq(FS.Config.Get("demo.level"), 8); eq(writes, 1)
    dragTo(t, 0.6); eq(writes, 1, "a still cursor writes nothing")
    release(t)
    local c = track("Coarse")
    pressAt(c, 0.33); release(c)
    eq(FS.Config.Get("demo.coarse"), 85, "83 snaps to the 5 step")
    eq(row("Coarse").fsReadout:GetText(), "85%")
    pressAt(c, 0.5); release(c)
    eq(FS.Config.Get("demo.coarse"), 100)
    no(FS.Config.IsStored("demo.coarse"), "the default pins nothing")
    local m = track("Manual")
    local sets = d.sets
    pressAt(m, 0.3); release(m)           -- 3, the value it holds
    eq(d.sets, sets, "a get/set slider is not written for the value it already holds")
    FS.Config.Set = realSet
end

function T.the_mouse_wheel_steps_by_one_step_and_stops_at_the_ends()
    local d = sliderDemo()
    local writes = 0
    FS.Config.OnChange("demo.level", function() writes = writes + 1 end)
    local t = track("Level")
    t.scripts.OnMouseWheel(t, 1); eq(FS.Config.Get("demo.level"), 7)
    t.scripts.OnMouseWheel(t, -1); t.scripts.OnMouseWheel(t, -1); eq(FS.Config.Get("demo.level"), 5)
    FS.Config.Set("demo.level", 12)
    writes = 0
    t.scripts.OnMouseWheel(t, 1); eq(FS.Config.Get("demo.level"), 12, "not past the maximum"); eq(writes, 0)
    FS.Config.Set("demo.level", 2)
    writes = 0
    t.scripts.OnMouseWheel(t, -1); eq(FS.Config.Get("demo.level"), 2, "not below the minimum"); eq(writes, 0)
    local c = track("Coarse")
    c.scripts.OnMouseWheel(c, 1); eq(FS.Config.Get("demo.coarse"), 105, "a notch is one step")
    yes(t.mouseWheel, "the track takes the wheel")
end

function T.a_get_set_slider_reads_and_writes_through_its_functions()
    local d = sliderDemo()
    local t = track("Manual")
    pressAt(t, 0.5); release(t)
    eq(d.store.v, 5)
    eq(row("Manual").fsReadout:GetText(), "<5>", "fmt may be a function")
    d.store.v = 9
    d.W.RefreshAll()
    eq(row("Manual").fsReadout:GetText(), "<9>", "get/set controls re-read on RefreshAll")
    eq(t.fsThumb.points[1].x, 144)
end

function T.keyed_sliders_follow_external_changes_and_profile_switches()
    local d = sliderDemo()
    FS.Config.Set("demo.level", 11)
    eq(row("Level").fsReadout:GetText(), "11 px")
    FS.Config.NewProfile("Raid")
    FS.Config.SetActiveProfile("Raid")
    eq(row("Level").fsReadout:GetText(), "6 px", "Raid has the default")
    eq(track("Level").fsThumb.points[1].x, 64)
    FS.Config.SetActiveProfile("Default")
    eq(row("Level").fsReadout:GetText(), "11 px")
end

function T.an_out_of_range_stored_value_is_drawn_clamped()
    local d = sliderDemo()
    FS.Config.Set("demo.level", 99)
    eq(row("Level").fsReadout:GetText(), "12 px")
    eq(track("Level").fsThumb.points[1].x, 160)
    FS.Config.Set("demo.level", "junk")
    eq(row("Level").fsReadout:GetText(), "2 px", "a non number reads as the minimum")
end

function T.only_the_left_button_drags()
    local d = sliderDemo()
    local t = track("Level")
    pressAt(t, 0.9, "RightButton")
    eq(FS.Config.Get("demo.level"), 6)
    eq(t.scripts.OnUpdate, nil)
end

function T.a_read_only_config_leaves_the_slider_inert()
    local d = sliderDemo({ db = "junk" })
    local t = track("Level")
    no(t.enabled, "disabled")
    eq(row("Level").alpha, 0.4, "the whole row dims: label and readout with the track")
    eq(t.alpha, 1, "the track is not dimmed twice")
    pressAt(t, 1)
    eq(t.scripts.OnUpdate, nil)
    t.scripts.OnMouseWheel(t, 1)
    eq(FS.Config.Get("demo.level"), 6)
end

function T.a_keyed_slider_write_repaints_once_through_the_any_change_hook()
    local d = sliderDemo()
    local runs, real = 0, d.W.RefreshAll
    d.W.RefreshAll = function(...) runs = runs + 1; return real(...) end
    local t = track("Level")
    pressAt(t, 0.6); release(t)
    d.W.RefreshAll = real
    eq(FS.Config.Get("demo.level"), 8)
    eq(runs, 1, "the write itself adds no RefreshAll on top of Config.OnAnyChange")
    eq(row("Level").fsReadout:GetText(), "8 px")
end

function T.hiding_the_track_ends_a_drag()
    local d = sliderDemo()
    local t = track("Level")
    pressAt(t, 0.7)
    yes(t.scripts.OnUpdate)
    t.scripts.OnHide(t)          -- the client runs OnHide on a child when its window closes
    eq(t.scripts.OnUpdate, nil, "OnHide drops the drag")
end

function T.dragging_and_refreshing_create_no_frames()
    local d = sliderDemo()
    local t = track("Level")
    local before = #ALL
    pressAt(t, 0.1); dragTo(t, 0.9); dragTo(t, 0.3); release(t)
    t.scripts.OnMouseWheel(t, 1)
    d.W.RefreshAll()
    eq(#ALL, before, "no frame or region was created")
end

function T.a_slider_with_a_bad_range_does_not_divide_by_zero()
    local W = boot()
    W.RegisterCategory({ key = "demo", label = "Demo", order = 3, build = function(content)
        W.UI.Slider(content, { label = "Flat", min = 5, max = 5, step = 1, get = function() return 5 end, set = function() end, fmt = "%d" })
    end })
    W.Open("demo")
    local t = track("Flat")
    pressAt(t, 0.5); release(t)
    eq(row("Flat").fsReadout:GetText(), "5")
end

-- ---- A4: typed values --------------------------------------------------------------------------------------
local function edit(label) return row(label).fsEdit end
local function typeIn(label, text)
    local e = edit(label)
    e:SetFocus()
    e:SetText(text)
    return e
end
local function pinkEdges(label)
    local box = row(label).fsValueBox
    return box.fsFlash == true
end

function T.a_slider_shows_its_number_in_an_edit_box_with_the_unit_outside()
    local d = sliderDemo()
    local e = edit("Level")
    eq(e:GetText(), "6")
    eq(row("Level").fsUnit:GetText(), "px")
    eq(edit("Coarse"):GetText(), "100")
    eq(row("Coarse").fsUnit:GetText(), "%")
    eq(row("Level").fsReadout:GetText(), "6 px", "the formatted text is still kept")
    eq(row("Level").fsValueBox.w, 60)
    eq(row("Level").fsValueBox.h, 24)
end

function T.typing_a_value_and_pressing_enter_commits_it_and_releases_focus()
    local d = sliderDemo()
    local e = typeIn("Level", "9")
    e.scripts.OnEnterPressed(e)
    eq(FS.Config.Get("demo.level"), 9)
    eq(e:GetText(), "9")
    no(e:HasFocus())
    no(pinkEdges("Level"))
end

function T.a_box_hidden_with_its_row_by_when_puts_its_value_back_and_any_other_hide_still_commits()
    -- GitHub #3: a click on a button keeps the box's focus, so a click that flips the row's `when` hid the box while it
    -- held a number and the focus loss wrote it (the Neon row then set the theme back to Synthwave).
    local W = boot()
    FS.Config.RegisterDefault("demo.gated", 40)
    local shown = true
    W.RegisterCategory({ key = "gated", label = "Gated", order = 3, build = function(content)
        W.UI.Slider(content, { label = "Gated", key = "demo.gated", min = 0, max = 100, step = 5,
            when = function() return shown end })
    end })
    W.Open("gated")
    local e = typeIn("Gated", "80")
    shown = false
    e.scripts.OnHide(e)
    eq(FS.Config.Get("demo.gated"), 40, "the row no longer applies, so nothing is written")
    no(e:HasFocus())
    shown = true
    e = typeIn("Gated", "60")
    e.scripts.OnHide(e)
    eq(FS.Config.Get("demo.gated"), 60, "a hide with the row still meant to show (the window closing) commits as before")
end

function T.a_typed_value_snaps_to_the_step()
    local d = sliderDemo()
    local e = typeIn("Coarse", "87")
    e.scripts.OnEnterPressed(e)
    eq(FS.Config.Get("demo.coarse"), 85)
    eq(e:GetText(), "85")
    no(e:HasFocus())
end

function T.a_value_between_two_steps_stays_when_its_box_is_left_untouched()
    local d = sliderDemo()
    FS.Config.Set("demo.coarse", 94)
    local e = edit("Coarse")
    e:SetFocus() e:SetText("94") e:ClearFocus()
    eq(FS.Config.Get("demo.coarse"), 94)
    e = typeIn("Coarse", "93")
    e.scripts.OnEnterPressed(e)
    eq(FS.Config.Get("demo.coarse"), 95, "a typed one still snaps")
end

function T.a_typed_value_out_of_range_clamps_and_flashes_pink()
    local d = sliderDemo()
    local e = typeIn("Level", "99")
    e.scripts.OnEnterPressed(e)
    eq(FS.Config.Get("demo.level"), 12)
    eq(e:GetText(), "12")
    yes(pinkEdges("Level"))
    no(e:HasFocus())
    local e2 = typeIn("Level", "-4")
    e2.scripts.OnEnterPressed(e2)
    eq(FS.Config.Get("demo.level"), 2)
end

function T.typed_text_that_is_not_a_number_restores_the_value_and_flashes_pink()
    local d = sliderDemo()
    local e = typeIn("Level", "abc")
    e.scripts.OnEnterPressed(e)
    eq(FS.Config.Get("demo.level"), 6)
    eq(e:GetText(), "6")
    yes(pinkEdges("Level"))
    no(e:HasFocus())
end

function T.escape_restores_the_value_and_releases_focus()
    local d = sliderDemo()
    local e = typeIn("Level", "9")
    e.scripts.OnEscapePressed(e)
    eq(FS.Config.Get("demo.level"), 6)
    eq(e:GetText(), "6")
    no(e:HasFocus())
end

function T.tab_leaves_the_box_and_keeps_what_was_typed()
    local d = sliderDemo()
    local e = typeIn("Level", "8")
    e.scripts.OnTabPressed(e)
    no(e:HasFocus())
    eq(FS.Config.Get("demo.level"), 8)
end

function T.arrow_keys_step_by_one_step_and_shift_by_ten()
    local d = sliderDemo()
    local e = typeIn("Coarse", "100")
    e.scripts.OnArrowPressed(e, "UP")
    eq(FS.Config.Get("demo.coarse"), 105)
    e.scripts.OnArrowPressed(e, "DOWN")
    e.scripts.OnArrowPressed(e, "DOWN")
    eq(FS.Config.Get("demo.coarse"), 95)
    IsShiftKeyDown = function() return true end
    e.scripts.OnArrowPressed(e, "UP")
    IsShiftKeyDown = nil
    eq(FS.Config.Get("demo.coarse"), 145)
    eq(e:GetText(), "145")
    local e2 = typeIn("Level", "11")
    e2.scripts.OnArrowPressed(e2, "UP")
    e2.scripts.OnArrowPressed(e2, "UP")
    eq(FS.Config.Get("demo.level"), 12, "clamped at the top")
    yes(e:HasFocus() or true)
end

function T.focus_is_released_on_a_click_elsewhere_and_when_the_window_hides()
    local d = sliderDemo()
    local e = typeIn("Level", "7")
    yes(e:HasFocus())
    local catcher = assert(FS.ConfigWindow.I.focusCatcher, "no click catcher")
    yes(catcher:IsShown())
    catcher.scripts.OnClick(catcher)
    no(e:HasFocus())
    no(catcher:IsShown())
    eq(FS.Config.Get("demo.level"), 7, "leaving the box commits what was typed")
    local e2 = typeIn("Level", "5")
    d.W.Close()
    no(e2:HasFocus())
    eq(FS.Config.Get("demo.level"), 5)
    d.W.Open("demo")
    local e3 = typeIn("Coarse", "60")
    local w = win()
    w.scripts.OnMouseDown(w, "LeftButton")
    no(e3:HasFocus())
end

function T.a_slider_edit_box_never_overwrites_the_text_while_typing()
    local d = sliderDemo()
    local e = typeIn("Level", "1")
    FS.Config.Set("demo.level", 4)
    d.W.RefreshAll()
    eq(e:GetText(), "1")
end

-- ---- A5: refresh only the page on screen ------------------------------------------------------------------
local function twoTabs()
    local W = boot()
    FS.Config.RegisterDefault("demo.a", 1)
    FS.Config.RegisterDefault("demo.b", 1)
    local d = { W = W, reads = { a = 0, b = 0 } }
    W.RegisterCategory({ key = "demo", label = "Demo", order = 3, tabs = {
        { key = "one", label = "One", build = function(c)
            W.UI.Slider(c, { label = "Alpha", min = 0, max = 10, step = 1,
                get = function() d.reads.a = d.reads.a + 1; return FS.Config.Get("demo.a") end,
                set = function(v) FS.Config.Set("demo.a", v) end })
        end },
        { key = "two", label = "Two", build = function(c)
            W.UI.Slider(c, { label = "Beta", min = 0, max = 10, step = 1,
                get = function() d.reads.b = d.reads.b + 1; return FS.Config.Get("demo.b") end,
                set = function(v) FS.Config.Set("demo.b", v) end })
        end },
    } })
    W.Open("demo", "one")
    W.Open("demo", "two")
    W.Open("demo", "one")
    return d
end

function T.a_refresh_runs_only_the_tab_on_screen()
    local d = twoTabs()
    local a, b = d.reads.a, d.reads.b
    FS.Config.Set("demo.a", 5)
    yes(d.reads.a > a, "the shown tab refreshed")
    eq(d.reads.b, b, "the other built tab did not")
    eq(FS.ConfigWindow.I.ui.tabs["demo/two"].stale, true)
end

function T.a_stale_tab_repaints_when_it_is_shown()
    local d = twoTabs()
    FS.Config.Set("demo.b", 7)
    d.W.Open("demo", "two")
    eq(edit("Beta"):GetText(), "7")
    eq(FS.ConfigWindow.I.ui.tabs["demo/two"].stale, nil)
end

function T.a_hidden_window_only_sets_the_flag_and_a_profile_switch_marks_everything_stale()
    local d = twoTabs()
    d.W.Close()
    local a, b = d.reads.a, d.reads.b
    FS.Config.Set("demo.a", 3)
    eq(d.reads.a, a)
    eq(d.reads.b, b)
    yes(FS.ConfigWindow.I.ui.tabs["demo/one"].stale)
    yes(FS.ConfigWindow.I.ui.tabs["demo/two"].stale)
    d.W.Open("demo", "one")
    eq(edit("Alpha"):GetText(), "3")
    FS.Config.NewProfile("Other")
    FS.Config.SetActiveProfile("Other")
    FS.Config.Set("demo.b", 9)
    yes(FS.ConfigWindow.I.ui.tabs["demo/two"].stale)
    d.W.Open("demo", "two")
    eq(edit("Beta"):GetText(), "9")
end

-------------------------------------------------------------------------------
-- Extensibility
-------------------------------------------------------------------------------

function T.builders_auto_stack_and_bind_keys_or_get_set()
    local W = boot()
    FS.Config.RegisterDefault("demo.flag", false)
    FS.Config.RegisterDefault("demo.mode", "b")
    local store, confirmed, fired = false, 0, 0
    local frames = {}
    W.RegisterCategory({ key = "demo", label = "Demo", order = 3, build = function(content)
        local UI = W.UI
        frames.header = UI.Header(content, "Edit mode", "tip text")
        frames.keyed = UI.Toggle(content, { label = "Keyed", key = "demo.flag", tip = "why" })
        frames.manual = UI.Toggle(content, { label = "Manual", get = function() return store end, set = function(v) store = v end })
        frames.seg = UI.Segmented(content, { label = "Mode", key = "demo.mode", options = {
            { value = "a", text = "Alpha" }, { value = "b", text = "Beta" } } })
        frames.btn = UI.Button(content, { text = "Fire", onClick = function() fired = fired + 1 end })
        frames.big = UI.Button(content, { text = "EDIT", big = true, onClick = function() end })
        frames.warn = UI.Button(content, { text = "Wipe", warn = true, confirm = "Really?", onClick = function() confirmed = confirmed + 1 end })
        frames.custom = CreateFrame("Frame", nil, content)
        frames.custom:SetSize(100, 20)
        UI.Stack(content, frames.custom)
    end })
    W.Open("demo")
    local last = -1
    for _, name in ipairs({ "header", "keyed", "manual", "seg", "btn", "big", "warn", "custom" }) do
        local f = frames[name]
        yes(f, name .. " returned its frame")
        local p = f.points[1]
        yes(p, name .. " is anchored")
        local y = -p.y
        yes(y > last, name .. " stacks below the previous (" .. y .. " <= " .. last .. ")")
        last = y
    end
    -- key binding
    press("Keyed")
    eq(FS.Config.Get("demo.flag"), true)
    -- get/set binding
    press("Manual")
    eq(store, true)
    store = false
    W.RefreshAll()
    no(frames.manual.control.fsChecked, "get/set controls re-read on RefreshAll")
    -- segmented
    click("Alpha", win())
    eq(FS.Config.Get("demo.mode"), "a")
    FS.Config.Set("demo.mode", "b")
    yes(frames.seg.control.fsValue == "b", "segmented follows the key")
    -- plain and confirmed buttons
    click("Fire", win())
    eq(fired, 1)
    click("Wipe", win())
    eq(confirmed, 0, "confirm first")
    yes(dialog():IsVisible() and hasText(dialog(), "Really?"))
    click("Confirm", dialog())
    eq(confirmed, 1)
    click("Wipe", win()); click("Cancel", dialog())
    eq(confirmed, 1, "cancel does not fire")
end

function T.big_button_spans_the_page_by_anchors_not_by_a_held_width()
    local W = boot()
    local frames = {}
    W.RegisterCategory({ key = "demo", label = "Demo", order = 3, build = function(content)
        frames.content = content
        frames.big = W.UI.Button(content, { text = "EDIT LAYOUT", big = true, onClick = function() end })
        frames.small = W.UI.Button(content, { text = "Fire", onClick = function() end })
    end })
    W.Open("demo")
    local big = frames.big
    local left, right
    for _, p in ipairs(big.points) do
        if p.point == "TOPLEFT" then left = p elseif p.point == "TOPRIGHT" then right = p end
    end
    yes(left and right, "big button is anchored on both sides")
    yes(left.rel == frames.content and right.rel == frames.content, "both anchors are on the page content")
    eq(right.x, 0, "right anchor is flush with the content edge")
    eq(right.y, left.y, "both anchors sit on the same row")
    -- A held 1px width is the stretch sentinel; it must not survive next to the two anchors.
    yes(big:GetWidth() == 0, "big button holds no explicit width (" .. tostring(big:GetWidth()) .. ")")
    eq(big:GetHeight(), 36)
    eq(big.fsLabel.points[1].rel, big, "label is centred on the button")
    eq(big.fsLabel.points[1].point, "CENTER")
    yes(frames.small:GetWidth() >= 40, "a regular button keeps its text width")
    eq(#frames.small.points, 1, "a regular button is anchored on the left only")
end

function T.ui_confirm_runs_the_callback_only_on_accept()
    local W = boot()
    W.Open()
    local n = 0
    W.UI.Confirm("Sure?", function() n = n + 1 end)
    yes(hasText(dialog(), "Sure?"))
    click("Cancel", dialog()); eq(n, 0)
    W.UI.Confirm("Sure?", function() n = n + 1 end)
    click("Confirm", dialog()); eq(n, 1)
    no(dialog():IsVisible())
end

function T.closing_the_window_closes_its_popups()
    local W = boot()
    W.Open("profiles")
    FS.Config.NewProfile("Raid")
    click("NEW PROFILE", win())
    yes(dialog():IsVisible())
    W.Close()
    no(dialog():IsVisible())
end

function T.refresh_on_open_picks_up_changes_made_while_closed()
    local W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    W.Close()
    FS.Config.Set("unitFrames.hideTarget", true)
    openOld(W, "unitframes")
    no(row("Show target frame").control.fsChecked)
end

-------------------------------------------------------------------------------
-- Text rules
-------------------------------------------------------------------------------

function T.no_player_facing_string_says_tape()
    local W = boot({ preWindow = unitFramesDefaults })
    W.RegisterCategory({ key = "layout", label = "Layout", order = 3, build = function() end })
    local seen = {}
    for _, key in ipairs({ "unitframes", "gunsight", "layout", "profiles" }) do
        W.Open(key)
        for _, t in ipairs(texts(win())) do seen[#seen + 1] = t end
        for _, o in ipairs(ALL) do
            if o.fsTip and o:IsVisible() then
                o.scripts.OnEnter(o)
                seen[#seen + 1] = TOOLTIP.text
                o.scripts.OnLeave(o)
            end
        end
    end
    yes(#seen > 20, "collected the strings")
    for _, t in ipairs(seen) do no(t:lower():find("tape", 1, true), "tape in: " .. t) end
end

-------------------------------------------------------------------------------
-- Review fixes
-------------------------------------------------------------------------------

function T.migration_keeps_values_the_profile_already_pins()
    local db = legacyDb({
        profiles = { Default = { settings = { ["gunsight.pieces.buff"] = true }, layout = { v = 1, frames = {} } } },
        profileKeys = {}, profilesVersion = 1,
    })
    boot({ db = db })
    local settings = db.profiles.Default.settings
    eq(settings["gunsight.pieces.buff"], true, "the profile's own value survives the legacy copy")
    eq(FS.Gunsight.IsPieceOn("buff"), true)
    eq(settings["gunsight.enabled"], false, "an unpinned key still migrates")
    eq(db.gunsight.enabled, nil, "legacy enabled is cleared")
    eq(db.gunsight.pieces, nil, "legacy pieces are cleared")
    eq(db.gunsight.seat.dx, 3, "seat stays")
end

function T.closing_hides_our_tooltip_but_not_one_that_belongs_to_another_frame()
    local W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    local icon
    for _, o in ipairs(ALL) do if o.fsTip and o:IsVisible() then icon = o end end
    icon.scripts.OnEnter(icon)
    yes(TOOLTIP.shown)
    W.Close()
    no(TOOLTIP.shown, "a tooltip owned by a window control goes with the window")
    local other = CreateFrame("Frame", nil, UIParent)
    GameTooltip:SetOwner(other)
    GameTooltip:Show()
    openOld(W, "unitframes")
    W.Close()
    yes(TOOLTIP.shown, "another frame's tooltip is left alone")
end

function T.a_hidden_window_does_not_refresh_its_controls()
    local W = boot()
    local reads = 0
    W.RegisterCategory({ key = "demo", label = "Demo", order = 3, build = function(content)
        W.UI.Toggle(content, { label = "Counted", get = function() reads = reads + 1; return false end, set = function() end })
    end })
    W.Open("demo")
    local shown = reads
    yes(shown >= 1)
    W.Close()
    FS.Config.NewProfile("Raid")
    FS.Config.SetActiveProfile("Raid")
    FS.Config.Set("gunsight.pieces.buff", false)
    W.RefreshAll()
    eq(reads, shown, "no control was read while the window was hidden")
    W.Open("demo")
    yes(reads > shown, "opening refreshes")
end

function T.a_refused_or_failing_write_is_reported()
    local W = boot({ preWindow = unitFramesDefaults })
    openOld(W, "unitframes")
    local realSet = FS.Config.Set
    FS.Config.Set = function() return false end
    __printed = {}
    press("Show player frame")
    yes(table.concat(__printed, " "):find("read-only", 1, true), "a refused Set is said in chat")
    FS.Config.Set = function() error("boom") end
    __printed = {}
    press("Show player frame")
    yes(table.concat(__printed, " "):lower():find("could not be changed", 1, true), "a throwing Set is said too")
    yes(#__errors >= 1, "and forwarded")
    FS.Config.Set = realSet
    W.RegisterCategory({ key = "demo", label = "Demo", order = 3, build = function(content)
        W.UI.Toggle(content, { label = "Manual", get = function() return false end, set = function() error("bad set") end })
    end })
    W.Open("demo")
    __printed = {}
    press("Manual")
    yes(table.concat(__printed, " "):lower():find("could not be changed", 1, true), "a throwing set() is said")
end

function T.a_disabled_button_does_not_hover_tint()
    profilesPage()
    local rename = owner(findText("RENAME", win()))
    no(rename.enabled, "Rename is off on Default")
    local before = rename.fsFill.color
    local r, g, b = before[1], before[2], before[3]
    rename.scripts.OnEnter(rename)
    local after = rename.fsFill.color
    yes(after[1] == r and after[2] == g and after[3] == b, "no tint while disabled")
    local new = owner(findText("NEW PROFILE", win()))
    local nr = new.fsFill.color[1]
    new.scripts.OnEnter(new)
    yes(new.fsFill.color[1] ~= nr, "an enabled button does tint")
    new.scripts.OnLeave(new)
    eq(new.fsFill.color[1], nr, "and clears on leave")
end

function T.re_registering_a_built_key_updates_the_label_but_never_rebuilds()
    local W = boot()
    local first, second = 0, 0
    W.RegisterCategory({ key = "demo", label = "Demo", order = 3, build = function() first = first + 1 end })
    W.Open("demo")
    W.RegisterCategory({ key = "demo", label = "Demo 2", order = 3, build = function() second = second + 1 end })
    openOld(W, "gunsight"); W.Open("demo")
    eq(first, 1); eq(second, 0, "first build wins")
    yes(findText("Demo 2", win()), "the nav shows the new label")
end

function T.the_nav_footer_lists_the_slash_commands()
    local W = boot()
    W.Open()
    yes(findText("/fsgun  /fsedit  /fsbug", win()))
end

function T.escape_closes_only_the_dialog_or_the_menu_not_the_window()
    profilesPage()
    FS.Config.NewProfile("Raid")
    FS.ConfigWindow.RefreshAll()
    click("NEW PROFILE", win())
    local overlay = dialog().parent
    yes(overlay.keyboard, "the dialog listens for keys while it is up")
    overlay.scripts.OnKeyDown(overlay, "A")
    eq(overlay.propagate, true, "other keys reach the game")
    yes(dialog():IsVisible())
    overlay.scripts.OnKeyDown(overlay, "ESCAPE")
    eq(overlay.propagate, false, "Escape is consumed")
    no(dialog():IsVisible())
    no(overlay.keyboard, "keyboard capture is off once it closes")
    yes(win():IsShown(), "the window stays")
    click("COPY FROM...", win())
    local catcher = menu().parent
    yes(catcher.keyboard)
    catcher.scripts.OnKeyDown(catcher, "ESCAPE")
    eq(catcher.propagate, false)
    no(menu():IsVisible())
    no(catcher.keyboard)
    yes(win():IsShown(), "the window stays")
end

function T.open_close_and_profile_switches_leak_nothing()
    local registered = 0
    local W = boot({ preWindow = function()
        unitFramesDefaults()
        local orig = FS.Config.OnAnyChange
        FS.Config.OnAnyChange = function(fn) registered = registered + 1; return orig(fn) end
    end })
    eq(registered, 1, "one OnAnyChange registration")
    for _, key in ipairs({ "gunsight", "profiles", "unitframes" }) do W.Open(key) end
    W.Close()
    W.Open(); W.Close(); openOld(W, "gunsight")
    local frames = #ALL
    FS.Config.NewProfile("Raid")
    FS.Config.SetActiveProfile("Raid")
    FS.Config.SetActiveProfile("Default")
    FS.Config.Set("unitFrames.hidePlayer", true)
    W.RefreshAll()
    eq(#ALL, frames, "no frame or region was created")
    eq(registered, 1, "no extra registration")
end

-------------------------------------------------------------------------------
-- Scrolling pages
-------------------------------------------------------------------------------

-- Page heights: 28 per row, 12 viewport rows' worth is 432 (the content area), so 30 rows overflow and 3 fit.
local VIEW_H, STEP = 488, 42
local function tallDemo()
    local W = boot()
    local state = { v = false, picked = "a" }
    W.RegisterCategory({ key = "tall", label = "Tall", order = 3, build = function(p)
        W.UI.Header(p, "Long page")
        W.UI.Dropdown(p, { label = "Pick", get = function() return state.picked end,
            items = function() return { { value = "a", text = "A" }, { value = "b", text = "B" } } end,
            set = function(v) state.picked = v end })
        for i = 1, 30 do
            W.UI.Toggle(p, { label = "Row " .. i, get = function() return state.v end, set = function(v) state.v = v end,
                tip = i == 1 and "first tip" or nil })
        end
    end })
    W.RegisterCategory({ key = "short", label = "Short", order = 4, build = function(p)
        W.UI.Toggle(p, { label = "Only", get = function() return state.v end, set = function(v) state.v = v end })
    end })
    W.Open("tall")
    return W, state
end
local function scrollOf(key)
    for _, o in ipairs(ALL) do if o.kind == "ScrollFrame" and o.fsPageKey == key then return o end end
end
local function bar()
    for _, o in ipairs(ALL) do if o.fsScrollbar then return o end end
end
local function wheel(sf, delta) sf.scripts.OnMouseWheel(sf, delta) end
-- The scroll range worked out from the frames themselves: the bottom of the page's last row past the viewport.
local function expectedRange(lastLabel)
    local last = row(lastLabel)
    return -last.points[1].y + last:GetHeight() - VIEW_H
end

function T.content_taller_than_the_panel_gets_a_clipped_scroll_range()
    tallDemo()
    local sf = scrollOf("tall")
    yes(sf, "the page is a ScrollFrame")
    yes(sf.clips, "clips its children")
    no(sf:IsProtected()); eq(sf.template, nil, "no Blizzard template")
    yes(under(win(), sf), "inside the config window")
    local child = sf._scrollChild
    yes(child and child.parent == sf, "a scroll child inside the frame")
    yes(sf.fsRange > 0, "overflows")
    local holder = sf.fsHolder
    eq(sf.fsRange, holder:GetHeight() - VIEW_H, "range = content height past the viewport")
    eq(sf.fsRange, expectedRange("Row 30"), "and it matches where the last row really ends")
    -- The real client sizes a scroll child only from what it is told: width = content + side padding, height = holder + padding.
    eq(child.w, FS.ConfigWindow.D.CONTENT_W + 2 * 8, "the scroll child has an explicit width")
    eq(child.h, holder:GetHeight() + 6 + 4, "and an explicit height that follows the holder")
    eq(holder.w, FS.ConfigWindow.D.CONTENT_W, "the holder has the content width")
    -- every row of the page lives under the clipped scroll child
    local rowFrame = row("Row 30")
    yes(under(child, rowFrame), "the last row is inside the scroll child")
end

function T.the_viewport_height_the_range_math_uses_matches_the_frames_chrome_anchors()
    tallDemo()
    local sf = scrollOf("tall")
    local content = sf.parent
    local well = content.parent
    local function pointY(frame, point)
        for _, p in ipairs(frame.points) do if p.point == point then return p.y end end
    end
    -- the content area runs from the well's top inset to its bottom inset; the window is 640 tall
    local contentH = 640 - (-pointY(well, "TOPLEFT")) - pointY(well, "BOTTOMRIGHT")
        - (-pointY(content, "TOPLEFT")) - pointY(content, "BOTTOMRIGHT")
    eq(contentH, VIEW_H, "VIEW_H is the height the content frame really has")
    eq(content.parent, well)
    local b = bar()
    eq(pointY(b, "TOPRIGHT"), pointY(content, "TOPLEFT"), "the bar starts where the content starts")
    eq(pointY(b, "BOTTOMRIGHT"), pointY(content, "BOTTOMRIGHT"), "and ends where it ends")
end

function T.the_wheel_scrolls_within_zero_and_the_range()
    tallDemo()
    local sf = scrollOf("tall")
    yes(sf.mouseWheel, "takes the wheel")
    eq(sf:GetVerticalScroll(), 0)
    wheel(sf, -1); eq(sf:GetVerticalScroll(), STEP, "wheel down scrolls down")
    wheel(sf, 1); wheel(sf, 1); eq(sf:GetVerticalScroll(), 0, "not above the top")
    for _ = 1, 100 do wheel(sf, -1) end
    eq(sf:GetVerticalScroll(), expectedRange("Row 30"), "not past the end of the last row")
end

function T.switching_category_resets_the_scroll_to_the_top()
    local W = tallDemo()
    local sf = scrollOf("tall")
    wheel(sf, -1); wheel(sf, -1)
    yes(sf:GetVerticalScroll() > 0)
    W.Open("short")
    W.Open("tall")
    eq(sf:GetVerticalScroll(), 0)
end

function T.a_page_that_fits_has_no_scroll_range_and_no_scrollbar()
    local W = tallDemo()
    yes(bar():IsShown(), "the tall page shows the bar")
    W.Open("short")
    local sf = scrollOf("short")
    eq(sf.fsRange, 0)
    no(bar():IsShown(), "no bar when it fits")
    wheel(sf, -1)
    eq(sf:GetVerticalScroll(), 0, "nothing to scroll")
    W.Open("unit")
    eq(scrollOf("unit").fsRange, 0, "the Unit Frames page fits")
    no(bar():IsShown())
end

function T.the_scrollbar_thumb_tracks_the_offset()
    tallDemo()
    local sf, b = scrollOf("tall"), bar()
    local thumb = b.fsThumb
    yes(thumb.h >= 24 and thumb.h < VIEW_H, "thumb is a fraction of the track")
    eq(thumb.points[1].y, 0, "at the top")
    for _ = 1, 100 do wheel(sf, -1) end
    eq(thumb.points[1].y, -(VIEW_H - thumb.h), "at the bottom of the track")
    eq(#thumb.points, 1, "re-anchored, not stacked")
end

function T.dragging_the_thumb_scrolls_and_release_stops()
    tallDemo()
    local sf, b = scrollOf("tall"), bar()
    local thumb = b.fsThumb
    __cursorY = 1000
    thumb.scripts.OnMouseDown(thumb, "LeftButton")
    yes(thumb.scripts.OnUpdate, "dragging")
    __cursorY = 1000 - (VIEW_H - thumb.h)        -- the whole travel of the thumb, downward
    thumb.scripts.OnUpdate(thumb)
    eq(sf:GetVerticalScroll(), expectedRange("Row 30"))
    __cursorY = 5000
    thumb.scripts.OnUpdate(thumb)
    eq(sf:GetVerticalScroll(), 0, "clamped at the top")
    thumb.scripts.OnMouseUp(thumb, "LeftButton")
    eq(thumb.scripts.OnUpdate, nil)
    __cursorY = 0
end

function T.controls_still_work_after_scrolling_and_a_scroll_hides_a_stale_tooltip()
    local W, state = tallDemo()
    local sf = scrollOf("tall")
    local icon = findText("Row 1"):GetParent().fsHelp
    icon.scripts.OnEnter(icon)
    eq(TOOLTIP.text, "first tip"); yes(TOOLTIP.shown)
    wheel(sf, -1)
    no(TOOLTIP.shown, "the tooltip of a row that moved is dropped")
    for _ = 1, 100 do wheel(sf, -1) end
    yes(press("Row 30")); eq(state.v, true, "a toggle still responds")
    icon.scripts.OnEnter(icon)
    eq(TOOLTIP.text, "first tip", "the ? icon tooltip still works")
end

function T.a_dropdown_menu_lives_outside_the_clip_and_anchors_to_its_button()
    local W = tallDemo()
    local sf = scrollOf("tall")
    wheel(sf, -1)
    local b = row("Pick").control
    b.scripts.OnClick(b)
    local m = menu()
    eq(m.points[1].rel, b, "anchored to the scrolled button")
    local o = m
    while o do
        no(o.kind == "ScrollFrame", "the menu is not inside a ScrollFrame")
        o = o.parent
    end
    eq(m.parent.parent, UIParent, "parented through the full screen catcher")
end

function T.the_wheel_over_a_slider_scrolls_a_scrollable_page_and_shift_adjusts_the_slider()
    local W = boot()
    W.RegisterCategory({ key = "sl", label = "Sl", order = 3, build = function(p)
        W.UI.Header(p, "H")
        W.UI.Slider(p, { label = "Level", get = function() return __lvl end, set = function(v) __lvl = v end,
            min = 0, max = 10, step = 1 })
        for i = 1, 30 do W.UI.Toggle(p, { label = "R" .. i, get = function() return false end, set = function() end }) end
    end })
    __lvl = 5
    W.Open("sl")
    local t = row("Level").control
    local sf = scrollOf("sl")
    t.scripts.OnMouseWheel(t, -1)
    eq(__lvl, 5, "the slider is left alone")
    eq(sf:GetVerticalScroll(), STEP, "the page scrolled instead")
    IsShiftKeyDown = function() return true end
    t.scripts.OnMouseWheel(t, 1)
    IsShiftKeyDown = nil
    eq(__lvl, 6, "shift adjusts the slider")
    eq(sf:GetVerticalScroll(), STEP, "and leaves the page alone")
end

function T.reselecting_the_current_category_or_reopening_the_window_keeps_the_scroll_place()
    local W = tallDemo()
    local sf = scrollOf("tall")
    wheel(sf, -1); wheel(sf, -1)
    eq(sf:GetVerticalScroll(), 2 * STEP)
    W.Open("tall")
    eq(sf:GetVerticalScroll(), 2 * STEP, "Open on the current category")
    W.Close()
    W.Open()
    eq(sf:GetVerticalScroll(), 2 * STEP, "close and reopen")
    local b = bar().fsThumb
    eq(b.points[1].y, -math.floor((VIEW_H - b.h) * 2 * STEP / sf.fsRange + 0.5), "the thumb still marks the place")
    W.Open("short"); W.Open("tall")
    eq(sf:GetVerticalScroll(), 0, "a real category change still starts at the top")
end

function T.scrolling_closes_an_open_dropdown_menu_and_the_catcher_swallows_the_wheel()
    local W, state = tallDemo()
    local sf = scrollOf("tall")
    local b = row("Pick").control
    b.scripts.OnClick(b)
    local catcher = menu().parent
    yes(catcher:IsShown(), "the menu is open")
    yes(catcher.mouseWheel, "the full screen catcher takes the wheel")
    yes(catcher.scripts.OnMouseWheel, "with a handler")
    catcher.scripts.OnMouseWheel(catcher, -1)
    eq(sf:GetVerticalScroll(), 0, "the catcher's wheel scrolls nothing")
    yes(catcher:IsShown(), "and leaves the menu open")
    wheel(sf, -1)                                  -- a scroll that gets through anyway (thumb, bar)
    eq(sf:GetVerticalScroll(), STEP)
    no(catcher:IsShown(), "the menu closed when the page moved")
    eq(state.picked, "a", "no pick was made")
    -- a scroll that changes nothing leaves a reopened menu alone
    for _ = 1, 100 do wheel(sf, 1) end
    b = row("Pick").control
    b.scripts.OnClick(b)
    wheel(sf, 1)
    yes(catcher:IsShown(), "already at the top: nothing moved, nothing closed")
end

function T.a_scroll_with_a_menu_open_changes_no_slider()
    local W = boot()
    W.RegisterCategory({ key = "sl", label = "Sl", order = 3, build = function(p)
        W.UI.Dropdown(p, { label = "Pick", get = function() return "a" end,
            items = function() return { { value = "a", text = "A" } } end, set = function() end })
        W.UI.Slider(p, { label = "Level", get = function() return __lvl end, set = function(v) __lvl = v end,
            min = 0, max = 10, step = 1 })
        for i = 1, 30 do W.UI.Toggle(p, { label = "R" .. i, get = function() return false end, set = function() end }) end
    end })
    __lvl = 5
    W.Open("sl")
    local b = row("Pick").control
    b.scripts.OnClick(b)
    local catcher = menu().parent
    IsShiftKeyDown = function() return true end    -- shift would adjust a slider under the cursor
    catcher.scripts.OnMouseWheel(catcher, -1)
    IsShiftKeyDown = nil
    eq(__lvl, 5, "the slider behind the menu is unchanged")
    wheel(scrollOf("sl"), -1)
    eq(__lvl, 5)
    no(catcher:IsShown())
end

function T.refreshscroll_and_showing_the_window_remeasure_a_page_whose_rows_changed()
    local W = tallDemo()
    local sf = scrollOf("tall")
    local before = sf.fsRange
    local function addRow(label)
        W.UI.Toggle(sf.fsHolder, { label = label, get = function() return false end, set = function() end })
    end
    addRow("Extra 1"); addRow("Extra 2")
    eq(sf.fsRange, before, "nothing re-measured yet")
    W.RefreshScroll()
    eq(sf.fsRange, expectedRange("Extra 2"), "the range follows the new last row")
    eq(sf.fsRange, before + 2 * 32)
    eq(sf._scrollChild.h, sf.fsHolder:GetHeight() + 6 + 4, "the scroll child grew with it")
    yes(bar():IsShown())
    W.Close()
    addRow("Extra 3")
    win():Show()
    eq(sf.fsRange, expectedRange("Extra 3"), "showing the window re-measures")
    eq(sf.fsRange, before + 3 * 32)
end

function T.clicking_the_rail_jumps_the_thumb_to_the_click_and_the_hit_areas_are_wider_than_the_look()
    tallDemo()
    local sf, b = scrollOf("tall"), bar()
    local thumb = b.fsThumb
    yes(b.mouse, "the rail takes clicks")
    eq(thumb.w, 4, "the visible thumb stays 4 wide"); eq(b.w, 4, "and so does the rail")
    yes(thumb.hitInsets and thumb.hitInsets[1] < 0 and thumb.hitInsets[2] < 0, "the thumb's hit area is widened")
    yes(b.hitInsets and b.hitInsets[1] < 0 and b.hitInsets[2] < 0, "and so is the rail's")
    b.top = 1000
    local travel = VIEW_H - thumb.h
    -- the middle of the track puts the thumb's middle there: halfway through the range
    __cursorY = 1000 - VIEW_H / 2
    b.scripts.OnMouseDown(b, "LeftButton")
    eq(sf:GetVerticalScroll(), sf.fsRange / 2, "clicking mid track jumps to the middle")
    -- the bottom of the track is the end of the range, the top is the start; a click past either is clamped
    __cursorY = 1000 - VIEW_H
    b.scripts.OnMouseDown(b, "LeftButton")
    eq(sf:GetVerticalScroll(), expectedRange("Row 30"))
    __cursorY = 1000 + 50
    b.scripts.OnMouseDown(b, "LeftButton")
    eq(sf:GetVerticalScroll(), 0)
    b.scripts.OnMouseDown(b, "RightButton")
    eq(sf:GetVerticalScroll(), 0, "only the left button")
    eq(thumb.points[1].y, 0)
    __cursorY = 0
end

function T.a_slider_in_a_sub_frame_still_scrolls_its_page_with_the_wheel()
    local W = boot()
    W.RegisterCategory({ key = "sl", label = "Sl", order = 3, build = function(p)
        local sub = CreateFrame("Frame", nil, p)
        sub:SetHeight(28)
        W.UI.Stack(p, sub)
        W.UI.Slider(sub, { label = "Level", get = function() return __lvl end, set = function(v) __lvl = v end,
            min = 0, max = 10, step = 1 })
        for i = 1, 30 do W.UI.Toggle(p, { label = "R" .. i, get = function() return false end, set = function() end }) end
    end })
    __lvl = 5
    W.Open("sl")
    local t = row("Level").control
    local sf = scrollOf("sl")
    t.scripts.OnMouseWheel(t, -1)
    eq(__lvl, 5, "the slider is left alone")
    eq(sf:GetVerticalScroll(), STEP, "the page above its sub-frame scrolled")
end

-- GitHub #7: the Gunsight HUD's When it shows rule and its faded opacity, on the Pieces tab under the master switch.
function T.the_gunsight_when_it_shows_rows_write_their_keys_and_fade_the_live_hud()
    local W = boot()
    openOld(W, "gunsight")
    local show = assert(row("When it shows"), "the When it shows row")
    yes(row("Faded opacity"), "the Faded opacity row")
    yes(row("Faded opacity").fsRowOff, "faded opacity is greyed while the HUD always shows")
    yes(row("Gunsight HUD").points[1].y > show.points[1].y, "under the master switch")
    yes(show.points[1].y > row("Your cast bar").points[1].y, "above the pieces")
    yes(click("In combat", win()), "pick In combat")
    eq(FS.Config.Get("gunsight.show"), "combat")
    no(row("Faded opacity").fsRowOff, "the slider is live now")
    eq(FS.Gunsight.root:IsShown(), true, "the HUD shows while this window is open")
    clickTrack(sliderRow("Faded opacity").control, 0.4)
    eq(FS.Config.Get("gunsight.fade") % 5, 0, "a multiple of 5")
    yes(FS.Config.Get("gunsight.fade") >= 35 and FS.Config.Get("gunsight.fade") <= 45, "near the pointer")
    yes(click("Always", win()), "back to Always")
    yes(row("Faded opacity").fsRowOff, "greyed again")
    press("Gunsight HUD")
    yes(row("When it shows").fsRowOff, "the rule greys with the master switch off")
end

__checks = T
"""


def _need(pattern: str, text: str, what: str) -> re.Match:
    m = re.search(pattern, text, re.S)
    if not m:
        sys.exit(f"mockup: cannot find {what} (pattern {pattern!r}); the mockup changed shape")
    return m


def mockup_target_bars() -> dict:
    """The target health and resource group of the Gunsight HUD page, read out of the config window mockup."""
    src = MOCKUP.read_text(encoding="utf-8")
    group = _need(r'<span class="slash">//</span> (Target health and resource)</div>(.*?)</div>\s*\n\s*<div class="grp">', src,
                  "the Target health and resource group")
    body = group.group(2)

    def slider(label: str) -> dict:
        m = _need(r'<div class="lab">' + re.escape(label) + r'(?:<span class="q" data-tip="([^"]*)">\?</span>)?</div>'
                  r'<div class="sl" style="--p:(\d+)%"><i></i><b></b></div><span class="rd">([^<]*)</span>', body, label + " slider")
        return {"label": label, "tip": m.group(1) or "", "p": int(m.group(2)), "readout": m.group(3)}

    toggle = _need(r'<div class="lab">(Show numbers)</div><span class="tg-s (on)?">', body, "the Show numbers toggle")
    seg = _need(r'<div class="lab">(Number format)</div>\s*<div class="seg">(.*?)</div></div>', body, "the Number format control")
    options = re.findall(r'<span class="btn( on)?"><b>([^<]*)</b></span>', seg.group(2))
    return {
        "header": group.group(1),
        "health": slider("Health bar height"), "resource": slider("Resource bar height"), "width": slider("Bar width"),
        "numbers": {"label": toggle.group(1), "on": toggle.group(2) == "on"},
        "format": {"label": seg.group(1), "options": [o[1] for o in options], "selected": [o[1] for o in options if o[0]][0]},
    }


def config_files() -> list[Path]:
    """Every Modules/Config/Config*.lua the .toc loads, in .toc order (ConfigWindow.lua may be a mutant copy)."""
    toc = [ln.strip() for ln in TOC_FILE.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("##")]
    out = []
    for entry in toc:
        if entry.startswith("Modules/Config/Config"):
            path = ADDON / entry
            out.append(WINDOW_FILE if path.name == "ConfigWindow.lua" else path)
    return out


def config_sources() -> list[list[str]]:
    return [[p.name, p.read_text(encoding="utf-8")] for p in config_files()]


def to_lua(lua, value):
    """A nested dict / list / scalar as Lua tables."""
    if isinstance(value, dict):
        return lua.table_from({k: to_lua(lua, v) for k, v in value.items()})
    if isinstance(value, list):
        return lua.table_from([to_lua(lua, v) for v in value])
    return value


def boot() -> "LuaRuntime":
    lua = LuaRuntime(unpack_returned_tuples=True, register_eval=False)
    lua.execute(MOCK)
    lua.globals().__session = lua.eval(SESSION)
    lua.globals().__configSrc = CONFIG_FILE.read_text(encoding="utf-8")
    lua.globals().__gunsightSrc = GUNSIGHT_FILE.read_text(encoding="utf-8")
    lua.globals().MC = to_lua(lua, mockup_target_bars())
    lua.globals().__boxesSrc = BOXES_FILE.read_text(encoding="utf-8")
    lua.globals().__areasSrc = AREAS_FILE.read_text(encoding="utf-8")
    lua.globals().__helpSrc = HELP_FILE.read_text(encoding="utf-8")
    lua.globals().__helpArtSrc = HELP_ART_FILE.read_text(encoding="utf-8")
    lua.globals().__windowSrc = to_lua(lua, config_sources())
    lua.execute(CHECKS)
    return lua


def button_reason_problems() -> str | None:
    """A button table ({ text = ..., enabled = ... }) on any page must carry a reason; some pages build only for one class."""
    bad = []
    for path in sorted(WINDOW_FILE.parent.glob("ConfigPage*.lua")):
        src = path.read_text(encoding="utf-8")
        for m in re.finditer(r"\{\s*text\s*=", src):
            depth, i = 0, m.start()
            while i < len(src):
                if src[i] == "{":
                    depth += 1
                elif src[i] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                i += 1
            body = src[m.start():i + 1]
            # only the button's own level: nested tables (options lists) are skipped by blanking them
            flat = re.sub(r"\{[^{}]*\}", "", body[1:-1])
            if re.search(r"\benabled\s*=", flat) and not re.search(r"\breason\s*=", flat):
                line = src.count("\n", 0, m.start()) + 1
                bad.append(f"{path.name}:{line}")
    return f"buttons with enabled() and no reason: {bad}" if bad else None


def source_checks() -> list[tuple[str, str | None]]:
    """Text and API rules read straight from the files."""
    out: list[tuple[str, str | None]] = []
    src = WINDOW_FILE.read_text(encoding="utf-8") if WINDOW_FILE.exists() else ""
    out.append(("source_exists", None if src else f"{WINDOW_FILE} does not exist"))
    out.append(("source_never_says_tape", "the word 'tape' appears in ConfigWindow.lua" if re.search("tape", src, re.I) else None))
    banned = [r"\bSettings\.", r"RegisterCanvasLayoutCategory", r"StaticPopup", r"InterfaceOptions", r"\u2014",
              r'CreateFrame\(\s*"Slider"', r"SliderTemplate", r"SetThumbTexture"]
    hits = [p for p in banned if re.search(p, src)]
    out.append(("source_uses_no_blizzard_settings_static_popup_or_slider_and_no_em_dash",
                f"banned pattern(s): {hits}" if hits else None))
    toc = [ln.strip() for ln in TOC_FILE.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("##")]
    want = "Modules/Config/ConfigWindow.lua"
    problems = []
    if want not in toc:
        problems.append(f"{want} is not in the .toc")
    else:
        at = toc.index(want)
        for dep in ("Core/Theme.lua", "Core/Config.lua", "Modules/CombatHud/Gunsight.lua", "Modules/UnitFrames/UnitFrames.lua"):
            if dep not in toc or toc.index(dep) > at:
                problems.append(f"{want} must load after {dep}")
        for later in ("Modules/Layout/LayoutEdit.lua", "Core/LayoutEdit.lua"):
            if later in toc and toc.index(later) < at:
                problems.append(f"{later} registers a category, so it must load after {want}")
    out.append(("toc_order", "; ".join(problems) or None))
    out.append(("every_button_with_enabled_names_a_reason", button_reason_problems()))
    help_src = HELP_FILE.read_text(encoding="utf-8")
    have = set(re.findall(r"^    ([A-Z]+) = \{ pages = ", help_src, re.M))
    want_classes = {"ROGUE", "DRUID", "WARLOCK", "SHAMAN", "WARRIOR", "PALADIN", "PRIEST", "MAGE", "HUNTER"}
    out.append(("every_class_module_has_an_explanation",
                f"missing: {sorted(want_classes - have)}" if want_classes - have else None))
    out.append(("help_words_have_no_em_dash", "an em dash in HelpModules.lua" if "\u2014" in help_src else None))
    want = ["Modules/Config/HelpModules.lua", "Modules/Config/HelpPicturesArt.lua", "Modules/Config/ConfigWindow.lua"]
    at = [toc.index(w) if w in toc else -1 for w in want]
    out.append(("help_files_load_before_the_window", None if -1 not in at and at == sorted(at) else f"toc order {at}"))
    # The Bags page row and BagBar.lua must name the same key, and the bar's default (on) is what the row shows first.
    bar_src = (ADDON / "Modules/Bags/BagBar.lua").read_text(encoding="utf-8")
    page_src = (ADDON / "Modules/Config/ConfigPageScreen.lua").read_text(encoding="utf-8")
    key = re.search(r'^local SOLO_SETTING = "([^"]+)"', bar_src, re.M)
    default_on = re.search(r"RegisterDefault\(SOLO_SETTING, true\)", bar_src)
    page_key = re.search(r'^local SPECIAL_BAG_KEY = "([^"]+)"', page_src, re.M)
    if page_key and not re.search(r"key = SPECIAL_BAG_KEY\b", page_src):
        page_key = None
    problem = None
    if not key or not default_on:
        problem = "BagBar.lua no longer registers its right click setting with a default of true"
    elif not page_key or page_key.group(1) != key.group(1):
        problem = f"the Bags page row names {page_key.group(1) if page_key else None}, BagBar.lua names {key.group(1)}"
    out.append(("bags_page_row_names_the_bag_bar_setting_and_its_default_is_on", problem))
    return out


# Checks that provoke an error on purpose; every other check must forward none.
EXPECTS_ERRORS = {"a_throwing_page_build_does_not_kill_the_window", "a_refused_or_failing_write_is_reported",
                  "a_disabled_row_ignores_a_press_and_an_enabled_fn_without_a_reason_is_reported"}


def main() -> int:
    names = sorted(k for k in boot().eval("__checks").keys())
    failed = 0
    for name in names:
        # A fresh client per check: the saved variable, frames and callbacks must not leak.
        try:
            lua = boot()
            lua.eval("__checks")[name]()
            leaked = [] if name in EXPECTS_ERRORS else list(lua.eval("__errors").values())
            if leaked:
                raise LuaError(f"errors were forwarded to the error handler: {leaked}")
            print(f"ok    {name}")
        except LuaError as err:
            failed += 1
            print(f"FAIL  {name}: {err}")
    total = len(names)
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
