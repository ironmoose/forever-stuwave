"""Tests for livecheck.py's pure parts and its scene table. No client, input device or capture is touched."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import livecheck as lc  # noqa: E402

LOG = '''ForeverSTUwaveDB = {
}
ForeverSTUwaveErrorLog = {
{
["message"] = "a.lua:1: bad \\"x\\" value",
["count"] = 3,
["stack"] = "one\\ntwo",
},
{
["count"] = 1,
["message"] = "b.lua:2: nil",
},
}
ForeverSTUwaveExport = {
["message"] = "not an error",
}
'''


def test_logged_errors_reads_only_the_log() -> None:
    assert lc.logged_errors(LOG) == {'a.lua:1: bad \\"x\\" value': 3, "b.lua:2: nil": 1}


def test_an_empty_log_is_not_a_missing_log() -> None:
    assert lc.logged_errors("ForeverSTUwaveErrorLog = {\n}\n") == {}
    assert lc.logged_errors("ForeverSTUwaveDB = {\n}\n") is None


def test_new_errors_reports_new_and_repeated_ones() -> None:
    assert lc.new_errors({"old": 2, "again": 1}, {"old": 2, "again": 4, "new": 1}) == ["again (x3)", "new (x1)"]


def test_changed_is_the_share_of_the_area() -> None:
    before = Image.new("RGB", (400, 400))
    after = before.copy()
    assert lc.changed(before, after) == 0
    after.paste((200, 200, 200), (0, 0, 200, 400))
    assert lc.changed(before, after) == pytest.approx(0.5, abs=0.02)


def test_changed_sees_a_dark_window_over_a_dark_room() -> None:
    before = Image.new("RGB", (400, 400), (20, 18, 16))
    after = before.copy()
    after.paste((22, 14, 34), (0, 0, 200, 400))
    assert lc.changed(before, after) == pytest.approx(0.5, abs=0.02)


def test_menu_visible_needs_the_cyan_button() -> None:
    strip = Image.new("RGB", (240, 40), (60, 40, 20))
    assert not lc.menu_visible(strip)
    strip.paste((40, 220, 240), (0, 0, 240, 2))
    assert lc.menu_visible(strip)


def test_side_by_side_skips_sheets_and_pictures_only_one_run_has(tmp_path: Path) -> None:
    old, new = tmp_path / "old", tmp_path / "new"
    for folder, names in ((old, ["a", "sheet-a"]), (new, ["a", "b", "sheet-a"])):
        folder.mkdir()
        for name in names:
            Image.new("RGB", (20, 10)).save(folder / f"{name}.png")
    assert lc.side_by_side(new, old) == 1
    assert (new / "compare-a.png").exists()


@pytest.mark.parametrize("name", lc.SCENES)
def test_scene_steps_are_known_and_on_the_client(name: str) -> None:
    spec = lc.SCENES[name]
    x, y, w, h = spec["region"]
    assert x + w <= lc.W and y + h <= lc.H
    steps = spec["open"] + spec["close"] + [s for page in spec["pages"] for s in page.split("|")[1:]]
    for step in steps:
        verb, _, value = step.partition(":")
        assert verb in ("click", "rclick", "move", "wait", "menu", "clear", "key")
        if verb in ("click", "rclick", "move"):
            px, py = (int(v) for v in value.split(","))
            assert 0 <= px < lc.W and 0 <= py < lc.H


def test_no_scene_clicks_the_shop_or_the_way_out() -> None:
    clicks = [s for spec in lc.SCENES.values() for s in spec["open"] + spec["close"]]
    assert "click:2134,1384" not in clicks
    assert not {"click:1280,848", "click:1280,892"} & set(clicks)
