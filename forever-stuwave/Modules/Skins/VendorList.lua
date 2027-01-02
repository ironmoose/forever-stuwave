-- Forever STUwave: vendor list
-- The vendor's Merchant tab as one scrolling list (mockups/vendor-list-2026-12-22.html, approved): a search box, filter chips
-- with counts (All, Usable, Recipes, Gear, Food, and Hide known), a sort header (Type groups the list under headers, Name and
-- Price sort it flat), rows of 22 UI units with markers, and prices with the per item cost of a stack and how many the purse
-- buys. Setting `vendor.list` (Window skins, default on, read each time a vendor opens); off, the stock grid shows as before.
--
-- The Buyback tab is the same list without the search row and the sort header: what was sold, the last sale first, as cards on
-- a shelf of the twelve places the game keeps, the free ones outlined.
--
-- The list is a panel of our own over the stock grid and pager, on both tabs. A row
-- is our own Button carrying the fields the stock item button carries (its ID is the vendor index, price, extendedCost, name,
-- link, texture, count, showNonrefundablePrompt), and its clicks, modified clicks, drag, stack split and tooltip call the stock
-- MerchantItemButton_OnClick, MerchantItemButton_OnModifiedClick and MerchantItemButton_OnEnter with it, so buying, the high price
-- and token confirms, the stack split, links and dressing up are the vendor's own. Nothing of Blizzard's is hooked but the
-- MerchantFrame_Update post-hook; the merchant calls are not protected.
--
-- Markers: KNOWN (the tooltip's "Already known" line, dimmed), SKILL n (a recipe the game marks unusable, n from its red
-- requirement line), CAN'T USE (anything else the game marks unusable; the icon is tinted red like the stock slot), an upgrade
-- for the spec scored by the loot advice (FS.LootAdvice.ForLink: +n%, or EMPTY), an upgrade for another spec (its name and +n%,
-- amber), xN for a stack. Types come from C_Item.GetItemInfoInstant: recipe class 9, weapons 2 and armor 4 with an equip slot,
-- consumable 0 subclass 5 for food and drink (UNVERIFIED on this client), trade goods 7 and reagents 5, the rest Other.

local _, FS = ...

local Theme, Kit, Char = FS.Theme, FS.ControlKit, FS.CharacterSkin
if not (Theme and Kit and Char and Char.Box and Char.PaintBox) then return end

local VL = { ROW_H = 22, rowH = 22, HEAD_H = 16, FOOT_H = 18, TOP = 46, offset = 0, sort = "type", desc = false, chip = "all", hideKnown = false,
    entries = {}, items = {}, rows = {}, cache = {} }
FS.VendorList = VL
FS.VendorSearch = VL -- the search box this grew from

VL.SETTING = { key = "vendor.list", default = true, label = "Vendor list",
    tip = "The vendor as one scrolling list with search, filters, sorting, markers (known, can't use, upgrades) and per item "
        .. "prices. Off: the game's pages of ten." }
-- the sort is kept: "type" (sections), "name", "price" or "none" (the vendor's own order, no sections), plus the direction
VL.SORT_KEY, VL.DESC_KEY = "vendor.listSort", "vendor.listDesc"
if FS.Config and FS.Config.RegisterDefault then
    FS.Config.RegisterDefault(VL.SETTING.key, VL.SETTING.default)
    FS.Config.RegisterDefault(VL.SORT_KEY, "type")
    FS.Config.RegisterDefault(VL.DESC_KEY, false)
end

local SORTS = { type = true, name = true, price = true, none = true }

function VL.LoadSort()
    local cfg = FS.Config
    if not (cfg and type(cfg.Get) == "function") then return end
    local ok, v = pcall(cfg.Get, VL.SORT_KEY)
    if ok and SORTS[v] then VL.sort = v end
    local ok2, d = pcall(cfg.Get, VL.DESC_KEY)
    if ok2 then VL.desc = d == true end
end

function VL.SaveSort()
    local cfg = FS.Config
    if not (cfg and type(cfg.Set) == "function") then return end
    pcall(cfg.Set, VL.SORT_KEY, VL.sort)
    pcall(cfg.Set, VL.DESC_KEY, VL.desc)
end

-- A header click: a new column sorts up; the same column again reverses. TYPE goes sections up, sections down, then
-- off (the vendor's own order with no sections), then sections again.
function VL.ClickSort(key)
    if key == "type" then
        if VL.sort == "type" and not VL.desc then VL.desc = true
        elseif VL.sort == "type" then VL.sort, VL.desc = "none", false
        else VL.sort, VL.desc = "type", false end
    elseif VL.sort == key then
        VL.desc = not VL.desc
    else
        VL.sort, VL.desc = key, false
    end
    VL.offset = 0
    VL.SaveSort()
    VL.Refresh()
end

local C = {
    violet = Theme.COLOR_BORDER, cyan = Kit.HOT, muted = Theme.COLOR_MUTED, amber = Theme.COLOR_AMBER or { 1, 0.714, 0.282 },
    ink = Theme.COLOR_CTRL_INK, band = Theme.COLOR_CTRL_BAND or { 0.102, 0.051, 0.173 },
    text = Theme.COLOR_CTRL_TEXT or { 0.914, 0.886, 1 }, dim = Theme.COLOR_CTRL_DIM or { 0.294, 0.165, 0.525 },
    red = { 1, 0.267, 0.267 },
}

-- The game's own class filter (MerchantFrame.FilterDropdown, under the search row): the list shows every class's items by
-- default and the "My class" toggle puts the class filter back.
function VL.ClassOnly()
    return type(GetMerchantFilter) == "function" and _G.LE_LOOT_FILTER_ALL ~= nil and GetMerchantFilter() ~= _G.LE_LOOT_FILTER_ALL
end

function VL.SetClassOnly(on)
    if type(SetMerchantFilter) ~= "function" or not (_G.LE_LOOT_FILTER_ALL and _G.LE_LOOT_FILTER_CLASS) then return end
    SetMerchantFilter(on and _G.LE_LOOT_FILTER_CLASS or _G.LE_LOOT_FILTER_ALL)
    local frame = _G.MerchantFrame
    if frame then frame.page = 1 end
    local dd = frame and frame.FilterDropdown
    if dd and type(dd.Update) == "function" then pcall(dd.Update, dd) end
    VL.cache = {}
    if type(MerchantFrame_Update) == "function" then MerchantFrame_Update() end
end

VL.CHIPS = { { key = "all", label = "All" }, { key = "usable", label = "Usable" }, { key = "recipe", label = "Recipes" },
    { key = "gear", label = "Gear" }, { key = "food", label = "Food" }, { key = "reagent", label = "Reagents" } }
VL.GROUPS = { recipe = { order = 1, label = "RECIPES" }, gear = { order = 2, label = "GEAR" },
    food = { order = 3, label = "FOOD & DRINK" }, reagent = { order = 4, label = "REAGENTS" }, other = { order = 5, label = "OTHER" } }

local function Enabled()
    local cfg = FS.Config
    if not (cfg and type(cfg.Get) == "function") then return true end
    local ok, v = pcall(cfg.Get, VL.SETTING.key)
    return not (ok and v == false)
end

local function Label(parent, px, color)
    local fs = parent:CreateFontString(nil, "OVERLAY")
    if Theme.ApplyMono then pcall(Theme.ApplyMono, fs, px) else fs:SetFontObject("GameFontHighlightSmall") end
    fs:SetTextColor(color[1], color[2], color[3], 1)
    fs:SetWordWrap(false)
    return fs
end

local function Tint(fs, color) fs:SetTextColor(color[1], color[2], color[3], 1) end

-------------------------------------------------------------------------------
-- Reading the vendor
-------------------------------------------------------------------------------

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

local function Kind(link)
    local api = _G.C_Item
    if not (link and api and type(api.GetItemInfoInstant) == "function") then return "other" end
    local ok, _, _, _, loc, _, class, sub = pcall(api.GetItemInfoInstant, link)
    if not ok then return "other" end
    if class == 9 then return "recipe" end
    if (class == 2 or class == 4) and type(loc) == "string" and loc ~= "" and loc ~= "INVTYPE_NON_EQUIP_IGNORE" then return "gear" end
    if class == 0 and sub == 5 then return "food" end
    if class == 7 or class == 5 then return "reagent" end
    return "other"
end

-- The red requirement lines say why an item is locked: "Requires Level 70" -> LVL 70, a skill "(190)" -> SKILL 190,
-- "Classes: ..." -> CLASS.
local function Reason(text)
    local lvl = _G.ITEM_MIN_LEVEL and _G.ITEM_MIN_LEVEL:gsub("%%d", "(%%d+)")
    local n = lvl and tonumber(text:match(lvl))
    if n then return "LVL " .. n end
    n = tonumber(text:match("%((%d+)%)"))
    if n then return "SKILL " .. n end
    local classes = _G.ITEM_CLASSES_ALLOWED and _G.ITEM_CLASSES_ALLOWED:gsub("%%s", "")
    if classes and classes ~= "" and text:find(classes, 1, true) then return "CLASS" end
end

-- Reads the merchant tooltip's lines: "Already known", and the first red requirement line's reason.
local function TooltipFacts(index)
    local api = _G.C_TooltipInfo
    if not (api and type(api.GetMerchantItem) == "function") then return false, nil end
    local ok, data = pcall(api.GetMerchantItem, index)
    if not (ok and type(data) == "table" and type(data.lines) == "table") then return false, nil end
    local knownText, known, skill = _G.ITEM_SPELL_KNOWN, false, nil
    for _, line in ipairs(data.lines) do
        local text = type(line.leftText) == "string" and line.leftText or nil
        if text then
            if knownText and text == knownText then known = true end
            local c = line.leftColor
            local red = type(c) == "table" and type(c.r) == "number" and c.r > 0.9 and (c.g or 1) < 0.3
            if red and not skill then skill = Reason(text) end
        end
    end
    return known, skill
end

local function Advice(link)
    local LA = FS.LootAdvice
    if not (LA and type(LA.ForLink) == "function") then return nil end
    return LA.ForLink(link)
end

-- One item's facts, cached for the visit (the cache is dropped when the vendor, the bags or the gear change).
function VL.Item(index)
    local hit = VL.cache[index]
    if hit then return hit end
    local info = Info(index)
    if not info or not info.name then return nil end
    local link = type(GetMerchantItemLink) == "function" and GetMerchantItemLink(index) or nil
    local it = { index = index, info = info, name = info.name, link = link, kind = Kind(link),
        price = (info.price and info.price > 0) and info.price or 0, stack = info.stackCount or 1 }
    local known, skill = TooltipFacts(index)
    it.known = known
    if info.isUsable == false then
        it.cant = true
        it.marker = skill or "CAN'T USE"
        it.markerColor = C.red
    elseif known then
        it.marker, it.markerColor = "KNOWN", C.muted
    elseif it.kind == "gear" and link then
        local adv = Advice(link)
        if adv and adv.pick == "need" then
            it.marker = adv.up and adv.up > 0 and ("+" .. adv.up .. "%") or (adv.text == "EMPTY SLOT" and "EMPTY" or "UP")
            it.markerColor = C.cyan
        elseif adv and adv.altName then
            it.marker = adv.altName:upper():sub(1, 6) .. ((adv.altUp or 0) > 0 and (" +" .. adv.altUp .. "%") or "")
            it.markerColor = C.amber
        end
    end
    if not it.marker and it.stack > 1 then it.marker, it.markerColor = "x" .. it.stack, C.muted end
    local q = link and _G.C_Item and type(_G.C_Item.GetItemInfo) == "function" and select(3, _G.C_Item.GetItemInfo(link))
    it.quality = q
    it.key = index
    VL.cache[index] = it
    return it
end

-- One sold item, in the shape of VL.Item; its key is its buyback slot, negative, so it is never taken for the vendor's own.
function VL.SoldItem(slot)
    local hit = VL.cache[-slot]
    if hit then return hit end
    if type(GetBuybackItemInfo) ~= "function" then return nil end
    local name, texture, price, count, _, usable = GetBuybackItemInfo(slot)
    if not name then return nil end
    local link = type(GetBuybackItemLink) == "function" and GetBuybackItemLink(slot) or nil
    local it = { key = -slot, index = slot, sold = true, info = { name = name, texture = texture }, name = name, link = link,
        price = price or 0, stack = count or 1, cant = usable == false }
    if it.stack > 1 then it.marker, it.markerColor = "x" .. it.stack, C.muted end
    it.quality = link and _G.C_Item and type(_G.C_Item.GetItemInfo) == "function" and select(3, _G.C_Item.GetItemInfo(link))
    VL.cache[-slot] = it
    return it
end

-- The Buyback tab's entries: the last sale first (the game adds to the end), then the free places.
function VL.BuildSold()
    local entries, items = { { group = "RECENTLY SOLD" } }, {}
    for slot = type(GetNumBuybackItems) == "function" and GetNumBuybackItems() or 0, 1, -1 do
        local it = VL.SoldItem(slot)
        if it then items[#items + 1] = it; entries[#entries + 1] = { item = it } end
    end
    VL.total = math.max(_G.BUYBACK_ITEMS_PER_PAGE or 12, #items)
    for _ = #items + 1, VL.total do entries[#entries + 1] = { free = true } end
    VL.entries, VL.items = entries, items
    return entries
end

local function Matches(it, chip, needle)
    if VL.hideKnown and it.known then return false end
    if needle ~= "" and not it.name:lower():find(needle, 1, true) then return false end
    if chip == "usable" then return not it.cant end
    if chip == "all" then return true end
    return it.kind == chip
end

-- Every vendor index whose name holds `text` (the search alone).
function VL.Find(text)
    local out = {}
    local needle = type(text) == "string" and text:lower():gsub("^%s+", ""):gsub("%s+$", "") or ""
    local count = type(GetMerchantNumItems) == "function" and GetMerchantNumItems() or 0
    for i = 1, count do
        local it = VL.Item(i)
        if it and (needle == "" or it.name:lower():find(needle, 1, true)) then out[#out + 1] = i end
    end
    return out
end

-- Builds VL.entries (group headers and items in display order) and VL.counts per chip.
function VL.Build()
    local needle = VL.box and (VL.box:GetText() or ""):lower():gsub("^%s+", ""):gsub("%s+$", "") or ""
    local count = type(GetMerchantNumItems) == "function" and GetMerchantNumItems() or 0
    local items, counts, total = {}, {}, 0
    for _, chip in ipairs(VL.CHIPS) do counts[chip.key] = 0 end
    for i = 1, count do
        local it = VL.Item(i)
        if it then
            total = total + 1
            for _, chip in ipairs(VL.CHIPS) do if Matches(it, chip.key, needle) then counts[chip.key] = counts[chip.key] + 1 end end
            if Matches(it, VL.chip, needle) then items[#items + 1] = it end
        end
    end
    local desc = VL.desc
    if VL.sort == "name" then
        table.sort(items, function(a, b) if desc then return a.name > b.name end return a.name < b.name end)
    elseif VL.sort == "price" then
        table.sort(items, function(a, b)
            if a.price ~= b.price then if desc then return a.price > b.price end return a.price < b.price end
            return a.index < b.index
        end)
    elseif VL.sort == "type" then
        table.sort(items, function(a, b)
            local ga, gb = VL.GROUPS[a.kind].order, VL.GROUPS[b.kind].order
            if ga ~= gb then if desc then return ga > gb end return ga < gb end
            return a.index < b.index
        end)
    end
    local entries, last = {}, nil
    for _, it in ipairs(items) do
        if VL.sort == "type" and it.kind ~= last then
            entries[#entries + 1] = { group = VL.GROUPS[it.kind].label }
            last = it.kind
        end
        entries[#entries + 1] = { item = it }
    end
    VL.entries, VL.items, VL.counts, VL.total = entries, items, counts, total
    return entries
end

-------------------------------------------------------------------------------
-- Drawing
-------------------------------------------------------------------------------

-- An amount with the coin art. The client keeps the function in C_CurrencyInfo; the bare global is only there with the
-- old fallbacks loaded.
local function Coins(amount)
    local api = _G.C_CurrencyInfo
    local fn = api and api.GetCoinTextureString or _G.GetCoinTextureString
    if type(fn) == "function" then return fn(amount, 10) end
    return math.floor(amount / 10000) .. "g " .. math.floor(amount / 100) % 100 .. "s " .. amount % 100 .. "c"
end

local function PriceLines(it)
    local main, parts = "", {}
    if it.price > 0 then parts[#parts + 1] = Coins(it.price) end
    if it.info.hasExtendedCost and type(GetMerchantItemCostInfo) == "function" and type(GetMerchantItemCostItem) == "function" then
        for i = 1, (GetMerchantItemCostInfo(it.index) or 0) do
            local texture, value = GetMerchantItemCostItem(it.index, i)
            if texture and value then parts[#parts + 1] = value .. " |T" .. texture .. ":0|t" end
        end
    end
    main = table.concat(parts, " ")
    local small, short = {}, false
    if it.price > 0 then
        local each = it.stack > 1 and math.floor(it.price / it.stack + 0.5) or 0
        if each > 0 then small[#small + 1] = Coins(each) .. " ea" end   -- under half a copper says nothing
        local money = type(GetMoney) == "function" and GetMoney() or 0
        local n = math.floor(money / it.price)
        short = n < 1
        if short or not it.sold then small[#small + 1] = short and "can't afford" or ("afford " .. (n > 99 and "99+" or n)) end
    end
    return main, table.concat(small, " · "), short
end

-- A long name is cut before it runs into the price; the tooltip has it whole.
local function FitName(row)
    row.label:SetWidth(0)
    local width = row:GetWidth() or 0
    if width <= 0 then return end
    local taken = VL.rowH + 13 + math.max(row.cost:GetStringWidth(), row.small:GetStringWidth())
    if row.pill:IsShown() then taken = taken + row.pill:GetStringWidth() + 10 end
    local room = math.max(20, width - taken)
    if row.label:GetStringWidth() > room then row.label:SetWidth(room) end
end

local function PaintRow(row)
    if VL.sold then
        Char.PaintBox(row.box, C.band, 0.6, row.hover and C.cyan or C.dim, 1, 1)
        return
    end
    Char.PaintBox(row.box, row.odd and C.band or C.ink, row.odd and 0.5 or 0, row.hover and C.cyan or C.ink, row.hover and 1 or 0, 1)
end

-- A row is about to show another item: a stack count being picked for it, or its item held on the cursor, would buy the new one.
local function LetGo(row)
    local split, frame = _G.StackSplitFrame, _G.MerchantFrame
    if split and split.owner == row and split:IsShown() then split:Hide() end
    if frame and (frame.extendedCost == row or frame.highPrice == row) then
        if type(_G.ClearCursor) == "function" then _G.ClearCursor() end
        frame.extendedCost, frame.highPrice = nil, nil
    end
end

local function FillRow(row, entry, odd)
    if row.entry and row.entry.item and not (entry and entry.item and entry.item.key == row.entry.item.key) then LetGo(row) end
    row.entry = entry
    if not entry then row:Hide(); return end
    row:Show()
    if entry.group then
        row:EnableMouse(false)
        row.icon:Hide(); row.label:Hide(); row.pill:Hide(); row.pillBox.fill:Hide(); row.cost:Hide(); row.small:Hide()
        for _, t in ipairs(row.pillBox.edges) do t:Hide() end
        row.group:SetText(entry.group); row.group:Show(); row.rule:Show()
        row.hover, row.odd = false, false
        Char.PaintBox(row.box, C.ink, 0, C.ink, 0, 1)
        Char.PaintBox(row.well, C.ink, 0, C.ink, 0, 1)
        return
    end
    if entry.free then
        row:EnableMouse(false)   -- an item dropped here falls to the panel, which sells it
        row.icon:Hide(); row.label:Hide(); row.pill:Hide(); row.pillBox.fill:Hide(); row.cost:Hide(); row.small:Hide()
        for _, t in ipairs(row.pillBox.edges) do t:Hide() end
        row.group:Hide(); row.rule:Hide()
        row.hover, row.odd = false, false
        Char.PaintBox(row.box, C.band, 0.2, C.dim, 0.45, 1)
        Char.PaintBox(row.well, C.ink, 0.6, C.dim, 0.45, 1)
        return
    end
    local it = entry.item
    Char.PaintBox(row.well, C.ink, 0, C.ink, 0, 1)
    row:EnableMouse(true)
    row.group:Hide(); row.rule:Hide()
    row:SetID(it.index)
    row.hasItem, row.name, row.texture, row.link, row.count = true, it.name, it.info.texture, it.link, it.stack
    row.price = it.price > 0 and it.price or nil
    row.extendedCost = it.info.hasExtendedCost and true or nil
    local api = _G.C_MerchantFrame
    row.showNonrefundablePrompt = not it.sold and api and type(api.IsMerchantItemRefundable) == "function"
        and not api.IsMerchantItemRefundable(it.index) or nil
    row.icon:SetTexture(it.info.texture)
    row.icon:Show()
    if it.cant then row.icon:SetVertexColor(C.red[1], C.red[2], C.red[3]) else row.icon:SetVertexColor(1, 1, 1) end
    row.icon:SetAlpha(it.known and 0.45 or 1)
    local r, g, b = C.text[1], C.text[2], C.text[3]
    if it.quality and _G.C_Item and type(_G.C_Item.GetItemQualityColor) == "function" then
        r, g, b = _G.C_Item.GetItemQualityColor(it.quality)
    end
    row.label:SetText(it.name)
    row.label:SetTextColor(r, g, b, it.known and 0.45 or 1)
    row.label:Show()
    if it.marker then
        row.pill:SetText(it.marker)
        Tint(row.pill, it.markerColor)
        row.pill:Show()
        Char.PaintBox(row.pillBox, C.ink, 0, it.markerColor, 1, 1)
        row.pillBox.fill:Show()
        for _, t in ipairs(row.pillBox.edges) do t:Show() end
    else
        row.pill:Hide(); row.pillBox.fill:Hide()
        for _, t in ipairs(row.pillBox.edges) do t:Hide() end
    end
    local main, small, short = PriceLines(it)
    row.cost:SetText(main); row.cost:Show()
    row.small:SetText(small); row.small:Show()
    Tint(row.small, short and C.red or C.muted)
    FitName(row)
    row.odd = odd
    PaintRow(row)
end

-- An item dragged from the bags and let go over the list sells, as over the game's own window.
local function SellHeld()
    if not (VL.panel and type(_G.CursorHasItem) == "function" and _G.CursorHasItem()) then return end
    if VL.sold then
        -- the stock click would buy back on this tab; this is the call it makes to sell on the other
        if type(_G.PickupMerchantItem) == "function" then _G.PickupMerchantItem(0) end
    elseif type(MerchantItemButton_OnClick) == "function" then
        MerchantItemButton_OnClick(VL.panel, "LeftButton")
    end
end

local function MakeRow()
    local row = CreateFrame("Button", nil, VL.list)
    row:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    row:RegisterForDrag("LeftButton")
    local ref = row:CreateTexture(nil, "BACKGROUND", nil, -8)
    ref:SetAllPoints(row)
    row.box = Char.Box(row, "BACKGROUND", ref)
    row.icon = row:CreateTexture(nil, "ARTWORK")
    row.icon:SetPoint("LEFT", row, "LEFT", 3, 0)
    row.well = Char.Box(row, "BORDER", row.icon)
    row.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93)
    row.cost = Label(row, 10, C.text)
    row.cost:SetPoint("TOPRIGHT", row, "TOPRIGHT", -6, -2)
    row.cost:SetJustifyH("RIGHT")
    row.small = Label(row, 8, C.muted)
    row.small:SetPoint("BOTTOMRIGHT", row, "BOTTOMRIGHT", -6, 2)
    row.small:SetJustifyH("RIGHT")
    row.label = Label(row, 10, C.text)
    row.label:SetPoint("LEFT", row.icon, "RIGHT", 6, 0)
    row.label:SetJustifyH("LEFT")
    row.label:SetWordWrap(false)
    row.pill = Label(row, 8, C.muted)
    row.pill:SetPoint("LEFT", row.label, "RIGHT", 7, 0)
    local pref = row:CreateTexture(nil, "BACKGROUND", nil, -7)
    pref:SetPoint("TOPLEFT", row.pill, "TOPLEFT", -3, 2)
    pref:SetPoint("BOTTOMRIGHT", row.pill, "BOTTOMRIGHT", 3, -2)
    row.pillBox = Char.Box(row, "BORDER", pref)
    row.group = Label(row, 9, C.violet)
    row.group:SetPoint("LEFT", row, "LEFT", 4, -3)
    row.rule = row:CreateTexture(nil, "ARTWORK")
    row.rule:SetColorTexture(C.dim[1], C.dim[2], C.dim[3], 1)
    row.rule:SetHeight(1)
    row.rule:SetPoint("LEFT", row.group, "RIGHT", 6, 0)
    row.rule:SetPoint("RIGHT", row, "RIGHT", -4, 0)
    row:SetScript("OnClick", function(self, button)
        if not self.entry or not self.entry.item then return end
        if type(IsModifiedClick) == "function" and IsModifiedClick() and type(MerchantItemButton_OnModifiedClick) == "function" then
            MerchantItemButton_OnModifiedClick(self, button)
        elseif type(MerchantItemButton_OnClick) == "function" then
            MerchantItemButton_OnClick(self, button)
        end
    end)
    row:SetScript("OnDragStart", function(self)
        if self.entry and self.entry.item and type(MerchantItemButton_OnClick) == "function" then MerchantItemButton_OnClick(self, "LeftButton") end
    end)
    row:SetScript("OnEnter", function(self)
        if not (self.entry and self.entry.item) then return end
        self.hover = true
        PaintRow(self)
        if type(MerchantItemButton_OnEnter) == "function" then MerchantItemButton_OnEnter(self) end
    end)
    row:SetScript("OnReceiveDrag", SellHeld)
    row:SetScript("OnHide", LetGo)
    row:SetScript("OnLeave", function(self)
        self.hover = false
        if self.entry and self.entry.item then PaintRow(self) end
        if GameTooltip then GameTooltip:Hide() end
        -- the vendor window sets the buy cursor every frame while this is set
        if _G.MerchantFrame then _G.MerchantFrame.itemHover = nil end
        if type(ResetCursor) == "function" then ResetCursor() end
    end)
    -- the stock split frame hands the chosen count back to its owner (MerchantItemButton_OnLoad's SplitStack)
    row.SplitStack = function(self, split)
        if (self.extendedCost or self.showNonrefundablePrompt) and type(MerchantFrame_ConfirmExtendedItemCost) == "function" then
            MerchantFrame_ConfirmExtendedItemCost(self, split)
        elseif split and split > 0 then
            BuyMerchantItem(self:GetID(), split)
        end
    end
    row:Hide()
    return row
end

-- How many rows fit the list; rows are made as needed.
local function Fit()
    local h = VL.list and VL.list:GetHeight() or 0
    -- the shelf of the Buyback tab shares the height out between its heading and its places
    local rowH = VL.ROW_H
    if VL.sold and h > 0 then rowH = math.max(rowH, math.min(30, math.floor(h / #VL.entries))) end
    VL.rowH = rowH
    local n = math.max(1, math.floor((h > 0 and h or rowH * 11) / rowH))
    for i = #VL.rows + 1, n do VL.rows[i] = MakeRow() end
    for i, row in ipairs(VL.rows) do
        if row.rowH ~= rowH or row.sold ~= VL.sold then
            row.rowH, row.sold = rowH, VL.sold
            row:SetHeight(VL.sold and rowH - 3 or rowH)
            local side = VL.sold and rowH - 9 or rowH - 4
            row.icon:SetSize(side, side)
            row:SetPoint("TOPLEFT", VL.list, "TOPLEFT", VL.sold and 3 or 0, -(i - 1) * rowH)
            row:SetPoint("RIGHT", VL.list, "RIGHT", VL.sold and -3 or -6, 0)
        end
    end
    VL.fit = n
    return n
end

local function PaintChip(chip)
    local on
    if chip.toggle == "class" then on = VL.ClassOnly()
    elseif chip.toggle then on = VL.hideKnown
    else on = VL.chip == chip.key end
    Char.PaintBox(chip.box, C.ink, 1, on and C.cyan or (chip.hover and C.violet or C.dim), 1, 1)
    Tint(chip.text, on and C.cyan or C.muted)
end

local function PaintHeader()
    for _, h in ipairs(VL.heads) do
        local on = VL.sort == h.key
        h.text:SetText(h.label .. (on and (VL.desc and " ^" or " v") or ""))
        Tint(h.text, on and C.cyan or (h.hover and C.text or C.muted))
    end
end

-- The chips keep to the width of the list: closer together when they run over, and without their counts if that is not enough.
local FITS = { { pad = 10, gap = 4, count = true }, { pad = 5, gap = 2, count = true }, { pad = 10, gap = 4 }, { pad = 4, gap = 2 } }
local function LayChips()
    local room = VL.chipBar:GetWidth() or 0
    for i, fit in ipairs(FITS) do
        local total, prev = 0, nil
        for _, chip in ipairs(VL.chipFrames) do
            if chip.toggle then chip.text:SetText(chip.label)
            else chip.text:SetText(chip.label .. (fit.count and (" |cff4b2a86" .. (VL.counts and VL.counts[chip.key] or 0) .. "|r") or "")) end
            local w = chip.text:GetStringWidth() + (chip.toggle and 10 or fit.pad)
            chip:SetWidth(w)
            if not chip.toggle then
                if prev then chip:SetPoint("LEFT", prev, "RIGHT", fit.gap, 0) end
                total, prev = total + w + (prev and fit.gap or 0), chip
            end
            PaintChip(chip)
        end
        if room <= 0 or total <= room or i == #FITS then return end
    end
end

function VL.Draw()
    local n = Fit()
    local max = math.max(0, #VL.entries - n)
    if VL.offset > max then VL.offset = max end
    if VL.offset < 0 then VL.offset = 0 end
    for i = 1, #VL.rows do
        local row = VL.rows[i]
        local under = row.hover and row.entry and row.entry.item and row.entry.item.key
        if i <= n then FillRow(row, VL.entries[VL.offset + i], i % 2 == 0) else row:Hide() end
        -- another item came under a mouse that did not move: its tooltip, or none
        local now = i <= n and row.entry and row.entry.item and row.entry.item.key
        if under and now ~= under then row:GetScript(now and "OnEnter" or "OnLeave")(row) end
    end
    -- the thumb: the shown share of the list, at the offset
    local h = VL.list:GetHeight() or 0
    if #VL.entries > n and h > 0 then
        local th = math.max(12, h * n / #VL.entries)
        VL.thumb:SetHeight(th)
        VL.thumb:ClearAllPoints()
        VL.thumb:SetPoint("TOPRIGHT", VL.list, "TOPRIGHT", 0, -(h - th) * VL.offset / max)
        VL.thumb:Show(); VL.rail:Show()
    else
        VL.thumb:Hide(); VL.rail:Hide()
    end
    LayChips()
    PaintHeader()
    VL.status:SetText(#VL.items .. " / " .. (VL.total or 0))
    VL.hint:SetShown((VL.box:GetText() or "") == "" and not VL.box:HasFocus())
    VL.clear:SetShown((VL.box:GetText() or "") ~= "")
end

-- Seats the list for its tab: Buyback has no search row and no header, and runs down to the purse where the repair row was.
local function Seat(sold)
    if VL.sold == sold then return end
    VL.sold, VL.offset = sold, 0
    VL.headLine:SetShown(not sold)
    for _, h in ipairs(VL.heads) do h:SetShown(not sold) end
    VL.list:SetPoint("TOPLEFT", VL.panel, "TOPLEFT", 3, sold and -5 or -(VL.TOP + VL.HEAD_H + 3))
    if sold then VL.panel:SetPoint("BOTTOM", _G.MerchantFrame, "BOTTOM", 0, 29)
    else VL.panel:SetPoint("BOTTOM", _G.MerchantNextPageButton, "BOTTOM", 0, -4) end
end

-- Shows the list (or the stock grid) for the vendor as it is now.
function VL.Refresh()
    local frame = _G.MerchantFrame
    if not (VL.panel and frame) then return end
    local sold = frame.selectedTab == 2
    local on = VL.on and (frame.selectedTab == nil or frame.selectedTab == 1 or sold)
    local search = on and not sold
    VL.panel:SetShown(on)
    VL.box:SetShown(search)
    VL.chipBar:SetShown(search)
    VL.toggleBar:SetShown(search)
    if not on then return end
    Seat(sold)
    if sold then VL.BuildSold() else VL.Build() end
    VL.Draw()
end

function VL.Scroll(delta)
    VL.offset = VL.offset - delta * 3
    VL.Draw()
end

local function Chip(parent, def)
    local b = CreateFrame("Button", nil, parent)
    b:SetHeight(16)
    b.key, b.label, b.toggle = def.key, def.label, def.toggle
    b.box = Char.Box(b, "BACKGROUND")
    b.text = Label(b, 9, C.muted)
    b.text:SetPoint("CENTER")
    b:SetScript("OnEnter", function(self) self.hover = true; PaintChip(self) end)
    b:SetScript("OnLeave", function(self) self.hover = false; PaintChip(self) end)
    b:SetScript("OnClick", function(self)
        if self.toggle == "class" then VL.SetClassOnly(not VL.ClassOnly())
        elseif self.toggle then VL.hideKnown = not VL.hideKnown
        else VL.chip = self.key end
        VL.offset = 0
        VL.Refresh()
    end)
    return b
end

function VL.Make()
    local frame = _G.MerchantFrame
    if VL.panel or not (frame and _G.MerchantItem1 and _G.MerchantItem2 and _G.MerchantNextPageButton) then return end
    local level = frame:GetFrameLevel() + 15

    -- search box and chips in the stock gap between the title bar and the grid
    local box = CreateFrame("EditBox", nil, frame)
    box:SetAutoFocus(false)
    box:SetHeight(18)
    box:SetPoint("BOTTOMLEFT", _G.MerchantItem1, "TOPLEFT", -3, 24)
    box:SetPoint("RIGHT", _G.MerchantItem2, "RIGHT", -146, 0)
    box:SetFrameLevel(level + 5)
    box:SetTextInsets(8, 22, 0, 0)
    box:SetMaxLetters(60)
    if Theme.ApplyMono then pcall(Theme.ApplyMono, box, 10) else box:SetFontObject("ChatFontNormal") end
    box:SetTextColor(C.text[1], C.text[2], C.text[3], 1)
    box.box = Char.Box(box, "BACKGROUND")
    VL.box = box
    local function PaintSearch() Char.PaintBox(box.box, C.ink, 1, (box:HasFocus() or box.hover) and C.cyan or C.violet, 1, 1) end
    VL.hint = Label(box, 10, C.muted)
    VL.hint:SetPoint("LEFT", box, "LEFT", 8, 0)
    VL.hint:SetText("Search")
    local clear = CreateFrame("Button", nil, box)
    clear:SetSize(16, 16)
    clear:SetPoint("RIGHT", box, "RIGHT", -2, 0)
    clear.text = Label(clear, 10, C.muted)
    clear.text:SetPoint("CENTER")
    clear.text:SetText("x")
    clear:SetScript("OnEnter", function() Tint(clear.text, C.cyan) end)
    clear:SetScript("OnLeave", function() Tint(clear.text, C.muted) end)
    clear:SetScript("OnClick", function() box:SetText(""); box:ClearFocus(); VL.offset = 0; VL.Refresh() end)
    VL.clear = clear
    box:SetScript("OnTextChanged", function(_, user) if user then VL.offset = 0 end; VL.Refresh() end)
    box:SetScript("OnEscapePressed", function(self) self:SetText(""); self:ClearFocus() end)
    box:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
    box:SetScript("OnEditFocusGained", function() PaintSearch(); VL.Refresh() end)
    box:SetScript("OnEditFocusLost", function() PaintSearch(); VL.Refresh() end)
    box:SetScript("OnEnter", function() box.hover = true; PaintSearch() end)
    box:SetScript("OnLeave", function() box.hover = false; PaintSearch() end)
    PaintSearch()

    local chipBar = CreateFrame("Frame", nil, frame)
    chipBar:SetHeight(16)
    chipBar:SetPoint("BOTTOMLEFT", _G.MerchantItem1, "TOPLEFT", -3, 4)
    chipBar:SetPoint("RIGHT", _G.MerchantItem2, "RIGHT", 0, 0)
    chipBar:SetFrameLevel(level + 5)
    VL.chipBar = chipBar
    VL.chipFrames = {}
    local prev
    for i, d in ipairs(VL.CHIPS) do
        local chip = Chip(chipBar, d)
        if prev then chip:SetPoint("LEFT", prev, "RIGHT", 4, 0) else chip:SetPoint("LEFT", chipBar, "LEFT", 0, 0) end
        VL.chipFrames[i], prev = chip, chip
    end
    -- the two toggles sit right of the search box, the right one flush with the list
    local toggleBar = CreateFrame("Frame", nil, frame)
    toggleBar:SetFrameLevel(level + 5)
    toggleBar:SetAllPoints(box)
    VL.toggleBar = toggleBar
    local mine = Chip(toggleBar, { key = "class", label = "My class", toggle = "class" })
    mine:SetHeight(18)
    mine:SetPoint("RIGHT", _G.MerchantItem2, "RIGHT", 0, 0)
    mine:SetPoint("TOP", box, "TOP", 0, 0)
    local known = Chip(toggleBar, { key = "known", label = "Hide known", toggle = true })
    known:SetHeight(18)
    known:SetPoint("RIGHT", mine, "LEFT", -4, 0)
    VL.chipFrames[#VL.chipFrames + 1] = known
    VL.chipFrames[#VL.chipFrames + 1] = mine

    -- the panel over the stock grid and pager
    local panel = CreateFrame("Frame", nil, frame)
    -- the panel runs up behind the search row and the chips, so the stock filter dropdown there is covered too
    panel:SetPoint("TOPLEFT", _G.MerchantItem1, "TOPLEFT", -6, VL.TOP)
    panel:SetPoint("RIGHT", _G.MerchantItem2, "RIGHT", 3, 0)
    panel:SetPoint("BOTTOM", _G.MerchantNextPageButton, "BOTTOM", 0, -4)
    panel:SetFrameLevel(level)
    panel:EnableMouse(true)
    panel:EnableMouseWheel(true)
    panel:SetScript("OnReceiveDrag", SellHeld)
    panel:SetScript("OnMouseUp", SellHeld)
    panel:SetScript("OnMouseWheel", function(_, delta) VL.Scroll(delta) end)
    local fill = panel:CreateTexture(nil, "BACKGROUND", nil, -8)
    fill:SetAllPoints(panel)
    fill:SetColorTexture(C.ink[1], C.ink[2], C.ink[3], 1)
    VL.panel = panel

    VL.heads = {}
    local headLine = panel:CreateTexture(nil, "ARTWORK")
    VL.headLine = headLine
    headLine:SetColorTexture(C.dim[1], C.dim[2], C.dim[3], 1)
    headLine:SetHeight(1)
    headLine:SetPoint("TOPLEFT", panel, "TOPLEFT", 3, -(VL.TOP + VL.HEAD_H))
    headLine:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -3, -(VL.TOP + VL.HEAD_H))
    for _, def in ipairs({ { key = "type", label = "TYPE", x = 6 }, { key = "name", label = "NAME", x = 58 },
        { key = "price", label = "PRICE", right = true } }) do
        local h = CreateFrame("Button", nil, panel)
        h:SetSize(60, VL.HEAD_H)
        if def.right then h:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -8, -VL.TOP)
        else h:SetPoint("TOPLEFT", panel, "TOPLEFT", def.x, -VL.TOP) end
        h.key, h.label = def.key, def.label
        h.text = Label(h, 9, C.muted)
        if def.right then h.text:SetPoint("RIGHT", h, "RIGHT", 0, 0) else h.text:SetPoint("LEFT", h, "LEFT", 0, 0) end
        h:SetScript("OnEnter", function(self) self.hover = true; PaintHeader() end)
        h:SetScript("OnLeave", function(self) self.hover = false; PaintHeader() end)
        h:SetScript("OnClick", function(self) VL.ClickSort(self.key) end)
        VL.heads[#VL.heads + 1] = h
    end

    local list = CreateFrame("Frame", nil, panel)
    list:SetPoint("TOPLEFT", panel, "TOPLEFT", 3, -(VL.TOP + VL.HEAD_H + 3))
    list:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -3, VL.FOOT_H)
    list:SetScript("OnSizeChanged", function() if panel:IsShown() then VL.Draw() end end)
    VL.list = list
    VL.rail = list:CreateTexture(nil, "ARTWORK")
    VL.rail:SetColorTexture(C.band[1], C.band[2], C.band[3], 1)
    VL.rail:SetWidth(3)
    VL.rail:SetPoint("TOPRIGHT", list, "TOPRIGHT", 0, 0)
    VL.rail:SetPoint("BOTTOMRIGHT", list, "BOTTOMRIGHT", 0, 0)
    VL.thumb = list:CreateTexture(nil, "OVERLAY")
    VL.thumb:SetColorTexture(C.violet[1], C.violet[2], C.violet[3], 1)
    VL.thumb:SetWidth(3)

    local footLine = panel:CreateTexture(nil, "ARTWORK")
    footLine:SetColorTexture(C.dim[1], C.dim[2], C.dim[3], 1)
    footLine:SetHeight(1)
    footLine:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", 3, VL.FOOT_H)
    footLine:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -3, VL.FOOT_H)
    VL.status = Label(panel, 9, C.muted)
    VL.status:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", 6, 4)
    local help = CreateFrame("Button", nil, panel)
    help:SetSize(12, 12)
    help:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -6, 3)
    help.box = Char.Box(help, "BACKGROUND")
    Char.PaintBox(help.box, C.ink, 1, C.dim, 1, 1)
    help.text = Label(help, 9, C.cyan)
    help.text:SetPoint("CENTER")
    help.text:SetText("?")
    help:SetScript("OnEnter", function(self)
        if not GameTooltip then return end
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        if VL.sold then
            GameTooltip:SetText("Buyback")
            GameTooltip:AddLine("What you sold, the last sale first. Click an item to buy it back.", 1, 1, 1, true)
            GameTooltip:Show()
            return
        end
        GameTooltip:SetText("Vendor list")
        GameTooltip:AddLine("Right click buys. Shift click a stack to pick how many. Left drag picks an item up.", 1, 1, 1, true)
        GameTooltip:AddLine("Click NAME or PRICE to sort; again to reverse. TYPE splits the list into sections; click it again to reverse, a third time for the vendor's own order with no sections.", 1, 1, 1, true)
        GameTooltip:AddLine("The mouse wheel scrolls.", 1, 1, 1, true)
        GameTooltip:Show()
    end)
    help:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)

    -- our own frame hides with the vendor: a new visit starts clean
    panel:SetScript("OnHide", function()
        VL.cache, VL.offset = {}, 0
        if VL.box then VL.box:SetText(""); VL.box:ClearFocus() end
    end)

    if type(hooksecurefunc) == "function" and type(_G.MerchantFrame_Update) == "function" then
        hooksecurefunc("MerchantFrame_Update", function() VL.cache = {}; VL.Refresh() end)
    end
end

local events = CreateFrame("Frame")
events:RegisterEvent("MERCHANT_SHOW")
events:RegisterEvent("MERCHANT_UPDATE")
events:RegisterEvent("GET_ITEM_INFO_RECEIVED")
events:RegisterEvent("BAG_UPDATE_DELAYED")
events:RegisterEvent("PLAYER_EQUIPMENT_CHANGED")
events:RegisterEvent("PLAYER_MONEY")
events:SetScript("OnEvent", function(_, event)
    if event == "MERCHANT_SHOW" then
        local MS = FS.ModuleSwitch
        VL.on = Enabled() and not (MS and MS.On and not MS.On("m.skins"))
        if not VL.on and not VL.panel then return end
        local ok, err = pcall(VL.Make)
        if not ok and FS.LogDegradeOnce then FS.LogDegradeOnce("vendorlist", "Vendor list: " .. tostring(err)) end
        VL.cache, VL.offset = {}, 0
        VL.LoadSort()
        VL.Refresh()
        if VL.on and _G.C_Timer and type(_G.C_Timer.After) == "function" then
            _G.C_Timer.After(0, function() if VL.ClassOnly() then VL.SetClassOnly(false) end end)
        end
    elseif VL.panel and VL.panel:IsShown() then
        if event ~= "PLAYER_MONEY" then VL.cache = {} end
        -- a big vendor's items arrive one event each: one rebuild for the lot
        if not (_G.C_Timer and type(_G.C_Timer.After) == "function") then VL.Refresh() return end
        if VL.pending then return end
        VL.pending = true
        _G.C_Timer.After(0.05, function() VL.pending = nil; if VL.panel:IsShown() then VL.Refresh() end end)
    end
end)
