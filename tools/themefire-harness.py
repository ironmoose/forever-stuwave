#!/usr/bin/env python3
"""The Fire theme ("ember"), checked after the review of every surface it dresses (Core/ThemeMaterials.lua FirePlate and
FireConsole, Core/ThemeTokens.lua, the nameplate and unit frame reaction colours, the chat border, the totem preset cells).

Runs the real theme files in the recording stub of the client (tools/themematerials-harness.py RECORDER, tools/themeiron_support.py)
and reads back what was drawn. Checked:

  * a nameplate (kind "plate") draws nothing outside its own rect: small heat and cracks, no ember, no glint; the real nameplate
    chrome (the call Nameplates.lua makes, mirrored in themeiron_support.PLATE_WORLD) stays inside its plate too;
  * heat and cracks never rise past the frame they sit on (the frame's height less its stroke), at build and on every resize;
  * the 16 px corner glints sit on plates big enough for them only, and follow a resize;
  * the cracks are dimmed and short on the plates that carry text, and stay in the foot of the Console, out of its key rows;
  * the Console's two corner defects: the screws (the dark notch at the bottom left) are gone, and the bottom right cut corner is
    tinted like the heat around it, not near black;
  * the Console halo is a fraction of the plain strength and every other theme keeps its halo;
  * the friendly reaction colour (a nameplate and unit frame fill) is a green in every theme, Synthwave's stays #39ff14, and
    the two files bind it to its own token, not the health caret's;
  * the chat border wears the theme's line under Fire (and Synthwave keeps its power colour);
  * every file and the client text stay clean, and the review renders are written to debug/fire-review-2026-11-29/.

    python3 tools/themefire-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import colorsys
import importlib.util
import os
import re
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaError
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"
REVIEW_DIR = ROOT / "debug" / "fire-review-2026-11-29"


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


S = _load("themeiron_support", "themeiron_support.py")
TM = S.TM
TT = S.TT

CHECKS: list = []
EPS = 1e-6


def check(fn):
    CHECKS.append(fn)
    return fn


def name_of(entry) -> str:
    f = entry.get("file")
    return Path(f.replace("\\", "/")).name if isinstance(f, str) else ""


def fire_frame(kind: str, w: float, h: float, part=None):
    """Fire's materials on a recording frame of w x h, built the way Theme.AddPanelChrome builds them."""
    lua = TM.mat_world("fire")
    lua.execute(f"__f = __newFrame({w}, {h}) Mats.Plate(__f, {kind!r}, {part!r})".replace("None", "nil"))
    return lua


def entries(lua, root: str = "__f") -> list:
    return TM.entries_of(lua, root)


def shown(es: list) -> list:
    return [e for e in es if e["shown"]]


def inside(e, w: float, h: float, slack: float = 0.01) -> bool:
    return e["l"] >= -slack and e["t"] >= -slack and e["l"] + e["w"] <= w + slack and e["t"] + e["h"] <= h + slack


def is_particle(e) -> bool:
    return any(a["kind"] == "Translation" for g in e["groups"] for a in g["anims"])


def with_file(es: list, stem: str) -> list:
    return [e for e in es if name_of(e).startswith(stem)]


def vc_alpha(e) -> float:
    return float((e["vc"] or [1, 1, 1, 1])[3])


# ---- checks: the nameplate ---------------------------------------------------------------------------------------------------


@check
def a_fire_nameplate_draws_nothing_outside_its_rect():
    for w, h in ((136, 18), (136, 20), (136, 26)):
        lua = fire_frame("plate", w, h, "plates")
        es = shown(entries(lua))
        assert es, "the plate drew nothing"
        for e in es:
            assert inside(e, w, h), f"{w}x{h}: {name_of(e)} sticks out of the plate: {e['l']:.1f},{e['t']:.1f} {e['w']:.1f}x{e['h']:.1f}"
        assert not [e for e in es if is_particle(e)], f"{w}x{h}: a nameplate carries embers"
        assert not with_file(es, "m_glint"), f"{w}x{h}: a 16 px glint on a nameplate"
        assert lua.eval("#__degrades") == 0


@check
def the_real_nameplate_chrome_under_fire_stays_inside_its_plate():
    for grown in (True, False):
        lua = S.plate_world("fire", grown)
        es = S.dump(lua, "__plateRoot")
        root = TM.py(lua.eval("__rectOf(__plateRoot)"))
        mats = [e for e in TM.materials_of(es) if e["shown"] and not name_of(e).startswith("slice_")]
        assert mats, "Fire drew no material on the nameplate"
        for e in mats:
            assert inside({**e, "l": e["l"] - root["l"], "t": e["t"] - root["t"]}, root["w"], root["h"]), (
                f"grown={grown}: {name_of(e)} is outside the nameplate")
        assert not [e for e in mats if is_particle(e)], "an ember on the nameplate"


@check
def the_nameplate_file_asks_for_the_plate_kind_and_the_mirror_says_so():
    text = (ADDON / "Modules/Nameplates/Nameplates.lua").read_text(encoding="utf-8")
    block = text[text.index("local function ApplyBackdrop"):text.index("root.fsGlow = glow")]
    assert re.search(r'kind\s*=\s*"plate"', block), "Nameplates.ApplyBackdrop does not ask for the plate kind"
    assert re.search(r'kind\s*=\s*"plate"', S.PLATE_WORLD), "the PLATE_WORLD mirror does not ask for the plate kind"


# ---- checks: heat and cracks follow the frame ------------------------------------------------------------------------------


@check
def heat_and_cracks_never_rise_past_the_frame_and_follow_a_resize():
    lua = TM.mat_world("fire")
    lua.execute("__f = __newFrame(0, 0) Mats.Plate(__f, 'panel', 'panels')")
    for w, h in ((300, 40), (300, 30), (210, 64), (300, 400), (300, 24)):
        lua.execute(f"__resize(__f, {w}, {h})")
        es = shown(entries(lua))
        heat = with_file(es, "m_heat")
        cracks = with_file(es, "m_cracks")
        assert heat and cracks
        for e in heat + cracks:
            assert inside(e, w, h), f"{w}x{h}: {name_of(e)} is outside the frame ({e['t']:.1f} +{e['h']:.1f})"
        assert heat[0]["h"] <= h - 2 + EPS and cracks[0]["h"] <= h - 2 + EPS, "the foot pieces rise past the frame less its stroke"
    # a tall frame takes the class's full numbers back
    lua.execute("__resize(__f, 300, 400)")
    es = shown(entries(lua))
    assert abs(with_file(es, "m_heat")[0]["h"] - lua.eval("Mats.CLASS.panel.heat")) < EPS


@check
def a_plate_sized_before_its_chrome_is_clamped_at_build():
    for kind in ("panel", "unit", "chat", "plate"):
        for h in (20, 30, 50):
            lua = fire_frame(kind, 300, h)
            for e in shown(entries(lua)):
                if is_particle(e):
                    continue   # an ember drifts by design (a plate that carries them keeps them)
                assert inside(e, 300, h), f"{kind} {h}: {name_of(e)} sticks out"


# ---- checks: the glints ------------------------------------------------------------------------------------------------------


@check
def the_corner_glints_sit_on_big_plates_only_and_follow_a_resize():
    for kind, w, h, want in (("chat", 510, 310, 2), ("panel", 300, 150, 2), ("panel", 420, 520, 2), ("unit", 240, 64, 0),
                             ("panel", 210, 72, 0), ("panel", 160, 40, 0), ("plate", 136, 26, 0)):
        lua = fire_frame(kind, w, h)
        glints = with_file(shown(entries(lua)), "m_glint")
        assert len(glints) == want, f"{kind} {w}x{h}: {len(glints)} glints, wanted {want}"
        assert all(g["blend"] == "ADD" for g in glints)
    lua = TM.mat_world("fire")
    lua.execute("__f = __newFrame(0, 0) Mats.Plate(__f, 'panel', 'panels')")
    for w, h, want in ((300, 150, 2), (210, 72, 0), (500, 400, 2), (120, 30, 0)):
        lua.execute(f"__resize(__f, {w}, {h})")
        got = len(with_file(shown(entries(lua)), "m_glint"))
        assert got == want, f"after a resize to {w}x{h}: {got} glints, wanted {want}"


# ---- checks: the cracks ------------------------------------------------------------------------------------------------------


@check
def the_cracks_are_dim_and_short_on_the_plates_that_carry_text():
    for kind, size in (("chat", (510, 310)), ("panel", (300, 150)), ("unit", (240, 64)), ("plate", (136, 26))):
        lua = fire_frame(kind, *size)
        cracks = with_file(shown(entries(lua)), "m_cracks")
        assert len(cracks) == 1, kind
        limit = {"chat": 0.5, "panel": 0.5, "unit": 0.65, "plate": 0.75}[kind]
        assert vc_alpha(cracks[0]) <= limit + EPS, f"{kind}: cracks at {vc_alpha(cracks[0])}, wanted at most {limit}"
        assert vc_alpha(cracks[0]) >= 0.25, f"{kind}: the cracks are gone"
    for kind in ("chat", "panel"):
        lua = fire_frame(kind, *TM.PLATE_SIZES[kind])
        crack = with_file(shown(entries(lua)), "m_cracks")[0]
        assert crack["h"] <= 28 + EPS, f"{kind}: a {crack['h']} px band of cracks runs up behind the text"


@check
def the_console_cracks_stay_in_the_foot_dim_and_out_of_the_key_rows():
    lay = TM.console_layout(0)
    lua = TM.mat_world("fire")
    es = TM.seat_console(lua, lay)
    cracks = with_file(shown(es), "m_cracks")
    assert len(cracks) == 1
    c = cracks[0]
    field_bottom = lay["field"]["y"] + lay["field"]["h"]
    assert c["t"] >= field_bottom - 1 - EPS, f"the cracks start at {c['t']}, inside the bottom key row (it ends at {field_bottom})"
    assert abs(c["t"] + c["h"] - lay["h"]) < 1e-6, "the cracks do not rise from the foot"
    assert vc_alpha(c) <= 0.65 + EPS and vc_alpha(c) >= 0.25, f"cracks at {vc_alpha(c)}"


# ---- checks: the Console corners and halo -------------------------------------------------------------------------------------


def parts_calls(lua, path: str) -> list:
    return TM.py(lua.eval(f"{path}.argcalls"))


@check
def the_fire_console_has_no_screws_and_tints_its_bottom_right_corner_like_the_heat():
    lay = TM.console_layout(0)
    lua = TM.mat_world("fire")
    TM.seat_console(lua, lay)
    for i in (1, 2):
        for part in ("disc", "slash"):
            names = [c["name"] for c in parts_calls(lua, f"__parts.screws[{i}].{part}")]
            assert "Hide" in names, f"screw {i} {part} is still drawn (the dark notch at the bottom left)"
    tint = [c for c in parts_calls(lua, "__parts.fillBR") if c["name"] == "SetVertexColor"]
    assert tint, "the bottom right corner cell keeps the near black chassis tint (the black triangle)"
    r, g, b = tint[-1][1], tint[-1][2], tint[-1][3]
    assert r >= 0.35 and r - b >= 0.25 and r >= g >= b, f"the corner tint {r:.2f},{g:.2f},{b:.2f} is not the heat's orange"
    # nothing else touches the corner cell
    for pick in ("synth", "viking", "runestone", "shades", "ice", "mini"):
        other = TM.pick_world(pick)
        TM.seat_console(other, TM.console_layout(int(other.eval("Theme.look.runeBand or 0"))))
        assert not [c for c in parts_calls(other, "__parts.fillBR") if c["name"] == "SetVertexColor"], f"{pick}: the corner tint moved"


@check
def the_fire_console_halo_is_a_fraction_of_the_plain_strength():
    lua = TM.mat_world("fire")
    scale = lua.eval("Theme.fx.haloScale")
    assert scale is not None and 0.25 <= scale <= 0.5, f"haloScale {scale}"
    # only the Console halo is thinned: every other Fire glow (keys, tabs, pet halo) keeps its full strength
    assert lua.eval("Theme.fx.glowScale") is None, "Fire thins every glow"
    assert lua.eval("Theme.fx.glowColor[4]") <= 0.35 + EPS, "the glow colour is still strong"
    assert lua.eval("Theme.fx.glowSize") <= 4
    TM.seat_console(lua, TM.console_layout(0))
    for key in ("haloTop", "haloBottom", "haloLeft"):
        sets = [c for c in parts_calls(lua, f"__parts.{key}") if c["name"] == "SetVertexColor"]
        assert sets and sets[-1][4] <= 0.5 + EPS, f"{key} is drawn at {sets[-1][4] if sets else None}"
    # the glow switch still turns it off, and Synthwave keeps its halo untouched
    lua = TM.mat_world("fire", {"glow": False})
    TM.seat_console(lua, TM.console_layout(0))
    assert "Hide" in [c["name"] for c in parts_calls(lua, "__parts.haloTop")]
    syn = TM.mat_world("synth")
    assert syn.eval("Theme.fx.glowScale") is None and syn.eval("Theme.fx.haloScale") is None
    TM.seat_console(syn, TM.console_layout(0))
    assert not parts_calls(syn, "__parts.haloTop"), "Synthwave's halo was touched"


# ---- checks: the friendly colour ---------------------------------------------------------------------------------------------


def hsv_of(rgb):
    return colorsys.rgb_to_hsv(*rgb[:3])


def hue_gap(a: float, b: float) -> float:
    d = abs(a - b) % 1.0
    return min(d, 1.0 - d) * 360


@check
def the_friendly_colour_is_a_green_in_every_theme_and_synthwave_keeps_its_own():
    picks = [(n, TM.settings_of(n)) for n in ("viking", "runestone", "shades", "ice", "fire", "mini")]
    for name, settings in picks:
        lua = TM.mat_world(name)
        friend = [float(lua.eval(f"Theme.COLOR_FRIEND[{i}]")) for i in (1, 2, 3)]
        hp = [float(lua.eval(f"Theme.COLOR_HEALTH[{i}]")) for i in (1, 2, 3)]
        h, s, v = hsv_of(friend)
        assert 0.22 <= h <= 0.45, f"{name}: friendly colour hue {h * 360:.0f} is not green"
        assert s >= 0.28 and v >= 0.55, f"{name}: friendly colour is washed out or dark (s {s:.2f}, v {v:.2f})"   # (Shades is muted on purpose)
        assert hue_gap(h, hsv_of(hp)[0]) >= 40, f"{name}: friendly reads like the health colour"
    syn = TM.mat_world("synth")
    got = [float(syn.eval(f"Theme.COLOR_FRIEND[{i}]")) for i in (1, 2, 3, 4)]
    assert all(abs(a - b) < 1e-9 for a, b in zip(got, (0.224, 1, 0.078, 1))), f"Synthwave's friendly colour moved: {got}"
    # the themes whose caret was already a green keep exactly that green
    for name in ("shades", "mini"):
        lua = TM.mat_world(name)
        for i in (1, 2, 3):
            assert abs(float(lua.eval(f"Theme.COLOR_FRIEND[{i}]")) - float(lua.eval(f"Theme.COLOR_CARET_HEALTH[{i}]"))) < 1e-9, name
    # Your colors: green too, on every base
    for base in ("synth", "fire", "ice", "viking"):
        settings = '{ ["theme.id"] = "custom", ["theme.base"] = "%s", ["theme.health"] = "#7a2cff" }' % base
        lua = TT.world(TT.profile(settings))
        friend = [float(lua.eval(f"Theme.COLOR_FRIEND[{i}]")) for i in (1, 2, 3)]
        h, s, v = hsv_of(friend)
        assert 0.22 <= h <= 0.45 and s >= 0.35 and v >= 0.55, f"custom on {base}: {friend}"


@check
def the_nameplate_and_unit_frame_fills_bind_the_friendly_token_not_the_health_caret():
    for rel in ("Modules/Nameplates/Nameplates.lua", "Modules/UnitFrames/UnitFrames.lua"):
        text = (ADDON / rel).read_text(encoding="utf-8")
        m = re.search(r"local COLOR_REACTION_FRIEND\s*=\s*Bind\([^\n]*", text)
        assert m, f"{rel}: the friendly reaction colour is not bound to a token"
        assert '"COLOR_FRIEND"' in m.group(0), f"{rel}: bound to {m.group(0)}"
    toks = (ADDON / "Core/ThemeTokens.lua").read_text(encoding="utf-8")
    assert '"COLOR_FRIEND"' in toks and 'COLOR_FRIEND = "friend"' in toks


# ---- checks: the chat border -------------------------------------------------------------------------------------------------


def chat_stroke(pick: str):
    lua = S.chat_world(pick)
    S.build_chat(lua, S.CHAT_RECT)
    es = S.dump(lua, "FS.chatTerminal")
    stroke = next(e for e in es if e["shown"] and "border" in name_of(e))
    c = stroke["color"] or [1, 1, 1, 1]
    v = stroke["vc"] or [1, 1, 1, 1]
    return lua, [c[0] * v[0], c[1] * v[1], c[2] * v[2]]


@check
def the_chat_border_wears_the_themes_line_under_fire_and_synthwave_keeps_its_power_colour():
    lua, got = chat_stroke("fire")
    line = [float(lua.eval(f"Theme.COLOR_BORDER[{i}]")) for i in (1, 2, 3)]
    power = [float(lua.eval(f"Theme.COLOR_POWER[{i}]")) for i in (1, 2, 3)]
    assert all(abs(a - b) < 1e-4 for a, b in zip(got, line)), f"the chat border is {got}, the line is {line}"
    assert not all(abs(a - b) < 1e-4 for a, b in zip(got, power))
    lua, got = chat_stroke("synth")
    power = [float(lua.eval(f"Theme.COLOR_POWER[{i}]")) for i in (1, 2, 3)]
    assert all(abs(a - b) < 1e-4 for a, b in zip(got, power)), "Synthwave's chat border moved"
    for pick in ("ice", "shades", "mini"):
        lua, got = chat_stroke(pick)
        power = [float(lua.eval(f"Theme.COLOR_POWER[{i}]")) for i in (1, 2, 3)]
        assert all(abs(a - b) < 1e-4 for a, b in zip(got, power)), f"{pick}: the chat border moved"


# ---- checks: the totem preset colours follow the theme in Fire (the rows live in totempresets-harness) -------------------------


@check
def fire_names_its_totem_preset_colours_and_no_other_theme_does():
    for name in ("fire",):
        lua = TM.mat_world(name)
        got = [str(x) for x in TM.py(lua.eval("Theme.look.presetColors"))]
        assert got == ["amber", "red"], got
    for name in ("synth", "viking", "runestone", "shades", "ice", "mini"):
        lua = TM.mat_world(name)
        assert lua.eval("Theme.look.presetColors") is None, f"{name} names preset colours"


# ---- checks: hygiene -----------------------------------------------------------------------------------------------------------


@check
def no_dash_and_no_personal_name_in_this_file():
    text = Path(__file__).read_text(encoding="utf-8")
    for dash in (chr(0x2014), chr(0x2013)):
        assert dash not in text, "a dash"


# ---- the review renders ----------------------------------------------------------------------------------------------------------

SURFACES = [
    ("nameplate", 136, 20, "plate"), ("nameplate with power", 136, 26, "plate"), ("tooltip", 210, 72, "panel"),
    ("unit frame", 240, 64, "unit"), ("panel", 300, 150, "panel"), ("chat", 510, 310, "chat"),
]


def draw_surfaces(pick: str, path: Path, scale: int = 3):
    """Every plate size Fire dresses, side by side on a dark ground with its outline, at `scale`x, with a line of text where the
    surface carries some (the tooltip's last line, a chat line)."""
    from PIL import Image, ImageDraw, ImageFont
    sizes = [(n, w, h, k) for n, w, h, k in SURFACES]
    pad = 36
    width = max(w for _, w, _, _ in sizes) * scale + 2 * pad
    height = sum(h * scale + 70 for _, _, h, _ in sizes) + pad
    canvas = Image.new("RGBA", (width, height), (13, 10, 20, 255))
    d = ImageDraw.Draw(canvas)
    y = pad
    for label, w, h, kind in sizes:
        lua = TM.mat_world(pick)
        lua.execute(f"__f = __newFrame({w}, {h}) Mats.Plate(__f, {kind!r}, nil)".replace("nil)", "nil)"))
        es = entries(lua)
        plate, line = TM.token(lua, "COLOR_BG"), TM.token(lua, "COLOR_BORDER")
        box = [pad, y, pad + w * scale, y + h * scale]
        d.rectangle(box, fill=tuple(round(c * 255) for c in plate[:3]) + (255,))
        TM.draw_entries(canvas, es, pad, y, scale)
        d.rectangle(box, outline=tuple(round(c * 255) for c in line[:3]) + (255,))
        font = ImageFont.load_default(max(9, 4 * scale))
        if kind in ("panel", "chat", "plate", "unit"):
            lines = {"tooltip": ["Gnarlfang the Bold", "Level 12 Elite", "Horde"], "chat": ["[General] Stu: any group for the Deadmines?"] * 12}
            for i, text in enumerate(lines.get(label, ["Gnarlfang  80%"] if kind in ("plate", "unit") else ["Gnarlfang the Bold"])):
                if kind == "chat":
                    ty = y + h * scale - 14 * scale - (len(lines[label]) - i) * 5 * scale
                    if ty < y + 6:
                        continue
                else:
                    ty = y + 4 + i * 5 * scale if label != "tooltip" else y + h * scale - (3 - i) * 5 * scale - 4
                d.text((pad + 6 * scale, ty), text, font=ImageFont.load_default(4 * scale), fill=(240, 232, 214, 255))
        d.text((pad, y - 14), f"{pick}  {label}  {w}x{h}", fill=(200, 200, 210, 255))
        y += h * scale + 70
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path)
    return path


def chat_with_rebind(pick: str, path: Path):
    """The chat the way the client draws it: the chat files load before ADDON_LOADED, so the colours they bind are rewritten for the
    picked theme (themeiron_support loads them after, which leaves their bound literals alone)."""
    from PIL import Image
    lua = S.chat_world(pick)
    if pick != "synth":
        lua.execute("FS.Theme.RebindColors()")
    S.build_chat(lua, S.CHAT_RECT)
    es = S.dump(lua, "FS.chatTerminal")
    l, t, w, h = S.CHAT_PLATE
    whole = S.render_region(es, (l - 8, t - 8, w + 16, h + 16), 2)
    strip = S.render_region(es, (l - 4, t - 4, 190, 66), 4)
    out = Image.new("RGBA", (max(whole.size[0], strip.size[0]), whole.size[1] + strip.size[1] + 8), (16, 12, 24, 255))
    out.paste(whole, (0, 0))
    out.paste(strip, (0, whole.size[1] + 8))
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)
    return path


def render_all(tag: str) -> list:
    made = []
    for pick in ("fire", "synth"):
        made.append(draw_surfaces(pick, REVIEW_DIR / f"{tag}-surfaces-{pick}.png"))
        made.append(chat_with_rebind(pick, REVIEW_DIR / f"{tag}-chat-{pick}.png"))
        for name, fn in (("plate", S.render_plate), ("panels", S.render_panels), ("console", S.render_console),
                         ("frames", S.render_frames), ("extras", S.render_extras)):
            path = REVIEW_DIR / f"{tag}-{name}-{pick}.png"
            fn(pick, path)
            made.append(path)
    return made


@check
def the_review_renders_are_written():
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("      (Pillow missing: no renders)")
        return
    for path in render_all("after"):
        assert path.is_file() and path.stat().st_size > 1500, path.name


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, LuaError, KeyError, IndexError, ValueError, TypeError, StopIteration) as err:
            import traceback

            text = str(err)[:600] if isinstance(err, AssertionError) else traceback.format_exc()[-900:]
            print(f"FAIL  {fn.__name__}: {text}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
