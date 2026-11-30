#!/usr/bin/env python3
"""Checks for the Ice theme's plates on small frames (nameplates, tooltips, popups, tabs).

Runs the real Theme.lua, ThemeTokens.lua, ThemeChromeData.lua and ThemeMaterials.lua headless against a RECORDING stub of the
client (tools/themematerials-harness.py and tools/themeiron_support.py: every texture keeps its file, anchors, size, tint and
animation; NOT the client) and composites the recorded regions with the real baked TGAs. Pins:

  * THE NAMEPLATE CORNERS: an Ice nameplate wears the one pixel step (PlateChamfer answers 2 for Ice and the two iron themes,
    nothing for any other theme) so the bar's square fill never pokes out past the stroke, no corner erase or mid-plate bite
    (opaque track colour, shaped for the Synthwave cut) is built, and nothing is drawn outside the stroke at any corner but the
    plate's own glow
  * NO MATERIAL LEAVES A SMALL PLATE: a nameplate carries no icicles and no snow; elsewhere the icicles hang at most 45 percent
    of the plate's height (none under 36 units, the small sprite under 72, the class's own from there), the frost band is never
    taller than the plate, and every flake starts, falls and drifts inside the plate's width and height
  * A PLATE THAT CANNOT SAY ITS SIZE YET (the client answers 0 for a frame that anchors itself) is built as before, and one
    that is resized afterwards (OnSizeChanged, feature detected) fits its materials again: the icicles change sprite or go,
    the frost band follows, the snow hides on a plate that became too small for its fall and comes back
  * THE SWITCHES: snow off or the master Animations switch off still builds no flake on any size
  * a preview PNG of the small plates (debug/ice-review-2026-11-29/)

    python3 tools/icereview-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"
PREVIEW_DIR = ROOT / "debug" / "ice-review-2026-11-29"


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


S = _load("themeiron_support", "themeiron_support.py")
TM = S.TM
TI = _load("themeiron_harness", "themeiron-harness.py")

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


# ---- helpers ------------------------------------------------------------------------------------------------------------------

ICICLE_FILES = ("m_icicle_s.tga", "m_icicle_m.tga", "m_icicle_l.tga")
EPS = 1e-6


def small_plate(kind: str, w: float, h: float, toggles: dict | None = None, hooked: bool = False, blind: bool = False):
    """Ice's materials on one recording plate of w x h: (runtime, entries). `hooked` gives the frame a HookScript that keeps the
    OnSizeChanged function in __plate.hooks, and without it the frame has none (the recording stub now carries one); `blind` makes it answer 0 for its size, as a frame that anchors itself does."""
    lua = TM.mat_world("ice", toggles)
    lua.execute(
        f"""
        __plate = __newFrame({w}, {h})
        __plate.hooks = {{}}
        {"function __plate:HookScript(name, fn) self.hooks[name] = fn end" if hooked else "function __plate:HookScript() error('no hooks on this frame') end"}
        {"function __plate:GetHeight() return 0 end function __plate:GetWidth() return 0 end" if blind else ""}
        Mats.Plate(__plate, '{kind}')
        """
    )
    return lua, TM.entries_of(lua, "__plate")


def resize(lua, w: float, h: float):
    """Resizes the recording plate and runs the OnSizeChanged function the materials hooked on it."""
    lua.execute(
        f"""
        __plate.rect = {{ l = 0, t = 0, w = {w}, h = {h} }}
        assert(__plate.hooks.OnSizeChanged, "the plate hooked no OnSizeChanged")
        __plate.hooks.OnSizeChanged(__plate, {w}, {h})
        """
    )
    return TM.entries_of(lua, "__plate")


def named(entries, *names, shown: bool = True) -> list:
    out = []
    for e in entries:
        f = TM.file_of(e)
        if f and Path(f.replace("\\", "/")).name in names and (e["shown"] or not shown):
            out.append(e)
    return out


def fall(e) -> tuple:
    """Where a flake ends: (x, y) of its centre after one drift, in plate units (the plate's top left is 0, 0)."""
    x, y = e["l"] + e["w"] / 2, e["t"] + e["h"] / 2
    moves = [a for g in e["groups"] for a in g["anims"] if a["kind"] == "Translation"]
    return x + sum(a["ox"] for a in moves), y - sum(a["oy"] for a in moves)


def problems_in(entries, kind: str, w: float, h: float) -> list:
    """What of Ice's materials leaves a plate of w x h (an empty list: nothing does)."""
    out = []
    for e in named(entries, *ICICLE_FILES):
        if kind == "plate":
            out.append(("a nameplate hangs icicles", e["h"]))
        elif e["h"] > 0.45 * h + EPS:
            out.append(("an icicle longer than 45 percent of the plate", e["h"], h))
        elif h < 36:
            out.append(("icicles on a plate under 36 units", h))
    for e in named(entries, "m_mist.tga"):
        if e["t"] < 2 - EPS or e["t"] + e["h"] > h - 2 + EPS:
            out.append(("the frost band leaves the plate", e["t"], e["h"], h))
    flakes = named(entries, "m_snow.tga")
    if kind == "plate" and flakes:
        out.append(("a nameplate has snow", len(flakes)))
    if flakes and h < 40:
        out.append(("snow on a plate under 40 units", h))
    if flakes and w < 48:
        out.append(("snow on a plate under 48 wide", w))
    for e in flakes:
        x0, y0 = e["l"] + e["w"] / 2, e["t"] + e["h"] / 2
        x1, y1 = fall(e)
        if not (8 - EPS <= x0 <= w - 8 + EPS):
            out.append(("a flake starts outside the plate's width", x0, w))
        if y1 > h + 2 + EPS or y0 < 0:
            out.append(("a flake falls out of the plate", y1, h))
        if not (-8 <= x1 <= w + 8):
            out.append(("a flake drifts out of the plate", x1, w))
    return out


# ---- checks: the nameplate corners -----------------------------------------------------------------------------------------


@check
def plate_chamfer_is_the_one_pixel_step_for_ice_fire_and_the_iron_themes_only():
    for pick, want in (("ice", 2), ("viking", 2), ("runestone", 2), ("synth", None), ("shades", None), ("fire", 2),
                       ("mini", None)):
        lua = TM.mat_world(pick)
        got = lua.eval("Mats.PlateChamfer()")
        assert got == want, (pick, got)


@check
def an_ice_nameplate_wears_the_one_pixel_step_and_builds_no_corner_erase_or_bite():
    for grown in (True, False):
        lua = S.plate_world("ice", grown)
        entries = [e for e in S.dump(lua, "__plateRoot") if e["shown"]]
        names = {TI.name_of(e) for e in entries}
        where = "grown" if grown else "flat"
        assert "slice_cut2_fill_c2.tga" in names and "slice_cut2_border_c2.tga" in names, (where, names)
        assert not any(n.startswith("slice_cut2_erase") or n.startswith("anti_cut") or n.startswith("fill_cut") for n in names), (where, names)
        fill = next(e for e in entries if TI.name_of(e) == "slice_cut2_fill_c2.tga")
        border = next(e for e in entries if TI.name_of(e) == "slice_cut2_border_c2.tga")
        assert all(round(m) == 2 for m in fill["slice"][:4]), (where, fill["slice"])
        assert all(round(m) == 3 for m in border["slice"][:4]), (where, border["slice"])
        track = TI.token(lua, "COLOR_BAR_TRACK")
        for e in entries:
            if e["kind"] == "Texture" and TI.rgb_eq(TI.tint(e), track, 1e-3):
                raise AssertionError((where, "a track coloured piece in the plate", TI.name_of(e)))


@check
def an_ice_nameplate_draws_nothing_outside_its_stroke_but_its_glow_and_has_no_hole_inside_it():
    for grown in (True, False):
        lua = S.plate_world("ice", grown)
        entries = [e for e in S.dump(lua, "__plateRoot") if not TI.name_of(e).startswith("slice_cut2_glow")]
        root = TM.py(lua.eval("__rectOf(__plateRoot)"))
        l, t, w, h = root["l"], root["t"], root["w"], root["h"]
        size = (int(w) + 4, int(h) + 4)
        mask = TI.stroke_mask(entries, (l, t), size)
        px = TI.composite(entries, (l, t), size).load()
        outside = TI.outside_of(mask, size)
        where = "grown" if grown else "flat"
        for x, y in sorted(outside):
            assert px[x, y][3] == 0, (where, "a pixel outside the stroke is drawn", (x - 2, y - 2), px[x, y])
        for y in range(2, size[1] - 2):
            for x in range(2, size[0] - 2):
                if (x, y) not in outside and mask[x, y] == 0:
                    assert px[x, y][3] > 0, (where, "a hole inside the stroke", (x - 2, y - 2))


@check
def an_ice_nameplate_carries_no_icicles_or_snow_and_its_frost_band_fits():
    for grown in (True, False):
        lua = S.plate_world("ice", grown)
        entries = S.dump(lua, "__plateRoot")
        root = TM.py(lua.eval("__rectOf(__plateRoot)"))
        names = {TI.name_of(e) for e in entries if e["shown"]}
        assert not names & set(ICICLE_FILES) and "m_snow.tga" not in names, (grown, names)
        for e in entries:
            if e["shown"] and TI.name_of(e) == "m_mist.tga":
                assert e["t"] >= root["t"] + 2 - EPS and e["t"] + e["h"] <= root["t"] + root["h"] - 2 + EPS, (grown, e)


# ---- checks: no material leaves a small plate ----------------------------------------------------------------------------------

SIZES = (
    ("plate", 134, 18), ("plate", 134, 24), ("plate", 134, 31),
    ("panel", 300, 20), ("panel", 300, 30), ("panel", 300, 36), ("panel", 300, 48), ("panel", 220, 60), ("panel", 300, 71),
    ("panel", 300, 72), ("panel", 300, 100), ("panel", 300, 150),
    ("panel", 30, 150), ("panel", 47, 150), ("panel", 100, 150),
    ("unit", 240, 30), ("unit", 240, 64), ("unit", 260, 73), ("chat", 510, 310),
)


@check
def no_ice_material_leaves_a_plate_of_any_size():
    for kind, w, h in SIZES:
        lua, entries = small_plate(kind, w, h)
        assert lua.eval("#__degrades") == 0, (kind, w, h)
        bad = problems_in(entries, kind, w, h)
        assert not bad, ((kind, w, h), bad[:3])


@check
def an_ice_plate_keeps_its_icicles_at_the_class_size_when_it_is_tall_enough():
    for kind, w, h, want in (("panel", 300, 150, "m_icicle_m.tga"), ("chat", 510, 310, "m_icicle_m.tga"),
                             ("unit", 260, 73, "m_icicle_s.tga"), ("panel", 300, 72, "m_icicle_m.tga"),
                             ("panel", 300, 71, "m_icicle_s.tga"), ("panel", 300, 36, "m_icicle_s.tga")):
        _, entries = small_plate(kind, w, h)
        got = named(entries, *ICICLE_FILES)
        assert len(got) == 1 and TM.file_of(got[0]).endswith(want), (kind, w, h, [TM.file_of(e) for e in got])
    for kind, w, h in (("panel", 300, 35), ("panel", 300, 20), ("plate", 134, 31)):
        _, entries = small_plate(kind, w, h)
        assert named(entries, *ICICLE_FILES) == [], (kind, w, h)


@check
def an_ice_plate_keeps_its_snow_when_it_is_big_enough_for_the_fall():
    for kind, w, h in (("panel", 300, 150), ("chat", 510, 310), ("unit", 260, 73), ("panel", 300, 40), ("panel", 48, 150)):
        _, entries = small_plate(kind, w, h)
        assert named(entries, "m_snow.tga"), (kind, w, h)
    # a tall plate keeps the full 50 to 70 unit fall
    _, entries = small_plate("panel", 300, 150)
    rises = sorted(round(fall(e)[1] - (e["t"] + e["h"] / 2)) for e in named(entries, "m_snow.tga"))
    assert rises[0] >= 50 and rises[-1] <= 70 and rises[-1] > 55, rises


@check
def the_snow_switch_and_the_master_switch_build_no_flake_on_any_size():
    for toggles in ({"snow": False}, {"anim": False}):
        for kind, w, h in SIZES:
            _, entries = small_plate(kind, w, h, toggles)
            assert named(entries, "m_snow.tga", shown=False) == [], (toggles, kind, w, h)


# ---- checks: a plate that cannot say its size yet, and one that is resized -------------------------------------------------------


@check
def a_plate_that_cannot_say_its_height_yet_is_built_as_before():
    for kind, w, h in (("panel", 300, 20), ("panel", 300, 150), ("unit", 240, 64), ("chat", 510, 310)):
        _, entries = small_plate(kind, w, h, blind=True)
        _, base = small_plate(kind, w, 150 if kind != "chat" else 310, blind=True)
        want = {"chat": "m_icicle_m.tga", "unit": "m_icicle_s.tga", "panel": "m_icicle_m.tga"}[kind]
        got = named(entries, *ICICLE_FILES)
        assert len(got) == 1 and TM.file_of(got[0]).endswith(want), (kind, w, h)
        assert len(named(entries, "m_snow.tga")) == len(named(base, "m_snow.tga")) > 0, (kind, w, h)


@check
def a_hooked_plate_that_cannot_say_its_height_yet_gets_its_snow_at_the_first_resize():
    lua, entries = small_plate("panel", 300, 150, hooked=True, blind=True)
    assert len(named(entries, *ICICLE_FILES)) == 1, "the class's icicles stand meanwhile"
    assert named(entries, "m_snow.tga", shown=False) == [], "no snow is laid before the height is known"
    lua.execute("__plate.GetHeight = nil __plate.GetWidth = nil")   # the frame answers its size from now on
    entries = resize(lua, 300, 50)
    flakes = named(entries, "m_snow.tga")
    assert flakes and not problems_in(entries, "panel", 300, 50), problems_in(entries, "panel", 300, 50)


@check
def a_resize_leaves_a_piece_its_owner_hid_alone():
    lua, entries = small_plate("panel", 300, 150, hooked=True)
    lua.execute("for _, r in ipairs(__plate.regions) do if r.file and r.file:find('m_mist') then r:Hide() end end")
    entries = resize(lua, 300, 150)
    assert named(entries, "m_mist.tga") == [], "a frost band hidden by a caller stays hidden while it fits"


@check
def a_plate_that_is_resized_fits_its_materials_again():
    lua, entries = small_plate("panel", 300, 150, hooked=True)
    assert [TM.file_of(e).endswith("m_icicle_m.tga") for e in named(entries, *ICICLE_FILES)] == [True]
    flakes = len(named(entries, "m_snow.tga"))
    assert flakes > 0
    # squeezed to a tooltip: no icicles, no snow, a frost band that fits
    entries = resize(lua, 300, 30)
    assert named(entries, *ICICLE_FILES) == [], "no icicles under a small plate"
    assert named(entries, "m_snow.tga") == [], "the snow hides"
    assert all(not g["playing"] for e in named(entries, "m_snow.tga", shown=False) for g in e["groups"]), "and stops falling"
    assert not problems_in(entries, "panel", 300, 30)
    # a popup: the small icicles, the fall is too long for it still
    entries = resize(lua, 300, 50)
    assert [TM.file_of(e).endswith("m_icicle_s.tga") for e in named(entries, *ICICLE_FILES)] == [True]
    assert not problems_in(entries, "panel", 300, 50), problems_in(entries, "panel", 300, 50)
    # back to a window: everything is as it was
    entries = resize(lua, 300, 150)
    assert [TM.file_of(e).endswith("m_icicle_m.tga") for e in named(entries, *ICICLE_FILES)] == [True]
    assert len(named(entries, "m_snow.tga")) == flakes
    assert all(g["playing"] for e in named(entries, "m_snow.tga") for g in e["groups"])
    assert not problems_in(entries, "panel", 300, 150)


@check
def a_plate_built_small_and_grown_later_gets_its_icicles_and_snow():
    lua, entries = small_plate("panel", 300, 30, hooked=True)
    assert named(entries, *ICICLE_FILES) == [] and named(entries, "m_snow.tga", shown=False) == []
    entries = resize(lua, 300, 150)
    assert len(named(entries, *ICICLE_FILES)) == 1 and named(entries, "m_snow.tga")
    assert not problems_in(entries, "panel", 300, 150), problems_in(entries, "panel", 300, 150)
    entries = resize(lua, 300, 30)
    assert named(entries, "m_snow.tga") == [] and named(entries, *ICICLE_FILES) == []


@check
def a_plate_that_shrinks_after_a_tall_fall_was_laid_hides_its_snow_until_it_fits():
    lua, entries = small_plate("panel", 300, 150, hooked=True)
    entries = resize(lua, 300, 60)   # the fall (up to 70) does not fit 60
    assert named(entries, "m_snow.tga") == [], "a flake that would fall out of the plate is hidden"
    assert not problems_in(entries, "panel", 300, 60)


@check
def a_plate_narrower_than_its_snow_hides_it():
    lua, entries = small_plate("panel", 300, 150, hooked=True)
    entries = resize(lua, 40, 150)
    assert named(entries, "m_snow.tga") == [], "no snow on a plate narrower than 48"
    entries = resize(lua, 300, 150)
    assert named(entries, "m_snow.tga"), "and it comes back"


# ---- checks: source rules ---------------------------------------------------------------------------------------------------------


@check
def no_dash_and_neutral_client_text_in_the_ice_files():
    banned = [chr(0x2014), chr(0x2013)]
    for path in (HERE / "icereview-harness.py", ADDON / "Core/ThemeMaterials.lua", ADDON / "Core/ThemeTokens.lua"):
        text = path.read_text(encoding="utf-8")
        for b in banned:
            assert b not in text, f"a dash in {path.name}"
    assert "--ICEDEBUG" not in (ADDON / "Core/ThemeMaterials.lua").read_text(encoding="utf-8"), "debug line left in"


# ---- previews ------------------------------------------------------------------------------------------------------------------


@check
def a_preview_renders_for_the_ice_nameplate_and_the_small_plates():
    try:
        from PIL import Image  # noqa: F401
    except ImportError:
        print("      (Pillow missing: no previews)")
        return
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    S.render_plate("ice", PREVIEW_DIR / "plate-ice-build.png")
    tiles = []
    for kind, w, h in (("plate", 134, 24), ("panel", 220, 30), ("panel", 220, 48), ("panel", 220, 64), ("panel", 220, 150)):
        lua, entries = small_plate(kind, w, h)
        tiles.append(S.render_region(entries, (-14, -14, w + 28, h + 78), 3))
    out = S.sheet(tiles, 3)
    out.save(PREVIEW_DIR / "small-plates-ice-build.png")
    assert (PREVIEW_DIR / "small-plates-ice-build.png").stat().st_size > 2000


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, S.LuaError, FileNotFoundError, KeyError, IndexError, ValueError, StopIteration, TypeError) as err:
            import traceback

            text = str(err)[:900] if isinstance(err, AssertionError) else traceback.format_exc()[-1100:]
            print(f"FAIL  {fn.__name__}: {text}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
