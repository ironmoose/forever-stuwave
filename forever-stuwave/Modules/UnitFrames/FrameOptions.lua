-- Forever STUwave: Frame options
-- The option groups a unit frame (player, target, focus, boss) can wear on top of its style:
--   03 Colours: the health fill's colour (class, reaction, or a green to red gradient the engine picks).
--   09 Fade: the frame dims at full health or out of combat.
--   12 Copy style: copy one frame's look onto another, or put a frame back to its defaults.
-- Settings are bars.<frame>.<suffix> (FrameStyle.lua). Health is a secret number: the gradient colour and the full health
-- fade come from engine curves (UnitHealthPercent with a curve) handed straight to SetStatusBarColor / SetAlpha, and nothing
-- here compares or computes on a health value. Everything drawn is on the plain visual child, so it works in combat.

local _, FS = ...

local Style = FS.FrameStyle
local IsSecret = FS.IsSecret or function() return false end

local Options = {}
FS.FrameOptions = Options

Options.HP_COLORS = { { "default", "STUwave" }, { "class", "Class" }, { "reaction", "Reaction" }, { "gradient", "Gradient" } }
Options.FADES = { { "off", "Off" }, { "full", "At full health" }, { "combat", "Out of combat" } }

local FRAMES = { "player", "target", "focus", "boss" }
Options.FRAMES = FRAMES

-------------------------------------------------------------------------------
-- 03 Colours
-------------------------------------------------------------------------------

local FRIENDLY, NEUTRAL, HOSTILE = { 0.25, 0.9, 0.45 }, { 1, 0.82, 0.2 }, { 1, 0.28, 0.32 }

local function ClassColor(unit)
    local ok, _, file = pcall(UnitClass, unit)
    if not ok or type(file) ~= "string" or IsSecret(file) then return nil end
    local colors = _G.RAID_CLASS_COLORS
    local c = colors and colors[file]
    if c then return { c.r, c.g, c.b } end
end

local function ReactionColor(unit)
    local ok, reaction = pcall(UnitReaction, unit, "player")
    if not ok or type(reaction) ~= "number" or IsSecret(reaction) then return nil end
    if reaction >= 5 then return FRIENDLY end
    if reaction == 4 then return NEUTRAL end
    return HOSTILE
end

Options.ClassColor, Options.ReactionColor = ClassColor, ReactionColor

local gradient = nil
local function GradientCurve()
    if gradient ~= nil then return gradient end
    gradient = false
    local util, enum = _G.C_CurveUtil, _G.Enum
    if util and util.CreateColorCurve and enum and enum.LuaCurveType and type(_G.CreateColor) == "function" then
        local ok, built = pcall(function()
            local curve = util.CreateColorCurve()
            curve:SetType(enum.LuaCurveType.Linear)
            curve:AddPoint(0, _G.CreateColor(HOSTILE[1], HOSTILE[2], HOSTILE[3], 1))
            curve:AddPoint(0.5, _G.CreateColor(NEUTRAL[1], NEUTRAL[2], NEUTRAL[3], 1))
            curve:AddPoint(1, _G.CreateColor(FRIENDLY[1], FRIENDLY[2], FRIENDLY[3], 1))
            return curve
        end)
        if ok then gradient = built end
    end
    return gradient
end

local gradientBroken = false
local function ApplyGradient(bar, unit)
    local curve = GradientCurve()
    if not curve or gradientBroken or type(_G.UnitHealthPercent) ~= "function" then return false end
    local ok, color = pcall(_G.UnitHealthPercent, unit, false, curve)
    if not (ok and color and color.GetRGBA) then gradientBroken = true; return false end
    if not pcall(function() bar:SetStatusBarColor(color:GetRGBA()) end) then gradientBroken = true; return false end
    return true
end

-- Called by UnitFrames.UpdateHealthBar after it put the OG colour back. Returns true when it painted its own.
function Options.OnHealth(frame)
    local key = frame.styleKey
    if not key then return false end
    local mode = Style.Get(key, "hpColor")
    if mode ~= "default" then
        local bar, unit = frame.health, frame.unit
        if mode == "gradient" then
            if ApplyGradient(bar, unit) then return true end
        else
            local rgb = (mode == "class" and ClassColor(unit)) or (mode == "reaction" and ReactionColor(unit)) or nil
            if rgb then bar:SetStatusBarColor(rgb[1], rgb[2], rgb[3], 1); return true end
        end
    end
    return false
end

-------------------------------------------------------------------------------
-- 09 Fade
-------------------------------------------------------------------------------

local fadeCurves = {}
local function FadeCurve(base, faded)
    local id = base .. ":" .. faded
    if fadeCurves[id] ~= nil then return fadeCurves[id] end
    fadeCurves[id] = false
    local util, enum = _G.C_CurveUtil, _G.Enum
    if util and util.CreateCurve and enum and enum.LuaCurveType then
        local ok, built = pcall(function()
            local curve = util.CreateCurve()
            curve:SetType(enum.LuaCurveType.Step)
            curve:AddPoint(0, base)
            curve:AddPoint(0.9999, faded)
            return curve
        end)
        if ok then fadeCurves[id] = built end
    end
    return fadeCurves[id]
end

local fadeBroken = false
local function InCombat()
    local f = _G.UnitAffectingCombat
    return type(f) == "function" and f("player") == true
end

-- The frame's opacity with the fade applied. The base is the Frame Opacity row; the fade multiplies it.
function Options.ApplyFade(frame)
    local key = frame.styleKey
    if not key or not frame.visual then return end
    local base = Style.Number(key, "alpha") / 100
    local mode = Style.Get(key, "fade")
    local faded = base * Style.Number(key, "fadeAmt") / 100
    if mode == "combat" then
        frame.visual:SetAlpha(InCombat() and base or faded)
    elseif mode == "full" then
        local curve = FadeCurve(base, faded)
        -- a preview (no unit) or an empty target reads nothing: it shows the base and never latches the fade off
        local exists = frame.unit and type(_G.UnitExists) == "function" and _G.UnitExists(frame.unit) == true
        if curve and exists and not fadeBroken and type(_G.UnitHealthPercent) == "function" then
            local ok, alpha = pcall(_G.UnitHealthPercent, frame.unit, false, curve)
            if ok and type(alpha) == "number" and pcall(frame.visual.SetAlpha, frame.visual, alpha) then return end
            if not ok then fadeBroken = true end   -- only a refused call turns it off for the session, not a passing nil
        end
        frame.visual:SetAlpha(base)
    else
        frame.visual:SetAlpha(base)
    end
end

-- A frame named by the settings, then Options.Apply for all of them on combat changes.
local watcher = CreateFrame("Frame")
watcher:RegisterEvent("PLAYER_REGEN_DISABLED")
watcher:RegisterEvent("PLAYER_REGEN_ENABLED")
watcher:SetScript("OnEvent", function()
    for _, id in ipairs(FRAMES) do
        local f = FS[id]
        if f and Style.Get(f.styleKey or id, "fade") == "combat" then Options.ApplyFade(f) end
    end
end)

-------------------------------------------------------------------------------
-- 12 Copy style
-------------------------------------------------------------------------------

-- Geometry stays with its frame: a copy brings the look, not the size.
local KEEP = { w = true, fh = true }

function Options.Copy(from, to)
    if from == to then return false end
    local source, target = Style.DEFAULTS[from], Style.DEFAULTS[to]
    if not source or not target then return false end
    local n = 0
    for suffix in pairs(target) do
        if source[suffix] ~= nil and not KEEP[suffix] then
            local value = Style.Get(from, suffix)
            if Style.Get(to, suffix) ~= value then
                Style.Set(to, suffix, value)
                n = n + 1
            end
        end
    end
    return true, n
end

function Options.ResetFrame(frame)
    local set = Style.DEFAULTS[frame]
    if not set then return false end
    for suffix in pairs(set) do
        if Style.IsStored(frame, suffix) then Style.Reset(frame, suffix) end
    end
    return true
end
