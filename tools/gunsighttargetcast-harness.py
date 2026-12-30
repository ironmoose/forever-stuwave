#!/usr/bin/env python3
"""Runs the REAL GunsightTargetCast.lua (the small target looks) with the real CastBars, Gunsight, GunsightBoxes and
GunsightTape in the box harness's world.

    python3 tools/gunsighttargetcast-harness.py
    python3 tools/gunsighttargetcast-harness.py --png PATH    (draws the three looks, kickable and not, from the placed regions)

Covered: the default look per class, what each look shows and hides (box, bar, areas switch), the cast writes with plain and
secret values, the engine timed strips, the KICK and padlock tones, the config sample, the layout editor's provider, a rescale,
and that without the file everything is the full look.
"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("gsboxes", HERE / "gunsightboxes-harness.py")
BX = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BX)
SRC = BX.ADDON / "Modules/CombatHud/GunsightTargetCast.lua"

BODY = r"""
local T = {}
local KEY = "gunsight.target.look"
local function look(name) FS.Config.Set(KEY, name) end
local function head(W) return W.tgt.small.frame end
local function start(W, notInt)
    W.cast("target", "Shadow Bolt", "C1", 100, 3, notInt); W.fire(W.tgt.S, "UNIT_SPELLCAST_START")
end
local function stop(W, id) W.endCast("target"); W.fire(W.tgt.S, "UNIT_SPELLCAST_STOP", id or "C1") end
local function asWarrior() UnitClass = function() return "Warrior", "WARRIOR" end end

function T.a_warrior_starts_on_the_cast_bar_and_everyone_else_on_full()
    local W = world({ beforeLoad = asWarrior })
    eq(FS.Gunsight.TargetLook(), "bar"); eq(FS.Gunsight.TargetAreasOn(), true, "the class module stays")
    FS.Config.Set("gunsight.target.lookAreas", false); eq(FS.Gunsight.TargetAreasOn(), false); W.clean()
end
function T.other_classes_start_on_full()
    local W = world()
    eq(FS.Gunsight.TargetLook(), "full"); eq(FS.Gunsight.TargetAreasOn(), true)
    start(W); eq(head(W)._shown, false, "nothing small in the full look"); eq(W.tgt.gate._alpha or 1, 1)
    eq(W.tgt.castFrame._shown, true, "the bar's own KICK"); W.clean()
end
function T.a_junk_look_reads_as_the_default()
    world(); look("nonsense"); eq(FS.Gunsight.TargetLook(), "full")
end
function T.without_the_file_the_look_is_always_full()
    local W = world({ beforeLoad = function() __smallSrc = "local _, FS = ..." end })
    look("tag"); eq(FS.Gunsight.TargetLook(), "full"); eq(W.tgt.small, nil)
    start(W); eq(W.tgt.castFrame._shown, true); W.clean()
end
function T.a_small_look_shows_only_while_the_target_casts()
    for _, name in ipairs({ "bar", "feet", "tag" }) do
        local W = world(); look(name)
        eq(head(W)._shown, false, name .. " idle"); eq(W.tgt.gate._alpha, 0, name .. " bar idle")
        eq(W.tgt.box.frame._shown, false, name .. " has no box")
        start(W)
        eq(head(W)._shown, true, name .. " casting"); eq(W.tgt.gate._alpha, name == "bar" and 1 or 0, name .. " bar casting")
        eq(W.tgt.castFrame._shown, false, name .. " has its own KICK, not the bar's")
        ok(W.tgt.gate._shown, "alpha only: the readout ticker lives under the gate")
        stop(W); eq(head(W)._shown, false, name .. " over"); eq(W.tgt.gate._alpha, 0)
        look("full"); eq(W.tgt.gate._alpha, 1); eq(W.tgt.box.frame._shown, true, "the box is back")
        W.clean()
    end
end
function T.switching_looks_mid_cast_lands_at_once()
    local W = world(); start(W)
    look("tag"); eq(head(W)._shown, true); eq(W.tgt.gate._alpha, 0)
    look("bar"); eq(W.tgt.gate._alpha, 1)
    look("full"); eq(head(W)._shown, false); eq(W.tgt.castFrame._shown, true); W.clean()
end
function T.the_cast_writes_reach_the_small_look()
    local W = world(); look("tag"); start(W)
    local s = W.tgt.small
    ok(tostring(s.name._text):upper():find("SHADOW BOLT", 1, true), "name: " .. tostring(s.name._text))
    eq(s.icon._tex or s.icon._texture, "icon")
    W.at(W.tgt.S, 101)
    eq(s.tones.pink.time._text, "2.0", "what is left"); eq(s.tones.steel.time._text, "2.0")
    for _, strip in ipairs(s.strips) do eq(strip._shown, true); ok(strip._timer, "engine timed") end
    W.clean()
end
function T.a_secret_cast_is_only_handed_on()
    for _, name in ipairs({ "bar", "feet", "tag" }) do
        local W = world(); look(name); W.secretCast("target"); W.fire(W.tgt.S, "UNIT_SPELLCAST_START"); W.at(W.tgt.S, 101)
        eq(head(W)._shown, true)
        for _, tone in pairs(W.tgt.small.tones) do ok(rawequal(tone.frame._fromBool, __SECRET_BOOL), "the flag went to the engine") end
        W.clean()
    end
end
function T.only_kickable_casts_wear_pink_and_kick()
    local W = world(); look("tag")
    local pink, steel = W.tgt.small.tones.pink, W.tgt.small.tones.steel
    ok(pink.kick, "KICK rides the pink tone"); ok(steel.lock, "the padlock rides the steel tone")
    ok(has(W.tgt.fb.pink, pink.frame)); ok(has(W.tgt.fb.steel, steel.frame)); W.clean()
end
function T.the_sample_shows_with_the_config_window_and_goes_with_it()
    local on, gates = false, {}
    local W = world({ beforeLoad = function()
        FS.TargetPreviewOn = function() return on end
        FS.OnTargetGate = function(fn) gates[#gates + 1] = fn end
    end })
    local function flip(v) on = v; for _, fn in ipairs(gates) do fn() end end
    look("feet"); flip(true)
    eq(head(W)._shown, true); eq(W.tgt.small.tones.pink.time._text, "1.2")
    look("full"); eq(head(W)._shown, false, "no sample in the full look"); look("bar"); eq(head(W)._shown, true)
    start(W); eq(W.tgt.small.sampling, false, "a real cast wins")
    stop(W); flip(false); eq(head(W)._shown, false); W.clean()
end
function T.feet_and_tag_move_through_the_layout_editor_and_bar_does_not()
    local W = world()
    local P = FS.GunsightTargetCast.Provider
    UIParent.GetCenter = function(self) return self._w / 2, self._h / 2 end
    FS.Gunsight.root.GetCenter = function() return UIParent._w / 2, UIParent._h / 2 end
    for _, name in ipairs({ "full", "bar" }) do look(name); eq(P.Ready(), false, name); eq(P.Rect(), nil) end
    for _, name in ipairs({ "feet", "tag" }) do
        look(name); eq(P.Ready(), true)
        local x, y = P.Offsets()
        ok(P.Move(x - 100, y + 40))
        local nx, ny = P.Offsets(); near(nx, x - 100, 1e-6); near(ny, y + 40, 1e-6)
        ok(FS.Config.Get(FS.GunsightTargetCast.PLACE[name].x) ~= nil)
        P.Reset(); nx, ny = P.Offsets(); near(nx, x, 1e-6); near(ny, y, 1e-6)
    end
    W.clean()
end
function T.a_rescale_lays_it_out_again()
    local W = world(); look("tag")
    local w = head(W)._w or head(W):GetWidth()
    UIParent._h = 1080; UIParent._w = 1920; __fireEvent("UI_SCALE_CHANGED")
    near((head(W)._w or head(W):GetWidth()) / w, 0.75, 1e-3); W.clean()
end
__checks = T
"""

DUMP = r"""
return function(name, side)
    local W = world({ physH = 1440 })
    UIParent.GetCenter = function(self) return self._w / 2, self._h / 2 end
    FS.Gunsight.root.GetCenter = function() return UIParent._w / 2, UIParent._h / 2 end
    FS.Config.Set("gunsight.target.look", name)
    local s = W.tgt.small
    local out = {}
    local function put(kind, region, extra)
        local p = region._points
        local a = p.TOPLEFT or p.LEFT or p.RIGHT
        out[#out + 1] = { kind = kind, at = p.TOPLEFT and "TL" or p.LEFT and "L" or "R", x = a.x, y = a.y, w = region._w, h = region._h,
            scale = region._scale or 1, size = region._fontSize, extra = extra }
    end
    local t = s.tones[side]
    if s.plate._shown then put("plate", s.plate) end
    put("icon", s.icon)
    if t.runHost._shown then put("run", t.run) end
    if t.lineHost._shown then put("line", t.line) end
    put("name", s.name); put("time", t.time)
    if t.kick then put("kick", t.kick) else put("lock", t.lock) end
    return out, s.frame._w, s.frame._h
end
"""


def source(body: str) -> str:
    prefix = BX.checks_source()
    cut = prefix.index(BX.CHECKS_BODY)
    helpers = 'local function has(list, v) for _, r in ipairs(list) do if r == v then return true end end return false end\n'
    needle = '__load("Modules/CombatHud/GunsightTape.lua", __tapeSrc)'
    world = prefix[:cut].replace(needle, '__load("Modules/CombatHud/GunsightTargetCast.lua", __smallSrc)\n    ' + needle)
    return world.replace("local T = {}", "", 1) + helpers + body


def runtime():
    """The box harness's world, stopped just before it runs its own checks."""
    box = {}
    real = BX.checks_source

    class Stop(Exception):
        pass

    def grab():
        raise Stop
    lua_runtime = BX.LuaRuntime
    BX.LuaRuntime = lambda **kw: box.setdefault("lua", lua_runtime(**kw))
    BX.checks_source = grab
    try:
        BX.run_case("", MU, MB)
    except Stop:
        pass
    finally:
        BX.checks_source, BX.LuaRuntime = real, lua_runtime
    box["lua"].globals()["__smallSrc"] = SRC.read_text(encoding="utf-8")
    return box["lua"]


MU, MB = BX.TH.mockup_tape(), BX.mockup_boxes()


def png(path: str) -> None:
    from PIL import Image, ImageDraw, ImageFont
    font_file = BX.ADDON / "Media/Fonts"
    face = next(iter(sorted(font_file.glob("*Mono*.ttf"))))
    tones = {"pink": (255, 46, 151), "steel": (141, 147, 166)}
    sheet = Image.new("RGB", (1500, 520), (58, 74, 62))
    y0 = 20
    for name in ("bar", "feet", "tag"):
        for col, side in enumerate(("pink", "steel")):
            regions, w, h = runtime().execute(source(DUMP))(name, side)
            z, x0 = 2, 20 + col * 740
            img = Image.new("RGBA", (int(w * z) + 4, int(h * z) + 4))
            d = ImageDraw.Draw(img)
            tone = tones[side]
            for r in regions.values():
                x, y, s = r["x"] * r["scale"] * z, -r["y"] * r["scale"] * z, r["scale"] * z
                rw, rh = (r["w"] or 0) * s, (r["h"] or 0) * s
                k = r["kind"]
                if k == "plate":
                    d.rectangle((x, y, x + rw, y + rh), fill=(13, 6, 32, 210), outline=tone)
                elif k == "icon":
                    d.rectangle((x, y, x + rw, y + rh), fill=(120, 60, 20, 255), outline=tone, width=2)
                elif k == "run":
                    tile = 16 * s
                    for i in range(int(rw / tile + .01)):
                        cx, lit = x + i * tile, i * tile < rw * .55
                        d.line([(cx, y), (cx + tile * .45, y + rh / 2), (cx, y + rh)], fill=tone + ((255 if lit else 50),), width=6)
                    d.rectangle((x + rw * .55, y, x + rw * .55 + 5, y + rh), fill=(255, 255, 255, 255))
                elif k == "line":
                    d.rectangle((x, y, x + rw, y + rh), fill=(255, 255, 255, 40))
                    d.rectangle((x, y, x + rw * .55, y + rh), fill=tone)
                elif k in ("name", "time"):
                    f = ImageFont.truetype(str(face), int(r["size"] * z))
                    white = k == "name" or name == "feet"
                    d.text((x, y), "SHADOW BOLT" if k == "name" else "1.2", font=f, fill=(255, 255, 255) if white else tone, anchor="lm")
                elif k == "kick":
                    d.rectangle((x, y, x + rw, y + rh), fill=(40, 8, 30, 255), outline=tone, width=2)
                    d.text((x + rw / 2, y + rh / 2), "KICK", font=ImageFont.truetype(str(face), 26), fill=tone, anchor="mm")
                elif k == "lock":
                    d.rectangle((x - rw, y - rh / 2, x, y + rh / 2), outline=tone, width=3)
            sheet.paste(img, (x0, y0), img)
        y0 += 160
    sheet.save(path)
    print("wrote", path)


def main() -> int:
    if "--png" in sys.argv:
        png(sys.argv[sys.argv.index("--png") + 1])
        return 0
    code = re.sub(r"--[^\n]*", "", SRC.read_text(encoding="utf-8"))
    results = [("no_onupdate_and_no_cast_read", None if not re.search(r"OnUpdate|UnitCasting|UnitChannel|RegisterEvent", code)
                else "GunsightTargetCast.lua must not poll, listen or read a cast")]
    names = re.findall(r"^function T\.(\w+)", BODY, re.M)
    for name in names:
        lua = runtime()
        try:
            lua.execute(source(BODY))
            lua.eval("__checks")[name]()
            results.append((name, None))
        except BX.LuaError as e:
            results.append((name, str(e)))
    for name, err in results:
        print(f"FAIL  {name}: {err}" if err else f"ok    {name}")
    good = sum(1 for _, e in results if not e)
    print(f"\n{good}/{len(results)} passed")
    return 0 if good == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
