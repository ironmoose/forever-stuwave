-- Forever STUwave: Legacy
-- The inside of the Legacy window (LegacySystemFrame, Blizzard_LegacySystem, loaded on demand): the reward track, the challenges and
-- the legacy tree. The window shell, the search box, the filter, the scroll bars and the text buttons come from Panels.lua and the
-- controls sweep; this file adds what is Legacy's own:
--
--   * the three side tabs (the page tab restyle every window shares) and the stone backgrounds of the pages;
--   * the reward track: the cards, their icon frames and the level plate of each, cyan once earned and dim before;
--   * the challenges: the category rows, the challenge cards (a cyan edge bar when done, a cyan title rule on an account wide one) and
--     the criteria and progress bars inside an open card;
--   * the tree: the tree picker down the left, the point summary and the spent points plate.
--
-- Skin only: art is held at alpha 0 (FS.HeldArt) and post-hooks repaint, no script, size, parent or anchor of a stock object is
-- written. The talent nodes of the tree keep their stock art, their frames carry the state of the node; the shields are kept, they
-- are the picture of a legacy point.

local _, FS = ...

local HeldArt, PanelSkins, Kit, Char, G, Col = FS.HeldArt, FS.PanelSkins, FS.ControlKit, FS.CharacterSkin, FS.GroupSkin, FS.CollectionsSkin
if not (HeldArt and PanelSkins and Kit and Char and G and PanelSkins.RequireExport(Col and Col.Pin and Col.Bar,
    "Legacy.lua disabled: FS.CollectionsSkin missing")) then return end

local Legacy = {}
FS.LegacySkin = Legacy

local C, Region, Pin, IconRing, Maps = G.C, G.Region, Col.Pin, Col.IconRing, Col.Maps
local Try, Plain = Kit.Try, Kit.Plain
local function Step(name, fn, ...) return G.Step("legacy", name, fn, ...) end

local S = { rewards = G.Weak(), categories = G.Weak(), cards = G.Weak(), criteria = G.Weak(), trees = G.Weak(), plates = G.Weak(), done = {} }
Legacy.state = S

local function Shown(region)
    return type(region) == "table" and Try(region.IsShown, region) == true
end

-- A small plate behind a number, `w` by `h` px centred on `ref`. Its fill is lifted over the card's own fill and edge.
local function Plate(host, ref, w, h)
    local seat = host:CreateTexture(nil, "BACKGROUND")
    Kit.Place(seat, ref, 0, 0, w, h, "CENTER", "CENTER", host)
    local box = Char.Box(host, "OVERLAY", seat)
    if box.fill.SetDrawLayer then box.fill:SetDrawLayer("ARTWORK", 6) end
    return box
end

local function HoldPage(page)
    if type(page) ~= "table" or S.done[page] then return end
    S.done[page] = true
    HeldArt.Hold(page.Background)
    local divider = Region(page, "VerticalDivider")
    if divider then
        G.HoldRegions(divider)
        local line = Kit.Rect(divider, 0, 0, 1, 10, C.dim, 1, "BACKGROUND", 1)
        line:ClearAllPoints()
        line:SetPoint("TOP", divider, "TOP", 0, 0)
        line:SetPoint("BOTTOM", divider, "BOTTOM", 0, 0)
    end
end

-------------------------------------------------------------------------------
-- The reward track
-------------------------------------------------------------------------------

local function PaintReward(card)
    local rec = S.rewards[card]
    if not rec then return end
    local earned = Shown(card.EarnedCheckmark)
    local hover = rec.state and rec.state.hover
    Char.PaintBox(rec.box, earned and C.row or C.ink, 1, hover and C.cyan or (earned and C.violet or C.dim), 1, hover and 2 or 1)
    Char.PaintBox(rec.plate, C.ink, 1, earned and C.cyan or C.dim, 1, 1)
end

local function SkinReward(card)
    if type(card) ~= "table" or type(card.CreateTexture) ~= "function" then return end
    if S.rewards[card] then PaintReward(card) return end
    G.HoldKeys(card, { "RewardCardBG", "Highlight", "LevelSquare", "IconBorder" })
    local rec = { box = Char.Box(card, "BORDER") }
    S.rewards[card] = rec
    IconRing(card, card.Icon)
    rec.plate = Plate(card, card.LevelSquare or card, 44, 22)
    Pin(card.Level, card, 12, Col.Pick)
    Pin(card.RewardName, card, 12, Col.Pick)
    rec.state = Kit.Track(card, PaintReward)
    Kit.HookFunc(card, "Refresh", PaintReward)
    PaintReward(card)
end

local function SkinRewards(page)
    local track = Region(page, "LegacyRewardProgressFrame")
    if not track then return end
    local elements = type(track.GetElements) == "function" and Try(track.GetElements, track)
    for _, card in ipairs(type(elements) == "table" and elements or {}) do Step("reward card", SkinReward, card) end
    if not S.done[track] then
        S.done[track] = true
        Col.PagerKey(track.LeftButton, "<")
        Col.PagerKey(track.RightButton, ">")
        Kit.HookFunc(track, "Init", function() SkinRewards(page) end)
    end
end

local function SkinTrackPage(page)
    if not page then return end
    HoldPage(page)
    HeldArt.Hold(page.ProgressBarBackground)
    Col.Bar(Region(page, "LegacyRewardProgressBar"))
    Pin(page.Points, page, 22, Maps.Text)
    Pin(page.PointsLabel, page, 13, Maps.Muted)
    SkinRewards(page)
end

-------------------------------------------------------------------------------
-- Challenges: the category list
-------------------------------------------------------------------------------

-- A plus (closed) or a minus (open) in place of the stock collapse arrow.
local function SkinCollapse(btn)
    if type(btn) ~= "table" or S.done[btn] or type(btn.CreateTexture) ~= "function" then return end
    S.done[btn] = true
    HeldArt.HoldButton(btn)
    local bar = btn:CreateTexture(nil, "OVERLAY", nil, 7)
    local post = btn:CreateTexture(nil, "OVERLAY", nil, 7)
    for _, t in ipairs({ bar, post }) do t:SetColorTexture(C.cyan[1], C.cyan[2], C.cyan[3], 1) end
    Kit.Place(bar, btn, 0, 0, 10, 2, "CENTER", "CENTER", btn)
    Kit.Place(post, btn, 0, 0, 2, 10, "CENTER", "CENTER", btn)
    local function paint() post:SetShown(btn.collapsed == true) end
    Kit.HookFunc(btn, "UpdateCollapsedState", function(_, collapsed)
        if type(collapsed) == "boolean" then post:SetShown(collapsed) else paint() end
    end)
    paint()
end

local function PaintCategory(row)
    local rec = S.categories[row]
    if not rec then return end
    local parent, sel = row.collapsable == true, row.selected == true
    local hover = rec.state and rec.state.hover
    Char.PaintBox(rec.box, (parent or sel) and C.band or C.ink, 1, sel and C.pink or (hover and C.cyan or C.dim), 1, 1)
    local label = row.ButtonText
    if type(label) == "table" then Kit.Recolor(label, sel and C.text or (hover and C.cyan or (parent and C.violet or C.muted))) end
end

local function SkinCategory(row)
    if type(row) ~= "table" or Kit.TypeOf(row) ~= "Button" then return end
    if S.categories[row] then PaintCategory(row) return end
    HeldArt.HoldButton(row, { [row.NotificationIcon or false] = true })
    local rec = { box = Char.Box(row, "BORDER") }
    S.categories[row] = rec
    G.Mono(row.ButtonText, row, 12, C.muted)
    SkinCollapse(Region(row, "CollapseButton"))
    rec.state = Kit.Track(row, PaintCategory)
    for _, m in ipairs({ "SetSelected", "CheckHighlightTitle" }) do Kit.HookFunc(row, m, PaintCategory) end
    PaintCategory(row)
end

-------------------------------------------------------------------------------
-- Challenges: the cards
-------------------------------------------------------------------------------

local CARD_ART = { "Background", "BackgroundTop", "BackgroundMiddle", "BackgroundBottom", "SelectedOverlay", "TitleBar" }

local function PaintChallenge(card)
    local rec = S.cards[card]
    if not rec then return end
    local done, sel = card.completed == true, Shown(card.SelectedOverlay)
    local hover = rec.state and rec.state.hover
    Char.PaintBox(rec.box, (done or sel) and C.row or C.ink, 1, sel and C.pink or (hover and C.cyan or C.dim), 1, sel and 2 or 1)
    rec.led.Paint(done and C.cyan or C.dim, 1)
    local rule = card.accountWide and C.cyan or C.violet
    rec.rule:SetColorTexture(rule[1], rule[2], rule[3], (done or sel) and 0.8 or 0.35)
end

local function SkinChallenge(card)
    if type(card) ~= "table" or type(card.CreateTexture) ~= "function" or type(card.TitleBar) ~= "table" then return end
    if S.cards[card] then PaintChallenge(card) return end
    G.HoldKeys(card, CARD_ART)
    local rec = { box = Char.Box(card, "BORDER"), led = G.Bar(card, C.dim, 3, 0) }
    S.cards[card] = rec
    rec.rule = card:CreateTexture(nil, "ARTWORK", nil, 1)
    rec.rule:SetPoint("BOTTOMLEFT", card.TitleBar, "BOTTOMLEFT", 70, 4)
    rec.rule:SetPoint("BOTTOMRIGHT", card.TitleBar, "BOTTOMRIGHT", 0, 4)
    rec.rule:SetHeight(Kit.U(card, 1))
    Pin(card.Label, card, 14, Col.Pick)
    Pin(card.Description, card, 11, Col.Pick)
    Pin(card.HiddenDescription, card, 11, Col.Pick)
    if type(card.PlusMinus) == "table" then
        pcall(card.PlusMinus.SetDesaturated, card.PlusMinus, true)
        pcall(card.PlusMinus.SetVertexColor, card.PlusMinus, C.cyan[1], C.cyan[2], C.cyan[3])
    end
    local icon = Region(card, "Icon")
    if icon then
        HeldArt.Hold(icon.frame)
        IconRing(icon, icon.texture)
    end
    local shield = Region(card, "Shield")
    if shield then
        HeldArt.Hold(shield.CheckBackground)
        Pin(shield.Points, shield, 13, Maps.Text)
        Pin(shield.DateCompleted, shield, 10, Maps.Muted)
    end
    PanelSkins.SweepControls(card)
    if Region(card, "Tracked") then Pin(card.Tracked.Text, card.Tracked, 10, Maps.Muted) end
    rec.state = Kit.Track(card, PaintChallenge)
    for _, m in ipairs({ "RefreshStateArt", "Saturate", "Desaturate" }) do Kit.HookFunc(card, m, PaintChallenge) end
    PaintChallenge(card)
end

local function PaintCriteria(row)
    local rec = S.criteria[row]
    if not rec then return end
    local plain = row.showingProgress ~= true
    Char.PaintBox(rec, C.ink, plain and 1 or 0, Shown(row.Check) and C.cyan or C.dim, plain and 1 or 0, 1)
end

local function SkinCriteria(row)
    if type(row) ~= "table" or type(row.CreateTexture) ~= "function" then return end
    if not S.criteria[row] then
        G.HoldKeys(row, { "Background", "ProgressBarBackground" })
        S.criteria[row] = Char.Box(row, "BORDER")
        Pin(row.Name, row, 10, Col.Pick)
        Col.Bar(Region(row, "ProgressBar"))
        Kit.HookFunc(row, "Init", PaintCriteria)
    end
    PaintCriteria(row)
end

-- The criteria of the open card: one shared frame that is moved from card to card, its rows drawn from a pool on every Display.
local function SweepCriteria(frame)
    local pool = type(frame) == "table" and frame.criteriaPool
    if type(pool) ~= "table" or type(pool.EnumerateActive) ~= "function" then return end
    for row in pool:EnumerateActive() do Step("criteria", SkinCriteria, row) end
end

local function SkinChallengesPage(page)
    if not page then return end
    HoldPage(page)
    local list, detail, summary = Region(page, "CategoryList"), Region(page, "DetailPane"), Region(page, "LegacyChallengePointSummary")
    if summary then
        HeldArt.Hold(summary.ProgressBarBackground)
        Col.Bar(Region(summary, "PointsBar"))
        if Region(summary, "Shield") then Pin(summary.Shield.Points, summary.Shield, 13, Maps.Text) end
    end
    if list then
        Pin(list.NoResultsText, list, 12, Maps.Muted)
        G.Rows(Region(list, "ScrollBox"), SkinCategory)
    end
    if detail then G.Rows(Region(detail, "ScrollBox"), SkinChallenge) end
    local objectives = G.Named("LegacyChallengeObjectives")
    if objectives and not S.done[objectives] then
        S.done[objectives] = true
        Kit.HookFunc(objectives, "Display", SweepCriteria)
        SweepCriteria(objectives)
    end
end

-------------------------------------------------------------------------------
-- The tree
-------------------------------------------------------------------------------

local function TintRing(btn, color)
    local ring = btn.Ring
    if type(ring) ~= "table" or type(ring.SetVertexColor) ~= "function" then return end
    pcall(ring.SetDesaturated, ring, true)
    pcall(ring.SetVertexColor, ring, color[1], color[2], color[3])
end

local function PaintTree(btn)
    local rec = S.trees[btn]
    if not rec then return end
    local sel = Try(btn.GetChecked, btn) == true
    local hover = rec.state and rec.state.hover
    local edge = sel and C.pink or (hover and C.cyan or C.dim)
    Char.PaintBox(rec.box, sel and C.band or C.ink, 1, edge, 1, sel and 2 or 1)
    TintRing(btn, sel and C.pink or (hover and C.cyan or C.violet))
end

local function SkinTree(btn)
    if type(btn) ~= "table" or type(btn.CreateTexture) ~= "function" then return end
    if not S.trees[btn] then
        G.HoldKeys(btn, { "Background", "SelectedGlow" })
        local rec = { box = Char.Box(btn, "BORDER", btn.Background) }
        S.trees[btn] = rec
        rec.state = Kit.Track(btn, PaintTree)
        for _, m in ipairs({ "RefreshSelectionVisuals", "SetChecked" }) do Kit.HookFunc(btn, m, PaintTree) end
    end
    PaintTree(btn)
end

local function SkinTreePage(page)
    if not page then return end
    HoldPage(page)
    local picker, summary, panel = Region(page, "LegacyTreeSelectionPanel"), Region(page, "LegacyTreePointSummary"), Region(page, "LegacyTreeTraitPanel")
    if picker then
        local function sweep()
            for _, btn in ipairs(type(picker.treeButtons) == "table" and picker.treeButtons or {}) do Step("tree button", SkinTree, btn) end
        end
        sweep()
        if not S.done[picker] then
            S.done[picker] = true
            Kit.HookFunc(picker, "RefreshTreeButtons", sweep)
        end
    end
    if summary and not S.plates[summary] then
        HeldArt.Hold(summary.Border)
        S.plates[summary] = Char.Box(summary, "BORDER", summary.Border)
        Char.PaintBox(S.plates[summary], C.band, 1, C.violet, 1, 1)
        Pin(summary.AvailablePointsLabel, summary, 13, Maps.Text)
        if Region(summary, "Shield") then Pin(summary.Shield.Points, summary.Shield, 13, Maps.Text) end
    end
    if not panel then return end
    Pin(panel.SelectedTreeLabel or (Region(panel, "SelectedTreeIcon") and panel.SelectedTreeIcon.SelectedTreeLabel), panel, 18, Maps.Cyan)
    if Region(panel, "SelectedTreeIcon") then TintRing(panel.SelectedTreeIcon, C.violet) end
    local spent = Region(panel, "SpentPointsFrame")
    if spent and not S.plates[spent] then
        HeldArt.Hold(spent.Background)
        S.plates[spent] = Plate(spent, spent, 44, 24)
        Char.PaintBox(S.plates[spent], C.ink, 1, C.violet, 1, 1)
        Pin(spent.Text, spent, 14, Maps.Text)
    end
end

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------

local function Build()
    local frame = G.Named("LegacySystemFrame")
    if not frame then return end
    for _, tab in ipairs(type(frame.Tabs) == "table" and frame.Tabs or {}) do Step("side tab", G.SideTab, tab) end
    Step("reward track", SkinTrackPage, Region(frame, "RewardTrackPage"))
    Step("challenges", SkinChallengesPage, Region(frame, "ChallengesPage"))
    Step("tree", SkinTreePage, Region(frame, "TreePage"))
    if frame.fsLegacySkin then return end
    frame.fsLegacySkin = true
    local function later() Kit.Later(function() PanelSkins.DeferCombat(Legacy.Build) end) end
    Kit.HookScript(frame, "OnShow", later)
    Kit.HookFunc(frame, "SelectPage", later)
end
Legacy.Build = Build

PanelSkins.RegisterInspect("Legacy", { { name = "LegacySystemFrame", guard = "fsLegacySkin" } })
PanelSkins.DeferCombat(Build)
PanelSkins.WatchAddonLoad(function() PanelSkins.DeferCombat(Build) end)
