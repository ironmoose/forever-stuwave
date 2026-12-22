-- Forever STUwave: Config page, Loot
-- The Loot module's page (its power button in the list turns the loot window, the roll cards and the advice off). One tab:
-- the roll advice switch and the spec it scores drops for. A module that is absent leaves its rows out.

local _, FS = ...

local CW = FS.ConfigWindow
local UI = CW.UI
local Config = FS.Config

CW.RegisterCategory({
    key = "loot", label = "Loot", group = "PANELS", order = 7,
    tabs = { { key = "rolls", label = "Rolls", build = function(content)
        local A = FS.LootAdvice
        local advice = A and A.SETTING
        local win = FS.LootRollWindow and FS.LootRollWindow.SETTING
        if win then
            UI.Section(content, { title = "Roll cards" })
            UI.Toggle(content, { label = win.label, key = win.key, tip = win.tip })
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
