#!/usr/bin/env python3
"""Runs the real Tracker.lua headless against a mock objective tracker.

Pins the panel and the quest markers: the band reads stuwave://objectives in the container's header strip over a panel
that is the whole container, every module header's stock text is held behind our sub-head and the modules' gold minus is
hidden, and collapsed the panel is a compact bar reading the quest count whose whole width clicks the tracker's own collapse
button. The skin's richer behaviour (ticks, LED, rails, shutter) is pinned in trackerskin-harness.py.
"""
import sys
from pathlib import Path

from lupa.luajit21 import LuaRuntime

ADDON = Path(__file__).resolve().parent.parent / "forever-stuwave"
SRC = (ADDON / "Modules/Tracker/Tracker.lua").read_text(encoding="utf-8")

LUA = r'''
local frames = {}
local Obj = {}
local function new(kind)
  local o = setmetatable({kind=kind, pts={}, alpha=1, shown=true, hooks={}}, {__index=function(t,k)
    if Obj[k] then return Obj[k] end
    if type(k) == "string" and (k:find("^fs") or k == "Background" or k == "Text" or k == "IsCollapsed"
      or k == "modules" or k == "topModulePadding" or k == "hit" or k == "w" or k == "h" or k == "text") then return nil end
    return function() end end})
  frames[#frames+1]=o
  return o
end
function Obj:SetPoint(...) self.pts[#self.pts+1]={...} end
function Obj:ClearAllPoints() self.pts={} end
function Obj:SetHeight(h) self.h=h end
function Obj:SetSize(w,h) self.w=w; self.h=h end
function Obj:GetWidth() return self.w or 14 end
function Obj:SetAlpha(a) self.alpha=a end
function Obj:Hide() self.shown=false end
function Obj:Show() self.shown=true end
function Obj:SetShown(v) self.shown=v and true or false end
function Obj:SetText(t) self.text=t end
function Obj:SetVertexColor(r,g,b,a) self.vc={r,g,b,a} end
function Obj:SetColorTexture(r,g,b,a) self.ct={r,g,b,a} end
function Obj:SetTextColor(r,g,b,a) self.tc={r,g,b,a} end
function Obj:HookScript(k, fn) self.hooks[k] = fn end
function Obj:GetText() return self.text end
function Obj:GetStringWidth() return #(self.text or "") * 6 end
function Obj:EnableMouse(v) self.mouse = v and true or false end
function Obj:SetHitRectInsets(l,r,t,b) self.hit={l,r,t,b} end
function Obj:GetHitRectInsets() if self.hit then return unpack(self.hit) end return -3,-3,-2,-3 end
function Obj:CreateTexture() return new("Texture") end
function Obj:CreateFontString() return new("FontString") end
function Obj:GetFrameStrata() return "LOW" end
function Obj:GetFrameLevel() return 1 end
function Obj:SetScript(k,f) self[k]=f end
function Obj:SetParent(p) self.parent=p end
function Obj:GetParent() return self.parent end
function Obj:GetFont() return "x", 12, "" end
CreateFrame = function(kind, name, parent) local o = new(kind); o.parent = parent; return o end
hooksecurefunc = function(t, k, fn) local old=t[k]; t[k]=function(...) local r={old(...)}; fn(...); return unpack(r) end end
local collapsed = false
local tracker = new("Frame")
ObjectiveTrackerFrame = tracker
tracker.NineSlice = new("Frame")
tracker.Header = new("Frame")
tracker.Header.Text = new("FontString")
tracker.Header.MinimizeButton = new("Button")
tracker.Header.SetCollapsed = function(self, c) end
tracker.IsCollapsed = function() return collapsed end
tracker.Update = function() end
tracker.topModulePadding = 38
local function module(title, height)
  local m = new("Frame"); m.Header = new("Frame"); m.Header.Text = new("FontString"); m.Header.Text.text = title
  m.Header.MinimizeButton = new("Button"); m.height = height
  m.GetContentsHeight = function(self) return self.height end
  return m
end
QuestObjectiveTracker = module("Quests", 120)
AchievementObjectiveTracker = module("Achievements", 0)
tracker.modules = { AchievementObjectiveTracker, QuestObjectiveTracker }
C_QuestLog = { GetNumQuestLogEntries = function() return 3, 2 end, GetMaxNumQuestsCanAccept = function() return 40 end }
InCombatLockdown = function() return false end
POIButtonUtil = { Style = { QuestInProgress = 2, QuestComplete = 3, QuestDisabled = 4 } }
local function poi(style)
  local b = new("Button"); b.Display = new("Frame"); b.Display.Icon = new("Texture"); b.style = style; b.selected = false
  b.AddAnim = new("AnimationGroup")
  b.block = new("Frame")
  b.GetParent = function(self) return self.block end
  b.SetStyle = function(self, v) self.style = v end
  b.GetStyle = function(self) return self.style end
  b.IsSelected = function(self) return self.selected end
  b.SetSelected = function(self, v) self.selected = v end
  b.UpdateButtonStyle = function() end
  return b
end
local done, todo = poi(3), poi(2)
QuestObjectiveTracker.usedBlocks = { Block = { [1] = { poiButton = done }, [2] = { poiButton = todo } } }
QuestObjectiveTracker.EndLayout = function() end
local FS = { Theme = setmetatable({PANEL_HEADER_H=18, COLOR_AMBER={1,0.7,0.3,1}, COLOR_HEALTH={1,0.2,0.6,1},
  COLOR_BUTTON_INK={0.1,0.05,0.2,1}, SLICE_CUT2_GLOW_PAD=4,
  AddCut2Texture=function(f) local t = new("Texture"); t.owner = f; return t end, COLOR_BG={0,0,0,1}, COLOR_POWER={0,1,1,1},
  PanelBandInset=function() return 3 end}, {__index=function() return function() end end}),
  PanelSkins = setmetatable({DeferCombat=function(fn) fn() end}, {__index=function() return function() end end}),
  ButtonSkins = setmetatable({}, {__index=function() return function() end end}) }
assert(loadstring(SRC))("forever-stuwave", FS)

local label, backdrop
for _, o in ipairs(frames) do if o.kind == "FontString" and o.text and o.text:find("^stuwave://objectives") then label = o end end
for _, o in ipairs(frames) do if not backdrop and o.kind == "Frame" and o.parent == tracker then backdrop = o end end
local results = {}
local function case(name, ok) results[#results+1] = (ok and "PASS " or "FAIL ") .. name end

local qh = QuestObjectiveTracker.Header
case("band_reads_stuwave_objectives", label and label.text == "stuwave://objectives")
case("panel_is_the_whole_container_strip_from_its_top", backdrop and backdrop.pts[1][1] == "TOPLEFT" and backdrop.pts[1][5] == 0
  and #backdrop.pts == 2)
case("first_module_header_text_is_held_behind_the_sub_head", qh.Text.alpha == 0)
case("other_module_headers_are_held_too", AchievementObjectiveTracker.Header.Text.alpha == 0)
case("module_gold_minus_is_hidden_and_stays_hidden", (function()
  local b = qh.MinimizeButton; if b.shown then return false end; b:Show(); return b.shown == false end)())

collapsed = true
tracker.Header:SetCollapsed(true)
local btn = tracker.Header.MinimizeButton
case("collapsed_bar_is_compact_on_the_right", backdrop and backdrop.pts[1][1] == "TOPRIGHT" and #backdrop.pts == 1
  and backdrop.w and backdrop.w < 140 and backdrop.h == 24)
case("collapsed_bar_clicks_anywhere_through_the_button", btn.hit and btn.hit[1] == -6 and btn.hit[2] <= -(backdrop.w - 6 - 14 - 8))
case("collapsed_bar_reads_the_quest_count", label.text == "quests (2/40)")
case("collapsed_without_the_console_key_keeps_the_bar", backdrop.shown == true)

-- the console's Quests key on screen: a collapsed tracker draws nothing and its button takes no mouse
FSConsoleKeyquests = { IsVisible = function() return true end }
tracker.Header:SetCollapsed(true)
case("collapsed_with_the_quests_key_hides_the_bar", backdrop.shown == false and btn.mouse == false)

collapsed = false
tracker.Header:SetCollapsed(false)
case("expanded_restores_the_button_hit_rect", btn.hit and btn.hit[1] == -3 and btn.hit[2] == -3)
case("expanded_panel_spans_the_tracker_again", #backdrop.pts == 2 and backdrop.pts[2][1] == "BOTTOMRIGHT")
case("expanded_shows_the_panel_and_its_button_again", backdrop.shown == true and btn.mouse == true)
FSConsoleKeyquests = nil

AchievementObjectiveTracker.height = 40
tracker:Update()
case("a_different_first_module_does_not_rename_the_band", label.text == "stuwave://objectives" and qh.Text.alpha == 0
  and AchievementObjectiveTracker.Header.Text.alpha == 0)
local function plate(b) for _, o in ipairs(frames) do if o.kind == "Frame" and o.pts[1] and o.pts[1][2] == b then return o end end end
local function cells(b)
  local f, out = plate(b), {}
  for _, o in ipairs(frames) do if o.kind == "Texture" and o.ct and o.shown and o.pts[1] and o.pts[1][2] == f then out[#out+1] = o end end
  return out
end
local function bounds(list)
  local x0, y0, x1, y1 = 1e9, 1e9, -1e9, -1e9
  for _, t in ipairs(list) do
    local x, y = t.pts[1][4], -t.pts[1][5]
    x0, y0 = math.min(x0, x), math.min(y0, y); x1, y1 = math.max(x1, x + t.w), math.max(y1, y + t.h)
  end
  return x0, y0, x1, y1
end
local function centred(b)
  local f = plate(b); local x0, y0, x1, y1 = bounds(cells(b))
  return math.abs(x0 - (f.w - x1)) <= 1 and math.abs(y0 - (f.h - y1)) <= 1
end
case("markers_are_the_poi_button_size", plate(done).w == 20 and plate(done).h == 20)
case("turn_in_marker_is_an_amber_question_mark_centred", #cells(done) == 9 and cells(done)[1].ct[2] == 0.7 and centred(done))
case("in_progress_marker_is_three_cyan_dots_centred", #cells(todo) == 3 and cells(todo)[1].ct[1] == 0 and centred(todo))
case("marker_art_is_held_and_display_hidden", done.Display.alpha == 0)
case("marker_plate_sits_beside_the_button_not_inside_it", plate(done).parent == done.block and plate(done).parent ~= done)
done.Display.alpha = 1 -- the add animation restores the art layer without calling SetAlpha
case("marker_icon_texture_is_held_too", done.Display.Icon.alpha == 0)
local function fire(o, k) if o.hooks[k] then o.hooks[k](o) end end
fire(done.AddAnim, "OnFinished")
case("add_animation_end_hides_the_art_layer_again", done.Display.alpha == 0)
local other = new("Frame"); todo.block = other; todo:SetStyle(2)
case("a_pooled_button_moved_to_another_block_takes_its_plate", plate(todo).parent == other)
fire(todo, "OnHide")
case("hiding_the_button_hides_its_plate", plate(todo).shown == false)
fire(todo, "OnShow")
case("showing_the_button_shows_its_plate", plate(todo).shown == true)
local before = cells(done)[1].ct[2]
local x0 = bounds(cells(done))
done.hooks.OnEnter(done)
case("hover_lifts_the_marker_glyph", cells(done)[1].ct[2] > before)
done.hooks.OnMouseDown(done)
case("pressed_nudges_the_glyph_a_pixel", bounds(cells(done)) == x0 + 1)
done.hooks.OnLeave(done)
case("leave_clears_hover_and_pressed", cells(done)[1].ct[2] == before and bounds(cells(done)) == x0)
done:SetSelected(true)
case("the_followed_quest_wears_pink", cells(done)[1].ct[3] == 0.6)
tracker.NineSlice.GetLeft = function() return 100 end
plate(done).GetLeft = function() return 130 end
done.IsVisible = function() return true end
tracker:Update()
case("panel_trims_the_empty_margin_left_of_the_markers", backdrop.pts[1][1] == "TOPLEFT" and backdrop.pts[1][4] == 22)
return table.concat(results, "\n")
'''


def main() -> int:
    rt = LuaRuntime(unpack_returned_tuples=True)
    rt.globals().SRC = SRC
    out = rt.execute(LUA)
    print(out)
    lines = out.splitlines()
    # Inside the objective tracker and the stock quest timer a script hook that a Lua call fires runs in Blizzard's own
    # layout pass and taints it; such hooks must go through FS.ControlKit.HookScript (method post-hooks there).
    import re as _re
    root = __import__("pathlib").Path(__file__).resolve().parent.parent / "forever-stuwave" / "Modules" / "Tracker"
    raw = []
    for f in ("Tracker.lua", "QuestTimer.lua"):
        for n, line in enumerate((root / f).read_text().splitlines(), 1):
            if _re.search(r':HookScript\(\s*"On(Show|Hide|SizeChanged|Enable|Disable)"', line) and "fsTray" not in line \
                    and " or function" not in line and not line.lstrip().startswith("else "):
                raw.append(f"{f}:{n}")
    # the minimap tray is our own frame; its hooks are allowed
    raw = [r for r in raw if not r.startswith("QuestTimer.lua:31")]
    lines.append(("FAIL" if raw else "ok  ") + " no raw show, hide, size or enable script hook on a tracker frame "
                 + (str(raw) if raw else ""))
    failed = [line for line in lines if line.startswith("FAIL")]
    for line in failed:
        print(line)
    print(f"{len(lines) - len(failed)}/{len(lines)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
