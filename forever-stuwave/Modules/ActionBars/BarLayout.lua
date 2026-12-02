-- Forever STUwave: Bar layout
--
-- The settings and the arithmetic behind customisable action bars (mockup action-bar-customize-2026-11-25: designs 1 Low
-- and tight, 2 Split around the character, 3 Side columns, 4 STUwave minimal with the hub off). This file holds NO frame
-- and touches NO secure object: ActionBars.lua owns the headers and buttons and asks this file what to do with them,
-- BarFade.lua owns the alpha, BarEdit.lua the /fsedit handles, ConfigPageActionBars.lua the page.
--
-- HUB. `actionbars.hub` (default on) is the Console centrepiece. On, the layout is today's and nothing here changes it:
-- bars 1 to 6 sit in the Console's grid and every per bar setting below is ignored (the page greys them). Off, each bar
-- is its own frame laid out from its own settings. The Console reads HubOn() through Console.lua; `/fsconsole` writes
-- the same key.
--
-- A BAR. Keys `actionbars.bar.<n>.<field>`, n = 1 to 8 (bars 7 and 8 are Blizzard's MultiBar6 and MultiBar7, pages 14 and
-- 15; ActionBars.lua skips them cleanly where the client has no such frame):
--   on       the bar exists (1 to 6 default on, 7 and 8 off; bar 1 cannot be removed)
--   count    buttons drawn, 1 to 12;  per  buttons per row, 1 to 12;  size  button edge, design px;  gap  spacing, design px
--   idle / over / combat   when it is on screen: out of combat, while the mouse is on its reveal zone, in combat.
--            All three on (the default) is "always". Alpha only, so a faded bar still takes the mouse and the secure
--            frames are never shown or hidden in combat.
--   hideEmpty  empty slots draw nothing (alpha, and every slot while something is on the cursor)
--   look     "cut" the STUwave cut button, "minimal" flat (thin edge, no glow), "borderless" a bare icon;  plate  the bar's own small plate
--   edge     where it is placed until it is dragged: "B" stacked at the bottom centre, "L" and "R" a column at that edge
--   x, y     a dragged seat (UI units, from the screen's top right, the same convention /fsedit providers use); no value
--            means "placed by edge"
-- Sizes are design px (2560 x 1440) and turn into UI units with FS.Layout.Scale(), snapped to whole physical pixels.
--
-- COMBAT. Everything here that decides a position or a size is applied by ActionBars.lua out of combat (it queues to
-- PLAYER_REGEN_ENABLED); the settings themselves are plain Config writes and may change at any time.

local _, FS = ...

local Config = FS.Config

local BarLayout = {}
FS.BarLayout = BarLayout

BarLayout.MAX_BARS = 8
BarLayout.FIRST_EXTRA = 7

-- Mockup numbers, design px
local BOTTOM_MARGIN = 68      -- the lowest bar's bottom edge, above the screen bottom
local STACK_GAP = 4           -- between stacked bars
local EDGE_MARGIN = 24        -- a column's distance from the screen edge
local COLUMN_GAP = 6          -- between columns on one edge
local CHARACTER_HALF = 90     -- half the character, the split bars' inner edge starts beyond it
local SPLIT_TOP = 800         -- the split bars' top, from the screen top
local PLATE_PAD = 3           -- UI units, a bar's plate around its buttons (ActionBars BAR_PAD)

local SIZE_MIN, SIZE_MAX = 20, 64
local GAP_MIN, GAP_MAX = 0, 16

local PIECE_KEYS = { "keys", "cls", "regen", "pet" }
BarLayout.PIECES = PIECE_KEYS

-------------------------------------------------------------------------------
-- Defaults
-------------------------------------------------------------------------------

local FIELD_DEFAULT = {
    count = 12, per = 12, size = 36, gap = 4,
    idle = true, over = true, combat = true,
    hideEmpty = false, look = "cut", plate = true, edge = "B",
}
BarLayout.FIELD_DEFAULT = FIELD_DEFAULT

local function Key(n, field) return "actionbars.bar." .. n .. "." .. field end
BarLayout.Key = Key

local function BarOnDefault(n) return n <= 6 end

if Config and Config.RegisterDefault then
    Config.RegisterDefault("actionbars.hub", true)
    Config.RegisterDefault("actionbars.fullHide", true)
    Config.RegisterDefault("actionbars.keys", true)
    Config.RegisterDefault("actionbars.cd", true)
    Config.RegisterDefault("actionbars.stance.show", true)
    Config.RegisterDefault("actionbars.micro.show", true)
    Config.RegisterDefault("actionbars.splitGap", 36)
    for _, piece in ipairs(PIECE_KEYS) do
        Config.RegisterDefault("actionbars.piece." .. piece, "own")
    end
    for n = 1, BarLayout.MAX_BARS do
        Config.RegisterDefault(Key(n, "on"), BarOnDefault(n))
        for field, value in pairs(FIELD_DEFAULT) do
            Config.RegisterDefault(Key(n, field), value)
        end
    end
end

local function Get(key)
    if Config and Config.Get then return Config.Get(key) end
end

-------------------------------------------------------------------------------
-- Hub
-------------------------------------------------------------------------------

-- True while the Console hub is on. A saved `/fsconsole off` from before this setting existed counts until the profile
-- stores a hub value of its own.
function BarLayout.HubOn()
    if Config and Config.IsStored and Config.IsStored("actionbars.hub") then
        return Get("actionbars.hub") ~= false
    end
    local db = _G.ForeverSTUwaveDB
    if type(db) == "table" and db.consoleEnabled == false then return false end
    return Get("actionbars.hub") ~= false
end

-- True while the bars are laid out one by one (the hub is off).
function BarLayout.Free()
    return not BarLayout.HubOn()
end

-------------------------------------------------------------------------------
-- A bar's settings
-------------------------------------------------------------------------------

local function Clamp(v, lo, hi, fallback)
    if type(v) ~= "number" or v ~= v then v = fallback end
    if v < lo then return lo end
    if v > hi then return hi end
    return v
end

local function Whole(v, lo, hi, fallback)
    return math.floor(Clamp(v, lo, hi, fallback) + 0.5)
end

-- The look a bar has until it is set: today's cut button, or the flat Minimalist one while the Minimalist theme is on
-- (the themes lane's `FS.Theme.minimal`; absent means false).
function BarLayout.DefaultLook()
    return (FS.Theme and FS.Theme.minimal == true) and "minimal" or "cut"
end

-- The resolved, clamped settings of bar `n` (a fresh table; design px for the sizes).
function BarLayout.Bar(n)
    local d = FIELD_DEFAULT
    local count = Whole(Get(Key(n, "count")), 1, 12, d.count)
    local look = Get(Key(n, "look"))
    local edge = Get(Key(n, "edge"))
    return {
        id = n,
        on = n == 1 or Get(Key(n, "on")) == true,
        count = count,
        per = math.min(count, Whole(Get(Key(n, "per")), 1, 12, d.per)),
        size = Whole(Get(Key(n, "size")), SIZE_MIN, SIZE_MAX, d.size),
        gap = Clamp(Get(Key(n, "gap")), GAP_MIN, GAP_MAX, d.gap),
        idle = Get(Key(n, "idle")) ~= false,
        over = Get(Key(n, "over")) ~= false,
        combat = Get(Key(n, "combat")) ~= false,
        hideEmpty = Get(Key(n, "hideEmpty")) == true,
        look = (look == "borderless" or look == "minimal") and look or BarLayout.DefaultLook(),
        plate = Get(Key(n, "plate")) ~= false,
        edge = (edge == "L" or edge == "R") and edge or "B",
        x = Get(Key(n, "x")),
        y = Get(Key(n, "y")),
    }
end

function BarLayout.Set(n, field, value)
    if Config and Config.Set then return Config.Set(Key(n, field), value) end
    return false
end

-- Back to the bar's defaults, and to its edge placement.
function BarLayout.ResetBar(n)
    for field in pairs(FIELD_DEFAULT) do BarLayout.Set(n, field, nil) end
    BarLayout.Set(n, "on", nil)
    BarLayout.Set(n, "x", nil)
    BarLayout.Set(n, "y", nil)
end

-- True when bar `n` has a seat of its own (it was dragged or placed by a preset).
function BarLayout.HasSeat(n)
    return type(Get(Key(n, "x"))) == "number" and type(Get(Key(n, "y"))) == "number"
end

function BarLayout.ClearSeat(n)
    BarLayout.Set(n, "x", nil)
    BarLayout.Set(n, "y", nil)
end

-- Whether the client has bar `n` at all. ActionBars.lua answers for 7 and 8 (the stock frame must exist).
function BarLayout.Available(n)
    if n < BarLayout.FIRST_EXTRA then return true end
    local ab = FS.ActionBars
    if ab and type(ab.ExtraAvailable) == "function" then return ab.ExtraAvailable(n) == true end
    return false
end

function BarLayout.CountOn()
    local c = 0
    for n = 1, BarLayout.MAX_BARS do
        if BarLayout.Available(n) and BarLayout.Bar(n).on then c = c + 1 end
    end
    return c
end

-- Adds the lowest numbered bar that is off. Returns its number, or nil when every bar there is already shows.
function BarLayout.AddBar()
    for n = 2, BarLayout.MAX_BARS do
        if BarLayout.Available(n) and not BarLayout.Bar(n).on then
            BarLayout.Set(n, "on", true)
            return n
        end
    end
end

-- Takes bar `n` off (never bar 1). Its other settings stay for when it comes back.
function BarLayout.RemoveBar(n)
    if type(n) ~= "number" or n <= 1 or n > BarLayout.MAX_BARS then return false end
    BarLayout.Set(n, "on", false)
    return true
end

function BarLayout.PieceMode(piece)
    -- the pieces are only placed by the hub off layout; with the hub on every piece is its own, whatever was saved
    if not BarLayout.Free() then return "own" end
    local v = Get("actionbars.piece." .. tostring(piece))
    return v == "hidden" and "hidden" or "own"
end

function BarLayout.KeysOn() return Get("actionbars.keys") ~= false end
function BarLayout.CooldownNumbersOn() return Get("actionbars.cd") ~= false end
function BarLayout.FullHide() return Get("actionbars.fullHide") ~= false end
function BarLayout.StanceShown() return Get("actionbars.stance.show") ~= false end
function BarLayout.MicroShown() return Get("actionbars.micro.show") ~= false end

-------------------------------------------------------------------------------
-- When a bar shows
-------------------------------------------------------------------------------

-- The alpha rule. `inZone` is the mouse being on the bar's reveal zone.
function BarLayout.Wanted(cfg, inCombat, inZone)
    if inCombat then
        if cfg.combat then return true end
    elseif cfg.idle then
        return true
    end
    return cfg.over == true and inZone == true
end

-- A bar that can fade: some state hides it.
function BarLayout.CanFade(cfg)
    return not (cfg.idle and cfg.combat)
end

-------------------------------------------------------------------------------
-- Geometry
-------------------------------------------------------------------------------

local function UnitScale()
    local L = FS.Layout
    local s = L and L.Scale and L.Scale()
    if type(s) == "number" and s > 0 then return s end
    return 1
end

local function PixelsPerUnit()
    local helpers = FS.FrameHelpers
    local ppu = helpers and helpers.PixelsPerUnit and UIParent and helpers.PixelsPerUnit(UIParent)
    if type(ppu) == "number" and ppu > 0 then return ppu end
    return 1
end

-- Rounds a UI unit length to whole physical pixels.
function BarLayout.Snap(v)
    local ppu = PixelsPerUnit()
    return math.floor(v * ppu + 0.5) / ppu
end

-- A bar's measures in UI units: button edge, spacing, plate padding, rows, the field and the whole frame.
function BarLayout.Dims(cfg)
    local unit = UnitScale()
    local size = BarLayout.Snap(cfg.size * unit)
    local gap = BarLayout.Snap(cfg.gap * unit)
    local pad = cfg.plate and PLATE_PAD or 0
    local per = math.max(1, math.min(cfg.per, cfg.count))
    local rows = math.ceil(cfg.count / per)
    local fieldW = per * size + (per - 1) * gap
    local fieldH = rows * size + (rows - 1) * gap
    return {
        size = size, gap = gap, pad = pad, per = per, rows = rows,
        fieldW = fieldW, fieldH = fieldH, w = fieldW + 2 * pad, h = fieldH + 2 * pad,
    }
end

-- Where button `i` (1 to count) sits from the frame's top left: x right, y down.
function BarLayout.ButtonOffset(dims, i)
    local col = (i - 1) % dims.per
    local row = math.floor((i - 1) / dims.per)
    return dims.pad + col * (dims.size + dims.gap), dims.pad + row * (dims.size + dims.gap)
end

local function ScreenSize()
    local w = UIParent and UIParent.GetWidth and UIParent:GetWidth()
    local h = UIParent and UIParent.GetHeight and UIParent:GetHeight()
    if type(w) ~= "number" or w <= 0 then w = 2560 end
    if type(h) ~= "number" or h <= 0 then h = 1440 end
    return w, h
end
BarLayout.ScreenSize = ScreenSize

-- Every bar that is on, placed: seats[n] = { w, h, ox, oy, auto }, ox and oy from the screen's top right to the bar's top
-- right corner (UI units), the convention /fsedit's providers use. A bar with a dragged seat keeps it; the others stack
-- by edge and never depend on a bar that was dragged away. A bar that is only faded still takes its place, so a bar
-- that appears never pushes another one.
function BarLayout.Seats()
    local unit = UnitScale()
    local W, H = ScreenSize()
    local seats, order = {}, { B = {}, L = {}, R = {} }
    for n = 1, BarLayout.MAX_BARS do
        if BarLayout.Available(n) then
            local cfg = BarLayout.Bar(n)
            if cfg.on then
                local dims = BarLayout.Dims(cfg)
                local seat = { id = n, w = dims.w, h = dims.h, cfg = cfg, dims = dims }
                seats[n] = seat
                if type(cfg.x) == "number" and type(cfg.y) == "number" then
                    seat.ox, seat.oy, seat.auto = cfg.x, cfg.y, false
                else
                    seat.auto = true
                    local list = order[cfg.edge]
                    list[#list + 1] = seat
                end
            end
        end
    end
    local snap = BarLayout.Snap
    local bottom = BOTTOM_MARGIN * unit
    for _, seat in ipairs(order.B) do
        local top = bottom + seat.h
        local left = W / 2 - seat.w / 2
        seat.ox, seat.oy = snap(left + seat.w - W), snap(top - H)
        bottom = top + STACK_GAP * unit
    end
    local offL, offR = 0, 0
    for _, seat in ipairs(order.L) do
        local left = EDGE_MARGIN * unit + offL
        seat.ox, seat.oy = snap(left + seat.w - W), snap(H / 2 + seat.h / 2 - H)
        offL = offL + seat.w + COLUMN_GAP * unit
    end
    for _, seat in ipairs(order.R) do
        local right = W - EDGE_MARGIN * unit - offR
        seat.ox, seat.oy = snap(right - W), snap(H / 2 + seat.h / 2 - H)
        offR = offR + seat.w + COLUMN_GAP * unit
    end
    return seats
end

-- A seat's rect in UIParent coordinates (left, top from the screen bottom, width, height): what a handle covers.
function BarLayout.SeatRect(seat)
    local W, H = ScreenSize()
    return seat.ox + W - seat.w, seat.oy + H, seat.w, seat.h
end

-- The reveal zone of a group of bars that can hide: the union of their rects padded by `pad` UI units, as
-- left, bottom, right, top in UIParent coordinates. Bars are grouped by edge so a column and a row do not share one.
function BarLayout.Zones(seats, pad)
    pad = pad or 14
    local zones = {}
    for _, seat in pairs(seats) do
        local cfg = seat.cfg
        if cfg.over and not cfg.idle then
            local left, top, w, h = BarLayout.SeatRect(seat)
            local z = zones[cfg.edge]
            local r, b = left + w, top - h
            if not z then
                zones[cfg.edge] = { left = left - pad, bottom = b - pad, right = r + pad, top = top + pad }
            else
                z.left = math.min(z.left, left - pad)
                z.bottom = math.min(z.bottom, b - pad)
                z.right = math.max(z.right, r + pad)
                z.top = math.max(z.top, top + pad)
            end
        end
    end
    return zones
end

-------------------------------------------------------------------------------
-- Split (design 2)
-------------------------------------------------------------------------------

-- Seats bars 1 and 2 either side of the character: bar 1 left, bar 2 right, their tops level, each block's inner edge
-- `gap` design px beyond the character's half width.
function BarLayout.SplitTo(gap)
    gap = Clamp(gap, 0, 300, 36)
    local unit = UnitScale()
    local W = ScreenSize()
    local d = (CHARACTER_HALF + gap) * unit
    local one, two = BarLayout.Bar(1), BarLayout.Bar(2)
    local w1, w2 = BarLayout.Dims(one).w, BarLayout.Dims(two).w
    local oy = BarLayout.Snap(-SPLIT_TOP * unit)
    BarLayout.Set(1, "x", BarLayout.Snap(-W / 2 - d))
    BarLayout.Set(1, "y", oy)
    BarLayout.Set(2, "x", BarLayout.Snap(-W / 2 + d + w2))
    BarLayout.Set(2, "y", oy)
    return w1, w2
end

-- Bar 2 takes bar 1's shape and mirrors its seat across the screen's centre line.
function BarLayout.MirrorBar2()
    local one = BarLayout.Bar(1)
    for _, field in ipairs({ "count", "per", "size", "gap", "look", "plate", "hideEmpty" }) do
        BarLayout.Set(2, field, Get(Key(1, field)))
    end
    if BarLayout.HasSeat(1) then
        local W = ScreenSize()
        local w1 = BarLayout.Dims(one).w
        -- bar 1 spans [left, left + w1]; its mirror spans [W - left - w1, W - left], so its right edge is W - left
        local left = one.x + W - w1
        BarLayout.Set(2, "x", BarLayout.Snap(W - left - W))
        BarLayout.Set(2, "y", one.y)
    end
end

-------------------------------------------------------------------------------
-- Presets
-------------------------------------------------------------------------------

-- Each preset is a function writing settings. Every bar not named is turned off so the picture matches the mockup, and a
-- bar's seat is cleared unless the preset places it.
local function Clear(bars)
    for n = 1, BarLayout.MAX_BARS do
        BarLayout.ClearSeat(n)
        if n > 1 then BarLayout.Set(n, "on", bars[n] ~= nil) end
        local spec = bars[n]
        if spec then
            for field in pairs(FIELD_DEFAULT) do BarLayout.Set(n, field, nil) end
            for field, value in pairs(spec) do BarLayout.Set(n, field, value) end
        end
    end
end

local function Pieces(own)
    for _, piece in ipairs(PIECE_KEYS) do
        BarLayout.SetPiece(piece, own[piece] or "own")
    end
end

function BarLayout.SetPiece(piece, mode)
    if Config and Config.Set then Config.Set("actionbars.piece." .. piece, mode == "hidden" and "hidden" or "own") end
end

BarLayout.PRESETS = {
    {
        key = "hub", label = "Console hub",
        tip = "Today's look: the Console plate with every bar in its grid, the quick keys, the class tabs and the pet bar riding on it.",
        apply = function() Config.Set("actionbars.hub", true) end,
    },
    {
        key = "low", label = "Low and tight",
        tip = "One borderless row of bar 1, low and centred. Bar 2 shows on mouseover or in combat, bar 3 on mouseover only. No plate, no hub.",
        apply = function()
            Config.Set("actionbars.hub", false)
            local base = { size = 48, gap = 4, look = "borderless", plate = false, count = 12, per = 12, edge = "B" }
            local function bar(idle, combat)
                local t = {}
                for k, v in pairs(base) do t[k] = v end
                t.idle, t.over, t.combat = idle, true, combat
                return t
            end
            Clear({ bar(true, true), bar(false, true), bar(false, false) })
            Config.Set("actionbars.fullHide", true)
        end,
    },
    {
        key = "split", label = "Split around the character",
        tip = "Bar 1 left and bar 2 right of your character, two rows of six, each with its own small plate. Drag either one in the layout editor.",
        apply = function()
            Config.Set("actionbars.hub", false)
            local spec = { size = 60, gap = 5, count = 12, per = 6, look = "cut", plate = true }
            Clear({ spec, spec })
            BarLayout.SplitTo(Get("actionbars.splitGap"))
        end,
    },
    {
        key = "side", label = "Side columns",
        tip = "Bar 1 stays at the bottom. Bars 2 and 3 are one button wide columns at the right edge and bar 4 one at the left edge, all three shown on mouseover.",
        apply = function()
            Config.Set("actionbars.hub", false)
            local main = { size = 44, gap = 4, look = "borderless", plate = false, count = 12, per = 12, edge = "B" }
            local function column(edge)
                return { size = 40, gap = 4, look = "borderless", plate = false, count = 12, per = 1, edge = edge,
                    idle = false, over = true, combat = false }
            end
            Clear({ main, column("R"), column("R"), column("L") })
        end,
    },
    {
        key = "minimal", label = "STUwave minimal",
        tip = "Three stacked rows of cut buttons with no plate. Bars 1 and 2 stay up, bar 3 shows on mouseover or in combat. Quick keys, class tabs and the mana regen box get their own frames; the pet bar is hidden.",
        apply = function()
            Config.Set("actionbars.hub", false)
            local function row(idle)
                return { size = 40, gap = 4, look = "minimal", plate = false, count = 12, per = 12, edge = "B",
                    idle = idle, over = true, combat = true }
            end
            Clear({ row(true), row(true), row(false) })
            Pieces({ pet = "hidden" })
        end,
    },
}

-- Applies a preset by key. Returns false for an unknown key.
function BarLayout.ApplyPreset(key)
    for _, preset in ipairs(BarLayout.PRESETS) do
        if preset.key == key then
            preset.apply()
            return true
        end
    end
    return false
end

-------------------------------------------------------------------------------
-- Change notice
-------------------------------------------------------------------------------

-- Any actionbars.* write (a preset writes dozens) marks the layout dirty; one pass runs a frame later. ActionBars.lua
-- applies it out of combat only, BarFade.lua re-reads its rules.
local dirty = false
local listeners = {}

function BarLayout.OnChanged(fn)
    if type(fn) == "function" then listeners[#listeners + 1] = fn end
end

local function Flush()
    dirty = false
    for _, fn in ipairs(listeners) do pcall(fn) end
end

function BarLayout.Touch()
    if dirty then return end
    dirty = true
    if C_Timer and C_Timer.After then
        C_Timer.After(0, Flush)
    else
        Flush()
    end
end

if Config and Config.OnAnyChange then
    Config.OnAnyChange(function(key)
        if type(key) == "string" and key:sub(1, 11) == "actionbars." then BarLayout.Touch() end
    end)
end
if Config and Config.OnProfileChange then
    Config.OnProfileChange(function() BarLayout.Touch() end)
end

if FS.ActionBars and FS.ActionBars.Reapply then
    BarLayout.OnChanged(function() FS.ActionBars.Reapply() end)
end
