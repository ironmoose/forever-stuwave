-- Forever STUwave: ControlKit
-- The shared pieces of the controls kit (mockups/shared-controls-2026-11-12.html): the pixel model, the cut plate,
-- the one animation clock, the state tracker for a stock widget, and the registry the PanelSkins sweep walks. The
-- skins themselves (Core/CheckSkins.lua and the files after it) own what each control looks like.
--
-- Skin only. A stock widget keeps its rect, its scripts and its attributes: our plate is a child frame inside it,
-- its Blizzard art is held at alpha 0 (FS.HeldArt) and we follow it by post-hooks (HookScript, hooksecurefunc),
-- never SetScript or SetAttribute, never a resize, a reparent or a Hide of a Blizzard frame. A widget met in
-- combat is queued and skinned when combat ends (PanelSkins.DeferCombat). A value the client hands back is read
-- through FS.IsSecret first.
--
-- Pixel model. Every number in the kit is a PHYSICAL pixel of the mockup (FS.Layout.Controls, Theme tokens for
-- colour): one mock px is one screen px, the convention of the Mail build (LAYOUT_SCALE = 1 in Modules/Skins/
-- Mail.lua). Kit.U turns it into UI units at the pixel scale of the frame being laid out
-- (FS.FrameHelpers.PixelsPerUnit), which keeps every edge on a whole screen pixel at any UI scale; Kit.Reseat
-- lays everything out again when the scale changes.
--
-- Motion. One hidden frame runs one OnUpdate for every animation of every visible control (Kit.Animate); an
-- animation exists only while its control needs it, so a screen of idle boxes costs nothing.

local _, FS = ...

local Theme = FS.Theme

local Kit = {}
FS.ControlKit = Kit

Kit.LAYOUT_SCALE = 1

local function Weak() return setmetatable({}, { __mode = "k" }) end

local placed, fonts = Weak(), Weak()
-- regions anchored to both corners of their host, `inset` physical pixels in (Kit.Inset); a later Kit.Place takes one over
local insets = Weak()

-------------------------------------------------------------------------------
-- Small safe readers
-------------------------------------------------------------------------------

function Kit.Plain(v)
    if FS.IsSecret and FS.IsSecret(v) then return nil end
    return v
end

function Kit.Try(fn, ...)
    if type(fn) ~= "function" then return nil end
    local ok, a, b, c, d = pcall(fn, ...)
    if ok then return a, b, c, d end
    return nil
end

function Kit.TypeOf(obj)
    if type(obj) ~= "table" or type(obj.GetObjectType) ~= "function" then return nil end
    local ok, kind = pcall(obj.GetObjectType, obj)
    return ok and kind or nil
end

function Kit.Later(fn)
    if _G.C_Timer and _G.C_Timer.After then _G.C_Timer.After(0, fn) else fn() end
end

function Kit.Now()
    if type(_G.GetTime) == "function" then
        local ok, t = pcall(_G.GetTime)
        if ok and type(t) == "number" then return t end
    end
    return 0
end

-------------------------------------------------------------------------------
-- Pixels
-------------------------------------------------------------------------------

-- Physical pixels per UI unit at `frame` (1 when the client will not say).
function Kit.Ppu(frame)
    local helpers = FS.FrameHelpers
    if helpers and helpers.PixelsPerUnit then
        local ok, ppu = pcall(helpers.PixelsPerUnit, frame)
        if ok and type(ppu) == "number" and ppu > 0 then return ppu end
    end
    return 1
end

-- Physical pixels of the mockup to UI units at the pixel scale of `frame`.
function Kit.U(frame, n)
    return n * Kit.LAYOUT_SCALE / Kit.Ppu(frame)
end

-- A frame's size in physical pixels (nil, nil before it has one).
function Kit.SizePx(frame)
    local w, h = Kit.Try(frame.GetWidth, frame), Kit.Try(frame.GetHeight, frame)
    w, h = Kit.Plain(w), Kit.Plain(h)
    if type(w) ~= "number" or type(h) ~= "number" or w <= 0 or h <= 0 then return nil, nil end
    local ppu = Kit.Ppu(frame)
    return math.floor(w * ppu + 0.5), math.floor(h * ppu + 0.5)
end

local function Apply(obj)
    local p = placed[obj]
    if not p then return end
    local ppu = Kit.Ppu(p.host)
    local k = Kit.LAYOUT_SCALE / ppu
    obj:ClearAllPoints()
    obj:SetPoint(p.point, p.ref, p.relPoint, p.x * k, -p.y * k)
    if p.w then obj:SetSize(p.w * k, p.h * k) end
end

-- Seats `obj` so its `point` is at (x, y) physical pixels from `relPoint` of `ref` (x to the right, y DOWN), and sizes it
-- to w x h when given. `host` is the frame whose pixel scale rules (default `ref`). Recorded, so a change of pixel scale
-- re-seats everything in one pass.
function Kit.Place(obj, ref, x, y, w, h, point, relPoint, host)
    insets[obj] = nil
    placed[obj] = {
        ref = ref, x = x, y = y, w = w, h = h, point = point or "TOPLEFT", relPoint = relPoint or "TOPLEFT",
        host = host or ref,
    }
    Apply(obj)
    return obj
end

-- Re-seats one recorded object after its numbers changed (Kit.Move).
function Kit.Move(obj, x, y, w, h)
    local p = placed[obj]
    if not p then return end
    p.x, p.y = x, y
    if w then p.w, p.h = w, h end
    Apply(obj)
end

local reseaters = {}

-- Registers `fn` to run after every re-seat (a skin that centres a plate in a stock rect works out its offset again from
-- the new pixel size of that rect).
function Kit.OnReseat(fn)
    reseaters[#reseaters + 1] = fn
end

local function ApplyInset(obj)
    local r = insets[obj]
    if not r then return end
    local d = r.inset * Kit.LAYOUT_SCALE / Kit.Ppu(r.host)
    obj:ClearAllPoints()
    obj:SetPoint("TOPLEFT", r.host, "TOPLEFT", d, -d)
    obj:SetPoint("BOTTOMRIGHT", r.host, "BOTTOMRIGHT", -d, d)
end

-- Seats `obj` over the whole of `host`, `inset` physical pixels in on every side, anchored to the host's corners so it follows
-- the host's size whatever it was when the skin ran. Recorded, so a change of pixel scale re-seats it.
function Kit.Inset(obj, host, inset)
    placed[obj] = nil
    insets[obj] = { host = host, inset = inset or 0 }
    ApplyInset(obj)
    return obj
end

function Kit.Reseat()
    for obj in pairs(placed) do Apply(obj) end
    for obj in pairs(insets) do ApplyInset(obj) end
    for fs, f in pairs(fonts) do Theme.ApplyMono(fs, f.px * Kit.LAYOUT_SCALE / Kit.Ppu(f.host), f.color) end
    for _, fn in ipairs(reseaters) do pcall(fn) end
end

function Kit.Snap(t)
    if t.SetSnapToPixelGrid then
        pcall(t.SetSnapToPixelGrid, t, true)
        if t.SetTexelSnappingBias then pcall(t.SetTexelSnappingBias, t, 0) end
    end
end

function Kit.Mix(a, b, t)
    return { a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t }
end

-- A solid rectangle at (x, y) physical pixels from the top left of `parent`, w x h.
function Kit.Rect(parent, x, y, w, h, color, alpha, layer, sub)
    local t = parent:CreateTexture(nil, layer or "ARTWORK", nil, sub or 0)
    t:SetColorTexture(color[1], color[2], color[3], alpha or color[4] or 1)
    Kit.Snap(t)
    Kit.Place(t, parent, x, y, w, h)
    return t
end

-- One of the kit's baked glyph textures at (x, y) physical pixels from the top left of `parent`, w x h, white until tinted.
function Kit.Glyph(parent, path, x, y, w, h, color, alpha, layer, sub)
    local t = parent:CreateTexture(nil, layer or "ARTWORK", nil, sub or 0)
    t:SetTexture(path)
    Kit.Snap(t)
    Kit.Place(t, parent, x, y, w, h)
    if color then t:SetVertexColor(color[1], color[2], color[3], alpha or color[4] or 1) end
    return t
end

-- A mono label whose size follows the pixel scale. `px` is the glyph size in physical pixels.
function Kit.Label(parent, text, px, color, layer)
    local fs = parent:CreateFontString(nil, layer or "OVERLAY")
    fonts[fs] = { px = px, color = color, host = parent }
    Theme.ApplyMono(fs, px * Kit.LAYOUT_SCALE / Kit.Ppu(parent), color)
    if fs.SetWordWrap then fs:SetWordWrap(false) end
    fs:SetText(text or "")
    return fs
end

-- Restyles a Blizzard label to the kit's mono at `px` physical pixels in `color`, and keeps its size on the pixel scale.
function Kit.RestyleLabel(fs, host, px, color)
    if type(fs) ~= "table" or type(fs.SetFont) ~= "function" then return end
    fonts[fs] = { px = px, color = color, host = host }
    Theme.ApplyMono(fs, px * Kit.LAYOUT_SCALE / Kit.Ppu(host), color)
end

function Kit.Recolor(fs, color, alpha)
    local f = fonts[fs]
    if f then f.color = color end
    if fs.SetTextColor then fs:SetTextColor(color[1], color[2], color[3], alpha or color[4] or 1) end
end

-------------------------------------------------------------------------------
-- The accent roles and the picked themes' inks
-------------------------------------------------------------------------------

-- The two accents the kit's controls and the skins built on them draw with: HOT is the one a hovered edge, a focused field and
-- a title take (Synthwave's cyan), ON the one a selected tab, a checked box and a primary action take (its pink). They are their
-- own tables, copies of the power and health tokens at load, so a skin that holds one by reference follows it: a picked theme
-- writes them from its power and health (Rebind below). The two iron themes (Viking, Runestone) keep bars for bars and chrome
-- for chrome: HOT is their accent (the lit bronze or pale stone) and ON their rune glow, the pair the close button's ring and
-- glyph already wear (Core/ButtonSkins.lua).
Kit.HOT = { Theme.COLOR_POWER[1], Theme.COLOR_POWER[2], Theme.COLOR_POWER[3], 1 }
Kit.ON = { Theme.COLOR_HEALTH[1], Theme.COLOR_HEALTH[2], Theme.COLOR_HEALTH[3], 1 }

-- The controls kit's inks (Theme.COLOR_CTRL_*, Theme.COLOR_BUTTON_INK) are Synthwave's violets and are not among the thirteen
-- tokens a picked theme writes, so under every other theme each control face, edge, band, well and label drawn from them stayed
-- violet and lavender on a plate of another colour. Each is derived here from the palette the theme did write (plate, line,
-- track, edge, accent, muted, health): { ink, token, other, amount } is that token's rgb mixed toward `other` (a token name or
-- an { r, g, b }) by `amount`; the `iron` recipe (or the theme's own, ThemeMaterials.INKS) replaces it under the iron themes, whose selected face reads as bronze or
-- stone and not as the health colour. Run on Synthwave's own palette the recipes land within a few steps of its violets, so a
-- theme gets the same relationships in its own hues. The tables are written IN PLACE, so every skin that holds one by reference
-- follows. The derivation runs from Theme.OnRebind, which only a picked theme triggers: Synthwave keeps Theme.lua's values.
local WHITE = { 1, 1, 1 }
local INKS = {
    { "COLOR_CTRL_INK", "COLOR_BAR_TRACK" },
    { "COLOR_CTRL_DIM", "COLOR_BAR_BORDER" },
    { "COLOR_CTRL_SEL", "COLOR_BAR_TRACK", "COLOR_HEALTH", 0.14, iron = { "COLOR_BG", "COLOR_BORDER", 0.20 } },
    { "COLOR_CTRL_CELL", "COLOR_BAR_TRACK", "COLOR_BAR_BORDER", 0.45 },
    { "COLOR_CTRL_DIS", "COLOR_MUTED", "COLOR_BAR_TRACK", 0.50 },
    { "COLOR_CTRL_DISFILL", "COLOR_BAR_TRACK", "COLOR_BG", 0.40 },
    { "COLOR_CTRL_DISEDGE", "COLOR_BAR_BORDER", "COLOR_BAR_TRACK", 0.55 },
    { "COLOR_CTRL_WELL", "COLOR_BAR_TRACK", "COLOR_BAR_BORDER", 0.20 },
    { "COLOR_CTRL_BAND", "COLOR_BG", "COLOR_BORDER", 0.12 },
    { "COLOR_CTRL_TEXT", "COLOR_MENU_TEXT", WHITE, 0.88 },
    { "COLOR_CTRL_HAIR", "COLOR_BAR_BORDER", "COLOR_BAR_TRACK", 0.45 },
    { "COLOR_CTRL_HINT", "COLOR_MUTED", "COLOR_BAR_TRACK", 0.35 },
    { "COLOR_BUTTON_INK", "COLOR_BAR_TRACK", "COLOR_BG", 0.50 },
}

local function MixOf(token, other, amount)
    local a = type(token) == "table" and token or Theme[token]
    if type(a) ~= "table" then return nil end
    local b = type(other) == "table" and other or other and Theme[other]
    if type(b) ~= "table" then return a[1], a[2], a[3] end
    return Theme.MixRgb(a, b, amount or 0.5)
end

local function Write(target, token, other, amount)
    local r, g, b = MixOf(token, other, amount)
    if type(target) == "table" and r then target[1], target[2], target[3] = r, g, b end
end

-- Colours a skin wrote out as numbers at file scope (its own row, band or panel violet): `tbl` is rewritten to the same kind of
-- mix once the inks above are, for every picked theme (a plain copy of one token is Theme.Bind; a mix needs this). A table
-- registered after a theme was applied is written at once. Returns `tbl`, so a table reads
-- `row = Kit.InkBind({ 0.059, 0.031, 0.125 }, "COLOR_CTRL_INK", "COLOR_CTRL_BAND", 0.45)`; its own alpha is kept.
local bound = {}
local rebound = false
function Kit.InkBind(tbl, token, other, amount)
    bound[#bound + 1] = { tbl, token, other, amount }
    if rebound then Write(tbl, token, other, amount) end
    return tbl
end

local function Rebind()
    local mats = FS.ThemeMaterials
    local iron = mats and type(mats.IsIron) == "function" and mats.IsIron() or false
    local hot, on = Theme.COLOR_POWER, Theme.COLOR_HEALTH
    if iron then
        hot = Theme.COLOR_MENU_TEXT or Theme.COLOR_BORDER
        local rune = mats.Rune and mats.Rune()
        on = rune and rune.glow or Theme.COLOR_BORDER
    end
    Kit.HOT[1], Kit.HOT[2], Kit.HOT[3] = hot[1], hot[2], hot[3]
    Kit.ON[1], Kit.ON[2], Kit.ON[3] = on[1], on[2], on[3]
    rebound = true
    for _, ink in ipairs(INKS) do
        local recipe = iron and ((mats.INKS and mats.INKS[Theme.paletteId or Theme.materialsId or ""] or {})[ink[1]] or ink.iron)
        if recipe then
            Write(Theme[ink[1]], recipe[1], recipe[2], recipe[3])
        else
            Write(Theme[ink[1]], ink[2], ink[3], ink[4])
        end
    end
    for _, entry in ipairs(bound) do Write(entry[1], entry[2], entry[3], entry[4]) end
end
if type(Theme.bound) == "table" and type(Theme.OnRebind) == "function" and type(Theme.MixRgb) == "function" then
    Theme.OnRebind(Rebind)
end

-------------------------------------------------------------------------------
-- Cut plate
-------------------------------------------------------------------------------

-- A two-corner cut plate drawn on `host` (a frame whose rect is the plate, w x h physical pixels): a nine-sliced fill and a
-- one pixel ring at chamfer `c` (snapped to the baked set), plus an optional inner ring one pixel in at c - 1, so a 2 px
-- edge is two rings whose diagonals sit side by side. Returns the plate; Plate.Paint recolours it.
-- The rings are sliced past the whole corner of the theme's art (Theme.RingMargin: one texel more in Viking, Runestone, Ice and
-- Fire, so no chunky cap is stretched along the side). Under the iron themes the plate is ONE stroke at the iron stair: a second
-- ring one pixel in would draw the stair twice side by side, so there is no inner ring (PaintPlate's edge width is then ignored).
function Kit.Plate(host, c, w, h)
    c = Theme.SnapCut(c)
    local plate = { host = host, c = c, w = w, h = h }
    plate.fill = Theme.AddCutSliceFill(host, Theme.COLOR_CTRL_INK, c)
    if not plate.fill then
        plate.fill = host:CreateTexture(nil, "BACKGROUND", nil, -6)
        plate.fill:SetAllPoints(host)
        plate.flat = true
    end
    local path = Theme.Cut2ButtonSet(c)
    plate.ring = Theme.AddSliceTexture(host, path, { 1, 1, 1, 1 }, "BORDER", 1)
    Theme.ApplyNineSlice(plate.ring, Theme.RingMargin(c))
    local mats = FS.ThemeMaterials
    local iron = mats and type(mats.IsIron) == "function" and mats.IsIron()
    local inner = Theme.SnapCut(c - 1)
    if not iron and inner > 0 and inner < c then
        local innerPath = Theme.Cut2ButtonSet(inner)
        plate.ring2 = Theme.AddSliceTexture(host, innerPath, { 1, 1, 1, 1 }, "BORDER", 1)
        Theme.ApplyNineSlice(plate.ring2, Theme.RingMargin(inner))
        -- one pixel in on the host's corners, never a size read at skin time: a host read before its final scale or size drew
        -- this ring off the plate (the battleground invite keys' hover ring sat 178 x 33 on a 115 x 22 key)
        Kit.Inset(plate.ring2, host, 1)
        plate.ring2:Hide()
    end
    return plate
end

-- Paints a plate: the face colour (and alpha), the edge colour (and alpha) and the edge width in pixels (1 or 2).
function Kit.PaintPlate(plate, fill, fillAlpha, edge, edgeAlpha, edgePx)
    if fill then
        if plate.flat then plate.fill:SetColorTexture(fill[1], fill[2], fill[3], fillAlpha or 1)
        else plate.fill:SetVertexColor(fill[1], fill[2], fill[3], fillAlpha or 1) end
    end
    if edge then
        plate.ring:SetVertexColor(edge[1], edge[2], edge[3], edgeAlpha or 1)
        if plate.ring2 then
            if edgePx == 2 then
                plate.ring2:SetVertexColor(edge[1], edge[2], edge[3], edgeAlpha or 1)
                plate.ring2:Show()
            else
                plate.ring2:Hide()
            end
        end
    end
end

-------------------------------------------------------------------------------
-- Lock-on reticle
-------------------------------------------------------------------------------

local RETICLE_BARS = { "tlH", "tlV", "trH", "trV", "brH", "brV", "blH", "blV" }

-- The mockup's reticle(): four corners, each an L of two bars (`H` across, `V` along the side), drawn on `parent` and cyan until
-- Kit.PaintReticle says otherwise. The bars start hidden-in-place at 1 x 1; Kit.SeatReticle lays them out.
function Kit.Reticle(parent, layer, sub)
    local r = { parent = parent }
    for _, key in ipairs(RETICLE_BARS) do
        r[key] = Kit.Rect(parent, 0, 0, 1, 1, Kit.HOT, 1, layer or "OVERLAY", sub or 0)
    end
    return r
end

-- Seats the corners around the rect (x, y, w, h) physical pixels from the top left of the reticle's parent, `pad` out from it
-- and `len` long. The path of the mockup runs on the rect and a stroke of STROKE px is centred on it, so each corner
-- reaches half a stroke past the path; the two bars of a corner meet without overlapping.
function Kit.SeatReticle(r, x, y, w, h, pad, len)
    local sw = FS.Layout.Controls.STROKE
    local half = sw / 2
    local X, Y, W, H = x - pad, y - pad, w + 2 * pad, h + 2 * pad
    local side = len - half
    Kit.Move(r.tlH, X - half, Y - half, len + half, sw)
    Kit.Move(r.tlV, X - half, Y + half, sw, side)
    Kit.Move(r.trH, X + W - len, Y - half, len + half, sw)
    Kit.Move(r.trV, X + W - half, Y + half, sw, side)
    Kit.Move(r.brH, X + W - len, Y + H - half, len + half, sw)
    Kit.Move(r.brV, X + W - half, Y + H - len, sw, side)
    Kit.Move(r.blH, X - half, Y + H - half, len + half, sw)
    Kit.Move(r.blV, X - half, Y + H - len, sw, side)
end

function Kit.PaintReticle(r, color, alpha)
    for _, key in ipairs(RETICLE_BARS) do r[key]:SetColorTexture(color[1], color[2], color[3], alpha or color[4] or 1) end
end

function Kit.ShowReticle(r, shown)
    for _, key in ipairs(RETICLE_BARS) do r[key]:SetShown(shown and true or false) end
end

-------------------------------------------------------------------------------
-- Motion
-------------------------------------------------------------------------------

local anims, byOwner = {}, Weak()
local ticker

local function Compact()
    local n = 0
    for i = 1, #anims do
        local a = anims[i]
        if not a.dead then
            n = n + 1
            anims[n] = a
        end
    end
    for i = #anims, n + 1, -1 do anims[i] = nil end
    if ticker and n == 0 then ticker:Hide() end
end

local function Tick(_, dt)
    local now = Kit.Now()
    local n = #anims
    local sweep = false
    for i = 1, n do
        local a = anims[i]
        if a and not a.dead then
            local visible = true
            if type(a.owner.IsVisible) == "function" then visible = a.owner:IsVisible() end
            if visible then
                if a.start == nil then a.start = now end
                local ok = pcall(a.fn, dt, now - a.start, a)
                if not ok then a.dead = true; sweep = true end
            end
        elseif a then
            sweep = true
        end
    end
    if sweep then Compact() end
end

-- Runs `fn(dt, elapsed, anim)` every frame while `owner` is visible, replacing any animation `owner` already has under
-- `key`. `elapsed` is seconds since the first frame it ran. `fn` ends itself with Kit.StopAnimate(owner, key); an `fn` that
-- throws is stopped.
function Kit.Animate(owner, key, fn)
    Kit.StopAnimate(owner, key)
    local a = { owner = owner, key = key, fn = fn }
    anims[#anims + 1] = a
    byOwner[owner] = byOwner[owner] or {}
    byOwner[owner][key] = a
    if not ticker then
        ticker = CreateFrame("Frame")
        ticker:SetScript("OnUpdate", Tick)
    end
    ticker:Show()
    return a
end

function Kit.StopAnimate(owner, key)
    local list = byOwner[owner]
    local a = list and list[key]
    if a then
        a.dead = true
        list[key] = nil
    end
end

function Kit.IsAnimating(owner, key)
    local list = byOwner[owner]
    return list ~= nil and list[key] ~= nil
end

-- Number of running animations, for the harness.
function Kit.AnimationCount()
    local n = 0
    for _, a in ipairs(anims) do
        if not a.dead then n = n + 1 end
    end
    return n
end

-- Easing, in the CSS vocabulary of the mockup: p in 0..1 to 0..1.
Kit.Ease = {
    outQuad = function(p) return 1 - (1 - p) * (1 - p) end,
    inOutSine = function(p) return 0.5 - 0.5 * math.cos(math.pi * p) end,
}

-- The breathing LED: 1 down to `floor` at the half period and back (the mockup's `pulse`, ease in out).
function Kit.Pulse(elapsed, period, floor)
    local p = (elapsed % period) / period
    local down = p < 0.5 and p * 2 or (1 - p) * 2
    return 1 - (1 - floor) * Kit.Ease.inOutSine(down)
end

-------------------------------------------------------------------------------
-- Deferral, hooks and widget state
-------------------------------------------------------------------------------

local queued, queuedFlush = {}, false

-- Runs `fn` now, or after combat ends when the player is in combat (PanelSkins.DeferCombat, one wait for any number of
-- widgets).
function Kit.Defer(fn)
    if not (type(InCombatLockdown) == "function" and InCombatLockdown()) then return fn() end
    queued[#queued + 1] = fn
    if queuedFlush then return end
    queuedFlush = true
    local panelSkins = FS.PanelSkins
    local function flush()
        queuedFlush = false
        local list = queued
        queued = {}
        for _, f in ipairs(list) do pcall(f) end
    end
    if panelSkins and panelSkins.DeferCombat then panelSkins.DeferCombat(flush) else flush() end
end

local failed = {}

-- Reports a skin that threw, once per `label` (FS.LogDegradeOnce prints every call, so the dedupe is ours): the widget keeps
-- whatever was drawn before the failure and the stock look is never hidden by a half built skin.
function Kit.Fail(label, err)
    if failed[label] then return end
    failed[label] = true
    local log = FS.LogDegradeOnce
    if log then pcall(log, "controlkit:" .. label, ("Forever STUwave: the %s skin failed: %s"):format(label, tostring(err))) end
end

-- True when `obj` is one of the `roots` (global names) or sits anywhere inside one.
local function InTree(obj, roots)
    local wanted = {}
    for _, name in ipairs(roots) do
        local root = _G[name]
        if type(root) == "table" then wanted[root] = true end
    end
    if next(wanted) == nil then return false end
    for _ = 1, 30 do
        if type(obj) ~= "table" then return false end
        if wanted[obj] then return true, obj end
        local get = obj.GetParent
        if type(get) ~= "function" then return false end
        local ok, parent = pcall(get, obj)
        obj = ok and parent or nil
    end
    return false
end

-- True when `obj` is the world map or sits anywhere inside it (the quest log pane, the canvas, its keys and fields).
function Kit.InMapTree(obj) return InTree(obj, { "WorldMapFrame" }) end

-- The Blizzard trees whose own steps an addon script hook must never run inside: the world map (its pins are acquired
-- under the taint, and SetPassThroughButtons is blocked in combat), the objective tracker (a tainted layout pass marks it
-- dirty, and the next frame's update reads auras that are secret to a tainted caller) and the stock quest timer.
Kit.GUARDED_ROOTS = { "WorldMapFrame", "ObjectiveTrackerFrame", "QuestTimerFrame" }
function Kit.InGuardedTree(obj) return InTree(obj, Kit.GUARDED_ROOTS) end

-- Inside the world map (and every Kit.GUARDED_ROOTS tree) an OnShow, OnHide or OnSizeChanged script hook of ours runs within the map's own show, minimize and
-- resize steps and leaves the rest of that step tainted: the canvas then recomputes its scale and acquires its quest pins
-- under our taint, and in combat SetPassThroughButtons on a pin is blocked. There the hook becomes a post-hook on the methods
-- that make the change (hooksecurefunc hands the caller back untainted). A show that comes only from a parent being shown
-- no longer reaches such a hook; the map skin repaints on the map's own show for that.
-- Every script a Lua call fires on the spot is listed (enable state, value and text included): those run inside whatever
-- map step made the call. Mouse scripts are dispatched on their own and stay script hooks.
local MAP_METHODS = { OnShow = { "Show", "SetShown" }, OnHide = { "Hide", "SetShown" },
    OnSizeChanged = { "SetSize", "SetWidth", "SetHeight" }, OnEnable = { "Enable", "SetEnabled" },
    OnDisable = { "Disable", "SetEnabled" }, OnValueChanged = { "SetValue" }, OnTextChanged = { "SetText" },
    OnMinMaxChanged = { "SetMinMaxValues" } }

-- The world map opened ("WorldMapOnShow") or closed ("WorldMapOnHide"), from the game's own signal: it is sent last in the
-- map's show and runs each listener apart (secureexecuterange), so nothing of ours sits on the map's Show, whose steps
-- write the canvas scale and make the pins. One listener per signal, however many parts wait for it. A client without
-- the signal gets a post-hook on the method instead.
local mapWaits = {}
function Kit.OnMapSignal(signal, fn)
    local list = mapWaits[signal]
    if list then
        list[#list + 1] = fn
        return
    end
    list = { fn }
    mapWaits[signal] = list
    local function run()
        for _, f in ipairs(list) do pcall(f) end
    end
    local registry = _G.EventRegistry
    if type(registry) == "table" and type(registry.RegisterCallback) == "function"
        and pcall(registry.RegisterCallback, registry, signal, run, list) then return end
    local show = signal == "WorldMapOnShow"
    Kit.HookFunc(_G.WorldMapFrame, show and "Show" or "Hide", run)
    Kit.HookFunc(_G.WorldMapFrame, "SetShown", run)
end

local MAP_SIGNALS = { OnShow = "WorldMapOnShow", OnHide = "WorldMapOnHide" }

function Kit.HookScript(obj, script, fn)
    if type(obj) ~= "table" or type(obj.HookScript) ~= "function" then return end
    local methods = MAP_METHODS[script]
    local guarded, root = false, nil
    if methods then guarded, root = InTree(obj, Kit.GUARDED_ROOTS) end
    if guarded and root == _G.WorldMapFrame and MAP_SIGNALS[script] then
        if obj == root then
            Kit.OnMapSignal(MAP_SIGNALS[script], function() fn(obj) end)
            return
        end
        for _, m in ipairs(methods) do Kit.HookFunc(obj, m, function(self) fn(self) end) end
        -- a child shown with its window (the map's close key) gets no Show call of its own
        if script == "OnShow" then
            Kit.OnMapSignal("WorldMapOnShow", function()
                local ok, visible = pcall(obj.IsVisible, obj)
                if ok and visible then fn(obj) end
            end)
        end
        return
    end
    if guarded then
        for _, m in ipairs(methods) do Kit.HookFunc(obj, m, function(self) fn(self) end) end
        -- a child shown with its window gets no Show call of its own: the window's Show stands in
        if script == "OnShow" and root ~= obj then
            local function viaRoot()
                local ok, visible = pcall(obj.IsVisible, obj)
                if ok and visible then fn(obj) end
            end
            Kit.HookFunc(root, "Show", viaRoot)
            Kit.HookFunc(root, "SetShown", viaRoot)
        end
        return
    end
    pcall(obj.HookScript, obj, script, fn)
end

function Kit.HookFunc(obj, method, fn)
    if type(obj) == "table" and type(obj[method]) == "function" and type(hooksecurefunc) == "function" then
        pcall(hooksecurefunc, obj, method, fn)
    end
end

-------------------------------------------------------------------------------
-- The game's modern menus
-------------------------------------------------------------------------------

-- Kit.OnMenu(fn): fn(menu, opened) runs for every menu frame of the modern Menu system, submenus included, once its rows
-- exist and it is on screen (opened true), and again after a click that rebuilt the rows of a menu that stayed open (a tick
-- box list; opened false).
--
-- The manager's GetOpenMenu answers the ROOT menu, never a submenu. A submenu is only ever handed to the callback of
-- AddMenuAcquiredCallback, and that runs before its rows are built and before it is shown (Blizzard_Menu/Menu.lua,
-- GenerateMenuInternal). So a frame of ours sits on each menu frame, and its OnShow is the moment to work.
local menuFns, menuWatch, menuHooked = {}, Weak(), false

local function RunMenu(menu, opened)
    for _, fn in ipairs(menuFns) do
        local ok, err = pcall(fn, menu, opened)
        if not ok then Kit.Fail("menu", err) end
    end
end

local function WatchMenu(menu)
    if type(menu) ~= "table" or menuWatch[menu] then return end
    local w = CreateFrame("Frame", nil, menu)
    menuWatch[menu] = w
    local function listen()
        if type(w.RegisterEvent) == "function" then pcall(w.RegisterEvent, w, "GLOBAL_MOUSE_UP") end
    end
    w:SetScript("OnShow", function() listen(); RunMenu(menu, true) end)
    w:SetScript("OnHide", function() if type(w.UnregisterAllEvents) == "function" then w:UnregisterAllEvents() end end)
    w:SetScript("OnEvent", function()
        Kit.Later(function() if w:IsVisible() then RunMenu(menu, false) end end)
    end)
    return w, listen
end

local function HookMenus()
    if menuHooked or type(_G.Menu) ~= "table" or type(_G.Menu.GetManager) ~= "function" then return end
    local ok, manager = pcall(_G.Menu.GetManager)
    if not (ok and type(manager) == "table" and type(manager.GetOpenMenu) == "function"
        and type(manager.OpenMenu) == "function") then return end
    local hooked = Weak()   -- a description reopened later keeps its one callback
    local function opened(_, _, description)
        if type(description) == "table" and not hooked[description]
            and type(description.AddMenuAcquiredCallback) == "function" then
            hooked[description] = true
            pcall(description.AddMenuAcquiredCallback, description, function(menu) WatchMenu(menu) end)
        end
        -- the root is up by now: the first time its frame is met, our frame on it missed the show
        local okMenu, menu = pcall(manager.GetOpenMenu, manager)
        if not (okMenu and type(menu) == "table") then return end
        local fresh, listen = WatchMenu(menu)
        if fresh then listen(); RunMenu(menu, true) end
    end
    Kit.HookFunc(manager, "OpenMenu", opened)
    Kit.HookFunc(manager, "OpenContextMenu", opened)
    menuHooked = true
end

function Kit.OnMenu(fn)
    menuFns[#menuFns + 1] = fn
    HookMenus()
    if not menuHooked then Kit.Later(HookMenus) end
end

function Kit.MenusHooked() return menuHooked end

local heldFrames, zeroing = Weak(), Weak()

-- Keeps a Blizzard FRAME that only carries art (a slider's NineSlice) at alpha 0, the way FS.HeldArt keeps a texture: alpha
-- survives Show, Hide and layout, and a SetAlpha post-hook writes 0 again. Never a Hide, never a resize.
function Kit.HoldFrame(frame)
    if type(frame) ~= "table" or heldFrames[frame] or type(frame.SetAlpha) ~= "function" then return end
    local function zero()
        if zeroing[frame] then return end
        zeroing[frame] = true
        pcall(frame.SetAlpha, frame, 0)
        zeroing[frame] = nil
    end
    zero()
    if type(hooksecurefunc) ~= "function" then
        heldFrames[frame] = true
        return
    end
    if pcall(hooksecurefunc, frame, "SetAlpha", zero) then heldFrames[frame] = true end
end

-- Follows a stock widget's state for `repaint(widget)`: hover, pressed, enabled, shown. Returns the state table
-- { hover, pressed } that repaint reads. Post-hooks only.
function Kit.Track(widget, repaint)
    local state = { hover = false, pressed = false }
    local function again() repaint(widget) end
    Kit.HookScript(widget, "OnEnter", function() state.hover = true; again() end)
    Kit.HookScript(widget, "OnLeave", function() state.hover, state.pressed = false, false; again() end)
    Kit.HookScript(widget, "OnMouseDown", function() state.pressed = true; again() end)
    Kit.HookScript(widget, "OnMouseUp", function() state.pressed = false; again() end)
    Kit.HookScript(widget, "OnShow", function() state.hover, state.pressed = false, false; again() end)
    Kit.HookScript(widget, "OnEnable", again)
    Kit.HookScript(widget, "OnDisable", again)
    for _, method in ipairs({ "Enable", "Disable", "SetEnabled" }) do Kit.HookFunc(widget, method, again) end
    return state
end

-- Enabled as the stock widget reports it (true when it will not say).
function Kit.IsEnabled(widget)
    if type(widget.IsEnabled) ~= "function" then return true end
    local ok, v = pcall(widget.IsEnabled, widget)
    if not ok then return true end
    v = Kit.Plain(v)
    if v == nil then return true end
    return v and true or false
end

-------------------------------------------------------------------------------
-- Registry: what the PanelSkins sweep asks about a widget
-------------------------------------------------------------------------------

local specs = {}

-- Registers a control skin: `match(widget)` tells by object type and template traits (never by name), `skin(widget)`
-- skins it (idempotent), `parts(widget)` returns what it drew on it, or nil when it has not been skinned. `into` is
-- true for a skin that owns its whole subtree (the sweep does not walk into the widget).
function Kit.Register(name, spec)
    spec.name = name
    for i, existing in ipairs(specs) do
        if existing.name == name then specs[i] = spec return spec end
    end
    specs[#specs + 1] = spec
    return spec
end

function Kit.Classify(widget)
    for _, spec in ipairs(specs) do
        local ok, hit = pcall(spec.match, widget)
        if ok and hit then return spec end
    end
    return nil
end

-- Skins `widget` with the first skin that claims it. Returns the spec and whether it skinned now.
function Kit.SkinWidget(widget)
    local spec = Kit.Classify(widget)
    if not spec then return nil, false end
    if spec.parts(widget) then return spec, false end
    spec.skin(widget)
    return spec, spec.parts(widget) ~= nil
end

-- Re-lays out on a change of pixel scale.
local watcher = CreateFrame("Frame")
for _, event in ipairs({ "UI_SCALE_CHANGED", "DISPLAY_SIZE_CHANGED" }) do pcall(watcher.RegisterEvent, watcher, event) end
watcher:SetScript("OnEvent", function() Kit.Reseat() end)
