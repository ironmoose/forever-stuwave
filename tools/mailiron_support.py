#!/usr/bin/env python3
"""Support for tools/mailiron-harness.py: the real Modules/Skins/Mail.lua booted under a PICKED theme in the mailskin harness' mock
mailbox (a small widget engine with a real anchor solver; NOT the client).

The mailskin harness loads Theme.lua alone (Synthwave). This one loads the files the client loads up to Mail.lua in .toc order:
Theme.lua, ThemeChromeData.lua, ThemeTokens.lua, ThemeMaterials.lua, HeldArt.lua, ButtonSkins.lua, PanelSkins.lua, then Mail.lua
itself, fires ADDON_LOADED (the pick is applied there, and every colour a file bound to a token is rewritten) and only then lets the
skins that waited on the module switch build, the way the client does it. It records every texture (file, colour, tint, tex coords, slice
margins, rect in physical pixels) and every fontstring the windows would draw, in the order the engine draws them, so a scene can
be pinned by hash (every theme that is not an iron one has to draw exactly what it drew before) and composited with the real baked
TGAs (the themematerials harness' compositor, one texel a physical pixel) for a look.
"""

from __future__ import annotations

import hashlib
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"

try:
    from lupa.luajit21 import LuaError, LuaRuntime  # noqa: F401
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


MS = _load("mailskin_harness", "mailskin-harness.py")
TM = _load("themematerials_harness", "themematerials-harness.py")
TT = TM.TT

SOURCES = dict(MS.SOURCES)
for _name, _path in {
    "ThemeChromeData": "Core/ThemeChromeData.lua",
    "ThemeTokens": "Core/ThemeTokens.lua",
    "ThemeMaterials": "Core/ThemeMaterials.lua",
    "ButtonSkins": "Core/ButtonSkins.lua",
}.items():
    SOURCES[_name] = (ADDON / _path).read_text(encoding="utf-8")

# The mock, grown: tex coords and tiling are recorded, and the theme files load in .toc order with the pick applied between the
# theme files and the skins (a skin built at its own ADDON_LOADED sees the swapped tokens).
EXTRA = r"""
local Obj = getmetatable(UIParent)
function Obj:SetTexCoord(a, b, c, d) self.tc = { a, b, c, d } end
function Obj:SetHorizTile(v) self.htile = v and true or false end
function Obj:SetVertTile(v) self.vtile = v and true or false end
local baseSetTexture = Obj.SetTexture
function Obj:SetTexture(path, h, v) baseSetTexture(self, path); self.wrapH, self.wrapV = h, v end
function Obj:SetTextureSliceMargins(l, t, r, b) self.slice = l end

PICK = "synth"
TOGGLES = {}

local function load(name)
    local chunk, err = loadstring(SOURCES[name], "=" .. name .. ".lua")
    if not chunk then error(err) end
    chunk("forever-stuwave", FS)
end

-- A settings store with the shape ThemeTokens reads (Config.lua itself is a client side store this mock does not need)
local function newConfig()
    local defaults, saved = {}, { ["theme.id"] = PICK }
    for k, v in pairs(TOGGLES) do saved["theme." .. k] = v end
    return {
        RegisterDefault = function(k, v) defaults[k] = v end,
        Get = function(k) if saved[k] ~= nil then return saved[k] end return defaults[k] end,
        Set = function(k, v) saved[k] = v return true end,
        EnsureLoaded = function() end,
    }
end

function LoadThemed(pick, toggles)
    PICK, TOGGLES = pick or "synth", toggles or {}
    FS = { LogDegradeOnce = function(key, msg) DEGRADED[#DEGRADED + 1] = key .. " :: " .. tostring(msg) end }
    FS.FrameHelpers = { PixelsPerUnit = function() return PPU end }
    FS.Layout = { Scale = function() return 1 end, ForwardError = function(err) DEGRADED[#DEGRADED + 1] = "forward :: " .. tostring(err) end }
    FS.Config = newConfig()
    -- Core/ModuleSwitch.lua's gate, as it is before the saved switches are read: a skin that registers at file scope waits for
    -- ADDON_LOADED (after the theme swap, which registers first) and then runs.
    local queue, loaded = {}, false
    FS.ModuleSwitch = {
        Loaded = function() return loaded end,
        WhenOn = function(_, fn) if loaded then fn() else queue[#queue + 1] = fn end end,
        MarkBuilt = function() end,
        On = function() return true end,
    }
    for _, name in ipairs({ "Theme", "ThemeChromeData", "ThemeTokens", "ThemeMaterials", "HeldArt", "ButtonSkins", "PanelSkins", "Mail" }) do
        load(name)
    end
    Fire("ADDON_LOADED", "forever-stuwave")
    loaded = true
    for _, fn in ipairs(queue) do fn() end
    return FS
end

-- Opens the scene the way the client does (see the mailskin harness' PRELUDE).
function OpenScene(kind)
    ShowInbox()
    Fire("PLAYER_ENTERING_WORLD")
    ShowInbox()
    if kind == "letter" then
        ShowInbox(1)
    elseif kind == "receipt" then
        function GetInboxInvoiceInfo() return "seller", "Bolt of Woolen Cloth", "Cuddly Cow", 1467, 0, 100, 73, 0, nil, nil, 3 end
        ShowInbox(1)
    elseif kind == "states" then
        ShowInbox(1)
        local mine = Mine()
        OpenAllMail:RunScript("OnEnter")
        OpenMailDeleteButton:RunScript("OnMouseDown", "LeftButton")
        OpenMailReplyButton:Disable()
        mine.header.switch.segs[2].button:RunScript("OnEnter")
        MailFrameCloseButton:RunScript("OnEnter")
        FlushTimers()
    elseif kind == "send" then
        ShowSend({ [1] = true })
        SendMailMoneyGold:SetText("12")
        SendMailMoneyGold:RunScript("OnTextChanged")
        FlushTimers()
    end
end

-- ---- the recorded scene ------------------------------------------------------------------------------------------------------

local function shownChain(o)
    while o do
        if o.shown == false then return false end
        o = o.parent
    end
    return true
end
local function alphaChain(o)
    local a = 1
    while o do a = a * (o.alpha or 1); o = o.parent end
    return a
end
local LAYER_RANK = { BACKGROUND = 1, BORDER = 2, ARTWORK = 3, OVERLAY = 4, HIGHLIGHT = 5 }
local function nums(t)
    if type(t) ~= "table" then return nil end
    local out = {}
    for i = 1, #t do if type(t[i]) == "number" then out[i] = t[i] else return nil end end
    return out
end

-- Every region of the frames under `roots` in the order the engine draws them: frames by (level, creation), each frame's regions
-- by layer, sublevel and creation. Rects are physical pixels from the top left of `ref` (the window that is first of the roots).
function DumpScene(roots)
    local frames = {}
    local function collect(f)
        frames[#frames + 1] = f
        for _, c in ipairs(f.children) do collect(c) end
    end
    for _, r in ipairs(roots) do collect(r) end
    table.sort(frames, function(x, y)
        if x.level ~= y.level then return x.level < y.level end
        return x.seq < y.seq
    end)
    local out = {}
    for rank, f in ipairs(frames) do
        local regions = {}
        for _, r in ipairs(f.regions) do regions[#regions + 1] = r end
        table.sort(regions, function(x, y)
            local lx, ly = LAYER_RANK[x.layer] or 3, LAYER_RANK[y.layer] or 3
            if lx ~= ly then return lx < ly end
            if (x.sub or 0) ~= (y.sub or 0) then return (x.sub or 0) < (y.sub or 0) end
            return x.seq < y.seq
        end)
        for _, o in ipairs(regions) do
            local l, t, r, b = Px(o, UIParent)
            local e = {
                kind = o.kind, owner = f.fsName or "", frame = rank, layer = o.layer, sub = o.sub or 0,
                shown = shownChain(o) and true or false, alpha = alphaChain(o),
                l = l, t = t, r = r, b = b,
            }
            if o.kind == "Texture" then
                e.file, e.color, e.vc, e.tc = o.path, nums(o.color), nums(o.vertex), nums(o.tc)
                e.blend, e.slice, e.htile, e.vtile = o.blend, o.slice, o.htile, o.vtile
            else
                e.text, e.size, e.tcolor, e.justify = o.text, (o.size or 12) * PPU, nums(o.textColor), o.justify
            end
            out[#out + 1] = e
        end
    end
    return out
end
"""


def runtime(pick: str, toggles: dict | None = None):
    """A fresh Lua runtime: the mock, its growth, the stock mailbox, and Mail.lua loaded under `pick`."""
    rt = LuaRuntime(unpack_returned_tuples=False)
    g = rt.globals()
    g.SOURCES = rt.table_from(SOURCES)
    rt.execute(MS.MOCK)
    rt.execute("BuildBlizzard()")
    rt.execute(EXTRA)
    return rt


def scene(pick: str, kind: str, toggles: dict | None = None, ppu: float | None = None):
    """The recorded regions of the mail windows after `kind` ("inbox", "letter", "receipt", "states" or "send") under theme `pick`: a list of
    dicts, shown or not, in draw order. Rects are physical pixels from the screen's top left."""
    rt = runtime(pick)
    if ppu is not None:
        rt.execute(f"PPU = {ppu}")
    tog = ", ".join(f'{k} = {"true" if v else "false"}' for k, v in (toggles or {}).items())
    roots = "{ MailFrame }" if kind in ("inbox", "send") else "{ MailFrame, OpenMailFrame }"
    out = rt.execute(
        f"""
        local FS = LoadThemed({pick!r}, {{ {tog} }})
        OpenScene({kind!r})
        assert(#DEGRADED == 0, "degraded: " .. table.concat(DEGRADED, " | "))
        return DumpScene({roots})
        """
    )
    return TM.py(out), rt


def lua(rt, code: str):
    return TM.py(rt.execute(code))


# ---- the scene as text and as a hash ----------------------------------------------------------------------------------------

def _num(v):
    if isinstance(v, float):
        return f"{v:.3f}"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(_num(x) for x in v) + "]"
    return str(v)


KEYS = ("kind", "owner", "frame", "layer", "sub", "shown", "alpha", "l", "t", "r", "b", "file", "color", "vc", "tc", "blend", "slice",
        "htile", "vtile", "text", "size", "tcolor", "justify")


def scene_text(entries: list) -> str:
    """Every region, hidden ones included, one line each with everything the client would be told about it."""
    return "\n".join("|".join(_num(e.get(k)) for k in KEYS) for e in entries)


def scene_sha(entries: list) -> str:
    return hashlib.sha256(scene_text(entries).encode("utf-8")).hexdigest()


# ---- compositing -------------------------------------------------------------------------------------------------------------

def _entry_for_compositor(e: dict, i: int) -> dict | None:
    """A recorded region as the themematerials compositor wants a texture (physical pixels, one texel a pixel)."""
    if e["kind"] != "Texture" or not e["shown"] or e["alpha"] <= 0:
        return None
    out = {
        "kind": "Texture", "shown": True, "layer": "ARTWORK", "sub": 0, "order": i, "depth": i, "alpha": e["alpha"],
        "l": e["l"], "t": e["t"], "w": e["r"] - e["l"], "h": e["b"] - e["t"], "file": None, "color": None, "vc": e.get("vc"),
        "tc": e.get("tc"), "blend": e.get("blend") or "BLEND", "htile": bool(e.get("htile")), "vtile": bool(e.get("vtile")),
        "slice": [e["slice"]] * 4 if e.get("slice") else None, "groups": [], "clip": None, "filter": None,
    }
    if e.get("color"):
        out["color"] = e["color"]
    elif e.get("file"):
        if "Icons" in e["file"]:
            out["color"] = [0.78, 0.63, 0.31, 1]
        else:
            out["file"] = e["file"]
    else:
        return None
    return out


def render(entries: list, path: Path, scale: int = 1, margin: int = 24, background=(11, 6, 24)):
    """Composites the scene over a flat ground and the text over it in draw order; saves a PNG."""
    from PIL import Image, ImageDraw, ImageFont

    boxes = [(e["l"], e["t"], e["r"], e["b"]) for e in entries if e["shown"] and e["alpha"] > 0 and (
        (e["kind"] == "Texture" and (e.get("color") or e.get("file"))) or (e["kind"] == "FontString" and e.get("text")))]
    ox = min(b[0] for b in boxes) - margin
    oy = min(b[1] for b in boxes) - margin
    W = int(max(b[2] for b in boxes) - ox + margin)
    H = int(max(b[3] for b in boxes) - oy + margin)
    canvas = Image.new("RGBA", (W * scale, H * scale), background + (255,))
    fonts: dict = {}
    run: list = []

    def flush():
        if run:
            TM.draw_entries(canvas, run, -ox * scale, -oy * scale, scale)
            run.clear()

    for i, e in enumerate(entries):
        if e["kind"] == "Texture":
            c = _entry_for_compositor(e, i)
            if c:
                run.append(c)
            continue
        if not (e["shown"] and e["alpha"] > 0 and e.get("text")):
            continue
        flush()
        tc = e.get("tcolor") or [1, 1, 1, 1]
        rgba = (tc[0], tc[1], tc[2], (tc[3] if len(tc) > 3 else 1) * e["alpha"])
        col = tuple(int(max(0, min(1, rgba[k])) * 255 + 0.5) for k in range(4))
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        size = max(6, round((e["size"] or 12) * scale))
        font = fonts.setdefault(size, ImageFont.truetype(str(MS.FONT), size))
        segments, color, pos = [], col, 0
        text = e["text"]
        for m in re.finditer(r"\|c([0-9a-fA-F]{8})|\|r", text):
            if m.start() > pos:
                segments.append((text[pos:m.start()], color))
            if m.group(1):
                h = m.group(1)
                color = (int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16), col[3])
            else:
                color = col
            pos = m.end()
        segments.append((text[pos:], color))
        total = sum(font.getlength(s) for s, _ in segments)
        l, t, r, b = ((e["l"] - ox) * scale, (e["t"] - oy) * scale, (e["r"] - ox) * scale, (e["b"] - oy) * scale)
        just = e.get("justify") or "LEFT"
        x = l if just == "LEFT" else (r - total if just == "RIGHT" else (l + r) / 2 - total / 2)
        cy = (t + b) / 2
        for s, c in segments:
            d.text((x, cy), s, font=font, fill=c, anchor="lm")
            x += font.getlength(s)
        canvas.alpha_composite(layer)
    flush()
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(path)
    return canvas
