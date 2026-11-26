#!/usr/bin/env python3
"""Builds the real Pet bar config page with PetLayout.lua loaded and pins the layout rows.

Reuses bars-harness.py's session (real Config, FrameStyle, Config window and pages over stub Theme / FrameHelpers) with
PetLayout.lua appended to the FrameStyle chunk, so the page's Layout, Pieces, Buttons and Look sections build for real:

  * every new row is registered under its setting key, and a page with no PetLayout (a bare build) still opens;
  * the Layout row loads each preset through the real Config, highlights the one the rows match, drops the highlight when a
    row is bent, and Today stores nothing;
  * rows that need a piece wait for it: the button rows grey with Buttons off, Faded opacity waits for the fade switch,
    Portrait and Buttons sit are greyed for Up and down bars;
  * the page is built from the shared UI builders only (no frames of its own).

    python3 tools/petpage-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaError
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
ADDON = HERE.parent / "forever-stuwave"

_spec = importlib.util.spec_from_file_location("bars_harness", HERE / "bars-harness.py")
BH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BH)

_original_sources = BH.sources


def sources_with_layout() -> dict:
    src = _original_sources()
    layout = (ADDON / "Modules/Pet/PetLayout.lua").read_text(encoding="utf-8")
    src["style"] = src["style"] + "\n" + layout
    return src


CHECKS = r"""
local T = {}
local function eq(a, b, msg)
    if a ~= b then error((msg or "mismatch") .. ": got " .. tostring(a) .. ", want " .. tostring(b), 2) end
end
local function yes(v, msg) if not v then error(msg or "expected true", 2) end end
local function boot(opts)
    __session(__src, opts)
    return FS.FrameStyle, FS.Config, FS.ConfigWindow
end
local function stubPet(docked)
    FS.PetFrame = {
        IsDocked = function() return docked.on end,
        NewStylePreview = function(stage)
            local f = CreateFrame("Frame", nil, stage); f:SetSize(348, 68)
            return { frame = f, Restyle = function() FS.__hover = FS.FrameStyle.hover end }
        end,
    }
end
local function button(text)
    for _, b in ipairs(ALL) do
        if b.fsLabel and b.fsLabel.GetText and b.fsLabel:GetText() == text and b.GetScript and b:GetScript("OnClick") then return b end
    end
end
local function click(text)
    local b = button(text)
    yes(b, "a button named " .. text)
    b:GetScript("OnClick")(b)
end
local function stored(C)
    for _, k in ipairs(FS.PetLayout.OwnKeys()) do if C.IsStored(k) then return true end end
    return false
end

local KEYS = { "pet.mana", "pet.buttons", "pet.portrait", "pet.btnRows", "pet.btnSize", "pet.btnSide", "pet.vertical",
    "pet.chrome", "pet.anchor", "pet.fade", "pet.fadeAlpha" }

function T.every_layout_row_is_registered_under_its_key()
    local S, C, CW = boot()
    stubPet({ on = false })
    CW.Open("pet", "style")
    for _, key in ipairs(KEYS) do yes(CW.RowByKey(key, "pet"), "row " .. key) end
    for _, key in ipairs({ "pet.cast", "pet.castShow", "bars.hpH", "bars.mpH", "bars.w" }) do
        yes(CW.RowByKey(key, "pet") or CW.RowByKey(key:gsub("^bars%.", "bars."), "pet"), "the old row " .. key .. " is still there")
    end
end

function T.the_page_opens_without_the_layout_file()
    local S, C, CW = boot()
    FS.PetLayout = nil
    stubPet({ on = false })
    CW.Open("pet", "style")
    yes(CW.RowByKey("pet.cast", "pet"), "the cast bar rows still build")
    yes(not CW.RowByKey("pet.mana", "pet"), "no layout rows without PetLayout")
end

function T.the_layout_row_loads_presets_and_follows_the_rows()
    local S, C, CW = boot()
    stubPet({ on = false })
    CW.Open("pet", "style")
    eq(FS.PetLayout.Match(), "today")
    for _, preset in ipairs(FS.PetLayout.PRESETS) do
        click(preset.text)
        eq(FS.PetLayout.Match(), preset.id, preset.id .. " loads through the row")
    end
    click("Split")
    eq(C.Get("pet.btnRows"), 2); eq(C.Get("pet.btnSide"), "left"); eq(C.Get("bars.pet.hpH"), 30); eq(C.Get("pet.cast"), false)
    C.Set("pet.btnSize", 22); CW.RefreshAll()
    eq(FS.PetLayout.Match(), nil, "a bent layout matches no preset")
    click("Today")
    eq(FS.PetLayout.Match(), "today")
    yes(not stored(C), "Today stores none of the layout keys")
    yes(not C.IsStored("bars.pet.hpH") and not C.IsStored("pet.cast") and not C.IsStored("bars.pet.w"), "nor the sizes it set")
end

function T.rows_wait_for_the_piece_they_need()
    local S, C, CW = boot()
    stubPet({ on = false })
    CW.Open("pet", "style")
    local rows, size, fadeAlpha = CW.RowByKey("pet.btnRows", "pet"), CW.RowByKey("pet.btnSize", "pet"), CW.RowByKey("pet.fadeAlpha", "pet")
    yes(not rows.row.fsRowOff, "the button rows are live with buttons on")
    C.Set("pet.buttons", false); CW.RefreshAll()
    yes(rows.row.fsRowOff and size.row.fsRowOff, "buttons off greys the button rows")
    C.Set("pet.buttons", true); CW.RefreshAll()
    yes(fadeAlpha.row.fsRowOff, "Faded opacity waits for the fade switch")
    C.Set("pet.fade", true); CW.RefreshAll()
    yes(not fadeAlpha.row.fsRowOff, "and is live once it is on")
    C.Set("pet.vertical", true); CW.RefreshAll()
    yes(CW.RowByKey("pet.portrait", "pet").row.fsRowOff, "Up and down bars have no portrait")
    yes(CW.RowByKey("pet.btnSide", "pet").row.fsRowOff, "and no free button side")
end

function T.the_ranges_are_the_layouts()
    local S, C, CW = boot()
    stubPet({ on = false })
    CW.Open("pet", "style")
    local size = CW.RowByKey("pet.btnSize", "pet")
    eq(size.min, FS.PetLayout.RANGE.btn[1]); eq(size.max, FS.PetLayout.RANGE.btn[2])
end

function T.the_level_rows_wait_while_the_name_sits_on_the_bar()
    local S, C, CW = boot()
    stubPet({ on = false })
    CW.Open("pet", "style")
    local level = CW.RowByKey("bars.level", "pet")
    yes(level, "the shared Level row is on the page")
    yes(not level.row.fsRowOff, "Level is live in today's shape")
    click("Minimal")   -- health bar 16 px: the name sits on it
    CW.RefreshAll()
    yes(level.row.fsRowOff, "the name on the bar greys Level")
    yes(level.opts.reason and level.opts.reason:find("name sits on the health bar"), "and says why")
    yes(CW.RowByKey("bars.levelSize", "pet").row.fsRowOff, "with its size row")
    click("Split")    -- 30 px bar, but the name is on the bar there too
    CW.RefreshAll()
    yes(level.row.fsRowOff, "a tall health bar greys it")
    C.Set("bars.pet.hpH", 8); C.Set("pet.btnSide", "bottom"); CW.RefreshAll()
    yes(not level.row.fsRowOff, "a short bar brings the level back")
    click("Vertical"); CW.RefreshAll()
    yes(level.row.fsRowOff, "vertical bars draw no level")
    click("Today"); CW.RefreshAll()
    yes(not level.row.fsRowOff, "Today draws it")
end

function T.the_piece_switches_are_hover_previewed_and_the_seat_row_has_the_left_edge()
    local S, C, CW = boot()
    stubPet({ on = false })
    CW.Open("pet", "style")
    local Bars = FS.ConfigBars
    for _, key in ipairs({ "pet.mana", "pet.buttons", "pet.portrait" }) do yes(Bars.HOVER[key], key .. " previews on hover") end
    local portrait = CW.RowByKey("pet.portrait", "pet")
    CW.SetHover(portrait)
    eq(FS.__hover, "pet.portrait", "the pointer on Portrait reaches the preview")
    CW.SetHover(nil)
    eq(FS.__hover, nil, "and leaves with it")
    eq(FS.FrameStyle.hover, nil)
    local seat = CW.RowByKey("pet.anchor", "pet")
    yes(seat, "the Sits row")
    click("Left screen edge")
    eq(C.Get("pet.anchor"), "left")
    click("Vertical")
    eq(C.Get("pet.anchor"), "left", "Vertical sits on the left edge")
    eq(FS.PetLayout.Match(), "vertical")
end

return T
"""


def boot():
    BH.sources = sources_with_layout
    return BH.boot()


def main() -> int:
    BH.sources = sources_with_layout
    lua = BH.boot()
    lua.globals().__checks = lua.execute(CHECKS)
    names = sorted(lua.eval("__checks").keys())
    failed = 0
    for name in names:
        try:
            lua = BH.boot()
            lua.globals().__checks = lua.execute(CHECKS)
            lua.eval("__checks")[name]()
            leaked = list(lua.eval("__errors").values())
            if leaked:
                raise LuaError(f"errors were forwarded to the error handler: {leaked}")
            print(f"ok    {name}")
        except LuaError as err:
            failed += 1
            print(f"FAIL  {name}: {err}")
    print(f"{len(names) - failed}/{len(names)} petpage checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
