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
--   * item level decides the rest, against the worn item (for rings and trinkets the weaker of the two) or, when the bags hold a
--     better one the player can equip now, against that: UPGRADE +n (or RING +n / TRINKET +n) at 2 or more, need; a better one in
--     the bags -> BAG HAS BETTER, greed; within 1 -> SIDE, greed; 2 or more below -> DOWNGRADE -n, greed; an empty slot -> EMPTY
--     SLOT, need.
--
-- Left out on purpose: stats (a caster item for a melee class reads as an upgrade when its level is higher), weapon skills (the
-- game's own need lock covers most of it) and the recipe's required skill.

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

local UPGRADE_AT, SIDE_WITHIN = 2, 1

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

local function ItemLevel(link)
    local api = _G.C_Item
    local fn = type(api) == "table" and api.GetDetailedItemLevelInfo or _G.GetDetailedItemLevelInfo
    local lvl = Plain(Try(fn, link))
    if type(lvl) == "number" and lvl > 0 then return lvl end
    lvl = Plain(select(4, Try(_G.GetItemInfo, link)))
    return type(lvl) == "number" and lvl > 0 and lvl or nil
end

local function MinLevel(link)
    local lvl = Plain(select(5, Try(_G.GetItemInfo, link)))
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
    facts.worn = {}
    for i, s in ipairs(slots) do
        local w = Plain(Try(_G.GetInventoryItemLink, "player", s))
        facts.worn[i] = w and (ItemLevel(w) or 0) or false
    end
    local level = Plain(Try(_G.UnitLevel, "player")) or 1
    local key = SlotKey(loc)
    for _, b in ipairs(Bags()) do
        local bloc, bclass, bsub = Instant(b)
        if SlotKey(bloc) == key and MinLevel(b) <= level
            and not (bclass == ARMOR_CLASS and ARMOR_SLOTS[bloc] and facts.armorMax and bsub and bsub >= 1 and bsub <= 4
                and bsub ~= facts.armorMax) then
            local lvl = ItemLevel(b)
            if lvl and (not facts.bag or lvl > facts.bag) then facts.bag = lvl end
        end
    end
    return facts
end

-------------------------------------------------------------------------------
-- The rules
-------------------------------------------------------------------------------

local function Signed(n) return (n >= 0 and "+" or "-") .. math.abs(n) end

local NEED, GREED = "need", "greed"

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
    local drop = f.ilvl
    if not drop then return nil end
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

function A.For(rollID)
    if not A.Enabled() then return nil end
    local ok, advice = pcall(function() return A.Judge(A.Read(rollID)) end)
    return ok and advice or nil
end
