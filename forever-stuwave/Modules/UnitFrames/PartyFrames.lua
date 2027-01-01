-- Forever STUwave: Party Frames
-- Five custom rows (player, party1-4), each its own SecureUnitButtonTemplate
-- button built the same way UnitFrames.lua builds PLAYER/TARGET -- explicit
-- secure attributes, a non-secure `visual` child for chrome, RegisterUnitWatch
-- for the four party rows. NOT SecureGroupHeaderTemplate: the healer wants a
-- fixed row order (self first) rather than raid-roster-driven reordering.
-- This is interface 16001 (a 12.0-era modern engine); every possibly-
-- missing API (role assignment, pet events) is feature-detected/pcall-guarded
-- at the call site rather than gated on a version/build check.

local _, FS = ...

-- Chrome helpers/constants shared with the other component skins live in
-- Theme.lua (loaded before this file, see the .toc); localized here for
-- call-site brevity.
local ApplyFontGeneric = FS.Theme.ApplyFontGeneric
local ApplyMono = FS.Theme.ApplyMono
local AddRoundedFill = FS.Theme.AddRoundedFill
local SkinButton = FS.Theme.SkinButton
local COLOR_BORDER = FS.Theme.COLOR_BORDER
local COLOR_BAR_TRACK = FS.Theme.COLOR_BAR_TRACK
local COLOR_HEALTH = FS.Theme.COLOR_HEALTH
local COLOR_POWER = FS.Theme.COLOR_POWER
local COLOR_STEEL = FS.Theme.COLOR_STEEL
local COLOR_MUTED = FS.Theme.COLOR_MUTED
local FONT_MONO = FS.Theme.FONT_MONO
local FLAT_TEXTURE = FS.Theme.FLAT_TEXTURE
local GLOW_EDGE_TEXTURE = FS.Theme.GLOW_EDGE_TEXTURE
local COLOR_HEAL = FS.Theme.COLOR_HEAL
local COLOR_RED = FS.Theme.COLOR_RED
local HATCH_TEXTURE = FS.Theme.HATCH_TEXTURE

-- Shared 12.0 secret-value guard (see Theme.lua); FS is captured above.
local IsSecret = FS.IsSecret

-- Secure-frame scaffolding shared across UnitFrames/PartyFrames/CastBars/Buffs
-- (see FrameHelpers.lua); localized here for call-site brevity. Dim, not
-- hide: party member/pet frames are Edit Mode UnitFrame system members too
-- (Enum.EditModeUnitFrameSystemIndices.Party), so Hide()+HookScript would
-- taint them the same way it did BuffFrame/DebuffFrame (see Buffs.lua).
-- In borrow mode (FrameExtras.Borrow) a compact frame that carries aura icons keeps its events; everything else is swept as ever.
local DimBlizzardFrame = function(frame)
    local borrow = FS.FrameExtras and FS.FrameExtras.Borrow
    if borrow and borrow.Dim(frame) then return end
    return FS.FrameHelpers.DimBlizzardFrame(frame)
end
local SetTipSpell = FS.FrameHelpers.SetTipSpell

-- The laser rail builder and its retint/desaturate/gradient helpers live in
-- FrameHelpers.lua (shared with other modules); the party-specific sizes and
-- alphas are passed in through RAIL_POWER_SPEC / RAIL_HEALTH_SPEC below.
local CreateLaserRail = FS.FrameHelpers.CreateLaserRail
local SetLaserRailColor = FS.FrameHelpers.SetLaserRailColor
local SetLaserRailDesaturated = FS.FrameHelpers.SetLaserRailDesaturated
local SetRailGradient = FS.FrameHelpers.SetRailGradient

-------------------------------------------------------------------------------
-- Game-semantic locals (per addon CLAUDE.md: redeclare these per file, do not
-- push them onto Theme.lua)
-------------------------------------------------------------------------------

local CLASS_ICON_ATLAS = "Interface\\WorldStateFrame\\Icons-Classes"
local GetUnitName = _G["GetUnitName"]

-- Role tag letter and colour (mockup P_ROLEC): tank cyan, healer #39ff14, damage red. A role not
-- listed (NONE) hides the tag.
local ROLE_STYLE = {
    TANK    = { "T", COLOR_POWER },
    HEALER  = { "H", COLOR_HEAL },
    DAMAGER = { "D", COLOR_RED },
}

-- Keyed by the numeric UnitPowerType() return (stable across power tokens);
-- unlisted/unknown power types (including Mana, 0) use the theme's cyan
-- COLOR_POWER. The table lives in FrameHelpers so PetFrame shares it.
local POWER_COLORS = FS.FrameHelpers.POWER_COLORS

-- Dispel capability. DISPELS.CLASS maps class token -> dispel type -> { { spellId, name }, ... },
-- every spell that removes that type: the type counts only once the player KNOWS one of them
-- (a Paladin has no Magic dispel before Cleanse at 42, a Priest none before Dispel Magic).
-- Classes absent from the map have no raid dispel. Spell ids, each checked against its Wowhead
-- TBC Classic spell page (www.wowhead.com/tbc/spell=<id>):
--   Paladin Purify 1152 (Poison, Disease), Cleanse 4987 (Poison, Disease, Magic)
--   Priest  Dispel Magic 527 and 988 (Magic), Cure Disease 528, Abolish Disease 552
--   Druid   Remove Curse 2782, Cure Poison 8946, Abolish Poison 2893
--   Mage    Remove Lesser Curse 475 (called Remove Curse in later builds, same id)
--   Shaman  Cure Poison 526, Cure Disease 2870
-- The name is the fallback when a rank id is missing here: it resolves to the id the spellbook
-- holds. DISPELS.cache (the known set) is filled lazily by DISPELS.Set, defined below
-- IsKnownSpellId, and dropped by the spellbook events wired in Init.
local DISPELS = {
    CLASS = {
        PRIEST = {
            Magic   = { { 527, "Dispel Magic" }, { 988, "Dispel Magic" } },
            Disease = { { 528, "Cure Disease" }, { 552, "Abolish Disease" } },
        },
        DRUID = {
            Curse  = { { 2782, "Remove Curse" } },
            Poison = { { 8946, "Cure Poison" }, { 2893, "Abolish Poison" } },
        },
        PALADIN = {
            Magic   = { { 4987, "Cleanse" } },
            Disease = { { 1152, "Purify" }, { 4987, "Cleanse" } },
            Poison  = { { 1152, "Purify" }, { 4987, "Cleanse" } },
        },
        MAGE = {
            Curse = { { 475, "Remove Lesser Curse" } },
        },
        SHAMAN = {
            Poison  = { { 526, "Cure Poison" } },
            Disease = { { 2870, "Cure Disease" } },
        },
    },
}

-- Cleansable-but-unrecognized-type tint: used when a debuff is cleansable
-- but GetDispelColor has no color for its dispelType (e.g. an empty
-- dispelType on the RAID filter path), so the dispel halo never falls back to
-- looking untinted/clean while a debuff icon is showing.
local COLOR_CLEANSABLE_UNKNOWN = { 0.85, 0.80, 0.95, 1 }

-- The player's class token. Every class read in this file goes through here, so this is the
-- single seam a later override (e.g. an FS.PlayerClass hook) would replace; none exists yet.
-- Note PLAYER_BUFFS below is still read once at load, so an override would not retarget it.
local function PlayerClass()
    return select(2, UnitClass("player"))
end

-------------------------------------------------------------------------------
-- Layout constants. FS.Layout.party (Layout.lua) is the single source of
-- truth for the container's anchor/size; width/height are read here (module
-- load time) since MEMBER_WIDTH below depends on them, while the anchor
-- point itself is applied in Init via FS.Layout.Apply.
-------------------------------------------------------------------------------

local CONTAINER_WIDTH  = FS.Layout.party.w
local CONTAINER_HEIGHT = FS.Layout.party.h
local ROW_COUNT = 5

-- Inset of the rows from the container edge on all four sides (mock: .party padding:8px).
-- Box-matched draws no panel-level chrome; each row and pet column carries its own box.
local PANEL_PAD = 8

local ROW_GAP = 4
local ROW_HEIGHT = (CONTAINER_HEIGHT - 2 * PANEL_PAD - (ROW_COUNT - 1) * ROW_GAP) / ROW_COUNT

local PET_WIDTH   = 24
local PET_FILL_INSET = 1
local ROW_GAP_X   = 4 -- gap between the member row and its pet slot
local MEMBER_WIDTH = CONTAINER_WIDTH - (2 * PANEL_PAD) - PET_WIDTH - ROW_GAP_X

local PAD_X = 2 -- member row internal horizontal inset

local NAME_ROW_HEIGHT = 16
local NAME_GAP        = 1

-- Box-matched chrome (mockup 'bx': pRowBack, pPet, pBoxEdge), in design px = content units.
-- Member box and pet box both start BOX_TOP below the row top (under the 16 high header and its
-- 1px gap) and run to the row bottom, so the header floats above them.
local BOX_TOP        = 17
local BOX_HEIGHT     = ROW_HEIGHT - BOX_TOP
local BOX_CHAMFER    = 6
-- rgba(13,6,32) at .85, drawn by the mockup at .82: .85 x .82.
local BOX_FILL       = { 0.051, 0.024, 0.125, 0.697 }
-- Edge: AddRoundedFill/SkinButton are the cut helpers; the glow is the baked slice (4 px pad,
-- Theme.SLICE_CUT2_GLOW_PAD), so only its alpha is ours. The mockup's glow weight is .8; this is
-- the same ~.5 the pet column uses.
local BOX_GLOW_ALPHA = 0.5
-- Dead, ghost and offline rows swap the solid edge for dashes (mockup: dash 4, gap 3, alpha .7).
local BOX_DASH_SIZE  = 4
local BOX_DASH_GAP   = 3
local BOX_DASH_ALPHA = 0.7

-- The red edge layer's alpha is a Step curve over the health FRACTION (see UpdateRowLowHealth):
-- 1 at or below this, 0 above; the base edge takes the inverse so a low row's edge is red only.
-- EPSILON puts the step just past it so exactly 35% still counts.
local LOW_HP_FRACTION = 0.35
local LOW_HP_EPSILON  = 0.0005

-- Pet column box (mockup pPet 'bx'): the same BOX_TOP..row bottom span, chamfer 4, fill
-- rgba(13,6,32,.85) with the pink health fill inset PET_FILL_INSET inside it. The mockup draws
-- the box at pA(.9) while a pet exists (.85 x .9 = .765) and at pA(.5) when there is none, so the
-- placeholder keeps the full .85 and takes PET_EMPTY_ALPHA from its frame (.425).
local PET_CHAMFER    = 4
local PET_FILL       = { 0.051, 0.024, 0.125, 0.765 }
local PET_EMPTY_FILL = { 0.051, 0.024, 0.125, 0.85 }
local PET_PINK_ALPHA = 0.95  -- mockup pPetFill pA(.95)
local PET_EDGE_ALPHA = 0.85  -- cyan edge (purple when targeted) with the BOX_GLOW_ALPHA glow while a pet exists
local PET_EMPTY_ALPHA = 0.5  -- the dashed steel placeholder (fill and dashes) when there is none
local PET_DASH_SIZE  = 3
local PET_DASH_GAP   = 3
-- "PET" label above the box: mono 6.5, --muted at .8, baseline 3.5 above the box top. A
-- FontString anchors by its bottom edge, not its baseline, so the gap is that 3.5 less an
-- estimated 1.3 descender (not measured; check in game).
local PET_LABEL_SIZE  = 6.5
local PET_LABEL_ALPHA = 0.8
local PET_LABEL_GAP   = 2.2

-- Laser rail tuning, shared by the power and health rails (handed to
-- FrameHelpers.CreateLaserRail through the specs below).
local RAIL_CORE_HEIGHT = 9     -- fill and track line thickness; each rail's shell is exactly this tall
local RAIL_PAIR_GAP    = 4     -- space between the HP core's bottom edge and the mana core's top edge
-- The HP + mana pair is centered in the space under the name row (from
-- NAME_GAP below it down to the row bottom). RAIL_PAIR_TOP is the HP shell's
-- offset below the name row; the mana shell then hangs RAIL_PAIR_GAP under it.
local RAIL_PAIR_HEIGHT = 2 * RAIL_CORE_HEIGHT + RAIL_PAIR_GAP
local RAIL_PAIR_TOP    = NAME_GAP + (ROW_HEIGHT - NAME_ROW_HEIGHT - NAME_GAP - RAIL_PAIR_HEIGHT) / 2
local RAIL_BLOOM_SIZE  = 4     -- glow_edge strip thickness above and below the core
local RAIL_SPARK_SIZE  = 16    -- glow_round spark centered on the fill's leading edge
local RAIL_TRACK_ALPHA = 0.18  -- dim track alpha at its center (0 at both outer ends)
local RAIL_TAIL_ALPHA  = 0.35  -- core gradient alpha at the fill's left end (1 at the tip)
local RAIL_BLOOM_ALPHA = 0.45
local RAIL_SPARK_ALPHA = 0.9

-- Health laser rail tuning: the health rail is built from the power rail's
-- recipe (the RAIL_* values above) in class color. Only the halo is its own:
-- the static dispel glow wrapping the whole HP + mana pair (CreateDispelHalo,
-- TintHealthDispel), placed just outside the bloom (RAIL_BLOOM_SIZE).
local RAIL_HALO_SIZE = 4
local RAIL_HALO_ALPHA = 0.8

-- Incoming-heal / absorb overlays on the HP rail. Same values UnitFrames.lua
-- uses (its COLOR_HEAL_OVERLAY / COLOR_ABSORB_OVERLAY), duplicated here per the
-- addon's per-file convention so the two read the same: solid #39ff14 heal at
-- 0.92, white tint for the hatch texture whose own alpha carries the stripes.
local COLOR_HEAL_OVERLAY   = { COLOR_HEAL[1], COLOR_HEAL[2], COLOR_HEAL[3], 0.92 }
local COLOR_ABSORB_OVERLAY = { 1, 1, 1, 0.9 }
local HEAL_GLOW_WIDTH      = 6    -- small ADD glow on the heal segment's trailing edge
local HEAL_GLOW_ALPHA      = 0.6

local HP_TEXT_SIZE = 14

-- Box-matched header (mockup pClassTile / pRoleTag / pHead 'bx'), in the content host's design
-- units, measured from the header's (nameRow's) top-left. Left to right: the 16 class plate, the
-- role tag 3 right of it, the name 3 right of the tag (the SAME x whether or not the tag shows, so
-- names line up); at the right edge the LOW tag and the "LV n" text. Theme.SnapCut returns the
-- largest baked size at or below the request, from {2, 3, 4, 6}: the plate takes the mockup's 3,
-- and the tags' 4 was chosen over 3 deliberately (4 is Theme.CutSize(12), a baked size).
local HEADER = {
    TILE = 16, TILE_CHAMFER = 3, TILE_FILL = { 0.024, 0.012, 0.071, 0.85 * 0.9 }, TILE_STROKE_ALPHA = 0.85,
    TAG_W = 13, TAG_H = 12, TAG_TOP = 2, TAG_GAP = 3, TAG_CHAMFER = 4, TAG_STROKE_ALPHA = 0.9,
    TAG_FILL = { 0.051, 0.024, 0.125, 0.95 * 0.95 }, -- mockup pA(.95) x rgba(13,6,32,.95)
    ALERT_BACKING = { 0.024, 0.012, 0.071, 1 },   -- the opaque backing behind an alert icon
    NAME_GAP = 3, NAME_ALPHA = 0.95,
    -- Level text hangs 1 past the rail's right edge. The LOW tag's right edge sits LOW_GAP left of
    -- the rail edge + 1 with no level, and a further LEVEL_RESERVE (the mockup's fixed 36, room for
    -- "LV 59" with air) left of that while the level shows, so the tag never jumps between levels.
    RIGHT_EDGE = 1, LOW_W = 25, LOW_GAP = 2, LEVEL_RESERVE = 36,
    -- The name runs up to the level text's left edge (the rail edge + 1 with no level) less
    -- NAME_RIGHT_GAP. A name too wide for that shrinks from NAME_SIZE to NAME_FLOOR in half pixel steps,
    -- then the FontString's own width truncates it.
    NAME_RIGHT_GAP = 6, NAME_SIZE = 10.5, NAME_FLOOR = 9,
}
-- The dark ground colours above (the row box, the pet column, the header tile and tags, an alert icon's backing) are Synthwave's
-- near-black violets: a picked theme binds each to its bar track (rgb written in place at the swap, the alpha kept), Synthwave
-- keeps the numbers. A block, not a local helper: this file is held at its file scope local count.
do
    local T = FS.Theme
    if T and type(T.bound) == "table" and type(T.Bind) == "function" then
        for _, t in ipairs({ BOX_FILL, PET_FILL, PET_EMPTY_FILL, HEADER.TILE_FILL, HEADER.TAG_FILL, HEADER.ALERT_BACKING }) do
            T.Bind(t, "COLOR_BAR_TRACK")
        end
    end
end

-- The header row's width (a row is MEMBER_WIDTH wide, the row inset PAD_X each side) and where the
-- name starts in it: after the class plate, the role tag and the gaps.
local NAME_ROW_WIDTH = MEMBER_WIDTH - 2 * PAD_X
local NAME_LEFT = HEADER.TILE + HEADER.TAG_GAP + HEADER.TAG_W + HEADER.NAME_GAP
local FitRowName

local ROW_DEFS = {
    { unit = "player", petUnit = "pet" },
    { unit = "party1", petUnit = "partypet1" },
    { unit = "party2", petUnit = "partypet2" },
    { unit = "party3", petUnit = "partypet3" },
    { unit = "party4", petUnit = "partypet4" },
}

-- ALERTS LIVE OUTSIDE THE PANEL, 2026-09-21 (the player's call).
--
-- Cleansable debuffs and a MISSING party buff appear in a tray just
-- outside the container's LEFT edge, level with the member's row. Two earlier
-- attempts both put them INSIDE: side columns, which cut a 162px row's health
-- bar down to 69px, and then overlaying the bar's ends, which kept the width
-- but still let row content depend on what is happening to the party.
--
-- Outside solves the real problem: the panel occupies exactly the same pixels
-- whether nobody has a debuff or everybody does, so nothing reflows and the
-- health bar is always the full width of the row. Player: "stuff that i can
-- cleanse or fort falling off should show up outside the party bounding box by
-- the party member that way the size is always the same."
--
-- Left side, not right (moved 2026-10-03): in the Gunsight HUD the panel's right
-- edge is exactly where the left cast tape sits, so a right-hand tray stuck into
-- the cast bar. Nothing sits left of the party panel. The tray is mirrored:
-- icons right-aligned against the panel's left edge, slot 1 nearest the panel,
-- later slots stepping away from it.
local ALERT_ICON_SIZE  = 22
local ALERT_GAP        = 3
local ALERT_TRAY_INSET = 6   -- clear of the panel's border and glow
-- The tray's pool: Style.alertMax (1 to 5, 3 today) of these show. Cleansables first (all but one slot), then missing party buffs.
local MAX_ALERT_ICONS  = 5

-- Mirrors Buffs.lua's MAX_DEBUFF_SLOTS/MAX_BUFF_SLOTS scan bounds.
local MAX_PARTY_DEBUFF_SLOTS = 16
local MAX_PARTY_BUFF_SLOTS   = 32

-- Dim red "needs it" look (Part C missing-buff state): the buff's spell icon tinted this colour.
local MAINT_MISSING_COLOR = { 0.55, 0.12, 0.12, 0.55 }

-- Alert tile ring and glow alphas. A cleansable debuff tile wears its dispel colour at the
-- ring/glow alphas SkinButton gives a fresh tile (1 and its 0.35 default glow); a missing-buff
-- tile wears Theme.COLOR_RED, a touch under full so the ring reads as a warning rather than a
-- solid frame, with a stronger glow so it carries from across the screen. Every tile is retinted
-- on every paint, because the pool reuses a tile between the two uses.
local ALERT_RING_ALPHA = 1
local ALERT_GLOW_ALPHA = 0.35
local ALERT_RING_ALPHA_MISSING = 0.95
local ALERT_GLOW_ALPHA_MISSING = 0.5

-- Party buffs the player can provide, per class token. The tray alerts only for
-- a buff the player KNOWS (spellbook check) and has enabled, and only when the
-- unit lacks it (an up buff never alerts, whatever time it has left: the player, "we don't have
-- to show it if it is there"). `names` is every aura name that satisfies it, from ANY caster:
-- the single-target name first, then the group version (a Prayer of Fortitude from another
-- priest covers Power Word: Fortitude).
-- `spell` is the name used for the known check and the icon. Names are ENGLISH
-- only (deriving them from spell ids is out of scope), so a non-English client
-- resolves no buff and gets no alerts. A class with no
-- entry (Warlock, ...) gets no buff alerts at all. `default` is the on/off state
-- before ForeverSTUwaveDB.partyBuffs[key] overrides it (/fsparty buff <key> on|off).
local PARTY_BUFFS = {
    PRIEST = {
        { key = "fortitude", spell = "Power Word: Fortitude", default = true,
          names = { "Power Word: Fortitude", "Prayer of Fortitude" } },
        { key = "spirit", spell = "Divine Spirit", default = true,
          names = { "Divine Spirit", "Prayer of Spirit" } },
        { key = "shadowprot", spell = "Shadow Protection", default = false,
          names = { "Shadow Protection", "Prayer of Shadow Protection" } },
    },
    MAGE = {
        { key = "intellect", spell = "Arcane Intellect", default = true,
          names = { "Arcane Intellect", "Arcane Brilliance" } },
    },
    DRUID = {
        { key = "motw", spell = "Mark of the Wild", default = true,
          names = { "Mark of the Wild", "Gift of the Wild" } },
    },
}
for _, list in pairs(PARTY_BUFFS) do
    for _, buff in ipairs(list) do
        buff.nameSet = {}
        for _, n in ipairs(buff.names) do buff.nameSet[n] = true end
    end
end
local PLAYER_BUFFS = PARTY_BUFFS[PlayerClass()]

-- Dead/ghost/offline row-state treatment (Part D). Grey, not an alert color --
-- this replaces the numeric HP reading with a plain status label, and must
-- not compete with the alert tray's red / dispel-colour cues.
local STATE_BAR_COLOR    = { 0.35, 0.35, 0.35, 1 }
local STATE_ROW_ALPHA    = 0.55
local STATE_DEAD_TEXT    = "Dead"
local STATE_GHOST_TEXT   = "Ghost"
local STATE_OFFLINE_TEXT = "Offline"

-------------------------------------------------------------------------------
-- Feature detection (module scope, checked once)
-------------------------------------------------------------------------------

-- One table, not one file-scope local per flag: the file is one Lua function with a
-- 200-local limit and parse-gate.py fails it at 190.
local HAS = {}
HAS.ROLE_API = type(UnitGroupRolesAssigned) == "function"
HAS.GET_UNIT_NAME = type(GetUnitName) == "function"
HAS.CLASS_ICON_TCOORDS = type(CLASS_ICON_TCOORDS) == "table"
HAS.UNIT_HEALTH_PERCENT = type(UnitHealthPercent) == "function"
HAS.PERCENT_CURVE_API = type(C_CurveUtil) == "table" and type(C_CurveUtil.CreateCurve) == "function"
    and type(Enum) == "table" and type(Enum.LuaCurveType) == "table"
    and Enum.LuaCurveType.Linear ~= nil

-- Mirrors UnitFrames.lua's class-color lookup (RAID_CLASS_COLORS[classFile]),
-- reused here rather than inventing a second lookup path (e.g. C_ClassColor).
HAS.RAID_CLASS_COLORS = type(RAID_CLASS_COLORS) == "table"

-- GetMaxPlayerLevel is not confirmed present on every build this addon
-- targets; feature-detected once and falls back to the current expansion's
-- level cap (60) so the level text still hides correctly at max level.
local MAX_PLAYER_LEVEL = (type(GetMaxPlayerLevel) == "function" and GetMaxPlayerLevel()) or 60

-- Range has no dedicated event, so out-of-range dimming is polled on a
-- ticker (see Init) instead of driven by UnitEvent registration. Both APIs
-- are feature-detected; if UnitInRange is absent this addon leaves every
-- row at full alpha rather than guessing at range.
HAS.UNIT_IN_RANGE = type(UnitInRange) == "function"
HAS.C_TIMER_TICKER = type(C_Timer) == "table" and type(C_Timer.NewTicker) == "function"

-- Optimistic: the "RAID" aura filter is tried first every scan (see
-- ScanDebuffs) and permanently disabled the first time it proves unreliable
-- (returns MORE results than an unfiltered HARMFUL scan, which a correctly
-- behaving subset filter never should), falling back to the dispel set (DISPELS).
HAS.RAID_FILTER = true

-- Dead/ghost/offline predicates (UpdateRowHealth, below). Per the addon's
-- secret-value audit these three are PLAIN (not on the health/power/absorbs/
-- range secret list), so they are truth-tested directly with no IsSecret
-- guard -- only their presence on this client is in question.
HAS.UNIT_IS_DEAD_OR_GHOST = type(UnitIsDeadOrGhost) == "function"
HAS.UNIT_IS_GHOST = type(UnitIsGhost) == "function"
HAS.UNIT_IS_CONNECTED = type(UnitIsConnected) == "function"

-- Incoming-heal / absorb reads for the HP rail overlays. Each missing API
-- disables its own overlay (nil in CreateHealthOverlays, no-op in the update)
-- and latch-logs once at module load; FS.LogDegradeOnce does not dedupe, so
-- this load-time branch runs exactly once per API.
HAS.INCOMING_HEALS = type(UnitGetIncomingHeals) == "function"
HAS.TOTAL_ABSORBS = type(UnitGetTotalAbsorbs) == "function"
if not HAS.INCOMING_HEALS then
    FS.LogDegradeOnce("partyframes_noincomingheals",
        "|cffff4488Forever STUwave|r: UnitGetIncomingHeals unavailable, party heal overlay disabled")
end
if not HAS.TOTAL_ABSORBS then
    FS.LogDegradeOnce("partyframes_noabsorbapi",
        "|cffff4488Forever STUwave|r: UnitGetTotalAbsorbs unavailable, party absorb overlay disabled")
end

-------------------------------------------------------------------------------
-- Range dimming: member and pet alpha are driven independently, so a member
-- in range with an out-of-range pet shows a normal member row next to a
-- dimmed pet slot, and vice versa.
-------------------------------------------------------------------------------

local RANGE_ALPHA_IN_RANGE  = 1.0
local RANGE_ALPHA_OUT_RANGE = 0.4
local RANGE_TICK_INTERVAL   = 0.2

-------------------------------------------------------------------------------
-- Small helpers
-------------------------------------------------------------------------------

-- Runs one update step under pcall so a single failing step cannot abort the
-- rest of the row (TryStep); ReportOnce prints a failure once per label
-- instead of once per scan. Shared factory (FrameHelpers.lua); the two
-- describe functions preserve this file's own wording for each idiom.
local TryStep, ReportOnce = FS.FrameHelpers.NewStepRunner(
    function(label) return "|cffff4488Forever STUwave|r partyframe step '" .. label .. "'" end,
    function(label) return "|cffff4488Forever STUwave|r partyframe " .. label end
)

-- Scale in the engine so secret health fractions never enter Lua arithmetic.
local function BuildHealthPercentCurve()
    local curve = C_CurveUtil.CreateCurve()
    curve:SetType(Enum.LuaCurveType.Linear)
    curve:AddPoint(0, 0)
    curve:AddPoint(1, 100)
    return curve
end

local HEALTH_PERCENT_CURVE
if HAS.UNIT_HEALTH_PERCENT then
    local curves = _G["CurveConstants"]
    if type(curves) == "table" and curves.ScaleTo100 then
        HEALTH_PERCENT_CURVE = curves.ScaleTo100
    elseif HAS.PERCENT_CURVE_API then
        local ok, curve = pcall(BuildHealthPercentCurve)
        if ok then
            HEALTH_PERCENT_CURVE = curve
        else
            ReportOnce("health percent curve", curve)
        end
    end
end

local healthPercentBroken = false
local function UpdateHealthPercentText(text, unit, cur, max)
    if HEALTH_PERCENT_CURVE and not healthPercentBroken then
        local ok, percent = pcall(UnitHealthPercent, unit, false, HEALTH_PERCENT_CURVE)
        if ok then
            local formatted, err = pcall(text.SetFormattedText, text, "%.0f%%", percent)
            if formatted then
                text:Show()
                return
            end
            percent = err
        end
        healthPercentBroken = true
        ReportOnce("health percent", percent)
    end

    if not IsSecret(cur) and not IsSecret(max) and cur ~= nil and max ~= nil and max > 0 then
        text:SetFormattedText("%.0f%%", cur / max * 100)
        text:Show()
    else
        text:SetText("")
    end
end

-------------------------------------------------------------------------------
-- Bar building blocks
-------------------------------------------------------------------------------

local RAIL_POWER_SPEC = {
    coreHeight = RAIL_CORE_HEIGHT,
    bloomSize = RAIL_BLOOM_SIZE,
    sparkWidth = RAIL_SPARK_SIZE,
    sparkHeight = RAIL_SPARK_SIZE,
    tailAlpha = RAIL_TAIL_ALPHA,
    trackAlpha = RAIL_TRACK_ALPHA,
    bloomAlpha = RAIL_BLOOM_ALPHA,
    sparkAlpha = RAIL_SPARK_ALPHA,
    color = FS.Theme.COLOR_MANA or COLOR_POWER,
    -- The power Text row (PartyFrames.WritePowerText): the same face as the health text, hidden until a format is chosen.
    styleText = function(text) ApplyFontGeneric(text, FONT_MONO, HP_TEXT_SIZE, nil, "OUTLINE") end,
}

local RAIL_HEALTH_SPEC = {
    coreHeight = RAIL_CORE_HEIGHT,
    bloomSize = RAIL_BLOOM_SIZE,
    sparkWidth = RAIL_SPARK_SIZE,
    sparkHeight = RAIL_SPARK_SIZE,
    tailAlpha = RAIL_TAIL_ALPHA,
    trackAlpha = RAIL_TRACK_ALPHA,
    bloomAlpha = RAIL_BLOOM_ALPHA,
    sparkAlpha = RAIL_SPARK_ALPHA,
    color = COLOR_HEALTH,
    -- DELIBERATE exception to the addon-wide plain-Mononoki/no-outline
    -- rule (see ApplyMono): this bar's fill is class-colored, not the
    -- fixed neon pink, so a plain white number washes out on light
    -- classes (Priest, Mage, Hunter).
    styleText = function(text) ApplyFontGeneric(text, FONT_MONO, HP_TEXT_SIZE, nil, "OUTLINE") end,
}

-- The dispel halo: static full-width glow_edge strips that wrap the whole rail
-- PAIR, two faded halves per side so TintHealthDispel can fade both outer ends
-- to 0 the way the track does. The strips pin to the pair's outer cores (top
-- strips above topBar, bottom strips below bottomBar) because the rails are only
-- RAIL_PAIR_GAP apart; see the PartyFrames entry in CLAUDE.md. Same glow_edge
-- orientations as the bloom.
--
-- One halo object on one host. The host is a child of topBar's shell so the
-- row's dead / offline dimming reaches it.
-- When the bottom rail is hidden (a manaless unit), the bottom strips simply
-- wrap an invisible rail; that is acceptable, so nothing special-cases it.
-- Returns { host, left, right }, the shape TintHealthDispel reads.
local function CreateDispelHalo(topBar, bottomBar)
    local haloHost = CreateFrame("Frame", nil, topBar.shell)
    haloHost:SetPoint("TOPLEFT", topBar.shell, "TOPLEFT", 0, 0)
    haloHost:SetPoint("BOTTOMRIGHT", bottomBar.shell, "BOTTOMRIGHT", 0, 0)
    haloHost:SetFrameLevel(topBar:GetFrameLevel())
    -- stripEdge is the strip's own edge that touches its bar ("BOTTOM" for a
    -- strip above it, "TOP" for one below); leftAnchor/rightAnchor are the bar
    -- points its two ends pin to.
    local function HaloStrip(flip, bar, stripEdge, leftAnchor, rightAnchor, yOff)
        local tex = haloHost:CreateTexture(nil, "ARTWORK")
        tex:SetTexture(GLOW_EDGE_TEXTURE)
        tex:SetPoint(stripEdge .. "LEFT", bar, leftAnchor, 0, yOff)
        tex:SetPoint(stripEdge .. "RIGHT", bar, rightAnchor, 0, yOff)
        tex:SetHeight(RAIL_HALO_SIZE)
        if flip then tex:SetTexCoord(0, 1, 0, 0, 1, 1, 1, 0) end
        tex:SetBlendMode("ADD")
        -- Minimalist reads the dispel colour from the box edge ring (ApplyBoxEdge), not from a halo
        if FS.Theme.MuteMinimal then FS.Theme.MuteMinimal(tex) end
        return tex
    end
    local halo = {
        host = haloHost,
        left = {
            HaloStrip(true, topBar, "BOTTOM", "TOPLEFT", "TOP", RAIL_BLOOM_SIZE),
            HaloStrip(false, bottomBar, "TOP", "BOTTOMLEFT", "BOTTOM", -RAIL_BLOOM_SIZE),
        },
        right = {
            HaloStrip(true, topBar, "BOTTOM", "TOP", "TOPRIGHT", RAIL_BLOOM_SIZE),
            HaloStrip(false, bottomBar, "TOP", "BOTTOM", "BOTTOMRIGHT", -RAIL_BLOOM_SIZE),
        },
    }
    haloHost:Hide()
    return halo
end

-------------------------------------------------------------------------------
-- Aura tracking: dispellable-debuff scan + buff-maintenance scan (Parts A/B/C)
-------------------------------------------------------------------------------

-- Shows the health rail's dispel halo (the static glow wrapping the whole HP +
-- mana pair, built by CreateDispelHalo) in `color`, or hides it when `color`
-- is nil. This is the at-a-glance dispel signal; it does not follow the fill,
-- so it reads at any HP, full included. Retints only when the color changed:
-- UpdateRowAlerts runs on every UNIT_AURA.
local function TintHealthDispel(bar, color)
    local halo = bar.fsRail.halo
    if not color then
        halo.host:Hide()
        return
    end
    local r, g, b = color[1], color[2], color[3]
    if halo.r ~= r or halo.g ~= g or halo.b ~= b then
        halo.r, halo.g, halo.b = r, g, b
        -- A theme with a thin glow (Shades) draws the halo at its strength.
        local a = FS.Theme.GlowScaled(RAIL_HALO_ALPHA)
        -- Each half fades from 0 at its outer end to full at the center.
        for _, tex in ipairs(halo.left) do
            if not SetRailGradient(tex, r, g, b, 0, a) then
                tex:SetVertexColor(r, g, b, a)
            end
        end
        for _, tex in ipairs(halo.right) do
            if not SetRailGradient(tex, r, g, b, a, 0) then
                tex:SetVertexColor(r, g, b, a)
            end
        end
    end
    halo.host:Show()
end

-- The shared palette (FS.Theme.DISPEL_COLORS); Blizzard's DebuffTypeColor global does not
-- exist on 16001 and is not consulted.
local function GetDispelColor(dispelType)
    if not dispelType or dispelType == "" then return nil end
    return FS.Theme.DISPEL_COLORS[dispelType]
end

-- Straight-edge dashes around a w x h box with chamfer `c`, as 1px textures on `host`, one run
-- per edge from `from` to `to` along it. Returns the dash list; TintDashes colours it. Round
-- rounds all four corners, so every run starts and ends c in. Cut cuts TOP-LEFT and
-- BOTTOM-RIGHT only: LEFT starts at the cut, RIGHT ends at it, TOP starts at it, BOTTOM ends at
-- it, and the square TOP-RIGHT / BOTTOM-LEFT ends run flush (the vertical edges leave the
-- corner pixel to the horizontal ones). The chamfers themselves stay undashed. A flat white
-- texture plus vertex colour, so one tint call recolours a dash.
local function BuildDashEdge(host, w, h, c, size, gap)
    local dashes = {}
    local function dashRun(edge, from, to)
        for offset = from, to - size, size + gap do
            local dash = host:CreateTexture(nil, "BORDER")
            dash:SetTexture(FLAT_TEXTURE)
            if edge == "LEFT" or edge == "RIGHT" then
                dash:SetSize(1, size)
                dash:SetPoint("TOP" .. edge, host, "TOP" .. edge, 0, -offset)
            else
                dash:SetSize(size, 1)
                dash:SetPoint(edge .. "LEFT", host, edge .. "LEFT", offset, 0)
            end
            dashes[#dashes + 1] = dash
        end
    end
    -- the iron plates step all four corners, so their runs start and end `c` in at every one (like round)
    local mats = FS.ThemeMaterials
    if FS.Theme.CHROME_CORNERS == "cut" and not (mats and mats.IsIron and mats.IsIron()) then
        dashRun("LEFT", c, h - 1)
        dashRun("RIGHT", 1, h - c)
        dashRun("TOP", c, w)
        dashRun("BOTTOM", 0, w - c)
    else
        dashRun("LEFT", c, h - c)
        dashRun("RIGHT", c, h - c)
        dashRun("TOP", c, w - c)
        dashRun("BOTTOM", c, w - c)
    end
    return dashes
end

local function TintDashes(dashes, r, g, b, a)
    for _, dash in ipairs(dashes) do dash:SetVertexColor(r, g, b, a) end
end

-- Paints the member box's edge (frame.box.edge, see BuildRowBox) from the row's state (mockup pBoxEdge; the
-- low-HP red is a separate layer above, see UpdateRowLowHealth): the dispel colour of a cleansable debuff (the
-- halo's own colour) over the target purple (Theme.COLOR_TARGET, the row's unit is the player's target) over
-- dead/ghost/offline steel over live cyan. Live is a solid ring plus glow; down swaps both for steel, purple or
-- dispel dashes. The box is never dimmed (the mockup draws it with A(), not pA(), so a down row's fill and
-- dashes stay at full strength; the dashes carry their own .7). Retints only when the look changed:
-- UpdateRowAlerts and UpdateRowHealth both call it on every update, and PLAYER_TARGET_CHANGED (Init's
-- moduleEvents) calls it for every row. The target test is re-read here each call, so a roster change that
-- re-seats who holds this token repaints too (GROUP_ROSTER_UPDATE -> UpdateAll -> UpdateRowHealth ->
-- ApplyBoxEdge). UnitIsUnit is SecretWhenUnitComparisonRestricted (secret only on an addon-restricted map): a
-- secret answer is never branched on and counts as "not the target" (the pcall also covers a client without
-- it).
local function ApplyBoxEdge(frame)
    local box = frame.box
    if not box then return end
    local down = frame.rowDown and true or false
    local isTarget = false
    if frame.unit then
        local ok, same = pcall(UnitIsUnit, "target", frame.unit)
        isTarget = ok and not IsSecret(same) and same == true
    end
    local color = frame.dispelColor or (isTarget and FS.Theme.COLOR_TARGET) or (down and COLOR_STEEL)
        or (FS.ThemeMaterials and FS.ThemeMaterials.IsIron and FS.ThemeMaterials.IsIron() and FS.Theme.COLOR_BORDER) or COLOR_POWER
    local r, g, b = color[1], color[2], color[3]
    if box.edgeDown == down and box.edgeR == r and box.edgeG == g and box.edgeB == b then return end
    box.edgeDown, box.edgeR, box.edgeG, box.edgeB = down, r, g, b
    local ring, glow = box.edge.fsSkin.border.ring, box.edge.fsSkin.glow
    ring:SetShown(not down)
    glow:SetShown(not down)
    box.dashHost:SetShown(down)
    if down then
        TintDashes(box.dashes, r, g, b, BOX_DASH_ALPHA)
    else
        ring:SetVertexColor(r, g, b, 1)
        glow:SetVertexColor(r, g, b, FS.Theme.GlowScaled(BOX_GLOW_ALPHA))
    end
end

-- The dispel colour for a row (nil = none): the health rail's halo and the box edge both read it.
local function SetRowDispel(frame, color)
    frame.dispelRaw = color
    -- In a fight the engine's edge strips are the signal (FrameExtras.Engine): the held Lua halo stays out.
    local engine = FS.FrameExtras and FS.FrameExtras.Engine
    if color and frame.engine and engine and engine.Covers(frame.engine, "edge") then color = nil end
    -- Cells, Dispel look Wash: the box tints and the halo and edge stay idle (the held colour in a fight)
    local cells = FS.GroupCells
    if cells and frame.box and cells.Wash(frame, "party", (not frame.rowDown) and frame.dispelRaw or nil, frame.box, frame.box:GetFrameLevel(), BOX_CHAMFER) then
        color = nil
    end
    TintHealthDispel(frame.health, color)
    frame.dispelColor = color
    ApplyBoxEdge(frame)
end

-- True once a read error (the pcall path in the shared reader) has gone by since the
-- flag was last cleared. The shared reader returns nil for both "no aura at this slot"
-- and "the read threw", so the buff scan watches this to tell an empty list from an
-- unreadable unit.
local auraReadFailed = false

local function NoteAuraReadError(label, err)
    auraReadFailed = true
    return ReportOnce(label, err)
end

-- Delegates to the shared aura-slot reader (FrameHelpers.lua) and keeps only what this file
-- reads: name, icon and dispel type, plus index/filter echoed back for the alert tooltip. No expiry
-- or caster is read (an up buff never alerts, from any caster).
local function ReadAuraSlot(unit, index, filter)
    local data = FS.FrameHelpers.ReadAuraSlot(unit, index, filter, NoteAuraReadError)
    if not data then return nil end
    return {
        name = data.name,
        icon = data.icon,
        dispelType = data.dispelType,
        spellId = data.spellId,  -- may be secret; SetTipSpell drops it
        index = index,
        filter = filter,
    }
end

local function ScanHarmful(unit, filter)
    local list = {}
    for slot = 1, MAX_PARTY_DEBUFF_SLOTS do
        local aura = ReadAuraSlot(unit, slot, filter)
        if not aura then break end
        list[#list + 1] = aura
    end
    return list
end

-- Builds this member's cleansable-debuff list (Part A/B). Prefers the
-- "RAID" aura filter (pre-filtered to debuffs this player's class can
-- dispel); a RAID-filtered scan that comes back with MORE results than the
-- plain HARMFUL scan is proof the filter isn't behaving as documented on
-- this build (a subset filter can never return more), so it's disabled for
-- the rest of the session and every future call falls back to matching
-- dispelType against the player's dispel set instead.
local function ScanDebuffs(unit)
    local harmful = ScanHarmful(unit, "HARMFUL")

    -- The player's dispel set (DISPELS.Set) is the AUTHORITY, always, 2026-09-21.
    --
    -- This used to trust the "HARMFUL|RAID" filter whenever it returned no
    -- MORE rows than the plain scan, on the reasoning that a subset filter can
    -- never return more. That test has a hole big enough to drive the whole
    -- feature through: a filter that does nothing at all returns exactly the
    -- same rows, which is `equal`, which passed -- so on any client where RAID
    -- is not implemented, every debuff was labelled cleansable. Player, on a
    -- priest: "the buffs and debuffs that are showing up i can't even cleanse".
    --
    -- The dispel type is on the aura data we already read, so there is no
    -- reason to take the filter's word for anything. RAID is now only a
    -- pre-filter that can narrow the candidate list; whatever survives it is
    -- still checked against what this class can actually remove. A client
    -- where RAID works does less scanning, and a client where it is a no-op
    -- gets the same correct answer.
    local candidates = harmful
    if HAS.RAID_FILTER then
        local raidFiltered = ScanHarmful(unit, "HARMFUL|RAID")
        if #raidFiltered < #harmful then
            candidates = raidFiltered
        elseif #raidFiltered > #harmful then
            -- A subset that is bigger than its superset is not a subset.
            HAS.RAID_FILTER = false
            ReportOnce("RAID debuff filter",
                "returned more results than plain HARMFUL scan; ignoring it")
        end
        -- Equal counts tell us nothing: either everything is cleansable, or
        -- the filter is inert. Fall through and let the class check decide.
    end

    local cleansable = {}
    local dispels = DISPELS.Set()
    if next(dispels) then
        for _, aura in ipairs(candidates) do
            if aura.dispelType and dispels[aura.dispelType] then
                cleansable[#cleansable + 1] = aura
            end
        end
    end

    return cleansable, harmful
end

-- Party buff state ---------------------------------------------------------------

-- A value only when it is plain (not secret) and of the wanted type, else nil.
local function PlainValue(v, kind)
    if v == nil or IsSecret(v) or type(v) ~= kind then return nil end
    return v
end

-- spellID, iconID of a spell by name, plain values only; nil when the name does not resolve.
local function ResolveSpell(name)
    local modern = C_Spell and C_Spell.GetSpellInfo
    if modern then
        local ok, info = pcall(modern, name)
        if ok and info ~= nil and not IsSecret(info) and type(info) == "table" then
            return PlainValue(info.spellID, "number"), PlainValue(info.iconID, "number")
        end
        return nil
    end
    if GetSpellInfo then
        local ok, _, _, icon, _, _, _, id = pcall(GetSpellInfo, name)
        if ok then return PlainValue(id, "number"), PlainValue(icon, "number") end
    end
    return nil
end

local KNOWN_FNS = {}       -- reused per call: a table per spell check is garbage
-- true / false / nil (cannot tell) for "does the player know this spell id", asking every
-- spellbook API the client has (the approach HudLogic.lua's IsKnownId takes). With none of
-- them present the id already resolved by name, which in this spellbook API means known.
local function IsKnownSpellId(id)
    local fns = KNOWN_FNS
    fns[1], fns[2], fns[3] = IsPlayerSpell, IsSpellKnown, C_SpellBook and C_SpellBook.IsSpellKnown
    local asked, sawFalse, unreadable = false, false, false
    for i = 1, 3 do
        local fn = fns[i]
        if fn then
            asked = true
            local ok, r = pcall(fn, id)
            if ok and not IsSecret(r) then
                if r then return true end
                sawFalse = true
            else
                unreadable = true
            end
        end
    end
    if not asked then return true end
    if sawFalse then return false end  -- a readable "no" beats an API that raised or answered secret
    if unreadable then return nil end
    return nil
end

-- key -> { known = bool, icon = id|nil }. Only a definite answer is cached; the cache is
-- dropped when the spellbook changes (SPELLS_CHANGED and friends, wired in Init).
local buffSpellCache = {}

local function ResetBuffSpellCache()
    buffSpellCache = {}
end

local function BuffSpellState(buff)
    local hit = buffSpellCache[buff.key]
    if hit then return hit end
    local id, icon = ResolveSpell(buff.spell)
    local known = false
    if id then
        known = IsKnownSpellId(id)
        if known == nil then return { known = false, icon = icon, id = id } end  -- unreadable: ask again
    end
    local state = { known = known, icon = icon, id = id }
    buffSpellCache[buff.key] = state
    return state
end

-- true / false / nil (cannot tell) for one { id, name } dispel spell: the id first, then the id
-- the name resolves to (covers a rank id the table lacks).
local function KnowsDispelSpell(spell)
    local known = IsKnownSpellId(spell[1])
    if known ~= false then return known end
    local id = ResolveSpell(spell[2])
    if id and id ~= spell[1] then return IsKnownSpellId(id) end
    return false
end

-- The dispel types the player can remove right now: { [type] = true }, empty for a class with
-- none. Computed on first use and cached; the spellbook events drop DISPELS.cache. A type whose
-- spells could not be read (every spellbook API raised or answered secret) counts as available,
-- the class's old static behaviour, and that answer is NOT cached, so the next call asks again.
function DISPELS.Set()
    local cache = DISPELS.cache
    if cache then return cache end
    local set, settled = {}, true
    for dispelType, spells in pairs(DISPELS.CLASS[PlayerClass()] or {}) do
        local known = false
        for _, spell in ipairs(spells) do
            local answer = KnowsDispelSpell(spell)
            if answer then
                known = true
                break
            elseif answer == nil then
                known = nil
            end
        end
        if known == nil then
            settled = false
            known = true
        end
        if known then set[dispelType] = true end
    end
    if settled then DISPELS.cache = set end
    return set
end

-- Sorted "Disease/Magic" list of the types in `set`, "nothing" when empty (the /fsparty report).
function DISPELS.Describe(set)
    local t = {}
    for k in pairs(set) do t[#t + 1] = k end
    table.sort(t)
    return #t > 0 and table.concat(t, "/") or "nothing"
end

-- The tile art for a buff: the spell texture, else the spell-info icon, else a flat tile.
-- A texture the engine returned is kept on the state (dropped with it on a spellbook
-- change), so the pcall runs once per spell, and only for a buff that is actually missing.
local function BuffIcon(buff, state)
    if state.tex then return state.tex end
    local fn = C_Spell and C_Spell.GetSpellTexture
    if fn then
        local ok, tex = pcall(fn, buff.spell)
        if ok and not IsSecret(tex) and (type(tex) == "number" or type(tex) == "string") then
            state.tex = tex
            return tex
        end
    end
    return state.icon or FLAT_TEXTURE
end

-- The player's saved on/off for a buff, or nil when nothing is saved (the default applies).
local function SavedBuffValue(buff)
    local db = ForeverSTUwaveDB
    if type(db) == "table" and type(db.partyBuffs) == "table" then return db.partyBuffs[buff.key] end
    return nil
end

local function BuffEnabled(buff)
    local saved = SavedBuffValue(buff)
    if saved == nil then return buff.default end
    return saved == true
end

-- Reused across calls (UpdateRowAlerts runs on every UNIT_AURA for every row): the entry
-- tables are overwritten in place, so a caller must finish with the list before the next call.
local partyBuffEntries = {}

-- Per-unit state of every party buff the player knows and has enabled, in table order:
-- returns `list, n` where list[1..n] are { buff, state, icon, aura, reason }. `aura` is
-- a HELPFUL aura from ANY caster whose name is in buff.names (any one will do: how long it has
-- left is never read). reason: "missing", "ok" or "unreadable" (the unit has an aura whose
-- name is secret, or the aura read failed, so absence cannot be claimed; never alerts).
-- `icon` is set for "missing" only.
-- n == 0 (nothing known and enabled) costs no aura read.
local function EvaluatePartyBuffs(unit)
    local list, n = partyBuffEntries, 0
    for _, buff in ipairs(PLAYER_BUFFS or {}) do
        if BuffEnabled(buff) then
            local state = BuffSpellState(buff)
            if state.known then
                n = n + 1
                local entry = list[n]
                if not entry then
                    entry = {}
                    list[n] = entry
                end
                entry.buff, entry.state = buff, state
                entry.icon, entry.aura, entry.reason = nil, nil, nil
            end
        end
    end
    -- Drop entries beyond n so a stale scratch entry never keeps an old aura table alive.
    for i = n + 1, #list do list[i] = nil end
    if n == 0 then return list, 0 end

    local unreadable = false
    auraReadFailed = false
    for slot = 1, MAX_PARTY_BUFF_SLOTS do
        local aura = ReadAuraSlot(unit, slot, "HELPFUL")
        if not aura then
            -- nil is the end of the list, unless the read threw: then the list is unknown.
            if auraReadFailed then unreadable = true end
            break
        end
        local name = aura.name
        if IsSecret(name) then
            unreadable = true
        elseif type(name) == "string" then
            for i = 1, n do
                local entry = list[i]
                if entry.buff.nameSet[name] and not entry.aura then
                    entry.aura = aura
                end
            end
        end
    end

    for i = 1, n do
        local entry = list[i]
        if not entry.aura then
            entry.reason = unreadable and "unreadable" or "missing"
            if entry.reason == "missing" then entry.icon = BuffIcon(entry.buff, entry.state) end
        else
            entry.reason = "ok"
        end
    end
    return list, n
end

-------------------------------------------------------------------------------
-- Frame assembly
-------------------------------------------------------------------------------

-- Compact clickable pet slot: a thin vertical health bar, its own secure
-- click surface (unit = the pet token, type1=target only -- no menu, unlike
-- the member rows). RegisterUnitWatch (applied by the caller) shows/hides it
-- based on whether the pet exists. The button keeps its FULL row rect so clicks are
-- unchanged; the visuals are the Box-matched pet box (mockup pPet 'bx'), BOX_TOP below the
-- row top down to the slot bottom, with a "PET" label above it.
local function BuildPetSlot(unit, frameName, parent, placeholderParent)
    local f = CreateFrame("Button", frameName, parent, "SecureUnitButtonTemplate")
    f:SetSize(PET_WIDTH, ROW_HEIGHT)
    f:RegisterForClicks("AnyUp")
    f:SetAttribute("unit", unit)
    f:SetAttribute("*type1", "target")
    f.unit = unit

    local visual = CreateFrame("Frame", nil, f)
    visual:SetAllPoints(f)
    f.visual = visual

    local box = CreateFrame("Frame", nil, visual)
    box:SetPoint("TOPLEFT", visual, "TOPLEFT", 0, -BOX_TOP)
    box:SetPoint("BOTTOMRIGHT", visual, "BOTTOMRIGHT", 0, 0)
    -- Cut: the box fill is ONE nine-slice of the same rect and margin as the edge ring below, so
    -- fill, ring and the corner erase scale together (AddRoundedFill's unit-sized cut triangles only
    -- sit under the ring at one texel-to-pixel ratio, and this panel is scaled by Layout.Scale()).
    -- Round, or no slicing: the flat rects and triangles.
    -- the iron themes: the small plate (Core/ThemeMaterials.lua IronFill / IronEdge), its square fill clear of the 2 pixel step
    local mats = FS.ThemeMaterials
    local iron = mats and mats.IsIron and mats.IsIron() or false
    if iron then
        mats.IronFill(box, PET_FILL, "party", true)
    elseif not (FS.Theme.AddCutSliceFill and FS.Theme.AddCutSliceFill(box, PET_FILL, PET_CHAMFER, "party")) then
        AddRoundedFill(box, PET_FILL, PET_CHAMFER, "party")
    end
    f.box = box

    -- The pink fill sits inside the box, above its fill.
    local health = CreateFrame("StatusBar", nil, visual)
    health:SetPoint("TOPLEFT", box, "TOPLEFT", PET_FILL_INSET, -PET_FILL_INSET)
    health:SetPoint("BOTTOMRIGHT", box, "BOTTOMRIGHT", -PET_FILL_INSET, PET_FILL_INSET)
    health:SetFrameLevel(box:GetFrameLevel() + 1)
    health:SetOrientation("VERTICAL")
    health:SetStatusBarTexture(FLAT_TEXTURE)
    health:SetStatusBarColor(COLOR_HEALTH[1], COLOR_HEALTH[2], COLOR_HEALTH[3], PET_PINK_ALPHA)
    health:SetMinMaxValues(0, 1)
    health:SetValue(0)

    local petCornerHost
    if not iron and type(FS.Theme.AddCornerMask) == "function" then
        local corners = CreateFrame("Frame", nil, visual)
        petCornerHost = corners
        corners:SetAllPoints(health)
        corners:SetFrameLevel(health:GetFrameLevel() + FS.Theme.BAR_CORNER_MASK_LEVEL)
        -- Cut: the edge below is SkinButton at PET_CHAMFER, a NINE-SLICED ring, drawn at the
        -- engine's own texel-to-pixel ratio (about 0.75 to 0.8 px per texel), while the unit-sized
        -- AddCornerMask quads are sized in UI units, so the two only agreed at one ratio and the
        -- opaque wedge overshot the ring's inner edge (a dark triangle, live 2026-10-04, "update
        -- the corners of the fill"). So the erase is a nine-slice too: AddCutFillErase over the BOX
        -- rect (the rect the ring is sliced over) at the ring's own chamfer, trimmed to the fill
        -- rect by this host's clip, so wedge and ring scale together. Its colour is the box fill's
        -- own rgb at full alpha: PET_FILL is translucent (a scrim over the world) and an opaque
        -- erase cannot match it over every backdrop, but PET_FILL's rgb is the closest single
        -- colour (COLOR_BAR_TRACK, the old erase colour, is the box fill over pure black and reads
        -- darker than the box over any lit terrain). No clip support or no slicing: the quads below.
        -- Round: concentric radius.
        local erase
        if FS.Theme.CHROME_CORNERS == "cut" and type(FS.Theme.AddCutFillErase) == "function"
            and corners.SetClipsChildren then
            erase = FS.Theme.AddCutFillErase(corners, box, { PET_FILL[1], PET_FILL[2], PET_FILL[3], 1 }, PET_CHAMFER)
            if erase then corners:SetClipsChildren(true) end
        end
        if not erase then
            -- The baked erase triangle already allows for the 1px fill inset.
            local maskRadius = FS.Theme.CHROME_CORNERS == "cut" and PET_CHAMFER or (PET_CHAMFER - PET_FILL_INSET)
            FS.Theme.AddCornerMask(corners, health, COLOR_BAR_TRACK, maskRadius)
        end
    end
    f.health = health

    -- The edge stroke and glow get their own frame one level above the mask host: the erase
    -- quads sit on it (health + BAR_CORNER_MASK_LEVEL) and would overpaint a stroke drawn on
    -- `visual` or `box` along the diagonal. Cyan at PET_EDGE_ALPHA while a pet exists, or purple
    -- (COLOR_TARGET) when targeted (the ring and glow are the retintable cut slices SkinButton
    -- builds).
    local edge = CreateFrame("Frame", nil, visual)
    edge:SetAllPoints(box)
    edge:SetFrameLevel((petCornerHost or health):GetFrameLevel() + 1)
    local ink = iron and FS.Theme.COLOR_BORDER or COLOR_POWER
    if iron then mats.IronEdge(edge, ink, true) else SkinButton(edge, { chamfer = PET_CHAMFER, glowAlpha = BOX_GLOW_ALPHA, borderColor = COLOR_POWER }) end
    edge.fsSkin.border.ring:SetVertexColor(ink[1], ink[2], ink[3], iron and 1 or PET_EDGE_ALPHA)
    edge.fsSkin.glow:SetVertexColor(ink[1], ink[2], ink[3], FS.Theme.GlowScaled(BOX_GLOW_ALPHA))
    f.ironEdge = iron
    f.edge = edge

    -- Targeted pet: the same purple as the member box (Theme.COLOR_TARGET) instead of cyan, at the
    -- pet's own alphas. A method on the slot rather than a file-scope function (the file is at
    -- Lua's 200 file-scope local limit). Run from UpdateRowPet (the pet appears or changes) and,
    -- for every row, on PLAYER_TARGET_CHANGED. UnitIsUnit is secret only on an addon-restricted
    -- map: a secret answer is never branched on and counts as not targeted. Retints only on a
    -- real change; the build-time cyan is the initial state.
    function f:ApplyTargetEdge()
        local ok, same = pcall(UnitIsUnit, "target", self.unit)
        local targeted = ok and not IsSecret(same) and same == true
        if (self.edgeTargeted or false) == targeted then return end
        self.edgeTargeted = targeted
        local color = targeted and FS.Theme.COLOR_TARGET or (self.ironEdge and FS.Theme.COLOR_BORDER) or COLOR_POWER
        self.edge.fsSkin.border.ring:SetVertexColor(color[1], color[2], color[3], self.ironEdge and 1 or PET_EDGE_ALPHA)
        self.edge.fsSkin.glow:SetVertexColor(color[1], color[2], color[3], FS.Theme.GlowScaled(BOX_GLOW_ALPHA))
    end

    -- "PET", centred above the box. On the edge frame so the box glow cannot wash it; the
    -- font is set before the text (a FontString without one throws "Font not set").
    local label = edge:CreateFontString(nil, "OVERLAY")
    ApplyMono(label, PET_LABEL_SIZE, { COLOR_MUTED[1], COLOR_MUTED[2], COLOR_MUTED[3], PET_LABEL_ALPHA })
    label:SetPoint("BOTTOM", box, "TOP", 0.5, PET_LABEL_GAP)
    label:SetText("PET")
    f.petLabel = label

    -- The engine watches the clickable button; only this nonsecure sibling
    -- changes visibility to represent an empty pet column: the same box as a dashed steel
    -- outline, the whole thing (fill and dashes) at PET_EMPTY_ALPHA.
    local placeholder = CreateFrame("Frame", nil, placeholderParent)
    placeholder:SetPoint("TOPLEFT", f, "TOPLEFT", 0, -BOX_TOP)
    placeholder:SetPoint("BOTTOMRIGHT", f, "BOTTOMRIGHT", 0, 0)
    placeholder:SetAlpha(PET_EMPTY_ALPHA)
    if iron then mats.IronFill(placeholder, PET_EMPTY_FILL, nil, true) else AddRoundedFill(placeholder, PET_EMPTY_FILL, PET_CHAMFER) end
    f.placeholderDashes = BuildDashEdge(placeholder, PET_WIDTH, BOX_HEIGHT, iron and mats.PLATE_CHAMFER or PET_CHAMFER, PET_DASH_SIZE, PET_DASH_GAP)
    TintDashes(f.placeholderDashes, COLOR_STEEL[1], COLOR_STEEL[2], COLOR_STEEL[3], 1)
    f.placeholder = placeholder
    f:HookScript("OnShow", function() placeholder:Hide() end)
    f:HookScript("OnHide", function() placeholder:Show() end)
    placeholder:SetShown(not UnitExists(unit))

    return f
end

-- Right-side debuff icon (Part B): a plain Frame skinned via Theme.SkinButton
-- (same construction as Buffs.lua's aura buttons, which also skin a plain
-- Frame rather than a Button). Mouse is enabled so OnEnter/OnLeave can drive
-- a GameTooltip; UpdateRowAlerts sets .unit/.auraIndex/.filter before
-- showing it so the tooltip looks up the exact same aura being displayed.
local function CreateAlertIcon(parent)
    local icon = CreateFrame("Frame", nil, parent)
    icon:SetSize(ALERT_ICON_SIZE, ALERT_ICON_SIZE)
    icon:EnableMouse(true)

    -- Opaque backing. These sit over the world rather than over a frame, so
    -- without it a dark spell icon can disappear into a dark background. Round: a
    -- 1px-outset square texture. Cut: that square would poke past the ring's TOP-LEFT and
    -- BOTTOM-RIGHT cuts, so the backing is a cut fill at the ring's own chamfer
    -- (Theme.CutSizeIcon, what SkinButton picks for this size) on a child frame outset 1px
    -- and one level BELOW the icon, so it stays behind the icon art. A same-chamfer
    -- outset is a diagonal parallel to the ring's, about 1.4px out.
    local backingColor = HEADER.ALERT_BACKING
    if FS.Theme.CHROME_CORNERS == "cut" then
        local backing = CreateFrame("Frame", nil, icon)
        backing:SetPoint("TOPLEFT", icon, "TOPLEFT", -1, 1)
        backing:SetPoint("BOTTOMRIGHT", icon, "BOTTOMRIGHT", 1, -1)
        backing:SetFrameLevel(math.max(icon:GetFrameLevel() - 1, 0))
        AddRoundedFill(backing, backingColor, FS.Theme.CutSizeIcon(ALERT_ICON_SIZE))
    else
        local backing = icon:CreateTexture(nil, "BACKGROUND")
        backing:SetPoint("TOPLEFT", icon, "TOPLEFT", -1, 1)
        backing:SetPoint("BOTTOMRIGHT", icon, "BOTTOMRIGHT", 1, -1)
        backing:SetColorTexture(backingColor[1], backingColor[2], backingColor[3], backingColor[4])
    end

    local tex = icon:CreateTexture(nil, "ARTWORK")
    tex:SetAllPoints(icon)
    icon.tex = tex

    SkinButton(icon)

    -- Delegates to the shared aura-tooltip dispatch (FrameHelpers.lua), which
    -- also covers the HELPFUL/SetUnitBuff branch this file's own OnEnter was
    -- missing (see FrameHelpers.lua's CORRECTNESS FIX note).
    icon:SetScript("OnEnter", function(self)
        -- A missing party buff has no aura to look up: show the spell by its cached id (SetTipSpell),
        -- with the missing line under it; without one, just the "Missing: X" line.
        if self.missingText then
            GameTooltip:SetOwner(self, "ANCHOR_TOP")
            if self.fsSpellID and type(GameTooltip.SetSpellByID) == "function"
                and pcall(GameTooltip.SetSpellByID, GameTooltip, self.fsSpellID) then
                GameTooltip:AddLine(self.missingText, 1, 0.3, 0.3)
            else
                GameTooltip:SetText(self.missingText)
            end
            GameTooltip:Show()
            return
        end
        if not self.unit or not self.auraIndex then return end
        GameTooltip:SetOwner(self, "ANCHOR_TOP")
        FS.FrameHelpers.ShowAuraTooltip(self)
    end)
    icon:SetScript("OnLeave", function() GameTooltip:Hide() end)

    icon:Hide()
    return icon
end

-- Secret-safe overlay StatusBar (incoming heal / absorb shield), a child of the
-- HP rail's core bar and driven only through SetMinMaxValues/SetValue, which
-- accept secret args (the same mechanism the core fill already relies on), so
-- no cur/max fraction is ever computed in Lua. Its LEFT edge rides
-- `anchorTexture`'s RIGHT edge, a live anchor the engine repositions: the core
-- fill's texture for the first overlay, the previous overlay's fill texture to
-- chain the next (heal, then absorb). A zero value renders zero width, so a row
-- with nothing incoming looks exactly as it did before the overlays existed.
-- Port of UnitFrames.lua's CreateOverlayBar, duplicated per the addon's
-- per-file convention (that one is file-local and its health bar is not a laser
-- rail); the same KNOWN APPROXIMATION applies: the segment spans the remaining
-- gap to the bar's right edge, not the full bar width, so it under-represents
-- large heals or shields except near empty health (needing `max - cur` would be
-- illegal arithmetic on secrets).
-- Frame level bar+1: above the core fill, below the glow host (bar+2) so the HP
-- spark and bloom still read at the fill's tip, and below the text host.
local function CreateOverlayBar(bar, color, anchorTexture)
    local overlay = CreateFrame("StatusBar", nil, bar)
    overlay:SetPoint("TOP", bar, "TOP", 0, 0)
    overlay:SetPoint("BOTTOM", bar, "BOTTOM", 0, 0)
    overlay:SetPoint("LEFT", anchorTexture, "RIGHT", 0, 0)
    overlay:SetPoint("RIGHT", bar, "RIGHT", 0, 0)
    overlay:SetStatusBarTexture(FLAT_TEXTURE)
    overlay:SetStatusBarColor(color[1], color[2], color[3], color[4])
    overlay:SetMinMaxValues(0, 1)
    overlay:SetValue(0)
    overlay:SetFrameLevel(bar:GetFrameLevel() + 1)
    return overlay
end

-- Builds bar.healOverlay (with .glow) and bar.absorbOverlay on the HP rail,
-- chained health fill -> heal -> absorb. Each is skipped when its API is
-- missing; the absorb then anchors straight to the health fill.
local function CreateHealthOverlays(bar)
    local tail = bar:GetStatusBarTexture()
    if HAS.INCOMING_HEALS then
        local heal = CreateOverlayBar(bar, COLOR_HEAL_OVERLAY, tail)
        -- Small ADD glow on the heal segment's trailing edge, anchored to its
        -- own fill's RIGHT edge (a live engine anchor, no arithmetic). Shown
        -- only while a non-secret incoming > 0 (see UpdateRowOverlays), else
        -- at zero width it would sit as a smudge on the HP tip.
        local glow = heal:CreateTexture(nil, "OVERLAY")
        glow:SetTexture(FLAT_TEXTURE)
        glow:SetBlendMode("ADD")
        -- the iron plates draw no bloom on the heal tip (the overlay bar itself stays): Core/ThemeMaterials.lua MuteIronGlow
        if FS.ThemeMaterials and FS.ThemeMaterials.MuteIronGlow then FS.ThemeMaterials.MuteIronGlow(glow) end
        glow:SetSize(HEAL_GLOW_WIDTH, bar:GetHeight())
        glow:SetPoint("CENTER", heal:GetStatusBarTexture(), "RIGHT", 0, 0)
        glow:SetVertexColor(COLOR_HEAL[1], COLOR_HEAL[2], COLOR_HEAL[3], FS.Theme.GlowScaled(HEAL_GLOW_ALPHA))
        if FS.Theme.MuteMinimal then FS.Theme.MuteMinimal(glow) end -- Minimalist: the overlay fill alone, no lit tip
        glow:Hide()
        heal.glow = glow
        bar.healOverlay = heal
        tail = heal:GetStatusBarTexture()
    end
    if HAS.TOTAL_ABSORBS then
        local absorb = CreateOverlayBar(bar, COLOR_ABSORB_OVERLAY, tail)
        -- Hatched stripes, same tiling idiom as UnitFrames.lua's absorb overlay.
        local tex = absorb:GetStatusBarTexture()
        tex:SetTexture(HATCH_TEXTURE, "REPEAT", "REPEAT")
        tex:SetHorizTile(true)
        tex:SetVertTile(true)
        bar.absorbOverlay = absorb
    end
end

-- The Box-matched box behind a member row's rails (mockup pRowBack 'bx'): a cut rectangle BOX_TOP
-- below the row top, the row's full width, down to the row bottom. Two frames, both children of
-- `visual` (so range dimming reaches them) and both BELOW the rails, bloom, spark, text and
-- header, which are all at visual + 1 or higher:
--   frame.box     the fill + a hidden dash host for dead/ghost/offline rows. Two levels under
--                 `visual`.
--   box.edge      the live edge (cyan ring and glow; ApplyBoxEdge retints it), its OWN frame on
--                 the same rect, one level above the fill. It is its own frame so the low-HP
--                 curve can drive FRAME alpha (frame.lowHealthBase): a SetAlpha on the ring or
--                 glow texture itself replaces the glow's BOX_GLOW_ALPHA with the curve's 1
--                 (the 2026-10-03 "double border", a full strength second line inside the
--                 glow), while a frame's alpha multiplies it.
--   frame.boxRed  the low-HP edge: a red ring and glow on the same rect, one level above the
--                 base edge, shown by alpha only (UpdateRowLowHealth). The same driver fades
--                 the base edge out as red comes in, so a low row's edge is red only; the box
--                 fill is never touched.
-- Nothing here moves a rail: the box is anchored to the row, not to the rails.
local function BuildRowBox(f, visual)
    -- every frame on the box rect, so a bar height change (PartyFrames.SeatBars) resizes them together
    f.boxSeats = {}
    local function seat(frame)
        frame:SetPoint("TOPLEFT", visual, "TOPLEFT", 0, -BOX_TOP)
        frame:SetPoint("TOPRIGHT", visual, "TOPRIGHT", 0, -BOX_TOP)
        frame:SetHeight(BOX_HEIGHT)
        f.boxSeats[#f.boxSeats + 1] = frame
    end

    local box = CreateFrame("Frame", nil, visual)
    seat(box)
    box:SetFrameLevel(math.max(visual:GetFrameLevel() - 2, 0))
    local fx = FS.FrameExtras
    -- The iron themes draw the chat window's crisp plate: a nine sliced fill and stroke at the plate's stair, the frame line and its
    -- corner pieces on the box, no glow (Core/ThemeMaterials.lua). Everything below that retints or dims the box works on them.
    local mats = FS.ThemeMaterials
    local iron = mats and mats.IsIron and mats.IsIron() or false
    local function drawFill(panel, color)
        if iron then mats.IronFill(panel, color, "party") else AddRoundedFill(panel, color, BOX_CHAMFER, "party") end
    end
    if fx and fx.NewFill then
        -- the fill can change opacity (Background opacity): same recipe, kept per opacity
        f.boxFill = fx.NewFill(box, drawFill, BOX_FILL)
    else
        drawFill(box, BOX_FILL)
    end
    local edge = CreateFrame("Frame", nil, visual)
    seat(edge)
    edge:SetFrameLevel(box:GetFrameLevel() + 1)
    if iron then
        mats.IronEdge(edge, FS.Theme.COLOR_BORDER)
        mats.Plate(edge, "unit", "party")
    else
        SkinButton(edge, { chamfer = BOX_CHAMFER, glowAlpha = BOX_GLOW_ALPHA, borderColor = COLOR_POWER })
    end
    box.edge = edge
    local dashHost = CreateFrame("Frame", nil, box)
    dashHost:SetAllPoints(box)
    dashHost:Hide()
    box.dashHost = dashHost
    box.dashes = BuildDashEdge(dashHost, MEMBER_WIDTH, BOX_HEIGHT, BOX_CHAMFER, BOX_DASH_SIZE, BOX_DASH_GAP)

    local red = CreateFrame("Frame", nil, visual)
    seat(red)
    red:SetFrameLevel(visual:GetFrameLevel())
    if iron then mats.IronEdge(red, COLOR_RED) else SkinButton(red, { chamfer = BOX_CHAMFER, glowAlpha = BOX_GLOW_ALPHA, borderColor = COLOR_RED }) end
    red.fsSkin.border.ring:SetVertexColor(COLOR_RED[1], COLOR_RED[2], COLOR_RED[3], 1)
    red.fsSkin.glow:SetVertexColor(COLOR_RED[1], COLOR_RED[2], COLOR_RED[3], FS.Theme.GlowScaled(BOX_GLOW_ALPHA))
    red:SetAlpha(0)

    if fx and fx.BuildGroupAggro then
        local aggro = CreateFrame("Frame", nil, visual)
        seat(aggro)
        aggro:SetFrameLevel(visual:GetFrameLevel() + 1)
        f.boxAggro = fx.BuildGroupAggro(aggro, BOX_CHAMFER)
        f.groupAggro, f.groupKey = f.boxAggro, "party"
    end

    f.box, f.boxRed = box, red
    -- Everything whose alpha the low-HP curve drives; BuildRowHeader appends the LOW tag.
    f.lowHealthTargets = { red }
    f.lowHealthBase = { edge }
    ApplyBoxEdge(f)
end

-- The Box-matched header of one member row, built on `nameRow` (mockup pClassTile / pRoleTag /
-- pHead 'bx'): class plate, role tag, name, "LV n" text and the LOW tag. Cut plates are a frame
-- with Theme.AddRoundedFill + Theme.SkinButton at the chosen chamfer (the same recipe as the row
-- box); the pieces are non-secure children, so showing and hiding them is safe in combat.
local function BuildCutPlate(parent, w, h, chamfer, fill, strokeColor, strokeAlpha)
    local plate = CreateFrame("Frame", nil, parent)
    plate:SetSize(w, h)
    AddRoundedFill(plate, fill, chamfer)
    SkinButton(plate, { chamfer = chamfer, borderColor = strokeColor })
    plate.fsSkin.border.ring:SetVertexColor(strokeColor[1], strokeColor[2], strokeColor[3], strokeAlpha)
    return plate
end

-- Seats the LOW tag at the header's right edge: 2 below the row top, its right edge LOW_GAP left of
-- the rail edge + 1, and a further LEVEL_RESERVE left while the "LV n" text shows (mockup pHead:
-- xr + 1 - tw - 2, tw = 36 with a level, 0 without). A plain frame, so a re-seat is safe in combat.
local function SeatLowTag(nameRow, lowTag, levelShown)
    local H = HEADER
    lowTag:SetPoint("TOPRIGHT", nameRow, "TOPRIGHT",
        H.RIGHT_EDGE - H.LOW_GAP - (levelShown and H.LEVEL_RESERVE or 0), -H.TAG_TOP)
end

-- What the PLAIN text in `fs` would take on one line: GetStringWidth of a FontString with a width is
-- bounded by that width (the text is drawn truncated), so a fit built on it always sees "fits".
-- Never called on a secret. nil when the client cannot measure.
local function PlainTextWidth(fs)
    local measure = fs.GetUnboundedStringWidth or fs.GetStringWidth
    local ok, w = pcall(measure, fs)
    if ok and type(w) == "number" and not IsSecret(w) and w > 0 then return w end
    return nil
end

-- One refit on the next frame, once the font and the widths read by the last fit have landed.
local function ScheduleNameRefit(frame)
    if frame.nameSettling then return end
    if type(C_Timer) == "table" and type(C_Timer.After) == "function" then
        frame.nameSettling = true
        C_Timer.After(0, frame.nameRefit)
    end
end

-- Fits the name to the room up to the level text: seats its right edge, then picks the size. A plain
-- name is measured at the size now drawn, scaled back to NAME_SIZE, and shrunk (never under
-- NAME_FLOOR) so the whole text fits; past the floor the FontString's width truncates it. A secret
-- name is never measured: it takes NAME_SIZE and the engine truncates it. A new size lands a frame
-- late on this client, so no measuring happens until the next frame has run (`nameSettling`), then
-- one more fit confirms the size. That confirm happens once per change of text or level width
-- (`nameConfirmed`): a width that is not linear in the font size would otherwise bounce between two
-- sizes, one SetFont and one timer per frame. Numbers only, no allocation; unchanged inputs do
-- nothing.
function FitRowName(frame, force)
    if frame.nameSettling then
        frame.nameStale = true -- text or level changed under a pending refit: its size is not the last word
        return
    end
    local H = HEADER
    local name = frame.name
    local right = H.RIGHT_EDGE - H.NAME_RIGHT_GAP - (frame.levelWidth or 0)
    local text = frame.nameText
    if not force and right == frame.nameRight and text == frame.nameFitText then return end
    frame.nameFitText = text
    if not force then frame.nameConfirmed = false end
    if right ~= frame.nameRight then
        frame.nameRight = right
        name:SetPoint("RIGHT", frame.nameRow, "RIGHT", right, 0)
    end

    local size = frame.nameBase or H.NAME_SIZE   -- the Style tab's Name size
    if text then
        local w = PlainTextWidth(name)
        local room = (frame.rowWidth or NAME_ROW_WIDTH) + right - (frame.nameLeft or NAME_LEFT)
        if w and frame.nameSize > 0 then
            local atBase = w * size / frame.nameSize
            if atBase > room then
                size = math.max(math.min(H.NAME_FLOOR, size), math.floor(size * room / atBase * 2) / 2)
            end
        end
    end
    if size == frame.nameSize then return end
    frame.nameSize = size
    ApplyMono(name, size, COLOR_BORDER)
    local c = frame.classRailColor
    if c then name:SetTextColor(c[1], c[2], c[3], H.NAME_ALPHA) end
    if not frame.nameConfirmed then ScheduleNameRefit(frame) end
end

local function BuildRowHeader(f, nameRow)
    local H = HEADER

    -- Class plate: dark cut plate with a cyan stroke (Box-matched strokes the tile cyan, not class
    -- colour), the real class icon inset so its square corners clear the chamfer. The icon is a
    -- texture ON the plate: a child frame draws over its parent's regions, so an icon on nameRow
    -- would sit under the plate's fill.
    local mats = FS.ThemeMaterials
    local tileInk = (mats and mats.IsIron and mats.IsIron() and FS.Theme.COLOR_BORDER) or COLOR_POWER   -- the iron plates' line, as the box edge wears
    local plate = BuildCutPlate(nameRow, H.TILE, H.TILE, H.TILE_CHAMFER, H.TILE_FILL, tileInk,
        H.TILE_STROKE_ALPHA)
    plate:SetPoint("TOPLEFT", nameRow, "TOPLEFT", 0, 0)
    plate.fsSkin.glow:Hide() -- the mockup strokes the tile with no glow
    local classIcon = plate:CreateTexture(nil, "ARTWORK")
    classIcon:SetTexture(CLASS_ICON_ATLAS)
    plate.icon = classIcon
    FS.FrameHelpers.SeatCutIcon(plate)
    classIcon:Hide()

    -- Role tag: cut tag holding the T/H/D letter; stroke and letter take the role colour in
    -- UpdateRowRole. Hidden with no assigned role. The name does not move for it.
    local roleTag = BuildCutPlate(nameRow, H.TAG_W, H.TAG_H, H.TAG_CHAMFER, H.TAG_FILL, COLOR_BORDER,
        H.TAG_STROKE_ALPHA)
    roleTag:SetPoint("TOPLEFT", nameRow, "TOPLEFT", H.TILE + H.TAG_GAP, -H.TAG_TOP)
    roleTag.fsSkin.glow:Hide()
    local roleLetter = roleTag:CreateFontString(nil, "OVERLAY")
    ApplyMono(roleLetter, 8.5, COLOR_BORDER)
    roleLetter:SetPoint("CENTER", roleTag, "CENTER", 0, 0)
    roleTag:Hide()

    -- "LV n", right-aligned past the rail's right edge; UpdateRowLevel shows it below max level.
    local levelText = nameRow:CreateFontString(nil, "OVERLAY")
    ApplyMono(levelText, 8.5, { COLOR_MUTED[1], COLOR_MUTED[2], COLOR_MUTED[3], 0.9 })
    levelText:SetPoint("RIGHT", nameRow, "RIGHT", H.RIGHT_EDGE, 0)
    levelText:SetJustifyH("RIGHT")
    levelText:Hide()

    -- LOW tag: red-stroked cut tag with a small red glow, revealed by ALPHA only (the low-HP
    -- driver, see UpdateRowLowHealth) so no Show/Hide ever depends on secret health. Seated by
    -- UpdateRowLevel, which knows whether the level text takes room at the right edge.
    local lowTag = BuildCutPlate(nameRow, H.LOW_W, H.TAG_H, H.TAG_CHAMFER, H.TAG_FILL, COLOR_RED, 1)
    lowTag.fsSkin.glow:SetVertexColor(COLOR_RED[1], COLOR_RED[2], COLOR_RED[3], FS.Theme.GlowScaled(BOX_GLOW_ALPHA))
    local lowText = lowTag:CreateFontString(nil, "OVERLAY")
    ApplyMono(lowText, 8, COLOR_RED)
    lowText:SetPoint("CENTER", lowTag, "CENTER", 0, 0)
    lowText:SetText("LOW")
    SeatLowTag(nameRow, lowTag, false)
    lowTag:SetAlpha(0)
    f.lowHealthTargets[#f.lowHealthTargets + 1] = lowTag

    -- Name: mono, class colour (UpdateRowClassColor), one line. Its right edge sits NAME_RIGHT_GAP
    -- left of the level text (FitRowName seats it, and shrinks the font for a long name); the
    -- FontString's own width truncates what still does not fit.
    local name = nameRow:CreateFontString(nil, "OVERLAY")
    ApplyMono(name, H.NAME_SIZE, COLOR_BORDER)
    name:SetPoint("LEFT", nameRow, "LEFT", NAME_LEFT, 0)
    name:SetPoint("RIGHT", nameRow, "RIGHT", H.RIGHT_EDGE - H.NAME_RIGHT_GAP, 0)
    name:SetJustifyH("LEFT")
    -- Same fix as UnitFrames.lua's name FontString: a space-separated name
    -- otherwise wraps at the space onto a second line hidden below this
    -- narrow row.
    name:SetWordWrap(false)
    if name.SetNonSpaceWrap then name:SetNonSpaceWrap(false) end
    if name.SetMaxLines then name:SetMaxLines(1) end
    name:SetJustifyV("MIDDLE")

    f.nameRow = nameRow
    f.classPlate, f.classIcon = plate, classIcon
    f.roleTag, f.roleLetter = roleTag, roleLetter
    f.name, f.levelText = name, levelText
    f.lowTag, f.lowText = lowTag, lowText
    f.nameSize, f.nameRight = H.NAME_SIZE, H.RIGHT_EDGE - H.NAME_RIGHT_GAP
    f.nameRefit = function()
        f.nameSettling = false
        -- A change that arrived while this was pending has not been fitted at a landed size yet, so
        -- this pass is not its confirm: the next one is.
        f.nameConfirmed = not f.nameStale
        f.nameStale = false
        -- The level text may have been measured before its font landed: read it once more.
        if f.levelKey then
            local w = PlainTextWidth(f.levelText)
            if w and w ~= f.levelWidth then
                f.levelWidth = w
                f.nameConfirmed = false
            end
        end
        FitRowName(f, true)
    end
end

-- One member row: secure click surface (attributes set explicitly, mirroring
-- UnitFrames.lua rather than relying on SecureUnitButton_OnLoad) plus a
-- non-secure `visual` child holding the name row (class plate, role tag, name,
-- LV text, LOW tag) and the health/power bars.
local function BuildPartyRow(unit, frameName, parent, preview)
    local f
    if preview then
        -- The config window's Style tab draws a row from this same code on a plain frame: no secure template, no unit.
        f = CreateFrame("Frame", nil, parent)
        f:SetSize(MEMBER_WIDTH, ROW_HEIGHT)
        f.preview = true
    else
        f = CreateFrame("Button", frameName, parent, "SecureUnitButtonTemplate")
        f:SetSize(MEMBER_WIDTH, ROW_HEIGHT)
        f:RegisterForClicks("AnyUp")
        f:SetAttribute("unit", unit)
        f:SetAttribute("*type1", "target")
        f:SetAttribute("*type2", "togglemenu")
    end
    f.unit = unit

    local visual = CreateFrame("Frame", nil, f)
    visual:SetPoint("TOPLEFT", f, "TOPLEFT")
    visual:SetPoint("TOPRIGHT", f, "TOPRIGHT")
    visual:SetHeight(ROW_HEIGHT)
    f.visual = visual

    BuildRowBox(f, visual)

    local nameRow = CreateFrame("Frame", nil, visual)
    -- the header and the rails seat clear of an iron plate's inner frame line and its stair (Core/ThemeMaterials.lua IronPad, 8 pixels: the
    -- rails start 6.7 below the box top, inside the diagonal of the corner; PAD_X anywhere else)
    local mats = FS.ThemeMaterials
    local padX = mats and mats.IronPad and mats.IronPad(visual, PAD_X, 8) or PAD_X
    f.padX = padX
    if padX ~= PAD_X then f.rowWidth = MEMBER_WIDTH - 2 * padX end
    nameRow:SetPoint("TOPLEFT", visual, "TOPLEFT", padX, 0)
    nameRow:SetPoint("TOPRIGHT", visual, "TOPRIGHT", -padX, 0)
    nameRow:SetHeight(NAME_ROW_HEIGHT)

    BuildRowHeader(f, nameRow)

    local health = CreateLaserRail(visual, RAIL_HEALTH_SPEC)
    -- FULL WIDTH, 2026-09-21. This used to inset by MAINT_COLUMN_WIDTH on the
    -- left and DEBUFF_COLUMN_WIDTH on the right to give the aura icons their
    -- own columns, which left a 69px health bar in a 162px row with dead space
    -- either side. The mock has no side columns at all: `.php` is `flex:2.4`
    -- spanning the whole of `.pmain`, with the role chip ABOVE it in the name
    -- row. The player on seeing the columns: "the hp bar is like 100px wide with a
    -- ton of empty space on either side ... the original mock was how i wanted
    -- it to look". (The icons briefly overlaid the bar's ends after this; see
    -- the ALERTS LIVE OUTSIDE THE PANEL note near ALERT_ICON_SIZE above for
    -- why that was superseded the same day.)
    health.shell:SetPoint("TOPLEFT", nameRow, "BOTTOMLEFT", 0, -RAIL_PAIR_TOP)
    health.shell:SetPoint("TOPRIGHT", nameRow, "BOTTOMRIGHT", 0, -RAIL_PAIR_TOP)
    CreateHealthOverlays(health)
    f.health = health

    -- The alert tray. Built here, ANCHORED in Init off the container's own
    -- outer edge (see Init for the full anchoring rationale). Parented to
    -- `visual` so it inherits the row's out-of-range dimming along with
    -- everything else.
    --
    -- One pool serves both alert kinds. They compete for the same few slots by
    -- urgency rather than each owning reserved space, because a row with two
    -- cleansable debuffs and a missing buff should show the debuffs.
    local alertIcons = {}
    for i = 1, MAX_ALERT_ICONS do
        local icon = CreateAlertIcon(visual)
        icon:SetFrameLevel(health:GetFrameLevel() + 1)
        alertIcons[i] = icon
    end
    f.alertIcons = alertIcons

    -- Corner markers (my heal over time squares), above the rails, on the box's corner.
    local fx = FS.FrameExtras
    if fx and fx.BuildMarkers then
        f.markers = fx.BuildMarkers(visual, health:GetFrameLevel() + 4, f.box)
    end
    -- The in combat layer (engine drawn aura containers, built out of combat on first use). A preview row has no unit.
    if fx and fx.Engine and not preview and unit then
        local origin = CreateFrame("Frame", nil, visual)
        origin:SetSize(1, 1)
        f.trayOrigin = origin
        f.engine = fx.Engine.New(visual, unit, "party", {
            trayOrigin = origin,
            edgeAnchor = function(anchor)
                anchor:SetPoint("TOPLEFT", f.health.shell, "TOPLEFT", 0, 0)
                anchor:SetPoint("BOTTOMRIGHT", f.power.shell, "BOTTOMRIGHT", 0, 0)
            end,
            onMode = function() FS.PartyFrames.EngineMode(f) end,
        })
        if f.markers then f.markers.eng = f.engine end
    end

    -- The laser rail runs the full width of health.shell, no inset.
    local power = CreateLaserRail(visual, RAIL_POWER_SPEC)
    power.shell:SetPoint("TOPLEFT", health.shell, "BOTTOMLEFT", 0, -RAIL_PAIR_GAP)
    power.shell:SetPoint("TOPRIGHT", health.shell, "BOTTOMRIGHT", 0, -RAIL_PAIR_GAP)
    if power.text then power.text:Hide() end
    f.power = power

    -- The halo wraps the pair, so it can only be built once both rails exist.
    -- It lives on the health rail's fsRail, where TintHealthDispel reads it.
    health.fsRail.halo = CreateDispelHalo(health, power)

    return f
end

-------------------------------------------------------------------------------
-- Update logic
-------------------------------------------------------------------------------

-- offline, deadOrGhost for `unit`: the two states that replace the health
-- rail's live treatment. Shared by UpdateRowClassColor and UpdateRowHealth so
-- both agree on when the rail is live.
local function RowDownState(unit)
    local offline = HAS.UNIT_IS_CONNECTED and not UnitIsConnected(unit)
    local deadOrGhost = not offline and HAS.UNIT_IS_DEAD_OR_GHOST and UnitIsDeadOrGhost(unit)
    return offline, deadOrGhost
end

-- Max health for the rail, clamped like the health fill: a secret max cannot
-- be compared, the engine handles the degenerate case itself.
local function ReadHealthMax(unit)
    local max = UnitHealthMax(unit)
    if not IsSecret(max) and max == nil then max = 0 end
    if not IsSecret(max) and max <= 0 then max = 1 end
    return max
end

-- Zeroes both HP rail overlays (dead/offline rows: the bar is emptied, so a
-- heal or shield segment would otherwise float at its left edge).
local function ClearRowOverlays(bar)
    local heal, absorb = bar.healOverlay, bar.absorbOverlay
    if heal then
        heal:SetMinMaxValues(0, 1)
        heal:SetValue(0)
        heal.glow:Hide()
    end
    if absorb then
        absorb:SetMinMaxValues(0, 1)
        absorb:SetValue(0)
    end
end

-- Drives both overlays through whitelisted engine setters only: `max` and the
-- incoming/absorb amounts are secret on every unit but "player", so they go
-- straight to SetMinMaxValues/SetValue with no comparison or arithmetic (do not
-- add an IsSecret -> hide guard here, it would blank the overlay on exactly the
-- party members). `not incoming` is a legal truth-test of a secret number (nil
-- -> false, any number -> true), not a `<= 0` compare; a failed pcall or nil
-- read just means nothing incoming.
local function UpdateRowOverlays(frame, max)
    local bar = frame.health
    local heal, absorb = bar.healOverlay, bar.absorbOverlay
    if heal then
        local ok, incoming = pcall(UnitGetIncomingHeals, frame.unit)
        if not ok or not incoming then incoming = 0 end
        -- Roles page: a healer who turned incoming heals off sees none (the switches of other roles do nothing)
        if FS.Role and FS.Role.Disabled("heal.incoming") then incoming = 0 end
        heal:SetMinMaxValues(0, max)
        heal:SetValue(incoming)
        -- IsSecret first, so the `> 0` compare is never reached for a secret;
        -- the glow just stays hidden on those units.
        heal.glow:SetShown(not IsSecret(incoming) and incoming > 0)
    end
    if absorb then
        local ok, total = pcall(UnitGetTotalAbsorbs, frame.unit)
        if not ok or not total then total = 0 end
        absorb:SetMinMaxValues(0, max)
        absorb:SetValue(total)
    end
end

-- Cheap path for UNIT_HEAL_PREDICTION / UNIT_ABSORB_AMOUNT_CHANGED: refresh the
-- overlays only, leaving the rest of the row alone. A down row stays zeroed.
local function UpdateRowPrediction(frame)
    local offline, deadOrGhost = RowDownState(frame.unit)
    if offline or deadOrGhost then
        ClearRowOverlays(frame.health)
        return
    end
    UpdateRowOverlays(frame, ReadHealthMax(frame.unit))
end

-- LOW HP. Party health is SECRET in combat, so Lua never computes cur/max for this: a Step curve
-- (alpha 1 from 0 up to LOW_HP_FRACTION, 0 above) is evaluated engine-side by UnitHealthPercent
-- and its result goes straight to SetAlpha on every frame in `frame.lowHealthTargets` (the red
-- edge layer and the header's LOW tag). The inverse Step curve (0 up to the threshold, 1 above)
-- drives `frame.lowHealthBase` (the base edge FRAME, so the cyan or dispel edge does not glow under the red; a
-- frame, not its textures, so the glow keeps its own alpha); a second UnitHealthPercent call, since a secret
-- alpha cannot be inverted in Lua. Down rows: targets 0, base 1. Same pattern as FrameHelpers.UpdateCaretFull:
-- both calls pcall'd, `type()` rather than a truth-test on the possibly-secret result, and the first failure
-- latches (logged once under its own boolean, since LogDegradeOnce does not dedupe) so every later call takes
-- the fallback. SetAlpha accepting a secret is UNVERIFIED in game on 16001. Fallback, with no curve API or
-- after the latch: a plain cur/max compare, legal only when neither value is secret; a secret leaves the
-- targets hidden.
-- File scope is at Lua 5.1's 200 local limit, so the curve state lives in a do block and only
-- the driver escapes.
local UpdateRowLowHealth
do
    local HAS_STEP_CURVE_API = type(C_CurveUtil) == "table" and type(C_CurveUtil.CreateCurve) == "function"
        and type(Enum) == "table" and type(Enum.LuaCurveType) == "table"
        and Enum.LuaCurveType.Step ~= nil

    local function BuildLowHealthCurve()
        local curve = C_CurveUtil.CreateCurve()
        curve:SetType(Enum.LuaCurveType.Step)
        curve:AddPoint(0, 1)
        curve:AddPoint(LOW_HP_FRACTION + LOW_HP_EPSILON, 0)
        return curve
    end

    -- The inverse: 0 at or below the threshold, 1 above. Drives the base edge layer.
    local function BuildBaseHealthCurve()
        local curve = C_CurveUtil.CreateCurve()
        curve:SetType(Enum.LuaCurveType.Step)
        curve:AddPoint(0, 0)
        curve:AddPoint(LOW_HP_FRACTION + LOW_HP_EPSILON, 1)
        return curve
    end

    local LOW_HEALTH_CURVE, BASE_HEALTH_CURVE
    if HAS.UNIT_HEALTH_PERCENT and HAS_STEP_CURVE_API then
        local ok, curve = pcall(BuildLowHealthCurve)
        local okBase, baseCurve = pcall(BuildBaseHealthCurve)
        if ok and okBase then
            LOW_HEALTH_CURVE, BASE_HEALTH_CURVE = curve, baseCurve
        else
            ReportOnce("low health curve", ok and baseCurve or curve)
        end
    end

    local lowHealthBroken = false
    local warnedLowHealth = false

    local function SetAlphaAll(targets, alpha)
        for _, target in ipairs(targets) do
            if not pcall(target.SetAlpha, target, alpha) then return false end
        end
        return true
    end

    -- `alpha` drives the low-HP targets (red layer, LOW tag), `baseAlpha` the base edge layer.
    local function SetLowHealthAlpha(frame, alpha, baseAlpha)
        local ok = SetAlphaAll(frame.lowHealthTargets, alpha)
        return SetAlphaAll(frame.lowHealthBase, baseAlpha) and ok
    end

    -- `down` (dead, ghost, offline) hides every low-HP target and keeps the base edge (the steel
    -- dashes' host row) at 1, without reading health at all.
    function UpdateRowLowHealth(frame, down)
        if down then
            SetLowHealthAlpha(frame, 0, 1)
            return
        end
        local unit = frame.unit
        if LOW_HEALTH_CURVE and not lowHealthBroken then
            local ok, alpha = pcall(UnitHealthPercent, unit, false, LOW_HEALTH_CURVE)
            local okBase, baseAlpha = pcall(UnitHealthPercent, unit, false, BASE_HEALTH_CURVE)
            if ok and okBase and type(alpha) == "number" and type(baseAlpha) == "number"
                and SetLowHealthAlpha(frame, alpha, baseAlpha) then return end
            lowHealthBroken = true
            if not warnedLowHealth then
                warnedLowHealth = true
                FS.LogDegradeOnce("partyframes_lowhp_curve",
                    "|cffff4488Forever STUwave|r: party low-HP curve refused, falling back to a plain compare")
            end
        end
        local cur, max = UnitHealth(unit), UnitHealthMax(unit)
        local low = false  -- unknown (secret) health: red stays 0 and the base edge stays 1
        if not IsSecret(cur) and not IsSecret(max) and type(cur) == "number" and type(max) == "number"
            and max > 0 then
            low = cur / max <= LOW_HP_FRACTION
        end
        SetLowHealthAlpha(frame, low and 1 or 0, low and 0 or 1)
    end
end

local function UpdateRowHealth(frame)
    local unit = frame.unit
    local bar = frame.health

    -- Dead/ghost/offline: replace the numeric reading entirely instead of
    -- letting a corpse's low-but-nonzero health read as "critically low" or
    -- an offline member's stale cached health read as current. Both
    -- predicates are PLAIN per the secret-value audit (neither is on the
    -- health/power/absorbs/range secret list), so they are truth-tested
    -- directly; only their presence on this client is feature-detected.
    -- The rail color is applied here in both states: grey when down, the
    -- class color UpdateRowClassColor stored on the frame when live. That
    -- color is applied only once per state change (see SetLaserRailColor).
    local offline, deadOrGhost = RowDownState(unit)

    if offline or deadOrGhost then
        bar:SetMinMaxValues(0, 1)
        bar:SetValue(0)
        ClearRowOverlays(bar)
        SetLaserRailDesaturated(bar, true)
        SetLaserRailColor(bar, STATE_BAR_COLOR[1], STATE_BAR_COLOR[2], STATE_BAR_COLOR[3])
        bar.text:SetTextColor(1, 1, 1, 1)
        bar.text:SetAlpha(1)   -- the missing-amount gate may have left it at 0
        if offline then
            bar.text:SetText(STATE_OFFLINE_TEXT)
        elseif HAS.UNIT_IS_GHOST and UnitIsGhost(unit) then
            bar.text:SetText(STATE_GHOST_TEXT)
        else
            bar.text:SetText(STATE_DEAD_TEXT)
        end
        bar.text:Show()
        frame.name:SetAlpha(STATE_ROW_ALPHA)
        bar.shell:SetAlpha(STATE_ROW_ALPHA)
        frame.power.shell:SetAlpha(STATE_ROW_ALPHA)
        frame.classPlate:SetAlpha(STATE_ROW_ALPHA)
        frame.roleTag:SetAlpha(STATE_ROW_ALPHA)
        frame.levelText:SetAlpha(STATE_ROW_ALPHA)
        -- Bloom and spark would sit as a stray dot at the left of the
        -- emptied rail; the live path below re-shows them.
        bar.fsRail.host:SetShown(false)
        frame.rowDown = true
        ApplyBoxEdge(frame)
        UpdateRowLowHealth(frame, true)
        return
    end

    -- Clear any state treatment left over from a prior dead/offline pass
    -- before showing a live reading.
    SetLaserRailDesaturated(bar, false)
    local railColor = frame.classRailColor or COLOR_HEALTH
    SetLaserRailColor(bar, railColor[1], railColor[2], railColor[3])
    bar.fsRail.host:SetShown(true)
    frame.name:SetAlpha(1)
    bar.shell:SetAlpha(1)
    frame.power.shell:SetAlpha(1)
    frame.classPlate:SetAlpha(1)
    frame.roleTag:SetAlpha(1)
    frame.levelText:SetAlpha(1)
    frame.rowDown = false
    ApplyBoxEdge(frame)

    local cur = UnitHealth(unit)
    if not IsSecret(cur) and cur == nil then cur = 0 end
    local max = ReadHealthMax(unit)

    bar:SetMinMaxValues(0, max)
    bar:SetValue(cur)
    UpdateRowOverlays(frame, max)
    FS.PartyFrames.WriteHealthText(frame, cur, max)
    UpdateRowLowHealth(frame, false)
end

local function UpdateRowPower(frame)
    local unit = frame.unit
    local max = UnitPowerMax(unit) or 0
    -- Secret max cannot be compared at all. Showing unconditionally rendered an
    -- empty "0 / 0" bar on manaless NPCs, so fall back to a plain signal:
    -- real players always have a power bar, NPCs often do not.
    local show
    if IsSecret(max) then
        local isPlayer = UnitIsPlayer(unit)
        show = IsSecret(isPlayer) or (isPlayer and true or false)
    else
        show = max > 0
    end
    if frame.powerOff then show = false end   -- the power bar height is 0 (PartyFrames.SeatBars)
    frame.power.shell:SetShown(show)
    if not show then
        if frame.power.text then frame.power.text:Hide() end
        return
    end

    local cur = UnitPower(unit) or 0
    -- Secret max (any unit but "player") cannot be compared; the engine
    -- handles the degenerate case itself, so only clamp when we may look.
    if not IsSecret(max) and max <= 0 then max = 1 end

    local bar = frame.power
    bar:SetMinMaxValues(0, max)
    bar:SetValue(cur)
    -- Bloom and spark would sit as a stray dot at the left of an empty rail.
    FS.FrameHelpers.UpdatePowerHostEmpty(bar.fsRail.host, unit)

    local powerType = UnitPowerType(unit)
    local color = POWER_COLORS[powerType] or FS.Theme.COLOR_MANA or COLOR_POWER
    SetLaserRailColor(bar, color[1], color[2], color[3])
    FS.PartyFrames.WritePowerText(frame, cur, max)
end

-- A secret name (12.0) is returned as is: it cannot be trimmed, compared or measured, only handed
-- to SetText.
local function GetFullUnitName(unit)
    local full
    if HAS.GET_UNIT_NAME then
        full = GetUnitName(unit, true)
        if IsSecret(full) then return full end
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

-- Upper-cased only when the name is a plain string (the mockup's .toUpperCase()); a secret name
-- goes to SetText untouched.
local function UpdateRowName(frame)
    local full = GetFullUnitName(frame.unit)
    local plain = nil
    if not IsSecret(full) and type(full) == "string" then
        full = full:upper()
        if full ~= "" then plain = full end
    end
    frame.name:SetText(full)
    frame.nameText = plain -- nil for a secret or empty name: never measured
    FitRowName(frame)
end

-- "LV n" below MAX_PLAYER_LEVEL, hidden at it (a max level party is the common case and the text
-- would just be noise). The LOW tag's seat depends on whether the text takes room, so re-seat it.
-- Only a change of level does any work.
local function UpdateRowLevel(frame)
    local lvl = UnitLevel(frame.unit)
    local show = (lvl and lvl > 0 and lvl ~= MAX_PLAYER_LEVEL) and true or false
    if FS.FrameStyle and FS.FrameStyle.Get("party", "level") == false then show = false end   -- the Style tab's Level switch
    local key = show and lvl or false
    if frame.levelKey == key then return end
    frame.levelKey = key
    frame.levelText:SetShown(show)
    if show then frame.levelText:SetText("LV " .. lvl) end
    SeatLowTag(frame.nameRow, frame.lowTag, show)
    -- The level's measured width is the room it takes from the name, which is fitted again.
    frame.levelWidth = show and (PlainTextWidth(frame.levelText) or HEADER.LEVEL_RESERVE) or 0
    FitRowName(frame)
    if show then ScheduleNameRefit(frame) end -- re-measures the level width next frame
end

-- Resolves the unit's class color (player row included) and stores it on
-- `frame.classRailColor` for UpdateRowHealth's live path; applies it to the
-- rail through SetLaserRailColor (core gradient, track, bloom and spark all
-- follow) only while the unit is live, so a dead/offline rail is tinted once,
-- grey, by UpdateRowHealth instead of flip-flopping through the class color.
-- Falls back to the flat COLOR_HEALTH when the class lookup is unavailable or
-- misses -- pets never call this (kept at COLOR_HEALTH in BuildPetSlot).
local function UpdateRowClassColor(frame)
    local _, classFile = UnitClass(frame.unit)
    -- A secret token (a battleground) may not index a table: no class, the flat fallback.
    if FS.IsSecret(classFile) or type(classFile) ~= "string" then classFile = nil end
    local coords = HAS.CLASS_ICON_TCOORDS and classFile and CLASS_ICON_TCOORDS[classFile]
    if coords then
        frame.classIcon:SetTexCoord(unpack(coords))
        frame.classIcon:SetShown(not (FS.FrameStyle and FS.FrameStyle.Get("party", "portrait") == true))   -- the Portrait switch takes the spot
    else
        frame.classIcon:Hide()
    end
    local classColor = HAS.RAID_CLASS_COLORS and classFile and RAID_CLASS_COLORS[classFile]
    local color = classColor and { classColor.r, classColor.g, classColor.b, 1 } or COLOR_HEALTH
    frame.classRailColor = color
    frame.name:SetTextColor(color[1], color[2], color[3], HEADER.NAME_ALPHA)
    local offline, deadOrGhost = RowDownState(frame.unit)
    if not (offline or deadOrGhost) then
        SetLaserRailColor(frame.health, color[1], color[2], color[3])
    end
end

-- The role tag: stroke and letter in the role colour, hidden with no assigned role.
local function UpdateRowRole(frame)
    local role = HAS.ROLE_API and UnitGroupRolesAssigned(frame.unit) or nil
    local style = role and ROLE_STYLE[role]
    if not style or (FS.FrameStyle and FS.FrameStyle.Get("party", "role") == false) then
        frame.roleTag:Hide()
        return
    end
    local color = style[2]
    frame.roleLetter:SetText(style[1])
    frame.roleLetter:SetTextColor(color[1], color[2], color[3], 1)
    if FS.GroupCells then FS.GroupCells.PartyRole(frame, role, color) end   -- Role tag Style: Glyph
    frame.roleTag.fsSkin.border.ring:SetVertexColor(color[1], color[2], color[3], HEADER.TAG_STROKE_ALPHA)
    frame.roleTag:Show()
end

local function UpdateRowPet(frame)
    local pet = frame.petFrame
    if not pet then return end
    pet:ApplyTargetEdge()
    -- The secure unit watch already hides the whole column without a pet; the label also
    -- follows the plain existence read so it can never show over an empty slot.
    local exists = UnitExists(pet.unit)
    pet.petLabel:SetShown(exists and true or false)
    if not exists then
        pet.health:SetValue(0)
        return
    end

    local cur = UnitHealth(pet.unit)
    local max = UnitHealthMax(pet.unit)
    if not IsSecret(cur) and cur == nil then cur = 0 end
    if not IsSecret(max) and max == nil then max = 0 end
    -- Secret max (any unit but "player") cannot be compared; the engine
    -- handles the degenerate case itself, so only clamp when we may look.
    if not IsSecret(max) and max <= 0 then max = 1 end
    pet.health:SetMinMaxValues(0, max)
    pet.health:SetValue(cur)
end

-- Builds this row's alert list, most urgent first, and paints it into the
-- tray outside the panel. One pass for both alert kinds, because they share
-- the slots: a row with two cleansable debuffs AND a missing buff should show
-- the debuffs, and that decision cannot be made by two functions that do not
-- know about each other.
--
-- Only called (via UpdateAuras) once the unit is confirmed to exist.
local function UpdateRowAlerts(frame)
    local unit = frame.unit

    -- Aura reads are refused under combat lockdown, and each refusal costs a
    -- long error string; five rows on a ticker was the bulk of the memory
    -- The player watched climb. Hold whatever is already on the row instead.
    if not FS.AurasReadable() then return end

    local cleansable, harmful = ScanDebuffs(unit)
    -- Roles page: a healer who turned "Highlight what I can dispel" off gets no halo and no cleanse icons
    if FS.Role and FS.Role.Disabled("heal.dispel") then cleansable = {} end
    local style = FS.FrameStyle
    local function opt(suffix) return style.Get("party", suffix) end   -- only called with a style module

    -- The corner squares (my heal over time) read the same pass; a refused read left the old ones standing above.
    local offline, deadOrGhost = RowDownState(unit)
    if frame.markers then
        if offline or deadOrGhost then
            FS.FrameExtras.PaintMarkers(frame.markers, "party", frame.markers.list, 0)   -- nothing to read on a down member
        else
            FS.FrameExtras.UpdateMarkers(frame.markers, unit, "party", harmful)
        end
    end

    -- The health rail's dispel halo carries the dispel colour: that is the
    -- at-a-glance signal, and it reads from across the screen where a 22px
    -- icon does not.
    local pick = FS.GroupCells and FS.GroupCells.PickDispel("party", cleansable, harmful) or cleansable[1]
    if pick then
        SetRowDispel(frame, GetDispelColor(pick.dispelType) or COLOR_CLEANSABLE_UNKNOWN)
    else
        SetRowDispel(frame, nil)
    end

    local alerts = {}
    local alertsOn = not style or opt("alerts") == true
    local maxShown = style and style.Number("party", "alertMax") or 3
    local debuffCap = math.max(1, maxShown - 1)

    -- 1. Cleansable debuffs. CLEANSABLE ONLY: this used to fall back to the
    -- first plain HARMFUL debuff when nothing was cleansable, which is worse
    -- than blank because it pulls a healer's eye to something he cannot act
    -- on. General debuff awareness, if wanted, needs its own affordance.
    for i = 1, (alertsOn and (not style or opt("alertCleanse") == true)) and math.min(#cleansable, debuffCap) or 0 do
        local aura = cleansable[i]
        alerts[#alerts + 1] = {
            texture = aura.icon,
            tint = nil,
            ring = GetDispelColor(aura.dispelType) or COLOR_CLEANSABLE_UNKNOWN,
            ringAlpha = ALERT_RING_ALPHA,
            glowAlpha = ALERT_GLOW_ALPHA,
            unit = unit,
            auraIndex = aura.index,
            filter = aura.filter,
            name = aura.name,
            spellId = aura.spellId,
        }
    end

    -- 2. Party buffs the player can provide, after the debuffs: ONLY a missing one
    -- alerts, shown as the spell's icon in the dim red look inside a red ring. A buff
    -- that is up is never an alert, whatever time it has left, and a class with no
    -- party buff (or a spell not yet learned) never reaches here. A dead, ghost
    -- or offline member cannot be buffed, so it is skipped before any aura read.
    local buffs, buffCount = nil, 0
    if alertsOn and (not style or opt("alertBuffs") == true) and not offline and not deadOrGhost then
        buffs, buffCount = EvaluatePartyBuffs(unit)
    end
    for i = 1, buffCount do
        local entry = buffs[i]
        if entry.reason == "missing" then
            alerts[#alerts + 1] = {
                texture = entry.icon,
                tint = MAINT_MISSING_COLOR,
                ring = COLOR_RED,
                ringAlpha = ALERT_RING_ALPHA_MISSING,
                glowAlpha = ALERT_GLOW_ALPHA_MISSING,
                name = entry.buff.spell,
                spellId = entry.state.id,
                missingText = "Missing: " .. entry.buff.spell,
            }
        end
    end

    for i = 1, MAX_ALERT_ICONS do
        local icon = frame.alertIcons[i]
        local alert = i <= maxShown and alerts[i] or nil
        if alert then
            icon.tex:SetTexture(alert.texture)
            local t = alert.tint
            if t then
                icon.tex:SetVertexColor(t[1], t[2], t[3], t[4] or 1)
            else
                icon.tex:SetVertexColor(1, 1, 1, 1)
            end
            -- The ring and glow are retinted on every paint: the pool hands a tile that
            -- showed a debuff to a missing buff (and back), so a stale colour would stick.
            local skin = icon.fsSkin
            local ring = alert.ring
            if skin and skin.border and skin.border.ring and skin.glow and ring then
                skin.border.ring:SetVertexColor(ring[1], ring[2], ring[3], alert.ringAlpha)
                skin.glow:SetVertexColor(ring[1], ring[2], ring[3], FS.Theme.GlowScaled(alert.glowAlpha))
            end
            -- A missing buff has no aura to look up (it carries missingText
            -- instead), so reset every tooltip key rather than leaving the
            -- previous alert's behind them.
            icon.unit = alert.unit
            icon.auraIndex = alert.auraIndex
            icon.filter = alert.filter
            -- The spell id and name for the in-combat tooltip; a missing or secret id clears the previous
            -- alert's, so a pooled tile never shows a stale spell.
            SetTipSpell(icon, alert.spellId, alert.name)
            icon.missingText = alert.missingText
            icon:Show()
        else
            icon:Hide()
        end
    end
end

-- Aura step (Parts A/B/C combined), wired into UpdateAll via TryStep;
-- UpdateAll itself is invoked from WireRowEvents' UNIT_AURA (and other)
-- event handlers, not called directly by them. Early-returns on a
-- nonexistent unit (e.g. an empty party slot) instead of scanning auras for it.
local function UpdateAuras(frame)
    FS.PartyFrames.EngineStep(frame)
    if not UnitExists(frame.unit) then
        for _, icon in ipairs(frame.alertIcons) do icon:Hide() end
        SetRowDispel(frame, nil)
        if frame.markers then FS.FrameExtras.PaintMarkers(frame.markers, "party", frame.markers.list, 0) end
        return
    end
    UpdateRowAlerts(frame)
end

-- Out-of-range dimming, checked independently for the member and its pet.
-- Both apply alpha to their non-secure `.visual` child (not the secure
-- button itself) so member name/health/power/role/level fade together and
-- the pet's health bar fades separately. A separate pass from UpdateAll --
-- called by the Init ticker, not a TryStep here.
-- UnitInRange returns a SECRET BOOLEAN to tainted code on this client, and
-- a secret boolean is the one type tainted code may not even truth-test --
-- `inRange and A or B` throws. It fired on the range ticker, so it threw
-- ~1000 times a session. Feature-detect the engine setter that consumes a
-- secret boolean directly; if this build lacks it, leave the row at full
-- alpha (no dimming) rather than throw every tick.
local function ApplyRangeAlpha(region, inRange, outAlpha)
    outAlpha = type(outAlpha) == "number" and outAlpha or RANGE_ALPHA_OUT_RANGE   -- the Cells group's out of range opacity
    if IsSecret(inRange) then
        if type(region.SetAlphaFromBoolean) == "function" then
            region:SetAlphaFromBoolean(inRange, RANGE_ALPHA_IN_RANGE, outAlpha)
        else
            region:SetAlpha(RANGE_ALPHA_IN_RANGE)
        end
        return
    end
    region:SetAlpha(inRange and RANGE_ALPHA_IN_RANGE or outAlpha)
end

local function UpdateRangeFor(frame)
    if not HAS.UNIT_IN_RANGE then return end

    if not UnitExists(frame.unit) then frame.visual:SetAlpha(RANGE_ALPHA_IN_RANGE); return end

    -- UnitInRange is only meaningful for OTHER group members. It returns false
    -- for "player", and false for everyone while ungrouped, which dimmed the
    -- player's own row to 40% permanently once the secret-boolean fix made the
    -- call actually take effect. You are never out of range of yourself.
    -- (Roles page: a healer who turned the fade off keeps every row at full alpha, the same branch)
    if frame.unit == "player" or not IsInGroup() or (FS.Role and FS.Role.Disabled("heal.range")) then
        frame.visual:SetAlpha(RANGE_ALPHA_IN_RANGE)
        if frame.petFrame then frame.petFrame.visual:SetAlpha(RANGE_ALPHA_IN_RANGE) end
        return
    end

    local out = FS.GroupCells and FS.GroupCells.OutAlpha("party")
    ApplyRangeAlpha(frame.visual, UnitInRange(frame.unit), out)

    local pet = frame.petFrame
    if pet and UnitExists(pet.unit) then
        ApplyRangeAlpha(pet.visual, UnitInRange(pet.unit), out)
    end
end

local function UpdateAll(frame)
    if not UnitExists(frame.unit) then return end
    -- classColor before health: it stores frame.classRailColor, which
    -- UpdateRowHealth's live path applies.
    TryStep(frame, "classColor", UpdateRowClassColor)
    TryStep(frame, "health", UpdateRowHealth)
    TryStep(frame, "power", UpdateRowPower)
    TryStep(frame, "name", UpdateRowName)
    TryStep(frame, "level", UpdateRowLevel)
    TryStep(frame, "role", UpdateRowRole)
    TryStep(frame, "pet", UpdateRowPet)
    TryStep(frame, "extras", function(f) FS.PartyFrames.UpdateExtras(f) end)
    TryStep(frame, "auras", UpdateAuras)
    if FS.FrameExtras and FS.FrameExtras.UpdateGroupRow then TryStep(frame, "aggro", FS.FrameExtras.UpdateGroupRow) end
end

-------------------------------------------------------------------------------
-- Events
-------------------------------------------------------------------------------

local SafeRegisterUnitEvent = FS.FrameHelpers.SafeRegisterUnitEvent
-- Same silent swallow the old inline pcall had (an unknown event is just absent).
local function IgnoreRegisterFailure() end

local function WireRowEvents(frame)
    local events = CreateFrame("Frame")
    events:RegisterUnitEvent("UNIT_HEALTH", frame.unit, frame.petFrame and frame.petFrame.unit or nil)
    events:RegisterUnitEvent("UNIT_MAXHEALTH", frame.unit, frame.petFrame and frame.petFrame.unit or nil)
    events:RegisterUnitEvent("UNIT_POWER_UPDATE", frame.unit)
    events:RegisterUnitEvent("UNIT_MAXPOWER", frame.unit)
    events:RegisterUnitEvent("UNIT_DISPLAYPOWER", frame.unit)
    events:RegisterUnitEvent("UNIT_NAME_UPDATE", frame.unit)
    events:RegisterUnitEvent("UNIT_PET", frame.unit)
    events:RegisterUnitEvent("UNIT_AURA", frame.unit)
    -- UNIT_CONNECTION is UNVERIFIED on this interface-16001 client (same
    -- caution as moduleEvents' PLAYER_ROLES_ASSIGNED registration in Init
    -- below); RegisterEvent/RegisterUnitEvent can throw on an unrecognized
    -- name, so it goes through pcall. Drives UpdateRowHealth's offline
    -- treatment on top of the existing health events.
    pcall(events.RegisterUnitEvent, events, "UNIT_CONNECTION", frame.unit)
    -- Drive the HP rail's heal and absorb overlays; same UNVERIFIED/pcall
    -- treatment, and only when the matching read API exists.
    if HAS.INCOMING_HEALS then
        SafeRegisterUnitEvent(events, "UNIT_HEAL_PREDICTION", frame.unit, IgnoreRegisterFailure)
    end
    if HAS.TOTAL_ABSORBS then
        SafeRegisterUnitEvent(events, "UNIT_ABSORB_AMOUNT_CHANGED", frame.unit, IgnoreRegisterFailure)
    end
    -- Aggro (a ring and a share of the mob's threat): feature detected, an event the client lacks is skipped.
    SafeRegisterUnitEvent(events, "UNIT_THREAT_SITUATION_UPDATE", frame.unit, IgnoreRegisterFailure)
    SafeRegisterUnitEvent(events, "UNIT_THREAT_LIST_UPDATE", frame.unit, IgnoreRegisterFailure)
    events:RegisterEvent("PLAYER_ENTERING_WORLD")
    -- Extras: the PvP tag, the leader crown and the portrait (any event that is not handled above redraws the row)
    SafeRegisterUnitEvent(events, "UNIT_FLAGS", frame.unit, IgnoreRegisterFailure)
    SafeRegisterUnitEvent(events, "UNIT_PORTRAIT_UPDATE", frame.unit, IgnoreRegisterFailure)
    pcall(events.RegisterEvent, events, "PARTY_LEADER_CHANGED")
    -- Same gap as Buffs.lua, same fix: UpdateRowAlerts bails under lockdown, so
    -- every aura change during a fight is dropped. Without a re-scan when
    -- lockdown lifts, a debuff that outlives the fight leaves the cleanse slot
    -- and the health rail's dispel halo stale until the next aura change.
    events:RegisterEvent("PLAYER_REGEN_ENABLED")
    events:SetScript("OnEvent", function(_, event)
        if event == "UNIT_THREAT_SITUATION_UPDATE" or event == "UNIT_THREAT_LIST_UPDATE" then
            if UnitExists(frame.unit) and FS.FrameExtras and FS.FrameExtras.UpdateGroupRow then
                TryStep(frame, "aggro", FS.FrameExtras.UpdateGroupRow)
            end
            return
        end
        if event == "UNIT_HEAL_PREDICTION" or event == "UNIT_ABSORB_AMOUNT_CHANGED" then
            if UnitExists(frame.unit) then TryStep(frame, "prediction", UpdateRowPrediction) end
            return
        end
        UpdateAll(frame)
        if event == "PLAYER_ENTERING_WORLD" then
            UpdateRangeFor(frame)
        end
    end)
    -- The regen scan above can be refused while the client still says auras are secret; this
    -- runs the same refresh once reads work (the shared retry chain, Theme.lua).
    FS.OnAurasReadable(function() UpdateAll(frame) end)
    frame.events = events
end

-------------------------------------------------------------------------------
-- Init (secure frame creation + SetAttribute + RegisterUnitWatch must run out
-- of combat)
-------------------------------------------------------------------------------

-------------------------------------------------------------------------------
-- Blizzard's own party frames
-------------------------------------------------------------------------------

-- This client (interface 16001, the 12.x engine) has no PartyMemberFrame1..4 or
-- PartyMemberFrameNPetFrame globals: looking those up found nothing and left Blizzard's
-- party frames drawn beside ours (playtest 2026-10-04). The real ones (Blizzard_UnitFrame
-- PartyFrame.lua, PartyMemberFrame.lua, CompactPartyFrame.lua):
--   PartyFrame: the Edit Mode Party system. Its pooled PartyMemberFrameTemplate members
--     (parentKey MemberFrame1..4, each with a PetFrame child) are CHILDREN of it, and a
--     GROUP_ROSTER_UPDATE / PartyFrame OnShow re-acquires them from the pool and re-runs
--     Setup, which re-registers their events.
--   CompactPartyFrame: the "raid-style party frames" variant. Generated on demand by
--     CompactRaidFrameContainer, and PARENTED TO PartyFrame (CompactPartyFrame_Generate; the
--     container's PARTY branch never reparents it). Its member and pet frames are the
--     memberUnitFrames / petUnitFrames lists.
-- Alpha multiplies down the parent chain, so dimming PartyFrame alone hides the member
-- frames, the pet frames, the party background and CompactPartyFrame, including any pool
-- frame or compact frame created later and any alpha Blizzard writes on a child (out-of-range
-- fading). The rest of the sweep is only the events and the mouse, neither of which
-- inherits: each frame is dimmed through DimBlizzardFrame (UnregisterAllEvents, its child
-- bars' events, SetAlpha(0), EnableMouse(false)).
-- Why this adds no taint: it is dim-not-hide on purpose. Nothing here calls Hide, HookScript,
-- SetScript, SetParent or hooksecurefunc, and nothing writes a field on a Blizzard table, so
-- UnitFrame_Update, CompactUnitFrame_UpdateAll and PartyFrame:Layout run exactly as they
-- would unmodified. ElvUI's 12.x path (oUF blizzard.lua handleFrame) Hides and reparents
-- PartyFrame and hooks Show on CompactPartyFrame; that is the Hide-plus-hook combination
-- the CLAUDE.md FrameHelpers entry rules out for Edit Mode systems. The raid frames are NOT
-- swept here: CompactRaidFrameContainer belongs to the raid grid (RaidFrames.lua), which dims it
-- the same dim-not-hide way while its own switch is on and leaves it alone while it is off. The
-- manager tab (CompactRaidFrameManager, the gold pull-out on the left edge), which Blizzard shows
-- in any group, is this file's: in a party it is dimmed and its mouse switched off, and in a raid
-- both come back. Its events are left alone, so it stays current. Its markers and ready check
-- are out of reach in a party until this addon has its own.
-- Alpha 0 still hit-tests and the mouse does not inherit, so every mouse-taking descendant is
-- switched off, not only the frames DimBlizzardFrame sweeps (one level of children): the pool
-- member's HealthBarContainer.HealthBar forwards OnMouseUp to the member's Click (an invisible
-- click-to-target), the PartyAuraFrameTemplate buttons under member.AuraFrameContainer and
-- PetFrame.AuraFrameContainer are mouse-enabled with OnEnter tooltips (phantom debuff
-- tooltips over empty screen), and a compact unit frame holds buttons of its own.
local MOUSE_SWEEP_DEPTH = 6

local function DisableMouseTree(frame, depth)
    if frame.EnableMouse then pcall(frame.EnableMouse, frame, false) end
    if depth > 0 and frame.GetChildren then
        for _, child in ipairs({ frame:GetChildren() }) do
            DisableMouseTree(child, depth - 1)
        end
    end
end

-- Aura buttons are made lazily (a pool Acquire after the first aura lands), so the load
-- sweep cannot see them. Only the two aura containers of each pool member are walked here,
-- which keeps the per-UNIT_AURA rerun to a handful of frames.
local function DisablePartyAuraMouse()
    local partyFrame = _G.PartyFrame
    if not partyFrame then return end
    for _, member in ipairs({ partyFrame:GetChildren() }) do
        local pet = member.PetFrame
        if pet then
            for _, container in ipairs({ member.AuraFrameContainer, pet.AuraFrameContainer }) do
                DisableMouseTree(container, 2)
            end
        end
    end
end

local function SilenceBlizzardParty()
    local partyFrame, compact = _G.PartyFrame, _G.CompactPartyFrame
    if not partyFrame and not compact then
        FS.LogDegradeOnce("partyframes_noblizzardparty",
            "ForeverSTUwave: neither PartyFrame nor CompactPartyFrame exists; "
            .. "Blizzard's party frames were not dimmed")
        return
    end
    -- One throwing frame must not abort the ones after it: each step is its own pcall and the
    -- first error is reported once at the end.
    local firstError
    local function Step(fn, ...)
        local ok, err = pcall(fn, ...)
        if not ok and not firstError then firstError = err end
    end
    local function DimUnitFrames(list)
        for _, unitFrame in ipairs(list or {}) do
            Step(DimBlizzardFrame, unitFrame)
        end
    end
    if partyFrame then
        Step(DimBlizzardFrame, partyFrame)
        -- Pool members only: a child that has a PetFrame. The sweep inside DimBlizzardFrame
        -- already switched the mouse off on each member itself (and on its direct children);
        -- this adds the member's events, its bars' events, and the pet button.
        for _, child in ipairs({ partyFrame:GetChildren() }) do
            if child.PetFrame then
                Step(DimBlizzardFrame, child)
                Step(DimBlizzardFrame, child.PetFrame)
            end
        end
        Step(DisableMouseTree, partyFrame, MOUSE_SWEEP_DEPTH)  -- includes CompactPartyFrame under it
    end
    if compact then
        Step(DimBlizzardFrame, compact)
        DimUnitFrames(compact.memberUnitFrames)
        DimUnitFrames(compact.petUnitFrames)
        Step(DisableMouseTree, compact, MOUSE_SWEEP_DEPTH)
    end
    if firstError then error(firstError, 0) end
end

-- Silence now, and again whenever Blizzard may have built or re-armed a party frame: the
-- roster (pool members re-acquired, CompactPartyFrame:RefreshMembers), entering the world
-- (frames created after our Init), an Edit Mode layout change (toggling raid-style party
-- frames generates or re-lays CompactPartyFrame). The rerun is deferred one frame so it
-- lands after Blizzard's own handlers of the same event, and skipped in combat (mouse
-- changes on protected unit buttons are forbidden then) until PLAYER_REGEN_ENABLED. The
-- pool re-uses the same member objects and nothing in Blizzard's party code calls
-- EnableMouse, so a mouse switched off once stays off across a re-acquire; only the events
-- Setup re-registers are live until the combat-pending sweep runs.
local function WatchBlizzardParty()
    local pending, queued, auraQueued = false, false, false
    -- The manager tab: parked (alpha 0, mouse off) outside a raid. `managerMouse` holds the
    -- frames whose mouse was switched off, so a raid gives back exactly those.
    local managerMouse
    local function ParkRaidManager()
        local manager = _G.CompactRaidFrameManager
        if not manager then return end
        local inRaid = type(IsInRaid) == "function" and IsInRaid()
        if inRaid then
            if not managerMouse then return end
            manager:SetAlpha(1)
            for _, frame in ipairs(managerMouse) do frame:EnableMouse(true) end
            managerMouse = nil
            return
        end
        manager:SetAlpha(0)
        managerMouse = managerMouse or {}
        local function Walk(frame, depth)
            if frame.IsMouseEnabled and frame:IsMouseEnabled() then
                frame:EnableMouse(false)
                managerMouse[#managerMouse + 1] = frame
            end
            if depth > 0 and frame.GetChildren then
                for _, child in ipairs({ frame:GetChildren() }) do Walk(child, depth - 1) end
            end
        end
        Walk(manager, MOUSE_SWEEP_DEPTH)
    end
    local function Sweep()
        queued = false
        if InCombatLockdown() then
            pending = true
            return
        end
        pending = false
        local ok, err = pcall(SilenceBlizzardParty)
        if not ok then
            FS.LogDegradeOnce("partyframes_blizzardsweep",
                "ForeverSTUwave: dimming Blizzard's party frames failed: " .. tostring(err))
        end
        ok, err = pcall(ParkRaidManager)
        if not ok then
            FS.LogDegradeOnce("partyframes_raidmanager",
                "ForeverSTUwave: dimming the raid manager tab failed: " .. tostring(err))
        end
    end
    local function AuraSweep()
        auraQueued = false
        if InCombatLockdown() then
            pending = true
            return
        end
        pcall(DisablePartyAuraMouse)
    end
    local function After(fn)
        if C_Timer and C_Timer.After then
            C_Timer.After(0, fn)
        else
            fn()
        end
    end
    local watcher = CreateFrame("Frame")
    -- RegisterEvent throws on an unrecognized name; EDIT_MODE_LAYOUTS_UPDATED is not
    -- confirmed on every build.
    for _, event in ipairs({ "PLAYER_ENTERING_WORLD", "GROUP_ROSTER_UPDATE",
                             "EDIT_MODE_LAYOUTS_UPDATED", "PLAYER_REGEN_ENABLED" }) do
        pcall(watcher.RegisterEvent, watcher, event)
    end
    -- UNIT_AURA for the party and party pet units: the cheap trigger for lazily made aura
    -- buttons, coalesced to one sweep per frame.
    pcall(watcher.RegisterUnitEvent, watcher, "UNIT_AURA",
        "party1", "party2", "party3", "party4",
        "partypet1", "partypet2", "partypet3", "partypet4")
    watcher:SetScript("OnEvent", function(_, event)
        if event == "PLAYER_REGEN_ENABLED" then
            if pending then Sweep() end
            return
        end
        if event == "UNIT_AURA" then
            if not auraQueued then
                auraQueued = true
                After(AuraSweep)
            end
            return
        end
        if queued then return end
        queued = true
        After(Sweep)
    end)
    Sweep()
end

-------------------------------------------------------------------------------
-- Shown state
-------------------------------------------------------------------------------

-- The party frames' on/off switch, apart from the Gunsight HUD: it works with the HUD on, off or never built.
-- FS.PartyFrames exists from file load, before the container does (a login in combat defers Init to the first
-- PLAYER_REGEN_ENABLED), so a caller can register a listener or ask at any time. The wanted state lives in FS.Config,
-- so a call that finds no container only records it and Init applies it when it builds one.
local PartyFrames = {}
FS.PartyFrames = PartyFrames

-------------------------------------------------------------------------------
-- Bar heights and bar text (the party style settings hpH, mpH, hpFmt, hpTs, hpTa, hpTx, mpFmt, mpTs, mpTa, mpTx)
-------------------------------------------------------------------------------

-- These are functions on the PartyFrames table with their private state in a do block: the file is at the file-scope local
-- limit, and the update functions above reach them through FS.PartyFrames when they run.
--
-- Heights. The row is the built 52.4 plus what the rail pair grows or shrinks by (9 + 4 + 9 at the defaults), so the pair keeps
-- the room under the name row it has today, and a power height of 0 takes the bar and the gap under the health bar out. The
-- drawing (rails, box, dashes, glow) follows at once, in combat too (SeatBars); the secure row, the stack of rows and the
-- pet slot follow out of combat (SizeRow). A power height of 0 keeps a hidden 1 px stand-in for the power shell whose bottom
-- edge is the health rail's, because the dispel halo anchors its lower strips to the power rail.
--
-- Text. Health, power and the amount of health missing are secret on a party unit: they go only to SetFormattedText and the
-- engine reads (AbbreviateNumbers, UnitHealthPercent, UnitPowerPercent, UnitHealthMissing). Nothing is compared or computed on
-- one. The missing amount hides at full health by a Step curve over the health fraction driving the text's alpha, the same
-- engine side gate the low health layers use.
do
    local DEFAULT_BARS = RAIL_CORE_HEIGHT .. "x" .. RAIL_CORE_HEIGHT
    local DEFAULT_DASHES = MEMBER_WIDTH .. "x" .. BOX_HEIGHT
    local abbreviateBroken, missingBroken, gateBroken = false, false, false
    local percentBroken = { health = false, power = false }
    local defaultTextKey

    local MISSING_GATE
    do
        local ok, curve = pcall(function()
            assert(Enum.LuaCurveType.Step ~= nil)
            local gate = C_CurveUtil.CreateCurve()
            gate:SetType(Enum.LuaCurveType.Step)
            gate:AddPoint(0, 1)   -- any health below full: shown
            gate:AddPoint(1, 0)   -- full: hidden
            return gate
        end)
        if ok then MISSING_GATE = curve end
    end

    function PartyFrames.BarHeights()
        local S = FS.FrameStyle
        if not (S and S.Number) then return RAIL_CORE_HEIGHT, RAIL_CORE_HEIGHT end
        return math.max(2, math.min(60, S.Number("party", "hpH"))), math.max(0, math.min(40, S.Number("party", "mpH")))
    end

    -- A bar that wears a flat look (flat, LED, slant, chevron, stock) has a ring of its own, which hugs the iron plate's inner frame
    -- line at the 6.7 the laser rails keep from the box. Under Viking and Runestone such a pair sits IRON_RAIL_PX physical pixels in
    -- (the pixel the line leaves free is the 4th, so 4 clear), and the row is that much taller above and below; the laser rails
    -- keep the room they have, and so does every other theme. Returns the extra on each side, in the row's units.
    local IRON_RAIL_PX = 9
    local function FlatLook(look)
        return look ~= nil and look ~= "laser" and look ~= "cut"
    end

    function PartyFrames.IronRailExtra(row)
        local mats, S = FS.ThemeMaterials, FS.FrameStyle
        if not (S and mats and mats.IsIron and mats.IsIron() and mats.IronPad) then return 0 end
        local _, mp = PartyFrames.BarHeights()
        if not (FlatLook(S.Get("party", "hpStyle")) or (mp > 0 and FlatLook(S.Get("party", "mpStyle")))) then return 0 end
        local margin = NAME_ROW_HEIGHT + RAIL_PAIR_TOP - BOX_TOP   -- the room the rails have inside the box
        return mats.IronPad(row and row.visual, margin, IRON_RAIL_PX) - margin
    end

    -- The row height for the bar heights now set. Exactly ROW_HEIGHT at the defaults.
    function PartyFrames.RowHeight(row)
        local hp, mp = PartyFrames.BarHeights()
        local pair = hp + (mp > 0 and (RAIL_PAIR_GAP + mp) or 0)
        return ROW_HEIGHT + (pair - RAIL_PAIR_HEIGHT) + 2 * PartyFrames.IronRailExtra(row)
    end

    -- The box's dashes (the dead, ghost and offline edge) for the width the row has and the box height now: one run per size,
    -- the old runs stay hidden.
    function PartyFrames.SeatDashes(row)
        local box = row.box
        if not (box and box.dashHost) then return end
        local w, h = row.widthNow or MEMBER_WIDTH, PartyFrames.RowHeight(row) - BOX_TOP
        local key = w .. "x" .. h
        if (box.dashKey or DEFAULT_DASHES) == key then return end
        box.dashSets = box.dashSets or { [DEFAULT_DASHES] = box.dashes }
        for _, set in pairs(box.dashSets) do for _, d in ipairs(set) do d:Hide() end end
        local set = box.dashSets[key]
        if not set then
            set = BuildDashEdge(box.dashHost, w, h, BOX_CHAMFER, BOX_DASH_SIZE, BOX_DASH_GAP)
            box.dashSets[key] = set
        end
        for _, d in ipairs(set) do d:Show() end
        box.dashes, box.dashKey, box.dashW, box.dashH = set, key, w, h
        box.edgeR = nil   -- the dashes' tint is painted again
        ApplyBoxEdge(row)
    end

    -- The pet slot's empty placeholder is dashed for the box height of the row it sits beside.
    function PartyFrames.SeatPetDashes(pet, boxHeight)
        local dashes = pet and pet.placeholderDashes
        if not dashes or (pet.placeholderH or BOX_HEIGHT) == boxHeight then return end
        pet.placeholderSets = pet.placeholderSets or { [BOX_HEIGHT] = dashes }
        for _, set in pairs(pet.placeholderSets) do for _, d in ipairs(set) do d:Hide() end end
        local set = pet.placeholderSets[boxHeight]
        if not set then
            set = BuildDashEdge(pet.placeholder, PET_WIDTH, boxHeight, pet.ironEdge and FS.ThemeMaterials.PLATE_CHAMFER or PET_CHAMFER, PET_DASH_SIZE, PET_DASH_GAP)
            TintDashes(set, COLOR_STEEL[1], COLOR_STEEL[2], COLOR_STEEL[3], 1)
            pet.placeholderSets[boxHeight] = set
        end
        for _, d in ipairs(set) do d:Show() end
        pet.placeholderDashes, pet.placeholderH = set, boxHeight
    end

    -- The plain drawing a bar height change moves: the rails, the box and its edge layers, the dashes, the heal glow. Nothing
    -- here is secure, so it runs in combat.
    function PartyFrames.SeatBars(row)
        local hp, mp = PartyFrames.BarHeights()
        local extra = PartyFrames.IronRailExtra(row)
        local key = hp .. "x" .. mp .. (extra > 0 and ("+" .. extra) or "")
        if (row.barsKey or DEFAULT_BARS) == key then return end
        row.barsKey = key
        local size = FS.FrameHelpers.SetLaserRailSize
        local health, power = row.health, row.power
        local height = PartyFrames.RowHeight(row)
        row.visual:SetHeight(height)
        for _, frame in ipairs(row.boxSeats or {}) do frame:SetHeight(height - BOX_TOP) end
        if row.nameRow then   -- the pair starts `extra` lower (the build seated it at the laser rails' RAIL_PAIR_TOP)
            health.shell:ClearAllPoints()
            health.shell:SetPoint("TOPLEFT", row.nameRow, "BOTTOMLEFT", 0, -(RAIL_PAIR_TOP + extra))
            health.shell:SetPoint("TOPRIGHT", row.nameRow, "BOTTOMRIGHT", 0, -(RAIL_PAIR_TOP + extra))
        end
        local sparkOf = FS.FrameHelpers.RailSparkSize
        local hpSpark = sparkOf(RAIL_SPARK_SIZE, RAIL_CORE_HEIGHT, hp)
        size(health, hp, RAIL_BLOOM_SIZE, hpSpark, hpSpark)
        local heal = health.healOverlay
        if heal and heal.glow then heal.glow:SetHeight(hp) end
        power.shell:ClearAllPoints()
        if mp > 0 then
            local mpSpark = sparkOf(RAIL_SPARK_SIZE, RAIL_CORE_HEIGHT, mp)
            size(power, mp, RAIL_BLOOM_SIZE, mpSpark, mpSpark)
            power.shell:SetPoint("TOPLEFT", health.shell, "BOTTOMLEFT", 0, -RAIL_PAIR_GAP)
            power.shell:SetPoint("TOPRIGHT", health.shell, "BOTTOMRIGHT", 0, -RAIL_PAIR_GAP)
            row.powerOff = false
        else
            size(power, 1, RAIL_BLOOM_SIZE, RAIL_SPARK_SIZE, RAIL_SPARK_SIZE)
            power.shell:SetPoint("TOPLEFT", health.shell, "BOTTOMLEFT", 0, 1)
            power.shell:SetPoint("TOPRIGHT", health.shell, "BOTTOMRIGHT", 0, 1)
            row.powerOff = true
            power.shell:Hide()
            if power.text then power.text:Hide() end
        end
        PartyFrames.SeatDashes(row)
    end

    -- One rail's text: its face and size, then left, centre or right with a nudge in x. The default (centre, 0) is the one anchor
    -- the rail was built with.
    local function SeatOne(text, bar, size, align, offset)
        ApplyFontGeneric(text, FONT_MONO, size, nil, "OUTLINE")
        text:ClearAllPoints()
        if align == "left" then
            text:SetPoint("LEFT", bar, "LEFT", 4 + offset, 0)
        elseif align == "right" then
            text:SetPoint("RIGHT", bar, "RIGHT", -4 + offset, 0)
        else
            text:SetPoint("CENTER", bar, "CENTER", offset, 0)
        end
    end

    function PartyFrames.SeatText(row)
        local S = FS.FrameStyle
        if not (S and S.Number) then return end
        local function Key(prefix)
            return table.concat({ S.Number("party", prefix .. "Ts"), tostring(S.Get("party", prefix .. "Ta")),
                S.Number("party", prefix .. "Tx") }, "|")
        end
        local key = Key("hp") .. "|" .. Key("mp")
        if not defaultTextKey then
            defaultTextKey = table.concat({ S.Default("party", "hpTs"), S.Default("party", "hpTa"), S.Default("party", "hpTx"),
                S.Default("party", "mpTs"), S.Default("party", "mpTa"), S.Default("party", "mpTx") }, "|")
        end
        if (row.textKey or defaultTextKey) == key then return end
        row.textKey = key
        local function Seat(bar, prefix)
            if not bar.text then return end
            local offset = S.Number("party", prefix .. "Tx")
            SeatOne(bar.text, bar, S.Number("party", prefix .. "Ts"), S.Get("party", prefix .. "Ta"), offset)
        end
        Seat(row.health, "hp")
        Seat(row.power, "mp")
    end

    -- The engine abbreviates a number (a secret one too) into a string for SetFormattedText. A client without it, or one that
    -- refuses it (once: it latches and logs), gets the raw numbers.
    local function Abbreviate(value)
        if abbreviateBroken or type(AbbreviateNumbers) ~= "function" then return nil end
        local ok, short = pcall(AbbreviateNumbers, value)
        if ok and short then return short end
        if not ok then
            abbreviateBroken = true
            FS.LogDegradeOnce("partyframes_abbreviate",
                "|cffff4488Forever STUwave|r: AbbreviateNumbers refused a party bar value, writing the raw numbers")
        end
        return nil
    end

    -- "cur / max", with the percent after two spaces when it is given.
    local function WriteNumber(text, cur, max, percent)
        local a, b = Abbreviate(cur), Abbreviate(max)
        if a and b then
            local ok
            if percent then
                ok = pcall(text.SetFormattedText, text, "%s / %s  %.0f%%", a, b, percent)
            else
                ok = pcall(text.SetFormattedText, text, "%s / %s", a, b)
            end
            if ok then return true end
        end
        if percent then return (pcall(text.SetFormattedText, text, "%d / %d  %.0f%%", cur, max, percent)) end
        return (pcall(text.SetFormattedText, text, "%d / %d", cur, max))
    end

    -- The engine's percent of a unit's health or power (a secret number, or plain), or nil when this client cannot give it.
    local function ReadPercent(unit, kind)
        if percentBroken[kind] then return nil end
        local ok, percent
        if kind == "health" then
            if not (HEALTH_PERCENT_CURVE and type(UnitHealthPercent) == "function") then return nil end
            ok, percent = pcall(UnitHealthPercent, unit, false, HEALTH_PERCENT_CURVE)
        else
            local S = FS.FrameStyle
            local curve = S and S.PercentCurve and S.PercentCurve()
            if not (curve and type(UnitPowerPercent) == "function") then return nil end
            ok, percent = pcall(UnitPowerPercent, unit, nil, false, curve)
        end
        if ok and percent then return percent end
        if not ok then
            percentBroken[kind] = true
            ReportOnce("party " .. kind .. " percent", percent)
        end
        return nil
    end

    -- The health text format: the party Style tab's own Text once it was set, else the healer's pick on the Roles page, else the
    -- default. Role.Value is nil for a player who is not a healer.
    function PartyFrames.HealthFormat()
        local S = FS.FrameStyle
        if not S then return "percent" end
        if not S.IsStored("party", "hpFmt") then
            local Role = FS.Role
            local pick = Role and Role.Value and Role.Value("heal.hp")
            if pick == "none" or pick == "percent" or pick == "missing" then return pick end
        end
        return S.Get("party", "hpFmt")
    end

    -- "-880": how much health a member is down, from the engine (UnitHealthMissing is secret and goes straight to
    -- SetFormattedText). At full health a secret amount is hidden by the gate curve on the text's alpha. Returns false when this
    -- client cannot do it (no API, no gate for a secret amount, a refusal), and the percent shows instead.
    local function WriteMissing(text, unit)
        if missingBroken or type(UnitHealthMissing) ~= "function" then return false end
        local ok, amount = pcall(UnitHealthMissing, unit)
        if not ok then
            missingBroken = true
            ReportOnce("party missing health", amount)
            return false
        end
        if not amount then return false end
        if IsSecret(amount) then
            if not MISSING_GATE or gateBroken or type(UnitHealthPercent) ~= "function" then return false end
            local okGate, alpha = pcall(UnitHealthPercent, unit, false, MISSING_GATE)
            if not (okGate and type(alpha) == "number" and pcall(text.SetAlpha, text, alpha)) then
                gateBroken = true
                ReportOnce("party missing gate", "the gate curve was refused")
                return false
            end
        else
            text:SetAlpha(1)
            if amount <= 0 then
                text:SetText("")
                text:Hide()
                return true
            end
        end
        text:Show()
        local short = Abbreviate(amount)
        if short then
            if pcall(text.SetFormattedText, text, "-%s", short) then return true end
        elseif pcall(text.SetFormattedText, text, "-%d", amount) then
            return true
        end
        text:SetAlpha(1)
        return false
    end

    -- Writes the live health text of a row: none, percent, number, both (number and percent) or missing.
    function PartyFrames.WriteHealthText(frame, cur, max)
        local text, unit = frame.health.text, frame.unit
        local fmt = PartyFrames.HealthFormat()
        if fmt == "none" then
            text:SetAlpha(1)
            text:Hide()
            return
        end
        if fmt == "missing" and WriteMissing(text, unit) then return end
        text:SetAlpha(1)
        if fmt == "number" or fmt == "both" then
            local percent = fmt == "both" and ReadPercent(unit, "health") or nil
            text:Show()
            if WriteNumber(text, cur, max, percent) then return end
        end
        UpdateHealthPercentText(text, unit, cur, max)
    end

    -- The power text: none, percent, number or both. Nothing shows for a row that is down or a bar that is off.
    function PartyFrames.WritePowerText(frame, cur, max)
        local text = frame.power.text
        if not text then return end
        local S = FS.FrameStyle
        local fmt = S and S.Get("party", "mpFmt") or "none"
        if frame.rowDown or not (fmt == "percent" or fmt == "number" or fmt == "both") then
            text:Hide()
            return
        end
        text:Show()
        local unit = frame.unit
        if fmt == "percent" then
            local percent = ReadPercent(unit, "power")
            if percent and pcall(text.SetFormattedText, text, "%.0f%%", percent) then return end
            WriteNumber(text, cur, max)   -- no percent read here: the number shows
            return
        end
        WriteNumber(text, cur, max, fmt == "both" and ReadPercent(unit, "power") or nil)
    end

    -- The preview row has no unit: the same texts from sample numbers (health 3120 of 4000, 880 missing; power 1100 of 2000).
    function PartyFrames.WriteSampleText(row)
        local S = FS.FrameStyle
        local function Put(text, fmt, cur, max, missing)
            if not text then return end
            if fmt == "none" or not fmt then
                text:Hide()
                return
            end
            text:SetAlpha(1)
            text:Show()
            local percent = math.floor(cur / max * 100 + 0.5)
            if fmt == "missing" then
                local short = Abbreviate(missing)
                text:SetFormattedText(short and "-%s" or "-%d", short or missing)
            elseif fmt == "number" then
                WriteNumber(text, cur, max)
            elseif fmt == "both" then
                WriteNumber(text, cur, max, percent)
            else
                text:SetFormattedText("%.0f%%", percent)
            end
        end
        Put(row.health.text, PartyFrames.HealthFormat(), 3120, 4000, 880)
        Put(row.power.text, S and S.Get("party", "mpFmt"), 1100, 2000)
    end
end

-- The in combat layer's per update step: builds the containers when they are due (out of combat only, a no-op in a
-- fight) and tells them whether the member is down. Runs in combat too: it reads no aura.
function PartyFrames.EngineStep(frame)
    local engine = FS.FrameExtras and FS.FrameExtras.Engine
    local eng = frame.engine
    if not (engine and eng) then return end
    if not eng.settled and UnitExists(frame.unit) then engine.Ensure(eng) end
    local offline, deadOrGhost = RowDownState(frame.unit)
    engine.SetDown(eng, (offline or deadOrGhost) and true or false)
end

-- The engine layer took over (a fight began) or gave back (it ended). Plain frames only, so it runs in combat: the held
-- halo and cleansable tiles come out while the engine draws them; the missing buff tiles stay, seated after the engine's
-- tray so the two never overlap; at the end of the fight the tray is seated as always and the rescan repaints.
function PartyFrames.EngineMode(row)
    local fx = FS.FrameExtras
    local engine = fx and fx.Engine
    if not (engine and row.engine) then return end
    SetRowDispel(row, row.dispelRaw)
    if row.markers then fx.PaintMarkers(row.markers, "party", row.markers.list, row.markers.shown) end
    if engine.Covers(row.engine, "tray") then
        local side = FS.FrameStyle and FS.FrameStyle.Get("party", "alertSide")
        local container = row.engine.parts.tray.container
        local prev
        for _, icon in ipairs(row.alertIcons) do
            if icon.auraIndex ~= nil then
                icon:Hide()   -- a held cleansable tile: the engine draws those now
            elseif icon:IsShown() then
                icon:ClearAllPoints()
                if not prev then
                    pcall(function()   -- refused: the tile stays unseated until the fight ends, no worse than a hold
                        if side == "right" then
                            icon:SetPoint("TOPLEFT", container, "TOPRIGHT", ALERT_GAP, 0)
                        else
                            icon:SetPoint("TOPRIGHT", container, "TOPLEFT", -ALERT_GAP, 0)
                        end
                    end)
                elseif side == "right" then
                    icon:SetPoint("LEFT", prev, "RIGHT", ALERT_GAP, 0)
                else
                    icon:SetPoint("RIGHT", prev, "LEFT", -ALERT_GAP, 0)
                end
                prev = icon
            end
        end
    else
        PartyFrames.SeatTray(row)
    end
end

-- What the party style settings (FrameStyle frame "party") change on one built row. The non-secure parts (opacity, fill,
-- bar looks and heights, bar text, markers, aggro) follow at once, in combat too; the secure size and the tray seat are
-- separate (SizeRow, SeatTray).
-- The Data section of the Style tab: Show name, Name size and offset, Class icon and its offset, Level, its size and offset, Role tag
-- and LOW tag. Plain frames and fonts only, so it runs in combat. A change of any of them re-reads the name and the level (the
-- caller refits them: ApplyStyle for a live row, the preview's Restyle for the sample).
function PartyFrames.SeatHeader(row)
    local S = FS.FrameStyle
    if not (S and row.name and row.nameRow) then return end
    local H = HEADER
    local nameOn, iconOn, levelOn = S.Get("party", "name") ~= false, S.Get("party", "classIcon") ~= false, S.Get("party", "level") ~= false
    local nameSize, nameX, iconX = S.Number("party", "nameSize"), S.Number("party", "nameX"), S.Number("party", "iconX")
    local levelSize, levelX = S.Number("party", "levelSize"), S.Number("party", "levelX")
    local sig = table.concat({ tostring(nameOn), tostring(iconOn), tostring(levelOn), nameSize, nameX, iconX, levelSize, levelX }, "|")
    row.classPlate:SetShown(iconOn)
    row.name:SetShown(nameOn)
    row.lowTag:SetShown(S.Get("party", "lowTag") ~= false)
    if row.hdrSig == sig then return end
    row.hdrSig = sig
    row.classPlate:ClearAllPoints()
    row.classPlate:SetPoint("TOPLEFT", row.nameRow, "TOPLEFT", iconX, 0)
    row.nameBase, row.nameLeft = nameSize, NAME_LEFT + nameX
    row.name:SetPoint("LEFT", row.nameRow, "LEFT", row.nameLeft, 0)
    ApplyMono(row.levelText, levelSize, { COLOR_MUTED[1], COLOR_MUTED[2], COLOR_MUTED[3], 0.9 })
    row.levelText:SetPoint("RIGHT", row.nameRow, "RIGHT", H.RIGHT_EDGE + levelX, 0)
    row.levelKey = nil          -- UpdateRowLevel reads again
    row.nameFitText = nil
    FitRowName(row, true)
end

-- The Extras section: Portrait (in the class icon's spot), PvP flag, Group leader crown. Built on first use, plain regions only.
function PartyFrames.UpdateExtras(row)
    local S = FS.FrameStyle
    if not (S and row.nameRow and row.classPlate) then return end
    local x = row.xtra
    if not x then
        x = {}
        row.xtra = x
        x.portrait = row.classPlate:CreateTexture(nil, "ARTWORK", nil, 1)
        x.portrait:SetAllPoints(row.classIcon)
        x.portrait:Hide()
        x.pvp = row.nameRow:CreateFontString(nil, "OVERLAY")
        ApplyMono(x.pvp, 8, COLOR_RED)
        x.pvp:SetText("PVP")
        x.pvp:SetPoint("RIGHT", row.lowTag, "LEFT", -3, 0)
        x.pvp:Hide()
        x.leader = row.nameRow:CreateTexture(nil, "OVERLAY", nil, 3)
        x.leader:SetTexture("Interface\\GroupFrame\\UI-Group-LeaderIcon")
        x.leader:SetSize(12, 12)
        x.leader:SetPoint("RIGHT", x.pvp, "LEFT", -3, 0)
        x.leader:Hide()
    end
    local portrait, pvp, leader = S.Get("party", "portrait") == true, S.Get("party", "pvp") == true, S.Get("party", "leader") == true
    local unit = row.unit
    if portrait then
        row.classIcon:Hide()
        if unit then
            if type(SetPortraitTexture) == "function" then pcall(SetPortraitTexture, x.portrait, unit) end
        else
            x.portrait:SetTexture("Interface\\CharacterFrame\\TemporaryPortrait")
        end
    end
    x.portrait:SetShown(portrait)
    if unit then
        local flagged = pvp and type(UnitIsPVP) == "function" and UnitIsPVP(unit)
        x.pvp:SetShown(not IsSecret(flagged) and flagged == true)
        local lead = leader and type(UnitIsGroupLeader) == "function" and UnitIsGroupLeader(unit)
        x.leader:SetShown(not IsSecret(lead) and lead == true)
    else
        x.pvp:SetShown(pvp)
        x.leader:SetShown(leader)
    end
end

-- The Pet slot switch: the secure slot is hidden and unwatched out of combat; in a fight its alpha goes at once and the rest
-- waits for PLAYER_REGEN_ENABLED (sizeOwed).
function PartyFrames.SeatPet(row)
    local S, pet = FS.FrameStyle, row.petFrame
    if not (S and pet) then return end
    local on = S.Get("party", "pet") ~= false
    pet:SetAlpha(on and 1 or 0)
    if (pet.fsPetOn ~= false) == on then return end
    if InCombatLockdown() then PartyFrames.sizeOwed = true; return end
    pet.fsPetOn = on
    if on then
        if RegisterUnitWatch then RegisterUnitWatch(pet) end
    else
        if UnregisterUnitWatch then UnregisterUnitWatch(pet) end
        pet:Hide()
    end
end

function PartyFrames.StyleRow(row)
    local S = FS.FrameStyle
    if not S then return end
    PartyFrames.SeatHeader(row)
    PartyFrames.SeatPet(row)
    PartyFrames.SeatBars(row)
    PartyFrames.SeatText(row)
    row:SetAlpha(S.Number("party", "alpha") / 100)
    if row.boxFill then
        local default = S.Default("party", "bgAlpha")
        row.boxFill.Set(row.boxFill.base * S.Number("party", "bgAlpha") / (default > 0 and default or 1))
    end
    S.ApplyLook("party", row.health, "hpStyle")
    S.ApplyLook("party", row.power, "mpStyle")
    local fx = FS.FrameExtras
    if fx then
        if row.markers then
            if fx.Rehold then fx.Rehold(row.markers, "party") end
            fx.PaintMarkers(row.markers, "party", row.markers.list, row.markers.shown)
        end
        if row.groupAggro then
            fx.SeatGroupAggro(row.groupAggro, "party", "TOPRIGHT", "TOPRIGHT", -4, -2)
            if not S.Get("party", "threat") then row.groupAggro.ring:Hide(); row.groupAggro.pct:Hide() end
        end
    end
end

-- The alert tray's icon size, side and how many show. Plain frames, so it runs in combat too.
function PartyFrames.SeatTray(row)
    local S = FS.FrameStyle
    local content, rowY = row.trayContent, row.trayY
    if not (S and content and rowY) then return end
    local size, side = S.Number("party", "alertSize"), S.Get("party", "alertSide")
    local height = row.heightNow or ROW_HEIGHT
    local iconY = rowY - ((height - size) / 2)
    local petFrame = row.petFrame
    local origin = row.trayOrigin   -- where the engine's tray starts: exactly where the first icon sits
    if origin then origin:SetSize(size, size); origin:ClearAllPoints() end
    for slot, icon in ipairs(row.alertIcons) do
        icon:SetSize(size, size)
        icon:ClearAllPoints()
        if side == "right" and (petFrame or row.preview) then
            if slot == 1 then
                icon:SetPoint("TOPLEFT", petFrame or row, "TOPRIGHT", PANEL_PAD + ALERT_TRAY_INSET, -((height - size) / 2))
                if origin then origin:SetPoint("TOPLEFT", petFrame or row, "TOPRIGHT", PANEL_PAD + ALERT_TRAY_INSET, -((height - size) / 2)) end
            else
                icon:SetPoint("LEFT", row.alertIcons[slot - 1], "RIGHT", ALERT_GAP, 0)
            end
        elseif slot == 1 then
            icon:SetPoint("TOPRIGHT", content, "TOPLEFT", -ALERT_TRAY_INSET, iconY)
            if origin then origin:SetPoint("TOPRIGHT", content, "TOPLEFT", -ALERT_TRAY_INSET, iconY) end
        else
            icon:SetPoint("RIGHT", row.alertIcons[slot - 1], "LEFT", -ALERT_GAP, 0)
        end
        if S.Get("party", "alerts") ~= true or slot > S.Number("party", "alertMax") then icon:Hide() end
    end
    -- The engine tray follows the origin; in a fight the missing buff tiles sit after it.
    local engine = FS.FrameExtras and FS.FrameExtras.Engine
    if engine and row.engine and row.engine.parts.tray then
        if engine.Covers(row.engine, "tray") then PartyFrames.EngineMode(row) end
    end
end

-- The row's size (a secure size: out of combat, else owed to the regen pass) and what follows it: the stack of rows (the row
-- and its pet slot sit one row height plus the gap lower for each row above), the pet slot's height and dashes, the box's
-- dashes and the name's room. Nothing is touched while width and height are the defaults.
function PartyFrames.SizeRow(row)
    local S = FS.FrameStyle
    if not S then return true end
    local custom = S.IsStored("party", "w")
    local want = custom and S.Number("party", "w") or MEMBER_WIDTH
    local wantHeight = PartyFrames.RowHeight(row)
    local widthChanged, heightChanged = (row.widthNow or MEMBER_WIDTH) ~= want, (row.heightNow or ROW_HEIGHT) ~= wantHeight
    if not (widthChanged or heightChanged) then return true end
    if not row.preview and InCombatLockdown() then return false end
    row.widthNow, row.heightNow = want, wantHeight
    if widthChanged then
        row:SetWidth(want)
        row.rowWidth = want - 2 * (row.padX or PAD_X)
    end
    if heightChanged then
        row:SetHeight(wantHeight)
        local host, index = row.stackHost, row.stackIndex
        if host and index then
            local rowY = -PANEL_PAD - ((index - 1) * (wantHeight + ROW_GAP))
            row:ClearAllPoints()
            row:SetPoint("TOPLEFT", host, "TOPLEFT", PANEL_PAD, rowY)
            row.trayY, row.petHome = rowY, { host, rowY }
        end
        local pet = row.petFrame
        if pet then
            pet:SetHeight(wantHeight)
            PartyFrames.SeatPetDashes(pet, wantHeight - BOX_TOP)
        end
    end
    local pet, home = row.petFrame, row.petHome
    if pet and home then
        pet:ClearAllPoints()
        if custom then
            pet:SetPoint("TOPLEFT", row, "TOPRIGHT", ROW_GAP_X, 0)
        else
            pet:SetPoint("TOPRIGHT", home[1], "TOPRIGHT", -PANEL_PAD, home[2])
        end
    end
    PartyFrames.SeatDashes(row)
    if widthChanged and row.nameText and FitRowName then
        row.nameConfirmed = false
        FitRowName(row, true)
    end
    return true
end

-- Every row follows the settings: the party's own opacity, fill, looks, bar heights and text, markers, aggro, tray and size.
function PartyFrames.ApplyStyle()
    for _, row in ipairs(PartyFrames.rows or {}) do
        PartyFrames.StyleRow(row)
        if not PartyFrames.SizeRow(row) then PartyFrames.sizeOwed = true end
        PartyFrames.SeatTray(row)   -- after SizeRow: it centres on the row height the row has now
        if row.unit then UpdateRangeFor(row) end   -- the Cells group's out of range opacity
        if row.dispelRaw ~= nil or row.wash then SetRowDispel(row, row.dispelRaw) end   -- Dispel look
        if row.engine and next(row.engine.parts) and FS.FrameExtras and FS.FrameExtras.Engine then
            FS.FrameExtras.Engine.Restyle(row.engine)   -- built ones only; the rest are made on first use
        end
        if row.unit and UnitExists(row.unit) then
            -- the bars and their text read again: a format, a bar height of 0 or the healer's pick may have changed
            TryStep(row, "health", UpdateRowHealth)
            TryStep(row, "power", UpdateRowPower)
            TryStep(row, "classColor", UpdateRowClassColor)   -- the Data and Extras sections: icon, name, level, role, portrait, flags
            TryStep(row, "name", UpdateRowName)
            TryStep(row, "level", UpdateRowLevel)
            TryStep(row, "role", UpdateRowRole)
            TryStep(row, "extras", PartyFrames.UpdateExtras)
            -- tray and markers read auras: only while the client allows it, else the old ones hold until the fight ends
            if FS.AurasReadable() then TryStep(row, "auras", UpdateAuras) end
        end
    end
end

-- The names the sample rows wear, one each (80s and 90s film and game characters). The first is the Style tab's single sample.
PartyFrames.SAMPLE_NAMES = { "RIPLEY", "MARTY", "INDY", "SAMUS", "SNAKE" }

-- A plain party row for the config window's Style tab, built by BuildPartyRow and filled with a sample member (no unit,
-- no secret value). `index` picks the member's name from SAMPLE_NAMES (the first without it). Returns { frame, Restyle };
-- the settings are read again on every Restyle.
PartyFrames.BuildPetSlot = BuildPetSlot   -- the pet slot's own builder, for the harness that draws it

function PartyFrames.NewStylePreview(parent, index)
    local row = BuildPartyRow(nil, nil, parent, true)
    local Style = FS.FrameStyle
    row.trayContent, row.trayY = row, 0
    row.petFrame = nil
    local sample = {}
    local sampleName = PartyFrames.SAMPLE_NAMES[index or 1] or PartyFrames.SAMPLE_NAMES[1]
    local function Restyle()
        PartyFrames.StyleRow(row)
        PartyFrames.SizeRow(row)
        row.name:SetText(sampleName)
        row.name:SetTextColor(COLOR_HEALTH[1], COLOR_HEALTH[2], COLOR_HEALTH[3], HEADER.NAME_ALPHA)
        if HAS.CLASS_ICON_TCOORDS and CLASS_ICON_TCOORDS.PRIEST then
            row.classIcon:SetTexCoord(unpack(CLASS_ICON_TCOORDS.PRIEST))
            row.classIcon:Show()
        end
        PartyFrames.UpdateExtras(row)
        for _, bar in ipairs({ row.health, row.power }) do
            bar:SetMinMaxValues(0, 100)
            bar:SetValue(bar == row.health and 78 or 55)
        end
        row.power.shell:SetShown(not row.powerOff)
        PartyFrames.WriteSampleText(row)
        local role = ROLE_STYLE.HEALER
        row.levelText:SetText("LV 58")
        row.levelText:SetShown(Style and Style.Get("party", "level") ~= false)
        row.levelWidth = row.levelText:IsShown() and (PlainTextWidth(row.levelText) or HEADER.LEVEL_RESERVE) or 0
        FitRowName(row, true)
        if role and row.roleTag and Style and Style.Get("party", "role") == false then row.roleTag:Hide()
        elseif role and row.roleTag then
            row.roleLetter:SetText(role[1])
            row.roleLetter:SetTextColor(role[2][1], role[2][2], role[2][3], 1)
            if FS.GroupCells then FS.GroupCells.PartyRole(row, "HEALER", role[2]) end
            row.roleTag:Show()
        end
        local fx = FS.FrameExtras
        if fx and Style then
            if row.markers then
                local n = fx.PreviewList(sample, "party", 1)
                fx.PaintMarkers(row.markers, "party", sample, n)
            end
            fx.PreviewGroupAggro(row.groupAggro, "party", "pink", "100%")
            -- the tray: a cleansable debuff and a missing buff, through the switches that are on
            PartyFrames.SeatTray(row)
            local shown = 0
            local function Tile(icon, texture, tint, ring, ringAlpha)
                shown = shown + 1
                if Style.Get("party", "alerts") ~= true or shown > Style.Number("party", "alertMax") then icon:Hide(); return end
                icon.tex:SetTexture(texture)
                if tint then icon.tex:SetVertexColor(tint[1], tint[2], tint[3], tint[4] or 1) else icon.tex:SetVertexColor(1, 1, 1, 1) end
                local skin = icon.fsSkin
                if skin and skin.border and skin.border.ring and skin.glow then
                    skin.border.ring:SetVertexColor(ring[1], ring[2], ring[3], ringAlpha)
                    skin.glow:SetVertexColor(ring[1], ring[2], ring[3], FS.Theme.GlowScaled(ringAlpha * 0.4))
                end
                icon:Show()
            end
            for _, icon in ipairs(row.alertIcons) do icon:Hide() end
            local slot = 1
            if Style.Get("party", "alertCleanse") == true then
                Tile(row.alertIcons[slot], "Interface\\Icons\\Spell_Holy_DispelMagic", nil, GetDispelColor("Magic") or COLOR_RED, ALERT_RING_ALPHA)
                slot = slot + 1
            end
            if Style.Get("party", "alertBuffs") == true then
                Tile(row.alertIcons[slot], "Interface\\Icons\\Spell_Holy_WordFortitude", MAINT_MISSING_COLOR, COLOR_RED, ALERT_RING_ALPHA_MISSING)
            end
        end
    end
    row:Show()
    return { frame = row, Restyle = Restyle }
end

-- The party stack as the container draws it, for the config window's hover while the group is not there: ROW_COUNT sample
-- rows (each with a name of its own) hung from the top left of a frame the size of the container, PANEL_PAD in and one row
-- height plus ROW_GAP apart, exactly where Init and SizeRow seat the real rows. All in design px: draw it at FS.Layout.Scale()
-- (the scale of the container's content) with its top left on the container's. The frame grows past the container's box when
-- rows with custom sizes overflow it, as the real ones do. Returns { frame, Restyle, rows }; Restyle reads the settings again.
function PartyFrames.NewSampleStack(parent)
    local stack = CreateFrame("Frame", nil, parent)
    local rows = {}
    for i = 1, ROW_COUNT do rows[i] = PartyFrames.NewStylePreview(stack, i) end
    local function Restyle()
        local width, height = 0, 0
        for i, pv in ipairs(rows) do
            pv.Restyle()
            local row = pv.frame
            local h = row:GetHeight()
            row:ClearAllPoints()
            row:SetPoint("TOPLEFT", stack, "TOPLEFT", PANEL_PAD, -PANEL_PAD - ((i - 1) * (h + ROW_GAP)))
            width = math.max(width, row:GetWidth())
            height = PANEL_PAD + i * h + (i - 1) * ROW_GAP + PANEL_PAD
        end
        stack:SetSize(math.max(CONTAINER_WIDTH, width + 2 * PANEL_PAD), math.max(CONTAINER_HEIGHT, height))
    end
    return { frame = stack, Restyle = Restyle, rows = rows }
end


-- The private state and helpers share one table: this file is close to Lua's limit of 200 file-scope locals.
local SHOWN = {
    -- The saved key keeps the name it had when the Gunsight HUD owned this switch, so every profile keeps its value.
    KEY = "gunsight.pieces.party",
    owed = false,           -- the container's real Show or Hide waits for PLAYER_REGEN_ENABLED
    suppressed = false,     -- the raid grid shows in their place (SetSuppressed)
    listeners = {},
    listenerFailed = false,
}
PartyFrames.CONFIG_KEY = SHOWN.KEY
FS.Config.RegisterDefault(SHOWN.KEY, true)

-- The wanted state, which is the saved value: right the moment SetShown, a profile switch or a reset changes it,
-- whatever the container (nil, or owing a Show that combat blocks) looks like.
function PartyFrames.IsShown()
    -- Module power: with the Party frames switch off nothing is drawn, whatever the saved value says.
    local MS = FS.ModuleSwitch
    if MS and not MS.On("m.party") then return false end
    return FS.Config.Get(SHOWN.KEY) == true
end

-- Puts the container in the wanted state. It parents secure unit buttons, so in combat only the alpha moves (Show
-- and Hide are blocked under lockdown, and raise ADDON_ACTION_BLOCKED even inside a pcall) and the real call is owed
-- to PLAYER_REGEN_ENABLED. Out of combat: alpha 1 before Show, Hide and then alpha 0. Mouse is never toggled, so a
-- container hidden in combat is invisible but its rows still take clicks until the regen pass hides it.
function SHOWN.Apply()
    local container = FS.partyContainer
    if not container then return end
    local on = PartyFrames.IsShown() and not SHOWN.suppressed
    if InCombatLockdown() then
        container:SetAlpha(on and 1 or 0)
        SHOWN.owed = true
        return
    end
    SHOWN.owed = false
    if on then
        container:SetAlpha(1)
        container:Show()
    else
        container:Hide()
        container:SetAlpha(0)
    end
end

-- The real Show or Hide a change made in combat owed, called from the regen handler Init builds.
function SHOWN.FlushOwed()
    if SHOWN.owed then SHOWN.Apply() end
end

-- fn(on) runs after the wanted state changed (SetShown, a profile switch, a reset), with the container already
-- following it, though in combat its real Show or Hide may still be owed. Not called for the state at registration:
-- read IsShown() once.
function PartyFrames.OnShownChanged(fn)
    if type(fn) == "function" then SHOWN.listeners[#SHOWN.listeners + 1] = fn end
end

function SHOWN.Notify(on)
    for _, fn in ipairs(SHOWN.listeners) do
        local ok, err = pcall(fn, on)
        if not ok and not SHOWN.listenerFailed then
            SHOWN.listenerFailed = true
            FS.LogDegradeOnce("partyframes_shown_listener",
                "ForeverSTUwave: a party frames OnShownChanged listener failed: " .. tostring(err))
        end
    end
end

-- SetShown, a profile switch, a reset or a copy: whatever changes the saved value puts the container in step.
FS.Config.OnChange(SHOWN.KEY, function(new)
    SHOWN.Apply()
    SHOWN.Notify(new == true)
end)

-- Stores the wish and puts the container in it; false when FS.Config refuses the write (read-only settings). A
-- change reaches the container through the hook above. A call that changes nothing, or is refused, still brings
-- the container in line with the wanted state, since one nobody applied can disagree with a value already saved.
function PartyFrames.SetShown(on)
    on = on and true or false
    local changed = PartyFrames.IsShown() ~= on
    local ok = FS.Config.Set(SHOWN.KEY, on)
    if not (ok and changed) then SHOWN.Apply() end
    return ok
end

-- The raid grid (RaidFrames.lua) shows in the rows' place while the player is in a raid and its own switch is on. It
-- calls this out of combat when it shows or hides; the container then hides or returns to the wanted state, which this
-- never changes (IsShown, the listeners and the saved switch all ignore it). A call in combat takes Apply's alpha-only
-- path like any other change.
function PartyFrames.SetSuppressed(flag)
    flag = flag and true or false
    if SHOWN.suppressed == flag then return end
    SHOWN.suppressed = flag
    SHOWN.Apply()
end

-- What the raid grid (RaidFrames.lua, loaded next) reuses from this file, through one table: this file is at Lua's
-- limit of 200 file-scope locals, so nothing here may add one. Every function reads only its arguments and the unit
-- APIs; UpdateRowLowHealth drives any frame with `.unit`, `.lowHealthTargets` and `.lowHealthBase`.
PartyFrames.shared = {
    UpdateRowLowHealth = UpdateRowLowHealth,
    LOW_HP_FRACTION = LOW_HP_FRACTION,
    UpdateHealthPercentText = UpdateHealthPercentText,
    RowDownState = RowDownState,
    ReadHealthMax = ReadHealthMax,
    ScanDebuffs = ScanDebuffs,
    GetDispelColor = GetDispelColor,
    BuildDashEdge = BuildDashEdge,
    TintDashes = TintDashes,
    ApplyRangeAlpha = ApplyRangeAlpha,
    DisableMouseTree = DisableMouseTree,
    PlayerClass = PlayerClass,
    ROLE_STYLE = ROLE_STYLE,
    POWER_COLORS = POWER_COLORS,
    DISPELS = DISPELS,
    COLOR_CLEANSABLE_UNKNOWN = COLOR_CLEANSABLE_UNKNOWN,
    STATE_BAR_COLOR = STATE_BAR_COLOR,
    STATE_ROW_ALPHA = STATE_ROW_ALPHA,
    RANGE_ALPHA_IN_RANGE = RANGE_ALPHA_IN_RANGE,
    RANGE_TICK_INTERVAL = RANGE_TICK_INTERVAL,
    MOUSE_SWEEP_DEPTH = MOUSE_SWEEP_DEPTH,
    EvaluatePartyBuffs = EvaluatePartyBuffs,
    PARTY_BUFFS = PARTY_BUFFS,
    BuffEnabled = BuffEnabled,
    SavedBuffValue = SavedBuffValue,
    SPELL_EVENTS = { "SPELLS_CHANGED", "LEARNED_SPELL_IN_SKILL_LINE", "PLAYER_LEVEL_UP",
                     "CHARACTER_POINTS_CHANGED", "PLAYER_TALENT_UPDATE" },
}

local function Init()
    WatchBlizzardParty()

    -- The container is built when the files load or at ADDON_LOADED, before the character's profile is known, so the
    -- apply it makes there sees the defaults. The saved value reaches the container here at PLAYER_LOGIN (FS.Config has
    -- resolved the character's profile by then), and through the OnChange hook above if a profile switch changes it
    -- later. A login in combat builds the container only after that, and Init applies the wanted state once more.
    local login = CreateFrame("Frame")
    login:RegisterEvent("PLAYER_LOGIN")
    login:SetScript("OnEvent", SHOWN.Apply)

    local container = CreateFrame("Frame", "ForeverSTUwavePartyContainer", UIParent)
    FS.Layout.Apply(container, "party")

    -- WHOLE-PIXEL SEAT (live bug 2026-10-03, the right edge of a row box opened a one pixel gap
    -- between its ring and its glow). The container is 231 design px wide at x = -389 from
    -- UIParent's centre, so on a screen of even pixel width its left edge lands on a half pixel
    -- (5120x1440 with UIParent 1200 tall: 2055.5, and every row edge with it, since each design
    -- size is a whole pixel at 1440 high). The ring and the glow slice then round that half pixel
    -- in different directions. So the left and top edges are snapped to whole PHYSICAL pixels
    -- (the offsets only; the size and the CENTER anchor stay Layout's): one pixel is
    -- PixelUtil's factor (768 / physical height) over UIParent's effective scale. A screen
    -- height that is not 1440 leaves the row widths fractional (a design px is then a fraction
    -- of a pixel); that is not a tie, so the ring and the glow still round together. No
    -- GetPhysicalScreenSize, or a UIParent with no centre yet (load), keeps Layout's own seat; the
    -- rescale callback and the login event come back. The container parents secure buttons, so
    -- it is protected and is only ever re-seated out of combat (PLAYER_REGEN_ENABLED below).
    local function SeatOnWholePixels()
        if InCombatLockdown() then return end
        local entry = FS.Layout.party
        if not entry or entry.point ~= "CENTER" or entry.relPoint ~= "CENTER" then return end
        if type(GetPhysicalScreenSize) ~= "function" then return end
        local _, physH = GetPhysicalScreenSize()
        local uiScale = UIParent:GetEffectiveScale()
        local ux, uy = UIParent:GetCenter()
        if type(physH) ~= "number" or physH <= 0 or type(uiScale) ~= "number" or uiScale <= 0
            or type(ux) ~= "number" or type(uy) ~= "number" then return end
        local factor = 768 / physH
        if type(PixelUtil) == "table" and type(PixelUtil.GetPixelToUIUnitFactor) == "function" then
            factor = PixelUtil.GetPixelToUIUnitFactor()
        end
        local px = factor / uiScale  -- one physical pixel, in UIParent units
        local scale = FS.Layout.Scale()
        local w, h = entry.w * scale, entry.h * scale
        local x, y = entry.x * scale, entry.y * scale
        local left = math.floor((ux + x - w / 2) / px + 0.5) * px
        local top = math.floor((uy + y + h / 2) / px + 0.5) * px
        container:ClearAllPoints()
        container:SetPoint(entry.point, UIParent, entry.relPoint, left + w / 2 - ux, top - h / 2 - uy)
    end
    SeatOnWholePixels()

    -- Keep every child in design units while the outer frame follows Layout.
    local content = CreateFrame("Frame", nil, container)
    content:SetPoint("TOPLEFT", container, "TOPLEFT", 0, 0)
    content:SetSize(CONTAINER_WIDTH, CONTAINER_HEIGHT)
    content:SetScale(FS.Layout.Scale())

    local function RefreshContentScale()
        if InCombatLockdown() then return end
        content:SetScale(FS.Layout.Scale())
        SeatOnWholePixels() -- Layout's watcher has just re-seated the container unsnapped
    end
    FS.Layout.OnRescale(RefreshContentScale)

    -- Reapply on regen even if the shared watcher was blocked before callbacks.
    local rescaleEvents = CreateFrame("Frame")
    rescaleEvents:RegisterEvent("PLAYER_REGEN_ENABLED")
    rescaleEvents:SetScript("OnEvent", function()
        if InCombatLockdown() then return end
        SHOWN.FlushOwed()
        if PartyFrames.sizeOwed then
            PartyFrames.sizeOwed = false
            PartyFrames.ApplyStyle()
        end
        FS.Layout.Apply(container, "party")
        RefreshContentScale() -- re-snaps too
    end)

    -- Box-matched has NO panel-level chrome: no scrim, border or glow around the five rows.
    -- Each member row and pet column carries its own box (BuildRowBox, BuildPetSlot); the
    -- container keeps its size and seat so the layout and the alert tray do not move.

    local rows = {}
    for i, def in ipairs(ROW_DEFS) do
        local rowY = -PANEL_PAD - ((i - 1) * (ROW_HEIGHT + ROW_GAP))

        local member = BuildPartyRow(def.unit, "ForeverSTUwavePartyRow" .. i, content)
        member:SetPoint("TOPLEFT", content, "TOPLEFT", PANEL_PAD, rowY)
        member.stackIndex, member.stackHost = i, content   -- SizeRow re-seats the row when the bar heights change its height
        if FS.FrameStyle then
            -- the party style settings: opacity, fill, looks, markers and aggro are plain regions (they apply in combat
            -- too); the width and the pet slot are secure and wait for the regen pass
            PartyFrames.rows = PartyFrames.rows or {}
            PartyFrames.rows[#PartyFrames.rows + 1] = member
            if i == 1 then
                FS.FrameStyle.OnChange("party", function() PartyFrames.ApplyStyle() end)
            end
        end

        local pet = BuildPetSlot(def.petUnit, "ForeverSTUwavePartyPet" .. i, content, member.visual)
        pet:SetPoint("TOPRIGHT", content, "TOPRIGHT", -PANEL_PAD, rowY)
        member.petFrame = pet

        -- The scaled content edge matches the outer panel, keeping alerts
        -- outside and aligned with their row without changing the footprint.
        member.trayContent, member.trayY, member.petHome = content, rowY, { content, rowY }
        local iconY = rowY - ((ROW_HEIGHT - ALERT_ICON_SIZE) / 2)
        for slot, icon in ipairs(member.alertIcons) do
            icon:ClearAllPoints()
            if slot == 1 then
                icon:SetPoint("TOPRIGHT", content, "TOPLEFT", -ALERT_TRAY_INSET, iconY)
            else
                icon:SetPoint("RIGHT", member.alertIcons[slot - 1], "LEFT", -ALERT_GAP, 0)
            end
        end

        if def.unit == "player" then
            member:Show() -- "player" always exists; shown unconditionally, no watch needed
        else
            RegisterUnitWatch(member)
        end
        RegisterUnitWatch(pet)

        WireRowEvents(member)
        if FS.FrameStyle and FS.FrameStyle.Number then
            PartyFrames.StyleRow(member)
            PartyFrames.SizeRow(member)
            PartyFrames.SeatTray(member)
        end
        rows[i] = member
    end

    FS.partyRows = rows
    FS.partyContainer = container
    SHOWN.Apply() -- a login in combat reached PLAYER_LOGIN before this container existed

    -- Roster/role changes affect every row (a party slot's occupant, or any
    -- member's assigned role) rather than a single unit token, so this lives
    -- on one module-level event frame instead of per-row WireRowEvents.
    -- PLAYER_ROLES_ASSIGNED is UNVERIFIED on this interface-16001 client;
    -- RegisterEvent can throw on an unrecognized name, so the registration is
    -- pcall-guarded.
    local moduleEvents = CreateFrame("Frame")
    moduleEvents:RegisterEvent("GROUP_ROSTER_UPDATE")
    moduleEvents:RegisterEvent("PLAYER_TARGET_CHANGED")
    -- The threat LIST event names the mob whose list changed, never the member, so the rows' own unit filtered
    -- registration of it never fires and the share sat still through a fight (live 2026-11-29). Heard here for the target.
    pcall(moduleEvents.RegisterEvent, moduleEvents, "UNIT_THREAT_LIST_UPDATE")
    pcall(moduleEvents.RegisterEvent, moduleEvents, "PLAYER_ROLES_ASSIGNED")
    local function ApplyPetTargetEdge(row)
        if row.petFrame then row.petFrame:ApplyTargetEdge() end
    end
    moduleEvents:SetScript("OnEvent", function(_, event, unit)
        if event == "UNIT_THREAT_LIST_UPDATE" then
            if unit ~= "target" then return end
            for _, row in ipairs(rows) do
                if FS.FrameExtras and FS.FrameExtras.UpdateGroupRow and UnitExists(row.unit) then
                    TryStep(row, "aggro", FS.FrameExtras.UpdateGroupRow)
                end
            end
            return
        end
        if event == "PLAYER_TARGET_CHANGED" then
            -- Only the target purple on the member and pet box edges depends on it; no full repaint.
            for _, row in ipairs(rows) do
                TryStep(row, "target", ApplyBoxEdge)
                TryStep(row, "targetPet", ApplyPetTargetEdge)
                if FS.FrameExtras and FS.FrameExtras.UpdateGroupRow and UnitExists(row.unit) then
                    TryStep(row, "aggro", FS.FrameExtras.UpdateGroupRow)   -- the share is read on the target
                end
            end
            return
        end
        for _, row in ipairs(rows) do
            UpdateAll(row)
            UpdateRangeFor(row)
        end
    end)
    FS.partyEvents = moduleEvents

    -- Whether a buff spell is known, and the dispel set, are cached; a spellbook change
    -- drops both and repaints. Event names that this client does not have are skipped
    -- quietly by FrameHelpers.RegisterEvents.
    if PLAYER_BUFFS or DISPELS.CLASS[PlayerClass()] then
        local spellEvents = CreateFrame("Frame")
        FS.FrameHelpers.RegisterEvents(spellEvents, { "SPELLS_CHANGED", "LEARNED_SPELL_IN_SKILL_LINE", "PLAYER_LEVEL_UP",
                                                      "CHARACTER_POINTS_CHANGED", "PLAYER_TALENT_UPDATE" })
        spellEvents:SetScript("OnEvent", function()
            ResetBuffSpellCache()
            DISPELS.cache = nil
            for _, row in ipairs(rows) do UpdateAll(row) end
        end)
        FS.partySpellEvents = spellEvents
    end

    for _, row in ipairs(rows) do
        UpdateAll(row)
    end

    -- C_Timer.NewTicker when available, else an OnUpdate accumulator on
    -- the container. Started once here, after the rows exist, rather than
    -- per-row.
    if HAS.UNIT_IN_RANGE then
        local function RefreshRanges()
            for _, row in ipairs(rows) do
                UpdateRangeFor(row)
            end
        end

        if HAS.C_TIMER_TICKER then
            C_Timer.NewTicker(RANGE_TICK_INTERVAL, RefreshRanges)
        else
            local elapsed = 0
            container:SetScript("OnUpdate", function(_, delta)
                elapsed = elapsed + delta
                if elapsed >= RANGE_TICK_INTERVAL then
                    elapsed = 0
                    RefreshRanges()
                end
            end)
        end

        RefreshRanges()
    end

    if FS.ModuleSwitch then FS.ModuleSwitch.MarkBuilt("m.party") end
end

-------------------------------------------------------------------------------
-- Diagnostic
-------------------------------------------------------------------------------

-- Both party-frame complaints on 2026-09-21 were about things that LOOK
-- plausible from a screenshot and can only be settled by numbers: a health bar
-- that seemed narrow, and debuff icons that turned out to be uncleansable. So
-- the numbers are one command away rather than a round trip.
SLASH_FSPARTY1 = "/fsparty"

-- /fsparty buffs: every party buff of the player's class with its known/on state.
-- /fsparty buff <key> on|off: persist an override in ForeverSTUwaveDB.partyBuffs.
local function ReportBuffTable()
    if not PLAYER_BUFFS then
        print(("  %s has no party buffs, so the tray shows no buff alerts"):format(tostring(PlayerClass())))
        return
    end
    for _, buff in ipairs(PLAYER_BUFFS) do
        local state = BuffSpellState(buff)
        local saved = SavedBuffValue(buff)
        -- "(default)" only when nothing is saved: an explicit false is the player's choice.
        print(("  %-11s %-24s %-9s %s"):format(buff.key, buff.spell,
            state.known and "known" or "not known",
            BuffEnabled(buff) and "on" or ("off" .. (saved == nil and " (default)" or ""))))
    end
end

-- The config page's switch for one of the player's party buffs: the value /fsparty buff saves, written without a chat
-- line (nil clears it back to the default), then every row reads its tray again.
PartyFrames.shared.SetBuff = function(key, value)
    for _, buff in ipairs(PLAYER_BUFFS or {}) do
        if buff.key == key then
            ForeverSTUwaveDB = ForeverSTUwaveDB or {}
            ForeverSTUwaveDB.partyBuffs = ForeverSTUwaveDB.partyBuffs or {}
            ForeverSTUwaveDB.partyBuffs[key] = value
            PartyFrames.ApplyStyle()
            return true
        end
    end
    return false
end

local function SetBuffEnabled(key, value)
    for _, buff in ipairs(PLAYER_BUFFS or {}) do
        if buff.key == key then
            ForeverSTUwaveDB = ForeverSTUwaveDB or {}
            ForeverSTUwaveDB.partyBuffs = ForeverSTUwaveDB.partyBuffs or {}
            ForeverSTUwaveDB.partyBuffs[key] = value
            for _, row in ipairs(FS.partyRows or {}) do
                if UnitExists(row.unit) then UpdateRowAlerts(row) end
            end
            print(("  party buff %s (%s): %s"):format(key, buff.spell, value and "on" or "off"))
            return
        end
    end
    print(("  no party buff '%s' for %s; /fsparty buffs lists them"):format(key, tostring(PlayerClass())))
end

SlashCmdList["FSPARTY"] = function(msg)
    local cmd, key, value = tostring(msg or ""):match("^%s*(%S*)%s*(%S*)%s*(%S*)")
    if cmd == "buffs" then
        ReportBuffTable()
        return
    elseif cmd == "buff" then
        if (value == "on" or value == "off") and key ~= "" then
            SetBuffEnabled(key, value == "on")
        else
            print("  usage: /fsparty buff <key> on|off   (/fsparty buffs lists the keys)")
        end
        return
    elseif cmd == "show" or cmd == "hide" then
        if PartyFrames.SetShown(cmd == "show") then
            local off = FS.ModuleSwitch and not FS.ModuleSwitch.On("m.party")
            print(("  party frames: %s%s%s"):format(cmd == "show" and "shown" or "hidden",
                InCombatLockdown() and " (settles when combat ends)" or "",
                off and " (saved; the Party frames module is off, so nothing is drawn)" or ""))
        else
            print("  party frames: the saved setting could not be changed")
        end
        return
    end

    if FS.ModuleSwitch and not FS.ModuleSwitch.On("m.party") then
        print("|cff22e0ffForever STUwave|r party: the Party frames module is off, so no row is built.")
        return
    end

    print(("|cff22e0ffForever STUwave|r party: class %s dispels %s"):format(
        tostring(PlayerClass()),
        DISPELS.Describe(DISPELS.Set())))

    local container = FS.partyContainer
    if container then
        print(("  container %.0fx%.0f   member row %d   pet %d")
            :format(container:GetWidth(), container:GetHeight(), MEMBER_WIDTH, PET_WIDTH))
    end

    for i, frame in ipairs(FS.partyRows or {}) do
        local unit = frame.unit
        local shown = frame:IsShown() and UnitExists(unit)
        if not shown then
            print(("  %d %-8s -- empty"):format(i, unit))
        else
            local hpWidth = frame.health and frame.health.shell
                and frame.health.shell:GetWidth() or -1
            local line = ("  %d %-8s %-12s hp bar %.0fpx"):format(
                i, unit, tostring(UnitName(unit)):sub(1, 12), hpWidth)

            if not FS.AurasReadable() then
                print(line .. "   auras: not readable right now (combat lockdown)")
            else
                local cleansable, harmful = ScanDebuffs(unit)
                print(("%s   %d harmful, %d CLEANSABLE"):format(line, #harmful, #cleansable))
                for _, aura in ipairs(harmful) do
                    local mine = aura.dispelType and DISPELS.Set()[aura.dispelType]
                    print(("      %s %s [%s]"):format(
                        mine and "|cff40bf40CLEANSE|r" or "|cff888888  --   |r",
                        tostring(aura.name),
                        aura.dispelType ~= "" and tostring(aura.dispelType) or "no type"))
                end

                -- Each party buff the player can provide, and WHY it is or is not alerting.
                local buffs, buffCount = EvaluatePartyBuffs(unit)
                for bi = 1, buffCount do
                    local entry = buffs[bi]
                    local spell = entry.buff.spell
                    if entry.reason == "missing" then
                        print(("      |cffff5555MISSING|r  %s [no matching buff from anyone]"):format(spell))
                    elseif entry.reason == "unreadable" then
                        print(("      |cff888888  --   |r %s [aura names are secret or the aura read failed, cannot tell]"):format(spell))
                    else
                        print(("      |cff888888  --   |r %s [%s, up, so no alert]")
                            :format(spell, tostring(entry.aura.name)))
                    end
                end
            end
        end
    end
    print("  -- means deliberately NOT alerted. Alerts show OUTSIDE the panel, to the "
        .. "left of the row: cleansable debuffs first, then party buffs you know that a member lacks. "
        .. "/fsparty buffs lists them; /fsparty buff <key> on|off toggles one. "
        .. "/fsparty show and /fsparty hide switch the frames.")
end

-- Module power (Core/ModuleSwitch.lua): with the Party frames switch off nothing above runs, so the game's own party frames
-- (PartyFrame, CompactPartyFrame, the raid manager tab) are never dimmed, swept or parked and no row is built. The tables
-- stay defined (the raid grid reuses `shared`, the console key asks IsShown), and the style preview still builds. Party
-- frames need Unit frames in the Modules list (turning Unit frames off turns them off with it), but the gate itself reads
-- only its own switch, so a store that holds one without the other still builds what it says.
do
    local MS = FS.ModuleSwitch
    if MS then MS.Register({ key = "m.party", requires = { "m.uf" } }) end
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
    if MS then MS.WhenOn("m.party", Start) else Start() end
end
