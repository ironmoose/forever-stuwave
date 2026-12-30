#!/usr/bin/env python3
"""Raid layouts and cell details (lane uf-c, groups 10 and 11 of the unit frame options), run through the real
RaidFrames.lua, PartyFrames.lua, RaidCells.lua and RaidLayouts.lua over the raid harness's mock client.

  * defaults: nothing stored, the letter role tag, the border, mine only, 40 percent out of range, group columns;
  * RaidLayouts.Plan as plain numbers: lanes by role (tanks, healers, damage) with wrapping, strip, own cell first;
  * the grid: Lanes seat the cells in role rows with a label to the left, Strip is the 16 high name and 2 px line cell,
    Me first moves the player to the head of a column or a row;
  * Cells: glyph or letter role tag (raid and party), wash or border dispel look, only what I can remove, the out of
    range opacity (the engine's boolean setter takes it, nothing is compared).

Theme and the frames are stubs. This is NOT the real client.

    python3 tools/raidcells-harness.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from lupa.luajit21 import LuaRuntime

HERE = Path(__file__).resolve().parent


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


R = _load("raidframes_harness", "raidframes-harness.py")
G = _load("groupstyle_harness", "groupstyle-harness.py")
P = R.P
ADDON = R.ADDON

ROLE_INFO_AFTER = r"""
local plain = GetRaidRosterInfo
function GetRaidRosterInfo(i)
    local m = __members[i]
    if not m then return nil end
    local name,rank,sub,level,class,file,zone,online,dead,role,ml = plain(i)
    return name,rank,sub,level,class,file,zone,online,dead,role,ml,m.role
end
"""


def _runtime(*, before_load: str = "", **kwargs) -> LuaRuntime:
    """R._runtime with the roster's combat role answered (GetRaidRosterInfo's twelfth return)."""
    return _base_runtime(before_load=ROLE_INFO_AFTER + "\n" + before_load, **kwargs)


_base_runtime = R._runtime
R._runtime = _runtime   # R._client reads the module global at call time


def _client(n=10, cls="PRIEST"):
    rt = R._client(player_class=cls)
    rt.execute(G.RAID_BUFF_MOCK)
    R._roster(rt, n)
    return rt


def _set(rt, **members):
    """Roles by member index: _set(rt, **{'2': 'TANK'})."""
    for i, role in members.items():
        rt.execute(f"__members[{i}].role='{role}'")
    R._event(rt, "PLAYER_ROLES_ASSIGNED")
    R._settle(rt)


def _xy(rt, i):
    return R._top_left(R._cell(rt, i))


def _plan_lua(rt, mode, order, roles, per_row):
    rolestr = ",".join(f"[{i}]='{r}'" for i, r in roles.items())
    return rt.eval(f"FS.RaidLayouts.Plan('{mode}', {{{','.join(map(str, order))}}}, function(i) return ({{{rolestr}}})[i] end, {per_row})")


def _dump(plan):
    return [(c.index, c.col, c.row) for c in plan.cells.values()]


# ---------------------------------------------------------------------------------------------

def _check_defaults() -> None:
    rt = _client()
    for key, want in (("roleStyle", "letter"), ("dispelLook", "border"), ("dispelMine", True), ("oorAlpha", 40)):
        for frame in ("party", "raid"):
            assert rt.eval(f"FS.FrameStyle.Get('{frame}', '{key}')") == want, (frame, key)
            assert not rt.eval(f"FS.Config.IsStored('bars.{frame}.{key}')"), "a default stored a key"
    assert rt.eval("FS.Config.Get('raid.arrange')") == "columns" and rt.eval("FS.Config.Get('raid.meFirst')") is False
    parts = R._parts(rt, 2)
    assert parts.role.text == "D" and not parts.glyph, "the letter is today's role tag"
    assert R._cell(rt, 2).w == 84 and R._cell(rt, 2).h == 30
    assert R._parts(rt, 2).wash is None, "a wash was built at the default"
    R._assert_quiet(rt)


def _check_plan_lanes() -> None:
    rt = _client()
    roles = {1: "DAMAGER", 2: "TANK", 3: "HEALER", 4: "DAMAGER", 5: "HEALER", 6: "TANK", 7: "DAMAGER", 8: "DAMAGER", 9: "NONE"}
    plan = _plan_lua(rt, "lanes", list(range(1, 10)), roles, 3)
    got = sorted(_dump(plan))
    # tanks 2, 6 on row 0; healers 3, 5 on row 1; damage 1, 4, 7 / 8, 9 on rows 2 and 3 (no role is damage)
    assert got == sorted([(2, 0, 0), (6, 1, 0), (3, 0, 1), (5, 1, 1), (1, 0, 2), (4, 1, 2), (7, 2, 2), (8, 0, 3), (9, 1, 3)]), got
    assert [(l.text, l.row) for l in plan.labels.values()] == [("TANKS", 0), ("HEAL", 1), ("DAMAGE", 2)]
    assert plan.cols == 3 and plan.rows == 4 and plan.labelW == 40, (plan.cols, plan.rows, plan.labelW)
    empty = _plan_lua(rt, "lanes", [1, 2], {1: "DAMAGER", 2: "DAMAGER"}, 5)
    assert [(l.text, l.row) for l in empty.labels.values()] == [("DAMAGE", 0)], "an empty lane drew a label"
    strip = _plan_lua(rt, "strip", [4, 5, 6, 7], {}, 3)
    assert sorted(_dump(strip)) == [(4, 0, 0), (5, 1, 0), (6, 2, 0), (7, 0, 1)] and strip.labelW == 0
    own = rt.eval("FS.RaidLayouts.OwnFirst({1,2,3,4}, 3)")
    assert [own[k] for k in (1, 2, 3, 4)] == [3, 1, 2, 4]
    R._assert_quiet(rt)


def _check_grid_lanes() -> None:
    rt = _client(10)
    _set(rt, **{"2": "TANK", "7": "HEALER", "8": "HEALER"})
    rt.execute("FS.Config.Set('raid.arrange', 'lanes'); FS.Config.Set('raid.perRow', 4)")
    R._settle(rt)
    a = R.LOOK_A
    step_x, step_y = a["w"] + a["gx"], a["h"] + a["gy"]
    # tank row 0 holds member 2; healer row 1 holds 7, 8; damage rows 2 and 3 hold 1 3 4 5 and 6 9 10
    for i, col, row in ((2, 0, 0), (7, 0, 1), (8, 1, 1), (1, 0, 2), (5, 3, 2), (6, 0, 3), (10, 2, 3)):
        x, y = _xy(rt, i)
        assert R._close(x, 40 + col * step_x) and R._close(y, -row * step_y), (i, (x, y), (col, row))
    labels = [l for l in rt.eval("FS.raidLabels").values() if l.shown]
    assert sorted(l.text for l in labels) == ["DAMAGE", "HEAL", "TANKS"], [l.text for l in labels]
    content = rt.eval("FS.raidContent")
    assert R._close(content.w, 40 + 4 * a["w"] + 3 * a["gx"]) and R._close(content.h, 4 * a["h"] + 3 * a["gy"]), (content.w, content.h)
    # a role change out of combat re-seats the lanes
    _set(rt, **{"3": "TANK"})
    x, y = _xy(rt, 3)
    assert R._close(x, 40 + step_x) and R._close(y, 0), (x, y)
    # in combat a role change waits, the cell stays
    rt.execute("__combat=true")
    rt.execute("__members[4].role='TANK'")
    R._event(rt, "PLAYER_ROLES_ASSIGNED")
    R._settle(rt)
    x, y = _xy(rt, 4)
    assert not (R._close(x, 40 + 2 * step_x) and R._close(y, 0)), "the lane moved in combat"
    rt.execute("__combat=false")
    R._event(rt, "PLAYER_REGEN_ENABLED")
    R._settle(rt)
    x, y = _xy(rt, 4)
    assert R._close(x, 40 + 2 * step_x) and R._close(y, 0), (x, y)
    rt.execute("FS.Config.Set('raid.arrange', nil)")
    R._settle(rt)
    assert not [l for l in rt.eval("FS.raidLabels").values() if l.shown and l.text in ("TANKS", "HEAL", "DAMAGE")]
    R._assert_quiet(rt)


def _check_grid_strip() -> None:
    rt = _client(10)
    rt.execute("FS.Config.Set('raid.arrange', 'strip'); FS.Config.Set('raid.perRow', 5)")
    R._settle(rt)
    assert R._state(rt).look == "S", R._state(rt).look
    cell, parts = R._cell(rt, 6), R._parts(rt, 6)
    assert cell.w == 84 and cell.h == 16, (cell.w, cell.h)
    assert parts.strip and parts.health.shell.h == 2 and not parts.mana.shell.shown, "a strip is a name and a 2 px line"
    x, y = _xy(rt, 6)
    assert R._close(x, 0) and R._close(y, -(16 + 3)), (x, y)
    rt.execute("FS.Config.Set('bars.raid.hpH', 12)")   # the strip's line ignores the bar height
    R._settle(rt)
    assert R._parts(rt, 6).health.shell.h == 2 and R._cell(rt, 6).h == 16
    rt.execute("FS.Config.Set('raid.arrange', 'columns')")
    R._settle(rt)
    assert R._state(rt).look == "A" and R._cell(rt, 6).h == 30 + 6, (R._state(rt).look, R._cell(rt, 6).h)   # hpH 12: 20 + 12 + 2 + 2
    R._assert_quiet(rt)


def _check_me_first() -> None:
    rt = _client(10)
    rt.execute("__playerIndex=3 FS.Config.Set('raid.meFirst', true)")
    R._event(rt, "GROUP_ROSTER_UPDATE")
    R._settle(rt)
    # columns: the player's group (1: members 1..5) is first, the player on top of it
    x, y = _xy(rt, 3)
    assert R._close(x, 0) and R._close(y, -12), (x, y)
    x, y = _xy(rt, 1)
    assert R._close(y, -(12 + 30 + 3)), (x, y)
    rt.execute("FS.Config.Set('raid.arrange', 'grid'); FS.Config.Set('raid.perRow', 5)")
    R._settle(rt)
    assert _xy(rt, 3)[0] == 0 and R._close(_xy(rt, 3)[1], 0) and R._close(_xy(rt, 1)[0], 88), (_xy(rt, 3), _xy(rt, 1))
    rt.execute("FS.Config.Set('raid.meFirst', false)")
    R._settle(rt)
    assert R._close(_xy(rt, 1)[0], 0), "Me first off left the player first"
    R._assert_quiet(rt)


def _check_raid_glyph() -> None:
    rt = _client(10)
    _set(rt, **{"2": "TANK", "3": "HEALER"})
    rt.execute("FS.Config.Set('bars.raid.roleStyle', 'glyph')")
    p2, p3, p4 = R._parts(rt, 2), R._parts(rt, 3), R._parts(rt, 4)
    assert p2.glyph.shown and "role_glyph_tank" in p2.glyph.texture, p2.glyph.texture
    assert "role_glyph_heal" in p3.glyph.texture and "role_glyph_dps" in p4.glyph.texture
    assert p2.role.text == "" and p2.glyph.w == 7
    assert R._same_rgb(R._rgb(p3.glyph), P._theme_color("COLOR_HEAL")), "the glyph is not in the role colour"
    rt.execute("FS.Config.Set('bars.raid.role', false)")
    assert not p2.glyph.shown, "Role tag off left the glyph up"
    rt.execute("FS.Config.Set('bars.raid.role', true); FS.Config.Set('bars.raid.roleStyle', 'letter')")
    assert not p2.glyph.shown and p2.role.text == "T", (p2.glyph.shown, p2.role.text)
    R._assert_quiet(rt)


def _check_raid_wash() -> None:
    rt = _client(10)
    parts = R._parts(rt, 3)
    magic = P._dispel_colors()["Magic"]
    G._aura(rt, "raid3", "'Magic'")
    R._unit_event(rt, "UNIT_AURA", "raid3")
    assert R._same_rgb(R._rgb(R._ring(parts)), magic) and parts.wash is None
    rt.execute("FS.Config.Set('bars.raid.dispelLook', 'wash')")
    assert parts.wash.shown and R._same_rgb(R._rgb(parts.wash.tex), magic), "the wash did not take the colour"
    assert not R._same_rgb(R._rgb(R._ring(parts)), magic), "the border stayed lit with the wash on"
    G._aura(rt, "raid3", "")
    R._unit_event(rt, "UNIT_AURA", "raid3")
    assert not parts.wash.shown, "the wash stayed after the debuff went"
    G._aura(rt, "raid3", "'Magic'")
    R._unit_event(rt, "UNIT_AURA", "raid3")
    R._member(rt, 3, state="'dead'")
    R._unit_event(rt, "UNIT_HEALTH", "raid3")
    assert not parts.wash.shown, "a dead cell stayed washed"
    R._member(rt, 3, state="'live'")
    R._unit_event(rt, "UNIT_HEALTH", "raid3")
    assert parts.wash.shown
    rt.execute("FS.Config.Set('bars.raid.dispelEdge', false)")
    assert not parts.wash.shown, "the Debuff border switch is the master"
    rt.execute("FS.Config.Set('bars.raid.dispelEdge', true); FS.Config.Set('bars.raid.dispelLook', 'border')")
    assert not parts.wash.shown and R._same_rgb(R._rgb(R._ring(parts)), magic), "back to the border"
    # in combat the held colour stays
    rt.execute("FS.Config.Set('bars.raid.dispelLook', 'wash')")
    rt.execute("__combat=true")
    G._aura(rt, "raid3", "")
    R._unit_event(rt, "UNIT_AURA", "raid3")
    assert parts.wash.shown, "the wash went when the read was refused"
    R._assert_quiet(rt)


def _check_raid_only_removable() -> None:
    rt = _client(10)   # a Priest removes Magic and Disease
    parts = R._parts(rt, 3)
    curse = P._dispel_colors()["Curse"]
    G._aura(rt, "raid3", "'Curse'")
    R._unit_event(rt, "UNIT_AURA", "raid3")
    assert not R._same_rgb(R._rgb(R._ring(parts)), curse), "a curse a Priest cannot remove lit the border"
    rt.execute("FS.Config.Set('bars.raid.dispelMine', false)")
    assert R._same_rgb(R._rgb(R._ring(parts)), curse), "Only what I can remove off did not light the curse"
    G._aura(rt, "raid3", "'Curse','Magic'")
    R._unit_event(rt, "UNIT_AURA", "raid3")
    assert R._same_rgb(R._rgb(R._ring(parts)), P._dispel_colors()["Magic"]), "a removable debuff goes first"
    rt.execute("FS.Config.Set('bars.raid.dispelMine', true)")
    G._aura(rt, "raid3", "'Curse'")
    R._unit_event(rt, "UNIT_AURA", "raid3")
    assert not R._same_rgb(R._rgb(R._ring(parts)), curse)
    R._assert_quiet(rt)


def _check_out_of_range() -> None:
    rt = _client(10)
    R._member(rt, 4, far="true")
    rt.execute("__tick()")
    assert R._close(R._cell(rt, 4).visual.alpha, 0.4)
    rt.execute("FS.Config.Set('bars.raid.oorAlpha', 70)")
    assert R._close(R._cell(rt, 4).visual.alpha, 0.7), R._cell(rt, 4).visual.alpha
    assert R._close(R._cell(rt, 3).visual.alpha, 1.0)
    rt.execute("FS.Config.Set('bars.raid.oorAlpha', 0)")
    assert R._close(R._cell(rt, 4).visual.alpha, 0.0)
    # the preview's far member takes it too
    assert rt.eval("FS.RaidFrames.Preview.Show()") is True
    R._pv_size(rt, 10)
    assert R._close(R._pv_cell(rt, 5).visual.alpha, 0.0), R._pv_cell(rt, 5).visual.alpha
    R._assert_quiet(rt)


def _check_party_cells() -> None:
    rt = G._party()
    row = P._party1(rt)
    assert rt.eval("FS.GroupCells.OutAlpha('party')") == 0.4
    rt.execute("__role='HEALER'")
    # glyph: the role tag shows a shield, a cross or a blade in place of the letter
    rt.execute("FS.Config.Set('bars.party.roleStyle', 'glyph')")
    P._fire(row, "UNIT_AURA")
    row.events.scripts.OnEvent(row.events, "PLAYER_ROLES_ASSIGNED", row.unit)
    assert row.glyph and row.glyph.shown and "role_glyph_heal" in row.glyph.texture, row.glyph and row.glyph.texture
    assert row.roleLetter.text == "", row.roleLetter.text
    rt.execute("FS.Config.Set('bars.party.roleStyle', 'letter')")
    row.events.scripts.OnEvent(row.events, "PLAYER_ROLES_ASSIGNED", row.unit)
    assert not row.glyph.shown and row.roleLetter.text == "H", (row.glyph.shown, row.roleLetter.text)
    # wash: the box tints, the halo and the edge stay idle
    magic = P._dispel_colors()["Magic"]
    rt.execute("__debuffs={'Magic'}")
    P._fire(row, "UNIT_AURA")
    assert row.health.fsRail.halo.host.shown and not row.wash
    rt.execute("FS.Config.Set('bars.party.dispelLook', 'wash')")
    P._fire(row, "UNIT_AURA")
    assert row.wash and row.wash.shown, "the party box did not wash"
    assert not row.health.fsRail.halo.host.shown, "the halo stayed with the wash on"
    rt.execute("__debuffs={}")
    P._fire(row, "UNIT_AURA")
    assert not row.wash.shown
    rt.execute("FS.Config.Set('bars.party.dispelLook', 'border')")
    # only what I can remove
    rt.execute("__debuffs={'Curse'}")
    P._fire(row, "UNIT_AURA")
    assert not row.health.fsRail.halo.host.shown, "a curse a Priest cannot remove lit the halo"
    rt.execute("FS.Config.Set('bars.party.dispelMine', false)")
    assert row.health.fsRail.halo.host.shown, "Only what I can remove off did not light the curse"
    # out of range
    rt.execute("FS.Config.Set('bars.party.oorAlpha', 20)")
    assert rt.eval("FS.GroupCells.OutAlpha('party')") == 0.2
    P._assert_quiet(rt)


def _check_incoming() -> None:
    """Heal and shield segments: the engine gets the raw amounts (a secret too), a dead cell is emptied, the healer switch holds."""
    before = """
    __heal,__shield={},{}
    function UnitGetIncomingHeals(u) return __heal[u] end
    function UnitGetTotalAbsorbs(u) return __shield[u] end
    """
    for n, vertical in ((10, False), (20, True)):
        rt = R._client(before_load=ROLE_INFO_AFTER + before)
        R._roster(rt, n)
        inc = R._parts(rt, 2).incoming
        assert inc.heal.value == 0 and inc.shield.value == 0
        assert (inc.heal.points.BOTTOM.rp == "TOP") == vertical, "the segment does not ride the end of the fill"
        assert (inc.heal.points.LEFT.rp == "RIGHT") != vertical, "the segment does not ride the end of the fill"
        rt.execute("__heal.raid2=300 __shield.raid2=120")
        R._unit_event(rt, "UNIT_HEAL_PREDICTION", "raid2")
        assert (inc.heal.value, inc.shield.value) == (300, 120), (inc.heal.value, inc.shield.value)
        rt.execute("__heal.raid2=__secret")
        R._unit_event(rt, "UNIT_ABSORB_AMOUNT_CHANGED", "raid2")
        assert rt.eval("rawequal(FS.raidCells[2].parts.incoming.heal.value, __secret)")
        rt.execute("FS.Role={Disabled=function(k) return k=='heal.incoming' end}")
        R._unit_event(rt, "UNIT_HEAL_PREDICTION", "raid2")
        assert (inc.heal.value, inc.shield.value) == (0, 120)
        rt.execute("FS.Role=nil")
        R._member(rt, 2, state="'dead'")
        R._unit_event(rt, "UNIT_HEALTH", "raid2")
        assert (inc.heal.value, inc.shield.value) == (0, 0)
        R._assert_quiet(rt)


def main() -> int:
    cases = [
        ("defaults draw as today", _check_defaults),
        ("plan: lanes, strip and own first as numbers", _check_plan_lanes),
        ("grid: lanes by role, labels, size, role change", _check_grid_lanes),
        ("grid: strip look", _check_grid_strip),
        ("grid: me first", _check_me_first),
        ("raid cells: role glyph", _check_raid_glyph),
        ("raid cells: dispel wash", _check_raid_wash),
        ("raid cells: only what I can remove", _check_raid_only_removable),
        ("raid cells: out of range opacity", _check_out_of_range),
        ("party rows: cells settings", _check_party_cells),
        ("raid cells: incoming heals and shields", _check_incoming),
    ]
    failures = 0
    for label, fn in cases:
        try:
            fn()
            print(f"PASS  {label}")
        except Exception as exc:  # noqa: BLE001 - report every case
            failures += 1
            print(f"FAIL  {label}: {type(exc).__name__}: {exc}")
    print(f"{len(cases) - failures}/{len(cases)} raid cells checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
