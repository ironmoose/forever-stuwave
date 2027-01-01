-- Forever STUwave: Unit Frames
-- Custom PLAYER, TARGET, FOCUS, and five BOSS unit frames built on
-- SecureUnitButtonTemplate, replacing Blizzard's default frames rather than
-- recoloring them. There is no custom pet frame here; the pet UI lives in
-- PetFrame.lua/PetActionBar.lua/PetCastBar.lua.
-- This is interface 16001 (a 12.0-era modern engine), so most C_*
-- namespaces exist; every possibly-missing API is feature-detected at the
-- call site rather than gated on a version/build check.
--
-- DEFERRED (not built this pass):
--   - rounded corners (needs a proper 9-slice backdrop, next cycle)
--   - the CRT scanline overlay
-- Both frames are fully usable without them.

local _, FS = ...
local function Bind(t, token)
    local T = FS.Theme
    if T and type(T.bound) == "table" and type(T.Bind) == "function" then return T.Bind(t, token) end
    return t
end

-- Chrome helpers/constants shared with future component skins live in
-- Theme.lua (loaded immediately before this file, see the .toc); localized
-- here for call-site brevity.
local ApplyFontGeneric = FS.Theme.ApplyFontGeneric
local ApplyMono = FS.Theme.ApplyMono
local AddOuterGlow = FS.Theme.AddOuterGlow
local AddRoundedFill = FS.Theme.AddRoundedFill
local AddGradientBorder = FS.Theme.AddGradientBorder
local COLOR_TEXT_WHITE = FS.Theme.COLOR_TEXT_WHITE
local PANEL_RADIUS = FS.Theme.PANEL_RADIUS
local COLOR_BG = FS.Theme.COLOR_BG
local COLOR_BORDER = FS.Theme.COLOR_BORDER
local COLOR_BAR_BORDER = FS.Theme.COLOR_BAR_BORDER
local COLOR_HEALTH = FS.Theme.COLOR_HEALTH
local COLOR_POWER = FS.Theme.COLOR_POWER
local COLOR_HEAL = FS.Theme.COLOR_HEAL
local FONT_ORBITRON = FS.Theme.FONT_ORBITRON
local FLAT_TEXTURE = FS.Theme.FLAT_TEXTURE
local HATCH_TEXTURE = FS.Theme.HATCH_TEXTURE
local COLOR_CARET_HEALTH = FS.Theme.COLOR_CARET_HEALTH
local COLOR_CARET_POWER = FS.Theme.COLOR_CARET_POWER

-- Dim a Blizzard default frame that is also an Edit Mode system the
-- sanctioned way: kill its events, alpha it to 0, disable its mouse. Must
-- run out of combat. Shared implementation lives in FrameHelpers.lua
-- (FS.FrameHelpers).
local DimBlizzardFrame = FS.FrameHelpers.DimBlizzardFrame

-------------------------------------------------------------------------------
-- Palette (locked mockup values)
-------------------------------------------------------------------------------

local COLOR_REACTION_FRIEND  = Bind({ 0.224, 1, 0.078, 1 }, "COLOR_FRIEND")        -- #39ff14
local COLOR_REACTION_NEUTRAL = { 0.918, 1, 0, 1 }            -- #eaff00
local COLOR_REACTION_HOSTILE = { 1, 0.027, 0.227, 1 }        -- #ff073a
-- Solid bright green (was translucent 0.35) per the player's in-game review:
-- "incoming heals work and shields work but the art is not like the mockup."
-- COLOR_HEAL is the same #39ff14 the mockup's --green uses.
local COLOR_HEAL_OVERLAY     = { COLOR_HEAL[1], COLOR_HEAL[2], COLOR_HEAL[3], 0.92 }
-- White tint for the absorb overlay's hatch texture (see health.absorbOverlay
-- construction below): the texture's own alpha carries the diagonal-stripe
-- pattern, this just keeps the stripes bright rather than flat-tinting a
-- solid rectangle the way the old translucent-white shield did.
local COLOR_ABSORB_OVERLAY   = { 1, 1, 1, 0.9 }

-- Dead/ghost/offline state treatment (UpdateHealthBar). Grey, not an alert
-- color; mirrors PartyFrames.lua's own STATE_* constants so a dead/offline
-- target and a dead/offline party row read the same way. Kept local per this
-- addon's "game-semantic values stay local to their module" pattern rather
-- than promoted to Theme.lua.
local STATE_BAR_COLOR    = { 0.35, 0.35, 0.35, 1 }
local STATE_ROW_ALPHA    = 0.55
local STATE_DEAD_TEXT    = "Dead"
local STATE_GHOST_TEXT   = "Ghost"
local STATE_OFFLINE_TEXT = "Offline"

local GLOW_TEXTURE      = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\glow_round.tga"

-- Square 256x256 class-icon atlas. CLASS_ICON_TCOORDS is cut for this square
-- sheet, not the circular "UI-Classes-Circles" atlas -- that one rendered the
-- icon as a circle regardless of the tcoord crop. Confirmed in-game on interface 16001.
local CLASS_ICON_ATLAS = "Interface\\WorldStateFrame\\Icons-Classes"

-------------------------------------------------------------------------------
-- Layout constants
-------------------------------------------------------------------------------

local PANEL_WIDTH     = 260
-- (mock: .frame padding 5px 6px; the horizontal 6 is Style.UNIT.PAD_X, read through Style.PadX for the iron plates)
local PAD_Y            = 5 -- (vertical)
local BORDER_THICK     = 2
local NAME_ROW_HEIGHT  = 22
local HEALTH_HEIGHT    = 16
local POWER_HEIGHT     = 16 -- same as health per the locked design; paired with the 11pt bar font below (was 14/14) -- a 16px bar reads fine at 11pt, it was only cramped at 14pt
local NAME_GAP         = 3 -- mock: .namerow margin-bottom (name row -> first bar)
local BAR_GAP          = 6 -- mock: .bars gap (between the two bars)
local PANEL_HEIGHT     = PAD_Y * 2 + NAME_ROW_HEIGHT + NAME_GAP + HEALTH_HEIGHT + BAR_GAP + POWER_HEIGHT
local PANEL_HEIGHT_NO_POWER = PANEL_HEIGHT - POWER_HEIGHT - BAR_GAP -- power bar hidden (unit has no power type)

-- The per frame look (FrameStyle.lua): size, bars, text, data row. Every default equals the constants above.
local Style = FS.FrameStyle

-- The panel height for a frame from its settings: pads, the data row, the health bar and, with a power bar, the gap and
-- the power bar. At the defaults this is PANEL_HEIGHT (73), or PANEL_HEIGHT_NO_POWER (51) with the power bar hidden.
local function PanelHeight(frame, showPower)
    local key = frame.styleKey
    local styled = FS.FrameStyles and FS.FrameStyles.Height(frame, showPower)
    if styled then return styled end
    local parts = FS.FrameParts and FS.FrameParts.Height(frame, showPower)
    if parts then return parts end
    local fixed, gap = Style.FixedHeight(key)
    local height = fixed + Style.Number(key, "hpH")
    local power = Style.Number(key, "mpH")
    if showPower and power > 0 then height = height + gap + power end
    return height
end

-------------------------------------------------------------------------------
-- Feature detection (module scope, checked once)
-------------------------------------------------------------------------------

local HAS_INCOMING_HEALS = type(UnitGetIncomingHeals) == "function"
local HAS_TOTAL_ABSORBS = type(UnitGetTotalAbsorbs) == "function"
local HAS_CLASS_ICON_TCOORDS = type(CLASS_ICON_TCOORDS) == "table"
local HAS_RAID_CLASS_COLORS  = type(RAID_CLASS_COLORS) == "table"
local HAS_C_TIMER = type(C_Timer) == "table" and type(C_Timer.After) == "function"
local HAS_GET_UNIT_NAME = type(GetUnitName) == "function"
local unitHasPowerType = _G["UnitHasPowerType"]
local HAS_UNIT_HAS_POWER_TYPE = type(unitHasPowerType) == "function"
local POWER_TYPE_MANA = (Enum and Enum.PowerType and Enum.PowerType.Mana) or 0

-- Raid-target-marker feature detection (UpdateRaidMarker, below). Same pair
-- Nameplates.lua's nameplate raid marker already checks.
local HAS_GET_RAID_TARGET_INDEX = type(GetRaidTargetIndex) == "function"
local HAS_RAID_TARGET_TEXTURE_SETTER = type(SetRaidTargetIconTexture) == "function"

-- Warned once per session (mirrors StanceBar.lua's warnedNoCooldownApi
-- pattern), not once per frame built: five-plus unit frames share this flag
-- so a missing UnitGetTotalAbsorbs prints exactly one chat line, not one per
-- frame constructed.
local warnedNoTotalAbsorbs = false

-- Dead/ghost/offline predicates (UpdateHealthBar, below, via
-- IsUnitOffline/IsUnitDeadOrGhost/IsUnitGhost). Mirrors PartyFrames.lua's own
-- feature-detection comment: the out-of-combat secret-value audit found
-- these three PLAIN (not on the health/power/absorbs/range secret list) for
-- player/target/pet, but in-combat secrecy is UNVERIFIED here, so every call
-- site still runs the result through FS.IsSecret before truth-testing it
-- rather than trusting the audit alone.
local HAS_UNIT_IS_DEAD_OR_GHOST = type(UnitIsDeadOrGhost) == "function"
local HAS_UNIT_IS_GHOST = type(UnitIsGhost) == "function"
local HAS_UNIT_IS_CONNECTED = type(UnitIsConnected) == "function"

-- Bounded one-shot retry for UpdateWatchedUnitName's uncached-name case (see
-- below): 0.2s is generous enough for the server round trip that resolves an
-- uncached player's name. The budget is keyed to the unit's GUID, not the
-- frame, so a re-target inside the delay starts a fresh budget for the new
-- unit instead of colliding with the old one's in-flight timer.
local NAME_RETRY_DELAY = 0.2
local NAME_RETRY_MAX_ATTEMPTS = 3

-------------------------------------------------------------------------------
-- Small helpers
-------------------------------------------------------------------------------

local function Colorize(text, r, g, b)
    return string.format("|cff%02x%02x%02x%s|r",
        math.floor(r * 255 + 0.5), math.floor(g * 255 + 0.5), math.floor(b * 255 + 0.5), text)
end

local function ApplyOrbitron(fontString, size, color)
    ApplyFontGeneric(fontString, FONT_ORBITRON, size, color)
end

-- A glow alpha through the theme's glow strength (Shades draws a third of it); every other theme answers the value unchanged.
local function GlowA(a)
    local scaled = FS.Theme.GlowScaled
    return scaled and scaled(a) or a
end

-- Radial glow primitive for small ROUND elements only (class icon, level
-- badge) -- a glow_round.tga texture, ADD blend, tinted (r,g,b,alpha),
-- anchored to `region` inset NEGATIVE by `inset` on all sides so it blooms
-- OUTSIDE the region rather than over it. The panel's own outward glow and
-- the bars use different mechanisms (see AddOuterGlow; bars have no glow at
-- all) since a stretched radial texture reads as a rectangular box on
-- anything wider or taller than it is round.
-- `region` may be a Frame-like object (StatusBar/Frame/Button -- anything
-- that can own a texture) or a plain Texture/FontString region (which can't
-- own a texture itself), in which case the glow is created on its parent and
-- anchored to the region's own edges.
local function AddSoftGlow(region, r, g, b, alpha, inset)
    local owner = region.CreateTexture and region or region:GetParent()
    local glow = owner:CreateTexture(nil, "BACKGROUND")
    glow:SetTexture(GLOW_TEXTURE)
    glow:SetPoint("TOPLEFT", region, "TOPLEFT", -inset, inset)
    glow:SetPoint("BOTTOMRIGHT", region, "BOTTOMRIGHT", inset, -inset)
    glow:SetBlendMode("ADD")
    glow:SetVertexColor(r, g, b, GlowA(alpha))
    if FS.Theme.MuteGlow then FS.Theme.MuteGlow(glow) end
    return glow
end

-------------------------------------------------------------------------------
-- Bar building blocks
-------------------------------------------------------------------------------

-- SetDesaturated is a Texture method, not a global, so this is a per-call
-- existence check rather than a module-level HAS_ flag (same caution as
-- PartyFrames.lua's own copy of this helper).
local function SetBarDesaturated(bar, desaturated)
    local tex = bar:GetStatusBarTexture()
    if tex and tex.SetDesaturated then
        tex:SetDesaturated(desaturated)
    end
end

-- Outer bar shell: cut-corner (TOP-LEFT and BOTTOM-RIGHT; round under the A/B
-- flag) track/border/glow chrome at Theme.CutSize(height). Delegates to the
-- shared pill-bar builder in FrameHelpers.lua (FS.FrameHelpers.CreatePillBar).
local function CreateStatBar(parent, height, color, fontSize)
    return FS.FrameHelpers.CreatePillBar(parent, {
        height = height,
        fillColor = color,
        borderColor = COLOR_BAR_BORDER,
        styleText = function(text) ApplyMono(text, fontSize or 14) end,
    })
end

-- Pulsing leading-edge caret: a 3px colored line (health green, power pink,
-- via the color argument passed to the shared builder), full bar height,
-- with a gentle alpha pulse and no glow. Rides
-- bar:GetStatusBarTexture()'s RIGHT edge, which the engine repositions from
-- the (secret) value, so no cur/max fraction is ever computed here. The one
-- tradeoff: at full value the caret sits at the far-right edge instead of
-- hiding (UpdateCaretFull below papers over this by hiding it outright at
-- 100%), which is cosmetic and secret-safe. Delegates to the shared builder
-- in FrameHelpers.lua (FS.FrameHelpers.CreateCaret), which also documents the
-- bar+2 host-frame-level reasoning.
local CreateCaret = FS.FrameHelpers.CreateCaret

-- Shared 12.0 secret-value guard (see Theme.lua); FS is captured above.
local IsSecret = FS.IsSecret

-- The unit's class token, or nil when it is unknown or secret. In a battleground (and in combat) UnitIsPlayer and
-- UnitClass can answer secret values, and a secret token may not index a table ("attempted to index a table that
-- cannot be indexed with secret keys", live 2026-11-05), so every answer goes to IsSecret first.
local function PlainIsPlayer(unit)
    local isPlayer = UnitIsPlayer(unit)
    if IsSecret(isPlayer) then return nil end
    return isPlayer and true or false
end

local function PlainClassFile(unit)
    local _, classFile = UnitClass(unit)
    if IsSecret(classFile) or type(classFile) ~= "string" then return nil end
    return classFile
end

-- Secret-safe overlay bar (incoming heal / absorb shield): a StatusBar CHILD
-- of the health bar, driven only through whitelisted engine setters
-- (SetMinMaxValues/SetValue accept secret args -- the same mechanism the
-- health bar's own fill already relies on in UpdateHealthBar below), so it
-- renders correctly even though `max`/the overlay's own value are secret on
-- every unit but "player". No cur/max fraction is ever computed in Lua: its
-- LEFT edge rides `anchorTexture`'s RIGHT edge, a LIVE frame-relative anchor
-- that the engine repositions on its own -- exactly the technique CreateCaret
-- above already uses for the caret's position. `anchorTexture` is the health
-- bar's own fill texture for the first overlay in the chain (heal), or the
-- PREVIOUS overlay's fill texture to chain a second one after it (absorb
-- after heal), so multiple overlays stack left-to-right automatically and
-- each collapses to nothing when its own value is 0 -- no Hide()/Show()
-- toggling needed, the engine renders a zero-value StatusBar as zero width.
-- KNOWN APPROXIMATION, not pixel-accurate: because the overlay's own width is
-- the REMAINING gap (bar's right edge minus the previous fill's right edge),
-- not the bar's full width, its rendered fill is `remainingGap * value/max`,
-- not the geometrically "correct" `fullBarWidth * value/max` a Blizzard
-- heal-prediction bar shows. Computing the correct version needs `max - cur`,
-- which is illegal arithmetic on two secret values, so this trades pixel
-- accuracy for legality: the segment is always contained within the
-- remaining space and grows monotonically with the incoming/absorb amount,
-- but under-represents large heals/shields except near empty health. Needs
-- an in-game pass with a known heal amount at partial health to judge
-- whether this approximation reads well enough, or whether a full-width
-- overlay + Frame:SetClipsChildren (if it clips correctly on THIS client --
-- unverified, and this addon has already found one nominally-present API,
-- masking, that silently does not clip on this client) is worth trying next.
local function CreateOverlayBar(bar, color, anchorTexture)
    local overlay = CreateFrame("StatusBar", nil, bar)
    overlay:SetPoint("TOP", bar, "TOP", 0, 0)
    overlay:SetPoint("BOTTOM", bar, "BOTTOM", 0, 0)
    overlay:SetPoint("LEFT", anchorTexture, "RIGHT", 0, 0)
    overlay:SetPoint("RIGHT", bar, "RIGHT", 0, 0)
    overlay:SetStatusBarTexture(FLAT_TEXTURE)
    overlay:SetStatusBarColor(color[1], color[2], color[3], color[4] or 0.35)
    overlay:SetMinMaxValues(0, 1)
    overlay:SetValue(0)
    overlay:SetFrameLevel(bar:GetFrameLevel() + 1)
    return overlay
end

-------------------------------------------------------------------------------
-- Name row building blocks
-------------------------------------------------------------------------------

local LEVEL_BADGE_MIN_WIDTH = 26
local LEVEL_BADGE_PAD = 10

-- Sized for this file's 22px-tall inline nameRow -- deliberately NOT
-- Nameplates.lua's own RAID_MARKER_SIZE (25), which is sized for that
-- file's vertically-stacked nameplate layout. Game-semantic values stay
-- local to their module (see this file's other such constants).
local RAID_MARKER_SIZE = 16

-- Same cut chrome as the panel, sized down for the small chip, with a
-- stronger drop-shadow on the number than the shared default so it reads as
-- glowing at this small size. Delegates to FrameHelpers.lua's
-- FS.FrameHelpers.CreateLevelChip.
local function CreateLevelBadge(parent)
    return FS.FrameHelpers.CreateLevelChip(parent, {
        width = LEVEL_BADGE_MIN_WIDTH,
        height = 16,
        shadowOffset = { 1.5, -1.5 },
    })
end

-- Borderless class icon with a soft radial glow_round.tga halo behind it
-- (tinted per-class in UpdateClassIcon). Replaces an earlier flat ADD-blended
-- color square, which rendered as an ugly hard-edged box for white-ish class
-- colors (Priest).
local function CreateClassIcon(parent, size)
    local icon = parent:CreateTexture(nil, "ARTWORK", nil, 1)
    icon:SetSize(size, size)
    icon:SetTexture(CLASS_ICON_ATLAS)

    local glow = AddSoftGlow(icon, 1, 1, 1, 0.45, 3) -- color patched per-class in UpdateClassIcon

    return icon, glow
end

-------------------------------------------------------------------------------
-- Style: the settings of FrameStyle.lua applied to a built frame
-------------------------------------------------------------------------------

-- Secure sizes cannot change in combat: they wait for PLAYER_REGEN_ENABLED, one pending apply per frame and part, the
-- latest wins (the function reads the settings when it runs).
local pendingSecure = {}
local regenWatcher = CreateFrame("Frame")
regenWatcher:SetScript("OnEvent", function(self)
    self:UnregisterEvent("PLAYER_REGEN_ENABLED")
    local list = pendingSecure
    pendingSecure = {}
    for _, fn in pairs(list) do pcall(fn) end
end)
local function RunOutOfCombat(frame, tag, fn)
    local id = tag .. tostring(frame)
    if InCombatLockdown() and not frame.preview then
        pendingSecure[id] = fn
        regenWatcher:RegisterEvent("PLAYER_REGEN_ENABLED")
    else
        pendingSecure[id] = nil
        fn()
    end
end

local SetPanelHeight   -- assigned with the power visibility code below

-- Focus and boss are sized in design px by Layout (scaled); player and target in UI units.
local function PanelWidth(frame)
    local width = (FS.FrameParts and FS.FrameParts.Width(frame)) or Style.Number(frame.styleKey, "w")
    if frame.unit and (frame.unit == "focus" or frame.unit:match("^boss%d$")) then
        local scale = FS.Layout.Scale and FS.Layout.Scale() or 1
        return width * (type(scale) == "number" and scale or 1)
    end
    return width
end

local function SeatPanelWidth(frame)
    if frame.followsWidth then return end   -- boss 2 to 5 take boss 1's edges
    RunOutOfCombat(frame, "w", function() frame:SetWidth(PanelWidth(frame)) end)
end

-- The data row: where the class icon, raid marker, name and level chip sit, with the sizes and nudges of the settings.
-- Hidden parts give their space to the name. Player is [icon][marker][name]...[level]; the others are mirrored.
local function SeatDataRow(f)
    local key, row = f.styleKey, f.nameRow
    local icon, marker, name, badge = f.classIcon, f.raidMarker, f.name, f.levelBadge
    local rowHeight = Style.RowHeight(key)
    row:SetHeight(rowHeight)
    row:SetShown(rowHeight > 0)

    local size = Style.Number(key, "iconSize")
    icon:SetSize(size, size)
    local iconX, markX = Style.Number(key, "iconX"), Style.Number(key, "markX")
    local nameX, levelX = Style.Number(key, "nameX"), Style.Number(key, "levelX")
    local hasIcon = Style.Get(key, "classIcon") or Style.Get(key, "portrait")
    local hasLevel = Style.Get(key, "level")

    ApplyOrbitron(name, Style.Number(key, "nameSize"))
    name:SetShown(Style.Get(key, "name") == true)
    badge:SetShown(hasLevel == true)
    if f.levelText then
        ApplyFontGeneric(f.levelText, FONT_ORBITRON, Style.Number(key, "levelSize"), COLOR_BORDER)
        f.levelText:SetShadowOffset(1.5, -1.5)
    end

    -- An iron plate's 6 pixel stair cuts the corner: the icon and the level badge, the two pieces that stand in the top corners
    -- (6 and 6 pixels in), move one pixel inward so their corners clear the stair's diagonal (Core/ThemeMaterials.lua).
    local mats = FS.ThemeMaterials
    local nudge = (mats and mats.IsIron and mats.IsIron()) and 1 or 0
    iconX, levelX = iconX + (f.mirrored and -nudge or nudge), levelX + (f.mirrored and nudge or -nudge)

    icon:ClearAllPoints()
    marker:ClearAllPoints()
    badge:ClearAllPoints()
    name:ClearAllPoints()
    if f.mirrored then
        -- [level badge] .... [name, right-aligned] [raid marker] [class icon]
        badge:SetPoint("LEFT", row, "LEFT", levelX, 0)
        icon:SetPoint("RIGHT", row, "RIGHT", iconX, 0)
        if hasIcon then
            marker:SetPoint("RIGHT", icon, "LEFT", -4 + markX, 0)
        else
            marker:SetPoint("RIGHT", row, "RIGHT", markX, 0)
        end
        name:SetPoint("RIGHT", marker, "LEFT", -4 + nameX, 0)
        if hasLevel then
            name:SetPoint("LEFT", badge, "RIGHT", 6 + nameX, 0)
        else
            name:SetPoint("LEFT", row, "LEFT", nameX, 0)
        end
        name:SetJustifyH("RIGHT")
    else
        -- [class icon] [raid marker] [name] .... [level badge]
        icon:SetPoint("LEFT", row, "LEFT", iconX, 0)
        badge:SetPoint("RIGHT", row, "RIGHT", levelX, 0)
        if hasIcon then
            marker:SetPoint("LEFT", icon, "RIGHT", 4 + markX, 0)
        else
            marker:SetPoint("LEFT", row, "LEFT", markX, 0)
        end
        name:SetPoint("LEFT", marker, "RIGHT", 4 + nameX, 0)
        if hasLevel then
            name:SetPoint("RIGHT", badge, "LEFT", -6 + nameX, 0)
        else
            name:SetPoint("RIGHT", row, "RIGHT", nameX, 0)
        end
        name:SetJustifyH("LEFT")
    end
end

-- The bars: height (pill chrome re-cut at the new chamfer), the gap under the data row, the value text.
local function SeatBars(f)
    local key = f.styleKey
    local health, power = f.health, f.power
    local rowHeight = Style.RowHeight(key)
    local gap = rowHeight > 0 and NAME_GAP or 0

    health.shell:ClearAllPoints()
    health.shell:SetPoint("TOPLEFT", f.nameRow, "BOTTOMLEFT", 0, -gap)
    health.shell:SetPoint("TOPRIGHT", f.nameRow, "BOTTOMRIGHT", 0, -gap)
    power.shell:ClearAllPoints()
    power.shell:SetPoint("TOPLEFT", health.shell, "BOTTOMLEFT", 0, -BAR_GAP)
    power.shell:SetPoint("TOPRIGHT", health.shell, "BOTTOMRIGHT", 0, -BAR_GAP)

    local Styles = FS.FrameStyles
    local healthHeight = (Styles and Styles.HealthHeight(f)) or Style.Number(key, "hpH")
    local powerHeight = Styles and Styles.PowerHeight(f)
    if powerHeight == nil then powerHeight = Style.Number(key, "mpH") end
    if health.fsPillHeight ~= healthHeight then
        health:SetPillHeight(healthHeight)
        local glow = health.healOverlay and health.healOverlay.glow
        if glow then glow:SetHeight(math.max(2, healthHeight - 2)) end
    end
    if powerHeight > 0 and power.fsPillHeight ~= powerHeight then power:SetPillHeight(powerHeight) end

    Style.ApplyLook(key, health, "hpStyle")
    Style.ApplyLook(key, power, "mpStyle")
    Style.SeatBarText(health.text, health, Style.Number(key, "hpTs"), Style.Get(key, "hpTa"), Style.Number(key, "hpTx"))
    Style.SeatBarText(power.text, power, Style.Number(key, "mpTs"), Style.Get(key, "mpTa"), Style.Number(key, "mpTx"))
end

-- Everything a setting can change on a built frame. The visual child is plain, so all of it but the secure button's own
-- size runs in combat too.
local function ApplyStyle(f)
    local key = f.styleKey
    if not key then return end
    if FS.FrameStyles then f.mirrored = FS.FrameStyles.Mirrored(f) end
    f.visual:SetAlpha(Style.Number(key, "alpha") / 100)
    if FS.FrameOptions then FS.FrameOptions.ApplyFade(f) end
    -- the frame's own Background opacity, times the Unit frames part of the global setting (Core/Backgrounds.lua)
    if FS.Theme.BgSet then
        FS.Theme.BgSet("unit", f.fillHost, Style.Number(key, "bgAlpha") / 100)
    else
        f.fillHost:SetAlpha(Style.Number(key, "bgAlpha") / 100)
    end
    f.glowHost:SetAlpha(0.38 * Style.Number(key, "glowAmt") / 100)
    f.glowHost:SetShown(Style.Get(key, "glow") == true)
    SeatDataRow(f)
    if FS.FrameExtras then FS.FrameExtras.Seat(f) end
    SeatBars(f)
    if FS.FrameStyles then FS.FrameStyles.Seat(f) end
    if FS.FrameParts then FS.FrameParts.Seat(f) end
    SeatPanelWidth(f)
    SetPanelHeight(f, f.powerShown ~= false)
    if FS.FrameExtras and f.unit and UnitExists(f.unit) then FS.FrameExtras.Update(f) end
end

-------------------------------------------------------------------------------
-- Frame assembly
-------------------------------------------------------------------------------

-- With no unit token the frame is a PREVIEW: the same drawing on a plain frame inside `previewParent` (the config window's
-- Style tab), so the picture is built by this code and not copied from it.
local function BuildUnitFrame(unitToken, frameName, mirrored, styleKey, previewParent)
    -- Secure click surface. Attributes set explicitly rather than relying on
    -- SecureUnitButton_OnLoad, whose internal attribute names differ by
    -- client version. Must run out of combat (enforced by the caller).
    local f
    if previewParent then
        f = CreateFrame("Frame", nil, previewParent)
        f:SetSize(PANEL_WIDTH, PANEL_HEIGHT)
        f.preview = true
    else
        f = CreateFrame("Button", frameName, UIParent, "SecureUnitButtonTemplate")
        f:SetSize(PANEL_WIDTH, PANEL_HEIGHT)
        f:RegisterForClicks("AnyUp")
        f:SetAttribute("unit", unitToken)
        f:SetAttribute("*type1", "target")
        f:SetAttribute("*type2", "togglemenu")
    end

    f.unit = unitToken
    f.isPlayer = (unitToken == "player") or (previewParent ~= nil and styleKey == "player")
    f.styleKey = styleKey

    -- Everything drawable lives on this non-secure child so it keeps updating
    -- in combat; only the click/target attributes above are protected. Its
    -- top and width track the secure button, but its HEIGHT is driven
    -- directly (see SetPanelHeight) rather than SetAllPoints(f): the secure
    -- button's resize is combat-deferred, and pinning the visuals to it would
    -- leave the border/glow at the old height (with an empty gap) until combat
    -- ended. A non-secure frame can resize in combat, so the chrome tracks it
    -- and always matches the visible frame height.
    local visual = CreateFrame("Frame", nil, f)
    visual:SetPoint("TOPLEFT", f, "TOPLEFT")
    visual:SetPoint("TOPRIGHT", f, "TOPRIGHT")
    visual:SetHeight(PANEL_HEIGHT)
    f.visual = visual

    -- Whole-panel outward glow, tinted border-purple, following the border
    -- only (CSS box-shadow style) via AddOuterGlow -- unlike the old
    -- AddSoftGlow approach, the four strips sit entirely OUTSIDE the panel,
    -- so there is no interior fill for the bg below to hide; called before
    -- the bg purely for creation-order consistency with the rest of this
    -- function.
    -- The glow, the fill and the border each sit on their own child frame (created first, so every piece of the data row and
    -- the bars draws above them, as it did above the regions of `visual`): a frame's alpha is the Glow strength and the
    -- Background opacity settings, and Border glow off hides the glow frame. Built at alpha 1, the frame alpha is the
    -- value the pieces drew at before (0.38 and the fill's own 0.8), so the default frame is unchanged.
    -- The iron themes (Viking, Runestone) draw the crisp plate of the chat window instead: no glow strips, one nine sliced fill and
    -- one nine sliced stroke in the iron line colour at the plate's own stair, the frame line and its corner pieces over them
    -- (Core/ThemeMaterials.lua). The three hosts stay, so every setting that shows, hides or dims them acts as before.
    local mats = FS.ThemeMaterials
    local iron = mats and mats.IsIron and mats.IsIron() or false
    local glowHost = CreateFrame("Frame", nil, visual)
    glowHost:SetAllPoints(visual)
    if not iron then AddOuterGlow(glowHost, COLOR_BORDER[1], COLOR_BORDER[2], COLOR_BORDER[3], 8, 1, PANEL_RADIUS) end
    f.glowHost = glowHost

    -- Cut-rect fill (flat rects + two corner triangles; discs under "round"). Not a
    -- MaskTexture: masking is unavailable on this client (confirmed in-game).
    local fillHost = CreateFrame("Frame", nil, visual)
    fillHost:SetAllPoints(visual)
    if iron then
        mats.IronFill(fillHost, { COLOR_BG[1], COLOR_BG[2], COLOR_BG[3], 1 })
    else
        AddRoundedFill(fillHost, { COLOR_BG[1], COLOR_BG[2], COLOR_BG[3], 1 }, PANEL_RADIUS)
    end
    f.fillHost = fillHost
    local borderHost = CreateFrame("Frame", nil, visual)
    borderHost:SetAllPoints(visual)
    if iron then
        mats.IronStroke(borderHost, COLOR_BORDER)
    else
        AddGradientBorder(borderHost, COLOR_BORDER, BORDER_THICK)
    end
    f.borderHost = borderHost
    -- the picked theme's materials over the plate (nothing for Synthwave). On an iron plate they sit on the border host, a frame
    -- above the fill: a child frame draws over its parent's own textures, so the frame line drawn on `visual` lay under the fill.
    if FS.ThemeMaterials then FS.ThemeMaterials.Plate(iron and borderHost or visual, "unit", "unit") end

    -- Name row.
    local nameRow = CreateFrame("Frame", nil, visual)
    local padX = Style.PadX(visual)
    nameRow:SetPoint("TOPLEFT", visual, "TOPLEFT", padX, -PAD_Y)
    nameRow:SetPoint("TOPRIGHT", visual, "TOPRIGHT", -padX, -PAD_Y)
    nameRow:SetHeight(NAME_ROW_HEIGHT)

    local icon, glow = CreateClassIcon(nameRow, NAME_ROW_HEIGHT - 2)
    local badge = CreateLevelBadge(nameRow)
    local name = nameRow:CreateFontString(nil, "OVERLAY")
    ApplyOrbitron(name, 15)
    -- A space-separated name (this server allows them, e.g. "Doc Brown")
    -- otherwise wraps at the space; the second line then renders under
    -- nameRow, hidden behind the health bar drawn after it. No word wrap on
    -- a single-line name row.
    name:SetWordWrap(false)
    if name.SetNonSpaceWrap then name:SetNonSpaceWrap(false) end
    if name.SetMaxLines then name:SetMaxLines(1) end
    name:SetJustifyV("MIDDLE")

    -- Raid-target-marker star, inline between the class icon and the name
    -- (locked mockup layout). Built/hidden here unconditionally on every
    -- BuildUnitFrame call, same as the rest of this file's per-frame visuals;
    -- UpdateRaidMarker (below) handles feature-detection and show/hide.
    local raidMarker = nameRow:CreateTexture(nil, "OVERLAY")
    raidMarker:SetSize(RAID_MARKER_SIZE, RAID_MARKER_SIZE)
    raidMarker:SetTexture("Interface\\TargetingFrame\\UI-RaidTargetingIcons")
    raidMarker:Hide()
    f.raidMarker = raidMarker

    -- Where the pieces sit (mirrored for target, focus and boss) is SeatDataRow, called once the frame is assembled and
    -- again whenever a data row setting changes.
    f.mirrored = mirrored
    f.baseMirrored = mirrored
    f.nameRow, f.badgeAnchor = nameRow, nil
    f.classIconTex, f.markerTex = icon, raidMarker

    f.classIcon, f.classGlow = icon, glow
    f.levelBadge, f.levelText = badge, badge.text
    f.name = name

    -- Resting indicator (player only), anchored at the class icon's own
    -- top-left corner so it sits inside/at the icon's bounds rather than
    -- overflowing toward the panel corner.
    if f.isPlayer then
        local resting = nameRow:CreateTexture(nil, "OVERLAY", nil, 2)
        resting:SetSize(14, 14)
        resting:SetTexture("Interface\\CharacterFrame\\UI-StateIcon")
        resting:SetTexCoord(0, 0.5, 0, 0.5) -- "Zzz" resting quadrant of the state-icon sheet
        resting:SetPoint("CENTER", icon, "TOPLEFT", 2, -2)
        resting:Hide()
        f.restingIcon = resting
    end

    -- Health bar (both bars fill left-to-right regardless of name-row mirroring).
    local health = CreateStatBar(visual, HEALTH_HEIGHT, COLOR_HEALTH, 11)
    -- Chained overlay bars: heal rides the health fill's own edge, absorb
    -- rides heal's edge, so they stack left-to-right with zero arithmetic on
    -- the secret cur/max/incoming/absorb values -- see CreateOverlayBar above
    -- and UpdateHealOverlay/UpdateAbsorbOverlay below.
    health.healOverlay = CreateOverlayBar(health, COLOR_HEAL_OVERLAY, health:GetStatusBarTexture())

    -- Slight glow on the heal segment's trailing edge (mockup:
    -- `box-shadow:0 0 5px -1px var(--green)`, a small soft rim, not a big
    -- blur). Anchored to the overlay's own fill texture's RIGHT edge -- a
    -- LIVE anchor the engine repositions from the (secret) incoming-heal
    -- value, same technique CreateCaret/CreateOverlayBar's own anchoring
    -- already uses -- so this needs no arithmetic on incoming/max either.
    -- Static (no animation): this is a fill, not a caret.
    local healGlow = health.healOverlay:CreateTexture(nil, "OVERLAY")
    healGlow:SetTexture(FLAT_TEXTURE)
    healGlow:SetBlendMode("ADD")
    -- the iron plates draw no bloom on the heal tip (the overlay bar itself stays): Core/ThemeMaterials.lua MuteIronGlow
    if FS.ThemeMaterials and FS.ThemeMaterials.MuteIronGlow then FS.ThemeMaterials.MuteIronGlow(healGlow) end
    healGlow:SetSize(6, health:GetHeight())
    healGlow:ClearAllPoints()
    healGlow:SetPoint("CENTER", health.healOverlay:GetStatusBarTexture(), "RIGHT", 0, 0)
    healGlow:SetVertexColor(COLOR_HEAL[1], COLOR_HEAL[2], COLOR_HEAL[3], GlowA(0.6))
    -- Minimalist draws the incoming heal as the flat overlay fill alone: no lit edge at its tip
    if FS.Theme.MuteMinimal then FS.Theme.MuteMinimal(healGlow) end
    health.healOverlay.glow = healGlow

    if HAS_TOTAL_ABSORBS then
        health.absorbOverlay = CreateOverlayBar(health, COLOR_ABSORB_OVERLAY, health.healOverlay:GetStatusBarTexture())

        -- Hatched diagonal stripes instead of a flat tint (the player's mockup
        -- review: "HATCHED DIAGONAL STRIPES (light gray/white stripes on
        -- transparent, roughly 45 degrees, about 3-4px period)"). Overrides
        -- CreateOverlayBar's own FLAT_TEXTURE fill with the smallest
        -- possible change -- calling SetTexture/SetHorizTile/SetVertTile on
        -- the already-built StatusBar's fill texture -- rather than touching
        -- CreateOverlayBar itself, since the heal overlay above deliberately
        -- stays on the flat texture. This changes only the FILL TEXTURE the
        -- StatusBar paints with; the overlay's width/position still comes
        -- entirely from CreateOverlayBar's live frame-relative anchors plus
        -- UpdateAbsorbOverlay's SetMinMaxValues/SetValue on the raw secret
        -- max/absorb values (see CreateOverlayBar's comment above) -- no
        -- arithmetic on max/absorb/cur was added here.
        --
        -- Tiling idiom matches Theme.lua's scanline overlay
        -- (SetTexture(path, "REPEAT", "REPEAT") + SetHorizTile/SetVertTile).
        -- UNVERIFIED in-game whether a StatusBar's fill texture tiles the
        -- same way a plain Texture region does -- no in-game visual check
        -- possible from this authoring pass.
        local absorbTex = health.absorbOverlay:GetStatusBarTexture()
        absorbTex:SetTexture(HATCH_TEXTURE, "REPEAT", "REPEAT")
        absorbTex:SetHorizTile(true)
        absorbTex:SetVertTile(true)
    elseif not warnedNoTotalAbsorbs then
        warnedNoTotalAbsorbs = true
        FS.LogDegradeOnce("unitframes_noabsorbapi",
            "|cffff4488Forever STUwave|r: UnitGetTotalAbsorbs unavailable, absorb overlay disabled")
    end
    health.caret = CreateCaret(health, COLOR_CARET_HEALTH)
    f.health = health

    -- Power bar.
    local power = CreateStatBar(visual, POWER_HEIGHT, FS.Theme.COLOR_MANA or COLOR_POWER, 11)
    power.caret = CreateCaret(power, COLOR_CARET_POWER)
    f.power = power

    if FS.FrameExtras then FS.FrameExtras.Build(f) end
    ApplyStyle(f)
    return f
end

-------------------------------------------------------------------------------
-- Update logic
-------------------------------------------------------------------------------

-- Drives the incoming-heal overlay entirely through whitelisted engine
-- setters. Do NOT reintroduce an IsSecret(...) -> hide guard here: `max` and
-- `incoming` are secret for every unit but "player", so that guard is what
-- structurally blanked this overlay on exactly target/focus before. Instead
-- hand both straight to SetMinMaxValues/SetValue, which accept secret args,
-- and let CreateOverlayBar's anchor do the positioning -- see its comment.
local function UpdateHealOverlay(frame, max)
    local overlay = frame.health.healOverlay
    if not HAS_INCOMING_HEALS then return end

    local ok, incoming = pcall(UnitGetIncomingHeals, frame.unit)
    -- `not incoming` is a legal truth-test of a non-boolean secret (nil ->
    -- false, any number including a secret 0 -> true); it is NOT a `<= 0`
    -- comparison, which would throw on a secret. A failed pcall or a nil
    -- read both just mean "nothing incoming" -> plain 0.
    if not ok or not incoming then incoming = 0 end

    overlay:SetMinMaxValues(0, max)
    overlay:SetValue(incoming)

    -- Trailing-edge glow: only meaningful while a heal is actually inbound.
    -- At incoming == 0 (the common no-heal-in-flight state) the overlay's
    -- fill has zero width, so the glow -- anchored to that fill's own RIGHT
    -- edge -- sits right at the health bar's own leading edge as a
    -- permanent smudge if left unconditionally shown. `incoming` is secret
    -- for every unit but "player" (see the comment above this function), so
    -- IsSecret is checked FIRST, short-circuiting before the `> 0` compare
    -- -- identical order/idiom to this file's own max-clamp above (`not
    -- IsSecret(max) and max <= 0`). When incoming IS secret, `and` never
    -- evaluates the comparison, so nothing illegal is attempted; the glow
    -- just defaults to hidden on those units rather than risk resurrecting
    -- the always-on smudge this finding is fixing.
    overlay.glow:SetShown(not IsSecret(incoming) and incoming > 0)
end

-- Same shape as UpdateHealOverlay, for the absorb-shield overlay. `overlay`
-- is nil (and this is a no-op) whenever HAS_TOTAL_ABSORBS was false at frame
-- construction, so this function needs no feature-detect of its own.
local function UpdateAbsorbOverlay(frame, max)
    local overlay = frame.health.absorbOverlay
    if not overlay then return end

    local ok, absorb = pcall(UnitGetTotalAbsorbs, frame.unit)
    if not ok or not absorb then absorb = 0 end

    overlay:SetMinMaxValues(0, max)
    overlay:SetValue(absorb)
end

-- Secret-safe dead/ghost/offline predicates consumed by UpdateHealthBar
-- below. Each wraps its raw engine call in an FS.IsSecret check BEFORE any
-- truth-test -- boolean-testing a secret throws -- and treats a secret
-- return as "not dead/ghost/offline" (falls through to a normal live
-- display) rather than assuming the out-of-combat audit holds in combat too.
local function IsUnitOffline(unit)
    if not HAS_UNIT_IS_CONNECTED then return false end
    local connected = UnitIsConnected(unit)
    if IsSecret(connected) then return false end
    return not connected
end

local function IsUnitDeadOrGhost(unit)
    if not HAS_UNIT_IS_DEAD_OR_GHOST then return false end
    local deadOrGhost = UnitIsDeadOrGhost(unit)
    if IsSecret(deadOrGhost) then return false end
    return deadOrGhost
end

local function IsUnitGhost(unit)
    if not HAS_UNIT_IS_GHOST then return false end
    local ghost = UnitIsGhost(unit)
    if IsSecret(ghost) then return false end
    return ghost
end

local function UpdateHealthBar(frame)
    local unit = frame.unit
    local bar = frame.health

    -- Dead/ghost/offline: replace the numeric reading entirely instead of
    -- letting a corpse's low-but-nonzero health read as "critically low" or
    -- an offline unit's stale cached health read as current. Mirrors
    -- PartyFrames.lua's UpdateRowHealth. Falls out for every frame this
    -- function serves (player/target/focus/pet/boss1-5) for free, since they
    -- all share this one UpdateHealthBar rather than PartyFrames' per-row copy.
    local offline = IsUnitOffline(unit)
    local deadOrGhost = not offline and IsUnitDeadOrGhost(unit)

    if offline or deadOrGhost then
        bar:SetMinMaxValues(0, 1)
        bar:SetValue(0)
        -- cornerMask hosts the track-colored erase quads that round the fill's
        -- corners, which have nothing to round on an emptied bar. Hide it here
        -- and restore it on the next live update below.
        if bar.cornerMask then bar.cornerMask:Hide() end
        SetBarDesaturated(bar, true)
        bar:SetStatusBarColor(STATE_BAR_COLOR[1], STATE_BAR_COLOR[2], STATE_BAR_COLOR[3], STATE_BAR_COLOR[4])
        bar.text:SetTextColor(1, 1, 1, 1)
        if offline then
            bar.text:SetText(STATE_OFFLINE_TEXT)
        elseif IsUnitGhost(unit) then
            bar.text:SetText(STATE_GHOST_TEXT)
        else
            bar.text:SetText(STATE_DEAD_TEXT)
        end
        bar.text:Show()
        frame.name:SetAlpha(STATE_ROW_ALPHA)
        bar.shell:SetAlpha(STATE_ROW_ALPHA)
        frame.power.shell:SetAlpha(STATE_ROW_ALPHA)
        frame.classIcon:SetAlpha(STATE_ROW_ALPHA)
        frame.classGlow:SetAlpha(STATE_ROW_ALPHA)
        frame.levelBadge:SetAlpha(STATE_ROW_ALPHA)
        -- Hide the caret directly instead of routing through
        -- FS.FrameHelpers.UpdateCaretFull: that helper only hides the caret
        -- at a FULL bar (its step curve reads 100% health as "hide"), so on
        -- a bar forced to 0 here it would stay visible and pulse over the
        -- state text. host:SetShown(false) is the same mechanism
        -- UpdateCaretFull uses internally, just driven directly.
        -- caretStateHidden marks that THIS branch is what hid it, so the live
        -- path below re-shows it only on the transition back out of this
        -- state (see that comment for why an unconditional re-show is wrong).
        if bar.caret and bar.caret.host then bar.caret.host:SetShown(false) end
        bar.caretStateHidden = true
        return
    end

    -- Clear any state treatment left over from a prior dead/offline pass
    -- before showing a live reading (mirrors PartyFrames.lua). Unlike
    -- PartyFrames' health bar (which is class-colored every UpdateAll pass by
    -- a separate function, so a stale STATE_BAR_COLOR gets overwritten for
    -- free), this file's health bar color is fixed at construction and never
    -- reassigned elsewhere, so it has to be explicitly restored here.
    SetBarDesaturated(bar, false)
    -- (not on an iron plate: its pill wears the flat chrome and the erase quads read as black corners, live 2026-11-29)
    local ironPill = FS.FrameHelpers and FS.FrameHelpers.IronPill and FS.FrameHelpers.IronPill(bar)
    if bar.cornerMask and not ironPill and (bar.fsLook == nil or bar.fsLook == "cut") then bar.cornerMask:Show() end
    bar:SetStatusBarColor(COLOR_HEALTH[1], COLOR_HEALTH[2], COLOR_HEALTH[3], COLOR_HEALTH[4] or 1)
    if FS.FrameOptions then FS.FrameOptions.OnHealth(frame) end
    frame.name:SetAlpha(1)
    bar.shell:SetAlpha(1)
    frame.power.shell:SetAlpha(1)
    frame.classIcon:SetAlpha(1)
    frame.classGlow:SetAlpha(1)
    frame.levelBadge:SetAlpha(1)

    local cur = UnitHealth(unit) or 0
    local max = UnitHealthMax(unit) or 0
    -- Secret max (any unit but "player") cannot be compared; the engine
    -- handles the degenerate case itself, so only clamp when we may look.
    if not IsSecret(max) and max <= 0 then max = 1 end

    bar:SetMinMaxValues(0, max)
    bar:SetValue(cur)
    Style.WriteBarText(bar.text, FS.FrameStyles and FS.FrameStyles.Fmt(frame, "hpFmt") or Style.Get(frame.styleKey, "hpFmt"), unit, "health", cur, max)
    UpdateHealOverlay(frame, max)
    UpdateAbsorbOverlay(frame, max)
    if FS.FrameStyles then FS.FrameStyles.OnHealth(frame, cur, max) end
    if FS.FrameOptions and Style.Get(frame.styleKey, "fade") == "full" then FS.FrameOptions.ApplyFade(frame) end
    -- FS.FrameHelpers.UpdateCaretFull's normal (curve) path only calls
    -- host:SetAlpha, never host:SetShown(true) -- so a caret hidden directly
    -- by the dead/offline branch above needs an explicit re-show, or it stays
    -- invisible forever after a resurrection/reconnect. Gated on
    -- bar.caretStateHidden (set only by that branch) rather than run
    -- unconditionally every UpdateAll pass: UpdateCaretFull's OWN fallback
    -- path (curve API absent/broken) legitimately calls host:SetShown(false)
    -- at a full bar every tick, and an unconditional SetShown(true) right
    -- before that call would fight it -- shown, then immediately hidden
    -- again, every single tick the bar sits at 100%, replaying the pulse
    -- animation each time for nothing. Re-showing only on the
    -- state-to-live TRANSITION avoids that churn.
    if bar.caretStateHidden then
        bar.caretStateHidden = nil
        if bar.caret and bar.caret.host then bar.caret.host:SetShown(true) end
    end
    FS.FrameHelpers.UpdateCaretFull(bar.caret, unit, "health")
end

-- Drives BOTH the visible panel and the secure click region to the height
-- that matches the power-bar visibility. The non-secure `visual` (which every
-- chrome region -- bg, border rails, outer glow, grid -- anchors to) is
-- resized immediately, even in combat, so the border and halo always match
-- the frame. Resizing the secure button itself isn't on the KB's enumerated
-- blocked-in-combat list, but out of caution that half defers to
-- PLAYER_REGEN_ENABLED if combat is active rather than risk it; a slightly
-- tall click region until combat ends is harmless.
SetPanelHeight = function(frame, showPower)
    frame.powerShown = showPower
    local targetHeight = PanelHeight(frame, showPower)

    if frame.visual:GetHeight() ~= targetHeight then
        frame.visual:SetHeight(targetHeight)
    end

    if frame:GetHeight() == targetHeight then
        pendingSecure["h" .. tostring(frame)] = nil
        return
    end

    -- The secure button waits out combat; the height is read again when it runs, so the latest settings win.
    RunOutOfCombat(frame, "h", function()
        frame:SetHeight(PanelHeight(frame, frame.powerShown ~= false))
    end)
end

local function UpdatePowerVisibility(frame)
    local unit = frame.unit
    local max = UnitPowerMax(unit) or 0
    -- Secret max cannot be compared. UnitIsPlayer alone hid mana-bearing NPCs
    -- such as the reported Darkeye Bonecaster. UnitPowerType is comparable on
    -- this client; UnitHasPowerType supplies an additional power-presence
    -- signal. Whether it filters every manaless default-Mana NPC still needs
    -- a live check on this client.
    local show
    if IsSecret(max) then
        show = PlainIsPlayer(unit) or false
        if not show then
            local powerType = UnitPowerType(unit)
            if not IsSecret(powerType) and powerType == POWER_TYPE_MANA then
                if HAS_UNIT_HAS_POWER_TYPE then
                    local hasMana = unitHasPowerType(unit, POWER_TYPE_MANA)
                    show = not IsSecret(hasMana) and hasMana
                else
                    show = true
                end
            end
        end
    else
        show = max > 0
    end
    -- Toggle the pill shell, not just the inner fill bar: the shell carries
    -- the cut track/border/glow chrome, so hiding only the fill would
    -- leave an empty bar outline floating in the collapsed panel space.
    -- A power bar height of 0 is "off": the bar hides and the frame shrinks, whatever the unit has.
    local styledPower = FS.FrameStyles and FS.FrameStyles.PowerHeight(frame)
    if styledPower == nil then styledPower = Style.Number(frame.styleKey, "mpH") end
    show = show and styledPower > 0
    if frame.power.shell:IsShown() ~= show then
        frame.power.shell:SetShown(show)
    end
    SetPanelHeight(frame, show)
    if FS.FrameStyles then FS.FrameStyles.PowerShown(frame) end
end

local function UpdatePowerBar(frame)
    UpdatePowerVisibility(frame)
    if not frame.power.shell:IsShown() then return end

    local unit = frame.unit
    local bar = frame.power
    local cur = UnitPower(unit) or 0
    local max = UnitPowerMax(unit) or 0
    -- Secret max (any unit but "player") cannot be compared; the engine
    -- handles the degenerate case itself, so only clamp when we may look.
    if not IsSecret(max) and max <= 0 then max = 1 end

    bar:SetMinMaxValues(0, max)
    bar:SetValue(cur)
    Style.WriteBarText(bar.text, FS.FrameStyles and FS.FrameStyles.Fmt(frame, "mpFmt") or Style.Get(frame.styleKey, "mpFmt"), unit, "power", cur, max)
    if FS.FrameStyles then FS.FrameStyles.OnPower(frame) end

    -- Dead/offline: mirrors UpdateHealthBar's own caret handling above. A
    -- static caret sitting at the bar's 0% edge (e.g. a warrior's rage,
    -- which genuinely resets to 0 on death) still reads as a live readout
    -- over a row UpdateHealthBar has already dimmed and stamped
    -- Dead/Ghost/Offline.
    -- FS.FrameHelpers.UpdateCaretFull only auto-hides at a FULL bar, so it
    -- can't cover this end either -- hidden/shown directly instead, same as
    -- the health caret, and the re-show below is gated on bar.caretStateHidden
    -- (set only here) for the same reason UpdateHealthBar's is: an
    -- unconditional re-show every tick would fight UpdateCaretFull's own
    -- fallback-path full-bar hide.
    local offline = IsUnitOffline(unit)
    local deadOrGhost = not offline and IsUnitDeadOrGhost(unit)
    if offline or deadOrGhost then
        if bar.caret and bar.caret.host then bar.caret.host:SetShown(false) end
        bar.caretStateHidden = true
        return
    end
    if bar.caretStateHidden then
        bar.caretStateHidden = nil
        if bar.caret and bar.caret.host then bar.caret.host:SetShown(true) end
    end
    FS.FrameHelpers.UpdateCaretFull(bar.caret, unit, "power")
end

-- Full name (first + surname) resolver. Measured in-game on this Forever
-- server: UnitName(unit) returns first name only (e.g. "Doc"), while
-- GetUnitName(unit, true) returns "First Surname" (e.g. "Doc Brown") --
-- Forever delivers the surname the way a realm suffix normally comes
-- through, and this is the call that yields it. Feature-detected since
-- GetUnitName's boolean-realm-suffix argument form is not guaranteed on
-- every client; falls back to UnitName(unit) and never returns nil.
local function GetFullUnitName(unit)
    local full
    if HAS_GET_UNIT_NAME then
        full = GetUnitName(unit, true)
        -- A secret result is returned untouched: only SetText may consume it.
        if IsSecret(full) then return full end
        -- Strip a stray trailing separator/space GetUnitName can leave
        -- when there is no realm/surname to append.
        if type(full) == "string" then
            full = full:gsub("[%s%-]+$", "")
        end
    end
    if not full or full == "" then
        full = UnitName(unit)
        if IsSecret(full) then return full end
        full = full or ""
    end
    return full
end
FS.GetFullUnitName = GetFullUnitName

local function UpdatePlayerName(frame)
    local name = GetFullUnitName("player")
    if IsSecret(name) then
        frame.name:SetText(name)
        return
    end
    -- Tint only the surname (last space-separated word) cyan; the rest keeps
    -- the FontString's own white color.
    local prefix, surname = name:match("^(.-)%s+(%S+)$")
    if prefix and surname and prefix ~= "" then
        frame.name:SetText(prefix .. " " .. Colorize(surname, COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3]))
    else
        frame.name:SetText(name)
    end
end

local function GetReactionColor(unit)
    if not UnitReaction then return COLOR_TEXT_WHITE end
    local reaction = UnitReaction("player", unit)
    if IsSecret(reaction) or type(reaction) ~= "number" then return COLOR_TEXT_WHITE end
    if reaction >= 5 then
        return COLOR_REACTION_FRIEND
    elseif reaction == 4 then
        return COLOR_REACTION_NEUTRAL
    else
        return COLOR_REACTION_HOSTILE
    end
end

-- Runs one update step under pcall so a single failing step (e.g. an API that
-- differs on this client) cannot abort the rest of the frame, and prints which
-- step failed plus the error so the cause is visible in-game. Shared plumbing
-- lives in FrameHelpers.lua (FS.FrameHelpers.NewStepRunner); this file keeps
-- its own message wording. Declared here (ahead of UpdateAll's own use)
-- because UpdateWatchedUnitName's retry below also needs it in scope.
local TryStep = FS.FrameHelpers.NewStepRunner(function(label)
    return "|cffff4488Forever STUwave|r step '" .. label .. "'"
end)

-- Resolves a watched unit's name color: class color for players, else reaction color.
local function ResolveWatchedNameColor(unit)
    if PlainIsPlayer(unit) then
        local classFile = PlainClassFile(unit)
        local classColor = HAS_RAID_CLASS_COLORS and classFile and RAID_CLASS_COLORS[classFile]
        if classColor then
            return { classColor.r, classColor.g, classColor.b }
        end
        local _, hidden = UnitClass(unit)
        if IsSecret(hidden) then
            local r, g, b = FS.FrameHelpers.SecretClassRGB(hidden)
            if r then return { r, g, b }, true end
        end
    end
    return GetReactionColor(unit)
end

local function UpdateWatchedUnitName(frame, retryCount)
    local unit = frame.unit
    local name = GetFullUnitName(unit)

    -- A secret name cannot be colorized by string escape, so it takes the
    -- same color through SetTextColor and skips the empty-name retry. The
    -- text is set first so a secret class/reaction read cannot leave a stale name.
    if IsSecret(name) then
        frame.name:SetText(name)
        pcall(function()
            local color = ResolveWatchedNameColor(unit)
            frame.name:SetTextColor(color[1], color[2], color[3])
            frame.nameTinted = true
        end)
        return
    end

    if not name or name == "" then
        if HAS_C_TIMER then
            -- UnitGUID is plain (not secret) on this client, so it's safe to
            -- compare directly -- used as the retry's identity key rather
            -- than the frame, since frame.unit is a fixed TOKEN ("target")
            -- that silently starts meaning a different player on re-target.
            local guid = UnitGUID(unit)
            local samePending = frame.namePendingRetry and frame.namePendingGUID == guid
            if not samePending then
                retryCount = retryCount or 0
                if retryCount < NAME_RETRY_MAX_ATTEMPTS then
                    frame.namePendingRetry = true
                    frame.namePendingGUID = guid
                    C_Timer.After(NAME_RETRY_DELAY, function()
                        -- Release our own pending slot first, but only if a
                        -- newer schedule hasn't already claimed it (re-target
                        -- overwrites namePendingGUID); this runs even when
                        -- the unit is now gone, so a cleared target doesn't
                        -- leave the slot stuck pending forever.
                        if frame.namePendingGUID == guid then
                            frame.namePendingRetry = false
                            frame.namePendingGUID = nil
                        end
                        if UnitGUID(frame.unit) ~= guid then return end
                        if UnitExists(frame.unit) then
                            TryStep(frame, "name-retry", function(f)
                                UpdateWatchedUnitName(f, retryCount + 1)
                            end)
                        end
                    end)
                end
            end
        end
        name = ""
    end

    local color, secretColor = ResolveWatchedNameColor(unit)
    if secretColor then   -- no escape string can be built from a secret colour
        frame.name:SetText(name)
        frame.name:SetTextColor(color[1], color[2], color[3])
        frame.nameTinted = true
        return
    end
    if frame.nameTinted then
        frame.nameTinted = nil
        frame.name:SetTextColor(1, 1, 1)
    end
    frame.name:SetText(Colorize(name, color[1], color[2], color[3]))
end

local function UpdateLevel(frame)
    local lvl = UnitLevel(frame.unit)
    local text = (lvl and lvl > 0) and tostring(lvl) or "??"
    frame.levelText:SetText(text)
    -- Symmetric padding around the text so the chip always fits its content
    -- instead of clipping/off-centering at wider values (e.g. "66").
    local width = frame.levelText:GetStringWidth() + LEVEL_BADGE_PAD
    frame.levelBadge:SetWidth(math.max(LEVEL_BADGE_MIN_WIDTH, width))
end

local function UpdateResting(frame)
    local icon = frame.restingIcon
    if not icon then return end
    local resting = (IsResting and IsResting()) or false
    if not Style.Get(frame.styleKey, "resting") then resting = false end
    icon:SetShown(resting)
end

local function UpdateClassIcon(frame)
    local unit = frame.unit
    -- Player: always its own class. Target/focus: only for player units,
    -- hidden for creatures.
    -- A secret class (a battleground) has no cut to pick, so the engine draws its atlas; where it cannot, the badge hides
    -- rather than showing the whole sheet.
    local isPlayer = UnitIsPlayer(unit)
    local show = frame.isPlayer or IsSecret(isPlayer) or isPlayer
    if not Style.Get(frame.styleKey, "classIcon") then show = false end
    if show and not IsSecret(isPlayer) then
        local _, hidden = UnitClass(unit)
        if IsSecret(hidden) and FS.FrameHelpers.SetSecretClassIcon(frame.classIcon, hidden) then
            local r, g, b = FS.FrameHelpers.SecretClassRGB(hidden)
            if r then
                frame.classGlow:SetVertexColor(r, g, b, GlowA(0.45))
            else
                frame.classGlow:SetVertexColor(COLOR_BORDER[1], COLOR_BORDER[2], COLOR_BORDER[3], GlowA(0.45))
            end
            frame.classIcon:Show()
            frame.classGlow:Show()
            return
        end
    end
    local classFile = show and PlainClassFile(unit)
    local coords = HAS_CLASS_ICON_TCOORDS and classFile and CLASS_ICON_TCOORDS[classFile]
    if not coords then
        frame.classIcon:Hide()
        frame.classGlow:Hide()
        return
    end
    if frame.classIcon.fsClassAtlas == true then FS.FrameHelpers.RestoreClassSheet(frame.classIcon, CLASS_ICON_ATLAS) end
    frame.classIcon:SetTexCoord(unpack(coords))

    local classColor = HAS_RAID_CLASS_COLORS and classFile and RAID_CLASS_COLORS[classFile]
    if classColor then
        frame.classGlow:SetVertexColor(classColor.r, classColor.g, classColor.b, GlowA(0.45))
    else
        frame.classGlow:SetVertexColor(COLOR_BORDER[1], COLOR_BORDER[2], COLOR_BORDER[3], GlowA(0.45))
    end

    frame.classIcon:Show()
    frame.classGlow:Show()
end

-- GetRaidTargetIndex returns a plain number historically, but FS.IsSecret is
-- checked first anyway (same ordering as this file's other secret-guarded
-- reads) since a truth-test on a secret is illegal even where the value is
-- expected to be plain. Either API missing degrades to a hidden marker, not
-- a texcoord guess. Ported from Nameplates.lua's UpdateRaidMarker.
local function UpdateRaidMarker(frame)
    local marker = frame.raidMarker
    if not marker then return end
    if not Style.Get(frame.styleKey, "raidMark") then
        marker:Hide()
        return
    end

    if not HAS_GET_RAID_TARGET_INDEX or not HAS_RAID_TARGET_TEXTURE_SETTER then
        marker:Hide()
        return
    end

    local index = GetRaidTargetIndex(frame.unit)
    if IsSecret(index) or not index then
        marker:Hide()
        return
    end

    SetRaidTargetIconTexture(marker, index)
    marker:Show()
end

local function UpdateAll(frame)
    if not UnitExists(frame.unit) then return end
    TryStep(frame, "health", UpdateHealthBar)
    TryStep(frame, "power", UpdatePowerBar)
    TryStep(frame, "name", frame.isPlayer and UpdatePlayerName or UpdateWatchedUnitName)
    TryStep(frame, "level", UpdateLevel)
    TryStep(frame, "classIcon", UpdateClassIcon)
    TryStep(frame, "raidMarker", UpdateRaidMarker)
    TryStep(frame, "resting", UpdateResting)
    if FS.FrameExtras then TryStep(frame, "extras", FS.FrameExtras.Update) end
    if FS.FrameStyles then TryStep(frame, "style", FS.FrameStyles.Update) end
end

-------------------------------------------------------------------------------
-- Preview (the config window's Style tab draws the real frame)
-------------------------------------------------------------------------------

-- What a preview frame shows: a name (and the surname tint of the player), a reaction colour, a level and two readings.
local PREVIEW_SAMPLE = {
    player = { name = "Marty", surname = "McFly", color = COLOR_TEXT_WHITE, level = "22", hp = { 2481, 3000 }, mp = { 1620, 2200 } },
    target = { name = "Doc Brown", color = COLOR_REACTION_FRIEND, level = "22", hp = { 2481, 3000 }, mp = { 1620, 2200 } },
    focus = { name = "Hans Gruber", color = COLOR_REACTION_HOSTILE, level = "20", hp = { 1840, 2400 }, mp = { 900, 1500 } },
    boss = { name = "Skeletor", color = COLOR_REACTION_HOSTILE, level = "??", hp = { 61200, 72000 }, mp = { 5200, 8000 } },
}

local function PreviewFill(f)
    local key = f.styleKey
    local sample = PREVIEW_SAMPLE[key] or PREVIEW_SAMPLE.target
    local text = sample.name
    local c = sample.color
    if sample.surname then
        text = Colorize(sample.name .. " ", c[1], c[2], c[3])
            .. Colorize(sample.surname, COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3])
    else
        text = Colorize(text, c[1], c[2], c[3])
    end
    f.name:SetText(text)
    f.levelText:SetText(sample.level)
    f.levelBadge:SetWidth(math.max(LEVEL_BADGE_MIN_WIDTH, f.levelText:GetStringWidth() + LEVEL_BADGE_PAD))
    local icon = f.classIcon
    if HAS_CLASS_ICON_TCOORDS and CLASS_ICON_TCOORDS.SHAMAN then icon:SetTexCoord(unpack(CLASS_ICON_TCOORDS.SHAMAN)) end
    icon:SetShown(Style.Get(key, "classIcon") == true)
    f.classGlow:SetShown(Style.Get(key, "classIcon") == true)
    if HAS_RAID_TARGET_TEXTURE_SETTER and f.raidMarker then
        SetRaidTargetIconTexture(f.raidMarker, 8)
        f.raidMarker:SetShown(Style.Get(key, "raidMark") == true)
    end
    if f.restingIcon then f.restingIcon:SetShown(Style.Get(key, "resting") == true) end
    for _, part in ipairs({ { f.health, "hp", "hpFmt" }, { f.power, "mp", "mpFmt" } }) do
        local bar, reading = part[1], sample[part[2]]
        bar:SetMinMaxValues(0, reading[2])
        bar:SetValue(reading[1])
        local fmt = FS.FrameStyles and FS.FrameStyles.Fmt(f, part[3]) or Style.Get(key, part[3])
        bar.text:SetText(Style.TextFor(fmt, reading[1], reading[2]))
        bar.text:SetShown(fmt ~= "none")
    end
    if f.health.caret and f.health.caret.host then f.health.caret.host:Hide() end
    if f.power.caret and f.power.caret.host then f.power.caret.host:Hide() end
end

FS.UnitFrames = FS.UnitFrames or {}

-- A plain frame inside `parent` drawn as the unit frame `key` ("player", "target", "focus", "boss"). Call Restyle after a
-- setting changed. The frame is not secure, not registered for any event and never shows a unit.
function FS.UnitFrames.NewPreview(parent, key)
    local f = BuildUnitFrame(nil, nil, key ~= "player", key, parent)
    local base = ApplyStyle
    function f.Restyle()
        base(f)
        PreviewFill(f)
        if FS.FrameExtras then FS.FrameExtras.Preview(f) end
        if FS.FrameStyles then FS.FrameStyles.Preview(f) end
    end
    f.Restyle()
    return f
end

-------------------------------------------------------------------------------
-- Name refresh watcher (uncached-name repair)
-------------------------------------------------------------------------------

-- WireEvents (below) registers UNIT_NAME_UPDATE UNIT-FILTERED on each frame's
-- own token, which only fires when the server resolves that EXACT token; for
-- an uncached stranger just targeted, resolution often arrives under a
-- DIFFERENT token (e.g. a nameplate unit), so the filtered registration never
-- sees it and the name stays blank until re-target. This second, UNFILTERED
-- listener (plain RegisterEvent) catches every UNIT_NAME_UPDATE regardless of
-- token and re-runs the cheap name step (UnitName + SetText) for whichever
-- watched frames currently have a unit. A single shared frame avoids
-- disturbing WireEvents' per-frame filtered registration of this same event
-- -- RegisterEvent and RegisterUnitEvent for the SAME event on the SAME frame
-- would conflict, which a separate frame sidesteps.
local nameWatchFrames = {}

local function RefreshWatchedNames()
    for _, frame in ipairs(nameWatchFrames) do
        if UnitExists(frame.unit) then
            TryStep(frame, "name", UpdateWatchedUnitName)
        end
    end
end

-- The event itself is registered by Init, so a Unit frames switch that is off listens to nothing.
local nameWatcher = CreateFrame("Frame")
nameWatcher:SetScript("OnEvent", RefreshWatchedNames)

-------------------------------------------------------------------------------
-- Events
-------------------------------------------------------------------------------

local HEALTH_ONLY = { UNIT_HEALTH = true, UNIT_MAXHEALTH = true, UNIT_HEAL_PREDICTION = true, UNIT_ABSORB_AMOUNT_CHANGED = true }
local POWER_ONLY = { UNIT_POWER_UPDATE = true, UNIT_MAXPOWER = true }

local function WireEvents(frame)
    local events = CreateFrame("Frame")
    events:RegisterUnitEvent("UNIT_HEALTH", frame.unit)
    events:RegisterUnitEvent("UNIT_MAXHEALTH", frame.unit)
    events:RegisterUnitEvent("UNIT_POWER_UPDATE", frame.unit)
    events:RegisterUnitEvent("UNIT_MAXPOWER", frame.unit)
    events:RegisterUnitEvent("UNIT_DISPLAYPOWER", frame.unit)
    events:RegisterUnitEvent("UNIT_NAME_UPDATE", frame.unit)
    events:RegisterUnitEvent("UNIT_LEVEL", frame.unit)
    events:RegisterUnitEvent("UNIT_FACTION", frame.unit)
    events:RegisterEvent("PLAYER_ENTERING_WORLD")
    events:RegisterEvent("RAID_TARGET_UPDATE")
    if frame.unit == "target" then
        events:RegisterEvent("PLAYER_TARGET_CHANGED")
    elseif frame.unit == "focus" then
        events:RegisterEvent("PLAYER_FOCUS_CHANGED")
    elseif frame.unit:match("^boss%d$") then
        -- Neither INSTANCE_ENCOUNTER_ENGAGE_UNIT nor UNIT_TARGETABLE_CHANGED
        -- carries a boss unit token as arg1 (the former fires once for the
        -- whole encounter engage, the latter for whatever unit's targetability
        -- flipped), so RegisterUnitEvent(frame.unit) can't be used -- these
        -- ride plain RegisterEvent instead. This is wired PER-FRAME (each of
        -- the 5 boss frames' own event object
        -- registers both events and re-runs UpdateAll(frame) for its OWN
        -- unit) rather than through one shared listener that loops over all
        -- five boss frames: a per-frame registration needs no new shared
        -- refresh function and slots into this same if/elseif dispatch with a
        -- single added branch, whereas a shared listener would need its own
        -- separate wiring path outside it. The cost -- 5 handlers firing per
        -- encounter-engage event instead of 1 -- is negligible next to that.
        events:RegisterEvent("INSTANCE_ENCOUNTER_ENGAGE_UNIT")
        events:RegisterEvent("UNIT_TARGETABLE_CHANGED")
    else
        events:RegisterEvent("PLAYER_UPDATE_RESTING")
        -- Backstops the shared UNIT_HEALTH registration above for the
        -- player's own dead/ghost state: release-to-graveyard and
        -- resurrection can each land without a UNIT_HEALTH fire in between,
        -- so only the player's own frame (this is the only unit token that
        -- reaches this else branch) needs these two on top of it.
        events:RegisterEvent("PLAYER_ALIVE")
        events:RegisterEvent("PLAYER_UNGHOST")
    end
    -- Drives the incoming-heal overlay; UNVERIFIED whether UNIT_HEAL_PREDICTION
    -- is present on this interface-16001 client, so RegisterUnitEvent (which
    -- can throw on an unrecognized event name) is pcall-guarded rather than
    -- assumed safe.
    pcall(events.RegisterUnitEvent, events, "UNIT_HEAL_PREDICTION", frame.unit)
    -- Drives the absorb overlay; same UNVERIFIED/pcall-guarded treatment --
    -- this event's presence on this client is unconfirmed too.
    pcall(events.RegisterUnitEvent, events, "UNIT_ABSORB_AMOUNT_CHANGED", frame.unit)
    -- Drives the offline state (UpdateHealthBar's IsUnitOffline); UNVERIFIED
    -- whether UNIT_CONNECTION is present on this interface-16001 client, so
    -- pcall-guarded like the two registrations above.
    pcall(events.RegisterUnitEvent, events, "UNIT_CONNECTION", frame.unit)
    -- Health and power ticks fire many times a second on a target in a fight; a full UpdateAll per tick rebuilt the
    -- name, re-measured the level text and reset every alpha (2026-11-24: hitches only while something was targeted).
    -- They redraw their own bar; every other event still takes the full pass. The health step owns the dead/offline
    -- look, so a death or disconnect still lands on a health event.
    events:SetScript("OnEvent", function(_, event)
        if not UnitExists(frame.unit) then return end
        if HEALTH_ONLY[event] then
            TryStep(frame, "health", UpdateHealthBar)
        elseif POWER_ONLY[event] then
            TryStep(frame, "power", UpdatePowerBar)
        else
            UpdateAll(frame)
        end
    end)
    frame.events = events
    if FS.FrameExtras then FS.FrameExtras.Wire(frame) end
end

-------------------------------------------------------------------------------
-- Hide player / hide target settings
-------------------------------------------------------------------------------

-- A hidden frame stays built and keeps its unit watch: it is only alpha 0 with the mouse off,
-- never Hide()/Show() or UnregisterUnitWatch on a secure frame (the DimBlizzardFrame pattern).
-- EnableMouse is restricted on a protected frame in combat, so the whole apply waits for
-- PLAYER_REGEN_ENABLED and reads the settings then, keeping one consistent state.
local HIDE_KEYS = { player = "unitFrames.hidePlayer", target = "unitFrames.hideTarget" }
FS.Config.RegisterDefault(HIDE_KEYS.player, false)
FS.Config.RegisterDefault(HIDE_KEYS.target, false)
-- Focus and the boss frames store a show flag instead (the config window says "Show X", on by default); an off switch
-- hides that frame the same way. The five boss frames share one switch.
local SHOW_KEYS = { focus = "unitFrames.showFocus", boss = "unitFrames.showBoss" }
FS.Config.RegisterDefault(SHOW_KEYS.focus, true)
FS.Config.RegisterDefault(SHOW_KEYS.boss, true)

-- Each frame can be handed back to the game on its own: off means this addon builds no frame for that unit and leaves the
-- game's frame as it is, while the rest of the Unit frames module (and party, raid, the HUD) keeps running. Read once when
-- the frames are built, so a change takes a reload; UnitFrames.Built tells the config row whether one is due.
local USE_KEYS = { player = "unitFrames.usePlayer", target = "unitFrames.useTarget",
    focus = "unitFrames.useFocus", boss = "unitFrames.useBoss" }
for _, key in pairs(USE_KEYS) do FS.Config.RegisterDefault(key, true) end
local usedAtBuild = {}

FS.UnitFrames = FS.UnitFrames or {}
FS.UnitFrames.USE_KEYS = USE_KEYS
-- What this session built for `frame` ("player", "target", "focus", "boss"): true, false, or nil before the build.
function FS.UnitFrames.Built(frame) return usedAtBuild[frame] end

local visibilityEvents = CreateFrame("Frame")
local appliedHidden = {}

-- What is on screen now, not what the setting says: it differs while a change waits out combat.
-- Mouse-live children of a hidden frame (the target's aura icons) use it to show no tooltip.
FS.UnitFrames = FS.UnitFrames or {}
function FS.UnitFrames.IsHidden(unit)
    return appliedHidden[unit] == true
end

local function ApplyVisibility()
    if InCombatLockdown() then
        visibilityEvents:RegisterEvent("PLAYER_REGEN_ENABLED")
        return
    end
    visibilityEvents:UnregisterEvent("PLAYER_REGEN_ENABLED")
    for unit, key in pairs(HIDE_KEYS) do
        local frame = FS[unit]
        if frame then
            local hidden = FS.Config.Get(key) == true
            frame:SetAlpha(hidden and 0 or 1)
            frame:EnableMouse(not hidden)
            appliedHidden[unit] = hidden
        end
    end
    local function Seat(frame, hidden)
        frame:SetAlpha(hidden and 0 or 1)
        frame:EnableMouse(not hidden)
        appliedHidden[frame.unit] = hidden
    end
    if FS.focus then Seat(FS.focus, FS.Config.Get(SHOW_KEYS.focus) == false) end
    for _, frame in ipairs(FS.boss or {}) do Seat(frame, FS.Config.Get(SHOW_KEYS.boss) == false) end
end

-- Init hooks these up (the login apply and the four setting hooks), so a Unit frames switch that is off listens to nothing.
visibilityEvents:SetScript("OnEvent", ApplyVisibility)

local function FramesStateLine()
    local parts = {}
    for _, unit in ipairs({ "player", "target" }) do
        parts[#parts + 1] = unit .. " " .. (FS.Config.Get(HIDE_KEYS[unit]) == true and "hidden" or "shown")
    end
    local line = table.concat(parts, ", ")
    if FS.ModuleSwitch and not FS.ModuleSwitch.On("m.uf") then line = line .. "; the Unit frames module is off, so none is drawn" end
    return line
end

SLASH_FSFRAMES1 = "/fsframes"
SlashCmdList["FSFRAMES"] = function(msg)
    local unit, word = (msg or ""):lower():match("^%s*(%a+)%s+(%a+)%s*$")
    if HIDE_KEYS[unit] and (word == "on" or word == "off") then
        if not FS.Config.Set(HIDE_KEYS[unit], word == "off") then
            print("|cff22e0ffForever STUwave|r: settings are read-only this session.")
            return
        end
        print("|cff22e0ffForever STUwave|r: " .. FramesStateLine())
        return
    end
    print("|cff22e0ffForever STUwave|r: /fsframes player|target on|off   (" .. FramesStateLine() .. ")")
end

-------------------------------------------------------------------------------
-- Init (secure frame creation + SetAttribute must run out of combat)
-------------------------------------------------------------------------------

local function Init()
    -- The listeners that belong to the frames built below: the unfiltered name event, the login apply of the hide and show
    -- settings and the four setting hooks (a profile switch or a setting change applies at once).
    nameWatcher:RegisterEvent("UNIT_NAME_UPDATE")
    visibilityEvents:RegisterEvent("PLAYER_LOGIN")
    FS.Config.OnChange(HIDE_KEYS.player, ApplyVisibility)
    FS.Config.OnChange(HIDE_KEYS.target, ApplyVisibility)
    FS.Config.OnChange(SHOW_KEYS.focus, ApplyVisibility)
    FS.Config.OnChange(SHOW_KEYS.boss, ApplyVisibility)

    -- Dim, not hide: Player/Target/Focus/boss are all Edit Mode
    -- UnitFrame system members (retail's Enum.EditModeUnitFrameSystemIndices)
    -- and Hide()+OnShow-hook taints their secure Update path, the same class
    -- of bug Buffs.lua's BuffFrame/DebuffFrame fix addressed. See CLAUDE.md's
    -- Buffs.lua/FrameHelpers.lua entries (2026-09-25).
    local use = {}
    for frame, key in pairs(USE_KEYS) do
        use[frame] = FS.Config.Get(key) ~= false
        usedAtBuild[frame] = use[frame]
    end

    -- A frame handed back to the game (use[x] false) keeps the game's own frame as it is.
    if use.player then DimBlizzardFrame(PlayerFrame) end
    if use.target then DimBlizzardFrame(TargetFrame) end
    if use.focus and FocusFrame then
        DimBlizzardFrame(FocusFrame) -- not confirmed present on every 16001 build
    end
    -- The game's pet frame is not dimmed here: it follows the Pet bar switch (DimPetFrame below).
    for i = 1, 5 do
        local bossFrame = _G["Boss" .. i .. "TargetFrame"]
        if use.boss and bossFrame then
            DimBlizzardFrame(bossFrame) -- not confirmed present on every 16001 build
        end
    end

    local player, target, focus
    if use.player then
        player = BuildUnitFrame("player", "ForeverSTUwavePlayerFrame", false, "player")
        FS.Layout.Apply(player, "player")
        player:Show() -- "player" always exists; shown unconditionally, no watch needed
    end

    if use.target then
        target = BuildUnitFrame("target", "ForeverSTUwaveTargetFrame", true, "target")
        FS.Layout.Apply(target, "target")
        RegisterUnitWatch(target) -- shows/hides securely based on whether "target" exists
    end

    -- Focus sits at its own design position (FS.Layout.focus), away from the
    -- player/target corner, and seats from the layout table like they do.
    if use.focus then
        focus = BuildUnitFrame("focus", "ForeverSTUwaveFocusFrame", true, "focus")
        FS.Layout.Apply(focus, "focus")
        RegisterUnitWatch(focus) -- shows/hides securely based on whether "focus" exists
    end

    -- Boss frames have no on-screen neighbor either (see focus above), so
    -- boss[1] seats from FS.Layout.boss the same way; boss[2..5] then stack
    -- directly below it rather than each getting their own layout entry,
    -- since FS.Layout.boss's 210 height is sized for the whole 5-frame stack,
    -- not a single frame.
    local BOSS_STACK_GAP = 8 -- small vertical gap between stacked boss frames, same order of magnitude as BAR_GAP (6px)

    local boss = {}
    local bossCount = use.boss and 5 or 0
    for i = 1, bossCount do
        boss[i] = BuildUnitFrame("boss" .. i, "ForeverSTUwaveBoss" .. i .. "Frame", true, "boss")
        if i > 1 then boss[i].followsWidth = true end
    end
    if boss[1] then FS.Layout.Apply(boss[1], "boss") end
    for i = 2, bossCount do
        -- Anchored to the frame ABOVE by point, not by a fixed SetSize: this
        -- keeps every slot's width locked to boss[1]'s (which FS.Layout.Apply
        -- sized from the "boss" entry) through UI Scale changes too, since
        -- Layout's rescale watcher only re-Applies boss[1] -- boss[2..5] just
        -- follow its edges automatically, the same way `visual` tracks `f` in
        -- BuildUnitFrame.
        -- Anchor to `.visual`, not the frame itself: boss[1]'s outer secure
        -- button is still sized 210 (FS.Layout.boss, a placeholder for the
        -- whole 5-frame stack) until SetPanelHeight corrects it on the first
        -- UpdateAll, and that correction is deferred across combat lockdown --
        -- exactly while boss frames are populating. `.visual` always reflects
        -- the true rendered panel height, so anchoring to it avoids a
        -- fight-long gap between rows.
        boss[i]:ClearAllPoints()
        boss[i]:SetPoint("TOPLEFT", boss[i - 1].visual, "BOTTOMLEFT", 0, -BOSS_STACK_GAP)
        boss[i]:SetPoint("TOPRIGHT", boss[i - 1].visual, "BOTTOMRIGHT", 0, -BOSS_STACK_GAP)
    end
    for i = 1, bossCount do
        RegisterUnitWatch(boss[i]) -- shows/hides securely based on whether "bossN" exists
    end

    -- Layout.Apply sized focus and boss 1 from the layout table; the Width setting takes the size back.
    local function StyleSizes()
        for _, frame in pairs({ player, target, focus, boss[1] }) do SeatPanelWidth(frame) end
    end
    StyleSizes()
    if FS.Layout.OnRescale then FS.Layout.OnRescale(StyleSizes) end

    -- A setting of any frame page (or a profile switch) applies to the built frames at once, in combat too.
    local function Restyle(styled)
        return function()
            for _, frame in ipairs(styled) do
                ApplyStyle(frame)
                if UnitExists(frame.unit) then UpdateAll(frame) end
            end
        end
    end
    if player then Style.OnChange("player", Restyle({ player })) end
    if target then Style.OnChange("target", Restyle({ target })) end
    if focus then Style.OnChange("focus", Restyle({ focus })) end
    if boss[1] then Style.OnChange("boss", Restyle(boss)) end

    for _, frame in pairs({ player, target, focus }) do WireEvents(frame) end
    for i = 1, bossCount do
        WireEvents(boss[i])
    end

    FS.player, FS.target, FS.focus = player, target, focus
    FS.boss = bossCount > 0 and boss or nil

    -- Frames that resolve their name via UpdateWatchedUnitName (every
    -- non-player frame) feed the unfiltered UNIT_NAME_UPDATE watcher above.
    if target then nameWatchFrames[#nameWatchFrames + 1] = target end
    if focus then nameWatchFrames[#nameWatchFrames + 1] = focus end
    for i = 1, bossCount do
        nameWatchFrames[#nameWatchFrames + 1] = boss[i]
    end

    ApplyVisibility()

    if player then UpdateAll(player) end
    if target and UnitExists("target") then UpdateAll(target) end
    if focus and UnitExists("focus") then UpdateAll(focus) end
    for i = 1, bossCount do
        if UnitExists(boss[i].unit) then UpdateAll(boss[i]) end
    end
end

-- Now, or at the first PLAYER_REGEN_ENABLED when the client loaded in a fight (the secure frames and the stock frames'
-- mouse cannot be touched in combat).
local function OutOfCombat(fn)
    if InCombatLockdown() then
        local regen = CreateFrame("Frame")
        regen:RegisterEvent("PLAYER_REGEN_ENABLED")
        regen:SetScript("OnEvent", function(self)
            self:UnregisterEvent("PLAYER_REGEN_ENABLED")
            fn()
        end)
    else
        fn()
    end
end

-- The game's own pet frame goes with the pet panel that replaces it (Pet bar, m.pet), not with the Unit frames switch: Pet bar
-- off leaves the game's pet frame up, and Unit frames off with the Pet bar on still hides it behind the panel.
local function DimPetFrame()
    if PetFrame then
        DimBlizzardFrame(PetFrame) -- not confirmed present on every 16001 build
    end
end

-- Module power (Core/ModuleSwitch.lua): with Unit frames off none of the frames above exist, FS.player, FS.target, FS.focus
-- and FS.boss stay nil (every reader checks them), and the game's player, target, focus and boss frames are left as they are.
local MS = FS.ModuleSwitch
if MS then
    MS.WhenOn("m.uf", function()
        OutOfCombat(function()
            Init()
            MS.MarkBuilt("m.uf")
        end)
    end)
    MS.WhenOn("m.pet", function() OutOfCombat(DimPetFrame) end)
else
    OutOfCombat(function()
        Init()
        DimPetFrame()
    end)
end
