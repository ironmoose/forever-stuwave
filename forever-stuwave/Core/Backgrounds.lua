-- Forever STUwave: Backgrounds
-- One global Background opacity (bg.all, 0 to 100, default 100) and one optional value per part (bg.<part>.own switches it on,
-- bg.<part>.opacity holds it). The rule everything follows: a part's percent is its own value when its switch is on, the global
-- value otherwise; a fill's alpha is the alpha its owner gave it (a frame's own Background opacity setting included) times
-- that percent. At 100 everything is exactly what it was. Only the alpha of the fill is ever written: borders, outlines, runes,
-- icons, text, bar fills and the floor grid are not tagged and never touched.
--
-- Loads right after Config.lua and the theme files, before every module, so a module tags its fills as it builds. The helpers
-- live on Theme and are looked up at CALL time (a file that loads without this one just keeps its own alpha):
--   Theme.BgFactor(part)            -> 0..1
--   Theme.BgAlpha(part, a)          -> a * factor
--   Theme.BgSet(part, region, a)    -> region:SetAlpha(a * factor) now, and again whenever the percent changes
--   Theme.BgTag(part, region)       -> a fill whose own alpha is 1 (a flat texture): nothing is written until the percent
--                                      differs from 100, and it follows every later change
--   Theme.BgOnChange(fn)            -> fn(part) after a part changed, fn(nil) after the global value did
-- A part name nobody listed (the nameplate plates, "plates") follows the global value only.
-- Region:SetAlpha multiplies with the colour texture's own alpha and the parent's alpha, so a tagged fill composes with every
-- existing per frame alpha without reading or rebuilding it, and it is legal in combat (nothing is shown, hidden or moved).

local addonName, FS = ...

local Theme = FS.Theme
local Config = FS.Config
local B = FS.Backgrounds or {}
FS.Backgrounds = B

local GLOBAL_KEY = "bg.all"
B.GLOBAL_KEY = GLOBAL_KEY

-- The parts the page lists, in the page's order. The tip is the page's ? text for the part.
B.SURFACES = {
    { key = "console", label = "Console", tip = "The plate behind the bars, the class tabs, the mana regen and ammo plates and the Deck." },
    { key = "bars", label = "Action bars", tip = "The plate behind each action bar and the fill behind each button." },
    { key = "chat", label = "Chat", tip = "The chat window body, its header and its tabs." },
    { key = "unit", label = "Unit frames", tip = "The backgrounds of the player, target and focus frames." },
    { key = "party", label = "Party and raid", tip = "The backgrounds of the party and raid frames." },
    { key = "pet", label = "Pet", tip = "The pet frame and the pet dock backgrounds." },
    { key = "databar", label = "Data bar and XP bar", tip = "The backgrounds of the data bar and the experience bar." },
    { key = "panels", label = "Bags and panels", tip = "Bag windows, menus, popups and every other panel the addon skins." },
    { key = "tracker", label = "Quest tracker", tip = "The quest tracker panel." },
}

local LISTED = {}
for _, row in ipairs(B.SURFACES) do LISTED[row.key] = true end

function B.OwnKey(part) return "bg." .. tostring(part) .. ".own" end
function B.ValueKey(part) return "bg." .. tostring(part) .. ".opacity" end

if Config and Config.RegisterDefault then
    Config.RegisterDefault(GLOBAL_KEY, 100)
    for _, row in ipairs(B.SURFACES) do
        Config.RegisterDefault(B.OwnKey(row.key), false)
        Config.RegisterDefault(B.ValueKey(row.key), 100)
    end
end

-------------------------------------------------------------------------------
-- The percent and the factor
-------------------------------------------------------------------------------

-- A saved value that is not a number (or is NaN) reads as 100; a number is held to 0..100.
local function Clean(value)
    if type(value) ~= "number" or value ~= value then return 100 end
    if value < 0 then return 0 end
    if value > 100 then return 100 end
    return value
end

local function Read(key)
    if not (Config and Config.Get) then return 100 end
    local ok, value = pcall(Config.Get, key)
    if not ok then return 100 end
    return value
end

-- The percent a part shows at (0 to 100).
function B.Percent(part)
    if LISTED[part] and Read(B.OwnKey(part)) == true then return Clean(Read(B.ValueKey(part))) end
    return Clean(Read(GLOBAL_KEY))
end

function Theme.BgFactor(part)
    return B.Percent(part) / 100
end

local function Base(a)
    if type(a) ~= "number" or a ~= a then return 1 end
    return a
end

function Theme.BgAlpha(part, a)
    return Base(a) * Theme.BgFactor(part)
end

-------------------------------------------------------------------------------
-- Registered fills
-------------------------------------------------------------------------------

-- region -> { part, base, applied }, weak so a fill nobody keeps is not kept alive here.
local fills = setmetatable({}, { __mode = "k" })
local listeners = {}

-- Writes one fill; false when the region is gone (its SetAlpha threw).
local function Paint(region, entry, force)
    local factor = Theme.BgFactor(entry.part)
    if not (force or entry.applied or factor ~= 1) then return true end
    local ok = pcall(region.SetAlpha, region, entry.base * factor)
    if ok then entry.applied = true end
    return ok
end

local function Register(part, region, base, force)
    if type(region) ~= "table" and type(region) ~= "userdata" then return region end
    local ok, setter = pcall(function() return region.SetAlpha end)
    if not ok or type(setter) ~= "function" then return region end
    local entry = fills[region]
    if entry then
        entry.part, entry.base = part, base
    else
        entry = { part = part, base = base }
        fills[region] = entry
    end
    if not Paint(region, entry, force) then fills[region] = nil end
    return region
end

-- The fill's own alpha is `a` (frame settings, fades): it is written at once as a * factor and again on every change.
function Theme.BgSet(part, region, a)
    return Register(part, region, Base(a), true)
end

-- A flat fill drawn at its colour's own alpha: left alone while the percent is 100.
function Theme.BgTag(part, region)
    return Register(part, region, 1, false)
end

function Theme.BgOnChange(fn)
    if type(fn) == "function" then listeners[#listeners + 1] = fn end
end

local function Repaint(part)
    local dead
    for region, entry in pairs(fills) do
        if part == nil or entry.part == part then
            if not Paint(region, entry, false) then
                dead = dead or {}
                dead[#dead + 1] = region
            end
        end
    end
    if dead then
        for i = 1, #dead do fills[dead[i]] = nil end
    end
end

local function Changed(part)
    Repaint(part)
    for i = 1, #listeners do
        local ok, err = pcall(listeners[i], part)
        if not ok and FS.Layout and FS.Layout.ForwardError then FS.Layout.ForwardError(err) end
    end
end

if Config and Config.OnChange then
    Config.OnChange(GLOBAL_KEY, function() Changed(nil) end)
    for _, row in ipairs(B.SURFACES) do
        local part = row.key
        Config.OnChange(B.OwnKey(part), function() Changed(part) end)
        Config.OnChange(B.ValueKey(part), function() Changed(part) end)
    end
end

-- Saved settings are readable from the addon's ADDON_LOADED on (Config's own loader runs before this one), and a fill built
-- before that, or at a moment the profile still read as the default, is painted again at login.
local loader = CreateFrame("Frame")
loader:RegisterEvent("ADDON_LOADED")
loader:RegisterEvent("PLAYER_LOGIN")
loader:SetScript("OnEvent", function(self, event, name)
    if event == "ADDON_LOADED" and name ~= addonName then return end
    Changed(nil)
end)
