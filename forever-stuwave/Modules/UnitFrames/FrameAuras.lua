-- Forever STUwave: Frame auras (settings and geometry)
-- Option group 05 Auras of the unit frames (player, target, focus, boss): which buffs and debuffs a frame shows, where they
-- sit (below, above, left or right of the frame), how big, how many rows, only the ones the player cast, a timer (number,
-- sweep or none) and, for debuffs, a border by type. Settings are bars.<frame>.<suffix> (FrameStyle.lua).
--
-- This file owns the defaults and the pure geometry both drawing layers share:
--   TargetAuras.lua        the Lua layer: reads auras out of combat and draws the icons (today's look at the defaults)
--   FrameAurasEngine.lua   the in combat layer: an AuraContainer (the nameplate recipe) reads and draws them in a fight
-- Defaults equal what the frames draw today: target and focus show their debuffs and buffs below the frame, 24 px icons,
-- the number timer. Player and boss show nothing until switched on.

local _, FS = ...

local Style = FS.FrameStyle
if not Style then return end
local Config = FS.Config

local FA = {}
FS.FrameAuras = FA

FA.FRAMES = { "player", "target", "focus", "boss" }
FA.CATS = { "debuff", "buff" }
FA.PREFIX = { debuff = "db", buff = "bf" }

-- What TargetAuras.lua drew before these settings existed.
FA.TODAY = { SIZE = 24, GAP = 4, COLS = 9, DEBUFF_MAX = 16, BUFF_MAX = 32 }

FA.PLACES = { { "below", "Below" }, { "above", "Above" }, { "left", "Left of frame" }, { "right", "Right of frame" } }
FA.TIMERS = { { "number", "Number" }, { "sweep", "Sweep" }, { "none", "None" } }
FA.ROWS = { { 0, "Auto" }, { 1, "1" }, { 2, "2" }, { 3, "3" }, { 4, "4" } }

local function Is(list, value)
    for _, item in ipairs(list) do
        if item[1] == value then return true end
    end
    return false
end

-------------------------------------------------------------------------------
-- Defaults
-------------------------------------------------------------------------------

local SHOWN_TODAY = { target = true, focus = true }

local function Register(frame, suffix, value)
    Config.RegisterDefault(Style.Key(frame, suffix), value)
    local set = Style.DEFAULTS and Style.DEFAULTS[frame]
    if set then set[suffix] = value end
end

for _, frame in ipairs(FA.FRAMES) do
    for _, cat in ipairs(FA.CATS) do
        local p = FA.PREFIX[cat]
        Register(frame, p .. "Show", SHOWN_TODAY[frame] == true)
        Register(frame, p .. "Place", "below")
        Register(frame, p .. "Size", FA.TODAY.SIZE)
        Register(frame, p .. "Rows", 0)
        Register(frame, p .. "Mine", false)
        Register(frame, p .. "Timer", "number")
    end
    Register(frame, "dbType", false)
end

-------------------------------------------------------------------------------
-- Reading one block
-------------------------------------------------------------------------------

local function Number(frame, suffix, lo, hi)
    local v = Style.Get(frame, suffix)
    if type(v) ~= "number" or FS.IsSecret and FS.IsSecret(v) then v = Style.Default(frame, suffix) end
    if type(v) ~= "number" then return lo end
    return math.max(lo, math.min(hi, v))
end

-- { show, place, size, rows, mine, timer, byType } of the block `cat` ("debuff" or "buff") of a frame.
function FA.Read(frame, cat)
    local p = FA.PREFIX[cat]
    local place = Style.Get(frame, p .. "Place")
    if not Is(FA.PLACES, place) then place = "below" end
    local timer = Style.Get(frame, p .. "Timer")
    if not Is(FA.TIMERS, timer) then timer = "number" end
    return {
        show = Style.Get(frame, p .. "Show") == true,
        place = place,
        size = math.floor(Number(frame, p .. "Size", 12, 40) + 0.5),
        rows = math.floor(Number(frame, p .. "Rows", 0, 4) + 0.5),
        mine = Style.Get(frame, p .. "Mine") == true,
        timer = timer,
        byType = cat == "debuff" and Style.Get(frame, "dbType") == true,
    }
end

function FA.Sideways(place) return place == "left" or place == "right" end

-------------------------------------------------------------------------------
-- Geometry (plain numbers, no frame touched)
-------------------------------------------------------------------------------

-- Icons on one line: along the frame's width for below and above (never fewer than today's nine, so the focus frame keeps
-- its row), along its height for the sides.
function FA.PerLine(frame, cat)
    local c = FA.Read(frame, cat)
    local gap = FA.TODAY.GAP
    local span
    if FA.Sideways(c.place) then
        span = Style.FrameHeight(frame) + gap
    else
        span = math.max(Style.Number(frame, "w") + gap, FA.TODAY.COLS * (FA.TODAY.SIZE + gap))
    end
    return math.max(1, math.floor(span / (c.size + gap)))
end

-- The most icons the block draws: today's caps on Auto, rows times the icons per line otherwise.
function FA.MaxCount(frame, cat)
    local c = FA.Read(frame, cat)
    if c.rows == 0 then return cat == "debuff" and FA.TODAY.DEBUFF_MAX or FA.TODAY.BUFF_MAX end
    return c.rows * FA.PerLine(frame, cat)
end

-- Where icon number `index0` (from 0) sits in its container: point, x, y (the point of the container it hangs from).
function FA.SlotPoint(place, index0, size, gap, perLine)
    local pitch = size + gap
    local along, line = index0 % perLine, math.floor(index0 / perLine)
    if place == "above" then return "BOTTOMLEFT", along * pitch, line * pitch end
    if place == "right" then return "TOPLEFT", line * pitch, -along * pitch end
    if place == "left" then return "TOPRIGHT", -line * pitch, -along * pitch end
    return "TOPLEFT", along * pitch, -line * pitch
end

-- The size a container needs for `count` icons: width and height (a flat edge is one pixel, never zero).
function FA.Extent(place, count, size, gap, perLine)
    if count <= 0 then return 1, 1 end
    local pitch = size + gap
    local lines = math.ceil(count / perLine)
    if FA.Sideways(place) then
        return lines * pitch, math.min(count, perLine) * pitch
    end
    return math.min(count, perLine) * pitch, lines * pitch
end

-- How a container of `place` hangs off what it follows (the frame's visual, or the container before it on that side):
-- a list of { point, relativePoint, x, y }. Below and above span the width (today's two anchors), the sides one corner.
function FA.Anchors(place)
    local g = FA.TODAY.GAP
    if place == "above" then
        return { { "BOTTOMLEFT", "TOPLEFT", 0, g }, { "BOTTOMRIGHT", "TOPRIGHT", 0, g } }
    elseif place == "right" then
        return { { "TOPLEFT", "TOPRIGHT", g, 0 } }
    elseif place == "left" then
        return { { "TOPRIGHT", "TOPLEFT", -g, 0 } }
    end
    return { { "TOPLEFT", "BOTTOMLEFT", 0, -g }, { "TOPRIGHT", "BOTTOMRIGHT", 0, -g } }
end

-- The corner the first icon starts from and the way the engine flow grows: point, horizontal, vertical, vertical axis.
function FA.Flow(place)
    if place == "above" then return "BOTTOMLEFT", 1, 1, false end
    if place == "right" then return "TOPLEFT", 1, -1, true end
    if place == "left" then return "TOPRIGHT", -1, -1, true end
    return "TOPLEFT", 1, -1, false
end

-- The frame keys that have a built frame this session, each with its { unit, frame } list.
function FA.Units(key)
    if key == "boss" then
        local out = {}
        for _, f in ipairs(FS.boss or {}) do out[#out + 1] = { unit = f.unit, frame = f } end
        return out
    end
    local f = FS[key]
    if f then return { { unit = f.unit, frame = f } } end
    return {}
end
