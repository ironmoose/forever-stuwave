-- Forever STUwave: Loot roll window (the arcade scoreboard)
-- Our own roll cards in place of the stock group loot toasts (mockups/loot-roll-window-v2-2026-12-21.html, direction A, with a
-- draining timer bar). Every roll the client opens is a slim strip in one box off to the side of the screen, and a button on the
-- strip opens its board:
--
--   * the strip: the item (icon, name in its quality colour), a seven segment countdown;
--   * the timer bar at the strip's foot: drains with the time left, cyan, amber under 12 seconds, pink under 6 with a pink box edge;
--   * the advice line (FS.LootAdvice): the verdict chip and the detail (hover for why, right click for the spec);
--   * the keys: need (die), greed (coin; a gold star when the drop offers transmog instead), pass (cross). A click sends the same
--     RollOnLoot the stock buttons send; the pick stays lit and the others dim. The key the advice suggests wears a pulsing ring;
--   * the count button (3/5 have picked) that opens the board; with the winner known the advice line says who won;
--   * the board, shut until asked for: a kind line and one row per player from the client's loot history (C_LootHistory.GetSortedInfoForDrop, matched to the roll by its
--     item link): what they picked, a roll bar that flickers while they wait on the dice and fills to the roll when it lands, the
--     roll number, CAN'T USE on a need for armor heavier than the class can ever wear or a shield it cannot carry, and the winner
--     (gold row, crown, a sweep). Before the history knows the drop the rows are the group roster, all waiting.
--     A party shows everyone. A raid shows you and every player who needed, greeded or took transmog (rolled first, at most
--     ROWS), and one line counts the rest ("+14 passed  9 waiting").
--
-- The stock toasts keep running (their events, layout and container are untouched) and are only held out of sight: alpha 0 and no
-- mouse on the toast, its icon and its keys. Off (the "STUwave roll cards" setting, after a reload) the stock toasts come back with
-- the LootRolls.lua skin.
--
-- /fsroll opens practice cards (see "Practice rolls" near the end): made up rollers on a real item, nothing sent to the game.

local _, FS = ...

local Theme, Kit, L, R = FS.Theme, FS.ControlKit, FS.LootSkin, FS.LootRollSkin
if not (Theme and Kit and L and R and L.C and type(_G.CreateFrame) == "function") then return end

local W = {}
FS.LootRollWindow = W

local C = L.C
local Plain, Try = Kit.Plain, Kit.Try
local Config = FS.Config

W.SETTING = {
    key = "loot.rollWindow", default = true, label = "STUwave roll cards",
    tip = "Loot rolls open in STUwave's own small box at the side of the screen: a countdown, the advice, and a button that shows "
        .. "what everyone in the group picked and rolled. Drag it to move it. Off brings the game's roll toasts back. Takes effect after a reload.",
}
if Config and Config.RegisterDefault then Config.RegisterDefault(W.SETTING.key, W.SETTING.default) end

-- The text of the box: one font and size for the names (items and players), one for the small text. The countdown and the roll
-- numbers keep the seven segment face and grow with the names.
local MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Fonts\\"
local DISPLAY = Theme.FONT_ORBITRON or MEDIA .. "FSDisplay-Bold.ttf"
local MONO = Theme.FONT_MONO or MEDIA .. "MononokiNerdFontMono-Bold.ttf"
local SEGMENT = MEDIA .. "FSSegment-Regular.ttf"
W.FONTS = {
    { value = "display", text = "Arcade", path = DISPLAY },
    { value = "mono", text = "Mono", path = MONO },
    { value = "game", text = "Game font", path = _G.STANDARD_TEXT_FONT or "Fonts\\FRIZQT__.TTF" },
    { value = "narrow", text = "Game narrow", path = "Fonts\\ARIALN.TTF" },
}
W.LOOK = {
    nameFont = { key = "loot.rollNameFont", default = "display", label = "Name font", tip = "The font of the item and player names." },
    nameSize = { key = "loot.rollNameSize", default = 13, min = 10, max = 18, step = 1, label = "Name size",
        tip = "The size of the item and player names. The box grows with it." },
    textFont = { key = "loot.rollTextFont", default = "mono", label = "Small text font",
        tip = "The font of the advice, the item's kind and the count." },
    textSize = { key = "loot.rollTextSize", default = 12, min = 9, max = 16, step = 1, label = "Small text size",
        tip = "The size of the advice, the item's kind and the count. The box grows with it." },
}
for _, def in pairs(W.LOOK) do
    if Config and Config.RegisterDefault then Config.RegisterDefault(def.key, def.default) end
end

function W.FontOf(value)
    for _, f in ipairs(W.FONTS) do if f.value == value then return f end end
end

-- The saved settings are not there while the files load: the look is the default one until W.Start.
local function Saved(def)
    if W.started and Config and Config.Get then return Config.Get(def.key) end
    return def.default
end

local function LookFont(def) return W.FontOf(Saved(def)) or W.FontOf(def.default) end

local function LookSize(def)
    local v = Saved(def)
    if type(v) ~= "number" then return def.default end
    return math.max(def.min, math.min(def.max, math.floor(v + 0.5)))
end

local ENABLED_AT_LOAD
function W.Enabled()
    if ENABLED_AT_LOAD == nil then
        -- read once: the cards and the stock toasts trade places only on a reload; no settings store leaves the stock toasts
        ENABLED_AT_LOAD = (Config and Config.Get and Config.Get(W.SETTING.key) ~= false) and true or false
    end
    return ENABLED_AT_LOAD
end

-------------------------------------------------------------------------------
-- Layout, in physical pixels of the mockup (one mock pixel is one screen pixel)
-------------------------------------------------------------------------------

-- What never changes. The rest is worked out from the two text sizes by Measure.
local LAY = {
    CUT = 8, CARDS = 4, HEAD_X = 8, ICON_X = 8, ICON_Y = 9, ICON_IN = 3, BAR_H = 2, ADV_Y = 34, ADV_PAD = 5,
    KEY = 26, KEY_Y = 5, KEY_GAP = 6, KEY_R = 10, KEY_CUT = 5, CARET = 7, ROWS = 8, FOOT = 6,
    IDX_X = 14, PNAME_X = 32, ROLLBAR_W = 70, CROWN_R = 6, CELLS = 7,
    LOW = 12, CRITICAL = 6, LINGER = 6, ORPHAN = 3,
}
W.LAY = LAY

local FACE = { segment = SEGMENT }

local function Measure()
    local L_, floor, ceil = LAY, math.floor, math.ceil
    local n, t = LookSize(W.LOOK.nameSize), LookSize(W.LOOK.textSize)
    FACE.name, FACE.small = LookFont(W.LOOK.nameFont).path, LookFont(W.LOOK.textFont).path
    local middle = L_.KEY_Y + L_.KEY / 2                       -- the first line's text sits level with the keys
    L_.NAME, L_.NAME_H = n, n + 4
    L_.NAME_Y = floor(middle - L_.NAME_H / 2 + 0.5)
    L_.CLOCK = n + 6
    L_.CLOCK_W, L_.CLOCK_H = ceil(L_.CLOCK * 28 / 17), L_.CLOCK + 3
    L_.CLOCK_WIDE = ceil(L_.CLOCK * 2.4) + 2                    -- "4:59": four cells of the segment face, 0.6 em each
    L_.CLOCK_Y = floor(middle - L_.CLOCK_H / 2)
    L_.ADV, L_.ADV_H = t, t + 5
    L_.ICON = L_.ADV_Y + L_.ADV_H - L_.ICON_Y - 4
    L_.NAME_X = L_.ICON_X + L_.ICON + 6
    L_.BAR_Y = L_.ADV_Y + L_.ADV_H + 4
    L_.CLOSED_H = L_.BAR_Y + 5
    L_.COUNT = t - 1
    L_.MORE_W = 17 + 3 * L_.COUNT
    L_.KIND = t - 2
    L_.KIND_Y = L_.CLOSED_H + 4
    L_.BOARD_Y = L_.KIND_Y + L_.KIND + 6
    L_.PNAME = n - 1
    L_.RH = math.max(n + 8, t + 7)
    L_.PICK_X = L_.PNAME_X + 7 * L_.PNAME + 20
    L_.BAR_X = L_.PICK_X + 20
    L_.ROLL = n + 2
    L_.ROLL_W = ceil(L_.ROLL * 1.8) + 2                         -- "100"; a gap keeps its 1 off the bar's end
    L_.ROLL_R = L_.BAR_X + L_.ROLLBAR_W + 6 + L_.ROLL_W
    L_.CHIP_X = L_.ROLL_R + 6
    L_.MORE_H = t + 4
    -- wide enough for an item name of some 22 letters, and for the chip with a short detail beside it
    local right = 4 + L_.CLOCK_W + 6 + 3 * L_.KEY + 2 * L_.KEY_GAP + L_.KEY_R
    L_.W = ceil(math.max(L_.NAME_X + 14.5 * n + right, L_.NAME_X + 27 * t))
end
Measure()

local CLASS_FALLBACK = { 0.82, 0.82, 0.82 }
local RED = Theme.COLOR_RED or { 1, 0.231, 0.306 }
local PICK = {
    need = { color = C.cyan, glyph = "die" }, greed = { color = C.gold, glyph = "coin" }, mog = { color = C.gold, glyph = "star" },
    pass = { color = C.pink, glyph = "x" }, wait = { color = C.steel },
}
-- the roll types RollOnLoot takes (the ids on the stock buttons: need 1, greed 2, transmog 4, pass 0)
local ROLL = { need = _G.LOOT_ROLL_TYPE_NEED or 1, greed = _G.LOOT_ROLL_TYPE_GREED or 2, mog = 4, pass = _G.LOOT_ROLL_TYPE_PASS or 0 }

-- The heaviest armor each class can ever wear (1 cloth .. 4 plate) and the classes that carry a shield: a need on anything
-- heavier, or on a shield by anyone else, is a need the player cannot use. Level gates (mail at 40) are left out, so the flag is
-- never raised on a class that will wear it later.
local ARMOR_MAX = { WARRIOR = 4, PALADIN = 4, DEATHKNIGHT = 4, HUNTER = 3, SHAMAN = 3, ROGUE = 2, DRUID = 2, MAGE = 1, PRIEST = 1,
    WARLOCK = 1 }
local SHIELD = { WARRIOR = true, PALADIN = true, SHAMAN = true }

local function CantUse(item, class)
    if not (item and item.classID == 4 and class and ARMOR_MAX[class]) then return false end
    local sub = item.subID
    if sub and sub >= 1 and sub <= 4 and item.equipLoc ~= "INVTYPE_CLOAK" then return sub > ARMOR_MAX[class] end
    if sub == 6 then return not SHIELD[class] end
    return false
end
W.CantUse = CantUse

-------------------------------------------------------------------------------
-- Fonts: the display face and the seven segment face follow the pixel scale like the kit's mono labels
-------------------------------------------------------------------------------

local faces = setmetatable({}, { __mode = "k" })

local function Face(fs)
    local f = faces[fs]
    if not f then return end
    Theme.SetFontChecked(fs, FACE[f.face], LAY[f.size] * Kit.LAYOUT_SCALE / Kit.Ppu(f.host), "")
    if fs.SetShadowColor then fs:SetShadowColor(0, 0, 0, 0) end
end

-- A line of text: `face` is "name", "small" or "segment", `size` names its size in LAY, so a changed look or pixel scale sets
-- both again (ApplyFaces).
local function Text(host, face, size, color, justify)
    local fs = host:CreateFontString(nil, "OVERLAY")
    faces[fs] = { face = face, size = size, host = host }
    Face(fs)
    if fs.SetWordWrap then fs:SetWordWrap(false) end
    if fs.SetJustifyH then fs:SetJustifyH(justify or "LEFT") end
    fs:SetTextColor(color[1], color[2], color[3], color[4] or 1)
    fs:SetText("")
    return fs
end

local function ApplyFaces() for fs in pairs(faces) do Face(fs) end end

-- How wide `text` is in a label's font, in layout pixels. A label with a width set answers with the cut width, so the width comes
-- off first; the caller seats the label again.
local function WidthOf(fs, text)
    fs:SetText(text)
    if fs.SetWidth then fs:SetWidth(0) end
    local w = Plain(Try(fs.GetStringWidth, fs))
    if type(w) ~= "number" or w <= 0 then return #text * math.ceil(LAY.ADV * 0.6) end
    return math.ceil(w / Kit.U(faces[fs].host, 1))
end

local function Paint(fs, color, alpha) fs:SetTextColor(color[1], color[2], color[3], alpha or 1) end

local function Mouse(frame, on) if type(frame) == "table" and type(frame.EnableMouse) == "function" then pcall(frame.EnableMouse, frame, on) end end

-------------------------------------------------------------------------------
-- The stock toasts: held out of sight, their own code left to run
-------------------------------------------------------------------------------

local held = setmetatable({}, { __mode = "k" })

function W.HoldStock(f)
    if type(f) ~= "table" or held[f] then return end
    held[f] = true
    f.fsLootRollSkin = true
    pcall(f.SetAlpha, f, 0)
    Mouse(f, false)
    Mouse(f.IconFrame, false)
    local box = type(f.LootButtonContainer) == "table" and f.LootButtonContainer or f
    for _, k in ipairs({ "NeedButton", "GreedButton", "TransmogButton", "PassButton" }) do
        Mouse(box[k], false)
        if box ~= f then Mouse(f[k], false) end
    end
    -- the stock code never sets the toast's alpha today; if it ever does, it goes straight back to 0
    Kit.HookFunc(f, "SetAlpha", function(self, a) if a ~= 0 then self:SetAlpha(0) end end)
end

-------------------------------------------------------------------------------
-- The data: rolls, the history, the group
-------------------------------------------------------------------------------

local cards = {}      -- the card frames, built once (LAY.CARDS)
local active = {}     -- rollID -> card, in the order they opened
local order = {}      -- rollIDs, oldest first
local practice = {}   -- rollID (negative) -> a practice roll, see "Practice rolls"
W.active, W.order, W.practice = active, order, practice

local function ItemOf(rollID)
    local item
    if practice[rollID] then
        local link = practice[rollID].link
        local info = (_G.C_Item and _G.C_Item.GetItemInfo) or _G.GetItemInfo
        local ok, name, _, quality, _, _, _, _, _, _, texture = pcall(info, link)
        if not ok or type(Plain(name)) ~= "string" then return nil end
        item = { link = link, texture = Plain(texture), name = Plain(name), count = 1, quality = L.QualityOf(quality), bop = false,
            canNeed = true, canGreed = true, canMog = false }
    else
        local link = Plain(Try(_G.GetLootRollItemLink, rollID))
        local ok, texture, name, count, quality, bop, canNeed, canGreed, _, reasonNeed, reasonGreed, _, _, canMog = pcall(_G.GetLootRollItemInfo, rollID)
        if not ok then return nil end
        item = {
            link = type(link) == "string" and link or nil, texture = Plain(texture), name = Plain(name), count = Plain(count),
            quality = L.QualityOf(quality), bop = Plain(bop) == true, canNeed = Plain(canNeed) == true,
            canGreed = Plain(canGreed) == true, canMog = Plain(canMog) == true, reasonNeed = Plain(reasonNeed), reasonGreed = Plain(reasonGreed),
        }
    end
    if item.link then
        local inst = (_G.C_Item and _G.C_Item.GetItemInfoInstant) or _G.GetItemInfoInstant
        local okI, _, _, subType, equipLoc, _, classID, subID = pcall(inst, item.link)
        if okI then item.subType, item.equipLoc, item.classID, item.subID = Plain(subType), Plain(equipLoc), Plain(classID), Plain(subID) end
        local info = (_G.C_Item and _G.C_Item.GetItemInfo) or _G.GetItemInfo
        local okL, _, _, _, ilvl = pcall(info, item.link)
        if okL then item.ilvl = Plain(ilvl) end
    end
    return item
end

-- The kind line: subtype, slot and item level, upper case ("LEATHER  FEET  ILVL 24"), what the client knows of it.
local function KindOf(item)
    local parts = {}
    if type(item.subType) == "string" and item.subType ~= "" and item.subType ~= "Miscellaneous" then parts[#parts + 1] = item.subType end
    local slot = type(item.equipLoc) == "string" and item.equipLoc ~= "" and _G[item.equipLoc]
    if type(slot) == "string" and slot ~= "" then parts[#parts + 1] = slot end
    if type(item.ilvl) == "number" and item.ilvl > 0 then parts[#parts + 1] = "ILVL " .. item.ilvl end
    if item.bop then parts[#parts + 1] = "BOP" end
    return string.upper(table.concat(parts, "  "))
end

local function ClassOf(token)
    local cc = (_G.C_ClassColor and _G.C_ClassColor.GetClassColor and Try(_G.C_ClassColor.GetClassColor, token))
        or (_G.RAID_CLASS_COLORS and _G.RAID_CLASS_COLORS[token])
    if type(cc) == "table" and type(cc.r) == "number" then return { cc.r, cc.g, cc.b } end
    return CLASS_FALLBACK
end

W.ClassOf = ClassOf

local function UnitRow(unit, self)
    local name = Plain(Try(_G.UnitName, unit))
    if type(name) ~= "string" or name == "" then return nil end
    local _, class = Try(_G.UnitClass, unit)
    return { name = name, class = Plain(class), pick = "wait", self = self }
end

-- The group as rows, all waiting, the player first: the board before the history knows the drop.
local function Roster()
    local rows = { UnitRow("player", true) }
    local raid = Plain(Try(_G.IsInRaid)) == true
    local n = Plain(Try(_G.GetNumGroupMembers)) or 0
    if raid then
        for i = 1, math.min(n, 40) do
            local unit = "raid" .. i
            if not Plain(Try(_G.UnitIsUnit, unit, "player")) then rows[#rows + 1] = UnitRow(unit) end
        end
    else
        for i = 1, 4 do rows[#rows + 1] = UnitRow("party" .. i) end
    end
    return rows, raid
end

local STATE = _G.Enum and _G.Enum.EncounterLootDropRollState or {}
local function PickOf(state)
    state = Plain(state)
    if state == (STATE.NeedMainSpec or 0) or state == (STATE.NeedOffSpec or 1) then return "need" end
    if state == (STATE.Transmog or 2) then return "mog" end
    if state == (STATE.Greed or 3) then return "greed" end
    if state == (STATE.Pass or 5) then return "pass" end
    return "wait"
end
W.PickOf = PickOf

local function RowsOfDrop(drop)
    local rows = {}
    for _, info in ipairs(type(drop.rollInfos) == "table" and drop.rollInfos or {}) do
        local name = Plain(info.playerName)
        if type(name) == "string" then
            local roll = Plain(info.roll)
            rows[#rows + 1] = { name = name, class = Plain(info.playerClass), pick = PickOf(info.state), self = Plain(info.isSelf) == true,
                roll = type(roll) == "number" and roll or nil, won = Plain(info.isWinner) == true, at = #rows + 1 }
        end
    end
    -- the player first, as on the roster
    table.sort(rows, function(a, b) if a.self ~= b.self then return a.self end return a.at < b.at end)
    return rows
end

W.RowsOfDrop = RowsOfDrop

-- The name a row shows: the first name alone while no one else on the board shares it (the winner line has the full one).
function W.ShortNames(rows)
    local count = {}
    for _, r in ipairs(rows) do
        r.short = r.name:match("^%S+") or r.name
        count[r.short] = (count[r.short] or 0) + 1
    end
    for _, r in ipairs(rows) do if count[r.short] > 1 then r.short = r.name end end
end

local RANK = { need = 1, mog = 2, greed = 3, wait = 4, pass = 5 }

-- What the board shows: a party, everyone; a raid, the player and every roller (rolls first), at most LAY.ROWS, the rest counted.
function W.BoardRows(rows, raid)
    if not raid and #rows <= LAY.ROWS then return rows, nil end
    local keep, passed, waiting, over = {}, 0, 0, 0
    for _, r in ipairs(rows) do
        if r.self or r.pick == "need" or r.pick == "greed" or r.pick == "mog" or r.won then keep[#keep + 1] = r
        elseif r.pick == "pass" then passed = passed + 1
        else waiting = waiting + 1 end
    end
    table.sort(keep, function(a, b)
        if a.won ~= b.won then return a.won == true end
        if (a.roll ~= nil) ~= (b.roll ~= nil) then return a.roll ~= nil end
        if a.roll and b.roll and a.roll ~= b.roll then return a.roll > b.roll end
        if RANK[a.pick] ~= RANK[b.pick] then return RANK[a.pick] < RANK[b.pick] end
        if a.self ~= b.self then return a.self == true end
        return a.name < b.name
    end)
    while #keep > LAY.ROWS do
        local cut = table.remove(keep)
        if cut.self then table.insert(keep, LAY.ROWS, cut) else over = over + 1 end
    end
    local bits = {}
    if over > 0 then bits[#bits + 1] = "+" .. over .. " rolling" end
    if passed > 0 then bits[#bits + 1] = "+" .. passed .. " passed" end
    if waiting > 0 then bits[#bits + 1] = waiting .. " waiting" end
    return keep, #bits > 0 and table.concat(bits, "  ") or nil
end

-------------------------------------------------------------------------------
-- The card
-------------------------------------------------------------------------------

local holder = _G.CreateFrame("Frame", "ForeverSTUwaveLootRolls", _G.UIParent)
if holder.SetFrameStrata then holder:SetFrameStrata("DIALOG") end
holder:SetSize(1, 1)
holder:Hide()
W.holder = holder

-- Seated on UIParent, never anchored to the stock GroupLootContainer: it is a managed frame whose points are cleared each time it
-- hides, and anything anchored to it loses its rect.
-- loot.rollX and loot.rollY hold a place picked by dragging the box or in the layout editor: the bottom middle of a handle
-- HANDLE_H tall, from the bottom middle of the screen. With none picked the box sits off to the side, at the left edge. In the
-- upper half of the screen the rolls hang from the handle's top and stack down, else they stand on its bottom and stack up.
local SIDE, SIDE_TOP = 24, 0.62      -- the default: this far in from the left, its top at this share of the screen's height
local KEY_SX, KEY_SY = "loot.rollX", "loot.rollY"
local HANDLE_H = 199                 -- three closed rolls and a bit; saved places are counted with it
local function SeatPos()
    local x, y
    if Config and Config.Get then x, y = Config.Get(KEY_SX), Config.Get(KEY_SY) end
    if type(x) == "number" and type(y) == "number" then return x, y end
    local ui, u = _G.UIParent, Kit.U(holder, 1)
    local w, h = Plain(Try(ui.GetWidth, ui)), Plain(Try(ui.GetHeight, ui))
    if type(w) ~= "number" or type(h) ~= "number" then return 0, 240 end
    return (SIDE + LAY.W / 2) * u - w / 2, h * SIDE_TOP - HANDLE_H * u
end

local function GrowsDown()
    local _, y = SeatPos()
    local h = Plain(Try(_G.UIParent.GetHeight, _G.UIParent))
    return type(h) == "number" and y + HANDLE_H * Kit.U(holder, 1) / 2 > h / 2
end

local dragging = false
local function Anchor()
    if dragging then return end
    local x, y = SeatPos()
    holder:ClearAllPoints()
    holder:SetPoint("BOTTOM", _G.UIParent, "BOTTOM", x, y)
end

local function Edge(host, x, y, w, h, color, alpha, layer, sub)
    return {
        Kit.Rect(host, x, y, w, 1, color, alpha, layer, sub), Kit.Rect(host, x, y + h - 1, w, 1, color, alpha, layer, sub),
        Kit.Rect(host, x, y, 1, h, color, alpha, layer, sub), Kit.Rect(host, x + w - 1, y, 1, h, color, alpha, layer, sub),
    }
end

local function PaintEdge(t, color, alpha) for _, r in ipairs(t) do r:SetColorTexture(color[1], color[2], color[3], alpha or 1) end end

local function SeatEdge(t, x, y, w, h)
    Kit.Move(t[1], x, y, w, 1); Kit.Move(t[2], x, y + h - 1, w, 1); Kit.Move(t[3], x, y, 1, h); Kit.Move(t[4], x + w - 1, y, 1, h)
end

-- The crown over the winner: an 11 x 6 pixel figure in gold.
local CROWN = { "#....#....#", "##..###..##", "###########", "###########", "###########", "..........." }
local function Crown(host)
    local t = {}
    for r, line in ipairs(CROWN) do
        local c = 1
        while c <= #line do
            if line:sub(c, c) == "#" then
                local e = c
                while line:sub(e + 1, e + 1) == "#" do e = e + 1 end
                t[#t + 1] = { tex = Kit.Rect(host, 0, 0, e - c + 1, 1, C.gold, 1, "OVERLAY", 6), x = c - 1, y = r - 1, w = e - c + 1 }
                c = e + 1
            else
                c = c + 1
            end
        end
    end
    return t
end

local function KeyTip(btn)
    local card = btn.fsCard
    local tip = _G.GameTooltip
    if not (card and type(tip) == "table") then return end
    pcall(tip.SetOwner, tip, btn, "ANCHOR_TOP")
    local words = { need = _G.NEED or "Need", greed = _G.GREED or "Greed", mog = _G.TRANSMOGRIFY or "Transmog", pass = _G.PASS or "Pass" }
    local col = PICK[btn.fsPick].color
    pcall(tip.SetText, tip, words[btn.fsPick], col[1], col[2], col[3])
    local item = card.item
    local reason = item and (btn.fsPick == "need" and not item.canNeed and item.reasonNeed
        or btn.fsPick == "greed" and not item.canGreed and item.reasonGreed)
    local why = reason and _G["LOOT_ROLL_INELIGIBLE_REASON" .. tostring(reason)]
    if type(why) == "string" then pcall(tip.AddLine, tip, why, RED[1], RED[2], RED[3], true) end
    pcall(tip.Show, tip)
end

local function HideTip(owner)
    local tip = _G.GameTooltip
    if type(tip) == "table" and Plain(Try(tip.IsOwned, tip, owner)) then pcall(tip.Hide, tip) end
end

local rolled = {}      -- roll id -> true: the player's pick is in, so a card given away for a newer roll is not opened again

local function Roll(btn)
    local card = btn.fsCard
    if not (card and card.rollID and not card.mine and not card.ended) then return end
    if not Kit.IsEnabled(btn) then return end
    local try = practice[card.rollID]
    if try then try.pick = btn.fsPick end
    -- set before the call: a bind on pickup item answers with CONFIRM_LOOT_ROLL from inside it, which opens the keys again
    local id = card.rollID
    card.mine, rolled[id] = btn.fsPick, true
    if not try and not pcall(_G.RollOnLoot, id, ROLL[btn.fsPick]) then card.mine, rolled[id] = nil, nil end
    W.PaintKeys(card)
    W.Admit()
end

-- The game asks "this will bind to you" first: nothing is rolled until that is accepted (ConfirmLootRoll), and Cancel rolls nothing.
function W.Unpick(rollID)
    rollID = Plain(rollID)
    local card = rollID and active[rollID]
    if rollID then rolled[rollID] = nil end
    if card then card.mine = nil W.PaintKeys(card) end
end

function W.Confirmed(rollID, kind)
    rollID, kind = Plain(rollID), Plain(kind)
    local card = rollID and active[rollID]
    if not card or card.ended then return end
    for pick, code in pairs(ROLL) do if code == kind then card.mine, rolled[rollID] = pick, true end end
    W.PaintKeys(card)
    W.Admit()
end

local function BuildKey(card, pick)
    local P = LAY.KEY
    local b = _G.CreateFrame("Button", nil, card.frame)
    b.fsCard, b.fsPick = card, pick
    local k = { btn = b, pick = pick }
    k.plate = Kit.Plate(b, LAY.KEY_CUT, P, P)
    if pick == "need" or pick == "greed" then
        k.art = R.Sprite and R.Sprite(b, pick == "need" and "die" or "coin", math.floor((P - 18) / 2), 3)
    end
    if not k.art then
        local g = PICK[pick].glyph
        k.glyph = L.Glyph(b, g, math.floor((P - 16) / 2), 3, PICK[pick].color, "OVERLAY", 5)
    end
    k.led = Kit.Rect(b, 6, P - 4, P - 12, 2, PICK[pick].color, 0.8, "OVERLAY", 5)
    -- the ring the advice lights, two pixels out, pulsing
    local ringHost = _G.CreateFrame("Frame", nil, b)
    Mouse(ringHost, false)
    Kit.Place(ringHost, b, -3, -3, P + 6, P + 6)
    k.ring = { host = ringHost, plate = Kit.Plate(ringHost, LAY.KEY_CUT + 2, P + 6, P + 6) }
    Kit.PaintPlate(k.ring.plate, C.ink, 0, PICK[pick].color, 1, 1)
    if type(ringHost.CreateAnimationGroup) == "function" then
        local ok, group = pcall(function()
            local g = ringHost:CreateAnimationGroup()
            if g.SetLooping then g:SetLooping("BOUNCE") end
            local fade = g:CreateAnimation("Alpha")
            fade:SetDuration(0.6); fade:SetFromAlpha(1); fade:SetToAlpha(0.3)
            return g
        end)
        k.ring.pulse = ok and group or nil
    end
    ringHost:Hide()
    b:SetScript("OnClick", Roll)
    b:SetScript("OnEnter", KeyTip)
    b:SetScript("OnLeave", HideTip)
    -- a key that cannot be pressed still says why
    if b.SetMotionScriptsWhileDisabled then b:SetMotionScriptsWhileDisabled(true) end
    if b.RegisterForClicks then b:RegisterForClicks("LeftButtonUp") end
    k.state = Kit.Track(b, function() W.PaintKey(card, k) end)
    return k
end

local function BuildRow(card, i)
    local f = _G.CreateFrame("Frame", nil, card.frame)
    if f.SetClipsChildren then f:SetClipsChildren(true) end
    Mouse(f, false)
    local row = { frame = f, i = i }
    row.tint = Kit.Rect(f, 0, 0, 1, 1, C.gold, 0.08, "BACKGROUND", 2)
    row.sweep = Kit.Rect(f, 0, 0, 60, 1, C.gold, 0.22, "BACKGROUND", 3)
    if row.sweep.SetGradient and _G.CreateColor then
        pcall(row.sweep.SetGradient, row.sweep, "HORIZONTAL", _G.CreateColor(C.gold[1], C.gold[2], C.gold[3], 0),
            _G.CreateColor(C.gold[1], C.gold[2], C.gold[3], 0.35))
    end
    row.you = Kit.Rect(f, 0, 2, 2, 1, C.pink, 1, "ARTWORK", 2)
    row.idx = Text(f, "segment", "COUNT", C.line)
    row.idx:SetText(string.format("%02d", i))
    row.name = Text(f, "name", "PNAME", C.text)
    -- the pick glyphs are many small rects: they sit on a frame of their own, so a new size moves one thing
    row.pick = _G.CreateFrame("Frame", nil, f)
    Mouse(row.pick, false)
    row.glyphs = {}
    for pick, spec in pairs(PICK) do
        if spec.glyph then
            row.glyphs[pick] = L.Glyph(row.pick, spec.glyph, 0, 0, spec.color, "OVERLAY", 4)
            row.glyphs[pick].SetShown(false)
        end
    end
    row.dots = {}
    for d = 0, 2 do row.dots[d + 1] = Kit.Rect(row.pick, 2 + d * 4, 7, 2, 2, C.steel, 1, "OVERLAY", 4) end
    row.track = Kit.Rect(f, 0, 0, LAY.ROLLBAR_W, 7, C.off, 1, "ARTWORK", 1)
    row.fill = Kit.Rect(f, 0, 0, 1, 7, C.cyan, 1, "ARTWORK", 2)
    row.cells = {}
    for c = 1, LAY.CELLS do row.cells[c] = Kit.Rect(f, 0, 0, 8, 7, C.cyan, 0.35, "ARTWORK", 3) end
    row.roll = Text(f, "segment", "ROLL", C.cyan, "RIGHT")
    row.chip = Kit.Rect(f, 0, 0, 1, 1, R.FILL and R.FILL.red or C.ink, 1, "ARTWORK", 2)
    row.chipEdge = Edge(f, 0, 0, 1, 1, RED, 1, "ARTWORK", 3)
    row.chipText = Text(f, "small", "KIND", RED)
    row.crown = Crown(f)
    return row
end

-- What a row's pieces that are 7 to 9 pixels tall drop by to stay in the middle of a taller row.
local function RowDrop() return math.floor((LAY.RH - 19) / 2) end

local function SeatRow(row)
    local f, drop = row.frame, RowDrop()
    Kit.Move(row.tint, 0, 0, LAY.W - 2 * LAY.HEAD_X, LAY.RH - 2)
    Kit.Move(row.sweep, 0, 0, 60, LAY.RH - 2)
    Kit.Move(row.you, 0, 2, 2, LAY.RH - 6)
    Kit.Place(row.idx, f, LAY.IDX_X - LAY.HEAD_X, 0, LAY.PNAME_X - LAY.IDX_X - 1, LAY.RH - 4)
    Kit.Place(row.name, f, LAY.PNAME_X - LAY.HEAD_X, 0, LAY.PICK_X - LAY.PNAME_X - 4, LAY.RH - 4)
    Kit.Place(row.pick, f, LAY.PICK_X - LAY.HEAD_X - 4, drop, 16, 16)
    local bx = LAY.BAR_X - LAY.HEAD_X
    Kit.Move(row.track, bx, 5 + drop, LAY.ROLLBAR_W, 7)
    for c, cell in ipairs(row.cells) do Kit.Move(cell, bx + (c - 1) * 10, 5 + drop, 8, 7) end
    Kit.Place(row.roll, f, LAY.ROLL_R - LAY.HEAD_X - LAY.ROLL_W, 0, LAY.ROLL_W, LAY.RH - 3)
end

-- Dragging any card moves the whole stack (the cards hang off the holder), and where it is let go is kept. The place is worked
-- out from the first card, from its top when it lands in the half of the screen where the cards stack down.
local function StopDrag()
    if not dragging then return end
    dragging = false
    holder:StopMovingOrSizing()
    if holder.SetUserPlaced then pcall(holder.SetUserPlaced, holder, false) end
    local ui, first = _G.UIParent, W.active[W.order[1]]
    local width, height = Plain(Try(ui.GetWidth, ui)), Plain(Try(ui.GetHeight, ui))
    local f = first and first.frame
    local left, bottom = f and Plain(Try(f.GetLeft, f)), f and Plain(Try(f.GetBottom, f))
    if type(width) == "number" and type(height) == "number" and type(left) == "number" and type(bottom) == "number" then
        local w, h, box = f:GetWidth(), f:GetHeight(), HANDLE_H * Kit.U(holder, 1)
        local y = bottom + h - box
        if y + box / 2 <= height / 2 then y = bottom end
        Config.Set(KEY_SX, left + w / 2 - width / 2)
        Config.Set(KEY_SY, y)
    end
    W.Layout()
end

local function StartDrag(self)
    if dragging or not (Config and Config.Set) then return end
    dragging, W.dragBy = true, self
    HideTip(self)
    holder:SetMovable(true)
    holder:StartMoving()
end

local function DragHandle(f)
    f:RegisterForDrag("LeftButton")
    f:SetScript("OnDragStart", StartDrag)
    f:SetScript("OnDragStop", StopDrag)
end

-- The button that opens the board: how many of the group have picked, and a caret that points the way it goes.
local function BuildToggle(card)
    local b = _G.CreateFrame("Button", nil, card.frame)
    local t = { btn = b, caret = {} }
    t.fill = Kit.Rect(b, 0, 0, 1, 1, C.ink, 1, "ARTWORK", 1)
    t.edge = Edge(b, 0, 0, 1, 1, C.line, 1, "ARTWORK", 2)
    t.text = Text(b, "small", "COUNT", C.text)
    for i = 1, 4 do t.caret[i] = Kit.Rect(b, 0, 0, 1, 1, C.cyan, 1, "OVERLAY", 3) end
    b:SetScript("OnClick", function()
        card.open = not card.open
        W.PaintBoard(card)
        W.Layout()
    end)
    b:SetScript("OnEnter", function(self)
        local tip = _G.GameTooltip
        if type(tip) ~= "table" then return end
        pcall(tip.SetOwner, tip, self, "ANCHOR_RIGHT")
        pcall(tip.SetText, tip, card.open and "Hide what everyone rolled" or "Show what everyone rolled")
        pcall(tip.Show, tip)
    end)
    b:SetScript("OnLeave", HideTip)
    t.state = Kit.Track(b, function() W.PaintToggle(card) end)
    return t
end

local function SeatToggle(card)
    local t = card.toggle
    Kit.Place(t.btn, card.frame, LAY.W - LAY.KEY_R - LAY.MORE_W, LAY.ADV_Y, LAY.MORE_W, LAY.ADV_H)
    Kit.Move(t.fill, 0, 0, LAY.MORE_W, LAY.ADV_H)
    SeatEdge(t.edge, 0, 0, LAY.MORE_W, LAY.ADV_H)
    Kit.Place(t.text, t.btn, 5, 2, LAY.MORE_W - LAY.CARET - 10, LAY.ADV_H - 4)
end

function W.PaintToggle(card)
    local t = card.toggle
    if not t then return end
    local hot = card.open or (t.state and (t.state.hover or t.state.pressed))
    local fill = t.state and t.state.pressed and C.well or C.ink
    t.fill:SetColorTexture(fill[1], fill[2], fill[3], 1)
    PaintEdge(t.edge, hot and C.cyan or C.line, 1)
    t.text:SetText(card.countText or "")
    local top = math.floor((LAY.ADV_H - 3) / 2)
    for i, r in ipairs(t.caret) do
        local n = i - 1
        Kit.Move(r, LAY.MORE_W - LAY.CARET - 5 + n, card.open and top + 3 - n or top + n, LAY.CARET - 2 * n, 1)
    end
end

-- Every open roll sits in ONE box: the box is a frame under the cards, a card has no plate of its own, and a violet seam parts
-- it from the one above. The box's edge goes pink while any of its rolls is about to run out.
local box = _G.CreateFrame("Frame", nil, holder)
if box.SetFrameLevel and holder.GetFrameLevel then box:SetFrameLevel(holder:GetFrameLevel()) end
box:SetSize(1, 1)
box.plate = Kit.Plate(box, LAY.CUT, LAY.W, 200)
W.box = box

function W.PaintBox()
    local low = false
    for _, id in ipairs(order) do low = low or (active[id] ~= nil and active[id].low == true) end
    if low == box.low then return end
    box.low = low
    Kit.PaintPlate(box.plate, C.ink, 0.96, low and C.pink or C.violet, 1, 1)
end
W.PaintBox()

-- Seats every piece of a card that follows the text sizes and is not seated by a paint: on build, and when the look changes.
local function SeatCard(card)
    local frame, icon = card.frame, card.iconBtn
    Kit.Move(card.seam, 6, 0, LAY.W - 12, 1)
    Kit.Move(card.rail, 2, LAY.ICON_Y, 2, LAY.ICON)
    Kit.Place(icon, frame, LAY.ICON_X, LAY.ICON_Y, LAY.ICON, LAY.ICON)
    Kit.Move(card.iconWell, 0, 0, LAY.ICON, LAY.ICON)
    SeatEdge(card.iconEdge, 0, 0, LAY.ICON, LAY.ICON)
    Kit.Place(card.icon, icon, LAY.ICON_IN, LAY.ICON_IN, LAY.ICON - 2 * LAY.ICON_IN, LAY.ICON - 2 * LAY.ICON_IN)
    Kit.Place(card.count, icon, 2, LAY.ICON - LAY.ADV - 2, LAY.ICON - 4, LAY.ADV)
    Kit.Move(card.barTrack, LAY.HEAD_X, LAY.BAR_Y, LAY.W - 2 * LAY.HEAD_X, LAY.BAR_H)
    SeatToggle(card)
    for _, row in ipairs(card.rows) do SeatRow(row) end
end

local function BuildCard(n)
    local frame = _G.CreateFrame("Frame", nil, holder)
    frame:SetSize(1, 1)
    Mouse(frame, true)
    DragHandle(frame)
    local card = { frame = frame, n = n, rows = {} }
    card.seam = Kit.Rect(frame, 6, 0, 1, 1, C.violet, 0.8, "ARTWORK", 3)
    card.rail = Kit.Rect(frame, 2, LAY.ICON_Y, 2, 1, C.gold, 1, "ARTWORK", 2)
    -- the icon: a button for the item tooltip and a modified click (link to chat, dress up)
    local icon = _G.CreateFrame("Button", nil, frame)
    card.iconWell = Kit.Rect(icon, 0, 0, 1, 1, C.well, 1, "BACKGROUND", 3)
    card.iconEdge = Edge(icon, 0, 0, 1, 1, C.gold, 1, "BORDER", 3)
    card.icon = icon:CreateTexture(nil, "ARTWORK")
    if card.icon.SetTexCoord then card.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93) end
    card.count = Text(icon, "small", "COUNT", C.text, "RIGHT")
    icon:SetScript("OnEnter", function(self)
        local tip = _G.GameTooltip
        if type(tip) ~= "table" or not card.rollID then return end
        pcall(tip.SetOwner, tip, self, "ANCHOR_RIGHT")
        if (practice[card.rollID] or not pcall(tip.SetLootRollItem, tip, card.rollID)) and card.item and card.item.link then pcall(tip.SetHyperlink, tip, card.item.link) end
        pcall(tip.Show, tip)
    end)
    icon:SetScript("OnLeave", HideTip)
    icon:SetScript("OnClick", function()
        if card.item and card.item.link and type(_G.HandleModifiedItemClick) == "function" then pcall(_G.HandleModifiedItemClick, card.item.link) end
    end)
    card.iconBtn = icon
    DragHandle(icon)
    card.name = Text(frame, "name", "NAME", C.text)
    card.kind = Text(frame, "small", "KIND", C.muted)
    -- the countdown
    card.clock = Text(frame, "segment", "CLOCK", C.cyan, "RIGHT")
    -- the timer bar
    card.barTrack = Kit.Rect(frame, 0, 0, 1, LAY.BAR_H, C.off, 1, "ARTWORK", 1)
    card.barFill = Kit.Rect(frame, 0, 0, 1, LAY.BAR_H, C.cyan, 1, "ARTWORK", 2)
    card.barHead = Kit.Rect(frame, 0, 0, 3, LAY.BAR_H + 2, C.white, 1, "ARTWORK", 3)
    -- the advice chip (our own mouse frame: the shared tooltip and the spec menu) and the detail
    local chip = _G.CreateFrame("Frame", nil, frame)
    Mouse(chip, true)
    if R.ShowTip then chip:SetScript("OnEnter", R.ShowTip) end
    if R.HideTip then chip:SetScript("OnLeave", R.HideTip); chip:SetScript("OnHide", R.HideTip) end
    if R.SpecMenu then chip:SetScript("OnMouseUp", R.SpecMenu) end
    Kit.Place(chip, frame, 0, 0, 1, 1)
    card.chip = chip
    card.chipFill = Kit.Rect(chip, 0, 0, 1, 1, C.ink, 1, "ARTWORK", 4)
    card.chipEdge = Edge(chip, 0, 0, 1, 1, C.steel, 1, "ARTWORK", 5)
    card.chipText = Text(chip, "small", "ADV", C.text)
    card.detail = Text(frame, "small", "ADV", C.text)
    -- the keys
    card.keys = { need = BuildKey(card, "need"), greed = BuildKey(card, "greed"), mog = BuildKey(card, "mog"), pass = BuildKey(card, "pass") }
    -- the board
    card.toggle = BuildToggle(card)
    for i = 1, LAY.ROWS do card.rows[i] = BuildRow(card, i) end
    card.more = Text(frame, "small", "COUNT", C.muted)
    SeatCard(card)
    card.frame:Hide()
    return card
end

-------------------------------------------------------------------------------
-- Paint
-------------------------------------------------------------------------------

-- One key's look from its state (no state is set here: Kit.Track repaints on Enable and Disable).
function W.PaintKey(card, k)
    local b, pick = k.btn, k.pick
    local can = Kit.IsEnabled(b)
    local picked = card.mine == pick
    local hover = can and k.state and (k.state.hover or k.state.pressed)
    local col = PICK[pick].color
    local on = can or picked
    Kit.PaintPlate(k.plate, hover and C.well or C.ink, on and 1 or 0.6, (hover or picked) and col or (on and C.line or C.steel),
        on and 1 or 0.6, (hover or picked) and 2 or 1)
    if k.art then
        if k.art.SetDesaturated then k.art:SetDesaturated(not on) end
        k.art:SetAlpha(on and 1 or 0.4)
    elseif k.glyph then
        k.glyph.Paint(on and col or C.steel, on and 1 or 0.5)
    end
    k.led:SetShown(on)
    local ring = card.lit == pick and can
    k.ring.host:SetShown(ring and true or false)
    if k.ring.pulse then
        if ring and not Plain(Try(k.ring.pulse.IsPlaying, k.ring.pulse)) then k.ring.pulse:Play()
        elseif not ring then k.ring.pulse:Stop() end
    end
end

-- The three keys the roll shows (greed, or the transmog star in its place), where they sit and whether they can be pressed.
function W.PaintKeys(card)
    local item = card.item or {}
    local mog = item.canMog
    local shown = { "need", mog and "mog" or "greed", "pass" }
    card.lit = card.advice and (card.advice.pick == "need" and "need" or (mog and "mog" or "greed")) or nil
    for _, k in pairs(card.keys) do k.btn:Hide() end
    for i, pick in ipairs(shown) do
        local k = card.keys[pick]
        local b = k.btn
        Kit.Place(b, card.frame, LAY.W - LAY.KEY_R - (4 - i) * LAY.KEY - (3 - i) * LAY.KEY_GAP, LAY.KEY_Y, LAY.KEY, LAY.KEY)
        local can = not card.ended and not card.mine and (pick == "pass" or (pick == "need" and item.canNeed)
            or (pick == "greed" and item.canGreed) or (pick == "mog" and item.canMog))
        if b.SetEnabled then b:SetEnabled(can and true or false) end
        W.PaintKey(card, k)
        b:Show()
    end
end

local function KeysLeft() return LAY.W - LAY.KEY_R - 3 * LAY.KEY - 2 * LAY.KEY_GAP end
local function LineRight() return LAY.W - LAY.KEY_R - LAY.MORE_W - 6 end

function W.PaintAdvice(card)
    local A = FS.LootAdvice
    local try = practice[card.rollID]
    local adv
    if try then adv = A and A.ForLink and A.ForLink(try.link) or nil
    else adv = A and A.For and card.rollID and A.For(card.rollID) or nil end
    card.advice = adv
    card.chip.fsAdvice = adv
    -- once it is decided the line says who won: the board may be shut
    if card.result then
        card.chip:Hide()
        card.detail:SetText(card.result)
        Paint(card.detail, C.gold)
        Kit.Place(card.detail, card.frame, LAY.NAME_X, LAY.ADV_Y + 2, LineRight() - LAY.NAME_X, LAY.ADV_H - 2)
        card.detail:Show()
        return
    end
    Paint(card.detail, C.text)
    if not adv then
        card.chip:Hide(); card.detail:Hide()
        return
    end
    local hue = R.Hue and R.Hue(adv.color) or C.text
    local tw = WidthOf(card.chipText, adv.text)
    Paint(card.chipText, hue)
    local cw = tw + 2 * LAY.ADV_PAD
    Kit.Move(card.chip, LAY.NAME_X, LAY.ADV_Y, cw, LAY.ADV_H)
    Kit.Move(card.chipFill, 0, 0, cw, LAY.ADV_H)
    local fill = R.FILL and R.FILL[adv.color] or C.ink
    card.chipFill:SetColorTexture(fill[1], fill[2], fill[3], 1)
    SeatEdge(card.chipEdge, 0, 0, cw, LAY.ADV_H)
    PaintEdge(card.chipEdge, hue, 0.9)
    Kit.Place(card.chipText, card.chip, LAY.ADV_PAD, 2, tw + 2, LAY.ADV_H - 2)
    card.chip:Show()
    local dx = LAY.NAME_X + cw + 7
    local room = LineRight() - dx
    if adv.detail and room >= 2 * LAY.ADV then
        local text, cut = adv.detail, #adv.detail
        while cut > 1 and WidthOf(card.detail, text) > room do
            cut = cut - 1
            text = adv.detail:sub(1, cut) .. ".."
        end
        Kit.Place(card.detail, card.frame, dx, LAY.ADV_Y + 2, room, LAY.ADV_H - 2)
        card.detail:Show()
    else
        card.detail:Hide()
    end
end

local function TimeColor(left)
    if left <= LAY.CRITICAL then return C.pink end
    if left <= LAY.LOW then return C.amber end
    return C.cyan
end

local function PaintRow(card, row, r)
    local f = row.frame
    if not r then f:Hide() return end
    f:Show()
    local cc = ClassOf(r.class)
    row.name:SetText(string.upper(r.short or r.name or "?"))
    Paint(row.name, cc)
    row.you:SetShown(r.self == true)
    local pick = r.pick or "wait"
    for p, g in pairs(row.glyphs) do g.SetShown(p == pick) end
    for _, d in ipairs(row.dots) do d:SetShown(pick == "wait") end
    local col = PICK[pick].color
    local roll, drop = r.roll, RowDrop()
    row.rolling = (pick == "need" or pick == "greed" or pick == "mog") and roll == nil and not card.ended
    if roll then
        Kit.Move(row.fill, LAY.BAR_X - LAY.HEAD_X, 5 + drop, math.max(1, math.floor(LAY.ROLLBAR_W * math.min(roll, 100) / 100 + 0.5)), 7)
        row.fill:SetColorTexture(col[1], col[2], col[3], 1)
        row.fill:Show()
        row.roll:SetText(tostring(roll))
        Paint(row.roll, col)
    else
        row.fill:Hide()
        row.roll:SetText("")
    end
    for _, c in ipairs(row.cells) do
        c:SetColorTexture(col[1], col[2], col[3], 0.35)
        c:SetShown(row.rolling)
    end
    -- the verdict: a need on gear the class can never use
    local bad = pick == "need" and not r.self and CantUse(card.item, r.class)
    local text = bad and "CAN'T USE" or nil
    row.bad = bad
    row.chip:SetShown(bad)
    for _, e in ipairs(row.chipEdge) do e:SetShown(bad) end
    row.chipText:SetShown(bad)
    if bad then
        local tw, x, h = WidthOf(row.chipText, text), LAY.CHIP_X - LAY.HEAD_X, LAY.KIND + 4
        local y = math.floor((LAY.RH - 3 - h) / 2)
        Kit.Move(row.chip, x, y, tw + 10, h)
        SeatEdge(row.chipEdge, x, y, tw + 10, h)
        Kit.Place(row.chipText, row.frame, x + 5, y + 1, tw + 2, h - 1)
    end
    local won = r.won == true
    row.won = won
    row.tint:SetShown(won)
    row.sweep:SetShown(won)
    local cx = LAY.W - 2 * LAY.HEAD_X - LAY.CROWN_R
    for _, px in ipairs(row.crown) do
        px.tex:SetShown(won)
        Kit.Move(px.tex, cx - 11 + px.x, 4 + drop + px.y, px.w, 1)
    end
end

function W.PaintBoard(card)
    local rows, raid
    if card.drop then
        rows = RowsOfDrop(card.drop)
        local try = practice[card.rollID]
        if try then raid = try.raid else raid = Plain(Try(_G.IsInRaid)) == true end
    else
        rows, raid = Roster()
    end
    W.ShortNames(rows)
    local picked, result = 0, nil
    for _, r in ipairs(rows) do
        if r.pick ~= "wait" then picked = picked + 1 end
        if r.won then
            result = (r.self and "YOU WON" or "WON BY " .. string.upper(r.name)) .. (r.roll and "  " .. r.roll or "")
        end
    end
    if not result and card.drop and Plain(card.drop.allPassed) == true then result = "EVERYONE PASSED" end
    card.countText = picked .. "/" .. #rows
    if result ~= card.result then
        card.result = result
        W.PaintAdvice(card)
    end
    W.PaintToggle(card)
    local shown, more = W.BoardRows(rows, raid)
    card.shownRows, card.moreText = shown, more
    card.kind:SetShown(card.open == true)
    for i, row in ipairs(card.rows) do
        PaintRow(card, row, shown[i])
        if not card.open then row.frame:Hide() end
        Kit.Place(row.frame, card.frame, LAY.HEAD_X, LAY.BOARD_Y + (i - 1) * LAY.RH, LAY.W - 2 * LAY.HEAD_X, LAY.RH - 2)
    end
    local n = math.min(#shown, LAY.ROWS)
    if more and card.open then
        card.more:SetText(more)
        Kit.Place(card.more, card.frame, LAY.PNAME_X, LAY.BOARD_Y + n * LAY.RH, LAY.W - LAY.PNAME_X - LAY.HEAD_X, LAY.MORE_H - 2)
        card.more:Show()
    else
        card.more:Hide()
    end
    card.h = not card.open and LAY.CLOSED_H or LAY.BOARD_Y + n * LAY.RH + (more and LAY.MORE_H or 0) + LAY.FOOT
end

-- A boss drop's roll runs for minutes: its countdown reads 4:59 and has the room for it.
local function LongRoll(card) return (card.total or 0) >= 100 end

local function ClockText(card, left)
    local s = math.ceil(left)
    if LongRoll(card) and s >= 60 then return string.format("%d:%02d", math.floor(s / 60), s % 60) end
    return string.format("%02d", s)
end

function W.PaintHead(card)
    local item = card.item or {}
    if card.icon.SetTexture then card.icon:SetTexture(item.texture) end
    local qc = L.Q[item.quality or 1] or C.text
    card.name:SetText(item.name or "")
    Paint(card.name, qc)
    PaintEdge(card.iconEdge, qc, 1)
    card.rail:SetColorTexture(qc[1], qc[2], qc[3], 1)
    card.kind:SetText(KindOf(item))
    card.count:SetText(type(item.count) == "number" and item.count > 1 and tostring(item.count) or "")
    local clockW = LongRoll(card) and LAY.CLOCK_WIDE or LAY.CLOCK_W
    local clockX = KeysLeft() - 6 - clockW
    Kit.Place(card.clock, card.frame, clockX, LAY.CLOCK_Y, clockW, LAY.CLOCK_H)
    Kit.Place(card.name, card.frame, LAY.NAME_X, LAY.NAME_Y, clockX - LAY.NAME_X - 4, LAY.NAME_H)
    Kit.Place(card.kind, card.frame, LAY.HEAD_X + 2, LAY.KIND_Y, LAY.W - 2 * LAY.HEAD_X, LAY.KIND + 2)
end

-- The ticking parts: the countdown, the timer bar, the flicker of the rollers' bars, the winner's sweep. Our own textures only.
function W.Tick(card, now)
    local left = 0
    if not card.ended then
        local try = practice[card.rollID]
        local ms
        if try then ms = (try.ends - now) * 1000 else ms = Plain(Try(_G.GetLootRollTimeLeft, card.rollID)) end
        if type(ms) == "number" then left = math.max(0, ms / 1000) end
    end
    local total = card.total and card.total > 0 and card.total or 60
    local frac = card.ended and 0 or math.min(1, left / total)
    local col = TimeColor(left)
    card.clock:SetText(card.ended and "--" or ClockText(card, left))
    Paint(card.clock, card.ended and C.muted or col)
    local hw = LAY.W - 2 * LAY.HEAD_X
    local w = math.floor(hw * frac + 0.5)
    Kit.Move(card.barFill, LAY.HEAD_X, LAY.BAR_Y, math.max(1, w), LAY.BAR_H)
    card.barFill:SetColorTexture(col[1], col[2], col[3], 1)
    card.barFill:SetShown(w > 0)
    Kit.Move(card.barHead, LAY.HEAD_X + math.max(0, w - 2), LAY.BAR_Y - 1, 3, LAY.BAR_H + 2)
    card.barHead:SetShown(w > 0)
    local low = not card.ended and left <= LAY.CRITICAL
    if low ~= card.low then
        card.low = low
        W.PaintBox()
    end
    local beat = math.floor(now * 8)
    for _, row in ipairs(card.rows) do
        if row.rolling then
            for c, cell in ipairs(row.cells) do cell:SetAlpha(((c + beat) % 3 == 0) and 1 or 0.35) end
        end
        if row.won then
            local span = LAY.W - 2 * LAY.HEAD_X + 60
            Kit.Move(row.sweep, math.floor((now * 160) % span) - 60, 0, 60, LAY.RH - 2)
        end
    end
end

-------------------------------------------------------------------------------
-- The stack
-------------------------------------------------------------------------------

function W.Layout()
    -- the last card closed under the mouse: no drag stop will come
    if dragging and #order == 0 then dragging = false holder:StopMovingOrSizing() end
    Anchor()
    local u = Kit.U(holder, 1)
    local down = GrowsDown()
    local y = down and HANDLE_H or 0
    local start = y
    for i, id in ipairs(order) do
        local card = active[id]
        if card then
            card.frame:ClearAllPoints()
            local h = card.h or 200
            card.frame:SetPoint("BOTTOM", holder, "BOTTOM", 0, (down and y - h or y) * u)
            card.frame:SetSize(LAY.W * u, h * u)
            y = down and y - h or y + h
            -- the seam is a card's top line: every card but the one at the top of the box has it
            card.seam:SetShown(i ~= (down and 1 or #order))
        end
    end
    box:ClearAllPoints()
    box:SetPoint("BOTTOM", holder, "BOTTOM", 0, math.min(start, y) * u)
    box:SetSize(LAY.W * u, math.max(1, math.abs(y - start)) * u)
    W.PaintBox()
    holder:SetShown(#order > 0)
end

local function FreeCard()
    for _, card in ipairs(cards) do if not card.rollID then return card end end
    if #cards < LAY.CARDS then
        local card = BuildCard(#cards + 1)
        cards[#cards + 1] = card
        return card
    end
    return nil
end

local function Repaint(card)
    W.PaintHead(card)
    W.PaintAdvice(card)
    W.PaintKeys(card)
    W.PaintBoard(card)
    W.Tick(card, Kit.Now())
end

-- With every card in use a new roll takes the one that needs the player least: a practice one, a decided one, one that is over,
-- one already rolled on. None of those, and it waits for a card.
local function Spare()
    local best, rank
    for i, id in ipairs(order) do
        local c = active[id]
        local r = practice[id] and 1 or c.decided and 2 or c.ended and 3 or c.mine and 4 or nil
        if r and (not rank or r < rank) then best, rank = id, r end
    end
    return best
end

local waiting = {}     -- { id, ms, at }: rolls with no card yet, oldest first
W.waiting = waiting

local function Forget(rollID)
    for i = #waiting, 1, -1 do if waiting[i].id == rollID then table.remove(waiting, i) end end
end

function W.Admit()
    while waiting[1] do
        local w = waiting[1]
        local left = Plain(Try(_G.GetLootRollTimeLeft, w.id))
        if type(left) == "number" and left <= 0 then
            table.remove(waiting, 1)
        elseif #order < LAY.CARDS or Spare() then
            table.remove(waiting, 1)
            W.Open(w.id, w.ms, w.at)
        else
            return
        end
    end
end

function W.Open(rollID, ms, since)
    rollID = Plain(rollID)
    if type(rollID) ~= "number" or active[rollID] then return end
    Forget(rollID)
    local card = FreeCard()
    if not card and rollID > 0 then
        local id = Spare()
        if id then W.Drain(id) card = FreeCard() end
        if not card then waiting[#waiting + 1] = { id = rollID, ms = Plain(ms), at = Kit.Now() } end
    end
    if not card then return end
    card.rollID = rollID
    card.total = type(Plain(ms)) == "number" and Plain(ms) / 1000 or nil
    card.openedAt = since or Kit.Now()
    card.item = ItemOf(rollID) or {}
    card.mine, card.ended, card.endedAt, card.drop, card.low = nil, nil, nil, nil, nil
    card.dropKey, card.decided, card.open, card.result, card.twin = nil, nil, nil, nil, nil
    active[rollID] = card
    order[#order + 1] = rollID
    Repaint(card)
    card.frame:Show()
    W.Layout()
end

-- Takes a card off its roll.
function W.Drain(rollID)
    local card = active[rollID]
    if not card then return end
    active[rollID], practice[rollID] = nil, nil
    for i, id in ipairs(order) do if id == rollID then table.remove(order, i) break end end
    card.rollID, card.drop, card.item = nil, nil, nil
    card.frame:Hide()
    -- the card being dragged went: no drag stop will come
    if dragging and #order > 0 and W.dragBy and Plain(Try(W.dragBy.IsVisible, W.dragBy)) == false then StopDrag() end
    W.Layout()
end

function W.Close(rollID)
    W.Drain(rollID)
    W.Admit()
end

-- The roll is over for this client (all picked, or time ran out): the keys go dark, the card waits for the winner.
function W.End(rollID)
    rollID = Plain(rollID)
    if rollID == nil then return end
    Forget(rollID)
    rolled[rollID] = nil
    local card = active[rollID]
    if not card or card.ended then return end
    card.ended = true
    card.endedAt = Kit.Now()
    W.PaintKeys(card)
    if card.drop then W.TakeDrop(card, card.drop) else W.PaintBoard(card) W.Layout() end
    W.Admit()
end

-- A history update: the drop is matched to an open card by its item link (the first open card for that link not yet matched).
function W.Drop(encounterID, lootListID)
    local lh = _G.C_LootHistory
    if not (lh and lh.GetSortedInfoForDrop) then return end
    local ok, drop = pcall(lh.GetSortedInfoForDrop, encounterID, lootListID)
    if not ok or type(drop) ~= "table" then return end
    local link = Plain(drop.itemHyperlink)
    local key = tostring(encounterID) .. ":" .. tostring(lootListID)
    local target
    for _, id in ipairs(order) do
        local card = active[id]
        if card.dropKey == key then target = card break end
    end
    if not target and type(link) == "string" then
        for _, id in ipairs(order) do
            local card = active[id]
            if not card.dropKey and card.item and card.item.link == link then target = card break end
        end
    end
    if not target then return end
    if not target.dropKey then
        -- two of the same item: which roll this drop is cannot be told, so it must not shut the keys of one still open
        local same = 0
        for _, id in ipairs(order) do
            local card = active[id]
            if card.item and card.item.link == link and not card.ended then same = same + 1 end
        end
        target.twin = same > 1
    end
    target.dropKey = key
    W.TakeDrop(target, drop)
end

-- A drop's rows onto its card; a winner (or everyone passing) ends the roll.
function W.TakeDrop(target, drop)
    target.drop = drop
    if (Plain(drop.winner) ~= nil or Plain(drop.allPassed) == true) and (target.ended or not target.twin) then
        target.decided = target.decided or Kit.Now()
        if not target.ended then target.ended, target.endedAt = true, Kit.Now() end
        W.PaintKeys(target)
    end
    W.PaintBoard(target)
    W.Tick(target, Kit.Now())
    W.Layout()
end

local function Sweep(now)
    if next(practice) then W.PracticeTick(now) end
    for _, id in ipairs({ unpack(order) }) do
        local card = active[id]
        if card then
            -- up until the winner is known (then LINGER more); with no winner from the history, until the roll's time is over
            local over = (card.openedAt or now) + ((card.total and card.total > 0) and card.total or 60) + LAY.ORPHAN
            local done = (card.decided and now - card.decided >= LAY.LINGER) or (card.ended and not card.decided and now >= over)
            if card.twin and not card.ended and now >= over then W.End(id) end
            if done then W.Close(id) else W.Tick(card, now) end
        end
    end
end

holder:SetScript("OnUpdate", function() Sweep(Kit.Now()) end)

-- A changed font, size or pixel scale: the sizes are worked out again and every card built so far is seated and painted anew.
function W.ApplyLook()
    Measure()
    ApplyFaces()
    for _, card in ipairs(cards) do SeatCard(card) end
    for _, id in ipairs(order) do Repaint(active[id]) end
    W.Layout()
end
Kit.OnReseat(W.ApplyLook)

function W.RepaintAll()
    for _, id in ipairs(order) do
        local card = active[id]
        -- the client forgets a roll once it is decided and answers with no name: the card keeps what it knew until it closes
        local item = ItemOf(id)
        if item and item.name then card.item = item end
        Repaint(card)
    end
    W.Layout()
end

-------------------------------------------------------------------------------
-- The layout editor
-------------------------------------------------------------------------------
-- One piece, "Loot rolls": the handle is the size of a party's card and is there whether or not a roll is up.

local Seat = {}
W.Seat = Seat
function Seat.Ready() return W.started == true end
function Seat.Rect()
    local ui = _G.UIParent
    local width = Plain(Try(ui.GetWidth, ui))
    if type(width) ~= "number" then return nil end
    local u = Kit.U(holder, 1)
    local x, y = SeatPos()
    local w, h = LAY.W * u, HANDLE_H * u
    return width / 2 + x - w / 2, y + h, w, h
end
function Seat.Offsets()
    local left, top, w = Seat.Rect()
    if not left then return nil end
    return left + w - _G.UIParent:GetWidth(), top - _G.UIParent:GetHeight()
end
function Seat.Move(x, y)
    local ui = _G.UIParent
    local _, _, w, h = Seat.Rect()
    if not w then return false, "no screen size" end
    Config.Set(KEY_SX, x + ui:GetWidth() / 2 - w / 2)
    Config.Set(KEY_SY, y + ui:GetHeight() - h)
    W.Layout()
    return true
end
function Seat.Reset()
    Config.Set(KEY_SX, nil)
    Config.Set(KEY_SY, nil)
    W.Layout()
    return true
end

-- Core/LayoutEdit.lua loads after this file, so the piece registers once the addon has loaded.
function W.RegisterPiece()
    local LE = FS.LayoutEdit
    if W.registered or not (LE and LE.RegisterPiece) then return end
    W.registered = true
    LE.RegisterPiece({ id = "lootrolls", label = "Loot rolls", provider = Seat, page = "loot", tab = "rolls", row = W.SETTING.key,
        hiddenWhen = function() return not W.started end })
end

-------------------------------------------------------------------------------
-- Practice rolls
-------------------------------------------------------------------------------
-- /fsroll: one card; /fsroll 3: that many (up to four); /fsroll raid: a raid's board; /fsroll [item link]: that item instead of
-- one you wear; /fsroll off: closes them. The cards, keys, board and closing are the real ones. The rollers are made up, the
-- item is not up for grabs, and a click sends nothing to the game. Their ids are negative, so they never meet a real roll's.

local TIME, WAIT = 30, 1.5
local CAST = { { "Gruk", "WARRIOR", "need" }, { "Mira", "PRIEST", "greed" }, { "Tolwin", "HUNTER", "need" }, { "Vexa", "MAGE", "pass" } }
local CLASSES = { "WARRIOR", "PRIEST", "HUNTER", "MAGE", "ROGUE", "DRUID", "WARLOCK", "SHAMAN", "PALADIN" }
local CODE = { need = STATE.NeedMainSpec or 0, greed = STATE.Greed or 3, wait = STATE.NoRoll or 4, pass = STATE.Pass or 5 }
local nextID = 0

local function Say(text) if type(_G.print) == "function" then _G.print("|cff22e0ffSTUwave|r: " .. text) end end

-- Links of what the player wears (always known to the client), shirt and tabard left out.
local function Worn()
    local out = {}
    for slot = 1, 18 do
        if slot ~= 4 then
            local link = Plain(Try(_G.GetInventoryItemLink, "player", slot))
            if type(link) == "string" then out[#out + 1] = link end
        end
    end
    return out
end

local function Cast(raid)
    local rows = {}
    for i, c in ipairs(CAST) do rows[i] = { name = c[1], class = c[2], pick = c[3], at = 1.5 + i * 2 } end
    if raid then
        for i = 1, 20 do
            rows[#rows + 1] = { name = "Raider" .. i, class = CLASSES[(i - 1) % #CLASSES + 1], at = 1 + i * 0.5,
                pick = i % 5 == 0 and "need" or i % 3 == 0 and "greed" or "pass" }
        end
    end
    return rows
end

-- Moves every practice roll on: each roller picks at their time, and once all have (you too, or time ran out, which passes for
-- you) the dice land and the best need, else the best greed, wins.
function W.PracticeTick(now)
    for id, try in pairs(practice) do
        local card = active[id]
        if card and not card.decided then
            local t = now - try.start
            if not try.pick and now >= try.ends then try.pick = "pass" end
            local picked = try.pick and 1 or 0
            for _, r in ipairs(try.rows) do if t >= r.at then picked = picked + 1 end end
            local all = picked == #try.rows + 1
            if all and not try.full then try.full = now end
            local land = try.full and now - try.full >= WAIT
            local mark = picked .. ":" .. tostring(try.pick) .. ":" .. tostring(land)
            if mark ~= try.mark then
                try.mark = mark
                local infos = { { playerName = Plain(Try(_G.UnitName, "player")) or "You", playerClass = try.class, isSelf = true,
                    pick = try.pick or "wait" } }
                for _, r in ipairs(try.rows) do
                    infos[#infos + 1] = { playerName = r.name, playerClass = r.class, isSelf = false, pick = t >= r.at and r.pick or "wait" }
                end
                local best
                for _, i in ipairs(infos) do
                    i.state = CODE[i.pick]
                    if land and (i.pick == "need" or i.pick == "greed") then
                        i.roll = math.random(1, 100)
                        if not best or (i.pick == "need" and best.pick == "greed") or (i.pick == best.pick and i.roll > best.roll) then best = i end
                    end
                end
                if best then best.isWinner = true end
                W.TakeDrop(card, { rollInfos = infos, winner = best, allPassed = land and not best or false })
            end
        end
    end
end

function W.Practice(count, raid, link)
    if not W.started then return false end
    local links = link and { link } or Worn()
    if #links == 0 then return false, true end
    local _, class = Try(_G.UnitClass, "player")
    local now, opened = Kit.Now(), 0
    local from = math.random(1, #links)
    for i = 1, math.max(1, math.min(LAY.CARDS, count or 1)) do
        nextID = nextID - 1
        practice[nextID] = { link = links[(from + i - 2) % #links + 1], raid = raid == true, start = now, ends = now + TIME,
            class = Plain(class), rows = Cast(raid) }
        W.Open(nextID, TIME * 1000)
        if active[nextID] then opened = opened + 1 else practice[nextID] = nil end
    end
    W.PracticeTick(now)
    return opened > 0
end

_G.SLASH_FSROLL1 = "/fsroll"
if type(_G.SlashCmdList) == "table" then
    _G.SlashCmdList.FSROLL = function(msg)
        msg = type(msg) == "string" and msg or ""
        local link = msg:match("|c.-|h|r") or msg:match("|H.-|h.-|h")
        local rest = link and "" or msg:lower()
        if rest:find("off") then
            for _, id in ipairs({ unpack(order) }) do if practice[id] then W.Close(id) end end
            return
        end
        local ok, bare = W.Practice(tonumber(rest:match("%d+")), rest:find("raid") ~= nil, link)
        if ok then Say("practice roll. Nothing is sent to the game. /fsroll off closes it.")
        elseif bare then Say("wear an item first, or link one: /fsroll [item]")
        elseif not W.started then Say("the roll cards are off. Turn them on in /fsconfig, Loot, then reload.")
        else Say("no free card. /fsroll off closes the practice ones.") end
    end
end

-------------------------------------------------------------------------------
-- Events
-------------------------------------------------------------------------------

local events = _G.CreateFrame("Frame")
W.events = events

function W.OnEvent(_, event, a, b)
    if event == "START_LOOT_ROLL" then W.Open(a, b)
    elseif event == "CANCEL_LOOT_ROLL" then W.End(a)
    elseif event == "CONFIRM_LOOT_ROLL" then W.Unpick(a)
    elseif event == "CANCEL_ALL_LOOT_ROLLS" then
        for i = #waiting, 1, -1 do waiting[i] = nil end
        for _, id in ipairs({ unpack(order) }) do W.End(id) end
    elseif event == "LOOT_HISTORY_UPDATE_DROP" then W.Drop(a, b)
    elseif event == "PLAYER_ENTERING_WORLD" then
        W.RegisterPiece()
        -- rolls already open (a reload mid roll): their full time is not known, the time left stands in
        local ids = Plain(Try(_G.GetActiveLootRollIDs))
        if type(ids) == "table" then
            for _, id in ipairs(ids) do
                if not rolled[Plain(id) or 0] then W.Open(id, Plain(Try(_G.GetLootRollTimeLeft, id))) end
            end
        end
    else
        Kit.Later(W.RepaintAll)
    end
end

function W.Start()
    if W.started or not W.Enabled() then return end
    W.started = true
    W.ApplyLook()
    for i = 1, LAY.CARDS do
        local f = _G["GroupLootFrame" .. i]
        if type(f) == "table" then W.HoldStock(f) end
    end
    events:SetScript("OnEvent", W.OnEvent)
    for _, ev in ipairs({ "START_LOOT_ROLL", "CONFIRM_LOOT_ROLL", "CANCEL_LOOT_ROLL", "CANCEL_ALL_LOOT_ROLLS", "LOOT_HISTORY_UPDATE_DROP",
        "PLAYER_ENTERING_WORLD", "GROUP_ROSTER_UPDATE", "BAG_UPDATE_DELAYED", "PLAYER_EQUIPMENT_CHANGED", "GET_ITEM_INFO_RECEIVED",
        "PLAYER_TALENT_UPDATE", "ACTIVE_TALENT_GROUP_CHANGED", "CHARACTER_POINTS_CHANGED" }) do
        pcall(events.RegisterEvent, events, ev)
    end
    if type(_G.hooksecurefunc) == "function" and type(_G.ConfirmLootRoll) == "function" then
        _G.hooksecurefunc("ConfirmLootRoll", W.Confirmed)
    end
    W.RegisterPiece()
    if Config and Config.OnChange then
        Config.OnChange(KEY_SX, W.Layout)
        Config.OnChange(KEY_SY, W.Layout)
        for _, def in pairs(W.LOOK) do Config.OnChange(def.key, W.ApplyLook) end
    end
    local A = FS.LootAdvice
    if Config and Config.OnChange and A then
        if A.SETTING then Config.OnChange(A.SETTING.key, W.RepaintAll) end
        if A.SPEC_SETTING then Config.OnChange(A.SPEC_SETTING.key, W.RepaintAll) end
    end
end

-- With the Loot module (m.loot): its switch off, nothing here starts and the stock toasts are left as the game has them.
local MS = FS.ModuleSwitch
if MS and MS.WhenOn then MS.WhenOn("m.loot", W.Start) else W.Start() end
