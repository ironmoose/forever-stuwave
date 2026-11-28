-- Forever STUwave: class tab detach (FS.ClassTabs)
--
-- Every class tab (ClassShoulder.lua's OWNERS, `also`, FIVE and AMMO defs) can leave the Console's top edge and stand in a
-- frame of its own that /fsedit moves, be turned off one by one, and dock back. This file holds the settings, the loose
-- frames and their three looks; ClassShoulder.lua asks it which mode each def is in and seats the tab through it (its
-- HostPoint, SlotPoint and BlockSize answer from the loose frame while a tab is detached), so the tab files change very little.
-- Design: the tabs detach mockup (framed, buttons only, mini strip), approved 2026-11-25.
--
-- Modes of a tab (Mode(key)): "hidden" (its Show switch is off), "loose" (detached, or ForceDetached is on) and "docked".
-- Settings (profile, account of the active profile like every setting):
--   tabs.show.<key>    default true, the tab's Show switch (a tab that cannot hide, CAN_HIDE false, ignores it)
--   tabs.detach.<key>  default false, detached
--   tabs.look          default "framed", the look of every detached tab: framed, buttons, mini
--   tabs.look.<key>    default "" (use tabs.look), the tab's own look
-- Looks: FRAMED is a plate with outline and glow around the tab's own block (the block, padding included, so the keys sit
-- exactly as docked); BUTTONS has no plate and no border, the frame is only as big as the keys; MINI shrinks the host to
-- 28 px keys (the host's scale, 28 / 38) with one thin line under them. A tab that is hero art rather than keys (mana regen,
-- ammo) has no mini look and reads as buttons. In /fsedit every loose tab wears a name chip (and the buttons look a dashed
-- outline) so it can be found and grabbed; nothing of that shows in play.
-- Reflow (best guess, logged): framed and mini close the gap on the strip, buttons keeps its seat reserved so
-- the other tabs do not jump (ClassShoulder.lua works that out from Reserves(key)).
--
-- ForceDetached(on): while on, every shown tab is loose whatever its setting says (the Console's hub off mode calls it); the
-- setting is not touched, so turning it off puts every tab back where it was.
--
-- COMBAT: the frame is a plain frame, but the tab hosts (secure parents) are anchored to it and scaled, so Stand and Release
-- run out of combat only (ClassShoulder.Refresh parks itself in combat). Painting the editor chip is texture writes.
-- Loads after ClassShoulder.lua, before the tab files. Nothing here is verified in game.

local _, FS = ...

local ClassTabs = FS.ClassTabs or {}
FS.ClassTabs = ClassTabs

local MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"

-- key, shown name, class token (nil: every class that has it), canHide, mini, host frame name. The keys are ClassShoulder's.
local LIST = {
    { key = "shaman", label = "Totems", class = "SHAMAN", canHide = true, mini = true, host = "FSTotemBar" },
    { key = "shamanbuff", label = "Imbue and shield", class = "SHAMAN", canHide = true, mini = true, host = "FSBuffTab" },
    { key = "paladin", label = "Seals and auras", class = "PALADIN", canHide = true, mini = true, host = "FSSealBar" },
    { key = "warrior", label = "Stances", class = "WARRIOR", canHide = false, mini = true, host = "FSStanceBar" },
    { key = "warriorclap", label = "Thunder Clap", class = "WARRIOR", canHide = true, mini = true, host = "FSThunderClapTab" },
    { key = "druid", label = "Shapeshift", class = "DRUID", canHide = true, mini = true, host = "FSShapeshiftTab" },
    { key = "hunter", label = "Call pet", class = "HUNTER", canHide = true, mini = true, host = "FSCallPetTab" },
    { key = "mage", label = "Portals and teleports", class = "MAGE", canHide = true, mini = true, host = "FSPortalsTab" },
    { key = "mageconjure", label = "Food and water", class = "MAGE", canHide = true, mini = true, host = "FSConjureTab" },
    { key = "rogue", label = "Poisons", class = "ROGUE", canHide = true, mini = true, host = "FSPoisonsTab" },
    { key = "warlock", label = "Demons", class = "WARLOCK", canHide = true, mini = true, host = "FSDemonTab" },
    { key = "fivesecond", label = "Mana regen", canHide = true, mini = false, host = "FSFiveSecondTab" },
    { key = "ammo", label = "Ammo", canHide = true, mini = false, host = "FSAmmoTab" },
}
ClassTabs.LIST = LIST
local BY_KEY = {}
for i, tab in ipairs(LIST) do
    tab.layoutId = "classtab_" .. tab.key
    tab.index = i
    BY_KEY[tab.key] = tab
end
ClassTabs.BY_KEY = BY_KEY

local LOOKS = { "framed", "buttons", "mini" }
local LOOK_TEXT = { framed = "Framed", buttons = "Buttons only", mini = "Mini strip" }
ClassTabs.LOOKS, ClassTabs.LOOK_TEXT = LOOKS, LOOK_TEXT
local VALID_LOOK = { framed = true, buttons = true, mini = true }

local C = {
    MINI_KEY = 28,      -- the mini strip's key edge, design px (the docked key is ClassShoulder.C.BTN, 38)
    LINE_GAP = 4,       -- mini: the keys stand this far above the frame's bottom, the thin line is the bottom 1 px
    LINE = 1,
    GLOW_PAD = 4,       -- the framed glow overhangs the plate by Theme.SLICE_CUT2_GLOW_PAD
    DEFAULT_X = 40,     -- default seat of a loose tab (BOTTOMLEFT of the screen, design px) and the step between tabs
    DEFAULT_Y = 220,
    DEFAULT_STEP = 70,
    CHIP_H = 10, CHIP_PAD = 3, CHIP_FONT = 8,
    DASH_ON = 3, DASH_OFF = 3, DASH_MAX = 220,
    FILL = { 0.098, 0.055, 0.180, 1 },      -- the plate: the middle of the mockup's #1d1236 to #140a26
    LINE_ALPHA = 0.8, GLOW_ALPHA = 0.5,
    -- Under the iron themes (Viking, Runestone) the framed plate carries a double frame line 3 px in and a wider corner stair,
    -- which the docked spacing put the keys on: the frame grows this many design px on every side there, so the keys clear it.
    IRON_PAD = 4,
}
ClassTabs.C = C

local settings = {}
local function RegisterDefault(key, value)
    if FS.Config and FS.Config.RegisterDefault then FS.Config.RegisterDefault(key, value) end
end
RegisterDefault("tabs.look", "framed")
for _, tab in ipairs(LIST) do
    tab.showKey, tab.detachKey, tab.lookKey = "tabs.show." .. tab.key, "tabs.detach." .. tab.key, "tabs.look." .. tab.key
    RegisterDefault(tab.showKey, true)
    RegisterDefault(tab.detachKey, false)
    RegisterDefault(tab.lookKey, "")
    -- every loose tab has its own seat entry, so FS.Layout.SetOverride, ReseatAll and the layout editor treat it like any
    -- other piece. noSize: this file sizes the frame (it follows the look); the seat is the frame's bottom left corner.
    if FS.Layout and FS.Layout[tab.layoutId] == nil then
        FS.Layout[tab.layoutId] = {
            point = "BOTTOMLEFT", relPoint = "BOTTOMLEFT", noSize = true,
            x = C.DEFAULT_X, y = C.DEFAULT_Y + (tab.index - 1) * C.DEFAULT_STEP, w = 100, h = 49,
        }
    end
end

local function Get(key, fallback)
    local value = FS.Config and FS.Config.Get and FS.Config.Get(key)
    if value == nil then return fallback end
    return value
end

local function Scale()
    return (FS.Layout and FS.Layout.Scale and FS.Layout.Scale()) or 1
end

local function Metrics()
    local c = FS.ClassShoulder and FS.ClassShoulder.C
    if type(c) ~= "table" then return { BTN = 38, GAP = 4.8, PAD = 6, PT = 6, PB = 5 } end
    return c
end

-- Whether the picked theme is an iron one (Viking, Runestone). Only true at build time, after the swap at ADDON_LOADED: asked
-- from the frame builders and Geometry, never at file scope.
local function IronOn()
    local m = FS.ThemeMaterials
    return m and type(m.IsIron) == "function" and m.IsIron() or false
end

-- Whether a theme other than Synthwave is picked: its tab plate is the same panel chrome every window gets (so Ice and Fire carry
-- their materials on it, and every colour is the theme's own); Synthwave keeps the cut plate it always drew.
local function Picked()
    local id = FS.Theme and FS.Theme.themeId
    return type(id) == "string" and id ~= "synth"
end

-------------------------------------------------------------------------------
-- State
-------------------------------------------------------------------------------

local forced = false
local loose = {}      -- key -> record of a tab standing detached: frame, look, geometry, signature

function ClassTabs.Info(key) return BY_KEY[key] end

function ClassTabs.IsShown(key)
    local tab = BY_KEY[key]
    if not tab then return true end
    if not tab.canHide then return true end
    return Get(tab.showKey, true) ~= false
end

-- true when the tab's Show switch is off (and it can hide): its host has no seat anywhere.
function ClassTabs.IsHidden(key)
    return not ClassTabs.IsShown(key)
end

function ClassTabs.IsForced() return forced end

-- true when the tab is detached by its own setting (ForceDetached does not count: it is a mode, not a choice).
function ClassTabs.IsDetachedSetting(key)
    local tab = BY_KEY[key]
    return tab ~= nil and Get(tab.detachKey, false) == true
end

-- "hidden", "loose" or "docked".
function ClassTabs.Mode(key)
    local tab = BY_KEY[key]
    if not tab then return "docked" end
    if not ClassTabs.IsShown(key) then return "hidden" end
    if forced or Get(tab.detachKey, false) == true then return "loose" end
    return "docked"
end

-- true while the tab stands detached right now (ClassShoulder has seated it), the answer the config page's State reads.
function ClassTabs.IsLoose(key)
    return loose[key] ~= nil
end

-- The look a loose tab wears: its own pick, else the global one, with mini degrading to buttons for a tab without it.
function ClassTabs.Look(key)
    local tab = BY_KEY[key]
    local look = tab and Get(tab.lookKey, "") or ""
    if not VALID_LOOK[look] then look = Get("tabs.look", "framed") end
    if not VALID_LOOK[look] then look = "framed" end
    if look == "mini" and tab and not tab.mini then look = "buttons" end
    return look
end

-- true when a loose tab in this look leaves its seat on the strip empty (the others do not move).
function ClassTabs.Reserves(key)
    return ClassTabs.Look(key) == "buttons"
end

-------------------------------------------------------------------------------
-- Geometry (pure: the frame's size and where the tab's host stands in it)
-------------------------------------------------------------------------------

-- For a block `w` x `h` design px (the docked shoulder's size) in `look` at layout scale `s`: the frame's size in UI units,
-- the host's scale, and the host's offset from the frame's bottom left corner in the HOST's own units.
function ClassTabs.Geometry(look, w, h, s)
    local m = Metrics()
    local keysW, keysH = w - 2 * m.PAD, h - m.PT - m.PB
    if look == "mini" then
        local hs = C.MINI_KEY / m.BTN
        return { look = look, hs = hs, fw = keysW * s * hs, fh = keysH * s * hs + C.LINE_GAP * s,
            ox = -m.PAD * s, oy = (C.LINE_GAP * s) / hs - m.PB * s }
    elseif look == "buttons" then
        return { look = look, hs = 1, fw = keysW * s, fh = keysH * s, ox = -m.PAD * s, oy = -m.PB * s }
    end
    local e = IronOn() and C.IRON_PAD * s or 0
    return { look = "framed", hs = 1, fw = w * s + 2 * e, fh = h * s + 2 * e, ox = e, oy = e }
end

-------------------------------------------------------------------------------
-- The frames and their art
-------------------------------------------------------------------------------

local editing = false
local frames = {}    -- key -> record, kept after Release (the frame is built once)

local function Violet()
    local c = FS.Theme and FS.Theme.COLOR_BORDER
    return c and c[1] or 0.659, c and c[2] or 0.333, c and c[3] or 0.969
end

local function Cyan()
    local c = FS.Theme and FS.Theme.COLOR_POWER
    return c and c[1] or 0.133, c and c[2] or 0.878, c and c[3] or 1
end

local function PlateFill()
    local console = FS.Console
    local top = type(console) == "table" and console.FILL_TOP
    if type(top) == "table" and type(top[1]) == "number" then return top[1], top[2], top[3], 1 end
    local bg = Picked() and FS.Theme and FS.Theme.COLOR_BG
    if bg then return bg[1], bg[2], bg[3], 1 end
    return C.FILL[1], C.FILL[2], C.FILL[3], 1
end

local function BuildArt(frame)
    local Theme = FS.Theme
    local art = {}
    local vr, vg, vb = Violet()
    if Picked() and Theme and Theme.AddPanelChrome then
        -- the theme's panel plate (fill, one stroke, the theme's materials; no glow where it has none) on a frame of its own, so the
        -- mini strip and the buttons look hide it with one switch; the old cut outline is not drawn beside the stroke (a second
        -- stair line under the iron themes)
        local r, g, b = PlateFill()
        art.iron = CreateFrame("Frame", nil, frame)
        art.iron:SetAllPoints(frame)
        art.plate, art.glow, art.outline = Theme.AddPanelChrome(art.iron, { fillColor = { r, g, b, 1 }, bg = "console" })
    elseif Theme and Theme.AddCut2Texture and Theme.SLICE_CUT2_FILL_TEXTURE then
        local r, g, b = PlateFill()
        art.plate = Theme.AddCut2Texture(frame, Theme.SLICE_CUT2_FILL_TEXTURE, { r, g, b, 1 }, "BACKGROUND", -6)
        if Theme.BgTag then Theme.BgTag("console", art.plate) end
        art.outline = Theme.AddCut2Texture(frame, Theme.SLICE_CUT2_OUTLINE_TEXTURE, { vr, vg, vb, C.LINE_ALPHA }, "BORDER", 1)
        art.glow = Theme.AddCut2Texture(frame, Theme.SLICE_CUT2_GLOW_TEXTURE, { vr, vg, vb, C.GLOW_ALPHA }, "BACKGROUND", -7,
            -(Theme.SLICE_CUT2_GLOW_PAD or C.GLOW_PAD))
        if Theme.ApplyNineSlice and Theme.SLICE_CUT2_GLOW_MARGIN then Theme.ApplyNineSlice(art.glow, Theme.SLICE_CUT2_GLOW_MARGIN) end
    else
        art.plate = frame:CreateTexture(nil, "BACKGROUND", nil, -6)
        art.plate:SetAllPoints(frame)
        art.plate:SetColorTexture(C.FILL[1], C.FILL[2], C.FILL[3], 1)
        if Theme and Theme.BgTag then Theme.BgTag("console", art.plate) end
    end
    -- the mini strip's one thin line and its soft copy
    art.line = frame:CreateTexture(nil, "BORDER", nil, 1)
    art.line:SetColorTexture(vr, vg, vb, C.LINE_ALPHA)
    -- (the soft copy is a glow: a theme with none, the iron two and Minimalist, does not draw it; Shades draws its thin one)
    if not (Theme and Theme.FxOn and not Theme.FxOn("glow")) then
        art.lineGlow = frame:CreateTexture(nil, "BACKGROUND", nil, -7)
        art.lineGlow:SetColorTexture(vr, vg, vb, Theme and Theme.GlowScaled and Theme.GlowScaled(0.25) or 0.25)
    end
    return art
end

-- The editor's name chip (every loose tab) and dashed outline (the buttons look): one frame, hidden outside /fsedit.
local function BuildEditor(frame, label)
    local ed = { dashes = {} }
    local holder = CreateFrame("Frame", nil, frame)
    holder:SetAllPoints(frame)
    holder:SetFrameLevel(frame:GetFrameLevel() + 20)
    holder:Hide()
    ed.holder = holder
    local cr, cg, cb = Cyan()
    ed.chip = CreateFrame("Frame", nil, holder)
    ed.chipBg = ed.chip:CreateTexture(nil, "BACKGROUND")
    ed.chipBg:SetAllPoints(ed.chip)
    ed.chipBg:SetColorTexture(0.024, 0.133, 0.169, 1)
    ed.chipEdge = {}
    for i = 1, 4 do
        local edge = ed.chip:CreateTexture(nil, "BORDER")
        edge:SetColorTexture(cr, cg, cb, 1)
        ed.chipEdge[i] = edge
    end
    ed.text = ed.chip:CreateFontString(nil, "OVERLAY")
    if FS.Theme and FS.Theme.ApplyMono then FS.Theme.ApplyMono(ed.text, C.CHIP_FONT, { cr, cg, cb, 1 }) end
    ed.text:SetText(label)
    return ed
end

local function SeatChip(rec)
    local ed, s = rec.ed, Scale()
    if not ed then return end
    local chip = ed.chip
    local w = (ed.text.GetStringWidth and ed.text:GetStringWidth() or 40)
    if type(w) ~= "number" or w ~= w then w = 40 end
    local pad, h = C.CHIP_PAD * s, C.CHIP_H * s
    chip:ClearAllPoints()
    chip:SetPoint("BOTTOMLEFT", rec.frame, "TOPLEFT", 0, 2 * s)
    chip:SetSize(w + 2 * pad, h)
    ed.text:ClearAllPoints()
    ed.text:SetPoint("CENTER", chip, "CENTER", 0, 0)
    local one = math.max(1, s)
    local e = ed.chipEdge
    e[1]:ClearAllPoints(); e[1]:SetPoint("TOPLEFT", chip, "TOPLEFT", 0, 0); e[1]:SetPoint("TOPRIGHT", chip, "TOPRIGHT", 0, 0); e[1]:SetHeight(one)
    e[2]:ClearAllPoints(); e[2]:SetPoint("BOTTOMLEFT", chip, "BOTTOMLEFT", 0, 0); e[2]:SetPoint("BOTTOMRIGHT", chip, "BOTTOMRIGHT", 0, 0); e[2]:SetHeight(one)
    e[3]:ClearAllPoints(); e[3]:SetPoint("TOPLEFT", chip, "TOPLEFT", 0, 0); e[3]:SetPoint("BOTTOMLEFT", chip, "BOTTOMLEFT", 0, 0); e[3]:SetWidth(one)
    e[4]:ClearAllPoints(); e[4]:SetPoint("TOPRIGHT", chip, "TOPRIGHT", 0, 0); e[4]:SetPoint("BOTTOMRIGHT", chip, "BOTTOMRIGHT", 0, 0); e[4]:SetWidth(one)
end

-- The dashed outline round the frame (buttons look in /fsedit), a pooled run of small textures, a few more than needed hidden.
local function SeatDashes(rec)
    local ed, s = rec.ed, Scale()
    if not ed then return end
    local dashes = ed.dashes
    local used = 0
    local cr, cg, cb = Cyan()
    local on, off = C.DASH_ON * s, C.DASH_OFF * s
    local thick = math.max(1, s)
    local function Run(point, x, y, length, horizontal)
        local pos = 0
        while pos < length and used < C.DASH_MAX do
            used = used + 1
            local tex = dashes[used]
            if not tex then
                tex = ed.holder:CreateTexture(nil, "OVERLAY")
                dashes[used] = tex
            end
            local len = math.min(on, length - pos)
            tex:SetColorTexture(cr, cg, cb, 0.9)
            tex:ClearAllPoints()
            if horizontal then
                tex:SetPoint(point, rec.frame, point, x + pos, y)
                tex:SetSize(len, thick)
            else
                tex:SetPoint(point, rec.frame, point, x, y - pos * (point:find("TOP") and 1 or -1))
                tex:SetSize(thick, len)
            end
            tex:Show()
            pos = pos + on + off
        end
    end
    if rec.look == "buttons" then
        local w, h = rec.geo.fw, rec.geo.fh
        Run("TOPLEFT", 0, 0, w, true)
        Run("BOTTOMLEFT", 0, 0, w, true)
        Run("TOPLEFT", 0, 0, h, false)
        Run("TOPRIGHT", 0, 0, h, false)
    end
    for i = used + 1, #dashes do dashes[i]:Hide() end
end

local function PaintEditor(rec)
    local ed = rec.ed
    if not ed then return end
    if editing then
        SeatChip(rec)
        SeatDashes(rec)
        ed.holder:Show()
    else
        ed.holder:Hide()
    end
end

local function PaintLook(rec)
    local art, look = rec.art, rec.look
    local framed = look == "framed"
    if art.iron then art.iron:SetShown(framed) end
    if art.plate then art.plate:SetShown(framed) end
    if art.outline then art.outline:SetShown(framed) end
    if art.glow then art.glow:SetShown(framed) end
    local mini = look == "mini"
    local s = Scale()
    if art.line then
        art.line:ClearAllPoints()
        art.line:SetPoint("BOTTOMLEFT", rec.frame, "BOTTOMLEFT", 0, 0)
        art.line:SetPoint("BOTTOMRIGHT", rec.frame, "BOTTOMRIGHT", 0, 0)
        art.line:SetHeight(math.max(1, C.LINE * s))
        art.line:SetShown(mini)
    end
    if art.lineGlow then
        art.lineGlow:ClearAllPoints()
        art.lineGlow:SetPoint("BOTTOMLEFT", rec.frame, "BOTTOMLEFT", 0, -1 * s)
        art.lineGlow:SetPoint("BOTTOMRIGHT", rec.frame, "BOTTOMRIGHT", 0, -1 * s)
        art.lineGlow:SetHeight(3 * s)
        art.lineGlow:SetShown(mini)
    end
    PaintEditor(rec)
end

local function NewRecord(key)
    local tab = BY_KEY[key]
    local frame = CreateFrame("Frame", "FSClassTab_" .. key, UIParent)
    frame:SetFrameStrata("LOW")
    frame:Hide()
    local rec = { key = key, frame = frame, art = BuildArt(frame), ed = BuildEditor(frame, tab and tab.label or key) }
    return rec
end

local function HostOf(key)
    local tab = BY_KEY[key]
    return tab and _G[tab.host] or nil
end

local function SetHostScale(key, scale)
    local host = HostOf(key)
    if host and host.SetScale and host.GetScale and host:GetScale() ~= scale then host:SetScale(scale) end
end

-- Seats the loose frame for the tab (block `w` x `h` design px) and puts it up. Out of combat only (the host is scaled).
-- Returns true when anything about it changed: it just came, moved to another look or size, so the tab must re-seat.
function ClassTabs.Stand(key, w, h)
    local tab = BY_KEY[key]
    if not tab or InCombatLockdown() then return false end
    local rec = frames[key]
    if not rec then
        rec = NewRecord(key)
        frames[key] = rec
    end
    local s = Scale()
    local look = ClassTabs.Look(key)
    local geo = ClassTabs.Geometry(look, w, h, s)
    local sig = table.concat({ look, geo.fw, geo.fh, geo.hs, geo.ox, geo.oy, s }, ":")
    local was = loose[key] ~= nil
    rec.look, rec.geo = look, geo
    local frame = rec.frame
    if FS.Layout and FS.Layout.Apply then FS.Layout.Apply(frame, tab.layoutId) end
    frame:SetSize(geo.fw, geo.fh)
    SetHostScale(key, geo.hs)
    PaintLook(rec)
    frame:Show()
    loose[key] = rec
    -- the host's offset from the frame's corner, already in the host's own units (Geometry)
    rec.ox, rec.oy = geo.ox, geo.oy
    local changed = not was or rec.sig ~= sig
    rec.sig = sig
    return changed
end

-- Takes the tab's loose frame down (docked again, hidden, or its module off). True when it was standing.
function ClassTabs.Release(key)
    local rec = loose[key]
    if not rec or InCombatLockdown() then return false end
    loose[key] = nil
    rec.sig = nil
    if FS.Layout and FS.Layout._applied then FS.Layout._applied[rec.frame] = nil end
    rec.frame:Hide()
    SetHostScale(key, 1)
    return true
end

-- The record of a tab standing loose: frame, ox and oy (the host's offset in the host's own units), look.
function ClassTabs.Loose(key)
    return loose[key]
end

-- Called with ClassShoulder.Refresh's list: releases every loose tab not in `keep` (key -> true).
function ClassTabs.ReleaseExcept(keep)
    local gone = {}
    for key in pairs(loose) do
        if not keep[key] and ClassTabs.Release(key) then gone[#gone + 1] = key end
    end
    return gone
end

-------------------------------------------------------------------------------
-- Actions (out of combat; the config page and the editor menu call these)
-------------------------------------------------------------------------------

local function Refresh()
    if FS.ClassShoulder and FS.ClassShoulder.Refresh then pcall(FS.ClassShoulder.Refresh) end
end

local function Set(key, value)
    if FS.Config and FS.Config.Set then return FS.Config.Set(key, value) end
    return false
end

-- true when a change can be made now (the secure tab hosts cannot move in combat).
function ClassTabs.CanChange()
    return not InCombatLockdown()
end

function ClassTabs.SetDetached(key, on)
    local tab = BY_KEY[key]
    if not tab or InCombatLockdown() then return false end
    Set(tab.detachKey, on == true)
    Refresh()
    return true
end

-- Dock back: detached off. The tab's seat keeps its saved position for the next time.
function ClassTabs.DockBack(key)
    return ClassTabs.SetDetached(key, false)
end

function ClassTabs.SetShown(key, on)
    local tab = BY_KEY[key]
    if not tab or not tab.canHide then return false end
    Set(tab.showKey, on ~= false)
    Refresh()
    return true
end

function ClassTabs.SetLook(key, look)
    local tab = BY_KEY[key]
    if not tab then return false end
    if look ~= "" and not VALID_LOOK[look] then return false end
    Set(tab.lookKey, look)
    Refresh()
    return true
end

function ClassTabs.SetGlobalLook(look)
    if not VALID_LOOK[look] then return false end
    Set("tabs.look", look)
    Refresh()
    return true
end

-- Puts the loose seat back to its shipped place.
function ClassTabs.ResetPosition(key)
    local tab = BY_KEY[key]
    if not tab then return false end
    local ok = FS.Layout and FS.Layout.ClearOverride and FS.Layout.ClearOverride(tab.layoutId)
    if loose[key] and FS.Layout and FS.Layout.Reseat then FS.Layout.Reseat(tab.layoutId) end
    return ok == true
end

function ClassTabs.IsMoved(key)
    local tab = BY_KEY[key]
    return tab ~= nil and FS.Layout and FS.Layout.IsOverridden and FS.Layout.IsOverridden(tab.layoutId) == true or false
end

-- The hub off contract: on = every shown tab stands detached (its setting is left alone), off = back to the settings.
function ClassTabs.ForceDetached(on)
    on = on == true
    if forced == on then return end
    forced = on
    Refresh()
end

-------------------------------------------------------------------------------
-- /fsedit on the strip: a grip over each docked tab (drag it off to detach), a dashed ghost for each reserved seat, and the
-- dock zone (drop a detached tab there to dock it back). Plain frames, no secure parts: safe in combat to show or hide.
-------------------------------------------------------------------------------

local overlays, ghosts = {}, {}
local zone
local dragging = false

local function ConsoleRoot()
    local console = FS.Console
    if type(console) == "table" and console.root then return console.root end
end

local function Inside(x, y)
    if not (zone and zone:IsShown()) then return false end
    local l, b, r, t = zone:GetLeft(), zone:GetBottom(), zone:GetRight(), zone:GetTop()
    if not (l and b and r and t and x and y) then return false end
    return x >= l and x <= r and y >= b and y <= t
end

local function BuildZone()
    zone = CreateFrame("Frame", nil, UIParent)
    zone:SetFrameStrata("FULLSCREEN_DIALOG")
    zone:SetFrameLevel(20)
    zone:Hide()
    local fill = zone:CreateTexture(nil, "BACKGROUND")
    fill:SetAllPoints(zone)
    fill:SetColorTexture(1, 0.2, 0.7, 0.12)
    zone.fill = fill
    zone.edges = {}
    for i = 1, 4 do
        local e = zone:CreateTexture(nil, "BORDER")
        e:SetColorTexture(1, 0.2, 0.7, 0.8)
        zone.edges[i] = e
    end
    zone.text = zone:CreateFontString(nil, "OVERLAY")
    if FS.Theme and FS.Theme.ApplyMono then FS.Theme.ApplyMono(zone.text, C.CHIP_FONT, { 1, 0.2, 0.7, 1 }) end
    zone.text:SetText("DOCK ZONE")
    zone.text:SetPoint("CENTER", zone, "CENTER", 0, 0)
end

local function SeatZone(root)
    if not zone then BuildZone() end
    local s = Scale()
    local one = math.max(1, s)
    zone:ClearAllPoints()
    zone:SetPoint("BOTTOMLEFT", root, "TOPLEFT", 0, -4 * s)
    zone:SetPoint("TOPRIGHT", root, "TOPRIGHT", 0, 61 * s)
    local e = zone.edges
    e[1]:ClearAllPoints(); e[1]:SetPoint("TOPLEFT"); e[1]:SetPoint("TOPRIGHT"); e[1]:SetHeight(one)
    e[2]:ClearAllPoints(); e[2]:SetPoint("BOTTOMLEFT"); e[2]:SetPoint("BOTTOMRIGHT"); e[2]:SetHeight(one)
    e[3]:ClearAllPoints(); e[3]:SetPoint("TOPLEFT"); e[3]:SetPoint("BOTTOMLEFT"); e[3]:SetWidth(one)
    e[4]:ClearAllPoints(); e[4]:SetPoint("TOPRIGHT"); e[4]:SetPoint("BOTTOMRIGHT"); e[4]:SetWidth(one)
end

local function SeatOverlay(o, root, dx, w, h)
    local s = Scale()
    o.frame:ClearAllPoints()
    o.frame:SetPoint("BOTTOMLEFT", root, "TOPLEFT", dx * s, 0)
    o.frame:SetSize(w * s, h * s)
    o.rec.geo = { fw = w * s, fh = h * s }
    SeatChip(o.rec)
    SeatDashes(o.rec)
    o.rec.ed.holder:Show()
    o.frame:Show()
end

local function NewOverlay(key, ghost)
    local tab = BY_KEY[key]
    local frame = CreateFrame("Frame", nil, UIParent)
    frame:SetFrameStrata("FULLSCREEN_DIALOG")
    frame:SetFrameLevel(30)
    local rec = { key = key, frame = frame, look = "buttons", geo = { fw = 10, fh = 10 } }
    rec.ed = BuildEditor(frame, (tab and tab.label or key) .. (ghost and " (reserved)" or ""))
    if ghost then rec.ed.holder:SetAlpha(0.55) end
    local o = { frame = frame, rec = rec, key = key, ghost = ghost }
    if not ghost then
        frame:EnableMouse(true)
        frame:SetMovable(true)
        frame:RegisterForDrag("LeftButton")
        frame:SetScript("OnDragStart", function(self)
            if InCombatLockdown() or not editing then return end
            dragging = true
            if zone then zone:Show() end
            self:StartMoving()
        end)
        frame:SetScript("OnDragStop", function(self)
            self:StopMovingOrSizing()
            dragging = false
            local cx, cy = self:GetCenter()
            if InCombatLockdown() or Inside(cx, cy) then
                ClassTabs.EditorSync()
                return
            end
            local l, b = self:GetLeft(), self:GetBottom()
            local s = Scale()
            if l and b and tab and FS.Layout and FS.Layout.SetOverride then
                FS.Layout.SetOverride(tab.layoutId, l / s, b / s)
                ClassTabs.SetDetached(key, true)
            end
            ClassTabs.EditorSync()
            if FS.LayoutEdit and FS.LayoutEdit.RefreshHandles then FS.LayoutEdit.RefreshHandles() end
        end)
    end
    return o
end

-- Brings the strip overlays in line with the strip (called by ClassShoulder.Refresh and when editing starts or ends).
function ClassTabs.EditorSync()
    local SH = FS.ClassShoulder
    local root = ConsoleRoot()
    local want = editing and root and SH and SH.EachDocked
    if not want then
        for _, o in pairs(overlays) do o.frame:Hide() end
        for _, o in pairs(ghosts) do o.frame:Hide() end
        if zone then zone:Hide() end
        return
    end
    local seen, gseen = {}, {}
    SH.EachDocked(function(key, dx, w, h)
        if not BY_KEY[key] then return end
        seen[key] = true
        local o = overlays[key] or NewOverlay(key, false)
        overlays[key] = o
        if not (dragging and o.frame.IsMouseOver and o.frame:IsMouseOver()) then SeatOverlay(o, root, dx, w, h) end
    end)
    SH.EachReserved(function(key, dx, w, h)
        gseen[key] = true
        local o = ghosts[key] or NewOverlay(key, true)
        ghosts[key] = o
        SeatOverlay(o, root, dx, w, h)
    end)
    for k, o in pairs(overlays) do if not seen[k] then o.frame:Hide() end end
    for k, o in pairs(ghosts) do if not gseen[k] then o.frame:Hide() end end
    local any = false
    for _ in pairs(loose) do any = true break end
    SeatZone(root)
    zone:SetShown(any or dragging)
end

-- The editor's grip over a docked tab, or its ghost over a reserved seat (nil when none stands); the dock zone with key nil.
function ClassTabs.EditorFrame(key, ghost)
    if key == nil then return zone end
    local o = (ghost and ghosts or overlays)[key]
    return o and o.frame.IsShown(o.frame) and o.frame or nil
end

-- LayoutEdit calls this after any handle drop: a detached tab let go over the dock zone docks back.
function ClassTabs.OnEditDrop(id)
    if InCombatLockdown() then return end
    for _, tab in ipairs(LIST) do
        if tab.layoutId == id and loose[tab.key] then
            local h = FS.LayoutEdit and FS.LayoutEdit.GetHandle and FS.LayoutEdit.GetHandle(id)
            if h and h.GetCenter and zone then
                local cx, cy = h:GetCenter()
                if Inside(cx, cy) then
                    ClassTabs.DockBack(tab.key)
                    if FS.LayoutEdit.RefreshHandles then FS.LayoutEdit.RefreshHandles() end
                end
            end
            return
        end
    end
end

-------------------------------------------------------------------------------
-- Events
-------------------------------------------------------------------------------

-- Each setting re-seats the tabs on change (a profile import or a reset writes through Config.Set too).
if FS.Config and FS.Config.OnChange then
    FS.Config.OnChange("tabs.look", function() Refresh() end)
    for _, tab in ipairs(LIST) do
        for _, key in ipairs({ tab.showKey, tab.detachKey, tab.lookKey }) do
            FS.Config.OnChange(key, function() Refresh() end)
        end
    end
end
if FS.Config and FS.Config.OnProfileChange then FS.Config.OnProfileChange(Refresh) end

local events = CreateFrame("Frame")
events:RegisterEvent("PLAYER_LOGIN")
events:SetScript("OnEvent", function()
    if FS.LayoutEdit and FS.LayoutEdit.OnEditChanged then
        FS.LayoutEdit.OnEditChanged(function(on)
            editing = on == true
            for _, rec in pairs(loose) do PaintEditor(rec) end
            ClassTabs.EditorSync()
        end)
    end
    if FS.LayoutEdit and FS.LayoutEdit.IsEditing and FS.LayoutEdit.IsEditing() then editing = true end
end)
