-- Forever STUwave: the durability figure (the pixel knight)
-- Replaces Blizzard's armor doll (DurabilityFrame) with the approved HUD ALERTS design, section 6 of the mockup
-- (mockups/hud-alerts-2026-11-12.html, option A): a little knight on a plate whose armour cracks. Each piece of the knight is the
-- worst of its gear slots (head, shoulders, chest, hands, waist, legs, feet, main hand, off hand); a piece under half is amber with
-- a few pixel cracks, under a fifth pink with more, broken (0) pink with all of them. The low and broken figure blinks, the broken
-- plate edge glows, and a chip under the knight reads the worst piece's percent. It shows while any piece is worn and hides when
-- nothing is, which is when the stock doll hides too.
--
-- Data: FS.DataBarDurability (DataBar.lua), the very slot walk and the very 50 and 20 percent steps of the DUR readout, so the
-- two never disagree. Its numbers are plain by contract and checked again here before anything is compared. The wrists join the
-- hands, the cloak joins the chest (the stock doll has no back slot) and the ranged slot joins the off hand, as the mockup says.
-- Events: UPDATE_INVENTORY_DURABILITY, PLAYER_EQUIPMENT_CHANGED, PLAYER_ENTERING_WORLD. A paint runs only when the state changed.
--
-- The stock doll is HELD, not hidden: DurabilityFrame is an Edit Mode managed frame, so it keeps its place in the right hand
-- column and only its alpha is pinned to 0 (a post hook on SetAlpha writes 0 again, never a Hide, a move or a script) and its mouse
-- is turned off so it cannot tooltip while invisible. Unlike FS.HeldArt this is undone: the master switch off gives the stock
-- alpha and mouse back. With the Window skins switch off nothing here is built or hooked and the stock doll stays as it is.
--
-- The art is solid textures cut from the KN grid (Kit.Rect, one per piece run), not a baked texture: it wears the HUD palette
-- (HudAlerts.lua, HA.C) so a picked theme recolours it, and the pixels stay on whole physical pixels (one art cell is ART of them,
-- the mockup's 4 at 2 mock pixels to a design pixel). The art is built the first time something is worn, never before.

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

-------------------------------------------------------------------------------
-- The knight
-------------------------------------------------------------------------------

-- One art cell in physical pixels, and everything below in cells: the mockup draws at 2 mock pixels to a design pixel, so its
-- 4 pixel cell is 2 here, its 112 x 144 plate 56 x 72. This is the one number to change for a bigger knight.
local ART = 2
local COLS, ROWS = 20, 20
local PAD = 4 * ART                                   -- the knight's inset in the plate (the mockup's 16)
local PLATE_W, PLATE_H = (COLS + 8) * ART, 36 * ART   -- 56 x 72
local PLATE_CUT = 3 * ART                             -- the mockup's chamfer 12
local CHIP_Y, CHIP_H, CHIP_CUT = 25 * ART, 7 * ART, 2 * ART
local TEXT_PX = 5 * ART                               -- the chip's glyph size: 10 px reads, the mockup's 7 would not

-- The mockup's KN, row for row. The letter says the piece: H head, S shoulders, C chest, A hands, W waist, L legs, F feet,
-- M main hand, O off hand.
local KN = {
    "........HHHH........", ".......HHHHHH.......", ".......HH..HH.......", ".......HHHHHH.......",
    "..SSSS.CCCCCC.SSSS..", "..SSSSCCCCCCCCSSSS..", "M..SS.CCCCCCCC.SS..O", "M.AAA.CCCCCCCC.AAA.O",
    "M.AAA.CCCCCCCC.AAA.O", "M.AAA.CCCCCCCC.AAA.O", "M.....CCCCCCCC.....O", "M.....CCCCCCCC.....O",
    "......WWWWWWWW......", "......LLLLLLLL......", "......LLL..LLL......", "......LLL..LLL......",
    "......LLL..LLL......", "......LLL..LLL......", ".....FFFF..FFFF.....", ".....FFFF..FFFF.....",
}
local ORDER = { "head", "shoulders", "chest", "hands", "waist", "legs", "feet", "mh", "oh" }
local LETTER = { head = "H", shoulders = "S", chest = "C", hands = "A", waist = "W", legs = "L", feet = "F", mh = "M", oh = "O" }
local PIECE_OF = {}
for piece, letter in pairs(LETTER) do PIECE_OF[letter] = piece end

-- Gear slot to piece: wrists join the hands, the cloak joins the chest, the ranged slot joins the off hand.
local SLOT_PIECE = {
    [1] = "head", [3] = "shoulders", [5] = "chest", [15] = "chest", [6] = "waist", [7] = "legs", [8] = "feet",
    [9] = "hands", [10] = "hands", [16] = "mh", [17] = "oh", [18] = "oh",
}

-- The cracks of each piece, (column, row) cells of the grid that belong to that piece, the most telling first. The mockup draws
-- a fixed handful per state; here a worn piece shows a third of its list, a low one two thirds and a broken one all of it, so the
-- figure says which pieces are worse as well as that some are. They are ink cells over the piece.
local CRACKS = {
    head = { { 8, 0 }, { 9, 1 }, { 8, 2 }, { 11, 3 }, { 7, 1 }, { 10, 0 } },
    shoulders = { { 3, 4 }, { 4, 5 }, { 15, 5 }, { 14, 4 }, { 16, 6 }, { 2, 5 } },
    chest = { { 8, 5 }, { 9, 6 }, { 10, 7 }, { 7, 7 }, { 11, 9 }, { 8, 10 }, { 12, 6 }, { 7, 11 } },
    hands = { { 2, 7 }, { 16, 8 }, { 3, 9 }, { 15, 7 }, { 4, 8 }, { 17, 9 } },
    waist = { { 6, 12 }, { 9, 12 }, { 12, 12 }, { 7, 12 }, { 11, 12 } },
    legs = { { 7, 15 }, { 9, 13 }, { 12, 16 }, { 6, 14 }, { 11, 17 }, { 8, 16 } },
    feet = { { 6, 18 }, { 5, 19 }, { 13, 18 }, { 12, 19 }, { 8, 19 }, { 14, 18 } },
    mh = { { 0, 7 }, { 0, 10 }, { 0, 8 }, { 0, 11 }, { 0, 6 }, { 0, 9 } },
    oh = { { 19, 8 }, { 19, 10 }, { 19, 7 }, { 19, 11 }, { 19, 6 }, { 19, 9 } },
}

-- The grid cut into rectangles: from the first free cell of a piece, as far right as its letter runs, then down while the whole
-- run below is the same letter. Fewer textures than a cell each, and the harness proves they cover exactly the grid.
local RECTS = {}
for _, piece in ipairs(ORDER) do RECTS[piece] = {} end
do
    local taken = {}
    local function at(row, col) return KN[row + 1]:sub(col + 1, col + 1) end
    for row = 0, ROWS - 1 do
        for col = 0, COLS - 1 do
            local letter = at(row, col)
            local piece = PIECE_OF[letter]
            if piece and not taken[row * COLS + col] then
                local cols = 1
                while col + cols < COLS and at(row, col + cols) == letter and not taken[row * COLS + col + cols] do cols = cols + 1 end
                local rows = 1
                while row + rows < ROWS do
                    local whole = true
                    for c = col, col + cols - 1 do
                        if at(row + rows, c) ~= letter or taken[(row + rows) * COLS + c] then whole = false break end
                    end
                    if not whole then break end
                    rows = rows + 1
                end
                for r = row, row + rows - 1 do
                    for c = col, col + cols - 1 do taken[r * COLS + c] = true end
                end
                local list = RECTS[piece]
                list[#list + 1] = { col = col, row = row, cols = cols, rows = rows }
            end
        end
    end
end

DK.ART, DK.PAD, DK.KN, DK.ORDER, DK.LETTER, DK.CRACKS, DK.SLOT_PIECE = ART, PAD, KN, ORDER, LETTER, CRACKS, SLOT_PIECE

-------------------------------------------------------------------------------
-- Settings
-------------------------------------------------------------------------------

-- Each part has an off switch (ConfigPageSkins.lua lists them on the Alerts tab).
DK.SETTINGS = {
    master = {
        key = "hud.durability", label = "Gear durability knight",
        tip = "A small knight appears when a piece of your gear is worn under half: amber under half, pink under a fifth, cracked when broken. Off brings Blizzard's figure back.",
    },
    flash = {
        key = "hud.durability.flash", label = "Knight flicker and glow",
        tip = "Under a fifth the knight blinks, and when a piece is broken the edge of its plate glows.",
    },
    percent = {
        key = "hud.durability.percent", label = "Knight percent",
        tip = "The worst piece's durability, in a small chip under the knight.",
    },
}
local SETTINGS = DK.SETTINGS
if FS.Config and FS.Config.RegisterDefault then
    for _, s in pairs(SETTINGS) do FS.Config.RegisterDefault(s.key, true) end
end

local function On(setting)
    local cfg = FS.Config
    if not (cfg and cfg.Get) then return true end
    local ok, v = pcall(cfg.Get, setting.key)
    if not ok or v == nil then return true end
    return v and true or false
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

-- The figure as the gear says it: `pieces` a tier name per piece, `tier` the worst of them, `pct` the lowest percent (nil with
-- nothing to read) and `show` whether anything is worn. A slot the shared reader hands over with a secret or missing number is
-- skipped, never compared.
function DK.State()
    local st = { show = false, tier = "ok", pct = nil, pieces = {} }
    for _, piece in ipairs(ORDER) do st.pieces[piece] = "ok" end
    local worst = 0
    local ok, list = pcall(Dur.Pieces)
    if not ok or type(list) ~= "table" then return st end
    for _, p in ipairs(list) do
        local piece = type(p) == "table" and type(p.slot) == "number" and SLOT_PIECE[p.slot]
        local cur, pct = piece and Plain(p.cur), piece and Plain(p.pct)
        if piece and type(cur) == "number" and type(pct) == "number" then
            local t = TierOf(pct, cur)
            if t > RANK[st.pieces[piece]] then st.pieces[piece] = TIERS[t] end
            if t > worst then worst = t end
            if st.pct == nil or pct < st.pct then st.pct = pct end
        end
    end
    st.tier, st.show = TIERS[worst], worst > 0
    return st
end

-- What the layout editor shows over sound gear: the mockup's worn figure.
local function SampleState()
    local st = { show = true, tier = "worn", pct = 41, pieces = {} }
    for _, piece in ipairs(ORDER) do st.pieces[piece] = "ok" end
    st.pieces.shoulders, st.pieces.hands, st.pieces.legs = "worn", "worn", "worn"
    return st
end

local S = { built = false, cells = {}, cracks = {}, held = false, preview = false }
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
-- Drawing
-------------------------------------------------------------------------------

local function Sound() return Kit.Mix(C.cell, C.dim, 0.3) end

local function TierColor(tier)
    return tier == "worn" and C.amber or C.pink
end

local function CrackCount(n, tier)
    if tier == "worn" then return math.ceil(n / 3 - 1e-9) end
    if tier == "low" then return math.ceil(n * 2 / 3 - 1e-9) end
    if tier == "broken" then return n end
    return 0
end

local function ShowTip(self)
    local st = S.last
    if not (st and st.show) or S.preview then return end
    local tip = _G.GameTooltip
    local title, line = _G.REPAIR_ARMOR_TOOLTIP_TITLE, st.tier == "broken" and _G.REPAIR_ARMOR_TOOLTIP_BROKEN or _G.REPAIR_ARMOR_TOOLTIP_BREAKING
    if not (tip and type(title) == "string" and type(line) == "string") then return end
    tip:SetOwner(self, "ANCHOR_LEFT")
    tip:SetText(title, 1, 1, 1)
    tip:AddLine(line, 1, 0.82, 0, true)
    tip:Show()
end

local function HideTip(self)
    local tip = _G.GameTooltip
    if tip and tip.GetOwner and tip:GetOwner() == self then tip:Hide() end
end

local function SizeRoot()
    if not S.root then return end
    S.root:SetSize(Kit.U(S.root, PLATE_W), Kit.U(S.root, PLATE_H))
end

local function BuildArt()
    if S.built then return end
    S.built = true
    local root = S.root
    S.plate = Kit.Plate(root, PLATE_CUT, PLATE_W, PLATE_H)
    if Theme.SLICE_CUT2_GLOW_TEXTURE then
        S.glow = Theme.AddCut2Texture(root, Theme.SLICE_CUT2_GLOW_TEXTURE, C.pink, "BACKGROUND", -8, -(Theme.SLICE_CUT2_GLOW_PAD or 0))
        S.glow:SetVertexColor(C.pink[1], C.pink[2], C.pink[3], 0)
    end
    S.figure = CreateFrame("Frame", nil, root)
    Kit.Inset(S.figure, root, 0)
    local sound = Sound()
    for _, piece in ipairs(ORDER) do
        local list = {}
        S.cells[piece] = list
        for _, r in ipairs(RECTS[piece]) do
            local t = Kit.Rect(S.figure, PAD + r.col * ART, PAD + r.row * ART, r.cols * ART, r.rows * ART, sound, 1, "ARTWORK", 0)
            list[#list + 1] = { tex = t, col = r.col, row = r.row, cols = r.cols, rows = r.rows }
        end
    end
    for _, piece in ipairs(ORDER) do
        for i, cell in ipairs(CRACKS[piece]) do
            local t = Kit.Rect(S.figure, PAD + cell[1] * ART, PAD + cell[2] * ART, ART, ART, C.ink, 1, "ARTWORK", 1)
            t:Hide()
            S.cracks[#S.cracks + 1] = { tex = t, piece = piece, idx = i, col = cell[1], row = cell[2] }
        end
    end
    S.chip = CreateFrame("Frame", nil, root)
    S.chipPlate = Kit.Plate(S.chip, CHIP_CUT, 4 * ART, CHIP_H)
    S.pct = Kit.Label(S.chip, "", TEXT_PX, C.amber, "OVERLAY")
    Kit.Place(S.pct, S.chip, 0, 0, nil, nil, "CENTER", "CENTER")
    if S.pct.SetJustifyH then S.pct:SetJustifyH("CENTER") end
end

local function SetBlink(on)
    if not S.figure then return end
    if on then
        if Kit.IsAnimating(S.figure, "blink") then return end
        -- the mockup's blink: .8 s in two steps, full for the first half and a quarter for the second
        Kit.Animate(S.figure, "blink", function(_, elapsed) S.figure:SetAlpha((elapsed % 0.8) < 0.4 and 1 or 0.25) end)
    else
        Kit.StopAnimate(S.figure, "blink")
        S.figure:SetAlpha(1)
    end
end

local function SetGlow(on)
    if not S.root then return end
    if on and S.glow then
        if Kit.IsAnimating(S.root, "glow") then return end
        -- the mockup's breathe: .55 down to .12 and back over 2 s, eased
        Kit.Animate(S.root, "glow", function(_, elapsed)
            local c = S.edge or C.pink
            local a = 0.55 * Kit.Pulse(elapsed, 2, 0.12 / 0.55)
            S.glow:SetVertexColor(c[1], c[2], c[3], Theme.GlowScaled and Theme.GlowScaled(a) or a)
        end)
    else
        Kit.StopAnimate(S.root, "glow")
        if S.glow then S.glow:SetVertexColor(C.pink[1], C.pink[2], C.pink[3], 0) end
    end
end

local function Signature(st, flash, percent)
    local parts = { st.tier, st.pct and math.floor(st.pct) or "-", flash and "f" or "n", percent and "p" or "n" }
    for _, piece in ipairs(ORDER) do parts[#parts + 1] = st.pieces[piece]:sub(1, 1) end
    return table.concat(parts, ",")
end

local function Paint(st, flash, percent)
    local edge = TierColor(st.tier)
    S.edge = edge
    local sound = Sound()
    for _, piece in ipairs(ORDER) do
        local tier = st.pieces[piece]
        local c = tier == "ok" and sound or TierColor(tier)
        for _, cell in ipairs(S.cells[piece]) do cell.tex:SetColorTexture(c[1], c[2], c[3], 1) end
    end
    local shown = {}
    for _, piece in ipairs(ORDER) do shown[piece] = CrackCount(#CRACKS[piece], st.pieces[piece]) end
    for _, crack in ipairs(S.cracks) do
        local c = crack.tex
        c:SetColorTexture(C.ink[1], C.ink[2], C.ink[3], 1)
        c:SetShown(crack.idx <= shown[crack.piece])
    end
    Kit.PaintPlate(S.plate, C.ink, 0.94, edge, 1, 1)
    if percent and st.pct then
        local text = ("%d%%"):format(math.floor(st.pct))
        local w = math.ceil((#text * TEXT_PX * 0.6 + 8) / 4) * 4
        S.pct:SetText(text)
        Kit.Recolor(S.pct, edge)
        Kit.Place(S.chip, S.root, math.floor((PLATE_W - w) / 2), CHIP_Y, w, CHIP_H)
        Kit.PaintPlate(S.chipPlate, C.ink, 0, edge, 0.75, 1)
        S.chip:Show()
    else
        S.chip:Hide()
    end
    local urgent = flash and (st.tier == "low" or st.tier == "broken")
    SetBlink(urgent)
    SetGlow(flash and st.tier == "broken")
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
    if S.built then
        SetBlink(false)
        SetGlow(false)
    end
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
    BuildArt()
    local flash, percent = On(SETTINGS.flash), On(SETTINGS.percent)
    local sig = Signature(st, flash, percent)
    S.last = st
    if force or sig ~= S.sig or not S.root:IsShown() then
        S.sig = sig
        Paint(st, flash, percent)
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
