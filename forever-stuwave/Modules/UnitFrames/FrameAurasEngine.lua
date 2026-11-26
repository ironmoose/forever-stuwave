-- Forever STUwave: Frame auras, the in combat layer
-- In combat lockdown no addon aura read works (refused or secret), so TargetAuras.lua can only HOLD the icons it drew. The
-- engine can draw them: an AuraContainer (CustomAuraContainerTemplate, the recipe the nameplates and the group frames use)
-- reads the unit's auras itself and builds the buttons, so no aura data enters Lua. A frame's blocks that sit on the same
-- side share one container (the engine flows the debuff group, then the buff group). Out of combat the Lua layer draws as it
-- always did and the containers are disabled and hidden; PLAYER_REGEN_DISABLED hands over (container enabled, shown, alpha
-- 1, the Lua blocks at alpha 0) and PLAYER_REGEN_ENABLED hands back.
--
-- Size, side, own-only, border by type and the timer are baked when a container is built (the engine runs initializeFrame
-- once per button), so a change of any of them builds a new container OUT of combat and parks the old one; a change made in
-- a fight is owed to the end of it. Every call is feature-detected and pcall'd: a client that refuses a step only loses the
-- in combat layer and keeps the held Lua icons. UNVERIFIED in game (see debug/lanes-2026-11-26/uf-b.md): a container built on
-- a unit frame, the target token retargeting on its own, and SetEnabled / Show / SetAlpha in a fight.

local _, FS = ...

local FA = FS.FrameAuras
if not FA then return end

local E = {}
FS.FrameAurasEngine = E
local function Bind(t, token)
    local T = FS.Theme
    if T and type(T.bound) == "table" and type(T.Bind) == "function" then return T.Bind(t, token) end
    return t
end

E.TEMPLATE = "CustomAuraContainerTemplate"
E.fight = false
E.BUILD_TRIES = 3
E.failures = 0
E.gaveUp = false

local PLACES = { "below", "above", "left", "right" }
local KINDS = { "Magic", "Curse", "Poison", "Disease" }
local OWN_COLOR = Bind({ 1, 0.302, 0.847, 1 }, "COLOR_CARET_POWER")   -- #ff4dd8, the Lua layer's own debuff tint

local function Quiet(obj, method, ...)
    if type(obj) ~= "table" or type(obj[method]) ~= "function" then return false end
    return (pcall(obj[method], obj, ...))
end

local function Locked()
    if type(InCombatLockdown) ~= "function" then return true end
    local ok, v = pcall(InCombatLockdown)
    return not ok or v and true or false
end

local warned = false
local function Warn(text)
    if warned then return end
    warned = true
    if FS.LogDegradeOnce then pcall(FS.LogDegradeOnce, "frame_aura_engine", "|cffff4488Forever STUwave|r: " .. text) end
end

local supported
-- The client can build the container: the template and the option enums are there.
function E.Supported()
    if supported == nil then
        supported = false
        local ext = FS.FrameExtras and FS.FrameExtras.Engine
        if ext and ext.Supported then
            supported = ext.Supported() == true
        elseif type(CreateFrame) == "function" and type(_G.AuraContainerSortMethod) == "table"
            and type(_G.AuraContainerSortDirection) == "table" then
            local info = type(C_XMLUtil) == "table" and C_XMLUtil.GetTemplateInfo or nil
            if type(info) == "function" then
                local ok, template = pcall(info, E.TEMPLATE)
                supported = ok and template ~= nil and template ~= false
            end
        end
    end
    return supported
end

-------------------------------------------------------------------------------
-- One button (runs when the engine builds it, before it turns restricted)
-------------------------------------------------------------------------------

local function SimpleBorder(button, color)
    local function edge(p1, p2, w, h)
        local t = button:CreateTexture(nil, "OVERLAY")
        t:SetColorTexture(color[1], color[2], color[3], color[4] or 1)
        t:SetPoint(p1, button, p1)
        t:SetPoint(p2, button, p2)
        if w then t:SetWidth(w) end
        if h then t:SetHeight(h) end
    end
    edge("TOPLEFT", "TOPRIGHT", nil, 1)
    edge("BOTTOMLEFT", "BOTTOMRIGHT", nil, 1)
    edge("TOPLEFT", "BOTTOMLEFT", 1, nil)
    edge("TOPRIGHT", "BOTTOMRIGHT", 1, nil)
end

local function InitButton(button, color, size, timer)
    Quiet(button, "SetMouseMotionEnabled", false)
    Quiet(button, "SetMouseClickEnabled", false)
    Quiet(button, "SetHideTooltipInCombat", true)
    pcall(function()
        local icon = button:CreateTexture(nil, "ARTWORK")
        icon:SetAllPoints(button)
        button:SetIcon(icon)
    end)
    local cooldown
    if timer == "sweep" then
        pcall(function()
            cooldown = CreateFrame("Cooldown", nil, button, "CooldownFrameTemplate")
            Quiet(cooldown, "EnableMouse", false)
            Quiet(cooldown, "EnableMouseMotion", false)
            Quiet(cooldown, "SetPoint", "TOPLEFT", button, "TOPLEFT", 1, -1)
            Quiet(cooldown, "SetPoint", "BOTTOMRIGHT", button, "BOTTOMRIGHT", -1, 1)
            Quiet(cooldown, "SetHideCountdownNumbers", true)
            Quiet(cooldown, "SetDrawEdge", false)
            Quiet(cooldown, "SetDrawBling", false)
            Quiet(cooldown, "SetReverse", true)
            button:SetDurationCooldown(cooldown)
        end)
    end
    if timer == "number" then
        pcall(function()
            local text = button:CreateFontString(nil, "OVERLAY")
            FS.Theme.ApplyMono(text, 8)
            text:SetPoint("BOTTOM", button, "BOTTOM", 0, 1)
            button:SetDurationText(text, {})
        end)
    end
    local count
    pcall(function()
        local host = CreateFrame("Frame", nil, button)
        host:SetAllPoints(button)
        Quiet(host, "EnableMouse", false)
        host:SetFrameLevel((cooldown and cooldown:GetFrameLevel() or button:GetFrameLevel()) + 1)
        count = host:CreateFontString(nil, "OVERLAY")
        count:SetPoint("BOTTOMRIGHT", button, "BOTTOMRIGHT", -1, 1)
        FS.Theme.ApplyMono(count, 9)
        button:SetApplicationCount(count)
    end)
    local opts = { count = count, borderColor = color }
    if FS.Theme.CutSizeIcon then opts.chamfer = FS.Theme.CutSizeIcon(size) end
    if not pcall(FS.Theme.SkinButton, button, opts) then pcall(SimpleBorder, button, color) end
    Quiet(button, "SetSize", size, size)
end

-------------------------------------------------------------------------------
-- One container per side
-------------------------------------------------------------------------------

-- The groups a block adds: { name, filter, candidateFilters, color }.
local function GroupsFor(cat, c)
    local border = FS.Theme.COLOR_BORDER
    if cat == "buff" then
        return { { "buff", c.mine and "HELPFUL|PLAYER" or "HELPFUL", nil, border } }
    end
    if c.byType then
        local out, all = {}, {}
        local colors = FS.Theme.DISPEL_COLORS or {}
        for _, kind in ipairs(KINDS) do
            all[kind] = true
            out[#out + 1] = { "type" .. kind, c.mine and "HARMFUL|PLAYER" or "HARMFUL", { includeDispelTypes = { [kind] = true } },
                colors[kind] or border }
        end
        out[#out + 1] = { "typeOther", c.mine and "HARMFUL|PLAYER" or "HARMFUL", { excludeDispelTypes = all }, border }
        return out
    end
    if c.mine then return { { "own", "HARMFUL|PLAYER", nil, OWN_COLOR } } end
    return { { "own", "HARMFUL|PLAYER", nil, OWN_COLOR }, { "other", "HARMFUL|!PLAYER", nil, border } }
end

local function Spec(display, place)
    local cats, sig = {}, {}
    for _, cat in ipairs({ "debuff", "buff" }) do
        local c = FA.Read(display.key, cat)
        if c.show and c.place == place then
            cats[#cats + 1] = { cat = cat, c = c, max = FA.MaxCount(display.key, cat), perLine = FA.PerLine(display.key, cat) }
            sig[#sig + 1] = table.concat({ cat, c.size, tostring(c.mine), tostring(c.byType), c.timer,
                FA.MaxCount(display.key, cat), FA.PerLine(display.key, cat) }, ":")
        end
    end
    return cats, table.concat(sig, "|")
end

local function BuildContainer(display, place, cats)
    local host = display.frame.visual
    local container = CreateFrame("AuraContainer", nil, host, E.TEMPLATE)
    local ok, err = pcall(function()
        container:SetSize(1, 1)
        container:SetFrameLevel((host:GetFrameLevel() or 1) + 6)
        local sortMethod = type(_G.AuraContainerSortMethod) == "table" and _G.AuraContainerSortMethod.Default or nil
        local sortDirection = type(_G.AuraContainerSortDirection) == "table" and _G.AuraContainerSortDirection.Normal or nil
        local gap = FA.TODAY.GAP
        local lineSize
        for _, item in ipairs(cats) do
            local c = item.c
            lineSize = math.max(lineSize or 0, item.perLine * (c.size + gap) + 1)
            for _, g in ipairs(GroupsFor(item.cat, c)) do
                local color, timer, size = g[4], c.timer, c.size
                container:AddAuraGroup(item.cat .. g[1], g[2], {
                    maxFrameCount = item.max,
                    sortMethod = sortMethod,
                    sortDirection = sortDirection,
                    candidateFilters = g[3],
                    initializeFrame = function(button) InitButton(button, color, size, timer) end,
                    layout = { elementSpacing = gap, lineSpacing = gap, groupLineSpacing = gap,
                        elementWidth = size, elementHeight = size },
                })
            end
        end
        local anchorPoint, hd, vd, vertical = FA.Flow(place)
        local anchorUtil = type(_G.AnchorUtil) == "table" and _G.AnchorUtil or nil
        container:SetFlowLayoutAnchorPoint(anchorPoint)
        container:SetFlowLayoutGrowthDirection(hd, vd)
        if vertical and anchorUtil and type(anchorUtil.FlowLayoutAxis) == "table" then
            Quiet(container, "SetFlowLayoutAxis", anchorUtil.FlowLayoutAxis.Vertical)
        end
        Quiet(container, "SetFlowLayoutMaximumLineSize", lineSize or 1)
        container:SetAlpha(0)
        container:SetEnabled(false)
        container:Hide()
    end)
    if not ok then
        Quiet(container, "SetEnabled", false)
        Quiet(container, "Hide")
        display.engParked = display.engParked or {}
        display.engParked[#display.engParked + 1] = container
        error(err, 0)
    end
    return container
end

-- A container that is no longer wanted is parked (a frame cannot be destroyed), never reused.
local function Park(display, state)
    if not state or not state.container then return end
    Quiet(state.container, "SetEnabled", false)
    Quiet(state.container, "Hide")
    display.engParked = display.engParked or {}
    display.engParked[#display.engParked + 1] = state.container
    state.container = nil
end

-- Hangs the container off the head of its side: the Lua block that is first on that side (its anchor corner does not depend
-- on how many icons it holds).
local function Seat(display, place, state, cats)
    local head = display.containers[cats[1].cat]
    local point = FA.Flow(place)
    Quiet(state.container, "ClearAllPoints")
    Quiet(state.container, "SetPoint", point, head, point, 0, 0)
end

-- Turns one container on or off for the fight.
local function Flip(display, state)
    local c = state.container
    if not c then return end
    if E.fight then
        Quiet(c, "SetUnit", display.unit)
        Quiet(c, "SetEnabled", true)
        Quiet(c, "Show")
        Quiet(c, "SetAlpha", 1)
    else
        Quiet(c, "SetAlpha", 0)
        Quiet(c, "SetEnabled", false)
        Quiet(c, "Hide")
    end
end

-- The Lua blocks give way to the engine ones in a fight, only where an engine container covers them.
local function Handover(display)
    local covered = {}
    for _, place in ipairs(PLACES) do
        local state = display.eng and display.eng[place]
        if state and state.container then
            for _, cat in ipairs(state.cats) do covered[cat] = true end
        end
    end
    for _, cat in ipairs({ "debuff", "buff" }) do
        local lua = display.containers[cat]
        if lua then lua:SetAlpha((E.fight and covered[cat]) and 0 or 1) end
    end
end

-------------------------------------------------------------------------------
-- Sync: build what is wanted, park what is not
-------------------------------------------------------------------------------

function E.Sync(display)
    if not display or E.gaveUp or not E.Supported() then return end
    if Locked() then
        display.engDirty = true
        E.dirty = true
        return
    end
    display.engDirty = nil
    display.eng = display.eng or {}
    for _, place in ipairs(PLACES) do
        local cats, sig = Spec(display, place)
        local state = display.eng[place]
        if #cats == 0 then
            if state then Park(display, state); display.eng[place] = nil end
        else
            if state and state.sig ~= sig then Park(display, state); state = nil end
            if not state then
                local ok, container = pcall(BuildContainer, display, place, cats)
                if ok then
                    E.failures = 0
                    local names = {}
                    for _, item in ipairs(cats) do names[#names + 1] = item.cat end
                    state = { sig = sig, container = container, cats = names }
                    display.eng[place] = state
                else
                    E.failures = E.failures + 1
                    Warn("frame aura container unavailable, the target and focus icons hold in a fight (" .. tostring(container) .. ")")
                    if E.failures >= E.BUILD_TRIES then E.gaveUp = true end
                end
            end
            if state and state.container then
                state.cats = {}
                for _, item in ipairs(cats) do state.cats[#state.cats + 1] = item.cat end
                Seat(display, place, state, cats)
                Flip(display, state)
            end
        end
    end
    Handover(display)
end

local function SyncAll()
    for _, display in pairs(FS.TargetAuras and FS.TargetAuras.displays or {}) do E.Sync(display) end
end

-- A new unit behind the same token (a retarget in a fight): ask the container to read again.
local function Retarget(token)
    for _, display in pairs(FS.TargetAuras and FS.TargetAuras.displays or {}) do
        if token == nil or display.key == token then
            for _, state in pairs(display.eng or {}) do
                if state.container and E.fight then
                    Quiet(state.container, "SetEnabled", false)
                    Quiet(state.container, "SetUnit", display.unit)
                    Quiet(state.container, "SetEnabled", true)
                end
            end
        end
    end
end

function E.Start()
    if E.started then return end
    E.started = true
    E.fight = Locked()
    SyncAll()
    local ev = CreateFrame("Frame")
    ev:RegisterEvent("PLAYER_REGEN_DISABLED")
    ev:RegisterEvent("PLAYER_REGEN_ENABLED")
    ev:RegisterEvent("PLAYER_TARGET_CHANGED")
    ev:RegisterEvent("PLAYER_FOCUS_CHANGED")
    ev:RegisterEvent("INSTANCE_ENCOUNTER_ENGAGE_UNIT")
    ev:SetScript("OnEvent", function(_, event)
        if event == "PLAYER_REGEN_DISABLED" then
            E.fight = true
            for _, display in pairs(FS.TargetAuras.displays) do
                for _, state in pairs(display.eng or {}) do Flip(display, state) end
                Handover(display)
            end
        elseif event == "PLAYER_REGEN_ENABLED" then
            E.fight = false
            for _, display in pairs(FS.TargetAuras.displays) do
                for _, state in pairs(display.eng or {}) do Flip(display, state) end
                Handover(display)
            end
            if E.dirty then E.dirty = false; SyncAll() end
        elseif event == "PLAYER_TARGET_CHANGED" then Retarget("target")
        elseif event == "PLAYER_FOCUS_CHANGED" then Retarget("focus")
        else Retarget("boss") end
    end)
    E.events = ev
end
