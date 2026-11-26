-- Forever STUwave: Target/Focus Auras
-- Custom TARGET and FOCUS buff/debuff aura display, parametrized over unit
-- token (BuildAuraDisplay) rather than two divergent copies of this file.
-- Built like Buffs.lua's PLAYER aura display (icon pool, Theme chrome,
-- event-driven refresh) but neither target nor focus has a Blizzard aura
-- frame of its own on this client to hide -- there is nothing to reskin,
-- only a gap to fill. Debuffs get visual priority (closest to the panel,
-- own-cast tint) per the player's ask: "I want to see my own dots on the target."

local _, FS = ...

-------------------------------------------------------------------------------
-- Theme (shared chrome + palette; see Theme.lua for signatures)
-------------------------------------------------------------------------------

local ApplyMono = FS.Theme.ApplyMono
local SkinButton = FS.Theme.SkinButton
local SetAuraLabel = FS.FrameHelpers.SetAuraLabel
local SetTipSpell = FS.FrameHelpers.SetTipSpell
local COLOR_BORDER = FS.Theme.COLOR_BORDER

-- Own-cast debuff tint. Not a canonical design token (mirrors Buffs.lua's own
-- local COLOR_BORDER_EXPIRING) -- Theme.COLOR_POWER is this addon's cyan
-- power-bar color, not pink, so this reuses UnitFrames.lua's local pink
-- (COLOR_CARET_POWER, #ff4dd8) value instead of a mismatched token.
local function Bind(t, token)
    local T = FS.Theme
    if T and type(T.bound) == "table" and type(T.Bind) == "function" then return T.Bind(t, token) end
    return t
end
-- A picked theme binds it to the caret power token, the same pink FrameAuras and its engine bind their own-cast tint to.
local COLOR_OWN_CAST = Bind({ 1, 0.302, 0.847, 1 }, "COLOR_CARET_POWER") -- #ff4dd8

-------------------------------------------------------------------------------
-- Layout constants (the defaults of the Auras settings, see FrameAuras.lua)
-------------------------------------------------------------------------------

local FA = FS.FrameAuras
local ICON_SIZE = FA.TODAY.SIZE
local ICON_SPACING = FA.TODAY.GAP

-------------------------------------------------------------------------------
-- Small helpers
-------------------------------------------------------------------------------

-- Prints a failure message once per label instead of once per aura/event.
-- Shared plumbing lives in FrameHelpers.lua (FS.FrameHelpers.NewStepRunner);
-- this file keeps its own message wording (dup convention, see
-- FrameHelpers.lua's header on why these wrappers are duplicated per file).
local _, ReportOnce = FS.FrameHelpers.NewStepRunner(function(label)
    return "ForeverSTUwave targetauras: " .. label
end)

local function ReportRegisterFailure(event, err)
    ReportOnce("register " .. event, err)
end

local function SafeRegisterUnitEvent(events, event, unit)
    FS.FrameHelpers.SafeRegisterUnitEvent(events, event, unit, ReportRegisterFailure)
end

-- Recolors a SkinButton border. Dup of Buffs.lua's TintAuraBorder (per-file
-- helper duplication convention, see FrameHelpers.lua's header).
local function TintAuraBorder(skin, color)
    if not skin or not skin.border then return end
    local r, g, b, a = color[1], color[2], color[3], color[4] or 1
    for _, region in pairs(skin.border) do
        if region.fsFlat then
            region:SetColorTexture(r, g, b, a)
        else
            region:SetVertexColor(r, g, b, a)
        end
    end
end

-- Short duration label. Dup of Buffs.lua's FormatDuration (same per-file
-- duplication convention).
local function FormatDuration(remaining)
    if remaining > 3600 then
        return string.format("%dh", math.floor(remaining / 3600))
    elseif remaining > 60 then
        return string.format("%dm", math.floor(remaining / 60))
    else
        return string.format("%ds", math.floor(remaining))
    end
end

-- Seconds left on an aura, or nil when that cannot be answered: no expiry
-- recorded (a permanent buff) or a secret value arithmetic can't touch.
-- Reads this file's own aura shape (`expirationTime`, as returned by
-- FS.FrameHelpers.ReadAuraSlot).
-- nil means "draw no countdown", never a guess at a value we can't read.
local function SecondsRemaining(aura)
    local expiration = aura and aura.expirationTime
    if not expiration or expiration == 0 then return nil end
    if FS.IsSecret and FS.IsSecret(expiration) then return nil end
    local now = GetTime and GetTime()
    if not now then return nil end
    return expiration - now
end

-------------------------------------------------------------------------------
-- Aura reading
-------------------------------------------------------------------------------

local function ReadAuraSlot(unit, index, filter)
    return FS.FrameHelpers.ReadAuraSlot(unit, index, filter, ReportOnce)
end

-------------------------------------------------------------------------------
-- Button pool
-------------------------------------------------------------------------------

-- A hidden target frame leaves its aura icons mouse-live but invisible, so they show no tooltip.
local function AuraButton_OnEnter(self)
    if FS.UnitFrames and FS.UnitFrames.IsHidden(self.unit) then return end
    GameTooltip:SetOwner(self, "ANCHOR_TOPLEFT")
    FS.FrameHelpers.ShowAuraTooltip(self)
end

local function AuraButton_OnLeave()
    GameTooltip:Hide()
end

-- Icon + count + duration, skinned once via Theme.SkinButton and reused across refreshes (a pool per block, rebuilt when
-- the block's icon size changes). Same construction as Buffs.lua's CreateAuraButton.
local function CreateAuraButton(parent, size)
    local button = CreateFrame("Frame", nil, parent)
    button:SetSize(size, size)
    button:EnableMouse(true)
    button:SetScript("OnEnter", AuraButton_OnEnter)
    button:SetScript("OnLeave", AuraButton_OnLeave)

    -- Seated by FS.FrameHelpers.SeatAuraTile right after SkinButton below, once the chamfer is known: plate behind,
    -- icon inset ceil(c / 2) and cropped, label plates.
    local icon = button:CreateTexture(nil, "ARTWORK")
    icon:SetAllPoints(button)
    button.icon = icon

    local count = button:CreateFontString(nil, "OVERLAY")
    ApplyMono(count, 9)
    button.count = count

    local duration = button:CreateFontString(nil, "OVERLAY")
    ApplyMono(duration, 8)
    button.duration = duration

    SkinButton(button, { count = count })
    FS.FrameHelpers.SeatAuraTile(button)
    button.fsBaseColor = COLOR_BORDER
    button.unit = nil
    button.filter = nil
    button.auraIndex = nil
    button.fsName, button.fsSpellID = nil, nil

    button:Hide()
    return button
end

-- The sweep (timer = "sweep"): a plain cooldown over the icon, built the first time a button needs it.
local function EnsureSweep(button)
    if button.fsSweep then return button.fsSweep end
    local ok, cd = pcall(CreateFrame, "Cooldown", nil, button, "CooldownFrameTemplate")
    if not ok or not cd then return nil end
    pcall(function()
        cd:SetAllPoints(button.icon)
        cd:SetHideCountdownNumbers(true)
        cd:SetDrawEdge(false)
        cd:SetReverse(true)
    end)
    button.fsSweep = cd
    return cd
end

local function AcquireButton(pool, parent, index)
    local button = pool[index]
    if not button then
        button = CreateAuraButton(parent, pool.size)
        pool[index] = button
    end
    return button
end

local function ReleaseUnused(pool, fromIndex)
    for i = fromIndex, #pool do
        pool[i]:Hide()
    end
end

-- A pool of buttons at `size`; a pool at another size is emptied (its buttons stay hidden) and replaced.
local function PoolFor(holder, cat, size)
    local pool = holder[cat]
    if pool and pool.size == size then return pool end
    if pool then ReleaseUnused(pool, 1) end
    pool = { size = size }
    holder[cat] = pool
    return pool
end

-------------------------------------------------------------------------------
-- Per-unit display state
-------------------------------------------------------------------------------

-- Keyed by unit token ("player", "target", "focus", "boss1".."boss5"); each display owns its own containers and pools, so
-- scanning one unit never touches another's icons.
local displays = {}
local ORDER = { "debuff", "buff" }

-- One container per block, parented to the frame's visual. A block that is off keeps its container hidden. Containers are
-- sized to the icons that are drawn (a one pixel floor at none), so a block that follows another sits right behind it.
local function BuildAuraDisplay(key, unit, frame)
    local display = { key = key, unit = unit, frame = frame, pools = {}, counts = { debuff = 0, buff = 0 }, containers = {} }
    for _, cat in ipairs(ORDER) do
        local container = CreateFrame("Frame", nil, frame.visual)
        container:SetSize(1, 1)
        container:Hide()
        display.containers[cat] = container
    end
    displays[unit] = display
    return display
end

-- Hangs each shown block off the frame (or the block before it on the same side) and sizes it to what it holds.
local function Layout(display)
    local key = display.key
    local last = {}
    for _, cat in ipairs(ORDER) do
        local container = display.containers[cat]
        local c = FA.Read(key, cat)
        if c.show then
            container:ClearAllPoints()
            local ref = last[c.place] or display.frame.visual
            for _, a in ipairs(FA.Anchors(c.place)) do
                container:SetPoint(a[1], ref, a[2], a[3], a[4])
            end
            local w, h = FA.Extent(c.place, display.counts[cat], c.size, ICON_SPACING, FA.PerLine(key, cat))
            if FA.Sideways(c.place) then container:SetSize(w, h) else container:SetHeight(h) end
            container:Show()
            last[c.place] = container
        else
            container:Hide()
        end
    end
end

-------------------------------------------------------------------------------
-- Refresh
-------------------------------------------------------------------------------

local function ApplyAuraData(button, aura, unit, filter, index, isDebuff, c)
    button.icon:SetTexture(aura.icon)
    if aura.count and aura.count > 1 then
        SetAuraLabel(button.count, aura.count)
        button.count:Show()
    else
        SetAuraLabel(button.count, nil)
        button.count:Hide()
    end

    -- Tooltip lookup fields: `index` is the same slot the aura was just read from.
    button.unit = unit
    button.filter = filter
    button.auraIndex = index
    -- Caches the spell id and name for the in-combat tooltip, where the slot cannot be read.
    SetTipSpell(button, aura.spellId, aura.name)

    local remaining = SecondsRemaining(aura)
    if c.timer == "number" and remaining and remaining > 0 then
        SetAuraLabel(button.duration, FormatDuration(remaining))
    else
        SetAuraLabel(button.duration, nil)
    end
    if c.timer == "sweep" then
        local cd = EnsureSweep(button)
        local dur, exp = aura.duration, aura.expirationTime
        if cd then
            if type(dur) == "number" and type(exp) == "number" and not (FS.IsSecret and (FS.IsSecret(dur) or FS.IsSecret(exp)))
                and dur > 0 then
                pcall(cd.SetCooldown, cd, exp - dur, dur)
                cd:Show()
            else
                cd:Hide()
            end
        end
    elseif button.fsSweep then
        button.fsSweep:Hide()
    end

    -- `caster` is a plain string field, not a secret value (PartyFrames.lua's FindPlayerCastBuff compares it the same way).
    local baseColor = COLOR_BORDER
    if isDebuff and aura.caster == "player" then
        baseColor = COLOR_OWN_CAST
    end
    if isDebuff and c.byType then
        local kind = aura.dispelType
        if type(kind) == "string" and not (FS.IsSecret and FS.IsSecret(kind)) then
            baseColor = FS.Theme.DISPEL_COLORS and FS.Theme.DISPEL_COLORS[kind] or baseColor
        end
    end
    button.fsBaseColor = baseColor
    TintAuraBorder(button.fsSkin, baseColor)
end

local function RefreshCategory(display, cat)
    local key, unit = display.key, display.unit
    local c = FA.Read(key, cat)
    local isDebuff = cat == "debuff"
    local container = display.containers[cat]
    local pool = PoolFor(display.pools, cat, c.size)
    local filter = isDebuff and (c.mine and "HARMFUL|PLAYER" or "HARMFUL") or (c.mine and "HELPFUL|PLAYER" or "HELPFUL")
    local perLine = FA.PerLine(key, cat)
    local max = FA.MaxCount(key, cat)
    local shown = 0
    for slot = 1, max do
        local aura = ReadAuraSlot(unit, slot, filter)
        if not aura then break end
        shown = shown + 1
        local button = AcquireButton(pool, container, shown)
        ApplyAuraData(button, aura, unit, filter, slot, isDebuff, c)
        local point, x, y = FA.SlotPoint(c.place, shown - 1, c.size, ICON_SPACING, perLine)
        button:ClearAllPoints()
        button:SetPoint(point, container, point, x, y)
        button:Show()
    end
    ReleaseUnused(pool, shown + 1)
    return shown
end

local function ReleaseAll(display)
    for _, cat in ipairs(ORDER) do
        if display.pools[cat] then ReleaseUnused(display.pools[cat], 1) end
        display.counts[cat] = 0
    end
    Layout(display)
end

local function RefreshDisplay(display)
    if not display then return end
    local unit = display.unit
    if not UnitExists(unit) then
        ReleaseAll(display)
        return
    end

    -- Aura reads are REFUSED (not secret, refused with an error) under combat lockdown. Bailing keeps whatever is already
    -- drawn rather than clearing on a refusal (Buffs.lua's RefreshAurasEvent comment: the 9.2MB leak this gate avoids).
    -- The in combat layer (FrameAurasEngine.lua) draws the blocks while the lockdown lasts.
    if not FS.AurasReadable() then return end

    for _, cat in ipairs(ORDER) do
        local c = FA.Read(display.key, cat)
        if c.show then
            local ok, countOrErr = pcall(RefreshCategory, display, cat)
            if ok then
                display.counts[cat] = countOrErr
            else
                ReportOnce("refresh " .. cat .. "s (" .. unit .. ")", countOrErr)
            end
        else
            if display.pools[cat] then ReleaseUnused(display.pools[cat], 1) end
            display.counts[cat] = 0
        end
    end
    Layout(display)
end

local function Safe(display)
    local ok, err = pcall(RefreshDisplay, display)
    if not ok then ReportOnce("refresh " .. tostring(display and display.unit), err) end
end

-- A setting changed (or a profile switch): every block lays out again, reads again, and the in combat layer follows.
local function ApplyKey(key)
    for _, entry in ipairs(FA.Units(key)) do
        local display = displays[entry.unit]
        if display then
            Layout(display)
            Safe(display)
            local engine = FS.FrameAurasEngine
            if engine and engine.Sync then pcall(engine.Sync, display) end
        end
    end
end

-------------------------------------------------------------------------------
-- Init (event-driven only: no OnUpdate or ticker anywhere in this file; a ticker driven aura scan under combat lockdown
-- caused a 9.2MB leak on 2026-09-20, see Buffs.lua's RefreshAurasEvent comment)
-------------------------------------------------------------------------------

local function Init()
    -- A frame switched off on the Unit Frames page is not built (FS.target and the rest are nil): its blocks are skipped.
    local any = false
    for _, key in ipairs(FA.FRAMES) do
        for _, entry in ipairs(FA.Units(key)) do
            BuildAuraDisplay(key, entry.unit, entry.frame)
            any = true
        end
    end
    if not any then return end

    for _, key in ipairs(FA.FRAMES) do
        for _, entry in ipairs(FA.Units(key)) do
            local display = displays[entry.unit]
            local events = CreateFrame("Frame")
            SafeRegisterUnitEvent(events, "UNIT_AURA", entry.unit)
            if key == "target" then events:RegisterEvent("PLAYER_TARGET_CHANGED") end
            if key == "focus" then events:RegisterEvent("PLAYER_FOCUS_CHANGED") end
            if key == "boss" then
                events:RegisterEvent("INSTANCE_ENCOUNTER_ENGAGE_UNIT")
                events:RegisterEvent("UNIT_TARGETABLE_CHANGED")
            end
            events:SetScript("OnEvent", function() Safe(display) end)
        end
        local keyName = key
        FS.FrameStyle.OnChange(keyName, function() ApplyKey(keyName) end)
    end

    -- The one event that makes the combat gate survivable: a scan when the lockdown lifts, so an aura applied in combat and
    -- still running afterwards is drawn (Buffs.lua's PLAYER_REGEN_ENABLED comment).
    local function RefreshAll()
        for _, display in pairs(displays) do Safe(display) end
    end
    local regenEvents = CreateFrame("Frame")
    regenEvents:RegisterEvent("PLAYER_REGEN_ENABLED")
    regenEvents:RegisterEvent("PLAYER_ENTERING_WORLD")
    regenEvents:SetScript("OnEvent", RefreshAll)
    -- The scan is refused while the client still says auras are secret: the shared retry chain (Theme.lua) runs it again.
    if FS.OnAurasReadable then FS.OnAurasReadable(RefreshAll) end

    for _, display in pairs(displays) do
        Layout(display)
        Safe(display)
    end
    local engine = FS.FrameAurasEngine
    if engine and engine.Start then pcall(engine.Start) end
end

local function Start()
    if InCombatLockdown() then
        local regen = CreateFrame("Frame")
        regen:RegisterEvent("PLAYER_REGEN_ENABLED")
        regen:SetScript("OnEvent", function(self)
            self:UnregisterEvent("PLAYER_REGEN_ENABLED")
            Init()
        end)
    else
        Init()
    end
end

-- Public: the displays by unit and the entry points the in combat layer and the harness use.
FS.TargetAuras = { displays = displays, Layout = Layout, Refresh = Safe, Apply = ApplyKey, Init = Init }

-- Module power (Core/ModuleSwitch.lua): the aura blocks hang off the unit frames, so they belong to Unit frames. With that
-- switch off there are no frames to hang them on, nothing here runs and no event is registered.
if FS.ModuleSwitch then
    FS.ModuleSwitch.WhenOn("m.uf", Start)
else
    Start()
end
