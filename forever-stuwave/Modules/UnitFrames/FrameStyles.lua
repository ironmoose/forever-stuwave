-- Forever STUwave: whole frame styles
-- Player, target, focus and boss can wear one of five whole frame looks, picked by bars.<frame>.frameStyle:
--   og        today's cut corner frame (nothing here runs; the frame draws as it always did)
--   fighting  portrait box, tapered health and power bars, name plate; no VS piece, player and target move on their own
--   ring      a ring of dashes around the portrait: health outside, power inside (needs Texture:SetRotation, live check)
--   arcade    plate (bezel, panel, glass or none), LED block bars and 7 segment numbers (FSSegment font)
--   minimal   name, a number and a thin health line, optionally a thinner power line under it
-- UnitFrames.lua builds the OG frame and calls in here: Height / HealthHeight / PowerHeight / Fmt answer for the style
-- (nil means "the frame's own"), Seat re-seats the built pieces after the OG seating ran, Update and Preview fill the
-- style's own pieces, OnHealth / OnPower follow a bar tick.
--
-- 12.0 limit: health and power are secret. Every bar is the engine's own StatusBar fill (a tapered or tiled texture the
-- engine crops), the ring is lit by an engine alpha curve over the percent (UnitHealthPercent with a step curve per dash),
-- the damage trail is a second StatusBar the engine smooths. Nothing is compared, added or divided in Lua.
-- Pending the owner's review in game: the ring (rotation and the curves), the tapered fill crop, the reverse fill.

local _, FS = ...

local Style = FS.FrameStyle
if not Style then return end

local IsSecret = FS.IsSecret or function() return false end
local Theme = FS.Theme
local function Bind(t, token)
    local T = FS.Theme
    if T and type(T.bound) == "table" and type(T.Bind) == "function" then return T.Bind(t, token) end
    return t
end

local Styles = {}
FS.FrameStyles = Styles

local TEX = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
local SEG_FONT = "Interface\\AddOns\\forever-stuwave\\Media\\Fonts\\FSSegment-Regular.ttf"
local FLAT = Theme and Theme.FLAT_TEXTURE or "Interface\\Buttons\\WHITE8X8"
local ORBITRON = Theme and Theme.FONT_ORBITRON or "Fonts\\FRIZQT__.TTF"
local VIOLET = Bind({ 0.659, 0.333, 0.969, 1 }, "COLOR_BORDER")
local HOSTILE = { 1, 0.027, 0.227, 1 }
local PINK = Bind({ 1, 0.180, 0.592, 1 }, "COLOR_HEALTH")
local CYAN = Bind({ 0.133, 0.878, 1, 1 }, "COLOR_MANA")
local AMBER = { 1, 0.7137, 0.2824, 1 }
local MUTED = Bind({ 0.616, 0.576, 0.769, 1 }, "COLOR_MUTED")
-- The track and bar edge of the Fighting frame and the portrait box (#0a0416, #3a2168): the bar track and bar border tokens.
local TRACK = Bind({ 0.039, 0.016, 0.086 }, "COLOR_BAR_TRACK")
local BAR_EDGE = Bind({ 0.227, 0.129, 0.408 }, "COLOR_BAR_BORDER")
local FG_TRACK = Bind({ 0.027, 0.012, 0.055 }, "COLOR_BAR_TRACK")      -- the tint over the baked (white) bar track of the fg style
local ARCADE_INK = Bind({ 0.02, 0.008, 0.031 }, "COLOR_BAR_TRACK")      -- the arcade plate
local ARCADE_GLASS = Bind({ 0.094, 0.039, 0.22 }, "COLOR_BAR_TRACK")    -- its glass look (drawn at half alpha)
local PLATE_BG = Bind({ 0.071, 0.039, 0.122 }, "COLOR_BAR_TRACK")   -- the name plate behind a unit frame's name

Styles.UNIT4 = { player = true, target = true, focus = true, boss = true }
Styles.LAYOUT = {
    fighting = { portrait = 64, gap = 8, hp = 26, mp = 10, plate = 20, barGap = 3 },
    arcade = { pad = 8, header = 16, gap = 6, row = 14, rowGap = 5, label = 22, digits = 64 },
    minimal = { row = 22, gap = 4, tail = 2, powerGap = 2 },
    ring = { height = 120, outer = 76, dash = 7, inner = 28, innerDash = 5, outerCount = 28, innerCount = 20 },
}

local KNOWN = { og = true, fighting = true, ring = true, arcade = true, minimal = true }

local function Plain(value) return not IsSecret(value) end

-------------------------------------------------------------------------------
-- Which style a frame wears
-------------------------------------------------------------------------------

local function RotationAvailable()
    local ok, tex = pcall(function()
        local f = CreateFrame("Frame")
        return f:CreateTexture(nil, "ARTWORK")
    end)
    return ok and tex and type(tex.SetRotation) == "function"
end
local rotationOk
function Styles.RingAvailable()
    if rotationOk == nil then rotationOk = RotationAvailable() == true end
    return rotationOk
end

-- The style id a frame draws: unknown values, frames other than the four unit frames and a ring this client cannot
-- rotate for all read as og.
function Styles.Of(f)
    local key = f and f.styleKey
    if not (key and Styles.UNIT4[key]) then return "og" end
    local id = Style.Get(key, "frameStyle")
    if not KNOWN[id] then return "og" end
    if id == "ring" and not Styles.RingAvailable() then return "og" end
    return id
end

function Styles.IsStyled(f) return Styles.Of(f) ~= "og" end

-- Which of the styles the pick offers on this client.
function Styles.Available(id)
    if id == "ring" then return Styles.RingAvailable() end
    return KNOWN[id] == true
end

-- Mirror: Auto keeps the frame's own side (target, focus and boss face left), Off and On force it.
function Styles.Mirrored(f)
    local pick = Style.Get(f.styleKey, "mirror")
    if pick == "on" then return true end
    if pick == "off" then return false end
    return f.baseMirrored == true
end

local function Num(f, suffix) return Style.Number(f.styleKey, suffix) end

-------------------------------------------------------------------------------
-- Answers UnitFrames.lua asks for (nil = the OG frame's own)
-------------------------------------------------------------------------------

function Styles.HealthHeight(f)
    local id = Styles.Of(f)
    local L = Styles.LAYOUT
    if id == "fighting" then return L.fighting.hp end
    if id == "arcade" then return L.arcade.row end
    if id == "minimal" then return math.max(1, Num(f, "mlThick")) end
    if id == "ring" then return 2 end
    return nil
end

function Styles.PowerHeight(f)
    local id = Styles.Of(f)
    if id == "og" then return FS.FrameParts and FS.FrameParts.PowerHeight(f) end
    local L = Styles.LAYOUT
    local wanted = Num(f, "mpH") > 0
    if id == "fighting" then return wanted and L.fighting.mp or 0 end
    if id == "arcade" then return wanted and L.arcade.row or 0 end
    if id == "minimal" then return Style.Get(f.styleKey, "mlPower") == true and math.max(1, Num(f, "mlThick") - 1) or 0 end
    if id == "ring" then return 0 end
    return nil
end

function Styles.Height(f, showPower)
    local id = Styles.Of(f)
    local L = Styles.LAYOUT
    if id == "fighting" then return L.fighting.portrait end
    if id == "ring" then return L.ring.height end
    local power = Styles.PowerHeight(f) or 0
    if id == "arcade" then
        local a = L.arcade
        local h = 2 * a.pad + a.header + a.gap + a.row
        if showPower and power > 0 then h = h + a.rowGap + power end
        return h
    end
    if id == "minimal" then
        local m = L.minimal
        local h = m.row + m.gap + Styles.HealthHeight(f) + m.tail
        if showPower and power > 0 then h = h + m.powerGap + power end
        return h
    end
    return nil
end

-- The text format of a bar: the player's own pick when stored, else the style's (percent), and no power text where the
-- bar is too thin to carry one.
function Styles.Fmt(f, suffix)
    local key = f.styleKey
    local id = Styles.Of(f)
    if id == "og" then
        local parts = FS.FrameParts and FS.FrameParts.Fmt(f, suffix)
        return parts or Style.Get(key, suffix)
    end
    if suffix == "mpFmt" and (id == "fighting" or id == "minimal" or id == "ring") then return "none" end
    if Style.IsStored(key, suffix) then return Style.Get(key, suffix) end
    return "percent"
end

-------------------------------------------------------------------------------
-- Small builders
-------------------------------------------------------------------------------

local function Solid(parent, layer, r, g, b, a)
    local t = parent:CreateTexture(nil, layer or "BACKGROUND")
    t:SetColorTexture(r, g, b, a or 1)
    return t
end

local function Fonted(fs, path, size, color, flags)
    if Theme and Theme.ApplyFontGeneric then
        Theme.ApplyFontGeneric(fs, path, size, color, flags or "")
    else
        pcall(fs.SetFont, fs, path, size, flags or "")
        if color then fs:SetTextColor(color[1], color[2], color[3], color[4] or 1) end
    end
end

local function Label(parent, size, color)
    local fs = parent:CreateFontString(nil, "OVERLAY")
    Fonted(fs, ORBITRON, size, color)
    return fs
end

local function Hide(part) if part then part:Hide() end end

local function Sides(parent, thick, r, g, b, a)
    local out = {}
    for _, side in ipairs({ "TOP", "BOTTOM", "LEFT", "RIGHT" }) do
        local t = Solid(parent, "BORDER", r, g, b, a)
        if side == "TOP" or side == "BOTTOM" then
            t:SetPoint(side .. "LEFT", parent, side .. "LEFT", 0, 0)
            t:SetPoint(side .. "RIGHT", parent, side .. "RIGHT", 0, 0)
            t:SetHeight(thick)
        else
            t:SetPoint("TOP" .. side, parent, "TOP" .. side, 0, 0)
            t:SetPoint("BOTTOM" .. side, parent, "BOTTOM" .. side, 0, 0)
            t:SetWidth(thick)
        end
        out[#out + 1] = t
    end
    return out
end

local function Tint(list, r, g, b, a)
    for _, t in ipairs(list) do t:SetVertexColor(r, g, b, a or 1) end
end

local function ShowAll(list, on)
    for _, t in ipairs(list) do t:SetShown(on) end
end

-- Takes the cut chrome off a pill bar and parks its look under a marker, so UnitFrames' own corner-mask re-show (which
-- reads fsLook) leaves it alone. The next ApplyStyle puts the player's look back first and this runs again after it.
local function FreeBar(bar)
    bar.fsLook = "fs-style"
    if bar.fsChromeHost then bar.fsChromeHost:Hide() end
    if bar.fsBorderHost then bar.fsBorderHost:Hide() end
    if bar.cornerMask then bar.cornerMask:Hide() end
    if bar.fsFlatChrome then bar.fsFlatChrome:Hide() end
end

local function SeatPill(bar, height, inset)
    if bar.fsPillHeight ~= height or bar.fsPillInset ~= inset then bar:SetPillHeight(height, inset) end
end

local function SetFill(bar, path, tile)
    local tex = bar:GetStatusBarTexture()
    if not tex then return end
    tex:SetTexture(path, tile and "REPEAT" or "CLAMP", "CLAMP")
    if tex.SetHorizTile then tex:SetHorizTile(tile == true) end
end

local function Caret(bar, on)
    local host = bar.caret and bar.caret.host
    if host then host:SetShown(on) end
end

local function Overlays(bar, on)
    if bar.healOverlay then bar.healOverlay:SetShown(on) end
    if bar.absorbOverlay then bar.absorbOverlay:SetShown(on) end
end

local function Shadow(fs, on)
    if on then
        fs:SetShadowColor(0, 0, 0, 1)
        fs:SetShadowOffset(1, -1)
    else
        fs:SetShadowColor(0, 0, 0, 0)
        fs:SetShadowOffset(0, 0)
    end
end

local function Parts(f)
    local x = f.fsx
    if not x then
        x = {}
        f.fsx = x
    end
    return x
end

-------------------------------------------------------------------------------
-- Restore: back to the OG frame
-------------------------------------------------------------------------------

local function Restore(f, x)
    x.styled = nil
    local visual = f.visual
    for _, name in ipairs({ "fg", "ar", "rg", "ml" }) do
        local part = x[name]
        if part then part.root:Hide() end
    end
    f.fillHost:Show()
    f.borderHost:Show()
    for _, bar in ipairs({ f.health, f.power }) do
        if bar.SetReverseFill then bar:SetReverseFill(false) end
        local inset = Theme and Theme.BAR_FILL_INSET or 1
        local want = bar == f.health and Num(f, "hpH") or Num(f, "mpH")
        if want > 0 and (bar.fsPillHeight ~= want or bar.fsPillInset ~= inset) then bar:SetPillHeight(want, inset) end
        bar.shell:SetAlpha(1)
        Caret(bar, true)
        Overlays(bar, true)
        local tex = bar:GetStatusBarTexture()
        if tex then tex:SetAlpha(1) end
    end
    local padX, padY = Style.PadX(visual), Style.UNIT.PAD_Y
    f.nameRow:ClearAllPoints()
    f.nameRow:SetPoint("TOPLEFT", visual, "TOPLEFT", padX, -padY)
    f.nameRow:SetPoint("TOPRIGHT", visual, "TOPRIGHT", -padX, -padY)
    if f.preview then f.power.shell:SetShown(Num(f, "mpH") > 0) end
    f.health.text:SetShadowOffset(0, 0)
    f.power.text:SetShadowOffset(0, 0)
    local mana = Theme.COLOR_MANA or Theme.COLOR_POWER
    f.power:SetStatusBarColor(mana[1], mana[2], mana[3], mana[4] or 1)
    f.health:SetStatusBarColor(Theme.COLOR_HEALTH[1], Theme.COLOR_HEALTH[2], Theme.COLOR_HEALTH[3], Theme.COLOR_HEALTH[4] or 1)
    f.name:SetShadowOffset(1, -1)
end

-------------------------------------------------------------------------------
-- Minimal line
-------------------------------------------------------------------------------

local function BuildMinimal(f, x)
    local root = CreateFrame("Frame", nil, f.visual)
    root:SetAllPoints(f.visual)
    root:SetFrameLevel(f.visual:GetFrameLevel())
    local part = { root = root }
    part.hpTrack = Solid(f.health.shell, "BACKGROUND", BAR_EDGE[1], BAR_EDGE[2], BAR_EDGE[3], 1)
    part.hpTrack:SetAllPoints(f.health.shell)
    part.mpTrack = Solid(f.power.shell, "BACKGROUND", BAR_EDGE[1], BAR_EDGE[2], BAR_EDGE[3], 0.55)
    part.mpTrack:SetAllPoints(f.power.shell)
    x.ml = part
    return part
end

local function SeatMinimal(f, x)
    local part = x.ml or BuildMinimal(f, x)
    local L = Styles.LAYOUT.minimal
    part.root:Show()
    f.glowHost:Hide(); f.fillHost:Hide(); f.borderHost:Hide()
    local row, health, power = f.nameRow, f.health, f.power
    row:ClearAllPoints()
    row:SetPoint("TOPLEFT", f.visual, "TOPLEFT", 0, 0)
    row:SetPoint("TOPRIGHT", f.visual, "TOPRIGHT", 0, 0)
    row:SetHeight(L.row)
    row:Show()
    health.shell:ClearAllPoints()
    health.shell:SetPoint("TOPLEFT", row, "BOTTOMLEFT", 0, -L.gap)
    health.shell:SetPoint("TOPRIGHT", row, "BOTTOMRIGHT", 0, -L.gap)
    FreeBar(health); SeatPill(health, Styles.HealthHeight(f), 0)
    SetFill(health, FLAT, false)
    part.hpTrack:Show()
    Caret(health, false)
    local text = health.text
    text:ClearAllPoints()
    if f.mirrored then
        text:SetPoint("LEFT", f.levelBadge, "RIGHT", 6, 0)
        f.name:ClearAllPoints()
        f.name:SetPoint("RIGHT", f.raidMarker, "LEFT", -4, 0)
        f.name:SetPoint("LEFT", text, "RIGHT", 6, 0)
    else
        text:SetPoint("RIGHT", f.levelBadge, "LEFT", -6, 0)
        f.name:ClearAllPoints()
        f.name:SetPoint("LEFT", f.raidMarker, "RIGHT", 4, 0)
        f.name:SetPoint("RIGHT", text, "LEFT", -6, 0)
    end
    if Styles.PowerHeight(f) > 0 then
        power.shell:ClearAllPoints()
        power.shell:SetPoint("TOPLEFT", health.shell, "BOTTOMLEFT", 0, -L.powerGap)
        power.shell:SetPoint("TOPRIGHT", health.shell, "BOTTOMRIGHT", 0, -L.powerGap)
        FreeBar(power); SeatPill(power, Styles.PowerHeight(f), 0)
        SetFill(power, FLAT, false)
        part.mpTrack:Show()
        Caret(power, false)
    end
    power.text:Hide()
end

-------------------------------------------------------------------------------
-- Arcade readout
-------------------------------------------------------------------------------

local function BuildArcade(f, x)
    local root = CreateFrame("Frame", nil, f.visual)
    root:SetAllPoints(f.visual)
    root:SetFrameLevel(f.visual:GetFrameLevel())
    local part = { root = root }
    -- the plate: one frame, so style and opacity touch only it (bars, text and lit blocks stay full bright)
    local plate = CreateFrame("Frame", nil, root)
    plate:SetAllPoints(root)
    part.plate = plate
    part.fill = Solid(plate, "BACKGROUND", ARCADE_INK[1], ARCADE_INK[2], ARCADE_INK[3], 1)
    part.fill:SetAllPoints(plate)
    -- the flat fill only: the bezel and glass share the plate's own Background opacity, the global setting reaches the fill
    if Theme.BgTag then Theme.BgTag("unit", part.fill) end
    part.bezel = Sides(plate, 4, 0.173, 0.173, 0.227, 1)
    part.glass = Sides(plate, 1, 1, 1, 1, 0.28)
    part.hpLabel = Label(root, 10, MUTED); part.hpLabel:SetText("HP")
    part.mpLabel = Label(root, 10, MUTED); part.mpLabel:SetText("MP")
    x.ar = part
    return part
end

local function SeatArcade(f, x)
    local part = x.ar or BuildArcade(f, x)
    local a = Styles.LAYOUT.arcade
    local key = f.styleKey
    part.root:Show()
    f.glowHost:Hide(); f.fillHost:Hide(); f.borderHost:Hide()
    local bg = Style.Get(key, "arBg")
    part.plate:SetShown(bg ~= "none")
    part.plate:SetAlpha(Num(f, "arBgAlpha") / 100)
    if bg == "glass" then
        part.fill:SetColorTexture(ARCADE_GLASS[1], ARCADE_GLASS[2], ARCADE_GLASS[3], 0.5)
    else
        part.fill:SetColorTexture(ARCADE_INK[1], ARCADE_INK[2], ARCADE_INK[3], 1)
    end
    ShowAll(part.bezel, bg == "bezel")
    ShowAll(part.glass, bg == "glass")
    local shadow = Style.Get(key, "arShadow") == true

    local row, health, power = f.nameRow, f.health, f.power
    row:ClearAllPoints()
    row:SetPoint("TOPLEFT", f.visual, "TOPLEFT", a.pad + 2, -a.pad)
    row:SetPoint("TOPRIGHT", f.visual, "TOPRIGHT", -(a.pad + 2), -a.pad)
    row:SetHeight(a.header)
    row:Show()

    health.shell:ClearAllPoints()
    health.shell:SetPoint("TOPLEFT", row, "BOTTOMLEFT", a.label, -a.gap)
    health.shell:SetPoint("TOPRIGHT", row, "BOTTOMRIGHT", -a.digits, -a.gap)
    FreeBar(health)
    SeatPill(health, a.row, 1)
    if Style.LookAvailable("led", key) and FS.FrameHelpers and FS.FrameHelpers.SetBarLook then
        health.fsLook = nil
        FS.FrameHelpers.SetBarLook(health, "led")
    end
    part.hpLabel:ClearAllPoints()
    part.hpLabel:SetPoint("RIGHT", health.shell, "LEFT", -4, 0)
    part.hpLabel:Show()
    Caret(health, false)
    local hpText = health.text
    hpText:ClearAllPoints()
    hpText:SetPoint("LEFT", health.shell, "RIGHT", 6, 0)
    Fonted(hpText, SEG_FONT, 16, Theme.COLOR_TEXT_WHITE, "")
    Shadow(hpText, shadow)

    local showPower = Styles.PowerHeight(f) > 0
    part.mpLabel:SetShown(showPower)
    if showPower then
        power.shell:ClearAllPoints()
        power.shell:SetPoint("TOPLEFT", health.shell, "BOTTOMLEFT", 0, -a.rowGap)
        power.shell:SetPoint("TOPRIGHT", health.shell, "BOTTOMRIGHT", 0, -a.rowGap)
        FreeBar(power)
        SeatPill(power, a.row, 1)
        if FS.FrameHelpers and FS.FrameHelpers.SetBarLook then
            power.fsLook = nil
            FS.FrameHelpers.SetBarLook(power, "led")
        end
        part.mpLabel:ClearAllPoints()
        part.mpLabel:SetPoint("RIGHT", power.shell, "LEFT", -4, 0)
        Caret(power, false)
        local mpText = power.text
        mpText:ClearAllPoints()
        mpText:SetPoint("LEFT", power.shell, "RIGHT", 6, 0)
        Fonted(mpText, SEG_FONT, 16, Theme.COLOR_TEXT_WHITE, "")
        Shadow(mpText, shadow)
    end
    Shadow(part.hpLabel, shadow); Shadow(part.mpLabel, shadow)
    Shadow(f.name, shadow)
end

-------------------------------------------------------------------------------
-- Fighting game
-------------------------------------------------------------------------------

-- Blade and Minimalist bake the bars without their lean under the same names (Theme.Tex answers the path).
local function Pick(mirrored, name)
    local path = TEX .. name .. (mirrored and "_r.tga" or ".tga")
    return Theme and Theme.Tex and Theme.Tex(path) or path
end

local function BuildFighting(f, x)
    local L = Styles.LAYOUT.fighting
    local root = CreateFrame("Frame", nil, f.visual)
    root:SetAllPoints(f.visual)
    root:SetFrameLevel(f.visual:GetFrameLevel())
    local part = { root = root }

    local box = CreateFrame("Frame", nil, root)
    box:SetSize(L.portrait, L.portrait)
    part.box = box
    part.boxBg = Solid(box, "BACKGROUND", TRACK[1], TRACK[2], TRACK[3], 1)
    part.boxBg:SetAllPoints(box)
    part.boxEdge = Sides(box, 3, 1, 1, 1, 1)
    part.face = box:CreateTexture(nil, "ARTWORK")
    part.face:SetPoint("TOPLEFT", box, "TOPLEFT", 5, -5)
    part.face:SetPoint("BOTTOMRIGHT", box, "BOTTOMRIGHT", -5, 5)

    -- the name plate: dark, with a coloured line under it
    local plate = CreateFrame("Frame", nil, root)
    plate:SetFrameLevel(root:GetFrameLevel())
    part.plate = plate
    part.plateBg = Solid(plate, "BACKGROUND", PLATE_BG[1], PLATE_BG[2], PLATE_BG[3], 0.9)
    part.plateBg:SetAllPoints(plate)
    part.plateLine = Solid(plate, "BORDER", 1, 1, 1, 1)
    part.plateLine:SetPoint("BOTTOMLEFT", plate, "BOTTOMLEFT", 0, 0)
    part.plateLine:SetPoint("BOTTOMRIGHT", plate, "BOTTOMRIGHT", 0, 0)
    part.plateLine:SetHeight(2)

    for _, which in ipairs({ { "hp", f.health }, { "mp", f.power } }) do
        local name, bar = which[1], which[2]
        local shell = bar.shell
        local under = CreateFrame("Frame", nil, shell)
        under:SetAllPoints(shell)
        under:SetFrameLevel(shell:GetFrameLevel())
        part[name .. "Track"] = under:CreateTexture(nil, "BACKGROUND")
        part[name .. "Track"]:SetAllPoints(under)
        local over = CreateFrame("Frame", nil, shell)
        over:SetAllPoints(shell)
        over:SetFrameLevel(shell:GetFrameLevel() + 2)
        part[name .. "Edge"] = over:CreateTexture(nil, "OVERLAY")
        part[name .. "Edge"]:SetAllPoints(over)
        part[name .. "Under"], part[name .. "Over"] = under, over
    end

    -- the damage trail: a second bar behind the health fill that the engine eases, so it lags a drop
    local trail = CreateFrame("StatusBar", nil, f.health.shell)
    trail:SetFrameLevel(f.health.shell:GetFrameLevel() + 0)
    trail:SetStatusBarTexture(FLAT)
    trail:SetStatusBarColor(AMBER[1], AMBER[2], AMBER[3], 1)
    trail:SetMinMaxValues(0, 1)
    trail:SetValue(0)
    part.trail = trail
    x.fg = part
    return part
end

local function InterpolationMode()
    local e = _G.Enum
    return e and e.StatusBarInterpolation and e.StatusBarInterpolation.ExponentialEaseOut
end

local function FightingPlate(f, part)
    local L = Styles.LAYOUT.fighting
    local hasPower = f.power.shell:IsShown()
    local anchor = hasPower and f.power.shell or f.health.shell
    part.plate:ClearAllPoints()
    part.plate:SetPoint("TOPLEFT", anchor, "BOTTOMLEFT", 0, -L.barGap)
    part.plate:SetPoint("TOPRIGHT", anchor, "BOTTOMRIGHT", 0, -L.barGap)
    part.plate:SetHeight(L.plate)
    f.nameRow:ClearAllPoints()
    f.nameRow:SetPoint("TOPLEFT", part.plate, "TOPLEFT", 4, 0)
    f.nameRow:SetPoint("BOTTOMRIGHT", part.plate, "BOTTOMRIGHT", -4, 0)
end

local function SeatFighting(f, x)
    local part = x.fg or BuildFighting(f, x)
    local L = Styles.LAYOUT.fighting
    local mirrored = f.mirrored == true
    local side = mirrored and HOSTILE or VIOLET
    part.root:Show()
    f.glowHost:Hide(); f.fillHost:Hide(); f.borderHost:Hide()

    part.box:ClearAllPoints()
    part.box:SetPoint(mirrored and "TOPRIGHT" or "TOPLEFT", f.visual, mirrored and "TOPRIGHT" or "TOPLEFT", 0, 0)
    Tint(part.boxEdge, side[1], side[2], side[3], 1)
    part.plateLine:SetVertexColor(side[1], side[2], side[3], 1)

    local colLeft = mirrored and 0 or (L.portrait + L.gap)
    local colRight = mirrored and -(L.portrait + L.gap) or 0
    local health, power = f.health, f.power
    health.shell:ClearAllPoints()
    health.shell:SetPoint("TOPLEFT", f.visual, "TOPLEFT", colLeft, 0)
    health.shell:SetPoint("TOPRIGHT", f.visual, "TOPRIGHT", colRight, 0)
    FreeBar(health); SeatPill(health, L.hp, 2)
    SetFill(health, Pick(mirrored, "fg_hp_fill"), false)
    if health.SetReverseFill then health:SetReverseFill(mirrored) end
    part.hpTrack:SetTexture(Pick(mirrored, "fg_hp_track"))
    part.hpTrack:SetVertexColor(FG_TRACK[1], FG_TRACK[2], FG_TRACK[3], 1)
    part.hpEdge:SetTexture(Pick(mirrored, "fg_hp_edge"))
    part.hpEdge:SetVertexColor(side[1], side[2], side[3], 1)
    Caret(health, false)
    Overlays(health, not mirrored)

    local trail = part.trail
    trail:ClearAllPoints()
    trail:SetPoint("TOPLEFT", health.shell, "TOPLEFT", 2, -2)
    trail:SetPoint("BOTTOMRIGHT", health.shell, "BOTTOMRIGHT", -2, 2)
    trail:GetStatusBarTexture():SetTexture(Pick(mirrored, "fg_hp_fill"))
    if trail.SetReverseFill then trail:SetReverseFill(mirrored) end
    trail:SetShown(Style.Get(f.styleKey, "fgTrail") == true)

    local showPower = Styles.PowerHeight(f) > 0
    if showPower then
        power.shell:ClearAllPoints()
        power.shell:SetPoint("TOPLEFT", health.shell, "BOTTOMLEFT", 0, -L.barGap)
        power.shell:SetPoint("TOPRIGHT", health.shell, "BOTTOMRIGHT", 0, -L.barGap)
        FreeBar(power); SeatPill(power, L.mp, 1)
        SetFill(power, Pick(mirrored, "fg_mp_fill"), false)
        if power.SetReverseFill then power:SetReverseFill(mirrored) end
        part.mpTrack:SetTexture(Pick(mirrored, "fg_mp_track"))
        part.mpTrack:SetVertexColor(FG_TRACK[1], FG_TRACK[2], FG_TRACK[3], 1)
        part.mpEdge:SetTexture(Pick(mirrored, "fg_mp_edge"))
        part.mpEdge:SetVertexColor(BAR_EDGE[1], BAR_EDGE[2], BAR_EDGE[3], 1)
        Caret(power, false)
    end
    part.mpUnder:SetShown(showPower); part.mpOver:SetShown(showPower)
    power.text:Hide()

    FightingPlate(f, part)
    -- level chip on the portrait's corner; the name takes the plate
    f.levelBadge:ClearAllPoints()
    f.levelBadge:SetPoint("BOTTOMRIGHT", part.box, "BOTTOMRIGHT", 0, 0)
    f.name:ClearAllPoints()
    if mirrored then
        f.name:SetPoint("RIGHT", f.raidMarker, "LEFT", -4, 0)
        f.name:SetPoint("LEFT", f.nameRow, "LEFT", 0, 0)
    else
        f.name:SetPoint("LEFT", f.raidMarker, "RIGHT", 4, 0)
        f.name:SetPoint("RIGHT", f.nameRow, "RIGHT", 0, 0)
    end
    f.nameRow:SetHeight(L.plate)
    f.nameRow:Show()
    local text = health.text
    Fonted(text, Theme.FONT_MONO, 12, Theme.COLOR_TEXT_WHITE, "")
    f.classIcon:Hide(); f.classGlow:Hide()
end

-------------------------------------------------------------------------------
-- Ring
-------------------------------------------------------------------------------

local function Dashes(root, count, radius, length, thick, color, cx, cy, lit)
    local list = {}
    for i = 1, count do
        local angle = math.pi / 2 - 2 * math.pi * (i - 0.5) / count
        local t = root:CreateTexture(nil, lit and "ARTWORK" or "BORDER", nil, lit and 2 or 1)
        t:SetTexture(FLAT)
        t:SetSize(length, thick)
        t:SetPoint("CENTER", root, "TOPLEFT", cx + radius * math.cos(angle), cy + radius * math.sin(angle))
        t:SetRotation(angle + math.pi / 2)
        t:SetVertexColor(color[1], color[2], color[3], lit and 1 or 0.22)
        list[i] = t
    end
    return list
end

local function BuildRing(f, x)
    local L = Styles.LAYOUT.ring
    local root = CreateFrame("Frame", nil, f.visual)
    root:SetAllPoints(f.visual)
    root:SetFrameLevel(f.visual:GetFrameLevel())
    local part = { root = root }
    local cx = (f.visual:GetWidth() or 260) / 2
    if not (type(cx) == "number" and cx > 0) then cx = 130 end
    local cy = -(L.outer / 2 + 4)
    part.cx, part.cy = cx, cy
    part.hpBase = Dashes(root, L.outerCount, L.outer / 2 - 3, L.dash, 4, PINK, cx, cy, false)
    part.hpLit = Dashes(root, L.outerCount, L.outer / 2 - 3, L.dash, 4, PINK, cx, cy, true)
    part.mpBase = Dashes(root, L.innerCount, L.inner / 2 + 3, L.innerDash, 3, CYAN, cx, cy, false)
    part.mpLit = Dashes(root, L.innerCount, L.inner / 2 + 3, L.innerDash, 3, CYAN, cx, cy, true)
    part.face = root:CreateTexture(nil, "ARTWORK")
    part.face:SetSize(L.inner - 8, L.inner - 8)
    part.face:SetPoint("CENTER", root, "TOPLEFT", cx, cy)
    x.rg = part
    return part
end

local function SeatRing(f, x)
    local part = x.rg or BuildRing(f, x)
    local L = Styles.LAYOUT.ring
    part.root:Show()
    f.glowHost:Hide(); f.fillHost:Hide(); f.borderHost:Hide()
    local row, health = f.nameRow, f.health
    row:ClearAllPoints()
    row:SetPoint("TOPLEFT", f.visual, "TOPLEFT", 4, -(L.outer + 8))
    row:SetPoint("TOPRIGHT", f.visual, "TOPRIGHT", -4, -(L.outer + 8))
    row:SetHeight(18)
    row:Show()
    -- the health bar is only a carrier here: its text sits under the name, its fill and chrome do not draw
    health.shell:ClearAllPoints()
    health.shell:SetPoint("TOPLEFT", row, "BOTTOMLEFT", 0, -2)
    health.shell:SetPoint("TOPRIGHT", row, "BOTTOMRIGHT", 0, -2)
    FreeBar(health); SeatPill(health, 2, 0)
    local tex = health:GetStatusBarTexture()
    if tex then tex:SetAlpha(0) end
    Overlays(health, false)
    Caret(health, false)
    local text = health.text
    text:ClearAllPoints()
    text:SetPoint("TOP", row, "BOTTOM", 0, -4)
    Fonted(text, Theme.FONT_MONO, 12, MUTED, "")
    f.power.shell:Hide()
    f.levelBadge:ClearAllPoints()
    f.levelBadge:SetPoint("CENTER", part.root, "TOPLEFT", part.cx + L.outer / 2 - 2, -(L.outer - 6))
    f.classIcon:Hide(); f.classGlow:Hide()
end

-- One step curve per dash: alpha 1 from that dash's share of the bar up, 0 below. Built once.
local curves = {}
local function DashCurves(count)
    if curves[count] ~= nil then return curves[count] end
    local list = false
    local util = _G.C_CurveUtil
    local enum = _G.Enum
    if util and util.CreateCurve and enum and enum.LuaCurveType then
        local ok, built = pcall(function()
            local out = {}
            for i = 1, count do
                local curve = util.CreateCurve()
                curve:SetType(enum.LuaCurveType.Step)
                curve:AddPoint(0, 0)
                curve:AddPoint((i - 1) / count + 0.0005, 1)
                out[i] = curve
            end
            return out
        end)
        if ok then list = built end
    end
    curves[count] = list
    return list
end

local ringBroken = { health = false, power = false }
local function LightRing(lit, unit, kind)
    local list = DashCurves(#lit)
    if not list or ringBroken[kind] then return false end
    local reader = kind == "power" and _G.UnitPowerPercent or _G.UnitHealthPercent
    if type(reader) ~= "function" then return false end
    for i = 1, #lit do
        local ok, alpha
        if kind == "power" then ok, alpha = pcall(reader, unit, nil, false, list[i]) else ok, alpha = pcall(reader, unit, false, list[i]) end
        if not (ok and type(alpha) == "number" and pcall(lit[i].SetAlpha, lit[i], alpha)) then
            if not ok then ringBroken[kind] = true end   -- a passing nil (no power type, a unit gone) falls back this once
            return false
        end
    end
    return true
end

local function LightFraction(lit, fraction)
    for i = 1, #lit do lit[i]:SetAlpha(fraction >= (i - 1) / #lit + 0.0005 and 1 or 0) end
end

-------------------------------------------------------------------------------
-- Seat, Update, Preview and bar ticks
-------------------------------------------------------------------------------

local SEAT = { minimal = SeatMinimal, arcade = SeatArcade, fighting = SeatFighting, ring = SeatRing }

-- Called by ApplyStyle after the OG seating of the data row and the bars ran.
function Styles.Seat(f)
    local id = Styles.Of(f)
    local x = f.fsx
    if id == "og" then
        if x and x.styled then Restore(f, x) end
        return
    end
    x = Parts(f)
    if x.styled and x.styled ~= id then
        for _, name in ipairs({ "fg", "ar", "rg", "ml" }) do
            if x[name] then x[name].root:Hide() end
        end
    end
    x.styled = id
    SEAT[id](f, x)
    for name, part in pairs({ minimal = x.ml, arcade = x.ar, fighting = x.fg, ring = x.rg }) do
        if name ~= id and part then part.root:Hide() end
    end
end

-- The power bar showed or hid: the fighting name plate hangs under whichever bar is last.
function Styles.PowerShown(f)
    if FS.FrameParts then FS.FrameParts.PowerShown(f) end
    local x = f.fsx
    if x and x.styled == "fighting" and x.fg then FightingPlate(f, x.fg) end
end

local PORTRAIT_FALLBACK = "Interface\\CharacterFrame\\TemporaryPortrait"

-- The style's own live pieces: the portrait, the power colour by type, the class icon the styles take away.
function Styles.Update(f)
    local x = f.fsx
    local id = x and x.styled
    if not id or f.preview then return end
    local unit = f.unit
    if id == "fighting" or id == "ring" then
        local face = id == "fighting" and x.fg.face or x.rg.face
        if type(SetPortraitTexture) == "function" then pcall(SetPortraitTexture, face, unit) else face:SetTexture(PORTRAIT_FALLBACK) end
        f.classIcon:Hide(); f.classGlow:Hide()
    end
    if id == "minimal" or id == "ring" then
        local colors = FS.FrameHelpers and FS.FrameHelpers.POWER_COLORS
        local pt = type(UnitPowerType) == "function" and UnitPowerType(unit)
        if colors and Plain(pt) and type(pt) == "number" then
            local c = colors[pt] or Theme.COLOR_MANA or Theme.COLOR_POWER
            f.power:SetStatusBarColor(c[1], c[2], c[3], 1)
            if id == "ring" and x.rg then
                for _, t in ipairs(x.rg.mpBase) do t:SetVertexColor(c[1], c[2], c[3], 0.22) end
                for _, t in ipairs(x.rg.mpLit) do t:SetVertexColor(c[1], c[2], c[3], 1) end
            end
        end
    end
    if id == "ring" then
        LightRing(x.rg.hpLit, unit, "health")
        LightRing(x.rg.mpLit, unit, "power")
    end
end

-- A health tick: the trail follows the value (the engine eases it) and the ring dashes follow the percent.
function Styles.OnHealth(f, cur, max)
    if FS.FrameParts then FS.FrameParts.OnHealth(f) end
    local x = f.fsx
    local id = x and x.styled
    if id == "fighting" and x.fg.trail:IsShown() then
        x.fg.trail:SetMinMaxValues(0, max)
        local mode = InterpolationMode()
        if not (mode and pcall(x.fg.trail.SetValue, x.fg.trail, cur, mode)) then x.fg.trail:SetValue(cur) end
    elseif id == "ring" and not f.preview then
        LightRing(x.rg.hpLit, f.unit, "health")
    end
end

function Styles.OnPower(f)
    local x = f.fsx
    if x and x.styled == "ring" and not f.preview then LightRing(x.rg.mpLit, f.unit, "power") end
end

-- Sample content for the Style tab's preview frame (no unit behind it).
function Styles.Preview(f)
    local x = f.fsx
    local id = x and x.styled
    if not id then return end
    if id == "fighting" then
        x.fg.face:SetTexture(PORTRAIT_FALLBACK)
        x.fg.trail:SetMinMaxValues(0, 100); x.fg.trail:SetValue(92)
    elseif id == "ring" then
        x.rg.face:SetTexture(PORTRAIT_FALLBACK)
        LightFraction(x.rg.hpLit, 0.83); LightFraction(x.rg.mpLit, 0.74)
    end
    if id == "fighting" or id == "ring" then f.classIcon:Hide(); f.classGlow:Hide() end
    if id == "minimal" or id == "ring" then
        local c = Theme.COLOR_MANA or Theme.COLOR_POWER
        f.power:SetStatusBarColor(c[1], c[2], c[3], 1)
    end
end
