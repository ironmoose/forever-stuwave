-- Forever STUwave: Config page, Roles
-- Four tabs (Tank, Healer, Melee, Ranged). Every tab carries the same pinned "Your role" bar: Auto (your group role, else your
-- talents, else your class) or a hand pick, with what Auto chose beside the label. A section is tagged YOUR ROLE (cyan) when
-- it belongs to the role in use and "<ROLE> ONLY" (amber) when it belongs to another; the rows of another role stay
-- editable, they act once that role is the one in use. The tab of the role in use carries a small cyan arrow (CW.TabMark).
-- The settings live in Core/Role.lua (FS.Role.SETTINGS), the plate side in Modules/Nameplates/PlateThreat.lua.
-- Every tab also carries the Aggro border section (plates.aggroBorder, plates.aggroBorderW): it belongs to the plates, not to a role.
-- Left out of the page when the role module is absent; the swatch rows when the plate threat module is.

local _, FS = ...

local CW = FS.ConfigWindow
local UI, I, C, S = CW.UI, CW.I, CW.C, CW.Spec
local Theme = FS.Theme

local BAR_H = 24            -- the pinned bar: the segmented control is S.SEG_H tall

-- The prototype's words (mockups/proto-src-2026-11-25/proto-pages.js, page "role").
local TIP_ROLE = "Auto uses your group role when one is set, else your talents: most points in Enhancement makes you Melee. "
    .. "Pick one to override it, for example when you heal a dungeon. Settings of the other roles wait until you switch. "
    .. "Saved per character."
local TIP_PLATES = "Colours the health bar by who the mob is hitting."
local TIP_THREAT = "Aggro % = your share of the mob's threat, 100 means it is on you. Lead = how far ahead of the next player you are."
local TIP_LOST = "Flashes the plate when a mob you had turns to someone else."
local TIP_HEALTH = "Missing = how much health they are down."
local TIP_WARN = "Before you pull the mob off the tank."
-- Not in the prototype: what the colours do when the game hides threat in combat (ticket C3, criteria 3 and 4).
local TIP_AGGRO = "Colours the health bar by your threat on each mob. When the game hides your threat in combat, the plate "
    .. "keeps its own colour."
local TIP_WARNAT = "The share of the tank's threat at which the plate turns amber. When the game hides the percent, a mob "
    .. "that is close to pulling counts as close."
-- Not in the prototype: the border on enemy plates (the aggro border, PlateThreat.lua).
local TIP_BORDER_SECTION = "A band around the outside of an enemy plate, in the colour its health bar wears for your threat."
local TIP_BORDER = "Draws the band whenever the plate wears a threat colour, so it follows the colours above (or the plate's own "
    .. "aggro colour when those are off). A dark line keeps it apart from the plate's own border, so a "
    .. "plate you target and hold shows both."
local TIP_BORDER_W = "How thick the band is. A thicker band reads from further away."
local TIP_BORDER_GLOW = "A soft glow in the band's colour around the outside of the band. Follows the theme's Glow switch too."

local function Ready()
    local Role = FS.Role
    return Role ~= nil and Role.SETTINGS ~= nil and Role.PICKS ~= nil and FS.Config ~= nil
end

-- Whether the party Style tab's own health Text was set: it wins over the healer's pick below (PartyFrames.HealthFormat).
local function StyleTextSet()
    local Style = FS.FrameStyle
    return Style ~= nil and Style.IsStored("party", "hpFmt") == true
end

local function RoleNow()
    return FS.Role and (FS.Role.Current())
end

-------------------------------------------------------------------------------
-- The pinned role bar
-------------------------------------------------------------------------------

local barRegistered = false

-- "Your role" is one row for search whichever tab was built first; the others only draw.
local function ForgetEntry(entry)
    for index, item in ipairs(I.registry) do
        if item == entry then
            table.remove(I.registry, index)
            return
        end
    end
end

-- The band on top of the tab: the label and its ? on the left (with what Auto chose in cyan), the five picks on the right.
-- The control is a real UI.Segmented built into the tab and then taken out of the flow and seated in the band, so the
-- registry, the refresh and the ? tip are the ones every row has.
local function RoleBar(content)
    local Role = FS.Role
    local band = UI.Band(content, BAR_H)
    if not band then return end
    local options = {}
    for _, pick in ipairs(Role.PICKS) do
        options[#options + 1] = { value = pick, text = pick == "auto" and "Auto" or Role.TEXT[pick] }
    end
    local row = UI.Segmented(content, {
        label = "Your role", regKey = "role", options = options, nodot = true, height = BAR_H, size = S.SMALL,
        tip = TIP_ROLE, get = Role.Pick, set = Role.SetPick,
    })
    local owner = I.FlowOwner(content)
    local flow = owner and owner.fsFlow
    if flow and row.fsItem then
        for index = #flow, 1, -1 do
            if flow[index] == row.fsItem then
                table.remove(flow, index)
                break
            end
        end
        row.fsItem.y = 0
    end
    if barRegistered then
        if row.fsEntry then ForgetEntry(row.fsEntry) end
    else
        barRegistered = true
    end
    row:SetParent(band)
    row:ClearAllPoints()
    row:SetPoint("TOPLEFT", band, "TOPLEFT", 0, 0)
    row:SetPoint("TOPRIGHT", band, "TOPRIGHT", 0, 0)
    row:Show()
    row.fsLabel:SetText("YOUR ROLE")
    Theme.ApplyMono(row.fsLabel, S.SMALL, C.muted)
    local summary = I.Label(row, "", S.SMALL, C.cyan)
    summary:SetPoint("LEFT", row.fsHelp or row.fsLabel, "RIGHT", 8, 0)
    I.Track(function()
        summary:SetText(Role.Summary() or "")
        if row.fsHelp then row.fsHelp.fsTip = TIP_ROLE .. "\n" .. Role.Why() end
    end)
end

-------------------------------------------------------------------------------
-- Sections and rows
-------------------------------------------------------------------------------

-- A section of one role: its title, and the tag of the header (YOUR ROLE when it is the role in use, else "<ROLE> ONLY").
local function RoleSection(content, title, role, tip)
    local sec = UI.Section(content, { title = title, tip = tip })
    I.Track(function()
        local mine = RoleNow() == role
        sec.SetMeta(mine and "YOUR ROLE" or (FS.Role.TEXT[role]:upper() .. " ONLY"))
        Theme.ApplyMono(sec.meta, S.SMALL, mine and C.cyan or C.amber)
    end)
    return sec
end

local function Switch(content, key, label, extra)
    if not FS.Role.SETTINGS[key] then return end
    local o = { label = label, key = key }
    for name, value in pairs(extra or {}) do o[name] = value end
    UI.Toggle(content, o)
end

local function Choice(content, key, label, extra)
    local def = FS.Role.SETTINGS[key]
    if not def then return end
    local o = { label = label, key = key, options = def.options }
    for name, value in pairs(extra or {}) do o[name] = value end
    UI.Segmented(content, o)
end

local function Sub(key, label)
    return { sub = true, needs = key, nl = label }
end

local function Colours(content, role, key, label)
    local threat = FS.PlateThreat
    local swatches = threat and threat.SWATCHES and threat.SWATCHES[role]
    if not swatches then return end
    UI.Swatch(content, { label = "Colours", sub = true, colors = swatches, needs = key, nl = label })
end

local function Warn(content, role)
    local s = FS.Role.SETTINGS
    local warn, pct = role .. ".warn", role .. ".pct"
    Switch(content, warn, "Warn near the tank", { tip = TIP_WARN })
    local def = s[pct]
    if def then
        UI.Slider(content, { label = "Warn at", key = pct, min = def.min, max = def.max, step = def.step, fmt = "%d%%",
            sub = true, needs = warn, nl = "Warn near the tank", tip = TIP_WARNAT })
    end
    Switch(content, role .. ".aggro", "Aggro colours", { tip = TIP_AGGRO })
    Colours(content, role, role .. ".aggro", "Aggro colours")
end

-- The aggro border rows: one section on every tab, since the border belongs to the plates and not to a role. No tag in its
-- header (it is not "your role" or "another role"). The same two settings show on all four tabs, each with its own search key.
local function AggroBorder(content, tab)
    local border = FS.PlateThreat and FS.PlateThreat.BORDER
    if not border or not FS.Config then return end
    UI.Section(content, { title = "Aggro border", tip = TIP_BORDER_SECTION })
    UI.Toggle(content, { label = "Border on enemy plates", key = border.ON, regKey = border.ON .. "." .. tab, tip = TIP_BORDER })
    UI.Slider(content, { label = "Border thickness", key = border.WIDTH, regKey = border.WIDTH .. "." .. tab, min = border.MIN,
        max = border.MAX, step = 1, fmt = "%d px", sub = true, needs = border.ON, nl = "Border on enemy plates", tip = TIP_BORDER_W })
    UI.Toggle(content, { label = "Border glow", key = border.GLOW, regKey = border.GLOW .. "." .. tab, sub = true,
        needs = border.ON, nl = "Border on enemy plates", tip = TIP_BORDER_GLOW })
end

local BUILD = {}

function BUILD.tank(content)
    RoleSection(content, "Aggro on plates", "tank", TIP_PLATES)
    Switch(content, "tank.aggro", "Aggro colours", { tip = TIP_AGGRO })
    Colours(content, "tank", "tank.aggro", "Aggro colours")
    Choice(content, "tank.threat", "Threat text", { tip = TIP_THREAT })
    AggroBorder(content, "tank")
    RoleSection(content, "Alerts", "tank")
    Switch(content, "tank.lost", "Lost aggro", { tip = TIP_LOST })
    Switch(content, "tank.lost.snd", "Sound", Sub("tank.lost", "Lost aggro"))
end

function BUILD.healer(content)
    RoleSection(content, "Party frames", "healer")
    Switch(content, "heal.incoming", "Incoming heals")
    Switch(content, "heal.range", "Fade out of range")
    Switch(content, "heal.dispel", "Highlight what I can dispel")
    -- The party frames draw the pick (PartyFrames.HealthFormat). The party Style tab's own Text wins once it was set, and then
    -- this row does nothing, so it says so instead.
    Choice(content, "heal.hp", "Health text", { tip = TIP_HEALTH, enabled = function() return not StyleTextSet() end,
        reason = "The Text setting on the Party style tab is in use. Reset it there to pick here." })
    RoleSection(content, "Alerts", "healer")
    Switch(content, "heal.aggro", "A mob turns to me")
    Switch(content, "heal.aggro.snd", "Sound", Sub("heal.aggro", "A mob turns to me"))
    AggroBorder(content, "healer")
end

function BUILD.melee(content)
    RoleSection(content, "Threat", "melee")
    Warn(content, "melee")
    AggroBorder(content, "melee")
    RoleSection(content, "Range", "melee")
    Switch(content, "melee.range", "Dim target out of melee range")
end

function BUILD.ranged(content)
    RoleSection(content, "Threat", "ranged")
    Warn(content, "ranged")
    AggroBorder(content, "ranged")
    RoleSection(content, "Range", "ranged")
    Switch(content, "ranged.range", "Dim target out of spell range")
end

local function Tab(key)
    return function(content)
        if not Ready() then return end
        RoleBar(content)
        BUILD[key](content)
    end
end

-------------------------------------------------------------------------------
-- The arrow on the tab of the role in use
-------------------------------------------------------------------------------

-- CW.TabMark remembers a mark per tab, so this works before the strip exists and the window repaints it on every select.
local TAB_KEYS = { "tank", "healer", "melee", "ranged" }

local function PaintArrows()
    local role = RoleNow()
    for _, key in ipairs(TAB_KEYS) do CW.TabMark("role", key, role == key and "left" or nil) end
end

I.Track(PaintArrows)
if FS.Role and FS.Role.OnChange then
    FS.Role.OnChange(function()
        if CW.RefreshAll then CW.RefreshAll() end
    end)
end

CW.RegisterCategory({
    key = "role", label = "Roles", group = "GENERAL", order = 1,
    tabs = {
        { key = "tank", label = "Tank", build = Tab("tank") },
        { key = "healer", label = "Healer", build = Tab("healer") },
        { key = "melee", label = "Melee", build = Tab("melee") },
        { key = "ranged", label = "Ranged", build = Tab("ranged") },
    },
})
