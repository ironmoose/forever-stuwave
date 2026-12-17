-- Forever STUwave: Config page, Layouts
-- Look group, one tab, next to Backgrounds. The whole screen layouts of Core/LayoutPresetData.lua, one Apply button each (asks
-- first), a pointer to the profile export and import that can carry a layout, and the way into the layout editor to change one
-- afterwards. Core/LayoutPresets.lua does the work; a layout applied in combat waits until combat ends and the page says so.
-- Nothing here needs a Reload UI. The page is left out when the engine is absent.

local _, FS = ...

local CW = FS.ConfigWindow
local UI = CW.UI
local LP = FS.LayoutPresets
if not LP then return end

local TIPS = {
    layouts = "A layout sets the action bars, the class tabs, the chat size and the places of the frames it names, in one go. "
        .. "Each layout keeps your changes to it: switch away and back and it comes back as you left it. Everything no layout "
        .. "sets is shared by all of them. Apply on the layout you are using starts it over. No Reload UI is needed.",
    share = "A layout string carries frame places only. In the Share box choose Layout to send just those; choose All to send the "
        .. "action bar and class tab settings a layout sets as well.",
    editor = "Move or resize any piece after a layout has been applied. The layout stays yours.",
}

local function OpenEditor()
    local LE = FS.LayoutEdit
    if LE and LE.EnterFromConfig then LE.EnterFromConfig("layouts") elseif LE and LE.Enter then LE.Enter() end
end

local function Share(which)
    local share = CW.Share
    if share and share[which] then share[which]() end
end

-- The standing line, or the layout that is waiting for combat to end.
local function NoteText()
    local key = LP.Pending()
    local preset = key and LP.Get(key)
    if preset then return preset.label .. " applies when combat ends." end
    return "A layout applied in combat waits until combat ends."
end

-- What Apply will do: start the layout in use over, bring a layout back as the player left it, or try one for the first time.
local function Confirm(p)
    local key = LP.Current and LP.Current()
    local current = key and LP.Get(key)
    if key == p.key then
        return "Start " .. p.label .. " over? Your changes to it are dropped and it goes back to how it shipped."
    end
    local keep = "Your changes to " .. (current and current.label or "this layout") .. " are kept for when you switch back."
    if LP.HasSaved and LP.HasSaved(p.key) then return "Switch to " .. p.label .. " as you left it? " .. keep end
    return "Switch to the " .. p.label .. " layout? " .. keep
end

local function BuildPage(content)
    UI.Section(content, { title = "Layouts", tip = TIPS.layouts })
    for _, preset in ipairs(LP.List()) do
        local p = preset
        UI.Button(content, {
            label = p.label, text = "Apply", tip = p.tip,
            confirm = function() return Confirm(p) end,
            onClick = function() LP.Apply(p.key) end,
        })
    end
    UI.Note(content, { text = NoteText })

    UI.Section(content, { title = "Share" })
    UI.Acts(content, {
        label = "Share a layout", tip = TIPS.share,
        buttons = {
            { text = "EXPORT", onClick = function() Share("OpenExport") end },
            { text = "IMPORT", onClick = function() Share("OpenImport") end },
        },
    })

    UI.Section(content, { title = "Change it" })
    UI.Button(content, { label = "Place pieces by hand", text = "Open layout editor", tip = TIPS.editor, onClick = OpenEditor })
end

-- A layout that lands outside a click (combat ended) repaints the note.
LP.OnChanged(function()
    if CW.RefreshAll then CW.RefreshAll() end
end)

CW.RegisterCategory({
    key = "layouts", label = "Layouts", group = "LOOK", order = 2,
    build = BuildPage,
})
