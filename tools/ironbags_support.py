#!/usr/bin/env python3
"""Support for tools/ironbags-harness.py: the real bag window, bag bar and item slot files booted in the RECORDING stub of the
client that tools/themeiron_support.py builds (every texture keeps its file, anchors, size, tint and slice margins; NOT the
client: the layout is the real Lua's, solved here, and the pixels are the real baked TGAs composited by the themematerials
harness' compositor).

The stock bag frames are stand-ins: a combined bag window holding a grid of item buttons (each with the regions and getters
Bags.lua reads), the shared search box, sort button, close button and money frame, the stock bag bar buttons the bag bar's
slots delegate to, and a C_Container that answers what the slots hold. Scenes are read back as lists of regions.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"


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

# The screen the recording client draws on (UIParent units) and where the stock window sits on it.
SCREEN = (2560, 1440)
WINDOW_ORIGIN = (60, 40)
COLUMNS, CELL, PITCH = 6, 37, 42

CORE_FILES = ("Core/HeldArt", "Core/ButtonSkins", "Core/ControlKit", "Core/ItemSlotSkins", "Core/PanelSkins")

# What the stand-in client needs on top of the recorder: client getters for the rect of a frame (y UP from the screen's foot),
# script hooks that can be fired, hooksecurefunc, the item and bag API, and the stock frames the bag files look up by name.
CLIENT = r"""
local SCREEN_H = %(height)d
__hideZeroAlpha = true
do
    local probe = __newFrame(1, 1)
    local Frame = getmetatable(probe)
    local Tex = getmetatable(probe:CreateTexture())
    for _, class in ipairs({ Frame, Tex }) do
        function class:GetRight() local r = __rectOf(self) return r.l + r.w end
        function class:GetBottom() local r = __rectOf(self) return SCREEN_H - (r.t + r.h) end
        function class:GetTop() local r = __rectOf(self) return SCREEN_H - r.t end
        function class:GetLeft() local r = __rectOf(self) return r.l end
        function class:IsProtected() return false end
        function class:HookScript(name, fn)
            self._hooks = self._hooks or {}
            self._hooks[name] = self._hooks[name] or {}
            table.insert(self._hooks[name], fn)
        end
        function class:SetHitRectInsets() end
        function class:GetNormalTexture() return nil end
    end
    -- the client tells a frame its size changed (OnSizeChanged), which is how a skin lays its parts out once the stock code sized it
    for _, name in ipairs({ "SetSize", "SetWidth", "SetHeight" }) do
        local base = Frame[name]
        Frame[name] = function(self, a, b)
            local w, h = self.w, self.h
            base(self, a, b)
            if (self.w ~= w or self.h ~= h) and self.w and self.h and not self.rect then __script(self, "OnSizeChanged", self.w, self.h) end
        end
    end
    -- an icon is a file id in the client: here a number draws as a flat colour (there is no art to load), one of five by id
    local baseSetTexture = Tex.SetTexture
    function Tex:SetTexture(path, ...)
        if type(path) == "string" and path:find("^Interface\\Icons\\") then path = 1000 + #path end
        if type(path) == "number" then
            local k = path %% 5
            self.file, self.color, self.tex = nil, { 0.30 + 0.07 * k, 0.22 + 0.05 * (4 - k), 0.12 + 0.06 * k, 1 }, path
            return
        end
        baseSetTexture(self, path, ...)
        self.tex = path
    end
    function Tex:GetTexture() return self.tex end
    function Tex:GetAtlas() return nil end
    -- a text with colour escapes is as wide as the text it shows
    local function strip(text) return (tostring(text or ""):gsub("|c%%x%%x%%x%%x%%x%%x%%x%%x", ""):gsub("|r", "")) end
    local baseFontString = Frame.CreateFontString
    function Frame:CreateFontString(...)
        local fs = baseFontString(self, ...)
        local function size(self)
            self.w = #strip(self.text or "") * (self.size or 12) * 0.6
            self.h = (self.size or 12) + 2
        end
        function fs:SetText(t) self.text = tostring(t or "") size(self) end
        function fs:SetFont(path, px, flags) self.fontInfo = { path, px, flags } self.size = px size(self) end
        return fs
    end
end

-- fires a script of a recorded frame: its own and every hook
function __script(frame, name, ...)
    local own = frame._scripts and frame._scripts[name]
    if own then own(frame, ...) end
    for _, fn in ipairs(frame._hooks and frame._hooks[name] or {}) do fn(frame, ...) end
end

-- a post-hook: the original runs, then the hook with the same arguments
function hooksecurefunc(a, b, c)
    local target, name, fn = a, b, c
    if type(a) == "string" then target, name, fn = _G, a, b end
    local orig = target[name]
    if type(orig) ~= "function" then error("hooksecurefunc: " .. tostring(name) .. " is not a function") end
    target[name] = function(...)
        local r = orig(...)
        fn(...)
        return r
    end
end

SlashCmdList = {}
InCombatLockdown = function() return __combat == true end
GetMoney = function() return __money or 0 end
C_Timer = { After = function(_, fn) fn() end }
GetTime = function() return 0 end
GameTooltip = nil
Enum = { BagIndex = { Backpack = 0, Bag_1 = 1, Bag_2 = 2, Bag_3 = 3, Bag_4 = 4, ReagentBag = 5, Keyring = -2 } }
ITEM_QUALITY_COLORS = {
    [0] = { r = 0.62, g = 0.62, b = 0.62 }, [1] = { r = 1, g = 1, b = 1 }, [2] = { r = 0.12, g = 1, b = 0 },
    [3] = { r = 0, g = 0.44, b = 0.87 }, [4] = { r = 0.64, g = 0.21, b = 0.93 }, [5] = { r = 1, g = 0.5, b = 0 },
}

-- what each bag slot holds: bag -> slot -> { quality, locked, count, quest }; the bags' own sizes
__items = {}
__bagSizes = {}
C_Container = {
    GetContainerItemInfo = function(bag, slot)
        local held = __items[bag] and __items[bag][slot]
        if not held then return nil end
        return { quality = held.quality, isLocked = held.locked, stackCount = held.count or 1, iconFileID = 1000 + bag * 7 + slot * 3 }
    end,
    GetContainerItemQuestInfo = function(bag, slot)
        local held = __items[bag] and __items[bag][slot]
        return { isQuestItem = held and held.quest == true, questID = held and held.starts and 1 or nil, isActive = false }
    end,
    GetContainerNumSlots = function(bag) return __bagSizes[bag] or 0 end,
    GetBagName = function(bag) return "Quiver" end,
    ContainerIDToInventoryID = function(bag) if bag >= 1 and bag <= 5 then return 19 + bag end end,
    CalculateTotalNumberOfFreeBagSlots = function() return 17 end,
    GetContainerNumFreeSlots = function() return 4, 0 end,
}
C_ActionBar = { ShouldShowKeyring = function() return __keyring == true end }
GetCursorInfo = function() return nil end
-- the bag bar's equipped bags: inventory slot -> quality (nil: nothing in it)
__bagItems = {}
GetInventoryItemTexture = function(unit, inv) return __bagItems[inv] and (1000 + inv) or nil end
GetInventoryItemQuality = function(unit, inv) return __bagItems[inv] end
IsInventoryItemLocked = function(inv) return __lockedInv == inv end
GetBindingKey = function() return nil end
CursorHasItem = function() return false end
IsModifiedClick = function() return false end
GetCVar = function() return "0" end

-- one stock item button: the regions and getters Bags.lua reads (ItemButtonTemplate.lua and ContainerFrame.lua)
function __itemButton(parent, bag, slot, col, row)
    local b = CreateFrame("Button", nil, parent)
    b.rect = { l = __origin[1] + 8 + col * %(pitch)d, t = __origin[2] + 48 + row * %(pitch)d, w = %(cell)d, h = %(cell)d }
    b.shown = true
    function b:GetBagID() return bag end
    function b:GetID() return slot end
    local held = __items[bag] and __items[bag][slot]
    b.Icon = b:CreateTexture(nil, "ARTWORK")
    b.Icon.points = { { "TOPLEFT", b, "TOPLEFT", 0, 0 }, { "BOTTOMRIGHT", b, "BOTTOMRIGHT", 0, 0 } }
    if held then b.Icon:SetTexture(1000 + bag * 7 + slot * 3) end
    b.Count = b:CreateFontString(nil, "OVERLAY")
    b.Count:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", -3, 3)
    if held and (held.count or 1) > 1 then b.Count:SetText(tostring(held.count)) end
    b.NormalTexture = b:CreateTexture(nil, "BACKGROUND")
    b.IconBorder = b:CreateTexture(nil, "OVERLAY")
    b.NewItemTexture = b:CreateTexture(nil, "OVERLAY")
    b.IconQuestTexture = b:CreateTexture(nil, "OVERLAY")
    b.ItemSlotBackground = b:CreateTexture(nil, "BACKGROUND")
    return b
end

-- the combined bag window: item buttons in a grid (`sizes` = slots per bag, bag 0 first), the shared controls and a money frame,
-- all stock stand-ins. With `tokens` the watched currency strip is shown too.
function __stockWindow(sizes, tokens)
    local n = 0
    for _, size in ipairs(sizes) do n = n + size end
    local rows = math.ceil(n / %(columns)d)
    local w, h = 8 + %(columns)d * %(pitch)d + 8, 48 + rows * %(pitch)d + 60
    local f = CreateFrame("Frame", "ContainerFrameCombinedBags", UIParent)
    f.rect = { l = __origin[1], t = __origin[2], w = w, h = h }
    f.size = n
    f.Items = {}
    f.shown = true
    function f:GetID() return 0 end
    local i = 0
    for bag, size in ipairs(sizes) do
        __bagSizes[bag - 1] = size
        for slot = 1, size do
            i = i + 1
            local col, row = (i - 1) %% %(columns)d, math.floor((i - 1) / %(columns)d)
            f.Items[i] = __itemButton(f, bag - 1, slot, col, row)
        end
    end
    f.CloseButton = CreateFrame("Button", nil, f)
    f.CloseButton.rect = { l = __origin[1] + w - 24, t = __origin[2] + 4, w = 20, h = 20 }
    BagItemSearchBox = CreateFrame("EditBox", "BagItemSearchBox", f)
    BagItemSearchBox.rect = { l = __origin[1] + 40, t = __origin[2] + 14, w = 140, h = 20 }
    BagItemSearchBox.Instructions = BagItemSearchBox:CreateFontString(nil, "ARTWORK")
    BagItemAutoSortButton = CreateFrame("Button", "BagItemAutoSortButton", f)
    BagItemAutoSortButton.rect = { l = __origin[1] + 200, t = __origin[2] + 14, w = 22, h = 22 }
    f.MoneyFrame = CreateFrame("Frame", nil, f)
    f.MoneyFrame.rect = { l = __origin[1] + 20, t = __origin[2] + h - 24, w = 120, h = 14 }
    for _, name in ipairs({ "GoldButton", "SilverButton", "CopperButton" }) do
        local b = CreateFrame("Button", nil, f.MoneyFrame)
        b.Text = b:CreateFontString(nil, "OVERLAY")
        b.Text:SetPoint("RIGHT", b, "RIGHT", -16, 0)
        b.Text:SetText(name == "GoldButton" and "123" or "45")
        b.rect = { l = f.MoneyFrame.rect.l, t = f.MoneyFrame.rect.t, w = 40, h = 14 }
        f.MoneyFrame[name] = b
    end
    if tokens then
        local t = CreateFrame("Frame", "BackpackTokenFrame", f)
        t.rect = { l = __origin[1] + 8, t = __origin[2] + h - 12, w = 200, h = 17 }
        t.Border = { Left = t:CreateTexture(nil, "BACKGROUND"), Middle = t:CreateTexture(nil, "BACKGROUND"),
            Right = t:CreateTexture(nil, "BACKGROUND") }
        t.Tokens = {}
        t.Update = function() end
        BackpackTokenFrame = t
    end
    ContainerFrameCombinedBags = f
    return f
end

-- the bank: BankFrame with its BankPanel (the pool of item buttons the way BankPanelMixin walks it, each with the `Background`
-- art Blizzard re-points and the `itemInfo` it reads) and the panel's own money display. `rows[0]` = slot -> { quality, count }.
function __bankFrame(rows)
    local held = rows[0]
    local n = 14
    for slot in pairs(held) do n = math.max(n, slot) end
    local count = math.ceil(n / %(columns)d)
    local w, h = 8 + %(columns)d * %(pitch)d + 8, 48 + count * %(pitch)d + 40
    local f = CreateFrame("Frame", "BankFrame", UIParent)
    f.rect = { l = __origin[1], t = __origin[2], w = w, h = h }
    f.shown = true
    local p = CreateFrame("Frame", "BankPanel", f)
    p.rect = f.rect
    p.shown = true
    p.buttons = {}
    function p:EnumerateValidItems()
        local i = 0
        return function() i = i + 1 return self.buttons[i] end
    end
    function p:GenerateItemSlotsForSelectedTab() end
    function p:RefreshAllItemsForSelectedTab() end
    __items[6] = held
    for i = 1, n do
        local col, row = (i - 1) %% %(columns)d, math.floor((i - 1) / %(columns)d)
        local b = __itemButton(p, 6, i, col, row)
        b.Background = b:CreateTexture(nil, "BACKGROUND")
        if held[i] then b.itemInfo = { quality = held[i].quality, iconFileID = 1000 + i } end
        p.buttons[i] = b
    end
    p.MoneyFrame = CreateFrame("Frame", nil, p)
    local display = CreateFrame("Frame", nil, p.MoneyFrame)
    display.rect = { l = __origin[1] + 20, t = __origin[2] + h - 24, w = 120, h = 14 }
    p.MoneyFrame.MoneyDisplay = display
    for _, name in ipairs({ "GoldButton", "SilverButton", "CopperButton" }) do
        local b = CreateFrame("Button", nil, display)
        b.Text = b:CreateFontString(nil, "OVERLAY")
        b.Text:SetPoint("RIGHT", b, "RIGHT", -16, 0)
        b.Text:SetText(name == "GoldButton" and "123" or "45")
        b.rect = { l = display.rect.l, t = display.rect.t, w = 40, h = 14 }
        display[name] = b
    end
    BankPanel = p
    return f
end

-- the stock bag bar buttons the bag bar's slots delegate their click to
for _, name in ipairs({ "MainMenuBarBackpackButton", "CharacterBag0Slot", "CharacterBag1Slot", "CharacterBag2Slot", "CharacterBag3Slot",
    "CharacterReagentBag0Slot", "KeyRingButton" }) do
    local b = CreateFrame("Button", name, UIParent)
    b.Click = function() end
    _G[name] = b
end
"""


def lua_table(rows: dict) -> str:
    """{ bag: { slot: { quality = q, ... } } } as a Lua literal."""
    bags = []
    for bag, slots in rows.items():
        cells = []
        for slot, held in slots.items():
            fields = ", ".join(f"{k} = {str(v).lower() if isinstance(v, bool) else v}" for k, v in held.items())
            cells.append(f"[{slot}] = {{ {fields} }}")
        bags.append(f"[{bag}] = {{ {', '.join(cells)} }}")
    return "{ " + ", ".join(bags) + " }"


# Two stand-ins the real core files lean on that this world does not load: the pixel size of one UI unit, and the degrade log
# (Core/FrameHelpers.lua). They are in place before any core file loads, as in the game.
STUBS = r"""
local _, FS = ...
FS.FrameHelpers = { PixelsPerUnit = function() return __ppu end }
FS.LogDegradeOnce = function(key, msg) __degrades[#__degrades + 1] = key .. ": " .. tostring(msg) end
"""


def world(pick: str, toggles: dict | None = None, ppu: float | None = None, files: tuple = ()):
    """The addon as the client loads it, up to (not including) ADDON_LOADED: the real theme files, Core/ModuleSwitch.lua, the
    core files the bag files lean on (CORE_FILES) and then `files` (Modules/Bags/Bags ...), all in .toc order over the stand-in
    client. File scope has seen the Synthwave literals, as in the game; `ready` swaps the theme and runs the builds the module
    switch queued, so a scene first creates the stock windows it needs and then calls `ready`."""
    lua = TT.new_lua()
    lua.execute(TM.RECORDER)
    lua.execute(S.EXT)
    lua.execute(S.DUMP)
    lua.execute(S.STATUSBAR)
    lua.execute("UIParent = __newFrame(%d, %d) UIParent.name = 'UIParent'" % SCREEN)
    lua.execute(CLIENT % {"height": SCREEN[1], "cell": CELL, "pitch": PITCH, "columns": COLUMNS})
    lua.execute("__origin = { %d, %d }" % WINDOW_ORIGIN)
    lua.execute("__ppu = %r __db = %s" % (1 if ppu is None else ppu, TT.profile(TM.settings_of(pick, toggles))))
    names = [
        ("Theme", TT.THEME), ("Layout", TT.LAYOUT), ("Config", TT.CONFIG), ("ThemeChromeData", TT.CHROME), ("ThemeTokens", TT.TOKENS),
        ("ThemeMaterials", TM.MATERIALS), ("Core/ModuleSwitch", ADDON / "Core/ModuleSwitch.lua"),
    ]
    for name, path in names:
        setattr(lua.globals(), "src_" + name.replace("/", "_"), TT.read(path))
    for name in (*CORE_FILES, *files):
        setattr(lua.globals(), "src_" + name.replace("/", "_"), TT.read(ADDON / (name + ".lua")))
    setattr(lua.globals(), "src_stubs", STUBS)
    order = [n for n, _ in names] + ["Stubs"] + list(CORE_FILES) + list(files)
    # the stubs sit after ThemeMaterials and before ModuleSwitch's consumers; ModuleSwitch itself loads before them as in the .toc
    rows = ", ".join('{ "%s.lua", src_%s }' % (n, n.replace("/", "_") if n != "Stubs" else "stubs") for n in order)
    lua.execute(
        f"""
        FS = __boot({{ {rows} }}, nil)
        Theme, Tokens, Config, Mats = FS.Theme, FS.ThemeTokens, FS.Config, FS.ThemeMaterials
        """
    )
    return lua


def ready(lua):
    """ADDON_LOADED: the saved settings arrive, the theme swaps in (ThemeTokens' loader registered first), then Core/ModuleSwitch
    runs what the bag files queued with WhenOn (the bag window skin, the bag bar)."""
    lua.execute('ForeverSTUwaveDB = __db __fire("ADDON_LOADED", "forever-stuwave")')


def degrades(lua) -> list:
    n = int(lua.eval("#__degrades"))
    return [str(lua.eval(f"__degrades[{i}]")) for i in range(1, n + 1)]


# What the combined window holds in the scenes: bag 0 (the backpack, 8 slots), bag 1 (4) and bag 2 (4). Slot 1 Common, 2 Uncommon,
# 3 Rare, 4 empty, 5 Epic (a stack), 6 Legendary, 7 Poor, 8 Uncommon and locked, a quest item in bag 1 and an empty slot after it.
ITEMS = {
    0: {1: {"quality": 1}, 2: {"quality": 2}, 3: {"quality": 3}, 5: {"quality": 4, "count": 5}, 6: {"quality": 5}, 7: {"quality": 0},
        8: {"quality": 2, "locked": True}},
    1: {1: {"quality": 1, "quest": True}, 2: {"quality": 3, "count": 12}, 3: {"quality": 1}},
    2: {2: {"quality": 2}},
}
SIZES = (8, 4, 4)


def rect_of(lua, expr: str):
    """The rect (left, top, width, height) of a frame, texture or text; None when the expression does not resolve."""
    try:
        r = TM.py(lua.eval(f"__rectOf({expr})"))
        return (r["l"], r["t"], r["w"], r["h"])
    except Exception:
        return None


WINDOW = "FS.BagsWindow.Of(ContainerFrameCombinedBags)"


def window_scene(pick: str, toggles: dict | None = None, ppu: float | None = None, tokens: bool = False, hover_bag: int | None = None,
                 hover_slot: int | None = None, money: int = 1234567, coins: bool = False, focus_search: bool = False):
    """The combined bag window built the way Bags.lua builds it at load, over the stand-in window. `hover_bag` lights that bag's
    slots (the bag bar's hover), `hover_slot` puts the pointer on item slot n of the window, `coins` lifts the stock money frame
    (alpha 0 in the game, our footer shows the amount) so its coin dots and texts are drawn, `focus_search` gives the search field
    the keyboard. Returns (lua, entries, rects)."""
    lua = world(pick, toggles, ppu, ("Modules/Bags/Bags",))
    lua.execute(f"__money = {money} __items = {lua_table(ITEMS)}")
    lua.execute("__stockWindow({ %s }, %s)" % (", ".join(str(n) for n in SIZES), "true" if tokens else "false"))
    ready(lua)
    if hover_bag is not None:
        lua.execute(f"FS.BagHighlight.Set({hover_bag})")
    if hover_slot is not None:
        lua.execute(f"__script(ContainerFrameCombinedBags.Items[{hover_slot}], 'OnEnter')")
    if focus_search:
        lua.execute("__script(BagItemSearchBox, 'OnEditFocusGained')")
    if coins:
        lua.execute("ContainerFrameCombinedBags.MoneyFrame:SetAlpha(1)")
    entries = S.dump(lua, "ContainerFrameCombinedBags")
    return lua, entries, rects(lua)


# What the bank holds in its scene: Common, Uncommon, Rare, empty, an Epic stack, Legendary, Poor, empty, Uncommon, a Common stack
# (14 slots, the rest of the grid empty).
BANK_HELD = {1: {"quality": 1}, 2: {"quality": 2}, 3: {"quality": 3}, 5: {"quality": 4, "count": 5}, 6: {"quality": 5}, 7: {"quality": 0},
             9: {"quality": 2}, 10: {"quality": 1, "count": 20}}


def bank_scene(pick: str, toggles: dict | None = None, ppu: float | None = None, hover_slot: int | None = None):
    """The bank (BankFrame, its panel's item buttons and money display) built the way Bags.lua skins it at load, over the stand-in
    frames. `hover_slot` puts the pointer on bank slot n. Returns (lua, entries, rect of BankFrame)."""
    lua = world(pick, toggles, ppu, ("Modules/Bags/Bags",))
    lua.execute(f"__bankFrame({lua_table({0: BANK_HELD})})")
    ready(lua)
    if hover_slot is not None:
        lua.execute(f"__script(BankPanel.buttons[{hover_slot}], 'OnEnter')")
    return lua, S.dump(lua, "BankFrame"), rect_of(lua, "BankFrame")


def bank_slot_rects(lua, n: int) -> list:
    return [rect_of(lua, f"BankPanel.buttons[{i}]") for i in range(1, n + 1)]


def rects(lua) -> dict:
    """The rect (left, top, width, height) of the stock window, our plate and every piece a check seats against it."""
    out = {"stock": rect_of(lua, "ContainerFrameCombinedBags")}
    for key in ("chrome", "searchPlate", "sortPlate", "closePlate", "tokensPlate", "count", "money", "rule"):
        out[key] = rect_of(lua, f"{WINDOW}.{key}")
    return out


def solo_scene(pick: str, toggles: dict | None = None, ppu: float | None = None):
    """The single bag window (FS.SpecialBag) for a 6 slot bag of ammo, opened once. Returns (lua, entries, rects)."""
    lua = world(pick, toggles, ppu, ("Modules/Bags/Bags",))
    lua.execute(f"__items = {lua_table({2: {1: {'quality': 1, 'count': 200}, 2: {'quality': 2, 'count': 50}, 3: {'quality': 3, 'count': 20}}})}")
    lua.execute("__bagSizes[2] = 6")
    ready(lua)
    lua.execute("FS.SpecialBag.Open(2, 'quiver', nil)")
    root = "FS.SpecialBag.Of(2)"
    out = {"frame": rect_of(lua, f"{root}.frame"), "close": rect_of(lua, f"{root}.close.frame"), "title": rect_of(lua, f"{root}.title"),
           "count": rect_of(lua, f"{root}.count"), "rule": rect_of(lua, f"{root}.rule")}
    return lua, S.dump(lua, f"{root}.frame"), out


# The bag bar's slots in the scenes, left to right: the backpack open, bag 1 hovered, bag 2 filled and idle, bag 3 empty, bag 4 a
# drop target for a bag on the cursor, the reagent bag idle, the keyring pressed.
BAR_STATES = (("open", "backpack"), ("hover", "bag1"), (None, "bag2"), (None, "bag3"), ("drag", "bag4"), (None, "reagent"),
              ("pressed", "keyring"))


def bar_scene(pick: str, toggles: dict | None = None, ppu: float | None = None, states=BAR_STATES):
    """The bag bar built the way BagBar.lua builds it at load (no deck: the fallback host, bottom right), each slot in the state
    asked for. Returns (lua, entries, rect of the bar)."""
    lua = world(pick, toggles, ppu, ("Modules/Bags/Bags", "Modules/Bags/BagBar"))
    lua.execute("__keyring = true __bagItems = { [20] = 3, [21] = 2, [23] = 4, [24] = 1 }")
    ready(lua)
    for state, key in states:
        lua.execute(
            f"""
            for _, slot in ipairs(FS.BagBar.slots) do
                if slot.key == "{key}" then
                    slot.open, slot.hover, slot.pressed, slot.dragTarget = {str(state == 'open').lower()}, {str(state == 'hover').lower()},
                        {str(state == 'pressed').lower()}, {str(state == 'drag').lower()}
                    FS.BagBar.ApplySlotState(slot)
                end
            end
            """
        )
    r = TM.py(lua.eval("__rectOf(FS.BagBar.bar)"))
    return lua, S.dump(lua, "FS.BagBar.bar"), (r["l"], r["t"], r["w"], r["h"])


# ---- drawing ------------------------------------------------------------------------------------------------------------------

ESCAPE = re.compile(r"\|c([0-9a-fA-F]{8})|\|r")


def text_runs(text: str, base: tuple) -> list:
    """[(chunk, rgba)] of a text with |cAARRGGBB ... |r colour escapes."""
    runs, color, at = [], base, 0
    for m in ESCAPE.finditer(text):
        if m.start() > at:
            runs.append((text[at:m.start()], color))
        if m.group(1):
            h = m.group(1)
            color = (int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16), 255)
        else:
            color = base
        at = m.end()
    if at < len(text):
        runs.append((text[at:], color))
    return runs


def draw_text(canvas, entries, ox, oy, scale):
    """The FontStrings of a scene, escapes read: one run per colour, the glyph advance the layout assumed (0.6 em)."""
    from PIL import ImageDraw, ImageFont
    d = ImageDraw.Draw(canvas)
    for e in entries:
        if e.get("kind") != "FontString" or not e["shown"] or not e["text"]:
            continue
        c = e["tcolor"] or [1, 1, 1, 1]
        base = (round(c[0] * 255), round(c[1] * 255), round(c[2] * 255), round(c[3] * 255))
        size = e["size"] or 12
        font = ImageFont.load_default(max(6, round(size * scale * 0.8)))
        x = ox + e["l"] * scale
        for chunk, color in text_runs(e["text"], base):
            d.text((x, oy + e["t"] * scale), chunk, font=font, fill=color)
            x += len(chunk) * size * 0.6 * scale


def render_region(entries: list, region: tuple, scale: int):
    """The recorded layout over `region` = (left, top, width, height) in UIParent units at an integer `scale` (one unit is
    `scale` pixels, nearest neighbour)."""
    l, t, w, h = region
    canvas = S.terrain((int(w * scale), int(h * scale)))
    ox, oy = -l * scale, -t * scale
    TM.draw_entries(canvas, entries, ox, oy, scale)
    draw_text(canvas, entries, ox, oy, scale)
    return canvas


def pad_region(rect: tuple, n: int) -> tuple:
    l, t, w, h = rect
    return (l - n, t - n, w + 2 * n, h + 2 * n)


def render_set(pick: str, out_dir: Path, prefix: str, toggles: dict | None = None):
    """The five preview sheets of one theme: the combined window (pointer on slot 2), the window with the bag 1 hover and the
    watched currency strip, the single bag window, the bag bar (every state) and the bank (pointer on slot 2). Returns the paths
    written."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []

    def save(name: str, image):
        path = out_dir / f"{prefix}-{pick}-{name}.png"
        image.save(path)
        paths.append(path)

    lua, entries, got = window_scene(pick, toggles, hover_slot=2)
    save("window", render_region(entries, pad_region(got["stock"], 14), 4))
    lua, entries, got = window_scene(pick, toggles, tokens=True, hover_bag=1)
    save("window-lit", render_region(entries, pad_region(got["stock"], 14), 4))
    lua, entries, got = solo_scene(pick, toggles)
    save("solo", render_region(entries, pad_region(got["frame"], 14), 4))
    lua, entries, rect = bar_scene(pick, toggles)
    save("bar", render_region(entries, pad_region(rect, 10), 6))
    lua, entries, rect = bank_scene(pick, toggles, hover_slot=2)
    save("bank", render_region(entries, pad_region(rect, 14), 4))
    return paths
