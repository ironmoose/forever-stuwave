#!/usr/bin/env python3
"""Checks for iron pass 12: the ring slices and the glow writes that passes 10 and 11 left at their sites.

Runs the real Theme / ThemeTokens / ThemeChromeData / ThemeMaterials files and the real module files headless against the
RECORDING stub of the client, through the supports and scenes of the earlier passes (tools/ironfinal-harness.py, ironlast-harness.py
and the files they load: every texture keeps its file, anchors, size, tint and slice margins; NOT the client). Pins:

  * SYNTHWAVE IS UNTOUCHED, and so is every theme a fix does not reach: the scenes this pass touches (the combat HUD tiles, the Shaman
    module, the group aggro rings, the XP tooltip, the buff and mana regen tabs, the Thunder Clap tab, the bag windows, the pet dock
    chrome) hash to what they drew before, built regions included (hidden ones, margins and tints)
  * EVERY STROKE RING of every scene (the earlier passes' mail, bags, HUD, rest and final scenes plus the five this pass adds) is sliced
    at its chamfer under Synthwave, Shades and Minimalist and at the chamfer plus one under the wide themes (Theme.RingMargin), hidden
    rings included: no site slices a baked ring at the bare chamfer and leaves the stair's last column to be stretched into an "ear"
  * EVERY HALO OF A RING (the cut and slice glow files and the LED glows) follows the theme's glow scale: in Shades every one is the
    plain alpha times 0.33 (the same scene built with the scale taken away is the reference), the pet panel's red twin included; and
    where a theme draws no glow (Viking, Runestone, Minimalist) none is lit
  * the two sites a scene cannot reach (PetFrame's own red edge, the buff tab's cover ring) are guarded by their source

    python3 tools/ironrings-harness.py                    (--pins prints the pin tables, --renders PREFIX writes the corner sheets)

Exit 0 = every check passed.
"""

from __future__ import annotations

import contextlib
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"
PREVIEW_DIR = ROOT / "debug" / "iron-rings-2026-11-28"


def _load(name: str, file: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


F = _load("ironfinal_harness", "ironfinal-harness.py")      # the scenes, the compositor and the helpers of the earlier passes
LAST = _load("ironlast_harness", "ironlast-harness.py")      # every scene of every pass, for the ring rule
S, TM, HS, R = F.S, F.TM, F.HS, F.R
HUD, BAGS = LAST.HUD, LAST.BAGS

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


ALL, WIDE = F.ALL, F.WIDE
file_name = F.file_name

# ---- the scenes this pass adds -----------------------------------------------------------------------------------------------

_BUILT: dict = {}


def cached(key, build):
    if key not in _BUILT:
        _BUILT[key] = build()
    return _BUILT[key]


def gunsight_world(pick: str, files: list, class_stub: bool):
    w = HS.World(pick)
    w.lua.execute(F.GUNSIGHT_PRE)
    w.load(list(F.GUNSIGHT_FILES) + files)
    w.swap()
    assert not w.errors, w.errors
    if class_stub:
        w.lua.execute(F.GUNSIGHT_CLASS)
    try:
        w.lua.execute("__fire('PLAYER_LOGIN') __fire('PLAYER_ENTERING_WORLD') __fire('PLAYER_TARGET_CHANGED')")
    except Exception as err:    # the stub client has no answer for some login reads; the tiles are built before them
        print("note: login events", str(err)[:120], file=sys.stderr)
    return w


def combat_hud_entries(pick: str) -> list:
    """The player side pieces the Config window previews (CombatHud.Preview): the next tile, the buff reminder and the shard, built
    by the real CombatHud.lua. Every region (hidden ones too)."""
    def build():
        w = gunsight_world(pick, ["Modules/CombatHud/CombatHud"], True)
        for piece in ("next", "buff", "shard"):
            w.lua.execute('return FS.CombatHud.Preview.Show("%s")' % piece)
        return HS.dump(w.lua, "UIParent")
    return cached(("combat hud", pick), build)


def shaman_entries(pick: str) -> list:
    """The Shaman class module (the totem poles, the shock discs) built by the real GunsightShaman.lua."""
    def build():
        w = gunsight_world(pick, ["Modules/CombatHud/ShamanTotems", "Modules/CombatHud/GunsightClass",
                                  "Modules/CombatHud/GunsightShamanShocks", "Modules/CombatHud/GunsightShaman"], False)
        return HS.dump(w.lua, "UIParent")
    return cached(("shaman", pick), build)


def aggro_entries(pick: str) -> list:
    """A party row's aggro ring at a border thickness of 3 (the skin's own ring and two inner rings), built by the real FrameExtras.lua."""
    def build():
        lua, errors = R.world(pick, None, files=("Core/ControlKit", "Modules/UnitFrames/FrameStyle", "Modules/UnitFrames/FrameExtras"))
        assert not errors, errors
        R.login(lua)
        lua.execute("""
        AGGRO_HOST = CreateFrame("Frame", nil, UIParent)
        AGGRO_HOST:SetSize(162, 52)
        AGGRO_HOST:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 100, -100)
        FS.FrameStyle.Set("party", "threatW", 3)
        local a = FS.FrameExtras.BuildGroupAggro(AGGRO_HOST, 6, false)
        FS.FrameExtras.PreviewGroupAggro(a, "party", "pink", "100%")
        FS.FrameExtras.SeatGroupAggro(a, "party", "TOPRIGHT", "TOPRIGHT", -4, -2)
        AGGRO_HOST:Show()
        """)
        # only this host's own regions: the unit frame files the world loads under Synthwave built hidden frames of their own
        # before the theme was picked, and a ring sliced for the old theme there is no site of the pick's
        return S.dump(lua, "AGGRO_HOST")
    return cached(("aggro", pick), build)


def xp_tooltip_entries(pick: str) -> list:
    """The XP bar's tooltip, built by the real XPBar.lua on a hover (the hover then stops at the Seat the stub has no answer for; the
    chrome is built before it)."""
    def build():
        lua, _, errors, failure = R.build_scene("bars", pick)
        assert not failure, failure
        lua.execute("UnitLevel = function() return 20 end GetMaxPlayerLevel = function() return 60 end "
                    "UnitXP = function() return 400 end UnitXPMax = function() return 1000 end")
        try:
            lua.execute('local x = _G.ForeverSTUwaveXPBar x.IsMouseOver = function() return true end x:GetScript("OnEnter")(x)')
        except S.LuaError:
            pass
        assert lua.eval("_G.ForeverSTUwaveXPTooltip ~= nil"), "the tooltip was not built"
        return S.dump(lua, "_G.ForeverSTUwaveXPTooltip")
    return cached(("xp", pick), build)


def pet_dock_entries(pick: str) -> list:
    """The pet panel's dock chrome (its float outline and fill, the dock art and both red twins) built by the real PetDock.lua over a
    348 by 68 container. Every region (hidden ones too)."""
    def build():
        lua, errors = R.world(pick, None, files=("Modules/Pet/PetLayout", "Modules/Pet/PetDock"))
        assert not errors, errors
        R.login(lua)
        lua.execute("""
        PETC = CreateFrame("Frame", nil, UIParent)
        PETC:SetSize(348, 68)
        PETC:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 100, -100)
        FS.PetDock.Build(PETC)
        FS.PetDock.AttachLowHealth()
        """)
        return S.dump(lua, "PETC")
    return cached(("pet dock", pick), build)


def hud_entries(name: str, pick: str) -> list:
    P, T = F.LABELS[pick]
    return cached(("hud", name, pick), lambda: HUD.SCENES[name](P, T)[1])


def bags_entries(name: str, pick: str) -> list:
    P, T = F.LABELS[pick]
    return cached(("bags", name, pick), lambda: BAGS.SCENES[name](P, T))


def minimap_entries(pick: str) -> list:
    return cached(("minimap", pick), lambda: R.build_scene("minimap", pick)[1])


# scenes by name -> builder(pick): the pins read these, and the ring rule reads them with every scene of the earlier passes
NEW_SCENES = {
    "combat hud": combat_hud_entries,
    "shaman module": shaman_entries,
    "aggro rings": aggro_entries,
    "xp tooltip": xp_tooltip_entries,
    "pet dock": pet_dock_entries,
}

# What each scene is pinned for: the themes a fix of this pass leaves alone. A ring fix moves Viking, Runestone, Ice and Fire; a glow fix
# moves Shades; Synthwave and Minimalist move under neither (Minimalist draws no glow, its rings stay at their chamfer).
RING_ONLY = {
    "combat hud": ("synth", "shades", "mini"), "shaman module": ("synth", "shades", "mini"), "aggro rings": ("synth", "shades", "mini"),
    "xp tooltip": ("synth", "shades", "mini"), "minimap": ("synth", "shades", "mini"),
}
RING_AND_GLOW = {"buff warn": ("synth", "mini"), "five idle": ("synth", "mini"), "five suspended": ("synth", "mini")}
GLOW_ONLY = {
    "clap ready": None, "clap cool": None, "clap rage": None, "clap stance": None,
    "bags window": None, "bags hover": None, "bags lit": None, "bags solo": None, "pet dock": None,
}
GLOW_ONLY_THEMES = ("synth", "viking", "runestone", "ice", "fire", "mini")


def scene_named(name: str, pick: str) -> list:
    if name in NEW_SCENES:
        return NEW_SCENES[name](pick)
    kind, _, rest = name.partition(" ")
    if name == "minimap":
        return minimap_entries(pick)
    hud = {"buff warn": "buff_warn", "five idle": "five_idle", "five suspended": "five_susp", "clap ready": "clap_ready",
           "clap cool": "clap_cool", "clap rage": "clap_rage", "clap stance": "clap_stance"}
    if name in hud:
        return hud_entries(hud[name], pick)
    return bags_entries(rest, pick)


def pinned_scenes() -> dict:
    out = {}
    for table in (RING_ONLY, RING_AND_GLOW):
        for name, themes in table.items():
            out[name] = themes
    for name in GLOW_ONLY:
        out[name] = GLOW_ONLY_THEMES
    return out


# Fire's bags scenes moved on purpose in the Fire review: its plate chrome got dimmer short cracks and corner glints on big plates only.
# What every scene drew before this pass, built regions included (F.built_sha: kind, file, tint, colour, layer, seat, size, margins).
# (The three Ice bags scenes moved on purpose, Ice review 2026-11-29: the snow of an Ice plate is laid over the plate's own width,
# 261 here, not the 300 a plate is taken to be before it is sized, so no flake starts past the window's right edge.)
# (The Viking and Runestone bags scenes moved on purpose, 2026-12-01: the footer count and money sit 14 pixels in and the iron footer
# is 44 pixels tall, so the numbers clear the frame line.)
BUILT_PINS = {
    ("combat hud", "synth"): "323838adc4b7a44611850e7aec120d956c3d7be0822f217effa4e84f5ab871c1",   # moved on purpose 2026-12-01: the target side plates keep a 2 px gap (inner pad 1)
    ("combat hud", "shades"): "b3e8bd902c9ca946b508fc56d4f4f9ae91a3de45c42c8983a1cb90fd8b110ca0",   # moved on purpose 2026-12-01: the target side plates keep a 2 px gap (inner pad 1)
    ("combat hud", "mini"): "4f78362134b0fa1ab32c742fca5917b2defbc1680151078877b1b3ae421b97a9",   # moved on purpose 2026-12-01: the target side plates keep a 2 px gap (inner pad 1)
    ("shaman module", "synth"): "57f1614968c779de2b7865c365340cee9b5d12a488a590d9e776da1e77d8b99c",   # moved on purpose 2026-12-01: the target side plates keep a 2 px gap (inner pad 1)
    ("shaman module", "shades"): "b873e18a137882bf1f178bb7bc3121a45fadbd6eec436becafda9b202931c6ae",   # moved on purpose 2026-12-01: the target side plates keep a 2 px gap (inner pad 1)
    ("shaman module", "mini"): "b2a14865c92bb7050f2004090e45afaa830fd4ef42e159602bd81a711dbbba41",   # moved on purpose 2026-12-01: the target side plates keep a 2 px gap (inner pad 1)
    ("aggro rings", "synth"): "961e439f1002fe8ed40027c0be5edc92338eb410bda8d5a7d39e947fb3bfa4fd",
    ("aggro rings", "shades"): "9cae2f63a581bd8df69e7e685bbffe2cdae58a6028f2fe80f26bced0c63f994e",
    ("aggro rings", "mini"): "3322893ccd3a3a2ec1e93efcd5e673bf1deeb45751934a037bcb7c44ed352278",
    ("xp tooltip", "synth"): "faa308a46486d0a5ae83bd1d4f5a9b2174315491b008eebcf8ea532652f5965a",
    ("xp tooltip", "shades"): "2a05770826c921803a2510da3202e50275eeab42d778fca944718b0a9c5777b3",
    ("xp tooltip", "mini"): "dc95cb354d9ae82a3d0aed25505a47bdbd461028f9d69a4770c2b123686d08c7",
    ("minimap", "synth"): "79ce79d3be5f15060ab7fc9a72eaba4c3aae80cbbbca8f66adae0e21f83b083b",
    ("minimap", "shades"): "33196bfcf92a4cc38c4a56baf0df8aae66a58edc1b8749d1f55b92140dc4d927",
    ("minimap", "mini"): "2ac518d78002ea0d5c6f47d7f61decfccd8ae7df655dcb68858eddcf0a71db6b",
    ("buff warn", "synth"): "19d9407504878fe86eeda57666f8573d1bc7938e94c9f0e1ea8d2a41974bfc41",
    ("buff warn", "mini"): "635c742021bd08824079e810e9ccc1e56a354fb7d4d4e5246212cc6d8efc74c5",
    ("five idle", "synth"): "ffe5e7c90580a45183b85689905c4a40aebfd67c803c907b31fb0c30df0aeef1",
    ("five idle", "mini"): "20db0ba3ce467fe648b7feeb8a6a596bd2ce284abdad499eefae845a7a067207",
    ("five suspended", "synth"): "c748fdd56f8c984ab84694006db139ccb7b2513954b48ba1452dd958339fb427",
    ("five suspended", "mini"): "5285e4f43ab6f509371a187be64aeb5037ab24878912cfa9657869ac271b9786",
    ("clap ready", "synth"): "0fbcdbb210b7a81efe5fe8aa30fac042561ae1485bc9014ceeaa6df5c00f532e",
    ("clap ready", "viking"): "dc564c4a8b8da046de8caba92c129ed09700a5b207ae7820dbd9c5d7fbfeb1e3",
    ("clap ready", "runestone"): "155af63fc740bed77de754f747484c97e9b660ec57bc588cf53c948c7e0ebb7b",
    ("clap ready", "ice"): "439e9836de6f01585a4d38feff349a2a5ba6cdafd58e68202feb051bef1aa609",
    ("clap ready", "fire"): "8625ed9156e16959899b70a6ea81947dedbf4c515b63f4661c96e4334fc7255a",
    ("clap ready", "mini"): "a6adca726eba8acfd9ba29de223785b3120d9a8a93082fc24fa394f301ef6e35",
    ("clap cool", "synth"): "30df55a9b0544dd1e08b281d50da053df1d56e7bc9197cccbffc9c117416fe54",
    ("clap cool", "viking"): "36a99440e9474483688d5fd0c0a7cd55700980299a7cd0882cb90ee7b0239d16",
    ("clap cool", "runestone"): "6de88cbd76a2a6e6ce0596373d71d207457c25e42f396dae24902e8b5cd61cda",
    ("clap cool", "ice"): "0ec11590e54baf51b8feee81770ae77f5fa81f1d2a5cb60a3eff3a07aaf89d78",
    ("clap cool", "fire"): "60bfe4da5355386d377ec3fb6c616a5f83a94171330fc3a6d6acfcbe4d7a5162",
    ("clap cool", "mini"): "8a2c6fad4eac9c5bf7157fc0d3d68ea94ed36b58b456f61ee992a4d0982de5a8",
    ("clap rage", "synth"): "a25335985a2a4b19f2a295c98c6700046067a7ccf98b902293c0362127b50c34",
    ("clap rage", "viking"): "36d13fdba7c922717f60a873c4abffb06215ae52d79882dcfce718cc110bbe05",
    ("clap rage", "runestone"): "0fb7533e26711fa1482e0acf888764e27bacb5feec076bd5c83199d1c2fb5802",
    ("clap rage", "ice"): "b6b4786be68afbc31c1cb87e1598a8dd3de0266c9abfb00b4c3eddf0d66f8d94",
    ("clap rage", "fire"): "887e0451776a3cba89f1d1b11658fa0fc304245203fcd00b05e8e1fd93b576d3",
    ("clap rage", "mini"): "a3d96cccdff84461d0ea615fdae683f4d062ada4f34f3ffff8ddafcf4def559e",
    ("clap stance", "synth"): "61ed0dbe1c6786e8c1d5cd7708304f937ac6d52a119a329daa38cfb9abef16eb",
    ("clap stance", "viking"): "5cf91138424294eceb8c83a68deb285f3a182918df3b4e8e5cdc1de196d22f84",
    ("clap stance", "runestone"): "27377f841ca86e22fcfff196b800636e1e657e0640c9cf52f4fd704b9c78ab66",
    ("clap stance", "ice"): "37e5fd1457bcfdaa8e8c8315c0b6a6b7961b89e59727376d7092b0d7de826a24",
    ("clap stance", "fire"): "a76289e95a9e779380aa231db3884f7c5f3983515a13bc69ca31c7d6503fd2a3",
    ("clap stance", "mini"): "858f44757c21cc73b5c7fa63e25c7d5cf9102ac4b21a03eba8c2404ce97c4f80",
    ("bags window", "synth"): "8d18ad297b7694f63f1218ae89efb12815ce41efaba6ded6ebc7c0204c77b843",
    ("bags window", "viking"): "a1270bd08e57b009a7c714e1e1aa08e26c243cc03bef0f04f1d5957eff2054cb",
    ("bags window", "runestone"): "bf34d94996804c23cd145edeeca2b564dbf9dca1fc8ea50099d72efd8eac3393",
    ("bags window", "ice"): "14bee383d2e4ce58c7e7afb5951e5bf5069e702ec4ef633b6ca06e1ceb500653",
    ("bags window", "fire"): "babe388813cef3df3ef13f602bdbc516a90385a21526608ad4e871a064ccb2ef",
    ("bags window", "mini"): "0f4d9f048fe4e6881d0f55f9c7c7b5f0c0079a231977408c2c1576e990d697b0",
    ("bags hover", "synth"): "3c0a86fa940b51eb6c5793cd6608a7c1daa5cade59e386a1dcf76d393adb7ed2",
    ("bags hover", "viking"): "03d0ea0b0a9de3a597724351e20d919683cd77e00245c052bf3779b00f048aeb",
    ("bags hover", "runestone"): "2828b174e7afcab5a128c057c9deac6586817d646d3f2bc754145dbbb04dc545",
    ("bags hover", "ice"): "c704b84d90333fda7022328e69372817c2e3bbdef54ec7d6131d78b6a6e02de0",
    ("bags hover", "fire"): "e1fb1532ad9e4c9048ff1729ab19de3327988c2e282c2868a53f1b31ab9c56e0",
    ("bags hover", "mini"): "adf3cb5b5331bb8cc600b40e4a9c68b32906c32421d412bb7afb172d631a722c",
    ("bags lit", "synth"): "a6163f59d40365030466f1f93a2e853607523a2fa55ba53bd5e30683e8c7037a",
    ("bags lit", "viking"): "261f2cf4b42d9e0e58277cedfbc18d6b46184f20600b8e1ec9a619d778b06e46",
    ("bags lit", "runestone"): "00a80e30644b9832976b18e20932588b32be29203222ea0ed6475577abfb5901",
    ("bags lit", "ice"): "ca897a71abeba0dba8343c05e1acf5acdbe910934f9adb5703d8c8bae372bcd1",
    ("bags lit", "fire"): "90f36d648e0e7379fec31a0bbc0b02bb188701077f0cc953ea905ab6c8679b13",
    ("bags lit", "mini"): "cea32987675c02edecf3f2e8df4bb456b4f01f1f746103fcfa2b2eadcf6e12d4",
    ("bags solo", "synth"): "424dec2827dbab10adc3d33d51dea12a8cb0701d26b5a1164e30229711c0c879",
    ("bags solo", "viking"): "5941d0c444b5c2f7005b692254b5b0c794a8a3ae9efb0c8d3bf3e16c6b307618",
    ("bags solo", "runestone"): "db37452bd616b37baeb0fa6b9747469d05587301cc3af4c994bdc0aea4a3f20b",
    ("bags solo", "ice"): "36bd5ef4a3e42891db4e2e1d3bc90072649f90e9cc7a8bcbbf18a12fe9b5006e",
    ("bags solo", "fire"): "d4bffe41cea7cf91b74ec85bbbd861503c1da9f585dfb7a62d20ae8cad2acdf2",
    ("bags solo", "mini"): "73b5455038959a26e29e94b649a20df82eed2bc48d2f3a8871170988ebfde722",
    ("pet dock", "synth"): "90b816dd38011a32dcb55f805c127dbd657bd9fddbdf5c2ef37c5cae9249dfa9",
    ("pet dock", "viking"): "8941b9b2feb0e5a4edc478a45202f59a9832ab8e39ac4e8942e196ae4d5b95bc",
    ("pet dock", "runestone"): "4f4265ba4f8cffb55bde0152795a4e0f453bbba8f91990333aba925604304d07",
    ("pet dock", "ice"): "68c19118c05846d67dbc18c54e58b397a1fdab3d8c6ded7cf4fb8374735cc613",
    ("pet dock", "fire"): "5ac3b573328d679a646587f422066b729a158e10d259b1140ec6c5c121ed9423",
    ("pet dock", "mini"): "c9224e081cb670406e854f37fd682105428ef49f5399e8738d8446e62d978f8f",
}


@check
def synthwave_and_the_themes_a_fix_does_not_reach_draw_every_touched_scene_as_before():
    bad = []
    for name, themes in pinned_scenes().items():
        for pick in themes:
            got = F.built_sha(scene_named(name, pick))
            if BUILT_PINS.get((name, pick)) != got:
                bad.append(f"{pick}: the {name} scene moved ({got})")
    assert not bad, "\n" + "\n".join(bad[:14]) + (f"\n... {len(bad)} in all" if len(bad) > 14 else "")


# ---- the ring rule -----------------------------------------------------------------------------------------------------------------

CHAMFER = re.compile(r"_c(\d+)\.tga$")


def ring_chamfer(entry: dict) -> int:
    """The chamfer a baked ring file is made at: the _cN of its name, 6 for the unsuffixed one."""
    m = CHAMFER.search(file_name(entry))
    return int(m.group(1)) if m else 6


def ring_faults(entries: list, pick: str) -> list:
    out = []
    for e in entries:
        if not e.get("file") or not e.get("slice") or not F.RING_FILE.match(file_name(e)):
            continue
        sl = e["slice"]
        sl = min(sl) if isinstance(sl, (list, tuple)) else sl
        want = ring_chamfer(e) + (1 if pick in WIDE else 0)
        if sl != want:
            out.append(f"{file_name(e)} sliced at {sl:g}, not {want} ({LAST.region_size(e)}{'' if e['shown'] else ', hidden'})")
        elif sl < F.corner_extent(e["file"]):
            out.append(f"{file_name(e)} sliced at {sl:g} < art corner {F.corner_extent(e['file'])} ({LAST.region_size(e)})")
    return sorted(set(out))


def every_ring_scene(pick: str) -> dict:
    out = dict(LAST.ring_scenes(pick))
    for name in NEW_SCENES:
        out[name] = NEW_SCENES[name](pick)
    return out


@check
def every_stroke_ring_of_every_scene_is_sliced_at_its_chamfer_and_one_past_it_in_the_wide_themes():
    bad = []
    for pick in ALL:
        for name, entries in every_ring_scene(pick).items():
            bad += [f"{pick} {name}: {line}" for line in ring_faults(entries, pick)]
    assert not bad, "\n" + "\n".join(bad[:18]) + (f"\n... {len(bad)} in all" if len(bad) > 18 else "")


# ---- the glow scale ----------------------------------------------------------------------------------------------------------------

# the halo files of a ring: the cut and slice glows, the LED readouts' soft copies (not the round and edge glows, which are dots,
# coins and caret halos with their own strengths)
GLOW_FILE = re.compile(r"^(slice_cut2_glow(_c\d+)?|slice_glow|led_glow|led_segment_glow(_tall)?)\.tga$")
# the pet dock's halo is built of edge and corner strips: in that scene alone they are a halo (elsewhere they are dot and coin glows)
DOCK_STRIPS = re.compile(r"^glow_(edge|corner|corner_cut)\.tga$")


def is_halo(name: str, e: dict) -> bool:
    f = file_name(e)
    return bool(GLOW_FILE.match(f) or (name == "pet dock" and DOCK_STRIPS.match(f)))
SCALE = 0.33
MARK = "    Theme.fx = resolved.fx\n"


@contextlib.contextmanager
def glow_scale_taken_away():
    """ThemeTokens.lua read with the picked theme's glow scale removed: the same scene then draws every glow at its plain alpha, the
    reference a scaled one is held to."""
    real = Path.read_text

    def patched(self, *args, **kwargs):
        text = real(self, *args, **kwargs)
        if self.name == "ThemeTokens.lua":
            assert MARK in text, "ThemeTokens.lua no longer assigns Theme.fx the way this check patches"
            text = text.replace(MARK, MARK + "    Theme.fx.glowScale = nil\n", 1)
        return text

    Path.read_text = patched
    try:
        yield
    finally:
        Path.read_text = real


def lit_alpha(e: dict) -> float:
    vc = e.get("vc")
    a = vc[3] if vc and len(vc) > 3 else 1
    return a * (e["alpha"] if e.get("alpha") is not None else 1)


def halos(entries: list, hidden_too: bool, name: str = "") -> list:
    return [e for e in entries if is_halo(name, e) and (hidden_too or e.get("shown"))]


# every scene whose halos this pass scales: (name, hidden regions count too). The pet panel's red twin waits at alpha 0 until the
# pet is hurt, so its halo is judged on the region, not on being shown.
GLOW_SCENES = (
    ("clap ready", False), ("clap cool", False), ("clap rage", False), ("clap stance", False),
    ("buff warn", False), ("five idle", False), ("five suspended", False),
    ("bags window", False), ("bags hover", False), ("bags lit", False), ("bags solo", False),
    ("pet dock", True),
)


def fresh(name: str, pick: str) -> list:
    """The scene built again, outside every cache (the scale taken away is a different world)."""
    for key in [k for k in _BUILT if k[-1] == pick]:
        del _BUILT[key]
    return scene_named(name, pick)


@check
def every_halo_follows_the_themes_glow_scale_in_shades():
    bad = []
    seen = 0
    for name, hidden_too in GLOW_SCENES:
        scaled = fresh(name, "shades")
        with glow_scale_taken_away():
            plain = fresh(name, "shades")
        for key in [k for k in _BUILT if k[-1] == "shades"]:
            del _BUILT[key]      # the reference world must not leak into a later check
        assert len(scaled) == len(plain), (name, "the scaled and the reference scene differ in size", len(scaled), len(plain))
        for a, b in zip(scaled, plain):
            if not is_halo(name, a) or not (hidden_too or a.get("shown")):
                continue
            ref, got = lit_alpha(b), lit_alpha(a)
            if ref < 0.0005:
                continue
            seen += 1
            if abs(got - ref * SCALE) > 0.003:
                bad.append(f"{name}: {file_name(a)} at {got:.3f}, plain {ref:.3f} (a third is {ref * SCALE:.3f}) ({LAST.region_size(a)})")
    assert seen > 12, f"only {seen} halos were judged: the scenes lost their glows"
    assert not bad, "\n" + "\n".join(sorted(set(bad))[:20])


@check
def no_halo_is_lit_where_the_theme_draws_none():
    bad = []
    for pick in ("viking", "runestone", "mini"):
        for name, hidden_too in GLOW_SCENES:
            for e in halos(scene_named(name, pick), False, name):
                if lit_alpha(e) > 0.0005:
                    bad.append(f"{pick} {name}: {file_name(e)} lit at {lit_alpha(e):.3f} ({LAST.region_size(e)})")
    assert not bad, "\n" + "\n".join(sorted(set(bad))[:12])


# ---- the sites a scene cannot reach (source guards) -------------------------------------------------------------------------------


def function_text(path: str, header: str) -> str:
    text = (ADDON / path).read_text(encoding="utf-8")
    start = text.index(header)
    end = text.index("\nend\n", start)
    return text[start:end]


@check
def the_buff_tabs_cover_ring_is_sliced_like_its_tile_ring():
    """CoverSlot draws the lit ring over the tile's own, which SkinButton slices at Theme.RingMargin (tools/buffbar-harness.py compares
    the two margins under Synthwave; the engine's slot frame is not in a recorded scene)."""
    body = function_text("Modules/ActionBars/BuffTab.lua", "local function CoverSlot(tile, part)")
    flat = body.replace(" ", "")
    assert "chamfer=skinandskin.chamfer" in flat and "chamfer=FS.Theme.RingMargin(chamfer)" in flat, \
        "the cover ring is not sliced at Theme.RingMargin of the tile's chamfer"
    assert flat.rstrip().endswith("chamfer)"), "the cover ring layer does not take the margin the guard checked"


@check
def the_pet_frames_own_red_edge_halo_takes_the_glow_scale():
    """EnsureLowHealthEdge builds the red ring of a pet panel with no PetDock (the real PetFrame needs a pet and the whole client); the
    scene of the dock chrome covers PetDock's own twin."""
    body = function_text("Modules/Pet/PetFrame.lua", "function EnsureLowHealthEdge()")
    line = next(ln for ln in body.splitlines() if "fsSkin.glow:SetVertexColor" in ln)
    alpha = line.rsplit(",", 1)[1].strip().rstrip(")")
    assert "GlowScaled" in line or any(ln.strip().startswith(f"local {alpha} =") and "GlowScaled" in ln for ln in body.splitlines()), line


# ---- the files of this pass ----------------------------------------------------------------------------------------------------------

CHANGED = (
    "forever-stuwave/Modules/CombatHud/CombatHud.lua", "forever-stuwave/Modules/CombatHud/GunsightShaman.lua",
    "forever-stuwave/Modules/CombatHud/GunsightDots.lua", "forever-stuwave/Modules/ActionBars/BuffTab.lua",
    "forever-stuwave/Modules/ActionBars/FiveSecondTab.lua", "forever-stuwave/Modules/ActionBars/AmmoTab.lua",
    "forever-stuwave/Modules/ActionBars/ThunderClapTab.lua", "forever-stuwave/Modules/ActionBars/TotemDial.lua",
    "forever-stuwave/Modules/ActionBars/TotemBar.lua", "forever-stuwave/Modules/Minimap/Minimap.lua",
    "forever-stuwave/Modules/UnitFrames/FrameExtras.lua", "forever-stuwave/Modules/UnitFrames/RaidFrames.lua",
    "forever-stuwave/Modules/DataBars/XPBar.lua", "forever-stuwave/Modules/Bags/Bags.lua", "forever-stuwave/Modules/Tracker/Tracker.lua",
    "forever-stuwave/Modules/Pet/PetFrame.lua", "forever-stuwave/Modules/Pet/PetDock.lua", "tools/ironrings-harness.py",
)


@check
def no_dash_in_the_files_of_this_pass_and_the_toc_stays_crlf():
    for rel in CHANGED:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for ch, what in ((chr(0x2014), "an em dash"), (chr(0x2013), "an en dash")):
            assert ch not in text, f"{rel} has {what}"
    toc = (ADDON / "forever-stuwave.toc").read_bytes()
    assert toc.count(b"\r\n") == toc.count(b"\n"), "the toc has a bare LF line"


# ---- renders: the corner of every ring this pass touches, enlarged ---------------------------------------------------------------------

SHEET_SCENES = ("combat hud", "shaman module", "aggro rings", "xp tooltip", "buff warn", "five idle", "minimap", "pet dock")
CORNER = 16
ZOOM = 14


def corner_tiles(pick: str) -> list:
    """The top left corner of each distinct ring (file, size) of the sheet scenes, enlarged, over the terrain. A hidden ring is drawn
    as if shown: its corner is what the player sees the moment it is."""
    tiles, seen = [], set()
    for name in SHEET_SCENES:
        for e in scene_named(name, pick):
            if not e.get("file") or not e.get("slice") or not F.RING_FILE.match(file_name(e)) or not e.get("w") or not e.get("h"):
                continue
            key = (name, file_name(e), round(e["w"]), round(e["h"]))
            if key in seen:
                continue
            seen.add(key)
            sl = e["slice"]
            sl = min(sl) if isinstance(sl, (list, tuple)) else sl
            # Only the top left CORNER units are drawn, so the region is drawn at most 64 units a side: the renderer draws a
            # region whole at ZOOM before it crops, and a full screen ring (the XP tooltip's, 2560 x 1440) at 14x took 8 GB.
            shown = dict(e, shown=True, w=min(e["w"], 64), h=min(e["h"], 64))
            im = S.render_region([shown], (int(e["l"]) - 3, int(e["t"]) - 3, CORNER, CORNER), ZOOM).convert("RGBA")
            tiles.append(LAST.tile(im, f"{name} {file_name(e)[11:-4]} {round(e['w'])}x{round(e['h'])} m{sl:g}"))
    return tiles


def write_sheets(prefix: str) -> list:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    for pick in ("ice", "fire", "viking", "shades"):
        path = PREVIEW_DIR / f"{prefix}-corners-{pick}.png"
        S.sheet(corner_tiles(pick), 4).save(path)
        out.append(path)
    return out


@check
def a_corner_sheet_renders_for_the_four_themes_that_matter():
    for path in write_sheets("after"):
        assert path.stat().st_size > 2000, path


# ---- main ----------------------------------------------------------------------------------------------------------------------------


def main() -> int:
    if "--pins" in sys.argv:
        print("BUILT_PINS = {")
        for name, themes in pinned_scenes().items():
            for pick in themes:
                print(f'    ("{name}", "{pick}"): "{F.built_sha(scene_named(name, pick))}",')
        print("}")
        return 0
    if "--renders" in sys.argv:
        prefix = sys.argv[sys.argv.index("--renders") + 1]
        for path in write_sheets(prefix):
            print(path)
        return 0
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, S.LuaError, FileNotFoundError, KeyError, IndexError, ValueError, StopIteration, TypeError) as err:
            import traceback

            text = str(err)[:1500] if isinstance(err, AssertionError) else traceback.format_exc()[-1500:]
            print(f"FAIL  {fn.__name__}: {text}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
