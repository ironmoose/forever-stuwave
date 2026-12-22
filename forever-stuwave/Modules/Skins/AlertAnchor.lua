-- Forever STUwave: AlertAnchor
-- FSAlertAnchor is an invisible, mouse-disabled frame seated by the `alerts` Layout entry (/fsedit moves it, handle
-- "Toasts"). The game's toast container (AlertFrame: the loot, money, recipe and quest toasts) is pointed at it once, by its
-- BOTTOM, so the toasts stack up from wherever the anchor sits. The stock seat is BOTTOM of UIParent, 128 up in raw UI units
-- (12.1 AlertFrames.xml), which the default entry repeats, so nothing moves until the player drags the handle.
--
-- AlertFrame is a plain unprotected frame and its anchors are engine state, not Lua fields, so re-pointing it writes nothing
-- into Blizzard's tables; nothing here calls its own methods (UpdateAnchors runs as the next toast shows).

local _, FS = ...

FS.AlertAnchor = FS.AlertAnchor or {}
local AlertAnchor = FS.AlertAnchor

function AlertAnchor.Point()
    local alerts, anchor = _G.AlertFrame, AlertAnchor.frame
    if not (anchor and type(alerts) == "table" and alerts.ClearAllPoints and alerts.SetPoint) then return false end
    local ok, err = pcall(function()
        alerts:ClearAllPoints()
        alerts:SetPoint("BOTTOM", anchor, "BOTTOM", 0, 0)
    end)
    if not ok and FS.Layout and FS.Layout.ForwardError then FS.Layout.ForwardError(err) end
    return ok
end

-- Module power: the anchor belongs to the Window skins switch. Off, the toasts sit where the game puts them.
local function Start()
    if AlertAnchor.frame then return end
    local anchor = CreateFrame("Frame", "FSAlertAnchor", UIParent)
    anchor:EnableMouse(false)
    AlertAnchor.frame = anchor
    FS.Layout.Apply(anchor, "alerts")
    AlertAnchor.Point()
end
local MS = FS.ModuleSwitch
if MS then MS.WhenOn("m.skins", Start) else Start() end
