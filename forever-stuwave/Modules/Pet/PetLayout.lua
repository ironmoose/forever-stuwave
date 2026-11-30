-- Forever STUwave: Pet bar layouts (pure data and arithmetic, no frames)
--
-- The pet bar is one set of switches: which pieces show (cast bar, mana, buttons, name, level, portrait), how big the
-- bars are, where the buttons sit and how they are arranged, whether the bars run across or up and down, the panel (frame
-- or none) and a fade out of combat. Seven layouts load as presets that set those switches (mockups/pet-bar-polish-2026-11-25.html,
-- "Pet bar layouts": 1 Minimal, 2 Minimal with key row, 3 Split, 4 Vertical, 5 Pill by player frame, 6 Keys only, 7 Today).
-- Today is the default and every switch starts at today's value, so a player who touches nothing sees nothing change.
--
-- This file reads the settings (Read), decides whether they still describe today's panel (IsCustom), computes every
-- rectangle of the panel from them (Compute, design px, y down, relative to the panel's top left: the mockup's ilayout
-- engine, ported) and loads and recognises presets (Apply, Match). PetFrame.lua seats its frames from Compute; the Pet
-- bar page's preview draws the same rectangles. Nothing here touches a frame, so it runs in combat and in a bare harness.
--
-- Settings (all default to today): pet.mana, pet.buttons, pet.portrait, pet.btnSize, pet.btnRows, pet.btnSide, pet.vertical,
-- pet.chrome, pet.fade, pet.fadeAlpha, pet.anchor; the sizes are the Pet bar page's existing bars.pet.w, hpH, mpH and the
-- pieces name and level are bars.pet.name and level; the cast bar is pet.cast.
--
-- Headless check: python3 tools/petlayout-harness.py

local _, FS = ...
FS.PetLayout = FS.PetLayout or {}
local PetLayout = FS.PetLayout

local Config = FS.Config

-------------------------------------------------------------------------------
-- Constants (design px). The mockup names are in the comments.
-------------------------------------------------------------------------------

PetLayout.NAME_ROW = 9        -- the 9 high name row above the health bar
PetLayout.ROW_GAP = 1         -- name row to health bar
PetLayout.PAIR_GAP = 2        -- health bar to mana bar
PetLayout.CAST_W = 198        -- the cast plate (PetCastBar.lua), always this size
PetLayout.CAST_H = 26
PetLayout.GAP = 4             -- bars to cast plate, bars to buttons beside them
PetLayout.ROW_GAP_TOP = 3     -- bars row to buttons row
PetLayout.INSIDE_AT = 12      -- a health bar this tall carries the name on the bar (the mockup's hpH >= 12)
PetLayout.PAD = { l = 6, t = 5, r = 6, b = 4 }   -- the panel's insets (PetFrame.lua INSET_*)
-- Under the iron themes the plate's 6 pixel stair turns a 12 pixel corner cell and its frame line runs 3 pixels in, so what stands in
-- a corner (the portrait chip, the end buttons, the cast plate) needs 13 pixels along the two sides and 4 from every one: 7 along the
-- sides, 6 under the top and bottom edges. PHYSICAL pixels, not design pixels: the baked stair is the same few texels at any scale
-- (the engine draws a nine-sliced texel one physical pixel each), so Pad() turns these into design pixels for the screen it is asked
-- on (ThemeMaterials.IronPad, like every other iron inset) and never gives less than PAD. They are the design pixels at 1440 high.
PetLayout.IRON_PAD_PX = { l = 7, t = 6, r = 7, b = 6 }
PetLayout.VERT_HDR = 10       -- the name above vertical bars
PetLayout.VERT_FOOT = 8       -- the number under vertical bars
PetLayout.VERT_MIN_LEN = 60
PetLayout.VERT_MIN_W = 34
PetLayout.VERT_BAR_GAP = 3
PetLayout.CHIP_GAP = 3        -- portrait chip to the bars
PetLayout.NUM_BUTTONS = 10

-- The panel's insets in force, design px: PAD (the same table every call) in every theme but Viking and Runestone, which get the
-- physical pixels of IRON_PAD_PX in design pixels at the layout scale (a design pixel is physical height / 1440 of a pixel, so the
-- same panel needs more of them on a shorter screen and fewer on a taller one) and never under PAD. Read when a panel is planned: the
-- dock chrome (PetDock.Build) is made at the size it answers then and made again when the answer changes (PetDock Regrow, on a rescale).
function PetLayout.Pad()
    local mats = FS.ThemeMaterials
    if not (mats and type(mats.IsIron) == "function" and mats.IsIron() and type(mats.IronPad) == "function") then return PetLayout.PAD end
    local scale = FS.Layout and FS.Layout.Scale and FS.Layout.Scale()
    if type(scale) ~= "number" or scale ~= scale or scale <= 0 then scale = 1 end
    local pad = {}
    for side, plain in pairs(PetLayout.PAD) do
        pad[side] = mats.IronPad(_G.UIParent, plain * scale, PetLayout.IRON_PAD_PX[side]) / scale
    end
    return pad
end

-- How much bigger the panel is than today's 348 x 68 for those insets: (0, 0) outside the iron themes. The dock chrome and the
-- docked seat add it to the Layout entry's size, so every size the panel is drawn at agrees.
function PetLayout.Grow()
    local pad, base = PetLayout.Pad(), PetLayout.PAD
    return (pad.l + pad.r) - (base.l + base.r), (pad.t + pad.b) - (base.t + base.b)
end

-- setting key, default (today). `bars.pet.*` are the shared Style rows.
PetLayout.KEYS = {
    { id = "cast", key = "pet.cast", default = true },
    { id = "mana", key = "pet.mana", default = true },
    { id = "buttons", key = "pet.buttons", default = true },
    { id = "name", key = "bars.pet.name", default = true },
    { id = "level", key = "bars.pet.level", default = true },
    { id = "portrait", key = "pet.portrait", default = false },
    { id = "hpH", key = "bars.pet.hpH", default = 7 },
    { id = "mpH", key = "bars.pet.mpH", default = 7 },
    { id = "w", key = "bars.pet.w", default = 134 },
    { id = "rows", key = "pet.btnRows", default = 1 },
    { id = "btn", key = "pet.btnSize", default = 30 },
    { id = "side", key = "pet.btnSide", default = "bottom" },
    { id = "vert", key = "pet.vertical", default = false },
    { id = "chrome", key = "pet.chrome", default = "panel" },
    { id = "fade", key = "pet.fade", default = false },
    { id = "anchor", key = "pet.anchor", default = "free" },
}

-- The ranges of the new rows (the config page uses the same table).
PetLayout.RANGE = {
    btn = { 16, 34 }, hpH = { 2, 60 }, mpH = { 0, 40 }, w = { 60, 400 }, fadeAlpha = { 10, 90 },
}
PetLayout.ROWS = { 1, 2, 5 }
PetLayout.SIDES = { "bottom", "top", "left", "right" }

if Config and Config.RegisterDefault then
    -- bars.pet.* and pet.cast are registered by FrameStyle.lua; these are the new ones.
    for _, k in ipairs(PetLayout.KEYS) do
        if k.key:sub(1, 4) == "pet." and k.id ~= "cast" then Config.RegisterDefault(k.key, k.default) end
    end
    Config.RegisterDefault("pet.fadeAlpha", 30)
end

-------------------------------------------------------------------------------
-- Reading
-------------------------------------------------------------------------------

local function Num(value, today, lo, hi)
    if type(value) ~= "number" or value ~= value then value = today end
    return math.max(lo, math.min(hi, value))
end

local function Pick(value, allowed, today)
    for _, v in ipairs(allowed) do if v == value then return value end end
    return today
end

-- One switch's stored value: the bars.pet.* rows go through the Style reader (it honours Style.override, the row the
-- pointer is on in the config window), the rest through Config.
local function Get(k)
    local style = FS.FrameStyle
    local value
    if style and style.hover == k.key then return true end   -- the switch the pointer is on in the config window
    if k.key:sub(1, 9) == "bars.pet." and style and style.Get then
        value = style.Get("pet", k.key:sub(10))
    elseif Config then
        value = Config.Get(k.key)
    end
    if value == nil then return k.default end
    return value
end

-- The settings as one plain table of validated values (a damaged saved value reads as today's).
function PetLayout.Read()
    local c = {}
    for _, k in ipairs(PetLayout.KEYS) do c[k.id] = Get(k) end
    c.cast = c.cast ~= false
    c.mana = c.mana ~= false
    c.buttons = c.buttons ~= false
    c.name = c.name ~= false
    c.level = c.level ~= false
    c.portrait = c.portrait == true
    c.vert = c.vert == true
    c.fade = c.fade == true
    c.hpH = Num(c.hpH, 7, PetLayout.RANGE.hpH[1], PetLayout.RANGE.hpH[2])
    c.mpH = Num(c.mpH, 7, PetLayout.RANGE.mpH[1], PetLayout.RANGE.mpH[2])
    c.w = Num(c.w, 134, PetLayout.RANGE.w[1], PetLayout.RANGE.w[2])
    c.btn = Num(c.btn, 30, PetLayout.RANGE.btn[1], PetLayout.RANGE.btn[2])
    c.rows = Pick(c.rows, PetLayout.ROWS, 1)
    c.side = Pick(c.side, PetLayout.SIDES, "bottom")
    c.chrome = c.chrome == "none" and "none" or "panel"
    c.anchor = (c.anchor == "player" or c.anchor == "left") and c.anchor or "free"
    c.fadeAlpha = Num(Config and Config.Get("pet.fadeAlpha"), 30,
        PetLayout.RANGE.fadeAlpha[1], PetLayout.RANGE.fadeAlpha[2]) / 100
    c.castFree = (Config and Config.Get("pet.castFree")) == "gap" and "gap" or "wider"
    return c
end

-- True when the switches change the panel's SHAPE class: the buttons off or arranged, sized or seated differently, a
-- portrait, vertical bars, no frame, or seated by the player frame. Today's shape is docked on the Console and drawn by
-- the old numbers; anything else floats and is drawn by Compute. Pieces that only shrink the block (mana, name, level)
-- and the fade do not change the class.
function PetLayout.IsCustom(c)
    c = c or PetLayout.Read()
    return c.buttons == false or c.portrait == true or c.btn ~= 30 or c.rows ~= 1 or c.side ~= "bottom"
        or c.vert == true or c.chrome == "none" or c.anchor ~= "free"
end

-------------------------------------------------------------------------------
-- Geometry: the mockup's ilayout, ported
-------------------------------------------------------------------------------

-- c: a table from Read (or a preset's values over today's). `castOn` says the cast plate is drawn (the caller knows the
-- pet kind). Returns a table: W, H (the panel) and rectangles { x, y, w, h } in panel design px:
--   status   the name row, health and mana rails (horizontal bars; nil for vertical)
--   chip     the portrait chip (size = its side)
--   cast     the cast plate (always 198 x 26)
--   grid     the button grid (cols, rows, btn, gap added)
--   vbars    vertical bars: x, y, w, h and hdr, hpW, mpW, len
-- plus nameRowH (0 hides the row), inside (the name sits on the health bar), hp and mp (the rail heights as drawn), side
-- (the button side after the vertical rule), btnGap, cols and pad.
function PetLayout.Compute(c, castOn)
    local L = PetLayout
    local B = c.btn
    local G = B >= 24 and 4 or 3
    local rows = c.rows
    local cols = math.ceil(L.NUM_BUTTONS / rows)
    local buttons = c.buttons
    local gw = buttons and (cols * B + (cols - 1) * G) or 0
    local gh = buttons and (rows * B + (rows - 1) * G) or 0
    local P = c.chrome == "panel" and L.Pad() or { l = 0, t = 0, r = 0, b = 0 }
    local side = c.side
    local out = { pad = P, btnGap = G, cols = cols }
    local wantsName = c.name or c.level

    if c.vert then
        if side == "bottom" or side == "top" then side = "right" end
        out.side = side
        local hw = math.max(6, c.hpH)
        local mw = (c.mana and c.mpH > 0) and c.mpH or 0
        local len = math.max(buttons and gh or 0, L.VERT_MIN_LEN)
        local barsW = math.max(L.VERT_MIN_W, hw + (mw > 0 and (L.VERT_BAR_GAP + mw) or 0))
        local hdr = c.name and L.VERT_HDR or 0
        local bh = hdr + len + 2 + L.VERT_FOOT
        local bx = (buttons and side == "left") and (gw + L.GAP) or 0
        local cw = buttons and (gw + L.GAP + barsW) or barsW
        local ch = math.max(bh, buttons and (hdr + gh) or 0)
        out.vbars = { x = P.l + bx, y = P.t, w = barsW, h = bh, hdr = hdr, hpW = hw, mpW = mw, len = len }
        out.nameRowH = hdr
        out.inside = false
        out.hp, out.mp = hw, mw
        if buttons then
            out.grid = { x = P.l + ((side == "left") and 0 or (barsW + L.GAP)), y = P.t + hdr, w = gw, h = gh }
            out.grid.cols, out.grid.rows, out.grid.btn, out.grid.gap = cols, rows, B, G
        end
        out.W, out.H = cw + P.l + P.r, ch + P.t + P.b
        return out
    end

    out.side = side
    local sideH = buttons and (side == "left" or side == "right")
    local inside = wantsName and c.hpH >= L.INSIDE_AT
    local nameRowH = (wantsName and not inside) and L.NAME_ROW or 0
    local mpart = (c.mana and c.mpH > 0) and (c.mpH + L.PAIR_GAP) or 0
    local rest = nameRowH > 0 and (nameRowH + L.ROW_GAP) or 0
    local castPart = (castOn and sideH) and (L.CAST_H + L.ROW_GAP_TOP) or 0

    local barsW
    if castOn and not sideH then
        barsW = c.w
    elseif sideH or not buttons then
        barsW = castOn and math.max(L.CAST_W, c.w) or c.w
    else
        barsW = (c.castFree == "gap") and c.w or gw
    end

    local hpE = c.hpH
    if sideH then hpE = math.max(8, gh - rest - mpart - castPart) end
    local blockH = rest + hpE + mpart + castPart
    local chip = c.portrait and (hpE + mpart) or 0
    local chipW = chip > 0 and (chip + L.CHIP_GAP) or 0
    local bw = barsW - chipW
    out.nameRowH, out.inside, out.hp = nameRowH, inside, hpE
    out.mp = mpart > 0 and c.mpH or 0

    if sideH then
        local inH = math.max(blockH, gh)
        local oy = math.floor((inH - blockH) / 2)
        local gyo = math.floor((inH - gh) / 2)
        local bx = P.l + ((side == "left") and (gw + L.GAP) or 0)
        out.status = { x = bx + chipW, y = P.t + oy, w = bw, h = rest + hpE + mpart }
        if chip > 0 then out.chip = { x = bx, y = P.t + oy + rest, size = chip } end
        if castOn then out.cast = { x = bx, y = P.t + oy + blockH - L.CAST_H, w = L.CAST_W, h = L.CAST_H } end
        out.grid = { x = P.l + ((side == "left") and 0 or (barsW + L.GAP)), y = P.t + gyo, w = gw, h = gh }
        out.W, out.H = barsW + L.GAP + gw + P.l + P.r, inH + P.t + P.b
    else
        local rw = castOn and (barsW + L.GAP + L.CAST_W) or barsW
        local wc = math.max(rw, gw)
        local rowH = castOn and math.max(blockH, L.CAST_H) or blockH
        local gTop = buttons and side == "top"
        local rowY = gTop and (gh + L.ROW_GAP_TOP) or 0
        local gridY = gTop and 0 or (rowH + (buttons and L.ROW_GAP_TOP or 0))
        out.status = { x = P.l + chipW, y = P.t + rowY, w = bw, h = blockH }
        if chip > 0 then out.chip = { x = P.l, y = P.t + rowY + rest, size = chip } end
        if castOn then out.cast = { x = P.l + barsW + L.GAP, y = P.t + rowY, w = L.CAST_W, h = L.CAST_H } end
        if buttons then out.grid = { x = P.l, y = P.t + gridY, w = gw, h = gh } end
        out.W = wc + P.l + P.r
        out.H = rowH + (buttons and (L.ROW_GAP_TOP + gh) or 0) + P.t + P.b
    end
    if out.grid then out.grid.cols, out.grid.rows, out.grid.btn, out.grid.gap = cols, rows, B, G end
    return out
end

-------------------------------------------------------------------------------
-- Presets
-------------------------------------------------------------------------------

-- Each preset names every switch it sets; a switch it leaves out is today's value. The values are the mockup's PRESETS
-- (the harness parses them back out of it). Pill also seats itself under the player frame and Vertical on the left screen edge (anchor).
PetLayout.PRESETS = {
    { id = "minimal", text = "Minimal", set = {
        chrome = "none", cast = false, mana = true, buttons = false, name = true, level = false, portrait = false,
        hpH = 16, mpH = 3, w = 220, rows = 1, btn = 30, side = "bottom", vert = false, fade = true } },
    { id = "minikeys", text = "Mini + keys", set = {
        chrome = "none", cast = false, mana = true, buttons = true, name = true, level = false, portrait = false,
        hpH = 16, mpH = 3, w = 207, rows = 1, btn = 18, side = "bottom", vert = false, fade = true } },
    { id = "split", text = "Split", set = {
        chrome = "panel", cast = false, mana = true, buttons = true, name = true, level = true, portrait = false,
        hpH = 30, mpH = 5, w = 150, rows = 2, btn = 26, side = "left", vert = false, fade = false } },
    { id = "vertical", text = "Vertical", set = {
        chrome = "panel", cast = false, mana = true, buttons = true, name = true, level = false, portrait = false,
        hpH = 12, mpH = 4, w = 150, rows = 5, btn = 20, side = "right", vert = true, fade = false, anchor = "left" } },
    { id = "pill", text = "Pill", set = {
        chrome = "none", cast = false, mana = true, buttons = false, name = true, level = false, portrait = true,
        hpH = 14, mpH = 2, w = 112, rows = 1, btn = 30, side = "bottom", vert = false, fade = true, anchor = "player" } },
    { id = "keys", text = "Keys only", set = {
        chrome = "none", cast = false, mana = false, buttons = true, name = false, level = false, portrait = false,
        hpH = 3, mpH = 3, w = 200, rows = 1, btn = 28, side = "bottom", vert = false, fade = true } },
    { id = "today", text = "Today", set = {} },
}
local PRESET_BY_ID = {}
for _, p in ipairs(PetLayout.PRESETS) do PRESET_BY_ID[p.id] = p end

function PetLayout.Preset(id) return PRESET_BY_ID[id] end

-- The value a preset gives a switch (today's when it names none).
local function PresetValue(preset, k)
    local v = preset.set[k.id]
    if v == nil then return k.default end
    return v
end

-- A preset as a full settings table (today's values under what it sets), the shape Read returns, for Compute.
function PetLayout.PresetValues(id)
    local preset = PRESET_BY_ID[id]
    if not preset then return nil end
    local c = {}
    for _, k in ipairs(PetLayout.KEYS) do c[k.id] = PresetValue(preset, k) end
    c.fadeAlpha, c.castFree = 0.3, "wider"
    return c
end

-- Loads a preset: every layout switch is written (a value equal to its default is stored as nothing, so Today clears
-- them all). The fade strength and the cast bar's own rows are left alone. False for an unknown id or a read-only session.
function PetLayout.Apply(id)
    local preset = PRESET_BY_ID[id]
    if not (preset and Config) then return false end
    local all = true
    for _, k in ipairs(PetLayout.KEYS) do
        if Config.Set(k.key, PresetValue(preset, k)) == false then all = false end
    end
    return all
end

-- The id of the preset the switches match exactly, or nil (a layout you bent).
function PetLayout.Match()
    local c = PetLayout.Read()
    for _, preset in ipairs(PetLayout.PRESETS) do
        local same = true
        for _, k in ipairs(PetLayout.KEYS) do
            if c[k.id] ~= PresetValue(preset, k) then same = false break end
        end
        if same then return preset.id end
    end
    return nil
end

-- Every key this file owns, for a change subscription.
function PetLayout.OwnKeys()
    local list = { "pet.fadeAlpha" }
    for _, k in ipairs(PetLayout.KEYS) do list[#list + 1] = k.key end
    return list
end
