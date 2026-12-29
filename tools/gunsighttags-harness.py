#!/usr/bin/env python3
"""Runs the real GunsightTags.lua (the KICK style tags on the target box) headless against a mock WoW API.

GunsightTags.lua draws three tags on the target info box of the Gunsight HUD, in the shape of the KICK tag
(the design mockup, tag() and tags()): level and class on the top edge, health
percent and target of target on the bottom edge. This harness reuses the gunsightboxes-harness world (REAL
CastBars.lua, ChevronCastBar.lua, Layout.lua, Config.lua, Gunsight.lua, GunsightBoxes.lua and GunsightTape.lua)
and adds the real GunsightTags.lua, a mock secure button (a frame made from a Secure template is protected and
every Show, Hide, SetPoint, SetSize and EnableMouse on it, or on the frame it hangs from, throws in combat) and the
unit APIs the tags read. It pins:

  * settings: the three FS.Config keys default on and pin nothing, a change applies live (profile switch too);
  * geometry: the seats, sizes, chamfer, fill and text size are parsed back out of the mockup, at two UI heights,
    and the tags ride the box top (so the numbers' growth moves them with KICK);
  * level tag: the digits alone (no "L", no classification word: the icon is a later concept), "??" for level
    below 1, the plate sized to the text (5 pad, [icon, 3 gap], digits, 5 pad, 15 minimum, pinned in LEVEL_TAG), growing right from the same seat; a secret level goes only through SetFormattedText and reserves two
    digits without measuring; the width follows a target change and a font that lands a frame late;
  * health: the percent goes through the box's own WritePercent (the engine's percent, a secret never divided) and
    follows UNIT_HEALTH, and nothing is written with the tag off;
  * target of target: a SecureUnitButtonTemplate button with type1 = target and unit = targettarget set from plain
    Lua, the name alone (a secret name goes straight to SetText), a leaf seat of its own anchored to the box
    anchor (never to the box frame), only SetAlpha in combat, the deferred pieces applied at PLAYER_REGEN_ENABLED,
    and a build in combat that waits for the end of it;
  * target menu: a second SecureUnitButtonTemplate button (unit target, *type2 togglemenu, registered for RightButtonUp
    only, the unit watch hiding it with no target) covering the box exactly from the box anchor, with left and middle
    clicks passed through and the wheel untouched, built and reseated out of combat only, never shown or hidden by us,
    mouse on only while the tgt piece is, and left off (logged once) when pass-through is missing or does not read back.

  * player class badge: a tone framed 26 px tile on the box's top left corner holding Blizzard's round class icon with the
    CLASS_ICON_TCOORDS cut, for a player target only; the level tag slides to dx 17 while it shows; a secret or missing
    UnitIsPlayer / UnitClass, a missing CLASS_ICON_TCOORDS or an unknown token draws nothing and leaves the tag at dx 1; cleared on
    every target change, re-read next frame and at the end of combat; no mouse; nothing allocated after the build.

The mock is strict and is NOT the real client.

    python3 tools/gunsighttags-harness.py

Exit 0 = every check passed. GUNSIGHTTAGS_LUA=<path> runs another file in place of GunsightTags.lua.
"""

from __future__ import annotations

import importlib.util
import os
import re
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaError, LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
ADDON = HERE.parent / "forever-stuwave"
TAGS = Path(os.environ.get("GUNSIGHTTAGS_LUA") or ADDON / "Modules/CombatHud/GunsightTags.lua")
TOC = ADDON / "forever-stuwave.toc"
MOCKUP = HERE.parent / "mockups" / "gunsight-modules-concepts-v7-2026-10-08.html"
# The level plate's geometry, pinned here: pad 5, icon gap 3, minimum width 15, Mononoki's digit advance 575/1024 em.
# These came from the design mockup (var PAD, GAP, MINW, ADV); the mockup is disposable,
# so the harness no longer reads it.
LEVEL_TAG = dict(ADV=575 / 1024, PAD=5, GAP=3, MINW=15)


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


BH = _load("gunsightboxes_harness", "gunsightboxes-harness.py")
TH, CB, CHEV = BH.TH, BH.CB, BH.CHEV


def _m(pattern: str, text: str, what: str) -> re.Match:
    m = re.search(pattern, text)
    if not m:
        sys.exit(f"mockup: cannot find {what} (pattern {pattern!r}); the mockup changed shape")
    return m


# The target of target plate grows with the box (+20 image px, the design mockup) and wears the
# ping reticle (the design mockup, concept A) inside its left pad. Both mockups are disposable, so
# the numbers are pinned here. Rects are x, y, w, h in image px inside the 9 x 9 reticle box; the ring is a circle of radius
# 2.5 and stroke 1 about (4.5, 4.5), so its bounding square is 6 wide from 1.5. The ticks are the path M4.5 0V2 M4.5 7V9
# M0 4.5H2 M7 4.5H9 (stroke 1, butt caps) and the dot is the 1 x 1 rect at (4, 4).
TOT_WIDEN = 20
RETICLE_A = dict(
    size=9, gap=2, x=3, y=3,
    ring=(1.5, 1.5, 6, 6),
    ticks=dict(top=(4, 0, 1, 2), bottom=(4, 7, 1, 2), left=(0, 4, 2, 1), right=(7, 4, 2, 1)),
    dot=(4, 4, 1, 1),
)


def mockup_tags() -> dict:
    """Everything tag() and tags() own in the v7 mockup."""
    src = MOCKUP.read_text(encoding="utf-8")
    h, chamfer = _m(r"points=\"'\+ch\(x,y,w,(\d+),(\d+)\)\+'\" fill=\"rgba\(13,6,32,\.95\)\"", src, "tag shape").groups()
    fill_a = _m(r"fill=\"rgba\(13,6,32,(\.\d+)\)\" stroke=\"'\+C\.pink\+'\"", src, "tag fill").group(1)
    text_y, size = _m(r"<text x=\"'\+\(x\+w/2\)\+'\" y=\"'\+\(y\+(\d+)\)\+'\" font-size=\"(\d+)\"", src, "tag text").groups()
    level = _m(r"tag\((\d+),(\d+),(\d+),'L62 <tspan fill=\"'\+C\.gold\+'\">ELITE</tspan>',C\.white\)", src, "level tag").groups()
    health = _m(r"tag\((\d+),(\d+),(\d+),'62%',C\.green\)", src, "health tag").groups()
    tot = _m(r"tag\((\d+),(\d+),(\d+),'ToT <tspan fill=\"'\+C\.cyan\+'\">KERRA</tspan>',C\.white\)", src, "target of target tag").groups()
    boxes = BH.mockup_boxes()
    return dict(
        H=int(h), CHAMFER=int(chamfer), FILL_A=float(fill_a), TEXT_Y=int(text_y), TEXT_SIZE=int(size),
        LEVEL=dict(x=int(level[0]), y=int(level[1]), w=int(level[2])),
        HEALTH=dict(x=int(health[0]), y=int(health[1]), w=int(health[2])),
        TOT=dict(x=int(tot[0]), y=int(tot[1]), w=int(tot[2]) + TOT_WIDEN),
        RETICLE=RETICLE_A,
        LT=LEVEL_TAG,
        BOXR=boxes["base"]["BOXR"], TB_GROW=boxes["TB_GROW"],
    )


TAGS_MOCK = r"""
local Region = getmetatable(UIParent)
__combat = false
function InCombatLockdown() return __combat end
-- The units the tags read.
__units.targettarget = { exists = true, name = "Kerra" }
__units.target.level, __units.target.class = 62, "elite"
function UnitLevel(u) return __units[u].level end
function UnitClassification(u) return __units[u].class end
-- The player class badge reads UnitIsPlayer and UnitClass (the classFile token is the second return) and Blizzard's own
-- CLASS_ICON_TCOORDS. A key that is secret must never index the table: its __index throws for any key it does not hold.
function UnitIsPlayer(u) return __units[u].isPlayer end
function UnitClass(u)
    local file = __units[u].classFile
    if file == nil then return nil end
    return "Class", file
end
CLASS_ICON_TCOORDS = setmetatable({
    WARRIOR = { 0, 0.25, 0, 0.25 }, MAGE = { 0.25, 0.5, 0, 0.25 }, ROGUE = { 0.5, 0.75, 0, 0.25 }, DRUID = { 0.75, 1, 0, 0.25 },
    HUNTER = { 0, 0.25, 0.25, 0.5 }, SHAMAN = { 0.25, 0.5, 0.25, 0.5 }, PRIEST = { 0.5, 0.75, 0.25, 0.5 }, WARLOCK = { 0.75, 1, 0.25, 0.5 },
    PALADIN = { 0, 0.25, 0.5, 0.75 },
}, { __index = function(_, k) if FS.IsSecret(k) then error("CLASS_ICON_TCOORDS indexed with a secret") end end })
-- Widget methods a secure unit button needs, and a record of what SetFormattedText was handed.
function Region:SetAttribute(k, v) self._attrs = self._attrs or {}; self._attrs[k] = v end
function Region:GetAttribute(k) return self._attrs and self._attrs[k] end
function Region:EnableMouse(v) self._mouse = v and true or false end
function Region:IsMouseEnabled() return self._mouse == true end
function Region:RegisterForClicks(...) self._clicks = { ... } end
function Region:IsProtected() return self._protected == true end
-- The mouse routing the target menu button relies on (all three are in the 16001 widget dump): which buttons fall through to
-- the frame behind, a read back of that, and the wheel. RegisterUnitWatch is the client's own show / hide by unit.
function Region:SetPassThroughButtons(...) self._pass = { ... } end
function Region:ShouldButtonPassThrough(b)
    for _, v in ipairs(self._pass or {}) do if v == b then return true end end
    return false
end
function Region:EnableMouseWheel(v) self._wheel = v and true or false end
__watched = {}
function RegisterUnitWatch(f) __watched[f] = true end
do
    local real = Region.SetFormattedText
    function Region:SetFormattedText(fmt, ...)
        self._fmt, self._args = fmt, { n = select("#", ...), ... }
        return real(self, fmt, ...)
    end
end
-- A frame made from a Secure template is protected.
__secure = {}
do
    local origCreate = CreateFrame
    function CreateFrame(kind, name, parent, tmpl)
        local f = origCreate(kind, name, parent, tmpl)
        f._template = tmpl
        if type(tmpl) == "string" and tmpl:find("Secure") then
            f._protected = true
            __secure[#__secure + 1] = f
        end
        return f
    end
end
-- In combat a protected frame, and a frame a protected frame hangs from, takes no Show, Hide, SetPoint,
-- ClearAllPoints, SetSize, SetWidth, SetHeight, SetAttribute or EnableMouse; the walk runs up through Gunsight's own
-- anchor frames and its root, so a reseat in combat is caught.
local function hangsFrom(p, f, seen)
    for _, pt in pairs(p._points) do
        local r = pt.rel
        if type(r) == "table" and not seen[r] then
            if r == f then return true end
            seen[r] = true
            if hangsFrom(r, f, seen) then return true end
        end
    end
    return false
end
function __restricted(f)
    if f._protected then return true end
    for _, p in ipairs(__secure) do
        if hangsFrom(p, f, {}) then return true end
    end
    return false
end
-- Every frame a protected frame hangs from, all the way up (Gunsight's anchors included): the anchor family.
function __family(p)
    local out, seen = {}, {}
    local function walk(f)
        for _, pt in pairs(f._points) do
            local r = pt.rel
            if type(r) == "table" and not seen[r] then seen[r] = true; out[#out + 1] = r; walk(r) end
        end
    end
    walk(p)
    return out
end
-- A frame that is a parent (at any depth) of a protected frame: hiding it in combat is blocked too.
function __parentsProtected(f)
    for _, p in ipairs(__secure) do
        local a = p._parent
        while a do
            if a == f then return true end
            a = a._parent
        end
    end
    return false
end
local hides = { Show = true, Hide = true, SetShown = true }
__blocked = {}
for _, name in ipairs({ "Show", "Hide", "SetShown", "SetPoint", "ClearAllPoints", "SetSize", "SetWidth", "SetHeight",
                        "SetAttribute", "EnableMouse", "SetPassThroughButtons", "EnableMouseWheel", "SetFrameLevel" }) do
    local real = Region[name]
    Region[name] = function(self, ...)
        if hides[name] and __watched[self] then
            error("a unit-watched frame is shown or hidden by the addon: " .. name, 2)
        end
        if __combat and self._kind ~= "FontString" and self._kind ~= "Texture"
            and (__restricted(self) or (hides[name] and __parentsProtected(self))) then
            __blocked[#__blocked + 1] = name
            error("ADDON_ACTION_BLOCKED: " .. name .. " on a protected frame in combat", 2)
        end
        return real(self, ...)
    end
end
"""

CHECKS_BODY = r"""
local function rgb(c) return string.format("%02x%02x%02x", math.floor(c[1] * 255 + 0.5), math.floor(c[2] * 255 + 0.5), math.floor(c[3] * 255 + 0.5)) end
local function K() return 1.28 * FS.Layout.Scale() end
-- The target of target label's width in screen px: the plate less a pad each side and the reticle with its gap (89 - 3 - 3 - 11 = 72 image px).
local function totLabelW()
    local C = FS.GunsightTags.C
    return (C.TOT.w - 2 * C.TOT_PAD - C.RETICLE.size - C.RETICLE.gap) * K()
end
local function target(name) __units.target.name = name; __fireEvent("PLAYER_TARGET_CHANGED") end
local function noFails(msg)
    if #__pcallFails > 0 then error((msg or "a pcall failed") .. ": " .. __pcallFails[1], 2) end
end
local function Tg() return FS.GunsightTags end
local function setTag(name, value) FS.Config.Set(Tg().SETTINGS[name].key, value) end
local function flush() FS.GunsightBoxes.Flush() end
-- Plate width in image px for n digits, from the level-tag mockup (digit advance 6.2 px at size 11), at the
-- font size the tag is drawn at: 2 * pad + digits, rounded up, never under the minimum.
local function digitsW(n)
    local fs = math.max(Tg().C.MIN_FONT, math.floor(FS.Gunsight.ui(Tg().C.TEXT_SIZE) + 0.5))
    return n * 6.2 * fs / 11 / K()   -- the mock's 6.2 px a digit at size 11, scaled with the font, in image px
end
local function wantW(n, icon)
    local L = Tg().C.LEVEL
    return math.max(L.minW, math.ceil(2 * L.pad + (icon or 0) + digitsW(n) - 1e-6))
end
local function levelW() return Tg().level._w / K() end

local function levelText() return Tg().level.label._text end
local function setUnit(level, class)
    __units.target.level, __units.target.class = level, class
    __fireUnit("UNIT_LEVEL", "target")
end
local function fireTot() __fireUnit("UNIT_TARGET", "target") end
local function regen() __combat = false; __fireEvent("PLAYER_REGEN_ENABLED") end
local function textureWith(frame, pred)
    for _, r in ipairs(frame._regions or {}) do if pred(r) then return r end end
end

-- ---- settings --------------------------------------------------------------------------

function T.the_tag_settings_default_on_and_pin_nothing()
    local W = world()
    local s = Tg().SETTINGS
    eq(s.level.key, "gunsight.tags.level"); eq(s.health.key, "gunsight.tags.health"); eq(s.tot.key, "gunsight.tags.tot")
    eq(s.classIcon.key, "gunsight.tags.classicon")
    local n = 0
    for name, def in pairs(s) do
        n = n + 1
        eq(def.default, true, name .. " defaults on")
        eq(FS.Config.Get(def.key), true, name .. " reads on")
        ok(not FS.Config.IsStored(def.key), name .. " pins nothing")
    end
    eq(n, 4, "exactly the four the config window builds its toggles from")
    W.clean(); noFails()
end

-- ---- geometry --------------------------------------------------------------------------

function T.constants_match_the_mockup()
    local W = world()
    local C = Tg().C
    eq(C.H, MT.H); eq(C.CHAMFER, MT.CHAMFER); near(C.FILL_A, MT.FILL_A, 1e-9)
    eq(C.TEXT_SIZE, MT.TEXT_SIZE)
    eq(C.LEVEL.dx, MT.LEVEL.x - MT.BOXR.x, "level tag x from the box")
    eq(C.LEVEL.pad, MT.LT.PAD); eq(C.LEVEL.gap, MT.LT.GAP); eq(C.LEVEL.minW, MT.LT.MINW); near(C.LEVEL.advance, MT.LT.ADV, 1e-9)
    eq(C.LEVEL.w, nil, "the level plate has no fixed width")
    eq(C.HEALTH.dx, MT.HEALTH.x - MT.BOXR.x); eq(C.HEALTH.w, MT.HEALTH.w)
    eq(C.TOT.dx, MT.TOT.x - MT.BOXR.x); eq(C.TOT.w, MT.TOT.w); eq(C.TOT.w, 89, "the plate is 89 px wide")
    eq(MT.BOXR.w - (C.TOT.dx + C.TOT.w), 4, "the plate still ends 4 px short of the (wider) box's right edge")
    eq(C.RETICLE.size, MT.RETICLE.size); eq(C.RETICLE.gap, MT.RETICLE.gap)
    eq(C.RETICLE.x, MT.RETICLE.x); eq(C.RETICLE.y, MT.RETICLE.y)
    eq(C.TOT.w - 2 * C.TOT_PAD - C.RETICLE.size - C.RETICLE.gap, 72, "the label is 72 px")
    eq(C.RISE, MT.BOXR.y - MT.TB_GROW - MT.LEVEL.y, "the level tag stands this far above the grown box top")
    eq(C.OVERLAP, MT.BOXR.y + MT.BOXR.h - MT.HEALTH.y, "the bottom tags reach this far above the box bottom")
    eq(MT.HEALTH.y, MT.TOT.y, "both bottom tags share a row")
    ok(MT.LEVEL.x + MT.LEVEL.w <= MT.BOXR.x + MT.BOXR.w - FS.GunsightTape.C.KICK_DX, "the level tag ends before KICK")
    eq(rgb(FS.GunsightBoxes.colors.gold), "ffd23f")
    W.clean(); noFails()
end

function T.the_tags_are_kick_style_plates_with_a_tone_framed_outline()
    local W = world()
    local C = Tg().C
    local pink = rgb(FS.GunsightBoxes.colors.pink)
    for _, frame in ipairs({ Tg().level, Tg().health, Tg().tot }) do
        local fill = textureWith(frame, function(r) return r._cutOutline == nil and r._texture ~= nil and r._vc[4] == C.FILL_A end)
        ok(fill, "a 0.95 fill")
        eq(rgb(fill._vc), "0d0620", "in the plate colour")
        local outline = textureWith(frame.tones.pink, function(r) return r._cutOutline == true end)
        ok(outline, "a pink outline in the pink tone frame"); eq(rgb(outline._vc), pink, "in pink")
        eq(frame.label._fontSize, math.max(6, math.floor(C.TEXT_SIZE * K() + 0.5)), "the KICK text size")
    end
    W.clean(); noFails()
end

-- ---- the reticle on the target of target plate -------------------------------------------

local RETICLE_PARTS = { "ring", "top", "bottom", "left", "right", "dot" }
-- The six textures of the reticle on one tone frame, by name, and whether the frame owns each (a region of it).
local function reticleOf(tone)
    local r = tone.reticle
    ok(r, "the tone frame holds a reticle")
    for _, name in ipairs(RETICLE_PARTS) do
        ok(r[name], "reticle part " .. name)
        ok(textureWith(tone, function(t) return t == r[name] end), name .. " is a texture of the tone frame itself")
    end
    return r
end
-- A part's colour as hex, whatever way it was coloured (a solid texture, or a white ring tinted).
local function partRgb(t)
    local c = t._colorTexture or t._vc
    return rgb(c)
end

function T.the_target_of_target_plate_wears_reticle_a_in_the_outline_tone_of_each_tone_frame()
    local W = world()
    local C = Tg().C
    local colors = FS.GunsightBoxes.colors
    local tot = Tg().tot
    for key, want in pairs({ pink = colors.pink, steel = colors.steel, red = colors.red }) do
        local r = reticleOf(tot.tones[key])
        for _, name in ipairs(RETICLE_PARTS) do eq(partRgb(r[name]), rgb(want), key .. " " .. name .. " is the tone colour") end
        eq(r.ring._texture, FS.Theme.RETICLE_RING_TEXTURE, "the ring is the ring texture")
        ok(__fileExists(r.ring._texture), "and the ring file exists")
        eq(r.dot._texture, nil, "the dot is a solid colour")
    end
    -- Not on the level or health plates.
    for _, f in ipairs({ Tg().level, Tg().health }) do
        for key, tone in pairs(f.tones) do eq(tone.reticle, nil, key .. ": no reticle on a plain tag") end
    end
    W.clean(); noFails()
end

function T.reticle_a_sits_in_the_left_pad_at_the_mockup_geometry_at_two_heights()
    local W = world()
    local R = MT.RETICLE
    for _, h in ipairs({ 1440, 1080 }) do
        UIParent._h = h; UIParent._w = h * 16 / 9
        __fireEvent("UI_SCALE_CHANGED")
        local k = K()
        local rects = { ring = R.ring, top = R.ticks.top, bottom = R.ticks.bottom, left = R.ticks.left, right = R.ticks.right, dot = R.dot }
        for key, tone in pairs(Tg().tot.tones) do
            local r = reticleOf(tone)
            for name, rect in pairs(rects) do
                local part = r[name]
                local pt = part._points.TOPLEFT
                eq(pt.rel, tone, key .. " " .. name .. " hangs from its tone frame"); eq(pt.relPoint, "TOPLEFT")
                near(pt.x, (R.x + rect[1]) * k, 1e-6, key .. " " .. name .. " x at " .. h)
                near(pt.y, -(R.y + rect[2]) * k, 1e-6, key .. " " .. name .. " y at " .. h)
                near(part._w, rect[3] * k, 1e-6, key .. " " .. name .. " w"); near(part._h, rect[4] * k, 1e-6, key .. " " .. name .. " h")
                eq(part._layer, "ARTWORK", name .. " draws over the outline and under the label")
            end
        end
    end
    W.clean(); noFails()
end

function T.the_level_and_health_tags_draw_above_every_piece_of_the_box_so_the_border_cannot_cross_their_text()
    -- The tags straddle the box edge on purpose (the mockup draws them after the box, so their .95 plate masks
    -- the edge line). On the client frames of equal level have no promised order, so the tags carry their own
    -- level, above the box's tone frames (the edge strokes, level +1) and the bars' deepest StatusBar (+3).
    local W = world()
    local C = Tg().C
    local box = W.tgt.box
    ok(C.FRAME_LEVEL > 3, "the offset clears the bars' nesting (bars +1, rail host +2, StatusBar +3)")
    for _, frame in ipairs({ Tg().level, Tg().health }) do
        eq(frame:GetParent(), box.frame, "still a child of the box")
        eq(frame:GetFrameLevel(), box.frame:GetFrameLevel() + C.FRAME_LEVEL)
        for key, tone in pairs(box.tones) do
            ok(frame:GetFrameLevel() > tone:GetFrameLevel() + 3, "above the " .. key .. " edge stroke frame")
        end
        ok(frame:GetFrameLevel() > box.bars.frame:GetFrameLevel() + 2, "above the bars (rail host +1, StatusBar +2 inside their frame)")
        local fill = textureWith(frame, function(r) return r._cutOutline == nil and r._texture ~= nil and r._vc[4] == C.FILL_A end)
        ok(fill and fill._layer == "BACKGROUND", "the plate is in the tag's own frame, under its text")
        eq(frame.label._layer, "OVERLAY", "and the text is over the plate")
    end
    W.clean(); noFails()
end

function T.the_tag_level_survives_a_rescale_and_the_target_of_target_button_is_left_alone()
    local W = world()
    local C = Tg().C
    local box = W.tgt.box
    UIParent._h = 1080; UIParent._w = 1080 * 16 / 9
    __fireEvent("UI_SCALE_CHANGED")
    eq(Tg().level:GetFrameLevel(), box.frame:GetFrameLevel() + C.FRAME_LEVEL, "a rescale keeps it")
    ok(Tg().holder:GetFrameLevel() > box.bars.frame:GetFrameLevel() + 2, "the target of target holder already clears the bars (rail host +1, StatusBar +2)")
    W.clean(); noFails()
end

function T.the_tags_sit_at_the_mockup_seats_at_two_heights()
    local W = world()
    __charW = 6.2
    local C = Tg().C
    local box = W.tgt.box
    local boxR = W.Gun.anchors.boxR
    for _, h in ipairs({ 1440, 1080 }) do
        UIParent._h = h; UIParent._w = h * 16 / 9
        __fireEvent("UI_SCALE_CHANGED")
        local k = K()
        local lp = Tg().level._points.TOPLEFT
        eq(lp.rel, box.frame, "the level tag rides the box top"); eq(lp.relPoint, "TOPLEFT")
        near(lp.x, (MT.LEVEL.x - MT.BOXR.x) * k, 1e-6, "x")
        near(lp.y, C.RISE * k, 1e-6, "y: above the box top")
        near(Tg().level._w, wantW(#levelText(), 11 + C.LEVEL.gap) * k, 1e-6, "the plate fits the crown and the text at every height"); near(Tg().level._h, MT.H * k, 1e-6)
        local hp = Tg().health._points.TOPLEFT
        eq(hp.rel, box.frame); eq(hp.relPoint, "BOTTOMLEFT")
        near(hp.x, (MT.HEALTH.x - MT.BOXR.x) * k, 1e-6); near(hp.y, C.OVERLAP * k, 1e-6, "its top is above the box bottom")
        near(Tg().health._w, MT.HEALTH.w * k, 1e-6); near(Tg().health._h, MT.H * k, 1e-6)
        local sp = Tg().seat._points.TOPLEFT
        eq(sp.rel, boxR, "the target of target seat hangs from the box anchor"); eq(sp.relPoint, "BOTTOMLEFT")
        near(sp.x, (MT.TOT.x - MT.BOXR.x) * k, 1e-6); near(sp.y, C.OVERLAP * k, 1e-6)
        near(Tg().seat._w, MT.TOT.w * k, 1e-6); near(Tg().seat._h, MT.H * k, 1e-6)
        -- The label is centred in what is right of the reticle: 3 pad + 11 reticle and gap in, 72 px wide, so its centre is at 50.
        local lab = Tg().tot.label
        near(lab._w, 72 * k, 1e-6, "the label is 72 px wide")
        local lp2 = lab._points.CENTER
        eq(lp2.rel, Tg().tot); eq(lp2.relPoint, "LEFT")
        near(lp2.x, (C.TOT_PAD + C.RETICLE.size + C.RETICLE.gap + 72 / 2) * k, 1e-6, "centred right of the reticle"); near(lp2.y, 0, 1e-6)
        eq(Tg().level:GetParent(), box.frame, "children of the box: they go with the target and the piece")
        eq(Tg().health:GetParent(), box.frame)
    end
    W.clean(); noFails()
end

function T.the_level_and_health_tags_ride_the_grown_box_top_with_kick()
    local W = world()
    local C = Tg().C
    target("Kurak")
    local box = W.tgt.box
    local function top(frame) return box.frame._points.TOPLEFT.y + frame._points.TOPLEFT.y end
    local k = K()
    near(top(Tg().level), (FS.GunsightBoxes.C.TGT_GROW + C.RISE) * k, 1e-6, "numbers off: 8 above the option B box top")
    near(W.tgt.kick._points.TOPLEFT.y, top(Tg().level), 1e-6, "KICK and the level tag share a top")
    FS.Config.Set(FS.GunsightBoxes.SETTINGS.numbers.key, true); flush()
    ok(box.grow > FS.GunsightBoxes.C.TGT_GROW, "the numbers grew the box")
    near(top(Tg().level), (box.grow + C.RISE) * k, 1e-6, "the level tag rose with the top")
    near(W.tgt.kick._points.TOPLEFT.y, top(Tg().level), 1e-6, "and still shares it with KICK")
    local bottom = Tg().health._points.TOPLEFT
    near(bottom.y, C.OVERLAP * k, 1e-6, "the bottom edge tags do not move")
    near(Tg().seat._points.TOPLEFT.y, C.OVERLAP * k, 1e-6)
    W.clean(); noFails()
end

-- ---- toggles ---------------------------------------------------------------------------

function T.the_toggles_apply_live_and_the_tags_follow_the_target()
    local W = world()
    target("Kurak")
    for _, name in ipairs({ "level", "health" }) do
        local frame = Tg()[name]
        eq(frame:IsVisible(), true, name .. " shows by default")
        setTag(name, false)
        eq(frame:IsShown(), false, name .. " hides with its toggle")
        setTag(name, true)
        eq(frame:IsShown(), true, name .. " is back")
    end
    __units.target.exists = false; __fireEvent("PLAYER_TARGET_CHANGED")
    eq(Tg().level:IsVisible(), false, "no target: the box hides and takes the level tag along")
    eq(Tg().health:IsVisible(), false)
    eq(Tg().tot:GetAlpha(), 0, "the button is invisible by alpha: it is shown and clickable so a target of target can appear in combat")
    __units.target.exists = true
    W.clean(); noFails()
end

function T.a_profile_switch_applies_the_toggles_live()
    local W = world({ beforeLoad = function() UnitGUID = function() return "Player-1-AAAA" end end })
    target("Kurak")
    FS.Config.NewProfile("Raid")
    ok(FS.Config.SetActiveProfile("Raid"), "the character is known")
    setTag("level", false); setTag("health", false); setTag("tot", false)
    eq(Tg().level:IsShown(), false); eq(Tg().health:IsShown(), false); eq(Tg().tot:IsShown(), false)
    FS.Config.SetActiveProfile("Default")
    eq(Tg().level:IsShown(), true, "Default still has them on"); eq(Tg().health:IsShown(), true); eq(Tg().tot:IsShown(), true)
    FS.Config.SetActiveProfile("Raid")
    eq(Tg().level:IsShown(), false); eq(Tg().health:IsShown(), false); eq(Tg().tot:IsShown(), false)
    W.clean(); noFails()
end

-- ---- level and class -------------------------------------------------------------------

function T.the_level_tag_shows_the_digits_alone_and_the_plate_fits_them()
    local W = world()
    __charW = 6.2
    target("Kurak")
    for _, row in ipairs({ { 9, "9", 17 }, { 30, "30", 23 }, { 62, "62", 23 } }) do
        setUnit(row[1], "normal")
        eq(levelText(), row[2], "level " .. row[1] .. " reads its digits")
        near(levelW(), row[3], 1e-6, "level " .. row[1] .. " plate width in image px")
        near(levelW(), wantW(#row[2]), 1e-6, "and it is the mockup formula")
    end
    for _, class in ipairs({ "normal", "elite", "rare", "rareelite", "trivial", "minus" }) do
        setUnit(62, class)
        eq(levelText(), "62", class .. ": no word and no L")
        ok(Tg().level.label._fmt == nil or Tg().level.label._fmt == "%d", class .. ": the format is the bare number")
    end
    eq(Tg().level.label._monoColor ~= nil and rgb(Tg().level.label._monoColor), rgb(FS.GunsightBoxes.colors.white), "the level is white")
    W.clean(); noFails()
end

function T.a_level_below_one_reads_two_question_marks()
    local W = world()
    __charW = 6.2
    target("Kurak")
    for _, level in ipairs({ -1, 0 }) do
        setUnit(level, "normal")
        eq(levelText(), "??", "level " .. level)
        near(levelW(), wantW(2), 1e-6, "two characters wide")
    end
    setUnit(nil, nil)
    eq(levelText(), "", "no level, no text")
    W.clean(); noFails()
end

function T.the_level_plate_never_shrinks_under_the_minimum()
    local W = world()
    __charW = 0.5
    target("Kurak")
    setUnit(9, "normal")
    near(levelW(), Tg().C.LEVEL.minW, 1e-6, "a hair of text still gets the 15 px plate")
    near(Tg().level._h / K(), Tg().C.H, 1e-6)
    W.clean(); noFails()
end

function T.the_level_plate_grows_to_the_right_from_the_same_seat()
    local W = world()
    __charW = 6.2
    target("Kurak")
    setUnit(9, "normal")
    local p = Tg().level._points.TOPLEFT
    local x, y, rel, w = p.x, p.y, p.rel, Tg().level._w
    setUnit(30, "normal")
    local q = Tg().level._points.TOPLEFT
    ok(Tg().level._w > w + 1e-6, "the plate got wider")
    eq(q.rel, rel); near(q.x, x, 1e-9, "the left edge stays"); near(q.y, y, 1e-9, "and the top")
    local count = 0
    for _ in pairs(Tg().level._points) do count = count + 1 end
    eq(count, 1, "one point only: the width is a size, not a second anchor")
    W.clean(); noFails()
end

function T.a_secret_level_reserves_two_digits_without_measuring()
    local W = world()
    __charW = 6.2
    local measured = 0
    for _, name in ipairs({ "GetStringWidth", "GetUnboundedStringWidth" }) do
        local real = getmetatable(UIParent)[name]
        getmetatable(UIParent)[name] = function(self, ...)
            if self == Tg().level.label then measured = measured + 1 end
            return real(self, ...)
        end
    end
    target("Kurak")
    measured = 0
    setUnit(__SECRET, "normal")
    local label = Tg().level.label
    eq(label._secretText, true, "the secret level reached SetFormattedText")
    ok(rawequal(label._args[1], __SECRET), "untouched")
    eq(label._fmt, "%d", "the level is the only thing in the format: no L, no word")
    eq(measured, 0, "a secret string is never measured")
    near(levelW(), math.ceil(2 * Tg().C.LEVEL.pad + 2 * Tg().C.LEVEL.advance * Tg().C.TEXT_SIZE - 1e-6), 1e-6, "two digits reserved")
    near(levelW(), 23, 1e-6)
    setUnit(__SECRET, __SECRET_NAME)
    eq(measured, 0); near(levelW(), 23, 1e-6, "a secret classification changes nothing")
    setUnit(9, "normal")
    near(levelW(), 17, 1e-6, "a plain level afterwards measures again")
    setUnit(__SECRET, "normal")
    near(levelW(), 23, 1e-6, "and a secret one widens it back")
    W.clean(); noFails("a secret was compared, formatted or measured inside a pcall")
end

function T.the_level_width_follows_the_target_and_level_events()
    local W = world()
    __charW = 6.2
    __units.target.level, __units.target.class = 9, "normal"
    target("Kurak")
    eq(levelText(), "9", "read on a target change"); near(levelW(), 17, 1e-6)
    __units.target.level = 30
    __fireEvent("PLAYER_TARGET_CHANGED")
    eq(levelText(), "30"); near(levelW(), 23, 1e-6, "a new target widens the plate")
    __units.target.level = 8
    __fireUnit("UNIT_LEVEL", "target")
    eq(levelText(), "8"); near(levelW(), 17, 1e-6, "and a level event narrows it")
    __units.target.level = 70
    __fireUnit("UNIT_LEVEL", "player")
    eq(levelText(), "8", "another unit's level is ignored"); near(levelW(), 17, 1e-6)
    __units.target.level, __units.target.class = 8, "elite"
    __fireUnit("UNIT_CLASSIFICATION_CHANGED", "target")
    eq(levelText(), "8", "a classification change leaves the digits alone")
    W.clean(); noFails()
end

function T.the_level_icon_slot_is_empty_and_costs_no_width()
    local W = world()
    __charW = 6.2
    target("Kurak")
    setUnit(62, "normal")
    local icon = Tg().level.icon
    ok(icon ~= nil, "the slot exists")
    eq(icon:IsShown(), false, "hidden with no icon")
    near(icon._w or 0, 0, 1e-9, "zero wide")
    near(levelW(), wantW(2), 1e-6, "a normal mob costs no width")
    -- the seam: its width and one gap join the content
    Tg().SetLevelIcon(8)
    near(levelW(), wantW(2, 8 + Tg().C.LEVEL.gap), 1e-6, "an 8 px icon adds itself and a 3 px gap")
    Tg().SetLevelIcon(0)
    near(levelW(), wantW(2), 1e-6, "and removing it gives the width back")
    W.clean(); noFails()
end

function T.the_label_and_icon_sit_in_the_plate_content_pad_icon_gap_digits_pad()
    local W = world()
    __charW = 6.2
    target("Kurak")
    setUnit(62, "elite")
    local L, k = Tg().C.LEVEL, K()
    local tw = digitsW(2)
    Tg().SetLevelIcon(8, 6)
    local icon, label = Tg().level.icon, Tg().level.label
    local lead = 8 + L.gap
    local w = levelW()
    local ip, lp = icon._points.LEFT, label._points.CENTER
    eq(ip.rel, Tg().level); eq(ip.relPoint, "LEFT")
    near(ip.x, (w - (lead + tw)) / 2 * k, 1e-6, "the icon starts where the centred content starts")
    ok(ip.x > 1e-6, "inside the plate, not on its edge")
    near(icon._w, 8 * k, 1e-6, "icon width"); near(icon._h, 6 * k, 1e-6, "icon height")
    eq(icon:IsShown(), true)
    eq(lp.rel, Tg().level); eq(lp.relPoint, "CENTER")
    near(lp.x, lead / 2 * k, 1e-6, "the digits are pushed right by half the icon and gap")
    Tg().SetLevelIcon(0)
    lp = label._points.CENTER
    near(lp.x, 0, 1e-9, "no icon: the digits are centred")
    eq(icon:IsShown(), false)
    near(icon._w, 0, 1e-9)
    W.clean(); noFails()
end

-- The production table: the harness reads it, so a size or token change there is not copied here by hand.
local function ICONS() return Tg().C.ICONS end
local function vc(r) local v = r._vc; return v and { v[1], v[2], v[3], v[4] } end

function T.each_classification_draws_its_texture_at_its_size_in_its_tint()
    local W = world()
    __charW = 6.2
    local k = K()
    for class, spec in pairs(ICONS()) do
        target("Kurak")
        setUnit(30, class)
        local icon = Tg().level.icon
        eq(icon:IsShown(), true, class .. ": shown")
        eq(icon._texture, FS.Theme[spec.tex], class .. ": texture")
        near(icon._w, spec.size * k, 1e-6, class .. ": width"); near(icon._h, spec.size * k, 1e-6, class .. ": height")
        local want = spec.tint and FS.Theme[spec.tint] or { 1, 1, 1, 1 }
        local got = vc(icon)
        ok(got ~= nil, class .. ": tinted")
        for n = 1, 4 do near(got[n], want[n], 1e-6, class .. ": tint channel " .. n) end
    end
    eq(FS.Theme.LEVEL_CROWN_TEXTURE:match("[^\\]+$"), "level_crown.tga")
    eq(FS.Theme.LEVEL_STAR_TEXTURE:match("[^\\]+$"), "level_star.tga")
    eq(FS.Theme.LEVEL_CROWN_STAR_TEXTURE:match("[^\\]+$"), "level_crown_star.tga")
    eq(FS.Theme.LEVEL_SKULL_TEXTURE:match("[^\\]+$"), "level_skull.tga")
    W.clean(); noFails()
end

function T.every_icon_texture_resolves_to_a_file_in_the_media_folder()
    local W = world()
    local n = 0
    for class, spec in pairs(ICONS()) do
        n = n + 1
        local path = FS.Theme[spec.tex]
        ok(type(path) == "string", class .. ": " .. spec.tex .. " is a Theme token")
        ok(__fileExists(path), class .. ": " .. tostring(path) .. " is a file under forever-stuwave/Media/Textures/")
        if spec.tint then ok(type(FS.Theme[spec.tint]) == "table", class .. ": " .. spec.tint .. " is a Theme colour") end
    end
    ok(n >= 4, "the table was walked")
    W.clean(); noFails()
end

function T.a_classification_whose_texture_token_is_missing_falls_back_to_the_digits()
    local W = world()
    __charW = 6.2
    target("Kurak")
    FS.Theme.LEVEL_SKULL_TEXTURE = nil
    setUnit(-1, "worldboss")
    eq(Tg().level.icon:IsShown(), false, "no texture: no icon")
    eq(levelText(), "??", "the digits show instead of a blank plate")
    near(levelW(), wantW(2), 1e-6, "and the plate fits them")
    W.clean(); noFails()
end

function T.the_plate_grows_by_the_icon_width_and_a_three_px_gap()
    local W = world()
    __charW = 6.2
    local gap = Tg().C.LEVEL.gap
    eq(gap, 3)
    for _, class in ipairs({ "elite", "rare", "rareelite" }) do
        target("Kurak")
        setUnit(62, class)
        near(levelW(), wantW(2, ICONS()[class].size + gap), 1e-6, class .. ": icon + 3 + digits")
        eq(levelText(), "62", class .. ": the digits stay")
        local lp = Tg().level.label._points.CENTER
        near(lp.x, (ICONS()[class].size + gap) / 2 * K(), 1e-6, class .. ": the digits are shifted right")
    end
    W.clean(); noFails()
end

function T.normal_trivial_and_minus_draw_no_icon_and_clear_one()
    local W = world()
    __charW = 6.2
    target("Kurak")
    setUnit(62, "elite")
    eq(Tg().level.icon:IsShown(), true)
    for _, class in ipairs({ "normal", "trivial", "minus" }) do
        setUnit(62, "elite")
        setUnit(62, class)
        eq(Tg().level.icon:IsShown(), false, class .. ": no icon on the same target")
        near(levelW(), wantW(2), 1e-6, class .. ": no width for one")
        near(Tg().level.label._points.CENTER.x, 0, 1e-9, class .. ": digits centred")
    end
    setUnit(62, "elite")
    __units.target.class = "somethingnew"
    __fireUnit("UNIT_CLASSIFICATION_CHANGED", "target")
    eq(Tg().level.icon:IsShown(), false, "an unknown word draws nothing")
    __units.target.class = nil
    __fireUnit("UNIT_CLASSIFICATION_CHANGED", "target")
    eq(Tg().level.icon:IsShown(), false, "and so does no value")
    W.clean(); noFails()
end

function T.a_world_boss_is_a_skull_with_no_digits_like_the_mockup()
    local W = world()
    __charW = 6.2
    local L = Tg().C.LEVEL
    target("Kurak")
    setUnit(-1, "worldboss")
    eq(levelText(), "", "the mockup draws the skull alone: no digits, not even ??")
    eq(Tg().level.icon:IsShown(), true)
    near(levelW(), math.max(L.minW, 2 * L.pad + 11), 1e-6, "pad, skull, pad: no gap without digits")
    setUnit(__SECRET, "worldboss")
    eq(levelText(), "", "a secret level is not written beside a skull")
    setUnit(63, "worldboss")
    eq(levelText(), "", "nor a plain one")
    W.clean(); noFails()
end

function T.an_unknown_level_keeps_its_question_marks_next_to_a_classification_icon()
    local W = world()
    __charW = 6.2
    target("Kurak")
    setUnit(-1, "elite")
    eq(levelText(), "??")
    eq(Tg().level.icon._texture, FS.Theme.LEVEL_CROWN_TEXTURE)
    near(levelW(), wantW(2, 11 + Tg().C.LEVEL.gap), 1e-6, "crown, gap, two characters")
    setUnit(-1, "normal")
    eq(levelText(), "??"); eq(Tg().level.icon:IsShown(), false, "a plain mob of unknown level: ?? and no icon")
    W.clean(); noFails()
end

function T.a_secret_classification_keeps_the_icon_on_the_same_target_and_shows_none_on_a_new_one()
    local W = world()
    __charW = 6.2
    target("Kurak")
    setUnit(30, "rare")
    local before = levelW()
    setUnit(30, __SECRET_NAME)
    eq(Tg().level.icon:IsShown(), true, "same target: the icon stays")
    eq(Tg().level.icon._texture, FS.Theme.LEVEL_STAR_TEXTURE)
    near(levelW(), before, 1e-6)
    __fireUnit("UNIT_CLASSIFICATION_CHANGED", "target")
    eq(Tg().level.icon:IsShown(), true, "a classification event with a secret value keeps it too")
    -- a skull stays a skull (digits stay hidden) while the classification is unreadable
    setUnit(-1, "worldboss")
    setUnit(-1, __SECRET_NAME)
    eq(Tg().level.icon._texture, FS.Theme.LEVEL_SKULL_TEXTURE); eq(levelText(), "")
    -- a new target starts empty and a secret classification leaves it empty
    target("Other")
    eq(Tg().level.icon:IsShown(), false, "a new target: no icon")
    near(levelW(), wantW(#levelText()), 1e-6)
    __fireEvent("PLAYER_ENTERING_WORLD")
    eq(Tg().level.icon:IsShown(), false, "a world load too")
    -- and a plain one on the new target fills it
    setUnit(30, "elite")
    eq(Tg().level.icon:IsShown(), true)
    W.clean(); noFails("a secret classification was compared or indexed inside a pcall")
end

function T.a_classification_event_repaints_the_icon()
    local W = world()
    __charW = 6.2
    target("Kurak")
    setUnit(30, "normal")
    eq(Tg().level.icon:IsShown(), false)
    __units.target.class = "elite"
    __fireUnit("UNIT_CLASSIFICATION_CHANGED", "target")
    eq(Tg().level.icon:IsShown(), true, "gained")
    eq(Tg().level.icon._texture, FS.Theme.LEVEL_CROWN_TEXTURE)
    near(levelW(), wantW(2, 11 + Tg().C.LEVEL.gap), 1e-6)
    __units.target.class = "rareelite"
    __fireUnit("UNIT_CLASSIFICATION_CHANGED", "target")
    eq(Tg().level.icon._texture, FS.Theme.LEVEL_CROWN_STAR_TEXTURE, "changed")
    __fireUnit("UNIT_CLASSIFICATION_CHANGED", "player")
    __units.target.class = "normal"
    __fireUnit("UNIT_CLASSIFICATION_CHANGED", "player")
    eq(Tg().level.icon:IsShown(), true, "another unit's event is ignored")
    __fireUnit("UNIT_CLASSIFICATION_CHANGED", "target")
    eq(Tg().level.icon:IsShown(), false, "lost")
    -- a target change reads the classification at once
    __units.target.class = "worldboss"
    target("Boss")
    eq(Tg().level.icon._texture, FS.Theme.LEVEL_SKULL_TEXTURE)
    -- no target: nothing
    __units.target.exists = false
    __fireEvent("PLAYER_TARGET_CHANGED")
    eq(Tg().level.icon:IsShown(), false)
    W.clean(); noFails()
end

function T.a_level_event_for_another_unit_leaves_the_icon_and_digits_alone()
    local W = world()
    __charW = 6.2
    target("Kurak")
    setUnit(30, "elite")
    __units.target.level, __units.target.class = 8, "normal"
    __fireUnit("UNIT_LEVEL", "player")
    eq(levelText(), "30", "the digits stay"); eq(Tg().level.icon:IsShown(), true, "the icon stays")
    eq(Tg().level.icon._texture, FS.Theme.LEVEL_CROWN_TEXTURE)
    W.clean(); noFails()
end

function T.the_icon_repaints_in_combat_because_the_level_tag_is_a_plain_frame()
    local W = world()
    __charW = 6.2
    target("Kurak")
    setUnit(30, "normal")
    __combat = true
    setUnit(30, "elite")
    eq(Tg().level.icon:IsShown(), true)
    eq(#__blocked, 0)
    __combat = false
    W.clean(); noFails()
end

function T.the_level_plate_is_re_measured_a_frame_after_a_rescale_when_the_font_lands_late()
    local W = world()
    __charW = 6.2
    target("Kurak")
    setUnit(30, "normal")
    __fontLag = true
    UIParent._h = 1080; UIParent._w = 1080 * 16 / 9
    __fireEvent("UI_SCALE_CHANGED")
    __flushTimers()
    near(levelW(), wantW(2), 1e-6, "measured at the new font, not the stale one")
    eq(Tg().level._h > 0, true)
    W.clean(); noFails()
end

function T.the_level_plate_resizes_in_combat_because_it_is_a_plain_frame()
    local W = world()
    __charW = 6.2
    target("Kurak")
    setUnit(9, "normal")
    eq(Tg().level:IsProtected(), false)
    eq(__restricted(Tg().level), false, "nothing protected hangs from it")
    __combat = true
    setUnit(30, "normal")
    near(levelW(), 23, 1e-6, "the width follows the target in combat")
    eq(#__blocked, 0)
    __combat = false
    W.clean(); noFails()
end

-- ---- health percent --------------------------------------------------------------------

function T.the_health_tag_writes_the_engine_percent_in_green_and_follows_unit_health()
    local W = world()
    target("Kurak")
    local label = Tg().health.label
    eq(label._text, "62%", "read on the target change")
    eq(rgb(label._monoColor), rgb(FS.GunsightBoxes.colors.green), "green")
    __units.target.pct = 0.41
    __fireUnit("UNIT_HEALTH", "target")
    eq(label._text, "41%", "UNIT_HEALTH moves it")
    __curveSecret = true
    __fireUnit("UNIT_HEALTH", "target")
    eq(label._secretText, true, "a secret percent goes straight to SetFormattedText")
    __curveSecret = false
    W.clean(); noFails()
end

function T.the_health_tag_reuses_the_boxes_percent_and_writes_nothing_with_the_toggle_off()
    local W = world()
    target("Kurak")
    local label = Tg().health.label
    local before = __curveCalls
    __fireUnit("UNIT_HEALTH", "target")
    local withTag = __curveCalls - before
    setTag("health", false)
    eq(W.tgt.box.healthTag, nil, "the box is told to stop")
    eq(label._text, "", "the text is cleared")
    before = __curveCalls
    __units.target.pct = 0.5
    __fireUnit("UNIT_HEALTH", "target")
    eq(__curveCalls - before, withTag - 1, "one engine percent call less per health event: the tag's")
    eq(label._text, "", "nothing written while off")
    setTag("health", true)
    eq(label._text, "50%", "turning it on reads the target at once")
    W.clean(); noFails()
end

-- ---- target of target ------------------------------------------------------------------

function T.the_target_of_target_is_a_secure_unit_button_with_attributes_set_from_plain_lua()
    local W = world()
    local b = Tg().tot
    ok(b, "the button was built")
    eq(b._template, "SecureUnitButtonTemplate"); eq(b._kind, "Button"); eq(b:IsProtected(), true)
    eq(b:GetAttribute("type1"), "target"); eq(b:GetAttribute("unit"), "targettarget")
    ok(b._clicks and #b._clicks >= 1, "registered for clicks")
    eq(b.label._text, "Kerra", "JUST the name: no ToT prefix")
    eq(rgb(b.label._monoColor), rgb(FS.GunsightBoxes.colors.white), "white")
    eq(b:GetParent(), Tg().holder, "parented to the always-shown holder")
    local snippet = false
    for _, o in ipairs(__all) do if o._attrs and o._attrs._onattributechanged then snippet = true end end
    eq(snippet, false, "no secure snippet: they do not run on this client")
    W.clean(); noFails()
end

function T.the_button_hangs_from_a_leaf_seat_and_never_from_the_box_frame()
    local W = world()
    local box, b, seat = W.tgt.box, Tg().tot, Tg().seat
    ok(seat and seat ~= box.frame, "a seat of its own")
    local n = 0
    for _, pt in pairs(b._points) do n = n + 1; eq(pt.rel, seat, "every button point is on the seat") end
    ok(n >= 1, "the button is anchored")
    for _, pt in pairs(seat._points) do eq(pt.rel, W.Gun.anchors.boxR, "the seat is on the box anchor") end
    for _, o in ipairs(__all) do
        for _, pt in pairs(o._points or {}) do
            if pt.rel == seat then eq(o, b, "nothing but the button hangs from the seat: a leaf") end
        end
    end
    for _, f in ipairs(__family(b)) do ok(f ~= box.frame, "the box frame is not in the button's anchor family") end
    for _, p in ipairs(__secure) do
        for _, pt in pairs(p._points) do ok(pt.rel ~= box.frame, "no protected frame is anchored to the box frame") end
    end
    eq(__restricted(box.frame), false, "so the box frame stays movable in combat")
    W.clean(); noFails()
end

function T.the_buttons_parent_chain_holds_only_frames_that_are_never_shown_or_hidden_in_combat()
    local W = world()
    target("Kurak")
    local b, box = Tg().tot, W.tgt.box
    local a = b._parent
    local n = 0
    while a do
        n = n + 1
        ok(a ~= box.frame and a ~= W.tgt.piece and a ~= W.tgt.gate, "no box, piece or gate frame above the button")
        a = a._parent
    end
    ok(n >= 2, "the chain was walked")
    eq(Tg().seat._parent, Tg().holder, "the seat is a leaf under the same holder")
    eq(Tg().holder:IsShown(), true, "the holder stays shown")
    __combat = true
    __units.target.exists = false; __fireEvent("PLAYER_TARGET_CHANGED")
    eq(box.frame:IsShown(), false, "the box hid in combat")
    eq(#__blocked, 0, "nothing was blocked")
    eq(b:GetAlpha(), 0, "the button is invisible by alpha alone")
    __units.target.exists = true; __fireEvent("PLAYER_TARGET_CHANGED")
    eq(box.frame:IsShown(), true); eq(b:GetAlpha(), 1, "and back")
    W.Gun.SetPiece("tgt", false, true)
    eq(#__blocked, 0, "a piece fade in combat blocks nothing")
    eq(b:GetAlpha(), 0, "the tgt piece off: invisible")
    W.Gun.SetPiece("tgt", true, true)
    eq(b:GetAlpha(), 1)
    eq(#__blocked, 0); W.clean(); noFails()
end

function T.out_of_combat_the_button_follows_the_target_of_target_and_the_toggle()
    local W = world()
    target("Kurak")
    local b = Tg().tot
    eq(b:IsShown(), true); eq(b:GetAlpha(), 1); eq(b:IsMouseEnabled(), true, "a target of target: clickable")
    __units.targettarget = { exists = false }
    fireTot()
    eq(b.label._text, "", "no target of target: no text"); eq(b:GetAlpha(), 0, "invisible")
    eq(b:IsShown(), true, "still shown"); eq(b:IsMouseEnabled(), true, "and clickable, so one that appears in combat works (a click on nothing is UNVERIFIED)")
    __units.targettarget = { exists = true, name = "Zed" }
    fireTot()
    eq(b.label._text, "Zed"); eq(b:GetAlpha(), 1); eq(b:IsMouseEnabled(), true)
    setTag("tot", false)
    eq(b:IsShown(), false, "toggled off: hidden"); eq(b:IsMouseEnabled(), false); eq(b.label._text, "")
    setTag("tot", true)
    eq(b:IsShown(), true); eq(b.label._text, "Zed", "and back")
    W.clean(); noFails()
end

function T.a_target_of_target_that_appears_after_combat_starts_is_visible_and_clickable()
    local W = world()
    __units.target.exists = false
    __units.targettarget = { exists = false }
    __fireEvent("PLAYER_TARGET_CHANGED")
    local b = Tg().tot
    eq(b:IsShown(), true, "no target at pull: the button is still shown"); eq(b:GetAlpha(), 0)
    eq(b:IsMouseEnabled(), true, "and has its mouse on")
    __combat = true
    __units.target.exists = true; __units.target.name = "Kurak"
    __units.targettarget = { exists = true, name = "Zed" }
    __fireEvent("PLAYER_TARGET_CHANGED")
    eq(b.label._text, "Zed"); eq(b:GetAlpha(), 1, "visible")
    eq(b:IsShown(), true); eq(b:IsMouseEnabled(), true, "clickable: nothing had to be enabled in combat")
    eq(b:GetAttribute("type1"), "target"); eq(b:GetAttribute("unit"), "targettarget")
    eq(#__blocked, 0, "nothing was blocked")
    W.clean(); noFails()
end

-- Forever characters have a surname: UnitName gives the first name only, GetUnitName(unit, true) gives "First Surname".
-- The REAL resolver (FS.GetFullUnitName in UnitFrames.lua, loaded before CombatHud) is installed from its source here.
local function withFullNames(extra)
    return function()
        UnitName = function(u) return __units[u].name end
        GetUnitName = function(u, withRealm)
            assert(withRealm == true, "the surname only comes through with the realm flag")
            return __units[u].full
        end
        local sys = function(v) return FS.IsSecret and FS.IsSecret(v) end
        local chunk = assert(load("local FS, IsSecret = ...\nlocal HAS_GET_UNIT_NAME = type(GetUnitName) == 'function'\n" ..
            __fullNameSrc, "@GetFullUnitName"))
        chunk(FS, sys)
        if extra then extra() end
    end
end

function T.the_target_of_target_shows_the_first_name_and_surname()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    __units.targettarget = { exists = true, name = "Father", full = "Father Stu" }
    fireTot()
    eq(Tg().tot.label._text, "Father Stu", "GetUnitName(unit, true) carries the surname UnitName drops")
    __units.targettarget = { exists = true, name = "Father", full = "Father Stu-" }
    fireTot()
    eq(Tg().tot.label._text, "Father Stu", "a stray trailing separator is stripped")
    __units.targettarget = { exists = true, name = "Father", full = nil }
    fireTot()
    eq(Tg().tot.label._text, "Father", "no full name: falls back to UnitName")
    __units.targettarget = { exists = true, name = __SECRET_NAME, full = __SECRET_NAME }
    fireTot()
    ok(rawequal(Tg().tot.label._text, __SECRET_NAME), "a secret full name goes straight to SetText")
    W.clean(); noFails("a secret was compared inside a pcall")
end

-- The label is 72 image px wide (geometry locked): a longer full name shrinks to the floor, then the first names
-- shorten to initials, and only what still does not fit is left to the FontString's ellipsis.
function T.a_long_target_of_target_name_shrinks_then_abbreviates_to_fit_the_label()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    local label = Tg().tot.label
    local wmax = totLabelW()
    local base = label._fontSize
    __units.targettarget = { exists = true, name = "Father", full = "Father Stu" }
    fireTot()
    eq(label._text, "Father Stu"); eq(label._fontSize, base, "a name that fits keeps the base size")
    __units.targettarget = { exists = true, name = "Father", full = "Father Stuart" }
    fireTot()
    eq(label._text, "Father Stuart", "a slightly long name shrinks first, not abbreviated")
    ok(label._fontSize < base, "smaller than the base size")
    ok(label:GetUnboundedStringWidth() <= wmax + 1e-6, "and fits the 72 px label")
    __units.targettarget = { exists = true, name = "Bartholomew", full = "Bartholomew Oldlight" }
    fireTot()
    eq(label._text, "B. Oldlight", "too long even at the floor: the first name shortens to an initial")
    ok(label:GetUnboundedStringWidth() <= wmax + 1e-6, "and fits the 72 px label")
    eq(label:GetWidth(), wmax, "the label's width is untouched")
    __units.targettarget = { exists = true, name = "Father", full = "Father Stu" }
    fireTot()
    eq(label._text, "Father Stu", "the next name is not stuck abbreviated"); eq(label._fontSize, base, "and grows back")
    W.clean(); noFails()
end

function T.a_rescale_fits_the_target_of_target_name_again_at_the_new_size()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    __units.targettarget = { exists = true, name = "Bartholomew", full = "Bartholomew Oldlight" }
    fireTot()
    local label = Tg().tot.label
    UIParent._h = 1080; UIParent._w = 1080 * 16 / 9
    __fireEvent("UI_SCALE_CHANGED")
    local wmax = totLabelW()
    eq(label:GetWidth(), wmax, "the new width")
    eq(label._text, "B. Oldlight")
    ok(label:GetUnboundedStringWidth() <= wmax + 1e-6, "fits at the new size")
    W.clean(); noFails()
end

function T.a_secret_target_of_target_name_between_two_plain_ones_does_not_stick_in_the_cache()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    local label = Tg().tot.label
    __units.targettarget = { exists = true, name = "Father", full = "Father Stu" }
    fireTot()
    eq(label._text, "Father Stu")
    __units.targettarget = { exists = true, name = __SECRET_NAME, full = __SECRET_NAME }
    fireTot()
    ok(rawequal(label._text, __SECRET_NAME), "the secret replaced it")
    __units.targettarget = { exists = true, name = "Father", full = "Father Stu" }
    fireTot()
    eq(label._text, "Father Stu", "the same plain name after a secret is written again, not taken for cached")
    W.clean(); noFails()
end

-- The real client errors on ANY comparison of a secret string; the mock's __eq only runs between two tables of the
-- same metamethod. So the previous plain name is a table sharing the secret's erroring __eq (it reports itself a
-- string and prints as "Father"): a comparison against the secret then throws, and the cache must not make one.
function T.the_target_of_target_cache_never_compares_a_secret_name()
    local plain = setmetatable({}, { __eq = getmetatable(__SECRET_NAME).__eq, __tostring = function() return "Father" end })
    local realType = type
    type = function(v) if rawequal(v, plain) then return "string" end return realType(v) end
    local W = world({ beforeLoad = withFullNames(function() FS.GetFullUnitName = function(u) return __units[u].full end end) })
    target("Kurak")
    __units.targettarget = { exists = true, name = "Father", full = plain }
    fireTot()
    eq(tostring(Tg().tot.label._text), "Father", "the stand in plain name was written")
    __units.targettarget = { exists = true, name = __SECRET_NAME, full = __SECRET_NAME }
    fireTot()
    type = realType
    ok(rawequal(Tg().tot.label._text, __SECRET_NAME), "the secret reached SetText")
    W.clean(); noFails("a secret name was compared against the cached name")
end

function T.a_target_of_target_name_on_a_client_that_applies_the_font_late_is_decided_from_the_full_name()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    local label = Tg().tot.label
    local wmax = totLabelW()
    local base = label._fontSize
    __fontLag = true
    __units.targettarget = { exists = true, name = "Father", full = "Father Stuart" }
    fireTot()
    -- a second name before the first font landed: its width is measured at a font that is not the one asked for
    __units.targettarget = { exists = true, name = "Father", full = "Father Stu" }
    fireTot()
    for _ = 1, 3 do __flushTimers() end
    eq(label._text, "Father Stu"); eq(label._fontSize, base, "back at the base size once the font landed")
    __units.targettarget = { exists = true, name = "Bartholomew", full = "Bartholomew Oldlight" }
    fireTot()
    for _ = 1, 3 do __flushTimers() end
    eq(label._text, "B. Oldlight")
    ok(label:GetUnboundedStringWidth() <= wmax + 1e-6, "fits at the landed font")
    __units.targettarget = { exists = true, name = "Father", full = "Father Stuart" }
    fireTot()
    for _ = 1, 3 do __flushTimers() end
    eq(label._text, "Father Stuart", "an abbreviated name is not stuck: the full name is decided again")
    ok(label:GetUnboundedStringWidth() <= wmax + 1e-6)
    W.clean(); noFails()
end

function T.a_target_of_target_name_written_before_the_late_font_landed_is_decided_again_from_the_full_name()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    local label = Tg().tot.label
    __fontLag = true
    __units.targettarget = { exists = true, name = "Bartholomew", full = "Bartholomew Oldlight" }
    fireTot()
    -- the next name arrives before the font of the last one landed: it is measured at the wrong font and abbreviated
    __units.targettarget = { exists = true, name = "Father", full = "Father Stuarts" }
    fireTot()
    for _ = 1, 3 do __flushTimers() end
    eq(label._text, "Father Stuarts", "the abbreviated stand in is replaced once the font landed")
    eq(label._fontSize, 12, "at the size that fits it (between the floor 10 and the base 14)")
    ok(label:GetUnboundedStringWidth() <= totLabelW() + 1e-6)
    W.clean(); noFails()
end

function T.each_late_font_write_in_its_own_frame_gets_its_own_re_decision()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    local label = Tg().tot.label
    __fontLag = true
    local function settle() for _ = 1, 3 do __flushTimers() end end
    local function pair(first, second, want, size)
        __units.targettarget = { exists = true, name = "x", full = first }
        fireTot()
        __units.targettarget = { exists = true, name = "x", full = second }
        fireTot()
        settle()
        eq(label._text, want, "after " .. first .. " then " .. second)
        eq(label._fontSize, size)
    end
    pair("Bartholomew Oldlight", "Father Stuarts", "Father Stuarts", 12)
    pair("Father Stu", "Father Stu", "Father Stu", 14)
    -- the first write's refit has run; a later write in a later frame needs its own
    pair("Bartholomew Oldlight", "Father Stuarts", "Father Stuarts", 12)
    W.clean(); noFails()
end

function T.a_late_font_that_keeps_changing_the_fit_is_re_decided_a_bounded_number_of_times()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    local label = Tg().tot.label
    -- the label measures wide, then narrow, then wide again, frame after frame: every re-decision changes the size
    __wfactor = 1
    local R = getmetatable(UIParent)
    local realWidth = R.GetUnboundedStringWidth
    R.GetUnboundedStringWidth = function(self) return realWidth(self) * (self == label and __wfactor or 1) end
    __fontLag = true
    __units.targettarget = { exists = true, name = "x", full = "Father Stuart" }
    fireTot()
    local function frame(n) for _ = 1, n do __wfactor = (__wfactor == 1) and 0.4 or 1; __flushTimers() end end
    frame(4)
    local calls = __applyMonoCalls
    frame(40)
    eq(__applyMonoCalls, calls, "after the third step nothing is scheduled: no more SetFont, however many frames pass")
    W.clean(); noFails()
end

-- The calibration for the "Sneaky Toots" cases: a character width that makes a 12 character name take 0.98 of the label
-- at the floor size (so it fits there, shrunk to exactly the floor) and more than the label at the base size.
-- Returns wmax, floor, base.
local function calibrateSneaky(label)
    local wmax = totLabelW()
    local floor = math.max(Tg().C.MIN_FONT, math.floor(FS.Gunsight.ui(Tg().C.TOT_FLOOR) + 0.5))
    __charW = 0.98 * wmax * 11 / (12 * floor)
    return wmax, floor, label._fontSize
end

function T.a_target_of_target_name_is_measured_against_the_font_the_label_really_has()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    local label = Tg().tot.label
    label.GetFont = function(self) return "mono", self._fontSize, "" end
    local wmax, floor, base = calibrateSneaky(label)
    __units.targettarget = { exists = true, name = "x", full = "Sneaky Toots" }
    fireTot()
    eq(label._text, "Sneaky Toots"); eq(label._fontSize, floor, "the first name shrank to the floor")
    -- a font retry puts the base size back on the label alone; the line still believes in the floor size
    label._fontSize = base
    ok(label:GetUnboundedStringWidth() > wmax, "at the base size the next name is wider than the label")
    __units.targettarget = { exists = true, name = "x", full = "Sleepy Toots" }
    fireTot()
    for _ = 1, 3 do __flushTimers() end
    eq(label._text, "Sleepy Toots", "the whole name fits once shrunk: not shortened")
    ok(label._fontSize >= floor, "and not under the floor")
    ok(label:GetUnboundedStringWidth() <= wmax + 1e-6, "at a size that fits the label")
    W.clean(); noFails()
end

function T.an_abbreviated_target_of_target_name_is_decided_again_from_the_full_name_on_the_next_frame()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    local label = Tg().tot.label
    local wmax, floor = calibrateSneaky(label)
    -- the decision is measured on the check: its first measurement is wrong (a font not applied yet reads wide); the
    -- next frame measures the real font
    local check = Tg().totCheck
    __wfactor = 2
    local R = getmetatable(UIParent)
    local realWidth = R.GetUnboundedStringWidth
    R.GetUnboundedStringWidth = function(self)
        local f = (self == check) and __wfactor or 1
        if self == check then __wfactor = 1 end   -- only the first measurement (the decision) is wrong
        return realWidth(self) * f
    end
    __units.targettarget = { exists = true, name = "x", full = "Sneaky Toots" }
    fireTot()
    eq(label._text, "S. Toots", "the wrong first measurement abbreviated it")
    for _ = 1, 3 do __flushTimers() end
    eq(label._text, "Sneaky Toots", "the next frame decided again from the full name")
    ok(label:GetUnboundedStringWidth() <= wmax + 1e-6, "and it fits the label")
    ok(label._fontSize >= floor)
    W.clean(); noFails()
end

function T.a_target_of_target_name_too_long_at_the_floor_stays_abbreviated_and_the_re_decision_is_bounded()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    local label = Tg().tot.label
    local wmax = totLabelW()
    __units.targettarget = { exists = true, name = "x", full = "Bartholomew Oldlight" }
    fireTot()
    eq(label._text, "B. Oldlight")
    for _ = 1, 3 do __flushTimers() end
    eq(label._text, "B. Oldlight", "decided again from the full name, still too long at the floor")
    ok(label:GetUnboundedStringWidth() <= wmax + 1e-6)
    local R = getmetatable(UIParent)
    local realSet, sets = R.SetText, 0
    R.SetText = function(self, t) if self == label then sets = sets + 1 end return realSet(self, t) end
    local calls = __applyMonoCalls
    for _ = 1, 40 do __flushTimers() end
    eq(sets, 0, "after the third step nothing is scheduled: the label is not written again")
    eq(__applyMonoCalls, calls, "and no SetFont")
    W.clean(); noFails()
end

-- A monospace font at small sizes does not scale linearly (live: "Sneaky Toots" = 80.83 px at size 12, 70.0 at size 9,
-- where linear scaling predicts 60.6). Every FontString here measures #text * perChar(size), perChar interpolated
-- between the floor and the base size. Returns wmax, floor, base.
local function nonLinearWidths(label, perCharFloor, perCharBase)
    local floor = math.max(Tg().C.MIN_FONT, math.floor(FS.Gunsight.ui(Tg().C.TOT_FLOOR) + 0.5))
    local base = label._fontSize
    local R = getmetatable(UIParent)
    R.GetUnboundedStringWidth = function(self)
        local size = self._fontSize or base
        local t = (base > floor) and (size - floor) / (base - floor) or 0
        return #tostring(self._text) * (perCharFloor + (perCharBase - perCharFloor) * t)
    end
    return totLabelW(), floor, base
end

local function recordWrites(label)
    local R = getmetatable(UIParent)
    local realSet, writes = R.SetText, {}
    R.SetText = function(self, t) if self == label then writes[#writes + 1] = t end return realSet(self, t) end
    return writes
end

function T.a_target_of_target_name_too_wide_at_the_floor_is_abbreviated_on_the_first_write_whatever_linear_scaling_says()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    local label = Tg().tot.label
    local wmax, floor, base = nonLinearWidths(label, 0, 0)
    -- 12 characters: wider than the label at the floor (1.04), yet linear scaling from the base size says it fits (0.99)
    nonLinearWidths(label, 1.04 * wmax / 12, 0.99 * wmax * base / (12 * floor))
    local writes = recordWrites(label)
    __units.targettarget = { exists = true, name = "x", full = "Sneaky Toots" }
    fireTot()
    eq(label._text, "S. Toots", "abbreviated with no timer flushed")
    ok(#writes > 0 and writes[1] == "S. Toots", "the label was never written full first: " .. tostring(writes[1]))
    for _, t in ipairs(writes) do ok(t ~= "Sneaky Toots", "the full name reached the label") end
    ok(label:GetUnboundedStringWidth() <= wmax + 1e-6, "and fits the label")
    W.clean(); noFails()
end

function T.a_target_of_target_name_that_fits_at_the_floor_is_shown_whole_on_the_first_write_whatever_linear_scaling_says()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    local label = Tg().tot.label
    local wmax, floor, base = nonLinearWidths(label, 0, 0)
    -- fits the label at the floor (0.97), yet linear scaling from the base size says it does not (1.1)
    nonLinearWidths(label, 0.97 * wmax / 12, 1.1 * wmax * base / (12 * floor))
    local writes = recordWrites(label)
    __units.targettarget = { exists = true, name = "x", full = "Sneaky Toots" }
    fireTot()
    eq(label._text, "Sneaky Toots", "shown whole with no timer flushed")
    eq(writes[1], "Sneaky Toots", "and the first write was the whole name")
    eq(label._fontSize, floor, "shrunk to the floor")
    ok(label:GetUnboundedStringWidth() <= wmax + 1e-6, "and fits the label")
    W.clean(); noFails()
end

function T.sneaky_toots_measured_live_fits_the_72_px_label_whole_where_the_old_63_px_label_cut_it_to_initials()
    -- Live numbers (k = 1.0667, a 1200 high UI): 70.0 px at the floor size 9, 80.83 px at the base size 12. The label is
    -- 72 * k = 76.8, so the full name stays; the old 63 * k = 67.2 would have written "S. Toots".
    local W = world({ beforeLoad = withFullNames() })
    UIParent._h = 1200; UIParent._w = 1200 * 16 / 9
    __fireEvent("UI_SCALE_CHANGED")
    target("Kurak")
    local label = Tg().tot.label
    near(K(), 1.0667, 1e-3, "the live scale")
    local wmax, floor = nonLinearWidths(label, 70 / 12, 80.83 / 12)
    near(wmax, 76.8, 0.01, "the label is 76.8 px")
    eq(floor, 9, "the floor size")
    __units.targettarget = { exists = true, name = "x", full = "Sneaky Toots" }
    fireTot()
    eq(label._text, "Sneaky Toots", "the whole name, not initials")
    ok(label:GetUnboundedStringWidth() <= wmax + 1e-6, "and it fits")
    for _ = 1, 4 do __flushTimers() end
    eq(label._text, "Sneaky Toots", "still whole after the refits")
    W.clean(); noFails()
end

function T.a_target_of_target_check_that_cannot_measure_falls_back_to_the_label_width_scaled_to_the_floor()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    local label, check = Tg().tot.label, Tg().totCheck
    local wmax, floor, base = nonLinearWidths(label, 0, 0)
    -- the label at its own size scaled to the floor is 1.1 of the label width: too wide, so abbreviated
    local perChar = 1.1 * wmax * base / (12 * floor)
    nonLinearWidths(label, perChar, perChar)
    local measure = getmetatable(UIParent).GetUnboundedStringWidth
    getmetatable(UIParent).GetUnboundedStringWidth = function(self)
        if self == check then return nil end
        return measure(self)
    end
    __units.targettarget = { exists = true, name = "x", full = "Sneaky Toots" }
    fireTot()
    eq(label._text, "S. Toots", "the label's own width decided it, as the check measured nothing")
    W.clean(); noFails()
end

function T.a_rescale_sets_the_target_of_target_measuring_font_once_and_a_name_write_never_does()
    local per = {}
    local W = world({ beforeLoad = withFullNames(function()
        local real = FS.Theme.ApplyMono
        FS.Theme.ApplyMono = function(fs, ...) per[fs] = (per[fs] or 0) + 1; return real(fs, ...) end
    end) })
    target("Kurak")
    local check = Tg().totCheck
    ok(check, "the target of target owns a measuring FontString")
    eq(check:IsShown(), false, "never shown")
    local floor0 = math.max(Tg().C.MIN_FONT, math.floor(FS.Gunsight.ui(Tg().C.TOT_FLOOR) + 0.5))
    eq(check._fontSize, floor0, "set to the floor size")
    local built = per[check]
    for _, full in ipairs({ "Sneaky Toots", "Father Stu", "Bartholomew Oldlight", "Zed" }) do
        __units.targettarget = { exists = true, name = "x", full = full }
        fireTot()
    end
    eq(per[check], built, "no SetFont on the check per name write")
    UIParent._h = 1080; UIParent._w = 1080 * 16 / 9
    __fireEvent("UI_SCALE_CHANGED")
    local floor1 = math.max(Tg().C.MIN_FONT, math.floor(FS.Gunsight.ui(Tg().C.TOT_FLOOR) + 0.5))
    ok(floor1 ~= floor0, "the rescale moves the floor size")
    eq(check._fontSize, floor1, "the check follows the new floor")
    eq(per[check], built + 1, "one SetFont for the rescale")
    __units.targettarget = { exists = true, name = "x", full = "Another Name" }
    fireTot()
    eq(per[check], built + 1, "and none after it")
    W.clean(); noFails()
end

function T.a_name_whose_fit_throws_is_not_left_cached_as_fitted()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    local label = Tg().tot.label
    __units.targettarget = { exists = true, name = "x", full = "Father Stu" }
    fireTot()
    eq(label._text, "Father Stu")
    local R = getmetatable(UIParent)
    local realSetText = R.SetText
    __boom = true
    R.SetText = function(self, t)
        if __boom and self == label and t == "Another Name" then error("SetText refused") end
        return realSetText(self, t)
    end
    __units.targettarget = { exists = true, name = "x", full = "Another Name" }
    fireTot()
    eq(label._text, "Father Stu", "the failed write changed nothing")
    __pcallFails = {}
    __boom = false
    fireTot()
    eq(label._text, "Another Name", "the same name is fitted again, not skipped as already done")
    W.clean(); noFails()
end

function T.the_target_of_target_label_is_built_with_one_font_and_a_fitting_name_sets_no_more()
    local per = {}
    local W = world({ beforeLoad = withFullNames(function()
        local real = FS.Theme.ApplyMono
        FS.Theme.ApplyMono = function(fs, ...) per[fs] = (per[fs] or 0) + 1; return real(fs, ...) end
    end) })
    target("Kurak")
    local label = Tg().tot.label
    __units.targettarget = { exists = true, name = "Father", full = "Father Stu" }
    fireTot()
    eq(per[label], 1, "NewTag's font only: the fit starts from the size the label was built at")
    W.clean(); noFails()
end

function T.target_of_target_name_fit_does_not_set_the_font_per_event()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    __units.targettarget = { exists = true, name = "Bartholomew", full = "Bartholomew Oldlight" }
    fireTot()
    local calls = __applyMonoCalls
    for _ = 1, 10 do fireTot() end
    eq(__applyMonoCalls, calls, "ten identical events: no SetFont")
    W.clean(); noFails()
end

function T.a_secret_target_of_target_name_is_not_measured_or_abbreviated()
    local W = world({ beforeLoad = withFullNames() })
    target("Kurak")
    __units.targettarget = { exists = true, name = __SECRET_NAME, full = __SECRET_NAME }
    fireTot()
    ok(rawequal(Tg().tot.label._text, __SECRET_NAME), "SetText took it untouched")
    W.clean(); noFails("a secret was measured or compared")
end

function T.the_target_of_target_falls_back_to_unit_name_without_the_shared_resolver()
    local W = world()
    target("Kurak")
    FS.GetFullUnitName = nil
    __units.targettarget = { exists = true, name = "Zed" }
    fireTot()
    eq(Tg().tot.label._text, "Zed", "UnitFrames.lua not loaded: UnitName")
    W.clean(); noFails()
end

function T.a_secret_target_of_target_name_goes_straight_to_set_text()
    local W = world()
    target("Kurak")
    __units.targettarget = { exists = true, name = __SECRET_NAME }
    fireTot()
    ok(rawequal(Tg().tot.label._text, __SECRET_NAME), "the name sink took it untouched")
    eq(Tg().tot:GetAlpha(), 1)
    __units.targettarget = { exists = __SECRET_BOOL, name = __SECRET_NAME }
    fireTot()
    eq(Tg().tot:GetAlpha(), 1, "an unreadable UnitExists keeps it shown")
    W.clean(); noFails("a secret was compared inside a pcall")
end

function T.in_combat_the_button_only_takes_alpha_and_text()
    local W = world()
    target("Kurak")
    local b = Tg().tot
    __combat = true
    __units.targettarget = { exists = false }
    fireTot()
    eq(b:GetAlpha(), 0, "no target of target: alpha 0"); eq(b.label._text, "")
    eq(b:IsShown(), true, "never hidden in combat"); eq(b:IsMouseEnabled(), true, "and its mouse stays on")
    __units.targettarget = { exists = true, name = "Zed" }
    fireTot()
    eq(b:GetAlpha(), 1); eq(b.label._text, "Zed", "a target of target that shows up mid fight")
    target("Other")
    setTag("tot", false)
    eq(b:GetAlpha(), 0, "toggled off in combat: alpha only")
    eq(b:IsShown(), true, "still shown until the fight ends")
    setTag("tot", true)
    eq(b:GetAlpha(), 1)
    eq(#__blocked, 0, "no protected call was attempted")
    setTag("tot", false)
    regen()
    eq(b:IsShown(), false, "the end of combat reconciles the toggle"); eq(b:IsMouseEnabled(), false)
    W.clean(); noFails()
end

function T.in_combat_the_box_still_grows_and_the_tags_move_because_only_the_seat_is_restricted()
    local W = world()
    target("Kurak")
    ok(Tg().tot and #__secure == 2, "the secure buttons exist, so a restricted family exists")
    __combat = true
    FS.Config.Set(FS.GunsightBoxes.SETTINGS.numbers.key, true); flush()
    local box = W.tgt.box
    ok(box.grow > FS.GunsightBoxes.C.TGT_GROW, "the box grew in combat")
    near(box.frame._points.TOPLEFT.y, box.grow * K(), 1e-6)
    eq(#__blocked, 0, "no protected call was attempted")
    W.clean(); noFails()
end

function T.a_rescale_in_combat_waits_for_the_seat_and_the_button()
    local W = world()
    target("Kurak")
    local seat = Tg().seat
    local oldW, oldK = seat._w, K()
    local boxR, root = W.Gun.anchors.boxR, W.Gun.root
    local anchorW, rootX = boxR._w, root._points.CENTER.x
    __combat = true
    UIParent._h = 1080; UIParent._w = 1080 * 16 / 9
    __fireEvent("UI_SCALE_CHANGED")
    local k = K()
    ok(k ~= oldK, "the scale changed")
    eq(boxR._w, anchorW, "Gunsight's anchor waits for the end of combat: the button hangs from it")
    eq(root._points.CENTER.x, rootX, "and so does its root")
    near(Tg().level._h, MT.H * k, 1e-6, "the plain tags resized at once")
    ok(Tg().level._w >= MT.LT.MINW * k - 1e-6, "and the level plate kept its fitted width")
    near(seat._w, oldW, 1e-9, "the seat waits")
    eq(#__blocked, 0)
    regen()
    near(boxR._w, MT.BOXR.w * k, 1e-6, "Gunsight reseated once combat ended")
    near(seat._w, MT.TOT.w * k, 1e-6, "applied at the end of combat")
    near(seat._points.TOPLEFT.x, (MT.TOT.x - MT.BOXR.x) * k, 1e-6)
    near(Tg().tot.label._fontSize, math.max(6, math.floor(Tg().C.TEXT_SIZE * k + 0.5)), 1e-9)
    W.clean(); noFails()
end

function T.a_build_in_combat_makes_the_button_at_the_end_of_it()
    local W = world({ beforeLoad = function() __combat = true end })
    eq(Tg().tot, nil, "no secure frame is made in combat")
    eq(#__secure, 0)
    ok(Tg().level and Tg().health, "the plain tags are built")
    __units.target.name = "Kurak"
    regen()
    ok(Tg().tot, "built when combat ends")
    eq(Tg().tot:GetAttribute("type1"), "target"); eq(Tg().tot:GetAttribute("unit"), "targettarget")
    eq(Tg().tot.label._text, "Kerra")
    eq(#__blocked, 0)
    W.clean(); noFails()
end

function T.the_button_is_never_touched_by_a_target_change_in_combat()
    local W = world()
    target("Kurak")
    ok(Tg().tot, "the secure button exists")
    __combat = true
    target("Other"); target("Third")
    __units.target.exists = false; __fireEvent("PLAYER_TARGET_CHANGED")
    __units.target.exists = true; __fireEvent("PLAYER_TARGET_CHANGED")
    eq(#__blocked, 0, "only the box frame was shown and hidden")
    W.clean(); noFails()
end

function T.a_box_that_failed_to_build_leaves_no_tags_and_never_throws()
    local W = world({ noLogin = true })
    FS.GunsightBoxes.Build = function() return nil, "boom" end
    __fireEvent("ADDON_LOADED", "forever-stuwave")
    __fireEvent("PLAYER_LOGIN")
    eq(FS.GunsightTags.level, nil, "no box, no tags"); eq(FS.GunsightTags.tot, nil); eq(#__secure, 0)
    ok(degraded("gunsighttags_nobox"), "logged once")
    target("Kurak")
    noFails()
end

function T.with_the_gunsight_off_nothing_is_built_logged_or_listened_for()
    local W = world({ db = { gunsight = { enabled = false } } })
    eq(W.Gun.IsEnabled(), false)
    eq(FS.GunsightTags.level, nil, "no level tag"); eq(FS.GunsightTags.health, nil); eq(FS.GunsightTags.tot, nil)
    eq(#__secure, 0, "no secure frame")
    eq(#__degrades, 0, "no log, so no chat line either")
    W.clean()
    eq(#__printed, 0)
    local listeners = 0
    for _, f in ipairs(__all) do
        if f._events and (f._events.UNIT_LEVEL or f._events.UNIT_CLASSIFICATION_CHANGED or f._unitEvents.UNIT_TARGET) and f._scripts.OnEvent then
            listeners = listeners + 1
        end
    end
    eq(listeners, 0, "no tags listener")
    noFails()
end

-- ---- the tags' outlines follow the box's kick state ------------------------------------------
-- The box edge is steel at rest and while the cast cannot be kicked, pink while it can, red for INTERRUPTED. The three
-- tags wear the same tone frames (GunsightBoxes.NewChrome), so the one flag write that tints the box tints them.

local function tagList() return { level = Tg().level, health = Tg().health, tot = Tg().tot, classBadge = Tg().classBadge } end
local function outlineOf(f) return textureWith(f, function(r) return r._cutOutline == true end) end
local function startCast(W, notInt)
    W.tgt.S.stripOnly = nil   -- the run path, the one a plain cast can be interrupted on (the boxes harness does the same)
    __units.target.name = "Kurak"; __fireEvent("PLAYER_TARGET_CHANGED")
    W.cast("target", "Fear", "T1", 100, 2, notInt)
    W.fire(W.tgt.S, "UNIT_SPELLCAST_START")
    W.stepTo(W.tgt.S, 100, 100.5)
end
-- Which outline a viewer sees: the tone frames shown whose alpha is up (a plain flag resolves in the mock).
local function lit(f)
    local out = {}
    for key, tone in pairs(f.tones) do
        if tone._shown and tone._alpha ~= 0 then out[#out + 1] = key end
    end
    table.sort(out)
    return table.concat(out, ",")
end

function T.at_rest_the_tag_outlines_are_steel()
    local W = world()
    local colors = FS.GunsightBoxes.colors
    for name, f in pairs(tagList()) do
        eq(outlineOf(f), nil, name .. ": no outline of its own, only the tone frames carry one")
        eq(lit(f), "steel", name .. ": steel at rest")
        for _, key in ipairs({ "pink", "steel", "red" }) do
            eq(f.tones[key]:GetParent(), f, name .. ": " .. key .. " tone is a child of the tag")
            eq(rgb(outlineOf(f.tones[key])._vc), rgb(colors[key]), name .. ": " .. key .. " outline colour")
        end
    end
    W.clean(); noFails()
end

function T.an_interruptible_cast_turns_every_tag_outline_pink()
    local W = world()
    startCast(W, false)
    for name, f in pairs(tagList()) do eq(lit(f), "pink", name .. ": kickable is pink") end
    W.clean(); noFails()
end

function T.a_cast_that_cannot_be_interrupted_keeps_every_tag_outline_steel()
    local W = world()
    startCast(W, true)
    for name, f in pairs(tagList()) do eq(lit(f), "steel", name .. ": not kickable is steel") end
    W.clean(); noFails()
end

function T.the_interrupted_verdict_turns_every_tag_outline_red_and_the_next_write_clears_it()
    local W = world()
    local box = W.tgt.box
    startCast(W, false)
    W.endCast("target"); W.fire(W.tgt.S, "UNIT_SPELLCAST_INTERRUPTED", "T1")
    eq(box.verdict, true, "the box shows the verdict")
    for name, f in pairs(tagList()) do eq(lit(f), "red", name .. ": red while INTERRUPTED") end
    startCast(W, false)
    for name, f in pairs(tagList()) do eq(lit(f), "pink", name .. ": the next kickable cast clears the verdict to pink") end
    W.endCast("target"); W.fire(W.tgt.S, "UNIT_SPELLCAST_STOP", "T1")
    W.stepTo(W.tgt.S, 100.5, 104)
    eq(lit({ tones = { pink = box.tones.pink, steel = box.tones.steel } }), "steel", "the box edge is at rest")
    for name, f in pairs(tagList()) do eq(lit(f), "steel", name .. ": back to rest after the cast ends") end
    W.clean(); noFails()
end

function T.a_secret_flag_reaches_the_tag_outlines_only_through_set_alpha_from_boolean()
    local W = world()
    -- Anything but the whitelisted setter that touches the flag must fail loudly.
    local mt = getmetatable(__SECRET_BOOL)
    for _, ev in ipairs({ "__lt", "__le", "__concat", "__unm", "__len", "__call" }) do
        mt[ev] = function() error("secret flag used in " .. ev, 2) end
    end
    __units.target.name = "Kurak"; __fireEvent("PLAYER_TARGET_CHANGED")
    W.tgt.S.stripOnly = nil
    W.secretCast("target")
    W.fire(W.tgt.S, "UNIT_SPELLCAST_START")
    for name, f in pairs(tagList()) do
        ok(rawequal(f.tones.steel._fromBool, __SECRET_BOOL), name .. ": steel got the flag untouched")
        eq(f.tones.steel._fromT, 1); eq(f.tones.steel._fromF, 0)
        ok(rawequal(f.tones.pink._fromBool, __SECRET_BOOL), name .. ": pink got the same flag")
        eq(f.tones.pink._fromT, 0); eq(f.tones.pink._fromF, 1)
    end
    W.at(W.tgt.S, __now + 0.3)
    for name, f in pairs(tagList()) do eq(f.tones.red._shown, false, name .. ": no red without a verdict") end
    W.endCast("target"); W.fire(W.tgt.S, "UNIT_SPELLCAST_STOP", __SECRET_ID)
    W.clean(); noFails("a secret operation was swallowed by a pcall")
end

local function onceIn(list, v)
    local n = 0
    for _, r in ipairs(list) do if r == v then n = n + 1 end end
    return n
end
local function assertEachToneOnce(W, msg)
    for name, f in pairs(tagList()) do
        for _, key in ipairs({ "pink", "steel" }) do
            eq(onceIn(W.tgt.box.fb[key], f.tones[key]), 1, name .. " " .. key .. " once in the box's list " .. msg)
            eq(onceIn(W.tgt.fb[key], f.tones[key]), 1, name .. " " .. key .. " once in the tape's list " .. msg)
            eq(onceIn(W.tgt.box.fb[key], f.tones.red) + onceIn(W.tgt.fb[key], f.tones.red), 0, name .. " red is not flag driven (" .. key .. " lists) " .. msg)
        end
        -- The reticle (the target of target plate's only) is drawn INSIDE the same three tone frames, so the lists above are
        -- its lists: each part is a texture of exactly the listed frame, and no part (nor a red frame's child) is listed itself.
        if f.tones.pink.reticle then
            for _, key in ipairs({ "pink", "steel", "red" }) do
                for _, part in pairs(f.tones[key].reticle) do
                    eq(onceIn(f.tones[key]._regions, part), 1, name .. " " .. key .. " reticle part is in its tone frame once " .. msg)
                    eq(onceIn(W.tgt.box.fb.pink, part) + onceIn(W.tgt.box.fb.steel, part) + onceIn(W.tgt.fb.pink, part) + onceIn(W.tgt.fb.steel, part), 0,
                        name .. " " .. key .. " reticle part is not itself a list entry " .. msg)
                end
            end
        end
    end
end

function T.a_rescale_and_the_master_switch_keep_the_same_tag_tone_frames()
    local W = world()
    local before = {}
    for name, f in pairs(tagList()) do before[name] = { f.tones.pink, f.tones.steel, f.tones.red } end
    local frames = #__all
    assertEachToneOnce(W, "after build")
    UIParent._h = 1080; UIParent._w = 1080 * 16 / 9
    __fireEvent("UI_SCALE_CHANGED")
    assertEachToneOnce(W, "after a rescale")
    FS.Config.Set("gunsight.enabled", false); FS.Config.Set("gunsight.enabled", true)
    assertEachToneOnce(W, "after master off and on")
    UIParent._h = 1440; UIParent._w = 1440 * 16 / 9
    __fireEvent("UI_SCALE_CHANGED")
    eq(#__all, frames, "nothing is built again")
    for name, f in pairs(tagList()) do
        eq(f.tones.pink, before[name][1]); eq(f.tones.steel, before[name][2]); eq(f.tones.red, before[name][3])
    end
    startCast(W, false)
    for name, f in pairs(tagList()) do eq(lit(f), "pink", name .. ": still driven after both") end
    W.clean(); noFails()
end

function T.the_target_of_target_outline_follows_the_flag_and_the_verdict_in_combat()
    local W = world()
    __combat = true
    startCast(W, false)
    eq(lit(Tg().tot), "pink", "pink in combat")
    W.endCast("target"); W.fire(W.tgt.S, "UNIT_SPELLCAST_INTERRUPTED", "T1")
    eq(lit(Tg().tot), "red", "red in combat: only plain child frames of the protected button are shown or hidden")
    eq(#__blocked, 0, "nothing protected was touched")
    W.clean(); noFails()
end

function T.the_reticle_follows_the_cast_tone_with_the_outline_pink_steel_and_red()
    local W = world()
    local pink, steel, red = rgb(FS.GunsightBoxes.colors.pink), rgb(FS.GunsightBoxes.colors.steel), rgb(FS.GunsightBoxes.colors.red)
    local function shownTone()
        local k = lit(Tg().tot)
        local r = Tg().tot.tones[k].reticle
        return k, partRgb(r.ring), partRgb(r.dot)
    end
    local k, ring, dot = shownTone(); eq(k, "steel"); eq(ring, steel); eq(dot, steel)
    startCast(W, false)
    k, ring, dot = shownTone(); eq(k, "pink", "kickable"); eq(ring, pink); eq(dot, pink)
    W.endCast("target"); W.fire(W.tgt.S, "UNIT_SPELLCAST_STOP", "T1")
    startCast(W, true)
    k, ring = shownTone(); eq(k, "steel", "unkickable"); eq(ring, steel)
    W.endCast("target"); W.fire(W.tgt.S, "UNIT_SPELLCAST_STOP", "T1")
    startCast(W, false)
    W.endCast("target"); W.fire(W.tgt.S, "UNIT_SPELLCAST_INTERRUPTED", "T1")
    k, ring, dot = shownTone(); eq(k, "red", "INTERRUPTED"); eq(ring, red); eq(dot, red)
    W.clean(); noFails()
end

function T.a_retired_box_takes_no_new_tag_tone_frames_into_its_lists()
    local W = world({ noLogin = true })
    local seen
    local build = FS.GunsightBoxes.Build
    FS.GunsightBoxes.Build = function(spec)
        local box, err = build(spec)
        if box and spec.isTarget then seen = box end
        return box, err
    end
    __fireEvent("ADDON_LOADED", "forever-stuwave"); __fireEvent("PLAYER_LOGIN")
    ok(seen, "the target box was built")
    local pink, steel = #seen.fb.pink, #seen.fb.steel
    FS.GunsightBoxes.Retire(seen)
    local set = FS.GunsightBoxes.NewChrome(seen, seen.frame, function() end)
    eq(#seen.fb.pink, pink, "a retired box's pink list does not grow"); eq(#seen.fb.steel, steel)
    ok(set and set.pink, "the caller still gets frames to hold")
    noFails()
end

-- A target of target built at the end of combat (a load in combat) joins a cast that is already live: it adopts the
-- tape's last flag write, handed on to SetAlphaFromBoolean untouched, instead of the neutral steel seed.
local function lateTot(castFn)
    local W = world({ beforeLoad = function() __combat = true end })
    __units.target.name = "Kurak"; __fireEvent("PLAYER_TARGET_CHANGED")
    W.tgt.S.stripOnly = nil
    castFn(W)
    W.fire(W.tgt.S, "UNIT_SPELLCAST_START")
    eq(Tg().tot, nil, "not built yet")
    regen()
    ok(Tg().tot, "built when combat ends")
    return W
end

function T.a_target_of_target_built_after_combat_joins_a_live_kickable_cast_as_pink()
    local W = lateTot(function(W) W.cast("target", "Fear", "T1", 100, 2, false) end)
    eq(lit(Tg().tot), "pink", "pink, as the level tag built earlier")
    eq(lit(Tg().level), "pink")
    W.clean(); noFails()
end

function T.a_target_of_target_built_after_combat_joins_a_live_unkickable_cast_as_steel()
    local W = lateTot(function(W) W.cast("target", "Fear", "T1", 100, 2, true) end)
    eq(lit(Tg().tot), "steel")
    W.clean(); noFails()
end

function T.a_target_of_target_built_after_combat_takes_a_secret_flag_untouched()
    local W = lateTot(function(W) W.secretCast("target") end)
    local f = Tg().tot
    ok(rawequal(f.tones.steel._fromBool, __SECRET_BOOL), "steel got the live flag"); eq(f.tones.steel._fromT, 1); eq(f.tones.steel._fromF, 0)
    ok(rawequal(f.tones.pink._fromBool, __SECRET_BOOL), "pink got it too"); eq(f.tones.pink._fromT, 0); eq(f.tones.pink._fromF, 1)
    assertEachToneOnce(W, "with the late button")
    W.clean(); noFails("a secret operation was swallowed by a pcall")
end

function T.a_target_of_target_built_after_the_cast_ended_starts_at_rest()
    local W2 = world({ beforeLoad = function() __combat = true end })
    __units.target.name = "Kurak"; __fireEvent("PLAYER_TARGET_CHANGED")
    W2.tgt.S.stripOnly = nil
    W2.cast("target", "Fear", "T1", 100, 2, false); W2.fire(W2.tgt.S, "UNIT_SPELLCAST_START")
    W2.endCast("target"); W2.fire(W2.tgt.S, "UNIT_SPELLCAST_STOP", "T1"); W2.stepTo(W2.tgt.S, 100.5, 104)
    regen()
    eq(lit(Tg().tot), "steel", "the last write was the neutral one")
    W2.clean(); noFails()
end


-- ---- the target menu button: right click on the target box opens the unit menu -----------------

local function menuB() return Tg().menu end

function T.the_target_menu_is_a_secure_unit_button_that_toggles_the_menu_on_a_right_click_only()
    local W = world()
    local b = menuB()
    ok(b, "the button was built")
    eq(b._template, "SecureUnitButtonTemplate"); eq(b._kind, "Button"); eq(b:IsProtected(), true)
    eq(b._name, "ForeverSTUwaveGunsightTargetMenu")
    eq(b:GetAttribute("unit"), "target"); eq(b:GetAttribute("*type2"), "togglemenu", "the attributes UnitFrames' target frame uses")
    eq(b:GetAttribute("type1"), nil, "no left click action"); eq(b:GetAttribute("*type1"), nil)
    eq(#b._clicks, 1, "one registration"); eq(b._clicks[1], "RightButtonUp", "right button up and nothing else")
    eq(b:GetParent(), Tg().holder, "under the always-shown holder, like the target of target")
    eq(__watched[b], true, "the client's unit watch hides it while there is no target")
    for _, o in ipairs(__all) do ok(not (o._attrs and o._attrs._onattributechanged), "no secure snippet: they do not run on this client") end
    W.clean(); noFails()
end

function T.left_and_middle_clicks_fall_through_and_the_wheel_is_left_alone()
    local W = world()
    local b = menuB()
    eq(b:ShouldButtonPassThrough("LeftButton"), true, "left clicks and left drags reach what is behind the box")
    eq(b:ShouldButtonPassThrough("MiddleButton"), true)
    eq(b:ShouldButtonPassThrough("RightButton"), false, "only the right button is taken")
    ok(b._wheel ~= true, "the wheel is never enabled on it")
    eq(b:IsMouseEnabled(), true, "and the mouse is on")
    W.clean(); noFails()
end

function T.the_target_menu_is_invisible_and_has_no_regions_or_children()
    local W = world()
    local b = menuB()
    eq(#(b._regions or {}), 0, "no texture and no text")
    for _, o in ipairs(__all) do ok(o._parent ~= b, "no child frame") end
    eq(b._normalTexture, nil); eq(b._highlightTexture, nil)
    eq(b._scripts and b._scripts.OnEnter, nil, "no tooltip, no hover script")
    W.clean(); noFails()
end

function T.the_target_menu_covers_the_target_box_exactly_at_every_height_and_after_the_box_grows()
    local W = world()
    local box, b, boxR = W.tgt.box, menuB(), W.Gun.anchors.boxR
    local function covers(what)
        local tl, br, ftl, fbr = b._points.TOPLEFT, b._points.BOTTOMRIGHT, box.frame._points.TOPLEFT, box.frame._points.BOTTOMRIGHT
        ok(tl and br and ftl and fbr, what .. ": both corners")
        eq(tl.rel, boxR, what .. ": hangs from the box anchor, never the box frame"); eq(br.rel, boxR)
        eq(tl.point, ftl.point); eq(tl.relPoint, ftl.relPoint); eq(br.point, fbr.point); eq(br.relPoint, fbr.relPoint)
        near(tl.x, ftl.x, 1e-6, what .. " left"); near(tl.y, ftl.y, 1e-6, what .. " top"); near(br.x, fbr.x, 1e-6, what .. " right"); near(br.y, fbr.y, 1e-6, what .. " bottom")
    end
    covers("at build")
    for _, h in ipairs({ 1080, 1440 }) do
        UIParent._h = h; UIParent._w = h * 16 / 9
        __fireEvent("UI_SCALE_CHANGED")
        covers("at " .. h)
    end
    local before = box.grow
    FS.Config.Set(FS.GunsightBoxes.SETTINGS.numbers.key, true); flush()
    ok(box.grow > before, "the numbers row grew the box up")
    covers("after the box grew")
    for _, f in ipairs(__family(b)) do ok(f ~= box.frame, "the box frame is not in the button's anchor family") end
    W.clean(); noFails()
end

function T.the_target_menu_sits_under_the_box_content_and_the_target_of_target()
    local W = world()
    local box, b, tot = W.tgt.box, menuB(), Tg().tot
    eq(b:GetFrameLevel(), box.frame:GetFrameLevel(), "the box's own level, under the box's hover-only tile, which keeps its tooltip")
    ok(b:GetFrameLevel() < tot:GetFrameLevel(), "under the target of target, which keeps its own clicks")
    W.clean(); noFails()
end

function T.the_target_menu_is_built_after_combat_and_never_touched_in_combat()
    local W = world({ beforeLoad = function() __combat = true end })
    eq(menuB(), nil, "no secure frame is made in combat"); eq(#__secure, 0)
    __units.target.name = "Kurak"
    regen()
    local b = menuB()
    ok(b, "built when combat ends")
    eq(b:GetAttribute("unit"), "target"); eq(b:GetAttribute("*type2"), "togglemenu")
    eq(b:IsMouseEnabled(), true); eq(b:ShouldButtonPassThrough("LeftButton"), true)
    eq(#__blocked, 0)
    W.clean(); noFails()
end

function T.in_combat_the_target_menu_is_not_shown_hidden_resized_or_reseated_until_the_fight_ends()
    local W = world()
    target("Kurak")
    local b, box = menuB(), W.tgt.box
    eq(__watched[b], true, "the unit watch is the only thing that shows or hides it (the mock throws on any Show or Hide of a watched frame)")
    local y0, oldK = b._points.TOPLEFT.y, K()
    __combat = true
    target("Other"); __units.target.exists = false; __fireEvent("PLAYER_TARGET_CHANGED")
    __units.target.exists = true; __fireEvent("PLAYER_TARGET_CHANGED")
    W.Gun.SetPiece("tgt", false, true); W.Gun.SetPiece("tgt", true, true)
    FS.Config.Set(FS.GunsightBoxes.SETTINGS.numbers.key, true); flush()
    UIParent._h = 1080; UIParent._w = 1080 * 16 / 9
    __fireEvent("UI_SCALE_CHANGED")
    eq(#__blocked, 0, "no protected call was attempted")
    eq(b._points.TOPLEFT.y, y0, "not reseated in combat")
    regen()
    near(b._points.TOPLEFT.y, box.frame._points.TOPLEFT.y, 1e-6, "the grown box is covered once the fight ends")
    ok(K() ~= oldK and box.frame._points.TOPLEFT.y ~= y0, "the geometry really changed meanwhile")
    eq(#__blocked, 0); W.clean(); noFails()
end

function T.the_target_menu_takes_the_mouse_only_while_the_target_piece_is_on_and_only_out_of_combat()
    local W = world()
    local b = menuB()
    eq(b:IsMouseEnabled(), true)
    W.Gun.SetPiece("tgt", false, true)
    eq(b:IsMouseEnabled(), false, "target piece off: it does not eat clicks over an invisible box")
    W.Gun.SetPiece("tgt", true, true)
    eq(b:IsMouseEnabled(), true)
    __combat = true
    W.Gun.SetPiece("tgt", false, true)
    eq(b:IsMouseEnabled(), true, "mouse state is not changed in combat")
    eq(#__blocked, 0)
    regen()
    eq(b:IsMouseEnabled(), false, "the end of combat reconciles it")
    -- The other direction: off at the start of the fight stays off through it (a piece turned on in combat waits too).
    __combat = true
    W.Gun.SetPiece("tgt", true, true)
    eq(b:IsMouseEnabled(), false, "mouse state is not changed in combat, the other way round")
    eq(#__blocked, 0)
    regen()
    eq(b:IsMouseEnabled(), true, "and the end of combat reconciles that too")
    W.clean(); noFails()
end

function T.without_pass_through_the_target_menu_never_takes_the_mouse_and_logs_once()
    local W = world({ beforeLoad = function() getmetatable(UIParent).SetPassThroughButtons = nil end })
    local b = menuB()
    ok(b, "the button still exists")
    eq(b:IsMouseEnabled(), false, "no pass-through means no mouse: it would swallow the left click and drag")
    ok(degraded("gunsighttags_menu"), "logged once")
    ok(Tg().tot, "the target of target is unaffected")
    W.Gun.SetPiece("tgt", false, true); W.Gun.SetPiece("tgt", true, true)
    eq(b:IsMouseEnabled(), false, "and a piece change does not turn it on")
    W.clean(); noFails()
end

function T.a_pass_through_that_does_not_read_back_leaves_the_target_menu_off()
    local W = world({ beforeLoad = function() getmetatable(UIParent).ShouldButtonPassThrough = function() return false end end })
    eq(menuB():IsMouseEnabled(), false, "a set that did not take is treated as unavailable")
    ok(degraded("gunsighttags_menu"))
    W.clean(); noFails()
end

function T.a_failing_target_menu_build_does_not_take_the_target_of_target_down()
    -- RegisterUnitWatch throws in BuildMenu itself, outside PassClicksThrough's own pcall: only the Guard around BuildMenu catches it.
    local W = world({ beforeLoad = function() RegisterUnitWatch = function() error("boom") end end })
    ok(Tg().tot, "the target of target was built")
    eq(Tg().tot:GetAttribute("type1"), "target")
    eq(menuB():IsMouseEnabled(), false, "the half built menu button never got its mouse")
    eq(#__pcallFails, 1, "the throw was caught once")
    ok(__pcallFails[1]:find("boom", 1, true), "and it was this one")
    ok(degraded("gunsighttags_update"), "logged once through the tags' guard")
    W.clean()
end

-- ---- the player class badge ---------------------------------------------------------------
-- the design mockup concept B, with Blizzard's own round class icon in place of the drawn disc:
-- a 26 px chamfered tile in the box's tone on the box's top left corner (11 px left of the box, 18 above its top), the level tag
-- 17 px in instead of 1 for a player. The mockup is disposable, so its numbers are pinned here.

local BADGE = { w = 26, dx = -11, rise = 18, icon = 20, levelDx = 17, tex = "Interface\\TargetingFrame\\UI-Classes-Circles" }
local function badge() return Tg().classBadge end
local function levelDxPx() return Tg().level._points.TOPLEFT.x / K() end
local function asPlayer(file) __units.target.isPlayer, __units.target.classFile = true, file; target("Gravemaw") end
local function asNpc() __units.target.isPlayer, __units.target.classFile = false, nil; target("Kurak") end
local function badgeIcon() return badge().icon end
local function tcOf(file) return CLASS_ICON_TCOORDS[file] end
local function noBadge(msg)
    eq(badge():IsShown(), false, msg .. ": no badge")
    near(levelDxPx(), Tg().C.LEVEL.dx, 1e-6, msg .. ": the level tag at its normal seat")
end
local function sameTc(tc, want, msg)
    for i = 1, 4 do near(tc[i], want[i], 1e-9, msg .. " coord " .. i) end
end

function T.the_class_badge_constants_are_pinned()
    local W = world()
    local B = Tg().C.CLASS
    eq(B.size, BADGE.w); eq(B.dx, BADGE.dx); eq(B.rise, BADGE.rise); eq(B.icon, BADGE.icon); eq(B.levelDx, BADGE.levelDx)
    eq(B.texture, BADGE.tex, "Blizzard's round class icons")
    eq(B.dx + B.size + 2, B.levelDx, "the tile ends 2 px before the level tag")
    ok(B.rise - B.size < Tg().C.RISE, "the tile's cut corner (its bottom) ends below the level tag top, over the name's side only")
    W.clean(); noFails()
end

function T.a_player_target_shows_its_class_icon_with_the_right_tex_coords_for_every_class()
    local W = world()
    for _, file in ipairs({ "WARRIOR", "PALADIN", "HUNTER", "ROGUE", "PRIEST", "SHAMAN", "MAGE", "WARLOCK", "DRUID" }) do
        asPlayer(file)
        eq(badge():IsShown(), true, file .. ": shown")
        eq(badge():IsVisible(), true, file .. ": and visible with the box")
        eq(badgeIcon()._texture, BADGE.tex, file .. ": the game's round icon sheet")
        sameTc(badgeIcon()._tc, tcOf(file), file)
        near(levelDxPx(), BADGE.levelDx, 1e-6, file .. ": the level tag slid right")
    end
    W.clean(); noFails()
end

function T.the_class_badge_sits_on_the_box_top_left_corner_at_two_heights_and_rides_the_grown_box()
    local W = world()
    local box = W.tgt.box
    asPlayer("MAGE")
    for _, h in ipairs({ 1440, 1080 }) do
        UIParent._h = h; UIParent._w = h * 16 / 9
        __fireEvent("UI_SCALE_CHANGED")
        local k = K()
        local pt = badge()._points.TOPLEFT
        eq(pt.rel, box.frame, "hangs from the box frame, like the level tag"); eq(pt.relPoint, "TOPLEFT")
        near(pt.x, BADGE.dx * k, 1e-6, "x at " .. h); near(pt.y, BADGE.rise * k, 1e-6, "y at " .. h)
        near(badge()._w, BADGE.w * k, 1e-6); near(badge()._h, BADGE.w * k, 1e-6)
        local ip = badgeIcon()._points.CENTER
        eq(ip.rel, badge(), "the icon is centred in the tile")
        near(badgeIcon()._w, BADGE.icon * k, 1e-6); near(badgeIcon()._h, BADGE.icon * k, 1e-6)
        near(Tg().level._points.TOPLEFT.x, BADGE.levelDx * k, 1e-6, "the level tag moved with the rescale")
        eq(badge():GetParent(), box.frame, "a child of the box: it goes with the target and the piece")
        eq(badge():GetFrameLevel(), box.frame:GetFrameLevel() + Tg().C.FRAME_LEVEL)
    end
    FS.Config.Set(FS.GunsightBoxes.SETTINGS.numbers.key, true); flush()
    eq(badge()._points.TOPLEFT.rel, box.frame, "still from the box frame, so the numbers' growth moves it")
    W.clean(); noFails()
end

function T.a_non_player_target_keeps_the_box_exactly_as_before()
    local W = world()
    __charW = 6.2
    local pt = Tg().level._points.TOPLEFT
    local x0, y0, w0 = pt.x, pt.y, Tg().level._w
    for _, who in ipairs({ { false, nil }, { false, "WARRIOR" }, { nil, "PRIEST" } }) do
        __units.target.isPlayer, __units.target.classFile = who[1], who[2]
        target("Kurak")
        noBadge("an NPC or pet (" .. tostring(who[1]) .. ", " .. tostring(who[2]) .. ")")
        eq(Tg().level._points.TOPLEFT.x, x0); eq(Tg().level._points.TOPLEFT.y, y0)
        eq(Tg().level._points.TOPLEFT.rel, W.tgt.box.frame)
    end
    setUnit(62, "elite")
    near(levelW(), wantW(2, 11 + Tg().C.LEVEL.gap), 1e-6, "the crown plate is untouched")
    W.clean(); noFails()
end

function T.an_unreadable_player_flag_or_class_draws_no_badge_and_puts_the_level_tag_back()
    local W = world()
    asPlayer("ROGUE")
    near(levelDxPx(), BADGE.levelDx, 1e-6)
    __units.target.isPlayer = __SECRET_BOOL
    target("Veil")
    noBadge("a secret UnitIsPlayer")
    __units.target.isPlayer, __units.target.classFile = true, "ROGUE"
    target("Veil")
    eq(badge():IsShown(), true)
    FS.FrameHelpers.SetSecretClassIcon = function() return false end
    __units.target.classFile = __SECRET_NAME
    target("Veil")
    noBadge("a secret class the engine cannot draw")
    __units.target.isPlayer, __units.target.classFile = __SECRET_BOOL, __SECRET_NAME
    target("Veil")
    noBadge("both secret")
    __units.target.isPlayer, __units.target.classFile = true, nil
    target("Veil")
    noBadge("a player whose class returns nothing")
    __units.target.classFile = "DEATHKNIGHT"
    target("Veil")
    noBadge("a token with no coords")
    __units.target.classFile = 7
    target("Veil")
    noBadge("a class that is not a string")
    W.clean(); noFails("a secret was compared, indexed or concatenated inside a pcall")
end

function T.a_secret_class_goes_to_the_engine_and_the_next_plain_one_is_cut_from_the_sheet_again()
    local W = world()
    local drawn, restored
    FS.FrameHelpers.SetSecretClassIcon = function(icon, file) drawn = file; icon.fsClassAtlas = true; return true end
    FS.FrameHelpers.RestoreClassSheet = function(icon, sheet) restored = sheet; icon.fsClassAtlas = nil end
    asPlayer("ROGUE")
    __units.target.classFile = __SECRET_NAME
    target("Veil")
    ok(rawequal(drawn, __SECRET_NAME), "the secret class is handed over untouched")
    eq(badge():IsShown(), true, "the badge shows in a battleground")
    near(levelDxPx(), BADGE.levelDx, 1e-6)
    eq(restored, nil)
    asPlayer("ROGUE")
    eq(restored, BADGE.tex, "the sheet is back before the cut")
    sameTc(badgeIcon()._tc, tcOf("ROGUE"), "rogue")
    W.clean(); noFails("a secret was compared, indexed or concatenated inside a pcall")
end

function T.a_class_that_is_secret_in_combat_is_read_again_when_the_fight_ends()
    local W = world()
    __combat = true
    __units.target.isPlayer, __units.target.classFile = __SECRET_BOOL, __SECRET_NAME
    target("Veil")
    noBadge("in combat, unreadable")
    __units.target.isPlayer, __units.target.classFile = true, "PRIEST"
    regen()
    eq(badge():IsShown(), true, "the end of combat re-reads it")
    sameTc(badgeIcon()._tc, tcOf("PRIEST"), "priest")
    eq(#__blocked, 0)
    W.clean(); noFails()
end

function T.a_target_change_never_keeps_the_previous_targets_class()
    local W = world()
    asPlayer("WARLOCK")
    sameTc(badgeIcon()._tc, tcOf("WARLOCK"), "warlock")
    asPlayer("MAGE")
    sameTc(badgeIcon()._tc, tcOf("MAGE"), "player to player")
    asNpc()
    noBadge("player to NPC")
    asPlayer("DRUID")
    eq(badge():IsShown(), true)
    __units.target.isPlayer, __units.target.classFile = __SECRET_BOOL, __SECRET_NAME
    target("Veil")
    noBadge("player to an unreadable one")
    asPlayer("DRUID")
    __units.target.exists = false; __fireEvent("PLAYER_TARGET_CHANGED")
    eq(badge():IsShown(), false, "no target: nothing is drawn")
    eq(badge():IsVisible(), false)
    near(levelDxPx(), Tg().C.LEVEL.dx, 1e-6, "and the level tag is at its seat for the next target")
    __units.target.exists = true
    W.clean(); noFails()
end

function T.the_class_is_read_again_next_frame_after_a_target_change()
    local W = world()
    asPlayer("HUNTER")
    -- The new target's own data lands after the event handlers ran.
    __units.target.classFile = "SHAMAN"
    __flushTimers()
    sameTc(badgeIcon()._tc, tcOf("SHAMAN"), "re-read on the next frame")
    __units.target.isPlayer, __units.target.classFile = false, nil
    __flushTimers()
    __units.target.isPlayer, __units.target.classFile = true, "ROGUE"
    __fireEvent("PLAYER_TARGET_CHANGED")
    __fireEvent("PLAYER_TARGET_CHANGED")
    __flushTimers()
    sameTc(badgeIcon()._tc, tcOf("ROGUE"), "two events in one frame still read once more")
    W.clean(); noFails()
end

function T.a_throwing_first_read_still_gets_the_next_frame_badge()
    local W = world()
    __flushTimers() -- the build's own reread is spent, so the target change has to queue its own
    local real, threw = UnitClass, false
    UnitClass = function(u)
        if not threw then threw = true; error("boom") end
        return real(u)
    end
    asPlayer("MAGE")
    eq(threw, true, "the immediate read threw")
    noBadge("after the throw, before the timer")
    __flushTimers()
    UnitClass = real
    eq(badge():IsShown(), true, "the queued reread draws it")
    sameTc(badgeIcon()._tc, tcOf("MAGE"), "mage")
    eq(#__pcallFails, 1, "the throw was swallowed once")
    W.clean()
end

function T.a_legacy_numeric_player_flag_draws_the_badge()
    local W = world()
    __units.target.isPlayer, __units.target.classFile = 1, "PALADIN"
    target("Gravemaw")
    eq(badge():IsShown(), true, "UnitIsPlayer returning 1")
    sameTc(badgeIcon()._tc, tcOf("PALADIN"), "paladin")
    __units.target.isPlayer = 0
    target("Kurak")
    noBadge("UnitIsPlayer returning 0")
    W.clean(); noFails()
end

function T.the_class_icon_toggle_turns_the_badge_off_and_on_live_and_the_level_tag_follows()
    local W = world()
    asPlayer("PALADIN")
    eq(badge():IsShown(), true)
    setTag("classIcon", false)
    noBadge("toggled off")
    eq(Tg().level:IsShown(), true, "the level tag is its own toggle")
    asPlayer("PALADIN")
    noBadge("a new player target with the toggle off")
    setTag("classIcon", true)
    eq(badge():IsShown(), true, "toggled back on: read at once")
    near(levelDxPx(), BADGE.levelDx, 1e-6)
    sameTc(badgeIcon()._tc, tcOf("PALADIN"), "paladin")
    setTag("level", false)
    eq(badge():IsShown(), true, "the level toggle does not take the badge")
    W.clean(); noFails()
end

function T.a_profile_switch_applies_the_class_icon_toggle_live()
    local W = world({ beforeLoad = function() UnitGUID = function() return "Player-1-AAAA" end end })
    asPlayer("MAGE")
    FS.Config.NewProfile("Raid")
    ok(FS.Config.SetActiveProfile("Raid"))
    setTag("classIcon", false)
    noBadge("Raid has it off")
    FS.Config.SetActiveProfile("Default")
    eq(badge():IsShown(), true, "Default still has it on")
    FS.Config.SetActiveProfile("Raid")
    noBadge("and back")
    W.clean(); noFails()
end

function T.the_class_badge_takes_no_mouse_and_no_secure_frame()
    local W = world()
    local secure = #__secure
    asPlayer("PRIEST")
    eq(badge()._mouse, false, "EnableMouse(false) was called on the tile")
    eq(badge():IsMouseEnabled(), false)
    eq(badge():IsProtected(), false)
    eq(badge()._template, nil, "a plain frame")
    for _, o in ipairs(__all) do
        local p = o
        while p and p ~= badge() do p = p._parent end
        if p == badge() and o._kind == "Frame" then eq(o:IsMouseEnabled(), false, "no frame inside the tile takes the mouse") end
    end
    eq(#__secure, secure, "no secure frame was added")
    -- Still true after a change in combat, and the secure menu keeps the box.
    __combat = true
    asPlayer("ROGUE")
    eq(badge():IsMouseEnabled(), false)
    eq(#__blocked, 0, "a plain frame: nothing protected is touched in combat")
    eq(menuB():IsMouseEnabled(), true, "the right click menu button still covers the box")
    W.clean(); noFails()
end

function T.the_class_badge_wears_the_box_tone_like_the_other_tags()
    local W = world()
    asPlayer("DRUID")
    local f = badge()
    eq(lit(f), "steel", "steel at rest")
    for _, key in ipairs({ "pink", "steel", "red" }) do
        eq(f.tones[key]:GetParent(), f, key .. " tone frame is a child of the tile")
        eq(rgb(outlineOf(f.tones[key])._vc), rgb(FS.GunsightBoxes.colors[key]), key .. " outline in the box colour")
    end
    startCast(W, false)
    eq(lit(f), "pink", "kickable")
    W.endCast("target"); W.fire(W.tgt.S, "UNIT_SPELLCAST_INTERRUPTED", "T1")
    eq(lit(f), "red", "INTERRUPTED")
    W.clean(); noFails()
end

function T.the_class_badge_allocates_nothing_after_the_build()
    local W = world()
    asPlayer("MAGE"); asNpc()
    __flushTimers()
    local frames, textures = #__all, __textures
    for i = 1, 30 do
        asPlayer(({ "WARRIOR", "PRIEST", "DRUID" })[i % 3 + 1])
        asNpc()
        __units.target.isPlayer, __units.target.classFile = __SECRET_BOOL, __SECRET_NAME
        target("Veil")
        __flushTimers()
    end
    setTag("classIcon", false); setTag("classIcon", true)
    UIParent._h = 1080; UIParent._w = 1080 * 16 / 9
    __fireEvent("UI_SCALE_CHANGED")
    eq(#__all, frames, "no frame, texture or font string after the first build")
    eq(__textures, textures)
    W.clean(); noFails()
end

function T.without_class_icon_coords_the_badge_draws_nothing_and_nothing_throws()
    local W = world({ beforeLoad = function() CLASS_ICON_TCOORDS = nil end })
    asPlayer("MAGE")
    noBadge("no CLASS_ICON_TCOORDS on this client")
    W.clean(); noFails()
end

function T.without_unit_is_player_the_badge_draws_nothing_and_nothing_throws()
    local W = world({ beforeLoad = function() UnitIsPlayer = nil end })
    asPlayer("MAGE")
    noBadge("no UnitIsPlayer")
    W.clean(); noFails()
end

function T.without_unit_class_the_badge_draws_nothing_and_nothing_throws()
    local W = world({ beforeLoad = function() UnitClass = nil end })
    asPlayer("MAGE")
    noBadge("no UnitClass")
    W.clean(); noFails()
end

function T.with_the_gunsight_off_no_class_badge_is_built()
    local W = world({ db = { gunsight = { enabled = false } } })
    eq(FS.GunsightTags.classBadge, nil)
    eq(#__degrades, 0)
    noFails()
end

function T.the_target_piece_off_hides_the_class_badge_with_the_box()
    local W = world()
    asPlayer("WARLOCK")
    eq(badge():IsVisible(), true)
    W.Gun.SetPiece("tgt", false, true)
    eq(badge():IsVisible(), false, "the badge is under the box frame")
    W.Gun.SetPiece("tgt", true, true)
    eq(badge():IsVisible(), true)
    FS.Config.Set("gunsight.enabled", false)
    eq(badge():IsVisible(), false, "and under the Gunsight root")
    W.clean(); noFails()
end

__checks = T
"""



def static_checks() -> list[tuple[str, str | None]]:
    out: list[tuple[str, str | None]] = []
    toc = [ln.strip() for ln in TOC.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    try:
        t, g, m = (toc.index(n) for n in ("Modules/CombatHud/GunsightTape.lua", "Modules/CombatHud/GunsightTags.lua",
                                          "Modules/CombatHud/GunsightMyBuffs.lua"))
        b = toc.index("Modules/CombatHud/GunsightBoxes.lua")
        out.append(("toc_order", None if b < t < g < m else
                    f"GunsightTags.lua loads after GunsightBoxes.lua and GunsightTape.lua (it reads their boxes): {b}, {t}, {g}"))
    except ValueError as e:
        out.append(("toc_order", f"{e}"))
    src = TAGS.read_text(encoding="utf-8") if TAGS.exists() else ""
    code = "\n".join(ln.split("--", 1)[0] for ln in src.splitlines())
    out.append(("tags_install_no_onupdate", None if "OnUpdate" not in code else "GunsightTags.lua must not run an OnUpdate"))
    out.append(("tags_use_no_secure_snippet", None if not re.search(r"SetAttribute\(\s*[\"']_on", code) and "WrapScript" not in code and
                "SecureHandler" not in code else "secure snippets do not run on this client; set attributes from plain Lua"))
    strings = re.findall(r'"([^"\n]*)"', code)
    out.append(("tags_menu_never_propagates_every_click",
                None if "SetPropagateMouseClicks" not in code else
                "SetPropagateMouseClicks passes the right click on too; the target menu button uses SetPassThroughButtons for the others"))
    out.append(("tags_player_text_never_says_tape", None if not any("tape" in s.lower() for s in strings) else
                "player text says cast bar, never tape"))
    out.append(("tags_never_see_the_interruptible_flag",
                None if not re.search(r"notInterruptible|SetAlphaFromBoolean|UnitCastingInfo|UnitChannelInfo|notInt", code) else
                "the interruptible flag may be secret; the tags take their tone from GunsightBoxes.NewChrome and never touch it"))
    out.append(("tags_have_no_em_dash", None if "—" not in src else "no em dashes"))
    out.append(("tags_never_branch_on_a_unit_value_directly",
                None if not re.search(r"\bif\s+(not\s+)?(name|level|class|classification)\s+(then|and|or)\b", code) else
                "a unit value must not be truth tested (it may be secret)"))
    return out


def texture_exists(path: str) -> bool:
    """A WoW texture path ("Interface\\AddOns\\forever-stuwave\\Media\\Textures\\x.tga") names a real file in the addon (case sensitive here)."""
    prefix = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
    if not isinstance(path, str) or not path.startswith(prefix):
        return False
    name = path[len(prefix):]
    return "\\" not in name and name in os.listdir(ADDON / "Media" / "Textures")


def run_case(name: str, mu: dict, mb: dict, mt: dict) -> str | None:
    lua = LuaRuntime(unpack_returned_tuples=True, register_eval=False)
    lua.execute(CHEV.MOCK)
    lua.execute(CB.MOCK)
    theme_src = (ADDON / "Core/Theme.lua").read_text(encoding="utf-8")
    consts = [CHEV._extract_theme_constant(theme_src, n) for n in
              TH.THEME_CONSTANTS + ("COLOR_CARET_HEALTH", "COLOR_HEAL", "COLOR_GOLD", "COLOR_SILVER", "COLOR_RED", "FLAT_TEXTURE",
                                  "LEVEL_CROWN_TEXTURE", "LEVEL_STAR_TEXTURE", "LEVEL_CROWN_STAR_TEXTURE", "LEVEL_SKULL_TEXTURE",
                                  "RETICLE_RING_TEXTURE")]
    lua.eval("__load_theme_constants")(lua.table_from(consts))
    lua.execute(CB.WIRE)
    lua.execute(TH.MOCK)
    lua.execute(TH.GS.theme_has_target_lua())
    lua.execute(BH.EXTRA_MOCK)
    lua.execute(TAGS_MOCK)
    lua.eval("__loadChevron")("Core/ChevronCastBar.lua", (ADDON / "Core/ChevronCastBar.lua").read_text(encoding="utf-8"))
    g = lua.globals()
    g.__fileExists = texture_exists
    g.__castSrc = TH.CASTBARS.read_text(encoding="utf-8")
    g.__layoutSrc = TH.LAYOUT.read_text(encoding="utf-8")
    g.__configSrc = TH.CONFIG.read_text(encoding="utf-8")
    g.__gunsightSrc = TH.GUNSIGHT.read_text(encoding="utf-8")
    g.__tapeSrc = TH.TAPE.read_text(encoding="utf-8")
    g.__boxSrc = BH.BOXES.read_text(encoding="utf-8")
    g.__fullNameSrc = full_name_source()
    g.__tagsSrc = TAGS.read_text(encoding="utf-8") if TAGS.exists() else "error('GunsightTags.lua is missing')"
    lua.execute("MU = " + TH.lua_value(mu))
    lua.execute("MB = " + TH.lua_value(mb))
    lua.execute("MT = " + TH.lua_value(mt))
    try:
        lua.execute(checks_source())
        lua.eval("__checks")[name]()
    except LuaError as e:
        return str(e)
    return None


def full_name_source() -> str:
    """The real FS.GetFullUnitName block of UnitFrames.lua (the shared resolver), cut out so the tags run against it."""
    text = (ADDON / "Modules/UnitFrames/UnitFrames.lua").read_text(encoding="utf-8")
    m = _m(r"(?s)local function GetFullUnitName\(unit\)\n.*?\nend\nFS\.GetFullUnitName = GetFullUnitName\n", text,
           "the GetFullUnitName resolver in UnitFrames.lua")
    return m.group(0)


def checks_source() -> str:
    prefix = TH.CHECKS.split("-- ---- constants", 1)[0]
    needle = '__load("Modules/CombatHud/GunsightTape.lua", __tapeSrc)'
    if needle not in prefix:
        sys.exit("gunsighttape-harness.py changed shape: its world() no longer loads GunsightTape.lua the way this harness patches")
    patched = prefix.replace(
        needle,
        '__load("Modules/CombatHud/GunsightBoxes.lua", __boxSrc)\n    ' + needle +
        '\n    __load("Modules/CombatHud/GunsightTags.lua", __tagsSrc)')
    return patched + CHECKS_BODY


def main() -> int:
    mu, mb, mt = TH.mockup_tape(), BH.mockup_boxes(), mockup_tags()
    lua = LuaRuntime(unpack_returned_tuples=True, register_eval=False)
    lua.execute(checks_source().replace("__checks = T", "__names = T"))
    names = sorted(k for k in lua.eval("__names").keys())
    failed = 0
    total = 0
    for name, problem in static_checks():
        total += 1
        if problem:
            failed += 1
            print(f"FAIL  {name}: {problem}")
        else:
            print(f"ok    {name}")
    for name in names:
        total += 1
        err = run_case(name, mu, mb, mt)
        if err:
            failed += 1
            print(f"FAIL  {name}: {err}")
        else:
            print(f"ok    {name}")
    print(f"\n{total - failed}/{total} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
