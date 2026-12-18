-- Forever STUwave: Data Bar
-- Custom full-width bar pinned to the very bottom of the screen: at-a-glance
-- time/gold/rested/FPS/latency/durability/free-bag-slot readouts. Nearly
-- everything here is plain global API (no unit tokens, no secret values), so
-- it is built CUSTOM with the shared Theme panel chrome rather than skinning
-- a Blizzard frame. Non-secure throughout; no SecureUnitButtonTemplate, no
-- protected attributes, so building it needs no InCombatLockdown defer --
-- matches CastBars.lua's reasoning for the same omission. RESIZING it does: the XP
-- bar is anchored to this bar and the control deck chassis to the XP bar, and the
-- deck's bag slots are secure buttons, so this bar is RESTRICTED in combat (see
-- Rescale below). Hovering the TIME segment shows a GameTooltip with the local and the realm time; hovering DUR
-- lists each equipped piece's durability. A click on DUR, TIME, GOLD and REP opens the matching window (see
-- OpenWindow); a click on BAGS is delegated to the stock backpack button through a secure overlay (see BindSecureClick).
-- PROF draws an icon and the skill number for each profession, and a click on an icon opens that profession (see PROF).
-- LVL shows how far the next level is from the XP of recent kills, as a row of skulls or a counter (see ETA; the figures
-- are FS.DataBarEta, LevelEta.lua).
--
-- Which segments show, in what order and under what title are settings (databar.order, databar.seg.<key>,
-- databar.title.<seg>), read at layout time and re-laid out live when one changes. Every available segment is built
-- once at login; a hidden one is only hidden and parked, and stops updating. FS.DataBarSegments is what the /fsconfig
-- Data bar page calls (the order, the switches, the titles, the model of rows to draw).

local addonName, FS = ...
local Bind = (FS.Theme and FS.Theme.Bind) or function(t) return t end

-------------------------------------------------------------------------------
-- Theme (shared chrome + palette; see Theme.lua for signatures)
-------------------------------------------------------------------------------

local ApplyFontGeneric = FS.Theme.ApplyFontGeneric
local ApplyMono = FS.Theme.ApplyMono
local AddRoundedFill = FS.Theme.AddRoundedFill
local AddGradientBorder = FS.Theme.AddGradientBorder
local COLOR_TEXT_WHITE = FS.Theme.COLOR_TEXT_WHITE
local COLOR_BG = FS.Theme.COLOR_BG
local COLOR_POWER = FS.ControlKit and FS.ControlKit.HOT or FS.Theme.COLOR_POWER -- cyan; doubles as the segment divider/border/label tint (the iron themes' own accent: the bars keep the mana blue)
local FONT_ORBITRON = FS.Theme.FONT_ORBITRON

local function ApplyOrbitron(fontString, size, color)
    ApplyFontGeneric(fontString, FONT_ORBITRON, size, color)
end

-------------------------------------------------------------------------------
-- Layout constants
-------------------------------------------------------------------------------

local BAR_HEIGHT = 20 -- mock: full-ui-layout.html databar h:20
-- The slot width is derived from the segments shown at layout time, never typed: it was once a literal 7 and adding
-- the two perf segments silently pushed DUR and BAGS off the right edge of the screen.
-- Existing shipped asset (Chat.lua declares the same path for its termbar
-- status dots): a radial soft-glow disc, ADD blend, white with a cosine
-- falloff -- tinted here per currency.
local GLOW_ROUND_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\glow_round.tga"

-- Built once by Init (every available segment, shown or not); resized/repositioned in place by LayoutSegments on
-- every rescale or settings change rather than recreated. `segments` is in SEGMENT_DEFS order, `segmentByKey` finds one.
local segments = {}
local segmentByKey = {}
local DIVIDER_WIDTH = 1
local PAD_X = 8
local LABEL_GAP = 6
local REFRESH_THROTTLE = 1.0 -- seconds; every-frame updates are wasted work for these values

-- STATUS segment: the optional ForeverStatusStrip dev strip (a small state lattice) drawn INSIDE
-- this bar. Coupling is by global frame name only, in both directions, and neither addon needs
-- the other: this file builds the slot `ForeverSTUwaveDataBarStatus` (and `FS.dataBar.linkSlot`)
-- but shows it only while `_G.ForeverStatusStripFrame` exists and is shown;
-- ForeverStatusStrip.lua anchors itself to the slot's recess when it finds it. The lattice is a
-- fixed number of PHYSICAL pixels (it is read off the screen as pixels), so the slot width is
-- converted into bar units at runtime from the bar's effective scale;
-- nothing here assumes a scale of 1.
local UI_REFERENCE_HEIGHT = 768 -- effective scale 1.0 spans 768 units of physical screen height
local LINK_FOOTPRINT_W = 228    -- fallback when the strip frame does not publish `footprint`
local LINK_FOOTPRINT_H = 18     -- ((23 - 1) * 10 + 8 by (2 - 1) * 10 + 8, ForeverStatusStrip Layout.lua)
local LINK_RECESS_PAD_PX = 4    -- the recess frame is 4 px wider than the cells each side
local LINK_END_PAD_PX = 4       -- the recess to the slot's right edge, before TIME's own divider
local LINK_LABEL_FALLBACK_W = 32

-------------------------------------------------------------------------------
-- Feature detection (module scope, checked once)
-------------------------------------------------------------------------------

local HAS_GET_GAME_TIME = type(GetGameTime) == "function"
local HAS_DATE = type(date) == "function"
local HAS_GET_MONEY = type(GetMoney) == "function"

-- UnitXPMax is a plain, callable, non-secret function on this client (XPBar.lua
-- renders live progress from UnitXP/UnitXPMax; see its header), so the rested
-- segment is computed as GetXPExhaustion over UnitXPMax and only
-- GetXPExhaustion needs a feature gate here.
local HAS_XP_EXHAUSTION = type(GetXPExhaustion) == "function"
local HAS_GET_FRAMERATE = type(GetFramerate) == "function"
local HAS_GET_NET_STATS = type(GetNetStats) == "function"
local HAS_DURABILITY = type(GetInventoryItemDurability) == "function"
-- C_Reputation.GetWatchedFactionData is what the 16001 dump has (the old GetWatchedFactionInfo is not in it).
local HAS_REPUTATION = type(C_Reputation) == "table" and type(C_Reputation.GetWatchedFactionData) == "function"
-- GetProfessions / GetProfessionInfo answer on Forever (CharacterExport.lua reads them; live 2026-11-10); the old
-- skill line list (GetNumSkillLines) is not in the dump.
local HAS_PROFESSIONS = type(GetProfessions) == "function" and type(GetProfessionInfo) == "function"

-- C_Container.GetContainerNumFreeSlots replaced the global GetContainerNumFreeSlots
-- on modern clients; feature-detect both and pick whichever exists once, rather
-- than branching on every tick.
local GetFreeSlotsForBag
if type(C_Container) == "table" and type(C_Container.GetContainerNumFreeSlots) == "function" then
    GetFreeSlotsForBag = C_Container.GetContainerNumFreeSlots
elseif type(GetContainerNumFreeSlots) == "function" then
    GetFreeSlotsForBag = GetContainerNumFreeSlots
end

local BAG_IDS = { 0, 1, 2, 3, 4 }

-------------------------------------------------------------------------------
-- Segment update functions
-- Each takes the segment table (frame/labelText/valueText) and either sets
-- valueText or throws; TryUpdate (below) pcalls these and hides the segment
-- on failure, so a client-specific API gap only omits that one readout.
-------------------------------------------------------------------------------

-- LOCAL time, on the player's call -- "can we make it my local time. Not server
-- time?".
--
-- The two are different functions, and the naming is the trap: GetGameTime()
-- returns the REALM's clock, not the machine's, so the obvious-looking call is
-- the wrong one. Lua's date() reads the operating system.
--
-- GetGameTime is kept as a fallback for a client without date(), which is
-- theoretical here but costs one line, and it is what the tooltip's Realm line
-- reads (the bar itself shows local time only).
-- 12-hour, on the player's call ("can you make it non-military time"). There is
-- no 24-hour switch or CVar behind it: both clocks below are 12-hour, always.
--
-- The hour is run back through tonumber to drop %I's leading zero -- "1:05 AM"
-- rather than "01:05 AM" -- since a padded 12-hour clock reads like the
-- 24-hour one it is meant to replace.

-- GetGameTime answers plain numbers; anything else (or a secret) reads as no time.
local function IsPlainNumber(v)
    return type(v) == "number" and not (FS.IsSecret and FS.IsSecret(v))
end

-- The realm's clock as 12-hour text ("4:12 PM"), nil when the client gives none. GetGameTime is 24-hour, so the
-- hour is converted by hand.
local function RealmTimeText()
    if not HAS_GET_GAME_TIME then return nil end
    local hour, minute = GetGameTime()
    if not (IsPlainNumber(hour) and IsPlainNumber(minute)) then return nil end
    local suffix = hour >= 12 and "PM" or "AM"
    local display = hour % 12
    if display == 0 then display = 12 end
    return ("%d:%02d %s"):format(display, minute, suffix)
end

-- The machine's clock as 12-hour text ("3:12 PM"): what the TIME segment shows. Without date() it is the realm's.
local function LocalTimeText()
    if HAS_DATE then
        return ("%d:%s %s"):format(tonumber(date("%I")) or 12, date("%M"), date("%p"))
    end
    return RealmTimeText()
end

-- Hover on the TIME segment: the local time (the text the bar shows) and the realm's, in GameTooltip like the action
-- bar tabs, at the mouse (ANCHOR_CURSOR, the player's call: the bar is low and the tooltip seat is far from it). Both
-- times are 12-hour, as on the bar. A refresh (the bar's tick while the mouse stays on the segment) rewrites the lines
-- only when a minute rolled over, and never takes a tooltip another frame owns.
local TIP_MUTED = Bind({ 0.60, 0.56, 0.72 }, "COLOR_MUTED")

local function TipOwnedBy(segment)
    local tip = GameTooltip
    if not tip then return false end
    if type(tip.IsOwned) == "function" then return tip:IsOwned(segment.frame) and true or false end
    if type(tip.GetOwner) == "function" then return tip:GetOwner() == segment.frame end
    return false
end

-- Click to open. DUR, TIME, GOLD and REP call a Blizzard toggle (def.open) from an ordinary click handler, under
-- pcall and only out of combat: those toggles show UI panels, which this addon has no business doing mid-fight. In
-- combat the click does nothing and the segment's tooltip says "Opens after combat." (OpenWindow, CombatNote). BAGS is
-- not here: bag windows must not be opened by addon code (BagBar.lua), so its click is secure (BindSecureClick). PROF's
-- icons open the professions book the same way (def.open) where the profession has no window of its own.
-- A segment is clickable only while its toggle exists on this client; the config row's click sentence follows suit.
local function IsClickable(def)
    if def.secureClick then return type(_G[def.secureClick]) == "table" end
    if not def.open then return false end
    return def.canOpen == nil or def.canOpen() and true or false
end

local function OpenWindow(segment)
    local def = segment.def
    if not (def and def.open and IsClickable(def)) then return false end
    if InCombatLockdown() then return false end
    return pcall(def.open) and true or false
end

-- A tooltip's last line while the click would do nothing, and the bit of its signature that redraws it when combat
-- starts or ends under the mouse.
local function InCombatClickBlocked(segment)
    return segment.def and segment.def.open and IsClickable(segment.def) and InCombatLockdown() and true or false
end

local function CombatSig(segment)
    return InCombatClickBlocked(segment) and "|combat" or ""
end

local function CombatNote(segment, tip)
    if InCombatClickBlocked(segment) and type(tip.AddLine) == "function" then
        tip:AddLine("Opens after combat.", TIP_MUTED[1], TIP_MUTED[2], TIP_MUTED[3])
    end
end

local function ToggleCharacterTab(tab)
    return function() ToggleCharacter(tab) end
end

local function HasGlobalFunction(name)
    return function() return type(_G[name]) == "function" end
end

local function ShowTimeTooltip(segment, refresh)
    local tip = GameTooltip
    if not tip then return end
    local localText, realmText = LocalTimeText() or "--", RealmTimeText() or "--"
    local sig = localText .. "|" .. realmText .. CombatSig(segment)
    if refresh then
        if segment.tipSig == sig then return end
    else
        tip:SetOwner(segment.frame, "ANCHOR_CURSOR")
    end
    segment.tipSig = sig
    if refresh and type(tip.ClearLines) == "function" then tip:ClearLines() end
    tip:SetText("Time", COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3])
    tip:AddDoubleLine("Local", localText, TIP_MUTED[1], TIP_MUTED[2], TIP_MUTED[3],
        COLOR_TEXT_WHITE[1], COLOR_TEXT_WHITE[2], COLOR_TEXT_WHITE[3])
    tip:AddDoubleLine("Realm", realmText, TIP_MUTED[1], TIP_MUTED[2], TIP_MUTED[3],
        COLOR_TEXT_WHITE[1], COLOR_TEXT_WHITE[2], COLOR_TEXT_WHITE[3])
    CombatNote(segment, tip)
    tip:Show()
end

local function HideTimeTooltip(segment)
    segment.hover, segment.tipSig = false, nil
    if GameTooltip and TipOwnedBy(segment) then GameTooltip:Hide() end
end

local function UpdateTime(segment)
    segment.valueText:SetText(LocalTimeText() or "--")
    if segment.hover then
        if TipOwnedBy(segment) then
            ShowTimeTooltip(segment, true)
        else
            segment.hover, segment.tipSig = false, nil
        end
    end
end

-- Standard Blizzard money-text colors (gold/silver/copper), matching the hex
-- values Theme.StyleMoney's target MoneyFrame templates use.
local function FormatMoney(copper)
    local gold = math.floor(copper / 10000)
    local silver = math.floor((copper % 10000) / 100)
    local bronze = copper % 100
    return string.format("|cffffd700%d|rg |cffc7c7cf%d|rs |cffeda55f%d|rc", gold, silver, bronze)
end

-- Currency as three small neon coins instead of "g/s/c" letters. The disc is
-- the existing glow_round.tga (a soft radial, already shipped for the termbar
-- status dots) tinted per denomination and drawn ADD, so each reads as a lit
-- orb rather than a flat dot -- on-theme with the bezel keys and the term bar.
--
-- Palette picked to stay inside the synthwave set rather than mimic Blizzard's
-- metallic coins: amber for gold (the theme's existing amber), pale cyan for
-- silver, pink for copper.
local COIN_GOLD   = { 1, 0.714, 0.282 }   -- --amber
local COIN_SILVER = { 0.78, 0.93, 1 }     -- pale cyan-white
local COIN_COPPER = { 1, 0.42, 0.55 }     -- warm pink

local COIN_SIZE = 9
local COIN_TEXT_GAP = 2
local COIN_GROUP_GAP = 7

-- Gold on every character (player: "can we track gold on all my alts and when i mouse over the money in the data bar it
-- shows the alts?"). Each character's copper is recorded account wide in ForeverSTUwaveDB.gold, keyed by GUID (names
-- carry surnames here, so the full name is kept for display), every time the GOLD segment updates; a character shows
-- up once it has logged in with this build. Hover lists them richest first, the one you are on included, with a total.
local GOLD_HEX = { gold = "ffb648", silver = "c7edff", copper = "ff6b8c" }   -- the coin palette below, as text colour

local function MoneyText(copper)
    local g = math.floor(copper / 10000)
    local sv = math.floor((copper % 10000) / 100)
    local c = copper % 100
    local parts = {}
    if g > 0 then parts[#parts + 1] = ("|cff%s%d|rg"):format(GOLD_HEX.gold, g) end
    if g > 0 or sv > 0 then parts[#parts + 1] = ("|cff%s%d|rs"):format(GOLD_HEX.silver, sv) end
    parts[#parts + 1] = ("|cff%s%d|rc"):format(GOLD_HEX.copper, c)
    return table.concat(parts, " ")
end

local function GoldStore()
    if type(ForeverSTUwaveDB) ~= "table" then return nil end
    if type(ForeverSTUwaveDB.gold) ~= "table" then ForeverSTUwaveDB.gold = {} end
    return ForeverSTUwaveDB.gold
end

local function PlayerGUID()
    local guid = type(UnitGUID) == "function" and UnitGUID("player") or nil
    if type(guid) ~= "string" or (FS.IsSecret and FS.IsSecret(guid)) then return nil end
    return guid
end

local function RecordGold(copper)
    local store, guid = GoldStore(), PlayerGUID()
    if not (store and guid) then return end
    local row = store[guid]
    if type(row) ~= "table" then row = {}; store[guid] = row end
    row.copper = copper
    local name = type(GetUnitName) == "function" and GetUnitName("player", true) or nil
    if type(name) ~= "string" and type(UnitName) == "function" then name = UnitName("player") end
    if type(name) == "string" then row.name = name end
    if type(GetRealmName) == "function" then row.realm = GetRealmName() end
    if type(UnitClass) == "function" then row.class = select(2, UnitClass("player")) end
    row.seen = type(time) == "function" and time() or row.seen
end

local function GoldRows()
    local rows, store = {}, GoldStore()
    if not store then return rows end
    for guid, row in pairs(store) do
        if type(row) == "table" and type(row.copper) == "number" then
            rows[#rows + 1] = { guid = guid, name = row.name or "?", realm = row.realm, class = row.class, copper = row.copper }
        end
    end
    table.sort(rows, function(a, b)
        if a.copper ~= b.copper then return a.copper > b.copper end
        return a.name < b.name
    end)
    return rows
end

local function ShowGoldTooltip(segment, refresh)
    local tip = GameTooltip
    if not tip then return end
    local rows, me = GoldRows(), PlayerGUID()
    local parts = {}
    for i, r in ipairs(rows) do parts[i] = r.guid .. r.copper end
    local sig = table.concat(parts, "|") .. CombatSig(segment)
    if refresh then
        if segment.tipSig == sig then return end
    else
        tip:SetOwner(segment.frame, "ANCHOR_CURSOR")
    end
    segment.tipSig = sig
    if refresh and type(tip.ClearLines) == "function" then tip:ClearLines() end
    tip:SetText("Gold", COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3])
    local total = 0
    for _, r in ipairs(rows) do
        total = total + r.copper
        local c = type(RAID_CLASS_COLORS) == "table" and r.class and RAID_CLASS_COLORS[r.class]
        local cr, cg, cb = TIP_MUTED[1], TIP_MUTED[2], TIP_MUTED[3]
        if c and c.r then cr, cg, cb = c.r, c.g, c.b end
        local label = r.name
        if r.guid == me then label = label .. " |cff22e0ff<|r" end
        tip:AddDoubleLine(label, MoneyText(r.copper), cr, cg, cb, 1, 1, 1)
    end
    if #rows > 1 then
        tip:AddDoubleLine("Total", MoneyText(total), COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3], 1, 1, 1)
    end
    CombatNote(segment, tip)
    tip:Show()
end

local function UpdateGold(segment)
    local copper = GetMoney()
    if type(copper) ~= "number" then error("GetMoney returned a non-number") end
    RecordGold(copper)
    if segment.hover then
        if TipOwnedBy(segment) then
            ShowGoldTooltip(segment, true)
        else
            segment.hover, segment.tipSig = false, nil
        end
    end

    if not segment.coins then
        segment.valueText:SetText(FormatMoney(copper))
        return
    end

    local g = math.floor(copper / 10000)
    local sv = math.floor((copper % 10000) / 100)
    local c = copper % 100

    segment.coins.gold.text:SetText(g)
    segment.coins.silver.text:SetText(sv)
    segment.coins.copper.text:SetText(c)

    -- Hide leading denominations the player does not have, so a broke
    -- character shows "12c" rather than "0 0 12".
    segment.coins.gold.text:SetShown(g > 0)
    segment.coins.gold.icon:SetShown(g > 0)
    segment.coins.silver.text:SetShown(g > 0 or sv > 0)
    segment.coins.silver.icon:SetShown(g > 0 or sv > 0)
end

-- Sets a meter's fill and hides its pill caps at exactly 0, where the two
-- caps would otherwise pair into a dot. `fraction` is a plain Lua number here.
local function SetMeterFraction(meter, fraction)
    meter.fill:SetValue(fraction)
    meter.caps.SetShown(fraction > 0)
end

-- Colors the left and right end caps separately. AddPillCaps and AddCutPillCaps return their
-- textures left pair first, then right pair.
local function SetMeterCapColors(caps, left, right)
    local textures = caps.textures
    for index = 1, 2 do
        textures[index]:SetVertexColor(left[1], left[2], left[3], left[4] or 1)
        textures[index + 2]:SetVertexColor(right[1], right[2], right[3], right[4] or 1)
    end
end

-- Rested XP as a percentage of one level's XP (GetXPExhaustion over
-- UnitXPMax, see the note above HAS_XP_EXHAUSTION). Lit cyan "NN%" when
-- GetXPExhaustion reports any banked rested XP, dim "--" otherwise.
local function UpdateRested(segment)
    local exhaustion = GetXPExhaustion()
    local maximum = UnitXPMax and UnitXPMax("player") or 0

    -- Rested is expressed as a fraction of a level's XP, which is how the
    -- mockup's RESTED meter reads. UnitXPMax is not secret on this client (see
    -- XPBar.lua), so the division is safe.
    local fraction = 0
    if type(exhaustion) == "number" and exhaustion > 0 and maximum > 0 then
        fraction = math.min(exhaustion / maximum, 1)
    end

    if segment.meter then
        SetMeterFraction(segment.meter, fraction)
        segment.meter.track:SetShown(true)
    end

    if fraction > 0 then
        segment.valueText:SetTextColor(COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3], 1)
        segment.valueText:SetFormattedText("%d%%", fraction * 100)
    else
        segment.valueText:SetTextColor(COLOR_TEXT_WHITE[1], COLOR_TEXT_WHITE[2], COLOR_TEXT_WHITE[3], 0.35)
        segment.valueText:SetText("--")
    end
end

local function UpdateFPS(segment)
    local fps = GetFramerate()
    segment.valueText:SetFormattedText("%d", math.floor(fps + 0.5))
end

local function UpdateLatency(segment)
    local _, _, latencyHome, latencyWorld = GetNetStats()
    segment.valueText:SetFormattedText("%d", latencyWorld or latencyHome or 0)
end

-- Hover on the DUR segment (player: "when i mouse over durability on the data bar we should show the % for each
-- piece of gear"): one line per equipped piece that has durability, slot name on the left and its percent on the
-- right, in slot order, at the mouse like the TIME tooltip. White when fine, amber under half, pink under a fifth,
-- the same steps the bag meter uses. Refreshed on the bar's tick only when a value changed.
local DUR_SLOT_NAMES = {
    [1] = "Head", [2] = "Neck", [3] = "Shoulder", [4] = "Shirt", [5] = "Chest", [6] = "Waist", [7] = "Legs",
    [8] = "Feet", [9] = "Wrist", [10] = "Hands", [11] = "Ring", [12] = "Ring", [13] = "Trinket", [14] = "Trinket",
    [15] = "Back", [16] = "Main Hand", [17] = "Off Hand", [18] = "Ranged", [19] = "Tabard",
}
local DUR_COLOR_WARN = { 1, 0.714, 0.282 }  -- --amber
local DUR_COLOR_LOW = Bind({ 1, 0.180, 0.592 }, "COLOR_HEALTH")   -- --pink
-- The wear steps in percent: a piece under DUR_WARN is worn (amber), under DUR_LOW low (pink).
local DUR_WARN, DUR_LOW = 50, 20

-- One slot's durability as plain numbers, or nil: no durability, an empty slot, and a secret answer (never compared) all read as
-- nothing, so one hidden slot cannot throw in the sum or in the tooltip.
local function DurabilityRead(slot)
    local cur, max = GetInventoryItemDurability(slot)
    if IsPlainNumber(cur) and IsPlainNumber(max) and max > 0 then return cur, max end
    return nil
end

local function DurabilityPieces()
    local pieces = {}
    for slot = INVSLOT_FIRST_EQUIPPED or 1, INVSLOT_LAST_EQUIPPED or 19 do
        local cur, max = DurabilityRead(slot)
        if cur then
            pieces[#pieces + 1] = { slot = slot, name = DUR_SLOT_NAMES[slot] or ("Slot " .. slot), cur = cur, max = max, pct = cur / max * 100 }
        end
    end
    return pieces
end

-- The door the durability figure (Modules/Skins/DurabilityKnight.lua) reads, so it and the DUR segment share one slot walk and one
-- set of wear steps and never disagree. Pieces() is a fresh list of { slot, name, cur, max, pct }, plain numbers only.
FS.DataBarDurability = { WARN = DUR_WARN, LOW = DUR_LOW, SLOT_NAMES = DUR_SLOT_NAMES, Pieces = DurabilityPieces }

local function ShowDurabilityTooltip(segment, refresh)
    local tip = GameTooltip
    if not tip then return end
    local pieces = DurabilityPieces()
    local parts = {}
    for i, p in ipairs(pieces) do parts[i] = p.name .. ("%.0f"):format(p.pct) end
    local sig = table.concat(parts, "|") .. CombatSig(segment)
    if refresh then
        if segment.tipSig == sig then return end
    else
        tip:SetOwner(segment.frame, "ANCHOR_CURSOR")
    end
    segment.tipSig = sig
    if refresh and type(tip.ClearLines) == "function" then tip:ClearLines() end
    tip:SetText("Durability", COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3])
    if #pieces == 0 then
        tip:AddLine("Nothing equipped wears down.", TIP_MUTED[1], TIP_MUTED[2], TIP_MUTED[3])
    end
    for _, p in ipairs(pieces) do
        local c = COLOR_TEXT_WHITE
        if p.pct < DUR_LOW then c = DUR_COLOR_LOW elseif p.pct < DUR_WARN then c = DUR_COLOR_WARN end
        tip:AddDoubleLine(p.name, ("%.0f%%"):format(p.pct), TIP_MUTED[1], TIP_MUTED[2], TIP_MUTED[3], c[1], c[2], c[3])
    end
    CombatNote(segment, tip)
    tip:Show()
end

-- Sums current/max durability over every equipped slot that reports it
-- (rings/trinkets/necklace return nil for both and are skipped); an empty
-- equipped set (fresh character) reports 100%, matching Blizzard's own
-- character-frame convention rather than a divide-by-zero.
local function UpdateDurability(segment)
    local firstSlot = INVSLOT_FIRST_EQUIPPED or 1
    local lastSlot = INVSLOT_LAST_EQUIPPED or 19
    local totalCur, totalMax = 0, 0
    for slot = firstSlot, lastSlot do
        local cur, max = DurabilityRead(slot)
        if cur then
            totalCur = totalCur + cur
            totalMax = totalMax + max
        end
    end
    local pct = (totalMax > 0) and (totalCur / totalMax * 100) or 100
    if segment.meter then
        SetMeterFraction(segment.meter, pct / 100)
    end
    segment.valueText:SetFormattedText("%.0f%%", pct)
    if segment.hover then
        if TipOwnedBy(segment) then
            ShowDurabilityTooltip(segment, true)
        else
            segment.hover, segment.tipSig = false, nil
        end
    end
end

-- Bag fullness thresholds. The meter fills as the bags FILL, so a long bar is
-- bad news, and the colour shifts before it becomes a problem rather than only
-- once it already is.
local BAGS_WARN = 0.75
local BAGS_FULL = 0.90
local BAGS_COLOR_OK = { 0.133, 1, 0.463 }    -- --green
local BAGS_COLOR_WARN = { 1, 0.714, 0.282 }  -- --amber
local BAGS_COLOR_FULL = Bind({ 1, 0.180, 0.592 }, "COLOR_HEALTH")  -- --pink

-- Perf segments. The player is seeing 25 fps in Undercity and wants to know whether
-- this addon is the cause, so the bar reports OUR cost specifically rather than
-- a global number that cannot answer the question.
--
-- GetAddOnCPUUsage only returns anything when the scriptProfile CVar is on, and
-- that needs a client restart to take effect, so CPU degrades to "--" with a
-- hint rather than silently reading zero.
local ADDON_NAME = addonName

-- UpdateAddOnMemoryUsage walks every loaded addon's heap in one frame, so calling
-- it on the 1 s bar tick made a hitch every second (2026-11-24). Even every 30 s it
-- was a 23 ms frame with Questie's 250 MB loaded (/fsperf, 2026-11-24), so it reads
-- at most every MEMORY_INTERVAL and never in combat; the readout holds the last value.
local MEMORY_INTERVAL = 300
local lastMemoryAt

local function UpdateMemory(segment)
    if not UpdateAddOnMemoryUsage then return end
    local now = GetTime()
    if lastMemoryAt and (InCombatLockdown() or now - lastMemoryAt < MEMORY_INTERVAL) then return end
    lastMemoryAt = now
    UpdateAddOnMemoryUsage()

    local kb = GetAddOnMemoryUsage(ADDON_NAME) or 0
    -- Total Lua heap for context: a big addon number matters much less if the
    -- whole UI is small.
    local totalKb = collectgarbage and collectgarbage("count") or 0

    if kb >= 1024 then
        segment.valueText:SetFormattedText("%.1fM", kb / 1024)
    else
        segment.valueText:SetFormattedText("%.0fK", kb)
    end

    if segment.meter and totalKb > 0 then
        SetMeterFraction(segment.meter, math.min(kb / totalKb, 1))
    end
end

-- Previous cumulative reading, so UpdateCPU can turn it into a rate.
local lastCPUTotal, lastCPUAt, cpuRate

-- UpdateAddOnCPUUsage costs 12 to 16 ms a call with profiling on (/fsperf, 2026-11-24), a stutter every second on the
-- 1 s bar tick, so the rate is re-read at most every CPU_INTERVAL; it is a rate over that window either way.
local CPU_INTERVAL = 10

local function UpdateCPU(segment)
    if not (GetAddOnCPUUsage and UpdateAddOnCPUUsage) then
        segment.valueText:SetText("--")
        return
    end

    -- scriptProfile off => every addon reads 0.
    local profiling = GetCVar and GetCVar("scriptProfile") == "1"
    if not profiling then
        segment.valueText:SetTextColor(COLOR_TEXT_WHITE[1], COLOR_TEXT_WHITE[2], COLOR_TEXT_WHITE[3], 0.35)
        segment.valueText:SetText("off")
        return
    end

    local now = GetTime()
    if lastCPUAt and now - lastCPUAt < CPU_INTERVAL then return end
    UpdateAddOnCPUUsage()
    local total = GetAddOnCPUUsage(ADDON_NAME) or 0

    -- GetAddOnCPUUsage is CUMULATIVE milliseconds since profiling started, not
    -- a per-frame cost. Printed raw it only ever goes up, which reads like a
    -- runaway (19ms looked alarming next to a 50ms frame; it was the whole
    -- session's total). The useful number is the RATE: milliseconds of CPU per
    -- second of wall clock, i.e. what share of one core we are eating.
    -- 10ms/s = 1%.
    if lastCPUTotal and now > lastCPUAt then
        cpuRate = (total - lastCPUTotal) / (now - lastCPUAt)
    end
    lastCPUTotal, lastCPUAt = total, now

    segment.valueText:SetTextColor(COLOR_TEXT_WHITE[1], COLOR_TEXT_WHITE[2], COLOR_TEXT_WHITE[3], 1)
    if cpuRate then
        -- Shown as a percentage of one core, because "is this addon the reason
        -- my frames are bad" is a share-of-a-frame question, not a totals one.
        segment.valueText:SetFormattedText("%.1f%%", cpuRate / 10)
    else
        segment.valueText:SetText("...")
    end
end

-- One CreateColor object per meter colour, built on first use: UpdateBags runs
-- every tick and SetGradient copies the values, so a fresh pair each call is churn.
local bagsGradientColors = {}
local function BagsGradientColor(color)
    local created = bagsGradientColors[color]
    if not created then
        created = CreateColor(color[1], color[2], color[3], 1)
        bagsGradientColors[color] = created
    end
    return created
end

local function UpdateBags(segment)
    local free, total = 0, 0
    for _, bagID in ipairs(BAG_IDS) do
        local slots = GetFreeSlotsForBag(bagID)
        if type(slots) == "number" then free = free + slots end

        -- C_Container namespace, NOT the old global: the 16001 dump lists
        -- C_Container.GetContainerNumSlots and no bare GetContainerNumSlots, so
        -- the first attempt silently returned nothing and the meter sat empty
        -- with a bare free count.
        local getSlots = C_Container and C_Container.GetContainerNumSlots
        local size = getSlots and getSlots(bagID)
        if type(size) == "number" then total = total + size end
    end

    -- free/total, as asked -- but the METER shows USED, so a filling bar reads
    -- as "running out of room" at a glance without having to read the numbers.
    local used = math.max(0, total - free)
    local fraction = (total > 0) and (used / total) or 0

    if segment.meter then
        SetMeterFraction(segment.meter, fraction)

        local color = BAGS_COLOR_OK
        if fraction >= BAGS_FULL then
            color = BAGS_COLOR_FULL
        elseif fraction >= BAGS_WARN then
            color = BAGS_COLOR_WARN
        end
        -- A solid colour here, not the shared gradient: the whole point is that
        -- the colour itself carries the warning.
        segment.meter.fill:SetStatusBarColor(color[1], color[2], color[3], 1)
        SetMeterCapColors(segment.meter.caps, color, color)
        local texture = segment.meter.fill:GetStatusBarTexture()
        if texture and texture.SetGradient and CreateColor then
            local gradientColor = BagsGradientColor(color)
            texture:SetGradient("HORIZONTAL", gradientColor, gradientColor)
        end
    end

    if total > 0 then
        segment.valueText:SetFormattedText("%d/%d", free, total)
    else
        segment.valueText:SetFormattedText("%d", free)
    end
end

-- Reputation: the watched faction (the bar under the character window's reputation list). C_Reputation answers a
-- table, nil when no faction is watched; every field is checked plain before use. Progress is within the current
-- standing, as the character window shows it: (standing - this standing's floor) over (next floor - this floor),
-- full at the top standing where the two floors meet.
local function IsPlainString(v)
    return type(v) == "string" and not (FS.IsSecret and FS.IsSecret(v))
end

local function WatchedFaction()
    local data = C_Reputation.GetWatchedFactionData()
    if type(data) ~= "table" then return nil end
    local name = data.name
    if not IsPlainString(name) or name == "" then return nil end
    local id = data.factionID
    if IsPlainNumber(id) and id == 0 then return nil end
    local reaction, low, high, current = data.reaction, data.currentReactionThreshold, data.nextReactionThreshold, data.currentStanding
    local faction = { name = name }
    if IsPlainNumber(reaction) then faction.reaction = reaction end
    if IsPlainNumber(low) and IsPlainNumber(high) and IsPlainNumber(current) then
        faction.progress, faction.span = current - low, high - low
        faction.fraction = faction.span > 0 and math.min(math.max(faction.progress / faction.span, 0), 1) or 1
    else
        faction.fraction = 0
    end
    return faction
end

-- A faction's name in at most REP_NAME_MAX letters: whole words while they fit ("Thunder Bluff" reads "Thunder"), the
-- first word cut when it alone is longer.
local REP_NAME_MAX = 10

local function ShortFactionName(name)
    if #name <= REP_NAME_MAX then return name end
    local short
    for word in name:gmatch("%S+") do
        local candidate = short and (short .. " " .. word) or word
        if #candidate > REP_NAME_MAX then break end
        short = candidate
    end
    return short or name:sub(1, REP_NAME_MAX)
end

local function StandingLabel(reaction)
    local label = reaction and _G["FACTION_STANDING_LABEL" .. reaction]
    return IsPlainString(label) and label or nil
end

-- The tooltip the mouse is on is redrawn when its value moved (`show` skips an unchanged one); a tooltip another frame
-- took over is forgotten.
local function RefreshHover(segment, show)
    if not segment.hover then return end
    if TipOwnedBy(segment) then
        show(segment, true)
    else
        segment.hover, segment.tipSig = false, nil
    end
end

local ShowRepTooltip, ShowProfTooltip

local function UpdateRep(segment)
    local faction = WatchedFaction()
    SetMeterFraction(segment.meter, faction and faction.fraction or 0)
    segment.meter.track:SetShown(true)
    if faction then
        segment.valueText:SetTextColor(COLOR_TEXT_WHITE[1], COLOR_TEXT_WHITE[2], COLOR_TEXT_WHITE[3], 1)
        segment.valueText:SetText(ShortFactionName(faction.name))
    else
        segment.valueText:SetTextColor(COLOR_TEXT_WHITE[1], COLOR_TEXT_WHITE[2], COLOR_TEXT_WHITE[3], 0.35)
        segment.valueText:SetText("none")
    end
    RefreshHover(segment, ShowRepTooltip)
end

-- Hover: the faction, its standing and how far into it you are (current / max); "No faction is watched." when none.
function ShowRepTooltip(segment, refresh)
    local tip = GameTooltip
    if not tip then return end
    local faction = WatchedFaction()
    local sig = faction and table.concat({ faction.name, tostring(faction.reaction), tostring(faction.progress),
        tostring(faction.span) }, "|") or "none"
    sig = sig .. CombatSig(segment)
    if refresh then
        if segment.tipSig == sig then return end
    else
        tip:SetOwner(segment.frame, "ANCHOR_CURSOR")
    end
    segment.tipSig = sig
    if refresh and type(tip.ClearLines) == "function" then tip:ClearLines() end
    if faction then
        tip:SetText(faction.name, COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3])
        local standing = StandingLabel(faction.reaction)
        if standing then
            tip:AddDoubleLine("Standing", standing, TIP_MUTED[1], TIP_MUTED[2], TIP_MUTED[3],
                COLOR_TEXT_WHITE[1], COLOR_TEXT_WHITE[2], COLOR_TEXT_WHITE[3])
        end
        if faction.span then
            local text = faction.span > 0 and ("%d / %d"):format(faction.progress, faction.span) or "Max"
            tip:AddDoubleLine("Progress", text, TIP_MUTED[1], TIP_MUTED[2], TIP_MUTED[3],
                COLOR_TEXT_WHITE[1], COLOR_TEXT_WHITE[2], COLOR_TEXT_WHITE[3])
        end
    else
        tip:SetText("Reputation", COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3])
        if type(tip.AddLine) == "function" then
            tip:AddLine("No faction is watched.", TIP_MUTED[1], TIP_MUTED[2], TIP_MUTED[3])
        end
    end
    CombatNote(segment, tip)
    tip:Show()
end

-- Professions: GetProfessions answers up to six slot numbers (the two primaries first, then the secondary skills; a
-- slot the character does not have is nil) and GetProfessionInfo(slot) their name, icon, skill, max, ..., skill line.
-- The bar shows the two primaries as "BS 142  MIN 150"; the tooltip lists everything the character has.
local PROFESSION_SHORT_BY_LINE = {
    [171] = "ALC", [164] = "BS", [333] = "ENCH", [202] = "ENG", [182] = "HERB", [773] = "INSC", [755] = "JC",
    [165] = "LW", [186] = "MIN", [393] = "SKIN", [197] = "TAIL", [185] = "COOK", [356] = "FISH", [129] = "FA",
    [794] = "ARCH",
}
local PROFESSION_SHORT_BY_NAME = {
    Alchemy = "ALC", Blacksmithing = "BS", Enchanting = "ENCH", Engineering = "ENG", Herbalism = "HERB",
    Inscription = "INSC", Jewelcrafting = "JC", Leatherworking = "LW", Mining = "MIN", Skinning = "SKIN",
    Tailoring = "TAIL", Cooking = "COOK", Fishing = "FISH", ["First Aid"] = "FA", Archaeology = "ARCH",
}

local function ReadProfessions()
    local slots = { GetProfessions() }
    local list = {}
    for slot = 1, 6 do
        local index = slots[slot]
        if IsPlainNumber(index) then
            local name, icon, skill, max, _, _, line = GetProfessionInfo(index)
            if IsPlainString(name) and IsPlainNumber(skill) then
                local short = (IsPlainNumber(line) and PROFESSION_SHORT_BY_LINE[line]) or PROFESSION_SHORT_BY_NAME[name]
                    or name:sub(1, 4):upper()
                list[#list + 1] = { name = name, short = short, skill = skill, max = IsPlainNumber(max) and max or nil,
                    primary = slot <= 2, icon = (IsPlainNumber(icon) or IsPlainString(icon)) and icon or nil,
                    key = (IsPlainNumber(line) and line > 0) and ("l" .. line) or ("n" .. name) }
            end
        end
    end
    return list
end

-- The PROF segment: an icon and the skill number for each profession the character has (the player: "instead of text it
-- should be the profession icons, and when you click on them it opens that tab"). Each icon is a SecureActionButtonTemplate
-- button laid over the icon, made once per profession and never moved or re-bound in combat (a secure button's attributes
-- and the frames it hangs from are protected then):
--   * the crafts (Alchemy, Blacksmithing, Enchanting, Engineering, Inscription, Jewelcrafting, Leatherworking, Tailoring,
--     Cooking, First Aid) cast their own spell, which opens their window: type "spell", spell = the profession's name;
--   * Mining casts Smelting, the spell behind its window (looked up by id, so a localized client gets its own word);
--   * Herbalism, Skinning, Fishing and anything this file does not know have no window to cast: the click opens the
--     professions book (def.open), from the button's PostClick and only out of combat, like DUR and TIME.
-- A number is a font string beside its icon, so a skill up still shows in combat. What waits for the fight to end is the
-- set of icons, their art and seats and the title that moves them (PROF.Replay, from BindSecureClicks). A cell is a fixed
-- width (three digits), so a number growing from 99 to 100 moves nothing. Only the cells that fit the segment whole show.
-- UNVERIFIED in game: that casting each profession's name (and Smelting) opens its window on this client.
local PROF = {
    ICON = BAR_HEIGHT - 4,   -- inside the rails with 2 units clear above and below
    ICON_GAP = 3,            -- the icon to its number
    NUMBER_W = 21,           -- three Mononoki digits at 11 (a skill tops out at 375)
    CELL_GAP = 8,
    END_PAD = 4,             -- left clear at the segment's right edge
    CROP_LOW = 0.07,         -- the border baked into a stock icon, trimmed as every other icon here is
    CROP_HIGH = 0.93,
    SMELTING = 2656,
    SPELL = { ALC = true, BS = true, ENCH = true, ENG = true, INSC = true, JC = true, LW = true, TAIL = true,
              COOK = true, FA = true, ARCH = true },
}

-- Smelting's name on this client: C_Spell where it answers, the older global otherwise, nil when neither does.
function PROF.SmeltingName()
    local name
    if type(C_Spell) == "table" and type(C_Spell.GetSpellName) == "function" then name = C_Spell.GetSpellName(PROF.SMELTING) end
    if not IsPlainString(name) and type(GetSpellInfo) == "function" then name = GetSpellInfo(PROF.SMELTING) end
    return IsPlainString(name) and name ~= "" and name or nil
end

-- What a click on this profession's icon does: "spell" and the spell to cast, or "book".
function PROF.Action(entry)
    if PROF.SPELL[entry.short] then return "spell", entry.name end
    if entry.short == "MIN" then
        local smelting = PROF.SmeltingName()
        if smelting then return "spell", smelting end
    end
    return "book"
end

-- One profession's button, its art and its number, built out of combat. Nil when the client will not make the button.
function PROF.NewCell(segment, entry)
    local made, button = pcall(CreateFrame, "Button", nil, segment.frame, "SecureActionButtonTemplate")
    if not (made and button) then return nil end
    button:SetSize(PROF.ICON, PROF.ICON)
    button:RegisterForClicks("LeftButtonUp")
    local texture = button:CreateTexture(nil, "ARTWORK")
    texture:SetAllPoints(button)
    texture:SetTexCoord(PROF.CROP_LOW, PROF.CROP_HIGH, PROF.CROP_LOW, PROF.CROP_HIGH)
    if texture.SetSnapToPixelGrid then pcall(texture.SetSnapToPixelGrid, texture, true) end
    local number = segment.frame:CreateFontString(nil, "OVERLAY")
    ApplyMono(number, 11, COLOR_TEXT_WHITE)

    local cell = { button = button, texture = texture, number = number }
    cell.kind, cell.spell = PROF.Action(entry)
    pcall(function()
        button:SetAttribute("useOnKeyDown", false)
        if cell.kind == "spell" then
            button:SetAttribute("type", "spell")
            button:SetAttribute("spell", cell.spell)
        end
    end)
    -- Hidden with the pointer on it a button gets no OnLeave, so OnHide lets go of the tooltip, but only for the button
    -- the pointer entered: another profession's icon going away must not take a tooltip the pointer is still reading.
    button:SetScript("OnEnter", function()
        cell.entered = true
        segment.hover = true
        ShowProfTooltip(segment)
    end)
    button:SetScript("OnLeave", function()
        cell.entered = false
        HideTimeTooltip(segment)
    end)
    button:SetScript("OnHide", function()
        if cell.entered then
            cell.entered = false
            HideTimeTooltip(segment)
        end
    end)
    button:HookScript("PostClick", function(_, mouseButton)
        if cell.kind == "book" and (mouseButton == nil or mouseButton == "LeftButton") then OpenWindow(segment) end
    end)
    return cell
end

-- Puts every cell where the title leaves room: after the title (or at PAD_X without one), a fixed step apart, as many as
-- fit the segment whole. Out of combat only; in combat it waits (PROF.Replay).
function PROF.Seat(segment)
    local state = segment.prof
    if not (state and state.order and segment.width) then return end
    if InCombatLockdown() then
        state.seatPending = true
        return
    end
    state.seatPending = false
    local used = PAD_X
    if segment.titleSeated then
        local label = segment.labelText
        local width = segment.labelClipped and label:GetWidth() or label:GetStringWidth()
        used = PAD_X + (type(width) == "number" and width or 0) + LABEL_GAP
    end
    local cellW = PROF.ICON + PROF.ICON_GAP + PROF.NUMBER_W
    local fit = math.max(0, math.floor((segment.width - used - PROF.END_PAD + PROF.CELL_GAP) / (cellW + PROF.CELL_GAP)))
    local seated = {}
    for index, key in ipairs(state.order) do
        local cell = state.cells[key]
        seated[key] = true
        cell.button:ClearAllPoints()
        cell.number:ClearAllPoints()
        if index <= fit then
            local x = used + (index - 1) * (cellW + PROF.CELL_GAP)
            cell.button:SetPoint("LEFT", segment.frame, "LEFT", x, 0)
            cell.number:SetPoint("LEFT", segment.frame, "LEFT", x + PROF.ICON + PROF.ICON_GAP, 0)
            cell.button:Show()
            cell.number:Show()
        else
            cell.button:Hide()
            cell.number:Hide()
        end
    end
    for key, cell in pairs(state.cells) do
        if not seated[key] then
            cell.button:ClearAllPoints()
            cell.number:ClearAllPoints()
            cell.button:Hide()
            cell.number:Hide()
        end
    end
end

-- The icons for `list` (the professions, in order): a cell made for each one the first time it is seen, art set, the
-- ones no longer listed hidden, "none" shown in the text value when the list is empty. False when a button could not be made.
function PROF.Rebuild(segment, list)
    local state = segment.prof
    for _, entry in ipairs(list) do
        local cell = state.cells[entry.key]
        if not cell then
            cell = PROF.NewCell(segment, entry)
            if not cell then return false end
            state.cells[entry.key] = cell
        end
        if cell.art ~= entry.icon then
            cell.art = entry.icon
            cell.texture:SetTexture(entry.icon)
        end
    end
    state.order = {}
    for index, entry in ipairs(list) do state.order[index] = entry.key end
    if #list == 0 then
        segment.valueText:SetTextColor(COLOR_TEXT_WHITE[1], COLOR_TEXT_WHITE[2], COLOR_TEXT_WHITE[3], 0.35)
        segment.valueText:SetText("none")
        segment.valueText:Show()
    else
        segment.valueText:Hide()
    end
    PROF.Seat(segment)
    return true
end

function PROF.Signature(list)
    local parts = {}
    for index, entry in ipairs(list) do parts[index] = entry.key .. "=" .. tostring(entry.icon) end
    return table.concat(parts, "|")
end

-- One read of the professions: a changed set (a profession learned or unlearned) is applied out of combat, and held in
-- combat; the numbers go on updating either way.
function PROF.Apply(segment, list)
    local state = segment.prof
    local signature = PROF.Signature(list)
    if signature ~= state.signature then
        if InCombatLockdown() then
            state.pending = true
            return
        end
        if not PROF.Rebuild(segment, list) then return end
        state.signature, state.pending = signature, false
    end
    for _, entry in ipairs(list) do
        local cell = state.cells[entry.key]
        local text = ("%d"):format(entry.skill)
        if cell and cell.text ~= text then
            cell.text = text
            cell.number:SetText(text)
        end
    end
end

local function UpdateProf(segment)
    PROF.Apply(segment, ReadProfessions())
    RefreshHover(segment, ShowProfTooltip)
end

function ShowProfTooltip(segment, refresh)
    local tip = GameTooltip
    if not tip then return end
    local list = ReadProfessions()
    local parts = {}
    for i, entry in ipairs(list) do parts[i] = entry.name .. entry.skill .. tostring(entry.max) end
    local sig = table.concat(parts, "|") .. CombatSig(segment)
    if refresh then
        if segment.tipSig == sig then return end
    else
        tip:SetOwner(segment.frame, "ANCHOR_CURSOR")
    end
    segment.tipSig = sig
    if refresh and type(tip.ClearLines) == "function" then tip:ClearLines() end
    tip:SetText("Professions", COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3])
    if #list == 0 and type(tip.AddLine) == "function" then
        tip:AddLine("No professions learned.", TIP_MUTED[1], TIP_MUTED[2], TIP_MUTED[3])
    end
    for _, entry in ipairs(list) do
        local right = entry.max and ("%d / %d"):format(entry.skill, entry.max) or ("%d"):format(entry.skill)
        tip:AddDoubleLine(entry.name, right, TIP_MUTED[1], TIP_MUTED[2], TIP_MUTED[3],
            COLOR_TEXT_WHITE[1], COLOR_TEXT_WHITE[2], COLOR_TEXT_WHITE[3])
    end
    CombatNote(segment, tip)
    tip:Show()
end

-- The LVL segment: how far to the next level, from the XP of your recent kills (the figures are FS.DataBarEta,
-- LevelEta.lua). One setting, databar.eta.look, picks how it reads:
--   tally    after the title one 7 by 7 skull for each kill left (a white texture, cyan; amber while the pace is down), then
--            the time to level. Over ROW_MAX kills left it is one skull, "x43" and the time (muted). A kill flashes the
--            front skull white, then pink, fading out over FLASH seconds, before the row loses one.
--   counter  no title: the kill count, KILLS and the time over a strip of ROW_MAX cells, one lit for each kill left.
-- "--" stands for no kill yet, XP gain turned off or XP the client will not give; MAX for no level left. Plain textures and
-- font strings only, so it updates in combat like the other readouts. UNVERIFIED in game: the exact wording of the kill
-- message on this client (LevelEta.lua falls back to PLAYER_XP_UPDATE when it does not match).
local ETA = {
    model = FS.DataBarEta,
    SKULL_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\eta_skull.tga",
    SKULL = 7,           -- the skull's side in bar units; the file is an 8 texel canvas with the skull in its top left
    SKULL_CANVAS = 8,
    SKULL_STEP = 9,      -- one skull's left edge to the next
    STRIP_H = 8,         -- skulls hang from the top of this strip, which is centred: the skull row starts 6 under the top rail
    FOLD_GAP = 3,        -- the lone skull to its "xN"
    COUNTER_LIFT = 2,    -- the counter's text rides this far above the middle of the bar, over its cells
    COUNTER_GAP = 4,
    CELL_W = 4, CELL_H = 2, CELL_STEP = 5, CELL_TOP = 15,
    FLASH = 0.4, FLASH_WHITE = 0.12,
    RESERVE = 212,       -- twenty skulls and the longest time: what sits right of the title
    LOOK_NAMES = { tally = "Kill tally", counter = "Kill counter" },
    AMBER = Bind({ 1, 0.7137, 0.2824 }, "COLOR_AMBER"),
    PINK = Bind({ 1, 0.180, 0.592 }, "COLOR_HEALTH"),
    MUTED = Bind({ 0.6157, 0.5765, 0.7686 }, "COLOR_MUTED"),
    UNLIT = Bind({ 0.1451, 0.0824, 0.2902 }, "COLOR_CTRL_CELL"),
}
ETA.available = ETA.model ~= nil and type(UnitXP) == "function" and type(UnitXPMax) == "function"

-- One segment's parts, built once and never made again: the strip that stands where the title leaves room (the segment's
-- `first`, so SeatTitle moves it), every skull, the counter's text and cells. All hidden until a draw shows them.
function ETA.Build(segment)
    local frame, model = segment.frame, ETA.model
    local strip = CreateFrame("Frame", nil, frame)
    strip:SetSize(1, ETA.STRIP_H)
    local view = { strip = strip, skulls = {}, cells = {}, rowN = 0 }
    local crop = ETA.SKULL / ETA.SKULL_CANVAS
    for index = 1, model.ROW_MAX do
        local skull = frame:CreateTexture(nil, "OVERLAY")
        skull:SetTexture(ETA.SKULL_TEXTURE, "CLAMP", "CLAMP", "NEAREST")
        skull:SetTexCoord(0, crop, 0, crop)
        skull:SetSize(ETA.SKULL, ETA.SKULL)
        skull:SetPoint("TOPLEFT", strip, "TOPLEFT", (index - 1) * ETA.SKULL_STEP, 0)
        if skull.SetSnapToPixelGrid then pcall(skull.SetSnapToPixelGrid, skull, true) end
        if skull.SetTexelSnappingBias then pcall(skull.SetTexelSnappingBias, skull, 0) end
        skull:Hide()
        view.skulls[index] = skull
    end
    for index = 1, model.ROW_MAX do
        local cell = frame:CreateTexture(nil, "ARTWORK")
        cell:SetSize(ETA.CELL_W, ETA.CELL_H)
        cell:SetPoint("TOPLEFT", frame, "TOPLEFT", PAD_X + (index - 1) * ETA.CELL_STEP, -ETA.CELL_TOP)
        if cell.SetSnapToPixelGrid then pcall(cell.SetSnapToPixelGrid, cell, true) end
        cell:Hide()
        view.cells[index] = cell
    end
    view.fold = frame:CreateFontString(nil, "OVERLAY")
    ApplyMono(view.fold, 11, COLOR_TEXT_WHITE)
    view.kills = frame:CreateFontString(nil, "OVERLAY")
    ApplyOrbitron(view.kills, 9, COLOR_POWER)
    view.kills:SetText("KILLS")
    view.count = frame:CreateFontString(nil, "OVERLAY")
    ApplyMono(view.count, 12, COLOR_TEXT_WHITE)
    view.fold:Hide()
    view.kills:Hide()
    view.count:Hide()
    view.onUpdate = function(_, elapsed) ETA.Tick(segment, elapsed) end
    segment.eta = view
    segment.first = strip
    segment.titleOff = function() return model.Look() == "counter" end
end

function ETA.Tint(fontString, color, alpha)
    fontString:SetTextColor(color[1], color[2], color[3], alpha or 1)
end

-- Ends a flash: the strip stops ticking and the row is drawn as it now stands.
function ETA.EndFlash(view)
    if view.flashT then view.strip:SetScript("OnUpdate", nil) end
    view.hold, view.flashT = nil, nil
end

-- Hides every part and forgets what was seated, for a change of look.
function ETA.Clear(view)
    for _, skull in ipairs(view.skulls) do skull:Hide() end
    for _, cell in ipairs(view.cells) do cell:Hide() end
    view.fold:Hide()
    view.kills:Hide()
    view.count:Hide()
    view.layout, view.rowN = nil, 0
    ETA.EndFlash(view)
end

-- The front skull while a kill flashes: white, then pink fading out over what is left of FLASH.
function ETA.Paint(view)
    local t, skull = view.flashT, view.skulls[1]
    if not t then return end
    if t < ETA.FLASH_WHITE then
        skull:SetVertexColor(1, 1, 1, 1)
    else
        local left = 1 - (t - ETA.FLASH_WHITE) / (ETA.FLASH - ETA.FLASH_WHITE)
        skull:SetVertexColor(ETA.PINK[1], ETA.PINK[2], ETA.PINK[3], math.max(left, 0))
    end
end

function ETA.Tick(segment, elapsed)
    local view = segment.eta
    view.flashT = (view.flashT or 0) + elapsed
    if view.flashT >= ETA.FLASH then
        ETA.EndFlash(view)
        ETA.Update(segment)   -- the row now loses its skull
    else
        ETA.Paint(view)
    end
end

-- A kill was just recorded (LevelEta.lua): while the tally shows skulls, the row stays as it is and the front one flashes.
-- Called before the segment is redrawn for the same event.
function ETA.Kill()
    local segment = segmentByKey.eta
    local view = segment and segment.eta
    if not view or segment.shown == false or view.look ~= "tally" or view.rowN < 1 then return end
    view.hold = view.hold or view.rowN
    view.flashT = 0
    view.strip:SetScript("OnUpdate", view.onUpdate)
    ETA.Paint(view)
end

-- The XP the segment measures later changes from, read when the bar is built and at every world entry.
function ETA.Seed()
    if ETA.available then ETA.model.Baseline() end
end

function ETA.DrawTally(view, segment, est)
    local model, value = ETA.model, segment.valueText
    local ready = est.mode == "ready"
    local fold = ready and not view.hold and est.killsLeft > model.ROW_MAX
    local shown = view.hold or (ready and not fold and est.killsLeft) or 0   -- skulls up now; a flash holds the row as it was
    local key = fold and "fold" or ("row" .. shown)
    if view.layout ~= key then
        view.layout = key
        for index, skull in ipairs(view.skulls) do
            skull:SetShown(fold and index == 1 or (not fold and index <= shown))
        end
        view.fold:SetShown(fold)
        value:ClearAllPoints()
        if fold then
            view.fold:ClearAllPoints()
            view.fold:SetPoint("LEFT", view.strip, "LEFT", ETA.SKULL + ETA.FOLD_GAP, 0)
            value:SetPoint("LEFT", view.fold, "RIGHT", LABEL_GAP, 0)
        elseif shown > 0 then
            value:SetPoint("LEFT", view.strip, "LEFT", (shown - 1) * ETA.SKULL_STEP + ETA.SKULL + LABEL_GAP, 0)
        else
            value:SetPoint("LEFT", view.strip, "LEFT", 0, 0)
        end
        value:Show()
    end
    view.rowN = fold and 0 or shown
    local dropped = ready and est.dropped
    local tint = dropped and ETA.AMBER or COLOR_POWER
    for index = 1, (fold and 1 or shown) do
        view.skulls[index]:SetVertexColor(tint[1], tint[2], tint[3], 1)
    end
    if view.flashT then ETA.Paint(view) end
    if fold then
        view.fold:SetFormattedText("x%d", est.killsLeft)
        ETA.Tint(view.fold, COLOR_TEXT_WHITE)
    end
    if ready then
        value:SetText(est.time or "--")
        ETA.Tint(value, dropped and ETA.AMBER or (fold and ETA.MUTED or COLOR_TEXT_WHITE))
    elseif est.mode == "max" then
        value:SetText("MAX")
        ETA.Tint(value, COLOR_TEXT_WHITE)
    else
        value:SetText("--")
        ETA.Tint(value, COLOR_TEXT_WHITE, 0.35)
    end
end

function ETA.DrawCounter(view, segment, est)
    local model, value = ETA.model, segment.valueText
    if view.layout ~= "counter" then
        view.layout = "counter"
        view.count:ClearAllPoints()
        view.count:SetPoint("LEFT", view.strip, "LEFT", 0, ETA.COUNTER_LIFT)
        view.kills:ClearAllPoints()
        view.kills:SetPoint("LEFT", view.count, "RIGHT", ETA.COUNTER_GAP, 0)
        value:ClearAllPoints()
        value:SetPoint("LEFT", view.kills, "RIGHT", ETA.COUNTER_GAP, 0)
    end
    local ready, max = est.mode == "ready", est.mode == "max"
    if ready then
        view.count:SetFormattedText("%d", est.killsLeft)
        value:SetText(est.time or "--")
        ETA.Tint(value, ETA.MUTED)
    else
        view.count:SetText(max and "MAX" or "--")
    end
    ETA.Tint(view.count, COLOR_TEXT_WHITE, (ready or max) and 1 or 0.35)
    view.count:Show()
    view.kills:SetShown(not max)
    value:SetShown(ready)
    local lit = ready and math.min(est.killsLeft, model.ROW_MAX) or 0
    for index, cell in ipairs(view.cells) do
        local color = index <= lit and COLOR_POWER or ETA.UNLIT
        cell:SetColorTexture(color[1], color[2], color[3], 1)
        cell:SetShown(not max)
    end
end

function ETA.Update(segment)
    local model, view = ETA.model, segment.eta
    local look = model.Look()
    if view.look ~= look then
        ETA.Clear(view)
        view.look = look
    end
    local est = model.Estimate()
    if look == "counter" then ETA.DrawCounter(view, segment, est) else ETA.DrawTally(view, segment, est) end
    RefreshHover(segment, ETA.ShowTooltip)
end

-- Hover: kills left, the average XP of the last kills, XP an hour, the time to level and the look that is set, in
-- GameTooltip at the mouse like the other segments.
function ETA.ShowTooltip(segment, refresh)
    local tip = GameTooltip
    if not tip then return end
    local model = ETA.model
    local est, look = model.Estimate(), model.Look()
    local sig = table.concat({ est.mode, tostring(est.killsLeft), ("%.0f"):format(est.avg or 0),
        ("%.0f"):format(est.perHour or 0), tostring(est.time), tostring(est.dropped), look }, "|")
    if refresh then
        if segment.tipSig == sig then return end
    else
        tip:SetOwner(segment.frame, "ANCHOR_CURSOR")
    end
    segment.tipSig = sig
    if refresh and type(tip.ClearLines) == "function" then tip:ClearLines() end
    tip:SetText("Level", COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3])
    local function line(label, text)
        tip:AddDoubleLine(label, text, TIP_MUTED[1], TIP_MUTED[2], TIP_MUTED[3],
            COLOR_TEXT_WHITE[1], COLOR_TEXT_WHITE[2], COLOR_TEXT_WHITE[3])
    end
    local function note(text, color)
        if type(tip.AddLine) == "function" then tip:AddLine(text, color[1], color[2], color[3]) end
    end
    if est.mode == "ready" then
        line("Kills left", ("%d"):format(est.killsLeft))
        line("XP per kill (last " .. model.AVG_KILLS .. ")", ("%d"):format(math.floor(est.avg + 0.5)))
        line("XP per hour", est.perHour and ("%d"):format(math.floor(est.perHour + 0.5)) or "--")
        line("Time to level", est.time or "--")
        if est.dropped then note("Your recent pace is well under your average.", ETA.AMBER) end
    elseif est.mode == "max" then
        note("You are at the highest level.", TIP_MUTED)
    elseif est.mode == "off" then
        note("XP gain is turned off.", TIP_MUTED)
    elseif est.mode == "none" then
        note("No kills yet this session. Kill something and the estimate starts.", TIP_MUTED)
    else
        note("The client gave no XP to work from.", TIP_MUTED)
    end
    line("Look", ETA.LOOK_NAMES[look] or look)
    tip:Show()
end

-------------------------------------------------------------------------------
-- Segment definitions
-------------------------------------------------------------------------------

-- .dbar from the mockup: 64x9, radius 5, rgba(6,3,18,.9) ground,
-- 1px rgba(34,224,255,.4) border, green -> cyan gradient fill.
local METER_WIDTH = 64
local METER_HEIGHT = 9
local METER_RADIUS = 5
local METER_TRACK_FILL = { 0.024, 0.012, 0.071, 0.90 }
local METER_TRACK_BORDER = Bind({ COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3], 0.40 }, "COLOR_POWER")
local METER_FILL_LEFT = { 0.133, 1, 0.463, 1 }   -- --green
local METER_FILL_RIGHT = Bind({ COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3], 1 }, "COLOR_POWER")
-- The fill is a pill: Theme.AddPillCaps end caps of METER_FILL_RADIUS sit
-- outside a StatusBar inset by the border plus that radius on each side.
local METER_INSET = 1
local METER_FILL_HEIGHT = METER_HEIGHT - 2 * METER_INSET
local METER_FILL_RADIUS = METER_FILL_HEIGHT / 2
-- Under Theme.CHROME_CORNERS == "cut" the whole meter chamfers TOP-LEFT and BOTTOM-RIGHT
-- only: the track and its border at Theme.CutSize(METER_HEIGHT) = 3, the fill's colored
-- Theme.AddCutPillCaps at that same chamfer. The fill sits METER_INSET inside the track,
-- so its diagonals run parallel to the track's, one border width further in. Colored
-- caps (not erase quads) because the track alpha is 0.90 and erase quads would replace
-- the 10% bleed.

-- One entry per segment, in the order the bar has always had them (the default order). `label` is the default
-- title; `tip` and `missing` are the /fsconfig row's ? text and the reason shown when `available` is false; `off`
-- marks a segment that is off until the player turns it on; `eta` marks the one that builds the LVL skulls and cells.
local SEGMENT_DEFS = {
    { key = "fps", label = "FPS", available = HAS_GET_FRAMERATE, update = UpdateFPS,
      tip = "Frames per second.",
      missing = "This client does not report frames per second." },
    { key = "mem", label = "FS MEM", available = (UpdateAddOnMemoryUsage ~= nil), update = UpdateMemory, meter = true,
      off = true,
      tip = "Memory this addon uses. For bug reports; most players leave it off.",
      missing = "This client does not report addon memory." },
    { key = "cpu", label = "FS CPU", available = (GetAddOnCPUUsage ~= nil), update = UpdateCPU, off = true,
      tip = "Share of one CPU core this addon uses. For bug reports.",
      missing = "This client does not report addon CPU use." },
    { key = "latency", label = "MS", available = HAS_GET_NET_STATS, update = UpdateLatency,
      tip = "Home and world latency.",
      missing = "This client does not report latency." },
    { key = "rested", label = "REST", available = HAS_XP_EXHAUSTION, update = UpdateRested, meter = true,
      tip = "Rested XP as a meter.",
      missing = "This client does not report rested XP." },
    { key = "eta", label = "LVL", available = ETA.available, update = ETA.Update, off = true, reserve = ETA.RESERVE, eta = true,
      tooltip = ETA.ShowTooltip, tooltipHide = HideTimeTooltip,
      events = { "CHAT_MSG_COMBAT_XP_GAIN", "PLAYER_XP_UPDATE", "PLAYER_LEVEL_UP" },
      tip = "How far you are from the next level, worked out from the XP of your recent kills (quest and other XP are left out). Hover for the figures.",
      missing = "This client does not report XP." },
    { key = "durability", label = "DUR", available = HAS_DURABILITY, update = UpdateDurability, meter = true,
      tooltip = ShowDurabilityTooltip, tooltipHide = HideTimeTooltip,
      open = ToggleCharacterTab("PaperDollFrame"), canOpen = HasGlobalFunction("ToggleCharacter"),
      tip = "Durability across all your gear, as one percent. Hover for each piece.",
      clickTip = "Click opens the character window.",
      missing = "This client does not report gear durability." },
    { key = "bags", label = "BAGS", available = (GetFreeSlotsForBag ~= nil), update = UpdateBags, meter = true,
      secureClick = "MainMenuBarBackpackButton",
      tip = "Free bag slots.",
      clickTip = "Click opens your bags.",
      missing = "This client does not report bag slots." },
    { key = "time", label = "TIME", available = HAS_DATE or HAS_GET_GAME_TIME, update = UpdateTime,
      tooltip = ShowTimeTooltip, tooltipHide = HideTimeTooltip,
      open = function() ToggleCalendar() end, canOpen = HasGlobalFunction("ToggleCalendar"),
      tip = "Realm and local time.",
      clickTip = "Click opens the calendar.",
      missing = "This client does not report the time." },
    { key = "gold", label = "GOLD", available = HAS_GET_MONEY, update = UpdateGold, coins = true,
      tooltip = ShowGoldTooltip, tooltipHide = HideTimeTooltip,
      open = ToggleCharacterTab("TokenFrame"), canOpen = HasGlobalFunction("ToggleCharacter"),
      tip = "Gold on this character; the tooltip lists your other characters.",
      clickTip = "Click opens currencies.",
      missing = "This client does not report your gold." },
    { key = "rep", label = "REP", available = HAS_REPUTATION, update = UpdateRep, meter = true, off = true,
      tooltip = ShowRepTooltip, tooltipHide = HideTimeTooltip,
      open = ToggleCharacterTab("ReputationFrame"), canOpen = HasGlobalFunction("ToggleCharacter"),
      events = { "UPDATE_FACTION" },
      tip = "Your watched faction and its standing.",
      clickTip = "Click opens reputation.",
      missing = "This client does not report reputation." },
    { key = "prof", label = "PROF", available = HAS_PROFESSIONS, update = UpdateProf, off = true, reserve = 110,
      icons = true,
      tooltip = ShowProfTooltip, tooltipHide = HideTimeTooltip,
      -- The professions book: the stock window that lists them. Where a client lacks it, the spell book's profession
      -- page, then the character window's skill pane.
      open = function()
          if type(ToggleProfessionsBook) == "function" then
              ToggleProfessionsBook()
          elseif type(ToggleSpellBook) == "function" and BOOKTYPE_PROFESSION ~= nil then
              ToggleSpellBook(BOOKTYPE_PROFESSION)
          else
              ToggleCharacter("SkillFrame")
          end
      end,
      canOpen = function()
          return type(ToggleProfessionsBook) == "function" or (type(ToggleSpellBook) == "function" and BOOKTYPE_PROFESSION ~= nil)
              or (type(ToggleCharacter) == "function" and type(_G.SkillFrame) == "table")
      end,
      events = { "SKILL_LINES_CHANGED" },
      tip = "Profession skill levels.",
      clickTip = "Click opens the profession book.",
      missing = "This client does not report professions." },
}

-------------------------------------------------------------------------------
-- Settings: which segments show, in what order, under what title
--
--   databar.order        list of segment keys, left to right (default: SEGMENT_DEFS order)
--   databar.seg.<key>    the segment is on (default true; false for the `off` ones)
--   databar.title.<key>  the title on the bar (default: the segment's label; "" shows only the value)
--
-- Reads fall back to those defaults without FS.Config, and tolerate whatever a hand edited save holds: unknown or
-- repeated keys in the order are dropped and a segment the list misses goes last. At least one available segment
-- always shows. FS.DataBarSegments below is the one door the config page uses to change them.
-------------------------------------------------------------------------------

local KEY_ORDER = "databar.order"
local KEY_SEG = "databar.seg."
local KEY_TITLE = "databar.title."
local TITLE_MAX = 10   -- characters, counted the way a player counts them (an accented letter is one)
local LOCK_TEXT = "At least one segment stays on."

local DEF_BY_KEY = {}
local DEFAULT_ORDER = {}
for _, def in ipairs(SEGMENT_DEFS) do
    DEF_BY_KEY[def.key] = def
    DEFAULT_ORDER[#DEFAULT_ORDER + 1] = def.key
end

if FS.Config and FS.Config.RegisterDefault then
    FS.Config.RegisterDefault(KEY_ORDER, DEFAULT_ORDER)   -- shared, never written to: readers copy
    for _, def in ipairs(SEGMENT_DEFS) do
        FS.Config.RegisterDefault(KEY_SEG .. def.key, not def.off)
        FS.Config.RegisterDefault(KEY_TITLE .. def.key, def.label)
    end
end

local function ConfigGet(key, fallback)
    local config = FS.Config
    if config and config.Get then
        local value = config.Get(key)
        if value ~= nil then return value end
    end
    return fallback
end

-- `list` as an order over every known segment: first mentions win, unknown entries go, missing segments follow in
-- default order. Always a fresh table.
local function CleanOrder(list)
    local out, seen = {}, {}
    if type(list) == "table" then
        for _, key in ipairs(list) do
            if type(key) == "string" and DEF_BY_KEY[key] and not seen[key] then
                seen[key] = true
                out[#out + 1] = key
            end
        end
    end
    for _, key in ipairs(DEFAULT_ORDER) do
        if not seen[key] then out[#out + 1] = key end
    end
    return out
end

local function EffectiveOrder()
    return CleanOrder(ConfigGet(KEY_ORDER, nil))
end

local function SameOrder(a, b)
    if #a ~= #b then return false end
    for i = 1, #a do
        if a[i] ~= b[i] then return false end
    end
    return true
end

local function SettingOn(def)
    local value = ConfigGet(KEY_SEG .. def.key, nil)
    if type(value) == "boolean" then return value end
    return not def.off
end

-- False for an API this client lacks, and for a segment whose read threw (TryUpdate hides those for the session).
local function SegmentAvailable(def)
    local segment = segmentByKey[def.key]
    if segment and segment.failed then return false end
    return def.available and true or false
end

-- The keys on the bar, left to right: available and switched on, in order. Never empty while any segment is
-- available, so a save with every switch off still shows the first one rather than a blank bar.
local function ShownKeys()
    local order, shown = EffectiveOrder(), {}
    for _, key in ipairs(order) do
        local def = DEF_BY_KEY[key]
        if SegmentAvailable(def) and SettingOn(def) then shown[#shown + 1] = key end
    end
    if #shown == 0 then
        for _, key in ipairs(order) do
            if SegmentAvailable(DEF_BY_KEY[key]) then
                shown[1] = key
                break
            end
        end
    end
    return shown
end

-- A title the bar can show: no escape bars or control characters, at most TITLE_MAX characters, and nothing but
-- spaces counts as empty. Not trimmed otherwise, so a box being typed in keeps its trailing space.
local function CleanTitle(text)
    if type(text) ~= "string" then return nil end
    text = text:gsub("|", ""):gsub("%c", "")
    if text:match("^%s*$") then return "" end
    local count, cut = 0, #text
    for position in text:gmatch("()[^\128-\191]") do
        count = count + 1
        if count > TITLE_MAX then
            cut = position - 1
            break
        end
    end
    return text:sub(1, cut)
end

local function EffectiveTitle(def)
    return CleanTitle(ConfigGet(KEY_TITLE .. def.key, def.label)) or def.label
end

-- The door the /fsconfig Data bar page uses. Every setter goes through FS.Config (so a change fires the bar's own
-- re-layout, and a profile switch does too) and answers true, or false and a reason.
local Segments = {
    TITLE_MAX = TITLE_MAX,
    ORDER_KEY = KEY_ORDER,
    -- The bar's height, which the control deck reads to keep its seat when this module is off (Deck.lua).
    BAR_HEIGHT = BAR_HEIGHT,
}
FS.DataBarSegments = Segments

function Segments.SwitchKey(key) return KEY_SEG .. tostring(key) end
function Segments.TitleKey(key) return KEY_TITLE .. tostring(key) end
Segments.CleanTitle = CleanTitle

-- Every segment key in the order the bar uses, hidden and unavailable ones included. A fresh list.
function Segments.Order()
    return EffectiveOrder()
end

-- One row per segment, in order, for the page to draw:
--   key, label (the default title), title (the title now on the bar, "" for none), titleIsDefault,
--   on (it is on the bar, which is what the switch shows), available, reason (why it is not available), tip (the row's ? text),
--   canUp / canDown (a neighbour to swap with), lock (nil, or why the switch cannot be used: the segment is not
--   available, or it is the last one on).
function Segments.Model()
    local order = EffectiveOrder()
    local shown = ShownKeys()
    local onBar = {}
    for _, key in ipairs(shown) do onBar[key] = true end
    local rows = {}
    for index, key in ipairs(order) do
        local def = DEF_BY_KEY[key]
        local available = SegmentAvailable(def)
        local on = onBar[key] == true
        local title = EffectiveTitle(def)
        local lock
        if not available then
            lock = def.missing
        elseif on and #shown <= 1 then
            lock = LOCK_TEXT
        end
        rows[index] = {
            key = key,
            label = def.label,
            title = title,
            titleIsDefault = title == def.label,
            on = on,
            available = available,
            reason = (not available) and def.missing or nil,
            tip = def.tip .. ((def.clickTip and IsClickable(def)) and (" " .. def.clickTip) or ""),
            canUp = index > 1,
            canDown = index < #order,
            lock = lock,
        }
    end
    return rows
end

-- Stores `list` (cleaned, see CleanOrder) as the order; the default order is stored as nothing.
function Segments.SetOrder(list)
    local config = FS.Config
    if not (config and config.Set) then return false, "settings are not available" end
    local order = CleanOrder(list)
    if SameOrder(order, DEFAULT_ORDER) then order = nil end
    if not config.Set(KEY_ORDER, order) then return false, "settings are read-only" end
    return true
end

-- Swaps `key` with its neighbour: delta -1 moves it left on the bar, +1 right. False at either end.
function Segments.Move(key, delta)
    local order = EffectiveOrder()
    local from
    for index, other in ipairs(order) do
        if other == key then from = index end
    end
    if not from then return false, "no such segment" end
    local to = from + (delta < 0 and -1 or 1)
    if to < 1 or to > #order then return false, "already at the end" end
    order[from], order[to] = order[to], order[from]
    return Segments.SetOrder(order)
end

-- Switches a segment on or off. Refuses a segment this client cannot show, and the last one on.
function Segments.SetEnabled(key, on)
    local def = DEF_BY_KEY[key]
    if not def then return false, "no such segment" end
    local config = FS.Config
    if not (config and config.Set) then return false, "settings are not available" end
    if not SegmentAvailable(def) then return false, def.missing end
    on = on and true or false
    if not on and SettingOn(def) then
        local others = 0
        for _, other in ipairs(DEFAULT_ORDER) do
            local otherDef = DEF_BY_KEY[other]
            if other ~= key and SegmentAvailable(otherDef) and SettingOn(otherDef) then others = others + 1 end
        end
        if others == 0 then return false, LOCK_TEXT end
    end
    if not config.Set(KEY_SEG .. key, on) then return false, "settings are read-only" end
    return true
end

-- Sets a segment's title (cleaned, see CleanTitle: at most TITLE_MAX characters, "" for none). Typing the default
-- label back stores nothing. Answers true and the title as stored.
function Segments.SetTitle(key, text)
    local def = DEF_BY_KEY[key]
    if not def then return false, "no such segment" end
    local config = FS.Config
    if not (config and config.Set) then return false, "settings are not available" end
    local clean = CleanTitle(text)
    if not clean then return false, "the title must be text" end
    if not config.Set(KEY_TITLE .. key, clean) then return false, "settings are read-only" end
    return true, clean
end

-------------------------------------------------------------------------------
-- Frame assembly
-------------------------------------------------------------------------------

-- One equal-width slot: a left divider (shown on every segment but the first one on the bar, which sits flush against
-- the panel's own border), an Orbitron label, and a Mononoki value anchored to its right. Size and position are
-- applied separately by LayoutSegments, so a rescale or a settings change can redo them without recreating these
-- regions.
local function CreateSegment(bar, def)
    local seg = CreateFrame("Frame", nil, bar)

    local divider = seg:CreateTexture(nil, "OVERLAY")
    divider:SetColorTexture(COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3], 0.5)
    divider:SetPoint("TOPLEFT", seg, "TOPLEFT", 0, 0)
    divider:SetPoint("BOTTOMLEFT", seg, "BOTTOMLEFT", 0, 0)
    divider:SetWidth(DIVIDER_WIDTH)

    local labelText = seg:CreateFontString(nil, "OVERLAY")
    labelText:SetPoint("LEFT", seg, "LEFT", PAD_X, 0)
    ApplyOrbitron(labelText, 9, COLOR_POWER)
    -- One line, clipped (never wrapped) when SeatTitle gives it less room than its text.
    if labelText.SetWordWrap then labelText:SetWordWrap(false) end
    labelText:SetText(def.label)

    local valueText = seg:CreateFontString(nil, "OVERLAY")
    valueText:SetPoint("LEFT", labelText, "RIGHT", LABEL_GAP, 0)
    ApplyMono(valueText, 11, COLOR_TEXT_WHITE)

    -- Segments flagged `coins` swap the single value string for three
    -- coin+number pairs, laid left to right and anchored off the label like
    -- any other value.
    local coins
    if def.coins then
        valueText:Hide()
        coins = {}
        local previous
        for _, spec in ipairs({
            { key = "gold", color = COIN_GOLD },
            { key = "silver", color = COIN_SILVER },
            { key = "copper", color = COIN_COPPER },
        }) do
            local icon = seg:CreateTexture(nil, "OVERLAY")
            icon:SetTexture(GLOW_ROUND_TEXTURE)
            icon:SetBlendMode("ADD")
            icon:SetVertexColor(spec.color[1], spec.color[2], spec.color[3], 1)
            icon:SetSize(COIN_SIZE, COIN_SIZE)
            if previous then
                icon:SetPoint("LEFT", previous, "RIGHT", COIN_GROUP_GAP, 0)
            else
                icon:SetPoint("LEFT", labelText, "RIGHT", LABEL_GAP, 0)
            end

            local text = seg:CreateFontString(nil, "OVERLAY")
            ApplyMono(text, 11, spec.color)
            text:SetPoint("LEFT", icon, "RIGHT", COIN_TEXT_GAP, 0)

            coins[spec.key] = { icon = icon, text = text }
            previous = text
        end
    end

    -- Segments flagged `meter` get the mockup's .dbar instead of a number:
    -- 64x9, radius 5, rgba(6,3,18,.9) ground with a 40% cyan border, filled by
    -- a green -> cyan gradient with pill-rounded ends. The mockup draws RESTED
    -- and DURA this way and everything else as text.
    local meter
    if def.meter then
        local track = CreateFrame("Frame", nil, seg)
        track:SetSize(METER_WIDTH, METER_HEIGHT)
        track:SetPoint("LEFT", labelText, "RIGHT", LABEL_GAP, 0)
        local cut = FS.Theme.CHROME_CORNERS == "cut" and FS.Theme.AddCutPillCaps ~= nil
        local chamfer = cut and FS.Theme.CutSize(METER_HEIGHT) or 0
        local themeTrack = FS.Theme.themeId ~= nil and FS.Theme.themeId ~= "synth" and FS.Theme.COLOR_BAR_TRACK
        if themeTrack then METER_TRACK_FILL[1], METER_TRACK_FILL[2], METER_TRACK_FILL[3] = themeTrack[1], themeTrack[2], themeTrack[3] end
        -- the iron themes: the small plate's fill and one crisp stroke in the iron line colour, not the soft gradient border
        local mats = FS.ThemeMaterials
        if mats and mats.IronFill and mats.IronFill(track, METER_TRACK_FILL, nil, true) then
            mats.IronStroke(track, FS.Theme.COLOR_BORDER, nil, true)
        else
            AddRoundedFill(track, METER_TRACK_FILL, cut and chamfer or METER_RADIUS)
            AddGradientBorder(track, METER_TRACK_BORDER, 1, cut and chamfer or METER_RADIUS)
        end

        local fill = CreateFrame("StatusBar", nil, track)
        local fillInset = METER_INSET + (cut and chamfer or METER_FILL_RADIUS)
        fill:SetPoint("TOPLEFT", track, "TOPLEFT", fillInset, -METER_INSET)
        fill:SetPoint("BOTTOMRIGHT", track, "BOTTOMRIGHT", -fillInset, METER_INSET)
        fill:SetStatusBarTexture(FS.Theme.FLAT_TEXTURE)
        -- The theme's own fill (planks, shards...) under the green to cyan ramp, which stays the colour (nothing under Synthwave).
        if FS.FrameHelpers and FS.FrameHelpers.ThemeFill then FS.FrameHelpers.ThemeFill(fill) end
        fill:SetMinMaxValues(0, 1)
        fill:SetValue(0)

        local caps
        if cut then
            caps = FS.Theme.AddCutPillCaps(track, fill, METER_FILL_RIGHT, chamfer, METER_FILL_HEIGHT)
        else
            caps = FS.Theme.AddPillCaps(track, fill, METER_FILL_RIGHT, METER_FILL_RADIUS, METER_FILL_HEIGHT)
        end
        caps.SetShown(false)

        local texture = fill:GetStatusBarTexture()
        if texture and texture.SetGradient and CreateColor then
            texture:SetGradient("HORIZONTAL",
                CreateColor(METER_FILL_LEFT[1], METER_FILL_LEFT[2], METER_FILL_LEFT[3], 1),
                CreateColor(METER_FILL_RIGHT[1], METER_FILL_RIGHT[2], METER_FILL_RIGHT[3], 1))
            SetMeterCapColors(caps, METER_FILL_LEFT, METER_FILL_RIGHT)
        else
            fill:SetStatusBarColor(unpack(METER_FILL_RIGHT))
        end

        meter = { track = track, fill = fill, caps = caps }
        -- The number moves to the right of the meter so both read at a glance.
        valueText:ClearAllPoints()
        valueText:SetPoint("LEFT", track, "RIGHT", LABEL_GAP, 0)
    end

    local segment = {
        key = def.key,
        def = def,
        frame = seg,
        divider = divider,
        labelText = labelText,
        valueText = valueText,
        -- What sits right of the title (or at PAD_X when there is none): see SeatTitle.
        first = meter and meter.track or (coins and coins.gold.icon) or valueText,
        meter = meter,
        coins = coins,
        available = def.available,
        update = def.update,
        -- PROF's icons and their state (PROF above); nil for every other segment.
        prof = def.icons and { cells = {} } or nil,
    }
    -- LVL's skulls, counter and flash (ETA above); this also makes its strip the part SeatTitle seats after the title.
    if def.eta then ETA.Build(segment) end

    -- Segments flagged `tooltip` take the mouse and show it on hover; the rest stay click-through, as before. A segment
    -- hidden with the mouse on it gets no OnLeave, so OnHide lets go of the tooltip too.
    if def.tooltip then
        seg:EnableMouse(true)
        seg:SetScript("OnEnter", function()
            segment.hover = true
            def.tooltip(segment)
        end)
        seg:SetScript("OnLeave", function() def.tooltipHide(segment) end)
        seg:SetScript("OnHide", function() def.tooltipHide(segment) end)
    end
    -- Segments flagged `open` open their window on a left click (OpenWindow: out of combat only). PROF's icons do their own.
    if def.open and not def.icons then
        seg:EnableMouse(true)
        seg:SetScript("OnMouseUp", function(_, button)
            if button == nil or button == "LeftButton" then OpenWindow(segment) end
        end)
    end

    return segment
end

-- BAGS: bag windows are never opened by addon code (BagBar.lua: that taints the bag frames and the first item click
-- afterwards is forbidden), so the click is delegated like the deck's bag slots are: a secure button laid over the
-- segment with type="click" and clickbutton = Blizzard's stock backpack button, whose own OnClick runs from the secure
-- path. SetAttribute is protected in combat, so this runs out of combat (Init, then PLAYER_ENTERING_WORLD and
-- PLAYER_REGEN_ENABLED until it holds); a client without the stock button leaves BAGS without a click. UNVERIFIED in
-- game, like the deck slots: that the stock button's click runs while it is dimmed.
local function BindSecureClick(segment)
    local def = segment.def
    if segment.secureBound or not (def and def.secureClick) or InCombatLockdown() then return end
    local stock = _G[def.secureClick]
    if type(stock) ~= "table" or type(stock.Click) ~= "function" then return end
    local button = segment.secureButton
    if not button then
        local made, created = pcall(CreateFrame, "Button", nil, segment.frame, "SecureActionButtonTemplate")
        if not (made and created) then return end
        button = created
        button:SetAllPoints(segment.frame)
        button:RegisterForClicks("AnyUp")
        segment.secureButton = button
    end
    local set = pcall(function()
        button:SetAttribute("type", "click")
        button:SetAttribute("clickbutton", stock)
        button:SetAttribute("useOnKeyDown", false)
    end)
    if set then segment.secureBound = true end
end

local function BindSecureClicks()
    for _, segment in ipairs(segments) do BindSecureClick(segment) end
    PROF.Replay()
end

-- The STATUS slot: the bar's own divider, an Orbitron "STATUS" label like its neighbours, then a
-- bare recess frame (no fill, the bar background shows through) that the status lattice is
-- centred in (`frame.recess`, read by ForeverStatusStrip.lua).
-- Built once, hidden; LayoutSegments sizes, seats and shows it only while a strip is shown.
local link

local function CreateLink(bar)
    local frame = CreateFrame("Frame", "ForeverSTUwaveDataBarStatus", bar)

    local divider = frame:CreateTexture(nil, "OVERLAY")
    divider:SetColorTexture(COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3], 0.5)
    divider:SetPoint("TOPLEFT", frame, "TOPLEFT", 0, 0)
    divider:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", 0, 0)
    divider:SetWidth(DIVIDER_WIDTH)

    local label = frame:CreateFontString(nil, "OVERLAY")
    label:SetPoint("LEFT", frame, "LEFT", PAD_X, 0)
    ApplyOrbitron(label, 9, COLOR_POWER)
    label:SetText("STATUS")

    -- No fill of its own: the lattice sits directly on the data bar's background.
    local recess = CreateFrame("Frame", nil, frame)
    recess:SetPoint("LEFT", label, "RIGHT", LABEL_GAP, 0)

    frame.recess = recess
    frame:Hide()
    return { frame = frame, label = label, recess = recess }
end

local linkShortWarned = false

-- Physical pixels per bar unit, or nil when the client cannot say (then there is no STATUS slot:
-- a unit would not be a pixel and the lattice could not be sized).
local function PixelsPerUnit(bar)
    if type(GetPhysicalScreenSize) ~= "function" then return nil end
    local _, physH = GetPhysicalScreenSize()
    local eff = bar:GetEffectiveScale()
    if type(physH) ~= "number" or physH <= 0 or type(eff) ~= "number" or eff <= 0 then return nil end
    return eff * physH / UI_REFERENCE_HEIGHT
end

-- The slot's width and its recess width in bar units, or nil when there is no STATUS: no slot
-- built, no strip frame, the strip hidden (/fsstrip hide), or no pixel scale.
local function LinkSize(bar)
    if not link then return nil end
    local strip = _G.ForeverStatusStripFrame
    if type(strip) ~= "table" or not strip.IsShown or not strip:IsShown() then return nil end
    local ppu = PixelsPerUnit(bar)
    if not ppu then return nil end

    local footprint = type(strip.footprint) == "table" and strip.footprint or nil
    local cellsW = footprint and footprint.w or LINK_FOOTPRINT_W
    local cellsH = footprint and footprint.h or LINK_FOOTPRINT_H
    -- The 0.01 keeps float noise at the exact pixel-perfect scale (20 units = 20.0 px) from warning.
    if BAR_HEIGHT * ppu + 0.01 < cellsH + 2 and not linkShortWarned then
        linkShortWarned = true
        FS.LogDegradeOnce("databar_link_short", ("|cff22e0ffForever STUwave|r data bar: at this UI scale it is " ..
            "%.1f px tall, shorter than the %d px status strip plus its rails; the STATUS cells overhang the bar."):format(
            BAR_HEIGHT * ppu, cellsH))
    end

    local labelW = link.label:GetStringWidth()
    if type(labelW) ~= "number" or labelW <= 0 then labelW = LINK_LABEL_FALLBACK_W end
    local recessW = (cellsW + 2 * LINK_RECESS_PAD_PX) / ppu
    return PAD_X + labelW + LABEL_GAP + recessW + LINK_END_PAD_PX / ppu, recessW
end

-- Runs one segment's update under pcall; a throwing call (a present-but-
-- differently-shaped API on this client) disables and hides that segment
-- rather than spamming the tick, printing once so the cause is visible. A segment the settings hide is not read at
-- all (`shown` is false once a layout has parked it; nil before the first layout).
local function TryUpdate(segment)
    segment.fresh = false
    if not segment.available or segment.shown == false then return end
    -- while /fsperf samples, each segment's refresh is timed (Hitch.lua `Time`)
    local hitch = FS.Hitch
    local t0 = hitch and hitch.run and debugprofilestop and debugprofilestop()
    local ok, err = pcall(segment.update, segment)
    if t0 then hitch.Time("databar " .. segment.key, debugprofilestop() - t0) end
    if not ok then
        segment.available = false
        segment.failed = true
        segment.frame:Hide()
        print("|cff22e0ffForever STUwave|r databar segment '" .. segment.key ..
            "' failed: " .. tostring(err) .. " (hidden)")
    end
end

-- Whatever PROF held back in combat (a changed set of icons, a retitle that moves them) lands now: the loader calls this
-- from BindSecureClicks on PLAYER_REGEN_ENABLED and the world entries.
function PROF.Replay()
    local segment = segmentByKey.prof
    local state = segment and segment.prof
    if not state or InCombatLockdown() then return end
    if state.pending then
        TryUpdate(segment)
    elseif state.seatPending then
        PROF.Seat(segment)
    end
end

-- The widest the value part (what sits right of the title) is taken to get, so a long title the player typed is
-- clipped to what is left of the segment instead of running into it. Estimates at the font sizes above: a value of
-- a few characters, the meter, or the three coin pairs.
local VALUE_RESERVE = 40
local COIN_TEXT_RESERVE = 28
local TITLE_END_PAD = 4
local TITLE_MIN_W = 6   -- less room than this and the title is dropped (the value moves up to PAD_X)

local function BodyReserve(segment)
    local own = segment.def and segment.def.reserve
    if own then return own end
    if segment.coins then
        return 3 * (COIN_SIZE + COIN_TEXT_GAP + COIN_TEXT_RESERVE) + 2 * COIN_GROUP_GAP
    end
    if segment.meter then return METER_WIDTH + LABEL_GAP + VALUE_RESERVE end
    return VALUE_RESERVE
end

-- Seats the title and what follows it. A segment with a title keeps the original anchors (label at PAD_X, the body
-- LABEL_GAP right of it); with an empty title the label hides and the body starts at PAD_X. A title the player
-- typed that is wider than the room left in the segment (its width less BodyReserve) is cut to that room with the
-- label's own width, so it ends before the value instead of running over it, and with less room than TITLE_MIN_W it
-- is dropped like an empty one. The default title is never touched, so a bar left at its defaults lays out as it
-- always did, at any width. A segment whose `titleOff()` answers true (LVL in its counter look) shows no title at all.
-- Only regions of the segment's own frame are touched.
local function SeatTitle(segment)
    local label = segment.labelText
    local visible = segment.title ~= nil and segment.title ~= "" and not (segment.titleOff and segment.titleOff())
    local clip
    if visible and segment.titleCustom and segment.width then
        local room = segment.width - PAD_X - LABEL_GAP - BodyReserve(segment) - TITLE_END_PAD
        if room < TITLE_MIN_W then
            visible = false
        else
            local natural = label:GetStringWidth()
            if type(natural) == "number" and natural > room then clip = room end
        end
    end
    if clip then
        label:SetWidth(clip)
        segment.labelClipped = true
    elseif segment.labelClipped then
        label:SetWidth(0)   -- 0 gives the label its natural width back
        segment.labelClipped = false
    end
    label:SetShown(visible)
    if segment.titleSeated == visible then return end
    segment.titleSeated = visible
    local first = segment.first
    first:ClearAllPoints()
    if visible then
        first:SetPoint("LEFT", label, "RIGHT", LABEL_GAP, 0)
    else
        first:SetPoint("LEFT", segment.frame, "LEFT", PAD_X, 0)
    end
end

-- Puts the title the settings give on the label, then seats it.
local function ApplyTitle(segment)
    local def = DEF_BY_KEY[segment.key]
    segment.title = EffectiveTitle(def)
    segment.titleCustom = segment.title ~= def.label
    segment.labelText:SetText(segment.title)
    SeatTitle(segment)
    if segment.prof then PROF.Seat(segment) end
end

-- The segments on the bar, left to right.
local function ShownSegments()
    local list = {}
    for _, key in ipairs(ShownKeys()) do
        local segment = segmentByKey[key]
        if segment then list[#list + 1] = segment end
    end
    return list
end

-- Re-seats every segment across `bar`. Called once from Init, right after the segments are
-- built, and again from Rescale (a screen change, the strip shown or hidden, a settings change), so the build-time
-- and rescale-time formulas can never drift apart. The shown segments (see ShownKeys) get an equal share; a hidden
-- one is parked (hidden, no anchors) and not read. Without a STATUS slot that is the whole width, exactly as before;
-- with one, STATUS takes its fixed width just before TIME, or at the end when TIME is not on the bar, and the others
-- share the remainder equally.
local function LayoutSegments(bar, screenWidth)
    if #segments == 0 then return end
    local shown = ShownSegments()
    local linkWidth, recessWidth = LinkSize(bar)
    local segWidth = (screenWidth - (linkWidth or 0)) / math.max(#shown, 1)
    local x = 0   -- running offset, used only while a STATUS slot is being seated
    local function placeLink()
        link.frame:SetSize(linkWidth, BAR_HEIGHT)
        link.frame:ClearAllPoints()
        link.frame:SetPoint("TOPLEFT", bar, "TOPLEFT", x, 0)
        link.recess:SetSize(recessWidth, BAR_HEIGHT - 2)
        link.frame:Show()
        x = x + linkWidth
    end
    local linkPlaced = linkWidth == nil
    local onBar = {}
    for index, segment in ipairs(shown) do
        onBar[segment] = true
        if not linkPlaced and segment.key == "time" then
            placeLink()
            linkPlaced = true
        end
        segment.frame:SetSize(segWidth, BAR_HEIGHT)
        segment.frame:ClearAllPoints()
        -- No STATUS: the original `(index - 1) * segWidth`, bit for bit; the running offset
        -- only exists to step past the STATUS slot.
        segment.frame:SetPoint("TOPLEFT", bar, "TOPLEFT", linkWidth and x or (index - 1) * segWidth, 0)
        x = x + segWidth
        segment.divider:SetShown(index > 1)
        segment.width = segWidth
        SeatTitle(segment)
        if segment.prof then PROF.Seat(segment) end
        if not segment.shown then
            segment.shown = true
            segment.fresh = true
            segment.frame:Show()
        end
    end
    if not linkPlaced then placeLink() end
    if linkWidth == nil and link then link.frame:Hide() end
    for _, segment in ipairs(segments) do
        if not onBar[segment] and segment.shown ~= false then
            segment.shown = false
            segment.frame:ClearAllPoints()
            segment.frame:Hide()
        end
    end
end

-- A segment just put on the bar reads its value at once instead of waiting for the next tick.
local function UpdateFresh()
    for _, segment in ipairs(segments) do
        if segment.fresh then TryUpdate(segment) end
    end
end

local function UpdateAllSegments()
    for _, segment in ipairs(segments) do
        TryUpdate(segment)
    end
end

-------------------------------------------------------------------------------
-- Init
-------------------------------------------------------------------------------

local function Init()
    local bar = CreateFrame("Frame", "ForeverSTUwaveDataBar", UIParent)
    -- GetScreenWidth() at addon-load time reports a PRE-SETTLE value: the
    -- region dump caught this bar at 1377 wide on a 2151-wide screen, so it was
    -- a centred strip with visible gaps at both ends rather than a full-width
    -- bar. Same UIParent timing trap as the rest of the layout -- take the
    -- width live instead of caching it at load.
    local screenWidth = UIParent:GetWidth()
    if not screenWidth or screenWidth <= 0 then
        screenWidth = GetScreenWidth() or 1024
    end
    bar:SetSize(screenWidth, BAR_HEIGHT)
    bar:SetPoint("BOTTOM", UIParent, "BOTTOM", 0, 0)

    -- Non-secure, screen-pinned frame: raise above Blizzard's default MEDIUM
    -- strata so the bar clears the bottom action-bar art it otherwise renders
    -- behind. HIGH sits below TOOLTIP/FULLSCREEN_DIALOG, so tooltips/menus
    -- still draw over it.
    bar:SetFrameStrata("HIGH")

    -- Square-cornered panel chrome (radius 0 -- a full-width strip has no
    -- corners to round), same primitives BuildUnitFrame/BuildCastBar use.
    -- Chrome drawn directly rather than via the shared helpers.
    --
    -- Those helpers were producing a large cyan quarter-disc at each END of the
    -- bar -- confirmed by toggling this frame and diffing the same screen
    -- region: arc present when shown, gone when hidden. All three calls passed
    -- radius 0, which is meant to skip every corner piece, so something in that
    -- path still emits one at this frame's proportions. A full-width strip has
    -- no corners to round, so it needs none of that machinery: a flat fill plus
    -- four 1px rails is the whole design and cannot grow an arc.
    local fill = bar:CreateTexture(nil, "BACKGROUND")
    fill:SetAllPoints(bar)
    fill:SetColorTexture(COLOR_BG[1], COLOR_BG[2], COLOR_BG[3], COLOR_BG[4] or 1)
    if FS.Theme.BgTag then FS.Theme.BgTag("databar", fill) end

    for _, edge in ipairs({
        { "TOPLEFT", "TOPRIGHT", "h" },
        { "BOTTOMLEFT", "BOTTOMRIGHT", "h" },
    }) do
        local rail = bar:CreateTexture(nil, "BORDER")
        rail:SetColorTexture(COLOR_POWER[1], COLOR_POWER[2], COLOR_POWER[3], 0.8)
        rail:SetPoint(edge[1], bar, edge[1], 0, 0)
        rail:SetPoint(edge[2], bar, edge[2], 0, 0)
        rail:SetHeight(1)
    end

    -- Only segments this client can actually populate get built, so an unavailable API leaves the others wider
    -- rather than leaving a gap. Slots are handed out by POSITION AMONG THE SHOWN segments (see LayoutSegments), not
    -- by index in SEGMENT_DEFS: an unavailable or switched off segment reserves nothing, and the ones on the bar
    -- simply divide the full width between them.
    segments, segmentByKey = {}, {}
    for _, def in ipairs(SEGMENT_DEFS) do
        if def.available then
            local segment = CreateSegment(bar, def)
            segments[#segments + 1] = segment
            segmentByKey[def.key] = segment
            ApplyTitle(segment)
        end
    end
    link = CreateLink(bar)
    bar.linkSlot = link.frame
    LayoutSegments(bar, screenWidth)
    BindSecureClicks()

    UpdateAllSegments()

    local elapsedSinceTick = 0
    bar:SetScript("OnUpdate", function(_, elapsed)
        elapsedSinceTick = elapsedSinceTick + elapsed
        if elapsedSinceTick < REFRESH_THROTTLE then return end
        elapsedSinceTick = 0
        UpdateAllSegments()
    end)

    FS.dataBar = bar
    if FS.ModuleSwitch then FS.ModuleSwitch.MarkBuilt("m.data") end
end

-- Re-measures for a new screen width. XPBar docks flush to this bar's top
-- edge and re-derives its own width on the same callback, so a stale width
-- here would desync the "one console strip" the two bars are meant to be.
-- Also the STATUS refresh: the slot's width depends on the bar's effective scale.
--
-- In combat this is DEFERRED to PLAYER_REGEN_ENABLED: the XP bar is anchored to this bar,
-- the deck chassis to the XP bar and the chassis hosts secure buttons, so this bar is
-- restricted then and SetSize on it would be blocked. The segments are children of the
-- restricted bar, so they are deferred alongside its width only to keep the two consistent.
-- The replay re-reads the screen width, the UI scale and the strip state current THEN.
-- A /fsstrip show|hide in combat therefore moves STATUS after combat. Replay order against
-- XPBar.lua and Deck.lua does not matter: all three are anchored to each other, not sized
-- from each other.
local pendingRescale = false
local function Rescale()
    if not FS.dataBar then return end
    if InCombatLockdown() then
        pendingRescale = true
        return
    end
    pendingRescale = false
    local screenWidth = UIParent:GetWidth()
    if not screenWidth or screenWidth <= 0 then
        screenWidth = GetScreenWidth() or 1024
    end
    FS.dataBar:SetSize(screenWidth, BAR_HEIGHT)
    LayoutSegments(FS.dataBar, screenWidth)
    UpdateFresh()
end

-- /fsstrip hide|show flips the strip frame; relayout so STATUS appears or goes and the other
-- segments close up. Hooked once, as soon as the frame exists (it may load after us).
local hookedStrip
local function HookStrip()
    local strip = _G.ForeverStatusStripFrame
    if type(strip) ~= "table" or strip == hookedStrip or not strip.HookScript then return end
    hookedStrip = strip
    strip:HookScript("OnShow", Rescale)
    strip:HookScript("OnHide", Rescale)
end

-- A settings change: the order or a switch re-lays the bar out at once (deferred in combat like any other re-seat); a
-- title only retitles its segment. Registered at file scope, so a profile switch before the bar exists does nothing.
if FS.Config and FS.Config.OnChange then
    FS.Config.OnChange(KEY_ORDER, function() Rescale() end)
    for _, def in ipairs(SEGMENT_DEFS) do
        FS.Config.OnChange(KEY_SEG .. def.key, function() Rescale() end)
        FS.Config.OnChange(KEY_TITLE .. def.key, function()
            local segment = segmentByKey[def.key]
            if segment then ApplyTitle(segment) end
        end)
    end
end

-- The look of the LVL segment: it has no title in the counter look, so the title is seated again, then the segment is redrawn.
if FS.Config and FS.Config.OnChange and ETA.model then
    FS.Config.OnChange(ETA.model.LOOK_KEY, function()
        local segment = segmentByKey.eta
        if not segment then return end
        ApplyTitle(segment)
        TryUpdate(segment)
    end)
end

-- The GOLD segment is also what records this character's gold for the other characters' tooltips. With it off the
-- bar there is no tick, so the same record is kept from PLAYER_MONEY (and once at login).
local function RecordGoldOffBar()
    local gold = segmentByKey.gold
    if not (gold and gold.shown == false and HAS_GET_MONEY) then return end
    local copper = GetMoney()
    if type(copper) == "number" and not (FS.IsSecret and FS.IsSecret(copper)) then RecordGold(copper) end
end

-- The events that move a segment's value ahead of the 1 s tick (REP: UPDATE_FACTION, PROF: SKILL_LINES_CHANGED), by event.
local eventSegments = {}
for _, def in ipairs(SEGMENT_DEFS) do
    for _, event in ipairs(def.events or {}) do
        eventSegments[event] = eventSegments[event] or {}
        table.insert(eventSegments[event], def.key)
    end
end

-- Reads the segments the event is about, if they are on the bar.
local function RefreshForEvent(event)
    for _, key in ipairs(eventSegments[event]) do
        local segment = segmentByKey[key]
        if segment then TryUpdate(segment) end
    end
end

-- PLAYER_LOGIN, not file scope: UIParent:GetWidth() is the whole point of the
-- fix above, and at load it still reports the pre-settle value. PLAYER_ENTERING_WORLD
-- is the second look for a strip that was not there (or not yet shown) at login.
--
-- Module power: this frame, and so every event the bar answers, exists only with the Data bar switch on. It is made at this
-- addon's ADDON_LOADED (before PLAYER_LOGIN), so with the switch off nothing is built, listened for or drawn. The bar and the
-- XP bar beside it are one module (XPBar.lua starts the same way).
local function Start()
    local loader = CreateFrame("Frame")
    loader:RegisterEvent("PLAYER_LOGIN")
    loader:RegisterEvent("PLAYER_ENTERING_WORLD")
    loader:RegisterEvent("PLAYER_REGEN_ENABLED")
    loader:RegisterEvent("PLAYER_MONEY")

    -- A name this client refuses is skipped quietly (FrameHelpers.RegisterEvent) rather than raising at load.
    local helpers = FS.FrameHelpers
    local seen = {}
    for _, def in ipairs(SEGMENT_DEFS) do
        for _, event in ipairs(def.events or {}) do
            if not seen[event] then
                seen[event] = true
                if helpers and helpers.RegisterEvent then
                    helpers.RegisterEvent(loader, event)
                else
                    pcall(loader.RegisterEvent, loader, event)
                end
            end
        end
    end

    loader:SetScript("OnEvent", function(self, event, ...)
        -- Kills are counted whether or not LVL is on the bar, so switching it on starts from what has already been seen.
        if ETA.available and ETA.model.EVENTS[event] and ETA.model.OnEvent(event, ...) then ETA.Kill() end
        if eventSegments[event] then
            RefreshForEvent(event)
        elseif event == "PLAYER_REGEN_ENABLED" then
            if pendingRescale then Rescale() end
            BindSecureClicks()
        elseif event == "PLAYER_MONEY" then
            RecordGoldOffBar()
        elseif event == "PLAYER_LOGIN" then
            ETA.Seed()
            Init()
            HookStrip()
            RecordGoldOffBar()

            if FS.Layout.OnRescale then
                FS.Layout.OnRescale(Rescale)
            end
        elseif FS.dataBar then
            if event == "PLAYER_ENTERING_WORLD" then ETA.Seed() end
            HookStrip()
            Rescale()
            BindSecureClicks()
        end
    end)
end
local MS = FS.ModuleSwitch
if MS then MS.WhenOn("m.data", Start) else Start() end
