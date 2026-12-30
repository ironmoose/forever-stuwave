#!/usr/bin/env python3
"""Runs the real Modules/Skins/Legacy.lua (with Collections.lua and GroupKit.lua) headless against a mock LegacySystemFrame
(tools/charskin_support.py), its keys taken from Blizzard_LegacySystem of the live client.

Pinned: the page stone is held; the side tabs wear the shared look; a reward card is cyan plated once earned and follows Refresh; the
category rows follow selection and collapse; a challenge card says done, account wide and selected from the stock state and keeps its
icon, shield and check; criteria rows are met as the pool hands them out; a progress bar keeps its fill; the tree picker follows the
chosen tree; no script is lost, a second build adds nothing and a client without the window stays quiet. The mock is NOT the client.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charskin_support import Harness  # noqa: E402

BLIZZARD = r"""
local blz, tex, fstring = BLZ.blz, BLZ.tex, BLZ.fstring
local build = BuildBlizzard

local function text(parent, s) return fstring(parent, nil, s, 12, { 1, 1, 1, 1 }) end
local function bar(parent)
    local b = blz("StatusBar", nil, parent, 200, 12, "TOPLEFT", 0, 0)
    b.fill = tex(b, nil, "ARTWORK")
    b.GetStatusBarTexture = function(self) return self.fill end
    b.SetStatusBarTexture = function(self, p) self.barPath = p end
    b.SetStatusBarColor = function(self, r, g, bl) self.barColor = { r, g, bl } end
    b.ProgressBarFrame = tex(b, nil, "OVERLAY")
    b.Text = text(b, "1 / 2")
    return b
end
local function scrollBox(parent)
    local box = blz("Frame", nil, parent, 300, 400, "TOPLEFT", 0, 0)
    box.rows = {}
    box.ForEachFrame = function(self, fn) for _, r in ipairs(self.rows) do fn(r) end end
    box.Update = function() end
    box.FullUpdate = function() end
    box.SetDataProvider = function() end
    return box
end
local function shield(parent)
    local s = blz("Button", nil, parent, 40, 40, "TOPRIGHT", 0, 0)
    s.Icon = tex(s, nil, "BACKGROUND")
    s.Points = text(s, "11")
    return s
end

local function rewardCard(parent, level)
    local c = blz("Frame", nil, parent, 216, 241, "TOPLEFT", level * 10, 0)
    for _, k in ipairs({ "RewardCardBG", "Highlight" }) do c[k] = tex(c, nil, "BACKGROUND") end
    c.Icon = tex(c, nil, "ARTWORK"); c.Icon.w, c.Icon.h = 64, 64
    for _, k in ipairs({ "LevelSquare", "EarnedCheckmark", "IconBorder" }) do c[k] = tex(c, nil, "OVERLAY") end
    c.Level, c.RewardName = text(c, tostring(level)), text(c, "Spectral Bear Cub")
    c.level = nil
    c.need = level
    c.Refresh = function(self, _, shown)
        local earned = self.need <= shown
        local v = earned and 1 or 0.5
        self.Level:SetTextColor(v, v, v); self.RewardName:SetTextColor(v, v, v)
        self.EarnedCheckmark:SetShown(earned)
    end
    c:Refresh(1, 1)
    return c
end

local function category(parent, isParent)
    local r = blz("Button", nil, parent, 290, 25, "TOPLEFT", 0, 0)
    r.normal, r.highlightTex = tex(r, nil, "ARTWORK"), tex(r, nil, "HIGHLIGHT")
    r.GetNormalTexture = function(self) return self.normal end
    r.NotificationIcon = tex(r, nil, "ARTWORK")
    r.ButtonText = text(r, "Dungeons")
    r.CollapseButton = blz("Button", nil, r, 16, 16, "RIGHT", 0, 0)
    r.CollapseButton.Icon = tex(r.CollapseButton, nil, "ARTWORK")
    r.CollapseButton.UpdateCollapsedState = function(self, c) self.collapsed = c end
    r.collapsable = isParent
    r.CheckHighlightTitle = function(self) self.ButtonText:SetTextColor(1, 0.82, 0) end
    r.SetSelected = function(self, on) self.selected = on; self:CheckHighlightTitle() end
    r.scripts.OnClick = function() end
    return r
end

local function challenge(parent, completed, account)
    local c = blz("Button", nil, parent, 540, 122, "TOPLEFT", 0, 0)
    for _, k in ipairs({ "Background", "BackgroundTop", "BackgroundMiddle", "BackgroundBottom", "SelectedOverlay" }) do c[k] = tex(c, nil, "BACKGROUND") end
    c.SelectedOverlay.shown = false
    c.TitleBar = tex(c, nil, "ARTWORK"); c.TitleBar.w, c.TitleBar.h = 450, 40
    c.TitleBar.points[1] = { point = "TOPLEFT", rel = c, relPoint = "TOPLEFT", x = 5, y = -4 }
    c.Label, c.Description, c.HiddenDescription = text(c, "Clear it"), text(c, "Do the thing"), text(c, "Do the thing")
    c.PlusMinus = tex(c, nil, "OVERLAY")
    c.Icon = blz("Frame", nil, c, 60, 60, "TOPLEFT", 12, -18)
    c.Icon.texture, c.Icon.frame = tex(c.Icon, nil, "ARTWORK"), tex(c.Icon, nil, "OVERLAY")
    c.Shield = shield(c)
    c.Shield.CheckBackground, c.Shield.Check = tex(c.Shield, nil, "OVERLAY"), tex(c.Shield, nil, "OVERLAY")
    c.Shield.DateCompleted = text(c.Shield, "12/30/26")
    c.completed, c.accountWide = completed, account
    c.RefreshStateArt = function(self)
        local v = (self.completed or self.SelectedOverlay.shown) and 1 or 0.5
        self.Label:SetTextColor(v, v, v)
    end
    c:RefreshStateArt()
    c.scripts.OnClick = function() end
    return c
end

local function treeButton(parent, on)
    local b = blz("CheckButton", nil, parent, 60, 60, "TOPLEFT", 0, 0)
    b.Background, b.SelectedGlow, b.Ring, b.Icon = tex(b, nil, "BACKGROUND"), tex(b, nil, "BACKGROUND"), tex(b, nil, "OVERLAY"), tex(b, nil, "ARTWORK")
    b.Background.w, b.Background.h = 100, 70
    b.on = on
    b.GetChecked = function(self) return self.on end
    b.SetChecked = function(self, v) self.on = v end
    b.RefreshSelectionVisuals = function(self) self.SelectedGlow:SetShown(self.on) end
    b.scripts.OnClick = function() end
    return b
end

function BuildBlizzard()
    build()
    LegacySystemFrame, LegacyChallengeObjectives = nil, nil
    if NO_LEGACY then return end
    local w = blz("Frame", "LegacySystemFrame", UIParent, 920, 575, "TOPLEFT", 60, -60)
    w.shown = false
    w.Tabs = {}
    for i = 1, 3 do
        local t = blz("Frame", nil, w, 50, 50, "TOPRIGHT", 50, -60 * i)
        t.Background, t.Icon = tex(t, nil, "BACKGROUND"), tex(t, nil, "ARTWORK")
        t.SelectedTexture, t.TabGlow, t.HighlightTexture = tex(t, nil, "OVERLAY"), tex(t, nil, "OVERLAY"), tex(t, nil, "HIGHLIGHT")
        t.SelectedTexture.shown = i == 1
        w.Tabs[i] = t
    end
    w.SelectPage = function() end
    local function page(key)
        local p = blz("Frame", nil, w, 920, 560, "TOPLEFT", 0, 0)
        p.Background = tex(p, nil, "BACKGROUND")
        w[key] = p
        return p
    end

    local track = page("RewardTrackPage")
    track.Icon, track.ProgressBarBackground = tex(track, nil, "ARTWORK"), tex(track, nil, "ARTWORK")
    track.Points, track.PointsLabel = text(track, "3"), text(track, "Legacy Points")
    track.LegacyRewardProgressBar = bar(track)
    local pf = blz("Frame", nil, track, 849, 270, "TOP", 0, -300)
    track.LegacyRewardProgressFrame = pf
    pf.LeftButton, pf.RightButton = blz("Button", nil, pf, 32, 32, "LEFT", 0, 0), blz("Button", nil, pf, 32, 32, "RIGHT", 0, 0)
    pf.cards = {}
    pf.GetElements = function(self) return #self.cards > 0 and self.cards or nil end
    pf.Init = function(self) for i = 1, 2 do self.cards[i] = self.cards[i] or rewardCard(self, i) end end

    local ch = page("ChallengesPage")
    ch.VerticalDivider = blz("Frame", nil, ch, 12, 503, "TOPLEFT", 328, -72)
    tex(ch.VerticalDivider, nil, "BACKGROUND")
    ch.CategoryList, ch.DetailPane = blz("Frame", nil, ch, 330, 505, "TOPLEFT", 6, -80), blz("Frame", nil, ch, 560, 490, "TOPRIGHT", -24, -80)
    ch.CategoryList.NoResultsText = text(ch.CategoryList, "none")
    ch.CategoryList.ScrollBox, ch.DetailPane.ScrollBox = scrollBox(ch.CategoryList), scrollBox(ch.DetailPane)
    ch.CategoryList.ScrollBox.rows = { category(ch.CategoryList.ScrollBox, true), category(ch.CategoryList.ScrollBox, false) }
    ch.DetailPane.ScrollBox.rows = { challenge(ch.DetailPane.ScrollBox, true, false), challenge(ch.DetailPane.ScrollBox, false, true) }
    local sum = blz("Frame", nil, ch, 520, 36, "TOPLEFT", 280, -25)
    ch.LegacyChallengePointSummary = sum
    sum.ProgressBarBackground, sum.PointsBar, sum.Shield = tex(sum, nil, "ARTWORK"), bar(sum), shield(sum)

    local obj = blz("Frame", "LegacyChallengeObjectives", UIParent, 500, 60, "TOPLEFT", 0, 0)
    obj.active = {}
    obj.criteriaPool = { EnumerateActive = function() return next, obj.active end }
    obj.Display = function(self)
        for i = 1, 2 do
            local r = blz("Frame", nil, self, 180, 30, "TOPLEFT", 0, 0)
            r.Background, r.ProgressBarBackground, r.Check = tex(r, nil, "BACKGROUND"), tex(r, nil, "BORDER"), tex(r, nil, "ARTWORK")
            r.Name, r.ProgressBar = text(r, "step"), bar(r)
            r.Init = function(f, done, progress) f.Check:SetShown(done and not progress); f.showingProgress = progress end
            r:Init(i == 1, false)
            self.active[r] = true
            self["r" .. i] = r
        end
    end

    local tree = page("TreePage")
    tree.VerticalDivider = blz("Frame", nil, tree, 12, 503, "TOPLEFT", 128, -72)
    local pick = blz("Frame", nil, tree, 120, 400, "TOPLEFT", 0, -205)
    tree.LegacyTreeSelectionPanel = pick
    pick.treeButtons = { treeButton(pick, true), treeButton(pick, false) }
    pick.RefreshTreeButtons = function() end
    local ps = blz("Frame", nil, tree, 300, 36, "TOPLEFT", 155, -22)
    tree.LegacyTreePointSummary = ps
    ps.Border, ps.AvailablePointsLabel, ps.Shield = tex(ps, nil, "BACKGROUND"), text(ps, "0 available"), shield(ps)
    local panel = blz("Frame", nil, tree, 780, 500, "BOTTOMRIGHT", -6, 8)
    tree.LegacyTreeTraitPanel = panel
    panel.SelectedTreeIcon = treeButton(panel, false)
    panel.SelectedTreeIcon.SelectedTreeLabel = text(panel.SelectedTreeIcon, "Might")
    panel.SpentPointsFrame = blz("Frame", nil, panel, 40, 40, "LEFT", 55, -60)
    panel.SpentPointsFrame.Background, panel.SpentPointsFrame.Text = tex(panel.SpentPointsFrame, nil, "BACKGROUND"), text(panel.SpentPointsFrame, "2")
end
"""

H = Harness({
    "ButtonSkins": "Core/ButtonSkins.lua",
    "Character": "Modules/Skins/Character.lua",
    "GroupKit": "Modules/Skins/GroupKit.lua",
    "Collections": "Modules/Skins/Collections.lua",
    "Legacy": "Modules/Skins/Legacy.lua",
}, BLIZZARD)
case = H.case

PRE = """
Fire('PLAYER_ENTERING_WORLD'); LegacySystemFrame:Show(); FlushTimers()
local W, C, S = LegacySystemFrame, FS.GroupSkin.C, FS.LegacySkin.state
local function same(a, b) return math.abs(a[1] - b[1]) < 0.01 and math.abs(a[2] - b[2]) < 0.01 and math.abs(a[3] - b[3]) < 0.01 end
local function edge(box) return box.edges[1].color end
local function textIs(fs, c) local r, g, b = fs:GetTextColor(); return same({ r, g, b }, c) end
"""
QUIET = "assert(#DEGRADED == 0, table.concat(DEGRADED, '\\\\n'))\n"

case("pages: the stone is held, the tabs wear the shared look and the pick is followed", PRE + """
    for _, k in ipairs({ 'RewardTrackPage', 'ChallengesPage', 'TreePage' }) do assert(W[k].Background.alpha == 0, k) end
    local rec = FS.CharacterSkin.state.tabs
    assert(same(edge(rec[W.Tabs[1]].box), C.pink) and W.Tabs[1].Icon.alpha == 1, 'tab one')
    W.Tabs[1].SelectedTexture:SetShown(false); W.Tabs[3].SelectedTexture:SetShown(true)
    assert(same(edge(rec[W.Tabs[3]].box), C.pink) and same(edge(rec[W.Tabs[1]].box), C.dim), 'pick not followed')
""" + QUIET)

case("rewards: cards built after the window are met and follow Refresh, the bar keeps its fill", PRE + """
    local track = W.RewardTrackPage
    local pf = track.LegacyRewardProgressFrame
    pf:Init()
    local a, b = pf.cards[1], pf.cards[2]
    assert(S.rewards[a] and S.rewards[b], 'cards not met')
    assert(a.RewardCardBG.alpha == 0 and a.LevelSquare.alpha == 0 and a.IconBorder.alpha == 0, 'card art kept')
    assert(a.Icon.alpha == 1 and a.EarnedCheckmark.alpha == 1, 'icon or check held')
    assert(same(edge(S.rewards[a].plate), C.cyan) and same(edge(S.rewards[b].plate), C.dim), 'earned not told')
    assert(textIs(a.RewardName, C.text) and textIs(b.RewardName, C.muted), 'name colours')
    b:Refresh(2, 2)
    assert(same(edge(S.rewards[b].plate), C.cyan) and textIs(b.RewardName, C.text), 'Refresh not followed')
    local bar = track.LegacyRewardProgressBar
    assert(bar.fill.alpha == 1 and bar.ProgressBarFrame.alpha == 0 and track.ProgressBarBackground.alpha == 0, 'bar')
""" + QUIET)

case("categories: a row follows selection and collapse, its notification mark stays", PRE + """
    local rows = W.ChallengesPage.CategoryList.ScrollBox.rows
    for i, r in ipairs(rows) do
        assert(r.normal.alpha == 0 and r.NotificationIcon.alpha == 1 and r.scripts.OnClick, 'row ' .. i)
    end
    assert(textIs(rows[1].ButtonText, C.violet) and textIs(rows[2].ButtonText, C.muted), 'idle colours')
    rows[2]:SetSelected(true)
    assert(same(edge(S.categories[rows[2]].box), C.pink) and textIs(rows[2].ButtonText, C.text), 'selection')
    rows[1]:CheckHighlightTitle()
    assert(textIs(rows[1].ButtonText, C.violet), 'the stock gold came back')
    assert(rows[1].CollapseButton.Icon.alpha == 0, 'stock arrow kept')
    rows[1].CollapseButton:UpdateCollapsedState(true)
    rows[1].CollapseButton:UpdateCollapsedState(false)
""" + QUIET)

case("challenges: done, account wide and selected are told, icon and shield stay", PRE + """
    local rows = W.ChallengesPage.DetailPane.ScrollBox.rows
    local a, b = rows[1], rows[2]
    assert(a.Background.alpha == 0 and a.TitleBar.alpha == 0 and a.Icon.frame.alpha == 0, 'card art kept')
    assert(a.Icon.texture.alpha == 1 and a.Shield.Icon.alpha == 1 and a.Shield.Check.alpha == 1, 'data art held')
    assert(same(S.cards[a].led.t.color, C.cyan) and same(S.cards[b].led.t.color, C.dim), 'done edge')
    assert(same(S.cards[a].rule.color, C.violet) and same(S.cards[b].rule.color, C.cyan), 'account wide rule')
    assert(textIs(a.Label, C.text) and textIs(b.Label, C.muted), 'label colours')
    b.SelectedOverlay:SetShown(true); b:RefreshStateArt()
    assert(same(edge(S.cards[b].box), C.pink) and textIs(b.Label, C.text), 'selection')
    b.completed, b.accountWide = true, false; b.SelectedOverlay:SetShown(false); b:RefreshStateArt()
    assert(same(S.cards[b].led.t.color, C.cyan) and same(S.cards[b].rule.color, C.violet), 'a recycled card kept its old state')
""" + QUIET)

case("criteria: rows are met as the pool hands them out, a counted one shows only its bar", PRE + """
    local o = LegacyChallengeObjectives
    o:Display()
    assert(S.criteria[o.r1] and S.criteria[o.r2], 'rows not met')
    assert(o.r1.Background.alpha == 0 and o.r1.Check.alpha == 1, 'art')
    assert(same(edge(S.criteria[o.r1]), C.cyan) and same(edge(S.criteria[o.r2]), C.dim), 'done edge')
    o.r2:Init(false, true)
    assert(S.criteria[o.r2].fill.color[4] == 0 and o.r2.ProgressBar.fill.alpha == 1, 'counted row')
""" + QUIET)

case("tree: the picker follows the chosen tree, the plates replace the stock ones", PRE + """
    local tree = W.TreePage
    local b = tree.LegacyTreeSelectionPanel.treeButtons
    assert(b[1].Background.alpha == 0 and b[1].Icon.alpha == 1 and b[1].Ring.alpha == 1, 'art')
    assert(same(edge(S.trees[b[1]].box), C.pink) and same(edge(S.trees[b[2]].box), C.dim), 'pick')
    b[1]:SetChecked(false); b[1]:RefreshSelectionVisuals(); b[2]:SetChecked(true); b[2]:RefreshSelectionVisuals()
    assert(same(edge(S.trees[b[2]].box), C.pink) and same(edge(S.trees[b[1]].box), C.dim), 'pick not followed')
    assert(tree.LegacyTreePointSummary.Border.alpha == 0 and tree.LegacyTreeTraitPanel.SpentPointsFrame.Background.alpha == 0, 'plates')
""" + QUIET)

case("a second build adds nothing", PRE + """
    W.RewardTrackPage.LegacyRewardProgressFrame:Init()
    local card, row = W.ChallengesPage.DetailPane.ScrollBox.rows[1], W.ChallengesPage.CategoryList.ScrollBox.rows[1]
    local n, m, t = #{ card:GetRegions() }, #{ row:GetRegions() }, #{ W.TreePage.LegacyTreePointSummary:GetRegions() }
    FS.LegacySkin.Build(); FS.LegacySkin.Build()
    assert(#{ card:GetRegions() } == n and #{ row:GetRegions() } == m and #{ W.TreePage.LegacyTreePointSummary:GetRegions() } == t, 'grew')
""" + QUIET)

case("a client without the window stays quiet", """
    LegacySystemFrame, LegacyChallengeObjectives = nil, nil
    Fire('PLAYER_ENTERING_WORLD'); FlushTimers(); FS.LegacySkin.Build()
""" + QUIET)

if __name__ == "__main__":
    raise SystemExit(H.main("legacy skin", {}))
