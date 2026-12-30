#!/usr/bin/env python3
"""Harness for Modules/CombatHud/WarlockExecute.lua, the Warlock execute alert.

Loads the real module over a mock client and drives both looks and both stages, the talent gate, the secret rules (the target's
health is a value that raises on any comparison or arithmetic), the switches, the drain, the samples, the layout piece and the
absence of an OnUpdate at rest. Also checks that the module's atlas cells match the generator and that the generator writes the
committed atlas byte for byte.

    uv run python tools/warlockexecute-harness.py              the checks
    uv run python tools/warlockexecute-harness.py --png PATH   draws both looks in both stages (needs Pillow)
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from lupa.luajit21 import LuaError, LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
ADDON = HERE.parent / "forever-stuwave"
MODULE = Path(os.environ.get("WARLOCKEXECUTE_LUA", ADDON / "Modules/CombatHud/WarlockExecute.lua")).read_text()
MEDIA = ADDON / "Media/Textures"

MOCK = r"""
local rawtype = type
local function Deny() error("a secret value was used", 2) end
SECRET = setmetatable({}, { __lt = Deny, __le = Deny, __add = Deny, __sub = Deny, __mul = Deny, __div = Deny, __mod = Deny,
    __unm = Deny, __concat = Deny, __len = Deny, __index = Deny, __call = Deny })
-- the client's secret number answers "number" to type()
function type(v) if rawequal(v, SECRET) then return "number" end return rawtype(v) end

local Obj = {}
Obj.__index = function(t, k)
    local v = rawget(Obj, k)
    if v ~= nil then return v end
    if rawtype(k) == "string" and k:match("^%u") then return function() end end
end
__objects = {}
function New(kind, parent)
    local o = setmetatable({ kind = kind, parent = parent, shown = true, alpha = 1, n = 0, points = {} }, Obj)
    for i = 1, 3 do o.points[i] = {} end
    __objects[#__objects + 1] = o
    return o
end
function Obj:SetPoint(p, rel, rp, x, y)
    if not rel then rel, rp, x, y = self.parent, p, 0, 0 end
    local at
    for i = 1, self.n do if self.points[i].p == p then at = self.points[i] end end
    if not at then self.n = self.n + 1; at = self.points[self.n] end
    at.p, at.rel, at.rp, at.x, at.y = p, rel, rp, x or 0, y or 0
end
function Obj:ClearAllPoints() self.n = 0 end
function Obj:SetAllPoints(rel) self:ClearAllPoints(); self:SetPoint("TOPLEFT", rel, "TOPLEFT", 0, 0)
    self:SetPoint("BOTTOMRIGHT", rel, "BOTTOMRIGHT", 0, 0) end
function Obj:SetSize(w, h) self.w, self.h = w, h end
function Obj:SetWidth(w) self.w = w end
function Obj:GetWidth() return self.w or 0 end
function Obj:GetHeight() return self.h or 0 end
function Obj:Show() self.shown = true end
function Obj:Hide() self.shown = false end
function Obj:SetShown(v) self.shown = v and true or false end
function Obj:IsShown() return self.shown end
function Obj:SetAlpha(a) self.alpha = a end
function Obj:GetAlpha() return self.alpha end
function Obj:SetScript(n, fn) self.scripts = self.scripts or {}; self.scripts[n] = fn end
function Obj:GetScript(n) return self.scripts and self.scripts[n] end
function Obj:RegisterEvent(e) self.events = self.events or {}; self.events[e] = true end
function Obj:UnregisterAllEvents() self.events = {} end
function Obj:SetFrameStrata(s) self.strata = s end
function Obj:SetFrameLevel(n) self.level = n end
function Obj:EnableMouse(b) self.mouse = b end
function Obj:SetTexture(path, _, _, filter) self.path, self.filter = path, filter end
function Obj:SetTexCoord(l, r, t, b) self.l, self.r, self.t, self.b = l, r, t, b end
function Obj:SetColorTexture(r, g, b, a) self.path = nil; self.cr, self.cg, self.cb, self.ca = r, g, b, a or 1 end
function Obj:SetVertexColor(r, g, b, a) self.vr, self.vg, self.vb, self.va = r, g, b, a or 1 end
function Obj:SetBlendMode(m) self.blend = m end
function Obj:SetText(s) self.text = s end
function Obj:CreateTexture(_, layer, _, sub)
    local t = New("Texture", self); t.layer, t.sub = layer or "ARTWORK", sub or 0; return t
end
function Obj:CreateFontString(_, layer) local t = New("FontString", self); t.layer, t.sub = layer, 0; return t end

__frames = {}
UIParent = New("Frame"); UIParent.w, UIParent.h = 1920, 1080
function CreateFrame(_, name, parent)
    local f = New("Frame", parent); __frames[#__frames + 1] = f
    if name then f.name = name; _G[name] = f end
    return f
end

__now = 1000
function GetTime() return __now end
__class = "WARLOCK"
function UnitClass() return "Warlock", __class, 9 end
__target, __attack, __dead = false, true, false
function UnitExists() return __target end
function UnitCanAttack() return __attack end
function UnitIsDeadOrGhost() return __dead end
function UnitHealth() error("health must never be read") end
UnitHealthMax = UnitHealth
-- the engine: the curve over the health fraction, or a secret
__hp, __secretHp, __healthReads = 0.5, false, 0
function UnitHealthPercent(unit, predicted, curve)
    assert(unit == "target" and predicted == false and curve)
    __healthReads = __healthReads + 1
    if __secretHp then return SECRET end
    local p = curve.points
    if __hp <= p[1][1] then return p[1][2] end
    for i = 2, #p do
        if __hp <= p[i][1] then
            local a, b = p[i - 1], p[i]
            return a[2] + (b[2] - a[2]) * (__hp - a[1]) / (b[1] - a[1])
        end
    end
    return p[#p][2]
end
Enum = { LuaCurveType = { Linear = 0, Step = 1 } }
C_CurveUtil = { CreateCurve = function()
    local c = { points = {} }
    function c:SetType(t) self.type = t end
    function c:AddPoint(x, y) self.points[#self.points + 1] = { x, y } end
    return c
end }
__combat = false
function InCombatLockdown() return __combat end
SOUNDKIT = { RAID_WARNING = 8959, TELL_MESSAGE = 3081 }
__sounds = 0
function PlaySound() __sounds = __sounds + 1 end

__known = true
__cfg, __cfgfn = {}, {}
__gun, __gunfn = true, {}
__edit, __editfn = false, {}
__pieces, __rescale, __subs, __logged = {}, {}, {}, {}
__module = true
local WHITE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
local function Slice(frame, path, color, layer, sub, inset)
    local t = frame:CreateTexture(nil, layer, nil, sub)
    t.path, t.slice = path, true
    local i = inset or 0
    t:SetPoint("TOPLEFT", frame, "TOPLEFT", i, -i)
    t:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -i, i)
    return t
end
FS = {
    IsSecret = function(v) return rawequal(v, SECRET) end,
    LogDegradeOnce = function(k, m) __logged[k] = m end,
    FrameHelpers = {
        IsKnownSpellId = function(id) assert(id == 440870); return __known end,
        RegisterEvent = function(f, e) f.events = f.events or {}; f.events[e] = true end,
        PixelsPerUnit = function() return __ppu or 1 end,
    },
    Theme = {
        AddCut2Texture = Slice,
        SLICE_CUT2_FILL_TEXTURE = WHITE .. "slice_cut2_fill.tga",
        SLICE_CUT2_OUTLINE_TEXTURE = WHITE .. "slice_cut2_outline.tga",
        SLICE_CUT2_GLOW_TEXTURE = WHITE .. "slice_cut2_glow.tga",
        SLICE_CUT2_GLOW_PAD = 4,
        COLOR_HUD_SCRIM = { 0.051, 0.024, 0.125 },
        ApplyMono = function(fs, size, color) fs.size, fs.color = size, color end,
    },
    Config = {
        defaults = {},
        RegisterDefault = function(k, v) FS.Config.defaults[k] = v end,
        Get = function(k) local v = __cfg[k]; if v == nil then return FS.Config.defaults[k] end return v end,
        Set = function(k, v) __cfg[k] = v; for _, fn in ipairs(__cfgfn[k] or {}) do fn() end end,
        OnChange = function(k, fn) __cfgfn[k] = __cfgfn[k] or {}; table.insert(__cfgfn[k], fn) end,
    },
    Gunsight = {
        IsActive = function() return __gun end,
        OnActiveChanged = function(fn) __gunfn[#__gunfn + 1] = fn end,
        OnReady = function() end,
    },
    Layout = { Scale = function() return __scale or 1 end, OnRescale = function(fn) __rescale[#__rescale + 1] = fn end },
    LayoutEdit = {
        IsEditing = function() return __edit end,
        OnEditChanged = function(fn) __editfn[#__editfn + 1] = fn end,
        RegisterPiece = function(def) __pieces[#__pieces + 1] = def end,
    },
    ModuleSwitch = { On = function() return __module end },
    Hud = { Subscribe = function(fn) __subs[#__subs + 1] = fn; fn({ procs = {} }) end },
}

function Load()
    assert(loadstring(MODULE_SRC, "@WarlockExecute.lua"))("forever-stuwave", FS)
    X = FS.WarlockExecute
    BOOT = __frames[#__frames]
end
function Login() BOOT.scripts.OnEvent(BOOT, "PLAYER_LOGIN") end
function Boot() Load(); Login() end
function Event(e)
    for _, f in ipairs(__frames) do
        if f.events and f.events[e] and f.scripts and f.scripts.OnEvent then f.scripts.OnEvent(f, e) end
    end
end
function Cfg(k, v) FS.Config.Set("gunsight.warlock.execute" .. (k ~= "" and "." .. k or ""), v) end
function Target(hp) __target, __hp = true, hp or 0.5; Event("PLAYER_TARGET_CHANGED") end
function Proc(v)
    if v == nil then v = true end
    for _, fn in ipairs(__subs) do fn({ procs = { { key = "other", active = true }, { key = "decimation", active = v } } }) end
end
function Driving() local d = X._driver(); return d ~= nil and d.scripts ~= nil and d.scripts.OnUpdate ~= nil end
function Tick(dt) __now = __now + dt; local d = X._driver(); local fn = d and d.scripts and d.scripts.OnUpdate
    if fn then fn(d, dt) end end
function TickFor(sec) for _ = 1, math.floor(sec * 30 + 0.5) do Tick(1 / 30 + 1e-6) end end
function Visible(o) while o do if not o.shown then return false end o = o.parent end return true end
function Range() local r = X._stages(); return r ~= nil and Visible(r) end
function Lit() local _, l = X._stages(); return l ~= nil and Visible(l) end
function RangeAlpha() return (X._stages()).alpha end
function Text(s) for _, o in ipairs(__objects) do if o.kind == "FontString" and o.text == s and Visible(o) then return true end end
    return false end
function Look(style) return X._looks[style or "bars"] end
function Count(list) local n = 0 for _, t in ipairs(list) do if t.shown then n = n + 1 end end return n end
"""

CASES: list[tuple[str, str]] = []


def case(name: str, body: str) -> None:
    CASES.append((name, body))


case("the_settings_have_the_stated_defaults", """
    Boot()
    local d = FS.Config.defaults
    assert(d["gunsight.warlock.execute"] == true and d["gunsight.warlock.execute.style"] == "bars")
    assert(d["gunsight.warlock.execute.range"] == true and d["gunsight.warlock.execute.sound"] == true)
    assert(d["gunsight.warlock.execute.motion"] == true)
    for _, name in ipairs(X.ORDER) do assert(#X.SETTINGS[name].tip > 0 and #X.SETTINGS[name].label > 0) end
""")

case("another_class_or_the_module_off_builds_nothing", """
    __class = "MAGE"
    Boot()
    assert(X._root() == nil and #__pieces == 0 and #__subs == 0 and #__editfn == 0)
    __class, __module = "WARLOCK", false
    Boot()
    assert(X._root() == nil and #__subs == 0)
""")

case("without_the_talent_nothing_shows_until_it_is_learned", """
    __known = false
    Boot()
    Target(0.2); Proc()
    assert(not Range() and not Lit() and not Driving() and __sounds == 0 and #__subs == 0)
    assert(__pieces[1].hiddenWhen() == true)
    __known = true
    Event("SPELLS_CHANGED")
    assert(#__subs == 1 and Range(), "learning it arms the alert")
""")

case("an_unreadable_talent_shows_nothing", """
    __known = SECRET
    Boot(); Target(0.2); Proc()
    assert(not Range() and not Lit() and __sounds == 0)
    FS.FrameHelpers.IsKnownSpellId = function() error("no spellbook") end
    Event("SPELLS_CHANGED")
    assert(not Range() and not Lit())
""")

case("the_curve_is_0_at_40_percent_and_1_at_35_and_0_when_dead", """
    Boot(); Target(0.35)
    for _, row in ipairs({ { 1, 0 }, { 0.5, 0 }, { 0.4, 0 }, { 0.375, 0.5 }, { 0.35, 1 }, { 0.1, 1 }, { 0, 0 } }) do
        __hp = row[1]; Event("UNIT_HEALTH")
        assert(math.abs(RangeAlpha() - row[2]) < 1e-6, row[1] .. " gave " .. RangeAlpha())
    end
""")

for style in ("bars", "8bit"):
    case(f"range_{style}_hands_a_secret_health_answer_to_setalpha_alone", f"""
    __secretHp = true
    Cfg("style", "{style}")
    Boot(); Target()
    assert(Range() and not Lit() and rawequal(RangeAlpha(), SECRET))
    assert(Driving())
    TickFor(2)
    Event("UNIT_HEALTH"); Event("UNIT_MAXHEALTH")
    assert(rawequal(RangeAlpha(), SECRET) and __sounds == 0, "silent")
    assert(next(__logged) == nil, "nothing failed")
    local v = Look("{style}").range
    if v.rings and v.rings[1] then for _, ring in ipairs(v.rings) do assert(ring.alpha == 0, "no rings in range") end end
    if v.pulse then assert(v.pulse.tex.alpha == 0) end
""")

case("no_target_a_friend_or_a_corpse_is_nothing_and_no_onupdate", """
    Boot()
    assert(not Range() and not Driving() and __healthReads == 0)
    __attack = false; Target(0.2)
    assert(not Range() and not Driving())
    __attack, __dead = true, true; Target(0.2)
    assert(not Range() and not Driving())
    __dead, __attack = false, SECRET; Target(0.2)
    assert(not Range() and not Driving())
    __attack = true; Target(0.2)
    assert(Range() and Driving())
    __target = false; Event("PLAYER_TARGET_CHANGED")
    assert(not Range() and not Driving())
""")

case("lit_bars_play_once_drain_over_10_seconds_and_go", """
    Boot(); Proc()
    assert(Lit() and not Range() and Driving() and __sounds == 1)
    assert(Text("SOUL FIRE") and Text("FREE AND FAST 10.0s"))
    local v = Look().lit
    TickFor(0.1)
    assert(v.rings[1].alpha > 0.5, "the ring pulse is running")
    assert(Count(v.specks) == 40, "fel fire")
    Proc()
    assert(__sounds == 1, "a repeated push does not sound again")
    TickFor(2.6)
    assert(v.rings[1].alpha == 0, "three pulses, then still")
    assert(math.abs(v.plate.drain.w - 178 * 0.73) < 2, v.plate.drain.w)
    assert(Text("FREE AND FAST 7.3s"), v.sub.text)
    TickFor(7.5)
    assert(not Lit() and not Driving(), "gone at the end of the drain")
    Proc()
    assert(not Lit() and __sounds == 1, "the same proc does not light twice")
    Proc(false); Proc()
    assert(Lit() and __sounds == 2)
    Proc(false)
    assert(not Lit() and not Driving(), "spent")
""")

case("lit_replaces_the_range_stage_and_hands_back_to_it", """
    Boot(); Target(0.2); Proc()
    assert(Lit() and not Range() and Text("SOUL FIRE") and not Text("EXECUTE"))
    TickFor(10.2)
    assert(Range() and not Lit() and Text("EXECUTE") and Text("SHADOW BOLT FOR DECIMATION") and Driving())
""")

case("lit_8bit_slams_in_with_its_title_and_drain_bar", """
    Cfg("style", "8bit")
    Boot(); Proc()
    assert(Lit() and __sounds == 1)
    local v = Look("8bit").lit
    assert(not v.title.tex.shown, "the word waits for the head")
    TickFor(0.3)
    assert(v.title.tex.shown and v.pulse.tex.alpha > 0 and Count({ v.sparks[1].tex }) == 1)
    TickFor(2)
    assert(v.pulse.tex.alpha == 0 and v.bar.hi.tex.shown and not v.titleAmber.tex.shown)
    local full = v.bar.hi.tex.w
    TickFor(6.4)
    assert(v.bar.hi.tex.w < full and v.titleAmber.tex.shown and not v.title.tex.shown, "amber for the last stretch")
    TickFor(1.5)
    assert(not Lit() and not Driving())
    assert(next(__logged) == nil)
""")

case("an_unreadable_or_missing_proc_shows_nothing", """
    Boot()
    Proc(SECRET)
    for _, fn in ipairs(__subs) do fn({ procs = { { key = SECRET, active = true } } }); fn({}); fn(nil) end
    Proc(1)
    assert(not Lit() and __sounds == 0 and next(__logged) == nil)
""")

case("the_master_switch_hides_both_stages", """
    Boot(); Target(0.2); Proc()
    Cfg("", false)
    assert(not Lit() and not Range() and not Driving())
    Proc(false); Proc()
    assert(__sounds == 1, "silent while off")
    Cfg("", true)
    assert(Lit())
""")

case("the_range_switch_leaves_only_soul_fire", """
    Cfg("range", false)
    Boot(); Target(0.2)
    assert(not Range() and not Driving() and __healthReads == 0)
    Proc()
    assert(Lit())
""")

case("the_sound_switch", """
    Cfg("sound", false)
    Boot(); Proc()
    assert(Lit() and __sounds == 0)
""")

for label, setup in (("the_motion_switch", 'Cfg("motion", false)'), ("reduced_motion", "ForeverSTUwaveDB = { reducedMotion = true }")):
    case(f"{label}_stills_the_bars", f"""
    {setup}
    Boot(); Target(0.2)
    assert(Range() and not Driving(), "a still warning needs no OnUpdate")
    assert(Count(Look().range.specks) == 0)
    Proc()
    assert(Lit() and Driving())
    TickFor(0.1)
    local v = Look().lit
    assert(Count(v.specks) == 0 and v.rings[1].alpha == 0)
    for _, g in ipairs(v.glyph) do assert(g.tex.alpha == 1) end
""")
    case(f"{label}_stills_the_8bit", f"""
    {setup}
    Cfg("style", "8bit")
    Boot(); Proc()
    TickFor(0.1)
    local v = Look("8bit").lit
    assert(v.title.tex.shown and v.pulse.tex.alpha == 0 and v.bar.hi.tex.shown)
    for i = 1, #v.embers do assert(not v.embers[i].tex.shown) end
    for i = 1, #v.sparks do assert(not v.sparks[i].tex.shown) end
""")

case("the_gunsight_off_hides_it", """
    Boot(); Target(0.2)
    __gun = false; for _, fn in ipairs(__gunfn) do fn(false) end
    assert(not Range() and not Driving())
    Proc()
    assert(not Lit() and __sounds == 0)
""")

case("a_client_without_curves_keeps_soul_fire_and_never_guesses_the_range", """
    C_CurveUtil = nil
    Boot(); Target(0.2)
    assert(not Range() and not Driving())
    Proc()
    assert(Lit())
""")

case("a_refused_curve_turns_the_range_off_once", """
    UnitHealthPercent = function() error("refused") end
    Boot(); Target(0.2)
    assert(RangeAlpha() == 0)
    Event("UNIT_HEALTH")
    assert(not Range() and not Driving() and __logged.warlockexecute_curve)
""")

case("switching_the_style_live_swaps_the_look", """
    Boot(); Proc()
    Cfg("style", "8bit")
    assert(Look("8bit").lit.frame.shown and not Look("bars").lit.frame.shown)
    Cfg("style", "bars")
    assert(Look("bars").lit.frame.shown and not Look("8bit").lit.frame.shown and Text("SOUL FIRE"))
""")

case("the_sample_loops_range_lit_gap_and_stops", """
    Boot()
    local P = X.Preview
    assert(P.Show() == true and P.IsShown() and P.Phase() == "range" and Range() and RangeAlpha() == 1)
    assert(P.Show() == false, "already up")
    TickFor(3.2); assert(P.Phase() == "lit" and Lit() and not Range())
    TickFor(10); assert(P.Phase() == "gap" and not Lit() and not Range())
    TickFor(0.8); assert(P.Phase() == "range" and Range())
    assert(__sounds == 0, "a sample is silent")
    P.Hide()
    assert(not P.IsShown() and not Range() and not Lit() and not Driving())
""")

case("a_sample_never_runs_in_a_fight", """
    Boot()
    __combat = true
    assert(X.Preview.Show() == false and not X.Preview.IsShown())
    __combat = false
    X.Preview.Show()
    Event("PLAYER_REGEN_DISABLED")
    assert(not X.Preview.IsShown() and not Driving() and not Lit() and not Range())
""")

case("the_layout_editor_shows_a_still_and_moves_it", """
    Boot()
    local piece = __pieces[1]
    assert(piece.id == "warlockexecute" and piece.page == "classmod" and piece.tab == "warlock"
        and piece.row == "gunsight.warlock.execute" and piece.hiddenWhen() == false)
    __edit = true; for _, fn in ipairs(__editfn) do fn(true) end
    assert(Lit() and not Driving() and __sounds == 0)
    local S = piece.provider
    local left, top, w, h = S.Rect()
    assert(w == 228 and h == 34 and left == 960 - 6 - 114 and top == 540 + 240 + 17, left .. " " .. top)
    local x, y = S.Offsets()
    assert(x == left + w - 1920 and y == top - 1080)
    assert(S.Move(x - 100, y - 50) == true)
    local l2, t2 = S.Rect()
    assert(math.abs(l2 - (left - 100)) < 1e-6 and math.abs(t2 - (top - 50)) < 1e-6)
    local root = X._root()
    assert(math.abs(root.points[1].x - (-106)) < 1e-6 and math.abs(root.points[1].y - 190) < 1e-6)
    S.Reset()
    assert(S.Rect() == left)
    __edit = false; for _, fn in ipairs(__editfn) do fn(false) end
    assert(not Lit() and not Driving())
""")

case("the_8bit_art_sits_on_whole_physical_pixels", """
    __scale, __ppu = 0.77, 1.2
    Cfg("style", "8bit")
    Boot(); Proc(); TickFor(2)
    local v = Look("8bit").lit
    local px = v.unit * 1.2
    assert(math.abs(px - math.floor(px + 0.5)) < 1e-6 and px >= 1, px)
    for _, p in ipairs(v.parts) do
        if p.tex.shown and p.tex.n > 0 then
            for _, n in ipairs({ p.tex.points[1].x, p.tex.points[1].y, p.tex.w, p.tex.h }) do
                assert(math.abs(n * 1.2 - math.floor(n * 1.2 + 0.5)) < 1e-6, n)
            end
            if p.tex.path then assert(p.tex.filter == "NEAREST") end
        end
    end
""")

case("a_tick_makes_no_garbage", """
    if jit then jit.off(); jit.flush() end
    for _, style in ipairs({ "bars", "8bit" }) do
        Cfg("style", style)
        if not X then Boot(); Target(0.2) end
        Proc(false); Proc(); TickFor(2.5)
        for _, stage in ipairs({ "lit", "range" }) do
            if stage == "range" then Proc(false); TickFor(3) end
            collectgarbage(); collectgarbage("stop")
            local before = collectgarbage("count")
            for _ = 1, 150 do Tick(1 / 30 + 1e-6) end
            local grew = (collectgarbage("count") - before) * 1024
            collectgarbage("restart")
            assert(grew < 2048, style .. " " .. stage .. " grew " .. grew .. " bytes")
        end
    end
""")


def run(body: str) -> str | None:
    rt = LuaRuntime(unpack_returned_tuples=False)
    rt.globals().MODULE_SRC = MODULE
    try:
        rt.execute(MOCK)
        rt.execute("local function main()\n" + body + "\nend\nreturn main()")
    except LuaError as exc:
        return str(exc)
    return None


def art_checks() -> list[str]:
    errs: list[str] = []
    sys.path.insert(0, str(HERE / "assets"))
    import generate_warlock_execute as gen
    rt = LuaRuntime(unpack_returned_tuples=False)
    rt.globals().MODULE_SRC = MODULE
    rt.execute(MOCK)
    rt.execute("Load()")
    art = rt.eval("X.ART")
    have = {k: tuple(int(v) for v in art[k].values()) for k in art}
    want = {k: tuple(v for v in row if v is not None) for k, row in gen.layout().items()}
    if have != want:
        errs.append(f"the module's atlas cells differ from the generator: {set(have.items()) ^ set(want.items())}")
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, FS_ASSET_OUTPUT_DIR=tmp)
        subprocess.run([sys.executable, str(HERE / "assets/generate_warlock_execute.py")], env=env, check=True,
                       capture_output=True)
        if (Path(tmp) / "warlock_execute.tga").read_bytes() != (MEDIA / "warlock_execute.tga").read_bytes():
            errs.append("the generator does not write the committed atlas")
    for word in ("COMBAT_LOG_EVENT_UNFILTERED", "SecureActionButton", "SecureHandler", "UnitHealth("):
        if any(word in line for line in MODULE.splitlines() if not line.lstrip().startswith("--")):
            errs.append(f"the module must not use {word}")
    if re.search(r"\b(bot|automation|macro|tape)\b", MODULE.lower()) or "\u2014" in MODULE:
        errs.append("forbidden wording in the module")
    return errs


# ----------------------------------------------------------------------------------------------------------------------
# --png: the mock's regions drawn with the real textures and font
# ----------------------------------------------------------------------------------------------------------------------
DRAW = r"""
local LAYERS = { BACKGROUND = 1, BORDER = 2, ARTWORK = 3, OVERLAY = 4 }
local FX = { LEFT = 0, TOPLEFT = 0, BOTTOMLEFT = 0, CENTER = 0.5, TOPRIGHT = 1, BOTTOMRIGHT = 1, RIGHT = 1 }
local FY = { BOTTOM = 0, BOTTOMLEFT = 0, BOTTOMRIGHT = 0, CENTER = 0.5, LEFT = 0.5, RIGHT = 0.5, TOPLEFT = 1, TOPRIGHT = 1 }
local Rect
local function Spot(o, i)
    local p = o.points[i]
    local l, b, w, h = Rect(p.rel)
    return l + w * FX[p.rp] + p.x, b + h * FY[p.rp] + p.y, p
end
function Rect(o)
    if o == UIParent then return 0, 0, o.w, o.h end
    if o.n == 0 then return Rect(o.parent) end
    local x, y, p = Spot(o, 1)
    local w, h = o.w, o.h
    if o.n >= 2 then
        local x2, y2, p2 = Spot(o, 2)
        if FX[p2.p] ~= FX[p.p] then w = (x2 - x) / (FX[p2.p] - FX[p.p]) end
        if FY[p2.p] ~= FY[p.p] then h = (y2 - y) / (FY[p2.p] - FY[p.p]) end
    end
    w, h = w or 0, h or (o.kind == "FontString" and o.size) or 0
    return x - w * FX[p.p], y - h * FY[p.p], w, h
end
local function Level(o) local n = 0 while o and o.kind ~= "Frame" do o = o.parent end while o do n = n + 1; o = o.parent end return n end
function Draw()
    local out = {}
    for i, o in ipairs(__objects) do
        local a, at = 1, o
        while at do a = a * (type(at.alpha) == "number" and at.alpha or 1); at = at.parent end
        if o.kind ~= "Frame" and Visible(o) and a > 0 and (o.path or o.cr or o.text) then
            local l, b, w, h = Rect(o)
            out[#out + 1] = { order = Level(o) * 100000 + LAYERS[o.layer] * 10000 + (o.sub + 8) * 500 + i / 10000,
                l = l, b = b, w = w, h = h, a = a, path = o.path, slice = o.slice, tl = o.l, tr = o.r, tt = o.t, tb = o.b,
                cr = o.cr, cg = o.cg, cb = o.cb, ca = o.ca, vr = o.vr, vg = o.vg, vb = o.vb, va = o.va, add = o.blend == "ADD",
                text = o.text, size = o.size, color = o.color }
        end
    end
    table.sort(out, function(x, y) return x.order < y.order end)
    return out
end
"""


def render(path: str) -> None:
    from PIL import Image, ImageChops, ImageDraw, ImageFont

    zoom = 3
    pw, ph = 440, 380
    shots = [("Bars, range", "bars", "range", 1.2), ("Bars, lit (0.2 s, ring pulse)", "bars", "lit", 0.2),
             ("Bars, lit (2.7 s)", "bars", "lit", 2.7), ("8-bit, range", "8bit", "range", 1.4),
             ("8-bit, lit (0.35 s)", "8bit", "lit", 0.35), ("8-bit, lit (2.7 s)", "8bit", "lit", 2.7)]
    sheet = Image.new("RGBA", (pw * zoom * 3, ph * zoom * 2), (0, 0, 0, 255))
    font = str(ADDON / "Media/Fonts/MononokiNerdFontMono-Bold.ttf")
    for n, (label, style, stage, secs) in enumerate(shots):
        rt = LuaRuntime(unpack_returned_tuples=False)
        rt.globals().MODULE_SRC = MODULE
        rt.execute(MOCK)
        rt.execute(DRAW)
        rt.execute(f'__now = 1000; Boot(); Cfg("style", "{style}")')
        rt.execute("Target(0.2)" if stage == "range" else "Proc()")
        rt.execute(f"TickFor({secs})")
        items = rt.eval("Draw()")
        # the game world stand-in: a dark ground, so glows and translucent pieces read as they would
        panel = Image.new("RGBA", (pw * zoom, ph * zoom), (38, 42, 52, 255))
        cx, cy = 960 - 6, 540 + 240
        for i in range(1, len(items) + 1):
            it = items[i]
            x = round((it.l - cx + pw / 2) * zoom)
            y = round((cy + ph / 2 - (it.b + it.h)) * zoom)
            w, h = max(1, round(it.w * zoom)), max(1, round(it.h * zoom))
            if it.text:
                f = ImageFont.truetype(font, it.size * zoom)
                c = it.color
                fill = tuple(int(255 * c[k]) for k in (1, 2, 3)) + (int(255 * it.a),)
                layer = Image.new("RGBA", panel.size, (0, 0, 0, 0))
                ImageDraw.Draw(layer).text((x, y + h // 2), it.text, font=f, fill=fill, anchor="lm")
                panel.alpha_composite(layer)
                continue
            if it.path:
                src = Image.open(MEDIA / it.path.split("\\")[-1]).convert("RGBA")
                if it.slice:
                    img = nine_slice(src, 6 if "glow" not in it.path else 10, it.w, it.h, zoom)
                else:
                    sw, sh = src.size
                    img = src.crop((round(it.tl * sw), round(it.tt * sh), round(it.tr * sw), round(it.tb * sh)))
                    img = img.resize((w, h), Image.NEAREST)
                if it.vr is not None:
                    tint = Image.new("RGBA", img.size, tuple(int(255 * v) for v in (it.vr, it.vg, it.vb, it.va)))
                    img = ImageChops.multiply(img, tint)
            else:
                img = Image.new("RGBA", (w, h), tuple(int(255 * v) for v in (it.cr, it.cg, it.cb, it.ca)))
            if it.a < 1:
                img.putalpha(img.getchannel("A").point(lambda v, a=it.a: int(v * a)))
            layer = Image.new("RGBA", panel.size, (0, 0, 0, 0))
            layer.paste(img, (x, y))
            if it["add"]:
                lit = Image.new("RGB", panel.size, (0, 0, 0))
                lit.paste(layer.convert("RGB"), mask=layer.getchannel("A"))
                panel = ImageChops.add(panel.convert("RGB"), lit).convert("RGBA")
            else:
                panel.alpha_composite(layer)
        ImageDraw.Draw(panel).text((10, 8), label, font=ImageFont.truetype(font, 26), fill=(243, 251, 255, 255))
        sheet.paste(panel, ((n % 3) * pw * zoom, (n // 3) * ph * zoom))
    sheet.convert("RGB").save(path)
    print(f"wrote {path}")


def nine_slice(src, margin, w, h, zoom):
    """The client's nine slice: corners `margin` units square from `margin` texels, the edges and middle stretched."""
    from PIL import Image

    sw, sh = src.size
    out = Image.new("RGBA", (round(w * zoom), round(h * zoom)), (0, 0, 0, 0))
    xs, ys = (0, margin, sw - margin, sw), (0, margin, sh - margin, sh)
    xd = (0, margin * zoom, out.width - margin * zoom, out.width)
    yd = (0, margin * zoom, out.height - margin * zoom, out.height)
    for i in range(3):
        for j in range(3):
            if xd[i + 1] > xd[i] and yd[j + 1] > yd[j]:
                piece = src.crop((xs[i], ys[j], xs[i + 1], ys[j + 1]))
                out.paste(piece.resize((xd[i + 1] - xd[i], yd[j + 1] - yd[j]), Image.BILINEAR), (xd[i], yd[j]))
    return out


def main() -> int:
    if len(sys.argv) > 2 and sys.argv[1] == "--png":
        render(sys.argv[2])
        return 0
    failures = 0
    for name, body in CASES:
        err = run(body)
        print(f"ok    {name}" if err is None else f"FAIL  {name}: {err}")
        failures += err is not None
    errs = art_checks()
    for e in errs:
        print(f"FAIL  art: {e}")
    if not errs:
        print("ok    the_art_matches_and_the_module_is_clean")
    failures += len(errs)
    print(f"{len(CASES) + 1 - failures} passed, {failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
