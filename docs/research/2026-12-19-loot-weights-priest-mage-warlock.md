# Loot weights for WoW Forever: Priest, Mage, Warlock (researched 2026-12-19)

Purpose: numbers an addon can use to score a drop per spec (sum of stat x weight). Client build seen in sources: 1.60.1.71542 (hotfixes to 2026-12-19). Level 60 unless noted.

Tags: **sourced** = a published sim or guide number. **derived** = I computed it, derivation shown. **guess** = no source, my call. **single** = one source only. "Classic value, Forever unconfirmed" where that applies.

Existing 2026-11-03 research was re-checked. One thing it had is now stale: Stamina is 15 health per point since the 2026-12-01 hotfix (it said 10). Also Haste and Spell Piercing both exist on gear now, which the old notes did not cover.

## 0. Shared facts (apply to every spec below)

### Item stat lines the addon will see
- Hit, crit and haste are ratings in the client data: 10 hit rating = 1%, 14 crit rating = 1%, 10 haste rating = 1%, flat at every level. Sources: https://foreverdb.net/stats (client build 1.60.1.71542, extracted 2026-12-19), https://raiddex.com/en/wow-forever/ratings (undated), https://wowforever.kickegg.net/articles/forever-combat-ratings-conversion (2026-11-06, from wowsims client data).
- The tooltip text still shows percent. Example item (Heretic Cowl, https://zephras.com/forever/enUS/item/240141/, undated): "Improves your chance to hit by 2.0%", "Improves your chance to get a critical strike by 1.0%", "Increases your attack speed and casting speed by 2.0%". The HSW-Forever addon confirms the same wording (https://github.com/rwisdom/HSW-Forever, undated). So the addon must handle both: GetItemStats rating keys, or tooltip percent text. Weights below are given per 1% and per rating point.
- Crit and hit are merged across melee and spell. Gear lines are just "critical strike" and "hit".
- Spell damage and healing split into three item lines (all single-sourced from item databases, but consistent across 4 sites):
  - **Spell Power** = "Increases damage and healing done by magical spells and effects". Counts fully for damage AND healing (https://www.wowhead.com/forever/guide/classes/priest/holy/stat-priority-pve-healer, 2026-12-11).
  - **Spell Healing Done** (healing only) usually comes with **Spell Damage Done** at about one third. Example: Elderwild Pants +40 healing +13 spell damage (https://foreverdiff.com/items/page/10/, Dec 5 build; https://metammo.com/wow-forever/item-changes, Dec 9 build; https://metabot.gg/en/wow-forever/guides/item-changes-vs-classic, 2026-10-29). Wowhead states healing power gives one third as much spell damage (Holy page above).
  - **School damage** lines exist: "+N Shadow spell damage", Fire, Frost, Arcane (e.g. Fel Cape +15 Shadow spell damage, metammo). Gear "of Shadow Wrath" carries Shadow damage (Wowhead Shadow page, 2026-12-08).
- **Mana per 5 sec** appears as "+N Mana Regeneration" (foreverdiff).
- **Spell Pierce / Spell Piercing** replaced Spell Penetration. Item text: "Your spells pierce N Magical Resistance" (https://conquestcapped.com/guides/wow-forever/wow-forever-stats/, 2026-11-01, hotfixes to Nov 9; https://github.com/XNWLK/WarlockSIM/blob/main/MECHANICS.md, undated). It works past zero resistance, adds damage in 10% steps, and does nothing under a 6-point breakpoint at level 60 (Wowhead Shadow page; WarlockSIM). Its gain per point shrinks as you stack it: share = pierce / (pierce + 499) at level 60 (WarlockSIM, fitted to combat logs; single). 15 pierce = about +2.9% on direct hits, DoT ticks get nothing (WarlockSIM). Binary spells also gain 1/6 % hit per point (WarlockSIM, 2026-12-15 study; single).
- **Haste** exists on a few items (Heretic Cowl +2% cast speed), plus Troll Berserking, Skyborne Wind Blessed 2%, glove enchant 1%, Warlock Spellstone 1-2% (conquestcapped stats page). Haste speeds casts and GCD down to 1 s, not DoT ticks or HoT ticks (Wowhead Disc and Holy pages).
- Stamina: 15 health per point above the first 20, since the 2026-12-01 hotfix (Wowhead Holy page 2026-12-11; https://www.warcrafttavern.com/forever/guides/stats/ undated; timesaver pages). foreverdb says 10 because its table is client data without the server hotfix. Trust 15.
- Intellect: 15 mana per point. Spell crit per Intellect at 60: Priest 59.5 (Wowhead says 59.2), Mage 59.5, Warlock 60.5 (foreverdb; Wowhead class pages).
- Spirit regen (not casting for 5 s): Priest 13 + Spirit/4 per 2 s, Mage 13 + Spirit/4, Warlock 8 + Spirit/4 (Wowhead; timesaver). Warlock Life Tap adds +1 mana per Spirit (1.2 with 2/2 Improved Life Tap) (Wowhead Warlock pages 2026-12-05; timesaver Affliction).
- Hit cap vs a level 63 raid boss: 17% for spells. Same level 4%, one level above 5% (timesaver Affliction table, https://timesaver.gg/guides/wow-forever/warlock/affliction/stats). Icy Veins labels 17% "not yet confirmed for Forever" (via timesaver pages). The 17% is shared by foreverdb, Wowhead, all sims. The client is level 63 for boss in sims (swingtimer).
- Crit multiplier: spell crit 150% base. Shadowform +100% to Shadow crit bonus (200%), Arcane Mind (Arcane), Ruin (Destruction), Pandemic (Warlock DoTs) similar (Wowhead pages).
- Wands no longer get spell power (2026-09-24 Blizzard note, per prior research via hearthproof). Wand DPS is weighted in timesaver as 2 to 3 SP per DPS, single source.
- Below level 60, timesaver scales hit and crit weights by bracket level / 60 (brackets of 5, minimum 5). Use that rule for leveling (single source).

### Weapon and armor (Priest, Mage, Warlock)
- Armor: cloth for all three. Heretic Cowl shows "Head Cloth" and Method's pre-raid lists are cloth (https://www.method.gg/wow-forever/class-guides/shadow-priest/bis-gear-and-stats, 2026-12-04). "Cloth only, no higher armor ever" is **Classic value, Forever unconfirmed**. Agility and Strength on cloth are junk (Wowhead).
- Weapons (https://rankedboost.com/world-of-warcraft/forever/weapon-trainers/, checked 2026-11-12, data 2026-12-19):
  - Priest: 1H mace (starts known), wand (starts known), dagger and staff (trainer). No swords.
  - Mage: dagger, 1H sword (trainer), staff and wand (start known except Skyborne).
  - Warlock: dagger and wand (start known), 1H sword and staff (trainer).
  - Off-hand: guides exist for all three, off-hand rules not explained on the page. Method lists Tome of Shadow Force and Spirit of Aquementas as Priest off-hands.

## 1. How to read the weight tables

- Spell Power (damage) = 1.00 for DPS specs. For Disc/Holy, Healing = 1.00.
- "per 1%" and "per rating" columns. per rating = per 1% / 10 for hit and haste, / 14 for crit.
- **Rec** is my recommended number. Where sims disagree I say so and show the range. All Rec values are tagged.
- Hit is capped. Weight is full below the cap and 0 above it. Suggested addon rule: count hit only up to (cap minus talent hit minus other gear). Do not tell the player a hit item is junk below the cap.
- Intellect cross-check (derived): Int adds crit at 1% per ~59.5 Int, so its floor value = crit weight per 1% / 59.5. Shadow 14 / 59.5 = 0.24, matches the sims' 0.28 to 0.29, so Shadow Int is almost only crit. Frost 9.5 / 59.5 = 0.16, matches sims 0.16 to 0.24. Arcane sims show 1.0 to 1.2, much more than the floor because Arcane Blast adds 12% of Int as damage per stack and mana matters.

## 2. Source reliability notes

- **timesaver.gg** pages (updated 2026-12-05, verified after hotfixes 2026-12-15 to 12-18, weights dated 2026-12-01) are rounded "Upgrade Finder" weights, rounded to heuristics: crit and hit values look like round constants (12, 10, 7). Not a clean sim. Good for ordering, weaker for numbers. **All timesaver numbers are single-source for their exact value** unless a sim agrees.
- **swingtimer.com** (2026-12-19, WoWSims Forever commit 53e2b3e, item DB 1.60.1.71542, 20k fights, level 63 boss, 120 s fight) is a real sim, per spec preset builds. Hit weights are near 0 because the preset gear already caps hit. Healer weights are mana-limited and large.
- **naowh.gg** (updated 2026-12-02): sims with Wowhead raid talents and BiS. Healers "priced like Healer Stat Weights". Where a build was at hit cap or never ran out of mana, that stat keeps a previous weight, so hit and mp5 there are partly carried over.
- **sixtysim.com** (2026-12-18, Shadow only, page still marked updating): single sim, iLvl 69.2 gear, 1 boss 3 min. Per-fight tables.
- **wowforeverbislist.com** (undated, "updated daily"): order only, from WoWSims. **mythicsim.com**: order only, page badge says 20 Dec 2026 (after today, date unreliable).
- Wowhead guides: Shadow 2026-12-08, Holy 2026-12-11, Frost 2026-12-15, Arcane and Fire 2026-12-05, Warlock all 2026-12-05. **Discipline page is dated 2026-10-30, pre-launch, beta speculation, and still says Stamina 10 health.** Treat it as stale.

---

## 3. PRIEST

### Role, gear, and the key case (healing dungeons, wants a Shadow set)

Roles: Discipline and Holy = healers. Shadow = ranged caster DPS (cannot cast heals in Shadowform, timesaver Shadow page 2026-12-05 update). Cloth, mace/dagger/staff/wand (section 0).

The separation rule (derived from sources above):
1. A healer set values: Healing / Spell Power, Intellect, Spirit, Mana per 5, crit. Hit is worth 0.
2. A Shadow set values: Spell Power, **Shadow damage**, hit (to cap), crit, Spell Pierce, a little Intellect. Spirit and mp5 are near 0 at 60.
3. A "Healing"-only line is worth 0.00 to Shadow. Score the paired "Spell Damage Done" line instead (about one third of the healing number, per the item). If an item shows a healing line with NO damage line, Wowhead says healing power still grants one third as spell damage. I could not verify whether the engine applies that without a printed damage line. Use healing/3 as spell damage for Shadow in that case (derived, **unverified**).
4. "Spell Power" (damage and healing) lines count in full for both. These are the shared pieces of gear.
5. Never score Spell Power for a healer on a "Spell Damage Done" line. For healers that line is worth about 0.15 of Healing (naowh Disc, single).

### 3.1 Shadow Priest (DPS)

Stat order:
- Wowhead 2026-12-08 (https://www.wowhead.com/forever/guide/classes/priest/shadow/stat-priority-pve-dps): Hit to 17% > crit > Spell/Shadow damage > Spell Pierce > Intellect > Spirit > Stamina.
- Method 2026-12-04 (https://www.method.gg/wow-forever/class-guides/shadow-priest/bis-gear-and-stats): Hit to cap > Spell damage > crit > Intellect > Spirit.
- timesaver 2026-12-05 (https://timesaver.gg/guides/wow-forever/priest/shadow/stats): hit > crit > spell/Shadow damage > Intellect > Spirit > Stamina.
- Sim, sixtysim 2026-12-18: Spell Pierce > crit rating > Shadow damage = spell damage > hit rating > Intellect.
- Disagreement: crit above or below spell power. Shadowform crit bonus 200% is why sims put crit above SP.

Hit cap: 17% total. Shadow Focus gives +1% per point to Shadow spells (5 points = 5%), so 12% from gear at 5/5, 13% at 4/5 (Wowhead; Method; timesaver; swingtimer lists 13% on gear for its build). Leveling build takes 4/5.

Weights, Spell Power = 1.00:

| Stat | Rec per point | Rec per 1% | Range seen | Tag |
|---|---|---|---|---|
| Spell Power | 1.00 | | | main |
| Shadow spell damage | 1.00 | | TS 1, naowh 1, sixtysim 1.00 | sourced (3 sources) |
| Healing (healing only line) | 0.00 | | | derived |
| Hit | 1.20 per rating | 12 (to cap, 0 above) | TS 12, naowh 12.1, sixtysim 7.5 (partial), swingtimer 0.3 at cap | sourced (TS + naowh agree) |
| Crit | 1.00 per rating | 14 | TS 10, naowh 13.9, swingtimer 14.6, sixtysim 14.6 | sourced (sims agree) |
| Haste | 0.30 per rating | 3.0 | naowh 6.8, sixtysim 2.5 (3 min boss, negative on adds), TS unscored | derived (between two sims), single-ish |
| Spell Pierce | 2.0 per point (0 if total on gear < 6) | | sixtysim 2.66, wowforeverbislist ranks it first, Wowhead ranks it 4th "less than hit or crit" | single sim, guess for 2.0 |
| Intellect | 0.29 | | sims 0.28 and 0.29, TS 0.45 | sourced (sims) |
| Spirit (60 raid/dungeon) | 0.10 | | swingtimer 0.00, TS 0.40 | guess |
| Spirit (leveling) | 0.40 | | TS 0.40, hearthproof ranks Spirit above Intellect | single |
| Mana per 5 | 0.15 | | sixtysim 0.00, TS 1.00 | guess |
| Stamina | 0.12 | | TS 0.25, naowh 0.05 | guess |
| Wand DPS | 3.0 | | TS 3 | single |
| Strength, Agility, Attack Power | 0 | | | sourced |
| Armor | 0.002 | | TS | single |

Notes on the weights:
- Hit: sixtysim shows 7.53 per 1% on a single boss at its gear, and 0.38 on adds. Reason: its gear is partly capped. Use 12 below cap.
- Crit per rating: 14 / 14 = 1.00. Sixtysim directly lists crit rating 1.04 per point.
- Spell Pierce math (derived): sixtysim says each point is worth 2.66 SP, with no effect for the first 5 points. At 15 pierce a direct hit gains about 2.9% (WarlockSIM). Since the rate falls as you stack, 2.0 is a haircut. Hotfix log: DoTs (Shadow Word: Pain) get nothing from it, Mind Flay and SW:Death are all-or-nothing, Mind Blast and Devouring Plague are partial (Wowhead Shadow).

Leveling vs 60:
- hearthproof (undated, after 2026-09-24): wand DPS > Spirit > Intellect > spell power > Stamina until 41, then from 41 in Shadowform spell power > hit > crit > Intellect. (https://hearthproof.com/classes/priest/leveling/, via prior 2026-11-03 research.)
- Mobalytics Yumytv 2026-11-02: wand DPS > Spirit > spell damage (matters from 40) > Stamina/healing > Intellect (https://mobalytics.gg/wow-forever/classes/priest-leveling-guide-yumytv).
- timesaver: Spirit and Spell Power first while leveling, hit and crit weights scale by level/60.
- So for a level 30 to 59 Shadow set: Spirit up to 0.40, wand DPS 3.0, hit 12 x level/60.

Clearly NOT Shadow: Healing-only lines with no damage line (see rule 3), Strength, Agility, Attack Power, Holy-only damage or Holy crit lines (Holy spells have no resistance and get no pierce; Wowhead). Mana-heavy Spirit or mp5 items with low spell power.

### 3.2 Discipline Priest (healer)

Order:
- Wowhead Disc 2026-10-30 (stale, beta speculation): Healing Power > Intellect > Spirit > crit > Spell Damage > Stamina.
- timesaver 2026-12-05: same order.
- wowforeverbislist undated: Healing Power > crit > mp5 > Intellect > Spirit > Haste.
- Hit not needed. Holy Precision talent can cover hit when soloing (Wowhead Disc).
- Power Word: Shield cannot crit, Renew is periodic and cannot trigger Divine Aegis (timesaver Disc). Divine Aegis absorb 15% of a non-periodic crit heal, capped at 1,200 at level 60 (timesaver, single).
- Wand DPS: 2 per point, solo only (timesaver).

Weights, Healing = 1.00. Two sim families disagree by about 4x on Int, Spirit, mp5 because the sims are mana limited (120 s fight, no drinking):

| Stat | timesaver (rounded heuristic) | naowh sim | swingtimer sim | Rec dungeon default | Tag |
|---|---|---|---|---|---|
| Healing Power | 1.00 | 1.00 | 1.00 | 1.00 | main |
| Spell Power (damage+healing line) | 1.00 | | | 1.00 | sourced (TS) |
| Spell Damage Done only | | 0.15 | | 0.15 | single |
| Crit per 1% | 7 | 14.3 | 17.3 | 11 | derived (range) |
| Crit per rating | 0.50 | 1.02 | 1.24 | 0.79 | derived |
| Haste per 1% | unscored | 21.3 | | 8 | guess (cap by mana, haste costs mana) |
| Intellect | 0.60 | 2.9 | 2.58 | 1.2 | guess (between families) |
| Spirit | 0.50 | 1.45 | 1.38 | 0.8 | guess |
| Mana per 5 | 1.00 | 3.92 | 3.46 | 1.6 | guess |
| Stamina | 0.25 | 0.05 | | 0.15 | guess |
| Hit | 0 | 0 | 0 | 0 | sourced (3) |
| Spell Pierce | 0 | | | 0 | derived (Holy cannot be pierced; Wowhead) |

Dungeon note: sims assume mana runs out in 120 s. In 5-man dungeons with drinking between pulls, mana is rarely the limit, so the real value is nearer the timesaver column. Raid or long boss healing is nearer the sims. Using the middle Rec value is a compromise, not a measured number. Pick the column that matches the player's mana situation if the addon offers a toggle.

Leveling: spell damage gear while leveling (Smite, Holy Fire), then healing power for dungeons (timesaver Holy page, and Wowhead Disc "Spell Power ... particularly good while levelling"). Mental Strength gives Disc +4% Int leveling, +10% at 60 (timesaver Disc).

Clearly NOT Disc: Hit rating, school damage lines (Shadow, Fire), Spell Pierce, Strength, Agility, Attack Power.

### 3.3 Holy Priest (healer)

Order:
- Wowhead Holy 2026-12-11 (https://www.wowhead.com/forever/guide/classes/priest/holy/stat-priority-pve-healer): Healing Power > Intellect > Spirit > mp5 > crit > Stamina.
- timesaver 2026-12-05: Healing > Intellect > mp5 > Spirit > crit > Stamina.
- wowforeverbislist: Healing > mp5 > Haste > Intellect > Spirit > crit.
- Spiritual Guidance 5/5 gives healing equal to up to 25% of your Spirit (20% at the 4/5 dungeon build) and spell damage 8% of Spirit (Wowhead Holy, timesaver). Meditation keeps 50% of Spirit regen while casting. These push Spirit up.
- Hit does nothing for Holy (Wowhead, timesaver).

Weights, Healing = 1.00:

| Stat | timesaver | naowh sim | swingtimer sim | Rec dungeon default | Tag |
|---|---|---|---|---|---|
| Healing Power | 1.00 | 1.00 | 1.00 | 1.00 | main |
| Spell Power (both) | 1.00 | | | 1.00 | sourced (TS) |
| Spell Damage Done only | | not listed | | 0.10 | guess |
| Crit per 1% | 6 | 15.9 | 11.8 | 10 | derived (range) |
| Crit per rating | 0.43 | 1.14 | 0.84 | 0.71 | derived |
| Haste per 1% | unscored | 29 | | 10 | guess |
| Intellect | 0.60 | 3.15 | 4.08 | 1.3 | guess |
| Spirit | 0.40 | 1.61 | 2.63 | 0.9 (+0.25 with 5/5 Spiritual Guidance, derived) | guess + derived |
| Mana per 5 | 1.20 | 4.26 | 5.97 | 1.8 | guess |
| Stamina | 0.25 | 0.05 | | 0.15 | guess |
| Hit, Spell Pierce | 0 | 0 | 0 | 0 | sourced |

Mp5 note: mp5 ticks while casting. Meditation 3/3 gives 50% of Spirit regen in combat, so about 137 mp5 equivalent for 275 Spirit and 35 mp5 (Wowhead Holy worked example). Wowhead says "do not pass up a big Spirit upgrade because it has no MP5".

Clearly NOT Holy: Hit, school damage lines, Spell Pierce, and Strength, Agility, Attack Power.

---

## 4. MAGE

Role: ranged caster DPS, all three specs. Armor and weapons: section 0 (cloth; dagger, 1H sword, staff, wand).

All Mages: spell hit cap 17% vs boss; Precision talent gives 2/4/6% hit (3 ranks); Frost gets 6% at 3/3, Fire often 4% at 2/3. Haste only from Berserking, Wind Blessed, glove enchant and rare items. 15 Spell Piercing comes free from the Arcane Subtlety talent (Wowhead Arcane and Fire).

### 4.1 Arcane Mage

Order:
- Wowhead 2026-12-05 (https://www.wowhead.com/forever/guide/classes/mage/arcane/stat-priority-pve-dps): hit to 17% > spell damage > crit > haste > Spell Piercing > Intellect > Spirit > Stamina. Says order shifts with gear; compare whole items.
- Icy Veins (via search summary, page itself 403): hit > spell power > crit > Intellect > mp5 > Spirit. Haste "about three times hit rating" but hard to find.
- wowforeverbislist: Spell Pierce > hit > spell power > Intellect > Arcane damage > haste.
- mythicsim: hit > spell damage > Intellect = crit > haste.
- Arcane wants Intellect more than other mages: Arcane Blast adds 12% of Intellect as spell damage per stack (up to 4), Arcane Wrath adds 5% of max mana (timesaver Arcane, Wowhead).

Hit on gear needed: 17% minus 6% (Precision 3/3) = 11% (timesaver). swingtimer preset has 14% on gear.

| Stat | Rec per point | Rec per 1% | Range seen | Tag |
|---|---|---|---|---|
| Spell Power | 1.00 | | | main |
| Arcane damage | 0.80 | | TS 1.0, naowh 0.57 | guess (sources disagree) |
| Fire damage | 0.20 | | naowh 0.43 | single, shaded down |
| Frost damage | 0.10 | | TS: only Frostbolt, rare | guess |
| Healing | 0 | | | derived |
| Hit | 1.20 per rating | 12 (to cap) | TS 12, naowh 18.8, swingtimer 11.3 | sourced |
| Crit | 0.71 per rating | 10 | TS 10, naowh 9.9, swingtimer 11.0 | sourced (3 agree) |
| Haste | 0.64 per rating | 6.4 | naowh 6.4 | single |
| Spell Pierce | 2.0 per point | | no number; bislist ranks first | guess |
| Intellect | 1.00 | | naowh 1.0, swingtimer 1.11 to 1.22, TS 0.55 | sourced (2 sims) |
| Spirit | 0.27 | | swingtimer 0.27, naowh 0.30, TS 0.25 | sourced (3 agree) |
| Mana per 5 | 0.40 | | naowh 0.42, TS 1.00 | single sim |
| Stamina | 0.12 | | TS 0.25, naowh 0.05 | guess |
| Wand DPS | 2.0 | | TS 2 | single |

Leveling: TS says hit and crit weights scale by level/60. Wowhead/other guides for Arcane leveling: Intellect and spell damage first (timesaver Frost page says this for leveling; Arcane page gives no separate leveling order). Mana limited early.

Clearly NOT Arcane: Healing, Strength, Agility, Attack Power, Shadow or Holy damage, Frost-only damage items (compare whole item).

### 4.2 Fire Mage

Order:
- Wowhead 2026-12-05: hit to 17% > spell damage (+Fire) > crit > haste > Spell Piercing > Intellect > Spirit > Stamina.
- timesaver 2026-12-05: hit 17% > spell damage > crit > Spell Piercing > haste > Int > Spirit > Stamina. Crit weight equals hit weight (12 each) because of Ignite and Heating Up.
- wowforeverbislist: Spell Pierce > hit > spell power > haste > Fire damage > crit.
- mythicsim: hit > spell damage > crit > Intellect.

Hit on gear: 17% minus Precision (4% at 2/3, 6% at 3/3) = 13% or 11% (timesaver Fire).

| Stat | Rec per point | Rec per 1% | Range seen | Tag |
|---|---|---|---|---|
| Spell Power | 1.00 | | | main |
| Fire damage | 0.90 | | TS 1.0, naowh 0.86 | sourced (2) |
| Arcane damage | 0.15 | | naowh 0.14 | single |
| Frost damage | 0.00 | | | guess |
| Hit | 1.30 per rating | 13 (to cap) | TS 12, naowh 14.7, swingtimer 17.6 | sourced |
| Crit | 0.86 per rating | 12 | TS 12, naowh 11.2, swingtimer 12.4 to 14.1 | sourced (3 agree) |
| Haste | 0.84 per rating | 8.4 | naowh 8.4 | single |
| Spell Pierce | 2.0 per point | | no number | guess |
| Intellect | 0.38 | | TS 0.40, naowh 0.35, swingtimer 0.40 | sourced (3 agree) |
| Spirit | 0.05 | | swingtimer 0.04, naowh 0.02, TS 0.25 | sourced (sims) |
| Mana per 5 | 0.05 | | naowh 0.04, TS 1.00 | single sim |
| Stamina | 0.12 | | | guess |
| Wand DPS | 2.0 | | TS | single |

Not Fire: Healing, Strength, Agility, AP, Shadow/Holy damage; Frost-only or Arcane-only damage unless it comes with Spell Power.

### 4.3 Frost Mage

Order:
- Wowhead 2026-12-15 (https://www.wowhead.com/forever/guide/classes/mage/frost/stat-priority-pve-dps): hit until 11 to 12% from gear (5 to 6% from talents) > crit > spell damage (+Frost, Arcane) > Intellect > Spirit > Stamina. Says use sims.
- timesaver 2026-12-05: hit > crit > spell damage > Intellect > Spirit > Stamina, leveling: Intellect and spell damage first.
- wowforeverbislist: Spell Pierce > hit > spell power > Frost damage > haste > crit.
- mythicsim: haste = spell damage > crit > Intellect (differs; Frost sim favors haste).

Weights:

| Stat | Rec per point | Rec per 1% | Range seen | Tag |
|---|---|---|---|---|
| Spell Power | 1.00 | | | main |
| Frost damage | 1.00 | | TS 1.0, naowh 1.0 | sourced (2) |
| Arcane damage | 0.30 | | TS 0.30 | single |
| Fire damage | 0.20 | | none (Frostfire build exists) | guess |
| Hit | 1.20 per rating | 12 (to cap, 11% on gear with Precision 3/3) | TS 12, naowh 16.8, swingtimer 0.5 (capped) | sourced |
| Crit | 0.68 per rating | 9.5 | TS 10, naowh 8.3, swingtimer 10.0 to 10.1 | sourced (3 agree) |
| Haste | 1.00 per rating | 10 | naowh 12.4; mythicsim ranks haste top | single sim, shaded |
| Spell Pierce | 2.0 per point | | no number | guess |
| Intellect | 0.20 | | naowh 0.16, swingtimer 0.20 to 0.24, TS 0.40 | sourced (sims) |
| Spirit | 0.03 | | swingtimer 0.02, naowh 0.01, TS 0.25 | sourced (sims) |
| Mana per 5 | 0.03 | | naowh 0.02 | single sim |
| Stamina | 0.12 | | | guess |
| Wand DPS | 2.0 | | TS | single |

Leveling: Intellect and spell damage first, then crit, Spirit (timesaver Frost). Hit covered by talents early.

Not Frost: Healing, Strength, Agility, AP, Shadow/Holy damage.

---

## 5. WARLOCK

Role: ranged caster DPS (Demonology's demon is a large damage share). Armor and weapons: section 0 (cloth; dagger, 1H sword, staff, wand). Warlock Spellstone gives spell haste 1 to 2% (conquestcapped stats page).

All Warlocks: Suppression talent gives +1% hit per rank to affliction spells (5 ranks = 5%), so 12% from gear at 5/5, 17% with none (Wowhead Warlock pages; timesaver). Fire vs Shadow damage lines matter a lot, details per spec. Spirit adds to Life Tap (+1 mana per point) so Spirit is worth more than it was in Classic but still trails damage stats (Wowhead Warlock). Life Tap spends health, so Stamina has a small safety value. Wand DPS 2 (timesaver, single).

### 5.1 Affliction Warlock

Order:
- Wowhead 2026-12-05 (https://www.wowhead.com/forever/guide/classes/warlock/affliction/stat-priority-pve-dps), Wrack raid build: Spell Power/Shadow damage > crit > hit (12% gear cap) > haste > Intellect > Spell Pierce > Spirit. For SM/Ruin build crit and hit about even and Spell Pierce moves above Intellect.
- timesaver 2026-12-05: Spell Power/Shadow > hit 12% from gear > crit > haste > Spell Pierce > Intellect > Spirit > Stamina.
- wowforeverbislist: Spell Power > Shadow damage > hit > crit > haste > Intellect.
- mythicsim: Spell damage = haste > crit > hit > mp5.
- Crit matters more than in Classic because DoT ticks crit, Pandemic doubles DoT crit bonus (Wowhead).

| Stat | Rec per point | Rec per 1% | Range seen | Tag |
|---|---|---|---|---|
| Spell Power | 1.00 | | | main |
| Shadow damage | 1.00 | | naowh 0.99, TS 1.0 | sourced (2) |
| Fire damage | 0.00 to 0.10 | | Wowhead: not Shadow spells, Immolate only | guess |
| Hit | 1.20 per rating | 12 (to 12% from gear at 5/5 Suppression) | TS 12, naowh 5.7 (capped build), swingtimer 0.6 to 1.2 (capped) | sourced (TS), caps explain sim low |
| Crit | 0.75 per rating | 10.5 | TS 7, naowh 10.2, swingtimer 10.7 (Wrack) and 13.6 (SM/Ruin) | sourced, TS an outlier |
| Haste | 0.50 per rating | 5 | naowh 10.2, Wowhead low for Wrack build | guess (single sim) |
| Spell Pierce | 1.0 per point | | no sim number; direct spells only, DoTs and Wrack get none | guess |
| Intellect | 0.30 | | TS 0.40, naowh 0.19, swingtimer 0.30 (Wrack), 0.50 (SM/Ruin) | sourced |
| Spirit | 0.25 | | TS 0.30, naowh 0.30, swingtimer 0.00 to 0.24 | sourced (Life Tap) |
| Mana per 5 | 0.15 | | TS 1.00 | guess |
| Stamina | 0.20 | | TS 0.30, naowh 0.10 | guess |
| Wand DPS | 2.0 | | TS | single |

Leveling: spell power, Intellect, Spirit (timesaver, Warcraft Tavern, hearthproof from prior research: spell power, hit to Suppression 4, Intellect, Spirit, crit, Stamina).

Not Affliction: Healing, Strength, Agility, AP, Fire-only damage lines, Holy/Arcane/Frost damage.

### 5.2 Demonology Warlock

Two builds with different schools (Wowhead): Fire build (Imp, Searing Pain) and Shadow build (Sayaad, Shadow Bolt, Improved Shadow Bolt). Weights by build. Your demon uses your hit and crit and your spell power, so hit is worth more here.

Order:
- Wowhead 2026-12-05: Spell Power/Fire or Shadow damage > hit > crit > haste > Spell Pierce > Intellect > Spirit. Crit more valuable in the Shadow build.
- timesaver: hit and Spell Power at the top.
- wowforeverbislist (Fire Brand): Spell Pierce > hit > spell power > Fire damage > crit > haste.
- mythicsim: hit > spell damage = haste > crit.

Gear hit: 12% from gear at 5/5 Suppression (17% minus Suppression ranks; Wowhead).

| Stat | Fire build | Shadow build | Range seen | Tag |
|---|---|---|---|---|
| Spell Power | 1.00 | 1.00 | | main |
| Fire damage | 0.75 | 0.20 | naowh 0.73, TS 0.40 (blend), Wowhead "a fifth to the other build" | sourced (naowh Fire build, Wowhead for cross) |
| Shadow damage | 0.20 | 0.90 | naowh 0.20 (Fire build), TS 0.60 (blend) | derived |
| Hit per 1% | 12 | 13 | naowh 12.2, TS 12, swingtimer 11.8 and 13.6 | sourced (3 agree) |
| Hit per rating | 1.20 | 1.30 | | |
| Crit per 1% | 8 | 12 | naowh 8.0, TS 7, swingtimer 7.7 (Fire) and 12.9 (Shadow) | sourced (3 agree, build split) |
| Crit per rating | 0.57 | 0.86 | | |
| Haste per 1% | 3.5 | 5 | naowh 3.4 | single sim |
| Spell Pierce per point | 1.0 | 1.5 | no number | guess |
| Intellect | 0.45 | 0.50 | swingtimer 0.52 and 0.55, naowh 0.15, TS 0.40 | sourced (swingtimer) |
| Spirit | 0.10 | 0.10 | swingtimer 0.07 and 0.10, naowh 0.30, TS 0.30 | sourced (swingtimer) |
| Mana per 5 | 0.10 | 0.10 | naowh 0.28, TS 1.00 | guess |
| Stamina | 0.20 | 0.20 | TS 0.35, naowh 0.10; demon gets only 2 health per Stamina | guess |
| Wand DPS | 2.0 | 2.0 | TS | single |

Note the demon: Spell Power applies to the demon too. Spell Pierce does not help the demon (WarlockSIM).

Not Demonology: Healing, Strength, Agility, AP, school damage that does not match the build (weights above are low but nonzero), Holy/Frost/Arcane damage.

### 5.3 Destruction Warlock

Two builds (Wowhead): Incinerate (Fire) filler, and SM/Ruin (Shadow Bolt) filler. The sims disagree on school weights because they sim different builds.

Order:
- Wowhead 2026-12-05: Spell Power/Fire damage > hit (12% from gear) > crit > haste > Spell Pierce > Intellect > Spirit. Fire damage about two-thirds of Spell Power, Shadow about one third (Wowhead).
- timesaver: Spell Power/Fire > hit 12% > crit > haste > Spell Pierce > Int > Spirit. Same ratio: Fire 0.67, Shadow 0.33.
- wowforeverbislist: Spell Pierce > hit > spell power > crit > Fire damage > haste.
- mythicsim: hit > spell damage > crit = haste.

| Stat | Incinerate build | SM/Ruin build | Range seen | Tag |
|---|---|---|---|---|
| Spell Power | 1.00 | 1.00 | | main |
| Fire damage | 0.67 | 0.23 | TS 0.67, Wowhead 2/3, naowh 0.23 (its build) | sourced (TS + Wowhead agree for Incinerate; naowh single for SM/Ruin) |
| Shadow damage | 0.33 | 0.73 | TS 0.33, naowh 0.73 | sourced |
| Hit per 1% | 12 | 12 | TS 12, naowh 11.8, swingtimer 11.6 | sourced (3 agree) |
| Hit per rating | 1.20 | 1.20 | | cap 12% gear at 5/5 Suppression |
| Crit per 1% | 10 | 10 | TS 7, naowh 10.2, swingtimer 10.1 | sourced (2 sims agree) |
| Crit per rating | 0.71 | 0.71 | | |
| Haste per 1% | 6 | 6 | naowh 7.0 | single sim |
| Spell Pierce per point | 1.5 | 1.5 | Incinerate and Immolate hit are binary, Wowhead: helps direct spells most; no number | guess |
| Intellect | 0.40 | 0.40 | TS 0.40, naowh 0.37, swingtimer 0.45 | sourced (3 agree) |
| Spirit | 0.20 | 0.20 | TS 0.30, naowh 0.30, swingtimer 0.15 | sourced (range) |
| Mana per 5 | 0.15 | 0.15 | naowh 0.24, TS 1.00 | guess |
| Stamina | 0.20 | 0.20 | TS 0.25, naowh 0.10 | guess |
| Wand DPS | 2.0 | 2.0 | TS | single |

Not Destruction: Healing, Strength, Agility, AP, Holy/Frost/Arcane damage.

---

## 6. Quick cross-check matrix for the Priest key case

How a priest's three sets would score the same item stat (per point unless marked, normalized to each set's main stat):

| Item line | Shadow | Disc | Holy |
|---|---|---|---|
| +N Spell Power | 1.00 | 1.00 | 1.00 |
| +N Healing (healing line) | 0 (use paired damage line) | 1.00 | 1.00 |
| +N Spell Damage (damage line only) | 1.00 | 0.15 | 0.10 |
| +N Shadow damage | 1.00 | 0 | 0 |
| Hit rating | 1.20 to cap | 0 | 0 |
| Crit rating | 1.00 | 0.8 | 0.7 |
| Intellect | 0.29 | 1.2 | 1.3 |
| Spirit | 0.10 | 0.8 | 0.9 (+0.25 with Spiritual Guidance) |
| Mana per 5 | 0.15 | 1.6 | 1.8 |
| Stamina | 0.12 | 0.15 | 0.15 |
| Spell Pierce | 2.0 (needs 6 total) | 0 | 0 |
| Wand DPS | 3.0 | 2.0 | 1.0 |

The key failure to avoid: a Spirit and mp5 heavy healing robe scores about 3 to 4 times higher for a healer than for Shadow. Hit and school damage lines only count for Shadow.

## 7. Guesses and single-source list (also reported in the final summary)

Guesses (no sim or guide number):
- All Stamina weights (survival value, not sim). Sources only range 0.05 to 0.35.
- Mana per 5 for all DPS specs (sims say near 0, timesaver says 1.0).
- Spell Pierce weights for Mage (all three), Demonology, Destruction, Affliction (only Shadow has a sim number, 2.66 from one sim).
- Shadow Spirit at 60 (0.10).
- Healer Intellect, Spirit, mp5, haste, crit midpoints (families disagree about 4x).
- Fire and Frost damage lines for off-school on Mage (Frost 0.10, Fire 0.20 on Arcane, Frost 0.00 on Fire, Fire 0.20 on Frost).
- Arcane damage 0.80 for Arcane Mage (TS 1.0 vs naowh 0.57).
- Affliction Fire damage 0.0 to 0.10.
- Wand DPS for Priest Holy 1.0 (TS).

Single-source:
- Haste weights for every spec (naowh only; sixtysim for Shadow).
- Wand DPS weights (timesaver).
- Shadow Spirit leveling 0.40 and Shadow wand DPS 3 (timesaver).
- Spell Pierce mechanics and 2.66 per point (sixtysim, WarlockSIM).
- Disc and Holy Divine Aegis cap 1,200 (timesaver).
- Warlock Destruction SM/Ruin school weights (naowh).
- Level scaling for hit and crit below 60 (timesaver).
- Mana per 5 for Arcane Mage 0.42 (naowh).
- The 1/3 healing to damage rule when an item prints no damage line (Wowhead statement, engine unverified).

## 8. Gaps

- No Forever-confirmed armor or off-hand rules for these classes. Cloth-only is Classic value, Forever unconfirmed.
- No sim numbers for Spell Pierce on Mage or Warlock. Only bislist order.
- Healer sims all assume a 120 s fight. No dungeon-length healer weights exist.
- Icy Veins Forever pages returned 403, so their orders came via search summaries only.
- Timesaver weights are rounded heuristics, not raw sim output.
- Hit cap 17% is "usual figure, not yet confirmed" per timesaver, but every other source uses it and swingtimer's sim uses a level 63 boss.
- Leveling (30 to 59) weights are not published as numbers by any source. Only orders plus timesaver's level/60 scaling.
