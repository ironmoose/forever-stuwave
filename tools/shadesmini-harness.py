#!/usr/bin/env python3
"""Checks for the review of the Shades and Minimalist themes: the glow and the motion each one keeps.

Runs the real Theme / ThemeTokens / ThemeChromeData / ThemeMaterials files and the real module files headless against the
RECORDING stub of the client, through the supports and scenes of the iron passes (tools/ironhud_support.py, ironbars_support.py,
ironrest_support.py, ironbags_support.py, mailiron_support.py, themeiron_support.py: every texture keeps its file, anchors, size,
tint, blend and animation groups; NOT the client). The dump also carries whether a region was muted by Theme.MuteGlow, so a glow
that is built hidden, or that a state will show later (a cast lock in, an incoming heal), is judged by what it can ever draw.

  * MINIMALIST draws no glow, no scanline raster and no flash anywhere: every region with a glow file name or an ADD blend is muted
    or drawn at no alpha, in every scene of every pass, in both corner shapes; the one exception is the hover and pressed
    brighten of a key (slice_cut2_fill, an interaction state, not a glow)
  * MINIMALIST's cast engine plays its reduced motion run, with no caret glow, no burst and no outline flare
  * SHADES draws every glow at its glow strength (Theme.fx.glowScale, a third): in every scene, each glow file's strongest alpha
    is at most 0.34 of what Synthwave draws for it (the coin dots of the bags are the item, not a glow, and are listed)
  * SHADES' cast engine scales the caret glow, the burst and the lock in and hold glows
  * SYNTHWAVE stays pixel identical (every scene pinned) and so do the cast engine numbers of Synthwave and of the themes this
    review does not change (Viking, Runestone, Ice, Fire)
  * no em dash and no en dash in the files this review changed

    python3 tools/shadesmini-harness.py
    python3 tools/shadesmini-harness.py --pins                      (prints the Synthwave scene pins)
    python3 tools/shadesmini-harness.py --dump FILE PICK [PICK ...] (writes every scene's hash for the picks, a baseline to compare)
    python3 tools/shadesmini-harness.py --compare FILE              (lists the scenes whose hash moved against a --dump file)
    python3 tools/shadesmini-harness.py --renders DIR               (writes the sheets of the scenes this review changed)

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"
PREVIEW_DIR = ROOT / "debug" / "shades-mini-review-2026-11-29"


def _load(name: str, file: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


IH = _load("ironhud_support", "ironhud_support.py")       # the HUD and skin scenes (and the World that builds a module)
IB = _load("ironbars_support", "ironbars_support.py")     # the action bars and the console
TI = _load("themeiron_support", "themeiron_support.py")   # the chat, plates, unit frames and the recording dump
IR = _load("ironrest_support", "ironrest_support.py")     # the rest of the surfaces
IG = _load("ironbags_support", "ironbags_support.py")     # the bags and the bank
MI = _load("mailiron_support", "mailiron_support.py")     # the mail windows

# the dumps also say whether a region went through Theme.MuteGlow (the pins leave the key out, so they do not move)
for _module, _name in ((TI, "DUMP"), (IR, "FAST_DUMP")):
    _lua = getattr(_module, _name)
    if "muted = t.fsGlowMuted" not in _lua:
        setattr(_module, _name, _lua.replace("owner = f.name or f.tag }", "owner = f.name or f.tag, muted = t.fsGlowMuted }"))

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


PICKS = {
    "synth": ("synth", None), "viking": ("viking", None), "runestone": ("runestone", None), "classic": ("classic", None), "keep": ("keep", None), "tome": ("tome", None), "ice": ("ice", None),
    "fire": ("fire", None), "shades": ("shades", None), "mini": ("mini", None), "minisq": ("mini", {"square": True}),
}
GLOW_SCALE = 0.33


# ---- the scenes ---------------------------------------------------------------------------------------------------------------


def chat_scene(p, t):
    lua = TI.chat_world(p, t)
    TI.build_chat(lua)
    return lua, TI.dump(lua, "UIParent")


def plate_scene(p, t):
    lua = TI.plate_world(p, True, t)
    return lua, TI.dump(lua, "UIParent")


def scene_list() -> list:
    out: list = []

    def add(name, fn):
        out.append((name, fn))

    for st in (None, "hover", "pressed"):
        add(f"hud.menu.{st}", lambda p, t, st=st: IH.menu_scene(p, t, state=st))
    for h in (None, "you"):
        add(f"hud.keys.{h}", lambda p, t, h=h: IH.keys_scene(p, t, hover=h))
    add("hud.popups", lambda p, t: IH.popups_scene(p, t))
    for st in ("ready", "cool", "rage", "stance"):
        add(f"hud.clap.{st}", lambda p, t, st=st: IH.clap_scene(p, st, t))
    for look in ("framed", "mini"):
        add(f"hud.ctab.{look}", lambda p, t, look=look: IH.classtab_scene(p, look, t))
    for k in ("STUN", "SILENCE", "ROOT"):
        add(f"hud.loc.{k}", lambda p, t, k=k: IH.loc_scene(p, k, t))
    for im in ("warn", "ok"):
        add(f"hud.buff.{im}", lambda p, t, im=im: IH.buff_scene(p, im, t))
    for st in ("idle", "susp"):
        add(f"hud.five.{st}", lambda p, t, st=st: IH.five_scene(p, st, t))
    add("hud.loot", lambda p, t: IH.loot_scene(p, t))
    add("hud.hud", lambda p, t: IH.hud_scene(p, t))
    add("hud.banner", lambda p, t: IH.banner_scene(p, t))
    add("hud.cast", lambda p, t: IH.cast_scene(p, t))
    add("hud.petcast", lambda p, t: IH.petcast_scene(p, t))
    add("bars.keys", lambda p, t: IB.keys_scene(p))
    add("bars.stance", lambda p, t: IB.stance_scene(p))
    add("bars.console", lambda p, t: IB.console_scene(p))
    add("bars.frames", lambda p, t: IB.frames_scene(p))
    for name in IR.SCENES:
        add(f"rest.{name}", lambda p, t, name=name: IR.build_scene(name, "minisq" if (t and t.get("square")) else p))
    add("bags.window", lambda p, t: IG.window_scene(p, t))
    add("bags.bank", lambda p, t: IG.bank_scene(p, t))
    add("bags.solo", lambda p, t: IG.solo_scene(p, t))
    add("bags.bar", lambda p, t: IG.bar_scene(p, t))
    for kind in ("inbox", "letter", "send"):
        add(f"mail.{kind}", lambda p, t, kind=kind: MI.scene(p, kind, t))
    add("chat", chat_scene)
    add("plate", plate_scene)
    add("tiframes", lambda p, t: TI.frames_scene(p, t))
    add("tipanel", lambda p, t: TI.panel_scene(p, t))
    add("tiraid", lambda p, t: TI.raid_scene(p, t))
    add("tipet", lambda p, t: TI.pet_scene(p, t))
    add("tiwell", lambda p, t: TI.well_scene(p, t))
    return out


def entry_lists(result) -> list:
    lists = []
    for item in result if isinstance(result, tuple) else (result,):
        if isinstance(item, list) and item and isinstance(item[0], dict):
            lists.append(item)
    return lists


_CACHE: dict = {}


def scene_lists(name: str, pick: str) -> list:
    """The entry lists of one scene under one pick (built once per process)."""
    key = (name, pick)
    if key not in _CACHE:
        fn = dict(scene_list())[name]
        p, t = PICKS[pick]
        _CACHE[key] = entry_lists(fn(p, t))
    return _CACHE[key]


def scene_names() -> list:
    return [name for name, _ in scene_list()]


def file_name(e: dict) -> str:
    f = e.get("file")
    return Path(f.replace("\\", "/")).name if isinstance(f, str) else ""


def alpha_of(e: dict) -> float:
    a = 1.0
    vc = e.get("vc")
    if vc and len(vc) >= 4 and vc[3] is not None:
        a *= vc[3]
    if e.get("alpha") is not None:
        a *= e["alpha"]
    col = e.get("color")
    if col and len(col) >= 4 and col[3] is not None:
        a *= col[3]
    return a


def drawn_alpha(e: dict) -> float:
    """What a region can ever draw: nothing when Theme.MuteGlow took it (hidden for good), else its tint and alpha."""
    return 0.0 if e.get("muted") else alpha_of(e)


GLOW_WORDS = ("glow", "halo", "bloom", "burst")


def is_glow(e: dict) -> bool:
    name = file_name(e).lower()
    return any(w in name for w in GLOW_WORDS)


def is_scan(e: dict) -> bool:
    name = file_name(e).lower()
    return "scanline" in name or "raster" in name


# ---- the Synthwave pins ---------------------------------------------------------------------------------------------------------


def entries_sha(entries: list) -> str:
    """themeiron_support.scene_sha, for a dump that may carry no depth or order (the mail windows' own)."""
    import hashlib
    shown = [e for e in entries if e.get("shown", True)]
    shown.sort(key=lambda e: (e.get("depth", 0), TI.LAYER_ORDER.get(e.get("layer"), 2), e.get("sub", 0), e.get("order", 0)))
    text = "\n".join("|".join(TI._num(e.get(key)) for key in TI.SCENE_KEYS) for e in shown)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def scene_pin(name: str, pick: str) -> str:
    """The first 14 hex digits of the hash of every list a scene returns (what the client would draw, hidden regions left out)."""
    import hashlib
    parts = "".join(entries_sha(lst) for lst in scene_lists(name, pick))
    return hashlib.sha256(parts.encode("utf-8")).hexdigest()[:14]


# What Synthwave drew before this review: scene_pin(scene, "synth").
SYNTH_PINS = {
    "hud.menu.None": "87277a71009e8c",
    "hud.menu.hover": "9897e78f70e7cd",
    "hud.menu.pressed": "48c1caf0e5b115",
    "hud.keys.None": "8aab9d7df3e6a9",
    "hud.keys.you": "fd0e87114c72f3",
    "hud.popups": "2914d4cb7e87b2",
    "hud.clap.ready": "42e5d124d697a3",
    "hud.clap.cool": "58c3c6bec1ac9e",
    "hud.clap.rage": "9c2e6d38123dd3",
    "hud.clap.stance": "6d84c7b9a1cd5b",
    "hud.ctab.framed": "ab3db9066850fd",
    "hud.ctab.mini": "f9f48ba1ed1804",
    "hud.loc.STUN": "997ea755ddc77f",
    "hud.loc.SILENCE": "3d23aac81f2720",
    "hud.loc.ROOT": "fafdb1f6375893",
    "hud.buff.warn": "93ef0c408168eb",
    "hud.buff.ok": "db087476ab7cf6",
    "hud.five.idle": "b52d3e28766339",
    "hud.five.susp": "b52d3e28766339",
    "hud.loot": "d1aa737a23658e",
    "hud.hud": "9080805481cee0",
    "hud.banner": "02435c2fb5cc85",
    "hud.cast": "68b0e767ca6b3d",
    "hud.petcast": "26343c56a4a78a",
    "bars.keys": "54fa0a3fef1374",
    "bars.stance": "d3931b83572201",
    "bars.console": "42fd61adfd97b6",
    "bars.frames": "00c4338e372b31",
    "rest.minimap": "3667a977d7c1ae",
    "rest.bars": "0f8b8ab0665b51",
    "rest.aura": "3ea945a22a6b84",
    "rest.pet": "84c2daedba6d21",
    "rest.bugreport": "8f0e22c8bc2034",
    "rest.combo": "4e0489d1e39b2c",
    "rest.plates": "88c68c3def1dec",
    "bags.window": "3167f3c848d43f",
    "bags.bank": "381d5d967f5f0b",
    "bags.solo": "60fe2e6bda1389",
    "bags.bar": "c795f1aa154955",
    "mail.inbox": "7751c1b344e784",
    "mail.letter": "d1ca16d23b8f4e",
    "mail.send": "958e181d1a7a25",
    "chat": "afeb51591d5c4d",
    "plate": "e5205f2bb51756",
    "tiframes": "00c4338e372b31",
    "tipanel": "e381b5dca9550c",
    "tiraid": "3bb00bedccbbbf",
    "tipet": "50fe7d50921713",
    "tiwell": "3156a39a5692bd",
}


@check
def synthwave_draws_every_scene_as_it_drew_it():
    if not SYNTH_PINS:
        raise AssertionError("no Synthwave pins recorded: run with --pins")
    moved = []
    for name in scene_names():
        got = scene_pin(name, "synth")
        if SYNTH_PINS.get(name) != got:
            moved.append(f"{name} ({got})")
    assert not moved, "synth: the scene moved: " + ", ".join(moved)


# ---- the cast engine ------------------------------------------------------------------------------------------------------------

RUN_INFO = r"""
function __runinfo(r)
    local function a(t) return t and t.vc and t.vc[4] or -1 end
    local function m(t) return (t and t.fsGlowMuted) and 1 or 0 end
    return table.concat({
        "reduced=" .. (r.reducedMotion and 1 or 0), "flare=" .. (r.flareTarget and 1 or 0),
        "glow=" .. a(r.glow), "glowM=" .. m(r.glow), "burst=" .. a(r.burst), "burstM=" .. m(r.burst),
        "gb=" .. a(r.glowBurst), "gbM=" .. m(r.glowBurst), "hg=" .. a(r.holdGlow), "hgM=" .. m(r.holdGlow),
    }, ";")
end
"""


def parse_info(text) -> dict:
    return {k: float(v) for k, v in (kv.split("=") for kv in str(text).split(";"))}


def player_run_info(pick: str) -> dict:
    p, t = PICKS[pick]
    lua, _, _ = IH.cast_scene(p, t)
    lua.execute(RUN_INFO)
    return parse_info(lua.eval("__runinfo(FS.playerCastBar.run)"))


def pet_run_info(pick: str) -> dict:
    """The pet cast bar's engine run, caught as the real PetCastBar.lua builds it."""
    p, t = PICKS[pick]
    w = IH.World(p, t)
    w.lua.execute(RUN_INFO)
    w.lua.execute('PET_SLOT = __fake("Frame", nil, UIParent, 400, 300, 200, 26) FS.PetFrame = { castSlot = PET_SLOT }')
    w.load(["Core/ChevronCastBar"])
    w.lua.execute(
        "local create = FS.ChevronCastBar.Create "
        "FS.ChevronCastBar.Create = function(...) local r = create(...) CAUGHT = r return r end"
    )
    w.load(["Modules/Pet/PetCastBar"])
    w.swap()
    assert not w.errors, w.errors
    w.lua.execute("__fire('PLAYER_LOGIN')")
    return parse_info(w.lua.eval("__runinfo(CAUGHT)"))


def near(a: float, b: float, eps: float = 1e-3) -> bool:
    return abs(a - b) <= eps


RUNS = (("player", player_run_info), ("pet", pet_run_info))


@check
def the_cast_engine_of_synthwave_and_the_untouched_themes_draws_what_it_drew():
    for pick in ("synth", "viking", "runestone", "ice", "fire"):
        for label, fn in RUNS:
            info = fn(pick)
            where = f"{pick} {label} cast bar"
            assert info["reduced"] == 0 and info["flare"] == 1, (where, info)
            assert near(info["glow"], 0.9) and near(info["burst"], 1.0), (where, info)
            assert info["glowM"] == 0 and info["burstM"] == 0, (where, info)
            assert near(info["gb"], 1.0) and near(info["hg"], 1.0), (where, info)


@check
def minimalist_cast_engine_plays_reduced_motion_with_no_glow_burst_or_flare():
    for pick in ("mini", "minisq"):
        for label, fn in RUNS:
            info = fn(pick)
            where = f"{pick} {label} cast bar"
            assert info["reduced"] == 1, (where, "reduced motion", info)
            assert info["flare"] == 0, (where, "outline flare", info)
            assert info["glow"] <= 0.001 or info["glowM"] == 1, (where, "caret glow", info)
            assert info["burst"] <= 0.001 or info["burstM"] == 1, (where, "burst", info)
            assert info["gbM"] == 1 and info["hgM"] == 1, (where, "lock in and hold glow", info)


@check
def shades_cast_engine_scales_the_caret_glow_the_burst_and_the_halos():
    for label, fn in RUNS:
        info = fn("shades")
        where = f"shades {label} cast bar"
        assert info["reduced"] == 0 and info["flare"] == 1, (where, info)
        assert near(info["glow"], 0.9 * GLOW_SCALE), (where, "caret glow", info)
        assert near(info["burst"], GLOW_SCALE), (where, "burst", info)
        assert near(info["gb"], GLOW_SCALE) and near(info["hg"], GLOW_SCALE), (where, "lock in and hold glow", info)


# ---- Minimalist: no glow, no raster, anywhere ------------------------------------------------------------------------------------

# An ADD region Minimalist keeps: the brighten of a hovered or pressed key (an interaction state, not a glow).
MINI_ADD_OK = {"slice_cut2_fill.tga"}
# A glow region Minimalist builds but never draws: the Console's baked halo is hidden at every seating (ThemeMaterials.SeatConsole,
# which runs after the Console's own seat shows it), so the dump holds it hidden with its untouched tint.
MINI_HIDDEN_OK = {("bars.console", "console_glow_c14.tga")}


@check
def minimalist_draws_no_glow_and_no_scanline_raster_in_any_scene():
    bad = []
    for pick in ("mini", "minisq"):
        for name in scene_names():
            for lst in scene_lists(name, pick):
                for e in lst:
                    a = drawn_alpha(e)
                    if a <= 0.001:
                        continue
                    fn = file_name(e)
                    glow = is_glow(e) or is_scan(e) or (e.get("blend") == "ADD" and fn not in MINI_ADD_OK)
                    if glow and not e.get("shown", True) and (name, fn) in MINI_HIDDEN_OK:
                        continue
                    if glow:
                        bad.append(f"{pick} {name}: {fn or 'solid'} a={a:.2f}{'' if e.get('shown', True) else ' (hidden now)'}")
    seen = sorted(set(bad))
    assert not seen, "Minimalist still draws:\n  " + "\n  ".join(seen[:40]) + (f"\n  ... {len(seen)} in all" if len(seen) > 40 else "")


# ---- Shades: every glow at its glow strength -----------------------------------------------------------------------------------------

# A glow file that is the content and not a glow in these scenes: the coin dots of the money line (the file is the round dot).
# The two screw heads of the Console are the same round dot, hardware drawn in the plate's ink and not a light.
SHADES_GLOW_OK = {("bags.window", "glow_round.tga"), ("bags.bank", "glow_round.tga"), ("bags.solo", "glow_round.tga"),
                  ("bars.console", "glow_round.tga")}


def untinted_placeholder(e: dict) -> bool:
    """A hidden region nobody has tinted yet (the engine default white at alpha 1): its owner colours it when it shows it."""
    return not e.get("shown", True) and list(e.get("vc") or []) == [1, 1, 1, 1]


def strongest(entries_lists, picker) -> dict:
    out: dict = {}
    for lst in entries_lists:
        for e in lst:
            if picker(e) and not untinted_placeholder(e):
                fn = file_name(e)
                out[fn] = max(out.get(fn, 0.0), drawn_alpha(e))
    return out


@check
def shades_draws_every_glow_at_its_glow_strength():
    bad = []
    for name in scene_names():
        syn = strongest(scene_lists(name, "synth"), is_glow)
        sha = strongest(scene_lists(name, "shades"), is_glow)
        for fn, a in sha.items():
            if a <= 0.001 or (name, fn) in SHADES_GLOW_OK:
                continue
            ref = syn.get(fn)
            if ref is None:
                bad.append(f"{name}: {fn} a={a:.3f} (Synthwave has none)")
            elif a > ref * 0.34 + 1e-6:
                bad.append(f"{name}: {fn} a={a:.3f} vs Synthwave {ref:.3f} (x{a / ref:.2f})")
    assert not bad, "Shades draws a glow past its strength:\n  " + "\n  ".join(bad[:40]) + (f"\n  ... {len(bad)} in all" if len(bad) > 40 else "")


# ---- the pieces that only Minimalist drops, and the glows that state tints --------------------------------------------------------

PROBE_MUTE = r"""
(function()
    local tex = CreateFrame("Frame"):CreateTexture()
    tex:SetVertexColor(1, 1, 1, 0.6)
    FS.Theme.MuteMinimal(tex)
    tex:SetVertexColor(1, 1, 1, 0.6)
    tex:Show()
    return (tex.fsGlowMuted and 1 or 0) + ((tex:IsShown() and 1 or 0) * 10)
end)()
"""


@check
def mute_minimal_takes_the_piece_from_minimalist_and_from_no_other_theme():
    got = {}
    for pick in PICKS:
        p, t = PICKS[pick]
        w = IH.World(p, t)
        w.swap()
        assert not w.errors, (pick, w.errors)
        got[pick] = int(w.lua.eval(PROBE_MUTE))
    for pick in ("mini", "minisq"):
        assert got[pick] == 1, (pick, "muted and kept hidden", got)
    for pick in ("synth", "viking", "runestone", "ice", "fire", "shades"):
        assert got[pick] == 10, (pick, "untouched", got)


# Where a state paints a glow after its build (a dispel, an incoming heal, a hover, a class), the file tints it through the theme's
# glow strength; the dumps cannot show it (the region is hidden or untinted until the state comes), so the source is read.
STATE_GLOWS = {
    "Modules/UnitFrames/PartyFrames.lua": ["FS.Theme.GlowScaled(RAIL_HALO_ALPHA)", "FS.Theme.GlowScaled(HEAL_GLOW_ALPHA)", "FS.Theme.MuteMinimal(tex)", "FS.Theme.MuteMinimal(glow)"],
    "Modules/UnitFrames/UnitFrames.lua": ["GlowA(alpha)", "GlowA(0.45)", "GlowA(0.6)", "FS.Theme.MuteMinimal(healGlow)"],
    "Modules/UnitFrames/RaidFrames.lua": ["FS.Theme.GlowScaled(TICK_GLOW_ALPHA)", "FS.Theme.MuteMinimal(halo)"],
    "Modules/DataBars/XPBar.lua": ["GlowA(HEAD_GLOW_ALPHA)", "GlowA(0.55)"],
    "Modules/Chat/ChatTabs.lua": ["Chat.GlowA(isActive and 0.95 or TAB_IDLE_GLOW_ALPHA)", "Chat.GlowA(SOCIAL_GLOW_ALPHA)", 'Chat.RasterA(SOCIAL_RASTER_ALPHA)'],
    "Modules/Chat/ChatEditBox.lua": ["Chat.GlowA(0.55)"],
    "Modules/ActionBars/Console.lua": ["Theme.MuteMinimal(parts.screws[i].disc)", "Theme.MuteMinimal(parts.screws[i].slash)"],
    "Core/FrameHelpers.lua": ["Theme.MuteMinimal(spark)"],
}


@check
def state_painted_glows_tint_through_the_glow_strength_and_minimalist_drops_its_own():
    missing = []
    for rel, needles in STATE_GLOWS.items():
        text = (ADDON / rel).read_text(encoding="utf-8")
        for needle in needles:
            if needle not in text:
                missing.append(f"{rel}: {needle}")
    assert not missing, "not found:\n  " + "\n  ".join(missing)


# ---- the files this review changed ---------------------------------------------------------------------------------------------------

CHANGED = [
    "tools/shadesmini-harness.py",
    "tools/themecov3-harness.py",
    "forever-stuwave/Core/ChevronCastBar.lua",
    "forever-stuwave/Core/FrameHelpers.lua",
    "forever-stuwave/Core/Theme.lua",
    "forever-stuwave/Modules/ActionBars/Console.lua",
    "forever-stuwave/Modules/CastBars/CastBars.lua",
    "forever-stuwave/Modules/Chat/ChatCore.lua",
    "forever-stuwave/Modules/Chat/ChatEditBox.lua",
    "forever-stuwave/Modules/Chat/ChatTabs.lua",
    "forever-stuwave/Modules/CombatHud/GunsightTape.lua",
    "forever-stuwave/Modules/DataBars/XPBar.lua",
    "forever-stuwave/Modules/Pet/PetCastBar.lua",
    "forever-stuwave/Modules/UnitFrames/PartyFrames.lua",
    "forever-stuwave/Modules/UnitFrames/RaidFrames.lua",
    "forever-stuwave/Modules/UnitFrames/UnitFrames.lua",
]


@check
def no_em_dash_and_no_en_dash_in_the_changed_files():
    for rel in CHANGED:
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert chr(0x2014) not in text and chr(0x2013) not in text, rel


# ---- the dev tools: a baseline of every scene's hash, and a comparison --------------------------------------------------------------


def write_dump(path: str, picks: list) -> None:
    data = {pick: {name: scene_pin(name, pick) for name in scene_names()} for pick in picks}
    Path(path).write_text(json.dumps(data, indent=1), encoding="utf-8")
    print("wrote", path)


def compare(path: str) -> int:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    moved = 0
    known = set(scene_names())
    for pick, scenes in data.items():
        for name, want in scenes.items():
            if name not in known:
                continue
            got = scene_pin(name, pick)
            if got != want:
                moved += 1
                print(f"moved: {pick} {name}")
    print(f"{moved} scene(s) moved")
    return 0


# The scenes this review moved, drawn for the picks it touches (and Synthwave beside them): a sheet per scene and pick.
RENDER_SCENES = ("bars.console", "hud.cast", "hud.petcast", "tiframes", "tiraid", "rest.pet", "chat")
RENDER_PICKS = ("synth", "shades", "mini", "minisq")


def write_renders(outdir: str) -> None:
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    for name in RENDER_SCENES:
        for pick in RENDER_PICKS:
            ents = [e for lst in scene_lists(name, pick) for e in lst]
            drawn = [e for e in ents if e.get("shown", True) and e.get("w") and e.get("h") and e.get("l") is not None]
            if not drawn:
                print("nothing drawn:", name, pick)
                continue
            left = min(e["l"] for e in drawn)
            top = min(e["t"] for e in drawn)
            right = max(e["l"] + e["w"] for e in drawn)
            bottom = max(e["t"] + e["h"] for e in drawn)
            pad = 6
            region = tuple(int(round(v)) for v in (max(0, left - pad), max(0, top - pad),
                                                    min(right - left + 2 * pad, 2600), min(bottom - top + 2 * pad, 1450)))
            scale = 2 if region[2] * region[3] <= 900 * 500 else 1
            img = TI.render_region(ents, region, scale)
            path = out / f"{name}-{pick}.png"
            img.save(path)
            print(path, img.size)


def main(argv: list) -> int:
    if argv[:1] == ["--renders"]:
        write_renders(argv[1] if len(argv) > 1 else str(PREVIEW_DIR / "after"))
        return 0
    if argv[:1] == ["--pins"]:
        print("SYNTH_PINS = {")
        for name in scene_names():
            print(f'    "{name}": "{scene_pin(name, "synth")}",')
        print("}")
        return 0
    if argv[:1] == ["--dump"]:
        write_dump(argv[1], argv[2:])
        return 0
    if argv[:1] == ["--compare"]:
        return compare(argv[1])
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except Exception as err:  # noqa: BLE001 - a check fails by raising, whatever the world raised
            print(f"FAIL  {fn.__name__}: {str(err)[:1500]}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
