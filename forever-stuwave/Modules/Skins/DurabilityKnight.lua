-- Forever STUwave: the durability figure
-- Replaces Blizzard's armor doll (DurabilityFrame) with one of five looks the player picks (mockups/durability-2026-12-04.html):
--   doll    A, the hologram doll: a thin line figure, a damaged piece fills solid, a broken one goes hollow pink
--   eq      B, the equalizer: nine LED columns, one per piece, ten cells lit to its percent, the worst piece named under them
--   card    C, the diagnostic card: a small stuwave://armor window naming the damaged pieces, worst first, with a bar each
--   shield  D, the shield tank: one crest that drains to the worst piece's percent, cracked when low
--   ring    E, the segment ring: nine arcs around the worst percent, clockwise from the head
-- Nine pieces (head, shoulders, chest, hands, waist, legs, feet, main hand, off hand), each the worst of its gear slots. A piece
-- under half is amber, under a fifth pink, broken (0) pink and blinking. The figure shows while any piece is under half and hides
-- when none is, which is when the stock doll hides too.
--
-- Data: FS.DataBarDurability (DataBar.lua), the very slot walk and the very 50 and 20 percent steps of the DUR readout, so the
-- two never disagree. Its numbers are plain by contract and checked again here before anything is compared. The wrists join the
-- hands, the cloak joins the chest (the stock doll has no back slot) and the ranged slot joins the off hand.
-- Events: UPDATE_INVENTORY_DURABILITY, PLAYER_EQUIPMENT_CHANGED, PLAYER_ENTERING_WORLD. A paint runs only when the state changed.
--
-- The stock doll is HELD, not hidden: DurabilityFrame is an Edit Mode managed frame, so it keeps its place in the right hand
-- column and only its alpha is pinned to 0 (a post hook on SetAlpha writes 0 again, never a Hide, a move or a script) and its mouse
-- is turned off so it cannot tooltip while invisible. Unlike FS.HeldArt this is undone: the master switch off gives the stock
-- alpha and mouse back. With the Window skins switch off nothing here is built or hooked and the stock doll stays as it is.
--
-- All art is solid textures on whole physical pixels (Kit.Rect; one mock pixel is one screen pixel), never a baked image, so it
-- wears the HUD palette (HudAlerts.lua, HA.C) and a picked theme recolours it. The seat is the figure's TOP RIGHT corner (Layout
-- entry "durability"), so a wider look grows left, away from the minimap. A look is built the first time it is shown.

local _, FS = ...

local Theme, PanelSkins, Kit, HA = FS.Theme, FS.PanelSkins, FS.ControlKit, FS.HudAlerts
local Dur = FS.DataBarDurability
if not (Theme and PanelSkins and Kit and HA and HA.C and Dur and Dur.Pieces and PanelSkins.RequireExport(
    Theme.AddCut2Texture and Kit.Plate and Kit.Rect and Kit.Animate and Kit.Label,
    "DurabilityKnight.lua disabled: FS.Theme, FS.ControlKit or FS.HudAlerts missing")) then return end

local DK = {}
FS.DurabilityKnight = DK

local C = HA.C
local Plain = Kit.Plain

local ORDER = { "head", "shoulders", "chest", "hands", "waist", "legs", "feet", "mh", "oh" }
local SHORT = { head = "HD", shoulders = "SH", chest = "CH", hands = "HN", waist = "WS", legs = "LG", feet = "FT", mh = "MH", oh = "OH" }
local NAME = { head = "head", shoulders = "shoulders", chest = "chest", hands = "hands", waist = "waist", legs = "legs",
    feet = "feet", mh = "main hand", oh = "off hand" }

-- Gear slot to piece: wrists join the hands, the cloak joins the chest, the ranged slot joins the off hand.
local SLOT_PIECE = {
    [1] = "head", [3] = "shoulders", [5] = "chest", [15] = "chest", [6] = "waist", [7] = "legs", [8] = "feet",
    [9] = "hands", [10] = "hands", [16] = "mh", [17] = "oh", [18] = "oh",
}

-- What a slot that shares a piece is called when it is the one that is worn: words and the ring's two letters.
local SLOT_NAME = { [9] = "wrists", [15] = "back", [18] = "ranged" }
local SLOT_SHORT = { [9] = "WR", [15] = "BK", [18] = "RG" }
-- The order the tooltip lists the slots in: the columns' order.
local SLOT_ORDER = { 1, 3, 5, 15, 9, 10, 6, 7, 8, 16, 17, 18 }

DK.ORDER, DK.SHORT, DK.NAME, DK.SLOT_PIECE = ORDER, SHORT, NAME, SLOT_PIECE

-------------------------------------------------------------------------------
-- Settings
-------------------------------------------------------------------------------

DK.STYLES = { "doll", "eq", "card", "shield", "ring" }
DK.STYLE_TEXT = { doll = "Doll", eq = "Equalizer", card = "Card", shield = "Shield", ring = "Ring" }
DK.DEFAULT_STYLE = "eq"

-- Each part has an off switch (ConfigPageSkins.lua lists them on the Alerts tab).
DK.SETTINGS = {
    master = {
        key = "hud.durability", label = "Gear durability",
        tip = "Replaces Blizzard's armor figure. Shows when a piece of your gear is under half: amber under half, pink under a fifth, blinking when broken. Off brings Blizzard's figure back.",
    },
    style = {
        key = "hud.durability.style", label = "Look",
        tip = "Doll: a line figure whose damaged pieces fill in. Equalizer: a column per piece, lit to its percent, with the worst piece named. Point at any look to see every piece. Card: the damaged pieces by name. Shield: one crest that drains to the worst piece. Ring: a ring of nine pieces around the worst percent.",
    },
    flash = {
        key = "hud.durability.flash", label = "Blink and glow",
        tip = "Pieces under a fifth blink, and when a piece is broken the edge glows.",
    },
    percent = {
        key = "hud.durability.percent", label = "Percent",
        tip = "The worst piece's durability as a number.",
    },
}
local SETTINGS = DK.SETTINGS
if FS.Config and FS.Config.RegisterDefault then
    FS.Config.RegisterDefault(SETTINGS.master.key, true)
    FS.Config.RegisterDefault(SETTINGS.flash.key, true)
    FS.Config.RegisterDefault(SETTINGS.percent.key, true)
    FS.Config.RegisterDefault(SETTINGS.style.key, DK.DEFAULT_STYLE)
end

local function Get(setting)
    local cfg = FS.Config
    if not (cfg and cfg.Get) then return nil end
    local ok, v = pcall(cfg.Get, setting.key)
    if ok then return v end
end

local function On(setting)
    local v = Get(setting)
    if v == nil then return true end
    return v and true or false
end

function DK.Style()
    local v = Get(SETTINGS.style)
    if type(v) == "string" and DK.STYLE_TEXT[v] then return v end
    return DK.DEFAULT_STYLE
end

-------------------------------------------------------------------------------
-- State
-------------------------------------------------------------------------------

local TIERS = { [0] = "ok", "worn", "low", "broken" }
local RANK = { ok = 0, worn = 1, low = 2, broken = 3 }

local function TierOf(pct, cur)
    if cur <= 0 then return 3 end
    if pct < Dur.LOW then return 2 end
    if pct < Dur.WARN then return 1 end
    return 0
end

-- The figure as the gear says it: `pieces` a tier name per piece, `pcts` the lowest percent per piece (nil for a piece with
-- nothing readable), `from` the gear slot that percent came from, `slots` the percent and tier per gear slot, `tier` the worst tier, `pct` the lowest percent, `worst` the piece that has it, and `show` whether anything
-- is under half. A slot the shared reader hands over with a secret or missing number is skipped, never compared.
function DK.State()
    local st = { show = false, tier = "ok", pct = nil, worst = nil, pieces = {}, pcts = {}, from = {}, slots = {} }
    for _, piece in ipairs(ORDER) do st.pieces[piece] = "ok" end
    local worst = 0
    local ok, list = pcall(Dur.Pieces)
    if not ok or type(list) ~= "table" then return st end
    for _, p in ipairs(list) do
        local piece = type(p) == "table" and type(p.slot) == "number" and SLOT_PIECE[p.slot]
        local cur, pct = piece and Plain(p.cur), piece and Plain(p.pct)
        if piece and type(cur) == "number" and type(pct) == "number" then
            local t = TierOf(pct, cur)
            if cur <= 0 then pct = 0 end
            if t > RANK[st.pieces[piece]] then st.pieces[piece] = TIERS[t] end
            if t > worst then worst = t end
            if st.pcts[piece] == nil or pct < st.pcts[piece] then st.pcts[piece], st.from[piece] = pct, p.slot end
            st.slots[p.slot] = { pct = pct, tier = TIERS[t] }
            if st.pct == nil or pct < st.pct then st.pct, st.worst = pct, piece end
        end
    end
    st.tier, st.show = TIERS[worst], worst > 0
    return st
end

-- A piece as words and as the ring's two letters: the slot that is worn, so a wand is never called an off hand.
local function NameOf(st, piece) return SLOT_NAME[st.from[piece]] or NAME[piece] end
local function ShortOf(st, piece) return SLOT_SHORT[st.from[piece]] or SHORT[piece] end

-- What the layout editor shows over sound gear: the mockup's worn state.
local SAMPLE = { head = 80, shoulders = 71, chest = 42, hands = 88, waist = 64, legs = 47, feet = 69, mh = 58, oh = 93 }
local function SampleState()
    local st = { show = true, tier = "worn", pct = 42, worst = "chest", pieces = {}, pcts = {}, from = {}, slots = {} }
    for _, piece in ipairs(ORDER) do
        st.pcts[piece] = SAMPLE[piece]
        st.pieces[piece] = SAMPLE[piece] < 50 and "worn" or "ok"
    end
    return st
end

local S = { held = false, preview = false, looks = {}, blinkers = {} }
DK.state = S

local logged = {}
local function Step(name, fn, ...)
    local ok, err = pcall(fn, ...)
    if not ok and not logged[name] then
        logged[name] = true
        FS.LogDegradeOnce("durabilityknight:" .. name, ("|cffff4488Forever STUwave|r: durability figure step '%s' failed: %s"):format(name, tostring(err)))
    end
    return ok
end

-------------------------------------------------------------------------------
-- The stock doll, held
-------------------------------------------------------------------------------

local function StockFrame()
    local f = _G.DurabilityFrame
    if type(f) == "table" and type(f.SetAlpha) == "function" then return f end
end

-- Runs after every SetAlpha of the stock doll. While held it writes 0 again (the guard stops its own write from coming back
-- here) and remembers the alpha Blizzard asked for, so letting go gives that one back.
local function KeepZero(self, alpha)
    if S.zeroing or not S.held then return end
    if type(alpha) == "number" and not (FS.IsSecret and FS.IsSecret(alpha)) then S.stockAlpha = alpha end
    S.zeroing = true
    pcall(self.SetAlpha, self, 0)
    S.zeroing = nil
end

local function Hold(on)
    local f = StockFrame()
    if not f then return end
    if on then
        if S.held then return end
        local alpha = Plain(Kit.Try(f.GetAlpha, f))
        S.stockAlpha = type(alpha) == "number" and alpha or 1
        S.held = true
        if not S.hooked and type(hooksecurefunc) == "function" then
            S.hooked = pcall(hooksecurefunc, f, "SetAlpha", KeepZero)
        end
        S.zeroing = true
        pcall(f.SetAlpha, f, 0)
        S.zeroing = nil
        if Kit.Try(f.IsMouseEnabled, f) == true then
            S.stockMouse = true
            pcall(f.EnableMouse, f, false)
        end
    elseif S.held then
        S.held = false
        pcall(f.SetAlpha, f, S.stockAlpha or 1)
        if S.stockMouse then pcall(f.EnableMouse, f, true) end
        S.stockMouse = nil
    end
end

function DK.Held() return S.held == true end

-------------------------------------------------------------------------------
-- Shared drawing
-------------------------------------------------------------------------------

-- The colour a tier draws in: cyan sound, amber under half, pink under a fifth and broken.
local function TierColor(tier)
    if tier == "worn" then return C.amber end
    if tier == "low" or tier == "broken" then return C.pink end
    return C.cyan
end
DK.TierColor = TierColor

local function Paint(t, c, a) t:SetColorTexture(c[1], c[2], c[3], a or 1) end

-- A piece blinks while it is under a fifth or broken (the mockup's: full for half a second, a quarter for the other half).
local function Blinks(tier) return tier == "low" or tier == "broken" end
local function Blink(region) S.blinkers[#S.blinkers + 1] = region end

local function Pct(n) return ("%d%%"):format(math.floor(n)) end

-- A chamfered plate on `frame` (cuts top left and bottom right), with a glow behind it for the broken state.
local function NewPlate(look, frame, cut, w, h)
    look.plate = Kit.Plate(frame, cut, w, h)
    if Theme.SLICE_CUT2_GLOW_TEXTURE then
        look.glow = Theme.AddCut2Texture(frame, Theme.SLICE_CUT2_GLOW_TEXTURE, C.pink, "BACKGROUND", -8, -(Theme.SLICE_CUT2_GLOW_PAD or 0))
        look.glow:SetVertexColor(C.pink[1], C.pink[2], C.pink[3], 0)
    end
end

-- The percent chip: a small cut plate with the number centred in it, `cx` its centre and `y` its top.
local CHIP_H, CHIP_PX = 13, 10
local function NewChip(look, frame, cx, y)
    local chip = CreateFrame("Frame", nil, frame)
    look.chip, look.chipCx, look.chipY = chip, cx, y
    look.chipPlate = Kit.Plate(chip, 2, 30, CHIP_H)
    look.chipText = Kit.Label(chip, "", CHIP_PX, C.cyan, "OVERLAY")
    Kit.Place(look.chipText, chip, 0, 0, nil, nil, "CENTER", "CENTER")
    if look.chipText.SetJustifyH then look.chipText:SetJustifyH("CENTER") end
end

local function PaintChip(look, frame, text, color, blink)
    if not text then look.chip:Hide() return end
    local w = #text * 6 + 8
    look.chipText:SetText(text)
    Kit.Recolor(look.chipText, color)
    Kit.Place(look.chip, frame, look.chipCx - math.floor(w / 2), look.chipY, w, CHIP_H)
    Kit.PaintPlate(look.chipPlate, C.ink, 1, color, 1, 1)
    look.chip:Show()
    if blink then Blink(look.chip) end
end

-- Merges a set of cells (key "x,y" -> class) into rectangles: from the first free cell, right while the class runs, then down
-- while the whole run below is the same class. Returns { x, y, w, h, class } in cells.
local function MergeCells(cls, W, H)
    local out, taken = {}, {}
    for y = 0, H - 1 do
        for x = 0, W - 1 do
            local k = cls[y * W + x]
            if k and not taken[y * W + x] then
                local w = 1
                while x + w < W and cls[y * W + x + w] == k and not taken[y * W + x + w] do w = w + 1 end
                local h = 1
                while y + h < H do
                    local whole = true
                    for c = x, x + w - 1 do
                        if cls[(y + h) * W + c] ~= k or taken[(y + h) * W + c] then whole = false break end
                    end
                    if not whole then break end
                    h = h + 1
                end
                for r = y, y + h - 1 do for c = x, x + w - 1 do taken[r * W + c] = true end end
                out[#out + 1] = { x = x, y = y, w = w, h = h, class = k }
            end
        end
    end
    return out
end
DK.MergeCells = MergeCells

-------------------------------------------------------------------------------
-- A. The hologram doll
-------------------------------------------------------------------------------

local DOLL_W, DOLL_H = 50, 74
local DOLL_PARTS = {
    head = { { 21, 4, 8, 8 } }, shoulders = { { 10, 14, 9, 5 }, { 31, 14, 9, 5 } }, chest = { { 19, 14, 12, 18 } },
    hands = { { 11, 20, 5, 14 }, { 34, 20, 5, 14 } }, waist = { { 19, 33, 12, 3 } }, legs = { { 19, 37, 5, 16 }, { 26, 37, 5, 16 } },
    feet = { { 17, 54, 7, 3 }, { 26, 54, 7, 3 } }, mh = { { 5, 10, 2, 26 }, { 3, 30, 6, 2 } }, oh = { { 41, 22, 7, 10 } },
}
DK.DOLL_PARTS = DOLL_PARTS

local Doll = { w = DOLL_W, h = DOLL_H }
function Doll.Build(look, f)
    NewPlate(look, f, 5, DOLL_W, DOLL_H)
    for y = 2, DOLL_H - 3, 3 do Kit.Rect(f, 1, y, DOLL_W - 2, 1, C.cyan, 0.045, "BACKGROUND", 2) end
    look.parts = {}
    for _, piece in ipairs(ORDER) do
        local list = {}
        look.parts[piece] = list
        for _, r in ipairs(DOLL_PARTS[piece]) do
            local x, y, w, h = r[1], r[2], r[3], r[4]
            list[#list + 1] = {
                fill = Kit.Rect(f, x, y, w, h, C.cyan, 0.08, "ARTWORK", 0),
                edges = { Kit.Rect(f, x, y, w, 1, C.cyan, 1, "ARTWORK", 1), Kit.Rect(f, x, y + h - 1, w, 1, C.cyan, 1, "ARTWORK", 1),
                    Kit.Rect(f, x, y + 1, 1, h - 2, C.cyan, 1, "ARTWORK", 1), Kit.Rect(f, x + w - 1, y + 1, 1, h - 2, C.cyan, 1, "ARTWORK", 1) },
            }
        end
    end
    NewChip(look, f, 25, 59)
end
function Doll.Paint(look, f, st, percent)
    for _, piece in ipairs(ORDER) do
        local tier = st.pieces[piece]
        local c = TierColor(tier)
        for _, part in ipairs(look.parts[piece]) do
            if tier == "ok" then
                Paint(part.fill, C.cyan, 0.08)
                for _, e in ipairs(part.edges) do Paint(e, C.cyan, 0.8) e:Show() end
            elseif tier == "broken" then
                Paint(part.fill, C.ink, 1)
                for _, e in ipairs(part.edges) do Paint(e, c, 1) e:Show() Blink(e) end
            else
                Paint(part.fill, c, 1)
                for _, e in ipairs(part.edges) do e:Hide() end
                if Blinks(tier) then Blink(part.fill) end
            end
        end
    end
    PaintChip(look, f, percent and st.pct and Pct(st.pct), TierColor(st.tier), Blinks(st.tier))
end

-------------------------------------------------------------------------------
-- B. The equalizer
-------------------------------------------------------------------------------

local EQ = { cw = 6, gap = 2, cells = 10, ch = 3, cg = 1, top = 18 }
EQ.w = 9 * (EQ.cw + EQ.gap) - EQ.gap + 12
EQ.h = EQ.top + EQ.cells * (EQ.ch + EQ.cg) + 20
DK.EQ = EQ

function EQ.Build(look, f)
    NewPlate(look, f, 4, EQ.w, EQ.h)
    look.title = Kit.Label(f, "ARMOR", 9, C.dis, "OVERLAY")
    Kit.Place(look.title, f, 6, 4)
    look.pct = Kit.Label(f, "", 12, C.cyan, "OVERLAY")
    Kit.Place(look.pct, f, -6, 2, nil, nil, "TOPRIGHT", "TOPRIGHT")
    if look.pct.SetJustifyH then look.pct:SetJustifyH("RIGHT") end
    look.cols, look.ticks = {}, {}
    for i, piece in ipairs(ORDER) do
        local x = 6 + (i - 1) * (EQ.cw + EQ.gap)
        local col = {}
        for j = 1, EQ.cells do
            local y = EQ.top + (EQ.cells - j) * (EQ.ch + EQ.cg)
            col[j] = Kit.Rect(f, x, y, EQ.cw, EQ.ch, C.cell, 1, "ARTWORK", 0)
        end
        look.cols[piece] = col
        local base = EQ.top + EQ.cells * (EQ.ch + EQ.cg)
        look.ticks[piece] = Kit.Rect(f, x, base + 1, EQ.cw, 1, C.dim, 1, "ARTWORK", 0)
    end
    -- the worst piece by name, across the foot of the plate
    look.name = Kit.Label(f, "", 12, C.amber, "OVERLAY")
    Kit.Place(look.name, f, EQ.w / 2, EQ.top + EQ.cells * (EQ.ch + EQ.cg) + 4, nil, nil, "TOP", "TOPLEFT")
    if look.name.SetJustifyH then look.name:SetJustifyH("CENTER") end
end
function EQ.Paint(look, f, st, percent)
    for _, piece in ipairs(ORDER) do
        local tier, p = st.pieces[piece], st.pcts[piece]
        local c = TierColor(tier)
        local lit = p and math.ceil(p / 10 - 1e-9) or 0
        for j, cell in ipairs(look.cols[piece]) do
            if j <= lit then Paint(cell, c, 1) else Paint(cell, C.cell, 1) end
            if Blinks(tier) then Blink(cell) end
        end
        if tier == "broken" then Paint(look.cols[piece][1], C.pink, 1) end
        local isWorst = piece == st.worst and tier ~= "ok"
        Paint(look.ticks[piece], isWorst and c or C.dim, 1)
    end
    look.name:SetText(st.worst and NameOf(st, st.worst):upper() or "")
    Kit.Recolor(look.name, TierColor(st.tier))
    if Blinks(st.tier) then Blink(look.name) end
    if percent and st.pct then
        look.pct:SetText(Pct(st.pct))
        Kit.Recolor(look.pct, TierColor(st.tier))
        look.pct:Show()
        if Blinks(st.tier) then Blink(look.pct) end
    else
        look.pct:Hide()
    end
end

-------------------------------------------------------------------------------
-- C. The diagnostic card
-------------------------------------------------------------------------------

local CARD = { w = 138, rh = 15, rows = 4, barX = 70, barW = 34 }
DK.CARD = CARD

-- The card's rows: the pieces under half, worst first, at most four.
function DK.CardRows(st)
    local list = {}
    for _, piece in ipairs(ORDER) do
        if st.pieces[piece] ~= "ok" and st.pcts[piece] then list[#list + 1] = piece end
    end
    table.sort(list, function(a, b)
        if st.pcts[a] ~= st.pcts[b] then return st.pcts[a] < st.pcts[b] end
        return a < b
    end)
    while #list > CARD.rows do list[#list] = nil end
    return list
end

function CARD.Size(st)
    local n = math.max(#DK.CardRows(st), 1)
    return CARD.w, 22 + n * CARD.rh + (st.tier == "broken" and 18 or 6)
end
function CARD.Build(look, f)
    NewPlate(look, f, 5, CARD.w, 60)
    look.band = Kit.Rect(f, 1, 1, CARD.w - 2, 15, C.sel, 1, "BORDER", 2)
    look.title = Kit.Label(f, "stuwave://armor", 10, C.violet, "OVERLAY")
    Kit.Place(look.title, f, 7, 3)
    look.rows = {}
    for i = 1, CARD.rows do
        local y = 20 + (i - 1) * CARD.rh
        local row = {}
        row.name = Kit.Label(f, "", 10, C.amber, "OVERLAY")
        Kit.Place(row.name, f, 7, y + 2)
        row.bg = Kit.Rect(f, CARD.barX, y + 4, CARD.barW, 5, C.cell, 1, "ARTWORK", 0)
        row.bar = Kit.Rect(f, CARD.barX, y + 4, CARD.barW, 5, C.amber, 1, "ARTWORK", 1)
        row.pct = Kit.Label(f, "", 10, C.amber, "OVERLAY")
        Kit.Place(row.pct, f, -7, y + 2, nil, nil, "TOPRIGHT", "TOPRIGHT")
        if row.pct.SetJustifyH then row.pct:SetJustifyH("RIGHT") end
        row.y = y
        look.rows[i] = row
    end
    NewChip(look, f, CARD.w / 2, 0)
end
function CARD.Paint(look, f, st, percent)
    local list = DK.CardRows(st)
    for i, row in ipairs(look.rows) do
        local piece = list[i]
        local shown = piece ~= nil
        row.name:SetShown(shown)
        row.bg:SetShown(shown)
        row.pct:SetShown(shown and percent)
        if shown then
            local tier, p = st.pieces[piece], st.pcts[piece]
            local c = TierColor(tier)
            row.name:SetText(NameOf(st, piece))
            Kit.Recolor(row.name, c)
            row.pct:SetText(Pct(p))
            Kit.Recolor(row.pct, c)
            local w = math.floor(CARD.barW * p / 100 + 0.5)
            if w > 0 then
                Paint(row.bar, c, 1)
                Kit.Place(row.bar, f, CARD.barX, row.y + 4, w, 5)
                row.bar:Show()
            else
                row.bar:Hide()
            end
            if Blinks(tier) then Blink(row.name) Blink(row.pct) Blink(row.bar) end
        else
            row.bar:Hide()
        end
    end
    local _, h = CARD.Size(st)
    look.chipY = h - 17
    PaintChip(look, f, st.tier == "broken" and "REPAIR" or nil, C.pink, true)
end

-------------------------------------------------------------------------------
-- D. The shield tank
-------------------------------------------------------------------------------

local SHIELD = { w = 44, h = 66, top = 2, bottom = 50, left = 4, right = 40, cutAt = 40 }
DK.SHIELD = SHIELD

-- The crest's outer span on row y (whole pixels): straight sides down to cutAt, then a 45 degree cut each side to the flat tip.
function SHIELD.Span(y)
    local inset = math.max(0, y - SHIELD.cutAt)
    return SHIELD.left + inset, SHIELD.right - inset
end
-- The fill bands, bottom up: 2 px tall, a pixel apart, each inside the 2 px edge.
SHIELD.BANDS = {}
for y = SHIELD.bottom - 4, SHIELD.top + 2, -3 do
    local l, r = SHIELD.Span(y + 1)
    SHIELD.BANDS[#SHIELD.BANDS + 1] = { y = y, x = l + 2, w = r - l - 4 }
end
-- The crack: 2 px ink steps down the middle.
SHIELD.CRACK = { { 22, 4 }, { 21, 7 }, { 20, 10 }, { 19, 13 }, { 21, 16 }, { 23, 19 }, { 24, 22 }, { 22, 25 }, { 20, 28 }, { 18, 31 },
    { 20, 34 }, { 22, 37 }, { 24, 40 }, { 22, 43 }, { 21, 46 } }

function SHIELD.Build(look, f)
    local face, edge = {}, {}
    for y = SHIELD.top, SHIELD.bottom - 1 do
        local l, r = SHIELD.Span(y)
        face[#face + 1] = Kit.Rect(f, l, y, r - l, 1, C.ink, 1, "BACKGROUND", 0)
        if y < SHIELD.top + 2 then
            edge[#edge + 1] = Kit.Rect(f, l, y, r - l, 1, C.violet, 1, "BORDER", 0)
        elseif y >= SHIELD.bottom - 2 then
            edge[#edge + 1] = Kit.Rect(f, l, y, r - l, 1, C.violet, 1, "BORDER", 0)
        else
            edge[#edge + 1] = Kit.Rect(f, l, y, 2, 1, C.violet, 1, "BORDER", 0)
            edge[#edge + 1] = Kit.Rect(f, r - 2, y, 2, 1, C.violet, 1, "BORDER", 0)
        end
    end
    look.face, look.edge = face, edge
    look.bands = {}
    for i, b in ipairs(SHIELD.BANDS) do look.bands[i] = Kit.Rect(f, b.x, b.y, b.w, 2, C.cell, 1, "ARTWORK", 0) end
    look.crack = {}
    for i, p in ipairs(SHIELD.CRACK) do look.crack[i] = Kit.Rect(f, p[1], p[2], 2, 3, C.ink, 1, "ARTWORK", 2) end
    look.glint = Kit.Rect(f, 21, 6, 2, 6, C.text, 0.25, "ARTWORK", 3)
    NewChip(look, f, SHIELD.w / 2, 53)
end
-- How many bands a percent fills: the share of the bands, rounded up so any wear left shows one.
function SHIELD.Lit(p)
    local n = #SHIELD.BANDS
    if not p or p <= 0 then return 0 end
    return math.min(n, math.ceil(n * p / 100 - 1e-9))
end
function SHIELD.Paint(look, f, st, percent)
    local tier = st.tier
    local c = TierColor(tier)
    local lit = SHIELD.Lit(st.pct)
    for i, band in ipairs(look.bands) do
        if i <= lit then Paint(band, c, 0.9) else Paint(band, C.cell, 1) end
    end
    local edgeColor = tier == "ok" and C.violet or c
    for _, e in ipairs(look.edge) do
        Paint(e, edgeColor, 1)
        if Blinks(tier) then Blink(e) end
    end
    local cracked = tier == "low" or tier == "broken"
    for _, t in ipairs(look.crack) do t:SetShown(cracked) Paint(t, C.ink, 1) end
    PaintChip(look, f, percent and st.pct and Pct(st.pct), c, Blinks(tier))
end

-------------------------------------------------------------------------------
-- E. The segment ring
-------------------------------------------------------------------------------

local RING = { w = 60, h = 74, cx = 30, cy = 30, r1 = 27, r0 = 21, gap = 5 }
DK.RING = RING

-- Every pixel of the ring sorted into its piece, and into "edge" (a pixel with a side outside its own piece) or "body", then
-- merged into rectangles. Piece i covers 40 degrees clockwise from 40 * (i - 1) off the top, less half the gap at each end.
do
    local W, H = RING.w, RING.cx * 2
    local cls = {}
    local seg = {}
    local n = #ORDER
    local span = 360 / n
    for y = 0, H - 1 do
        for x = 0, W - 1 do
            local dx, dy = x + 0.5 - RING.cx, y + 0.5 - RING.cy
            local d = math.sqrt(dx * dx + dy * dy)
            if d >= RING.r0 and d < RING.r1 then
                local a = math.deg((math.atan2 or math.atan)(dx, -dy))
                if a < 0 then a = a + 360 end
                local i = math.floor(a / span)
                local off = a - i * span
                if off >= RING.gap / 2 and off <= span - RING.gap / 2 then seg[y * W + x] = i + 1 end
            end
        end
    end
    for k, i in pairs(seg) do
        local x, y = k % W, math.floor(k / W)
        local edge = seg[k - 1] ~= i or seg[k + 1] ~= i or seg[k - W] ~= i or seg[k + W] ~= i
        if x == 0 or x == W - 1 then edge = true end
        cls[k] = i * 2 + (edge and 1 or 0)
    end
    RING.SEG, RING.RECTS = seg, MergeCells(cls, W, H)
    for _, r in ipairs(RING.RECTS) do
        r.piece = ORDER[math.floor(r.class / 2)]
        r.edge = r.class % 2 == 1
    end
    -- the ink disc behind it, one rect per row
    RING.DISC = {}
    for y = 0, H - 1 do
        local dy = y + 0.5 - RING.cy
        local rr = RING.r1 + 2
        if math.abs(dy) < rr then
            local half = math.floor(math.sqrt(rr * rr - dy * dy) + 0.5)
            RING.DISC[#RING.DISC + 1] = { x = RING.cx - half, y = y, w = half * 2 }
        end
    end
end

function RING.Build(look, f)
    for _, d in ipairs(RING.DISC) do Kit.Rect(f, d.x, d.y, d.w, 1, C.ink, 1, "BACKGROUND", 0) end
    look.segs = {}
    for _, piece in ipairs(ORDER) do look.segs[piece] = {} end
    for _, r in ipairs(RING.RECTS) do
        local list = look.segs[r.piece]
        list[#list + 1] = { tex = Kit.Rect(f, r.x, r.y, r.w, r.h, C.cell, 1, "ARTWORK", 0), edge = r.edge }
    end
    look.pct = Kit.Label(f, "", 11, C.cyan, "OVERLAY")
    Kit.Place(look.pct, f, RING.cx, RING.cy, nil, nil, "CENTER", "TOPLEFT")
    if look.pct.SetJustifyH then look.pct:SetJustifyH("CENTER") end
    NewChip(look, f, RING.cx, 61)
end
function RING.Paint(look, f, st, percent)
    for _, piece in ipairs(ORDER) do
        local tier = st.pieces[piece]
        local c = TierColor(tier)
        for _, s in ipairs(look.segs[piece]) do
            if tier == "ok" then Paint(s.tex, C.cell, 1)
            elseif tier == "broken" then Paint(s.tex, s.edge and C.pink or C.ink, 1)
            else Paint(s.tex, c, 1) end
            if Blinks(tier) then Blink(s.tex) end
        end
    end
    local c = TierColor(st.tier)
    if percent and st.pct then
        look.pct:SetText(Pct(st.pct))
        Kit.Recolor(look.pct, c)
        look.pct:Show()
        if Blinks(st.tier) then Blink(look.pct) end
    else
        look.pct:Hide()
    end
    PaintChip(look, f, st.worst and ShortOf(st, st.worst), st.worst and c or C.dis, false)
end

local LOOKS = { doll = Doll, eq = EQ, card = CARD, shield = SHIELD, ring = RING }
DK.LOOKS = LOOKS

-- A look's size for a state: the card grows with its rows, the others are fixed.
function DK.SizeOf(style, st)
    local L = LOOKS[style]
    if L.Size then return L.Size(st) end
    return L.w, L.h
end

-------------------------------------------------------------------------------
-- Show, blink, glow
-------------------------------------------------------------------------------

local function ShowTip(self)
    local st = S.last
    if not (st and st.show) or S.preview then return end
    local tip = _G.GameTooltip
    local title, line = _G.REPAIR_ARMOR_TOOLTIP_TITLE, st.tier == "broken" and _G.REPAIR_ARMOR_TOOLTIP_BROKEN or _G.REPAIR_ARMOR_TOOLTIP_BREAKING
    if not (tip and type(title) == "string" and type(line) == "string") then return end
    tip:SetOwner(self, "ANCHOR_LEFT")
    tip:SetText(title, 1, 1, 1)
    tip:AddLine(line, 1, 0.82, 0, true)
    -- every slot you wear, in the order of the columns
    for _, slot in ipairs(SLOT_ORDER) do
        local worn = st.slots[slot]
        if worn then
            local c = TierColor(worn.tier)
            local name = SLOT_NAME[slot] or NAME[SLOT_PIECE[slot]]
            tip:AddDoubleLine((name:gsub("^%l", string.upper)), Pct(worn.pct), 1, 1, 1, c[1], c[2], c[3])
        end
    end
    tip:Show()
end

local function HideTip(self)
    local tip = _G.GameTooltip
    if tip and tip.GetOwner and tip:GetOwner() == self then tip:Hide() end
end

local function SizeRoot()
    if not S.root then return end
    local w, h = S.w or LOOKS[DK.DEFAULT_STYLE].w, S.h or LOOKS[DK.DEFAULT_STYLE].h
    S.root:SetSize(Kit.U(S.root, w), Kit.U(S.root, h))
end

local function StopBlink()
    if not S.root then return end
    Kit.StopAnimate(S.root, "blink")
    for _, r in ipairs(S.blinkers) do pcall(r.SetAlpha, r, 1) end
end

local function StartBlink()
    if #S.blinkers == 0 then return end
    Kit.Animate(S.root, "blink", function(_, elapsed)
        local a = (elapsed % 1) < 0.5 and 1 or 0.25
        for _, r in ipairs(S.blinkers) do r:SetAlpha(a) end
    end)
end

local function StopGlow()
    if not S.root then return end
    Kit.StopAnimate(S.root, "glow")
    for _, look in pairs(S.looks) do
        if look.glow then look.glow:SetVertexColor(C.pink[1], C.pink[2], C.pink[3], 0) end
    end
end

local function StartGlow(look)
    if not look.glow then return end
    -- the breathe: .55 down to .12 and back over 2 s, eased
    Kit.Animate(S.root, "glow", function(_, elapsed)
        local a = 0.55 * Kit.Pulse(elapsed, 2, 0.12 / 0.55)
        look.glow:SetVertexColor(C.pink[1], C.pink[2], C.pink[3], Theme.GlowScaled and Theme.GlowScaled(a) or a)
    end)
end

-- The look's frame, built the first time it is shown.
local function LookOf(style)
    local look = S.looks[style]
    if look then return look end
    look = { style = style }
    look.frame = CreateFrame("Frame", nil, S.root)
    Kit.Inset(look.frame, S.root, 0)
    LOOKS[style].Build(look, look.frame)
    S.looks[style] = look
    return look
end

local function Signature(style, st, flash, percent)
    local parts = { style, st.tier, st.pct and math.floor(st.pct) or "-", flash and "f" or "n", percent and "p" or "n" }
    for _, piece in ipairs(ORDER) do
        parts[#parts + 1] = st.pieces[piece]:sub(1, 1) .. (st.pcts[piece] and math.floor(st.pcts[piece]) or "-") .. (st.from[piece] or "")
    end
    return table.concat(parts, ",")
end

local function Draw(style, st, flash, percent)
    StopBlink()
    StopGlow()
    S.blinkers = {}
    local look = LookOf(style)
    for name, other in pairs(S.looks) do other.frame:SetShown(name == style) end
    S.w, S.h = DK.SizeOf(style, st)
    SizeRoot()
    if look.plate then
        local edge = st.tier == "ok" and C.violet or TierColor(st.tier)
        if style == "card" then edge = C.violet end
        Kit.PaintPlate(look.plate, C.ink, 0.94, edge, 1, 1)
    end
    LOOKS[style].Paint(look, look.frame, st, percent)
    if not flash then S.blinkers = {} end
    StartBlink()
    if flash and st.tier == "broken" then StartGlow(look) end
    S.look = look
end

local function RepairOff()
    local rules, enum = _G.C_GameRules, _G.Enum
    if not (type(rules) == "table" and rules.IsGameRuleActive and type(enum) == "table" and type(enum.GameRule) == "table"
        and enum.GameRule.RepairArmorDisabled) then return false end
    local ok, v = pcall(rules.IsGameRuleActive, enum.GameRule.RepairArmorDisabled)
    return ok and Plain(v) == true
end

local function Conceal()
    S.last, S.sig = nil, nil
    StopBlink()
    StopGlow()
    S.blinkers = {}
    if S.root then S.root:Hide() end
end

-- Reads the gear (or the editor's sample) and brings the figure and the stock doll in line; `force` repaints even when nothing
-- the figure says changed (a setting or a palette swap).
function DK.Refresh(force)
    if not S.root then return end
    local master = On(SETTINGS.master)
    Hold(master)
    if not master then return Conceal() end
    local st = S.preview and SampleState() or DK.State()
    if not st.show or (not S.preview and RepairOff()) then return Conceal() end
    local style = DK.Style()
    local flash, percent = On(SETTINGS.flash), On(SETTINGS.percent)
    local sig = Signature(style, st, flash, percent)
    S.last = st
    if force or sig ~= S.sig or not S.root:IsShown() then
        S.sig = sig
        Draw(style, st, flash, percent)
    end
    S.root:Show()
end

-------------------------------------------------------------------------------
-- Init
-------------------------------------------------------------------------------

local function Register(frame, event)
    local helpers = FS.FrameHelpers
    if helpers and helpers.RegisterEvent then return helpers.RegisterEvent(frame, event) end
    return pcall(frame.RegisterEvent, frame, event)
end

local function Init()
    if S.root then return end
    local root = CreateFrame("Frame", "ForeverSTUwaveDurability", UIParent)
    S.root = root
    if root.SetFrameStrata then root:SetFrameStrata("LOW") end
    root:EnableMouse(true)
    root:SetScript("OnEnter", ShowTip)
    root:SetScript("OnLeave", HideTip)
    root:SetScript("OnHide", HideTip)
    SizeRoot()
    if FS.Layout and FS.Layout.Apply then Step("seat", FS.Layout.Apply, root, "durability") end
    root:Hide()

    local events = CreateFrame("Frame")
    for _, event in ipairs({ "UPDATE_INVENTORY_DURABILITY", "PLAYER_EQUIPMENT_CHANGED", "PLAYER_ENTERING_WORLD" }) do Register(events, event) end
    events:SetScript("OnEvent", function() Step("refresh", DK.Refresh) end)

    Kit.OnReseat(SizeRoot)
    if FS.Layout and FS.Layout.OnRescale then FS.Layout.OnRescale(SizeRoot) end
    if FS.Config and FS.Config.OnChange then
        for _, s in pairs(SETTINGS) do FS.Config.OnChange(s.key, function() Step("refresh", DK.Refresh, true) end) end
    end
    if type(Theme.OnRebind) == "function" then Theme.OnRebind(function() Step("refresh", DK.Refresh, true) end) end
    local edit = FS.LayoutEdit
    if edit and edit.OnEditChanged then
        edit.OnEditChanged(function(editing)
            S.preview = editing and true or false
            Step("refresh", DK.Refresh, true)
        end)
        if edit.IsEditing and edit.IsEditing() then S.preview = true end
    end
    Step("refresh", DK.Refresh)
end

PanelSkins.WhenSkinsOn(Init)
