#!/usr/bin/env python3
"""Runs the real FrameAuras.lua, TargetAuras.lua, FrameAurasEngine.lua, FrameCast.lua and the Style tab rows headless to pin
option groups 05 Auras and 06 Cast bar of the unit frames.

Pins:

  * defaults equal today: target and focus show debuffs and buffs below the frame at 24 px with the number timer, nine icons a
    line, today's caps; player and boss show nothing; the cast bar draws nothing of its own until a setting leaves today's;
  * geometry: place anchors, slot points, container extents, icons per line from the size, along the side from the height;
  * the Lua layer draws today's grid at the defaults, and follows place, size, rows, only mine, border by type, timer and show;
  * the in combat layer: containers per side with the right groups and filters, handed over on PLAYER_REGEN_DISABLED and back,
    a setting change in a fight waits for its end, a client without the template builds nothing and the Lua icons hold;
  * the cast bar: today's line left alone at the defaults, a secret spell name and secret flag pass only through setters, the fill
    comes from a duration object, the line gives way by alpha, the free block anchors above the frame;
  * the Style tab rows sit before Aggro, name registered keys and the settings travel with Copy style.

The frames, Theme, FrameHelpers and the AuraContainer are recording stubs. This is NOT the real client.

    python3 tools/frameauras-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaError, LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("bars_harness", HERE / "bars-harness.py")
BH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BH)
CWH = BH.CWH

U = BH.ADDON / "Modules/UnitFrames"
FILES = {
    "styles": U / "FrameStyles.lua", "options": U / "FrameOptions.lua", "auras": U / "FrameAuras.lua",
    "cast": U / "FrameCast.lua", "engine": U / "FrameAurasEngine.lua", "target": BH.ADDON / "Modules/Auras/TargetAuras.lua",
}

PRELUDE = r"""
local Obj = getmetatable(UIParent)
local ct = Obj.CreateTexture
Obj.CreateTexture = function(self, ...)
    local t = ct(self, ...)
    t.SetAlphaFromBoolean = function(s, b, a, c) s.boolCall = { b, a, c } end
    return t
end
local create = CreateFrame
function CreateFrame(kind, ...)
    local f = create(kind, ...)
    f.RegisterUnitEvent = function(self, e, u) self.events[e] = true; self.unitEvents = self.unitEvents or {}; self.unitEvents[e] = u end
    if kind == "AuraContainer" then
        f.groups = {}
        f.AddAuraGroup = function(self, name, filter, opts) self.groups[#self.groups + 1] = { name = name, filter = filter, opts = opts } end
        f.SetEnabled = function(self, v) self.enabledFlag = v end
        f.SetUnit = function(self, u) self.unitTok = u end
        f.SetFlowLayoutAnchorPoint = function(self, p) self.flowPoint = p end
        f.SetFlowLayoutGrowthDirection = function(self, h, v) self.flowH, self.flowV = h, v end
        f.SetFlowLayoutAxis = function(self, a) self.flowAxis = a end
        f.SetFlowLayoutMaximumLineSize = function(self, n) self.lineSize = n end
    end
    if kind == "StatusBar" then
        f.SetTimerDuration = function(self, d, i, dir) self.timerDur, self.timerDir = d, dir end
    end
    if kind == "Cooldown" then
        f.SetCooldown = function(self, s, d) self.cd = { s, d } end
    end
    return f
end
"""

SESSION = BH.SESSION.replace(
    '''if opts.noStyle ~= true then assert(load(src.extras, "@FrameExtras.lua"))("forever-stuwave", FS) end
    if opts.noUnit ~= true then assert(load(src.unit, "@UnitFrames.lua"))("forever-stuwave", FS) end''',
    '''if opts.noStyle ~= true then assert(load(src.extras, "@FrameExtras.lua"))("forever-stuwave", FS) end
    assert(load(src.styles, "@FrameStyles.lua"))("forever-stuwave", FS)
    assert(load(src.options, "@FrameOptions.lua"))("forever-stuwave", FS)
    assert(load(src.auras, "@FrameAuras.lua"))("forever-stuwave", FS)
    FS.Theme.DISPEL_COLORS = { Magic = { 0.25, 0.78, 0.92, 1 }, Curse = { 0.64, 0.2, 0.93, 1 } }
    FS.Theme.CutSizeIcon = function(s) return 4 end
    FS.AurasReadable = function() return not __combat end
    FS.OnAurasReadable = function(fn) __onReadable = fn end
    FS.FrameHelpers.SetAuraLabel = function(fs, text) fs.text = text; if fs.SetText then fs:SetText(text) end end
    FS.FrameHelpers.SetTipSpell = function() end
    FS.FrameHelpers.SeatAuraTile = function() end
    FS.FrameHelpers.ShowAuraTooltip = function() end
    FS.FrameHelpers.SafeRegisterUnitEvent = function(f, e, u) f:RegisterUnitEvent(e, u) end
    FS.FrameHelpers.BAR_LOOK_TILES = { chevron = "chev.tga", led = "led.tga" }
    FS.FrameHelpers.ReadAuraSlot = function(unit, index, filter)
        __filters[#__filters + 1] = filter
        local want = filter:find("HARMFUL") and true or false
        local mine = filter:find("|PLAYER") ~= nil
        local n = 0
        for _, a in ipairs(__auras[unit] or {}) do
            if a.harmful == want and (not mine or a.caster == "player") then
                n = n + 1
                if n == index then return a end
            end
        end
        return nil
    end
    GameTooltip = GameTooltip or CreateFrame("GameTooltip")
    if opts.noUnit ~= true then assert(load(src.unit, "@UnitFrames.lua"))("forever-stuwave", FS) end
    if opts.engine then FS.FrameExtras.Engine.Supported = function() return true end end
    assert(load(src.cast, "@FrameCast.lua"))("forever-stuwave", FS)
    assert(load(src.engine, "@FrameAurasEngine.lua"))("forever-stuwave", FS)
    assert(load(src.target, "@TargetAuras.lua"))("forever-stuwave", FS)''',
)
assert SESSION != BH.SESSION

CHECKS = r"""
local T = {}
local function eq(a, b, msg)
    if a ~= b then error((msg or "mismatch") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end
local function yes(v, msg) if not v then error(msg or "expected true", 2) end end
local function aura(harmful, caster, extra)
    local a = { harmful = harmful, name = "A", icon = 1, count = 0, duration = 10, expirationTime = 110, caster = caster, spellId = 5 }
    for k, v in pairs(extra or {}) do a[k] = v end
    return a
end
local function boot(opts)
    opts = opts or {}
    __filters = {}
    __auras = {}
    GetTime = function() return 100 end
    Enum = { StatusBarTimerDirection = { ElapsedTime = 0, RemainingTime = 1 }, StatusBarInterpolation = { Immediate = 0 } }
    _G.AuraContainerSortMethod = { Default = 0 }
    _G.AuraContainerSortDirection = { Normal = 0 }
    AnchorUtil = { FlowLayoutAxis = { Horizontal = 0, Vertical = 1 } }
    __session(__src, opts)
    return FS.FrameStyle, FS.FrameAuras, FS.TargetAuras
end
local function fill(unit, debuffs, buffs, caster)
    __exists[unit] = true
    local list = {}
    for i = 1, debuffs do list[#list + 1] = aura(true, i % 2 == 0 and "player" or "other") end
    for i = 1, buffs do list[#list + 1] = aura(false, "other") end
    __auras[unit] = list
end
local function shown(pool)
    local n = 0
    for _, b in ipairs(pool or {}) do if b.shown then n = n + 1 end end
    return n
end
local function pointOf(frame, point)
    for _, p in ipairs(frame.points) do if p.point == point then return p end end
end

function T.defaults_equal_what_the_frames_draw_today()
    local S, FA = boot()
    for _, k in ipairs({ "target", "focus" }) do
        for _, cat in ipairs({ "debuff", "buff" }) do
            local c = FA.Read(k, cat)
            eq(c.show, true, k); eq(c.place, "below"); eq(c.size, 24); eq(c.rows, 0); eq(c.mine, false); eq(c.timer, "number")
            eq(c.byType, false)
        end
        eq(FA.PerLine(k, "debuff"), 9, "nine icons a line on " .. k)
        eq(FA.MaxCount(k, "debuff"), 16); eq(FA.MaxCount(k, "buff"), 32)
    end
    for _, k in ipairs({ "player", "boss" }) do
        eq(FA.Read(k, "debuff").show, false, k); eq(FA.Read(k, "buff").show, false, k)
    end
    yes(not FS.Config.IsStored("bars.target.dbSize"), "a default frame saves no aura keys")
end

function T.geometry_places_and_extents()
    local S, FA = boot()
    local p, x, y = FA.SlotPoint("below", 10, 24, 4, 9)
    eq(p, "TOPLEFT"); eq(x, 28); eq(y, -28)
    p, x, y = FA.SlotPoint("above", 9, 24, 4, 9)
    eq(p, "BOTTOMLEFT"); eq(x, 0); eq(y, 28)
    p, x, y = FA.SlotPoint("right", 3, 24, 4, 2)
    eq(p, "TOPLEFT"); eq(x, 28); eq(y, -28)
    p, x, y = FA.SlotPoint("left", 2, 24, 4, 2)
    eq(p, "TOPRIGHT"); eq(x, -28); eq(y, 0)
    local w, h = FA.Extent("below", 0, 24, 4, 9); eq(w, 1); eq(h, 1)
    w, h = FA.Extent("below", 10, 24, 4, 9); eq(w, 252); eq(h, 56)
    w, h = FA.Extent("right", 5, 24, 4, 2); eq(w, 84); eq(h, 56)
    local a = FA.Anchors("below"); eq(#a, 2); eq(a[1][1], "TOPLEFT"); eq(a[1][2], "BOTTOMLEFT"); eq(a[1][4], -4)
    a = FA.Anchors("above"); eq(a[1][1], "BOTTOMLEFT"); eq(a[1][4], 4)
    a = FA.Anchors("left"); eq(#a, 1); eq(a[1][1], "TOPRIGHT"); eq(a[1][3], -4)
    S.Set("target", "dbSize", 32); eq(FA.PerLine("target", "debuff"), 7)
    S.Set("target", "dbSize", 20); eq(FA.PerLine("target", "debuff"), 11)
    S.Set("target", "dbPlace", "right"); S.Set("target", "dbSize", 24)
    eq(FA.PerLine("target", "debuff"), math.floor((S.FrameHeight("target") + 4) / 28), "along the side from the frame height")
    S.Set("target", "dbRows", 3); eq(FA.MaxCount("target", "debuff"), 3 * FA.PerLine("target", "debuff"))
end

function T.the_lua_layer_draws_todays_grid_at_the_defaults()
    local S, FA, TA = boot()
    fill("target", 12, 20)
    local d = TA.displays.target
    TA.Refresh(d)
    eq(shown(d.pools.debuff), 12); eq(shown(d.pools.buff), 20)
    local b = d.pools.debuff[10]
    local p = pointOf(b, "TOPLEFT")
    eq(p.x, 0); eq(p.y, -28, "the tenth debuff starts the second row")
    eq(b.w, 24)
    local c = pointOf(d.containers.debuff, "TOPLEFT")
    eq(c.relPoint, "BOTTOMLEFT"); eq(c.y, -4); eq(c.rel, FS.target.visual)
    eq(d.containers.debuff.h, 56, "two rows of debuffs")
    local bc = pointOf(d.containers.buff, "TOPLEFT")
    eq(bc.rel, d.containers.debuff, "buffs follow the debuffs"); eq(bc.y, -4)
    -- tint: my own debuffs wear the own colour, label shows seconds
    eq(d.pools.debuff[2].fsBaseColor[1], 1); eq(d.pools.debuff[2].fsBaseColor[2] > 0.3 and 0.302 or 0, 0.302)
    eq(d.pools.debuff[1].duration.text, "10s")
    -- caps: more than 16 debuffs stop at 16, buffs at 32
    fill("target", 30, 40); TA.Refresh(d)
    eq(shown(d.pools.debuff), 16); eq(shown(d.pools.buff), 32)
    -- focus keeps its nine a line although the frame is narrower
    fill("focus", 10, 0); TA.Refresh(TA.displays.focus)
    eq(pointOf(TA.displays.focus.pools.debuff[10], "TOPLEFT").y, -28)
    eq(shown(TA.displays.player and TA.displays.player.pools.debuff), 0)
end

function T.settings_move_size_and_filter_the_blocks()
    local S, FA, TA = boot()
    fill("target", 12, 5)
    local d = TA.displays.target
    TA.Refresh(d)
    S.Set("target", "dbPlace", "above")
    local c = pointOf(d.containers.debuff, "BOTTOMLEFT")
    eq(c.relPoint, "TOPLEFT"); eq(c.y, 4)
    eq(pointOf(d.pools.debuff[10], "BOTTOMLEFT").y, 28)
    eq(pointOf(d.containers.buff, "TOPLEFT").rel, FS.target.visual, "buffs stay below the frame, nothing to follow")
    S.Set("target", "bfPlace", "above")
    eq(pointOf(d.containers.buff, "BOTTOMLEFT").rel, d.containers.debuff, "buffs stack above the debuffs")
    S.Set("target", "dbSize", 32)
    eq(d.pools.debuff.size, 32); eq(d.pools.debuff[1].w, 32); eq(pointOf(d.pools.debuff[8], "BOTTOMLEFT").y, 36, "seven to a line")
    S.Set("target", "dbMine", true)
    eq(shown(d.pools.debuff), 6, "only the debuffs I cast"); eq(__filters[#__filters - 0] ~= nil, true)
    local sawMine = false
    for _, f in ipairs(__filters) do if f == "HARMFUL|PLAYER" then sawMine = true end end
    yes(sawMine, "the read asks for my own")
    S.Set("target", "dbMine", false)
    S.Set("target", "dbRows", 1)
    eq(shown(d.pools.debuff), 7, "one row of seven")
    S.Set("target", "dbShow", false)
    eq(shown(d.pools.debuff), 0); eq(d.containers.debuff.shown, false)
    S.Set("target", "bfTimer", "none"); eq(d.pools.buff[1].duration:GetText(), "")
    S.Set("target", "bfTimer", "sweep")
    yes(d.pools.buff[1].fsSweep and d.pools.buff[1].fsSweep.cd, "the sweep runs from plain times")
    eq(d.pools.buff[1].fsSweep.cd[1], 100, "start = expiry minus duration")
end

function T.border_by_type_and_the_other_frames()
    local S, FA, TA = boot()
    __exists.target = true
    __auras.target = { aura(true, "other", { dispelType = "Magic" }), aura(true, "player", { dispelType = "Curse" }), aura(true, "other") }
    S.Set("target", "dbType", true)
    local d = TA.displays.target
    TA.Refresh(d)
    eq(d.pools.debuff[1].fsBaseColor[1], 0.25, "magic border")
    eq(d.pools.debuff[2].fsBaseColor[1], 0.64, "curse beats the own pink")
    eq(d.pools.debuff[3].fsBaseColor[1], FS.Theme.COLOR_BORDER[1], "no type keeps the plain border")
    -- player and boss show nothing until switched on
    __exists.player = true; __auras.player = { aura(true, "other") }
    TA.Refresh(TA.displays.player); eq(shown(TA.displays.player.pools.debuff), 0)
    S.Set("player", "dbShow", true); eq(shown(TA.displays.player.pools.debuff), 1)
    yes(TA.displays.boss1 ~= nil and TA.displays.boss5 ~= nil, "a display per boss frame")
    __exists.boss2 = true; __auras.boss2 = { aura(false, "other"), aura(false, "other") }
    S.Set("boss", "bfShow", true)
    eq(shown(TA.displays.boss2.pools.buff), 2)
    eq(TA.displays.boss2.containers.buff.points[1].rel, FS.boss[2].visual)
end

function T.a_lockdown_read_keeps_what_is_drawn()
    local S, FA, TA = boot()
    fill("target", 3, 0)
    local d = TA.displays.target
    TA.Refresh(d); eq(shown(d.pools.debuff), 3)
    __combat = true
    __auras.target = {}
    TA.Refresh(d); eq(shown(d.pools.debuff), 3, "held in the fight")
    __combat = false
    TA.Refresh(d); eq(shown(d.pools.debuff), 0)
end

function T.the_engine_builds_one_container_per_side_with_the_right_groups()
    local S, FA, TA = boot({ engine = true })
    local d = TA.displays.target
    local E = FS.FrameAurasEngine
    local c = d.eng.below.container
    yes(c, "a container for the below side"); eq(#c.groups, 3, "own, other, buffs")
    eq(c.groups[1].filter, "HARMFUL|PLAYER"); eq(c.groups[2].filter, "HARMFUL|!PLAYER"); eq(c.groups[3].filter, "HELPFUL")
    eq(c.groups[1].opts.maxFrameCount, 16); eq(c.groups[3].opts.maxFrameCount, 32)
    eq(c.groups[1].opts.layout.elementWidth, 24)
    eq(c.flowPoint, "TOPLEFT"); eq(c.flowH, 1); eq(c.flowV, -1)
    eq(c.shown, false); eq(c.enabledFlag, false, "idle out of combat")
    eq(d.containers.debuff.alpha, 1)
    -- the fight hands over
    __combat = true; Fire("PLAYER_REGEN_DISABLED")
    eq(c.enabledFlag, true); eq(c.shown, true); eq(c.alpha, 1); eq(c.unitTok, "target")
    eq(d.containers.debuff.alpha, 0); eq(d.containers.buff.alpha, 0)
    __combat = false; Fire("PLAYER_REGEN_ENABLED")
    eq(c.enabledFlag, false); eq(c.shown, false); eq(d.containers.debuff.alpha, 1)
    -- no engine container for a frame that shows nothing
    eq(TA.displays.player.eng.below, nil)
end

function T.engine_settings_rebuild_out_of_combat_and_wait_in_a_fight()
    local S, FA, TA = boot({ engine = true })
    local d = TA.displays.target
    local first = d.eng.below.container
    S.Set("target", "dbMine", true)
    local c = d.eng.below.container
    yes(c ~= first, "a changed setting builds a new container"); eq(first.enabledFlag, false)
    eq(#c.groups, 2); eq(c.groups[1].filter, "HARMFUL|PLAYER")
    S.Set("target", "dbType", true)
    c = d.eng.below.container
    local types = {}
    for _, g in ipairs(c.groups) do types[#types + 1] = g.name end
    eq(#c.groups, 6, "four types, the rest, buffs")
    yes(c.groups[1].opts.candidateFilters.includeDispelTypes.Magic, "type filter")
    yes(c.groups[5].opts.candidateFilters.excludeDispelTypes.Curse, "the rest excludes the types")
    -- side blocks flow down a column
    S.Set("target", "dbPlace", "right")
    yes(d.eng.right, "a container for the right side"); eq(d.eng.right.container.flowAxis, 1)
    eq(d.eng.right.container.flowPoint, "TOPLEFT")
    S.Set("target", "dbPlace", "left")
    eq(d.eng.left.container.flowH, -1); eq(d.eng.left.container.flowPoint, "TOPRIGHT")
    -- a fight owes the change
    __combat = true; Fire("PLAYER_REGEN_DISABLED")
    local before = d.eng.left.container
    S.Set("target", "dbSize", 30)
    eq(d.eng.left.container, before, "nothing rebuilt in the fight")
    __combat = false; Fire("PLAYER_REGEN_ENABLED")
    yes(d.eng.left.container ~= before, "rebuilt when the fight ends")
    eq(d.eng.left.container.groups[1].opts.layout.elementWidth, 30)
end

function T.a_client_without_the_template_keeps_the_lua_icons()
    local S, FA, TA = boot()
    local d = TA.displays.target
    eq(d.eng, nil, "nothing built")
    __combat = true; Fire("PLAYER_REGEN_DISABLED")
    eq(d.containers.debuff.alpha, 1, "the held Lua icons stay up")
    __combat = false; Fire("PLAYER_REGEN_ENABLED")
end

function T.the_cast_bar_changes_nothing_at_the_defaults()
    local S = boot()
    local C = FS.FrameCast
    S.Set("target", "cast", true)
    eq(C.Custom("target"), false)
    UnitCastingInfo = function() return "Bolt", "Bolt", 1, 0, 1500, false, "g", false end
    __exists.target = true
    C.Refresh(FS.target)
    eq(FS.target.fsCast, nil, "no bar of ours is built")
    eq(FS.target.extras.cast.alpha, 1, "today's line keeps its alpha")
end

function T.a_secret_cast_reaches_only_setters_and_the_fill_comes_from_a_duration_object()
    local S = boot()
    local C = FS.FrameCast
    S.Set("target", "cast", true); S.Set("target", "castLook", "chevron"); S.Set("target", "castNoInt", "grey")
    S.Set("target", "castTimer", true); S.Set("target", "castIcon", true)
    yes(C.Custom("target"))
    __exists.target = true
    local dur = { GetRemainingDuration = function() return __SECRET end, GetTotalDuration = function() return 1.5 end }
    UnitCastingInfo = function() return __SECRET, __SECRET, __SECRET, __SECRET, __SECRET, false, "g", __SECRET end
    UnitChannelInfo = function() return nil end
    UnitCastingDuration = function() return dur end
    C.Refresh(FS.target)
    local w = FS.target.fsCast
    yes(w and w.root.shown, "the bar shows")
    eq(FS.target.extras.cast.alpha, 0, "the line gives way")
    eq(w.bar.timerDur, dur); eq(w.bar.timerDir, 0, "elapsed time for a cast")
    eq(w.name.text, tostring(__SECRET), "the secret name went to SetText only")
    yes(w.grey.boolCall and w.grey.boolCall[1] == __SECRET, "the secret flag went to SetAlphaFromBoolean")
    eq(w.bar:GetStatusBarTexture().texture, "chev.tga", "chevron look")
    -- a channel runs the other way, a stop hides it
    UnitCastingInfo = function() return nil end
    UnitChannelInfo = function() return "Drain", "Drain", 1, 0, 3000, false, false end
    UnitChannelDuration = function() return dur end
    C.Refresh(FS.target)
    eq(w.bar.timerDir, 1, "remaining time for a channel"); eq(w.grey.alpha, 0, "a plain false is not grey")
    UnitChannelInfo = function() return nil end
    C.Refresh(FS.target)
    eq(w.root.shown, false)
end

function T.plain_times_are_the_fallback_and_a_full_bar_the_last()
    local S = boot()
    local C = FS.FrameCast
    S.Set("target", "cast", true); S.Set("target", "castAttach", "free")
    __exists.target = true
    UnitChannelInfo = function() return nil end
    UnitCastingDuration = nil
    UnitCastingInfo = function() return "Bolt", "Bolt", 1, 99000, 101500, false, "g", true end
    C.Refresh(FS.target)
    local w = FS.target.fsCast
    eq(w.bar.min, 99000); eq(w.bar.max, 101500); eq(w.plain, true)
    UnitCastingInfo = function() return "Bolt", "Bolt", 1, __SECRET, __SECRET, false, "g", false end
    C.Refresh(FS.target)
    eq(w.bar.max, 1); eq(w.bar.value, 1); eq(w.plain, false)
end

function T.attach_places_the_bar()
    local S = boot()
    local C = FS.FrameCast
    S.Set("target", "cast", true); S.Set("target", "castAttach", "free"); S.Set("target", "castH", 20)
    __exists.target = true
    UnitCastingInfo = function() return "Bolt", "Bolt", 1, 0, 1500, false, "g", false end
    C.Refresh(FS.target)
    local w = FS.target.fsCast
    local p = pointOf(w.root, "BOTTOMLEFT")
    eq(p.rel, FS.target.visual); eq(p.relPoint, "TOPLEFT"); eq(w.bar.h, 20)
    S.Set("target", "castAttach", "line"); S.Set("target", "castLineH", 8)
    C.Refresh(FS.target)
    eq(pointOf(w.root, "TOPLEFT").relPoint, "BOTTOMLEFT"); eq(w.root.h, 8)
    S.Set("target", "castAttach", "name")
    C.Refresh(FS.target)
    eq(FS.target.name.alpha, 0, "the unit's name gives way while it casts"); yes(w.wash.shown, "the frame turns amber")
    UnitCastingInfo = function() return nil end; UnitChannelInfo = function() return nil end
    C.Refresh(FS.target)
    eq(FS.target.name.alpha, 1); eq(w.wash.shown, false)
    -- the free block moves in the layout editor
    S.Set("target", "castAttach", "free")
    local pieces = {}
    FS.LayoutEdit = { RegisterPiece = function(def) pieces[def.id] = def end }
    C.RegisterPieces()
    yes(pieces["ufcast.target"] and pieces["ufcast.focus"] and pieces["ufcast.boss"], "registered as pieces")
end

function T.boss_free_blocks_stack_from_one_handle()
    local S = boot()
    local C = FS.FrameCast
    S.Set("boss", "cast", true); S.Set("boss", "castAttach", "free")
    FS.Config.Set("ufcast.boss.x", -300); FS.Config.Set("ufcast.boss.y", -200)
    local pieces = {}
    FS.LayoutEdit = { RegisterPiece = function(def) pieces[def.id] = def end }
    C.RegisterPieces()
    local piece = pieces["ufcast.boss"]
    yes(piece, "boss piece")
    yes(piece.provider.Ready(), "ready without an active cast")
    eq(pieces["ufcast.target"].provider.Ready(), false, "target is not free")
    UnitChannelInfo = function() return nil end
    UnitCastingInfo = function() return "Bolt", "Bolt", 1, 0, 1500, false, "g", false end
    __exists.boss1 = true; __exists.boss2 = true
    C.Refresh(FS.boss[1]); C.Refresh(FS.boss[2])
    local one, two = FS.boss[1].fsCast, FS.boss[2].fsCast
    local a, b = pointOf(one.root, "TOPRIGHT"), pointOf(two.root, "TOPRIGHT")
    yes(a and b and b.y < a.y, "the second boss block sits below the first")
    eq(a.x, b.x, "same column")
end

function T.chevron_look_runs_the_real_cast_bar_engine_with_plain_times()
    local S = boot()
    local C = FS.FrameCast
    local log = {}
    FS.ChevronCastBar = { Create = function(parent, opts)
        local run = { frame = CreateFrame("Frame", nil, parent), channel = false }
        local busy = false
        function run:Layout(w, h) log[#log + 1] = "layout" end
        function run:StartCast(s, e, ch) busy = true; self.channel = ch; log[#log + 1] = "start:" .. s .. ":" .. e end
        function run:UpdateTimes(s, e) log[#log + 1] = "update" end
        function run:IsBusy() return busy end
        function run:Stop() busy = false; log[#log + 1] = "stop" end
        return run
    end }
    S.Set("target", "cast", true); S.Set("target", "castLook", "chevron")
    __exists.target = true
    UnitChannelInfo = function() return nil end
    UnitCastingInfo = function() return "Bolt", "Bolt", 1, 99000, 101500, false, "g", false end
    C.Refresh(FS.target)
    local w = FS.target.fsCast
    eq(w.bar.alpha, 0, "the tile fill gives way to the engine")
    yes(log[#log] == "start:99:101.5", "started with plain seconds, got " .. tostring(log[#log]))
    C.Refresh(FS.target)
    eq(log[#log], "update", "a running cast only updates its times")
    -- secret times take the tile fill and a duration object instead
    UnitCastingInfo = function() return "Bolt", "Bolt", 1, __SECRET, __SECRET, false, "g", false end
    UnitCastingDuration = function() return { } end
    C.Refresh(FS.target)
    eq(log[#log], "stop"); eq(w.bar.alpha, 1)
    UnitCastingInfo = function() return nil end
    C.Refresh(FS.target)
    eq(w.root.shown, false)
end

function T.the_style_preview_draws_sample_blocks_and_follows_settings_and_hover()
    local S = boot()
    local f = FS.UnitFrames.NewPreview(CreateFrame("Frame"), "target")
    local p = f.fsAuraPreview
    yes(p, "blocks built on the target preview")
    eq(p.cont.debuff.shown, true); eq(shown(p.btn.debuff), 4); eq(shown(p.btn.buff), 6)
    eq(pointOf(p.cont.debuff, "TOPLEFT").relPoint, "BOTTOMLEFT")
    -- a setting moves it
    S.Set("target", "dbPlace", "right"); S.Set("target", "dbSize", 30)
    f.Restyle()
    eq(pointOf(p.cont.debuff, "TOPLEFT").relPoint, "TOPRIGHT"); eq(p.btn.debuff[1].w, 30)
    -- the hovered switch shows at once without being stored
    S.Set("target", "bfShow", false)
    f.Restyle()
    eq(p.cont.buff.shown, false)
    S.override = { frame = "target", suffix = "bfShow", value = true }
    f.Restyle()
    S.override = nil
    eq(p.cont.buff.shown, true, "the override turns the sample on")
    yes(not S.Get("target", "bfShow"), "nothing stored")
    -- a frame with no aura blocks by default draws none
    local g = FS.UnitFrames.NewPreview(CreateFrame("Frame"), "player")
    eq(g.fsAuraPreview.cont.debuff.shown, false)
end

function T.rows_sit_before_aggro_and_travel_with_copy_style()
    local S = boot()
    local at, rows = {}, {}
    for i, sec in ipairs(FS.ConfigBars.SECTIONS) do
        at[sec.title] = i
        for _, row in ipairs(sec.rows) do if row.suffix then rows[row.suffix] = row end end
    end
    yes(at["Extras"] < at["Auras: debuffs"] and at["Auras: debuffs"] < at["Auras: buffs"] and at["Auras: buffs"] < at["Cast bar"]
        and at["Cast bar"] < at["Aggro"], "section order")
    for _, suffix in ipairs({ "dbShow", "dbPlace", "dbSize", "dbRows", "dbMine", "dbTimer", "dbType", "bfShow", "bfPlace", "bfSize",
        "bfRows", "bfMine", "bfTimer", "castAttach", "castLineH", "castH", "castLook", "castIcon", "castTimer", "castNoInt" }) do
        yes(rows[suffix], "row " .. suffix)
        yes(S.Default("target", suffix) ~= nil, "default " .. suffix)
        yes(rows[suffix].tip == nil or not rows[suffix].tip:find("\226\128\148"), "no em dash in " .. suffix)
    end
    eq(S.Default("player", "dbShow"), false)
    S.Set("target", "dbSize", 30); S.Set("target", "castLook", "led")
    FS.FrameOptions.Copy("target", "boss")
    eq(S.Get("boss", "dbSize"), 30); eq(S.Get("boss", "castLook"), "led")
    FS.FrameOptions.ResetFrame("boss")
    eq(S.Get("boss", "dbSize"), 24)
end

return T
"""


def boot():
    lua = LuaRuntime(unpack_returned_tuples=True, register_eval=False)
    lua.execute(CWH.MOCK)
    lua.execute(BH.PRELUDE)
    lua.execute(PRELUDE)
    lua.globals().__session = lua.eval(SESSION)
    src = BH.sources()
    for name, path in FILES.items():
        src[name] = path.read_text(encoding="utf-8")
    lua.globals().__src = CWH.to_lua(lua, src)
    lua.globals().__protoPet = CWH.to_lua(lua, BH.proto_pet_rows())
    lua.globals().__checks = lua.execute(CHECKS)
    return lua


def main() -> int:
    names = sorted(boot().eval("__checks").keys())
    failed = 0
    for name in names:
        try:
            lua = boot()
            lua.eval("__checks")[name]()
            leaked = list(lua.eval("__errors").values())
            if leaked:
                raise LuaError(f"errors were forwarded to the error handler: {leaked}")
            print(f"ok    {name}")
        except LuaError as err:
            failed += 1
            print(f"FAIL  {name}: {err}")
    print(f"{len(names) - failed}/{len(names)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
