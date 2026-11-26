-- Forever STUwave: Bar edit
--
-- Registers the action bars' /fsedit handles with Core/LayoutEdit.lua: one handle per bar that is on (ids "bar1" to
-- "bar8") and one for the quick keys strip ("quickkeys"), all only while the hub is off. A bar's handle covers its
-- frame; a drop writes the seat (`actionbars.bar.<n>.x` and `.y`, offsets from the screen's top right) and seats the bars
-- again at once (the editor refuses to open in combat). Reset clears the seat, so the bar goes back to its edge
-- placement. While the editor is open every bar is shown at full alpha (BarFade.ForceShow). The grouped "Action bars"
-- handle of the hub layout stays for the hub and is dropped for the free layout.
--
-- Loads after Core/LayoutEdit.lua (the .toc says where).

local _, FS = ...

local LE = FS.LayoutEdit
local BL = FS.BarLayout
if not (LE and LE.RegisterPiece and BL) then return end

local function Bars() return FS.ActionBars end

local function SeatOf(n)
    local ab = Bars()
    return ab and ab.IsFree and ab.IsFree() and ab.seats and ab.seats[n] or nil
end

local function Reseat()
    local ab = Bars()
    if ab and ab.Reapply then ab.Reapply() end
end

local function BarProvider(n)
    local P = {}
    function P.Ready()
        local seat = SeatOf(n)
        if not seat then return false end
        for _, header in ipairs(Bars().Headers()) do
            if header.fsId == n then return header:IsShown() == true end
        end
        return false
    end
    function P.Rect()
        local seat = SeatOf(n)
        if not seat then return nil end
        return BL.SeatRect(seat)
    end
    function P.Offsets()
        local seat = SeatOf(n)
        if not seat then return nil end
        return seat.ox, seat.oy
    end
    function P.Move(x, y)
        if InCombatLockdown() then return false, "combat" end
        BL.Set(n, "x", x)
        BL.Set(n, "y", y)
        Reseat()
        return true
    end
    function P.Reset()
        if InCombatLockdown() then return false, "combat" end
        BL.ClearSeat(n)
        Reseat()
        return true
    end
    return P
end

for n = 1, BL.MAX_BARS do
    LE.RegisterPiece({
        id = "bar" .. n, label = n == 1 and "Main bar" or ("Bar " .. n), provider = BarProvider(n),
        page = "ab", tab = "g",
    })
end

-- The hub's grouped handle has nothing to move once the bars stand alone.
LE.SetHiddenWhen("action", function() return BL.Free() end)

-- Quick keys strip
local function Keys() return FS.ConsoleKeys end

local KeysSeat = {}
function KeysSeat.Ready()
    local k = Keys()
    return k ~= nil and k.Mode and k.Mode() == "strip" and k.StripRect() ~= nil
end
function KeysSeat.Rect()
    local k = Keys()
    return k and k.StripRect and k.StripRect() or nil
end
function KeysSeat.Offsets()
    local k = Keys()
    local strip = k and k.strip
    if not (strip and strip.GetRight and strip:GetRight()) then return nil end
    return strip:GetRight() - UIParent:GetRight(), strip:GetTop() - UIParent:GetTop()
end
function KeysSeat.Move(x, y)
    if InCombatLockdown() then return false, "combat" end
    FS.Config.Set("actionbars.piece.keys.x", x)
    FS.Config.Set("actionbars.piece.keys.y", y)
    local k = Keys()
    if k and k.Refresh then k.Refresh() end
    return true
end
function KeysSeat.Reset()
    if InCombatLockdown() then return false, "combat" end
    FS.Config.Set("actionbars.piece.keys.x", nil)
    FS.Config.Set("actionbars.piece.keys.y", nil)
    return true
end

LE.RegisterPiece({ id = "quickkeys", label = "Quick keys", provider = KeysSeat, page = "ab", tab = "g" })

if LE.OnEditChanged and FS.BarFade then
    LE.OnEditChanged(function(editing) FS.BarFade.ForceShow("edit", editing == true) end)
end
