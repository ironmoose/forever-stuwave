-- Forever STUwave: Config page, Meters
-- The Meters module's page (its power button in the list turns the meter windows off). Three tabs: Windows (the numbers default,
-- your own row, a new window, putting the windows back, the game's own meter), Look (the text sizes, the rows, the look of a
-- minimized window, the ground), the same for every window, and Threat (the pull tick and the ease off warning of every
-- threat window). Each row is read from the module that owns it (FS.MeterWindow.SETTING_* and .LOOK, FS.MeterData.SETTING_HIDE
-- and .THREAT) and left out when that module is absent.

local _, FS = ...

local CW = FS.ConfigWindow
local UI = CW.UI

local NOT_RUNNING = "The Meters module is not running yet. A module switched on takes a Reload UI."
local MOST = "The most is ten windows."

local function Absent(content)
    UI.Section(content, { title = "Meters" })
    UI.Note(content, "No settings yet. The power button in the list turns the meter windows off.")
end

local function Slider(content, def, fmt)
    UI.Slider(content, { label = def.label, key = def.key, min = def.min, max = def.max, step = def.step, fmt = fmt or "%d px", tip = def.tip })
end

local function Toggle(content, def)
    UI.Toggle(content, { label = def.label, key = def.key, tip = def.tip })
end

local function BuildWindows(content)
    local W, D = FS.MeterWindow, FS.MeterData
    if not (W and W.SETTING_NUMBERS) then return Absent(content) end
    local numbers = W.SETTING_NUMBERS
    UI.Section(content, { title = "Windows" })
    UI.Info(content, { label = "Open windows", value = function() return ("%d of %d"):format(W.Count(), W.LAY.MAX_WINDOWS) end })
    if W.SETTING_SHOWN then
        Toggle(content, W.SETTING_SHOWN)
        Toggle(content, W.SETTING_KEY)
    end
    UI.Segmented(content, { label = numbers.label, key = numbers.key, options = numbers.options, tip = numbers.tip })
    Toggle(content, W.SETTING_PIN)
    if W.SETTING_TIPS then Toggle(content, W.SETTING_TIPS) end
    UI.ButtonRow(content, {
        { text = "New window", enabled = function() return W.Running() and W.Count() < W.LAY.MAX_WINDOWS end,
          reason = MOST .. " " .. NOT_RUNNING, onClick = function() W.Add() end },
        { text = "Reset positions", enabled = W.Running, reason = NOT_RUNNING,
          confirm = "Put every meter window back in its default place?", onClick = function() W.ResetPositions() end },
    })
    local T = FS.MeterTest
    if T then
        UI.Section(content, { title = "Test fight" })
        UI.Note(content, "Made up fighters in your own windows, to set them up without a group. A real fight ends it.")
        UI.ButtonRow(content, {
            { text = "Party of 5", enabled = W.Running, reason = NOT_RUNNING, onClick = function() T.Start(false) end },
            { text = "Raid of 25", enabled = W.Running, reason = NOT_RUNNING, onClick = function() T.Start(true) end },
            { text = "Stop", enabled = T.Running, reason = "No test fight is on.", onClick = function() T.Stop() end },
        })
    end
    if W.SETTING_SNAP then
        UI.Section(content, { title = "Snapping" })
        Toggle(content, W.SETTING_SNAP)
        Slider(content, W.SETTING_SNAPDIST)
    end
    local F = FS.MeterFights
    if F then
        UI.Section(content, { title = "Fights" })
        UI.Segmented(content, { label = F.SETTING_RESET.label, key = F.SETTING_RESET.key, options = F.SETTING_RESET.options, tip = F.SETTING_RESET.tip })
        Toggle(content, F.SETTING_TRASH)
        Slider(content, F.SETTING_KEEP, "%d")
        UI.Info(content, { label = "Saved now", value = function()
            local bosses, others = F.Count()
            return ("%d bosses, %d others"):format(bosses, others)
        end })
        UI.ButtonRow(content, {
            { text = "Reset overall", enabled = W.Running, reason = NOT_RUNNING, confirm = "Start the Overall meter over? Your saved fights stay.",
              onClick = function() F.ResetNow() end },
            { text = "Clear saved fights", enabled = W.Running, reason = NOT_RUNNING, confirm = "Clear every saved fight that is not a boss?",
              onClick = function() W.ClearFights() end },
        })
    end
    if D and D.SETTING_HIDE then
        UI.Section(content, { title = "Game meter" })
        Toggle(content, D.SETTING_HIDE)
    end
end

local function BuildLook(content)
    local L = FS.MeterWindow and FS.MeterWindow.LOOK
    if not L then return Absent(content) end
    UI.Section(content, { title = "Text" })
    Slider(content, L.nameSize)
    Slider(content, L.numberSize)
    Slider(content, L.titleSize)
    UI.Section(content, { title = "Rows" })
    Slider(content, L.rowHeight)
    Slider(content, L.rowGap)
    Toggle(content, L.rank)
    Toggle(content, L.icon)
    local min = FS.MeterWindow.SETTING_MINLOOK
    if min then
        UI.Section(content, { title = "Minimized" })
        UI.Segmented(content, { label = min.label, key = min.key, options = min.options, tip = min.tip })
    end
    UI.Section(content, { title = "Window" })
    Slider(content, L.bgOpacity, "%d%%")
    Toggle(content, L.clock)
end

local function BuildThreat(content)
    local T = FS.MeterData and FS.MeterData.THREAT
    if not T then return Absent(content) end
    UI.Section(content, { title = "Threat windows" })
    UI.Note(content, "Pick Threat from a window's meter list. It follows your target, or what your target is fighting.")
    Toggle(content, T.tick)
    Toggle(content, T.warn)
    Slider(content, T.warnAt, "%d%%")
    Toggle(content, T.sound)
end

CW.RegisterCategory({
    key = "meters", label = "Meters", group = "PANELS", order = 8,
    tabs = {
        { key = "windows", label = "Windows", build = BuildWindows },
        { key = "look", label = "Look", build = BuildLook },
        { key = "threat", label = "Threat", build = BuildThreat },
    },
})
