#!/usr/bin/env python3
"""Runs the real PetPolish.lua headless: the pet bar polish switches and the numbers behind pieces A to D.

mockups/pet-bar-polish-2026-11-25.html draws four polish options on the default pet bar. PetPolish.lua holds their
switches (each piece and each part defaults on, a part reads on only while its piece is on) and the pure numbers. This
harness pins:

  * all 25 keys register as on, Read answers every switch on by default, a master off turns all its parts off, a part off
    turns only that part off, and no other piece changes;
  * B: the rails read 9 and 5 on a floating panel, a height the player set always wins, and on the Console the block
    stays as tall as today's (health 7 when the mana bar keeps its 7);
  * A: the chip needs room, is skipped on vertical bars, under a layout with its own portrait and under any layout other
    than Today;
  * D: the 28 px row is 335 wide with the mockup's 31 pitch inside a group and 14 more between groups; the row with the
    switches off is today's ten 30 px buttons at pitch 34; the hairlines sit in the middle of the group gaps;
  * the key digit, the stance read, and the family glyph fall back to the class and then the generic icon.

    python3 tools/petpolish-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
ADDON = HERE.parent / "forever-stuwave"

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
}
function __count() local n = 0 for _ in pairs(defaults) do n = n + 1 end return n end
"""


def runtime():
    rt = LuaRuntime(unpack_returned_tuples=False)
    rt.execute(MOCK)
    fs = rt.globals().FS
    load = rt.eval("function(src,name,fs) assert(loadstring(src,name))(name,fs) end")
    load((ADDON / "Modules/Pet/PetPolish.lua").read_text(encoding="utf-8"), "@PetPolish.lua", fs)
    return rt, fs


def lst(table):
    return [table[i] for i in range(1, len(table) + 1)]


def check_switches() -> None:
    rt, fs = runtime()
    PP = fs.PetPolish
    assert rt.eval("__count()") == 25, rt.eval("__count()")
    assert len(lst(PP.OwnKeys())) == 25
    r = PP.Read()
    for piece in ("a", "b", "c", "d"):
        assert r[piece].on is True
    for part in ("chip", "badge", "edge", "pulse", "type"):
        assert r.a[part] is True
    # a master off turns its parts off and leaves the others alone
    fs.Config.Set("pet.polish.b", False)
    r = PP.Read()
    assert r.b.on is False and r.b.rails is False and r.b.tick is False
    assert r.a.chip is True and r.c.line is True and r.d.size is True
    fs.Config.Set("pet.polish.b", True)
    # one part off
    fs.Config.Set("pet.polish.d.march", False)
    r = PP.Read()
    assert r.d.march is False and r.d.sweep is True and r.d.on is True
    assert PP.Key("a", "chip") == "pet.polish.a.chip" and PP.Key("c") == "pet.polish.c"


def check_rails() -> None:
    rt, fs = runtime()
    PP = fs.PetPolish
    b = PP.Read().b
    assert tuple(PP.Rails(b, 7, 7, False, False, False)) == (9, 5)
    assert tuple(PP.Rails(b, 7, 7, True, False, False)) == (7, 5), "a stored health height wins"
    assert tuple(PP.Rails(b, 7, 7, False, True, False)) == (9, 7), "a stored mana height wins"
    assert tuple(PP.Rails(b, 7, 7, False, False, True)) == (9, 5), "on the Console the pair is 14: 9 + 5"
    assert tuple(PP.Rails(b, 7, 0, False, False, False)) == (9, 0), "no mana bar: nothing to thin"
    fs.Config.Set("pet.polish.b.thinMana", False)
    b = PP.Read().b
    assert tuple(PP.Rails(b, 7, 7, False, False, False)) == (9, 7)
    assert tuple(PP.Rails(b, 7, 7, False, False, True)) == (7, 7), "the Console block never grows past 26"
    fs.Config.Set("pet.polish.b", False)
    b = PP.Read().b
    assert tuple(PP.Rails(b, 7, 7, False, False, False)) == (7, 7), "off is today's rails"


def check_chip() -> None:
    rt, fs = runtime()
    PP = fs.PetPolish
    a = PP.Read().a
    assert PP.ChipFits(a, 26, 134, None, None, False) is True
    assert PP.ChipFits(a, 26, 134, None, "today", False) is True
    assert PP.ChipFits(a, 26, 134, None, "minimal", False) is False, "another layout has its own idea of the pieces"
    assert PP.ChipFits(a, 26, 134, None, None, True) is False, "vertical bars"
    own = rt.table()
    own.chip = rt.table()
    assert PP.ChipFits(a, 26, 134, own, "pill", False) is False, "the layout's own chip is polished instead"
    assert PP.ChipFits(a, 14, 134, None, None, False) is False, "no room in a short block"
    assert PP.ChipFits(a, 26, 80, None, None, False) is False, "the rails keep 60 px"
    fs.Config.Set("pet.polish.a.chip", False)
    assert PP.ChipFits(PP.Read().a, 26, 134, None, None, False) is False


def check_row() -> None:
    rt, fs = runtime()
    PP = fs.PetPolish
    d = PP.Read().d
    row = PP.Row(d)
    xs = lst(row.xs)
    assert row.size == 28 and row.w == 335 and row.y == 1, (row.size, row.w, row.y)
    assert xs[:4] == [0, 31, 62, 107], xs[:4]   # the mockup: pitch 31, 14 more at a group change
    assert xs[6] == 200 and xs[7] == 245 and xs[9] == 307, xs
    lines = lst(row.lines)
    assert lines == [98, 236], lines
    # size off: the 30 px buttons keep the 336 interior with smaller group gaps
    fs.Config.Set("pet.polish.d.size", False)
    row = PP.Row(PP.Read().d)
    assert row.size == 30 and row.w == 335 and row.y == 0
    # groups off as well: today's row
    fs.Config.Set("pet.polish.d.groups", False)
    row = PP.Row(PP.Read().d)
    assert lst(row.xs) == [i * 34 for i in range(10)] and row.w == 336 and len(lst(row.lines)) == 0
    # master off: today's row exactly
    fs.Config.Set("pet.polish.d.size", True)
    fs.Config.Set("pet.polish.d.groups", True)
    fs.Config.Set("pet.polish.d", False)
    row = PP.Row(PP.Read().d)
    assert row.size == 30 and lst(row.xs) == [i * 34 for i in range(10)]


def check_helpers() -> None:
    rt, fs = runtime()
    PP = fs.PetPolish
    assert PP.KeyDigit("S-1") == "1" and PP.KeyDigit("C-S-F5") == "F5" and PP.KeyDigit("NUMPAD1") == "1"
    assert PP.KeyDigit("") == "" and PP.KeyDigit(None) == ""
    flags = {8: False, 9: True, 10: False}
    stance = PP.StanceFrom(rt.eval("function(t) return function(s) return t[s] end end")(rt.table_from(flags)))
    assert stance.id == "defensive" and stance.text == "DEF"
    none = PP.StanceFrom(rt.eval("function() return function() return nil end end")())
    assert none is None
    assert PP.GlyphFor("Imp", "WARLOCK").endswith("SummonImp")
    assert PP.GlyphFor("Wolf", "HUNTER").endswith("BeastCall")
    assert PP.GlyphFor(None, None) == PP.GENERIC_ICON


def main() -> int:
    for name, fn in sorted(globals().items()):
        if name.startswith("check_") and callable(fn):
            fn()
            print(f"ok   {name}")
    print("petpolish-harness: all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
