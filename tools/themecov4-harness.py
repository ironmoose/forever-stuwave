#!/usr/bin/env python3
"""Checks for the Synthwave colours that leaked through a picked theme: the Console plate and its keys, the chat badges and tab
outline, the micro strip, the REGEN well, the totem dial, the party, raid and unit frame grounds, the Gunsight class palettes.

Runs the real Theme.lua, Layout.lua, Config.lua and ThemeTokens.lua headless (the themetokens harness's world), then loads the
colour statements of each fixed site out of the real source files (their own Bind helper included) and proves:

  * Synthwave keeps every number: each fixed site holds exactly the literal it held before this change (pinned below), and a
    Synthwave swap rewrites nothing
  * under Viking, Shades, Ice, Fire and Minimalist every fixed site holds its token's rgb (its own alpha kept), so a theme's
    palette reaches it
  * every other bound colour in the runtime files, found by scanning the source, behaves the same way
  * the colours that are a MIX of tokens (the Console plate, the off glyph, the dots bar) are rewritten from the picked theme
    through Theme.OnRebind, and left alone for Synthwave
  * the REGEN and ammo well takes a flat themed plate for a picked theme and its baked art for Synthwave
  * the bag ring and the Gunsight scrim follow the theme; a throwing rebind hook cannot stop the swap
  * no raw copy of a fixed Synthwave colour is left in a draw call, and no em or en dash in the runtime files

    python3 tools/themecov4-harness.py
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("themetokens_harness", HERE / "themetokens-harness.py")
TT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(TT)
from lupa.luajit21 import LuaError  # noqa: E402

ADDON = HERE.parent / "forever-stuwave"
THEMES = ["synth", "viking", "runestone", "classic", "keep", "tome", "shades", "ice", "fire", "mini"]
PICKED = THEMES[1:]
TRACK, EDGE, LINE = "COLOR_BAR_TRACK", "COLOR_BAR_BORDER", "COLOR_BORDER"
EPS = 1e-12

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


def src(rel) -> str:
    return (ADDON / rel).read_text(encoding="utf-8")


def D(*v):
    """0 to 255 numbers as the 0 to 1 triple a Lua `n / 255` table holds."""
    return tuple(x / 255 for x in v)


# ---- reading the sources ------------------------------------------------------------------------------------------------


def balanced(text: str, start: int) -> int:
    """text[start] opens a ( or a {; the index just past its match."""
    opener = text[start]
    closer = {"(": ")", "{": "}"}[opener]
    depth, i, quote = 0, start, None
    while i < len(text):
        c = text[i]
        if quote:
            if c == quote:
                quote = None
        elif c in "\"'":
            quote = c
        elif c == opener:
            depth += 1
        elif c == closer:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError("unbalanced")


def helper_src(text: str, name: str):
    """A file's own `local function <name>(...)`, one line or many."""
    m = re.search(r"^local function %s\([^)]*\)[^\n]*\bend$" % name, text, re.M)
    if m:
        return m.group(0)
    m = re.search(r"^local function %s\([^)]*\)\n.*?^end$" % name, text, re.M | re.S)
    if m:
        return m.group(0)
    m = re.search(r"^local %s = .*$" % name, text, re.M)   # `local Bind = (FS.Theme and FS.Theme.Bind) or ...`
    return m.group(0) if m else None


def helpers(text: str) -> str:
    return "\n".join(h for h in (helper_src(text, n) for n in ("Hex", "Bind", "Ground")) if h)


def find_call(text: str, anchor: str, nth: int = 0):
    """(fn, args) of the nth `<anchor> = Bind(...)` or `Ground(...)` in the file."""
    pat = re.compile(r"(?<![\w.])%s\s*=\s*((?:\w+\.)?(?:Bind|Ground))\(" % re.escape(anchor))
    hits = [m for m in pat.finditer(text) if "--" not in text[text.rfind("\n", 0, m.start()) + 1:m.start()]]
    assert len(hits) > nth, f"no `{anchor} = Bind(...)` number {nth}"
    m = hits[nth]
    start = m.end() - 1
    return m.group(1), text[start + 1:balanced(text, start) - 1]


def split_call(fn: str, args: str):
    """(first argument, token) of a Bind or Ground call."""
    if fn.endswith("Ground"):
        return args.strip(), TRACK
    expr, token = args.rsplit(",", 1)
    return expr.strip(), token.strip().strip("\"'")


class Site:
    def __init__(self, label, body, token, old=None, labels=None):
        self.label, self.body, self.token, self.old = label, body, token, old
        self.labels = labels or [label]

    def chunk(self) -> str:
        k = self.label
        out = (
            "local _, FS = ...\nlocal Theme = FS.Theme\nSITES = SITES or {}\nSNAP = SNAP or {}\nERR = ERR or {}\n"
            f'do\n  local ok, err = pcall(function()\n{self.body}\n  end)\n  if not ok then ERR["{k}"] = tostring(err) end\nend\n'
        )
        for label in self.labels:
            out += f'do local t = SITES["{label}"]\nif type(t) == "table" then SNAP["{label}"] = {{ t[1], t[2], t[3], t[4] }} end end\n'
        return out


def call_site(rel: str, anchor: str, nth: int, token: str, old) -> Site:
    text = src(rel)
    fn, args = find_call(text, anchor, nth)
    expr, got = split_call(fn, args)
    assert got == token, f"{rel} {anchor}: bound to {got}, want {token}"
    body = helpers(text) + f'\nSITES["{rel}:{anchor}#{nth}"] = {fn}({args})'
    return Site(f"{rel}:{anchor}#{nth}", body, token, old)


# The sites fixed here, with the literal each held before: Synthwave must still hold exactly it. (file, anchor, nth, token, old)
PINNED = [
    ("Core/FrameHelpers.lua", "LABEL_PLATE", 0, TRACK, (0.024, 0.012, 0.071, 0.78)),
    ("Modules/ActionBars/ActionBars.lua", "BAR_FILL", 0, TRACK, (0.039, 0.020, 0.086, 0.32)),
    ("Modules/ActionBars/BuffTab.lua", "BG", 0, TRACK, D(13, 6, 32)),
    ("Modules/ActionBars/BuffTab.lua", "LABEL_PLATE", 0, TRACK, (0.024, 0.012, 0.071, 0.78)),
    ("Modules/ActionBars/Console.lua", "SCREW_INK", 0, TRACK, D(12, 5, 28)),
    ("Modules/ActionBars/ConsoleKeys.lua", "cyan", 0, "COLOR_MENU_TEXT", D(0x22, 0xE0, 0xFF)),
    ("Modules/ActionBars/ConsoleKeys.lua", "gold", 0, "COLOR_GOLD", D(0xFF, 0xD2, 0x3F)),
    ("Modules/ActionBars/ConsoleKeys.lua", "violet", 0, LINE, D(0xA8, 0x55, 0xF7)),
    ("Modules/ActionBars/ConsoleKeys.lua", "pink", 0, "COLOR_HEALTH", D(0xFF, 0x2E, 0x97)),
    ("Modules/ActionBars/ConsoleKeys.lua", "green", 0, "COLOR_CARET_HEALTH", D(0x39, 0xFF, 0x14)),
    ("Modules/ActionBars/ConsoleKeys.lua", "MUTED", 0, "COLOR_MUTED", D(0x9D, 0x93, 0xC4)),
    ("Modules/ActionBars/Deck.lua", "VIOLET", 0, LINE, (0.486, 0.227, 0.929, 1)),
    ("Modules/ActionBars/FiveSecondTab.lua", "BG", 0, TRACK, D(13, 6, 32)),
    ("Modules/ActionBars/FiveSecondTab.lua", "REC", 0, TRACK, D(6, 2, 16)),
    ("Modules/ActionBars/FiveSecondTab.lua", "STALE", 0, "COLOR_MUTED", D(0xB9, 0xAE, 0xE0)),
    ("Modules/ActionBars/MicroBars.lua", "VIOLET", 0, LINE, (0.486, 0.227, 0.929)),
    ("Modules/ActionBars/ShapeshiftTab.lua", "PLATE", 0, TRACK, (0.024, 0.012, 0.071, 0.78)),
    ("Modules/ActionBars/TotemBar.lua", "ICON_BACK", 0, TRACK, (0.04, 0.02, 0.09)),
    ("Modules/ActionBars/TotemDial.lua", "ICON_BACK", 0, TRACK, (0.04, 0.02, 0.09)),
    ("Modules/ActionBars/TotemDial.lua", "GROUND", 0, TRACK, (0.051, 0.024, 0.125)),
    ("Modules/ActionBars/TotemDial.lua", "DIM", 0, TRACK, (0.051, 0.024, 0.125)),
    ("Modules/ActionBars/TotemDial.lua", "FILL", 0, TRACK, (0.051, 0.024, 0.125)),
    ("Modules/Auras/Buffs.lua", "COLOR_LABEL_PLATE", 0, TRACK, (0.024, 0.012, 0.071, 0.78)),
    ("Modules/Auras/TargetAuras.lua", "COLOR_OWN_CAST", 0, "COLOR_CARET_POWER", (1, 0.302, 0.847, 1)),
    ("Modules/Bags/BagBar.lua", "EDGE_EMPTY", 0, EDGE, (0.29, 0.23, 0.455)),
    ("Modules/Bags/BagBar.lua", "SILHOUETTE_TINT", 0, "COLOR_MUTED", (0.62, 0.52, 0.9)),
    ("Modules/Bags/BagBar.lua", "COLOR_VIOLET", 0, LINE, (0.627, 0.424, 1)),
    ("Modules/Bags/BagBar.lua", "COLOR_GREEN", 0, "COLOR_CARET_HEALTH", (0.224, 1, 0.078)),
    ("Modules/Chat/ChatCore.lua", "COLOR_TERM_BG", 0, TRACK, (0.027, 0.012, 0.102, 0.85)),
    ("Modules/Chat/ChatCore.lua", "COLOR_TERM_GREEN", 0, "COLOR_CARET_HEALTH", (0.22, 1, 0.08, 1)),
    ("Modules/Chat/ChatEditBox.lua", "COLOR_PROMPT", 0, "COLOR_CARET_HEALTH", (0.224, 1, 0.078, 1)),
    ("Modules/CombatHud/GunsightBoxes.lua", "BG", 0, TRACK, D(13, 6, 32) + (1,)),
    ("Modules/CombatHud/GunsightBoxes.lua", "muted", 0, "COLOR_MUTED", D(0x9D, 0x93, 0xC4) + (1,)),
    ("Modules/CombatHud/GunsightDots.lua", "violet", 0, LINE, D(168, 85, 247)),
    ("Modules/CombatHud/GunsightDots.lua", "pink", 0, "COLOR_HEALTH", (1, 0.18, 0.59)),
    ("Modules/CombatHud/GunsightDruid.lua", "line", 0, EDGE, D(0x3A, 0x21, 0x68)),
    ("Modules/CombatHud/GunsightDruid.lua", "violet", 0, LINE, D(0xA8, 0x55, 0xF7)),
    ("Modules/CombatHud/GunsightDruid.lua", "cyan", 0, "COLOR_POWER", D(0x22, 0xE0, 0xFF)),
    ("Modules/CombatHud/GunsightDruid.lua", "muted", 0, "COLOR_MUTED", D(0x9D, 0x93, 0xC4)),
    ("Modules/CombatHud/GunsightDruidCat.lua", "muted", 0, "COLOR_MUTED", D(0x9D, 0x93, 0xC4)),
    ("Modules/CombatHud/GunsightDruidCat.lua", "line", 0, EDGE, D(0x3A, 0x21, 0x68)),
    ("Modules/CombatHud/GunsightDruidFlower.lua", "muted", 0, "COLOR_MUTED", D(0x9D, 0x93, 0xC4)),
    ("Modules/CombatHud/GunsightHunter.lua", "pink", 0, "COLOR_HEALTH", D(0xFF, 0x2E, 0x97)),
    ("Modules/CombatHud/GunsightHunter.lua", "muted", 0, "COLOR_MUTED", D(0x9D, 0x93, 0xC4)),
    ("Modules/CombatHud/GunsightHunter.lua", "youBack", 0, TRACK, D(0x0A, 0x04, 0x16)),
    ("Modules/CombatHud/GunsightMage.lua", "muted", 0, "COLOR_MUTED", D(0x9D, 0x93, 0xC4)),
    ("Modules/CombatHud/GunsightPriest.lua", "muted", 0, "COLOR_MUTED", D(0x9D, 0x93, 0xC4)),
    ("Modules/CombatHud/GunsightRogue.lua", "muted", 0, "COLOR_MUTED", D(0x9D, 0x93, 0xC4)),
    ("Modules/CombatHud/GunsightRogue.lua", "cyan", 0, "COLOR_POWER", D(0x22, 0xE0, 0xFF)),
    ("Modules/CombatHud/GunsightRogue.lua", "violet", 0, LINE, D(0xA8, 0x55, 0xF7)),
    ("Modules/CombatHud/GunsightRogue.lua", "line", 0, EDGE, D(0x3A, 0x21, 0x68)),
    ("Modules/CombatHud/GunsightRogue.lua", "track", 0, TRACK, D(0x0A, 0x04, 0x16)),
    ("Modules/CombatHud/GunsightSeals.lua", "muted", 0, "COLOR_MUTED", D(0x9D, 0x93, 0xC4)),
    ("Modules/CombatHud/GunsightShaman.lua", "bg", 0, TRACK, D(0x0D, 0x06, 0x20)),
    ("Modules/CombatHud/GunsightShaman.lua", "violet", 0, LINE, D(0xA8, 0x55, 0xF7)),
    ("Modules/CombatHud/GunsightShaman.lua", "muted", 0, "COLOR_MUTED", D(0x9D, 0x93, 0xC4)),
    ("Modules/CombatHud/GunsightShaman.lua", "ink", 0, TRACK, D(0x0A, 0x04, 0x16)),
    ("Modules/CombatHud/GunsightWarlock.lua", "violet", 0, LINE, D(0xA8, 0x55, 0xF7)),
    ("Modules/CombatHud/GunsightWarlock.lua", "pink", 0, "COLOR_HEALTH", D(0xFF, 0x2E, 0x97)),
    ("Modules/CombatHud/GunsightWarlock.lua", "muted", 0, "COLOR_MUTED", D(0x9D, 0x93, 0xC4)),
    ("Modules/CombatHud/GunsightWarrior.lua", "track", 0, LINE, D(0xA8, 0x55, 0xF7)),
    ("Modules/CombatHud/GunsightWarrior.lua", "muted", 0, "COLOR_MUTED", D(0x9D, 0x93, 0xC4)),
    ("Modules/Minimap/InstanceBanner.lua", "plate", 0, TRACK, (0.043, 0.024, 0.094)),
    ("Modules/Minimap/Minimap.lua", "BODY_PLATE", 0, TRACK, (0.043, 0.024, 0.094, 0.94)),
    ("Modules/Nameplates/Nameplates.lua", "COLOR_BAR_SOLID", 0, LINE, (0.486, 0.227, 0.929, 1)),
    ("Modules/Nameplates/Nameplates.lua", "COLOR_REACTION_FRIEND", 0, "COLOR_FRIEND", (0.224, 1, 0.078, 1)),
    ("Modules/Pet/PetActionBar.lua", "AB_PLATE", 0, TRACK, (0.024, 0.012, 0.071, 0.78)),
    ("Modules/Skins/DamageMeter.lua", "GREEN", 0, "COLOR_CARET_HEALTH", (0.22, 1, 0.08, 1)),
    ("Modules/UnitFrames/FrameParts.lua", "TRACK", 0, TRACK, (0.039, 0.016, 0.086)),
    ("Modules/UnitFrames/FrameStyles.lua", "TRACK", 0, TRACK, (0.039, 0.016, 0.086)),
    ("Modules/UnitFrames/FrameStyles.lua", "BAR_EDGE", 0, EDGE, (0.227, 0.129, 0.408)),
    ("Modules/UnitFrames/FrameStyles.lua", "FG_TRACK", 0, TRACK, (0.027, 0.012, 0.055)),
    ("Modules/UnitFrames/FrameStyles.lua", "ARCADE_INK", 0, TRACK, (0.02, 0.008, 0.031)),
    ("Modules/UnitFrames/FrameStyles.lua", "ARCADE_GLASS", 0, TRACK, (0.094, 0.039, 0.22)),
    ("Modules/UnitFrames/FrameStyles.lua", "PLATE_BG", 0, TRACK, (0.071, 0.039, 0.122)),
    ("Modules/UnitFrames/RaidFrames.lua", "fill", 0, TRACK, D(13, 6, 32) + (0.85,)),
    ("Modules/UnitFrames/RaidFrames.lua", "fill", 1, TRACK, D(6, 3, 18) + (0.92 * 0.9,)),
    ("Modules/UnitFrames/RaidFrames.lua", "fill", 2, TRACK, D(13, 6, 32) + (0.85,)),
    ("Modules/UnitFrames/RaidFrames.lua", "GRADIENT_INK", 0, TRACK, D(13, 6, 32)),
]


def block_sites() -> list:
    """The sites a `do` block (not a Bind call) binds: the real block is run over the real literals."""
    out = []
    # PartyFrames holds its file scope local count, so one block binds six tables
    rel = "Modules/UnitFrames/PartyFrames.lua"
    text = src(rel)

    def lit(name):
        m = re.search(r"(?<![\w.])%s\s*=\s*(\{[^{}]*\})" % name, text)
        assert m, f"{rel}: no literal for {name}"
        return m.group(1)

    start = text.index("-- The dark ground colours above")
    end = text.index("\nend\n", start) + len("\nend\n")
    names = ["BOX_FILL", "PET_FILL", "PET_EMPTY_FILL", "TILE_FILL", "TAG_FILL", "ALERT_BACKING"]
    old = {
        "BOX_FILL": (0.051, 0.024, 0.125, 0.697), "PET_FILL": (0.051, 0.024, 0.125, 0.765),
        "PET_EMPTY_FILL": (0.051, 0.024, 0.125, 0.85), "TILE_FILL": (0.024, 0.012, 0.071, 0.85 * 0.9),
        "TAG_FILL": (0.051, 0.024, 0.125, 0.95 * 0.95), "ALERT_BACKING": (0.024, 0.012, 0.071, 1),
    }
    body = (
        f"local BOX_FILL, PET_FILL, PET_EMPTY_FILL = {lit('BOX_FILL')}, {lit('PET_FILL')}, {lit('PET_EMPTY_FILL')}\n"
        f"local HEADER = {{ TILE_FILL = {lit('TILE_FILL')}, TAG_FILL = {lit('TAG_FILL')}, ALERT_BACKING = {lit('ALERT_BACKING')} }}\n"
        + text[start:end]
        + "\n".join(
            f'SITES["{rel}:{n}"] = {n if n in ("BOX_FILL", "PET_FILL", "PET_EMPTY_FILL") else "HEADER." + n}' for n in names
        )
    )
    # one chunk, six sites: the block runs once, every table is read after it
    out.append(("chunk", rel, body, [(f"{rel}:{n}", old[n]) for n in names]))

    for rel, first, names in (
        ("Modules/Pet/PetFrame.lua", "local CHIP_FILL", ["CHIP_FILL", "BADGE_FILL"]),
        ("Modules/ActionBars/ThunderClapTab.lua", "local BAND_FILL", ["BAND_FILL"]),
    ):
        text = src(rel)
        start = text.index(first)
        end = text.index("\nend\n", start) + len("\nend\n")
        old = {"CHIP_FILL": (0.07, 0.03, 0.12, 1), "BADGE_FILL": (0.027, 0.012, 0.055), "BAND_FILL": (0.071, 0.039, 0.133)}
        body = text[start:end] + "\n".join(f'SITES["{rel}:{n}"] = {n}' for n in names)
        out.append(("chunk", rel, body, [(f"{rel}:{n}", old[n]) for n in names]))

    rel = "Modules/UnitFrames/FrameCast.lua"
    text = src(rel)
    m = re.search(r"local BACK = \(.*?\n.*?\n", text)
    assert m, "FrameCast BACK"
    out.append(("chunk", rel, m.group(0) + f'SITES["{rel}:BACK"] = BACK', [(f"{rel}:BACK", (0.039, 0.016, 0.086))]))
    return out


def generic_sites() -> list:
    """Every `x = Bind({ number literal }, "TOKEN")` or `Ground(...)` in the runtime files whose literal reads no other name."""
    out = []
    pat = re.compile(r"(?<![\w.])([\w.]+)\s*=\s*((?:\w+\.)?(?:Bind|Ground))\(")
    for path in sorted(ADDON.rglob("*.lua")):
        rel = path.relative_to(ADDON).as_posix()
        if rel.startswith(("Core/Theme", "Core/LayoutEdit")):
            continue
        text = path.read_text(encoding="utf-8")
        help_ = helpers(text)
        if not re.search(r"local (function )?(Bind|Ground)\b", help_):
            continue
        seen = {}
        for m in pat.finditer(text):
            if m.group(2).count(".") or "--" in text[text.rfind("\n", 0, m.start()) + 1:m.start()]:
                continue
            start = m.end() - 1
            args = text[start + 1:balanced(text, start) - 1]
            if re.match(r"\s*t\s*,\s*token\s*$", args):
                continue
            try:
                expr, token = split_call(m.group(2), args)
            except ValueError:
                continue
            bare = re.sub(r'"[^"]*"|0x[0-9a-fA-F]+|\d+\.?\d*', " ", expr).replace("Hex", " ")
            if re.search(r"[A-Za-z_]", bare):
                continue
            n = seen.get(m.group(1), 0)
            seen[m.group(1)] = n + 1
            label = f"{rel}:{m.group(1)}#{n}"
            body = help_ + f'\nSITES["{label}"] = {m.group(2)}({args})'
            out.append(Site(label, body, token))
    return out


# ---- worlds ------------------------------------------------------------------------------------------------------------

ROWS = """
function __row(k)
    local t, s = SITES[k], SNAP[k]
    if not t or not s then return nil end
    return t[1], t[2], t[3], t[4], s[1], s[2], s[3], s[4]
end
function __tok(n)
    local t = Theme[n]
    if type(t) ~= "table" then return nil end
    return t[1], t[2], t[3], t[4]
end
"""


def long_string(text: str) -> str:
    assert "]==]" not in text
    return "[==[" + text + "]==]"


def world(theme: str, chunks: list, extra: str = ""):
    load = "SITES = {} SNAP = {} ERR = {}\n"
    for i, chunk in enumerate(chunks):
        load += f'files[#files + 1] = {{ "site{i}.lua", {long_string(chunk)} }}\n'
    lua = TT.world(TT.profile('{ ["theme.id"] = "%s" }' % theme), extra=load + extra)
    lua.execute(ROWS)
    return lua


def row(lua, label):
    got = lua.eval("__row")(label)
    if got is None or (isinstance(got, tuple) and got[0] is None):
        return None
    return got[:4], got[4:]


def token(lua, name):
    got = lua.eval("__tok")(name)
    return None if got is None or got[0] is None else got


def same(a, b) -> bool:
    return len(a) == len(b) and all(abs(x - y) < EPS for x, y in zip(a, b))


def trim(vals):
    return tuple(v for v in vals if v is not None)


_WORLDS: dict = {}


def all_sites():
    pinned = [call_site(*p) for p in PINNED]
    blocks = block_sites()
    labels = {s.label for s in pinned}
    generic = [s for s in generic_sites() if s.label not in labels]
    return pinned, blocks, generic


def sweep(theme: str):
    """{ label: (live, snapshot) } for every site, in one world."""
    if theme in _WORLDS:
        return _WORLDS[theme]
    pinned, blocks, generic = all_sites()
    chunks = [s.chunk() for s in pinned + generic]
    for _kind, rel, body, sites in blocks:
        chunks.append(Site(rel + ":block", body, TRACK, labels=[label for label, _old in sites]).chunk())
    lua = world(theme, chunks)
    errs = dict(lua.eval("ERR").items())
    out = {"lua": lua, "errs": errs, "rows": {}}
    for s in pinned + generic:
        out["rows"][s.label] = row(lua, s.label)
    for _kind, rel, body, sites in blocks:
        for label, _old in sites:
            out["rows"][label] = row(lua, label)
    _WORLDS[theme] = out
    return out


# ---- checks ------------------------------------------------------------------------------------------------------------


@check
def every_fixed_site_loads_from_its_source():
    out = sweep("synth")
    pinned, blocks, _generic = all_sites()
    bad = [(s.label, out["errs"].get(s.label)) for s in pinned if out["rows"][s.label] is None]
    assert not bad, bad
    for _kind, rel, body, sites in blocks:
        for label, _old in sites:
            assert out["rows"][label] is not None, (label, out["errs"].get(rel + ":block"))


@check
def synthwave_keeps_the_literal_every_fixed_site_held_before():
    out = sweep("synth")
    pinned, blocks, _generic = all_sites()
    for s in pinned:
        live, snap = out["rows"][s.label]
        assert same(trim(live), s.old), (s.label, trim(live), s.old)
        assert same(trim(snap), s.old), (s.label, trim(snap), s.old)
    for _kind, _rel, _body, sites in blocks:
        for label, old in sites:
            live, snap = out["rows"][label]
            assert same(trim(live), old), (label, trim(live), old)


@check
def a_picked_theme_writes_its_token_into_every_fixed_site_and_keeps_the_alpha():
    pinned, blocks, _generic = all_sites()
    for theme in PICKED:
        out = sweep(theme)
        lua = out["lua"]
        for s in pinned:
            live, snap = out["rows"][s.label]
            want = token(lua, s.token)
            assert want is not None, (theme, s.token)
            assert same(trim(live)[:3], want[:3]), (theme, s.label, trim(live), want)
            assert live[3] == snap[3], (theme, s.label, "alpha moved", live[3], snap[3])
        for _kind, _rel, _body, sites in blocks:
            for label, _old in sites:
                live, snap = out["rows"][label]
                want = token(lua, TRACK)
                assert same(trim(live)[:3], want[:3]), (theme, label, trim(live), want)
                assert live[3] == snap[3], (theme, label, "alpha moved")


@check
def fire_and_minimalist_really_move_the_sites_off_synthwave():
    pinned, blocks, _generic = all_sites()
    for theme in ("fire", "mini"):
        out = sweep(theme)
        moved = sum(1 for s in pinned if not same(trim(out["rows"][s.label][0])[:3], trim(out["rows"][s.label][1])[:3]))
        assert moved >= 0.8 * len(pinned), (theme, moved, len(pinned))


@check
def every_other_bound_colour_in_the_runtime_files_follows_its_token():
    _pinned, _blocks, generic = all_sites()
    assert len(generic) >= 20, len(generic)
    synth = sweep("synth")
    for theme in ["synth"] + PICKED:
        out = sweep(theme)
        lua = out["lua"]
        for s in generic:
            got = out["rows"][s.label]
            assert got is not None, (theme, s.label, out["errs"].get(s.label))
            live, snap = got
            want = token(lua, s.token)
            assert want is not None, (theme, s.label, "no token " + s.token)
            if theme == "synth":
                assert same(trim(live), trim(snap)), (s.label, trim(live), trim(snap))
            else:
                assert same(trim(live)[:3], want[:3]) and live[3] == snap[3], (theme, s.label, trim(live), want)
    assert synth["rows"]


# ---- the colours that are a mix of tokens ---------------------------------------------------------------------------------


def snippet_world(theme: str, chunk: str):
    return world(theme, [chunk])


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


@check
def the_console_plate_is_rewritten_from_the_theme_and_synthwave_keeps_its_numbers():
    text = src("Modules/ActionBars/Console.lua")
    start = text.index("local FILL_TOP = {")
    marker = "Theme.OnRebind(ThemePlate) end\n"
    end = text.index(marker) + len(marker)
    chunk = (
        "local _, FS = ...\nlocal Theme = FS.Theme\nlocal Console = {}\n" + text[start:end]
        + "\nCONSOLE = { top = FILL_TOP, bot = FILL_BOT, exported = Console.FILL_TOP }\n"
    )
    lua = snippet_world("synth", chunk)
    top, bot = lua.eval("CONSOLE.top"), lua.eval("CONSOLE.bot")
    assert same((top[1], top[2], top[3], top[4]), D(45, 27, 78) + (0.80,)), "Synthwave top stop"
    assert same((bot[1], bot[2], bot[3], bot[4]), D(11, 6, 20) + (0.88,)), "Synthwave bottom stop"
    for theme in PICKED:
        lua = snippet_world(theme, chunk)
        bg, line, trk = token(lua, "COLOR_BG"), token(lua, LINE), token(lua, TRACK)
        top, bot = lua.eval("CONSOLE.top"), lua.eval("CONSOLE.bot")
        # a theme with a fill of its own (Theme.consoleFill: Shades, Ice, Fire and the flat Viking, Runestone and Minimalist
        # plates) names both stops; the rest take the recipe
        if lua.eval("Theme.consoleFill ~= nil"):
            want = tuple(lua.eval("Theme.consoleFill.top[%d]" % i) for i in (1, 2, 3))
            want_bot = tuple(lua.eval("Theme.consoleFill.bottom[%d]" % i) for i in (1, 2, 3))
        else:
            want, want_bot = mix(bg, line, 0.16), trk[:3]
        assert same((top[1], top[2], top[3]), want), (theme, "top", (top[1], top[2], top[3]), want)
        assert abs(top[4] - (bg[3] if bg[3] is not None else 1)) < EPS, (theme, "top alpha")
        assert same((bot[1], bot[2], bot[3]), want_bot), (theme, "bottom")
        assert abs(bot[4] - min(1, (bg[3] if bg[3] is not None else 1) + 0.08)) < EPS, (theme, "bottom alpha")
        assert lua.eval("rawequal(CONSOLE.exported, CONSOLE.top)"), "the exported table is the one rewritten in place"


@check
def the_console_keys_follow_the_theme_and_the_off_glyph_is_the_muted_mix():
    text = src("Modules/ActionBars/ConsoleKeys.lua")
    start = text.index("local function Hex(r, g, b)")
    end = text.index("-- DECK_DEFS:")
    chunk = "local _, FS = ...\nlocal Theme = FS.Theme\n" + text[start:end] + "\nCK = { colors = COLORS, off = GLYPH_OFF, muted = MUTED }\n"
    lua = snippet_world("synth", chunk)
    off = lua.eval("CK.off")
    assert same((off[1], off[2], off[3]), D(0x5A, 0x50, 0x70)), "Synthwave off glyph"
    amber = lua.eval("CK.colors.amber")
    assert same((amber[1], amber[2], amber[3]), D(0xFF, 0xB6, 0x48)), "Synthwave keeps its amber"
    for theme in PICKED:
        lua = snippet_world(theme, chunk)
        muted, bg = token(lua, "COLOR_MUTED"), token(lua, "COLOR_BG")
        off = lua.eval("CK.off")
        assert same((off[1], off[2], off[3]), mix(muted, bg, 0.51)), (theme, "off glyph")
        for key, tok in (("cyan", "COLOR_MENU_TEXT"), ("gold", "COLOR_GOLD"), ("violet", LINE), ("pink", "COLOR_HEALTH"),
                         ("green", "COLOR_CARET_HEALTH")):
            c, want = lua.eval("CK.colors." + key), token(lua, tok)
            assert same((c[1], c[2], c[3]), want[:3]), (theme, key)
        # amber (the procs and quests keys) follows the theme in a picked theme: its gold; only Synthwave keeps the amber number
        amber, gold = lua.eval("CK.colors.amber"), token(lua, "COLOR_GOLD")
        assert same((amber[1], amber[2], amber[3]), gold[:3]), (theme, "amber is the theme's gold")


@check
def the_dots_bar_colour_is_the_line_colour_lightened_for_every_theme():
    text = src("Modules/CombatHud/GunsightDots.lua")
    start = text.index("local function Mix(a, b, t)")
    end = text.index("local WARM_PLATE")
    chunk = (
        "local _, FS = ...\nlocal Theme = FS.Theme\n" + helper_src(text, "Bind") + "\n"
        'local K = { violet = Bind({ 168 / 255, 85 / 255, 247 / 255 }, "COLOR_BORDER") }\n' + text[start:end]
        + "\nDOTS = { bar = BAR_COLOR }\n"
    )
    for theme in THEMES:
        lua = snippet_world(theme, chunk)
        got = lua.eval("DOTS.bar")
        line = D(168, 85, 247) if theme == "synth" else token(lua, LINE)[:3]
        want = mix(line, (1, 1, 1), 0.25)
        assert same((got[1], got[2], got[3]), want), (theme, (got[1], got[2], got[3]), want)


@check
def a_shoulder_without_a_fill_wears_the_console_plate_only_under_a_picked_theme():
    text = src("Modules/ActionBars/TotemPiece.lua")
    start = text.index("local FALLBACK_FILL")
    end = text.index("local function MakeParts")
    chunk = "local _, FS = ...\n" + text[start:end] + "\nSHOULDER_FILL = ShoulderFill\n"
    for theme in THEMES:
        lua = snippet_world(theme, chunk)
        lua.execute("FS.Console = { FILL_TOP = { 0.1, 0.2, 0.3, 0.4 } }")
        own = lua.eval("SHOULDER_FILL({ fillTint = { 9, 9, 9, 9 } })")
        assert own[1] == 9, (theme, "a fill the owner gives wins")
        got = lua.eval("SHOULDER_FILL({})")
        if theme == "synth":
            assert same((got[1], got[2], got[3], got[4]), (0.176, 0.106, 0.306, 0.8)), "Synthwave fallback"
        else:
            assert same((got[1], got[2], got[3], got[4]), (0.1, 0.2, 0.3, 0.4)), (theme, "the Console's plate")


@check
def the_mosaic_portrait_tint_is_the_line_colour_lightened_under_a_picked_theme():
    text = src("Modules/UnitFrames/FrameParts.lua")
    start = text.index("local MOSAIC_TINT")
    end = text.index("\nend\n", text.index("Theme.OnRebind(function()", start)) + len("\nend\n")
    chunk = "local _, FS = ...\nlocal Theme = FS.Theme\n" + text[start:end] + "\nMOSAIC = MOSAIC_TINT\n"
    for theme in THEMES:
        lua = snippet_world(theme, chunk)
        got = lua.eval("{ MOSAIC[1], MOSAIC[2], MOSAIC[3], MOSAIC[4] }")
        if theme == "synth":
            assert same((got[1], got[2], got[3], got[4]), (0.85, 0.75, 1, 1)), "Synthwave keeps its pale violet"
        else:
            want = mix(token(lua, LINE)[:3], (1, 1, 1), 0.55)
            assert same((got[1], got[2], got[3]), want) and got[4] == 1, (theme, "mosaic tint")


@check
def the_xp_bar_head_glow_is_rewritten_only_after_the_synthwave_early_return():
    text = src("Modules/DataBars/XPBar.lua")
    body = text[text.index("local function ThemeColours()"):text.index("local function Build()")]
    gate = body.index('T.themeId == "synth" then return end')
    assert gate < body.index("HEAD_GLOW_COLOR[1]"), "Synthwave returns before the head glow is touched"


@check
def the_regen_and_ammo_well_is_a_flat_themed_plate_for_a_picked_theme_and_baked_art_for_synthwave():
    for theme in THEMES:
        lua = world(theme, [])
        lua.execute(
            """
            SEEN = nil
            Theme.AddCut2Texture = function(frame, path, color, layer, sub)
                SEEN = { path = path, color = color, layer = layer, sub = sub }
                return "tex"
            end
            WELL = Theme.AddWellPlate("frame", "WELL.tga", "BACKGROUND", -8)
            """
        )
        assert lua.eval("WELL") == "tex"
        assert lua.eval("SEEN.layer") == "BACKGROUND" and lua.eval("SEEN.sub") == -8
        color = lua.eval("{ SEEN.color[1], SEEN.color[2], SEEN.color[3], SEEN.color[4] }")
        if theme == "synth":
            assert lua.eval("SEEN.path") == "WELL.tga", "Synthwave keeps the baked art"
            assert (color[1], color[2], color[3], color[4]) == (1, 1, 1, 1)
        else:
            assert lua.eval("SEEN.path == Theme.SLICE_CUT2_FILL_TEXTURE") is True, (theme, "the themed white shape")
            bg = token(lua, "COLOR_BG")
            want = bg[:3] + (bg[3] if bg[3] is not None else 1,)
            assert same((color[1], color[2], color[3], color[4]), want), (theme, "the plate colour")


@check
def the_scrim_and_the_bag_ring_follow_the_theme_and_synthwave_keeps_them():
    for theme in THEMES:
        lua = world(theme, [])
        scrim, ring = lua.eval("Theme.COLOR_HUD_SCRIM"), lua.eval("Theme.COLOR_BAG_RING")
        epic = lua.eval("Theme.COLOR_EPIC_RING")
        assert lua.eval("rawequal(Theme.COLOR_QUALITY[1], Theme.COLOR_BAG_RING)"), "Common is the bag ring table"
        assert same((epic[1], epic[2], epic[3]), D(0x6A, 0x1F, 0xD1)), (theme, "the Epic ring is item identity")
        if theme == "synth":
            assert same((scrim[1], scrim[2], scrim[3], scrim[4]), (0.051, 0.024, 0.125, 0.4675)), "scrim"
            assert same((ring[1], ring[2], ring[3]), D(0x5B, 0x2D, 0x9E)), "bag ring"
        else:
            assert same((scrim[1], scrim[2], scrim[3]), token(lua, TRACK)[:3]) and abs(scrim[4] - 0.4675) < EPS, (theme, "scrim")
            assert same((ring[1], ring[2], ring[3]), token(lua, EDGE)[:3]), (theme, "bag ring")


@check
def rebind_hooks_run_for_a_picked_theme_only_and_a_throwing_hook_cannot_stop_the_swap():
    extra = (
        'files[#files + 1] = { "hooks.lua", [==[local _, FS = ...; local T = FS.Theme;'
        ' T.OnRebind(function() error("boom") end);'
        ' T.OnRebind(function() HOOK_RAN = (HOOK_RAN or 0) + 1 end);'
        ' T.OnRebind("not a function");'
        ' COPY = T.Bind({ 1, 1, 1, 0.5 }, "COLOR_BORDER")]==] }\n'
    )
    for theme in THEMES:
        lua = world(theme, [], extra)
        ran = lua.eval("HOOK_RAN")
        copy = lua.eval("{ COPY[1], COPY[2], COPY[3], COPY[4] }")
        if theme == "synth":
            assert ran is None, "Synthwave runs no hook"
            assert (copy[1], copy[2], copy[3], copy[4]) == (1, 1, 1, 0.5)
        else:
            assert ran == 1, (theme, "the hook after a throwing one still ran", ran)
            assert same((copy[1], copy[2], copy[3]), token(lua, LINE)[:3]) and copy[4] == 0.5, (theme, "binds run before hooks")


# ---- source rules --------------------------------------------------------------------------------------------------------

# Synthwave's ground, edge and tint triples that were drawn raw: none may sit in a draw call again (each lives in a bound constant).
RAW = ["0.039, 0.016, 0.086", "0.04, 0.02, 0.09", "0.051, 0.024, 0.125", "0.024, 0.012, 0.071", "0.071, 0.039, 0.133",
       "0.027, 0.012, 0.055", "0.02, 0.008, 0.031", "0.094, 0.039, 0.22", "0.071, 0.039, 0.122", "0.227, 0.129, 0.408",
       "0.85, 0.75, 1", "12 / 255, 5 / 255, 28 / 255"]
# Files that draw the window and diagnostics chrome, which keeps the Synthwave ink family on purpose.
RAW_EXEMPT = ("Modules/Diagnostics/", "Modules/Config/", "Modules/Skins/", "Core/Theme", "Core/LayoutEdit", "Core/IconStyle")


@check
def no_raw_copy_of_a_fixed_colour_is_left_in_a_draw_call():
    calls = re.compile(r"(SetColorTexture|SetVertexColor|SetTextColor|Solid|SetBackdropColor)\(([^)]*)\)")
    bad = []
    for path in sorted(ADDON.rglob("*.lua")):
        rel = path.relative_to(ADDON).as_posix()
        if rel.startswith(RAW_EXEMPT):
            continue
        for i, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
            for m in calls.finditer(line):
                for triple in RAW:
                    if triple in m.group(2):
                        bad.append(f"{rel}:{i}")
    assert not bad, bad


@check
def the_party_frames_file_binds_without_a_new_file_scope_local():
    text = src("Modules/UnitFrames/PartyFrames.lua")
    assert "local function Ground" not in text and "local ALERT_BACKING" not in text
    assert "HEADER.ALERT_BACKING" in text and "HEADER.TILE_FILL, HEADER.TAG_FILL" in text


@check
def no_em_or_en_dash_in_the_runtime_files_or_this_harness():
    dashes = (chr(0x2014), chr(0x2013))
    bad = [p.relative_to(ADDON).as_posix() for p in ADDON.rglob("*.lua") if any(d in p.read_text(encoding="utf-8") for d in dashes)]
    assert not bad, bad
    assert not any(d in Path(__file__).read_text(encoding="utf-8") for d in dashes)


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, LuaError) as err:
            print(f"FAIL  {fn.__name__}: {str(err)[:900]}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
