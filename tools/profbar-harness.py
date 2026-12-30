#!/usr/bin/env python3
"""Runs the real Modules/Skins/ProfessionBar.lua and its generated ProfessionBarArt.lua with the real Services.lua (SkinRankBar)
headless, on the mock profession window of servicesskin-harness.py (tools/charskin_support.py). The mock is NOT the real client.

Checks:
  * the art: the committed textures and manifest equal a fresh bake (tools/assets/profbar/bake.py check), every file the manifest
    names exists at the size its sheet declares;
  * which profession: the skill line id, the name, and the rank text pick the scene; an unknown one keeps the flat cyan fill;
  * the crop: the fill shows a whole number of scene pixels of the cell, the track the whole cell at 14%, the edge strip sits on
    the fill edge, the scrim is under the text and above the effects, the clip frame is under the stock rank text;
  * playback: one cell per 1/8 s, wraps at 24, nothing allocated per tick, reduced motion shows one frame;
  * maxed: the ADD lift (a smaller one for First Aid), the glints, no edge strip, the amber ring, the sweep;
  * moments: a skill up flashes and bursts at the new edge then ends, reaching max sweeps and flickers the ring;
  * the setting off frees the sheets and brings the flat fill back.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from charskin_support import Harness, read  # noqa: E402

_spec = importlib.util.spec_from_file_location("servicesskin_harness", HERE / "servicesskin-harness.py")
_svc = importlib.util.module_from_spec(_spec)
sys.modules["servicesskin_harness"] = _svc
_spec.loader.exec_module(_svc)

CONFIG_STUB = r"""
local _, FS = ...
local store, defaults, watchers = {}, {}, {}
FS.Config = {
    RegisterDefault = function(k, v) defaults[k] = v end,
    Get = function(k) if store[k] ~= nil then return store[k] end return defaults[k] end,
    Set = function(k, v) store[k] = v; if watchers[k] then watchers[k](v) end end,
    OnChange = function(k, fn) watchers[k] = fn end,
}
"""

H = Harness({"ButtonSkins": "Core/ButtonSkins.lua", "FieldSkins": "Core/FieldSkins.lua", "Character": "Modules/Skins/Character.lua",
             "Commerce": "Modules/Skins/Commerce.lua", "Quest": "Modules/Skins/Quest.lua", "GroupKit": "Modules/Skins/GroupKit.lua",
             "Collections": "Modules/Skins/Collections.lua", "ConfigStub": "Core/Config.lua",
             "ProfessionBarArt": "Modules/Skins/ProfessionBarArt.lua", "ProfessionBar": "Modules/Skins/ProfessionBar.lua",
             "Services": "Modules/Skins/Services.lua"}, _svc.BLIZZARD)
H.sources["ConfigStub"] = CONFIG_STUB
case = H.case

PRE = r"""
local function Up()
    Fire('PLAYER_ENTERING_WORLD'); ProfessionsFrame:Show(); FlushTimers()
    local rb = ProfessionsFrame.CraftingPage.RankBar
    rb.Mask:SetWidth(rb.Fill:GetWidth() * 0.58)   -- the stock code sets the mask width when the window opens; repaint with what the test set up
    return rb, FS.ServicesSkin.state.rankFill
end
local function Fill(rb, r) rb.Mask:SetWidth(rb.Fill:GetWidth() * r) end
local function Set(rb, text, r) rb.Rank.Text:SetText(text); Fill(rb, r) end
local function Tick(rec, dt) rec.host.scripts.OnUpdate(rec.host, dt) end
local function Near(a, b) return math.abs(a - b) < 1e-6 end
local MEDIA = 'Interface\\AddOns\\forever-stuwave\\Media\\Textures\\profbar\\'
local function Cell(f) return ((f % 2) * 443 + 1) / 1024, (math.floor(f / 2) * 20 + 1) / 256 end
local function ECell(e) return ((e % 10) * 98 + 1) / 1024, (math.floor(e / 10) * 20 + 1) / 128 end
local function Edge(S) return S.rankBar.edges[1].color end
"""


def lua(body: str) -> str:
    return PRE + body


case("art: the manifest names twelve professions with sheets, accents and ids", lua("""
    local Art = FS.ProfessionBarArt
    local n = 0
    for key, p in pairs(Art.profs) do
        n = n + 1
        assert(p.scene and p.edge and p.acc and p.accL and #p.ids >= 1 and #p.names >= 1 and p.gain > 0, key)
    end
    assert(n == 12, n)
    assert(Art.W == 441 and Art.H == 18 and Art.FRAMES == 24 and Art.FPS == 8)
    assert(Art.profs.firstaid.gain < Art.profs.alchemy.gain, 'First Aid must lift less when maxed')
"""))

case("the overview's bars: a wide one draws the scene of its own profession, a short one stays flat", lua("""
    Up(); local S = FS.ServicesSkin.state
    local wide, short = S.rankFills[CARDS[1].StatusBar], S.rankFills[CARDS[3].StatusBar]
    assert(wide.id == 'mining', 'wide bar scene: ' .. tostring(wide.id))
    assert(short.id == nil and short.fill.shown, 'short bar took a scene')
    assert(S.rankFill.id ~= wide.id, 'the crafting bar changed with it')
"""))

case("which profession: the rank text picks the scene, the flat cyan fill hides, the stock art stays held", lua("""
    local rb, rec = Up()
    assert(rec.id == 'blacksmithing', tostring(rec.id))
    assert(rec.t.fill.path == MEDIA .. 'blacksmithing_scene.tga', tostring(rec.t.fill.path))
    assert(rec.t.track.path == rec.t.fill.path and rec.t.bright.path == rec.t.fill.path, 'the three scene textures share a sheet')
    assert(rec.t.edge.path == MEDIA .. 'blacksmithing_edge.tga')
    assert(not rec.fill:IsShown(), 'the flat fill is still drawn under the scene')
    assert(rb.Fill.alpha == 0 and rb.Border.alpha == 0, 'stock art kept')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
"""))

case("which profession: the skill line id wins over the text, and the window's own info is the second source", lua("""
    C_TradeSkillUI = { GetBaseProfessionInfo = function() return { professionID = 186, professionName = 'Mining', skillLevel = 40, maxSkillLevel = 75 } end }
    local rb, rec = Up()
    assert(rec.id == 'mining' and rec.skill == 40, tostring(rec.id) .. ' ' .. tostring(rec.skill))
    assert(rec.t.fill.path == MEDIA .. 'mining_scene.tga')
    C_TradeSkillUI = nil
    ProfessionsFrame.GetProfessionInfo = function() return { professionName = 'Tailoring', skillLevel = 12, maxSkillLevel = 75 } end
    Fill(rb, 0.5)
    assert(rec.id == 'tailoring' and rec.skill == 12, tostring(rec.id))
    assert(rec.t.fill.path == MEDIA .. 'tailoring_scene.tga')
"""))

case("which profession: every one of the twelve is found by its skill line id and by name", lua("""
    local Art = FS.ProfessionBarArt
    local rb, rec = Up()
    for key, p in pairs(Art.profs) do
        C_TradeSkillUI = { GetBaseProfessionInfo = function() return { professionID = p.ids[1], skillLevel = 5, maxSkillLevel = 75 } end }
        Fill(rb, 0.5)
        assert(rec.id == key, 'id ' .. p.ids[1] .. ' gave ' .. tostring(rec.id))
        C_TradeSkillUI = nil
        ProfessionsFrame.GetProfessionInfo = nil
        Set(rb, p.names[1] .. ' 5/75', 0.5)
        assert(rec.id == key, 'name ' .. p.names[1] .. ' gave ' .. tostring(rec.id))
    end
"""))

case("which profession: an unknown profession keeps the flat cyan fill and builds nothing", lua("""
    local rb, rec = Up()
    Set(rb, 'Lockpicking 10/300', 0.4)
    assert(rec.id == nil and not rec.host.shown, 'scene still drawn')
    assert(rec.fill:IsShown() and rec.fill.color[1] < 0.3 and rec.fill.color[3] > 0.8, 'the flat cyan fill is not back')
    assert(rec.t.fill.path == nil, 'the sheets stay loaded')
"""))

case("the crop: the fill is a whole number of scene pixels of the cell, the track is the whole cell dim", lua("""
    local rb, rec = Up()
    local t = rec.t
    local u0, v0 = Cell(0)
    -- 0.58 of 441 = 255.78, so 255 scene pixels
    local c = t.fill.texcoord
    assert(Near(c[1], u0) and Near(c[2], u0 + 255 / 1024) and Near(c[3], v0) and Near(c[4], v0 + 18 / 256), c[2] * 1024)
    assert(Near(t.fill.w, 255 * rec.sx) and Near(t.fill.h, 18 * rec.sy), t.fill.w)
    local tc = t.track.texcoord
    assert(Near(tc[2], u0 + 441 / 1024) and Near(t.track.w, 441 * rec.sx), 'track is not the whole cell')
    assert(Near(t.track.alpha, 0.14), 'track alpha ' .. t.track.alpha)
    assert(t.fill.layer == 'BORDER' and t.track.layer == 'BACKGROUND', 'layers')
    Fill(rb, 0.25)
    assert(Near(t.fill.texcoord[2], u0 + 110 / 1024), 'a quarter is 110 px, got ' .. (t.fill.texcoord[2] - u0) * 1024)
    Fill(rb, 0.0005)
    assert(Near(t.fill.texcoord[2], u0 + 3 / 1024), 'a started bar shows at least 3 px')
    Fill(rb, 0)
    assert(not t.fill:IsShown() and not t.edge:IsShown(), 'an empty bar draws a fill or an edge')
    Fill(rb, 3)
    assert(Near(t.fill.texcoord[2], u0 + 441 / 1024), 'a full bar is clamped to the cell')
"""))

case("the edge strip rides the fill edge (column 48 of its strip) and is clipped to the bar by the clip frame", lua("""
    local rb, rec = Up()
    local t = rec.t
    assert(t.edge:IsShown())
    local p = t.edge.points[1]
    assert(p.rel == rec.host and Near(p.x, (255 - 48) * rec.sx), 'edge x ' .. tostring(p.x))
    local u, v = ECell(0)
    local c = t.edge.texcoord
    assert(Near(c[1], u) and Near(c[2], u + 96 / 1024) and Near(c[3], v) and Near(c[4], v + 18 / 128))
    assert(Near(t.edge.w, 96 * rec.sx))
    Fill(rb, 0.1)
    assert(Near(t.edge.points[1].x, (44 - 48) * rec.sx), 'the strip follows a short fill and hangs out to the left')
"""))

case("layers: the clip frame is under the stock rank text, the scrim is the text's width, over the effects", lua("""
    local rb, rec = Up()
    local t = rec.t
    assert(rec.host.level < rb.Rank.level, 'the clip frame is above the stock rank text')
    assert(t.scrim.layer == 'OVERLAY' and t.edge.layer == 'OVERLAY' and t.scrim.sub > t.edge.sub and t.scrim.sub > t.splash.sub and t.scrim.sub > t.burst.sub, 'the scrim must be over the edge strip, splash and burst')
    for _, tx in pairs(t) do assert(tx.sub == nil or (tx.sub >= -8 and tx.sub <= 7), 'sublevel out of range') end
    local p = t.scrim.points[1]
    assert(p.point == 'CENTER' and p.rel == rb.Rank.Text, 'the scrim is not seated on the text')
    assert(Near(t.scrim.w, rb.Rank.Text:GetStringWidth() + 8 * rec.sx), 'scrim width ' .. t.scrim.w)
    assert(Near(t.scrim.h, 14 * rec.sy) and Near(t.scrim.color[4], 0.66), 'scrim size or strength')
    assert(rec.host.shown and rec.host.points[1].rel == rec.ref, 'the clip frame is not on the track')
"""))

case("layers: a bar and rank line on one level (the overview page) still show the scene, with the text over it", """
    local rb = ProfessionsFrame.CraftingPage.RankBar
    rb.level, rb.Rank.level = 5, 5
""" + lua("""
    local rb, rec = Up()
    assert(rec.host.level > rb.level, 'the scene ties with the bar: ' .. rec.host.level .. ' on ' .. rb.level)
    assert(rb.Rank.level > rec.host.level, 'the rank text is under the scene')
"""))

case("playback: one cell per 1/8 s, all textures step together, wrap at 24", lua("""
    local rb, rec = Up()
    local t = rec.t
    assert(rec.host.scripts.OnUpdate, 'no driver')
    local u0 = Cell(0)
    Tick(rec, 0.1)
    assert(Near(t.fill.texcoord[1], u0), '0.1 s is still cell 0')
    Tick(rec, 0.03)
    local u1, v1 = Cell(1)
    assert(Near(t.fill.texcoord[1], u1) and Near(t.track.texcoord[1], u1) and Near(t.fill.texcoord[3], v1), '0.13 s is cell 1')
    local e1 = ECell(1)
    assert(Near(t.edge.texcoord[1], e1), 'the edge strip did not step with the scene')
    for i = 1, 23 do Tick(rec, 0.125) end
    assert(Near(t.fill.texcoord[1], u0), '24 steps later is cell 0 again')
    Tick(rec, 0.125 * 7)
    assert(Near(t.fill.texcoord[1], (Cell(7))), 'a long frame skips cells')
"""))

case("reduced motion: one still frame, no moments, the driver changes nothing", lua("""
    ForeverSTUwaveDB = { reducedMotion = true }
    local rb, rec = Up()
    local u, v = Cell(8)
    assert(Near(rec.t.fill.texcoord[1], u) and Near(rec.t.fill.texcoord[3], v), 'not the still frame')
    Tick(rec, 0.5)
    assert(Near(rec.t.fill.texcoord[1], u), 'the still frame moved')
    Set(rb, 'Blacksmithing 89/150', 89 / 150)
    assert(rec.moment == nil, 'a moment played under reduced motion')
"""))

case("maxed: the ADD lift, glints, no edge strip, the amber ring, the sweep in the accent; First Aid lifts less", lua("""
    local rb, rec = Up()
    rb.Rank.Text:SetText('Blacksmithing 150/150'); rec.skill = nil; Fill(rb, 1)
    local t = rec.t
    assert(rec.maxed and t.bright:IsShown() and t.bright.blend == 'ADD' and Near(t.bright.alpha, 0.25), 'no lift')
    assert(t.bright.path == t.fill.path, 'the lift is the scene again')
    assert(t.glints:IsShown() and t.glints.path == MEDIA .. 'glints.tga', tostring(t.glints.path))
    assert(not t.edge:IsShown(), 'the leading edge shows on a full bar')
    assert(t.band:IsShown() and Near(t.band.vertex[1], FS.ProfessionBarArt.profs.blacksmithing.accL[1]), 'no sweep in the accent')
    assert(Edge(FS.ServicesSkin.state)[1] > 0.9 and Edge(FS.ServicesSkin.state)[3] < 0.5, 'the ring is not amber')
    assert(not t.seam:IsShown(), 'only Mining has a seam')
    Set(rb, 'First Aid 75/75', 1)
    assert(rec.id == 'firstaid' and Near(t.bright.alpha, 0.07), 'First Aid lift ' .. t.bright.alpha)
    Set(rb, 'Mining 75/75', 1)
    assert(t.seam:IsShown(), 'Mining maxed has no split seam')
    Set(rb, 'Mining 40/75', 0.5)
    assert(not t.bright:IsShown() and not t.glints:IsShown() and not t.seam:IsShown() and t.edge:IsShown(), 'maxed look stayed')
    local e = Edge(FS.ServicesSkin.state)
    assert(e[1] < 0.8 and e[3] > 0.8, 'the ring did not go back to violet')
"""))

case("moment: a skill up flashes the new part, bursts at its edge, flickers the ring and ends", lua("""
    local rb, rec = Up()
    local S = FS.ServicesSkin.state
    local t = rec.t
    Set(rb, 'Blacksmithing 89/150', 89 / 150)
    local m = rec.moment
    assert(m and m.kind == 'up' and m.from == 255 and m.to == 261, m and (m.from .. ' ' .. m.to))
    Tick(rec, 0.125)   -- step 1 of the moment at the loop's own frame
    assert(t.flash:IsShown() and Near(t.flash.color[1], 1), 'no flash')
    assert(t.seg:IsShown() and Near(t.seg.points[1].x, 255 * rec.sx) and Near(t.seg.w, 6 * rec.sx), 'the new part is not marked')
    local u, v = ECell(24 + 1)
    assert(t.burst:IsShown() and Near(t.burst.texcoord[1], u) and Near(t.burst.points[1].x, (261 - 48) * rec.sx), 'no burst on the new edge')
    assert(Edge(S)[1] > 0.99 and Edge(S)[3] > 0.99, 'the ring did not flash white')
    Tick(rec, 0.125 * 3)
    local e = Edge(S)
    assert(e[1] < 0.8 and e[3] > 0.8, 'the ring flash did not end')
    assert(not t.flash:IsShown() and not t.seg:IsShown(), 'the flash did not end')
    Tick(rec, 1.0)
    assert(rec.moment == nil and not t.burst:IsShown(), 'the moment did not end')
    assert(t.edge:IsShown(), 'the leading edge did not come back')
    -- no moment for a skill that did not go up, or when the first read of a window finds it already higher
    Fill(rb, 89 / 150)
    assert(rec.moment == nil, 'a repaint started a moment')
"""))

case("moment: reaching max sweeps in the accent, ends in a gold burst at the right end, flickers the ring, then idles maxed", lua("""
    local rb, rec = Up()
    local S = FS.ServicesSkin.state
    local t = rec.t
    Set(rb, 'Blacksmithing 149/150', 149 / 150)
    assert(rec.moment and rec.moment.kind == 'up')
    Tick(rec, 2)
    Set(rb, 'Blacksmithing 150/150', 1)
    assert(rec.moment and rec.moment.kind == 'max' and rec.maxed)
    Tick(rec, 0.5)
    local acc = FS.ProfessionBarArt.profs.blacksmithing.acc
    assert(t.ripple:IsShown() and Near(t.ripple.vertex[1], acc[1]), 'the max ripple is not in the accent')
    assert(t.core:IsShown(), 'no white core on the ripple')
    local u = ECell(33 + 4)
    assert(t.burst:IsShown() and Near(t.burst.texcoord[1], u), 'no gold burst')
    assert(Edge(S)[3] > 0.99, 'the ring is not flickering white at step 4')
    Tick(rec, 0.5)
    assert(Edge(S)[1] > 0.9 and Edge(S)[3] < 0.5, 'the ring did not settle amber')
    Tick(rec, 1.0)
    assert(rec.moment == nil and not t.core:IsShown(), 'the moment did not end')
    assert(t.band:IsShown() and Near(t.band.vertex[1], FS.ProfessionBarArt.profs.blacksmithing.accL[1]), 'no idle sweep after')
"""))

case("which profession: the name the open window shows finds the scene when the ids and the rank text do not", lua("""
    local rb, rec = Up()
    ProfessionsFrame.TitleContainer = { TitleText = { GetText = function() return 'Skinning' end } }
    C_TradeSkillUI = { GetBaseProfessionInfo = function() return { professionID = 99999, skillLevel = 9, maxSkillLevel = 75 } end }
    Set(rb, 'Nonsense', 0.5)
    assert(rec.id == 'skinning', 'title name gave ' .. tostring(rec.id))
    ProfessionsFrame.TitleContainer = nil
    C_TradeSkillUI = nil
    GetTradeSkillLine = function() return 'Fishing', 20, 75 end
    Set(rb, 'Nonsense', 0.5)
    assert(rec.id == 'fishing' and rec.skill == 20, 'GetTradeSkillLine gave ' .. tostring(rec.id))
    GetTradeSkillLine = nil
"""))

case("moment: Engineering steps its cogs on a skill up; the splash rides the oil at the fill edge; the +1 floats and ends", lua("""
    local rb, rec = Up()
    local t = rec.t
    local texts = {}
    rec.newLabel = function()
        local fs = { shown = false }
        function fs:ClearAllPoints() end
        function fs:SetPoint() end
        function fs:SetTextColor() end
        function fs:SetAlpha() end
        function fs:SetText(x) self.text = x end
        function fs:Show() self.shown = true end
        function fs:Hide() self.shown = false end
        texts[#texts + 1] = fs
        return fs
    end
    Set(rb, 'Engineering 40/75', 40 / 75)
    assert(rec.id == 'engineering' and t.splash:IsShown(), 'no splash on a part filled Engineering bar')
    assert(t.splash.path == MEDIA .. 'engineering_splash.tga' and t.snap.path == MEDIA .. 'engineering_snap.tga', 'sheets')
    local fx = rec.fx
    local T = rec.frame / 24
    local want = math.floor(FS.ProfessionBar.OilLevel(fx - 1, T) + 0.5) - FS.ProfessionBarArt.SPLASH.BASE
    assert(Near(t.splash.points[1].y, -want * rec.sy), 'the splash is not on the oil surface')
    assert(Near(t.splash.points[1].x, (fx - 48) * rec.sx), 'the splash is not on the fill edge')
    Set(rb, 'Engineering 41/75', 41 / 75)
    assert(rec.moment and rec.moment.kind == 'up')
    Tick(rec, 0.125)
    assert(t.snap:IsShown(), 'the cogs did not step')
    assert(#texts == 1 and texts[1].shown and texts[1].text == '+1', 'no +1')
    Tick(rec, 1.2)
    assert(not t.snap:IsShown() and not texts[1].shown, 'the step or the +1 did not end')
    Set(rb, 'Blacksmithing 10/150', 10 / 150)
    Set(rb, 'Blacksmithing 11/150', 11 / 150)
    Tick(rec, 0.125)
    assert(not t.snap:IsShown() and not t.splash:IsShown(), 'only Engineering steps and splashes')
"""))

case("the setting off frees the sheets and brings the flat fill back; on again draws the scene", lua("""
    local rb, rec = Up()
    FS.Config.Set('professions.skillBar', false)
    assert(rec.t.fill.path == nil and rec.t.edge.path == nil and not rec.host.shown, 'the scene is still loaded')
    assert(rec.fill:IsShown(), 'the flat fill did not come back')
    FS.Config.Set('professions.skillBar', true)
    assert(rec.t.fill.path ~= nil and rec.host.shown and not rec.fill:IsShown(), 'the scene did not come back')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
"""))

case("the stock mask and rank text are only read: no script, anchor or size written on a Blizzard widget", lua("""
    local rb, rec = Up()
    Set(rb, 'Blacksmithing 89/150', 89 / 150)
    Tick(rec, 0.3)
    assert(rb.Rank.Text.text == 'Blacksmithing 89/150')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
"""))

# the art is current and the manifest's files exist at the right sizes
failures = 0
bake = subprocess.run([sys.executable, str(ROOT / "tools/assets/profbar/bake.py"), "check"], capture_output=True, text=True)
if bake.returncode == 0:
    print("ok    art: the committed textures and manifest equal a fresh bake")
else:
    failures += 1
    print("FAIL  art: " + (bake.stdout + bake.stderr).strip()[-400:])
MEDIA = ROOT / "forever-stuwave/Media/Textures/profbar"
sizes = {"_scene.tga": 18 + 1024 * 256 * 4, "_edge.tga": 18 + 1024 * 128 * 4}
missing = []
for stem in ("alchemy blacksmithing enchanting engineering herbalism leatherworking mining skinning tailoring cooking firstaid fishing").split():
    for suffix, size in sizes.items():
        p = MEDIA / (stem + suffix)
        if not p.exists() or p.stat().st_size != size:
            missing.append(p.name)
for name, size in {"glints.tga": 18 + 1024 * 256 * 4, "band.tga": 18 + 32 * 32 * 4, "seam.tga": 18 + 512 * 32 * 4,
                   "ripple.tga": 18 + 32 * 32 * 4, "engineering_snap.tga": 18 + 1024 * 512 * 4,
                   "engineering_splash.tga": 18 + 1024 * 128 * 4}.items():
    p = MEDIA / name
    if not p.exists() or p.stat().st_size != size:
        missing.append(name)
if missing:
    failures += 1
    print("FAIL  art: missing or wrong size: " + ", ".join(missing))
else:
    print("ok    art: every sheet exists at its power of two size (scenes 1024 x 256, edges 1024 x 128)")

rc = H.main("profession bar", {})
sys.exit(1 if (rc or failures) else 0)
