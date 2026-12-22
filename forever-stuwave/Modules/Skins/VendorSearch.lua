-- Forever STUwave: vendor search
-- A search box over the vendor's item grid (MerchantFrame, Merchant tab). While it holds text a results panel of our own covers
-- the grid and the stock pager: the vendor's items whose name holds the text (case ignored, plain find), ten to a page in the
-- stock rows' places, with a pager of its own. Empty text, the Buyback tab or closing the vendor puts the stock grid back.
--
-- A result card is our own Button carrying the fields the stock item button carries (its ID is the vendor index, price,
-- extendedCost, name, link, texture, count, showNonrefundablePrompt), and its clicks, modified clicks and tooltip call the stock
-- MerchantItemButton_OnClick, MerchantItemButton_OnModifiedClick and MerchantItemButton_OnEnter with it, so buying, the high
-- price and token confirms, the stack split, links and dressing up are the vendor's own. Nothing of Blizzard's is hooked, moved
-- or written apart from what those stock functions write themselves; the merchant calls are not protected.

local _, FS = ...

local Theme, Kit, Char, PanelSkins = FS.Theme, FS.ControlKit, FS.CharacterSkin, FS.PanelSkins
if not (Theme and Kit and Char and Char.Box and Char.PaintBox and PanelSkins) then return end

local VS = { PER_PAGE = 10, page = 1, matches = {}, cards = {} }
FS.VendorSearch = VS

local C = {
    violet = Theme.COLOR_BORDER, cyan = Kit.HOT, muted = Theme.COLOR_MUTED,
    ink = Theme.COLOR_CTRL_INK, text = Theme.COLOR_CTRL_TEXT or { 0.914, 0.886, 1 },
    dim = Theme.COLOR_CTRL_DIM or { 0.294, 0.165, 0.525 }, red = { 1, 0.267, 0.267 },
}

local function Label(parent, px, color)
    local fs = parent:CreateFontString(nil, "OVERLAY")
    if Theme.ApplyMono then pcall(Theme.ApplyMono, fs, px) else fs:SetFontObject("GameFontHighlightSmall") end
    fs:SetTextColor(color[1], color[2], color[3], 1)
    return fs
end

-- Every vendor index whose name holds `text`.
function VS.Find(text)
    local out = {}
    local needle = type(text) == "string" and text:lower():gsub("^%s+", ""):gsub("%s+$", "") or ""
    if needle == "" then return out end
    local count = type(GetMerchantNumItems) == "function" and GetMerchantNumItems() or 0
    for i = 1, count do
        local name
        local api = _G.C_MerchantFrame
        if api and type(api.GetItemInfo) == "function" then
            local ok, info = pcall(api.GetItemInfo, i)
            name = ok and type(info) == "table" and info.name or nil
        elseif type(GetMerchantItemInfo) == "function" then
            name = GetMerchantItemInfo(i)
        end
        if type(name) == "string" and name:lower():find(needle, 1, true) then out[#out + 1] = i end
    end
    return out
end

local function Info(index)
    local api = _G.C_MerchantFrame
    if api and type(api.GetItemInfo) == "function" then
        local ok, info = pcall(api.GetItemInfo, index)
        if ok and type(info) == "table" then return info end
    end
    if type(GetMerchantItemInfo) == "function" then
        local name, texture, price, stackCount, numAvailable, isPurchasable, isUsable, hasExtendedCost = GetMerchantItemInfo(index)
        if name then
            return { name = name, texture = texture, price = price, stackCount = stackCount, numAvailable = numAvailable,
                isPurchasable = isPurchasable, isUsable = isUsable, hasExtendedCost = hasExtendedCost }
        end
    end
end

local function PriceText(index, info)
    local parts = {}
    if info.price and info.price > 0 and type(GetCoinTextureString) == "function" then parts[#parts + 1] = GetCoinTextureString(info.price) end
    if info.hasExtendedCost and type(GetMerchantItemCostInfo) == "function" and type(GetMerchantItemCostItem) == "function" then
        for i = 1, (GetMerchantItemCostInfo(index) or 0) do
            local texture, value = GetMerchantItemCostItem(index, i)
            if texture and value then parts[#parts + 1] = value .. " |T" .. texture .. ":0|t" end
        end
    end
    return table.concat(parts, "  ")
end

local function PaintCard(card)
    Char.PaintBox(card.box, C.ink, 1, card.hover and C.cyan or C.dim, 1, 1)
end

local function FillCard(card, index)
    local info = index and Info(index)
    if not info then card:Hide(); return end
    card:SetID(index)
    card.hasItem = true
    card.name, card.texture = info.name, info.texture
    card.link = type(GetMerchantItemLink) == "function" and GetMerchantItemLink(index) or nil
    card.count = info.stackCount
    card.price = (info.price and info.price > 0) and info.price or nil
    card.extendedCost = info.hasExtendedCost and true or nil
    local api = _G.C_MerchantFrame
    card.showNonrefundablePrompt = api and type(api.IsMerchantItemRefundable) == "function"
        and not api.IsMerchantItemRefundable(index) or nil
    card.icon:SetTexture(info.texture)
    if info.isUsable == false then card.icon:SetVertexColor(C.red[1], C.red[2], C.red[3]) else card.icon:SetVertexColor(1, 1, 1) end
    local r, g, b = C.text[1], C.text[2], C.text[3]
    local quality = card.link and type(C_Item) == "table" and C_Item.GetItemInfo and select(3, C_Item.GetItemInfo(card.link))
    if quality and type(C_Item.GetItemQualityColor) == "function" then r, g, b = C_Item.GetItemQualityColor(quality) end
    card.label:SetText(info.name)
    card.label:SetTextColor(r, g, b, 1)
    card.stack:SetText((info.stackCount or 1) > 1 and info.stackCount or "")
    card.cost:SetText(PriceText(index, info))
    PaintCard(card)
    card:Show()
end

local function MakeCard(i)
    local row = _G["MerchantItem" .. i]
    local card = CreateFrame("Button", nil, VS.panel)
    card:SetAllPoints(row)
    card:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    card:RegisterForDrag("LeftButton")
    local ref = card:CreateTexture(nil, "BACKGROUND", nil, -8)
    ref:SetPoint("TOPLEFT", card, "TOPLEFT", -3, 3)
    ref:SetPoint("BOTTOMRIGHT", card, "BOTTOMRIGHT", 0, -3)
    card.box = Char.Box(card, "BORDER", ref)
    card.icon = card:CreateTexture(nil, "ARTWORK")
    card.icon:SetSize(37, 37)
    card.icon:SetPoint("TOPLEFT", card, "TOPLEFT", 0, 0)
    card.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
    card.stack = Label(card, 10, C.text)
    card.stack:SetPoint("BOTTOMRIGHT", card.icon, "BOTTOMRIGHT", -1, 1)
    card.label = Label(card, 11, C.text)
    card.label:SetPoint("TOPLEFT", card.icon, "TOPRIGHT", 6, 0)
    card.label:SetPoint("RIGHT", card, "RIGHT", -2, 0)
    card.label:SetJustifyH("LEFT")
    card.label:SetJustifyV("TOP")
    card.label:SetHeight(28)
    card.cost = Label(card, 11, C.text)
    card.cost:SetPoint("BOTTOMLEFT", card.icon, "BOTTOMRIGHT", 6, 0)
    card:SetScript("OnClick", function(self, button)
        if type(IsModifiedClick) == "function" and IsModifiedClick() and type(MerchantItemButton_OnModifiedClick) == "function" then
            MerchantItemButton_OnModifiedClick(self, button)
        elseif type(MerchantItemButton_OnClick) == "function" then
            MerchantItemButton_OnClick(self, button)
        end
    end)
    card:SetScript("OnDragStart", function(self)
        if type(MerchantItemButton_OnClick) == "function" then MerchantItemButton_OnClick(self, "LeftButton") end
    end)
    card:SetScript("OnEnter", function(self)
        self.hover = true
        PaintCard(self)
        if type(MerchantItemButton_OnEnter) == "function" then MerchantItemButton_OnEnter(self) end
    end)
    card:SetScript("OnLeave", function(self)
        self.hover = false
        PaintCard(self)
        if GameTooltip then GameTooltip:Hide() end
        if type(ResetCursor) == "function" then ResetCursor() end
    end)
    -- the stock split frame hands the chosen count back to its owner (MerchantItemButton_OnLoad's SplitStack)
    card.SplitStack = function(self, split)
        if (self.extendedCost or self.showNonrefundablePrompt) and type(MerchantFrame_ConfirmExtendedItemCost) == "function" then
            MerchantFrame_ConfirmExtendedItemCost(self, split)
        elseif split and split > 0 then
            BuyMerchantItem(self:GetID(), split)
        end
    end
    card:Hide()
    return card
end

local function PagerKey(text)
    local b = CreateFrame("Button", nil, VS.panel)
    b:SetSize(26, 22)
    b.box = Char.Box(b, "BORDER")
    b.text = Label(b, 12, C.cyan)
    b.text:SetPoint("CENTER")
    b.text:SetText(text)
    b:SetScript("OnEnter", function(self) self.hover = true; VS.PaintPager() end)
    b:SetScript("OnLeave", function(self) self.hover = false; VS.PaintPager() end)
    return b
end

function VS.PaintPager()
    local pages = math.max(1, math.ceil(#VS.matches / VS.PER_PAGE))
    for _, spec in ipairs({ { VS.prev, VS.page > 1 }, { VS.next, VS.page < pages } }) do
        local b, on = spec[1], spec[2]
        b:SetEnabled(on)
        Char.PaintBox(b.box, C.ink, 1, on and (b.hover and C.cyan or C.violet) or C.dim, 1, 1)
        b.text:SetTextColor((on and C.cyan or C.dim)[1], (on and C.cyan or C.dim)[2], (on and C.cyan or C.dim)[3], 1)
    end
    if #VS.matches == 0 then
        VS.status:SetText("No matches")
    else
        local first = (VS.page - 1) * VS.PER_PAGE + 1
        VS.status:SetText(("%d-%d of %d"):format(first, math.min(first + VS.PER_PAGE - 1, #VS.matches), #VS.matches))
    end
end

-- Shows the stock grid or our results for the box's text, the Merchant tab only.
function VS.Refresh()
    local frame = _G.MerchantFrame
    if not (VS.box and frame) then return end
    local merchantTab = frame.selectedTab == nil or frame.selectedTab == 1
    VS.box:SetShown(merchantTab)
    local text = VS.box:GetText() or ""
    local searching = merchantTab and text:gsub("%s", "") ~= ""
    VS.hint:SetShown(text == "" and not VS.box:HasFocus())
    VS.clear:SetShown(text ~= "")
    if not searching then VS.panel:Hide(); return end
    VS.matches = VS.Find(text)
    local pages = math.max(1, math.ceil(#VS.matches / VS.PER_PAGE))
    if VS.page > pages then VS.page = pages end
    for i, card in ipairs(VS.cards) do FillCard(card, VS.matches[(VS.page - 1) * VS.PER_PAGE + i]) end
    VS.PaintPager()
    VS.panel:Show()
end

function VS.Build()
    local frame = _G.MerchantFrame
    if VS.box or not (frame and _G.MerchantItem1 and _G.MerchantItem2 and _G.MerchantNextPageButton) then return end

    local box = CreateFrame("EditBox", nil, frame)
    box:SetAutoFocus(false)
    box:SetHeight(20)
    box:SetPoint("BOTTOMLEFT", _G.MerchantItem1, "TOPLEFT", -3, 10)
    box:SetPoint("RIGHT", _G.MerchantItem2, "RIGHT", 0, 0)
    box:SetFrameLevel(frame:GetFrameLevel() + 20)
    box:SetTextInsets(8, 22, 0, 0)
    box:SetMaxLetters(60)
    if Theme.ApplyMono then pcall(Theme.ApplyMono, box, 11) else box:SetFontObject("ChatFontNormal") end
    box:SetTextColor(C.text[1], C.text[2], C.text[3], 1)
    box.box = Char.Box(box, "BACKGROUND")
    VS.box = box
    local function PaintBox()
        Char.PaintBox(box.box, C.ink, 1, (box:HasFocus() or box.hover) and C.cyan or C.violet, 1, 1)
    end
    VS.hint = Label(box, 11, C.muted)
    VS.hint:SetPoint("LEFT", box, "LEFT", 8, 0)
    VS.hint:SetText("Search")
    local clear = CreateFrame("Button", nil, box)
    clear:SetSize(18, 18)
    clear:SetPoint("RIGHT", box, "RIGHT", -2, 0)
    clear.text = Label(clear, 12, C.muted)
    clear.text:SetPoint("CENTER")
    clear.text:SetText("x")
    clear:SetScript("OnEnter", function() clear.text:SetTextColor(C.cyan[1], C.cyan[2], C.cyan[3], 1) end)
    clear:SetScript("OnLeave", function() clear.text:SetTextColor(C.muted[1], C.muted[2], C.muted[3], 1) end)
    clear:SetScript("OnClick", function() box:SetText(""); box:ClearFocus(); VS.page = 1; VS.Refresh() end)
    VS.clear = clear
    box:SetScript("OnTextChanged", function(_, user) if user then VS.page = 1 end; VS.Refresh() end)
    box:SetScript("OnEscapePressed", function(self) self:SetText(""); self:ClearFocus() end)
    box:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
    box:SetScript("OnEditFocusGained", function() PaintBox(); VS.Refresh() end)
    box:SetScript("OnEditFocusLost", function() PaintBox(); VS.Refresh() end)
    box:SetScript("OnEnter", function() box.hover = true; PaintBox() end)
    box:SetScript("OnLeave", function() box.hover = false; PaintBox() end)
    -- our own frame hides with the vendor: a new visit starts with the stock grid
    box:SetScript("OnHide", function(self) self:SetText(""); self:ClearFocus(); VS.page = 1 end)
    PaintBox()

    local panel = CreateFrame("Frame", nil, frame)
    panel:SetPoint("TOPLEFT", _G.MerchantItem1, "TOPLEFT", -6, 6)
    panel:SetPoint("RIGHT", _G.MerchantItem2, "RIGHT", 3, 0)
    panel:SetPoint("BOTTOM", _G.MerchantNextPageButton, "BOTTOM", 0, -4)
    panel:SetFrameLevel(frame:GetFrameLevel() + 15)
    panel:EnableMouse(true)
    panel:EnableMouseWheel(true)
    local fill = panel:CreateTexture(nil, "BACKGROUND", nil, -8)
    fill:SetAllPoints(panel)
    fill:SetColorTexture(C.ink[1], C.ink[2], C.ink[3], 1)
    panel:Hide()
    VS.panel = panel
    for i = 1, VS.PER_PAGE do
        if not _G["MerchantItem" .. i] then break end
        VS.cards[i] = MakeCard(i)
    end
    VS.prev, VS.next = PagerKey("<"), PagerKey(">")
    VS.prev:SetPoint("CENTER", _G.MerchantPrevPageButton or panel, "CENTER", 0, 0)
    VS.next:SetPoint("CENTER", _G.MerchantNextPageButton, "CENTER", 0, 0)
    VS.prev:SetScript("OnClick", function() VS.page = math.max(1, VS.page - 1); VS.Refresh() end)
    VS.next:SetScript("OnClick", function() VS.page = VS.page + 1; VS.Refresh() end)
    panel:SetScript("OnMouseWheel", function(_, delta)
        local pages = math.max(1, math.ceil(#VS.matches / VS.PER_PAGE))
        VS.page = math.min(pages, math.max(1, VS.page - delta))
        VS.Refresh()
    end)
    VS.status = Label(panel, 12, C.muted)
    VS.status:SetPoint("BOTTOM", panel, "BOTTOM", 0, 10)

    -- the vendor's own refresh (a purchase, a tab change, the item data arriving) refreshes the results too
    if type(hooksecurefunc) == "function" and type(_G.MerchantFrame_Update) == "function" then
        hooksecurefunc("MerchantFrame_Update", function() VS.Refresh() end)
    end
    VS.Refresh()
end

local events = CreateFrame("Frame")
events:RegisterEvent("MERCHANT_SHOW")
events:RegisterEvent("GET_ITEM_INFO_RECEIVED")
events:SetScript("OnEvent", function(_, event)
    if event == "MERCHANT_SHOW" then
        local MS = FS.ModuleSwitch
        if MS and MS.On and not MS.On("m.skins") then return end
        local ok, err = pcall(VS.Build)
        if not ok and FS.LogDegradeOnce then FS.LogDegradeOnce("vendorsearch", "Vendor search: " .. tostring(err)) end
        if VS.box then VS.Refresh() end
    elseif VS.panel and VS.panel:IsShown() then
        VS.Refresh()
    end
end)
