#!/usr/bin/env python3
"""Runs the REAL GunsightPlayerCast.lua (your own side's small looks) with the real CastBars, Gunsight, boxes and tapes.

    python3 tools/gunsightplayercast-harness.py
    python3 tools/gunsightplayercast-harness.py --png PATH    (draws the three looks from the placed regions)
"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("gstarget", HERE / "gunsighttargetcast-harness.py")
TC = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(TC)
BX = TC.BX
SRC = BX.ADDON / "Modules/CombatHud/GunsightPlayerCast.lua"

BODY = r"""
local T = {}
local function look(name) FS.Config.Set("gunsight.player.look", name) end
local function head(W) return W.you.small.frame end
local function start(W) W.cast("player", "Slam", "C1", 100, 2); W.fire(W.you.S, "UNIT_SPELLCAST_START") end
local function stop(W) W.endCast("player"); W.fire(W.you.S, "UNIT_SPELLCAST_STOP", "C1"); if W.you.S.mode then W.you.S.run.onFinished() end end
local function tick(W) head(W)._scripts.OnUpdate(head(W), 0.03) end
local function asWarrior() UnitClass = function() return "Warrior", "WARRIOR" end end

function T.a_warrior_starts_on_the_cast_bar()
    local W = world({ beforeLoad = asWarrior }); eq(FS.Gunsight.PlayerLook(), "bar"); eq(W.you.veil._alpha, 0); W.clean()
end
function T.other_classes_start_on_full()
    local W = world(); eq(FS.Gunsight.PlayerLook(), "full"); eq(W.you.veil._alpha or 1, 1)
    start(W); eq(head(W)._shown, false); eq(W.you.box.frame._shown, true); W.clean()
end
function T.a_junk_look_reads_as_the_default() world(); look("nonsense"); eq(FS.Gunsight.PlayerLook(), "full") end
function T.without_the_file_it_is_the_full_look()
    local W = world({ beforeLoad = function() __yoursSrc = "local _, FS = ..." end })
    look("tag"); eq(FS.Gunsight.PlayerLook(), "full"); eq(W.you.small, nil); eq(W.you.veil, nil)
    start(W); eq(W.you.box.frame._shown, true); W.clean()
end
function T.a_small_look_shows_only_while_you_cast()
    for _, name in ipairs({ "bar", "feet", "tag" }) do
        local W = world(); look(name)
        eq(head(W)._shown, false, name .. " idle"); eq(W.you.veil._alpha, 0, name .. " bar idle")
        start(W)
        eq(head(W)._shown, true, name); eq(W.you.box.frame._shown, false, name .. " has no box")
        eq(W.you.veil._alpha, name == "bar" and 1 or 0, name .. " bar casting")
        stop(W); eq(head(W)._shown, false, name .. " over"); eq(W.you.veil._alpha, 0)
        look("full"); eq(W.you.veil._alpha, 1); eq(W.you.box.frame._shown, false, "no cast, no box"); W.clean()
    end
end
function T.switching_mid_cast_lands_at_once()
    local W = world(); start(W); look("tag")
    eq(head(W)._shown, true); eq(W.you.box.frame._shown, false); eq(W.you.veil._alpha, 0)
    look("full"); eq(head(W)._shown, false); eq(W.you.box.frame._shown, true, "the box is back mid cast"); eq(W.you.veil._alpha, 1)
    W.clean()
end
function T.the_strip_and_the_time_follow_the_cast()
    local W = world(); look("tag"); start(W); W.at(W.you.S, 101.5); tick(W)
    local s = W.you.small
    ok(tostring(s.name._text):upper():find("SLAM", 1, true)); eq(s.time._text, "0.5", "what is left")
    for _, strip in ipairs(s.strips) do near(strip._value, 0.75, 1e-6); eq(strip._shown, true) end
    W.clean()
end
function T.an_interrupt_says_so_and_stands_still_without_the_box()
    local W = world(); look("tag"); start(W); W.at(W.you.S, 101); tick(W)
    W.endCast("player"); W.fire(W.you.S, "UNIT_SPELLCAST_INTERRUPTED", "C1")
    local s = W.you.small
    eq(s.name._text, "INTERRUPTED"); eq(W.you.box.frame._shown, false); eq(head(W)._shown, true)
    __now = 101.4; tick(W); near(s.line._value, 0.5, 1e-6)
    W.cast("player", "Slam", "C2", 102, 2); W.fire(W.you.S, "UNIT_SPELLCAST_START")
    ok(tostring(s.name._text):upper():find("SLAM", 1, true)); eq(s.stopped, false); W.clean()
end
function T.a_secret_cast_is_left_to_the_engine()
    local W = world(); look("feet"); W.secretCast("player"); W.fire(W.you.S, "UNIT_SPELLCAST_START"); tick(W)
    eq(head(W)._shown, true); for _, strip in ipairs(W.you.small.strips) do ok(strip._timer) end
    W.clean()
end
function T.the_sample_shows_with_the_config_window()
    local on, gates = false, {}
    local W = world({ beforeLoad = function()
        FS.TargetPreviewOn = function() return on end
        FS.OnTargetGate = function(fn) gates[#gates + 1] = fn end
    end })
    local function flip(v) on = v; for _, fn in ipairs(gates) do fn() end end
    look("bar"); flip(true); eq(head(W)._shown, true); eq(W.you.veil._alpha, 1)
    look("full"); eq(head(W)._shown, false); look("tag"); start(W); eq(W.you.small.sampling, false)
    stop(W); flip(false); eq(head(W)._shown, false); W.clean()
end
function T.feet_and_tag_move_and_the_target_does_not_follow()
    local W = world(); local P = FS.GunsightPlayerCast.Provider
    UIParent.GetCenter = function(self) return self._w / 2, self._h / 2 end
    FS.Gunsight.root.GetCenter = function() return UIParent._w / 2, UIParent._h / 2 end
    for _, name in ipairs({ "full", "bar" }) do look(name); eq(P.Ready(), false) end
    for _, name in ipairs({ "feet", "tag" }) do
        look(name); local x, y = P.Offsets(); ok(P.Move(x + 60, y - 30))
        local nx, ny = P.Offsets(); near(nx, x + 60, 1e-6); near(ny, y - 30, 1e-6)
        eq(FS.Config.Get(FS.GunsightTargetCast.PLACE[name].x), nil); P.Reset(); near((P.Offsets()), x, 1e-6)
    end
    W.clean()
end
function T.the_tag_mirrors_the_targets()
    world(); local a, b = FS.GunsightTargetCast.C.looks.tag, FS.GunsightPlayerCast.C.looks.tag
    near(a.dx, -(b.dx + b.w), 1e-6); eq(a.dy, b.dy); eq(a.w, b.w)
end
function T.a_paint_allocates_nothing()
    local W = world(); look("tag"); start(W); W.at(W.you.S, 101)
    if jit then jit.off() end
    local fn, h = head(W)._scripts.OnUpdate, head(W)
    for _ = 1, 500 do fn(h, 0.03) end
    collectgarbage("collect"); collectgarbage("stop")
    local before = collectgarbage("count"); for _ = 1, 500 do fn(h, 0.03) end
    local used = collectgarbage("count") - before; collectgarbage("restart")
    ok(used < 1, "KB " .. used); W.clean()
end
__checks = T
"""

DUMP = r"""
return function(name)
    local W = world({ physH = 1440 })
    FS.Config.Set("gunsight.player.look", name)
    local s, out = W.you.small, {}
    local function put(kind, region)
        local p = region._points; local a = p.TOPLEFT or p.LEFT or p.RIGHT
        out[#out + 1] = { kind = kind, right = p.RIGHT ~= nil, x = a.x, y = a.y, w = region._w, h = region._h,
            scale = region._scale or 1, size = region._fontSize }
    end
    if s.plate._shown then put("plate", s.plate) end
    put("icon", s.icon)
    if s.runHost._shown then put("run", s.run) end
    if s.lineHost._shown then put("line", s.line) end
    put("name", s.name); put("time", s.time)
    return out, s.frame._w, s.frame._h
end
"""


def runtime():
    lua = TC.runtime()
    lua.globals()["__yoursSrc"] = SRC.read_text(encoding="utf-8")
    return lua


def source(body: str) -> str:
    needle = '__load("Modules/CombatHud/GunsightTape.lua", __tapeSrc)'
    return TC.source(body).replace(needle, '__load("Modules/CombatHud/GunsightPlayerCast.lua", __yoursSrc)\n    ' + needle)


def png(path: str) -> None:
    from PIL import Image, ImageDraw, ImageFont
    face = next(iter(sorted((BX.ADDON / "Media/Fonts").glob("*Mono*.ttf"))))
    cyan, z, y0 = (34, 224, 255), 3, 20
    sheet = Image.new("RGB", (1000, 460), (58, 74, 62))
    for name in ("bar", "feet", "tag"):
        regions, w, h = runtime().execute(source(DUMP))(name)
        img = Image.new("RGBA", (int(w * z) + 4, int(h * z) + 4))
        d = ImageDraw.Draw(img)
        for r in regions.values():
            s = r["scale"] * z
            x, y, rw, rh, k = r["x"] * s, -r["y"] * s, (r["w"] or 0) * s, (r["h"] or 0) * s, r["kind"]
            if k == "plate":
                d.rectangle((x, y, x + rw, y + rh), fill=(13, 6, 32, 210), outline=cyan)
            elif k == "icon":
                d.rectangle((x, y, x + rw, y + rh), fill=(120, 60, 20, 255), outline=cyan, width=2)
            elif k == "run":
                tile = 16 * s
                for i in range(int(rw / tile + .01)):
                    cx = x + i * tile
                    d.line([(cx, y), (cx + tile * .45, y + rh / 2), (cx, y + rh)], fill=cyan + ((255 if i * tile < rw * .55 else 50),), width=5)
            elif k == "line":
                d.rectangle((x, y, x + rw, y + rh), fill=(255, 255, 255, 40))
                d.rectangle((x + rw * .45, y, x + rw, y + rh), fill=cyan)
            else:
                f = ImageFont.truetype(str(face), int(r["size"] * z))
                d.text((x, y), "SLAM" if k == "name" else "0.7", font=f, fill=(255, 255, 255) if k == "name" else cyan,
                       anchor="rm" if r["right"] else "lm")
        sheet.paste(img, (20, y0), img)
        y0 += 145
    sheet.save(path)
    print("wrote", path)


def main() -> int:
    if "--png" in sys.argv:
        png(sys.argv[sys.argv.index("--png") + 1])
        return 0
    good, names = 0, re.findall(r"^function T\.(\w+)", BODY, re.M)
    for name in names:
        lua = runtime()
        try:
            lua.execute(source(BODY))
            lua.eval("__checks")[name]()
            good += 1
            print(f"ok    {name}")
        except BX.LuaError as e:
            print(f"FAIL  {name}: {e}")
    print(f"\n{good}/{len(names)} passed")
    return 0 if good == len(names) else 1


if __name__ == "__main__":
    sys.exit(main())
