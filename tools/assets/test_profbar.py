"""Tests for tools/assets/profbar: the profession skill bar's baked flipbooks (scenes, edge strips, glints, band, seam).

The generator is a package of modules (lib, scenes, edges, bake), so it is imported here instead of being copied and run alone
the way test_tga_generators.py runs the single file generators. The headless Lua side is tools/profbar-harness.py."""

import struct
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "profbar"))

import bake  # noqa: E402
import edges  # noqa: E402
import scenes  # noqa: E402
from lib import H, NF, W  # noqa: E402

TEXTURES = HERE.parent.parent / "forever-stuwave" / "Media" / "Textures"


@pytest.fixture(scope="module")
def baked() -> dict[str, bytes]:
    return bake.outputs()


def _header(data: bytes) -> tuple:
    return struct.unpack("<BBBHHBHHHHBB", data[:18])


def _px(data: bytes, w: int, x: int, y: int) -> tuple[int, int, int, int]:
    i = 18 + (y * w + x) * 4
    return data[i + 2], data[i + 1], data[i], data[i + 3]


def _luma(c) -> float:
    return (0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]) / 255


def test_the_bake_writes_twelve_profession_sheet_pairs_and_the_shared_art(baked) -> None:
    names = {Path(n).name for n in baked}
    assert len(names) == 30, sorted(names)
    for pid, *_ in bake.PROFS:
        assert f"{pid}_scene.tga" in names and f"{pid}_edge.tga" in names
    assert {"glints.tga", "band.tga", "seam.tga", "ripple.tga", "engineering_snap.tga", "engineering_splash.tga"} <= names


def test_every_sheet_is_a_power_of_two_32_bit_top_left_tga(baked) -> None:
    expect = {"scene": (1024, 256), "edge": (1024, 128), "glints": (1024, 256), "band": (32, 32), "seam": (512, 32), "snap": (1024, 512), "splash": (1024, 128), "ripple": (32, 32)}
    for name, data in baked.items():
        kind = Path(name).stem.split("_")[-1]
        w, h = expect[kind]
        assert _header(data) == (0, 0, 2, 0, 0, 0, 0, 0, w, h, 32, 0x28), name
        assert len(data) == 18 + w * h * 4, name


def test_the_committed_textures_and_manifest_are_a_fresh_bake(baked) -> None:
    for name, data in baked.items():
        assert (TEXTURES / name).read_bytes() == data, f"{name} is stale: run tools/assets/profbar/bake.py write"
    assert bake.MANIFEST.read_text(encoding="utf-8") == bake.manifest_text()


def test_a_scene_cell_is_opaque_and_its_gutter_is_clear(baked) -> None:
    for pid, *_ in bake.PROFS:
        data = baked[f"profbar/{pid}_scene.tga"]
        for f in (0, 13, 23):
            ox, oy = bake.cell_origin(f, bake.SCENE_CELL, bake.SCENE_COLS)
            assert all(_px(data, 1024, ox + x, oy + y)[3] == 255 for y in range(H) for x in (0, 220, W - 1)), (pid, f)
            assert all(_px(data, 1024, ox - 1, oy + y)[3] == 0 for y in range(H)), f"{pid} {f}: gutter"
            assert all(_px(data, 1024, ox + x, oy + H)[3] == 0 for x in range(0, W, 40)), f"{pid} {f}: gutter"


def _step(a: list, b: list) -> float:
    return sum(abs(a[i][0] - b[i][0]) + abs(a[i][1] - b[i][1]) for i in range(0, len(a), 3)) / (len(a) / 3)


@pytest.mark.parametrize("name", scenes.ORDER)
def test_the_loop_wraps_like_any_other_step(name) -> None:
    sc = scenes.BUILD[name]()
    f = {k: scenes.render(sc, k) for k in (0, 1, 22, 23)}
    seam = _step(f[23], f[0])
    steps = max(_step(f[0], f[1]), _step(f[22], f[23]))
    assert seam <= 2 * steps + 3, f"{name}: the wrap step {seam:.1f} against {steps:.1f}"


def test_the_scenes_are_calm_at_true_size() -> None:
    """Engineering's cogs were busy at 1x in the mockup: neighbouring pixels differ about as little as in the other scenes."""
    sc = scenes.BUILD["engineering"]()
    b = scenes.render(sc, 3)
    contrast = sum(abs(_luma(b[y * W + x]) - _luma(b[y * W + x + 1])) for y in range(H) for x in range(W - 1)) / (H * (W - 1))
    assert contrast < 0.10, contrast


def test_cooking_is_bright_enough_at_the_left_end_where_a_low_skill_fill_shows() -> None:
    sc = scenes.BUILD["cooking"]()
    total = n = 0
    for f in (0, 8, 16):
        b = scenes.render(sc, f)
        for y in range(H):
            for x in range(12):
                total += _luma(b[y * W + x])
                n += 1
    assert total / n > 0.2, total / n


def test_first_aid_maxed_is_not_washed_out_and_lifts_less_than_the_rest() -> None:
    gains = {p[0]: p[5] for p in bake.PROFS}
    assert gains["firstaid"] < min(g for k, g in gains.items() if k != "firstaid")
    w, h, rgb = bake.compose("firstaid", 6, W, True)
    mean = sum(rgb) / len(rgb) / 255
    assert mean < 0.75, mean


def test_edge_strips_hold_a_loop_a_skill_up_and_a_gold_burst(baked) -> None:
    for pid, key, *_ in bake.PROFS:
        data = baked[f"profbar/{pid}_edge.tga"]

        def opaque(idx):
            ox, oy = bake.cell_origin(idx, bake.EDGE_CELL, bake.EDGE_COLS)
            return sum(1 for y in range(edges.EH) for x in range(edges.EW) if _px(data, 1024, ox + x, oy + y)[3] > 0)
        assert all(opaque(f) > 40 for f in range(NF)), f"{pid}: a loop frame has no edge"
        assert all(opaque(bake.EDGE_GOLD + k) > 5 for k in range(4)), f"{pid}: the gold burst is empty early on"
        assert opaque(bake.EDGE_GOLD + 8) == 0, f"{pid}: the gold burst is still going at 1 s"
        assert all(opaque(bake.EDGE_UP + k) > 5 for k in range(3)), f"{pid}: the skill up burst is empty early on"


def test_edge_strip_effects_start_on_the_fill_edge(baked) -> None:
    """The glow line is column AX - 1 and AX - 2 (white then the accent) on a plain profession such as Alchemy."""
    data = baked["profbar/alchemy_edge.tga"]
    ox, oy = bake.cell_origin(0, bake.EDGE_CELL, bake.EDGE_COLS)
    col = [_px(data, 1024, ox + edges.AX - 1, oy + y) for y in range(edges.EH)]
    assert sum(1 for c in col if c[:3] == (255, 255, 255) and c[3] == 255) >= 14


def test_glints_are_gold_and_white_only_and_sparse(baked) -> None:
    data = baked["profbar/glints.tga"]
    for f in range(NF):
        ox, oy = bake.cell_origin(f, bake.SCENE_CELL, bake.SCENE_COLS)
        seen = {_px(data, 1024, ox + x, oy + y) for y in range(H) for x in range(W) if _px(data, 1024, ox + x, oy + y)[3] > 0}
        assert seen <= {(255, 255, 255, 255), (255, 210, 63, 255)}, seen
        assert len(seen) <= 2
    total = sum(1 for y in range(256) for x in range(1024) if _px(data, 1024, x, y)[3] > 0)
    assert 0 < total < 24 * 9 * 5, total


def test_the_band_is_a_dithered_white_sweep_centred_on_column_16(baked) -> None:
    data = baked["profbar/band.tga"]
    centre = sum(1 for y in range(18) if _px(data, 32, 16, y)[3] > 0)
    edge = sum(1 for y in range(18) if _px(data, 32, 5, y)[3] > 0)
    assert centre > edge and centre >= 12
    assert all(_px(data, 32, 0, y)[3] == 0 and _px(data, 32, 31, y)[3] == 0 for y in range(18))
    assert all(_px(data, 32, x, y)[3] == 0 for x in range(32) for y in range(18, 32))


def test_the_manifest_ids_and_names_do_not_collide() -> None:
    ids = [i for p in bake.PROFS for i in p[3]]
    assert len(ids) == len(set(ids))
    frags = [f for p in bake.PROFS for f in p[4]]
    assert len(frags) == len(set(frags))
