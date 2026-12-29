-- Forever STUwave: Meters, the pick list
-- FS.MeterMenu: the one small menu the meter windows open under their meter name and their segment text (and nothing else
-- uses). Our own frame in the chat terminal's look: near black ground, a one pixel violet edge, small spaced section heads,
-- items in 11 px mono, the picked item inverted (dark text on cyan), rules between groups. Plain frames only.
--
--   FS.MeterMenu.Open(anchor, items)   items = { { text, header = true }, { rule = true }, { text, selected, onClick } ... }
--   An item with a `value` shows it at the right in cyan. With `again` (a function that answers the items anew) a pick keeps the
--   menu open and draws it again, so a setting can be stepped through with clicks.
--   FS.MeterMenu.Close(), .IsOpen(), .Items(), .Choose(i)
--   A list longer than LAY.MOST lines scrolls with the wheel; a thumb on the right shows where it stands.
--   FS.MeterMenu.Ask({ text, accept, cancel, initial, onAccept })   a question in the middle of the screen; with `initial` (a text)
--   it has a box to type in and onAccept gets what was typed. Enter accepts, Escape closes.
--
-- It is built the first time it opens, so a session that never opens a menu has no frame of it. A click anywhere else, Escape
-- or opening the same anchor again closes it; picking an item closes it first and then runs the item's onClick.

local _, FS = ...

local Theme, Kit = FS.Theme, FS.ControlKit
if not (Theme and Kit and type(_G.CreateFrame) == "function") then return end

local Menu = {}
FS.MeterMenu = Menu

-- Physical pixels of the mockup.
local LAY = { W = 176, MAX_W = 380, CHAR = 7, PAD = 3, ITEM_H = 18, HEAD_H = 16, RULE_H = 7, TEXT = 11, HEAD = 9, TEXT_X = 8, EDGE = 1, GAP = 2,
    MOST = 28, WHEEL = 3, THUMB = 3, ASK_W = 300, ASK_PAD = 14, ASK_TEXT = 30, BOX_H = 22, BTN_W = 100, BTN_H = 20 }

local INK = { 0.027, 0.012, 0.102, 1 }
local DARK = { 0.027, 0.012, 0.102 }
local TEXT = { 0.914, 0.886, 1 }

local frame, catcher
local wide = LAY.W      -- the open menu's width: LAY.W, or what its longest line needs
local rows = {}
local items, anchor, top = {}, nil, 0      -- top: how many lines are scrolled off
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
        if Menu.IsOpen() then Menu.Fill(it.again(), true) end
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
    frame:EnableMouseWheel(true)
    frame:SetScript("OnMouseWheel", function(_, delta) Menu.Scroll(delta > 0 and -LAY.WHEEL or LAY.WHEEL) end)
    frame:Hide()
    frame.ground = Kit.Rect(frame, 0, 0, LAY.W, 10, INK, 1, "BACKGROUND", -7)
    local edge = Theme.COLOR_BORDER
    frame.edge = {
        Kit.Rect(frame, 0, 0, LAY.W, 1, edge, 1, "BORDER", 1), Kit.Rect(frame, 0, 0, LAY.W, 1, edge, 1, "BORDER", 1),
        Kit.Rect(frame, 0, 0, 1, 10, edge, 1, "BORDER", 1), Kit.Rect(frame, 0, 0, 1, 10, edge, 1, "BORDER", 1),
    }
    frame.thumb = Kit.Rect(frame, 0, 0, LAY.THUMB, 10, Kit.HOT, 0.9, "OVERLAY", 2)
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
    row.index = i      -- the item it shows (Fill moves it when the list scrolls)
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
        Kit.Recolor(row.value, it.selected and DARK or Kit.HOT)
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
    local row = Row(1)
    for _, it in ipairs(list) do
        if it.text and not it.header then
            local need = TextWidth(row.label, it.text) + 2 * LAY.TEXT_X + 2 * LAY.EDGE
            if it.value then need = need + TextWidth(row.value, it.value) + 2 * LAY.TEXT_X end
            w = math.max(w, need)
        end
    end
    return math.min(w, LAY.MAX_W)
end

function Menu.Scroll(by)
    if not Menu.IsOpen() or #items <= LAY.MOST then return end
    top = top + by
    Menu.Fill(items, true)
end

-- Draws `list` and sizes the menu to it (keep: at the place it is scrolled to).
function Menu.Fill(list, keep)
    items = list
    wide = WidthFor(list)
    top = keep and math.max(0, math.min(top, #list - LAY.MOST)) or 0
    local shown = math.min(#list, LAY.MOST)
    local y = LAY.PAD + LAY.EDGE
    for i = 1, shown do
        local row = Row(i)
        row.index = top + i
        y = y + Seat(row, list[top + i], y)
    end
    for i = shown + 1, #rows do rows[i].item = nil; rows[i]:Hide() end
    local total = y + LAY.PAD + LAY.EDGE
    frame.thumb:SetShown(#list > shown)
    if #list > shown then
        local track = total - 2 * LAY.EDGE
        local h = math.max(12, math.floor(track * shown / #list))
        Kit.Place(frame.thumb, frame, wide - LAY.EDGE - LAY.THUMB, LAY.EDGE + math.floor((track - h) * top / (#list - shown)), LAY.THUMB, h)
    end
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

-------------------------------------------------------------------------------
-- A question
-------------------------------------------------------------------------------

local ask

local function PaintButton(b, hot, down)
    local c = b.color
    b.fill:SetColorTexture(c[1], c[2], c[3], down and 0.45 or hot and 0.25 or 0.08)
end

local function AskButton(color, onClick)
    local b = _G.CreateFrame("Button", nil, ask)
    b.color = color
    b.fill = Kit.Rect(b, 0, 0, LAY.BTN_W, LAY.BTN_H, color, 0.08, "BACKGROUND", 1)
    for _, e in ipairs({ { 0, 0, LAY.BTN_W, 1 }, { 0, LAY.BTN_H - 1, LAY.BTN_W, 1 }, { 0, 0, 1, LAY.BTN_H }, { LAY.BTN_W - 1, 0, 1, LAY.BTN_H } }) do
        Kit.Rect(b, e[1], e[2], e[3], e[4], color, 1, "BORDER", 1)
    end
    b.label = Kit.Label(b, "", LAY.TEXT, TEXT)
    b.label:ClearAllPoints()
    b.label:SetPoint("CENTER", b, "CENTER", 0, 0)
    b:SetScript("OnEnter", function(self) PaintButton(self, true) end)
    b:SetScript("OnLeave", function(self) PaintButton(self) end)
    b:SetScript("OnMouseDown", function(self) PaintButton(self, true, true) end)
    b:SetScript("OnMouseUp", function(self) PaintButton(self, true) end)
    b:SetScript("OnClick", onClick)
    return b
end

local function Accept()
    local q = ask.q
    if not q then return end
    local typed = q.initial and (ask.box:GetText() or ""):match("^%s*(.-)%s*$") or nil
    ask:Hide()
    if q.onAccept then q.onAccept(typed) end
end

local function BuildAsk()
    if ask then return end
    ask = _G.CreateFrame("Frame", "ForeverSTUwaveMeterAsk", _G.UIParent)
    Menu.ask = ask
    ask:SetFrameStrata("FULLSCREEN_DIALOG")
    ask:EnableMouse(true)
    ask:Hide()
    Theme.AddPanelChrome(ask, { fillColor = INK, accent = Kit.HOT, bg = false })
    ask.text = Kit.Label(ask, "", LAY.TEXT, TEXT)
    ask.text:SetJustifyH("CENTER")
    if ask.text.SetWordWrap then ask.text:SetWordWrap(true) end
    local box = _G.CreateFrame("EditBox", nil, ask)
    ask.box = box
    Kit.Rect(box, 0, 0, LAY.ASK_W - 2 * LAY.ASK_PAD, LAY.BOX_H, Theme.COLOR_BAR_TRACK, 1, "BACKGROUND", 1)
    Kit.Rect(box, 0, LAY.BOX_H - 1, LAY.ASK_W - 2 * LAY.ASK_PAD, 1, Kit.HOT, 1, "BORDER", 1)
    box:SetAutoFocus(false)
    box:SetMaxLetters(60)
    box:SetTextInsets(Kit.U(box, 6), Kit.U(box, 6), 0, 0)
    box:SetScript("OnEnterPressed", Accept)
    box:SetScript("OnEscapePressed", function() ask:Hide() end)
    ask.yes = AskButton(Kit.HOT, Accept)
    ask.no = AskButton(Theme.COLOR_BORDER, function() ask:Hide() end)
    ask:SetScript("OnHide", function()
        ask.q = nil
        box:ClearFocus()
    end)
    if type(_G.UISpecialFrames) == "table" then table.insert(_G.UISpecialFrames, "ForeverSTUwaveMeterAsk") end
end

function Menu.Ask(q)
    Menu.Close()
    BuildAsk()
    local w, inner = LAY.ASK_W, LAY.ASK_W - 2 * LAY.ASK_PAD
    local y = LAY.ASK_PAD
    ask.text:SetText(q.text)
    Kit.Place(ask.text, ask, LAY.ASK_PAD, y, inner, LAY.ASK_TEXT)
    y = y + LAY.ASK_TEXT + 6
    ask.box:SetShown(q.initial ~= nil)
    if q.initial then
        Theme.SetFontChecked(ask.box, Theme.FONT_MONO, Kit.U(ask.box, LAY.TEXT + 1), "")
        ask.box:SetTextColor(Kit.HOT[1], Kit.HOT[2], Kit.HOT[3], 1)
        Kit.Place(ask.box, ask, LAY.ASK_PAD, y, inner, LAY.BOX_H)
        y = y + LAY.BOX_H + 10
    end
    ask.yes.label:SetText(q.accept or "OK")
    ask.no.label:SetText(q.cancel or "Cancel")
    Kit.Place(ask.yes, ask, w / 2 - LAY.BTN_W - 6, y, LAY.BTN_W, LAY.BTN_H)
    Kit.Place(ask.no, ask, w / 2 + 6, y, LAY.BTN_W, LAY.BTN_H)
    PaintButton(ask.yes)
    PaintButton(ask.no)
    y = y + LAY.BTN_H + LAY.ASK_PAD
    ask:SetSize(Kit.U(ask, w), Kit.U(ask, y))
    ask:ClearAllPoints()
    ask:SetPoint("CENTER", _G.UIParent, "CENTER", 0, Kit.U(ask, 120))
    ask.q = q
    ask:Show()
    if q.initial then
        ask.box:SetText(q.initial)
        ask.box:SetFocus()
        ask.box:HighlightText()
    end
end
