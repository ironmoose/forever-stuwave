#!/usr/bin/env python3
"""Support for tools/ironhud-harness.py: the iron themes' (Viking, Runestone) HUD and skin surfaces (the game menu, the console
keys, the tracker, the cast bars, the popups, the loot windows, the alerts, the banner, the tooltip).

The real theme files (themeiron_support.chat_world: Theme, Layout, Config, tokens, chrome manifest, materials) and the real core
helpers (FrameHelpers, HeldArt, ControlKit, PanelSkins) are booted headless against the RECORDING stub of the client
(tools/themeiron_support.py; NOT the client: every texture keeps its file, anchors, size, tint and slice margins, and the pixels
are the real baked TGAs). A scene fakes the Blizzard frame tree a module restyles, then loads the REAL module file so its own
build runs against it, and reads the recorded regions back. Nothing here draws a piece the module does not.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


S = sys.modules.get("themeiron_support") or _load("themeiron_support", "themeiron_support.py")
TT, TM = S.TT, S.TM
ADDON = S.ADDON
ROOT = S.ROOT
LuaError = S.LuaError

CORE = ("Core/FrameHelpers", "Core/HeldArt", "Core/ButtonSkins", "Core/ControlKit", "Core/PanelSkins")

# Client names the skins call while they build or paint. A name the files only call from an update is left to the permissive
# fallback; a name a file reads at load (a global string, a table) is set here.
CLIENT = r"""
SlashCmdList = {}
Enum = Enum or { UITextureSliceMode = { Stretched = 0 } }
C_Timer = { After = function() end, NewTicker = function() return { Cancel = function() end } end }
C_Spell, C_SpellBook, C_UnitAuras, C_Item, C_Container, C_QuestLog, C_Map, C_ChatInfo = {}, {}, {}, {}, {}, {}, {}, {}
IsPlayerSpell = function() return true end
GetTime = function() return 100 end
InCombatLockdown = function() return false end
LOG_OUT, EXIT_GAME, RETURN_TO_GAME = "Log Out", "Exit Game", "Return to Game"
function hooksecurefunc(a, b, c)
    local tbl, name, fn = a, b, c
    if type(a) == "string" then tbl, name, fn = _G, a, b end
    local orig = tbl[name]
    if type(orig) ~= "function" then error("hooksecurefunc: no function " .. tostring(name)) end
    tbl[name] = function(...)
        local r = { orig(...) }
        fn(...)
        return unpack(r)
    end
end
-- an animation the effects build (scale, translation, path) keeps what the recorder knows and answers every other setter with nothing
do
    local Group = getmetatable(UIParent:CreateAnimationGroup())
    local create = Group.CreateAnimation
    local quiet = { __index = function(_, k) if type(k) == "string" and k:find("^[SGI][es][ts]%u") then return function() end end end }
    function Group:CreateAnimation(kind) return setmetatable(create(self, kind), quiet) end
    function Group:IsPlaying() return self.playing end
    function Group:SetScript() end
    function Group:Pause() end
end
-- a client call the skins make while they build or paint, answered with nothing
setmetatable(_G, { __index = function(_, k)
    if type(k) == "string" and (k:find("^Unit%u") or k:find("^Get%u") or k:find("^Is%u") or k:find("^C_%u")) then
        return function() end
    end
end })
"""

# A Blizzard frame the module restyles, faked: a recorder frame with a rect (so it has a size and a place), its global, its
# parent, and the fields the real template gives it. `__fake(kind, name, parent, l, t, w, h)`; y is DOWN.
FAKE = r"""
function __fake(kind, name, parent, l, t, w, h, fields)
    local f = CreateFrame(kind, name, parent or UIParent)
    f.rect = { l = l, t = t, w = w, h = h }
    f.kind = kind
    for k, v in pairs(fields or {}) do f[k] = v end
    function f:GetObjectType() return self.kind end
    function f:GetText() return self.text or "" end
    function f:SetText(t) self.text = t end
    function f:IsEnabled() return self.enabled ~= false end
    function f:IsMouseOver() return false end
    function f:IsVisible() return self.shown end
    -- the hooks a skin puts on a script: kept per script, run by `__run(frame, "OnEnter")` (a pointer entering, a press)
    f.hooks = {}
    function f:HookScript(script, fn) self.hooks[script] = self.hooks[script] or {} table.insert(self.hooks[script], fn) end
    return f
end
function __run(frame, script, ...)
    for _, fn in ipairs(frame.hooks and frame.hooks[script] or {}) do fn(frame, ...) end
end
-- a stock Blizzard texture on a frame: a region the skin holds at alpha 0
function __stock(frame, key, w, h)
    local t = frame:CreateTexture(nil, "BACKGROUND")
    t:SetTexture("Interface\\Stock\\" .. key)
    t.w, t.h = w, h
    t.kind = "Texture"
    function t:GetObjectType() return "Texture" end
    frame[key] = t
    return t
end
"""


class World:
    """The client as it loads the addon: the theme files and the core helpers load FIRST, then the module files (so a colour a module
    Binds is rewritten by the swap, as in the client), the Blizzard frames the module restyles are faked, and only then does
    ADDON_LOADED fire (the picked theme is swapped in and the module switch lets every queued build run).

        w = World("viking")
        w.load(["Modules/Skins/Popups"])
        w.lua.execute(FAKE_FRAMES)
        w.swap()
    """

    def __init__(self, pick: str, toggles: dict | None = None, core: tuple = CORE, ppu: float | None = None):
        self.pick, self.toggles = pick, toggles
        self.errors: list = []
        lua = TT.new_lua()
        self.lua = lua
        lua.execute(TM.RECORDER)
        lua.execute(S.EXT)
        lua.execute(S.DUMP)
        lua.execute("UIParent = __newFrame(2560, 1440) UIParent.name = 'UIParent'")
        sources = {
            "src_theme": TT.THEME, "src_layout": TT.LAYOUT, "src_config": TT.CONFIG, "src_tokens": TT.TOKENS, "src_chrome": TT.CHROME,
            "src_materials": TM.MATERIALS, "src_switch": ADDON / "Core/ModuleSwitch.lua",
        }
        for key, path in sources.items():
            setattr(lua.globals(), key, TT.read(path))
        lua.execute(
            """
            local files = { { "Theme.lua", src_theme }, { "Layout.lua", src_layout }, { "Config.lua", src_config },
                { "ThemeChromeData.lua", src_chrome }, { "ThemeTokens.lua", src_tokens }, { "ThemeMaterials.lua", src_materials },
                { "ModuleSwitch.lua", src_switch } }
            FS = __boot(files, nil)
            Theme, Tokens, Config, Mats = FS.Theme, FS.ThemeTokens, FS.Config, FS.ThemeMaterials
            """
        )
        lua.execute(S.STATUSBAR)
        lua.execute("FS.LogDegradeOnce = function(key, msg) __degrades = __degrades or {} __degrades[#__degrades + 1] = key .. ': ' .. tostring(msg) end")
        lua.execute(CLIENT)
        lua.execute(FAKE)
        self.load(core)
        if ppu is not None:
            lua.execute("FS.FrameHelpers.PixelsPerUnit = function() return %r end" % ppu)

    def load(self, names) -> list:
        errors = load_files(self.lua, names)
        self.errors += errors
        return errors

    def swap(self):
        """ADDON_LOADED: the pick is applied and every queued build runs."""
        db = TT.profile(TM.settings_of(self.pick, self.toggles))
        self.lua.execute("ForeverSTUwaveDB = %s __fire('ADDON_LOADED', 'forever-stuwave')" % db)


def hud_world(pick: str, toggles: dict | None = None, core: tuple = CORE):
    """(legacy shape) a world with the core helpers, swapped at once: for a scene whose module needs no pre swap load."""
    w = World(pick, toggles, core)
    w.swap()
    return w.lua, w.errors


def load_files(lua, names) -> list:
    """Runs each file the way the client does (the addon name and the shared table); a file's own error is returned, not raised."""
    errors = []
    for name in names:
        lua.globals().src_tmp = TT.read(ADDON / (name + ".lua"))
        try:
            lua.execute(f'local c, e = loadstring(src_tmp, "{name}") if not c then error(e) end c("forever-stuwave", FS)')
        except LuaError as err:
            errors.append((name, str(err).split("\n")[0]))
    return errors


def dump(lua, root: str) -> list:
    return S.dump(lua, root)


def sha(entries: list) -> str:
    return S.scene_sha(entries)


def render(entries: list, region: tuple, scale: int):
    return S.render_region(entries, region, scale)


# ---- scene: the game menu (Popups.lua) ---------------------------------------------------------------------------------------

MENU_LABELS = ["Support", "Store", "Options", "Keybindings", "Macros", "AddOns", "Edit Mode", "Log Out", "Exit Game", "Return to Game"]
MENU_RECT = (100, 100, 230, 48 + 36 * 10 + 4 * 9 + 24)


def menu_scene(pick: str, toggles: dict | None = None, ppu: float | None = None, state: str | None = None):
    """The Esc menu as the stock client lays it out (a 230 wide frame, 48 units of header padding, ten 200 x 36 buttons 4 apart), the
    real Popups.lua loaded over it. `state` ("hover", "pressed") draws the Options button (the third) in that state. Returns
    (lua, entries)."""
    w = World(pick, toggles, ppu=ppu)
    w.load(["Modules/Skins/Popups"])
    l, t, wd, h = MENU_RECT
    w.lua.execute(
        """
        GameMenuFrame = __fake("Frame", "GameMenuFrame", UIParent, %d, %d, %d, %d)
        GameMenuFrame.Border = __fake("Frame", nil, GameMenuFrame, %d, %d, %d, %d)
        GameMenuFrame.Header = __fake("Frame", nil, GameMenuFrame, %d, %d, %d, 30)
        local labels = {%s}
        local pool = {}
        for i, label in ipairs(labels) do
            local b = __fake("Button", "GameMenuButton" .. i, GameMenuFrame, %d + 15, %d + 48 + (i - 1) * 40, 200, 36)
            b.text = label
            b.label = b:CreateFontString(nil, "ARTWORK")
            b.label:SetText(label)
            b.label:SetPoint("CENTER", b, "CENTER", 0, 0)
            function b:GetFontString() return self.label end
            pool[#pool + 1] = b
        end
        GameMenuFrame.buttonPool = { EnumerateActive = function() local i = 0 return function() i = i + 1 return pool[i] end end }
        """ % (l, t, wd, h, l, t, wd, h, l, t, wd, ", ".join('"%s"' % s for s in MENU_LABELS), l, t)
    )
    w.swap()
    assert not w.errors, w.errors
    if state:
        w.lua.execute('local b = _G.GameMenuButton3 __run(b, "OnEnter") if "%s" == "pressed" then __run(b, "OnMouseDown") end' % state)
    return w.lua, dump(w.lua, "GameMenuFrame")


# ---- scene: the console keys (ConsoleKeys.lua) -------------------------------------------------------------------------------

KEYS_STUBS = r"""
-- The Console's tab and geometry as ConsoleKeys reads them (Console.lua: KEY, KeyRect, SetKeyCount), the Gunsight's and the party
-- frames' switches: stand ins with those modules' contracts (consolekeys-harness.py pins the real ones).
local tab = __fake("Frame", "FSConsoleTab", UIParent, 100, 100, 10 * 38 + 24, 38)
local K = { W = 34, H = 26, C = 6, GAP = 4, PAD = 16, SH = 18, COUNT = 10 }
FS.Console = { tab = tab, KEY = K, SetKeyCount = function() end,
    KeyRect = function(i, s) return { x = (8 + i * (K.W + K.GAP)) * s, y = 6 * s, w = K.W * s, h = K.H * s } end }
FS.ActionBars = { OnGeometry = function(fn) __geometry = fn end }
local on = { you = true, next = true, shard = false, buff = true, tgt = true, dot = false, prc = true }
FS.Gunsight = { OnReady = function(fn) __ready = fn end, OnPieceChanged = function() end, OnActiveChanged = function() end,
    IsPieceOn = function(piece) return on[piece] end, SetPiece = function() end, IsEnabled = function() return true end }
FS.PartyFrames = { IsShown = function() return true end, SetShown = function() end, OnShownChanged = function() end }
FS.Hud = { GetProfile = function() return { rotation = { 1 }, selfBuffs = { 1 }, resource = { shards = true }, procs = { a = { side = "l" } } } end }
"""


def keys_scene(pick: str, toggles: dict | None = None, ppu: float | None = None, hover: str | None = None):
    """The ten console keys on the Console's tab, built by the real ConsoleKeys.lua against stand ins for the Console, the Gunsight
    and the party frames, the Gunsight ready and the geometry noticed, so the keys are seated and shown. `hover` names the key
    (its piece) drawn with the pointer over it. Returns (lua, entries, rect)."""
    w = World(pick, toggles, ppu=ppu)
    w.lua.execute(KEYS_STUBS)
    w.load(["Core/ChevronCastBar", "Modules/ActionBars/ConsoleKeys"])
    w.swap()
    assert not w.errors, w.errors
    w.lua.execute("__ready() __geometry()")
    if hover:
        w.lua.execute('local k = FS.ConsoleKeys.keys[1] for _, key in ipairs(FS.ConsoleKeys.keys) do if key.key == "%s" then k = key end end '
                      'k.btn._scripts.OnEnter(k.btn)' % hover)
    return w.lua, dump(w.lua, "FSConsoleTab"), (96, 96, 10 * 38 + 32, 46)


# ---- scene: the system popups, the tutorial tip, the toast and the world refresh notice (Popups.lua) --------------------------

POPUPS_FRAMES = r"""
-- StaticPopup1: a 320 x 160 dialog with its text and two of its four buttons
StaticPopup1 = __fake("Frame", "StaticPopup1", UIParent, 40, 40, 320, 160)
StaticPopup1.text = StaticPopup1:CreateFontString(nil, "ARTWORK") StaticPopup1.text:SetText("Are you sure you want to go?")
StaticPopup1.text:SetPoint("TOP", StaticPopup1, "TOP", 0, -24)
for i, label in ipairs({ "Accept", "Cancel" }) do
    local b = __fake("Button", "StaticPopup1Button" .. i, StaticPopup1, 60 + (i - 1) * 110, 140, 100, 26)
    b.text = label
end
StaticPopup1Button3 = __fake("Button", "StaticPopup1Button3", StaticPopup1, 0, 0, 100, 26) StaticPopup1Button3:Hide()
StaticPopup1Button4 = __fake("Button", "StaticPopup1Button4", StaticPopup1, 0, 0, 100, 26) StaticPopup1Button4:Hide()

-- a tutorial tip: its yellow box art, an arrow, a close key and an Okay key
local tip = __fake("Frame", nil, UIParent, 400, 40, 240, 110)
for _, key in ipairs({ "BG", "GlowTop", "ShadowTop" }) do __stock(tip, key, 240, 110) end
tip.Text = tip:CreateFontString(nil, "ARTWORK") tip.Text:SetText("Visit the toy box to view your toy collection.")
tip.Arrow = __fake("Frame", nil, tip, 500, 150, 40, 24)
tip.Arrow.Arrow = __stock(tip.Arrow, "Arrow", 40, 24)
tip.Arrow.Glow = __stock(tip.Arrow, "Glow", 40, 24)
tip.CloseButton = __fake("Button", nil, tip, 612, 44, 24, 24)
tip.CloseButton.Texture = __stock(tip.CloseButton, "Texture", 24, 24)
tip.OkayButton = __fake("Button", nil, tip, 470, 114, 100, 26) tip.OkayButton.text = "Got it"
HelpTip = { Show = function() end, framePool = { EnumerateActive = function() local done = false return function() if done then return nil end done = true return tip end end } }

-- the Battle.net toast
BNToastFrame = __fake("Frame", "BNToastFrame", UIParent, 40, 240, 250, 60)
BNToastFrame.glow = __stock(BNToastFrame, "glow", 250, 60)
BNToastFrame.CloseButton = __fake("Button", nil, BNToastFrame, 266, 244, 20, 20)

-- the world refresh notice
ShardTransferImminentFrame = __fake("Button", "ShardTransferImminentFrame", UIParent, 340, 250, 210, 40)
ShardTransferImminentFrameGlowFrame = __stock(ShardTransferImminentFrame, "Glow", 210, 40)
ShardTransferImminentFrameText = ShardTransferImminentFrame:CreateFontString(nil, "ARTWORK") ShardTransferImminentFrameText:SetText("World refresh in 5 minutes")
ShardTransferImminentMinimizeButton = __fake("Button", nil, UIParent, 556, 256, 24, 24)
"""

POPUPS_HOLD = r"""
UIPARENTHOLD = UIPARENTHOLD or __fake("Frame", nil, nil, 0, 0, 800, 400)
"""


def popups_scene(pick: str, toggles: dict | None = None, ppu: float | None = None):
    """A system dialog, a tutorial tip with its arrow, the Battle.net toast and the world refresh notice, built by the real Popups.lua
    over faked stock frames. Returns (lua, entries, rect)."""
    w = World(pick, toggles, ppu=ppu)
    w.load(["Modules/Skins/Popups"])
    w.lua.execute(POPUPS_FRAMES)
    w.swap()
    assert not w.errors, w.errors
    lua = w.lua
    lua.execute("POPUPS_ROOT = __fake('Frame', nil, nil, 0, 0, 800, 330) "
                "for _, f in ipairs({ StaticPopup1, BNToastFrame, ShardTransferImminentFrame, ShardTransferImminentMinimizeButton }) do "
                "POPUPS_ROOT.children[#POPUPS_ROOT.children + 1] = f end "
                "POPUPS_ROOT.children[#POPUPS_ROOT.children + 1] = HelpTip.framePool.EnumerateActive()()")
    return lua, dump(lua, "POPUPS_ROOT"), (30, 30, 640, 280)


# ---- scene: the Thunder Clap tab (ThunderClapTab.lua) ---------------------------------------------------------------------------

TAB_STUBS = r"""
-- ClassShoulder's seat as the tab files ask for it: a 100 x 49 block with its keys on a 6 / 5 padding and a 38 edge
UnitClass = function() return "Warrior", "WARRIOR" end
FS.ClassShoulder = {
    C = { BTN = 38, GAP = 4.8, PAD = 6, PT = 6, PB = 5 },
    Refresh = function() end,
    HostPoint = function() return "TOPLEFT", UIParent, "TOPLEFT", 40, -80 end,
    SlotPoint = function(host) return "BOTTOMLEFT", host, "BOTTOMLEFT", 6, 5 end,
    BlockSize = function() return 100, 49, 38 end,
    IsShown = function() return true end,
}
"""


def clap_scene(pick: str, state: str = "ready", toggles: dict | None = None, ppu: float | None = None):
    """The Thunder Clap tab (its key, ring, underline and word band) in `state` (ready, cool, rage, stance), built by the real
    ThunderClapTab.lua against a stand in for the class shoulder seat. Returns (lua, entries)."""
    w = World(pick, toggles, ppu=ppu)
    w.lua.execute(TAB_STUBS)
    w.load(["Modules/ActionBars/ThunderClapTab"])
    w.swap()
    w.lua.execute("__fire('PLAYER_LOGIN')")
    assert not w.errors, w.errors
    w.lua.execute('local Tab = FS.ThunderClapTab Tab.ReadState = function() return "%s" end Tab.Sync() Tab.Paint()' % state)
    return w.lua, dump(w.lua, "FSThunderClapTab")


# ---- scene: a detached class tab's frame (ClassTabs.lua) -----------------------------------------------------------------------


def classtab_scene(pick: str, look: str = "framed", toggles: dict | None = None, ppu: float | None = None, key: str = "shaman"):
    """One loose class tab (the Totems tab, 100 x 49 design px) standing in its own frame in `look` (framed, buttons, mini), built by
    the real ClassTabs.lua. Returns (lua, entries)."""
    w = World(pick, toggles, ppu=ppu)
    w.load(["Modules/ActionBars/ClassTabs"])
    w.swap()
    assert not w.errors, w.errors
    w.lua.execute('FS.Config.Set("tabs.look.%s", "%s") FS.ClassTabs.Stand("%s", 100, 49) '
                  'local f = FS.ClassTabs.Loose("%s").frame f:ClearAllPoints() f:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 40, 40)' % (key, look, key, key))
    return w.lua, dump(w.lua, 'FS.ClassTabs.Loose("%s").frame' % key)


# ---- scenes for the module files, one generic builder -----------------------------------------------------------------------


def module_scene(pick: str, toggles: dict | None, files, pre: str, post: str, root: str, rect: tuple, after: str = "", ppu: float | None = None):
    """A module file (or several) built over faked client frames: `pre` runs before the files load (the stand ins a file reads at
    load), `post` after them (the Blizzard frames it restyles), then ADDON_LOADED swaps the pick in and the queued builds run;
    `after` drives it (an event, a state). Returns (lua, entries of `root`, rect)."""
    w = World(pick, toggles, ppu=ppu)
    if pre:
        w.lua.execute(pre)
    w.load(files)
    if post:
        w.lua.execute(post)
    w.swap()
    assert not w.errors, w.errors
    if after:
        w.lua.execute(after)
    return w.lua, dump(w.lua, root), rect


# ---- scene: the loss of control alert (LossOfControl.lua) -------------------------------------------------------------------

LOC_FRAME = r"""
LossOfControlFrame = __fake("Frame", "LossOfControlFrame", UIParent, 1000, 500, 256, 58)
LossOfControlFrame.Icon = LossOfControlFrame:CreateTexture(nil, "ARTWORK")
function LossOfControlFrame.Icon:GetObjectType() return "Texture" end
LossOfControlFrame.AbilityName = LossOfControlFrame:CreateFontString(nil, "ARTWORK") LossOfControlFrame.AbilityName:SetText("Stunned")
LossOfControlFrame.TimeLeft = __fake("Frame", nil, LossOfControlFrame, 1000, 540, 100, 20)
LossOfControlFrame.TimeLeft.NumberText = LossOfControlFrame.TimeLeft:CreateFontString(nil, "ARTWORK") LossOfControlFrame.TimeLeft.NumberText:SetText("2.0")
LossOfControlFrame.TimeLeft.SecondsText = LossOfControlFrame.TimeLeft:CreateFontString(nil, "ARTWORK")
for _, key in ipairs({ "blackBg", "RedLineTop", "RedLineBottom" }) do __stock(LossOfControlFrame, key, 256, 20) end
"""


def loc_scene(pick: str, kind: str = "STUN", toggles: dict | None = None, ppu: float | None = None):
    """The jam: brackets, octagon well, tick ring and the word plate, for effect `kind` (STUN, FEAR, SILENCE, ROOT), 2 of 4 seconds left."""
    pre = 'C_LossOfControl = { GetActiveLossOfControlData = function() return { locType = "%s", startTime = 98, duration = 4 } end }' % kind
    return module_scene(pick, toggles, ["Modules/Skins/LossOfControl"], pre, LOC_FRAME, "LossOfControlFrame", (1028, 419, 200, 230), ppu=ppu)


# ---- scene: the buff tab (BuffTab.lua) and the mana regen tab (FiveSecondTab.lua) ---------------------------------------------------

SHAMAN = (TAB_STUBS.replace('return "Warrior", "WARRIOR"', 'return "Shaman", "SHAMAN"')
          + 'FS.ClassShoulder.SlotPoint = function(host, row, col) return "BOTTOMLEFT", host, "BOTTOMLEFT", 6 + ((col or 1) - 1) * 42.8, 5 end\n')


def buff_scene(pick: str, imbue: str = "warn", toggles: dict | None = None, ppu: float | None = None):
    """The two shaman buff tiles (weapon imbue in `imbue` mode, Lightning Shield up), built by the real BuffTab.lua against stand ins for
    the class shoulder seat and the buff reads. Returns (lua, entries, rect)."""
    pre = SHAMAN + r"""
    local view = { imbue = { mode = "%s", code = "RT", text = "IMBUE" }, shield = { mode = "on", code = "LS", text = "8m" } }
    FS.ShamanBuffs = { Start = function() end, OnChange = function() end, Update = function() return view end, View = function() return view end }
    """ % imbue
    return module_scene(pick, toggles, ["Modules/ActionBars/BuffTab"], pre, "", "FSBuffTab", (30, 70, 130, 70), "__fire('PLAYER_LOGIN')", ppu=ppu)


def five_scene(pick: str, state: str = "idle", toggles: dict | None = None, ppu: float | None = None):
    """The mana regen tab in `state` (idle, suspended: a mana cast a moment ago), built by the real FiveSecondTab.lua. Returns (lua, entries, rect)."""
    pre = SHAMAN + 'C_Spell.GetSpellPowerCost = function() return { { type = 0, cost = 50 } } end'
    after = "__fire('PLAYER_LOGIN')"
    if state == "suspended":
        after += " FS.FiveSecondTab.OnCast(1, 100) FS.FiveSecondTab.Update(101) FS.FiveSecondTab.Paint()"
    return module_scene(pick, toggles, ["Modules/ActionBars/FiveSecondTab"], pre, "", "FSFiveSecondTab", (30, 70, 130, 70), after, ppu=ppu)


# ---- scene: loot rows and roll keys (Loot.lua, LootRolls.lua) ------------------------------------------------------------------

LOOT_FILES = ["Modules/Skins/Character", "Modules/Skins/GroupKit", "Modules/Skins/Loot", "Modules/Skins/LootRolls"]


def loot_scene(pick: str, toggles: dict | None = None, ppu: float | None = None):
    """A loot row card (the cut plate with its ring, at rest and under the pointer) and a roll key, built by the real Loot.lua and
    LootRolls.lua helpers on plain frames. Returns (lua, entries, rect)."""
    after = r"""
    LOOT_ROOT = __fake("Frame", nil, nil, 0, 0, 340, 120)
    local row = __fake("Frame", nil, LOOT_ROOT, 10, 10, 300, 40)
    local card = FS.LootSkin.Card(row, 4)
    local C = FS.LootSkin.C
    Kit = FS.ControlKit
    Kit.PaintPlate(card, C.ink, 1, C.line, 1, 1)
    local row2 = __fake("Frame", nil, LOOT_ROOT, 10, 60, 300, 40)
    local card2 = FS.LootSkin.Card(row2, 4)
    Kit.PaintPlate(card2, C.ink, 1, C.cyan, 1, 1)
    LOOT_ROOT.children[#LOOT_ROOT.children + 1] = row
    LOOT_ROOT.children[#LOOT_ROOT.children + 1] = row2
    local die = FS.LootSkin.Glyph(row2, "die", 240, 10, C.amber, "OVERLAY", 4)
    """
    return module_scene(pick, toggles, LOOT_FILES, "", "", "LOOT_ROOT", (0, 0, 340, 120), after, ppu=ppu)


# ---- scene: the HUD alerts (HudAlerts.lua) --------------------------------------------------------------------------------------

HUD_FRAMES = r"""
function AlertFrame_ShowNewAlert(f) end
function AlertFrame_PlayOutAnimation(f, delay) end
function AlertFrame_PauseOutAnimation(f) end
HUD_ROOT = __fake("Frame", nil, nil, 0, 0, 640, 150)
-- an item toast of the money kind: Amount, Label, Icon and its border
TOAST = __fake("Frame", "HudToast", UIParent, 10, 10, 250, 60)
TOAST.Amount = TOAST:CreateFontString(nil, "ARTWORK") TOAST.Amount:SetText("12g 40s")
TOAST.Label = TOAST:CreateFontString(nil, "ARTWORK") TOAST.Label:SetText("Money")
TOAST.Icon = TOAST:CreateTexture(nil, "ARTWORK") TOAST.IconBorder = TOAST:CreateTexture(nil, "OVERLAY")
function TOAST.Icon:GetObjectType() return "Texture" end
function TOAST.IconBorder:GetObjectType() return "Texture" end
-- a mirror timer
TIMER = __fake("Frame", "HudTimer", UIParent, 280, 10, 206, 30)
TIMER.timer = "BREATH"
TIMER.StatusBar = __fake("StatusBar", nil, TIMER, 280, 10, 206, 30)
function TIMER.StatusBar:GetValue() return 20 end
function TIMER.StatusBar:GetMinMaxValues() return 0, 40 end
TIMER.Text = TIMER:CreateFontString(nil, "ARTWORK") TIMER.Text:SetText("Breath")
function TIMER.Setup() end
MirrorTimerContainer = { mirrorTimers = { TIMER } }
-- the vehicle exit key
VEHICLE = __fake("Button", "MainMenuBarVehicleLeaveButton", UIParent, 520, 10, 38, 38)
"""


def hud_scene(pick: str, toggles: dict | None = None, ppu: float | None = None):
    """A money toast, a breath timer (half full) and the vehicle exit key, skinned by the real HudAlerts.lua. Returns (lua, entries, rect)."""
    after = ("for _, f in ipairs({ TOAST, TIMER, VEHICLE }) do HUD_ROOT.children[#HUD_ROOT.children + 1] = f end "
             "AlertFrame_ShowNewAlert(TOAST) FS.HudAlerts.state.mirror[TIMER] = FS.HudAlerts.state.mirror[TIMER]")
    return module_scene(pick, toggles, ["Modules/Skins/HudAlerts"], "", HUD_FRAMES, "HUD_ROOT", (0, 0, 640, 80), after, ppu=ppu)


# ---- scene: the instance banner (InstanceBanner.lua) -----------------------------------------------------------------------------


def banner_scene(pick: str, toggles: dict | None = None, ppu: float | None = None):
    """The difficulty banner of the minimap cluster (heroic), built by the real InstanceBanner.lua. Returns (lua, entries, rect)."""
    post = r"""
    BANNER_ROOT = __fake("Frame", nil, nil, 0, 0, 120, 70)
    local root = __fake("Frame", "InstanceDifficulty", UIParent, 20, 10, 42, 44)
    root.Default = __fake("Frame", nil, root, 20, 10, 42, 44)
    root.Default.Background = root.Default:CreateTexture(nil, "BACKGROUND")
    root.Default.Border = root.Default:CreateTexture(nil, "BORDER")
    root.Default.HeroicTexture = root.Default:CreateTexture(nil, "ARTWORK")
    root.Default.Text = root.Default:CreateFontString(nil, "ARTWORK") root.Default.Text:SetText("5")
    function root.Default.HeroicTexture:IsShown() return true end
    function root.Default.HeroicTexture:GetObjectType() return "Texture" end
    function root:Update() end
    function root:SetFlipped() end
    MinimapCluster = { InstanceDifficulty = root }
    BANNER_ROOT.children[#BANNER_ROOT.children + 1] = root.Default
    """
    return module_scene(pick, toggles, ["Modules/Minimap/InstanceBanner"], "", post, "BANNER_ROOT", (0, 0, 120, 70), "FS.InstanceBanner.Build()", ppu=ppu)


# ---- scene: the player and target cast bars (CastBars.lua over the chevron engine) -------------------------------------------------

CAST_PRE = r"""
PlayerCastingBarFrame = __fake("Frame", "PlayerCastingBarFrame", UIParent, 0, 0, 200, 20)
TargetFrameSpellBar = __fake("Frame", "TargetFrameSpellBar", UIParent, 0, 0, 200, 20)
"""


def cast_scene(pick: str, toggles: dict | None = None, ppu: float | None = None):
    """The player cast bar at rest (the idle row of unlit chevrons with its tab), built by the real CastBars.lua over the real chevron
    engine. Returns (lua, entries, rect)."""
    after = "FS.CastBars.SetIdleHint('player', 'Cast') FS.CastBars.SetIdleHint('target', 'Target') FS.CastBars.SetIdleVisible(true)"
    return module_scene(pick, toggles, ["Core/ChevronCastBar", "Modules/CastBars/CastBars"], CAST_PRE, "", "FS.playerCastBar.frame",
                        (1140, 1038, 280, 52), after, ppu=ppu)


def petcast_scene(pick: str, toggles: dict | None = None, ppu: float | None = None):
    """The pet cast bar at rest (its idle row in the top slot of the pet panel), built by the real PetCastBar.lua over the real chevron
    engine. Returns (lua, entries, rect)."""
    pre = 'PET_SLOT = __fake("Frame", nil, UIParent, 400, 300, 200, 26) FS.PetFrame = { castSlot = PET_SLOT }'
    return module_scene(pick, toggles, ["Core/ChevronCastBar", "Modules/Pet/PetCastBar"], pre, "", "PET_SLOT", (390, 290, 220, 46),
                        "__fire('PLAYER_LOGIN')", ppu=ppu)


# ---- the picked theme's own colours --------------------------------------------------------------------------------------------


def theme_colours(pick: str, toggles: dict | None = None) -> list:
    """Every colour token the picked theme sets (Theme.COLOR_*, a table of numbers), as (r, g, b) tuples."""
    w = World(pick, toggles)
    w.swap()
    out = []
    for name in TT_TOKEN_NAMES(w):
        c = [float(w.lua.eval(f"Theme.{name}[{i}]")) for i in (1, 2, 3)]
        out.append(tuple(c))
    return out


def TT_TOKEN_NAMES(w) -> list:
    return [str(n) for n in w.lua.eval(
        "(function() local t = {} for k, v in pairs(Theme) do if type(k) == 'string' and k:find('^COLOR_') and type(v) == 'table' "
        "and type(v[1]) == 'number' and type(v[2]) == 'number' and type(v[3]) == 'number' then t[#t + 1] = k end end "
        "table.sort(t) return table.concat(t, ',') end)()").split(",") if n]
