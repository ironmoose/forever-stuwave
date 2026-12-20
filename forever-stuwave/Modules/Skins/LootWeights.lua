-- Forever STUwave: loot weights
-- Per spec stat weights for scoring a gear drop: score = the sum of (item stat x weight). Plain data, no logic. Level 60 values;
-- the research's leveling adjustments are not stored. Each number's source tag and every conversion is in the loot-weights-FINAL
-- research note under docs/research.
--
--   * One unit everywhere: a weight per stat point, ratings per rating point (never per 1 percent), the spec's main stat = 1.00
--     (Strength, Agility, Spell Power, Healing or Stamina). A percent figure becomes a rating figure through RATING_PER_PCT.
--   * w: stat code -> weight. A code that is absent counts 0.
--   * caps: a stat whose weight falls once the character has enough of it. HIT and EXP: w[code] applies while the character's total
--     percent (gear, talents and race, as the character sheet shows it) is below pct, `over` from pct up to pct2, `over2` from pct2
--     up (pct2 and over2 only where a second step exists). DEF: the same with `skill`, the total Defense skill (base plus gear);
--     440 makes a raid boss unable to crit.
--   * off: stats that mark an item as not for the spec. A stat that has a weight is never in off. HEAL sits in every damage spec's
--     off list on purpose (Protection Paladin excepted, it weights HEAL): a healing item prints its HEAL_TO_DAMAGE share as a
--     Spell Damage line (which is scored) and is still healing gear. For the mirror reason no healer lists SDMG.
--   * DPS = weapon DPS of a main hand weapon, a two-hander or any other single weapon; DPSOH an off-hand weapon; DPSRNG a ranged
--     slot weapon (a wand for the cloth casters). All three read the same item key: the consumer applies the code the slot calls for.
--   * tab = the talent tree, in the client's order (the same order as FS.Role.TREES). The first entry with a tab is what Auto picks;
--     a later entry with the same tab is a raid profile (healers) or another build of that tree.
--   * The entry comments cite the three loot-weights research notes (warrior-paladin-shaman, priest-mage-warlock, rogue-hunter-druid)
--     by section, and name every stat that is a guess.
--   * Item keys are what C_Item.GetItemStats returns, unverified in game: one /dump of a spell item and one of a weapon settles
--     which spellings a code needs.

local _, FS = ...

local W = {}
FS.LootWeights = W

-- rating points per 1 percent, shared by every class and every level (client data; haste and expertise per the client's
-- own stat glossary). ARP is the sim constant: the stat is on no item.
W.RATING_PER_PCT = { HIT = 10, CRIT = 14, HASTE = 10, EXP = 10, DODGE = 12, PARRY = 15, BLOCK = 5, ARP = 10 }

-- healing power that also counts as spell damage: one third of it (Wowhead's Holy Priest guide and SenseOS's stats guide
-- both say so; the engine's own stat table is not read yet). An item that prints healing prints that third as its own Spell
-- Damage line: score the printed line, and add HEAL * HEAL_TO_DAMAGE only when the item has healing and no damage line.
W.HEAL_TO_DAMAGE = 1 / 3

-- Spell piercing counts only when the character's total (gear plus talents) is at least this; each point above it is scored
-- at the spec's SPEN weight, each point below it at 0. Damage over time ticks get nothing from it.
W.SPEN_MIN = 6

-- stat code -> the C_Item.GetItemStats keys that feed it (several keys may feed one code: spellings of the same stat, summed;
-- ARMOR is the exception, base armor and bonus armor are two stats that add)
W.STAT_KEYS = {
    STR = { "ITEM_MOD_STRENGTH_SHORT" },
    AGI = { "ITEM_MOD_AGILITY_SHORT" },
    STA = { "ITEM_MOD_STAMINA_SHORT" },
    INT = { "ITEM_MOD_INTELLECT_SHORT" },
    SPI = { "ITEM_MOD_SPIRIT_SHORT" },
    AP = { "ITEM_MOD_ATTACK_POWER_SHORT", "ITEM_MOD_MELEE_ATTACK_POWER_SHORT" },
    RAP = { "ITEM_MOD_RANGED_ATTACK_POWER_SHORT" },
    -- Spell Power counts for damage and healing; Spell Damage Done and Spell Healing Done are the single purpose lines
    SP = { "ITEM_MOD_SPELL_POWER_SHORT", "ITEM_MOD_SPELL_POWER" },
    HEAL = { "ITEM_MOD_SPELL_HEALING_DONE_SHORT", "ITEM_MOD_SPELL_HEALING_DONE" },
    SDMG = { "ITEM_MOD_SPELL_DAMAGE_DONE_SHORT", "ITEM_MOD_SPELL_DAMAGE_DONE" },
    -- school lines; Holy is on the global strings but unconfirmed on gear
    FIRE = { "ITEM_MOD_FIRE_DAMAGE_DONE_SHORT", "ITEM_MOD_FIRE_DAMAGE_DONE" },
    FROST = { "ITEM_MOD_FROST_DAMAGE_DONE_SHORT", "ITEM_MOD_FROST_DAMAGE_DONE" },
    SHADOW = { "ITEM_MOD_SHADOW_DAMAGE_DONE_SHORT", "ITEM_MOD_SHADOW_DAMAGE_DONE" },
    ARCANE = { "ITEM_MOD_ARCANE_DAMAGE_DONE_SHORT", "ITEM_MOD_ARCANE_DAMAGE_DONE" },
    NATURE = { "ITEM_MOD_NATURE_DAMAGE_DONE_SHORT", "ITEM_MOD_NATURE_DAMAGE_DONE" },
    HOLY = { "ITEM_MOD_HOLY_DAMAGE_DONE_SHORT", "ITEM_MOD_HOLY_DAMAGE_DONE" },
    CRIT = { "ITEM_MOD_CRIT_RATING_SHORT" },
    HIT = { "ITEM_MOD_HIT_RATING_SHORT" },
    HASTE = { "ITEM_MOD_HASTE_RATING_SHORT" },
    EXP = { "ITEM_MOD_EXPERTISE_RATING_SHORT" },
    -- armor piercing: only the global string exists, no item in the client carries it
    ARP = { "ITEM_MOD_ARMOR_PENETRATION_RATING_SHORT", "ITEM_MOD_ARMOR_PENETRATION_RATING" },
    -- spell piercing; the stat the sims call Spell Piercing and the client calls Spell Penetration
    SPEN = { "ITEM_MOD_SPELL_PENETRATION_SHORT", "ITEM_MOD_SPELL_PENETRATION" },
    DEF = { "ITEM_MOD_DEFENSE_SKILL_RATING_SHORT" },
    DODGE = { "ITEM_MOD_DODGE_RATING_SHORT" },
    PARRY = { "ITEM_MOD_PARRY_RATING_SHORT" },
    BLOCK = { "ITEM_MOD_BLOCK_RATING_SHORT" },
    BV = { "ITEM_MOD_BLOCK_VALUE_SHORT" },
    MP5 = { "ITEM_MOD_POWER_REGEN0_SHORT", "ITEM_MOD_MANA_REGENERATION_SHORT", "ITEM_MOD_MANA_REGENERATION" },
    HP5 = { "ITEM_MOD_HEALTH_REGEN_SHORT", "ITEM_MOD_HEALTH_REGENERATION_SHORT" },
    -- base armor, then bonus armor (the bonus key is unverified)
    ARMOR = { "RESISTANCE0_NAME", "ITEM_MOD_EXTRA_ARMOR_SHORT" },
    -- the "+N Physical damage" item stat, on 2 items
    PHYS = { "ITEM_MOD_PHYSICAL_DAMAGE_DONE_SHORT", "ITEM_MOD_PHYSICAL_DAMAGE_DONE" },
    DPS = { "ITEM_MOD_DAMAGE_PER_SECOND_SHORT" },
    DPSOH = { "ITEM_MOD_DAMAGE_PER_SECOND_SHORT" },
    DPSRNG = { "ITEM_MOD_DAMAGE_PER_SECOND_SHORT" },
}

-- One avoidance set for every tank spec (Defense, Dodge, Parry per Stamina). Unresolved: the sims put Defense between 0.44 and
-- 1.7 and the hand set guides at 1.5 to 2.0. 1 percent of avoidance is priced at 3.0 Stamina: Dodge 3.0 / 12, Parry 3.0 / 15.
-- Past 440 skill Defense only gives avoidance and miss, so it keeps a third of its weight.
local TANK_DEF, TANK_DODGE, TANK_PARRY, TANK_DEF_OVER = 0.75, 0.25, 0.20, 0.25
-- One Intellect and mp5 scale for every healer; Spirit, crit and haste vary by spec. Two profiles because the sources sit apart:
-- a dungeon profile (guide weights and the sim repo's healer presets) and a raid profile (sims that run the healer out of mana).
-- The real value is uncertain by about 4x.
local DUNGEON_INT, DUNGEON_MP5 = 0.60, 1.00
local RAID_INT, RAID_MP5 = 2.60, 3.48

W.CLASSES = {
    WARRIOR = {
        -- warrior-paladin-shaman 3.1; guess: STA
        { key = "arms", name = "Arms", tab = 1, role = "melee",
          w = { STR = 1.00, AGI = 0.78, STA = 0.10, AP = 0.45, CRIT = 1.05, HIT = 2.30, HASTE = 0.65, EXP = 0.80,
                ARP = 0.22, ARMOR = 0.005, DPS = 7.80 },
          caps = { HIT = { pct = 8, over = 0.05 }, EXP = { pct = 6.5, over = 0 } },
          off = { "INT", "SPI", "SP", "HEAL", "SDMG", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "SPEN",
                  "DEF", "DODGE", "PARRY", "BLOCK", "BV", "MP5" },
        },
        -- warrior-paladin-shaman 3.2 dual wield; guess: STA
        { key = "fury", name = "Fury", tab = 2, role = "melee",
          w = { STR = 1.00, AGI = 0.72, STA = 0.10, AP = 0.45, CRIT = 0.97, HIT = 2.30, HASTE = 0.90, EXP = 1.00,
                ARP = 0.20, ARMOR = 0.005, DPS = 5.00, DPSOH = 1.90 },
          caps = { HIT = { pct = 8, over = 0.80, pct2 = 27, over2 = 0 }, EXP = { pct = 6.5, over = 0 } },
          off = { "INT", "SPI", "SP", "HEAL", "SDMG", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "SPEN",
                  "DEF", "DODGE", "PARRY", "BLOCK", "BV", "MP5" },
        },
        -- warrior-paladin-shaman 3.2 two-hander variant; guess: STA
        { key = "fury_2h", name = "Fury two-hand", tab = 2, role = "melee",
          w = { STR = 1.00, AGI = 0.86, STA = 0.10, AP = 0.45, CRIT = 1.15, HIT = 2.35, HASTE = 0.95, EXP = 0.90,
                ARP = 0.22, ARMOR = 0.005, DPS = 6.30 },
          caps = { HIT = { pct = 8, over = 0.05 }, EXP = { pct = 6.5, over = 0 } },
          off = { "INT", "SPI", "SP", "HEAL", "SDMG", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "SPEN",
                  "DEF", "DODGE", "PARRY", "BLOCK", "BV", "MP5" },
        },
        -- warrior-paladin-shaman 3.3; guess: DEF, BLOCK, DEF past cap
        { key = "prot", name = "Protection", tab = 3, role = "tank",
          w = { STR = 0.55, AGI = 0.57, STA = 1.00, AP = 0.23, CRIT = 0.42, HIT = 0.60, HASTE = 0.25, EXP = 1.00,
                ARP = 0.10, DEF = TANK_DEF, DODGE = TANK_DODGE, PARRY = TANK_PARRY, BLOCK = 0.10, BV = 0.80,
                HP5 = 0.08, ARMOR = 0.07, DPS = 1.15 },
          caps = { HIT = { pct = 8, over = 0.03 }, EXP = { pct = 6.5, over = 0.50, pct2 = 16.5, over2 = 0 },
                   DEF = { skill = 440, over = TANK_DEF_OVER } },
          off = { "INT", "SPI", "SP", "HEAL", "SDMG", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "SPEN",
                  "MP5" },
        },
    },
    PALADIN = {
        -- warrior-paladin-shaman 4.2 with review findings 3, 4; guess: STA
        { key = "holy", name = "Holy", tab = 1, role = "healer",
          w = { STA = 0.10, INT = DUNGEON_INT, SPI = 0.30, SP = 1.00, HEAL = 1.00, CRIT = 0.57, HASTE = 0.30,
                MP5 = DUNGEON_MP5, ARMOR = 0.005 },
          off = { "STR", "AGI", "AP", "RAP", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "HIT", "EXP",
                  "ARP", "SPEN", "DEF", "DODGE", "PARRY", "BLOCK", "BV" },
        },
        -- warrior-paladin-shaman 4.2 with review findings 3, 4; guess: STA
        { key = "holy_raid", name = "Holy raid", tab = 1, role = "healer",
          w = { STA = 0.10, INT = RAID_INT, SPI = 0.71, SP = 1.00, HEAL = 1.00, CRIT = 1.91, HASTE = 1.55,
                MP5 = RAID_MP5, ARMOR = 0.005 },
          off = { "STR", "AGI", "AP", "RAP", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "HIT", "EXP",
                  "ARP", "SPEN", "DEF", "DODGE", "PARRY", "BLOCK", "BV" },
        },
        -- warrior-paladin-shaman 4.3 plus Naowh (review finding 10); guess: DEF, DEF past cap
        { key = "prot", name = "Protection", tab = 2, role = "tank",
          w = { STR = 0.35, AGI = 0.42, STA = 1.00, INT = 0.05, AP = 0.15, SP = 0.65, HEAL = 0.15, SDMG = 0.65,
                HOLY = 0.45, CRIT = 0.47, HIT = 1.05, HASTE = 0.33, EXP = 1.15, ARP = 0.03, DEF = TANK_DEF,
                DODGE = TANK_DODGE, PARRY = TANK_PARRY, BLOCK = 0.50, BV = 0.15, MP5 = 0.45, ARMOR = 0.06,
                DPS = 2.25 },
          caps = { HIT = { pct = 8, over = 0.42, pct2 = 17, over2 = 0 },
                   EXP = { pct = 6.5, over = 0.58, pct2 = 16.5, over2 = 0 },
                   DEF = { skill = 440, over = TANK_DEF_OVER } },
          off = { "SPI", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE" },
        },
        -- warrior-paladin-shaman 4.1 Unsealed Wrath; guess: STA
        { key = "ret", name = "Retribution", tab = 3, role = "melee",
          w = { STR = 1.00, AGI = 0.75, STA = 0.10, INT = 0.60, AP = 0.42, SP = 0.80, SDMG = 0.80, HOLY = 0.65,
                CRIT = 1.15, HIT = 3.00, HASTE = 1.45, EXP = 2.20, ARP = 0.10, SPEN = 0.30, MP5 = 0.05, ARMOR = 0.005,
                DPS = 6.00 },
          caps = { HIT = { pct = 8, over = 0.40, pct2 = 17, over2 = 0 }, EXP = { pct = 6.5, over = 0.10 } },
          off = { "SPI", "HEAL", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "DEF", "DODGE", "PARRY", "BLOCK",
                  "BV" },
        },
        -- warrior-paladin-shaman 4.1 Holy Shock build; guess: STA
        { key = "ret_holyshock", name = "Retribution Holy Shock", tab = 3, role = "melee",
          w = { STR = 1.00, AGI = 0.75, STA = 0.10, INT = 0.74, AP = 0.42, SP = 1.03, SDMG = 1.03, HOLY = 0.86,
                CRIT = 1.25, HIT = 3.00, HASTE = 1.14, EXP = 2.00, ARP = 0.10, SPEN = 0.30, MP5 = 0.05, ARMOR = 0.005,
                DPS = 5.85 },
          caps = { HIT = { pct = 8, over = 0.40, pct2 = 17, over2 = 0 }, EXP = { pct = 6.5, over = 0.10 } },
          off = { "SPI", "HEAL", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "DEF", "DODGE", "PARRY", "BLOCK",
                  "BV" },
        },
    },
    HUNTER = {
        -- rogue-hunter-druid 2.1 BM; guess: STR, STA, SPI, MP5, HIT past cap
        { key = "bm", name = "Beast Mastery", tab = 1, role = "ranged",
          w = { STR = 0.05, AGI = 1.00, STA = 0.10, INT = 0.55, SPI = 0.10, AP = 0.10, RAP = 0.34, CRIT = 0.87,
                HIT = 1.32, HASTE = 0.60, ARP = 0.12, MP5 = 0.30, ARMOR = 0.005, DPSRNG = 3.30 },
          caps = { HIT = { pct = 8, over = 0.10 } },
          off = { "SP", "HEAL", "SDMG", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "SPEN", "DEF", "PARRY",
                  "BLOCK", "BV" },
        },
        -- rogue-hunter-druid 2.1 MM; guess: STR, STA, SPI, MP5, HIT past cap
        { key = "mm", name = "Marksmanship", tab = 2, role = "ranged",
          w = { STR = 0.05, AGI = 1.00, STA = 0.10, INT = 0.55, SPI = 0.10, AP = 0.10, RAP = 0.34, CRIT = 0.87,
                HIT = 1.32, HASTE = 0.60, ARP = 0.12, MP5 = 0.30, ARMOR = 0.005, DPSRNG = 3.30 },
          caps = { HIT = { pct = 8, over = 0.10 } },
          off = { "SP", "HEAL", "SDMG", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "SPEN", "DEF", "PARRY",
                  "BLOCK", "BV" },
        },
        -- rogue-hunter-druid 2.1 Survival weave; guess: STA, SPI, MP5, HIT past cap
        { key = "sv", name = "Survival", tab = 3, role = "ranged",
          w = { STR = 0.22, AGI = 1.00, STA = 0.10, INT = 0.45, SPI = 0.05, AP = 0.20, RAP = 0.19, CRIT = 0.83,
                HIT = 1.43, HASTE = 0.50, EXP = 0.60, ARP = 0.14, MP5 = 0.20, ARMOR = 0.005, DPS = 2.90,
                DPSRNG = 1.60 },
          caps = { HIT = { pct = 8, over = 0.20 }, EXP = { pct = 6.5, over = 0 } },
          off = { "SP", "HEAL", "SDMG", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "SPEN", "DEF", "PARRY",
                  "BLOCK", "BV" },
        },
        -- rogue-hunter-druid 2.1 Survival full melee; guess: STA, SPI, MP5, HIT past cap
        { key = "sv_melee", name = "Survival melee", tab = 3, role = "melee",
          w = { STR = 0.38, AGI = 1.00, STA = 0.10, INT = 0.69, SPI = 0.05, AP = 0.34, RAP = 0.14, CRIT = 1.13,
                HIT = 2.32, HASTE = 0.80, EXP = 1.80, ARP = 0.15, MP5 = 0.20, ARMOR = 0.005, DPS = 4.50, DPSOH = 1.10,
                DPSRNG = 0.20 },
          caps = { HIT = { pct = 8, over = 0.30 }, EXP = { pct = 6.5, over = 0 } },
          off = { "SP", "HEAL", "SDMG", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "SPEN", "DEF", "PARRY",
                  "BLOCK", "BV" },
        },
    },
    ROGUE = {
        -- rogue-hunter-druid 1.1 Assassination; guess: STA, DODGE, HIT past cap
        { key = "assassination", name = "Assassination", tab = 1, role = "melee",
          w = { STR = 0.53, AGI = 1.00, STA = 0.10, AP = 0.49, CRIT = 0.98, HIT = 1.36, HASTE = 0.94, EXP = 1.34,
                ARP = 0.19, SPEN = 0.32, DODGE = 0.04, ARMOR = 0.005, PHYS = 5.10, DPS = 4.10, DPSOH = 2.00 },
          caps = { HIT = { pct = 8, over = 0.50, pct2 = 27, over2 = 0 }, EXP = { pct = 6.5, over = 0 } },
          off = { "INT", "SPI", "SP", "HEAL", "SDMG", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "DEF",
                  "BLOCK", "BV", "MP5" },
        },
        -- rogue-hunter-druid 1.1 Combat; guess: STA, DODGE, HIT past cap
        { key = "combat", name = "Combat", tab = 2, role = "melee",
          w = { STR = 0.56, AGI = 1.00, STA = 0.10, AP = 0.51, CRIT = 0.86, HIT = 1.24, HASTE = 0.88, EXP = 1.30,
                ARP = 0.21, SPEN = 0.10, DODGE = 0.04, ARMOR = 0.005, PHYS = 4.10, DPS = 5.40, DPSOH = 1.50 },
          caps = { HIT = { pct = 8, over = 0.50, pct2 = 27, over2 = 0 }, EXP = { pct = 6.5, over = 0 } },
          off = { "INT", "SPI", "SP", "HEAL", "SDMG", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "DEF",
                  "BLOCK", "BV", "MP5" },
        },
        -- rogue-hunter-druid 1.1 Subtlety; guess: STA, DODGE, HIT past cap
        { key = "subtlety", name = "Subtlety", tab = 3, role = "melee",
          w = { STR = 0.57, AGI = 1.00, STA = 0.10, AP = 0.52, CRIT = 0.84, HIT = 1.10, HASTE = 0.74, EXP = 1.25,
                ARP = 0.17, SPEN = 0.08, DODGE = 0.04, ARMOR = 0.005, PHYS = 3.50, DPS = 5.40, DPSOH = 1.20 },
          caps = { HIT = { pct = 8, over = 0.30, pct2 = 27, over2 = 0 }, EXP = { pct = 6.5, over = 0 } },
          off = { "INT", "SPI", "SP", "HEAL", "SDMG", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "DEF",
                  "BLOCK", "BV", "MP5" },
        },
    },
    PRIEST = {
        -- priest-mage-warlock 3.2 with review findings 3, 4; guess: STA
        { key = "disc", name = "Discipline", tab = 1, role = "healer",
          w = { STA = 0.10, INT = DUNGEON_INT, SPI = 0.50, SP = 1.00, HEAL = 1.00, SDMG = 0.15, CRIT = 0.60,
                HASTE = 0.15, MP5 = DUNGEON_MP5, ARMOR = 0.005, DPSRNG = 2.00 },
          off = { "STR", "AGI", "AP", "RAP", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "HIT", "EXP",
                  "ARP", "SPEN", "DEF", "DODGE", "PARRY", "BLOCK", "BV" },
        },
        -- priest-mage-warlock 3.2 with review findings 3, 4; guess: STA
        { key = "disc_raid", name = "Discipline raid", tab = 1, role = "healer",
          w = { STA = 0.10, INT = RAID_INT, SPI = 1.42, SP = 1.00, HEAL = 1.00, SDMG = 0.15, CRIT = 1.13,
                HASTE = 2.13, MP5 = RAID_MP5, ARMOR = 0.005, DPSRNG = 2.00 },
          off = { "STR", "AGI", "AP", "RAP", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "HIT", "EXP",
                  "ARP", "SPEN", "DEF", "DODGE", "PARRY", "BLOCK", "BV" },
        },
        -- priest-mage-warlock 3.3 with review findings 3, 4; guess: STA, SDMG
        { key = "holy", name = "Holy", tab = 2, role = "healer",
          w = { STA = 0.10, INT = DUNGEON_INT, SPI = 0.60, SP = 1.00, HEAL = 1.00, SDMG = 0.10, CRIT = 0.36,
                HASTE = 0.50, MP5 = DUNGEON_MP5, ARMOR = 0.005, DPSRNG = 1.00 },
          off = { "STR", "AGI", "AP", "RAP", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "HIT", "EXP",
                  "ARP", "SPEN", "DEF", "DODGE", "PARRY", "BLOCK", "BV" },
        },
        -- priest-mage-warlock 3.3 with review findings 3, 4; guess: STA, SDMG
        { key = "holy_raid", name = "Holy raid", tab = 2, role = "healer",
          w = { STA = 0.10, INT = RAID_INT, SPI = 2.12, SP = 1.00, HEAL = 1.00, SDMG = 0.10, CRIT = 0.99,
                HASTE = 2.90, MP5 = RAID_MP5, ARMOR = 0.005, DPSRNG = 1.00 },
          off = { "STR", "AGI", "AP", "RAP", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "HIT", "EXP",
                  "ARP", "SPEN", "DEF", "DODGE", "PARRY", "BLOCK", "BV" },
        },
        -- priest-mage-warlock 3.1 with review findings 5, 7, 8, 9; guess: STA, SPI, HASTE, MP5
        { key = "shadow", name = "Shadow", tab = 3, role = "caster",
          w = { STA = 0.10, INT = 0.29, SPI = 0.10, SP = 1.00, SDMG = 1.00, SHADOW = 1.00, CRIT = 1.00, HIT = 1.20,
                HASTE = 0.10, SPEN = 2.40, MP5 = 0.15, ARMOR = 0.002, DPSRNG = 3.00 },
          caps = { HIT = { pct = 17, over = 0 } },
          off = { "STR", "AGI", "AP", "RAP", "HEAL", "FIRE", "FROST", "ARCANE", "NATURE", "HOLY", "EXP", "ARP", "DEF",
                  "DODGE", "PARRY", "BLOCK", "BV" },
        },
    },
    SHAMAN = {
        -- warrior-paladin-shaman 2.2 with review findings 5, 21; guess: STA, SPI, MP5
        { key = "ele", name = "Elemental", tab = 1, role = "caster",
          w = { STA = 0.10, INT = 0.25, SPI = 0.10, SP = 1.00, SDMG = 1.00, FIRE = 0.30, NATURE = 0.70, CRIT = 0.70,
                HIT = 1.18, HASTE = 1.30, SPEN = 1.81, MP5 = 0.30, ARMOR = 0.002 },
          caps = { HIT = { pct = 17, over = 0.05 } },
          off = { "STR", "AGI", "AP", "RAP", "HEAL", "SHADOW", "ARCANE", "HOLY", "EXP", "ARP", "DEF", "DODGE",
                  "PARRY", "BLOCK", "BV" },
        },
        -- warrior-paladin-shaman 2.1; guess: STA
        { key = "enh", name = "Enhancement", tab = 2, role = "melee",
          w = { STR = 1.00, AGI = 0.70, STA = 0.10, INT = 1.00, SPI = 0.13, AP = 0.45, SP = 0.65, SDMG = 0.65,
                FIRE = 0.30, NATURE = 0.35, CRIT = 1.30, HIT = 3.50, HASTE = 1.25, EXP = 2.20, ARP = 0.18,
                SPEN = 1.40, MP5 = 0.20, ARMOR = 0.005, DPS = 6.50 },
          caps = { HIT = { pct = 8, over = 0.30, pct2 = 17, over2 = 0 }, EXP = { pct = 6.5, over = 0 } },
          off = { "HEAL", "SHADOW", "ARCANE", "HOLY", "DEF", "DODGE", "PARRY", "BLOCK", "BV" },
        },
        -- warrior-paladin-shaman 2.3 with review findings 3, 4; guess: STA
        { key = "resto", name = "Restoration", tab = 3, role = "healer",
          w = { STA = 0.10, INT = DUNGEON_INT, SPI = 0.40, SP = 1.00, HEAL = 1.00, CRIT = 0.71, HASTE = 0.30,
                MP5 = DUNGEON_MP5, ARMOR = 0.005 },
          off = { "STR", "AGI", "AP", "RAP", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "HIT", "EXP",
                  "ARP", "SPEN", "DEF", "DODGE", "PARRY", "BLOCK", "BV" },
        },
        -- warrior-paladin-shaman 2.3 with review findings 3, 4; guess: STA
        { key = "resto_raid", name = "Restoration raid", tab = 3, role = "healer",
          w = { STA = 0.10, INT = RAID_INT, SPI = 0.75, SP = 1.00, HEAL = 1.00, CRIT = 1.52, HASTE = 1.05,
                MP5 = RAID_MP5, ARMOR = 0.005 },
          off = { "STR", "AGI", "AP", "RAP", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "HIT", "EXP",
                  "ARP", "SPEN", "DEF", "DODGE", "PARRY", "BLOCK", "BV" },
        },
    },
    MAGE = {
        -- priest-mage-warlock 4.1; guess: STA, FROST, ARCANE, SPEN
        { key = "arcane", name = "Arcane", tab = 1, role = "caster",
          w = { STA = 0.10, INT = 1.00, SPI = 0.27, SP = 1.00, SDMG = 1.00, FIRE = 0.20, FROST = 0.10, ARCANE = 0.80,
                CRIT = 0.71, HIT = 1.20, HASTE = 0.64, SPEN = 2.00, MP5 = 0.40, ARMOR = 0.002, DPSRNG = 2.00 },
          caps = { HIT = { pct = 17, over = 0 } },
          off = { "STR", "AGI", "AP", "RAP", "HEAL", "SHADOW", "NATURE", "HOLY", "EXP", "ARP", "DEF", "DODGE",
                  "PARRY", "BLOCK", "BV" },
        },
        -- priest-mage-warlock 4.2; guess: STA, SPEN
        { key = "fire", name = "Fire", tab = 2, role = "caster",
          w = { STA = 0.10, INT = 0.38, SPI = 0.05, SP = 1.00, SDMG = 1.00, FIRE = 0.90, ARCANE = 0.15, CRIT = 0.86,
                HIT = 1.30, HASTE = 0.84, SPEN = 2.00, MP5 = 0.05, ARMOR = 0.002, DPSRNG = 2.00 },
          caps = { HIT = { pct = 17, over = 0 } },
          off = { "STR", "AGI", "AP", "RAP", "HEAL", "SHADOW", "NATURE", "HOLY", "EXP", "ARP", "DEF", "DODGE",
                  "PARRY", "BLOCK", "BV" },
        },
        -- priest-mage-warlock 4.3; guess: STA, FIRE, SPEN
        { key = "frost", name = "Frost", tab = 3, role = "caster",
          w = { STA = 0.10, INT = 0.20, SPI = 0.03, SP = 1.00, SDMG = 1.00, FIRE = 0.20, FROST = 1.00, ARCANE = 0.30,
                CRIT = 0.68, HIT = 1.20, HASTE = 1.00, SPEN = 2.00, MP5 = 0.03, ARMOR = 0.002, DPSRNG = 2.00 },
          caps = { HIT = { pct = 17, over = 0 } },
          off = { "STR", "AGI", "AP", "RAP", "HEAL", "SHADOW", "NATURE", "HOLY", "EXP", "ARP", "DEF", "DODGE",
                  "PARRY", "BLOCK", "BV" },
        },
    },
    WARLOCK = {
        -- priest-mage-warlock 5.1; guess: STA, HASTE, SPEN, MP5
        { key = "affliction", name = "Affliction", tab = 1, role = "caster",
          w = { STA = 0.20, INT = 0.30, SPI = 0.25, SP = 1.00, SDMG = 1.00, SHADOW = 1.00, CRIT = 0.75, HIT = 1.20,
                HASTE = 0.50, SPEN = 1.00, MP5 = 0.15, ARMOR = 0.002, DPSRNG = 2.00 },
          caps = { HIT = { pct = 17, over = 0 } },
          off = { "STR", "AGI", "AP", "RAP", "HEAL", "FIRE", "FROST", "ARCANE", "NATURE", "HOLY", "EXP", "ARP", "DEF",
                  "DODGE", "PARRY", "BLOCK", "BV" },
        },
        -- priest-mage-warlock 5.2 Fire build; guess: STA, SPEN, MP5
        { key = "demonology", name = "Demonology", tab = 2, role = "caster",
          w = { STA = 0.20, INT = 0.45, SPI = 0.10, SP = 1.00, SDMG = 1.00, FIRE = 0.75, SHADOW = 0.20, CRIT = 0.57,
                HIT = 1.20, HASTE = 0.35, SPEN = 1.00, MP5 = 0.10, ARMOR = 0.002, DPSRNG = 2.00 },
          caps = { HIT = { pct = 17, over = 0 } },
          off = { "STR", "AGI", "AP", "RAP", "HEAL", "FROST", "ARCANE", "NATURE", "HOLY", "EXP", "ARP", "DEF",
                  "DODGE", "PARRY", "BLOCK", "BV" },
        },
        -- priest-mage-warlock 5.2 Shadow build; guess: STA, HASTE, SPEN, MP5
        { key = "demo_shadow", name = "Demonology Shadow", tab = 2, role = "caster",
          w = { STA = 0.20, INT = 0.50, SPI = 0.10, SP = 1.00, SDMG = 1.00, FIRE = 0.20, SHADOW = 0.90, CRIT = 0.86,
                HIT = 1.30, HASTE = 0.50, SPEN = 1.50, MP5 = 0.10, ARMOR = 0.002, DPSRNG = 2.00 },
          caps = { HIT = { pct = 17, over = 0 } },
          off = { "STR", "AGI", "AP", "RAP", "HEAL", "FROST", "ARCANE", "NATURE", "HOLY", "EXP", "ARP", "DEF",
                  "DODGE", "PARRY", "BLOCK", "BV" },
        },
        -- priest-mage-warlock 5.3 Incinerate build; guess: STA, SPEN, MP5
        { key = "destruction", name = "Destruction", tab = 3, role = "caster",
          w = { STA = 0.20, INT = 0.40, SPI = 0.20, SP = 1.00, SDMG = 1.00, FIRE = 0.67, SHADOW = 0.33, CRIT = 0.71,
                HIT = 1.20, HASTE = 0.60, SPEN = 1.50, MP5 = 0.15, ARMOR = 0.002, DPSRNG = 2.00 },
          caps = { HIT = { pct = 17, over = 0 } },
          off = { "STR", "AGI", "AP", "RAP", "HEAL", "FROST", "ARCANE", "NATURE", "HOLY", "EXP", "ARP", "DEF",
                  "DODGE", "PARRY", "BLOCK", "BV" },
        },
        -- priest-mage-warlock 5.3 SM/Ruin build; guess: STA, SPEN, MP5
        { key = "destro_shadow", name = "Destruction Shadow Bolt", tab = 3, role = "caster",
          w = { STA = 0.20, INT = 0.40, SPI = 0.20, SP = 1.00, SDMG = 1.00, FIRE = 0.23, SHADOW = 0.73, CRIT = 0.71,
                HIT = 1.20, HASTE = 0.60, SPEN = 1.50, MP5 = 0.15, ARMOR = 0.002, DPSRNG = 2.00 },
          caps = { HIT = { pct = 17, over = 0 } },
          off = { "STR", "AGI", "AP", "RAP", "HEAL", "FROST", "ARCANE", "NATURE", "HOLY", "EXP", "ARP", "DEF",
                  "DODGE", "PARRY", "BLOCK", "BV" },
        },
    },
    DRUID = {
        -- rogue-hunter-druid 3.3 with review finding 5; guess: STA, SPI, SPEN
        { key = "balance", name = "Balance", tab = 1, role = "caster",
          w = { STA = 0.10, INT = 0.25, SPI = 0.05, SP = 1.00, SDMG = 1.00, ARCANE = 0.62, NATURE = 0.38, CRIT = 0.72,
                HIT = 1.15, HASTE = 1.00, SPEN = 1.25, MP5 = 0.14, ARMOR = 0.005 },
          caps = { HIT = { pct = 17, over = 0 } },
          off = { "STR", "AGI", "AP", "RAP", "HEAL", "FIRE", "FROST", "SHADOW", "HOLY", "EXP", "ARP", "DEF", "DODGE",
                  "PARRY", "BLOCK", "BV" },
        },
        -- rogue-hunter-druid 3.1; guess: STA
        { key = "cat", name = "Feral cat", tab = 2, role = "melee",
          w = { STR = 0.88, AGI = 1.00, STA = 0.10, INT = 0.08, SPI = 0.03, AP = 0.36, CRIT = 0.79, HIT = 0.85,
                HASTE = 0.31, EXP = 0.81, ARP = 0.12, MP5 = 0.11, ARMOR = 0.005, PHYS = 2.80, DPS = 3.20 },
          caps = { HIT = { pct = 8, over = 0 }, EXP = { pct = 6.5, over = 0 } },
          off = { "SP", "HEAL", "SDMG", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "SPEN", "DEF", "PARRY",
                  "BLOCK", "BV" },
        },
        -- rogue-hunter-druid 3.2 with review finding 2; guess: DEF, DEF past cap
        { key = "bear", name = "Feral bear", tab = 2, role = "tank",
          w = { STR = 0.41, AGI = 0.40, STA = 1.00, AP = 0.19, CRIT = 0.31, HIT = 0.66, HASTE = 0.13, EXP = 1.94,
                ARP = 0.07, DEF = TANK_DEF, DODGE = TANK_DODGE, ARMOR = 0.18, PHYS = 0.90, DPS = 2.60 },
          caps = { HIT = { pct = 8, over = 0 }, EXP = { pct = 6.5, over = 0.97, pct2 = 16.5, over2 = 0 },
                   DEF = { skill = 440, over = TANK_DEF_OVER } },
          off = { "INT", "SPI", "SP", "HEAL", "SDMG", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "SPEN",
                  "PARRY", "BLOCK", "BV", "MP5" },
        },
        -- rogue-hunter-druid 3.4 with review findings 3, 4; guess: STA
        { key = "resto", name = "Restoration", tab = 3, role = "healer",
          w = { STA = 0.10, INT = DUNGEON_INT, SPI = 1.00, SP = 1.00, HEAL = 1.00, CRIT = 0.71, HASTE = 0.30,
                MP5 = DUNGEON_MP5, ARMOR = 0.005 },
          off = { "STR", "AGI", "AP", "RAP", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "HIT", "EXP",
                  "ARP", "SPEN", "DEF", "DODGE", "PARRY", "BLOCK", "BV" },
        },
        -- rogue-hunter-druid 3.4 with review findings 3, 4; guess: STA
        { key = "resto_raid", name = "Restoration raid", tab = 3, role = "healer",
          w = { STA = 0.10, INT = RAID_INT, SPI = 0.99, SP = 1.00, HEAL = 1.00, CRIT = 0.70, HASTE = 1.28,
                MP5 = RAID_MP5, ARMOR = 0.005 },
          off = { "STR", "AGI", "AP", "RAP", "FIRE", "FROST", "SHADOW", "ARCANE", "NATURE", "HOLY", "HIT", "EXP",
                  "ARP", "SPEN", "DEF", "DODGE", "PARRY", "BLOCK", "BV" },
        },
    },
}
