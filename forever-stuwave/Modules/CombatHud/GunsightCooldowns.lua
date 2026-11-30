-- Forever STUwave: Gunsight Cooldowns area module ("cooldowns"), the HOTLIST look of the design mockup
-- (debug/cooldown-manager-mockup-2026-11-29, look C, picked 2026-11-29). It takes either target side area in place of the
-- Target Debuffs rows: the player's own spells that are cooling, soonest back first, one row each (icon, time left, name,
-- a bar filling toward a cyan READY mark), and above them a strip of the spells that came back, newest first.
--
-- WHICH SPELLS. The player's spellbook (C_SpellBook, the Player bank, no passive, no hidden or guild line), every spell the
-- generated FS.CooldownData lists (class and racial spells with a cooldown of 2.5 s or more on the Forever client). Read out
-- of combat on login and SPELLS_CHANGED; a change in combat waits for PLAYER_REGEN_ENABLED. Entries
-- are keyed by spell NAME, so any rank's cast counts (the client reports the rank id).
--
-- TIMING (the same sources as HudLogic's CooldownState, see its COOLDOWNS header):
--   * out of combat C_Spell.GetSpellCooldown is plain and exact: a plain isActive false is ready, a duration over the GCD
--     window is a real cooldown ending at start + duration. That read also LEARNS the length when the cooldown began at
--     our own cast (talents beat the data);
--   * in combat the timing is secret and isActive stays plain (NeverSecret in the API docs). A plain false is ready. Anything
--     else: our own cast ledger decides, the later of (last cast + length) and the end a plain read saw. The length is the
--     learned one, else the data's, so the first cast of a fight already has its row;
--   * a cast of a spell whose cooldown category the data marks shared (the shocks) starts that category's recovery on every
--     other spell in it;
--   * a cooldown the ledger never saw (a /reload mid-fight) shows nothing until the next plain read. It fails toward READY.
--
-- DRAWING: plain frames, textures and fontstrings only, nothing protected, so everything here runs in combat. One OnUpdate,
-- installed only while a row or a ready pop is live (10 repaints a second; the pop runs every frame). Each row repaints only
-- when its text or bar moved. A hidden module (no target, the area set to something else) stops the ticker; the cast ledger
-- keeps listening.
--
-- SETTINGS (Gunsight page, Target side tab): gunsight.cooldowns.flash (the white pop on a spell coming back, on),
-- gunsight.cooldowns.min (the shortest cooldown listed, seconds, default 4: the GCD bound swings stay out).

local _, FS = ...

local Gunsight = FS.Gunsight
if not (Gunsight and Gunsight.G and Gunsight.ui and Gunsight.Point) then return end

FS.GunsightCooldowns = FS.GunsightCooldowns or {}
local CD = FS.GunsightCooldowns

local G = Gunsight.G
local ui, Point = Gunsight.ui, Gunsight.Point

local function Bind(t, token)
    local T = FS.Theme
    if T and type(T.bound) == "table" and type(T.Bind) == "function" then return T.Bind(t, token) end
    return t
end
local K = {
    violet = Bind({ 168 / 255, 85 / 255, 247 / 255 }, "COLOR_BORDER"),
    cyan = Bind({ 0.133, 0.878, 1 }, "COLOR_POWER"),
    amber = { 255 / 255, 182 / 255, 72 / 255 },
    fg = { 233 / 255, 226 / 255, 255 / 255 },
    white = { 243 / 255, 251 / 255, 255 / 255 },
    muted = { 157 / 255, 147 / 255, 196 / 255 },
    track = { 52 / 255, 30 / 255, 78 / 255 },
}

-- Design px from the area rect (202 x 128), the mockup's numbers.
local L = {
    STRIP_Y = 14, STRIP_CHIP = 16, STRIP_DX = 7, STRIP_PITCH = 19, STRIP_MAX = 8,
    READY_DX = 194, READY_SIZE = 8,
    RULE_Y = 27, RULE_X0 = 6, RULE_X1 = 196,
    ROW_Y = 40, ROW_PITCH = 23, MAX_ROWS = 4,
    CHIP = 20, CHIP_DX = 7,
    TIME_DX = 33, TIME_SIZE = 13,
    NAME_DX = 69, NAME_W = 46, NAME_SIZE = 8,
    BAR_DX = 118, BAR_W = 70, BAR_H = 4,
    MARK_H = 10,
    BAND_S = 3,              -- amber at 3 s or less
    POP_S = 0.35, POP_A = 0.8,
    TICK = 0.1,
}
CD.L, CD.K = L, K

local GCD_WINDOW = 1.6       -- a cooldown this short is the global cooldown alone (HudLogic's GCD_WINDOW)
local LEARN_EPS = 1.6        -- a plain cooldown that started this close to our cast is that cast's

local SETTINGS = {
    flash = { key = "gunsight.cooldowns.flash", default = true },
    min = { key = "gunsight.cooldowns.min", default = 4, min = 0, max = 60, step = 1 },
}
CD.SETTINGS = SETTINGS
if FS.Config and FS.Config.RegisterDefault then
    for _, def in pairs(SETTINGS) do FS.Config.RegisterDefault(def.key, def.default) end
end

-- The config window's sample: generic icons, no class spell. `left` 0 is a spell that just came back.
local ICONS = "Interface\\Icons\\"
CD.SAMPLE = {
    { name = "Strike", icon = ICONS .. "INV_Sword_04", len = 6, left = 2.4 },
    { name = "Guard", icon = ICONS .. "INV_Shield_06", len = 12, left = 8 },
    { name = "Rally", icon = ICONS .. "Spell_Nature_Strength", len = 60, left = 41 },
    { name = "Bolt", icon = ICONS .. "Spell_Nature_Lightning", len = 8, left = 0 },
    { name = "Mend", icon = ICONS .. "Spell_Holy_Heal", len = 10, left = 0 },
}

local logged = {}
local function LogOnce(key, msg)
    if logged[key] then return end
    logged[key] = true
    if FS.LogDegradeOnce then
        pcall(FS.LogDegradeOnce, "gunsightcooldowns_" .. key, "|cffff4488Forever STUwave|r: gunsight cooldowns: " .. tostring(msg))
    end
end

local function Secret(v) return FS.IsSecret ~= nil and FS.IsSecret(v) end
local function Num(v)
    if Secret(v) or type(v) ~= "number" or v ~= v then return nil end
    return v
end
local function Bool(v)
    if Secret(v) or type(v) ~= "boolean" then return nil end
    return v
end
local function Str(v)
    if Secret(v) or type(v) ~= "string" or v == "" then return nil end
    return v
end

local function Now() return GetTime() end

local function InLockdown()
    local ok, r = pcall(InCombatLockdown)
    return not ok or Secret(r) or r == true
end

local function Setting(def)
    local C = FS.Config
    if not (C and C.Get) then return def.default end
    local v = C.Get(def.key)
    if v == nil then return def.default end
    return v
end

-------------------------------------------------------------------------------
-- The ledger (state of every tracked spell; no frames)
-------------------------------------------------------------------------------

-- byName[name] = { name, id, icon, len (data), learned, cat, catLen, lastCast, ends (from a plain read), readyAt, cooling }
local byName = {}
local order = {}             -- names in spellbook order, for a stable sort
local catMembers = {}        -- category -> { name = true }
local listDirty = true
local listPending = false    -- a rebuild asked for in combat

local function Data() return FS.CooldownData end

local function DataLen(id)
    local d = Data()
    return d and d.len and d.len[id] or nil
end

local function DataCat(id)
    local d = Data()
    local c = d and d.cat and d.cat[id]
    if type(c) == "table" then return c[1], c[2] end
    return nil
end

local function SpellName(id)
    local fn = C_Spell and C_Spell.GetSpellName
    if not fn then return nil end
    local ok, n = pcall(fn, id)
    return ok and Str(n) or nil
end

local function SpellIcon(id)
    local fn = C_Spell and C_Spell.GetSpellTexture
    if not fn then return nil end
    local ok, t = pcall(fn, id)
    if not ok or Secret(t) then return nil end
    if type(t) == "number" or type(t) == "string" then return t end
    return nil
end

local function EachBookSpell(fn)
    local SB = C_SpellBook
    if not (SB and SB.GetNumSpellBookSkillLines and SB.GetSpellBookSkillLineInfo and SB.GetSpellBookItemInfo) then
        LogOnce("nobook", "C_SpellBook is missing, no spells are listed")
        return
    end
    local bank = (Enum and Enum.SpellBookSpellBank and Enum.SpellBookSpellBank.Player) or 0
    local spellType = (Enum and Enum.SpellBookItemType and Enum.SpellBookItemType.Spell) or 1
    local okN, n = pcall(SB.GetNumSpellBookSkillLines)
    n = okN and Num(n) or 0
    for line = 1, n do
        local ok, info = pcall(SB.GetSpellBookSkillLineInfo, line)
        if ok and type(info) == "table" and not Bool(info.shouldHide) and not Bool(info.isGuild) and Num(info.offSpecID) == nil then
            local first, count = Num(info.itemIndexOffset), Num(info.numSpellBookItems)
            if first and count then
                for slot = first + 1, first + count do
                    local ok2, item = pcall(SB.GetSpellBookItemInfo, slot, bank)
                    if ok2 and type(item) == "table" and item.itemType == spellType and not Bool(item.isPassive)
                        and not Bool(item.isOffSpec) then
                        local id = Num(item.spellID) or Num(item.actionID)
                        if id then fn(id, Str(item.name)) end
                    end
                end
            end
        end
    end
end

-- Out of combat only. Keeps the ledger of a spell that stays (its cast and learned length).
local function RebuildList()
    listDirty, listPending = false, false
    local seen = {}
    local minLen = tonumber(Setting(SETTINGS.min)) or SETTINGS.min.default
    for i = #order, 1, -1 do order[i] = nil end
    for c in pairs(catMembers) do catMembers[c] = nil end
    EachBookSpell(function(id, bookName)
        local len = DataLen(id)
        if not len then return end
        local name = SpellName(id) or bookName
        if not name or seen[name] then return end
        local e = byName[name]
        local effective = (e and e.learned) or len
        if effective < minLen then return end
        seen[name] = true
        if not e then
            e = { name = name }
            byName[name] = e
        end
        e.id, e.len = id, len
        e.icon = SpellIcon(id) or e.icon
        e.cat, e.catLen = DataCat(id)
        if e.cat then
            catMembers[e.cat] = catMembers[e.cat] or {}
            catMembers[e.cat][name] = true
        end
        e.rank = #order + 1
        order[#order + 1] = name
    end)
    for name in pairs(byName) do
        if not seen[name] then byName[name] = nil end
    end
end
CD.RebuildList = RebuildList

local function Length(e) return e.learned or e.len or 0 end

-- One plain read, out of combat or a plain isActive in combat. Returns true when the read settled the state.
local function ReadPlain(e, now, plainTiming)
    local fn = C_Spell and C_Spell.GetSpellCooldown
    if not (fn and e.id) then return false end
    local ok, info = pcall(fn, e.id)
    if not ok or type(info) ~= "table" then return false end
    local active = Bool(info.isActive)
    if active == false then
        e.ends = nil
        e.lastCast = e.lastCast and math.min(e.lastCast, now - Length(e)) or nil
        return true, true
    end
    if not plainTiming then return false end
    local start, dur = Num(info.startTime), Num(info.duration)
    if start and dur and dur > 0 then
        if dur <= GCD_WINDOW then
            e.ends = nil
            return true, true
        end
        if e.lastCast and math.abs(start - e.lastCast) <= LEARN_EPS then e.learned = dur end
        e.ends = start + dur
        return true
    end
    return false
end

-- Seconds left (> 0) while the spell is cooling, else nil.
local function Remaining(e, now, plainTiming)
    local settled, ready = ReadPlain(e, now, plainTiming)
    if settled and ready then return nil end
    local ends = e.ends
    if e.lastCast then
        local own = e.lastCast + Length(e)
        if not ends or own > ends then ends = own end
    end
    if e.catEnds and (not ends or e.catEnds > ends) then ends = e.catEnds end
    if ends and now < ends then return ends - now end
    return nil
end
CD.Remaining = Remaining

local function OnOwnCast(spellID)
    local id = Num(spellID)
    if not id then return end
    local name = SpellName(id)
    local e = name and byName[name]
    if not e then return end
    local now = Now()
    e.lastCast = now
    e.catEnds = nil
    local c, catLen = DataCat(id)
    if not c then c, catLen = DataCat(e.id) end
    if c and catLen and catMembers[c] then
        for other in pairs(catMembers[c]) do
            local o = byName[other]
            if o and o ~= e then o.catEnds = math.max(o.catEnds or 0, now + catLen) end
        end
    end
    if CD.onCast then CD.onCast() end
end
CD.OnOwnCast = OnOwnCast
CD.byName = byName

-------------------------------------------------------------------------------
-- Drawing
-------------------------------------------------------------------------------

local m = { rect = { x = 1213, y = 500, w = 202, h = 128 }, seats = {}, rows = {}, strip = {}, active = false }
CD.module = m

local function Seat(fn)
    m.seats[#m.seats + 1] = fn
    fn()
end

local function SeatAll()
    for i = 1, #m.seats do
        local ok, err = pcall(m.seats[i])
        if not ok then LogOnce("seat", err) end
    end
end

local function Label(parent, size, c, a, layer)
    local fs = parent:CreateFontString(nil, layer or "ARTWORK")
    fs:SetJustifyH("LEFT")
    if fs.SetWordWrap then fs:SetWordWrap(false) end
    Seat(function() FS.Theme.ApplyMono(fs, ui(size), { c[1], c[2], c[3], a }) end)
    return fs
end

local function TipGate() return Gunsight.IsActive == nil or Gunsight.IsActive() end

local function BuildChip(parent, size, ring)
    local Theme, FH = FS.Theme, FS.FrameHelpers
    local f = CreateFrame("Frame", nil, parent)
    f:SetFrameLevel(parent:GetFrameLevel() + 1)
    if FH and FH.AttachSpellTooltip then FH.AttachSpellTooltip(f, { gate = TipGate }) end
    f:EnableMouse(false)
    f:SetSize(ui(size), ui(size))
    local icon = f:CreateTexture(nil, "ARTWORK")
    icon:SetAllPoints(f)
    f.icon = icon
    Theme.SkinButton(f, { borderColor = ring })
    local seat = FH and (FH.SeatAuraTile or FH.SeatCutIcon)
    if seat then seat(f) end
    local c = (f.fsSkin and f.fsSkin.chamfer) or 6
    local MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
    local path = c == 6 and Theme.SLICE_CUT2_FILL_TEXTURE or (MEDIA .. "slice_cut2_fill_c" .. c .. ".tga")
    local pop = Theme.AddSliceTexture(f, path, { K.white[1], K.white[2], K.white[3], 0 }, "OVERLAY", 2)
    Theme.ApplyNineSlice(pop, c)
    pop:Hide()
    local chip = { frame = f, pop = pop, size = size }
    Seat(function() f:SetSize(ui(size), ui(size)) end)
    return chip
end

local function Ring(chip, c, glowA)
    local skin = chip.frame.fsSkin
    if not skin then return end
    if skin.border and skin.border.ring then skin.border.ring:SetVertexColor(c[1], c[2], c[3], 1) end
    if skin.glow then
        local scaled = FS.Theme and FS.Theme.GlowScaled
        skin.glow:SetVertexColor(c[1], c[2], c[3], scaled and scaled(glowA) or glowA)
    end
end

local function SetIcon(chip, e)
    if chip.iconOf == e.name then return end
    chip.iconOf = e.name
    local FH = FS.FrameHelpers
    if e.icon and FH and FH.SetSpellIcon then FH.SetSpellIcon(chip.frame.icon, e.icon)
    elseif e.icon then chip.frame.icon:SetTexture(e.icon) end
    if FH and FH.SetTipSpell then FH.SetTipSpell(chip.frame, e.id, e.name) end
end

local function BuildRow(i)
    local rf = CreateFrame("Frame", nil, m.body)
    rf:SetFrameLevel(m.body:GetFrameLevel() + 1)
    rf:EnableMouse(false)
    local row = { frame = rf }
    row.chip = BuildChip(rf, L.CHIP, K.violet)
    row.time = Label(rf, L.TIME_SIZE, K.white, 1)
    row.name = Label(rf, L.NAME_SIZE, K.muted, 1)
    row.track = rf:CreateTexture(nil, "ARTWORK", nil, 0)
    row.track:SetColorTexture(K.track[1], K.track[2], K.track[3], 1)
    row.fill = rf:CreateTexture(nil, "ARTWORK", nil, 1)
    row.mark = rf:CreateTexture(nil, "ARTWORK", nil, 2)
    row.mark:SetColorTexture(K.cyan[1], K.cyan[2], K.cyan[3], 1)
    rf:Hide()
    Seat(function()
        local x = m.rect.x
        local cy = m.rect.y + L.ROW_Y + L.ROW_PITCH * (i - 1)
        Point(row.chip.frame, "CENTER", x + L.CHIP_DX + L.CHIP / 2, cy)
        Point(row.time, "LEFT", x + L.TIME_DX, cy)
        Point(row.name, "LEFT", x + L.NAME_DX, cy)
        row.name:SetWidth(ui(L.NAME_W))
        Point(row.track, "LEFT", x + L.BAR_DX, cy)
        row.track:SetSize(ui(L.BAR_W), ui(L.BAR_H))
        Point(row.fill, "LEFT", x + L.BAR_DX, cy)
        row.fill:SetSize(ui(math.max(row.w or 0, 0.01)), ui(L.BAR_H))
        Point(row.mark, "CENTER", x + L.BAR_DX + L.BAR_W, cy)
        row.mark:SetSize(ui(1), ui(L.MARK_H))
    end)
    return row
end

local function BuildStripChip(i)
    local chip = BuildChip(m.body, L.STRIP_CHIP, K.cyan)
    chip.frame:Hide()
    Seat(function()
        Point(chip.frame, "CENTER", m.rect.x + L.STRIP_DX + L.STRIP_CHIP / 2 + L.STRIP_PITCH * (i - 1), m.rect.y + L.STRIP_Y)
    end)
    return chip
end

local function Build(host)
    local Theme = FS.Theme
    if not (Theme and Theme.SkinButton and Theme.ApplyMono and Theme.AddSliceTexture and Theme.ApplyNineSlice) then
        error("Theme is missing")
    end
    m.frame = CreateFrame("Frame", "ForeverSTUwaveGunsightCooldowns", host)
    m.frame:SetSize(1, 1)
    m.frame:SetPoint("CENTER", Gunsight.root, "CENTER", 0, 0)
    m.body = CreateFrame("Frame", nil, m.frame)
    m.body:SetSize(1, 1)
    m.body:SetPoint("CENTER", m.frame, "CENTER", 0, 0)
    m.ready = Label(m.body, L.READY_SIZE, K.cyan, 1)
    m.ready:SetJustifyH("RIGHT")
    m.ready:SetText("READY")
    m.rule = m.body:CreateTexture(nil, "BACKGROUND")
    m.rule:SetColorTexture(K.violet[1], K.violet[2], K.violet[3], 0.55)
    Seat(function()
        Point(m.ready, "RIGHT", m.rect.x + L.READY_DX, m.rect.y + L.STRIP_Y)
        Point(m.rule, "LEFT", m.rect.x + L.RULE_X0, m.rect.y + L.RULE_Y)
        m.rule:SetSize(ui(L.RULE_X1 - L.RULE_X0), ui(1))
    end)
    for i = 1, L.MAX_ROWS do m.rows[i] = BuildRow(i) end
    for i = 1, L.STRIP_MAX do m.strip[i] = BuildStripChip(i) end
    m.built = true
    return m.frame
end

-- Time text, built once so a steady frame allocates nothing.
local TENTHS, SECONDS, MINUTES = {}, {}, {}
for i = 0, 30 do TENTHS[i] = string.format("%.1fs", i / 10) end
for i = 0, 99 do SECONDS[i] = i .. "s" end
for i = 1, 99 do MINUTES[i] = i .. "m" end
local function FormatTime(rem)
    if rem < L.BAND_S then return TENTHS[math.max(0, math.floor(rem * 10 + 0.5))] end
    if rem < 99.5 then return SECONDS[math.floor(rem + 0.5)] end
    local mins = math.floor(rem / 60 + 0.5)
    if mins > 99 then mins = 99 end
    return MINUTES[math.max(1, mins)]
end
CD.FormatTime = FormatTime

local function PaintRow(row, e, rem, len)
    SetIcon(row.chip, e)
    local band = rem <= L.BAND_S
    if row.band ~= band or row.of ~= e.name then
        row.band, row.of = band, e.name
        local c = band and K.amber or K.white
        row.time:SetTextColor(c[1], c[2], c[3], 1)
        local f = band and K.amber or K.violet
        row.fill:SetColorTexture(f[1], f[2], f[3], 1)
        Ring(row.chip, band and K.amber or K.violet, band and 0.45 or 0.25)
        row.name:SetText(string.upper(e.name))
    end
    local text = FormatTime(rem)
    if row.text ~= text then
        row.text = text
        row.time:SetText(text)
    end
    local w = L.BAR_W * math.max(0, math.min(1, 1 - rem / (len > 0 and len or 1)))
    if not row.w or math.abs(row.w - w) >= 0.05 then
        row.w = w
        row.fill:SetWidth(ui(math.max(w, 0.01)))
    end
    if not row.frame:IsShown() then row.frame:Show() end
end

local function ParkRow(row)
    if row.frame:IsShown() then row.frame:Hide() end
    row.of, row.text, row.w, row.band = nil, nil, nil, nil
end

local function StartPop(chip, now)
    if not Setting(SETTINGS.flash) then return end
    chip.popAt = now
    chip.pop:SetVertexColor(K.white[1], K.white[2], K.white[3], L.POP_A)
    chip.pop:Show()
end

local function StepPop(chip, now)
    if not chip.popAt then return false end
    local age = now - chip.popAt
    if age >= L.POP_S then
        chip.popAt = nil
        chip.pop:Hide()
        return false
    end
    chip.pop:SetVertexColor(K.white[1], K.white[2], K.white[3], L.POP_A * (1 - age / L.POP_S))
    return true
end

-- The entries to draw: { e, rem, len } cooling (soonest first) and the ones back (newest first).
local cooling, back = {}, {}
local function ByRem(a, b)
    if a.rem ~= b.rem then return a.rem < b.rem end
    return (a.e.rank or 0) < (b.e.rank or 0)
end
local function ByReady(a, b)
    if a.readyAt ~= b.readyAt then return a.readyAt > b.readyAt end
    return (a.rank or 0) < (b.rank or 0)
end

local slots = {}
for i = 1, 64 do slots[i] = {} end

local function Collect(now)
    for i = #cooling, 1, -1 do cooling[i] = nil end
    for i = #back, 1, -1 do back[i] = nil end
    if m.sample then
        for i, s in ipairs(m.sample) do
            local left = s.ends - now
            if left > 0 then
                local slot = slots[i]
                slot.e, slot.rem, slot.len = s, left, s.len
                cooling[#cooling + 1] = slot
                s.cooling = true
            else
                if s.cooling then s.cooling, s.readyAt, s.fresh = false, now, true end
                back[#back + 1] = s
            end
        end
    else
        local plain = not InLockdown()
        local n = 0
        for _, name in ipairs(order) do
            local e = byName[name]
            local rem = e and Remaining(e, now, plain)
            if rem then
                n = n + 1
                local slot = slots[n]
                if slot then
                    slot.e, slot.rem, slot.len = e, rem, Length(e)
                    cooling[#cooling + 1] = slot
                end
                e.cooling = true
            elseif e then
                if e.cooling then e.cooling, e.readyAt, e.fresh = false, now, true end
                if e.readyAt then back[#back + 1] = e end
            end
        end
    end
    table.sort(cooling, ByRem)
    table.sort(back, ByReady)
end

local ticker
local function Paint()
    if not m.built then return false end
    local now = Now()
    Collect(now)
    for i = 1, L.MAX_ROWS do
        local s = cooling[i]
        if s then PaintRow(m.rows[i], s.e, s.rem, s.len) else ParkRow(m.rows[i]) end
    end
    for i = 1, L.STRIP_MAX do
        local chip, e = m.strip[i], back[i]
        if e then
            SetIcon(chip, e)
            if e.fresh then
                e.fresh = nil
                StartPop(chip, now)
            end
            if not chip.frame:IsShown() then chip.frame:Show() end
        else
            chip.popAt = nil
            chip.pop:Hide()
            if chip.frame:IsShown() then chip.frame:Hide() end
        end
    end
    local any = #cooling > 0 or #back > 0
    if any then m.body:Show() else m.body:Hide() end
    return #cooling > 0
end
CD.Paint = Paint

local function StopTicking()
    if ticker then ticker:SetScript("OnUpdate", nil) end
    m.ticking = false
end

local function StartTicking()
    if m.ticking or not m.active then return end
    ticker = ticker or CreateFrame("Frame")
    m.ticking, m.acc = true, L.TICK
    ticker:SetScript("OnUpdate", function(_, elapsed)
        local now = Now()
        m.acc = m.acc + elapsed
        local live = true
        if m.acc >= L.TICK then
            m.acc = 0
            local ok, r = pcall(Paint)
            if not ok then LogOnce("paint", r) end
            live = ok and r
        end
        local popping = false
        for i = 1, L.STRIP_MAX do
            if StepPop(m.strip[i], now) then popping = true end
        end
        if not live and not popping then StopTicking() end
    end)
end

local function Wake()
    if not m.active then return end
    local ok, r = pcall(Paint)
    if not ok then LogOnce("paint", r) end
    StartTicking()
end
CD.onCast = function()
    if m.active then Wake() end
end

local function StartSample()
    local now = Now()
    m.sample = {}
    for i, s in ipairs(CD.SAMPLE) do
        m.sample[i] = { name = s.name, icon = s.icon, len = s.len, ends = now + s.left, rank = i,
            readyAt = s.left <= 0 and (now - i) or nil, cooling = s.left > 0 }
    end
    Wake()
    return true
end

local function EndSample()
    if not m.sample then return end
    m.sample = nil
    for i = 1, L.STRIP_MAX do m.strip[i].iconOf = nil end
    for i = 1, L.MAX_ROWS do m.rows[i].chip.iconOf = nil end
    Wake()
end

-------------------------------------------------------------------------------
-- Events and registration
-------------------------------------------------------------------------------

local events = CreateFrame("Frame")
events:RegisterEvent("PLAYER_LOGIN")
events:RegisterEvent("SPELLS_CHANGED")
events:RegisterEvent("PLAYER_REGEN_ENABLED")
events:RegisterEvent("PLAYER_REGEN_DISABLED")
events:RegisterEvent("SPELL_UPDATE_COOLDOWN")
if events.RegisterUnitEvent then
    events:RegisterUnitEvent("UNIT_SPELLCAST_SUCCEEDED", "player")
else
    events:RegisterEvent("UNIT_SPELLCAST_SUCCEEDED")
end
events:SetScript("OnEvent", function(_, event, a1, _, a3)
    if event == "UNIT_SPELLCAST_SUCCEEDED" then
        if a1 == "player" then OnOwnCast(a3) end
        return
    end
    if event == "PLAYER_REGEN_DISABLED" then
        EndSample()
        return
    end
    if event == "SPELLS_CHANGED" or event == "PLAYER_LOGIN" then listDirty = true end
    if listDirty then
        if InLockdown() then listPending = true else RebuildList() end
    end
    if m.active then Wake() end
end)

if FS.Config and FS.Config.OnChange then
    FS.Config.OnChange(SETTINGS.min.key, function()
        listDirty = true
        if not InLockdown() then RebuildList() end
        if m.active then Wake() end
    end)
end

local spec = {
    build = Build,
    seat = function(rect)
        m.rect.x, m.rect.y, m.rect.w, m.rect.h = rect.x, rect.y, rect.w, rect.h
        SeatAll()
    end,
    onShow = function(area)
        m.active, m.area = true, area
        if listDirty and not InLockdown() then RebuildList() end
        Wake()
    end,
    onHide = function()
        m.active, m.area = false, nil
        m.sample = nil
        StopTicking()
        if m.built then
            for i = 1, L.MAX_ROWS do ParkRow(m.rows[i]) end
            for i = 1, L.STRIP_MAX do
                m.strip[i].popAt = nil
                m.strip[i].pop:Hide()
                m.strip[i].frame:Hide()
            end
            m.body:Hide()
        end
    end,
    preview = {
        show = function() return StartSample() end,
        hide = function() EndSample() end,
    },
}

if FS.GunsightAreas and FS.GunsightAreas.RegisterModule then
    CD.registered = FS.GunsightAreas.RegisterModule("cooldowns", spec) and true or false
end
