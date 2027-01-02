-- Forever STUwave: Commerce windows
-- The vendor, the bank, the stack split, the colour picker and the prompts with an edit box or a money input, restyled in place
-- from the approved COMMERCE mockup (mockups/commerce-2026-11-12.html). The window chrome, the text buttons, the tabs, the
-- dropdowns, the check boxes and the plain edit boxes already wear the shared panel and control skins (Panels.lua, Popups.lua and
-- the controls sweep); this file adds the parts that were still stock. One section per window below.
--
-- Skin only, as in Character.lua and Talents.lua: no SetScript, no SetAttribute, no reparent, no resize or re-anchor of a
-- Blizzard frame, post-hooks and alpha holds (FS.HeldArt) only, so every click, drag, tooltip and purchase flow stays stock. Names
-- are the real 12.1 tree (Blizzard_UIPanels_Game MerchantFrame.xml, BankFrame.xml, Blizzard_FrameXML StackSplitFrame.xml,
-- Blizzard_ColorPickerFrame, Blizzard_StaticPopup_Game GameDialog.xml, Blizzard_MoneyFrame); each one is feature-detected and a
-- missing frame is skipped silently.
--
-- Left out on purpose, because the mockup shows a computed display and the rule for this pass is "keep the functionality the
-- same as vanilla": the purse gauge, the repair wear strip, the receipt tape, the bank drawer gauges and manifest strip, the
-- depth chart, the totem split poles, the coin rollers, the character count pips and the colour dial.

local _, FS = ...

local Theme, HeldArt, PanelSkins, Kit, Char = FS.Theme, FS.HeldArt, FS.PanelSkins, FS.ControlKit, FS.CharacterSkin
if not (Theme and HeldArt and Kit and PanelSkins and Char and Char.Box and Char.SkinSquare and Char.PaintBox and PanelSkins.RequireExport(
    Theme.ApplyMono and Theme.StyleMoney and Theme.AddPanelChrome,
    "Commerce.lua disabled: FS.Theme, FS.HeldArt, FS.ControlKit or FS.CharacterSkin missing")) then return end

local ButtonSkins = FS.ButtonSkins
local Com = {}
FS.CommerceSkin = Com

local C = {
    violet = Theme.COLOR_BORDER, cyan = Kit.HOT, pink = Kit.ON, amber = Theme.COLOR_AMBER,
    muted = Theme.COLOR_MUTED, ink = Theme.COLOR_CTRL_INK, text = Theme.COLOR_CTRL_TEXT or { 0.914, 0.886, 1 },
    dim = Theme.COLOR_CTRL_DIM or { 0.294, 0.165, 0.525 }, row = Kit.InkBind({ 0.059, 0.031, 0.125 }, "COLOR_CTRL_INK", "COLOR_CTRL_BAND", 0.45),
    gold = Theme.COLOR_GOLD or { 1, 0.824, 0.247 }, silver = { 0.784, 0.816, 0.863 }, copper = { 0.878, 0.565, 0.353 },
}

local function Weak() return setmetatable({}, { __mode = "k" }) end
local S = { cards = Weak(), slots = Weak(), quality = Weak(), pagers = Weak(), done = {} }
Com.state = S

local Plain, Try = Kit.Plain, Kit.Try
local List = Char.List

local logged = {}
local function Step(name, fn, ...)
    local ok, err = pcall(fn, ...)
    if not ok and not logged[name] then
        logged[name] = true
        FS.LogDegradeOnce("commerce:" .. name, ("|cffff4488Forever STUwave|r: commerce skin step '%s' failed: %s"):format(name, tostring(err)))
    end
    return ok
end

local function Region(frame, key)
    return type(frame) == "table" and type(frame[key]) == "table" and frame[key] or nil
end

-- Holds every texture region of `frame` (not its sub frames), except those in `keep`.
local function HoldRegions(frame, keep)
    for _, region in ipairs(List(frame, "GetRegions")) do
        if not (keep and keep[region]) then HeldArt.Hold(region) end
    end
end

-- Style a stock label in mono and keep its colour as the stock code sets it (a quality colour, a red state).
local function Mono(fs, host, px, color)
    if type(fs) == "table" then Kit.RestyleLabel(fs, host, px, color or C.text) end
end

-------------------------------------------------------------------------------
-- Shared: an item slot, a small square button with a glyph
-------------------------------------------------------------------------------

local SLOT_ART = { "NormalTexture", "IconBorder", "IconOverlay", "IconOverlay2", "ItemSlotBackground", "Background" }
local SLOT_GLOW = { "NewItemTexture", "BattlepayItemTexture", "flash", "IconQuestTexture", "SearchOverlay" }

local function SweepSlotArt(button)
    HeldArt.HoldNormal(button)
    for _, f in ipairs(SLOT_ART) do HeldArt.Hold(button[f]) end
    for _, f in ipairs(SLOT_GLOW) do HeldArt.Hold(button[f]) end
end

local function IconOf(button)
    return Char.IconOf and Char.IconOf(button) or nil
end

-- The state of a vendor slot, read the way ItemSlotSkins asks: the quality the stock code handed SetItemButtonQuality (kept
-- here, since the button stores none), and empty when there is no icon.
local function ReadVendorSlot(button)
    local icon = IconOf(button)
    local texture = icon and Plain(Try(icon.GetTexture, icon))
    local empty = texture == nil or texture == "" or texture == 0
    return { quality = S.quality[button], empty = empty }
end

-- Skins one vendor item slot in place, the way Character.lua skins an equipment slot: the stock art held, the cut plate and ring
-- of the bags, the shared item slot layer (quality LED, glint, hover, lock), the icon seated and cropped.
local function SkinItemSlot(button, read)
    if type(button) ~= "table" or S.slots[button] then return end
    S.slots[button] = true
    SweepSlotArt(button)
    if type(Theme.AddCut2Texture) == "function" and Theme.SLICE_CUT2_BUTTON_TEXTURE then
        pcall(Theme.AddCut2Texture, button, Theme.SLICE_CUT2_BUTTON_TEXTURE, { 1, 1, 1, 1 }, "BACKGROUND", -8)
    end
    local cut = Theme.SkinCutButton or Theme.SkinButton
    if cut then pcall(cut, button, { count = button.Count }) end
    local icon = IconOf(button)
    if icon and type(icon.SetTexCoord) == "function" then pcall(icon.SetTexCoord, icon, 0.07, 0.93, 0.07, 0.93) end
    local slotSkins = FS.ItemSlotSkins
    if slotSkins and slotSkins.Decorate and slotSkins.Decorate(button, read) and slotSkins.SeatIcon and icon then
        slotSkins.SeatIcon(button, icon)
    end
    Kit.HookFunc(button, "SetNormalTexture", function() SweepSlotArt(button) end)
    Kit.HookFunc(button, "SetItemButtonQuality", function(self, quality)
        S.quality[self] = Plain(quality)
        if slotSkins and slotSkins.Refresh then slotSkins.Refresh(self) end
    end)
end

-- One cyan cell of a gw x gh px glyph grid hung from the MIDDLE of `btn` (the grid's middle on the button's), so the glyph stays
-- centred whatever size the button reports: the pixel scale is not settled when the skin is built, and an offset worked out from
-- that early size stays wrong (the bank sort glyph sat low and right).
local function MidRect(btn, gw, gh, x, y, w, h)
    local t = Kit.Rect(btn, 0, 0, w, h, C.cyan, 1, "OVERLAY", 7)
    Kit.Place(t, btn, x - math.floor(gw / 2), y - math.floor(gh / 2), w, h, "TOPLEFT", "CENTER", btn)
    return t
end

-- A chevron of cells on a small square button: held art, a ring box, the glyph tinted with the state. dir is "<" or ">".
local function ChevronSquare(btn, dir)
    if type(btn) ~= "table" then return end
    local s = Char.SkinSquare(btn, {})
    if not s then return end
    local step, rows, thick = 2, 7, 2
    local gw, gh = 3 * step + thick, rows * thick
    s.glyph = {}
    for row = 0, rows - 1 do
        local d = math.abs(row - 3)
        local x = dir == "<" and d * step or (3 - d) * step
        s.glyph[#s.glyph + 1] = MidRect(btn, gw, gh, x, row * thick, thick, thick)
    end
    S.pagers[btn] = s
    local function dim()
        local on = Kit.IsEnabled(btn)
        for _, t in ipairs(s.glyph) do t:SetAlpha(on and 1 or 0.35) end
    end
    for _, script in ipairs({ "OnEnable", "OnDisable", "OnShow", "OnEnter", "OnLeave" }) do Kit.HookScript(btn, script, dim) end
    for _, m in ipairs({ "Enable", "Disable", "SetEnabled" }) do Kit.HookFunc(btn, m, dim) end
    Char.PaintSquare(btn)
    dim()
end

-- A page key (the vendor's Prev and Next): the stock art held FIRST, then a cut-corner key PAGER px across centred on the stock
-- button, a cyan chevron of cells centred in it. Idle ink with a violet edge, hover lights the edge and glyph, disabled dims all.
-- dir is "<" or ">". The stock label beside the button stays where the stock code puts it, in mono.
local PAGER = { SIZE = 26, CUT = 5, STEP = 2, ROWS = 9, THICK = 2 }

local function PaintPager(btn)
    local s = S.pagers[btn]
    if not s then return end
    local on = Kit.IsEnabled(btn)
    local hover = on and s.state and (s.state.hover or s.state.pressed)
    local edge = not on and C.dim or (hover and C.cyan or C.violet)
    Kit.PaintPlate(s.key, C.ink, 1, edge, on and 1 or 0.6, hover and 2 or 1)
    local g = hover and C.text or C.cyan
    for _, t in ipairs(s.glyph) do
        t:SetColorTexture(g[1], g[2], g[3], 1)
        t:SetAlpha(on and 1 or 0.35)
    end
    if s.label then
        local c = not on and C.muted or (hover and C.cyan or C.text)
        Char.PinColor(s.label, c)
    end
end

local function PagerKey(btn, dir)
    if type(btn) ~= "table" or S.pagers[btn] then return end
    HeldArt.HoldButton(btn)
    local P = PAGER
    local s = { key = Kit.Plate(btn, P.CUT, P.SIZE, P.SIZE), glyph = {} }
    local h = P.SIZE / 2
    Kit.Place(s.key.fill, btn, -h, -h, P.SIZE, P.SIZE, "TOPLEFT", "CENTER", btn)
    Kit.Place(s.key.ring, btn, -h, -h, P.SIZE, P.SIZE, "TOPLEFT", "CENTER", btn)
    if s.key.ring2 then Kit.Place(s.key.ring2, btn, 1 - h, 1 - h, P.SIZE - 2, P.SIZE - 2, "TOPLEFT", "CENTER", btn) end
    local half = (P.ROWS - 1) / 2
    local gw, gh = half * P.STEP + P.THICK, P.ROWS * P.THICK
    for row = 0, P.ROWS - 1 do
        local d = math.abs(row - half)
        local cx = dir == "<" and d * P.STEP or (half - d) * P.STEP
        s.glyph[#s.glyph + 1] = MidRect(btn, gw, gh, cx, row * P.THICK, P.THICK, P.THICK)
    end
    for _, region in ipairs(List(btn, "GetRegions")) do
        if Try(region.GetObjectType, region) == "FontString" then
            Mono(region, btn, 12, C.text)
            s.label = region
        end
    end
    S.pagers[btn] = s
    s.state = Kit.Track(btn, PaintPager)
    for _, script in ipairs({ "OnEnable", "OnDisable", "OnShow" }) do Kit.HookScript(btn, script, PaintPager) end
    for _, m in ipairs({ "Enable", "Disable", "SetEnabled" }) do Kit.HookFunc(btn, m, function() PaintPager(btn) end) end
    PaintPager(btn)
end

-- A square button whose own icon is the picture (the vendor's repair keys): held art, a ring box that follows the state.
local function IconSquare(btn)
    if type(btn) ~= "table" or type(btn.Icon) ~= "table" then return end
    Char.SkinSquare(btn, { icon = btn.Icon })
    Char.PaintSquare(btn)
end

-- A dialog that has chrome of the stock kind only (a DialogBorderTemplate frame, gold edge art): the border frame and its art
-- held, our panel fill, glow and ring drawn over it, and a 3 px LED edge down the left side (cyan asks, pink is money).
S.rules = {}
S.dialogs = Weak()
S.money, S.edits, S.popups, S.filters = Weak(), Weak(), Weak(), Weak()
S.wells, S.auctionRows, S.auctionItems = Weak(), Weak(), Weak()   -- the auction house's panels, list lines and big items

local function Led(frame, color)
    local t = frame:CreateTexture(nil, "OVERLAY", nil, 6)
    t:SetColorTexture(color[1], color[2], color[3], 1)
    local rec = { t = t }
    function rec.apply()
        local u = Kit.U(frame, 1)
        t:ClearAllPoints()
        t:SetPoint("TOPLEFT", frame, "TOPLEFT", 3 * u, -9 * u)
        t:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", 3 * u, 9 * u)
        t:SetWidth(3 * u)
    end
    S.rules[#S.rules + 1] = rec
    rec.apply()
    return t
end

function Com.Dialog(frame, accent)
    if type(frame) ~= "table" or S.dialogs[frame] or type(frame.CreateTexture) ~= "function" then return false end
    S.dialogs[frame] = true
    Kit.HoldFrame(frame.Border)
    HoldRegions(frame)
    Theme.AddPanelChrome(frame, { accent = accent or C.violet, fillColor = Theme.COLOR_BG, glowAlpha = 0.35 })
    Led(frame, accent or C.cyan)
    return true
end

-------------------------------------------------------------------------------
-- The vendor (MerchantFrame)
-------------------------------------------------------------------------------

local MERCHANT_ROWS = 12
local CARD_PAD = 3

local function CardShown(card, shown)
    card.fill:SetShown(shown)
    for _, t in ipairs(card.edges) do t:SetShown(shown) end
end

local function PaintCard(row)
    local card = S.cards[row]
    if not card then return end
    local button = row.ItemButton
    local shown = type(button) ~= "table" or Try(button.IsShown, button) ~= false
    CardShown(card.box, shown)
    if not shown then return end
    local hover = card.state and card.state.hover
    Char.PaintBox(card.box, C.row, 1, hover and C.cyan or C.dim, 1, 1)
end

local function SkinVendorRow(row)
    if type(row) ~= "table" or S.cards[row] then return end
    local button = row.ItemButton
    local name = Try(row.GetName, row)
    HeldArt.Hold(row.SlotTexture)
    if type(name) == "string" then HeldArt.Hold(_G[name .. "NameFrame"]) end
    -- The card is padded out past the row: the stock slot sits flush in the row's top left corner and the price on its bottom
    -- edge, so a box on the row's own rect cuts through both. CARD_PAD UI units left, up and down (rows are 8 apart).
    local ref = row:CreateTexture(nil, "BACKGROUND", nil, -8)
    ref:SetPoint("TOPLEFT", row, "TOPLEFT", -CARD_PAD, CARD_PAD)
    ref:SetPoint("BOTTOMRIGHT", row, "BOTTOMRIGHT", 0, -CARD_PAD)
    local card = { box = Char.Box(row, "BORDER", ref) }
    S.cards[row] = card
    if type(button) == "table" then
        SkinItemSlot(button, ReadVendorSlot)
        card.state = Kit.Track(button, function() PaintCard(row) end)
        for _, m in ipairs({ "Show", "Hide", "SetShown" }) do Kit.HookFunc(button, m, function() PaintCard(row) end) end
    end
    Mono(row.Name, row, 11, C.text)
    if type(name) == "string" then Theme.StyleMoney(_G[name .. "MoneyFrame"]) end
    PaintCard(row)
end

local function SkinVendorPage(win)
    for i = 1, MERCHANT_ROWS do SkinVendorRow(_G["MerchantItem" .. i]) end
    local back = _G.MerchantBuyBackItem
    if back and not S.cards[back] then
        S.cards[back] = true
        HeldArt.Hold(back.SlotTexture)
        HeldArt.Hold(_G.MerchantBuyBackItemNameFrame)
        if type(back.ItemButton) == "table" then
            SkinItemSlot(back.ItemButton, ReadVendorSlot)
            HeldArt.Hold(Region(back.ItemButton.UndoFrame, "Arrow"))
        end
        Mono(back.Name, back, 11, C.text)
        Theme.StyleMoney(_G.MerchantBuyBackItemMoneyFrame)
    end
    for i = 1, MERCHANT_ROWS do PaintCard(_G["MerchantItem" .. i]) end
end

-- The two inset wells under the shop (the bought currencies, the money) are art-only frames: held, and a ring box of ours drawn
-- over the same rect.
local function SkinVendorFooter(win)
    for _, name in ipairs({ "MerchantExtraCurrencyInset", "MerchantExtraCurrencyBg", "MerchantMoneyInset", "MerchantMoneyBg" }) do
        Kit.HoldFrame(_G[name])
    end
    HeldArt.Hold(_G.MerchantFrameBottomLeftBorder)   -- the stock metal strip over the buyback slot
    HeldArt.Hold(_G.BuybackBG)                       -- the pale wash behind the Buyback page
    if S.done.footer then return end
    S.done.footer = true
    for _, name in ipairs({ "MerchantExtraCurrencyBg", "MerchantMoneyBg" }) do
        local ref = _G[name]
        if ref then Char.PaintBox(Char.Box(win, "OVERLAY", ref), C.ink, 1, C.violet, 1, 1) end
    end
end

local function SkinVendorButtons(win)
    for _, name in ipairs({ "MerchantSellAllJunkButton", "MerchantRepairAllButton", "MerchantRepairItemButton", "MerchantGuildBankRepairButton" }) do
        IconSquare(_G[name])
    end
    for _, spec in ipairs({ { "MerchantPrevPageButton", "<" }, { "MerchantNextPageButton", ">" } }) do
        PagerKey(_G[spec[1]], spec[2])
    end
    Mono(_G.MerchantPageText, win, 12, C.muted)
    Char.PinColor(_G.MerchantPageText, C.muted)
end

function Com.RefreshVendor()
    local win = _G.MerchantFrame
    if not win then return end
    Step("vendor.rows", SkinVendorPage, win)
    Step("vendor.footer", SkinVendorFooter, win)
    Step("vendor.buttons", SkinVendorButtons, win)
    -- the stock page change hides and shows the repair keys; the sweep is idempotent
    if PanelSkins.SweepOnShow and not S.done.sweep then
        S.done.sweep = true
        PanelSkins.SweepOnShow(win)
    end
end

local function BuildVendor()
    local win = _G.MerchantFrame
    if not win or S.done.vendor then return end
    S.done.vendor = true
    win.fsCommerceSkin = true
    Kit.HookFunc(_G, "MerchantFrame_Update", function() Kit.Later(Com.RefreshVendor) end)
    Kit.HookScript(win, "OnShow", function() Kit.Later(Com.RefreshVendor) end)
    Com.RefreshVendor()
end

-------------------------------------------------------------------------------
-- The bank (BankFrame, BankPanel)
-------------------------------------------------------------------------------
-- The slots, the money line and the window chrome are Bags.lua's. This adds what was still stock: the inset art and edge shadows
-- of the panel, the tab rail, the sort key, the money box, the purchase and lock prompts and the clean up confirmation.

C.band = Kit.InkBind({ 0.102, 0.051, 0.173 }, "COLOR_CTRL_BAND")

local function PaintBankTab(tab)
    local t = S.bankTabs[tab]
    if not t then return end
    local selected = type(tab.IsSelected) == "function" and Try(tab.IsSelected, tab) == true
    local hover = t.state and t.state.hover
    local enabled = Kit.IsEnabled(tab)
    local edge = (selected and C.pink) or (hover and C.cyan) or (enabled and C.dim) or C.dim
    Char.PaintBox(t.box, selected and C.band or C.ink, 1, edge, 1, selected and 2 or 1)
    local icon = tab.Icon
    if type(icon) == "table" and icon.SetVertexColor then
        local v = (selected or hover) and 1 or (enabled and 0.8 or 0.5)
        pcall(icon.SetVertexColor, icon, v, v, v, 1)
    end
end

S.bankTabs = Weak()

local function SkinBankTab(tab)
    if type(tab) ~= "table" or S.bankTabs[tab] then return end
    S.bankTabs[tab] = { box = Char.Box(tab) }
    local keep = {}
    for _, key in ipairs({ "Icon", "SearchOverlay" }) do if type(tab[key]) == "table" then keep[tab[key]] = true end end
    HeldArt.HoldButton(tab, keep)
    HeldArt.Hold(tab.Border)
    HeldArt.Hold(tab.SelectedTexture)
    HeldArt.Hold(tab.Background)
    S.bankTabs[tab].state = Kit.Track(tab, PaintBankTab)
    for _, m in ipairs({ "Init", "RefreshVisuals", "OnNewBankTabSelected", "SetEnabledState" }) do
        Kit.HookFunc(tab, m, function() PaintBankTab(tab) end)
    end
    PaintBankTab(tab)
end

local function SkinBankTabs(panel)
    local pool = panel.bankTabPool
    if type(pool) == "table" and type(pool.EnumerateActive) == "function" then
        pcall(function() for tab in pool:EnumerateActive() do SkinBankTab(tab) end end)
    end
    SkinBankTab(panel.PurchaseTab)
    for tab in pairs(S.bankTabs) do PaintBankTab(tab) end
end

-- The sort key: stock icon art held, a ring box, three bars and an arrow drawn over it.
local function SkinSortKey(btn)
    if type(btn) ~= "table" or S.pagers[btn] then return end
    local s = Char.SkinSquare(btn, {})
    if not s then return end
    S.pagers[btn] = s
    local function r(x, y, w, h) return MidRect(btn, 18, 12, x, y, w, h) end
    s.glyph = { r(0, 0, 10, 2), r(0, 5, 7, 2), r(0, 10, 4, 2), r(13, 0, 2, 10), r(11, 8, 2, 2), r(15, 8, 2, 2) }
    Char.PaintSquare(btn)
end

local function SkinPrompt(prompt)
    if type(prompt) ~= "table" or S.done[prompt] then return end
    S.done[prompt] = true
    HoldRegions(prompt, prompt.Background and { [prompt.Background] = true } or nil)
    Char.PaintBox(Char.Box(prompt, "OVERLAY"), C.ink, 0, C.violet, 1, 1)
    Mono(prompt.Title, prompt, 22, C.cyan)
    Char.PinColor(prompt.Title, C.cyan)
    Mono(prompt.PromptText, prompt, 14, C.text)
    Char.PinColor(prompt.PromptText, C.text)
    local cost = prompt.TabCostFrame
    if type(cost) == "table" then
        Mono(cost.TabCost, cost, 13, C.muted)
        Char.PinColor(cost.TabCost, C.muted)
        Theme.StyleMoney(cost.MoneyDisplay)
    end
end

local function SkinBankMoney(panel)
    local money = panel.MoneyFrame
    if type(money) ~= "table" or S.done.bankMoney then return end
    S.done.bankMoney = true
    if type(money.Border) == "table" then
        Kit.HoldFrame(money.Border)
        Char.PaintBox(Char.Box(money, "OVERLAY", money.Border), C.ink, 1, C.violet, 1, 1)
    end
end

local function SkinBankPanel(panel)
    Kit.HoldFrame(panel.NineSlice)
    Kit.HoldFrame(panel.EdgeShadows)
    Mono(Region(panel, "Header") and panel.Header.Text, panel, 15, C.text)
    Step("bank.money", SkinBankMoney, panel)
    Step("bank.tabs", SkinBankTabs, panel)
    Step("bank.sort", SkinSortKey, panel.AutoSortButton)
    SkinPrompt(panel.PurchasePrompt)
    SkinPrompt(panel.LockPrompt)
    if PanelSkins.SweepOnShow and not S.done.bankSweep then
        S.done.bankSweep = true
        PanelSkins.SweepOnShow(panel)
    end
end

-- The window's own row and tabs (Camelot BankFrame.xml): the bag slots and the page tabs are pooled and handed out again on
-- every refresh, so each is skinned the first time it is seen. A slot not bought yet shows a padlock of ours for the stock one.
S.bankBags = Weak()
C.short = { 1, 0.267, 0.267 }

local function ReadBankBag(button)
    local info = ReadVendorSlot(button)
    local api, loc = _G.C_Item, Try(button.GetItemLocation, button)
    if type(loc) == "table" and type(api) == "table" and type(api.DoesItemExist) == "function" and Try(api.DoesItemExist, loc) == true then
        info.quality = Plain(Try(api.GetItemQuality, loc))
    end
    return info
end

local function PaintBankBag(button)
    local lock = type(button.DisabledOverlay) == "table" and Try(button.DisabledOverlay.IsShown, button.DisabledOverlay) == true
    for _, t in ipairs(S.bankBags[button]) do t:SetShown(lock) end
    if FS.ItemSlotSkins and FS.ItemSlotSkins.Refresh then FS.ItemSlotSkins.Refresh(button) end
end

local function SkinBankBag(button)
    if not S.bankBags[button] then
        SkinItemSlot(button, ReadBankBag)
        HeldArt.Hold(button.DisabledOverlay)
        HeldArt.Hold(button.HighlightTexture)
        local glyph = {}
        -- a 12 by 14 padlock: the shackle's top and two legs, then the body
        for i, r in ipairs({ { 3, 0, 6, 2 }, { 2, 2, 2, 4 }, { 8, 2, 2, 4 }, { 0, 6, 12, 8 } }) do
            glyph[i] = MidRect(button, 12, 14, r[1], r[2], r[3], r[4])
            glyph[i]:SetColorTexture(C.muted[1], C.muted[2], C.muted[3], 0.6)
        end
        S.bankBags[button] = glyph
    end
    PaintBankBag(button)
end

local function EachActive(pool, fn)
    if type(pool) ~= "table" or type(pool.EnumerateActive) ~= "function" then return end
    for frame in pool:EnumerateActive() do fn(frame) end
end

local function SkinBankRow(win)
    Mono(win.BagText, win, 12, C.muted)
    Char.PinColor(win.BagText, C.muted)
    Mono(win.BagCost, win, 12, C.muted)
    Char.PinColor(win.BagCost, C.muted)
    -- the price keeps the game's red when the purse is short
    local price = Region(_G.BankPanel, "MoneyDisplay")
    for _, k in ipairs({ "GoldButton", "SilverButton", "CopperButton" }) do
        local coin = Region(price, k)
        local fs = coin and Region(coin, "Text")
        if fs then
            local r, g = Plain(Try(fs.GetTextColor, fs)), Plain(select(2, fs:GetTextColor()))
            local short = type(r) == "number" and type(g) == "number" and r > 0.8 and g < 0.4
            Mono(fs, coin, 12, short and C.short or C.text)
        end
    end
    EachActive(win.itemButtonBagPool, SkinBankBag)
    if Char.SkinModeTab then EachActive(win.bankPageTabPool, Char.SkinModeTab) end
end

function Com.RefreshBank()
    local win = _G.BankFrame
    if not win then return end
    HeldArt.Hold(win.Background)
    Mono(_G.BankFrameTitleText, win, 14, C.muted)
    local panel = _G.BankPanel
    if panel then Step("bank.panel", SkinBankPanel, panel) end
    Step("bank.row", SkinBankRow, win)
end

-- The clean up confirmation (BankCleanUpConfirmationPopup): a dialog with a stock border frame, a text, a check box and two
-- buttons; its buttons and check box come from the controls sweep.
local function SkinCleanUpPopup()
    local pop = _G.BankCleanUpConfirmationPopup
    if type(pop) ~= "table" or S.done.cleanup then return end
    S.done.cleanup = true
    Com.Dialog(pop, C.cyan)
    Mono(pop.Text, pop, 14, C.text)
    Char.PinColor(pop.Text, C.text)
    local box = pop.HidePopupCheckbox
    if type(box) == "table" then Mono(box.Label, box, 12, C.muted); Char.PinColor(box.Label, C.muted) end
    if PanelSkins.SweepOnShow then PanelSkins.SweepOnShow(pop) end
end

local function BuildBank()
    local win = _G.BankFrame
    if not win or S.done.bank then return end
    S.done.bank = true
    win.fsCommerceBankSkin = true
    local panel = _G.BankPanel
    if panel then
        for _, m in ipairs({ "RefreshBankTabs", "RefreshBankPanel", "SelectTab", "OnNewBankTabSelected", "SetBankType", "Reset" }) do
            Kit.HookFunc(panel, m, function() Kit.Later(Com.RefreshBank) end)
        end
        Kit.HookFunc(Region(panel, "MoneyDisplay"), "Refresh", function() Kit.Later(Com.RefreshBank) end)
        Kit.HookScript(panel, "OnShow", function() Kit.Later(Com.RefreshBank) end)
    end
    Kit.HookScript(win, "OnShow", function() Kit.Later(Com.RefreshBank) end)
    Com.RefreshBank()
    Step("bank.cleanup", SkinCleanUpPopup)
end

-------------------------------------------------------------------------------
-- Shared: a money input (gold, silver, copper boxes) and a plain edit box
-------------------------------------------------------------------------------

local COIN_KEYS = { { "gold", "gold" }, { "silver", "silver" }, { "copper", "copper" },
    { "GoldBox", "gold" }, { "SilverBox", "silver" }, { "CopperBox", "copper" } }

-- Restyles one MoneyInputFrameTemplate in place: the stock box art is held, a ring box goes round each part and the text takes the
-- coin colour. The coin icon and label stay where the stock code puts them; no script is replaced.
local MONEY_PAD = 5
S.rings = Weak()

function Com.SkinMoneyInput(frame)
    if type(frame) ~= "table" or S.money[frame] then return false end
    S.money[frame] = true
    for _, pair in ipairs(COIN_KEYS) do
        local box = Region(frame, pair[1])
        -- The trade window's boxes come back forbidden on this client: any method on them but IsForbidden throws, so skip them.
        if box and type(box.IsForbidden) == "function" and box:IsForbidden() then box = nil end
        if box then
            for _, key in ipairs({ "Left", "Middle", "Right" }) do HeldArt.Hold(box[key]) end
            local ok, got = pcall(function() return type(box.GetName) == "function" and box:GetName() end)
            local name = ok and got or nil
            if name then HeldArt.Hold(_G[name .. "Left"]); HeldArt.Hold(_G[name .. "Middle"]); HeldArt.Hold(_G[name .. "Right"]) end
            local color = C[pair[2]] or C.text
            -- The field sits between two whole pixels in a popup the player's text size scales, so its lines are snapped (the
            -- bottom ones went missing), and the ring opens MONEY_PAD to the left as the stock art did, to clear the caret.
            local pad = CreateFrame("Frame", nil, box)
            pad:SetPoint("TOPLEFT", box, "TOPLEFT", -MONEY_PAD, 0)
            pad:SetPoint("BOTTOMRIGHT", box, "BOTTOMRIGHT", 0, 0)
            local ring = Char.Box(box, "BACKGROUND", pad)
            Kit.Snap(ring.fill)
            for _, t in ipairs(ring.edges) do Kit.Snap(t) end
            S.rings[box] = ring
            Char.PaintBox(ring, C.ink, 1, color, 1, 1)
            if type(box.SetFont) == "function" then Kit.RestyleLabel(box, box, 12, color) end
            Char.PinColor(box, color)
        end
    end
    return true
end

-- The StaticPopup edit box: the stock backdrop is held and the shared field skin takes over when the box qualifies; otherwise a ring box.
local function SkinPopupEdit(box)
    if type(box) ~= "table" or S.edits[box] then return end
    S.edits[box] = true
    Kit.HoldFrame(box.NineSlice or box.Border)
    for _, key in ipairs({ "Left", "Middle", "Right" }) do HeldArt.Hold(box[key]) end
    if FS.FieldSkins and FS.FieldSkins.Skin and FS.FieldSkins.Skin(box) then return end
    Char.PaintBox(Char.Box(box, "BACKGROUND"), C.ink, 1, C.violet, 1, 1)
    Kit.RestyleLabel(box, box, 12, C.text)
end

-- The item of a prompt that asks about one (disenchant, sell back, bind): the stock name plate held, the picture a quality ringed
-- slot. The holder sizes itself to its own regions, so nothing of ours goes on it.
local function SkinPopupItem(holder)
    if type(holder) ~= "table" then return end
    HeldArt.Hold(holder.NameFrame)
    if type(holder.Item) == "table" then SkinItemSlot(holder.Item, ReadVendorSlot) end
end

local function SkinPopup(pop)
    if type(pop) ~= "table" then return end
    SkinPopupItem(Region(pop, "ItemFrame"))
    SkinPopupEdit(Region(pop, "EditBox") or Region(pop, "editBox"))
    local mif = Region(pop, "MoneyInputFrame") or Region(pop, "moneyInputFrame")
    if mif then Com.SkinMoneyInput(mif) end
end

local function BuildPopups()
    for i = 1, 4 do
        local pop = _G["StaticPopup" .. i]
        if type(pop) == "table" and not S.popups[pop] then
            S.popups[pop] = true
            Kit.HookScript(pop, "OnShow", function() Kit.Later(function() Step("popup", SkinPopup, pop) end) end)
            Step("popup", SkinPopup, pop)
        end
    end
end

-------------------------------------------------------------------------------
-- Stack split
-------------------------------------------------------------------------------

local function BuildStackSplit()
    local win = _G.StackSplitFrame
    if type(win) ~= "table" or S.done.split then return end
    S.done.split = true
    win.fsCommerceSplitSkin = true
    HeldArt.Hold(win.SingleItemSplitBackground)
    HeldArt.Hold(win.MultiItemSplitBackground)
    HoldRegions(win)
    Com.Dialog(win, C.cyan)
    Mono(win.StackSplitText, win, 14, C.text)
    Mono(win.StackItemCountText, win, 11, C.muted)
    if win.LeftButton then ChevronSquare(win.LeftButton, "<") end
    if win.RightButton then ChevronSquare(win.RightButton, ">") end
    if ButtonSkins and ButtonSkins and ButtonSkins.SkinTextButton then
        if win.OkayButton then ButtonSkins.SkinTextButton(win.OkayButton, { accent = "cyan" }) end
        if win.CancelButton then ButtonSkins.SkinTextButton(win.CancelButton) end
    end
end

-------------------------------------------------------------------------------
-- Colour picker
-------------------------------------------------------------------------------

local function BuildColorPicker()
    local win = _G.ColorPickerFrame
    if type(win) ~= "table" or S.done.color then return end
    S.done.color = true
    win.fsCommerceColorSkin = true
    HeldArt.Hold(win.Border)
    Kit.HoldFrame(win.Border)
    HoldRegions(win)
    local content = Region(win, "Content")
    Com.Dialog(win, C.violet)
    if win.Header then
        HoldRegions(win.Header)
        Mono(win.Header.Text, win, 13, C.text)
    end
    if win.DragBar then HoldRegions(win.DragBar) end
    if content then
        for _, key in ipairs({ "ColorSwatchCurrent", "ColorSwatchOriginal" }) do
            local sw = content[key]
            if type(sw) == "table" and type(sw.CreateTexture) == "function" then
                Char.PaintBox(Char.Box(sw, "OVERLAY"), { 0, 0, 0, 0 }, 1, C.cyan, 1, 1)
            end
        end
        local hex = content.HexBox
        if hex then
            HoldRegions(hex)
            if FS.FieldSkins and FS.FieldSkins.Skin then FS.FieldSkins.Skin(hex.Hex or hex) end
            Mono(hex.Hash, hex, 12, C.muted)
        end
    end
    local foot = Region(win, "Footer")
    if foot and ButtonSkins and ButtonSkins.SkinTextButton then
        if foot.OkayButton then ButtonSkins.SkinTextButton(foot.OkayButton, { accent = "cyan" }) end
        if foot.CancelButton then ButtonSkins.SkinTextButton(foot.CancelButton) end
    end
    local op = _G.OpacityFrame
    if type(op) == "table" then Com.Dialog(op, C.violet) end
end

-------------------------------------------------------------------------------
-- Auction house inner widgets (Blizzard_AuctionHouseUI, load on demand)
-------------------------------------------------------------------------------

-- The category list: pooled FilterButtons in a ScrollBox. The stock plate, filter lines, highlight and gold pick glow are held; a box of ours
-- is pink when the stock selected texture is up, cyan under the hand. The stock code decides which button is selected.
local function PaintFilter(btn)
    local rec = S.filters[btn]
    if not rec then return end
    local sel = Region(btn, "SelectedTexture")
    local selected = sel and Plain(Try(sel.IsShown, sel)) == true
    local hover = Plain(Try(btn.IsMouseOver, btn)) == true
    Char.PaintBox(rec.box, selected and C.band or C.ink, 1, selected and C.pink or (hover and C.cyan or C.dim), 1, 1)
end

local function SkinFilter(btn)
    if type(btn) ~= "table" or type(btn.CreateTexture) ~= "function" then return end
    if not S.filters[btn] then
        S.filters[btn] = { box = Char.Box(btn, "BACKGROUND") }
        Kit.HookScript(btn, "OnEnter", function() PaintFilter(btn) end)
        Kit.HookScript(btn, "OnLeave", function() PaintFilter(btn) end)
        Kit.HookScript(btn, "OnMouseUp", function() Kit.Later(function() PaintFilter(btn) end) end)
    end
    for _, key in ipairs({ "NormalTexture", "Lines", "HighlightTexture", "SelectedTexture" }) do HeldArt.Hold(btn[key]) end
    local label = btn.GetFontString and Try(btn.GetFontString, btn)
    if type(label) == "table" then Kit.RestyleLabel(label, btn, 13, C.text) end -- 11 read too small live (2026-11-12)
    PaintFilter(btn)
end

local function SweepFilters(frame)
    local list = frame and (frame.CategoriesList or frame)
    local sb = list and list.ScrollBox
    if type(sb) == "table" and type(sb.ForEachFrame) == "function" then
        pcall(sb.ForEachFrame, sb, function(b) Step("ah.filter", SkinFilter, b) end)
    end
    for _, b in ipairs(List(list, "GetChildren")) do
        if S.filters[b] then PaintFilter(b) end
    end
end

-- Addon tabs on the AH (Auctionator and any other LibAHTab user): LibAHTab builds them from the stock display mode tab template
-- under its own anonymous root, after the AH's first sweep, so they kept the gold art. Each gets the strip tab skin and its page
-- the controls sweep. A tab made later is caught by a post-hook on CreateTab.
-- Auctionator's buy dialogs (AuctionatorConfirmationDialogTemplate: the final confirmation, the price range warning, the
-- quantity check, the item buy dialog) are a "Dialog" layout NineSlice over a black Background, children of the tab's page.
-- The NineSlice is held with the rest of the stock dialog chrome; walked a few levels down from the page.
local function SkinAddonDialogs(node, depth)
    if type(node) ~= "table" or depth > 5 then return end
    for _, child in ipairs(List(node, "GetChildren")) do
        if child.layoutType == "Dialog" and type(child.NineSlice) == "table" then
            if Com.Dialog(child, C.pink) then Kit.HoldFrame(child.NineSlice) end
        else
            SkinAddonDialogs(child, depth + 1)
        end
    end
end

-- Money inputs on an addon tab page (Auctionator's sell price is the stock large money input under Price.MoneyInput): each is
-- ringed per coin like the AH's own price input. Without this the page sweep took the wide gold box for a text field.
local function SkinAddonMoney(node, depth)
    if type(node) ~= "table" or depth > 7 then return end
    for _, child in ipairs(List(node, "GetChildren")) do
        if type(child.GoldBox) == "table" and type(child.SilverBox) == "table" and type(child.CopperBox) == "table" then
            Com.SkinMoneyInput(child)
        else
            SkinAddonMoney(child, depth + 1)
        end
    end
end

local function SkinAddonPage(page)
    SkinAddonMoney(page, 1)
    SkinAddonDialogs(page, 1)
end

local function SkinAddonTabs()
    local stub = _G.LibStub
    local lib = type(stub) == "table" and type(stub.GetLibrary) == "function" and stub:GetLibrary("LibAHTab-1-0", true) or nil
    if type(lib) ~= "table" then return end
    if not S.done.ahTabHook and type(lib.CreateTab) == "function" and type(hooksecurefunc) == "function" then
        S.done.ahTabHook = true
        pcall(hooksecurefunc, lib, "CreateTab", function() Kit.Later(SkinAddonTabs) end)
    end
    local state = lib.internalState
    if type(state) ~= "table" or type(state.Tabs) ~= "table" then return end
    for _, tab in ipairs(state.Tabs) do
        if type(tab) == "table" then
            if FS.TabSkins and FS.TabSkins.Skin then FS.TabSkins.Skin(tab) end
            local page = tab.frameRef
            if type(page) == "table" and not page.fsAddonTabSweep then
                page.fsAddonTabSweep = true
                PanelSkins.SweepOnShow(page)
                Kit.HookScript(page, "OnShow", function() Step("ah.addonpage", SkinAddonPage, page) end)
            end
            Step("ah.addonpage", SkinAddonPage, page)
        end
    end
end

-- The wells: every list, the category column, the sell and buy panels and the item headers are one template, a brown `Background` in
-- a gold `NineSlice`. Both are held (with the panel's own loose art) and our ring sits on the NineSlice's rect, which starts under a
-- list's column headers. The labels on them lose their gold, the refresh and favourites keys become square keys.
local AH_LABELS = { Label = true, LabelTitle = true, Subtext = true, PerItemPostfix = true, CreateAuctionLabel = "cyan", ResultsText = true,
    TotalQuantity = true, Name = true }

local function PinLabel(fs, host, px, gold)
    local Col, G = FS.CollectionsSkin, FS.GroupSkin
    if type(fs) ~= "table" or not (Col and Col.Pin and G) then return end
    Col.Pin(fs, host, px, function(r, g, b)
        local color = Col.Pick(r, g, b)
        return color == G.C.text and gold or color
    end)
end

-- One line of a list. The stock code shows its highlight under the hand and its selected glow on the pick; both are held and only
-- their shown state is read, so a hidden line of ours never disagrees with the stock selection.
local function PaintAuctionRow(row)
    local box = S.auctionRows[row]
    if not box then return end
    local function On(key) return type(row[key]) == "table" and Plain(Try(row[key].IsShown, row[key])) == true end
    local picked, hover = On("SelectedHighlight"), On("HighlightTexture")
    Char.PaintBox(box, picked and C.band or C.ink, (picked or hover) and 1 or 0.35, picked and C.pink or C.cyan, (picked or hover) and 1 or 0, 1)
end

local function SkinAuctionRow(row)
    if type(row) ~= "table" or type(row.CreateTexture) ~= "function" then return end
    if not S.auctionRows[row] then
        HeldArt.HoldNormal(row)
        S.auctionRows[row] = Char.Box(row, "BACKGROUND")
        for _, key in ipairs({ "NormalTexture", "SelectedHighlight", "HighlightTexture" }) do
            local art = row[key]
            if type(art) == "table" then
                HeldArt.Hold(art)
                for _, m in ipairs({ "Show", "Hide", "SetShown" }) do Kit.HookFunc(art, m, function() PaintAuctionRow(row) end) end
            end
        end
        PinLabel(row.Text, row, 12)
    end
    PaintAuctionRow(row)
end

local function PictureKey(btn)
    local G, icon = FS.GroupSkin, type(btn) == "table" and btn.Icon
    if type(icon) ~= "table" or not (G and G.Square) or G.squares[btn] then return end
    G.Square(btn, { icon = icon })
    if type(icon.SetDesaturated) == "function" then icon:SetDesaturated(true) end
end

-- The big item of the sell and buy panels: a plain button (no quality method of its own) with a masked icon, in an empty plate on
-- the sell side and in a round quality ring on the item buy page (IconMask, CircleMask).
-- It becomes the shared item slot; the quality comes from the global the stock code calls, always after the icon is set.
local function SkinAuctionItem(item)
    if S.slots[item] then return end
    HeldArt.Hold(item.EmptyBackground)
    local icon = IconOf(item)
    for _, key in ipairs({ "IconMask", "CircleMask" }) do
        if icon and type(item[key]) == "table" then Try(icon.RemoveMaskTexture, icon, item[key]) end
    end
    SkinItemSlot(item, ReadVendorSlot)
    if not S.done.ahQuality then
        S.done.ahQuality = true
        Kit.HookFunc(_G, "SetItemButtonQuality", function(button, quality)
            if type(button) ~= "table" or not S.auctionItems[button] then return end
            S.quality[button] = Plain(quality)
            if FS.ItemSlotSkins then FS.ItemSlotSkins.Refresh(button) end
        end)
    end
    S.auctionItems[item] = true
end

local function SkinAuctionNode(frame)
    local G = FS.GroupSkin
    if type(frame.Background) == "table" and type(frame.NineSlice) == "table" and not S.wells[frame] then
        local ref = frame.NineSlice
        G.HoldInset(frame)
        local box = Char.Box(frame, "BORDER", ref)
        S.wells[frame] = box
        Char.PaintBox(box, C.ink, 0.6, C.violet, 0.8, 1)
    end
    for key, tone in pairs(AH_LABELS) do
        local fs = frame[key]
        if Kit.TypeOf(fs) == "FontString" then PinLabel(fs, frame, (key == "Subtext" or key == "PerItemPostfix" or key == "TotalQuantity") and 10 or 12, C[tone]) end
    end
    PictureKey(frame.RefreshButton)
    PictureKey(frame.FavoritesSearchButton)
    local item = frame.ItemButton
    if type(item) == "table" and (type(item.EmptyBackground) == "table" or type(item.CircleMask) == "table") then SkinAuctionItem(item) end
    if type(frame.ScrollBox) == "table" and frame.HeaderContainer then
        G.Rows(frame.ScrollBox, SkinAuctionRow)
    end
end

-- The stock pages by key, never every child: an addon's tab page is a child of this window too and has its own pass above.
local AH_PAGES = { "SearchBar", "CategoriesList", "BrowseResultsFrame", "WoWTokenResults", "CommoditiesBuyFrame", "ItemBuyFrame", "ItemSellFrame",
    "ItemSellList", "CommoditiesSellFrame", "CommoditiesSellList", "WoWTokenSellFrame", "AuctionsFrame" }

local function WalkAuctionPage(frame, depth)
    if type(frame) ~= "table" then return end
    SkinAuctionNode(frame)
    if depth >= 4 then return end
    for _, child in ipairs(List(frame, "GetChildren")) do
        if child ~= frame.ScrollBox and child ~= frame.ScrollBar then WalkAuctionPage(child, depth + 1) end
    end
end

local function SkinAuctionPages(ah)
    if S.done.ahPages or not (FS.GroupSkin and FS.CollectionsSkin) then return end
    S.done.ahPages = true
    for _, key in ipairs(AH_PAGES) do Step("ah.page." .. key, WalkAuctionPage, ah[key], 0) end
    local own = ah.AuctionsFrame
    if type(own) == "table" and type(own.SummaryList) == "table" then FS.GroupSkin.Rows(own.SummaryList.ScrollBox, SkinAuctionRow) end
    if type(ah.BuyDialog) == "table" then Com.Dialog(ah.BuyDialog, C.pink) end
end

local function SkinAuctionHouse(ah)
    if type(ah) ~= "table" then return end
    Step("ah.pages", SkinAuctionPages, ah)
    Step("ah.filters", SweepFilters, ah)
    Step("ah.addontabs", SkinAddonTabs)
    -- the sell frames' price inputs
    for _, key in ipairs({ "ItemSellFrame", "CommoditiesSellFrame" }) do
        local sf = ah[key]
        if type(sf) == "table" then
            for _, k in ipairs({ "PriceInput", "SecondaryPriceInput" }) do
                local pi = sf[k]
                if type(pi) == "table" and type(pi.MoneyInputFrame) == "table" then Com.SkinMoneyInput(pi.MoneyInputFrame) end
            end
        end
    end
    -- the bid of the item buy page
    local bid = type(ah.ItemBuyFrame) == "table" and ah.ItemBuyFrame.BidFrame
    if type(bid) == "table" and type(bid.BidAmount) == "table" then Com.SkinMoneyInput(bid.BidAmount) end
    -- column headers of the result lists
    for _, path in ipairs({ { "BrowseResultsFrame", "ItemList" }, { "ItemBuyFrame", "ItemList" }, { "ItemSellList" } }) do
        local node = ah
        for _, k in ipairs(path) do node = type(node) == "table" and node[k] or nil end
        local hc = type(node) == "table" and node.HeaderContainer or nil
        if hc then
            for _, h in ipairs(List(hc, "GetChildren")) do
                for _, key in ipairs({ "Left", "Middle", "Right" }) do HeldArt.Hold(h[key]) end
            end
        end
    end
end

local function BuildAuctionHouse()
    local ah = _G.AuctionHouseFrame
    if type(ah) ~= "table" or S.done.ah then return end
    S.done.ah = true
    ah.fsCommerceAHSkin = true
    local function again() Kit.Later(function() Step("ah", SkinAuctionHouse, ah) end) end
    Kit.HookScript(ah, "OnShow", again)
    if type(_G.AuctionFrameFilters_Update) == "function" then Kit.HookFunc(_G, "AuctionFrameFilters_Update", again) end
    Step("ah", SkinAuctionHouse, ah)
end

-------------------------------------------------------------------------------
-- Drive
-------------------------------------------------------------------------------

local function Relayout()
    for _, rec in ipairs(S.rules) do rec.apply() end
end

local function Build()
    Step("vendor", BuildVendor)
    Step("bank", BuildBank)
    Step("popups", BuildPopups)
    Step("split", BuildStackSplit)
    Step("color", BuildColorPicker)
    Step("ah", BuildAuctionHouse)
    if not S.done.reseat then
        S.done.reseat = true
        Kit.OnReseat(Relayout)
    end
end

PanelSkins.RegisterInspect("Commerce", { { name = "MerchantFrame", guard = "fsCommerceSkin" },
    { name = "BankFrame", guard = "fsCommerceBankSkin" },
    { name = "StackSplitFrame", guard = "fsCommerceSplitSkin" }, { name = "ColorPickerFrame", guard = "fsCommerceColorSkin" },
    { name = "AuctionHouseFrame", guard = "fsCommerceAHSkin" } })

PanelSkins.DeferCombat(Build)
PanelSkins.WatchAddonLoad(function() PanelSkins.DeferCombat(Build) end)
