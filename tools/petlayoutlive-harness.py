#!/usr/bin/env python3
"""Runs the real PetFrame.lua with PetLayout.lua headless: the pet bar layouts on the live panel and in the preview.

Boots the same strict mock world petframe-harness.py uses (real Layout, FrameHelpers, Config, FrameStyle, PetLayout,
PetFrame) and checks that:

  * Today is pixel identical: with PetLayout loaded and nothing stored, every anchor and size on the panel equals the
    world without PetLayout, and the buttons keep their one row (no arrangement is handed to the action bar);
  * every preset seats the container, status slot, cast slot, button slot and grid from PetLayout.Compute's rectangles
    (the container is the panel size at scale 1 and 0.64), shows and hides the slots it should, hands the action bar its
    columns / size / gap, hides the panel chrome for Frame: None, floats (the dock is told), and Today puts it all back;
  * Vertical builds vertical bars (and hides the rails), Pill builds the portrait chip, Pill hangs under the player
    frame; the low-HP curve drives the vertical bars and the chip's red edge too;
  * a change in combat touches no protected frame (container, button slot) and applies at PLAYER_REGEN_ENABLED;
  * the fade is alpha only: faded out of combat, full in a fight, and off by default;
  * the preview draws each layout from the same rectangles.

    python3 tools/petlayoutlive-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
ADDON = HERE.parent / "forever-stuwave"

_spec = importlib.util.spec_from_file_location("petframe_harness", HERE / "petframe-harness.py")
PF = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(PF)

# PetDock and PetActionBar stand-ins that record what PetFrame asks of them.
STUBS = """
__dock = { chrome = {}, refresh = 0 }
FS.PetDock = {
    Build = function() end, AttachLowHealth = function() end, SetPetShown = function() end,
    SetFillAlpha = function() return true end,
    SetChromeShown = function(v) __dock.chrome[#__dock.chrome + 1] = v end,
    Refresh = function() __dock.refresh = __dock.refresh + 1 end,
    NewPreviewChrome = function(panel)
        local T = FS.Theme
        return { outline = T.AddCut2Texture(panel, 'o', T.COLOR_POWER, 'BORDER'),
                 fill = T.AddCut2Texture(panel, 'f', T.COLOR_HUD_SCRIM, 'BACKGROUND', nil, 0) }
    end,
    NewPreviewPlate = function(button) return FS.Theme.AddCut2Texture(button, 'b', { 1, 1, 1, 1 }, 'BACKGROUND') end,
}
__bar = { calls = {} }
FS.PetActionBar = { Layout = function(spec) __bar.calls[#__bar.calls + 1] = spec or false return true end }
"""


def runtime(scale: float = 1.0, layout: bool = True):
    rt = LuaRuntime(unpack_returned_tuples=False)
    rt.execute(PF.MOCK)
    rt.execute(PF.HELPERS)
    rt.execute(f"UIParent:SetHeight({1440 * scale})")
    rt.execute(STUBS)
    rt.execute("CreateFrame('Frame', 'ForeverSTUwavePlayerFrame', UIParent) ForeverSTUwavePlayerFrame:SetSize(260, 90)"
               " ForeverSTUwavePlayerFrame:SetPoint('CENTER', UIParent, 'CENTER', -500, 0)")
    load = rt.eval(PF.LOAD)
    fs = rt.globals().FS
    files = ["Core/Layout.lua", "Core/FrameHelpers.lua", "Core/Config.lua", "Modules/UnitFrames/FrameStyle.lua"]
    if layout:
        files.append("Modules/Pet/PetLayout.lua")
    files.append("Modules/Pet/PetFrame.lua")
    for name in files:
        load((ADDON / name).read_text(encoding="utf-8"), f"@{name}", fs)
        if name == "Core/Config.lua":
            rt.execute("__fire('ADDON_LOADED','@Core/Config.lua')")
    rt.execute("__fire_login()")
    messages = list(rt.globals().__messages.values())
    assert not messages, messages
    rt.globals().FS.PetFrame.barSlot.secureParent = True
    return rt


def put(rt, **kv) -> None:
    PF.put(rt, **kv)


def apply(rt, preset: str) -> None:
    assert rt.eval(f"FS.PetLayout.Apply('{preset}')") is True
    rt.eval("FS.PetFrame.ApplyStyle()")


def layout(rt, preset: str, cast: bool = False):
    return rt.eval(f"FS.PetLayout.Compute(FS.PetLayout.PresetValues('{preset}'), {str(cast).lower()})")


def check_today_is_pixel_identical_with_and_without_the_layouts() -> None:
    for scale in PF.SCALES:
        with_layout = runtime(scale).eval("__snapshot()")
        without = runtime(scale, layout=False).eval("__snapshot()")
        assert with_layout == without, f"scale {scale}: the default panel moved"
    rt = runtime()
    assert not rt.eval("FS.PetFrame.IsCustom()")
    assert rt.eval("#__bar.calls") == 0, "today hands the action bar no arrangement"
    rt.eval("FS.PetFrame.ApplyStyle()")
    assert rt.eval("__snapshot()") == runtime(layout=False).eval("__snapshot()")


def check_each_preset_seats_the_slots_from_the_layouts_rectangles() -> None:
    for scale in PF.SCALES:
        for preset in ("minimal", "minikeys", "split", "vertical", "pill", "keys"):
            rt = runtime(scale)
            apply(rt, preset)
            g = layout(rt, preset, cast=False)
            pf = rt.globals().FS.PetFrame
            box = PF.bounds(rt, pf.container)
            PF.approx(box["w"], g.W * scale, f"{preset} panel width at {scale}")
            PF.approx(box["h"], g.H * scale, f"{preset} panel height at {scale}")
            st = g.status or g.vbars
            slot = PF.bounds(rt, pf.statusSlot)
            PF.approx(slot["x"], box["x"] + st.x * scale, f"{preset} status x")
            PF.approx(slot["y"], box["y"] + st.y * scale, f"{preset} status y")
            PF.approx(slot["w"], st.w * scale, f"{preset} status w")
            PF.approx(slot["h"], st.h * scale, f"{preset} status h")
            assert pf.castSlot.shown is False, f"{preset}: no cast plate"
            if g.grid:
                bar = PF.bounds(rt, pf.barSlot)
                PF.approx(bar["x"], box["x"] + g.grid.x * scale, f"{preset} grid x")
                PF.approx(bar["y"], box["y"] + g.grid.y * scale, f"{preset} grid y")
                PF.approx(bar["w"], g.grid.w * scale, f"{preset} grid w")
                PF.approx(bar["h"], g.grid.h * scale, f"{preset} grid h")
                assert pf.barSlot.shown is True
                spec = rt.eval("__bar.calls[#__bar.calls]")
                assert (spec.cols, spec.size, spec.gap) == (g.grid.cols, g.grid.btn, g.grid.gap), dict(spec)
            else:
                assert pf.barSlot.shown is False, f"{preset}: no button slot"
                assert rt.eval("__bar.calls[#__bar.calls]") is False


def check_the_chrome_the_dock_and_the_pill_seat() -> None:
    rt = runtime()
    apply(rt, "minimal")
    assert rt.eval("__dock.chrome[#__dock.chrome]") is False, "Frame: None hides the chrome"
    assert rt.eval("__dock.refresh") >= 1, "a layout that changes the shape tells the dock"
    pf = rt.globals().FS.PetFrame
    p, rel, rp, x, y = pf.container.GetPoint(pf.container)
    assert (p, rp) == ("BOTTOM", "CENTER"), (p, rp)
    PF.approx(x, -363, "the float seat's centre")
    PF.approx(y, -444, "the float seat's bottom edge")
    apply(rt, "split")
    assert rt.eval("__dock.chrome[#__dock.chrome]") is True, "a framed layout draws the chrome again"
    apply(rt, "pill")
    pf = rt.globals().FS.PetFrame
    p, rel, rp, x, y = pf.container.GetPoint(pf.container)
    assert (p, rp) == ("TOPLEFT", "BOTTOMLEFT") and rt.eval("rawequal(FS.PetFrame.container.points.TOPLEFT.rel, ForeverSTUwavePlayerFrame)"), \
        "the Pill hangs under the player frame"
    assert pf.dragHandle.mouse is False, "no drag while seated by the player frame"
    apply(rt, "today")
    assert not rt.eval("FS.PetFrame.IsCustom()")
    assert rt.eval("__snapshot()") == runtime().eval("__snapshot()"), "Today puts the panel back exactly"
    assert pf.castSlot.shown is True and pf.barSlot.shown is True
    assert rt.eval("__bar.calls[#__bar.calls]") is False, "the action bar is handed back its one row"


def check_vertical_builds_vertical_bars_and_hides_the_rails() -> None:
    rt = runtime()
    apply(rt, "vertical")
    pf = rt.globals().FS.PetFrame
    hp_shell = pf.healthBar.shell
    assert hp_shell.shown is False and pf.powerBar.shell.shown is False, "the rails are hidden"
    g = layout(rt, "vertical")
    vb = g.vbars
    # the bars come from the layout: find them as the status slot's StatusBar children
    rt.execute("""function __vbars()
        local out = {}
        for _, f in ipairs(__frames) do
            if f.kind == 'StatusBar' and f.shell and f.parent and rawequal(f.parent.parent, FS.PetFrame.statusSlot)
                and not f.fsRail then out[#out + 1] = f end
        end
        return out
    end""")
    bars = list(rt.eval("__vbars()").values())
    assert len(bars) == 3, f"vertical bars built (hp, red twin, mana): {len(bars)}"
    assert rt.eval("FS.PetFrame.nameRow.shown") is True
    # values reach the vertical bars straight from the unit reads
    rt.eval("__fire('UNIT_HEALTH', 'pet')")
    hp = [b for b in bars if b.max == 253]
    assert hp and hp[0].value == 253, "the vertical health bar is fed the unit's value"
    # the low-HP curve drives the twin and the base bar
    rt.execute("__set_hp(0.2) __fire('UNIT_HEALTH', 'pet')")
    red = [b for b in bars if b.shell.alpha == 1 and b.color and abs(b.color[1] - 1) < 1e-6 and abs(b.color[2] - 0.2314) < 1e-3]
    assert red, "the red twin shows at low health"
    base = [b for b in bars if b.color and abs(b.color[2] - 0.18) < 1e-3]
    assert base and all(b.shell.alpha == 0 for b in base), "the base bar fades at low health"
    apply(rt, "today")
    assert pf.healthBar.shell.shown is True and pf.powerBar.shell.shown is True
    assert all(b.shell.shown is False for b in bars), "back to Today the vertical bars are gone"


def check_pill_builds_the_portrait_chip_on_the_low_hp_curve() -> None:
    rt = runtime()
    apply(rt, "pill")
    g = layout(rt, "pill")
    assert g.chip is not None and g.chip.size == 18, dict(g.chip)
    rt.execute("""function __chips()
        local out = {}
        for _, f in ipairs(__frames) do
            if f.face and f.redEdge then out[#out + 1] = f end
        end
        return out
    end""")
    frames = list(rt.eval("__chips()").values())
    assert len(frames) == 1, "one portrait chip, built once"
    chip = frames[0]
    assert chip.shown is True
    rt.execute("__set_hp(0.2) __fire('UNIT_HEALTH', 'pet')")
    assert chip.redEdge.alpha == 1 and chip.edge.alpha == 0, "the chip's edge turns red at low health"
    apply(rt, "pill")
    assert len(list(rt.eval("__chips()").values())) == 1
    apply(rt, "today")
    assert chip.shown is False


def check_the_red_health_bar_pulses_when_there_is_no_frame() -> None:
    rt = runtime()
    apply(rt, "keys")
    group = rt.eval("FS.PetFrame.redHealthBar.groups and FS.PetFrame.redHealthBar.groups[1]")
    assert group is not None and group.playing is True, "Frame: None pulses the red health bar"
    PF.approx(rt.eval("FS.PetFrame.redHealthBar.groups[1].animations[1].from"), 1.0, "pulses from full")
    PF.approx(rt.eval("FS.PetFrame.redHealthBar.groups[1].animations[1].to"), 0.6, "down to the floor")
    apply(rt, "today")
    assert group.playing is False, "a framed panel leaves the pulse to the red edge"


def check_a_change_in_combat_waits_for_regen() -> None:
    rt = runtime()
    before = rt.eval("__snapshot()")
    rt.execute("__combat = true")
    assert rt.eval("FS.PetLayout.Apply('split')") is True
    rt.eval("FS.PetFrame.ApplyStyle()")
    blocked = [str(v) for v in rt.globals().__blocked.values()]
    assert not blocked, f"a protected frame was touched in combat: {blocked}"
    pf = rt.globals().FS.PetFrame
    assert PF.bounds(rt, pf.container)["w"] == 348, "the container waits"
    assert pf.barSlot.shown is True and pf.castSlot.shown is True
    rt.execute("__combat = false")
    rt.eval("__fire('PLAYER_REGEN_ENABLED')")
    g = layout(rt, "split")
    PF.approx(PF.bounds(rt, pf.container)["w"], g.W, "applied at regen")
    assert pf.castSlot.shown is False
    assert before != rt.eval("__snapshot()")


def check_the_fade_is_alpha_only_and_off_by_default() -> None:
    rt = runtime()
    rt.execute("function UnitAffectingCombat(u) return __fight == true end __fight = false")
    pf = rt.globals().FS.PetFrame
    rt.eval("FS.PetFrame.ApplyStyle()")
    assert pf.container.alpha == 1, "no fade unless asked"
    put(rt, pet_fade=True)
    PF.approx(pf.container.alpha, 0.3, "out of combat the panel is faded")
    rt.execute("__fight = true __fire('PLAYER_REGEN_DISABLED')")
    PF.approx(pf.container.alpha, 1.0, "in a fight it is full")
    rt.execute("__fight = false __fire('PLAYER_REGEN_ENABLED')")
    PF.approx(pf.container.alpha, 0.3, "faded again after the fight")
    put(rt, pet_fadeAlpha=50, alpha=80)
    PF.approx(pf.container.alpha, 0.8 * 0.5, "the faded opacity multiplies the Opacity row")
    rt.execute("__combat = true __blocked_before = #__blocked")
    rt.eval("__fire('PLAYER_REGEN_DISABLED')")
    assert not [str(v) for v in rt.globals().__blocked.values()], "alpha is legal in combat"
    rt.execute("__combat = false")


def check_vertical_seats_on_the_left_screen_edge_until_dragged() -> None:
    rt = runtime()
    apply(rt, "vertical")
    pf = rt.globals().FS.PetFrame
    p, rel, rp, x, y = pf.container.GetPoint(pf.container)
    assert (p, rp) == ("LEFT", "LEFT"), (p, rp)
    PF.approx(x, 14, "14 design px from the screen edge")
    PF.approx(y, 0, "centred on the screen")
    assert pf.dragHandle.mouse is not False, "the left seat stays draggable"
    rt.execute("ForeverSTUwaveDB = ForeverSTUwaveDB or {} ForeverSTUwaveDB.petFrame = { pos = { point = 'TOPLEFT', relativePoint = 'TOPLEFT', x = 300, y = -200 } }")
    rt.eval("FS.PetFrame.ApplyStyle()")
    p, rel, rp, x, y = pf.container.GetPoint(pf.container)
    assert (p, x, y) == ("TOPLEFT", 300, -200), "a dragged position wins over the default seat"
    apply(rt, "today")
    assert not rt.eval("FS.PetFrame.IsCustom()")


def check_the_hub_can_hide_the_pet_bar_and_the_hover_turns_a_piece_on() -> None:
    rt = runtime()
    pf = rt.globals().FS.PetFrame
    rt.eval("FS.PetFrame.ApplyStyle()")
    rt.execute("__fire('UNIT_PET', 'player')")
    assert pf.container.shown is True, "the bar shows with no hub"
    rt.execute("FS.BarLayout = { PieceMode = function(piece) return piece == 'pet' and 'hidden' or 'own' end }")
    rt.execute("__fire('UNIT_PET', 'player')")
    assert pf.container.shown is False, "a hub that hides the pet piece hides the bar"
    rt.execute("FS.BarLayout = { PieceMode = function() return 'own' end }")
    rt.execute("__fire('UNIT_PET', 'player')")
    assert pf.container.shown is True, "own shows it again"
    assert rt.eval("FS.PetLayout.Read().portrait") is False
    rt.execute("FS.FrameStyle.hover = 'pet.portrait'")
    assert rt.eval("FS.PetLayout.Read().portrait") is True, "the pointer on Portrait draws it in the preview"
    rt.execute("FS.FrameStyle.hover = nil")
    assert rt.eval("FS.PetLayout.Read().portrait") is False


def check_the_preview_draws_each_layout_from_the_same_rectangles() -> None:
    for preset in ("minimal", "minikeys", "split", "vertical", "pill", "keys", "today"):
        rt = runtime()
        rt.execute(PF.CAST_PREVIEW_STUB)
        made = rt.eval("FS.PetFrame.NewStylePreview(UIParent)")
        made.Restyle()
        assert rt.eval(f"FS.PetLayout.Apply('{preset}')")
        made.Restyle()
        g = layout(rt, preset, cast=(preset == "today"))
        PF.approx(made.frame.w, g.W, f"{preset} preview width")
        PF.approx(made.frame.h, g.H, f"{preset} preview height")
        parts = made.parts
        shown = [b for b in parts.buttons.values() if b.shown]
        assert len(shown) == (10 if g.grid else 0), f"{preset}: {len(shown)} plates"
        if g.grid:
            b2 = parts.buttons[2]
            col, row = 1 % g.grid.cols, 1 // g.grid.cols
            pt = b2.points["TOPLEFT"]
            PF.approx(pt.x, g.grid.x + col * (g.grid.btn + g.grid.gap), f"{preset} second plate x")
            PF.approx(-pt.y, g.grid.y + row * (g.grid.btn + g.grid.gap), f"{preset} second plate y")
        framed = preset in ("split", "vertical", "today")
        assert parts.outline.shown is framed, f"{preset}: the frame is {'drawn' if framed else 'left out'}"
        assert (parts.chip is not None and parts.chip.shown) is (preset == "pill")


def check_the_default_preview_is_untouched_by_the_layouts() -> None:
    rt = runtime()
    rt.execute(PF.CAST_PREVIEW_STUB)
    made = rt.eval("FS.PetFrame.NewStylePreview(UIParent)")
    made.Restyle()
    PF.approx(made.frame.w, 348, "today's preview width")
    PF.approx(made.frame.h, 68, "today's preview height")
    rt.eval("FS.PetLayout.Apply('split')")
    made.Restyle()
    rt.eval("FS.PetLayout.Apply('today')")
    made.Restyle()
    PF.approx(made.frame.w, 348, "back to today")
    assert all(b.w == 30 and b.shown for b in made.parts.buttons.values()), "plates are back to 30 and shown"


def main() -> int:
    cases = [
        ("today is pixel identical with the layouts loaded", check_today_is_pixel_identical_with_and_without_the_layouts),
        ("each preset seats the slots from the rectangles", check_each_preset_seats_the_slots_from_the_layouts_rectangles),
        ("chrome, dock and the pill's seat", check_the_chrome_the_dock_and_the_pill_seat),
        ("vertical bars replace the rails", check_vertical_builds_vertical_bars_and_hides_the_rails),
        ("the portrait chip follows the low-HP curve", check_pill_builds_the_portrait_chip_on_the_low_hp_curve),
        ("no frame: the red health bar pulses", check_the_red_health_bar_pulses_when_there_is_no_frame),
        ("a change in combat waits for regen", check_a_change_in_combat_waits_for_regen),
        ("the fade is alpha only", check_the_fade_is_alpha_only_and_off_by_default),
        ("vertical seats on the left edge until dragged", check_vertical_seats_on_the_left_screen_edge_until_dragged),
        ("the hub hides the bar; hover turns a piece on", check_the_hub_can_hide_the_pet_bar_and_the_hover_turns_a_piece_on),
        ("the preview draws each layout", check_the_preview_draws_each_layout_from_the_same_rectangles),
        ("the default preview is untouched", check_the_default_preview_is_untouched_by_the_layouts),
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
    print(f"{len(cases) - failures}/{len(cases)} petlayoutlive checks passed")
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
