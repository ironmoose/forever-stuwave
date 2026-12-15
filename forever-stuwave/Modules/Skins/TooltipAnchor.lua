-- Forever STUwave: TooltipAnchor
-- FSTooltipAnchor is an invisible, mouse-disabled frame seated by the `tooltip` Layout entry
-- (/fsedit moves it). A post-hook on GameTooltip_SetDefaultAnchor re-points the default-anchored
-- tooltip to its BOTTOMRIGHT corner; tooltips anchored explicitly to a frame are never touched.
--
-- POSITION (GitHub #4): the setting `tooltip.anchor` picks where a default-anchored tooltip goes. "corner" (default) is
-- the anchor frame above; "mouse" puts every default-anchored tooltip on the cursor; "world" puts only the ones whose
-- owner is UIParent on the cursor (a unit or object in the 3D world: the game anchors those to UIParent) and leaves the
-- rest (action buttons, unit frames, bags) on the corner. A cursor tooltip is SetOwner(owner, "ANCHOR_CURSOR"), the
-- same re-own ElvUI does in this hook; it runs before the caller fills the tooltip, so no line is lost. The setting is
-- read on every call, so a change applies to the next tooltip with no reload. A tooltip the game itself already put on
-- the cursor (its own cursor option) is left alone in every mode.

local _, FS = ...

FS.TooltipAnchor = FS.TooltipAnchor or {}
local TooltipAnchor = FS.TooltipAnchor

TooltipAnchor.SETTING = {
    key = "tooltip.anchor", label = "Tooltip position", default = "corner",
    tip = "Where tooltips show. Corner: the tooltip box, moved with /fsedit. Mouse: every tooltip that would go to the "
        .. "corner follows the mouse instead. World on mouse: only tooltips for things in the world (players, mobs, "
        .. "objects) follow the mouse; buttons and frames keep the corner. Tooltips that frames place themselves are "
        .. "never moved.",
    options = { { value = "corner", text = "Corner" }, { value = "mouse", text = "Mouse" }, { value = "world", text = "World on mouse" } },
}
local MODES = { corner = true, mouse = true, world = true }
if FS.Config and FS.Config.RegisterDefault then FS.Config.RegisterDefault(TooltipAnchor.SETTING.key, TooltipAnchor.SETTING.default) end

-- The mode in use, read live; anything unreadable or unknown is the corner (today's behaviour).
function TooltipAnchor.Mode()
    local cfg = FS.Config
    if not (cfg and type(cfg.Get) == "function") then return "corner" end
    local ok, v = pcall(cfg.Get, TooltipAnchor.SETTING.key)
    if ok and type(v) == "string" and MODES[v] then return v end
    return "corner"
end

-- Only a tooltip left on ANCHOR_NONE is moved, so cursor tooltips stay on the cursor. Never throws into
-- Blizzard's caller: a failed re-point goes to the error handler.
function TooltipAnchor.Repoint(tooltip, parent)
    local anchor = TooltipAnchor.frame
    if not (anchor and type(tooltip) == "table" and tooltip.SetPoint and tooltip.ClearAllPoints) then return end
    local ok, err = pcall(function()
        if tooltip.GetAnchorType and tooltip:GetAnchorType() ~= "ANCHOR_NONE" then return end
        local mode = TooltipAnchor.Mode()
        if (mode == "mouse" or (mode == "world" and parent == UIParent)) and type(tooltip.SetOwner) == "function" then
            tooltip:SetOwner(parent or UIParent, "ANCHOR_CURSOR")
            return
        end
        tooltip:ClearAllPoints()
        tooltip:SetPoint("BOTTOMRIGHT", anchor, "BOTTOMRIGHT")
    end)
    if not ok then FS.Layout.ForwardError(err) end
end

-- Post-hook only: Blizzard's function is never replaced, and nothing is written to its tables.
function TooltipAnchor.Install()
    if TooltipAnchor.hooked then return end
    if type(hooksecurefunc) ~= "function" or type(_G.GameTooltip_SetDefaultAnchor) ~= "function" then return end
    TooltipAnchor.hooked = true
    hooksecurefunc("GameTooltip_SetDefaultAnchor", TooltipAnchor.Repoint)
end

-- Module power (Core/ModuleSwitch.lua): the anchor frame and the hook on the game's default tooltip anchor belong to the Window
-- skins switch. Off, tooltips sit where the game puts them and /fsedit shows no tooltip handle.
local function Start()
    -- The frame is plain and unprotected, so seating it is legal in combat.
    if not TooltipAnchor.frame then
        local anchor = CreateFrame("Frame", "FSTooltipAnchor", UIParent)
        anchor:EnableMouse(false)
        TooltipAnchor.frame = anchor
        FS.Layout.Apply(anchor, "tooltip")
    end

    TooltipAnchor.Install()
end
local MS = FS.ModuleSwitch
if MS then MS.WhenOn("m.skins", Start) else Start() end
