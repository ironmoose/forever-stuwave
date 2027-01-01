#!/usr/bin/env python3
"""Harness for Classic, Keep and Tome: the framed themes, and what they draw that no other theme does.

  * THE CONSOLE: four corners, each the same four rings (line, lit ridge, line, dark lip), and straight runs that meet them
    with no gap and no step, so the border flows into every corner.
  * THE BUTTONS: each framed theme has its own face (Classic red, Keep oak, Tome leather); every other theme keeps the shared button ink.

    python3 tools/themeclassic-harness.py
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name: str, file: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


S = _load("themeiron_support", "themeiron_support.py")
H = _load("ironhud_support", "ironhud_support.py")
RED = (0.43, 0.035, 0.02)
RING_FILES = ("slice_cut2_border_c6.tga", "m_corner_hi.tga", "m_corner.tga", "m_frame2.tga")
CELL = 12


def file_name(e) -> str:
    return str(e["file"] or "").replace("\\", "/").rsplit("/", 1)[-1]


FRAMED = ("classic", "keep", "tome")
INKS = {"classic": RED, "keep": (0.29, 0.18, 0.10), "tome": (0.35, 0.11, 0.10)}


def near(a, b, eps=1e-3) -> bool:
    return all(abs(x - y) < eps for x, y in zip(a[:3], b[:3]))


def the_console_wears_four_rings_on_every_corner():
    for pick in FRAMED:
        _, entries = S.console_scene(pick)
        cells = [e for e in entries if e["shown"] and file_name(e) in RING_FILES and e["w"] == CELL]
        spots = {}
        for e in cells:
            spots.setdefault((round(e["l"], 3), round(e["t"], 3)), []).append(file_name(e))
        assert len(spots) == 4, (pick, "four corners", sorted(spots))
        for at, files in spots.items():
            assert sorted(files) == sorted(RING_FILES), (pick, at, files)


def every_straight_run_starts_where_its_corner_ends():
    for pick in FRAMED:
        _, entries = S.console_scene(pick)
        shown = [e for e in entries if e["shown"]]
        cells = [e for e in shown if file_name(e) in RING_FILES and e["w"] == CELL]
        runs = [e for e in shown if not e["file"] and e["layer"] == "ARTWORK" and e["sub"] == 3
                and min(e["w"], e["h"]) == 1]
        left = min(e["l"] for e in cells)
        bottom = max(e["t"] for e in cells)
        bars = sorted((e for e in runs if e["w"] > 1 and e["t"] >= bottom), key=lambda e: e["t"])
        assert len(bars) == 4, (pick, "four bottom runs", len(bars))
        right = max(e["l"] for e in cells)
        for e in bars:
            assert abs(e["l"] - (left + CELL)) < 1e-6 and abs(e["l"] + e["w"] - right) < 1e-6, (pick, "a gap at a bottom corner", e["l"], e["w"])
        assert [round(b["t"] - a["t"], 6) for a, b in zip(bars, bars[1:])] == [1, 1, 1], (pick, "the rings touch")


def each_framed_theme_has_its_own_button_face_and_the_others_keep_theirs():
    for pick in ("classic", "keep", "tome", "synth", "viking", "ice", "fire", "mini"):
        lua = S.TM.mat_world(pick)
        ink = [lua.eval(f"FS.ThemeMaterials.ButtonInk()[{i}]") for i in (1, 2, 3)]
        want = INKS[pick] if pick in INKS else [lua.eval(f"FS.Theme.COLOR_BUTTON_INK[{i}]") for i in (1, 2, 3)]
        assert near(ink, want), (pick, ink, want)


def the_game_menu_buttons_wear_the_red():
    _, entries = H.menu_scene("classic")
    faces = [e for e in entries if e["shown"] and "slice_cut2_fill" in file_name(e) and near(e["vc"], RED)]
    assert len(faces) == 10, ("ten red buttons", len(faces))
    labels = [e for e in entries if e["shown"] and e.get("text") in ("Log Out", "Exit Game")]
    assert len(labels) == 2 and all(near(e["tcolor"], (1, 0.8196, 0)) for e in labels), ("gold, not green on red", labels)


CHECKS = [the_console_wears_four_rings_on_every_corner, every_straight_run_starts_where_its_corner_ends,
          each_framed_theme_has_its_own_button_face_and_the_others_keep_theirs, the_game_menu_buttons_wear_the_red]


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except Exception as err:  # noqa: BLE001  (a harness reports every failure and carries on)
            print(f"FAIL  {fn.__name__}: {type(err).__name__} {str(err)[:500]}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
