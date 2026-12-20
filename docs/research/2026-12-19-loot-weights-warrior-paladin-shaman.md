# Loot weights for WoW Forever: Warrior, Paladin, Shaman (researched 2026-12-19)

Purpose: numbers an addon can use to score a drop per spec (sum of stat x weight). Level 60 unless noted. Client build seen in sources: 1.60.1.71542 (foreverdb, extracted 2026-12-19). Sim data is from wowsims/forever master of 2026-12-19.

Earlier research (forever-field-guide/research, 2026-11-03 and 2026-11-06) was re-checked. Four things changed:
1. Stamina is 15 health per point since the 2026-12-01 hotfix (old notes said 10).
2. Haste, Expertise, Spell Piercing, Defense/Dodge/Parry/Block rating all exist on gear as separate stats. The old notes did not cover them.
3. Mental Dexterity is 100% of Intellect as Attack Power at 3/3, not 150%. The Nov 2 "150%" note did not stick. Current text: "Increases your Attack Power by an amount equal to 100% of your Intellect" (timesaver Enhancement page, 2026-12-08, via its talent tooltip; Icy Veins Enhancement, 2026-12-07, "1 Attack Power with Mental Dexterity"; forever-codex, 2026-12-19, "100% of Intellect").
4. The "Strength 1, Intellect/Agility/AP 0.5" Enhancement scoring line that had no source is sourced now: Hearthproof Shaman leveling page, "Compiled Nov 16 2026" (https://hearthproof.com/classes/shaman/leveling/). It reads Intellect at 0.5 because of 1 AP per Intellect.

## 0. How to read this file

- Weight = value of ONE point of the stat as printed on the item (rating points for ratings). Main stat of the spec = 1.00.
- Main stat: Strength for Arms, Fury, Retribution, Enhancement. Spell Power for Elemental. Healing for Resto and Holy (Spell Power counts as healing too). Stamina for Protection Warrior and Protection Paladin.
- Tags: **S** = a published sim or guide number, rescaled by me to the main stat. **D** = derived by me, math shown. **G** = guess. **1src** = only one source. "Classic value, Forever unconfirmed" where it applies.
- Weights are linear. Hit and Expertise have caps, so each gets two tiers: "below cap" and "above cap". The addon must read the player's current hit % and expertise % to pick a tier.
- All sim numbers assume full raid buffs. Strength is worth 2.2 AP in the sims (2 AP plus Blessing of Kings). I divide by 2.2 (2.4 for Retribution, which also has Divine Strength +10%). Without Kings the ratios shift by under 10%.
- Rescaling rule: weight = (sim EP per point) / (sim EP of the main stat).

## 1. Group facts

### 1.1 Rating conversions (flat at every level)
Source: wowsims/forever `sim/core/base_stats_auto_gen.go`, auto generated from the game files by BASE_STATS_PARSER.PY (https://github.com/wowsims/forever, master read 2026-12-19). Matches https://foreverdb.net/stats (build 1.60.1.71542, extracted 2026-12-19, undated page) and https://github.com/xIGBClutchIx/ForeverPlusPlus/blob/main/docs/stat-weights.md (updated 2026-12-07).

| Stat | Rating per 1% | Note |
|---|---|---|
| Hit | 10 | One stat for melee, ranged and spells |
| Critical Strike | 14 | One stat for melee, ranged and spells |
| Haste | 10 | Sim constant. foreverdb does not list haste or expertise. rankedboost (updated 2026-12-12) says "not announced". Treat as sim-confirmed, game-unconfirmed. |
| Expertise | 10 | Each 1% removes 1% of target dodge and parry (sim constant; SenseOS 2026-12-05 says 7 items carry it) |
| Dodge | 12 | |
| Parry | 15 | |
| Block | 5 | |
| Defense | 1 rating = 1 Defense skill | Each skill point adds 0.04% to dodge, parry, block and miss, and takes 0.04% off crit taken (foreverdb; sim `DefenseRatingPerDefenseLevel = 1`) |

### 1.2 Caps (level 63 raid boss, melee unless noted)
Sources: https://foreverdb.net/stats; timesaver pages (updated 2026-12-05 to 2026-12-16); Icy Veins stat pages (Dec 7 to Dec 17).
- Hit: 8% melee and ranged (80 rating), 17% spells (170 rating). Same level 5% and 4%. Level 61 5.5%, 62 6% (spell 6% and 11%).
- Dual wield white hits: 27% (Fury). Furious Precision adds up to 10% to off-hand only. Gear 17% is the "semi hard cap" (Icy Veins Fury, updated 2026-12-17).
- Expertise: 6.5% (65 rating) removes boss dodge. 14% (140 rating) also removes parry from the front. Only the front matters for tanks.
- Defense: 440 total skill makes a boss unable to crit you (timesaver Prot pages; Icy Veins Prot Warrior).
- Talent and racial hit counts toward the cap: Tidal Focus 5/5 +5% (Shaman, hit applies to melee too per timesaver Enhancement, 2026-12-08), Precision +3% (Ret, Prot Paladin per timesaver), Dwarf +1%, Divine Precision +8% Holy spell hit (Holy). The addon should use the character's live hit %.

### 1.3 Stats that exist on Forever gear and their names
Counts are items in the client with that stat. Source: https://foreverdiff.com/stats/ (build 1.60.1.71427, read 2026-12-14). Index names: ForeverPlusPlus doc (above), which quotes Blizzard's `Enum.BonusStatIndex` from the `forever` branch. Equip text: GlobalStrings via https://wowhelm.com/forever/addon-api/string/ITEM_MOD_HIT_RATING (and sibling pages; undated, present since build 70707).

| Stat | Items | In-game line (GlobalString, then "Equip:" in many cases) | Likely GetItemStats key (see 1.4) |
|---|---|---|---|
| Strength, Agility, Stamina, Intellect, Spirit | 1,066 to 3,410 | "+N Strength" etc. | ITEM_MOD_STRENGTH_SHORT etc. |
| Attack Power | 280 | "Increases attack power by %s." (equip lines also read "+N Attack Power") | ITEM_MOD_ATTACK_POWER_SHORT |
| Ranged Attack Power | 17 | "+N ranged Attack Power" | ITEM_MOD_RANGED_ATTACK_POWER_SHORT |
| Spell Power | 1,069 | "Increases spell power by %s." (older text "Increases damage and healing done by magical spells and effects by up to N") | ITEM_MOD_SPELL_POWER_SHORT |
| Spell Healing Done | 395 | "Increases healing done by magical spells and effects by up to %s." | ITEM_MOD_SPELL_HEALING_DONE |
| Spell Damage Done | 324 | "Increases damage done by magical spells and effects by up to %s." | ITEM_MOD_SPELL_DAMAGE_DONE |
| School damage: Fire 47, Frost 36, Shadow 52, Arcane 22, Nature 6, Holy 18 | | "Increases damage done by Nature spells and effects by up to N" | ITEM_MOD_<SCHOOL>_DAMAGE_DONE |
| Critical Strike Rating | 507 | "Increases your critical strike by %s." | ITEM_MOD_CRIT_RATING_SHORT |
| Hit Rating | 182 | "Increases your hit by %s." | ITEM_MOD_HIT_RATING_SHORT |
| Haste Rating | 2 on Dec 14 (4 on Dec 7 per ForeverPlusPlus; raid loot adds more) | "Increases your haste by %s." | ITEM_MOD_HASTE_RATING_SHORT |
| Expertise Rating | 7 on Dec 14 (8 per ForeverPlusPlus; raid loot adds many) | "Increases your expertise by %s." (the sim tooltip writes "Reduces chance to be Dodged or Parried by 1.0%", from Wowhead, https://github.com/wowsims/forever/pull/1589, merged 2026-12-15) | ITEM_MOD_EXPERTISE_RATING_SHORT |
| Armor Penetration ("armor piercing") | few | "Increases your armor piercing by %s." | ITEM_MOD_ARMOR_PENETRATION_RATING_SHORT |
| Spell Penetration ("spell piercing") | 24 | "Increases spell piercing by %s." | ITEM_MOD_SPELL_PENETRATION_SHORT |
| Defense Rating | 118 | "Increases defense skill by %s." | ITEM_MOD_DEFENSE_SKILL_RATING_SHORT |
| Dodge Rating | 62 | "Increases your dodge by %s." | ITEM_MOD_DODGE_RATING_SHORT |
| Parry Rating | 6 | "Increases your parry by %s." | ITEM_MOD_PARRY_RATING_SHORT |
| Block Rating | 12 | "Increases your shield block by %s." | ITEM_MOD_BLOCK_RATING_SHORT |
| Block Value | 12 | "Increases the block value of your shield by %s." | ITEM_MOD_BLOCK_VALUE_SHORT |
| Mana Regeneration (mp5) | 228 | "Restores %s mana per 5 sec." | ITEM_MOD_POWER_REGEN0_SHORT |
| Health Regeneration | 27 | "Restores +N health per 5 sec." | ITEM_MOD_HEALTH_REGEN_SHORT |
| Bonus Armor | 301 | on some gear | RESISTANCE0_NAME is base armor; bonus armor key unverified |
| Resistances (Fire, Frost, Nature, Shadow, Arcane) | 27 to 98 | "+N Nature Resistance" | weight 0 for all three classes |
| Weapon DPS and speed | | "(51.5 damage per second)", "Speed 2.00" | tooltip parse |
| Weapon skill, profession skill, damage vs creature type | few | "Equip: Increased Axes +1." | weight 0 |

Mana, Health: 1 test ring each. Ignore.

### 1.4 What the addon can actually read (uncertain, check live)
- `GetItemStats` (global) does not exist in Forever. Use `C_Item.GetItemStats(link)` (https://wowaddons.gg/forever-api/GetItemStats, undated). It returns a table keyed by ITEM_MOD_*_SHORT names, per ForeverPlusPlus doc.
- ForeverPlusPlus lists these as "still to check in game": whether GetItemStats gives hit as a rating, and whether spell school and Spell Piercing keys exist. NaowhForever PR #137 checked in game that gear hit is a rating (Pyrewood Signet Ring, 4 hit = 0.4%). Source: ForeverPlusPlus doc.
- RestedXP's addon (https://github.com/RestedXP/RXPGuides/blob/main/ItemUpgrades.lua, undated) parses hit, crit, dodge, parry, attack power and spell damage from tooltip text because the API keys were not trusted. Its regexes are the OLD Classic wording, so they are out of date for Forever.
- Conflict on tooltip wording. SenseOS (https://senseos.gg/guides/wow-forever/stats-explained/, updated 2026-12-05) quotes "Increases your hit by 10" and "critical strike by 14". Another site (Zephras, quoted in the Priest file) shows percent text. foreverbis.net renders "Equip: Increases your hit rating by 20." which is its own wording. The GlobalStrings above are the game's. An addon should prefer the API, and fall back to GlobalStrings patterns with "by N" numbers.
- Live check plan: `/dump C_Item.GetItemStats("item:12640")` on Lionheart Helm through fsdev, once, then read the log.

### 1.5 Fixed rules that shape weights
- Weapon DPS to Attack Power: 14 AP = 1 weapon DPS (foreverdb; Icy Veins Enhancement, Dec 7). Damage = (DPS + AP/14) x speed.
- Strength: 2 AP per point for Warrior, Paladin, Shaman. 1 Block Value per 20 Strength. Agility gives no AP to these classes; 1% crit per ~20 Agility at 60 for these classes, 2 armor per point, 1% dodge per 20 (timesaver Arms, 2026-12-05; Icy Veins Prot Warrior). foreverdb gives crit per Agility 19.5 to 52.9 by class at 60.
- Intellect: 15 mana. Spell crit 1% per about 54 (Icy Veins) or 59 to 60 (foreverdb, timesaver) Intellect. Small conflict, ignore.
- Stamina: 15 health per point above the first 20 (timesaver pages, 2026-12-05 and later; SenseOS 2026-12-05). Weight 1.00 Stamina = 15 HP, so 1 HP = 0.067 Stamina.
- Spirit: mana regen only when not casting for 5 s. About 0.125 mana per second per point for Shaman (timesaver Resto, 2026-12-16). Mindfulness 50% while casting (Shaman), Reverence 30% (Paladin).
- Critical strike: melee 200%, spell 150% base. Elemental Fury makes spell crit 200%.
- Dual wield: Warrior (from 20), Hunter, Rogue only (sim `SPEC_CAN_DUAL_WIELD`). Shaman and Paladin cannot (wowforevercompass, reviewed 2026-12-18: "client tables list Dual Wield for Shamans, live spellbook does not").

### 1.6 Armor and weapon access by class
Sources: sim `capabilities_auto_gen.ts` (generated from game files, master 2026-12-19); https://foreverdb.net/article/gear-mail-hunter-shaman-warrior-paladin-wow-forever (2026-11-20); https://wowforevercompass.com/weapon-skills/ (reviewed 2026-12-18); https://senseos.gg/guides/wow-forever/weapon-skills/ (updated 2026-11-28).
- Warrior: cloth, leather, mail from level 1, plate from 40. Shield. All weapons: 1H and 2H axe, mace, sword, polearm (20), staff, dagger, fist, bow, crossbow, gun, thrown. Dual wield from 20.
- Paladin: cloth, leather, mail from level 1, plate from 40. Shield. Weapons: 1H and 2H axe, mace, sword, polearm (20). No dagger, fist or staff. Ranged slot takes a Libram.
- Shaman: cloth, leather from level 1, mail from 40. No plate. Shield. Weapons: 1H and 2H axe, 1H and 2H mace, staff, dagger, fist. No swords, no polearms. Ranged slot takes a Totem.
- The level 40 steps are Classic's rule; the client lists them (wowforevercompass) but Blizzard did not publish them, so tag "client data, not in-game confirmed".
- Armor type rule for the addon: a lower armor type is never a bonus. Warrior and Paladin at 40+ want plate, Shaman at 40+ wants mail. Hearthproof's leveling rule: take the heavier type when it scores at least 75% of the best item for the slot (https://hearthproof.com/classes/warrior/leveling/, Nov 16). I treat that as a guess, not a measured rule. Armor value itself is worth very little to damage specs (0.005).
- Classic's "1 point of Spirit/Intellect on mail" does not matter for any of these roles except as listed below.

### 1.7 Two source families used
- **Sim EP**: wowsims/forever presets (`ui/specs/*/presets.ts`, files last changed 2026-12-15 to 2026-12-19) and https://sixtysim.com/guides/<class>/<spec>/stats/ (WoWSims Forever engine 5745713, all pages "Last updated 18 Dec 2026"). Both are the same simulator. Weights depend on the gear set simmed.
- **Guide weights**: https://timesaver.gg/guides/wow-forever/<class>/<spec>/stats (Upgrade Finder weights dated 2026-12-01, pages updated 2026-12-05 to 2026-12-16; a boosting service, generic average-gear numbers, not sims). https://forever-codex.com/classes/<class>/<spec>/ (build 1.60.2.71567, rebuilt 2026-12-19; page says "estimates, not rules"; its tables look role-templated, for example Enhancement and Retribution have identical numbers, and Protection Warrior and Protection Paladin have identical numbers, so I use codex for order and sanity only).
- Healers and tanks have no sim EP presets in the repo (Holy, Resto, Prot Paladin presets are empty; Prot Warrior has a survival model). Their numbers lean on sixtysim and timesaver.

---

## 2. Shaman

Armor and weapon facts are in 1.6. Totem slot: items are Totems (ranged slot). I give no weights for totem effects. Score a totem on its listed stats only.

### 2.1 Enhancement

**Role:** melee DPS, two-hander only. Slow 2H axe or mace, 3.3 speed or slower, because Windfury, Stormstrike (normalized 3.3 for 2H) and Maelstrom Weapon reward big swings (Icy Veins, updated 2026-12-07). Mail from 40, leather before. Hearthproof leveling: from 40 take mail when it scores at least 75% of the best slot item.
**Avoid:** shields and off-hand items (no use for a 2H spec), 1H weapons unless the DPS jump is large, cloth, spirit-heavy healer pieces, Spell Healing Done, mp5-only items.

**Priority (sources disagree on order, but all put weapon DPS first):**
- Icy Veins (2026-12-07): weapon DPS, Hit (exactly 8%), Expertise, Crit, Intellect, Strength. "Strength and Intellect remain neck-and-neck." Haste "almost as strong as Critical Strike", Agility a weaker alternative to crit, Spell Power solid but less efficient.
- timesaver (2026-12-08, verified 2026-12-12): Hit to 8%, Expertise to 6.5%, Crit, Strength, Intellect, Spell Piercing, Haste, Agility, Spell Damage, AP, Spirit, Stamina.
- forever-codex (2026-12-19): weapon DPS, Strength, Hit, Haste, Intellect, Crit, AP, Expertise, Agility, mp5.
- sixtysim (2026-12-18, 1 boss 3 min, AP=1): Haste rating 2.99, Crit rating 2.87, Intellect 2.39, Strength 2.20, Spell Damage 1.55, Expertise 1.54, Agility 1.52, AP 1.00, Hit rating 0.71 (capped), mp5 0.51, weapon DPS 14.2.
- foreversixty.gg (2026-12-19 sim, Dwarf, 8% hit): Crit 1.00, Strength 0.87, Intellect 0.65, Agility 0.61 (reference 1.00 = 0.558 DPS). https://foreversixty.gg/bis/shaman/enhancement. It does not list haste, expertise, hit or spell power. 1src for that set.

**Weights (Strength = 1.00):**

| Stat | Weight | Tag | Basis |
|---|---|---|---|
| Weapon DPS (per 1 DPS of the 2H) | 6.50 | S | sim preset 14.44/2.2 = 6.56; sixtysim 14.2/2.2 = 6.45; 14 AP / 2.2 = 6.36 at minimum |
| Strength | 1.00 | S | |
| Intellect | 1.00 | S | sim preset 2.21/2.2; sixtysim 2.39/2.2 = 1.09; timesaver 1.6/2 = 0.80. Spread 0.8 to 1.1 |
| Agility | 0.70 | S | preset 1.54/2.2; sixtysim 0.69; timesaver 0.65 |
| Attack Power | 0.45 | S | 1 / 2.2 |
| Spell Power / Spell Damage Done | 0.65 | S | preset 0.63; sixtysim 0.70; timesaver 0.50 |
| Nature damage (school) | 0.35 | S | preset 0.31; sixtysim 0.43 |
| Fire damage (school) | 0.30 | S 1src | preset 0.69/2.2 |
| Critical Strike rating | 1.30 | S | preset 2.91/2.2 = 1.32; sixtysim 2.87/2.2 = 1.30; timesaver 1.93/2 = 0.97. Per 1% = 18.2 |
| Haste rating | 1.25 | S | preset 1.15; sixtysim 1.36. Rare on gear |
| Hit rating, below total 8% | 3.50 | S 1src | preset 7.7/2.2, measured 4% under the cap. timesaver 2.35 |
| Hit rating, above 8% up to 17% | 0.30 | S | sixtysim 0.71/2.2 = 0.32. Only spells still miss, Maelstrom Weapon covers part |
| Hit rating, above 17% | 0 | D | cap |
| Expertise rating, below 6.5% (65 rating) | 2.20 | S 1src | preset 5.02/2.2 = 2.28. sixtysim 1.54/2.2 = 0.70 at a nearly capped set, so treat 0.7 as the floor |
| Expertise above 6.5% | 0 | D | attacks from behind do not parry |
| Armor Penetration | 0.18 | S | preset 0.39/2.2 |
| Spell Piercing | 1.40 | S 1src | preset 3.09/2.2. Rare (24 items). Treat as a tie-breaker, not a driver |
| mp5 | 0.20 | D | sixtysim 0.51/2.2 = 0.23; codex 0.15; timesaver 0.50 |
| Spirit | 0.13 | S | preset 0.28/2.2; timesaver 0.15 |
| Stamina | 0.12 | G | timesaver 0.25 AP / 2.0. Sims give none |
| Armor | 0.005 | S 1src | timesaver 0.01 AP / 2 |
| Spell Healing Done | 0 | D | healing only, useless |
| Defense, Dodge, Parry, Block, Block Value | 0 | D | no use |

**Caps:** melee 8% total hit. Tidal Focus 5/5 gives 5%, so gear needs about 3% (30 rating) with the talent. Spell hit goes to 17% but Maelstrom Weapon 5/5 adds 9% to those spells (timesaver 2026-12-08). Expertise 6.5% (65 rating).
**Leveling vs 60:**
- Hearthproof (Nov 16, labelled BETA): levels 1 to 30 order is 2H weapon DPS > Strength > Intellect > Agility > Hit > Crit > Stamina > Spirit > spell power, and ignore spell power before 30. Levels 31 to 60 score: Strength 1.00, Intellect 0.50, Agility 0.50, AP 0.50, with mana breaking ties; spell power, Spirit, healing zero. That is the Mental Dexterity 1 AP per Intellect reading.
- timesaver (2026-12-04): leveling is weapon damage first (slow 2H), then Hit from the 40s, Strength, Intellect, Crit.
- Rule for the addon: below 60 use the level-60 table, but multiply Hit, Expertise and Crit weights by (level rounded down to 5) / 60 (timesaver's own scaling, 1src), and set Spell Power to 0.3 until level 30 (Hearthproof ignores it before 30; Mental Quickness gives only 30% of Intellect as spell power, so low-level spell power barely matters).
**Not for this spec:** Spell Healing Done, mp5-only or Spirit-only pieces, Defense/Dodge/Parry/Block, shields, and any item whose only stats are cloth caster stats. Intellect and Spell Power are NOT junk here.

### 2.2 Elemental

**Role:** ranged caster DPS. Weapons: staff, 1H mace/axe/dagger/fist plus off-hand or shield, all fine; best stat stick wins (forever-codex lists Demon's Claw main hand and Therazane's Touch off-hand). Armor: cloth or leather, mail from 40. Mail is not better than leather unless stats are.
**Avoid:** Strength, Attack Power, Agility, Expertise, weapon DPS (a caster weapon only counts for its spell stats), Spell Healing Done.

**Priority:**
- sixtysim (2026-12-18, SP = 1): Spell Piercing 2.16, Haste rating 1.35, Spell Damage 1.00, Nature damage 0.87, Crit rating 0.73, Intellect 0.21, Fire damage 0.13, Hit rating 0.08 (set already at 16.9% hit), Spirit 0.00, mp5 0.00.
- Sim preset (earlier Testing gear, master 2026-12-15, hit is measured under the 17% cap): Spell Piercing 1.81, Haste 1.23, Hit 1.18, Crit 0.61, Nature 0.69, Fire 0.31, Intellect 0.19, mp5 0.04, Spirit 0.02.
- timesaver (2026-12-08): Haste, Hit 17%, Crit, Spell Piercing, Spell Damage, Nature/Fire damage, Intellect, Spirit, Stamina. Weights: 1% hit 12 (below 17%), 1% crit 10, Nature 0.70, Intellect 0.40, Fire 0.30, Spirit 0.25, Stamina 0.25, mp5 1.
- Icy Veins (Nov 4): Spell Power, Hit (to 17%), Crit, Intellect, mp5.
- forever-codex (2026-12-19): Hit 1.01, Haste 1.01, Spell Power 1.00, Nature 1.00, Crit 0.66, mp5 0.50, Intellect 0.40, Fire 0.30.

**Weights (Spell Power = 1.00):**

| Stat | Weight | Tag | Basis |
|---|---|---|---|
| Spell Power | 1.00 | S | |
| Spell Damage Done | 1.00 | S | same effect for a damage caster |
| Nature damage (school) | 0.70 | S | preset 0.69; timesaver 0.70; sixtysim 0.87 |
| Fire damage (school) | 0.30 | S | timesaver 0.30; preset 0.31; sixtysim 0.13 |
| Hit rating, below 17% total | 1.18 | S | preset 1.18; timesaver 12/10 = 1.20 |
| Hit rating, above 17% | 0.05 | S | sixtysim 0.08 |
| Critical Strike rating | 0.70 | S | preset 0.61; sixtysim 0.73; timesaver 10/14 = 0.71; codex 0.66. Per 1% = 9.8 |
| Haste rating | 1.30 | S | preset 1.23; sixtysim 1.35; codex 1.01. Rare |
| Spell Piercing | 1.90 | S | preset 1.81; sixtysim 2.16. Rare (24 items). timesaver ranks it 4th |
| Intellect | 0.25 | D | sims 0.19 to 0.21; timesaver and codex 0.40. Raise toward 0.40 for dungeons and leveling because mana matters there |
| mp5 | 0.30 | G | sim 0.00 to 0.04 (raid mana is free); codex 0.50; timesaver 1.0. 0.30 for dungeons |
| Spirit | 0.10 | G | sim 0.00 to 0.02; timesaver 0.25 |
| Stamina | 0.10 | G | timesaver 0.25 generic |
| Armor | 0.002 | S 1src | timesaver |
| Spell Healing Done | 0 | D | healing only |
| Strength, Agility, AP, Expertise, Defense, Dodge, Parry, Block, weapon DPS | 0 | D | no use |

**Caps:** spell hit 17% total. Tidal Focus gives 5%, so 12% from gear (170 minus 50 = 120 rating) (timesaver, Icy Veins). Crit has no cap. Haste lowers GCD to a floor of 1 s (timesaver).
**Leveling vs 60:** timesaver (2026-12-05): Spell Damage > Intellect > Spirit first because mana limits pulls, then crit, hit, Spell Piercing when found. Hearthproof (Nov 16): spell power > Hit > Haste > Int/Crit (BETA). Rule: below 60 raise Intellect to 0.40, Spirit to 0.25, mp5 to 0.50 (guess), scale hit and crit by level/60.
**Not for this spec:** Strength, Agility, AP, Expertise, Defense, Spell Healing Done, Block.

### 2.3 Restoration

**Role:** healer. Weapons and armor as Elemental (mail from 40). Shields allowed and common as off-hands.
**Avoid:** Strength, Agility, AP, weapon DPS, Expertise, Hit (heals do not miss, only damage spells and Earth Shock interrupts use hit), damage-only spell lines (Spell Damage Done, school damage).

**Priority:**
- Icy Veins (Nov 4): Healing Power, Crit, Intellect, Spirit, mp5.
- timesaver (2026-12-16): Healing Power > Crit > Haste > Intellect > Spirit > mp5 > Stamina. "Gearing priority, not a per-point ranking."
- sixtysim (2026-12-18, healing = 1; talents 0/10/41): mp5 2.21, Intellect 1.93, Crit rating 0.93, Spirit 0.74, Haste rating 0.40. At 4 to 5 minute fights: Spirit 0.98 to 1.00, Intellect 1.55 to 1.61, mp5 2.36 to 2.65.
- forever-codex (2026-12-19): mp5 1.50, Spell Healing 1.00, Spell Power 1.00, Intellect 0.51, Crit 0.25, Spirit 0.10, Stamina 0.10.
- timesaver weights: 1% crit 10, mp5 0.80, Intellect 0.50, Spirit 0.30, Stamina 0.25.
- ForeverPlusPlus defaults (updated 2026-12-07): mp5 1.7, Intellect 0.67, Spirit 0.5, 1% crit 4, 1% haste 3, healing 1.

**Weights (Healing = 1.00):**

| Stat | Weight | Tag | Basis |
|---|---|---|---|
| Spell Healing Done | 1.00 | S | |
| Spell Power | 1.00 | S | counts for healing fully; its damage half adds 0 for a healer (timesaver: "gear that adds both counts as healing power") |
| Spell Damage Done, school damage | 0 | D | |
| Mana per 5 sec (mp5) | 1.50 | D | sixtysim 2.21; codex 1.50; ForeverPlusPlus 1.7; timesaver 0.80. Midpoint |
| Intellect | 0.90 | D | sixtysim 1.93 vs 0.50 to 0.67 in guides. Wide spread; sim models mana as the limit. I weight toward the sim |
| Critical Strike rating | 0.75 | D | sixtysim 0.93; timesaver 10/14 = 0.71; ForeverPlusPlus 0.29; codex 0.25. Water Shield and Ancestral Healing make crit pay twice (timesaver) |
| Spirit | 0.45 | D | sixtysim 0.74; ForeverPlusPlus 0.5; timesaver 0.30; codex 0.10 |
| Haste rating | 0.30 | S | sixtysim 0.24 to 0.40; ForeverPlusPlus 0.3. Rare |
| Stamina | 0.10 | S 1src | codex; timesaver 0.25 |
| Armor | 0.002 | S 1src | timesaver |
| Hit, Expertise, Strength, Agility, AP, Defense, weapon DPS | 0 | D | |
| Mana (flat) | 0.03 | S 1src | codex; one test item. Ignore |

**Caps:** none for healing. Crit has no cap. Healing crit from talents is already about 10% (Tidal Mastery, Thundering Strikes) (timesaver).
**Leveling vs 60:** timesaver (2026-12-16) says leveling Resto kills with damage spells between dungeons: Spell Damage, spell hit, Spell Piercing for questing, healing, Intellect, Spirit for dungeons. Hearthproof (Nov 16): Healing > Int > MP5 > Spirit > Crit/Haste. The addon cannot know the activity, so use the healing table for a Resto-spec player and set Spell Power to 1.00 (it counts either way). Rule: below 60 raise Spirit to 0.60 and Intellect to 1.00.
**Not for this spec:** Strength, Agility, AP, Hit, Expertise, Defense, weapon DPS, damage-only gear.

---

## 3. Warrior

Shield and weapon access: see 1.6. Rage facts that matter for scoring: auto-attack rage is normalized by base weapon speed (2H: speed x 4.5, 1H main: x 3.46, off-hand half), so a stronger weapon does not give more rage per swing. A white crit pays double rage. Source: Icy Veins Arms (updated Nov 4) and Fury (updated 2026-12-17).

### 3.1 Arms

**Role:** melee DPS, two-hander. Slow two-handers are better for Mortal Strike and Slam (Icy Veins). Weaponmaster 5/5 gives sword (5% extra attack), axe or polearm (+5% crit), mace or staff (15% armor ignore) (timesaver, 2026-12-05). Pick higher raw damage first. Armor: plate from 40, mail before.
**Avoid:** shields, off-hands, Intellect, Spirit, spell power and healing, mp5.

**Priority:**
- Icy Veins (Nov 4): weapon DPS > Hit (8%) > Expertise (6.5%) > Crit > Strength. Then Haste, Agility, AP.
- timesaver (2026-12-05, verified 2026-12-16): Hit 8% > Expertise 6.5% > Crit > Strength > Agility > Haste > hit past 8%. "An Agility item usually wins only when it has about 1.5x the Agility the other item has Strength."
- sixtysim (2026-12-18, Strength = 1.00, 8.0% hit set): Crit rating 0.96, Expertise 0.94, Agility 0.73, Haste rating 0.71, AP 0.45, Armor Pen 0.23, Hit rating 0.07, MH weapon DPS 7.95.
- Sim presets (master 2026-12-16), AP = 1: Pre-BiS Arms Strength 2.2, Agility 1.76, Crit 2.32, Haste 1.29, Expertise 1.57, Armor Pen 0.46, Hit 5.03 (below cap), MH DPS 16.71. BiS Arms: Agility 1.85, Crit 2.38, Haste 1.36, Expertise 1.64, Hit 0.09, DPS 17.27.
- forever-codex (2026-12-19): weapon DPS 14.0, Strength 2.0, Hit 1.75, Haste 1.75, Crit 1.18, AP 1.0, Expertise 0.88, Agility 0.83.
- timesaver weights (AP units): 1% hit to 8% = 47, 1% crit 27, DPS 14, Strength 2, Agility 1.3, Stamina 0.25.

**Weights (Strength = 1.00):**

| Stat | Weight | Tag | Basis |
|---|---|---|---|
| Main-hand 2H weapon DPS (per DPS) | 7.80 | S | sixtysim 7.95; preset 16.71/2.2 = 7.6 and 17.27/2.2 = 7.85; timesaver 7.0 |
| Strength | 1.00 | S | |
| Critical Strike rating | 1.05 | S | sixtysim 0.96; presets 1.05 and 1.08; timesaver 0.97. Per 1% = 14.7 |
| Agility | 0.78 | S | sixtysim 0.73; presets 0.80 and 0.84; timesaver 0.65 |
| Haste rating | 0.65 | S | sixtysim 0.71; presets 0.59 and 0.62. Rare |
| Expertise rating, below 6.5% | 0.80 | S | sixtysim 0.94; presets 0.71 and 0.75 |
| Expertise above 6.5% | 0 | D | |
| Hit rating, below 8% | 2.30 | S | preset 5.03/2.2 = 2.29; timesaver 4.7/2 = 2.35 |
| Hit rating, above 8% | 0.05 | S | sixtysim 0.07; BiS preset 0.04. White swings only |
| Attack Power | 0.45 | S | 1 / 2.2 |
| Armor Penetration | 0.22 | S | sixtysim 0.23; presets 0.21 to 0.23 |
| Stamina | 0.10 | G | timesaver 0.125; codex 0.05 |
| Armor | 0.005 | S 1src | timesaver |
| Intellect, Spirit, Spell Power, healing, mp5 | 0 | D | no combat use (timesaver "What each stat gives": Intellect and Spirit do nothing in a fight) |
| Defense, Dodge, Parry, Block | 0 | D | |

**Caps:** hit 8% (80 rating) for specials and white with a 2H. Dwarf +1%. Expertise 6.5% (65 rating) from behind. Hit above 8% only helps nothing else; that is why it drops to 0.05.
**Leveling vs 60:**
- Hearthproof (Nov 16): leveling order for Arms and Fury is weapon DPS > Strength > Hit > Crit > Agility > Stamina; hit before crit against higher-level mobs; expertise ignored. Gear scoring 31 to 60: Strength 1, AP 0.5, hit and crit rating 1 each, Agility then Stamina as tie breakers. 14 AP or 7 Strength adds 1 DPS.
- timesaver leveling: weapon damage, Strength, Hit, Crit, Stamina. Weapon is the biggest upgrade.
- Mobalytics user guide (2026-10-28, one author, no testing past 30) wants Spirit and Stamina early. I do not use it.
- Rule: below 60, use the table, but set Hit below-cap to 1.5 and Stamina to 0.15 until level 40 (G). Hearthproof's "hit and crit rating count as 1 per point" is lower than the sim, and it is labelled BETA, so I keep the sim.
**Not for this spec:** Intellect, Spirit, Spell Power, healing, mp5, Defense/Dodge/Parry/Block rating, shields.

### 3.2 Fury

**Role:** melee DPS. Dual wield 1H pair is the main build; a Fury 2H build also exists (talents differ, sim ships both). Dual wield needs level 20. Armor: plate from 40.
**Avoid:** Intellect, Spirit, spell stats, mp5, shields (a shield removes the dual-wield build).
Weapon note: timesaver puts "Weapon Skill 305" first for Fury, calling it rare. The sim lists 9 items with weapon skill, so I weight it 0. 1src.

**Priority:**
- Icy Veins (updated 2026-12-17): weapon DPS, Hit (8% specials; 17% gear semi hard cap with Furious Precision; 27% hard cap for white hits), Expertise 6.5%, Crit, Strength.
- timesaver (2026-12-05): Weapon skill, Hit to 9%, Crit, Strength, Agility, Stamina.
- sixtysim (2026-12-18, Strength = 1.00, 8.3% hit): Expertise 1.02, Haste rating 0.97, Crit rating 0.92, Hit rating 0.78, Agility 0.68, AP 0.45, Armor Pen 0.21, MH DPS 4.97, OH DPS 1.88.
- Sim presets, AP = 1 (dates 2026-12-16): BiS Fury (dual wield): Agility 1.69, Hit 2.14, Haste 2.01, Crit 2.21, Expertise 2.29, MH DPS 10.42, OH DPS 4.13. Pre-BiS Fury: MH 12.59, OH 2.66, Hit 1.69, Haste 1.76, Crit 2.26, Expertise 2.35. BiS Fury 2H: Agility 1.87, Hit 0.13, Haste 2.09, Crit 2.51, Expertise 1.65, DPS 14.05. Pre-BiS Fury 2H: Hit 5.17, Haste 2.06, Crit 2.55, Expertise 2.26, DPS 13.89.
- forever-codex: MH DPS 14.0, OH DPS 7.0, Strength 2.0, Hit 1.75, Haste 1.75, Crit 1.18, AP 1.0, Expertise 0.88, Agility 0.83.

**Weights, dual wield (Strength = 1.00):**

| Stat | Weight | Tag | Basis |
|---|---|---|---|
| Main-hand weapon DPS | 5.00 | S | sixtysim 4.97; BiS preset 10.42/2.2 = 4.74; Pre-BiS 5.72; timesaver 7.0 |
| Off-hand weapon DPS | 1.90 | S | sixtysim 1.88; BiS preset 1.88; Pre-BiS 1.21; timesaver 4.4 |
| Strength | 1.00 | S | |
| Critical Strike rating | 0.97 | S | sixtysim 0.92; presets 1.00 and 1.03; timesaver 0.97 |
| Haste rating | 0.90 | S | sixtysim 0.97; presets 0.91 and 0.80. Rare |
| Expertise rating, below 6.5% | 1.00 | S | sixtysim 1.02; presets 1.04 and 1.07 |
| Agility | 0.72 | S | sixtysim 0.68; presets 0.77 |
| Hit rating, below 8% | 2.30 | D | no Fury number under the cap. Taken from Arms 2.29 and timesaver 2.35 |
| Hit rating, 8% to 27% (white hits) | 0.80 | S | sixtysim 0.78; presets 0.77 and 0.97 |
| Hit rating, above 27% | 0 | D | |
| Attack Power | 0.45 | S | |
| Armor Penetration | 0.20 | S | |
| Stamina | 0.10 | G | |
| Armor | 0.005 | S 1src | |
| Intellect, Spirit, spell stats, mp5, Defense, Dodge, Parry, Block | 0 | D | |

**Weights, Fury 2H variant:** use the Arms table with these changes: weapon DPS 6.3, Crit 1.15, Agility 0.86, Haste 0.95, Expertise 0.90 below 6.5%, Hit below 8% 2.35, Hit above 8% 0.05 (all S from the Fury 2H presets, divided by 2.2). The addon cannot see the build, so use the dual wield table when the player has a one-hander plus a second weapon equipped, otherwise the 2H table.

**Caps:** hit 8% for specials, up to 27% for white hits when dual wielding; Furious Precision adds 10% off-hand (Icy Veins). Expertise 6.5%.
**Leveling vs 60:** Hearthproof and timesaver both say weapons first, then Strength, then hit, crit, Stamina. Use Arms leveling rules. Two good weapons matter even more than for Arms (timesaver).
**Not for this spec:** Intellect, Spirit, spell stats, mp5, Defense/Dodge/Parry/Block rating, shields.

### 3.3 Protection

**Role:** tank. One-hander plus shield. Dual wield is available but the guides treat sword and board as the tank build (equipping an off-hand weapon adds a 19% white miss penalty; a shield does not, Icy Veins). Armor: plate from 40. Weapons: highest raw DPS one-hander, not the slowest, because Revenge and Shield Slam do not scale with weapon damage (Icy Veins leveling note, from 2026-11-06 file; Icy Veins Prot Warrior updated Nov 4).
**Avoid:** Intellect, Spirit, spell stats, mp5, Strength-only DPS gear with no Stamina or defensive stats, two-handers, caster Spell Power items (note Vanguard Greathelm has spell power; it is worth 0 for a warrior).

**Priority (sources split by balance of survival vs threat):**
- Icy Veins (Nov 4): defensive Stamina, Armor, Agility, avoidance, Defense. Offensive Expertise, Hit, Agility, Strength, Stamina. Defense is last because Shield Block removes crits.
- timesaver (2026-12-04, updated 2026-12-05): balanced "start here": Expertise to 6.5%, Stamina, Hit to 8%, Expertise to 14%, Crit, Armor, Agility, Block Value, AP and Strength, Defense to 440, Haste, avoidance last.
- forever-codex (Stamina = 1): Defense 2.04, Stamina 1.00, Dodge 0.89, Block 0.85, Parry 0.71, Agility 0.68, Strength 0.35, MH DPS 0.30, AP 0.15, Health 0.10 (identical to Prot Paladin, so templated).
- Sim presets (survival model: 0.6 x threat weights with Strength = 1, plus 1.15 x TMI weights with Stamina = 1; master 2026-12-19). BiS Offensive set: Stamina 1.15, Strength 0.64, Agility 0.74, AP 0.27, Crit 0.47, Haste 0.33, Expertise 0.95, Defense 0.61, Block Value 1.10, Dodge 0.28, Parry 0.27, Armor 0.10, MH DPS 1.35, Block rating 0. BiS Balanced: Strength 0.63, Agility 0.66, Hit 0.68, Crit 0.49, Haste 0.28, Expertise 0.79, Defense 0.50, Block Value 0.95, Dodge 0.20, Parry 0.22, Armor 0.08, DPS 1.32. Pre-BiS sets have much larger Expertise (2.16 to 3.55) because the gear is far below cap.
- sixtysim (2026-12-18, threat only, Strength = 1): Expertise 1.60, Crit 0.72, Haste 0.61, Block Value 0.51, AP 0.44, Agility 0.31, Hit 0.16, Stamina 0.05, Defense, Dodge, Parry negative. This sim assumes healers keep you alive, so it undervalues survival. I use it only to confirm threat ordering.

**Weights (Stamina = 1.00):** sim numbers divided by 1.15.

| Stat | Weight | Tag | Basis |
|---|---|---|---|
| Stamina | 1.00 | S | |
| Health (flat, if an item shows it) | 0.067 | D | 1 Stamina = 15 health |
| Armor and Bonus Armor | 0.07 | S | BiS presets 0.07 to 0.10 /1.15 = 0.07 to 0.09; timesaver 0.032 |
| Defense rating | 0.50 | D | sim 0.28 to 0.53 (Pre-BiS to BiS /1.15). My math: 1 Defense = about 0.16% avoidance and 0.04% less crit taken. 0.16% of about 6,000 effective health = 10 HP = 0.65 Stamina. So 0.5 to 0.7. codex 2.04 and timesaver 0.72 bracket it. Above 440 total skill drop to 0.25 (G) |
| Dodge rating | 0.20 | D | sim 0.17 to 0.24; my math 1% dodge = 12 rating, about 4 Stamina per 1%, so 0.33. codex 0.89, timesaver 1.0 |
| Parry rating | 0.20 | D | sim 0.19 to 0.23; math 4 Stamina per 1% / 15 = 0.27 |
| Block rating | 0.10 | G | sim measures about 0; timesaver 0.8; codex 0.85. Block still feeds Revenge and Shield Specialization rage |
| Block Value | 0.80 | S | BiS presets 0.83 to 0.96; timesaver 0.20. Shield Slam damage scales with it |
| Strength | 0.55 | S | presets 0.55 to 0.56; timesaver 0.80; codex 0.35 |
| Agility | 0.57 | S | presets 0.57 to 0.64. Cross-check: 2 armor x 0.07 + dodge + crit math gives 0.56. timesaver 1.12 |
| Attack Power | 0.23 | S | presets 0.23; timesaver 0.40; codex 0.15 |
| Weapon DPS (1H main hand) | 1.15 | S | presets 1.15 to 1.17; timesaver 2.8; codex 0.30 |
| Expertise rating, below 6.5% | 1.00 | D | BiS 0.69 to 0.83, Pre-BiS 1.9 to 3.1. timesaver puts it first. Use 1.0 |
| Expertise rating, 6.5% to 14% | 0.50 | D | timesaver "worth half past the soft cap" |
| Expertise above 14% | 0 | D | |
| Hit rating, below 8% | 0.60 | S | BiS Balanced preset 0.68/1.15 = 0.59. timesaver 2.4 (generic) |
| Hit rating, above 8% | 0.03 | S | presets 0.02 to 0.06 |
| Critical Strike rating | 0.42 | S | presets 0.38 to 0.43; timesaver 0.97. Crit also gives double rage on white swings |
| Haste rating | 0.25 | S | presets 0.24 to 0.29; timesaver 0.84 |
| Health regen (hp5) | 0.08 | S | presets 0.06 to 0.11 /1.15. Rare |
| Armor Penetration | 0.10 | S | presets 0.10 |
| Intellect, Spirit, Spell Power, healing, mp5 | 0 | D | |

**Caps:** hit 8%; expertise 6.5% soft (dodge) and 14% hard (parry) because tanks attack from the front; Defense 440 for crit immunity; Dwarf, Night Elf dodge racial. Avoidance sum 102.4% is the Classic crush cap, whether Forever needs it is unclear (timesaver; Icy Veins).
**Leveling vs 60:** Icy Veins leveling (from the 2026-11-06 file): weapon damage first, then Hit and Expertise, Strength, Agility or Crit, Armor and Stamina, Defense last. Hearthproof (Nov 16): Armor and Stamina first, then weapon damage; Strength for threat and block value; Hit keeps Taunt and Sunder landing; Crit last; Bonus armor, Defense, Intellect, Spirit counted as nothing. timesaver leveling: Weapon, Strength, Stamina, Armor, Agility. The sources disagree about weapon vs Stamina. Rule: below 60 raise Weapon DPS to 2.0 and Strength to 0.80, set Defense to 0.2 (G), keep Stamina and Armor.
**Not for this spec:** Intellect, Spirit, Spell Power, healing, mp5, two-handers (a tank needs the shield), Spell Damage Done.

---

## 4. Paladin

Paladin and Warrior share plate from 40. A Paladin cannot use dagger, fist, staff, and wands do not exist for it, so any "Wand DPS" weight in other tables is wasted (timesaver Holy says so).

### 4.1 Retribution

**Role:** melee DPS with a 2H and Seal of Command (slow weapon preferred) or Seal of Righteousness (fast weapon preferred, flat spell coefficient) (Icy Veins, updated 2026-11-23). Two builds exist: Unsealed Wrath (physical) and Holy Shock (spell power heavy). Two-Handed Weapon Specialization gives 6% Physical and Holy damage with a 2H (timesaver, 2026-12-05). Armor: plate from 40. Polearms from 20.
**Avoid:** daggers, fists, staves (cannot equip), healing-only gear, Spirit, mp5, Defense/Dodge/Parry/Block rating, shields.

**Priority:**
- Icy Veins (Nov 23): Unsealed Wrath build: weapon damage, Hit 8%, Expertise 6.5%, Strength, Spell Power. Holy Shock build: weapon DPS, Hit 8%, Spell Power, Crit, Expertise.
- timesaver (2026-12-05): Hit 8% > Expertise 6.5% > Crit > Haste > Weapon skill > Weapon DPS > Strength > Spell damage > Agility > Intellect > AP > Stamina. Intellect is a damage stat from level 35 because Champion of the Light turns up to 60% of it into spell damage.
- Sim presets, AP = 1 (Retribution presets, master 2026-12-15, hit measured 2% under the cap; Strength is 2.4 here with Divine Strength): Unsealed Wrath: Agility 1.91, Intellect 1.48, Spell Damage 1.95, Holy damage 1.59, Spell Piercing 0.66, Hit 7.76, Crit 2.74, Haste 3.53, Expertise 5.45, Armor Pen 0.23, MH DPS 14.14, mp5 0.01. Holy Shock build: Intellect 1.77, Spell Damage 2.47, Holy 2.06, Hit 7.23, Crit 3.00, Haste 2.73, Expertise 4.81, DPS 14.02.
- sixtysim (2026-12-18, Alliance, Strength = 1.00, item level 66): Expertise 2.38, Haste 1.64, Crit 1.61, Spell damage 1.51, Holy damage 1.42, Agility 1.16, Intellect 1.14, Hit 0.42, AP 0.41, Armor Pen 0.11, DPS 5.41. This set differs from the presets by up to 40% on crit and spell damage, so I treat both as a range.
- forever-codex: weapon DPS 14.0, Strength 2.0, Hit 1.73, Haste 1.73, Crit 1.07, AP 1.0, Expertise 0.86, Agility 0.75, mp5 0.30, Spell Damage 0.25.

**Weights, Unsealed Wrath (Strength = 1.00):** presets divided by 2.4.

| Stat | Weight | Tag | Basis |
|---|---|---|---|
| Weapon DPS (2H) | 6.00 | S | preset 14.14/2.4 = 5.89; sixtysim 5.41; timesaver 7.0 |
| Strength | 1.00 | S | |
| Spell Power / Spell Damage Done | 0.80 | S | preset 0.81; sixtysim 1.51; timesaver 0.75 |
| Holy damage (school) | 0.65 | S | preset 0.66; sixtysim 1.42 |
| Agility | 0.75 | S | preset 0.80; timesaver 0.65; sixtysim 1.16 |
| Intellect | 0.60 | S | preset 0.62; timesaver 0.55; sixtysim 1.14. From level 35 (Champion of the Light) |
| Attack Power | 0.42 | S | preset 1/2.4 |
| Critical Strike rating | 1.15 | S | preset 1.14; sixtysim 1.61; timesaver 0.97. Per 1% = 16.1 |
| Haste rating | 1.45 | S | preset 1.47; sixtysim 1.64. Rare |
| Expertise rating, below 6.5% | 2.20 | S | preset 2.27; sixtysim 2.38. A dodged swing also loses its seal proc |
| Expertise above 6.5% | 0.10 | D | parry only matters from the front |
| Hit rating, below 8% | 3.00 | S | preset 3.23; timesaver 2.35 |
| Hit rating, above 8% up to 17% | 0.40 | S | sixtysim 0.42. Judgement and seals are ranged/melee, so spell hit matters little (timesaver 2026-12-05) |
| Armor Penetration | 0.10 | S | preset 0.10; sixtysim 0.11 |
| Spell Piercing | 0.30 | S 1src | preset 0.66/2.4 = 0.28 |
| mp5 | 0.05 | S | sixtysim 0.06; preset 0.00 |
| Stamina | 0.12 | G | timesaver 0.25 AP / 2 |
| Armor | 0.005 | S 1src | |
| Spirit, healing, Defense, Dodge, Parry, Block | 0 | D | |

**Holy Shock build:** same table but Spell Power 1.03, Holy damage 0.86, Intellect 0.74, Crit 1.25, Haste 1.14, Expertise 2.0, Hit 3.0, weapon DPS 5.85 (presets / 2.4). Seal of Righteousness likes a faster weapon (Icy Veins), so lower weapon DPS to 5.0 if the item is more than 0.5 speed faster. The addon cannot see the build, so ship the Unsealed Wrath table as default.

**Caps:** melee hit 8% (Precision gives 3% in the timesaver build, so 5% from gear). Expertise 6.5%. Spell hit 17% is not needed.
**Leveling vs 60:** Hearthproof (Nov 16, BETA): levels 1 to 30 weapon DPS > Hit > Crit ~ Spell Power > Strength > Stamina. 31 to 60 adds Intellect (0.6 spell power each with 5/5 Champion of the Light) before Stamina. Its scoring: Hit, Crit, Spell Power, Strength 1 each, AP 0.5, Intellect 0.6, Agility, Spirit, Defense 0. timesaver says Strength and weapon damage first while leveling, and Intellect only matters from 35. Rule: below 35 set Intellect to 0.15, Spell Power to 0.5; below 60 scale Hit, Crit, Expertise by level/60. Hearthproof's "Hit, Crit, SP, Str equal" is not rescaled against the sim; I keep the sim.
**Not for this spec:** Spell Healing Done, Spirit, Defense/Dodge/Parry/Block rating, mp5-only items, shields (a 2H spec).

### 4.2 Holy

**Role:** healer. Dungeon healing from level ~20, Holy is slow solo (existing 2026-11-03 research). Armor: plate from 40. Weapons: 1H plus shield, or a Libram, no wands. Holy is also the usual second spec at 40 (existing research, Blizzard Sept 30 via Hearthproof).
**Avoid:** Strength, Agility, AP, weapon DPS, Expertise, Hit (heals do not miss), Spell Damage Done.

**Priority:**
- Icy Veins (Dec 12): Intellect, Crit, Healing Power, Spirit, mp5. (Healing Power placed third, a different order from the sims.)
- timesaver (2026-12-16, verified 2026-12-18): Healing power > Intellect > Crit > Spirit > Stamina. "Most of your crit comes from Intellect, so Intellect ranks above it."
- sixtysim (2026-12-18, healing = 1, Alliance): mp5 2.57, Crit rating 2.15, Intellect 1.89, Haste rating 1.20, Spirit 0.55. Holy Light scales 71.4% and Flash of Light 42.9% of healing power. The page says Spirit works at 30% while casting.
- forever-codex (2026-12-19): mp5 1.50, Spell Healing 1.00, Spell Power 1.00, Intellect 0.53, Crit 0.30, Stamina 0.10, Spirit 0.05.
- timesaver weights (healing units): 1% crit 8, Healing 1, Spell Power 1, mp5 1, Intellect 0.60, Spirit 0.30, Stamina 0.25.
- ForeverPlusPlus defaults: mp5 2.0, Intellect 0.75, Spirit 0.15, 1% crit 8, haste 3 per 1%.

**Weights (Healing = 1.00):**

| Stat | Weight | Tag | Basis |
|---|---|---|---|
| Spell Healing Done | 1.00 | S | |
| Spell Power | 1.00 | S | |
| Spell Damage Done, school damage | 0 | D | timesaver: "damage-only stats add nothing to your heals" |
| mp5 | 1.80 | D | sixtysim 2.57; ForeverPlusPlus 2.0; codex 1.50; timesaver 1.0 |
| Intellect | 1.00 | D | sixtysim 1.89 vs 0.53 to 0.75 in guides. Divine Intellect adds +10% |
| Critical Strike rating | 1.40 | D | sixtysim 2.15; timesaver 8/14 = 0.57; ForeverPlusPlus 0.57; codex 0.30. Illumination returns 70% of base mana on a crit, Holy Power +50% crit healing |
| Spirit | 0.30 | D | sixtysim 0.55; timesaver 0.30; ForeverPlusPlus 0.15; codex 0.05 |
| Haste rating | 0.60 | D | sixtysim 1.08 to 1.38; ForeverPlusPlus 0.3. Rare |
| Stamina | 0.10 | S 1src | codex |
| Armor | 0.002 | S 1src | |
| Hit, Expertise, Strength, Agility, AP, weapon DPS, Defense, Dodge, Parry, Block | 0 | D | |

**Caps:** none for heals. Divine Precision gives +8% Holy spell hit in builds that want Holy Shock or Exorcism damage; irrelevant to heal scoring.
**Leveling vs 60:** timesaver (2026-12-16): healing power and Intellect for dungeons, spell damage and Strength for questing, Spirit to drink less. Hearthproof (Nov 16): no Holy priority published. Rule: below 60 use the table with Spirit raised to 0.50 (G). Spell Power stays 1.00 because it also helps questing damage.
**Not for this spec:** Strength, Agility, AP, weapon DPS, Expertise, Hit, Defense, Spell Damage Done only items.

### 4.3 Protection

**Role:** tank with a 1H weapon and shield. Threat comes almost entirely from Holy damage (Consecration, Holy Shield, Judgement, Exorcism), so Spell Power is the main threat stat and weapon DPS barely matters (timesaver 2026-12-05; Icy Veins, Dec 16). Armor: plate from 40. Ranked #4 of 4 threat tanks in sixtysim.
**Avoid:** 2H weapons, Spell Healing Done, Spirit, Strength-only gear, Haste (Icy Veins and timesaver both say weak for threat).

**Priority:**
- Icy Veins (Dec 16): Defense (to 440), Stamina, Hit (to 8%), Expertise (to 6.5%), Spell Power.
- timesaver balanced (2026-12-05, verified 2026-12-17): Stamina, Spell Power, Melee hit 8%, Defense 440, Armor, Expertise 6.5%, Agility, Block chance, Defense past 440, Parry, Dodge, Crit, Spell hit 17%, Expertise 14%, Haste, Strength, Intellect.
- Hearthproof (Nov 16, BETA): Spell Power, Hit, Stamina. Defense, Armor, Block ignored. Main hands scored by Spell Power, Hit, Stamina. Shields by armor, Spell Power, Stamina.
- sixtysim (2026-12-18, threat only, Strength = 1): Spell damage 3.13, Expertise 3.11, Holy damage 3.01, Hit 2.91, Crit 2.38, Haste 1.81, Agility 1.35, AP 0.42, Intellect 0.17, Stamina 0.13, defensive stats negative. Ranking of threat stats only.
- forever-codex: same as Prot Warrior (templated): Defense 2.04, Stamina 1.00, Dodge 0.89, Block 0.85, Parry 0.71, Agility 0.68, Strength 0.35, DPS 0.30, AP 0.15, Spell Power 0.15. Do not trust the Spell Power number.
- timesaver weights (Spell Power = 1): 1% melee hit 21, 1% crit 12, 1% dodge 15, 1% parry 15, 1% block 8, weapon DPS 3, Stamina 2, Defense 1.5, Agility 0.5, Strength 0.4, Healing 0.3, Block Value 0.3, Intellect 0.1, Armor 0.05. Also "1% of": expertise before 6.5% = 15, hit 8% to 17% = 9, expertise 6.5% to 14% = 7.5, haste 7.

**Weights (Stamina = 1.00):** timesaver divided by 2, avoidance and defense replaced by the Warrior sim and math (Paladin has no sim EP).

| Stat | Weight | Tag | Basis |
|---|---|---|---|
| Stamina | 1.00 | S | |
| Health (flat) | 0.067 | D | |
| Spell Power | 0.50 | S 1src | timesaver 1/2. sixtysim shows it is the top threat stat |
| Spell Damage Done, Holy damage | 0.50 | D | all Paladin damage spells are Holy (timesaver coefficients table) |
| Spell Healing Done | 0.15 | S 1src | timesaver 0.3/2 |
| Defense rating | 0.55 | D | Warrior sim 0.50, same math; timesaver 0.75 |
| Dodge rating | 0.25 | D | Warrior sim 0.20; timesaver 0.63; math 0.33 |
| Parry rating | 0.20 | D | Warrior sim 0.20; timesaver 0.50 |
| Block rating | 0.50 | G | Holy Shield and Shield Specialization are block-based. timesaver 0.80; Warrior sim 0 |
| Block Value | 0.15 | S 1src | timesaver 0.3/2 |
| Armor and Bonus Armor | 0.06 | D | Warrior sim 0.07; timesaver 0.025 |
| Agility | 0.50 | D | armor 2 x 0.06 + dodge + crit math = 0.55; timesaver 0.25 |
| Strength | 0.25 | S | timesaver 0.20; codex 0.35 |
| Weapon DPS (1H) | 1.50 | S 1src | timesaver 3/2. Holy Strike and Seal of Fury use it |
| Melee hit rating, below 8% | 1.05 | S 1src | timesaver 21/10/2 |
| Hit rating, 8% to 17% | 0.45 | S 1src | timesaver 9/10/2 (spell hit) |
| Hit above 17% | 0 | D | |
| Expertise rating, below 6.5% | 0.75 | S 1src | timesaver 15/10/2 |
| Expertise 6.5% to 14% | 0.38 | S 1src | timesaver 7.5/10/2 |
| Critical Strike rating | 0.43 | S 1src | timesaver 12/14/2 |
| Haste rating | 0.35 | S 1src | timesaver 7/10/2. Weak for threat |
| Intellect | 0.15 | G | timesaver 0.05; Intellect pays for Consecration mana; ForeverPlusPlus 0.45 |
| Attack Power | 0.10 | G | codex 0.15; timesaver 0 |
| mp5 | 0.30 | G | ForeverPlusPlus 1.0; sixtysim -0.07 |
| Spirit | 0 | D | |

**Caps:** melee hit 8% (Precision gives 3%), spell hit 17% (Divine Precision), expertise 6.5% and 14%, Defense 440. Avoidance total 102.4% for crush immunity (Classic rule, Forever unclear).
**Leveling vs 60:** Hearthproof (Nov 16): Spell Power, Hit, Stamina; Strength near the bottom. Existing 2026-11-03 research lists Protection behind Retribution for solo speed. Rule: below 60 use this table but set Spell Power to 0.70, Weapon DPS 1.0, and Defense 0.2.
**Not for this spec:** Spell Healing Done only items, Spirit, two-handers, Haste, Strength-only gear.

---

## 5. Cross-spec checks the addon can use

- **Spell Power on a Warrior or melee Paladin or Shaman Enhancement?** Warrior 0 (no spells). Enhancement 0.65 of a Strength point. Ret 0.80. A plate chest with Strength 19, Stamina 22, Intellect 17, spell power 15, expertise 16 (Justice Breastplate, https://foreverbis.net/paladin/retribution/horde/) scores for Ret: 19 + 0.12x22 + 0.60x17 + 0.80x15 + 2.2x16 = 19 + 2.6 + 10.2 + 12 + 35.2 = 79 (expertise below cap). Same item for Prot Paladin: Stamina 22, Strength 19x0.25 = 4.8, Int 17x0.15 = 2.6, SP 15x0.5 = 7.5, Expertise 16 x 0.75 = 12 = 48.9.
- **Hit rating weight collapses at cap.** An item with +20 hit is worth about 70 Strength-points on an under-capped Enhancement Shaman (3.5 x 20) and about 6 once capped (0.30 x 20). Without the cap tier the addon will overvalue hit by 10x. ForeverPlusPlus found the same bug when it counted hit per percent instead of per rating (ForeverPlusPlus doc, "What was wrong" item 1).
- **Expertise** works the same way: 2.2 per point under 65 rating, 0 above (melee DPS from behind).

---

## 6. Open questions

- GetItemStats keys and wording on live items (1.4). Needs one live `/dump C_Item.GetItemStats(...)`.
- Haste and Expertise conversion (10 per 1%) is from the sim constants (game-file generated), not from a Blizzard note or a tooltip read. SenseOS (2026-12-05) said Blizzard had not published a formula. Treat as sim-confirmed.
- Mental Dexterity: 100% now. If Blizzard ships 150% later, raise Enhancement Intellect to about 1.35.
- Sims use "Classic's resistance numbers" for spell hit (17% boss, 6% adds) (sixtysim Elemental page). Forever's own table is not public.
- Weights come from pre-raid and early-raid gear sims. They will drift as raid tiers fill in (Hyjal Summit and Barrow Deeps loot appears in sixtysim's banner, 2026-12-18).
- Weapon skill (Fury priority in timesaver, Ret in timesaver) is on 9 items; weighted 0 here.
- Level 40 armor steps (plate, mail) are Classic rules read from client data, not announced by Blizzard.

## 7. Guess and single-source list

**Guess (G):**
- Elemental: mp5 0.30, Spirit 0.10, Stamina 0.10.
- Enhancement, Arms, Fury, Retribution: Stamina 0.10 to 0.12.
- Prot Warrior: Block rating 0.10; Defense above 440; leveling overrides.
- Prot Paladin: Block rating 0.50, Intellect 0.15, Attack Power 0.10, mp5 0.30.
- All leveling rules (level/60 scaling is timesaver's own rule, 1src).

**Single source (1src):**
- Enhancement: Hit below 8% (3.50), Expertise (2.20), Fire damage, Spell Piercing, Armor.
- Elemental and Resto and Holy: Armor 0.002; Stamina 0.10 (codex); Mana.
- Fury: weapon skill (timesaver); all Hit below 8% (derived from Arms).
- Prot Paladin: nearly every number comes from timesaver alone (Spell Power 0.50, Healing 0.15, Block Value, Weapon DPS 1.50, hit/expertise/crit/haste tiers). No sim EP exists for it, so these are the weakest numbers in the file.
- Prot Warrior: Defense and avoidance rest on one sim model plus my math.
- Resto and Holy: Intellect, mp5, crit are derived from a split between a sim (high) and guides (low). Real value is uncertain by a factor of 2.
