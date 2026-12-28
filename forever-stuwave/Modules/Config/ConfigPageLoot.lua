-- Forever STUwave: Config page, Loot
-- The Loot module's page (its power button in the list turns the loot window, the roll cards and the advice off). One tab:
-- the roll cards and their text, the roll advice switch and the spec it scores drops for. A module that is absent leaves its rows out.

local _, FS = ...

local CW = FS.ConfigWindow
local UI = CW.UI
local Config = FS.Config

-- The font and size of the names and of the small text, and a practice roll to see them on.
local function BuildText(content, W)
    if not W.LOOK then return end
    UI.Section(content, { title = "Roll card text" })
    for _, name in ipairs({ "nameFont", "nameSize", "textFont", "textSize" }) do
        local def = W.LOOK[name]
        if def.min then
            UI.Slider(content, { label = def.label, key = def.key, min = def.min, max = def.max, step = def.step, fmt = "%d px", tip = def.tip })
        else
            UI.Dropdown(content, {
                label = def.label, tip = def.tip, regKey = def.key,
                get = function() return Config.Get(def.key) or def.default end,
                text = function(value) return (W.FontOf(value) or W.FontOf(def.default)).text end,
                items = function() return W.FONTS end,
                set = function(value) Config.Set(def.key, value) end,
            })
        end
    end
    UI.ButtonRow(content, { { text = "Show practice rolls", enabled = function() return W.started == true end,
        reason = "The roll cards are off, or not running yet. Switched on, they take a reload.", onClick = function() W.Practice(2) end } })
end

CW.RegisterCategory({
    key = "loot", label = "Loot", group = "PANELS", order = 7,
    tabs = { { key = "rolls", label = "Rolls", build = function(content)
        local A = FS.LootAdvice
        local advice = A and A.SETTING
        local win = FS.LootRollWindow and FS.LootRollWindow.SETTING
        if win then
            UI.Section(content, { title = "Roll cards" })
            UI.Toggle(content, { label = win.label, key = win.key, tip = win.tip })
            BuildText(content, FS.LootRollWindow)
        end
        local log = FS.LootRunLog
        if log then
            UI.Section(content, { title = "Loot log" })
            for _, def in ipairs({ log.SETTING_KEY, log.SETTING_ITEMS, log.SETTING_AUTO }) do UI.Toggle(content, { label = def.label, key = def.key, tip = def.tip }) end
            UI.ButtonRow(content, {
                { text = "Open the log", enabled = function() return log.started == true end, reason = "The Loot module is off.", onClick = log.Toggle },
                { text = "Show a sample", enabled = function() return log.started == true end, reason = "The Loot module is off.",
                  onClick = function() _G.SlashCmdList.FSLOOT("sample") end },
            })
        end
        UI.Section(content, { title = "Roll advice" })
        if not advice then
            UI.Note(content, "No settings yet. The power button in the list turns the loot window and roll cards off.")
            return
        end
        UI.Toggle(content, { label = advice.label, key = advice.key, tip = advice.tip })
        -- The spec the advice scores for: Auto names the tree it follows, then the class's specs
        local spec = A.SPEC_SETTING
        if spec and #A.Specs() > 0 then
            UI.Dropdown(content, {
                label = spec.label, tip = spec.tip, regKey = spec.key, needs = advice.key, nl = advice.label,
                get = function() return Config.Get(spec.key) or spec.default end,
                text = function(value) return A.SpecText(value) end,
                items = function() return A.SpecItems() end,
                set = function(value) Config.Set(spec.key, value) end,
            })
        end
    end } },
})
