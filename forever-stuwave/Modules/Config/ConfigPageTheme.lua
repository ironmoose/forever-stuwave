-- Forever STUwave: Config page, Theme
-- One saved pick restyles the HUD's colours (Core/ThemeTokens.lua). Tab Pick: one card per theme and one for
-- "Your colors", five to a row; the cards are the only picker. Tab Effects: the bar look and what the pick keeps lit (glow,
-- scanlines, animation, and the switches of each theme's own materials: embers, snow, rune glow, square corners). Tab Colors: "Your colors", five swatches with a color picker and a hex box, seeded from the
-- theme you start from. A pick applies at the next Reload UI (the footer counts it and names it); it never changes the
-- window you are looking at. Every row is built from the shared builders; the words are the mockup's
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

local function BaseItems()
    local items = {}
    for _, id in ipairs(Tokens.ORDER) do items[#items + 1] = { value = id, text = Tokens.THEMES[id].name } end
    return items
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
    local before = Tokens.CustomColors()[key]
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
        cancelFunc = function() Tokens.SetColor(key, before) Refresh() end,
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

-- One colour row: the label, its current chip and hex, then a PICK and a HEX button at the right.
local function ColorRow(content, color)
    local key, label, tip = color[1], color[2], color[3]
    local row = UI.Info(content, {
        label = label, tip = tip,
        value = function() return Tokens.Chip(Tokens.CustomColors()[key]) end,
    })
    local function Button(text, onClick)
        local b = I.MakeButton(row, { height = S.BTN_H, ring = C.violet, textColor = C.cyan, chamfer = 6, size = S.TEXT, text = text })
        b:SetWidth(S.Snap(TextOf(row, b.fsLabel) + 2 * S.BTN_PAD_X))
        I.HoverStyle(b, C.violet)
        b:SetScript("OnClick", function(self)
            if self:IsEnabled() then onClick() end
        end)
        return b
    end
    local hexBtn = Button("HEX", function()
        UI.Prompt(("Type the %s color as six hex digits, like #22e0ff."):format(label:lower()),
            Tokens.CustomColors()[key], function(text)
                local ok, reason = Tokens.SetColor(key, text or "")
                if not ok then return false, reason end
                Refresh()
            end)
    end)
    hexBtn:SetPoint("RIGHT", row, "RIGHT", 0, 0)
    local pickBtn = Button("PICK", function() OpenPicker(key) end)
    pickBtn:SetPoint("RIGHT", hexBtn, "LEFT", -S.CTL_GAP, 0)
    if row.fsValue then
        row.fsValue:ClearAllPoints()
        row.fsValue:SetPoint("RIGHT", pickBtn, "LEFT", -S.CTL_GAP, 0)
    end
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

-- Puts `spec` on a card: its textures and colours. "Your colors" is painted again on every refresh, its five can change.
local function PaintCard(card, spec)
    card.fsSpec = spec
    card.fsPlate:SetTexture(spec.fill)
    card.fsPlate:SetVertexColor(spec.plate[1], spec.plate[2], spec.plate[3], spec.plateAlpha or 1)
    card.fsEdge:SetTexture(spec.border)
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
    local on, c = card.fsSpec.id == Tokens.Picked(), card.fsSpec.line
    card.fsEdge:SetVertexColor(c[1], c[2], c[3], (on and 1) or (card.fsHover and 0.85) or 0.45)
    for _, t in ipairs(card.fsRing) do t:SetShown(on) end
end

local function BuildCard(holder, id)
    local spec = Tokens.Preview(id)
    local card = CreateFrame("Button", nil, holder)
    card:SetHeight(CARD_H)
    card.fsPlate = CardTexture(card, "BACKGROUND", spec.fill, spec.plate, spec.plateAlpha)
    card.fsEdge = CardTexture(card, "BORDER", spec.border, spec.line, 1)
    card.fsName = I.Label(card, spec.name:upper(), S.TEXT, { spec.acc[1], spec.acc[2], spec.acc[3], 1 })
    card.fsName:SetPoint("TOPLEFT", card, "TOPLEFT", 8, -6)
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
    PaintCard(card, spec)
    card:SetScript("OnEnter", function(self) self.fsHover = true PaintPicked(self) end)
    card:SetScript("OnLeave", function(self) self.fsHover = nil PaintPicked(self) end)
    card:SetScript("OnClick", function()
        Tokens.Pick(id)
        Refresh()
    end)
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
    local ids = {}
    for _, id in ipairs(Tokens.ORDER) do ids[#ids + 1] = id end
    ids[#ids + 1] = "custom"
    local rows = math.ceil(#ids / CARD_COLS)
    local holder = CreateFrame("Frame", nil, content)
    holder:SetHeight(rows * CARD_H + (rows - 1) * CARD_GAP + 2 * RING_OUT + 4)
    holder.fsCards = {}
    for _, id in ipairs(ids) do
        holder.fsCards[#holder.fsCards + 1] = BuildCard(holder, id)
    end
    holder.fsOnResize = function() LayCards(holder) end
    UI.Stack(content, holder)
    holder:SetScript("OnSizeChanged", function() LayCards(holder) end)
    LayCards(holder)
    CW.ThemeCards = holder.fsCards   -- the release check clicks one
    I.Track(function()
        for _, card in ipairs(holder.fsCards) do
            if card.fsSpec.id == "custom" then PaintCard(card, Tokens.Preview("custom")) end
            PaintPicked(card)
        end
    end)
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
        local theme = Tokens.THEMES[Tokens.Picked()]
        fs:SetText(theme and theme.short or "")
    end)
    line.fsWords = fs
    return UI.Stack(content, line)
end

-- Synthwave's Neon: a slider (theme.neon, 0 to 100) and a card under it that repaints as the slider moves, so the value can be
-- judged before the one Reload UI that applies it. The card is Synthwave's preview card with the colours, the glow and the
-- scanlines at the slider's value (Tokens.PreviewNeon); shown while Synthwave is the pick.
local NEON_CARD_H = 92

local function NeonCard(content)
    local holder = CreateFrame("Frame", nil, content)
    holder:SetHeight(NEON_CARD_H + 12)
    holder.fsWhen = function() return Tokens.Picked() == "synth" end
    local card = CreateFrame("Frame", nil, holder)
    card:SetPoint("TOPLEFT", holder, "TOPLEFT", 6, -6)
    card:SetPoint("BOTTOMRIGHT", holder, "BOTTOMRIGHT", -6, 6)
    local spec = Tokens.PreviewNeon(Tokens.Neon() or 100)
    local glow = card:CreateTexture(nil, "BACKGROUND", nil, -1)
    local pad = Theme.SLICE_CUT2_GLOW_PAD or 4
    glow:SetPoint("TOPLEFT", card, "TOPLEFT", -pad, pad)
    glow:SetPoint("BOTTOMRIGHT", card, "BOTTOMRIGHT", pad, -pad)
    glow:SetTexture(Theme.SLICE_CUT2_GLOW_TEXTURE)
    if glow.SetTextureSliceMargins then
        local m = Theme.SLICE_CUT2_GLOW_MARGIN or 10
        glow:SetTextureSliceMargins(m, m, m, m)
        if glow.SetTextureSliceMode and Enum and Enum.UITextureSliceMode then
            glow:SetTextureSliceMode(Enum.UITextureSliceMode.Stretched)
        end
    end
    local plate = CardTexture(card, "BACKGROUND", spec.fill, spec.plate, spec.plateAlpha)
    local edge = CardTexture(card, "BORDER", spec.border, spec.line, 1)
    local scan = card:CreateTexture(nil, "OVERLAY", nil, 7)
    scan:SetTexture(Theme.SCANLINE_TEXTURE, "REPEAT", "REPEAT")
    if scan.SetHorizTile then scan:SetHorizTile(true) scan:SetVertTile(true) end
    scan:SetPoint("TOPLEFT", card, "TOPLEFT", 3, -3)
    scan:SetPoint("BOTTOMRIGHT", card, "BOTTOMRIGHT", -3, 3)
    local name = I.Label(card, "", S.SMALL, { spec.acc[1], spec.acc[2], spec.acc[3], 1 })
    name:SetPoint("TOPLEFT", card, "TOPLEFT", 10, -8)
    local bars = {
        { CardBar(card, spec, spec.hp, 26, 12, spec.barFill, spec.barTile, 0.72), "hp" },
        { CardBar(card, spec, spec.mp, 44, 8, spec.barFill, spec.barTile, 0.45), "mp" },
        { CardBar(card, spec, spec.cast, 60, 14, Theme.FLAT_TEXTURE, false, 0.6), "cast" },
    }
    local function Lay()
        local w = card:GetWidth()
        if type(w) ~= "number" or w <= 0 then return end
        for _, bar in ipairs(rawget(card, "fsFills") or {}) do
            bar.fill:SetWidth(math.max(1, math.floor((w - 16) * bar.fraction)))
        end
    end
    card:SetScript("OnSizeChanged", Lay)
    holder.fsOnResize = Lay
    local function Paint()
        local v = Tokens.PreviewNeon(Tokens.Neon() or 100)
        plate:SetVertexColor(v.plate[1], v.plate[2], v.plate[3], v.plateAlpha)
        edge:SetVertexColor(v.line[1], v.line[2], v.line[3], 1)
        glow:SetVertexColor(v.glow[1], v.glow[2], v.glow[3], v.glow[4])
        scan:SetAlpha(v.scan)
        name:SetText(v.name:upper())
        name:SetTextColor(v.acc[1], v.acc[2], v.acc[3], 1)
        for i, entry in ipairs(bars) do
            local c = v[entry[2]]
            entry[1]:SetColorTexture(v.track[1], v.track[2], v.track[3], 1)
            local fill = card.fsFills[i] and card.fsFills[i].fill
            if fill then fill:SetVertexColor(c[1], c[2], c[3], 1) end
        end
    end
    UI.Stack(content, holder)
    Lay()
    I.Track(Paint)
    return holder
end

local function BuildPick(content)
    UI.Section(content, {
        title = "Theme",
        tip = "A theme sets the colors of the bars, frames, cast bar, data bar and panels, and which of the glow, scanlines and motion it keeps. Sizes, positions, text and fonts never change. It applies at the next Reload UI.",
        meta = function() return Tokens.Name() end,
    })
    BuildCards(content)
    BuildWords(content)
    UI.Slider(content, {
        label = "Neon", min = 0, max = 100, step = 5, fmt = "%d %%",
        when = function() return Tokens.Picked() == "synth" end,
        tip = "How loud Synthwave is. 100 is the look STUwave ships; lower mutes the colors, the glow and the scanlines, down to a quiet violet at 0. The card below shows it as you slide. It applies at the next Reload UI.",
        get = function() return Tokens.Neon() or 100 end,
        set = function(value)
            -- SetNeon also makes Synthwave the pick, so a late write from this row (its box saving as the row hides
            -- after another theme was clicked) would undo that pick (GitHub #3). Under another theme it writes nothing, quietly.
            if Tokens.Picked() ~= "synth" then return true end
            Tokens.SetNeon(value)
            return true
        end,
    })
    NeonCard(content)
    UI.Info(content, {
        label = "Colors", tip = "The five colors of the picked theme: accent, health, power, chrome, background.",
        value = function() return Tokens.Chips(Tokens.Picked()) end,
    })
    UI.Note(content, {
        text = "Your pick applies at the next Reload UI. Use Reload UI at the bottom of this window.",
        when = function() return Tokens.Pending() end,
    })
end

local function BuildEffects(content)
    UI.Section(content, { title = "Bars" })
    local looks = {}
    for _, l in ipairs(Tokens.BAR_LOOKS) do looks[#looks + 1] = { value = l[1], text = l[2] } end
    UI.Segmented(content, {
        label = "Bar look", options = looks,
        tip = "Theme means each theme's own fill. Pick one to force it on every bar. A frame that sets its own look in Frames still wins. It applies at the next Reload UI.",
        get = Tokens.BarLook,
        set = function(value)
            Tokens.SetBarLook(value)
            return true
        end,
    })
    UI.Section(content, { title = "Keep from theme" })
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

local function BuildColors(content)
    UI.Section(content, {
        title = "Your own colors",
        tip = "Touching any swatch makes a theme of your own, Your colors, on the shapes of the theme you started from. Panel fill, bar track and edges come from these five, so a set cannot come out unreadable by accident.",
        meta = function()
            local _, base = Tokens.CustomColors()
            return "based on " .. Tokens.THEMES[base].name
        end,
    })
    UI.Dropdown(content, {
        label = "Start from",
        tip = "Copies that theme's five colors into the swatches. Shapes, textures and animations stay the theme's.",
        get = function() local _, base = Tokens.CustomColors() return base end,
        text = function(value) return Tokens.THEMES[value] and Tokens.THEMES[value].name or tostring(value) end,
        items = BaseItems,
        set = function(base) Tokens.StartFrom(base) end,
    })
    for _, color in ipairs(Tokens.COLORS) do ColorRow(content, color) end
    UI.Value(content, function()
        local parts = {}
        for _, check in ipairs(Tokens.Checks()) do
            local ok = check[2] >= check[3]
            parts[#parts + 1] = ("%s |cff%s%.1f:1 %s|r"):format(check[1], ok and "39ff14" or "ff2e97", check[2],
                ok and "ok" or "too faint, raise it")
        end
        return table.concat(parts, "   ")
    end)
    UI.Acts(content, {
        label = "Your colors",
        buttons = {
            { text = "RESET COLORS", onClick = function() Tokens.ResetColors() end,
              confirm = "Put the five colors back to the theme you started from?" },
            { text = "THEME CODE...", onClick = function()
                UI.Prompt("Your theme code. Keep it, or paste another to use it.", Tokens.Code(), function(text)
                    if text == Tokens.Code() then return end
                    local ok, reason = Tokens.ApplyCode(text)
                    if not ok then return false, reason end
                    Refresh()
                end)
            end },
        },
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
        { key = "effects", label = "Effects", build = BuildEffects },
        { key = "colors", label = "Colors", build = BuildColors },
    },
})
