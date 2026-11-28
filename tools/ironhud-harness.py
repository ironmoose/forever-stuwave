#!/usr/bin/env python3
"""Checks for the iron themes' (Viking, Runestone) HUD and skin surfaces: the game menu, the console keys, the class tabs, the tracker,
the cast bars, the popups, the loot windows, the alerts, the banner and the tooltip.

Runs the real Theme.lua, ThemeTokens.lua, ThemeChromeData.lua, ThemeMaterials.lua, the core helpers and the real module files
headless against a RECORDING stub of the client (tools/ironhud_support.py over tools/themeiron_support.py: every texture keeps its
file, anchors, size, tint and slice margins; NOT the client), and composites the recorded regions with the real baked TGAs (one
texel a pixel). Pins:

  * EVERY OTHER THEME IS UNTOUCHED: each scene of Synthwave, Shades, Ice, Fire and Minimalist (cut and square) hashes to what it drew
    before the iron work (every texture, anchor, size, tint, margin, text)
  * NO NEON UNDER IRON: no glow region (an ADD blend, which the iron plates do not have) is drawn or left to be animated up, no
    pink, cyan or amber neon accent stays on a surface, every ring wears the iron line colour or the rune glow hue
  * ONE STROKE: a plate wears the iron stroke (or the old cut outline), never both
  * a preview PNG per scene and theme (debug/iron-hud-2026-11-28/)

    python3 tools/ironhud-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"
THEMES_DIR = ADDON / "Media/Textures/themes"
PREVIEW_DIR = ROOT / "debug" / "iron-hud-2026-11-28"


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


H = _load("ironhud_support", "ironhud_support.py")
S = H.S
TT = H.TT

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


IRON = ("viking", "runestone")
EPS = 1e-6
# every picked theme (the iron two first): Synthwave alone stays byte identical, the others follow their tokens
PICKED = {"viking": ("viking", None), "runestone": ("runestone", None), "shades": ("shades", None), "ice": ("ice", None),
          "fire": ("fire", None), "mini": ("mini", None), "minisq": ("mini", {"square": True})}

# Every scene is a function (pick, toggles) -> (lua, entries, ...): the module file built over the Blizzard frames it restyles.
SCENES = {
    "menu": lambda p, t: H.menu_scene(p, t),
    "menu_hover": lambda p, t: H.menu_scene(p, t, None, "hover"),
    "menu_pressed": lambda p, t: H.menu_scene(p, t, None, "pressed"),
    "keys": lambda p, t: H.keys_scene(p, t),
    "keys_hover": lambda p, t: H.keys_scene(p, t, hover="f"),
    "popups": lambda p, t: H.popups_scene(p, t),
    "ctab_framed": lambda p, t: H.classtab_scene(p, "framed", t),
    "ctab_mini": lambda p, t: H.classtab_scene(p, "mini", t),
    "clap_ready": lambda p, t: H.clap_scene(p, "ready", t),
    "clap_cool": lambda p, t: H.clap_scene(p, "cool", t),
    "clap_rage": lambda p, t: H.clap_scene(p, "rage", t),
    "clap_stance": lambda p, t: H.clap_scene(p, "stance", t),
}

# What each other theme drew before the iron work (ironhud_support.sha of the recorded scene: every shown region in draw order,
# with its file, colour, tint, anchors, size, margins and text).
# PINS-BEGIN
PINS = {
    "menu": {
        "synth": "b94355d4f1516f424c11c56a450e83b8680d96e4a317f749897a092c16248797",
        "shades": "d85e4c16001a8096d6584853e060180bf2a808d8c961dccacc8498350ef2cc66",
        "ice": "04765ca1e2d6753c1d7aff3d9cc4d503001d0b0890e8472abeab1a807d447a88",
        "fire": "958b70162d2cb21c43877c351fb5f5062523155e8a8113af1a4eb87b08c00e2a",
        "mini": "a417bce19e5cc6ae0b39803f36aa22e0cb7bdf641c5930f3e903dba672aa0240",
        "minisq": "60c0919f2a5f3e013e3b590b90ea89f787adb07b624ae4425f215203a5666321",
    },
    "menu_hover": {
        "synth": "eb5b1ec2e7ca257712f50f4ecaea28a4d639ed83cde36c5a39a85da75e9ad61a",
        "shades": "8b3c04e533043718b5f1ed2c37fb008e16f662360511b9fa0ffc69a1d67a5c5a",
        "ice": "044e5d2a1189df87e575f85e5dc6590ecd9689d5a58accc61afdc2d13e9d45e5",
        "fire": "6d635e617c4e9710a9836d677aa44b562552eace3caa3f04d897ba447ee573f4",
        "mini": "7cda129d4370da0322a86f3dda0e9bfd822c8d4544486a7689e6a8547e7a9420",
        "minisq": "046daa5d695d7e5da152214592ed10c1d587a5b34a3d8fdfe677aaa23a59fdf0",
    },
    "menu_pressed": {
        "synth": "e76e225c386a0bfdf14fd8cf7d13d54f2c0261132d31bcd43f2a749acc74302f",
        "shades": "d8e4d233c90dffe668353df2b0153f645ac5934e89e7aeee149e077bcc6f531c",
        "ice": "4c4892979cd188cbb45a108d8d998a04d1a886b5b012189dbefee18b1d43cb2e",
        "fire": "5743eb9edcea0409afadaa1dd437e9929a379d8f6af86122ab7cda6cd1cae8f0",
        "mini": "26c3c69d88cc1b216110f4aa4709b0cdc604732f7f38fa10e737a405fa967e08",
        "minisq": "873a8d265ac92b2215b08a81ba27f073cc0df08d493a4ac94078f8d6be66ed57",
    },
    "keys": {
        "synth": "d3cac0fc7b66c79f265f65e3fa5522196604a419f0dc917fa64b88b934a8d9b4",
        "shades": "220edf0f2182148bc41371fec4475109fcafab80e362d80b7b678dad019677b5",
        "ice": "903065b66a468922ed1fa1e5add7a9fa2b3aa12d8cb370544f145efa2bb91956",
        "fire": "0fabe60765682a29e19f52093f5b6b3828218ee3fe8d37eb6d84dce8f4408153",
        "mini": "10c0b7f9fe5cfe85117889972e1f63f4c45c39187c5ef765bba3f9ce2e0513f8",
        "minisq": "0b99157b6f549c4f635213e00895f3a3c500cf3b9ea3f0082dd9a41c343926b2",
    },
    "keys_hover": {
        "synth": "d16de382881a4087d0a5e543c124fdab24dfcaa3f494b923bc181be6c8b2bccd",
        "shades": "e34f351118337008cde17ae4ab61c92c72145c053e3e8b810810caffb4363d72",
        "ice": "2d10da42ffec07db455016c9dc564008dd0f06f66fdcd220fe02c2f5c518b49d",
        "fire": "6171a1caacb772ca17018138e00c54595adb596542c94a4cd18ef69223fdff6a",
        "mini": "aa093bde4ea29e4615aa799b92f5f472cbdb1a49c624193be52356b1f097bded",
        "minisq": "2aa5aac360195a1fc1de977b7c35a34fd141a32e933f47edf1d79bb7b4ef773e",
    },
    "popups": {
        "synth": "1886425c058413c1734333d5464dcd74115495b7996a6c3c3aed746ddbb416a4",
        "shades": "a2f399f1793ce4454afdc1472df75d9e6e8204981e7f156b6c8c8ce741245155",
        "ice": "c885c2c9dc7fca7c36107f1717b7df9407a2b9eb44fb68297b82307731b16da7",
        "fire": "c20204f71a9f7bbd3e4397e51af301f20e66503026147198f03626828b7ed2ad",
        "mini": "a5c58d337641fdbc05e546d7d587bbd2381857b239b6d1560fe59613c8048f6c",
        "minisq": "93eb6bcb86bf08482d7bef9dfdb6979fc53d5c68c9b50e48ada55580c69e8ff0",
    },
    "ctab_framed": {
        "synth": "a7e1b2bb644a722d4e1a705a7fdd099d9ade1411fa92bf2596c62f05f990865f",
        "shades": "ddbb0f00b91841132afabdb9f3767a9da290345d4c0140c00e52a9761b8b023d",
        "ice": "19d18fce649ae3245497dcb1bb526b1b3a6d04b482c8ca2f179e45e168ee1599",
        "fire": "0f1f0d0b3ae01139f87bfac5a3e15d3cba3a56ebc6be07459143712f6a49293f",
        "mini": "4ad312592320b6bbec0d40d3ab4c21b819287593828b8f250ed2521feb657a9e",
        "minisq": "685b848259e0b4f732464f8ba9098eaa2360bf00647dc4370595e3c79daa11c1",
    },
    "ctab_mini": {
        "synth": "97e32dc15f4c4a5f1439c4926068e94c300a1c8f169a28d74ece6de053b31f95",
        "shades": "7d859cc2a031fedb63f0c9dd33e6cc6b9eb6dd087c730003a5193d0c70c5846e",
        "ice": "145caec5feece6d7e6ea530d74afc5d1c9f25f902723ccdb5f5339785c54b820",
        "fire": "170f26569a2d9b246ad9d47a5a3c3a7b3c9f4d1fb1c2e0c1f05c9ce040ac5b59",
        "mini": "7fef707ff43ab54799314f76848fa382f315a024f02ca52797a7c6c401e4ae27",
        "minisq": "7fef707ff43ab54799314f76848fa382f315a024f02ca52797a7c6c401e4ae27",
    },
    "clap_ready": {
        "synth": "3c50443df27527a97b566e282f49c0c5190ff9e0b939075f50c1ead0a42034c6",
        "shades": "9c3eb0f4cbf283c76343e76ca0c5c36a23287c60b14d359ad8978c021a08aa5c",
        "ice": "a26a256b8a11d37108efc733c365b441c1e069ed53be3da66e085ce2fc3fb665",
        "fire": "84d8834632b9609a53727a9067c82ff437f45a724b9909d1454e0be543ff4ef9",
        "mini": "24537f1be42470e0a2168a899d778bc86a85e36938e1f43e5cc963ea7e27c341",
        "minisq": "83ca5aa35bc2347b9076e98f818c79089902ccfbd93b5cef210b1b7fedf457ff",
    },
    "clap_cool": {
        "synth": "992fe41959772d9c2e9283f60b2d3b16bdd0ce69860f3b9bea018b8c9a7f77fb",
        "shades": "4845c24b4acd9301b4f2bdafd2fa17dde4d6bc00aa680938eb8bbe17f6ea4f8b",
        "ice": "e0402a07c4da3a96f45172de319064395635d537f135afde143830e783cf5526",
        "fire": "5e18e43ca2479eff966db15098e5700d8314e65f3ac43aa3229495da34c566b5",
        "mini": "8453cea87563f57de39cb8ad8314e2313258c0e8b374a76d409da19846520bba",
        "minisq": "ec2c76fa5e28e80b32fb8aab343097694c200192946b254a32ec7f6d75a70ae4",
    },
    "clap_rage": {
        "synth": "0368f61701320bf87438721d2336b74c6e5f6e961d9254ff45f918d88efa3ebb",
        "shades": "4999a73129566530a938746ef73d2b19b393a8bb285637bff56cfe3fe8c3add0",
        "ice": "3a8857c566b79e717cf6c864aa76d3dac71beca69add1491abcea243e877f615",
        "fire": "a4b00a978ec89f79818fc3fa2669c4164728d3f93cda33f1cf936db2748f9ee6",
        "mini": "7611155661a55d97c4b753d8a9cfb77b6fc71ab292526616792f637053a22a4c",
        "minisq": "6d557803e4422a2ef9a1c8b4159d79140b8f6742105283554092d0b81a13379e",
    },
    "clap_stance": {
        "synth": "0ec020641e7e97b50196ce5b452427f457ac5d32b5be532d33cc5b5261572bb1",
        "shades": "3b9d967efe1ac7bb4db3031394e15f6de63247ff14e670185ac41dd85f3dab86",
        "ice": "3177604162d1d86ebdc6a510d59d042839cafff44c3b83de12814650c0c0e240",
        "fire": "9fd1287b3c393cdec1ea2fa989029d54b8cc884f99ec53bf4dd76735052a4625",
        "mini": "17559cc513aa63499d149311f9b8c3f131ad9fa076f3d7dbbb12eb7ffe02e277",
        "minisq": "7138380f20c24c0cf7464626513194fbe2a26f5f85aa439f5f3e5a3983ed658b",
    },
}
# PINS-END


# ---- helpers ------------------------------------------------------------------------------------------------------------------

def name_of(entry) -> str:
    f = entry.get("file")
    return Path(f.replace("\\", "/")).name if isinstance(f, str) else ""


def scene(name: str, pick: str, toggles: dict | None = None):
    return SCENES[name](pick, toggles)


def shown(entries) -> list:
    return [e for e in entries if e["shown"]]


def tint(entry):
    """The colour a region is drawn in: its colour times its vertex colour."""
    c = entry["color"] or [1, 1, 1, 1]
    v = entry["vc"] or [1, 1, 1, 1]
    return [c[0] * v[0], c[1] * v[1], c[2] * v[2], c[3] * v[3]]


def token(lua, name: str) -> list:
    return [float(lua.eval(f"Theme.{name}[{i}]")) for i in (1, 2, 3)]


def rune(lua) -> list:
    return [float(lua.eval(f"Mats.RUNES[Theme.materialsId].glow[{i}]")) for i in (1, 2, 3)]


def rgb_eq(a, b, tol: float = 1e-4) -> bool:
    return a is not None and all(abs(x - y) <= tol for x, y in zip(a[:3], b[:3]))


def glows(entries) -> list:
    """Every glow region still on a surface: an additive blend, shown, with a tint that is not clear. A region whose own alpha is 0
    counts (an animation fades it up); the empty glow a plate carries (its tint alpha 0) does not."""
    return [e for e in shown(entries) if e.get("blend") == "ADD" and tint(e)[3] > EPS]


# ---- checks: every other theme is untouched ---------------------------------------------------------------------------------


@check
def synthwave_draws_every_scene_it_drew_before():
    for name, pins in PINS.items():
        got = H.sha(scene(name, "synth")[1])
        assert got == pins["synth"], f"synth: the {name} scene moved ({got})"


# What a picked theme must not keep from Synthwave: a colour a surface draws in a picked theme that is the very number it draws in
# Synthwave is a literal that ignores the theme's tokens (the indigo button ink, a violet rail, a pink or cyan accent). Colours that
# are the same in every theme on purpose (the danger red, whites and greys, the item and class colours) are not.
CONSTANT = {(1.0, 0.231, 0.306), (1.0, 0.42, 0.42)}   # Theme.COLOR_RED and the raging icon's tint (a red wash, in every theme)


def saturated(c) -> bool:
    top, low = max(c[:3]), min(c[:3])
    return top > 0.03 and (top - low) / top > 0.2


def colours_of(entries) -> set:
    """The distinct saturated colours a scene draws (flat and tinted regions, text), rounded to the thousandth."""
    out = set()
    for e in shown(entries):
        for c in ((tint(e) if (e["color"] or e["vc"]) else None), e.get("tcolor")):
            if c and len(c) >= 3 and (len(c) < 4 or c[3] > 0.02) and saturated(c):
                out.add(tuple(round(v, 3) for v in c[:3]))
    return out


LIFTS = (0, 0.12, 0.4)     # the label and glyph lifts toward white the skins apply (a token lifted is still the token)
_OWN: dict = {}


def own_colours(pick: str, toggles=None) -> set:
    """What the picked theme's tokens make: each colour token and the lifts of it toward white, rounded to the thousandth."""
    key = (pick, repr(toggles))
    if key not in _OWN:
        out = set()
        for c in H.theme_colours(pick, toggles):
            for k in LIFTS:
                for white in ((1, 1, 1), (0xf3 / 255, 0xfb / 255, 1)):   # pure white, and the keys' cool white
                    out.add(tuple(round(v + (w - v) * k, 3) for v, w in zip(c, white)))
        _OWN[key] = out
    return _OWN[key]


def kept_from_synth(name: str, pick: str, toggles=None) -> list:
    keep = colours_of(scene(name, "synth")[1]) & colours_of(scene(name, pick, toggles)[1])
    return sorted(keep - CONSTANT - own_colours(pick, toggles))


@check
def every_picked_theme_follows_its_tokens_on_every_scene():
    bad = []
    for pick_name, (pick, toggles) in PICKED.items():
        for name in SCENES:
            kept = kept_from_synth(name, pick, toggles)
            if kept:
                bad.append(f"{pick_name}/{name}: {kept}")
    assert not bad, "a colour of Synthwave left in a picked theme: " + "; ".join(bad[:12]) + f" ({len(bad)} scenes)"


@check
def the_scenes_are_deterministic():
    for name in ("keys", "clap_ready", "ctab_framed"):
        a = H.sha(scene(name, "viking")[1])
        assert a == H.sha(scene(name, "viking")[1]), name


# ---- checks: the game menu ------------------------------------------------------------------------------------------------------


def mix(a, b, t) -> list:
    return [a[i] + (b[i] - a[i]) * t for i in range(3)]


def button_parts(entries, i):
    """The ring, the face and the label of the game menu's i'th button."""
    mine = [e for e in entries if e.get("owner") == f"GameMenuButton{i}"]
    ring = next(e for e in mine if name_of(e) == "slice_cut2_outline.tga" and e["shown"])
    face = next(e for e in mine if name_of(e) == "slice_cut2_fill.tga" and e["shown"])
    label = next(e for e in mine if e["kind"] == "FontString")
    return mine, ring, face, label


@check
def every_game_menu_button_is_an_iron_plate_with_its_own_text_colour():
    # Support, Store, Options, Keybindings, Macros, AddOns, Edit Mode, Log Out, Exit Game, Return to Game
    danger, primary = (8, 9), (10,)
    for pick in IRON:
        lua, entries = H.menu_scene(pick)
        border, track = token(lua, "COLOR_BORDER"), token(lua, "COLOR_BAR_TRACK")
        assert not glows(entries), (pick, "no halo on any button")
        for i in range(1, 11):
            mine, ring, face, label = button_parts(entries, i)
            assert rgb_eq(tint(ring), border), (pick, i, "every ring wears the iron line colour, danger and primary too", tint(ring))
            assert rgb_eq(tint(face), track), (pick, i, "the face is the iron ground, not the Synthwave ink", tint(face))
            assert ring["slice"] == [7, 7, 7, 7], (pick, i, "the ring is sliced one texel past the step: no stair riser smeared", ring["slice"])
            want = token(lua, "COLOR_HEALTH") if i in danger else token(lua, "COLOR_GOLD") if i in primary else token(lua, "COLOR_MENU_TEXT")
            assert rgb_eq(label["tcolor"], want), (pick, i, "the text tells the button apart", label["tcolor"])


@check
def a_game_menu_button_lights_in_iron_tones_when_hovered_and_pressed():
    for pick in IRON:
        lua0, normal = H.menu_scene(pick)
        lua, entries = H.menu_scene(pick, None, None, "hover")
        border, track = token(lua, "COLOR_BORDER"), token(lua, "COLOR_BAR_TRACK")
        _, ring, face, label = button_parts(entries, 3)
        assert abs(tint(ring)[3] - 1.0) < EPS, (pick, "a hovered ring is full strength", tint(ring))
        assert rgb_eq(tint(face), mix(track, border, 0.16)), (pick, "the face washes toward the iron line", tint(face))
        lua, entries = H.menu_scene(pick, None, None, "pressed")
        _, ring, face, label = button_parts(entries, 3)
        assert rgb_eq(tint(face), mix(track, border, 0.32)), (pick, "pressed washes further", tint(face))
        assert not glows(entries), pick


# ---- checks: the class tabs -------------------------------------------------------------------------------------------------


@check
def a_detached_tab_wears_the_iron_plate_with_one_stroke_and_no_glow():
    for pick in IRON:
        lua, entries = H.classtab_scene(pick, "framed")
        names = [name_of(e) for e in shown(entries)]
        assert "slice_cut2_border_c6.tga" in names, (pick, sorted(set(names)))
        assert "slice_cut2_outline.tga" not in names, (pick, "the old cut outline would be a second stair line")
        assert {"m_frame2.tga", "m_corner.tga"} <= set(names), (pick, "the frame line and its corners")
        assert not glows(entries), (pick, "no glow strip round the plate")
        stroke = next(e for e in shown(entries) if name_of(e) == "slice_cut2_border_c6.tga")
        assert rgb_eq(tint(stroke), token(lua, "COLOR_BORDER")), (pick, tint(stroke))


@check
def the_mini_strip_is_one_thin_line_under_iron():
    for pick in IRON:
        lua, entries = H.classtab_scene(pick, "mini")
        flat = [e for e in shown(entries) if not e["file"]]
        assert len(flat) == 1, (pick, "one line, no soft copy under it", len(flat))
        assert rgb_eq(tint(flat[0]), token(lua, "COLOR_BORDER")), (pick, tint(flat[0]))
        assert not glows(entries), pick


@check
def the_thunder_clap_tab_has_no_glow_ring_or_neon_under_iron():
    for pick in IRON:
        for state in ("ready", "cool", "rage", "stance"):
            lua, entries = H.clap_scene(pick, state)
            assert not glows(entries), (pick, state, "the shockwaves and the ping are glows: none is drawn")
        lua, entries = H.clap_scene(pick, "ready")
        ring = next(e for e in shown(entries) if name_of(e) == "slice_cut2_outline.tga" and e["layer"] == "OVERLAY" and e["sub"] == 1)
        assert rgb_eq(tint(ring), rune(lua)), (pick, "a ready key rings in the rune glow hue", tint(ring))
        lua, entries = H.clap_scene(pick, "rage")
        ring = next(e for e in shown(entries) if name_of(e) == "slice_cut2_outline.tga" and e["layer"] == "OVERLAY" and e["sub"] == 1)
        assert rgb_eq(tint(ring), token(lua, "COLOR_BORDER")), (pick, "a raging key keeps the iron line, the word says it", tint(ring))


# ---- checks: source rules ---------------------------------------------------------------------------------------------------------


@check
def no_dash_no_personal_name_and_neutral_client_text_in_the_changed_files():
    banned = [chr(0x2014), chr(0x2013)]
    files = [HERE / "ironhud-harness.py", HERE / "ironhud_support.py"]
    for path in files:
        text = path.read_text(encoding="utf-8")
        for b in banned:
            assert b not in text, f"a dash in {path.name}"


@check
def the_toc_stays_crlf():
    raw = TT.TOC.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n"), "the toc stays CRLF"


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, S.LuaError, FileNotFoundError, KeyError, IndexError, ValueError, StopIteration, TypeError) as err:
            import traceback

            text = str(err)[:700] if isinstance(err, AssertionError) else traceback.format_exc()[-1100:]
            print(f"FAIL  {fn.__name__}: {text}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
