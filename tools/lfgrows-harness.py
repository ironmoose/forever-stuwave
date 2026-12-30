#!/usr/bin/env python3
"""Runs the real Modules/Skins/LookingForGroup.lua with the real shared kits (tools/charskin_support.py) against a mock group finder.

tools/lfgskin-harness.py pins the window chrome, the text buttons, the scroll bar and the category rings against a stub of the
shared skins. This one adds what needs the real kits: the Browse page's result rows become ink cards (stock row art held, labels in
mono, the role icons kept, a row the pool makes later skinned too), the controls sweep reaches the window, the scroll bar sweep never
does (the Listing activity bar stays stock), and no script or attribute is written on a Blizzard widget. It also pins the
stock shell of this client: the metal frame, portrait ring, tile streaks, stone backdrop and category cover held by atlas
however deep they sit, the gold role ring tinted with the glyph kept, each page's plain fill held (our panel fill is not), and
the three side tabs wearing the character window's page tab restyle, the light following a new pick. Run
`python3 tools/lfgrows-harness.py [--png debug/lfg]`. The mock is NOT the real client.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charskin_support import Harness  # noqa: E402

BLIZZARD = r"""
local blz, tex, fstring = BLZ.blz, BLZ.tex, BLZ.fstring
local build = BuildBlizzard
FILTER = "Filter"

local function resultRow(parent, y, name, comment, locked)
    local b = blz("Button", nil, parent, 330, 40, "TOPLEFT", 0, -y)
    b.Background = tex(b, nil, "BACKGROUND")
    b.Highlight = tex(b, nil, "HIGHLIGHT")
    b.Name = fstring(b, nil, name, 12, { 1, 0.82, 0, 1 })
    b.Name.points[1] = { point = "TOPLEFT", rel = b, relPoint = "TOPLEFT", x = 8, y = -6 }
    b.Comment = fstring(b, nil, comment, 11, { 0.7, 0.7, 0.7, 1 })
    b.Comment.points[1] = { point = "TOPLEFT", rel = b, relPoint = "TOPLEFT", x = 8, y = -22 }
    b.TankIcon = tex(b, nil, "ARTWORK"); b.TankIcon.w, b.TankIcon.h = 16, 16
    b.TankIcon.points[1] = { point = "RIGHT", rel = b, relPoint = "RIGHT", x = -8, y = 0 }
    b.scripts.OnClick = function() end
    b.scripts.OnEnter = function() end
    b.LockHighlight = function(self) self.locked = true end
    b.UnlockHighlight = function(self) self.locked = false end
    parent.rows[#parent.rows + 1] = b
    return b
end

function BuildBlizzard()
    build()
    for k in pairs(_G) do
        if type(k) == "string" and (k:find("^LFG") or k:find("^Blizzard_Group")) then _G[k] = nil end
    end
    local win = blz("Frame", "LFGParentFrame", UIParent, 420, 500)
    win.points[1] = { point = "TOPLEFT", rel = UIParent, relPoint = "TOPLEFT", x = 100, y = -80 }
    win.shown = false
    tex(win, "LFGParentFramePortrait", "ARTWORK")
    local close = blz("Button", "LFGParentFrameCloseButton", win, 15, 15, "TOPRIGHT", -6, -4)
    tex(close, nil, "BACKGROUND")
    win.CloseButton = close
    local browse = blz("Frame", "LFGBrowseFrame", win, 420, 480, "TOPLEFT", 0, -20)
    tex(browse, "LFGBrowseFrameBg", "BACKGROUND")
    tex(browse, "LFGBrowseFrameBackgroundArt", "BACKGROUND")
    local box = blz("Frame", "LFGBrowseFrameScrollBox", browse, 350, 320, "TOPLEFT", 10, -90)
    box.rows = {}
    box.ForEachFrame = function(self, fn) for _, r in ipairs(self.rows) do fn(r) end end
    box.Update, box.FullUpdate, box.SetDataProvider = function() end, function() end, function() end
    resultRow(box, 0, "Deadmines run", "need tank", false)
    resultRow(box, 44, "Wailing Caverns", "all welcome", false)
    local listing = blz("Frame", "LFGListingFrame", win, 420, 480, "TOPLEFT", 0, -20)
    listing.shown = false
    tex(listing, "LFGListingFrameBg", "BACKGROUND")
    local who = blz("Frame", "LFGWhoListFrame", win, 420, 480, "TOPLEFT", 0, -20)
    who.shown = false
    tex(who, "LFGWhoListFrameBg", "BACKGROUND")
    -- a player of the Who list (class colour written before the skin meets the row), the search key and the Browse page's keys
    who.ScrollBox = blz("Frame", nil, who, 350, 320, "TOPLEFT", 10, -90)
    who.ScrollBox.rows = {}
    who.ScrollBox.ForEachFrame, who.ScrollBox.Update = box.ForEachFrame, function() end
    WHO = resultRow(who.ScrollBox, 0, "Thrall", "x", false)
    WHO.Selected = tex(WHO, nil, "BACKGROUND"); WHO.Selected.shown = false
    WHO.Class = fstring(WHO, nil, "Shaman", 12, { 0, 0.44, 0.87, 1 })
    local function key(name, parent)
        local b = blz("Button", name, parent, 32, 32, "TOPRIGHT", -20, -20)
        b.NormalTexture, b.Icon = tex(b, nil, "ARTWORK"), tex(b, nil, "ARTWORK")
        b.scripts.OnClick = function() end
        return b
    end
    WHO.InviteButton = key(nil, WHO)
    who.WhoSearch = key(nil, who)
    key("LFGBrowseFrameRefreshButton", browse); key("LFGBrowseFrameOptionsButton", browse)
    local category = blz("Button", nil, listing, 300, 46, "TOP", 0, -100)
    category.Label = fstring(category, nil, "Dungeons", 16, { 1, 0.82, 0, 1 })
    blz("Frame", "LFGListingFrameCategoryView", listing, 300, 300).CategoryButtons = { category }
    LFGActivityEntry = fstring(UIParent, nil, "", 12, { 1, 0.82, 0, 1 })
    -- a scroll bar the listing page owns: must stay stock
    local bar = blz("Frame", "LFGListingFrameActivityViewScrollBar", listing, 12, 300, "TOPRIGHT", -4, -60)
    bar.Track = blz("Frame", nil, bar, 12, 300)

    -- this client's shell (the atlas names EllesmereUI's WoW Forever skin of this window reads): the metal frame on a border
    -- child, the portrait ring, the tile streaks, the stone backdrop two levels down, a category button cover
    local atex = BLZ.atex
    local border = blz("Frame", nil, win, 420, 500)
    local roles = blz("Frame", nil, listing, 400, 60, "TOPLEFT", 10, -40)
    local roleButton = blz("Button", nil, roles, 40, 40)
    local stone = blz("Frame", nil, roles, 400, 60)
    SHELL = {
        atex(border, nil, "BORDER", "UI-Frame-Metal-CornerTopLeft"),
        atex(border, nil, "BORDER", "UI-Frame-PortraitMetal-CornerTopLeft"),
        atex(win, nil, "BACKGROUND", "_UI-Frame-TopTileStreaks"),
        atex(stone, nil, "BACKGROUND", "groupfinder-stat-stonebg"),
        atex(listing, nil, "ARTWORK", "groupfinder-button-cover"),
    }
    ROLE_RING = atex(roleButton, nil, "BACKGROUND", "groupfinder-roleicon-background")
    ROLE_GLYPH = atex(roleButton, nil, "ARTWORK", "groupfinder-icon-role-large-tank")
    -- the page's plain grey fill (no atlas), and atlas art of the page that is information, not shell
    LISTING_FILL = tex(listing, nil, "BACKGROUND")
    LISTING_ICON = atex(listing, nil, "BACKGROUND", "groupfinder-icon-quest")
    -- the three common side tabs, by their key on the window; the first one picked
    SIDE = {}
    for i, key in ipairs({ "ListingTab", "BrowsingTab", "WhoListingTab" }) do
        local tab = blz("Button", nil, win, 40, 40, "TOPRIGHT", 44, -40 - (i - 1) * 50)
        tab.Background = atex(tab, nil, "BACKGROUND", "common-sidetab")
        tab.TabGlow = atex(tab, nil, "OVERLAY", "common-sidetab-glow")
        tab.SelectedTexture = atex(tab, nil, "OVERLAY", "common-sidetab-selected")
        tab.SelectedTexture.shown = i == 1
        tab.Icon = tex(tab, nil, "ARTWORK")
        win[key] = tab
        SIDE[i] = tab
    end
end
if not Obj.GetDrawLayer then function Obj:GetDrawLayer() return self.layer, 0 end end
"""

H = Harness({
    "ButtonSkins": "Core/ButtonSkins.lua",
    "ScrollBarSkins": "Core/ScrollBarSkins.lua",
    "Character": "Modules/Skins/Character.lua",
    "Commerce": "Modules/Skins/Commerce.lua",
    "GroupKit": "Modules/Skins/GroupKit.lua",
    "Collections": "Modules/Skins/Collections.lua",
    "LookingForGroup": "Modules/Skins/LookingForGroup.lua",
}, BLIZZARD)
case = H.case

SHOW = "Fire('PLAYER_ENTERING_WORLD'); LFGParentFrame:Show(); FlushTimers()"

case("browse rows: each result is an ink card, the stock row art held, the labels mono, the role icon and clicks kept", f"""
    {SHOW}
    local G = FS.GroupSkin
    for i, r in ipairs(LFGBrowseFrameScrollBox.rows) do
        assert(G.cards[r], 'row ' .. i .. ' not carded')
        assert(r.Background.alpha == 0 and r.Highlight.alpha == 0, 'stock row art kept on row ' .. i)
        assert(r.Name.fontPath ~= 'stock.ttf' and r.Comment.fontPath ~= 'stock.ttf', 'labels not mono on row ' .. i)
        assert(r.TankIcon.alpha == 1, 'role icon held on row ' .. i)
        assert(r.scripts.OnClick and r.scripts.OnEnter, 'click lost on row ' .. i)
    end
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("who list: a player is a card, the class colour is kept, the pick and a stock colour written later are followed", f"""
    {SHOW}
    local G = FS.GroupSkin
    local C = G.C
    local rec = G.cards[WHO]
    assert(rec and G.squares[WHO.InviteButton] and WHO.InviteButton.scripts.OnClick, 'row or invite key')
    local r, g, b = WHO.Class:GetTextColor()
    assert(r == 0 and math.abs(b - 0.87) < 0.01, 'class colour lost')
    WHO.Name:SetTextColor(1, 0.82, 0)
    r, g, b = WHO.Name:GetTextColor()
    assert(math.abs(r - C.text[1]) < 0.01 and math.abs(b - C.text[3]) < 0.01, 'gold came back')
    WHO.Selected:Show()
    assert(rec.selected, 'pick not followed')
    WHO.Selected:Hide()
    assert(not rec.selected, 'pick kept')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("keys and labels: search, refresh and gear are square keys, categories and activity names in our font", f"""
    {SHOW}
    local G = FS.GroupSkin
    for i, k in ipairs({{ LFGWhoListFrame.WhoSearch, LFGBrowseFrameRefreshButton, LFGBrowseFrameOptionsButton }}) do
        assert(G.squares[k] and k.NormalTexture.alpha == 0 and k.Icon.alpha ~= 0 and k.scripts.OnClick, 'key ' .. i)
    end
    local label = LFGListingFrameCategoryView.CategoryButtons[1].Label
    assert(label.fontPath ~= 'stock.ttf' and LFGActivityEntry.fontPath ~= 'stock.ttf', 'stock font kept')
    local r = label:GetTextColor()
    assert(math.abs(r - G.C.text[1]) < 0.01, 'category still gold')
""")

case("browse rows: a row the pool makes later is carded when the list updates", f"""
    {SHOW}
    local box = LFGBrowseFrameScrollBox
    local late = box.rows[1]
    local extra = CreateFrame('Button', nil, box)
    extra.Background = extra:CreateTexture(nil, 'BACKGROUND')
    extra.Background.blizz = true
    box.rows[#box.rows + 1] = extra
    box:Update()
    assert(FS.GroupSkin.cards[extra], 'late row not carded')
""")

case("browse rows: hover and selection light the edge", f"""
    {SHOW}
    local r = LFGBrowseFrameScrollBox.rows[1]
    local rec = FS.GroupSkin.cards[r]
    local idle = rec.box.edges[1].color
    local idleB = idle[3]
    r:RunScript('OnEnter')
    assert(rec.box.edges[1].color[3] > idleB or rec.box.edges[1].color[2] > idle[2], 'hover did not light the edge')
    r:RunScript('OnLeave')
    r:LockHighlight()
    assert(rec.selected, 'selection not followed')
""")

case("the controls sweep reaches the window and the scroll bar sweep never does", f"""
    {SHOW}
    local sweeps, bars = 0, 0
    local P = FS.PanelSkins
    local controls, scroll = P.SweepControls, P.SweepScrollBars
    P.SweepControls = function(frame) if frame == LFGParentFrame then sweeps = sweeps + 1 end return controls(frame) end
    P.SweepScrollBars = function(frame) if frame == LFGParentFrame or frame == LFGListingFrame then bars = bars + 1 end return scroll(frame) end
    Fire('PLAYER_ENTERING_WORLD'); FlushTimers()
    assert(sweeps >= 1, 'controls not swept')
    assert(bars == 0, 'scroll bars swept: ' .. bars)
    assert(not (FS.ScrollBarSkins.Parts and FS.ScrollBarSkins.Parts(LFGListingFrameActivityViewScrollBar)), 'activity bar skinned')
""")

case("shell: the metal frame, portrait ring, streaks, stone and cover are held by atlas however deep; the role ring is tinted, the glyph kept", f"""
    {SHOW}
    for i, t in ipairs(SHELL) do assert(t.alpha == 0, 'shell piece ' .. i .. ' (' .. t.atlas .. ') not held') end
    local dim = FS.GroupSkin.C.dim
    assert(ROLE_RING.alpha ~= 0 and ROLE_RING.vertex and math.abs(ROLE_RING.vertex[3] - dim[3]) < 1e-6, 'role ring not tinted')
    assert(ROLE_GLYPH.alpha ~= 0 and not ROLE_GLYPH.vertex, 'role glyph touched')
    assert(LISTING_ICON.alpha ~= 0, 'an information atlas was held')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("page fills: the plain grey fill of a page is held, our own panel fill is not", f"""
    {SHOW}
    assert(LISTING_FILL.alpha == 0, 'page fill kept')
    local ours = 0
    for _, r in ipairs(LFGParentFrame.regions) do
        if r.layer == 'BACKGROUND' and type(r.path) == 'string' and r.path:find('AddOns', 1, true) then
            ours = ours + 1
            assert(r.alpha ~= 0, 'our panel fill was held')
        end
    end
    assert(ours > 0, 'no panel fill of ours on the window')
""")

case("side tabs: the gold art held, the icon kept, the picked tab lit and the light follows a new pick", f"""
    {SHOW}
    local tabs = FS.CharacterSkin.state.tabs
    for i, tab in ipairs(SIDE) do
        assert(tabs[tab], 'side tab ' .. i .. ' not skinned')
        assert(tab.Background.alpha == 0 and tab.TabGlow.alpha == 0 and tab.SelectedTexture.alpha == 0, 'gold art kept on tab ' .. i)
        assert(tab.Icon.alpha ~= 0, 'icon held on tab ' .. i)
    end
    local function edge(tab) local c = tabs[tab].box.edges[1].color; return c[1], c[2], c[3] end
    local r1, g1, b1 = edge(SIDE[1])
    local r2, g2, b2 = edge(SIDE[2])
    assert(r1 ~= r2 or g1 ~= g2 or b1 ~= b2, 'picked tab not lit apart from the others')
    SIDE[1].SelectedTexture:Hide(); SIDE[2].SelectedTexture:Show()
    local r3, g3, b3 = edge(SIDE[2])
    assert(r3 == r1 and g3 == g1 and b3 == b1, 'the light did not follow the new pick')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("a client without the shared group kit still gets the chrome and logs nothing", f"""
    FS = Load({{ 'Theme', 'Layout', 'HeldArt', 'PanelSkins', 'ControlKit', 'ItemSlotSkins', 'TabSkins', 'ButtonSkins', 'ScrollBarSkins', 'LookingForGroup' }})
    Fire('PLAYER_ENTERING_WORLD'); LFGParentFrame:Show(); FlushTimers()
    assert(LFGParentFramePortrait.shown == false or LFGParentFramePortrait.alpha == 0, 'chrome not applied')
    assert(not FS.GroupSkin, 'group kit should be absent')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

SCENES = {
    "lfg": "Fire('PLAYER_ENTERING_WORLD'); LFGParentFrame:Show(); LFGBrowseFrameScrollBox.rows[2]:LockHighlight(); FlushTimers(); return DumpOps({ LFGParentFrame })",
}

if __name__ == "__main__":
    raise SystemExit(H.main("lfg rows", SCENES))
