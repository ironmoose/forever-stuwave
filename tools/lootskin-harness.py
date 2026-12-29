#!/usr/bin/env python3
"""Runs the real Modules/Skins/Loot.lua headless against a mock loot window (tools/charskin_support.py).

Pinned: the loot window wears the panel skin with a `stuwave://loot` band and keeps its close key; every pooled row (item and
money) gets a cut card, a quality LED rail, five signal pips lit to the quality and the slot layer of the item button, while the
stock card art, quality stripe and highlight art are held; the item name keeps the stock vertex tint (white mono base); a row the
stock code re-inits repaints; a locked slot swaps the pips for an amber die; hover lights the card edge; nothing is written on a
Blizzard widget (no script, no attribute); a second scan builds nothing; nothing is built in combat.
The roll keys: need and greed draw one sprite of the baked atlas (media/loot_keys.tga: texcoords found in the committed file by pixel
match against the approved art, nearest filter, 18 x 18 pixels seated one pixel up and left of the old glyph box, full colour, a
roll the player cannot make desaturated at half alpha), transmog and pass keep their bitmap glyphs, and each hover plays a one shot
motion (die rattle, coin flip, pass stamp) from an animation group on a texture or a plain child frame, once per entry, never on a
disabled key, back at rest at the end.
Run `python3 tools/lootskin-harness.py [--png debug/loot]`. The mock is NOT the real client.
"""

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charskin_support import Harness  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ATLAS = ROOT / "forever-stuwave" / "Media" / "Textures" / "loot_keys.tga"
ART = ROOT / "tools" / "assets" / "loot_keys_art"


def art_texcoords() -> str:
    """Lua for ART_EXPECT: where each approved sprite sits in the committed atlas as { left, right, top, bottom }, found by matching its
    pixels (clear texels count as clear whatever their colour), so the skin's texcoords are checked against the real file."""
    from PIL import Image

    def ink(img):
        raw = img.tobytes()
        return b"".join(raw[i:i + 4] if raw[i + 3] else b"\0\0\0\0" for i in range(0, len(raw), 4))

    data = ATLAS.read_bytes()
    w, h = struct.unpack_from("<HH", data, 12)
    atlas = Image.frombytes("RGBA", (w, h), data[18:], "raw", "BGRA")
    found = {}
    for name, key in (("need_die", "die"), ("greed_coin", "coin")):
        art = Image.open(ART / f"{name}.png").convert("RGBA")
        sw, sh = art.size
        hits = [(x, y) for y in range(h - sh + 1) for x in range(w - sw + 1) if ink(atlas.crop((x, y, x + sw, y + sh))) == ink(art)]
        assert len(hits) == 1, f"{name} is in the atlas {len(hits)} times"
        x, y = hits[0]
        found[key] = "{ %r, %r, %r, %r }" % (x / w, (x + sw) / w, y / h, (y + sh) / h)
    return "ART_EXPECT = { die = %s, coin = %s }" % (found["die"], found["coin"])

BLIZZARD = r"""
local blz, tex, fstring, atex = BLZ.blz, BLZ.tex, BLZ.fstring, nil

-- a texture keeps its filter and texcoords; a loot_keys sprite is drawn in the render as a plain box (the die teal, the coin gold)
function Obj:RegisterForDrag(...) self.dragWith = { ... } end
if not Obj.GetEffectiveScale then function Obj:GetEffectiveScale() return 1 end end
function Obj:SetTexture(path, hwrap, vwrap, filter)
    self.path, self.color, self.filter = path, nil, filter
    if type(path) == "string" and path:find("loot_keys") then self.stock = { 0.13, 0.75, 0.72 } end
end
function Obj:SetTexCoord(l, r, t, b)
    self.tc = { l, r, t, b }
    if self.stock and l and l > 0.25 then self.stock = { 0.90, 0.75, 0.35 } end
end

-- animation groups as data: every step is kept, a group is played by hand (Finish ends it, as the engine does by itself)
local Anim, Group = {}, {}
local quiet = function(_, k) if type(k) == "string" and k:find("^Set") then return function() end end end
Anim.__index = function(self, k) return Anim[k] or quiet(self, k) end
Group.__index = function(self, k) return Group[k] or quiet(self, k) end
function Anim:SetOrder(v) self.order = v end
function Anim:SetDuration(v) self.dur = v end
function Anim:SetDegrees(v) self.degrees = v end
function Anim:SetOffset(x, y) self.ox, self.oy = x, y end
function Anim:SetOrigin(p, x, y) self.origin = { p, x, y } end
function Anim:SetScaleFrom(x, y) self.fx, self.fy = x, y end
function Anim:SetScaleTo(x, y) self.tx, self.ty = x, y end
function Anim:SetFromAlpha(v) self.fromAlpha = v end
function Anim:SetToAlpha(v) self.toAlpha = v end
function Group:CreateAnimation(kind)
    local a = setmetatable({ kind = kind }, Anim)
    self.anims[#self.anims + 1] = a
    return a
end
function Group:Play() self.playing = true; self.plays = self.plays + 1 end
function Group:Stop() self.playing = false end
function Group:Finish() self.playing = false end
function Group:IsPlaying() return self.playing end
function Group:SetScript(k, fn) self.scripts[k] = fn end
GROUPS = {}
function Obj:CreateAnimationGroup()
    local g = setmetatable({ owner = self, anims = {}, scripts = {}, plays = 0, playing = false }, Group)
    GROUPS[#GROUPS + 1] = g
    return g
end
-- what a group does, order by order: every step keeps the effect of the ones before it until the group ends
function Trace(group)
    local byOrder, last = {}, 0
    for _, a in ipairs(group.anims) do
        byOrder[a.order] = byOrder[a.order] or {}
        table.insert(byOrder[a.order], a)
        last = math.max(last, a.order)
    end
    local t = { seconds = 0, angle = 0, angles = {}, lift = 0, lifts = {}, scale = 1, scales = {}, orders = last }
    for o = 1, last do
        assert(byOrder[o], "a gap in the orders at " .. o)
        local len = 0
        for _, a in ipairs(byOrder[o]) do
            len = math.max(len, a.dur)
            if a.kind == "Rotation" then t.angle = t.angle + a.degrees
            elseif a.kind == "Translation" then t.lift = t.lift + a.oy
            elseif a.kind == "Scale" then
                assert(o == 1 or math.abs(a.fx - t.scale) < 1e-9, "a scale step does not start where the one before ended")
                t.scale = a.tx
            end
        end
        t.seconds = t.seconds + len
        t.angles[o], t.lifts[o], t.scales[o] = t.angle, t.lift, t.scale
    end
    return t
end
-- the first object under `root` (root included) that runs an OnUpdate
function AnyOnUpdate(root)
    for _, o in ipairs(ALL) do
        if o.scripts.OnUpdate or (o.hooks.OnUpdate and #o.hooks.OnUpdate > 0) then
            local p = o
            while p do
                if p == root then return o end
                p = p.parent
            end
        end
    end
end
-- the hover motion groups under the four roll frames (the PICK ring's pulse is counted apart, PickPulses)
local function RingHolders()
    local set = {}
    local S = FS.LootRollSkin and FS.LootRollSkin.state
    for _, k in pairs(S and S.keys or {}) do if k.ring then set[k.ring.holder] = true end end
    return set
end
function PickPulses()
    local set, n = RingHolders(), 0
    for _, g in ipairs(GROUPS) do if set[g.owner] then n = n + 1 end end
    return n
end
function RollGroups()
    local n = 0
    local rings = RingHolders()
    for _, g in ipairs(GROUPS) do
        local o = not rings[g.owner] and g.owner or nil
        while o and not (o.fsName and o.fsName:find("^GroupLootFrame%d$")) do o = o.parent end
        if o then n = n + 1 end
    end
    return n
end
local build = BuildBlizzard
local QUALITY_NAMES = { [0] = "Poor", "Common", "Uncommon", "Rare", "Epic", "Legendary" }
-- slot 1 coin, then four items: { texture, name, quantity, currencyID, quality, locked }
LOOT = {
    { "Interface\\Icons\\inv_misc_coin_01", "41 silver 12 copper", 1, nil, 1, false, "money" },
    { "Interface\\Icons\\inv_jewelry_trinket_01", "Cracked Totem Charm", 1, nil, 3, false },
    { "Interface\\Icons\\inv_misc_monsterscales_01", "Thunder Lizard Tail", 2, nil, 1, false },
    { "Interface\\Icons\\inv_bracer_01", "Stonehoof Wrist Wraps", 1, nil, 2, true },
    { "Interface\\Icons\\inv_misc_pelt_wolf_01", "Tattered Wolf Pelt", 1, nil, 0, false },
}
function GetLootSlotInfo(i) local l = LOOT[i]; return l[1], l[2], l[3], l[4], l[5], l[6] end
function GetNumLootItems() return #LOOT end
function BuildBlizzard()
    build()
    atex = BLZ.atex
    for k in pairs(_G) do
        if type(k) == "string" and (k:find("^LootFrame") or k:find("^GroupLoot") or k:find("^MasterLooter") or k:find("^GroupLootHistory")) then _G[k] = nil end
    end
    local win = blz("Frame", "LootFrame", UIParent, 220, 290)
    win.points[1] = { point = "TOPLEFT", rel = UIParent, relPoint = "TOPLEFT", x = 300, y = -100 }
    win.shown = false
    win.NineSlice = blz("Frame", nil, win, 220, 290)
    atex(win.NineSlice, nil, "BORDER", "UI-Frame-InnerTopLeft", 20, 20)
    win.Bg = tex(win, nil, "BACKGROUND")
    win.TitleContainer = blz("Frame", nil, win, 200, 20, "TOPLEFT", 10, -1)
    win.TitleContainer.TitleText = fstring(win.TitleContainer, nil, "ITEMS", 12)
    local close = blz("Button", "LootFrameClosePanelButton", win, 24, 24, "TOPRIGHT", -2, -2)
    tex(close, nil, "BACKGROUND")
    close.scripts.OnClick = function() win:Hide() end
    win.ClosePanelButton = close
    local box = blz("Frame", nil, win, 214, 260, "TOPLEFT", 4, -22)
    box.ScrollTarget = blz("Frame", nil, box, 214, 1)
    box.rows = {}
    box.ForEachFrame = function(self, fn) for _, r in ipairs(self.rows) do fn(r) end end
    box.Update = function() end
    box.FullUpdate = function() end
    box.SetDataProvider = function() end
    box.upper = tex(box, nil, "OVERLAY")
    box.lower = tex(box, nil, "OVERLAY")
    box.GetUpperShadowTexture = function(self) return self.upper end
    box.GetLowerShadowTexture = function(self) return self.lower end
    win.ScrollBox = box
    local bar = blz("Frame", nil, win, 16, 240, "TOPLEFT", 204, -28)
    bar.shown = false
    win.ScrollBar = bar
    local function item(row, i)
        local b = blz("Button", nil, row, 37, 37, "TOPLEFT", 5, -4)
        b.icon = tex(b, nil, "BORDER")
        b.NormalTexture = tex(b, nil, "ARTWORK")
        b.IconBorder = tex(b, nil, "OVERLAY")
        b.IconQuestTexture = tex(b, nil, "OVERLAY")
        b.Count = fstring(b, nil, "", 12, { 1, 1, 1, 1 })
        b.Count.points[1] = { point = "BOTTOMRIGHT", rel = b, relPoint = "BOTTOMRIGHT", x = -5, y = 2 }
        b.GetNormalTexture = function(self) return self.NormalTexture end
        b.scripts.OnEnter = function() end
        b.scripts.OnLeave = function() end
        b.scripts.OnClick = function() end
        b.scripts.OnMouseDown = function() end
        b.scripts.OnMouseUp = function() end
        return b
    end
    local function lootRow(i)
        local data = LOOT[i]
        local row = blz("Frame", nil, box.ScrollTarget, 202, 46, "TOPLEFT", 6, -(6 + (i - 1) * 48))
        row.slot = i
        row.NameFrame = atex(row, nil, "BACKGROUND", "looting_itemcard_bg", 202, 46)
        row.BorderFrame = atex(row, nil, "BORDER", "looting_itemcard_stroke_normal", 202, 46)
        row.IconQuestTexture = tex(row, nil, "OVERLAY")
        row.HighlightNameFrame = atex(row, nil, "OVERLAY", "looting_itemcard_stroke_clickstate", 202, 46)
        row.HighlightNameFrame.shown = false
        row.PushedNameFrame = atex(row, nil, "OVERLAY", "looting_itemcard_stroke_clickstate", 202, 46)
        row.PushedNameFrame.shown = false
        row.Item = item(row, i)
        row.Text = fstring(row, nil, "", 12, { 1, 0.82, 0, 1 })
        row.Text.w, row.Text.h = 150, 30
        row.Text.points[1] = { point = "TOPLEFT", rel = row.Item, relPoint = "TOPRIGHT", x = 8, y = -8 }
        if data[7] ~= "money" then
            row.QualityStripe = atex(row, nil, "BACKGROUND", "looting_raritytag_frame", 100, 13)
            row.QualityStripe.points[1] = { point = "TOPRIGHT", rel = row, relPoint = "TOPRIGHT", x = 0, y = 0 }
            row.QualityText = fstring(row, nil, "", 10, { 1, 1, 1, 1 })
            row.QualityText.points[1] = { point = "TOPRIGHT", rel = row, relPoint = "TOPRIGHT", x = -4, y = -2 }
        end
        row.GetSlotIndex = function(self) return self.slot end
        row.GetQuality = function(self) return LOOT[self.slot][5] end
        row.Init = function(self)
            local d = LOOT[self.slot]
            self.Text:SetText(d[2])
            self.Text:SetVertexColor(1, 1, 1, 1)
            self.Item.icon.path = d[1]
            if self.QualityText then self.QualityText:SetText(QUALITY_NAMES[d[5]]) end
            self.Item.Count:SetText(d[3] > 1 and d[3] or "")
        end
        row:Init()
        box.rows[#box.rows + 1] = row
        return row
    end
    for i = 1, #LOOT do lootRow(i) end
    win.rebuildRow = function(self, i) return lootRow(i) end
    if BuildRolls then BuildRolls() end
    if BuildHistory then BuildHistory() end
end


-- the roll history panel, as LootHistory.xml builds it (261 x 590, rows of 218 x 58)
HISTORY = {
    { name = "Cracked Totem Charm", itemHyperlink = 3, state = "winner", who = "Brannoch" },
    { name = "Stonehoof Wrist Wraps", itemHyperlink = 2, state = "pending", who = "Veyra" },
    { name = "Hawk Feather", itemHyperlink = 1, state = "passed" },
}
function BuildHistory()
    local win = blz("Frame", "GroupLootHistoryFrame", UIParent, 261, 590)
    win.points[1] = { point = "TOPLEFT", rel = UIParent, relPoint = "TOPLEFT", x = 150, y = -150 }
    win.shown = false
    win.NineSlice = blz("Frame", nil, win, 261, 590)
    atex(win.NineSlice, nil, "BORDER", "UI-Frame-InnerTopLeft", 20, 20)
    win.Bg = tex(win, nil, "BACKGROUND")
    win.TitleContainer = blz("Frame", nil, win, 240, 20, "TOPLEFT", 10, -1)
    win.TitleContainer.TitleText = fstring(win.TitleContainer, nil, "Loot Rolls", 12)
    local close = blz("Button", "GroupLootHistoryFrameClosePanelButton", win, 24, 24, "TOPRIGHT", -2, -2)
    tex(close, nil, "BACKGROUND")
    close.scripts.OnClick = function() win:Hide() end
    win.ClosePanelButton = close
    local drop = blz("Button", nil, win, 160, 22, "TOP", 1, -32)
    drop.points[1] = { point = "TOP", rel = win, relPoint = "TOP", x = 1, y = -32 }
    tex(drop, nil, "BACKGROUND")
    win.EncounterDropdown = drop
    local timer = blz("Frame", nil, win, 238, 13, "TOP", 0, -56)
    timer.points[1] = { point = "TOP", rel = drop, relPoint = "BOTTOM", x = 0, y = 0 }
    timer.Background = atex(timer, nil, "BACKGROUND", "lootroll-timer-background", 238, 13)
    timer.Fill = atex(timer, nil, "ARTWORK", "lootroll-timer-fill", 190, 9)
    timer.Border = atex(timer, nil, "OVERLAY", "lootroll-timer-border", 238, 13)
    win.Timer = timer
    local resize = blz("Button", nil, win, 32, 12, "TOP", 0, 3)
    resize.points[1] = { point = "TOP", rel = win, relPoint = "BOTTOM", x = 0, y = 3 }
    atex(resize, nil, "OVERLAY", "lootroll-resizehandle", 32, 12)
    resize.scripts.OnMouseDown = function() end
    win.ResizeButton = resize
    local box = blz("Frame", nil, win, 232, 496, "TOPLEFT", 6, -90)
    box.ScrollTarget = blz("Frame", nil, box, 232, 1)
    box.rows = {}
    box.ForEachFrame = function(self, fn) for _, r in ipairs(self.rows) do fn(r) end end
    box.Update = function() end
    win.ScrollBox = box
    local bar = blz("Frame", nil, win, 16, 480, "TOPLEFT", 240, -88)
    bar.shown = false
    win.ScrollBar = bar
    for i, h in ipairs(HISTORY) do
        local row = blz("Frame", nil, box.ScrollTarget, 218, 58, "TOPLEFT", 0, -((i - 1) * 60))
        row.Item = blz("Button", nil, row, 48, 48, "LEFT", 6, 0)
        row.Item.icon = tex(row.Item, nil, "BORDER")
        row.Item.NormalTexture = tex(row.Item, nil, "ARTWORK")
        row.Item.IconBorder = tex(row.Item, nil, "OVERLAY")
        row.Item.Count = fstring(row.Item, nil, "", 12, { 1, 1, 1, 1 })
        row.Item.GetNormalTexture = function(self) return self.NormalTexture end
        row.Item.scripts.OnEnter = function() end
        row.Item.scripts.OnLeave = function() end
        row.BackgroundArtFrame = blz("Frame", nil, row, 218, 58, "TOPLEFT", 0, 0)
        row.BackgroundArtFrame.NameFrame = atex(row.BackgroundArtFrame, nil, "BACKGROUND", "looting_itemcard_bg", 218, 58)
        row.BackgroundArtFrame.BorderFrame = atex(row.BackgroundArtFrame, nil, "BORDER", "lootroll-itementry-background", 218, 58)
        row.ItemName = fstring(row, nil, "", 12, { 1, 0.82, 0, 1 })
        row.ItemName.w, row.ItemName.h = 150, 32
        row.ItemName.points[1] = { point = "TOPLEFT", rel = row.Item, relPoint = "TOPRIGHT", x = 6, y = -2 }
        row.WinningRollInfo = blz("Frame", nil, row, 1, 1, "BOTTOMRIGHT", -7, 14)
        row.WinningRollInfo.WinningRoll = fstring(row.WinningRollInfo, nil, "", 12, { 1, 0.82, 0, 1 })
        row.WinningRollInfo.Check = atex(row.WinningRollInfo, nil, "ARTWORK", "lootroll-icon-checkmark", 16, 14)
        row.PendingRollInfo = blz("Frame", nil, row, 1, 1, "BOTTOMRIGHT", -7, 14)
        row.PendingRollInfo.CurrentWinnerText = fstring(row.PendingRollInfo, nil, "", 12, { 0.5, 0.5, 0.5, 1 })
        row.PendingRollInfo.WaitDot1 = atex(row.PendingRollInfo, nil, "ARTWORK", "lootroll-pendingdot", 4, 4)
        row.PendingRollInfo.WaitDot2 = atex(row.PendingRollInfo, nil, "ARTWORK", "lootroll-pendingdot", 4, 4)
        row.AllPassedInfo = blz("Frame", nil, row, 1, 1, "BOTTOMRIGHT", -7, 14)
        row.AllPassedInfo.AllPassedText = fstring(row.AllPassedInfo, nil, "All passed", 12, { 1, 0.1, 0.1, 1 })
        row.AllPassedInfo.Icon = atex(row.AllPassedInfo, nil, "ARTWORK", "lootroll-icon-checkmark", 15, 13)
        for _, pair in ipairs({ { row.WinningRollInfo, row.WinningRollInfo.WinningRoll }, { row.PendingRollInfo, row.PendingRollInfo.CurrentWinnerText },
            { row.AllPassedInfo, row.AllPassedInfo.AllPassedText } }) do
            pair[2].points[1] = { point = "RIGHT", rel = pair[1], relPoint = "RIGHT", x = 0, y = 0 }
        end
        row.PlayerRoll = blz("Frame", nil, row, 37, 33, "CENTER", 5, -4)
        row.PlayerRoll.PlayerRollIcon = tex(row.PlayerRoll, nil, "OVERLAY")
        row.Init = function(self, drop)
            self.dropInfo = drop
            self.ItemName:SetText(drop.name)
            self.ItemName:SetVertexColor(1, 1, 1, 1)
            self.Item.icon.path = "Interface\\Icons\\inv_misc_gem_01"
            self.WinningRollInfo:SetShown(drop.state == "winner")
            self.PendingRollInfo:SetShown(drop.state == "pending")
            self.AllPassedInfo:SetShown(drop.state == "passed")
            if drop.who then
                self.WinningRollInfo.WinningRoll:SetText(drop.who)
                self.PendingRollInfo.CurrentWinnerText:SetText(drop.who)
            end
        end
        row.GetElementData = function() return h end
        row:Init(h)
        box.rows[#box.rows + 1] = row
    end
    C_Item = C_Item or {}
    C_Item.GetItemQualityByID = function(link) return link end
end

-- the four group loot roll frames, as GroupLootFrameTemplate builds them (277 x 67)
ROLLS = {
    { "Interface\\Icons\\inv_jewelry_trinket_01", "Cracked Totem Charm", 1, 3, true, true, true, false },
    { "Interface\\Icons\\inv_bracer_01", "Stonehoof Wrist Wraps", 1, 2, true, true, true, false },
    { "Interface\\Icons\\inv_belt_01", "Palemane Plate Girdle", 1, 3, false, true, true, false },
    { "Interface\\Icons\\inv_sword_01", "Bristleback Cleaver", 1, 2, false, false, true, true },
}
-- the item world the advice reads: what each roll drops, what the player (a mail wearing shaman) wears and carries
ITEMS = {
    drop1 = { "INVTYPE_TRINKET", 4, 0, "Miscellaneous", 30 },
    drop2 = { "INVTYPE_WRIST", 4, 3, "Mail", 25 },
    drop3 = { "INVTYPE_WAIST", 4, 4, "Plate", 28 },
    drop4 = { "INVTYPE_2HWEAPON", 2, 8, "Two-Handed Swords", 27 },
    w13 = { "INVTYPE_TRINKET", 4, 0, "Miscellaneous", 26 }, w14 = { "INVTYPE_TRINKET", 4, 0, "Miscellaneous", 24 },
    w9 = { "INVTYPE_WRIST", 4, 3, "Mail", 22 }, w6 = { "INVTYPE_WAIST", 4, 3, "Mail", 20 },
    w16 = { "INVTYPE_2HWEAPON", 2, 8, "Two-Handed Swords", 25 },
    b1 = { "INVTYPE_WRIST", 4, 3, "Mail", 31 }, b2 = { "INVTYPE_WRIST", 4, 4, "Plate", 40 },
    b3 = { "INVTYPE_WRIST", 4, 3, "Mail", 45, 60 },
}
WORN = { [13] = "w13", [14] = "w14", [9] = "w9", [6] = "w6", [16] = "w16" }
BAGS = { "b1", "b2", "b3" }
KNOWN = { [8737] = true, [9077] = true, [9078] = true }
function GetLootRollItemLink(id) return "drop" .. id end
C_Item = C_Item or {}
C_Item.GetItemInfoInstant = function(link)
    local i = ITEMS[link]
    if not i then return nil end
    return 1, "Armor", i[4], i[1], 0, i[2], i[3]
end
C_Item.GetDetailedItemLevelInfo = function(link) local i = ITEMS[link]; return i and i[5] end
function GetItemInfo(link) local i = ITEMS[link]; if i then return link, link, 2, i[5], i[6] or 1 end end
function GetInventoryItemLink(unit, slot) return WORN[slot] end
C_Container = { GetContainerNumSlots = function(bag) return bag == 0 and #BAGS or 0 end,
    GetContainerItemLink = function(bag, slot) return bag == 0 and BAGS[slot] or nil end }
function IsPlayerSpell(id) return KNOWN[id] == true end
function UnitLevel() return 30 end
function UnitClass() return "Shaman", "SHAMAN" end
TIP = { lines = {} }
GameTooltip = setmetatable({}, { __index = function(_, k)
    if k == "SetOwner" then return function(_, owner) TIP.owner = owner; TIP.lines = {} end end
    if k == "SetText" or k == "AddLine" then return function(_, text, r, g, b) TIP.lines[#TIP.lines + 1] = { text, r, g, b } end end
    if k == "Show" then return function() TIP.shown = true end end
    if k == "Hide" then return function() TIP.shown = false end end
    if k == "IsOwned" then return function(_, f) return TIP.owner == f end end
end })
function GetLootRollItemInfo(id)
    local r = ROLLS[id]
    return r[1], r[2], r[3], r[4], false, r[5], r[6], false, 0, 0, 0, 0, r[8]
end
function BuildRolls()
    for i = 1, 4 do
        local f = blz("Frame", "GroupLootFrame" .. i, UIParent, 277, 67, "CENTER", 0, 0)
        f.points[1] = { point = "TOPLEFT", rel = UIParent, relPoint = "TOPLEFT", x = 60, y = -(100 + (i - 1) * 78) }
        f.shown = false
        f.id = i
        f.Background = tex(f, nil, "BACKGROUND")
        f.Border = tex(f, nil, "BORDER")
        f.Border.w, f.Border.h = 286, 76
        f.Border.points[1] = { point = "CENTER", rel = f, relPoint = "CENTER", x = 0, y = 0 }
        f.Name = fstring(f, nil, "Item Name", 12, { 1, 0.82, 0, 1 })
        f.Name.w, f.Name.h = 125, 30
        f.Name.points[1] = { point = "TOPLEFT", rel = f, relPoint = "TOPLEFT", x = 60, y = -15 }
        local icon = blz("Button", nil, f, 34, 34, "TOPLEFT", 10, -13)
        icon.Icon = tex(icon, nil, "ARTWORK")
        icon.Count = fstring(icon, nil, "", 12, { 1, 1, 1, 1 })
        icon.Count.points[1] = { point = "BOTTOMRIGHT", rel = icon, relPoint = "BOTTOMRIGHT", x = -5, y = 2 }
        icon.Border = atex(icon, nil, "OVERLAY", "loottoast-itemborder-green", 42, 42)
        icon.Border.points[1] = { point = "CENTER", rel = icon, relPoint = "CENTER", x = 0, y = 0 }
        icon.scripts.OnEnter = function() end
        icon.scripts.OnLeave = function() end
        icon.scripts.OnClick = function() end
        f.IconFrame = icon
        f.LootButtons = {}
        -- frame 2 is built as the live client builds it: the keys live only in a LootButtonContainer child
        local box = f
        if i == 2 then
            box = blz("Frame", nil, f, 1, 1, "TOPRIGHT", 0, 0)
            f.LootButtonContainer = box
        end
        local function key(name, id, atlas, point, relTo, relPoint, x, y)
            local b = blz("Button", nil, box, 32, 32, point, x, y)
            b.points[1] = { point = point, rel = relTo, relPoint = relPoint, x = x, y = y }
            b.id = id
            b.NormalTexture = atex(b, nil, "ARTWORK", "lootroll-toast-icon-" .. atlas .. "-up", 32, 32)
            b.pushedTex = atex(b, nil, "ARTWORK", "lootroll-toast-icon-" .. atlas .. "-down", 32, 32)
            b.highlightTex = atex(b, nil, "HIGHLIGHT", "lootroll-toast-icon-" .. atlas .. "-highlight", 32, 32)
            b.GetNormalTexture = function(self) return self.NormalTexture end
            b.scripts.OnClick = function() end
            b.scripts.OnEnter = function() end
            b.scripts.OnLeave = function() end
            f.LootButtons[#f.LootButtons + 1] = b
            return b
        end
        box.NeedButton = key("NeedButton", 1, "need", "TOPRIGHT", f, "TOPRIGHT", -44, -6)
        box.PassButton = key("PassButton", 0, "pass", "LEFT", box.NeedButton, "RIGHT", 6, 2)
        box.GreedButton = key("GreedButton", 2, "greed", "TOP", box.NeedButton, "BOTTOM", 0, 5)
        box.TransmogButton = key("TransmogButton", 4, "transmog", "CENTER", box.GreedButton, "CENTER", 0, 0)
        f.box = box
        local t = blz("StatusBar", nil, f, 190, 8, "BOTTOMLEFT", 3, 2)
        t.points[1] = { point = "BOTTOMLEFT", rel = f, relPoint = "BOTTOMLEFT", x = 3, y = 2 }
        t.Background = tex(t, nil, "BACKGROUND")
        t.barTex = tex(t, nil, "ARTWORK")
        t.lo, t.hi, t.value = 0, 60000, 0
        t.SetMinMaxValues = function(self, a, b) self.lo, self.hi = a, b end
        t.GetMinMaxValues = function(self) return self.lo, self.hi end
        t.SetValue = function(self, v) self.value = v end
        t.GetValue = function(self) return self.value end
        t.GetStatusBarTexture = function(self) return self.barTex end
        t.SetStatusBarColor = function() end
        f.Timer = t
        f.NeedRollAnim = blz("Frame", nil, f, 128, 128, "CENTER", 0, 0)
        f.NeedRollAnim.shown = false
        f.NeedRollAnim.RollNumber = fstring(f.NeedRollAnim, nil, "", 32)
        f.scripts.OnShow = function(self)
            local tx, name, count, quality, bop, canNeed, canGreed, canDE, _, _, _, _, canTransmog = GetLootRollItemInfo(self.rollID)
            self.IconFrame.Icon.path = tx
            self.Name:SetText(name)
            self.Name:SetVertexColor(1, 1, 1, 1)
            self.IconFrame.Count:SetText(count > 1 and count or "")
            self.box.NeedButton:SetEnabled(canNeed)
            self.box.TransmogButton:SetShown(canTransmog)
            self.box.GreedButton:SetShown(not canTransmog)
            self.box.GreedButton:SetEnabled(canGreed)
        end
    end
    function OpenRoll(i, left)
        local f = _G["GroupLootFrame" .. i]
        f.rollID = i
        f.Timer:SetMinMaxValues(0, 60000)
        f.Timer:SetValue(left or 60000)
        f:Show()
        return f
    end
end
"""

BLIZZARD += "\n" + art_texcoords() + "\n"

H = Harness({"ButtonSkins": "Core/ButtonSkins.lua", "FieldSkins": "Core/FieldSkins.lua", "Character": "Modules/Skins/Character.lua",
             "GroupKit": "Modules/Skins/GroupKit.lua", "Loot": "Modules/Skins/Loot.lua", "LootWeights": "Modules/Skins/LootWeights.lua", "LootAdvice": "Modules/Skins/LootAdvice.lua",
             "LootRolls": "Modules/Skins/LootRolls.lua"}, BLIZZARD)
case = H.case

OPEN = "Fire('PLAYER_ENTERING_WORLD'); LootFrame:Show(); FlushTimers()"

case("the window wears the panel skin with a loot band, its stock art is stripped and its close key skinned", f"""
    {OPEN}
    local w = LootFrame
    assert(w.fsSkinCache, 'no panel chrome')
    assert(w.fsPanelTitle and w.fsPanelTitle:GetText() == 'stuwave://loot', 'band label ' .. tostring(w.fsPanelTitle and w.fsPanelTitle:GetText()))
    assert(w.NineSlice.shown == false and w.Bg.shown == false, 'stock chrome kept')
    assert(FS.ButtonSkins.Parts(w.ClosePanelButton), 'close key not skinned')
    assert(w.ClosePanelButton.scripts.OnClick, 'close click lost')
    assert(w.ScrollBox.upper.alpha == 0 and w.ScrollBox.lower.alpha == 0, 'scroll shadows kept')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("every row holds the stock card art and wears a card, a quality rail and the slot layer", f"""
    {OPEN}
    local S = FS.LootSkin.state
    for i, r in ipairs(LootFrame.ScrollBox.rows) do
        local rec = S.rows[r]
        assert(rec, 'row ' .. i .. ' not skinned')
        for _, k in ipairs({{ 'NameFrame', 'BorderFrame', 'HighlightNameFrame', 'PushedNameFrame' }}) do
            assert(r[k].alpha == 0, 'row ' .. i .. ' kept ' .. k)
        end
        if r.QualityStripe then assert(r.QualityStripe.alpha == 0, 'quality stripe kept on row ' .. i) end
        assert(rec.plate and rec.led and rec.band, 'row ' .. i .. ' lacks card or rail')
        assert(r.Item.IconBorder.alpha == 0 and r.Item.NormalTexture.alpha == 0, 'slot art kept on row ' .. i)
        assert(FS.ItemSlotSkins.Parts(r.Item), 'slot layer missing on row ' .. i)
        assert(r.Item.scripts.OnClick, 'click lost on row ' .. i)
    end
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("the name is mono on a white base so the stock quality tint shows, the rarity word is muted mono", f"""
    {OPEN}
    for i, r in ipairs(LootFrame.ScrollBox.rows) do
        assert(r.Text.fontPath ~= 'stock.ttf', 'name not mono on row ' .. i)
        local c = r.Text.textColor
        assert(c[1] > 0.9 and c[2] > 0.9 and c[3] > 0.9, 'name base not white on row ' .. i)
        if r.QualityText then
            assert(r.QualityText.fontPath ~= 'stock.ttf', 'rarity word not mono on row ' .. i)
            assert(r.QualityText.textColor[1] < 0.7, 'rarity word not muted on row ' .. i)
        end
    end
""")

case("the rail and the five pips take the item quality: lit pips = quality (at least one), the rest dark", f"""
    {OPEN}
    local S = FS.LootSkin.state
    local want = {{ [1] = 0, [2] = 3, [3] = 1, [4] = 2, [5] = 1 }}
    for i, r in ipairs(LootFrame.ScrollBox.rows) do
        local rec = S.rows[r]
        assert(#rec.pips == 5, 'pip count ' .. #rec.pips)
        assert(rec.litCount == want[i], 'row ' .. i .. ' lit ' .. tostring(rec.litCount) .. ' want ' .. want[i])
    end
    local rare = S.rows[LootFrame.ScrollBox.rows[2]].ledColor
    assert(rare[3] > 0.9 and rare[1] < 0.3, 'rare rail not blue')
    local coin = S.rows[LootFrame.ScrollBox.rows[1]]
    assert(coin.ledColor[1] > 0.9 and coin.ledColor[2] > 0.7 and coin.ledColor[3] < 0.5, 'money rail not gold')
    for _, p in ipairs(coin.pips) do assert(not p.shown, 'pips on the coin row') end
""")

case("a row the stock code re-inits for another item repaints its rail and pips", f"""
    {OPEN}
    local S = FS.LootSkin.state
    local r = LootFrame.ScrollBox.rows[5]
    assert(S.rows[r].litCount == 1)
    LOOT[5][5] = 4; LOOT[5][2] = 'Epic Thing'
    r:Init()
    assert(S.rows[r].litCount == 4, 'pips not repainted: ' .. tostring(S.rows[r].litCount))
    local c = S.rows[r].ledColor
    assert(c[1] > 0.6 and c[3] > 0.9, 'rail not epic violet')
""")

case("a locked slot (still in a roll) shows an amber die in place of the pips", f"""
    {OPEN}
    local S = FS.LootSkin.state
    local locked = S.rows[LootFrame.ScrollBox.rows[4]]
    local open = S.rows[LootFrame.ScrollBox.rows[2]]
    assert(locked.die and locked.die.shown, 'no die on the locked row')
    assert(not (open.die and open.die.shown), 'die on an open row')
    for _, p in ipairs(locked.pips) do assert(not p.shown, 'pips kept on the locked row') end
    for _, p in ipairs(open.pips) do assert(p.shown, 'pips hidden on the open row') end
""")

case("hovering the item lights the card edge cyan and leaving puts it back", f"""
    {OPEN}
    local S = FS.LootSkin.state
    local r = LootFrame.ScrollBox.rows[2]
    local rec = S.rows[r]
    local idle = {{ rec.plate.ring.vertex[1], rec.plate.ring.vertex[2], rec.plate.ring.vertex[3] }}
    r.Item:RunScript('OnEnter')
    local v = rec.plate.ring.vertex
    assert(v[1] < 0.3 and v[2] > 0.8 and v[3] > 0.9, 'hover edge not cyan')
    r.Item:RunScript('OnLeave')
    v = rec.plate.ring.vertex
    assert(v[1] == idle[1] and v[2] == idle[2] and v[3] == idle[3], 'edge not restored')
""")

case("nothing is written on a Blizzard widget and a second scan builds nothing", f"""
    {OPEN}
    local n = ObjCount()
    Fire('PLAYER_ENTERING_WORLD'); LootFrame:Hide(); LootFrame:Show(); FlushTimers()
    LootFrame.ScrollBox:Update(); FlushTimers()
    assert(ObjCount() == n, 'rebuilt ' .. (ObjCount() - n) .. ' objects')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("nothing is built in combat; it is built when combat ends", f"""
    Reset()
    __combat = true
    Load({{ 'Theme', 'Layout', 'HeldArt', 'PanelSkins', 'ControlKit', 'ItemSlotSkins', 'TabSkins', 'ButtonSkins', 'FieldSkins', 'Character', 'GroupKit', 'Loot', 'LootWeights', 'LootAdvice', 'LootRolls' }})
    assert(not LootFrame.fsSkinCache, 'built in combat')
    __combat = false
    Fire('PLAYER_REGEN_ENABLED'); FlushTimers()
    assert(LootFrame.fsSkinCache, 'not built when combat ended')
""")

case("every edge a row skin draws lands on a whole screen pixel from the row's right and bottom edge, at 1.2 and at 1.0", f"""
    {OPEN}
    local r = LootFrame.ScrollBox.rows[2]
    local rec = FS.LootSkin.state.rows[r]
    for _, scale in ipairs({{ 1.2, 1.0 }}) do
        PPU = scale
        FS.ControlKit.Reseat()
        local _, _, W, H = Px(r, r)
        local n = 0
        for _, p in ipairs(rec.pips) do
            local l, t, rr, b = Px(p, r)
            for _, v in ipairs({{ W - rr, H - b, rr - l, b - t }}) do
                assert(Near(v, math.floor(v + 0.5), 0.02), 'pip edge ' .. v .. ' at scale ' .. scale)
            end
            n = n + 1
        end
        assert(n == 5)
    end
""")


OPEN_ROLLS = "Fire('PLAYER_ENTERING_WORLD'); FlushTimers(); for i = 1, 4 do OpenRoll(i) end; FlushTimers()"

case("roll frames: the stock toast art is held, each wears a card and a quality rail, the icon the slot layer", f"""
    {OPEN_ROLLS}
    local S = FS.LootRollSkin.state
    for i = 1, 4 do
        local f = _G['GroupLootFrame' .. i]
        local rec = S.frames[f]
        assert(rec, 'frame ' .. i .. ' not skinned')
        assert(f.Background.alpha == 0 and f.Border.alpha == 0, 'toast art kept on ' .. i)
        assert(f.IconFrame.Border.alpha == 0, 'icon border kept on ' .. i)
        assert(f.Timer.Background.alpha == 0 and f.Timer.barTex.alpha == 0, 'stock bar kept on ' .. i)
        assert(rec.plate and rec.led and rec.band, 'card or rail missing on ' .. i)
        assert(FS.ItemSlotSkins.Parts(f.IconFrame), 'slot layer missing on ' .. i)
        assert(f.IconFrame.scripts.OnClick, 'icon click lost on ' .. i)
        assert(f.Name.fontPath ~= 'stock.ttf' and f.Name.textColor[3] > 0.9, 'name not white mono on ' .. i)
    end
    local rare, uncommon = S.frames[GroupLootFrame1].ledColor, S.frames[GroupLootFrame2].ledColor
    assert(rare[3] > 0.9 and uncommon[2] > 0.9 and uncommon[1] < 0.3, 'rail colours')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("roll keys: need and greed are sprite keys, transmog a gold star and pass a pink cross glyph, each a cut key over the stock button", OPEN_ROLLS + r"""
    local S = FS.LootRollSkin.state
    local f = GroupLootFrame1
    local want = { NeedButton = 'art', GreedButton = 'art', PassButton = 'x', TransmogButton = 'star' }
    for key, kind in pairs(want) do
        local b = f[key]
        local k = S.keys[b]
        assert(k and k.plate and k.led, key .. ' not a cut key')
        if kind == 'art' then
            assert(k.art and k.glyph == nil, key .. ' is not a sprite key')
        else
            assert(k.glyph and k.glyph.name == kind and k.art == nil, key .. ' not a ' .. kind .. ' glyph key')
        end
        assert(b.NormalTexture.alpha == 0 and b.pushedTex.alpha == 0 and b.highlightTex.alpha == 0, key .. ' stock art kept')
        assert(b.scripts.OnClick, key .. ' click lost')
    end
    local need, pass = S.keys[f.box.NeedButton], S.keys[f.box.PassButton]
    assert(need.color[3] > 0.9 and need.color[1] < 0.3, 'need LED not cyan')
    assert(pass.color[1] > 0.9 and pass.color[3] > 0.4 and pass.color[2] < 0.4, 'pass not pink')
    assert(S.keys[f.box.GreedButton].color[1] > 0.9 and S.keys[f.box.GreedButton].color[3] < 0.4, 'greed LED not gold')
    local star = GroupLootFrame4.TransmogButton
    assert(S.keys[star].color[1] > 0.9 and S.keys[star].color[3] < 0.4, 'transmog not gold')
    for _, r in ipairs(pass.glyph.rects) do assert(r.color[1] > 0.9 and r.color[2] < 0.4 and r.color[3] > 0.4 and r.color[4] == 1, 'pass rect not pink') end
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("keys that live in the card's LootButtonContainer (the live client's layout) are found and skinned like keys on the card", OPEN_ROLLS + r"""
    local S = FS.LootRollSkin.state
    local f = GroupLootFrame2
    assert(f.NeedButton == nil and f.LootButtonContainer, 'stub: frame 2 must hold its keys in a container only')
    for _, key in ipairs({ 'NeedButton', 'GreedButton', 'PassButton', 'TransmogButton' }) do
        local b = f.LootButtonContainer[key]
        assert(S.keys[b] and S.keys[b].plate, key .. ' in the container not skinned')
        assert(b.NormalTexture.alpha == 0, key .. ' in the container kept its stock art')
    end
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("need and greed draw their sprite of the atlas: nearest filter, the approved texcoords, 18 x 18 pixels one pixel up and left of the old glyph box, clear of the LED line", OPEN_ROLLS + r"""
    local S = FS.LootRollSkin.state
    local f = GroupLootFrame1
    local path = 'Interface\\AddOns\\forever-stuwave\\Media\\Textures\\loot_keys.tga'
    for key, which in pairs({ NeedButton = 'die', GreedButton = 'coin' }) do
        local b = f[key]
        local k = S.keys[b]
        local t = k.art
        assert(t.kind == 'Texture' and t.path == path, key .. ' path ' .. tostring(t.path))
        assert(t.filter == 'NEAREST', key .. ' filter ' .. tostring(t.filter))
        assert(t.layer == 'OVERLAY', key .. ' layer')
        for i = 1, 4 do assert(t.tc[i] == ART_EXPECT[which][i], key .. ' texcoord ' .. i .. ' ' .. tostring(t.tc[i])) end
        assert(t.vertex == nil or (t.vertex[1] == 1 and t.vertex[2] == 1 and t.vertex[3] == 1), key .. ' sprite is tinted')
        for _, scale in ipairs({ 1.2, 1.0 }) do
            PPU = scale
            FS.ControlKit.Reseat()
            local pl, pt, pr, pb = Px(k.plate.fill, b)
            assert(Near(pr - pl, 24) and Near(pb - pt, 24), key .. ' key size')
            Expect(t, b, pl + 3, pt + 1, 18, 18, key .. ' sprite at ' .. scale)
            Expect(k.led, b, pl + 4, pt + 20, 16, 2, key .. ' LED line at ' .. scale)
            local l, tp, r, bt = Px(t, b)
            for _, v in ipairs({ l, tp, r, bt }) do assert(Near(v, math.floor(v + 0.5), 0.02), key .. ' edge ' .. v .. ' at ' .. scale) end
            assert(bt <= pt + 20, key .. ' sprite reaches the LED line')
            assert(Near((l + r) / 2, pl + 12, 0.01), key .. ' not centred across the key')
        end
    end
""")

case("a roll the player can make shows its sprite in full colour and a hover leaves it so; one it cannot make is desaturated at half alpha with no LED", OPEN_ROLLS + r"""
    local S = FS.LootRollSkin.state
    local ok = S.keys[GroupLootFrame1.NeedButton]
    assert(ok.art.desat == false and ok.art.alpha == 1, 'enabled need not full colour')
    local greed = S.keys[GroupLootFrame1.GreedButton]
    GroupLootFrame1.GreedButton:RunScript('OnEnter')
    assert(greed.art.desat == false and greed.art.alpha == 1, 'hover changed the sprite')
    assert(greed.plate.ring.vertex[1] ~= 0.227, 'hover did not light the edge')
    GroupLootFrame1.GreedButton:RunScript('OnLeave')
    local f = GroupLootFrame3
    local k = S.keys[f.box.NeedButton]
    assert(not f.box.NeedButton:IsEnabled(), 'stub: need should be off on frame 3')
    assert(k.art.desat == true and k.art.alpha == 0.5, 'blocked need not desaturated at half alpha')
    assert(k.led.alpha == 0 or not k.led.shown, 'LED lit on a blocked key')
    -- the roll becomes possible: the colour comes back
    f.box.NeedButton:SetEnabled(true)
    assert(k.art.desat == false and k.art.alpha == 1 and k.led.shown, 'colour did not come back')
    f.box.NeedButton:SetEnabled(false)
    -- greed on the transmog roll is off as well
    local g = S.keys[GroupLootFrame4.GreedButton]
    assert(g.art.desat == true and g.art.alpha == 0.5, 'blocked greed not desaturated at half alpha')
    -- the glyph keys keep their paint: steel at half alpha when off
    for _, key in ipairs({ 'PassButton', 'TransmogButton' }) do
        local b = GroupLootFrame4[key]
        local gk = S.keys[b]
        b:Disable()
        for _, r in ipairs(gk.glyph.rects) do
            assert(r.color[1] < 0.7 and r.color[3] > 0.5 and r.color[2] > 0.5 and r.color[4] == 0.5, key .. ' glyph not steel at half alpha')
        end
        assert(not gk.led.shown, key .. ' LED lit')
        b:Enable()
        assert(gk.glyph.rects[1].color[4] == 1, key .. ' glyph did not come back')
    end
    -- the plate hover still lights an enabled key's edge
    local idle = greed.plate.ring.vertex[1]
    GroupLootFrame1.GreedButton:RunScript('OnEnter')
    assert(greed.plate.ring.vertex[1] ~= idle, 'hover did not repaint')
    GroupLootFrame1.GreedButton:RunScript('OnLeave')
""")

case("the pass cross keeps its bitmap on the same pixels, now on a plain child frame of the key", OPEN_ROLLS + r"""
    local S = FS.LootRollSkin.state
    local b = GroupLootFrame1.PassButton
    local k = S.keys[b]
    local holder = k.glyph.rects[1].parent
    assert(holder ~= b and holder.kind == 'Frame' and holder.parent == b and not holder.blizz, 'rects are not on a plain child frame')
    assert(holder.mouse == false, 'the child frame takes the mouse')
    assert(next(holder.scripts) == nil, 'the child frame has scripts')
    for _, r in ipairs(k.glyph.rects) do assert(r.parent == holder, 'a rect is outside the child frame') end
    local pl, pt = Px(k.plate.fill, b)
    Expect(holder, b, pl + 4, pt + 2, 16, 16, 'child frame on the old glyph box')
    -- the first run of the cross (row 5, column 4 of the 16 x 16 bitmap) is where it always was
    Expect(k.glyph.rects[1], b, pl + 4 + 3, pt + 2 + 4, 2, 1, 'first run of the cross')
    local star = S.keys[GroupLootFrame4.TransmogButton]
    assert(star.glyph.rects[1].parent == GroupLootFrame4.TransmogButton, 'the star moved off the key')
    Expect(star.glyph.rects[1], GroupLootFrame4.TransmogButton, pl + 4 + 7, pt + 2 + 3, 2, 1, 'first run of the star')
""")

case("hover motions: one animation group per motion key, on a texture or a plain child frame, never on a stock widget, no OnUpdate", OPEN_ROLLS + r"""
    local S = FS.LootRollSkin.state
    assert(RollGroups() == 12, 'groups under the four roll frames: ' .. RollGroups())
    for _, g in ipairs(GROUPS) do
        local o = g.owner
        assert(o.kind == 'Texture' or (o.kind == 'Frame' and not o.blizz), 'a group on a ' .. o.kind .. ' that is stock')
        assert(g.scripts.OnUpdate == nil, 'a group script')
    end
    for i = 1, 4 do
        local f = _G['GroupLootFrame' .. i]
        assert(S.keys[f.box.NeedButton].motion.owner == S.keys[f.box.NeedButton].art, 'rattle not on the sprite')
        assert(S.keys[f.box.GreedButton].motion.owner == S.keys[f.box.GreedButton].art, 'flip not on the sprite')
        assert(S.keys[f.box.PassButton].motion.owner == S.keys[f.box.PassButton].glyph.rects[1].parent, 'stamp not on the glyph frame')
        assert(S.keys[f.box.TransmogButton].motion == nil, 'the star moves')
    end
    for i = 1, 4 do assert(AnyOnUpdate(_G['GroupLootFrame' .. i]) == nil, 'an OnUpdate runs under roll frame ' .. i) end
    -- no hover motion plays until the pointer comes (the PICK ring's pulse is the one that runs on its own)
    local rings = {}
    for _, k in pairs(S.keys) do if k.ring then rings[k.ring.holder] = true end end
    for _, g in ipairs(GROUPS) do
        if not rings[g.owner] then assert(g.plays == 0 and not g.playing, 'a group played on its own') end
    end
""")

case("need die rattle: five steps over 0.4 s that rest at -14, 12, -8, 5 and 0 degrees with a 2 px hop up and back, ending exactly at rest", OPEN_ROLLS + r"""
    local S = FS.LootRollSkin.state
    local b = GroupLootFrame1.NeedButton
    local g = S.keys[b].motion
    local t = Trace(g)
    assert(t.orders == 5 and Near(t.seconds, 0.4, 1e-9), 'steps ' .. t.orders .. ' over ' .. t.seconds)
    for i, want in ipairs({ -14, 12, -8, 5, 0 }) do assert(Near(t.angles[i], want, 1e-9), 'angle after step ' .. i .. ' is ' .. t.angles[i]) end
    assert(Near(t.angle, 0, 1e-9) and Near(t.lift, 0, 1e-9) and t.scale == 1, 'does not end at rest')
    local peak = 0
    for _, v in ipairs(t.lifts) do assert(v >= -1e-9, 'the die dips below its seat'); peak = math.max(peak, v) end
    assert(Near(peak, FS.ControlKit.U(b, 2), 1e-9), 'hop is ' .. peak .. ' units')
    local px = peak * PPU
    assert(px >= 1 and px <= 2.001, 'hop is ' .. px .. ' px')
    local rot = 0
    for _, a in ipairs(g.anims) do
        if a.kind == 'Rotation' then
            rot = rot + 1
            assert(a.origin and a.origin[1] == 'CENTER' and a.origin[2] == 0 and a.origin[3] == 0, 'rotation not about the centre')
            assert(Near(a.dur, 0.08, 1e-9), 'step length')
        end
    end
    assert(rot == 5, 'rotations ' .. rot)
""")

case("greed coin flip: width 1 to 0.15 to 1 over 0.4 s, height untouched, ending exactly at rest", OPEN_ROLLS + r"""
    local S = FS.LootRollSkin.state
    local g = S.keys[GroupLootFrame1.GreedButton].motion
    local t = Trace(g)
    assert(t.orders == 2 and Near(t.seconds, 0.4, 1e-9), 'steps ' .. t.orders .. ' over ' .. t.seconds)
    assert(Near(t.scales[1], 0.15, 1e-9) and t.scale == 1, 'scale ' .. t.scales[1] .. ' to ' .. t.scale)
    for _, a in ipairs(g.anims) do
        assert(a.kind == 'Scale' and a.fy == 1 and a.ty == 1, 'only the width moves')
        assert(a.origin and a.origin[1] == 'CENTER', 'scale not about the centre')
    end
    assert(g.anims[1].fx == 1 and g.anims[2].tx == 1, 'does not start and end at full width')
""")

case("pass stamp: the glyph frame drops in from 1.6 x to 1 x while it fades from 0 to 1 over 0.15 s", OPEN_ROLLS + r"""
    local S = FS.LootRollSkin.state
    local g = S.keys[GroupLootFrame1.PassButton].motion
    local t = Trace(g)
    assert(t.orders == 1 and Near(t.seconds, 0.15, 1e-9) and t.scale == 1, 'steps ' .. t.orders .. ' over ' .. t.seconds)
    local scale, alpha
    for _, a in ipairs(g.anims) do
        if a.kind == 'Scale' then scale = a elseif a.kind == 'Alpha' then alpha = a end
    end
    assert(scale and scale.fx == 1.6 and scale.fy == 1.6 and scale.tx == 1 and scale.ty == 1, 'scale from 1.6 to 1')
    assert(scale.origin and scale.origin[1] == 'CENTER', 'scale not about the centre')
    assert(alpha and alpha.fromAlpha == 0 and alpha.toAlpha == 1, 'alpha from 0 to 1')
""")

case("a hover plays the motion once per entry, not over a running one, not on a key that cannot be pressed, and also in combat", OPEN_ROLLS + r"""
    local S = FS.LootRollSkin.state
    local f = GroupLootFrame1
    for _, key in ipairs({ 'NeedButton', 'GreedButton', 'PassButton' }) do
        local b = f[key]
        local g = S.keys[b].motion
        b:RunScript('OnEnter')
        assert(g.plays == 1 and g.playing, key .. ' did not play on entry')
        b:RunScript('OnLeave')
        b:RunScript('OnEnter')
        assert(g.plays == 1, key .. ' restarted over a running motion')
        g:Finish()
        b:RunScript('OnLeave')
        b:RunScript('OnEnter')
        assert(g.plays == 2, key .. ' did not play on a second entry')
        g:Finish()
        __combat = true
        b:RunScript('OnLeave')
        b:RunScript('OnEnter')
        __combat = false
        assert(g.plays == 3, key .. ' does not play in combat')
        g:Finish()
    end
    local blocked = GroupLootFrame3.NeedButton
    assert(not blocked:IsEnabled(), 'stub: need should be off on frame 3')
    blocked:RunScript('OnEnter')
    assert(S.keys[blocked].motion.plays == 0, 'the motion played on a key that cannot be pressed')
    local star = GroupLootFrame4.TransmogButton
    star:RunScript('OnEnter')
    assert(S.keys[star].motion == nil and #DEGRADED == 0, 'the star')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("a transmog roll shows the transmog key where greed was and still skins both", f"""
    {OPEN_ROLLS}
    local f = GroupLootFrame4
    assert(f.box.TransmogButton.shown and not f.box.GreedButton.shown, 'stub: transmog roll')
    local S = FS.LootRollSkin.state
    assert(S.keys[f.box.TransmogButton] and S.keys[f.box.GreedButton], 'a key is missing')
""")

case("the fuse follows the stock timer: cyan, amber under 35 percent, pink under 10 percent with a pink card edge", f"""
    {OPEN_ROLLS}
    local S = FS.LootRollSkin.state
    local f = GroupLootFrame1
    local rec = S.frames[f]
    local function colour(t) return t.color or {{ 0, 0, 0, 0 }} end
    f.Timer:SetValue(48000)
    assert(colour(rec.fuse)[3] > 0.9 and colour(rec.fuse)[1] < 0.3, 'fuse not cyan at 80 percent')
    f.Timer:SetValue(18000)
    assert(colour(rec.fuse)[1] > 0.9 and colour(rec.fuse)[2] > 0.6 and colour(rec.fuse)[3] < 0.5, 'fuse not amber at 30 percent')
    f.Timer:SetValue(3000)
    local c = colour(rec.fuse)
    assert(c[1] > 0.9 and c[2] < 0.4 and c[3] > 0.4, 'fuse not pink at 5 percent')
    assert(rec.plate.ring.vertex[1] > 0.9 and rec.plate.ring.vertex[2] < 0.4, 'card edge not pink under 10 percent')
    -- the width follows the value
    f.Timer:SetValue(30000)
    local _, _, w = Px(rec.fuse, rec.fuse)
    local _, _, tw = Px(rec.track, rec.track)
    assert(math.abs(w / tw - 0.5) < 0.03, 'fuse width ' .. w .. ' of ' .. tw)
    f.Timer:SetValue(0)
    local _, _, w0 = Px(rec.fuse, rec.fuse)
    assert(w0 <= 1, 'fuse not empty at zero')
""")

case("roll frames: nothing is written on a Blizzard widget, a second pass builds nothing, nothing is built in combat", f"""
    {OPEN_ROLLS}
    local n = ObjCount()
    for i = 1, 4 do _G['GroupLootFrame' .. i]:Hide(); _G['GroupLootFrame' .. i]:Show() end
    Fire('PLAYER_ENTERING_WORLD'); FlushTimers()
    assert(ObjCount() == n, 'rebuilt ' .. (ObjCount() - n))
    Reset()
    __combat = true
    Load({{ 'Theme', 'Layout', 'HeldArt', 'PanelSkins', 'ControlKit', 'ItemSlotSkins', 'TabSkins', 'ButtonSkins', 'FieldSkins', 'Character', 'GroupKit', 'Loot', 'LootWeights', 'LootAdvice', 'LootRolls' }})
    assert(not _G.FS.LootRollSkin.state.frames[GroupLootFrame1], 'built in combat')
    __combat = false
    Fire('PLAYER_REGEN_ENABLED'); FlushTimers()
    assert(_G.FS.LootRollSkin.state.frames[GroupLootFrame1], 'not built when combat ended')
""")


OPEN_HISTORY = "Fire('PLAYER_ENTERING_WORLD'); GroupLootHistoryFrame:Show(); FlushTimers()"

case("history: the panel skin with a rolls band, stock timer art held and its fill tinted cyan, the resize grip drawn by us", f"""
    {OPEN_HISTORY}
    local w = GroupLootHistoryFrame
    assert(w.fsSkinCache, 'no panel chrome')
    assert(w.fsPanelTitle and w.fsPanelTitle:GetText() == 'stuwave://rolls', 'band label')
    assert(FS.ButtonSkins.Parts(w.ClosePanelButton), 'close key')
    assert(w.Timer.Background.alpha == 0 and w.Timer.Border.alpha == 0, 'timer art kept')
    assert(w.Timer.Fill.vertex and w.Timer.Fill.vertex[3] > 0.9 and w.Timer.Fill.vertex[1] < 0.3, 'timer fill not cyan')
    assert(w.ResizeButton.scripts.OnMouseDown, 'resize click lost')
    assert(FS.LootRollSkin.state.grip, 'no resize grip')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("history: every row is a card with a quality rail, the slot layer, mono texts and the stock art held", f"""
    {OPEN_HISTORY}
    local S = FS.LootRollSkin.state
    for i, r in ipairs(GroupLootHistoryFrame.ScrollBox.rows) do
        local rec = S.rows[r]
        assert(rec and rec.plate and rec.led, 'row ' .. i .. ' not a card')
        assert(r.BackgroundArtFrame.NameFrame.alpha == 0 and r.BackgroundArtFrame.BorderFrame.alpha == 0, 'row art kept on ' .. i)
        assert(FS.ItemSlotSkins.Parts(r.Item), 'slot layer missing on ' .. i)
        assert(r.ItemName.fontPath ~= 'stock.ttf' and r.ItemName.textColor[3] > 0.9, 'name on ' .. i)
        assert(r.WinningRollInfo.WinningRoll.fontPath ~= 'stock.ttf', 'winner text on ' .. i)
        assert(r.AllPassedInfo.AllPassedText.fontPath ~= 'stock.ttf', 'passed text on ' .. i)
    end
    local rare = S.rows[GroupLootHistoryFrame.ScrollBox.rows[1]].ledColor
    assert(rare[3] > 0.9 and rare[1] < 0.3, 'rare rail')
    -- the stock re-init for another drop repaints the rail
    local r = GroupLootHistoryFrame.ScrollBox.rows[3]
    r:Init({{ name = 'Epic Thing', itemHyperlink = 4, state = 'winner', who = 'Veyra' }})
    local c = S.rows[r].ledColor
    assert(c[1] > 0.6 and c[3] > 0.9, 'rail not epic after Init')
""")

case("history: nothing is written on a Blizzard widget and a second pass builds nothing", f"""
    {OPEN_HISTORY}
    local n = ObjCount()
    GroupLootHistoryFrame:Hide(); GroupLootHistoryFrame:Show(); Fire('PLAYER_ENTERING_WORLD'); FlushTimers()
    assert(ObjCount() == n, 'rebuilt ' .. (ObjCount() - n))
""")


case("advice rules: each case gives its chip, colour and the key it suggests", r"""
    local A = FS.LootAdvice
    local function J(f) return A.Judge(f) end
    local base = { loc = "INVTYPE_WRIST", class = 4, sub = 3, armorMax = 3, canNeed = true, worn = { 30 } }
    local function with(t) local o = {} for k, v in pairs(base) do o[k] = v end for k, v in pairs(t) do o[k] = v end return o end
    local cases = {
        { with({ ilvl = 35 }), "UPGRADE +5", "green", "need" },
        { with({ ilvl = 31 }), "SIDE +1", "amber", "greed" },
        { with({ ilvl = 29 }), "SIDE -1", "amber", "greed" },
        { with({ ilvl = 26 }), "DOWNGRADE -4", "steel", "greed" },
        { with({ ilvl = 33, bag = 36 }), "BAG HAS BETTER", "amber", "greed" },
        { with({ ilvl = 40, bag = 36 }), "UPGRADE +4", "green", "need" },
        { with({ ilvl = 20, worn = { false } }), "EMPTY SLOT", "green", "need" },
        { with({ ilvl = 35, sub = 4 }), "CAN'T USE", "red", "greed" },
        { with({ ilvl = 35, sub = 1 }), "OFF ARMOR", "steel", "greed" },
        { with({ ilvl = 35, canNeed = false }), "CAN'T USE", "red", "greed" },
        { with({ loc = "INVTYPE_FINGER", sub = 0, ilvl = 30, worn = { 27, 34 } }), "RING +3", "green", "need" },
        { with({ loc = "INVTYPE_TRINKET", sub = 0, ilvl = 30, worn = { 31, false } }), "EMPTY SLOT", "green", "need" },
        { with({ loc = "INVTYPE_CLOAK", sub = 1, ilvl = 35 }), "UPGRADE +5", "green", "need" },
        { { class = 9, subName = "Tailoring", professions = { tailoring = 142 } }, "TAILORING", "cyan", "need" },
        { { class = 9, subName = "Tailoring", professions = { mining = 80 } }, "NOT YOURS", "steel", "greed" },
    }
    for i, c in ipairs(cases) do
        local a = J(c[1])
        assert(a, 'case ' .. i .. ' gave nothing')
        assert(a.text == c[2] and a.color == c[3] and a.pick == c[4], 'case ' .. i .. ': ' .. a.text .. ' ' .. a.color .. ' ' .. a.pick)
        assert(type(a.tip) == 'string' and #a.tip > 20, 'case ' .. i .. ' has no plain words')
    end
    assert(J({ class = 0, loc = "" }) == nil, 'a potion got advice')
    assert(J(with({ ilvl = nil })) == nil, 'an uncached drop got advice')
    assert(J(nil) == nil)
""")

case("advice on the cards: the drop is read against worn gear and bags, the chip and detail sit under the name", OPEN_ROLLS + r"""
    local S = FS.LootRollSkin.state
    local want = {
        { "TRINKET +6", "weaker 24", "NeedButton" },
        { "BAG HAS BETTER", "worn 22, bag 31", "GreedButton" },
        { "CAN'T USE", "plate, you wear mail", "GreedButton" },
        { "CAN'T USE", "need is locked", "TransmogButton" },
    }
    for i, w in ipairs(want) do
        local f = _G['GroupLootFrame' .. i]
        local a = S.frames[f].advice
        assert(a.chip.shown and a.text:GetText() == w[1], 'frame ' .. i .. ' chip ' .. tostring(a.text:GetText()))
        -- the whole detail, or its start cut with '..' to the room left of the keys
        local d = a.detail:GetText()
        assert(a.detail.shown and (d == w[2] or (d:sub(-2) == '..' and w[2]:sub(1, #d - 2) == d:sub(1, -3))), 'frame ' .. i .. ' detail ' .. tostring(d))
        -- under the name text (42 down), left with it (60 in), clear of the keys and above the fuse
        local l, t, r, b = Px(a.chip, f)
        assert(Near(l, math.floor(60 * PPU + 0.5), 0.02) and Near(t, math.floor(42 * PPU + 0.5) + 1, 0.02), 'frame ' .. i .. ' chip at ' .. l .. ',' .. t)
        local _, _, dr, db = Px(a.detail, f)
        local kl = Px(f.box.NeedButton, f)
        local _, ft = Px(S.frames[f].fuse, f)
        assert(dr <= kl and db <= ft and b <= ft, 'frame ' .. i .. ' line runs into the keys or the fuse')
        -- the suggested key wears the ring, no other key does
        for _, key in ipairs({ 'NeedButton', 'GreedButton', 'TransmogButton', 'PassButton' }) do
            local k = S.keys[f.box[key]]
            local on = k.ring and k.ring.holder.shown or false
            assert(on == (key == w[3]), 'frame ' .. i .. ' ring on ' .. key .. ' is ' .. tostring(on))
        end
        -- PICK only beside a whole detail; a cut detail took its room
        assert(not a.pick.shown or d == w[2], 'frame ' .. i .. ' PICK beside a cut detail')
    end
    -- a bag item the player cannot wear (plate) or is too low for (level 60) does not count
    assert(PickPulses() == 4, 'pulses ' .. PickPulses())
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\n'))
""")

case("advice tooltip: hovering the chip says the verdict, the detail, why in plain words and which key to press", OPEN_ROLLS + r"""
    local a = FS.LootRollSkin.state.frames[GroupLootFrame2].advice
    a.chip:RunScript('OnEnter')
    assert(TIP.shown and TIP.owner == a.chip, 'no tooltip')
    assert(TIP.lines[1][1] == 'BAG HAS BETTER', 'title ' .. tostring(TIP.lines[1][1]))
    assert(TIP.lines[2][1] == 'worn 22, bag 31')
    assert(TIP.lines[3][1]:find('Equip that and greed this'), 'reason ' .. TIP.lines[3][1])
    assert(TIP.lines[4][1] == 'Press GREED.', 'key line ' .. TIP.lines[4][1])
    a.chip:RunScript('OnLeave')
    assert(not TIP.shown, 'tooltip stayed')
""")

case("advice: a key the player cannot press is never lit, and the setting off clears the line and the ring", OPEN_ROLLS + r"""
    local S = FS.LootRollSkin.state
    local f = GroupLootFrame1
    f.box.NeedButton:SetEnabled(false)
    FS.LootRollSkin.PaintAdvice(f)
    assert(not S.keys[f.box.NeedButton].ring.holder.shown, 'a disabled key glows')
    assert(not S.frames[f].advice.pick.shown, 'PICK with nothing to press')
    assert(S.frames[f].advice.chip.shown, 'the chip went with the ring')
    f.box.NeedButton:SetEnabled(true)
    FS.LootAdvice.Enabled = function() return false end
    FS.LootRollSkin.RepaintShown()
    for i = 1, 4 do
        local g = _G['GroupLootFrame' .. i]
        local a = S.frames[g].advice
        assert(not a.chip.shown and not a.detail.shown and not a.pick.shown, 'line left on ' .. i)
        for _, key in ipairs({ 'NeedButton', 'GreedButton', 'TransmogButton' }) do
            local k = S.keys[g.box[key]]
            assert(not (k.ring and k.ring.holder.shown), 'ring left on ' .. i)
        end
    end
""")

# a small weights table for the stat cases: the rules are tested here, the real numbers in the LootWeights case
WEIGHTS_FIXTURE = r"""
    FS.LootWeights = { RATING_PER_PCT = { HIT = 10 },
        STAT_KEYS = { STR = { "ITEM_MOD_STRENGTH_SHORT" }, AGI = { "ITEM_MOD_AGILITY_SHORT" }, STA = { "ITEM_MOD_STAMINA_SHORT" },
            INT = { "ITEM_MOD_INTELLECT_SHORT" }, SPI = { "ITEM_MOD_SPIRIT_SHORT" }, SP = { "ITEM_MOD_SPELL_POWER_SHORT" },
            HIT = { "ITEM_MOD_HIT_RATING_SHORT" } },
        CLASSES = { SHAMAN = {
            { key = "enh", name = "Enhancement", tab = 2, role = "melee",
              w = { STR = 1, AGI = 0.5, INT = 0.4, STA = 0.1, HIT = 2, AP = 0.5 }, caps = { HIT = { pct = 8, over = 0.3 } },
              off = { "SPI", "SP", "HEAL", "MP5" } },
            { key = "ele", name = "Elemental", tab = 1, role = "caster",
              w = { SP = 1, INT = 0.4, HIT = 1.5, STA = 0.1, SPI = 0.1 }, off = { "STR", "AGI", "AP" } },
            { key = "resto", name = "Restoration", tab = 3, role = "healer",
              w = { HEAL = 1, INT = 0.6, SPI = 0.3, STA = 0.1 }, off = { "STR", "AGI", "AP", "HIT" } },
        } } }
    local A = FS.LootAdvice
    local ENH, ELE = FS.LootWeights.CLASSES.SHAMAN[1], FS.LootWeights.CLASSES.SHAMAN[2]
"""

case("advice by spec: the weighted stat score decides, off spec stats say OFF SPEC, the hit cap counts", WEIGHTS_FIXTURE + r"""
    local base = { loc = "INVTYPE_WRIST", class = 4, sub = 3, armorMax = 3, canNeed = true, worn = { 30 }, ilvl = 30,
        spec = ENH, specAuto = true, wornStats = { { STR = 10, STA = 10 } }, bagStats = {} }
    local function with(t) local o = {} for k, v in pairs(base) do o[k] = v end for k, v in pairs(t) do o[k] = v end return o end
    local cases = {
        { with({ stats = { STR = 12, STA = 10 } }), "UPGRADE +18%", "green", "need", "+2 str" },
        { with({ stats = { STR = 10, STA = 11 } }), "SIDE +1%", "amber", "greed", "+1 sta" },
        { with({ stats = { STR = 8, STA = 10 } }), "DOWNGRADE -18%", "steel", "greed", "-2 str" },
        { with({ stats = { SP = 12, INT = 8, STA = 6 } }), "OFF SPEC", "steel", "greed", "sp" },
        { with({ spec = ELE, stats = { STR = 10, AGI = 6, STA = 8 } }), "OFF SPEC", "steel", "greed", "str, agi" },
        { with({ stats = { STR = 12, STA = 10 }, bagStats = { { STR = 15, STA = 10 } } }), "BAG HAS BETTER", "amber", "greed", "+3 str" },
        { with({ stats = { STR = 12, STA = 10 }, bagStats = { { STR = 11, STA = 10 } } }), "UPGRADE +8%", "green", "need", "+1 str" },
        { with({ stats = { STR = 5 }, worn = { false }, wornStats = { false } }), "EMPTY SLOT", "green", "need", "nothing worn" },
        -- 7.5% hit: only 5 of the drop's 10 rating fit under the 8% cap, the rest counts at 0.3
        { with({ stats = { STR = 8, HIT = 10 }, wornStats = { { STR = 10 } }, have = { HIT = 7.5 } }), "UPGRADE +95%", "green", "need", "+10 hit -2 str" },
        { with({ loc = "INVTYPE_FINGER", sub = 0, worn = { 30, 30 }, wornStats = { { STR = 5 }, { STR = 8 } }, stats = { STR = 7 } }), "RING +40%", "green", "need", "+2 str" },
    }
    for i, c in ipairs(cases) do
        local a = A.Judge(c[1])
        assert(a, 'case ' .. i .. ' gave nothing')
        assert(a.text == c[2] and a.color == c[3] and a.pick == c[4] and a.detail == c[5],
            'case ' .. i .. ': ' .. a.text .. ' ' .. a.color .. ' ' .. a.pick .. ' [' .. tostring(a.detail) .. ']')
        assert(a.tip:find('Enhancement', 1, true) or a.tip:find('Elemental', 1, true) or c[2] == 'EMPTY SLOT', 'case ' .. i .. ' tip names no spec')
    end
    -- nothing the spec weighs (an effect only trinket), or worn stats unreadable: item level decides
    assert(A.Judge(with({ stats = {} })).text == 'SIDE +0', 'no weighted stats did not fall back')
    local unread = with({ stats = { STR = 12 }, ilvl = 35 })
    unread.wornStats = nil
    assert(A.Judge(unread).text == 'UPGRADE +5', 'unread worn did not fall back')
    -- armor type and the need lock still come first
    assert(A.Judge(with({ stats = { STR = 12 }, sub = 4 })).text == "CAN'T USE")
""")

case("advice by spec: Auto follows the tree with the most points, the dropdown lists the class's specs", WEIGHTS_FIXTURE + r"""
    C_SpecializationInfo = { GetSpecializationInfo = function(i) local p = ({ 3, 15, 0 })[i] return i, 'tree', '', 0, 0, 0, p end }
    local e, auto = A.Spec()
    assert(e.key == 'enh' and auto, 'auto picked ' .. tostring(e and e.key))
    local items = A.SpecItems()
    assert(#items == 4 and items[1].text == 'Auto (Enhancement)' and items[3].text == 'Elemental', 'items ' .. items[1].text)
    assert(A.SpecText('ele') == 'Elemental' and A.SpecText('gone') == 'Auto (Enhancement)')
    C_SpecializationInfo = { GetSpecializationInfo = function(i) return i, 'tree', '', 0, 0, 0, 0 end }
    assert(A.AutoSpec().key == 'enh', 'no points should pick the first entry')
    C_SpecializationInfo = nil
    UnitClass = function() return 'Rogue', 'ROGUE' end
    assert(A.Spec() == nil and #A.SpecItems() == 1, 'a class with no table still scored')
    UnitClass = function() return 'Shaman', 'SHAMAN' end
""")

case("advice by spec on a card: stats come from C_Item.GetItemStats for the drop, the worn item and the bags", WEIGHTS_FIXTURE + r"""
    local STATS = { drop2 = { ITEM_MOD_STRENGTH_SHORT = 14, ITEM_MOD_STAMINA_SHORT = 9 }, w9 = { ITEM_MOD_STRENGTH_SHORT = 10 },
        b1 = { ITEM_MOD_STRENGTH_SHORT = 11 } }
    C_Item.GetItemStats = function(link) return STATS[link] end
    C_SpecializationInfo = { GetSpecializationInfo = function(i) return i, 'tree', '', 0, 0, 0, ({ 0, 11, 0 })[i] end }
    local f = A.Read(2)
    assert(f.spec.key == 'enh' and f.stats.STR == 14 and f.wornStats[1].STR == 10 and #f.bagStats == 1, 'facts not read')
    local a = A.Judge(f)
    assert(a.text == 'UPGRADE +35%' and a.detail == '+3 str +9 sta', a.text .. ' [' .. a.detail .. ']')
    C_Item.GetItemStats = nil
    C_SpecializationInfo = nil
    assert(A.Judge(A.Read(2)).text == 'BAG HAS BETTER', 'no stats API did not fall back to item level')
""")

case("advice by spec: a drop that is no upgrade for the spec names the other spec it helps, and keeps GREED", WEIGHTS_FIXTURE + r"""
    local RESTO = FS.LootWeights.CLASSES.SHAMAN[3]
    local f = { loc = "INVTYPE_WRIST", class = 4, sub = 3, armorMax = 3, canNeed = true, worn = { 30 }, ilvl = 30,
        spec = ENH, specAuto = false, wornStats = { { STR = 10, SP = 8, STA = 8 } }, bagStats = {},
        stats = { SP = 14, STA = 8 }, others = { ELE, RESTO } }
    local a = A.Judge(f)
    assert(a.text == 'OFF SPEC' and a.pick == 'greed', a.text)
    assert(a.detail == 'up for elemental +68%' and a.alt == 'ele', tostring(a.detail))
    assert(a.tip:find('For Elemental it is an upgrade (68%)', 1, true) and a.tip:find('Right click', 1, true), a.tip)
    -- an upgrade for the spec scored is left alone, and no other spec helping leaves the detail as it was
    f.stats = { STR = 14, STA = 8 }
    assert(A.Judge(f).text == 'UPGRADE +37%' and not A.Judge(f).alt)
    f.stats = { STR = 8, STA = 8 }
    local d = A.Judge(f)
    assert(d.text:find('DOWNGRADE', 1, true) and not d.alt and d.detail == '-2 str', d.detail)
""")

case("advice: right click on the chip opens the spec menu with Auto and the class's specs", OPEN_ROLLS + WEIGHTS_FIXTURE + r"""
    local made = {}
    MenuUtil = { CreateContextMenu = function(owner, gen)
        local root = { CreateTitle = function(_, t) made.title = t end,
            CreateRadio = function(_, text, sel, set) made[#made + 1] = { text, sel, set } end }
        made.owner = owner
        gen(owner, root)
    end }
    local a = FS.LootRollSkin.state.frames[GroupLootFrame1].advice
    a.chip:RunScript('OnMouseUp', 'LeftButton')
    assert(#made == 0, 'a left click opened the menu')
    a.chip:RunScript('OnMouseUp', 'RightButton')
    assert(made.owner == a.chip and made.title == 'Advice for', 'no menu')
    assert(#made == 4 and made[1][1]:find('^Auto') and made[2][1] == 'Enhancement' and made[4][1] == 'Restoration', 'items ' .. #made)
    MenuUtil = nil
""")

case("loot weights: every class has its trees, every weighted stat can be read, and the obvious wrong calls say OFF SPEC", r"""
    local W = FS.LootWeights
    local A = FS.LootAdvice
    for _, class in ipairs({ 'WARRIOR', 'PALADIN', 'HUNTER', 'ROGUE', 'PRIEST', 'SHAMAN', 'MAGE', 'WARLOCK', 'DRUID' }) do
        local list = W.CLASSES[class]
        assert(list and #list >= 3, class .. ' has no specs')
        local tabs = {}
        for _, e in ipairs(list) do
            tabs[e.tab] = true
            assert(type(e.key) == 'string' and type(e.name) == 'string' and type(e.w) == 'table', class .. ' entry shape')
            for code in pairs(e.w) do assert(W.STAT_KEYS[code], class .. ' ' .. e.key .. ' weighs ' .. code .. ' with no item key') end
            for _, code in ipairs(e.off or {}) do assert(not e.w[code] or e.w[code] == 0, e.key .. ' weighs an off stat ' .. code) end
        end
        assert(tabs[1] and tabs[2] and tabs[3], class .. ' misses a tree')
    end
    local function spec(class, key) for _, e in ipairs(W.CLASSES[class]) do if e.key == key then return e end end error(key) end
    local function first(class, tab) for _, e in ipairs(W.CLASSES[class]) do if e.tab == tab then return e end end end
    local function judge(e, stats)
        return A.Judge({ loc = "INVTYPE_CHEST", class = 4, sub = 4, armorMax = 4, canNeed = true, worn = { 50 }, ilvl = 50,
            spec = e, wornStats = { { STA = 10 } }, bagStats = {}, stats = stats })
    end
    -- spirit and intellect plate for a warrior, strength mail for an elemental shaman, healing cloth for shadow, agility leather for balance
    assert(judge(first('WARRIOR', 1), { INT = 12, SPI = 12, STA = 10 }).text == 'OFF SPEC', 'warrior took caster plate')
    assert(judge(first('SHAMAN', 1), { STR = 14, AGI = 8, STA = 10 }).text == 'OFF SPEC', 'elemental took strength mail')
    assert(judge(first('PRIEST', 3), { HEAL = 40, INT = 8, SPI = 8, STA = 6 }).text == 'OFF SPEC', 'shadow took healing gear')
    assert(judge(first('DRUID', 1), { AGI = 14, STA = 10 }).text == 'OFF SPEC', 'balance took agility leather')
    -- and the right ones read as upgrades
    assert(judge(first('WARRIOR', 1), { STR = 14, STA = 10 }).pick == 'need', 'arms passed on strength plate')
    assert(judge(first('PRIEST', 3), { SHADOW = 20, INT = 8, STA = 8 }).pick == 'need', 'shadow passed on shadow damage')
""")

SCENES = {
    "loot": "Fire('PLAYER_ENTERING_WORLD'); LootFrame:Show(); FlushTimers(); return DumpOps({ LootFrame })",
    "history": "Fire('PLAYER_ENTERING_WORLD'); GroupLootHistoryFrame:Show(); FlushTimers(); return DumpOps({ GroupLootHistoryFrame })",
    "rolls": "Fire('PLAYER_ENTERING_WORLD'); FlushTimers(); OpenRoll(1, 48000); OpenRoll(2, 21000); OpenRoll(3, 18000); OpenRoll(4, 3000); FlushTimers(); return DumpOps({ GroupLootFrame1, GroupLootFrame2, GroupLootFrame3, GroupLootFrame4 })",
}

# ---- the STUwave roll cards (LootRollWindow.lua): a second harness whose settings store turns them on ----------------------------

CFG_STUB = """
local _, FS = ...
CHANGED = {}
local store = {}
FS.Config = { Get = function(k) return store[k] end, Set = function(k, v) store[k] = v end,
    RegisterDefault = function(k, v) if store[k] == nil then store[k] = v end end, OnChange = function(k, fn) CHANGED[k] = fn end }
"""

ROLLWIN_MOCKS = r"""
NOW = 100
function GetTime() return NOW end
ROLL_LEFT = {}
function GetLootRollTimeLeft(id) return ROLL_LEFT[id] or 0 end
ROLLED = {}
function RollOnLoot(id, kind) ROLLED[#ROLLED + 1] = { id, kind } end
GROUP = { { "Urgal", "SHAMAN" }, { "Kordak", "SHAMAN" }, { "Velyra", "MAGE" }, { "Pip", "ROGUE" }, { "Mendle", "PRIEST" } }
RAID = false
local function member(unit)
    if unit == "player" then return GROUP[1] end
    local n = tonumber(unit:match("^party(%d)$") or "")
    if n then return GROUP[n + 1] end
    n = tonumber(unit:match("^raid(%d+)$") or "")
    if n then return GROUP[n] end
end
function UnitName(unit) local m = member(unit); return m and m[1] end
function UnitClass(unit) local m = member(unit or "player") or GROUP[1]; return m[2], m[2] end
function UnitIsUnit(a, b) return a == b or (a == "raid1" and b == "player") end
function IsInRaid() return RAID end
function GetNumGroupMembers() return #GROUP end
DROPS = {}
C_LootHistory = { GetSortedInfoForDrop = function(e, l) return DROPS[e .. ":" .. l] end }
function Info(name, class, state, roll, extra)
    local r = { playerName = name, playerClass = class, state = state, roll = roll, isSelf = name == "Urgal" }
    for k, v in pairs(extra or {}) do r[k] = v end
    return r
end
function OpenCard(id, left)
    ROLL_LEFT[id] = left or 45000
    Fire("START_LOOT_ROLL", id, 60000)
    FlushTimers()
    return FS.LootRollWindow.active[id]
end
"""

H2 = Harness({"Loot": "Modules/Skins/Loot.lua", "LootWeights": "Modules/Skins/LootWeights.lua", "LootAdvice": "Modules/Skins/LootAdvice.lua",
              "LootRolls": "Modules/Skins/LootRolls.lua", "LootRollWindow": "Modules/Skins/LootRollWindow.lua",
              "LootRunLog": "Modules/Skins/LootRunLog.lua",
              "ButtonSkins": "Core/ButtonSkins.lua", "FieldSkins": "Core/FieldSkins.lua", "Character": "Modules/Skins/Character.lua",
              "GroupKit": "Modules/Skins/GroupKit.lua"}, BLIZZARD + "\n" + ROLLWIN_MOCKS)
H2.sources["CfgStub"] = CFG_STUB
H2.extra_names = ["CfgStub", "ButtonSkins", "FieldSkins", "Character", "GroupKit", "Loot", "LootWeights", "LootAdvice", "LootRolls",
                  "LootRollWindow", "LootRunLog"]
case2 = H2.case
BOOT = "Fire('PLAYER_ENTERING_WORLD'); FlushTimers(); for i = 1, 4 do OpenRoll(i) end; FlushTimers()\n"

case2("the stock toasts are held out of sight (alpha 0, no mouse on the toast, its icon or its keys) and never skinned", BOOT + r"""
    local W = FS.LootRollWindow
    assert(W and W.Enabled(), 'the cards are off')
    for i = 1, 4 do
        local f = _G['GroupLootFrame' .. i]
        assert(f.alpha == 0, 'toast ' .. i .. ' still shows')
        assert(f.mouse == false and f.IconFrame.mouse == false, 'toast ' .. i .. ' still takes the mouse')
        assert(f.box.NeedButton.mouse == false and f.box.PassButton.mouse == false, 'toast ' .. i .. ' keys take the mouse')
        assert(FS.LootRollSkin.state.frames[f] == nil, 'toast ' .. i .. ' was skinned')
    end
""")

case2("a roll opens a card: the name in its quality colour, the kind line, the countdown and the timer bar from the time left", BOOT + r"""
    local W = FS.LootRollWindow
    local card = OpenCard(3, 45000)
    assert(card and card.frame.shown and W.holder.shown, 'no card')
    assert(card.name:GetText() == 'Palemane Plate Girdle', 'name ' .. tostring(card.name:GetText()))
    assert(card.kind:GetText():find('PLATE') and card.kind:GetText():find('ILVL 28'), 'kind ' .. card.kind:GetText())
    W.Tick(card, NOW)
    assert(card.clock:GetText() == '45', 'clock ' .. tostring(card.clock:GetText()))
    local _, _, fw = Px(card.barFill, card.frame)
    local l = Px(card.barFill, card.frame)
    assert(math.abs((fw - l) - math.floor((W.LAY.W - 16) * 0.75 + 0.5)) <= 1, 'bar width ' .. (fw - l))
    -- under six seconds: pink clock and a pink card edge
    ROLL_LEFT[3] = 5000
    W.Tick(card, NOW)
    assert(card.clock:GetText() == '05' and card.low, 'not low at 5 s')
""")

case2("the advice line shows the whole detail, the keys follow the roll's rules and a click sends RollOnLoot once", BOOT + r"""
    local W = FS.LootRollWindow
    local card = OpenCard(3)
    assert(card.chip.shown and card.chipText:GetText() == "CAN'T USE", 'chip ' .. tostring(card.chipText:GetText()))
    assert(card.detail.shown and card.detail:GetText() == 'plate, you wear mail', 'detail ' .. tostring(card.detail:GetText()))
    local need, greed, pass = card.keys.need.btn, card.keys.greed.btn, card.keys.pass.btn
    assert(not need:IsEnabled() and greed:IsEnabled() and pass:IsEnabled(), 'key states')
    assert(card.keys.greed.ring.host.shown and not card.keys.need.ring.host.shown, 'the ring is on the wrong key')
    greed:RunScript('OnClick')
    assert(#ROLLED == 1 and ROLLED[1][1] == 3 and ROLLED[1][2] == 2, 'greed not sent')
    greed:RunScript('OnClick')
    assert(#ROLLED == 1, 'a second roll went out')
    assert(card.mine == 'greed' and not greed:IsEnabled() and not pass:IsEnabled(), 'keys still live after the roll')
    -- the transmog roll shows the star in the greed key's place
    local mog = OpenCard(4)
    assert(mog.keys.mog.btn.shown and not mog.keys.greed.btn.shown, 'no star on a transmog roll')
""")

case2("a fifth roll waits for a card, takes the one already rolled on, and one that ran out is dropped", BOOT + r"""
    local W = FS.LootRollWindow
    local item, link = GetLootRollItemInfo, GetLootRollItemLink
    GetLootRollItemInfo = function(id) return item(id > 4 and 3 or id) end
    GetLootRollItemLink = function(id) return link(id > 4 and 3 or id) end
    for i = 1, 4 do OpenCard(i) end
    assert(not OpenCard(5) and not OpenCard(6), 'there is no fifth card')
    assert(#W.waiting == 2 and #W.order == 4, 'waiting ' .. #W.waiting)
    W.active[1].keys.pass.btn:RunScript('OnClick')
    assert(W.active[5] and not W.active[1] and #W.waiting == 1, 'the fifth did not take the rolled one')
    ROLL_LEFT[6] = 0
    Fire('CANCEL_LOOT_ROLL', 2)
    assert(not W.active[6] and #W.waiting == 0 and W.active[2], 'a roll that ran out opened')
    -- loading in again does not bring back the one already rolled on
    GetActiveLootRollIDs = function() return { 1 } end
    Fire('PLAYER_ENTERING_WORLD'); FlushTimers()
    assert(not W.active[1], 'the rolled one came back')
    GetActiveLootRollIDs, GetLootRollItemInfo, GetLootRollItemLink = nil, item, link
""")

case2("a bind on pickup item: cancel leaves the keys live, accepting shuts them", BOOT + r"""
    local W = FS.LootRollWindow
    local card = OpenCard(3)
    local send = RollOnLoot
    RollOnLoot = function(id, kind) Fire('CONFIRM_LOOT_ROLL', id, kind) end
    card.keys.greed.btn:RunScript('OnClick')
    assert(not card.mine and card.keys.greed.btn:IsEnabled() and card.keys.pass.btn:IsEnabled(), 'the keys are shut before the answer')
    W.Confirmed(3, 2)
    assert(card.mine == 'greed' and not card.keys.pass.btn:IsEnabled(), 'accepted and still live')
    RollOnLoot = send
""")

case2("two of the same item: the history of one does not shut the other's keys, and each ends with its own roll", BOOT + r"""
    local W = FS.LootRollWindow
    local item, link = GetLootRollItemInfo, GetLootRollItemLink
    GetLootRollItemInfo = function(id) return item(3) end
    GetLootRollItemLink = function(id) return link(3) end
    local a, b = OpenCard(3), OpenCard(7)
    DROPS['1:2'] = { itemHyperlink = link(3), rollInfos = { Info('Kordak', 'SHAMAN', 3, 80, { isWinner = true }) }, winner = {} }
    Fire('LOOT_HISTORY_UPDATE_DROP', 1, 2)
    assert(not a.ended and not a.decided and a.keys.pass.btn:IsEnabled(), 'an open roll was shut')
    Fire('CANCEL_LOOT_ROLL', 3)
    assert(a.ended and a.decided, 'its own end does not decide it')
    GetLootRollItemInfo, GetLootRollItemLink = item, link
""")

case("advice: a two hander fills both hands", WEIGHTS_FIXTURE + r"""
    local A = FS.LootAdvice
    local inst, worn, bags = C_Item.GetItemInfoInstant, GetInventoryItemLink, C_Container
    local LOC = { two = 'INVTYPE_2HWEAPON', one = 'INVTYPE_WEAPON', shield = 'INVTYPE_SHIELD' }
    C_Item.GetItemInfoInstant = function(l) return 1, 'x', 'x', LOC[l], 1, 2, 1 end
    local on = {}
    GetInventoryItemLink = function(_, s) return on[s] end
    C_Container = { GetContainerNumSlots = function(b) return b == 0 and 1 or 0 end, GetContainerItemLink = function() return 'two' end }
    on[16] = 'two'
    local f = A.ReadLink('shield')
    assert(f.hands == 'both full', 'the off hand reads as empty'); f.ilvl = 30; assert(A.Judge(f) == nil, 'a verdict on a shield')
    on[16], on[17] = 'one', 'shield'
    f = A.ReadLink('two'); assert(f.hands == 'two worn', 'the shield is not counted')
    f = A.ReadLink('one'); assert(not f.hands and not f.bag and #(f.bagStats or {}) == 0, 'a two hander in the bags counted against a one hander')
    C_Item.GetItemInfoInstant, GetInventoryItemLink, C_Container = inst, worn, bags
""")

case2("a winner that comes after leaving stays in the run the drop fell in", BOOT + r"""
    local G = FS.LootRunLog
    ForeverSTUwaveDB = ForeverSTUwaveDB or {}
    ForeverSTUwaveDB.lootRuns = nil
    local place = GetInstanceInfo
    GetInstanceInfo = function() return 'Deadmines', 'party', 1, '', 5, 0, false, 36 end
    local _, link = pcall(GetLootRollItemLink, 3)
    local drop = { itemHyperlink = link, rollInfos = { Info('Kordak', 'SHAMAN', 3) } }
    G.Take('9:1', drop)
    local n = #G.Runs()
    GetInstanceInfo = function() return 'Kalimdor', 'none', 0, '', 0, 0, false, 1 end
    drop.rollInfos[1] = Info('Kordak', 'SHAMAN', 3, 77, { isWinner = true }); drop.winner = {}
    G.Take('9:1', drop)
    assert(#G.Runs() == n and G.Runs()[1].key == 'party:36' and G.Runs()[1].rolls[1].players[1].won, 'a second run was made')
    GetInstanceInfo = place
""")

case2("the board: the roster waits, the history fills the picks, a need on plate by a shaman or a mage reads CAN'T USE", BOOT + r"""
    local W = FS.LootRollWindow
    local card = OpenCard(3)
    assert(#card.shownRows == 5, 'roster rows ' .. #card.shownRows)
    for _, r in ipairs(card.shownRows) do assert(r.pick == 'wait', r.name .. ' not waiting') end
    assert(card.shownRows[1].self and card.rows[1].you.shown, 'the player is not first')
    DROPS['7:1'] = { itemHyperlink = 'drop3', rollInfos = {
        Info('Urgal', 'SHAMAN', 3), Info('Kordak', 'SHAMAN', 0), Info('Velyra', 'MAGE', 0), Info('Pip', 'ROGUE', 5), Info('Mendle', 'PRIEST', 4) } }
    Fire('LOOT_HISTORY_UPDATE_DROP', 7, 1)
    assert(card.drop, 'the drop did not match the card')
    local row = card.rows[2]
    assert(card.shownRows[2].name == 'Kordak' and row.glyphs.need.shown and row.rolling, 'Kordak not rolling a need')
    assert(row.bad and row.chipText:GetText() == "CAN'T USE", 'no CAN\'T USE on a shaman needing plate')
    assert(card.rows[3].bad, 'a mage needing plate is not flagged')
    assert(not card.rows[4].bad and not card.rows[1].bad, 'a pass or the player flagged')
""")

case2("the board: rolls land as bars and numbers, the winner row is gold with a crown, and the card closes after it lingers", BOOT + r"""
    local W = FS.LootRollWindow
    local card = OpenCard(2)
    DROPS['7:2'] = { itemHyperlink = 'drop2', winner = {}, rollInfos = {
        Info('Urgal', 'SHAMAN', 3, 41), Info('Kordak', 'SHAMAN', 0, 88, { isWinner = true }), Info('Velyra', 'MAGE', 0, 63),
        Info('Pip', 'ROGUE', 5), Info('Mendle', 'PRIEST', 0, 12) } }
    Fire('LOOT_HISTORY_UPDATE_DROP', 7, 2)
    local k = card.rows[2]
    assert(k.won and k.tint.shown and k.crown[1].tex.shown, 'no winner row')
    assert(k.roll:GetText() == '88' and k.fill.shown, 'no roll bar')
    local l, _, r = Px(k.fill, k.frame)
    assert(math.abs((r - l) - math.floor(W.LAY.ROLLBAR_W * 0.88 + 0.5)) <= 1, 'bar ' .. (r - l))
    assert(card.rows[3].bad and not card.rows[2].bad, 'mail bracers: the mage needing them is flagged, the shaman is not')
    assert(card.ended and card.clock:GetText() == '--', 'not ended')
    NOW = NOW + 5
    W.holder.scripts.OnUpdate(W.holder)
    assert(W.active[2] and card.frame.shown, 'the card left before it lingered')
    NOW = NOW + 2
    W.holder.scripts.OnUpdate(W.holder)
    assert(W.active[2] == nil and not card.frame.shown, 'the card stayed')
""")

case2("after the player rolls the card stays up until the winner is known or the roll's time is over, seated on UIParent", BOOT + r"""
    local W = FS.LootRollWindow
    -- the stock container: a managed frame whose points the manager clears when it hides (right after a roll)
    GroupLootContainer = CreateFrame('Frame', 'GroupLootContainer', UIParent)
    GroupLootContainer:SetPoint('BOTTOM', UIParent, 'BOTTOM', 0, 300)
    local card = OpenCard(3)
    local p = W.holder.points[1]
    assert(p and p.rel == UIParent, 'the cards are anchored to ' .. tostring(p and p.rel and p.rel.name))
    GroupLootContainer:Hide(); GroupLootContainer:ClearAllPoints()
    Fire('CANCEL_LOOT_ROLL', 3)
    p = W.holder.points[1]
    assert(card.ended and p and p.rel == UIParent and W.holder.shown and card.frame.shown, 'the card left with the stock container')
    NOW = NOW + 30
    W.holder.scripts.OnUpdate(W.holder)
    assert(W.active[3] and card.frame.shown, 'the card closed while others could still roll')
    NOW = NOW + 34
    W.holder.scripts.OnUpdate(W.holder)
    assert(W.active[3] == nil and not card.frame.shown, 'the card outlived the roll')
    -- the next roll shows again
    local again = OpenCard(4)
    assert(again and again.frame.shown and W.holder.shown and W.holder.points[1].rel == UIParent, 'the next roll did not show')
""")

case2("a raid shows the player and the rollers (rolls first, at most eight) and counts the rest on one line", BOOT + r"""
    local W = FS.LootRollWindow
    RAID = true
    GROUP = {}
    local classes = { 'WARRIOR', 'MAGE', 'PRIEST', 'ROGUE', 'HUNTER', 'DRUID', 'WARLOCK', 'PALADIN', 'SHAMAN' }
    for i = 1, 25 do GROUP[i] = { i == 1 and 'Urgal' or ('R' .. i), classes[(i % 9) + 1] } end
    local card = OpenCard(1)
    assert(#card.shownRows == 1 and card.moreText == '24 waiting', 'raid roster ' .. #card.shownRows .. ' ' .. tostring(card.moreText))
    local infos = { Info('Urgal', 'SHAMAN', 4) }
    for i = 2, 25 do infos[i] = Info('R' .. i, 'MAGE', i <= 11 and 0 or (i <= 18 and 5 or 4), i <= 11 and (i * 7) or nil) end
    DROPS['8:1'] = { itemHyperlink = 'drop1', rollInfos = infos }
    Fire('LOOT_HISTORY_UPDATE_DROP', 8, 1)
    assert(#card.shownRows == 8, 'rows ' .. #card.shownRows)
    assert(card.shownRows[1].roll == 77, 'highest roll not first: ' .. tostring(card.shownRows[1].roll))
    local self = false
    for _, r in ipairs(card.shownRows) do if r.self then self = true end end
    assert(self, 'the player fell off the board')
    assert(card.moreText == '+3 rolling  +7 passed  7 waiting', 'more ' .. tostring(card.moreText))
""")

case2("the font and size settings restyle the open box at once, and nothing runs into anything at any size", BOOT + r"""
    local W = FS.LootRollWindow
    local LAY = W.LAY
    local card = OpenCard(3)
    local other = OpenCard(2)
    card.toggle.btn:RunScript('OnClick')
    local function px(fs) return math.floor(select(2, fs:GetFont()) / FS.ControlKit.U(card.frame, 1) + 0.5) end
    local function set(name, v) FS.Config.Set(W.LOOK[name].key, v); CHANGED[W.LOOK[name].key]() end
    assert(px(card.name) == 13, 'the default name size')
    for _, f in ipairs(W.FONTS) do
        set('nameFont', f.value); set('textFont', f.value)
        assert(card.name:GetFont() == f.path and card.rows[1].name:GetFont() == f.path, 'name font ' .. f.value)
        assert(card.detail:GetFont() == f.path and card.toggle.text:GetFont() == f.path, 'text font ' .. f.value)
        assert(card.clock:GetFont():find('FSSegment'), 'the countdown lost its face')
    end
    for n = 10, 18 do for t = 9, 16 do
        set('nameSize', n); set('textSize', t)
        local at = n .. '/' .. t
        assert(px(card.name) == n and px(card.detail) == t, 'sizes ' .. at)
        local _, _, nr, nb = Px(card.name, card.frame)
        local cl, _, cr = Px(card.clock, card.frame)
        local kl = Px(card.keys.need.btn, card.frame)
        assert(nr <= cl and cr <= kl, 'name, clock and keys overlap ' .. at)
        local _, ct, cright, cb = Px(card.chip, card.frame)
        assert(nb <= ct and cb <= LAY.BAR_Y - 1, 'the advice line overlaps ' .. at)
        local tl, tt = Px(card.toggle.btn, card.frame)
        local _, _, _, kb = Px(card.keys.need.btn, card.frame)
        assert(cright <= tl and tt >= kb, 'chip, count and keys overlap ' .. at)
        if card.detail.shown then local _, _, dr = Px(card.detail, card.frame); assert(dr <= tl, 'the detail runs under the count ' .. at) end
        local _, _, rr = Px(card.rows[1].roll, card.frame)
        assert(rr < LAY.CHIP_X and LAY.CHIP_X + 60 < LAY.W, 'the board runs out ' .. at)
        local _, ot = Px(other.frame, card.frame)
        assert(math.abs(ot - card.h) < 0.01, 'the strips part ' .. at)
    end end
    FS.Config.Set(W.LOOK.nameSize.key, 'junk'); FS.Config.Set(W.LOOK.nameFont.key, 'gone')
    W.ApplyLook()
    assert(px(card.name) == 13 and card.name:GetFont() == W.FONTS[1].path, 'a bad value is not the default')
""")

case2("a decided roll keeps its name, icon and kind when the client has forgotten it", BOOT + r"""
    local W = FS.LootRollWindow
    local card = OpenCard(3)
    local name, kind, icon = card.name:GetText(), card.kind:GetText(), card.item.texture
    assert(name ~= '' and icon, 'no item to start with')
    W.End(3)
    local info = GetLootRollItemInfo
    GetLootRollItemInfo = function() end
    W.RepaintAll()
    GetLootRollItemInfo = info
    assert(card.name:GetText() == name and card.kind:GetText() == kind and card.item.texture == icon, 'the card went blank')
""")

case2("a boss roll of minutes counts in m:ss with the room for it, a short one in seconds", BOOT + r"""
    local W = FS.LootRollWindow
    local short = OpenCard(2)
    ROLL_LEFT[3] = 299000
    Fire('START_LOOT_ROLL', 3, 300000)
    FlushTimers()
    local card = W.active[3]
    assert(card.clock:GetText() == '4:59', 'clock ' .. tostring(card.clock:GetText()))
    local l, _, r = Px(card.clock, card.frame)
    assert(r - l >= 4 * 0.6 * W.LAY.CLOCK, 'no room for 4:59')
    local _, _, nr = Px(card.name, card.frame)
    assert(nr <= l, 'the name runs under the clock')
    ROLL_LEFT[3] = 59000
    W.Tick(card, NOW)
    assert(card.clock:GetText() == '59', 'under a minute ' .. card.clock:GetText())
    local sl, _, sr = Px(short.clock, short.frame)
    assert(sr - sl == W.LAY.CLOCK_W, 'a short roll got the wide clock')
""")

case2("board rows show first names (full ones when two share it), and a roll of 100 stands clear of its bar", BOOT + r"""
    local W = FS.LootRollWindow
    local card = OpenCard(3)
    card.toggle.btn:RunScript('OnClick')
    DROPS['7:9'] = { itemHyperlink = card.item.link, winner = {}, rollInfos = {
        Info('Urgal', 'SHAMAN', 3, 5), Info('Hollyhills Sample', 'PRIEST', 3, 100, { isWinner = true }),
        Info('Pip One', 'ROGUE', 3, 50), Info('Pip Two', 'MAGE', 3, 15) } }
    Fire('LOOT_HISTORY_UPDATE_DROP', 7, 9)
    local names = {}
    for i = 1, 4 do names[i] = card.rows[i].name:GetText() end
    assert(table.concat(names, '|') == 'URGAL|HOLLYHILLS|PIP ONE|PIP TWO', table.concat(names, '|'))
    assert(card.result == 'WON BY HOLLYHILLS SAMPLE  100', tostring(card.result))
    local row = card.rows[2]
    local _, _, right = Px(row.roll, row.frame)
    local _, _, bar = Px(row.track, row.frame)
    assert(right - 3 * 0.6 * W.LAY.ROLL >= bar + 5, 'the 100 touches the bar')
""")

ROLL_SCENES = {
    "cards": BOOT + r"""
        local W = FS.LootRollWindow
        OpenCard(3, 41000); OpenCard(2, 9000)
        DROPS['7:2'] = { itemHyperlink = 'drop2', rollInfos = {
            Info('Urgal', 'SHAMAN', 3), Info('Kordak', 'SHAMAN', 0), Info('Velyra', 'MAGE', 0), Info('Pip', 'ROGUE', 5), Info('Mendle', 'PRIEST', 4) } }
        Fire('LOOT_HISTORY_UPDATE_DROP', 7, 2)
        OpenCard(1, 30000)
        DROPS['7:3'] = { itemHyperlink = 'drop1', winner = {}, rollInfos = {
            Info('Urgal', 'SHAMAN', 3, 41), Info('Kordak', 'SHAMAN', 0, 88, { isWinner = true }), Info('Velyra', 'MAGE', 0, 63),
            Info('Pip', 'ROGUE', 5), Info('Mendle', 'PRIEST', 0, 12) } }
        Fire('LOOT_HISTORY_UPDATE_DROP', 7, 3)
        for _, id in ipairs(W.order) do W.Tick(W.active[id], NOW) end
        if OPENED then W.active[OPENED].toggle.btn:RunScript('OnClick') end
        return DumpOps({ W.holder })""",
}
ROLL_SCENES["boss"] = BOOT + r"""
        local W = FS.LootRollWindow
        ROLL_LEFT[3] = 292000; Fire('START_LOOT_ROLL', 3, 300000); FlushTimers()
        OpenCard(1, 30000)
        DROPS['7:3'] = { itemHyperlink = 'drop1', winner = {}, rollInfos = {
            Info('Urgal', 'WARRIOR', 3, 5), Info('Hollyhills Sample', 'PRIEST', 0, 100, { isWinner = true }), Info('Velyra Sample', 'ROGUE', 0, 15),
            Info('Pip Sample', 'ROGUE', 5), Info('Mendle Sample', 'MAGE', 3, 50) } }
        Fire('LOOT_HISTORY_UPDATE_DROP', 7, 3)
        for _, id in ipairs(W.order) do W.Tick(W.active[id], NOW) end
        W.active[1].toggle.btn:RunScript('OnClick')
        return DumpOps({ W.holder })"""
ROLL_SCENES["open"] = "OPENED = 2; " + ROLL_SCENES["cards"]
ROLL_SCENES["cards"] = "OPENED = nil; " + ROLL_SCENES["cards"]

case2("/fsroll runs a whole practice roll on the real card and sends nothing to the game", BOOT + r"""
    local W = FS.LootRollWindow
    local LINK = '|cff1eff00|Hitem:3::::::::20:::::|h[Practice Girdle]|h|r'
    GetInventoryItemLink = function(_, slot) if slot == 5 then return LINK end end
    local info = GetItemInfo
    GetItemInfo = function(l) if l == LINK then return 'Practice Girdle', l, 2, 28, 20 end return info(l) end
    C_Item.GetItemInfo = GetItemInfo
    local function openCount() local n = 0; for _ in pairs(W.practice) do n = n + 1 end return n end
    SlashCmdList.FSROLL('')
    assert(openCount() == 1, 'no practice card')
    local id = next(W.practice)
    local card = W.active[id]
    assert(id < 0 and card.frame.shown, 'the card is not up')
    assert(#card.shownRows == 5 and card.shownRows[1].self and card.shownRows[2].pick == 'wait', 'the board does not start waiting')
    card.keys.need.btn:RunScript('OnClick')
    assert(card.mine == 'need' and #ROLLED == 0, 'a practice click reached the game')
    NOW = NOW + 12
    W.holder:RunScript('OnUpdate')
    assert(card.rollID == id and not card.decided, 'decided before the dice')
    NOW = NOW + 2
    W.holder:RunScript('OnUpdate')
    assert(card.decided and card.ended, 'no winner')
    local won = 0
    for _, r in ipairs(card.shownRows) do if r.won then won = won + 1; assert(r.pick == 'need' and r.roll, 'the winner did not need') end end
    assert(won == 1, 'winners ' .. won)
    NOW = NOW + 7
    W.holder:RunScript('OnUpdate')
    assert(W.active[id] == nil and openCount() == 0, 'the card did not close')
    assert(#ROLLED == 0, 'something was rolled')
""")

case2("/fsroll takes a count, a raid, a link and off, passes for you when time runs out, and leaves a real roll alone", BOOT + r"""
    local W = FS.LootRollWindow
    local LINK = '|cff1eff00|Hitem:3::::::::20:::::|h[Practice Girdle]|h|r'
    GetInventoryItemLink = function() return nil end
    SlashCmdList.FSROLL('')
    assert(next(W.practice) == nil, 'a card with nothing worn')
    local real = OpenCard(3)
    SlashCmdList.FSROLL('raid ' )
    assert(next(W.practice) == nil)
    GetInventoryItemLink = function() return LINK end
    SlashCmdList.FSROLL('raid')
    local id = next(W.practice)
    assert(W.active[id].moreText and W.active[id].moreText:find('waiting'), 'no raid count line')
    NOW = NOW + 31
    W.holder:RunScript('OnUpdate')
    assert(W.practice[id] and W.practice[id].pick == 'pass', 'time out did not pass')
    SlashCmdList.FSROLL('off')
    assert(next(W.practice) == nil and W.active[3] == real, 'off closed the wrong cards')
    SlashCmdList.FSROLL('9')
    assert(#W.order == 4, 'cards ' .. #W.order)
    SlashCmdList.FSROLL('off')
    SlashCmdList.FSROLL(LINK)
    assert(next(W.practice) and W.practice[next(W.practice)].link == LINK, 'the link was not used')
""")

case2("the layout editor moves the cards: the handle is up with no roll, the place holds, the top half stacks down, reset", BOOT + r"""
    local W = FS.LootRollWindow
    local SW, SH = 1920, 1080
    UIParent.GetWidth, UIParent.GetHeight = function() return SW end, function() return SH end
    local def
    W.registered = nil
    FS.LayoutEdit = { RegisterPiece = function(d) def = d end }
    W.RegisterPiece()
    local P = def.provider
    assert(def.label == 'Loot rolls' and def.page == 'loot' and not def.hiddenWhen() and P.Ready() and #W.order == 0, 'no piece')
    local function pt(f) local q = f.points[1]; return q.rel, q.x, q.y end
    local function near(a, b, what) assert(math.abs(a - b) < 0.01, what .. ' ' .. tostring(a) .. ' want ' .. tostring(b)) end
    local l0, t0, w, h = P.Rect()
    assert(l0 > 0 and l0 + w < SW / 3, 'the default is not off to the side')
    -- where the editor asks is where the handle and the holder land
    assert(P.Move(-100, -700))
    local x, y = P.Offsets()
    near(x, -100, 'x'); near(y, -700, 'y')
    local card = OpenCard(3)
    local rel, hx, hy = pt(W.holder)
    local l, t = P.Rect()
    assert(rel == UIParent)
    near(hx, l + w / 2 - SW / 2, 'holder x'); near(hy, t - h, 'holder y')
    local _, _, cy = pt(card.frame)
    near(cy, 0, 'low cards sit on the bottom')
    local second = OpenCard(1)
    local _, _, sy = pt(second.frame)
    assert(sy > 0, 'low cards stack up')
    -- the upper half: the first card hangs from the handle's top, the next goes under it
    P.Move(-100, -20)
    _, _, cy = pt(card.frame)
    near(cy + card.frame:GetHeight(), h, 'the first card hangs from the top')
    _, _, sy = pt(second.frame)
    assert(sy + second.frame:GetHeight() < cy + 0.01, 'high cards stack down')
    P.Reset()
    local l1, t1 = P.Rect()
    near(l1, l0, 'reset x')
    assert(FS.Config.Get('loot.rollX') == nil and FS.Config.Get('loot.rollY') == nil, 'reset left a place')
""")


DRAG = r"""
    local function near(a, b, what) assert(type(a) == 'number' and math.abs(a - b) < 0.01, what .. ' ' .. tostring(a) .. ' want ' .. tostring(b)) end
    UIParent.GetWidth, UIParent.GetHeight = function() return 1920 end, function() return 1080 end
"""

case2("a roll card drags the stack: the place is kept, high cards stack down from it, a card closing under the mouse ends the drag", BOOT + DRAG + r"""
    local W, C = FS.LootRollWindow, FS.Config
    local card = OpenCard(3)
    local h = W.holder
    local moved, stopped = 0, 0
    h.SetMovable = function() end
    h.StartMoving = function() moved = moved + 1 end
    h.StopMovingOrSizing = function() stopped = stopped + 1 end
    local f = card.frame
    local w, ch = f:GetWidth(), f:GetHeight()
    local function drop(left, bottom)
        f.GetLeft, f.GetBottom = function() return left end, function() return bottom end
        f:RunScript('OnDragStart')
        W.Layout()
        f:RunScript('OnDragStop')
    end
    drop(300, 100)
    assert(moved == 1 and stopped == 1, 'the holder did not move')
    near(C.Get('loot.rollX'), 300 + w / 2 - 960, 'x'); near(C.Get('loot.rollY'), 100, 'y')
    local function top() return h.points[1].y + f.points[1].y + f:GetHeight() end
    near(top(), 100 + ch, 'where it was let go')
    drop(300, 800)
    near(top(), 800 + ch, 'high: where it was let go')
    local second = OpenCard(1)
    assert(second.frame.points[1].y < f.points[1].y, 'high cards stack down')
    -- the icon is a handle too
    assert(card.iconBtn.scripts.OnDragStart, 'the icon does not drag')
    f:RunScript('OnDragStart')
    for i = #W.order, 1, -1 do W.Close(W.order[i]) end
    assert(stopped == 3, 'the drag outlived the cards')
""")

case2("the loot window drags by its title, keeps the place through the client's own anchors, and Edit Mode and reset are left alone", OPEN + DRAG + r"""
    local C, L, win = FS.Config, FS.LootSkin, LootFrame
    local grip = L.grip
    assert(grip and grip.scripts.OnDragStart, 'no grip')
    local before = win.points[1]
    win:SetPoint('TOPLEFT', UIParent, 'TOPLEFT', 16, -116)
    assert(win.points[#win.points].x == 16, 'moved with no place picked')
    local moved = 0
    win.SetMovable, win.StartMoving, win.StopMovingOrSizing = function() end, function() moved = moved + 1 end, function() end
    win.GetLeft, win.GetTop = function() return 700 end, function() return 500 end
    grip:RunScript('OnDragStart'); grip:RunScript('OnDragStop')
    assert(moved == 1)
    near(C.Get('loot.windowX'), 700, 'x'); near(C.Get('loot.windowY'), 500, 'y')
    -- a panel opening beside it, or the next loot, seats it again: the place wins
    win:ClearAllPoints()
    win:SetPoint('TOPLEFT', UIParent, 'TOPLEFT', 16, -116)
    local p = win.points[1]
    assert(#win.points == 1 and p.relPoint == 'BOTTOMLEFT', 'not put back')
    near(p.x, 700, 'put back x'); near(p.y, 500, 'put back y')
    -- Edit Mode moves it freely
    EditModeManagerFrame = { IsShown = function() return true end }
    win:ClearAllPoints()
    win:SetPoint('TOPLEFT', UIParent, 'TOPLEFT', 16, -116)
    near(win.points[1].x, 16, 'Edit Mode')
    EditModeManagerFrame = nil
    -- the layout editor's piece
    local P = L.Seat
    assert(P.Move(-50, -60))
    local x, y = P.Offsets()
    near(x, -50, 'editor x'); near(y, -60, 'editor y')
    P.Reset()
    assert(C.Get('loot.windowX') == nil and C.Get('loot.windowY') == nil, 'reset left a place')
    win:ClearAllPoints()
    win:SetPoint('TOPLEFT', UIParent, 'TOPLEFT', 16, -116)
    near(win.points[1].x, 16, 'after reset')
""")


case2("every open roll sits in one box: no plate on a card, no gap, a seam between two, and the box follows the rolls", BOOT + r"""
    local W = FS.LootRollWindow
    FS.Config.Set('loot.rollX', 0); FS.Config.Set('loot.rollY', 100)      -- low on the screen: they stack up
    local a = OpenCard(3)
    assert(W.box:GetHeight() == a.frame:GetHeight() and W.box:GetWidth() == a.frame:GetWidth(), 'the box is not the card')
    assert(not a.seam:IsShown(), 'a seam on a single roll')
    local b, c = OpenCard(2), OpenCard(1)
    local function bottom(f) return f.points[1].y end
    assert(math.abs(bottom(b.frame) - bottom(a.frame) - a.frame:GetHeight()) < 0.01, 'a gap')
    assert(math.abs(W.box:GetHeight() - a.frame:GetHeight() - b.frame:GetHeight() - c.frame:GetHeight()) < 0.01, 'the box is short')
    assert(a.seam:IsShown() and b.seam:IsShown() and not c.seam:IsShown(), 'seams')
    assert(a.plate == nil, 'a card has its own plate')
    a.low = true; W.PaintBox()
    assert(W.box.low == true, 'no warning edge')
    W.Close(3)
    assert(W.box.low == false, 'the warning edge outlived its roll')
    assert(math.abs(W.box:GetHeight() - b.frame:GetHeight() - c.frame:GetHeight()) < 0.01 and bottom(W.box) == 0, 'the box did not close up')
""")

case2("a roll is a slim strip: the board stays shut until its button is clicked, the button counts the picks, the line names the winner", BOOT + r"""
    local W = FS.LootRollWindow
    local a, b = OpenCard(2), OpenCard(3)
    assert(a.h <= 60 and b.h <= 60, 'a closed roll is ' .. a.h .. ' tall')
    for _, r in ipairs(a.rows) do assert(not r.frame:IsShown(), 'a row on a closed roll') end
    assert(a.toggle.text:GetText() == '0/5', 'count ' .. tostring(a.toggle.text:GetText()))
    a.toggle.btn:RunScript('OnClick')
    assert(a.open and a.rows[5].frame:IsShown() and a.kind:IsShown() and a.h > 150, 'the board did not open')
    assert(not b.open and b.h <= 60, 'the other roll opened too')
    assert(math.abs(W.box:GetHeight() - a.frame:GetHeight() - b.frame:GetHeight()) < 0.01, 'the box did not follow')
    a.toggle.btn:RunScript('OnClick')
    assert(not a.rows[1].frame:IsShown() and a.h <= 60, 'the board did not shut')
    DROPS['7:2'] = { itemHyperlink = 'drop2', winner = {}, rollInfos = {
        Info('Urgal', 'SHAMAN', 3, 41), Info('Kordak', 'SHAMAN', 0, 88, { isWinner = true }), Info('Velyra', 'MAGE', 4) } }
    Fire('LOOT_HISTORY_UPDATE_DROP', 7, 2)
    assert(a.toggle.text:GetText() == '2/3', 'count ' .. tostring(a.toggle.text:GetText()))
    assert(a.detail:GetText() == 'WON BY KORDAK  88' and not a.chip:IsShown(), 'winner line ' .. tostring(a.detail:GetText()))
    assert(not a.rows[1].frame:IsShown(), 'an update opened the board')
    -- the next roll on the same card starts shut, with its own advice
    a.toggle.btn:RunScript('OnClick')
    W.Close(2)
    local again = OpenCard(2)
    assert(not again.open and again.result == nil and again.chip:IsShown(), 'the last roll was left on the card')
""")

RUN_WORLD = r"""
    local Obj = getmetatable(UIParent)
    for _, m in ipairs({ 'SetMovable', 'SetClampedToScreen', 'EnableMouseWheel', 'SetFrameStrata' }) do
        if not Obj[m] and not Obj.__index[m] then (type(Obj.__index) == 'table' and Obj.__index or Obj)[m] = function() end end
    end
    ForeverSTUwaveDB = {}
    CLOCK = 1000
    function time() return CLOCK end
    function date() return 'Dec 28 20:00' end
    INST = { 'Razorfen Kraul', 'party', 1, '', 5, 0, false, 47 }
    function GetInstanceInfo() return unpack(INST) end
    INSTANCE_RESET_SUCCESS = '%s has been reset.'
    local G = FS.LootRunLog
    if not G.started then G.Start() end
    Fire('PLAYER_ENTERING_WORLD')
    local function Drop(n, item, rolls)
        DROPS['7:' .. n] = { itemHyperlink = item, winner = {}, rollInfos = rolls }
        Fire('LOOT_HISTORY_UPDATE_DROP', 7, n)
    end
"""

case2("run log: a drop sent again is one roll, the counts are per player, a need on gear the class cannot use is counted", BOOT + RUN_WORLD + r"""
    CLOCK = 1060
    Drop(3, 'drop3', { Info('Urgal', 'SHAMAN', 4), Info('Velyra', 'MAGE', 0, 20) })
    Drop(3, 'drop3', { Info('Urgal', 'SHAMAN', 3, 60), Info('Velyra', 'MAGE', 0, 20, { isWinner = true }) })
    Drop(2, 'drop2', { Info('Urgal', 'SHAMAN', 0, 90, { isWinner = true }), Info('Velyra', 'MAGE', 0, 12), Info('Pip', 'ROGUE', 5) })
    local runs = G.Runs()
    assert(#runs == 1 and #runs[1].rolls == 2, 'runs ' .. #runs .. ' rolls ' .. #runs[1].rolls)
    assert(runs[1].name == 'Razorfen Kraul' and runs[1].start == 1000, 'the run ' .. tostring(runs[1].start))
    local p = G.Players(runs[1])
    assert(p[1].name == 'Velyra' and p[1].need == 2 and p[1].won == 1 and p[1].bad >= 1, 'most needs first')
    assert(p[2].name == 'Urgal' and p[2].need == 1 and p[2].greed == 1 and p[2].won == 1 and p[2].me, 'the player')
    assert(p[3].name == 'Pip' and p[3].pass == 1, 'the pass')
    assert(#G.Lines(runs[1], 'Urgal') == 1 and #G.Lines(runs[1], nil, 2) == 5, 'the lines')
""")

case2("run log: a reload goes on with the run; a reset, another instance or an hour starts a new one; the oldest go", BOOT + RUN_WORLD + r"""
    local one = { Info('Urgal', 'SHAMAN', 3, 60) }
    Drop(1, 'drop1', one)
    CLOCK = CLOCK + 1800
    Drop(2, 'drop2', one)
    assert(#G.Runs() == 1, 'half an hour split the run')
    Fire('CHAT_MSG_SYSTEM', 'Razorfen Kraul has been reset.')
    Drop(3, 'drop3', one)
    assert(#G.Runs() == 2, 'a reset did not start a run')
    CLOCK = CLOCK + 3601
    Drop(1, 'drop1', one)
    assert(#G.Runs() == 3, 'an hour did not')
    INST = { 'Wailing Caverns', 'party', 1, '', 5, 0, false, 43 }
    Drop(2, 'drop2', one)
    assert(#G.Runs() == 4 and G.Runs()[1].name == 'Wailing Caverns', 'another instance did not')
    for _ = 1, 30 do CLOCK = CLOCK + 3601; Drop(1, 'drop1', one) end
    assert(#G.Runs() == 20, 'kept ' .. #G.Runs())
""")

case2("run log: the window is built on the first open, toggles, shows a player's needs, and a sample or practice roll is never saved", BOOT + RUN_WORLD + r"""
    assert(G.win == nil, 'built before it was asked for')
    Drop(3, 'drop3', { Info('Urgal', 'SHAMAN', 3, 60), Info('Velyra', 'MAGE', 0, 20, { isWinner = true }) })
    assert(G.fresh == true, 'no dot for a new roll')
    SlashCmdList.FSLOOT('')
    assert(G.win:IsShown() and G.fresh == false, 'not open, or still marked new')
    assert(G.win.players[1].who == 'Velyra' and G.win.players[2].btn:IsShown() and not G.win.players[3].btn:IsShown(), 'the players')
    assert(G.win.lines[1].btn:IsShown() and not G.win.lines[2].btn:IsShown(), 'the items')
    G.win.lines[1].btn:RunScript('OnClick')
    assert(G.win.lines[3].btn:IsShown(), 'an item did not open')
    G.win.players[2].btn:RunScript('OnClick')
    assert(G.view.who == 'Urgal' and not G.win.lines[1].btn:IsShown() and G.win.empty:IsShown(), 'only the needs of a player')
    SlashCmdList.FSLOOT('')
    assert(not G.win:IsShown(), 'did not close')
    SlashCmdList.FSLOOT('sample')
    assert(G.win:IsShown() and G.Shown().name == 'Sample run' and #G.Runs() == 1, 'the sample')
    SlashCmdList.FSROLL('')
    FlushTimers()
    assert(#G.Runs() == 1 and #G.Runs()[1].rolls == 1, 'a practice roll was logged')
""")

case2("loot log: what the player picks up alone is counted per item, others' loot is not, and world loot does not end a dungeon run", BOOT + RUN_WORLD + r"""
    LOOT_ITEM_SELF, LOOT_ITEM_SELF_MULTIPLE = 'You receive loot: %s.', 'You receive loot: %sx%d.'
    local function Say(t) Fire('CHAT_MSG_LOOT', t) end
    Drop(3, 'drop3', { Info('Urgal', 'SHAMAN', 3, 60, { isWinner = true }) })
    INST = { 'Kalimdor', 'none', 0, '', 0, 0, false, 1 }
    G.fresh = false
    Say('You receive loot: |Hitem:1|h[Wool-Cloth (a)]|h.')
    Say('You receive loot: |Hitem:1|h[Wool-Cloth (a)]|hx3.')
    Say('You receive loot: |Hitem:2|h[Tusk]|h.')
    Say('Kordak receives loot: |Hitem:2|h[Tusk]|h.')
    local run = G.Runs()[1]
    assert(run.name == 'Open world' and #run.items == 2 and G.ItemCount(run) == 5, 'items ' .. #run.items .. ' count ' .. G.ItemCount(run))
    assert(not G.fresh, 'own loot lit the dot')
    SlashCmdList.FSLOOT('')
    assert(G.win.lines[2].btn:IsShown() and not G.win.players[1].btn:IsShown() and not G.win.all:IsShown(), 'the solo view')
    INST = { 'Razorfen Kraul', 'party', 1, '', 5, 0, false, 47 }
    Say('You receive loot: |Hitem:2|h[Tusk]|h.')
    run = G.Runs()[1]
    assert(#G.Runs() == 2 and run.name == 'Razorfen Kraul' and #run.rolls == 1 and #run.items == 1, 'world loot split the run')
    G.Refresh()
    assert(G.win.label:GetText() == 'ALL ROLLS  1' and G.win.all:IsShown(), 'the rolls come first')
    G.win.all:RunScript('OnClick')
    assert(G.win.label:GetText() == 'PICKED UP  1', 'the switch ' .. G.win.label:GetText())
    FS.Config.Set('loot.logItems', false)
    Say('You receive loot: |Hitem:2|h[Tusk]|h.')
    assert(G.ItemCount(run) == 1, 'counted with the setting off')
""")

case2("loot log: money gained counts, a vendor's or the mail's does not, and spending takes nothing off", BOOT + RUN_WORLD + r"""
    local gold = 1000
    function GetMoney() return gold end
    local function Purse(v) gold = v; Fire('PLAYER_MONEY') end
    INST = { 'Kalimdor', 'none', 0, '', 0, 0, false, 1 }
    Fire('PLAYER_ENTERING_WORLD')
    Purse(1250)
    Purse(1100)
    Purse(1130)
    assert(G.Runs()[1].money == 280, 'gained ' .. tostring(G.Runs()[1].money))
    Fire('MERCHANT_SHOW'); Purse(5000); Fire('MERCHANT_CLOSED'); Purse(5500)
    assert(G.Runs()[1].money == 280, 'vendor money counted')
    NOW = NOW + 5
    Purse(5510)
    assert(G.Runs()[1].money == 290, 'never started again')
    SlashCmdList.FSLOOT('')
    assert(G.win.foot:IsShown() and not G.win.empty:IsShown(), 'no money line')
    assert(G.win.coins[1].value:GetText():find('2s') and G.win.coins[1].value:GetText():find('90c'), G.win.coins[1].value:GetText())
""")

case2("run log: it opens by itself on leaving only with its setting on", BOOT + RUN_WORLD + r"""
    Drop(3, 'drop3', { Info('Urgal', 'SHAMAN', 3, 60) })
    INST = { 'Kalimdor', 'none', 0, '', 0, 0, false, 1 }
    Fire('PLAYER_ENTERING_WORLD')
    assert(G.win == nil or not G.win:IsShown(), 'opened with the setting off')
    INST = { 'Razorfen Kraul', 'party', 1, '', 5, 0, false, 47 }
    Fire('PLAYER_ENTERING_WORLD')
    FS.Config.Set('loot.logAuto', true)
    INST = { 'Kalimdor', 'none', 0, '', 0, 0, false, 1 }
    Fire('PLAYER_ENTERING_WORLD')
    assert(G.win:IsShown(), 'did not open')
""")

if __name__ == "__main__":
    first = H.main("loot skin", SCENES)
    if "--png" in sys.argv:
        prefix = sys.argv[sys.argv.index("--png") + 1]
        sys.argv = [a for a in sys.argv if a != "--png" and a != prefix] + ["--png", prefix + "-window"]
    second = H2.main("roll window", ROLL_SCENES)
    raise SystemExit(first or second)
