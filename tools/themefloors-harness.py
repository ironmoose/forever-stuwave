#!/usr/bin/env python3
"""Checks for the per theme floor grid: the perspective floor behind the action bars (Media/Textures/grid.tga for Synthwave,
Media/Textures/themes/<dir>/grid.tga for the other themes), baked by tools/assets/generate_grid.py and registered through
tools/assets/generate_theme_chrome.py (Core/ThemeChromeData.lua).

  * SYNTHWAVE IS TODAY'S FLOOR: the generator's default run and its --theme synth run write grid.tga byte for byte as shipped,
    and the shipped file still has the SHA-256 it had before the other floors were added (pinned below)
  * every floor the generator knows exists on disk as a valid TGA (18 byte header, image type 2, 32 bits, descriptor 0x28,
    2048 x 256, a power of two on both sides, the exact payload length), is not blank, and no two floors are the same picture
  * the manifest (ThemeChromeData.lua) lists exactly the floors the generator makes, each under its theme's own folder
  * a picked theme resolves its own floor through Theme.Tex; Synthwave and an unbaked path keep today's file; Your colors wears
    its base theme's floor; Viking (Hearth, iron and gold) answers the gold rune floor and Runestone (its own folder, the same
    chrome) answers the red one
  * every floor sits on the same horizon row (the Console's geometry does not move with the theme), the two Viking colourways
    differ in colour only (identical alpha), and Minimalist is one hairline in the Tokyo Night line colour with no floor
  * ActionBars.lua asks Theme.Tex for the texture and never names a themed file itself

    python3 tools/themefloors-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import atexit
import hashlib
import importlib.util
import os
import re
import struct
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"
TEXTURES = ADDON / "Media" / "Textures"
GENERATOR = ROOT / "tools" / "assets" / "generate_grid.py"
CHROME_GENERATOR = ROOT / "tools" / "assets" / "generate_theme_chrome.py"

spec = importlib.util.spec_from_file_location("themetokens_harness", HERE / "themetokens-harness.py")
TT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(TT)
from lupa.luajit21 import LuaError  # noqa: E402

MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
# Every theme folder that has a floor. runestone is Viking's red colourway (viking is Hearth, gold); the theme registry on main
# has not got its id yet, so it is resolved below through Tokens.ApplyChrome, which is what a picked id calls.
# neon25 / neon50 / neon75: the baked steps of Synthwave's Neon slider (Synthwave's floor faded toward the Shades floor)
THEMES = ["viking", "runestone", "classic", "keep", "tome", "shades", "ice", "fire", "mini", "neon25", "neon50", "neon75"]
PICKABLE = ["viking", "classic", "keep", "tome", "shades", "ice", "fire", "mini"]
# The SHA-256 of Media/Textures/grid.tga as shipped at main b3c5829 (2026-11-26), before any theme floor existed. A deliberate
# change to the Synthwave floor updates this line; nothing else may move it.
SYNTH_SHA256 = "66237dfc97afe7a45631bf26b1f95a2a5716612f205bea2eee3bbd6a5507064c"
HEADER = 18
W, H = 2048, 256
# The Tokyo Night line colour Minimalist's hairline wears while the palette lane has not put a token on main.
MINI_LINE = (0x56, 0x5f, 0x89)

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


def generator():
    spec = importlib.util.spec_from_file_location("generate_grid", GENERATOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def floors() -> dict:
    """{ theme: [file name, ...] } the generator promises."""
    table = generator().FLOORS
    return {theme: sorted(files) for theme, files in table.items()}


def shipped(theme: str, name: str = "grid.tga") -> Path:
    return TEXTURES / "themes" / theme / name


def decode(path: Path):
    """(width, height, bytes of BGRA rows) of a TGA, after checking the conventions every generator keeps."""
    data = path.read_bytes()
    assert data[0] == 0 and data[1] == 0 and data[2] == 2, f"{path.name}: id length, colour map and image type must be 0, 0, 2"
    width, height = struct.unpack_from("<HH", data, 12)
    assert data[16] == 32 and data[17] == 0x28, f"{path.name}: 32 bits and descriptor 0x28 (top left, 8 alpha bits)"
    assert len(data) == HEADER + width * height * 4, f"{path.name}: payload length"
    return width, height, data[HEADER:]


def planes(path: Path):
    import numpy as np
    width, height, payload = decode(path)
    return np.frombuffer(payload, dtype=np.uint8).reshape(height, width, 4)


def run_generator(*args: str) -> Path:
    out = Path(tempfile.mkdtemp(prefix="fs-grid-"))
    atexit.register(shutil.rmtree, out, ignore_errors=True)
    result = subprocess.run(
        [sys.executable, str(GENERATOR), *args], cwd=out, capture_output=True, text=True, timeout=600,
        env={**os.environ, "FS_ASSET_OUTPUT_DIR": str(out)},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return out


# ---- Synthwave ---------------------------------------------------------------------------------------------------------


@check
def synthwave_floor_is_byte_identical_to_the_shipped_file():
    disk = (TEXTURES / "grid.tga").read_bytes()
    assert hashlib.sha256(disk).hexdigest() == SYNTH_SHA256, "the shipped Synthwave floor changed"
    for args in ((), ("--theme", "synth")):
        out = run_generator(*args)
        assert (out / "grid.tga").read_bytes() == disk, f"generate_grid.py {' '.join(args)} no longer bakes the shipped bytes"
        assert [p.name for p in out.iterdir()] == ["grid.tga"], "Synthwave writes grid.tga and nothing else"


# ---- the files ---------------------------------------------------------------------------------------------------------


@check
def the_generator_knows_one_floor_for_every_theme_folder_both_viking_colourways_included():
    table = floors()
    assert sorted(table) == sorted(THEMES), sorted(table)
    for theme in THEMES:
        assert table[theme] == ["grid.tga"], (theme, table[theme])
    assert not (TEXTURES / "themes" / "viking" / "grid_gold.tga").exists(), "each colourway is its own folder now"


@check
def every_floor_exists_as_a_valid_power_of_two_tga_that_is_not_blank_and_not_a_copy():
    seen = {}
    synth = (TEXTURES / "grid.tga").read_bytes()
    for theme, names in floors().items():
        for name in names:
            path = shipped(theme, name)
            assert path.is_file(), f"{theme}/{name} is not on disk"
            width, height, payload = decode(path)
            assert (width, height) == (W, H), (theme, name, width, height)
            for side in (width, height):
                assert side > 0 and side & (side - 1) == 0, f"{theme}/{name}: {side} is not a power of two"
            assert any(payload[3::4]), f"{theme}/{name} is fully transparent"
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            assert digest not in seen, f"{theme}/{name} is the same picture as {seen[digest]}"
            assert path.read_bytes() != synth, f"{theme}/{name} is Synthwave's grid"
            seen[digest] = f"{theme}/{name}"


@check
def the_manifest_lists_exactly_the_floors_the_generator_makes():
    lua = TT.new_lua()
    lua.execute('__load("ThemeChromeData.lua", ' + "[=[" + TT.read(TT.CHROME) + "]=])")
    for theme, names in floors().items():
        got = sorted(
            f for f in lua.eval(
                f'(function() local o = {{}} for k in pairs(__FS.ThemeChrome.{theme}.files) do o[#o + 1] = k end return o end)()'
            ).values() if f.startswith("grid")
        )
        assert got == names, (theme, got, names)
        assert lua.eval(f"__FS.ThemeChrome.{theme}.dir") == theme


@check
def runestone_is_vikings_chrome_in_its_own_folder():
    lua = TT.new_lua()
    lua.execute('__load("ThemeChromeData.lua", ' + "[=[" + TT.read(TT.CHROME) + "]=])")

    def listing(theme):
        return sorted(lua.eval(
            f'(function() local o = {{}} for k in pairs(__FS.ThemeChrome.{theme}.files) do o[#o + 1] = k end return o end)()'
        ).values())

    def chrome(theme):
        # the materials (m_*) are each colourway's own: the stone speckle is Runestone's alone
        return [f for f in listing(theme) if not f.startswith("m_")]
    assert chrome("runestone") == chrome("viking")
    assert set(listing("viking")) < set(listing("runestone")) and "m_speckle.tga" in listing("runestone")
    for field in ("shape", "cast", "barFill"):
        assert lua.eval(f"__FS.ThemeChrome.runestone.{field}") == lua.eval(f"__FS.ThemeChrome.viking.{field}"), field
    assert lua.eval("__FS.ThemeChrome.runestone.dir") == "runestone"


@check
def the_chrome_generator_bakes_the_floors_so_the_manifest_is_never_hand_written():
    text = CHROME_GENERATOR.read_text(encoding="utf-8")
    assert "generate_grid" in text and "FLOORS" in text, "generate_theme_chrome.py must take the floors from generate_grid.py"
    assert "grid" not in TT.read(TT.CHROME).split("FS.ThemeChrome")[0], "ThemeChromeData.lua stays generated"


# ---- resolving ---------------------------------------------------------------------------------------------------------


def chrome_world(theme: str):
    """A client whose chrome was swapped to `theme` by the call a pick makes (Tokens.ApplyChrome), whatever id is saved."""
    lua = TT.world(TT.profile("{}"))
    lua.globals().media = MEDIA
    lua.globals().theme = theme
    lua.execute("Tokens.ApplyChrome(theme)")
    return lua


@check
def a_picked_theme_resolves_its_own_floor_through_theme_tex():
    for theme in PICKABLE:
        lua = TT.world(TT.profile('{ ["theme.id"] = "%s" }' % theme))
        lua.globals().media = MEDIA
        lua.globals().theme = theme
        lua.execute(
            """
            eq(Theme.Tex(media .. "grid.tga"), media .. "themes\\\\" .. theme .. "\\\\grid.tga", theme .. " floor")
            eq(Theme.Tex(media .. "slice_cut2_fill.tga") ~= media .. "grid.tga", true)
            """
        )
    for theme in THEMES:
        lua = chrome_world(theme)
        lua.execute(
            """
            eq(Theme.Tex(media .. "grid.tga"), media .. "themes\\\\" .. theme .. "\\\\grid.tga", theme .. " floor by chrome")
            """
        )


@check
def synthwave_and_an_unbaked_path_keep_todays_file():
    lua = TT.world(TT.profile('{ ["theme.id"] = "synth" }'))
    lua.globals().media = MEDIA
    lua.execute(
        """
        eq(Theme.texMap, nil)
        eq(Theme.Tex(media .. "grid.tga"), media .. "grid.tga")
        eq(Theme.Tex("Interface\\\\Elsewhere\\\\grid.tga"), "Interface\\\\Elsewhere\\\\grid.tga")
        """
    )
    lua = TT.world(TT.profile('{ ["theme.id"] = "fire" }'))
    lua.globals().media = MEDIA
    lua.execute('eq(Theme.Tex("Interface\\\\Elsewhere\\\\grid.tga"), "Interface\\\\Elsewhere\\\\grid.tga")')


@check
def your_colors_wears_the_floor_of_its_base_theme():
    lua = TT.world(TT.profile('{ ["theme.id"] = "custom", ["theme.base"] = "ice", ["theme.accent"] = "#ff0000" }'))
    lua.globals().media = MEDIA
    lua.execute('eq(Theme.Tex(media .. "grid.tga"), media .. "themes\\\\ice\\\\grid.tga")')
    lua = TT.world(TT.profile('{ ["theme.id"] = "custom", ["theme.base"] = "synth", ["theme.accent"] = "#ff0000" }'))
    lua.globals().media = MEDIA
    lua.execute('eq(Theme.Tex(media .. "grid.tga"), media .. "grid.tga")')


@check
def every_resolved_floor_path_is_a_file_on_disk():
    for theme in THEMES:
        path = chrome_world(theme).eval('Theme.Tex(media .. "grid.tga")')
        rel = path[len(MEDIA):].replace("\\", "/")
        assert rel == f"themes/{theme}/grid.tga", (theme, rel)
        assert (TEXTURES / rel).is_file(), (theme, rel)


@check
def viking_answers_the_gold_rune_floor_and_runestone_the_red_one():
    import numpy as np
    red, gold = planes(shipped("runestone")), planes(shipped("viking"))
    assert np.array_equal(red[..., 3], gold[..., 3]), "the two colourways are the same geometry: identical alpha"
    assert not np.array_equal(red[..., :3], gold[..., :3])

    def hue(a):
        # the lit pixels only (runes, horizon): the stone under them is grey in both
        lit = a[..., 2] > 100
        b, g, r = (a[..., i][lit].astype(float) for i in range(3))
        return float(np.mean(g / r)), float(np.mean(r)), float(np.mean(b)), int(lit.sum())
    red_gr, red_r, red_b, red_n = hue(red)
    gold_gr, gold_r, gold_b, gold_n = hue(gold)
    assert red_n > 1000 and gold_n > 1000, (red_n, gold_n)
    assert red_gr < 0.5 and red_r > red_b + 60, ("red floor", red_gr, red_r, red_b)
    assert gold_gr > 0.7 and gold_r > gold_b + 60, ("gold floor", gold_gr, gold_r, gold_b)


# ---- the pictures ------------------------------------------------------------------------------------------------------


def horizon_row(a) -> float:
    """The mean of the first run of rows that are solid across the whole width: the horizon core every floor draws. Only the
    topmost run counts: a floor of knotwork can have a strand running the full width further down, which is no horizon."""
    import numpy as np
    solid = np.nonzero(a[..., 3].min(axis=1) > 250)[0]
    assert len(solid), "no row is solid across the width"
    run = [int(solid[0])]
    for row in solid[1:]:
        if row != run[-1] + 1:
            break
        run.append(int(row))
    return float(np.mean(run))


@check
def every_floor_sits_on_the_same_horizon_row_as_synthwave():
    synth = horizon_row(planes(TEXTURES / "grid.tga"))
    for theme, names in floors().items():
        for name in names:
            got = horizon_row(planes(shipped(theme, name)))
            assert abs(got - synth) <= 1.5, (theme, name, got, synth)


@check
def minimalist_is_one_hairline_in_the_tokyo_night_line_colour_with_no_floor():
    import numpy as np
    a = planes(shipped("mini"))
    rows = a[..., 3].max(axis=1)
    strong = np.nonzero(rows >= 64)[0]
    assert 1 <= len(strong) <= 3, f"a hairline is 1 to 3 rows, found {len(strong)}: {rows[rows > 0].tolist()}"
    assert int(rows[rows > 0].size) - len(strong) <= 1 and rows[(rows > 0) & (rows < 64)].max(initial=0) <= 16, "at most one faint edge row"
    horizon = round(horizon_row(planes(TEXTURES / "grid.tga")))
    lit = np.nonzero(rows)[0]
    assert lit.min() >= horizon - 2 and lit.max() <= horizon + 2, (lit.tolist(), horizon)
    middle = a[:, W // 2]
    peak = middle[np.argmax(middle[:, 3])]
    assert int(peak[3]) == 255, f"the hairline reaches full opacity, got {int(peak[3])}"
    assert (int(peak[2]), int(peak[1]), int(peak[0])) == MINI_LINE, tuple(int(v) for v in peak[:3])
    assert not rows[: horizon - 2].any() and not rows[horizon + 3:].any(), "no wash, no floor"
    assert np.all(a[:, 0] == a[:, W - 1]), "the hairline runs the full width"


@check
def the_rune_floor_has_runes_and_the_other_floors_have_their_own_texture():
    import numpy as np
    synth = planes(TEXTURES / "grid.tga")
    for theme, names in floors().items():
        if theme == "mini":
            continue
        for name in names:
            a = planes(shipped(theme, name))
            below = a[int(H * 0.45):]
            assert (below[..., 3] > 0).mean() > 0.5, f"{theme}/{name}: a floor, not a line"
            assert not np.array_equal(a, synth)


# ---- ActionBars --------------------------------------------------------------------------------------------------------


@check
def actionbars_asks_theme_tex_for_the_grid_and_never_names_a_themed_file():
    text = (ADDON / "Modules/ActionBars/ActionBars.lua").read_text(encoding="utf-8")
    start = text.index("local function EnsureGrid()")
    body = text[start:text.index("-- Assembly", start)]
    assert "Theme.Tex" in body, "EnsureGrid takes its texture through Theme.Tex"
    assert not re.search(r'SetTexture\(\s*"[^"]*grid\.tga"', body), "no bare grid.tga path handed to SetTexture"
    assert not re.search(r'themes[\\/]', body), "ActionBars does not know where a theme keeps its files"


@check
def no_em_or_en_dash_in_the_files_this_lane_wrote():
    dashes = (chr(0x2014), chr(0x2013))
    for path in (GENERATOR, CHROME_GENERATOR, Path(__file__), ADDON / "Modules/ActionBars/ActionBars.lua"):
        text = path.read_text(encoding="utf-8")
        assert not any(d in text for d in dashes), path.name


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, LuaError, ImportError, AttributeError, KeyError, OSError) as err:
            print(f"FAIL  {fn.__name__}: {str(err)[:900]}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
