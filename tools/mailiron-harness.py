#!/usr/bin/env python3
"""Checks for the mail window (Modules/Skins/Mail.lua) under every picked theme: the iron ones (Viking, Runestone) and the rest.

Runs the real Theme.lua, ThemeChromeData.lua, ThemeTokens.lua, ThemeMaterials.lua, HeldArt.lua, ButtonSkins.lua,
PanelSkins.lua and Mail.lua headless in .toc order against the mailskin harness' mock client (tools/mailiron_support.py: every
texture and label keeps its file, tint, rect, slice margin and text; NOT the client), fires ADDON_LOADED so the theme pick is
applied, then lets the skins that waited on the module switch build, the way the client does. Pins:

  * SYNTHWAVE IS UNTOUCHED: the inbox, the open letter (plain and with a sale receipt), the send form and the hover, pressed and
    disabled states hash to what they drew before the theme work (every region, hidden ones too, with its file, tint, rect,
    margin and text), and the open letter again at 1.0 pixels a unit
  * EVERY PICKED THEME FOLLOWS ITS TOKENS: under Shades, Ice, Fire and Minimalist (cut and square) the window fill is the plate
    colour, the header band, rows, wells and text are mixes of the theme's own tokens, the lit tab and the unread LEDs wear its
    health colour, the accent is its accent, and no Synthwave purple, pink, cyan or lavender ink is left on any region; Fire's
    hint line, which sits over the heat at the foot of the plate, is lifted
  * THE WINDOWS: under Viking and Runestone the inbox, the open letter and the send form wear the iron plate (nine sliced fill,
    stepped stroke in the iron line colour one texel wider than the fill, the inner frame line, the corner pieces, no glow)
  * SEATED: the header, the rows, the pager, the keys, the wells, the letter and the send form sit inside the inner frame line
    (4 physical pixels in) at 0.78, 1 and 1.2 pixels a unit; only the tether from the selected card to the letter crosses it
  * THE PIECES: every ring, fill and chip is a baked stepped plate of the iron theme (no Synthwave neon cut art), nine sliced at
    the margins the bake needs (fill: its step; stroke: one more), the lit tab and the unread LEDs wear the rune glow, and no
    Synthwave purple, pink or cyan ink is left on any region
  * THE CLOSE X: the one every other iron window wears, seated level with the switch and clear of the frame line
  * a preview PNG of the inbox, the open letter and the send form per theme (debug/iron-mail-2026-11-28/)

    python3 tools/mailiron-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PREVIEW_DIR = ROOT / "debug" / "iron-mail-2026-11-28"


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


S = _load("mailiron_support", "mailiron_support.py")

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


IRON = ("viking", "runestone", "classic", "keep", "tome")
KINDS = ("inbox", "letter", "send")
EPS = 0.002

# The picked themes other than the iron ones, with the toggles that make Minimalist's square variant.
PICKED = {
    "shades": ("shades", {}), "ice": ("ice", {}), "fire": ("fire", {}), "mini": ("mini", {}), "minisq": ("mini", {"square": True}),
}
# What Synthwave's mail windows draw (mailiron_support.scene_sha of the recorded scene).
PINS = {
    "synth": {
        "inbox": "3d8179b4dcd3c0addb34481a9716a6f9b7f77c306ea3a5da40a57cb71ab390a6",
        "letter": "74031e9d844d228f0d3f53d4403218bbbbad8bc8845490b9982903f8bd898f30",
        "send": "457cda7d0b852c900eb9dfd286549e7488af94fb9520bd6cf8af89633a9516b8",
        "receipt": "d26efd508ac5e80d7d3a6282a5d25db641bb6c91fd604e7a6dcede02df239e82",
        "states": "cfbe82044ef2e89159daca6d0c82b48fa30db4b54a9bac4949160bba250c2999",
    },
}
SYNTH_LETTER_AT_1 = "3ace5f5eaf58b14975b39a1b6f2cf9992d1701177c98dd78472dd4823a7cc9ca"

# The mail-only inks Synthwave draws (Mail.lua's palette literals, #07030e ... #5c5480): none may survive on an iron window.
SYNTH_INKS = {
    "ink": (0.027, 0.012, 0.055), "panel": (0.071, 0.039, 0.133), "head": (0.102, 0.051, 0.173), "sel": (0.110, 0.063, 0.188),
    "pinkFill": (0.165, 0.059, 0.180), "cyanFill": (0.051, 0.165, 0.200), "well": (0.039, 0.024, 0.078),
    "wellLine": (0.165, 0.094, 0.275), "ledOff": (0.227, 0.165, 0.353), "read": (0.784, 0.753, 0.878),
    "text": (0.914, 0.886, 1.0), "hint": (0.361, 0.329, 0.502),
}


# ---- helpers ---------------------------------------------------------------------------------------------------------------

_CACHE: dict = {}


def scene(pick: str, kind: str, ppu: float | None = None, toggles: dict | None = None):
    key = (pick, kind, ppu, tuple(sorted((toggles or {}).items())))
    if key not in _CACHE:
        _CACHE[key] = S.scene(pick, kind, toggles, ppu)
    return _CACHE[key]


def token(rt, name: str) -> list:
    return [float(v) for v in S.lua(rt, f"local c = FS.Theme.{name} return {{ c[1], c[2], c[3] }}")]


def glow(rt) -> list:
    return [float(v) for v in S.lua(rt, "local r = FS.ThemeMaterials.RUNES[FS.Theme.materialsId] return { r.glow[1], r.glow[2], r.glow[3] }")]


def inset_px(rt) -> float:
    return float(S.lua(rt, "return FS.ThemeMaterials.IRON_INSET_PX"))


def same(a, b, eps: float = EPS) -> bool:
    return a is not None and b is not None and all(abs(float(x) - float(y)) <= eps for x, y in zip(a, b))


def live(entries: list) -> list:
    """Regions the player can see: shown, not faded out, with an area (the stock widgets' held art is hidden or zero sized)."""
    out = []
    for e in entries:
        if not e["shown"] or e["alpha"] <= 0 or e["r"] <= e["l"] or e["b"] <= e["t"]:
            continue
        if e["kind"] == "FontString" and not e.get("text"):
            continue
        out.append(e)
    return out


def file_of(e: dict) -> str:
    return (e.get("file") or "").replace("\\", "/").split("/")[-1]


def folder_of(e: dict) -> str:
    parts = (e.get("file") or "").replace("\\", "/").split("/")
    return parts[-2] if len(parts) > 1 else ""


def is_halo_off(e: dict) -> bool:
    """The plate's glow strip is built but tinted fully transparent (the iron plates draw no glow)."""
    c = e.get("vc") or e.get("color") or [0, 0, 0, 0]
    return len(c) >= 4 and c[3] == 0


def windows(entries: list) -> dict:
    """The rect of each mail window: the iron plate's fill (the one cut2 fill at the window's own margin 6)."""
    out = {}
    for e in entries:
        if e["kind"] == "Texture" and e["owner"] in ("MailFrame", "OpenMailFrame") and file_of(e) == "slice_cut2_fill.tga":
            # the largest one: Fire also cuts its heat into the plate's corner with a few units of the same shape
            rect = (e["l"], e["t"], e["r"], e["b"])
            old = out.get(e["owner"])
            if not old or (rect[2] - rect[0]) * (rect[3] - rect[1]) > (old[2] - old[0]) * (old[3] - old[1]):
                out[e["owner"]] = rect
    return out


def colours(entries: list):
    """(entry, rgb) of every tint a live region carries: its colour texture, vertex colour and text colour."""
    for e in live(entries):
        for k in ("color", "vc", "tcolor"):
            c = e.get(k)
            if c and len(c) >= 3 and (len(c) < 4 or c[3] > 0):
                yield e, c[:3]


# ---- every other theme is untouched ---------------------------------------------------------------------------------------------

@check
def synthwave_draws_what_it_drew_before():
    bad = []
    for kind, want in PINS["synth"].items():
        entries, _ = S.scene("synth", kind, {})
        got = S.scene_sha(entries)
        if got != want:
            bad.append(f"synth/{kind}: {got[:12]} != {want[:12]}")
    entries, _ = S.scene("synth", "letter", {}, 1.0)
    if S.scene_sha(entries) != SYNTH_LETTER_AT_1:
        bad.append("synth/letter at 1.0 pixels a unit")
    assert not bad, "Synthwave's mail window changed: " + "; ".join(bad)


def mix(a, b, t):
    return [x + (y - x) * t for x, y in zip(a, b)]


@check
def picked_themes_follow_their_tokens():
    white = [1.0, 1.0, 1.0]
    for name, (pick, toggles) in PICKED.items():
        for kind in KINDS:
            entries, rt = scene(pick, kind, None, toggles)
            bg, line = token(rt, "COLOR_BG"), token(rt, "COLOR_BORDER")
            track, acc, muted = token(rt, "COLOR_BAR_TRACK"), token(rt, "COLOR_MENU_TEXT"), token(rt, "COLOR_MUTED")
            health = token(rt, "COLOR_HEALTH")
            wins = windows(entries)
            for owner, rect in wins.items():
                fill = [e for e in entries if e["owner"] == owner and file_of(e) == "slice_cut2_fill.tga" and (e["l"], e["t"], e["r"], e["b"]) == rect][0]
                assert same(fill["vc"], bg), f"{name}/{kind}/{owner}: window fill {fill['vc']} is not the plate {bg}"
            if kind != "send":
                band = [e for e in live(entries) if e["owner"] == "MailFrame" and e["kind"] == "Texture" and not e.get("file")
                        and e["r"] - e["l"] > 300 and e["b"] - e["t"] > 20]
                assert band and same(band[0]["color"], mix(bg, line, 0.10)), f"{name}/{kind}: header band is not the plate toward the line"
            if kind == "inbox":
                rows = [e for e in live(entries) if e["kind"] == "Texture" and "fill" in file_of(e) and e["owner"] == ""
                        and 380 < e["r"] - e["l"] < 420 and 60 < e["b"] - e["t"] < 80]
                assert len(rows) == 4, f"{name}: {len(rows)} letter card fills"
                assert sum(1 for e in rows if same(e.get("vc"), track) or same(e.get("vc"), mix(track, line, 0.16))) == 4, \
                    f"{name}: the cards are not the track colour {track}: {[e.get('vc') for e in rows]}"
                leds = [e for e in live(entries) if e["kind"] == "Texture" and not e.get("file") and round(e["r"] - e["l"]) == 8 and round(e["b"] - e["t"]) == 8]
                lit = [e for e in leds if same(e.get("color"), health)]
                assert len(lit) == 2, f"{name}: {len(lit)} unread LEDs wear the health colour of {len(leds)}"
                env = [e for e in live(entries) if e["kind"] == "Texture" and not e.get("file") and e["owner"] == "MailFrame" and same(e.get("color"), acc)
                       and e["t"] < wins["MailFrame"][1] + 48]
                assert env, f"{name}: the envelope is not the accent"
            if kind == "letter":
                hint = [e for e in live(entries) if e["kind"] == "FontString" and (e.get("text") or "").startswith("click another letter")]
                assert hint, f"{name}: no hint line"
                dim = mix(muted, bg, 0.5)
                lifted = mix(muted, white, 0.4)
                want = lifted if name == "fire" else dim
                assert same(hint[0]["tcolor"], want, 0.01), f"{name}: hint {hint[0]['tcolor']} is not {want}"


# ---- the windows ------------------------------------------------------------------------------------------------------------------

@check
def iron_windows_wear_the_plate():
    for pick in IRON:
        for kind in KINDS:
            entries, rt = scene(pick, kind)
            line = token(rt, "COLOR_BORDER")
            wins = windows(entries)
            want = ("MailFrame",) if kind in ("inbox", "send") else ("MailFrame", "OpenMailFrame")
            assert all(w in wins for w in want), f"{pick}/{kind}: windows {sorted(wins)}"
            for owner in want:
                rect = wins[owner]
                mine = [e for e in entries if e["kind"] == "Texture" and e["owner"] == owner and e["shown"]]

                def piece(name):
                    hit = [e for e in mine if file_of(e) == name and (e["l"], e["t"], e["r"], e["b"]) == rect]
                    assert hit, f"{pick}/{kind}/{owner}: no {name} over the window"
                    return hit[0]

                fill = piece("slice_cut2_fill.tga")
                stroke = piece("slice_cut2_border_c6.tga")
                assert fill["slice"] == 6 and stroke["slice"] == 7, f"{pick}/{owner}: margins {fill['slice']} / {stroke['slice']}"
                assert same(stroke["vc"], line), f"{pick}/{owner}: stroke {stroke['vc']} is not the iron line {line}"
                piece("m_frame2.tga")
                piece("m_corner.tga")
                piece("m_corner_hi.tga")
                for halo in (e for e in mine if file_of(e) == "slice_cut2_glow.tga"):
                    assert is_halo_off(halo), f"{pick}/{owner}: a glow is drawn"
                assert folder_of(fill) == pick, f"{pick}/{owner}: fill from {folder_of(fill)}"


@check
def iron_content_sits_inside_the_frame_line():
    plate = {"slice_cut2_fill.tga", "slice_cut2_glow.tga", "slice_cut2_border_c6.tga", "m_frame2.tga", "m_corner.tga", "m_corner_hi.tga",
             "m_speckle.tga"}
    for pick in IRON:
        for ppu in (0.78, 1.0, 1.2):
            for kind in KINDS:
                entries, rt = scene(pick, kind, ppu)
                inset = inset_px(rt)
                wins = windows(entries)
                for e in live(entries):
                    if file_of(e) in plate and e["owner"] in wins:
                        continue
                    if e["kind"] == "Texture" and e["layer"] == "OVERLAY" and e["sub"] == 5 and e["owner"] == "MailFrame":
                        continue  # the tether from the selected card to the letter crosses both frames on purpose
                    cx, cy = (e["l"] + e["r"]) / 2, (e["t"] + e["b"]) / 2
                    home = [r for r in wins.values() if r[0] <= cx <= r[2] and r[1] <= cy <= r[3]]
                    what = f"{pick}/{kind}@{ppu}: {e['kind']} {e['owner'] or '-'} {file_of(e) or e.get('text')} {e['l']:.0f},{e['t']:.0f},{e['r']:.0f},{e['b']:.0f}"
                    assert home, f"{what} floats outside every window"
                    l, t, r, b = home[0]
                    assert e["l"] >= l + inset - 0.01 and e["t"] >= t + inset - 0.01, f"{what} reaches the frame line"
                    assert e["r"] <= r - inset + 0.01 and e["b"] <= b - inset + 0.01, f"{what} reaches the frame line"


# ---- the pieces ---------------------------------------------------------------------------------------------------------------------

@check
def iron_pieces_are_baked_steps_nine_sliced_at_their_margin():
    for pick in IRON:
        for kind in KINDS:
            entries, _ = scene(pick, kind)
            for e in live(entries):
                if e["kind"] != "Texture" or not e.get("slice"):
                    continue
                name = file_of(e)
                what = f"{pick}/{kind}: {e['owner'] or '-'} {name}"
                if e["owner"] == "MailFrameCloseButton":
                    continue  # the shared close X (ButtonSkins) draws its own face and outline
                if name == "slice_cut2_glow.tga" and is_halo_off(e):
                    continue  # the window's glow strip, built and tinted fully transparent
                if name.startswith("m_"):
                    continue  # the plate's frame line and corner pieces (the themeiron harness pins their margins)
                assert folder_of(e) == pick, f"{what} is not from the {pick} bake ({folder_of(e)})"
                assert "outline" not in name, f"{what} is the Synthwave outline"
                m = re.match(r"slice_cut2_(fill|border)(?:_c(\d+))?\.tga$", name)
                assert m, f"{what} is not a stepped plate"
                step = int(m.group(2) or 6)
                want = step if m.group(1) == "fill" else step + 1
                assert e["slice"] == want, f"{what} sliced at {e['slice']}, the bake needs {want}"


@check
def iron_lit_state_wears_the_rune_glow():
    for pick in IRON:
        entries, rt = scene(pick, "inbox")
        rune = glow(rt)
        health = token(rt, "COLOR_HEALTH")
        win = windows(entries)["MailFrame"]
        # the lit tab: the one switch ring in the rune glow, opaque, up in the header band
        rings = [e for e in live(entries) if file_of(e) == "slice_cut2_border_c2.tga" and same(e.get("vc"), rune) and e["vc"][3] >= 0.99]
        assert len(rings) == 1, f"{pick}: {len(rings)} lit rings"
        assert win[1] < rings[0]["t"] < win[1] + 48, f"{pick}: the lit ring is not on the tab"
        # the unread LEDs: 8 x 8 squares, the rune glow (the two unread letters), never the health colour
        leds = [e for e in live(entries) if e["kind"] == "Texture" and not e.get("file") and round(e["r"] - e["l"]) == 8 and round(e["b"] - e["t"]) == 8]
        lit = [e for e in leds if same(e.get("color"), rune)]
        assert len(lit) == 2, f"{pick}: {len(lit)} lit LEDs of {len(leds)}"
        assert not any(same(e.get("color"), health) for e in leds), f"{pick}: a LED wears the health colour"


@check
def picked_windows_keep_no_synthwave_ink():
    _, rts = S.scene("synth", "inbox")
    neon = {"pink": token(rts, "COLOR_HEALTH"), "cyan": token(rts, "COLOR_POWER"), "violet": token(rts, "COLOR_BORDER"), **SYNTH_INKS}
    picks = [(p, p, None) for p in IRON] + [(n, pick, tog) for n, (pick, tog) in PICKED.items()]
    for name, pick, toggles in picks:
        for kind in KINDS + ("receipt", "states"):
            entries, _ = scene(pick, kind, None, toggles)
            for e, rgb in colours(entries):
                if pick in IRON and e["owner"] == "MailFrameCloseButton":
                    continue  # the shared iron close X's face is ButtonSkins' ink (Theme.COLOR_BUTTON_INK) in every theme
                for ink_name, ink in neon.items():
                    assert not same(rgb, ink), f"{name}/{kind}: {e['owner'] or '-'} {file_of(e) or e.get('text') or e['kind']} wears Synthwave {ink_name}"


# ---- the close X --------------------------------------------------------------------------------------------------------------------

@check
def iron_close_x_is_the_shared_iron_x_level_with_the_switch():
    for pick in IRON:
        for ppu in (0.78, 1.0, 1.2):
            entries, rt = scene(pick, "inbox", ppu)
            win = windows(entries)["MailFrame"]
            inset = inset_px(rt)
            line, rune = token(rt, "COLOR_BORDER"), glow(rt)
            mine = [e for e in live(entries) if e["owner"] == "MailFrameCloseButton" and e["kind"] == "Texture"]
            assert mine, f"{pick}@{ppu}: no close button drawn"
            if pick in ("classic", "keep", "tome"):   # the baked button face stands in for the ring and the fill
                assert [file_of(e) for e in mine if "m_button" in file_of(e)], f"{pick}@{ppu}: no button face"
                continue
            ring = [e for e in mine if "outline" in file_of(e)]
            assert len(ring) == 1 and same(ring[0]["vc"], line, 0.01), f"{pick}@{ppu}: close ring {ring}"
            r = ring[0]
            assert r["r"] <= win[2] - inset + 0.01 and r["t"] >= win[1] + inset - 0.01, f"{pick}@{ppu}: the X reaches the frame line"
            glyph = [e for e in mine if not e.get("file") and e["r"] - e["l"] <= 2]
            assert glyph and all(same(g.get("color"), rune) for g in glyph), f"{pick}@{ppu}: the X glyph is not the rune glow"
            tabs = [e for e in live(entries) if file_of(e) == "slice_cut2_border_c2.tga" and e["r"] - e["l"] > 60 and e["t"] < win[1] + 48]
            assert tabs, f"{pick}@{ppu}: no tab"
            band_top, band_bottom = win[1] + inset, win[1] + 48
            assert band_top <= r["t"] and r["b"] <= band_bottom, f"{pick}@{ppu}: the X leaves the header band"
            if ppu == 1.2:  # the mockup's scale, where the 14 unit plate is 18 pixels: centred on the switch
                level = (tabs[0]["t"] + tabs[0]["b"]) / 2 - (r["t"] + r["b"]) / 2
                assert abs(level) <= 0.5, f"{pick}@{ppu}: the X is {level:.1f} px off the switch"
            band = [e for e in live(entries) if e["owner"] == "MailFrame" and e["kind"] == "Texture" and not e.get("file")
                    and abs(e["t"] - (win[1] + 5)) < 1 and e["r"] - e["l"] > 300]
            assert band and abs(band[0]["r"] - r["r"]) <= 1.01, f"{pick}@{ppu}: the X is not flush with the header band"


# ---- previews -------------------------------------------------------------------------------------------------------------------------

@check
def previews_are_written():
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("      (Pillow missing: no previews)")
        return
    picks = [("synth", "synth", None)] + [(p, p, None) for p in IRON] + [(n, pick, tog) for n, (pick, tog) in PICKED.items()]
    for name, pick, toggles in picks:
        for kind in KINDS:
            entries, _ = scene(pick, kind, None, toggles)
            path = PREVIEW_DIR / f"mail-{name}-{kind}.png"
            S.render(entries, path)
            assert path.is_file() and path.stat().st_size > 2000, path


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, FileNotFoundError, KeyError, IndexError, ValueError, StopIteration, TypeError) as err:
            import traceback

            text = str(err)[:700] if isinstance(err, AssertionError) else traceback.format_exc()[-1100:]
            print(f"FAIL  {fn.__name__}: {text}")
            failed += 1
        except Exception:  # a Lua error from the mock client
            import traceback

            print(f"FAIL  {fn.__name__}: {traceback.format_exc()[-1100:]}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
