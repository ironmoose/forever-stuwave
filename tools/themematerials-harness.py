#!/usr/bin/env python3
"""Checks for the theme materials (Core/ThemeMaterials.lua) and the art they draw (tools/assets/generate_theme_materials.py).

Runs the real Theme.lua, ThemeTokens.lua, ThemeChromeData.lua and ThemeMaterials.lua headless against a RECORDING stub of the
client (every texture keeps its file, anchors, size, tex coords, tint, blend mode, tiling flags and animation groups; NOT the
client) and pins:

  * THE PALETTES: Shades, Minimalist (Tokyo Night night), Viking (Hearth iron), Runestone, Ice and Fire hold the hex values of
    mockups/theme-materials-2026-11-26.html (read out of it where it prints them, else checked to appear in it)
  * SYNTHWAVE IS UNTOUCHED: no texture, frame or call of the materials for the default pick, no glow scale, and a scene through
    the Theme.lua builders (panel chrome, buttons, glow, corners, pill caps) hashes to the value the file had BEFORE this work
  * Shades, Minimalist: only a button face (Shades also a thinner tab foot); no plate material at all
  * Fire, Ice, Viking, Runestone: what each plate and the Console draw, every piece a real baked file that exists, is a power of
    two TGA and resolves through Theme.Tex; the theme's own shapes (blade, stair) still wear their corners
  * EVERY SWITCH HIDES ITS EFFECT: embers, flicker, snow, glint sweep and rune glow each build nothing (no particle, no group)
    with their own switch off, and the master Animations switch drops all of them
  * THE RUNE BAND: the Console tab grows by exactly 8 px, the runes sit strictly between the top line and the hairline, clear
    of the diagonal, the right border, the bracket and the key row; Console.KeyRect (the keys) does not move
  * Minimalist is cut by default and wears the square set ("minisq") only with its option; the Viking colourways are two entries
  * a preview PNG per theme (debug/lanes-2026-11-26/theme-build-<theme>.png) composited from the recorded layout and the real
    baked TGAs, for a person to read against the mockup

    python3 tools/themematerials-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"
MOCKUPS = Path(os.environ.get("FS_MOCKUPS_DIR", ROOT / "mockups"))
MOCKUP = MOCKUPS / "theme-materials-2026-11-26.html"
THEMES_DIR = ADDON / "Media/Textures/themes"
MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
PREVIEW_DIR = ROOT / "debug" / "lanes-2026-11-26"
MATERIALS = ADDON / "Core/ThemeMaterials.lua"
CONSOLE = ADDON / "Modules/ActionBars/Console.lua"

try:
    from lupa.luajit21 import LuaError, LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TT = _load("themetokens_harness", "themetokens-harness.py")

# the themes the Theme page offers, and the pick each preview and each check is made under
THEMES = ["synth", "viking", "runestone", "classic", "keep", "tome", "shades", "ice", "fire", "mini"]
EXTRA_PICKS = {"minisq": ["mini", {"square": True}]}   # Minimalist with its square corners option

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


def mockup_text() -> str:
    return MOCKUP.read_text(encoding="utf-8")


# ---- the recording client --------------------------------------------------------------------------------------------------

RECORDER = r"""
-- A recording stand in for the client's frames: every texture keeps what was asked of it. y is DOWN in every rect (the
-- client's offsets are y up, solved here).
__degrades = {}
local FR = {
    TOPLEFT = { 0, 0 }, TOP = { .5, 0 }, TOPRIGHT = { 1, 0 }, LEFT = { 0, .5 }, CENTER = { .5, .5 },
    RIGHT = { 1, .5 }, BOTTOMLEFT = { 0, 1 }, BOTTOM = { .5, 1 }, BOTTOMRIGHT = { 1, 1 },
}
local Tex, Frame, Group = {}, {}, {}
Tex.__index, Frame.__index, Group.__index = Tex, Frame, Group
local rectOf

local function solve(c, size)
    if #c >= 2 and c[1][1] ~= c[2][1] then
        local len = (c[2][2] - c[1][2]) / (c[2][1] - c[1][1])
        return c[1][2] - c[1][1] * len, len
    end
    local len = size or 0
    return c[1][2] - c[1][1] * len, len
end

function rectOf(o)
    if o.rect then return o.rect end
    if #o.points == 0 then return rectOf(o.parent) end
    local xs, ys = {}, {}
    for _, p in ipairs(o.points) do
        local R = rectOf(p[2])
        local f, rf = FR[p[1]], FR[p[3]]
        xs[#xs + 1] = { f[1], R.l + rf[1] * R.w + p[4] }
        ys[#ys + 1] = { f[2], R.t + rf[2] * R.h - p[5] }
    end
    local l, w = solve(xs, o.w)
    local t, h = solve(ys, o.h)
    return { l = l, t = t, w = w, h = h }
end

local function common(C)
    function C:SetPoint(point, rel, relPoint, x, y) self.points[#self.points + 1] = { point, rel or self.parent, relPoint or point, x or 0, y or 0 } end
    function C:ClearAllPoints() self.points = {} end
    function C:SetSize(w, h) self.w, self.h = w, h end
    function C:SetWidth(w) self.w = w end
    function C:SetHeight(h) self.h = h end
    function C:SetAllPoints() self.points = {} end
    function C:Show() self.shown = true end
    function C:Hide() self.shown = false end
    function C:SetShown(v) self.shown = v and true or false end
    function C:IsShown() return self.shown end
    function C:SetAlpha(a) self.alpha = a end
    function C:GetAlpha() return self.alpha end
    function C:GetWidth() return rectOf(self).w end
    function C:GetHeight() return rectOf(self).h end
    function C:SetSnapToPixelGrid() end
    function C:EnableMouse() end
    function C:SetFrameLevel() end
    function C:GetParent() return self.parent end
    function C:CreateAnimationGroup()
        local g = setmetatable({ anims = {}, playing = false }, Group)
        self.groups[#self.groups + 1] = g
        return g
    end
end
common(Tex)
common(Frame)

function Group:SetLooping(v) self.looping = v end
function Group:Play() self.playing = true end
function Group:Stop() self.playing = false end
function Group:CreateAnimation(kind)
    local a = { kind = kind }
    function a:SetFromAlpha(v) self.from = v end
    function a:SetToAlpha(v) self.to = v end
    function a:SetDuration(v) self.dur = v end
    function a:SetOrder(v) self.order = v end
    function a:SetOffset(x, y) self.ox, self.oy = x, y end
    function a:SetStartDelay(v) self.delay = v end
    function a:SetSmoothing(v) self.smoothing = v end
    self.anims[#self.anims + 1] = a
    return a
end

function Tex:SetTexture(path, hw, vw, filter) self.file, self.color, self.wrapH, self.wrapV, self.filter = path, nil, hw, vw, filter end
function Tex:SetColorTexture(r, g, b, a) self.color, self.file = { r, g, b, a or 1 }, nil end
function Tex:SetTexCoord(...) self.tc = { ... } end
function Tex:SetVertexColor(r, g, b, a) self.vc = { r, g, b, a or 1 } end
function Tex:SetDesaturated(v) self.desat = v and 1 or 0 end
function Tex:SetDesaturation(v) self.desat = v end
function Tex:SetBlendMode(m) self.blend = m end
function Tex:SetHorizTile(v) self.htile = v end
function Tex:SetVertTile(v) self.vtile = v end
function Tex:SetTextureSliceMargins(l, t, r, b) self.slice = { l, t, r, b } end
function Tex:SetTextureSliceMode(m) self.sliceMode = m end

function Frame:CreateTexture(name, layer, template, sub)
    local t = setmetatable({ kind = "Texture", parent = self, points = {}, groups = {}, shown = true, alpha = 1, blend = "BLEND",
        vc = { 1, 1, 1, 1 }, layer = layer or "ARTWORK", sub = sub or 0, order = #self.regions + 1 }, Tex)
    self.regions[#self.regions + 1] = t
    return t
end
function Frame:SetClipsChildren(v) self.clips = v end
-- A post-hook on a script (the client keeps every hook, in order); __resize plays what the engine does when a frame is sized.
function Frame:HookScript(name, fn)
    self.hooks = self.hooks or {}
    self.hooks[name] = self.hooks[name] or {}
    self.hooks[name][#self.hooks[name] + 1] = fn
end
function __resize(f, w, h)
    f.rect = { l = f.rect and f.rect.l or 0, t = f.rect and f.rect.t or 0, w = w, h = h }
    for _, fn in ipairs((f.hooks and f.hooks.OnSizeChanged) or {}) do fn(f, w, h) end
end

function __newFrame(w, h, parent)
    local f = setmetatable({ kind = "Frame", parent = parent, points = {}, groups = {}, regions = {}, children = {}, shown = true,
        alpha = 1 }, Frame)
    if w then f.rect = { l = 0, t = 0, w = w, h = h } end
    if parent then parent.children[#parent.children + 1] = f end
    return f
end
function CreateFrame(kind, name, parent) return __newFrame(nil, nil, parent) end
function __install_degrade() FS.LogDegradeOnce = function(key, msg) __degrades[#__degrades + 1] = key .. ": " .. tostring(msg) end end

-- Everything under `root`, flat: { file, color, vc, alpha, blend, htile, vtile, tc, rect, shown, layer, sub, groups, clip }
function __dump(root)
    local out = {}
    local function walk(f, shown, outer, depth)
        local here = shown and f.shown
        local clip = (f.clips and rectOf(f)) or outer
        for _, t in ipairs(f.regions) do
            local R = rectOf(t)
            local groups = {}
            for _, g in ipairs(t.groups) do
                local anims = {}
                for _, a in ipairs(g.anims) do
                    anims[#anims + 1] = { kind = a.kind, from = a.from, to = a.to, dur = a.dur, order = a.order, ox = a.ox, oy = a.oy,
                        delay = a.delay }
                end
                groups[#groups + 1] = { looping = g.looping, playing = g.playing, anims = anims }
            end
            out[#out + 1] = { file = t.file, color = t.color, vc = t.vc, desat = t.desat, alpha = t.alpha, blend = t.blend, htile = t.htile,
                vtile = t.vtile, tc = t.tc, l = R.l, t = R.t, w = R.w, h = R.h, shown = here and t.shown, layer = t.layer,
                sub = t.sub, order = t.order, groups = groups, slice = t.slice, wrapH = t.wrapH, filter = t.filter,
                clip = clip and { l = clip.l, t = clip.t, w = clip.w, h = clip.h } or nil, depth = depth }
        end
        for _, c in ipairs(f.children) do
            walk(c, here, clip, depth + 1)
        end
    end
    walk(root, true, nil, 0)
    return out
end

-- A part of the Console the materials may touch: it counts every call made to it.
function __probe()
    local p = { calls = {}, argcalls = {} }
    return setmetatable(p, { __index = function(t, name)
        return function(self, ...)
            t.calls[#t.calls + 1] = name
            t.argcalls[#t.argcalls + 1] = { name = name, ... }
            return self
        end
    end })
end
"""


def py(o):
    """A Lua table out of lupa as plain Python (a sequence 1..n becomes a list)."""
    if o is None or isinstance(o, (str, int, float, bool)):
        return o
    if hasattr(o, "items"):
        items = {k: py(v) for k, v in o.items()}
        if not items:
            return []
        if all(isinstance(k, int) for k in items) and sorted(items) == list(range(1, len(items) + 1)):
            return [items[i] for i in range(1, len(items) + 1)]
        return items
    return o


def settings_of(pick: str, toggles: dict | None = None) -> str:
    s = '{ ["theme.id"] = "%s"' % pick
    for k, v in (toggles or {}).items():
        s += ', ["theme.%s"] = %s' % (k, "true" if v else "false")
    return s + " }"


def mat_world(pick: str, toggles: dict | None = None) -> "LuaRuntime":
    """The real Theme, Tokens and chrome manifest with ThemeMaterials.lua loaded after them, ADDON_LOADED fired for `pick`, and
    the recording client installed."""
    lua = TT.world(
        TT.profile(settings_of(pick, toggles)),
        extra='files[#files + 1] = { "ThemeMaterials.lua", __src_materials }',
    ) if False else None
    lua = TT.new_lua()
    lua.globals().src_theme = TT.read(TT.THEME)
    lua.globals().src_layout = TT.read(TT.LAYOUT)
    lua.globals().src_config = TT.read(TT.CONFIG)
    lua.globals().src_tokens = TT.read(TT.TOKENS)
    lua.globals().src_chrome = TT.read(TT.CHROME)
    lua.globals().src_materials = TT.read(MATERIALS)
    lua.execute(
        f"""
        local db = {TT.profile(settings_of(pick, toggles))}
        local files = {{ {{ "Theme.lua", src_theme }}, {{ "Layout.lua", src_layout }}, {{ "Config.lua", src_config }},
            {{ "ThemeChromeData.lua", src_chrome }}, {{ "ThemeTokens.lua", src_tokens }}, {{ "ThemeMaterials.lua", src_materials }},
            {{ "ADDON_LOADED" }} }}
        FS = __boot(files, db)
        Theme, Tokens, Config, Mats = FS.Theme, FS.ThemeTokens, FS.Config, FS.ThemeMaterials
        """
    )
    lua.execute(RECORDER)
    lua.execute("__install_degrade()")
    return lua


def pick_world(name: str) -> "LuaRuntime":
    if name in EXTRA_PICKS:
        pick, toggles = EXTRA_PICKS[name]
        return mat_world(pick, toggles)
    return mat_world(name)


# ---- the Console geometry (the real Console.Compute over the real ActionBars geometry) ----------------------------------------

_GEOMETRY: dict | None = None
_CONSOLE_BASE: dict | None = None


def console_modules():
    return _load("console_harness", "console-harness.py")


def real_geometry() -> dict:
    """The ActionBars geometry at design scale 1, from the real ActionBars.lua booted the way console-harness boots it."""
    global _GEOMETRY
    if _GEOMETRY is None:
        ch = console_modules()
        lua = ch.abh.boot(ch.make_prelude(1.0), extra=("Modules/ActionBars/Console.lua",))
        g = lua.eval("FS.ActionBars.geometry")
        half = g["halfX"]
        _GEOMETRY = {k: g[k] for k in ("fieldLeft", "fieldRight", "fieldTop", "fieldBottom", "btnSize", "rowPitch", "btnPitch",
                                       "btnX0", "spineX")}
        _GEOMETRY["halfX"] = [half[1], half[2]]
    return _GEOMETRY


def lua_literal(v) -> str:
    if isinstance(v, dict):
        return "{ " + ", ".join(f"[{k!r}] = {lua_literal(x)}" for k, x in v.items()) + " }"
    if isinstance(v, (list, tuple)):
        return "{ " + ", ".join(lua_literal(x) for x in v) + " }"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return repr(v)


def console_layout(rune_band: int, keys: int | None = None) -> dict:
    """Console.Compute's answer for the real geometry with a theme asking for `rune_band` design px of tab, read out of the
    real Console.lua (the layout is pure arithmetic, so no frame is built)."""
    ch = console_modules()
    prelude = ch.make_prelude(1.0) + f"\nFS.Theme.look = {{ runeBand = {rune_band} }}\n"
    lua = ch.abh.boot(prelude, extra=("Modules/ActionBars/Console.lua",))
    lay = py(lua.eval("FS.Console.layout"))
    lay["TH"] = lua.eval("FS.Console.C.TH")
    lay["FOOT"] = lua.eval("FS.Console.C.FOOT")
    lay["keyRects"] = [py(lua.eval(f"FS.Console.KeyRect({i}, 1)")) for i in range(10)]
    lay["tabHeight"] = lua.eval("FS.Console.TabHeight()")
    lay["btn"] = lua.eval("FS.Console.layout.btn")
    return lay


# ---- seating the materials on a plate and on the Console ------------------------------------------------------------------

PLATE_SIZES = {"chat": (510, 310), "unit": (240, 64), "panel": (300, 150)}


ENTRY_KEYS = {"file": None, "color": None, "tc": None, "clip": None, "htile": False, "vtile": False, "slice": None,
              "filter": None, "wrapH": None, "groups": [], "sub": 0, "order": 0, "depth": 0}


def entries_of(lua, root: str) -> list:
    out = []
    for e in py(lua.eval(f"__dump({root})")):
        for k, v in ENTRY_KEYS.items():
            e.setdefault(k, v)
        out.append(e)
    return out


def plate(lua, kind: str):
    w, h = PLATE_SIZES[kind]
    lua.execute(f"__plate = __newFrame({w}, {h}) Mats.Plate(__plate, '{kind}')")
    return entries_of(lua, "__plate"), lua.eval("__plate.fsMaterials")


def seat_console(lua, lay: dict):
    """Runs M.SeatConsole over a recording `art` frame and recording parts, as Console.lua does at the end of a seating."""
    L = {k: v for k, v in lay.items() if not isinstance(v, (list, dict)) or k in ("field",)}
    lua.globals().L_src = lua.table_from(L, recursive=True)
    lua.execute(
        """
        L = L_src
        __art = __newFrame(L.w, L.h)
        __parts = { foot = __probe(), lineTabTop = __probe(), fillTL = __probe(), fillBR = __probe(),
            screws = { { disc = __probe(), slash = __probe() }, { disc = __probe(), slash = __probe() } } }
        for _, key in ipairs({ "haloTL", "haloTop", "haloTop2", "gapHalo", "haloTabTop", "haloTR", "haloRight", "haloBR",
            "haloBottom", "haloBL", "haloLeft" }) do __parts[key] = __probe() end
        Mats.SeatConsole(L, __art, __parts)
        """
    )
    return entries_of(lua, "__art")


def file_of(entry) -> str | None:
    f = entry.get("file")
    return f if isinstance(f, str) else None


def on_disk(path: str) -> Path:
    """The file a Lua media path names."""
    rel = path.split("Textures\\", 1)[1].replace("\\", "/")
    return ADDON / "Media/Textures" / rel


def materials_of(entries: list) -> list:
    """The entries whose file is one of the theme's baked pieces (a themes\\<dir>\\ path)."""
    return [e for e in entries if file_of(e) and "\\themes\\" in file_of(e)]


# ---- checks: palettes -----------------------------------------------------------------------------------------------------

SLOTS = TT.SLOTS
TOKEN_OF = TT.TOKEN_OF


def palette_check(pick: str, want: dict, alpha: float | None = None, tol: float = 1e-9):
    lua = mat_world(pick)
    for slot, name in TOKEN_OF.items():
        hexv = want[slot]
        got = lua.eval(f"(function() local v = Theme.{name} return {{ v[1], v[2], v[3], v[4] }} end)()")
        for i, want_c in enumerate(TT.hexnum(hexv)):
            assert abs(got[i + 1] - want_c) <= tol, f"{pick} {name} channel {i}: {got[i + 1]} vs {want_c} ({hexv})"
    if alpha is not None:
        got_a = lua.eval("Theme.COLOR_BG[4]")
        assert abs((got_a if got_a is not None else 1) - alpha) < 1e-9, f"{pick} plate alpha {got_a}"


@check
def shades_holds_the_mockup_palette():
    text = mockup_text()
    block = text[text.index("Palette (Shades vs Synthwave)"):]
    block = block[:block.index("</div>")]
    want = {}
    m = re.search(r"plate (#[0-9a-f]{6})@(\d+)%", block)
    want["plate"], alpha = m[1], int(m[2]) / 100
    for slot in SLOTS[1:]:
        m = re.search(r"\b" + slot + r" (#[0-9a-f]{6}) vs", block)
        assert m, f"the mockup prints no Shades {slot}"
        want[slot] = m[1]
    palette_check("shades", want, alpha)


@check
def minimalist_holds_tokyo_night():
    text = mockup_text()
    at = text.index("name:'Tokyo Night'")
    block = text[at:text.index("map:{", at)]
    want = {}
    for slot in SLOTS:
        m = re.search(r"[ ,{]" + slot + r":'(#[0-9a-f]{6})'", block)
        assert m, f"the mockup's Tokyo Night has no {slot}"
        want[slot] = m[1]
    palette_check("mini", want, 1.0)
    lua = mat_world("mini")
    for line in ("COLOR_BORDER",):
        assert lua.eval(f"Theme.{line}[1]") is not None


# Hearth iron, Runestone, Ice and Fire are the PICKED sections of the mockup: each hex must be printed in it
PINNED = {
    "viking": ({"plate": "#0f0e0d", "line": "#a07a44", "track": "#0c0b0a", "edge": "#6e5330", "acc": "#caa06a", "hp": "#c23a40",
                "mp": "#6f9ec0", "caretH": "#ff7a6a", "caretP": "#cfe9ff", "tgt": "#c0392b", "gold": "#e0b955", "mut": "#a89678",
                "cast": "#c9a24a"}, 0.94),
    "runestone": ({"plate": "#1d1e22", "line": "#8d9199", "track": "#0c0b0a", "edge": "#6b6f78", "acc": "#c9ccd2", "hp": "#c23a40",
                   "mp": "#6f9ec0", "caretH": "#ff7a6a", "caretP": "#cfe9ff", "tgt": "#c0392b", "gold": "#e0b955", "mut": "#9aa0aa",
                   "cast": "#c9a24a"}, 0.94),
    "ice": ({"plate": "#06122a", "line": "#9ff0ff", "track": "#050d1b", "edge": "#2a5a8a", "acc": "#c8faff", "hp": "#9ff0ff",
             "mp": "#4d7dff", "caretH": "#ffffff", "caretP": "#d9e8ff", "tgt": "#7fa8ff", "gold": "#e6f7ff", "mut": "#8fb0cc",
             "cast": "#c8faff"}, 0.88),
    "fire": ({"plate": "#1c0a06", "line": "#ff6a1f", "track": "#120503", "edge": "#6b2410", "acc": "#ffb648", "hp": "#ff3d1f",
              "mp": "#ffd23f", "caretH": "#fff1b0", "caretP": "#fff1b0", "tgt": "#ffd23f", "gold": "#ffd23f", "mut": "#c09070",
              "cast": "#ff8a2a"}, 0.90),
}
# the slots the mockup does not print for a theme (a colour the page derives): checked against the palette above only
DERIVED = {"viking": {"track", "caretH", "caretP", "tgt", "mut", "cast"}, "runestone": {"track", "caretH", "caretP", "tgt", "mut", "cast"},
           "ice": {"track", "caretH", "caretP", "tgt", "gold", "mut"}, "fire": {"track", "caretH", "caretP", "tgt", "mut", "cast"}}


@check
def viking_runestone_ice_and_fire_hold_their_palettes_and_the_mockup_prints_them():
    text = mockup_text().lower()
    for pick, (want, alpha) in PINNED.items():
        palette_check(pick, want, alpha)
        for slot in ("plate", "line", "edge", "acc", "hp", "mp", "gold"):
            if slot in DERIVED[pick]:
                continue
            assert want[slot] in text, f"{pick} {slot} {want[slot]} is not in the mockup"
    for hexv in ("#0f0e0d", "#a07a44", "#6e5330", "#c23a40", "#6f9ec0", "#1d1e22", "#8d9199", "#6b6f78", "#c9ccd2"):
        assert hexv in text, f"the mockup's Viking colour {hexv} moved"


@check
def the_theme_entries_are_viking_and_runestone_not_one_with_a_variant():
    lua = mat_world("synth")
    order = list(py(lua.eval("Tokens.ORDER")))
    # Shades left the picker: it is the 0 % end of Synthwave's Neon slider
    assert order == ["synth", "viking", "runestone", "classic", "keep", "tome", "ice", "fire", "mini"], order
    for pick in ("viking", "runestone"):
        w = mat_world(pick)
        assert w.eval("Theme.materialsId") == pick and w.eval("Theme.chromeKey") == pick, pick
        assert w.eval("Theme.look.runeBand") == 8 and w.eval("Theme.look.shape.kind") == "stair", pick
    assert mat_world("viking").eval("Theme.consoleFill.top[1]") != mat_world("runestone").eval("Theme.consoleFill.top[1]")


@check
def minimalist_is_cut_by_default_and_wears_the_square_set_with_its_option():
    cut = mat_world("mini")
    assert cut.eval("Theme.chromeKey") == "mini" and cut.eval("Theme.IsShaped()") is False
    assert cut.eval("Theme.look.shape.kind") == "cut"
    sq = mat_world("mini", {"square": True})
    assert sq.eval("Theme.chromeKey") == "minisq" and sq.eval("Theme.materialsId") == "mini"
    assert sq.eval("Theme.IsShaped()") is True and sq.eval("Theme.look.shape.kind") == "none"
    # the option is Minimalist's alone
    for other in ("synth", "shades", "ice", "fire", "viking", "runestone"):
        w = mat_world(other, {"square": True})
        assert w.eval("Theme.chromeKey") == other, other
    # flat, 1 px, nothing alive
    for name in ("glow", "scan", "anim", "caret", "march", "glint", "blink", "rune", "ember", "snow", "flick", "shine"):
        assert cut.eval(f"Theme.fx.{name}") is False, name


# ---- checks: Synthwave and the quiet themes draw nothing of the materials --------------------------------------------------


@check
def synthwave_draws_no_material_and_touches_nothing():
    lua = mat_world("synth")
    assert lua.eval("Theme.materialsId") == "synth" and lua.eval("Theme.fx.glowScale") is None
    assert lua.eval("Theme.texMap") is None and lua.eval("Theme.consoleFill") is None
    for kind in PLATE_SIZES:
        entries, built = plate(lua, kind)
        assert entries == [] and not built, (kind, entries)
    lay = console_layout(0)
    entries = seat_console(lua, lay)
    assert entries == [], entries
    calls = py(lua.eval("(function() local n = 0 for k, p in pairs(__parts) do if k ~= 'screws' then n = n + #p.calls end end return n end)()"))
    assert calls == 0, "Synthwave must leave every Console part alone"
    assert lua.eval("next(Mats.state.pieces)") is None and lua.eval("next(Mats.state.pools)") is None
    assert lua.eval("#__degrades") == 0


@check
def shades_and_minimalist_have_no_plate_material_and_only_their_buttons_and_foot():
    for pick, files in (("shades", {"console_tab_foot.tga", "grid.tga", "slice_cut2_button.tga", "slice_cut2_button_c2.tga",
                                    "slice_cut2_button_c3.tga", "slice_cut2_button_c4.tga"}),):
        lua = mat_world(pick)
        got = set(py(lua.eval("(function() local o = {} for k in pairs(FS.ThemeChrome.%s.files) do o[#o + 1] = k end return o end)()" % pick)))
        assert got == files, (pick, sorted(got ^ files))
        for kind in PLATE_SIZES:
            entries, built = plate(lua, kind)
            assert entries == [], (pick, kind)
    mini = mat_world("mini")
    names = set(py(mini.eval("(function() local o = {} for k in pairs(FS.ThemeChrome.mini.files) do o[#o + 1] = k end return o end)()")))
    assert not any(n.startswith("slice_cut2_fill") or n.startswith("slice_cut2_border") for n in names), "the cut Minimalist keeps Synthwave's cut pieces"
    for kind in PLATE_SIZES:
        assert plate(mini, kind)[0] == []


@check
def shades_glow_is_a_third_and_the_scanline_faint():
    lua = mat_world("shades")
    assert abs(lua.eval("Theme.fx.glowScale") - 0.33) < 1e-9
    assert abs(lua.eval("Theme.GlowScaled(1)") - 0.33) < 1e-9 and abs(lua.eval("Theme.SCANLINE_ALPHA") - 0.08) < 1e-9
    off = mat_world("shades", {"glow": False})
    assert off.eval("Theme.fx.glow") is False
    syn = mat_world("synth")
    assert syn.eval("Theme.GlowScaled(0.7)") == 0.7
    # the Console halo: a third of itself for Shades, gone with the Glow switch, left alone for Synthwave
    lay = console_layout(0)
    seat_console(lua, lay)
    n = lua.eval("(function() local c = 0 for _, k in ipairs({ 'haloTL', 'haloTop', 'haloRight', 'haloLeft' }) do for _, call in ipairs(__parts[k].calls) do if call == 'SetVertexColor' then c = c + 1 end end end return c end)()")
    assert n == 4, "every halo piece is scaled once"
    seat_console(off, lay)
    hidden = off.eval("(function() local c = 0 for _, k in ipairs({ 'haloTL', 'haloTop', 'haloRight', 'haloLeft' }) do for _, call in ipairs(__parts[k].calls) do if call == 'Hide' then c = c + 1 end end end return c end)()")
    assert hidden == 4
    # the gap patch's halo (where the tabs dock) goes with the glow too, so a no glow theme (Runestone) shows no grey strip there
    assert off.eval("(function() for _, call in ipairs(__parts.gapHalo.calls) do if call == 'Hide' then return true end end return false end)()")
    assert not lua.eval("(function() for _, call in ipairs(__parts.gapHalo.calls) do if call == 'Hide' then return true end end return false end)()")


# ---- checks: the files ---------------------------------------------------------------------------------------------------


def tga_info(path: Path) -> tuple[int, int, int]:
    data = path.read_bytes()
    assert len(data) > 18, path
    w, h = data[12] | data[13] << 8, data[14] | data[15] << 8
    return w, h, data[16]


def is_pow2(n: int) -> bool:
    return n > 0 and n & (n - 1) == 0


@check
def every_material_file_exists_is_a_power_of_two_tga_and_resolves_through_theme_tex():
    seen = 0
    for pick in ("fire", "ice", "viking", "runestone", "mini", "shades") + tuple(EXTRA_PICKS):
        lua = pick_world(pick)
        key = lua.eval("Theme.chromeKey")
        names = sorted(py(lua.eval("(function() local o = {} for k in pairs(FS.ThemeChrome.%s.files) do if k:find('^m_') or k:find('^console_tab_foot') then o[#o + 1] = k end end return o end)()" % key)))
        for name in names:
            path = lua.eval(f'Mats.File("{name[:-4]}")')
            assert path, f"{key}: {name} is in the manifest but ThemeMaterials.File does not find it"
            f = on_disk(path)
            assert f.is_file(), f"{key}: {name} is not on disk"
            w, h, bits = tga_info(f)
            assert is_pow2(w) and is_pow2(h), f"{key}/{name} is {w} x {h}"
            assert bits == 32, f"{key}/{name} is {bits} bit"
            # the same file through the swap map every Synthwave media path takes
            assert lua.eval(f'Theme.Tex("{MEDIA.replace(chr(92), chr(92) * 2)}{name}")') == path, f"{key}: Theme.Tex does not resolve {name}"
            seen += 1
    assert seen >= 36, seen


@check
def a_material_the_theme_did_not_bake_is_no_file_and_synthwave_has_none():
    syn = mat_world("synth")
    assert syn.eval('Mats.File("m_heat")') is None
    fire = mat_world("fire")
    assert fire.eval('Mats.File("m_runes")') is None and fire.eval('Mats.File("m_heat")')
    vik, rune = mat_world("viking"), mat_world("runestone")
    assert vik.eval('Mats.File("m_speckle")') is None and rune.eval('Mats.File("m_speckle")')
    assert "\\viking\\" in vik.eval('Mats.File("m_bracket")') and "\\runestone\\" in rune.eval('Mats.File("m_bracket")')


# ---- checks: what each theme's plates draw -------------------------------------------------------------------------------


def files_of(entries) -> set:
    return {Path(file_of(e).replace("\\", "/")).name for e in entries if file_of(e)}


@check
def fire_plates_wear_the_char_heat_and_cracks_and_no_glints():
    for kind in PLATE_SIZES:
        lua = mat_world("fire")
        entries, built = plate(lua, kind)
        assert built
        names = files_of(entries)
        assert {"m_char.tga", "m_heat.tga", "m_cracks_s.tga", "m_ember.tga"} <= names, (kind, names)
        assert "m_glint.tga" not in names, "no plate wears corner glints (live 2026-11-29: stray dots)"
        W, H = PLATE_SIZES[kind]
        # The char is three REPEAT pieces that keep out of the two cut corners (live 2026-11-29: one tile spilled a dark wedge
        # past the diagonal); each piece's texcoords are its rect over 128 units from one shared origin, so they tile seamlessly.
        chars = [e for e in entries if Path(file_of(e).replace("\\", "/")).name == "m_char.tga"]
        assert len(chars) == 3, (kind, len(chars))
        ox = {round(e["tc"][0] * 128 - e["l"], 6) for e in chars}
        oy = {round(e["tc"][2] * 128 - e["t"], 6) for e in chars}
        assert len(ox) == 1 and len(oy) == 1, ("the char pieces do not share one tiling origin", ox, oy)
        x0, y0 = min(e["l"] for e in chars) - 1, min(e["t"] for e in chars) - 1
        c = 6
        for e in chars:
            assert e["wrapH"] == "REPEAT"
            l, t, r, b = e["l"] - x0, e["t"] - y0, e["l"] - x0 + e["w"], e["t"] - y0 + e["h"]
            assert not (r > W - c + 1e-6 and t < c - 1e-6), ("a char piece reaches into the cut top right corner", e)
            assert not (l < c - 1e-6 and b > H - c + 1e-6), ("a char piece reaches into the cut bottom left corner", e)
        corner = [e for e in entries if file_of(e) and file_of(e).endswith("slice_cut2_fill.tga") and e["layer"] == "BACKGROUND"
                  and e["sub"] == 1]
        assert len(corner) == 1 and abs(corner[0]["w"] - (c - 1)) < 1e-6, "the heat carries on into the cut bottom left corner"
        heat = [e for e in entries if Path(file_of(e).replace("\\", "/")).name == "m_heat.tga"]
        assert any(abs(e["t"] + e["h"] - (H - 1)) < 1e-6 for e in heat), "heat rises from the plate foot"
        assert lua.eval("#__degrades") == 0


@check
def ice_plates_wear_rails_mist_icicles_and_the_chat_crystal():
    for kind in PLATE_SIZES:
        lua = mat_world("ice")
        entries, built = plate(lua, kind)
        names = files_of(entries)
        assert {"m_rail.tga", "m_mist.tga", "m_snow.tga"} <= names, (kind, names)
        assert {"m_icicle_m.tga" if kind != "unit" else "m_icicle_s.tga"} <= names, (kind, names)
        rails = [e for e in entries if Path(file_of(e).replace("\\", "/")).name == "m_rail.tga"]
        assert len(rails) == 1, "a dotted rail at the foot only (no head rail on the chat)"
        crystal = [e for e in entries if file_of(e) and file_of(e).endswith("mage_fingers.tga")]
        assert len(crystal) == (1 if kind == "chat" else 0), "the Fingers of Frost cluster only on the chat header"
        for r in rails:
            assert r["h"] == 1 and r["htile"], "1 px rails"
        assert lua.eval("#__degrades") == 0


@check
def viking_and_runestone_plates_wear_the_double_frame_and_its_corners_and_no_wood_or_rivets():
    for pick in ("viking", "runestone"):
        for kind in PLATE_SIZES:
            lua = mat_world(pick)
            entries, built = plate(lua, kind)
            names = files_of(entries)
            assert {"m_frame2.tga", "m_corner.tga", "m_corner_hi.tga"} <= names, (pick, kind, names)
            assert (("m_speckle.tga" in names) == (pick == "runestone")), (pick, "speckle is Runestone's")
            W, H = PLATE_SIZES[kind]
            # the line and its corners are nine-sliced pieces over the whole plate: the engine puts the corner texels
            # on the frame's own pixels at every size and UI scale (a fixed sprite stood a stair off the line)
            for name, margin in (("m_frame2.tga", 10), ("m_corner.tga", 12), ("m_corner_hi.tga", 12)):
                pieces = [e for e in entries if Path(file_of(e).replace("\\", "/")).name == name]
                assert len(pieces) == 1, (name, len(pieces))
                piece = pieces[0]
                assert (round(piece["l"]), round(piece["t"]), round(piece["w"]), round(piece["h"])) == (0, 0, W, H), (name, piece)
                assert piece["slice"] and all(round(m) == margin for m in piece["slice"][:4]), (name, piece["slice"])
            assert "m_bracket.tga" not in names and "m_bracket_hi.tga" not in names, "the fixed 16 px sprites are gone from plates"
            assert not any(n for n in names if "plank" in n or "rivet" in n or "knot" in n), names
            assert not any(e["groups"] for e in entries), "no particles or motion on an iron plate"
            assert lua.eval("#__degrades") == 0


# ---- checks: every switch hides its effect -----------------------------------------------------------------------------------


def particle_entries(entries, file_name: str):
    return [e for e in entries if file_of(e) and Path(file_of(e).replace("\\", "/")).name == file_name]


@check
def embers_and_snow_build_no_particle_with_their_switch_or_the_master_off():
    for pick, sprite, key in (("fire", "m_ember.tga", "ember"), ("ice", "m_snow.tga", "snow")):
        for kind in PLATE_SIZES:
            lua = mat_world(pick)
            on, _ = plate(lua, kind)
            parts = particle_entries(on, sprite)
            assert parts, (pick, kind, "particles when on")
            assert all(g["looping"] == "REPEAT" and g["playing"] for e in parts for g in e["groups"]), "each loops"
            assert all(any(a["kind"] == "Translation" for a in e["groups"][0]["anims"]) for e in parts)
            for toggles in ({key: False}, {"anim": False}):
                lua = mat_world(pick, toggles)
                off, _ = plate(lua, kind)
                assert particle_entries(off, sprite) == [], (pick, kind, toggles)
                # everything else of the plate is still there
                assert len(off) == len(on) - len(parts), (pick, kind, toggles)
        # the Console pools
        lay = console_layout(0)
        lua = mat_world(pick)
        on = seat_console(lua, lay)
        n_on = len(particle_entries(on, sprite))
        assert n_on >= 20, (pick, n_on)
        for toggles in ({key: False}, {"anim": False}):
            lua = mat_world(pick, toggles)
            assert particle_entries(seat_console(lua, lay), sprite) == [], (pick, toggles)


@check
def flicker_and_the_glint_sweep_have_no_animation_with_their_switch_off():
    lay = console_layout(0)
    fire = mat_world("fire")
    seat_console(fire, lay)
    flicks = fire.eval("(function() local n = 0 for k, g in pairs(Mats.state.groups) do if tostring(k):find('^flick') then n = n + 1 end end return n end)()")
    assert flicks == 10, "the rim flickers on every halo piece but the gap patch, whose alpha the Console owns"
    for toggles in ({"flick": False}, {"anim": False}):
        lua = mat_world("fire", toggles)
        seat_console(lua, lay)
        assert lua.eval("next(Mats.state.groups)") is None, toggles
    ice = mat_world("ice")
    on = seat_console(ice, lay)
    sweep = [e for e in on if file_of(e) and file_of(e).endswith("mage_frost_glint.tga")]
    assert len(sweep) == 1 and sweep[0]["clip"] is not None, "the sweep runs inside a clipped frame"
    assert sweep[0]["groups"][0]["anims"][0]["kind"] == "Translation" and sweep[0]["groups"][0]["anims"][0]["dur"] == 12
    for toggles in ({"shine": False}, {"anim": False}):
        lua = mat_world("ice", toggles)
        off = seat_console(lua, lay)
        assert not [e for e in off if file_of(e) and file_of(e).endswith("mage_frost_glint.tga") and e["shown"]], toggles
        assert lua.eval("Mats.state.groups.sweep") is None, toggles


@check
def rune_glow_builds_no_glow_strip_with_its_switch_or_the_master_off():
    lay = console_layout(8)
    for pick in ("viking", "runestone"):
        lua = mat_world(pick)
        on = seat_console(lua, lay)
        glows = [e for e in on if file_of(e) and "m_runes_glow_" in file_of(e) and e["shown"]]
        assert len(glows) == 3 and all(e["blend"] == "ADD" for e in glows), pick
        assert all(e["groups"] and e["groups"][0]["looping"] == "REPEAT" for e in glows), "the glow loops softly"
        for toggles in ({"rune": False}, {"anim": False}):
            lua = mat_world(pick, toggles)
            off = seat_console(lua, lay)
            assert [e for e in off if file_of(e) and "m_runes_glow_" in file_of(e) and e["shown"]] == [], (pick, toggles)
            assert [e for e in off if file_of(e) and file_of(e).endswith("m_runes.tga") and e["shown"]], "the carved runes stay"
            assert lua.eval("next(Mats.state.groups)") is None, (pick, toggles)


@check
def every_effect_key_is_a_saved_setting_that_defaults_on_and_the_tokens_honour_it():
    lua = mat_world("synth")
    keys = py(lua.eval("Tokens.EFFECT_KEYS"))
    assert sorted(keys) == ["ember", "flick", "rune", "shine", "snow"], keys
    for key in keys + ["square"]:
        assert lua.eval(f'Tokens.KEYS.{key}') == f"theme.{key}"
    for key in keys:
        assert lua.eval(f'Config.Get("theme.{key}")') is True, key
    assert lua.eval('Config.Get("theme.square")') is False
    # a switch is pending until the next Reload UI like the rest
    lua.execute('Config.Set("theme.snow", false)')
    assert lua.eval("Tokens.Pending()") is True


# ---- checks: the rune band ------------------------------------------------------------------------------------------------


def band_world(pick: str = "viking"):
    lay = console_layout(8)
    lua = mat_world(pick)
    return lua, lay, seat_console(lua, lay)


@check
def the_console_tab_grows_by_8_px_and_the_keys_do_not_move():
    plain, band = console_layout(0), console_layout(8)
    assert plain["band"] == 0 and band["band"] == 8
    assert abs(band["tabHeight"] - plain["tabHeight"] - 8) < 1e-9, (plain["tabHeight"], band["tabHeight"])
    assert abs(plain["tabHeight"] - plain["TH"]) < 1e-9
    assert band["keyRects"] == plain["keyRects"], "the HUD keys keep their seats"
    assert abs(band["tx"] - plain["tx"]) < 1e-9 and abs(band["w"] - plain["w"]) < 1e-9, "the foot and the width do not move"
    # no tab, no band
    ch = console_modules()
    lua = ch.abh.boot(ch.make_prelude(1.0) + "\nFS.Theme.look = { runeBand = 8 }\n", extra=("Modules/ActionBars/Console.lua",))
    lua.execute("FS.Console.SetKeyCount(0)")
    assert lua.eval("FS.Console.layout.band") == 0 and lua.eval("FS.Console.TabHeight()") == 0


@check
def console_lua_hands_its_layout_and_parts_to_the_materials_inside_a_pcall():
    text = CONSOLE.read_text(encoding="utf-8")
    assert "FS.ThemeMaterials" in text and "pcall(mats.SeatConsole, L, art, parts)" in text
    assert 'Degrade("materials", err)' in text, "a failure is logged once and never stops the Console"
    # the real Console seats with a band and tells the materials about it
    ch = console_modules()
    prelude = ch.make_prelude(1.0) + (
        "\nFS.Theme.look = { runeBand = 8 }\n"
        "FS.ThemeMaterials = { SeatConsole = function(L, art, parts) __seated = { L = L, art = art, parts = parts } end }\n"
    )
    lua = ch.abh.boot(prelude, extra=("Modules/ActionBars/Console.lua",))
    assert lua.eval("__seated ~= nil") is True, "Seat called the materials"
    assert lua.eval("__seated.L.band") == 8 and lua.eval("__seated.art == FS.Console.art") is True
    assert lua.eval("__seated.parts == FS.Console.parts") is True
    # it is the stand-in's own failure that is swallowed
    prelude_bad = ch.make_prelude(1.0) + (
        "\nFS.Theme.look = { runeBand = 8 }\nFS.ThemeMaterials = { SeatConsole = function() error('boom') end }\n"
    )
    lua = ch.abh.boot(prelude_bad, extra=("Modules/ActionBars/Console.lua",))
    assert lua.eval("FS.Console.IsDrawn()") is True, "a failing material never stops the Console"


@check
def the_runes_sit_between_the_top_line_and_the_hairline_clear_of_every_border_and_button():
    for pick in ("viking", "runestone"):
        lua, lay, entries = band_world(pick)
        rb = py(lua.eval("Mats.RuneBand(L)"))
        top = lay["th"] + lay["band"]
        W, tx = lay["w"], lay["tx"]
        # rows (design px, y down, the chassis top line is 0): the band's top line is -top
        assert abs(rb["glyphTop"] - (-top + 5)) < 1e-9 and abs(rb["glyphBottom"] - (-top + 13)) < 1e-9
        assert rb["glyphTop"] > -top + 1, "the runes do not touch the top border"
        assert rb["hairY"] - rb["glyphBottom"] >= 2, "the runes do not touch the hairline"
        key_top = -lay["th"] + 15
        assert key_top - rb["hairY"] >= 7, "the hairline stays well above the keys"
        assert rb["glyphBottom"] < key_top - 8, "no rune reaches a button"
        # sideways: clear of the 45 degree rail (x = tx - y at the rune rows), the right border and the bracket
        diag_at_bottom = tx + top - 13
        assert rb["stripX"] - diag_at_bottom >= 15, "the first rune is clear of the diagonal"
        assert rb["stripX"] + rb["stripW"] <= W - 16 - 4, "the last rune ends before the bracket and the right border"
        assert rb["hairX1"] <= W - 8 and rb["hairX0"] >= tx + top + 4
        # the strips on screen
        shown = [e for e in entries if file_of(e) and "m_runes" in file_of(e) and e["shown"]]
        assert shown, pick
        for e in shown:
            assert abs(e["l"] - rb["stripX"]) < 1e-6 and abs(e["t"] - rb["stripY"]) < 1e-6 and abs(e["w"] - rb["stripW"]) < 1e-6
            assert e["h"] == 16, "the strip is the baked 16 rows"
            assert abs(e["tc"][1] - rb["stripW"] / 512) < 1e-9, "only the width that holds whole runes of the 512 strip"
        # the count and the pitch: 14 px apart, every one inside the band
        assert rb["count"] >= 20 and abs(rb["x1"] - rb["x0"] - (rb["count"] - 1) * 14 - 6) < 1e-9
        hair = [e for e in entries if e["color"] and abs(e["h"] - 1) < 1e-9 and abs(e["t"] - rb["hairY"]) < 1e-9]
        assert len(hair) == 1 and abs(hair[0]["l"] - rb["hairX0"]) < 1e-9
        assert lua.eval("#__degrades") == 0


@check
def the_baked_rune_strip_keeps_its_glyphs_off_the_borders_and_in_a_scrambled_order():
    try:
        from PIL import Image
    except ImportError:
        print("      (Pillow missing: the baked strip is not read)")
        return
    for pick in ("viking", "runestone"):
        lua = mat_world(pick)
        for name in ("m_runes", "m_runes_cut", "m_runes_glow_a", "m_runes_glow_b", "m_runes_glow_c"):
            im = Image.open(on_disk(lua.eval(f'Mats.File("{name}")'))).convert("RGBA")
            assert im.size == (512, 16), (pick, name, im.size)
            rows = [y for y in range(16) if any(im.getpixel((x, y))[3] > 0 for x in range(512))]
            # strip row 0 sits one row under the band's top line and row 14 is the hairline's: nothing is drawn on the rows
            # next to them (the glow is the widest, rows 2 to 13)
            assert rows and min(rows) >= 2 and max(rows) <= 13, (pick, name, "ink away from the borders", min(rows), max(rows))
            if name == "m_runes":
                solid = [y for y in range(16) if any(im.getpixel((x, y))[3] > 200 for x in range(512))]
                assert min(solid) == 4 and max(solid) == 11, (pick, "the glyphs are 8 rows tall", min(solid), max(solid))
        body = Image.open(on_disk(lua.eval('Mats.File("m_runes")'))).convert("RGBA")
        cols = [any(body.getpixel((x, y))[3] > 0 for y in range(16)) for x in range(512)]
        # runs of ink are single runes: 36 of them, 14 px apart, none touching the next
        runs, inside = 0, False
        for c in cols:
            if c and not inside:
                runs += 1
            inside = c
        assert runs >= 30, (pick, runs)


# ---- checks: the Synthwave scene hash ---------------------------------------------------------------------------------------

# One scene through the Theme.lua builders, logging every call on every region with its arguments. The hash is of this log under
# the default pick with the files as they were BEFORE the materials work (checked once against that commit's Theme.lua,
# ThemeTokens.lua and ThemeChromeData.lua): if it moves, Synthwave moved.
SCENE = r"""
local log = {}
local ids = 0
local function fmt(v, depth)
    local t = type(v)
    if t == "number" then return string.format("%.6g", v) end
    if t == "function" then return "fn" end
    if t == "table" then
        if v.__id then return v.__id end
        local keys = {}
        for k in pairs(v) do keys[#keys + 1] = k end
        table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
        local out = {}
        for _, k in ipairs(keys) do out[#out + 1] = tostring(k) .. "=" .. fmt(v[k], (depth or 0) + 1) end
        return "{" .. table.concat(out, ",") .. "}"
    end
    return tostring(v)
end
local function proxy(kind)
    ids = ids + 1
    local self = { __id = kind .. ids }
    return setmetatable(self, { __index = function(t, name)
        if name == "__id" then return nil end
        return function(me, ...)
            local args = {}
            for i = 1, select("#", ...) do args[i] = fmt((select(i, ...))) end
            log[#log + 1] = me.__id .. ":" .. name .. "(" .. table.concat(args, ",") .. ")"
            if name:find("^Create") then return proxy(name == "CreateTexture" and "t" or name == "CreateFontString" and "s" or "f") end
            if name == "GetWidth" or name == "GetHeight" then return 100 end
            if name == "GetFrameLevel" then return 5 end
            if name == "GetStatusBarTexture" then return proxy("t") end
            return me
        end
    end })
end
function __scene()
    log = {}
    ids = 0
    local realCreate = CreateFrame
    CreateFrame = function() return proxy("f") end
    local f = proxy("f")
    local bar = proxy("f")
    Theme.AddPanelChrome(f, { fillColor = { 0.1, 0.1, 0.1, 0.9 }, accent = Theme.COLOR_BORDER, glowAlpha = 0.3, kind = "chat" })
    Theme.AddPanelChrome(proxy("f"), {})
    Theme.AddPanelChrome(proxy("f"), { kind = "unit", bg = "unit" })
    Theme.AddOuterGlow(proxy("f"), 1, 0.5, 0.2, 6, 0.55, 6)
    Theme.AddRoundedFill(proxy("f"), { 1, 1, 1, 1 }, 6)
    Theme.AddGradientBorder(proxy("f"), { 1, 1, 1, 1 }, 1, 6)
    Theme.AddCornerMask(f, f, { 1, 1, 1, 1 }, 6)
    Theme.AddLeadingEdgeCorners(f, bar, { 1, 1, 1, 1 }, 6)
    Theme.AddCutPillCaps(f, bar, { 1, 1, 1, 1 }, 6, 16)
    Theme.SkinButton(proxy("f"), { borderColor = Theme.COLOR_BORDER, chamfer = 6, glowAlpha = 0.3 })
    log[#log + 1] = "tokens:" .. fmt({ Theme.COLOR_BG, Theme.COLOR_BORDER, Theme.COLOR_HEALTH, Theme.COLOR_POWER, Theme.COLOR_BAR_TRACK,
        Theme.COLOR_BAR_BORDER, Theme.COLOR_MENU_TEXT, Theme.COLOR_GOLD, Theme.SCANLINE_ALPHA, Theme.SLICE_FILL_TEXTURE,
        Theme.SLICE_BORDER_TEXTURE, Theme.BAR_FILL_TEXTURE, Theme.BAR_FILL_TILE })
    CreateFrame = realCreate
    return table.concat(log, "\n")
end
"""

# the sha256 of the scene's log with Synthwave picked, the same on main (2ca5451) before the materials work and on the branch
SYNTH_SCENE_SHA = "d3ac12ffb6a15e9175e1f18924820e79ecf3872575d906636bf10aa8d82181db"


def scene_hash(lua) -> str:
    lua.execute(SCENE)
    text = lua.eval("__scene()")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@check
def synthwave_scene_through_the_theme_builders_is_unchanged():
    lua = mat_world("synth")
    got = scene_hash(lua)
    # the same scene with the materials module absent is the same bytes: the hook is a no op for the default pick
    plain = TT.world(TT.profile(settings_of("synth")))
    again = scene_hash(plain)
    assert got == again, "loading ThemeMaterials.lua changed what Synthwave draws"
    assert got == SYNTH_SCENE_SHA, f"the Synthwave scene moved: {got}"


# ---- checks: source rules -----------------------------------------------------------------------------------------------------


@check
def toc_loads_the_materials_after_the_tokens_and_before_the_console():
    toc = [ln.strip() for ln in TT.read(TT.TOC).splitlines() if ln.strip() and not ln.startswith("##")]
    assert toc.index("Core/ThemeTokens.lua") < toc.index("Core/ThemeMaterials.lua") < toc.index("Modules/ActionBars/Console.lua")
    raw = TT.TOC.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n"), "the toc stays CRLF"


@check
def no_dash_no_personal_name_no_bot_word_in_the_new_files_and_the_client_text_is_neutral():
    banned = [chr(0x2014), chr(0x2013)]
    for path in (MATERIALS, HERE / "assets/generate_theme_materials.py", Path(__file__)):
        text = path.read_text(encoding="utf-8")
        for b in banned:
            assert b not in text, f"a dash in {path.name}"
    client = MATERIALS.read_text(encoding="utf-8").lower()
    for word in (r"bots?", r"automation", r"macros?", r"scripted"):
        assert not re.search(r"\b" + word + r"\b", client), f"a client visible word in ThemeMaterials.lua: {word}"
    page = (ADDON / "Modules/Config/ConfigPageTheme.lua").read_text(encoding="utf-8")
    for dash in banned:
        assert dash not in page


@check
def the_secret_value_rule_holds_the_materials_read_no_unit_state():
    text = MATERIALS.read_text(encoding="utf-8")
    for api in ("UnitHealth", "UnitPower", "UnitHealthMax", "UnitPowerMax", "InCombatLockdown", "GetSpellCooldown"):
        assert api not in text, f"ThemeMaterials.lua reads {api}"
    # plates and the Console are built from layout alone and drawn out of combat by the callers
    assert "SetAttribute" not in text and "RegisterStateDriver" not in text


# ---- previews --------------------------------------------------------------------------------------------------------------------

LAYER_RANK = {"BACKGROUND": 0, "BORDER": 1, "ARTWORK": 2, "OVERLAY": 3, "HIGHLIGHT": 4}


def hexrgb(h: str) -> tuple:
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def draw_entries(canvas, entries, ox, oy, scale, particles_phase=True):
    """Composites the recorded textures (the real baked TGAs) onto `canvas`, a PIL RGBA image; (ox, oy) is where the host's
    top left lands in canvas pixels."""
    from PIL import Image, ImageChops

    cache: dict = {}

    def load(path):
        if path not in cache:
            f = on_disk(path) if path.startswith("Interface") and "Textures\\" in path else None
            if path.endswith("WHITE8x8"):
                cache[path] = Image.new("RGBA", (8, 8), (255, 255, 255, 255))   # the client's own flat texture
            else:
                cache[path] = Image.open(f).convert("RGBA") if f and f.is_file() else None
        return cache[path]

    ordered = sorted(entries, key=lambda e: (e["depth"], LAYER_RANK.get(e["layer"], 2), e["sub"], e["order"]))
    for e in ordered:
        if not e["shown"]:
            continue
        l, t, w, h = e["l"], e["t"], e["w"], e["h"]
        alpha = e["alpha"] if e["alpha"] is not None else 1
        offset = (0.0, 0.0)
        # a particle (an animation group with a translation) is shown part way through its drift
        for g in e["groups"]:
            moves = [a for a in g["anims"] if a["kind"] == "Translation"]
            if moves and particles_phase:
                phase = ((e["order"] * 0.37) % 1.0) or 0.5
                total_x = sum(a["ox"] for a in moves)
                total_y = sum(a["oy"] for a in moves)
                offset = (total_x * phase, -total_y * phase)
                alpha = alpha * (phase / 0.15 if phase < 0.15 else (1 - phase) / 0.85) if e["alpha"] == 0 or e["alpha"] is None else alpha
                alpha = max(alpha, 0.0)
            elif g["anims"] and g["anims"][0]["kind"] == "Alpha" and g["anims"][0]["from"] is not None:
                alpha = g["anims"][0]["from"]
        if e["alpha"] == 0 and any(any(a["kind"] == "Translation" for a in g["anims"]) for g in e["groups"]):
            phase = ((e["order"] * 0.37) % 1.0) or 0.5
            alpha = phase / 0.15 if phase < 0.15 else (1 - phase) / 0.85
        l, t = l + offset[0], t + offset[1]
        px, py_, pw, ph = round(ox + l * scale), round(oy + t * scale), max(1, round(w * scale)), max(1, round(h * scale))
        vc = e["vc"] or [1, 1, 1, 1]
        if e["color"]:
            c = e["color"]
            # a vertex colour multiplies a colour texture too (a white plate tinted by SetVertexColor is the chat's tab body)
            tile = Image.new("RGBA", (pw, ph), (round(c[0] * vc[0] * 255), round(c[1] * vc[1] * 255), round(c[2] * vc[2] * 255),
                                                round(c[3] * 255 * alpha)))
        else:
            src = load(e["file"]) if e["file"] else None
            if src is None:
                continue
            tc = e["tc"] or [0, 1, 0, 1]
            u0, u1, v0, v1 = tc[0], tc[1], tc[2], tc[3]
            sw, sh = src.size
            flip_h, flip_v = u0 > u1, v0 > v1
            a0, a1 = sorted((u0, u1))
            b0, b1 = sorted((v0, v1))
            cell = src.crop((round(a0 * sw), round(b0 * sh), max(round(a1 * sw), round(a0 * sw) + 1), max(round(b1 * sh), round(b0 * sh) + 1)))
            if flip_h:
                cell = cell.transpose(Image.FLIP_LEFT_RIGHT)
            if flip_v:
                cell = cell.transpose(Image.FLIP_TOP_BOTTOM)
            if e["slice"]:
                # a nine slice: the corners keep their texels, the edges and the middle stretch
                ml, mt, mr, mb = (round(v) for v in e["slice"])
                cw, ch_ = cell.size
                base = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
                sm = max(1, round(scale))
                cols_src = [(0, ml), (ml, cw - mr), (cw - mr, cw)]
                rows_src = [(0, mt), (mt, ch_ - mb), (ch_ - mb, ch_)]
                cols_dst = [(0, ml * sm), (ml * sm, pw - mr * sm), (pw - mr * sm, pw)]
                rows_dst = [(0, mt * sm), (mt * sm, ph - mb * sm), (ph - mb * sm, ph)]
                for (sy0, sy1), (dy0, dy1) in zip(rows_src, rows_dst):
                    for (sx0, sx1), (dx0, dx1) in zip(cols_src, cols_dst):
                        if sx1 <= sx0 or sy1 <= sy0 or dx1 <= dx0 or dy1 <= dy0:
                            continue
                        part = cell.crop((sx0, sy0, sx1, sy1)).resize((dx1 - dx0, dy1 - dy0), Image.NEAREST)
                        base.paste(part, (dx0, dy0))
                tile = base
            elif e["htile"] or e["vtile"]:
                cw, ch_ = cell.size
                tw = max(1, round(w)) if e["htile"] else cw
                th = max(1, round(h)) if e["vtile"] else ch_
                base = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
                for yy in range(0, th, ch_):
                    for xx in range(0, tw, cw):
                        base.paste(cell, (xx, yy))
                if not e["htile"]:
                    base = base.resize((tw, th))
                cell = base.crop((0, 0, tw, th))
                tile = cell.resize((pw, ph), Image.NEAREST)
            else:
                tile = cell.resize((pw, ph), Image.NEAREST)
            if e.get("desat") == 1:
                tile = Image.merge("RGBA", (*[tile.convert("L")] * 3, tile.getchannel("A")))
            r, g, b, a = tile.split()
            r = r.point(lambda v: round(v * vc[0]))
            g = g.point(lambda v: round(v * vc[1]))
            b = b.point(lambda v: round(v * vc[2]))
            a = a.point(lambda v: round(v * vc[3] * alpha))
            tile = Image.merge("RGBA", (r, g, b, a))
        if e["color"]:
            r, g, b, a = tile.split()
            tile = Image.merge("RGBA", (r, g, b, a.point(lambda v: round(v * (vc[3] if vc else 1)))))
        if e.get("clip"):
            c = e["clip"]
            cx0, cy0 = round(ox + c["l"] * scale), round(oy + c["t"] * scale)
            cx1, cy1 = cx0 + round(c["w"] * scale), cy0 + round(c["h"] * scale)
            mask = Image.new("L", canvas.size, 0)
            mask.paste(255, (cx0, cy0, cx1, cy1))
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            layer.paste(tile, (px, py_))
            layer.putalpha(ImageChops.multiply(layer.getchannel("A"), mask))
            tile_layer = layer
        else:
            tile_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            tile_layer.paste(tile, (px, py_))
        if e["blend"] == "ADD":
            base = canvas.convert("RGB")
            add = Image.new("RGB", canvas.size, (0, 0, 0))
            add.paste(tile_layer.convert("RGB"), (0, 0), tile_layer.getchannel("A"))
            summed = ImageChops.add(base, add)
            canvas.paste(summed.convert("RGBA"), (0, 0))
        else:
            canvas.alpha_composite(tile_layer)


def token(lua, name):
    return tuple(lua.eval(f"Theme.{name}[{i}]") for i in (1, 2, 3)) + (lua.eval(f"Theme.{name}[4]") or 1,)


def rgba255(c, a=None):
    return (round(c[0] * 255), round(c[1] * 255), round(c[2] * 255), round((c[3] if a is None else a) * 255))


def render_preview(name: str) -> Path | None:
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    lua = pick_world(name)
    band = int(lua.eval("Theme.look.runeBand or 0"))
    lay = console_layout(band)
    geo = real_geometry()
    plates = {kind: plate(pick_world(name), kind)[0] for kind in PLATE_SIZES}
    entries = seat_console(lua, lay)
    W, H = lay["w"], lay["h"]
    top = lay["th"] + lay["band"]
    bg = (13, 10, 20, 255)
    S_C, S_Z, S_P = 1.0, 3.0, 2.0
    pad = 40
    # the plate row at 2x: chat, unit, panel and a sample of bars
    row_w = sum((w + 40) for w, h in PLATE_SIZES.values()) * S_P
    width = int(max(W * S_C + 2 * pad, row_w, 1500))
    h_console = int((top + H) * S_C + 2 * pad)
    zoom_w, zoom_h = 520, top + 70
    h_zoom = int(zoom_h * S_Z + 2 * pad)
    h_row = int((max(h for w, h in PLATE_SIZES.values()) + 60) * S_P + 2 * pad)
    canvas = Image.new("RGBA", (width, h_console + h_zoom + h_row), bg)
    d = ImageDraw.Draw(canvas)
    plate_c, line_c, edge_c = token(lua, "COLOR_BG"), token(lua, "COLOR_BORDER"), token(lua, "COLOR_BAR_BORDER")
    fill_top = lua.eval("Theme.consoleFill and {Theme.consoleFill.top[1], Theme.consoleFill.top[2], Theme.consoleFill.top[3]}")
    fill_bot = lua.eval("Theme.consoleFill and {Theme.consoleFill.bottom[1], Theme.consoleFill.bottom[2], Theme.consoleFill.bottom[3]}")
    if fill_top:
        ftop, fbot = tuple(fill_top.values()), tuple(fill_bot.values())
    else:
        ftop = tuple(plate_c[i] * 0.84 + line_c[i] * 0.16 for i in range(3))
        fbot = token(lua, "COLOR_BAR_TRACK")[:3]

    def chassis(scale, ox, oy):
        """The Console's base look (fill, outline, key row, buttons) the materials are drawn over."""
        cut = lay["cut"]
        poly = [(cut, 0), (lay["tx"], 0), (lay["tx"] + top, -top), (W, -top), (W, H - cut), (W - cut, H), (0, H), (0, cut)]
        pts = [(ox + x * scale, oy + y * scale) for x, y in poly]
        mask = Image.new("L", canvas.size, 0)
        ImageDraw.Draw(mask).polygon(pts, fill=255)
        grad = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        y0, y1 = round(oy - top * scale), round(oy + H * scale)
        for y in range(y0, y1):
            f = (y - y0) / max(1, y1 - y0)
            col = tuple(round((ftop[i] * (1 - f) + fbot[i] * f) * 255) for i in range(3))
            gd.line([(0, y), (canvas.size[0], y)], fill=col + (255,))
        canvas.paste(grad, (0, 0), mask)
        dd = ImageDraw.Draw(canvas)
        # the bottom right cut corner is a cell of its own in the Console; a theme that tints it (Fire) says so through the part
        tints = [c for c in py(lua.eval("__parts.fillBR.argcalls")) if isinstance(c, dict) and c.get("name") == "SetVertexColor"]
        if tints:
            t = tints[-1]
            dd.polygon([(ox + (W - cut) * scale, oy + (H - cut) * scale), (ox + W * scale, oy + (H - cut) * scale),
                        (ox + (W - cut) * scale, oy + H * scale)], fill=(round(t[1] * 255), round(t[2] * 255), round(t[3] * 255), 255))
        dd.line(pts + [pts[0]], fill=rgba255(line_c, 0.72), width=max(1, round(scale)))
        # buttons: the two halves of the field
        s = scale
        rows = max(1, round((geo["fieldBottom"] - geo["fieldTop"] - geo["btnSize"]) / geo["rowPitch"]) + 1)
        for half in geo["halfX"]:
            for r in range(rows):
                for c in range(12):
                    bx = (half + geo["btnX0"] + c * geo["btnPitch"]) - (geo["fieldLeft"] - 15) + 0
                    by = (geo["fieldTop"] + r * geo["rowPitch"]) - (geo["fieldTop"] - 15)
                    dd.rectangle([ox + bx * s, oy + by * s, ox + (bx + geo["btnSize"]) * s, oy + (by + geo["btnSize"]) * s],
                                 outline=rgba255(edge_c, 0.55))
                    if c >= 6 and False:
                        pass
        # the HUD keys
        for kr in lay["keyRects"]:
            kx, ky = lay["tx"] + kr["x"], -lay["th"] + kr["y"]
            dd.rectangle([ox + kx * s, oy + ky * s, ox + (kx + kr["w"]) * s, oy + (ky + kr["h"]) * s], outline=rgba255(line_c, 0.9))

    # the console at 1x
    cx, cy = pad, pad + top * S_C
    chassis(S_C, cx, cy)
    draw_entries(canvas, entries, cx, cy, S_C)
    d.text((pad, 8), f"{name}  console 1x  (tab {lay['th']} + band {lay['band']})", fill=(200, 200, 210, 255))
    # the tab at 3x
    zx = lay["tx"] - 30
    crop = Image.new("RGBA", canvas.size, bg)
    zo = (pad - zx * S_Z, h_console + pad + (top + 4) * S_Z)
    saved = canvas
    canvas = Image.new("RGBA", saved.size, bg)
    d = ImageDraw.Draw(canvas)
    chassis(S_Z, zo[0], zo[1])
    draw_entries(canvas, entries, zo[0], zo[1], S_Z)
    zoom = canvas.crop((0, h_console, width, h_console + h_zoom))
    canvas = saved
    canvas.paste(zoom, (0, h_console))
    d = ImageDraw.Draw(canvas)
    d.text((pad, h_console + 6), f"{name}  tab 3x", fill=(200, 200, 210, 255))
    # the plates at 2x, with bars under them
    x = pad
    y0 = h_console + h_zoom + pad
    for kind, (w, h) in PLATE_SIZES.items():
        a = plate_c[3]
        fill = tuple(round((plate_c[i] * a + bg[i] / 255 * (1 - a)) * 255) for i in range(3)) + (255,)
        d.rectangle([x, y0, x + w * S_P, y0 + h * S_P], fill=fill, outline=rgba255(line_c))
        draw_entries(canvas, plates[kind], x, y0, S_P)
        d.rectangle([x, y0, x + w * S_P, y0 + h * S_P], outline=rgba255(line_c))
        d.text((x, y0 - 14), kind, fill=(200, 200, 210, 255))
        x += (w + 40) * S_P
    out = canvas.crop((0, 0, width, h_console + h_zoom + h_row))
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    path = PREVIEW_DIR / f"theme-build-{name}.png"
    out.save(path)
    return path


@check
def a_preview_renders_for_every_theme():
    made = []
    for name in THEMES + list(EXTRA_PICKS):
        path = render_preview(name)
        if path is None:
            print("      (Pillow missing: no previews)")
            return
        assert path.is_file() and path.stat().st_size > 2000, name
        made.append(path.name)
    assert len(made) == len(THEMES) + len(EXTRA_PICKS)


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            needs_mockup = any(word in fn.__name__ for word in ("palette", "holds_tokyo", "print"))
            if needs_mockup and not MOCKUP.exists():
                if MOCKUP.parent.exists() or os.environ.get("FS_MOCKUPS_DIR"):
                    raise FileNotFoundError(f"No such file or directory: '{MOCKUP}'")
                print(f"skip  {fn.__name__} (no mockups)")
                continue
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, LuaError, FileNotFoundError, KeyError, IndexError, ValueError) as err:
            import traceback

            text = str(err)[:600] if not isinstance(err, (KeyError, IndexError, ValueError)) else traceback.format_exc()[-900:]
            print(f"FAIL  {fn.__name__}: {text}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
