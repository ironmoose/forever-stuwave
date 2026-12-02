#!/usr/bin/env python3
"""Runs the real GunsightAreas.lua (the two target side areas of the Gunsight HUD) headless against a mock WoW API.

GunsightAreas.lua owns the dot piece frame, the upper and lower area hosts under it, and the module
registry (FS.GunsightAreas.RegisterModule / AreaOf / OnAreaChanged) that the Target Debuffs and the
class modules plug into (the design mockup). The checks pin:

  * registration before and after the areas build, a module built once and lazily, the class spec
    chosen by the player's class token, a bad spec refused, a replaced spec retired;
  * the seam contract: build(host), seat(rect) with the area's image px rect (at build, on a move and
    on a rescale), onShow / onHide with the area name, AreaOf, OnAreaChanged;
  * assignment: a pick, a swap, a profile switch and a direct config write move modules between areas,
    Empty draws nothing, the dot piece off hides both areas, two areas that name one family show it once;
  * the "classSoon" fallback: shown in an area set to the Class Module only when the player's class has no class
    module, retired by a later registration, never shown for an unreadable class token;
  * the target gate: a Target Debuffs host follows FS.TargetTakesDots; a class module and the coming soon plate follow
    FS.HasTarget (hidden with no target, onHide / onShow fired on each edge, all legal in combat);
  * the class module's backing plate: one dark panel per area host in the party frame box recipe (Theme.AddRoundedFill
    at chamfer 6 in COLOR_BG, Theme.SkinButton chamfer 6, glow 0.5, COLOR_POWER cyan, all on the plate frame itself),
    behind whatever the host holds, sized to the area rect plus a small pad, shown only while a real class module is
    in that area, its opacity the Config setting (0 hides it), applied live, in combat and on a profile switch.

The mock is the Gunsight harness mock plus SetParent, RegisterUnitEvent and the client's child frame level
rule (parent + 1). Theme is a stub that records AddRoundedFill and SkinButton (the plate is the one thing here that
draws), except for the cases that load the real Theme.lua to check the glow registration; FS.TargetTakesDots,
UnitClass are stubs; the real Layout.lua, Config.lua, Gunsight.lua are loaded.

    python3 tools/gunsightareas-harness.py

Exit 0 = every check passed. GUNSIGHTAREAS_LUA=<path> runs another file in place of GunsightAreas.lua.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaError, LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
ADDON = HERE.parent / "forever-stuwave"
AREAS = Path(os.environ.get("GUNSIGHTAREAS_LUA") or ADDON / "Modules/CombatHud/GunsightAreas.lua")
GUNSIGHT = ADDON / "Modules/CombatHud/Gunsight.lua"
LAYOUT = ADDON / "Core/Layout.lua"
CONFIG = ADDON / "Core/Config.lua"
TOC = ADDON / "forever-stuwave.toc"


def _load_gunsight_harness():
    spec = importlib.util.spec_from_file_location("gunsight_harness", HERE / "gunsight-harness.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GH = _load_gunsight_harness()

EXTRA_MOCK = r"""
local Frame = getmetatable(UIParent).__index
function Frame:SetParent(p)
    if self.parent then
        for i, c in ipairs(self.parent.children) do
            if c == self then table.remove(self.parent.children, i) break end
        end
    end
    self.parent = p
    if p then p.children[#p.children + 1] = self end
end
function Frame:RegisterUnitEvent(e) self.events[e] = true end
-- The client's GetRegions: the frame's textures and font strings (the mock keeps them in children beside the child frames).
function Frame:GetRegions()
    local list = {}
    for _, c in ipairs(self.children) do
        if c.kind == "Texture" or c.kind == "FontString" then list[#list + 1] = c end
    end
    return unpack(list)
end
-- The texture calls the real Theme.lua makes for a fill, a ring and a glow (the cases that load it); the plain mock
-- draws nothing, so each is recorded or ignored.
for _, name in ipairs({ "SetDrawLayer", "SetVertexColor", "SetBlendMode", "SetTexCoord", "SetTextureSliceMargins",
        "SetTextureSliceMode", "SetSnapToPixelGrid", "SetTexelSnappingBias", "SetHorizTile", "SetVertTile" }) do
    if not Frame[name] then Frame[name] = function() end end
end

-- The client gives a new child frame its parent's level + 1 (the mock leaves every frame at 1).
local plainCreateFrame = CreateFrame
function CreateFrame(kind, name, parent, template)
    local f = plainCreateFrame(kind, name, parent, template)
    f.level = ((parent or UIParent).level or 1) + 1
    return f
end

TARGET = true
CLASS = "WARLOCK"
function UnitClass() return CLASS == "WARLOCK" and "Warlock" or CLASS, CLASS end
"""

PRELUDE = r"""
-- A Theme with the colour tokens and the two party box helpers the plate uses (AddRoundedFill and SkinButton): FILLS and
-- SKINS record every call. PANELS records AddPanelChrome, which the plate no longer uses.
PANELS, FILLS, SKINS = {}, {}, {}
local function stubTheme(missing)
    FS.Theme = { COLOR_BG = { 0.102, 0.063, 0.145, 0.80 }, COLOR_BORDER = { 0.659, 0.333, 0.969, 1 },
        COLOR_POWER = { 0.133, 0.878, 1, 1 } }
    function FS.Theme.AddPanelChrome(frame, opts)
        local fill, glow, border = frame:CreateTexture(nil, "BACKGROUND"), frame:CreateTexture(nil, "BACKGROUND"),
            frame:CreateTexture(nil, "BORDER")
        PANELS[#PANELS + 1] = { frame = frame, opts = opts, fill = fill, glow = glow, border = border }
        return fill, glow, border
    end
    function FS.Theme.AddRoundedFill(frame, color, chamfer)
        FILLS[#FILLS + 1] = { frame = frame, color = color, chamfer = chamfer, tex = frame:CreateTexture(nil, "BACKGROUND") }
    end
    function FS.Theme.SkinButton(frame, opts)
        local glow, ring = frame:CreateTexture(nil, "OVERLAY"), frame:CreateTexture(nil, "OVERLAY")
        frame.fsSkin = { glow = glow, border = { ring = ring }, chamfer = opts and opts.chamfer }
        SKINS[#SKINS + 1] = { frame = frame, opts = opts, glow = glow, ring = ring }
        return frame.fsSkin
    end
    if missing then FS.Theme[missing] = nil end
end

local function boot(opts)
    opts = opts or {}
    SetScreen(opts.height or 1440)
    ForeverSTUwaveDB = opts.db or {}
    if opts.realTheme then
        loadAddonFile(THEME_SRC, "Core/Theme.lua")
    elseif not opts.noTheme then
        stubTheme(opts.missing)
    end
    function UnitGUID() return "Player-1-0001" end
    CLASS = opts.class or "WARLOCK"
    TARGET = true
    function FS.TargetTakesDots() return TARGET end
    function FS.HasTarget() return TARGET end
    loadAddonFile(LAYOUT_SRC, "Core/Layout.lua")
    loadAddonFile(CONFIG_SRC, "Core/Config.lua")
    loadAddonFile(GUNSIGHT_SRC, "Modules/CombatHud/Gunsight.lua")
    loadAddonFile(AREAS_SRC, "Modules/CombatHud/GunsightAreas.lua")
    if opts.before then opts.before() end
    fire("ADDON_LOADED", "forever-stuwave")
    if opts.beforeLogin then opts.beforeLogin() end
    fire("PLAYER_LOGIN")
    return FS.Gunsight, FS.GunsightAreas
end

-- A fake module: records every call the seam makes.
local function module(name)
    local m = { name = name, built = 0, seated = {}, shows = {}, hides = {} }
    m.spec = {
        build = function(host)
            m.built = m.built + 1
            m.host = host
            m.frame = CreateFrame("Frame", "Fake" .. name, host)
            return m.frame
        end,
        seat = function(rect) m.seated[#m.seated + 1] = { x = rect.x, y = rect.y, w = rect.w, h = rect.h } end,
        onShow = function(area) m.shows[#m.shows + 1] = area end,
        onHide = function(area) m.hides[#m.hides + 1] = area end,
    }
    return m
end
"""

CASES: list[tuple[str, str]] = []


def case(name: str):
    def deco(body: str):
        CASES.append((name, body))
        return body
    return deco


case("registered_before_the_build_gets_host_rect_and_onshow")(r"""
local dh = module("dh")
local Gs, Areas = boot({ before = function() FS.GunsightAreas.RegisterModule("debuffsH", dh.spec) end })
check(dh.built == 1, "build ran once, got " .. dh.built)
check(dh.host == Areas.Host("upper"), "build gets the upper host")
check(dh.frame:GetParent() == dh.host, "the module frame hangs off its host")
local r = dh.seated[1]
check(r and r.x == 1213 and r.y == 500 and r.w == 202 and r.h == 128, "seat rect is the upper area in image px")
check(table.concat(dh.shows, ",") == "upper", "onShow(upper), got " .. table.concat(dh.shows, ","))
check(Areas.AreaOf("debuffsH") == "upper", "AreaOf debuffsH")
check(Areas.AreaOf("debuffsV") == nil and Areas.AreaOf("class") == nil, "unregistered modules are nowhere")
check(dh.frame:IsShown(), "the module frame is shown")
""")

case("registered_after_the_build_works_the_same")(r"""
local Gs, Areas = boot()
local calls = 0
Areas.OnAreaChanged(function() calls = calls + 1 end)
local before = calls
local cl = module("cl")
cl.spec.classes = { "WARLOCK" }
check(Areas.RegisterModule("class", cl.spec) == true, "RegisterModule class")
check(cl.built == 1 and cl.host == Areas.Host("lower"), "class built into the lower host")
check(Areas.AreaOf("class") == "lower", "AreaOf class")
check(table.concat(cl.shows, ",") == "lower", "onShow(lower)")
check(calls == before + 1, "OnAreaChanged fired for the registration")
""")

case("the_class_spec_is_chosen_by_the_class_token")(r"""
local pal, wl = module("pal"), module("wl")
pal.spec.classes = { "PALADIN" }
wl.spec.classes = { "WARLOCK", "ROGUE" }
local Gs, Areas = boot({ class = "ROGUE", before = function()
    FS.GunsightAreas.RegisterModule("class", pal.spec)
    FS.GunsightAreas.RegisterModule("class", wl.spec)
end })
check(pal.built == 0, "the paladin class module is never built for a rogue")
check(wl.built == 1 and Areas.AreaOf("class") == "lower", "the rogue gets the module whose classes list it")
""")

case("a_class_with_no_spec_draws_nothing")(r"""
local pal = module("pal")
pal.spec.classes = { "PALADIN" }
local Gs, Areas = boot({ class = "MAGE", before = function() FS.GunsightAreas.RegisterModule("class", pal.spec) end })
check(pal.built == 0, "no build for another class")
check(Areas.AreaOf("class") == nil, "AreaOf class is nil for a mage")
check(not Areas.Host("lower"):IsShown(), "the lower host draws nothing")
""")

case("a_class_with_no_module_falls_back_to_the_coming_soon_plate")(r"""
local pal, soon = module("pal"), module("soon")
pal.spec.classes = { "PALADIN" }
local Gs, Areas = boot({ class = "MAGE", before = function()
    FS.GunsightAreas.RegisterModule("class", pal.spec)
    FS.GunsightAreas.RegisterModule("classSoon", soon.spec)
end })
check(Gs.GetArea("lower") == "class", "the lower area is set to the Class Module by default")
check(soon.built == 1 and soon.host == Areas.Host("lower"), "the plate is built into the lower host")
check(soon.frame:IsShown() and table.concat(soon.shows, ",") == "lower", "the plate is shown with onShow(lower)")
check(soon.seated[1] and soon.seated[1].y == 632, "the plate is seated with the lower rect")
check(pal.built == 0, "another class's module is never built")
check(Areas.AreaOf("class") == nil, "AreaOf class stays nil: no real class module is shown")
check(Areas.AreaOf("classSoon") == "lower", "AreaOf classSoon reports where the plate is")
check(Areas.Host("lower"):IsShown(), "the host is shown for the plate")
Gs.SetArea("upper", "class")
check(Areas.AreaOf("classSoon") == "upper" and soon.shows[#soon.shows] == "upper", "the plate follows the Class Module pick")
check(soon.hides[#soon.hides] == "lower", "and left the lower area")
""")

case("a_class_with_a_module_never_gets_the_plate")(r"""
local cl, soon = module("cl"), module("soon")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ class = "WARLOCK", before = function()
    FS.GunsightAreas.RegisterModule("classSoon", soon.spec)
    FS.GunsightAreas.RegisterModule("class", cl.spec)
end })
check(cl.built == 1 and Areas.AreaOf("class") == "lower", "the real module is shown")
check(soon.built == 0 and #soon.shows == 0 and Areas.AreaOf("classSoon") == nil, "the plate is never built or shown")
""")

case("the_plate_shows_only_while_an_area_is_set_to_the_class_module")(r"""
local soon = module("soon")
local Gs, Areas = boot({ class = "MAGE", before = function() FS.GunsightAreas.RegisterModule("classSoon", soon.spec) end })
check(Areas.AreaOf("classSoon") == "lower", "shown while the lower area is the Class Module")
Gs.SetArea("lower", "empty")
check(Areas.AreaOf("classSoon") == nil and not soon.frame:IsShown(), "an area set to Empty hides it")
check(soon.hides[#soon.hides] == "lower", "onHide(lower)")
Gs.SetArea("upper", "empty")
Gs.SetArea("lower", "debuffsH")
check(Areas.AreaOf("classSoon") == nil, "no plate while no area is the Class Module")
local before = #soon.shows
Gs.SetArea("lower", "class")
check(Areas.AreaOf("classSoon") == "lower" and #soon.shows == before + 1, "back when the pick returns")
Gs.SetPiece("dot", false, true)
check(Areas.AreaOf("classSoon") == nil and not soon.frame:IsShown(), "the dot piece off hides it")
""")

case("a_class_module_registered_later_retires_the_plate")(r"""
local soon, cl = module("soon"), module("cl")
cl.spec.classes = { "MAGE" }
local Gs, Areas = boot({ class = "MAGE", before = function() FS.GunsightAreas.RegisterModule("classSoon", soon.spec) end })
check(Areas.AreaOf("classSoon") == "lower", "the plate shows first")
Areas.RegisterModule("class", cl.spec)
check(Areas.AreaOf("class") == "lower" and cl.frame:IsShown(), "the new module takes the area")
check(Areas.AreaOf("classSoon") == nil and not soon.frame:IsShown(), "the plate is gone without any change to the plate")
check(soon.hides[#soon.hides] == "lower", "onHide(lower)")
""")

case("no_plate_when_the_class_cannot_be_read")(r"""
local soon = module("soon")
local Gs, Areas = boot({ class = nil, before = function()
    CLASS = nil
    FS.GunsightAreas.RegisterModule("classSoon", soon.spec)
end })
check(Areas.AreaOf("classSoon") == nil and soon.built == 0, "an unreadable class token draws nothing, not a wrong coming soon")
""")

case("bad_specs_are_refused")(r"""
local Gs, Areas = boot()
check(Areas.RegisterModule("bogus", module("x").spec) == false, "unknown id")
check(Areas.RegisterModule("debuffsH", {}) == false, "no build function")
check(Areas.RegisterModule("debuffsH", nil) == false, "no spec")
local noClasses = module("n")
check(Areas.RegisterModule("class", noClasses.spec) == false, "a class spec needs classes")
check(Areas.RegisterModule("class", { build = noClasses.spec.build, classes = {} }) == false, "an empty classes list")
check(Areas.AreaOf("debuffsH") == nil, "nothing was registered")
""")

case("a_throwing_build_draws_nothing_and_is_logged_once")(r"""
local n = 0
local Gs, Areas = boot()
Areas.RegisterModule("debuffsH", { build = function() n = n + 1 error("boom") end })
check(Areas.AreaOf("debuffsH") == nil, "a module that failed to build is not shown")
check(n == 1, "a failed build is not retried every refresh, ran " .. n)
local cl = module("cl")
cl.spec.classes = { "WARLOCK" }
Areas.RegisterModule("class", cl.spec)
check(Areas.AreaOf("class") == "lower", "another module still works")
local any = false
for k in pairs(DEGRADED) do any = true end
check(any, "the failure is logged")
""")

case("a_throwing_hook_does_not_break_the_areas")(r"""
local dh, cl = module("dh"), module("cl")
cl.spec.classes = { "WARLOCK" }
dh.spec.onShow = function() error("boom") end
local Gs, Areas = boot({ before = function()
    FS.GunsightAreas.RegisterModule("debuffsH", dh.spec)
    FS.GunsightAreas.RegisterModule("class", cl.spec)
end })
check(Areas.AreaOf("debuffsH") == "upper" and Areas.AreaOf("class") == "lower", "both still placed")
""")

case("the_dot_piece_owns_the_hosts_and_gates_both_areas")(r"""
local dh, cl = module("dh"), module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ before = function()
    FS.GunsightAreas.RegisterModule("debuffsH", dh.spec)
    FS.GunsightAreas.RegisterModule("class", cl.spec)
end })
local up, lo = Areas.Host("upper"), Areas.Host("lower")
check(up:GetParent() == lo:GetParent(), "both hosts share one parent: the dot piece frame")
local piece = up:GetParent()
check(piece:GetParent() == Gs.root, "the piece frame hangs off the Gunsight root")
check(piece:IsShown() and Gs.IsPieceOn("dot"), "the dot piece is on and shown")
Gs.SetPiece("dot", false, true)
check(not piece:IsShown(), "the piece off hides the frame that holds both areas")
check(Areas.AreaOf("debuffsH") == nil and Areas.AreaOf("class") == nil, "AreaOf is nil with the dot piece off")
check(dh.hides[#dh.hides] == "upper" and cl.hides[#cl.hides] == "lower", "onHide ran for both with their areas")
check(not dh.frame:IsShown() and not cl.frame:IsShown(), "the module frames are hidden")
Gs.SetPiece("dot", true, true)
check(piece:IsShown(), "the piece on shows the frame again")
check(Areas.AreaOf("debuffsH") == "upper" and Areas.AreaOf("class") == "lower", "AreaOf is back")
check(dh.shows[#dh.shows] == "upper" and cl.shows[#cl.shows] == "lower", "onShow ran again")
""")

case("the_dot_piece_is_the_target_side_master_switch_via_config")(r"""
local dh = module("dh")
local Gs, Areas = boot({ db = { }, before = function() FS.GunsightAreas.RegisterModule("debuffsH", dh.spec) end })
FS.Config.Set("gunsight.pieces.dot", false)
check(Areas.AreaOf("debuffsH") == nil, "a config write that turns the piece off hides the area")
FS.Config.Set("gunsight.pieces.dot", true)
check(Areas.AreaOf("debuffsH") == "upper", "and on shows it")
""")

case("a_pick_swaps_modules_between_the_areas")(r"""
local dh, cl = module("dh"), module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ before = function()
    FS.GunsightAreas.RegisterModule("debuffsH", dh.spec)
    FS.GunsightAreas.RegisterModule("class", cl.spec)
end })
local calls = 0
Areas.OnAreaChanged(function() calls = calls + 1 end)
local seatsDh, seatsCl = #dh.seated, #cl.seated
Gs.SetArea("upper", "class")
check(calls == 1, "one notification for a swap, got " .. calls)
check(Areas.AreaOf("class") == "upper" and Areas.AreaOf("debuffsH") == "lower", "modules swapped")
check(dh.hides[#dh.hides] == "upper" and dh.shows[#dh.shows] == "lower", "debuffs left upper and entered lower")
check(cl.hides[#cl.hides] == "lower" and cl.shows[#cl.shows] == "upper", "class left lower and entered upper")
local r = dh.seated[#dh.seated]
check(#dh.seated == seatsDh + 1 and r.y == 632, "debuffs seated once with the lower rect, y " .. tostring(r.y))
check(cl.seated[#cl.seated].y == 500, "class seated with the upper rect")
check(dh.frame:GetParent() == Areas.Host("lower") and cl.frame:GetParent() == Areas.Host("upper"), "frames moved to the other host")
check(dh.built == 1 and cl.built == 1, "a module is built once, however often it moves")
check(dh.frame:IsShown() and cl.frame:IsShown(), "both visible")
""")

case("empty_draws_nothing")(r"""
local dh, cl = module("dh"), module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ before = function()
    FS.GunsightAreas.RegisterModule("debuffsH", dh.spec)
    FS.GunsightAreas.RegisterModule("class", cl.spec)
end })
Gs.SetArea("lower", "empty")
check(Areas.AreaOf("class") == nil, "class is nowhere")
check(not cl.frame:IsShown() and not Areas.Host("lower"):IsShown(), "the empty area shows no frame")
check(cl.hides[#cl.hides] == "lower", "onHide(lower)")
Gs.SetArea("upper", "empty")
check(Areas.AreaOf("debuffsH") == nil and not Areas.Host("upper"):IsShown(), "both empty")
local shown = 0
for _, f in ipairs(FRAMES) do if f.shown and f.kind == "Frame" and f.name and f.name:find("^Fake") then shown = shown + 1 end end
check(shown == 0, "no module frame is shown")
""")

case("unbuilt_modules_are_not_built_until_assigned")(r"""
local dv = module("dv")
local Gs, Areas = boot({ before = function() FS.GunsightAreas.RegisterModule("debuffsV", dv.spec) end })
check(dv.built == 0, "debuffsV is not assigned, so it is not built")
Gs.SetArea("upper", "debuffsV")
check(dv.built == 1 and Areas.AreaOf("debuffsV") == "upper", "built when picked")
""")

case("a_profile_switch_moves_the_modules")(r"""
local dh, cl = module("dh"), module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ before = function()
    FS.GunsightAreas.RegisterModule("debuffsH", dh.spec)
    FS.GunsightAreas.RegisterModule("class", cl.spec)
end })
Gs.SetArea("upper", "class")
check(Areas.AreaOf("class") == "upper", "set up")
local calls = 0
Areas.OnAreaChanged(function() calls = calls + 1 end)
check(FS.Config.NewProfile("Other") == true, "NewProfile")
check(FS.Config.SetActiveProfile("Other") == true, "SetActiveProfile")
check(Areas.AreaOf("class") == "lower" and Areas.AreaOf("debuffsH") == "upper", "the other profile's defaults apply")
check(calls >= 1, "OnAreaChanged fired for the switch")
check(dh.frame:GetParent() == Areas.Host("upper") and cl.frame:GetParent() == Areas.Host("lower"), "frames follow")
""")

case("one_family_in_both_areas_shows_once_in_the_upper")(r"""
local cl = module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ before = function() FS.GunsightAreas.RegisterModule("class", cl.spec) end })
FS.Config.Set("gunsight.target.upper", "class")
check(Areas.AreaOf("class") == "upper", "the upper area wins")
check(cl.built == 1, "one frame, one build")
FS.Config.Set("gunsight.target.upper", "debuffsH")
FS.Config.Set("gunsight.target.lower", "debuffsV")
local dh, dv = module("dh"), module("dv")
Areas.RegisterModule("debuffsH", dh.spec)
Areas.RegisterModule("debuffsV", dv.spec)
check(Areas.AreaOf("debuffsH") == "upper" and Areas.AreaOf("debuffsV") == nil, "H and V are one family, the lower yields")
""")

case("rescale_reseats_the_hosts_and_the_shown_modules")(r"""
local dh, cl = module("dh"), module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ height = 1440, before = function()
    FS.GunsightAreas.RegisterModule("debuffsH", dh.spec)
    FS.GunsightAreas.RegisterModule("class", cl.spec)
end })
local up = Areas.Host("upper")
local l, b, w, h = rect(up)
near(w, 202 * 1.28, "upper host width at 1440"); near(h, 128 * 1.28, "upper host height at 1440")
local l2, b2, w2, h2 = rect(Gs.anchors.areaU)
near(l, l2, "host left matches the areaU anchor"); near(b + h, b2 + h2, "host top matches the areaU anchor")
local n = #dh.seated
SetScreen(1200)
fire("UI_SCALE_CHANGED")
local _, _, w3 = rect(up)
near(w3, 202 * 1.28 * 1200 / 1440, "upper host width at 1200")
local lowW = select(3, rect(Areas.Host("lower")))
near(lowW, 202 * 1.28 * 1200 / 1440, "lower host width at 1200")
check(#dh.seated == n + 1 and #cl.seated >= 2, "seat is called again on a rescale")
check(dh.seated[#dh.seated].w == 202, "the rect stays in image px")
""")

case("the_debuffs_host_and_the_class_host_both_follow_the_target_gate")(r"""
local dh, cl = module("dh"), module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ before = function()
    FS.GunsightAreas.RegisterModule("debuffsH", dh.spec)
    FS.GunsightAreas.RegisterModule("class", cl.spec)
end })
local up, lo = Areas.Host("upper"), Areas.Host("lower")
check(up:IsShown() and lo:IsShown(), "both hosts shown with a target")
local hidesBefore = #dh.hides
TARGET = false
fire("PLAYER_TARGET_CHANGED")
check(not up:IsShown(), "no attackable target hides the debuffs host")
check(not lo:IsShown(), "no target hides the class host too")
check(Areas.AreaOf("debuffsH") == "upper" and Areas.AreaOf("class") == "lower", "AreaOf ignores the gate")
check(#dh.hides == hidesBefore, "the debuffs gate is not onHide, so the Hud ledger keeps running")
TARGET = true
fire("PLAYER_TARGET_CHANGED")
check(up:IsShown() and lo:IsShown(), "a target brings both back")
TARGET = false
fire("UNIT_HEALTH", "target")
check(not up:IsShown(), "a unit event for the target re-reads the gate")
TARGET = true
fire("PLAYER_ENTERING_WORLD")
check(up:IsShown(), "entering the world re-reads the gate")
-- the gate follows the module, not the area: swap, and with a target both hosts show again wherever they sit
TARGET = true
fire("PLAYER_TARGET_CHANGED")
Gs.SetArea("upper", "class")
check(up:IsShown() and lo:IsShown() and Areas.AreaOf("class") == "upper", "after a swap both show with a target")
TARGET = false
fire("PLAYER_TARGET_CHANGED")
check(not up:IsShown() and not lo:IsShown(), "and both hide again with none")
""")

case("the_dot_piece_registers_with_the_gunsight")(r"""
local Gs, Areas = boot()
local found
for _, f in ipairs(FRAMES) do
    if f.name == "ForeverSTUwaveGunsightTargetSide" then found = f end
end
check(found and found:GetParent() == Gs.root, "the piece frame exists under the root")
check(Areas.Host("upper") ~= nil and Areas.Host("lower") ~= nil and Areas.Host("middle") == nil, "Host answers upper and lower only")
local ok = Gs.RegisterPiece("dot", { frame = found })
check(ok, "the dot key is a known piece")
""")

case("a_disabled_gunsight_builds_nothing")(r"""
local dh = module("dh")
local Gs, Areas = boot({ db = { gunsight = { enabled = false } },
    before = function() FS.GunsightAreas.RegisterModule("debuffsH", dh.spec) end })
check(Gs.IsEnabled() == false, "disabled")
check(dh.built == 0 and Areas.AreaOf("debuffsH") == nil, "nothing is built while disabled")
check(Areas.Host("upper") == nil, "no host frames")
""")

case("replacing_a_module_retires_the_old_one")(r"""
local a, b = module("a"), module("b")
local Gs, Areas = boot({ before = function() FS.GunsightAreas.RegisterModule("debuffsH", a.spec) end })
check(Areas.AreaOf("debuffsH") == "upper" and a.built == 1, "first registered")
Areas.RegisterModule("debuffsH", b.spec)
check(a.hides[#a.hides] == "upper" and not a.frame:IsShown(), "the old module is hidden")
check(b.built == 1 and b.shows[#b.shows] == "upper" and b.frame:IsShown(), "the new one takes the area")
""")

case("on_area_changed_callbacks_survive_a_throwing_listener")(r"""
local Gs, Areas = boot()
local got = 0
Areas.OnAreaChanged(function() error("boom") end)
Areas.OnAreaChanged(function() got = got + 1 end)
Gs.SetArea("upper", "empty")
check(got >= 1, "the second listener still runs")
""")


case("a_class_module_hides_with_no_target_and_follows_it_with_its_hooks")(r"""
-- the class area sits on the target side: no target hides the host AND the module (frame not visible), onHide stops its
-- OnUpdate and events; a target brings it back and onShow restarts them. Legal in combat (plain frames).
local cl = module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ before = function()
    TARGET = false                                  -- boot starts with a target; this login has none
    FS.GunsightAreas.RegisterModule("class", cl.spec)
end })
local lo = Areas.Host("lower")
check(cl.built == 1, "the module is built")
check(not lo:IsShown(), "no target at login: the class host is hidden")
check(not cl.frame:IsVisible(), "and the module frame is not visible")
check(#cl.shows == 0, "a module that never had a target never ran onShow, got " .. table.concat(cl.shows, ","))
check(Areas.AreaOf("class") == "lower", "AreaOf ignores the gate")
TARGET = true
fire("PLAYER_TARGET_CHANGED")
check(lo:IsShown() and cl.frame:IsVisible(), "a target shows host and module")
check(table.concat(cl.shows, ",") == "lower" and #cl.hides == 0, "onShow(lower) once on the first target")
fire("UNIT_HEALTH", "target")
check(#cl.shows == 1, "a unit event with the same target does not re-fire onShow")
TARGET = false
fire("PLAYER_TARGET_CHANGED")
check(not lo:IsShown() and not cl.frame:IsVisible(), "losing the target hides host and module")
check(table.concat(cl.hides, ",") == "lower", "onHide(lower) fired on the edge")
fire("UNIT_HEALTH", "target")
check(#cl.hides == 1, "a unit event with no target does not re-fire onHide")
-- same through the world and combat edges, and a move between areas while hidden
IN_COMBAT = true
TARGET = true
fire("PLAYER_TARGET_CHANGED")
check(lo:IsShown() and #cl.shows == 2, "target acquired in combat: shown, onShow again")
TARGET = false
fire("PLAYER_TARGET_CHANGED")
check(not lo:IsShown() and #cl.hides == 2, "target lost in combat: hidden, onHide again")
Gs.SetArea("upper", "class")
check(Areas.AreaOf("class") == "upper" and not Areas.Host("upper"):IsShown() and #cl.hides == 2 and #cl.shows == 2,
    "moved to the other area with no target: still hidden, no stray hooks")
TARGET = true
fire("PLAYER_TARGET_CHANGED")
check(Areas.Host("upper"):IsShown() and cl.shows[#cl.shows] == "upper", "a target shows it in its new area")
-- taking the module out of the area while it is up runs onHide once; while gated-hidden runs nothing more
Gs.SetArea("upper", "empty")
check(cl.hides[#cl.hides] == "upper" and #cl.hides == 3, "leaving the area while up fires onHide")
check(#BLOCKED == 0, "nothing protected was touched in combat: " .. table.concat(BLOCKED, ","))
IN_COMBAT = false
""")

case("a_class_module_taken_away_while_gated_hidden_runs_no_extra_onhide")(r"""
local cl = module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ before = function() FS.GunsightAreas.RegisterModule("class", cl.spec) end })
TARGET = false
fire("PLAYER_TARGET_CHANGED")
check(#cl.shows == 1 and #cl.hides == 1, "up once, down once")
Gs.SetPiece("dot", false, true)
check(#cl.hides == 1, "retiring a module that is already stopped does not stop it twice")
Gs.SetPiece("dot", true, true)
check(#cl.shows == 1 and not Areas.Host("lower"):IsShown(), "it returns hidden and not started while there is no target")
TARGET = true
fire("PLAYER_TARGET_CHANGED")
check(#cl.shows == 2 and Areas.Host("lower"):IsShown(), "and starts when a target arrives")
""")


case("area_of_live_answers_nil_while_the_target_gate_hides_the_class_host_and_the_gate_edge_notifies")(r"""
-- CombatHud keeps the Warlock cast bar shard count live with no target: it asks AreaOf("class", true), which is nil
-- while the host is gated off, and it re-renders from OnAreaChanged, which must fire on the gate edge itself.
local cl = module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ before = function() FS.GunsightAreas.RegisterModule("class", cl.spec) end })
local calls = 0
Areas.OnAreaChanged(function() calls = calls + 1 end)
check(Areas.AreaOf("class", true) == "lower", "with a target the live answer is the area")
TARGET = false
fire("PLAYER_TARGET_CHANGED")
check(calls == 1, "losing the target notifies the listeners once, got " .. calls)
check(Areas.AreaOf("class") == "lower", "the plain answer ignores the gate")
check(Areas.AreaOf("class", true) == nil, "the live answer is nil with no target")
fire("UNIT_HEALTH", "target")
fire("PLAYER_TARGET_CHANGED")
check(calls == 1, "events that change nothing do not notify, got " .. calls)
TARGET = true
fire("PLAYER_TARGET_CHANGED")
check(calls == 2 and Areas.AreaOf("class", true) == "lower", "a target notifies again and the live answer returns")
""")

case("a_gate_edge_tells_listeners_gate_and_an_assignment_change_tells_them_nothing")(r"""
local cl = module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ before = function() FS.GunsightAreas.RegisterModule("class", cl.spec) end })
local reasons = {}
Areas.OnAreaChanged(function(reason) reasons[#reasons + 1] = reason or "none" end)
TARGET = false
fire("PLAYER_TARGET_CHANGED")
check(#reasons == 1 and reasons[1] == "gate", "losing the target says gate, got " .. table.concat(reasons, ","))
TARGET = true
fire("PLAYER_TARGET_CHANGED")
check(#reasons == 2 and reasons[2] == "gate", "gaining one says gate, got " .. table.concat(reasons, ","))
Gs.SetArea("lower", "empty")
check(#reasons >= 3 and reasons[#reasons] == "none", "an assignment change carries no reason, got " .. table.concat(reasons, ","))
""")

case("the_coming_soon_plate_hides_with_no_target_and_returns_with_one")(r"""
-- the plate sits in a target side area, so it follows FS.HasTarget like the target box and tape, as does the real class host
local soon = module("soon")
local Gs, Areas = boot({ class = "MAGE", before = function() FS.GunsightAreas.RegisterModule("classSoon", soon.spec) end })
local lo = Areas.Host("lower")
check(lo:IsShown(), "the plate host shows with a target")
local hides = #soon.hides
TARGET = false
fire("PLAYER_TARGET_CHANGED")
check(not lo:IsShown(), "no target hides the plate host")
check(Areas.AreaOf("classSoon") == "lower", "AreaOf still reports the area, like the debuffs gate")
check(#soon.hides == hides + 1 and soon.hides[#soon.hides] == "lower", "the gate fires onHide for a target side plate too")
TARGET = true
fire("PLAYER_TARGET_CHANGED")
check(lo:IsShown(), "acquiring a target brings the plate back")
TARGET = false
fire("PLAYER_TARGET_CHANGED")
check(not lo:IsShown(), "losing the target hides it again")
TARGET = true
fire("PLAYER_ENTERING_WORLD")
check(lo:IsShown(), "entering the world re-reads the rule")
-- an area set to Empty is unaffected: nothing to gate
Gs.SetArea("lower", "empty")
TARGET = false
fire("PLAYER_TARGET_CHANGED")
check(not lo:IsShown() and Areas.AreaOf("classSoon") == nil, "Empty stays empty")
TARGET = true
fire("PLAYER_TARGET_CHANGED")
check(not lo:IsShown(), "and a target does not conjure a plate into an Empty area")
Gs.SetArea("lower", "class")
check(lo:IsShown(), "back to the Class Module with a target shows the plate")
""")

case("the_coming_soon_plate_follows_the_target_in_combat")(r"""
local soon = module("soon")
IN_COMBAT = true
TARGET = false
local Gs, Areas = boot({ class = "MAGE", before = function() FS.GunsightAreas.RegisterModule("classSoon", soon.spec) end })
IN_COMBAT = true
TARGET = false
fire("PLAYER_TARGET_CHANGED")
local lo = Areas.Host("lower")
check(InCombatLockdown() == true, "the case runs in combat")
check(not lo:IsShown(), "no target in combat: the plate host is hidden")
TARGET = true
fire("PLAYER_TARGET_CHANGED")
check(lo:IsShown(), "target acquired in combat: shown")
TARGET = false
fire("PLAYER_TARGET_CHANGED")
check(not lo:IsShown(), "target lost in combat: hidden")
check(#BLOCKED == 0, "nothing protected was touched in combat: " .. table.concat(BLOCKED, ","))
""")

case("the_coming_soon_plate_shows_swaps_and_hides_in_combat")(r"""
-- a class with no module (MAGE), so the plate really is the occupant; the plate is a plain frame and nothing gates it on combat
local soon = module("soon")
IN_COMBAT = true
local Gs, Areas = boot({ class = "MAGE", before = function() FS.GunsightAreas.RegisterModule("classSoon", soon.spec) end })
check(InCombatLockdown() == true, "the case runs in combat")
check(Areas.AreaOf("classSoon") == "lower" and soon.frame:IsShown(), "the plate shows in combat")
check(soon.shows[#soon.shows] == "lower", "onShow(lower) in combat")
Gs.SetArea("upper", "class")
check(Areas.AreaOf("classSoon") == "upper" and soon.shows[#soon.shows] == "upper", "the plate follows a swap to the upper area in combat")
check(soon.hides[#soon.hides] == "lower" and soon.frame:IsShown(), "and left the lower area in combat")
Gs.SetArea("upper", "empty")
check(Areas.AreaOf("classSoon") == nil and not soon.frame:IsShown(), "an area set to something else hides the plate in combat")
check(soon.hides[#soon.hides] == "upper", "onHide(upper) in combat")
Gs.SetArea("lower", "class")
check(Areas.AreaOf("classSoon") == "lower" and soon.frame:IsShown(), "and it comes back in combat")
check(#BLOCKED == 0, "nothing protected was touched in combat: " .. table.concat(BLOCKED, ","))
""")

case("refreshing_in_combat_blocks_nothing")(r"""
local dh, cl = module("dh"), module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ before = function()
    FS.GunsightAreas.RegisterModule("debuffsH", dh.spec)
    FS.GunsightAreas.RegisterModule("class", cl.spec)
end })
-- every frame the areas own is plain, and the mock records any Show, Hide or EnableMouse on a protected frame in combat
IN_COMBAT = true
Gs.SetArea("upper", "class")
check(Areas.AreaOf("class") == "upper" and Areas.AreaOf("debuffsH") == "lower", "a swap in combat still moves the modules")
Gs.SetPiece("dot", false, true)
Gs.SetPiece("dot", true, true)
TARGET = false
fire("PLAYER_TARGET_CHANGED")
check(not Areas.Host("lower"):IsShown(), "the gate still works in combat")
SetScreen(1200)
fire("UI_SCALE_CHANGED")
local late = module("late")
Areas.RegisterModule("debuffsV", late.spec)
Gs.SetArea("lower", "debuffsV")
check(Areas.AreaOf("debuffsV") == "lower", "a module first built in combat is placed")
for _, f in ipairs(FRAMES) do
    check(f.protected ~= true, "no frame is protected: " .. tostring(f.name))
end
check(#BLOCKED == 0, "nothing protected was touched in combat: " .. table.concat(BLOCKED, ","))
""")


# ---- the config window's sample (Areas.Preview) --------------------------------------------

PREVIEW_HELPERS = r"""
-- The sample target gate as Theme.lua gives it: a flag, and the callbacks FS.OnTargetGate collects (Areas listens at login).
local GATE_CBS = {}
PREVIEW_ON = false
function FS.TargetPreviewOn() return PREVIEW_ON end
function FS.OnTargetGate(fn) GATE_CBS[#GATE_CBS + 1] = fn end
-- The caller's FS.SetTargetPreview: every gate reads "has a target" while it is on, then the callbacks fire.
function setGate(on)
    PREVIEW_ON = on
    TARGET = on
    for _, fn in ipairs(GATE_CBS) do fn() end
end
-- A module with a sample of its own (Target Debuffs), recording each ask.
local function sampled(name)
    local m = module(name)
    m.pv = {}
    m.spec.preview = {
        show = function(area) m.pv[#m.pv + 1] = "show:" .. area end,
        hide = function() m.pv[#m.pv + 1] = "hide" end,
    }
    return m
end
"""

def preview_case(name: str):
    def deco(body: str):
        case(name)(PREVIEW_HELPERS + body)
        return body
    return deco


preview_case("preview_asks_the_occupants_module_for_a_sample_only_with_the_sample_target_on_and_out_of_combat")(r"""
local dh, cl = sampled("dh"), module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ before = function()
    TARGET = false
    FS.GunsightAreas.RegisterModule("debuffsH", dh.spec)
    FS.GunsightAreas.RegisterModule("class", cl.spec)
end })
check(type(Areas.Preview) == "table" and Areas.Preview.Show and Areas.Preview.Hide and Areas.Preview.IsShown, "the Preview seam exists")
check(Areas.Preview.Show("upper") == false and #dh.pv == 0, "no sample target, no sample")
setGate(true)
check(Areas.Host("upper"):IsShown(), "the sample target brings the host up")
check(#dh.pv == 0, "and asks nothing until the config window does")
check(Areas.Preview.Show("upper") == true, "Show answers true when the host is up with a sample")
check(table.concat(dh.pv, ",") == "show:upper", "the module is asked once for its sample in its area, got " .. table.concat(dh.pv, ","))
check(Areas.Preview.IsShown("upper") and not Areas.Preview.IsShown("lower"), "IsShown says which area is sampled")
check(Areas.Preview.Show("upper") == true and #dh.pv == 1, "a second Show asks nothing again")
check(Areas.Preview.Show("lower") == true, "a class module has no sample of its own: its host being up is the preview")
check(Areas.Preview.Show("sideways") == false and Areas.Preview.Show(nil) == false, "an unknown area is refused")
Areas.Preview.Hide("upper")
check(dh.pv[#dh.pv] == "hide" and not Areas.Preview.IsShown("upper"), "Hide takes the module's sample down")
check(Areas.Preview.IsShown("lower"), "and leaves the other area alone")
Areas.Preview.Show("upper")
Areas.Preview.Hide()
check(dh.pv[#dh.pv] == "hide" and not Areas.Preview.IsShown("upper") and not Areas.Preview.IsShown("lower"), "Hide() takes both down")
check(#BLOCKED == 0, "nothing protected was touched")
""")

preview_case("preview_ends_with_the_sample_target_combat_the_dot_piece_off_or_the_occupant_changing")(r"""
local dh = sampled("dh")
local Gs, Areas = boot({ before = function() TARGET = false; FS.GunsightAreas.RegisterModule("debuffsH", dh.spec) end })
setGate(true)
Areas.Preview.Show("upper")
setGate(false)
check(dh.pv[#dh.pv] == "hide", "the sample target going off ends the sample")
check(not Areas.Preview.IsShown("upper"), "and forgets the ask")
setGate(true)
check(#dh.pv == 2, "a gate back on does not bring a sample nobody asked for again")
Areas.Preview.Show("upper")
IN_COMBAT = true
check(Areas.Preview.Show("lower") == false, "no sample is started in combat")
setGate(false)                                  -- Theme turns the gate off itself when a fight begins
check(dh.pv[#dh.pv] == "hide", "a fight takes the sample down")
IN_COMBAT = false
setGate(true)
Areas.Preview.Show("upper")
local asked = #dh.pv
Gs.SetPiece("dot", false, true)
check(not Areas.Host("upper"):IsShown() and dh.hides[#dh.hides] == "upper", "the dot piece off hides the host and the module (its own onHide clears its sample)")
check(#dh.pv == asked, "and nothing is asked of a module that is not drawn")
Gs.SetPiece("dot", true, true)
check(dh.pv[#dh.pv] == "show:upper" and #dh.pv == asked + 1, "the area back, the row still pointed at: the sample comes back once")
Gs.SetArea("upper", "empty")
check(Areas.Preview.Show("upper") == false, "an area set to Empty has no sample, Show answers false")
check(#BLOCKED == 0, "nothing protected was touched")
""")

preview_case("preview_follows_a_swap_asks_the_new_occupant_and_a_throwing_sample_is_logged_not_fatal")(r"""
local dh, cl = sampled("dh"), sampled("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ before = function()
    TARGET = false
    FS.GunsightAreas.RegisterModule("debuffsH", dh.spec)
    FS.GunsightAreas.RegisterModule("class", cl.spec)
end })
check(Areas.AreaOf("debuffsH") == "upper" and Areas.AreaOf("class") == "lower", "the default seats")
setGate(true)
Areas.Preview.Show("upper")
check(table.concat(dh.pv, ",") == "show:upper" and #cl.pv == 0, "the upper occupant is asked")
Gs.SetArea("upper", "class")                    -- the dropdown changes under the hover: the two modules swap
check(Areas.AreaOf("class") == "upper" and Areas.AreaOf("debuffsH") == "lower", "the swap landed")
check(cl.pv[#cl.pv] == "show:upper", "the new occupant of the pointed at area is asked for its sample, got " .. table.concat(cl.pv, ","))
for _, v in ipairs(dh.pv) do check(v ~= "show:lower", "the module that moved to the other area is not asked there") end
cl.spec.preview.show = function() error("boom") end
Areas.Preview.Hide()
Areas.Preview.Show("upper")
local any = false
for k in pairs(DEGRADED) do any = true end
check(any, "a throwing sample is logged")
check(Areas.Host("upper"):IsShown(), "and the area is still up")
""")

# ---- the class module's backing plate -------------------------------------------------------

PLATE_HELPERS = r"""
local function plateSetting() return FS.GunsightAreas.SETTINGS.background end
local function setOpacity(v) FS.Config.Set(plateSetting().key, v) end
-- A real class module in the lower area (the default), the way Shaman, Warrior, Priest, Mage and Hunter register.
local function bootClass(opts)
    opts = opts or {}
    local cl = module("cl")
    cl.spec.classes = { "WARLOCK" }
    opts.before = function() FS.GunsightAreas.RegisterModule("class", cl.spec) end
    local Gs, Areas = boot(opts)
    return Gs, Areas, cl
end
"""

case("the_class_background_setting_has_its_range_and_an_80_percent_default")(PLATE_HELPERS + r"""
local Gs, Areas = bootClass()
local def = plateSetting()
check(type(def.key) == "string" and def.key ~= "", "the setting has a config key")
check(def.default == 80 and def.min == 0 and def.max == 100 and def.step == 5, "0 to 100 in steps of 5, default 80")
check(FS.Config.Get(def.key) == 80, "the default is registered with Config, got " .. tostring(FS.Config.Get(def.key)))
check(not FS.Config.IsStored(def.key), "the default pins nothing in the profile")
""")

case("a_class_module_gets_a_backing_plate_behind_it_sized_to_the_area_plus_a_pad")(PLATE_HELPERS + r"""
local Gs, Areas, cl = bootClass()
local host, plate = Areas.Host("lower"), Areas.Plate("lower")
check(plate ~= nil, "the lower host has a plate")
check(plate:GetParent() == host, "the plate hangs off the host, so the host's hide takes it along")
check(plate:IsShown() and plate:IsVisible(), "the plate shows with the class module")
check(plate:GetFrameLevel() < cl.frame:GetFrameLevel(), "the plate sits below the module frame (" .. plate:GetFrameLevel() .. " vs " .. cl.frame:GetFrameLevel() .. ")")
check(plate:GetFrameLevel() == host:GetFrameLevel(), "and at the host's own level, not the child level (host + 1)")
local pad = Gs.ui(Areas.PLATE_PAD)
check(Areas.PLATE_PAD > 0 and Areas.PLATE_PAD <= 4, "a small pad, short of the 4 image px gap between the areas, got " .. tostring(Areas.PLATE_PAD))
near(plate:GetWidth(), host:GetWidth() + 2 * pad, "plate width is the area plus the pad each side")
local inner = Gs.ui(Areas.PLATE_INNER_PAD)
check(Areas.PLATE_INNER_PAD >= 0 and 2 * Areas.PLATE_INNER_PAD < 4, "the facing sides keep the two plates apart, got " .. tostring(Areas.PLATE_INNER_PAD))
near(plate:GetHeight(), host:GetHeight() + pad + inner, "plate height is the area plus the outer pad below and the inner pad on top")
local hp, pp = host.points[1], plate.points[1]
check(pp[1] == "TOPLEFT" and pp[2] == hp[2], "seated like the host, from the Gunsight root")
near(pp[4], hp[4] - pad, "left edge is one pad outside the host")
near(pp[5], hp[5] + inner, "the lower plate's top edge is the inner pad outside the host")
check(Areas.Plate("upper") ~= nil and not Areas.Plate("upper"):IsShown(), "the upper host has its plate too, hidden: no class module there")
check(Areas.Plate("bogus") == nil, "no plate for an unknown area")
""")

case("the_upper_and_lower_plates_never_overlap")(PLATE_HELPERS + r"""
local Gs, Areas = bootClass()
local up, low = Areas.Plate("upper"), Areas.Plate("lower")
-- points are TOPLEFT offsets from the Gunsight root, y going down as a negative offset
local upBottom = up.points[1][5] - up:GetHeight()
local lowTop = low.points[1][5]
check(lowTop < upBottom - 0.01, "a clear gap between the upper plate's bottom (" .. upBottom .. ") and the lower plate's top (" .. lowTop .. ")")
near(upBottom - lowTop, Gs.ui(4 - 2 * Areas.PLATE_INNER_PAD), "the gap is the 4 image px between the areas less the two inner pads")
""")

case("the_plate_wears_the_party_box_recipe_on_its_own_frame")(PLATE_HELPERS + r"""
local Gs, Areas, cl = bootClass()
local T = FS.Theme
for _, area in ipairs({ "upper", "lower" }) do
    local plate, host = Areas.Plate(area), Areas.Host(area)
    local fill, skin
    for _, c in ipairs(FILLS) do if c.frame == plate then check(fill == nil, area .. ": one fill"); fill = c end end
    for _, c in ipairs(SKINS) do if c.frame == plate then check(skin == nil, area .. ": one SkinButton"); skin = c end end
    check(fill, area .. ": Theme.AddRoundedFill was called on the plate frame")
    check(skin, area .. ": Theme.SkinButton was called on the plate frame")
    local bg = T.COLOR_BG
    check(fill.color[1] == bg[1] and fill.color[2] == bg[2] and fill.color[3] == bg[3], area .. ": the fill is COLOR_BG's colour")
    check(fill.color[4] == 1, area .. ": the fill is solid, the frame's alpha is the setting, got " .. tostring(fill.color[4]))
    check(fill.chamfer == 6, area .. ": the fill's chamfer is the party box's 6, got " .. tostring(fill.chamfer))
    check(skin.opts.chamfer == 6, area .. ": the ring's chamfer is 6, got " .. tostring(skin.opts.chamfer))
    check(skin.opts.glowAlpha == 0.5, area .. ": the glow is the party box's 0.5, got " .. tostring(skin.opts.glowAlpha))
    check(skin.opts.borderColor == T.COLOR_POWER, area .. ": the border is the party box cyan, COLOR_POWER")
    -- the fill, ring and glow are regions of the plate itself, so the plate's own level and alpha rule all three
    check(fill.tex.parent == plate and skin.ring.parent == plate and skin.glow.parent == plate, area .. ": all three are plate regions")
    for _, child in ipairs(plate.children) do
        check(child.kind ~= "Frame", area .. ": no child frame on the plate, so no ring or glow can draw over module art")
    end
    check(plate:GetFrameLevel() == host:GetFrameLevel(), area .. ": the plate stays at the host's own level")
end
check(#FILLS == 2 and #SKINS == 2, "one recipe per plate, got " .. #FILLS .. " fills and " .. #SKINS .. " rings")
check(#PANELS == 0, "AddPanelChrome (the violet panel) is no longer used")
local lowerPlate = Areas.Plate("lower")
check(lowerPlate:GetFrameLevel() < cl.frame:GetFrameLevel(), "every module frame still draws above the plate")
""")

case("the_plate_glow_is_registered_on_the_plate_and_follows_hide_show_resize_and_combat")(PLATE_HELPERS + r"""
local Gs, Areas, cl = bootClass({ realTheme = true })
local T = FS.Theme
local plate, host = Areas.Plate("lower"), Areas.Host("lower")
local why = {} for k, v in pairs(DEGRADED) do why[#why + 1] = k .. ": " .. tostring(v) end
check(plate and plate.fsSkin, "the real Theme.SkinButton skinned the plate: " .. table.concat(why, "; "))
local skin = plate.fsSkin
check(skin.chamfer == 6, "the real ring is the chamfer 6 set, got " .. tostring(skin.chamfer))
local seat = T.glowSeats[skin.glow]
check(seat and seat.anchor == plate, "the glow is registered with Theme.RegisterGlow on the plate")
check(skin.glow.parent == plate and skin.border.ring.parent == plate, "glow and ring are regions of the plate")
check(#skin.glow.points == 2 and skin.glow.points[1][2] == plate and skin.glow.points[2][2] == plate,
    "the glow is anchored to the plate's two corners, so a resize by SeatAll carries it")
local function overhang() return skin.glow.points[1][4], skin.glow.points[1][5] end
local x, y = overhang()
check(x < 0 and y > 0, "the glow reaches past the plate's top left corner")
-- hidden by the setting, resized by a rescale (SeatAll), shown again: the glow stays registered and seated
setOpacity(0)
check(not plate:IsShown(), "the plate is hidden")
SetScreen(1200)
fire("UI_SCALE_CHANGED")
check(T.glowSeats[skin.glow] and T.glowSeats[skin.glow].anchor == plate, "still registered after a rescale while hidden")
check(#skin.glow.points == 2 and skin.glow.points[1][2] == plate, "reseated on the plate after the rescale")
local pad = Gs.ui(Areas.PLATE_PAD)
near(plate:GetWidth(), host:GetWidth() + 2 * pad, "the plate is the new size")
setOpacity(80)
check(plate:IsShown() and #skin.glow.points == 2, "shown again with the glow seated")
-- a reseat in combat is legal: the plate is a plain frame, nothing waits for regen
IN_COMBAT = true
T.ReseatGlows()
check(#skin.glow.points == 2 and not T.glowsPending, "a reseat in combat touches the plate glow and defers nothing")
check(#BLOCKED == 0, "nothing protected was touched: " .. table.concat(BLOCKED, ","))
""")

case("the_plate_alpha_follows_the_setting_and_a_change_applies_live")(PLATE_HELPERS + r"""
local Gs, Areas = bootClass()
local plate = Areas.Plate("lower")
near(plate:GetAlpha(), 0.8, "default 80 percent")
setOpacity(40)
near(plate:GetAlpha(), 0.4, "40 percent")
check(plate:IsShown(), "still shown")
setOpacity(100)
near(plate:GetAlpha(), 1, "100 percent is solid")
setOpacity(5)
near(plate:GetAlpha(), 0.05, "5 percent is the faintest step")
""")

case("zero_hides_the_plate_and_the_next_value_brings_it_back")(PLATE_HELPERS + r"""
local Gs, Areas, cl = bootClass()
local plate = Areas.Plate("lower")
setOpacity(0)
check(not plate:IsShown() and not plate:IsVisible(), "0 means no background at all: hidden, not a clear plate")
check(cl.frame:IsShown() and Areas.AreaOf("class") == "lower", "the module itself is untouched")
setOpacity(35)
check(plate:IsShown(), "any value above 0 shows it again")
near(plate:GetAlpha(), 0.35, "at the new value")
setOpacity(0)
setOpacity(80)
check(plate:IsShown(), "back to the default")
near(plate:GetAlpha(), 0.8, "default again")
""")

case("a_stored_zero_or_a_junk_value_is_read_safely")(PLATE_HELPERS + r"""
local Gs, Areas = bootClass()
local plate = Areas.Plate("lower")
-- hand edited saved variables: above range clamps to solid, below range to none, a non number is the default
setOpacity(250)
near(plate:GetAlpha(), 1, "above 100 reads as 100")
setOpacity(-30)
check(not plate:IsShown(), "below 0 reads as 0")
setOpacity("lots")
check(plate:IsShown(), "a string reads as the default")
near(plate:GetAlpha(), 0.8, "the default")
""")

case("the_plate_shows_only_behind_a_real_class_module")(PLATE_HELPERS + r"""
local dh, soon = module("dh"), module("soon")
local cl = module("cl")
cl.spec.classes = { "WARLOCK" }
local Gs, Areas = boot({ class = "WARLOCK", before = function()
    FS.GunsightAreas.RegisterModule("debuffsH", dh.spec)
    FS.GunsightAreas.RegisterModule("classSoon", soon.spec)
    FS.GunsightAreas.RegisterModule("class", cl.spec)
end })
check(Areas.Plate("upper") and not Areas.Plate("upper"):IsShown(), "no plate behind the debuffs module")
check(Areas.Plate("lower"):IsShown(), "a plate behind the class module")
Gs.SetArea("lower", "empty")
check(not Areas.Plate("lower"):IsShown(), "an Empty area has no plate")
Gs.SetArea("lower", "class")
check(Areas.Plate("lower"):IsShown(), "back with the class module")
Gs.SetArea("upper", "class")      -- swaps: the class module goes up, debuffs come down
check(Areas.Plate("upper"):IsShown() and not Areas.Plate("lower"):IsShown(), "the plate went up with the module")
check(Areas.Plate("upper"):GetParent() == Areas.Host("upper"), "each plate stays on its own host")
""")

case("the_coming_soon_plate_keeps_its_own_look_and_gets_no_backing_plate")(PLATE_HELPERS + r"""
local soon = module("soon")
local Gs, Areas = boot({ class = "MAGE", before = function() FS.GunsightAreas.RegisterModule("classSoon", soon.spec) end })
check(Areas.AreaOf("classSoon") == "lower" and soon.frame:IsShown(), "the coming soon plate is up")
check(not Areas.Plate("lower"):IsShown(), "no second plate under it")
""")

case("the_backing_plate_follows_the_target_gate_and_the_dot_piece")(PLATE_HELPERS + r"""
local Gs, Areas = bootClass()
local plate = Areas.Plate("lower")
check(plate:IsVisible(), "visible with a target")
TARGET = false
fire("PLAYER_TARGET_CHANGED")
check(not plate:IsVisible(), "no target: the host hides and the plate with it")
check(plate:IsShown() and plate:GetParent() == Areas.Host("lower"), "it is the host that carries it away")
TARGET = true
fire("PLAYER_TARGET_CHANGED")
check(plate:IsVisible(), "a target brings it back")
Gs.SetPiece("dot", false, true)
check(not plate:IsVisible(), "the dot piece off hides it")
Gs.SetPiece("dot", true, true)
check(plate:IsVisible(), "and on shows it")
""")

case("the_backing_plate_follows_a_rescale")(PLATE_HELPERS + r"""
local Gs, Areas = bootClass()
local plate, host = Areas.Plate("lower"), Areas.Host("lower")
SetScreen(1200)
fire("UI_SCALE_CHANGED")
local pad = Gs.ui(Areas.PLATE_PAD)
near(plate:GetWidth(), host:GetWidth() + 2 * pad, "width after the rescale")
near(plate:GetHeight(), host:GetHeight() + pad + Gs.ui(Areas.PLATE_INNER_PAD), "height after the rescale")
""")

case("the_background_setting_applies_in_combat_and_on_a_profile_switch")(PLATE_HELPERS + r"""
local Gs, Areas = bootClass()
local plate = Areas.Plate("lower")
IN_COMBAT = true
setOpacity(30)
near(plate:GetAlpha(), 0.3, "a change in combat applies")
setOpacity(0)
check(not plate:IsVisible(), "and 0 hides it in combat")
setOpacity(60)
check(plate:IsVisible(), "and it comes back in combat")
check(#BLOCKED == 0, "nothing protected was touched: " .. table.concat(BLOCKED, ","))
IN_COMBAT = false
FS.Config.NewProfile("Raid")
FS.Config.SetActiveProfile("Raid")
near(plate:GetAlpha(), 0.8, "a fresh profile reads the default")
setOpacity(15)
near(plate:GetAlpha(), 0.15, "the new profile's own value")
FS.Config.SetActiveProfile("Default")
near(plate:GetAlpha(), 0.6, "switching back restores the first profile's value")
""")

case("no_theme_means_no_plate_and_no_failure")(PLATE_HELPERS + r"""
local Gs, Areas, cl = bootClass({ noTheme = true })
check(Areas.Plate("lower") == nil, "no plate without the Theme helpers")
check(cl.frame:IsShown() and Areas.AreaOf("class") == "lower", "the class module still shows")
setOpacity(50)
check(Areas.AreaOf("class") == "lower", "a setting change with no plate is harmless")
local any = false
for k in pairs(DEGRADED) do if k:find("plate", 1, true) then any = true end end
check(any, "the missing Theme is logged once")
""")

for _missing in ("AddRoundedFill", "SkinButton", "COLOR_POWER"):
    case("a_theme_without_" + _missing + "_means_no_plate_and_no_failure")(PLATE_HELPERS + r"""
local Gs, Areas, cl = bootClass({ missing = "__MISSING__" })
check(Areas.Plate("lower") == nil, "no plate without Theme.__MISSING__")
check(cl.frame:IsShown() and Areas.AreaOf("class") == "lower", "the class module still shows")
check(#FILLS == 0 and #SKINS == 0, "no half built plate: a fill or a ring on its own")
""".replace("__MISSING__", _missing))


# ---- the plate's Background and Border switches and the alert scale (ticket C4) --------------------------------------

SWITCH_HELPERS = PLATE_HELPERS + r"""
local function sw(name) return FS.GunsightAreas.SETTINGS[name] end
local function fillOf(plate) for _, c in ipairs(FILLS) do if c.frame == plate then return c.tex end end end
local function skinOf(plate) for _, c in ipairs(SKINS) do if c.frame == plate then return c end end end
"""

case("the_background_and_border_switches_are_on_by_default_and_pin_nothing")(SWITCH_HELPERS + r"""
local Gs, Areas = bootClass()
check(sw("bg").key == "gunsight.classModule.bg", "the background switch key, got " .. tostring(sw("bg").key))
check(sw("border").key == "gunsight.classModule.border", "the border switch key, got " .. tostring(sw("border").key))
for _, name in ipairs({ "bg", "border" }) do
    check(sw(name).default == true, name .. " is on by default")
    check(FS.Config.Get(sw(name).key) == true, name .. " default is registered with Config")
    check(not FS.Config.IsStored(sw(name).key), name .. " pins nothing in the profile")
end
""")

case("a_fresh_plate_draws_the_fill_the_ring_and_the_glow_as_before")(SWITCH_HELPERS + r"""
local Gs, Areas = bootClass()
local plate = Areas.Plate("lower")
check(plate:IsShown() and fillOf(plate):IsShown(), "the fill shows")
check(skinOf(plate).ring:IsShown() and skinOf(plate).glow:IsShown(), "the ring and the glow show")
near(plate:GetAlpha(), 0.8, "at the default 80 percent")
""")

case("background_off_hides_only_the_fill_and_on_brings_it_back")(SWITCH_HELPERS + r"""
local Gs, Areas = bootClass()
local plate = Areas.Plate("lower")
FS.Config.Set(sw("bg").key, false)
check(plate:IsShown(), "the plate frame stays: the border is still on")
check(not fillOf(plate):IsShown(), "the dark fill is hidden")
check(skinOf(plate).ring:IsShown() and skinOf(plate).glow:IsShown(), "the ring and the glow stay")
near(plate:GetAlpha(), 0.8, "opacity still applies to what is on")
FS.Config.Set(sw("bg").key, true)
check(fillOf(plate):IsShown(), "the fill is back")
check(skinOf(plate).ring:IsShown() and skinOf(plate).glow:IsShown(), "and the ring and glow never left")
""")

case("border_off_hides_the_ring_and_the_glow_and_keeps_the_fill")(SWITCH_HELPERS + r"""
local Gs, Areas = bootClass()
local plate = Areas.Plate("lower")
FS.Config.Set(sw("border").key, false)
check(plate:IsShown() and fillOf(plate):IsShown(), "the fill stays")
check(not skinOf(plate).ring:IsShown(), "the ring is hidden")
check(not skinOf(plate).glow:IsShown(), "the glow is hidden")
FS.Config.Set(sw("border").key, true)
check(skinOf(plate).ring:IsShown() and skinOf(plate).glow:IsShown(), "ring and glow are back")
""")

case("both_off_hides_the_whole_plate_and_one_back_on_shows_just_that_part")(SWITCH_HELPERS + r"""
local Gs, Areas, cl = bootClass()
local plate = Areas.Plate("lower")
FS.Config.Set(sw("bg").key, false)
FS.Config.Set(sw("border").key, false)
check(not plate:IsShown(), "nothing left to draw: the plate is hidden")
check(cl.frame:IsShown() and Areas.AreaOf("class") == "lower", "the module itself is untouched")
FS.Config.Set(sw("border").key, true)
check(plate:IsShown() and skinOf(plate).ring:IsShown() and not fillOf(plate):IsShown(), "only the border is back")
FS.Config.Set(sw("border").key, false)
FS.Config.Set(sw("bg").key, true)
check(plate:IsShown() and fillOf(plate):IsShown() and not skinOf(plate).ring:IsShown(), "only the background is back")
""")

case("opacity_scales_whatever_is_on_and_zero_hides_both")(SWITCH_HELPERS + r"""
local Gs, Areas = bootClass()
local plate = Areas.Plate("lower")
FS.Config.Set(sw("bg").key, false)
setOpacity(40)
near(plate:GetAlpha(), 0.4, "the border alone at 40 percent")
FS.Config.Set(sw("bg").key, true)
near(plate:GetAlpha(), 0.4, "both at 40 percent")
setOpacity(0)
check(not plate:IsShown(), "0 hides both")
setOpacity(80)
check(plate:IsShown() and fillOf(plate):IsShown() and skinOf(plate).ring:IsShown(), "and 80 brings both back")
""")

case("the_switches_apply_in_combat_and_on_a_profile_switch")(SWITCH_HELPERS + r"""
local Gs, Areas = bootClass()
local plate = Areas.Plate("lower")
IN_COMBAT = true
FS.Config.Set(sw("bg").key, false)
check(not fillOf(plate):IsShown(), "a change in combat applies")
check(#BLOCKED == 0, "nothing protected was touched: " .. table.concat(BLOCKED, ","))
IN_COMBAT = false
FS.Config.NewProfile("Raid")
FS.Config.SetActiveProfile("Raid")
check(fillOf(plate):IsShown(), "a fresh profile reads the default: background on")
FS.Config.Set(sw("border").key, false)
check(not skinOf(plate).ring:IsShown() and fillOf(plate):IsShown(), "the new profile's own border switch")
FS.Config.SetActiveProfile("Default")
check(not fillOf(plate):IsShown() and skinOf(plate).ring:IsShown(), "switching back restores the first profile's switches")
""")

case("a_junk_switch_value_reads_as_on")(SWITCH_HELPERS + r"""
local Gs, Areas = bootClass()
local plate = Areas.Plate("lower")
FS.Config.Set(sw("bg").key, "no")
check(fillOf(plate):IsShown(), "a string is not an off")
FS.Config.Set(sw("border").key, 0)
check(skinOf(plate).ring:IsShown(), "a number is not an off")
""")

case("the_switches_set_before_the_plate_builds_start_it_the_same_way")(SWITCH_HELPERS + r"""
local Gs, Areas = bootClass({ before = function() end, beforeLogin = function() FS.Config.Set("gunsight.classModule.bg", false) end })
local plate = Areas.Plate("lower")
check(plate:IsShown() and not fillOf(plate):IsShown() and skinOf(plate).ring:IsShown(), "built with the background already off")
""")

case("with_the_real_theme_background_off_hides_every_fill_texture_and_leaves_the_ring_and_glow")(SWITCH_HELPERS + r"""
local Gs, Areas, cl = bootClass({ realTheme = true })
local plate = Areas.Plate("lower")
local skin = plate.fsSkin
check(skin and skin.glow and skin.border and skin.border.ring, "the real Theme.SkinButton skinned the plate")
local fills = {}
for _, r in ipairs({ plate:GetRegions() }) do
    if r ~= skin.glow and r ~= skin.border.ring then fills[#fills + 1] = r end
end
check(#fills >= 3, "the real fill is several textures, got " .. #fills)
FS.Config.Set(sw("bg").key, false)
for i, t in ipairs(fills) do check(not t:IsShown(), "fill texture " .. i .. " is hidden") end
check(skin.glow:IsShown() and skin.border.ring:IsShown(), "the ring and the glow stay")
FS.Config.Set(sw("bg").key, true)
for i, t in ipairs(fills) do check(t:IsShown(), "fill texture " .. i .. " is back") end
FS.Config.Set(sw("border").key, false)
check(not skin.glow:IsShown() and not skin.border.ring:IsShown(), "border off hides the real ring and glow")
for i, t in ipairs(fills) do check(t:IsShown(), "and the fill " .. i .. " stays") end
""")

case("the_alert_scale_setting_has_its_range_default_and_a_clamped_reader")(SWITCH_HELPERS + r"""
local Gs, Areas = bootClass()
local def = sw("alertScale")
check(def.key == "gunsight.classModule.alertScale", "key, got " .. tostring(def.key))
check(def.default == 100 and def.min == 50 and def.max == 200 and def.step == 5, "50 to 200 in steps of 5, default 100")
check(FS.Config.Get(def.key) == 100 and not FS.Config.IsStored(def.key), "the default is registered and pins nothing")
check(type(Areas.AlertScale) == "function", "Areas.AlertScale is exported")
near(Areas.AlertScale(), 1, "100 percent is 1")
FS.Config.Set(def.key, 150); near(Areas.AlertScale(), 1.5, "150 percent")
FS.Config.Set(def.key, 50); near(Areas.AlertScale(), 0.5, "50 percent")
FS.Config.Set(def.key, 200); near(Areas.AlertScale(), 2, "200 percent")
FS.Config.Set(def.key, 400); near(Areas.AlertScale(), 2, "above the range clamps to 2")
FS.Config.Set(def.key, 10); near(Areas.AlertScale(), 0.5, "below the range clamps to 0.5")
FS.Config.Set(def.key, "big"); near(Areas.AlertScale(), 1, "a string reads as the default")
FS.Config.Set(def.key, 0 / 0); near(Areas.AlertScale(), 1, "NaN reads as the default")
""")

case("the_alert_scale_never_touches_the_plate")(SWITCH_HELPERS + r"""
local Gs, Areas = bootClass()
local plate = Areas.Plate("lower")
local w, h, a = plate:GetWidth(), plate:GetHeight(), plate:GetAlpha()
FS.Config.Set(sw("alertScale").key, 175)
near(plate:GetWidth(), w, "the plate keeps its width")
near(plate:GetHeight(), h, "and its height")
near(plate:GetAlpha(), a, "and its opacity")
""")



def static_checks() -> list[tuple[str, str | None]]:
    out: list[tuple[str, str | None]] = []
    toc = [ln.strip() for ln in TOC.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    try:
        g, a = toc.index("Modules/CombatHud/Gunsight.lua"), toc.index("Modules/CombatHud/GunsightAreas.lua")
        first = min(toc.index(f"Modules/CombatHud/{n}.lua") for n in ("TargetDebuffs", "GunsightDots", "GunsightSeals", "GunsightClass"))
        out.append(("toc_order", None if g < a < first else
                    f"GunsightAreas.lua must load after Gunsight.lua and before the modules (positions {g}, {a}, {first})"))
    except ValueError as e:
        out.append(("toc_order", f"{e}"))
    src = AREAS.read_text(encoding="utf-8") if AREAS.exists() else ""
    out.append(("no_em_dash_and_no_tape_wording", None if chr(0x2014) not in src and "tape" not in src.lower() else
                "GunsightAreas.lua has an em dash or the word tape"))
    return out


def run_case(name: str, body: str) -> str | None:
    lua = LuaRuntime(unpack_returned_tuples=True, register_eval=False)
    lua.execute(GH.MOCK)
    lua.execute(EXTRA_MOCK)
    g = lua.globals()
    g.LAYOUT_SRC = LAYOUT.read_text(encoding="utf-8")
    g.CONFIG_SRC = CONFIG.read_text(encoding="utf-8")
    g.GUNSIGHT_SRC = GUNSIGHT.read_text(encoding="utf-8")
    g.AREAS_SRC = AREAS.read_text(encoding="utf-8")
    g.THEME_SRC = (ADDON / "Core/Theme.lua").read_text(encoding="utf-8")
    runner = lua.eval(
        "function(src) local f, e = loadstring(src, '=case'); if not f then return false, e end; "
        "local ok, err = pcall(f); if ok then if #BLOCKED > 0 then return false, 'ADDON_ACTION_BLOCKED: ' .. "
        "table.concat(BLOCKED, ', ') end; return true, '' end; return false, tostring(err) end")
    ok, err = runner(PRELUDE + "\n" + body)
    return None if ok else str(err)


def main() -> int:
    failures = 0

    def report(name: str, err: str | None) -> None:
        nonlocal failures
        if err is None:
            print(f"ok    {name}")
        else:
            failures += 1
            print(f"FAIL  {name}\n      " + err.replace("\n", "\n      "))

    for name, body in CASES:
        try:
            err = run_case(name, body)
        except LuaError as e:  # a harness bug, not a pass
            err = f"harness error: {e}"
        report(name, err)
    for name, err in static_checks():
        report(name, err)
    total = len(CASES) + len(static_checks())
    print(f"\n{total - failures}/{total} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
