-- Forever STUwave: Looking For Group
-- SKIN ONLY. Blizzard's group finder window (the eye window with the Listing, Browse and Who pages), built
-- by the load-on-demand Blizzard_GroupFinder_VanillaStyle: LFGParentFrame holds LFGListingFrame (the role
-- row, the Dungeons / Quests & Zones / Custom category buttons, Back and List Self), LFGBrowseFrame (the
-- category and activity dropdowns, the results list, Send Message and Group Invite) and LFGWhoListFrame (the
-- search box and the Filter button). The names below are the ones in the 16001 globals dump; the window's
-- source is not among the reference trees, so anything reached through a field key is feature-detected and
-- the rest is found by its global name or its label.
--
-- Its buttons run protected group flows (list yourself, apply, invite, message), so nothing here ever
-- replaces, re-parents, re-anchors, SetScripts or SetAttributes a Blizzard object: the panel chrome is
-- Theme.SkinPanel (art held hidden, our fill, border, title band and the shared X), the text buttons are
-- FS.ButtonSkins.SkinTextButton (textures, font objects and post-hooks), and the rest is Hide() on the
-- art of the three pages, re-hidden by PanelSkins.HideNamed when a page is shown again.
--
-- The Browse page's results scroll bar wears the shared scroll bar skin (FS.ScrollBarSkins). The Listing page's
-- activity list bar (LFGListingFrameActivityViewScrollBar) is left stock on purpose: ElvUI's TBC skin of this
-- window has a skin on that one commented out as confirmed to taint the group finder, and nothing here can show
-- ours would not.
--
-- The window's dropdowns (Category, Filter by activity and role), the Who page's search box and the role check boxes wear the
-- shared controls kit (PanelSkins.SweepControls, controls only: the scroll bar sweep is NOT used here, for the reason above), and the
-- Browse page's result rows are ink cards (FS.GroupSkin.Card: the stock row art held, a violet edge that lights cyan on hover and
-- selection, the labels in mono; the role icons and every click stay stock). Those two pieces need the shared kits and are skipped
-- on a client without them. From the SOCIAL / GROUP mockup (mockups/social-group-2026-11-12.html, section 3).
--
-- The stock shell of this window is atlas art spread over its child frames (the metal frame, the portrait ring, the tile streaks, the
-- stone and textured backdrops, the category button covers), which the panel strip, one level deep, never reached: the 2026-11-23
-- live screenshot showed our title band under a stock portrait ring and the gold metal border. FS.GroupSkin.HoldShellArt holds it by
-- atlas through the tree, each page's plain grey BACKGROUND fill is held, the gold rings behind the role icons are tinted to the
-- dim edge colour (the glyphs stay), and the three side tabs (ListingTab, BrowsingTab, WhoListingTab) wear the character window's
-- page tab restyle (pink on the picked one, cyan on hover). The atlas list and the side tab keys are the ones EllesmereUI's WoW Forever skin of this window reads.
--
-- NOT skinned here: the refresh, options and search icon buttons (the icon IS the button's normal texture, which a held key would
-- hide), and the role, tab and category icons. They keep their Blizzard look. Left out because the mockup
-- shows a computed display and the rule for this pass is "keep the functionality the same as vanilla": the role pips on a listing
-- with the open slot that pulses, the header three way switch that would replace the side tabs, and the comment counter.

local _, FS = ...

-------------------------------------------------------------------------------
-- Theme (shared chrome + palette; see Theme.lua for signatures)
-------------------------------------------------------------------------------

local SkinPanel = FS.Theme.SkinPanel
local COLOR_BG = FS.Theme.COLOR_BG
local COLOR_BORDER = FS.Theme.COLOR_BORDER

if not FS.PanelSkins.RequireExport(SkinPanel, "LookingForGroup.lua disabled: FS.Theme.SkinPanel missing") then return end

-------------------------------------------------------------------------------
-- Targets
-------------------------------------------------------------------------------

local WINDOW = "LFGParentFrame"
local PAGES = { "LFGListingFrame", "LFGBrowseFrame", "LFGWhoListFrame" }
-- The side tabs, by their key on the window.
local SIDE_TABS = { "ListingTab", "BrowsingTab", "WhoListingTab" }
-- The pages and sub views whose plain grey fill (a BACKGROUND texture with no atlas) sits over the panel fill.
local FILL_VIEWS = { "LFGListingFrame", "LFGBrowseFrame", "LFGWhoListFrame", "LFGListingFrameCategoryView",
    "LFGListingFrameActivityView", "LFGListingFrameLockedView" }

-- The art of the window that sits OVER the panel fill: the pages' own backgrounds (opaque, they would hide our
-- fill), the Browse page's silhouette, the role row's band, the Listing divider bars, the round portraits and
-- the centred "Looking For Group" titles (the title band carries ours). Each page also has Normal, Hover,
-- Pressed, Disabled and Active textures: those are left alone (they are not chrome of the window, and the
-- side tab icons may be among them), as is every child frame.
local PAGE_CHROME = {
    "LFGParentFramePortrait",
    "LFGListingFrameBg", "LFGBrowseFrameBg", "LFGWhoListFrameBg",
    "LFGBrowseFrameBackgroundArt",
    "LFGListingFrameRoleBackground",
    "LFGListingFrameActivityViewBarTop", "LFGListingFrameActivityViewBarMiddle",
    "LFGBrowseFrameBarTop", "LFGBrowseFrameBarMiddle", "LFGWhoListFrameBarTop", "LFGWhoListFrameBarMiddle",
    "LFGListingFramePortrait", "LFGBrowseFramePortrait", "LFGWhoListFramePortrait",
    "LFGListingFrameTitleText", "LFGBrowseFrameTitleText", "LFGWhoListFrameTitleText",
}

-- Labelled buttons that become the shared STUwave text button. Cyan for what commits (list yourself,
-- invite, accept), pink for what declines, violet for the rest.
local TEXT_BUTTONS = {
    { name = "LFGBrowseFrameSendMessageButton" },
    { name = "LFGBrowseFrameGroupInviteButton", accent = "cyan" },
    { name = "LFGListingFrameBackButton" },
    { name = "LFGListingFramePostButton", accent = "cyan" },
    { name = "LFGListingFrameGroupRoleButtonsInitiateRolePoll" },
    { name = "LFGInvitePopupAcceptButton", accent = "cyan" },
    { name = "LFGInvitePopupDeclineButton", accent = "pink" },
}

-------------------------------------------------------------------------------
-- Pieces
-------------------------------------------------------------------------------

local function SkinWindow()
    local frame = _G[WINDOW]
    if not frame or frame.fsLFGSkin then return end
    SkinPanel(frame, {
        fillColor = COLOR_BG,
        borderColor = COLOR_BORDER,
        title = "lfg",
    })
    frame.fsLFGSkin = true
end

-- Hides the window's own art by name. A name that is not there on this client is skipped quietly (the page
-- art differs between the classic and the modern style); PanelSkins.HideNamed re-hides it when its page is shown.
local function HidePageChrome()
    local present = {}
    for _, name in ipairs(PAGE_CHROME) do
        if _G[name] then present[#present + 1] = { name = name } end
    end
    if #present > 0 then FS.PanelSkins.HideNamed(present) end
end

local function SkinTextButtons()
    local skin = FS.ButtonSkins and FS.ButtonSkins.SkinTextButton
    if not skin then return end
    for _, entry in ipairs(TEXT_BUTTONS) do
        local button = _G[entry.name]
        if button then skin(button, { accent = entry.accent }) end
    end
end

-- The Browse results list's scroll bar and the Who list's, found by name and told by shape, so an old style slider (no Track)
-- keeps its Blizzard look. The shared skin is idempotent; asking first keeps a rescan from handing it the bar again.
local function SkinListScrollBar(bar)
    local skins = FS.ScrollBarSkins
    if not (skins and skins.IsScrollBar and skins.Skin and skins.IsScrollBar(bar)) then return end
    if not (skins.Parts and skins.Parts(bar)) then skins.Skin(bar) end
end

local function SkinListScrollBars()
    SkinListScrollBar(_G.LFGBrowseFrameScrollBar)
    local who = _G.LFGWhoListFrame
    if type(who) == "table" then SkinListScrollBar(who.ScrollBar) end
end

-- The Who page's Filter button has no global name and its key is not known, so it is found by what it says:
-- a Button whose label is the client's FILTER string, among the page's children or theirs.
local function LabelOf(button)
    local text = type(button.GetText) == "function" and button:GetText() or nil
    if (text == nil or text == "") and type(button.Text) == "table" and type(button.Text.GetText) == "function" then
        text = button.Text:GetText()
    end
    if FS.IsSecret and FS.IsSecret(text) then return nil end
    return text
end

local function IsButton(obj)
    return type(obj) == "table" and type(obj.GetObjectType) == "function" and obj:GetObjectType() == "Button"
end

local function FindFilterButton()
    local page = _G.LFGWhoListFrame
    local label = _G.FILTER
    if not (page and type(page.GetChildren) == "function" and type(label) == "string") then return nil end
    local queue, found = { page }, nil
    for _ = 1, 2 do
        local nextQueue = {}
        for _, parent in ipairs(queue) do
            if type(parent.GetChildren) == "function" then
                for _, child in ipairs({ parent:GetChildren() }) do
                    if IsButton(child) and LabelOf(child) == label then found = found or child end
                    nextQueue[#nextQueue + 1] = child
                end
            end
        end
        if found then return found end
        queue = nextQueue
    end
    return nil
end

local function SkinFilterButton()
    -- a client whose Filter is a dropdown keys it: it wears the dropdown look, and the text key's look must not reach it first
    local who, drops = _G.LFGWhoListFrame, FS.DropdownSkins
    local dropdown = type(who) == "table" and who.FilterDropdown
    if type(dropdown) == "table" and drops and drops.Skin then
        drops.Skin(dropdown)
        return
    end
    local skin = FS.ButtonSkins and FS.ButtonSkins.SkinTextButton
    local button = skin and FindFilterButton()
    if button then skin(button, {}) end
end

-- The stock gold becomes our text colour; any other colour is a state (a class, a delisted group, a level) and is kept.
local function Ungold(r, g, b)
    local C = FS.GroupSkin.C
    if type(r) ~= "number" or type(g) ~= "number" or type(b) ~= "number" then return C.text end
    if r >= 0.8 and g >= 0.6 and g <= 0.9 and b <= 0.3 then return C.text end
    return { r, g, b, 1 }
end

-- A stock label in mono that stays that way when the stock code sets its font or colour again.
local function Label(fs, host, px, map)
    local col = FS.CollectionsSkin
    if fs and col and col.Pin and FS.GroupSkin then col.Pin(fs, host, px, map or Ungold) end
end

-- The category buttons (art with a label) get the ring and halo of every skinned button and a mono label; their art, cover
-- and hover highlight stay Blizzard's. They are built as the Listing page needs them, so they are
-- caught both as they are added and when already there. State lives in a weak table, not on the button.
local ringed = setmetatable({}, { __mode = "k" })

local function SkinCategoryButton(button)
    if type(button) ~= "table" or ringed[button] or type(button.CreateTexture) ~= "function" then return end
    ringed[button] = true
    FS.Theme.SkinButton(button, { borderColor = COLOR_BORDER })
    Label(button.Label, button, 16)
end

local function SkinCategoryButtons()
    local view = _G.LFGListingFrameCategoryView
    local buttons = type(view) == "table" and view.CategoryButtons
    if type(buttons) ~= "table" then return end
    for _, button in pairs(buttons) do SkinCategoryButton(button) end
end

local categoryHooked = false
local function HookCategoryButtons()
    if categoryHooked or type(hooksecurefunc) ~= "function" or type(_G.LFGListingCategorySelection_AddButton) ~= "function" then
        return
    end
    categoryHooked = true
    hooksecurefunc("LFGListingCategorySelection_AddButton", function(frame, index)
        local buttons = type(frame) == "table" and frame.CategoryButtons
        if type(buttons) == "table" then pcall(SkinCategoryButton, buttons[index]) end
    end)
end

-------------------------------------------------------------------------------
-- The stock shell: metal frame and backdrops, page fills, role rings, side tabs
-------------------------------------------------------------------------------

local function TintRoleRing(region, atlas)
    if atlas:find("roleicon", 1, true) and atlas:find("background", 1, true) and type(region.SetVertexColor) == "function" then
        local c = FS.GroupSkin.C.dim
        pcall(region.SetVertexColor, region, c[1], c[2], c[3], 1)
    end
end

local function HoldShell()
    local G, frame = FS.GroupSkin, _G[WINDOW]
    if not (G and G.HoldShellArt and frame) then return end
    G.HoldShellArt(frame, nil, 5, TintRoleRing)
end

local function HoldPageFills()
    local held = FS.HeldArt
    local G = FS.GroupSkin
    if not (held and G and G.AtlasOf) then return end
    for _, name in ipairs(FILL_VIEWS) do
        local view = _G[name]
        if type(view) == "table" and type(view.GetRegions) == "function" then
            for _, region in ipairs({ view:GetRegions() }) do
                if type(region.GetObjectType) == "function" and region:GetObjectType() == "Texture" and not G.AtlasOf(region)
                    and type(region.GetDrawLayer) == "function" and region:GetDrawLayer() == "BACKGROUND" then
                    held.Hold(region)
                end
            end
        end
    end
end

-- The side tabs follow their own selected texture once skinned, so this only has to reach each one (idempotent).
local function SkinSideTabs()
    local G, frame = FS.GroupSkin, _G[WINDOW]
    if not (G and G.SideTab and frame) then return end
    for _, key in ipairs(SIDE_TABS) do G.SideTab(frame[key]) end
end

-------------------------------------------------------------------------------
-- Controls and result rows (the shared kits; skipped on a client without them)
-------------------------------------------------------------------------------

-- The dropdowns, the Who search box and the role check boxes. Controls only: a scroll bar sweep would take in the Listing activity
-- bar this window leaves stock on purpose.
local function SweepControls()
    local frame = _G[WINDOW]
    local sweep = FS.PanelSkins.SweepControls
    if frame and sweep then pcall(sweep, frame) end
end

-- A row's chosen state is the stock `Selected` texture (held with the row's art): the card follows it.
local function FollowSelected(row, rec)
    local G, Kit, sel = FS.GroupSkin, FS.ControlKit, row.Selected
    if type(sel) ~= "table" or type(sel.IsShown) ~= "function" then return end
    local function Follow()
        rec.selected = sel:IsShown() and true or false
        G.PaintCard(row)
    end
    for _, m in ipairs({ "Show", "Hide", "SetShown" }) do Kit.HookFunc(sel, m, Follow) end
    Follow()
end

local rowArt
local function RowArt()
    if not rowArt then
        rowArt = { "^ResultBG" }
        for _, pattern in ipairs(FS.GroupSkin.ROW_ART) do rowArt[#rowArt + 1] = pattern end
    end
    return rowArt
end

-- A result row of the Browse page or a player of the Who page: a card. Rows are pooled, so the card is made once per row and the
-- list watched for new ones. The class colour of a Who row, written before the card is made, is put back after it.
local function SkinListRow(row)
    local G, Kit = FS.GroupSkin, FS.ControlKit
    if type(row) ~= "table" or G.cards[row] then return end
    Label(row.Name, row, 12)
    local class = row.Class
    local r, g, b
    if type(class) == "table" and type(class.GetTextColor) == "function" then r, g, b = class:GetTextColor() end
    local rec = G.Card(row, { accent = Kit and Kit.HOT or FS.Theme.COLOR_POWER, hold = RowArt() })
    if not rec then return end
    if r and Kit then Kit.Recolor(class, Ungold(r, g, b)) end
    local invite = row.InviteButton
    if type(invite) == "table" then G.Square(invite, { icon = invite.Icon }) end
    if Kit then FollowSelected(row, rec) end
end

local function SkinResultRows()
    local G = FS.GroupSkin
    if not (G and G.Card and G.Rows) then return end
    local who = _G.LFGWhoListFrame
    for _, box in ipairs({ _G.LFGBrowseFrameScrollBox or false, type(who) == "table" and who.ScrollBox or false }) do
        if type(box) == "table" then G.Rows(box, SkinListRow) end
    end
end

-- The picture keys: search again and the options gear of the Browse page, the search key of the Who page. Their gold pictures are
-- greyed, so they take the key's own light.
local function SkinPictureKeys()
    local G = FS.GroupSkin
    if not (G and G.Square) then return end
    local who = _G.LFGWhoListFrame
    for _, key in ipairs({ _G.LFGBrowseFrameRefreshButton or false, _G.LFGBrowseFrameOptionsButton or false,
        type(who) == "table" and who.WhoSearch or false }) do
        local icon = type(key) == "table" and key.Icon
        if type(icon) == "table" and not G.squares[key] then
            G.Square(key, { icon = icon })
            if type(icon.SetDesaturated) == "function" then icon:SetDesaturated(true) end
        end
    end
end

-- The Listing page's activity names. The stock code gives every row one of these font objects, so the objects take our font and the
-- rows (which feed the protected listing call) are not touched at all.
local FONT_OBJECTS = { LFGActivityHeader = "cyan", LFGActivityEntry = "text", LFGActivityEntryTrivial = "muted", LFGActivityEntryDifficult = "amber" }
local fontsDone = false
local function SkinActivityFonts()
    local Kit, G, host = FS.ControlKit, FS.GroupSkin, _G[WINDOW]
    if fontsDone or not (Kit and G and host) then return end
    fontsDone = true
    for name, color in pairs(FONT_OBJECTS) do
        local font = _G[name]
        if type(font) == "table" and G.C[color] then pcall(Kit.RestyleLabel, font, host, 12, G.C[color]) end
    end
end

local function SkinPageLabels()
    local view, browse, who = _G.LFGListingFrameActivityView, _G.LFGBrowseFrame, _G.LFGWhoListFrame
    if type(view) == "table" then
        Label(view.VoiceChatLabel, view, 11)
        local range = view.LevelRangesCheckbox
        if type(range) == "table" then Label(range.Text, range, 11) end
    end
    if type(browse) == "table" then
        Label(browse.NoResultsFound, browse, 12)
        local spinner = browse.SearchingSpinner
        if type(spinner) == "table" then Label(spinner.Label, spinner, 14) end
    end
    if type(who) == "table" then Label(who.WhoFrameTotals, who, 11) end
end

-------------------------------------------------------------------------------
-- Skin pass
-------------------------------------------------------------------------------

local ScanAndSkin

-- Blizzard re-asserts page art and builds buttons as a page is shown, so each page and the window rescan on
-- show (every piece above is idempotent). One hook per frame, whichever scan installs it.
local function HookShow()
    local frame = _G[WINDOW]
    if frame then FS.PanelSkins.HookShowOnce(frame, "fsLFGShowHook", ScanAndSkin) end
    for _, name in ipairs(PAGES) do
        local page = _G[name]
        if page then FS.PanelSkins.HookShowOnce(page, "fsLFGShowHook", ScanAndSkin) end
    end
end

local function MatchesGroupFinder(loadedAddonName)
    return loadedAddonName ~= nil and loadedAddonName:find("^Blizzard_GroupFinder") ~= nil
end

local function Scan()
    SkinWindow()
    HidePageChrome()
    HoldShell()
    HoldPageFills()
    SkinSideTabs()
    SkinTextButtons()
    SkinListScrollBars()
    SkinFilterButton()
    SweepControls()
    SkinResultRows()
    SkinPictureKeys()
    SkinActivityFonts()
    SkinPageLabels()
    HookCategoryButtons()
    SkinCategoryButtons()
    HookShow()
end

ScanAndSkin = FS.PanelSkins.CreateSkinDriver({
    entries = { WINDOW },
    skinEntry = Scan,
    matchesAddon = MatchesGroupFinder,
})

FS.PanelSkins.RegisterInspect("LookingForGroup", { { name = WINDOW, guard = "fsLFGSkin" } })

-- None of these frames are secure, so none of this is combat-illegal; deferred anyway for consistency with
-- the rest of the addon's Init pattern.
FS.PanelSkins.DeferCombat(ScanAndSkin)
