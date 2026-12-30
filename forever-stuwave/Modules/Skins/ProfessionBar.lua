-- Forever STUwave: the profession window's skill bar as a living 8-bit scene
-- A dithered picture per profession (Alchemy bubbling, Mining's ore face, Cooking's stew pot ...), baked by
-- tools/assets/profbar/bake.py from the approved mockup (mockups/profession-skill-bar-8bit-r2-2026-11-25.html) into flipbook
-- sheets named by the generated manifest ProfessionBarArt.lua. Services.lua (SkinRankBar) owns the bar and calls Paint with the
-- fill ratio it already follows from the stock mask; this file draws inside the bar's track:
--
--   * One clip frame of ours (a child of the stock bar, seated on the track rect inside the 1 px ring, below the stock rank text)
--     holds every texture, so the fill edge strip, the sweep and the bursts are cropped to the bar by the engine.
--   * The scene is cropped by the fill: the skill is plain, so the fill is a whole number of scene pixels (the same 441 x 18
--     picture whatever the skill, only more of it showing) and the track beyond it shows the same sheet at 14% alpha.
--   * One driver steps the shared frame at FPS (the talent backgrounds' recipe): one SetTexCoord per texture per step, a tick
--     only adds the elapsed time. Moments (a skill up, reaching max) are timed by the same driver.
--   * The edge strip rides the fill edge with that profession's prop (sparks, a needle, a pick, a roll, a ladle). It sits UNDER
--     the text scrim, which is the fix for the mockup's "edge effects partly under the centred text" note: the text always
--     reads on the scrim and the effect dims behind it instead of fighting it.
--   * Maxed: the same scene lifted by an ADD copy of itself (per profession gain), the ring edge turns amber (the approved
--     mockup's gold accent), a few gold glints and a slow sweep in the profession's own colour run over it. No gold sheet.
--   * Moments: a skill up flashes the new part of the fill, bursts at its edge and floats a "+1" over the bar (Engineering also
--     steps every cog); reaching max sends a smooth ripple in the profession's accent across the bar that ends in a gold burst
--     and a brief white and amber flicker of the ring edge.
--   * Engineering's splash is its own strip, seated on the oil surface at the fill edge: the surface height is the same formula
--     the baked oil uses (OilLevel), so the splash follows the oil as the fill grows.
--   * Which profession: the skill line id (then the name) from C_TradeSkillUI.GetBaseProfessionInfo or the window's own
--     GetProfessionInfo, else the name the open window shows (its title text, GetTradeSkillLine, the rank line). An unknown one
--     (or the setting off) paints nothing and the caller keeps its flat fill.
--   * Setting professions.skillBar (default on) turns it off, which unloads the sheets; reduced motion shows one frame and no
--     moments.
--
-- Skin only: our own frames and textures; the stock bar, mask and rank text are never moved or resized (the
-- rank line only goes up a frame level where it would sit under the scene). Nothing is secret here
-- (skills are plain) but every value read from the client goes through Kit.Plain.

local _, FS = ...

local Art, Config, Kit = FS.ProfessionBarArt, FS.Config, FS.ControlKit
if not (Art and Config and Kit) then return end

local M = {}
FS.ProfessionBar = M

local Plain, Try = Kit.Plain, Kit.Try

local MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
local W, H, CW, CH, COLS, SHEET_W, SHEET_H, FRAMES, FPS = Art.W, Art.H, Art.CW, Art.CH, Art.COLS, Art.SHEET_W, Art.SHEET_H, Art.FRAMES, Art.FPS
local E, SP = Art.EDGE, Art.SPLASH
local STEP = 1 / FPS
local STILL_FRAME = 8
local MOMENT_LEN = 1.2
local PLUS_LEN = 1.0
local TRACK_ALPHA = 0.14
local SCRIM_ALPHA = 0.66
local SCRIM_PAD, SCRIM_ROWS = 8, 14      -- the scrim is the text's width plus 4 scene px a side, rows 2 to 15 of the 18
local MIN_FILL = 3                       -- scene px, the least a started bar shows (the mockup's)
local TAU = math.pi * 2

M.SETTING = {
    key = "professions.skillBar", default = true, label = "Profession skill bar",
    tip = "A small living scene fills the profession window's skill bar, one per profession, and plays a moment when a skill "
        .. "goes up or reaches its top. Off keeps the plain bar and frees the art. Reduced motion shows one still frame.",
}
Config.RegisterDefault(M.SETTING.key, M.SETTING.default)

-- the top left texel of each cell, as texcoords: scene sheets, edge sheets, splash sheets
local CELL_U, CELL_V = {}, {}
for f = 0, FRAMES - 1 do
    CELL_U[f] = ((f % COLS) * CW + 1) / SHEET_W
    CELL_V[f] = (math.floor(f / COLS) * CH + 1) / SHEET_H
end
local EDGE_U, EDGE_V = {}, {}
for e = 0, E.GOLD + E.GOLDN - 1 do
    EDGE_U[e] = ((e % E.COLS) * E.CW + 1) / E.SHEET_W
    EDGE_V[e] = (math.floor(e / E.COLS) * E.CH + 1) / E.SHEET_H
end
local SPL_U, SPL_V = {}, {}
for f = 0, FRAMES - 1 do
    SPL_U[f] = ((f % SP.COLS) * SP.CW + 1) / SP.SHEET_W
    SPL_V[f] = (math.floor(f / SP.COLS) * SP.CH + 1) / SP.SHEET_H
end

local recs = setmetatable({}, { __mode = "k" })
M.recs = recs

function M.Enabled()
    return Config.Get(M.SETTING.key) ~= false
end

local function Still()
    return type(ForeverSTUwaveDB) == "table" and ForeverSTUwaveDB.reducedMotion == true
end

-- The height of the oil surface at scene column x at loop time T (scene px from the top): the same formula the Engineering
-- scene bakes (tools/assets/profbar/scenes.py oil_level), so the splash can sit on the surface wherever the fill ends.
function M.OilLevel(x, T)
    return 10.6 + 3 * math.sin(TAU * T) * ((x / W) - 0.5) * 2 + 1.3 * math.sin(TAU * (x / 46 - 2 * T)) + 0.6 * math.sin(TAU * (x / 19 + T))
end

-------------------------------------------------------------------------------
-- Which profession, which skill
-------------------------------------------------------------------------------

local byId, nameFrags = {}, {}
for key, prof in pairs(Art.profs) do
    for _, id in ipairs(prof.ids) do byId[id] = key end
    for _, frag in ipairs(prof.names) do nameFrags[#nameFrags + 1] = { frag = frag, key = key } end
end
-- longest fragment first so "first aid" is never read as a shorter match
table.sort(nameFrags, function(a, b) return #a.frag > #b.frag end)

local function ByName(name)
    name = Plain(name)
    if type(name) ~= "string" then return nil end
    name = name:lower()
    for _, n in ipairs(nameFrags) do
        if name:find(n.frag, 1, true) then return n.key end
    end
    return nil
end

local function Num(v)
    v = Plain(v)
    return type(v) == "number" and v or nil
end

local function ApiTable(ns, fn)
    local t = _G[ns]
    local f = type(t) == "table" and t[fn]
    if type(f) ~= "function" then return nil end
    local v = Try(f)
    return type(v) == "table" and v or nil
end

-- Where the open window shows its profession's name: the title text (each path feature-detected, the modern frame keeps it in
-- TitleContainer), then the global title fontstring of the older frames.
local TITLE_PATHS = { { "TitleContainer", "TitleText" }, { "TitleText" }, { "NineSlice", "TitleText" } }

local function WindowName()
    local win = _G.ProfessionsFrame
    local texts = {}
    if type(win) == "table" then
        for _, path in ipairs(TITLE_PATHS) do
            local o = win
            for _, k in ipairs(path) do o = type(o) == "table" and o[k] or nil end
            texts[#texts + 1] = o
        end
    end
    texts[#texts + 1] = _G.ProfessionsFrameTitleText
    for _, o in ipairs(texts) do
        if type(o) == "table" and type(o.GetText) == "function" then
            local s = Plain(Try(o.GetText, o))
            if type(s) == "string" and s ~= "" then return s end
        end
    end
    return nil
end

-- key, skill, max. The base profession first (its skill line id is the one the table knows, its name the second), then the
-- window's own info, then the name the window shows (title text, GetTradeSkillLine), then the rank line ("Tailoring 75/75").
-- A bar of the overview page (rec.own) stands for its own profession, whatever is open: only its rank line is read.
local function Identify(rec)
    if rec.own then
        local line = Plain(Try(rec.text.GetText, rec.text))
        if type(line) ~= "string" then return nil end
        local a, b = line:match("(%d+)%s*/%s*(%d+)")
        local skill, max = tonumber(a), tonumber(b)
        if not (max and max > 0) then skill, max = nil, nil end
        return ByName(line), skill, max
    end
    local base = ApiTable("C_TradeSkillUI", "GetBaseProfessionInfo")
    local win = _G.ProfessionsFrame
    local info = type(win) == "table" and type(win.GetProfessionInfo) == "function" and Try(win.GetProfessionInfo, win) or nil
    if type(info) ~= "table" then info = nil end
    local key, skill, max
    for _, t in ipairs({ base or false, info or false }) do
        if t and not key then
            local id = Num(t.professionID) or Num(t.parentProfessionID)
            key = id and byId[id] or ByName(t.professionName) or ByName(t.parentProfessionName)
            if key then skill, max = Num(t.skillLevel), Num(t.maxSkillLevel) end
        end
    end
    if not key then key = ByName(WindowName()) end
    local lineName, lineSkill, lineMax
    if type(_G.GetTradeSkillLine) == "function" then
        local ok, n, r, m = pcall(_G.GetTradeSkillLine)
        if ok then lineName, lineSkill, lineMax = n, Num(r), Num(m) end
    end
    if not key then key = ByName(lineName) end
    if key and not (skill and max) then skill, max = lineSkill, lineMax end
    local text = rec.text
    local line = text and Plain(Try(text.GetText, text))
    if type(line) == "string" then
        key = key or ByName(line)
        if not (skill and max) then
            local a, b = line:match("(%d+)%s*/%s*(%d+)")
            skill, max = tonumber(a), tonumber(b)
        end
    end
    if skill and max and max <= 0 then skill, max = nil, nil end
    return key, skill, max
end
M.Identify = Identify

-------------------------------------------------------------------------------
-- The pieces
-------------------------------------------------------------------------------

local function NewTex(host, layer, sub, blend)
    local t = host:CreateTexture(nil, layer, nil, sub)
    Kit.Snap(t)
    if blend then t:SetBlendMode(blend) end
    t:Hide()
    return t
end

local function Sheet(tex, file)
    if not tex then return end
    if not file then
        tex:SetTexture(nil)
        return
    end
    pcall(tex.SetTexture, tex, MEDIA .. file:gsub("/", "\\") .. ".tga", "CLAMP", "CLAMP", "NEAREST")
end

-- Our frame goes just under the rank line. On the overview page the bar and its rank line share one level, and a frame of ours on
-- that level draws under the bar's own plate: there ours goes one up and the rank line one over it. Run again on each paint, since
-- a window raised or opened later can bring its levels back.
local function SeatLevel(rec)
    local host, rank = rec.host, rec.rank
    local base = rec.bar:GetFrameLevel() or 0
    local over = rank and rank.GetFrameLevel and rank:GetFrameLevel() or base + 2
    if over < base + 2 then
        over = base + 2
        if rank and rank.SetFrameLevel then rank:SetFrameLevel(over) end
    end
    if host:GetFrameLevel() ~= over - 1 then host:SetFrameLevel(over - 1) end
end

local function Build(rec)
    local bar = rec.bar
    local host = CreateFrame("Frame", nil, bar)
    if host.SetClipsChildren then host:SetClipsChildren(true) end
    rec.host = host
    -- draw order (sublevels stay inside -8 to 7): track, the scene and its lifts, the marks, the effects, and the scrim last, so
    -- the text always reads on it and the edge strip, splash and bursts dim behind it
    local t = {}
    t.track = NewTex(host, "BACKGROUND", 1)
    t.fill = NewTex(host, "BORDER", 0)
    t.snap = NewTex(host, "BORDER", 1)
    t.bright = NewTex(host, "BORDER", 2, "ADD")
    t.hi = NewTex(host, "ARTWORK", 0)
    t.hi:SetColorTexture(1, 1, 1, 0.14)
    t.seam = NewTex(host, "ARTWORK", 1)
    t.glints = NewTex(host, "ARTWORK", 2)
    t.flash = NewTex(host, "ARTWORK", 3)
    t.flash:SetColorTexture(1, 1, 1, 1)
    t.seg = NewTex(host, "ARTWORK", 4)
    t.seg:SetColorTexture(1, 1, 1, 1)
    t.band = NewTex(host, "ARTWORK", 5)
    t.ripple = NewTex(host, "ARTWORK", 6)
    t.core = NewTex(host, "ARTWORK", 7)
    t.core:SetColorTexture(1, 1, 1, 0.9)
    t.edge = NewTex(host, "OVERLAY", -4)
    t.splash = NewTex(host, "OVERLAY", -3)
    t.burst = NewTex(host, "OVERLAY", -2)
    t.scrim = NewTex(host, "OVERLAY", 0)
    t.scrim:SetColorTexture(0.027, 0.012, 0.055, SCRIM_ALPHA)
    rec.t = t
    host:SetScript("OnUpdate", function(_, elapsed) M.Tick(rec, elapsed) end)
    host:SetScript("OnHide", function() rec.acc = 0 end)
end

-- Seats the clip frame on the track rect inside the ring and works out the size of one scene pixel.
local function Layout(rec)
    local u = Kit.U(rec.bar, 1)
    local host = rec.host
    if rec.u ~= u then
        rec.u = u
        host:ClearAllPoints()
        host:SetPoint("TOPLEFT", rec.ref, "TOPLEFT", u, -u)
        host:SetPoint("BOTTOMRIGHT", rec.ref, "BOTTOMRIGHT", -u, u)
    end
    local span = Plain(Try(rec.ref.GetWidth, rec.ref))
    local tall = Plain(Try(rec.ref.GetHeight, rec.ref))
    if type(span) ~= "number" or span <= 0 then span = 443 end
    if type(tall) ~= "number" or tall <= 0 then tall = 20 end
    rec.sx, rec.sy = (span - 2 * u) / W, (tall - 2 * u) / H
end

-- Puts texture `t` at (x, y) scene pixels from the clip frame's top left, w x h scene pixels.
local function Seat(rec, t, x, y, w, h)
    t:ClearAllPoints()
    t:SetPoint("TOPLEFT", rec.host, "TOPLEFT", x * rec.sx, -y * rec.sy)
    t:SetSize(w * rec.sx, h * rec.sy)
end

local function SceneCrop(t, f, wpx)
    local u, v = CELL_U[f], CELL_V[f]
    t:SetTexCoord(u, u + wpx / SHEET_W, v, v + H / SHEET_H)
end

-- the snapped Engineering scene: 2 levels x 24 frames in a taller sheet
local function SnapCrop(t, level, f, wpx, sheetH)
    local idx = (level - 1) * FRAMES + f
    local u, v = ((idx % COLS) * CW + 1) / SHEET_W, (math.floor(idx / COLS) * CH + 1) / sheetH
    t:SetTexCoord(u, u + wpx / SHEET_W, v, v + H / sheetH)
end

local function EdgeCell(t, e)
    local u, v = EDGE_U[e], EDGE_V[e]
    t:SetTexCoord(u, u + E.W / E.SHEET_W, v, v + E.H / E.SHEET_H)
end

local function Tint(t, c, a)
    t:SetVertexColor(c[1], c[2], c[3], a or 1)
end

local function Off(rec)
    local t = rec.t
    if not t then return end
    for _, tex in pairs(t) do tex:Hide() end
    if rec.plus then rec.plus:Hide() end
end

-------------------------------------------------------------------------------
-- Drawing one step
-------------------------------------------------------------------------------

local function FillPx(ratio)
    if ratio <= 0 then return 0 end
    if ratio >= 1 then return W end
    return math.max(MIN_FILL, math.floor(W * ratio))
end

local function SkillPx(skill, max)
    if skill <= 0 then return 0 end
    if skill >= max then return W end
    return math.max(MIN_FILL, math.floor(W * skill / max))
end

local function EdgeKey(rec, upF)
    if rec.moment and rec.moment.kind == "up" and upF < 2 then return "flash" end
    if rec.maxed then
        if rec.moment and rec.moment.kind == "max" and upF < 5 and upF % 2 == 0 then return "flash" end
        return "max"
    end
    return "idle"
end

-- The "+1" that floats over the bar for a second when a skill goes up (white and pink in turn, fading half way).
local function Plus(rec, m, upF)
    if not rec.newLabel then return end
    if not m or m.age >= PLUS_LEN then
        if rec.plus then rec.plus:Hide() end
        return
    end
    if not rec.plus then
        rec.plus = rec.newLabel()
        if not rec.plus then return end
    end
    local fs = rec.plus
    fs:ClearAllPoints()
    fs:SetPoint("BOTTOMLEFT", rec.bar, "TOPLEFT", (443 / 2 + 64) * rec.sx, (1 + upF) * rec.sy)
    if upF % 2 == 1 then fs:SetTextColor(1, 1, 1, 1) else fs:SetTextColor(1, 0.18, 0.59, 1) end
    fs:SetAlpha(m.age > 0.625 and 0.5 or 1)
    fs:SetText("+1")
    fs:Show()
end

local function Draw(rec)
    local t, prof = rec.t, rec.prof
    if not (t and prof) then return end
    local still = Still()
    local f = still and STILL_FRAME or rec.frame
    local fx, maxed = rec.fx, rec.maxed
    local m = not still and rec.moment or nil
    local upF = m and math.floor(m.age / STEP) or -1
    local T = f / FRAMES

    -- track and fill: the same cell, the fill cropped to its width
    SceneCrop(t.track, f, W)
    Seat(rec, t.track, 0, 0, W, H)
    t.track:Show()
    if fx > 0 then
        SceneCrop(t.fill, f, fx)
        Seat(rec, t.fill, 0, 0, fx, H)
        t.fill:Show()
        Seat(rec, t.hi, 0, 0, fx, 1)
        t.hi:Show()
    else
        t.fill:Hide()
        t.hi:Hide()
    end
    -- Engineering's skill up: every cog steps (levels 1, 2, 2 over the first three steps), the stepped scene over the fill
    if m and m.kind == "up" and prof.snap and upF >= 1 and upF < 4 and fx > 0 then
        SnapCrop(t.snap, math.min(upF, 2), f, fx, Art.SNAP.SHEET_H)
        Seat(rec, t.snap, 0, 0, fx, H)
        t.snap:Show()
    else
        t.snap:Hide()
    end
    if maxed and fx > 0 then
        SceneCrop(t.bright, f, fx)
        Seat(rec, t.bright, 0, 0, fx, H)
        t.bright:Show()
        SceneCrop(t.glints, f, W)
        Seat(rec, t.glints, 0, 0, W, H)
        t.glints:Show()
        if prof.seam then
            Seat(rec, t.seam, 0, 0, W, H)
            t.seam:Show()
        else
            t.seam:Hide()
        end
    else
        t.bright:Hide()
        t.glints:Hide()
        t.seam:Hide()
    end

    -- the loop strip on the fill edge (not once maxed: the bar is full)
    if fx > 0 and not maxed then
        EdgeCell(t.edge, E.LOOP + f)
        Seat(rec, t.edge, fx - E.AX, 0, E.W, E.H)
        t.edge:Show()
        if prof.splash then
            -- seated so its surface row lies on the oil surface at the last filled column
            local u, v = SPL_U[f], SPL_V[f]
            t.splash:SetTexCoord(u, u + SP.W / SP.SHEET_W, v, v + SP.H / SP.SHEET_H)
            Seat(rec, t.splash, fx - E.AX, math.floor(M.OilLevel(fx - 1, T) + 0.5) - SP.BASE, SP.W, SP.H)
            t.splash:Show()
        else
            t.splash:Hide()
        end
    else
        t.edge:Hide()
        t.splash:Hide()
    end

    -- moments
    t.flash:Hide()
    t.seg:Hide()
    t.burst:Hide()
    t.band:Hide()
    t.ripple:Hide()
    t.core:Hide()
    if m and m.kind == "up" and upF >= 0 then
        if upF < 2 and fx > 0 then
            t.flash:SetAlpha(upF == 0 and 0.3 or 0.15)
            Seat(rec, t.flash, 0, 0, fx, H)
            t.flash:Show()
        end
        if upF < 4 and m.to > m.from then
            local on = upF % 2 == 0
            if on then t.seg:SetColorTexture(1, 1, 1, 0.8) else t.seg:SetColorTexture(prof.acc[1], prof.acc[2], prof.acc[3], 0.8) end
            Seat(rec, t.seg, m.from, 0, m.to - m.from, H)
            t.seg:Show()
        end
        if upF < E.UPN then
            EdgeCell(t.burst, E.UP + upF)
            Seat(rec, t.burst, m.to - E.AX, 0, E.W, E.H)
            t.burst:Show()
        end
    elseif m and m.kind == "max" then
        if m.age < 1 then
            local rip = math.min(W + 2, m.age * W)
            Tint(t.ripple, prof.acc, 1)
            t.ripple:SetTexCoord(0, 1, 0, H / Art.ripple.h)
            Seat(rec, t.ripple, rip - Art.ripple.cx, 0, Art.ripple.w, H)
            t.ripple:Show()
            if rip < W then
                Seat(rec, t.core, rip - 2, 0, 4, H)
                t.core:Show()
            end
        end
        if upF < E.GOLDN then
            EdgeCell(t.burst, E.GOLD + upF)
            Seat(rec, t.burst, W - 2 - E.AX, 0, E.W, E.H)
            t.burst:Show()
        end
    end
    Plus(rec, m, upF)
    -- the idle sweep of a maxed bar (held back while the reaching-max ripple runs)
    if maxed and not (m and m.kind == "max" and m.age < 1.1) then
        local sx = T * (W + 80) - 40
        Tint(t.band, prof.accL, 0.5)
        t.band:SetTexCoord(0, 1, 0, H / Art.band.h)
        Seat(rec, t.band, sx - Art.band.cx, 0, Art.band.w, H)
        t.band:Show()
    end

    local key = EdgeKey(rec, upF)
    if key ~= rec.edgeKey then
        rec.edgeKey = key
        if rec.setEdge then rec.setEdge(key) end
    end
end

-- The scrim sits behind the rank text, the width of the text and a little over.
local function Scrim(rec)
    local t, text = rec.t, rec.text
    if not (t and text) then return end
    local w = Plain(Try(text.GetStringWidth, text))
    if type(w) ~= "number" or w <= 0 then w = 120 end
    t.scrim:ClearAllPoints()
    t.scrim:SetPoint("CENTER", text, "CENTER", 0, 0)
    t.scrim:SetSize(w + SCRIM_PAD * rec.sx, SCRIM_ROWS * rec.sy)
    t.scrim:Show()
end

function M.Tick(rec, elapsed)
    rec.acc = (rec.acc or 0) + elapsed
    local m = rec.moment
    if m then
        m.age = m.age + elapsed
        if m.age >= MOMENT_LEN then rec.moment = nil end
    end
    if rec.acc < STEP then return end
    local k = math.floor(rec.acc / STEP)
    rec.acc = rec.acc - k * STEP
    rec.frame = (rec.frame + k) % FRAMES
    Draw(rec)
end

-------------------------------------------------------------------------------
-- Entry points for Services.lua
-------------------------------------------------------------------------------

local SHEETED = { "track", "fill", "snap", "bright", "glints", "seam", "edge", "splash", "burst", "band", "ripple" }

local function Deactivate(rec)
    if rec.host then
        rec.host:Hide()
        Off(rec)
        for _, key in ipairs(SHEETED) do Sheet(rec.t[key], nil) end
    end
    rec.id, rec.prof, rec.moment = nil, nil, nil
    if rec.edgeKey and rec.edgeKey ~= "idle" and rec.setEdge then rec.setEdge("idle") end
    rec.edgeKey = nil
    return false
end

local function Switch(rec, key, prof)
    local t = rec.t
    rec.id, rec.prof, rec.moment, rec.skill, rec.frame = key, prof, nil, nil, 0
    Sheet(t.track, prof.scene)
    Sheet(t.fill, prof.scene)
    Sheet(t.bright, prof.scene)
    Sheet(t.snap, prof.snap)
    Sheet(t.edge, prof.edge)
    Sheet(t.burst, prof.edge)
    Sheet(t.splash, prof.splash)
    Sheet(t.glints, Art.glints)
    Sheet(t.seam, prof.seam and Art.seam.file or nil)
    Sheet(t.band, Art.band.file)
    Sheet(t.ripple, Art.ripple.file)
    t.bright:SetAlpha(prof.gain)
    t.track:SetAlpha(TRACK_ALPHA)
    t.seam:SetTexCoord(0, W / Art.seam.w, 0, H / Art.seam.h)
    rec.edgeKey = nil
end

-- Called with the fill ratio (0 to 1) Services has worked out from the stock mask. `rec` carries bar, ref (the track rect
-- texture), text (the rank FontString), rank, setEdge(key) ("idle", "flash" or "max"), newLabel() (a mono FontString for the
-- "+1") and repaint(). Returns true when the scene is drawing, so the caller hides its flat fill; false leaves the flat fill as
-- it was.
function M.Paint(rec, ratio)
    if not M.Enabled() then return Deactivate(rec) end
    local key, skill, max = Identify(rec)
    local prof = key and Art.profs[key]
    if not prof then return Deactivate(rec) end
    if not rec.host then Build(rec) end
    SeatLevel(rec)
    Layout(rec)
    if rec.id ~= key then Switch(rec, key, prof) end
    rec.host:Show()
    if skill and max and rec.skillOf == key and rec.skill and skill > rec.skill and not Still() then
        rec.moment = { kind = skill >= max and "max" or "up", age = 0, from = rec.fx or 0, to = SkillPx(skill, max) }
    end
    rec.skill, rec.skillOf = skill, key
    rec.fx = FillPx(ratio)
    rec.maxed = (skill and max) and skill >= max or (not skill and ratio >= 0.999) or false
    rec.frame = rec.frame or 0
    Scrim(rec)
    Draw(rec)
    return true
end

-- Re-runs every bar after the setting changes.
function M.Refresh()
    for rec in pairs(recs) do
        if rec.repaint then pcall(rec.repaint) end
    end
end

function M.Register(rec)
    recs[rec] = true
    return rec
end

Config.OnChange(M.SETTING.key, M.Refresh)
