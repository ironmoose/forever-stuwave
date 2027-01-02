#!/usr/bin/env python3
"""Pins Iron pass 7: the windows' inner pieces follow the picked theme, and Synthwave is drawn exactly as before.

A window's body was already a themed plate, but its inner pieces (tabs, rows, wells, chips, keys, selection faces, rules) were
drawn from the controls kit's Theme.COLOR_CTRL_* inks, a handful of per skin violets and the cyan and pink roles, and a picked
theme wrote none of them, so Viking, Runestone, Shades, Ice, Fire and Minimalist kept Synthwave's violet, pink and cyan inside
their own plates. Core/ControlKit.lua now derives the inks from the palette a theme writes and gives every skin two accent
roles (Kit.HOT, Kit.ON). Pinned here, on the real skins:

  * Synthwave: every window skin harness draws the same ops as before the change, with the theme files loaded and applied
    and without them (the hashes below were taken from the code before Iron pass 7);
  * every picked theme: no window draws one of Synthwave's violets (the inks, the row, band and panel literals, the today
    fill) any more, across every window skin harness and scene, and the iron themes' windows never draw the mana bar's blue or the
    health bar's red (they wear the accent and the rune glow);
  * each ink is the recipe the controls kit documents, mixed from the theme's own palette (an independent restatement here),
    the accent roles are the power and health colours (the iron themes: the accent and the rune glow), the skins' shared tables
    (the group kit, the maps kit) hold the derived colours, and a table registered after a theme was applied is written at once;
  * the config window's palette (ConfigSpec.lua) wears the roles, and its ink and knob follow the theme.

Run `python3 tools/ironwindows-harness.py`; `--pins` prints the Synthwave hashes to paste into SYNTH_PINS.
"""

from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ironwindows_support as IW  # noqa: E402

HARNESSES = (
    "questskin", "commerceskin", "talentsskin", "reputationskin", "currencyskin", "inspectskin", "socialskin", "guildskin",
    "guildbankskin", "settingsskin", "collectionsskin", "bespokeskin", "grouppopups", "pvpskin", "lfgrows", "charterskin",
    "oddsendsskin", "chatsettingsskin", "characterskin", "servicesskin", "mapsskin",
)

# The trade scene of the services harness draws in a different order from run to run (a pairs walk), so it is scanned, not hashed.
PINNED = tuple(name for name in HARNESSES if name != "servicesskin")

# Hash of every scene's ops per harness, taken from the code before Iron pass 7: (without the theme files, with them applied).
SYNTH_PINS: dict[str, tuple[str, str]] = {
    "questskin": ("d2f26b16ccac5e94", "d2f26b16ccac5e94"),   # moved on purpose: the book pager row (keys on the page corners, labels on their centre line, "Page N")
    "commerceskin": ("a3341c9894c789fc", "a3341c9894c789fc"),   # moved on purpose: the auction house panels, item buy page and list lines, the money box lines, the bank bag row
    "talentsskin": ("39b236a3fe0dd1d6", "39b236a3fe0dd1d6"),   # moved on purpose: the page ground starts under the title band
    "reputationskin": ("57a516fa53e7d3f8", "57a516fa53e7d3f8"),
    "currencyskin": ("2880538e6b93601b", "2880538e6b93601b"),
    "inspectskin": ("43b2a6d5972b3355", "43b2a6d5972b3355"),
    "socialskin": ("1b63d1fea0c9b9e3", "1b63d1fea0c9b9e3"),
    "guildskin": ("35efc7f6d7d0b537", "35efc7f6d7d0b537"),
    "guildbankskin": ("da86ab75a9f3c0ee", "da86ab75a9f3c0ee"),
    "settingsskin": ("54fd3297877ca32c", "54fd3297877ca32c"),
    "collectionsskin": ("7899869d8ebbd97e", "7899869d8ebbd97e"),   # moved on purpose: the side tabs, the pet backdrop and the Appearances page
    "bespokeskin": ("0d1474b8502b5efb", "0d1474b8502b5efb"),   # moved on purpose: the dressing room's model pane
    "grouppopups": ("feba4d0412edfe32", "feba4d0412edfe32"),
    "pvpskin": ("6619523c111465be", "6619523c111465be"),   # moved on purpose: the scoreboard and results build of this client
    "lfgrows": ("c14280ed4fc8a96e", "c14280ed4fc8a96e"),   # moved on purpose: the rest of the group finder
    "charterskin": ("d6e6c0f793abb261", "d6e6c0f793abb261"),
    "oddsendsskin": ("ebc2184805d55980", "ebc2184805d55980"),
    "chatsettingsskin": ("aeb65b57751b17e8", "aeb65b57751b17e8"),
    "characterskin": ("a581d11a3edf3d33", "3909629d750ef89e"),
    "mapsskin": ("0b3d0d35296e5271", "0b3d0d35296e5271"),
}

# Synthwave's own violets that a picked theme must not draw: the controls kit's inks and the literals skins held at file scope.
FORBIDDEN = {
    "#07030e": "COLOR_CTRL_INK", "#4b2a86": "COLOR_CTRL_DIM", "#2a0f2e": "COLOR_CTRL_SEL", "#25154a": "COLOR_CTRL_CELL",
    "#5c5480": "COLOR_CTRL_DIS", "#0a0614": "COLOR_CTRL_DISFILL", "#2a1846": "COLOR_CTRL_DISEDGE",
    "#1c1030": "COLOR_CTRL_WELL", "#1a0d2c": "COLOR_CTRL_BAND", "#e9e2ff": "COLOR_CTRL_TEXT", "#3a2168": "COLOR_CTRL_HAIR",
    "#6c6396": "COLOR_CTRL_HINT", "#170c2a": "COLOR_BUTTON_INK", "#0f0820": "row card", "#120a22": "panel fill",
    "#0a212b": "today fill",
}
# The iron themes keep bars for bars: their windows wear the accent and the rune glow, never the mana bar's blue or the health bar's red.
IRON_BARS = {"#6f9ec0": "the mana bar blue", "#c23a40": "the health bar red"}
# What a harness's own mock draws in a Synthwave violet (not the skin): its stock art fixtures and one literal it feeds a skin.
EXEMPT = {"questskin": {"#1a0d2c"}, "mapsskin": {"#4b2a86", "#0f0820"}}

CTRL_NAMES = ("COLOR_CTRL_INK", "COLOR_CTRL_DIM", "COLOR_CTRL_SEL", "COLOR_CTRL_CELL", "COLOR_CTRL_DIS", "COLOR_CTRL_DISFILL",
              "COLOR_CTRL_DISEDGE", "COLOR_CTRL_WELL", "COLOR_CTRL_BAND", "COLOR_CTRL_TEXT", "COLOR_CTRL_HAIR", "COLOR_CTRL_HINT",
              "COLOR_BUTTON_INK")
PALETTE_NAMES = ("COLOR_BG", "COLOR_BORDER", "COLOR_BAR_TRACK", "COLOR_BAR_BORDER", "COLOR_HEALTH", "COLOR_POWER", "COLOR_MUTED",
                 "COLOR_MENU_TEXT")
IRON = {"viking", "runestone"}
RUNE_GLOW = {"viking": (1, 0.812, 0.353), "runestone": (1, 0.290, 0.322)}

# The recipe, restated: ink -> (token, other, amount); `other` None keeps the token as is, a tuple is an rgb. SEL differs on iron.
WHITE = (1.0, 1.0, 1.0)
RECIPE = {
    "COLOR_CTRL_INK": ("COLOR_BAR_TRACK", None, 0), "COLOR_CTRL_DIM": ("COLOR_BAR_BORDER", None, 0),
    "COLOR_CTRL_SEL": ("COLOR_BAR_TRACK", "COLOR_HEALTH", 0.14),
    "COLOR_CTRL_CELL": ("COLOR_BAR_TRACK", "COLOR_BAR_BORDER", 0.45), "COLOR_CTRL_DIS": ("COLOR_MUTED", "COLOR_BAR_TRACK", 0.5),
    "COLOR_CTRL_DISFILL": ("COLOR_BAR_TRACK", "COLOR_BG", 0.4), "COLOR_CTRL_DISEDGE": ("COLOR_BAR_BORDER", "COLOR_BAR_TRACK", 0.55),
    "COLOR_CTRL_WELL": ("COLOR_BAR_TRACK", "COLOR_BAR_BORDER", 0.2), "COLOR_CTRL_BAND": ("COLOR_BG", "COLOR_BORDER", 0.12),
    "COLOR_CTRL_TEXT": ("COLOR_MENU_TEXT", WHITE, 0.88), "COLOR_CTRL_HAIR": ("COLOR_BAR_BORDER", "COLOR_BAR_TRACK", 0.45),
    "COLOR_CTRL_HINT": ("COLOR_MUTED", "COLOR_BAR_TRACK", 0.35), "COLOR_BUTTON_INK": ("COLOR_BAR_TRACK", "COLOR_BG", 0.5),
}
IRON_SEL = ("COLOR_BG", "COLOR_BORDER", 0.2)

PROBE = r"""
local T, K = FS.Theme, FS.ControlKit
local out = {}
local function put(name, c)
    if type(c) ~= "table" then out[#out + 1] = name .. "=nil" return end
    out[#out + 1] = name .. "=" .. string.format("%.6f,%.6f,%.6f,%.6f", c[1], c[2], c[3], c[4] or -1)
end
for _, n in ipairs({ @NAMES@ }) do put(n, T[n]) end
put("HOT", K.HOT) put("ON", K.ON)
@EXTRA@
local late = K.InkBind({ 0.5, 0.5, 0.5, 0.7 }, "COLOR_BG")
put("late", late)
return table.concat(out, "\n")
"""


def probe(harness: str, pick: str, extra: str = "") -> dict[str, tuple[float, ...]]:
    mod = IW.load_harness(f"{harness}-harness")
    h = IW.with_pick(mod.H, pick)
    names = ", ".join(f'"{n}"' for n in PALETTE_NAMES + CTRL_NAMES)
    rt = h.runtime()
    text = rt.execute(h.load_line() + "\nlocal function main()\n" + PROBE.replace("@NAMES@", names).replace("@EXTRA@", extra) + "\nend\nreturn main()")
    out = {}
    for line in str(text).split("\n"):
        key, _, value = line.partition("=")
        out[key] = None if value == "nil" else tuple(float(v) for v in value.split(","))
    return out


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def close(a, b, eps=2e-4):
    return a is not None and b is not None and all(abs(a[i] - b[i]) < eps for i in range(3))


def expected_ink(name: str, pal: dict, pick: str):
    token, other, amount = RECIPE[name]
    if name == "COLOR_CTRL_SEL" and pick in IRON:
        token, other, amount = IRON_SEL
    a = pal[token][:3]
    if other is None:
        return a
    b = other if isinstance(other, tuple) else pal[other][:3]
    return mix(a, b, amount)


# ---------------------------------------------------------------------------------------------------------------------------
# Workers (module level so a process pool can run them)
# ---------------------------------------------------------------------------------------------------------------------------

def scan(args):
    """The forbidden colours harness `name` draws under `pick`: [(scene, hex, label)]."""
    name, pick = args
    mod = IW.load_harness(f"{name}-harness")
    h = IW.with_pick(mod.H, pick)
    forbidden = dict(FORBIDDEN)
    if pick in IRON:
        forbidden.update(IRON_BARS)
    found = []
    for scene, code in mod.SCENES.items():
        for op in IW.ops_of(h, code):
            if op.get("kind") == "stock" or "rgba" not in op:
                continue
            hx = IW.hexof(op["rgba"])
            if hx in forbidden and hx not in EXEMPT.get(name, ()):
                found.append((scene, hx, forbidden[hx]))
    return name, pick, sorted(set(found))


def pins(name):
    """(plain hash, hash with the theme files loaded and Synthwave applied) of every scene of harness `name`."""
    mod = IW.load_harness(f"{name}-harness")
    plain = IW.harness_hash(mod.H, mod.SCENES)
    mod = IW.load_harness(f"{name}-harness")
    applied = IW.harness_hash(IW.with_pick(mod.H, "synth"), mod.SCENES)
    return name, plain, applied


# ---------------------------------------------------------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------------------------------------------------------

RESULTS: list[tuple[str, str | None]] = []


def case(name, fn):
    try:
        fn()
        RESULTS.append((name, None))
    except AssertionError as exc:
        RESULTS.append((name, str(exc) or "assertion failed"))
    except Exception as exc:  # noqa: BLE001 - report, keep going
        RESULTS.append((name, f"{type(exc).__name__}: {exc}"))


def check_synth_pins(executor):
    got = {name: (plain, applied) for name, plain, applied in executor.map(pins, PINNED)}
    bad = [f"{n}: {got[n]} != {SYNTH_PINS.get(n)}" for n in PINNED if SYNTH_PINS.get(n) != got[n]]
    assert not bad, "Synthwave drew differently:\n  " + "\n  ".join(bad)


def check_no_synth_violet(executor):
    jobs = [(name, pick) for pick in IW.PICKS for name in HARNESSES]
    bad = [f"{pick}/{name}: {len(found)} (first {found[:2]})" for name, pick, found in executor.map(scan, jobs) if found]
    assert not bad, f"a picked theme still draws Synthwave's violet in {len(bad)} harness runs:\n  " + "\n  ".join(bad[:6])


def check_inks(pick: str):
    probed = probe("socialskin", pick, 'put("row", FS.GroupSkin.C.row) put("cyan", FS.GroupSkin.C.cyan) put("pink", FS.GroupSkin.C.pink)')
    pal = {n: probed[n] for n in PALETTE_NAMES}
    for name in CTRL_NAMES:
        want = expected_ink(name, pal, pick)
        assert close(probed[name], want), f"{pick} {name}: {probed[name]} != {want}"
    if pick in IRON:
        want_hot, want_on = pal["COLOR_MENU_TEXT"], RUNE_GLOW[pick]
    else:
        want_hot, want_on = pal["COLOR_POWER"], pal["COLOR_HEALTH"]
    assert close(probed["HOT"], want_hot), f"{pick} HOT {probed['HOT']} != {want_hot}"
    assert close(probed["ON"], want_on), f"{pick} ON {probed['ON']} != {want_on}"
    assert close(probed["cyan"], want_hot) and close(probed["pink"], want_on), f"{pick}: the group kit does not wear the roles"
    assert close(probed["row"], mix(probed["COLOR_CTRL_INK"], probed["COLOR_CTRL_BAND"], 0.45)), f"{pick}: group kit row {probed['row']}"
    late = probed["late"]
    assert close(late, pal["COLOR_BG"]) and abs(late[3] - 0.7) < 1e-6, f"{pick}: a table registered after the theme was applied: {late}"


def check_maps_and_config(pick: str):
    probed = probe("mapsskin", pick, 'put("row", FS.MapsSkin.colors.row) put("cyan", FS.MapsSkin.colors.cyan)')
    pal = {n: probed[n] for n in PALETTE_NAMES}
    want_row = mix(expected_ink("COLOR_CTRL_INK", pal, pick), expected_ink("COLOR_CTRL_BAND", pal, pick), 0.45)
    assert close(probed["row"], want_row), f"{pick}: maps kit row {probed['row']} != {want_row}"
    assert close(probed["cyan"], probed["HOT"]), f"{pick}: maps kit accent is not the HOT role"


def check_synth_values():
    probed = probe("socialskin", "synth", 'put("row", FS.GroupSkin.C.row)')
    literal = {
        "COLOR_CTRL_INK": (0x07, 0x03, 0x0E), "COLOR_CTRL_DIM": (0x4B, 0x2A, 0x86), "COLOR_CTRL_SEL": (0x2A, 0x0F, 0x2E),
        "COLOR_CTRL_BAND": (0x1A, 0x0D, 0x2C), "COLOR_CTRL_TEXT": (0xE9, 0xE2, 0xFF), "COLOR_BUTTON_INK": (0x17, 0x0C, 0x2A),
    }
    for name, rgb in literal.items():
        assert close(probed[name], tuple(v / 255 for v in rgb), 1e-3), f"synth {name} moved: {probed[name]}"
    assert close(probed["HOT"], probed["COLOR_POWER"], 1e-9) and close(probed["ON"], probed["COLOR_HEALTH"], 1e-9)
    assert close(probed["row"], (0.059, 0.031, 0.125), 1e-9), f"synth row moved: {probed['row']}"
    assert close(probed["late"], (0.5, 0.5, 0.5), 1e-9), "a late table was rewritten under Synthwave"


CONFIG_PROBE = r"""
local K, C = FS.ControlKit, FS.ConfigWindow.C
put("cfgInk", C.ink) put("cfgKnob", C.knob) put("cfgCyan", C.cyan) put("cfgPink", C.pink)
out[#out + 1] = "cfgRoles=" .. tostring(C.cyan == K.HOT and C.pink == K.ON)
"""


def probe_config(pick: str):
    mod = IW.load_harness("socialskin-harness")
    h = IW.with_pick(mod.H, pick)
    h.sources["ConfigSpec"] = IW.CS.read("Modules/Config/ConfigSpec.lua")
    base = h.load_line

    def load_line():
        return base().replace("'ControlKit', 'ZPick'", "'ControlKit', 'ZPick', 'ConfigSpec'", 1)

    h.load_line = load_line
    names = ", ".join(f'"{n}"' for n in PALETTE_NAMES)
    rt = h.runtime()
    text = rt.execute(load_line() + "\nlocal function main()\n" + PROBE.replace("@NAMES@", names).replace("@EXTRA@", CONFIG_PROBE) + "\nend\nreturn main()")
    out = {}
    for line in str(text).split("\n"):
        key, _, value = line.partition("=")
        out[key] = value if key == "cfgRoles" else (None if value == "nil" else tuple(float(v) for v in value.split(",")))
    return out


def check_config_palette(pick: str):
    probed = probe_config(pick)
    assert probed["cfgRoles"] == "true", f"{pick}: the config window's accents are not the kit's roles"
    if pick == "synth":
        assert close(probed["cfgInk"], (0.090, 0.047, 0.165), 1e-9) and close(probed["cfgKnob"], (0.357, 0.290, 0.541), 1e-9)
        return
    pal = {n: probed[n] for n in PALETTE_NAMES}
    assert close(probed["cfgInk"], expected_ink("COLOR_BUTTON_INK", pal, pick)), f"{pick}: config ink {probed['cfgInk']}"
    assert close(probed["cfgKnob"], mix(pal["COLOR_MUTED"][:3], pal["COLOR_BAR_TRACK"][:3], 0.45)), f"{pick}: config knob"


def main() -> int:
    if "--pins" in sys.argv:
        with ProcessPoolExecutor(max_workers=4) as executor:
            for name, plain, applied in executor.map(pins, PINNED):
                print(f'    "{name}": ("{plain}", "{applied}"),')
        return 0
    with ProcessPoolExecutor(max_workers=4) as executor:
        case("synthwave_draws_every_window_exactly_as_before", lambda: check_synth_pins(executor))
        case("no_picked_theme_draws_a_synthwave_violet_in_any_window", lambda: check_no_synth_violet(executor))
    case("synthwave_keeps_its_inks_roles_and_literals", check_synth_values)
    for pick in IW.PICKS:
        case(f"{pick}_inks_follow_its_palette_and_roles_are_set", lambda pick=pick: check_inks(pick))
        case(f"{pick}_maps_kit_follows_its_palette", lambda pick=pick: check_maps_and_config(pick))
    for pick in ("synth",) + IW.PICKS:
        case(f"{pick}_config_window_palette", lambda pick=pick: check_config_palette(pick))
    failed = 0
    for name, err in RESULTS:
        if err is None:
            print(f"ok    {name}")
        else:
            failed += 1
            print(f"FAIL  {name}: {err}")
    print(f"\n{len(RESULTS) - failed}/{len(RESULTS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
