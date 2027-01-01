-- Forever STUwave: Pet Frame (the pet component's one panel: container +
-- chrome + drag/lock + visibility gate + the HP/mana block)
--
-- ONE panel, the approved console dock option C (the design mockup,
-- PE_G.dc and drawPet's dc branch): the player, "put the pet HP and mana bar above the
-- action bar and only take up like 2/5, and leave the rest for the cast bar ... as one
-- component". TOP ROW (26 high): statusSlot (the name with plain muted "LV n" text at its
-- right end, then HP and mana stacked as two thin laser rails with their numbers) on the
-- left, castSlot (PetCastBar.lua, 198 x 26) in the rest. BOTTOM ROW: barSlot, the 10 pet
-- buttons (PetActionBar.lua) across the full interior. This file owns the shell, the
-- chrome, drag/lock, the visibility gate and the HP/mana block; the cast bar and the
-- buttons parent into the slots it exports. The chrome is still the floating panel look;
-- docking it onto the Console is a later step.
--
-- CONTAINER IS IMPLICITLY PROTECTED: barSlot parents our own
-- SecureActionButtonTemplate pet-action buttons, so `container` (their ancestor)
-- is implicitly protected too -- Show()/Hide()/SetAttribute on it throw
-- ADDON_ACTION_BLOCKED in combat, exactly as documented in PetActionBar.lua's own
-- RequestBuild comment (verified there against Wowpedia's Secure Execution and
-- Tainting article plus two real addon bug reports with the identical symptom).
-- Every geometry change (SetPoint/SetSize on the container or a slot) and every real
-- Show/Hide is therefore out of combat only, deferred to PLAYER_REGEN_ENABLED
-- (`pendingRescale`, `pendingLockApply`, `pendingReset`).
--
-- THE PET BAR PAGE (bars.pet.*, FrameStyle.lua; pet.cast* and pet.happy, Config.lua): Plan() turns the settings into the
-- panel's numbers (block width and rail heights, the Wider health and mana case when the cast plate is gone for good),
-- ApplySlotGeometry() seats the slots from it, and FS.PetFrame.ApplyStyle() applies the rest. While docked beside the
-- Console the dock sets the size, so Plan() uses today's numbers there. The container and the slots wait for
-- PLAYER_REGEN_ENABLED (the pendingStyle flag); rail heights, text sizes, formats, name and level, looks, opacity, the
-- happiness dot and the dock fill alpha apply in combat too, as they touch no protected frame. FS.PetFrame.NewStylePreview(parent) draws the same panel from the same
-- block code for the Pet bar page's preview band, with sample data and no events.
--
-- Headless check: python3 tools/petframe-harness.py (geometry against the numbers
-- parsed back out of the mockup's dc branch, at scale 1 and 0.64, then the page's settings).

local _, FS = ...
FS.PetFrame = FS.PetFrame or {}

-- The panel's size is the Pet bar page's (ApplySlotGeometry sets it from the style plan), not the layout entry's:
-- Layout.Apply seats the container and leaves its size alone, and /fsedit reads the live size for the move handle.
if type(FS.Layout.petcontainer) == "table" then FS.Layout.petcontainer.noSize = true end

-------------------------------------------------------------------------------
-- Theme / geometry constants
-------------------------------------------------------------------------------

-- The panel chrome (outline, fill, halo, the red edge twin) is PetDock.lua's, in "float" or "dock"
-- mode; this file only builds the container and what sits inside it.

-- Status block chrome: laser rails built by FrameHelpers.CreateLaserRail, which
-- supplies the track, fill, bloom and spark, so only the two rail colors, the muted
-- level text color and the mono font for the text are needed here.
local ApplyFontGeneric = FS.Theme.ApplyFontGeneric
local ApplyMono = FS.Theme.ApplyMono
local COLOR_HEALTH = FS.Theme.COLOR_HEALTH
local COLOR_MANA = FS.Theme.COLOR_MANA or FS.Theme.COLOR_POWER
local COLOR_MUTED = FS.Theme.COLOR_MUTED
local COLOR_RED = FS.Theme.COLOR_RED
local FONT_MONO = FS.Theme.FONT_MONO

-- Geometry, at DESIGN scale (2560x1440 canvas, see Layout.lua), every number the
-- mockup's option C draws (PE_G.dc: PW 348 x PH 68, TOPH 26; PE_PAD 6, PE_LW 134,
-- PE_GX 4, PE_BTN 30); each value is multiplied by FS.Layout.Scale() where it is used.
-- The panel size itself is the "petcontainer" Layout entry (348 x 68).
--
-- The panel insets are NOT square: the top inset is 5 (drawPet's `ty = 5`), the sides
-- are PAD 6 (`tx = PE_PAD`), and the bottom pad is what is left under the buttons (4).
-- Interior at design scale: 348 - 2*6 = 336 wide.
--   top row (TOP_HEIGHT 26):
--     statusSlot  STATUS_WIDTH 134 wide, at the interior's top left (name, level, rails).
--     castSlot    the other 198 (336 - 134 - GAP): anchored GAP right of statusSlot
--                 and to the interior's right edge, same top, same height (the cast
--                 bar is sized to it: 198 x 26).
--   (ROW_GAP_TOP 3: drawPet's `ty + top + 3`)
--   barSlot (BAR_HEIGHT 30): the 10 buttons. 336 is DELIBERATELY == 10 buttons *
--               30px + 9 gaps * 4px. 5 + 26 + 3 + 30 + 4 = 68, so 4 is left under it.
local INSET_TOP = 5
local INSET_SIDE = 6
local INSET_BOTTOM = 4
-- The insets in force (Plan sets plan.pad): these three, or PetLayout.IRON_PAD_PX in design pixels under the iron themes, whose stair and frame
-- line the chip, the cast plate and the end buttons would otherwise stand on. Every seat below reads plan.pad, never a constant.
local BASE_PAD = { l = INSET_SIDE, t = INSET_TOP, r = INSET_SIDE, b = INSET_BOTTOM }
local GAP = 4
local ROW_GAP_TOP = 3
local TOP_HEIGHT = 26
local STATUS_WIDTH = 134
local CAST_WIDTH = 198
local BAR_HEIGHT = 30
local BUTTON_ROW_WIDTH = 336   -- 10 buttons * 30 + 9 gaps * 4: the interior is never narrower

-- Frame levels above the container. The chrome (PetDock.lua: the fill and normal edge at +0, the red
-- edge twins and PetFrame's fallback red edge at +1) draws only the panel edge, but it must never rely
-- on creation order against the slots, so the three slots sit strictly above the highest chrome level.
local SLOT_LEVEL_OFFSET = 2

-- The HP/mana block (design px, scaled where used), the mockup's peStatusDc: a 9 high
-- name row (the name left, plain muted "LV n" text right, no chip), 1, a 7 high HP rail,
-- 2, a 7 high mana rail = 26 (the rails start at y + 10). The rails are
-- FrameHelpers.CreateLaserRail rails (the party recipe), NOT the mockup's pill bars: the
-- port keeps the laser rail (no new bar type), re-fitted to the mockup's 7 high bars.
-- Bloom and spark hang outside the core shell, so they take no layout space. Each rail
-- carries its value ("253 / 253") in the 7.5 pt text FrameHelpers puts above the bloom.
local NAME_ROW_HEIGHT = 9
local ROW_GAP = 1
local RAIL_CORE_HEIGHT = 7
local RAIL_PAIR_GAP = 2
local RAIL_BLOOM_SIZE = 4
local RAIL_SPARK_SIZE = 16
local NAME_PAD = 1
local NAME_LEVEL_GAP = 4
local NAME_FONT_SIZE = 9
local LEVEL_FONT_SIZE = 7.5
local VALUE_FONT_SIZE = 7.5
local VALUE_PAD = 4            -- a left or right aligned value sits this far in from the rail's end
local HAPPY_DOT_SIZE = 5       -- the prototype's 5 px dot, 4 from the level text like every gap on the name row

-- Rail tint by UnitPowerType, shared with the party frames' power rail.
local POWER_COLORS = FS.FrameHelpers.POWER_COLORS

-- LOW HP (step S7, the mockup's drawPet low state): a red pulsing edge, a red name and a red
-- HP rail. The threshold is PartyFrames' (same fraction, same epsilon past it so exactly 35%
-- still counts). The edge pulses .6 to 1 on a 1.1 s period (`.6 + .4 * pulse`), so one bounce
-- leg is half of it. The red edge ring and glow wear the party box's glow strength.
local LOW_HP_FRACTION = 0.35
local LOW_HP_EPSILON = 0.0005
local LOW_EDGE_GLOW_ALPHA = 0.5
local LOW_PULSE_TOP = 1.0
local LOW_PULSE_FLOOR = 0.6
local LOW_PULSE_LEG = 0.55

-------------------------------------------------------------------------------
-- Module state
-------------------------------------------------------------------------------

local container, castSlot, barSlot, statusSlot, dragHandle
local healthBar, powerBar, nameText, levelText, nameRow
local redHealthBar, redName
local block            -- the status block's parts as one table, what SeatBlockGeometry and SeatBlockText take
local happyDot, happyDotOn
local lowBase, lowRed = {}, {}   -- extra frames on the low-HP curve (vertical bars, portrait edge), see ApplyLowAlpha
local ApplySavedPosition, ApplyLockState, SetRailPulse, UpdatePortrait   -- defined further down
local NewChip, SetChipEdgeColor, SetChipPulse, UpdatePolishA   -- the chip pieces (below) and the Polish A refresh
local chip                      -- the portrait chip (built the first time a layout asks for one)
local customSeated = false      -- the container is seated by a layout (PetLayout.IsCustom), not by Layout.lua / the dock
local anchored = false          -- hung under the player frame by the Pill layout: drag is off while true
local chromeHidden = false
local lastCustom = false
local pendingStyle = false   -- a size change waits for PLAYER_REGEN_ENABLED
local locked = false
local docked = false   -- seated on the Console by PetDock.lua (SeatDocked); drag is off while true
local pendingLockApply = false
local pendingRescale = false
local pendingReset = false
local events

-------------------------------------------------------------------------------
-- Style: the Pet bar page's settings (bars.pet.*, pet.cast*)
-------------------------------------------------------------------------------

-- FrameStyle.lua loads before this file. Without it (a bare harness) every reader answers today's value.
local Style = FS.FrameStyle

local function Setting(suffix, today)
    if Style then
        local value = Style.Get("pet", suffix)
        if value ~= nil then return value end
    end
    return today
end

-- A finite number inside the row's own range, so a damaged saved value cannot size a frame to nothing or to NaN.
local function Bounded(suffix, today, lo, hi)
    local value = Setting(suffix, today)
    if type(value) ~= "number" or value ~= value then value = today end
    return math.max(lo, math.min(hi, value))
end

-- A hunter's pet has no spell with a cast time (ApplyCastStyle in PetCastBar.lua decides Auto the same way); any
-- other class that owns a pet is demon-like.
local function PlayerIsHunter()
    if type(UnitClass) ~= "function" then return false end
    local ok, _, class = pcall(UnitClass, "player")
    return ok and not FS.IsSecret(class) and class == "HUNTER"
end

-- True when the cast plate is never drawn: the Cast bar switch is off, or the pet is a hunter's and Show is not
-- Always. A plate that only hides between casts (a demon on While casting) is NOT gone: it keeps its room, because
-- the block cannot grow back in the middle of a fight.
local function CastGone(hunter)
    local Config = FS.Config
    if not Config then return false end
    if Config.Get("pet.cast") == false then return true end
    local show = Config.Get("pet.castShow")
    return hunter == true and (show == "casting" or show == "auto")
end

-- The panel's sizes in design px for the current settings: the status block (width, health, power, height), the top
-- row (as high as the block, never under the cast plate's 26), the interior (never narrower than the 10 buttons) and
-- the panel. `docked`: the Console sets the panel size, so width and heights are today's. `gone`: the cast plate
-- never draws; with "Wider health and mana" the block then fills the interior, with "Leave the gap" it keeps its width.
local function Plan(docked, gone)
    -- The pet bar layouts (PetLayout.lua). A layout that changes the panel's shape is never docked: it floats and is
    -- drawn from PetLayout.Compute. Without PetLayout (a bare harness) every reader answers today's panel.
    local PL = FS.PetLayout
    local lay = PL and PL.Read()
    local PP = FS.PetPolish
    local pol = PP and PP.Read()
    if lay and PL.IsCustom(lay) then
        if pol then
            -- Polish B: a height the player did not set reads as the polished one (stored heights, and every preset's, win).
            local lay2 = {}
            for k, v in pairs(lay) do lay2[k] = v end
            lay2.hpH, lay2.mpH = PP.Rails(pol.b, lay.hpH, lay.mpH, Style and Style.IsStored("pet", "hpH"),
                Style and Style.IsStored("pet", "mpH"), false)
            lay = lay2
        end
        local g = PL.Compute(lay, not gone)
        local st = g.status or g.vbars
        local plan = { w = st.w, hp = g.hp, mp = g.mp, block = st.h, top = st.h, custom = g, layout = lay,
            panelW = g.W, panelH = g.H, interior = g.W - g.pad.l - g.pad.r, pad = g.pad }
        return plan
    end
    local w, hp, mp = STATUS_WIDTH, RAIL_CORE_HEIGHT, RAIL_CORE_HEIGHT
    if not docked then
        w = Bounded("w", STATUS_WIDTH, 60, 400)
        hp = Bounded("hpH", RAIL_CORE_HEIGHT, 2, 60)
        mp = Bounded("mpH", RAIL_CORE_HEIGHT, 0, 40)
    end
    if pol then
        hp, mp = PP.Rails(pol.b, hp, mp, (not docked) and Style and Style.IsStored("pet", "hpH"),
            (not docked) and Style and Style.IsStored("pet", "mpH"), docked)
    end
    if lay and not lay.mana then mp = 0 end   -- Pieces > Mana bar
    local plan = { w = w, hp = hp, mp = mp }
    plan.block = NAME_ROW_HEIGHT + ROW_GAP + hp + (mp > 0 and (RAIL_PAIR_GAP + mp) or 0)
    plan.top = math.max(TOP_HEIGHT, plan.block)
    plan.interior = math.max(BUTTON_ROW_WIDTH, w + GAP + CAST_WIDTH)
    local pad = PL and PL.Pad and PL.Pad() or BASE_PAD
    plan.pad = pad
    plan.panelW = plan.interior + pad.l + pad.r
    plan.panelH = pad.t + plan.top + ROW_GAP_TOP + BAR_HEIGHT + pad.b
    plan.wide = gone == true and FS.Config ~= nil and FS.Config.Get("pet.castFree") ~= "gap"
    if plan.wide then plan.w = plan.interior end
    return plan
end

local function LivePlan()
    return Plan(docked, CastGone(PlayerIsHunter()))
end

-- The same plan for the config window's preview, which knows which kind of pet it shows and asks the live panel
-- whether the Console is docking it.
function FS.PetFrame.Plan(isDocked, hunter)
    return Plan(isDocked == true, CastGone(hunter == true))
end
FS.PetFrame.CastGone = CastGone

-- True while the switches describe a layout other than today's shape (PetLayout.IsCustom): the panel floats and is drawn
-- from PetLayout.Compute. PetDock asks before it docks.
function FS.PetFrame.IsCustom()
    local PL = FS.PetLayout
    return PL ~= nil and PL.IsCustom() == true
end

-- The status block (name row, level, the happiness dot and the two rails) as one table of parts, built into any
-- parent: the live status slot and the config window's preview use the same recipe and the same two Seat functions.
local function NewBlock(parent, scale)
    local b = { slot = parent }
    local function StyleValueText(fontString)
        ApplyFontGeneric(fontString, FONT_MONO, VALUE_FONT_SIZE * scale, nil, "OUTLINE")
    end
    local function Rail(color)
        return FS.FrameHelpers.CreateLaserRail(parent, {
            coreHeight = RAIL_CORE_HEIGHT * scale,
            bloomSize = RAIL_BLOOM_SIZE * scale,
            sparkWidth = RAIL_SPARK_SIZE * scale,
            sparkHeight = RAIL_SPARK_SIZE * scale,
            color = color,
            styleText = StyleValueText,
        })
    end
    b.healthBar = Rail(COLOR_HEALTH)
    b.powerBar = Rail(COLOR_MANA)

    -- The name row: a plain frame across the top of the block, holding the name and the
    -- level text. The health rail hangs ROW_GAP under it (SeatBlockGeometry).
    b.nameRow = CreateFrame("Frame", nil, parent)

    -- The level, the mockup's plain muted "LV n" text at the row's right end: no chip, no
    -- plate (the console dock draws none), set in the muted token like the party's LV text.
    b.levelText = b.nameRow:CreateFontString(nil, "OVERLAY")
    b.levelText:SetJustifyH("RIGHT")
    b.levelText:SetJustifyV("MIDDLE")
    ApplyMono(b.levelText, LEVEL_FONT_SIZE * scale, COLOR_MUTED)

    -- Name fills the row to the left of the level text rather than a fixed-width guess,
    -- so it never overlaps the level regardless of digit count.
    b.nameText = b.nameRow:CreateFontString(nil, "OVERLAY")
    b.nameText:SetJustifyH("LEFT")
    ApplyFontGeneric(b.nameText, FONT_MONO, NAME_FONT_SIZE * scale, nil, "OUTLINE")
    -- A space-separated pet name otherwise wraps onto a second line outside the row.
    b.nameText:SetWordWrap(false)
    if b.nameText.SetNonSpaceWrap then b.nameText:SetNonSpaceWrap(false) end
    if b.nameText.SetMaxLines then b.nameText:SetMaxLines(1) end
    b.nameText:SetJustifyV("MIDDLE")

    -- Polish A: the family and the stance in the level's place ("IMP AGG"); hidden until SeatNameRow wants them.
    b.typeStance = b.nameRow:CreateFontString(nil, "OVERLAY")
    b.typeStance:SetJustifyH("RIGHT")
    b.typeStance:SetJustifyV("MIDDLE")
    ApplyMono(b.typeStance, 7.5 * scale, COLOR_MUTED)
    b.typeFam = b.nameRow:CreateFontString(nil, "OVERLAY")
    b.typeFam:SetJustifyH("RIGHT")
    b.typeFam:SetJustifyV("MIDDLE")
    ApplyMono(b.typeFam, 7.5 * scale, COLOR_MUTED)
    b.typeStance:Hide()
    b.typeFam:Hide()

    -- The happiness dot (Hunter tab), between the name and the level; hidden until a hunter pet answers.
    b.dot = b.nameRow:CreateTexture(nil, "OVERLAY")
    b.dot:SetTexture(FS.Theme.FLAT_TEXTURE or "Interface\\Buttons\\WHITE8X8")
    b.dot:SetSize(HAPPY_DOT_SIZE * scale, HAPPY_DOT_SIZE * scale)
    b.dot:Hide()
    return b
end

-- Vertical bars (the Vertical layout): a health bar and a mana bar that fill upward, each with a plain track, built the
-- first time a layout asks for them (the default panel never makes one). The health twin in red and the base bar sit on
-- the same low-HP curve as the rails (lowBase / lowRed). The value under the bars is `v.text`, written through
-- WriteValueText like a rail's. `scale` is the block's own (1 in the preview).
local function NewVBar(parent, color)
    local shell = CreateFrame("Frame", nil, parent)
    local track = shell:CreateTexture(nil, "BACKGROUND")
    local t = FS.Theme.COLOR_BAR_TRACK or { 0.04, 0.02, 0.09, 1 }
    track:SetColorTexture(t[1], t[2], t[3], t[4] or 1)
    track:SetAllPoints(shell)
    local bar = CreateFrame("StatusBar", nil, shell)
    bar:SetFrameLevel(shell:GetFrameLevel() + 1)
    bar:SetStatusBarTexture(FS.Theme.FLAT_TEXTURE or "Interface\\Buttons\\WHITE8X8")
    if bar.SetOrientation then bar:SetOrientation("VERTICAL") end
    bar:SetStatusBarColor(color[1], color[2], color[3], 1)
    bar:SetMinMaxValues(0, 1)
    bar:SetValue(0)
    bar.shell = shell
    return bar
end

local function EnsureVBars(b, scale)
    if b.v then return b.v end
    local v = {}
    v.hp = NewVBar(b.slot, COLOR_HEALTH)
    v.hpRed = NewVBar(b.slot, COLOR_RED)
    v.hpRed.shell:SetAlpha(0)
    v.mp = NewVBar(b.slot, COLOR_MANA)
    local foot = b.slot:CreateFontString(nil, "OVERLAY")
    foot:SetJustifyH("LEFT")
    ApplyFontGeneric(foot, FONT_MONO, VALUE_FONT_SIZE * scale, nil, "OUTLINE")
    v.hp.text = foot
    b.v = v
    if b.live then
        lowBase[#lowBase + 1] = v.hp.shell
        lowRed[#lowRed + 1] = v.hpRed.shell
    end
    return v
end

-- The vertical arrangement: the name above, the bars side by side, the number under them. The rails are hidden.
local function SeatVerticalBlock(b, plan, scale)
    local vb = plan.custom.vbars
    local v = EnsureVBars(b, scale)
    b.vertical = true
    b.inside = false
    local function Place(bar, x, w)
        local shell = bar.shell
        shell:ClearAllPoints()
        shell:SetPoint("TOPLEFT", b.slot, "TOPLEFT", x * scale, -vb.hdr * scale)
        shell:SetSize(w * scale, vb.len * scale)
        shell:Show()
        local inset = (w > 4) and scale or 0
        bar:ClearAllPoints()
        bar:SetPoint("TOPLEFT", shell, "TOPLEFT", inset, -inset)
        bar:SetPoint("BOTTOMRIGHT", shell, "BOTTOMRIGHT", -inset, inset)
    end
    Place(v.hp, 0, vb.hpW)
    Place(v.hpRed, 0, vb.hpW)
    if vb.mpW > 0 then Place(v.mp, vb.hpW + 3, vb.mpW) else v.mp.shell:Hide() end
    v.hp.text:ClearAllPoints()
    v.hp.text:SetPoint("TOPLEFT", b.slot, "TOPLEFT", 0, -(vb.hdr + vb.len + 2) * scale)
    v.hp.text:Show()
    b.nameRow:ClearAllPoints()
    b.nameRow:SetPoint("TOPLEFT", b.slot, "TOPLEFT", 0, 0)
    b.nameRow:SetPoint("TOPRIGHT", b.slot, "TOPRIGHT", 0, 0)
    b.nameRow:SetHeight(math.max(vb.hdr, 1) * scale)
    b.nameRow:SetShown(vb.hdr > 0)
    b.healthBar.shell:Hide()
    b.powerBar.shell:Hide()
    if b.redHealthBar then b.redHealthBar.shell:Hide() end
end

-- Back from the vertical arrangement: the rails return, the vertical bars go.
local function LeaveVertical(b)
    b.vertical = false
    if b.v then
        b.v.hp.shell:Hide()
        b.v.hpRed.shell:Hide()
        b.v.mp.shell:Hide()
        b.v.hp.text:Hide()
    end
    b.nameRow:Show()
    b.healthBar.shell:Show()
    b.powerBar.shell:Show()
    if b.redHealthBar then b.redHealthBar.shell:Show() end
end

-- Anchors, rail heights and the power rail's shell: the part of the block's look that a size change moves.
-- (Out of combat on the live panel, with the container.) A layout (plan.custom, PetLayout.lua) can drop the name row,
-- put the name on a tall health bar, or stand the bars up; today's plan has none of that and seats exactly as before.
local function SeatBlockGeometry(b, plan, scale)
    local g = plan.custom
    -- Polish A's chip: beside the rails, the rails and name row start after it. Never on vertical bars, nor where the
    -- layout draws its own portrait chip (that one is polished instead, see UpdatePolishA).
    local PP = FS.PetPolish
    local pol = PP and PP.Read() or nil
    b.pol, b.plan = pol, plan
    local inset = 0
    local want = pol ~= nil and PP.ChipFits(pol.a, plan.block, plan.w, g, FS.PetLayout and FS.PetLayout.Match(),
        g ~= nil and g.vbars ~= nil)
    if want then
        if not b.pchip then
            b.pchip = NewChip(b.slot, scale, nil)
            if b.live then
                lowBase[#lowBase + 1] = b.pchip.edge
                lowRed[#lowRed + 1] = b.pchip.redEdge
            end
        end
        b.pchip:ClearAllPoints()
        b.pchip:SetPoint("TOPLEFT", b.slot, "TOPLEFT", 0, 0)
        b.pchip:SetSize(plan.block * scale, plan.block * scale)
        b.pchip:Show()
        inset = plan.block + PP.CHIP_GAP
    elseif b.pchip then
        b.pchip:Hide()
    end
    b.inset = inset
    if g and g.vbars then
        if b.live and InCombatLockdown() and not b.v then return end   -- built at the next out of combat seat
        SeatVerticalBlock(b, plan, scale)
        return
    end
    if b.vertical then LeaveVertical(b) end
    local inside = g ~= nil and g.inside == true
    b.inside = inside
    local SetLaserRailSize = FS.FrameHelpers.SetLaserRailSize
    local function Rail(bar, height)
        local spark = FS.FrameHelpers.RailSparkSize(RAIL_SPARK_SIZE * scale, RAIL_CORE_HEIGHT * scale, height * scale)
        SetLaserRailSize(bar, height * scale, RAIL_BLOOM_SIZE * scale, spark, spark)
    end
    local noRow = g ~= nil and g.nameRowH == 0
    local nameGap = ROW_GAP * scale
    local railGap = RAIL_PAIR_GAP * scale
    Rail(b.healthBar, plan.hp)
    if b.redHealthBar then Rail(b.redHealthBar, plan.hp) end
    local powerOn = plan.mp > 0
    if powerOn then Rail(b.powerBar, plan.mp) end
    b.powerBar.shell:SetShown(powerOn)

    b.nameRow:ClearAllPoints()
    if inside then
        -- the name sits on the health bar: the row is laid over it, above the rail's own layers
        b.healthBar.shell:ClearAllPoints()
        b.healthBar.shell:SetPoint("TOPLEFT", b.slot, "TOPLEFT", inset * scale, 0)
        b.healthBar.shell:SetPoint("TOPRIGHT", b.slot, "TOPRIGHT", 0, 0)
        b.nameRow:SetPoint("TOPLEFT", b.healthBar.shell, "TOPLEFT", 0, 0)
        b.nameRow:SetPoint("BOTTOMRIGHT", b.healthBar.shell, "BOTTOMRIGHT", 0, 0)
        b.nameRow:SetFrameLevel(b.healthBar.shell:GetFrameLevel() + 6)
        b.rowRaised = true
    else
        if b.rowRaised then
            b.rowRaised = false
            b.nameRow:SetFrameLevel(b.slot:GetFrameLevel() + 1)
        end
        b.nameRow:SetPoint("TOPLEFT", b.slot, "TOPLEFT", inset * scale, 0)
        b.nameRow:SetPoint("TOPRIGHT", b.slot, "TOPRIGHT", 0, 0)
        b.nameRow:SetHeight((noRow and 1 or NAME_ROW_HEIGHT) * scale)
        b.healthBar.shell:ClearAllPoints()
        if noRow then
            -- no name and no level: the rails start at the top of the block
            b.healthBar.shell:SetPoint("TOPLEFT", b.slot, "TOPLEFT", inset * scale, 0)
            b.healthBar.shell:SetPoint("TOPRIGHT", b.slot, "TOPRIGHT", 0, 0)
        else
            b.healthBar.shell:SetPoint("TOPLEFT", b.nameRow, "BOTTOMLEFT", 0, -nameGap)
            b.healthBar.shell:SetPoint("TOPRIGHT", b.nameRow, "BOTTOMRIGHT", 0, -nameGap)
        end
    end
    b.powerBar.shell:ClearAllPoints()
    b.powerBar.shell:SetPoint("TOPLEFT", b.healthBar.shell, "BOTTOMLEFT", 0, -railGap)
    b.powerBar.shell:SetPoint("TOPRIGHT", b.healthBar.shell, "BOTTOMRIGHT", 0, -railGap)
    if b.redHealthBar then
        b.redHealthBar.shell:ClearAllPoints()
        b.redHealthBar.shell:SetPoint("TOPLEFT", b.healthBar.shell, "TOPLEFT", 0, 0)
        b.redHealthBar.shell:SetPoint("TOPRIGHT", b.healthBar.shell, "TOPRIGHT", 0, 0)
    end
end

-- A value text's seat on its rail: size aside, left / center / right and a nudge. The default (center, 0) is the one
-- CENTER anchor FrameHelpers.CreateLaserRail gives it.
local function SeatValueText(bar, align, offset, scale)
    local text = bar and bar.text
    if not text then return end
    text:ClearAllPoints()
    if align == "left" then
        text:SetPoint("LEFT", bar, "LEFT", (VALUE_PAD + offset) * scale, 0)
    elseif align == "right" then
        text:SetPoint("RIGHT", bar, "RIGHT", (-VALUE_PAD + offset) * scale, 0)
    else
        text:SetPoint("CENTER", bar, "CENTER", offset * scale, 0)
    end
end

-- The name, the dot and the level on the name row. The level sits on the row's right end, the dot just left of it
-- (or on the end when the level is off), and the name runs from its pad to the nearest of them.
local function SeatNameRow(b, scale)
    local nameOn = Setting("name", true) ~= false
    local typeOn = b.pol ~= nil and b.pol.a.type and not b.inside and not b.vertical
    local levelOn = Setting("level", true) ~= false and not b.inside and not b.vertical and not typeOn
    local nameX = Bounded("nameX", 0, -60, 60)
    local levelX = Bounded("levelX", 0, -60, 60)
    local gap = NAME_LEVEL_GAP * scale

    b.levelText:SetShown(levelOn)
    b.levelText:ClearAllPoints()
    b.levelText:SetPoint("RIGHT", b.nameRow, "RIGHT", levelX * scale, 0)

    b.typeStance:SetShown(typeOn)
    b.typeFam:SetShown(typeOn)
    local edge, edgePoint, edgeX = b.nameRow, "RIGHT", 0
    if typeOn then
        -- the stance on the row's right end, the family just left of it
        b.typeStance:ClearAllPoints()
        b.typeStance:SetPoint("RIGHT", b.nameRow, "RIGHT", levelX * scale, 0)
        b.typeFam:ClearAllPoints()
        b.typeFam:SetPoint("RIGHT", b.typeStance, "LEFT", -scale * 3, 0)
        edge, edgePoint, edgeX = b.typeFam, "LEFT", -gap
    end
    if levelOn then edge, edgePoint, edgeX = b.levelText, "LEFT", -gap end
    b.dot:ClearAllPoints()
    b.dot:SetPoint("RIGHT", edge, edgePoint, edgeX, 0)
    b.dot:SetSize(HAPPY_DOT_SIZE * scale, HAPPY_DOT_SIZE * scale)
    b.dot:SetShown(b.dotOn == true)
    if b.dotOn then edge, edgePoint, edgeX = b.dot, "LEFT", -gap end

    for _, name in ipairs({ b.nameText, b.redName or false }) do
        if name then
            name:ClearAllPoints()
            name:SetPoint("LEFT", b.nameRow, "LEFT", (NAME_PAD + nameX) * scale, 0)
            name:SetPoint("RIGHT", edge, edgePoint, edgeX, 0)
            name:SetShown(nameOn)
        end
    end
end

-- Polish B: the health bar's own readout. The number left and big ("19 / 63" with the max dimmed), the percent right and a
-- gold tick at the low health line. The three FontStrings live with the rail's value text (above bloom and spark), one set
-- per rail because the red twin crosses over the normal rail at low health. The number and the percent go through
-- SetFormattedText and the engine percent path only; the tick is a fixed fraction of the rail's width, never of the value.
local function EnsureVitals(bar, scale)
    local v = bar.polishVitals
    if v then return v end
    local host = bar.text and bar.text:GetParent() or bar.shell
    v = {}
    v.num = host:CreateFontString(nil, "OVERLAY", nil, 7)
    v.max = host:CreateFontString(nil, "OVERLAY", nil, 7)
    v.pct = host:CreateFontString(nil, "OVERLAY", nil, 7)
    v.num:SetJustifyH("LEFT")
    v.max:SetJustifyH("LEFT")
    v.pct:SetJustifyH("RIGHT")
    bar.polishVitals = v
    return v
end

local function PlaceTick(host)
    local tex = host.tick
    if not tex then return end
    local w = host:GetWidth()
    if type(w) ~= "number" then return end
    local scale = host.tickScale or 1
    tex:ClearAllPoints()
    local x = math.floor(FS.PetPolish.TICK_FRACTION * w / scale + 0.5) * scale
    tex:SetPoint("TOPLEFT", host, "TOPLEFT", x, 0)
    tex:SetPoint("BOTTOMLEFT", host, "BOTTOMLEFT", x, 0)
    tex:SetWidth(scale)
end

local function SeatPolishText(b, scale)
    local PP = FS.PetPolish
    local pol = b.pol
    if not (PP and pol and b.healthBar) then return end
    local pb = pol.b
    local plan = b.plan or {}
    local height = plan.hp or RAIL_CORE_HEIGHT
    local fmtStored = Style and Style.IsStored("pet", "hpFmt")
    local mpStored = Style and Style.IsStored("pet", "mpFmt")
    local horizontal = not b.vertical
    local tall = horizontal and height >= PP.NUMBER_MIN_H and not fmtStored
    b.vitalsNum = tall and pb.number == true
    b.vitalsPct = tall and pb.percent == true
    b.thinText = pb.thinMana == true and not mpStored and (plan.mp or 0) > 0 and (plan.mp or 0) < PP.NUMBER_MIN_H
    for _, bar in ipairs({ b.healthBar, b.redHealthBar or false }) do
        if bar then
            local v = EnsureVitals(bar, scale)
            ApplyFontGeneric(v.num, FONT_MONO, PP.NUMBER_FONT * scale, nil, "OUTLINE")
            ApplyFontGeneric(v.max, FONT_MONO, PP.NUMBER_FONT * scale, COLOR_MUTED, "OUTLINE")
            ApplyFontGeneric(v.pct, FONT_MONO, PP.PERCENT_FONT * scale, nil, "OUTLINE")
            v.num:ClearAllPoints()
            v.num:SetPoint("LEFT", bar, "LEFT", 3 * scale, 0)
            v.max:ClearAllPoints()
            v.max:SetPoint("LEFT", v.num, "RIGHT", 0, 0)
            v.pct:ClearAllPoints()
            v.pct:SetPoint("RIGHT", bar, "RIGHT", -3 * scale, 0)
            v.num:SetShown(b.vitalsNum)
            v.max:SetShown(b.vitalsNum)
            v.pct:SetShown(b.vitalsPct)
            if bar.text and (b.vitalsNum or b.vitalsPct) then bar.text:Hide() end
        end
    end
    -- the tick
    local tickOn = pb.tick == true and horizontal and not b.inside
    if tickOn and not b.tickHost then
        local host = CreateFrame("Frame", nil, b.slot)
        host:SetFrameLevel(b.healthBar.shell:GetFrameLevel() + 8)
        local gold = FS.Theme.COLOR_GOLD or { 1, 0.8235, 0.2471, 1 }
        host.tick = host:CreateTexture(nil, "OVERLAY")
        host.tick:SetColorTexture(gold[1], gold[2], gold[3], 1)
        host:SetScript("OnSizeChanged", PlaceTick)
        b.tickHost = host
    end
    if b.tickHost then
        local host = b.tickHost
        host.tickScale = scale
        host:ClearAllPoints()
        host:SetPoint("TOPLEFT", b.healthBar.shell, "TOPLEFT", 0, PP.TICK_OVERHANG * scale)
        host:SetPoint("BOTTOMRIGHT", b.healthBar.shell, "BOTTOMRIGHT", 0, -PP.TICK_OVERHANG * scale)
        host:SetShown(tickOn)
        PlaceTick(host)
    end
end

-- The value readout of a rail under Polish B. True when it wrote the rail (the caller then skips the centred text).
local function WritePolishValues(bar, kind, cur, max)
    local b = block
    if not b then return false end
    if kind == "power" then
        if b.thinText then bar.text:Hide() return true end
        return false
    end
    if not (b.vitalsNum or b.vitalsPct) then return false end
    local v = bar.polishVitals
    if not v then return false end
    if bar.text then bar.text:Hide() end
    if b.vitalsNum then
        v.num:SetFormattedText("%d", cur)
        v.max:SetFormattedText(" / %d", max)
    end
    if b.vitalsPct then
        if Style and Style.PercentAvailable("health") then
            pcall(Style.WriteBarText, v.pct, "percent", "pet", "health", cur, max)
        else
            v.pct:Hide()
        end
    end
    return true
end

-- Fonts, value text seats, the name row and the bar looks: everything about the block that does not move a frame
-- the protected panel depends on, so it runs in combat too.
local function SeatBlockText(b, scale)
    local nameSize = Bounded("nameSize", NAME_FONT_SIZE, 4, 40) * scale
    local levelSize = Bounded("levelSize", LEVEL_FONT_SIZE, 4, 40) * scale
    local hpSize = Bounded("hpTs", VALUE_FONT_SIZE, 4, 40) * scale
    local mpSize = Bounded("mpTs", VALUE_FONT_SIZE, 4, 40) * scale
    ApplyFontGeneric(b.nameText, FONT_MONO, nameSize, nil, "OUTLINE")
    ApplyMono(b.levelText, levelSize, COLOR_MUTED)
    ApplyFontGeneric(b.healthBar.text, FONT_MONO, hpSize, nil, "OUTLINE")
    ApplyFontGeneric(b.powerBar.text, FONT_MONO, mpSize, nil, "OUTLINE")
    -- The low-HP twins wear the same sizes (the name and rail text in red / white).
    if b.redName then ApplyFontGeneric(b.redName, FONT_MONO, nameSize, COLOR_RED, "OUTLINE") end
    if b.redHealthBar then ApplyFontGeneric(b.redHealthBar.text, FONT_MONO, hpSize, nil, "OUTLINE") end

    local hpAlign, hpX = Setting("hpTa", "center"), Bounded("hpTx", 0, -60, 60)
    SeatValueText(b.healthBar, hpAlign, hpX, scale)
    SeatValueText(b.redHealthBar, hpAlign, hpX, scale)
    SeatValueText(b.powerBar, Setting("mpTa", "center"), Bounded("mpTx", 0, -60, 60), scale)
    SeatNameRow(b, scale)

    if Style then
        Style.ApplyLook("pet", b.healthBar, "hpStyle")
        if b.redHealthBar then Style.ApplyLook("pet", b.redHealthBar, "hpStyle") end
        Style.ApplyLook("pet", b.powerBar, "mpStyle")
    end
    SeatPolishText(b, scale)
end

-------------------------------------------------------------------------------
-- Slot geometry
-------------------------------------------------------------------------------

-- The portrait chip (Pieces > Portrait; the Pill layout): the pet's face in a square plate with a one unit edge in the
-- health colour, and its red twin on the low-HP curve. Built the first time a layout asks for one, never in combat.
local CHIP_FILL = { 0.07, 0.03, 0.12, 1 }
local BADGE_FILL = { 0.027, 0.012, 0.055 }   -- the level badge's plate
do
    -- Synthwave's near-black violets: a picked theme binds each to its bar track (rgb in place at the swap, alpha kept)
    local T = FS.Theme
    if T and type(T.bound) == "table" and type(T.Bind) == "function" then
        T.Bind(CHIP_FILL, "COLOR_BAR_TRACK")
        T.Bind(BADGE_FILL, "COLOR_BAR_TRACK")
    end
end
function NewChip(parent, scale, level)
    local c = CreateFrame("Frame", nil, parent)
    if level then c:SetFrameLevel(level) end
    -- Under the iron themes the chip is the small iron plate (one step at each corner, ThemeMaterials.PLATE_CHAMFER): a fill and one
    -- sliced stroke in place of the square and its four edge lines. SetChipEdgeColor retints the stroke by vertex colour.
    local mats = FS.ThemeMaterials
    local iron = mats and type(mats.IsIron) == "function" and mats.IsIron() and mats.IronFill and mats.IronStroke
    local bg = iron and mats.IronFill(c, CHIP_FILL, nil, true)
    if not bg then
        bg = c:CreateTexture(nil, "BACKGROUND")
        bg:SetColorTexture(CHIP_FILL[1], CHIP_FILL[2], CHIP_FILL[3], CHIP_FILL[4])
        bg:SetAllPoints(c)
    end
    c.face = c:CreateTexture(nil, "ARTWORK")
    c.face:SetPoint("TOPLEFT", c, "TOPLEFT", 2 * scale, -2 * scale)
    c.face:SetPoint("BOTTOMRIGHT", c, "BOTTOMRIGHT", -2 * scale, 2 * scale)
    c.face:SetTexCoord(0.12, 0.88, 0.12, 0.88)
    local function Edge(color)
        local e = CreateFrame("Frame", nil, c)
        e:SetAllPoints(c)
        e:SetFrameLevel(c:GetFrameLevel() + 2)
        -- The lines live on a child so a pulse (Alpha animation) multiplies with the host's curve driven alpha.
        local pf = CreateFrame("Frame", nil, e)
        pf:SetAllPoints(e)
        e.pulseFrame = pf
        e.lines = {}
        if iron then
            local stroke = mats.IronStroke(pf, color, "OVERLAY", true)
            if stroke then
                e.lines[1] = stroke
                e.sliced = true
                return e
            end
        end
        local function Line(a, bpt, w, h)
            local t = pf:CreateTexture(nil, "OVERLAY")
            t:SetColorTexture(color[1], color[2], color[3], 1)
            t:SetPoint(a, pf, a, 0, 0)
            t:SetPoint(bpt, pf, bpt, 0, 0)
            if w then t:SetHeight(w * scale) else t:SetWidth(h * scale) end
            e.lines[#e.lines + 1] = t
        end
        Line("TOPLEFT", "TOPRIGHT", 1)
        Line("BOTTOMLEFT", "BOTTOMRIGHT", 1)
        Line("TOPLEFT", "BOTTOMLEFT", nil, 1)
        Line("TOPRIGHT", "BOTTOMRIGHT", nil, 1)
        return e
    end
    c.edge = Edge(COLOR_HEALTH)
    c.redEdge = Edge(COLOR_RED)
    c.redEdge:SetAlpha(0)
    -- Polish A: the level badge (a gold edged plate on the chip's corner) and the stance coloured edge.
    local PP = FS.PetPolish
    local badge = CreateFrame("Frame", nil, c)
    badge:SetFrameLevel(c:GetFrameLevel() + 4)
    local bgold = FS.Theme.COLOR_GOLD or { 1, 0.8235, 0.2471, 1 }
    local bfill = badge:CreateTexture(nil, "BACKGROUND")
    bfill:SetColorTexture(BADGE_FILL[1], BADGE_FILL[2], BADGE_FILL[3], 1)
    bfill:SetAllPoints(badge)
    for _, e in ipairs({ { "TOPLEFT", "TOPRIGHT", true }, { "BOTTOMLEFT", "BOTTOMRIGHT", true },
        { "TOPLEFT", "BOTTOMLEFT", false }, { "TOPRIGHT", "BOTTOMRIGHT", false } }) do
        local t = badge:CreateTexture(nil, "BORDER")
        t:SetColorTexture(bgold[1], bgold[2], bgold[3], 1)
        t:SetPoint(e[1], badge, e[1], 0, 0)
        t:SetPoint(e[2], badge, e[2], 0, 0)
        if e[3] then t:SetHeight(scale) else t:SetWidth(scale) end
    end
    badge.text = badge:CreateFontString(nil, "OVERLAY")
    ApplyMono(badge.text, ((PP and PP.BADGE_FONT) or 8) * scale, bgold)
    badge.text:SetPoint("CENTER", badge, "CENTER", 0, 0)
    badge:SetHeight(((PP and PP.BADGE_H) or 10) * scale)
    badge:SetWidth(((PP and PP.BADGE_MIN_W) or 11) * scale)
    badge:SetPoint("BOTTOMRIGHT", c, "BOTTOMRIGHT", scale, -scale)
    badge:Hide()
    c.badge = badge
    return c
end

-- Recolours the chip's normal edge (the stance colour under Polish A, else the health colour).
function SetChipEdgeColor(c, color)
    if not (c and c.edge and c.edge.lines) then return end
    for _, t in ipairs(c.edge.lines) do
        if c.edge.sliced then t:SetVertexColor(color[1], color[2], color[3], 1)
        else t:SetColorTexture(color[1], color[2], color[3], 1) end
    end
end

-- The chip's low health pulse (Polish A): an Alpha animation on the red edge's child, so it multiplies with the curve.
function SetChipPulse(c, on)
    if not (c and c.redEdge and c.redEdge.pulseFrame) then return end
    local pf = c.redEdge.pulseFrame
    if on and not c.pulseGroup then
        local group = pf:CreateAnimationGroup()
        group:SetLooping("BOUNCE")
        local a = group:CreateAnimation("Alpha")
        a:SetFromAlpha(LOW_PULSE_TOP)
        a:SetToAlpha(LOW_PULSE_FLOOR)
        a:SetDuration(LOW_PULSE_LEG)
        a:SetSmoothing("IN_OUT")
        c.pulseGroup = group
    end
    local group = c.pulseGroup
    if not group then return end
    if on then
        if not group:IsPlaying() then pcall(group.Play, group) end
    else
        pcall(group.Stop, group)
        pf:SetAlpha(1)
    end
end


-- Draws the pet's own face on the live chips (the layout's portrait chip and Polish A's). SetPortraitTexture is engine
-- drawn (no secret value passes through Lua); feature detected and pcall'd. Where the client has no such call, or the pet
-- is not there to draw, the chip wears a creature-family glyph (PetPolish.GlyphFor) instead.
local function PaintFace(c)
    if not (c and c:IsShown() and c.face) then return end
    local drawn = false
    if type(SetPortraitTexture) == "function" and UnitExists("pet") then
        c.face:SetTexCoord(0.12, 0.88, 0.12, 0.88)
        drawn = pcall(SetPortraitTexture, c.face, "pet")
    end
    local PP = FS.PetPolish
    if not drawn and PP and c == (block and block.pchip) then
        local family
        if type(UnitCreatureFamily) == "function" then
            local ok, f = pcall(UnitCreatureFamily, "pet")
            if ok and type(f) == "string" and not FS.IsSecret(f) then family = f end
        end
        local class
        if type(UnitClass) == "function" then
            local ok, _, token = pcall(UnitClass, "player")
            if ok and type(token) == "string" and not FS.IsSecret(token) then class = token end
        end
        c.face:SetTexCoord(0.08, 0.92, 0.08, 0.92)
        c.face:SetTexture(PP.GlyphFor(family, class))
    end
end

function UpdatePortrait()
    PaintFace(chip)
    PaintFace(block and block.pchip)
end
FS.PetFrame.UpdatePortrait = UpdatePortrait

-- Where the Pill layout hangs: under the player frame, a few design px down.
local PILL_GAP = 4
local LEFT_EDGE_INSET = 14   -- design px from the screen edge (the mockup's left anchor)
local FLOAT_FALLBACK = { x = -363, bottom = -444 }   -- Layout.lua's petcontainer seat (CENTER -363, -410, 68 high)

-- Seats the container for a layout (it is never docked): under the player frame when the layout says so and the frame
-- exists, else the player's dragged position, else the left screen edge when the layout says so, else the float seat's bottom centre, so a different height grows upward from
-- the same edge. Out of combat only (the container is protected).
local function SeatCustom(scale, anchorWant)
    local playerFrame = anchorWant == "player" and _G.ForeverSTUwavePlayerFrame or nil
    container:ClearAllPoints()
    if playerFrame then
        anchored = true
        container:SetPoint("TOPLEFT", playerFrame, "BOTTOMLEFT", 0, -PILL_GAP * scale)
    else
        anchored = false
        if not ApplySavedPosition() then
            if anchorWant == "left" then
                -- Vertical's default seat: the left screen edge, centred on the screen. A dragged position wins.
                container:SetPoint("LEFT", UIParent, "LEFT", LEFT_EDGE_INSET * scale, 0)
                FS.Layout._applied[container] = nil
                customSeated = true
                return
            end
            local seat = FS.Layout.petcontainer
            local x = type(seat) == "table" and seat.x or FLOAT_FALLBACK.x
            local bottom = type(seat) == "table" and (seat.y - seat.h / 2) or FLOAT_FALLBACK.bottom
            container:SetPoint("BOTTOM", UIParent, "CENTER", x * scale, bottom * scale)
        end
    end
    FS.Layout._applied[container] = nil   -- Layout.lua must not pull a layout back to the default seat
    customSeated = true
end

-- Everything a layout changed outside the slots, put back for today's panel: the cast slot and button slot shown, the
-- buttons in their one row, the portrait gone, the frame drawn, the red rail pulse off. Only the parts a layout touched.
local function LeaveCustom()
    if not customSeated then return end
    customSeated = false
    anchored = false
    if castSlot and not castSlot:IsShown() then castSlot:Show() end
    if barSlot and not barSlot:IsShown() then barSlot:Show() end
    if FS.PetActionBar and FS.PetActionBar.Layout then FS.PetActionBar.Layout(nil) end
    if chip then chip:Hide() end
    if chromeHidden and FS.PetDock and FS.PetDock.SetChromeShown then
        FS.PetDock.SetChromeShown(true)
        chromeHidden = false
    end
    if SetRailPulse then SetRailPulse(false) end
    FS.Layout.Apply(container, "petcontainer")
    ApplySavedPosition()
    if dragHandle then ApplyLockState() end
end

-- (Re)seats the container, the three slots and the status block from the current FS.Layout.Scale() and the style
-- plan, so their literal SetSize/gap values (scaled pixels, not automatic like a plain SetPoint offset) stay
-- correct across a UI Scale change or a style change. Called once at build time, from the OnRescale callback below
-- and from ApplyStyle (never in combat, see the file header). The container's size is OURS (its Layout entry is
-- noSize): the panel is as big as the plan says. barSlot, the parent of the secure buttons, anchors to the
-- container alone, so nothing else in the panel is held fixed by it.
local function ApplySlotGeometry(scale)
    if not (container and castSlot and barSlot and statusSlot) then return end

    local plan = LivePlan()
    local insetTop = plan.pad.t * scale
    local insetSide = plan.pad.l * scale
    local insetRight = plan.pad.r * scale
    local g = plan.custom

    if g then
        -- A pet bar layout (PetLayout.lua): every slot comes from the layout's rectangles. The container floats.
        container:SetSize(g.W * scale, g.H * scale)
        local st = g.status or g.vbars
        statusSlot:ClearAllPoints()
        statusSlot:SetPoint("TOPLEFT", container, "TOPLEFT", st.x * scale, -st.y * scale)
        statusSlot:SetSize(st.w * scale, st.h * scale)

        castSlot:ClearAllPoints()
        if g.cast then
            castSlot:SetPoint("TOPLEFT", container, "TOPLEFT", g.cast.x * scale, -g.cast.y * scale)
            castSlot:SetSize(g.cast.w * scale, g.cast.h * scale)
        end
        castSlot:SetShown(g.cast ~= nil)

        barSlot:ClearAllPoints()
        if g.grid then
            -- two anchors and a height, never an explicit width (today's slot is sized the same way)
            barSlot:SetPoint("TOPLEFT", container, "TOPLEFT", g.grid.x * scale, -g.grid.y * scale)
            barSlot:SetPoint("TOPRIGHT", container, "TOPLEFT", (g.grid.x + g.grid.w) * scale, -g.grid.y * scale)
            barSlot:SetHeight(g.grid.h * scale)
        end
        barSlot:SetShown(g.grid ~= nil)
        if FS.PetActionBar and FS.PetActionBar.Layout then
            FS.PetActionBar.Layout(g.grid and { cols = g.grid.cols, size = g.grid.btn, gap = g.grid.gap } or nil)
        end

        if g.chip then
            if not chip then
                chip = NewChip(container, scale, container:GetFrameLevel() + SLOT_LEVEL_OFFSET)
                lowBase[#lowBase + 1] = chip.edge
                lowRed[#lowRed + 1] = chip.redEdge
            end
            chip:ClearAllPoints()
            chip:SetPoint("TOPLEFT", container, "TOPLEFT", g.chip.x * scale, -g.chip.y * scale)
            chip:SetSize(g.chip.size * scale, g.chip.size * scale)
            chip:Show()
            UpdatePortrait()
            UpdatePolishA()
        elseif chip then
            chip:Hide()
        end

        local wantNoChrome = plan.layout.chrome == "none"
        if wantNoChrome ~= chromeHidden and FS.PetDock and FS.PetDock.SetChromeShown then
            FS.PetDock.SetChromeShown(not wantNoChrome)
            chromeHidden = wantNoChrome
        end
        if not docked then SeatCustom(scale, plan.layout.anchor) end
        customSeated = true
        if dragHandle then ApplyLockState() end   -- the Pill's seat under the player frame turns the drag off
        if block then
            SeatBlockGeometry(block, plan, scale)
            SeatBlockText(block, scale)
            if SetRailPulse then SetRailPulse(wantNoChrome) end
        end
        return
    end
    LeaveCustom()

    container:SetSize(plan.panelW * scale, plan.panelH * scale)

    -- Top row: the HP/mana block at the left, the cast slot at the right edge, same top.
    statusSlot:ClearAllPoints()
    statusSlot:SetPoint("TOPLEFT", container, "TOPLEFT", insetSide, -insetTop)
    statusSlot:SetSize(plan.w * scale, plan.block * scale)

    castSlot:ClearAllPoints()
    castSlot:SetPoint("TOPRIGHT", container, "TOPRIGHT", -insetRight, -insetTop)
    castSlot:SetSize(CAST_WIDTH * scale, TOP_HEIGHT * scale)

    -- Bottom row: the pet buttons under the top row, across the whole interior.
    local rowTop = (plan.pad.t + plan.top + ROW_GAP_TOP) * scale
    barSlot:ClearAllPoints()
    barSlot:SetPoint("TOPLEFT", container, "TOPLEFT", insetSide, -rowTop)
    barSlot:SetPoint("TOPRIGHT", container, "TOPRIGHT", -insetRight, -rowTop)
    barSlot:SetHeight(BAR_HEIGHT * scale)

    -- Status block: the rail sizes, the name row and every gap are literal scaled-pixel
    -- values, so they are re-seated here like the slots above. Absent while Build() runs this
    -- once BEFORE the status block exists.
    if block then
        SeatBlockGeometry(block, plan, scale)
        SeatBlockText(block, scale)
    end
end

-------------------------------------------------------------------------------
-- Drag + lock
-------------------------------------------------------------------------------

-- Persists the container's current anchor as a per-player override of the
-- design default (FS.Layout.petcontainer). Only point/relativePoint/x/y are
-- stored -- relativeTo is not, since ApplySavedPosition below always
-- re-anchors to UIParent, the same relativeTo every FS.Layout.Apply call
-- uses, so there's nothing to lose by not storing it.
local function SavePosition()
    local point, _, relativePoint, x, y = container:GetPoint()
    if not point then return end
    ForeverSTUwaveDB = ForeverSTUwaveDB or {}
    ForeverSTUwaveDB.petFrame = ForeverSTUwaveDB.petFrame or {}
    ForeverSTUwaveDB.petFrame.pos = { point = point, relativePoint = relativePoint, x = x, y = y }
end

-- Applied once at build time, BEFORE the container's first Show(), so a
-- saved drag position is never visibly preceded by the design default. A
-- drag position is a per-player override, so it wins over FS.Layout.Apply's
-- seat whenever one exists.
function ApplySavedPosition()
    local saved = type(ForeverSTUwaveDB) == "table" and ForeverSTUwaveDB.petFrame
    local pos = saved and saved.pos
    if not (pos and pos.point and pos.relativePoint) then return false end
    container:ClearAllPoints()
    container:SetPoint(pos.point, UIParent, pos.relativePoint, pos.x, pos.y)
    return true
end

-- Shared body for a rescale reconciliation, called from two places: the
-- OnRescale callback below (the immediate path, when not in combat) and
-- OnEvent's PLAYER_REGEN_ENABLED branch (the deferred path, when a rescale
-- landed mid-combat and had to wait -- see `pendingRescale` below).
local function ApplyRescale()
    if docked then
        -- The dock owns the anchor: Layout.lua's watcher does not know a docked container (SeatDocked
        -- drops it from its list), so the offset and the size follow the new scale from here.
        if FS.PetDock and FS.PetDock.Refresh then FS.PetDock.Refresh(true) end
        ApplySlotGeometry(FS.Layout.Scale())
        return
    end
    if container:IsShown() then
        FS.Layout.Apply(container, "petcontainer")
    end
    -- Layout.lua's own layoutWatcher already re-seated `container` to
    -- the design default via its `_applied` bookkeeping BEFORE this
    -- callback runs (see FS.Layout._applied in Layout.lua), regardless
    -- of shown state -- so any saved per-player drag position has to be
    -- re-asserted here too, unconditionally, or a UI_SCALE_CHANGED /
    -- DISPLAY_SIZE_CHANGED event silently discards it live (it would
    -- still be correct on disk, just not applied until the next
    -- /reload). Not gated on IsShown() for the same reason the stomp
    -- above isn't.
    ApplySavedPosition()
    -- Slot heights/gaps are literal scaled-pixel values, not
    -- automatic like a plain SetPoint offset, so they need their own
    -- recompute on every rescale regardless of shown state.
    ApplySlotGeometry(FS.Layout.Scale())
end

-- The only place dragHandle's EnableMouse is toggled. Gated on
-- InCombatLockdown per the file header's implicit-protection note (Phase 5
-- will make this container's Show()/Hide()/SetAttribute combat-restricted,
-- and EnableMouse on a child of an implicitly-protected frame is the same
-- restricted family) -- a toggle requested mid-combat (from SetLocked below,
-- called by the /fspet slash command) is deferred to PLAYER_REGEN_ENABLED
-- via `pendingLockApply` rather than silently dropped.
function ApplyLockState()
    if InCombatLockdown() then
        pendingLockApply = true
        return
    end
    pendingLockApply = false
    if dragHandle then
        dragHandle:EnableMouse(not locked and not docked and not anchored)
    end
end

local function SetLocked(value)
    locked = value and true or false
    ForeverSTUwaveDB = ForeverSTUwaveDB or {}
    ForeverSTUwaveDB.petFrame = ForeverSTUwaveDB.petFrame or {}
    ForeverSTUwaveDB.petFrame.locked = locked
    ApplyLockState()
    print(("|cff22e0ffForever STUwave|r: pet frame %s."):format(locked and "locked" or "unlocked"))
end

function FS.PetFrame.IsLocked()
    return locked
end

-- Restores the container to its design-default position (FS.Layout's own
-- "petcontainer" entry), clearing any saved per-player drag override. The
-- SetPoint FS.Layout.Apply performs is combat-restricted the moment barSlot's
-- secure pet-action buttons exist (Phase 5, same restricted family as
-- ApplyRescale/ApplyLockState above), so a reset requested mid-combat just
-- flags itself here and is re-applied for real once PLAYER_REGEN_ENABLED
-- fires, exactly like pendingLockApply/pendingRescale.
local function ApplyDefaultPosition()
    if InCombatLockdown() then
        pendingReset = true
        return
    end
    pendingReset = false
    -- Docked, the saved position is already cleared and the float seat is applied when the panel next
    -- floats (SeatFloat); re-seating now would pull it off the Console.
    if docked then return end
    FS.Layout.Apply(container, "petcontainer")
end

-- PetDock.lua's two seats (it decides, this file owns the container). Both run out of combat only:
-- the container is implicitly protected (it parents the secure pet buttons), so a SetPoint or SetSize
-- on it is blocked in combat; in combat they return false and change nothing, and PetDock asks again
-- at PLAYER_REGEN_ENABLED.
--
-- SeatDocked stands the panel on `anchor` (the Console chassis): its BOTTOMLEFT on the anchor's
-- TOPLEFT, `dx` UI units right. The container leaves Layout.lua's re-seat list, whose watcher would
-- otherwise pull it back to the float seat on every rescale (PetDock re-docks from the rescale
-- callback instead). Drag is off while docked; a saved drag position is left alone for when it floats.
function FS.PetFrame.SeatDocked(anchor, dx)
    if not (container and anchor) or InCombatLockdown() then return false end
    local seat = FS.Layout.petcontainer
    local scale = FS.Layout.Scale()
    container:ClearAllPoints()
    container:SetPoint("BOTTOMLEFT", anchor, "TOPLEFT", dx or 0, 0)
    local PL = FS.PetLayout
    local growW, growH = 0, 0
    if PL and PL.Grow then growW, growH = PL.Grow() end
    container:SetSize((seat.w + growW) * scale, (seat.h + growH) * scale)
    FS.Layout._applied[container] = nil
    docked = true
    ApplyLockState()
    -- The dock sets the size: the slots and the block go back to today's, whatever the style says.
    if FS.PetFrame.ReseatStyle then FS.PetFrame.ReseatStyle() end
    return true
end

-- SeatFloat puts the panel back at its float position (the layout seat, or the saved drag position
-- over it) and Layout.lua's re-seat list, and gives the drag handle back.
function FS.PetFrame.SeatFloat()
    if not container or InCombatLockdown() then return false end
    docked = false
    FS.Layout.Apply(container, "petcontainer")
    ApplySavedPosition()
    ApplyLockState()
    -- The layout entry is noSize: the style's size comes back with the float seat.
    if FS.PetFrame.ReseatStyle then FS.PetFrame.ReseatStyle() end
    return true
end

function FS.PetFrame.IsDocked()
    return docked
end

local function ResetPosition()
    ForeverSTUwaveDB = ForeverSTUwaveDB or {}
    ForeverSTUwaveDB.petFrame = ForeverSTUwaveDB.petFrame or {}
    ForeverSTUwaveDB.petFrame.pos = nil
    ApplyDefaultPosition()
    if pendingReset then
        print("|cff22e0ffForever STUwave|r: pet frame position reset queued; applies once combat ends.")
    else
        print("|cff22e0ffForever STUwave|r: pet frame position reset.")
    end
end

-- Mirrors ActionBars.lua's /fstaint idiom exactly: lowercase + strip
-- whitespace, dispatch on the recognized words, and print current state on
-- no/bad input rather than silently doing nothing.
SLASH_FSPET1 = "/fspet"
SlashCmdList["FSPET"] = function(msg)
    msg = (msg or ""):lower():gsub("%s", "")
    if not container then
        print("|cff22e0ffForever STUwave|r: the pet panel is not up (the Pet bar module is off, or it failed to build).")
        return
    end
    if msg == "lock" then
        SetLocked(true)
    elseif msg == "unlock" then
        SetLocked(false)
    elseif msg == "reset" then
        ResetPosition()
    else
        print("|cff22e0ffForever STUwave|r: /fspet lock | unlock | reset   (currently "
            .. "|cffff2e97" .. (locked and "locked" or "unlocked") .. "|r)")
    end
end

-- A SEPARATE insecure overlay frame rather than making `container` itself
-- draggable: `container` will parent secure buttons in Phase 5 and become
-- implicitly protected, and an insecure hit-region child stays simple to
-- reason about regardless of what protection level its parent ends up at.
-- No visible texture -- invisible hit-region only, per spec (no dashes).
local function BuildDragHandle()
    dragHandle = CreateFrame("Frame", nil, container)
    dragHandle:SetAllPoints(container)
    dragHandle:RegisterForDrag("LeftButton")

    -- StartMoving/StopMovingOrSizing are themselves restricted on an
    -- implicitly-protected frame (same family as Show/Hide/SetAttribute),
    -- so both handlers gate on InCombatLockdown too, not just the mouse
    -- being disabled -- belt and suspenders against a drag that started
    -- just before combat locked down.
    dragHandle:SetScript("OnDragStart", function()
        if InCombatLockdown() or locked then return end
        container:StartMoving()
    end)
    dragHandle:SetScript("OnDragStop", function()
        if InCombatLockdown() then return end
        container:StopMovingOrSizing()
        SavePosition()
    end)

    container:SetMovable(true)
    FS.PetFrame.dragHandle = dragHandle   -- for the harness
end

-------------------------------------------------------------------------------
-- Visibility state machine
-------------------------------------------------------------------------------

-- PetHasActionBar may not exist on this client; feature-detected exactly
-- like PetActionBar.lua's own HAS_PET_HAS_ACTION_BAR. C_ActionBar.HasPetActionButtons
-- is a second, less-established fallback tried only if the first is absent,
-- before defaulting to true-if-pet-exists like PetActionBar.lua does.
local HAS_PET_HAS_ACTION_BAR = type(PetHasActionBar) == "function"
local HAS_C_ACTIONBAR_PET_BUTTONS = type(C_ActionBar) == "table"
    and type(C_ActionBar.HasPetActionButtons) == "function"

local function HasPetBar()
    if HAS_PET_HAS_ACTION_BAR then
        local ok, has = pcall(PetHasActionBar)
        if ok then return has and true or false end
    end
    if HAS_C_ACTIONBAR_PET_BUTTONS then
        local ok, has = pcall(C_ActionBar.HasPetActionButtons)
        if ok then return has and true or false end
    end
    return true
end

-- UnitIsDead/UnitIsFeignDeath's secrecy on the "pet" unit token is
-- UNVERIFIED on this client. FS.IsSecret is checked FIRST, before either
-- value is boolean-tested, per Theme.lua's own secret-value guard contract.
-- If either read comes back secret, this does NOT treat the pet as dead from
-- that read -- it falls back to false (not dead) and leans on the
-- event-driven hide (PET_BAR_UPDATE fires when a pet's actionable state
-- changes, UNIT_FLAGS fires on unit state changes including death) instead
-- of a per-call truth-test on a possibly-secret value. This is a real
-- architectural constraint, not a stylistic choice: a wrong per-call
-- truth-test on a secret throws, an uncaught throw here would abort the
-- whole visibility gate every single caller depends on.
local function IsPetDead()
    local dead = UnitIsDead("pet")
    local feign = UnitIsFeignDeath("pet")
    if FS.IsSecret(dead) or FS.IsSecret(feign) then
        return false
    end
    return (dead and true or false) or (feign and true or false)
end

-- The Action bars hub (lane bars): with the hub off the pet bar is one of its pieces and can be set hidden there. Feature
-- detected; without it the bar is always its own, as before.
local function HubHidden()
    local layout = FS.BarLayout
    return layout ~= nil and type(layout.PieceMode) == "function" and layout.PieceMode("pet") == "hidden"
end

local function ShouldShow()
    if HubHidden() then return false end
    if not UnitExists("pet") then return false end
    if not HasPetBar() then return false end
    if IsPetDead() then return false end
    return true
end

-- The real show/hide driver, mirroring PetActionBar.lua's RequestBuild:
-- Show()/Hide() are combat-restricted the moment this container parents
-- secure buttons (Phase 5, not yet), so SetAlpha is the in-combat stand-in
-- (not itself combat-restricted), reconciled to a real Show()/Hide() on
-- PLAYER_REGEN_ENABLED. Every event handler below funnels into this one
-- gate -- Phases 4/5/6 (cast bar, action buttons, status text) hook into
-- this same gate rather than each re-deriving visibility.
-- The panel's opacity (Frame > Opacity): the whole panel, buttons included. SetAlpha is legal in combat.
-- Fade out of combat (Look > Fade when out of combat): the panel drops to the Faded opacity while neither you nor the pet
-- is fighting. Alpha only, so it is legal in combat; the fade never applies in combat, and a read that is secret counts as
-- a fight. Off by default: the factor is 1 and the alpha is the Opacity row's, as before.
local function FightOn()
    if InCombatLockdown() then return true end
    if type(UnitAffectingCombat) ~= "function" then return true end
    for _, unit in ipairs({ "player", "pet" }) do
        local ok, fighting = pcall(UnitAffectingCombat, unit)
        if not ok or FS.IsSecret(fighting) or fighting then return true end
    end
    return false
end

local function FadeFactor()
    local Config = FS.Config
    if not (Config and Config.Get("pet.fade") == true) then return 1 end
    if FightOn() then return 1 end
    local amount = Config.Get("pet.fadeAlpha")
    if type(amount) ~= "number" or amount ~= amount then amount = 30 end
    return math.max(10, math.min(90, amount)) / 100
end

local function PanelAlpha()
    return Bounded("alpha", 100, 0, 100) / 100 * FadeFactor()
end

local function Apply()
    if not container then return end
    local show = ShouldShow()

    if InCombatLockdown() then
        -- SetAlpha is the only call made on the container here. EnableMouse is blocked in combat too
        -- (ADDON_ACTION_BLOCKED on FSPetContainer:EnableMouse(), seen live): the container parents the
        -- secure pet buttons, so it is implicitly protected and the client refuses every restricted
        -- call on it, not only Show/Hide/SetPoint. The container needs no mouse of its own (it is
        -- switched off once at build), so the container itself swallows no world clicks while the
        -- panel waits at alpha 0 for PLAYER_REGEN_ENABLED, where the real Hide below ends it. Its
        -- children still take mouse at alpha 0: in float mode with the panel unlocked the drag handle
        -- (EnableMouse(true), see ApplyLockState) covers the rect, and the secure pet buttons are
        -- mouse-enabled at any alpha.
        container:SetAlpha(show and PanelAlpha() or 0)
        -- PetDock's gap patch in the Console's top line follows the panel by ALPHA, which is legal
        -- here, so a pet dying (or summoned) in combat closes (or reopens) the hole at once.
        if FS.PetDock and FS.PetDock.SetPetShown then FS.PetDock.SetPetShown(show) end
        return
    end

    container:SetAlpha(PanelAlpha())
    if show then
        container:Show()
    else
        container:Hide()
    end
    -- PetDock keeps the Console's top line whole while the panel is not there (a gap patch whose alpha
    -- tracks this answer; the combat branch above reports it too) and re-docks out of combat.
    if FS.PetDock and FS.PetDock.SetPetShown then FS.PetDock.SetPetShown(show) end
end

-------------------------------------------------------------------------------
-- Native pet-bar suppression
-------------------------------------------------------------------------------

-- PetFrame.lua is the SOLE owner of Blizzard pet bar suppression
-- (PetActionBar / PetActionButton1-10 / PetActionBarButtonContainer1-10);
-- PetActionBar.lua does not suppress anything. Uses DimBlizzardFrame rather
-- than Hide()+HookScript to avoid the Edit Mode taint (see
-- FrameHelpers.DimBlizzardFrame and CLAUDE.md's FrameHelpers entry).
local function SuppressBlizzardPetBar()
    if InCombatLockdown() then return end
    if _G.PetActionBar then
        FS.FrameHelpers.DimBlizzardFrame(_G.PetActionBar)
    end
    for i = 1, 10 do
        local button = _G["PetActionButton" .. i]
        if button and button.EnableMouse then
            button:EnableMouse(false)
        end
        local buttonContainer = _G["PetActionBarButtonContainer" .. i]
        if buttonContainer and buttonContainer.EnableMouse then
            buttonContainer:EnableMouse(false)
        end
    end
end

-------------------------------------------------------------------------------
-- Status readout (Phase 4)
-------------------------------------------------------------------------------

-- Name row, health rail and power rail (FrameHelpers.CreateLaserRail) built into
-- FS.PetFrame.statusSlot, the mockup's peStatusDc: a 9 high name row (name left, plain
-- muted "LV n" text right), then a 7 high health rail and a 7 high power rail, ROW_GAP
-- and RAIL_PAIR_GAP apart. NewBlock builds the structure; sizes and anchors are all seated by
-- ApplySlotGeometry (they are scaled pixels).
local function BuildStatus()
    block = NewBlock(statusSlot, FS.Layout.Scale())
    block.live = true
    healthBar, powerBar = block.healthBar, block.powerBar
    nameRow, nameText, levelText = block.nameRow, block.nameText, block.levelText
    happyDot = block.dot

    FS.PetFrame.healthBar = healthBar
    FS.PetFrame.powerBar = powerBar
    FS.PetFrame.nameRow = nameRow
    FS.PetFrame.nameText = nameText
    FS.PetFrame.levelText = levelText
    FS.PetFrame.happyDot = happyDot
end

-- UnitHealthMax("pet")/UnitPowerMax("pet") are SECRET on this client, exactly
-- like UnitHealth("pet")/UnitPower("pet") -- "pet" is a non-player unit, and
-- max is not exempt here despite being exempt for some other non-player
-- cases elsewhere in this addon. Confirmed in-game (2026-09-26): the prior
-- version of this function did `local max = UnitHealthMax("pet") or 0; if
-- max <= 0 then max = 1 end`, and the `<= 0` comparison threw "attempt to
-- compare local 'max' (a secret number value...)", aborting pet UI
-- construction entirely. SetMinMaxValues/SetValue both accept a secret
-- argument directly -- the sanctioned setter path this addon uses everywhere
-- a secret health/power value has to reach a StatusBar (see UnitFrames.lua's
-- UpdateHealthBar/UpdatePowerBar) -- so every value here goes straight from
-- the API call to the setter with NO intermediate `or`/comparison/arithmetic
-- of any kind: `or` boolean-tests its left operand, and `<=`/comparison also
-- throws, and both are illegal on a secret.
--
-- The same rule covers the printed numbers (option C prints both bars' "cur / max" text): the
-- two values go from the API into SetFormattedText, a sanctioned engine setter
-- (UnitFrames.lua does the identical write for the player frame), never through
-- tostring or arithmetic. It is pcall'd, and the first refusal latches the text off and
-- logs once, so a client that rejects a secret there degrades to bars with no numbers.
local valueTextBroken = false

-- kind is "health" or "power": the format row it follows (None, Percent, Number, Num + %) and, for the percent
-- forms, which engine read. FrameStyle writes the text through SetFormattedText only.
local function WriteValueText(bar, kind, cur, max)
    if valueTextBroken or not bar.text then return end
    if WritePolishValues(bar, kind, cur, max) then return end
    local ok
    if Style then
        local fmt = Setting(kind == "health" and "hpFmt" or "mpFmt", "number")
        ok = pcall(Style.WriteBarText, bar.text, fmt, "pet", kind, cur, max)
    else
        ok = pcall(bar.text.SetFormattedText, bar.text, "%d / %d", cur, max)
    end
    if ok then return end
    valueTextBroken = true
    healthBar.text:SetText("")
    powerBar.text:SetText("")
    if redHealthBar then redHealthBar.text:SetText("") end
    FS.LogDegradeOnce("petframe_value_text",
        "|cffff4488Forever STUwave|r: pet HP/mana numbers disabled, SetFormattedText rejected the value.")
end

-------------------------------------------------------------------------------
-- Low HP (step S7): a red name, a red HP rail and a red edge
-------------------------------------------------------------------------------

-- The mockup's low state (drawPet's dc branch): a red pulsing edge, a red name, a red HP rail.
-- Pet health is SECRET in combat, so Lua never computes cur/max for this. A Step curve (alpha 1
-- from 0 up to LOW_HP_FRACTION, 0 above) is evaluated engine-side by UnitHealthPercent and its
-- result goes straight to SetAlpha on the red layer: the red name, a red twin of the HP rail
-- (a second laser rail in COLOR_RED, fed the same SetMinMaxValues/SetValue) and the red edge
-- host. The INVERSE Step curve (a second UnitHealthPercent call, since a secret alpha cannot be
-- inverted in Lua) drives the normal name, the normal HP rail and any base edge frame, so low
-- reads red only and the two layers crossfade. The pulse is an Alpha AnimationGroup on a CHILD
-- of the edge host: a child's alpha multiplies its parent's, so the pulse never fights the
-- curve. Same pattern as PartyFrames' UpdateRowLowHealth and FrameHelpers.UpdateCaretFull: both
-- calls pcall'd, `type()` rather than a truth test on the possibly-secret result, and the first
-- failure latches (logged once, since LogDegradeOnce does not dedupe) so every later call takes
-- the fallback. SetAlpha taking the secret curve result is documented but not yet seen in game: the
-- 12.1.0 API docs mark Region:SetAlpha SecretArguments="AllowedWhenTainted" with the Alpha secret
-- aspect, and the latch above is the safety net if 16001 disagrees.
--
-- Fallback, with no curve API or after the latch: a plain cur / max compare, legal ONLY when
-- neither value is secret (IsSecret first); otherwise red stays 0 and the normal layer stays 1.
-- A dismissed or dead pet forces red to 0 without reading health at all (a corpse's 0% would
-- read as critically low).
--
-- Every frame here is a non-secure child (the secure pet buttons live under barSlot, not in
-- this layer), so the alpha writes are legal in combat; `container` itself is never touched.
-- PetDock owns the final edge art: FS.PetDock.AttachLowHealth hands this layer its red edge and
-- normal edge through SetLowHealthEdge. Only a PetFrame with no PetDock (petframe-harness runs it
-- alone), or one whose PetDock attached nothing, builds the fallback edge: a ring plus glow on the
-- container rect (EnsureLowHealthEdge), one level above the container and below the slots.
local UpdatePetLowHealth, BuildLowHealth, EnsureLowHealthEdge
do
    local HAS_STEP_CURVE_API = type(C_CurveUtil) == "table" and type(C_CurveUtil.CreateCurve) == "function"
        and type(Enum) == "table" and type(Enum.LuaCurveType) == "table"
        and Enum.LuaCurveType.Step ~= nil
    local HAS_UNIT_HEALTH_PERCENT = type(UnitHealthPercent) == "function"

    -- Alpha `from` up to the threshold, `to` above it.
    local function BuildCurve(from, to)
        local curve = C_CurveUtil.CreateCurve()
        curve:SetType(Enum.LuaCurveType.Step)
        curve:AddPoint(0, from)
        curve:AddPoint(LOW_HP_FRACTION + LOW_HP_EPSILON, to)
        return curve
    end

    local LOW_CURVE, BASE_CURVE
    local lowBroken = false
    local warnedLow = false
    if HAS_UNIT_HEALTH_PERCENT and HAS_STEP_CURVE_API then
        local ok, low = pcall(BuildCurve, 1, 0)
        local okBase, base = pcall(BuildCurve, 0, 1)
        if ok and okBase then
            LOW_CURVE, BASE_CURVE = low, base
        else
            lowBroken = true  -- logged by the first update, through the same latch
        end
    end

    local edgeHost       -- the frame whose alpha is the red curve (the red edge)
    local edgeBase = {}  -- extra frames on the inverse curve (a base edge), PetDock's
    local pulseGroup     -- the AnimationGroup EnsurePulse keeps playing

    local function SetAlphaTo(target, alpha)
        return pcall(target.SetAlpha, target, alpha)
    end

    -- `low` drives the red layer, `base` the normal one. False when any setter refused.
    local function ApplyLowAlpha(low, base)
        local ok = SetAlphaTo(redName, low)
        ok = SetAlphaTo(redHealthBar.shell, low) and ok
        ok = SetAlphaTo(edgeHost, low) and ok
        ok = SetAlphaTo(nameText, base) and ok
        ok = SetAlphaTo(healthBar.shell, base) and ok
        for i = 1, #edgeBase do
            ok = SetAlphaTo(edgeBase[i], base) and ok
        end
        -- vertical bars and the portrait edge (a layout's pieces): empty on today's panel
        for i = 1, #lowRed do ok = SetAlphaTo(lowRed[i], low) and ok end
        for i = 1, #lowBase do ok = SetAlphaTo(lowBase[i], base) and ok end
        return ok
    end

    -- The red health bar pulses by itself when the panel has no frame to carry the red edge (the layouts with Frame set
    -- to None): an Alpha animation on the red bar, a child of the curve driven shell, so the curve and the pulse
    -- multiply and never fight. Off (and the bar back to alpha 1) with a frame.
    local railPulses = {}
    local railWanted = false
    local function PulseTargets()
        local list = { redHealthBar }
        if block and block.v then list[#list + 1] = block.v.hpRed end
        return list
    end
    function SetRailPulse(on)
        railWanted = on == true
        for _, target in ipairs(PulseTargets()) do
            local group = railPulses[target]
            if on and not group then
                group = target:CreateAnimationGroup()
                group:SetLooping("BOUNCE")
                local a = group:CreateAnimation("Alpha")
                a:SetFromAlpha(LOW_PULSE_TOP)
                a:SetToAlpha(LOW_PULSE_FLOOR)
                a:SetDuration(LOW_PULSE_LEG)
                a:SetSmoothing("IN_OUT")
                railPulses[target] = group
            end
            if group then
                if on then
                    pcall(group.Play, group)
                else
                    pcall(group.Stop, group)
                    target:SetAlpha(1)
                end
            end
        end
    end

    -- A hidden panel may stop its AnimationGroups; replay the pulse whenever the layer updates
    -- (cheap: one IsPlaying read), so it is running whenever red can show.
    local function EnsurePulse()
        if pulseGroup and not pulseGroup:IsPlaying() then
            pcall(pulseGroup.Play, pulseGroup)
        end
        if railWanted then
            for _, group in pairs(railPulses) do
                if not group:IsPlaying() then pcall(group.Play, group) end
            end
        end
    end

    function UpdatePetLowHealth()
        if not (healthBar and redHealthBar and edgeHost) then return end

        -- Gone or dead: red 0, normal 1, no health read.
        if not UnitExists("pet") or IsPetDead() then
            ApplyLowAlpha(0, 1)
            return
        end
        EnsurePulse()

        if LOW_CURVE and not lowBroken then
            local ok, lowAlpha = pcall(UnitHealthPercent, "pet", false, LOW_CURVE)
            local okBase, baseAlpha = pcall(UnitHealthPercent, "pet", false, BASE_CURVE)
            if ok and okBase and type(lowAlpha) == "number" and type(baseAlpha) == "number"
                and ApplyLowAlpha(lowAlpha, baseAlpha) then
                return
            end
            lowBroken = true
        end
        if lowBroken and not warnedLow then
            warnedLow = true
            FS.LogDegradeOnce("petframe_lowhp_curve",
                "|cffff4488Forever STUwave|r: pet low-HP curve refused, falling back to a plain compare")
        end

        local cur, max = UnitHealth("pet"), UnitHealthMax("pet")
        local low = false  -- unknown (secret) health: red stays 0 and the normal layer stays 1
        if not FS.IsSecret(cur) and not FS.IsSecret(max) and type(cur) == "number"
            and type(max) == "number" and max > 0 then
            low = cur / max <= LOW_HP_FRACTION
        end
        ApplyLowAlpha(low and 1 or 0, low and 0 or 1)
    end

    local function IsAlphaFrame(frame)
        return type(frame) == "table" and type(frame.SetAlpha) == "function"
    end

    -- Hands the red edge (and the frames that fade with the inverse curve) to another owner,
    -- PetDock's final edge art. `edge` is any frame with SetAlpha; `base` is a list of such
    -- frames; `pulse` is an optional AnimationGroup kept playing. The previous edge goes to
    -- alpha 0 and hides, its base frames back to alpha 1, and the new targets are driven at
    -- once. Returns false and changes nothing for an edge that cannot take an alpha.
    function FS.PetFrame.SetLowHealthEdge(edge, base, pulse)
        if not IsAlphaFrame(edge) then return false end
        local oldEdge, oldBase, oldPulse = edgeHost, edgeBase, pulseGroup
        edgeHost, edgeBase, pulseGroup = edge, {}, nil
        for i = 1, #(base or {}) do
            if IsAlphaFrame(base[i]) then edgeBase[#edgeBase + 1] = base[i] end
        end
        if type(pulse) == "table" and type(pulse.Play) == "function" and type(pulse.IsPlaying) == "function" then
            pulseGroup = pulse
        end
        if oldPulse and oldPulse ~= pulseGroup then pcall(oldPulse.Stop, oldPulse) end
        if oldEdge and oldEdge ~= edge then
            pcall(oldEdge.SetAlpha, oldEdge, 0)
            pcall(oldEdge.Hide, oldEdge)
        end
        for i = 1, #oldBase do pcall(oldBase[i].SetAlpha, oldBase[i], 1) end
        FS.PetFrame.lowEdge = edge
        UpdatePetLowHealth()
        return true
    end

    -- Builds the red twin of the HP rail and the red name (the red edge comes from PetDock, or from
    -- EnsureLowHealthEdge). After BuildStatus (it reads statusSlot, nameRow and the normal rail);
    -- ApplySlotGeometry seats the twins afterwards.
    function BuildLowHealth()
        local scale = FS.Layout.Scale()

        redHealthBar = FS.FrameHelpers.CreateLaserRail(statusSlot, {
            coreHeight = RAIL_CORE_HEIGHT * scale,
            bloomSize = RAIL_BLOOM_SIZE * scale,
            sparkWidth = RAIL_SPARK_SIZE * scale,
            sparkHeight = RAIL_SPARK_SIZE * scale,
            color = COLOR_RED,
            styleText = function(fontString)
                ApplyFontGeneric(fontString, FONT_MONO, VALUE_FONT_SIZE * scale, nil, "OUTLINE")
            end,
        })
        redHealthBar.shell:SetAlpha(0)

        -- The red name: the same text as the name (it may be secret, so it goes straight
        -- through SetText and is never compared), same font and wrap guard, in COLOR_RED.
        redName = nameRow:CreateFontString(nil, "OVERLAY")
        redName:SetJustifyH("LEFT")
        ApplyFontGeneric(redName, FONT_MONO, NAME_FONT_SIZE * scale, COLOR_RED, "OUTLINE")
        redName:SetWordWrap(false)
        if redName.SetNonSpaceWrap then redName:SetNonSpaceWrap(false) end
        if redName.SetMaxLines then redName:SetMaxLines(1) end
        redName:SetJustifyV("MIDDLE")
        redName:SetAlpha(0)

        block.redName, block.redHealthBar = redName, redHealthBar
        FS.PetFrame.redName = redName
        FS.PetFrame.redHealthBar = redHealthBar
    end

    -- The fallback red edge: host (the curve alpha) > pulse child (the Alpha animation) > ring and
    -- glow. Built only when no edge has been attached (see the comment above this block), so a
    -- PetDock that attached its own never pays for a ring it would retire at once.
    function EnsureLowHealthEdge()
        if edgeHost then return end
        edgeHost = CreateFrame("Frame", nil, container)
        edgeHost:SetAllPoints(container)
        edgeHost:SetFrameLevel(container:GetFrameLevel() + 1)
        edgeHost:SetAlpha(0)
        local pulseFrame = CreateFrame("Frame", nil, edgeHost)
        pulseFrame:SetAllPoints(edgeHost)
        FS.Theme.SkinButton(pulseFrame, {
            chamfer = FS.Theme.SLICE_CUT_MARGIN,
            glowAlpha = LOW_EDGE_GLOW_ALPHA,
            borderColor = COLOR_RED,
        })
        pulseFrame.fsSkin.border.ring:SetVertexColor(COLOR_RED[1], COLOR_RED[2], COLOR_RED[3], 1)
        -- Shades' thinner glow (Theme.GlowScaled), as SkinButton's own glowAlpha above already takes it
        local edgeGlow = FS.Theme.GlowScaled and FS.Theme.GlowScaled(LOW_EDGE_GLOW_ALPHA) or LOW_EDGE_GLOW_ALPHA
        pulseFrame.fsSkin.glow:SetVertexColor(COLOR_RED[1], COLOR_RED[2], COLOR_RED[3], edgeGlow)
        local group = pulseFrame:CreateAnimationGroup()
        group:SetLooping("BOUNCE")
        local pulse = group:CreateAnimation("Alpha")
        pulse:SetFromAlpha(LOW_PULSE_TOP)
        pulse:SetToAlpha(LOW_PULSE_FLOOR)
        pulse:SetDuration(LOW_PULSE_LEG)
        pulse:SetSmoothing("IN_OUT")
        pulseGroup = group

        FS.PetFrame.lowEdge = edgeHost
        FS.PetFrame.lowEdgePulse = pulseFrame
    end
end

local function UpdateStatusHealth()
    if not healthBar then return end
    local cur, max = UnitHealth("pet"), UnitHealthMax("pet")
    healthBar:SetMinMaxValues(0, max)
    healthBar:SetValue(cur)
    WriteValueText(healthBar, "health", cur, max)
    -- The red twin gets the very same values (a secret straight to the setters, no compare).
    if redHealthBar then
        redHealthBar:SetMinMaxValues(0, max)
        redHealthBar:SetValue(cur)
        WriteValueText(redHealthBar, "health", cur, max)
    end
    -- the Vertical layout's bars (built only when a layout asks for them) get the same values
    local v = block and block.v
    if v then
        v.hp:SetMinMaxValues(0, max)
        v.hp:SetValue(cur)
        v.hpRed:SetMinMaxValues(0, max)
        v.hpRed:SetValue(cur)
        WriteValueText(v.hp, "health", cur, max)
    end
    UpdatePetLowHealth()
end

local function UpdateStatusPower()
    if not powerBar then return end
    local cur, max = UnitPower("pet"), UnitPowerMax("pet")
    powerBar:SetMinMaxValues(0, max)
    powerBar:SetValue(cur)
    WriteValueText(powerBar, "power", cur, max)
    -- Bloom and spark would sit as a stray dot at the left of an empty rail.
    FS.FrameHelpers.UpdatePowerHostEmpty(powerBar.fsRail.host, "pet")

    -- UnitPowerType is not secret, so the table lookup is legal.
    local color = POWER_COLORS[UnitPowerType("pet")] or COLOR_MANA
    FS.FrameHelpers.SetLaserRailColor(powerBar, color[1], color[2], color[3])
    local v = block and block.v
    if v then
        v.mp:SetMinMaxValues(0, max)
        v.mp:SetValue(cur)
        v.mp:SetStatusBarColor(color[1], color[2], color[3], 1)
    end
end

-- A nil (uncached) name is shown as blank rather than guessed at --
-- UNIT_NAME_UPDATE re-runs this once the client resolves it, same as
-- UnitFrames.lua's own name-fixup path. The name may be secret, and `n or ""`
-- boolean-tests it (illegal on a secret), so the secret test comes first and a
-- secret goes to SetText untouched.
local function UpdateStatusName()
    if not nameText then return end
    local n = UnitName("pet")
    if FS.IsSecret(n) then
        nameText:SetText(n)
        if redName then redName:SetText(n) end
    else
        nameText:SetText(n or "")
        if redName then redName:SetText(n or "") end
    end
end

-- Mirrors UnitFrames.lua's UpdateLevel text convention ("??" for an unknown
-- level), written as "LV n". A secret level is shown blank: it can't be compared or
-- formatted.
local function UpdateStatusLevel()
    if not levelText then return end
    local lvl = UnitLevel("pet")
    if FS.IsSecret(lvl) then
        levelText:SetText("")
        return
    end
    levelText:SetText((lvl and lvl > 0) and ("LV " .. tostring(lvl)) or "LV ??")
    if UpdatePolishA then UpdatePolishA() end
end

-- Polish A, live: the stance (read from the pet's slots 8 to 10), the family and stance text on the name row, the chips'
-- stance coloured edge and level badge, and the low health pulse on the chips. An unreadable (secret) slot keeps the last
-- stance. Reads are pcall'd; nothing here compares a secret.
local lastStance
local function ReadStance(PP)
    if type(GetPetActionInfo) ~= "function" or not UnitExists("pet") then return nil, false end
    local unreadable = false
    local found = PP.StanceFrom(function(slot)
        local ok, _, _, _, active = pcall(GetPetActionInfo, slot)
        if not ok or FS.IsSecret(active) then unreadable = true return nil end
        return active == true or active == 1
    end)
    return found, unreadable
end

local function PolishChip(c, pol, stance, level)
    if not (c and c:IsShown()) then return end
    local PP = FS.PetPolish
    local scale = FS.Layout.Scale()
    local size = (c:GetWidth() or 0) / scale
    local color = COLOR_HEALTH
    if pol.a.edge and stance then color = FS.Theme[stance.token] or COLOR_HEALTH end
    SetChipEdgeColor(c, color)
    SetChipPulse(c, pol.a.pulse == true)
    local badge = c.badge
    if badge then
        local show = pol.a.badge and size >= PP.BADGE_MIN_CHIP and level ~= nil
        badge:SetShown(show == true)
        if show then
            badge.text:SetText(tostring(level))
            badge:SetWidth(math.max(PP.BADGE_MIN_W, #tostring(level) * 5 + 4) * scale)
        end
    end
end

function UpdatePolishA()
    local PP = FS.PetPolish
    local b = block
    if not (PP and b) then return end
    local pol = b.pol or PP.Read()
    local stance, unreadable = ReadStance(PP)
    if unreadable and not stance then stance = lastStance else lastStance = stance end
    if b.typeFam then
        local fam = ""
        if UnitExists("pet") and type(UnitCreatureFamily) == "function" then
            local ok, f = pcall(UnitCreatureFamily, "pet")
            if ok and f ~= nil then
                if FS.IsSecret(f) then fam = f elseif type(f) == "string" then fam = f:upper() end
            end
        end
        b.typeFam:SetText(fam)
        b.typeStance:SetText(stance and stance.text or "")
        local c = stance and FS.Theme[stance.token] or COLOR_MUTED
        b.typeStance:SetTextColor(c[1], c[2], c[3], 1)
    end
    local level
    local lvl = UnitExists("pet") and UnitLevel("pet") or nil
    if lvl ~= nil and not FS.IsSecret(lvl) and type(lvl) == "number" and lvl > 0 then level = lvl end
    PolishChip(b.pchip, pol, stance, level)
    PolishChip(chip, pol, stance, level)
end
FS.PetFrame.UpdatePolishA = function() return UpdatePolishA() end

-- The happiness dot (Hunter tab, pet.happy): green happy, yellow content, red unhappy. The read is feature
-- detected and pcall'd, and only a plain 1 to 3 answer draws (a demon has no happiness, so it answers nothing);
-- anything else, or the switch off, hides the dot and the name takes its room back.
local HAPPY_COLORS = { [3] = { 0, 0.659, 0.110 }, [2] = { 1, 0.824, 0.247 }, [1] = { 1, 0.231, 0.306 } }
-- This client has it in C_PetInfo; the bare global is the older name.
local function HappinessReader()
    local info = C_PetInfo
    local fn = type(info) == "table" and info.GetPetHappiness or GetPetHappiness
    return type(fn) == "function" and fn or nil
end

local function UpdateHappiness()
    if not (block and happyDot) then return end
    local read = FS.Config and FS.Config.Get("pet.happy") == true and HappinessReader()
    local level
    if read then
        local ok, value = pcall(read)
        if ok and not FS.IsSecret(value) and HAPPY_COLORS[value] then level = value end
    end
    if level then
        local c = HAPPY_COLORS[level]
        happyDot:SetVertexColor(c[1], c[2], c[3], 1)
    end
    local on = level ~= nil
    if on == (happyDotOn == true) then return end
    happyDotOn = on
    block.dotOn = on
    SeatNameRow(block, FS.Layout.Scale())
end
FS.PetFrame.UpdateHappiness = UpdateHappiness
if FS.Config then FS.Config.OnChange("pet.happy", UpdateHappiness) end

local function RefreshStatus()
    UpdatePortrait()
    UpdatePolishA()
    UpdateHappiness()
    UpdateStatusHealth()
    UpdateStatusPower()
    UpdateStatusName()
    UpdateStatusLevel()
end

-- Everything the Pet bar page changes, applied to the live panel. The text, the looks, the opacity and the dock's fill
-- go at once, in combat too (frames of ours that nothing protected hangs from). A size change (width, rail heights,
-- the cast bar's room) moves the container and the button slot, which the client refuses in combat: it waits for
-- PLAYER_REGEN_ENABLED, like a rescale does. Safe to call any number of times.
function FS.PetFrame.ApplyStyle()
    if not (container and block) then return end
    local scale = FS.Layout.Scale()
    local inCombat = InCombatLockdown()
    -- The rails and the name row are plain children of the status slot (not an ancestor of a secure button), so their size
    -- is legal in combat; the slots and the container wait for the end of it.
    if inCombat then SeatBlockGeometry(block, LivePlan(), scale) end
    SeatBlockText(block, scale)
    UpdateStatusHealth()
    UpdateStatusPower()
    Apply()
    if FS.PetDock and FS.PetDock.SetFillAlpha then
        local stored = Style and Style.IsStored("pet", "bgAlpha")
        local value = stored and Bounded("bgAlpha", 47, 0, 100) / 100 or nil
        pcall(FS.PetDock.SetFillAlpha, value)
    end
    if inCombat then
        pendingStyle = true
        return
    end
    pendingStyle = false
    ApplySlotGeometry(scale)
    -- The layout may have crossed between today's shape (docked on the Console) and a floating one: the dock decides.
    local custom = FS.PetFrame.IsCustom()
    if custom ~= lastCustom then
        lastCustom = custom
        if FS.PetDock and FS.PetDock.Refresh then FS.PetDock.Refresh(true) end
    end
    UpdatePortrait()
    UpdatePolishA()
    UpdatePetLowHealth()
end
FS.PetFrame.ReseatStyle = function()
    if container and not InCombatLockdown() then ApplySlotGeometry(FS.Layout.Scale()) end
end

-- The pet unit can resolve a frame after UNIT_PET/PLAYER_ENTERING_WORLD
-- fires, so those two re-run RefreshStatus once more next frame.
local HAS_C_TIMER_AFTER = type(C_Timer) == "table" and type(C_Timer.After) == "function"

-------------------------------------------------------------------------------
-- Events
-------------------------------------------------------------------------------

-- UNIT_FLAGS is registered via SafeRegisterUnitEvent, so the handler still
-- explicitly guards unit == "pet" (defensive/explicit like this addon's
-- other unit-event handlers, even though RegisterUnitEvent already filters).
-- UNIT_PET is a plain RegisterEvent, NOT RegisterUnitEvent, because it fires
-- on the pet's OWNER token ("player"), not "pet" -- same as PetActionBar.lua
-- and UnitFrames.lua both already document for the identical event. Because
-- it fires on the owner token, other members' pets are ignored below.
local function OnEvent(_, event, unit)
    if event == "UNIT_PET" and unit ~= "player" then return end

    if event == "UNIT_HAPPINESS" then
        UpdateHappiness()
        return
    end

    if event == "UNIT_PORTRAIT_UPDATE" or event == "UNIT_MODEL_CHANGED" then
        if unit == "pet" then UpdatePortrait() end
        return
    end

    if event == "PLAYER_REGEN_DISABLED" then
        Apply()   -- the fade: alpha only
        return
    end

    if event == "UNIT_FLAGS" then
        if unit ~= "pet" then return end
        Apply()
        -- Death and revival arrive as flags; the low-HP layer reads the same gate.
        UpdatePetLowHealth()
        return
    end

    -- Status readout (Phase 4): each of these is registered via
    -- SafeRegisterUnitEvent("pet"), so the explicit unit guard below is
    -- defensive/explicit like UNIT_FLAGS' own guard above, even though
    -- RegisterUnitEvent already filters. These update VALUES only -- the
    -- container's own visibility gate (Apply(), below) is untouched by any
    -- of them, per this phase's own scope.
    if event == "UNIT_HEALTH" or event == "UNIT_MAXHEALTH" then
        if unit ~= "pet" then return end
        UpdateStatusHealth()
        return
    end

    if event == "UNIT_POWER_UPDATE" or event == "UNIT_MAXPOWER" or event == "UNIT_DISPLAYPOWER" then
        if unit ~= "pet" then return end
        UpdateStatusPower()
        return
    end

    if event == "UNIT_NAME_UPDATE" then
        if unit ~= "pet" then return end
        UpdateStatusName()
        return
    end

    if event == "UNIT_LEVEL" then
        if unit ~= "pet" then return end
        UpdateStatusLevel()
        return
    end

    if event == "PLAYER_REGEN_ENABLED" then
        -- Reconciles the real Show/Hide after combat, re-applies any
        -- drag-lock toggle that happened mid-combat, and re-runs native
        -- suppression in case SuppressBlizzardPetBar's own InCombatLockdown
        -- guard skipped it earlier.
        Apply()
        RefreshStatus()
        if pendingLockApply then
            ApplyLockState()
        end
        -- Reconciles a rescale that landed mid-combat and got deferred by
        -- the OnRescale callback above, same idiom as pendingLockApply.
        if pendingRescale then
            pendingRescale = false
            ApplyRescale()
        end
        -- Reconciles a size change from the style settings that landed mid-combat.
        if pendingStyle then
            FS.PetFrame.ApplyStyle()
        end
        -- Reconciles a /fspet reset that landed mid-combat and got deferred,
        -- same idiom as pendingLockApply/pendingRescale.
        if pendingReset then
            ApplyDefaultPosition()
        end
        SuppressBlizzardPetBar()
        return
    end

    -- PET_BAR_UPDATE / UNIT_PET / PLAYER_CONTROL_LOST / PLAYER_CONTROL_GAINED
    -- / PLAYER_ENTERING_WORLD / SPELLS_CHANGED: all re-evaluate the same gate,
    -- and re-read the status values too. A pet at full mana fires no
    -- UNIT_POWER_UPDATE and a summon fires no UNIT_LEVEL, so without this the
    -- power bar sits empty and the level reads "??" until something changes.
    Apply()
    RefreshStatus()
    if HAS_C_TIMER_AFTER and (event == "UNIT_PET" or event == "PLAYER_ENTERING_WORLD") then
        C_Timer.After(0, RefreshStatus)
    end
end

local function RegisterEvents()
    events = CreateFrame("Frame")
    for _, event in ipairs({
        "PET_BAR_UPDATE",
        "UNIT_PET",
        "UNIT_HAPPINESS",
        "PLAYER_CONTROL_LOST",
        "PLAYER_CONTROL_GAINED",
        "PLAYER_ENTERING_WORLD",
        "PLAYER_REGEN_ENABLED",
        "PLAYER_REGEN_DISABLED",
        "SPELLS_CHANGED",
    }) do
        pcall(events.RegisterEvent, events, event)
    end
    FS.FrameHelpers.SafeRegisterUnitEvent(events, "UNIT_FLAGS", "pet", function(ev, err)
        FS.LogDegradeOnce("petframe_unitflags",
            "|cffff4488Forever STUwave|r: failed to register " .. ev
                .. " for pet frame visibility (" .. tostring(err) .. ")")
    end)

    -- Status readout (Phase 4): registered on the SAME events frame as
    -- UNIT_FLAGS above, since OnEvent already dispatches by event name --
    -- no reason for a second frame/listener.
    for _, event in ipairs({
        "UNIT_HEALTH",
        "UNIT_MAXHEALTH",
        "UNIT_POWER_UPDATE",
        "UNIT_MAXPOWER",
        "UNIT_DISPLAYPOWER",
        "UNIT_NAME_UPDATE",
        "UNIT_LEVEL",
        "UNIT_PORTRAIT_UPDATE",
        "UNIT_MODEL_CHANGED",
    }) do
        FS.FrameHelpers.SafeRegisterUnitEvent(events, event, "pet", function(ev, err)
            FS.LogDegradeOnce("petframe_status_" .. ev,
                "|cffff4488Forever STUwave|r: failed to register " .. ev
                    .. " for pet status readout (" .. tostring(err) .. ")")
        end)
    end

    events:SetScript("OnEvent", OnEvent)
end

-------------------------------------------------------------------------------
-- Preview (the config window's Pet bar page)
-------------------------------------------------------------------------------

-- What the preview pets read: a hunter's pet (focus, brown rail, a happiness dot) and a demon (mana, blue rail,
-- casting Firebolt). Nothing is read from a unit.
local PREVIEW_PETS = {
    hunter = { name = "Falkor", level = 22, hp = { 208, 253 }, mp = { 70, 100 }, power = 2 },
    demon = { name = "Slimer", level = 22, hp = { 208, 253 }, mp = { 162, 253 }, power = 0 },
}

-- The panel on a still frame, drawn from the same plan and the same block code as the live one: the float chrome
-- (PetDock.NewPreviewChrome), the status block (NewBlock, SeatBlockGeometry, SeatBlockText), the cast plate
-- (PetCastBar.lua's NewPreview) and ten button plates. Returns { frame, Restyle, parts }; Restyle reads the settings
-- again (Style.override included, for the row the pointer is on) and takes no unit.
function FS.PetFrame.NewStylePreview(parent)
    local Theme = FS.Theme
    local frame = CreateFrame("Frame", nil, parent)
    local panel = CreateFrame("Frame", nil, frame)
    panel:SetAllPoints(frame)
    local parts = { panel = panel, buttons = {}, pips = {}, lines = {} }
    -- The chrome is PetDock.lua's (it loads after this file, so it is read now); without it the preview has no panel art.
    local dock = FS.PetDock
    if dock and dock.NewPreviewChrome then
        local chrome = dock.NewPreviewChrome(panel)
        parts.outline, parts.fill = chrome.outline, chrome.fill
    end
    parts.status = CreateFrame("Frame", nil, panel)
    parts.block = NewBlock(parts.status, 1)
    local castMaker = FS.PetCastBar and FS.PetCastBar.NewPreview
    parts.cast = castMaker and castMaker(panel) or nil
    for i = 1, 10 do
        local button = CreateFrame("Frame", nil, panel)
        button:SetSize(BAR_HEIGHT, BAR_HEIGHT)
        if dock and dock.NewPreviewPlate then dock.NewPreviewPlate(button) end
        parts.buttons[i] = button
    end

    local function Restyle()
        local Config = FS.Config
        local kind = (Config and Config.Get("pet.previewKind") == "demon") and "demon" or "hunter"
        local sample = PREVIEW_PETS[kind]
        local hunter = kind == "hunter"
        local plan = FS.PetFrame.Plan(docked, hunter)
        local b = parts.block

        frame:SetSize(plan.panelW, plan.panelH)
        frame:SetAlpha(Bounded("alpha", 100, 0, 100) / 100)
        local fillAlpha = Theme.COLOR_HUD_SCRIM[4]
        if Style and Style.IsStored("pet", "bgAlpha") then fillAlpha = Bounded("bgAlpha", 47, 0, 100) / 100 end
        if parts.fill then
            parts.fill:SetVertexColor(Theme.COLOR_HUD_SCRIM[1], Theme.COLOR_HUD_SCRIM[2], Theme.COLOR_HUD_SCRIM[3], fillAlpha)
        end

        local g = plan.custom
        if g then
            -- a pet bar layout: the same rectangles the live panel is seated from
            local st = g.status or g.vbars
            frame:SetSize(g.W, g.H)
            parts.status:ClearAllPoints()
            parts.status:SetPoint("TOPLEFT", panel, "TOPLEFT", st.x, -st.y)
            parts.status:SetSize(st.w, st.h)
            parts.wasCustom = true
            local framed = plan.layout.chrome ~= "none"
            if parts.outline then parts.outline:SetShown(framed) end
            if parts.fill then parts.fill:SetShown(framed) end
            if g.chip then
                if not parts.chip then
                    parts.chip = NewChip(panel, 1, nil)
                end
                parts.chip:ClearAllPoints()
                parts.chip:SetPoint("TOPLEFT", panel, "TOPLEFT", g.chip.x, -g.chip.y)
                parts.chip:SetSize(g.chip.size, g.chip.size)
                parts.chip.face:SetTexture(hunter and "Interface\\Icons\\Ability_Hunter_BeastCall"
                    or "Interface\\Icons\\Spell_Shadow_SummonImp")
                parts.chip:Show()
            elseif parts.chip then
                parts.chip:Hide()
            end
        else
            if parts.wasCustom then
                parts.wasCustom = false
                if parts.outline then parts.outline:Show() end
                if parts.fill then parts.fill:Show() end
                if parts.chip then parts.chip:Hide() end
                if b.vertical then LeaveVertical(b) end
                for _, button in ipairs(parts.buttons) do
                    button:SetSize(BAR_HEIGHT, BAR_HEIGHT)
                    button:Show()
                end
            end
            parts.status:ClearAllPoints()
            parts.status:SetPoint("TOPLEFT", panel, "TOPLEFT", plan.pad.l, -plan.pad.t)
            parts.status:SetSize(plan.w, plan.block)
        end
        b.dotOn = hunter and Config ~= nil and Config.Get("pet.happy") == true
        SeatBlockGeometry(b, plan, 1)
        SeatBlockText(b, 1)
        if b.dotOn then
            local c = HAPPY_COLORS[3]
            b.dot:SetVertexColor(c[1], c[2], c[3], 1)
        end

        b.nameText:SetText(sample.name)
        b.levelText:SetText("LV " .. sample.level)
        local function Fill(bar, values, suffix, kind)
            bar:SetMinMaxValues(0, values[2])
            bar:SetValue(values[1])
            local fmt = Setting(suffix, "number")
            -- The live frame keeps the number where the client has no percent read; so does the preview.
            if Style and (fmt == "percent" or fmt == "both") and not Style.PercentAvailable(kind) then fmt = "number" end
            local text = Style and Style.TextFor(fmt, values[1], values[2]) or ("%d / %d"):format(values[1], values[2])
            bar.text:SetText(text)
            bar.text:SetShown(fmt ~= "none")
        end
        Fill(b.healthBar, sample.hp, "hpFmt", "health")
        Fill(b.powerBar, sample.mp, "mpFmt", "power")
        -- Polish A and B on the still frame: the family and stance, the chips, the health number and percent.
        if b.pol then
            local PP = FS.PetPolish
            b.typeFam:SetText(hunter and "WOLF" or "IMP")
            local stance = PP.STANCES[3]
            b.typeStance:SetText(stance.text)
            local sc = FS.Theme[stance.token]
            b.typeStance:SetTextColor(sc[1], sc[2], sc[3], 1)
            local glyph = hunter and PP.CLASS_ICONS.HUNTER or PP.FAMILY_ICONS.Imp
            if b.pchip then b.pchip.face:SetTexCoord(0.08, 0.92, 0.08, 0.92); b.pchip.face:SetTexture(glyph) end
            PolishChip(b.pchip, b.pol, stance, sample.level)
            PolishChip(parts.chip, b.pol, stance, sample.level)
            local v = b.healthBar.polishVitals
            if v and (b.vitalsNum or b.vitalsPct) then
                b.healthBar.text:Hide()
                v.num:SetText(tostring(sample.hp[1]))
                v.max:SetText(" / " .. sample.hp[2])
                v.pct:SetText(("%d%%"):format(math.floor(sample.hp[1] / sample.hp[2] * 100 + 0.5)))
            end
            if b.thinText then b.powerBar.text:Hide() end
        end
        local tint = POWER_COLORS[sample.power] or COLOR_MANA
        FS.FrameHelpers.SetLaserRailColor(b.powerBar, tint[1], tint[2], tint[3])
        if b.v then
            Fill(b.v.hp, sample.hp, "hpFmt", "health")
            b.v.hpRed.shell:SetAlpha(0)
            b.v.mp:SetMinMaxValues(0, sample.mp[2])
            b.v.mp:SetValue(sample.mp[1])
            b.v.mp:SetStatusBarColor(tint[1], tint[2], tint[3], 1)
        end

        if parts.cast then
            local cast = parts.cast
            cast.frame:ClearAllPoints()
            if g then
                if g.cast then cast.frame:SetPoint("TOPLEFT", panel, "TOPLEFT", g.cast.x, -g.cast.y) end
            else
                cast.frame:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -plan.pad.r, -plan.pad.t)
            end
            cast.frame:SetShown((g and g.cast ~= nil) or (not g and not CastGone(hunter)))
            cast.Restyle({
                casting = not hunter,
                icon = Config == nil or Config.Get("pet.castIcon") ~= false,
                name = Config == nil or Config.Get("pet.castName") ~= false,
                timer = Config == nil or Config.Get("pet.castTimer") ~= false,
            })
        end

        local rowTop = plan.pad.t + plan.top + ROW_GAP_TOP
        local prow = (not g) and b.pol and FS.PetPolish.Row(b.pol.d) or nil
        if prow and prow.size == 30 and prow.gap == 4 and #prow.lines == 0 then prow = nil end
        for i, button in ipairs(parts.buttons) do
            button:ClearAllPoints()
            if not g and not prow then button:SetSize(BAR_HEIGHT, BAR_HEIGHT); button:Show() end
            if g then
                local grid = g.grid
                button:SetShown(grid ~= nil)
                if grid then
                    local col, row = (i - 1) % grid.cols, math.floor((i - 1) / grid.cols)
                    button:SetSize(grid.btn, grid.btn)
                    button:SetPoint("TOPLEFT", panel, "TOPLEFT", grid.x + col * (grid.btn + grid.gap),
                        -(grid.y + row * (grid.btn + grid.gap)))
                end
            elseif prow then
                -- Polish D: 28 px buttons in groups, empty slots (the live bar's 5 to 7) collapsed to pips
                local empty = b.pol.d.pips and i >= 5 and i <= 7
                button:SetSize(prow.size, prow.size)
                button:SetPoint("TOPLEFT", panel, "TOPLEFT", plan.pad.l + prow.xs[i], -(rowTop + prow.y))
                button:SetShown(not empty)
                if not parts.pips[i] then parts.pips[i] = panel:CreateTexture(nil, "ARTWORK") end
                local pip = parts.pips[i]
                local c = FS.Theme.COLOR_BORDER
                pip:SetColorTexture(c[1], c[2], c[3], 0.6)
                pip:ClearAllPoints()
                pip:SetPoint("CENTER", panel, "TOPLEFT", plan.pad.l + prow.xs[i] + prow.size / 2, -(rowTop + prow.y + prow.size / 2))
                pip:SetSize(FS.PetPolish.PIP, FS.PetPolish.PIP)
                pip:SetShown(empty == true)
            else
                button:SetPoint("TOPLEFT", panel, "TOPLEFT", plan.pad.l + (i - 1) * (BAR_HEIGHT + GAP), -rowTop)
            end
        end
        if not g then
            for k = 1, math.max(#parts.lines, prow and #prow.lines or 0) do
                local tex = parts.lines[k]
                if not tex then
                    tex = panel:CreateTexture(nil, "ARTWORK")
                    local c = FS.Theme.COLOR_BORDER
                    tex:SetColorTexture(c[1], c[2], c[3], 1)
                    parts.lines[k] = tex
                end
                if prow and prow.lines[k] then
                    tex:ClearAllPoints()
                    tex:SetPoint("TOPLEFT", panel, "TOPLEFT", plan.pad.l + prow.lines[k], -(rowTop + prow.y + 3))
                    tex:SetSize(1, prow.size - 6)
                    tex:Show()
                else
                    tex:Hide()
                end
            end
            if not prow then for _, pip in pairs(parts.pips) do pip:Hide() end end
        end
    end
    return { frame = frame, Restyle = Restyle, parts = parts }
end

-------------------------------------------------------------------------------
-- Assembly
-------------------------------------------------------------------------------

local function Build()
    container = CreateFrame("Frame", "FSPetContainer", UIParent)
    FS.Layout.Apply(container, "petcontainer")
    container:Hide()
    -- No mouse of its own, ever: it has no OnEnter or tooltip, the drag handle and the secure pet
    -- buttons (its children) take their own mouse, and EnableMouse is blocked on it in combat, so a
    -- container left mouse-enabled by its last out-of-combat Apply would swallow clicks while
    -- invisible. Only the container is mouse-off: the unlocked float drag handle and the secure pet
    -- buttons still take mouse at alpha 0.
    container:EnableMouse(false)

    -- Per-player drag override, if any, applied before the first Show().
    ApplySavedPosition()

    -- The panel chrome (outline, scrim fill, halo, the red edge twin) is PetDock.lua's. It loads
    -- after this file, so it is read at call time; its children draw below every slot.
    if FS.PetDock then FS.PetDock.Build(container) end

    -- Plain CreateFrame, no chrome/backdrop -- Phases 4/5/6 own their own
    -- slot visuals.
    castSlot = CreateFrame("Frame", nil, container)
    barSlot = CreateFrame("Frame", nil, container)
    statusSlot = CreateFrame("Frame", nil, container)
    -- Strictly above every chrome frame (SLOT_LEVEL_OFFSET); set before any child exists, so each
    -- slot's children (the rails, the cast bar, the secure pet buttons) follow it up.
    local slotLevel = container:GetFrameLevel() + SLOT_LEVEL_OFFSET
    castSlot:SetFrameLevel(slotLevel)
    barSlot:SetFrameLevel(slotLevel)
    statusSlot:SetFrameLevel(slotLevel)
    ApplySlotGeometry(FS.Layout.Scale())

    -- Runtime table fields, not file-scope locals: a later phase's module
    -- reads FS.PetFrame.barSlot etc. directly off the table at call time,
    -- never captures it into its own file-scope local -- this file loads
    -- before PetActionBar.lua per the .toc, but a future phase's module
    -- might load in any order relative to files that aren't this one, so
    -- table-field access is this addon's established safe cross-file
    -- contract (see CLAUDE.md's "Multi-file feature sharing" pattern note).
    FS.PetFrame.container = container
    FS.PetFrame.castSlot = castSlot
    FS.PetFrame.barSlot = barSlot
    FS.PetFrame.statusSlot = statusSlot

    -- Builds the name row, level text and health/power rails into statusSlot, then
    -- seats them: the first ApplySlotGeometry pass above ran before they existed, so
    -- it only placed the slots. Before BuildDragHandle (order between the two doesn't
    -- matter functionally, grouped with the other slot-content construction).
    BuildStatus()
    BuildLowHealth()
    -- The low-HP layer now exists: PetDock hands it its own red edge and normal edge
    -- (SetLowHealthEdge). With no PetDock, or one that attached nothing, the default ring is built.
    if FS.PetDock then FS.PetDock.AttachLowHealth() end
    EnsureLowHealthEdge()
    ApplySlotGeometry(FS.Layout.Scale())

    BuildDragHandle()

    -- The Pet bar page: every bars.pet.* setting and the cast bar's room rewrite the panel as they change.
    if Style then Style.OnChange("pet", function() FS.PetFrame.ApplyStyle() end) end
    if FS.Config then
        local keys = { "pet.cast", "pet.castShow", "pet.castFree" }
        local PL = FS.PetLayout
        if PL then
            for _, key in ipairs(PL.OwnKeys()) do
                if key:sub(1, 5) ~= "bars." then keys[#keys + 1] = key end   -- bars.pet.* come through Style.OnChange
            end
        end
        local PP = FS.PetPolish
        if PP then
            for _, key in ipairs(PP.OwnKeys()) do keys[#keys + 1] = key end
        end
        for _, key in ipairs(keys) do
            FS.Config.OnChange(key, function() FS.PetFrame.ApplyStyle() end)
        end
    end

    if FS.Config then
        FS.Config.OnChange("actionbars.piece.pet", function() Apply() end)
        FS.Config.OnChange("actionbars.hub", function() Apply() end)   -- the pet piece only counts with the hub off
    end

    lastCustom = FS.PetFrame.IsCustom()
    local saved = type(ForeverSTUwaveDB) == "table" and ForeverSTUwaveDB.petFrame
    locked = (saved and saved.locked) and true or false
    ApplyLockState()

    if FS.Layout.OnRescale then
        FS.Layout.OnRescale(function()
            -- Per the file header's implicit-protection note: once barSlot
            -- parents secure buttons (Phase 5), `container` becomes
            -- implicitly protected and ApplyRescale's SetPoint/SetHeight
            -- calls become combat-restricted. Rather than let a mid-combat
            -- UI_SCALE_CHANGED / DISPLAY_SIZE_CHANGED throw ADDON_ACTION_BLOCKED,
            -- defer to PLAYER_REGEN_ENABLED like ApplyLockState does above --
            -- nothing secure is parented here yet, but this file is built
            -- combat-safe from day one throughout.
            if InCombatLockdown() then
                pendingRescale = true
                return
            end
            ApplyRescale()
        end)
    end

    RegisterEvents()
    SuppressBlizzardPetBar()
    Apply()
    -- Populates the status readout once at build time, so a pet that
    -- already exists at login shows correct values immediately rather than
    -- waiting on the first UNIT_HEALTH/UNIT_POWER_UPDATE/etc. event.
    RefreshStatus()
    if FS.ModuleSwitch then FS.ModuleSwitch.MarkBuilt("m.pet") end
end

-- Mirrors PetActionBar.lua's Apply(): a construction-time failure degrades
-- gracefully with no pet UI container built, rather than surfacing as an
-- uncaught addon error at PLAYER_LOGIN/PLAYER_REGEN_ENABLED.
local function Init()
    local ok, err = pcall(Build)
    if not ok then
        print("|cff22e0ffForever STUwave|r: pet frame failed to build ("
            .. tostring(err) .. "); pet UI container not created.")
    end
end

-- Deferred to PLAYER_LOGIN with an InCombatLockdown fallback to
-- PLAYER_REGEN_ENABLED, mirroring ActionBars.lua/PetActionBar.lua's loader.
local loader = CreateFrame("Frame")
loader:RegisterEvent("PLAYER_LOGIN")
loader:SetScript("OnEvent", function(self)
    self:UnregisterEvent("PLAYER_LOGIN")
    -- Module power (m.pet): off, no pet panel is built and the stock pet bar is never hidden. The pet cast bar and the pet
    -- action bar stand on the panel's slots, so their own loaders read the same switch.
    local MS = FS.ModuleSwitch
    if MS and not MS.On("m.pet") then return end
    if InCombatLockdown() then
        self:RegisterEvent("PLAYER_REGEN_ENABLED")
        self:SetScript("OnEvent", function(inner)
            inner:UnregisterEvent("PLAYER_REGEN_ENABLED")
            Init()
        end)
        return
    end
    Init()
end)
