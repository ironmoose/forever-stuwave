-- Forever STUwave: Config page, Action bars
-- Two tabs. Layout: the hub switch, the four preset layouts, where the hub's pieces go while it is off, the stance bar and
-- micro menu switches, text and look. Bars: a strip that picks one of up to eight bars, then that bar's own rows (shown,
-- buttons, rows, size, spacing, look, plate, edge, when it shows, position). The rows are one set of blocks driven by the
-- picked bar (get and set functions over `actionbars.bar.<n>.<field>`), not eight copies. Every per bar row is greyed while
-- the hub is on, because the Console lays the bars out then (Modules/ActionBars/BarLayout.lua).
-- Layout changes made in combat apply when it ends: ActionBars.lua queues them, the page says so in a note.

local _, FS = ...

local CW = FS.ConfigWindow
local UI = CW.UI
local Config = FS.Config

local function BL() return FS.BarLayout end

local function Free()
    local L = BL()
    return L ~= nil and L.Free()
end

local HUB_REASON = "The hub lays the bars out. Turn the hub off to set this."

local TIPS = {
    hub = "The Console: one plate round the bars with the quick keys, class tabs, mana regen and pet bar riding on it. Off, every bar "
        .. "is its own frame that you size, place and fade yourself.",
    preset = "A preset writes the hub switch and the settings of every bar in one go. It replaces your bar settings, and the page "
        .. "asks first.",
    pieces = "What rode on the hub while it is off: its own small frame, placed in the layout editor, or hidden. The class tabs and "
        .. "the pet bar are secure buttons, so they move out of combat only.",
    stance = "The stance bar has its own seat and is not on the hub.",
    micro = "The micro menu and the bags sit on one plate over the experience bar. Off, both are hidden; keys still work.",
    keys = "Keybind text on the buttons.",
    cd = "The cooldown numbers over the buttons.",
    hide = "Off keeps a hidden bar faintly there. Hidden or faint, a bar still takes the mouse and your clicks.",
    bar = "Bars 1 to 6 are the six bars the Console holds today. Bars 7 and 8 are the client's last two and show only where "
        .. "the game has them.",
    count = "How many of the bar's twelve buttons are drawn. Keybinds and actions never change, only what is drawn.",
    per = "Buttons in one row. 1 makes a column.",
    edge = "Where the bar stands until you drag it in the layout editor: stacked at the bottom, or a column at the left or right edge.",
    look = "STUwave is the cut button. Minimal is flat: a thin edge, no glow. Borderless is the bare icon.",
    plate = "The bar's own small plate. Needs the hub off.",
    empty = "Empty slots draw nothing. They all show while you hold something on the cursor, and while the layout editor is open.",
    idle = "The bar is on screen when you are out of combat.",
    over = "The bar fades in while the mouse is on the place it stands. It is faded by alpha only, so it works in combat.",
    combat = "The bar is on screen in combat.",
    gap = "Distance from your character to bars 1 and 2 when they sit either side of it.",
}

-- The bar the Bars tab shows: the saved choice, else bar 1, and only a bar this client has.
local function BarView()
    local n = tonumber(CW.UIState("abBar")) or 1
    local L = BL()
    if n < 1 or n > L.MAX_BARS or not L.Available(n) then return 1 end
    return n
end

local function BarKey(field) return BL().Key(BarView(), field) end

-- One row driven by the picked bar. `kind` is a builder, `o` its options; `field` the per bar setting.
local function BarRow(content, builder, field, o)
    o.get = function() return Config.Get(BarKey(field)) end
    o.set = function(value) return Config.Set(BarKey(field), value) end
    o.regKey = "actionbars.bar." .. field
    o.isChanged = function() return Config.IsStored(BarKey(field)) end
    o.reset = function() Config.Set(BarKey(field), nil) end
    o.enabled = Free
    o.reason = HUB_REASON
    return builder(content, o)
end

local function PickerOptions()
    local L, options = BL(), {}
    for n = 1, L.MAX_BARS do
        if L.Available(n) then
            options[#options + 1] = { value = n, text = n == 1 and "Main" or tostring(n) }
        end
    end
    return options
end

local function OpenEditor()
    local LE = FS.LayoutEdit
    if LE and LE.EnterFromConfig then LE.EnterFromConfig("ab") elseif LE and LE.Enter then LE.Enter() end
end

local TABS = {
        { key = "g", label = "Layout", build = function(content)
            local L = BL()
            if L then
            UI.Section(content, { title = "Hub", tip = TIPS.hub })
            UI.Toggle(content, { label = "Show hub", key = "actionbars.hub", tip = TIPS.hub })

            UI.Section(content, { title = "Layouts", tip = TIPS.preset })
            for _, preset in ipairs(L.PRESETS) do
                local p = preset
                UI.Button(content, {
                    label = p.label, text = "Use", tip = p.tip,
                    confirm = "Replace your action bar settings with " .. p.label .. "?",
                    onClick = function() L.ApplyPreset(p.key); CW.RefreshAll() end,
                })
            end
            UI.Slider(content, {
                label = "Gap from character", min = 0, max = 300, step = 4, fmt = "%d px", tip = TIPS.gap,
                get = function() return Config.Get("actionbars.splitGap") end,
                set = function(v)
                    Config.Set("actionbars.splitGap", v)
                    if L.HasSeat(1) and L.HasSeat(2) then L.SplitTo(v) end
                    return true
                end,
                regKey = "actionbars.splitGap", enabled = Free, reason = HUB_REASON,
            })
            UI.Button(content, {
                label = "Mirror bar 2 to bar 1", text = "Mirror", enabled = Free, reason = HUB_REASON,
                onClick = function() L.MirrorBar2(); CW.RefreshAll() end,
            })

            UI.Section(content, { title = "Where the hub's pieces go", tip = TIPS.pieces, when = Free })
            local own = { { value = "own", text = "Own frame" }, { value = "hidden", text = "Hidden" } }
            local function Piece(label, key, tip)
                UI.Segmented(content, { label = label, key = key, options = own, tip = tip })
            end
            Piece("Quick keys", "actionbars.piece.keys")
            Piece("Pet bar", "actionbars.piece.pet")
            UI.Button(content, { label = "Place pieces and bars", text = "Open layout editor", onClick = OpenEditor })

            UI.Section(content, { title = "Stance bar and micro menu", tip = TIPS.stance })
            UI.Toggle(content, { label = "Show stance bar", key = "actionbars.stance.show", tip = TIPS.stance })
            UI.Toggle(content, { label = "Show micro menu and bags", key = "actionbars.micro.show", tip = TIPS.micro })

            UI.Section(content, { title = "Text" })
            UI.Toggle(content, { label = "Show keybind text", key = "actionbars.keys", tip = TIPS.keys })
            UI.Toggle(content, { label = "Show cooldown numbers", key = "actionbars.cd", tip = TIPS.cd })

            UI.Section(content, { title = "Look" })
            end
            if not L then UI.Section(content, { title = "Action bars" }) end
            UI.Toggle(content, { label = "Background grid", key = "actionbars.grid" })
            if L then UI.Toggle(content, { label = "Hidden bars fully invisible", key = "actionbars.fullHide", tip = TIPS.hide }) end
            local micro = FS.MicroBars
            if micro and micro.SETTING and micro.Style then
                UI.Section(content, { title = "Micro menu" })
                local def = micro.SETTING
                local options = {}
                for i, value in ipairs(micro.STYLES) do
                    options[i] = { value = value, text = value == "stock" and "Stock" or "Gradient" }
                end
                UI.Segmented(content, {
                    label = def.label, tip = def.tip, options = options,
                    get = function() return micro.Style() end,
                    set = function(value) return Config.Set(def.key, value) end,
                    regKey = def.key,
                })
            end
            if L then UI.Note(content, "Layout changes made in combat apply when combat ends.") end
        end },

}

-- The Bars tab needs the layout store; a world without it keeps the Layout tab alone.
if BL() then
local BARSTAB = { key = "bars", label = "Bars", build = function(content)
            local L = BL()
            UI.Section(content, { title = "Bars", tip = TIPS.bar })
            UI.Segmented(content, {
                label = "Bar", options = PickerOptions(), regKey = "actionbars.pick", nodot = true,
                get = BarView,
                set = function(value) CW.UIState("abBar", value) return true end,
            })
            UI.ButtonRow(content, {
                { text = "Add bar", enabled = function() return Free() and L.CountOn() < L.MAX_BARS end,
                  reason = "Turn the hub off to add bars. Every bar may already be in use.",
                  onClick = function()
                      local n = L.AddBar()
                      if n then CW.UIState("abBar", n) end
                      CW.RefreshAll()
                  end },
                { text = "Remove bar", warn = true,
                  enabled = function() return Free() and BarView() > 1 and L.Bar(BarView()).on end,
                  reason = "Turn the hub off to remove bars. Bar 1 always stays.",
                  onClick = function() L.RemoveBar(BarView()); CW.RefreshAll() end },
                { text = "Reset bar", warn = true, enabled = Free, reason = HUB_REASON,
                  confirm = "Put this bar back to its defaults?",
                  onClick = function() L.ResetBar(BarView()); CW.RefreshAll() end },
            })

            UI.Section(content, { title = "Shape" })
            BarRow(content, UI.Toggle, "on", { label = "Show this bar", tip = TIPS.bar })
            BarRow(content, UI.Slider, "count", { label = "Buttons", min = 1, max = 12, step = 1, fmt = "%d", tip = TIPS.count })
            BarRow(content, UI.Slider, "per", { label = "Buttons per row", min = 1, max = 12, step = 1, fmt = "%d", tip = TIPS.per })
            BarRow(content, UI.Slider, "size", { label = "Button size", min = 20, max = 64, step = 1, fmt = "%d px" })
            BarRow(content, UI.Slider, "gap", { label = "Spacing", min = 0, max = 16, step = 1, fmt = "%d px" })
            BarRow(content, UI.Segmented, "look", { label = "Look", tip = TIPS.look,
                options = { { value = "cut", text = "STUwave" }, { value = "minimal", text = "Minimal" }, { value = "borderless", text = "Borderless" } } })
            BarRow(content, UI.Toggle, "plate", { label = "Show plate", tip = TIPS.plate })
            BarRow(content, UI.Toggle, "hideEmpty", { label = "Hide empty slots", tip = TIPS.empty })

            UI.Section(content, { title = "When it shows", tip = TIPS.over })
            BarRow(content, UI.Toggle, "idle", { label = "Out of combat", tip = TIPS.idle })
            BarRow(content, UI.Toggle, "over", { label = "On mouseover", tip = TIPS.over })
            BarRow(content, UI.Toggle, "combat", { label = "In combat", tip = TIPS.combat })

            UI.Section(content, { title = "Position" })
            BarRow(content, UI.Segmented, "edge", { label = "Edge", tip = TIPS.edge,
                options = { { value = "B", text = "Bottom" }, { value = "L", text = "Left" }, { value = "R", text = "Right" } } })
            UI.ButtonRow(content, {
                { text = "Open layout editor", enabled = Free, reason = HUB_REASON, onClick = OpenEditor },
                { text = "Reset position", enabled = function() return Free() and L.HasSeat(BarView()) end,
                  reason = "Turn the hub off to move bars. This bar is already at its starting place.",
                  onClick = function() L.ClearSeat(BarView()); CW.RefreshAll() end },
            })
            UI.Note(content, "Layout changes made in combat apply when combat ends. Faded bars use alpha only, so they work in combat.")
        end }
TABS[#TABS + 1] = BARSTAB
end

CW.RegisterCategory({ key = "ab", label = "Action bars", group = "SCREEN", order = 2, tabs = TABS })

