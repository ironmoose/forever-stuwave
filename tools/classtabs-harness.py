#!/usr/bin/env python3
"""Runs the real ClassTabs.lua (the class tab detach) headless on the shapeshift tab's world (a Druid with the kit and the
class shoulder), and pins the detach contract of the tabs detach mockup (approved 2026-11-25):

  * default: nothing changes, a tab is docked on the Console and no loose frame stands;
  * Detach: the tab leaves the strip, its host anchors to its own frame, which carries the tab's layout seat and is the
    applied frame the layout editor covers; Dock back undoes all of it (frame hidden and out of the layout's applied list,
    host scale back to 1, host on the Console again);
  * the three looks: framed is the docked block size, buttons only is just the keys, mini strip scales the host to 28 px keys
    with a thin line; a tab without a mini look (mana regen, ammo) reads as buttons; a per tab look overrides the global one;
  * reflow: framed and mini close the gap on the strip, buttons only keeps the seat reserved;
  * a tab whose Show switch is off has no seat anywhere;
  * ForceDetached(on) (the Console's hub off mode) puts every shown tab loose, with or without a drawn Console, and off puts
    them back; settings are untouched;
  * combat: nothing moves in combat, the change replays at regen;
  * the layout editor lists a piece for every tab, the config page has the rows, no em dashes.

It is NOT the real client; how the plates and the mini strip look is a visual check in the client.

    python3 tools/classtabs-harness.py
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaError
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
ADDON = HERE.parent / "forever-stuwave"
CLASSTABS = Path(os.environ.get("CLASSTABS_LUA", ADDON / "Modules/ActionBars/ClassTabs.lua"))


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ss = _load("shapeshifttab_harness", "shapeshifttab-harness.py")
g = ss.g
run, fire, combat, standing, tab, buttons, shown = ss.run, ss.fire, ss.combat, ss.standing, ss.tab, ss.buttons, ss.shown


LAYOUT = """
FS.Layout._applied = {}
FS.Layout._over = {}
FS.Layout.SetOverride = function(id, x, y)
    FS.Layout._over[id] = true
    if FS.Layout[id] then FS.Layout[id].x, FS.Layout[id].y = x, y end
    return true
end
FS.Layout.IsOverridden = function(id) return FS.Layout._over[id] == true end
FS.Layout.Apply = function(frame, id, parent)
    local L = FS.Layout[id]
    if not (frame and L) then return end
    frame:ClearAllPoints()
    frame:SetPoint(L.point, parent or UIParent, L.relPoint, L.x, L.y)
    if L.w and L.h and not L.noSize then frame:SetSize(L.w, L.h) end
    FS.Layout._applied[frame] = { id = id, parent = parent }
    return L
end
"""


# a stand-in for the layout editor: it keeps the edit callback and counts handle refreshes
EDIT = """
FS.LayoutEdit = { _on = false, _n = 0 }
FS.LayoutEdit.OnEditChanged = function(fn) FS.LayoutEdit._cb = fn end
FS.LayoutEdit.IsEditing = function() return FS.LayoutEdit._on end
FS.LayoutEdit.RefreshHandles = function() FS.LayoutEdit._n = FS.LayoutEdit._n + 1 end
FS.LayoutEdit.GetHandle = function() return FS.LayoutEdit._handle end
-- the mock frames lack the drag calls the editor grips use
local __cf = CreateFrame
CreateFrame = function(...)
    local f = __cf(...)
    for _, m in ipairs({ "SetMovable", "RegisterForDrag", "StartMoving", "StopMovingOrSizing" }) do
        if not f[m] then f[m] = function() end end
    end
    return f
end
"""


def boot(**kw):
    kw.setdefault("learn", ss.DRUID_ALL)
    kw["tabs"] = tuple(kw.get("tabs", ())) + (CLASSTABS,)
    # the mock layout seats by size only: give it the real one's applied list and its noSize rule
    kw["pre"] = LAYOUT + EDIT + kw.get("pre", "")
    lua = ss.boot(**kw)
    LUA[0] = lua
    return lua


def host(lua):
    return g(lua).FSShapeshiftTab


LUA = [None]


def anchored_to(frame, other) -> bool:
    return bool(LUA[0].eval(
        "function(f, o) for _, p in pairs(f._points or {}) do if p.rel == o then return true end end return false end")(frame, other))


def width(f):
    return f.GetWidth(f)


def height(f):
    return f.GetHeight(f)


def loose_frame(lua, key="druid"):
    return g(lua)["FSClassTab_" + key]


def applied_count(lua, key="druid") -> int:
    return lua.eval(
        "(function() local n = 0 for fr, info in pairs(FS.Layout._applied) do if info.id == 'classtab_%s' then n = n + 1 end "
        "end return n end)()" % key)


def detach(lua, key="druid"):
    assert lua.eval("FS.ClassTabs.SetDetached")(key, True), "SetDetached refused"


def approx(a, b, eps=1e-3):
    return abs(a - b) <= eps


# ---------------------------------------------------------------------------------------------------------------------


def check_default_is_docked_and_builds_no_frame():
    lua = boot()
    assert 36 in standing(lua), "the docked shoulder is gone"
    assert g(lua)["FSClassTab_druid"] is None, "a loose frame was built with nothing detached"
    assert g(lua).FS.ClassTabs.Mode("druid") == "docked"
    assert not g(lua).FS.ClassTabs.IsLoose("druid")


def check_detach_moves_the_host_to_its_own_frame_and_dock_back_returns_it():
    lua = boot()
    detach(lua)
    f = loose_frame(lua)
    assert f is not None and shown(f), "no loose frame"
    assert 36 not in standing(lua), "the strip still stands the druid tab"
    assert anchored_to(host(lua), f), "the host is not on the loose frame"
    assert shown(host(lua)) and shown(buttons(lua)[0]), "the tab vanished"
    assert applied_count(lua) == 1, "the loose frame is not the layout's applied frame"
    assert g(lua).FS.ClassTabs.IsLoose("druid")
    assert lua.eval("FS.ClassTabs.DockBack")("druid")
    assert not shown(f), "the loose frame stays up after dock back"
    assert applied_count(lua) == 0, "the loose frame stays in the layout's applied list"
    assert not anchored_to(host(lua), f), "the host is still on the loose frame"
    assert shown(host(lua)) and shown(buttons(lua)[0])
    assert 36 in standing(lua), "dock back did not stand the shoulder again"


def check_framed_look_under_an_iron_theme_grows_by_the_iron_pad_and_keeps_the_keys_inside():
    lua = boot()
    run(lua, "FS.ThemeMaterials = { IsIron = function() return true end }")
    t = g(lua).FS.ClassTabs
    pad = t.C.IRON_PAD
    geo = t.Geometry("framed", 50, 49, 2)
    assert approx(geo.fw, 100 + 4 * pad, 1e-6) and approx(geo.fh, 98 + 4 * pad, 1e-6), f"iron frame {geo.fw} x {geo.fh}"
    assert approx(geo.ox, 2 * pad, 1e-6) and approx(geo.oy, 2 * pad, 1e-6), f"iron host offset {geo.ox},{geo.oy}"
    run(lua, "FS.ThemeMaterials = nil")
    geo = t.Geometry("framed", 50, 49, 2)
    assert geo.fw == 100 and geo.fh == 98 and geo.ox == 0 and geo.oy == 0, "the other themes' framed tab moved"


def check_framed_look_is_the_docked_block_size_and_buttons_look_is_just_the_keys():
    lua = boot()
    detach(lua)
    f = loose_frame(lua)
    cols = tab(lua).Cols()
    s = lua.eval("FS.Layout.Scale()")
    assert approx(width(f), ss.block_w(cols) * s, 0.01), f"framed width {width(f)}"
    assert approx(height(f), (6 + 38 + 5) * s, 0.01), f"framed height {height(f)}"
    run(lua, 'FS.ClassTabs.SetGlobalLook("buttons")')
    assert approx(width(f), (cols * 38 + (cols - 1) * 4.8) * s, 0.01), f"buttons width {width(f)}"
    assert approx(height(f), 38 * s, 0.01), f"buttons height {height(f)}"
    pt = host(lua)._points[1]
    x, y = pt.x, pt.y
    assert approx(x, -6 * s, 0.01) and approx(y, -5 * s, 0.01), f"buttons host offset {x}, {y}"


def check_mini_strip_scales_the_host_to_28_px_keys_with_a_line():
    lua = boot()
    run(lua, 'FS.ClassTabs.SetGlobalLook("mini")')
    detach(lua)
    h = host(lua)
    assert approx(h.GetScale(h), 28 / 38, 1e-4), f"host scale {h.GetScale(h)}"
    f = loose_frame(lua)
    s = lua.eval("FS.Layout.Scale()")
    cols = tab(lua).Cols()
    assert approx(width(f), (cols * 38 + (cols - 1) * 4.8) * s * 28 / 38, 0.01), f"mini width {width(f)}"
    assert approx(height(f), 28 * s + 4 * s, 0.01), f"mini height {height(f)}"
    run(lua, "FS.ClassTabs.DockBack('druid')")
    assert approx(h.GetScale(h), 1.0, 1e-6), "the host stays shrunk after dock back"


def check_a_tab_without_a_mini_look_reads_as_buttons_and_a_tab_look_overrides():
    lua = boot()
    t = g(lua).FS.ClassTabs
    run(lua, 'FS.ClassTabs.SetGlobalLook("mini")')
    assert t.Look("fivesecond") == "buttons" and t.Look("ammo") == "buttons", "hero art tabs got the mini look"
    assert t.Look("druid") == "mini"
    run(lua, 'FS.ClassTabs.SetLook("druid", "framed")')
    assert t.Look("druid") == "framed", "the per tab look is ignored"
    run(lua, 'FS.ClassTabs.SetLook("druid", "")')
    assert t.Look("druid") == "mini", "an empty per tab look must fall back"
    run(lua, 'FS.Config.Set("tabs.look.druid", "bogus")')
    assert t.Look("druid") == "mini", "a bad saved look must fall back"


def check_reflow_framed_closes_the_gap_and_buttons_keeps_the_seat():
    # two shoulders stand for the Druid when the mana regen tab does; the forms plus a second tab is enough to see reflow, so
    # the world is a Mage: portals, then food and water 16 design px to its right
    lua = boot(klass="MAGE", learn=(3561, 10059, 587, 5504), tabs=(
        ADDON / "Modules/ActionBars/PortalsTab.lua", ADDON / "Modules/ActionBars/ConjureTab.lua"))
    base = standing(lua)
    assert len(base) >= 2, f"the Mage has {base}"
    first = sorted(base)[0]
    run(lua, 'FS.ClassTabs.SetGlobalLook("framed")')
    detach(lua, "mage")
    framed = sorted(standing(lua))
    assert framed[0] == first, f"framed did not close the gap: {framed}"
    assert len(framed) == len(base) - 1
    run(lua, 'FS.ClassTabs.SetGlobalLook("buttons")')
    kept = sorted(standing(lua))
    assert kept[0] > first, f"buttons did not keep the seat: {kept}"
    assert kept[0] == sorted(base)[1], f"buttons moved the other tab: {kept} vs {sorted(base)}"
    run(lua, "FS.ClassTabs.DockBack('mage')")
    assert sorted(standing(lua)) == sorted(base), "dock back did not restore the strip"


def check_a_hidden_tab_has_no_seat_anywhere():
    lua = boot()
    t = g(lua).FS.ClassTabs
    run(lua, "FS.ClassTabs.SetShown('druid', false)")
    assert t.Mode("druid") == "hidden"
    assert not shown(host(lua)), "a hidden tab's host is up"
    assert 36 not in standing(lua)
    run(lua, "FS.ClassTabs.SetDetached('druid', true)")
    assert not shown(host(lua)), "detaching a hidden tab shows it"
    run(lua, "FS.ClassTabs.SetShown('druid', true)")
    assert shown(host(lua)), "show did not bring it back"
    # a tab that cannot hide ignores its switch
    run(lua, 'FS.Config.Set("tabs.show.warrior", false)')
    assert t.Mode("warrior") == "docked", "the stance tab hid"


def check_force_detached_stands_every_tab_loose_with_or_without_a_console():
    lua = boot()
    t = g(lua).FS.ClassTabs
    t.ForceDetached(True)
    assert t.Mode("druid") == "loose" and anchored_to(host(lua), loose_frame(lua)), "forced tab not loose"
    assert shown(host(lua))
    assert 36 not in standing(lua)
    assert not g(lua).FS.Config.Get("tabs.detach.druid"), "ForceDetached wrote a setting"
    # the hub off mode: no Console drawn at all
    run(lua, "FS.Console.IsDrawn = function() return false end")
    run(lua, "FS.ClassShoulder.Refresh()")
    assert shown(host(lua)) and anchored_to(host(lua), loose_frame(lua)), "a forced tab needs no Console"
    t.ForceDetached(False)
    assert t.Mode("druid") == "docked"


def check_nothing_moves_in_combat_and_the_change_replays_at_regen():
    lua = boot()
    combat(lua, True)
    assert not lua.eval("FS.ClassTabs.SetDetached")("druid", True), "a detach was accepted in combat"
    assert g(lua)["FSClassTab_druid"] is None, "a frame was built in combat"
    combat(lua, False)
    run(lua, 'FS.Config.Set("tabs.detach.druid", true)')
    f = loose_frame(lua)
    w = width(f)
    combat(lua, True)
    run(lua, 'FS.Config.Set("tabs.look", "buttons")')
    assert approx(width(f), w), "the frame was resized in combat"
    combat(lua, False)
    fire(lua, "PLAYER_REGEN_ENABLED")
    assert not approx(width(f), w), "the look change did not replay at regen"


def check_every_tab_has_a_layout_seat_a_setting_and_a_distinct_default_place():
    lua = boot()
    t = g(lua).FS.ClassTabs
    n = len(t.LIST)
    assert n == 13, n
    ys = set()
    for i in range(1, n + 1):
        tb = t.LIST[i]
        seat = g(lua).FS.Layout[tb.layoutId]
        assert seat is not None and seat.noSize, tb.key
        ys.add(round(seat.y, 3))
        assert g(lua).FS.Config.Get(tb.showKey) is True and g(lua).FS.Config.Get(tb.detachKey) is False
    assert len(ys) == n, "two tabs share a default seat"


def check_the_layout_editor_and_the_config_page_know_the_tabs():
    text = (ADDON / "Core/LayoutEdit.lua").read_text(encoding="utf-8")
    assert "FS.ClassTabs.LIST" in text and "layoutId" in text
    page = (ADDON / "Modules/Config/ConfigPageAddonTabs.lua").read_text(encoding="utf-8")
    for needle in ("Detached look", "Dock back", "Reset position", "SetDetached", "tab.showKey", "Look when detached"):
        assert needle in page, needle
    toc = (ADDON / "forever-stuwave.toc").read_text(encoding="utf-8")
    assert toc.index("ClassShoulder.lua") < toc.index("ClassTabs.lua") < toc.index("SealBar.lua")


def edit(lua, on=True):
    lua.execute("FS.LayoutEdit._on = %s; if FS.LayoutEdit._cb then FS.LayoutEdit._cb(%s) end" % (("true",) * 2 if on else ("false",) * 2))


def check_editing_puts_a_grip_on_each_docked_tab_and_nothing_outside_the_editor():
    lua = boot()
    ct = g(lua).FS.ClassTabs
    assert ct.EditorFrame("druid", False) is None, "a grip outside /fsedit"
    edit(lua)
    assert ct.EditorFrame("druid", False) is not None, "no grip over the docked tab"
    assert ct.EditorFrame(None) is None or not shown(ct.EditorFrame(None)), "the dock zone shows with nothing detached"
    edit(lua, False)
    assert ct.EditorFrame("druid", False) is None, "the grip stays after /fsedit"


def check_dragging_a_grip_off_the_strip_detaches_and_the_dock_zone_docks_back():
    lua = boot()
    ct = g(lua).FS.ClassTabs
    edit(lua)
    grip = ct.EditorFrame("druid", False)
    # the dock zone sits at 0..50 here, well away from where the grip is dropped
    box = "z.GetLeft = function() return 0 end; z.GetRight = function() return %d end; z.GetBottom = function() return 0 end; z.GetTop = function() return %d end"
    lua.execute("local z = ...; " + box % (50, 50), ct.EditorFrame(None))
    lua.execute("local f = ...; f.StartMoving = function() end; f.StopMovingOrSizing = function() end; "
                "f.GetCenter = function() return 100, 900 end; f.GetLeft = function() return 80 end; "
                "f.GetBottom = function() return 880 end", grip)
    lua.execute("local f = ...; f:GetScript('OnDragStart')(f); f:GetScript('OnDragStop')(f)", grip)
    assert ct.Mode("druid") == "loose", f"the drag did not detach: {ct.Mode('druid')}"
    assert ct.IsMoved("druid"), "the drop spot was not saved as the tab's seat"
    assert lua.eval("FS.LayoutEdit._n") >= 1, "the editor handles were not refreshed"
    # a handle dropped on the dock zone docks it back
    zone = ct.EditorFrame(None)
    assert zone is not None and shown(zone), "no dock zone with a tab detached"
    lua.execute("local z = ...; " + box % (5000, 5000) + "; FS.LayoutEdit._handle = { GetCenter = function() return 10, 10 end }", zone)
    ct.OnEditDrop("classtab_druid")
    assert ct.Mode("druid") == "docked", "the drop on the dock zone did not dock back"


def check_a_reserved_seat_gets_a_dashed_ghost_in_the_editor():
    lua = boot(klass="MAGE", learn=(3561, 10059, 587, 5504), tabs=(
        ADDON / "Modules/ActionBars/PortalsTab.lua", ADDON / "Modules/ActionBars/ConjureTab.lua"))
    ct = g(lua).FS.ClassTabs
    run(lua, 'FS.ClassTabs.SetGlobalLook("buttons")')
    detach(lua, "mage")
    edit(lua)
    assert ct.EditorFrame("mage", True) is not None, "no ghost over the reserved seat"
    assert ct.EditorFrame("mage", False) is None, "a grip over a tab that is not docked"
    run(lua, "FS.ClassTabs.DockBack('mage')")
    assert ct.EditorFrame("mage", True) is None, "the ghost stays after dock back"


def check_the_file_says_no_dashes():
    for path in (CLASSTABS, ADDON / "Modules/Config/ConfigPageAddonTabs.lua"):
        text = path.read_text(encoding="utf-8")
        assert chr(0x2014) not in text and chr(0x2013) not in text, f"an em or en dash in {path.name}"


CHECKS = [v for k, v in sorted(globals().items()) if k.startswith("check_")]


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, LuaError, AttributeError, TypeError, KeyError, IndexError, ValueError) as err:
            failed += 1
            print(f"FAIL  {fn.__name__}\n      " + f"{type(err).__name__}: {err}".replace("\n", "\n      "))
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
