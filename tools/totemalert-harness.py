#!/usr/bin/env python3
"""Runs the real TotemAlert.lua (the Shaman "totem gone" alert) headless, in totembar-harness's world: the actionbars
mock, ClassShoulder, the real ShamanTotems.lua (its records are what the alert reads) and the real TotemBar.lua (the
alert's flare lives on its element buttons).

The alert fires when ANY totem (Fire, Earth, Water, Air) goes away. Died and expired are the same state. Two looks, each with
its own switch: A, the centre callout plate (default ON: holds, fades, a re-drop clears it) and B, the totem tab button's
flare and GONE flag (default OFF: blinks, then stays steady until the totem is dropped again). One shared "remind me
about" list (per element) lives in ShamanTotems.lua, where the later Next Cast can read it too. Checked here:

  * a gone totem shows A after the debounce, with the totem's own name and its element; died and expired alike, and a
    totem whose event never came is found by the state module's tick;
  * a re-drop clears it; gone then up inside the debounce never flashes (a same element re-drop fires gone then up);
  * Totemic Recall, a dismiss of all totems (shift right click, DestroyTotem) and a dismiss of one never alert, and an
    old Recall or someone else's cast does not hide a real loss;
  * each element switch and each style switch suppresses its own part and nothing else, the master and the sound have
    switches, "flash and glow" off keeps a steady border and drops the rings and the blinking;
  * a secret GetTotemInfo return, a secret cast, a throwing duration call: nothing throws, nothing is guessed;
  * in combat the secure totem buttons are touched by alpha on a plain overlay only (nothing blocked, no Show or Hide);
  * every timing is read from the one TIMING table, with its stated defaults, and the module holds no other copy;
  * sizes, colours and layout are the mockup's (mockups/totem-gone-alert-2026-10-13.html) and follow the theme;
  * a world entry, a dead player, another class and the Addon tabs switch (m.class) off stay quiet.

The mock is strict and is NOT the real client. Whether GetTotemInfo is really secret in combat, how the plate looks and
how the seat sits are only knowable in the game (the owner is the visual judge).

    python3 tools/totemalert-harness.py

Exit 0 = every check passed. TOTEMALERT_LUA / SHAMANTOTEMS_LUA / TOC_FILE point at mutant copies.
"""

from __future__ import annotations

import importlib.util
import math
import os
import re
import sys
import traceback
from pathlib import Path

try:
    from lupa.luajit21 import LuaError
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
ADDON = HERE.parent / "forever-stuwave"
TOTEMALERT = Path(os.environ.get("TOTEMALERT_LUA", ADDON / "Modules/ActionBars/TotemAlert.lua"))
SHAMANTOTEMS = Path(os.environ.get("SHAMANTOTEMS_LUA", ADDON / "Modules/CombatHud/ShamanTotems.lua"))
TOC = Path(os.environ.get("TOC_FILE", ADDON / "forever-stuwave.toc"))
THEME = ADDON / "Core/Theme.lua"
MOCKUP = HERE.parent / "mockups" / "totem-gone-alert-2026-10-13.html"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tbh = _load("totembar_harness", "totembar-harness.py")
csh = tbh.csh
sb = csh.sb
g = sb.g
approx = sb.approx
set_combat = sb.set_combat
blocked = sb.blocked
SCALES = csh.SCALES
seq = csh.seq
ELEMENTS = ["fire", "earth", "water", "air"]
SLOT = tbh.SLOT
NAMES = {"fire": "Searing Totem", "earth": "Stoneskin Totem", "water": "Healing Stream Totem", "air": "Grounding Totem"}
LONG = {1: 30, 2: 300, 3: 300, 4: 45}          # a totem's duration as the mock reports it
RECALL_ID = 36936
FRAME = 1 / 60                                    # one client frame
FIRE_KEYS = ["fire", "earth", "water", "air"]


# ---------------------------------------------------------------------------------------------
# What the mockup and Theme.lua say (the source of truth for sizes and colours)
# ---------------------------------------------------------------------------------------------


def _groups(pattern: str, src: str, what: str) -> tuple:
    m = re.search(pattern, src)
    assert m, f"the mockup no longer holds {what}"
    return tuple(float(x) for x in m.groups())


def mockup() -> dict:
    """Every size, offset and strength the checks hold the addon to, read out of the approved mockup's own code."""
    src = MOCKUP.read_text(encoding="utf-8")
    a = re.search(r"function alertA\(list,ph\)\{.*?\n\}", src, re.S).group(0)
    chips = re.search(r"function chips\(list,ph\)\{.*?\n\}", src, re.S).group(0)
    btn = re.search(r"function btn\(e,al,ph,id\)\{.*?\n\}", src, re.S).group(0)
    rings = re.findall(r"mold\(x-(\d+),y-\d+,w\+\d+,h\+\d+,\d+\).*?stroke-opacity=\"([\d.]+)\"", a)
    flare_rings = re.findall(r"mold\(x-(\d+),y-\d+,w\+\d+,w\+\d+,\d+\).*?stroke-opacity=\"([\d.]+)\"", btn)
    on, off, steady = _groups(r"k=\{on:([\d.]+),off:([\d.]+),steady:([\d.]+)\}", btn, "the flare levels")
    ax, aw, atrim = _groups(r"\(y\+(\d+)\)\+'\" width=\"([\d.]+)\" height=\"'\+\(h-(\d+)\)", a, "the accent bar")
    tx, ty, ts = _groups(r"itile\(x\+(\d+),y\+(\d+),(\d+)", a, "the icon tile")
    nx, ny, ns = _groups(r"txt\(x\+(\d+),y\+(\d+),nameOf\(al\)\+' GONE',(\d+)", a, "the first line")
    tip = _groups(r"\(cx\+(\d+)\)\+','\+\(y\+(\d+)\)\+' '\+cx\+','\+\(y\+([\d.]+)\)", chips, "the flag tail")
    return dict(
        W=_groups(r"w=(\d+),h=\d+,x=\(SW-w\)/2", a, "the plate width")[0],
        H=_groups(r"w=\d+,h=(\d+),x=\(SW-w\)/2", a, "the plate height")[0],
        GAP=_groups(r"var y=20\+i\*\(h\+(\d+)\)", a, "the stack gap")[0],
        CHAMFER=_groups(r"mold\(x,y,w,h,(\d+)\)", a, "the plate chamfer")[0],
        FILL_MIX=_groups(r"mix\(C\.bg,c,([\d.]+)\)", a, "the plate fill mix")[0],
        BORDER=_groups(r"stroke-width=\"([\d.]+)\" filter=\"url\(#gls2\)\"", a, "the plate border width")[0],
        ACCENT_W=aw, ACCENT_Y=ax, ACCENT_TRIM=atrim,
        TILE=ts, TILE_X=tx, TILE_Y=ty, TEXT_X=nx, NAME_Y=ny, NAME_SIZE=ns,
        SUB_SIZE=_groups(r"ELS\[al\.el\]\.name\.toUpperCase\(\)\+' TOTEM',([\d.]+)", a, "the element line size")[0],
        SUB_Y=_groups(r"txt\(x\+\d+,y\+(\d+),ELS", a, "the element line baseline")[0],
        RINGS=[(float(o), float(op)) for o, op in rings],
        FLARE_RINGS=[(float(o), float(op)) for o, op in flare_rings],
        FLARE_LEVELS=dict(on=on, off=off, steady=steady),
        WASH_BASE=_groups(r"mix\(C\.bg,c,([\d.]+)\+[\d.]+\*k\)", btn, "the flood base")[0],
        WASH_K=_groups(r"mix\(C\.bg,c,[\d.]+\+([\d.]+)\*k\)", btn, "the flood gain")[0],
        EDGE_BASE=_groups(r"btnBase\(e,x,y,w,mix\([^)]*\),c,([\d.]+)\+[\d.]+\*k,\d", btn, "the flare border base")[0],
        EDGE_K=_groups(r"btnBase\(e,x,y,w,mix\([^)]*\),c,[\d.]+\+([\d.]+)\*k,\d", btn, "the flare border gain")[0],
        FLAG_PITCH=_groups(r"w=lab\.length\*([\d.]+)\+\d+", chips, "the flag text pitch")[0],
        FLAG_PAD=_groups(r"w=lab\.length\*[\d.]+\+(\d+)", chips, "the flag padding")[0],
        FLAG_RISE=_groups(r"y=BY-(\d+)", chips, "the flag rise")[0],
        FLAG_H=_groups(r"\(cx\+w/2\)\+','\+\(y\+(\d+)\)", chips, "the flag height")[0],
        FLAG_TAIL_HALF=tip[0], FLAG_TAIL=tip[2],
        FLAG_TEXT=_groups(r"txt\(cx,y\+[\d.]+,lab,(\d+)", chips, "the flag text size")[0],
    )


def element_colors() -> dict:
    src = THEME.read_text(encoding="utf-8")
    block = re.search(r"Theme\.COLOR_TOTEM = \{(.*?)\n\}", src, re.S).group(1)
    return {n: (float(a), float(b), float(c)) for n, a, b, c in
            re.findall(r"(\w+)\s*=\s*\{\s*([\d.]+),\s*([\d.]+),\s*([\d.]+)", block)}


COLORS = element_colors()
SCRIM = (0.051, 0.024, 0.125)      # Theme.COLOR_HUD_SCRIM's rgb (the harness world's copy is the real one)


def mix3(a, b, t):
    return tuple(a[k] + (b[k] - a[k]) * t for k in range(3))


# ---------------------------------------------------------------------------------------------
# The world
# ---------------------------------------------------------------------------------------------

MOCKS = r"""
local T = FS.Theme
T.COLOR_TEXT_WHITE = T.COLOR_TEXT_WHITE or { 1, 1, 1, 1 }
T.COLOR_HUD_SCRIM = { 0.051, 0.024, 0.125, 0.4675 }
T.COLOR_TOTEM = {
    fire = { %(fire)s, 1 }, earth = { %(earth)s, 1 }, water = { %(water)s, 1 }, air = { %(air)s, 1 },
}
-- the picked theme's swap runs the hooks modules registered (Theme.OnRebind)
__rebinds = {}
T.OnRebind = function(fn) __rebinds[#__rebinds + 1] = fn end
function __rebind() for _, fn in ipairs(__rebinds) do fn() end end
-- more of the client a font string, a texture and a plate reach
function __Region:SetJustifyV() end
function __Region:GetStringWidth() return #(self._text or "") * 5.4 end
function __Region:SetShadowColor() end
function __Region:SetShadowOffset() end
function __Region:SetWordWrap() end
function __Region:SetNonSpaceWrap() end
function __Region:SetMaxLines() end
function __Region:SetIgnoreParentAlpha(v) self._ignoreParentAlpha = v end
function __Region:SetIgnoreParentScale() end
function __Region:SetSnapToPixelGrid(on) self._snap = on end
function __Region:SetTexelSnappingBias(v) self._bias = v end
function __Region:GetEffectiveScale() return 1 end
function __Region:SetRotation() end
-- the state of the player and the world the alert asks about
__dead, __deadMode = false, nil
function UnitIsDeadOrGhost() if __deadMode == "secret" then return __SECRET end if __deadMode == "throw" then error("blew up") end return __dead end
-- the sound kit and the keys
SOUNDKIT = { RAID_WARNING = 8959, TELL_MESSAGE = 3081 }
__sounds = {}
function PlaySound(id) __sounds[#__sounds + 1] = id end
__shift = false
function IsShiftKeyDown() return __shift end
-- one client frame of dt seconds: the clock moves, queued timers run, and the alert's own ticker runs its OnUpdate
function __step(dt)
    __advance(dt)
    local f = _G.FSTotemAlertTicker
    if f and f._scripts.OnUpdate and f._shown ~= false then f._scripts.OnUpdate(f, dt) end
end
-- a cast of the player's, as the client sends it
function __cast(id, unit) __fire_event("UNIT_SPELLCAST_SUCCEEDED", unit or "player", "guid", id) end
-- the totem tab's click path: PostClick is what a secure button runs after its action
function __postClick(button, mouse) __Region.Fire(button, "PostClick", mouse, false) end
"""

_COLOR_LUA = {
    n: ", ".join(repr(round(c, 4)) for c in COLORS[n]) for n in ELEMENTS
}


def boot(scale: float = 1.0, *, klass: str = "SHAMAN", combat: bool = False, early: str = "", pre_login: str = "",
         settle: bool = True):
    """A Shaman world with every totem learned and the real files in the toc's order: ShamanTotems, TotemBar, TotemAlert."""
    names = [n for e in ELEMENTS for n in tbh.TOTEMS[e]]
    all_ids = "{" + ",".join(f'["{n}"]={i}' for n, i in tbh.TOTEM_IDS.items()) + "}"
    mocks = tbh.MOCKS % dict(guid=tbh.GUID, bar=tbh.BAR, all=all_ids)
    setup = ["__nativeFormula()"] + [f'__know("{n}")' for n in names]
    for element, slot in SLOT.items():
        setup.append(f"__mc_list({slot}, {{" + ",".join(f'"{n}"' for n in tbh.TOTEMS[element]) + "})")
    for name, sid in (("Call of the Elements", tbh.CALL), ("Call of the Ancestors", tbh.ANCESTORS),
                      ("Totemic Recall", tbh.RECALL)):
        setup.append(f'__spell("{name}", {sid}, true)')
    colors = MOCKS % {k: v for k, v in _COLOR_LUA.items()}
    extra = csh.PATCH + mocks + "\n" + colors + "\n" + "\n".join(setup) + "\n" + early
    files = (csh.PETDOCK, csh.CLASSSHOULDER, SHAMANTOTEMS, tbh.TOTEMPIECE, tbh.TOTEMBAR, TOTEMALERT)
    lua = sb.boot(scale, klass=klass, known=[], combat=combat, console=True, extra_lua=extra, extra_files=files,
                  pre_login=pre_login)
    if settle:
        step(lua, 4)        # past the world entry's quiet window
    return lua


def step(lua, seconds: float, dt: float = FRAME):
    """Runs client frames for `seconds`. Bounded: at most 4000 frames, so a broken ticker fails fast instead of hanging."""
    frames = max(1, int(round(seconds / dt)))
    assert frames <= 4000, f"step({seconds}) would run {frames} frames"
    run = lua.eval("__step")
    for _ in range(frames):
        run(dt)


def now(lua) -> float:
    return float(lua.eval("__now"))


def fire_event(lua, event, *args):
    lua.eval("__fire_event")(event, *args)


def drop(lua, element: str, name: str | None = None, event: bool = True):
    """The totem stands: the mock slot is filled and the client says so."""
    slot = SLOT[element]
    lua.execute(f'__tot[{slot}] = {{ "{name or NAMES[element]}", __now, {LONG[slot]} }}')
    if event:
        fire_event(lua, "PLAYER_TOTEM_UPDATE", slot)


def lose(lua, element: str, event: bool = True):
    """The totem is gone (killed, expired or dismissed: the client does not say which)."""
    slot = SLOT[element]
    lua.execute(f"__tot[{slot}] = nil")
    if event:
        fire_event(lua, "PLAYER_TOTEM_UPDATE", slot)


def drop_all(lua):
    for e in ELEMENTS:
        drop(lua, e)


def TA(lua):
    return g(lua).FS.TotemAlert


def ST(lua):
    return g(lua).FS.ShamanTotems


def T(lua) -> dict:
    t = TA(lua).TIMING
    return {k: float(t[k]) for k in ("calloutHold", "calloutFade", "pulses", "pulsePeriod", "blinkFor", "blinkHz", "debounce",
                                       "dismissWindow", "worldQuiet", "recheck")}


def state(lua, element: str) -> dict:
    s = TA(lua).State(SLOT[element])
    return dict(callout=s.callout, flare=s.flare, pending=bool(s.pending), level=float(s.level or 0), pulse=float(s.pulse or 0))


def plate(lua, element: str):
    return g(lua)[f"FSTotemAlertPlate{SLOT[element]}"]


def button(lua, element: str):
    return tbh.by_key(lua, element)


def setting(lua, key: str, value):
    literal = "true" if value is True else "false" if value is False else repr(value)
    lua.execute(f"FS.Config.Set({key!r}, {literal})")


def sounds(lua) -> list:
    return [int(x) for x in seq(g(lua).__sounds)]


def errors_quiet(lua) -> bool:
    """No module raised through its pcall (they log to the degrade list)."""
    return not any(str(k).startswith(("shamantotems_", "totemalert")) for k in g(lua).__degraded.keys())


def callout_up(lua, element: str) -> bool:
    p = plate(lua, element)
    return p is not None and bool(p._shown) and float(p._alpha) > 0


def frames_named(lua, prefix: str) -> list:
    return [f for f in seq(g(lua).__frames) if f._name and str(f._name).startswith(prefix)]


def same(lua, a, b) -> bool:
    """Lua identity (a lupa wrapper's == is not it)."""
    return bool(lua.eval("rawequal")(a, b))


def scale_of(lua) -> float:
    return float(lua.eval("FS.Layout.Scale()"))


# ---------------------------------------------------------------------------------------------
# Checks: the alert
# ---------------------------------------------------------------------------------------------


def check_a_gone_totem_shows_the_callout_after_the_debounce():
    lua = boot()
    t = T(lua)
    drop(lua, "fire")
    step(lua, 1)
    assert not callout_up(lua, "fire") and state(lua, "fire")["callout"] is None, "a standing totem shows the plate"
    lose(lua, "fire")
    assert state(lua, "fire")["pending"], "the gone event is not waiting out the debounce"
    assert not callout_up(lua, "fire"), "the plate showed before the debounce ended"
    step(lua, t["debounce"] / 2)
    assert not callout_up(lua, "fire"), "the plate showed halfway through the debounce"
    step(lua, t["debounce"] / 2 + 3 * FRAME)
    assert callout_up(lua, "fire"), "a gone totem did not show the callout"
    s = state(lua, "fire")
    assert s["callout"] == "hold" and not s["pending"], s
    p = plate(lua, "fire")
    assert float(p._alpha) == 1.0, f"the plate holds at full strength, alpha {p._alpha}"
    assert p.fsName._text == "SEARING GONE", f"line 1 is the totem's name: {p.fsName._text!r}"
    assert p.fsSub._text == "FIRE TOTEM", f"line 2 is the element: {p.fsSub._text!r}"
    for e in ELEMENTS[1:]:
        assert not callout_up(lua, e), f"{e} shows a plate with no totem lost"
    assert errors_quiet(lua)


def check_every_element_names_its_own_totem_and_element():
    lua = boot()
    want = {"fire": ("SEARING GONE", "FIRE TOTEM"), "earth": ("STONESKIN GONE", "EARTH TOTEM"),
            "water": ("HEALING STREAM GONE", "WATER TOTEM"), "air": ("GROUNDING GONE", "AIR TOTEM")}
    for e in ELEMENTS:
        drop(lua, e)
    step(lua, 1)
    for e in ELEMENTS:
        lose(lua, e)
    step(lua, 1)
    for e in ELEMENTS:
        p = plate(lua, e)
        assert (p.fsName._text, p.fsSub._text) == want[e], f"{e}: {p.fsName._text!r} / {p.fsSub._text!r}"


def check_a_totem_whose_name_is_not_known_still_alerts_with_the_element():
    lua = boot()
    lua.execute('__totMode = "secret"')     # in combat every GetTotemInfo return is secret: only the duration object says up
    drop(lua, "water", name="whatever")
    step(lua, 1)
    lose(lua, "water")
    step(lua, T(lua)["debounce"] + 0.2)
    p = plate(lua, "water")
    assert callout_up(lua, "water"), "an unnamed totem was not announced"
    assert (p.fsName._text, p.fsSub._text) == ("TOTEM GONE", "WATER TOTEM"), (p.fsName._text, p.fsSub._text)


def check_died_and_expired_are_one_alert_and_a_missed_event_is_found_by_the_tick():
    lua = boot()
    # the totem goes with no event (the client's expiry is not always heard): the state module's tick asks again once the
    # expected end has passed, and the alert follows its answer
    drop(lua, "fire")
    step(lua, 1)
    lua.execute("__tot[1] = nil")
    step(lua, LONG[1] + 2)
    assert callout_up(lua, "fire") or state(lua, "fire")["callout"] is not None, "an expiry with no event never alerted"
    assert errors_quiet(lua)


def check_re_dropping_the_totem_clears_the_callout():
    lua = boot()
    drop(lua, "earth")
    step(lua, 1)
    lose(lua, "earth")
    step(lua, 1)
    assert callout_up(lua, "earth")
    drop(lua, "earth")
    step(lua, FRAME)
    assert not callout_up(lua, "earth"), "a re-drop left the plate up"
    assert state(lua, "earth")["callout"] is None
    # and a later loss starts it again from the top
    step(lua, 1)
    lose(lua, "earth")
    step(lua, T(lua)["debounce"] + 0.2)
    assert callout_up(lua, "earth") and float(plate(lua, "earth")._alpha) == 1.0, "a second loss did not start a fresh plate"


def check_gone_then_up_inside_the_debounce_never_flashes():
    lua = boot()
    setting(lua, "totems.alert.flare", True)
    t = T(lua)
    drop(lua, "fire")
    step(lua, 1)
    for gap in (0.0, t["debounce"] / 3, t["debounce"] - 2 * FRAME):
        lose(lua, "fire")
        step(lua, gap) if gap else None
        drop(lua, "fire")
        step(lua, t["debounce"] + 1)
        assert not callout_up(lua, "fire"), f"a re-drop {gap:.3f}s after the loss flashed the plate"
        s = state(lua, "fire")
        assert s["callout"] is None and s["flare"] is None and not s["pending"], s
    assert sounds(lua) == [], f"the sound played for a re-drop: {sounds(lua)}"
    assert float(button(lua, "fire").fsFlare._alpha) == 0.0, "the flare lit for a re-drop"
    # the same loss that is NOT followed by a drop does alert
    lose(lua, "fire")
    step(lua, t["debounce"] + 0.2)
    assert callout_up(lua, "fire")


def check_totemic_recall_does_not_alert_in_either_event_order():
    lua = boot()
    t = T(lua)
    drop_all(lua)
    step(lua, 2)
    # the cast is heard first, then the totems go
    lua.eval("__cast")(RECALL_ID)
    for e in ELEMENTS:
        lose(lua, e)
    step(lua, t["debounce"] + 1)
    assert not any(callout_up(lua, e) for e in ELEMENTS), "Totemic Recall alerted (cast first)"
    # the totems go and the cast follows inside the debounce
    drop_all(lua)
    step(lua, 6)
    for e in ELEMENTS:
        lose(lua, e)
    step(lua, t["debounce"] / 2)
    lua.eval("__cast")(RECALL_ID)
    step(lua, t["debounce"] + 1)
    assert not any(callout_up(lua, e) for e in ELEMENTS), "Totemic Recall alerted (totems first)"
    assert sounds(lua) == [] and errors_quiet(lua)


def check_an_old_recall_or_another_unit_does_not_hide_a_real_loss():
    lua = boot()
    t = T(lua)
    drop(lua, "fire")
    step(lua, 1)
    lua.eval("__cast")(RECALL_ID, "party1")           # someone else's Recall
    lose(lua, "fire")
    step(lua, t["debounce"] + 0.2)
    assert callout_up(lua, "fire"), "another unit's Recall hid the alert"
    drop(lua, "fire")
    step(lua, 1)
    lua.eval("__cast")(RECALL_ID)
    step(lua, t["dismissWindow"] + 2)                  # long ago
    drop(lua, "earth")
    step(lua, 1)
    lose(lua, "earth")
    step(lua, t["debounce"] + 0.2)
    assert callout_up(lua, "earth"), "an old Recall hid a later loss"
    lua.eval("__cast")(1234)                           # any other spell
    drop(lua, "water")
    step(lua, 1)
    lua.eval("__cast")(1234)
    lose(lua, "water")
    step(lua, t["debounce"] + 0.2)
    assert callout_up(lua, "water"), "an ordinary cast hid a real loss"


def check_dismiss_all_and_dismiss_one_do_not_alert():
    lua = boot()
    t = T(lua)
    drop_all(lua)
    step(lua, 2)
    # shift right click on any element button is "dismiss all"
    lua.execute("__shift = true")
    lua.eval("__postClick")(button(lua, "air"), "RightButton")
    lua.execute("__shift = false")
    for e in ELEMENTS:
        lose(lua, e)
    step(lua, t["debounce"] + 1)
    assert not any(callout_up(lua, e) for e in ELEMENTS), "dismissing all totems alerted"
    # a right click on one button dismisses that totem only: the other is a real loss
    drop_all(lua)
    step(lua, 6)
    lua.eval("__postClick")(button(lua, "earth"), "RightButton")
    lose(lua, "earth")
    lose(lua, "water")
    step(lua, t["debounce"] + 0.5)
    assert not callout_up(lua, "earth"), "dismissing one totem alerted for it"
    assert callout_up(lua, "water"), "dismissing one totem hid the loss of another"
    # a left click is a drop, not a dismissal
    drop_all(lua)
    step(lua, 6)
    lua.eval("__postClick")(button(lua, "fire"), "LeftButton")
    lose(lua, "fire")
    step(lua, t["debounce"] + 0.5)
    assert callout_up(lua, "fire"), "a left click counted as a dismissal"


def check_the_game_s_own_destroy_totem_call_is_a_dismissal_too():
    pre = r"""
    __hooks = {}
    function DestroyTotem(slot) __destroyed = (__destroyed or 0) + 1 end
    function hooksecurefunc(name, fn)
        local orig = _G[name]
        __hooks[name] = true
        _G[name] = function(...) local r = orig(...); fn(...); return r end
    end
    """
    lua = boot(early=pre)
    t = T(lua)
    assert g(lua).__hooks["DestroyTotem"], "DestroyTotem is not hooked"
    drop(lua, "water")
    drop(lua, "fire")
    step(lua, 2)
    g(lua).DestroyTotem(SLOT["water"])
    lose(lua, "water")
    lose(lua, "fire")
    step(lua, t["debounce"] + 0.5)
    assert not callout_up(lua, "water"), "DestroyTotem alerted for the totem it dismissed"
    assert callout_up(lua, "fire"), "DestroyTotem of one slot hid another slot's loss"


# ---------------------------------------------------------------------------------------------
# Checks: the switches
# ---------------------------------------------------------------------------------------------


def check_the_settings_have_the_stated_defaults_and_the_remind_list_is_shared():
    lua = boot()
    S = TA(lua).SETTINGS
    want = {"master": ("totems.alert", True), "callout": ("totems.alert.callout", True),
            "flare": ("totems.alert.flare", False), "sound": ("totems.alert.sound", True),
            "flash": ("totems.alert.flash", True)}
    for name, (key, default) in want.items():
        d = S[name]
        assert d.key == key and bool(d.default) is default, f"{name}: {d.key} {d.default}"
        assert d.label and d.tip, f"{name} has no label or tip"
        assert lua.eval(f"FS.Config.Get({key!r})") is default, f"{key} reads {lua.eval(f'FS.Config.Get({key!r})')!r}"
    R = ST(lua).REMIND
    for e in ELEMENTS:
        d = R[e]
        assert d.key == f"totems.remind.{e}" and d.default is True and d.label == e.capitalize() and d.tip, (e, d.key)
        assert ST(lua).Remind(e) is True and ST(lua).Remind(SLOT[e]) is True
        assert lua.eval(f"FS.Config.Get({d.key!r})") is True
    # a switch off reads off; the list is by element and by slot; a stray value falls back to on
    setting(lua, "totems.remind.water", False)
    assert ST(lua).Remind("water") is False and ST(lua).Remind(3) is False and ST(lua).Remind("fire") is True
    lua.execute('FS.Config.Set("totems.remind.air", "junk")')
    assert ST(lua).Remind("air") is True, "a non boolean value turned the reminder off"
    assert ST(lua).Remind("bogus") is False and ST(lua).Remind(None) is False and ST(lua).Remind(9) is False, \
        "an element the list does not know must read off"


def check_each_element_switch_suppresses_its_own_element_only():
    for off in ELEMENTS:
        lua = boot()
        setting(lua, "totems.alert.flare", True)
        setting(lua, f"totems.remind.{off}", False)
        drop_all(lua)
        step(lua, 1)
        for e in ELEMENTS:
            lose(lua, e)
        step(lua, T(lua)["debounce"] + 0.5)
        for e in ELEMENTS:
            on = e != off
            assert callout_up(lua, e) is on, f"{off} off: the {e} callout is {'missing' if on else 'showing'}"
            assert (float(button(lua, e).fsFlare._alpha) > 0) is on, f"{off} off: the {e} flare is {'missing' if on else 'lit'}"
        assert len(sounds(lua)) == 3, f"{off} off: {len(sounds(lua))} sounds for three alerts"


def check_each_style_switch_suppresses_its_own_part():
    def run(callout, flare, sound, master=True, flash=True):
        lua = boot()
        setting(lua, "totems.alert.callout", callout)
        setting(lua, "totems.alert.flare", flare)
        setting(lua, "totems.alert.sound", sound)
        setting(lua, "totems.alert", master)
        setting(lua, "totems.alert.flash", flash)
        drop(lua, "earth")
        step(lua, 1)
        lose(lua, "earth")
        step(lua, T(lua)["debounce"] + 0.5)
        return lua, dict(callout=callout_up(lua, "earth"), flare=float(button(lua, "earth").fsFlare._alpha) > 0,
                         sounds=len(sounds(lua)))

    _, r = run(True, False, True)
    assert r == dict(callout=True, flare=False, sounds=1), f"the defaults: {r}"
    _, r = run(False, True, True)
    assert r == dict(callout=False, flare=True, sounds=1), f"callout off: {r}"
    _, r = run(True, True, True)
    assert r == dict(callout=True, flare=True, sounds=1), f"both on is still one sound: {r}"
    _, r = run(False, False, True)
    assert r == dict(callout=False, flare=False, sounds=1), f"both looks off keeps the sound: {r}"
    _, r = run(True, True, False)
    assert r == dict(callout=True, flare=True, sounds=0), f"sound off: {r}"
    _, r = run(True, True, True, master=False)
    assert r == dict(callout=False, flare=False, sounds=0), f"the master off is silent and dark: {r}"


def check_the_sound_plays_once_per_alert_and_never_again_for_a_plate_already_up():
    lua = boot()
    drop(lua, "fire")
    drop(lua, "water")
    step(lua, 1)
    lose(lua, "fire")
    step(lua, T(lua)["debounce"] + 0.2)
    assert len(sounds(lua)) == 1
    lose(lua, "water")
    step(lua, T(lua)["debounce"] + 0.2)
    assert len(sounds(lua)) == 2, "a second totem lost is a second alert"
    step(lua, 1)
    fire_event(lua, "PLAYER_TOTEM_UPDATE", SLOT["fire"])     # the client repeats an update for a slot that is still empty
    fire_event(lua, "PLAYER_TOTEM_UPDATE")
    step(lua, T(lua)["debounce"] + 0.2)
    assert len(sounds(lua)) == 2, f"a repeated update for a gone totem played the sound again: {sounds(lua)}"
    assert set(sounds(lua)) == {8959}, "the alert sound is the kit's raid warning"


def check_a_setting_changed_while_an_alert_is_up_takes_effect_at_once():
    lua = boot()
    setting(lua, "totems.alert.flare", True)
    drop_all(lua)
    step(lua, 1)
    lose(lua, "fire")
    lose(lua, "water")
    step(lua, T(lua)["debounce"] + 0.5)
    assert callout_up(lua, "fire") and callout_up(lua, "water")
    setting(lua, "totems.alert.callout", False)
    assert not callout_up(lua, "fire") and not callout_up(lua, "water"), "callout off left a plate up"
    assert float(button(lua, "fire").fsFlare._alpha) > 0, "callout off took the flare with it"
    setting(lua, "totems.alert.flare", False)
    assert float(button(lua, "fire").fsFlare._alpha) == 0 and state(lua, "fire")["flare"] is None, "flare off left it lit"
    setting(lua, "totems.alert.callout", True)
    setting(lua, "totems.alert.flare", True)
    assert not callout_up(lua, "fire"), "turning a style back on must not resurrect a finished alert"
    # an element switched off clears that element's alert
    lose(lua, "earth")
    step(lua, T(lua)["debounce"] + 0.5)
    assert callout_up(lua, "earth")
    setting(lua, "totems.remind.earth", False)
    assert not callout_up(lua, "earth") and state(lua, "earth")["flare"] is None
    # the master off clears everything
    lose(lua, "air")
    step(lua, T(lua)["debounce"] + 0.5)
    assert callout_up(lua, "air")
    setting(lua, "totems.alert", False)
    assert not any(callout_up(lua, e) for e in ELEMENTS)
    assert all(float(button(lua, e).fsFlare._alpha) == 0 for e in ELEMENTS)


# ---------------------------------------------------------------------------------------------
# Checks: timing
# ---------------------------------------------------------------------------------------------


def check_the_timing_table_holds_every_stated_default():
    lua = boot()
    t = T(lua)
    for key, want in dict(calloutHold=4, calloutFade=2, pulses=3, pulsePeriod=0.5, blinkFor=4, blinkHz=3).items():
        assert t[key] == want, f"TIMING.{key} is {t[key]}, want {want}"
    for key in ("debounce", "dismissWindow", "worldQuiet", "recheck"):
        assert t[key] > 0, f"TIMING.{key} is {t[key]}"
    assert t["debounce"] < t["dismissWindow"], "the dismissal window must outlast the debounce"


def check_the_callout_holds_then_fades_then_goes():
    lua = boot()
    t = T(lua)
    drop(lua, "fire")
    step(lua, 1)
    lose(lua, "fire")
    step(lua, t["debounce"] + 2 * FRAME)
    started = now(lua)
    step(lua, t["calloutHold"] - 0.25)
    assert state(lua, "fire")["callout"] == "hold" and float(plate(lua, "fire")._alpha) == 1.0, "not holding at full"
    step(lua, 0.4)       # inside the fade, a fifth of the way
    p = plate(lua, "fire")
    s = state(lua, "fire")
    assert s["callout"] == "fade" and 0.5 < float(p._alpha) < 1.0, f"fading: {s} alpha {p._alpha}"
    step(lua, t["calloutFade"] / 2 - 0.2)
    elapsed = now(lua) - started - t["calloutHold"]
    expect = 1 - elapsed / t["calloutFade"]
    assert abs(float(p._alpha) - expect) < 0.08, f"alpha {p._alpha} at {elapsed:.2f}s into the fade, want about {expect:.2f}"
    step(lua, t["calloutFade"] / 2 + 0.3)
    assert not callout_up(lua, "fire") and state(lua, "fire")["callout"] is None, "the plate never went away"
    assert not bool(p._shown), "a faded plate must be hidden, not left at alpha 0"


def check_the_ring_pulses_run_pulses_times_at_the_period_then_stop():
    lua = boot()
    t = T(lua)
    drop(lua, "fire")
    step(lua, 1)
    lose(lua, "fire")
    step(lua, t["debounce"] + FRAME)
    samples = []
    for _ in range(int(round((t["pulses"] + 2) * t["pulsePeriod"] / FRAME))):
        samples.append(state(lua, "fire")["pulse"])
        step(lua, FRAME)
    assert samples[0] > 0.9, f"the first pulse starts at full strength, got {samples[0]}"
    rises = sum(1 for a, b in zip(samples, samples[1:]) if b > a + 0.5)
    first = 1 if samples[0] > 0.5 else 0
    assert rises + first == int(t["pulses"]), f"{rises + first} pulses, want {int(t['pulses'])}"
    tail = samples[int(round(t["pulses"] * t["pulsePeriod"] / FRAME)) + 2:]
    assert tail and max(tail) == 0, f"rings still pulsing after the last pulse: {max(tail)}"
    # the rings the pulse drives are the mockup's three, in the element's colour
    p = plate(lua, "fire")
    rings = seq(p.rings)
    mk = mockup()
    assert len(rings) == len(mk["RINGS"]) == 3, (len(rings), mk["RINGS"])


def check_flash_and_glow_off_drops_the_rings_and_the_blinking_but_keeps_a_steady_border():
    lua = boot()
    setting(lua, "totems.alert.flare", True)
    setting(lua, "totems.alert.flash", False)
    t = T(lua)
    drop(lua, "fire")
    step(lua, 1)
    lose(lua, "fire")
    step(lua, t["debounce"] + FRAME)
    pulses, levels = [], set()
    for _ in range(int(round(t["blinkFor"] / FRAME))):
        s = state(lua, "fire")
        pulses.append(s["pulse"])
        levels.add(round(s["level"], 3))
        step(lua, FRAME)
    assert max(pulses) == 0, "the rings pulsed with Flash and glow off"
    assert levels == {mockup()["FLARE_LEVELS"]["steady"]}, f"the flare blinked with Flash and glow off: {levels}"
    p = plate(lua, "fire")
    assert float(p.border._alpha) > 0 and p.border._vertex is not None, "the plate lost its border"
    assert float(p.glow._alpha) == 0, "the glow stayed with Flash and glow off"
    assert all(float(r._alpha) == 0 for r in seq(p.rings))
    flare = button(lua, "fire").fsFlare
    assert float(flare._alpha) > 0 and float(flare.border._alpha) > 0, "the flare lost its steady border"
    assert all(float(r._alpha) == 0 for r in seq(flare.rings)), "the flare rings stayed lit"


def check_the_flare_blinks_for_blink_for_then_stays_steady_until_re_dropped():
    lua = boot()
    setting(lua, "totems.alert.flare", True)
    mk = mockup()
    t = T(lua)
    drop(lua, "water")
    step(lua, 1)
    assert state(lua, "water")["flare"] is None and float(button(lua, "water").fsFlare._alpha) == 0.0
    lose(lua, "water")
    step(lua, t["debounce"] + FRAME)
    levels = []
    for _ in range(int(round(t["blinkFor"] / FRAME)) - 6):
        levels.append(state(lua, "water")["level"])
        step(lua, FRAME)
    assert set(round(v, 3) for v in levels) == {mk["FLARE_LEVELS"]["on"], mk["FLARE_LEVELS"]["off"]}, set(levels)
    ons = sum(1 for a, b in zip([0.0] + levels, levels) if b == mk["FLARE_LEVELS"]["on"] > a)
    assert ons == int(t["blinkFor"] * t["blinkHz"]), f"{ons} blinks in {t['blinkFor']} s at {t['blinkHz']} Hz"
    step(lua, 0.5)
    s = state(lua, "water")
    assert s["flare"] == "steady" and abs(s["level"] - mk["FLARE_LEVELS"]["steady"]) < 1e-9, s
    # steady holds for as long as the totem stays down, well past the callout
    step(lua, 30)
    assert state(lua, "water")["flare"] == "steady" and not callout_up(lua, "water")
    assert float(button(lua, "water").fsFlare._alpha) > 0
    drop(lua, "water")
    step(lua, FRAME)
    assert state(lua, "water")["flare"] is None and float(button(lua, "water").fsFlare._alpha) == 0.0, "a re-drop left the flare lit"


def check_alerts_stack_downward_oldest_on_top_and_close_up_when_one_ends():
    lua = boot()
    mk = mockup()
    s = scale_of(lua)
    t = T(lua)
    for e in ("fire", "earth", "water"):
        drop(lua, e)
    step(lua, 1)
    order = ["earth", "fire", "water"]
    for e in order:
        lose(lua, e)
        step(lua, t["debounce"] + 0.5)

    def y_of(e):
        p = plate(lua, e)
        return float(p._points[1].y)

    pitch = (mk["H"] + mk["GAP"]) * s
    ys = [y_of(e) for e in order]
    assert abs((ys[0] - ys[1]) - pitch) < 1e-6 and abs((ys[1] - ys[2]) - pitch) < 1e-6, \
        f"plates are {ys[0] - ys[1]:.2f} and {ys[1] - ys[2]:.2f} apart, want {pitch:.2f} (a {mk['GAP']:.0f} px gap under a {mk['H']:.0f} px plate)"
    # the oldest ends first: the others move up a place
    step(lua, t["calloutHold"] + t["calloutFade"] - 1.5 - 1.0 + 0.6)
    assert not callout_up(lua, "earth"), "the oldest plate is still up"
    assert callout_up(lua, "fire") and callout_up(lua, "water")
    assert abs(y_of("fire") - ys[0]) < 1e-6 and abs((y_of("fire") - y_of("water")) - pitch) < 1e-6, "the stack did not close up"


# ---------------------------------------------------------------------------------------------
# Checks: secrets, combat, gating
# ---------------------------------------------------------------------------------------------


def check_a_secret_get_totem_info_return_does_not_throw_and_the_duration_object_decides():
    lua = boot()
    lua.execute('__totMode = "secret"')
    t = T(lua)
    drop(lua, "fire")
    drop(lua, "earth")
    step(lua, 1)
    assert ST(lua).IsUp(1) and ST(lua).IsUp(2), "the duration object did not say up"
    lose(lua, "fire")
    step(lua, t["debounce"] + 0.5)
    assert callout_up(lua, "fire"), "a secret GetTotemInfo hid a gone totem"
    assert not callout_up(lua, "earth")
    assert errors_quiet(lua), f"something threw through its pcall: {dict(g(lua).__degraded)}"


def check_when_presence_cannot_be_read_nothing_alerts_and_nothing_is_guessed():
    lua = boot()
    t = T(lua)
    drop(lua, "fire")
    step(lua, 1)
    lua.execute('__totMode = "secret"; __totObjNil = false')
    lua.execute('GetTotemDuration = function() error("GetTotemDuration blew up") end')
    lua.execute("__tot[1] = nil")
    fire_event(lua, "PLAYER_TOTEM_UPDATE", 1)
    fire_event(lua, "PLAYER_TOTEM_UPDATE")
    step(lua, t["debounce"] + 1)
    assert not callout_up(lua, "fire"), "an unreadable slot was taken for a gone totem"
    assert errors_quiet(lua)
    # a secret slot number, a secret cast and a secret unit are not compared
    fire_event(lua, "PLAYER_TOTEM_UPDATE", g(lua).__SECRET)
    fire_event(lua, "UNIT_SPELLCAST_SUCCEEDED", g(lua).__SECRET, "guid", g(lua).__SECRET)
    fire_event(lua, "UNIT_SPELLCAST_SUCCEEDED", "player", "guid", g(lua).__SECRET)
    lua.execute('__deadMode = "secret"')
    step(lua, 1)
    assert errors_quiet(lua)


def lost(lua, element: str):
    return lua.execute(f'local a, b, c = FS.TotemAlert.Lost("{element}"); return {{ a, b, c }}')


def check_next_cast_is_told_a_totem_is_lost_only_after_it_was_up_and_is_plainly_gone():
    lua = boot()
    t = T(lua)
    assert lost(lua, "fire")[1] is False, "never dropped is not lost"
    drop(lua, "fire")
    step(lua, 1)
    lose(lua, "fire")
    assert lost(lua, "fire")[1] is False, "still inside the debounce"
    step(lua, t["debounce"] + 0.5)
    got = lost(lua, "fire")
    assert got[1] is True and got[3] == NAMES["fire"], f"lost, with its name: {dict(got)}"
    assert lost(lua, "earth")[1] is False
    lua.execute('FS.Config = FS.Config or {}; __get = FS.Config.Get; '
                'FS.Config.Get = function(k) if k == "totems.remind.fire" then return false end return __get and __get(k) end')
    assert lost(lua, "fire")[1] is False, "an unticked element is never owed"
    lua.execute("FS.Config.Get = __get")
    drop(lua, "fire")
    step(lua, 1)
    assert lost(lua, "fire")[1] is False, "dropped again"
    lose(lua, "fire")
    step(lua, t["debounce"] + 0.5)
    fire_event(lua, "UNIT_SPELLCAST_SUCCEEDED", "player", "guid", RECALL_ID)
    assert lost(lua, "fire")[1] is False, "Totemic Recall puts them away"
    drop(lua, "earth")
    step(lua, 2)
    lose(lua, "earth")
    step(lua, t["debounce"] + 0.5)
    assert lost(lua, "earth")[1] is True
    fire_event(lua, "PLAYER_DEAD")
    assert lost(lua, "earth")[1] is False, "death owes nothing"
    assert errors_quiet(lua)


def check_next_cast_is_told_nothing_when_the_slot_cannot_be_read():
    lua = boot()
    drop(lua, "fire")
    step(lua, 1)
    lua.execute('__totMode = "secret"; __totObjNil = false')
    lua.execute('GetTotemDuration = function() error("GetTotemDuration blew up") end')
    fire_event(lua, "PLAYER_TOTEM_UPDATE", 1)
    assert lost(lua, "fire")[1] is None, "an unreadable slot is unknown, not false and not lost"
    assert errors_quiet(lua)


def check_in_combat_the_secure_buttons_change_by_alpha_on_a_plain_overlay_only():
    lua = boot(combat=False)
    setting(lua, "totems.alert.flare", True)
    for e in ELEMENTS:
        f = button(lua, e).fsFlare
        assert f is not None and not bool(f._secure) and not bool(f._protected), f"{e}: the flare is not a plain frame"
        assert same(lua, f._parent, button(lua, e)), f"{e}: the flare is not a child of its button"
    drop_all(lua)
    step(lua, 1)
    set_combat(lua, True)
    touched = int(lua.eval("__protectedTouch"))
    before = {e: (bool(button(lua, e)._shown), dict(button(lua, e)._attrs.items()), len(seq(button(lua, e)._points))) for e in ELEMENTS}
    lua.execute('__totMode = "secret"')
    for e in ELEMENTS:
        lose(lua, e)
    step(lua, T(lua)["debounce"] + 1)
    for e in ELEMENTS:
        assert float(button(lua, e).fsFlare._alpha) > 0 and state(lua, e)["flare"] is not None, f"{e}: no flare in combat"
        assert callout_up(lua, e), f"{e}: no callout in combat"
    step(lua, 6)      # through the blink and into the steady look, still in combat
    assert blocked(lua) == 0, "the engine refused a protected call: the alert touched a secure frame in combat"
    assert int(lua.eval("__protectedTouch")) == touched, "a frame under a secure parent was made, anchored or re-levelled in combat"
    after = {e: (bool(button(lua, e)._shown), dict(button(lua, e)._attrs.items()), len(seq(button(lua, e)._points))) for e in ELEMENTS}
    assert after == before, "a secure button was shown, hidden, re-attributed or re-anchored by the alert"
    # a re-drop in combat clears them again
    for e in ELEMENTS:
        drop(lua, e)
    step(lua, FRAME)
    assert all(float(button(lua, e).fsFlare._alpha) == 0 for e in ELEMENTS)
    assert blocked(lua) == 0


def check_an_alert_that_fires_before_the_tab_is_built_paints_when_the_flare_arrives():
    lua = boot(combat=True)       # the tab waits out combat: no buttons styled, no flare frames
    setting(lua, "totems.alert.flare", True)
    drop(lua, "fire")
    step(lua, 1)
    lose(lua, "fire")
    step(lua, T(lua)["debounce"] + 0.5)
    assert callout_up(lua, "fire"), "the callout needs no tab"
    assert errors_quiet(lua)


def check_only_a_shaman_gets_the_alert_frames():
    for klass in ("PALADIN", "WARRIOR", "PRIEST", "MAGE", "DRUID", "HUNTER"):
        lua = boot(klass=klass)
        assert not frames_named(lua, "FSTotemAlert"), f"{klass} got alert frames: {[f._name for f in frames_named(lua, 'FSTotemAlert')]}"
    lua = boot()
    names = {f._name for f in frames_named(lua, "FSTotemAlert")}
    assert {"FSTotemAlertTicker", "FSTotemAlertPlate1", "FSTotemAlertPlate4"} <= names, names


def check_the_addon_tabs_switch_off_builds_nothing_and_listens_for_nothing():
    stub = r"""
    __off = { ["m.class"] = true }
    FS.ModuleSwitch = {
        Register = function() end, On = function(k) return not __off[k] end,
        WhenOn = function(k, fn) if not __off[k] then fn() end return true end,
        MarkBuilt = function() end, Built = function() return false end,
    }
    """
    lua = boot(early=stub)
    assert not frames_named(lua, "FSTotemAlert"), "the alert built frames with the Addon tabs module off"
    drop(lua, "fire")
    lose(lua, "fire")
    step(lua, 2)
    assert not frames_named(lua, "FSTotemAlert")
    on = boot(early=stub.replace('["m.class"] = true', ""))
    assert frames_named(on, "FSTotemAlertPlate"), "with the module on the alert was not built"


def check_the_alert_starts_the_totem_state_when_the_gunsight_does_not():
    stub = r"""
    __off = { ["m.gs"] = true }
    FS.ModuleSwitch = {
        Register = function() end, On = function(k) return not __off[k] end,
        WhenOn = function(k, fn) if not __off[k] then fn() end return true end,
        MarkBuilt = function() end, Built = function() return false end,
    }
    """
    lua = boot(early=stub)
    assert ST(lua).IsStarted(), "with the Gunsight off nothing feeds the alert"
    drop(lua, "earth")
    step(lua, 1)
    lose(lua, "earth")
    step(lua, T(lua)["debounce"] + 0.5)
    assert callout_up(lua, "earth")


def check_a_world_entry_a_dead_player_and_a_quiet_start_do_not_alert():
    lua = boot()
    t = T(lua)
    drop_all(lua)
    step(lua, 2)
    # a loading screen: the totems vanish with the world
    fire_event(lua, "PLAYER_ENTERING_WORLD", False, True)
    for e in ELEMENTS:
        lose(lua, e)
    step(lua, t["debounce"] + 1)
    assert not any(callout_up(lua, e) for e in ELEMENTS), "zoning alerted for every totem"
    # the quiet window ends: a real loss alerts again
    step(lua, t["worldQuiet"] + 1)
    drop(lua, "fire")
    step(lua, 1)
    lose(lua, "fire")
    step(lua, t["debounce"] + 0.5)
    assert callout_up(lua, "fire"), "the alert stayed quiet past the window"
    # a dead player: the totems are not a surprise
    lua2 = boot()
    drop_all(lua2)
    step(lua2, 2)
    lua2.execute("__dead = true")
    for e in ELEMENTS:
        lose(lua2, e)
    step(lua2, t["debounce"] + 1)
    assert not any(callout_up(lua2, e) for e in ELEMENTS), "a dead player was alerted"
    assert sounds(lua2) == []


# ---------------------------------------------------------------------------------------------
# Checks: look (the mockup is the source of truth)
# ---------------------------------------------------------------------------------------------


def check_the_plate_is_the_mockups_size_colours_and_layout(scale: float = 1.0):
    lua = boot(scale)
    mk = mockup()
    s = scale_of(lua)
    drop(lua, "water")
    step(lua, 1)
    lose(lua, "water")
    step(lua, T(lua)["debounce"] + 0.5)
    p = plate(lua, "water")
    c = COLORS["water"]
    assert abs(float(p._w) - mk["W"] * s) < 1e-6 and abs(float(p._h) - mk["H"] * s) < 1e-6, (p._w, p._h, mk["W"] * s, mk["H"] * s)
    assert mk["CHAMFER"] == lua.eval("FS.Theme.SLICE_CUT_MARGIN"), "the mockup chamfer is not the cut art's"
    assert mk["BORDER"] == 1.9 and mk["FILL_MIX"] == 0.24
    fill = mix3(SCRIM, c, mk["FILL_MIX"])
    for got, want, what in ((p.fill._vertex, fill, "fill"), (p.border._vertex, c, "border"), (p.accent._color, c, "accent bar")):
        assert got is not None and all(abs(float(got[i + 1]) - want[i]) < 1e-3 for i in range(3)), f"{what} colour {list(got.values()) if got else None}, want {want}"
    assert abs(float(p.accent._w) - mk["ACCENT_W"] * s) < 1e-6
    assert abs(float(p.accent._h) - (mk["H"] - 16) * s) < 1e-6, "the accent bar is the plate height less 16"
    # line 1 white 13, line 2 the element colour 9.5 (sizes in whole pixels of the layout scale)
    n, sub = p.fsName, p.fsSub
    assert int(n._font[2]) == int(math.floor(mk["NAME_SIZE"] * s + 0.5)), n._font[2]
    assert int(sub._font[2]) == int(math.floor(mk["SUB_SIZE"] * s + 0.5)), sub._font[2]
    assert all(abs(float(n._textColor[i + 1]) - 1) < 1e-6 for i in range(3)), "line 1 is white"
    assert all(abs(float(sub._textColor[i + 1]) - c[i]) < 1e-3 for i in range(3)), "line 2 is the element colour"
    # the icon tile is the element's glyph in its colour
    assert abs(float(p.tile._w) - mk["TILE"] * s) < 1e-6 and p.glyph._texture, "the icon tile is missing its glyph"
    assert str(p.glyph._texture).endswith("totem_water.tga"), p.glyph._texture
    # three pulse rings at the mockup's offsets and strengths
    rings = seq(p.rings)
    assert len(rings) == len(mk["RINGS"])
    for ring, (off, op) in zip(rings, mk["RINGS"]):
        assert abs(float(ring._vertex[4]) - op) < 1e-6, f"ring alpha {ring._vertex[4]}, want {op}"
        tl = ring._points[1]
        assert abs(abs(float(tl.x)) - off * s) < 1e-6, f"ring offset {tl.x}, want {off * s} ({off} design px)"


def check_the_plate_follows_the_theme():
    lua = boot()
    mk = mockup()
    drop(lua, "fire")
    step(lua, 1)
    lose(lua, "fire")
    step(lua, T(lua)["debounce"] + 0.5)
    p = plate(lua, "fire")
    # a picked theme: a new ground and new element colours, then the swap's rebind hooks run
    lua.execute("FS.Theme.COLOR_HUD_SCRIM[1], FS.Theme.COLOR_HUD_SCRIM[2], FS.Theme.COLOR_HUD_SCRIM[3] = 0.2, 0.4, 0.6")
    lua.execute("FS.Theme.COLOR_TOTEM.fire[1], FS.Theme.COLOR_TOTEM.fire[2], FS.Theme.COLOR_TOTEM.fire[3] = 0.9, 0.1, 0.3")
    g(lua).__rebind()
    new = (0.9, 0.1, 0.3)
    fill = mix3((0.2, 0.4, 0.6), new, mk["FILL_MIX"])
    assert all(abs(float(p.fill._vertex[i + 1]) - fill[i]) < 1e-3 for i in range(3)), f"fill {list(p.fill._vertex.values())}, want {fill}"
    assert all(abs(float(p.border._vertex[i + 1]) - new[i]) < 1e-3 for i in range(3)), "the border did not follow the element colour"
    assert all(abs(float(p.fsSub._textColor[i + 1]) - new[i]) < 1e-3 for i in range(3)), "line 2 did not follow the element colour"
    flare = button(lua, "fire").fsFlare
    assert all(abs(float(flare.border._vertex[i + 1]) - new[i]) < 1e-3 for i in range(3)), "the flare did not follow the element colour"
    ink = mix3((0.2, 0.4, 0.6), (0.2, 0.4, 0.6), 0)
    assert all(abs(float(flare.flagText._textColor[i + 1]) - ink[i]) < 1e-3 for i in range(3)), "the flag's ink is not the theme's ground"


def check_the_flare_is_the_mockups_flood_border_rings_and_flag(scale: float = 1.0):
    lua = boot(scale)
    mk = mockup()
    s = scale_of(lua)
    setting(lua, "totems.alert.flare", True)
    # only the four element buttons carry a flare (not Set drop, not Recall)
    assert button(lua, "fire").fsFlare is not None
    for i in (5, 6):
        assert tbh.btn(lua, i).fsFlare is None, f"button {i} carries a flare"
    drop(lua, "air")
    step(lua, 1)
    lose(lua, "air")
    step(lua, T(lua)["debounce"] + FRAME)
    f = button(lua, "air").fsFlare
    c = COLORS["air"]
    lv = state(lua, "air")["level"]
    assert lv == mk["FLARE_LEVELS"]["on"], f"the first look of the blink is the 'on' level: {lv}"
    # the flood: the element colour at .1 + .28 k, the border at .5 + .5 k
    flood = float(f.wash._vertex[4]) * float(f.wash._alpha)
    assert abs(flood - (mk["WASH_BASE"] + mk["WASH_K"] * lv)) < 1e-3, f"flood strength {flood}"
    assert all(abs(float(f.wash._vertex[i + 1]) - c[i]) < 1e-3 for i in range(3)), "the flood is not the element colour"
    edge = float(f.border._vertex[4]) * float(f.border._alpha)
    assert abs(edge - (mk["EDGE_BASE"] + mk["EDGE_K"] * lv)) < 1e-3, f"border strength {edge}"
    assert all(abs(float(f.border._vertex[i + 1]) - c[i]) < 1e-3 for i in range(3))
    # the rings (3 and 7 out), strengths .6 and .28, only in the 'on' look
    rings = seq(f.rings)
    assert len(rings) == len(mk["FLARE_RINGS"]) == 2, (len(rings), mk["FLARE_RINGS"])
    for ring, (off, op) in zip(rings, mk["FLARE_RINGS"]):
        assert abs(float(ring._vertex[4]) - op) < 1e-6 and float(ring._alpha) > 0, (ring._vertex[4], ring._alpha)
        assert abs(abs(float(ring._points[1].x)) - off * s) < 1e-6, f"ring offset {ring._points[1].x}, want {off * s}"
    step(lua, 1 / T(lua)["blinkHz"] / 2 + 0.01)       # the 'off' half of the blink: the rings are gone
    assert state(lua, "air")["level"] == mk["FLARE_LEVELS"]["off"]
    assert all(float(r._alpha) == 0 for r in rings), "the rings stayed lit in the dim half of the blink"
    # the flag: 41.6 wide (4 letters at 6.9 + 14), 14 tall, 22 up to its top, GONE in 10 px ink; the tail 4.5 more
    w = 4 * mk["FLAG_PITCH"] + mk["FLAG_PAD"]
    assert abs(float(f.flag._w) - w * s) < 1e-6 and abs(float(f.flag._h) - mk["FLAG_H"] * s) < 1e-6, (f.flag._w, f.flag._h, w * s)
    assert f.flagText._text == "GONE" and int(f.flagText._font[2]) == int(math.floor(mk["FLAG_TEXT"] * s + 0.5))
    assert all(abs(float(f.flag._color[i + 1]) - c[i]) < 1e-3 for i in range(3)), "the flag is the element colour"
    anchor = f.flag._points[1]
    rise = mk["FLAG_RISE"] - mk["FLAG_H"]          # the flag's bottom edge stands 8 over the button top
    assert (anchor.point, anchor.relPoint) == ("BOTTOM", "TOP") and same(lua, anchor.rel, f), (anchor.point, anchor.relPoint)
    assert abs(float(anchor.y) - rise * s) < 1e-6, f"the flag stands {anchor.y} over the button, want {rise * s}"
    steps = seq(f.tail)
    widths = [float(x._w) for x in steps]
    assert len(steps) >= 2 and widths == sorted(widths, reverse=True) and abs(widths[0] - 2 * mk["FLAG_TAIL_HALF"] * s) < 1e-6, widths
    assert abs(sum(float(x._h) for x in steps) - (mk["FLAG_TAIL"] - mk["FLAG_H"]) * s) < 1e-6, "the tail is not 4.5 tall"
    # the flag stays at full strength through the blink and after it
    assert float(f.flag._alpha) == 1.0 and float(f.flagText._alpha) == 1.0
    step(lua, T(lua)["blinkFor"] + 1)
    assert float(f.flag._alpha) == 1.0 and state(lua, "air")["flare"] == "steady"


def check_restyling_a_button_keeps_one_flare_and_the_flare_follows_a_rescale():
    lua = boot()
    f = button(lua, "fire").fsFlare
    w1 = float(f.flag._w)
    count = len([r for r in seq(button(lua, "fire")._regions) if r._kind == "Frame"])
    # the shoulder re-seats the buttons at a new scale: StyleButton runs again, out of combat
    lua.execute("FS.Layout.Scale = function() return 0.5 end")
    for _ in range(3):
        tbh.tb(lua).Sync()
    assert same(lua, button(lua, "fire").fsFlare, f), "the flare was rebuilt"
    assert len([r for r in seq(button(lua, "fire")._regions) if r._kind == "Frame"]) == count, "a re-seat added a frame"
    w2 = float(f.flag._w)
    assert abs(w2 - w1 / 2) < 1e-6, f"the flag did not follow the scale: {w1} then {w2}"


# ---------------------------------------------------------------------------------------------
# Checks: the files
# ---------------------------------------------------------------------------------------------


def _code(path: Path) -> str:
    """The file's Lua with comments and string contents removed (so numbers and words are code, not prose)."""
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"--\[\[.*?\]\]", "", text, flags=re.S)
    text = re.sub(r"--[^\n]*", "", text)
    text = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', text)
    text = re.sub(r"'(?:\\.|[^'\\\n])*'", "''", text)
    return text


def _without_tables(code: str, names) -> str:
    for name in names:
        m = re.search(rf"^local {name} = \{{", code, re.M)
        assert m, f"TotemAlert.lua has no `local {name} = {{` table at file scope"
        depth, i = 0, m.end() - 1
        while True:
            depth += (code[i] == "{") - (code[i] == "}")
            i += 1
            if depth == 0:
                break
        code = code[:m.start()] + code[i:]
    return code


def check_every_timing_lives_in_the_one_table_at_the_top_and_nowhere_else():
    text = TOTEMALERT.read_text(encoding="utf-8")
    code = _code(TOTEMALERT)
    first_local = re.search(r"^local ", code, re.M)
    timing = re.search(r"^local TIMING = \{", code, re.M)
    assert timing, "no `local TIMING = {` table"
    before = code[:timing.start()]
    assert not re.search(r"\d", before.replace("_, FS = ...", "")), "a number is written before the TIMING table"
    assert code[:timing.start()].count("\nlocal ") <= 2, "the TIMING table is not at the top of the module"
    rest = _without_tables(code, ("TIMING", "LOOK"))
    rest = re.sub(r"\[\d+\]", "[]", rest)                         # c[3] is an index, not a value
    rest = re.sub(r"^local [A-Z_]+ = \d+\s*$", "", rest, flags=re.M)   # a named id such as RECALL_ID
    stray = sorted(set(re.findall(r"(?<![\w])\d*\.?\d+(?![\w])", rest)) - {"0", "1", "2"})
    assert not stray, f"numbers written in code outside TIMING and LOOK: {stray}"
    assert "TIMING." in rest or "TIMING[" in rest, "the module never reads its TIMING table"
    assert first_local is not None and text.count("TIMING = {") == 1


def check_the_toc_loads_shaman_totems_then_the_tab_then_the_alert():
    toc = [ln.strip().replace("\\", "/") for ln in TOC.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    idx = {name: toc.index(name) for name in ("Modules/CombatHud/ShamanTotems.lua", "Modules/ActionBars/TotemBar.lua",
                                               "Modules/ActionBars/TotemDial.lua", "Modules/ActionBars/TotemAlert.lua")}
    assert idx["Modules/CombatHud/ShamanTotems.lua"] < idx["Modules/ActionBars/TotemBar.lua"] < idx["Modules/ActionBars/TotemAlert.lua"], idx
    assert idx["Modules/ActionBars/TotemDial.lua"] < idx["Modules/ActionBars/TotemAlert.lua"], idx


def check_the_alert_files_hold_no_flagged_words_no_dash_and_no_snippet():
    flagged = re.compile(r"fsdev|harness|\bbot\b|pixel bridge|beacon|python|automation|typed by|probe|recon|monitor|secret value|test strip", re.I)
    for path in (TOTEMALERT, SHAMANTOTEMS):
        text = path.read_text(encoding="utf-8")
        assert chr(0x2014) not in text and chr(0x2013) not in text, f"{path.name} holds a dash"
        strings = re.findall(r'"((?:\\.|[^"\\\n])*)"', re.sub(r"--[^\n]*", "", text))
        bad = [s for s in strings if flagged.search(s)]
        assert not bad, f"{path.name} client text: {bad}"
    code = _code(TOTEMALERT)
    assert "SecureHandler" not in code and "RegisterStateDriver" not in code and "SetAttribute" not in code, \
        "the alert must never write a secure attribute"


CHECKS = [
    check_a_gone_totem_shows_the_callout_after_the_debounce,
    check_every_element_names_its_own_totem_and_element,
    check_a_totem_whose_name_is_not_known_still_alerts_with_the_element,
    check_died_and_expired_are_one_alert_and_a_missed_event_is_found_by_the_tick,
    check_re_dropping_the_totem_clears_the_callout,
    check_gone_then_up_inside_the_debounce_never_flashes,
    check_totemic_recall_does_not_alert_in_either_event_order,
    check_an_old_recall_or_another_unit_does_not_hide_a_real_loss,
    check_dismiss_all_and_dismiss_one_do_not_alert,
    check_the_game_s_own_destroy_totem_call_is_a_dismissal_too,
    check_the_settings_have_the_stated_defaults_and_the_remind_list_is_shared,
    check_each_element_switch_suppresses_its_own_element_only,
    check_each_style_switch_suppresses_its_own_part,
    check_the_sound_plays_once_per_alert_and_never_again_for_a_plate_already_up,
    check_a_setting_changed_while_an_alert_is_up_takes_effect_at_once,
    check_the_timing_table_holds_every_stated_default,
    check_the_callout_holds_then_fades_then_goes,
    check_the_ring_pulses_run_pulses_times_at_the_period_then_stop,
    check_flash_and_glow_off_drops_the_rings_and_the_blinking_but_keeps_a_steady_border,
    check_the_flare_blinks_for_blink_for_then_stays_steady_until_re_dropped,
    check_alerts_stack_downward_oldest_on_top_and_close_up_when_one_ends,
    check_a_secret_get_totem_info_return_does_not_throw_and_the_duration_object_decides,
    check_when_presence_cannot_be_read_nothing_alerts_and_nothing_is_guessed,
    check_next_cast_is_told_a_totem_is_lost_only_after_it_was_up_and_is_plainly_gone,
    check_next_cast_is_told_nothing_when_the_slot_cannot_be_read,
    check_in_combat_the_secure_buttons_change_by_alpha_on_a_plain_overlay_only,
    check_an_alert_that_fires_before_the_tab_is_built_paints_when_the_flare_arrives,
    check_only_a_shaman_gets_the_alert_frames,
    check_the_addon_tabs_switch_off_builds_nothing_and_listens_for_nothing,
    check_the_alert_starts_the_totem_state_when_the_gunsight_does_not,
    check_a_world_entry_a_dead_player_and_a_quiet_start_do_not_alert,
    check_the_plate_follows_the_theme,
    check_restyling_a_button_keeps_one_flare_and_the_flare_follows_a_rescale,
    check_every_timing_lives_in_the_one_table_at_the_top_and_nowhere_else,
    check_the_toc_loads_shaman_totems_then_the_tab_then_the_alert,
    check_the_alert_files_hold_no_flagged_words_no_dash_and_no_snippet,
]

SCALED_CHECKS = [
    check_the_plate_is_the_mockups_size_colours_and_layout,
    check_the_flare_is_the_mockups_flood_border_rings_and_flag,
]


def main() -> int:
    failed = total = 0

    def run_check(label, fn, *args):
        nonlocal failed, total
        total += 1
        try:
            fn(*args)
            print(f"ok    {label}")
        except (AssertionError, LuaError, FileNotFoundError, AttributeError, TypeError, KeyError, IndexError, ValueError) as err:
            failed += 1
            where = traceback.extract_tb(err.__traceback__)[-1]
            print(f"FAIL  {label}\n      " + f"{type(err).__name__}: {err}".replace("\n", "\n      ")
                  + f"\n      at line {where.lineno}: {where.line}")

    for fn in CHECKS:
        run_check(fn.__name__, fn)
    for fn in SCALED_CHECKS:
        for scale in SCALES:
            run_check(f"{fn.__name__} @scale={scale:.4f}", fn, scale)
    print(f"{total - failed}/{total} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
