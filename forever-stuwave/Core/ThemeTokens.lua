-- Forever STUwave: Theme tokens
-- The ten palettes (Synthwave, Viking, Runestone, Classic, Keep, Tome, Shades, Ice, Fire, Minimalist) and "Your colors", and the one swap that applies the
-- picked one. Loads right after Config.lua and before every module, so the palette tokens in FS.Theme hold the picked values
-- by the time anything builds. A pick is saved in the profile (theme.id) and applies at the next Reload UI: the swap writes
-- the colour tables IN PLACE (every alias and every module that kept a reference sees the new value) and is never run twice.
-- Synthwave, the default, is not written at all: Theme.lua's own values stay exactly as they were.
--
-- Two things a module can read:
--   FS.Theme.fx / FS.Theme.FxOn(name): what the theme keeps lit (glow, scan, caret, march, glint, blink, rune, ember, snow,
--     flick, shine; Theme.fx.anim is the master, glowScale thins every glow, haloScale only the Console halo). Minimalist keeps
--     none; FS.Theme.minimal is true for it.
--   FS.Theme.look: the shape, fill and rune band the theme asks for; FS.Theme.materialsId is the theme whose materials
--     (Core/ThemeMaterials.lua) are drawn; FS.Theme.consoleFill the Console's own two fill stops (nil: the plate recipe).

local addonName, FS = ...

local Theme = FS.Theme
local Config = FS.Config
local Tokens = {}
FS.ThemeTokens = Tokens

-- The colour tokens a theme sets, in Theme.lua's names.
local TOKENS = {
    "COLOR_BG", "COLOR_BORDER", "COLOR_BAR_TRACK", "COLOR_BAR_BORDER", "COLOR_HEALTH", "COLOR_POWER",
    "COLOR_CARET_HEALTH", "COLOR_CARET_POWER", "COLOR_TARGET", "COLOR_GOLD", "COLOR_MUTED", "COLOR_MENU_TEXT",
    "COLOR_CAST_INTERRUPTIBLE", "COLOR_FRIEND",
}
Tokens.TOKENS = TOKENS

-- The palette slot (mockups/ui-themes-2026-11-25.html, THEMES.v) each token takes.
local SLOT = {
    COLOR_BG = "plate", COLOR_BORDER = "line", COLOR_BAR_TRACK = "track", COLOR_BAR_BORDER = "edge",
    COLOR_HEALTH = "hp", COLOR_POWER = "mp", COLOR_CARET_HEALTH = "caretH", COLOR_CARET_POWER = "caretP",
    COLOR_TARGET = "tgt", COLOR_GOLD = "gold", COLOR_MUTED = "mut", COLOR_MENU_TEXT = "acc",
    COLOR_CAST_INTERRUPTIBLE = "cast", COLOR_FRIEND = "friend",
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
-- Shades is not in the picker: it is the 0 % end of Synthwave's Neon slider (theme.neon), kept as a palette so the slider has
-- somewhere to blend to and a saved "shades" pick still resolves exactly as before (Tokens.Neon reads it as Synthwave at 0).
local ORDER = { "synth", "viking", "runestone", "classic", "keep", "tome", "ice", "fire", "mini" }
-- console: the top and bottom stops of the Console's chassis fill, where the theme's own fill is not the plate mixed toward the
-- line (Shades, Ice, Fire and the flat Viking, Runestone and Minimalist plates). runeBand: design px of the tier the Console
-- tab grows by to hold a row of runes (Core/ThemeMaterials.lua draws it).
local THEMES = {
    synth = {
        name = "Synthwave", short = "The look STUwave ships today.",
        hex = { plate = { "#1a1025", 0.80 }, line = "#a855f7", track = "#0a0416", edge = "#3a2168", acc = "#22e0ff",
            hp = "#ff2e97", mp = "#22e0ff", caretH = "#39ff14", caretP = "#ff4dd8", tgt = "#6a4cff", gold = "#ffd23f",
            mut = "#9d93c4", cast = "#22e0ff", friend = "#39ff14" },
        fx = { glowSize = 6, glowColor = { 0.659, 0.333, 0.969, 0.55 }, textGlow = true, scanAlpha = 0.25,
            caret = true, march = true, glint = true, blink = true, caretT = 1.2, marchT = 0.9 },
        look = { shape = { kind = "cut", p = 6, b = 3, k = 4, bw = 1 }, cast = "chevron", fill = "laser" },
    },
    viking = {
        name = "Viking", short = "Hearth iron: soot plates, a thin bronze double line and corner brackets, runes carved on the console tab.",
        hex = { plate = { "#0f0e0d", 0.94 }, line = "#a07a44", track = "#0c0b0a", edge = "#6e5330", acc = "#caa06a",
            hp = "#c23a40", mp = "#6f9ec0", caretH = "#ff7a6a", caretP = "#cfe9ff", tgt = "#c0392b", gold = "#e0b955",
            mut = "#a89678", cast = "#c9a24a", friend = "#6fae6a" },
        console = { top = "#0f0e0d", bottom = "#0f0e0d" },
        fx = { glowSize = 0, glowColor = { 0, 0, 0, 0 }, textGlow = false, scanAlpha = 0, rune = true, march = true,
            marchT = 1.4 },
        look = { shape = { kind = "stair", p = 6, b = 2, k = 4, bw = 2 }, cast = "plank", fill = "iron", runeBand = 8 },
    },
    runestone = {
        name = "Runestone", short = "The Viking layout in charcoal stone: pale engraved lines, runes painted red and glowing softly.",
        hex = { plate = { "#1d1e22", 0.94 }, line = "#8d9199", track = "#0c0b0a", edge = "#6b6f78", acc = "#c9ccd2",
            hp = "#c23a40", mp = "#6f9ec0", caretH = "#ff7a6a", caretP = "#cfe9ff", tgt = "#c0392b", gold = "#e0b955",
            mut = "#9aa0aa", cast = "#c9a24a", friend = "#6fae6a" },
        console = { top = "#1d1e22", bottom = "#1d1e22" },
        fx = { glowSize = 0, glowColor = { 0, 0, 0, 0 }, textGlow = false, scanAlpha = 0, rune = true, march = true,
            marchT = 1.4 },
        look = { shape = { kind = "stair", p = 6, b = 2, k = 4, bw = 2 }, cast = "plank", fill = "iron", runeBand = 8 },
    },
    classic = {
        name = "Classic", short = "The game's own bronze frames, dark leather, gold text, red buttons and shiny bars, over a stone hall.",
        hex = { plate = { "#1b1817", 0.94 }, line = "#8a683f", track = "#0d0906", edge = "#6b5133", acc = "#ffd100",
            hp = "#4cb02c", mp = "#2b62d9", caretH = "#e6ffd9", caretP = "#dce6ff", tgt = "#b3170c", gold = "#ffd100",
            mut = "#a8977f", cast = "#ffb300", friend = "#1eff00" },
        console = { top = "#241910", bottom = "#120b07" },
        fx = { glowSize = 0, glowColor = { 0, 0, 0, 0 }, textGlow = false, scanAlpha = 0, march = true, marchT = 1.4 },
        look = { shape = { kind = "bevel", p = 6, b = 2, k = 4, bw = 2 }, cast = "solid", fill = "gloss",
            xpRamp = { { 0.34, 0, 0.33 }, { 0.58, 0, 0.55 }, { 0.80, 0.28, 0.77 } },
            xpRested = { { 0.05, 0.22, 0.78 }, { 0.10, 0.32, 0.92 }, { 0.32, 0.54, 1 } }, xpReserve = { 0.24, 0.04, 0.27, 0.85 } },
    },
    keep = {
        name = "Keep", short = "A castle hall: dark oak boards in riveted iron straps, square corners, crimson cloth and a gold edged runner on the flagstones.",
        hex = { plate = { "#2b1d12", 0.94 }, line = "#757b86", track = "#110b07", edge = "#4a3520", acc = "#e6c98a",
            hp = "#b3202a", mp = "#4f7fb5", caretH = "#ffd9b0", caretP = "#dcecff", tgt = "#a31c26", gold = "#e0b04a",
            mut = "#a08a6c", cast = "#e0a03a", friend = "#7fbf5a" },
        console = { top = "#332315", bottom = "#1a110a" },
        fx = { glowSize = 0, glowColor = { 0, 0, 0, 0 }, textGlow = false, scanAlpha = 0, march = true, marchT = 1.4 },
        look = { shape = { kind = "none", p = 0, b = 0, k = 0, bw = 2 }, cast = "solid", fill = "gloss",
            xpRamp = { { 0.45, 0.28, 0.05 }, { 0.70, 0.47, 0.12 }, { 0.90, 0.70, 0.28 } },
            xpRested = { { 0.10, 0.22, 0.40 }, { 0.20, 0.38, 0.60 }, { 0.42, 0.62, 0.86 } }, xpReserve = { 0.26, 0.12, 0.05, 0.85 } },
    },
    tome = {
        name = "Tome", short = "A bound spellbook: oxblood leather, a gold tooled line, scooped corners with gold fittings, over a gold lattice.",
        hex = { plate = { "#2a1210", 0.94 }, line = "#c9a04a", track = "#140807", edge = "#8a6a34", acc = "#e8c777",
            hp = "#a8242c", mp = "#3c6f9c", caretH = "#ffe0c0", caretP = "#d6ecff", tgt = "#9c2a24", gold = "#f0cf7c",
            mut = "#b0927a", cast = "#d9a441", friend = "#7fbf6a" },
        console = { top = "#341613", bottom = "#190a09" },
        fx = { glowSize = 0, glowColor = { 0, 0, 0, 0 }, textGlow = false, scanAlpha = 0, march = true, marchT = 1.4 },
        look = { shape = { kind = "scoop", p = 6, b = 2, k = 4, bw = 2 }, cast = "solid", fill = "gloss",
            xpRamp = { { 0.07, 0.22, 0.13 }, { 0.16, 0.42, 0.26 }, { 0.36, 0.69, 0.48 } },
            xpRested = { { 0.08, 0.22, 0.36 }, { 0.16, 0.38, 0.56 }, { 0.38, 0.62, 0.82 } }, xpReserve = { 0.05, 0.15, 0.10, 0.85 } },
    },
    shades = {
        name = "Shades", short = "Synthwave with the volume turned down: the same shapes, glow and motion in muted colors.",
        hex = { plate = { "#181226", 0.84 }, line = "#8a6bb5", track = "#0b0816", edge = "#2f2850", acc = "#62aebd",
            hp = "#c26a92", mp = "#5aa3b3", caretH = "#86b880", caretP = "#b87aa8", tgt = "#7a6cc0", gold = "#c4ae6e",
            mut = "#8b84a6", cast = "#62aebd", friend = "#86b880" },
        console = { top = "#261e3e", bottom = "#0d0a18" },
        fx = { glowSize = 2, glowColor = { 0.541, 0.420, 0.710, 0.18 }, glowScale = 0.33, textGlow = true, scanAlpha = 0.08,
            caret = true, march = true, glint = true, blink = true, caretT = 1.2, marchT = 0.9 },
        look = { shape = { kind = "cut", p = 6, b = 3, k = 4, bw = 1 }, cast = "chevron", fill = "laser" },
    },
    ice = {
        name = "Ice", short = "Crisp 1 px frost on deep navy: dotted rails, icicles, ice crystals and falling snow.",
        hex = { plate = { "#06122a", 0.88 }, line = "#9ff0ff", track = "#050d1b", edge = "#2a5a8a", acc = "#c8faff",
            hp = "#9ff0ff", mp = "#4d7dff", caretH = "#ffffff", caretP = "#d9e8ff", tgt = "#7fa8ff", gold = "#e6f7ff",
            mut = "#8fb0cc", cast = "#c8faff", friend = "#5de6a0" },
        console = { top = "#0a1a38", bottom = "#040a18" },
        fx = { glowSize = 5, glowColor = { 0.624, 0.941, 1, 0.45 }, textGlow = true, scanAlpha = 0, snow = true,
            shine = true, march = true, marchT = 2.2 },
        look = { shape = { kind = "stair", p = 6, b = 2, k = 4, bw = 1 }, cast = "diamond", fill = "shards" },
    },
    fire = {
        name = "Fire", short = "Charred plates with ember cracks, heat rising from every foot, blade corners and drifting embers.",
        hex = { plate = { "#1c0a06", 0.90 }, line = "#ff6a1f", track = "#120503", edge = "#6b2410", acc = "#ffb648",
            hp = "#ff3d1f", mp = "#ffd23f", caretH = "#fff1b0", caretP = "#fff1b0", tgt = "#ffd23f", gold = "#ffd23f",
            mut = "#c09070", cast = "#ff8a2a", friend = "#8be04e" },
        console = { top = "#1c0c08", bottom = "#0c0403" },
        fx = { glowSize = 4, glowColor = { 1, 0.416, 0.122, 0.3 }, haloScale = 0.5, textGlow = true, scanAlpha = 0, ember = true,
            flick = true, march = true, caretT = 0.5, marchT = 0.55 },
        look = { shape = { kind = "blade", p = 8, b = 3, k = 5, bw = 1 }, cast = "flame", fill = "heat",
            emberWash = true, chatEdge = "line", presetColors = { "amber", "red" },
            xpRamp = { "COLOR_HEALTH", "COLOR_HEALTH", "COLOR_BORDER" } },
    },
    mini = {
        name = "Minimalist", short = "Tokyo Night colors, flat and 1 px with cut corners. No glow, no scanline, no motion.",
        hex = { plate = { "#1a1b26", 1 }, line = "#565f89", track = "#16161e", edge = "#292e42", acc = "#7dcfff",
            hp = "#f7768e", mp = "#7aa2f7", caretH = "#9ece6a", caretP = "#bb9af7", tgt = "#9d7cd8", gold = "#e0af68",
            mut = "#737aa2", cast = "#7aa2f7", friend = "#9ece6a" },
        console = { top = "#1a1b26", bottom = "#1a1b26" },
        fx = { glowSize = 0, glowColor = { 0, 0, 0, 0 }, textGlow = false, scanAlpha = 0, minimal = true },
        look = { shape = { kind = "cut", p = 6, b = 3, k = 4, bw = 1 }, cast = "solid", fill = "solid",
            squareShape = { kind = "none", p = 0, b = 0, k = 0, bw = 1 } },
    },
}
Tokens.THEMES = THEMES
Tokens.ORDER = ORDER
THEMES.custom = { name = "Your colors", short = "Your five colors on the shapes of the theme you started from." }

-- The animations each fx table may keep.
local ANIMS = { "caret", "march", "glint", "blink", "rune", "ember", "snow", "flick", "shine" }
-- The effects of the materials (particles and motion) that have a switch of their own on the Theme page; each is on unless
-- its switch is off. The master "Animations" switch still turns every one of them off.
local EFFECT_KEYS = { "ember", "snow", "flick", "shine", "rune" }
Tokens.EFFECT_KEYS = EFFECT_KEYS

-------------------------------------------------------------------------------
-- Settings
-------------------------------------------------------------------------------

local KEYS = {
    id = "theme.id", base = "theme.base", glow = "theme.glow", scan = "theme.scan", anim = "theme.anim",
    barlook = "theme.barlook", accent = "theme.accent", health = "theme.health", power = "theme.power", chrome = "theme.chrome", bg = "theme.bg",
    square = "theme.square", ember = "theme.ember", snow = "theme.snow", flick = "theme.flick", shine = "theme.shine",
    rune = "theme.rune", neon = "theme.neon", saved = "theme.saved",
}
Tokens.KEYS = KEYS
-- The five colours of "Your colors", in the order the page lists them: key, label (what it paints), tip, and the palette slot a base theme
-- gives it when the box is empty.
Tokens.COLORS = {
    { "accent", "Highlights", "Headings, lit labels and the cast bar.", "acc" },
    { "health", "Health bars", "The health bar on every frame.", "hp" },
    { "power", "Power bars", "Mana, rage and energy bars.", "mp" },
    { "chrome", "Borders", "The line around every panel and frame.", "line" },
    { "bg", "Backgrounds", "Panels, and the empty part of every bar.", "track" },
}

Config.RegisterDefault(KEYS.id, "synth")
Config.RegisterDefault(KEYS.base, "synth")
Config.RegisterDefault(KEYS.glow, true)
Config.RegisterDefault(KEYS.scan, true)
Config.RegisterDefault(KEYS.anim, true)
Config.RegisterDefault(KEYS.barlook, "theme")
Config.RegisterDefault(KEYS.square, false)
Config.RegisterDefault(KEYS.neon, 100)

-- Reduced motion: the class modules, the console keys and the backdrops read ForeverSTUwaveDB.reducedMotion as they draw, so the
-- setting writes it at load and whenever it changes.
Tokens.MOTION = { key = "hud.reducedMotion", default = false }
Config.RegisterDefault(Tokens.MOTION.key, Tokens.MOTION.default)
function Tokens.ApplyMotion()
    ForeverSTUwaveDB = ForeverSTUwaveDB or {}
    ForeverSTUwaveDB.reducedMotion = Config.Get(Tokens.MOTION.key) == true or nil
end
if Config.OnChange then Config.OnChange(Tokens.MOTION.key, Tokens.ApplyMotion) end
for _, name in ipairs(EFFECT_KEYS) do Config.RegisterDefault(KEYS[name], true) end
for _, c in ipairs(Tokens.COLORS) do Config.RegisterDefault(KEYS[c[1]], "") end

local function Setting(key)
    local value = Config.Get(KEYS[key])
    return value
end

-- A pick that is not one of the themes falls back to Synthwave (a hand edited or newer saved file).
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
        friend = light and "#2f9e44" or "#4fdc6a",   -- a friendly bar is green on any ground; none of the five colours is one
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

-------------------------------------------------------------------------------
-- Neon: Synthwave's volume, 100 (Synthwave as it ships) down to 0 (Shades)
-------------------------------------------------------------------------------

-- The Neon steps the baked textures come in (Media/Textures/themes/neon<N>/, tools/assets/generate_theme_chrome.py): a value
-- wears the nearest step's files, 0 wears Shades' own and 100 Synthwave's. Colours, glow and scanlines blend at every value.
Tokens.NEON_STEPS = { 25, 50, 75 }
-- Synthwave's Console plate stops (Modules/ActionBars/Console.lua FILL_TOP / FILL_BOT), the 100 end of the Console blend.
local SYNTH_CONSOLE = { top = { 45 / 255, 27 / 255, 78 / 255 }, bottom = { 11 / 255, 6 / 255, 20 / 255 } }

local function CleanNeon(value)
    value = tonumber(value)
    if not value or value ~= value then return 100 end
    value = math.floor(value / 5 + 0.5) * 5
    return math.max(0, math.min(100, value))
end
Tokens.CleanNeon = CleanNeon

local function Lerp(a, b, t) return a + (b - a) * t end
local function LerpRgb(a, b, t)
    local out = {}
    for i = 1, math.max(#a, #b) do
        local x, y = a[i] == nil and 1 or a[i], b[i] == nil and 1 or b[i]
        out[i] = Lerp(x, y, t)
    end
    return out
end

-- The chrome folder a Neon value wears: "synth" (Synthwave's own files), "shades", or "neon25" / "neon50" / "neon75".
function Tokens.NeonChrome(neon)
    neon = CleanNeon(neon)
    if neon >= 100 then return "synth" end
    local best, bestD = "shades", neon
    for _, step in ipairs(Tokens.NEON_STEPS) do
        local d = math.abs(neon - step)
        if d < bestD then best, bestD = "neon" .. step, d end
    end
    return best
end

-- Shades' resolve with every colour, the glow, the scanlines and the Console plate moved back toward Synthwave by `neon`
-- (0 = Shades exactly). The result is a "shades" pick to every module (a picked theme follows the tokens), worn on the
-- nearest baked step.
local function BlendNeon(shades, neon)
    local t = 1 - neon / 100            -- 0 = Synthwave, 1 = Shades
    if t >= 1 then return shades end
    for _, name in ipairs(TOKENS) do
        local a, b = SYNTH_TOKENS[name], shades.tokens[name]
        if a and b then shades.tokens[name] = LerpRgb(a, b, t) end
    end
    local fx, synthFx = shades.fx, THEMES.synth.fx
    fx.glowSize = Lerp(synthFx.glowSize, fx.glowSize, t)
    fx.glowColor = LerpRgb(synthFx.glowColor, fx.glowColor, t)
    fx.glowScale = Lerp(1, fx.glowScale or 1, t)
    fx.scanAlpha = Lerp(SYNTH_SCAN or synthFx.scanAlpha, fx.scanAlpha, t)
    if shades.consoleFill then
        shades.consoleFill = {
            top = LerpRgb(SYNTH_CONSOLE.top, shades.consoleFill.top, t),
            bottom = LerpRgb(SYNTH_CONSOLE.bottom, shades.consoleFill.bottom, t),
        }
    end
    local chrome = Tokens.NeonChrome(neon)
    shades.chrome = chrome
    shades.neon = neon
    return shades
end

-- The Neon a pick asks for: the saved value under Synthwave, 0 for a saved Shades pick (the old seventh theme), nil otherwise.
function Tokens.Neon()
    local raw = Setting("id")
    if raw == "shades" then return 0 end
    if CleanId(raw) ~= "synth" then return nil end
    return CleanNeon(Setting("neon"))
end

-- Sets the Neon (a Synthwave pick; a saved Shades pick becomes Synthwave at that value).
function Tokens.SetNeon(value)
    Config.Set(KEYS.id, "synth")
    Config.Set(KEYS.base, "synth")
    return Config.Set(KEYS.neon, CleanNeon(value))
end

-- The tokens, fx and look of a pick: { tokens, fx, look, id, base, chrome, materials, consoleFill }. `chrome` is the key of
-- the baked chrome set worn (Minimalist with square corners wears "minisq"), `materials` the theme whose materials are drawn.
function Tokens.Resolve(id, base, custom, toggles, neon)
    if CleanId(id) == "synth" and neon ~= nil and CleanNeon(neon) < 100 then
        return BlendNeon(Tokens.Resolve("shades", base, custom, toggles), CleanNeon(neon))
    end
    id = CleanId(id)
    base = CleanBase(base)
    toggles = toggles or {}
    local source = id == "custom" and THEMES[base] or THEMES[id]
    local sourceId = id == "custom" and base or id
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
        scanAlpha = sfx.scanAlpha, caretT = sfx.caretT or 1.2, marchT = sfx.marchT or 1, glowScale = sfx.glowScale,
        haloScale = sfx.haloScale,
    }
    for _, name in ipairs(ANIMS) do fx[name] = animOn and sfx[name] == true end
    for _, name in ipairs(EFFECT_KEYS) do
        if toggles[name] == false then fx[name] = false end
    end
    local look = Copy(source.look)
    local square = toggles.square == true and sourceId == "mini"
    if square and look.squareShape then look.shape = Copy(look.squareShape) end
    look.squareShape = nil
    local consoleFill
    if id ~= "custom" and id ~= "synth" and source.console then
        consoleFill = { top = Rgb(source.console.top), bottom = Rgb(source.console.bottom) }
    end
    return { tokens = tokens, fx = fx, look = look, id = id, base = base, chrome = square and "minisq" or sourceId,
        materials = sourceId, consoleFill = consoleFill }
end

local applied = { id = "synth", signature = nil }
Tokens.applied = applied

-- One string for every theme setting, so "did the pick change since the swap ran" is one comparison.
function Tokens.Signature()
    local parts = {}
    local id = CleanId(Setting("id"))
    parts[1] = id
    for _, name in ipairs({ "glow", "scan", "anim", "square", "ember", "snow", "flick", "shine", "rune" }) do
        parts[#parts + 1] = tostring(Setting(name))
    end
    parts[#parts + 1] = Tokens.BarLook()
    if id == "synth" then parts[#parts + 1] = tostring(Tokens.Neon()) end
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
        -- a file is `true` (in this theme's folder) or "<folder>/<file>": a piece another theme's folder holds, shared
        for file, where in pairs(spec.files) do
            map[file] = type(where) == "string" and (MEDIA .. "themes\\" .. where:gsub("/", "\\")) or (root .. file)
        end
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
        local where = spec.files[file]
        if type(where) == "string" then return MEDIA .. "themes\\" .. where:gsub("/", "\\") end
        return MEDIA .. "themes\\" .. spec.dir .. "\\" .. file
    end
end

-- What a preview card of a theme draws: its colours as r, g, b (0..1) and the baked textures it would use (a path, or the
-- Synthwave file where it keeps it). The card never reads FS.Theme, so it shows a theme whatever is picked.
local SYNTH_FILES = {
    fill = "slice_cut2_fill.tga", border = "slice_cut2_border_c6.tga",
}
-- `own` ({ name, base, colors }) draws a theme the player saved.
function Tokens.Preview(id, own)
    id = THEMES[id] and id or "synth"
    local key = id
    if id == "custom" then key = CleanBase(own and own.base or Setting("base")) end
    local colors = id == "custom" and (own and own.colors or Tokens.CustomColors()) or nil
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
    if colors then   -- the grounds follow the background colour, as they do once it is applied
        local hex = CustomHex(colors)
        out.cast, out.track = out.acc, rgb(hex.track)
        out.plate, out.plateAlpha = rgb(hex.plate[1]), hex.plate[2]
        if own then out.name = own.name end
    end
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

-- What the Neon preview card draws at `neon`: Synthwave's card with every colour moved toward Shades' (the textures of the card,
-- fill, border and bar fill, are the same files in both). Colours only, so the card repaints while the slider moves.
function Tokens.PreviewNeon(neon)
    neon = CleanNeon(neon)
    local out, shades = Tokens.Preview("synth"), Tokens.Preview("shades")
    local t = 1 - neon / 100
    for _, key in ipairs({ "plate", "line", "track", "acc", "hp", "mp", "cast" }) do
        out[key] = LerpRgb(out[key], shades[key], t)
    end
    out.plateAlpha = Lerp(out.plateAlpha, shades.plateAlpha, t)
    local synthFx, shadesFx = THEMES.synth.fx, THEMES.shades.fx
    out.glow = LerpRgb(synthFx.glowColor, shadesFx.glowColor, t)
    out.glow[4] = out.glow[4] * Lerp(1, shadesFx.glowScale or 1, t)
    out.scan = Lerp(SYNTH_SCAN or synthFx.scanAlpha, shadesFx.scanAlpha, t)
    out.neon, out.name = neon, ("Neon %d%%"):format(neon)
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
    -- the Console's own fill stops, read by its plate hook inside RebindColors
    Theme.consoleFill = resolved.consoleFill
    -- the theme whose materials are drawn, set before the rebind hooks run: the controls kit's inks and accent roles
    -- (Core/ControlKit.lua) are written by a hook for every picked theme, and ask FS.ThemeMaterials.IsIron() for the iron variant
    Theme.chromeKey = resolved.chrome
    Theme.materialsId = resolved.materials
    if resolved.id ~= "synth" and Theme.RebindColors then Theme.RebindColors() end
    Theme.fx = resolved.fx
    Theme.minimal = resolved.fx.minimal
    Theme.look = resolved.look
    Theme.themeId = resolved.id
    Theme.shapeKind = resolved.look and resolved.look.shape and resolved.look.shape.kind or "cut"
    Theme.barLook = CleanLook(Setting("barlook"))
    Tokens.ApplyChrome(resolved.chrome)
    Theme.SCANLINE_ALPHA = resolved.fx.scan and (resolved.id == "synth" and SYNTH_SCAN or resolved.fx.scanAlpha) or 0
end

-- The swap, once, at load. A failure leaves Synthwave in place.
local function ApplySaved()
    if Config.EnsureLoaded then Config.EnsureLoaded() end
    local custom = Tokens.CustomColors()
    local toggles = { glow = Setting("glow"), scan = Setting("scan"), anim = Setting("anim"), square = Setting("square") }
    for _, name in ipairs(EFFECT_KEYS) do toggles[name] = Setting(name) end
    local resolved = Tokens.Resolve(Setting("id"), Setting("base"), custom, toggles, Setting("neon"))
    Tokens.Write(resolved)
    applied.id = resolved.id
    applied.signature = Tokens.Signature()
    Tokens.ApplyMotion()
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
    Config.Set(KEYS.saved, nil)
end

-- The name shown for a pick (the saved one without an id).
function Tokens.Name(id)
    local own = CleanId(id or Setting("id"))
    local name = THEMES[own].name
    if id == nil and own ~= "custom" and Tokens.Neon() and Tokens.Neon() < 100 then
        name = ("%s, Neon %d%%"):format(THEMES.synth.name, Tokens.Neon())
    end
    return name
end

-- The saved pick (theme.id, cleaned).
function Tokens.Picked()
    local id = CleanId(Setting("id"))
    if id == "shades" then return "synth" end   -- the old Shades pick is Synthwave at Neon 0
    return id
end

-- Picks a theme. A picked theme also becomes the base "Your colors" starts from.
function Tokens.Pick(id)
    if id == "shades" then
        ClearColors()
        return Tokens.SetNeon(0)
    end
    -- a saved Shades pick is Synthwave at Neon 0: picking Synthwave there keeps that look, it does not jump to 100
    if CleanId(id) == "synth" and Config.Get(KEYS.id) == "shades" and not Config.IsStored(KEYS.neon) then
        Config.Set(KEYS.neon, 0)
    end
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

-------------------------------------------------------------------------------
-- Themes the player saved
-------------------------------------------------------------------------------
-- ForeverSTUwaveDB.themes is a list of { name, base, colors = { accent, health, ... } }, account wide. Wearing one writes its base
-- and five colours into the profile like any edit does (theme.id "custom"), with its name in theme.saved, so a profile carries its
-- look even where the list does not have that theme.
Tokens.SAVED_MAX, Tokens.NAME_MAX = 20, 16

function Tokens.Saved()
    local out = {}
    local list = ForeverSTUwaveDB and ForeverSTUwaveDB.themes
    if type(list) ~= "table" then return out end
    for _, e in ipairs(list) do
        local ok = type(e) == "table" and type(e.name) == "string" and type(e.colors) == "table"
        if ok then
            for _, c in ipairs(Tokens.COLORS) do ok = ok and ValidHex(e.colors[c[1]]) end
        end
        if ok then out[#out + 1] = e end
    end
    return out
end

local function FindSaved(name)
    if type(name) ~= "string" then return nil end
    for _, e in ipairs(Tokens.Saved()) do
        if e.name:lower() == name:lower() then return e end
    end
end

-- The saved theme being worn or edited, else nil.
function Tokens.CurrentSaved()
    return CleanId(Setting("id")) == "custom" and FindSaved(Setting("saved")) or nil
end

-- The card the pick belongs to: a theme's id, or "saved:" and a name. Editing a colour stays on the card it began from.
function Tokens.Card()
    local id = Tokens.Picked()
    if id ~= "custom" then return id end
    local own = Tokens.CurrentSaved()
    return own and ("saved:" .. own.name) or CleanBase(Setting("base"))
end

-- True while the five colours differ from the card's own.
function Tokens.Changed()
    if Tokens.Picked() ~= "custom" then return false end
    local now, base = Tokens.CustomColors()
    local own = Tokens.CurrentSaved()
    if own and CleanBase(own.base) ~= base then return true end
    for _, c in ipairs(Tokens.COLORS) do
        local was = own and NormHex(own.colors[c[1]]) or SlotHex(base, c[4])
        if NormHex(now[c[1]]) ~= NormHex(was) then return true end
    end
    return false
end

function Tokens.PickSaved(name)
    local own = FindSaved(name)
    if not own then return false end
    ClearColors()
    Config.Set(KEYS.base, CleanBase(own.base))
    for _, c in ipairs(Tokens.COLORS) do Config.Set(KEYS[c[1]], NormHex(own.colors[c[1]])) end
    Config.Set(KEYS.saved, own.name)
    return Config.Set(KEYS.id, "custom")
end

-- Puts the card's own colours back.
function Tokens.Undo()
    local own = Tokens.CurrentSaved()
    if own then return Tokens.PickSaved(own.name) end
    return Tokens.Pick(Tokens.Card())
end

-- Writes the colours into the saved theme they came from.
function Tokens.Save()
    local own = Tokens.CurrentSaved()
    if not own or (Config.IsReadOnly and Config.IsReadOnly()) then return false end
    local now, base = Tokens.CustomColors()
    own.base, own.colors = base, now
    return true
end

-- Keeps the five colours as a new theme called `name` and wears it. False and a reason when it cannot.
function Tokens.SaveAs(name)
    name = tostring(name or ""):gsub("[|%c]", ""):gsub("^%s+", ""):gsub("%s+$", "")
    if name == "" then return false, "Give it a name." end
    if #name > Tokens.NAME_MAX then return false, ("Keep the name to %d letters."):format(Tokens.NAME_MAX) end
    for _, theme in pairs(THEMES) do
        if theme.name:lower() == name:lower() then return false, "That name belongs to a built in theme." end
    end
    if FindSaved(name) then return false, "You already have a theme with that name." end
    if #Tokens.Saved() >= Tokens.SAVED_MAX then return false, ("You can keep %d themes. Delete one first."):format(Tokens.SAVED_MAX) end
    if Config.IsReadOnly and Config.IsReadOnly() then return false, "Settings cannot be saved right now." end
    local now, base = Tokens.CustomColors()
    ForeverSTUwaveDB = ForeverSTUwaveDB or {}
    if type(ForeverSTUwaveDB.themes) ~= "table" then ForeverSTUwaveDB.themes = {} end
    table.insert(ForeverSTUwaveDB.themes, { name = name, base = base, colors = now })
    return Tokens.PickSaved(name)
end

-- Deletes the saved theme being worn; the theme it was built on takes its place.
function Tokens.DeleteSaved()
    local own = Tokens.CurrentSaved()
    if not own then return false end
    local list = ForeverSTUwaveDB.themes
    for i = #list, 1, -1 do
        if list[i] == own then table.remove(list, i) end
    end
    return Tokens.Pick(CleanBase(own.base))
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
