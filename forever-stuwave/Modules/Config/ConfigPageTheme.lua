-- Forever STUwave: Config page, Theme
-- One saved pick restyles the HUD's colours (Core/ThemeTokens.lua). One page: a card per theme, the built in ones and the
-- player's own, five to a row; under them Customize (whose frames, bars and floor, how
-- solid and how bright, and the buttons that keep it as a new theme), Colors, each a swatch and a hex, and Effects, folded. A pick applies at the next Reload UI
-- (the footer counts it and names it); until then only its card shows it. Every row is built from the shared builders
-- (mockups/ui-themes-2026-11-25.html).

local _, FS = ...

local CW = FS.ConfigWindow
local UI = CW.UI
local I = CW.I
local S = CW.Spec
local C = CW.C
local Tokens = FS.ThemeTokens
local Theme = FS.Theme
if not Tokens then return end

local function Say(text)
    if I.Say then I.Say(text) end
end

local function Refresh()
    CW.RefreshAll()
end

-- The theme whose materials are worn: the pick, or the one "Your colors" started from.
local function SourceTheme()
    local id = Tokens.Picked()
    if id == "custom" then
        local _, base = Tokens.CustomColors()
        return base
    end
    return id
end

-- The row is shown only for the themes named (the switches of one theme's own particles and motion).
local function ForThemes(...)
    local ids = { ... }
    return function()
        local source = SourceTheme()
        for _, id in ipairs(ids) do
            if id == source then return true end
        end
        return false
    end
end

local function TextOf(row, fs)
    return (fs and fs.GetStringWidth and fs:GetStringWidth()) or 0
end

-- The Blizzard color picker, when this client has the modern setup call. Every change writes the swatch at once; Cancel puts
-- the colour back that was there when it opened.
local function OpenPicker(key)
    local picker = _G.ColorPickerFrame
    if not (picker and type(picker.SetupColorPickerAndShow) == "function") then
        Say("the color picker is not available here; type the hex instead.")
        return
    end
    local before, own = Tokens.CustomColors()[key], Tokens.OwnColor(key)
    local r, g, b = tonumber(before:sub(2, 3), 16) / 255, tonumber(before:sub(4, 5), 16) / 255, tonumber(before:sub(6, 7), 16) / 255
    local function Take(nr, ng, nb)
        local hex = ("#%02x%02x%02x"):format(math.floor(nr * 255 + 0.5), math.floor(ng * 255 + 0.5), math.floor(nb * 255 + 0.5))
        Tokens.SetColor(key, hex)
        Refresh()
    end
    local ok, err = pcall(picker.SetupColorPickerAndShow, picker, {
        r = r, g = g, b = b, hasOpacity = false,
        swatchFunc = function()
            local nr, ng, nb = picker:GetColorRGB()
            Take(nr, ng, nb)
        end,
        cancelFunc = function() Tokens.SetColor(key, own) Refresh() end,
    })
    if not ok then
        if FS.Layout and FS.Layout.ForwardError then FS.Layout.ForwardError(err) end
        Say("the color picker could not open; type the hex instead.")
        return
    end
    -- above this window, which sits on a dialog strata
    pcall(function()
        if picker.SetFrameStrata then picker:SetFrameStrata("FULLSCREEN_DIALOG") end
        if picker.Raise then picker:Raise() end
    end)
end

-- A filled block of the colour; a click opens the picker, a right click puts the theme's own colour back.
local SWATCH_W, SWATCH_H = 48, 20
local function NewSwatch(row, key)
    local b = CreateFrame("Button", nil, row)
    b:SetSize(SWATCH_W, SWATCH_H)
    local ring = b:CreateTexture(nil, "BORDER")
    ring:SetAllPoints(b)
    local fill = b:CreateTexture(nil, "ARTWORK")
    fill:SetPoint("TOPLEFT", b, "TOPLEFT", 1, -1)
    fill:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", -1, 1)
    local function Ring(c) ring:SetColorTexture(c[1], c[2], c[3], 1) end
    Ring(C.violet)
    b:SetScript("OnEnter", function(self)
        Ring(C.cyan)
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:SetText("Click to pick a color. Right click puts the theme's own back.", 1, 1, 1, 1, true)
        GameTooltip:Show()
    end)
    b:SetScript("OnLeave", function() Ring(C.violet) GameTooltip:Hide() end)
    b:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    b:SetScript("OnClick", function(_, button)
        if button ~= "RightButton" then return OpenPicker(key) end
        Tokens.SetColor(key, nil)
        Refresh()
    end)
    I.Track(function()
        local hex = Tokens.CustomColors()[key]
        fill:SetColorTexture(tonumber(hex:sub(2, 3), 16) / 255, tonumber(hex:sub(4, 5), 16) / 255, tonumber(hex:sub(6, 7), 16) / 255, 1)
    end)
    return b
end

-- One colour: what it paints, its swatch, and its hex on a button that takes a typed one.
local function ColorRow(content, color, half)
    local key, label, tip = color[1], color[2], color[3]
    local row = UI.Info(content, { label = label, tip = tip, value = "", half = half })
    local b = I.MakeButton(row, { height = S.BTN_H, ring = C.violet, textColor = C.cyan, chamfer = 6, size = S.TEXT, text = "#000000" })
    b:SetWidth(S.Snap(TextOf(row, b.fsLabel) + 2 * S.BTN_PAD_X))
    I.HoverStyle(b, C.violet)
    b:SetScript("OnClick", function(self)
        if not self:IsEnabled() then return end
        UI.Prompt(("%s: type the color as six hex digits, like #22e0ff."):format(label), Tokens.CustomColors()[key], function(text)
            local ok, reason = Tokens.SetColor(key, text or "")
            if not ok then return false, reason end
            Refresh()
        end)
    end)
    b:HookScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:SetText("Type or paste a hex color.", 1, 1, 1, 1, true)
        GameTooltip:Show()
    end)
    b:HookScript("OnLeave", function() GameTooltip:Hide() end)
    b:SetPoint("RIGHT", row, "RIGHT", 0, 0)
    I.Track(function() b.fsLabel:SetText(Tokens.CustomColors()[key]:upper()) end)
    NewSwatch(row, key):SetPoint("RIGHT", b, "LEFT", -S.CTL_GAP, 0)
    return row
end

-- The cards: a plate in the theme's own chrome with a health bar, a power bar and a cast bar on it, drawn from
-- the baked textures and the theme's colours (Tokens.Preview), so a card shows its theme whatever is picked. Click a card to pick it.
local CARD_H, CARD_GAP, CARD_COLS = 58, 8, 5
local RING_OUT, RING_W = 3, 2   -- the picked card's ring: how far outside the card it sits, and its thickness

local function CardTexture(parent, layer, path, tint, alpha)
    local t = parent:CreateTexture(nil, layer)
    t:SetAllPoints(parent)
    t:SetTexture(path)
    if t.SetTextureSliceMargins then
        t:SetTextureSliceMargins(6, 6, 6, 6)
        if t.SetTextureSliceMode and Enum and Enum.UITextureSliceMode then
            t:SetTextureSliceMode(Enum.UITextureSliceMode.Stretched)
        end
    end
    t:SetVertexColor(tint[1], tint[2], tint[3], alpha or 1)
    return t
end

local function CardBar(parent, spec, color, y, h, fillTex, tile, fraction)
    local track = parent:CreateTexture(nil, "ARTWORK")
    track:SetColorTexture(spec.track[1], spec.track[2], spec.track[3], 1)
    track:SetPoint("TOPLEFT", parent, "TOPLEFT", 8, -y)
    track:SetPoint("TOPRIGHT", parent, "TOPRIGHT", -8, -y)
    track:SetHeight(h)
    local fill = parent:CreateTexture(nil, "OVERLAY")
    fill:SetTexture(fillTex, tile and "REPEAT" or "CLAMP", "CLAMP")
    if tile and fill.SetHorizTile then fill:SetHorizTile(true) end
    fill:SetVertexColor(color[1], color[2], color[3], 1)
    fill:SetPoint("TOPLEFT", track, "TOPLEFT", 0, 0)
    fill:SetPoint("BOTTOMLEFT", track, "BOTTOMLEFT", 0, 0)
    local list = rawget(parent, "fsFills")
    if not list then
        list = {}
        parent.fsFills = list
    end
    list[#list + 1] = { fill = fill, track = track, fraction = fraction }
    return track
end

-- Puts `spec` on a card: its textures and colours. A card is painted on every refresh: the picked one shows an edit as it is made.
local function PaintCard(card, spec)
    card.fsSpec = spec
    card.fsPlate:SetTexture(spec.fill)
    card.fsPlate:SetVertexColor(spec.plate[1], spec.plate[2], spec.plate[3], spec.plateAlpha or 1)
    card.fsEdge:SetTexture(spec.border)
    card.fsName:SetText(spec.name:upper())
    card.fsName:SetTextColor(spec.acc[1], spec.acc[2], spec.acc[3], 1)
    for i, key in ipairs({ "hp", "mp", "cast" }) do
        local bar, c = card.fsFills[i], spec[key]
        bar.track:SetColorTexture(spec.track[1], spec.track[2], spec.track[3], 1)
        if key ~= "cast" then
            bar.fill:SetTexture(spec.barFill, spec.barTile and "REPEAT" or "CLAMP", "CLAMP")
            if bar.fill.SetHorizTile then bar.fill:SetHorizTile(spec.barTile and true or false) end
        end
        bar.fill:SetVertexColor(c[1], c[2], c[3], 1)
    end
end

-- The edge is full on the picked card, near full under the mouse, dim on the rest; the ring is the picked card's alone.
local function PaintPicked(card)
    local on, c = card.fsKey == Tokens.Card(), card.fsSpec.line
    card.fsEdge:SetVertexColor(c[1], c[2], c[3], (on and 1) or (card.fsHover and 0.85) or 0.45)
    for _, t in ipairs(card.fsRing) do t:SetShown(on) end
end

-- What the page calls the pick: the theme's name, or the saved one's.
local function PickName()
    local own = Tokens.CurrentSaved()
    if own then return own.name end
    return Tokens.Picked() == "custom" and Tokens.THEMES[Tokens.Card()].name or Tokens.Name()
end

-- Picks a card. Colours changed and not saved would be lost, so that asks first.
local function PickCard(entry)
    local changed = Tokens.Changed()
    if changed and entry.key == Tokens.Card() then return end
    local function Go()
        if entry.own then Tokens.PickSaved(entry.own.name) else Tokens.Pick(entry.key) end
        Refresh()
    end
    if not changed then return Go() end
    UI.Confirm(("Your changes to %s are not saved. Switch and lose them?"):format(PickName()), Go)
end

-- Every card there is now: the built in themes, then the player's own.
local function CardList()
    local list = {}
    for _, id in ipairs(Tokens.ORDER) do list[#list + 1] = { key = id } end
    for _, own in ipairs(Tokens.Saved()) do list[#list + 1] = { key = "saved:" .. own.name, own = own } end
    return list
end

-- What a card draws: its theme, or the edit in progress on it.
local function SpecOf(entry)
    if entry.key == Tokens.Card() and Tokens.Changed() then
        local spec = Tokens.Preview("custom")
        spec.name = PickName() .. " *"
        return spec
    end
    if entry.own then return Tokens.Preview("custom", entry.own) end
    if entry.key == "synth" and (Tokens.Neon() or 100) < 100 then   -- the card follows the Neon slider
        local spec = Tokens.PreviewNeon(Tokens.Neon())
        spec.name = Tokens.THEMES.synth.name
        return spec
    end
    return Tokens.Preview(entry.key)
end

local function BuildCard(holder)
    local spec = Tokens.Preview("synth")
    local card = CreateFrame("Button", nil, holder)
    card:SetHeight(CARD_H)
    card.fsPlate = CardTexture(card, "BACKGROUND", spec.fill, spec.plate, spec.plateAlpha)
    card.fsEdge = CardTexture(card, "BORDER", spec.border, spec.line, 1)
    card.fsName = I.Label(card, spec.name:upper(), S.TEXT, { spec.acc[1], spec.acc[2], spec.acc[3], 1 })
    card.fsName:SetPoint("TOPLEFT", card, "TOPLEFT", 8, -6)
    card.fsName:SetPoint("TOPRIGHT", card, "TOPRIGHT", -6, -6)
    card.fsName:SetJustifyH("LEFT")
    if card.fsName.SetWordWrap then card.fsName:SetWordWrap(false) end
    CardBar(card, spec, spec.hp, 23, 8, spec.barFill, spec.barTile, 0.72)
    CardBar(card, spec, spec.mp, 33, 4, spec.barFill, spec.barTile, 0.45)
    CardBar(card, spec, spec.cast, 39, 10, Theme.FLAT_TEXTURE, false, 0.6)
    card.fsRing = {}
    for i, side in ipairs({ { "TOPLEFT", "TOPRIGHT" }, { "BOTTOMLEFT", "BOTTOMRIGHT" }, { "TOPLEFT", "BOTTOMLEFT" }, { "TOPRIGHT", "BOTTOMRIGHT" } }) do
        local t = card:CreateTexture(nil, "OVERLAY")
        t:SetColorTexture(C.cyan[1], C.cyan[2], C.cyan[3], 1)
        for _, p in ipairs(side) do
            t:SetPoint(p, card, p, p:find("LEFT") and -RING_OUT or RING_OUT, p:find("TOP") and RING_OUT or -RING_OUT)
        end
        if i <= 2 then t:SetHeight(RING_W) else t:SetWidth(RING_W) end
        card.fsRing[i] = t
    end
    card:SetScript("OnEnter", function(self) self.fsHover = true PaintPicked(self) end)
    card:SetScript("OnLeave", function(self) self.fsHover = nil PaintPicked(self) end)
    card:SetScript("OnClick", function(self) PickCard(self.fsEntry) end)
    return card
end

local function LayCards(holder)
    local w = holder:GetWidth()
    if type(w) ~= "number" or w <= 0 then return end
    local cw = math.floor((w - 2 * RING_OUT - (CARD_COLS - 1) * CARD_GAP) / CARD_COLS)
    for i, card in ipairs(holder.fsCards) do
        local col, row = (i - 1) % CARD_COLS, math.floor((i - 1) / CARD_COLS)
        card:ClearAllPoints()
        card:SetWidth(cw)
        card:SetPoint("TOPLEFT", holder, "TOPLEFT", RING_OUT + col * (cw + CARD_GAP), -RING_OUT - row * (CARD_H + CARD_GAP))
        for _, bar in ipairs(rawget(card, "fsFills") or {}) do
            bar.fill:SetWidth(math.max(1, math.floor((cw - 16) * bar.fraction)))
        end
    end
end

local function BuildCards(content)
    local holder = CreateFrame("Frame", nil, content)
    holder.fsCards = {}
    CW.ThemeCards = holder.fsCards   -- the release check clicks one
    local spare = {}
    local function Sync()
        local list = CardList()
        local count = #holder.fsCards
        for i, entry in ipairs(list) do
            local card = holder.fsCards[i]
            if not card then
                card = table.remove(spare) or BuildCard(holder)
                card:Show()
                holder.fsCards[i] = card
            end
            card.fsEntry, card.fsKey = entry, entry.key
            PaintCard(card, SpecOf(entry))
            PaintPicked(card)
        end
        for i = #holder.fsCards, #list + 1, -1 do
            local card = table.remove(holder.fsCards, i)
            card:Hide()
            spare[#spare + 1] = card
        end
        if count == #list then return end
        local rows = math.ceil(#list / CARD_COLS)
        holder:SetHeight(rows * CARD_H + (rows - 1) * CARD_GAP + 2 * RING_OUT + 4)
        LayCards(holder)
        if count > 0 then   -- a theme was saved or deleted: the rows under the cards move
            I.Reflow(content)
            if CW.RefreshScroll then CW.RefreshScroll() end
        end
    end
    Sync()
    holder.fsOnResize = function() LayCards(holder) end
    UI.Stack(content, holder)
    holder:SetScript("OnSizeChanged", function() LayCards(holder) end)
    LayCards(holder)
    I.Track(Sync)
    return holder
end

-- What the picked theme is, in its own words, wrapped over two lines.
local function BuildWords(content)
    local line = CreateFrame("Frame", nil, content)
    line:SetHeight(40)
    local fs = I.Label(line, "", S.TEXT, C.muted)
    fs:SetPoint("TOPLEFT", line, "TOPLEFT", RING_OUT, -4)
    fs:SetPoint("BOTTOMRIGHT", line, "BOTTOMRIGHT", -RING_OUT, 0)
    fs:SetJustifyH("LEFT")
    if fs.SetJustifyV then fs:SetJustifyV("TOP") end
    if fs.SetWordWrap then fs:SetWordWrap(true) end
    I.Track(function()
        local own = Tokens.CurrentSaved()
        local theme = Tokens.THEMES[own and (own.from or own.base) or Tokens.Card()]
        fs:SetText(own and ("Your own theme, built on %s."):format(theme.name) or theme.short)
    end)
    line.fsWords = fs
    return UI.Stack(content, line)
end

local FAINT = { "Health bars are", "Power bars are", "Text is" }
local function Faint()
    if Tokens.Picked() ~= "custom" then return nil end
    for i, check in ipairs(Tokens.Checks()) do
        if check[2] < check[3] then return FAINT[i] end
    end
end

local function AskName()
    UI.Prompt("Name your new theme.", "", function(text)
        local ok, reason = Tokens.SaveAs(text)
        if not ok then return false, reason end
        Refresh()
    end)
end

local FLOOR_H = 88

-- The picture behind the action bars, as it would be: a strip of it the width of the page.
local function FloorStrip(content)
    local holder = CreateFrame("Frame", nil, content)
    holder:SetHeight(FLOOR_H + 8)
    local ring = holder:CreateTexture(nil, "BACKGROUND")
    ring:SetPoint("TOPLEFT", holder, "TOPLEFT", 0, -4)
    ring:SetPoint("BOTTOMRIGHT", holder, "BOTTOMRIGHT", 0, 4)
    local back = holder:CreateTexture(nil, "BORDER")
    back:SetPoint("TOPLEFT", ring, "TOPLEFT", 1, -1)
    back:SetPoint("BOTTOMRIGHT", ring, "BOTTOMRIGHT", -1, 1)
    back:SetColorTexture(0, 0, 0, 1)
    ring:SetColorTexture(C.violet[1], C.violet[2], C.violet[3], 0.5)
    local art = holder:CreateTexture(nil, "ARTWORK")
    art:SetAllPoints(back)
    I.Track(function()
        local d = Tokens.Design()
        art:SetTexture(Tokens.FloorOf(d.floor ~= "" and d.floor or d.base))
    end)
    holder.fsStretch = true
    return UI.Stack(content, holder)
end

local function ThemeItems(own, keep)
    return function()
        local items = {}
        if own then items[1] = { value = "", text = own } end
        for _, id in ipairs(Tokens.ORDER) do
            if not keep or keep(id) then items[#items + 1] = { value = id, text = Tokens.THEMES[id].name } end
        end
        return items
    end
end

local function BarItems()
    local items = ThemeItems("Same as frames", function(id) return Tokens.BarStyle(id) ~= "" end)()
    for _, l in ipairs(Tokens.BAR_LOOKS) do
        if l[1] ~= "theme" then items[#items + 1] = { value = l[1], text = l[2] } end
    end
    return items
end

local function PartText(own)
    return function(value)
        if value == "" then return own end
        if Tokens.THEMES[value] then return Tokens.THEMES[value].name end
        for _, l in ipairs(Tokens.BAR_LOOKS) do
            if l[1] == value then return l[2] end
        end
        return tostring(value)
    end
end

local function PartRow(content, o)
    UI.Dropdown(content, {
        label = o.label, tip = o.tip, items = o.items, text = PartText(o.own),
        get = o.get or function() return Tokens.Design()[o.part] end,
        set = function(value) Tokens.SetPart(o.part, value) Refresh() end,
    })
end

local function AmountRow(content, o)
    UI.Slider(content, {
        label = o.label, tip = o.tip, min = o.min or 0, max = o.max or 100, step = 5, fmt = "%d %%", when = o.when,
        get = function() return Tokens.Part(o.part) end,
        set = function(value)
            -- a row hidden by another pick may still save its box as it goes; that, and a value already in force, is no edit
            if o.when and not o.when() then return true end
            if value == Tokens.Part(o.part) then return true end
            return Tokens.SetPart(o.part, value)
        end,
    })
end

-- Everything that makes the picked theme, and the buttons that keep a changed one.
local function BuildCustomize(content)
    UI.Section(content, {
        title = "Customize",
        tip = "Change anything here or in Colors, then save it as a new theme with its own card above. The card shows your changes as you make them; the rest of the screen follows at the next Reload UI.",
        meta = function() return PickName() .. (Tokens.Changed() and ", changed" or "") end,
    })
    UI.Acts(content, {
        label = "Your theme",
        buttons = {
            { text = "SAVE AS NEW THEME", onClick = AskName, tip = "Names this look and gives it its own card, on all your characters." },
            { text = "SAVE", onClick = function() Tokens.Save() end, tip = "Saves your changes into this theme of yours.",
              enabled = function() return Tokens.CurrentSaved() ~= nil and Tokens.Changed() end,
              reason = "Only for a theme of your own that you have changed. The built in ones stay as they are." },
            { text = "UNDO", onClick = function() Tokens.Undo() end, tip = "Drops every change since the theme was last saved.",
              enabled = Tokens.Changed, reason = "Nothing has changed." },
            { text = "DELETE", warn = true, onClick = function() Tokens.DeleteSaved() end, tip = "Deletes this theme of yours and its card.",
              enabled = function() return Tokens.CurrentSaved() ~= nil end, reason = "Only a theme you saved can be deleted.",
              confirm = function() return ("Delete your theme %s?"):format(PickName()) end },
            { text = "CODE", tip = "A line of text that holds this look. Copy it to share it, or paste someone else's to use it.", onClick = function()
                UI.Prompt("Copy this code to share this look, or paste one here to use it.", Tokens.Code(), function(text)
                    if text == Tokens.Code() then return end
                    local ok, reason = Tokens.ApplyCode(text)
                    if not ok then return false, reason end
                    Refresh()
                end)
            end },
        },
    })
    PartRow(content, { part = "base", label = "Frames", items = ThemeItems(),
        tip = "Whose panels and borders to wear, in that theme's colors. Snow, embers and runes come along. Your bars and floor stay as they are." })
    PartRow(content, { part = "bars", label = "Bars", own = "Same as frames", items = BarItems,
        tip = "Another theme's bars, in that theme's colors, or a plain look in the colors you have." })
    PartRow(content, { part = "floor", label = "Floor", own = "Same as frames", items = ThemeItems("Same as frames"),
        tip = "The picture behind the action bars. Turn it off under Effects." })
    FloorStrip(content)
    PartRow(content, { part = "palette", label = "Colors", items = ThemeItems(), get = Tokens.Palette,
        tip = "Paints everything, frames and bars, in one theme's colors. This replaces every color you set below; change single ones after." })
    AmountRow(content, { part = "opacity", label = "Panel opacity", min = 30, tip = "How solid panels are. Lower lets the world show through." })
    AmountRow(content, { part = "glowamt", label = "Glow strength", when = Tokens.HasGlow, tip = "How strong the glow around borders is. Only for frames that glow." })
    AmountRow(content, { part = "scanamt", label = "Scanline strength", max = 60, when = Tokens.HasScan, tip = "How dark the scanlines are. Only for frames that have them." })
    UI.Section(content, {
        title = "Colors",
        tip = "Click a swatch for the color picker, or the hex to type one. Right click a swatch to put the theme's own color back.",
    })
    for i, color in ipairs(Tokens.COLORS) do ColorRow(content, color, i % 2 == 1 and "left" or "right") end
    UI.Note(content, {
        text = function() return (Faint() or "Text is") .. " hard to see on that background." end,
        when = function() return Faint() ~= nil end,
    })
end

local BuildEffects

local function BuildPick(content)
    UI.Section(content, {
        title = "Theme",
        tip = "A theme sets the colors of the bars, frames, cast bar, data bar and panels, and which of the glow, scanlines and motion it keeps. Sizes, positions, text and fonts never change. It applies at the next Reload UI.",
        meta = PickName,
    })
    BuildCards(content)
    BuildWords(content)
    UI.Slider(content, {
        label = "Neon", min = 0, max = 100, step = 5, fmt = "%d %%",
        when = function() return Tokens.Picked() == "synth" end,
        tip = "How loud Synthwave is. 100 is the look STUwave ships; lower mutes the colors, the glow and the scanlines, down to a quiet violet at 0. Its card shows it as you slide. It applies at the next Reload UI.",
        get = function() return Tokens.Neon() or 100 end,
        set = function(value)
            -- SetNeon also makes Synthwave the pick, so a late write from this row (its box saving as the row hides
            -- after another theme was clicked) would undo that pick (GitHub #3). Under another theme it writes nothing, quietly.
            if Tokens.Picked() ~= "synth" then return true end
            Tokens.SetNeon(value)
            return true
        end,
    })
    UI.Note(content, {
        text = "Your pick applies at the next Reload UI. Use Reload UI at the bottom of this window.",
        when = function() return Tokens.Pending() end,
    })
    BuildCustomize(content)
    BuildEffects(content)
end

function BuildEffects(content)
    UI.Section(content, { title = "Effects", fold = true,
        tip = "What stays lit and moving, whichever theme you wear." })
    local looks = {}
    for _, l in ipairs(Tokens.BAR_LOOKS) do looks[#looks + 1] = { value = l[1], text = l[2] } end
    UI.Segmented(content, {
        label = "Bar look", options = looks,
        tip = "Forces one look on every bar, whichever theme you wear. Theme leaves it to the theme. A frame that sets its own look in Frames still wins. It applies at the next Reload UI.",
        get = Tokens.BarLook,
        set = function(value)
            Tokens.SetBarLook(value)
            return true
        end,
    })
    UI.Toggle(content, {
        label = "Glow", key = Tokens.KEYS.glow,
        tip = "Off removes every outer glow and text glow the theme draws. Borders and fills stay.",
    })
    UI.Toggle(content, {
        label = "Scanlines", key = Tokens.KEYS.scan,
        tip = "The dark row over panels, the chat terminal and the data bar.",
    })
    UI.Toggle(content, {
        label = "Floor", key = "actionbars.grid", regKey = "actionbars.grid.theme",
        tip = "The picture behind the action bars: the grid, the rune floor, the lava, the frozen lake. Off leaves the bars on bare screen. The same switch as Background grid on the Action bars page.",
    })
    UI.Toggle(content, {
        label = "Animations", key = Tokens.KEYS.anim,
        tip = "Off freezes the theme's own motion: caret pulse, cast bar march, embers, flicker, snow, glint sweep, rune glow. Cast progress still fills. Minimalist keeps none of these whatever this says.",
    })
    UI.Toggle(content, {
        label = "Reduced motion", key = Tokens.MOTION.key,
        tip = "Calms the moving parts of the class modules, the action keys and the backdrops: no shakes, spins, pulses or sparks. What they tell you stays.",
    })
    UI.Toggle(content, {
        label = "Embers", key = Tokens.KEYS.ember, when = ForThemes("fire"),
        tip = "The sparks that rise off the console tab. Off keeps the cracks, the heat and the rim.",
    })
    UI.Toggle(content, {
        label = "Flicker", key = Tokens.KEYS.flick, when = ForThemes("fire"),
        tip = "The rim glow that wavers like a flame. Off holds it steady.",
    })
    UI.Toggle(content, {
        label = "Snow", key = Tokens.KEYS.snow, when = ForThemes("ice"),
        tip = "The flakes that drift down over the console and the panels. Off leaves the frost and the icicles.",
    })
    UI.Toggle(content, {
        label = "Glint sweep", key = Tokens.KEYS.shine, when = ForThemes("ice"),
        tip = "The bright streak that crosses the ice every few seconds. Off leaves the ice still.",
    })
    UI.Toggle(content, {
        label = "Rune glow", key = Tokens.KEYS.rune, when = ForThemes("viking", "runestone"),
        tip = "The slow glow that passes along the carved runes. Off leaves them carved and still.",
    })
    UI.Toggle(content, {
        label = "Square corners", key = Tokens.KEYS.square, when = ForThemes("mini"),
        tip = "Square frame corners in place of the cut ones. It applies at the next Reload UI.",
    })
end

-- The footer's Reload UI count names a theme pick that has not been applied yet.
if CW.AddReloadSource then
    CW.AddReloadSource(function()
        if Tokens.Pending() then return { { "Theme", "Takes a Reload UI." } } end
        return {}
    end)
end

CW.RegisterCategory({
    key = "theme", label = "Theme", group = "LOOK", order = 0,
    tabs = {
        { key = "pick", label = "Pick", build = BuildPick },
    },
})
