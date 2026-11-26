-- Forever STUwave: Bar fade
--
-- Per bar visibility (idle, mouseover, combat) for the free layout, by ALPHA ONLY. A header's alpha is not a protected
-- write, so it follows combat at once; nothing here shows, hides, anchors or sizes a secure frame. A bar at alpha 0 still
-- takes the mouse, which is what lets the mouseover reveal work. The rules live in BarLayout.Wanted.
--
-- The reveal zone of a bar that can hide is the union of such bars on the same edge, padded (BarLayout.Zones). The
-- cursor is read by hand (GetCursorPosition over the effective scale) so nothing depends on a frame's mouse state.
-- While the layout editor is open, or something is on the cursor, every bar is fully shown. With the hub on every
-- header is left at alpha 1.
--
-- One driver frame runs OnUpdate at a coarse tick only while some bar can fade; with none it has no script at all.

local _, FS = ...

local BarFade = {}
FS.BarFade = BarFade

local TICK = 0.05
local FADE_SECONDS = 0.15
local FAINT = 0.12          -- what a hidden bar shows at when "fully invisible" is off

local inCombat = false
local forced = {}           -- reason -> true (the layout editor)
local driver
local elapsed = 0

local function Layout() return FS.BarLayout end

local function Forced()
    return next(forced) ~= nil
end

local function CursorHolds()
    return type(GetCursorInfo) == "function" and GetCursorInfo() ~= nil
end

local function MouseInside(z, header)
    if type(GetCursorPosition) ~= "function" then return false end
    local x, y = GetCursorPosition()
    if type(x) ~= "number" then return false end
    local scale = (header and header.GetEffectiveScale and header:GetEffectiveScale()) or (UIParent.GetEffectiveScale and UIParent:GetEffectiveScale()) or 1
    if not scale or scale <= 0 then scale = 1 end
    x, y = x / scale, y / scale
    return x >= z.left and x <= z.right and y >= z.bottom and y <= z.top
end

-- The alpha bar `id` should have now.
function BarFade.Target(cfg, inZone)
    local L = Layout()
    if Forced() or CursorHolds() then return 1 end
    if L.Wanted(cfg, inCombat, inZone) then return 1 end
    return L.FullHide() and 0 or FAINT
end

local function Targets()
    local ab, L = FS.ActionBars, Layout()
    local out, anyFade = {}, false
    if not (ab and L and ab.Headers) then return out, false end
    local free = ab.IsFree and ab.IsFree()
    local seats = free and ab.seats or nil
    local zones = seats and L.Zones(seats) or {}
    for _, header in ipairs(ab.Headers()) do
        local seat = seats and seats[header.fsId]
        if not free or not seat then
            out[header] = 1
        else
            local cfg = seat.cfg
            local z = zones[cfg.edge]
            local inZone = cfg.over and not cfg.idle and z ~= nil and MouseInside(z, header)
            if L.CanFade(cfg) then anyFade = true end
            out[header] = BarFade.Target(cfg, inZone)
        end
    end
    return out, anyFade
end

local function Step(dt, settle)
    local targets, anyFade = Targets()
    local moving = false
    for header, target in pairs(targets) do
        local a = header:GetAlpha() or 1
        if a ~= target then
            if settle then
                a = target
            else
                local step = dt / FADE_SECONDS
                if a < target then a = math.min(target, a + step) else a = math.max(target, a - step) end
            end
            header:SetAlpha(a)
            if a ~= target then moving = true end
        end
    end
    return anyFade, moving
end

local function SetDriver(on)
    if on and not driver then
        driver = CreateFrame("Frame", "FSBarFadeDriver")
    end
    if not driver then return end
    if on then
        driver:SetScript("OnUpdate", function(_, dt)
            elapsed = elapsed + (dt or 0)
            if elapsed < TICK then return end
            local step = elapsed
            elapsed = 0
            Step(step, false)
        end)
    else
        driver:SetScript("OnUpdate", nil)
    end
end

-- Re-reads the rules (a setting changed, a bar seated). Moves alpha toward the target on the next ticks.
function BarFade.Refresh()
    local anyFade = Step(0, false)
    SetDriver(anyFade)
end

-- Jumps every header straight to its target alpha (a preset, the editor opening, tests).
function BarFade.Settle()
    local anyFade = Step(0, true)
    SetDriver(anyFade)
end

function BarFade.Tick(dt)
    Step(dt, false)
end

-- The layout editor shows every bar while it is open.
function BarFade.ForceShow(reason, on)
    forced[reason or "x"] = on and true or nil
    BarFade.Settle()
    if FS.ActionBars then
        FS.ActionBars.forceAllEmpty = Forced()
        if FS.ActionBars.ApplyEmpty then FS.ActionBars.ApplyEmpty(Forced()) end
    end
end

function BarFade.InCombat() return inCombat end

local events = CreateFrame("Frame")
events:RegisterEvent("PLAYER_REGEN_DISABLED")
events:RegisterEvent("PLAYER_REGEN_ENABLED")
events:RegisterEvent("PLAYER_ENTERING_WORLD")
events:SetScript("OnEvent", function(_, event)
    if event == "PLAYER_REGEN_DISABLED" then
        inCombat = true
    elseif event == "PLAYER_REGEN_ENABLED" then
        inCombat = false
    else
        inCombat = type(InCombatLockdown) == "function" and InCombatLockdown() or false
    end
    BarFade.Refresh()
end)

if Layout() and Layout().OnChanged then
    Layout().OnChanged(function() BarFade.Refresh() end)
end
