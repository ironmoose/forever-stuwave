#!/usr/bin/env python3
"""Support for tools/ironrest-harness.py: the rest of the addon's own chrome (auras, pet panel, data bars, minimap, bug report,
layout editor, nameplate combo, combat HUD plates) booted from the REAL module files in the recording client of
tools/themeiron_support.py, under any picked theme.

Every module is the real file; only the client objects it expects to exist at load (the Minimap frame, the config window) are
small stand-ins. A scene is the list of regions the client would draw (themeiron_support.dump); the pixels are the real baked
TGAs composited by the themematerials compositor, one texel a pixel, enlarged by an integer factor.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"
# the module files a scene loads: the tree itself, or (IRONREST_ADDON) another copy of it, so a scene can be drawn from an
# older commit's module files over today's theme files for a before and after
MODULES = Path(os.environ.get("IRONREST_ADDON") or ADDON)


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


S = sys.modules.get("themeiron_support") or _load("themeiron_support", "themeiron_support.py")
TM = S.TM
TT = S.TT
LuaError = S.LuaError

THEMES = ("synth", "viking", "runestone", "classic", "keep", "tome", "shades", "ice", "fire", "mini")
IRON = ("viking", "runestone", "classic", "keep", "tome")
PICKS = {"synth": ("synth", None), "viking": ("viking", None), "runestone": ("runestone", None), "classic": ("classic", None), "keep": ("keep", None), "tome": ("tome", None), "shades": ("shades", None),
         "ice": ("ice", None), "fire": ("fire", None), "mini": ("mini", None), "minisq": ("mini", {"square": True})}


# ---- the world -----------------------------------------------------------------------------------------------------------------

STANDINS = r"""
__hideZeroAlpha = true
__parentLevels = true
-- the frame helper and unit frame files built their own frames at load: out of the scene, so a scene is the module's alone
for _, c in ipairs(UIParent.children) do c.shown = false end
__mark = #__frames
Minimap = CreateFrame("Frame", "Minimap", UIParent)
Minimap.rect = { l = 100, t = 60, w = 248, h = 248 }
MinimapCluster = CreateFrame("Frame", "MinimapCluster", UIParent)
MinimapCluster.Tracking = CreateFrame("Button", nil, MinimapCluster)
DEFAULT_CHAT_FRAME = CreateFrame("Frame", nil, UIParent)
-- the recorder's animation group has no IsPlaying (the pet chip asks before it plays its pulse)
do
    local Group = getmetatable(UIParent:CreateAnimationGroup())
    if Group and not Group.IsPlaying then function Group:IsPlaying() return self.playing and true or false end end
end
"""

LOGIN = r"""
-- what the client does at login: every frame that listens for it gets the event, once, in creation order
function __login()
    local seen = {}
    for i = __mark + 1, #__frames do
        local f = __frames[i]
        local s = f._scripts and f._scripts.OnEvent
        if s and f._events and (f._events.PLAYER_LOGIN or f._events.PLAYER_ENTERING_WORLD) and not seen[f] then
            seen[f] = true
            pcall(s, f, "PLAYER_LOGIN")
        end
    end
end
"""


# themeiron_support's dump walks every frame, the hidden ones too (a world holds a couple of thousand regions of frames the files
# built at load and left hidden), and that is the whole cost of a scene. This is the same walk without the hidden subtrees: the
# regions it leaves out are the ones a scene hash and a render never read, so the hash of the two walks is the same.
FAST_DUMP = r"""
function __dumpShown(root)
    local out = {}
    local function walk(f, outer, level)
        local own = f.level or (level + 1)
        local clip = (f.clips and __rectOf(f)) or outer
        for _, t in ipairs(f.regions) do
            local R = __rectOf(t)
            local e = { kind = t.kind, file = __str(t.file), color = __nums(t.color), vc = __nums(t.vc), alpha = t.alpha, blend = t.blend,
                htile = t.htile, vtile = t.vtile, tc = __nums(t.tc), l = R.l, t = R.t, w = R.w, h = R.h, shown = t.shown, layer = t.layer,
                sub = t.sub, order = t.order, slice = t.slice, filter = t.filter, depth = own, text = __str(t.text), tcolor = __nums(t.tcolor),
                size = t.size, groups = {}, clip = clip and { l = clip.l, t = clip.t, w = clip.w, h = clip.h } or nil,
                owner = f.name or f.tag }
            for k, v in pairs(e) do
                local ok = type(v) ~= "table" or k == "groups" or ((k == "slice" or k == "clip" or k == "color" or k == "vc" or k == "tc" or k == "tcolor") and __nums(v))
                if type(v) == "function" or type(v) == "userdata" or not ok then e[k] = nil end
            end
            out[#out + 1] = e
        end
        for _, c in ipairs(f.children) do
            if c.shown and not (__hideZeroAlpha and c.alpha == 0) then walk(c, clip, own) end
        end
    end
    if root.shown and not (__hideZeroAlpha and root.alpha == 0) then walk(root, nil, 0) end
    return out
end
"""

_DEFAULTS = (("file", None), ("vc", None), ("color", None), ("tc", None), ("clip", None), ("htile", False), ("vtile", False),
             ("slice", None), ("filter", None), ("groups", []), ("sub", 0), ("order", 0), ("text", None), ("tcolor", None), ("size", 12))


def swap_lua(pick: str, toggles: dict | None = None) -> str:
    """What the client does once, at ADDON_LOADED, after every file has run: the saved pick is applied (the token tables are written
    in place, then every bound colour table), so a colour a module copied at file scope keeps Synthwave's unless it was bound."""
    sets = ['Config.Set("theme.id", "%s")' % pick]
    for key, value in (toggles or {}).items():
        sets.append('Config.Set("theme.%s", %s)' % (key, "true" if value else "false"))
    return "local Config = FS.Config " + " ".join(sets) + " FS.ThemeTokens.Apply()"


def world(pick: str, toggles: dict | None = None, ppu: float | None = None, files: tuple = (), pre: str = ""):
    """The client in the order it runs: the real theme files and the real frame helper files with Synthwave in force, the
    stand-ins, `pre` (Lua a scene's files need at load, such as the client calls a module asks while it loads), each file of
    `files` (a path under forever-stuwave without .lua), and only then the pick applied. Returns (lua, errors): the files' own
    load errors, which a scene may live with."""
    lua, errors = S.frames_world("synth", None)
    if ppu is not None:
        lua.execute("FS.FrameHelpers.PixelsPerUnit = function() return %r end" % ppu)
    lua.execute(STANDINS)
    lua.execute(LOGIN)
    lua.execute(FAST_DUMP)
    if pre:
        lua.execute(pre)
    for name in files:
        lua.globals().src_tmp = TT.read(MODULES / (name + ".lua"))
        try:
            lua.execute(f'local c, e = loadstring(src_tmp, "{name}") if not c then error(e) end c("forever-stuwave", FS)')
        except LuaError as err:
            errors.append((name, str(err).split("\n")[0]))
    if pick != "synth":
        lua.execute(swap_lua(pick, toggles))
        if lua.eval("FS.Theme.themeId") != pick:
            errors.append(("swap", "the theme in force is " + str(lua.eval("FS.Theme.themeId")) + ", not " + pick))
    return lua, errors


def login(lua):
    lua.execute("__login()")


def dump_all(lua, root: str = "UIParent") -> list:
    """Every region of the shown frames under `root` (see FAST_DUMP), with the recorder's defaults filled in."""
    out = []
    for e in S.TM.py(lua.eval(f"__dumpShown({root})")):
        for key, default in _DEFAULTS:
            e.setdefault(key, default)
        out.append(e)
    return out


def scene_sha(entries: list) -> str:
    return S.scene_sha(entries)


def render(entries: list, region: tuple, scale: int):
    return S.render_region(entries, region, scale)


def sheet(images: list, columns: int, pad: int = 8):
    return S.sheet(images, columns, pad)


def save(image, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return path


def name_of(entry) -> str:
    f = entry.get("file")
    return Path(f.replace("\\", "/")).name if isinstance(f, str) else ""


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---- the scenes: one per surface, each the real module files driven through their own entry points ------------------------------

MINIMAP_SETUP = r"""
-- the addon tray open: the key row, the toggle and the slab under it
local t = Minimap.fsTrayToggle
if t then t:Show() end
for _, fn in ipairs(FS.Layout._rescaleCallbacks or {}) do pcall(fn) end
"""

BARS_SETUP = r"""
local b = FS.dataBar
if b then b:Show() end
local x = _G.ForeverSTUwaveXPBar
if x then x:Show() end
"""

# what Buffs.CreateAuraButton does: a frame with the icon, SkinButton (chamfer 4), then SeatAuraTile; three tile colours
AURA_SETUP = r"""
local x = 20
local colors = { Theme.COLOR_BORDER, { 0.2, 0.8, 0.3, 1 }, { 0.925, 0.286, 0.6, 1 } }
for i = 1, 3 do
    local button = CreateFrame("Frame", nil, UIParent)
    button:SetSize(32, 32)
    button:SetPoint("TOPLEFT", UIParent, "TOPLEFT", x, -20)
    button.rect = { l = x, t = 20, w = 32, h = 32 }
    local icon = button:CreateTexture(nil, "ARTWORK")
    icon:SetAllPoints(button)
    icon:SetColorTexture(0.7, 0.5, 0.2, 1)
    button.icon = icon
    local count = button:CreateFontString(nil, "OVERLAY")
    Theme.ApplyMono(count, 10)
    button.count = count
    local duration = button:CreateFontString(nil, "OVERLAY")
    Theme.ApplyMono(duration, 9)
    button.duration = duration
    Theme.SkinButton(button, { count = count, chamfer = 4, borderColor = colors[i] })
    FS.FrameHelpers.SeatAuraTile(button)
    count:SetText("3")
    duration:SetText("12m")
    x = x + 44
end
"""

# the pet panel as the Style tab draws it (PetDock's preview chrome)
PET_SETUP = r"""
FS.PetCastBar = FS.PetCastBar or { NewPreview = function(parent)
    local f = CreateFrame("Frame", nil, parent)
    f:SetSize(198, 26)
    local P = { frame = f }
    function P.Restyle(state) P.state = state end
    return P
end }
local made = FS.PetFrame.NewStylePreview(UIParent)
made.Restyle()
made.frame:ClearAllPoints()
made.frame:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 20, -20)
made.frame.rect = { l = 20, t = 20, w = made.frame:GetWidth(), h = made.frame:GetHeight() }
"""

BUGREPORT_SETUP = r"""
local BR = FS.BugReport
BR.ShowFrame("report line one\nreport line two\nreport line three", "copy ready")
local f = BR.GetFrame()
f:ClearAllPoints()
f:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 20, -20)
f.rect = { l = 20, t = 20, w = 640, h = 440 }
f:Show()
"""

# the client calls the combo pips ask while the file loads and when they seat
COMBO_PRE = r"""
C_NamePlate = C_NamePlate or {}
FS.framesByUnit = FS.framesByUnit or {}
FS.IsSecret = FS.IsSecret or function() return false end
function UnitClass() return "Rogue", "ROGUE" end
function UnitExists(u) return u == "target" end
function UnitCanAttack() return true end
function UnitIsDead() return false end
function UnitIsUnit(a, b) return a == "nameplate1" and b == "target" end
function UnitPower() return 3 end
function UnitPowerType() return 4 end
"""

# a plate root with a bar on it, the target's, and the pips hung under it
COMBO_SETUP = r"""
local root = CreateFrame("Frame", nil, UIParent)
root:SetSize(110, 14)
root:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 40, -30)
root.rect = { l = 40, t = 30, w = 110, h = 14 }
local bar = root:CreateTexture(nil, "ARTWORK")
bar:SetAllPoints(root)
bar:SetColorTexture(0.3, 0.3, 0.3, 1)
FS.framesByUnit.nameplate1 = root
FS.NameplateCombo.Refresh()
"""

# the Nameplates page's preview band: the page's own builders need a window, so these are a small stand-in for it (a content
# frame, a band on it, labels, outlines); the page file and the plate module that feeds it are the real ones
PLATES_PRE = r"""
C_NamePlate = C_NamePlate or {}
local Theme = FS.Theme
local C = { violet = Theme.COLOR_BORDER, pink = Theme.COLOR_HEALTH, muted = Theme.COLOR_MUTED, line = Theme.COLOR_BAR_BORDER }
local CW = { C = C, Spec = { SMALL = 10, Q_GAP = 4 }, D = { CONTENT_W = 640 } }
CW.UI = {
    Band = function(content, height)
        local b = CreateFrame("Frame", nil, content)
        b:SetPoint("TOPLEFT", content, "TOPLEFT", 0, 0)
        b:SetPoint("TOPRIGHT", content, "TOPRIGHT", 0, 0)
        b:SetHeight(height)
        return b
    end,
    HelpIcon = function(parent) local f = CreateFrame("Frame", nil, parent) f:SetSize(12, 12) return f end,
    Section = function() end, Slider = function() end, Toggle = function() end, Segmented = function() end,
}
CW.I = {
    Label = function(parent, text, size, color)
        local fs = parent:CreateFontString(nil, "OVERLAY")
        Theme.ApplyMono(fs, size or 10)
        fs:SetText(text)
        return fs
    end,
    Outline = function(frame, color, w)
        local pieces = {}
        for _, spec in ipairs({ { "TOPLEFT", "TOPRIGHT", nil, w }, { "BOTTOMLEFT", "BOTTOMRIGHT", nil, w },
            { "TOPLEFT", "BOTTOMLEFT", w, nil }, { "TOPRIGHT", "BOTTOMRIGHT", w, nil } }) do
            local t = frame:CreateTexture(nil, "BORDER")
            t:SetColorTexture(color[1], color[2], color[3], color[4] or 1)
            t:SetPoint(spec[1], frame, spec[1], 0, 0)
            t:SetPoint(spec[2], frame, spec[2], 0, 0)
            if spec[3] then t:SetWidth(spec[3]) end
            if spec[4] then t:SetHeight(spec[4]) end
            pieces[#pieces + 1] = t
        end
        return pieces
    end,
}
CW.On = function() end
CW.RegisterCategory = function(def) CW.category = def end
FS.ConfigWindow = CW
"""

PLATES_SETUP = r"""
local content = CreateFrame("Frame", nil, UIParent)
content:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 20, -20)
content:SetSize(640, 150)
content.rect = { l = 20, t = 20, w = 640, h = 150 }
FS.ConfigWindow.category.tabs[1].build(content)
"""

# name -> the files it loads, the Lua that sets it up, the region it is drawn from (l, t, w, h) and the enlargement
SCENES = {
    "minimap": dict(files=("Modules/Minimap/Minimap",), setup=MINIMAP_SETUP, region=(80, 40, 300, 300), scale=3),
    "bars": dict(files=("Modules/DataBars/DataBar", "Modules/DataBars/XPBar"), setup=BARS_SETUP, region=(0, 1402, 420, 38), scale=3),
    "aura": dict(files=(), setup=AURA_SETUP, region=(10, 10, 150, 54), scale=5),
    "pet": dict(files=("Modules/Pet/PetLayout", "Modules/Pet/PetPolish", "Modules/Pet/PetFrame", "Modules/Pet/PetDock",
                       "Modules/Pet/PetActionBar"), setup=PET_SETUP, region=(10, 10, 370, 88), scale=3),
    "bugreport": dict(files=("Modules/Diagnostics/BugReport",), setup=BUGREPORT_SETUP, region=(10, 10, 660, 460), scale=2),
    "combo": dict(files=("Modules/Nameplates/NameplateCombo",), pre=COMBO_PRE, setup=COMBO_SETUP, region=(30, 20, 130, 60), scale=6),
    "plates": dict(files=("Modules/Nameplates/Nameplates", "Modules/Config/ConfigPagePlates"), pre=PLATES_PRE, setup=PLATES_SETUP,
                   region=(10, 10, 660, 160), scale=2),
}


def build_scene(name: str, pick: str):
    """One surface under one pick: (lua, entries, load errors, setup error or None)."""
    sc = SCENES[name]
    p, toggles = PICKS[pick]
    lua, errors = world(p, toggles, files=sc["files"], pre=sc.get("pre", ""))
    login(lua)
    failure = None
    try:
        lua.execute(sc["setup"])
    except LuaError as err:
        failure = str(err).split("\n")[0]
    return lua, dump_all(lua), errors, failure


def scene_image(name: str, entries: list, region: tuple | None = None, scale: int | None = None):
    sc = SCENES[name]
    return render(entries, region or sc["region"], scale or sc["scale"])
