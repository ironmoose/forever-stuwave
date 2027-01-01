-- Forever STUwave: Meters, the minimized looks
-- What a meter window shows once it is minimized (the title bar's - glyph): only the player's own data for its meter, in one
-- of four looks. The window keeps its place and width and takes the look's height; a click on it restores the full window, a
-- drag moves it. The default look is the profile's (meters.minLook), a window's own pick (cfg.minLook, from its gear)
-- overrides it; both are read in MeterWindow.lua, this file only draws.
--
--   * plate: a tab with the meter's short name and the player's own row, the one the full window draws (class tint and line,
--     pink tab, class icon, name, figures), its fill your figure over the top one.
--   * scoreboard: a rank badge (pink for first place), the meter's name over a row of pips (one for each player, lit up to
--     you, pink at you, dim after), and your figure big with what it is under it.
--   * chase: you and the player just ahead (the one just below when you lead), two thin plates under the meter's name; the
--     gap to that player reads on your plate. The + and x of the mock open a new window and close this one.
--   * hud: no box at all, a coloured edge over a soft fade: the meter's name, your rank, a thin line filled like the plate
--     and your figure.
--
-- Secret values (see MeterWindow.lua and MeterData.lua): in combat the figures and names are secret. They go to
-- FontString:SetText and SetFormattedText, StatusBar:SetMinMaxValues and SetValue and AbbreviateLargeNumbers only, exactly
-- as the full rows hand them on; the fills are StatusBars, so they need no reading. The rank is the row's position in the list
-- (the engine hands the rows largest first) and the pips come from that position and the length of the list, never from a
-- figure, so both are always there. The gap to the player ahead needs arithmetic: it is worked out only when both figures are
-- plain (D.IsSecret on each), so it shows out of combat and after the numbers turn plain, and is blank in a fight.
--
-- A look is built the first time a window uses it (a session that never minimizes builds nothing), from the window's own row
-- parts (Win:NewRow, PlaceRow, SetRow, Figures, BarValues) and the helpers MeterWindow.lua shares in W.Shared. Plain frames
-- only: nothing here is secure.

local _, FS = ...

local W, D = FS.MeterWindow, FS.MeterData
local Theme, Kit = FS.Theme, FS.ControlKit
local S = W and W.Shared
if not (S and Theme and Kit and D and type(_G.CreateFrame) == "function") then return end

local M = {}
FS.MeterMini = M

local LAY = W.LAY
local HOT = Kit.HOT
local PINK, AMBER, MUTED, WHITE, INK = S.PINK, S.AMBER, S.MUTED, S.WHITE, S.INK
local Bind = Theme.Bind or function(t) return t end
local DIM = { 0.165, 0.094, 0.275, 1 }          -- the unlit pip and the share line's track
if Theme.OnRebind then                           -- a picked theme's own dim edge; Synthwave keeps the violet above
    Theme.OnRebind(function()
        local e = Theme.COLOR_BAR_BORDER
        if e then DIM[1], DIM[2], DIM[3] = e[1] * 0.5, e[2] * 0.5, e[3] * 0.5 end
    end)
end
local AHEAD_TEXT = { 0.847, 0.816, 0.941, 1 }   -- the text of the player ahead, softer than yours

-- Physical pixels of the mockup, measured from the window's top left (the edge is one pixel).
local K = {
    EDGE = 1, LABEL = 9,
    TAB_W = 62, TAB_PAD = 16, PLATE_PAD = 4,
    SB_H = 42, SB_PAD = 10, BADGE_H = 20, BADGE_W = 24, BADGE_PAD = 4, BADGE_CUT = 4, BADGE_TEXT = 12, BIG = 17, CAPTION = 9,
    PIP_W = 14, PIP_H = 5, PIP_GAP = 3, PIPS = 12, RIGHT_W = 70, LABEL_H = 13,
    CH_HEAD = 16, CH_ROW = 15, CH_GAP = 2, CH_PAD = 4, CH_TEXT = 10, GLYPH = 13,
    HUD_H = 24, HUD_EDGE = 2, HUD_RIM = 6, HUD_ROOM = 5, HUD_PAD = 4, HUD_LABEL_W = 58, HUD_RANK_W = 22, HUD_GAP = 8, HUD_BAR_H = 4, HUD_RANK = 12,
    HUD_BIG = 13, HUD_FADE = 0.35 / 0.85, FADE_BASE = Bind({ 0.027, 0.012, 0.102 }, "COLOR_BAR_TRACK"),
    FADED = 0.55,
}
K.CH_H = 2 * K.EDGE + K.CH_HEAD + 2 * K.CH_ROW + K.CH_GAP + K.CH_PAD

local UNIT = { total = "TOTAL", per = "PER SEC" }
local PLATE_O = { rank = true, mark = "#" }
local CHASE_O = { rank = true, icon = false, mark = "", single = true }

local Build, Lay, Paint = {}, {}, {}

-- The extra room a HUD line needs over and under it: in a group under an iron theme the first line meets the group's top rim and
-- the last its bottom one (side by side, every line meets both). 0 anywhere else, and in every other theme.
function M.RimRoom(win)
    local mats = FS.ThemeMaterials
    if not (win and win.cfg.group and mats and mats.IsIron and mats.IsIron()) then return 0, 0 end
    if win.cfg.axis == "h" then return K.HUD_ROOM, K.HUD_ROOM end
    local list = W.Members(win)
    return list[1] == win and K.HUD_ROOM or 0, list[#list] == win and K.HUD_ROOM or 0
end

-- The height of a look, in pixels. The plate is the full window's row (so it follows the row height) in its padding.
-- (With a window, a HUD line that meets the iron rim of its group is taller by that room: RimRoom.)
function M.Height(look, win)
    if look == "scoreboard" then return K.SB_H end
    if look == "chase" then return K.CH_H end
    if look == "hud" then
        local top, foot = M.RimRoom(win)
        return K.HUD_H + top + foot
    end
    return S.Look().rowHeight + 2 * (K.PLATE_PAD + K.EDGE)
end

-- The width a rank takes at a text size ("#12" fits).
local function MarkW(size) return S.Round(size * 20 / 11) end

-- Why there is no row of yours to show: the reason the meter cannot be read, that nothing is recorded, or that you are not in it.
local function Why(res, list)
    if list then return "Not listed" end
    return res.reason or res.note or ""
end

-- The window's click and drag: the one button over the whole frame that every look sits in.
local function State(win)
    if win.mini then return win.mini end
    local f = win.frame
    local st = { looks = {} }
    local btn = _G.CreateFrame("Button", nil, f)
    btn:SetAllPoints(f)
    btn:EnableMouse(true)
    btn:RegisterForClicks("LeftButtonUp")
    win:Draggable(btn)
    btn:SetScript("OnClick", function()
        if not win:WasDrag() then win:SetMinimized(false) end
    end)
    st.frame = btn
    win.mini = st
    return st
end

local function NewRoot(st)
    local root = _G.CreateFrame("Frame", nil, st.frame)
    root:SetAllPoints(st.frame)
    return root
end

-- ---- the plate's tab: the title bar's wash, stepped in along the window's cut corner --------------------------------------

local function MakeWash(root)
    local wash = { root = root, band = S.Tex(root, "BACKGROUND", 2, HOT, LAY.WASH_A), rule = S.Tex(root, "BACKGROUND", 3, HOT, LAY.RULE_A) }
    local c, tri = S.CutCorner()
    if tri and not S.Iron() then
        wash.c = c
        wash.tri = root:CreateTexture(nil, "BACKGROUND", nil, 2)
        wash.tri:SetTexture(tri)
        wash.tri:SetVertexColor(HOT[1], HOT[2], HOT[3], LAY.WASH_A)
        wash.tri:SetTexCoord(0, c / 16, 0, c / 16)
        wash.run = S.Tex(root, "BACKGROUND", 2, HOT, LAY.WASH_A)
    end
    return wash
end

-- Seats the wash over the left `right` pixels of a window `h` tall, its rule at the right edge.
local function LayWash(wash, f, right, h)
    local root = wash.root
    if S.Iron() then
        local mats = FS.ThemeMaterials
        local px, py = mats.IronPad(f, 0, 8), mats.IronPad(f, 0, 5)
        Kit.Place(wash.band, root, px, py, right - px, h - 2 * py)
        Kit.Place(wash.rule, root, right - 1, py, 1, h - 2 * py)
    elseif wash.tri then
        local c = wash.c
        Kit.Place(wash.tri, root, 0, 0, c, c)
        Kit.Place(wash.run, root, c, 0, right - c, c)
        Kit.Place(wash.band, root, 0, c, right, h - c)
        Kit.Place(wash.rule, root, right - 1, K.EDGE, 1, h - 2 * K.EDGE)
    else
        Kit.Place(wash.band, root, 0, 0, right, h)
        Kit.Place(wash.rule, root, right - 1, K.EDGE, 1, h - 2 * K.EDGE)
    end
end

-- ---- plate -----------------------------------------------------------------------------------------------------------------

Build.plate = function(win, st)
    local root = NewRoot(st)
    local L = { root = root, wash = MakeWash(root) }
    L.label = S.Text(root, K.LABEL, HOT, "CENTER")
    L.row = win:NewRow(root)
    return L
end

Lay.plate = function(win, L)
    local root, l = L.root, S.Look()
    local w, h = win.cfg.w, M.Height("plate")
    L.meter = win.cfg.meter
    L.label:SetText(D.TypeInfo(L.meter).short)
    local textW = S.TextWidth(L.label, root)
    local tabW = S.Clamp(math.max(K.TAB_W, textW + K.TAB_PAD), K.TAB_W, math.max(K.TAB_W, math.floor(w / 2)))
    LayWash(L.wash, win.frame, K.EDGE + tabW, h)
    Kit.Place(L.label, root, K.EDGE, math.floor((h - K.LABEL) / 2), tabW, K.LABEL + 2)
    local row = L.row
    S.Resize(row.rank, l.nameSize)
    S.Resize(row.name, l.nameSize)
    S.Resize(row.value, l.numberSize)
    local x = K.EDGE + tabW + K.PLATE_PAD
    win:PlaceRow(row, root, x, K.EDGE + K.PLATE_PAD, w - K.EDGE - K.PLATE_PAD - x, l.rowHeight,
        { rank = true, rankW = MarkW(l.nameSize), icon = l.icon, size = l.nameSize })
end

Paint.plate = function(win, L, res, list, _, own)
    if L.meter ~= win.cfg.meter then Lay.plate(win, L) end
    local row = L.row
    if own then
        win:SetRow(row, list[own], res, PLATE_O)
    else
        win:SetNote(row, Why(res, list))
        row.rank:SetText(list and "-" or "")
        row.rank:SetShown(true)
    end
end

-- ---- scoreboard ------------------------------------------------------------------------------------------------------------

Build.scoreboard = function(_, st)
    local root = NewRoot(st)
    local L = { root = root, digits = 1, pips = {} }
    L.badge = _G.CreateFrame("Frame", nil, root)
    L.badgePlate = Kit.Plate(L.badge, K.BADGE_CUT, K.BADGE_W, K.BADGE_H)
    L.badgeText = S.Text(L.badge, K.BADGE_TEXT, INK, "CENTER")
    L.label = S.Text(root, K.LABEL, HOT, "LEFT")
    for i = 1, K.PIPS do
        local pip = S.Tex(root, "ARTWORK", 1, DIM, 1)
        pip.state = "off"
        L.pips[i] = pip
    end
    L.big = S.Text(root, K.BIG, WHITE, "RIGHT")
    L.caption = S.Text(root, K.CAPTION, MUTED, "RIGHT")
    return L
end

Lay.scoreboard = function(win, L)
    local root = L.root
    local w, h = win.cfg.w, K.SB_H
    local badgeW = math.max(K.BADGE_W, S.Round(K.BADGE_TEXT * 0.6 * (L.digits + 1)) + 2 * K.BADGE_PAD)
    local x = K.EDGE + K.SB_PAD
    Kit.Place(L.badge, root, x, math.floor((h - K.BADGE_H) / 2), badgeW, K.BADGE_H)
    Kit.Place(L.badgeText, L.badge, 0, math.floor((K.BADGE_H - K.BADGE_TEXT) / 2), badgeW, K.BADGE_TEXT + 2)
    -- the name over the pips in the middle, the figure and what it is at the right
    local mx = x + badgeW + K.SB_PAD
    local right = w - K.EDGE - K.SB_PAD
    local midW = right - K.RIGHT_W - K.SB_PAD - mx
    L.cap = S.Clamp(math.floor((midW + K.PIP_GAP) / (K.PIP_W + K.PIP_GAP)), 1, K.PIPS)
    local top = math.floor((h - (K.LABEL_H + 4 + K.PIP_H)) / 2)
    Kit.Place(L.label, root, mx, top, math.max(midW, 10), K.LABEL + 2)
    for i, pip in ipairs(L.pips) do
        Kit.Place(pip, root, mx + (i - 1) * (K.PIP_W + K.PIP_GAP), top + K.LABEL_H + 4, K.PIP_W, K.PIP_H)
    end
    Kit.Place(L.big, root, -(K.EDGE + K.SB_PAD), 4, K.RIGHT_W, K.BIG + 2, "TOPRIGHT", "TOPRIGHT")
    Kit.Place(L.caption, root, -(K.EDGE + K.SB_PAD), 25, K.RIGHT_W + 24, K.CAPTION + 2, "TOPRIGHT", "TOPRIGHT")
end

-- One pip a player (as many as the width has room for): lit up to you, pink at you, dim after. All of it is your place in the
-- list and the list's length, plain whole numbers.
local function PaintPips(L, n, own)
    local count = math.min(n, L.cap)
    local at
    if own then
        if n <= L.cap then
            at = own
        else
            at = 1 + math.floor((own - 1) * (count - 1) / (n - 1) + 0.5)
        end
    end
    for i, pip in ipairs(L.pips) do
        if i <= count then
            local state = "off"
            if at then
                if i == at then state = "me" elseif i < at then state = "on" end
            end
            if pip.state ~= state then
                pip.state = state
                local c = state == "me" and PINK or state == "on" and HOT or DIM
                pip:SetColorTexture(c[1], c[2], c[3], 1)
            end
            pip:Show()
        else
            pip:Hide()
        end
    end
end

Paint.scoreboard = function(win, L, res, list, n, own)
    local info = res.type
    L.label:SetText(info.short)
    local digits = own and #tostring(own) or 1
    if digits ~= L.digits then
        L.digits = digits
        Lay.scoreboard(win, L)
    end
    L.badgeText:SetText(own and ("#" .. own) or "-")
    local first = own == 1
    if L.first ~= first then
        L.first = first
        local c, ink = HOT, INK
        if first then c, ink = PINK, WHITE end
        Kit.PaintPlate(L.badgePlate, c, 1, c, 1)
        L.badgeText:SetTextColor(ink[1], ink[2], ink[3], 1)
    end
    PaintPips(L, n, own)
    if own and not info.deaths then
        local both, main, sub, unit = win:Figures(info, list[own])
        L.big:SetFormattedText("%s", D.FigureText(info, main))
        if both then
            L.caption:SetFormattedText("%s " .. UNIT[unit == "per" and "total" or "per"], D.FigureText(info, sub))
        else
            L.caption:SetText(UNIT[unit] or info.short)
        end
    else
        L.big:SetText("")
        L.caption:SetText(own and info.short or "")
    end
end

-- ---- chase -----------------------------------------------------------------------------------------------------------------

Build.chase = function(win, st)
    local root = NewRoot(st)
    local L = { root = root, rows = {} }
    L.label = S.Text(root, K.LABEL, HOT, "LEFT")
    local function Glyph(char, tip, onClick)
        local b = _G.CreateFrame("Button", nil, root)
        b.glyph = Kit.Label(b, char, K.CH_TEXT, MUTED)
        b.glyph:ClearAllPoints()
        b.glyph:SetPoint("CENTER", b, "CENTER", 0, 0)
        b:SetScript("OnClick", onClick)
        S.Tip(b, tip)
        return b
    end
    L.plus = Glyph("+", "New window", function() win:AddSibling() end)
    L.close = Glyph("x", "Close", function() W.Close(win.id) end)
    for i = 1, 2 do
        local row = win:NewRow(root)
        row.gap = S.Text(row.bar, K.CH_TEXT, AMBER, "RIGHT")
        L.rows[i] = row
    end
    return L
end

Lay.chase = function(win, L)
    local root = L.root
    local w = win.cfg.w
    local mats = FS.ThemeMaterials
    local drop = mats and mats.IsIron and mats.IsIron() and 2 or 0   -- clear of the iron rim
    Kit.Place(L.label, root, K.EDGE + 10, drop + K.EDGE + math.floor((K.CH_HEAD - K.LABEL) / 2), math.max(w - 70, 20), K.LABEL + 2)
    local gy = drop + K.EDGE + math.floor((K.CH_HEAD - K.GLYPH) / 2)
    Kit.Place(L.close, root, -(K.EDGE + 6), gy, K.GLYPH, K.GLYPH, "TOPRIGHT", "TOPRIGHT")
    Kit.Place(L.plus, root, -(K.EDGE + 6 + K.GLYPH + 2), gy, K.GLYPH, K.GLYPH, "TOPRIGHT", "TOPRIGHT")
    local x, inner = K.EDGE + K.CH_PAD, w - 2 * (K.EDGE + K.CH_PAD)
    for i, row in ipairs(L.rows) do
        S.Resize(row.rank, K.CH_TEXT)
        S.Resize(row.name, K.CH_TEXT)
        S.Resize(row.value, K.CH_TEXT)
        S.Resize(row.gap, K.CH_TEXT)
        win:PlaceRow(row, root, x, K.EDGE + K.CH_HEAD + (i - 1) * (K.CH_ROW + K.CH_GAP), inner, K.CH_ROW,
            { rank = true, rankW = S.Round(K.CH_TEXT * 0.6 * 2), icon = false, size = K.CH_TEXT, tail = row.gap })
    end
end

local function HideRow(row)
    if row.shown then
        row:Hide()
        row.shown = false
    end
end

-- One thin plate: the row as the full window draws it, the player ahead's fill and line dimmer than yours and its rank softer.
local function ChaseRow(win, row, data, res)
    win:SetRow(row, data, res, CHASE_O)
    row.bar:GetStatusBarTexture():SetAlpha(data.mine and 1 or K.FADED)
    row.line:SetAlpha(data.mine and 1 or K.FADED)
    local c = data.mine and WHITE or AHEAD_TEXT
    row.rank:SetTextColor(c[1], c[2], c[3], 1)
    row.gap:SetText("")
end

-- The gap between your figure and the other player's, as text: "-" when they are ahead, "+" when you lead. Worked out only
-- when both figures are plain numbers; nil (nothing to show) when either is secret, when the meter has no figure, or when there
-- is no gap.
local function GapText(win, info, mine, other, behind)
    if info.deaths then return nil end
    local _, a = win:Figures(info, mine)
    local _, b = win:Figures(info, other)
    if D.IsSecret(a) or D.IsSecret(b) or type(a) ~= "number" or type(b) ~= "number" then return nil end
    local diff = behind and b - a or a - b
    if diff <= 0 then return nil end
    return (behind and "-" or "+") .. D.FigureText(info, diff)
end

Paint.chase = function(win, L, res, list, n, own)
    local info = res.type
    L.label:SetText(info.short)
    L.close.glyph:SetAlpha(W.Count() > 1 and 1 or 0.35)
    local upper, lower = L.rows[1], L.rows[2]
    if not own then
        win:SetNote(upper, Why(res, list))
        upper.rank:SetText(list and "-" or "")
        upper.rank:SetShown(true)
        upper.bar:GetStatusBarTexture():SetAlpha(1)
        upper.gap:SetText("")
        HideRow(lower)
        return
    end
    -- you and the player just ahead, or the one just below when you lead
    local a = own > 1 and own - 1 or own
    local b = a + 1
    ChaseRow(win, upper, list[a], res)
    if b <= n then
        ChaseRow(win, lower, list[b], res)
    else
        HideRow(lower)
    end
    local behind = own > 1
    local mineRow, other = behind and lower or upper, behind and list[a] or list[b]
    if other then
        local text = GapText(win, info, list[own], other, behind)
        if text then
            local c = behind and AMBER or HOT
            mineRow.gap:SetTextColor(c[1], c[2], c[3], 1)
            mineRow.gap:SetText(text)
        end
    end
end

-- ---- hud line --------------------------------------------------------------------------------------------------------------

Build.hud = function(_, st)
    local root = NewRoot(st)
    local L = { root = root }
    L.fade = root:CreateTexture(nil, "BACKGROUND", nil, 0)
    L.fade:SetTexture(Theme.FLAT_TEXTURE)
    L.edge = S.Tex(root, "BORDER", 0, HOT, 1)
    L.label = S.Text(root, K.LABEL, HOT, "LEFT")
    L.rank = S.Text(root, K.HUD_RANK, WHITE, "LEFT")
    L.big = S.Text(root, K.HUD_BIG, WHITE, "RIGHT")
    L.track = S.Tex(root, "ARTWORK", 0, DIM, 1)
    L.bar = _G.CreateFrame("StatusBar", nil, root)
    L.bar:SetStatusBarTexture(Theme.FLAT_TEXTURE)
    return L
end

Lay.hud = function(win, L)
    local root, l = L.root, S.Look()
    local h = K.HUD_H
    L.meter = win.cfg.meter
    -- the soft fade: the ground's opacity at the edge, thinning to the right
    local base = K.FADE_BASE
    local a1 = l.bgOpacity / 100
    L.fade:ClearAllPoints()
    L.fade:SetAllPoints(root)
    if L.fade.SetGradient and type(_G.CreateColor) == "function" then
        L.fade:SetGradient("HORIZONTAL", _G.CreateColor(base[1], base[2], base[3], a1), _G.CreateColor(base[1], base[2], base[3], a1 * K.HUD_FADE))
    else
        L.fade:SetVertexColor(base[1], base[2], base[3], a1 * (1 + K.HUD_FADE) / 2)
    end
    -- in a group under the iron themes the line stands inside the group's rim, not on it
    local mats = FS.ThemeMaterials
    local rim = win.cfg.group and mats and mats.IsIron and mats.IsIron() and K.HUD_RIM or 0
    L.fade:SetShown(rim == 0)   -- the group's own ground is enough; the fade would dim its rim
    local top, foot = M.RimRoom(win)
    local mid = (foot - top) / 2
    Kit.Place(L.edge, root, rim, rim > 0 and top + 4 or 0, K.HUD_EDGE, rim > 0 and h - 8 or h)
    L.label:SetText(D.TypeInfo(L.meter).short)
    local labelW = math.max(K.HUD_LABEL_W, S.Round(S.TextWidth(L.label, root)) + 4)
    local x = rim + K.HUD_EDGE + K.HUD_PAD
    Kit.Place(L.label, root, x, top + math.floor((h - K.LABEL) / 2), labelW, K.LABEL + 2)
    x = x + labelW + K.HUD_GAP
    Kit.Place(L.rank, root, x, top + math.floor((h - K.HUD_RANK) / 2), K.HUD_RANK_W, K.HUD_RANK + 2)
    x = x + K.HUD_RANK_W + K.HUD_GAP
    -- the figure takes the width its text needs at the right, the line the room between
    local k = Kit.U(root, 1)
    L.big:ClearAllPoints()
    L.big:SetPoint("RIGHT", root, "RIGHT", -(rim + K.HUD_PAD) * k, mid * k)
    if L.big.SetWidth then L.big:SetWidth(0) end
    L.bar:ClearAllPoints()
    L.bar:SetPoint("LEFT", root, "LEFT", x * k, mid * k)
    L.bar:SetPoint("RIGHT", L.big, "LEFT", -K.HUD_GAP * k, 0)
    L.bar:SetHeight(K.HUD_BAR_H * k)
    L.track:ClearAllPoints()
    L.track:SetAllPoints(L.bar)
end

Paint.hud = function(win, L, res, list, _, own)
    local info = res.type
    if L.meter ~= win.cfg.meter then Lay.hud(win, L) end
    if own then
        local data = list[own]
        L.rank:SetText("#" .. own)
        local max, value = win:BarValues(res, data)
        L.bar:SetMinMaxValues(0, max)
        L.bar:SetValue(value)
        local ramp = S.RampOf(data.class)
        if L.ramp ~= ramp then
            L.ramp = ramp
            L.bar:SetStatusBarColor(ramp[2][1], ramp[2][2], ramp[2][3], 1)
        end
        if info.deaths then
            L.big:SetText("")
        else
            local _, main = win:Figures(info, data)
            L.big:SetFormattedText("%s", D.FigureText(info, main))
        end
    else
        L.rank:SetText("-")
        L.bar:SetMinMaxValues(0, 1)
        L.bar:SetValue(0)
        L.big:SetText("")
    end
end

-- ---- what the window calls ---------------------------------------------------------------------------------------------------

-- Brings the window's look up (building it the first time) and lays it out for the window's width. Every look but the HUD line
-- keeps the window's box; the HUD line puts it down.
function M.Layout(win)
    local st = State(win)
    local look = win:MinLook()
    st.look = look
    local L = st.looks[look]
    if not L then
        L = Build[look](win, st)
        st.looks[look] = L
    end
    for name, other in pairs(st.looks) do other.root:SetShown(name == look) end
    st.frame:Show()
    win:ShowChrome(look ~= "hud")
    Lay[look](win, L)
    if win.data then M.Paint(win, win.data) end
end

-- The full window is back: the look is down and the box is up.
function M.Leave(win)
    local st = win.mini
    if not st then return end
    st.frame:Hide()
    win:ShowChrome(true)
end

-- Draws the player's own data from a read (`res`, MeterData.lua's answer) in the window's look.
function M.Paint(win, res)
    local st = win.mini
    local L = st and st.looks[st.look]
    if not L then return end
    local list = res.ok and not res.note and res.rows or nil
    local n = list and #list or 0
    local own
    if list then
        for i, r in ipairs(list) do
            if r.mine then own = i break end
        end
    end
    Paint[st.look](win, L, res, list, n, own)
end
