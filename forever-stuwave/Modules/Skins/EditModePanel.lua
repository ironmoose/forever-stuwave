-- Forever STUwave: EditModePanel
-- The game's own HUD Edit Mode window (EditModeManagerFrame) and its dialogs: the settings box of a picked frame, new layout, import
-- and unsaved changes. Look only.
--
-- Edit Mode's enter and exit passes call protected functions after showing this window, so nothing of ours may run or be read inside
-- them:
--   * the windows are Kit.GUARDED_ROOTS, so an OnShow, OnHide or OnSizeChanged hook of the shared control skins becomes a method
--     post-hook, which hands the game's own step back untainted;
--   * the windows size themselves to EVERY region they hold, and read a key off each of them. A texture of ours on the window itself
--     would grow it and taint that read, so the chrome sits on the window's own Border frame, which the layout leaves out;
--   * work after a show waits for the next frame, and nothing is touched in combat.

local _, FS = ...

local HeldArt, PanelSkins, Kit, Char, G, Theme = FS.HeldArt, FS.PanelSkins, FS.ControlKit, FS.CharacterSkin, FS.GroupSkin, FS.Theme
if not (HeldArt and Kit and Char and G and Theme and PanelSkins.RequireExport(Theme.AddPanelChrome,
    "EditModePanel.lua disabled: Theme.AddPanelChrome missing")) then return end

local Edit = {}
FS.EditModePanel = Edit

local C = G.C
local S = { done = G.Weak() }
Edit.state = S
local function Step(name, fn, ...) return G.Step("editmode", name, fn, ...) end

local WINDOWS = { "EditModeManagerFrame", "EditModeSystemSettingsDialog", "EditModeLayoutDialog", "EditModeImportLayoutDialog",
    "EditModeImportLayoutLinkDialog", "EditModeUnsavedChangesDialog" }
for _, name in ipairs(WINDOWS) do Kit.GUARDED_ROOTS[#Kit.GUARDED_ROOTS + 1] = name end

local function Sweep(win)
    PanelSkins.SweepTextButtons(win)
    PanelSkins.SweepScrollBars(win)
    PanelSkins.SweepControls(win)
end

local function SkinWindow(win)
    local border = win.Border
    if type(border) ~= "table" then return end
    G.HoldRegions(border)
    Theme.AddPanelChrome(border, { accent = C.violet, fillColor = Theme.COLOR_BG })
    Theme.SkinCloseButton(win)
    if type(win.Title) == "table" then Kit.RestyleLabel(win.Title, win, 14, C.cyan) end
    for _, key in ipairs({ "LayoutLabel", "EditBoxLabel", "NameEditBoxLabel" }) do
        if type(win[key]) == "table" then Kit.RestyleLabel(win[key], win, 12, C.text) end
    end
end

-- The frame list of the main window: its gold corner frame, the gold divider and the gold category titles.
local function SkinAccount(account)
    if type(account) ~= "table" then return end
    local container = account.SettingsContainer
    if type(container) == "table" then
        local art = container.BorderArt
        if type(art) == "table" then
            G.HoldRegions(art)
            Char.PaintBox(Char.Box(art, "BORDER"), C.ink, 0, C.dim, 1, 1)
        end
        local child = container.ScrollChild
        local groups = type(child) == "table" and child.AdvancedOptionsContainer or nil
        for _, key in ipairs({ "FramesTitle", "CombatTitle", "MiscTitle" }) do
            local head = type(groups) == "table" and groups[key]
            if type(head) == "table" and type(head.Title) == "table" then Kit.RestyleLabel(head.Title, head, 14, C.cyan) end
        end
    end
    if type(account.Expander) == "table" then HeldArt.Hold(account.Expander.Divider) end
end

local function Again(win)
    Kit.Later(function() PanelSkins.DeferCombat(function() Step("sweep", Sweep, win) end) end)
end

local function Build()
    for _, name in ipairs(WINDOWS) do
        local win = G.Named(name)
        if win and not S.done[win] then
            S.done[win] = true
            Step(name, SkinWindow, win)
            Step("account", SkinAccount, win.AccountSettings)
            Step("sweep", Sweep, win)
            -- the settings of a picked frame are pooled, so they are met as they are handed out
            for _, method in ipairs({ "Show", "SetShown", "UpdateDialog" }) do Kit.HookFunc(win, method, Again) end
        end
    end
end
Edit.Build = Build

PanelSkins.DeferCombat(Build)
PanelSkins.WatchAddonLoad(function() PanelSkins.DeferCombat(Build) end)
