-- Forever STUwave
-- Neon synthwave-styled nameplate health bars, standalone (no oUF/ElvUI dependency).

local _, FS = ...

local function Bind(t, token)
    local T = FS.Theme
    if T and type(T.bound) == "table" and type(T.Bind) == "function" then return T.Bind(t, token) end
    FS.themeBindQueue = FS.themeBindQueue or {}
    FS.themeBindQueue[#FS.themeBindQueue + 1] = { t, token }
    return t
end
-- Old clients may lack the nameplate API entirely; bail out cleanly instead of erroring.
if not C_NamePlate then return end

-------------------------------------------------------------------------------
-- Constants
-------------------------------------------------------------------------------

-- Plate width and the health, power and cast bar heights are settings now (Plates.S below); what stays here does not change.
local PLATE_OUTER_PAD = 2
local POWER_BAR_GAP = 1
local CAST_BAR_GAP = 2
local CAST_NAME_FONT_SIZE = 9
local RAID_MARKER_SIZE = 25
local RAID_MARKER_GAP = 3
local QUEST_ICON_SIZE = 14 -- the "!" glyph's font size
local QUEST_ICON_GAP = 3

-- Aura row. Each plate carries ONE AuraContainer (the engine reads and draws the
-- auras, so no aura data ever enters addon Lua and the row works in combat; the
-- Plater design). Two groups share its flow layout, "own" first: the player's own
-- debuffs (the DoT row, pink border) and everyone else's (violet border).
-- Player, 2026-10-02: "the dots and debuffs are not showing up on the nameplates".
-- Blizzard's own AurasFrame cannot be borrowed: HideBlizzardPlate hides its
-- UnitFrame and the reparent path threw "Can't measure restricted regions".
local AURA_ICON_SIZE = 18
local AURA_ICON_GAP = 2
-- Both rows sit this far above the health bar's top edge.
local AURA_ROW_Y = 2
local AURA_CONTAINER_TEMPLATE = "CustomAuraContainerTemplate"
local AURA_GROUP_OWN = "own"
local AURA_GROUP_OTHER = "other"
local AURA_FILTER_OWN = "HARMFUL|PLAYER"
local AURA_FILTER_OTHER = "HARMFUL|!PLAYER"
local AURA_OWN_MAX = 5
local AURA_OTHER_MAX = 3
-- The flow wraps upward after this many icons, so eight never run past the bar.
local AURA_ROW_WRAP = 6
local AURA_ROW_LINE_SIZE = AURA_ROW_WRAP * (AURA_ICON_SIZE + AURA_ICON_GAP) + 1
-- Levels above root so the row draws over the plate chrome.
local AURA_LEVEL_BOOST = 5
-- Idle containers kept ready. They are built out of combat (PLAYER_ENTERING_WORLD,
-- topped up on PLAYER_REGEN_ENABLED), AURA_POOL_BATCH per step, so a pull never
-- has to build one; in combat one is built only when the pool is empty. Each
-- container builds a 10-button batch per group (about 20 buttons), so the target
-- stays small: eight covers a normal pull and an empty pool just builds one.
local AURA_POOL_TARGET = 8
local AURA_POOL_BATCH = 4
-- Consecutive failed builds before the container path is given up for the session
-- (the fallback custom row takes over).
local AURA_BUILD_FAIL_LIMIT = 3
-- Attach failures a container may have before it is parked as broken.
local AURA_ATTACH_FAIL_LIMIT = 2
-- AnchorUtil.FlowDirection's real values, used only if the table is missing.
local AURA_FLOW_LEFT, AURA_FLOW_UP = -1, 1
-- Fallback row (a client without CustomAuraContainerTemplate): AURA_ICON_MAX
-- custom icons off the same corner, fed by a "HARMFUL" scan out of combat only.
-- Own-cast auras are told apart by `caster == "player"` (the PLAYER sub-filter
-- is unreliable on that path).
local AURA_ICON_MAX = 5
local AURA_QUERY_FILTER = "HARMFUL"

-- Enum.PowerType.Mana if it exists, else 0 -- both are the plain numeric mana
-- constant on every client that has shipped it, so feature-detecting instead
-- of hardcoding costs nothing and matches this file's other Enum reads.
local POWER_TYPE_MANA = (Enum and Enum.PowerType and Enum.PowerType.Mana) or 0

-- Same feature-detect pattern as POWER_TYPE_MANA above, for the two other
-- power types the plate's power strip now shows (Dispatch 3: mana-only ->
-- mana/energy/rage).
local POWER_TYPE_RAGE = (Enum and Enum.PowerType and Enum.PowerType.Rage) or 1
local POWER_TYPE_ENERGY = (Enum and Enum.PowerType and Enum.PowerType.Energy) or 3

local COLOR_TEXT = { 0.886, 0.910, 0.941, 1 }        -- #E2E8F0, no Theme equivalent
local COLOR_BAR_SOLID = Bind({ 0.486, 0.227, 0.929, 1 }, "COLOR_BORDER")   -- #7C3AED, flat default fill before a unit resolves (the accent line under a picked theme)
local COLOR_BAR_TAPPED = { 0.42, 0.42, 0.45, 1 }     -- tapped by someone else: no credit for you

-- Power strip fill colors, keyed by numeric power type via GetPowerTypeColors
-- below. Mana reuses FS.Theme.COLOR_POWER (the existing cyan token, applied
-- at runtime -- see GetPowerTypeColors' own comment); rage/energy are new,
-- addon-local colors (the player's design call, not new Theme.lua tokens --
-- PartyFrames.lua's own POWER_COLORS table is a DIFFERENT palette by design,
-- not reused here).
local COLOR_POWER_RAGE = { 1, 0.302, 0.302, 1 }    -- #ff4d4d
local COLOR_POWER_ENERGY = { 1, 0.882, 0.302, 1 }  -- #ffe14d

-- Reaction fill colors (HUD mockup): hostile reuses the canonical Theme
-- token; neutral/friendly stay local per Theme.lua's own "game-semantic
-- values stay local to their module" rule (UnitFrames.lua's GetReactionColor
-- is the precedent -- its neutral/hostile hexes differ from these, since this
-- is a separate palette for the nameplate mockup, not a shared token).
local COLOR_REACTION_NEUTRAL = { 1, 0.714, 0.282, 1 }  -- #ffb648
local COLOR_REACTION_FRIEND  = Bind({ 0.224, 1, 0.078, 1 }, "COLOR_FRIEND")  -- #39ff14, as the unit frames' friendly reaction

-- Quest marker tint: amber, same hex as COLOR_REACTION_NEUTRAL above -- aliased
-- rather than duplicated so the two stay one source of truth for the color,
-- even though "quest indicator" and "neutral reaction" are different concepts
-- that happen to share a hue. Do NOT add a Theme.lua token for this.
local COLOR_QUEST_AMBER = COLOR_REACTION_NEUTRAL

-- Name-text reaction palette (the player's literal design call): white/yellow/red,
-- a DELIBERATELY separate hue set from the green/amber/red palette above, which
-- colors the health BAR FILL for the same three reaction buckets. Two
-- different visual signals sharing one hue per bucket would read as the same
-- signal twice; distinct hues keep "what color is the bar" and "what color is
-- the name" answerable independently at a glance.
local COLOR_NAME_HOSTILE = { 1, 0.15, 0.15, 1 }
local COLOR_NAME_NEUTRAL = { 1, 0.9, 0.1, 1 }
local COLOR_NAME_FRIENDLY = { 1, 1, 1, 1 }

-- Engagement/threat palette (the player's design call): for an ATTACKABLE unit
-- that is on a threat table, both the health-bar fill and the name text use
-- one of these two so the two read as the same color -- see
-- GetEngagementColor below. A unit with no threat yet (not engaged) has no
-- entry here: it keeps its reaction color (yellow/amber neutral, red/hostile
-- pink hostile) until a fight starts. Kept as distinct semantic constants
-- from COLOR_REACTION_NEUTRAL/Theme.COLOR_HEALTH even though the hexes match
-- (neutral shares the reaction palette's amber, aggro shares Theme's hot-pink
-- health color): this pair names "how much threat this mob has on me" rather
-- than "what this bar's static hostility color is", and the two ideas should
-- stay free to diverge later.
local COLOR_ENGAGEMENT_NEUTRAL = { 1, 0.714, 0.282, 1 }      -- #ffb648, on someone else's threat table
local COLOR_ENGAGEMENT_AGGRO = Bind({ 1, 0.180, 0.592, 1 }, "COLOR_HEALTH")        -- #ff2e97, tanking/high on the table

-- Gradient fill: darkened-left-to-full-right (HUD mockup). Multiplier chosen
-- to keep the dark stop visibly tinted rather than reading near-black.
local FILL_GRADIENT_DARK_SCALE = 0.55

-- Outer-glow alpha for the two hostility states UpdateGlowState toggles
-- between: violet at rest (matches SkinPanel's own default), hot pink and a
-- touch brighter when the unit is attackable, so it reads as a warning.
local GLOW_ALPHA_DEFAULT = 0.30
local GLOW_ALPHA_HOSTILE = 0.45

-- Target emphasis: the plate UnitIsUnit(unit, "target") gets a hotter
-- glow than GLOW_ALPHA_HOSTILE/GLOW_ALPHA_DEFAULT above, on top of the same
-- hostility hue. Every OTHER plate dims to ALPHA_NONTARGET_DIM while the
-- player has any target at all; no target means no dimming.
local GLOW_ALPHA_TARGET_HOSTILE = 0.85
local GLOW_ALPHA_TARGET_DEFAULT = 0.65
local ALPHA_NONTARGET_DIM = 0.5

local FONT_FLAGS = "OUTLINE"

-- STUwave nameplates switch: the Nameplates module switch of Core/ModuleSwitch.lua ("m.np", kept per profile, the one live module).
-- Off, this file registers no event, builds nothing on a plate, hides the roots it had built and leaves Blizzard's own
-- UnitFrame on every plate as the game draws it, so the stock plates (and what other addons add to them) show instead. Live,
-- no reload: see ApplyPlatesSetting. Blizzard keeps a plate's UnitFrame shown exactly while its unit exists
-- (CompactUnitFrame_UpdateVisible), so giving it back is a plain Show.
-- Config key `nameplates.enabled` (the Config window row reads FS.Nameplates.SETTING) is the switch's older home: Config.lua
-- carried a profile's saved off into that profile's module switches once (Core/Config.lua MigrateModules), and the key now
-- follows the switch of the profile in use both ways (Plates.MirrorSwitch), so the row still turns the plates off and on.
-- Without Core/ModuleSwitch.lua (a test world) the key is the whole switch, as it was.
--
-- This file sits at the parse gate's limit of file-scope locals (tools/parse-gate.py), so the switch, its cache and the
-- Questie and build helpers below live in this one table (exported as FS.Nameplates): `on` is the cached switch (the Show
-- hook, HideBlizzardPlate and every plate event read it; it starts off, and the gate turns it on at this addon's
-- ADDON_LOADED, see Plates.Boot), `Questie` the Questie icon helpers, `Build` the plate builder.
local Plates = {
    KEY = "nameplates.enabled",
    MODULE = "m.np",
    on = false,
    eventsUp = false,
    addon = (...),
    Questie = {},
}
Plates.SETTING = {
    label = "STUwave nameplates",
    key = Plates.KEY,
    tip = "Turn this off to use the game's own nameplates instead, so other addons that add to them, such as "
        .. "quest icons, show on them as usual. Applies at once.",
}
FS.Nameplates = Plates

-- The Nameplates page's settings (Config keys `plates.*`; ranges and defaults are the config window prototype's). `S` holds the
-- values in use: Plates.ReadSettings reads them from FS.Config at login and on every change, so no plate code reads the
-- config on a hot path, and a value that is not of the right kind (a stray true, a word for a number, a number past its
-- range) reads as the default or the nearest end of its range. A `plates.*` change applies at once to the plates that are
-- up and to the ones in the pool (Plates.ApplySettings, from Plates.RegisterConfig).
Plates.SETTINGS = {
    w = { key = "plates.w", default = 130, min = 80, max = 240, step = 2 },
    hpH = { key = "plates.hpH", default = 14, min = 6, max = 30, step = 1 },
    mpH = { key = "plates.mpH", default = 5, min = 0, max = 12, step = 1 },
    castH = { key = "plates.castH", default = 6, min = 0, max = 16, step = 1 },
    nameSize = { key = "plates.nameSize", default = 10, min = 8, max = 16, step = 1 },
    level = { key = "plates.level", default = true },
    hpText = { key = "plates.hpText", default = "none", options = {
        { value = "none", text = "None" }, { value = "percent", text = "Percent" },
        { value = "number", text = "Number" }, { value = "both", text = "Num + %" },
    } },
    quest = { key = "plates.quest", default = true },
    auras = { key = "plates.auras", default = true },
    raidMark = { key = "plates.raidMark", default = true },
    friendly = { key = "plates.friendly", default = "same", options = {
        { value = "same", text = "Same as enemy" }, { value = "smaller", text = "Smaller" }, { value = "off", text = "Off" },
    } },
}
Plates.S = {}
for field, def in pairs(Plates.SETTINGS) do Plates.S[field] = def.default end

-- Reads every setting into S. FS.Config is not there when this file loads, so S keeps its defaults until login.
function Plates.ReadSettings()
    local config = FS.Config
    if not (config and type(config.Get) == "function") then return end
    for field, def in pairs(Plates.SETTINGS) do
        local value = config.Get(def.key)
        if type(def.default) == "number" then
            if type(value) ~= "number" or FS.IsSecret(value) or value ~= value then value = def.default end
            value = math.max(def.min, math.min(def.max, value))
            value = math.min(def.max, def.min + math.floor((value - def.min) / def.step + 0.5) * def.step)
        elseif type(def.default) == "boolean" then
            if type(value) ~= "boolean" then value = def.default end
        else
            local known = false
            for _, option in ipairs(def.options) do
                if option.value == value then known = true end
            end
            if not known then value = def.default end
        end
        Plates.S[field] = value
    end
end

-- The plate's root width and base height, then the health fill's width and height, for the settings in use. The plate's
-- outer size is fixed by PLATE_OUTER_PAD, not by the inset, so a thinner inset grows the fill instead of shrinking the plate.
function Plates.Dims()
    local S, inset = Plates.S, FS.Theme.BAR_FILL_INSET
    return S.w + 2 * PLATE_OUTER_PAD, S.hpH + 2 * PLATE_OUTER_PAD,
        S.w + 2 * (PLATE_OUTER_PAD - inset), S.hpH + 2 * (PLATE_OUTER_PAD - inset)
end

-- Target Mark (opt-in, default OFF; `/stu targetmark`, Config key below). An optional high-contrast mark above
-- the current target's nameplate: three flat blocks side by side, yellow, blue, yellow, drawn above everything
-- else the plate carries. The colors are pure and flat (SetColorTexture, alpha 1, no mask, no vertex color, no
-- theming) so the mark reads clearly on any background. The blocks sit on a small child frame of the plate
-- (TARGET_MARK_LEVEL_BOOST above the plate, over the bars and the aura container, in the fixed TOOLTIP strata so
-- it also draws over the Gunsight HUD and every other UI frame) that ignores its parents' alpha, so the engine's
-- plate fades (occlusion, distance) cannot dim or tint them. Each block is a fixed
-- TARGET_MARK_BLOCK_W x TARGET_MARK_BLOCK_H in SCREEN pixels: the size is recomputed from the plate's effective
-- scale while the mark is up, so the engine's selected/distance plate scaling does not resize it. Off, nothing
-- is created beyond one hidden frame and three textures per pooled plate, and the plate looks as it always did.
local TARGET_MARK_KEY = "nameplates.targetMark"
local TARGET_MARK_BLOCK_W = 6
local TARGET_MARK_BLOCK_H = 4
local TARGET_MARK_COLORS = { { 1, 1, 0 }, { 0, 0, 1 }, { 1, 1, 0 } }
-- Highest sublevel of the OVERLAY layer inside the mark's own frame.
local TARGET_MARK_SUBLEVEL = 7
-- The mark's frame has a strata of its own, the top one, fixed: the plate root is LOW and the Gunsight HUD is MEDIUM on
-- UIParent, so a mark that inherited the plate's strata was drawn behind the HUD.
local TARGET_MARK_STRATA = "TOOLTIP"
-- Frame level of the mark's frame relative to the plate; AURA_LEVEL_BOOST is the highest sibling above it.
local TARGET_MARK_LEVEL_BOOST = AURA_LEVEL_BOOST + 15
-- Above both stacks that rise from the health bar: the name row with the raid marker over it, and the two-row
-- aura flow. Each is measured from the constants that size it (the name row from the name size setting), so a change
-- there moves the strip with it.
function Plates.TargetMarkY(nameSize)
    return math.max(
        AURA_ROW_Y + 2 * AURA_ICON_SIZE + AURA_ICON_GAP,
        2 + nameSize + 2 + RAID_MARKER_GAP + RAID_MARKER_SIZE) + 4
end
-- Target marker (default chevrons): a marker each side of the target's plate, pointing in, in a style and colour the
-- player picks on Plates > Parts. Chevrons: two per side, the outer and inner one blinking in turn like runway
-- lights. Arrows: one stepped triangle per side, nudging toward the plate. None: nothing. They sit outside the aggro
-- border (when that is on) so a threat colour never covers them, and they draw on their own child frame that ignores
-- the plate's alpha. Gold (the default) and white read on every fill colour (cyan, pink, amber); the theme colour is
-- the theme's power colour. Each shape is one pixel columns of plain textures (W wide, H tall; a chevron's columns
-- are two THICK strokes stepping in one pixel per column), so the edges are crisp and no texture file is needed. A
-- style's frames are built on a plate the first time it is the target in that style. Sizes are SCREEN pixels,
-- recomputed from the plate's effective scale while shown, as the target mark does. (Kept on the Plates table: this
-- file is at its file scope local budget.) GAP is the clear pixels between the plate (or its aggro border) and the
-- nearest tip, per style; SPACE between two chevrons, DIM and BLINK their blink, NUDGE and NUDGE_TIME the arrows'.
Plates.TARGET_BRACKET = { KEY = "nameplates.targetMarker", COLOR_KEY = "nameplates.targetMarkerColor",
    W = 6, H = 12, THICK = 3, GAP = { chevrons = 6, arrows = 10 }, SPACE = 2, DIM = 0.3, BLINK = 0.5,
    NUDGE = 3, NUDGE_TIME = 0.6, style = "chevrons", color = "gold" }
Plates.TARGET_BRACKET_SETTING = {
    key = Plates.TARGET_BRACKET.KEY, default = "chevrons", label = "Target marker",
    tip = "A marker each side of your current target's nameplate, so the target stands out when several plates "
        .. "share a colour.",
    options = { { value = "chevrons", text = "Chevrons" }, { value = "arrows", text = "Arrows" },
        { value = "none", text = "None" } },
}
Plates.TARGET_BRACKET_COLOR_SETTING = {
    key = Plates.TARGET_BRACKET.COLOR_KEY, default = "gold", label = "Marker colour",
    tip = "The colour of the target marker. Gold and white stand out on every nameplate colour.",
    options = { { value = "gold", text = "Gold" }, { value = "white", text = "White" },
        { value = "theme", text = "Theme" } },
}

Plates.TARGET_MARK_SETTING = {
    key = TARGET_MARK_KEY, default = false, label = "Show target mark",
    tip = "A mark above the nameplate of your current target: yellow, blue, yellow blocks that stay readable on any "
        .. "background. Off by default.",
}

-- What the Nameplates page's preview draws from (read-only data, no behaviour): the plate's own measures and colours, so the
-- preview follows a change here. The theme's colours (health pink, the violet border) are read from FS.Theme by the page.
Plates.GEOMETRY = {
    PAD = PLATE_OUTER_PAD, POWER_GAP = POWER_BAR_GAP, CAST_GAP = CAST_BAR_GAP, CAST_NAME_SIZE = CAST_NAME_FONT_SIZE,
    RAID_SIZE = RAID_MARKER_SIZE, RAID_GAP = RAID_MARKER_GAP, QUEST_SIZE = QUEST_ICON_SIZE, QUEST_GAP = QUEST_ICON_GAP,
    AURA_SIZE = AURA_ICON_SIZE, AURA_GAP = AURA_ICON_GAP, AURA_Y = AURA_ROW_Y, NAME_Y = 2,
    MARK_W = TARGET_MARK_BLOCK_W, MARK_H = TARGET_MARK_BLOCK_H, SMALL_SCALE = 0.8, HP_TEXT_SIZE = 10, THREAT_TEXT_SIZE = 9,
    GLOW_REST = GLOW_ALPHA_DEFAULT, GLOW_HOSTILE = GLOW_ALPHA_HOSTILE, GLOW_TARGET = GLOW_ALPHA_TARGET_DEFAULT,
    GLOW_TARGET_HOSTILE = GLOW_ALPHA_TARGET_HOSTILE, DIM = ALPHA_NONTARGET_DIM, GRADIENT_DARK = FILL_GRADIENT_DARK_SCALE,
    MARK_Y = {}, -- name size -> how far above the health bar the target mark sits
}
for size = Plates.SETTINGS.nameSize.min, Plates.SETTINGS.nameSize.max do
    Plates.GEOMETRY.MARK_Y[size] = Plates.TargetMarkY(size)
end
Plates.PALETTE = {
    text = COLOR_TEXT, tapped = COLOR_BAR_TAPPED, quest = COLOR_QUEST_AMBER,
    nameHostile = COLOR_NAME_HOSTILE, nameNeutral = COLOR_NAME_NEUTRAL, nameFriendly = COLOR_NAME_FRIENDLY,
    fillNeutral = COLOR_REACTION_NEUTRAL, fillFriend = COLOR_REACTION_FRIEND,
    aggro = COLOR_ENGAGEMENT_AGGRO, powerRage = COLOR_POWER_RAGE, powerEnergy = COLOR_POWER_ENERGY,
    targetMark = TARGET_MARK_COLORS,
}

-- Nameplate cast bar. CHANNEL_UPDATE/DELAYED restart the same bar (a
-- channel tick or a pushback edits the existing cast rather than starting a
-- new one); INTERRUPTIBLE/NOT_INTERRUPTIBLE carry no timing, only the
-- interruptible-state flip. Mirrors CastBars.lua's own CAST_EVENTS list plus
-- the two interruptible events that file doesn't need (its player/target
-- bars aren't casts on enemies, so the not-interruptible case never arises there).
local CAST_EVENTS = {
    "UNIT_SPELLCAST_START",
    "UNIT_SPELLCAST_STOP",
    "UNIT_SPELLCAST_FAILED",
    "UNIT_SPELLCAST_INTERRUPTED",
    "UNIT_SPELLCAST_DELAYED",
    "UNIT_SPELLCAST_CHANNEL_START",
    "UNIT_SPELLCAST_CHANNEL_STOP",
    "UNIT_SPELLCAST_CHANNEL_UPDATE",
    "UNIT_SPELLCAST_INTERRUPTIBLE",
    "UNIT_SPELLCAST_NOT_INTERRUPTIBLE",
}

-- UnitCastingDuration/UnitChannelDuration are plain Blizzard globals, not
-- FS.Theme fields, so (unlike the rest of this file) this is safe to read at
-- file scope despite loading before Theme.lua.
local HAS_PLATE_CAST_DURATION = type(UnitCastingDuration) == "function"
    and type(UnitChannelDuration) == "function"

-- Raid target marker (skull/cross/etc.). Both are plain Blizzard globals on
-- 16001 (confirmed against the API dump), but feature-detected anyway per
-- this file's other Enum/API reads rather than assumed permanent.
local HAS_GET_RAID_TARGET_INDEX = type(GetRaidTargetIndex) == "function"
local HAS_RAID_TARGET_TEXTURE_SETTER = type(SetRaidTargetIconTexture) == "function"

-- RAID_CLASS_COLORS is a plain Blizzard global, feature-detected rather than
-- assumed permanent per this file's other Enum/API reads -- mirrors
-- UnitFrames.lua's own HAS_RAID_CLASS_COLORS local of the same name.
local HAS_RAID_CLASS_COLORS = type(RAID_CLASS_COLORS) == "table"

-- GetUnitName(unit, true) is the call that yields a Forever character's
-- "First Surname"; UnitName returns the first name only. Feature-detected,
-- mirroring UnitFrames.lua's own HAS_GET_UNIT_NAME local of the same name.
local HAS_GET_UNIT_NAME = type(GetUnitName) == "function"

-- Quest objective indicator. C_QuestLog.IsUnitOnQuest(unit, questID) has been
-- the documented per-unit quest-relevance API since Patch 9.0.1 (Shadowlands
-- moved the legacy global IsUnitOnQuest(questLogIndex, unit) -- note the
-- swapped argument order -- onto this namespaced call). Feature-detected as a
-- trio since the scan needs all three: GetNumQuestLogEntries to bound the
-- loop, GetInfo to resolve each entry's questID, IsUnitOnQuest to test it.
local HAS_QUEST_LOG_API = C_QuestLog
    and type(C_QuestLog.GetNumQuestLogEntries) == "function"
    and type(C_QuestLog.GetInfo) == "function"
    and type(C_QuestLog.IsUnitOnQuest) == "function"

-------------------------------------------------------------------------------
-- State
-------------------------------------------------------------------------------

FS.framesByUnit = {}  -- unit token -> our custom plate frame currently in use
FS.platesByUnit = {}  -- unit token -> Blizzard C_NamePlate frame it's attached to (tracked with the plates off too)
FS.freePool = {}      -- array of custom plate frames available for reuse

-------------------------------------------------------------------------------
-- Frame construction helpers
-------------------------------------------------------------------------------

-- AddSliceTexture only ever creates textures on the frame it's given; it
-- neither reads nor requires backdrop APIs, so a plain Frame is enough here.
local function CreatePlateRootFrame()
    return CreateFrame("Frame", nil, UIParent)
end

-- Panel chrome through the shared Theme.AddPanelChrome (nine-sliced fill, an
-- additive glow, then a 1px border; two-corner cut, TOP-LEFT and BOTTOM-RIGHT,
-- under Theme.CHROME_CORNERS == "cut"). root.fsGlow/root.fsBorder are kept for
-- UpdateGlowState to retint later -- the glow starts violet (GLOW_ALPHA_DEFAULT)
-- matching the static border, and turns hot pink when the unit becomes
-- attackable. The fill keeps COLOR_BG's own 0.80 alpha (AddPanelChrome only
-- defaults to 0.92 when the colour carries none).
-- Seats root.fsGlow SLICE_GLOW_PAD screen pixels out at UIParent's scale (see ApplyBackdrop). A bad read falls back
-- to 1 px per unit, never a huge pad.
function Plates.SeatGlow(root)
    local glow = root.fsGlow
    if not glow then return end
    local helpers = FS.FrameHelpers
    local ok, ppu = false, nil
    if helpers and helpers.PixelsPerUnit then ok, ppu = pcall(helpers.PixelsPerUnit, UIParent) end
    if not ok or type(ppu) ~= "number" or FS.IsSecret(ppu) or ppu ~= ppu or ppu < 0.25 then ppu = 1 end
    local units = (FS.Theme.SLICE_GLOW_PAD or 0) / ppu
    glow:ClearAllPoints()
    glow:SetPoint("TOPLEFT", root, "TOPLEFT", -units, units)
    glow:SetPoint("BOTTOMRIGHT", root, "BOTTOMRIGHT", units, -units)
end

local function ApplyBackdrop(root)
    local materials = FS.ThemeMaterials
    local _, glow, border = FS.Theme.AddPanelChrome(root, {
        accent = FS.Theme.COLOR_BORDER,
        glowAlpha = GLOW_ALPHA_DEFAULT,
        kind = "plate",   -- the nameplate's own size class of the theme's materials (a bar of a few units: small heat, no embers)
        bg = "plates",   -- follows the global Background opacity only (Core/Backgrounds.lua): the plate has no page row of its own
        chamfer = materials and materials.PlateChamfer and materials.PlateChamfer() or nil,  -- the iron themes' one pixel step
    })
    root.fsGlow = glow
    root.fsBorder = border
    -- The plate glow stays out of Theme's global re-seat: that measures the pad against the root's live effective
    -- scale, and a plate caught mid-rescale (scale near 0) turned the 4 px pad into hundreds of units, a huge box
    -- around one mob that stayed after the plate scaled back. Plates.SeatGlow measures against UIParent instead, so
    -- the pad scales with the plate like the rest of it, and runs again on every acquire.
    if type(FS.Theme.glowSeats) == "table" then FS.Theme.glowSeats[glow] = nil end
    Plates.SeatGlow(root)
end

-- Font fallback: the Mononoki file lives in a different addon's folder, so it may not
-- be installed, and on a cold client start it may not be loaded yet. Theme.SetFontChecked
-- reads the face back (SetFont's boolean return is not trusted), wears the default font
-- meanwhile and retries, so a cold-start miss does not stick for the session.
local function ApplyFont(fontString, size)
    FS.Theme.SetFontChecked(fontString, FS.Theme.FONT_MONO, size, FONT_FLAGS)
end

-- Flat chrome for the cast bar: opaque track behind the fill plus a 1px
-- hairline border (the flat chrome CastBars.lua used before its chamfered
-- bars) -- NOT nine-sliced and NOT CreatePillBar, since this bar sits
-- outside the plate's nine-slice chrome entirely (see CreatePlateFrame). Kept
-- as its own copy rather than a FrameHelpers export: the plan surface for
-- this pass is Nameplates.lua/Theme.lua only.
local function AddCastBarChrome(bar)
    local track = bar:CreateTexture(nil, "BACKGROUND")
    track:SetAllPoints(bar)
    track:SetColorTexture(FS.Theme.COLOR_BAR_TRACK[1], FS.Theme.COLOR_BAR_TRACK[2], FS.Theme.COLOR_BAR_TRACK[3], 1)

    local bc = FS.Theme.COLOR_BAR_BORDER
    local bt = bar:CreateTexture(nil, "OVERLAY"); bt:SetPoint("TOPLEFT"); bt:SetPoint("TOPRIGHT"); bt:SetHeight(1); bt:SetColorTexture(bc[1], bc[2], bc[3], 1)
    local bb = bar:CreateTexture(nil, "OVERLAY"); bb:SetPoint("BOTTOMLEFT"); bb:SetPoint("BOTTOMRIGHT"); bb:SetHeight(1); bb:SetColorTexture(bc[1], bc[2], bc[3], 1)
    local bl = bar:CreateTexture(nil, "OVERLAY"); bl:SetPoint("TOPLEFT"); bl:SetPoint("BOTTOMLEFT"); bl:SetWidth(1); bl:SetColorTexture(bc[1], bc[2], bc[3], 1)
    local br = bar:CreateTexture(nil, "OVERLAY"); br:SetPoint("TOPRIGHT"); br:SetPoint("BOTTOMRIGHT"); br:SetWidth(1); br:SetColorTexture(bc[1], bc[2], bc[3], 1)
end

-- Mirrors CastBars.lua's CleanSpellName: trims a trailing "No Text" subtext
-- rank so generic casts ("Opening - No Text") show just the verb. Kept as its
-- own copy for the same plan-surface reason as AddCastBarChrome above.
local function CleanPlateCastName(name)
    if type(name) ~= "string" then return "" end

    -- UnitCastingInfo/UnitChannelInfo hand back a PLAIN name for a unit we
    -- control and a SECRET one otherwise; a method call is an index
    -- (name:find desugars to name.find), and indexing a secret is forbidden,
    -- so every string method is unavailable here. Hand it straight to
    -- SetText, which is whitelisted for secrets, and skip the trim.
    if FS.IsSecret(name) then return name end

    local cut = name:find("No Text", 1, true)
    if not cut then return name end

    local trimmed = name:sub(1, cut - 1)
    trimmed = trimmed:gsub("[%s%-]+$", "")
    if trimmed ~= "" then return trimmed end
    return name
end

-- Flat placeholder painted once at frame construction, before any unit is
-- known; UpdateFillColor (via ApplyFillColor) overwrites it as soon as the
-- frame acquires a unit in OnNamePlateAdded, so this is never seen mid-fight.
local function ApplyDefaultFill(root)
    local texture = root.barTexture
    if not texture then return end

    texture:SetVertexColor(unpack(COLOR_BAR_SOLID))
end

-- Reaction/tap-denied fill: a HORIZONTAL gradient from a darkened base to the
-- full color (HUD mockup), same SetGradient call form as XPBar.lua/
-- DataBar.lua's own fills -- Texture:SetGradientAlpha does not exist on this
-- client, only SetGradient does, so the two are feature-detected together.
-- Cached per plate by color-table identity (reset on acquire, see
-- AcquireFrame) so re-resolving to the same color skips the call.
local function ApplyFillColor(root, color)
    if not color then return end
    if root.fillColor == color then return end
    root.fillColor = color

    local texture = root.barTexture
    if not texture then return end

    if texture.SetGradient and CreateColor then
        texture:SetGradient("HORIZONTAL",
            CreateColor(color[1] * FILL_GRADIENT_DARK_SCALE, color[2] * FILL_GRADIENT_DARK_SCALE,
                color[3] * FILL_GRADIENT_DARK_SCALE, 1),
            CreateColor(color[1], color[2], color[3], 1))
    else
        texture:SetVertexColor(color[1], color[2], color[3], 1)
    end

end

-- Power strip fill: flat (no gradient, unlike ApplyFillColor above), one of
-- GetPowerTypeColors' three entries. Cached by color-table identity exactly
-- like ApplyFillColor's root.fillColor cache, via root.powerFillColor
-- instead -- reset to nil on AcquireFrame (see below) so a reused pooled
-- plate re-applies rather than skipping on a stale match left by the
-- PREVIOUS occupant's power type.
local function ApplyPowerFillColor(root, color)
    if not color then return end
    if root.powerFillColor == color then return end
    root.powerFillColor = color

    local powerBar = root.powerBar
    if not powerBar then return end

    powerBar:GetStatusBarTexture():SetVertexColor(color[1], color[2], color[3], color[4] or 1)
end

-- UnitReaction(unit, "player")'s secrecy on this client is UNVERIFIED (the
-- inspect audit call that would confirm it failed to run -- see Diagnostics.lua
-- item 5). FS.IsSecret is checked BEFORE any nil/number check: per the
-- secret-values skill, `r == nil` is itself an illegal comparison if `r`
-- turns out to be a secret, so the secrecy test has to come first, not the
-- nil test. Never returns nil: a secret or unavailable reaction falls back
-- to the same flat default ApplyDefaultFill paints, so a reacquired pooled
-- plate always gets a fresh, correct color instead of silently keeping the
-- PREVIOUS occupant's gradient (ApplyFillColor no-ops on a nil color).
local function GetReactionColor(unit)
    local reaction = UnitReaction(unit, "player")
    if FS.IsSecret(reaction) then return COLOR_BAR_SOLID end
    if reaction == nil then return COLOR_BAR_SOLID end

    if reaction >= 5 then
        return COLOR_REACTION_FRIEND
    elseif reaction == 4 then
        return COLOR_REACTION_NEUTRAL
    else
        return FS.Theme.COLOR_HEALTH
    end
end

-- Same UnitReaction argument order and IsSecret-first/nil-second guard as
-- GetReactionColor above (see its comment for the full secrecy-order
-- rationale) -- this sibling returns the white/yellow/red NAME palette
-- instead of the fill palette. Never returns nil, for the same reacquired-
-- pooled-plate reason: SetTextColor must always get a real color, never
-- silently keep the previous occupant's.
local function GetNameReactionColor(unit)
    local reaction = UnitReaction(unit, "player")
    if FS.IsSecret(reaction) then return COLOR_NAME_FRIENDLY end
    if reaction == nil then return COLOR_NAME_FRIENDLY end

    if reaction >= 5 then
        return COLOR_NAME_FRIENDLY
    elseif reaction == 4 then
        return COLOR_NAME_NEUTRAL
    else
        return COLOR_NAME_HOSTILE
    end
end

-- Threat/engagement color for an attackable unit, shared by the fill
-- (UpdateFillColor) and name (UpdateName) paths so the two match on a mob
-- once it is engaged -- the player's ask. UnitCanAttack/UnitThreatSituation's
-- secrecy on a nameplate unit token is UNVERIFIED on this client, so both are
-- FS.IsSecret-guarded before any truth-test/nil-check, same secrecy-first-
-- then-nil ordering as GetReactionColor's own comment above. Argument order
-- ("player", unit) matches Diagnostics.lua's /fsinspect threat check.
-- reactionFn picks the fallback palette (defaults to GetReactionColor, the
-- fill palette; UpdateName passes GetNameReactionColor so the name keeps its
-- own white/yellow/red palette). The fallback is used when the unit is not
-- attackable, when it is not on any threat table yet (situation nil, the
-- untouched-mob case, which must read as its reaction color rather than a
-- neutral grey), and when the situation is secret or unexpected. Only a real
-- situation of 0/1 (on someone else's table) or >= 2 (tanking/high) paints an
-- engagement color. Never nil, since reactionFn itself never returns nil.
-- The engagement colour alone: the aggro or neutral colour for an attackable unit on a threat table, nil for every case
-- the fallback above covers. The aggro border (PlateThreat.lua) draws in this colour, or in the colour provider's, and
-- only when there is one.
local function EngagementColor(unit)
    local attackable = UnitCanAttack("player", unit)
    if FS.IsSecret(attackable) then return nil end
    if not attackable then return nil end

    local situation = UnitThreatSituation("player", unit)
    if FS.IsSecret(situation) then return nil end
    if situation == nil then return nil end

    if situation >= 2 then
        return COLOR_ENGAGEMENT_AGGRO
    elseif situation == 0 or situation == 1 then
        return COLOR_ENGAGEMENT_NEUTRAL
    end
    return nil
end

local function GetEngagementColor(unit, reactionFn)
    reactionFn = reactionFn or GetReactionColor
    return EngagementColor(unit) or reactionFn(unit)
end

-------------------------------------------------------------------------------
-- Fallback aura icons (Dispatch 4), used only when the aura container template
-- is missing: a fixed pool of AURA_ICON_MAX small real spell icons, cloned from
-- TargetAuras.lua's aura-icon construction and simplified for a nameplate dot
-- row -- no tooltip (OnEnter/OnLeave), no per-filter container, just icon +
-- tintable border + stack count.
-------------------------------------------------------------------------------

-- True when this client ships the aura container template. Decided once at load
-- (a plain Blizzard global, safe before Theme.lua): the container path and the
-- fallback custom row are mutually exclusive, and the fallback's UNIT_AURA
-- registration below depends on the answer.
local function DetectAuraContainers()
    local info = _G.C_XMLUtil and _G.C_XMLUtil.GetTemplateInfo
    if type(info) ~= "function" then return false end
    local ok, result = pcall(info, AURA_CONTAINER_TEMPLATE)
    return ok and result ~= nil and result ~= false
end
local USE_AURA_CONTAINERS = DetectAuraContainers()
-- Set (never cleared) when container builds keep failing: from then on the plates
-- use the fallback custom row, built lazily (EnsureAuraIcons).
local auraContainersGaveUp = false
local function AuraContainersActive()
    return USE_AURA_CONTAINERS and not auraContainersGaveUp
end

-- Prints a failure message once per label instead of once per aura/event.
-- Shared plumbing lives in FrameHelpers.lua (FS.FrameHelpers.NewStepRunner);
-- this file keeps its own message wording, same per-file duplication
-- convention TargetAuras.lua/Buffs.lua/PartyFrames.lua each follow.
-- Built lazily on first use, not at file scope: this file loads FIRST in the
-- .toc, before FrameHelpers.lua, so FS.FrameHelpers isn't populated yet at
-- file-load time -- same constraint GetPowerTypeColors (below) is already
-- under.
local ReportOnce
local function EnsureReportOnce()
    if not ReportOnce then
        _, ReportOnce = FS.FrameHelpers.NewStepRunner(function(label)
            return "ForeverSTUwave nameplates: " .. label
        end)
    end
    return ReportOnce
end

local function ReadAuraSlot(unit, index, filter)
    return FS.FrameHelpers.ReadAuraSlot(unit, index, filter, EnsureReportOnce())
end

-- Recolors an aura icon's SkinButton border. Dup of TargetAuras.lua's
-- TintAuraBorder (per-file helper duplication convention, see
-- FrameHelpers.lua's header).
local function TintAuraIconBorder(skin, color)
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

-- Engine countdown font for the aura dots' Cooldown frames: one shared font
-- object, built lazily on the first icon (FS.Theme is not loaded at file
-- scope) and handed to Cooldown:SetCountdownFont by global name. Falls back
-- to the stock font when the bundled mono file does not load, same as
-- ApplyFont. Size matches the 8pt stack count; the icon is only
-- AURA_ICON_SIZE wide.
local AURA_COUNTDOWN_FONT = "FSPlateAuraCountdownFont"
local AURA_COUNTDOWN_SIZE = 8
local auraCountdownFontReady

local function EnsureAuraCountdownFont()
    if auraCountdownFontReady ~= nil then return auraCountdownFontReady end
    auraCountdownFontReady = false
    if type(CreateFont) ~= "function" then return false end
    local ok, fontObject = pcall(CreateFont, AURA_COUNTDOWN_FONT)
    if not ok or not fontObject then return false end
    local set = pcall(function()
        FS.Theme.SetFontChecked(fontObject, FS.Theme.FONT_MONO, AURA_COUNTDOWN_SIZE, FONT_FLAGS)
    end)
    auraCountdownFontReady = set and true or false
    return auraCountdownFontReady
end

-- Engine-driven countdown: the Cooldown frame keeps sweeping and counting on
-- its own once SetCooldown is called, so the timer stays live through combat
-- even though aura reads (and so ApplyAuraIcon) are refused there. A Lua
-- ticker would freeze at the last out-of-combat read instead.
local function InsetAuraCooldown(cd)
    -- Inset 1px so the sweep does not tint the SkinButton border ring.
    local parent = cd:GetParent()
    cd:ClearAllPoints()
    cd:SetPoint("TOPLEFT", parent, "TOPLEFT", 1, -1)
    cd:SetPoint("BOTTOMRIGHT", parent, "BOTTOMRIGHT", -1, 1)
end

local function StyleAuraCooldown(cd)
    InsetAuraCooldown(cd)
    if cd.SetReverse then cd:SetReverse(true) end
    if cd.SetDrawEdge then cd:SetDrawEdge(false) end
    if cd.SetDrawBling then cd:SetDrawBling(false) end
    if cd.SetHideCountdownNumbers then cd:SetHideCountdownNumbers(false) end
    if cd.SetCountdownFont and EnsureAuraCountdownFont() then
        cd:SetCountdownFont(AURA_COUNTDOWN_FONT)
    elseif cd.GetRegions then
        -- No SetCountdownFont: restyle the template's own countdown FontString.
        for _, region in ipairs({ cd:GetRegions() }) do
            if region.GetObjectType and region:GetObjectType() == "FontString" then
                ApplyFont(region, AURA_COUNTDOWN_SIZE)
            end
        end
    end
end

local function ClearAuraCooldown(button)
    local cd = button.cooldown
    if not cd then return end
    if cd.Clear then cd:Clear() else cd:Hide() end
end

-- Icon + stack count, skinned once via Theme.SkinButton (same idempotent
-- border/glow overlay TargetAuras.lua's CreateAuraButton uses). Initial
-- border color is irrelevant -- UpdateAuraIcons retints every shown icon on
-- every refresh -- but SkinButton requires one at construction time.
local function CreateAuraIcon(parent)
    local button = CreateFrame("Frame", nil, parent)
    button:SetSize(AURA_ICON_SIZE, AURA_ICON_SIZE)

    local icon = button:CreateTexture(nil, "ARTWORK")
    icon:SetAllPoints(button)
    button.icon = icon

    -- Cooldown sweep + countdown above the icon texture. Feature-detected:
    -- the template is tried first, then a bare Cooldown frame, and the icon
    -- simply has no timer if neither builds.
    local okCd, cd = pcall(CreateFrame, "Cooldown", nil, button, "CooldownFrameTemplate")
    if not okCd or not cd then
        okCd, cd = pcall(CreateFrame, "Cooldown", nil, button)
    end
    if okCd and cd then
        if not pcall(StyleAuraCooldown, cd) then
            InsetAuraCooldown(cd)
        end
        button.cooldown = cd
    end

    -- Stack count on its own host frame one level above the Cooldown, so the
    -- centered countdown numbers and the sweep never cover it.
    local countHost = CreateFrame("Frame", nil, button)
    countHost:SetAllPoints(button)
    countHost:SetFrameLevel((cd and cd:GetFrameLevel() or button:GetFrameLevel()) + 1)
    local count = countHost:CreateFontString(nil, "OVERLAY")
    count:SetPoint("BOTTOMRIGHT", button, "BOTTOMRIGHT", -1, 1)
    ApplyFont(count, 8)
    button.count = count

    FS.Theme.SkinButton(button, { count = count, borderColor = FS.Theme.COLOR_BORDER })

    button:Hide()
    return button
end

-- Cuts the fill's TOP-LEFT and BOTTOM-RIGHT corners with opaque track colour (MaskTexture
-- does not clip on this client). The mask host sits at bar + BAR_CORNER_MASK_LEVEL so it clears
-- the caret host (bar+2) and clips its children to the bar rect. Parented to the bar so the
-- mask follows the bar's Show/Hide.
--
-- Cut corners ("cut"), the main path: the plate stroke is a NINE-SLICE over the plate root,
-- drawn at the engine's own texel-to-pixel ratio (measured about 0.78 px per texel, NOT one
-- texel per plate unit). Every wedge is therefore a nine-slice of the same margin over the
-- same ROOT rect (Theme.AddCutFillErase), hosted on this bar's clipping mask: the engine scales
-- wedge and stroke together, so the cut line stays against the stroke's inner diagonal at any
-- plate scale, and the bar rect trims what falls outside it. The root's TOP-LEFT corner is the
-- health bar's, and the root's BOTTOM-RIGHT is whichever bar is lowest (the power strip when the
-- plate grows one, else the health bar). That is all both bars need for the plate corners, so
-- `bottomOnly` (the power strip) adds nothing of its own.
--
-- The health bar also keeps its own bottom-right chamfer MID-PLATE while the strip grows the
-- plate below it (the approved look): a gated wedge (Theme.AddGatedCutCorner) fed the power
-- strip's own growth value, so it is open exactly while the plate is grown and closed when the
-- health bar's bottom-right is the plate corner (the root erase owns it; a unit-sized wedge
-- there is the dark triangle again). The quads below are the FALLBACK, used when the client
-- cannot slice a texture or the gate cannot be built; their legs are c - 0.586 units for the
-- 1px inset and are right at one plate scale only.
--
-- The cut is a FIXED shape: only the static wedges at the BAR's corners are drawn, and the
-- fill is clipped by them, so its right end is square at every level and takes the chamfer only
-- when it reaches the end of the bar. There is deliberately NO leading-edge quad under "cut"
-- (player, playtest 2026-10-04: "when the HP is dropping it has the line and the corner"): a
-- quad riding the fill's right edge (Theme.AddLeadingEdgeCorners) is right for a rounded pill
-- end, but here it carved a travelling bottom-right notch into the fill and into the caret line
-- at every mid-bar level, and at full HP it drew a second, doubly opaque copy of the static
-- BOTTOM-RIGHT quad. Round keeps it.
local gatedWedgeWarned = false  -- FS.LogDegradeOnce does not dedupe by key
local function AddRoundedFillMask(root, bar, fillHeight, bottomOnly)
    local theme = FS.Theme
    -- An iron plate wears a one pixel step (ApplyBackdrop, Core/ThemeMaterials.lua PlateChamfer): the bar's square corner is
    -- already inside it, so there is nothing to erase, and an opaque wedge or bite (track colour, shaped for the Synthwave cut)
    -- would only be drawn outside the stroke or as a black stair in the fill.
    local materials = FS.ThemeMaterials
    if materials and materials.PlateChamfer and materials.PlateChamfer() then
        bar.fsFillErase, bar.fsFillCorners, bar.fsFillBottomOnly = nil, nil, bottomOnly
        return nil
    end
    local cut = theme.CHROME_CORNERS == "cut"
    local radius
    if cut then
        radius = theme.SnapCut(theme.SLICE_MARGIN)
    else
        -- Capped at the chrome's own corner radius minus the inset so the fill
        -- stays concentric with the border; a rounder fill leaves dark track gaps.
        radius = math.max(1, math.min(fillHeight / 2, theme.SLICE_MARGIN - theme.BAR_FILL_INSET))
    end
    local cornerMask = CreateFrame("Frame", nil, bar)
    cornerMask:SetAllPoints(bar)
    cornerMask:SetFrameLevel(bar:GetFrameLevel() + theme.BAR_CORNER_MASK_LEVEL)
    if cornerMask.SetClipsChildren then
        cornerMask:SetClipsChildren(true)
    end
    if cut and theme.AddCutFillErase and theme.AddGatedCutCorner then
        local erase = theme.AddCutFillErase(cornerMask, root, theme.COLOR_BAR_TRACK)
        if erase then
            local midWedge
            if not bottomOnly then
                local okGate, gate = pcall(theme.AddGatedCutCorner, cornerMask, bar, theme.COLOR_BAR_TRACK, radius)
                if okGate then
                    midWedge = gate or nil
                elseif not gatedWedgeWarned then
                    gatedWedgeWarned = true
                    FS.LogDegradeOnce("plate_gated_wedge",
                        "|cffff4488Forever STUwave|r: nameplate mid-plate wedge failed to build, nameplates use the corner quads")
                end
            end
            if bottomOnly or midWedge then
                bar.fsFillErase = erase
                bar.fsFillCorners = nil
                bar.fsFillBottomOnly = bottomOnly
                root.fsMidWedge = midWedge or root.fsMidWedge
                return cornerMask
            end
            -- The root erase without the mid-plate wedge, or the wedge without the erase, is worse
            -- than neither (a lone root erase under unit-sized quads is the overshoot again): drop
            -- the half that got built and take the quads.
            erase.texture:Hide()
            erase.frame:Hide()
        end
    end
    local fillCorners = theme.AddFillCorners(cornerMask, bar, theme.COLOR_BAR_TRACK, radius)
    if not cut then
        theme.AddLeadingEdgeCorners(cornerMask, bar, theme.COLOR_BAR_TRACK, radius)
    end
    bar.fsFillErase = nil
    bar.fsFillCorners = fillCorners
    bar.fsFillBottomOnly = bottomOnly
    if cut and bottomOnly and type(fillCorners) == "table" and type(fillCorners.quads) == "table" then
        for _, quad in ipairs(fillCorners.quads) do
            if quad.fsCutCorner == "TOPLEFT" then quad:Hide() end
        end
    end
    return cornerMask
end

-- The plate's pixel size in its own units: PixelUtil's factor over the frame's effective scale
-- (ChevronCastBar's rule). Used only by /fsplate now, to read back the stroke's size on screen.
-- Returns the pixel size in the plate's units (factor / effective scale), or nil when either
-- answer is missing, secret or not a positive number.
local function PlatePixelSize(root)
    local factor = PixelUtil and PixelUtil.GetPixelToUIUnitFactor and PixelUtil.GetPixelToUIUnitFactor()
    local okScale, eff = pcall(root.GetEffectiveScale, root)
    if okScale and type(factor) == "number" and type(eff) == "number"
        and not FS.IsSecret(factor) and not FS.IsSecret(eff) and factor > 0 and eff > 0 then
        return factor / eff, factor, eff
    end
    return nil
end

-- The sizer (root.fsSizer, see CreatePlateFrame) decides whether the plate grows a power
-- strip, and the health bar's mid-plate wedge (root.fsMidWedge, AddRoundedFillMask) must be
-- open exactly while it does. Both therefore take the SAME value, so the engine decides for
-- both and Lua never reads the (secret) power max. ResetPlateGrowth closes both with a plain 0.
-- SetPlateGrowth hands over the raw max (or 1, the "reserve the strip" fallback) and answers
-- whether the sizer accepted it; each setter is pcall'd, a secret may be refused by either.
-- Without SetReverseFill (root.fsSizerAnchor is the sizer frame itself, see CreatePlateFrame) the
-- plate is ALWAYS grown, so the health bar's bottom-right is always mid-plate and the wedge is
-- pinned open at 1 on both paths instead of mirroring the sizer.
local function MidWedgeValue(root, value)
    if root.fsSizerAnchor == root.fsSizer then return 1 end
    return value
end
local function ResetPlateGrowth(root)
    root.fsSizer:SetValue(0)
    if root.fsMidWedge then root.fsMidWedge:SetValue(MidWedgeValue(root, 0)) end
end
local function SetPlateGrowth(root, value)
    local ok = pcall(root.fsSizer.SetValue, root.fsSizer, value)
    local wedge = root.fsMidWedge
    if wedge then pcall(wedge.SetValue, wedge, MidWedgeValue(root, value)) end
    return ok
end

-- The erase (the root-sized nine-slice wedges, or the fallback quads) sits ABOVE the plate's
-- border (it is a child of the bars), and the 1px-inset fill rect overlaps the diagonal stroke,
-- so the track colour would paint a dark gap over it. Re-host the SAME border texture
-- (root.fsBorder, so the retint in UpdateGlowState still reaches it) on a
-- frame above both masks. Region:SetParent keeps the root anchors. Pcall'd
-- like every engine call here; a refusal just leaves the stroke where it was.
-- LogDegradeOnce does not dedupe by key, so latch here.
local strokeRaiseWarned = false
local function RaisePlateStroke(root)
    local theme = FS.Theme
    if theme.CHROME_CORNERS ~= "cut" or not root.fsBorder then return end
    local strokeHost = CreateFrame("Frame", nil, root)
    strokeHost:SetAllPoints(root)
    local level = math.max(root.healthBar:GetFrameLevel(), root.powerBar:GetFrameLevel())
        + theme.BAR_CORNER_MASK_LEVEL + 1
    strokeHost:SetFrameLevel(level)
    if not pcall(root.fsBorder.SetParent, root.fsBorder, strokeHost) and not strokeRaiseWarned then
        strokeRaiseWarned = true
        FS.LogDegradeOnce("nameplate_stroke_reparent",
            "|cffff4488Forever STUwave|r: nameplate stroke re-host refused, the plate border may sit under the corner masks")
    end
end

-- Root anchoring, shared by every acquire (a pooled root changes plate, and
-- ClearAllPoints wipes both of its anchors). TOP-anchored, not CENTER: a
-- CENTER anchor would move root's top whenever its height changes, so the
-- power strip appearing would jog the health bar and name. Offset up by half
-- the BASE height so TOP lands exactly where CENTER used to at base height.
-- The BOTTOM is derived, not set: it follows the hidden "sizer" StatusBar
-- built in CreatePlateFrame, so root's height tracks the unit's power pool
-- without Lua ever reading the secret max. The sizer hangs off the PLATE (its
-- TOP at root's base bottom), never off root, so root -> sizer texture ->
-- sizer -> plate has no anchor cycle. With the power bar height at 0 there is no strip to grow by: the BOTTOM then sits
-- at the fixed base height under the plate, and the sizer decides nothing.
local function AnchorPlateRoot(root, plate)
    root:ClearAllPoints()
    root.fsSizer:ClearAllPoints()
    root.fsSizer:SetPoint("TOP", plate, "CENTER", 0, -root.baseHeight / 2)
    root:SetPoint("TOP", plate, "CENTER", 0, root.baseHeight / 2)
    if root.powerOff then
        root:SetPoint("BOTTOM", plate, "CENTER", 0, -root.baseHeight / 2)
    else
        root:SetPoint("BOTTOM", root.fsSizerAnchor, "BOTTOM")
    end
end

-- Lays one plate frame out for the settings in use (width, bar heights, name size, the target mark's height): on a frame
-- that has a plate it also anchors again, since the base height moves the anchors. Only this file's own frames and
-- textures are touched, so it is safe in combat. The fills, text and parts are left to the Update functions.
function Plates.Layout(root)
    local S = Plates.S
    local rootWidth, baseHeight, fillWidth, fillHeight = Plates.Dims()
    root.baseHeight = baseHeight
    root.powerOff = S.mpH <= 0
    root:SetWidth(rootWidth)
    root.healthBar:SetSize(fillWidth, fillHeight)
    root.fsSizer:SetSize(1, S.mpH + POWER_BAR_GAP)
    root.powerBar:SetSize(fillWidth, math.max(1, S.mpH))
    if root.powerOff then
        root.powerBar:Hide()
        ResetPlateGrowth(root)
    end
    root.castBar:SetHeight(math.max(1, S.castH))
    if root.fsNameSize ~= S.nameSize then
        root.fsNameSize = S.nameSize
        ApplyFont(root.nameText, S.nameSize)
        local mark = root.targetMark[2]
        mark:ClearAllPoints()
        mark:SetPoint("BOTTOM", root.healthBar, "TOP", 0, Plates.TargetMarkY(S.nameSize))
    end
    if root.fsPlate and root.unit then AnchorPlateRoot(root, root.fsPlate) end
end

-- Once-per-session latches for the two sizer degrade logs (LogDegradeOnce does
-- not dedupe by key, so each caller latches its own boolean).
local sizerSetValueWarned = false
local sizerNoReverseWarned = false

-- Fallback aura dots: a pool of AURA_ICON_MAX icons at the RIGHT end of the
-- name row. Anchored off healthBar's own fixed TOPRIGHT corner -- NOT
-- nameText's variable width, which grows/shrinks with the unit's name --
-- at the same vertical level nameText's own anchor above uses (the
-- identical +2 y-offset off healthBar's TOP edge). Icon 1 sits at the
-- right end; 2..5 grow leftward off the previous icon's own LEFT edge.
-- Built once per POOLED frame like raidMarker/questIcon, never per-acquire;
-- ReleaseFrame hides all AURA_ICON_MAX of them. Fallback row only (no aura
-- container template, or the container path was given up); otherwise the
-- plate's AuraContainer (AttachAuraContainer) is the row and root.auraIcons
-- stays nil. Idempotent.
local function EnsureAuraIcons(root)
    if root.auraIcons then return end
    local icons = {}
    local prevAuraIcon
    for i = 1, AURA_ICON_MAX do
        local auraIcon = CreateAuraIcon(root)
        if i == 1 then
            auraIcon:SetPoint("BOTTOMRIGHT", root.healthBar, "TOPRIGHT", 0, AURA_ROW_Y)
        else
            auraIcon:SetPoint("RIGHT", prevAuraIcon, "LEFT", -AURA_ICON_GAP, 0)
        end
        icons[i] = auraIcon
        prevAuraIcon = auraIcon
    end
    root.auraIcons = icons
end

local function CreatePlateFrame()
    local root = CreatePlateRootFrame()
    -- Inset the fill from the root so the rounded chrome's border/glow has
    -- somewhere to show: a flush child StatusBar would composite above
    -- root's own regions and hide it (see Theme.lua's pill-bar pattern note).
    local inset = FS.Theme.BAR_FILL_INSET
    local S = Plates.S
    local rootWidth, baseHeight, fillWidth, fillHeight = Plates.Dims()
    -- baseHeight is the collapsed (no power bar) height, used for the anchor
    -- math in AnchorPlateRoot. Root's real height comes from its TOP and BOTTOM
    -- anchors (only the width is set here): UpdatePower feeds the unit's power
    -- max into the sizer below, which grows root by the power bar height +
    -- POWER_BAR_GAP when the unit has a power pool and leaves it at baseHeight
    -- when it has none (a no-mana NPC reports power type mana with max 0).
    root.baseHeight = baseHeight
    root.powerOff = S.mpH <= 0
    root:SetWidth(rootWidth)
    root:SetFrameStrata("LOW")
    ApplyBackdrop(root)

    -- Sizer: an invisible VERTICAL StatusBar whose fill only exists so the
    -- engine can turn the SECRET power max into layout. UpdatePower does
    -- sizer:SetValue(UnitPowerMax(...)), which clamps into 0..1: max 0 (no
    -- power pool) is empty, any real pool is full. Lua never sees the number.
    -- It is the power bar height + POWER_BAR_GAP tall with its TOP at root's base
    -- bottom (AnchorPlateRoot) and fills TOP-DOWN (SetReverseFill), so the
    -- fill texture's BOTTOM sits at the base bottom when empty and one strip
    -- lower when full. Root's BOTTOM anchors to that texture BOTTOM: base
    -- height at value 0, base + strip at value 1. A rect at exactly value 0 is
    -- not guaranteed for this vertical reverse-fill bar, which is why the range
    -- floor below is -0.001: it keeps a sub-pixel nonzero fill when empty.
    -- Without SetReverseFill the fill would grow bottom-up and invert the
    -- result (a manaless plate would grow), so root BOTTOM then anchors to the
    -- sizer FRAME's bottom instead: always grown, the pre-sizer behavior.
    local sizer = CreateFrame("StatusBar", nil, root)
    sizer:SetOrientation("VERTICAL")
    sizer:SetSize(1, S.mpH + POWER_BAR_GAP)
    sizer:SetStatusBarTexture(FS.Theme.FLAT_TEXTURE)
    sizer:GetStatusBarTexture():SetVertexColor(0, 0, 0, 0)
    sizer:SetAlpha(0)
    -- Lower bound is a hair below 0 so an empty pool (max 0, or the SetValue(0)
    -- resets) still leaves the fill a sub-pixel nonzero height: the texture
    -- never has zero size, so the BOTTOM anchor always resolves. Real pools
    -- (max >= 1) clamp to full, so they are unaffected.
    sizer:SetMinMaxValues(-0.001, 1)
    sizer:SetValue(0)
    root.fsSizer = sizer
    if type(sizer.SetReverseFill) == "function" and pcall(sizer.SetReverseFill, sizer, true) then
        root.fsSizerAnchor = sizer:GetStatusBarTexture()
    else
        root.fsSizerAnchor = sizer
        if not sizerNoReverseWarned then
            sizerNoReverseWarned = true
            FS.LogDegradeOnce("plate_sizer_noreverse",
                "|cffff4488Forever STUwave|r: StatusBar:SetReverseFill unavailable, nameplates always reserve the power strip")
        end
    end

    local healthBar = CreateFrame("StatusBar", nil, root)
    healthBar:SetSize(fillWidth, fillHeight)
    healthBar:SetPoint("TOPLEFT", root, "TOPLEFT", inset, -inset)
    healthBar:SetStatusBarTexture("Interface\\TargetingFrame\\UI-StatusBar")
    healthBar:SetMinMaxValues(0, 1)
    healthBar:SetValue(1)
    root.healthBar = healthBar
    root.barTexture = healthBar:GetStatusBarTexture()
    ApplyDefaultFill(root)

    -- Pulsing leading-edge caret, shared with UnitFrames/PartyFrames' health
    -- bars (FrameHelpers.lua) -- a 3px colored line (health green, via the
    -- FS.Theme.COLOR_CARET_HEALTH color argument this call passes) with a
    -- gentle alpha pulse. CreatePlateFrame only runs when the pool is empty (see
    -- AcquireFrame), so this builds the caret once per POOLED frame, not
    -- once per acquire. Safe to read FS.FrameHelpers/FS.Theme here despite
    -- this file loading first in the .toc: this function only ever runs at
    -- runtime (from NAME_PLATE_UNIT_ADDED), by which point every file has
    -- loaded. No power bar on nameplates anyway, so there's only ever the
    -- one caret to build.
    healthBar.caret = FS.FrameHelpers.CreateCaret(healthBar, FS.Theme.COLOR_CARET_HEALTH)

    -- Rounds the fill at both ends at every fill level: static erase quads for
    -- the left corners plus engine-anchored ones that follow the fill's right
    -- edge. The radius is capped concentric with the chrome inside the helper.
    AddRoundedFillMask(root, healthBar, fillHeight)

    -- Power strip: hidden until UpdatePower resolves the unit's power type.
    -- Full health-bar width, directly below it inside the plate chrome.
    -- Flat fill, colored by power type (mana/rage/energy, see
    -- GetPowerTypeColors/ApplyPowerFillColor) -- unlike the health bar there
    -- is no reaction/tap-denied recolor here, only the power-type color.
    -- Painted mana-cyan here as the initial placeholder, same reasoning as
    -- ApplyDefaultFill's health placeholder: UpdatePower repaints it via
    -- ApplyPowerFillColor as soon as the frame acquires a unit, so this is
    -- never seen mid-fight.
    local powerBar = CreateFrame("StatusBar", nil, root)
    powerBar:SetSize(fillWidth, math.max(1, S.mpH))
    powerBar:SetPoint("TOPLEFT", healthBar, "BOTTOMLEFT", 0, -POWER_BAR_GAP)
    powerBar:SetStatusBarTexture("Interface\\TargetingFrame\\UI-StatusBar")
    powerBar:SetMinMaxValues(0, 1)
    powerBar:SetValue(1)
    powerBar:GetStatusBarTexture():SetVertexColor(unpack(FS.Theme.COLOR_POWER))
    powerBar:Hide()
    root.powerBar = powerBar

    powerBar.caret = FS.FrameHelpers.CreateCaret(powerBar, FS.Theme.COLOR_CARET_POWER)

    AddRoundedFillMask(root, powerBar, math.max(1, S.mpH), true)
    RaisePlateStroke(root)

    -- Health text and the threat text field (Plates.SetTextProvider), inside the health bar on a frame above the bar's
    -- masks and the plate's stroke so nothing draws over the letters. Both start hidden; Plates.UpdateHpText and
    -- Plates.UpdateThreatText show them.
    local textHost = CreateFrame("Frame", nil, root)
    textHost:SetAllPoints(healthBar)
    textHost:SetFrameLevel(math.max(healthBar:GetFrameLevel(), powerBar:GetFrameLevel())
        + FS.Theme.BAR_CORNER_MASK_LEVEL + 2)
    local hpText = textHost:CreateFontString(nil, "OVERLAY")
    ApplyFont(hpText, Plates.GEOMETRY.HP_TEXT_SIZE)
    hpText:SetTextColor(unpack(COLOR_TEXT))
    hpText:SetPoint("CENTER", healthBar, "CENTER", 0, 0)
    hpText:Hide()
    root.hpText = hpText
    local threatText = textHost:CreateFontString(nil, "OVERLAY")
    ApplyFont(threatText, Plates.GEOMETRY.THREAT_TEXT_SIZE)
    threatText:SetTextColor(unpack(COLOR_TEXT))
    threatText:SetJustifyH("RIGHT")
    threatText:SetPoint("RIGHT", healthBar, "RIGHT", -3, 0)
    threatText:Hide()
    root.threatText = threatText

    local nameText = root:CreateFontString(nil, "OVERLAY")
    ApplyFont(nameText, S.nameSize)
    nameText:SetTextColor(unpack(COLOR_TEXT))
    -- Left-aligned off the health bar's own LEFT edge (the player's ask), not
    -- centered -- a long name then grows rightward instead of shifting the
    -- whole label off-center over the bar.
    nameText:SetPoint("BOTTOMLEFT", healthBar, "TOPLEFT", 0, 2)
    nameText:SetJustifyH("LEFT")
    root.nameText = nameText
    root.fsNameSize = S.nameSize

    -- Raid target marker: centered above the name (locked design spec). Built
    -- here, AFTER nameText exists, so it can anchor off it -- anchoring to the
    -- name rather than root/healthBar means it tracks the name label's own
    -- position (which is itself left-aligned off healthBar). Hidden until
    -- UpdateRaidMarker resolves a live index.
    local raidMarker = root:CreateTexture(nil, "OVERLAY")
    raidMarker:SetSize(RAID_MARKER_SIZE, RAID_MARKER_SIZE)
    raidMarker:SetPoint("BOTTOM", nameText, "TOP", 0, RAID_MARKER_GAP)
    raidMarker:SetTexture("Interface\\TargetingFrame\\UI-RaidTargetingIcons")
    raidMarker:Hide()
    root.raidMarker = raidMarker

    -- Quest objective indicator: a small "!" anchored off nameText's own LEFT
    -- edge (not root's) -- nameText auto-sizes around a single-point anchor, so
    -- anchoring here tracks it correctly regardless of name length. Hidden until
    -- UpdateQuestIcon resolves the unit's quest relevance.
    -- Our own "!" in the plate font, amber (2026-10-21 decision: a "!" next to the existing plates, no new glyph design).
    local questIcon = root:CreateFontString(nil, "OVERLAY")
    ApplyFont(questIcon, QUEST_ICON_SIZE)
    questIcon:SetPoint("RIGHT", nameText, "LEFT", -QUEST_ICON_GAP, 0)
    questIcon:SetTextColor(COLOR_QUEST_AMBER[1], COLOR_QUEST_AMBER[2], COLOR_QUEST_AMBER[3], COLOR_QUEST_AMBER[4] or 1)
    questIcon:SetText("!")
    questIcon:Hide()
    root.questIcon = questIcon

    -- Target Mark: three flat blocks centered on the health bar, Plates.TargetMarkY above it, on their own child
    -- frame. Built hidden for every pooled plate; UpdateTargetMark shows the frame on the target plate only, and
    -- only while the setting is on. The frame ignores its parents' alpha (feature-detected) and sits well above
    -- the plate's bars and aura container, so nothing dims, tints or covers the blocks.
    local markHost = CreateFrame("Frame", nil, root)
    if type(markHost.SetFrameStrata) == "function" then pcall(markHost.SetFrameStrata, markHost, TARGET_MARK_STRATA) end
    if type(markHost.SetFixedFrameStrata) == "function" then pcall(markHost.SetFixedFrameStrata, markHost, true) end
    markHost:SetFrameLevel(root:GetFrameLevel() + TARGET_MARK_LEVEL_BOOST)
    if type(markHost.SetIgnoreParentAlpha) == "function" then markHost:SetIgnoreParentAlpha(true) end
    markHost:Hide()
    local targetMark = {}
    for i, rgb in ipairs(TARGET_MARK_COLORS) do
        local block = markHost:CreateTexture(nil, "OVERLAY", nil, TARGET_MARK_SUBLEVEL)
        block:SetSize(TARGET_MARK_BLOCK_W, TARGET_MARK_BLOCK_H)
        block:SetColorTexture(rgb[1], rgb[2], rgb[3], 1)
        if type(block.SetIgnoreParentAlpha) == "function" then block:SetIgnoreParentAlpha(true) end
        targetMark[i] = block
    end
    targetMark[2]:SetPoint("BOTTOM", healthBar, "TOP", 0, Plates.TargetMarkY(S.nameSize))
    targetMark[1]:SetPoint("BOTTOMRIGHT", targetMark[2], "BOTTOMLEFT", 0, 0)
    targetMark[3]:SetPoint("BOTTOMLEFT", targetMark[2], "BOTTOMRIGHT", 0, 0)
    root.targetMark = targetMark
    root.targetMarkHost = markHost
    root.targetMarkShown = false

    -- Target chevrons: built by TARGET_BRACKET.Update the first time this plate is the target.
    root.targetBracketLevel = AURA_LEVEL_BOOST + 1

    -- Fallback aura dots (EnsureAuraIcons): only without the container path. A
    -- plate built before the container path was given up gets its row lazily.
    if not AuraContainersActive() then EnsureAuraIcons(root) end

    -- Cast bar: seated BELOW root, OUTSIDE the nine-slice chrome, so
    -- showing/hiding or resizing it (it never resizes) can't touch root's own
    -- height the way the mana bar above deliberately does. Anchored off
    -- root's own edges (not healthBar's) inset by `inset` on each side so its
    -- width matches healthBar exactly despite anchoring to the wider root.
    -- Flat track/border chrome (AddCastBarChrome), not nine-sliced and not a
    -- pill bar -- this frame has no shell to round against. The gap clamps up
    -- to Theme.SLICE_GLOW_PAD (read at runtime, this file loads before Theme)
    -- so the plate's own outer glow, which extends past root by that much,
    -- can't bleed onto the cast bar.
    local castBarGap = math.max(CAST_BAR_GAP, FS.Theme.SLICE_GLOW_PAD)
    local castBar = CreateFrame("StatusBar", nil, root)
    castBar:SetPoint("TOPLEFT", root, "BOTTOMLEFT", inset, -castBarGap)
    castBar:SetPoint("TOPRIGHT", root, "BOTTOMRIGHT", -inset, -castBarGap)
    castBar:SetHeight(math.max(1, S.castH))
    castBar:SetStatusBarTexture(FS.Theme.FLAT_TEXTURE)
    castBar:SetStatusBarColor(FS.Theme.COLOR_CAST_INTERRUPTIBLE[1], FS.Theme.COLOR_CAST_INTERRUPTIBLE[2],
        FS.Theme.COLOR_CAST_INTERRUPTIBLE[3], 1)
    castBar:SetMinMaxValues(0, 1)
    castBar:SetValue(0)
    AddCastBarChrome(castBar)
    castBar:Hide() -- shown only while a cast/channel is active, like CastBars.lua

    -- Shield overlay: tints over the fill to signal "can't interrupt this",
    -- alpha 0 (invisible) until a cast actually seeds/flips that state. Inset
    -- 1px from castBar's own edges so it never paints over AddCastBarChrome's
    -- hairline border when shown.
    local shield = castBar:CreateTexture(nil, "OVERLAY", nil, 1)
    shield:SetPoint("TOPLEFT", castBar, "TOPLEFT", 1, -1)
    shield:SetPoint("BOTTOMRIGHT", castBar, "BOTTOMRIGHT", -1, 1)
    shield:SetColorTexture(1, 1, 1, 1)
    shield:SetVertexColor(FS.Theme.COLOR_CAST_NO_INTERRUPT[1], FS.Theme.COLOR_CAST_NO_INTERRUPT[2],
        FS.Theme.COLOR_CAST_NO_INTERRUPT[3], 1)
    shield:SetAlpha(0)
    castBar.shield = shield

    local castNameText = castBar:CreateFontString(nil, "OVERLAY")
    ApplyFont(castNameText, CAST_NAME_FONT_SIZE)
    castNameText:SetTextColor(unpack(COLOR_TEXT))
    castNameText:SetJustifyH("LEFT")
    castNameText:SetPoint("LEFT", castBar, "LEFT", 2, 0)
    castNameText:SetPoint("RIGHT", castBar, "RIGHT", -2, 0)
    castBar.nameText = castNameText

    root.castBar = castBar

    return root
end

-------------------------------------------------------------------------------
-- Aura containers (one AuraContainer per plate)
-------------------------------------------------------------------------------
-- The engine reads the auras and builds the icons, so no aura data ever enters
-- addon Lua and the row works in combat, where every addon aura read is refused
-- or returns secrets. Modelled on Plater_Auras.lua (createAuraContainers,
-- initAuraFrame, CreateOrUpdateAuraContainers) and FSCheck.lua's BuildContainer.
-- What was actually run on this client (WoW Forever 1.60.1): FSCheck built its
-- container OUT of combat, and only SetUnit, SetEnabled(true), Show and a retarget
-- ran in combat. UNVERIFIED in game: nameplate unit tokens, creating a container
-- in combat, and SetParent / ClearAllPoints / SetPoint / SetFrameLevel on one.
--
--  * Both groups are added ONCE, when the container is built, never retinted or
--    re-filtered afterwards: each group's border colour is baked into its
--    initializeFrame.
--  * initializeFrame runs when the engine builds a button, before it turns
--    restricted. Everything is set up there, each step pcall'd on its own, mouse
--    off first.
--  * Containers are pooled apart from the plate frames, built out of combat
--    (TopUpAuraPool) and handed out by NAME_PLATE_UNIT_ADDED. A plate with no
--    container is retried when combat ends (RetryBareAuraPlates), and has no
--    row until then (WarnAuraContainer logs it once).
--  * AuraContainer:SetUnit does nothing when the token is unchanged, and a
--    pooled container keeps the token it last had (fsUnit), so a plate that
--    reuses the same token skips SetUnit; SetEnabled(true) and Show rebuild the
--    auras on their own (Blizzard_AuraContainer.lua: SetEnabled on a change and
--    OnShow_Intrinsic both call UpdateAllAuras). A container still enabled and
--    shown when it is handed out is rescanned by hand.
--  * A build that fails after CreateFrame keeps its frame in `brokenContainers`
--    (a frame cannot be destroyed) and is never pooled. AURA_BUILD_FAIL_LIMIT
--    consecutive failures give the container path up for the session: the
--    fallback custom row (EnsureAuraIcons) takes over, and logs once. So do
--    AURA_BUILD_FAIL_LIMIT consecutive out-of-combat attach failures
--    (auraAttachFailures; a lockdown refusal is not a fault: it neither counts
--    nor resets the count, only a successful attach resets it).

local auraPool = {}
local auraPoolTopUpPending = false
-- Frames whose build or attach failed. Never pooled, never handed out.
local brokenContainers = {}
local auraBuildFailures = 0
-- Consecutive out-of-combat attach failures (a real SetParent or SetUnit fault).
-- A failure in combat never counts and never resets the count; only a successful
-- attach does. The AURA_BUILD_FAIL_LIMIT-th consecutive out-of-combat attach
-- failure gives up.
local auraAttachFailures = 0
-- An attach was refused in this fight: do not build more containers until the
-- fight ends, or every plate add would leave another one behind.
local auraAttachRefusedInCombat = false
-- LogDegradeOnce does not dedupe, so this file latches its own warnings.
local auraContainerWarned = false
local auraGiveUpWarned = false
-- Set after eventFrame exists (end of file): starts the fallback row's UNIT_AURA.
local EngageAuraFallback

-- InCombatLockdown, fail closed: a throwing check reads as "in combat".
local function InCombatSafe()
    local ok, inCombat = pcall(InCombatLockdown)
    return not ok or inCombat and true or false
end

local function WarnAuraContainer(err)
    if auraContainerWarned then return end
    auraContainerWarned = true
    FS.LogDegradeOnce("plate_aura_container",
        "|cffff4488Forever STUwave|r: nameplate aura container unavailable, some plates have no debuff row ("
        .. tostring(err) .. ")")
end

-- Gives the container path up for the session and moves every plate to the
-- fallback custom row (out of combat reads only).
local function GiveUpAuraContainers(err)
    if auraContainersGaveUp then return end
    auraContainersGaveUp = true
    if not auraGiveUpWarned then
        auraGiveUpWarned = true
        FS.LogDegradeOnce("plate_aura_container_giveup",
            "|cffff4488Forever STUwave|r: nameplate aura container failed " .. AURA_BUILD_FAIL_LIMIT
            .. " times, using the fallback debuff row (out of combat only) (" .. tostring(err) .. ")")
    end
    if EngageAuraFallback then EngageAuraFallback() end
end

-- obj:method(...) when the method exists, any error swallowed. True unless the
-- method existed and threw (a missing method is not a failure), so one refusing
-- setter never stops the next call.
local function Quiet(obj, method, ...)
    local okGet, fn = pcall(function() return obj[method] end)
    if okGet and type(fn) == "function" then return (pcall(fn, obj, ...)) end
    return true
end

-- Flat 1px border for when Theme.SkinButton does not work on an aura button.
local function AddSimpleAuraBorder(button, color)
    local r, g, b, a = color[1], color[2], color[3], color[4] or 1
    local function edge(p1, p2, w, h)
        local t = button:CreateTexture(nil, "OVERLAY")
        t:SetColorTexture(r, g, b, a)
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

-- initializeFrame body. `getColor` returns the group's border colour table.
local function InitAuraButton(button, getColor)
    -- First, before the button can turn restricted: the icons must never take
    -- clicks or show tooltips in a fight (Plater_Auras.lua does the same).
    Quiet(button, "SetMouseMotionEnabled", false)
    Quiet(button, "SetMouseClickEnabled", false)
    Quiet(button, "SetHideTooltipInCombat", true)

    pcall(function()
        local icon = button:CreateTexture(nil, "ARTWORK")
        icon:SetAllPoints(button)
        button:SetIcon(icon)
    end)

    -- Sweep only: the countdown numbers are the duration text below. Inset 1px so
    -- the sweep does not tint the border ring.
    local cooldown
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

    pcall(function()
        local text = (cooldown or button):CreateFontString(nil, "OVERLAY")
        ApplyFont(text, AURA_COUNTDOWN_SIZE)
        text:SetPoint("CENTER", button, "CENTER", 0, 0)
        button:SetDurationText(text, {})
    end)

    -- Stack count on its own host one level above the Cooldown, so the sweep and
    -- the duration text never cover it.
    local count
    pcall(function()
        local host = CreateFrame("Frame", nil, button)
        host:SetAllPoints(button)
        Quiet(host, "EnableMouse", false)
        host:SetFrameLevel((cooldown and cooldown:GetFrameLevel() or button:GetFrameLevel()) + 1)
        count = host:CreateFontString(nil, "OVERLAY")
        count:SetPoint("BOTTOMRIGHT", button, "BOTTOMRIGHT", -1, 1)
        ApplyFont(count, AURA_COUNTDOWN_SIZE)
        button:SetApplicationCount(count)
    end)

    local okColor, color = pcall(getColor)
    if okColor and type(color) == "table" then
        -- The engine-built button is not sized yet (SetSize is last, below), so SkinButton
        -- cannot read a height; hand it the 18px icon chamfer instead of its c = 6 fallback.
        local skinOpts = { count = count, borderColor = color, chamfer = FS.Theme.CutSizeIcon(AURA_ICON_SIZE) }
        if not pcall(FS.Theme.SkinButton, button, skinOpts) then
            pcall(AddSimpleAuraBorder, button, color)
        end
    end

    Quiet(button, "SetSize", AURA_ICON_SIZE, AURA_ICON_SIZE)
end

-- Own debuffs wear Theme.COLOR_HEALTH's pink, everyone else's COLOR_BORDER's
-- violet (D4 locked spec, deliberately NOT TargetAuras.lua's local pink).
local function OwnBorderColor() return FS.Theme.COLOR_HEALTH end
local function OtherBorderColor() return FS.Theme.COLOR_BORDER end

local function NewAuraLayout()
    return {
        elementSpacing = AURA_ICON_GAP,
        lineSpacing = AURA_ICON_GAP,
        groupLineSpacing = AURA_ICON_GAP,
        elementWidth = AURA_ICON_SIZE,
        elementHeight = AURA_ICON_SIZE,
    }
end

-- Builds one container, groups and flow included, disabled and hidden. Raises on
-- failure; callers pcall it. A frame that was created before the failure is parked
-- in brokenContainers, never lost to the garbage and never pooled.
local function CreateAuraContainer()
    local container = CreateFrame("AuraContainer", nil, UIParent, AURA_CONTAINER_TEMPLATE)
    local ok, err = pcall(function()
        container:SetSize(1, 1)
        local sortMethod = type(_G.AuraContainerSortMethod) == "table" and _G.AuraContainerSortMethod.Default or nil
        local sortDirection = type(_G.AuraContainerSortDirection) == "table"
            and _G.AuraContainerSortDirection.Normal or nil
        local function addGroup(name, filter, max, getColor)
            container:AddAuraGroup(name, filter, {
                maxFrameCount = max,
                sortMethod = sortMethod,
                sortDirection = sortDirection,
                initializeFrame = function(button) InitAuraButton(button, getColor) end,
                layout = NewAuraLayout(),
            })
        end
        addGroup(AURA_GROUP_OWN, AURA_FILTER_OWN, AURA_OWN_MAX, OwnBorderColor)
        addGroup(AURA_GROUP_OTHER, AURA_FILTER_OTHER, AURA_OTHER_MAX, OtherBorderColor)

        local flow = type(_G.AnchorUtil) == "table" and _G.AnchorUtil.FlowDirection or nil
        container:SetFlowLayoutAnchorPoint("BOTTOMRIGHT")
        container:SetFlowLayoutGrowthDirection((flow and flow.Left) or AURA_FLOW_LEFT, (flow and flow.Up) or AURA_FLOW_UP)
        Quiet(container, "SetFlowLayoutMaximumLineSize", AURA_ROW_LINE_SIZE)
        container:SetEnabled(false)
        container:Hide()
    end)
    if not ok then
        Quiet(container, "SetEnabled", false)
        Quiet(container, "Hide")
        brokenContainers[#brokenContainers + 1] = container
        error(err, 0)
    end
    return container
end

-- One build attempt, counted: a success clears the failure count, the
-- AURA_BUILD_FAIL_LIMIT-th consecutive build failure gives the container path up. Returns
-- the container, or nil after a failure.
local function BuildAuraContainer()
    if auraContainersGaveUp then return nil end
    local ok, result = pcall(CreateAuraContainer)
    if ok then
        auraBuildFailures = 0
        return result
    end
    auraBuildFailures = auraBuildFailures + 1
    WarnAuraContainer(result)
    if auraBuildFailures >= AURA_BUILD_FAIL_LIMIT then GiveUpAuraContainers(result) end
    return nil
end

-- Out of combat only, AURA_POOL_BATCH containers per step (the rest follow on a
-- zero-delay timer), until AURA_POOL_TARGET idle ones are waiting. Runs from
-- PLAYER_ENTERING_WORLD and PLAYER_REGEN_ENABLED.
local function TopUpAuraPool()
    if not AuraContainersActive() or InCombatSafe() then return end
    local batched = type(C_Timer) == "table" and type(C_Timer.After) == "function"
    local made = 0
    while #auraPool < AURA_POOL_TARGET do
        if batched and made >= AURA_POOL_BATCH then
            if not auraPoolTopUpPending then
                auraPoolTopUpPending = true
                C_Timer.After(0, function()
                    auraPoolTopUpPending = false
                    TopUpAuraPool()
                end)
            end
            return
        end
        local container = BuildAuraContainer()
        if not container then return end
        auraPool[#auraPool + 1] = container
        made = made + 1
    end
end

-- A pooled container, else (pool empty, even in combat) a new one under pcall.
-- No new build in a fight where an attach was already refused.
local function TakeAuraContainer()
    local container = table.remove(auraPool)
    if container then return container end
    if auraAttachRefusedInCombat and InCombatSafe() then return nil end
    return BuildAuraContainer()
end

-- Every step is separate: one refusing call must not strand the container on a
-- released plate. The container keeps its unit token (fsUnit) for the next
-- AttachAuraContainer. `failed` (an attach that threw) sends it to the BACK of
-- the pool, so the next plate does not pick the same one up, and parks it in
-- brokenContainers when it has failed AURA_ATTACH_FAIL_LIMIT times.
local function ReleaseAuraContainer(root, failed)
    local container = root.auraContainer
    if not container then return end
    root.auraContainer = nil
    Quiet(container, "SetEnabled", false)
    Quiet(container, "Hide")
    Quiet(container, "ClearAllPoints")
    Quiet(container, "SetParent", nil)
    if not failed then
        auraPool[#auraPool + 1] = container
        return
    end
    container.fsAttachFails = (container.fsAttachFails or 0) + 1
    if container.fsAttachFails >= AURA_ATTACH_FAIL_LIMIT then
        brokenContainers[#brokenContainers + 1] = container
    else
        table.insert(auraPool, 1, container)
    end
end

local function AttachAuraContainer(root, unit)
    if not USE_AURA_CONTAINERS then return end
    if auraContainersGaveUp then
        EnsureAuraIcons(root)
        return
    end
    local container = TakeAuraContainer()
    -- nil: no container this time. A build failure that gave the path up has
    -- already moved this plate (already in framesByUnit) to the fallback row.
    if not container then return end
    root.auraContainer = container
    local okLive, enabled, shown = pcall(function() return container:IsEnabled(), container:IsShown() end)
    local wasLive = okLive and enabled == true and shown == true
    local ok, err = pcall(function()
        container:SetParent(root)
        container:ClearAllPoints()
        container:SetPoint("BOTTOMRIGHT", root.healthBar, "TOPRIGHT", 0, AURA_ROW_Y)
        Quiet(container, "SetFrameLevel", root:GetFrameLevel() + AURA_LEVEL_BOOST)
        container:SetEnabled(true)
        if container.fsUnit ~= unit then
            container:SetUnit(unit)
            container.fsUnit = unit
        elseif wasLive then
            -- SetUnit is a no-op for an unchanged token and SetEnabled/Show did
            -- nothing on a container that was already live: re-scan by hand.
            Quiet(container, "UpdateAllAuras")
        end
        container:Show()
    end)
    if ok then
        container.fsAttachFails = nil
        auraAttachFailures = 0
    else
        container.fsUnit = nil
        local inCombat = InCombatSafe()
        if inCombat then
            auraAttachRefusedInCombat = true
        else
            auraAttachFailures = auraAttachFailures + 1
        end
        ReleaseAuraContainer(root, true)
        WarnAuraContainer(err)
        -- A fault that persists out of combat would burn a container per attempt
        -- for the whole session: after AURA_BUILD_FAIL_LIMIT consecutive
        -- out-of-combat attach failures, give up.
        if auraAttachFailures >= AURA_BUILD_FAIL_LIMIT then GiveUpAuraContainers(err) end
    end
end

-- PLAYER_REGEN_ENABLED: every live plate that was refused a container in the
-- fight (no container, no fallback row) gets one more attach. The same counters
-- apply: a failure out of combat counts toward the give-up limit, and once the
-- path is given up (the plates already hold the fallback row) nothing is tried.
-- The in-loop `if not AuraContainersActive() then return end` guard and the
-- `not root.auraIcons` check are defensive and cheap: after a give-up, every
-- bare plate already has a fallback row, and AttachAuraContainer self-guards.
-- They only avoid wasted iterations, not load-bearing.
local function RetryBareAuraPlates()
    for unit, root in pairs(FS.framesByUnit) do
        if not AuraContainersActive() then return end
        if not root.auraContainer and not root.auraIcons then
            AttachAuraContainer(root, unit)
        end
    end
end

-------------------------------------------------------------------------------
-- Questie plate icons
-------------------------------------------------------------------------------

-- Questie draws its own quest icon on a plate (QuestieNameplate.lua, GetFrame): an unnamed plain Frame at HIGH strata and
-- frame level 10 with an `Icon` texture child, parented to the PLATE (not to Blizzard's UnitFrame) and anchored LEFT of the
-- plate at its nameplateX / nameplateY (default -17, -7) with no ClearAllPoints. It pools those frames and reuses one on
-- another plate (SetParent, then SetPoint LEFT again), and RedrawIcons re-anchors and resizes them. Our health bar is
-- centred on the plate, so that default spot is over the bar's left end.
--
-- While Questie draws plate icons (QuestieDrawsPlateIcons) its icon is seated just left of our name text, centred on it,
-- and our own "!" stays hidden (UpdateQuestIcon). Each Questie frame found on a plate that carries one of our roots is
-- hooked once (SetPoint, SetWidth, SetHeight, post-hooks with a recursion guard) so a later Questie re-anchor or resize is
-- corrected on the spot; a frame is looked for when our root is built and again one frame later, because Questie's
-- NAME_PLATE_UNIT_ADDED handler may run after ours. The seat is on whole screen pixels (gap and size, from the plate's
-- effective scale), measured again on a target change, when the engine rescales the plates. Anything we moved is handed
-- back to Questie's own anchor when our root is released or the plates are switched off, and a frame on a plate that is
-- not ours is never touched. Plain frames only, nothing secure: legal in combat. Never writes a field on Questie's frame.
-- One do-block exporting through Plates.Questie: this file sits at the parse gate's limit of file-scope locals.
do
    local Questie = Plates.Questie
    local QUESTIE_ICON_STRATA = "HIGH"
    local QUESTIE_ICON_LEVEL = 10
    -- Plate units between the plate chrome's outer glow and the icon.
    local QUESTIE_ICON_GAP = 2
    -- Questie's own defaults (QuestieOptionsDefaults.lua), for handing an icon back to it.
    local QUESTIE_DEFAULT_X, QUESTIE_DEFAULT_Y, QUESTIE_ICON_BASE_SIZE = -17, -7, 16

    local plateRoots = setmetatable({}, { __mode = "k" })       -- Blizzard plate -> our root on it
    local questieAdopted = setmetatable({}, { __mode = "k" })   -- Questie icon frame -> our root it is seated on
    local questieHooked = setmetatable({}, { __mode = "k" })    -- Questie icon frames whose setters are hooked
    local questiePlacing = false                                -- our own SetPoint/SetWidth/SetHeight, not Questie's

    -- Questie's saved settings while it is loaded, else nil. The load and profile reads are FS.QuestieCompat's
    -- (Modules/Compat/Questie.lua, loaded after this file, so looked up here at call time).
    local function QuestieProfile()
        local compat = FS.QuestieCompat
        if not (compat and type(compat.QuestieLoaded) == "function" and type(compat.Profile) == "function") then return nil end
        local okLoaded, loaded = pcall(compat.QuestieLoaded)
        if not (okLoaded and loaded) then return nil end
        local okProfile, profile = pcall(compat.Profile)
        return okProfile and type(profile) == "table" and profile or nil
    end

    -- Questie is loaded and draws icons on plates right now: its plate icons are switched on, and it is not inside an instance
    -- (QuestieNameplate:NameplateCreated draws none there on Forever). Read live, never cached: Questie's options change it
    -- with no event. Unreadable settings count as "no icons", so our own "!" is never hidden on a guess.
    local function QuestieDrawsPlateIcons()
        local profile = QuestieProfile()
        if not profile or not profile.nameplateEnabled then return false end
        local questie = _G.Questie
        if type(questie) == "table" and questie.IsForever and type(IsInInstance) == "function" then
            local ok, inInstance = pcall(IsInInstance)
            if ok and inInstance and not FS.IsSecret(inInstance) then return false end
        end
        return true
    end

    -- Questie's icon frame, by the signature above. Plain reads only; a frame that is not a plain Frame (Blizzard's UnitFrame
    -- is a Button), is named, has no `Icon` texture or sits at another strata or level is not Questie's.
    local function IsQuestieIconFrame(child)
        if type(child) ~= "table" or type(child.GetObjectType) ~= "function" then return false end
        if child:GetObjectType() ~= "Frame" or child:GetName() ~= nil then return false end
        local icon = child.Icon
        if type(icon) ~= "table" or type(icon.SetTexture) ~= "function" then return false end
        return child:GetFrameStrata() == QUESTIE_ICON_STRATA and child:GetFrameLevel() == QUESTIE_ICON_LEVEL
    end

    -- A size in plate units rounded to a whole number of screen pixels (at least one), or nil without a readable value.
    local function SnapToPixels(value, px)
        if type(value) ~= "number" or FS.IsSecret(value) then return nil end
        return math.max(1, math.floor(value / px + 0.5)) * px
    end

    -- Seats the icon just left of the name text, centred on it (above the bar, so the target chevrons beside the bar
    -- have that side to themselves), on whole pixels.
    local function SeatQuestieIcon(frame, root)
        questiePlacing = true
        pcall(function()
            local px = PlatePixelSize(root)
            local gap = QUESTIE_ICON_GAP
            if px then
                gap = SnapToPixels(gap, px)
                local w, h = SnapToPixels(frame:GetWidth(), px), SnapToPixels(frame:GetHeight(), px)
                if w and math.abs(w - frame:GetWidth()) > 1e-6 then frame:SetWidth(w) end
                if h and math.abs(h - frame:GetHeight()) > 1e-6 then frame:SetHeight(h) end
            end
            frame:ClearAllPoints()
            frame:SetPoint("RIGHT", root.nameText, "LEFT", -gap, 0)
        end)
        questiePlacing = false
    end

    -- Hands an icon back to Questie's own anchor and size (its SetPoint LEFT of the plate), clearing our anchor on our bar.
    local function RestoreQuestieIcon(frame)
        local profile = QuestieProfile()
        local x = profile and tonumber(profile.nameplateX) or QUESTIE_DEFAULT_X
        local y = profile and tonumber(profile.nameplateY) or QUESTIE_DEFAULT_Y
        local size = QUESTIE_ICON_BASE_SIZE * (profile and tonumber(profile.nameplateScale) or 1)
        questiePlacing = true
        pcall(function()
            frame:ClearAllPoints()
            frame:SetPoint("LEFT", x, y)
            frame:SetWidth(size)
            frame:SetHeight(size)
        end)
        questiePlacing = false
    end

    -- Where this icon belongs right now: on our bar when its plate carries one of our roots and Questie draws plate icons,
    -- else with Questie (when we had moved it). The one place that decides, for the scan, the hooks and the target pass.
    local function PlaceQuestieIcon(frame)
        local okParent, plate = pcall(frame.GetParent, frame)
        local root = okParent and plate and plateRoots[plate] or nil
        if root and Plates.on and QuestieDrawsPlateIcons() then
            questieAdopted[frame] = root
            SeatQuestieIcon(frame, root)
        elseif questieAdopted[frame] then
            questieAdopted[frame] = nil
            RestoreQuestieIcon(frame)
        end
    end

    local function OnQuestieIconChanged(frame)
        if not questiePlacing then PlaceQuestieIcon(frame) end
    end

    local function HookQuestieIcon(frame)
        if questieHooked[frame] then return end
        questieHooked[frame] = true
        for _, method in ipairs({ "SetPoint", "SetWidth", "SetHeight" }) do
            if type(frame[method]) == "function" then pcall(hooksecurefunc, frame, method, OnQuestieIconChanged) end
        end
    end

    -- Finds the Questie icon frames on this root's plate and seats them.
    local function AdoptQuestieIcons(root)
        local plate = root.fsPlate
        if not (plate and Plates.on and QuestieDrawsPlateIcons()) then return end
        local okKids, kids = pcall(function() return { plate:GetChildren() } end)
        if not okKids then return end
        for _, child in ipairs(kids) do
            local okIs, isIcon = pcall(IsQuestieIconFrame, child)
            if okIs and isIcon then
                HookQuestieIcon(child)
                PlaceQuestieIcon(child)
            end
        end
    end

    -- The root is going away (plate removed, or the plates are off): Questie's icons on it go back to Questie's anchor.
    local function ReleaseQuestieIcons(root)
        for frame, seatedOn in pairs(questieAdopted) do
            if seatedOn == root then
                questieAdopted[frame] = nil
                RestoreQuestieIcon(frame)
            end
        end
        if root.fsPlate then
            if plateRoots[root.fsPlate] == root then plateRoots[root.fsPlate] = nil end
            root.fsPlate = nil
        end
    end

    -- The engine rescales plates when the target changes; the seat is measured again against the new pixel size.
    local function ReseatQuestieIcons()
        for frame in pairs(questieAdopted) do PlaceQuestieIcon(frame) end
    end

    Questie.plateRoots = plateRoots
    Questie.DrawsPlateIcons = QuestieDrawsPlateIcons
    Questie.Adopt = AdoptQuestieIcons
    Questie.Release = ReleaseQuestieIcons
    Questie.Reseat = ReseatQuestieIcons
end

-------------------------------------------------------------------------------
-- Pool management
-------------------------------------------------------------------------------

local function AcquireFrame()
    local frame = table.remove(FS.freePool)
    if not frame then
        frame = CreatePlateFrame()
    end
    -- Reset the fill-color cache so the next UpdateFillColor call re-applies
    -- rather than skipping on a stale match left by the plate's PREVIOUS unit.
    frame.fillColor = nil
    -- Same reset for the power strip's fill-color cache: without this, a
    -- reacquired pooled plate could keep the PREVIOUS occupant's power color
    -- (e.g. rogue energy yellow -> warlock mana cyan keeps yellow) until a
    -- later UpdatePower call happens to resolve a DIFFERENT color.
    frame.powerFillColor = nil
    -- Same reset for the cached power-TYPE index UpdatePowerValue reads:
    -- without this, a reacquired pooled plate could feed a UNIT_POWER_UPDATE
    -- for the NEW occupant into UnitPower(unit, <previous occupant's power
    -- type>) in the gap between acquire and the new unit's own UpdatePower
    -- call.
    frame.powerType = nil
    -- UpdateName's unchanged-input cache and the dead-flag baseline are
    -- per-unit too; clearing them makes the new occupant write its own text
    -- and colour and seed its own dead state.
    frame.nameKey, frame.nameLevel, frame.nameClass, frame.namePlayerLevel = nil, nil, nil, nil
    frame.nameR, frame.nameG, frame.nameB = nil, nil, nil
    frame.dead = nil
    -- Sizer back to empty so a reused plate doesn't inherit the previous
    -- unit's height (and its mid-plate wedge closes with it); UpdatePower sets
    -- it for the new unit.
    ResetPlateGrowth(frame)
    return frame
end

local function ReleaseFrame(unit)
    local frame = FS.framesByUnit[unit]
    if not frame then return end

    -- The aura container goes back to its own pool (disabled, hidden,
    -- unparented), so it is never left on a released frame.
    ReleaseAuraContainer(frame)
    Plates.Questie.Release(frame)
    frame:Hide()
    frame:ClearAllPoints()
    frame.unit = nil
    -- Reset the power bar so a reused plate doesn't flash the previous
    -- occupant's power reading before UpdatePower resolves the new unit.
    frame.powerBar:Hide()
    frame.powerBar:SetAlpha(1)
    ResetPlateGrowth(frame)
    -- Reset target emphasis so a pooled plate doesn't carry the
    -- previous occupant's dim/highlight until its own UpdateGlowState runs.
    frame:SetAlpha(1)
    frame.fsBorder:SetVertexColor(FS.Theme.COLOR_BORDER[1], FS.Theme.COLOR_BORDER[2],
        FS.Theme.COLOR_BORDER[3], FS.Theme.COLOR_BORDER[4] or 1)
    for _, host in pairs(frame.targetBracketHosts or {}) do Plates.TARGET_BRACKET.Hide(host) end
    -- Reset the cast bar so a reused plate doesn't carry the previous
    -- occupant's cast/shield state into its next acquire.
    frame.castActive = false
    frame.castBar:Hide()
    frame.castBar.shield:SetAlpha(0)
    -- Reset the raid marker so a reused plate doesn't flash the previous
    -- occupant's icon before UpdateRaidMarker resolves the new unit.
    frame.raidMarker:Hide()
    -- Reset the quest icon so a reused plate doesn't flash the previous
    -- occupant's marker before UpdateQuestIcon resolves the new unit.
    frame.questIcon:Hide()
    -- Same for the health text and the threat text field.
    frame.hpText:Hide()
    frame.threatText:Hide()
    -- Reset the target mark so a pooled plate never carries it to its next unit.
    if frame.targetMarkShown then
        frame.targetMarkShown = false
        frame.targetMarkHost:Hide()
        frame.targetMarkHost:SetScript("OnUpdate", nil)
    end
    -- Fallback row only: reset the aura dots so a reused plate can't show the
    -- previous occupant's auras before UpdateAuraIcons resolves the new unit.
    if frame.auraIcons then
        for _, auraIcon in ipairs(frame.auraIcons) do
            ClearAuraCooldown(auraIcon)
            auraIcon:Hide()
        end
    end
    FS.framesByUnit[unit] = nil
    table.insert(FS.freePool, frame)
end

-------------------------------------------------------------------------------
-- Per-unit updates
-------------------------------------------------------------------------------

local function HideBlizzardPlate(plate)
    if Plates.on and plate and plate.UnitFrame then
        plate.UnitFrame:Hide()
    end
end

-- The percent the engine reads (UnitHealthPercent through CurveConstants.ScaleTo100), or nil without both. A throw is
-- swallowed. The answer may be secret: type() is legal on one and it goes straight to SetFormattedText.
function Plates.ReadHealthPercent(unit)
    if type(UnitHealthPercent) ~= "function" or type(CurveConstants) ~= "table" or CurveConstants.ScaleTo100 == nil then
        return nil
    end
    local ok, percent = pcall(UnitHealthPercent, unit, false, CurveConstants.ScaleTo100)
    if ok and type(percent) == "number" then return percent end
    return nil
end

-- The health text, from the Text setting: percent, the numbers abbreviated by the engine (AbbreviateNumbers takes a secret
-- and hands back a secret string), or both. Enemy health is secret, so nothing here compares or divides a value that
-- may be secret: values go to SetFormattedText / SetText as they are. Without the engine's percent, plain values are
-- divided and a secret one leaves the text blank. A refused write blanks the text and never throws.
function Plates.UpdateHpText(root, unit, health, maxHealth)
    local mode, text = Plates.S.hpText, root.hpText
    if mode == "none" then
        if text:IsShown() then text:Hide() end
        return
    end
    local percent
    if mode ~= "number" then
        percent = Plates.ReadHealthPercent(unit)
        if percent == nil and not FS.IsSecret(health) and not FS.IsSecret(maxHealth)
            and type(health) == "number" and type(maxHealth) == "number" and maxHealth > 0 then
            percent = health / maxHealth * 100
        end
    end
    local written = false
    if mode == "percent" and percent ~= nil then
        written = pcall(text.SetFormattedText, text, "%.0f%%", percent)
    elseif mode ~= "percent" and health and maxHealth and (mode == "number" or percent ~= nil) then
        local cur, max = health, maxHealth
        if type(AbbreviateNumbers) == "function" then
            local okCur, shortCur = pcall(AbbreviateNumbers, health)
            local okMax, shortMax = pcall(AbbreviateNumbers, maxHealth)
            if okCur and okMax then cur, max = shortCur, shortMax end
        end
        if mode == "number" then
            written = pcall(text.SetFormattedText, text, "%s / %s", cur, max)
        else
            written = pcall(text.SetFormattedText, text, "%s  %.0f%%", cur, percent)
        end
    end
    if written then
        text:Show()
    else
        pcall(text.SetText, text, "")
        text:Hide()
    end
end

-- The health text of one plate again (the setting changed), read fresh.
function Plates.RefreshHpText(unit)
    local root = FS.framesByUnit[unit]
    if root then Plates.UpdateHpText(root, unit, UnitHealth(unit), UnitHealthMax(unit)) end
end

local function UpdateHealth(unit)
    local root = FS.framesByUnit[unit]
    if not root then return end

    local health = UnitHealth(unit)
    local maxHealth = UnitHealthMax(unit)
    -- `maxHealth > 0` threw here: nameplate max health is a secret number.
    -- The nil-guards below are truth-tests, which ARE legal on non-boolean
    -- secrets, and both setters accept secret numbers -- so dropping the
    -- comparison keeps this fully working rather than degrading it.
    if health and maxHealth then
        root.healthBar:SetMinMaxValues(0, maxHealth)
        root.healthBar:SetValue(health)
    end
    FS.FrameHelpers.UpdateCaretFull(root.healthBar.caret, unit, "health")
    Plates.UpdateHpText(root, unit, health, maxHealth)

    -- Blizzard re-shows its own UnitFrame on plate updates; keep re-hiding it.
    HideBlizzardPlate(FS.platesByUnit[unit])
end

-- Power-type -> fill color, keyed by the numeric power type (POWER_TYPE_MANA/
-- RAGE/ENERGY). Built lazily on first call rather than at file scope: this
-- file loads FIRST in the .toc, before Theme.lua (see the file header), so
-- FS.Theme.COLOR_POWER isn't populated yet at file-load time -- every
-- FS.Theme.* read has to happen at runtime, same constraint CreatePlateFrame
-- is already under. Cached after the first build since none of these three
-- entries ever change at runtime.
local powerTypeColors
local function GetPowerTypeColors()
    if not powerTypeColors then
        powerTypeColors = {
            [POWER_TYPE_MANA] = FS.Theme.COLOR_POWER,
            [POWER_TYPE_RAGE] = COLOR_POWER_RAGE,
            [POWER_TYPE_ENERGY] = COLOR_POWER_ENERGY,
        }
    end
    return powerTypeColors
end

-- Gate/resize: show the strip and grow the plate for a mana/rage/energy user
-- WITH a power pool, hide and collapse it back otherwise (Dispatch 3: was
-- mana-only). UnitPowerType(unit) is a plain, comparable number on this client
-- (unlike health/power), so a direct table lookup is legal, but a no-mana NPC
-- still reports type mana with max 0 and the max is secret, so the grow/
-- collapse is delegated to root.fsSizer (see CreatePlateFrame), which takes
-- the raw max. Called on NAME_PLATE_UNIT_ADDED and on
-- UNIT_MAXPOWER/UNIT_DISPLAYPOWER only -- kept off UNIT_POWER_UPDATE's hot
-- path, see UpdatePowerValue below.
local function UpdatePower(unit)
    local root = FS.framesByUnit[unit]
    if not root then return end

    -- Power bar height 0: no strip and no growth, whatever the unit's power (Plates.Layout).
    if root.powerOff then
        root.powerBar:Hide()
        ResetPlateGrowth(root)
        return
    end

    local powerType = UnitPowerType(unit)
    local color = GetPowerTypeColors()[powerType]
    if color then
        root.powerBar:Show()
        ApplyPowerFillColor(root, color)
        -- Cached for UpdatePowerValue below, which has no powerType of its
        -- own in scope (its UNIT_POWER_UPDATE trigger carries no power-type
        -- info) -- without this it would have to hardcode an index the way
        -- the bug below did.
        root.powerType = powerType

        -- Secret on non-player units; nil-guarded together, mirrors
        -- UpdateHealth's health/maxHealth handling above. `powerType`, not a
        -- hardcoded mana index -- this gate now also admits rage/energy (see
        -- GetPowerTypeColors above), so index 0 would read the WRONG pool
        -- (always mana) on those two.
        local power = UnitPower(unit, powerType)
        local maxPower = UnitPowerMax(unit, powerType)
        if power and maxPower then
            root.powerBar:SetMinMaxValues(0, maxPower)
            root.powerBar:SetValue(power)
        end
        -- Straight into the sizer (clamps to 0..1): max 0 collapses root to
        -- baseHeight, a real pool grows it. IsSecret is checked FIRST: nil is
        -- not secret, but comparing a secret to nil is illegal. A nil max has
        -- no pool, so collapse without a log. Any non-nil value the setter
        -- refuses reserves the strip (old always-grow behavior) and logs once
        -- per session.
        if not FS.IsSecret(maxPower) and maxPower == nil then
            ResetPlateGrowth(root)
        elseif not SetPlateGrowth(root, maxPower) then
            SetPlateGrowth(root, 1)
            if not sizerSetValueWarned then
                sizerSetValueWarned = true
                FS.LogDegradeOnce("plate_sizer_setvalue",
                    "|cffff4488Forever STUwave|r: nameplate sizer refused the power max, always reserving the power strip")
            end
        end
        FS.FrameHelpers.UpdatePowerHostEmpty(root.powerBar, unit)
        FS.FrameHelpers.UpdateCaretFull(root.powerBar.caret, unit, "power")
    else
        root.powerBar:Hide()
        ResetPlateGrowth(root)
    end
end

-- UNIT_POWER_UPDATE's own handler: cheap on purpose, since it fires often.
-- No gate/resize here -- only SetValue, and only while the bar is already
-- shown (a hidden bar's unit isn't a mana/rage/energy user, so there is
-- nothing to update). Reads root.powerType, the value UpdatePower cached the
-- last time it resolved this unit's power type -- this handler has no fresh
-- UnitPowerType call of its own, since UNIT_POWER_UPDATE carries no
-- power-type info and re-querying it on every tick would defeat the point of
-- keeping this handler cheap. Falls back to POWER_TYPE_MANA only for a plate
-- whose UpdatePower somehow never ran (shouldn't happen -- NAME_PLATE_UNIT_ADDED
-- always calls it first).
local function UpdatePowerValue(unit)
    local root = FS.framesByUnit[unit]
    if not root or not root.powerBar:IsShown() then return end

    local powerType = root.powerType or POWER_TYPE_MANA
    local power = UnitPower(unit, powerType)
    if power then
        root.powerBar:SetValue(power)
    end
    FS.FrameHelpers.UpdatePowerHostEmpty(root.powerBar, unit)
    FS.FrameHelpers.UpdateCaretFull(root.powerBar.caret, unit, "power")
end

-- Fill color, precedence tap-denied > engagement (see GetEngagementColor
-- above). UnitIsTapDenied is NOT secret and is freely comparable on this
-- client, so this branch needs no secret-value guard; desaturated grey reads
-- as "not yours" without competing with the engagement/reaction colors.
-- GetEngagementColor itself falls back to GetReactionColor for a
-- not-attackable or not-yet-engaged unit, so an untouched mob's fill shows
-- its reaction color (amber neutral, hostile pink) until threat starts.
local function ReadTapDenied(unit)
    return UnitIsTapDenied(unit) and true or false
end

local function UpdateFillColor(unit)
    local root = FS.framesByUnit[unit]
    if not root then return end

    local ok, denied = pcall(ReadTapDenied, unit)
    root.tapDenied = ok and denied

    -- `threat` is the colour the plate wears for a threat state (the provider's, else the engagement colour), nil for the
    -- plate's own reaction colour and for a tap denied mob: the aggro border draws exactly when there is one.
    local threat
    if root.tapDenied then
        ApplyFillColor(root, COLOR_BAR_TAPPED)
    else
        threat = Plates.ProvidedColor(unit) or EngagementColor(unit)
        ApplyFillColor(root, threat or GetReactionColor(unit))
    end
    local border = Plates.borderProvider
    if border then
        local ok = pcall(border, root, unit, threat)
        if not ok then Plates.Warn("plate_border_provider", "the nameplate aggro border failed, the plates keep their own edge") end
    end
end

-- Either API missing degrades to a hidden marker, not a texcoord guess.
local function UpdateRaidMarker(unit)
    local root = FS.framesByUnit[unit]
    if not root then return end

    if not Plates.S.raidMark or not HAS_GET_RAID_TARGET_INDEX or not HAS_RAID_TARGET_TEXTURE_SETTER then
        root.raidMarker:Hide()
        return
    end

    -- On this engine the index is ALWAYS secret (RaidMarkersDocumentation: SecretReturns = true), so a secret must
    -- still draw. A secret number may be truth-tested (only its nil-ness shows), and Texture:SetSpriteSheetCell takes
    -- secrets from addon code (SecretArguments = "AllowedWhenTainted"), so the cell is picked by the engine with no
    -- arithmetic here. SetRaidTargetIconTexture is only the fallback for a plain index on a client without the method.
    local index = GetRaidTargetIndex(unit)
    if not index then
        root.raidMarker:Hide()
        return
    end

    local marker = root.raidMarker
    if type(marker.SetSpriteSheetCell) == "function" then
        marker:SetSpriteSheetCell(index, RAID_TARGET_TEXTURE_ROWS or 4, RAID_TARGET_TEXTURE_COLUMNS or 4)
    elseif FS.IsSecret(index) then
        marker:Hide()
        return
    else
        SetRaidTargetIconTexture(marker, index)
    end
    marker:Show()
end

-- Whether the client's own nameplateNotSelectedAlpha CVar is already dimming
-- non-target plates, so ALPHA_NONTARGET_DIM below doesn't compound with it.
-- UNVERIFIED in-game whether this CVar exists or affects default nameplates
-- on this client. Feature-detected (C_CVar.GetCVar, else the legacy global
-- GetCVar) and pcall'd, since an unknown CVar name errors on some clients
-- rather than returning nil. Cached rather than read per-plate; refreshed by
-- RefreshEngineDimCache below.
local engineDimsNonTarget = false

local function RefreshEngineDimCache()
    local getter = (C_CVar and C_CVar.GetCVar) or GetCVar
    if not getter then
        engineDimsNonTarget = false
        return
    end

    local ok, value = pcall(getter, "nameplateNotSelectedAlpha")
    local alpha = ok and tonumber(value) or nil
    engineDimsNonTarget = alpha ~= nil and alpha < 1
end

-- Whether the Target Mark is switched on, cached: UpdateTargetMark runs for every plate on every glow pass, so
-- it must not read the config each time. FS.Config loads after this file (it is not there yet at load), so the
-- cache starts off and is refreshed from the change callback (RegisterTargetMarkConfig).
local targetMarkOn = false
-- The saved setting itself (not the cache); for the slash command, which is not a hot path.
local function TargetMarkEnabled()
    local config = FS.Config
    return config ~= nil and type(config.Get) == "function" and config.Get(TARGET_MARK_KEY) == true
end
local function ReadTargetMarkSetting()
    targetMarkOn = TargetMarkEnabled()
end

-- Sizes the three blocks to TARGET_MARK_BLOCK_W x TARGET_MARK_BLOCK_H physical pixels, whatever scale the engine
-- has put on the plate, and only when that size changed. Without a readable pixel size the blocks keep their
-- built size in plate units.
local function SizeTargetMark(root)
    local px = PlatePixelSize(root)
    if not px or px == root.targetMarkPx then return end
    root.targetMarkPx = px
    for _, block in ipairs(root.targetMark) do
        block:SetSize(TARGET_MARK_BLOCK_W * px, TARGET_MARK_BLOCK_H * px)
    end
end

-- Shows the mark on the target's plate only, and only while the setting is on. Only Show/Hide/SetSize/SetScript
-- on this file's own frame and textures, so it is safe in combat. A secret isTarget counts as "not the target"
-- (the mark hides) rather than being truth-tested. Does nothing when the plate's mark is already in the wanted
-- state, so the off setting costs a field read per plate.
local function UpdateTargetMark(root, isTarget)
    local show = targetMarkOn and not FS.IsSecret(isTarget) and isTarget == true
    if show == root.targetMarkShown then return end
    root.targetMarkShown = show
    local host = root.targetMarkHost
    if show then
        host:SetFrameLevel(root:GetFrameLevel() + TARGET_MARK_LEVEL_BOOST)
        root.targetMarkPx = nil
        SizeTargetMark(root)
        host:SetScript("OnUpdate", function() SizeTargetMark(root) end)
        host:Show()
    else
        host:Hide()
        host:SetScript("OnUpdate", nil)
    end
end

-- The marker style and colour in use (TB.style, TB.color), cached like targetMarkOn. A missing config or a value that
-- is not one of the options reads as the default.
function Plates.TARGET_BRACKET.Read()
    local TB, config = Plates.TARGET_BRACKET, FS.Config
    local get = config and type(config.Get) == "function" and config.Get or function() return nil end
    local style, color = get(TB.KEY), get(TB.COLOR_KEY)
    TB.style = (style == "arrows" or style == "none") and style or "chevrons"
    TB.color = (color == "white" or color == "theme") and color or "gold"
end

-- The colour in use as an rgb table.
function Plates.TARGET_BRACKET.Rgb()
    local TB, theme = Plates.TARGET_BRACKET, FS.Theme or {}
    if TB.color == "white" then return { 1, 1, 1, 1 } end
    if TB.color == "theme" then return theme.COLOR_POWER or { 0.133, 0.878, 1, 1 } end
    return theme.COLOR_GOLD or { 1, 0.8235, 0.2471, 1 }
end

-- How far out of the plate the arrows start, in screen pixels: past the aggro border when it is switched on (its
-- band plus two keylines), so they never sit on it; the gap otherwise.
function Plates.TARGET_BRACKET.Out()
    local PT, TB = FS.PlateThreat, Plates.TARGET_BRACKET
    local out = TB.GAP[TB.style] or TB.GAP.chevrons
    if PT and type(PT.BorderSettings) == "function" then
        local ok, on, width = pcall(PT.BorderSettings)
        if ok and on and type(width) == "number" then out = out + width + 2 end
    end
    return out
end

-- Builds one style's host on a plate root: two sides (-1 left of the plate, 1 right), each a list of shapes. A chevron
-- is 2 W blocks (a top and a bottom stroke per column) with a bounce blink, the inner one starting dim so the two
-- alternate; an arrow is W column blocks with a bounce slide toward the plate.
function Plates.TARGET_BRACKET.Build(root, style)
    local TB = Plates.TARGET_BRACKET
    local host = CreateFrame("Frame", nil, root)
    host:SetAllPoints(root)
    host:SetFrameLevel(root:GetFrameLevel() + (root.targetBracketLevel or 1))
    if type(host.SetIgnoreParentAlpha) == "function" then host:SetIgnoreParentAlpha(true) end
    host:Hide()
    local chevrons = style == "chevrons"
    local sides = {}
    for s = 1, 2 do
        local side = { side = s == 1 and -1 or 1, shapes = {} }
        for k = 1, chevrons and 2 or 1 do -- chevrons: 1 outer, 2 inner
            local shape = CreateFrame("Frame", nil, host)
            shape.cols = {}
            for i = 1, chevrons and 2 * TB.W or TB.W do
                shape.cols[i] = shape:CreateTexture(nil, "OVERLAY", nil, 7)
                shape.cols[i]:SetColorTexture(1, 1, 1, 1)
            end
            if type(shape.CreateAnimationGroup) == "function" then
                local group = shape:CreateAnimationGroup()
                if chevrons then
                    local fade = group:CreateAnimation("Alpha")
                    fade:SetFromAlpha(k == 1 and 1 or TB.DIM)
                    fade:SetToAlpha(k == 1 and TB.DIM or 1)
                    fade:SetDuration(TB.BLINK)
                else
                    shape.move = group:CreateAnimation("Translation")
                    shape.move:SetDuration(TB.NUDGE_TIME)
                    if shape.move.SetSmoothing then shape.move:SetSmoothing("IN_OUT") end
                end
                group:SetLooping("BOUNCE")
                shape.anim = group
            end
            side.shapes[k] = shape
        end
        sides[s] = side
    end
    host.sides, host.style = sides, style
    return host
end

-- Seats a style's shapes beside the plate in screen pixels; only when the pixel size or the offset changed. Column i
-- counts from a shape's back (away from the plate): an arrow column is H - 2 (i - 1) pixels tall and centred; a
-- chevron column is two THICK strokes i - 1 pixels in from the top and the bottom, so the last columns meet at the tip.
function Plates.TARGET_BRACKET.Seat(root, force)
    local TB = Plates.TARGET_BRACKET
    local host = root.targetBracketHost
    local px = PlatePixelSize(root) or 1
    local out = TB.Out()
    if not force and px == root.targetBracketPx and out == root.targetBracketOut then return end
    root.targetBracketPx, root.targetBracketOut = px, out
    local chevrons = host.style == "chevrons"
    for _, side in ipairs(host.sides) do
        local left = side.side < 0
        for k, shape in ipairs(side.shapes) do
            local dx = (out + (#side.shapes - k) * (TB.W + TB.SPACE)) * px
            shape:ClearAllPoints()
            shape:SetSize(TB.W * px, TB.H * px)
            if left then
                shape:SetPoint("RIGHT", host, "LEFT", -dx, 0)
            else
                shape:SetPoint("LEFT", host, "RIGHT", dx, 0)
            end
            for i = 1, TB.W do
                local x = (left and (i - 1) or (TB.W - i)) * px
                if chevrons then
                    local top, bottom = shape.cols[2 * i - 1], shape.cols[2 * i]
                    top:ClearAllPoints()
                    top:SetPoint("TOPLEFT", shape, "TOPLEFT", x, -(i - 1) * px)
                    top:SetSize(px, TB.THICK * px)
                    bottom:ClearAllPoints()
                    bottom:SetPoint("BOTTOMLEFT", shape, "BOTTOMLEFT", x, (i - 1) * px)
                    bottom:SetSize(px, TB.THICK * px)
                else
                    local col = shape.cols[i]
                    col:ClearAllPoints()
                    col:SetPoint("LEFT", shape, "LEFT", x, 0)
                    col:SetSize(px, math.max(1, TB.H - 2 * (i - 1)) * px)
                end
            end
            if shape.move then shape.move:SetOffset(-side.side * TB.NUDGE * px, 0) end
        end
    end
end

-- Stops and hides a marker host that is showing (nil is fine).
function Plates.TARGET_BRACKET.Hide(host)
    if not (host and host:IsShown()) then return end
    for _, side in ipairs(host.sides) do
        for _, shape in ipairs(side.shapes) do
            if shape.anim then shape.anim:Stop() end
        end
    end
    host:Hide()
    host:SetScript("OnUpdate", nil)
end

-- Shows the marker in the style in use on the target's plate only (building that style the first time), and hides any
-- other style's frames. Own frames and textures only, so combat safe. A secret isTarget counts as "not the target".
function Plates.TARGET_BRACKET.Update(root, isTarget)
    local TB = Plates.TARGET_BRACKET
    local show = TB.style ~= "none" and not FS.IsSecret(isTarget) and isTarget == true
    local hosts = root.targetBracketHosts
    if show then
        hosts = hosts or {}
        root.targetBracketHosts = hosts
        hosts[TB.style] = hosts[TB.style] or TB.Build(root, TB.style)
    end
    if not hosts then return end
    for style, h in pairs(hosts) do
        if not (show and style == TB.style) then TB.Hide(h) end
    end
    if not show then return end
    local host = hosts[TB.style]
    root.targetBracketHost = host
    local c = TB.Rgb()
    for _, side in ipairs(host.sides) do
        for _, shape in ipairs(side.shapes) do
            for _, col in ipairs(shape.cols) do col:SetVertexColor(c[1], c[2], c[3], 1) end
        end
    end
    TB.Seat(root, not host:IsShown())
    if host:IsShown() then return end
    local since = 0
    host:SetScript("OnUpdate", function(_, elapsed)
        TB.Seat(root)
        -- a Questie icon made after the plate (quest progress) is found within a second on the target
        since = since + (elapsed or 0)
        if since >= 1 then
            since = 0
            Plates.Questie.Adopt(root)
        end
    end)
    host:Show()
    for _, side in ipairs(host.sides) do
        for _, shape in ipairs(side.shapes) do
            if shape.anim then shape.anim:Play() end
        end
    end
end

-- Folds hue (hostility), target emphasis (glow alpha + border accent) and
-- non-target dim (root alpha) into one pass so a plate's target-vs-hostile
-- state can never disagree between the three. UnitIsUnit(unit, "target") is a
-- plain boolean on this client, unlike UnitReaction -- no secret-value guard
-- needed here.
local function UpdateGlowState(unit)
    local root = FS.framesByUnit[unit]
    if not root then return end

    -- UnitCanAttack's secrecy on a nameplate unit token is UNVERIFIED on this
    -- client, so its result is FS.IsSecret-guarded before the truth-test, same
    -- ordering as GetReactionColor/UpdateName elsewhere in this file. A secret
    -- result degrades to "not attackable" rather than erroring.
    local attackable = UnitCanAttack("player", unit)
    local hostile = not FS.IsSecret(attackable) and attackable and not UnitIsDead(unit)
    local isTarget = UnitIsUnit(unit, "target")

    local color, alpha
    if hostile then
        color = FS.Theme.COLOR_HEALTH
        alpha = isTarget and GLOW_ALPHA_TARGET_HOSTILE or GLOW_ALPHA_HOSTILE
    else
        color = FS.Theme.COLOR_BORDER
        alpha = isTarget and GLOW_ALPHA_TARGET_DEFAULT or GLOW_ALPHA_DEFAULT
    end
    root.fsGlow:SetVertexColor(color[1], color[2], color[3], alpha)

    -- Border accent: light cyan on the target plate (reuses the existing
    -- COLOR_POWER token, #22e0ff -- no new hex), default violet otherwise.
    local borderColor = isTarget and FS.Theme.COLOR_POWER or FS.Theme.COLOR_BORDER
    root.fsBorder:SetVertexColor(borderColor[1], borderColor[2], borderColor[3], borderColor[4] or 1)

    -- Non-target dim: every plate but the target drops to ALPHA_NONTARGET_DIM,
    -- unless the engine's own nameplateNotSelectedAlpha CVar is already doing
    -- it (engineDimsNonTarget) -- stacking both would compound the dim. No
    -- target at all means no dimming from us either way.
    if isTarget or not UnitExists("target") or engineDimsNonTarget then
        root:SetAlpha(1)
    else
        root:SetAlpha(ALPHA_NONTARGET_DIM)
    end

    UpdateTargetMark(root, isTarget)
    Plates.TARGET_BRACKET.Update(root, isTarget)
end

-- Setting changed: re-run the one pass on every live plate (idempotent, texture Show/Hide only, combat safe).
local function RefreshTargetMarks()
    for unit in pairs(FS.framesByUnit) do
        UpdateGlowState(unit)
    end
end

-- FS.Config is not there when this file loads (.toc), so the default and the change callback are registered
-- once, from PLAYER_ENTERING_WORLD.
local targetMarkConfigRegistered = false
local function RegisterTargetMarkConfig()
    if targetMarkConfigRegistered then return end
    local config = FS.Config
    if not config or type(config.RegisterDefault) ~= "function" or type(config.OnChange) ~= "function" then return end
    targetMarkConfigRegistered = true
    config.RegisterDefault(TARGET_MARK_KEY, false)
    config.RegisterDefault(Plates.TARGET_BRACKET.KEY, "chevrons")
    config.RegisterDefault(Plates.TARGET_BRACKET.COLOR_KEY, "gold")
    ReadTargetMarkSetting()
    Plates.TARGET_BRACKET.Read()
    config.OnChange(TARGET_MARK_KEY, function()
        ReadTargetMarkSetting()
        RefreshTargetMarks()
    end)
    for _, key in ipairs({ Plates.TARGET_BRACKET.KEY, Plates.TARGET_BRACKET.COLOR_KEY }) do
        config.OnChange(key, function()
            Plates.TARGET_BRACKET.Read()
            for _, root in pairs(FS.framesByUnit) do root.targetBracketPx = nil end -- reseat: the gap is per style
            RefreshTargetMarks()
        end)
    end
end

-- Level prefix for the nameplate name, coloured by difficulty so an out-of-depth
-- mob is obvious before you pull it. UnitLevel/UnitClassification are expected
-- to be plain (non-secret) on this client, so this builder compares freely; it
-- runs under pcall, and UpdateName checks IsSecret on them before caching.
--
-- Level -1 means "cannot determine", which the game shows as a skull; that is
-- exactly the case worth shouting about, so it renders as a red "??".
local ELITE_SUFFIX = {
    elite = "+",
    rareelite = "R+",
    rare = "R",
    worldboss = "B",
}

local function BuildLevelPrefix(unit)
    if not Plates.S.level then return "" end
    local level = UnitLevel(unit)
    if not level then return "" end

    local text
    if level < 0 then
        text = "??"
    else
        text = tostring(level)
    end

    local classification = UnitClassification(unit)
    if classification then
        text = text .. (ELITE_SUFFIX[classification] or "")
    end

    -- Difficulty tint: red/orange/yellow/green/grey relative to the player.
    local r, g, b = 1, 0.82, 0
    if level < 0 then
        r, g, b = 1, 0.1, 0.1
    else
        local ok, color = pcall(GetCreatureDifficultyColor, level)
        if ok and color and color.r then
            r, g, b = color.r, color.g, color.b
        end
    end

    return string.format("|cff%02x%02x%02x%s|r ", r * 255, g * 255, b * 255, text)
end

-- Full name (first + surname) for the plate; mirrors UnitFrames.lua's
-- GetFullUnitName, falling back to UnitName and never returning nil. A secret
-- result is returned untouched, since a string method or truth-test on it is
-- forbidden and SetText accepts it.
local function GetPlateUnitName(unit)
    local full
    if HAS_GET_UNIT_NAME then
        full = GetUnitName(unit, true)
        if FS.IsSecret(full) then return full end
        if type(full) == "string" then
            full = full:gsub("[%s%-]+$", "")
        end
    end
    if not full or full == "" then
        full = UnitName(unit)
        if FS.IsSecret(full) then return full end
        full = full or ""
    end
    return full
end

-- Name color fallback chain: player class color first, else -- for an
-- attackable non-player unit -- the engagement/threat color (GetEngagementColor
-- above, falling back to the name reaction palette while unengaged), else the
-- existing white/yellow/red reaction palette (GetNameReactionColor).
-- UnitIsPlayer/UnitClass/UnitCanAttack's secrecy on a nameplate unit token is
-- UNVERIFIED on this client, so all three are FS.IsSecret-guarded before any
-- truth-test/nil-check on their result, same secrecy-first-then-nil-check
-- order GetReactionColor's own comment explains -- a secret
-- isPlayer/classFile/attackable falls through to the next link in the chain
-- rather than erroring or leaving color unset. GetEngagementColor and
-- GetNameReactionColor never return nil, so every branch below reaches a
-- real color before SetTextColor.
local function UpdateName(unit)
    local root = FS.framesByUnit[unit]
    if not root then return end

    local name = GetPlateUnitName(unit)
    local nameText = root.nameText

    -- A secret name cannot be concatenated or compared, so it skips the level
    -- prefix and the unchanged-input cache, and goes straight to SetText,
    -- which accepts secrets.
    if FS.IsSecret(name) then
        root.nameKey = nil
        nameText:SetText(name)
    else
        -- The text depends on exactly these four inputs (BuildLevelPrefix tints
        -- by the player's level), so an event that changes none of them skips
        -- the format/concat and the SetText.
        local level = UnitLevel(unit)
        local classification = UnitClassification(unit)
        local playerLevel = UnitLevel("player")
        local plain = not (FS.IsSecret(level) or FS.IsSecret(classification) or FS.IsSecret(playerLevel))
        if not plain or root.nameKey ~= name or root.nameLevel ~= level
            or root.nameClass ~= classification or root.namePlayerLevel ~= playerLevel then
            if plain then
                root.nameKey, root.nameLevel = name, level
                root.nameClass, root.namePlayerLevel = classification, playerLevel
            else
                root.nameKey = nil
            end
            -- Other players show a level too, but their classification is meaningless.
            local ok, prefix = pcall(BuildLevelPrefix, unit)
            if ok and prefix then
                nameText:SetText(prefix .. name)
            else
                nameText:SetText(name)
            end
        end
    end

    local r, g, b
    local isPlayer = UnitIsPlayer(unit)
    if not FS.IsSecret(isPlayer) and isPlayer then
        local classFile = select(2, UnitClass(unit))
        if not FS.IsSecret(classFile) then
            local cc = HAS_RAID_CLASS_COLORS and classFile and RAID_CLASS_COLORS[classFile]
            if cc then
                r, g, b = cc.r, cc.g, cc.b
            end
        elseif FS.FrameHelpers then
            -- A battleground hides the class: its colour is secret too, so it skips the cache below, which compares.
            local sr, sg, sb = FS.FrameHelpers.SecretClassRGB(classFile)
            if sr then
                root.nameR, root.nameG, root.nameB = nil, nil, nil
                nameText:SetTextColor(sr, sg, sb)
                return
            end
        end
    end

    if not r then
        -- Checked here so a non-attackable unit goes straight to the name
        -- palette; for an attackable one, GetNameReactionColor is passed as
        -- the engagement fallback so an unengaged mob's name reads yellow/red
        -- (the NAME palette) rather than the fill palette.
        local color
        local attackable = UnitCanAttack("player", unit)
        if not FS.IsSecret(attackable) and attackable then
            color = GetEngagementColor(unit, GetNameReactionColor)
        else
            color = GetNameReactionColor(unit)
        end
        r, g, b = color[1], color[2], color[3]
    end
    if root.nameR ~= r or root.nameG ~= g or root.nameB ~= b then
        root.nameR, root.nameG, root.nameB = r, g, b
        nameText:SetTextColor(r, g, b)
    end
end

-- Quest objective indicator: shown when the plate's unit is relevant to any
-- quest in the player's own quest log. No cleaner single-call "is this unit a
-- quest objective" API exists, so this tests the unit against each logged
-- quest's ID (cached below) rather than tooltip-scan the unit. IsUnitOnQuest's
-- secrecy on a nameplate unit token is UNVERIFIED on this client, so its
-- boolean return is FS.IsSecret-guarded before any truth-test, same ordering
-- as UpdateRaidMarker's index read above. Missing API degrades to a
-- permanently-hidden icon, not a guess.
-- questIDs holds the non-header questIDs of the quest log. QUEST_LOG_UPDATE
-- and QUEST_WATCH_UPDATE only mark it dirty; the first read after that
-- rebuilds it, so a burst of events with no plates (or no read) costs nothing.
local questIDs = {}
local questIDCount = 0
local questByTitle = {} -- quest title -> questID, for the tooltip read below
local questCacheDirty = true

local function ScanQuestLog()
    wipe(questIDs)
    wipe(questByTitle)
    questIDCount = 0
    for i = 1, C_QuestLog.GetNumQuestLogEntries() do
        local info = C_QuestLog.GetInfo(i)
        if info and not info.isHeader then
            questIDCount = questIDCount + 1
            questIDs[questIDCount] = info.questID
            if type(info.title) == "string" and not FS.IsSecret(info.title) and info.title ~= "" then
                questByTitle[info.title] = info.questID
            end
        end
    end
end

local function PlainLine(line)
    local text = type(line) == "table" and line.leftText
    if type(text) ~= "string" or FS.IsSecret(text) then return nil end
    return text
end

-- Forever's quests are classic quests, and C_QuestLog.IsUnitOnQuest can answer false for their kill and loot units
-- (live 2026-11-04: a Mountain Cougar for "The Hunt Continues", 9/10 pelts, had no marker). The unit's tooltip
-- carries what the player reads: the title of a quest in the log, then that quest's objective lines. A unit counts
-- when a line names an open quest of the log and a line under it is an open count: "9/10 ..." with 9 under 10. A
-- line with no count is not an objective to go by (the threat line, "100% Threat", sits right under the objectives).
-- Plain text only; a secret line is skipped.
local function TooltipNamesOpenObjective(unit)
    if not (C_TooltipInfo and type(C_TooltipInfo.GetUnit) == "function") then return false end
    local data = C_TooltipInfo.GetUnit(unit)
    local lines = type(data) == "table" and data.lines
    if type(lines) ~= "table" then return false end
    local open = false -- under the title of an open quest of the log
    for i = 2, #lines do
        local text = PlainLine(lines[i])
        if text then
            local questID = questByTitle[text]
            if questID then
                local complete = type(C_QuestLog.IsComplete) == "function" and C_QuestLog.IsComplete(questID)
                open = not (complete and not FS.IsSecret(complete))
            elseif open then
                local have, need = text:match("(%d+)%s*/%s*(%d+)")
                if have and tonumber(have) < tonumber(need) then return true end
            end
        end
    end
    return false
end

-- The "!" marks NPC units (quest mobs and objectives), never a player. C_QuestLog.IsUnitOnQuest answers "is THAT unit on the
-- quest": it is the party member API (Blizzard's own use, QuestUtils_GetNumPartyMembersOnQuest, asks it about "party"..i), so
-- on a friendly player's plate it says yes whenever that player shares one of our quests. UnitIsPlayer is a plain boolean;
-- a secret answer cannot be told from an NPC, so it marks nothing.
local function IsUnitOnAnyQuest(unit)
    if type(UnitIsPlayer) == "function" then
        local isPlayer = UnitIsPlayer(unit)
        if FS.IsSecret(isPlayer) or isPlayer then return false end
    end
    for i = 1, questIDCount do
        local isOnQuest = C_QuestLog.IsUnitOnQuest(unit, questIDs[i])
        if not FS.IsSecret(isOnQuest) and isOnQuest then
            return true
        end
    end
    if questIDCount == 0 then return false end
    local ok, named = pcall(TooltipNamesOpenObjective, unit)
    return ok and named == true
end

-- Tracks UnitIsDead per plate and reports whether it flipped since the last
-- call, so the health events can refresh the quest icon on a death and stay
-- free on every other tick. A secret answer changes nothing.
local function SyncDeadFlag(unit)
    local root = FS.framesByUnit[unit]
    if not root then return false end
    local isDead = UnitIsDead(unit)
    if FS.IsSecret(isDead) then return false end
    isDead = isDead and true or false
    if root.dead == isDead then return false end
    root.dead = isDead
    return true
end

local function UpdateQuestIcon(unit)
    local root = FS.framesByUnit[unit]
    if not root then return end

    -- Questie draws its own quest icon on the plate (seated beside our health bar, see Questie plate icons): two
    -- markers for one mob is noise, so ours steps aside while Questie's are on. The Quest marker setting is only ours.
    if not Plates.S.quest or Plates.Questie.DrawsPlateIcons() then
        root.questIcon:Hide()
        return
    end

    if not HAS_QUEST_LOG_API then
        root.questIcon:Hide()
        return
    end

    if questCacheDirty then
        -- A failed scan leaves the cache dirty (retried on the next read) and
        -- empty, so the icon hides rather than showing a stale answer.
        if pcall(ScanQuestLog) then
            questCacheDirty = false
        else
            wipe(questIDs)
            wipe(questByTitle)
            questIDCount = 0
        end
    end

    local ok, onQuest = pcall(IsUnitOnAnyQuest, unit)
    if ok and onQuest then
        root.questIcon:Show()
    else
        root.questIcon:Hide()
    end
end

-- Fields on Plates, not file-scope locals: the parse gate caps locals per file.
Plates.QUEST_REFRESH_DELAY = 0.5
Plates.questRefreshQueued = false
function Plates.RefreshAllQuestIcons()
    for otherUnit in pairs(FS.framesByUnit) do
        UpdateQuestIcon(otherUnit)
    end
end

-------------------------------------------------------------------------------
-- Aura dots
-------------------------------------------------------------------------------

-- Own-cast auras (`aura.caster == "player"`, a plain string field, not
-- secret -- TargetAuras.lua's ApplyAuraData already compares it the same way
-- without an IsSecret guard) get Theme.COLOR_HEALTH's pink border; everyone
-- else's get Theme.COLOR_BORDER's violet -- D4 locked spec, deliberately NOT
-- TargetAuras.lua's own local COLOR_OWN_CAST (#ff4dd8), a different pink.
local function ApplyAuraIcon(button, aura)
    button.icon:SetTexture(aura.icon)
    if aura.count and aura.count > 1 then
        button.count:SetText(aura.count)
        button.count:Show()
    else
        button.count:SetText("")
        button.count:Hide()
    end

    -- Both fields are checked for secrecy BEFORE any truth test or comparison;
    -- a secret just clears the sweep.
    local duration, expiration = aura.duration, aura.expirationTime
    if button.cooldown
        and not FS.IsSecret(duration) and not FS.IsSecret(expiration)
        and duration and expiration and duration > 0 then
        button.cooldown:SetCooldown(expiration - duration, duration)
        button.cooldown:Show()
    else
        ClearAuraCooldown(button)
    end

    local color = (aura.caster == "player") and FS.Theme.COLOR_HEALTH or FS.Theme.COLOR_BORDER
    TintAuraIconBorder(button.fsSkin, color)
    button:Show()
end

-- Fallback row only (root.auraIcons exists only without the aura container
-- template; the container path never calls any aura API). A broad HARMFUL query
-- capped at AURA_ICON_MAX. Aura slots are contiguous in index order (every other
-- aura scan in this addon relies on the same assumption -- see TargetAuras.lua's
-- RefreshCategory), so the loop can simply stop at the first missing slot.
--
-- Combat-lockdown gated the same way TargetAuras.lua's RefreshDisplay is:
-- aura reads are REFUSED (not secret -- refused, with an error) under combat
-- lockdown, so this bails BEFORE touching any icon, leaving whatever is
-- already displayed rather than clearing it. See Buffs.lua's
-- RefreshAurasEvent comment and Theme.lua's FS.AurasReadable comment for the
-- 9.2MB leak that scanning under refusal caused (every refused call still
-- builds its refusal string), and CLAUDE.md's TargetAuras.lua entry for the
-- rule. Returning here, rather than clearing the pool, also keeps the last
-- display up through a fight.
local function UpdateAuraIcons(unit)
    local root = FS.framesByUnit[unit]
    if not root or not root.auraIcons then return end

    -- Auras row off: the row is down already (Plates.ApplyAuras) and nothing is scanned.
    if not Plates.S.auras then return end

    if not FS.AurasReadable() then return end

    local shown = 0
    for slot = 1, AURA_ICON_MAX do
        local aura = ReadAuraSlot(unit, slot, AURA_QUERY_FILTER)
        if not aura then break end
        shown = shown + 1
        ApplyAuraIcon(root.auraIcons[shown], aura)
    end
    for i = shown + 1, AURA_ICON_MAX do
        ClearAuraCooldown(root.auraIcons[i])
        root.auraIcons[i]:Hide()
    end
end

-------------------------------------------------------------------------------
-- Cast bar
-------------------------------------------------------------------------------

-- Normalizes UnitCastingInfo/UnitChannelInfo into one shape, plus the
-- not-interruptible flag CastBars.lua's own GetCastInfo doesn't need.
-- Position is UNVERIFIED on 16001 (return #8 for a cast, #7 for a channel,
-- per the documented signature); captured as an opaque value and never
-- compared or truth-tested here -- see ApplyCastInterruptible.
local function GetPlateCastInfo(unit)
    local name, _, texture, startMS, endMS, _, _, notInterruptible = UnitCastingInfo(unit)
    if name then
        return { name = name, texture = texture, startMS = startMS, endMS = endMS,
            channeling = false, notInterruptible = notInterruptible }
    end

    name, _, texture, startMS, endMS, _, notInterruptible = UnitChannelInfo(unit)
    if name then
        return { name = name, texture = texture, startMS = startMS, endMS = endMS,
            channeling = true, notInterruptible = notInterruptible }
    end

    return nil
end

-- The ONLY sanctioned secret-boolean consumer is SetAlphaFromBoolean (see the
-- wow-addon-secret-values skill); NEVER branch on `notInterruptible` itself,
-- since it may be a secret boolean and a truth-test on one throws. type() is
-- legal on a secret, so it gates the call without inspecting the value.
local function ApplyCastInterruptible(bar, notInterruptible)
    if type(notInterruptible) == "boolean" then
        if type(bar.shield.SetAlphaFromBoolean) == "function" then
            bar.shield:SetAlphaFromBoolean(notInterruptible, 1, 0)
        end
        return
    end
    bar.shield:SetAlpha(0)
end

local function StopPlateCast(root)
    root.castActive = false
    root.castBar:Hide()
end

local function StartPlateCast(root, info)
    root.castActive = true

    -- Engine-timed fill only, no OnUpdate: hand the duration object to the
    -- bar and let the engine animate it. UnitCastingDuration/UnitChannelDuration
    -- are feature-detected as a pair (HAS_PLATE_CAST_DURATION). Channels get
    -- the SAME single-arg SetTimerDuration call as a cast -- this client's
    -- StatusBar has no reverse-fill variant, so a channel fills up like a
    -- cast rather than draining down, mirroring CastBars.lua's own limitation.
    local duration
    if HAS_PLATE_CAST_DURATION then
        local ok, d = pcall(info.channeling and UnitChannelDuration or UnitCastingDuration, root.unit)
        if ok then duration = d end
    end

    if duration and type(root.castBar.SetTimerDuration) == "function" then
        pcall(function() root.castBar:SetTimerDuration(duration) end)
    else
        -- No duration-object support on this client: static full bar rather
        -- than throw trying to compute a fraction from secret timing.
        root.castBar:SetMinMaxValues(0, 1)
        root.castBar:SetValue(1)
    end

    root.castBar.nameText:SetText(CleanPlateCastName(info.name))
    ApplyCastInterruptible(root.castBar, info.notInterruptible)
    root.castBar:Show()
end

local function RefreshPlateCast(unit)
    local root = FS.framesByUnit[unit]
    if not root then return end

    -- Cast bar height 0 hides the bar: no cast is ever shown.
    if Plates.S.castH <= 0 then
        StopPlateCast(root)
        return
    end

    if not UnitExists(unit) then
        StopPlateCast(root)
        return
    end

    local info = GetPlateCastInfo(unit)
    if not info then
        StopPlateCast(root)
        return
    end

    StartPlateCast(root, info)
end

-------------------------------------------------------------------------------
-- Settings, friendly plates and the providers
-------------------------------------------------------------------------------

-- FS.LogDegradeOnce does not dedupe by key, so each log line here latches on its own key.
Plates.warned = {}
function Plates.Warn(key, text)
    if Plates.warned[key] then return end
    Plates.warned[key] = true
    FS.LogDegradeOnce(key, "|cffff4488Forever STUwave|r: " .. text)
end

-- A friendly plate: a unit the player cannot attack and that is a friend. A secret answer counts as "not friendly", so
-- the plate stays as it is for every other unit.
function Plates.IsFriendly(unit)
    local attackable = UnitCanAttack("player", unit)
    if FS.IsSecret(attackable) or attackable then return false end
    local friend = UnitIsFriend("player", unit)
    return not FS.IsSecret(friend) and friend == true
end

-- Friendly plates off: this unit's plate is not built at all (the stock plate stays hidden). The default asks nothing.
function Plates.FriendlyOff(unit)
    return Plates.S.friendly == "off" and Plates.IsFriendly(unit)
end

-- The friendly setting's "smaller" is a smaller root: every part of the plate scales around its centre.
function Plates.ApplyScale(root, unit)
    local scale = 1
    if Plates.S.friendly == "smaller" and Plates.IsFriendly(unit) then scale = Plates.GEOMETRY.SMALL_SCALE end
    if root.fsScale ~= scale then
        root.fsScale = scale
        root:SetScale(scale)
    end
end

-- Brings one plate in line with the friendly setting: builds it, drops it or rescales it. Nothing happens with the plates
-- off. A plate the addon may not touch (no entry in FS.platesByUnit) is never built either way.
function Plates.Refit(unit)
    local plate = FS.platesByUnit[unit]
    if not plate or not Plates.on then return end
    local root = FS.framesByUnit[unit]
    if Plates.FriendlyOff(unit) then
        if root then ReleaseFrame(unit) end
        HideBlizzardPlate(plate)
    elseif not root then
        Plates.Build(unit, plate)
    else
        Plates.ApplyScale(root, unit)
    end
end

-- Auras row on or off for every plate that is up: off takes the container back to its pool (the plate keeps no row), on gives
-- every plate one again, or wakes the fallback row.
function Plates.ApplyAuras()
    if Plates.S.auras then
        if Plates.on then TopUpAuraPool() end
        for unit, root in pairs(FS.framesByUnit) do
            if AuraContainersActive() then
                if not root.auraContainer then AttachAuraContainer(root, unit) end
            else
                EnsureAuraIcons(root)
            end
            UpdateAuraIcons(unit)
        end
        return
    end
    for _, root in pairs(FS.framesByUnit) do
        ReleaseAuraContainer(root)
        if root.auraIcons then
            for _, auraIcon in ipairs(root.auraIcons) do
                ClearAuraCooldown(auraIcon)
                auraIcon:Hide()
            end
        end
    end
end

-- Reads the settings again and applies what changed, at once, to the plates that are up and to the ones in the pool (a
-- pooled plate is laid out here, so its next acquire needs nothing). Only this file's own frames are touched: safe in combat.
function Plates.ApplySettings()
    local S, old = Plates.S, {}
    for field, value in pairs(S) do old[field] = value end
    Plates.ReadSettings()
    local function changed(...)
        for i = 1, select("#", ...) do
            local field = select(i, ...)
            if S[field] ~= old[field] then return true end
        end
        return false
    end
    if changed("w", "hpH", "mpH", "castH", "nameSize") then
        for _, root in pairs(FS.framesByUnit) do Plates.Layout(root) end
        for _, root in ipairs(FS.freePool) do Plates.Layout(root) end
        if changed("mpH") then
            for unit in pairs(FS.framesByUnit) do UpdatePower(unit) end
        end
        if changed("castH") then
            for unit in pairs(FS.framesByUnit) do RefreshPlateCast(unit) end
        end
    end
    if changed("level") then
        for unit, root in pairs(FS.framesByUnit) do
            root.nameKey = nil
            UpdateName(unit)
        end
    end
    if changed("hpText") then
        for unit in pairs(FS.framesByUnit) do Plates.RefreshHpText(unit) end
    end
    if changed("quest") then Plates.RefreshAllQuestIcons() end
    if changed("raidMark") then
        for unit in pairs(FS.framesByUnit) do UpdateRaidMarker(unit) end
    end
    if changed("auras") then Plates.ApplyAuras() end
    if changed("friendly") then
        for unit in pairs(FS.platesByUnit) do Plates.Refit(unit) end
    end
end

-- A colour is a table of three plain numbers (r, g, b; an alpha is ignored). A secret is never one.
function Plates.ValidColor(color)
    if FS.IsSecret(color) or type(color) ~= "table" then return false end
    for i = 1, 3 do
        local channel = color[i]
        if FS.IsSecret(channel) or type(channel) ~= "number" then return false end
    end
    return true
end

-- Hooks for the threat view (Roles page). Both providers are off until set. SetColorProvider(fn): fn(unit) answers a colour
-- table, or nil to keep the plate's own fill; it is asked whenever a plate's fill is worked out and again on every threat
-- event. SetTextProvider(fn): fn(unit) answers a string, and optionally a colour table, for the small threat text field
-- inside the health bar; or a number (a secret one is fine) with a colour or nil and a format string such as "%.0f%%", which
-- the field formats itself; anything else hides the field. Each setter applies at once to the plates that are up, and nil
-- takes the provider away. A provider that throws is ignored (logged once) and the plate keeps its own look. Return the
-- same colour table each time, the plate skips a fill it already wears.
function Plates.ProvidedColor(unit)
    local provider = Plates.colorProvider
    if not provider then return nil end
    local ok, color = pcall(provider, unit)
    if not ok then
        Plates.Warn("plate_color_provider", "a nameplate colour provider failed, the plates keep their own colours")
        return nil
    end
    if Plates.ValidColor(color) then return color end
    return nil
end

function Plates.UpdateThreatText(unit)
    local root = FS.framesByUnit[unit]
    if not root then return end
    local text, provider = root.threatText, Plates.textProvider
    local value, color, fmt
    if provider then
        local ok
        ok, value, color, fmt = pcall(provider, unit)
        if not ok then
            Plates.Warn("plate_text_provider", "a nameplate text provider failed, the threat text stays hidden")
            value = nil
        end
    end
    -- type() is legal on a secret. A string (a secret one too) goes to SetText as it is. A number, secret or plain, with a
    -- format string as the provider's third answer goes to SetFormattedText on the field itself, the call the health text
    -- makes with a secret percent; anything else, or a call that throws, hides the field.
    local written = false
    if type(value) == "string" then
        text:SetText(value)
        written = true
    elseif type(value) == "number" and type(fmt) == "string" then
        written = pcall(text.SetFormattedText, text, fmt, value)
    end
    if not written then
        if text:IsShown() then text:Hide() end
        return
    end
    if Plates.ValidColor(color) then
        text:SetTextColor(color[1], color[2], color[3], 1)
    else
        text:SetTextColor(unpack(COLOR_TEXT))
    end
    text:Show()
end

function Plates.SetColorProvider(fn)
    Plates.colorProvider = type(fn) == "function" and fn or nil
    for unit in pairs(FS.framesByUnit) do UpdateFillColor(unit) end
end

function Plates.SetTextProvider(fn)
    Plates.textProvider = type(fn) == "function" and fn or nil
    for unit in pairs(FS.framesByUnit) do Plates.UpdateThreatText(unit) end
end

-- SetBorderProvider(fn): fn(root, unit, color) draws the aggro border of one plate. color is the threat colour table the plate
-- wears on its health bar for that state, nil when the plate wears its own colour (no threat state, a tap denied mob). It is
-- asked whenever the plate's fill is worked out, so it follows every threat event, and applied at once to the plates that
-- are up. nil takes the provider away (the provider hides what it drew, see PlateThreat.lua). A provider that throws is
-- ignored (logged once).
function Plates.SetBorderProvider(fn)
    Plates.borderProvider = type(fn) == "function" and fn or nil
    for unit in pairs(FS.framesByUnit) do UpdateFillColor(unit) end
end

-------------------------------------------------------------------------------
-- Nameplate lifecycle
-------------------------------------------------------------------------------

do
    -- UnitFrames whose Show is already hooked. Weak-keyed side table instead of a
    -- field on Blizzard's frame (addon code is tainted; never write onto it).
    local showHookedUnitFrames = setmetatable({}, { __mode = "k" })

    -- Builds our plate on Blizzard's plate for this unit: hides the stock UnitFrame, takes a root from the pool and fills
    -- it. Only ever runs with the plates on.
    function Plates.Build(unit, plate)
        HideBlizzardPlate(plate)

        -- Blizzard re-Shows its CompactUnitFrame on aura/cast/threat updates far more
        -- often than our reactive HideBlizzardPlate calls run, causing a visible
        -- flicker. Hook Show once per physical plate object (Blizzard reuses a small
        -- pool of these) so it can never come back up.
        if plate.UnitFrame and not showHookedUnitFrames[plate.UnitFrame] then
            -- A hook cannot be taken off, so this one goes inert while the plates are switched off.
            hooksecurefunc(plate.UnitFrame, "Show", function(unitFrame)
                if Plates.on then unitFrame:Hide() end
            end)
            showHookedUnitFrames[plate.UnitFrame] = true
        end

        -- Friendly plates off: the stock plate stays hidden (above) and nothing of ours is built for the unit.
        if Plates.FriendlyOff(unit) then return end

        local root = AcquireFrame()
        root.unit = unit
        root.fsPlate = plate
        Plates.Questie.plateRoots[plate] = root
        root:SetParent(plate)
        -- TOP + sizer-derived BOTTOM, see AnchorPlateRoot. UpdatePower's height
        -- changes only ever extend the bottom.
        AnchorPlateRoot(root, plate)
        Plates.ApplyScale(root, unit)
        Plates.SeatGlow(root)
        root:Show()

        FS.framesByUnit[unit] = root

        -- After root's own anchoring: the aura container hangs off root.healthBar. Auras row off: no container is taken.
        if Plates.S.auras then AttachAuraContainer(root, unit) end

        RefreshEngineDimCache()
        UpdateHealth(unit)
        UpdatePower(unit)
        UpdateFillColor(unit)
        UpdateGlowState(unit)
        UpdateRaidMarker(unit)
        UpdateName(unit)
        Plates.UpdateThreatText(unit)
        SyncDeadFlag(unit)
        UpdateQuestIcon(unit)
        UpdateAuraIcons(unit)
        -- Seed the cast bar in case the plate appeared mid-cast.
        RefreshPlateCast(unit)

        -- Questie's icon on this plate: seat it now if it is already there, and once more a frame later, since Questie's own
        -- NAME_PLATE_UNIT_ADDED handler may run after ours. Nothing is scheduled without Questie's plate icons.
        Plates.Questie.Adopt(root)
        if Plates.Questie.DrawsPlateIcons() and type(C_Timer) == "table" and type(C_Timer.After) == "function" then
            C_Timer.After(0, function()
                if FS.framesByUnit[unit] == root then Plates.Questie.Adopt(root) end
            end)
        end
    end
end

local function OnNamePlateAdded(unit)
    -- Guard against ADDED firing twice for the same unit token without an
    -- intervening REMOVED; without this the previously-acquired frame would
    -- never be returned to the pool.
    if FS.framesByUnit[unit] then
        ReleaseFrame(unit)
    end

    local plate = C_NamePlate.GetNamePlateForUnit(unit)
    -- Tracked with the plates off too, so switching them on can build on the plates that are up. A nil plate (one the
    -- addon may not touch, such as a friendly plate in an instance) is never built either way.
    FS.platesByUnit[unit] = plate
    if not plate or not Plates.on then return end

    Plates.Build(unit, plate)
end

local function OnNamePlateRemoved(unit)
    ReleaseFrame(unit)
    FS.platesByUnit[unit] = nil
end

-- The switch: one do-block exporting through Plates (file-scope locals are at the parse gate's limit).
do
    -- The switch as it stands now: the Nameplates module switch (live, so the store is what the plates follow). Without
    -- Core/ModuleSwitch.lua (a test world) the saved key is the switch, on unless saved off, and on while the config is not there.
    local function ReadPlatesSetting()
        local MS = FS.ModuleSwitch
        if MS then return MS.Wanted(Plates.MODULE) end
        local config = FS.Config
        if config and type(config.Get) == "function" then return config.Get(Plates.KEY) ~= false end
        return true
    end

    -- Applies the switch to every plate that is up, live: off releases each root (its aura container goes back to the
    -- pool, Questie's icon goes back to Questie), gives Blizzard's UnitFrame back (a plain Show, because Blizzard keeps
    -- that frame shown exactly while its unit exists) and unregisters every event; on registers the events, reads the
    -- plates that are up from the client (nothing tracked them while the events were off) and builds a root on each.
    -- Nothing here is protected, so it works in combat too. `Plates.on` is flipped first: the Show hook and HideBlizzardPlate
    -- read it, and the restore must not be hidden again by them.
    local function ApplyPlatesSetting()
        local on = ReadPlatesSetting()
        if on == Plates.on then return end
        Plates.on = on
        local units = {}
        if on then
            Plates.RegisterEvents()
            Plates.Discover()
            -- The first PLAYER_ENTERING_WORLD never reached a module that loaded off: its keys, its Questie and aura
            -- hooks and the target mark are set up now (a second call finds them done).
            Plates.EnterWorld()
            TopUpAuraPool()
            for unit in pairs(FS.platesByUnit) do units[#units + 1] = unit end
            for _, unit in ipairs(units) do
                local plate = FS.platesByUnit[unit]
                if plate and not FS.framesByUnit[unit] then Plates.Build(unit, plate) end
            end
            return
        end
        for unit in pairs(FS.framesByUnit) do units[#units + 1] = unit end
        for _, unit in ipairs(units) do
            ReleaseFrame(unit)
            local plate = FS.platesByUnit[unit]
            local unitFrame = plate and plate.UnitFrame
            -- pcall: a refusing frame must not stop the others.
            if unitFrame then pcall(unitFrame.Show, unitFrame) end
        end
        -- Nothing tracks the plates while the events are off, so what was tracked is let go (Plates.Discover reads it again).
        for unit in pairs(FS.platesByUnit) do FS.platesByUnit[unit] = nil end
        Plates.UnregisterEvents()
    end
    Plates.ApplySwitch = ApplyPlatesSetting

    -- The older per profile key changed (the Nameplates page row, a profile switch): it is a view of the module switch, so
    -- it writes that and the module switch's own change callback applies it.
    -- A profile switch is not a choice: the module switch of the profile now in use decides, so that profile's saved copy
    -- of the older key must not turn the plates off or on against it. The key is put back to the switch instead.
    function Plates.OnKeyChange(new)
        local MS, config = FS.ModuleSwitch, FS.Config
        if MS and config and type(config.Reapplying) == "function" and config.Reapplying() then
            Plates.MirrorSwitch(MS.Wanted(Plates.MODULE))
            return
        end
        if MS then
            MS.Set(Plates.MODULE, new ~= false)
        else
            ApplyPlatesSetting()
        end
    end

    -- The module switch changed (a power button, a profile switch): the older key follows, so the page row shows what the
    -- plates do.
    function Plates.MirrorSwitch(on)
        local config = FS.Config
        if config and type(config.Get) == "function" and type(config.Set) == "function" and config.Get(Plates.KEY) ~= on then
            config.Set(Plates.KEY, on)
        end
    end

    -- Defaults and change hooks of every key this module owns. FS.Config is not there when this file loads (.toc) and a
    -- test world may add it later still, so this runs at ADDON_LOADED and again from RegisterConfig; the second call finds it
    -- done. Not the target mark's value: that is read at PLAYER_ENTERING_WORLD, once the profile is known.
    local keysDone = false
    function Plates.RegisterKeys()
        if keysDone then return true end
        local config = FS.Config
        if not config or type(config.RegisterDefault) ~= "function" or type(config.OnChange) ~= "function" then return false end
        keysDone = true
        config.RegisterDefault(Plates.KEY, true)
        config.OnChange(Plates.KEY, Plates.OnKeyChange)
        -- The page's settings: defaults, then every key calls the same diff, which reads them all and applies what moved.
        for _, def in pairs(Plates.SETTINGS) do
            config.RegisterDefault(def.key, def.default)
            config.OnChange(def.key, Plates.ApplySettings)
        end
        return true
    end

    -- The saved settings are in only once the profile is known, so the first read of them waits for PLAYER_ENTERING_WORLD
    -- (or for the plates being switched on, which is later still).
    local registered = false
    function Plates.RegisterConfig()
        if registered or not Plates.RegisterKeys() then return end
        registered = true
        Plates.ApplySettings()
        ApplyPlatesSetting()
    end
end

-------------------------------------------------------------------------------
-- Event handling
-------------------------------------------------------------------------------

local eventFrame = CreateFrame("Frame")

-- Every event the plates listen to. Registered only while the module is on (Plates.RegisterEvents), so a module that is
-- off costs the client nothing; the one event this file always listens to is its own ADDON_LOADED (Plates.Boot).
Plates.EVENTS = {
    "NAME_PLATE_UNIT_ADDED",
    "NAME_PLATE_UNIT_REMOVED",
    "UNIT_HEALTH",
    "UNIT_MAXHEALTH",
    "UNIT_FACTION",
    "UNIT_FLAGS",
    "UNIT_POWER_UPDATE",
    "UNIT_MAXPOWER",
    "UNIT_DISPLAYPOWER",
    "PLAYER_TARGET_CHANGED",
    "RAID_TARGET_UPDATE",
    "QUEST_LOG_UPDATE",
    "QUEST_WATCH_UPDATE",
    "CVAR_UPDATE",
    -- Aura container pool prefill (TopUpAuraPool).
    "PLAYER_ENTERING_WORLD",
    "UNIT_THREAT_LIST_UPDATE",
    "UNIT_THREAT_SITUATION_UPDATE",
    -- Pool top-up after combat (container path), or the fallback row's rescan:
    -- aura reads are refused under combat lockdown (FS.AurasReadable), so a dot
    -- applied in combat and still running afterward is otherwise never drawn --
    -- mirrors TargetAuras.lua's own PLAYER_REGEN_ENABLED registration.
    "PLAYER_REGEN_ENABLED",
}

-- Guarded per-event: a missing event name on some client build must not abort
-- the whole registration block (mirrors StanceBar.lua/ActionBars.lua's own
-- RegisterEvents loop). The cast bar events (CAST_EVENTS) are their own list, declared up in Constants alongside the rest
-- of the cast-bar setup. The aura container updates itself (engine-side), so UNIT_AURA, which fires for every unit all the
-- time, is only worth listening to for the fallback row: from load without the template, or from the moment the container
-- path is given up (EngageAuraFallback, called by GiveUpAuraContainers).
function Plates.RegisterEvents()
    if Plates.eventsUp then return end
    Plates.eventsUp = true
    for _, event in ipairs(Plates.EVENTS) do
        pcall(eventFrame.RegisterEvent, eventFrame, event)
    end
    for _, event in ipairs(CAST_EVENTS) do
        pcall(eventFrame.RegisterEvent, eventFrame, event)
    end
    if not AuraContainersActive() then
        pcall(eventFrame.RegisterEvent, eventFrame, "UNIT_AURA")
    end
end

function Plates.UnregisterEvents()
    if not Plates.eventsUp then return end
    Plates.eventsUp = false
    for _, event in ipairs(Plates.EVENTS) do
        pcall(eventFrame.UnregisterEvent, eventFrame, event)
    end
    for _, event in ipairs(CAST_EVENTS) do
        pcall(eventFrame.UnregisterEvent, eventFrame, event)
    end
    pcall(eventFrame.UnregisterEvent, eventFrame, "UNIT_AURA")
end

-- This file loads before Core/ModuleSwitch.lua and Core/Config.lua (.toc), so the gate cannot be asked at file scope: the
-- file listens for its own ADDON_LOADED, which comes after every file has loaded (Plates.Boot).
pcall(eventFrame.RegisterEvent, eventFrame, "ADDON_LOADED")

-- The fallback row's regen rescan (the handler below) is refused while the client still says
-- auras are secret; the shared retry chain (Theme.lua) runs it again once reads work. The
-- container path draws engine-side and has nothing to rescan. This file loads BEFORE Theme.lua
-- (.toc), so FS.OnAurasReadable does not exist at file scope: it is registered once, from the
-- PLAYER_ENTERING_WORLD handler, which cannot run before every file has loaded.
local aurasReadableRegistered = false
local function RegisterAurasReadable()
    if aurasReadableRegistered then return end
    aurasReadableRegistered = true
    FS.OnAurasReadable(function()
        if AuraContainersActive() then return end
        for otherUnit in pairs(FS.framesByUnit) do
            UpdateAuraIcons(otherUnit)
        end
    end)
end

-- The container path was given up at runtime: register UNIT_AURA and give every
-- live plate that has no container its fallback row, scanned at once.
EngageAuraFallback = function()
    if Plates.eventsUp then pcall(eventFrame.RegisterEvent, eventFrame, "UNIT_AURA") end
    for unit, root in pairs(FS.framesByUnit) do
        if not root.auraContainer then
            EnsureAuraIcons(root)
            UpdateAuraIcons(unit)
        end
    end
end

-- Plate discovery, entering the world and the gate, defined here because they use the locals above.
do
    -- The plates that are up, from the client: nothing tracked them while the events were off. Only a client that has
    -- C_NamePlate.GetNamePlates is read; any other keeps what it has tracked.
    function Plates.Discover()
        local get = C_NamePlate and C_NamePlate.GetNamePlates
        if type(get) ~= "function" then return end
        local ok, list = pcall(get)
        if not ok or type(list) ~= "table" then return end
        for unit in pairs(FS.platesByUnit) do FS.platesByUnit[unit] = nil end
        for _, plate in ipairs(list) do
            local unit = type(plate) == "table" and plate.namePlateUnitToken or nil
            if type(unit) == "string" then FS.platesByUnit[unit] = C_NamePlate.GetNamePlateForUnit(unit) end
        end
    end

    -- Once per session the saved settings, the aura pool, the Questie and aura hooks and the target mark are set up; the
    -- second call finds the one time parts done. Runs at PLAYER_ENTERING_WORLD, or when the plates are switched on after
    -- that event has gone by.
    function Plates.EnterWorld()
        Plates.RegisterConfig()
        if Plates.on and Plates.S.auras then TopUpAuraPool() end
        RegisterAurasReadable()
        RegisterTargetMarkConfig()
        RefreshTargetMarks()
        -- Whether Questie draws plate icons changes across an instance door: the "!" follows.
        for otherUnit in pairs(FS.framesByUnit) do
            UpdateQuestIcon(otherUnit)
        end
    end

    -- The module is on at load: the plates are live and listen.
    function Plates.Start()
        Plates.on = true
        Plates.RegisterEvents()
    end

    -- ADDON_LOADED, once. The keys are registered always (the Config row of the older key must work with the plates off),
    -- the events only while on. The module switch is the gate; without it (a test world) the plates start at once.
    function Plates.Boot()
        if Plates.booted then return end
        Plates.booted = true
        Plates.RegisterKeys()
        local MS = FS.ModuleSwitch
        if not MS then
            Plates.Start()
            return
        end
        MS.OnChange(Plates.MODULE, function(on)
            Plates.MirrorSwitch(on)
            Plates.ApplySwitch()
        end)
        MS.WhenOn(Plates.MODULE, Plates.Start)
    end
end

eventFrame:SetScript("OnEvent", function(_, event, unit)
    -- ADDON_LOADED names the addon that loaded: this one is the gate's start.
    if event == "ADDON_LOADED" then
        if unit == Plates.addon then
            pcall(eventFrame.UnregisterEvent, eventFrame, "ADDON_LOADED")
            Plates.Boot()
        end
        return
    end

    -- PLAYER_TARGET_CHANGED carries no unit argument, so it has to be
    -- dispatched before the unit-based lookup below: targeting changes
    -- emphasis on both the old and new target plate, and dims/undims every
    -- other live plate at once.
    if event == "PLAYER_TARGET_CHANGED" then
        RefreshEngineDimCache()
        for otherUnit, root in pairs(FS.framesByUnit) do
            UpdateGlowState(otherUnit)
            -- Questie makes a plate's icon later than the plate when a quest changes; look again on each target change
            Plates.Questie.Adopt(root)
        end
        Plates.Questie.Reseat()
        return
    end

    -- RAID_TARGET_UPDATE also carries no unit argument, dispatched the same
    -- way: a marker placed/cleared on any unit fires it for every plate at once.
    if event == "RAID_TARGET_UPDATE" then
        for otherUnit in pairs(FS.framesByUnit) do
            UpdateRaidMarker(otherUnit)
        end
        return
    end

    -- QUEST_LOG_UPDATE/QUEST_WATCH_UPDATE carry no unit argument either
    -- (accepting/completing/abandoning a quest, or toggling its watch, changes
    -- which units are quest-relevant addon-wide) -- refresh every live plate's
    -- quest icon the same unitless way as the two events above.
    -- QUEST_LOG_UPDATE comes in bursts and the pass asks every plate about every
    -- quest (a tooltip read for each plate that is on none), so a burst is folded
    -- into one pass QUEST_REFRESH_DELAY later (2026-11-24 hitch audit).
    if event == "QUEST_LOG_UPDATE" or event == "QUEST_WATCH_UPDATE" then
        questCacheDirty = true
        if Plates.questRefreshQueued then return end
        if not (C_Timer and C_Timer.After) then
            Plates.RefreshAllQuestIcons()
            return
        end
        Plates.questRefreshQueued = true
        C_Timer.After(Plates.QUEST_REFRESH_DELAY, function()
            Plates.questRefreshQueued = false
            Plates.RefreshAllQuestIcons()
        end)
        return
    end

    -- PLAYER_ENTERING_WORLD carries no unit argument either: it prefills
    -- the aura container pool (a no-op without the template, or in combat) and, once,
    -- registers the fallback row's readable callback (Theme.lua is loaded by now).
    if event == "PLAYER_ENTERING_WORLD" then
        Plates.EnterWorld()
        return
    end

    -- PLAYER_REGEN_ENABLED also carries no unit argument. With containers it
    -- tops the pool back up (an empty pool in combat had to build one under
    -- pcall) and gives every plate that was refused a container in the fight
    -- another attach (RetryBareAuraPlates); with the fallback row it
    -- refreshes the dots on every live plate when lockdown lifts, same
    -- reasoning as TargetAuras.lua's own handler:
    -- without it an aura applied in combat and still running afterward would
    -- never be drawn until some later, unrelated UNIT_AURA fires.
    if event == "PLAYER_REGEN_ENABLED" then
        auraAttachRefusedInCombat = false
        if not Plates.on then return end
        if AuraContainersActive() then
            -- Auras row off: no container is wanted, so none is built or retried.
            if Plates.S.auras then
                TopUpAuraPool()
                RetryBareAuraPlates()
            end
        else
            for otherUnit in pairs(FS.framesByUnit) do
                UpdateAuraIcons(otherUnit)
            end
        end
        return
    end

    if not unit then return end

    if event == "NAME_PLATE_UNIT_ADDED" then
        OnNamePlateAdded(unit)
    elseif event == "NAME_PLATE_UNIT_REMOVED" then
        OnNamePlateRemoved(unit)
    elseif event == "UNIT_HEALTH" or event == "UNIT_MAXHEALTH"
        or event == "UNIT_FACTION" or event == "UNIT_FLAGS" then
        -- A unit can turn friendly or hostile (a duel, a flag): with friendly plates smaller or off its plate is rescaled,
        -- dropped or built. The player's own token moves every plate at once.
        if Plates.S.friendly ~= "same" and (event == "UNIT_FACTION" or event == "UNIT_FLAGS") then
            if unit == "player" then
                for otherUnit in pairs(FS.platesByUnit) do Plates.Refit(otherUnit) end
            elseif FS.platesByUnit[unit] then
                Plates.Refit(unit)
            end
        end
        if unit == "player" and (event == "UNIT_FACTION" or event == "UNIT_FLAGS") then
            -- Fires on the player's own token (duel start, PvP flag toggle),
            -- which flips UnitCanAttack for every plate at once but has no
            -- plate of its own -- refresh every live plate instead of just this unit.
            for otherUnit in pairs(FS.framesByUnit) do
                UpdateHealth(otherUnit)
                UpdateFillColor(otherUnit)
                UpdateGlowState(otherUnit)
                UpdateName(otherUnit)
                -- No quest icon pass: the player's own flags (they flip on every
                -- combat enter and exit) do not change which mobs are on a quest.
            end
        elseif FS.framesByUnit[unit] then
            UpdateHealth(unit)
            UpdateFillColor(unit)
            UpdateGlowState(unit)
            UpdateName(unit)
            -- Quest relevance does not follow ordinary health ticks: a faction
            -- or flag change, or the unit dying, can move it.
            if event == "UNIT_FACTION" or event == "UNIT_FLAGS" then
                UpdateQuestIcon(unit)
            elseif SyncDeadFlag(unit) then
                UpdateQuestIcon(unit)
            end
        end
    elseif event == "UNIT_THREAT_LIST_UPDATE" or event == "UNIT_THREAT_SITUATION_UPDATE" then
        -- Carries a unit arg like UNIT_HEALTH (no "player"-token case to
        -- special-case here) -- refresh the fill and name so engagement color
        -- follows threat as it shifts, e.g. pulling aggro off the tank.
        if FS.framesByUnit[unit] then
            UpdateFillColor(unit)
            UpdateName(unit)
            Plates.UpdateThreatText(unit)
        end
    elseif event == "UNIT_AURA" then
        if FS.framesByUnit[unit] then
            UpdateAuraIcons(unit)
        end
    elseif event == "UNIT_POWER_UPDATE" then
        UpdatePowerValue(unit)
    elseif event == "UNIT_MAXPOWER" or event == "UNIT_DISPLAYPOWER" then
        UpdatePower(unit)
    elseif event == "UNIT_SPELLCAST_START" or event == "UNIT_SPELLCAST_CHANNEL_START"
        or event == "UNIT_SPELLCAST_DELAYED" or event == "UNIT_SPELLCAST_CHANNEL_UPDATE" then
        -- Cheap no-op via FS.framesByUnit for a unit without a plate; a cast
        -- on some other tracked unit (e.g. "player") has no plate frame to update.
        if FS.framesByUnit[unit] then
            RefreshPlateCast(unit)
        end
    elseif event == "UNIT_SPELLCAST_STOP" or event == "UNIT_SPELLCAST_FAILED"
        or event == "UNIT_SPELLCAST_INTERRUPTED" or event == "UNIT_SPELLCAST_CHANNEL_STOP" then
        -- Re-query via RefreshPlateCast rather than hiding unconditionally: a
        -- stale STOP delivered after the next cast's START would otherwise
        -- hide a cast that is actually still live. RefreshPlateCast already
        -- hides when UnitCastingInfo/UnitChannelInfo find nothing, same as
        -- CastBars.lua's own RefreshCast.
        if FS.framesByUnit[unit] then
            RefreshPlateCast(unit)
        end
    elseif event == "UNIT_SPELLCAST_INTERRUPTIBLE" or event == "UNIT_SPELLCAST_NOT_INTERRUPTIBLE" then
        -- Plain event-name logic, not a value read -- the event ITSELF carries
        -- the interruptible state, so there is nothing secret to guard here.
        local root = FS.framesByUnit[unit]
        if root then
            root.castBar.shield:SetAlpha(event == "UNIT_SPELLCAST_NOT_INTERRUPTIBLE" and 1 or 0)
        end
    elseif event == "CVAR_UPDATE" then
        -- CVAR_UPDATE's second arg is the CVar name, not a unit token -- reuses
        -- the `unit` param purely because this handler is shared. Filtered so
        -- an unrelated CVar change doesn't force a full-plate refresh.
        local cvarName = unit and unit:lower()
        if cvarName == "nameplatenotselectedalpha" then
            RefreshEngineDimCache()
            for otherUnit in pairs(FS.framesByUnit) do
                UpdateGlowState(otherUnit)
            end
        end
    end
end)

-- /stu targetmark [on|off] (also /fsplate targetmark [on|off]): shows, sets or (no word) toggles the opt-in Target
-- Mark (see TARGET_MARK_KEY).
local function TargetMarkCommand(word)
    local config = FS.Config
    local say = function(text) print("|cff22e0ffForever STUwave|r: " .. text) end
    if not config or type(config.Set) ~= "function" then
        say("settings are not loaded yet.")
        return
    end
    if word ~= "" and word ~= "on" and word ~= "off" then
        say("/stu targetmark [on|off]   (Target Mark is " .. (TargetMarkEnabled() and "on" or "off") .. ")")
        return
    end
    local on = word == "on" or (word == "" and not TargetMarkEnabled())
    if not config.Set(TARGET_MARK_KEY, on) then
        say("settings are read-only this session.")
        return
    end
    say("Target Mark " .. (TargetMarkEnabled() and "on" or "off"))
end

SLASH_FSSTU1 = "/stu"
SlashCmdList["FSSTU"] = function(msg)
    local sub, word = (msg or ""):lower():match("^%s*(%a+)%s*(%a*)%s*$")
    if sub == "targetmark" then
        TargetMarkCommand(word)
    else
        print("|cff22e0ffForever STUwave|r: /stu targetmark [on|off]")
    end
end

-- /fsplate: reads back the plate's pixel scale for the target plate and one non-target plate,
-- plus which fill erase each bar uses (nineslice = Theme.AddCutFillErase, quads = the unit-sized
-- fallback), so the corner fix can be checked against a screenshot. Read-only; every value is a
-- plain number or "n/a".
SLASH_FSPLATE1 = "/fsplate"
SlashCmdList["FSPLATE"] = function(msg)
    local sub, word = (msg or ""):lower():match("^%s*(%a+)%s*(%a*)%s*$")
    if sub == "targetmark" then
        TargetMarkCommand(word)
        return
    end
    local theme = FS.Theme
    local function num(v)
        if type(v) == "number" and not FS.IsSecret(v) then return string.format("%.3f", v) end
        return "n/a"
    end
    local function line(label, root)
        local pixel, factor, eff = PlatePixelSize(root)
        -- unitPx is screen pixels per plate unit; deltaAt1Texel is the bar inset (1 unit) in slice
        -- texels IF one texel were one pixel. The real texel size is not readable from Lua (measure it
        -- off a screenshot); the root-anchored erase does not depend on it, this is for the record.
        print(string.format("stuwave://plate %s effScale=%s scaleFactor=%s unitStep=%s strokeChamferUnits=%s unitPx=%s deltaAt1Texel=%s erase=%s",
            label, num(eff), num(factor), num(pixel),
            pixel and num(theme.SLICE_MARGIN * pixel) or "n/a",
            pixel and num(1 / pixel) or "n/a", pixel and num(theme.BAR_FILL_INSET / pixel) or "n/a",
            root.healthBar and root.healthBar.fsFillErase and "nineslice" or "quads"))
    end
    local physical = "n/a"
    if type(GetPhysicalScreenSize) == "function" then
        local ok, _, h = pcall(GetPhysicalScreenSize)
        if ok then physical = num(h) end
    end
    print(string.format("stuwave://plate SLICE_MARGIN=%s physicalHeight=%s UIParentEffScale=%s",
        tostring(theme.SLICE_MARGIN), physical, num(UIParent and UIParent:GetEffectiveScale())))
    local shownTarget, shownOther
    for unit, root in pairs(FS.framesByUnit) do
        local okT, isTarget = pcall(UnitIsUnit, unit, "target")
        isTarget = okT and not FS.IsSecret(isTarget) and isTarget
        if isTarget and not shownTarget then
            shownTarget = true
            line("target " .. unit, root)
        elseif not isTarget and not shownOther then
            shownOther = true
            line("other " .. unit, root)
        end
    end
    if not shownTarget then print("stuwave://plate no target plate is up") end
    if not shownOther then print("stuwave://plate no non-target plate is up") end
end
