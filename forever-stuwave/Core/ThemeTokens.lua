-- Forever STUwave: Theme tokens
-- The six palettes (Synthwave, Viking, Shades, Ice, Fire, Minimalist) and "Your colors", and the one swap that applies the
-- picked one. Loads right after Config.lua and before every module, so the palette tokens in FS.Theme hold the picked values
-- by the time anything builds. A pick is saved in the profile (theme.id) and applies at the next Reload UI: the swap writes
-- the colour tables IN PLACE (every alias and every module that kept a reference sees the new value) and is never run twice.
-- Synthwave, the default, is not written at all: Theme.lua's own values stay exactly as they were.
--
-- Two things a module can read:
--   FS.Theme.fx / FS.Theme.FxOn(name): what the theme keeps lit (glow, scan, caret, march, glint, blink, rune, ember, spark,
--     flick, shine; Theme.fx.anim is the master). Minimalist keeps none; FS.Theme.minimal is true for it.
--   FS.Theme.look: the shape and fill the theme asks for (phase 2: the chrome textures read it; nothing draws from it yet).

local addonName, FS = ...

local Theme = FS.Theme
local Config = FS.Config
local Tokens = {}
FS.ThemeTokens = Tokens

-- The colour tokens a theme sets, in Theme.lua's names.
local TOKENS = {
    "COLOR_BG", "COLOR_BORDER", "COLOR_BAR_TRACK", "COLOR_BAR_BORDER", "COLOR_HEALTH", "COLOR_POWER",
    "COLOR_CARET_HEALTH", "COLOR_CARET_POWER", "COLOR_TARGET", "COLOR_GOLD", "COLOR_MUTED", "COLOR_MENU_TEXT",
    "COLOR_CAST_INTERRUPTIBLE",
}
Tokens.TOKENS = TOKENS

-- The palette slot (mockups/ui-themes-2026-11-25.html, THEMES.v) each token takes.
local SLOT = {
    COLOR_BG = "plate", COLOR_BORDER = "line", COLOR_BAR_TRACK = "track", COLOR_BAR_BORDER = "edge",
    COLOR_HEALTH = "hp", COLOR_POWER = "mp", COLOR_CARET_HEALTH = "caretH", COLOR_CARET_POWER = "caretP",
    COLOR_TARGET = "tgt", COLOR_GOLD = "gold", COLOR_MUTED = "mut", COLOR_MENU_TEXT = "acc",
    COLOR_CAST_INTERRUPTIBLE = "cast",
}
Tokens.SLOT = SLOT

-------------------------------------------------------------------------------
-- Colour helpers (hex strings in, { r, g, b, a } out)
-------------------------------------------------------------------------------

local function Hex2(hex)
    hex = hex:gsub("^#", "")
    if #hex == 3 then hex = hex:gsub(".", "%0%0") end
    return tonumber(hex:sub(1, 2), 16), tonumber(hex:sub(3, 4), 16), tonumber(hex:sub(5, 6), 16)
end

local function ValidHex(text)
    return type(text) == "string" and text:match("^#?%x%x%x%x%x%x$") ~= nil
end
Tokens.ValidHex = ValidHex

local function NormHex(text)
    return "#" .. text:gsub("^#", ""):lower()
end
Tokens.NormHex = NormHex

local function Rgb(hex, a)
    local r, g, b = Hex2(hex)
    return { r / 255, g / 255, b / 255, a or 1 }
end

local function ToHex(r, g, b)
    local function c(v) return math.max(0, math.min(255, math.floor(v + 0.5))) end
    return ("#%02x%02x%02x"):format(c(r), c(g), c(b))
end

local function Mix(a, b, t)
    local ar, ag, ab = Hex2(a)
    local br, bg, bb = Hex2(b)
    return ToHex(ar + (br - ar) * t, ag + (bg - ag) * t, ab + (bb - ab) * t)
end

local function Lum(hex)
    local r, g, b = Hex2(hex)
    local function lin(v)
        v = v / 255
        if v <= 0.03928 then return v / 12.92 end
        return ((v + 0.055) / 1.055) ^ 2.4
    end
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
end

function Tokens.Ratio(a, b)
    local l1, l2 = Lum(a), Lum(b)
    return (math.max(l1, l2) + 0.05) / (math.min(l1, l2) + 0.05)
end

local function Copy(t)
    local out = {}
    for k, v in pairs(t) do out[k] = type(v) == "table" and Copy(v) or v end
    return out
end

-------------------------------------------------------------------------------
-- The themes
-------------------------------------------------------------------------------

-- hex: the palette in the mockup's hex values ({ plate = { hex, alpha } for the panel fill }). fx: what the theme keeps lit.
-- look: the shape and fill (phase 2). Synthwave's TOKENS are not these hexes: they are Theme.lua's own values, snapshotted
-- below, so the default is exactly today's look to the last digit.
local ORDER = { "synth", "viking", "shades", "ice", "fire", "mini" }
local THEMES = {
    synth = {
        name = "Synthwave", short = "The look STUwave ships today.",
        hex = { plate = { "#1a1025", 0.80 }, line = "#a855f7", track = "#0a0416", edge = "#3a2168", acc = "#22e0ff",
            hp = "#ff2e97", mp = "#22e0ff", caretH = "#39ff14", caretP = "#ff4dd8", tgt = "#6a4cff", gold = "#ffd23f",
            mut = "#9d93c4", cast = "#22e0ff" },
        fx = { glowSize = 6, glowColor = { 0.659, 0.333, 0.969, 0.55 }, textGlow = true, scanAlpha = 0.25,
            caret = true, march = true, glint = true, blink = true, caretT = 1.2, marchT = 0.9 },
        look = { shape = { kind = "cut", p = 6, b = 3, k = 4, bw = 1 }, cast = "chevron", fill = "laser" },
    },
    viking = {
        name = "Viking", short = "Iron, worn wood and blood. Runes glow slowly.",
        hex = { plate = { "#1e1611", 0.94 }, line = "#6b6f78", track = "#120c09", edge = "#4a3a2c", acc = "#d9b45a",
            hp = "#b3262e", mp = "#6f9ec0", caretH = "#ff7a6a", caretP = "#cfe9ff", tgt = "#c0392b", gold = "#d9b45a",
            mut = "#a89678", cast = "#c9a24a" },
        fx = { glowSize = 0, glowColor = { 0, 0, 0, 0 }, textGlow = false, scanAlpha = 0, rune = true, march = true,
            marchT = 1.4 },
        look = { shape = { kind = "stair", p = 6, b = 2, k = 4, bw = 2 }, cast = "plank", fill = "planks", rivets = true,
            wood = true },
    },
    shades = {
        name = "Shades", short = "Same layout and cut corners, boring colors. Quiet at the end of a long night.",
        hex = { plate = { "#18161e", 0.92 }, line = "#6f6a85", track = "#0c0b10", edge = "#34313f", acc = "#a9b4c2",
            hp = "#b5656f", mp = "#5f8fa3", caretH = "#d9a0a7", caretP = "#a5c6d3", tgt = "#8a86b8", gold = "#c8b27a",
            mut = "#8b879a", cast = "#8fa3b3" },
        fx = { glowSize = 2, glowColor = { 0.435, 0.416, 0.522, 0.22 }, textGlow = false, scanAlpha = 0.06, caret = true,
            march = true, caretT = 2.6, marchT = 1.8 },
        look = { shape = { kind = "cut", p = 6, b = 3, k = 4, bw = 1 }, cast = "chevron", fill = "soft" },
    },
    ice = {
        name = "Ice", short = "Frost blue and white, faceted corners, a slow sheen across the bars.",
        hex = { plate = { "#0a1628", 0.84 }, line = "#9fdcff", track = "#050d1b", edge = "#2a5a8a", acc = "#bfeaff",
            hp = "#8fe3ff", mp = "#4d7dff", caretH = "#ffffff", caretP = "#d9e8ff", tgt = "#7fa8ff", gold = "#e6f7ff",
            mut = "#8fb0cc", cast = "#bfeaff" },
        fx = { glowSize = 5, glowColor = { 0.561, 0.890, 1, 0.45 }, textGlow = true, scanAlpha = 0, spark = true,
            shine = true, march = true, marchT = 2.2 },
        look = { shape = { kind = "crystal", p = 8, b = 3, k = 5, bw = 1 }, cast = "diamond", fill = "shards",
            innerHairline = true },
    },
    fire = {
        name = "Fire", short = "Embers, heat and a flickering fill. Blade corners, the mirror of the Synthwave cut.",
        hex = { plate = { "#1c0a06", 0.90 }, line = "#ff6a1f", track = "#120503", edge = "#6b2410", acc = "#ffb648",
            hp = "#ff3d1f", mp = "#ffd23f", caretH = "#fff1b0", caretP = "#fff1b0", tgt = "#ffd23f", gold = "#ffd23f",
            mut = "#c09070", cast = "#ff8a2a" },
        fx = { glowSize = 6, glowColor = { 1, 0.416, 0.122, 0.5 }, textGlow = true, scanAlpha = 0, ember = true, flick = true,
            march = true, caretT = 0.5, marchT = 0.55 },
        look = { shape = { kind = "blade", p = 8, b = 3, k = 5, bw = 1 }, cast = "flame", fill = "heat",
            emberWash = true },
    },
    mini = {
        name = "Minimalist", short = "Data and layout. No glow, no scanline, no motion. Square, 1 px, flat.",
        hex = { plate = { "#101013", 1 }, line = "#3d3d46", track = "#08080a", edge = "#2e2e35", acc = "#c9ccd6",
            hp = "#d6d9e0", mp = "#7e8cb0", caretH = "#ffffff", caretP = "#ffffff", tgt = "#9aa3c0", gold = "#cdbf8a",
            mut = "#8a8c98", cast = "#d6d9e0" },
        fx = { glowSize = 0, glowColor = { 0, 0, 0, 0 }, textGlow = false, scanAlpha = 0, minimal = true },
        look = { shape = { kind = "none", p = 0, b = 0, k = 0, bw = 1 }, cast = "solid", fill = "solid" },
    },
}
Tokens.THEMES = THEMES
Tokens.ORDER = ORDER
THEMES.custom = { name = "Your colors", short = "Your five colors on the shapes of the theme you started from." }

-- The animations each fx table may keep.
local ANIMS = { "caret", "march", "glint", "blink", "rune", "ember", "spark", "flick", "shine" }

-------------------------------------------------------------------------------
-- Settings
-------------------------------------------------------------------------------

local KEYS = {
    id = "theme.id", base = "theme.base", glow = "theme.glow", scan = "theme.scan", anim = "theme.anim",
    barlook = "theme.barlook", accent = "theme.accent", health = "theme.health", power = "theme.power", chrome = "theme.chrome", bg = "theme.bg",
}
Tokens.KEYS = KEYS
-- The five colours of "Your colors", in the order the page lists them: key, label, tip, and the palette slot a base theme
-- gives it when the box is empty.
Tokens.COLORS = {
    { "accent", "Accent", "Labels, highlights and the cast bar.", "acc" },
    { "health", "Health", "Health bars.", "hp" },
    { "power", "Power", "Mana, rage and energy bars.", "mp" },
    { "chrome", "Chrome", "Panel borders.", "line" },
    { "bg", "Background", "Panels and bar tracks.", "track" },
}

Config.RegisterDefault(KEYS.id, "synth")
Config.RegisterDefault(KEYS.base, "synth")
Config.RegisterDefault(KEYS.glow, true)
Config.RegisterDefault(KEYS.scan, true)
Config.RegisterDefault(KEYS.anim, true)
Config.RegisterDefault(KEYS.barlook, "theme")
for _, c in ipairs(Tokens.COLORS) do Config.RegisterDefault(KEYS[c[1]], "") end

local function Setting(key)
    local value = Config.Get(KEYS[key])
    return value
end

-- A pick that is not one of the seven falls back to Synthwave (a hand edited or newer saved file).
local function CleanId(id)
    if THEMES[id] then return id end
    return "synth"
end

local function CleanBase(id)
    if id ~= "custom" and THEMES[id] then return id end
    return "synth"
end

-- The hex of a base theme's slot ("track" is a plain hex, "plate" a { hex, alpha } pair).
local function SlotHex(id, slot)
    local v = THEMES[id].hex[slot]
    if type(v) == "table" then return v[1] end
    return v
end

-- The five hexes "Your colors" shows now: the box's own hex when it holds one, else the base theme's.
function Tokens.CustomColors()
    local picked = CleanId(Setting("id"))
    -- a picked theme's own colours show in the swatches; "Your colors" starts from the saved base
    local base = picked ~= "custom" and picked or CleanBase(Setting("base"))
    local out = {}
    for _, c in ipairs(Tokens.COLORS) do
        local own = Setting(c[1])
        out[c[1]] = ValidHex(own) and NormHex(own) or SlotHex(base, c[4])
    end
    return out, base
end

-- Everything "Your colors" derives from its five inputs, as a palette in the same shape as a theme's `hex`.
local function CustomHex(c)
    local bg = c.bg
    local light = Lum(bg) > 0.5
    local hex = {
        plate = { Mix(bg, "#ffffff", 0.04), 0.88 }, track = Mix(bg, "#000000", 0.35), line = c.chrome,
        edge = Mix(c.chrome, bg, 0.62), acc = c.accent, hp = c.health, mp = c.power,
        caretH = Mix(c.health, "#ffffff", 0.7), caretP = Mix(c.power, "#ffffff", 0.7),
        tgt = Mix(c.accent, c.chrome, 0.5), cast = c.accent, gold = Mix(c.accent, "#ffd23f", 0.5),
    }
    local fg = light and "#14101c" or Mix("#ffffff", c.accent, 0.12)
    hex.mut = Mix(fg, bg, 0.45)
    hex.fg = fg
    return hex
end
Tokens.CustomHex = CustomHex

-- The token values ({ [COLOR_X] = { r, g, b, a } }) of a hex palette.
local function TokensOf(hex)
    local out = {}
    for _, name in ipairs(TOKENS) do
        local v = hex[SLOT[name]]
        if type(v) == "table" then out[name] = Rgb(v[1], v[2]) else out[name] = Rgb(v) end
    end
    return out
end
Tokens.TokensOf = TokensOf

-- Today's values, copied before anything is written: Synthwave's tokens, and the way back.
local SYNTH_TOKENS = {}
for _, name in ipairs(TOKENS) do
    local v = Theme[name]
    if type(v) == "table" then SYNTH_TOKENS[name] = { v[1], v[2], v[3], v[4] == nil and 1 or v[4] } end
end
Tokens.SYNTH_TOKENS = SYNTH_TOKENS
local SYNTH_SCAN = Theme.SCANLINE_ALPHA

-- The tokens, fx and look of a pick: { tokens, fx, look, id, base }.
function Tokens.Resolve(id, base, custom, toggles)
    id = CleanId(id)
    base = CleanBase(base)
    toggles = toggles or {}
    local source = id == "custom" and THEMES[base] or THEMES[id]
    local tokens
    if id == "synth" then
        tokens = Copy(SYNTH_TOKENS)
    elseif id == "custom" then
        tokens = TokensOf(CustomHex(custom))
    else
        tokens = TokensOf(source.hex)
    end
    local sfx = source.fx
    local minimal = sfx.minimal == true
    local animOn = toggles.anim ~= false and not minimal
    local fx = {
        minimal = minimal,
        glow = toggles.glow ~= false and not minimal and sfx.glowSize > 0,
        scan = toggles.scan ~= false and not minimal and sfx.scanAlpha > 0,
        anim = animOn,
        glowSize = sfx.glowSize, glowColor = Copy(sfx.glowColor), textGlow = sfx.textGlow == true and toggles.glow ~= false,
        scanAlpha = sfx.scanAlpha, caretT = sfx.caretT or 1.2, marchT = sfx.marchT or 1,
    }
    for _, name in ipairs(ANIMS) do fx[name] = animOn and sfx[name] == true end
    return { tokens = tokens, fx = fx, look = Copy(source.look), id = id, base = base }
end

local applied = { id = "synth", signature = nil }
Tokens.applied = applied

-- One string for every theme setting, so "did the pick change since the swap ran" is one comparison.
function Tokens.Signature()
    local parts = {}
    local id = CleanId(Setting("id"))
    parts[1] = id
    for _, name in ipairs({ "glow", "scan", "anim" }) do parts[#parts + 1] = tostring(Setting(name)) end
    parts[#parts + 1] = Tokens.BarLook()
    if id == "custom" then
        parts[#parts + 1] = CleanBase(Setting("base"))
        local c = Tokens.CustomColors()
        for _, col in ipairs(Tokens.COLORS) do parts[#parts + 1] = c[col[1]] end
    end
    return table.concat(parts, "|")
end

-- True while the saved pick differs from what this session applied: the page lights its Reload UI row.
function Tokens.Pending()
    return applied.signature ~= nil and Tokens.Signature() ~= applied.signature
end

-- The look every bar wears: "theme" (each theme's own fill) or one of FrameHelpers.SetBarLook's names.
Tokens.BAR_LOOKS = {
    { "theme", "Theme" }, { "cut", "Cut" }, { "laser", "Laser" }, { "flat", "Flat" }, { "led", "LED" },
    { "slant", "Slant" }, { "chevron", "Chevron" }, { "stock", "Stock" },
}
local function CleanLook(value)
    for _, l in ipairs(Tokens.BAR_LOOKS) do
        if l[1] == value then return value end
    end
    return "theme"
end
function Tokens.BarLook() return CleanLook(Setting("barlook")) end
function Tokens.SetBarLook(value) return Config.Set(KEYS.barlook, CleanLook(value)) end

-- Per theme textures. Every Media path the Theme constants hold is kept the first time (Synthwave's), and a theme that baked
-- its own files under the same names (Core/ThemeChromeData.lua) gets those paths in their place. Synthwave puts them all back.
local MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
local originals, pieceSets
function Tokens.ApplyChrome(key)
    if not originals then
        originals = {}
        for name, v in pairs(Theme) do
            if type(v) == "string" and v:sub(1, #MEDIA) == MEDIA then originals[name] = v end
        end
    end
    local spec = FS.ThemeChrome and FS.ThemeChrome[key]
    -- the corner piece tables (size -> file) are rebuilt from the first set seen
    pieceSets = pieceSets or {
        fill = Theme.FILL_CUT_TEXTURES, anti = Theme.ANTI_CUT_TEXTURES, antiBR = Theme.ANTI_CUT_BR_TEXTURES,
        border = Theme.BORDER_CUT_TEXTURES, saved = {},
    }
    local map
    if spec then
        map = {}
        local root = MEDIA .. "themes\\" .. spec.dir .. "\\"
        for file in pairs(spec.files) do map[file] = root .. file end
    end
    Theme.texMap = map
    for name, v in pairs(originals) do
        Theme[name] = (map and map[v:sub(#MEDIA + 1)]) or v
    end
    local function remap(path)
        return (map and type(path) == "string" and path:sub(1, #MEDIA) == MEDIA and map[path:sub(#MEDIA + 1)]) or path
    end
    local pieces = pieceSets
    for name, tbl in pairs({ fill = pieces.fill, anti = pieces.anti, antiBR = pieces.antiBR }) do
        pieces.saved[name] = pieces.saved[name] or {}
        for c, path in pairs(tbl) do
            pieces.saved[name][c] = pieces.saved[name][c] or path
            tbl[c] = remap(pieces.saved[name][c])
        end
    end
    pieces.saved.border = pieces.saved.border or {}
    for c, byThickness in pairs(pieces.border) do
        pieces.saved.border[c] = pieces.saved.border[c] or { byThickness[1], byThickness[2] }
        for t = 1, 2 do
            if pieces.saved.border[c][t] then byThickness[t] = remap(pieces.saved.border[c][t]) end
        end
    end
    if spec and spec.barFill ~= nil then
        Theme.BAR_FILL_TEXTURE = MEDIA .. "themes\\" .. spec.dir .. "\\bar_fill.tga"
        Theme.BAR_FILL_TILE = spec.barFill == true
    else
        Theme.BAR_FILL_TEXTURE = Theme.FLAT_TEXTURE
        Theme.BAR_FILL_TILE = false
    end
end

-- The path of a theme's baked file (a name under Media/Textures), for the Theme page's preview cards: nil when the theme
-- keeps Synthwave's.
function Tokens.TexOf(id, file)
    local key = id
    if id == "custom" then key = CleanBase(Setting("base")) end
    local spec = FS.ThemeChrome and FS.ThemeChrome[key]
    if spec and (file == "bar_fill.tga" and spec.barFill ~= nil or spec.files[file]) then
        return MEDIA .. "themes\\" .. spec.dir .. "\\" .. file
    end
end

-- What a preview card of a theme draws: its colours as r, g, b (0..1) and the baked textures it would use (a path, or the
-- Synthwave file where it keeps it). The card never reads FS.Theme, so it shows a theme whatever is picked.
local SYNTH_FILES = {
    fill = "slice_cut2_fill.tga", border = "slice_cut2_border_c6.tga",
}
function Tokens.Preview(id)
    id = THEMES[id] and id or "synth"
    local key = id
    if id == "custom" then key = CleanBase(Setting("base")) end
    local colors = id == "custom" and Tokens.CustomColors() or nil
    local function rgb(hex)
        local r, g, b = Hex2(hex)
        return { r / 255, g / 255, b / 255 }
    end
    local function slot(name, s) return rgb(colors and colors[name] or SlotHex(key, s)) end
    local plate = THEMES[key].hex.plate
    local look = THEMES[key].look
    local out = {
        id = id, key = key, name = THEMES[id].name,
        plate = rgb(plate[1]), plateAlpha = plate[2],
        line = slot("chrome", "line"), track = slot("bg", "track"), acc = slot("accent", "acc"),
        hp = slot("health", "hp"), mp = slot("power", "mp"), cast = rgb(SlotHex(key, "cast")),
        shape = look.shape.kind, castKind = look.cast, margin = 6,
        fill = MEDIA .. SYNTH_FILES.fill, border = MEDIA .. SYNTH_FILES.border,
        barFill = Theme.FLAT_TEXTURE, barTile = false,
    }
    if colors then out.cast = out.acc end
    if key ~= "synth" then
        out.fill = Tokens.TexOf(key, SYNTH_FILES.fill) or out.fill
        out.border = Tokens.TexOf(key, SYNTH_FILES.border) or out.border
        local spec = FS.ThemeChrome and FS.ThemeChrome[key]
        if spec and spec.barFill ~= nil then
            out.barFill = MEDIA .. "themes\\" .. spec.dir .. "\\bar_fill.tga"
            out.barTile = spec.barFill == true
        end
    end
    return out
end

-- Writes `resolved` into FS.Theme. In place, so an alias or a kept reference follows; the two tokens that were the same
-- table as Power are made their own first, since a theme sets accent, cast and power apart.
function Tokens.Write(resolved)
    local function own(name, other)
        if Theme[name] == Theme[other] then Theme[name] = Copy(Theme[other]) end
    end
    if resolved.id ~= "synth" then
        own("COLOR_MENU_TEXT", "COLOR_POWER")
        own("COLOR_CAST_INTERRUPTIBLE", "COLOR_POWER")
        for _, name in ipairs(TOKENS) do
            local target, v = Theme[name], resolved.tokens[name]
            if type(target) == "table" and v then
                target[1], target[2], target[3], target[4] = v[1], v[2], v[3], v[4]
            end
        end
    end
    if resolved.id ~= "synth" and Theme.RebindColors then Theme.RebindColors() end
    Theme.fx = resolved.fx
    Theme.minimal = resolved.fx.minimal
    Theme.look = resolved.look
    Theme.themeId = resolved.id
    Theme.shapeKind = resolved.look and resolved.look.shape and resolved.look.shape.kind or "cut"
    Theme.barLook = CleanLook(Setting("barlook"))
    Tokens.ApplyChrome(resolved.id == "custom" and resolved.base or resolved.id)
    Theme.SCANLINE_ALPHA = resolved.fx.scan and (resolved.id == "synth" and SYNTH_SCAN or resolved.fx.scanAlpha) or 0
end

-- The swap, once, at load. A failure leaves Synthwave in place.
local function ApplySaved()
    if Config.EnsureLoaded then Config.EnsureLoaded() end
    local custom = Tokens.CustomColors()
    local resolved = Tokens.Resolve(Setting("id"), Setting("base"), custom,
        { glow = Setting("glow"), scan = Setting("scan"), anim = Setting("anim") })
    Tokens.Write(resolved)
    applied.id = resolved.id
    applied.signature = Tokens.Signature()
end

-- Saved settings reach the addon at its ADDON_LOADED, after every file has run (see Modules/Config/CLAUDE.md), so the swap
-- runs there. This frame registers after Config's own loader (Config.lua loads first), so the profile is already resolved,
-- and before every module's WhenOn gate (ModuleSwitch registers later), so modules build from the swapped tokens. A module
-- that copied a colour's numbers at file scope keeps Synthwave's; one that kept the table follows (see the handoff list).
local function RunApply()
    local ok, err = pcall(ApplySaved)
    if not ok then
        applied.signature = nil
        if FS.Layout and FS.Layout.ForwardError then FS.Layout.ForwardError(err) end
    end
end
Tokens.Apply = RunApply

local loader = CreateFrame("Frame")
loader:RegisterEvent("ADDON_LOADED")
loader:SetScript("OnEvent", function(self, event, name)
    if name ~= addonName or applied.signature ~= nil then return end
    self:UnregisterEvent("ADDON_LOADED")
    RunApply()
end)

-------------------------------------------------------------------------------
-- What the Theme page does to the saved pick (the page and the harness call these)
-------------------------------------------------------------------------------

local function ClearColors()
    for _, c in ipairs(Tokens.COLORS) do Config.Set(KEYS[c[1]], nil) end
end

-- The name shown for a pick (the saved one without an id).
function Tokens.Name(id)
    return THEMES[CleanId(id or Setting("id"))].name
end

-- The saved pick (theme.id, cleaned).
function Tokens.Picked()
    return CleanId(Setting("id"))
end

-- Picks a theme. A pick of the six also becomes the base "Your colors" starts from.
function Tokens.Pick(id)
    id = CleanId(id)
    if id ~= "custom" then
        Config.Set(KEYS.base, id)
        ClearColors()
    end
    return Config.Set(KEYS.id, id)
end

-- Sets one of the five colours. Touching any swatch makes "Your colors", based on the theme that was picked.
function Tokens.SetColor(key, hex)
    if not ValidHex(hex) then return false, "A color is six hex digits, like #22e0ff." end
    local known = false
    for _, c in ipairs(Tokens.COLORS) do
        if c[1] == key then known = true end
    end
    if not known then return false, "Unknown color." end
    local id = CleanId(Setting("id"))
    if id ~= "custom" then
        -- the five start as the picked theme's, so a swatch edit changes only the one it touched
        Config.Set(KEYS.base, id)
        ClearColors()
        Config.Set(KEYS.id, "custom")
    end
    return Config.Set(KEYS[key], NormHex(hex))
end

-- "Start from": copies a theme's five colours into the swatches.
function Tokens.StartFrom(base)
    if not THEMES[base] or base == "custom" then return false end
    ClearColors()
    Config.Set(KEYS.base, base)
    return Config.Set(KEYS.id, "custom")
end

function Tokens.ResetColors()
    ClearColors()
    return true
end

-- "STU1:" and the five hexes (without the #) joined by dashes, then the base theme: a code to keep or paste elsewhere.
function Tokens.Code()
    local c, base = Tokens.CustomColors()
    local parts = {}
    for _, col in ipairs(Tokens.COLORS) do parts[#parts + 1] = c[col[1]]:sub(2) end
    return "STU1:" .. table.concat(parts, "-") .. ":" .. base
end

function Tokens.ApplyCode(text)
    local hexes, base
    if type(text) == "string" then hexes, base = text:match("^%s*STU1:([%x%-]+):?(%a*)%s*$") end
    if not hexes then return false, "That is not a theme code." end
    local list = {}
    for h in hexes:gmatch("%x+") do list[#list + 1] = h end
    local bad = #list ~= #Tokens.COLORS
    for _, h in ipairs(list) do
        if #h ~= 6 then bad = true end
    end
    if bad then return false, "A theme code holds five colors." end
    if base == "" or not THEMES[base] or base == "custom" then base = "synth" end
    ClearColors()
    Config.Set(KEYS.base, base)
    for i, col in ipairs(Tokens.COLORS) do Config.Set(KEYS[col[1]], "#" .. list[i]:lower()) end
    Config.Set(KEYS.id, "custom")
    return true
end

-- The three legibility lines under the swatches: { label, ratio, minimum }.
function Tokens.Checks()
    local c = Tokens.CustomColors()
    local hex = CustomHex(c)
    return {
        { "Health on its track", Tokens.Ratio(c.health, hex.track), 3 },
        { "Power on its track", Tokens.Ratio(c.power, hex.track), 3 },
        { "Text on panel", Tokens.Ratio(hex.fg, hex.plate[1]), 4.5 },
    }
end

-- The five colours of a pick as chips (texture escapes), for one line of the page.
function Tokens.Chips(id)
    id = CleanId(id or Setting("id"))
    local c
    if id == "custom" then
        c = Tokens.CustomColors()
    else
        c = {}
        for _, col in ipairs(Tokens.COLORS) do c[col[1]] = SlotHex(id, col[4]) end
    end
    local out = {}
    for _, col in ipairs(Tokens.COLORS) do
        local r, g, b = Hex2(c[col[1]])
        out[#out + 1] = ("|TInterface\\Buttons\\WHITE8x8:12:24:0:0:8:8:0:8:0:8:%d:%d:%d|t"):format(r, g, b)
    end
    return table.concat(out, " ")
end

-- A colour box's hex as a chip and its text, for the Colors rows.
function Tokens.Chip(hex)
    local r, g, b = Hex2(hex)
    return ("|TInterface\\Buttons\\WHITE8x8:12:24:0:0:8:8:0:8:0:8:%d:%d:%d|t %s"):format(r, g, b, hex:upper())
end
