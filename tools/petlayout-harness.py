#!/usr/bin/env python3
"""Runs the real PetLayout.lua headless: the seven pet bar layouts against the mockup's own engine.

mockups/pet-bar-polish-2026-11-25.html ("Pet bar layouts") draws seven layouts from one set of switches. This harness
parses the mockup's PRESETS back out of it (a mockup edit that PetLayout.lua does not follow fails here), runs the
mockup's own ilayout() under node when node is installed to get each panel's size, and checks that PetLayout.Compute
gives the same size for the same switches. It also pins:

  * Today (the default) computes the shipped panel: 348 x 68, status block at (6, 5) 134 x 26, cast plate at (144, 5)
    198 x 26, the button row at (6, 34) 336 x 30, and the settings read as defaults when nothing is stored;
  * every preset loads (Apply), is recognised again (Match), and Today clears every key it set;
  * a bent preset matches nothing; IsCustom is false for today and for pieces that only shrink the block;
  * button rows, sides and sizes move the grid and never overlap the bars; vertical bars come out the mockup's size.

    python3 tools/petlayout-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
ADDON = HERE.parent / "forever-stuwave"
MOCKUP = HERE.parent / "mockups" / "pet-bar-polish-2026-11-25.html"
EXTRACT = r"""
const fs = require('fs');
const s = fs.readFileSync(process.argv[2], 'utf8');
const a = s.indexOf('/* ================= LAYOUT ENGINE');
const b = s.indexOf('var SW=370');
let code = s.slice(a, b);
var BT = []; for (let i = 0; i < 10; i++) BT.push(['k' + i, 1]);
var ICON = { 1: 'x' };
function imp() { return '' }
function castPlate() { return '' }
eval(code + ';globalThis.P=PRESETS;globalThis.L=LST;globalThis.IL=ilayout;');
const out = {};
for (const p of P) { const r = IL(p.c, L.fight); out[p.id] = { w: r.w, h: r.h, c: p.c }; }
console.log(JSON.stringify(out));
"""

# The mockup's setting names -> this file's switch ids.
MOCK_KEY = {"manaH": "mpH", "barW": "w"}

MOCK = r"""
local stored = {}
local defaults = {}
FS = { IsSecret = function() return false end }
FS.Config = {
    RegisterDefault = function(key, value) defaults[key] = value end,
    Get = function(key) local v = stored[key] if v == nil then return defaults[key] end return v end,
    Set = function(key, value)
        if defaults[key] ~= nil and value == defaults[key] then value = nil end
        stored[key] = value
        return true
    end,
    IsStored = function(key) return stored[key] ~= nil end,
}
for _, k in ipairs({ {"pet.cast", true}, {"bars.pet.name", true}, {"bars.pet.level", true}, {"bars.pet.hpH", 7},
    {"bars.pet.mpH", 7}, {"bars.pet.w", 134}, {"pet.castFree", "wider"} }) do defaults[k[1]] = k[2] end
function __stored() local n = 0 for _ in pairs(stored) do n = n + 1 end return n end
function __reset() stored = {} end
"""


def runtime():
    rt = LuaRuntime(unpack_returned_tuples=False)
    rt.execute(MOCK)
    fs = rt.globals().FS
    load = rt.eval("function(src,name,fs) assert(loadstring(src,name))(name,fs) end")
    load((ADDON / "Modules/Pet/PetLayout.lua").read_text(encoding="utf-8"), "@PetLayout.lua", fs)
    return rt


def lua_table(rt, mapping: dict):
    t = rt.table()
    for k, v in mapping.items():
        t[k] = v
    return t


def mockup_presets() -> dict:
    """Run the mockup's PRESETS and ilayout under node: {id: {w, h, c}}."""
    node = shutil.which("node")
    if not node or not MOCKUP.exists():
        return {}
    script = HERE / ".petlayout-extract.js"
    script.write_text(EXTRACT, encoding="utf-8")
    try:
        out = subprocess.run([node, str(script), str(MOCKUP)], capture_output=True, text=True, check=True).stdout
    finally:
        script.unlink(missing_ok=True)
    return json.loads(out)


def full_settings(rt, c: dict):
    """A mockup preset's c as a Read-shaped table over today's values."""
    base = {"cast": True, "mana": True, "buttons": True, "name": True, "level": True, "portrait": False, "hpH": 7,
            "mpH": 7, "w": 134, "rows": 1, "btn": 30, "side": "bottom", "vert": False, "chrome": "panel", "fade": False,
            "anchor": "free", "castFree": "wider", "fadeAlpha": 0.3}
    for k, v in c.items():
        base[MOCK_KEY.get(k, k)] = v
    return lua_table(rt, base)


def check_today_is_the_shipped_panel() -> None:
    rt = runtime()
    L = rt.globals().FS.PetLayout
    c = L.Read()
    assert not L.IsCustom(c), "nothing stored reads as the default look"
    g = L.Compute(c, True)
    assert (g.W, g.H) == (348, 68), (g.W, g.H)
    s = g.status
    assert (s.x, s.y, s.w, s.h) == (6, 5, 134, 26), (s.x, s.y, s.w, s.h)
    k = g.cast
    assert (k.x, k.y, k.w, k.h) == (144, 5, 198, 26), (k.x, k.y, k.w, k.h)
    b = g.grid
    assert (b.x, b.y, b.w, b.h, b.btn, b.gap, b.cols) == (6, 34, 336, 30, 30, 4, 10), dict(b)
    assert (g.nameRowH, g.hp, g.mp, g.inside) == (9, 7, 7, False)
    assert rt.eval("__stored()") == 0


def check_presets_match_the_mockup() -> None:
    mock = mockup_presets()
    if not mock:
        print("  (node or the mockup is absent: preset values not compared)")
        return
    rt = runtime()
    L = rt.globals().FS.PetLayout
    assert len(L.PRESETS) == 7 and len(mock) == 7
    for preset in L.PRESETS.values():
        want = mock[preset.id if preset.id != "keys" else "keys"]["c"]
        for mk, value in want.items():
            if mk in ("fade", "chrome", "cast", "mana", "buttons", "name", "level", "portrait", "vert", "rows", "btn",
                      "side", "hpH", "manaH", "barW"):
                got = preset.set[MOCK_KEY.get(mk, mk)]
                if got is None and preset.id == "today":
                    continue
                assert got == value, f"{preset.id}.{mk}: {got!r} != mockup {value!r}"


def check_sizes_match_the_mockups_engine() -> None:
    mock = mockup_presets()
    if not mock:
        print("  (node or the mockup is absent: sizes not compared)")
        return
    rt = runtime()
    L = rt.globals().FS.PetLayout
    for pid, entry in mock.items():
        c = full_settings(rt, entry["c"])
        g = L.Compute(c, bool(entry["c"]["cast"]))
        assert (g.W, g.H) == (entry["w"], entry["h"]), f"{pid}: {(g.W, g.H)} != mockup {(entry['w'], entry['h'])}"
        # the preset table in the Lua gives the same panel
        via = L.Compute(L.PresetValues(pid), bool(entry["c"]["cast"]))
        assert (via.W, via.H) == (entry["w"], entry["h"]), f"{pid} via PresetValues: {(via.W, via.H)}"


def check_presets_load_match_and_today_clears() -> None:
    rt = runtime()
    L = rt.globals().FS.PetLayout
    assert L.Match() == "today"
    for preset in L.PRESETS.values():
        assert L.Apply(preset.id) is True
        assert L.Match() == preset.id, f"{preset.id} loaded but matched {L.Match()}"
    assert L.Apply("today") is True
    assert rt.eval("__stored()") == 0, "Today stores nothing: every key is back to its default"
    assert L.Apply("nope") is False
    L.Apply("split")
    rt.execute("FS.Config.Set('pet.btnSize', 22)")
    assert L.Match() is None, "a bent layout matches no preset"
    assert L.IsCustom() is True


def check_custom_means_shape_not_pieces() -> None:
    rt = runtime()
    L = rt.globals().FS.PetLayout
    for key, value in (("pet.mana", False), ("bars.pet.name", False), ("bars.pet.level", False), ("pet.fade", True),
                       ("bars.pet.hpH", 12), ("pet.cast", False)):
        rt.execute("FS.Config.Set(%r, %s)" % (key, "true" if value is True else "false" if value is False else value))
        assert not L.IsCustom(), f"{key} alone keeps today's shape class (docked)"
    rt.execute("__reset()")
    for key, value in (("pet.buttons", "false"), ("pet.portrait", "true"), ("pet.btnSize", 24), ("pet.btnRows", 2),
                       ("pet.btnSide", "'left'"), ("pet.vertical", "true"), ("pet.chrome", "'none'"),
                       ("pet.anchor", "'player'")):
        rt.execute("__reset() FS.Config.Set(%r, %s)" % (key, value))
        assert L.IsCustom(), f"{key} changes the shape"


def check_grid_sits_clear_of_the_bars() -> None:
    rt = runtime()
    L = rt.globals().FS.PetLayout
    base = {"cast": True, "mana": True, "buttons": True, "name": True, "level": True, "portrait": False, "hpH": 7, "mpH": 7,
            "w": 134, "rows": 1, "btn": 30, "side": "bottom", "vert": False, "chrome": "panel", "fade": False,
            "anchor": "free", "castFree": "wider", "fadeAlpha": 0.3}
    for cast in (True, False):
        for side in ("bottom", "top", "left", "right"):
            for rows in (1, 2, 5):
                for btn in (16, 22, 30, 34):
                    for vert in (False, True):
                        c = lua_table(rt, dict(base, side=side, rows=rows, btn=btn, vert=vert))
                        g = L.Compute(c, cast)
                        grid = g.grid
                        parts = [("status", g.status), ("cast", g.cast), ("vbars", g.vbars)]
                        for name, r in parts:
                            if r is None:
                                continue
                            rw = r.w if r.w is not None else 0
                            rh = r.h if r.h is not None else 0
                            apart = (grid.x >= r.x + rw or r.x >= grid.x + grid.w
                                     or grid.y >= r.y + rh or r.y >= grid.y + grid.h)
                            assert apart, f"grid overlaps {name}: cast={cast} {side} rows={rows} btn={btn} vert={vert}"
                            assert r.x >= 0 and r.y >= 0 and r.x + rw <= g.W and r.y + rh <= g.H, \
                                f"{name} outside the panel: {side} rows={rows} btn={btn} vert={vert}"
                        assert grid.x + grid.w <= g.W and grid.y + grid.h <= g.H, "grid outside the panel"
                        assert grid.cols * grid.rows == 10


def check_name_goes_onto_a_tall_bar_and_the_row_collapses() -> None:
    rt = runtime()
    L = rt.globals().FS.PetLayout
    rt.execute("FS.Config.Set('bars.pet.hpH', 12)")
    g = L.Compute(L.Read(), True)
    assert g.inside is True and g.nameRowH == 0
    rt.execute("__reset() FS.Config.Set('bars.pet.name', false) FS.Config.Set('bars.pet.level', false)")
    g = L.Compute(L.Read(), True)
    assert g.nameRowH == 0 and g.status.h == 7 + 2 + 7


def main() -> int:
    cases = [
        ("today is the shipped panel", check_today_is_the_shipped_panel),
        ("presets match the mockup's values", check_presets_match_the_mockup),
        ("sizes match the mockup's own engine", check_sizes_match_the_mockups_engine),
        ("presets load, match, and Today clears", check_presets_load_match_and_today_clears),
        ("custom means shape, not pieces", check_custom_means_shape_not_pieces),
        ("the grid sits clear of the bars, inside the panel", check_grid_sits_clear_of_the_bars),
        ("a tall bar carries the name", check_name_goes_onto_a_tall_bar_and_the_row_collapses),
    ]
    failures = 0
    for name, check in cases:
        try:
            check()
        except Exception as exc:  # noqa: BLE001 - a harness reports every failure kind
            print(f"FAIL: {name}: {exc!r}")
            failures += 1
        else:
            print(f"PASS: {name}")
    print(f"{len(cases) - failures}/{len(cases)} petlayout checks passed")
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
