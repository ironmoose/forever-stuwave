-- Forever STUwave: Meters, the pick list
-- FS.MeterMenu: the one small menu the meter windows open under their meter name and their segment text (and nothing else
-- uses). Our own frame in the chat terminal's look: near black ground, a one pixel violet edge, small spaced section heads,
-- items in 11 px mono, the picked item inverted (dark text on cyan), rules between groups. Plain frames only.
--
--   FS.MeterMenu.Open(anchor, items)   items = { { text, header = true }, { rule = true }, { text, selected, onClick } ... }
--   An item with a `value` shows it at the right in cyan. With `again` (a function that answers the items anew) a pick keeps the
--   menu open and draws it again, so a setting can be stepped through with clicks.
--   FS.MeterMenu.Close(), .IsOpen(), .Items(), .Choose(i)
--
-- It is built the first time it opens, so a session that never opens a menu has no frame of it. A click anywhere else, Escape
-- or opening the same anchor again closes it; picking an item closes it first and then runs the item's onClick.

local _, FS = ...

local Theme, Kit = FS.Theme, FS.ControlKit
if not (Theme and Kit and type(_G.CreateFrame) == "function") then return end

local Menu = {}
FS.MeterMenu = Menu

-- Physical pixels of the mockup.
local LAY = { W = 176, MAX_W = 380, CHAR = 7, PAD = 3, ITEM_H = 18, HEAD_H = 16, RULE_H = 7, TEXT = 11, HEAD = 9, TEXT_X = 8, EDGE = 1, GAP = 2 }

local INK = { 0.027, 0.012, 0.102, 1 }
local DARK = { 0.027, 0.012, 0.102 }
local TEXT = { 0.914, 0.886, 1 }

local frame, catcher
local wide = LAY.W      -- the open menu's width: LAY.W, or what its longest line needs
local rows = {}
local items, anchor = {}, nil
Menu.rows = rows

function Menu.IsOpen() return frame ~= nil and frame:IsShown() and #items > 0 end
function Menu.Items() return items end

function Menu.Close()
    items, anchor = {}, nil
    if frame then frame:Hide() end
    if catcher then catcher:Hide() end
end

function Menu.Choose(i)
    local it = items[i]
    if not it or it.header or it.rule or it.disabled then return end
    if it.again then
        it.onClick()
        if Menu.IsOpen() then Menu.Fill(it.again()) end
        return
    end
    Menu.Close()
    if type(it.onClick) == "function" then it.onClick() end
end

local function Build()
    if frame then return end
    catcher = _G.CreateFrame("Button", nil, _G.UIParent)
    catcher:SetFrameStrata("FULLSCREEN")
    catcher:SetAllPoints(_G.UIParent)
    catcher:EnableMouse(true)
    catcher:RegisterForClicks("AnyDown")
    catcher:SetScript("OnClick", Menu.Close)
    catcher:Hide()

    frame = _G.CreateFrame("Frame", "ForeverSTUwaveMeterMenu", _G.UIParent)
    frame:SetFrameStrata("FULLSCREEN_DIALOG")
    frame:SetClampedToScreen(true)
    frame:EnableMouse(true)
    frame:Hide()
    frame.ground = Kit.Rect(frame, 0, 0, LAY.W, 10, INK, 1, "BACKGROUND", -7)
    local edge = Theme.COLOR_BORDER
    frame.edge = {
        Kit.Rect(frame, 0, 0, LAY.W, 1, edge, 1, "BORDER", 1), Kit.Rect(frame, 0, 0, LAY.W, 1, edge, 1, "BORDER", 1),
        Kit.Rect(frame, 0, 0, 1, 10, edge, 1, "BORDER", 1), Kit.Rect(frame, 0, 0, 1, 10, edge, 1, "BORDER", 1),
    }
    frame:SetScript("OnHide", function() items, anchor = {}, nil; if catcher then catcher:Hide() end end)
    -- Escape closes it with the other windows
    if type(_G.UISpecialFrames) == "table" then table.insert(_G.UISpecialFrames, "ForeverSTUwaveMeterMenu") end
end

local function Row(i)
    local row = rows[i]
    if row then return row end
    row = _G.CreateFrame("Button", nil, frame)
    row:RegisterForClicks("LeftButtonUp")
    row.hl = row:CreateTexture(nil, "BACKGROUND", nil, 1)
    row.hl:SetColorTexture(1, 1, 1, 1)
    row.hl:SetAllPoints(row)
    row.hl:Hide()
    row.label = Kit.Label(row, "", LAY.TEXT, TEXT)
    row.label:SetJustifyH("LEFT")
    row.value = Kit.Label(row, "", LAY.TEXT, Kit.HOT)
    row.value:SetJustifyH("RIGHT")
    row.rule = row:CreateTexture(nil, "ARTWORK")
    row.rule:SetColorTexture(Theme.COLOR_BAR_BORDER[1], Theme.COLOR_BAR_BORDER[2], Theme.COLOR_BAR_BORDER[3], 1)
    row.index = i
    row:SetScript("OnClick", function(self) Menu.Choose(self.index) end)
    row:SetScript("OnEnter", function(self) if self.item and self.item.onClick and not self.item.selected then self.hl:SetColorTexture(0.133, 0.878, 1, 0.16); self.hl:Show() end end)
    row:SetScript("OnLeave", function(self) if not (self.item and self.item.selected) then self.hl:Hide() end end)
    rows[i] = row
    return row
end

-- Seats one row from its item (a head, a rule or an entry) at y physical pixels down; returns its height.
local function Seat(row, it, y)
    row.item = it
    row:Show()
    row.label:Hide()
    row.value:SetText(it.value or "")
    row.value:SetShown(it.value ~= nil)
    row.rule:Hide()
    row.hl:Hide()
    local h = LAY.ITEM_H
    if it.rule then
        h = LAY.RULE_H
        Kit.Place(row.rule, row, LAY.EDGE + 2, math.floor(h / 2), wide - 2 * (LAY.EDGE + 2), 1)
        row.rule:Show()
    elseif it.header then
        h = LAY.HEAD_H
        row.label:SetText(it.text or "")
        row.label:Show()
        Kit.Recolor(row.label, Theme.COLOR_MUTED)
        Kit.Place(row.label, row, LAY.TEXT_X, math.floor((h - LAY.HEAD) / 2), wide - 2 * LAY.TEXT_X, LAY.HEAD + 2)
    else
        row.label:SetText(it.text or "")
        row.label:Show()
        if it.selected then
            row.hl:SetColorTexture(Kit.HOT[1], Kit.HOT[2], Kit.HOT[3], 0.95)
            row.hl:Show()
            Kit.Recolor(row.label, DARK)
        else
            Kit.Recolor(row.label, it.disabled and Theme.COLOR_CTRL_DIS or TEXT)
        end
        Kit.Place(row.label, row, LAY.TEXT_X, math.floor((h - LAY.TEXT) / 2), wide - 2 * LAY.TEXT_X, LAY.TEXT + 2)
        if it.value then
            Kit.Place(row.value, row, -LAY.TEXT_X, math.floor((h - LAY.TEXT) / 2), wide - 2 * LAY.TEXT_X, LAY.TEXT + 2, "TOPRIGHT", "TOPRIGHT")
        end
    end
    Kit.Place(row, frame, LAY.EDGE, y, wide - 2 * LAY.EDGE, h)
    return h
end

-- How wide a label's text is, in layout pixels (a label with a width set answers with the cut one, so the width comes off first).
local function TextWidth(label, text)
    label:SetText(text)
    if label.SetWidth and label.GetStringWidth then
        label:SetWidth(0)
        local w = label:GetStringWidth()
        if type(w) == "number" and not (FS.IsSecret and FS.IsSecret(w)) and w > 0 then return math.ceil(w / Kit.U(frame, 1)) + 1 end
    end
    return #text * LAY.CHAR
end

local function WidthFor(list)
    local w = LAY.W
    for i, it in ipairs(list) do
        if it.text and not it.header then
            local row = Row(i)
            local need = TextWidth(row.label, it.text) + 2 * LAY.TEXT_X + 2 * LAY.EDGE
            if it.value then need = need + TextWidth(row.value, it.value) + 2 * LAY.TEXT_X end
            w = math.max(w, need)
        end
    end
    return math.min(w, LAY.MAX_W)
end

-- Draws `list` and sizes the menu to it.
function Menu.Fill(list)
    items = list
    wide = WidthFor(list)
    local y = LAY.PAD + LAY.EDGE
    for i, it in ipairs(list) do y = y + Seat(Row(i), it, y) end
    for i = #list + 1, #rows do rows[i].item = nil; rows[i]:Hide() end
    local total = y + LAY.PAD + LAY.EDGE
    frame:SetSize(Kit.U(frame, wide), Kit.U(frame, total))
    Kit.Place(frame.ground, frame, 0, 0, wide, total)
    Kit.Move(frame.edge[1], 0, 0, wide, 1)
    Kit.Move(frame.edge[2], 0, total - 1, wide, 1)
    Kit.Move(frame.edge[3], 0, 0, 1, total)
    Kit.Move(frame.edge[4], wide - 1, 0, 1, total)
end

-- Opens the menu under `anchor` (a frame) with `items`; the same anchor again closes it.
function Menu.Open(from, list)
    if type(list) ~= "table" or #list == 0 then return end
    if Menu.IsOpen() and anchor == from then
        Menu.Close()
        return
    end
    Build()
    anchor = from
    Menu.Fill(list)
    frame:ClearAllPoints()
    local left, bottom = from.GetLeft and from:GetLeft(), from.GetBottom and from:GetBottom()
    if left and bottom then
        local gap = Kit.U(frame, LAY.GAP)
        local height = frame:GetHeight()
        -- under the anchor; above it when there is no room below
        if bottom - gap - height < 0 and from.GetTop and from:GetTop() then
            frame:SetPoint("BOTTOMLEFT", _G.UIParent, "BOTTOMLEFT", left, from:GetTop() + gap)
        else
            frame:SetPoint("TOPLEFT", _G.UIParent, "BOTTOMLEFT", left, bottom - gap)
        end
    else
        frame:SetPoint("TOPLEFT", from, "BOTTOMLEFT", 0, -Kit.U(frame, LAY.GAP))
    end
    catcher:Show()
    frame:Show()
end
