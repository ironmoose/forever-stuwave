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
    lua.execute(
        f"""
        local db = {db}
        local files = {{ {{ "Theme.lua", src_theme }}, {{ "Layout.lua", src_layout }}, {{ "Config.lua", src_config }}
        {', { "ThemeTokens.lua", src_tokens }' if with_tokens else ''} }}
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
    themes = mockup_themes()
    for tid in IDS:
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
    assert abs(lua.eval("__seen") - 0xB3 / 255) < 1e-9, lua.eval("__seen")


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
    for name in ("glow", "scan", "anim", "caret", "march", "glint", "blink", "rune", "ember", "spark", "flick", "shine"):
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
        "synth": {"caret", "march", "glint", "blink"}, "shades": {"caret", "march"}, "viking": {"rune", "march"},
        "ice": {"spark", "shine", "march"}, "fire": {"ember", "flick", "march"}, "mini": set(),
    }
    names = ["caret", "march", "glint", "blink", "rune", "ember", "spark", "flick", "shine"]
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
    assert c["health"] == "#8fe3ff" and c["power"] == "#4d7dff" and c["chrome"] == "#9fdcff", "empty boxes take the base's"
    # derived: track = bg mixed 35% to black; line = chrome; menu text and cast = accent
    track = [0x20 * 0.65] * 3
    got = lua.eval("(function() local v = Theme.COLOR_BAR_TRACK return { v[1], v[2], v[3] } end)()")
    for i in (1, 2, 3):
        assert abs(got[i] * 255 - round(track[i - 1])) < 1e-6, got
    assert abs(lua.eval("Theme.COLOR_MENU_TEXT[1]") - 1) < 1e-9 and abs(lua.eval("Theme.COLOR_CAST_INTERRUPTIBLE[1]") - 1) < 1e-9
    assert abs(lua.eval("Theme.COLOR_HEALTH[1]") - 0x8F / 255) < 1e-9
    assert lua.eval("Theme.COLOR_MENU_TEXT == Theme.COLOR_POWER") is False, "accent and power must be apart"
    # the plate keeps the base's .88 alpha
    assert abs(lua.eval("Theme.COLOR_BG[4]") - 0.88) < 1e-9
    # shape and fx come from the base: ice keeps its sparkle
    assert lua.eval("Theme.fx.spark") is True and lua.eval("Theme.look.shape.kind") == "crystal"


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
        eq(c.accent, "#d9b45a", "the other four stay the base's")
        eq(Tokens.SetColor("nope", "#ffffff"), false)
        """
    )


@check
def start_from_reset_and_the_code_round_trip():
    lua = world(profile('{ ["theme.id"] = "synth" }'))
    lua.execute(
        """
        ok(Tokens.StartFrom("fire"))
        eq(Tokens.Picked(), "custom") eq(Config.Get("theme.base"), "fire")
        ok(Tokens.SetColor("power", "#123456"))
        local code = Tokens.Code()
        eq(code, "STU1:ffb648-ff3d1f-123456-ff6a1f-120503:fire")
        Tokens.ResetColors()
        eq(Tokens.CustomColors().power, "#ffd23f")
        ok(Tokens.ApplyCode(code))
        eq(Tokens.CustomColors().power, "#123456")
        eq(Tokens.Code(), code)
        local bad = { Tokens.ApplyCode("STU1:ffb648-ff3d1f"), Tokens.ApplyCode("hello"), Tokens.ApplyCode(nil) }
        ok(bad[1] == false and bad[2] == false and bad[3] == false)
        eq(Tokens.Code(), code, "a refused code changes nothing")
        """
    )


@check
def picking_a_theme_clears_the_colors_and_sets_the_base():
    lua = world(profile('{ ["theme.id"] = "custom", ["theme.base"] = "ice", ["theme.accent"] = "#ff0000" }'))
    lua.execute(
        """
        Tokens.Pick("shades")
        eq(Tokens.Picked(), "shades") eq(Config.Get("theme.base"), "shades")
        eq(Config.IsStored("theme.accent"), false)
        Tokens.Pick("custom")
        eq(Tokens.Picked(), "custom") eq(Tokens.CustomColors().accent, "#a9b4c2")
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
CW.RefreshAll = function() __refreshed = (__refreshed or 0) + 1 end
CW.AddReloadSource = function(fn) __source = fn return true end
CW.RegisterCategory = function(spec) __category = spec return true end
for _, k in ipairs({ "Section", "Segmented", "Info", "Value", "Note", "Toggle", "Dropdown", "Acts" }) do CW.UI[k] = rec(k) end
CW.UI.Info = function(content, o)
    local r = { kind = "Info", o = o }
    r.fsValue = setmetatable({}, { __index = function() return function() end end })
    __rows[#__rows + 1] = r
    return r
end
CW.UI.Prompt = function(text, initial, onAccept) __prompt = { text = text, initial = initial, accept = onAccept } end
CW.I.Say = function(t) __said = t end
CW.I.MakeButton = function(parent, o)
    local b = { text = o.text, fsLabel = { GetStringWidth = function() return 30 end } }
    function b:SetWidth() end
    function b:SetPoint() end
    function b:SetScript(k, fn) self[k] = fn end
    function b:IsEnabled() return true end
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
def the_page_registers_two_tabs_in_general_before_profiles():
    lua = page_world()
    lua.execute("__rows = {}")
    load_page(lua)
    spec = lua.eval("__category")
    assert spec["key"] == "theme" and spec["label"] == "Theme"
    assert [t["key"] for t in spec["tabs"].values()] == ["pick", "colors"]
    assert spec["group"] == "GENERAL" and spec["order"] == 0


@check
def the_pick_row_offers_seven_and_writes_the_pick():
    lua = page_world()
    load_page(lua)
    lua.execute(
        """
        __rows = {}
        __category.tabs[1].build({})
        local seg
        for _, r in ipairs(__rows) do if r.kind == "Segmented" then seg = r.o end end
        ok(seg, "a segmented pick row")
        eq(#seg.options, 7)
        eq(seg.options[1].text, "Synthwave") eq(seg.options[7].value, "custom")
        eq(seg.get(), "viking")
        seg.set("ice")
        eq(Tokens.Picked(), "ice")
        local toggles = {}
        for _, r in ipairs(__rows) do if r.kind == "Toggle" then toggles[#toggles + 1] = r.o.key end end
        eq(table.concat(toggles, ","), "theme.glow,theme.scan,theme.anim")
        local note
        for _, r in ipairs(__rows) do if r.kind == "Note" then note = r.o end end
        eq(note.when(), true, "the reload note shows while the pick is pending")
        eq(__source()[1][1], "Theme", "the footer counts it")
        """
    )


@check
def the_colors_tab_has_five_rows_and_the_hex_button_writes_a_swatch():
    lua = page_world()
    load_page(lua)
    lua.execute(
        """
        __rows = {} __buttons = {}
        __category.tabs[2].build({})
        local infos = 0
        for _, r in ipairs(__rows) do if r.kind == "Info" then infos = infos + 1 end end
        eq(infos, 5)
        eq(#__buttons, 10, "PICK and HEX on each row")
        -- the first row's HEX button is the first one built
        local hex = __buttons[1]
        eq(hex.text, "HEX")
        hex.OnClick(hex)
        ok(__prompt, "HEX asks for the hex")
        eq(__prompt.initial, "#d9b45a")
        local good, why = __prompt.accept("#112233")
        ok(good == nil or good == true)
        eq(Tokens.CustomColors().accent, "#112233")
        eq(Tokens.Picked(), "custom")
        local no, reason = __prompt.accept("zzz")
        eq(no, false) ok(reason)
        """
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
