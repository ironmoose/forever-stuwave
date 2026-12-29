-- Forever STUwave: Loot advice
-- What a group loot roll means for the player, in plain words: the drop measured against what the player wears in that slot and
-- the best they carry in their bags for it, read only from the player's own gear (no inspect). LootRolls.lua draws the answer on
-- the roll card (a chip, a short detail, a tooltip that says why, and a PICK glow on the key it suggests).
--
--   Read(rollID) -> facts    gathers what the client says about the drop and the player's gear (nil when the drop is unreadable)
--   Judge(facts) -> advice   pure rules over those facts; nil when there is nothing to say (not gear, not a recipe, not cached)
--
-- advice = { text, color, detail, pick = "need" | "greed", tip }; `color` is a key of the loot palette (L.C).
--
-- The rules, in order:
--   * a recipe: the player has that profession -> its name, need; else NOT YOURS, greed;
--   * not gear (consumables, trade goods, quest items, bags) -> nothing;
--   * armor heavier than the player can wear -> CAN'T USE; lighter than the player's own type -> OFF ARMOR (both greed). Cloaks,
--     necks, rings, trinkets, shields and held items are exempt from the armor type check;
--   * the game has locked need (the stock key is disabled) -> CAN'T USE, greed;
--   * with the spec's weights (LootWeights.lua) and the drop's stats read: the drop's stats mostly ones the spec does not use
--     (stamina, armor and weapon damage count for no side) -> OFF SPEC, greed; otherwise the weighted stat score decides,
--     against the worn item (for rings and trinkets the lower scoring of the two) or a better scoring one the bags hold:
--     UPGRADE +n% (RING / TRINKET) at 2% or more, need; BAG HAS BETTER, greed; within 2% -> SIDE, greed; lower -> DOWNGRADE,
--     greed; an empty slot -> EMPTY SLOT, need. Hit and expertise past the spec's cap count at the capped weight, measured from
--     the player's live rating less what the replaced item gives;
--   * without stats or weights (an item with only an effect, an uncached item, a class with no table), item level decides the
--     same verdicts: UPGRADE +n at 2 levels or more, SIDE within 1, DOWNGRADE below.
--
-- The spec: the "Advice for" setting (per profile, so per character), Auto by default: the talent tree with the most points,
-- then the first spec of the class's table. A healer can pick the raid weights, a druid the bear weights, and a player can
-- score for the set they are building rather than the tree they play.
--
-- Left out on purpose: weapon skills (the game's own need lock covers most of it), set bonuses, on use and proc effects, and
-- the recipe's required skill.

local _, FS = ...

local A = {}
FS.LootAdvice = A

A.SETTING = {
    key = "loot.advice", default = true, label = "Loot roll advice",
    tip = "Each loot roll card says what the drop is for you: an upgrade over what you wear, worse than something in your bags, "
        .. "gear your class can't use, or a recipe for a profession you have. The key it suggests glows with PICK. Hover the "
        .. "chip for the reason in plain words.",
}
local Config = FS.Config
if Config and Config.RegisterDefault then Config.RegisterDefault(A.SETTING.key, A.SETTING.default) end

function A.Enabled()
    return not (Config and Config.Get) or Config.Get(A.SETTING.key) ~= false
end

A.SPEC_SETTING = {
    key = "loot.adviceSpec", default = "auto", label = "Advice for",
    tip = "The spec the loot advice scores drops for. Auto follows the talent tree you have the most points in. Pick another "
        .. "to gear a set you don't play yet, like a shadow set while you heal.",
}
if Config and Config.RegisterDefault then Config.RegisterDefault(A.SPEC_SETTING.key, A.SPEC_SETTING.default) end

local UPGRADE_AT, SIDE_WITHIN = 2, 1
-- the same bands for a stat score, in percent of the score being replaced
local UPGRADE_PCT, SIDE_PCT = 2, 2

-- The equip slots an item can go in, by its equip location. Two slots: a ring or trinket goes in either.
local SLOTS = {
    INVTYPE_HEAD = { 1 }, INVTYPE_NECK = { 2 }, INVTYPE_SHOULDER = { 3 }, INVTYPE_BODY = { 4 }, INVTYPE_CHEST = { 5 },
    INVTYPE_ROBE = { 5 }, INVTYPE_WAIST = { 6 }, INVTYPE_LEGS = { 7 }, INVTYPE_FEET = { 8 }, INVTYPE_WRIST = { 9 },
    INVTYPE_HAND = { 10 }, INVTYPE_FINGER = { 11, 12 }, INVTYPE_TRINKET = { 13, 14 }, INVTYPE_CLOAK = { 15 },
    INVTYPE_WEAPON = { 16 }, INVTYPE_2HWEAPON = { 16 }, INVTYPE_WEAPONMAINHAND = { 16 }, INVTYPE_WEAPONOFFHAND = { 17 },
    INVTYPE_SHIELD = { 17 }, INVTYPE_HOLDABLE = { 17 }, INVTYPE_RANGED = { 18 }, INVTYPE_RANGEDRIGHT = { 18 },
    INVTYPE_THROWN = { 18 }, INVTYPE_RELIC = { 18 },
}
A.SLOTS = SLOTS

-- Two items fit the same slot when they share a slot list (a robe and a chest piece, a one hand and a main hand weapon).
local function SlotKey(loc)
    local s = SLOTS[loc]
    return s and table.concat(s, ",") or nil
end
A.SlotKey = SlotKey

-- The armor types (item class 4, subclasses 1 to 4), lightest first, and the slots that are checked for them.
local ARMOR_CLASS = 4
local ARMOR_NAMES = { "cloth", "leather", "mail", "plate" }
local ARMOR_SLOTS = { INVTYPE_HEAD = true, INVTYPE_SHOULDER = true, INVTYPE_CHEST = true, INVTYPE_ROBE = true,
    INVTYPE_WAIST = true, INVTYPE_LEGS = true, INVTYPE_FEET = true, INVTYPE_WRIST = true, INVTYPE_HAND = true }
-- The proficiency spells, heaviest first (Plate Mail, Mail, Leather, Cloth).
local ARMOR_SPELLS = { { 4, 750 }, { 3, 8737 }, { 2, 9077 }, { 1, 9078 } }
-- When the spells cannot be read: the class's armor type, and the level its heavier type is learned at.
local ARMOR_BY_CLASS = { WARRIOR = { 3, 4 }, PALADIN = { 3, 4 }, HUNTER = { 2, 3 }, SHAMAN = { 2, 3 }, ROGUE = { 2 },
    DRUID = { 2 }, PRIEST = { 1 }, MAGE = { 1 }, WARLOCK = { 1 } }
local HEAVIER_AT = 40

local RECIPE_CLASS = 9

local function Try(fn, ...)
    if type(fn) ~= "function" then return nil end
    local ok, a, b, c, d, e, f, g, h, i, j, k, l, m = pcall(fn, ...)
    if not ok then return nil end
    return a, b, c, d, e, f, g, h, i, j, k, l, m
end

local function Plain(v)
    if type(_G.issecretvalue) == "function" and _G.issecretvalue(v) then return nil end
    return v
end

-------------------------------------------------------------------------------
-- Reading the client
-------------------------------------------------------------------------------

-- equip location, item class, subclass, subclass name
local function Instant(link)
    local api = _G.C_Item
    local fn = type(api) == "table" and api.GetItemInfoInstant or _G.GetItemInfoInstant
    local _, _, subName, loc, _, class, sub = Try(fn, link)
    return Plain(loc), Plain(class), Plain(sub), Plain(subName)
end

local function Info(link)
    local api = _G.C_Item
    return Try(type(api) == "table" and api.GetItemInfo or _G.GetItemInfo, link)
end

local function ItemLevel(link)
    local api = _G.C_Item
    local fn = type(api) == "table" and api.GetDetailedItemLevelInfo or _G.GetDetailedItemLevelInfo
    local lvl = Plain(Try(fn, link))
    if type(lvl) == "number" and lvl > 0 then return lvl end
    lvl = Plain(select(4, Info(link)))
    return type(lvl) == "number" and lvl > 0 and lvl or nil
end

local function MinLevel(link)
    local lvl = Plain(select(5, Info(link)))
    return type(lvl) == "number" and lvl or 0
end

local function Known(spell)
    local v = Try(_G.IsPlayerSpell, spell)
    if v == nil then v = Try(_G.IsSpellKnown, spell) end
    return Plain(v)
end

-- The heaviest armor type the player can wear (1 cloth .. 4 plate), nil when unknown.
function A.ArmorMax()
    local any = false
    for _, pair in ipairs(ARMOR_SPELLS) do
        local v = Known(pair[2])
        if v ~= nil then any = true end
        if v == true then return pair[1] end
    end
    if any then return nil end
    local _, class = Try(_G.UnitClass, "player")
    local row = ARMOR_BY_CLASS[Plain(class)]
    if not row then return nil end
    local level = Plain(Try(_G.UnitLevel, "player")) or 1
    return (row[2] and level >= HEAVIER_AT) and row[2] or row[1]
end

-- name (lower case) -> skill, for every profession the player has
function A.Professions()
    local out = {}
    local list = { Try(_G.GetProfessions) }
    for i = 1, 6 do
        local idx = Plain(list[i])
        if idx then
            local name, _, skill = Try(_G.GetProfessionInfo, idx)
            name = Plain(name)
            if type(name) == "string" then out[name:lower()] = Plain(skill) or 0 end
        end
    end
    return out
end

-------------------------------------------------------------------------------
-- The spec and the stats
-------------------------------------------------------------------------------

local function ClassToken()
    local _, class = Try(_G.UnitClass, "player")
    return Plain(class)
end

-- this class's spec entries from LootWeights, in table order (empty when the class has none)
function A.Specs()
    local W = FS.LootWeights
    local list = W and W.CLASSES and W.CLASSES[ClassToken()]
    return type(list) == "table" and list or {}
end

-- the points in each talent tree, nil when the client shows none
local function TabPoints()
    local api = _G.C_SpecializationInfo
    local specFn = type(api) == "table" and api.GetSpecializationInfo or nil
    local pts = {}
    for i = 1, 3 do
        local points
        if specFn then points = Plain(select(7, Try(specFn, i))) end
        if type(points) ~= "number" and type(_G.GetTalentTabInfo) == "function" then
            local a, b, c, _, e = Try(_G.GetTalentTabInfo, i)
            -- Classic layout: name, icon, points. Retail layout: id, name, description, icon, points.
            if type(a) == "number" and type(b) == "string" then points = Plain(e) else points = Plain(c) end
        end
        if type(points) ~= "number" then return nil end
        pts[i] = points
    end
    return pts
end

-- What Auto picks: the first entry for the tree with the most points, else the class's first entry.
function A.AutoSpec()
    local list = A.Specs()
    local pts = TabPoints()
    local best, most = nil, 0
    for i = 1, pts and #pts or 0 do
        if pts[i] > most then best, most = i, pts[i] end
    end
    if best then
        for _, e in ipairs(list) do
            if e.tab == best then return e end
        end
    end
    return list[1]
end

-- the spec to score for, and whether Auto chose it; nil when the class has no weights
function A.Spec()
    local list = A.Specs()
    local choice = Config and Config.Get and Config.Get(A.SPEC_SETTING.key)
    if choice and choice ~= "auto" then
        for _, e in ipairs(list) do
            if e.key == choice then return e, false end
        end
    end
    local e = A.AutoSpec()
    return e, true
end

-- The setting's dropdown: Auto (naming what it picks), then every spec of the class.
function A.SpecItems()
    local auto = A.AutoSpec()
    local items = { { value = "auto", text = auto and ("Auto (" .. auto.name .. ")") or "Auto" } }
    for _, e in ipairs(A.Specs()) do items[#items + 1] = { value = e.key, text = e.name } end
    return items
end

function A.SpecText(value)
    for _, item in ipairs(A.SpecItems()) do
        if item.value == value then return item.text end
    end
    return A.SpecItems()[1].text
end

-- GetItemStats key -> stat code, built once from LootWeights
local codeOf, codeFrom
local function CodeOf()
    local W = FS.LootWeights
    if not (W and W.STAT_KEYS) then return nil end
    if codeOf and codeFrom == W then return codeOf end
    codeOf, codeFrom = {}, W
    for code, keys in pairs(W.STAT_KEYS) do
        -- the weapon dps key feeds DPS, DPSOH or DPSRNG by the slot (Stats): map it to DPS here
        if code ~= "DPSOH" and code ~= "DPSRNG" then
            for _, key in ipairs(keys) do codeOf[key] = code end
        end
    end
    return codeOf
end

-- weapon dps by the slot the weapon goes in
local DPS_CODE = { INVTYPE_WEAPONOFFHAND = "DPSOH", INVTYPE_RANGED = "DPSRNG", INVTYPE_RANGEDRIGHT = "DPSRNG",
    INVTYPE_THROWN = "DPSRNG" }

-- stat code -> amount for an item, nil when the client gives no stat table. `loc` is the item's equip location (weapon dps).
function A.Stats(link, loc)
    local map = CodeOf()
    if not map then return nil end
    local api = _G.C_Item
    local fn = type(api) == "table" and api.GetItemStats or _G.GetItemStats
    local t = Try(fn, link)
    if type(t) ~= "table" then return nil end
    local out = {}
    for key, v in pairs(t) do
        local code = map[key]
        v = Plain(v)
        if code == "DPS" then code = DPS_CODE[loc] or "DPS" end
        if code and type(v) == "number" then out[code] = (out[code] or 0) + v end
    end
    -- a healing item with no damage line of its own still gives its share as spell damage
    local W = FS.LootWeights
    if out.HEAL and not out.SDMG and type(W.HEAL_TO_DAMAGE) == "number" then out.SDMG = out.HEAL * W.HEAL_TO_DAMAGE end
    return out
end

-- The player's hit and expertise in percent, for the codes the spec caps. Hit is the gear rating's bonus plus talents.
local function Have(spec)
    local caps = spec and spec.caps
    if type(caps) ~= "table" then return nil end
    local out = {}
    for code in pairs(caps) do
        local index, extra
        if code == "HIT" then
            local spell = spec.role == "caster" or spec.role == "healer"
            index = spell and _G.CR_HIT_SPELL or (spec.role == "ranged" and _G.CR_HIT_RANGED or _G.CR_HIT_MELEE)
            extra = Plain(Try(spell and _G.GetSpellHitModifier or _G.GetHitModifier))
        elseif code == "EXP" then
            index = _G.CR_EXPERTISE
        end
        local pct = index and Plain(Try(_G.GetCombatRatingBonus, index))
        if type(pct) == "number" then out[code] = pct + (type(extra) == "number" and extra or 0) end
    end
    return out
end

local function Bags()
    local api = _G.C_Container
    local slots = type(api) == "table" and api.GetContainerNumSlots or _G.GetContainerNumSlots
    local linkOf = type(api) == "table" and api.GetContainerItemLink or _G.GetContainerItemLink
    local out = {}
    for bag = 0, (_G.NUM_BAG_SLOTS or 4) do
        for slot = 1, Plain(Try(slots, bag)) or 0 do
            local link = Plain(Try(linkOf, bag, slot))
            if link then out[#out + 1] = link end
        end
    end
    return out
end

-- Everything Judge needs, or nil when the client gives nothing for the roll.
function A.Read(rollID)
    if Plain(rollID) == nil then return nil end
    local link = Plain(Try(_G.GetLootRollItemLink, rollID))
    if not link then return nil end
    local _, _, _, _, _, canNeed, canGreed = Try(_G.GetLootRollItemInfo, rollID)
    return A.ReadLink(link, canNeed, canGreed)
end

-- The same facts for any item link (a vendor's item): canNeed and canGreed default to true.
function A.ReadLink(link, canNeed, canGreed)
    if type(link) ~= "string" then return nil end
    local loc, class, sub, subName = Instant(link)
    local facts = { loc = loc, class = class, sub = sub, subName = subName, ilvl = ItemLevel(link),
        canNeed = Plain(canNeed) ~= false, canGreed = Plain(canGreed) ~= false }
    if class == RECIPE_CLASS then
        facts.professions = A.Professions()
        return facts
    end
    local slots = loc and SLOTS[loc]
    if not slots then return facts end
    facts.armorMax = A.ArmorMax()
    local spec, auto = A.Spec()
    if spec then
        facts.spec, facts.specAuto = spec, auto
        facts.stats = A.Stats(link, loc)
        facts.have = Have(spec)
        -- the class's other specs, for the off spec hint
        facts.others, facts.haveBy = {}, {}
        for _, e in ipairs(A.Specs()) do
            if e ~= spec and e.tab ~= spec.tab then
                facts.others[#facts.others + 1] = e
                facts.haveBy[e] = Have(e)
            end
        end
    end
    -- a two hander fills both hands: an off hand item has nothing to be measured against while one is worn, and a two hander
    -- is measured against both hands together
    local TWO = "INVTYPE_2HWEAPON"
    local main = Plain(Try(_G.GetInventoryItemLink, "player", 16))
    local off = Plain(Try(_G.GetInventoryItemLink, "player", 17))
    if slots[1] == 17 and main and not off and Instant(main) == TWO then facts.hands = "both full" end
    if loc ~= TWO then off = nil end
    if off then facts.hands = "two worn" end
    local scored = facts.stats ~= nil
    facts.worn = {}
    if scored then facts.wornStats = {} end
    for i, s in ipairs(slots) do
        local w = Plain(Try(_G.GetInventoryItemLink, "player", s))
        facts.worn[i] = w and (ItemLevel(w) or 0) or false
        if scored then
            local st = w and A.Stats(w, loc)
            local ost = off and A.Stats(off, SLOTS[Instant(off)] == SLOTS.INVTYPE_WEAPON and "INVTYPE_WEAPONOFFHAND" or Instant(off))
            if ost then
                local both = {}
                for code, v in pairs(st or {}) do both[code] = v end
                for code, v in pairs(ost) do both[code] = (both[code] or 0) + v end
                w, st = w or off, both
            end
            facts.wornStats[i] = (not w) and false or st
            if w and not st then scored = false; facts.wornStats = nil end
        end
    end
    if scored then facts.bagStats = {} end
    local level = Plain(Try(_G.UnitLevel, "player")) or 1
    local key = SlotKey(loc)
    for _, b in ipairs(Bags()) do
        local bloc, bclass, bsub = Instant(b)
        if SlotKey(bloc) == key and (bloc == TWO) == (loc == TWO) and MinLevel(b) <= level
            and not (bclass == ARMOR_CLASS and ARMOR_SLOTS[bloc] and facts.armorMax and bsub and bsub >= 1 and bsub <= 4
                and bsub ~= facts.armorMax) then
            local lvl = ItemLevel(b)
            if lvl and (not facts.bag or lvl > facts.bag) then facts.bag = lvl end
            local st = scored and A.Stats(b, bloc)
            if st then facts.bagStats[#facts.bagStats + 1] = st end
        end
    end
    return facts
end

-------------------------------------------------------------------------------
-- The rules
-------------------------------------------------------------------------------

local function Signed(n) return (n >= 0 and "+" or "-") .. math.abs(n) end

local NEED, GREED = "need", "greed"

-- stats every item carries whatever it is for: they never mark an item as for or against a spec
local NEUTRAL = { STA = true, ARMOR = true, DPS = true }
local STAT_NAMES = { STR = "str", AGI = "agi", STA = "sta", INT = "int", SPI = "spi", AP = "ap", RAP = "rap", SP = "sp",
    HEAL = "heal", SDMG = "spell dmg", FIRE = "fire", FROST = "frost", SHADOW = "shadow", ARCANE = "arcane", NATURE = "nature",
    HOLY = "holy", CRIT = "crit", HIT = "hit", HASTE = "haste", EXP = "exp", ARP = "arp", SPEN = "pierce", DEF = "def",
    DODGE = "dodge", PARRY = "parry", BLOCK = "block", BV = "block val", MP5 = "mp5", HP5 = "hp5", ARMOR = "armor", DPS = "dps" }
A.STAT_NAMES = STAT_NAMES

local function Amount(n)
    if n == math.floor(n) then return tostring(n) end
    return ("%.1f"):format(n)
end

-- The weighted score of a stat table for a spec. `base` is the capped stats' percent the player would have without this
-- slot's item: rating that would land past the cap counts at the cap's `over` weight.
local function Score(stats, spec, base)
    local W = FS.LootWeights
    local per = W and W.RATING_PER_PCT or {}
    local total = 0
    for code, v in pairs(stats) do
        local w = spec.w[code]
        if w then
            local cap = spec.caps and spec.caps[code]
            local have = base and base[code]
            if cap and cap.pct and type(have) == "number" and per[code] then
                -- the rating in each band: below pct at w, pct to pct2 at over, past pct2 at over2
                local left = v
                local at = have * per[code]
                local bands = { { cap.pct * per[code], w }, { cap.pct2 and cap.pct2 * per[code] or math.huge, cap.over or 0 },
                    { math.huge, cap.over2 or cap.over or 0 } }
                for _, band in ipairs(bands) do
                    if left <= 0 then break end
                    local room = math.max(0, band[1] - at)
                    local part = math.min(left, room)
                    total = total + part * band[2]
                    left, at = left - part, at + part
                end
            else
                total = total + v * w
            end
        end
    end
    return total
end
A.Score = Score

-- the capped stats' percent once the item holding `stats` comes off
local function Without(have, stats)
    if not have then return nil end
    local W = FS.LootWeights
    local per = W and W.RATING_PER_PCT or {}
    local out = {}
    for code, pct in pairs(have) do out[code] = pct - ((stats and stats[code] or 0) / (per[code] or 1)) end
    return out
end

-- "+12 sp -8 spi": the two stats that move the score most, from `from` to `to`
local function Diff(to, from, spec)
    local rows = {}
    local seen = {}
    for _, t in ipairs({ to, from or {} }) do
        for code in pairs(t) do
            if not seen[code] then
                seen[code] = true
                local d = (to[code] or 0) - ((from or {})[code] or 0)
                local w = spec.w[code] or 0
                if d ~= 0 and w ~= 0 then rows[#rows + 1] = { code = code, d = d, impact = math.abs(d * w) } end
            end
        end
    end
    table.sort(rows, function(a, b) if a.impact ~= b.impact then return a.impact > b.impact end return a.code < b.code end)
    local parts = {}
    for i = 1, math.min(2, #rows) do
        local r = rows[i]
        parts[#parts + 1] = (r.d > 0 and "+" or "-") .. Amount(math.abs(r.d)) .. " " .. (STAT_NAMES[r.code] or r.code:lower())
    end
    return #parts > 0 and table.concat(parts, " ") or "same stats"
end

local function Off(stats, spec)
    local off = {}
    for _, code in ipairs(spec.off or {}) do off[code] = true end
    local offPts, onPts, names = 0, 0, {}
    for code, v in pairs(stats) do
        if off[code] and v > 0 then
            offPts = offPts + v
            names[#names + 1] = code
        elseif not NEUTRAL[code] and (spec.w[code] or 0) > 0 then
            onPts = onPts + v
        end
    end
    if offPts > 0 and offPts >= onPts then
        table.sort(names, function(a, b) return (stats[a] or 0) > (stats[b] or 0) end)
        local words = {}
        for i = 1, math.min(2, #names) do words[i] = STAT_NAMES[names[i]] or names[i]:lower() end
        return table.concat(words, ", ")
    end
end

local OffSpecHint
-- The stat score verdicts, nil when the facts cannot be scored (then item level decides).
local function JudgeStats(f, slots, spec)
    local stats = f.stats
    spec = spec or f.spec
    if not (spec and type(spec.w) == "table" and stats and f.wornStats) then return nil end
    local have = (f.haveBy and f.haveBy[spec]) or (spec == f.spec and f.have) or nil
    local who = spec.name .. (f.specAuto and " (auto, from your talents)" or "")
    local offWords = Off(stats, spec)
    if offWords then
        return { text = "OFF SPEC", color = "steel", detail = offWords, pick = GREED,
            tip = "Its " .. offWords .. " are for another spec, not " .. who .. ". Greed it, or set the spec you gear for "
                .. "under Loot roll advice in /fsconfig." }
    end
    local any = false
    for code in pairs(stats) do
        if (spec.w[code] or 0) ~= 0 then any = true break end
    end
    if not any then return nil end
    local two = #slots == 2
    -- the worn item to measure against: the lower scoring of two, or the empty slot
    local worn, wornScore
    for _, w in ipairs(f.wornStats) do
        if w == false then worn, wornScore = false, nil break end
        local sc = Score(w, spec, Without(have, w))
        if worn == nil or sc < wornScore then worn, wornScore = w, sc end
    end
    local base, baseScore, fromBag = worn, wornScore, false
    for _, b in ipairs(f.bagStats or {}) do
        local sc = Score(b, spec, Without(have, worn or nil))
        if baseScore == nil or sc > baseScore then base, baseScore, fromBag = b, sc, true end
    end
    local drop = Score(stats, spec, Without(have, worn or nil))
    if fromBag and baseScore >= drop then
        return { text = "BAG HAS BETTER", color = "amber", detail = Diff(base, stats, spec), pick = GREED,
            tip = "You already carry one that scores higher for " .. who .. ". Equip that and greed this." }
    end
    if worn == false and not fromBag then
        return { text = "EMPTY SLOT", color = "green", detail = "nothing worn", pick = NEED, up = 0,
            tip = "You have nothing in that slot. Anything is an upgrade, need is fair." }
    end
    local delta = drop - baseScore
    local pct = baseScore > 0 and math.floor(delta / baseScore * 100 + 0.5) or nil
    local detail = Diff(stats, base, spec)
    local than = fromBag and "the best one in your bags" or (two and "the weaker of your two" or "what you wear")
    if (pct and pct >= UPGRADE_PCT) or (not pct and delta > 0) then
        local label = f.loc == "INVTYPE_FINGER" and "RING" or (f.loc == "INVTYPE_TRINKET" and "TRINKET" or "UPGRADE")
        return { text = label .. (pct and (" +" .. pct .. "%") or ""), color = "green", detail = detail, pick = NEED, up = pct or 0,
            tip = "For " .. who .. " its stats beat " .. than .. (pct and (" by " .. pct .. "%") or "") .. ". Need is fair." }
    elseif not pct or pct > -SIDE_PCT then
        return { text = "SIDE " .. ((pct or 0) >= 0 and "+" or "") .. (pct or 0) .. "%", color = "amber", detail = detail,
            pick = GREED, tip = "For " .. who .. " it is about the same as " .. than .. ". Let someone it helps more need it." }
    end
    return { text = "DOWNGRADE " .. pct .. "%", color = "steel", detail = detail, pick = GREED,
        tip = "For " .. who .. " " .. than .. " scores higher. Greed it for the vendor gold." }
end

-- When the verdict is not an upgrade for the spec scored, an upgrade for another spec of the class is named in the detail
-- and the tip. The key stays GREED: a main spec need comes first, so asking the group is the player's call.
OffSpecHint = function(f, slots, adv)
    if adv.pick == NEED then return adv end
    local best, bestUp
    for _, e in ipairs(f.others or {}) do
        local alt = JudgeStats(f, slots, e)
        if alt and alt.pick == NEED and alt.up and (not best or alt.up > bestUp) then best, bestUp = e, alt.up end
    end
    if not best then return adv end
    local gain = bestUp > 0 and (" +" .. bestUp .. "%") or ""
    adv.detail = "up for " .. best.name:lower() .. gain
    adv.alt, adv.altName, adv.altUp = best.key, best.name, bestUp
    adv.tip = adv.tip .. " For " .. best.name .. " it is an upgrade" .. (bestUp > 0 and (" (" .. bestUp .. "%)") or "")
        .. ". Main spec rolls come first: ask the group before you need it for an off spec. Right click to score for "
        .. best.name .. "."
    return adv
end

function A.Judge(f)
    if type(f) ~= "table" then return nil end
    if f.class == RECIPE_CLASS then
        local prof = type(f.subName) == "string" and f.subName or nil
        if not prof then return nil end
        local skill = f.professions and f.professions[prof:lower()]
        if skill then
            return { text = prof:upper(), color = "cyan", detail = "skill " .. skill, pick = NEED,
                tip = "You have " .. prof .. ". Need is fair for a pattern of a profession you have." }
        end
        return { text = "NOT YOURS", color = "steel", detail = "no " .. prof:lower(), pick = GREED,
            tip = "You don't have " .. prof .. ". A " .. prof:lower() .. " player in the group should get it." }
    end
    local slots = f.loc and SLOTS[f.loc]
    if not slots then return nil end
    if f.class == ARMOR_CLASS and ARMOR_SLOTS[f.loc] and f.armorMax and f.sub and f.sub >= 1 and f.sub <= 4 then
        local it, you = ARMOR_NAMES[f.sub], ARMOR_NAMES[f.armorMax]
        if f.sub > f.armorMax then
            return { text = "CAN'T USE", color = "red", detail = it .. ", you wear " .. you, pick = GREED,
                tip = "You can't wear " .. it .. " yet. Needing gear you can't use is ninja looting." }
        elseif f.sub < f.armorMax then
            return { text = "OFF ARMOR", color = "steel", detail = it .. ", you wear " .. you, pick = GREED,
                tip = "You can wear it, but your class wears " .. you .. ". Leave it for a " .. it .. " wearer." }
        end
    end
    if not f.canNeed then
        return { text = "CAN'T USE", color = "red", detail = "need is locked", pick = GREED,
            tip = "The game won't let you need this, your class can't use it. Greed it for the vendor gold." }
    end
    if f.hands == "both full" then return nil end
    local scored = JudgeStats(f, slots)
    if scored then return OffSpecHint(f, slots, scored) end
    local drop = f.ilvl
    if not drop or f.hands then return nil end
    local two = #slots == 2
    local worn
    for _, w in ipairs(f.worn or {}) do
        if w == false then worn = false break end
        if worn == nil or w < worn then worn = w end
    end
    local bag = f.bag
    local base = worn or 0
    if bag and bag > base then
        if bag >= drop then
            return { text = "BAG HAS BETTER", color = "amber", pick = GREED,
                detail = (worn and ("worn " .. worn .. ", ") or "") .. "bag " .. bag,
                tip = "You already carry a better one (item level " .. bag .. "). Equip that and greed this." }
        end
        base = bag
    end
    if worn == false and not (bag and bag > 0) then
        return { text = "EMPTY SLOT", color = "green", detail = "nothing worn", pick = NEED,
            tip = "You have nothing in that slot. Anything is an upgrade, need is fair." }
    end
    local delta = drop - base
    local from = (bag and bag == base) and ("bag " .. bag) or (two and ("weaker " .. base) or ("worn " .. base))
    if delta >= UPGRADE_AT then
        local label = f.loc == "INVTYPE_FINGER" and "RING" or (f.loc == "INVTYPE_TRINKET" and "TRINKET" or "UPGRADE")
        return { text = label .. " " .. Signed(delta), color = "green", detail = from, pick = NEED,
            tip = two and ("Better than the weaker of your two (item level " .. base .. "). Need is fair.")
                or ("It beats what you wear and what you carry (item level " .. base .. "). Need is fair.") }
    elseif delta >= -SIDE_WITHIN then
        return { text = "SIDE " .. Signed(delta), color = "amber", detail = from, pick = GREED,
            tip = "About the same as yours (item level " .. base .. "). Let someone it helps more need it." }
    end
    return { text = "DOWNGRADE " .. Signed(delta), color = "steel", detail = from, pick = GREED,
        tip = "What you have is better (item level " .. base .. "). Greed it for the vendor gold." }
end

-- The advice for an item link outside a roll (the vendor list), nil while the advice setting is off.
function A.ForLink(link)
    if not A.Enabled() then return nil end
    local ok, advice = pcall(function() return A.Judge(A.ReadLink(link)) end)
    return ok and advice or nil
end

function A.For(rollID)
    if not A.Enabled() then return nil end
    local ok, advice = pcall(function() return A.Judge(A.Read(rollID)) end)
    return ok and advice or nil
end
