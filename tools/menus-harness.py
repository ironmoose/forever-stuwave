#!/usr/bin/env python3
"""Runs the real Modules/Skins/Menus.lua with a mock ControlKit: the chrome and the stock art of a modern menu's rows.

Pinned: the pass works on the frame it is handed (a submenu, not the root GetOpenMenu answers), the stock background goes, the
gold hover strip becomes the violet wash except on a red destructive entry, ticks, radio dots and arrows are greyed and tinted
cyan, gold text turns to the menu colour while disabled and other colours stay, and a second pass does not stack chrome.
How ControlKit finds the menus is pinned in controlskins-harness.py. The mock is NOT the real client.
"""

import sys
from pathlib import Path

from lupa.luajit21 import LuaRuntime

SRC = Path(__file__).resolve().parent.parent / "forever-stuwave" / "Modules" / "Skins" / "Menus.lua"

MOCK = r"""
function Tex(color)
    local t = { shown = true, color = color or { 1, 1, 1 } }
    function t:GetObjectType() return "Texture" end
    function t:Hide() self.shown = false end
    function t:SetTexture(v) self.texture = v end
    function t:SetColorTexture(r, g, b, a) self.fill = { r, g, b, a } end
    function t:SetVertexColor(r, g, b, a) self.color = { r, g, b, a } end
    function t:GetVertexColor() return self.color[1], self.color[2], self.color[3], self.color[4] end
    function t:SetDesaturated(v) self.grey = v end
    function t:SetBlendMode(v) self.blend = v end
    return t
end
function Text(r, g, b)
    local f = { color = { r, g, b, 1 } }
    function f:GetObjectType() return "FontString" end
    function f:GetTextColor() return unpack(self.color) end
    function f:SetTextColor(...) self.color = { ... } end
    return f
end
function Frm(regions, children)
    local f = { level = 5 }
    function f:GetRegions() return unpack(regions or {}) end
    function f:GetChildren() return unpack(children or {}) end
    function f:GetFrameLevel() return self.level end
    function f:SetFrameLevel(v) self.level = v end
    function f:SetAllPoints() end
    return f
end
built = 0
function CreateFrame() built = built + 1 return Frm() end
NORMAL_FONT_COLOR = { GetRGB = function() return 1, 0.82, 0 end }
FS = {
    Theme = { SkinPanel = function() end, COLOR_BG = { 0, 0, 0, 0.8 }, COLOR_BORDER = { 0.6, 0.3, 1 }, COLOR_MENU_TEXT = { 0.1, 0.9, 1 } },
    PanelSkins = { RequireExport = function(v) return v ~= nil end, DeferCombat = function(fn) fn() end, RegisterInspect = function() end },
    ControlKit = { OnMenu = function(fn) PASS = fn end, MenusHooked = function() return true end },
    LogDegradeOnce = function(_, text) error(text) end,
}
function Row(highlight)
    local r = Frm()
    r.highlight, r.leftTexture1, r.arrow = Tex(highlight), Tex(), Tex()
    r.fontString = Text(1, 0.82, 0)
    r.off = Text(0.5, 0.5, 0.5)
    function r:GetRegions() return self.highlight, self.leftTexture1, self.arrow, self.fontString, self.off end
    return r
end
function Is(c, r, g, b, what) assert(math.abs(c[1] - r) + math.abs(c[2] - g) + math.abs(c[3] - b) < 0.01, what) end
"""

lua = LuaRuntime(unpack_returned_tuples=True)
lua.execute(MOCK)
lua.eval("function(src) assert(loadstring(src, '@Menus.lua'))('forever-stuwave', FS) end")(SRC.read_text(encoding="utf-8"))

CASES = {
    "the pass skins the frame it is handed, once": """
        local bg = Tex()
        local sub = Frm({ bg }, { Row() })
        built = 0
        PASS(sub, true); PASS(sub, false)
        assert(not bg.shown, "stock background still shown")
        assert(built == 1, "chrome built " .. built .. " times")
    """,
    "hover strip, tick and arrow lose the gold": """
        local row = Row()
        PASS(Frm({}, { row }), true)
        local fill = row.highlight.fill
        Is(fill, 0.6, 0.3, 1, "strip"); assert(row.highlight.blend == "BLEND")
        assert(fill[4] == 0.18, "the strip's strength must be in its colour: the menu writes alpha 1 on each hover")
        assert(row.highlight.color[4] == 1, "strength written twice")
        Is(row.leftTexture1.color, 0.1, 0.9, 1, "tick"); assert(row.leftTexture1.grey)
        Is(row.arrow.color, 0.1, 0.9, 1, "arrow"); assert(row.arrow.grey)
    """,
    "a red destructive strip stays red": """
        local row = Row({ 1, 0.13, 0.13 })
        PASS(Frm({}, { row }), true)
        Is(row.highlight.color, 1, 0.13, 0.13, "strip"); assert(row.highlight.fill == nil)
    """,
    "only the plain gold text is changed": """
        local row = Row()
        PASS(Frm({}, { row }), true)
        Is(row.fontString.color, 0.1, 0.9, 1, "gold text"); Is(row.off.color, 0.5, 0.5, 0.5, "disabled text")
    """,
    "a plain frame row without art is no error": "PASS(Frm({}, { Frm({ Text(1, 1, 1) }) }), true)",
}
failed = 0
for name, body in CASES.items():
    try:
        lua.execute(body)
        print("ok   ", name)
    except Exception as exc:  # noqa: BLE001
        failed += 1
        print("FAIL ", name, exc)
print(f"{len(CASES) - failed}/{len(CASES)} checks passed")
sys.exit(1 if failed else 0)
