-- Forever STUwave: Config page, Theme
-- One saved pick restyles the HUD's colours (Core/ThemeTokens.lua). Tab Pick: the seven themes, what the pick keeps lit
-- (glow, scanlines, animation). Tab Colors: "Your colors", five swatches with a color picker and a hex box, seeded from the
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
if not Tokens then return end

local function Say(text)
    if I.Say then I.Say(text) end
end

local function Refresh()
    CW.RefreshAll()
end

local function PickOptions()
    local options = {}
    for _, id in ipairs(Tokens.ORDER) do options[#options + 1] = { value = id, text = Tokens.THEMES[id].name } end
    options[#options + 1] = { value = "custom", text = Tokens.THEMES.custom.name }
    return options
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

local function BuildPick(content)
    UI.Section(content, {
        title = "Theme",
        tip = "A theme sets the colors of the bars, frames, cast bar, data bar and panels, and which of the glow, scanlines and motion it keeps. Sizes, positions, text and fonts never change. It applies at the next Reload UI.",
        meta = function() return Tokens.Name(Tokens.Picked()) end,
    })
    UI.Segmented(content, {
        label = "Theme", options = PickOptions(),
        get = Tokens.Picked,
        set = function(id)
            Tokens.Pick(id)
            return true
        end,
    })
    UI.Info(content, {
        label = "Colors", tip = "The five colors of the picked theme: accent, health, power, chrome, background.",
        value = function() return Tokens.Chips(Tokens.Picked()) end,
    })
    UI.Value(content, function()
        local theme = Tokens.THEMES[Tokens.Picked()]
        return theme and theme.short or ""
    end)
    UI.Note(content, {
        text = "Your pick applies at the next Reload UI. Use Reload UI at the bottom of this window.",
        when = function() return Tokens.Pending() end,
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
        label = "Animations", key = Tokens.KEYS.anim,
        tip = "Off freezes the theme's own motion: caret pulse, cast bar march, embers, sparkle, rune glow. Cast progress still fills. Minimalist keeps none of these whatever this says.",
    })
end

local function BuildColors(content)
    UI.Section(content, {
        title = "Your own colors",
        tip = "Touching any swatch makes a seventh theme, Your colors, on the shapes of the theme you started from. Panel fill, bar track and edges come from these five, so a set cannot come out unreadable by accident.",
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
    key = "theme", label = "Theme", group = "GENERAL", order = 0,
    tabs = {
        { key = "pick", label = "Pick", build = BuildPick },
        { key = "colors", label = "Colors", build = BuildColors },
    },
})
