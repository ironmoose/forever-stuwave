-- Forever STUwave: Config page, Addon tabs
-- One page, one tab, no top tabs. The sections every class can use come first: Mana regen (its effect switches sit in the same section), the Ammo
-- tab, Icon style. Then Class tabs: a strip of the nine classes (a view choice kept in the account window state, not in
-- the profile, so it has no changed dot) and, under it, one set of sections per class, shown by `when` on the strip. The
-- tickets that add a class tab (shapeshift, call pet, portals, food and water, poisons, demons) add their section with
-- CW.ExtendTab("tabs", "general", { title = ..., when = CW.ClassWhen("DRUID") }, build). Class only sections never fold
-- and carry no CLASS ONLY tag: the strip picks the class.

local _, FS = ...

local CW = FS.ConfigWindow
local UI = CW.UI
local Config = FS.Config

-- The nine classes in strip order: token and shown name.
local CLASSES = {
    { "DRUID", "Druid" }, { "HUNTER", "Hunter" }, { "MAGE", "Mage" }, { "PALADIN", "Paladin" }, { "PRIEST", "Priest" },
    { "ROGUE", "Rogue" }, { "SHAMAN", "Shaman" }, { "WARLOCK", "Warlock" }, { "WARRIOR", "Warrior" },
}
CW.CLASS_STRIP = CLASSES

local function OwnClass()
    if type(UnitClass) == "function" then
        local _, token = UnitClass("player")
        if type(token) == "string" then return token end
    end
end

-- The class the strip shows: the saved choice, else the player's own class, else the first.
function CW.ClassView()
    local saved = CW.UIState("tabsCls")
    for _, c in ipairs(CLASSES) do
        if c[1] == saved then return saved end
    end
    local own = OwnClass()
    for _, c in ipairs(CLASSES) do
        if c[1] == own then return own end
    end
    return CLASSES[1][1]
end

-- A `when` predicate for a section that belongs to one class.
function CW.ClassWhen(token)
    return function() return CW.ClassView() == token end
end

-- A module's SETTINGS table when it has the shape a section needs, else nil (a client without the module leaves it out).
local function Module(name, ...)
    local mod = FS[name]
    if type(mod) ~= "table" then return nil end
    for _, field in ipairs({ ... }) do
        if mod[field] == nil then return nil end
    end
    return mod
end

local function Applies(mod)
    return function()
        local ok, value = pcall(mod.Applies)
        return ok and value == true
    end
end

local function Toggles(content, tab, names, subs)
    for _, name in ipairs(names) do
        local def = tab.SETTINGS[name]
        if def then
            UI.Toggle(content, {
                label = def.label, key = def.key, tip = def.tip, sub = subs and name ~= names[1] or nil,
                needs = subs and name ~= names[1] and tab.SETTINGS[names[1]].key or nil,
                nl = subs and name ~= names[1] and tab.SETTINGS[names[1]].label or nil,
            })
        end
    end
end

-- The icon style dropdowns' texts (MicroBars.lua and SpellArt.lua both use gradient and stock).
local STYLE_TEXT = { gradient = "Gradient", stock = "Stock" }

CW.RegisterCategory({
    key = "tabs", label = "Addon tabs", group = "SCREEN", order = 4,
    tabs = { { key = "general", label = "Addon tabs", build = function(content)
        -- Mana regen (FiveSecondTab.lua), for the classes whose power is mana
        local regen = Module("FiveSecondTab", "SETTINGS", "Applies")
        if regen then
            UI.Section(content, { title = "Mana regen", tip = "The LED tab that counts down to full mana regen after a cast.", when = Applies(regen) })
            Toggles(content, regen, { "enabled", "pulse", "sound", "motion" }, true)
            if regen.FT and regen.FT.FX_NAMES then
                for _, name in ipairs(regen.FT.FX_NAMES) do
                    local def = regen.SETTINGS[name]
                    UI.Toggle(content, { label = def.label, key = def.key, tip = def.tip })
                end
            end
        end
        -- The ammo tab (AmmoTab.lua): Warriors, Hunters and Rogues
        local ammo = Module("AmmoTab", "SETTINGS", "Applies")
        if ammo then
            UI.Section(content, { title = "Ammo tab", when = Applies(ammo) })
            Toggles(content, ammo, { "enabled", "lowwarn", "motion" }, true)
        end
        -- Icon style: the class tab spell icons (SpellArt.lua), a row only once a tab has drawn a spell icon
        local art = Module("SpellArt", "SETTING", "Applies", "STYLES", "Style")
        if art then
            UI.Section(content, { title = "Icon style", when = Applies(art) })
            local def = art.SETTING
            local options = {}
            for i, value in ipairs(art.STYLES) do options[i] = { value = value, text = STYLE_TEXT[value] or tostring(value) } end
            UI.Segmented(content, {
                label = def.label, tip = def.tip, options = options,
                get = function() return art.Style() end,
                set = function(value) return Config.Set(def.key, value) end,
                regKey = def.key,
            })
        end
        -- Class tabs
        UI.Section(content, { title = "Class tabs", tip = "The tabs only one class gets. Pick a class to see its settings." })
        local options = {}
        for i, c in ipairs(CLASSES) do options[i] = { value = c[1], text = c[2] } end
        UI.Segmented(content, {
            label = "Class", options = options, regKey = "tabs.cls", nodot = true,
            get = CW.ClassView,
            set = function(value) CW.UIState("tabsCls", value) return true end,
        })
        -- Placement of every tab: show, docked or detached, look, dock back, reset (ClassTabs.lua; moving is /fsedit)
        local placement = Module("ClassTabs", "LIST", "Mode")
        if placement then
            UI.Section(content, {
                title = "Detached tabs",
                tip = "A tab can leave the action bars and stand on its own: Detach it here, then move it in the layout editor "
                    .. "(/fsedit). Framed keeps the plate, outline and glow. Buttons only drops the plate and border. Mini strip "
                    .. "shrinks the keys to one thin line. Changes wait until combat ends.",
            })
            local lookOptions = {}
            for i, look in ipairs(placement.LOOKS) do lookOptions[i] = { value = look, text = placement.LOOK_TEXT[look] } end
            UI.Segmented(content, {
                label = "Detached look", options = lookOptions, regKey = "tabs.look",
                tip = "The look of every detached tab. A tab can have its own look below.",
                get = function() return Config.Get("tabs.look") end,
                set = function(value) return placement.SetGlobalLook(value) end,
            })
            for _, tab in ipairs(placement.LIST) do
                local when
                if tab.class then
                    when = CW.ClassWhen(tab.class)
                else
                    local mod = FS[tab.key == "ammo" and "AmmoTab" or "FiveSecondTab"]
                    when = type(mod) == "table" and Applies(mod) or nil
                end
                local key = tab.key
                UI.Section(content, { title = tab.label .. " tab", when = when })
                if tab.canHide then
                    UI.Toggle(content, {
                        label = "Show " .. tab.label:lower() .. " tab", key = tab.showKey,
                        tip = "Off hides the tab everywhere, docked or detached.",
                    })
                end
                UI.Segmented(content, {
                    label = "Placement", regKey = "tabs.placement." .. key, nodot = true,
                    tip = "Docked stands on the action bars. Detached stands on its own; move it in the layout editor (/fsedit).",
                    options = { { value = "docked", text = "Docked" }, { value = "detached", text = "Detached" } },
                    get = function() return placement.IsDetachedSetting(key) and "detached" or "docked" end,
                    set = function(value) return placement.SetDetached(key, value == "detached") end,
                })
                local looks = { { value = "", text = "Default" } }
                for _, look in ipairs(placement.LOOKS) do
                    if look ~= "mini" or tab.mini then looks[#looks + 1] = { value = look, text = placement.LOOK_TEXT[look] } end
                end
                UI.Segmented(content, {
                    label = "Look when detached", regKey = tab.lookKey,
                    tip = "Overrides the Detached look above for this tab.",
                    options = looks,
                    get = function() return Config.Get(tab.lookKey) or "" end,
                    set = function(value) return placement.SetLook(key, value) end,
                })
                UI.Acts(content, {
                    label = "Position", tip = "Dock back puts the tab on the action bars again. Reset position puts a detached tab back at its starting place.",
                    buttons = {
                        { text = "Dock back", onClick = function() placement.DockBack(key) end,
                            enabled = function() return placement.IsDetachedSetting(key) and placement.CanChange() end,
                            reason = "The tab is already docked, or you are in combat." },
                        { text = "Reset position", onClick = function() placement.ResetPosition(key) end,
                            enabled = function() return placement.IsMoved(key) and placement.CanChange() end,
                            reason = "The tab is at its starting place, or you are in combat." },
                    },
                })
            end
        end
        -- Paladin
        UI.Section(content, {
            title = "Seal and aura block", when = CW.ClassWhen("PALADIN"),
            tip = "The tall block on the action bars: your seals on the top row and your auras on the bottom row, 7 each, "
                .. "learned ones packed left. The lit one glows. Bind keys to them with Quick Keybind.",
        })
        UI.Note(content, "No settings in the addon yet. It shows once you know a seal.")
        -- Priest
        UI.Section(content, { title = "Priest tab", when = CW.ClassWhen("PRIEST") })
        UI.Note(content, "No Priest tab yet.")
        -- Shaman
        UI.Section(content, { title = "Totem tab", when = CW.ClassWhen("SHAMAN"), tip = "Your totems on the action bars, one button per element." })
        UI.Note(content, "No settings in the addon yet. The presets below set the 1 and 2 buttons.")
        local buff = Module("BuffTab", "SETTINGS")
        if buff and buff.SETTINGS.combatstate then
            UI.Section(content, { title = "Shaman buff tab", when = CW.ClassWhen("SHAMAN") })
            local def = buff.SETTINGS.combatstate
            UI.Toggle(content, { label = def.label, key = def.key, tip = def.tip })
        end
        local presets = Module("TotemPresets", "SETTINGS")
        if presets then
            local P = presets.SETTINGS
            UI.Section(content, { title = "Totem presets", when = CW.ClassWhen("SHAMAN") })
            UI.Toggle(content, { label = P.preset1.label, key = P.preset1.key, tip = P.preset1.tip })
            UI.Toggle(content, { label = P.preset2.label, key = P.preset2.key, tip = P.preset2.tip })
            UI.Toggle(content, { label = P.plate.label, key = P.plate.key, tip = P.plate.tip, sub = true,
                needs = P.preset1.key, nl = P.preset1.label })
            UI.Toggle(content, { label = P.set2.label, key = P.set2.key, tip = P.set2.tip, sub = true,
                needs = P.preset2.key, nl = P.preset2.label })
        end
        local remind = Module("ShamanTotems", "REMIND")
        if remind then
            UI.Section(content, {
                title = "Remind me about", when = CW.ClassWhen("SHAMAN"),
                tip = "Which totem elements the reminders cover. The totem gone alert uses this list.",
            })
            for _, element in ipairs({ "fire", "earth", "water", "air" }) do
                local def = remind.REMIND[element]
                if def then UI.Toggle(content, { label = def.label, key = def.key, tip = def.tip }) end
            end
        end
        local alert = Module("TotemAlert", "SETTINGS")
        if alert then
            UI.Section(content, { title = "Alert", when = CW.ClassWhen("SHAMAN") })
            local A = alert.SETTINGS
            UI.Toggle(content, { label = A.master.label, key = A.master.key, tip = A.master.tip })
            for _, name in ipairs({ "callout", "flare", "sound", "flash" }) do
                local def = A[name]
                UI.Toggle(content, { label = def.label, key = def.key, tip = def.tip, sub = true,
                    needs = A.master.key, nl = A.master.label })
            end
        end
        -- Warrior
        UI.Section(content, {
            title = "Stance tab", when = CW.ClassWhen("WARRIOR"),
            tip = "Battle, Defensive and Berserker stance as three buttons on the action bars; the active one lights.",
        })
        UI.Note(content, "No settings in the addon yet.")
        local clap = Module("ThunderClapTab", "SETTINGS")
        if clap then
            UI.Section(content, { title = "Thunder Clap tab", when = CW.ClassWhen("WARRIOR") })
            Toggles(content, clap, { "enabled", "motion" }, true)
        end
    end } },
})
