"""Scenes for tools/ironbars-harness.py: the action keys, the stance and class keys, the stance rail, the Console corners and
the class shoulder, built by the real files on the recording client of tools/themeiron_support.py.

Unlike the unit frame scenes there, the bar files here are loaded the way the client loads them: every Core file, then the bar
files, THEN ADDON_LOADED (which applies the picked theme and rewrites every Theme.Bind table). A scene built in the other order
keeps Synthwave's literals in a picked theme, which is not what a player sees. `frames_scene` here does the same for the unit
frame and party files (S.frames_world loads them after the theme is applied, so Theme.RebindColors runs once more).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name: str, file: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


S = _load("themeiron_support", "themeiron_support.py")
TM = S.TM
TT = S.TT
LuaError = S.LuaError

PICKS = ("synth", "viking", "runestone", "classic", "keep", "tome", "shades", "ice", "fire", "mini")
IRON = ("viking", "runestone", "classic", "keep", "tome")
OTHERS = ("shades", "ice", "fire", "mini")

CORE = [("Theme.lua", TT.THEME), ("Layout.lua", TT.LAYOUT), ("Config.lua", TT.CONFIG), ("ThemeChromeData.lua", TT.CHROME),
        ("ThemeTokens.lua", TT.TOKENS), ("ThemeMaterials.lua", TM.MATERIALS)]

# what a bar file keeps in a local that a scene has to reach (appended to the file's own source before it loads)
EXPORT = {
    "Modules/ActionBars/ActionBars": "FS.__x.AB_StyleButton = StyleButton",
    "Modules/ActionBars/StanceBar": ("FS.__x.SB_StyleButton = StyleButton FS.__x.SB_UpdateRail = UpdateRail "
                                     "FS.__x.SB_SetContainer = function(c) container = c end FS.__x.SB_Buttons = allButtons "
                                     "FS.__x.SB_Rail = function() return rail end"),
    "Modules/ActionBars/SealBar": "FS.__x.SL_StyleButton = StyleButton",
    "Modules/ActionBars/TotemBar": "FS.__x.TB_StyleButton = StyleButton",
}


def world(pick: str, modules: list, toggles: dict | None = None, pre: str = ""):
    """The Core files, `modules` in order, then ADDON_LOADED under `pick`: (lua, load errors)."""
    lua = TT.new_lua()
    lua.execute(TM.RECORDER)
    lua.execute(S.EXT)
    lua.execute(S.DUMP)
    lua.execute("UIParent = __newFrame(2560, 1440) UIParent.name = 'UIParent'")
    lua.execute(S.STATUSBAR)
    # the recorder's animation group has no IsPlaying (the stance key's chevrons ask)
    lua.execute("""
        local idx = getmetatable(UIParent:CreateTexture():CreateAnimationGroup()).__index
        if type(idx) == "table" and not idx.IsPlaying then idx.IsPlaying = function(self) return self.playing and true or false end end
    """)
    for i, (_, path) in enumerate(CORE):
        setattr(lua.globals(), f"core_{i}", TT.read(path))
    lua.execute("""
        __frames = {}
        __FS = {}
        __FS.IsSecret = function() return false end
        ForeverSTUwaveDB = nil
        __FS.__x = {}
    """)
    for i, (name, _) in enumerate(CORE):
        lua.execute(f'__load("{name}", core_{i})')
    lua.execute("FS = __FS")
    lua.execute(S.FRAME_STUBS)
    if pre:
        lua.execute(pre)
    errors = []
    for name in modules:
        src = TT.read(S.ADDON / (name + ".lua"))
        if name in EXPORT:
            src += "\n" + EXPORT[name] + "\n"
        lua.globals().src_tmp = src
        try:
            lua.execute(f'__load("{name}", src_tmp)')
        except LuaError as err:
            errors.append((name, str(err).split("\n")[0]))
    lua.execute(f"""
        ForeverSTUwaveDB = {TT.profile(TM.settings_of(pick, toggles))}
        __fire("ADDON_LOADED", "forever-stuwave")
        FS = __FS
        Theme, Tokens, Config, Mats = FS.Theme, FS.ThemeTokens, FS.Config, FS.ThemeMaterials
    """)
    return lua, errors


KEY_MODULES = ["Core/FrameHelpers", "Modules/ActionBars/ActionBars"]

_KEY = """
local function key(owner, name, x, y)
    local b = CreateFrame("CheckButton", nil, owner)
    b.icon = b:CreateTexture(nil, "ARTWORK")
    b.icon:SetTexture("Interface\\\\Icons\\\\x")
    b.HotKey = b:CreateFontString(nil, "OVERLAY")
    b.Count = b:CreateFontString(nil, "OVERLAY")
    b.rect = { l = x, t = y, w = 36, h = 36 }
    -- the client's hover and pressed textures: the recorder's button keeps neither, so the styled washes are held here and
    -- hidden after (they show on a mouse over or a click, not at rest)
    b.GetPushedTexture = function(self) return self.fsPushedTex end
    b.SetPushedTexture = function(self, t) self.fsPushedTex = t end
    b.GetHighlightTexture = function(self) return self.fsHighlightTex end
    b.SetHighlightTexture = function(self, t) if type(t) ~= "string" then self.fsHighlightTex = t end end
    b.fsHighlightTex = b:CreateTexture(nil, "HIGHLIGHT")
    FS.__x.%(style)s(b, 36)
    if b.fsPushedTex then b.fsPushedTex:Hide() end
    b.fsHighlightTex:Hide()
    _G[name] = b
    return b
end
"""


def keys_scene(pick: str, hot: bool = False):
    """Two action keys side by side (the state washes a harness cannot drive are hidden): (lua, entries). `hot` shows the hover
    and queued glows and the queued wash, the look a key wears under the cursor with a spell queued."""
    lua, errors = world(pick, KEY_MODULES)
    assert not errors, errors
    lua.execute(_KEY % {"style": "AB_StyleButton"} + """
    ROOT = CreateFrame("Frame", nil, UIParent)
    ROOT.rect = { l = 0, t = 0, w = 120, h = 80 }
    for i, x in ipairs({ 20, 66 }) do
        local b = key(ROOT, "K" .. i, x, 20)
        b.fsRepeatWash:Hide()
        b.fsQueuedWash:Hide()
    end
    """)
    if hot:
        lua.execute("K1.fsHoverGlow:Show() K1.fsQueuedGlow:Show() K1.fsQueuedWash:Show() K1.fsHighlightTex:Show()")
    return lua, S.dump(lua, "ROOT")


STANCE_MODULES = ["Core/FrameHelpers", "Modules/ActionBars/ActionBars", "Modules/ActionBars/StanceBar"]


def stance_scene(pick: str):
    """Three stance keys with the middle one active and the rail seated under them: (lua, entries)."""
    lua, errors = world(pick, STANCE_MODULES)
    assert not errors, errors
    lua.execute(_KEY % {"style": "SB_StyleButton"} + """
    CT = CreateFrame("Frame", nil, UIParent)
    CT.rect = { l = 0, t = 0, w = 160, h = 90 }
    FS.__x.SB_SetContainer(CT)
    for i, x in ipairs({ 10, 56, 102 }) do
        local b = key(CT, "ST" .. i, x, 20)
        b:Show()
        -- where a key sits on the screen (the recorder has no GetCenter; the rail aims its carriage by it)
        b.GetLeft = function(self) return self.rect.l end
        b.GetRight = function(self) return self.rect.l + self.rect.w end
        b.GetCenter = function(self) return self.rect.l + self.rect.w / 2, self.rect.t + self.rect.h / 2 end
        b.fsLastActive = i == 2
        table.insert(FS.__x.SB_Buttons, b)
    end
    FS.__x.SB_UpdateRail()
    """)
    return lua, S.dump(lua, "CT")


CONSOLE_MODULES = ["Modules/ActionBars/Console", "Modules/Pet/PetDock"]

_CONSOLE_PRE = """
FS.ActionBars = { OnGeometry = function(fn) __geomCb = fn end, SetConsoleActive = function() end, IsConsoleActive = function() return true end }
FS.Layout.Scale = FS.Layout.Scale or function() return 1 end
"""

_CONSOLE_GEOM = """
STACK = CreateFrame("Frame", "FSActionBarStack", UIParent)
STACK.rect = { l = 100, t = 100, w = 900, h = 200 }
local g = { console = true, shown = true, stack = STACK, scale = 1, fieldLeft = 40, fieldRight = 860, fieldTop = 40, fieldBottom = 180,
  btnSize = 36, rowPitch = 49.2, btnPitch = 40, halfX = {0, 420}, btnX0 = 40, spineX = 450 }
__geomCb(g)
"""

# the class shoulder, built the way ClassShoulder.Build asks for it (the dock's chassis look, its halo muted when the theme has no
# glow); it hangs off the Console's root, so it is built after the Console is recorded and recorded on its own
_SHOULDER = """
local c = FS.Console
SH = FS.PetDock.NewShoulder(c.root, 130, 60, { chassis = { fill = { c.FILL_TOP[1], c.FILL_TOP[2], c.FILL_TOP[3], c.FILL_TOP[4] },
    strokeAlpha = c.OUTLINE_ALPHA, haloAlpha = FS.Theme.GlowScaled(1), halo = c.GLOW } })
if FS.Theme.MuteGlow then for _, t in ipairs(SH.halo) do FS.Theme.MuteGlow(t) end end
SH.art.rect = { l = 330, t = 65, w = 130, h = 60 }
"""

# the Console's rect on the screen and the corners the iron work seats (host coordinates of the recorded scene)
CONSOLE_TR = (880, 58, 96, 56)
CONSOLE_BL = (112, 262, 60, 40)
SHOULDER_TL = (310, 40, 100, 50)


def console_scene(pick: str):
    """The Console (a tab at the top right, the class shoulder to the left of it) at a 900 x 200 stack: (lua, console entries,
    shoulder entries)."""
    lua, errors = world(pick, CONSOLE_MODULES, pre=_CONSOLE_PRE)
    assert not errors, errors
    lua.execute(_CONSOLE_GEOM)
    console = S.dump(lua, "FSConsole")
    lua.execute(_SHOULDER)
    return lua, console, S.dump(lua, "SH.art")


def frames_scene(pick: str, ppu: float | None = None):
    """S.frames_scene with the bound colour tables rewritten the way the client does it once every file is loaded."""
    lua, _ = S.frames_world(pick)   # the files' own errors after their definitions are update paths a layout record has no client for
    if pick != "synth":
        lua.execute("FS.Theme.RebindColors()")
    if ppu is not None:
        lua.execute("FS.FrameHelpers.PixelsPerUnit = function() return %r end" % ppu)
    lua.execute('UNIT = FS.UnitFrames.NewPreview(UIParent, "player") UNIT.rect = { l = 40, t = 40, w = 260, h = 73 }')
    lua.execute("PARTYP = FS.PartyFrames.NewStylePreview(UIParent, 1) PARTY = PARTYP.frame")
    lua.execute("if PARTY.boxRed then PARTY.boxRed:Hide() end")
    pw, ph = float(lua.eval("PARTY.w or 162")), float(lua.eval("PARTY.h or 52.4"))
    lua.execute("PARTY.rect = { l = 340, t = 40, w = %r, h = %r }" % (pw, ph))
    return lua, S.dump(lua, "UNIT.visual"), S.dump(lua, "PARTY"), (40, 40, 260, 73), (340, 40, pw, ph)


def name_of(entry: dict) -> str:
    f = entry.get("file")
    return Path(f.replace("\\", "/")).name if isinstance(f, str) else ""


def render_sheet(pick: str, path: Path) -> None:
    """One PNG of everything this pass touches under `pick`: the player frame and a party row with their four corners, the action
    keys (at rest, then hovered with a spell queued), the stance keys with the rail, and the Console's top right, bottom left and
    the class shoulder's top left. Texels are drawn nearest, with the real baked TGAs, over a brown ground so a pixel outside a
    plate reads against it."""
    from PIL import Image

    def clip_fix(lua):   # a StatusBar's fill has no width on the recorder: let the fill's own clip draw it
        lua.execute("for _, f in ipairs(__frames) do if f.fillTex then f.clips = true end end")

    def stack(images, gap=8):
        out = Image.new("RGBA", (max(i.size[0] for i in images), sum(i.size[1] for i in images) + gap * (len(images) - 1)), (16, 12, 24, 255))
        y = 0
        for i in images:
            out.paste(i, (0, y))
            y += i.size[1] + gap
        return out

    rows = []
    lua, unit, party, ur, pr = frames_scene(pick)
    clip_fix(lua)
    unit, party = S.dump(lua, "UNIT.visual"), S.dump(lua, "PARTY")
    rows.append(S.sheet([S.render_region(unit, (ur[0] - 6, ur[1] - 6, ur[2] + 12, ur[3] + 12), 4).convert("RGBA"),
                         S.render_region(party, (int(pr[0]) - 6, int(pr[1]) - 6, int(pr[2]) + 12, int(pr[3]) + 12), 4).convert("RGBA")], 2))
    corners = []
    for entries, rect in ((unit, ur), (party, pr)):
        for r in S.corner_regions(rect, 26).values():
            corners.append(S.render_region(entries, tuple(int(v) for v in r), 12).convert("RGBA"))
    rows.append(S.sheet(corners, 4))
    _, keys = keys_scene(pick)
    _, hot = keys_scene(pick, hot=True)
    lua, _ = stance_scene(pick)
    clip_fix(lua)
    stance = S.dump(lua, "CT")
    rows.append(S.sheet([S.render_region(keys, (10, 10, 100, 56), 8).convert("RGBA"), S.render_region(hot, (10, 10, 100, 56), 8).convert("RGBA"),
                         S.render_region(stance, (0, 10, 150, 60), 6).convert("RGBA")], 3))
    _, con, sh = console_scene(pick)
    ents = con + sh
    rows.append(S.sheet([S.render_region(ents, CONSOLE_TR, 8).convert("RGBA"), S.render_region(ents, CONSOLE_BL, 8).convert("RGBA"),
                         S.render_region(ents, SHOULDER_TL, 8).convert("RGBA")], 3))
    path.parent.mkdir(parents=True, exist_ok=True)
    stack(rows).save(path)
