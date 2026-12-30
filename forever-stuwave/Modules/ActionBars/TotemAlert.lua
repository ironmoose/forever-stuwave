-- Forever STUwave: the Shaman "totem gone" alert
--
-- Tells a Shaman when ANY totem (Fire, Earth, Water, Air) is gone. Killed and run out are one state: the client says only that
-- the slot is empty now. Two looks, each with its own switch (the design mockup totem-gone-alert-2026-10-13, concepts A and B):
--
--   * A, the CENTRE CALLOUT (default on): one plate per lost totem, above the character, stacked downward, oldest on top. It
--     holds at full strength, fades, and is gone; dropping the totem again clears it at once. Ring pulses at the start.
--   * B, the TOTEM BUTTON FLARE (default off): the element's button on the totem tab gets a flood, a border, rings and a GONE
--     flag. It blinks for a while, then stays steady until the totem is dropped again.
--
-- The sound on the first show, "flash and glow" (the rings and the blinking; off keeps a steady border), each element
-- ("Remind me about", shared with Next Cast: FS.ShamanTotems.REMIND / Remind) and the whole alert each have an off switch.
--
-- WHERE IT HEARS ABOUT A TOTEM. Not from GetTotemInfo: that is secret in combat, and haveTotem is true with no totem standing.
-- It subscribes to FS.ShamanTotems (CombatHud/ShamanTotems.lua), whose record for each slot has a plain `up` (the duration
-- object's presence in combat, a plain read out of combat). That module starts with the Gunsight HUD; with the HUD off the
-- alert starts it itself (it is idempotent) and keeps asking it to look again while a totem stands. A slot whose presence cannot
-- be read leaves the record as it was: nothing alerts and nothing is guessed. Every value is guarded with FS.IsSecret before it
-- is compared or put in text; no secret boolean is ever truth-tested here (there is none to test: `up` is built from plain
-- answers only, so no SetAlphaFromBoolean is needed).
--
-- NEXT CAST. TA.Lost(element) hands the same verdict to HudLogic's totem rules: a totem that was up, went away without
-- being the player's own doing and has not been dropped again. It follows the reminder list, not the alert's own switches.
--
-- WHAT DOES NOT ALERT. A gone totem waits TIMING.debounce: a same element re-drop reports gone then up, and the up cancels it, so
-- nothing flashes. At the end of the wait nothing alerts when the loss is the player's own doing (Totemic Recall cast,
-- shift right click on the totem tab, a right click dismissing one totem, the game's DestroyTotem) within TIMING.dismissWindow
-- of it, in the first TIMING.worldQuiet seconds after a loading screen (the totems go with the world) or while the player is
-- dead or a ghost.
--
-- COMBAT. The secure totem buttons are only given a plain child frame (built out of combat by StyleFlare, called from
-- TotemBar's StyleButton) whose alpha and regions this file writes; a secure frame is never shown, hidden, resized, re-anchored
-- or given an attribute here. The callout is a plain frame on UIParent. Both work in combat.
--
-- ALL timings are in TIMING and all sizes, offsets and strengths in LOOK, copied from the mockup. Colours come from the theme
-- (Theme.COLOR_TOTEM for the element, the HUD scrim for the ground) and are painted from the live tables, so a picked theme and
-- its swap (Theme.OnRebind) reach them. Nothing here is verified in game: the real secrecy of GetTotemInfo, how the plate looks
-- and its seat are for the owner to judge. Harness: tools/totemalert-harness.py.

local _, FS = ...

local TA = {}
FS.TotemAlert = TA

local TIMING = {
    calloutHold = 4,        -- seconds a callout plate stands at full strength
    calloutFade = 2,        -- seconds it then takes to fade away
    pulses = 3,             -- ring pulses at the start of a callout
    pulsePeriod = 0.5,      -- seconds from one pulse to the next
    blinkFor = 4,           -- seconds a button flare blinks before it stays steady
    blinkHz = 3,            -- blinks per second
    debounce = 0.3,         -- seconds a gone totem waits for a same element re-drop before it counts
    dismissWindow = 1,      -- seconds either side of a Recall or a dismissal in which a lost totem is the player's own doing
    worldQuiet = 3,         -- seconds after a loading screen in which nothing alerts (the totems went with the world)
    recheck = 0.5,          -- seconds between asks of the totem state while a totem stands
}
TA.TIMING = TIMING

-- Sizes and strengths in design px (UI units = design * FS.Layout.Scale()), from the mockup's alertA, btn and chips.
local LOOK = {
    seat = { x = -6, top = 300 },       -- the stack's top edge: from UIParent CENTER, over the character (Gunsight root x)
    plate = {
        w = 228, h = 34, gap = 9, fillMix = 0.24,
        accentW = 3.5, accentTop = 8, accentTrim = 16,
        tile = 26, tileX = 9, tileY = 4, tileMix = 0.16, glyph = 18,
        textX = 42, textW = 180, nameMid = 11.4, subMid = 24.7, nameSize = 13, subSize = 9.5,
    },
    rings = { { 4, 0.6 }, { 9, 0.28 }, { 14, 0.14 } },     -- the pulse rings: offset out from the plate, strength
    glow = 0.6,                                             -- the border glow's strength (the mockup blurs the stroke)
    levels = { on = 1, off = 0.3, steady = 0.72 },          -- the flare's look in each half of the blink, and after it
    washBase = 0.1, washGain = 0.28,                        -- the flood's strength: base + gain * level
    edgeBase = 0.5, edgeGain = 0.5,                         -- the border's strength
    flareRings = { { 3, 0.6 }, { 7, 0.28 } },               -- the flare's rings, lit in the "on" half only
    flag = { pitch = 6.9, pad = 14, h = 14, rise = 22, tailHalf = 4, tailH = 4.5, tailSteps = 3, text = 10 },
    layers = { glow = -8, fill = -7, ring = -6, flood = -1 },   -- draw sublevels
    level = 1,                                              -- frame levels over the totem button's own text host
}

local ELEMENTS = { "fire", "earth", "water", "air" }
local NSLOTS = #ELEMENTS
local LABEL = "GONE"
local TITLE_TOTEM = "TOTEM"
local MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
local SOUND_NAMES = { "RAID_WARNING", "TELL_MESSAGE" }
local RECALL_ID = 36936                 -- Totemic Recall (the same id TotemBar.lua carries)
local WHITE = { 1, 1, 1, 1 }
local BLACK = { 0, 0, 0, 1 }

-------------------------------------------------------------------------------
-- Settings: each alert part has an off switch
-------------------------------------------------------------------------------

local SETTINGS = {
    master = {
        key = "totems.alert", default = true, label = "Totem gone alert",
        tip = "Tells you when one of your totems is gone, whether it was killed or ran out. It stays quiet after Totemic "
            .. "Recall and when you dismiss your totems yourself. The list above says which elements it covers.",
    },
    callout = {
        key = "totems.alert.callout", default = true, label = "Centre callout",
        tip = "A plate above your character that names the totem. It holds for a few seconds, fades, and clears the "
            .. "moment you drop the totem again.",
    },
    flare = {
        key = "totems.alert.flare", default = false, label = "Totem button flare",
        tip = "The element's button on the totem tab flares and shows a GONE flag. It blinks for a few seconds, then stays "
            .. "lit until you drop the totem again.",
    },
    sound = {
        key = "totems.alert.sound", default = true, label = "Play a sound",
        tip = "One sound when an alert first shows.",
    },
    flash = {
        key = "totems.alert.flash", default = true, label = "Flash and glow",
        tip = "Rings pulse round the plate and the button blinks. Off keeps a steady border and no rings.",
    },
}
TA.SETTINGS = SETTINGS

if FS.Config and FS.Config.RegisterDefault then
    for _, def in pairs(SETTINGS) do FS.Config.RegisterDefault(def.key, def.default) end
end

local function Setting(def)
    local config = FS.Config
    if config and config.Get then
        local value = config.Get(def.key)
        if type(value) == "boolean" then return value end
    end
    return def.default
end

-- true when the shared reminder list covers this slot's element (FS.ShamanTotems.Remind)
local function Remind(slot)
    local totems = FS.ShamanTotems
    return totems ~= nil and totems.Remind ~= nil and totems.Remind(slot) == true
end

-------------------------------------------------------------------------------
-- Small helpers
-------------------------------------------------------------------------------

local Theme = FS.Theme

local function Secret(v)
    local guard = FS.IsSecret
    return guard ~= nil and guard(v) == true
end

local function PlainNum(v)
    if Secret(v) or type(v) ~= "number" or v ~= v then return nil end
    return v
end

local function PlainName(v)
    if Secret(v) or type(v) ~= "string" or v == "" then return nil end
    return v
end

local logged = {}
local function LogOnce(key, msg)
    if logged[key] then return end
    logged[key] = true
    if FS.LogDegradeOnce then
        pcall(FS.LogDegradeOnce, "totemalert_" .. key, "|cffff4488Forever STUwave|r: totem alert: " .. tostring(msg))
    end
end

local function Now() return GetTime() end

local function Scale()
    return (FS.Layout and FS.Layout.Scale and FS.Layout.Scale()) or 1
end

local function Round(x) return math.floor(x + 1 / 2) end

local function InCombat()
    return InCombatLockdown ~= nil and InCombatLockdown() and true or false
end

local function ElementColor(element)
    local set = Theme.COLOR_TOTEM
    local c = type(set) == "table" and set[element] or nil
    return type(c) == "table" and c or WHITE
end

-- the dark ground the plates and the flag ink come from: the HUD scrim (bound to the bar track for a picked theme)
local function Ground()
    local c = Theme.COLOR_HUD_SCRIM
    return type(c) == "table" and c or BLACK
end

local function Mix(a, b, t)
    if Theme.MixRgb then return Theme.MixRgb(a, b, t) end
    return a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t
end

-------------------------------------------------------------------------------
-- State: one row per slot
-------------------------------------------------------------------------------

-- up: what the totem state module last said; name: the totem's own name while it stood (the record forgets it the moment the slot
-- empties); pendingAt: the gone totem waiting out the debounce; calloutAt / flareAt: when each look started; *Phase, level,
-- pulse: what was last painted (State reads them).
local A = {}
for slot = 1, NSLOTS do A[slot] = { up = false, pulse = 0, level = 0 } end

local plates = {}                       -- slot -> the callout plate
local flares = {}                       -- slot -> the flare frame on that element's button
local host                              -- the callout's frame on UIParent
local ticker                            -- the one OnUpdate frame
local awake = false
local ready = false
local worldAt                           -- GetTime at the last loading screen
local recallAt                          -- GetTime at the player's last Totemic Recall
local dismissAt = {}                    -- slot -> GetTime at the player's last dismissal of that totem
local lastAsk = 0

-------------------------------------------------------------------------------
-- Sound
-------------------------------------------------------------------------------

local function Chime()
    if type(PlaySound) ~= "function" then return end
    local kit = _G.SOUNDKIT
    if type(kit) ~= "table" then return end
    for _, name in ipairs(SOUND_NAMES) do
        if type(kit[name]) == "number" then
            pcall(PlaySound, kit[name])
            return
        end
    end
end

-------------------------------------------------------------------------------
-- The callout plate
-------------------------------------------------------------------------------

local function BuildHost()
    if host then return host end
    host = CreateFrame("Frame", "FSTotemAlertCallout", UIParent)
    host:SetFrameStrata("HIGH")
    host:SetSize(1, 1)
    return host
end

local function BuildPlate(slot)
    local L = LOOK.plate
    local plate = CreateFrame("Frame", "FSTotemAlertPlate" .. slot, BuildHost())
    plate.fsSlot = slot
    plate.glow = Theme.AddCut2Texture(plate, Theme.SLICE_CUT2_GLOW_TEXTURE, WHITE, "BACKGROUND", LOOK.layers.glow,
        -Theme.SLICE_CUT2_GLOW_PAD)
    plate.fill = Theme.AddCut2Texture(plate, Theme.SLICE_CUT2_FILL_TEXTURE, WHITE, "BACKGROUND", LOOK.layers.fill)
    plate.border = Theme.AddCut2Texture(plate, Theme.SLICE_CUT2_OUTLINE_TEXTURE, WHITE, "BORDER")
    plate.rings = {}
    for i = 1, #LOOK.rings do
        plate.rings[i] = Theme.AddCut2Texture(plate, Theme.SLICE_CUT2_OUTLINE_TEXTURE, WHITE, "BACKGROUND", LOOK.layers.ring)
    end
    plate.accent = plate:CreateTexture(nil, "ARTWORK")
    plate.tile = CreateFrame("Frame", nil, plate)
    plate.tile.fill = Theme.AddCut2Texture(plate.tile, Theme.SLICE_CUT2_FILL_TEXTURE, WHITE, "BACKGROUND")
    plate.tile.ring = Theme.AddCut2Texture(plate.tile, Theme.SLICE_CUT2_OUTLINE_TEXTURE, WHITE, "BORDER")
    plate.glyph = plate.tile:CreateTexture(nil, "ARTWORK")
    plate.glyph:SetTexture(MEDIA .. "totem_" .. ELEMENTS[slot] .. ".tga")
    plate.fsName = plate:CreateFontString(nil, "OVERLAY")
    plate.fsSub = plate:CreateFontString(nil, "OVERLAY")
    plate:SetAlpha(0)
    plate:Hide()
    plates[slot] = plate
    return plate
end

local function PaintPlate(slot)
    local plate = plates[slot]
    if not plate then return end
    local c = ElementColor(ELEMENTS[slot])
    local ground = Ground()
    local r, g, b = Mix(ground, c, LOOK.plate.fillMix)
    plate.fill:SetVertexColor(r, g, b, 1)
    plate.border:SetVertexColor(c[1], c[2], c[3], 1)
    plate.glow:SetVertexColor(c[1], c[2], c[3], LOOK.glow)
    for i, ring in ipairs(plate.rings) do ring:SetVertexColor(c[1], c[2], c[3], LOOK.rings[i][2]) end
    plate.accent:SetColorTexture(c[1], c[2], c[3], 1)
    r, g, b = Mix(ground, c, LOOK.plate.tileMix)
    plate.tile.fill:SetVertexColor(r, g, b, 1)
    plate.tile.ring:SetVertexColor(c[1], c[2], c[3], 1)
    plate.glyph:SetVertexColor(c[1], c[2], c[3], 1)
    local white = Theme.COLOR_TEXT_WHITE or WHITE
    plate.fsName:SetTextColor(white[1], white[2], white[3], 1)
    plate.fsSub:SetTextColor(c[1], c[2], c[3], 1)
end

-- Sizes, offsets and font sizes at the layout scale. Plain frames and regions only.
local function SeatPlate(slot, s)
    local plate, L = plates[slot], LOOK.plate
    if not plate then return end
    plate:SetSize(L.w * s, L.h * s)
    for i, ring in ipairs(plate.rings) do
        local off = LOOK.rings[i][1] * s
        ring:ClearAllPoints()
        ring:SetPoint("TOPLEFT", plate, "TOPLEFT", -off, off)
        ring:SetPoint("BOTTOMRIGHT", plate, "BOTTOMRIGHT", off, -off)
    end
    plate.accent:ClearAllPoints()
    plate.accent:SetPoint("TOPLEFT", plate, "TOPLEFT", 0, -L.accentTop * s)
    plate.accent:SetSize(L.accentW * s, (L.h - L.accentTrim) * s)
    plate.tile:SetSize(L.tile * s, L.tile * s)
    plate.tile:ClearAllPoints()
    plate.tile:SetPoint("TOPLEFT", plate, "TOPLEFT", L.tileX * s, -L.tileY * s)
    plate.glyph:ClearAllPoints()
    plate.glyph:SetPoint("CENTER", plate.tile, "CENTER", 0, 0)
    plate.glyph:SetSize(L.glyph * s, L.glyph * s)
    local white = Theme.COLOR_TEXT_WHITE or WHITE
    Theme.ApplyMono(plate.fsName, Round(L.nameSize * s), white)
    Theme.ApplyMono(plate.fsSub, Round(L.subSize * s), ElementColor(ELEMENTS[slot]))
    for _, fs in ipairs({ plate.fsName, plate.fsSub }) do
        fs:SetWidth(L.textW * s)
        if fs.SetWordWrap then fs:SetWordWrap(false) end
        fs:SetJustifyH("LEFT")
        fs:ClearAllPoints()
    end
    plate.fsName:SetPoint("LEFT", plate, "TOPLEFT", L.textX * s, -L.nameMid * s)
    plate.fsSub:SetPoint("LEFT", plate, "TOPLEFT", L.textX * s, -L.subMid * s)
    PaintPlate(slot)
end

-- The plates in the order they began, the oldest on top, each one plate and a gap under the one before.
local function Restack()
    if not host then return end
    local s = Scale()
    host:ClearAllPoints()
    host:SetPoint("CENTER", UIParent, "CENTER", LOOK.seat.x * s, LOOK.seat.top * s)
    local order = {}
    for slot = 1, NSLOTS do
        if A[slot].calloutAt then order[#order + 1] = slot end
    end
    table.sort(order, function(x, y)
        local ax, ay = A[x].calloutAt, A[y].calloutAt
        if ax ~= ay then return ax < ay end
        return x < y
    end)
    local pitch = (LOOK.plate.h + LOOK.plate.gap) * s
    for i, slot in ipairs(order) do
        local plate = plates[slot]
        plate:ClearAllPoints()
        plate:SetPoint("TOP", host, "CENTER", 0, -(i - 1) * pitch)
    end
end

-- "Searing Totem" reads SEARING, anything else keeps its whole name; nothing readable means no name.
local function ShortName(name)
    if not name then return nil end
    local short = (name:gsub("%s*[Tt]otem%s*$", ""))
    if short == "" then return nil end
    return short:upper()
end

local function ElementName(slot)
    return ELEMENTS[slot]:upper()
end

local function SetPlateText(slot)
    local plate = plates[slot]
    local short = ShortName(A[slot].name)
    if short then
        plate.fsName:SetText(short .. " " .. LABEL)
    else
        plate.fsName:SetText(TITLE_TOTEM .. " " .. LABEL)
    end
    plate.fsSub:SetText(ElementName(slot) .. " " .. TITLE_TOTEM)
end

local function EndCallout(slot)
    local a = A[slot]
    if not a.calloutAt then return end
    a.calloutAt, a.calloutPhase, a.pulse = nil, nil, 0
    local plate = plates[slot]
    if plate then
        plate:Hide()
        plate:SetAlpha(0)
    end
    Restack()
end

-- One frame of a plate: hold, then fade, then gone; the rings pulse at the start. Returns true while the plate is live.
local function PaintCallout(slot, now, flash)
    local a, plate = A[slot], plates[slot]
    if not (a.calloutAt and plate) then return false end
    local t = now - a.calloutAt
    if t >= TIMING.calloutHold + TIMING.calloutFade then
        EndCallout(slot)
        return false
    end
    local alpha = 1
    a.calloutPhase = "hold"
    if t > TIMING.calloutHold then
        alpha = 1 - (t - TIMING.calloutHold) / TIMING.calloutFade
        a.calloutPhase = "fade"
    end
    plate:SetAlpha(alpha)
    local pulse = 0
    if flash and t < TIMING.pulses * TIMING.pulsePeriod then
        pulse = 1 - (t % TIMING.pulsePeriod) / TIMING.pulsePeriod
    end
    a.pulse = pulse
    for _, ring in ipairs(plate.rings) do ring:SetAlpha(pulse) end
    plate.glow:SetAlpha(flash and 1 or 0)
    return true
end

local function StartCallout(slot, now)
    local plate = plates[slot]
    if not plate then return end
    local a = A[slot]
    a.calloutAt = now
    SetPlateText(slot)
    PaintPlate(slot)
    plate:SetAlpha(1)
    plate:Show()
    Restack()
    PaintCallout(slot, now, Setting(SETTINGS.flash))
end

-------------------------------------------------------------------------------
-- The button flare (built by StyleFlare out of combat, painted by alpha in or out of it)
-------------------------------------------------------------------------------

local function PaintFlareColors(f, element)
    local c = ElementColor(element)
    local ground = Ground()
    f.wash:SetVertexColor(c[1], c[2], c[3], 1)
    f.border:SetVertexColor(c[1], c[2], c[3], 1)
    f.glow:SetVertexColor(c[1], c[2], c[3], LOOK.glow)
    for i, ring in ipairs(f.rings) do ring:SetVertexColor(c[1], c[2], c[3], LOOK.flareRings[i][2]) end
    f.flag:SetColorTexture(c[1], c[2], c[3], 1)
    for _, step in ipairs(f.tail) do step:SetColorTexture(c[1], c[2], c[3], 1) end
    f.flagText:SetTextColor(ground[1], ground[2], ground[3], 1)
end

local function SeatFlare(f, s)
    local F = LOOK.flag
    for i, ring in ipairs(f.rings) do
        local off = LOOK.flareRings[i][1] * s
        ring:ClearAllPoints()
        ring:SetPoint("TOPLEFT", f, "TOPLEFT", -off, off)
        ring:SetPoint("BOTTOMRIGHT", f, "BOTTOMRIGHT", off, -off)
    end
    local width = #LABEL * F.pitch + F.pad
    f.flag:ClearAllPoints()
    f.flag:SetPoint("BOTTOM", f, "TOP", 0, (F.rise - F.h) * s)
    f.flag:SetSize(width * s, F.h * s)
    local stepH = F.tailH / F.tailSteps
    for i, step in ipairs(f.tail) do
        step:ClearAllPoints()
        step:SetPoint("TOP", f.flag, "BOTTOM", 0, -(i - 1) * stepH * s)
        step:SetSize(2 * F.tailHalf * (F.tailSteps - i + 1) / F.tailSteps * s, stepH * s)
    end
    f.flagText:ClearAllPoints()
    f.flagText:SetPoint("CENTER", f.flag, "CENTER", 0, 0)
    Theme.ApplyMono(f.flagText, Round(F.text * s), WHITE)
    f.flagText:SetText(LABEL)
end

local function BuildFlare(button)
    local f = CreateFrame("Frame", nil, button)
    f:SetAllPoints(button)
    f.wash = Theme.AddCut2Texture(f, Theme.SLICE_CUT2_FILL_TEXTURE, WHITE, "ARTWORK", LOOK.layers.flood)
    f.glow = Theme.AddCut2Texture(f, Theme.SLICE_CUT2_GLOW_TEXTURE, WHITE, "BACKGROUND", LOOK.layers.glow,
        -Theme.SLICE_CUT2_GLOW_PAD)
    f.border = Theme.AddCut2Texture(f, Theme.SLICE_CUT2_OUTLINE_TEXTURE, WHITE, "BORDER")
    f.rings = {}
    for i = 1, #LOOK.flareRings do
        f.rings[i] = Theme.AddCut2Texture(f, Theme.SLICE_CUT2_OUTLINE_TEXTURE, WHITE, "BACKGROUND", LOOK.layers.ring)
    end
    f.flag = f:CreateTexture(nil, "OVERLAY")
    f.tail = {}
    for i = 1, LOOK.flag.tailSteps do f.tail[i] = f:CreateTexture(nil, "OVERLAY") end
    f.flagText = f:CreateFontString(nil, "OVERLAY")
    f:SetAlpha(0)
    return f
end

local function FlarePhase(t, flash)
    if not flash or t >= TIMING.blinkFor then return "steady" end
    if (t * TIMING.blinkHz) % 1 < 1 / 2 then return "on" end
    return "off"
end

-- One frame of a flare: the blink, then steady. Alpha writes on the plain overlay only. Returns true while it is still blinking.
local function PaintFlare(slot, now, flash)
    local a = A[slot]
    if not a.flareAt then return false end
    local phase = FlarePhase(now - a.flareAt, flash)
    local k = LOOK.levels[phase]
    a.flarePhase, a.level = phase, k
    local f = flares[slot]
    if f then
        f:SetAlpha(1)
        f.wash:SetAlpha(LOOK.washBase + LOOK.washGain * k)
        f.border:SetAlpha(LOOK.edgeBase + LOOK.edgeGain * k)
        f.glow:SetAlpha(flash and k or 0)
        local ringAlpha = (flash and phase == "on") and 1 or 0
        for _, ring in ipairs(f.rings) do ring:SetAlpha(ringAlpha) end
    end
    return phase ~= "steady"
end

local function StartFlare(slot, now)
    local a = A[slot]
    a.flareAt = now
    PaintFlare(slot, now, Setting(SETTINGS.flash))
end

local function EndFlare(slot)
    local a = A[slot]
    if not a.flareAt then return end
    a.flareAt, a.flarePhase, a.level = nil, nil, 0
    local f = flares[slot]
    if f then f:SetAlpha(0) end
end

-------------------------------------------------------------------------------
-- The ticker: only while something is live
-------------------------------------------------------------------------------

local Step

local function Wake()
    if ticker and not awake then
        awake = true
        ticker:SetScript("OnUpdate", Step)
    end
end

local function Sleep()
    if ticker and awake then
        awake = false
        ticker:SetScript("OnUpdate", nil)
    end
end

-- true when the player's own act or the world explains a lost totem
local function Explained(slot, goneAt)
    local window = TIMING.dismissWindow
    if recallAt and math.abs(goneAt - recallAt) <= window then return true end
    local at = dismissAt[slot]
    if at and math.abs(goneAt - at) <= window then return true end
    if worldAt and goneAt - worldAt < TIMING.worldQuiet then return true end
    if type(UnitIsDeadOrGhost) == "function" then
        local ok, dead = pcall(UnitIsDeadOrGhost, "player")
        if ok and not Secret(dead) and dead == true then return true end
    end
    return false
end

local function Fire(slot, now)
    if not (Setting(SETTINGS.master) and Remind(slot)) then return end
    if Setting(SETTINGS.callout) then StartCallout(slot, now) end
    if Setting(SETTINGS.flare) then StartFlare(slot, now) end
    if Setting(SETTINGS.sound) then Chime() end
    Wake()
end

-- Whether an alert part is wanted for a slot right now (the switches may change while it is up).
local function Wanted(slot, setting)
    return Setting(SETTINGS.master) and Remind(slot) and Setting(setting)
end

local function PaintAll(now)
    local flash = Setting(SETTINGS.flash)
    local live = false
    for slot = 1, NSLOTS do
        if PaintCallout(slot, now, flash) then live = true end
        if PaintFlare(slot, now, flash) then live = true end
    end
    return live
end

local function StepBody(now)
    -- ask the state module first: a totem it finds gone starts the debounce below in this same frame
    local totems = FS.ShamanTotems
    if totems and now - lastAsk >= TIMING.recheck then
        lastAsk = now
        totems.Tick(now)
    end
    local pending = false
    for slot = 1, NSLOTS do
        local a = A[slot]
        if a.pendingAt then
            if now - a.pendingAt >= TIMING.debounce then
                local goneAt = a.pendingAt
                a.pendingAt = nil
                if not a.up and not Explained(slot, goneAt) then
                    a.lost = true
                    Fire(slot, now)
                end
            else
                pending = true
            end
        end
    end
    local live = PaintAll(now)
    if not (live or pending or (totems and totems.AnyUp())) then Sleep() end
end

Step = function()
    local ok, err = pcall(StepBody, Now())
    if not ok then
        LogOnce("tick", err)
        Sleep()
    end
end

-------------------------------------------------------------------------------
-- What the totem state says
-------------------------------------------------------------------------------

local function OnRecord(slot, rec)
    local a = A[slot]
    if not a or type(rec) ~= "table" then return end
    local up = rec.up == true
    local name, id = PlainName(rec.name), PlainNum(rec.spellID)
    if up ~= a.up then
        a.up = up
        if up then
            a.lost, a.spellID = nil, id
            -- the totem is back (a re-drop reports gone then up): nothing pending, nothing showing
            a.name = name
            a.pendingAt = nil
            EndCallout(slot)
            EndFlare(slot)
            Wake()
        else
            a.pendingAt = Now()
            Wake()
        end
    elseif up and (name or id) then
        a.name, a.spellID = name, id
    end
end

-- The player's own acts: a dismissed totem is no surprise.
local function Dismissed(slot)
    local now = Now()
    local n = PlainNum(slot)
    if n and A[n] then dismissAt[n], A[n].lost = now, nil end
end

-- the totems are put away or went with the world: nothing is owed a re-drop
local function ForgetLost()
    for slot = 1, NSLOTS do A[slot].lost = nil end
end

local function DismissedAll()
    for slot = 1, NSLOTS do dismissAt[slot] = Now() end
    ForgetLost()
end

-- PostClick on an element button: a right click dismisses that totem, with Shift all of them
local function OnClick(self, mouse)
    if mouse ~= "RightButton" then return end
    if type(IsShiftKeyDown) == "function" and IsShiftKeyDown() == true then
        DismissedAll()
    else
        local slot = self.fsDef and self.fsDef.slot
        if slot then Dismissed(slot) end
    end
end

local function OnEvent(_, event, unit, _, spellId)
    if event == "UNIT_SPELLCAST_SUCCEEDED" then
        if not Secret(unit) and unit == "player" then
            local id = PlainNum(spellId)
            if id == RECALL_ID then
                recallAt = Now()
                ForgetLost()
            end
        end
    elseif event == "PLAYER_ENTERING_WORLD" then
        worldAt = Now()
        ForgetLost()
    elseif event == "PLAYER_DEAD" then
        ForgetLost()
    end
end

-------------------------------------------------------------------------------
-- Settings changed while an alert is up
-------------------------------------------------------------------------------

local function Refresh()
    local now = Now()
    for slot = 1, NSLOTS do
        if not Wanted(slot, SETTINGS.callout) then EndCallout(slot) end
        if not Wanted(slot, SETTINGS.flare) then EndFlare(slot) end
    end
    PaintAll(now)
end

local function Repaint()
    for slot = 1, NSLOTS do PaintPlate(slot) end
    for slot, f in pairs(flares) do PaintFlareColors(f, ELEMENTS[slot]) end
end

-- the picked theme's swap (Theme.RebindColors): the mixes and the element colours are read again
if Theme.OnRebind then Theme.OnRebind(Repaint) end

local function Reseat()
    local s = Scale()
    for slot = 1, NSLOTS do SeatPlate(slot, s) end
    Restack()
end

-------------------------------------------------------------------------------
-- The totem tab's hook: TotemBar.lua's StyleButton calls this on every seat of an element button, out of combat
-------------------------------------------------------------------------------

function TA.StyleFlare(button, _, scale)
    local def = button and button.fsDef
    local slot = def and def.slot
    if not (slot and A[slot]) then return end
    if not button.fsFlare then
        if InCombat() then return end           -- a frame is never made under a secure parent in combat; the next seat builds it
        button.fsFlare = BuildFlare(button)
        button:HookScript("PostClick", OnClick)
    end
    local f = button.fsFlare
    f:SetFrameLevel((button:GetFrameLevel() or 0) + LOOK.level)
    SeatFlare(f, scale or Scale())
    PaintFlareColors(f, ELEMENTS[slot])
    flares[slot] = f
    PaintFlare(slot, Now(), Setting(SETTINGS.flash))
end

-------------------------------------------------------------------------------
-- Public reads
-------------------------------------------------------------------------------

-- A snapshot of one slot, for the checks: callout "hold" | "fade" | nil, flare "on" | "off" | "steady" | nil, whether a gone
-- totem is still waiting out the debounce, the flare's level (0 when none) and the plate's ring pulse (0 when none).
function TA.State(slot)
    local a = A[slot]
    if not a then return { pending = false, level = 0, pulse = 0 } end
    return { callout = a.calloutPhase, flare = a.flarePhase, pending = a.pendingAt ~= nil, level = a.level, pulse = a.pulse }
end

function TA.Clear()
    for slot = 1, NSLOTS do
        A[slot].pendingAt = nil
        EndCallout(slot)
        EndFlare(slot)
    end
end

function TA.IsReady() return ready end

-- For Next Cast. true, spellID, name (of the totem last seen; either may be nil) when the element's totem was up, is
-- ticked in the reminder list and is gone; false when it is not; nil when that cannot be told.
function TA.Lost(element)
    for slot = 1, NSLOTS do
        if ELEMENTS[slot] == element then
            local totems = FS.ShamanTotems
            local rec = ready and totems and totems.Get(slot)
            if not rec or rec.known ~= true then return nil end
            local a = A[slot]
            if not (a.lost and rec.up ~= true and Remind(slot)) then return false end
            return true, a.spellID, a.name
        end
    end
    return nil
end

-------------------------------------------------------------------------------
-- Start
-------------------------------------------------------------------------------

local function Init()
    if ready then return end
    local totems = FS.ShamanTotems
    if not totems then return end
    ready = true
    -- the totem state starts with the Gunsight HUD; with the HUD off nothing else would, and it is idempotent
    if not totems.IsStarted() then totems.Start() end
    worldAt = Now()
    ticker = CreateFrame("Frame", "FSTotemAlertTicker")
    BuildHost()
    for slot = 1, NSLOTS do BuildPlate(slot) end
    Reseat()
    if FS.Layout and FS.Layout.OnRescale then FS.Layout.OnRescale(Reseat) end

    local events = CreateFrame("Frame")
    events:SetScript("OnEvent", function(...)
        local ok, err = pcall(OnEvent, ...)
        if not ok then LogOnce("event", err) end
    end)
    if not FS.FrameHelpers.RegisterEvent(events, "UNIT_SPELLCAST_SUCCEEDED", "player") then
        FS.FrameHelpers.RegisterEvent(events, "UNIT_SPELLCAST_SUCCEEDED")
    end
    FS.FrameHelpers.RegisterEvent(events, "PLAYER_ENTERING_WORLD")
    FS.FrameHelpers.RegisterEvent(events, "PLAYER_DEAD")
    if type(hooksecurefunc) == "function" and type(_G.DestroyTotem) == "function" then
        hooksecurefunc("DestroyTotem", Dismissed)
    end

    for slot = 1, NSLOTS do
        local rec = totems.Get(slot)
        if rec then
            A[slot].up = rec.up == true
            A[slot].name = PlainName(rec.name)
            A[slot].spellID = PlainNum(rec.spellID)
        end
    end
    totems.Subscribe(OnRecord)
    if FS.Config and FS.Config.OnChange then
        for _, def in pairs(SETTINGS) do FS.Config.OnChange(def.key, Refresh) end
        if totems.REMIND then
            for _, def in pairs(totems.REMIND) do FS.Config.OnChange(def.key, Refresh) end
        end
    end
    if totems.AnyUp() then Wake() end
end

-- Module power (m.class): off, the alert builds nothing and listens for nothing. Only a Shaman has totems.
local loader = CreateFrame("Frame")
loader:RegisterEvent("PLAYER_LOGIN")
loader:SetScript("OnEvent", function(self)
    self:UnregisterEvent("PLAYER_LOGIN")
    local MS = FS.ModuleSwitch
    if MS and not MS.On("m.class") then return end
    local ok, _, token = pcall(UnitClass, "player")
    if not ok or Secret(token) or token ~= "SHAMAN" then return end
    Init()
end)
