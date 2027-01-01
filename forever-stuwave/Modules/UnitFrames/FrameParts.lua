-- Forever STUwave: Frame parts
-- The option groups a unit frame (player, target, focus, boss) can wear on top of the cut corner frame:
--   01 Portrait     face, mosaic or glyph; in the row (today), a slab beside the bars or a hanging one outside; a ring colour
--   02 Shape        a tall column (bars run up) and the plate's corners (cut today, slant, square)
--   04 Text tags    the health number on the bar (today), big in a band of its own, or with the name on the bar; name colour
--                   and case; an info line (class or creature type) above the frame
--   07 Power bar    under the health bar (today), a line inside it or a side strip; coloured by power type; which units get one
--   08 Effects      the aggro look (border, pulse glow, corner brackets), a low health wash, an execute tick, target arrows
-- Settings are bars.<frame>.<suffix> (FrameStyle.lua) and every default is today's look: with all of them at their defaults
-- nothing here builds a thing and the frame draws as it always did. 01, 02, 04 and 07 apply to the cut corner frame style
-- (the other whole styles draw those parts themselves); 08 applies to every style.
-- Health and power are secret. Nothing here reads, compares or computes on them. The low health wash is one overlay whose
-- opacity is an engine curve over the percent (UnitHealthPercent with a step curve) handed straight to SetAlpha; the execute
-- tick sits at a fraction that is a setting; the bars stay the engine's StatusBars. Everything drawn is a plain region of the
-- frame's non-secure visual child, so it applies in combat too (the secure button's size is UnitFrames' own deferral).

local _, FS = ...

local Style = FS.FrameStyle
if not Style then return end

local IsSecret = FS.IsSecret or function() return false end
local Theme = FS.Theme

local Parts = {}
FS.FrameParts = Parts
local function Bind(t, token)
    local T = FS.Theme
    if T and type(T.bound) == "table" and type(T.Bind) == "function" then return T.Bind(t, token) end
    return t
end

local TEX = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
local GRID = TEX .. "portrait_mosaic_grid.tga"
local CLASS_ICONS = "Interface\\WorldStateFrame\\Icons-Classes"
local PORTRAIT_FALLBACK = "Interface\\CharacterFrame\\TemporaryPortrait"
local FLAT = Theme and Theme.FLAT_TEXTURE or "Interface\\Buttons\\WHITE8X8"
local VIOLET = Bind({ 0.659, 0.333, 0.969 }, "COLOR_BORDER")
local RED = { 1, 0.1, 0.18 }
local CYAN = Bind({ 0.133, 0.878, 1 }, "COLOR_POWER")
local TRACK = Bind({ 0.039, 0.016, 0.086 }, "COLOR_BAR_TRACK")   -- the portrait ground (#0a0416)
-- The tint over the mosaic portrait's desaturated face: a pale violet in Synthwave, the border colour lightened toward white
-- in a picked theme (set at the swap).
local MOSAIC_TINT = { 0.85, 0.75, 1, 1 }
if Theme and type(Theme.bound) == "table" and type(Theme.OnRebind) == "function" then
    Theme.OnRebind(function()
        local b = Theme.COLOR_BORDER
        if type(b) == "table" then
            MOSAIC_TINT[1], MOSAIC_TINT[2], MOSAIC_TINT[3] = b[1] + (1 - b[1]) * 0.55, b[2] + (1 - b[2]) * 0.55, b[3] + (1 - b[3]) * 0.55
        end
    end)
end

Parts.TALL = { w = 100, h = 190 }
Parts.SLANT_CUT = 14
local PAD_Y, NAME_GAP, STRIP_GAP = 5, 3, 3

local function Plain(value) return not IsSecret(value) end
local function Get(f, suffix) return Style.Get(f.styleKey, suffix) end
local function Num(f, suffix) return Style.Number(f.styleKey, suffix) end

-- The parts that belong to the cut corner frame are off for every other whole style.
local function Og(f)
    local styles = FS.FrameStyles
    return not (styles and styles.Of(f) ~= "og")
end

local function Tall(f) return Og(f) and Get(f, "layout") == "tall" end
local function PowerPos(f)
    if not Og(f) then return "under" end
    if Tall(f) then return "tall" end
    local pos = Get(f, "mpPos")
    if pos == "line" or pos == "side" then return pos end
    return "under"
end

-- The portrait's place: a slab or hanging portrait does not fit a tall column, so Tall keeps it in the row.
function Parts.Place(f)
    if not Og(f) or Tall(f) then return "row" end
    local place = Get(f, "ptPlace")
    if place == "slab" or place == "hanging" then return place end
    return "row"
end

-- True when FrameParts draws the portrait itself (outside the row, or in it with a ring or the mosaic or glyph look).
function Parts.TakesPortrait(f)
    if not Og(f) then return false end
    return Parts.Place(f) ~= "row" or Get(f, "ptStyle") ~= "face" or Get(f, "ptRing") ~= "none"
end

-- True while the portrait sits outside the data row (the row's class icon then keeps showing).
function Parts.Detached(f) return Parts.Place(f) ~= "row" end

-------------------------------------------------------------------------------
-- Answers UnitFrames.lua and FrameStyles.lua ask for (nil = the frame's own)
-------------------------------------------------------------------------------

function Parts.Width(f)
    if Tall(f) then return Parts.TALL.w end
    return nil
end

function Parts.Height(f, showPower)
    if Tall(f) then return Parts.TALL.h end
    local pos = PowerPos(f)
    if pos == "line" or pos == "side" then
        local fixed = Style.FixedHeight(f.styleKey)
        return fixed + Num(f, "hpH")
    end
    return nil
end

-- Which units get a power bar: everyone (today), mana users, or only your own frame. Plain reads only.
local function Eligible(f)
    local only = Get(f, "mpOnly")
    if only == "all" then return true end
    if only == "me" then return f.styleKey == "player" end
    if f.preview then return true end
    local pt = type(UnitPowerType) == "function" and UnitPowerType(f.unit)
    if type(pt) ~= "number" or not Plain(pt) then return true end
    local mana = (Enum and Enum.PowerType and Enum.PowerType.Mana) or 0
    return pt == mana
end

function Parts.PowerHeight(f)
    if not Og(f) then return nil end
    if not Eligible(f) then return 0 end
    local pos = PowerPos(f)
    if pos == "line" or pos == "side" then
        return Num(f, "mpH") > 0 and math.max(1, Num(f, "mpThick")) or 0
    end
    return nil
end

-- A thin or tall power bar carries no text unless the player stored a format; a tall column's health number is a percent.
function Parts.Fmt(f, suffix)
    if not Og(f) or Style.IsStored(f.styleKey, suffix) then return nil end
    if suffix == "mpFmt" and PowerPos(f) ~= "under" then return "none" end
    if suffix == "hpFmt" and Tall(f) and Style.PercentAvailable("health") then return "percent" end
    return nil
end

-------------------------------------------------------------------------------
-- Colours
-------------------------------------------------------------------------------

local function ClassToken(unit)
    local ok, _, file = pcall(UnitClass, unit)
    if ok and type(file) == "string" and Plain(file) then return file end
end

local function ClassRGB(unit)
    local file = ClassToken(unit)
    local colors = _G.RAID_CLASS_COLORS
    local c = file and colors and colors[file]
    if c then return { c.r, c.g, c.b } end
end

local function ReactionRGB(unit)
    local o = FS.FrameOptions
    return o and o.ReactionColor and o.ReactionColor(unit) or nil
end

local function RingRGB(f)
    local pick = Get(f, "ptRing")
    if pick == "class" then return ClassRGB(f.unit or f.styleKey) or VIOLET end
    if pick == "reaction" then return ReactionRGB(f.unit or f.styleKey) or VIOLET end
    return VIOLET
end

-------------------------------------------------------------------------------
-- Small builders
-------------------------------------------------------------------------------

local function Mine(f)
    local x = f.fp
    if not x then
        x = {}
        f.fp = x
    end
    return x
end

local function Solid(parent, layer, r, g, b, a)
    local t = parent:CreateTexture(nil, layer or "OVERLAY")
    t:SetColorTexture(r, g, b, a or 1)
    return t
end

-- Four edges of a frame, `thick` wide, in one colour.
local function Edges(parent, thick, color, layer)
    local list = {}
    for _, side in ipairs({ "TOP", "BOTTOM", "LEFT", "RIGHT" }) do
        local t = Solid(parent, layer, color[1], color[2], color[3], 1)
        if side == "TOP" or side == "BOTTOM" then
            t:SetPoint(side .. "LEFT", parent, side .. "LEFT"); t:SetPoint(side .. "RIGHT", parent, side .. "RIGHT"); t:SetHeight(thick)
        else
            t:SetPoint("TOP" .. side, parent, "TOP" .. side); t:SetPoint("BOTTOM" .. side, parent, "BOTTOM" .. side); t:SetWidth(thick)
        end
        list[#list + 1] = t
    end
    return list
end

local function Tint(list, color, a)
    for _, t in ipairs(list) do t:SetVertexColor(color[1], color[2], color[3], a or 1) end
end

local function ShowAll(list, on)
    for _, t in ipairs(list) do t:SetShown(on) end
end

-- A looping alpha bounce on a frame (the breathing of the pulse glow and the low health wash). Feature detected.
local function Breathe(frame, low, seconds)
    if type(frame.CreateAnimationGroup) ~= "function" then return nil end
    local ok, group = pcall(function()
        local g = frame:CreateAnimationGroup()
        g:SetLooping("BOUNCE")
        local a = g:CreateAnimation("Alpha")
        a:SetFromAlpha(1); a:SetToAlpha(low); a:SetDuration(seconds)
        return g
    end)
    return ok and group or nil
end

local function Run(group, on)
    if not group then return end
    if on then
        if not (group.IsPlaying and group:IsPlaying()) then group:Play() end
    else
        group:Stop()
    end
end

-------------------------------------------------------------------------------
-- 02 Corners: the plate's fill and border rebuilt at another chamfer
-------------------------------------------------------------------------------

local function SeatCorners(f)
    local want = Og(f) and Get(f, "corners") or "cut"
    local x = f.fp
    if want == "cut" then
        if x and x.cornersOn then
            x.cornersOn = false
            for _, alt in pairs(x.alt) do alt.fill:Hide(); alt.border:Hide() end
            f.fillHost:Show(); f.borderHost:Show()
        end
        return
    end
    x = Mine(f)
    x.alt = x.alt or {}
    local alt = x.alt[want]
    if not alt then
        local radius = want == "square" and 0 or Parts.SLANT_CUT
        local theme = Theme
        local bg, border = theme.COLOR_BG, theme.COLOR_BORDER
        alt = { fill = CreateFrame("Frame", nil, f.visual), border = CreateFrame("Frame", nil, f.visual) }
        alt.fill:SetAllPoints(f.visual); alt.border:SetAllPoints(f.visual)
        -- below the data row and bars (built later), above the glow: lowered to the level of the hosts they replace
        alt.fill:SetFrameLevel(f.fillHost:GetFrameLevel()); alt.border:SetFrameLevel(f.borderHost:GetFrameLevel())
        theme.AddRoundedFill(alt.fill, { bg[1], bg[2], bg[3], 1 }, radius)
        theme.AddGradientBorder(alt.border, border, 2, radius)
        x.alt[want] = alt
    end
    x.cornersOn = true
    f.fillHost:Hide(); f.borderHost:Hide()
    for id, a in pairs(x.alt) do a.fill:SetShown(id == want); a.border:SetShown(id == want) end
    if Theme.BgSet then
        Theme.BgSet("unit", alt.fill, Num(f, "bgAlpha") / 100)
    else
        alt.fill:SetAlpha(Num(f, "bgAlpha") / 100)
    end
end

-------------------------------------------------------------------------------
-- 01 Portrait
-------------------------------------------------------------------------------

local RING = 2

local function BuildPortrait(f)
    local x = Mine(f)
    local host = CreateFrame("Frame", nil, f.visual)
    local back = Solid(host, "BACKGROUND", TRACK[1], TRACK[2], TRACK[3], 1)
    back:SetAllPoints(host)
    local face = host:CreateTexture(nil, "ARTWORK")
    face:SetPoint("TOPLEFT", host, "TOPLEFT", RING, -RING); face:SetPoint("BOTTOMRIGHT", host, "BOTTOMRIGHT", -RING, RING)
    local glyph = host:CreateTexture(nil, "ARTWORK", nil, 1)
    glyph:SetPoint("TOPLEFT", face, "TOPLEFT"); glyph:SetPoint("BOTTOMRIGHT", face, "BOTTOMRIGHT")
    glyph:SetTexture(CLASS_ICONS); glyph:Hide()
    local grid = host:CreateTexture(nil, "OVERLAY")
    grid:SetPoint("TOPLEFT", face, "TOPLEFT"); grid:SetPoint("BOTTOMRIGHT", face, "BOTTOMRIGHT")
    grid:SetTexture(GRID, "REPEAT", "REPEAT")
    if grid.SetHorizTile then grid:SetHorizTile(true) end
    if grid.SetVertTile then grid:SetVertTile(true) end
    grid:Hide()
    local ring = Edges(host, RING, VIOLET, "OVERLAY")
    x.pt = { host = host, face = face, glyph = glyph, grid = grid, ring = ring }
    return x.pt
end

local function SeatPortrait(f)
    local x = f.fp
    local row = f.nameRow
    local place = Parts.Place(f)
    local wanted = Og(f) and Get(f, "portrait") == true
        and (place ~= "row" or Get(f, "ptStyle") ~= "face" or Get(f, "ptRing") ~= "none")
    if not wanted then
        if x and x.pt then x.pt.host:Hide() end
    else
        local pt = (x and x.pt) or BuildPortrait(f)
        x = f.fp
        local host = pt.host
        host:ClearAllPoints()
        local size = Num(f, "ptSize")
        if place == "slab" then
            host:SetWidth(size)
            if f.mirrored then
                host:SetPoint("TOPRIGHT", f.visual, "TOPRIGHT", -Style.PadX(f.visual), -PAD_Y); host:SetPoint("BOTTOMRIGHT", f.visual, "BOTTOMRIGHT", -Style.PadX(f.visual), Style.PadBottom(f.visual))
            else
                host:SetPoint("TOPLEFT", f.visual, "TOPLEFT", Style.PadX(f.visual), -PAD_Y); host:SetPoint("BOTTOMLEFT", f.visual, "BOTTOMLEFT", Style.PadX(f.visual), Style.PadBottom(f.visual))
            end
        elseif place == "hanging" then
            host:SetSize(size, size)
            if f.mirrored then host:SetPoint("LEFT", f.visual, "RIGHT", 4, 0) else host:SetPoint("RIGHT", f.visual, "LEFT", -4, 0) end
        else
            host:SetPoint("TOPLEFT", f.classIcon, "TOPLEFT"); host:SetPoint("BOTTOMRIGHT", f.classIcon, "BOTTOMRIGHT")
        end
        host:Show()
        local style = Get(f, "ptStyle")
        pt.glyph:SetShown(style == "glyph"); pt.face:SetShown(style ~= "glyph"); pt.grid:SetShown(style == "mosaic")
        pt.face:SetDesaturated(style == "mosaic")
        local c = RingRGB(f)
        local ringOn = Get(f, "ptRing") ~= "none"
        Tint(pt.ring, c, 1); ShowAll(pt.ring, ringOn)
        if style == "mosaic" then pt.face:SetVertexColor(MOSAIC_TINT[1], MOSAIC_TINT[2], MOSAIC_TINT[3], MOSAIC_TINT[4]) else pt.face:SetVertexColor(1, 1, 1, 1) end
    end
    -- the data row gives the slab its room (the bars hang off the row)
    local want = place == "slab" and (Num(f, "ptSize") + 6) or 0
    local moved = x and x.rowInset or 0
    if want ~= moved or (want > 0) then
        x = Mine(f)
        x.rowInset = want
        row:ClearAllPoints()
        local left = (want > 0 and not f.mirrored) and want or 0
        local right = (want > 0 and f.mirrored) and want or 0
        local padX = Style.PadX(f.visual)
        row:SetPoint("TOPLEFT", f.visual, "TOPLEFT", padX + left, -PAD_Y)
        row:SetPoint("TOPRIGHT", f.visual, "TOPRIGHT", -(padX + right), -PAD_Y)
    end
end

-- Live: the face of the unit (or the glyph of its class).
local function UpdatePortrait(f)
    local x = f.fp
    local pt = x and x.pt
    if not (pt and pt.host:IsShown()) then return end
    local c = RingRGB(f)
    Tint(pt.ring, c, 1)
    if Get(f, "ptStyle") == "glyph" then
        local token = ClassToken(f.unit)
        local coords = token and _G.CLASS_ICON_TCOORDS and _G.CLASS_ICON_TCOORDS[token]
        if coords then
            if pt.glyph.fsClassAtlas == true then FS.FrameHelpers.RestoreClassSheet(pt.glyph, CLASS_ICONS) end
            pt.glyph:SetTexCoord(unpack(coords))
        elseif type(UnitClass) == "function" then
            local _, hidden = UnitClass(f.unit)
            if FS.IsSecret(hidden) then FS.FrameHelpers.SetSecretClassIcon(pt.glyph, hidden) end
        end
    elseif type(_G.SetPortraitTexture) == "function" then
        pcall(_G.SetPortraitTexture, pt.face, f.unit)
    else
        pt.face:SetTexture(PORTRAIT_FALLBACK)
    end
end

local function PreviewPortrait(f)
    local x = f.fp
    local pt = x and x.pt
    if not (pt and pt.host:IsShown()) then return end
    pt.face:SetTexture(PORTRAIT_FALLBACK)
    local coords = _G.CLASS_ICON_TCOORDS and _G.CLASS_ICON_TCOORDS.SHAMAN
    if coords then pt.glyph:SetTexCoord(unpack(coords)) end
    local pick = Get(f, "ptRing")
    local c = pick == "class" and { 0, 0.44, 0.87 } or (pick == "reaction" and { 0.25, 0.9, 0.45 }) or VIOLET
    Tint(pt.ring, c, 1)
end

-------------------------------------------------------------------------------
-- 02 Tall, 07 Power position, 04 Big number and name on the bar: where the bars and text sit
-------------------------------------------------------------------------------

local function SetVertical(x, bar, on)
    x.vert = x.vert or {}
    if (x.vert[bar] == true) == on then return end
    x.vert[bar] = on
    if bar.SetOrientation then bar:SetOrientation(on and "VERTICAL" or "HORIZONTAL") end
    local host = bar.caret and bar.caret.host
    if host then host:SetShown(not on) end
    if bar.healOverlay then bar.healOverlay:SetShown(not on) end
    if bar.absorbOverlay then bar.absorbOverlay:SetShown(not on) end
end

local function Flat(bar)
    local helpers = FS.FrameHelpers
    if helpers and helpers.SetBarLook then helpers.SetBarLook(bar, "flat") end
end

local function SeatBars(f)
    local x = f.fp
    local pos = PowerPos(f)
    local tall = pos == "tall"
    local big = Og(f) and not tall and Get(f, "hpWhere") == "big"
    local namebar = Og(f) and Get(f, "hpWhere") == "namebar"
    if not (tall or pos ~= "under" or big or namebar or (x and x.barsOn)) then return end
    x = Mine(f)
    local visual, health, power = f.visual, f.health, f.power
    local hs, ps = health.shell, power.shell
    local rowH = Style.RowHeight(f.styleKey)
    local gap = rowH > 0 and NAME_GAP or 0

    -- the health bar's top edge: under the data row, or under the big number band
    local topRef, topY = f.nameRow, -gap
    if big then
        local band = x.band
        if not band then
            band = CreateFrame("Frame", nil, visual)
            x.band = band
        end
        band:ClearAllPoints()
        band:SetPoint("TOPLEFT", f.nameRow, "BOTTOMLEFT", 0, -gap)
        band:SetPoint("TOPRIGHT", f.nameRow, "BOTTOMRIGHT", 0, -gap)
        band:SetHeight(Num(f, "hpBig") + 2)
        band:Show()
        topRef, topY = band, 0
        Style.SeatBarText(health.text, band, Num(f, "hpBig"), Get(f, "hpTa"), Num(f, "hpTx"))
    elseif x.band then
        x.band:Hide()
    end

    if tall or pos == "side" then
        local shown = ps:IsShown()
        local strip = shown and (tall and Num(f, "mpH") or math.max(1, Num(f, "mpThick"))) or 0
        hs:ClearAllPoints()
        hs:SetPoint("TOPLEFT", topRef, "BOTTOMLEFT", 0, topY)
        hs:SetPoint("BOTTOMRIGHT", visual, "BOTTOMRIGHT", -(Style.PadX(visual) + (strip > 0 and (strip + STRIP_GAP) or 0)), Style.PadBottom(visual))
        ps:ClearAllPoints()
        ps:SetPoint("TOPLEFT", hs, "TOPRIGHT", STRIP_GAP, 0)
        ps:SetPoint("BOTTOMRIGHT", hs, "BOTTOMRIGHT", STRIP_GAP + strip, 0)
        SetVertical(x, health, tall)
        SetVertical(x, power, true)
        if tall then Flat(health) end
        Flat(power)
    else
        hs:ClearAllPoints()
        hs:SetPoint("TOPLEFT", topRef, "BOTTOMLEFT", 0, topY)
        hs:SetPoint("TOPRIGHT", topRef, "BOTTOMRIGHT", 0, topY)
        SetVertical(x, health, false)
        SetVertical(x, power, false)
        ps:ClearAllPoints()
        if pos == "line" then
            ps:SetPoint("BOTTOMLEFT", hs, "BOTTOMLEFT", 2, 2)
            ps:SetPoint("BOTTOMRIGHT", hs, "BOTTOMRIGHT", -2, 2)
            Flat(power)
        else
            ps:SetPoint("TOPLEFT", hs, "BOTTOMLEFT", 0, -6)
            ps:SetPoint("TOPRIGHT", hs, "BOTTOMRIGHT", 0, -6)
        end
    end

    -- name on the health bar: the name leaves the data row and sits on the bar's left, the number takes the right
    local name = f.name
    if namebar then
        x.nameMoved = true
        local host = health.text:GetParent()
        if name.SetParent and host then name:SetParent(host) end
        -- the Left and Right slots each take the name, the health number or nothing
        local L, R = Get(f, "tagL"), Get(f, "tagR")
        local nameAt = (L == "name" and "left") or (R == "name" and "right") or nil
        local hpAt = (L == "hp" and "left") or (R == "hp" and "right") or nil
        name:ClearAllPoints()
        if nameAt == "right" then
            name:SetPoint("RIGHT", health, "RIGHT", -5 + Num(f, "nameX"), 0)
            name:SetPoint("LEFT", health, "LEFT", hpAt == "left" and 64 or 5, 0)
            name:SetJustifyH("RIGHT")
        else
            name:SetPoint("LEFT", health, "LEFT", 5 + Num(f, "nameX"), 0)
            name:SetPoint("RIGHT", health, "RIGHT", hpAt == "right" and -64 or -5, 0)
            name:SetJustifyH("LEFT")
        end
        if nameAt and Get(f, "name") == true then name:Show() else name:Hide() end
        local align = Style.IsStored(f.styleKey, "hpTa") and Get(f, "hpTa") or (hpAt or "right")
        Style.SeatBarText(health.text, health, Num(f, "hpTs"), align, Num(f, "hpTx"))
        -- the number's own show and hide belongs to the text writer, so an empty slot clears it by opacity
        health.text:SetAlpha(hpAt and 1 or 0)
        x.slotsTouched = true
    elseif x.nameMoved then
        x.nameMoved = false
        if name.SetParent then name:SetParent(f.nameRow) end
        if x.slotsTouched then
            x.slotsTouched = false
            health.text:SetAlpha(1)
            name:SetShown(Get(f, "name") == true)
        end
    end

    x.barsOn = tall or pos ~= "under" or big or namebar
    if not x.barsOn then
        -- every piece back to its own: the OG seating (UnitFrames.SeatBars) already put the shells and the text back
        SetVertical(x, health, false); SetVertical(x, power, false)
    end
end

function Parts.PowerShown(f)
    local x = f.fp
    if x and x.barsOn then SeatBars(f) end
end

-------------------------------------------------------------------------------
-- 08 Effects
-------------------------------------------------------------------------------

-- An arm of a corner bracket is 10 long and as thick as the aggro border (2 today). A thicker border gets longer arms, so a
-- corner still reads as an L.
local function BracketSize(f)
    local t = Num(f, "threatW")
    if t < 1 then t = 1 end
    return math.max(10, 4 * t), t
end

-- The brackets are pairs, a horizontal arm then a vertical one, in the order of the corners.
local function SeatBrackets(f, list)
    local L, T = BracketSize(f)
    for i = 1, #list, 2 do
        list[i]:SetSize(L, T)
        list[i + 1]:SetSize(T, L)
    end
end

local function BuildBrackets(f)
    local x = f.fp
    local host = f.extras and f.extras.threat
    if not host then return nil end
    local list = {}
    for _, corner in ipairs({ "TOPLEFT", "TOPRIGHT", "BOTTOMLEFT", "BOTTOMRIGHT" }) do
        local h = Solid(host, "OVERLAY", 1, 1, 1, 1)
        h:SetPoint(corner, host, corner)
        local v = Solid(host, "OVERLAY", 1, 1, 1, 1)
        v:SetPoint(corner, host, corner)
        list[#list + 1] = h; list[#list + 1] = v
    end
    SeatBrackets(f, list)
    x.brackets = list
    if f.extras then f.extras.brackets = list end
    return list
end

-- The aggro look: Extras draws four edges on a host it shows and hides; this picks edges, a breathing edge or brackets.
local function SeatThreat(f)
    local ex = f.extras
    if not ex then return end
    local fx = Get(f, "threatFx")
    local x = f.fp
    if fx == "border" and not (x and x.fxOn) then return end
    x = Mine(f)
    x.fxOn = fx ~= "border"
    if fx == "brackets" then
        local list = x.brackets or BuildBrackets(f)
        if list then SeatBrackets(f, list); ShowAll(list, true) end
        ShowAll(ex.edges, false)
    else
        if x.brackets then ShowAll(x.brackets, false) end
        ShowAll(ex.edges, true)
    end
    if not x.pulse then
        x.pulse = Breathe(ex.threat, 0.35, 0.8)
        if Theme and Theme.MuteAnim then Theme.MuteAnim(x.pulse, "anim") end
    end
    Run(x.pulse, fx == "pulse" and ex.threat:IsShown())
    if fx ~= "pulse" then ex.threat:SetAlpha(1) end
end

local washCurves = {}
local function WashCurve(at)
    if washCurves[at] ~= nil then return washCurves[at] end
    washCurves[at] = false
    local util, enum = _G.C_CurveUtil, _G.Enum
    if util and util.CreateCurve and enum and enum.LuaCurveType then
        local ok, built = pcall(function()
            local curve = util.CreateCurve()
            curve:SetType(enum.LuaCurveType.Step)
            curve:AddPoint(0, 1)
            curve:AddPoint(at / 100, 0)
            return curve
        end)
        if ok then washCurves[at] = built end
    end
    return washCurves[at]
end

local function BuildWash(f)
    local x = Mine(f)
    local wash = CreateFrame("Frame", nil, f.visual)
    wash:SetAllPoints(f.visual)
    wash:SetFrameLevel(f.visual:GetFrameLevel() + 8)
    local inner = CreateFrame("Frame", nil, wash)
    inner:SetAllPoints(wash)
    local fill = Solid(inner, "BACKGROUND", RED[1], RED[2], RED[3], 0.22)
    fill:SetAllPoints(inner)
    x.washEdges = Edges(inner, 2, RED, "OVERLAY")
    x.wash, x.washInner = wash, inner
    x.washPulse = Breathe(inner, 0.4, 0.7)
    wash:Hide()
end

local washBroken = false
local function ApplyWash(f, preview)
    local x = f.fp
    local on = Get(f, "lowFx") == "wash"
    if not on then
        if x and x.wash then x.wash:Hide(); Run(x.washPulse, false) end
        return
    end
    if not (x and x.wash) then BuildWash(f); x = f.fp end
    local wash = x.wash
    if preview then
        wash:SetAlpha(1); wash:Show(); Run(x.washPulse, true)
        return
    end
    local curve = WashCurve(Num(f, "lowAt"))
    local alpha = 0
    if curve and not washBroken and type(_G.UnitHealthPercent) == "function" and f.unit then
        local ok, value = pcall(_G.UnitHealthPercent, f.unit, false, curve)
        if ok and type(value) == "number" then alpha = value elseif not ok then washBroken = true end
    end
    local dead = type(_G.UnitIsDeadOrGhost) == "function" and _G.UnitIsDeadOrGhost(f.unit)
    if Plain(dead) and dead == true then alpha = 0 end
    wash:Show()
    wash:SetAlpha(alpha)
    Run(x.washPulse, true)
end

local function SeatTick(f)
    local x = f.fp
    local on = Get(f, "execTick") == true
    if not on then
        if x and x.tick then x.tick:Hide() end
        return
    end
    x = Mine(f)
    if not x.tick then
        local tick = Solid(f.visual, "OVERLAY", 1, 1, 1, 0.9)
        x.tick = tick
        local reseat = function() if f.fp then Parts.SeatTick(f) end end
        if f.health.HookScript then f.health:HookScript("OnSizeChanged", reseat) end
    end
    Parts.SeatTick(f)
end

function Parts.SeatTick(f)
    local x, health = f.fp, f.health
    if not (x and x.tick and Get(f, "execTick") == true) then return end
    local frac = Num(f, "execAt") / 100
    local tick = x.tick
    tick:ClearAllPoints()
    if x.vert and x.vert[health] then
        local h = health:GetHeight() or 0
        tick:SetPoint("LEFT", health, "BOTTOMLEFT", 0, h * frac); tick:SetPoint("RIGHT", health, "BOTTOMRIGHT", 0, h * frac); tick:SetHeight(1)
    else
        local w = health:GetWidth() or 0
        tick:SetPoint("TOP", health, "TOPLEFT", w * frac, 0); tick:SetPoint("BOTTOM", health, "BOTTOMLEFT", w * frac, 0); tick:SetWidth(1)
    end
    tick:SetDrawLayer("OVERLAY", 6)
    tick:Show()
end

local function BuildArrows(f)
    local x = Mine(f)
    local host = CreateFrame("Frame", nil, f.visual)
    host:SetAllPoints(f.visual)
    host:SetFrameLevel(f.visual:GetFrameLevel() + 7)
    local ring = Edges(host, 1, CYAN, "OVERLAY")
    local function arrow(text, point, rel, dx)
        local fs = host:CreateFontString(nil, "OVERLAY")
        if Theme and Theme.ApplyMono then Theme.ApplyMono(fs, 16) end
        fs:SetText(text); fs:SetTextColor(CYAN[1], CYAN[2], CYAN[3], 1)
        fs:SetPoint(point, host, rel, dx, 0)
        return fs
    end
    x.arrows = { host = host, ring = ring, left = arrow(">", "RIGHT", "LEFT", -3), right = arrow("<", "LEFT", "RIGHT", 3) }
    host:Hide()
end

local function ApplyArrows(f, preview)
    local x = f.fp
    local want = Get(f, "arrows") == true
    if not want then
        if x and x.arrows then x.arrows.host:Hide() end
        return
    end
    if not (x and x.arrows) then BuildArrows(f); x = f.fp end
    local on = preview
    if not preview then
        local same = f.unit ~= "target" and type(_G.UnitIsUnit) == "function" and _G.UnitIsUnit(f.unit, "target")
        on = Plain(same) and same == true
    end
    x.arrows.host:SetShown(on == true)
end

-------------------------------------------------------------------------------
-- 04 Name and info line
-------------------------------------------------------------------------------

local SAMPLE = { player = "Marty McFly", target = "Doc Brown", focus = "Hans Gruber", boss = "Skeletor" }
local SAMPLE_INFO = { class = "Shaman", type = "Humanoid" }

local function NameRGB(f, preview)
    local pick = Get(f, "nameColor")
    if pick == "white" then return { 1, 1, 1 } end
    if preview then
        if pick == "class" then return { 0, 0.44, 0.87 } end
        return { 0.25, 0.9, 0.45 }
    end
    if pick == "class" then return ClassRGB(f.unit) end
    if pick == "reaction" then return ReactionRGB(f.unit) end
    return nil
end

local function ApplyName(f, preview)
    local color, caps = Get(f, "nameColor") ~= "default", Get(f, "nameCase") == "caps"
    local x = f.fp
    if not (color or caps or (x and x.nameTouched)) then return end
    if not (color or caps) then
        x.nameTouched = false
        return   -- the next name update draws it as it always did
    end
    x = Mine(f)
    x.nameTouched = true
    local name = preview and SAMPLE[f.styleKey] or (FS.GetFullUnitName and FS.GetFullUnitName(f.unit))
    if not name then return end
    if Plain(name) and type(name) == "string" and caps then name = name:upper() end
    f.name:SetText(name)
    local rgb = NameRGB(f, preview)
    if color and rgb then f.name:SetTextColor(rgb[1], rgb[2], rgb[3], 1) end
end

local function ApplyInfo(f, preview)
    local x = f.fp
    local pick = Get(f, "infoLine")
    if pick == "off" then
        if x and x.info then x.info:Hide() end
        return
    end
    x = Mine(f)
    if not x.info then
        local fs = f.visual:CreateFontString(nil, "OVERLAY")
        if Theme and Theme.ApplyMono then Theme.ApplyMono(fs, 9) end
        fs:SetTextColor(0.78, 0.74, 0.86, 1)
        fs:SetPoint("BOTTOMLEFT", f.visual, "TOPLEFT", 4, 2)
        x.info = fs
    end
    local text
    if preview then
        text = SAMPLE_INFO[pick]
    elseif pick == "class" then
        local ok, name = pcall(UnitClass, f.unit)
        if ok and name and Plain(name) then text = name end
    else
        local ok, kind = pcall(UnitCreatureType, f.unit)
        if ok and kind and Plain(kind) then text = kind end
    end
    if text then x.info:SetText(text); x.info:Show() else x.info:Hide() end
end

-------------------------------------------------------------------------------
-- Power colour by type
-------------------------------------------------------------------------------

local function ApplyPowerColor(f, preview)
    local x = f.fp
    local typed = Og(f) and Get(f, "mpColor") == "type"
    if not typed then
        if x and x.powerTyped then
            x.powerTyped = false
            local c = Theme.COLOR_MANA or Theme.COLOR_POWER
            f.power:SetStatusBarColor(c[1], c[2], c[3], c[4] or 1)
        end
        return
    end
    x = Mine(f)
    x.powerTyped = true
    if preview then return end
    local colors = FS.FrameHelpers and FS.FrameHelpers.POWER_COLORS
    local pt = type(UnitPowerType) == "function" and UnitPowerType(f.unit)
    if colors and Plain(pt) and type(pt) == "number" then
        local c = colors[pt] or Theme.COLOR_MANA or Theme.COLOR_POWER
        f.power:SetStatusBarColor(c[1], c[2], c[3], 1)
    end
end

-------------------------------------------------------------------------------
-- Entry points
-------------------------------------------------------------------------------

-- Called by UnitFrames.ApplyStyle after the OG seating and the whole style's own seating ran.
function Parts.Seat(f)
    if not f.styleKey then return end
    SeatCorners(f)
    SeatPortrait(f)
    SeatBars(f)
    SeatThreat(f)
    SeatTick(f)
    if Get(f, "lowFx") == "off" and not (f.fp and f.fp.wash) then return end
    ApplyWash(f, f.preview)
end

-- Called at the end of Extras.Update (every unit change, threat and target event, each full refresh).
function Parts.Update(f)
    if not f.styleKey or f.preview then return end
    UpdatePortrait(f)
    ApplyName(f, false)
    ApplyInfo(f, false)
    ApplyPowerColor(f, false)
    SeatThreat(f)
    ApplyArrows(f, false)
    local x = f.fp
    if x and x.wash then ApplyWash(f, false) end
end

-- A health tick: the wash follows the percent through its engine curve.
function Parts.OnHealth(f)
    local x = f.fp
    if x and x.wash and not f.preview then ApplyWash(f, false) end
end

-- Sample state for the Style tab's frame.
function Parts.Preview(f)
    if not f.styleKey then return end
    PreviewPortrait(f)
    ApplyName(f, true)
    ApplyInfo(f, true)
    ApplyPowerColor(f, true)
    SeatThreat(f)
    ApplyArrows(f, true)
    ApplyWash(f, true)
    SeatTick(f)
end
