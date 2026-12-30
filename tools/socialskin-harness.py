#!/usr/bin/env python3
"""Runs the real Modules/Skins/Social.lua (and GroupKit.lua) headless against a mock friends window (tools/charskin_support.py).

Pinned: friends rows get a card with an LED bar in the status colour and a reticle on the selected one, the stock wash, status icon
and highlight are held while the game icon and favourite star are kept, rows are painted again after a ScrollBox update, request
rows and their header are amber cards with Accept and Decline keys, the banner is a band card, the ignore list window wears the
panel skin and its rows are cards, the Who headings are band keys with their stock art held, Who rows are cards, the raid cells
are cards, the shell past the panel strip (the metal frame atlas art on a child frame, the portrait and the corner icon) is held,
Add Friend and Send Message are text keys, a page tab built as the common side tab wears the character window's tab restyle,
no script or attribute is written on a Blizzard widget, and nothing is built in combat. Run
`python3 tools/socialskin-harness.py [--png debug/social]`. The mock is NOT the real client.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charskin_support import Harness  # noqa: E402

BLIZZARD = r"""
local blz, tex, fstring, atex = BLZ.blz, BLZ.tex, BLZ.fstring, nil
local build = BuildBlizzard

FRIENDS_TEXTURE_ONLINE = "Interface\\FriendsFrame\\StatusIcon-Online"
FRIENDS_TEXTURE_AFK = "Interface\\FriendsFrame\\StatusIcon-Away"
FRIENDS_TEXTURE_DND = "Interface\\FriendsFrame\\StatusIcon-DnD"
FRIENDS_TEXTURE_OFFLINE = "Interface\\FriendsFrame\\StatusIcon-Offline"

local function scrollBox(parent, w, h, x, y)
    local box = blz("Frame", nil, parent, w, h, "TOPLEFT", x, y)
    box.rows = {}
    box.ForEachFrame = function(self, fn) for _, r in ipairs(self.rows) do fn(r) end end
    box.Update, box.FullUpdate, box.SetDataProvider = function() end, function() end, function() end
    return box
end

local function selectable(b)
    b.LockHighlight = function(self) self.locked = true end
    b.UnlockHighlight = function(self) self.locked = false end
end

local PRESENCE = {
    online = FRIENDS_TEXTURE_ONLINE, afk = FRIENDS_TEXTURE_AFK, dnd = FRIENDS_TEXTURE_DND, offline = FRIENDS_TEXTURE_OFFLINE,
}

-- FriendsListButtonTemplate
local function friendRow(parent, y, name, info, presence)
    local b = blz("Button", nil, parent, 298, 34, "TOPLEFT", 0, -y)
    b.background = tex(b, nil, "BACKGROUND")
    b.status = tex(b, nil, "ARTWORK"); b.status.w, b.status.h = 16, 16
    b.status.path = PRESENCE[presence]
    b.gameIcon = tex(b, nil, "ARTWORK"); b.gameIcon.w, b.gameIcon.h = 24, 24
    b.Favorite = tex(b, nil, "ARTWORK"); b.Favorite.w, b.Favorite.h = 17, 17
    b.name = fstring(b, nil, name, 12, { 0.51, 0.77, 1, 1 })
    b.name.points[1] = { point = "TOPLEFT", rel = b, relPoint = "TOPLEFT", x = 24, y = -4 }
    b.info = fstring(b, nil, info, 10, { 0.5, 0.5, 0.5, 1 })
    b.info.points[1] = { point = "TOPLEFT", rel = b, relPoint = "TOPLEFT", x = 24, y = -19 }
    b.highlight = tex(b, nil, "HIGHLIGHT")
    b.highlightTex = b.highlight
    b.travelPassButton = blz("Button", nil, b, 24, 32, "TOPRIGHT", 1, -1)
    b.travelPassButton.NormalTexture = tex(b.travelPassButton, nil, "ARTWORK")
    b.travelPassButton.shown = false
    b.scripts.OnClick = function() end
    b.scripts.OnEnter = function() end
    b.scripts.OnLeave = function() end
    selectable(b)
    parent.rows[#parent.rows + 1] = b
    return b
end

local function inviteRow(parent, y, name)
    local f = blz("Frame", nil, parent, 298, 34, "TOPLEFT", 0, -y)
    f.Background = tex(f, nil, "BACKGROUND")
    f.Name = fstring(f, nil, name, 12, { 0.51, 0.77, 1, 1 })
    f.Name.points[1] = { point = "LEFT", rel = f, relPoint = "LEFT", x = 8, y = 0 }
    f.DeclineButton = blz("Button", nil, f, 24, 22, "RIGHT", -7, 0)
    tex(f.DeclineButton, nil, "BACKGROUND")
    f.DeclineButton.NormalTexture = tex(f.DeclineButton, nil, "ARTWORK")
    f.DeclineButton.Icon = tex(f.DeclineButton, nil, "ARTWORK"); f.DeclineButton.Icon.w, f.DeclineButton.Icon.h = 12, 12
    f.DeclineButton.scripts.OnClick = function() end
    f.AcceptButton = blz("Button", nil, f, 80, 22, "RIGHT", -33, 0)
    tex(f.AcceptButton, nil, "BACKGROUND")
    f.AcceptButton.Text = fstring(f.AcceptButton, nil, "Accept", 11, { 1, 1, 1, 1 })
    f.AcceptButton.fs = f.AcceptButton.Text
    f.AcceptButton.GetFontString = function(self) return self.Text end
    f.AcceptButton.scripts.OnClick = function() end
    parent.rows[#parent.rows + 1] = f
    return f
end

function BuildBlizzard()
    build()
    atex = BLZ.atex
    for k in pairs(_G) do
        if type(k) == "string" and (k:find("^Friends") or k:find("^Who") or k:find("^Raid") or k:find("^IgnoreList") or k:find("^Social")) then _G[k] = nil end
    end
    -- the window, as FriendsFrame.xml builds it (ButtonFrameTemplate 385 x 424)
    local win = blz("Frame", "FriendsFrame", UIParent, 385, 424)
    win.points[1] = { point = "TOPLEFT", rel = UIParent, relPoint = "TOPLEFT", x = 100, y = -80 }
    win.shown = false
    win.Bg = tex(win, nil, "BACKGROUND")
    win.NineSlice = blz("Frame", nil, win, 385, 424)
    win.TitleContainer = blz("Frame", nil, win, 330, 20)
    win.Inset = blz("Frame", nil, win, 370, 330, "TOPLEFT", 5, -80)
    win.Inset.NineSlice = blz("Frame", nil, win.Inset, 370, 330)
    tex(win, "FriendsFrameIcon", "OVERLAY")
    fstring(win, "FriendsFrameTitleText", "Friends")
    local close = blz("Button", "FriendsFrameCloseButton", win, 15, 15, "TOPRIGHT", -6, -4)
    tex(close, nil, "BACKGROUND")
    win.CloseButton = close

    -- the Battle.net banner
    local header = blz("Frame", "FriendsTabHeader", win, 385, 424, "TOPLEFT", 0, 0)
    local banner = blz("Frame", "FriendsFrameBattlenetFrame", header, 190, 29, "TOPLEFT", 105, -46)
    header.BattlenetFrame = banner
    tex(banner, nil, "BACKGROUND")
    banner.Tag = fstring(banner, nil, "Stu#1234", 12, { 0.345, 0.667, 0.867, 1 })
    banner.Tag.points[1] = { point = "CENTER", rel = banner, relPoint = "CENTER", x = 0, y = 0 }
    banner.UnavailableLabel = fstring(banner, nil, "Unavailable", 12, { 1, 0.82, 0, 1 })
    banner.UnavailableLabel.shown = false
    local menu = blz("Button", nil, banner, 32, 32, "LEFT", 195, 0)
    menu.NormalTexture = tex(menu, nil, "ARTWORK")
    menu.Icon = tex(menu, nil, "OVERLAY"); menu.Icon.w, menu.Icon.h = 12, 12
    menu.scripts.OnClick = function() end
    banner.ContactsMenuButton = menu

    -- the friends list: a ScrollBox of pooled rows
    local list = blz("Frame", "FriendsListFrame", win, 385, 424, "TOPLEFT", 0, 0)
    list.FriendsDisabledText = fstring(list, nil, "", 12, { 1, 1, 1, 1 })
    list.ScrollBox = scrollBox(list, 298, 300, 8, -87)
    local box = list.ScrollBox
    friendRow(box, 0, "Mook, Level 12 Hunter", "Mulgore", "online")
    friendRow(box, 34, "Thrall, Level 40 Shaman", "Orgrimmar", "afk")
    friendRow(box, 68, "Cairne, Level 60 Warrior", "Thunder Bluff", "dnd")
    friendRow(box, 102, "Magatha", "Offline", "offline")
    local hdr = blz("Button", nil, box, 295, 30, "TOPLEFT", 0, -136)
    hdr.BG = tex(hdr, nil, "BACKGROUND")
    hdr.RightArrow = tex(hdr, nil, "ARTWORK"); hdr.RightArrow.w, hdr.RightArrow.h = 8, 14
    hdr.DownArrow = tex(hdr, nil, "ARTWORK"); hdr.DownArrow.w, hdr.DownArrow.h = 14, 8
    hdr.Flash = tex(hdr, nil, "OVERLAY")
    hdr.NormalTexture = tex(hdr, nil, "ARTWORK")
    hdr.fs = fstring(hdr, nil, "Friend Requests (1)", 12, { 1, 0.82, 0, 1 })
    hdr.GetFontString = function(self) return self.fs end
    hdr.scripts.OnClick = function() end
    box.rows[#box.rows + 1] = hdr
    inviteRow(box, 170, "Rexxar#4321")
    local div = blz("Frame", nil, box, 298, 16, "TOPLEFT", 0, -204)
    tex(div, nil, "ARTWORK")
    box.rows[#box.rows + 1] = div
    -- a recycle: the stock code points a row at another friend and the ScrollBox updates
    function SetPresence(row, presence) row.status:SetTexture(PRESENCE[presence]) end

    -- ignore list window (a ButtonFrameTemplate child)
    local ign = blz("Frame", nil, win, 273, 292, "TOPLEFT", 390, -53)
    win.IgnoreListWindow = ign
    ign.shown = false
    ign.Bg = tex(ign, nil, "BACKGROUND")
    ign.NineSlice = blz("Frame", nil, ign, 273, 292)
    ign.TitleContainer = blz("Frame", nil, ign, 220, 20)
    ign.Inset = blz("Frame", nil, ign, 260, 220, "TOPLEFT", 5, -50)
    ign.Inset.NineSlice = blz("Frame", nil, ign.Inset, 260, 220)
    ign.CloseButton = blz("Button", nil, ign, 15, 15, "TOPRIGHT", -6, -4)
    tex(ign.CloseButton, nil, "BACKGROUND")
    ign.UnignorePlayerButton = blz("Button", nil, ign, 130, 22, "BOTTOM", 0, 8)
    tex(ign.UnignorePlayerButton, nil, "BACKGROUND")
    ign.UnignorePlayerButton.fs = fstring(ign.UnignorePlayerButton, nil, "Stop Ignoring", 11, { 1, 1, 1, 1 })
    ign.UnignorePlayerButton.GetFontString = function(self) return self.fs end
    ign.UnignorePlayerButton.scripts.OnClick = function() end
    ign.ScrollBox = scrollBox(ign, 250, 220, 1, -50)
    for i, n in ipairs({ "Gnoll", "Spammer", "Murloc" }) do
        local r = blz("Button", nil, ign.ScrollBox, 246, 16, "TOPLEFT", 0, -(i - 1) * 16)
        r.name = fstring(r, nil, n, 12, { 1, 0.82, 0, 1 })
        r.name.points[1] = { point = "LEFT", rel = r, relPoint = "LEFT", x = 4, y = 0 }
        r.highlight = tex(r, nil, "HIGHLIGHT")
        r.scripts.OnClick = function() end
        selectable(r)
        ign.ScrollBox.rows[#ign.ScrollBox.rows + 1] = r
    end
    local sec = blz("Frame", nil, ign.ScrollBox, 246, 20, "TOPLEFT", 0, -60)
    sec.Title = fstring(sec, nil, "Ignored", 12, { 1, 0.82, 0, 1 })
    sec.Title.points[1] = { point = "LEFT", rel = sec, relPoint = "LEFT", x = 4, y = 0 }
    tex(sec, nil, "BACKGROUND")
    ign.ScrollBox.rows[#ign.ScrollBox.rows + 1] = sec

    -- the Who page
    local who = blz("Frame", "WhoFrame", win, 385, 424, "TOPLEFT", 0, 0)
    who.shown = false
    who.EditBox = blz("EditBox", "WhoFrameEditBox", who, 330, 20, "BOTTOMLEFT", 18, 32)
    who.EditBox.Backdrop = tex(who.EditBox, nil, "BACKGROUND")
    local inset = blz("Frame", "WhoFrameListInset", who, 370, 270, "TOPLEFT", 5, -83)
    who.WhoFrameListInset = inset
    inset.NineSlice = blz("Frame", nil, inset, 370, 270)
    inset.Bg = tex(inset, nil, "BACKGROUND")
    inset.WhoFrameTotals = fstring(inset, "WhoFrameTotals", "3 players", 11, { 1, 0.82, 0, 1 })
    local prev
    for i, label in ipairs({ "Name", "Zone", "Lvl", "Class" }) do
        local h = blz("Button", "WhoFrameColumnHeader" .. i, who, 80 + (i == 1 and 30 or 0), 28, "TOPLEFT", (i - 1) * 84 + 8, -57)
        h.Left = tex(h, "WhoFrameColumnHeader" .. i .. "Left", "BACKGROUND")
        h.Middle = tex(h, "WhoFrameColumnHeader" .. i .. "Middle", "BACKGROUND")
        h.Right = tex(h, "WhoFrameColumnHeader" .. i .. "Right", "BACKGROUND")
        h.HighlightTexture = tex(h, nil, "HIGHLIGHT")
        h.Text = fstring(h, nil, label, 11, { 1, 0.82, 0, 1 })
        h.fs = h.Text
        h.GetFontString = function(self) return self.Text end
        h.scripts.OnClick = function() end
        prev = h
    end
    who.ScrollBox = scrollBox(who, 340, 260, 8, -87)
    for i, r in ipairs({ { "Mook", "Mulgore", "12", "Hunter" }, { "Grom", "Durotar", "22", "Warrior" }, { "Vol", "Orgrimmar", "30", "Shaman" } }) do
        local b = blz("Button", nil, who.ScrollBox, 298, 16, "TOPLEFT", 0, -(i - 1) * 16)
        local function at(fs, x) fs.points[1] = { point = "LEFT", rel = b, relPoint = "LEFT", x = x, y = 0 } return fs end
        b.Name = at(fstring(b, nil, r[1], 11, { 1, 0.82, 0, 1 }), 4)
        b.Variable = at(fstring(b, nil, r[2], 11, { 1, 0.82, 0, 1 }), 100)
        b.Level = at(fstring(b, nil, r[3], 11, { 1, 0.82, 0, 1 }), 205)
        b.Class = at(fstring(b, nil, r[4], 11, { 0.5, 0.8, 0.2, 1 }), 250)
        b.highlight = tex(b, nil, "HIGHLIGHT")
        b.scripts.OnClick = function() end
        selectable(b)
        who.ScrollBox.rows[#who.ScrollBox.rows + 1] = b
    end

    -- the raid page: group outlines, cells (secure buttons), class buttons, the Raid Info window
    local raid = blz("Frame", "RaidFrame", win, 385, 424, "TOPLEFT", 0, 0)
    raid.shown = false
    for g = 1, 2 do
        local grp = blz("Frame", "RaidGroup" .. g, raid, 80, 190, "TOPLEFT", 10 + (g - 1) * 90, -90)
        tex(grp, "RaidGroup" .. g .. "GroupOutline", "BACKGROUND")
        local label = blz("Button", "RaidGroup" .. g .. "Label", grp, 60, 14, "TOP", 0, 0)
        label.fs = fstring(label, nil, "Group " .. g, 11, { 1, 0.82, 0, 1 })
        label.GetFontString = function(self) return self.fs end
        for s = 1, 5 do
            local cell = blz("Button", "RaidGroupButton" .. ((g - 1) * 5 + s), grp, 70, 30, "TOPLEFT", 5, -(s - 1) * 34 - 20)
            cell.NormalTexture = tex(cell, nil, "ARTWORK")
            local nm = fstring(cell, "RaidGroupButton" .. ((g - 1) * 5 + s) .. "Name", "Member " .. s, 11, { 1, 0.82, 0, 1 })
            nm.points[1] = { point = "LEFT", rel = cell, relPoint = "LEFT", x = 4, y = 0 }
            local lv = fstring(cell, "RaidGroupButton" .. ((g - 1) * 5 + s) .. "Level", "60", 10, { 1, 1, 1, 1 })
            lv.points[1] = { point = "RIGHT", rel = cell, relPoint = "RIGHT", x = -4, y = 0 }
            cell.scripts.OnEnter = function() end
            cell.scripts.OnClick = function() end
        end
    end
    for i = 1, 3 do
        local cb = blz("Button", "RaidClassButton" .. i, raid, 28, 28, "TOPLEFT", 190 + (i - 1) * 32, -90)
        cb.NormalTexture = tex(cb, nil, "ARTWORK")
        fstring(cb, "RaidClassButton" .. i .. "Count", "3", 10, { 1, 1, 1, 1 })
        cb.scripts.OnEnter = function() end
    end
    local notin = blz("Frame", "RaidFrameNotInRaid", raid, 300, 40, "TOP", 0, -120)
    notin.Text = fstring(notin, nil, "You are not in a raid", 12, { 1, 1, 1, 1 })
    for k, n in ipairs({ "RaidFrameConvertToRaidButton", "RaidFrameRaidInfoButton" }) do
        local b = blz("Button", n, raid, 150, 22, "BOTTOMLEFT", 10 + (k - 1) * 160, 8)
        tex(b, nil, "BACKGROUND")
        b.fs = fstring(b, n .. "Text", n, 11, { 1, 1, 1, 1 })
        b.GetFontString = function(self) return self.fs end
        b.scripts.OnClick = function() end
    end
    local rinfo = blz("Frame", "RaidInfoFrame", raid, 300, 300, "TOPLEFT", 390, -50)
    rinfo.shown = false
    rinfo.Border = blz("Frame", nil, rinfo, 300, 300)
    tex(rinfo.Border, nil, "BORDER")
    tex(rinfo, nil, "BACKGROUND")
    local lbl = blz("Button", "RaidInfoInstanceLabel", rinfo, 160, 24, "TOPLEFT", 10, -30)
    lbl.Left = tex(lbl, nil, "BACKGROUND"); lbl.Middle = tex(lbl, nil, "BACKGROUND"); lbl.Right = tex(lbl, nil, "BACKGROUND")
    lbl.fs = fstring(lbl, nil, "Instance", 11, { 1, 0.82, 0, 1 })
    lbl.GetFontString = function(self) return self.fs end
    for k, n in ipairs({ "RaidInfoExtendButton", "RaidInfoCancelButton" }) do
        local b = blz("Button", n, rinfo, 130, 22, "BOTTOMLEFT", 10 + (k - 1) * 145, 8)
        tex(b, nil, "BACKGROUND")
        b.fs = fstring(b, nil, n, 11, { 1, 1, 1, 1 })
        b.GetFontString = function(self) return self.fs end
        b.scripts.OnClick = function() end
    end
    -- this client's shell past the panel strip: the metal frame on a border child, the portrait container and its portrait, the
    -- bottom buttons, and a page tab built as the common side tab next to a plain one
    local border = blz("Frame", nil, win, 385, 424)
    SHELL = { atex(border, nil, "BORDER", "UI-Frame-Metal-CornerTopLeft"), atex(border, nil, "BORDER", "UI-Frame-PortraitMetal-EdgeTop") }
    win.PortraitContainer = blz("Frame", nil, win, 62, 62, "TOPLEFT", -5, 7)
    win.PortraitContainer.portrait = tex(win.PortraitContainer, "FriendsFramePortrait", "ARTWORK")
    ADD_FRIEND = blz("Button", "FriendsFrameAddFriendButton", win, 131, 21, "BOTTOMLEFT", 4, 4)
    ADD_FRIEND.text = "Add Friend"
    SEND_MESSAGE = blz("Button", "FriendsFrameSendMessageButton", win, 131, 21, "BOTTOMRIGHT", -4, 4)
    SEND_MESSAGE.text = "Send Message"
    SIDE_TAB = blz("Button", "FriendsFrameTab1", win, 40, 40, "TOPRIGHT", 44, -40)
    SIDE_TAB.Background = atex(SIDE_TAB, nil, "BACKGROUND", "common-sidetab")
    SIDE_TAB.SelectedTexture = atex(SIDE_TAB, nil, "OVERLAY", "common-sidetab-selected")
    SIDE_TAB.Icon = tex(SIDE_TAB, nil, "ARTWORK")
    PLAIN_TAB = blz("Button", "FriendsFrameTab3", win, 80, 30, "BOTTOMLEFT", 10, -28)
    win.shown = false

    -- SocialUIFrame, the window the O key opens on this client, from the live 16001 tree (2026-12-04)
    local ui = blz("Frame", "SocialUIFrame", UIParent, 410, 675)
    ui.points[1] = { point = "TOPLEFT", rel = UIParent, relPoint = "TOPLEFT", x = 520, y = -80 }
    ui.shown = false
    ui.Bg = tex(ui, nil, "BACKGROUND")
    ui.TopFade = atex(ui, nil, "ARTWORK", "friends-frame-topTexBG")
    ui.NineSlice = blz("Frame", nil, ui, 410, 675)
    UI_SHELL = { atex(ui.NineSlice, nil, "OVERLAY", "UI-Frame-PortraitMetal-CornerTopLeft"), atex(ui.NineSlice, nil, "OVERLAY", "_UI-Frame-Metal-EdgeTop") }
    ui.PortraitContainer = blz("Frame", nil, ui, 1, 1, "TOPLEFT", 0, 0)
    ui.PortraitContainer.portrait = tex(ui.PortraitContainer, "SocialUIFramePortrait", "OVERLAY")
    ui.TitleContainer = blz("Frame", nil, ui, 328, 20)
    ui.CloseButton = blz("Button", "SocialUIFrameCloseButton", ui, 28, 28, "TOPRIGHT", 0, 0)
    tex(ui.CloseButton, nil, "ARTWORK")
    local bar = blz("Frame", nil, ui, 413, 50, "TOPLEFT", 0, -22)
    ui.BattleNetBar = bar
    bar.Background = atex(bar, nil, "BACKGROUND", "friends-frame-infoBG")
    local controls = blz("Frame", nil, bar, 413, 32, "TOPLEFT", 0, -9)
    bar.ControlsContainer = controls
    controls.BattleNetBackground = tex(controls, nil, "BACKGROUND")
    local menu2 = blz("Button", nil, controls, 34, 34, "RIGHT", -8, 0)
    menu2.NormalTexture = atex(menu2, nil, "ARTWORK", "common-button-tertiary-square-normal")
    menu2.Icon = atex(menu2, nil, "OVERLAY", "friends-icon-menu"); menu2.Icon.w, menu2.Icon.h = 11, 12
    menu2.scripts.OnClick = function() end
    controls.BattleNetMenuButton = menu2
    local tagd = blz("Frame", nil, controls, 245, 29, "CENTER", 0, 0)
    tagd.DisplayText = fstring(tagd, nil, "Stu#1234", 12, { 0.345, 0.667, 0.867, 1 })
    tagd.DisplayText.points[1] = { point = "CENTER", rel = tagd, relPoint = "CENTER", x = 0, y = 0 }
    controls.PersonalBattleTagDisplay = tagd

    local function card(parent, y, name, line, presence)
        local b = blz("Button", nil, parent, 365, 70, "TOPLEFT", 0, -y)
        b.Background = atex(b, nil, "BACKGROUND", presence == "offline" and "friends-card-disabled" or "friends-card-battleNet")
        atex(b, nil, "HIGHLIGHT", "friends-card-selected")
        b.FriendName = fstring(b, nil, name, 14, { 0.51, 0.77, 1, 1 })
        b.FriendName.points[1] = { point = "TOPLEFT", rel = b, relPoint = "TOPLEFT", x = 12, y = -8 }
        b.Location = fstring(b, nil, line, 11, { 0.5, 0.5, 0.5, 1 })
        b.Location.points[1] = { point = "TOPLEFT", rel = b, relPoint = "TOPLEFT", x = 12, y = -30 }
        b.PresenceHolder = blz("Frame", nil, b, 19, 19, "TOPLEFT", 2, -2)
        b.PresenceHolder.PresenceIcon = atex(b.PresenceHolder, nil, "OVERLAY", "friends-status-" .. presence)
        b.PartyButton = blz("Button", nil, b, 34, 34, "RIGHT", -8, 0)
        b.PartyButton.NormalTexture = atex(b.PartyButton, nil, "ARTWORK", "common-button-tertiary-square-normal")
        b.PartyButton.ActionIcon = atex(b.PartyButton, nil, "OVERLAY", "friends-icon-friendsAvailable"); b.PartyButton.ActionIcon.w, b.PartyButton.ActionIcon.h = 21, 21
        b.PartyButton.scripts.OnClick = function() end
        b.scripts.OnClick = function() end
        b.scripts.OnEnter = function() end
        parent.rows[#parent.rows + 1] = b
        return b
    end
    for k, key in ipairs({ "FriendsList", "RecentAlliesList", "FriendRequestsList" }) do
        local page = blz("Frame", nil, ui, 410, 606, "TOPLEFT", 0, -70)
        page.shown = k == 1
        ui[key] = page
        page.TopDivider = atex(page, nil, "BORDER", "perks-divider-short")
        page.ActionButton = blz("Button", nil, page, 160, 30, "BOTTOM", 0, 8)
        page.ActionButton.Left = atex(page.ActionButton, nil, "BACKGROUND", "128-RedButton-Left")
        page.ActionButton.fs = fstring(page.ActionButton, nil, "Add New Friend", 12, { 1, 0.82, 0, 1 })
        page.ActionButton.GetFontString = function(self) return self.fs end
        page.ActionButton.scripts.OnClick = function() end
        page.ScrollBox = scrollBox(page, 382, 490, 8, -60)
    end
    local box2 = ui.FriendsList.ScrollBox
    local cat = blz("Button", nil, box2, 365, 24, "TOPLEFT", 0, 0)
    atex(cat, nil, "ARTWORK", "common-button-list-collapseExpand")
    cat.ButtonText = fstring(cat, nil, "Favorites 1/7", 12, { 1, 0.82, 0, 1 })
    cat.ButtonText.points[1] = { point = "LEFT", rel = cat, relPoint = "LEFT", x = 8, y = 0 }
    cat.CollapseButton = blz("Button", nil, cat, 20, 20, "RIGHT", -4, 0)
    cat.CollapseButton.Icon = atex(cat.CollapseButton, nil, "ARTWORK", "common-button-list-minus"); cat.CollapseButton.Icon.w, cat.CollapseButton.Icon.h = 13, 4
    cat.scripts.OnClick = function() end
    box2.rows[#box2.rows + 1] = cat
    UI_CARDS = {
        card(box2, 26, "Ardani", "Undercity", "online"),
        card(box2, 98, "Thrall", "Orgrimmar", "away"),
        card(box2, 170, "Cairne", "Thunder Bluff", "busy"),
        card(box2, 242, "Magatha", "last online 1 month ago", "offline"),
    }
    UI_CATEGORY = cat
    local allies = ui.RecentAlliesList.ScrollBox
    UI_ALLIES = {}
    for i, p in ipairs({ "online", "offline" }) do
        local b = card(allies, i * 72, "x", "|cff808080Arathi Highlands|r", p)
        b.FriendName = nil
        b.Name = fstring(b, nil, "|cffffd200Jd Bomb|r", 14, { 1, 1, 1, 1 })
        b.Level = fstring(b, nil, "|cffffffffLvl 35|r", 14, { 1, 1, 1, 1 })
        b.Class = fstring(b, nil, "|cfff48cbaPaladin|r", 14, { 1, 1, 1, 1 })
        b.MostRecentInteraction = fstring(b, nil, "|cff808080Fought Together|r", 11, { 0.5, 0.5, 0.5, 1 })
        b.LayoutScaledContent = function(self) self.laid = (self.laid or 0) + 1 end
        UI_ALLIES[i] = b
    end
    UI_TABS = {}
    for i, icon in ipairs({ "friends", "recentAllies", "friendRequest", "raid" }) do
        local t = blz("Button", nil, ui, 55, 55, "TOPLEFT", 410, -60 - (i - 1) * 62)
        t.Background = atex(t, nil, "BACKGROUND", "common-sidetab")
        t.Icon = atex(t, nil, "ARTWORK", "friends-icon-tab-" .. icon)
        t.SelectedTexture = atex(t, nil, "OVERLAY", "common-sidetab-selected")
        t.SelectedTexture.shown = i == 1
        t.TabGlow = atex(t, nil, "OVERLAY", "common-sidetab-selected"); t.TabGlow.alpha = 0
        t.scripts.OnClick = function() end
        UI_TABS[i] = t
    end
    local ign2 = blz("Frame", nil, ui, 320, 292, "TOPLEFT", 415, -40)
    ign2.shown = false
    ui.IgnoreListFrame = ign2
    ign2.Bg = tex(ign2, nil, "BACKGROUND")
    ign2.NineSlice = blz("Frame", nil, ign2, 320, 292)
    UI_IGNORE_SHELL = atex(ign2.NineSlice, nil, "OVERLAY", "UI-Frame-Metal-CornerTopLeft")
    ign2.TitleContainer = blz("Frame", nil, ign2, 320, 20)
    ign2.Inset = blz("Frame", nil, ign2, 303, 226, "TOPLEFT", 8, -30)
    ign2.Inset.NineSlice = blz("Frame", nil, ign2.Inset, 303, 226)
    ign2.Inset.Bg = tex(ign2.Inset, nil, "BACKGROUND")
    for _, key in ipairs({ "BlockButton", "UnblockButton" }) do
        local b = blz("Button", nil, ign2, 128, 22, "BOTTOMLEFT", key == "BlockButton" and 8 or 160, 8)
        tex(b, nil, "BACKGROUND")
        b.fs = fstring(b, nil, key, 11, { 1, 0.82, 0, 1 })
        b.GetFontString = function(self) return self.fs end
        b.scripts.OnClick = function() end
        ign2[key] = b
    end
    ign2.ScrollBox = scrollBox(ign2, 276, 219, 10, -34)
    local raid2 = blz("Frame", nil, ui, 410, 606, "TOPLEFT", 0, -70)
    raid2.shown = false
    ui.RaidFrame = raid2
    raid2.RaidDescription = fstring(raid2, nil, "Raids are groups of more than 5 people", 12, { 1, 0.82, 0, 1 })
    for _, key in ipairs({ "ConvertToRaidButton", "RaidInfoButton" }) do
        local b = blz("Button", nil, raid2, 150, 32, "BOTTOMLEFT", key == "ConvertToRaidButton" and 10 or 200, 8)
        tex(b, nil, "BACKGROUND")
        b.fs = fstring(b, nil, key, 11, { 1, 1, 1, 1 })
        b.GetFontString = function(self) return self.fs end
        b.scripts.OnClick = function() end
        raid2[key] = b
    end
end
"""

H = Harness({
    "ButtonSkins": "Core/ButtonSkins.lua",
    "Character": "Modules/Skins/Character.lua",
    "Commerce": "Modules/Skins/Commerce.lua",
    "GroupKit": "Modules/Skins/GroupKit.lua",
    "Social": "Modules/Skins/Social.lua",
}, BLIZZARD)
case = H.case

SHOW = "Fire('PLAYER_ENTERING_WORLD'); FriendsFrame:Show(); FlushTimers()"

case("friends rows: the stock wash, status icon and highlight are held, the game icon and star are kept, each row has a card", f"""
    {SHOW}
    local rows = FriendsListFrame.ScrollBox.rows
    local S = FS.SocialSkin.state
    for i = 1, 4 do
        local r = rows[i]
        assert(S.rows[r], 'row ' .. i .. ' not skinned')
        assert(r.background.alpha == 0 and r.status.alpha == 0 and r.highlight.alpha == 0, 'stock art kept on row ' .. i)
        assert(r.gameIcon.alpha == 1 and r.Favorite.alpha == 1, 'info art held on row ' .. i)
        assert(r.name.fontPath ~= 'stock.ttf' and r.info.fontPath ~= 'stock.ttf', 'text not mono on row ' .. i)
        assert(r.scripts.OnClick and r.scripts.OnEnter, 'click lost on row ' .. i)
    end
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("friends rows: the LED is cyan online, amber away, pink busy and dim offline", f"""
    {SHOW}
    local rows = FriendsListFrame.ScrollBox.rows
    local S = FS.SocialSkin.state
    local function led(r) local c = S.rows[r].led.t.color; return c[1], c[2], c[3] end
    local function same(r, want) local a, b, c = led(r); return math.abs(a - want[1]) < 0.01 and math.abs(b - want[2]) < 0.01 and math.abs(c - want[3]) < 0.01 end
    local T = FS.Theme
    assert(same(rows[1], T.COLOR_POWER), 'online not cyan')
    assert(same(rows[2], T.COLOR_AMBER), 'away not amber')
    assert(same(rows[3], T.COLOR_HEALTH), 'busy not pink')
    assert(same(rows[4], FS.GroupSkin.C.dim), 'offline not dim')
""")

case("friends rows: a row the ScrollBox recycles is painted again after the update", f"""
    {SHOW}
    local rows = FriendsListFrame.ScrollBox.rows
    local S = FS.SocialSkin.state
    SetPresence(rows[1], 'dnd')
    FriendsListFrame.ScrollBox:Update()
    local c = S.rows[rows[1]].led.t.color
    local T = FS.Theme.COLOR_HEALTH
    assert(math.abs(c[1] - T[1]) < 0.01 and math.abs(c[2] - T[2]) < 0.01, 'LED did not follow the status icon')
""")

case("friends rows: the selected row is lit with the reticle and the stock selection calls still work", f"""
    {SHOW}
    local rows = FriendsListFrame.ScrollBox.rows
    local S = FS.SocialSkin.state
    local ret = S.rows[rows[1]].reticle
    assert(not ret.tlH.shown, 'reticle shown before a selection')
    rows[1]:LockHighlight()
    assert(rows[1].locked, 'stock LockHighlight lost')
    assert(ret.tlH.shown and ret.brV.shown, 'reticle not shown on the selected row')
    rows[1]:UnlockHighlight()
    assert(not rows[1].locked and not ret.tlH.shown, 'reticle stays after the selection is cleared')
""")

case("friends rows: hover lights the edge", f"""
    {SHOW}
    local r = FriendsListFrame.ScrollBox.rows[1]
    local S = FS.SocialSkin.state
    local function edgeColor() return S.rows[r].box.edges[1].color end
    local idle = edgeColor()
    r:RunScript('OnEnter')
    local on = edgeColor()
    assert(on[3] > idle[3] or on[2] > idle[2], 'hover did not change the edge')
    r:RunScript('OnLeave')
""")

case("requests: the header and the request row are amber cards, Accept is a text key, Decline a pink square key", f"""
    {SHOW}
    local rows = FriendsListFrame.ScrollBox.rows
    local hdr, inv = rows[5], rows[6]
    local S = FS.SocialSkin.state
    assert(S.cards[hdr] and S.cards[inv], 'cards missing')
    assert(hdr.BG.alpha == 0 and hdr.NormalTexture.alpha == 0, 'header art kept')
    assert(hdr.RightArrow.alpha == 1 and hdr.DownArrow.alpha == 1, 'arrows held')
    assert(inv.Background.alpha == 0, 'request wash kept')
    assert(FS.ButtonSkins.Parts(inv.AcceptButton), 'accept not a text key')
    assert(FS.GroupSkin.squares[inv.DeclineButton], 'decline not a square key')
    assert(inv.DeclineButton.Icon.alpha == 1, 'decline icon held')
    assert(inv.AcceptButton.scripts.OnClick and inv.DeclineButton.scripts.OnClick, 'click lost')
""")

case("dividers: the stock rule art is held and one rule of ours replaces it", f"""
    {SHOW}
    local d = FriendsListFrame.ScrollBox.rows[7]
    assert(FS.SocialSkin.state.dividers[d], 'divider not skinned')
    assert(d.regions[1].alpha == 0, 'divider art kept')
""")

case("banner: the stock art is held, the tag is mono, the contacts menu is a square key", f"""
    {SHOW}
    local b = FriendsFrameBattlenetFrame
    assert(b.regions[1].alpha == 0, 'banner art kept')
    assert(b.Tag.fontPath ~= 'stock.ttf', 'tag not mono')
    assert(FS.GroupSkin.squares[b.ContactsMenuButton], 'contacts button not a square key')
    assert(b.ContactsMenuButton.Icon.alpha == 1, 'menu icon held')
    assert(b.ContactsMenuButton.scripts.OnClick, 'click lost')
""")

case("ignore window: it wears the panel skin and its rows are cards, the selected one lit", f"""
    {SHOW}
    local w = FriendsFrame.IgnoreListWindow
    assert(w.fsStripped, 'ignore window not stripped')
    assert(w.fsPanelTitle and w.fsPanelTitle:GetText():find('ignored'), 'no title band')
    assert(FS.ButtonSkins.Parts(w.UnignorePlayerButton), 'unignore not a text key')
    local S = FS.SocialSkin.state
    local r = w.ScrollBox.rows[1]
    assert(S.rows[r], 'ignore row not skinned')
    assert(r.name.fontPath ~= 'stock.ttf', 'name not mono')
    local before = S.rows[r].box.edges[1].color[1]
    r:LockHighlight()
    assert(S.rows[r].selected, 'selection not followed')
    assert(w.ScrollBox.rows[4].Title.fontPath ~= 'stock.ttf', 'section header not mono')
""")

case("who: the headings are band keys with the stock art held, rows are cards, the inset is held", f"""
    {SHOW}
    local G = FS.GroupSkin
    for i = 1, 4 do
        local h = _G['WhoFrameColumnHeader' .. i]
        assert(G.headers[h], 'heading ' .. i .. ' not skinned')
        assert(h.Left.alpha == 0 and h.Middle.alpha == 0 and h.Right.alpha == 0 and h.HighlightTexture.alpha == 0, 'heading art kept ' .. i)
        assert(h.scripts.OnClick, 'sort click lost')
    end
    assert(WhoFrameListInset.NineSlice.alpha == 0 and WhoFrameListInset.Bg.alpha == 0, 'inset art kept')
    assert(WhoFrameEditBox.Backdrop.alpha == 0, 'search backdrop kept')
    local S = FS.SocialSkin.state
    for _, r in ipairs(WhoFrame.ScrollBox.rows) do
        assert(S.rows[r], 'who row not skinned')
        assert(r.Name.fontPath ~= 'stock.ttf' and r.Class.fontPath ~= 'stock.ttf', 'who text not mono')
    end
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("raid: group outlines, cells and class buttons are cards, the secure cells keep their scripts", f"""
    {SHOW}
    local S = FS.SocialSkin.state
    assert(S.cards[RaidGroup1] and S.cards[RaidGroup2], 'groups not carded')
    assert(RaidGroup1GroupOutline.alpha == 0, 'outline kept')
    for i = 1, 10 do
        local c = _G['RaidGroupButton' .. i]
        assert(S.cards[c], 'cell ' .. i)
        assert(c.NormalTexture.alpha == 0, 'cell art kept ' .. i)
        assert(c.scripts.OnClick and c.scripts.OnEnter, 'cell script lost ' .. i)
    end
    assert(S.cards[RaidClassButton1], 'class button')
    assert(FS.ButtonSkins.Parts(RaidFrameConvertToRaidButton), 'convert key')
    assert(RaidGroup1Label.fs.fontPath ~= 'stock.ttf', 'group label not mono')
""")

case("raid info: the window is a dialog, headings and keys are skinned", f"""
    {SHOW}
    local info = RaidInfoFrame
    assert(FS.CommerceSkin.state.dialogs[info], 'raid info not a dialog')
    assert(info.Border.alpha == 0, 'border kept')
    assert(FS.GroupSkin.headers[RaidInfoInstanceLabel], 'heading')
    assert(FS.ButtonSkins.Parts(RaidInfoExtendButton) and FS.ButtonSkins.Parts(RaidInfoCancelButton), 'keys')
""")

case("shell: the metal frame and portrait are held, the corner icon too, the bottom buttons are text keys, a side tab is restyled", f"""
    {SHOW}
    for i, t in ipairs(SHELL) do assert(t.alpha == 0, 'shell piece ' .. i .. ' not held') end
    assert(FriendsFramePortrait.alpha == 0, 'portrait kept')
    assert(FriendsFrameIcon.alpha == 0 or FriendsFrameIcon.shown == false, 'corner icon kept')
    local parts = FS.ButtonSkins.Parts
    assert(parts(ADD_FRIEND) and parts(SEND_MESSAGE), 'Add Friend or Send Message not a text key')
    assert(FS.CharacterSkin.state.tabs[SIDE_TAB], 'side tab not restyled')
    assert(SIDE_TAB.Background.alpha == 0 and SIDE_TAB.Icon.alpha ~= 0, 'side tab art or icon wrong')
    assert(not FS.CharacterSkin.state.tabs[PLAIN_TAB], 'a plain tab was restyled as a side tab')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

UI_SHOW = "Fire('PLAYER_ENTERING_WORLD'); SocialUIFrame:Show(); FlushTimers()"

case("SocialUIFrame: the metal shell, backdrops and portrait are held, the side tabs restyled, the action key a text key", f"""
    {UI_SHOW}
    for i, t in ipairs(UI_SHELL) do assert(t.alpha == 0, 'shell piece ' .. i .. ' not held') end
    assert(SocialUIFrame.TopFade.alpha == 0, 'top backdrop kept')
    assert(SocialUIFramePortrait.alpha == 0, 'portrait kept')
    for i, t in ipairs(UI_TABS) do
        assert(FS.CharacterSkin.state.tabs[t], 'side tab ' .. i .. ' not restyled')
        assert(t.Background.alpha == 0 and t.Icon.alpha ~= 0, 'side tab ' .. i .. ' art or icon wrong')
        assert(t.scripts.OnClick, 'side tab ' .. i .. ' click lost')
    end
    assert(FS.ButtonSkins.Parts(SocialUIFrame.FriendsList.ActionButton), 'Add New Friend not a text key')
    assert(SocialUIFrame.fsSocialUISkin, 'inspect marker not set')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("SocialUIFrame: friend cards are held for a card with an LED in the presence colour, the party key squared", f"""
    {UI_SHOW}
    local S = FS.SocialSkin.state
    local G = FS.GroupSkin
    local want = {{ G.C.cyan, G.C.amber, G.C.pink, G.C.dim }}
    for i, r in ipairs(UI_CARDS) do
        local rec = S.cards[r]
        assert(rec, 'card ' .. i .. ' not skinned')
        assert(r.Background.alpha == 0, 'stock card kept on ' .. i)
        for _, region in ipairs(r.regions) do
            if region.atlas == 'friends-card-selected' then assert(region.alpha == 0, 'hover wash kept on ' .. i) end
        end
        local c = rec.led.t.color
        assert(math.abs(c[1] - want[i][1]) < 0.01 and math.abs(c[2] - want[i][2]) < 0.01 and math.abs(c[3] - want[i][3]) < 0.01, 'LED colour wrong on ' .. i)
        assert(r.FriendName.fontPath ~= 'stock.ttf', 'name not mono on ' .. i)
        assert(G.squares[r.PartyButton] and r.PartyButton.ActionIcon.alpha ~= 0, 'party key on ' .. i)
        assert(r.scripts.OnClick and r.scripts.OnEnter, 'click lost on ' .. i)
    end
    assert(S.cards[UI_CATEGORY] and UI_CATEGORY.ButtonText.fontPath ~= 'stock.ttf', 'category header not a card')
    local key = UI_CARDS[1].PartyButton
    local icon = key.ActionIcon
    key:Disable()
    assert(icon.desat and icon.vertex and icon.vertex[4] < 0.5, 'disabled invite key does not fade and grey its icon')
    key:Enable()
    assert(not icon.desat and icon.vertex[4] == 1, 'enabled invite key still faded')
""")

case("SocialUIFrame: a recent ally is a card, the gold name is ours, the class keeps its colour, a recycled row is written again", f"""
    {UI_SHOW}
    local S, G = FS.SocialSkin.state, FS.GroupSkin
    local a, b = UI_ALLIES[1], UI_ALLIES[2]
    assert(S.allies[a] and S.allies[b] and not S.ui[a], 'allies not met')
    assert(a.Background.alpha == 0 and a.Name.fontPath ~= 'stock.ttf' and a.laid == 1, 'card, font or layout')
    assert(a.Name:GetText() == 'Jd Bomb' and a.Class:GetText():find('fff48cba'), 'texts')
    assert(S.allies[a].led.t.color[1] == G.C.cyan[1] and S.allies[b].led.t.color[1] == G.C.dim[1], 'LED')
    assert(G.squares[a.PartyButton] and a.scripts.OnClick, 'invite key or click')
    a.Name:SetText('|cffffd200Toska|r')
    SocialUIFrame.RecentAlliesList.ScrollBox:Update()
    FlushTimers()
    assert(a.Name:GetText() == 'Toska', 'a recycled row kept the stock colour')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("SocialUIFrame: the terminal card runs a trace online and away, a DND line busy, pips offline, and follows the theme", f"""
    {UI_SHOW}
    local S = FS.SocialSkin.state
    local G = FS.GroupSkin
    local on, away, busy, off = S.ui[UI_CARDS[1]], S.ui[UI_CARDS[2]], S.ui[UI_CARDS[3]], S.ui[UI_CARDS[4]]
    assert(on and away and busy and off, 'cards not in the terminal record')
    assert(on.trace.shown and on.head.shown and not on.flat.shown and not on.dots.shown, 'online lane wrong')
    assert(away.trace.shown and away.trace.h < on.trace.h, 'away trace not lower than online')
    assert(busy.flat.shown and busy.dnd.shown and not busy.trace.shown, 'busy lane wrong')
    assert(off.dots.shown and not off.trace.shown and not off.flat.shown, 'offline lane wrong')
    local lit = 0
    for _, t in ipairs(off.pips) do
        assert(t.shown, 'pip hidden on a friend with a last online time')
        if math.abs(t.color[1] - G.C.violet[1]) < 0.01 and math.abs(t.color[3] - G.C.violet[3]) < 0.01 then lit = lit + 1 end
    end
    assert(lit > 0 and lit < 7, 'a month offline should burn some pips, lit ' .. lit)
    for _, t in ipairs(on.pips) do assert(not t.shown, 'pips on an online friend') end
    assert(on.trace.vertex[1] == G.C.cyan[1] and on.trace.vertex[3] == G.C.cyan[3], 'online trace not in the online colour')
    -- the head moves while the window is open
    local driver = S.driver
    assert(driver and driver.scripts.OnUpdate, 'no trace driver')
    local before = on.phase
    driver.scripts.OnUpdate(driver, 0.5)
    assert(on.phase ~= before, 'trace head did not move')
    -- a picked theme rewrites the palette in place; the cards repaint in it
    local P = FS.Theme.COLOR_POWER
    local old = {{ P[1], P[2], P[3] }}
    P[1], P[2], P[3] = 0.1, 0.9, 0.2
    FS.Theme.RebindColors()
    assert(G.C.cyan[1] == 0.1, 'the kit did not take the new power colour')
    assert(on.led.t.color[1] == 0.1 and on.led.t.color[2] == 0.9, 'LED did not repaint on the theme swap')
    assert(on.trace.vertex[1] == 0.1, 'trace did not repaint on the theme swap')
    P[1], P[2], P[3] = old[1], old[2], old[3]
    FS.Theme.RebindColors()
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("SocialUIFrame: the Battle.net bar is a band card, the ignore window a panel, the raid keys text keys", f"""
    {UI_SHOW}
    local bar = SocialUIFrame.BattleNetBar
    assert(bar.Background.alpha == 0 and bar.ControlsContainer.BattleNetBackground.alpha == 0, 'bar backdrops kept')
    assert(FS.GroupSkin.squares[bar.ControlsContainer.BattleNetMenuButton], 'menu key not squared')
    local band = FS.SocialSkin.state.uibar
    assert(band and band.box.ref, 'no Battle.net band')
    local sides = {{}}
    for _, pt in ipairs(band.box.ref.points) do sides[pt.point] = pt.rel end
    assert(sides.LEFT == SocialUIFrame and sides.RIGHT == SocialUIFrame, 'the band follows the 413 wide bar, not the window')
    SocialUIFrame.IgnoreListFrame:Show(); SocialUIFrame.RaidFrame:Show(); FlushTimers()
    assert(UI_IGNORE_SHELL.alpha == 0, 'ignore shell kept')
    local parts = FS.ButtonSkins.Parts
    assert(parts(SocialUIFrame.IgnoreListFrame.BlockButton) and parts(SocialUIFrame.IgnoreListFrame.UnblockButton), 'ignore keys')
    assert(parts(SocialUIFrame.RaidFrame.ConvertToRaidButton) and parts(SocialUIFrame.RaidFrame.RaidInfoButton), 'raid keys')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("combat: nothing is built while in combat, the build runs when it ends", """
    Reset()
    __combat = true
    FS = Load({ 'Theme', 'Layout', 'HeldArt', 'PanelSkins', 'ControlKit', 'ItemSlotSkins', 'TabSkins', 'ButtonSkins', 'Character', 'Commerce', 'GroupKit', 'Social' })
    local first = FriendsListFrame.ScrollBox.rows[1]
    assert(not FS.SocialSkin.state.rows[first], 'built in combat')
    assert(not FriendsFrame.fsSocialSkin, 'marked in combat')
    __combat = false
    Fire('PLAYER_REGEN_ENABLED'); FlushTimers()
    assert(FS.SocialSkin.state.rows[first] and FriendsFrame.fsSocialSkin, 'not built when combat ended')
""")

case("a client without the Who, Raid and ignore frames degrades quietly", f"""
    WhoFrame, RaidFrame, RaidInfoFrame, FriendsFrameBattlenetFrame = nil, nil, nil, nil
    FriendsFrame.IgnoreListWindow = nil
    {SHOW}
    assert(FS.SocialSkin.state.rows[FriendsListFrame.ScrollBox.rows[1]], 'friends not skinned')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("running the skin again changes nothing: no second card or hook per row", f"""
    {SHOW}
    local r = FriendsListFrame.ScrollBox.rows[1]
    local n = #r.regions
    FS.SocialSkin.Build(); FriendsListFrame.ScrollBox:Update(); FlushTimers()
    assert(#r.regions == n, 'regions grew: ' .. n .. ' -> ' .. #r.regions)
""")

SCENES = {
    "friends": "Fire('PLAYER_ENTERING_WORLD'); FS.Theme.SkinPanel(FriendsFrame, {title='social'}); FriendsFrame:Show(); FriendsListFrame:Show(); FriendsListFrame.ScrollBox.rows[2]:LockHighlight(); FlushTimers(); return DumpOps({ FriendsFrame })",
    "ignore": "Fire('PLAYER_ENTERING_WORLD'); FriendsFrame:Show(); FriendsFrame.IgnoreListWindow:Show(); FriendsFrame.IgnoreListWindow.ScrollBox.rows[2]:LockHighlight(); FlushTimers(); return DumpOps({ FriendsFrame.IgnoreListWindow })",
    "who": "Fire('PLAYER_ENTERING_WORLD'); FS.Theme.SkinPanel(FriendsFrame, {title='social'}); FriendsFrame:Show(); FriendsListFrame:Hide(); FriendsTabHeader:Hide(); WhoFrame:Show(); WhoFrame.ScrollBox.rows[1]:LockHighlight(); FlushTimers(); return DumpOps({ FriendsFrame })",
    "socialui": "Fire('PLAYER_ENTERING_WORLD'); FS.Theme.SkinPanel(SocialUIFrame, {title='social'}); SocialUIFrame:Show(); FlushTimers(); return DumpOps({ SocialUIFrame })",
    "raid": "Fire('PLAYER_ENTERING_WORLD'); FS.Theme.SkinPanel(FriendsFrame, {title='social'}); FriendsFrame:Show(); FriendsListFrame:Hide(); FriendsTabHeader:Hide(); RaidFrame:Show(); RaidInfoFrame:Show(); FlushTimers(); return DumpOps({ FriendsFrame, RaidInfoFrame })",
}

if __name__ == "__main__":
    raise SystemExit(H.main("social skin", SCENES))
