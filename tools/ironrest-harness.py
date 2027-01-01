#!/usr/bin/env python3
"""Checks for the rest of the addon's own chrome under every picked theme (Iron pass 9): the minimap, the data and experience
bars, aura tiles, the pet panel, the bug report window, the nameplate combo pips and the Nameplates page's preview.

Runs the REAL module files headless against the RECORDING client of tools/themeiron_support.py (every texture keeps its file,
anchors, size, tint and slice margins; NOT the client) in the order the client runs them: the files load with Synthwave in force
and the saved pick is applied afterwards (tools/ironrest_support.py), so a colour a module copied at file scope keeps Synthwave's
unless it was bound. Pins:

  * SYNTHWAVE IS BYTE IDENTICAL: the scene of every surface hashes to what it drew before the pass (every shown region in draw
    order with its file, colour, tint, anchors, size, margins and text; the pins were taken from the module files of the commit
    before this pass)
  * EVERY OTHER LOOK IS PINNED to what it draws now (Viking and Runestone, Shades, Ice, Fire, Minimalist cut and square)
  * NO GLOW WHERE THE THEME DRAWS NONE: under Viking, Runestone and Minimalist no region of these surfaces is drawn with an add
    blend at any visible strength, the Nameplates preview's four halos are at no alpha, and Shades scales its halo by its glow
    scale; Synthwave, Ice and Fire keep theirs
  * NO SYNTHWAVE LITERAL IN A PICKED THEME: every colour table these files copied from Synthwave is bound to a theme token (it
    is in Theme.bound with its token and its Synthwave numbers), the swap rewrites it in place (a picked theme's table reads the
    token's colour), and the layout editor's pressed fill rides the rebind hook
  * THE IRON PLATES: the minimap body, the pet panel and the bug report wear the plate's inner frame line and its corner cells
    once each (no doubled speckle or stair line), the Nameplates preview plates wear the small plate's one step, and no other
    theme draws those pieces
  * THE IRON INSET: text of the minimap, the pet panel and the bug report, and the minimap's key row and tray slab, sit inside the
    plate's inner frame line (4 pixels in)
  * the .toc stays CRLF; no dashes, no personal names and no client visible bot wording in the files of this pass
  * a preview PNG of every surface per theme (debug/iron-rest-2026-11-28/<surface>-build.png)

    python3 tools/ironrest-harness.py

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
PREVIEW_DIR = ROOT / "debug" / "iron-rest-2026-11-28"


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


R = sys.modules.get("ironrest_support") or _load("ironrest_support", "ironrest_support.py")
S = R.S
TT = R.TT

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


IRON = R.IRON
GLOW_OFF = ("viking", "runestone", "classic", "keep", "tome", "mini", "minisq")
GLOW_ON = ("synth", "shades", "ice", "fire")
INSET = 4          # ThemeMaterials.IRON_INSET_PX: the inner frame line's distance from the plate's edge
EPS = 1e-3

# Every surface under every pick, drawn once and kept (a world is cheap, its scene is what the checks read).
_SCENES: dict = {}


def scene(name: str, pick: str) -> list:
    key = (name, pick)
    if key not in _SCENES:
        lua, entries, errors, failure = R.build_scene(name, pick)
        assert not errors, f"{name} under {pick}: {errors}"
        assert failure is None, f"{name} under {pick}: setup failed: {failure}"
        _SCENES[key] = entries
    return _SCENES[key]


def visible(e) -> bool:
    """Drawn at some strength: shown, an alpha, and no zero alpha colour or tint."""
    if not e["shown"] or not e["alpha"]:
        return False
    for key in ("color", "vc"):
        c = e.get(key)
        if c is not None and len(c) > 3 and c[3] == 0:
            return False
    return True


def piece_names(entries: list, prefix: str) -> list:
    return [R.name_of(e) for e in entries if visible(e) and e.get("file") and R.name_of(e).startswith(prefix)]


# What each surface drew before this pass under Synthwave (R.scene_sha of the recorded scene), and what every other pick draws now.
SYNTH_PINS = {
    "minimap": "9cdcae62bc7e28151360115ee0e87eeb37e28bf713de6e2a07de761af183ee30",
    "bars": "1ce561e1a5f18be0d9edf74a28bf8a51564a20886fa5a31fd527c30a2c5ef3a6",
    "aura": "c4eb441a0bffe4214ad99f045442e7c069bffcddabcd1ba3896d88a5cfff5c6c",
    "pet": "1b6c0d86cb91ca9d5a7635a8acd3731c34c44ff1ba15809bff37a98297be7889",
    "bugreport": "2bf2c565a2e53b0a35b2715738f793caa7d9dd19c4c3e78c24b57bd135516b4e",
    "combo": "946aa840343bc80dbad7e7c5e4916e2d265a0519b16bb0031757f88db809fdca",
    "plates": "00d4f6aeef27f802ce79fa0fbc7efb08872f72ae4cfd3bd29ea90403ce351709",
}
# Moved on purpose by the Fire review: "plates" (the friendly nameplate green is its own token, so Viking, Runestone, Ice and Fire
# changed; Shades and Minimalist already drew that green) and Fire's "bugreport" (the Fire plate's dimmer short cracks, glints on big
# plates only). Moved again on purpose: "plates" (the target marker drawn beside the target plate in the preview).
PICK_PINS = {
    "minimap": {
        "viking": "e5372555435599e832c2bd3f501a54a3d73f53f7d259ce08c59e473f600fe192",
        "runestone": "7b8d89dd3afd6198b0ec9876483df2b69a94caea3686e1a52b31182ece1a78e0",
        "classic": "c0e21aff2232d8c612378065676b96cbfd5071ee4b0ac02d3c251646cb3dee80",
        "keep": "c3f7fdd1ed19dd0b5e481d7d155990eb0069ef8459f9f7c6f17116507b0c4ccb",
        "tome": "cd71cbb0efc0c752a722d8fdd8d12c2e756bb52c05092828449307c5e916bf1e",
        "shades": "6861f7e301782c9028dc4922d08542305536a2398ed718239197493ba4617e1b",
        "ice": "86e8cdba086f405958bcf613f83314b9bbbe36fd3389ad7d984f0724345a014c",
        "fire": "b626cd359a1fb1b970da10b30e950ece32c4d94139522f645170d15acea4a7bf",
        "mini": "96082d6432d2d040d002f2e40b7e3cb980673a846d964cd2163adc00c0696854",
        "minisq": "185824bdfbc47cf9d449558f3ab7929398cd3abab48ef70d076576efe5c17332",
    },
    "bars": {
        "viking": "9b861f9c1b3df20cdec6b764e0686a124882160703bfb64ebd267564092ee85d",
        "runestone": "07037018cb9b29163e64cf0c5a17b9bdb89c1fb8695ea243cba412bc97658fde",
        "classic": "59bfb94d52a670c9a241958063327ba78c80ff4090717a271c3f45ea20c91b83",
        "keep": "b59a7dbc79d4e1d91123e0c990d3565c78ed5813986ec2d9d018b75cdf96b00a",
        "tome": "cd28a5383334f4c5b4fbe9112bd025dbd0904f5dcf9c405af95c6f183dfb3aa4",
        "shades": "a79993db8ac4a0cb21b2c0cfcf5d876fd3376f026eb506866794f411c448f10c",
        "ice": "912495a2eb776b5204091299a1cea8ab03243311f67d8ad090cd41c645f391a3",
        "fire": "41fb908791761d7d35da6b34700e23680100d52f0d70b5539f37905e1675809e",
        "mini": "999e664fae40920e636bb0f81ca593cbc4c6369e6af7d3ccb9c68a3156cb6efc",
        "minisq": "97e50df5864666860d3360669f403186fbf081b01146e3f415183944efca4331",
    },
    "aura": {
        "viking": "ba3b72fa363cc81f4bf2d47d98d745a9a1c169f444a40fd5102ec0feb9a55a8a",
        "runestone": "46162261eba6c91151262e45282c828f8fd5d9451d1d823405b171be9de94043",
        "classic": "3298c3ab8ca597cef1320b5bbd07d8321ef8c768de3d9b354c78b838f8ae7d86",
        "keep": "510d83f6203f872ca0de3b227b6fd2a48e547a76cb6c6e279de3c7639852259f",
        "tome": "1600db18e7389cf2522a43fdbb868b18676c8854544b5b6b895d90ceed39596b",
        "shades": "ec84798ee93539f5a4ac198b6117b5d5c3c0a0375117476952cd77c097738d72",
        "ice": "4ad6bbdfb855ffe7acd423156f823319748043d5d75caeea7441a2ee0388486e",
        "fire": "bd8e7737136317abfd6e11ae2d95a1ec55066f93a11d2246d283d8dbfbb5998a",
        "mini": "d51b623581461dc532e0154339a7d0fa196232b487be2c0fbb2e7d63fc933d11",
        "minisq": "f3a0f8b60497a40675a9a418d760a323de660697df70fb273a933cd405fbe8ae",
    },
    "pet": {
        "viking": "ac62386dadf135f5f182edb90f86ac6df133e3f3e7fe1dbe61d98bde0f58089a",
        "runestone": "aa79a3dd7c9f724d7240851906f915adcdbf565263dfd33712cff8c8c5f16ed5",
        "classic": "47fb5a03fd74baf734029d318f268e2a4da76e9390c613338d8a62c56757766c",
        "keep": "8a12a904b04a9d3d3ad03affb49312706a9c239333ca94520b8b543f4afb3244",
        "tome": "f1a131b5a2f333d4f7a294fe241927018c2545ed59dec8a829b741da63e7f4f7",
        "shades": "ef78f1778a702b945d1fc6e959ac9f26e64a47d50dd3b8b1ae1cb9a5ef6cfbb5",
        "ice": "41b2195c995de3f05c9359973ee60597b5fc9da2a8e5d9ca5618499ebf8fbef4",
        "fire": "5207bb67e77de6973d21a29867a720dc0f847216a4814f9e3e931ef4f8a137bf",
        "mini": "c3cdfa4a07443f71da07307e5563b3bfa7e1494793f0ac02a8044ea2b25feb7c",
        "minisq": "1fcfa66b83a01b3491249d42ce4226f0361490ea5430fa7f4367939027665021",
    },
    "bugreport": {
        "viking": "3d46c6cf9966f333ccbabf390b64c754ec7fa93fffb9a036b1a9f8e941675dae",
        "runestone": "49b7d01aa609e0975bcf1722c97183ed6f6e49b2cca5374a98a3f3e59445504e",
        "classic": "45f91f8840bcf160f60940176309d12fc9b74f4e4c5e438c66bad215d02fb8ff",
        "keep": "c6337eeb497a28210e20649c87fe741e098af2ca37223f33020e49814ab00dd8",
        "tome": "5c3aafbdbde970a2094043ee2473ad79f9596a0772c6c9c76e1682e507c894ae",
        "shades": "8db306ef60d1a1e76b0479df5d7dd42482189c3e50fd39782cd7231e1d04ee9f",
        "ice": "975f2a53eb7ecc2ac247351e248653fb9c6da6e3c5406b91f88680a0e64f6d91",
        "fire": "b5b358e959e9d825dfa62e1a674d10ee42cbb8cfea63a13a928758e2ae206ff5",
        "mini": "53c2bf3a7a3f9cc94a90f3649015203a8a71e6f2c0d86fb01a37a8c846678442",
        "minisq": "e87a2d62b49c10394ec84d752ce613d5939e52d289e70a7ad66e9fcc81681df5",
    },
    "combo": {
        "viking": "6ae28316731be89ea846bcf0340855f6f6897cd93bb5d2a234bff2236d17aa6c",
        "runestone": "adbdfd5d06af8f41d4b422e40eb35c690e422fed33cc16200c5a1d73f70c8a2b",
        "classic": "5101625811f556ac7b68a26ed3b27cea63b79cdcb50cc2bf2d338ce66c4ea88e",
        "keep": "5c9ecc2b002db0c6771180b190eab3b14a46cbf9dabcf250277fd942bdd2e1aa",
        "tome": "477c5e185c5e0382a81a4509d7b5b7331e7592bcccc7570323311c5a64da42f6",
        "shades": "6a2e250f2bc6bd82ce31ee1b7b2a16033786e5e9106d4fcca482e5cf97942f9c",
        "ice": "4b54cff9668cee94c9a91bc6c0b2ba715e64d7e49a60fa81553d3d67a8cc3b83",
        "fire": "166926395be26d09f9681bf3cb08364d824272e71930dd9f238b28ce33fc43ee",
        "mini": "cef689298b21e48ca5e34466ece4cb8b7146a324075e13081b572ced36d2e5d2",
        "minisq": "cef689298b21e48ca5e34466ece4cb8b7146a324075e13081b572ced36d2e5d2",
    },
    "plates": {
        "viking": "3142db3872ad2db15d2e7f7c9588822cab21cf68bf203363481657e307025f80",
        "runestone": "2095395ac827da51d05a42a1944b96d0ae46bc9d8298ae5155399bb6a119afaa",
        "classic": "12487fed42e1a1bba3c401bfd4d19ed5e2303fceab21fdef129a410d1e466878",
        "keep": "73c1a30b0d17ebca02231c4e96b3c0172b76e0c36167f51953f3f657c1690dbc",
        "tome": "e229181113ba9c6836fc968475c0d07cb4d8c1434b9c51d444625e3443db779a",
        "shades": "e046abc086398dcb7ffa80adb866aa2d8953b81570de5db929bef50be9059280",
        "ice": "19937db1336566267a528626aeb47994432f2d66fab77e50a3af5858c37195b3",
        "fire": "1e12b6a41e9a0f2e5dbbedd354ae21a23121a6ae738fd14d269ed3a9e5e12fe3",
        "mini": "7f486ff0540930278e95a7f67bebcbe0b4856878b014fc84337cf40c62bf20ed",
        "minisq": "7f486ff0540930278e95a7f67bebcbe0b4856878b014fc84337cf40c62bf20ed",
    },
}


@check
def every_surface_draws_under_every_pick_without_a_load_error():
    for name in R.SCENES:
        for pick in R.PICKS:
            entries = scene(name, pick)
            assert sum(1 for e in entries if e["shown"]) > 5, f"{name} under {pick} drew almost nothing"


@check
def synthwave_is_byte_identical_on_every_surface():
    for name in R.SCENES:
        got = R.scene_sha(scene(name, "synth"))
        assert got == SYNTH_PINS[name], f"{name}: Synthwave moved ({got[:12]}, pinned {SYNTH_PINS[name][:12]})"


@check
def every_other_look_is_pinned_to_what_it_draws_now():
    for name in R.SCENES:
        for pick in R.PICKS:
            if pick == "synth":
                continue
            got = R.scene_sha(scene(name, pick))
            assert got == PICK_PINS[name][pick], f"{name} under {pick} moved ({got[:12]}, pinned {PICK_PINS[name][pick][:12]})"


# ---- glow ---------------------------------------------------------------------------------------------------------------------


@check
def themes_without_glow_draw_no_add_blend_and_the_others_keep_theirs():
    glowing = ("minimap", "aura", "pet", "bugreport", "combo")
    for name in glowing:
        for pick in GLOW_OFF:
            # the party and pet laser rail's spark is the laser head, the look itself: it stays under every theme without glow
            # but Minimalist, whose flat bar has no lit dot at its tip
            keeps_spark = pick not in ("mini", "minisq")
            adds = [e for e in scene(name, pick) if visible(e) and e["blend"] == "ADD"
                    and not (keeps_spark and name == "pet" and "glow_round" in R.name_of(e))]
            assert not adds, f"{name} under {pick} draws {len(adds)} glow regions, e.g. {R.name_of(adds[0])}"
        for pick in GLOW_ON:
            adds = [e for e in scene(name, pick) if visible(e) and e["blend"] == "ADD"]
            assert adds, f"{name} under {pick} lost its glow"


def halos(entries: list) -> list:
    """The Nameplates preview's four halos: the first background colour of each plate frame, the only colours under half strength."""
    out = [e for e in entries if e["shown"] and e.get("color") and len(e["color"]) > 3 and e["color"][3] < 0.5]
    assert len(out) == 4, f"{len(out)} halos"
    return out


@check
def the_preview_halos_follow_the_themes_glow_switch_and_scale():
    synth = [e["color"][3] for e in halos(scene("plates", "synth"))]
    assert all(a > 0.1 for a in synth), synth
    for pick in ("ice", "fire"):
        assert [round(e["color"][3], 4) for e in halos(scene("plates", pick))] == [round(a, 4) for a in synth], pick
    shades = [e["color"][3] for e in halos(scene("plates", "shades"))]
    for got, want in zip(shades, synth):
        assert abs(got - 0.33 * want) < 1e-3, (got, want)
    for pick in GLOW_OFF:
        assert all(e["color"][3] == 0 for e in halos(scene("plates", pick))), pick


# ---- colours ------------------------------------------------------------------------------------------------------------------

# (token, Synthwave numbers) of every colour table these files copied at file scope, by file; `pre` and the files a scene needs
# come from R.SCENES where the file is a scene's own.
BINDS = {
    "Modules/DataBars/DataBar": [("COLOR_MUTED", (0.60, 0.56, 0.72))],
    "Modules/Minimap/Minimap": [("COLOR_POWER", (0.133, 0.878, 1.0))],
    "Modules/Auras/Buffs": [("COLOR_HEALTH", (0.925, 0.286, 0.600))],
    "Modules/Diagnostics/BugReport": [("COLOR_BAR_TRACK", (0.039, 0.016, 0.086)), ("COLOR_BAR_BORDER", (0.227, 0.129, 0.408)),
                                      ("COLOR_BORDER", (0.659, 0.333, 0.969))],
    "Modules/Nameplates/NameplateCombo": [("COLOR_CARET_POWER", (1.0, 0x4d / 255, 0xd8 / 255))],
    "Modules/Config/ConfigPagePlates": [("COLOR_BAR_BORDER", (0.23, 0.11, 0.37)), ("COLOR_BAR_BORDER", (0.165, 0.094, 0.251)),
                                        ("COLOR_BAR_TRACK", (0.075, 0.035, 0.14))],
}

FIND_BOUND = """
function __findBound(token, r, g, b)
    local out = {}
    for _, e in ipairs(FS.Theme.bound) do
        local t = e[1]
        if e[2] == token and math.abs(t[1] - r) < 0.001 and math.abs(t[2] - g) < 0.001 and math.abs(t[3] - b) < 0.001 then
            out[#out + 1] = e
        end
    end
    __hits = out
    return #out
end
"""


def files_for(file: str) -> tuple:
    for sc in R.SCENES.values():
        if file in sc["files"]:
            return sc["files"], sc.get("pre", "")
    return (file,), ""


@check
def every_copied_synthwave_colour_is_bound_and_the_swap_rewrites_it():
    for file, binds in BINDS.items():
        files, pre = files_for(file)
        lua, errors = R.world("synth", None, files=files, pre=pre)
        assert not errors, (file, errors)
        lua.execute(FIND_BOUND)
        for token, (r, g, b) in binds:
            assert lua.eval(f"__findBound('{token}', {r!r}, {g!r}, {b!r})") >= 1, f"{file}: no table bound to {token} with Synthwave's {r, g, b}"
        # the swap: the same tables now read the token of a theme that does not share the number
        lua.execute(R.swap_lua("fire"))
        for token, (r, g, b) in binds:
            lua.execute(f"__findBound('{token}', {r!r}, {g!r}, {b!r})")
            assert lua.eval("#__hits") == 0, f"{file}: a {token} table still holds Synthwave's number under Fire"


@check
def the_layout_editors_pressed_fill_rides_the_rebind_hook():
    base, errors = R.world("synth", None, files=("Modules/Auras/TargetAuras",))
    assert not errors, errors
    lua, errors = R.world("synth", None, files=("Core/LayoutEdit",))
    assert not errors, errors
    assert lua.eval("#FS.Theme.rebindHooks") == base.eval("#FS.Theme.rebindHooks") + 1, "LayoutEdit registers no rebind hook"


def colors_of(entries: list) -> set:
    out = set()
    for e in entries:
        if not visible(e):
            continue
        for key in ("color", "vc"):
            c = e.get(key)
            if c is not None and len(c) >= 3:
                out.add(tuple(round(x, 3) for x in c[:3]))
    return out


# The violets of Synthwave these surfaces copied, and the surface whose scene shows them (Synthwave draws each; a picked theme
# draws its own token in their place).
LITERALS = {
    "plates": [(0.23, 0.11, 0.37), (0.075, 0.035, 0.14)],   # (the resting combo pip, 0.165 0.094 0.251, shows with the combo module only)
    "bugreport": [(0.039, 0.016, 0.086), (0.227, 0.129, 0.408)],
    "combo": [(1.0, 0.302, 0.847)],
}


@check
def no_picked_theme_draws_a_synthwave_literal_these_files_copied():
    for name, literals in LITERALS.items():
        synth = colors_of(scene(name, "synth"))
        for lit in literals:
            assert lit in synth, f"{name}: Synthwave no longer draws {lit}"
        for pick in R.PICKS:
            if pick == "synth":
                continue
            drawn = colors_of(scene(name, pick))
            for lit in literals:
                assert lit not in drawn, f"{name} under {pick} still draws Synthwave's {lit}"


@check
def the_minimap_rule_is_the_themes_own_colour_in_every_look():
    for pick in R.PICKS:
        lua, entries, errors, failure = R.build_scene("minimap", pick)
        rules = [e for e in entries if visible(e) and e["h"] <= 1 and e["w"] >= 200 and e.get("color") and abs(e["color"][3] - 0.35) < 1e-6]
        assert len(rules) == 1, f"{len(rules)} rules under {pick}"
        token = "COLOR_BORDER" if pick in IRON else "COLOR_POWER"   # an iron plate's lines are all the one line colour
        for i in range(3):
            assert abs(rules[0]["color"][i] - lua.eval(f"FS.Theme.{token}[{i + 1}]")) < 1e-6, f"the rule under {pick} is not {token}"


# ---- the iron plates ----------------------------------------------------------------------------------------------------------


@check
def iron_plates_wear_the_frame_line_and_corner_cells_once_and_other_themes_do_not():
    for name in ("minimap", "pet", "bugreport"):
        for pick in R.PICKS:
            entries = scene(name, pick)
            for piece in ("m_frame2", "m_corner.", "m_corner_hi"):
                got = piece_names(entries, piece)
                want = 1 if pick in IRON else 0
                assert len(got) == want, f"{name} under {pick}: {len(got)} of {piece}"


@check
def no_iron_plate_piece_is_drawn_twice():
    for name in R.SCENES:
        for pick in IRON:
            seen: dict = {}
            for e in scene(name, pick):
                if not (visible(e) and e.get("file")):
                    continue
                nm = R.name_of(e)
                if nm.startswith("m_") or nm.startswith("slice_cut2"):
                    key = (nm, round(e["l"], 2), round(e["t"], 2), round(e["w"], 2), round(e["h"], 2), tuple(e.get("vc") or ()))
                    assert key not in seen, f"{name} under {pick}: {nm} drawn twice at {key[1:5]}"
                    seen[key] = True


@check
def the_nameplate_preview_plates_wear_the_small_plate_under_iron_only():
    for pick in R.PICKS:
        entries = scene("plates", pick)
        fills = piece_names(entries, "slice_cut2_fill_c2")
        strokes = piece_names(entries, "slice_cut2_border_c2")
        want = 4 if pick in IRON else 0
        assert len(fills) == want and len(strokes) == want, f"plates under {pick}: {len(fills)} fills, {len(strokes)} strokes"
        # none of them has the frame line or corner cells: a plate this small is a bar one pixel inside its stroke
        assert not piece_names(entries, "m_frame2") and not piece_names(entries, "m_corner"), pick


# ---- the inset ----------------------------------------------------------------------------------------------------------------


def frame_rect(entries: list):
    frame = [e for e in entries if visible(e) and e.get("file") and R.name_of(e) == "m_frame2.tga"]
    assert len(frame) == 1, len(frame)
    return frame[0]["l"], frame[0]["t"], frame[0]["w"], frame[0]["h"]


def gaps(e, frame) -> tuple:
    fl, ft, fw, fh = frame
    return e["l"] - fl, e["t"] - ft, fl + fw - (e["l"] + e["w"]), ft + fh - (e["t"] + e["h"])


@check
def text_sits_inside_the_iron_frame_line():
    for name in ("minimap", "pet", "bugreport"):
        for pick in IRON:
            entries = scene(name, pick)
            frame = frame_rect(entries)
            texts = [e for e in entries if e["shown"] and e.get("text") and e["w"] > 0]
            assert texts, name
            for e in texts:
                assert min(gaps(e, frame)) >= INSET - 1e-6, f"{name} under {pick}: {e['text']!r} is {gaps(e, frame)} from the line"


@check
def the_minimap_keys_and_tray_slab_stand_clear_of_the_iron_line_and_corner_cells():
    corner = 13   # Minimap.IRON_CORNER_CLEAR_PX: where the stair and the line turn in from a corner
    for pick in IRON:
        entries = scene("minimap", pick)
        frame = frame_rect(entries)
        fl, ft, fw, fh = frame
        checked = 0
        for e in entries:
            if not visible(e) or e["w"] <= 0 or e["h"] <= 0 or e["w"] >= 2000 or (e["w"] >= 240 and e["h"] >= 240):
                continue
            nm = R.name_of(e)
            if nm.startswith("m_") or nm.startswith("slice_cut2") or nm.startswith("icon_") or e["w"] >= fw - 1e-6:
                continue   # the plate's own pieces, the baked key art (it carries its own margin) and the rule across the row
            checked += 1
            assert min(gaps(e, frame)) >= INSET - 1e-6, f"minimap under {pick}: a region at {e['l'], e['t'], e['w'], e['h']} is on the line"
            if e["h"] >= 8:   # a key (outline, LED, wash): the slab turns with the stair, a key does not
                for cx, cy in ((fl, ft), (fl + fw - corner, ft), (fl, ft + fh - corner), (fl + fw - corner, ft + fh - corner)):
                    on = e["l"] < cx + corner and e["l"] + e["w"] > cx and e["t"] < cy + corner and e["t"] + e["h"] > cy
                    assert not on, f"minimap under {pick}: a key at {e['l'], e['t'], e['w'], e['h']} sits on a corner cell"
        assert checked > 10, checked


# ---- source -------------------------------------------------------------------------------------------------------------------

CHANGED = [
    "Core/LayoutEdit.lua", "Modules/Auras/Buffs.lua", "Modules/CombatHud/GunsightFrame.lua", "Modules/CombatHud/GunsightTape.lua",
    "Modules/Config/ConfigPagePlates.lua", "Modules/DataBars/DataBar.lua", "Modules/Diagnostics/BugReport.lua",
    "Modules/Minimap/Minimap.lua", "Modules/Nameplates/NameplateCombo.lua", "Modules/Pet/PetDock.lua",
]


def body_of(text: str, header: str) -> str:
    """The text of a local function from its header to the next top level `local function` or `function`."""
    start = text.index(header)
    nxt = re.search(r"\n(?:local )?function ", text[start + len(header):])
    return text[start:start + len(header) + (nxt.start() if nxt else len(text))]


@check
def the_combat_hud_glows_are_muted_under_a_theme_without_glow():
    frame = (R.MODULES / "Modules/CombatHud/GunsightFrame.lua").read_text(encoding="utf-8")
    assert "MuteGlow" in body_of(frame, "local function AddLineGlow("), "the frame's line glows stay on"
    tape = (R.MODULES / "Modules/CombatHud/GunsightTape.lua").read_text(encoding="utf-8")
    assert "MuteGlow" in body_of(tape, "local function BuildGlow("), "the tape's burst and hold halos stay on"
    assert "MuteGlow(glow)" in body_of(tape, "local function BuildReveal("), "the caret's halo stays on"


@check
def the_preview_halo_goes_through_the_glow_switch():
    text = (R.MODULES / "Modules/Config/ConfigPagePlates.lua").read_text(encoding="utf-8")
    assert 'Theme.GlowScaled(Theme.FxA("glow"' in text, "the preview halo ignores the Glow switch"


@check
def no_dashes_names_or_bot_wording_in_the_files_of_this_pass():
    banned = [chr(0x2014), chr(0x2013)]
    files = [ADDON / p for p in CHANGED] + [HERE / "ironrest-harness.py", HERE / "ironrest_support.py"]
    for path in files:
        text = path.read_text(encoding="utf-8")
        for b in banned:
            assert b not in text, f"a dash in {path.name}"
        for name in ("Par" "ker", "Pa" "ul", "khil" "drak"):   # (written in two pieces so this file is not its own hit)
            assert name not in text, f"a personal name in {path.name}"
    for path in [ADDON / p for p in CHANGED]:   # the words a player could read: the string literals of the code, not its comments
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("--")[0] if line.lstrip().startswith("--") or '"' not in line.split("--")[0] else line
            for literal in re.findall(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'', code):
                for word in (r"bots?", r"automation", r"scripted"):
                    assert not re.search(r"\b" + word + r"\b", literal.lower()), f"client visible word {word} at {path.name}:{number}"


@check
def the_toc_stays_crlf():
    raw = TT.TOC.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n"), "the toc stays CRLF"


# ---- previews -----------------------------------------------------------------------------------------------------------------

COLUMNS = {"minimap": 4, "bars": 1, "aura": 4, "pet": 1, "bugreport": 2, "combo": 4, "plates": 1}


@check
def a_preview_renders_for_every_surface_under_every_theme():
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("      (Pillow missing: no previews)")
        return
    for name in R.SCENES:
        tiles = [R.scene_image(name, scene(name, pick)) for pick in R.PICKS]
        path = R.save(R.sheet(tiles, COLUMNS.get(name, 4)), PREVIEW_DIR / f"{name}-build.png")
        assert path.is_file() and path.stat().st_size > 2000, path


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
