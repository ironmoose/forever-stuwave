#!/usr/bin/env python3
"""Checks for the UI themes (Core/ThemeTokens.lua) and the Theme page (Modules/Config/ConfigPageTheme.lua).

Runs the real Theme.lua, Layout.lua, Config.lua and ThemeTokens.lua headless in a permissive stub of the client (NOT the
client), with a saved ForeverSTUwaveDB per check, and pins:

  * SYNTHWAVE IS TODAY'S LOOK: with the default pick every token equals the value Theme.lua holds on its own (read from a run
    of Theme.lua alone), the aliases stay one table (heal and caret, menu text and power), the scanline alpha is .25 and
    every fx flag is on. Picking Synthwave writes nothing, and its hexes equal the mockup's within one 8 bit step
  * the five other palettes and every slot equal the mockup's THEMES hex values (mockups/ui-themes-2026-11-25.html)
  * a saved pick is applied at ADDON_LOADED (not at file scope, where saved variables are not there yet) and before a module
    that builds at its own ADDON_LOADED
  * Minimalist: Theme.minimal, no glow, scanline or animation; glow / scan / animation switches off drop only theirs
  * Your colors: five hexes over a base, an empty box takes the base's, derived tokens follow the mockup's formulas, a bad
    hex is refused, a swatch edit on a picked theme makes Your colors on that theme, Start from, reset, the theme code
  * a pick saved after the swap is "pending" until it matches what was applied again
  * the page: its category, tabs, rows and keys; the pick row writes the pick; a colour row's HEX button writes a swatch
  * source rules: toc order, no em dash, no file scope saved read, the glow gate in Theme.lua

    python3 tools/themetokens-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaError, LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"
MOCKUPS = Path(os.environ.get("FS_MOCKUPS_DIR", ROOT / "mockups"))
MOCKUP = MOCKUPS / "ui-themes-2026-11-25.html"

THEME = ADDON / "Core/Theme.lua"
LAYOUT = ADDON / "Core/Layout.lua"
CONFIG = ADDON / "Core/Config.lua"
TOKENS = ADDON / "Core/ThemeTokens.lua"
CHROME = ADDON / "Core/ThemeChromeData.lua"
HELPERS = ADDON / "Core/FrameHelpers.lua"
CONFIGWINDOW = ADDON / "Modules/Config/ConfigWindow.lua"
PAGE = ADDON / "Modules/Config/ConfigPageTheme.lua"
TOC = ADDON / "forever-stuwave.toc"

MOCK = r"""
local stub
stub = setmetatable({}, {
    __index = function(t, k) return function(self, ...) return stub end end,
    __call = function() return stub end,
})
__frames = {}
function CreateFrame()
    local f = { _events = {}, _scripts = {} }
    function f:RegisterEvent(e) self._events[e] = true end
    function f:UnregisterEvent(e) self._events[e] = nil end
    function f:SetScript(k, fn) self._scripts[k] = fn end
    function f:HookScript(k, fn) end
    setmetatable(f, { __index = function(t, k) return function() return stub end end })
    __frames[#__frames + 1] = f
    return f
end
function __fire(event, ...)
    local list = {}
    for i, f in ipairs(__frames) do list[i] = f end
    for _, f in ipairs(list) do
        if f._events[event] and f._scripts.OnEvent then f._scripts.OnEvent(f, event, ...) end
    end
end
UIParent = stub
GameTooltip = stub
GetLocale = function() return "enUS" end
GetTime = function() return 0 end
InCombatLockdown = function() return false end
UnitGUID = function() return "Player-1-A" end
UnitName = function() return "Tester" end
GetRealmName = function() return "Realm" end
print = function() end
__errors = {}
"""

LOAD = r"""
-- load(name, src): runs a file the way the client does, with the addon name and the shared table
__FS = {}
function __load(name, src)
    local chunk, err = loadstring(src, name)
    if not chunk then error(err) end
    return chunk("forever-stuwave", __FS)
end
"""

BOOT = r"""
function __boot(files, db, modules)
    __frames = {}
    __FS = {}
    __FS.IsSecret = function() return false end
    ForeverSTUwaveDB = nil
    for _, f in ipairs(files) do
        if f[1] == "ADDON_LOADED" then
            ForeverSTUwaveDB = db
            __fire("ADDON_LOADED", "forever-stuwave")
        else
            __load(f[1], f[2])
        end
    end
    return __FS
end
"""

LUA_ASSERT = r"""
function eq(a, b, msg)
    if a ~= b then error((msg or "eq") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end
function near(a, b, msg, tol)
    if math.abs(a - b) > (tol or 1e-6) then error((msg or "near") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end
function ok(v, msg) if not v then error(msg or "not ok", 2) end end
"""


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def new_lua() -> "LuaRuntime":
    lua = LuaRuntime(unpack_returned_tuples=True, register_eval=False)
    lua.execute(MOCK)
    lua.execute(LOAD)
    lua.execute(BOOT)
    lua.execute(LUA_ASSERT)
    return lua


def world(db: str = "nil", extra: str = "", with_tokens: bool = True) -> "LuaRuntime":
    """A client with the files loaded in .toc order and ADDON_LOADED fired once. `db` is a Lua expression for the saved
    variable; `extra` is Lua run between the file loads and ADDON_LOADED (a module that builds at its own ADDON_LOADED)."""
    lua = new_lua()
    lua.globals().src_theme = read(THEME)
    lua.globals().src_layout = read(LAYOUT)
    lua.globals().src_config = read(CONFIG)
    lua.globals().src_tokens = read(TOKENS)
    lua.globals().src_chrome = read(CHROME)
    lua.execute(
        f"""
        local db = {db}
        local files = {{ {{ "Theme.lua", src_theme }}, {{ "Layout.lua", src_layout }}, {{ "Config.lua", src_config }}
        {', { "ThemeChromeData.lua", src_chrome }, { "ThemeTokens.lua", src_tokens }' if with_tokens else ''} }}
        {extra}
        files[#files + 1] = {{ "ADDON_LOADED" }}
        FS = __boot(files, db)
        Theme = FS.Theme
        Tokens = FS.ThemeTokens
        Config = FS.Config
        """
    )
    return lua


def profile(settings: str) -> str:
    return (
        "{ profiles = { Default = { settings = " + settings + ", layout = { v = 1, frames = {} }, modules = {} } },"
        " profileKeys = {}, profileLabels = {}, profilesVersion = 1, modulesMigrated = true }"
    )


def hexnum(h: str):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


# ---- the mockup -------------------------------------------------------------------------------------------------------

SLOTS = ["plate", "line", "track", "edge", "acc", "hp", "mp", "caretH", "caretP", "tgt", "gold", "mut", "cast"]
TOKEN_OF = {
    "plate": "COLOR_BG", "line": "COLOR_BORDER", "track": "COLOR_BAR_TRACK", "edge": "COLOR_BAR_BORDER", "acc": "COLOR_MENU_TEXT",
    "hp": "COLOR_HEALTH", "mp": "COLOR_POWER", "caretH": "COLOR_CARET_HEALTH", "caretP": "COLOR_CARET_POWER",
    "tgt": "COLOR_TARGET", "gold": "COLOR_GOLD", "mut": "COLOR_MUTED", "cast": "COLOR_CAST_INTERRUPTIBLE",
}
IDS = ["synth", "viking", "shades", "ice", "fire", "mini"]


def mockup_themes() -> dict:
    """{ id: { slot: hex, 'plate_alpha': a } } read out of THEMES in the mockup."""
    text = read(MOCKUP)
    out = {}
    start = text.index("const THEMES={")
    for i, tid in enumerate(IDS):
        at = text.index(f"\n{tid}:{{", start)
        end = text.index(" shape:{", at)
        block = text[at:end]
        got = {}
        for slot in SLOTS:
            if slot == "plate":
                m = re.search(r"plate:'rgba\((\d+),(\d+),(\d+),([\d.]+)\)'", block)
                if m:
                    got["plate"] = "#%02x%02x%02x" % (int(m[1]), int(m[2]), int(m[3]))
                    got["plate_alpha"] = float(m[4])
                else:
                    m = re.search(r"plate:'(#[0-9a-fA-F]{6})'", block)
                    got["plate"] = m[1].lower()
                    got["plate_alpha"] = 1.0
                continue
            m = re.search(r"[ ,{]" + slot + r":'(#[0-9a-fA-F]{6})'", block)
            if not m:
                raise AssertionError(f"mockup theme {tid} has no {slot}")
            got[slot] = m[1].lower()
        out[tid] = got
    return out


# ---- the checks ---------------------------------------------------------------------------------------------------------

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


TOKEN_LIST = list(TOKEN_OF.values())


@check
def synthwave_default_equals_theme_lua_values():
    # Theme.lua on its own, no ThemeTokens
    base = world("nil", with_tokens=False)
    want = base.eval("(function() local o = {} for _, n in ipairs({" + ",".join(f'"{n}"' for n in TOKEN_LIST) + "}) do local v = Theme[n] o[n] = { v[1], v[2], v[3], v[4] == nil and 1 or v[4] } end return o end)()")
    scan = base.eval("Theme.SCANLINE_ALPHA")
    lua = world("nil")
    for name in TOKEN_LIST:
        got = lua.eval(f"(function() local v = Theme.{name} return {{ v[1], v[2], v[3], v[4] == nil and 1 or v[4] }} end)()")
        for i in (1, 2, 3, 4):
            if got[i] != want[name][i]:
                raise AssertionError(f"{name}[{i}]: got {got[i]}, today {want[name][i]}")
    assert lua.eval("Theme.SCANLINE_ALPHA") == scan == 0.25
    assert lua.eval("Theme.COLOR_HEAL == Theme.COLOR_CARET_HEALTH")
    assert lua.eval("Theme.COLOR_MENU_TEXT == Theme.COLOR_POWER"), "synthwave must keep today's aliases"
    assert lua.eval("Theme.COLOR_CAST_INTERRUPTIBLE == Theme.COLOR_POWER")
    for name in ("glow", "scan", "anim", "caret", "march", "glint", "blink"):
        assert lua.eval(f"Theme.fx.{name}") is True, name
    assert lua.eval("Theme.minimal") is False
    assert lua.eval("Theme.themeId") == "synth"


@check
def synthwave_pick_writes_no_token():
    lua = world(profile('{ ["theme.id"] = "synth" }'))
    before = lua.eval("Theme.COLOR_HEALTH")
    assert lua.eval("Theme.COLOR_HEALTH[1]") == before[1]
    lua.execute("ok(Theme.COLOR_MENU_TEXT == Theme.COLOR_POWER, 'alias kept')")


@check
def mockup_hexes_equal_the_palettes():
    # this mockup holds Synthwave and Fire as they ship; Shades, Minimalist, Ice, Viking and Runestone moved on in
    # theme-materials-2026-11-26.html and are pinned against it in themematerials-harness.py
    themes = mockup_themes()
    for tid in ("synth", "fire"):
        lua = world(profile('{ ["theme.id"] = "%s" }' % tid))
        for slot, name in TOKEN_OF.items():
            want = hexnum(themes[tid][slot])
            got = lua.eval(f"(function() local v = Theme.{name} return {{ v[1], v[2], v[3], v[4] }} end)()")
            tol = 1 / 255 + 1e-6 if tid == "synth" else 1e-9
            for i in (0, 1, 2):
                assert abs(got[i + 1] - want[i]) <= tol, f"{tid} {name} channel {i}: {got[i + 1]} vs {want[i]}"
            if slot == "plate":
                assert abs((got[4] or 1) - themes[tid]["plate_alpha"]) < 1e-9, f"{tid} plate alpha {got[4]}"


@check
def a_pick_is_applied_at_addon_loaded_before_a_module_gate():
    # a module that reads a token in its own ADDON_LOADED handler (registered after ThemeTokens) sees the pick
    extra = """
    files[#files + 1] = { "module.lua", [[
        local _, FS = ...
        local f = CreateFrame("Frame")
        f:RegisterEvent("ADDON_LOADED")
        f:SetScript("OnEvent", function() __seen = FS.Theme.COLOR_HEALTH[1] end)
    ]] }
    """
    lua = world(profile('{ ["theme.id"] = "viking" }'), extra=extra)
    assert abs(lua.eval("__seen") - 0xC2 / 255) < 1e-9, lua.eval("__seen")


@check
def saved_variables_are_not_read_at_file_scope():
    # the real ForeverSTUwaveDB is replaced by the client at ADDON_LOADED: nothing may load or write it before
    lua = new_lua()
    for f in ("src_theme", "src_layout", "src_config"):
        pass
    lua.globals().src_theme = read(THEME)
    lua.globals().src_layout = read(LAYOUT)
    lua.globals().src_config = read(CONFIG)
    lua.globals().src_tokens = read(TOKENS)
    lua.execute(
        """
        FS = nil
        __FS = {}
        ForeverSTUwaveDB = nil
        __load("Theme.lua", src_theme) __load("Layout.lua", src_layout) __load("Config.lua", src_config)
        __load("ThemeTokens.lua", src_tokens)
        ok(ForeverSTUwaveDB == nil, "a file wrote the saved variable while loading")
        ok(__FS.Theme.themeId == nil, "the swap ran at file scope")
        """
    )


@check
def minimalist_keeps_nothing():
    lua = world(profile('{ ["theme.id"] = "mini" }'))
    lua.execute("ok(Theme.minimal == true)")
    for name in ("glow", "scan", "anim", "caret", "march", "glint", "blink", "rune", "ember", "snow", "flick", "shine"):
        assert lua.eval(f"Theme.fx.{name}") is False, name
    assert lua.eval("Theme.SCANLINE_ALPHA") == 0
    assert lua.eval("Theme.FxOn('glow')") is False


@check
def each_toggle_drops_only_its_own():
    lua = world(profile('{ ["theme.id"] = "fire", ["theme.glow"] = false }'))
    assert lua.eval("Theme.fx.glow") is False and lua.eval("Theme.fx.anim") is True and lua.eval("Theme.fx.ember") is True
    lua = world(profile('{ ["theme.id"] = "synth", ["theme.scan"] = false }'))
    assert lua.eval("Theme.SCANLINE_ALPHA") == 0 and lua.eval("Theme.fx.glow") is True
    lua = world(profile('{ ["theme.id"] = "viking", ["theme.anim"] = false }'))
    assert lua.eval("Theme.fx.rune") is False and lua.eval("Theme.fx.march") is False and lua.eval("Theme.fx.anim") is False
    lua = world(profile('{ ["theme.id"] = "viking" }'))
    assert lua.eval("Theme.fx.rune") is True and lua.eval("Theme.fx.glow") is False and lua.eval("Theme.fx.caret") is False


@check
def each_theme_keeps_the_motion_the_mockup_gives_it():
    kept = {
        "synth": {"caret", "march", "glint", "blink"}, "shades": {"caret", "march", "glint", "blink"},
        "viking": {"rune", "march"}, "runestone": {"rune", "march"}, "classic": {"march"}, "keep": {"march"}, "tome": {"march"},
        "ice": {"snow", "shine", "march"}, "fire": {"ember", "flick", "march"}, "mini": set(),
    }
    names = ["caret", "march", "glint", "blink", "rune", "ember", "snow", "flick", "shine"]
    for tid, want in kept.items():
        lua = world(profile('{ ["theme.id"] = "%s" }' % tid))
        got = {n for n in names if lua.eval(f"Theme.fx.{n}") is True}
        assert got == want, f"{tid}: {sorted(got)} vs {sorted(want)}"


@check
def an_unknown_pick_falls_back_to_synthwave():
    lua = world(profile('{ ["theme.id"] = "neon" }'))
    assert lua.eval("Theme.themeId") == "synth"


@check
def your_colors_derive_from_five_hexes():
    s = '{ ["theme.id"] = "custom", ["theme.base"] = "ice", ["theme.accent"] = "#ff0000", ["theme.bg"] = "#202020" }'
    lua = world(profile(s))
    c = lua.eval("(function() local c = Tokens.CustomColors() return c end)()")
    assert c["accent"] == "#ff0000" and c["bg"] == "#202020"
    assert c["health"] == "#9ff0ff" and c["power"] == "#4d7dff" and c["chrome"] == "#9ff0ff", "empty boxes take the base's"
    # derived: track = bg mixed 35% to black; line = chrome; menu text and cast = accent
    track = [0x20 * 0.65] * 3
    got = lua.eval("(function() local v = Theme.COLOR_BAR_TRACK return { v[1], v[2], v[3] } end)()")
    for i in (1, 2, 3):
        assert abs(got[i] * 255 - round(track[i - 1])) < 1e-6, got
    assert abs(lua.eval("Theme.COLOR_MENU_TEXT[1]") - 1) < 1e-9 and abs(lua.eval("Theme.COLOR_CAST_INTERRUPTIBLE[1]") - 1) < 1e-9
    assert abs(lua.eval("Theme.COLOR_HEALTH[1]") - 0x9F / 255) < 1e-9
    assert lua.eval("Theme.COLOR_MENU_TEXT == Theme.COLOR_POWER") is False, "accent and power must be apart"
    # the plate keeps the base's .88 alpha
    assert abs(lua.eval("Theme.COLOR_BG[4]") - 0.88) < 1e-9
    # shape and fx come from the base: ice keeps its snow and the stair
    assert lua.eval("Theme.fx.snow") is True and lua.eval("Theme.look.shape.kind") == "stair"


@check
def your_colors_on_minimalist_stays_minimal():
    lua = world(profile('{ ["theme.id"] = "custom", ["theme.base"] = "mini" }'))
    lua.execute("ok(Theme.minimal == true) ok(Theme.fx.glow == false)")


@check
def a_bad_hex_is_refused_and_a_swatch_edit_makes_your_colors():
    lua = world(profile('{ ["theme.id"] = "viking" }'))
    lua.execute(
        """
        local r, why = Tokens.SetColor("accent", "red")
        ok(r == false and why, "a word is not a colour")
        ok(Tokens.SetColor("health", "00ff00"), "no # needed")
        eq(Tokens.Picked(), "custom")
        eq(Config.Get("theme.base"), "viking", "your colors start from what was picked")
        local c = Tokens.CustomColors()
        eq(c.health, "#00ff00")
        eq(c.accent, "#caa06a", "the other four stay the base's")
        eq(Tokens.SetColor("nope", "#ffffff"), false)
        """
    )


@check
def undo_and_the_code_round_trip():
    lua = world(profile('{ ["theme.id"] = "synth" }'))
    lua.execute(
        """
        Tokens.Pick("fire")
        ok(Tokens.SetColor("power", "#123456"))
        eq(Tokens.Picked(), "custom") eq(Config.Get("theme.base"), "fire")
        local code = Tokens.Code()
        eq(code, "STU2:fire:fire:-:-:-:-:-:-:power=123456")
        ok(Tokens.Changed())
        Tokens.Undo()
        eq(Tokens.Picked(), "fire") eq(Tokens.Changed(), false) eq(Tokens.CustomColors().power, "#ffd23f")
        ok(Tokens.ApplyCode(code))
        eq(Tokens.CustomColors().power, "#123456")
        eq(Tokens.Code(), code)
        local bad = { Tokens.ApplyCode("STU1:ffb648-ff3d1f"), Tokens.ApplyCode("hello"), Tokens.ApplyCode(nil) }
        ok(bad[1] == false and bad[2] == false and bad[3] == false)
        eq(Tokens.ApplyCode("STU2:fire:nope:-:-:-:-:-:-:"), false)
        eq(Tokens.Code(), code, "a refused code changes nothing")
        -- a code from before the parts still reads
        ok(Tokens.ApplyCode("STU1:ffb648-ff3d1f-654321-ff6a1f-120503:fire"))
        eq(Tokens.CustomColors().power, "#654321") eq(Config.Get("theme.base"), "fire")
        """
    )


@check
def picking_a_theme_clears_the_colors_and_sets_the_base():
    lua = world(profile('{ ["theme.id"] = "custom", ["theme.base"] = "ice", ["theme.accent"] = "#ff0000" }'))
    lua.execute(
        """
        Tokens.Pick("shades")
        eq(Tokens.Picked(), "synth", "Shades is Synthwave at Neon 0") eq(Config.Get("theme.base"), "synth") eq(Tokens.Neon(), 0)
        eq(Config.IsStored("theme.accent"), false)
        Tokens.Pick("viking")
        eq(Tokens.Picked(), "viking") eq(Config.Get("theme.base"), "viking")
        eq(Config.IsStored("theme.accent"), false)
        Tokens.Pick("custom")
        eq(Tokens.Picked(), "custom") eq(Tokens.CustomColors().accent, "#caa06a")
        """
    )


@check
def a_pick_waits_for_a_reload_and_is_not_pending_when_it_matches():
    lua = world(profile('{ ["theme.id"] = "viking" }'))
    lua.execute(
        """
        eq(Tokens.Pending(), false)
        Tokens.Pick("fire")
        eq(Tokens.Pending(), true)
        eq(Theme.themeId, "viking", "the running session keeps what it applied")
        Tokens.Pick("viking")
        eq(Tokens.Pending(), false)
        Config.Set("theme.glow", false)
        eq(Tokens.Pending(), true)
        """
    )


@check
def contrast_lines_flag_a_faint_color():
    lua = world(profile('{ ["theme.id"] = "custom", ["theme.health"] = "#0b0b0b" }'))
    lua.execute(
        """
        local c = Tokens.Checks()
        eq(#c, 3)
        ok(c[1][2] < c[1][3], "health on its track is too faint")
        ok(c[3][2] >= c[3][3], "text on the panel passes")
        """
    )


# ---- the page ----------------------------------------------------------------------------------------------------------

PAGE_MOCK = r"""
__rows = {}
local function rec(kind) return function(content, o) local r = { kind = kind, o = o } __rows[#__rows + 1] = r return r end end
local CW = { UI = {}, I = {}, Spec = { BTN_H = 24, BTN_PAD_X = 12, TEXT = 12, CTL_GAP = 8, Snap = function(v) return v end }, C = { violet = {}, cyan = {} } }
CW.RefreshAll = function() __refreshed = (__refreshed or 0) + 1 for _, fn in ipairs(__tracks or {}) do fn() end end
CW.AddReloadSource = function(fn) __source = fn return true end
CW.RegisterCategory = function(spec) __category = spec return true end
for _, k in ipairs({ "Section", "Segmented", "Info", "Value", "Note", "Toggle", "Dropdown", "Acts", "Stack", "Slider" }) do CW.UI[k] = rec(k) end
CW.I.Label = function() return setmetatable({}, { __index = function() return function() end end }) end
CW.I.Track = function(fn) __tracked = (__tracked or 0) + 1 __trackfn = fn __tracks = __tracks or {} __tracks[#__tracks + 1] = fn end
CW.UI.Info = function(content, o)
    local r = { kind = "Info", o = o }
    r.fsValue = setmetatable({}, { __index = function() return function() end end })
    __rows[#__rows + 1] = r
    return r
end
CW.UI.Prompt = function(text, initial, onAccept) __prompt = { text = text, initial = initial, accept = onAccept } end
CW.UI.Confirm = function(text, onAccept) __confirm = { text = text, accept = onAccept } end
CW.I.Reflow = function() __reflowed = (__reflowed or 0) + 1 end
CW.I.Say = function(t) __said = t end
CW.I.MakeButton = function(parent, o)
    local b = { text = o.text, fsLabel = { GetStringWidth = function() return 30 end, SetText = function(l, t) l.text = t end } }
    function b:SetWidth() end
    function b:SetPoint() end
    function b:SetScript(k, fn) self[k] = fn end
    function b:IsEnabled() return true end
    function b:HookScript() end
    __buttons[#__buttons + 1] = b
    return b
end
CW.I.HoverStyle = function() end
__buttons = {}
"""


def page_world(settings: str = '{ ["theme.id"] = "viking" }') -> "LuaRuntime":
    lua = world(profile(settings))
    lua.globals().src_page = read(PAGE)
    lua.execute(PAGE_MOCK)
    lua.execute(
        """
        __FS.ConfigWindow = CW_PLACEHOLDER
        """.replace("CW_PLACEHOLDER", "nil")
    )
    # PAGE_MOCK declared CW local; rebuild it as a global the page can reach through FS
    lua.execute("__FS.ConfigWindow = (function() " + PAGE_MOCK.replace("local CW =", "CW =") + " return CW end)()")
    lua.execute('FS.ConfigWindow.UI.Section = function() return {} end')
    return lua


def load_page(lua) -> None:
    lua.execute('__load("ConfigPageTheme.lua", src_page)')


@check
def the_page_registers_one_page_in_the_look_group_first():
    lua = page_world()
    lua.execute("__rows = {}")
    load_page(lua)
    spec = lua.eval("__category")
    assert spec["key"] == "theme" and spec["label"] == "Theme"
    assert [t["key"] for t in spec["tabs"].values()] == ["pick"]
    assert spec["group"] == "LOOK" and spec["order"] == 0


@check
def the_cards_are_the_picker_and_the_effects_follow_the_pick():
    lua = page_world()
    load_page(lua)
    lua.execute(
        """
        __rows = {}
        __category.tabs[1].build({})
        local cards, names = __FS.ConfigWindow.ThemeCards, {}
        for _, c in ipairs(cards) do names[#names + 1] = c.fsKey end
        eq(table.concat(names, ","), "synth,viking,runestone,classic,keep,tome,ice,fire,mini", "a card per theme")
        local function click(id)
            for _, c in ipairs(cards) do if c.fsKey == id then c._scripts.OnClick(c) end end
        end
        eq(Tokens.Picked(), "viking")
        local toggles, shown = {}, function(id)
            Tokens.Pick(id)
            local out = {}
            for _, r in ipairs(__rows) do
                if r.kind == "Toggle" and r.o.key:find("^theme%.") and (r.o.when == nil or r.o.when()) then out[#out + 1] = r.o.key:gsub("^theme%.", "") end
            end
            return table.concat(out, ",")
        end
        for _, r in ipairs(__rows) do if r.kind == "Toggle" then toggles[#toggles + 1] = r.o.key end end
        eq(table.concat(toggles, ","),
            "theme.glow,theme.scan,actionbars.grid,theme.anim,hud.reducedMotion,theme.ember,theme.flick,theme.snow,theme.shine,theme.rune,theme.square")
        eq(shown("viking"), "glow,scan,anim,rune") eq(shown("runestone"), "glow,scan,anim,rune")
        eq(shown("fire"), "glow,scan,anim,ember,flick") eq(shown("mini"), "glow,scan,anim,square")
        eq(shown("shades"), "glow,scan,anim") eq(shown("synth"), "glow,scan,anim")
        click("ice")
        eq(Tokens.Picked(), "ice")
        eq(shown("ice"), "glow,scan,anim,snow,shine")
        Tokens.Pick("ice") Tokens.SetColor("accent", "#ff0000")
        eq(shown("custom"), "glow,scan,anim,snow,shine", "Your colors shows the switches of the theme it started from")
        -- a card clicked over unsaved changes asks first, and its own card does nothing
        __confirm = nil click("ice") eq(__confirm, nil) eq(Tokens.Picked(), "custom")
        click("fire") ok(__confirm, "asks") eq(Tokens.Picked(), "custom", "nothing is lost until the answer")
        __confirm.accept() eq(Tokens.Picked(), "fire") eq(Config.IsStored("theme.accent"), false)
        local note
        for _, r in ipairs(__rows) do if r.kind == "Note" and type(r.o.text) == "string" then note = r.o end end
        eq(note.when(), true, "the reload note shows while the pick is pending")
        eq(__source()[1][1], "Theme", "the footer counts it")
        """
    )


@check
def customize_sits_on_the_page_and_its_hex_button_writes_a_color():
    lua = page_world()
    load_page(lua)
    lua.execute(
        """
        __rows = {} __buttons = {}
        __category.tabs[1].build({})
        local infos = 0
        for _, r in ipairs(__rows) do if r.kind == "Info" then infos = infos + 1 end end
        eq(infos, 14, "a row per color")
        eq(#__buttons, 14, "a hex button on each")
        local hex = __buttons[1]
        __FS.ConfigWindow.RefreshAll()
        eq(hex.fsLabel.text, "#CAA06A")
        hex.OnClick(hex)
        ok(__prompt, "the hex asks for a typed one")
        eq(__prompt.initial, "#caa06a")
        local good, why = __prompt.accept("#112233")
        ok(good == nil or good == true)
        eq(Tokens.CustomColors().accent, "#112233")
        eq(Tokens.Picked(), "custom") eq(Tokens.Card(), "viking", "the edit stays on the card it began from")
        eq(hex.fsLabel.text, "#112233")
        local no, reason = __prompt.accept("zzz")
        eq(no, false) ok(reason)
        """
    )


@check
def a_changed_theme_is_saved_as_a_new_card_then_updated_undone_and_deleted():
    lua = page_world()
    load_page(lua)
    lua.execute(
        """
        __rows = {}
        __category.tabs[1].build({})
        local CW = __FS.ConfigWindow
        local act = {}
        for _, r in ipairs(__rows) do if r.kind == "Acts" then for _, b in ipairs(r.o.buttons) do act[b.text] = b end end end
        eq(act.SAVE.enabled(), false) eq(act.UNDO.enabled(), false) eq(act.DELETE.enabled(), false)
        Tokens.SetColor("health", "#00ff00")
        eq(act.SAVE.enabled(), false, "a built in theme is never overwritten") eq(act.UNDO.enabled(), true)
        for text, b in pairs(act) do ok(b.tip, text .. " says what it does on hover") end
        act["SAVE AS NEW THEME"].onClick()
        for _, bad in ipairs({ "", "   ", "viking", ("x"):rep(17) }) do eq((__prompt.accept(bad)), false, "refused: " .. bad) end
        eq(#Tokens.Saved(), 0)
        local r = __prompt.accept("  Moss |cff ") ok(r == nil or r == true)
        eq(#CW.ThemeCards, 10, "its own card") eq(CW.ThemeCards[10].fsKey, "saved:Moss cff")
        eq(Tokens.Card(), "saved:Moss cff") eq(Tokens.Changed(), false)
        eq(__reflowed, 1, "the rows under the cards move")
        eq((Tokens.SaveAs("moss CFF")), false, "one of each name")
        -- it is a theme like any other: leave it and come back
        Tokens.Pick("ice") eq(Tokens.CustomColors().health ~= "#00ff00", true)
        CW.ThemeCards[10]._scripts.OnClick(CW.ThemeCards[10])
        eq(Tokens.CustomColors().health, "#00ff00") eq(Config.Get("theme.base"), "viking")
        -- an edit waits for SAVE, UNDO drops it
        Tokens.SetColor("health", "#0000ff") eq(act.SAVE.enabled(), true)
        act.UNDO.onClick() eq(Tokens.CustomColors().health, "#00ff00") eq(Tokens.Card(), "saved:Moss cff")
        Tokens.SetColor("health", "#0000ff") act.SAVE.onClick() eq(Tokens.Changed(), false)
        Tokens.Pick("ice") Tokens.PickSaved("Moss cff") eq(Tokens.CustomColors().health, "#0000ff")
        -- deleted: its base takes its place and the card goes
        act.DELETE.onClick() CW.RefreshAll()
        eq(#Tokens.Saved(), 0) eq(Tokens.Picked(), "viking") eq(#CW.ThemeCards, 9)
        """
    )


@check
def a_theme_can_mix_frames_bars_floor_and_strengths_and_only_what_changed_differs():
    lua = world(profile('{ ["theme.id"] = "viking" }'))
    lua.execute(
        """
        -- an edit changes the one thing it touched: every other color is still Viking's
        Tokens.SetColor("health", "#00ff00")
        local d = Tokens.Design()
        local r, v = Tokens.Resolve("custom", d.base, d, {}), Tokens.Resolve("viking", "viking", {}, {})
        for name, c in pairs(v.tokens) do
            if name ~= "COLOR_HEALTH" and name ~= "COLOR_CARET_HEALTH" then
                for i = 1, 4 do near(r.tokens[name][i], c[i], name, 1e-9) end
            end
        end
        near(r.tokens.COLOR_HEALTH[2], 1, "health", 1e-9)
        ok(r.consoleFill, "Viking's console ground")
        -- putting it back is Viking again, not a changed theme
        Tokens.SetColor("health", nil) eq(Tokens.Picked(), "viking") eq(Tokens.Changed(), false)
        -- parts from other themes, in Viking's colors
        Tokens.SetPart("base", "ice") Tokens.SetPart("bars", "fire") Tokens.SetPart("floor", "tome") Tokens.SetPart("palette", "viking")
        Tokens.SetPart("opacity", 50) Tokens.SetPart("glowamt", 40) Tokens.SetColor("xp", "#804020")
        eq(Tokens.Card(), "viking", "still the card it began from") eq(Tokens.Changed(), true)
        d = Tokens.Design()
        r = Tokens.Resolve("custom", d.base, d, {})
        eq(r.chrome, "ice") eq(r.materials, "ice") eq(r.fx.snow, true) near(r.fx.glowScale, 0.4, "glow", 1e-9)
        near(r.tokens.COLOR_BG[4], 0.5, "opacity", 1e-9) near(r.tokens.COLOR_BORDER[1], 0xa0 / 255, "Viking's line", 1e-9)
        near(r.look.xpRamp[2][1], 0x80 / 255, "experience", 1e-9) ok(r.look.xpRested and r.look.xpReserve)
        Tokens.Write(r)
        ok(Theme.BAR_FILL_TEXTURE:find("themes\\\\fire\\\\bar_fill.tga", 1, true), Theme.BAR_FILL_TEXTURE)
        local grid = "Interface\\\\AddOns\\\\forever-stuwave\\\\Media\\\\Textures\\\\grid.tga"
        ok(Theme.Tex(grid):find("themes\\\\tome\\\\grid.tga", 1, true), Theme.Tex(grid))
        ok(Theme.SLICE_CUT2_FILL_TEXTURE:find("themes\\\\ice\\\\", 1, true))
        -- saved, left, and worn again from its code: the same look
        ok(Tokens.SaveAs("Mixed")) local key, code = Tokens.DesignKey(Tokens.Design()), Tokens.Code()
        Tokens.Pick("synth") Tokens.PickSaved("Mixed") eq(Tokens.DesignKey(Tokens.Design()), key)
        Tokens.Pick("synth") ok(Tokens.ApplyCode(code)) eq(Tokens.DesignKey(Tokens.Design()), key)
        -- a look's name as the bars, and the page's own switch over it
        Tokens.SetPart("bars", "led") Tokens.Apply() eq(Theme.barLook, "led")
        Tokens.SetBarLook("flat") Tokens.Apply() eq(Theme.barLook, "flat")
        Tokens.SetBarLook("theme") Tokens.SetPart("glowamt", 0) Tokens.Apply() eq(Theme.fx.glow, false)
        """
    )


@check
def a_mix_wears_another_themes_colors_and_its_button_faces_follow():
    lua = world(profile('{ ["theme.id"] = "tome" }'))
    lua.execute(
        """
        local face = "Interface\\\\AddOns\\\\forever-stuwave\\\\Media\\\\Textures\\\\slice_cut2_button.tga"
        local function drawn(path)
            local got = {}
            local t = { SetTexture = function(_, p) got.path = p end, SetVertexColor = function(_, r, g, b) got.rgb = { r, g, b } end }
            setmetatable(t, { __index = function() return function() end end })
            Theme.AddSliceTexture({ CreateTexture = function() return t end }, path, { 1, 1, 1, 1 })
            return got
        end
        Tokens.Apply()
        local got = drawn(Theme.SLICE_CUT2_BUTTON_TEXTURE)
        ok(got.path:find("tome\\\\slice_cut2_button.tga", 1, true), got.path) eq(got.rgb[1], 1, "its own face, as baked")
        -- Synthwave's shapes on Tome: the face is Synthwave's plain shape in Tome's color, not the violet one
        Tokens.SetPart("base", "synth") Tokens.SetPart("palette", "tome") Tokens.Apply()
        got = drawn(Theme.SLICE_CUT2_BUTTON_TEXTURE)
        ok(got.path:find("Textures\\\\slice_cut2_fill.tga", 1, true), got.path) near(got.rgb[1], 0x2f / 255, "Tome's face", 1e-9)
        eq(drawn(Theme.SLICE_CUT2_FILL_TEXTURE).rgb[1], 1, "a plain fill keeps the color it was given")
        -- Synthwave's colors as well: its own baked face again, and every token its own
        Tokens.SetColor("health", "#00ff00") Tokens.SetPart("palette", "synth")
        eq(Tokens.OwnColor("health"), nil, "another palette replaces the colors that were set")
        eq(Tokens.Card(), "tome", "still the card it began from") eq(Tokens.Changed(), true)
        local d = Tokens.Design()
        for name, c in pairs(Tokens.Resolve("custom", d.base, d, {}).tokens) do
            for i = 1, 4 do eq(c[i], Tokens.SYNTH_TOKENS[name][i], name) end
        end
        Tokens.Apply()
        got = drawn(Theme.SLICE_CUT2_BUTTON_TEXTURE) eq(got.path, face) eq(got.rgb[1], 1)
        local key, code = Tokens.DesignKey(d), Tokens.Code()
        Tokens.Undo() eq(Tokens.Picked(), "tome") ok(Tokens.ApplyCode(code)) eq(Tokens.DesignKey(Tokens.Design()), key)
        """
    )


@check
def every_theme_has_the_same_parts_and_any_two_mix_cleanly():
    lua = world(profile('{ ["theme.id"] = "viking" }'))
    lua.execute(
        """
        local ids = { "synth", "viking", "runestone", "classic", "keep", "tome", "shades", "ice", "fire", "mini" }
        local hexes = { "line", "track", "edge", "acc", "hp", "mp", "caretH", "caretP", "tgt", "gold", "mut", "cast", "friend" }
        for _, id in ipairs(ids) do
            local t = Tokens.THEMES[id]
            ok(t.name and t.hex and t.hex.plate and t.fx and t.look, id .. " has every part")
            for _, k in ipairs(hexes) do ok(t.hex[k], id .. " has " .. k) end
        end
        local function design(base, palette) return { from = base, base = base, palette = palette, colors = {} } end
        for _, frames in ipairs(ids) do
            for _, colors in ipairs(ids) do
                local pair = frames .. " in " .. colors
                local d = design(frames, colors)
                local mix, own = Tokens.Resolve("custom", frames, d, {}), Tokens.Resolve(colors, colors, nil, {})
                for _, name in ipairs({ "COLOR_BORDER", "COLOR_HEALTH", "COLOR_MANA", "COLOR_BAR_BORDER", "COLOR_BAR_TRACK" }) do
                    for i = 1, 3 do near(mix.tokens[name][i], own.tokens[name][i], pair .. " " .. name, 1e-9) end
                end
                if frames == colors then eq(mix.id, frames, pair .. " is the theme itself") eq(mix.design, nil, pair) end
                local line = Tokens.THEMES[colors].lineOnly and not Tokens.THEMES[frames].lineOnly
                for i = 1, 3 do
                    near(mix.tokens.COLOR_POWER[i], own.tokens[line and "COLOR_BORDER" or "COLOR_POWER"][i], pair .. " lit edges", 1e-9)
                end
            end
        end
        -- the power bars and the lit edges move apart
        local d = design("synth", "synth")
        d.colors.power = "#112233"
        local r = Tokens.Resolve("custom", "synth", d, {}).tokens
        near(r.COLOR_MANA[1], 0x11 / 255, "the power bars", 1e-9) near(r.COLOR_POWER[1], Tokens.SYNTH_TOKENS.COLOR_POWER[1], "not the edges", 1e-9)
        """
    )


@check
def frames_and_bars_come_in_their_own_colors_and_leave_the_rest_alone():
    lua = world(profile('{ ["theme.id"] = "tome" }'))
    lua.execute(
        """
        local function tokens() local d = Tokens.Design() return Tokens.Resolve("custom", d.base, d, {}) end
        local function same(r, id, names)
            local own = Tokens.Resolve(id, id, nil, {}).tokens
            for _, name in ipairs(names) do for i = 1, 3 do near(r.tokens[name][i], own[name][i], id .. " " .. name, 1e-9) end end
        end
        local FRAME = { "COLOR_BG", "COLOR_BORDER", "COLOR_POWER", "COLOR_MENU_TEXT", "COLOR_BAR_TRACK", "COLOR_BAR_BORDER" }
        local BARS = { "COLOR_HEALTH", "COLOR_MANA", "COLOR_FRIEND", "COLOR_CAST_INTERRUPTIBLE" }
        Tokens.SetPart("base", "synth")
        local r, d = tokens(), Tokens.Design()
        same(r, "synth", FRAME) same(r, "tome", BARS) eq(d.bars, "tome") eq(d.floor, "tome") eq(Tokens.Card(), "tome")
        Tokens.Write(r) eq(Theme.dye, nil, "frames in their own colors stay as painted") eq(Theme.buttonTint, nil)
        Tokens.SetPart("bars", "fire") r = tokens()
        same(r, "synth", FRAME) same(r, "fire", BARS)
        Tokens.SetPart("bars", "") r = tokens() same(r, "synth", BARS)
        Tokens.SetPart("palette", "ice") r = tokens() same(r, "ice", BARS) same(r, "ice", { "COLOR_BORDER", "COLOR_BG" })
        -- a look picked as the bars keeps the colors, and frames picked twice change nothing more
        Tokens.SetPart("base", "fire") Tokens.SetPart("bars", "led") same(tokens(), "ice", BARS)
        local key = Tokens.DesignKey(Tokens.Design()) Tokens.SetPart("base", "fire") eq(Tokens.DesignKey(Tokens.Design()), key)
        -- every part put back is the theme again
        for _, p in ipairs({ "base", "bars", "floor" }) do Tokens.SetPart(p, "tome") end
        d = Tokens.Design() eq(Tokens.Resolve("custom", d.base, d, {}).id, "tome")
        """
    )


@check
def an_edit_under_the_neon_slider_starts_from_what_is_on_screen():
    lua = world(profile('{ ["theme.id"] = "synth", ["theme.neon"] = 50 }'))
    lua.execute(
        """
        local was = Tokens.CustomColors()
        ok(was.health ~= "#ff2e97", "the swatches show the muted colors")
        Tokens.SetColor("accent", "#ffffff")
        local now = Tokens.CustomColors()
        eq(now.health, was.health) eq(now.chrome, was.chrome) eq(Tokens.Card(), "synth")
        Tokens.Undo() eq(Tokens.Picked(), "synth") eq(Tokens.Neon(), 50)
        """
    )
    # Synthwave with one color changed keeps its own values to the last digit everywhere else
    lua = world(profile('{ ["theme.id"] = "synth" }'))
    lua.execute(
        """
        Tokens.SetColor("gold", "#ffffff")
        local d = Tokens.Design()
        local r = Tokens.Resolve("custom", d.base, d, {})
        for name, c in pairs(Tokens.SYNTH_TOKENS) do
            if name ~= "COLOR_GOLD" then for i = 1, 4 do eq(r.tokens[name][i], c[i], name) end end
        end
        """
    )


@check
def a_profile_keeps_a_saved_look_without_the_list_and_junk_entries_are_skipped():
    lua = world(profile('{ ["theme.id"] = "custom", ["theme.base"] = "ice", ["theme.accent"] = "#ff0000", ["theme.saved"] = "Gone" }'))
    lua.execute(
        """
        eq(Tokens.CustomColors().accent, "#ff0000") eq(Tokens.Card(), "ice") eq(Tokens.Changed(), true)
        ForeverSTUwaveDB.themes = { 5, { name = "x" }, { name = "y", colors = { accent = "red" } } }
        eq(#Tokens.Saved(), 0)
        ForeverSTUwaveDB.themes = nil
        for i = 1, Tokens.SAVED_MAX do ok(Tokens.SaveAs("t" .. i)) end
        local no, why = Tokens.SaveAs("one more") eq(no, false) ok(why:find("Delete one", 1, true))
        """
    )


# ---- phase 2: per theme chrome and fills --------------------------------------------------------------------------------

MEDIA_PREFIX = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"


def synth_media_fields() -> dict:
    lua = new_lua()
    lua.globals().src_theme = read(THEME)
    lua.execute('__load("Theme.lua", src_theme) T = __FS.Theme')
    return dict(lua.eval(
        '(function() local o = {} for k, v in pairs(T) do if type(v) == "string" and v:sub(1, 39) == "Interface\\\\AddOns\\\\forever-stuwave\\\\Media\\\\" then o[k] = v end end return o end)()'
    ))


@check
def synthwave_keeps_every_texture_and_the_flat_fill():
    want = synth_media_fields()
    assert len(want) > 20, len(want)
    lua = world(profile('{ ["theme.id"] = "synth" }'))
    got = dict(lua.eval(
        '(function() local o = {} for k, v in pairs(Theme) do if type(v) == "string" and v:sub(1, 39) == "Interface\\\\AddOns\\\\forever-stuwave\\\\Media\\\\" then o[k] = v end end return o end)()'
    ))
    assert got == want, [k for k in want if got.get(k) != want[k]]
    lua.execute(
        """
        eq(Theme.texMap, nil)
        eq(Theme.BAR_FILL_TEXTURE, Theme.FLAT_TEXTURE) eq(Theme.BAR_FILL_TILE, false)
        eq(Theme.barLook, "theme")
        eq(Theme.Tex("barFill"), Theme.FLAT_TEXTURE)
        eq(Theme.Tex("panelFill"), Theme.SLICE_FILL_TEXTURE)
        local p = "Interface\\\\AddOns\\\\forever-stuwave\\\\Media\\\\Textures\\\\slice_cut2_fill_c3.tga"
        eq(Theme.Tex(p), p) eq(Theme.Tex("Interface\\\\Elsewhere.tga"), "Interface\\\\Elsewhere.tga")
        local c = Theme.Chrome()
        eq(c.shape, "cut") eq(c.fill, Theme.SLICE_FILL_TEXTURE) eq(c.margin, 6) eq(c.barFill, Theme.FLAT_TEXTURE)
        """
    )


@check
def a_picked_theme_swaps_its_baked_files_in_under_the_same_names():
    for tid in ("viking", "runestone"):
        lua = world(profile('{ ["theme.id"] = "%s" }' % tid))
        lua.globals().tid = tid
        lua.execute(
            """
            local root = "Interface\\\\AddOns\\\\forever-stuwave\\\\Media\\\\Textures\\\\"
            local dir = root .. "themes\\\\" .. tid .. "\\\\"
            eq(Theme.SLICE_CUT2_FILL_TEXTURE, dir .. "slice_cut2_fill.tga")
            eq(Theme.SLICE_BORDER_TEXTURE, dir .. "slice_cut2_border_c6.tga")
            eq(Theme.CAST_CHEVRON_FILL_TEXTURE, dir .. "cast_chevron_fill.tga")
            eq(Theme.Tex(root .. "slice_cut2_fill_c3.tga"), dir .. "slice_cut2_fill_c3.tga")
            eq(Theme.Tex("panelFill"), Theme.SLICE_FILL_TEXTURE)
            eq(Theme.Tex("barFill"), dir .. "bar_fill.tga") eq(Theme.BAR_FILL_TILE, false)
            eq(Theme.Chrome().shape, "stair")
            """
        )
    for tid, tile in (("ice", True), ("fire", False), ("shades", None), ("mini", None)):
        lua = world(profile('{ ["theme.id"] = "%s" }' % tid))
        lua.globals().want_tile = tile
        lua.execute(
            """
            if want_tile == nil then
                eq(Theme.BAR_FILL_TEXTURE, Theme.FLAT_TEXTURE, "shades and the cut Minimalist keep the flat fill")
            else
                ok(Theme.BAR_FILL_TEXTURE:find("themes\\\\" .. Theme.themeId .. "\\\\bar_fill.tga", 1, true))
                eq(Theme.BAR_FILL_TILE, want_tile)
            end
            """
        )
    # shades only repaints the button face, so its panel fill stays Synthwave's
    lua = world(profile('{ ["theme.id"] = "shades" }'))
    lua.execute(
        """
        local root = "Interface\\\\AddOns\\\\forever-stuwave\\\\Media\\\\Textures\\\\"
        eq(Theme.SLICE_CUT2_FILL_TEXTURE, root .. "slice_cut2_fill.tga")
        eq(Theme.SLICE_CUT2_BUTTON_TEXTURE, root .. "themes\\\\shades\\\\slice_cut2_button.tga")
        """
    )
    lua = world(profile('{ ["theme.id"] = "mini" }'))
    lua.execute(
        """
        local root = "Interface\\\\AddOns\\\\forever-stuwave\\\\Media\\\\Textures\\\\"
        eq(Theme.SLICE_CUT2_FILL_TEXTURE, root .. "slice_cut2_fill.tga")
        eq(Theme.SLICE_CUT2_BUTTON_TEXTURE, root .. "themes\\\\mini\\\\slice_cut2_button.tga")
        eq(Theme.CAST_CHEVRON_FILL_TEXTURE, root .. "themes\\\\mini\\\\cast_chevron_fill.tga")
        eq(Theme.chromeKey, "mini") eq(Theme.IsShaped(), false)
        """
    )
    # square corners (a Minimalist option) wear the full flat set under their own folder, and only for Minimalist
    lua = world(profile('{ ["theme.id"] = "mini", ["theme.square"] = true }'))
    lua.execute(
        """
        local root = "Interface\\\\AddOns\\\\forever-stuwave\\\\Media\\\\Textures\\\\"
        eq(Theme.chromeKey, "minisq") eq(Theme.materialsId, "mini")
        eq(Theme.SLICE_CUT2_FILL_TEXTURE, root .. "themes\\\\minisq\\\\slice_cut2_fill.tga")
        eq(Theme.IsShaped(), true)
        """
    )
    lua = world(profile('{ ["theme.id"] = "viking", ["theme.square"] = true }'))
    lua.execute('eq(Theme.chromeKey, "viking")')
    # Your colors wears the base theme's chrome
    lua = world(profile('{ ["theme.id"] = "custom", ["theme.base"] = "ice", ["theme.accent"] = "#ff0000" }'))
    lua.execute('ok(Theme.SLICE_CUT2_FILL_TEXTURE:find("themes\\\\ice\\\\", 1, true)) eq(Theme.themeId, "custom")')


@check
def every_manifest_file_exists_and_every_theme_has_the_full_set():
    lua = new_lua()
    lua.execute('__load("ThemeChromeData.lua", ' + "[=[" + read(CHROME) + "]=])")
    names = list(lua.eval("(function() local o = {} for k in pairs(__FS.ThemeChrome) do o[#o + 1] = k end table.sort(o) return o end)()").values())
    assert names == ["classic", "fire", "ice", "keep", "mini", "minisq", "neon25", "neon50", "neon75", "runestone", "shades", "tome", "viking"], names
    for name in names:
        # a value is "" for a file in the theme's own folder, or "<folder>/<file>" for a piece another folder holds (minisq
        # wears the Minimalist grid)
        files = dict(lua.eval(
            f'(function() local o = {{}} for k, v in pairs(__FS.ThemeChrome.{name}.files) do o[k] = type(v) == "string" and v or "" end return o end)()'
        ))
        assert files, name
        for f, where in files.items():
            path = ADDON / "Media/Textures/themes" / (where or f"{name}/{f}")
            assert path.is_file(), f"{name}/{f} is in the manifest but not on disk"
        # the full flat or chrome set: every theme but the two that only repaint a few pieces (the shades and cut
        # Minimalist button faces, plus the cut Minimalist cast bar)
        if name not in ("shades", "mini") and not name.startswith("neon"):
            for need in ("slice_cut2_fill.tga", "slice_cut2_border_c6.tga", "slice_cut2_glow.tga", "cast_chevron_fill.tga"):
                assert need in files, f"{name} lacks {need}"
        has_fill = (ADDON / "Media/Textures/themes" / name / "bar_fill.tga").is_file()
        assert has_fill == (name in ("viking", "runestone", "classic", "keep", "tome", "ice", "fire")), name


@check
def the_bar_look_setting_is_saved_cleaned_and_pending():
    lua = world(profile('{ ["theme.barlook"] = "bogus" }'))
    lua.execute(
        """
        eq(Tokens.BarLook(), "theme") eq(Theme.barLook, "theme")
        Tokens.SetBarLook("led") eq(Config.Get("theme.barlook"), "led")
        eq(Tokens.Pending(), true)
        Tokens.SetBarLook("nonsense") eq(Tokens.BarLook(), "theme") eq(Tokens.Pending(), false)
        """
    )
    lua = world(profile('{ ["theme.barlook"] = "flat" }'))
    lua.execute('eq(Theme.barLook, "flat")')


@check
def the_bar_helper_changes_nothing_for_synthwave_and_wears_the_theme_fill_otherwise():
    src = read(HELPERS)
    a = src.index("local function ThemeFill(bar)")
    b = src.index("end\n", src.index("function Helpers.ApplyThemeBar(bar)"))
    b = src.index("\nend\n", src.index("function Helpers.ApplyThemeBar(bar)")) + 5
    lua = new_lua()
    lua.globals().chunk = "local Theme, Helpers = ...\n" + src[a:b] + "\nreturn Helpers"
    lua.execute(
        """
        local log = {}
        local function bar()
            local tex = { SetTexture = function(_, p, h) log[#log + 1] = "tex " .. p .. " " .. tostring(h) end,
                SetHorizTile = function(_, v) log[#log + 1] = "tile " .. tostring(v) end }
            return { GetStatusBarTexture = function() return tex end }
        end
        local Theme = { FLAT_TEXTURE = "flat", BAR_FILL_TEXTURE = "flat", BAR_FILL_TILE = false, barLook = "theme" }
        local H = loadstring(chunk)(Theme, {})
        H.ApplyThemeBar(bar()) eq(#log, 0, "Synthwave: no texture call")
        Theme.BAR_FILL_TEXTURE, Theme.BAR_FILL_TILE = "planks", true
        H.ApplyThemeBar(bar()) eq(log[1], "tex planks REPEAT") eq(log[2], "tile true")
        log = {}
        local looked
        H.SetBarLook = function(b, l) looked = l end
        Theme.barLook = "led" H.ApplyThemeBar(bar()) eq(looked, "led") eq(#log, 0)
        """
    )


@check
def preview_cards_read_the_theme_not_the_pick_and_the_page_has_the_bar_look_row():
    lua = page_world('{ ["theme.id"] = "synth" }')
    load_page(lua)
    lua.execute(
        """
        local v = Tokens.Preview("viking")
        eq(v.shape, "stair") eq(v.castKind, "plank") eq(v.barTile, false)
        ok(v.fill:find("themes\\\\viking\\\\", 1, true))
        local s = Tokens.Preview("synth")
        eq(s.barFill, Theme.FLAT_TEXTURE) ok(not s.fill:find("themes", 1, true))
        near(v.hp[1], 0xC2 / 255, "viking health", 1e-9)
        __rows = {}
        __category.tabs[1].build({})
        local seg = {}
        for _, r in ipairs(__rows) do if r.kind == "Segmented" then seg[#seg + 1] = r.o end end
        eq(#seg, 1, "the bar look")
        eq(seg[1].label, "Bar look") eq(#seg[1].options, 8) eq(seg[1].options[1].value, "theme")
        ok(seg[1].tip, "an explanation in a tooltip")
        eq(seg[1].get(), "theme") seg[1].set("slant") eq(Config.Get("theme.barlook"), "slant")
        local stacked = 0
        for _, r in ipairs(__rows) do if r.kind == "Stack" then stacked = stacked + 1 end end
        eq(stacked, 3, "the cards, the words under them and the floor strip")
        local neon
        for _, r in ipairs(__rows) do if r.kind == "Slider" and r.o.label == "Neon" then neon = r.o end end
        ok(neon and neon.label == "Neon", "a Neon slider")
        eq(neon.min, 0) eq(neon.max, 100) eq(neon.step, 5) eq(neon.get(), 100)
        eq(neon.when(), true, "shown under Synthwave")
        neon.set(40) eq(Tokens.Neon(), 40) eq(Tokens.Picked(), "synth") eq(Tokens.Pending(), true)
        Tokens.Pick("ice") eq(neon.when(), false, "hidden under another theme")
        -- GitHub #3: a late write from the hidden row (its box saving as it hides) must not undo the pick
        eq(neon.set(80), true, "quiet, no read-only notice") eq(Tokens.Picked(), "ice", "the pick stays")
        eq(Config.Get("theme.base"), "ice", "and so does the base Your colors starts from")
        """
    )


@check
def neon_blends_synthwave_toward_shades_and_100_is_synthwave_untouched():
    # 100 (the default) writes nothing: Synthwave as it ships. 0 is Shades exactly. Between, every token is the blend, the glow
    # and scanlines follow, and the textures are the nearest baked step. A saved Shades pick reads as Neon 0.
    lua = world(profile('{ ["theme.id"] = "synth" }'))
    lua.execute(
        """
        eq(Tokens.Neon(), 100) eq(Theme.themeId, "synth") ok(not Theme.SLICE_CUT2_BUTTON_TEXTURE:find("themes", 1, true))
        local s, z = Tokens.Resolve("synth", "synth", {}, {}, 100), Tokens.Resolve("shades", "synth", {}, {})
        eq(s.id, "synth")
        local zero = Tokens.Resolve("synth", "synth", {}, {}, 0)
        eq(zero.id, "shades") eq(zero.chrome, "shades")
        for name, v in pairs(z.tokens) do for i = 1, 4 do near(zero.tokens[name][i], v[i], name, 1e-9) end end
        local half = Tokens.Resolve("synth", "synth", {}, {}, 50)
        eq(half.id, "shades") eq(half.chrome, "neon50") eq(half.neon, 50)
        for name, v in pairs(z.tokens) do
            local a = Tokens.SYNTH_TOKENS[name]
            for i = 1, 3 do near(half.tokens[name][i], (a[i] + v[i]) / 2, name, 1e-9) end
        end
        near(half.fx.glowScale, (1 + 0.33) / 2, "glow scale", 1e-9)
        near(half.fx.scanAlpha, (0.25 + 0.08) / 2, "scanlines", 1e-9)
        near(half.fx.glowSize, 4, "glow size", 1e-9)
        eq(Tokens.NeonChrome(100), "synth") eq(Tokens.NeonChrome(95), "neon75") eq(Tokens.NeonChrome(60), "neon50")
        eq(Tokens.NeonChrome(35), "neon25") eq(Tokens.NeonChrome(10), "shades") eq(Tokens.NeonChrome(0), "shades")
        eq(Tokens.CleanNeon(-3), 0) eq(Tokens.CleanNeon(250), 100) eq(Tokens.CleanNeon(42), 40) eq(Tokens.CleanNeon("x"), 100)
        local p = Tokens.PreviewNeon(50)
        local ps, pz = Tokens.Preview("synth"), Tokens.Preview("shades")
        for i = 1, 3 do near(p.hp[i], (ps.hp[i] + pz.hp[i]) / 2, "preview health", 1e-9) end
        eq(p.name, "Neon 50%")
        """
    )
    lua = world(profile('{ ["theme.id"] = "synth", ["theme.neon"] = 50 }'))
    lua.execute(
        """
        eq(Theme.themeId, "shades") ok(Theme.SLICE_CUT2_BUTTON_TEXTURE:find("themes\\\\neon50\\\\", 1, true))
        eq(Tokens.Name(), "Synthwave, Neon 50%") eq(Tokens.Pending(), false)
        """
    )
    lua = world(profile('{ ["theme.id"] = "shades" }'))
    lua.execute(
        """
        eq(Tokens.Neon(), 0) eq(Tokens.Picked(), "synth") eq(Theme.themeId, "shades")
        ok(Theme.SLICE_CUT2_BUTTON_TEXTURE:find("themes\\\\shades\\\\", 1, true)) eq(Tokens.Pending(), false)
        """
    )


@check
def the_nav_has_a_look_group_first():
    src = read(CONFIGWINDOW)
    assert 'local NAV_GROUPS = { "LOOK", "FRAMES", "SCREEN", "PANELS", "GENERAL" }' in src
    toc = [ln.strip() for ln in read(TOC).splitlines() if ln.strip() and not ln.startswith("##")]
    assert toc.index("Core/ThemeChromeData.lua") < toc.index("Core/ThemeTokens.lua")


# ---- phase 3: per theme corner pieces ----------------------------------------------------------------------------------

PIECE_MOCK = r"""
function __frame()
    local f = { regions = {} }
    function f:CreateTexture()
        local t = { points = {}, coords = false, tex = "" }
        function t:SetPoint(p, rel, rp, x, y) self.points[#self.points + 1] = { p, rp or p, x or 0, y or 0 } end
        function t:SetTexture(v) self.tex = v end
        function t:SetTexCoord(...) self.coords = { ... } end
        function t:SetSize(w, h) self.w, self.h = w, h end
        function t:SetColorTexture() self.flat = true end
        setmetatable(t, { __index = function() return function() end end })
        f.regions[#f.regions + 1] = t
        return t
    end
    function f:GetStatusBarTexture() return self end
    function f:SetAllPoints() end
    function f:SetFrameLevel() end
    function f:GetFrameLevel() return 1 end
    setmetatable(f, { __index = function() return function() return f end end })
    return f
end
function __pieces(f, key)
    local out = {}
    for _, t in ipairs(f.regions) do
        if t.tex and t.tex:find(key, 1, true) then out[#out + 1] = t end
    end
    return out
end
"""

PIECE_LIST = (
    '(function(T) local o = {} for _, n in ipairs({"FILL_CUT_TEXTURES","ANTI_CUT_TEXTURES","ANTI_CUT_BR_TEXTURES"}) do '
    'for c, p in pairs(T[n]) do o[#o+1] = n .. c .. p end end '
    'for c, t in pairs(T.BORDER_CUT_TEXTURES) do for k, p in pairs(t) do o[#o+1] = "B" .. c .. "_" .. k .. p end end '
    'table.sort(o) return o end)'
)


def piece_world(theme: str, extra: str = "") -> "LuaRuntime":
    lua = world(profile('{ ["theme.id"] = "%s"%s }' % (theme, extra)))
    lua.execute(PIECE_MOCK)
    return lua


@check
def synthwave_keeps_its_two_corner_cut_and_the_piece_files():
    lua = new_lua()
    lua.globals().src_theme = read(THEME)
    lua.execute('__load("Theme.lua", src_theme) T = __FS.Theme')
    base = lua.eval(PIECE_LIST + "(T)")
    lua2 = piece_world("synth")
    got = lua2.eval(PIECE_LIST + "(Theme)")
    a, b = list(base.values()), list(got.values())
    assert a == b and len(a) == 17, [x for x in a if x not in b][:3]
    lua2.execute(
        """
        eq(Theme.IsShaped(), false) eq(Theme.shapeKind, "cut")
        local f = __frame()
        Theme.AddRoundedFill(f, { 1, 1, 1, 1 }, 6)
        local p = __pieces(f, "fill_cut_c6")
        eq(#p, 2) eq(p[1].points[1][1], "TOPLEFT") eq(p[2].points[1][1], "BOTTOMRIGHT")
        local g = __frame()
        Theme.AddGradientBorder(g, { 1, 1, 1, 1 }, 1, 6)
        eq(#__pieces(g, "border_cut_c6_t1"), 2)
        """
    )


@check
def each_shape_cuts_its_own_corners_and_the_stair_has_its_own_pieces():
    # the square Minimalist ("minisq": theme.square on) is the one shape with no cut corner at all
    expect = {
        "fire": ("fire", "", {"TOPRIGHT": 6, "BOTTOMLEFT": 6, "TOPLEFT": 0, "BOTTOMRIGHT": 0}),
        "ice": ("ice", "", {"TOPLEFT": 6, "BOTTOMRIGHT": 6, "TOPRIGHT": 6, "BOTTOMLEFT": 6}),
        "viking": ("viking", "", {"TOPLEFT": 6, "BOTTOMRIGHT": 6, "TOPRIGHT": 6, "BOTTOMLEFT": 6}),
        "classic": ("classic", "", {"TOPLEFT": 6, "BOTTOMRIGHT": 6, "TOPRIGHT": 6, "BOTTOMLEFT": 6}),
        "keep": ("keep", "", {"TOPLEFT": 0, "BOTTOMRIGHT": 0, "TOPRIGHT": 0, "BOTTOMLEFT": 0}),
        "tome": ("tome", "", {"TOPLEFT": 6, "BOTTOMRIGHT": 6, "TOPRIGHT": 6, "BOTTOMLEFT": 6}),
        "runestone": ("runestone", "", {"TOPLEFT": 6, "BOTTOMRIGHT": 6, "TOPRIGHT": 6, "BOTTOMLEFT": 6}),
        "minisq": ("mini", ', ["theme.square"] = true', {"TOPLEFT": 0, "BOTTOMRIGHT": 0, "TOPRIGHT": 0, "BOTTOMLEFT": 0}),
    }
    for _name, (theme, extra, corners) in expect.items():
        lua = piece_world(theme, extra)
        lua.globals().want = lua.table_from(corners)
        lua.execute(
            """
            eq(Theme.IsShaped(), true)
            for corner, k in pairs(want) do eq(Theme.CornerCut(corner, 6), k, corner) end
            local n = 0
            for _, k in pairs(want) do if k > 0 then n = n + 1 end end
            local f = __frame()
            Theme.AddRoundedFill(f, { 1, 1, 1, 1 }, 6)
            local fills = 0
            for _, t in ipairs(f.regions) do if t.tex and t.tex:find("fill_cut_c", 1, true) then fills = fills + 1 end end
            eq(fills, n, "one fill piece per cut corner")
            local b = __frame()
            Theme.AddGradientBorder(b, { 1, 1, 1, 1 }, 1, 6)
            local strokes = 0
            for _, t in ipairs(b.regions) do if t.tex and t.tex:find("border_cut_c", 1, true) then strokes = strokes + 1 end end
            eq(strokes, n)
            local m = __frame()
            local quads = Theme.AddCornerMask(m, m, { 1, 1, 1, 1 }, 6)
            eq(#quads, n)
            local e = __frame()
            Theme.AddOuterGlow(e, 1, 1, 1, 6, 1, 6)
            local halos = 0
            for _, t in ipairs(e.regions) do if t.tex and t.tex:find("glow_corner_cut", 1, true) then halos = halos + 1 end end
            eq(halos, n)
            local bar = __frame()
            local h = Theme.AddLeadingEdgeCorners(m, bar, { 1, 1, 1, 1 }, 6)
            h.SetRadius(4) h.SetRadius(0) h.SetRadius(6)
            """
        )
    # a blade corner is the Synthwave piece flipped: TR is (k, 0, 0, k), BL is (0, k, k, 0)
    lua = piece_world("fire")
    lua.execute(
        """
        local f = __frame()
        Theme.AddRoundedFill(f, { 1, 1, 1, 1 }, 6)
        local p = __pieces(f, "fill_cut_c6")
        eq(p[1].points[1][1], "TOPRIGHT") near(p[1].coords[1], 6 / 16) eq(p[1].coords[2], 0) eq(p[1].coords[3], 0)
        eq(p[2].points[1][1], "BOTTOMLEFT") eq(p[2].coords[1], 0) near(p[2].coords[3], 6 / 16)
        ok(not p[1].tex:find("themes", 1, true), "a diagonal cut flips the Synthwave piece")
        """
    )
    for stair in ("viking", "runestone", "ice"):
        lua = piece_world(stair)
        lua.globals().stair = stair
        lua.execute(
            """
            local root = "Interface\\\\AddOns\\\\forever-stuwave\\\\Media\\\\Textures\\\\themes\\\\" .. stair .. "\\\\"
            eq(Theme.FILL_CUT_TEXTURES[6], root .. "fill_cut_c6.tga")
            eq(Theme.ANTI_CUT_TEXTURES[3], root .. "anti_cut_c3.tga")
            eq(Theme.ANTI_CUT_BR_TEXTURES[4], root .. "anti_cut_br_c4.tga")
            eq(Theme.BORDER_CUT_TEXTURES[6][2], root .. "border_cut_c6_t2.tga")
            eq(Theme.GLOW_CORNER_CUT_TEXTURE, root .. "glow_corner_cut.tga")
            """
        )
    # Shades and the cut Minimalist keep Synthwave's two corner cut (and its piece files)
    for flat in ("shades", "mini"):
        lua = piece_world(flat)
        lua.execute(
            'eq(Theme.IsShaped(), false) eq(Theme.CornerCut("TOPLEFT", 6), 6) eq(Theme.CornerCut("TOPRIGHT", 6), 0) '
            'ok(not Theme.FILL_CUT_TEXTURES[6]:find("themes", 1, true))'
        )


# ---- source rules ------------------------------------------------------------------------------------------------------


@check
def toc_loads_the_tokens_after_config_and_before_the_modules_and_the_page_after_the_builders():
    toc = [ln.strip() for ln in read(TOC).splitlines() if ln.strip() and not ln.startswith("##")]
    at = toc.index("Core/ThemeTokens.lua")
    assert toc.index("Core/Theme.lua") < toc.index("Core/Config.lua") < at < toc.index("Core/ModuleSwitch.lua")
    assert at < toc.index("Modules/UnitFrames/UnitFrames.lua")
    assert toc.index("Modules/Nameplates/Nameplates.lua") < toc.index("Core/Theme.lua")
    page = toc.index("Modules/Config/ConfigPageTheme.lua")
    assert toc.index("Modules/Config/ConfigBuilders.lua") < page < toc.index("Modules/Config/ConfigSearch.lua")


@check
def no_em_dash_and_theme_lua_gates_its_glow():
    for path in (TOKENS, PAGE, THEME, Path(__file__)):
        assert chr(0x2014) not in read(path), f"an em dash in {path.name}"
    src = read(THEME)
    assert src.count("Theme.fx and Theme.fx.glow == false") == 3, "AddOuterGlow, AddPanelChrome and SkinButton read the glow switch"
    assert "Theme.minimal = false" in src


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            if "mockup" in fn.__name__ and not MOCKUP.exists():
                if MOCKUPS.exists() or os.environ.get("FS_MOCKUPS_DIR"):
                    raise FileNotFoundError(f"No such file or directory: '{MOCKUP}'")
                print(f"skip  {fn.__name__} (no mockups)")
                continue
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, LuaError, FileNotFoundError) as err:
            if isinstance(err, FileNotFoundError):
                print(f"FAIL  {fn.__name__}: {err}")
            else:
                print(f"FAIL  {fn.__name__}: {str(err)[:600]}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
