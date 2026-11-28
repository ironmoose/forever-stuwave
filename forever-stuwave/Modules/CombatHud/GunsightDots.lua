-- Forever STUwave: Gunsight Target debuffs modules, Horizontal ("debuffsH") and Vertical ("debuffsV").
-- Both draw FS.TargetDebuffs inside one target side area (the design mockup,
-- dotsH and dotsV): rows of icon, time and drain bar, or the 0 to 30 s axis compressed to 112 px with a chip per debuff.
-- gunsightdots-harness.py parses the mockup for the numbers below, so a mockup edit fails there instead of drifting.
--
-- A DEBUFF THAT HAS RUN OUT HAS NO ROW (player, 2026-10-20, for every class; the dim "--" recast row the design once
-- drew for a Priest or Warlock DoT that was not on the target is gone): Gather skips an entry whose expiry has passed and
-- the rows below it close up.
--
-- FALLEN-OFF REMINDER (player, 2026-10-21, "Keep fallen-off debuffs as a reapply reminder", on by default): while the
-- option is on, the fight is on and the target takes DoTs, a debuff of yours that runs out keeps its row or chip as a
-- reminder: the icon, a red outline (Theme.COLOR_RED), no time, no stack count and an empty bar track (the chip rests at
-- 0 on the axis). A reapply brings the normal row back with the apply flash. The reminder is gone with a target change
-- (the epoch), a dead or unattackable target, the end of combat, or the option switched off. m.fallen holds the entries
-- (name -> entry, whole and read only) that ran out, so a reminder outlives the service dropping the entry, as a
-- snapshot or the Hud does; the entries that are still listed are picked up again from the list. Reminders only fill
-- rows the live debuffs leave free. Only a plain expiry that has passed ever makes one; a secret one is not compared.
--
-- MOTION: one OnUpdate per module, installed only while a row is live, places everything from expires - GetTime()
-- and allocates nothing. The service pushes nothing at an expiry, so a row that runs out makes the module re-read the
-- list it last got, which leaves the expired entry out (or turns it into a reminder).
--
-- TIME TEXT: the font is monospaced, so the column from the text's left edge to the bar holds three characters: "13s",
-- "2.4" and "2m" all stop short of the bar. A fourth ("2.4s") ran into it, so the tenths read without the "s".
--
-- CHIP: a dark plate, the icon seated inside the cut by FrameHelpers.SeatAuraTile, the cut ring over it (violet,
-- amber inside the 3 s band), and a white pop for 0.35 s when the debuff is (re)applied. Masks do not clip on this
-- client, so the icon is inset like every other tile. The target gate belongs to GunsightAreas, not to this file.
--
-- SAMPLE (the config window, Dots.SAMPLE and the spec's `preview`): hovering the Upper or Lower area row in /fsconfig
-- with nothing of yours on the target would outline an empty box, so GunsightAreas.Preview asks the module in that area
-- to stand a made up list in for the real one. The list goes through the same Update as a real push (so the rows, bars,
-- amber band, stack text, apply pop and the reapply reminder are the real drawing), generic debuffs with a generic icon
-- each, re-cast when one is about to run out so the rows keep moving for as long as the row is pointed at. The real list
-- is kept and drawn again when the sample ends (hover over, the HUD hidden, a fight starting) or the moment it has a row
-- of its own. Out of combat only, and nothing of the target or the data service is touched.

local _, FS = ...

local Gunsight = FS.Gunsight
if not (Gunsight and Gunsight.G and Gunsight.ui and Gunsight.Point) then return end

FS.GunsightDots = FS.GunsightDots or {}
local Dots = FS.GunsightDots

local G = Gunsight.G
local ui, Point = Gunsight.ui, Gunsight.Point
local CX, CY = G.CX, G.CY

-------------------------------------------------------------------------------
-- Constants (mockup names in the comments; gunsightdots-harness.py re-reads them from the v7 mockup)
-------------------------------------------------------------------------------

local function Bind(t, token)
    local T = FS.Theme
    if T and type(T.bound) == "table" and type(T.Bind) == "function" then return T.Bind(t, token) end
    return t
end
-- violet and the pink tick are the line and health tokens for a picked theme (rgb written in place at the swap)
local K = {
    violet = Bind({ 168 / 255, 85 / 255, 247 / 255 }, "COLOR_BORDER"),    -- #a855f7
    pink = Bind({ 1, 0.18, 0.59 }, "COLOR_HEALTH"),
    amber = { 255 / 255, 182 / 255, 72 / 255 },     -- #ffb648
    fg = { 233 / 255, 226 / 255, 255 / 255 },       -- #e9e2ff
    white = { 243 / 255, 251 / 255, 255 / 255 },    -- #f3fbff
}

-- Shared by both views. The default rect is the upper area, used until seat() hands over the real one.
local D = {
    MAX_S = 30,                -- the vertical axis runs 0 to 30 s (the H drain bar is scaled on each debuff's own length)
    BAND_S = 3,                -- amber at 3 s or less
    POP_S = 0.35, POP_A = 0.8, -- pop: 0.35 s, white at .8 fading out
    COLORS = K,
    RECT = { x = 1213, y = 500, w = 202, h = 128 },
}

-- Horizontal rows (dotsH). Offsets are from the area rect; the upper area starts its rows 8 px down, the lower 2 px up.
local H = {
    PITCH = 24.4,                       -- PITCH = (TBOT - TOP) / 10
    MAX_ROWS = 5,
    TOP_UPPER = 8, TOP_LOWER = -2,      -- TOP - 500, HZ - 632
    CHIP = 20, CHIP_DX = 7,             -- chipIcon(1220, cy - 10, 20)
    TIME_DX = 33, TIME_SIZE = 13,       -- txt(1246, cy + 4.5, ..., 13)
    TENTHS_S = 3,                       -- d.rem < 3 shows tenths
    BAR_DX = 61, BAR_W = 52, BAR_H = 4, -- rect(1274, cy - 2, 52, 4)
    BAR_BG_A = 0.2,
    STACK_DX = 119, STACK_SIZE = 11,    -- txt(1332, cy + 4, 'x' + n, 11)
    SEP_W = 131, SEP_A = 0.12, SEP_HZ_A = 0.55,   -- line(1213, ty, 1344, ty)
    TICK_DX = -9, TICK_A = 0.45,        -- line(1204, ty, 1213, ty)
}

-- Vertical axis (dotsV): the DoT time axis compressed into one area, 3.7 px a second.
local V = {
    LANES = 4,
    AXT_DY = 4, AXB_DY = 116,           -- AXT = 504, AXB = 616 for the area at y 500
    SPAN = 112,                         -- AXB - AXT
    AX_DX = 7, END_DX = 155,            -- AX = 1220 (26 px right of the target cast bar), END = 1368
    LANE_DX = { 51, 80, 109, 138 },     -- LANE - 19
    AX_UP = 4, AX_DN = 4,               -- axis runs AXT - 4 to AXB + 4
    HDR_DX = 171, HDR_DY = -3, HDR_SIZE = 10, HDR_ALPHA = 0.9,   -- the TARGET DEBUFFS header; GunsightClass reads these two
    MAJ = 5, MAJ_LEN = 10, MIN_LEN = 5, -- a long tick and a label every 5 s
    LABEL_DX = 14, LABEL_SIZE = 11,
    REFRESH_DX = 13, REFRESH_SIZE = 9,
    BAND_FILL = 0.16, GUIDE_A = 0.3,
    GUIDE_DASH = { 2, 6 }, BAND_DASH = { 5, 4 },
    CHIP = 24,
}
V.PX_PER_S = V.SPAN / D.MAX_S

Dots.D, Dots.H, Dots.V = D, H, V

local SETTINGS = { keepFallen = { key = "gunsight.target.keepfallen", default = true } }
Dots.SETTINGS = SETTINGS
if FS.Config and FS.Config.RegisterDefault then FS.Config.RegisterDefault(SETTINGS.keepFallen.key, SETTINGS.keepFallen.default) end

-- The sample list (see the header): generic debuffs, one generic icon each, no class spell. `left` is the time left when the
-- sample starts; a `left` of 0 or less has already run out, so it is the reapply reminder (shown only while "Keep
-- fallen-off debuffs" is on, and by a list of four it still fits the four lanes of the vertical axis). A stack of 3 on the
-- first shows the stack text. The names are the debuffs' own generic words and are never drawn (every sample has an icon).
local ICONS = "Interface\\Icons\\"
Dots.SAMPLE = {
    { name = "Poison", icon = ICONS .. "Ability_Poisons", duration = 24, left = 22, count = 3 },
    { name = "Bleed", icon = ICONS .. "Ability_Gouge", duration = 18, left = 14, count = 1 },
    { name = "Slow", icon = ICONS .. "Spell_Frost_FrostBolt02", duration = 8, left = 5.5, count = 1 },
    { name = "Curse", icon = ICONS .. "Spell_Shadow_CurseOfSargeras", duration = 30, left = 0, count = 1 },
}
local SAMPLE_EPOCH = "sample"     -- the list's epoch while a sample stands in: a real list is always a new target after it
local SAMPLE_REARM = 0.5          -- a sample debuff this close to running out is cast again (pop and all)

local LINE = G.LINE or 1.3
local RAIL_CORE, RAIL_GLOW, DOT_BLOOM = 2.6, 7, 9
local REAPPLY_EPS = 0.5                -- an expiry this much later than the last one is a reapply
local FRESH_EPS = 0.5                  -- on a new target, a row this close to its full duration was applied just now
local GLOW_BASE, GLOW_BAND = 0.25, 0.45
local MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
local GLOW_ROUND = MEDIA .. "glow_round.tga"

local function Mix(a, b, t)
    return { a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t }
end
local BAR_COLOR = Mix(K.violet, { 1, 1, 1 }, 0.25)
-- derived from K.violet at file scope, so a picked theme writes it again from its own line colour at the swap
if type(FS.Theme) == "table" and type(FS.Theme.bound) == "table" and type(FS.Theme.OnRebind) == "function" then
    FS.Theme.OnRebind(function()
        local m = Mix(K.violet, { 1, 1, 1 }, 0.25)
        BAR_COLOR[1], BAR_COLOR[2], BAR_COLOR[3] = m[1], m[2], m[3]
    end)
end
local WARM_PLATE = { 1, 0.88, 0.7 }
local PLAIN_PLATE = { 1, 1, 1 }

-------------------------------------------------------------------------------
-- State shared by both modules
-------------------------------------------------------------------------------

local logged = {}
local function LogOnce(key, msg)
    if logged[key] then return end
    logged[key] = true
    if FS.LogDegradeOnce then
        pcall(FS.LogDegradeOnce, "gunsightdots_" .. key,
            "|cffff4488Forever STUwave|r: gunsight debuffs: " .. tostring(msg))
    end
end

-- A plain finite number or nil: a secret, a string or a NaN reads as unknown.
local function Num(v)
    if FS.IsSecret and FS.IsSecret(v) then return nil end
    if type(v) ~= "number" or v ~= v then return nil end
    return v
end

local function PlainString(v)
    if FS.IsSecret and FS.IsSecret(v) then return nil end
    if type(v) ~= "string" then return nil end
    return v
end

local function ShowRow(row)
    if not row.frame:IsShown() then row.frame:Show() end
end

-- "In combat" is a file-local flag driven by PLAYER_REGEN_DISABLED / PLAYER_REGEN_ENABLED and seeded from
-- InCombatLockdown() OR UnitAffectingCombat(), because lockdown can still read false inside the REGEN_DISABLED dispatch
-- (and still true inside REGEN_ENABLED); a throwing or secret answer reads as in combat. A list push that finds both APIs
-- plainly false clears a stuck flag (a missed REGEN_ENABLED), and never sets it. Only the reminders read it.
local inCombat = true          -- placeholder: SeedCombat runs before any paint
local sharedBuilt = false

local function ReadCombat(fn, ...)
    local ok, r = pcall(fn, ...)
    if not ok or (FS.IsSecret and FS.IsSecret(r)) then return nil end
    return r and true or false
end

-- Out of combat only when BOTH APIs plainly answer false.
local function SeedCombat()
    local lock = ReadCombat(InCombatLockdown)
    local aff = ReadCombat(UnitAffectingCombat, "player")
    inCombat = not (lock == false and aff == false)
end

local function HealCombat()
    if inCombat then SeedCombat() end
end

local function KeepFallenOn()
    local C = FS.Config
    return C ~= nil and C.Get ~= nil and C.Get(SETTINGS.keepFallen.key) == true
end

-- The target takes DoTs (alive and attackable), the answer the host's gate uses.
local function TargetTakes()
    if type(FS.TargetTakesDots) ~= "function" then return true end
    local ok, takes = pcall(FS.TargetTakesDots)
    return not ok or takes ~= false
end

local function WipeFallen(fallen)
    for name in pairs(fallen) do fallen[name] = nil end
end

-------------------------------------------------------------------------------
-- Time text, built once so a steady frame allocates nothing
-------------------------------------------------------------------------------

local TENTHS, SECONDS, MINUTES = {}, {}, {}
for i = 0, D.MAX_S do TENTHS[i] = string.format("%.1f", i / 10) end
for i = 0, 99 do SECONDS[i] = i .. "s" end
for i = 1, 60 do MINUTES[i] = i .. "m" end

local function FormatTime(rem)
    if rem < H.TENTHS_S then return TENTHS[math.floor(rem * 10 + 0.5)] end
    if rem < 99.5 then return SECONDS[math.floor(rem + 0.5)] end
    local m = math.floor(rem / 60 + 0.5)
    if m > 60 then m = 60 end
    return MINUTES[m]
end

-------------------------------------------------------------------------------
-- Module plumbing
-------------------------------------------------------------------------------

local function NewModule(id, kind)
    return { id = id, kind = kind, rows = {}, seats = {}, src = {}, fallen = {}, pool = {}, rect = { x = D.RECT.x, y = D.RECT.y, w = D.RECT.w, h = D.RECT.h },
        parts = {} }
end

local function Seat(m, fn)
    m.seats[#m.seats + 1] = fn
    fn()
end

local function SeatAll(m)
    for i = 1, #m.seats do
        local ok, err = pcall(m.seats[i])
        if not ok then LogOnce("seat", err) end
    end
end

local function Tex(m, layer, sub)
    return m.body:CreateTexture(nil, layer or "ARTWORK", nil, sub or 0)
end

local function Label(m, parent, size, c, a)
    local fs = (parent or m.body):CreateFontString(nil, "ARTWORK")
    fs:SetJustifyH("LEFT")
    Seat(m, function() FS.Theme.ApplyMono(fs, ui(size), { c[1], c[2], c[3], a }) end)
    return fs
end

-------------------------------------------------------------------------------
-- Chip (shared look)
-------------------------------------------------------------------------------

local function Gradient(tex, c, aBottom, aTop)
    if tex.SetGradient and CreateColor then
        tex:SetColorTexture(1, 1, 1, 1)
        tex:SetGradient("VERTICAL", CreateColor(c[1], c[2], c[3], aBottom), CreateColor(c[1], c[2], c[3], aTop))
    else
        tex:SetColorTexture(c[1], c[2], c[3], aTop)
    end
end

local function ClearDesaturate(tex)
    if tex.SetDesaturated then tex:SetDesaturated(false) end
    tex:SetVertexColor(1, 1, 1, 1)
end

local function HidePop(chip)
    chip.popAt = nil
    chip.pop:Hide()
end

-- A chip's tooltip shows only while the Gunsight is the display: in combat a switched-off HUD only fades, and its hidden chips
-- would still answer a hover.
local function TipGate() return Gunsight.IsActive() end


-- A Gunsight switched off in combat only fades its root, so a chip under the cursor gets no OnLeave: its open
-- tooltip is taken down here (the gate then shows no new one).
if type(Gunsight.OnActiveChanged) == "function" then
    Gunsight.OnActiveChanged(function(active)
        local FH = FS.FrameHelpers
        if not active and FH and FH.ReleaseGatedTips then FH.ReleaseGatedTips() end
    end)
end

local function BuildChip(m, parent, size, level)
    local Theme, FH = FS.Theme, FS.FrameHelpers
    local chip = {}
    local f = CreateFrame("Frame", nil, parent)
    f:SetFrameLevel(level)
    f:EnableMouse(false)
    -- Hover only (clicks pass through the centre HUD); the spell comes from UpdateRow.
    if FH and FH.AttachSpellTooltip then FH.AttachSpellTooltip(f, { gate = TipGate }) end
    f:SetSize(ui(size), ui(size))          -- sized first: the chamfer comes from the height
    local icon = f:CreateTexture(nil, "ARTWORK")
    icon:SetAllPoints(f)
    f.icon = icon
    Theme.SkinButton(f, { borderColor = K.violet })
    local seat = FH and (FH.SeatAuraTile or FH.SeatCutIcon)
    if seat then seat(f) else LogOnce("noseat", "FrameHelpers.SeatAuraTile is missing, the icon is not seated inside the cut") end
    chip.frame, chip.plate = f, f.fsAuraPlate

    local c = (f.fsSkin and f.fsSkin.chamfer) or 6
    local path = c == 6 and Theme.SLICE_CUT2_FILL_TEXTURE or (MEDIA .. "slice_cut2_fill_c" .. c .. ".tga")
    chip.pop = Theme.AddSliceTexture(f, path, { K.white[1], K.white[2], K.white[3], 0 }, "OVERLAY", 2)
    Theme.ApplyNineSlice(chip.pop, c)
    chip.pop:Hide()

    -- the abbreviation shows only when the spell has no icon
    chip.label = f:CreateFontString(nil, "OVERLAY")
    chip.label:SetPoint("CENTER", f, "CENTER", 0, 0)
    chip.label:Hide()
    Seat(m, function()
        f:SetSize(ui(size), ui(size))
        Theme.ApplyMono(chip.label, ui(size * 0.52), { 1, 1, 1, 1 })
    end)
    return chip
end

-- The theme's alert red: the outline and track of a reminder.
local function Red() return FS.Theme.COLOR_RED end

-- The chip's static look for the band, or for a reminder (a red outline, no glow).
local function ChipLook(chip, band, fallen)
    local f, skin = chip.frame, chip.frame.fsSkin
    local c = fallen and Red() or band and K.amber or K.violet
    ClearDesaturate(f.icon)
    f.icon:SetAlpha(1)
    if chip.plate then
        local p = band and WARM_PLATE or PLAIN_PLATE
        chip.plate:SetAlpha(1)
        chip.plate:SetVertexColor(p[1], p[2], p[3], 1)
    end
    skin.border.ring:SetVertexColor(c[1], c[2], c[3], 1)
    local glowA = fallen and 0 or band and GLOW_BAND or GLOW_BASE
    local scaled = FS.Theme and FS.Theme.GlowScaled   -- Shades' thinner glow
    skin.glow:SetVertexColor(c[1], c[2], c[3], scaled and scaled(glowA) or glowA)
    local t = band and K.amber or K.white
    chip.label:SetTextColor(t[1], t[2], t[3], 1)
end

local function SetChipIcon(chip, e)
    local icon = e.icon
    if icon ~= nil and not (FS.IsSecret and FS.IsSecret(icon)) and (type(icon) == "number" or type(icon) == "string") then
        chip.frame.icon:SetTexture(icon)
        chip.frame.icon:Show()
        chip.label:Hide()
    else
        chip.frame.icon:Hide()
        chip.label:SetText(string.upper(string.sub(PlainString(e.name) or "?", 1, 2)))
        chip.label:Show()
    end
end

-- The pop flashes, then fades by itself from Step.
local function StartPop(chip, now)
    chip.popAt = now
    chip.pop:SetVertexColor(K.white[1], K.white[2], K.white[3], D.POP_A)
    chip.pop:Show()
end

local function StepPop(chip, now)
    if not chip.popAt then return end
    local age = now - chip.popAt
    if age >= D.POP_S then
        HidePop(chip)
    else
        chip.pop:SetVertexColor(K.white[1], K.white[2], K.white[3], D.POP_A * (1 - age / D.POP_S))
    end
end

local function PulseGlow(chip, now)
    local c = K.amber
    local pl = 0.5 + 0.5 * math.sin(now * 9)
    local glowA = math.min(1, GLOW_BAND * (0.55 + 0.6 * pl))
    local scaled = FS.Theme and FS.Theme.GlowScaled   -- Shades' thinner glow
    chip.frame.fsSkin.glow:SetVertexColor(c[1], c[2], c[3], scaled and scaled(glowA) or glowA)
end

-------------------------------------------------------------------------------
-- Horizontal rows
-------------------------------------------------------------------------------

local function RowTop(m) return m.rect.y + (m.rect.y >= CY and H.TOP_LOWER or H.TOP_UPPER) end

-- The text, bar and chip colours of one row for its mode and band.
local function LookH(row)
    local mode, band = row.mode, row.band
    if mode == "off" then return end
    ChipLook(row.chip, band, mode == "fallen")
    local bg, fg, tc = BAR_COLOR, BAR_COLOR, K.white
    if band then bg, fg, tc = K.amber, K.amber, K.amber end
    if mode == "unknown" then tc = K.fg end
    if mode == "fallen" then bg = Red() end
    row.barBg:SetColorTexture(bg[1], bg[2], bg[3], H.BAR_BG_A)
    row.fillTex:SetColorTexture(fg[1], fg[2], fg[3], 1)
    row.fillTex:SetShown(mode == "live")
    row.barBg:SetShown(mode ~= "unknown")
    row.time:SetTextColor(tc[1], tc[2], tc[3], 1)
    row.stack:SetTextColor(K.white[1], K.white[2], K.white[3], 1)
end

local function SetTime(row, s)
    if row.timeText ~= s then
        row.timeText = s
        row.time:SetText(s)
    end
end

-- Seats the time text and the drain fill for `rem` seconds left. The bar is rem / row.span, the debuff's own length
-- (100% when applied, 0 at expiry), not a share of the 0 to 30 s axis: a 12 s debuff on that axis started at 40%.
local function PaintH(row, rem)
    SetTime(row, FormatTime(rem))
    local span = row.span
    local w = H.BAR_W * ((span and span > 0) and math.min(rem / span, 1) or 0)
    if not row.fill or math.abs(row.fill - w) >= 0.02 then
        row.fill = w
        row.fillTex:SetWidth(ui(w))
    end
end

-- A row whose duration nobody knows reads "?" with no track at all (an empty bar would claim a drained debuff). A
-- reminder reads nothing over its empty track.
local function ParkH(row)
    SetTime(row, row.mode == "fallen" and "" or "?")
    row.fill = nil
end

local function BuildRowH(m, i)
    local rf = CreateFrame("Frame", nil, m.body)
    rf:SetFrameLevel(m.body:GetFrameLevel() + 1)
    rf:EnableMouse(false)
    local row = { index = i, mode = "off", frame = rf }
    row.chip = BuildChip(m, rf, H.CHIP, rf:GetFrameLevel() + 1)
    row.time = Label(m, rf, H.TIME_SIZE, K.white, 1)
    row.stack = Label(m, rf, H.STACK_SIZE, K.white, 1)
    row.barBg = rf:CreateTexture(nil, "ARTWORK", nil, 0)
    row.fillTex = rf:CreateTexture(nil, "ARTWORK", nil, 1)
    row.barBg:SetColorTexture(BAR_COLOR[1], BAR_COLOR[2], BAR_COLOR[3], H.BAR_BG_A)
    row.fillTex:SetColorTexture(BAR_COLOR[1], BAR_COLOR[2], BAR_COLOR[3], 1)
    row.time:SetText("--")
    row.stack:SetText("")
    rf:Hide()
    Seat(m, function()
        local x = m.rect.x
        local cy = RowTop(m) + H.PITCH * (i - 0.5)
        Point(row.chip.frame, "CENTER", x + H.CHIP_DX + H.CHIP / 2, cy)
        Point(row.time, "LEFT", x + H.TIME_DX, cy)
        Point(row.stack, "LEFT", x + H.STACK_DX, cy)
        Point(row.barBg, "LEFT", x + H.BAR_DX, cy)
        row.barBg:SetSize(ui(H.BAR_W), ui(H.BAR_H))
        Point(row.fillTex, "LEFT", x + H.BAR_DX, cy)
        row.fillTex:SetSize(ui(row.fill or 0), ui(H.BAR_H))
        if row.mode ~= "off" then LookH(row) end
    end)
    return row
end

local function BuildChromeH(m)
    -- the ruler: one faint rule per row bottom (plus the top of the upper area) and a pink tick before each
    local rules, ticks = {}, {}
    for j = 0, H.MAX_ROWS do
        local t = Tex(m, "BACKGROUND")
        rules[j] = t
        if j >= 1 then
            local k = Tex(m, "BACKGROUND")
            k:SetColorTexture(K.pink[1], K.pink[2], K.pink[3], H.TICK_A)
            ticks[j] = k
        end
    end
    m.parts.rules, m.parts.ticks = rules, ticks
    Seat(m, function()
        local upper = m.rect.y < CY
        local top = RowTop(m)
        for j = 0, H.MAX_ROWS do
            local y = top + H.PITCH * j
            local t = rules[j]
            local a = (upper and j == H.MAX_ROWS) and H.SEP_HZ_A or H.SEP_A
            t:SetColorTexture(K.violet[1], K.violet[2], K.violet[3], a)
            t:SetShown(upper or j >= 1)
            Point(t, "LEFT", m.rect.x, y)
            t:SetSize(ui(H.SEP_W), ui(1))
            if ticks[j] then
                Point(ticks[j], "LEFT", m.rect.x + H.TICK_DX, y)
                ticks[j]:SetSize(ui(-H.TICK_DX), ui(1))
            end
        end
    end)
end

-------------------------------------------------------------------------------
-- Vertical axis
-------------------------------------------------------------------------------

local function AxisBottom(m) return m.rect.y + V.AXB_DY end

local function SecY(m, s)
    return AxisBottom(m) - math.min(math.max(s, 0), D.MAX_S) * V.PX_PER_S
end

-- A static line whose position is relative to the area rect: x0, x1 and y are offsets.
local function RelH(m, y, x0, x1, c, a, th, layer, sub)
    local t = Tex(m, layer, sub)
    t:SetColorTexture(c[1], c[2], c[3], a)
    Seat(m, function()
        Point(t, "LEFT", m.rect.x + x0, m.rect.y + y)
        t:SetSize(ui(x1 - x0), ui(th))
    end)
    return t
end

local function RelV(m, x, y0, y1, c, a, th, layer, sub)
    local t = Tex(m, layer, sub)
    t:SetColorTexture(c[1], c[2], c[3], a)
    Seat(m, function()
        Point(t, "TOP", m.rect.x + x, m.rect.y + y0)
        t:SetSize(ui(th), ui(y1 - y0))
    end)
    return t
end

local function RelLabel(m, text, size, c, a, anchor, x, y)
    local fs = Label(m, nil, size, c, a)
    Seat(m, function() Point(fs, anchor, m.rect.x + x, m.rect.y + y) end)
    fs:SetText(text)
    return fs
end

local function BuildScaleV(m)
    local P = m.parts
    local axt, axb = V.AXT_DY, V.AXB_DY
    local function dy(s) return axb - s * V.PX_PER_S end
    local yb = dy(D.BAND_S)
    local ax, e = V.AX_DX, V.END_DX

    local band = Tex(m, "BACKGROUND")
    band:SetColorTexture(K.amber[1], K.amber[2], K.amber[3], V.BAND_FILL)
    Seat(m, function()
        Point(band, "TOPLEFT", m.rect.x + ax, m.rect.y + yb)
        band:SetSize(ui(e - ax), ui(axb - yb))
    end)
    P.band = band
    P.bandTop = {}
    local x = ax
    while x < e - 1e-6 do
        P.bandTop[#P.bandTop + 1] = RelH(m, yb, x, math.min(e, x + V.BAND_DASH[1]), K.amber, 0.75, LINE)
        x = x + V.BAND_DASH[1] + V.BAND_DASH[2]
    end
    P.bandBottom = RelH(m, axb, ax, e, K.amber, 0.95, LINE * 1.3)

    -- the REFRESH label runs bottom to top in the mockup; Lua cannot rotate text, so it is stacked upright letters
    P.refresh = {}
    local word, pitch = "REFRESH", 6.5
    for i = 1, #word do
        P.refresh[i] = RelLabel(m, word:sub(i, i), V.REFRESH_SIZE, K.amber, 0.8, "CENTER", e + V.REFRESH_DX,
            (yb + axb) / 2 + (i - (#word + 1) / 2) * pitch)
    end

    P.guides = {}
    for lane = 1, V.LANES do
        P.guides[lane] = {}
        local y = axt
        while y < axb - 1e-6 do
            P.guides[lane][#P.guides[lane] + 1] = RelV(m, V.LANE_DX[lane], y, math.min(axb, y + V.GUIDE_DASH[1]), K.violet, V.GUIDE_A, LINE)
            y = y + V.GUIDE_DASH[1] + V.GUIDE_DASH[2]
        end
    end

    P.axis = RelV(m, ax, axt - V.AX_UP, axb + V.AX_DN, K.violet, 0.85, LINE)
    P.ticks, P.labels = {}, {}
    for s = 0, D.MAX_S do
        local maj = s % V.MAJ == 0
        local len = maj and V.MAJ_LEN or V.MIN_LEN
        P.ticks[s + 1] = RelH(m, dy(s), ax, ax + len, K.violet, maj and 0.7 or 0.45, LINE)
        if maj then P.labels[s] = RelLabel(m, tostring(s), V.LABEL_SIZE, K.fg, 0.9, "LEFT", ax + V.LABEL_DX, dy(s)) end
    end

    local hdr = Label(m, nil, V.HDR_SIZE, K.violet, V.HDR_ALPHA)
    hdr:SetJustifyH("RIGHT")
    Seat(m, function() Point(hdr, "BOTTOMRIGHT", m.rect.x + V.HDR_DX, m.rect.y + V.HDR_DY + 2.5) end)
    hdr:SetText("TARGET DEBUFFS")
    P.header = hdr
end

-- Seats the chip, its rail and the rail's end dot for `rem` seconds left (0 = resting at 0).
local function PlaceV(m, row, rem)
    local y = SecY(m, rem)
    if row.y and math.abs(row.y - y) < 0.02 then return end
    row.y = y
    local k = ui(1)
    local dx = (row.x - CX) * k
    row.frame:SetPoint("CENTER", Gunsight.root, "CENTER", dx, -(y - CY) * k)
    if row.mode ~= "live" then return end
    -- the rail runs from the chip's lower edge down to 0; inside the last 1.5 s the chip already covers it
    local axb = AxisBottom(m)
    local yt = math.min(axb, y + V.CHIP / 2)
    row.dot:SetPoint("CENTER", Gunsight.root, "CENTER", dx, -(yt - CY) * k)
    row.dot:Show()
    if axb - yt > 0.5 then
        row.rail:SetHeight((axb - yt) * k)
        row.railGlow:SetHeight((axb - yt) * k)
        row.rail:Show(); row.railGlow:Show()
    else
        row.rail:Hide(); row.railGlow:Hide()
    end
end

local function HideRail(row)
    row.rail:Hide(); row.railGlow:Hide(); row.dot:Hide()
end

local function SetRailColor(row, name)
    if row.railColor == name then return end
    row.railColor = name
    local c = name == "amber" and K.amber or K.violet
    Gradient(row.rail, c, 0.35, 1)
    Gradient(row.railGlow, c, 0.35 * 0.22, 0.22)
    local w = Mix(c, { 1, 1, 1 }, 0.5)
    row.dot:SetVertexColor(w[1], w[2], w[3], 1)
end

local function LookV(row)
    local mode = row.mode
    if mode == "off" then return end
    ChipLook(row.chip, row.band, mode == "fallen")
    if mode == "fallen" then
        HideRail(row)
        row.railColor = nil
    else
        SetRailColor(row, row.band and "amber" or "violet")
    end
end

local function BuildRowV(m, i)
    local chip = BuildChip(m, m.body, V.CHIP, m.body:GetFrameLevel() + 2)
    local row = { index = i, mode = "off", frame = chip.frame, chip = chip }
    chip.frame:Hide()
    row.railGlow = Tex(m, "ARTWORK", 1)
    row.rail = Tex(m, "ARTWORK", 2)
    row.dot = Tex(m, "ARTWORK", 3)
    row.dot:SetTexture(GLOW_ROUND)
    row.dot:SetBlendMode("ADD")
    HideRail(row)
    Seat(m, function()
        row.x = m.rect.x + V.LANE_DX[i]
        row.rail:SetWidth(ui(RAIL_CORE))
        row.railGlow:SetWidth(ui(RAIL_GLOW))
        row.dot:SetSize(ui(DOT_BLOOM), ui(DOT_BLOOM))
        Point(row.rail, "BOTTOM", row.x, AxisBottom(m))
        Point(row.railGlow, "BOTTOM", row.x, AxisBottom(m))
        row.y = nil
        if row.mode == "live" then
            PlaceV(m, row, row.expires - GetTime())
        elseif row.mode == "fallen" then
            PlaceV(m, row, 0)
        end
    end)
    return row
end

-------------------------------------------------------------------------------
-- Motion
-------------------------------------------------------------------------------

local function StopTicking(m)
    if m.ticking then
        m.ticking = false
        m.frame:SetScript("OnUpdate", nil)
    end
end

local function StartTicking(m)
    if not m.ticking and m.active then
        m.ticking = true
        m.frame:SetScript("OnUpdate", m.step)
    end
end

-- true while the row is still counting down; false once it has run out (MakeStep then drops it through a fresh Update).
local function StepRow(m, row, now)
    local rem = row.expires - now
    if rem <= 0 then return false end
    local band = rem <= D.BAND_S
    if band ~= row.band then
        row.band = band
        if m.kind == "H" then LookH(row) else LookV(row) end
    end
    if m.kind == "H" then PaintH(row, rem) else PlaceV(m, row, rem) end
    if band then PulseGlow(row.chip, now) end
    StepPop(row.chip, now)
    return true
end

-- A sample debuff about to run out is cast again, so the rows keep moving (and show the amber band and the pop) for as long as
-- the area row is pointed at. The entries are edited in place; the list is read again only when one moved.
local function RearmSample(m, now)
    local list = m.sample.list
    local moved = false
    for i = 1, #list do
        local def = Dots.SAMPLE[i]
        if def.left > 0 and list[i].expires - now < SAMPLE_REARM then
            list[i].expires = now + def.duration
            moved = true
        end
    end
    if moved then m.feed(m.list, m.lastEpoch) end
end

local function MakeStep(m)
    return function()
        local now = GetTime()
        local live, ranOut = 0, false
        if m.sample then RearmSample(m, now) end
        for i = 1, #m.rows do
            local row = m.rows[i]
            if row.mode == "live" then
                if StepRow(m, row, now) then live = live + 1 else ranOut = true end
            end
        end
        if ranOut then
            m.feed(m.list, m.lastEpoch)             -- the expired entry is skipped; Update stops the driver when none is left
        elseif live == 0 then
            StopTicking(m)
        end
    end
end

-------------------------------------------------------------------------------
-- List to rows
-------------------------------------------------------------------------------

local function ClearRow(m, row)
    row.mode, row.key, row.iconId, row.expires, row.band, row.count = "off", nil, nil, nil, false, nil
    row.fill, row.timeText, row.span, row.entry = nil, nil, nil, nil
    HidePop(row.chip)
    if m.kind == "V" then HideRail(row); row.railColor = nil end
    row.frame:Hide()
end

-- One entry into one row. A nil entry is an unused row.
local function UpdateRow(m, row, e, now, newTarget)
    if not e then
        if row.mode ~= "off" then ClearRow(m, row) end
        return
    end
    local name = PlainString(e.name)
    if not name then
        if row.mode ~= "off" then ClearRow(m, row) end
        return
    end
    local prevMode, prevExpires = row.mode, row.expires
    if row.key ~= name then
        prevMode, prevExpires = "off", nil
        HidePop(row.chip)                -- a flash belongs to the debuff that earned it
    end
    if row.key ~= name or row.iconId ~= e.icon then
        row.key, row.iconId = name, e.icon
        SetChipIcon(row.chip, e)
    end
    -- Every push, not only on a new debuff: the id is a plain number or nothing (a secret falls back to the name).
    if FS.FrameHelpers and FS.FrameHelpers.SetTipSpell then FS.FrameHelpers.SetTipSpell(row.chip.frame, e.id, name) end

    local raw = e.expires
    local mode, expires
    if FS.IsSecret and FS.IsSecret(raw) then
        mode = "off"
    elseif raw == nil then
        mode = "unknown"
    else
        expires = Num(raw)
        -- Gather lets an entry whose expiry has passed through only as a reminder
        mode = expires and (expires > now and "live" or "fallen") or "off"
    end
    if mode == "off" then
        if row.mode ~= "off" then ClearRow(m, row) end
        return
    end

    row.mode, row.expires, row.entry = mode, expires, e
    row.band = mode == "live" and expires - now <= D.BAND_S
    if mode == "live" then
        -- The bar's full length: the entry's own duration when it has one. Without one (nil, or a secret in combat)
        -- the span the row already held is kept while it is the same debuff on the same target, and a restart takes
        -- the time left, so the bar starts full. A restart is: a first sight (the key changed or the row was not
        -- live), a target switch, or an expiry that moved by more than REAPPLY_EPS in either direction. The expiry
        -- is absolute, so a drain never moves it; later is a refresh, earlier is a refresh to a shorter length or a
        -- ledger estimate corrected by a snapshot. (No other signal is legal here: a secret duration and aura
        -- instance cannot be compared, and a ledger entry's `at` changes on every scan.) Time left beyond the span
        -- means the span was an underestimate: the bar never overfills.
        local duration = Num(e.duration)
        local restart = newTarget or prevMode ~= "live" or not prevExpires or math.abs(expires - prevExpires) > REAPPLY_EPS
        if duration and duration > 0 then
            row.span = duration
        elseif restart then
            row.span = expires - now
        end
        if row.span < expires - now then row.span = expires - now end
        if newTarget or prevMode == "off" then
            -- A first sight (a new target, or a debuff taking a row: a recast after it ran out is one too). It flashes
            -- only when it was applied within the last half second; one already up is not an apply.
            if duration and expires - now >= duration - FRESH_EPS then
                StartPop(row.chip, now)
            else
                HidePop(row.chip)                        -- the old target's flash does not follow the switch
            end
        elseif prevMode == "fallen" or (prevMode == "live" and expires > prevExpires + REAPPLY_EPS) then
            StartPop(row.chip, now)                      -- a reapply, whether out of a reminder or over a running timer
        end
    else
        HidePop(row.chip)
    end

    if m.kind == "H" then
        local count = mode == "fallen" and 1 or Num(e.count) or 1
        if row.count ~= count then
            row.count = count
            row.stack:SetText(count > 1 and ("x" .. count) or "")
        end
        LookH(row)
        if mode == "live" then
            row.fill, row.timeText = nil, nil
            PaintH(row, expires - now)
        else
            ParkH(row)
        end
    else
        LookV(row)
        row.y = nil
        PlaceV(m, row, mode == "live" and expires - now or 0)
    end
    ShowRow(row)
end

-- The vertical axis cannot place an entry with no expiry, so those are skipped.
local function KnownExpiry(e)
    local raw = type(e) == "table" and e.expires
    if raw == nil or raw == false then return false end
    if FS.IsSecret and FS.IsSecret(raw) then return false end
    return true
end

-- A debuff that has run out takes no row of its own. An expiry that is secret or missing cannot be told, so that entry stays.
local function RanOut(e, now)
    local expires = Num(e.expires)
    return expires ~= nil and expires <= now
end

-- Same order as the service's list: Hud rows first, then by order and name.
local function ByOrder(a, b)
    local ao, bo = Num(a.order) or 0, Num(b.order) or 0
    if ao ~= bo then return ao < bo end
    return (PlainString(a.name) or "") < (PlainString(b.name) or "")
end

-- Puts the reminders into src (n live entries) where their order says, into the rows the live ones leave free.
local function AddFallen(m, n)
    local src, pool, p = m.src, m.pool, 0
    for _, e in pairs(m.fallen) do p = p + 1; pool[p] = e end
    for i = p + 1, #pool do pool[i] = nil end
    table.sort(pool, ByOrder)
    for i = 1, p do
        if n >= #m.rows then break end
        local e, at = pool[i], n + 1
        for j = 1, n do
            if ByOrder(e, src[j]) then at = j; break end
        end
        table.insert(src, at, e)
        n = n + 1
    end
    return n
end

-- m.src gets the entries that take a row, in list order. With `keep`, an entry that ran out is remembered as a
-- reminder, one that is live again is forgotten as one, and the reminders are put back among the live entries.
local function Gather(m, list, now, keep)
    local src, fallen, n = m.src, m.fallen, 0
    for i = 1, #list do
        local e = list[i]
        if type(e) == "table" and (m.kind == "H" or KnownExpiry(e)) then
            if RanOut(e, now) then
                local name = keep and PlainString(e.name)
                if name then fallen[name] = e end
            elseif n < #m.rows then
                n = n + 1
                src[n] = e
            end
        end
    end
    for i = n + 1, #src do src[i] = nil end
    if keep then
        for i = 1, n do
            local name = PlainString(src[i].name)
            if name then fallen[name] = nil end
        end
        if next(fallen) ~= nil then AddFallen(m, n) end
    end
end

-- Rows that were live and have run out since the last pass: their entries are the reminders, whether or not the service
-- still lists them.
local function NoteFallen(m, now)
    for i = 1, #m.rows do
        local row = m.rows[i]
        if row.mode == "live" and row.entry and row.expires <= now then m.fallen[row.key] = row.entry end
    end
end

local function DropRow(m, row)
    row.mode, row.key, row.iconId, row.expires, row.span, row.entry = "off", nil, nil, nil, nil, nil
    pcall(row.frame.Hide, row.frame)
end

local function Update(m, list, epoch)
    HealCombat()
    local newTarget = epoch ~= m.lastEpoch
    m.lastEpoch = epoch
    m.list = list
    local now = GetTime()
    local keep = (inCombat or m.sample ~= nil) and KeepFallenOn() and TargetTakes()   -- a sample shows the reminder too
    if newTarget or not keep then WipeFallen(m.fallen) end
    if keep and not newTarget then NoteFallen(m, now) end
    Gather(m, type(list) == "table" and list or {}, now, keep)
    local used, live = 0, false
    for i = 1, #m.rows do
        local row = m.rows[i]
        local ok, err = pcall(UpdateRow, m, row, m.src[i], now, newTarget)
        if not ok then
            LogOnce("state", err)
            DropRow(m, row)
        end
        if row.mode ~= "off" then used = used + 1 end
        if row.mode == "live" then live = true end
    end
    m.body:SetShown(used > 0)
    if live then StartTicking(m) else StopTicking(m) end
end

-------------------------------------------------------------------------------
-- The config window's sample
-------------------------------------------------------------------------------

-- True when a list has an entry that would take a row of its own now (the data service's own list, read for a real row).
local function HasLive(m, list, now)
    if type(list) ~= "table" then return false end
    for i = 1, #list do
        local e = list[i]
        if type(e) == "table" and (m.kind == "H" or KnownExpiry(e)) and not RanOut(e, now) and PlainString(e.name) then
            return true
        end
    end
    return false
end

local function RowsUp(m)
    for i = 1, #m.rows do
        if m.rows[i].mode ~= "off" then return true end
    end
    return false
end

-- Puts the sample list in the place of the real one: it goes through Update like a real push. Nothing happens while the
-- module has rows of its own (they are what a sample would stand in for) or in a fight; `want` stays set, so the sample
-- starts when the real rows go. True when there is something to see (a sample, or real rows).
local function StartSample(m)
    m.want = true
    if m.sample then return true end
    if not (m.active and m.built) then return false end
    HealCombat()
    if inCombat then return false end
    if RowsUp(m) then return true end
    local now = GetTime()
    local list = {}
    for i, def in ipairs(Dots.SAMPLE) do
        list[i] = { name = def.name, icon = def.icon, duration = def.duration, expires = now + def.left, count = def.count, order = i }
    end
    m.sample = { list = list, real = m.list, realEpoch = m.lastEpoch }
    m.list, m.lastEpoch = list, SAMPLE_EPOCH
    m.feed(list, SAMPLE_EPOCH)
    return true
end

-- Takes the sample down and draws the real list again (or nothing, when none ever came).
local function EndSample(m)
    local s = m.sample
    if not s then return end
    m.sample = nil
    m.list, m.lastEpoch = s.real, s.realEpoch
    if s.real ~= nil then
        m.feed(s.real, s.realEpoch)
    else
        WipeFallen(m.fallen)
        for i = 1, #m.rows do ClearRow(m, m.rows[i]) end
        StopTicking(m)
        m.body:Hide()
    end
end

-------------------------------------------------------------------------------
-- Module build and hooks
-------------------------------------------------------------------------------

-- Runs every active module's list again (it reads the flag, the option and the target afresh): the end of a fight, a
-- login into the world and the option switch.
local function Refresh()
    for _, m in pairs(Dots.modules or {}) do
        if m.active and m.lastEpoch ~= nil then m.feed(m.list, m.lastEpoch) end
    end
end

local function EnsureShared()
    if sharedBuilt then return end
    sharedBuilt = true
    SeedCombat()
    local events = CreateFrame("Frame", nil, Gunsight.root)
    events:RegisterEvent("PLAYER_REGEN_DISABLED")     -- the reminders live in combat only
    events:RegisterEvent("PLAYER_REGEN_ENABLED")
    events:RegisterEvent("PLAYER_ENTERING_WORLD")
    events:SetScript("OnEvent", function(_, event)
        if event == "PLAYER_REGEN_DISABLED" then
            inCombat = true                 -- the event itself: InCombatLockdown() may still read false here
            for _, m in pairs(Dots.modules or {}) do EndSample(m) end    -- a sample never runs in a fight
        elseif event == "PLAYER_REGEN_ENABLED" then
            inCombat = false
        else
            SeedCombat()
        end
        if not inCombat then Refresh() end
    end)
    if FS.Config and FS.Config.OnChange then FS.Config.OnChange(SETTINGS.keepFallen.key, Refresh) end
end

local function BuildModule(m, host)
    local Theme, FH = FS.Theme, FS.FrameHelpers
    if not (Theme and Theme.SkinButton and Theme.ApplyMono and Theme.AddSliceTexture and Theme.ApplyNineSlice and Theme.COLOR_RED and FH) then
        error("Theme or FrameHelpers is missing")
    end
    EnsureShared()
    m.frame = CreateFrame("Frame", m.kind == "H" and "ForeverSTUwaveGunsightDebuffsH" or "ForeverSTUwaveGunsightDebuffsV", host)
    m.frame:SetSize(1, 1)
    m.frame:SetPoint("CENTER", Gunsight.root, "CENTER", 0, 0)
    m.body = CreateFrame("Frame", nil, m.frame)
    m.body:SetSize(1, 1)
    m.body:SetPoint("CENTER", m.frame, "CENTER", 0, 0)
    m.body:Hide()                                    -- shown once a list has a row
    if m.kind == "H" then
        BuildChromeH(m)
        for i = 1, H.MAX_ROWS do m.rows[i] = BuildRowH(m, i) end
    else
        BuildScaleV(m)
        for i = 1, V.LANES do m.rows[i] = BuildRowV(m, i) end
    end
    m.step = MakeStep(m)
    m.built = true
    return m.frame
end

local function ModuleSpec(m)
    return {
        build = function(host) return BuildModule(m, host) end,
        seat = function(rect)
            m.rect.x, m.rect.y, m.rect.w, m.rect.h = rect.x, rect.y, rect.w, rect.h
            SeatAll(m)
        end,
        onShow = function(area)
            m.active, m.area = true, area
            local TD = FS.TargetDebuffs
            if not (TD and TD.Subscribe) then
                LogOnce("nodata", "FS.TargetDebuffs is missing, the target debuffs have no data")
                return
            end
            if not m.subscribed then
                m.subscribed = true
                TD.Subscribe(m.onList)             -- pushes the current list at once
            end
        end,
        -- The config window's sample (GunsightAreas.Preview): show answers true while there is something on screen.
        preview = {
            show = function() return StartSample(m) end,
            hide = function() m.want = nil; EndSample(m) end,
        },
        onHide = function()
            m.active, m.area = false, nil
            if m.subscribed and FS.TargetDebuffs then FS.TargetDebuffs.Unsubscribe(m.onList) end
            m.subscribed = false
            m.sample, m.want = nil, nil
            m.lastEpoch, m.list = nil, nil
            WipeFallen(m.fallen)
            StopTicking(m)
            for i = 1, #m.rows do ClearRow(m, m.rows[i]) end
            m.body:Hide()
        end,
    }
end

local function Register(id, kind)
    local m = NewModule(id, kind)
    -- feed draws a list through Update; onList is the data service's push (a real list). A sample is standing in for
    -- the real list while m.sample is set: a push is then kept for when it ends, and takes over the moment it has a row.
    m.feed = function(list, epoch)
        local ok, err = pcall(Update, m, list, epoch)
        if not ok then LogOnce("state", err) end
    end
    m.onList = function(list, epoch)
        if not m.active then return end
        if m.sample then
            m.sample.real, m.sample.realEpoch = list, epoch
            if HasLive(m, list, GetTime()) then EndSample(m) end
            return
        end
        m.feed(list, epoch)
        if m.want and not RowsUp(m) then StartSample(m) end          -- the real rows went away under a hover
    end
    Dots.modules = Dots.modules or {}
    Dots.modules[id] = m
    return FS.GunsightAreas.RegisterModule(id, ModuleSpec(m))
end

if FS.GunsightAreas and FS.GunsightAreas.RegisterModule then
    local okH = Register("debuffsH", "H")
    local okV = Register("debuffsV", "V")
    Dots.registered = okH and okV and true or false
end
