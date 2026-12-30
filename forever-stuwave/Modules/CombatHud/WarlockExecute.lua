-- Forever STUwave: the Warlock execute alert for Demonology's Decimation (design mockup "Warlock Execute Alert", concept C)
--
-- TWO STAGES, one place above the character.
--   * RANGE: the target is at or under 35 percent health. Violet EXECUTE. Health is secret, so nothing here compares it: an
--     engine curve over the target's health percent (0 at 40 percent and above, 1 at 35 percent and below, 0 when dead) is
--     handed straight to the range stage's SetAlpha, and the plate fades in by itself. No sound and no ring burst, because
--     nothing in the addon knows the moment.
--   * LIT: Decimation is up (Soul Fire is fast and needs no shard). Green SOUL FIRE, three ring pulses, one sound and a 10 s
--     drain. It replaces the range stage.
--
-- THE PROC is the HudProfiles `decimation` proc, read from the Hud's pushed state (FS.Hud.Subscribe): no second detector. A
-- secret or missing answer is "not lit". The drain is our own clock from the moment the proc was first seen; when it runs out
-- the alert goes even if the proc still reads up, and it lights again only after the proc has gone down once.
--
-- ONLY WITH THE TALENT (440870). A spellbook that cannot be read, or says no, shows nothing. A Warlock only; with the Gunsight
-- HUD module or switch off nothing shows either (the proc comes from that module's state).
--
-- TWO LOOKS behind the "Style" setting.
--   * Bars (default): the totem gone callout plate (228 x 34 design px, TotemAlert.lua's build), violet then green, with a
--     9 x 9 pixel skull or flame, violet smoke drifting up off it in range and fel fire licking off its top edge while lit.
--   * 8-bit: the Warrior power-up pop up family on its 150 x 96 sprite px canvas: a rune circle, a horned head, the title in
--     the same rune cut font and, while lit, the drain bar. Art: tools/assets/generate_warlock_execute.py, one atlas,
--     nearest sampling, one texel a whole number of physical pixels.
--
-- Plain frames only, so everything is legal in combat. One OnUpdate (30 Hz) on a driver frame, only while lit, while the range
-- stage has a living hostile target and motion is on, or while a sample plays. A tick makes no tables and no strings.
-- UNVERIFIED in game: the curve on UnitHealthPercent, the talent id in the spellbook, the proc signal, the NEAREST filter.

local _, FS = ...

local X = {}
FS.WarlockExecute = X

local TALENT_ID = 440870
local ATLAS = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\warlock_execute.tga"
local ATLAS_SIZE = 256
local PROC_KEY = "decimation"
local PAGE, TAB = "classmod", "warlock"
local DRAIN_S = 10
local AMBER_S = 1.5
local STEP_S = 1 / 30

local SETTINGS = {
    enabled = { key = "gunsight.warlock.execute", default = true, label = "Execute alert",
        tip = "For Demonology with Decimation. A violet EXECUTE when your target is at 35 percent health or less, then a green "
            .. "SOUL FIRE with a 10 s bar while Decimation is up. Move it in the layout editor." },
    style = { key = "gunsight.warlock.execute.style", default = "bars", label = "Style", values = { "bars", "8bit" },
        text = { bars = "Bars", ["8bit"] = "8-bit" },
        tip = "Bars is a small plate with smoke and green fire. 8-bit is a big retro pop up with a demon head." },
    range = { key = "gunsight.warlock.execute.range", default = true, label = "Show the 35 percent warning",
        tip = "The violet EXECUTE stage. It fades in between 40 and 35 percent. Off leaves only SOUL FIRE." },
    sound = { key = "gunsight.warlock.execute.sound", default = true, label = "Play a sound",
        tip = "One sound when SOUL FIRE shows. The violet stage is always silent." },
    motion = { key = "gunsight.warlock.execute.motion", default = true, label = "Motion and particles",
        tip = "Smoke, green fire, ring pulses and the moving 8-bit art. Reduced motion turns these off too." },
}
X.SETTINGS = SETTINGS
X.ORDER = { "enabled", "style", "range", "sound", "motion" }
X.LAYOUT_ID = "warlockexecute"
X.KEY_X, X.KEY_Y = "gunsight.warlock.execute.x", "gunsight.warlock.execute.y"
-- the alert's centre from the screen's centre, design px: the Warrior power-up alerts' seat
local SEAT_X, SEAT_Y = -6, 240

if FS.Config and FS.Config.RegisterDefault then
    for _, name in ipairs(X.ORDER) do FS.Config.RegisterDefault(SETTINGS[name].key, SETTINGS[name].default) end
end

local IsSecret = FS.IsSecret or function() return false end

local logged = {}
local function LogOnce(key, msg)
    if logged[key] then return end
    logged[key] = true
    if FS.LogDegradeOnce then
        pcall(FS.LogDegradeOnce, "warlockexecute_" .. key, "|cffff4488Forever STUwave|r: execute alert: " .. tostring(msg))
    end
end

-------------------------------------------------------------------------------
-- The mockup's numbers
-------------------------------------------------------------------------------

local VIOLET = { 0.659, 0.333, 0.969 }          -- #a855f7
local GREEN = { 0.224, 1, 0.078 }               -- #39ff14
local AMBER = { 1, 0.714, 0.282 }               -- #ffb648
local PALE_GREEN = { 0.847, 1, 0.784 }          -- #d8ffc8
local PALE_AMBER = { 1, 0.914, 0.659 }          -- #ffe9a8
local PALE_VIOLET = { 0.953, 0.816, 1 }         -- #f3d0ff
local PANEL = { 0.082, 0.047, 0.149 }           -- #150c26, the drain bar's well
local WHITE = { 1, 1, 1, 1 }

-- the plate, design px (the totem gone callout's, TotemAlert.lua)
local PLATE = {
    w = 228, h = 34, fillMix = 0.24, accentW = 3.5, accentTop = 8, accentTrim = 16, tile = 26, tileX = 9, tileY = 4,
    tileMix = 0.16, glyph = 18, textX = 42, textW = 180, nameMid = 11.4, subMid = 24.7, nameSize = 13, subSize = 9.5,
    drainW = 178, drainH = 2, drainBack = 0.22, glow = 0.6,
}
local PLATE_RINGS = { { 4, 0.6 }, { 9, 0.28 }, { 14, 0.14 } }
local PULSES, PULSE_S = 3, 0.5
local SMOKE_N, FIRE_N = 6, 40

local GLYPHS = {
    skull = { "..XXXXX..", ".XXXXXXX.", "XXXXXXXXX", "X..XXX..X", "X..XXX..X", "XXXX.XXXX", ".XXXXXXX.", "..X.X.X..",
        "..XXXXX.." },
    flame = { "....X....", "...XX....", "...XXX...", "..XXXX.X.", ".XXXXXXX.", ".XXX.XXX.", "XXX...XXX", "XXX...XXX",
        ".XX...XX.", "..XXXXX.." },
}

-- the 8-bit canvas (sprite px) and the atlas cells, mirrored from the generator: { tx, ty, w, h, canvas x, canvas y }
local ART = {
    demon_range = { 1, 1, 50, 54 }, demon_lit = { 53, 1, 47, 55 },
    ring_vi = { 102, 1, 74, 74 }, ring_gr = { 178, 1, 74, 74 },
    siderune = { 122, 146, 7, 9 },
    t_exec = { 1, 80, 85, 18, 33, 61 }, t_fire = { 1, 102, 101, 18, 25, 61 }, t_fire_am = { 1, 124, 101, 18, 25, 61 },
}
for i = 1, 16 do ART["rune" .. i] = { 1 + (i - 1) * 7, 146, 5, 5 } end
X.ART = ART
local CANVAS = {
    w = 150, h = 96, spx = 2.5, mx = 75, my = 24,
    ringX = 38, ringY = -12, ringMidX = 74.5, ringMidY = 24.5, runeR = 30.5,
    -- where each head's face is mirrored, in its own px: that column goes on the circle's middle, not the art's outer box
    faceRange = 23.5, faceLit = 22.5,
    emblemTop = -3, wordY = 62, execW = 82, fireW = 98, barW = 100, barY = 85,
}
X.CANVAS = CANVAS

local SHAKE_X, SHAKE_Y = { 3, -3, 2, -2, 1, -1 }, { -2, 2, -1, 1, 0, 0 }
local IMPACT = 0.16

local function Frac(v) return v - math.floor(v) end
local function Rnd(i) return Frac(math.sin(i * 127.1 + 311.7) * 43758.5453) end
local function Clamp(v) if v < 0 then return 0 elseif v > 1 then return 1 end return v end

local SECONDS = {}                               -- "FREE AND FAST 0.0s" to "10.0s", made once
for i = 0, DRAIN_S * 10 do SECONDS[i] = string.format("FREE AND FAST %.1fs", i / 10) end

-------------------------------------------------------------------------------
-- Settings, class, talent
-------------------------------------------------------------------------------

local function Get(def)
    local C = FS.Config
    if C and C.Get then
        local v = C.Get(def.key)
        if type(v) == type(def.default) then return v end
    end
    return def.default
end

local function Style() return Get(SETTINGS.style) == "8bit" and "8bit" or "bars" end

local function Reduced()
    local db = _G.ForeverSTUwaveDB
    return type(db) == "table" and db.reducedMotion == true
end

local function Motion() return Get(SETTINGS.motion) and not Reduced() end

function X.Applies()
    if type(UnitClass) ~= "function" then return false end
    local ok, _, token = pcall(UnitClass, "player")
    return ok and not IsSecret(token) and token == "WARLOCK"
end

local function ReadTalent()
    local H = FS.FrameHelpers
    if not (H and H.IsKnownSpellId) then return false end
    local ok, known = pcall(H.IsKnownSpellId, TALENT_ID, false)
    return ok and not IsSecret(known) and known == true
end

-------------------------------------------------------------------------------
-- State
-------------------------------------------------------------------------------

local root, driver, rangeStage, litStage
local looks = {}                                 -- look name -> { range = view, lit = view }
local talent = false
local procAt                                     -- GetTime the proc was first seen up; nil while it is down
local mode = { range = false, lit = false }      -- what is on screen
local driving, previewing, inited, hudOn = false, false, false, false
local previewKind                                -- "loop" | "still"
local acc = 0
local loop = { phase = nil, at = 0 }
local curve, curveBroken
local Sync                                       -- forward

local function Scale() return (FS.Layout and FS.Layout.Scale and FS.Layout.Scale()) or 1 end

local function AlertScale()
    local A = FS.GunsightAreas
    local v = A and A.AlertScale and A.AlertScale()
    if type(v) == "number" and v > 0 and v - v == 0 then return v end
    return 1
end

local function PerUnit()
    local H = FS.FrameHelpers
    local v = H and H.PixelsPerUnit and H.PixelsPerUnit(root)
    if type(v) == "number" and v > 0 then return v end
    return 1
end

-------------------------------------------------------------------------------
-- The range curve
-------------------------------------------------------------------------------

local function Curve()
    if curve ~= nil then return curve end
    curve = false
    local util, enum = _G.C_CurveUtil, _G.Enum
    if util and util.CreateCurve and enum and enum.LuaCurveType then
        local ok, built = pcall(function()
            local c = util.CreateCurve()
            c:SetType(enum.LuaCurveType.Linear)
            c:AddPoint(0, 0)                     -- dead: hidden
            c:AddPoint(0.0005, 1)
            c:AddPoint(0.35, 1)
            c:AddPoint(0.40, 0)
            c:AddPoint(1, 0)
            return c
        end)
        if ok then curve = built end
    end
    return curve
end

local function CanRange()
    return not curveBroken and Curve() ~= false and type(_G.UnitHealthPercent) == "function"
end

-- The one health read: the engine's answer (secret in a fight) goes to the setter and nowhere else.
local function ApplyRangeAlpha()
    local ok, alpha = pcall(_G.UnitHealthPercent, "target", false, curve)
    if ok and type(alpha) == "number" and pcall(rangeStage.SetAlpha, rangeStage, alpha) then return end
    rangeStage:SetAlpha(0)
    if not ok then
        curveBroken = true
        LogOnce("curve", "the client refused the health curve, the 35 percent warning is off")
    end
end

local function PlainAnswer(fn, ...)
    if type(fn) ~= "function" then return nil end
    local ok, v = pcall(fn, ...)
    if not ok or IsSecret(v) then return nil end
    return v and true or false
end

local function HostileTarget()
    return PlainAnswer(_G.UnitExists, "target") == true
        and PlainAnswer(_G.UnitCanAttack, "player", "target") == true
        and PlainAnswer(_G.UnitIsDeadOrGhost, "target") == false
end

-------------------------------------------------------------------------------
-- The Bars look
-------------------------------------------------------------------------------

local function Ground()
    local c = FS.Theme and FS.Theme.COLOR_HUD_SCRIM
    return type(c) == "table" and c or { 0.051, 0.024, 0.125 }
end

local function Mix(a, b, t)
    return a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t
end

local function Solid(frame, layer, sub)
    local t = frame:CreateTexture(nil, layer, nil, sub)
    t:Hide()
    return t
end

local function BuildBars(stage, lit)
    local T = FS.Theme
    local c = lit and GREEN or VIOLET
    local v = { frame = CreateFrame("Frame", nil, stage), lit = lit, color = c, rings = {}, specks = {}, glyph = {} }
    v.frame:SetAllPoints(stage)
    local plate = CreateFrame("Frame", nil, v.frame)
    plate:SetPoint("CENTER", v.frame, "CENTER", 0, 0)
    v.plate = plate
    plate.glow = T.AddCut2Texture(plate, T.SLICE_CUT2_GLOW_TEXTURE, WHITE, "BACKGROUND", -8, -T.SLICE_CUT2_GLOW_PAD)
    plate.fill = T.AddCut2Texture(plate, T.SLICE_CUT2_FILL_TEXTURE, WHITE, "BACKGROUND", -7)
    plate.border = T.AddCut2Texture(plate, T.SLICE_CUT2_OUTLINE_TEXTURE, WHITE, "BORDER")
    for i = 1, #PLATE_RINGS do
        v.rings[i] = T.AddCut2Texture(plate, T.SLICE_CUT2_OUTLINE_TEXTURE, WHITE, "BACKGROUND", -6)
        v.rings[i]:SetVertexColor(c[1], c[2], c[3], PLATE_RINGS[i][2])
        v.rings[i]:SetAlpha(0)
    end
    plate.accent = plate:CreateTexture(nil, "ARTWORK")
    plate.accent:SetColorTexture(c[1], c[2], c[3], 1)
    local tile = CreateFrame("Frame", nil, plate)
    v.tile = tile
    tile.fill = T.AddCut2Texture(tile, T.SLICE_CUT2_FILL_TEXTURE, WHITE, "BACKGROUND")
    tile.ring = T.AddCut2Texture(tile, T.SLICE_CUT2_OUTLINE_TEXTURE, WHITE, "BORDER")
    v.rows = GLYPHS[lit and "flame" or "skull"]
    for y, row in ipairs(v.rows) do
        for x = 1, #row do
            if row:sub(x, x) == "X" then
                local t = tile:CreateTexture(nil, "ARTWORK")
                t:SetColorTexture(c[1], c[2], c[3], 1)
                v.glyph[#v.glyph + 1] = { tex = t, x = x - 1, y = y - 1 }
            end
        end
    end
    v.name = plate:CreateFontString(nil, "OVERLAY")
    v.sub = plate:CreateFontString(nil, "OVERLAY")
    if lit then
        plate.back = plate:CreateTexture(nil, "ARTWORK")
        plate.back:SetColorTexture(c[1], c[2], c[3], PLATE.drainBack)
        plate.drain = plate:CreateTexture(nil, "ARTWORK", nil, 1)
        plate.drain:SetColorTexture(c[1], c[2], c[3], 1)
    end
    for i = 1, (lit and FIRE_N or SMOKE_N) do
        -- under the plate (the stage frame is below it), so a speck shows only once it is above the top edge
        v.specks[i] = Solid(v.frame, "BACKGROUND", -8)
    end
    plate.fill:SetVertexColor(Mix(Ground(), c, PLATE.fillMix))
    plate.border:SetVertexColor(c[1], c[2], c[3], 1)
    plate.glow:SetVertexColor(c[1], c[2], c[3], PLATE.glow)
    tile.fill:SetVertexColor(Mix(Ground(), c, PLATE.tileMix))
    tile.ring:SetVertexColor(c[1], c[2], c[3], 1)
    return v
end

-- Sizes and offsets at the layout and alert scales; glyph cells and specks sit on whole physical pixels.
local function SeatBars(v, s, ppu)
    local P, T, plate = PLATE, FS.Theme, v.plate
    v.s, v.ppu = s, ppu
    plate:SetSize(P.w * s, P.h * s)
    for i, ring in ipairs(v.rings) do
        local off = PLATE_RINGS[i][1] * s
        ring:ClearAllPoints()
        ring:SetPoint("TOPLEFT", plate, "TOPLEFT", -off, off)
        ring:SetPoint("BOTTOMRIGHT", plate, "BOTTOMRIGHT", off, -off)
    end
    plate.accent:ClearAllPoints()
    plate.accent:SetPoint("TOPLEFT", plate, "TOPLEFT", 0, -P.accentTop * s)
    plate.accent:SetSize(P.accentW * s, (P.h - P.accentTrim) * s)
    v.tile:SetSize(P.tile * s, P.tile * s)
    v.tile:ClearAllPoints()
    v.tile:SetPoint("TOPLEFT", plate, "TOPLEFT", P.tileX * s, -P.tileY * s)
    local cell = math.max(1, math.floor(P.glyph / 9 * s * ppu + 0.5)) / ppu
    local left = (P.tile * s - 9 * cell) / 2
    local top = (P.tile * s - #v.rows * cell) / 2
    for _, g in ipairs(v.glyph) do
        g.tex:SetSize(cell, cell)
        g.tex:ClearAllPoints()
        g.tex:SetPoint("TOPLEFT", v.tile, "TOPLEFT", left + g.x * cell, -(top + g.y * cell))
    end
    T.ApplyMono(v.name, math.floor(P.nameSize * s + 0.5), WHITE)
    T.ApplyMono(v.sub, math.floor(P.subSize * s + 0.5), v.color)
    for _, fs in ipairs({ v.name, v.sub }) do
        fs:SetWidth(P.textW * s)
        if fs.SetWordWrap then fs:SetWordWrap(false) end
        fs:SetJustifyH("LEFT")
        fs:ClearAllPoints()
    end
    v.name:SetPoint("LEFT", plate, "TOPLEFT", P.textX * s, -P.nameMid * s)
    v.sub:SetPoint("LEFT", plate, "TOPLEFT", P.textX * s, -P.subMid * s)
    v.name:SetText(v.lit and "SOUL FIRE" or "EXECUTE")
    v.sub:SetText(v.lit and SECONDS[DRAIN_S * 10] or "SHADOW BOLT FOR DECIMATION")
    v.shown = nil
    if v.lit then
        plate.back:ClearAllPoints()
        plate.back:SetPoint("BOTTOMLEFT", plate, "BOTTOMLEFT", P.textX * s, 1 * s)
        plate.back:SetSize(P.drainW * s, P.drainH * s)
        plate.drain:ClearAllPoints()
        plate.drain:SetPoint("BOTTOMLEFT", plate, "BOTTOMLEFT", P.textX * s, 1 * s)
        plate.drain:SetSize(P.drainW * s, P.drainH * s)
    end
end

local function Snap(v, ppu) return math.floor(v * ppu + 0.5) / ppu end

local function Speck(tex, view, x, y, size, color, alpha)
    local ppu = view.ppu
    local side = math.max(1, math.floor(size * view.s * ppu + 0.5)) / ppu
    tex:SetColorTexture(color[1], color[2], color[3], alpha)
    tex:SetSize(side, side)
    tex:ClearAllPoints()
    tex:SetPoint("TOPLEFT", view.plate, "TOPLEFT", Snap(x * view.s, ppu), Snap(-y * view.s, ppu))
    tex:Show()
end

local function HideAll(list) for i = 1, #list do list[i]:Hide() end end

-- t: seconds (the range stage runs on the clock, the lit one from the proc); rem: seconds left while lit
local function PaintBars(v, t, rem, motion)
    local plate, c = v.plate, v.color
    if v.lit then
        local tenths = math.floor(Clamp(rem / DRAIN_S) * DRAIN_S * 10 + 0.5)
        if v.shown ~= tenths then
            v.shown = tenths
            v.sub:SetText(SECONDS[tenths])
        end
        local frac = Clamp(rem / DRAIN_S)
        if frac > 0 then
            plate.drain:SetWidth(PLATE.drainW * v.s * frac)
            plate.drain:Show()
        else
            plate.drain:Hide()
        end
        local pulse = 0
        if motion and t < PULSES * PULSE_S then pulse = 1 - (t % PULSE_S) / PULSE_S end
        for _, ring in ipairs(v.rings) do ring:SetAlpha(pulse) end
        -- the flame's upper rows gutter ten times a second
        local tick = math.floor(t * 10)
        for _, g in ipairs(v.glyph) do
            local a = 1
            if motion and g.y < 4 and Rnd(g.x * 3 + g.y + tick) < 0.35 then a = 0.35 end
            g.tex:SetAlpha(a)
        end
        if not motion then return HideAll(v.specks) end
        for i = 1, #v.specks do
            local k = i - 1
            local life = 0.9 + Rnd(k) * 0.6
            local ph = ((t * (1 + Rnd(k + 9) * 0.5)) + Rnd(k + 3) * life) % life / life
            local size = ph < 0.3 and 2.4 or ph < 0.7 and 1.8 or 1.2
            Speck(v.specks[i], v, 8 + Rnd(k + 5) * (PLATE.w - 16), -ph * 12, size, ph < 0.25 and PALE_GREEN or c, 1 - ph)
        end
    else
        plate.border:SetAlpha(motion and (0.62 + 0.38 * (0.5 + 0.5 * math.sin(t * 2.2))) or 1)
        if not motion then return HideAll(v.specks) end
        for i = 1, #v.specks do
            local k = i - 1
            local ph = (t * 0.35 + k / SMOKE_N) % 1
            Speck(v.specks[i], v, 14 + Rnd(k) * (PLATE.w - 28) + math.sin(t * 1.5 + k) * 2, -ph * 10, 1.6, c, 0.55 * (1 - ph))
        end
    end
end

-------------------------------------------------------------------------------
-- The 8-bit look
-------------------------------------------------------------------------------

local function Sprite(frame, name, layer, sub)
    local a = ART[name]
    local t = frame:CreateTexture(nil, layer, nil, sub)
    if not pcall(t.SetTexture, t, ATLAS, "CLAMP", "CLAMP", "NEAREST") then t:SetTexture(ATLAS) end
    t:SetTexCoord(a[1] / ATLAS_SIZE, (a[1] + a[3]) / ATLAS_SIZE, a[2] / ATLAS_SIZE, (a[2] + a[4]) / ATLAS_SIZE)
    return { tex = t, w = a[3], h = a[4] }
end

local function Block(frame, layer, sub)
    return { tex = frame:CreateTexture(nil, layer, nil, sub), w = 1, h = 1 }
end

local function BuildBit(stage, lit)
    local c = lit and GREEN or VIOLET
    local v = { frame = CreateFrame("Frame", nil, stage), lit = lit, color = c, runes = {}, embers = {}, parts = {} }
    v.frame:SetAllPoints(stage)
    v.canvas = CreateFrame("Frame", nil, v.frame)
    local f = v.canvas
    local function Add(p) v.parts[#v.parts + 1] = p; return p end
    v.ring = Add(Sprite(f, lit and "ring_gr" or "ring_vi", "BACKGROUND", 0))
    v.pulse = Add(Sprite(f, lit and "ring_gr" or "ring_vi", "BACKGROUND", 1))
    v.pulse.tex:SetBlendMode("ADD")
    for i = 1, 16 do
        v.runes[i] = Add(Sprite(f, "rune" .. i, "BORDER", 0))
        v.runes[i].tex:SetVertexColor(c[1], c[2], c[3], 1)
    end
    local emblem = lit and "demon_lit" or "demon_range"
    if lit then
        v.ghosts = { Add(Sprite(f, emblem, "ARTWORK", -2)), Add(Sprite(f, emblem, "ARTWORK", -1)) }
    end
    v.emblem = Add(Sprite(f, emblem, "ARTWORK", 0))
    for i = 1, 7 do v.embers[i] = Add(Block(f, "ARTWORK", 2)) end
    if lit then
        v.sparks = {}
        for i = 1, 16 do v.sparks[i] = Add(Block(f, "ARTWORK", 3)) end
    end
    v.title = Add(Sprite(f, lit and "t_fire" or "t_exec", "OVERLAY", 0))
    if lit then v.titleAmber = Add(Sprite(f, "t_fire_am", "OVERLAY", 1)) end
    v.runeL, v.runeR = Add(Sprite(f, "siderune", "OVERLAY", 2)), Add(Sprite(f, "siderune", "OVERLAY", 2))
    if lit then
        v.bar = {}
        for _, n in ipairs({ "well", "top", "bottom", "left", "right" }) do v.bar[n] = Add(Block(f, "OVERLAY", 3)) end
        for _, n in ipairs({ "hi", "mid", "low", "mark" }) do v.bar[n] = Add(Block(f, "OVERLAY", 4)) end
    end
    return v
end

-- A sprite or block at canvas sprite px; a size is written only when it changed
local function Put(v, p, x, y, w, h)
    local unit = v.unit
    w, h = w or p.w, h or p.h
    if p.sw ~= w * unit or p.sh ~= h * unit then
        p.sw, p.sh = w * unit, h * unit
        p.tex:SetSize(p.sw, p.sh)
    end
    p.tex:ClearAllPoints()
    p.tex:SetPoint("TOPLEFT", v.canvas, "TOPLEFT", x * unit, -y * unit)
    p.tex:Show()
end

local function Color(p, c, alpha) p.tex:SetColorTexture(c[1], c[2], c[3], alpha or 1) end

local function SeatBit(v, s, ppu)
    local px = math.max(1, math.floor(CANVAS.spx * s * ppu + 0.5))
    v.unit, v.ppu = px / ppu, ppu
    v.canvas:SetSize(CANVAS.w * v.unit, CANVAS.h * v.unit)
    v.ox = -math.floor(CANVAS.w * px / 2) / ppu
    v.oy = math.floor(CANVAS.h * px / 2) / ppu
    v.canvas:ClearAllPoints()
    v.canvas:SetPoint("TOPLEFT", v.frame, "CENTER", v.ox, v.oy)
    for _, p in ipairs(v.parts) do p.sw = nil end
end

local function PaintRunes(v, lit, rot)
    for i = 1, 16 do
        local a = ((i - 1 + rot) % 16) / 16 * 2 * math.pi
        local x = math.floor(CANVAS.ringMidX + math.sin(a) * CANVAS.runeR - 2.5 + 0.5)
        local y = math.floor(CANVAS.ringMidY - math.cos(a) * CANVAS.runeR - 2.5 + 0.5)
        local p = v.runes[i]
        Put(v, p, x, y)
        p.tex:SetAlpha(i <= lit and 1 or 0.3)
    end
end

local function PaintDrain(v, rem, open)
    local b, c = v.bar, CANVAS
    local w = math.floor(c.barW * open + 0.5)
    if w < 3 then
        for _, p in pairs(b) do p.tex:Hide() end
        return
    end
    local am = rem <= AMBER_S
    local x, y = math.floor(c.mx - w / 2 + 0.5), c.barY
    local edge = am and AMBER or GREEN
    Color(b.well, PANEL); Put(v, b.well, x, y, w, 5)
    Color(b.top, edge); Put(v, b.top, x, y, w, 1)
    Color(b.bottom, edge); Put(v, b.bottom, x, y + 4, w, 1)
    Color(b.left, edge); Put(v, b.left, x, y, 1, 5)
    Color(b.right, edge); Put(v, b.right, x + w - 1, y, 1, 5)
    local fill = math.floor(Clamp(rem / DRAIN_S) * (c.barW - 2) + 0.5)
    if open >= 1 and fill > 0 then
        Color(b.hi, am and PALE_AMBER or PALE_GREEN); Put(v, b.hi, x + 1, y + 1, fill, 1)
        Color(b.mid, edge); Put(v, b.mid, x + 1, y + 2, fill, 1)
        Color(b.low, edge); Put(v, b.low, x + 1, y + 3, fill, 1)
    else
        b.hi.tex:Hide(); b.mid.tex:Hide(); b.low.tex:Hide()
    end
    if open >= 1 then
        Color(b.mark, AMBER)
        Put(v, b.mark, x + 1 + math.floor(AMBER_S / DRAIN_S * (c.barW - 2) + 0.5), y - 1, 1, 7)
    else
        b.mark.tex:Hide()
    end
end

local function PaintBit(v, t, rem, motion)
    local c, lit = CANVAS, v.lit
    local e = motion and t or 10                 -- without motion the entrance is already over
    local sx, sy = 0, 0
    if lit and e >= IMPACT and e < IMPACT + 0.15 then
        local k = math.floor((e - IMPACT) / 0.025) + 1
        sx, sy = SHAKE_X[k] or 0, SHAKE_Y[k] or 0
    end
    if v.sx ~= sx or v.sy ~= sy then
        v.sx, v.sy = sx, sy
        v.canvas:ClearAllPoints()
        v.canvas:SetPoint("TOPLEFT", v.frame, "CENTER", v.ox + sx * v.unit, v.oy - sy * v.unit)
    end
    Put(v, v.ring, c.ringX, c.ringY)
    local pulse = 0
    if lit and motion and t >= IMPACT and t < IMPACT + PULSES * PULSE_S then pulse = 1 - ((t - IMPACT) % PULSE_S) / PULSE_S end
    Put(v, v.pulse, c.ringX, c.ringY)
    v.pulse.tex:SetAlpha(pulse)
    local runes = 16
    if lit and motion then runes = math.floor(Clamp((t - 0.12) / 0.3) * 16) end
    PaintRunes(v, runes, motion and math.floor(t / 0.35) % 16 or 0)

    local ex = math.floor(c.ringMidX - (lit and c.faceLit or c.faceRange))
    local ey = c.emblemTop
    if lit and e < IMPACT then
        local drop = -math.floor(40 * (1 - (e / IMPACT) ^ 2) + 0.5)
        for n, ghost in ipairs(v.ghosts) do
            Put(v, ghost, ex, ey + drop - (3 - n) * 6)
            ghost.tex:SetAlpha(0.18 * n)
        end
        ey = ey + drop
    else
        if lit then
            v.ghosts[1].tex:Hide(); v.ghosts[2].tex:Hide()
            if e < IMPACT + 0.06 then ey = ey + 1 end
        elseif motion then
            ey = ey + math.floor(t / 0.7) % 2
        end
    end
    Put(v, v.emblem, ex, ey)

    for i = 1, #v.embers do
        local p, k = v.embers[i], i - 1
        if motion and e > 0.5 then
            local ph = (t * 0.8 + k * 0.14) % 1
            local x = c.mx - 30 + (k * 17) % 60 + math.floor(math.sin(t * 4 + k) * 2 + 0.5)
            local size = 1 + k % 2
            Color(p, k % 2 == 1 and (lit and PALE_GREEN or PALE_VIOLET) or v.color, 1 - ph)
            Put(v, p, x, math.floor(c.my + 24 - ph * 40), size, size)
        else
            p.tex:Hide()
        end
    end
    if lit then
        local k = t - IMPACT
        for i = 1, #v.sparks do
            local p, n = v.sparks[i], i - 1
            if motion and k >= 0 and k < 0.5 then
                local a, speed = n * 2.4, 34 + (n * 7) % 26
                Color(p, n % 3 == 0 and WHITE or n % 3 == 1 and PALE_GREEN or GREEN, 1 - k / 0.5)
                Put(v, p, math.floor(c.mx + math.cos(a) * speed * k * 2), math.floor(c.my + math.sin(a) * speed * k * 2 + 110 * k * k),
                    2, 2)
            else
                p.tex:Hide()
            end
        end
    end

    -- the word lands after the head and shakes once; the side runes and the bar follow it
    local am = lit and rem <= AMBER_S
    local key = lit and (am and "t_fire_am" or "t_fire") or "t_exec"
    local art, title = ART[key], am and v.titleAmber or v.title
    if lit then (am and v.title or v.titleAmber).tex:Hide() end
    if lit and e < 0.24 then
        title.tex:Hide()
    else
        local jx = 0
        if lit and motion and e < 0.42 then jx = math.floor(e * 40) % 2 == 1 and 2 or -2 end
        Put(v, title, art[5] + jx, art[6])
    end
    if e >= 0.4 then
        local width = lit and c.fireW or c.execW
        local x0 = math.floor(c.mx - width / 2 + 0.5)
        local tone = am and AMBER or v.color
        v.runeL.tex:SetVertexColor(tone[1], tone[2], tone[3], 1)
        v.runeR.tex:SetVertexColor(tone[1], tone[2], tone[3], 1)
        Put(v, v.runeL, x0 - 12, c.wordY + 3)
        Put(v, v.runeR, x0 + width + 6, c.wordY + 3)
    else
        v.runeL.tex:Hide(); v.runeR.tex:Hide()
    end
    if lit then PaintDrain(v, rem, motion and Clamp((t - 0.4) / 0.15) or 1) end
end

-------------------------------------------------------------------------------
-- The frame and the looks
-------------------------------------------------------------------------------

local function Look(name)
    local look = looks[name]
    if look then return look end
    local build = name == "8bit" and BuildBit or BuildBars
    look = { range = build(rangeStage, false), lit = build(litStage, true) }
    looks[name] = look
    local s = Scale() * AlertScale()
    local seat = name == "8bit" and SeatBit or SeatBars
    seat(look.range, s, PerUnit())
    seat(look.lit, s, PerUnit())
    return look
end

local function SeatPos()
    local C = FS.Config
    local x = C and C.Get and C.Get(X.KEY_X)
    local y = C and C.Get and C.Get(X.KEY_Y)
    if type(x) ~= "number" then x = SEAT_X end
    if type(y) ~= "number" then y = SEAT_Y end
    return x, y
end

-- Position, sizes and offsets again: a moved seat, a new layout scale or alert scale
local function Reseat()
    if not root then return end
    local s, ppu = Scale(), PerUnit()
    local x, y = SeatPos()
    root:ClearAllPoints()
    root:SetPoint("CENTER", UIParent, "CENTER", Snap(x * s, ppu), Snap(y * s, ppu))
    local k = s * AlertScale()
    for name, look in pairs(looks) do
        local seat = name == "8bit" and SeatBit or SeatBars
        seat(look.range, k, ppu)
        seat(look.lit, k, ppu)
        look.range.sx, look.lit.sx = nil, nil
    end
end

local function Build()
    if root then return true end
    if not (FS.Theme and FS.Theme.AddCut2Texture) then return false end
    local ok, err = pcall(function()
        root = CreateFrame("Frame", "ForeverSTUwaveWarlockExecute", UIParent)
        root:SetFrameStrata("MEDIUM")
        root:SetFrameLevel(20)
        root:SetSize(1, 1)
        root:EnableMouse(false)
        root:Hide()
        rangeStage = CreateFrame("Frame", nil, root)
        rangeStage:SetAllPoints(root)
        rangeStage:Hide()
        litStage = CreateFrame("Frame", nil, root)
        litStage:SetAllPoints(root)
        litStage:Hide()
        driver = CreateFrame("Frame")
        Reseat()
        if FS.Layout and FS.Layout.OnRescale then FS.Layout.OnRescale(function() Reseat(); Sync(GetTime()) end) end
    end)
    if not ok then
        LogOnce("build", err)
        root = nil
        return false
    end
    return true
end

-- Puts the wanted stages of the chosen look on screen and paints them once. rem: seconds left while lit
local function Show(range, lit, t, rem, motion)
    mode.range, mode.lit = range, lit
    if not (range or lit) then
        if root then
            rangeStage:Hide(); litStage:Hide(); root:Hide()
        end
        return
    end
    local style = Style()
    local look = Look(style)
    for name, other in pairs(looks) do
        other.range.frame:SetShown(name == style)
        other.lit.frame:SetShown(name == style)
    end
    local paint = style == "8bit" and PaintBit or PaintBars
    root:Show()
    rangeStage:SetShown(range)
    litStage:SetShown(lit)
    if range then paint(look.range, t, 0, motion) end
    if lit then paint(look.lit, t, rem, motion) end
end

-------------------------------------------------------------------------------
-- What shows, and the driver
-------------------------------------------------------------------------------

local Tick

local function Drive(want)
    if not driver or want == driving then return end
    driving = want
    acc = 0
    driver:SetScript("OnUpdate", want and Tick or nil)
end

local function GunsightUp()
    local G = FS.Gunsight
    return type(G) == "table" and type(G.IsActive) == "function" and G.IsActive() == true
end

local function Allowed()
    return talent and Get(SETTINGS.enabled) and GunsightUp()
end

Sync = function(now)
    if not root or previewing then return end
    local allowed = Allowed()
    local lit = allowed and procAt ~= nil and now - procAt < DRAIN_S
    local range = allowed and not lit and Get(SETTINGS.range) and CanRange() and HostileTarget()
    local motion = Motion()
    Show(range, lit, lit and now - procAt or now, lit and DRAIN_S - (now - procAt) or 0, motion)
    if range then ApplyRangeAlpha() end
    Drive(lit or (range and motion and not curveBroken) or false)
end

local function LoopStep(now)
    local t = now - loop.at
    local motion = Motion()
    if loop.phase == "range" and t >= 3 then
        loop.phase, loop.at, t = "lit", now, 0
    elseif loop.phase == "lit" and t >= DRAIN_S then
        loop.phase, loop.at, t = "gap", now, 0
    elseif loop.phase == "gap" and t >= 0.6 then
        loop.phase, loop.at, t = "range", now, 0
    end
    if loop.phase == "range" and not Get(SETTINGS.range) then
        loop.phase, loop.at, t = "lit", now, 0
    end
    local range, lit = loop.phase == "range", loop.phase == "lit"
    if range then rangeStage:SetAlpha(1) end
    Show(range, lit, range and now or t, lit and DRAIN_S - t or 0, motion)
end

local function Frame(now)
    if previewing then
        if previewKind == "loop" then LoopStep(now) end
        return
    end
    if mode.lit then
        if not procAt or now - procAt >= DRAIN_S then return Sync(now) end
        Look(Style())
        local paint = Style() == "8bit" and PaintBit or PaintBars
        paint(looks[Style()].lit, now - procAt, DRAIN_S - (now - procAt), Motion())
    elseif mode.range then
        local paint = Style() == "8bit" and PaintBit or PaintBars
        paint(looks[Style()].range, now, 0, Motion())
    end
end

Tick = function(_, elapsed)
    acc = acc + (elapsed or 0)
    if acc < STEP_S then return end
    acc = acc % STEP_S
    local ok, err = pcall(Frame, GetTime())
    if not ok then
        LogOnce("tick", err)
        Drive(false)
    end
end

-------------------------------------------------------------------------------
-- Sound and the proc
-------------------------------------------------------------------------------

local SOUND_NAMES = { "RAID_WARNING", "TELL_MESSAGE" }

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

local function OnState(state)
    if type(state) ~= "table" or type(state.procs) ~= "table" then return end
    local up = false
    for i = 1, #state.procs do
        local p = state.procs[i]
        if type(p) == "table" and not IsSecret(p.key) and p.key == PROC_KEY then
            up = not IsSecret(p.active) and p.active == true
        end
    end
    if up then
        if procAt then return end
        procAt = GetTime()
        if Allowed() and Get(SETTINGS.sound) and not previewing then Chime() end
    else
        if not procAt then return end
        procAt = nil
    end
    Sync(GetTime())
end

-- The Hud is listened to only once the talent is known
local function Listen()
    if hudOn or not talent then return end
    local Hud = FS.Hud
    if not (Hud and Hud.Subscribe) then return end
    hudOn = true
    Hud.Subscribe(OnState)
end

local function ReadKnown()
    talent = ReadTalent()
    Listen()
end

-------------------------------------------------------------------------------
-- Samples: the config window's loop and the layout editor's still
-------------------------------------------------------------------------------

local function StillPaint()
    Show(false, true, 1.6, DRAIN_S * 0.7, false)
end

local function StartPreview(kind)
    if not Build() then return false end
    previewing, previewKind = true, kind
    if kind == "loop" then
        loop.phase, loop.at = "range", GetTime()
        LoopStep(loop.at)
        Drive(true)
    else
        loop.phase = nil
        Drive(false)
        StillPaint()
    end
    return true
end

local function EndPreview()
    if not previewing then return end
    previewing, previewKind, loop.phase = false, nil, nil
    Drive(false)
    Show(false, false, 0, 0, false)
    Sync(GetTime())
end

-- ConfigFlash.lua's shape. Out of combat only, whatever the class; Show answers true when this call put it up.
X.Preview = {}
function X.Preview.IsShown() return previewing end
function X.Preview.Show()
    if previewing then return false end
    if type(InCombatLockdown) == "function" and InCombatLockdown() then return false end
    return StartPreview("loop")
end
function X.Preview.Hide() EndPreview() end
function X.Preview.Phase() return loop.phase end
function X.Preview.Driver() return driver end
function X.Preview.Restyle()
    if not previewing then return end
    pcall(function()
        Reseat()
        if previewKind == "still" then StillPaint() else LoopStep(GetTime()) end
    end)
end

local function OnEditChanged(editing)
    if editing then
        if talent and not previewing then StartPreview("still") end
    else
        EndPreview()
    end
end

-------------------------------------------------------------------------------
-- The layout editor's piece
-------------------------------------------------------------------------------

local Seat = {}
X.Seat = Seat
function Seat.Ready() return inited and talent end
function Seat.Rect()
    local ui = _G.UIParent
    local uw, uh = ui:GetWidth(), ui:GetHeight()
    if IsSecret(uw) or type(uw) ~= "number" or IsSecret(uh) or type(uh) ~= "number" then return nil end
    local s = Scale()
    local k = s * AlertScale()
    local big = Style() == "8bit"
    local w = (big and CANVAS.w * CANVAS.spx or PLATE.w) * k
    local h = (big and CANVAS.h * CANVAS.spx or PLATE.h) * k
    local x, y = SeatPos()
    return uw / 2 + x * s - w / 2, uh / 2 + y * s + h / 2, w, h
end
function Seat.Offsets()
    local left, top, w = Seat.Rect()
    if not left then return nil end
    return left + w - _G.UIParent:GetWidth(), top - _G.UIParent:GetHeight()
end
function Seat.Move(x, y)
    local _, _, w, h = Seat.Rect()
    local C = FS.Config
    if not (w and C and C.Set) then return false, "no screen size" end
    local ui, s = _G.UIParent, Scale()
    C.Set(X.KEY_X, (x + ui:GetWidth() / 2 - w / 2) / s)
    C.Set(X.KEY_Y, (y + ui:GetHeight() / 2 - h / 2) / s)
    Reseat()
    return true
end
function Seat.Reset()
    local C = FS.Config
    if C and C.Set then
        C.Set(X.KEY_X, nil)
        C.Set(X.KEY_Y, nil)
    end
    Reseat()
    return true
end

local registered = false
function X.RegisterPiece()
    local LE = FS.LayoutEdit
    if registered or not (LE and LE.RegisterPiece) then return end
    registered = true
    LE.RegisterPiece({ id = X.LAYOUT_ID, label = "Execute alert", provider = Seat, page = PAGE, tab = TAB,
        row = SETTINGS.enabled.key, hiddenWhen = function() return not Seat.Ready() end })
end

-------------------------------------------------------------------------------
-- Init
-------------------------------------------------------------------------------

local TARGET_EVENTS = { "UNIT_HEALTH", "UNIT_MAXHEALTH", "UNIT_FACTION", "UNIT_FLAGS" }
local KNOWN_EVENTS = { "SPELLS_CHANGED", "PLAYER_TALENT_UPDATE", "TRAIT_CONFIG_UPDATED", "CHARACTER_POINTS_CHANGED",
    "PLAYER_LEVEL_UP", "PLAYER_ENTERING_WORLD" }
local IS_KNOWN_EVENT = {}
for _, event in ipairs(KNOWN_EVENTS) do IS_KNOWN_EVENT[event] = true end

local function OnEvent(_, event)
    if event == "PLAYER_REGEN_DISABLED" then
        -- a fight never wears a sample
        if previewing then EndPreview() end
    elseif IS_KNOWN_EVENT[event] then
        ReadKnown()
        Sync(GetTime())
    else
        Sync(GetTime())
    end
end

function X.Init()
    if inited then return true end
    if not X.Applies() then return false end
    if not Build() then return false end
    inited = true
    local H = FS.FrameHelpers
    local events = CreateFrame("Frame")
    events:SetScript("OnEvent", function(...)
        local ok, err = pcall(OnEvent, ...)
        if not ok then LogOnce("event", err) end
    end)
    for _, event in ipairs(TARGET_EVENTS) do H.RegisterEvent(events, event, "target") end
    for _, event in ipairs(KNOWN_EVENTS) do H.RegisterEvent(events, event) end
    H.RegisterEvent(events, "PLAYER_TARGET_CHANGED")
    H.RegisterEvent(events, "PLAYER_REGEN_DISABLED")
    local C = FS.Config
    if C and C.OnChange then
        local function Changed()
            if previewing then X.Preview.Restyle() return end
            Reseat()
            Sync(GetTime())
        end
        for _, name in ipairs(X.ORDER) do C.OnChange(SETTINGS[name].key, Changed) end
        C.OnChange(X.KEY_X, Changed)
        C.OnChange(X.KEY_Y, Changed)
        C.OnChange("hud.reducedMotion", Changed)
        local A = FS.GunsightAreas
        if A and A.ALERT_SCALE_KEY then C.OnChange(A.ALERT_SCALE_KEY, Changed) end
    end
    if FS.Gunsight and FS.Gunsight.OnActiveChanged then FS.Gunsight.OnActiveChanged(function() Sync(GetTime()) end) end
    if FS.Gunsight and FS.Gunsight.OnReady then FS.Gunsight.OnReady(function() Sync(GetTime()) end) end
    X.RegisterPiece()
    if FS.LayoutEdit and FS.LayoutEdit.OnEditChanged then FS.LayoutEdit.OnEditChanged(OnEditChanged) end
    ReadKnown()
    Sync(GetTime())
    return true
end

local boot = CreateFrame("Frame")
boot:RegisterEvent("PLAYER_LOGIN")
boot:SetScript("OnEvent", function(self)
    self:UnregisterAllEvents()
    -- Module power (m.gs): the Gunsight HUD module off, this piece starts nothing.
    local MS = FS.ModuleSwitch
    if MS and not MS.On("m.gs") then return end
    local ok, err = pcall(X.Init)
    if not ok then LogOnce("init", err) end
end)

-- for the harness
X._root = function() return root end
X._stages = function() return rangeStage, litStage end
X._looks = looks
X._driver = function() return driver end
X._state = function() return mode.range, mode.lit, procAt, talent, previewing end
