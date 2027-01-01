#!/usr/bin/env python3
"""Support for tools/themeiron-harness.py: the real chat files and the real theme files booted in a RECORDING stub of the client.

Every texture keeps its file, anchors, size, tex coords, tint and slice margins; every fontstring its text and size (NOT the
client: the layout is the real Lua's, solved here, and the pixels are the real baked TGAs composited by the themematerials
harness' compositor). Used to build the chat window the way Chat.SkinChatFrame does, and a nameplate's chrome the way
Nameplates.lua does, and to read the recorded layout back as a list of regions.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"

try:
    from lupa.luajit21 import LuaError  # noqa: F401
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TT = _load("themetokens_harness", "themetokens-harness.py")
TM = _load("themematerials_harness", "themematerials-harness.py")


# ---- the recording client, grown to hold the chat files ------------------------------------------------------------------

EXT = r"""
-- The themematerials recorder, grown: fontstrings, scripts, events, frame levels, SetPoint overloads, SetAllPoints to a frame,
-- and a no-op for any method name the chat files call that has no meaning in a layout record. A FIELD the client leaves nil
-- stays nil (only names that look like methods answer).
local probe = __newFrame(1, 1)
local Frame = getmetatable(probe)
local Tex = getmetatable(probe:CreateTexture())
local noop = function() end
local METHOD = { "^Set", "^Get", "^Is", "^Has", "^Enable", "^Disable", "^Register", "^Unregister", "^Hook", "^Clear", "^Hide$", "^Show$",
    "^Raise", "^Lower", "^Stop", "^Play", "^Create", "^Add", "^Fade", "^Lock", "^Unlock", "^Toggle", "^Click", "^Highlight", "^Preserve" }
local function fallback(_, key)
    if type(key) ~= "string" then return nil end
    for _, p in ipairs(METHOD) do
        if key:find(p) then return noop end
    end
    return nil
end
setmetatable(Frame, { __index = fallback })
setmetatable(Tex, { __index = fallback })
Frame.GetNumPoints = function(self) return #self.points end

local function setPoint(self, point, rel, relPoint, x, y)
    if type(rel) == "number" then x, y, rel, relPoint = rel, relPoint, nil, nil
    elseif type(relPoint) == "number" then x, y, relPoint = relPoint, x, nil end
    if type(rel) ~= "table" then rel = self.parent end
    self.points[#self.points + 1] = { point, rel, relPoint or point, x or 0, y or 0 }
end
local function setAllPoints(self, rel)
    self.points = {}
    if type(rel) == "table" then
        self.points[1] = { "TOPLEFT", rel, "TOPLEFT", 0, 0 }
        self.points[2] = { "BOTTOMRIGHT", rel, "BOTTOMRIGHT", 0, 0 }
    end
end
for _, class in ipairs({ Frame, Tex }) do
    class.SetPoint = setPoint
    class.SetAllPoints = setAllPoints
    function class:SetFrameLevel(n) self.level = n end
    function class:GetFrameLevel()
        if self.level then return self.level end
        if not __parentLevels then return 1 end
        local p = self.parent
        return (p and p.GetFrameLevel and p:GetFrameLevel() or 0) + 1
    end
    function class:SetFrameStrata(s) self.strata = s end
    function class:GetFrameStrata() return self.strata or "LOW" end
    function class:GetObjectType() return self.kind end
    function class:GetName() return self.name end
    function class:SetParent(p)
        local list = self.regions and "children" or "regions"
        if self.parent and self.parent[list] then
            for i, c in ipairs(self.parent[list]) do if c == self then table.remove(self.parent[list], i) break end end
        end
        self.parent = p
        if p and p[list] then p[list][#p[list] + 1] = self end
    end
    function class:GetEffectiveAlpha() return self.alpha or 1 end
    function class:GetEffectiveScale() return 1 end
    function class:SetFont(path, size, flags) self.fontInfo = { path, size, flags } self.size = size end
    function class:GetFont() local f = self.fontInfo or { "Fonts\\FRIZQT__.TTF", 12, "" } return f[1], f[2], f[3] end
    function class:SetTextColor(r, g, b, a) self.tcolor = { r, g, b, a or 1 } end
    function class:SetDrawLayer(layer, sub) self.layer, self.sub = layer, sub or 0 end
    function class:GetDrawLayer() return self.layer, self.sub end
    function class:SetTextInsets(l, r, t, b) self.insets = { l, r, t, b } end
    function class:GetTextInsets() local i = self.insets or { 0, 0, 0, 0 } return i[1], i[2], i[3], i[4] end
    function class:GetRegions() return unpack(self.regions or {}) end
    function class:GetChildren() return unpack(self.children or {}) end
    function class:RegisterEvent(e) self._events = self._events or {} self._events[e] = true end
    function class:UnregisterEvent(e) if self._events then self._events[e] = nil end end
    function class:SetScript(k, fn) self._scripts = self._scripts or {} self._scripts[k] = fn end
    function class:GetScript(k) return self._scripts and self._scripts[k] end
    function class:IsVisible() return self.shown end
    function class:GetLeft() return rectOfExt(self).l end
    function class:GetTop() return rectOfExt(self).t end
end
function Tex:SetShown(v) self.shown = v and true or false end

-- fontstrings are regions of their frame with a text and an advance of 0.6 em a glyph (the face is a monospace)
local function sizeText(fs)
    local size = fs.size or 12
    fs.w = #(fs.text or "") * size * 0.6
    fs.h = size + 2
end
function Frame:CreateFontString(name, layer, template, sub)
    local fs = setmetatable({ kind = "FontString", parent = self, points = {}, groups = {}, shown = true, alpha = 1, blend = "BLEND",
        vc = { 1, 1, 1, 1 }, layer = layer or "ARTWORK", sub = sub or 0, order = #self.regions + 1, text = "", size = 12 }, Tex)
    function fs:SetText(t) self.text = tostring(t or "") sizeText(self) end
    function fs:GetText() return self.text end
    function fs:GetStringWidth() return self.w or 0 end
    function fs:GetStringHeight() return self.h or 0 end
    function fs:SetFont(path, size, flags) self.fontInfo = { path, size, flags } self.size = size sizeText(self) end
    function fs:SetJustifyH() end
    function fs:SetWordWrap() end
    self.regions[#self.regions + 1] = fs
    return fs
end

local baseCreate = CreateFrame
function CreateFrame(kind, name, parent, template)
    local f = baseCreate(kind, name, parent or UIParent)
    f.kind, f.name, f._scripts, f._events = kind, name, {}, {}
    if name then _G[name] = f end
    __frames[#__frames + 1] = f
    return f
end
-- a rect for the frames the chat files call GetLeft / GetTop on
function rectOfExt(o) return __rectOf(o) end
"""

# the draw order the client gives: a frame without a level of its own sits one above its parent; regions order by layer,
# sublevel and creation inside their frame
DUMP = r"""
-- a field a stub widget left as something other than a string or a list of numbers (a texture handed in as a file) is no value
function __str(v) if type(v) == "string" then return v end end
function __nums(v)
    if type(v) ~= "table" then return nil end
    for _, x in pairs(v) do if type(x) ~= "number" then return nil end end
    return v
end
function __dump2(root)
    local out = {}
    local function walk(f, shown, outer, level)
        local here = shown and f.shown and not (__hideZeroAlpha and f.alpha == 0)
        local own = f.level or (level + 1)
        local clip = (f.clips and __rectOf(f)) or outer
        for _, t in ipairs(f.regions) do
            local R = __rectOf(t)
            out[#out + 1] = { kind = t.kind, file = __str(t.file), color = __nums(t.color), vc = __nums(t.vc), desat = t.desat, alpha = t.alpha, blend = t.blend,
                htile = t.htile, vtile = t.vtile, tc = __nums(t.tc), l = R.l, t = R.t, w = R.w, h = R.h, shown = here and t.shown, layer = t.layer,
                sub = t.sub, order = t.order, slice = t.slice, filter = t.filter, depth = own, text = __str(t.text), tcolor = __nums(t.tcolor),
                size = t.size, groups = {}, clip = clip and { l = clip.l, t = clip.t, w = clip.w, h = clip.h } or nil,
                owner = f.name or f.tag }
            local e = out[#out]
            for k, v in pairs(e) do
                local ok = type(v) ~= "table" or k == "groups" or ((k == "slice" or k == "clip" or k == "color" or k == "vc" or k == "tc" or k == "tcolor") and __nums(v))
                if type(v) == "function" or type(v) == "userdata" or not ok then e[k] = nil end
            end
        end
        for _, c in ipairs(f.children) do walk(c, here, clip, own) end
    end
    walk(root, true, nil, 0)
    return out
end
function __rectOf(o)
    if o.rect then return o.rect end
    if #o.points == 0 then return __rectOf(o.parent) end
    local FR = { TOPLEFT = { 0, 0 }, TOP = { .5, 0 }, TOPRIGHT = { 1, 0 }, LEFT = { 0, .5 }, CENTER = { .5, .5 }, RIGHT = { 1, .5 },
        BOTTOMLEFT = { 0, 1 }, BOTTOM = { .5, 1 }, BOTTOMRIGHT = { 1, 1 } }
    local xs, ys = {}, {}
    for _, p in ipairs(o.points) do
        local R = __rectOf(p[2])
        local f, rf = FR[p[1]], FR[p[3]]
        xs[#xs + 1] = { f[1], R.l + rf[1] * R.w + p[4] }
        ys[#ys + 1] = { f[2], R.t + rf[2] * R.h - p[5] }
    end
    local function solve(c, size)
        if #c >= 2 and c[1][1] ~= c[2][1] then
            local len = (c[2][2] - c[1][2]) / (c[2][1] - c[1][1])
            return c[1][2] - c[1][1] * len, len
        end
        local len = size or 0
        return c[1][2] - c[1][1] * len, len
    end
    local l, w = solve(xs, o.w)
    local t, h = solve(ys, o.h)
    return { l = l, t = t, w = w, h = h }
end
"""

CHAT_WORLD = r"""
UIParent = __newFrame(2560, 1440)
UIParent.name = "UIParent"
GameTooltip = nil

-- the stock chat the skin reseats: ChatFrame1 (General, up) and ChatFrame2 (Combat Log, docked, hidden), each with an edit box
local function stockWindow(i, shown, name)
    local f = CreateFrame("ScrollingMessageFrame", "ChatFrame" .. i)
    f.id = i
    function f:GetID() return i end
    f.shown = shown
    f.tag = name
    local box = CreateFrame("EditBox", "ChatFrame" .. i .. "EditBox", UIParent)
    function box:GetID() return i end
    local header = box:CreateFontString("ChatFrame" .. i .. "EditBoxHeader", "ARTWORK")
    header:SetText("")
    header.shown = false
    function header:IsShown() return false end
    _G["ChatFrame" .. i .. "EditBoxHeader"] = header
    local tab = CreateFrame("Button", "ChatFrame" .. i .. "Tab", UIParent)
    function tab:GetID() return i end
    return f
end
local cf1, cf2 = stockWindow(1, true, "General"), stockWindow(2, false, "Combat Log")
cf1.rect = nil
local host = CreateFrame("Frame", nil, cf1)
cf1.FontStringContainer = host
GeneralDockManager = CreateFrame("Frame", "GeneralDockManager", UIParent)
FCFDock_GetChatFrames = function() return { cf1, cf2 } end
FCF_SelectDockFrame = function() end
GetChatWindowInfo = function(id) return id == 1 and "General" or "Combat Log", 14 end
C_FriendList = { GetNumOnlineFriends = function() return 14 end }
BNGetNumFriends = function() return 0, 0 end
"""


def chat_world(pick: str, toggles: dict | None = None):
    """The real theme files and the real chat files, the pick applied at ADDON_LOADED, the recording client, and the stock
    chat windows seated at a 510 x 310 rect with its centre at the screen's lower left third."""
    lua = TT.new_lua()
    lua.execute(TM.RECORDER)
    lua.execute(EXT)
    lua.execute(DUMP)
    lua.execute("UIParent = __newFrame(2560, 1440) UIParent.name = 'UIParent'")
    sources = {
        "src_theme": TT.THEME, "src_layout": TT.LAYOUT, "src_config": TT.CONFIG, "src_tokens": TT.TOKENS, "src_chrome": TT.CHROME,
        "src_materials": TM.MATERIALS,
    }
    chat = {name: ADDON / f"Modules/Chat/{name}.lua" for name in
            ("ChatCore", "ChatTabs", "ChatEditBox", "ChatTermBar", "ChatFrameSkin")}
    for key, path in sources.items():
        setattr(lua.globals(), key, TT.read(path))
    for name, path in chat.items():
        setattr(lua.globals(), "src_" + name, TT.read(path))
    lua.execute(
        f"""
        local db = {TT.profile(TM.settings_of(pick, toggles))}
        local files = {{ {{ "Theme.lua", src_theme }}, {{ "Layout.lua", src_layout }}, {{ "Config.lua", src_config }},
            {{ "ThemeChromeData.lua", src_chrome }}, {{ "ThemeTokens.lua", src_tokens }}, {{ "ThemeMaterials.lua", src_materials }},
            {{ "ADDON_LOADED" }} }}
        FS = __boot(files, db)
        Theme, Tokens, Config, Mats = FS.Theme, FS.ThemeTokens, FS.Config, FS.ThemeMaterials
        """
    )
    lua.execute(CHAT_WORLD)
    # the chat files load after the pick is applied (as a module built at ADDON_LOADED sees it)
    lua.execute(
        """
        for _, name in ipairs({ "ChatCore", "ChatTabs", "ChatEditBox", "ChatTermBar", "ChatFrameSkin" }) do
            local chunk, err = loadstring(_G["src_" .. name], name)
            if not chunk then error(err) end
            chunk("forever-stuwave", FS)
        end
        Chat = FS.Chat
        """
    )
    return lua


def build_chat(lua, rect=(100, 120, 510, 310)):
    """Seats ChatFrame1 at `rect` (left, top, width, height in UIParent units) and skins it, as Apply() does."""
    l, t, w, h = rect
    lua.execute(
        f"""
        local cf1, cf2 = ChatFrame1, ChatFrame2
        cf1.rect = {{ l = {l}, t = {t}, w = {w}, h = {h} }}
        cf2.rect = {{ l = {l}, t = {t + 24}, w = {w}, h = {h - 24} }}
        cf1.fontInfo = {{ "Fonts\\\\x.ttf", 14, "" }}
        Chat.SkinChatFrame(cf1, 1)
        Chat.SkinChatFrame(cf2, 2)
        Chat.ApplyDockState()
        """
    )
    return lua


# ---- compositing -------------------------------------------------------------------------------------------------------------

def dump(lua, root: str) -> list:
    out = []
    for e in TM.py(lua.eval(f"__dump2({root})")):
        for key, default in (("file", None), ("vc", None), ("color", None), ("tc", None), ("clip", None), ("htile", False), ("vtile", False),
                             ("slice", None), ("filter", None), ("groups", []), ("sub", 0), ("order", 0), ("text", None),
                             ("tcolor", None), ("size", 12)):
            e.setdefault(key, default)
        out.append(e)
    return out


def _num(v):
    if isinstance(v, float):
        return f"{v:.4f}"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(_num(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ",".join(f"{k}:{_num(v[k])}" for k in sorted(v)) + "}"
    return str(v)


SCENE_KEYS = ("kind", "file", "color", "vc", "alpha", "blend", "htile", "vtile", "tc", "l", "t", "w", "h", "layer", "sub", "slice",
              "depth", "text", "tcolor", "size", "clip", "groups")
LAYER_ORDER = {"BACKGROUND": 0, "BORDER": 1, "ARTWORK": 2, "OVERLAY": 3, "HIGHLIGHT": 4}


def scene_text(entries: list) -> str:
    """Every region the client would draw, in draw order, one line each (hidden ones left out): the text a Synthwave (or any
    non iron) chat is pinned by, so a change to what it draws moves the hash."""
    shown = [e for e in entries if e["shown"]]
    shown.sort(key=lambda e: (e["depth"], LAYER_ORDER.get(e["layer"], 2), e["sub"], e["order"]))
    return "\n".join("|".join(_num(e.get(key)) for key in SCENE_KEYS) for e in shown)


def scene_sha(entries: list) -> str:
    import hashlib
    return hashlib.sha256(scene_text(entries).encode("utf-8")).hexdigest()


def terrain(size: tuple, seed: int = 7):
    """A brown mottled ground (the capture's backdrop), so a pixel outside a plate reads against it."""
    from PIL import Image
    import random
    rng = random.Random(seed)
    w, h = size
    base = Image.new("RGBA", (w, h), (126, 82, 48, 255))
    px = base.load()
    cell = 6
    shades = {}
    for y in range(h):
        for x in range(w):
            key = (x // cell, y // cell)
            if key not in shades:
                shades[key] = rng.randint(-26, 26)
            d = shades[key]
            px[x, y] = (126 + d, 82 + d * 2 // 3, 48 + d // 2, 255)
    return base


def draw_text(canvas, entries, ox, oy, scale):
    from PIL import ImageDraw, ImageFont
    d = ImageDraw.Draw(canvas)
    for e in entries:
        if e.get("kind") != "FontString" or not e["shown"] or not e["text"]:
            continue
        c = e["tcolor"] or [1, 1, 1, 1]
        font = ImageFont.load_default(max(6, round((e["size"] or 12) * scale * 0.8)))
        d.text((ox + e["l"] * scale, oy + e["t"] * scale), e["text"], font=font,
               fill=(round(c[0] * 255), round(c[1] * 255), round(c[2] * 255), round(c[3] * 255)))


def render_region(entries: list, region: tuple, scale: int):
    """The recorded layout over `region` = (left, top, width, height) in UIParent units, at an integer `scale` (one unit is
    `scale` pixels, nearest neighbour: the pixels the renderer would put down at a unit per pixel, made big enough to read)."""
    l, t, w, h = region
    canvas = terrain((w * scale, h * scale))
    ox, oy = -l * scale, -t * scale
    TM.draw_entries(canvas, entries, ox, oy, scale)
    draw_text(canvas, entries, ox, oy, scale)
    return canvas


def corner_regions(rect: tuple, span: int = 44) -> dict:
    """Square crops at the four corners of a plate rect (left, top, width, height)."""
    l, t, w, h = rect
    return {
        "tl": (l - 4, t - 4, span, span), "tr": (l + w - span + 4, t - 4, span, span),
        "bl": (l - 4, t + h - span + 4, span, span), "br": (l + w - span + 4, t + h - span + 4, span, span),
    }


def sheet(images: list, columns: int, pad: int = 8):
    from PIL import Image
    cw = max(i.size[0] for i in images)
    ch = max(i.size[1] for i in images)
    rows = (len(images) + columns - 1) // columns
    out = Image.new("RGBA", (columns * (cw + pad) + pad, rows * (ch + pad) + pad), (16, 12, 24, 255))
    for n, im in enumerate(images):
        out.paste(im, (pad + (n % columns) * (cw + pad), pad + (n // columns) * (ch + pad)))
    return out


CHAT_RECT = (100, 120, 510, 310)
CHAT_PLATE = (90, 66, 530, 392)   # what AnchorBackdrop gives CHAT_RECT: PAD_X 10 each side, PAD_TOP 54, PAD_BOTTOM 28


def render_chat(pick: str, path: Path, toggles: dict | None = None):
    """Builds the chat under `pick` and saves one sheet: the whole window at 2x, the title row and tab strip at 4x, and the
    four corners at 8x."""
    from PIL import Image
    lua = chat_world(pick, toggles)
    build_chat(lua, CHAT_RECT)
    entries = dump(lua, "FS.chatTerminal")
    l, t, w, h = CHAT_PLATE
    whole = render_region(entries, (l - 8, t - 8, w + 16, h + 16), 2)
    crops = [render_region(entries, r, 8).convert("RGBA") for r in corner_regions(CHAT_PLATE).values()]
    strip = render_region(entries, (l - 4, t - 4, 190, 66), 4)
    top = sheet(crops, 4)
    width = max(whole.size[0], top.size[0], strip.size[0])
    out = Image.new("RGBA", (width, whole.size[1] + top.size[1] + strip.size[1] + 24), (16, 12, 24, 255))
    out.paste(whole, (0, 0))
    out.paste(strip, (0, whole.size[1] + 8))
    out.paste(top, (0, whole.size[1] + strip.size[1] + 16))
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)
    return entries


# ---- a nameplate's corner chrome -----------------------------------------------------------------------------------------

# Status bars for the recording client: a bar owns one fill texture (what StatusBar:GetStatusBarTexture answers) that spans
# the bar at the top of its range and is a sliver of it at the floor, which is all the corner pieces need of one.
STATUSBAR = r"""
local probe = __newFrame(1, 1)
local Frame = getmetatable(probe)
local function fillOf(self)
    if not self.fillTex then
        local fill = self:CreateTexture(nil, "ARTWORK")
        fill.points = { { "TOPLEFT", self, "TOPLEFT", 0, 0 }, { "BOTTOMRIGHT", self, "BOTTOMRIGHT", 0, 0 } }
        self.fillTex = fill
    end
    return self.fillTex
end
function Frame:SetStatusBarTexture(path)
    local fill = fillOf(self)
    if type(path) == "string" then fill:SetTexture(path) end
end
function Frame:GetStatusBarTexture() return fillOf(self) end
function Frame:SetMinMaxValues(lo, hi) self.lo, self.hi = lo, hi end
function Frame:SetValue(v)
    local fill = fillOf(self)
    local lo, hi = self.lo or 0, self.hi or 1
    local frac = (v - lo) / (hi - lo)
    if frac >= 1 then
        fill.points = { { "TOPLEFT", self, "TOPLEFT", 0, 0 }, { "BOTTOMRIGHT", self, "BOTTOMRIGHT", 0, 0 } }
        fill.w = nil
    else
        fill.points = { { "TOPLEFT", self, "TOPLEFT", 0, 0 }, { "BOTTOMLEFT", self, "BOTTOMLEFT", 0, 0 } }
        fill.w = math.max(frac, 0) * __rectOf(self).w
    end
end
"""

# What Modules/Nameplates/Nameplates.lua puts on a plate's corners, call for call: ApplyBackdrop (Theme.AddPanelChrome), the
# health bar and power strip inset by Theme.BAR_FILL_INSET, AddRoundedFillMask for each (the root sized erase, the gated
# mid-plate wedge on the health bar) and RaisePlateStroke. The Theme calls are the real ones; only the file's own locals
# are written out here, and the harness pins that the file still makes these calls (see the source check).
PLATE_WORLD = r"""
function __plate(grown, opts)
    opts = opts or {}
    local theme = FS.Theme
    local inset = theme.BAR_FILL_INSET
    local pad, hpH, mpH, gap, w = 2, 14, 5, 1, 130
    local root = CreateFrame("Frame", nil, UIParent)
    local height = hpH + 2 * pad + (grown and (mpH + gap) or 0)
    root:SetSize(w + 2 * pad, height)
    root:SetPoint("TOPLEFT", UIParent, "TOPLEFT", opts.x or 20, -(opts.y or 20))
    local materials = FS.ThemeMaterials
    local chamfer = materials and materials.PlateChamfer and materials.PlateChamfer() or nil
    local _, glow, border = theme.AddPanelChrome(root, {
        accent = opts.accent or theme.COLOR_BORDER, glowAlpha = 0.30, kind = "plate", bg = "plates", chamfer = chamfer })
    root.fsGlow, root.fsBorder = glow, border
    local units = theme.SLICE_GLOW_PAD or 0
    glow:ClearAllPoints()
    glow:SetPoint("TOPLEFT", root, "TOPLEFT", -units, units)
    glow:SetPoint("BOTTOMRIGHT", root, "BOTTOMRIGHT", units, -units)

    local function mask(bar, bottomOnly)
        if chamfer then return nil end
        local cut = theme.CHROME_CORNERS == "cut"
        local radius = theme.SnapCut(theme.SLICE_MARGIN)
        local host = CreateFrame("Frame", nil, bar)
        host:SetAllPoints(bar)
        host:SetFrameLevel(bar:GetFrameLevel() + theme.BAR_CORNER_MASK_LEVEL)
        host:SetClipsChildren(true)
        if cut and theme.AddCutFillErase and theme.AddGatedCutCorner then
            local erase = theme.AddCutFillErase(host, root, theme.COLOR_BAR_TRACK)
            if erase then
                local mid
                if not bottomOnly then
                    local ok, gate = pcall(theme.AddGatedCutCorner, host, bar, theme.COLOR_BAR_TRACK, radius)
                    if ok then mid = gate or nil end
                end
                if bottomOnly or mid then
                    root.fsMidWedge = mid or root.fsMidWedge
                    return host
                end
                erase.texture:Hide()
                erase.frame:Hide()
            end
        end
        theme.AddFillCorners(host, bar, theme.COLOR_BAR_TRACK, radius)
        if not cut then theme.AddLeadingEdgeCorners(host, bar, theme.COLOR_BAR_TRACK, radius) end
        return host
    end

    local health = CreateFrame("StatusBar", nil, root)
    health:SetSize(w + 2 * (pad - inset), hpH + 2 * (pad - inset))
    health:SetPoint("TOPLEFT", root, "TOPLEFT", inset, -inset)
    health:SetStatusBarTexture("Interface\\TargetingFrame\\UI-StatusBar")
    health:SetMinMaxValues(0, 1)
    health:SetValue(1)
    local fill = health:GetStatusBarTexture()
    fill:SetColorTexture(opts.fill and opts.fill[1] or 0.85, opts.fill and opts.fill[2] or 0.24, opts.fill and opts.fill[3] or 0.22, 1)
    root.healthBar = health
    mask(health, false)

    local power = CreateFrame("StatusBar", nil, root)
    power:SetSize(w + 2 * (pad - inset), mpH)
    power:SetPoint("TOPLEFT", health, "BOTTOMLEFT", 0, -gap)
    power:SetStatusBarTexture("Interface\\TargetingFrame\\UI-StatusBar")
    power:SetMinMaxValues(0, 1)
    power:SetValue(1)
    power:GetStatusBarTexture():SetColorTexture(0.44, 0.62, 0.75, 1)
    power:SetShown(grown and true or false)
    root.powerBar = power
    mask(power, true)

    -- the plate's stroke sits above both masks
    if theme.CHROME_CORNERS == "cut" and root.fsBorder then
        local strokeHost = CreateFrame("Frame", nil, root)
        strokeHost:SetAllPoints(root)
        strokeHost:SetFrameLevel(math.max(health:GetFrameLevel(), power:GetFrameLevel()) + theme.BAR_CORNER_MASK_LEVEL + 1)
        root.fsBorder:SetParent(strokeHost)
    end
    -- the mid-plate wedge is open exactly while the strip grows the plate
    if root.fsMidWedge then root.fsMidWedge:SetValue(grown and 1 or 0) end
    __plateRoot = root
    return root
end
"""


def plate_world(pick: str, grown: bool = True, toggles: dict | None = None, opts: str = "nil"):
    """The real theme files under `pick`, then one plate's chrome as Nameplates.lua builds it (see PLATE_WORLD). Returns the
    runtime; the plate is `__plateRoot`."""
    lua = TT.new_lua()
    lua.execute(TM.RECORDER)
    lua.execute(EXT)
    lua.execute(DUMP)
    lua.execute(STATUSBAR)
    lua.execute("UIParent = __newFrame(2560, 1440) UIParent.name = 'UIParent'")
    sources = {
        "src_theme": TT.THEME, "src_layout": TT.LAYOUT, "src_config": TT.CONFIG, "src_tokens": TT.TOKENS, "src_chrome": TT.CHROME,
        "src_materials": TM.MATERIALS,
    }
    for key, path in sources.items():
        setattr(lua.globals(), key, TT.read(path))
    lua.execute(
        f"""
        local db = {TT.profile(TM.settings_of(pick, toggles))}
        local files = {{ {{ "Theme.lua", src_theme }}, {{ "Layout.lua", src_layout }}, {{ "Config.lua", src_config }},
            {{ "ThemeChromeData.lua", src_chrome }}, {{ "ThemeTokens.lua", src_tokens }}, {{ "ThemeMaterials.lua", src_materials }},
            {{ "ADDON_LOADED" }} }}
        FS = __boot(files, db)
        Theme, Tokens, Config, Mats = FS.Theme, FS.ThemeTokens, FS.Config, FS.ThemeMaterials
        """
    )
    lua.execute(PLATE_WORLD)
    lua.execute(f"__plate({'true' if grown else 'false'}, {opts})")
    return lua


def render_plate(pick: str, path: Path, toggles: dict | None = None):
    """One sheet: the plate with its power strip and without, at 6x, and the four corners of the grown one at 16x."""
    from PIL import Image
    tiles = []
    for grown in (True, False):
        lua = plate_world(pick, grown, toggles)
        entries = dump(lua, "__plateRoot")
        root = TM.py(lua.eval("__rectOf(__plateRoot)"))
        l, t, w, h = root["l"], root["t"], root["w"], root["h"]
        tiles.append(render_region(entries, (int(l) - 8, int(t) - 8, int(w) + 16, int(h) + 16), 6))
        if grown:
            for corner in ("tl", "tr", "bl", "br"):
                span = 20
                x0 = l - 4 if corner[1] == "l" else l + w - span + 4
                y0 = t - 4 if corner[0] == "t" else t + h - span + 4
                tiles.append(render_region(entries, (int(x0), int(y0), span, span), 16))
    width = max(i.size[0] for i in tiles)
    top = [tiles[0], tiles[5]]
    corners = sheet(tiles[1:5], 4)
    out = Image.new("RGBA", (max(width, corners.size[0]), sum(i.size[1] for i in top) + corners.size[1] + 24), (16, 12, 24, 255))
    y = 0
    for img in top:
        out.paste(img, (0, y))
        y += img.size[1] + 8
    out.paste(corners, (0, y))
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)
    return entries


# ---- the unit frames and party rows: the real files, built through their own preview entry points ---------------------------

FRAME_FILES = ("Core/FrameHelpers", "Modules/UnitFrames/FrameStyle", "Modules/UnitFrames/FrameExtras",
               "Modules/UnitFrames/FrameStyles", "Modules/UnitFrames/FrameOptions", "Modules/UnitFrames/FrameAuras",
               "Modules/UnitFrames/RaidCells", "Modules/UnitFrames/RaidLayouts", "Modules/UnitFrames/PartyStyles",
               "Modules/UnitFrames/FrameLink", "Modules/UnitFrames/FrameParts", "Modules/UnitFrames/UnitFrames",
               "Modules/UnitFrames/FrameCast", "Modules/UnitFrames/FrameAurasEngine", "Modules/UnitFrames/PartyFrames",
               "Modules/UnitFrames/RaidFrames")

FRAME_STUBS = r"""
FS.LogDegradeOnce = function() end
SlashCmdList = {}
-- a client API the frame files only call from an update (never while building): any Unit..., Get..., Is... answers nothing
setmetatable(_G, { __index = function(_, k)
    if type(k) == "string" and (k:find("^Unit%u") or k:find("^Get%u") or k:find("^Is%u") or k == "InCombatLockdown"
        or k:find("^RegisterUnitWatch")) then return function() end end
end })
-- a texture region has no CreateTexture (a file asks before it picks the owner of a glow)
do
    local Tex = getmetatable(UIParent:CreateTexture())
    local old = getmetatable(Tex).__index
    getmetatable(Tex).__index = function(t, k)
        if type(k) == "string" and k:find("^Create") then return nil end
        return old(t, k)
    end
    local Frame = getmetatable(UIParent)
    function Frame:SetStatusBarColor(r, g, b, a) self:GetStatusBarTexture():SetVertexColor(r, g, b, a or 1) end
end
"""


def frames_world(pick: str, toggles: dict | None = None):
    """The real theme files under `pick` and the real unit frame and party files on the recording client (the files' own
    errors after their definitions are the update paths a layout record has no client for, and are left)."""
    lua = chat_world(pick, toggles)
    lua.execute(STATUSBAR)
    lua.execute("FS.FrameHelpers = nil")
    lua.execute(FRAME_STUBS)
    errors = []
    for name in FRAME_FILES:
        lua.globals().src_tmp = TT.read(ADDON / (name + ".lua"))
        try:
            lua.execute(f'local c, e = loadstring(src_tmp, "{name}") if not c then error(e) end c("forever-stuwave", FS)')
        except LuaError as err:
            errors.append((name, str(err).split("\n")[0]))
    return lua, errors


def frames_scene(pick: str, toggles: dict | None = None, ppu: float | None = None):
    """The player frame (the Style tab preview, 260 x 73, 76 on an iron plate) and one party row built under `pick`: returns (lua, unit entries, party
    entries, unit rect, party rect). `ppu` sets the pixels a unit is worth the way chat_world's callers do."""
    lua, errors = frames_world(pick, toggles)
    if ppu is not None:
        lua.execute("FS.FrameHelpers.PixelsPerUnit = function() return %r end" % ppu)
    # the iron plates' 8 unit bottom pad makes the frame 76 tall, not 73 (FrameStyle.lua PadBottom, 2026-12-02)
    lua.execute('UNIT = FS.UnitFrames.NewPreview(UIParent, "player")')
    uh = float(lua.eval("UNIT.h or 73"))
    lua.execute("UNIT.rect = { l = 40, t = 40, w = 260, h = %r }" % uh)
    lua.execute("PARTYP = FS.PartyFrames.NewStylePreview(UIParent, 1) PARTY = PARTYP.frame")
    lua.execute("if PARTY.boxRed then PARTY.boxRed:Hide() end")   # shown by alpha in the client (the low health edge), alpha 0 here too
    pw, ph = float(lua.eval("PARTY.w or 162")), float(lua.eval("PARTY.h or 52.4"))
    lua.execute("PARTY.rect = { l = 340, t = 40, w = %r, h = %r }" % (pw, ph))
    return lua, dump(lua, "UNIT.visual"), dump(lua, "PARTY"), (40, 40, 260, round(uh)), (340, 40, pw, ph)


def render_frames(pick: str, path: Path, toggles: dict | None = None):
    """One sheet: the player frame and a party row at 4x, and the four corners of each at 12x."""
    from PIL import Image
    lua, unit, party, ur, pr = frames_scene(pick, toggles)
    tiles = [render_region(unit, (ur[0] - 6, ur[1] - 6, ur[2] + 12, ur[3] + 12), 4),
             render_region(party, (int(pr[0]) - 6, int(pr[1]) - 6, int(pr[2]) + 12, int(pr[3]) + 12), 4)]
    corners = []
    for entries, rect in ((unit, ur), (party, pr)):
        for r in corner_regions(rect, 26).values():
            corners.append(render_region(entries, tuple(int(v) for v in r), 12).convert("RGBA"))
    top = sheet(tiles, 2)
    bottom = sheet(corners, 4)
    out = Image.new("RGBA", (max(top.size[0], bottom.size[0]), top.size[1] + bottom.size[1] + 8), (16, 12, 24, 255))
    out.paste(top, (0, 0))
    out.paste(bottom, (0, top.size[1] + 8))
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)
    return unit, party


def panel_scene(pick: str, toggles: dict | None = None, ppu: float | None = None):
    """A skinned panel (Theme.SkinPanel with the title band and the scanline, as the config window and the bags call it) and a
    bare Theme.AddPanelChrome plate, each 300 x 150 on its own: returns the two recorded scenes."""
    lua = chat_world(pick, toggles)
    if ppu is not None:
        lua.execute("FS.FrameHelpers = { PixelsPerUnit = function() return %r end }" % ppu)
    lua.execute(
        """
        PANEL = CreateFrame("Frame", nil, UIParent) PANEL.rect = { l = 40, t = 40, w = 300, h = 150 }
        Theme.SkinPanel(PANEL, { strip = false, title = "bags" })
        PLAIN = CreateFrame("Frame", nil, UIParent) PLAIN.rect = { l = 400, t = 40, w = 300, h = 150 }
        Theme.AddPanelChrome(PLAIN, { accent = Theme.COLOR_POWER, glowAlpha = 0.35 })
        """
    )
    return lua, dump(lua, "PANEL"), dump(lua, "PLAIN")


def console_scene(pick: str, toggles: dict | None = None, band: int | None = None):
    """The Console's materials seated over a recording art frame for the real geometry (themematerials harness), as entries."""
    if band is None:
        band = 8 if pick in ("viking", "runestone") else 0
    lua = TM.mat_world(pick, toggles)
    lay = TM.console_layout(band)
    return lua, TM.seat_console(lua, lay)


def console_sha(entries: list) -> str:
    import hashlib
    keys = ("kind", "file", "color", "alpha", "blend", "htile", "vtile", "tc", "l", "t", "w", "h", "layer", "sub", "slice", "depth")
    shown = [e for e in entries if e["shown"]]
    shown.sort(key=lambda e: (e["depth"], LAYER_ORDER.get(e["layer"], 2), e["sub"], e["order"]))
    text = "\n".join("|".join(_num(e.get(k)) for k in keys) for e in shown)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def render_panels(pick: str, path: Path, toggles: dict | None = None):
    """One sheet: a skinned panel (title band, scanline) and a bare plate at 3x, and the four corners of the panel at 12x."""
    from PIL import Image
    _, panel, plain = panel_scene(pick, toggles)
    tiles = [render_region(panel, (34, 34, 312, 162), 3), render_region(plain, (394, 34, 312, 162), 3)]
    corners = [render_region(panel, tuple(int(v) for v in r), 12).convert("RGBA") for r in corner_regions((40, 40, 300, 150), 26).values()]
    top = sheet(tiles, 2)
    bottom = sheet(corners, 4)
    out = Image.new("RGBA", (max(top.size[0], bottom.size[0]), top.size[1] + bottom.size[1] + 8), (16, 12, 24, 255))
    out.paste(top, (0, 0))
    out.paste(bottom, (0, top.size[1] + 8))
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)


def render_console(pick: str, path: Path, toggles: dict | None = None):
    """The themematerials preview's Console (the chassis outline and the keys drawn under the materials, at 1x, and the tab at 3x)
    with the four corners and the tab's top right cut out and enlarged 6x underneath."""
    from PIL import Image
    built = TM.render_preview(pick)
    if built is None:
        return
    im = Image.open(built).convert("RGBA")
    top = im.crop((0, 0, im.size[0], 712))
    spans = [(30, 76, 100, 126), (30, 196, 100, 246), (990, 196, 1068, 246), (990, 36, 1068, 100)]
    crops = [im.crop(r).resize(((r[2] - r[0]) * 6, (r[3] - r[1]) * 6), Image.NEAREST) for r in spans]
    bottom = sheet(crops, 4)
    out = Image.new("RGBA", (max(top.size[0], bottom.size[0]), top.size[1] + bottom.size[1] + 8), (16, 12, 24, 255))
    out.paste(top, (0, 0))
    out.paste(bottom, (0, top.size[1] + 8))
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)


# ---- the raid cells, the party pet slot, the character well ---------------------------------------------------------------------

RAID_ORIGIN = (40, 40)


def raid_scene(pick: str, toggles: dict | None = None, ppu: float | None = None, extras: bool = True):
    """The raid style preview (two groups of cells, one of them down) built under `pick`. With `extras` the second cell wears a
    Wash and an aggro ring, the way a dispel or a mob on a member draws them. Returns (lua, entries, rect)."""
    lua, errors = frames_world(pick, toggles)
    if ppu is not None:
        lua.execute("FS.FrameHelpers.PixelsPerUnit = function() return %r end" % ppu)
    lua.execute("__hideZeroAlpha = true __parentLevels = true")
    lua.execute("RP = FS.RaidFrames.NewStylePreview(UIParent) RP.frame.rect = { l = %d, t = %d, w = 300, h = 100 } RP.Restyle()" % RAID_ORIGIN)
    if extras:
        lua.execute(
            """
            FS.FrameStyle.Set("raid", "dispelLook", "wash")
            local cells = RP.frame.children[1].children
            local seen = 0
            for _, c in ipairs(cells) do
                if c.parts and c.parts.aggro then
                    seen = seen + 1
                    if seen == 2 then
                        FS.GroupCells.Wash(c.parts, "raid", { 0.2, 0.6, 1, 1 }, c.parts.frame, c.parts.frame:GetFrameLevel(), 4, true)
                        c.parts.wash:Show()
                        FS.FrameExtras.PreviewGroupAggro(c.parts.aggro, "raid", "pink", "80%")
                    end
                end
            end
            """
        )
    return lua, dump(lua, "RP.frame"), (RAID_ORIGIN[0], RAID_ORIGIN[1], 300, 100)


def pet_scene(pick: str, toggles: dict | None = None, ppu: float | None = None):
    """The party pet slot with a pet (the slot itself) and without (its dashed placeholder), side by side."""
    lua, errors = frames_world(pick, toggles)
    if ppu is not None:
        lua.execute("FS.FrameHelpers.PixelsPerUnit = function() return %r end" % ppu)
    lua.execute("__hideZeroAlpha = true __parentLevels = true")
    lua.execute(
        """
        PETHOLD = CreateFrame("Frame", nil, UIParent) PETHOLD.rect = { l = 40, t = 40, w = 120, h = 80 }
        PET = FS.PartyFrames.BuildPetSlot("partypet1", nil, PETHOLD, PETHOLD)
        PET.rect = { l = 40, t = 40, w = 24, h = 52 }
        PET.placeholder:Hide()
        PET2 = FS.PartyFrames.BuildPetSlot("partypet2", nil, PETHOLD, PETHOLD)
        PET2.rect = { l = 100, t = 40, w = 24, h = 52 }
        PET2:Hide()
        """
    )
    return lua, dump(lua, "PETHOLD")


def well_scene(pick: str, toggles: dict | None = None, ppu: float | None = None):
    """The character window's model well (ThemeMaterials.IronWell where iron; the kit's cut plate stands for it elsewhere, as nothing
    is drawn) with a stand in for its scene texture seated at the iron inset, and four gear slots (the iron small step plate and
    ring, or the Synthwave slot). Returns (lua, entries, well rect)."""
    lua = chat_world(pick, toggles)
    if ppu is not None:
        lua.execute("FS.FrameHelpers = { PixelsPerUnit = function() return %r end }" % ppu)
    lua.execute(
        """
        HOLD = CreateFrame("Frame", nil, UIParent) HOLD.rect = { l = 30, t = 30, w = 330, h = 230 }
        WELL = CreateFrame("Frame", nil, HOLD) WELL.rect = { l = 80, t = 40, w = 230, h = 210 }
        local M = FS.ThemeMaterials
        WELLPLATE = M.IronWell and M.IronWell(WELL, { 0.04, 0.03, 0.08 }, 0.9)
        if not WELLPLATE then
            -- the kit's cut plate (Kit.Plate): the cut fill and the outline ring in the violet edge
            Theme.AddCutSliceFill(WELL, { 0.04, 0.03, 0.08, 0.9 }, 8)
            local ring = Theme.AddSliceTexture(WELL, (Theme.Cut2ButtonSet(8)), { 0.66, 0.33, 0.97, 1 }, "BORDER", 1)
            Theme.ApplyNineSlice(ring, 8)
        end
        local inset = WELLPLATE and M.IRON_WELL_INSET_PX or 5
        SCENE = WELL:CreateTexture(nil, "BORDER", nil, -1)
        SCENE:SetColorTexture(0.35, 0.25, 0.15, 1)
        SCENE:SetPoint("TOPLEFT", WELL, "TOPLEFT", inset, -inset)
        SCENE:SetPoint("BOTTOMRIGHT", WELL, "BOTTOMRIGHT", -inset, inset)
        SLOTS = {}
        for i = 1, 4 do
            local b = CreateFrame("Button", nil, HOLD)
            b.rect = { l = 36, t = 44 + (i - 1) * 50, w = 37, h = 37 }
            local step = FS.ThemeMaterials.IronSlot and FS.ThemeMaterials.IronSlot(b)
            if not step then Theme.AddCut2Texture(b, Theme.SLICE_CUT2_BUTTON_TEXTURE, { 1, 1, 1, 1 }, "BACKGROUND", -8) end
            Theme.SkinCutButton(b, { chamfer = step })
            local q = Theme.AddSliceTexture(b, (Theme.Cut2ButtonSet(step or 6)), { 0.2 + 0.2 * i, 0.9 - 0.1 * i, 0.3, 1 }, "OVERLAY", 2)
            Theme.ApplyNineSlice(q, step or 6)
            SLOTS[i] = b
        end
        """
    )
    return lua, dump(lua, "HOLD"), (80, 40, 230, 210)


def render_extras(pick: str, path: Path, toggles: dict | None = None):
    """One sheet: the raid cells (4x), the party pet slot with and without a pet (8x), the character well with its gear slots (3x)."""
    from PIL import Image
    _, raid, rr = raid_scene(pick, toggles)
    _, pet = pet_scene(pick, toggles)
    _, well, wr = well_scene(pick, toggles)
    tiles = [render_region(raid, (30, 30, 330, 120), 4), render_region(pet, (30, 30, 110, 70), 8),
             render_region(well, (24, 24, 342, 242), 3)]
    out = sheet(tiles, 2)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)
    return raid, pet, well


# ---- the micro menu key art and the map face mask ----------------------------------------------------------------------------


def read_tga_rgba(path):
    """A baked 32 bit TGA (top to bottom or bottom to top) as a PIL RGBA image."""
    from PIL import Image
    data = Path(path).read_bytes()
    import struct
    w, h = struct.unpack_from("<HH", data, 12)
    flags = data[17]
    img = Image.frombuffer("RGBA", (w, h), data[18:18 + w * h * 4], "raw", "BGRA", 0, 1)
    return img if flags & 0x20 else img.transpose(Image.FLIP_TOP_BOTTOM)


def art_path(pick: str, name: str) -> Path:
    """The theme's own baked file when it has one, else the Synthwave file of the same name (what Theme.Tex answers)."""
    own = ADDON / "Media/Textures/themes" / pick / name
    return own if own.is_file() else ADDON / "Media/Textures" / name


def render_art(pick: str, path: Path, themed: bool = True):
    """One sheet: the micro menu keys (the plate and its ring, a row of three nested at the key's 34 x 26 and its 0.34 lean) at 8x, a
    pressed and a rest edge colour, and the map face at 1x in a 150 px square with its mask applied (the body's stroke drawn over it
    as the iron stair). `themed` False draws the Synthwave files, what an iron theme drew before the art was baked."""
    from PIL import Image
    import numpy as np
    iron_line = (141, 145, 153) if pick == "runestone" else (176, 142, 71)

    def file(name):
        return (art_path(pick, name) if themed else ADDON / "Media/Textures" / name)

    plate = read_tga_rgba(file("cell_slant.tga")).resize((34, 26), Image.NEAREST if themed else Image.BILINEAR)
    ring = read_tga_rgba(file("deck_key_slant_outline.tga")).resize((34, 26), Image.NEAREST if themed else Image.BILINEAR)
    key = Image.new("RGBA", (34 * 3 - 22, 26), (0, 0, 0, 0))
    for i in range(3):
        for tex, col in ((plate, (28, 30, 36, 255)), (ring, iron_line + (255,))):
            layer = Image.new("RGBA", tex.size, col)
            layer.putalpha(tex.getchannel("A"))
            cell = Image.new("RGBA", key.size, (0, 0, 0, 0))
            cell.paste(layer, (i * 23, 0))
            key = Image.alpha_composite(key, cell)
    bg = Image.new("RGBA", key.size, (110, 70, 35, 255))
    bg.alpha_composite(key)
    keys = bg.resize((bg.size[0] * 8, bg.size[1] * 8), Image.NEAREST)

    mask = read_tga_rgba(file("mask_minimap_tl.tga")).resize((150, 150), Image.NEAREST)
    face = Image.new("RGBA", (150, 150), (60, 120, 70, 255))
    world = Image.new("RGBA", (150, 150), (110, 70, 35, 255))
    world.paste(face, (0, 0), mask.getchannel("A"))
    mapimg = world.resize((600, 600), Image.NEAREST)
    out = Image.new("RGBA", (max(keys.size[0], mapimg.size[0]), keys.size[1] + mapimg.size[1] + 8), (16, 12, 24, 255))
    out.paste(keys, (0, 0))
    out.paste(mapimg, (0, keys.size[1] + 8))
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)
