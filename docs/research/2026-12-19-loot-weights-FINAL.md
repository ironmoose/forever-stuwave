# Loot weights for WoW Forever, canonical table (built 2026-12-19)

The one table the addon reads, `forever-stuwave/Modules/Skins/LootWeights.lua`, with the source tag of every cell. It is built from the three research files (`2026-12-19-loot-weights-warrior-paladin-shaman.md` = A, `-priest-mage-warlock.md` = B, `-rogue-hunter-druid.md` = C) and the independent review (`2026-12-19-loot-weights-REVIEW.md`). Where the review's canonical constants table and a file disagree, the review wins. Level 60, client build 1.60.1.71542. Every number below is exactly the number in the Lua file; both are written by one script from one data table.

## How to read it

- **One unit.** A weight per stat point; ratings per rating point (never per 1 percent). The spec's main stat is 1.00: Strength (Arms, Fury, Retribution, Enhancement), Agility (Rogue, Hunter, Feral cat), Spell Power (casters), Healing (healers), Stamina (tanks). Percent figures were converted once with `RATING_PER_PCT` (section Conversions).
- **Tags.** S = sourced (a sim or guide number, rescaled). S1 = sourced, one source only. D = derived (arithmetic shown in the notes or the Conversions section). G = guess. A `.` cell means the stat is not in `w`, which the addon reads as 0.
- **Cap rows.** The `w` weight applies below the cap; the row gives the weight above it. `% total` is the character's total percent from gear, talents and race. `skill` is total Defense skill (base 300 plus gear). A second `above` step is a second cap.
- **off.** Stats whose presence marks an item as not for the spec. A stat that has a weight is never in off. HEAL sits in every damage spec's off list on purpose (Protection Paladin excepted, it weights HEAL): a healing item prints its one third damage line next to its healing line, so it scores, but it is still healing gear. For the mirror reason no healer lists SDMG.
- **Entry order.** Entries are listed in tab order; the first entry with a tab is what Auto picks. A later entry with the same tab is a raid profile (healers) or another build of the tree. Tree order is the client's own (`FS.TalentBgArt.sheets`, `FS.Role.TREES`).

## Shared constants

| Constant | Value | Source |
|---|---|---|
| `RATING_PER_PCT` | HIT 10, CRIT 14, HASTE 10, EXP 10, DODGE 12, PARRY 15, BLOCK 5, ARP 10 | sim `base_stats_auto_gen.go`, foreverdb.net/stats (build 71542); haste and expertise: foreverdb.net/glossary/haste ("Verified"), MaxDPS 71542, raiddex. ARP is the sim constant, the stat is on no item |
| `HEAL_TO_DAMAGE` | 1 / 3 | Wowhead Holy Priest guide, SenseOS stats guide. An item that prints healing prints the third as its own Spell Damage line (Elderwild Pants +40 healing +13 spell damage); score the printed line, add HEAL x 1/3 only when no damage line is printed. The engine stat table is not read yet |
| `SPEN_MIN` | 6 | Wowhead Shadow Priest guide ("breakpoint of 6 rating"), WarlockSIM mechanics. Total spell piercing (gear plus talents) below 6 scores 0, linear above. DoT and channel ticks get nothing |
| Tank avoidance, per Stamina | DEF 0.75, DODGE 0.25, PARRY 0.20; DEF past 440 skill 0.25 | review finding 2 (one set for all tanks, unresolved). 1 percent of avoidance priced at 3.0 Stamina; Dodge 3.0 / 12, Parry 3.0 / 15; Defense = 0.16 percent avoidance per skill point x 3.0 = 0.48, plus miss and crit taken, about 0.75. The 3.0 sits between the Bear sim (0.20 x 12 = 2.4), the Paladin 3.0 and the hand math (about 4: 60 HP per 1% at 15 HP per Stamina). Defense source spread: Warrior sim 0.28 to 0.53, Bear sim 0.44 or 1.68, timesaver 0.72 to 0.75, Naowh 1.5, codex 2.04 |
| Healer dungeon mana scale | INT 0.60, MP5 1.00 | review finding 3, 4: the review's compromise, inside timesaver (Int 0.5 to 0.6, mp5 0.8 to 1.2); ForeverPlusPlus is above (0.65 to 0.75, 1.5 to 2.0) and the sim repo's healer presets below (Int 0.20 to 0.35, mp5 0.19 to 0.60) |
| Healer raid mana scale | INT 2.60, MP5 3.48 | mean of nine sim readings. Int: Naowh Pal 3.07, Shaman 2.02, Druid 1.74, Disc 2.90, Holy 3.15; swingtimer Disc 2.58, Holy 4.08; sixtysim Pal 1.89, Shaman 1.93. mp5: Naowh 4.09, 2.45, 2.35, 3.92, 4.26; swingtimer 3.46, 5.97; sixtysim 2.57, 2.21. Real value is uncertain by about 4x between the two profiles |

Hit caps stored: raid boss (level 63) melee and ranged 8 percent, spells 17 percent, dual wield white hits 27 percent; expertise 6.5 percent (dodge, from behind), tanks 16.5 percent (parry, from the front); Defense skill 440. Level 61 and 62 mobs are not stored (client table: melee 5.2 and 5.4 percent, spell 5 and 6 percent, review finding 13).

## Tables

### Warrior

Tabs: 1 Arms, 2 Fury, 3 Protection. Each column heading is `key` (tab).

| Stat | Arms `arms` (1) | Fury `fury` (2) | Fury two-hand `fury_2h` (2) | Protection `prot` (3) |
|---|---|---|---|---|
| STR Strength | 1.00 S | 1.00 S | 1.00 S | 0.55 S |
| AGI Agility | 0.78 S | 0.72 S | 0.86 S | 0.57 S |
| STA Stamina | 0.10 G | 0.10 G | 0.10 G | 1.00 S |
| AP Attack Power | 0.45 S | 0.45 S | 0.45 S | 0.23 S |
| CRIT Crit rating | 1.05 S | 0.97 S | 1.15 S | 0.42 S |
| HIT Hit rating | 2.30 S | 2.30 D | 2.35 S | 0.60 S |
| HASTE Haste rating | 0.65 S | 0.90 S | 0.95 S | 0.25 S |
| EXP Expertise rating | 0.80 S | 1.00 S | 0.90 S | 1.00 D |
| ARP Armor Penetration | 0.22 S | 0.20 S | 0.22 S | 0.10 S |
| DEF Defense | . | . | . | 0.75 G |
| DODGE Dodge rating | . | . | . | 0.25 D |
| PARRY Parry rating | . | . | . | 0.20 D |
| BLOCK Block rating | . | . | . | 0.10 G |
| BV Block Value | . | . | . | 0.80 S |
| HP5 hp5 | . | . | . | 0.08 S |
| ARMOR Armor | 0.005 S1 | 0.005 S1 | 0.005 S1 | 0.07 S |
| DPS Weapon DPS (main hand / two-hander) | 7.80 S | 5.00 S | 6.30 S | 1.15 S |
| DPSOH Weapon DPS (off hand) | . | 1.90 S | . | . |
| cap HIT (% total) | above 8%: 0.05 S | above 8%: 0.80 S; above 27%: 0 D | above 8%: 0.05 S | above 8%: 0.03 S |
| cap EXP (% total) | above 6.5%: 0 D | above 6.5%: 0 D | above 6.5%: 0 D | above 6.5%: 0.50 D; above 16.5%: 0 D |
| cap DEF (skill) | . | . | . | above 440 skill: 0.25 G |
| off | INT SPI SP HEAL SDMG FIRE FROST SHADOW ARCANE NATURE HOLY SPEN DEF DODGE PARRY BLOCK BV MP5 | INT SPI SP HEAL SDMG FIRE FROST SHADOW ARCANE NATURE HOLY SPEN DEF DODGE PARRY BLOCK BV MP5 | INT SPI SP HEAL SDMG FIRE FROST SHADOW ARCANE NATURE HOLY SPEN DEF DODGE PARRY BLOCK BV MP5 | INT SPI SP HEAL SDMG FIRE FROST SHADOW ARCANE NATURE HOLY SPEN MP5 |
| role | melee | melee | melee | tank |

Notes on single cells:

- Fury HIT 2.30 D: no Fury number under the cap; taken from Arms 2.29 and timesaver 2.35
- Fury two-hand ARP 0.22 S: Arms row, the file gives none for the variant
- Protection EXP 1.00 D: BiS 0.69 to 0.83, Pre-BiS 1.9 to 3.1, timesaver first; file uses 1.0

### Paladin

Tabs: 1 Holy, 2 Protection, 3 Retribution. Each column heading is `key` (tab).

| Stat | Holy `holy` (1) | Holy raid `holy_raid` (1) | Protection `prot` (2) | Retribution `ret` (3) | Retribution Holy Shock `ret_holyshock` (3) |
|---|---|---|---|---|---|
| STR Strength | . | . | 0.35 D | 1.00 S | 1.00 S |
| AGI Agility | . | . | 0.42 D | 0.75 S | 0.75 S |
| STA Stamina | 0.10 G | 0.10 G | 1.00 S | 0.10 G | 0.10 G |
| INT Intellect | 0.60 D | 2.60 D | 0.05 D | 0.60 S | 0.74 S |
| SPI Spirit | 0.30 S1 | 0.71 D | . | . | . |
| AP Attack Power | . | . | 0.15 D | 0.42 S | 0.42 S |
| SP Spell Power | 1.00 S | 1.00 S | 0.65 D | 0.80 S | 1.03 S |
| HEAL Spell Healing Done | 1.00 S | 1.00 S | 0.15 S1 | . | . |
| SDMG Spell Damage Done | . | . | 0.65 D | 0.80 S | 1.03 S |
| HOLY Holy damage | . | . | 0.45 S1 | 0.65 S | 0.86 S |
| CRIT Crit rating | 0.57 S | 1.91 D | 0.47 D | 1.15 S | 1.25 S |
| HIT Hit rating | . | . | 1.05 S | 3.00 S | 3.00 S |
| HASTE Haste rating | 0.30 S1 | 1.55 D | 0.33 D | 1.45 S | 1.14 S |
| EXP Expertise rating | . | . | 1.15 D | 2.20 S | 2.00 S |
| ARP Armor Penetration | . | . | 0.03 S1 | 0.10 S | 0.10 S |
| SPEN Spell Piercing | . | . | . | 0.30 S1 | 0.30 S1 |
| DEF Defense | . | . | 0.75 G | . | . |
| DODGE Dodge rating | . | . | 0.25 D | . | . |
| PARRY Parry rating | . | . | 0.20 D | . | . |
| BLOCK Block rating | . | . | 0.50 D | . | . |
| BV Block Value | . | . | 0.15 S1 | . | . |
| MP5 mp5 | 1.00 D | 3.48 D | 0.45 D | 0.05 S | 0.05 S |
| ARMOR Armor | 0.005 S | 0.005 S | 0.06 S | 0.005 S1 | 0.005 S1 |
| DPS Weapon DPS (main hand / two-hander) | . | . | 2.25 D | 6.00 S | 5.85 S |
| cap HIT (% total) | . | . | above 8%: 0.42 D; above 17%: 0 D | above 8%: 0.40 S; above 17%: 0 D | above 8%: 0.40 S; above 17%: 0 D |
| cap EXP (% total) | . | . | above 6.5%: 0.58 D; above 16.5%: 0 D | above 6.5%: 0.10 D | above 6.5%: 0.10 D |
| cap DEF (skill) | . | . | above 440 skill: 0.25 G | . | . |
| off | STR AGI AP RAP FIRE FROST SHADOW ARCANE NATURE HOLY HIT EXP ARP SPEN DEF DODGE PARRY BLOCK BV | STR AGI AP RAP FIRE FROST SHADOW ARCANE NATURE HOLY HIT EXP ARP SPEN DEF DODGE PARRY BLOCK BV | SPI FIRE FROST SHADOW ARCANE NATURE | SPI HEAL FIRE FROST SHADOW ARCANE NATURE DEF DODGE PARRY BLOCK BV | SPI HEAL FIRE FROST SHADOW ARCANE NATURE DEF DODGE PARRY BLOCK BV |
| role | healer | healer | tank | melee | melee |

Notes on single cells:

- Holy SPI 0.30 S1: timesaver 0.30; sixtysim 0.55, ForeverPlusPlus 0.15, codex 0.05
- Holy ARMOR 0.005 S: Naowh 0.005
- Holy raid SPI 0.71 D: mean of Naowh 0.86 and sixtysim 0.55
- Holy raid ARMOR 0.005 S: Naowh 0.005
- Protection STR 0.35 D: mean of file A 0.25 and Naowh 0.45
- Protection AGI 0.42 D: mean of file A 0.50 and Naowh 0.33 (0.415)
- Protection INT 0.05 D: timesaver 0.05, Naowh 0.01; the file's 0.15 guess dropped
- Protection AP 0.15 D: mean of file A guess 0.10 and Naowh 0.20; codex 0.15
- Protection SP 0.65 D: mean of timesaver 0.50 and Naowh Spell Damage 0.79
- Protection HEAL 0.15 S1: timesaver 0.3 / 2
- Protection SDMG 0.65 D: same as SP
- Protection HOLY 0.45 S1: Naowh Holy Damage, additive on Spell Damage; Holy school lines unconfirmed on gear
- Protection HIT 1.05 S: timesaver 1.05; Naowh 10.2 per 1% / 10 = 1.02, agree
- Protection ARP 0.03 S1: Naowh
- Protection BV 0.15 S1: timesaver 0.3 / 2
- Protection MP5 0.45 D: mean of file A guess 0.30 and Naowh 0.6
- Protection ARMOR 0.06 S: A 0.06, Naowh 0.06
- Protection DPS 2.25 D: mean of timesaver 1.5 and Naowh 3.0
- Retribution HOLY 0.65 S: Holy school lines unconfirmed on gear
- Retribution SPEN 0.30 S1: repo 0.66 to 0.84 / 2.4 = 0.28 to 0.35
- Retribution Holy Shock AGI 0.75 S: Unsealed Wrath row, the file gives none for the variant
- Retribution Holy Shock HOLY 0.86 S: Holy school lines unconfirmed on gear

### Hunter

Tabs: 1 Beast Mastery, 2 Marksmanship, 3 Survival. Each column heading is `key` (tab).

| Stat | Beast Mastery `bm` (1) | Marksmanship `mm` (2) | Survival `sv` (3) | Survival melee `sv_melee` (3) |
|---|---|---|---|---|
| STR Strength | 0.05 G | 0.05 G | 0.22 S | 0.38 S |
| AGI Agility | 1.00 S | 1.00 S | 1.00 S | 1.00 S |
| STA Stamina | 0.10 G | 0.10 G | 0.10 G | 0.10 G |
| INT Intellect | 0.55 D | 0.55 D | 0.45 D | 0.69 D |
| SPI Spirit | 0.10 G | 0.10 G | 0.05 G | 0.05 G |
| AP Attack Power | 0.10 S1 | 0.10 S1 | 0.20 S | 0.34 S |
| RAP Ranged Attack Power | 0.34 S | 0.34 S | 0.19 S | 0.14 S |
| CRIT Crit rating | 0.87 S | 0.87 S | 0.83 S | 1.13 S |
| HIT Hit rating | 1.32 S | 1.32 S | 1.43 S | 2.32 S |
| HASTE Haste rating | 0.60 S | 0.60 S | 0.50 S | 0.80 S |
| EXP Expertise rating | . | . | 0.60 S1 | 1.80 S1 |
| ARP Armor Penetration | 0.12 S1 | 0.12 S1 | 0.14 S1 | 0.15 S1 |
| MP5 mp5 | 0.30 G | 0.30 G | 0.20 G | 0.20 G |
| ARMOR Armor | 0.005 S | 0.005 S | 0.005 S | 0.005 S |
| DPS Weapon DPS (main hand / two-hander) | . | . | 2.90 S | 4.50 S |
| DPSOH Weapon DPS (off hand) | . | . | . | 1.10 S |
| DPSRNG Weapon DPS (ranged slot, wand) | 3.30 S | 3.30 S | 1.60 S | 0.20 S |
| cap HIT (% total) | above 8%: 0.10 G | above 8%: 0.10 G | above 8%: 0.20 G | above 8%: 0.30 G |
| cap EXP (% total) | . | . | above 6.5%: 0 D | above 6.5%: 0 D |
| off | SP HEAL SDMG FIRE FROST SHADOW ARCANE NATURE HOLY SPEN DEF PARRY BLOCK BV | SP HEAL SDMG FIRE FROST SHADOW ARCANE NATURE HOLY SPEN DEF PARRY BLOCK BV | SP HEAL SDMG FIRE FROST SHADOW ARCANE NATURE HOLY SPEN DEF PARRY BLOCK BV | SP HEAL SDMG FIRE FROST SHADOW ARCANE NATURE HOLY SPEN DEF PARRY BLOCK BV |
| role | ranged | ranged | ranged | melee |

Notes on single cells:

- Beast Mastery INT 0.55 D: Careful Aim 5/5 reading: 1 Int = 1 AP; 0.15 without it
- Beast Mastery ARP 0.12 S1: not on gear per the item stat list; kept
- Marksmanship INT 0.55 D: Careful Aim 5/5 reading: 1 Int = 1 AP; 0.15 without it
- Marksmanship ARP 0.12 S1: not on gear per the item stat list; kept
- Survival INT 0.45 D: Careful Aim 5/5 reading; sim 0.44
- Survival ARP 0.14 S1: not on gear per the item stat list; kept
- Survival melee INT 0.69 D: Careful Aim 5/5 reading; sim 0.69
- Survival melee ARP 0.15 S1: not on gear per the item stat list; kept

### Rogue

Tabs: 1 Assassination, 2 Combat, 3 Subtlety. Each column heading is `key` (tab).

| Stat | Assassination `assassination` (1) | Combat `combat` (2) | Subtlety `subtlety` (3) |
|---|---|---|---|
| STR Strength | 0.53 S | 0.56 S | 0.57 S |
| AGI Agility | 1.00 S | 1.00 S | 1.00 S |
| STA Stamina | 0.10 G | 0.10 G | 0.10 G |
| AP Attack Power | 0.49 S | 0.51 S | 0.52 S |
| CRIT Crit rating | 0.98 S | 0.86 S | 0.84 S |
| HIT Hit rating | 1.36 S | 1.24 S | 1.10 S |
| HASTE Haste rating | 0.94 S | 0.88 S | 0.74 S |
| EXP Expertise rating | 1.34 S | 1.30 S | 1.25 S |
| ARP Armor Penetration | 0.19 S1 | 0.21 S1 | 0.17 S1 |
| SPEN Spell Piercing | 0.32 S1 | 0.10 S1 | 0.08 S1 |
| DODGE Dodge rating | 0.04 G | 0.04 G | 0.04 G |
| ARMOR Armor | 0.005 S | 0.005 S | 0.005 S |
| PHYS Physical Damage | 5.10 S1 | 4.10 S1 | 3.50 S1 |
| DPS Weapon DPS (main hand / two-hander) | 4.10 S | 5.40 S | 5.40 S |
| DPSOH Weapon DPS (off hand) | 2.00 S | 1.50 S | 1.20 S |
| cap HIT (% total) | above 8%: 0.50 G; above 27%: 0 D | above 8%: 0.50 G; above 27%: 0 D | above 8%: 0.30 G; above 27%: 0 D |
| cap EXP (% total) | above 6.5%: 0 D | above 6.5%: 0 D | above 6.5%: 0 D |
| off | INT SPI SP HEAL SDMG FIRE FROST SHADOW ARCANE NATURE HOLY DEF BLOCK BV MP5 | INT SPI SP HEAL SDMG FIRE FROST SHADOW ARCANE NATURE HOLY DEF BLOCK BV MP5 | INT SPI SP HEAL SDMG FIRE FROST SHADOW ARCANE NATURE HOLY DEF BLOCK BV MP5 |
| role | melee | melee | melee |

Notes on single cells:

- Assassination ARP 0.19 S1: stat may not exist on gear; kept
- Combat ARP 0.21 S1: stat may not exist on gear; kept
- Combat PHYS 4.10 S1: repo 7.97 / 1.96 = 4.07 (review finding 15; the file's 5.4 was the MH DPS)
- Subtlety ARP 0.17 S1: stat may not exist on gear; kept

### Priest

Tabs: 1 Discipline, 2 Holy, 3 Shadow. Each column heading is `key` (tab).

| Stat | Discipline `disc` (1) | Discipline raid `disc_raid` (1) | Holy `holy` (2) | Holy raid `holy_raid` (2) | Shadow `shadow` (3) |
|---|---|---|---|---|---|
| STA Stamina | 0.10 G | 0.10 G | 0.10 G | 0.10 G | 0.10 G |
| INT Intellect | 0.60 D | 2.60 D | 0.60 D | 2.60 D | 0.29 S |
| SPI Spirit | 0.50 S1 | 1.42 D | 0.60 D | 2.12 D | 0.10 G |
| SP Spell Power | 1.00 S | 1.00 S | 1.00 S | 1.00 S | 1.00 S |
| HEAL Spell Healing Done | 1.00 S | 1.00 S | 1.00 S | 1.00 S | . |
| SDMG Spell Damage Done | 0.15 S1 | 0.15 S1 | 0.10 G | 0.10 G | 1.00 S |
| SHADOW Shadow damage | . | . | . | . | 1.00 S |
| CRIT Crit rating | 0.60 D | 1.13 D | 0.36 D | 0.99 D | 1.00 S |
| HIT Hit rating | . | . | . | . | 1.20 S |
| HASTE Haste rating | 0.15 S1 | 2.13 S1 | 0.50 S1 | 2.90 S1 | 0.10 G |
| SPEN Spell Piercing | . | . | . | . | 2.40 S |
| MP5 mp5 | 1.00 D | 3.48 D | 1.00 D | 3.48 D | 0.15 G |
| ARMOR Armor | 0.005 S | 0.005 S | 0.005 S | 0.005 S | 0.002 S1 |
| DPSRNG Weapon DPS (ranged slot, wand) | 2.00 S1 | 2.00 S1 | 1.00 S1 | 1.00 S1 | 3.00 S1 |
| cap HIT (% total) | . | . | . | . | above 17%: 0 S |
| off | STR AGI AP RAP FIRE FROST SHADOW ARCANE NATURE HOLY HIT EXP ARP SPEN DEF DODGE PARRY BLOCK BV | STR AGI AP RAP FIRE FROST SHADOW ARCANE NATURE HOLY HIT EXP ARP SPEN DEF DODGE PARRY BLOCK BV | STR AGI AP RAP FIRE FROST SHADOW ARCANE NATURE HOLY HIT EXP ARP SPEN DEF DODGE PARRY BLOCK BV | STR AGI AP RAP FIRE FROST SHADOW ARCANE NATURE HOLY HIT EXP ARP SPEN DEF DODGE PARRY BLOCK BV | STR AGI AP RAP HEAL FIRE FROST ARCANE NATURE HOLY EXP ARP DEF DODGE PARRY BLOCK BV |
| role | healer | healer | healer | healer | caster |

Notes on single cells:

- Discipline SPI 0.50 S1: timesaver 0.50; repo presets 0.10 to 0.15
- Discipline SDMG 0.15 S1: Naowh
- Discipline HASTE 0.15 S1: repo Disc single target
- Discipline ARMOR 0.005 S: Naowh 0.005
- Discipline DPSRNG 2.00 S1: wand, solo only (timesaver)
- Discipline raid SPI 1.42 D: mean of Naowh 1.45 and swingtimer 1.38
- Discipline raid SDMG 0.15 S1: Naowh
- Discipline raid ARMOR 0.005 S: Naowh 0.005
- Discipline raid DPSRNG 2.00 S1: wand, solo only (timesaver)
- Holy SPI 0.60 D: timesaver 0.40 + Spiritual Guidance at the 4/5 dungeon build (20% of Spirit as healing)
- Holy HASTE 0.50 S1: repo Holy single target
- Holy ARMOR 0.005 S: Naowh 0.005
- Holy DPSRNG 1.00 S1: wand (timesaver)
- Holy raid SPI 2.12 D: mean of Naowh 1.61 and swingtimer 2.63; includes Spiritual Guidance
- Holy raid ARMOR 0.005 S: Naowh 0.005
- Holy raid DPSRNG 1.00 S1: wand (timesaver)
- Shadow HASTE 0.10 G: review finding 8; repo -0.09, sixtysim +0.25, Naowh 0.68
- Shadow SPEN 2.40 S: repo 2.49, sixtysim 2.66; review finding 9
- Shadow DPSRNG 3.00 S1: wand (timesaver)

### Shaman

Tabs: 1 Elemental, 2 Enhancement, 3 Restoration. Each column heading is `key` (tab).

| Stat | Elemental `ele` (1) | Enhancement `enh` (2) | Restoration `resto` (3) | Restoration raid `resto_raid` (3) |
|---|---|---|---|---|
| STR Strength | . | 1.00 S | . | . |
| AGI Agility | . | 0.70 S | . | . |
| STA Stamina | 0.10 G | 0.10 G | 0.10 G | 0.10 G |
| INT Intellect | 0.25 D | 1.00 S | 0.60 D | 2.60 D |
| SPI Spirit | 0.10 G | 0.13 S | 0.40 D | 0.75 D |
| AP Attack Power | . | 0.45 S | . | . |
| SP Spell Power | 1.00 S | 0.65 S | 1.00 S | 1.00 S |
| HEAL Spell Healing Done | . | . | 1.00 S | 1.00 S |
| SDMG Spell Damage Done | 1.00 S | 0.65 S | . | . |
| FIRE Fire damage | 0.30 S | 0.30 S1 | . | . |
| NATURE Nature damage | 0.70 S | 0.35 S | . | . |
| CRIT Crit rating | 0.70 S | 1.30 S | 0.71 S | 1.52 D |
| HIT Hit rating | 1.18 S | 3.50 S1 | . | . |
| HASTE Haste rating | 1.30 S | 1.25 S | 0.30 S1 | 1.05 D |
| EXP Expertise rating | . | 2.20 S1 | . | . |
| ARP Armor Penetration | . | 0.18 S | . | . |
| SPEN Spell Piercing | 1.81 S | 1.40 S1 | . | . |
| MP5 mp5 | 0.30 G | 0.20 D | 1.00 D | 3.48 D |
| ARMOR Armor | 0.002 S1 | 0.005 S1 | 0.005 S | 0.005 S |
| DPS Weapon DPS (main hand / two-hander) | . | 6.50 S | . | . |
| cap HIT (% total) | above 17%: 0.05 S | above 8%: 0.30 S; above 17%: 0 D | . | . |
| cap EXP (% total) | . | above 6.5%: 0 D | . | . |
| off | STR AGI AP RAP HEAL SHADOW ARCANE HOLY EXP ARP DEF DODGE PARRY BLOCK BV | HEAL SHADOW ARCANE HOLY DEF DODGE PARRY BLOCK BV | STR AGI AP RAP FIRE FROST SHADOW ARCANE NATURE HOLY HIT EXP ARP SPEN DEF DODGE PARRY BLOCK BV | STR AGI AP RAP FIRE FROST SHADOW ARCANE NATURE HOLY HIT EXP ARP SPEN DEF DODGE PARRY BLOCK BV |
| role | caster | melee | healer | healer |

Notes on single cells:

- Elemental SPEN 1.81 S: repo preset; the file's 1.90 was a rounded range top (sixtysim 2.16)
- Restoration SPI 0.40 D: mean of timesaver 0.30 and ForeverPlusPlus 0.50
- Restoration ARMOR 0.005 S: Naowh 0.005
- Restoration raid SPI 0.75 D: mean of Naowh 0.76 and sixtysim 0.74
- Restoration raid ARMOR 0.005 S: Naowh 0.005

### Mage

Tabs: 1 Arcane, 2 Fire, 3 Frost. Each column heading is `key` (tab).

| Stat | Arcane `arcane` (1) | Fire `fire` (2) | Frost `frost` (3) |
|---|---|---|---|
| STA Stamina | 0.10 G | 0.10 G | 0.10 G |
| INT Intellect | 1.00 S | 0.38 S | 0.20 S |
| SPI Spirit | 0.27 S | 0.05 S | 0.03 S |
| SP Spell Power | 1.00 S | 1.00 S | 1.00 S |
| SDMG Spell Damage Done | 1.00 S | 1.00 S | 1.00 S |
| FIRE Fire damage | 0.20 S1 | 0.90 S | 0.20 G |
| FROST Frost damage | 0.10 G | . | 1.00 S |
| ARCANE Arcane damage | 0.80 G | 0.15 S1 | 0.30 S1 |
| CRIT Crit rating | 0.71 S | 0.86 S | 0.68 S |
| HIT Hit rating | 1.20 S | 1.30 S | 1.20 S |
| HASTE Haste rating | 0.64 S1 | 0.84 S1 | 1.00 S1 |
| SPEN Spell Piercing | 2.00 G | 2.00 G | 2.00 G |
| MP5 mp5 | 0.40 S1 | 0.05 S1 | 0.03 S1 |
| ARMOR Armor | 0.002 S1 | 0.002 S1 | 0.002 S1 |
| DPSRNG Weapon DPS (ranged slot, wand) | 2.00 S1 | 2.00 S1 | 2.00 S1 |
| cap HIT (% total) | above 17%: 0 S | above 17%: 0 S | above 17%: 0 S |
| off | STR AGI AP RAP HEAL SHADOW NATURE HOLY EXP ARP DEF DODGE PARRY BLOCK BV | STR AGI AP RAP HEAL SHADOW NATURE HOLY EXP ARP DEF DODGE PARRY BLOCK BV | STR AGI AP RAP HEAL SHADOW NATURE HOLY EXP ARP DEF DODGE PARRY BLOCK BV |
| role | caster | caster | caster |

Notes on single cells:

- Arcane FIRE 0.20 S1: Naowh 0.43, shaded down
- Arcane ARCANE 0.80 G: timesaver 1.0, Naowh 0.57
- Arcane MP5 0.40 S1: Naowh 0.42
- Arcane DPSRNG 2.00 S1: wand (timesaver)
- Fire ARCANE 0.15 S1: Naowh 0.14
- Fire MP5 0.05 S1: Naowh 0.04
- Fire DPSRNG 2.00 S1: wand (timesaver)
- Frost MP5 0.03 S1: Naowh 0.02
- Frost DPSRNG 2.00 S1: wand (timesaver)

### Warlock

Tabs: 1 Affliction, 2 Demonology, 3 Destruction. Each column heading is `key` (tab).

| Stat | Affliction `affliction` (1) | Demonology `demonology` (2) | Demonology Shadow `demo_shadow` (2) | Destruction `destruction` (3) | Destruction Shadow Bolt `destro_shadow` (3) |
|---|---|---|---|---|---|
| STA Stamina | 0.20 G | 0.20 G | 0.20 G | 0.20 G | 0.20 G |
| INT Intellect | 0.30 S | 0.45 S | 0.50 S | 0.40 S | 0.40 S |
| SPI Spirit | 0.25 S | 0.10 S | 0.10 S | 0.20 S | 0.20 S |
| SP Spell Power | 1.00 S | 1.00 S | 1.00 S | 1.00 S | 1.00 S |
| SDMG Spell Damage Done | 1.00 S | 1.00 S | 1.00 S | 1.00 S | 1.00 S |
| FIRE Fire damage | . | 0.75 S | 0.20 D | 0.67 S | 0.23 S1 |
| SHADOW Shadow damage | 1.00 S | 0.20 D | 0.90 D | 0.33 S | 0.73 S1 |
| CRIT Crit rating | 0.75 S | 0.57 S | 0.86 S | 0.71 S | 0.71 S |
| HIT Hit rating | 1.20 S | 1.20 S | 1.30 S | 1.20 S | 1.20 S |
| HASTE Haste rating | 0.50 G | 0.35 S1 | 0.50 G | 0.60 S1 | 0.60 S1 |
| SPEN Spell Piercing | 1.00 G | 1.00 G | 1.50 G | 1.50 G | 1.50 G |
| MP5 mp5 | 0.15 G | 0.10 G | 0.10 G | 0.15 G | 0.15 G |
| ARMOR Armor | 0.002 S1 | 0.002 S1 | 0.002 S1 | 0.002 S1 | 0.002 S1 |
| DPSRNG Weapon DPS (ranged slot, wand) | 2.00 S1 | 2.00 S1 | 2.00 S1 | 2.00 S1 | 2.00 S1 |
| cap HIT (% total) | above 17%: 0 S | above 17%: 0 S | above 17%: 0 S | above 17%: 0 S | above 17%: 0 S |
| off | STR AGI AP RAP HEAL FIRE FROST ARCANE NATURE HOLY EXP ARP DEF DODGE PARRY BLOCK BV | STR AGI AP RAP HEAL FROST ARCANE NATURE HOLY EXP ARP DEF DODGE PARRY BLOCK BV | STR AGI AP RAP HEAL FROST ARCANE NATURE HOLY EXP ARP DEF DODGE PARRY BLOCK BV | STR AGI AP RAP HEAL FROST ARCANE NATURE HOLY EXP ARP DEF DODGE PARRY BLOCK BV | STR AGI AP RAP HEAL FROST ARCANE NATURE HOLY EXP ARP DEF DODGE PARRY BLOCK BV |
| role | caster | caster | caster | caster | caster |

Notes on single cells:

- Affliction SPEN 1.00 G: direct spells only; DoTs and Wrack get none
- Affliction DPSRNG 2.00 S1: wand (timesaver)
- Demonology SHADOW 0.20 D: Naowh Fire build 0.20
- Demonology SPEN 1.00 G: the demon gets none
- Demonology DPSRNG 2.00 S1: wand (timesaver)
- Demonology Shadow SHADOW 0.90 D: Naowh Fire build mirror; Wowhead
- Demonology Shadow SPEN 1.50 G: the demon gets none
- Demonology Shadow DPSRNG 2.00 S1: wand (timesaver)
- Destruction SPEN 1.50 G: Incinerate and Immolate hit are binary
- Destruction DPSRNG 2.00 S1: wand (timesaver)
- Destruction Shadow Bolt FIRE 0.23 S1: Naowh
- Destruction Shadow Bolt SHADOW 0.73 S1: Naowh
- Destruction Shadow Bolt DPSRNG 2.00 S1: wand (timesaver)

### Druid

Tabs: 1 Balance, 2 Feral, 3 Restoration. Each column heading is `key` (tab).

| Stat | Balance `balance` (1) | Feral cat `cat` (2) | Feral bear `bear` (2) | Restoration `resto` (3) | Restoration raid `resto_raid` (3) |
|---|---|---|---|---|---|
| STR Strength | . | 0.88 S | 0.41 S | . | . |
| AGI Agility | . | 1.00 S | 0.40 S | . | . |
| STA Stamina | 0.10 G | 0.10 G | 1.00 S | 0.10 G | 0.10 G |
| INT Intellect | 0.25 D | 0.08 S1 | . | 0.60 D | 2.60 D |
| SPI Spirit | 0.05 G | 0.03 S1 | . | 1.00 S | 0.99 S |
| AP Attack Power | . | 0.36 S | 0.19 S | . | . |
| SP Spell Power | 1.00 S | . | . | 1.00 S | 1.00 S |
| HEAL Spell Healing Done | . | . | . | 1.00 S | 1.00 S |
| SDMG Spell Damage Done | 1.00 S | . | . | . | . |
| ARCANE Arcane damage | 0.62 S | . | . | . | . |
| NATURE Nature damage | 0.38 S | . | . | . | . |
| CRIT Crit rating | 0.72 S | 0.79 S | 0.31 S | 0.71 S | 0.70 S |
| HIT Hit rating | 1.15 S | 0.85 S | 0.66 S | . | . |
| HASTE Haste rating | 1.00 S1 | 0.31 S | 0.13 S1 | 0.30 S1 | 1.28 S1 |
| EXP Expertise rating | . | 0.81 S | 1.94 S | . | . |
| ARP Armor Penetration | . | 0.12 S1 | 0.07 S1 | . | . |
| SPEN Spell Piercing | 1.25 G | . | . | . | . |
| DEF Defense | . | . | 0.75 G | . | . |
| DODGE Dodge rating | . | . | 0.25 D | . | . |
| MP5 mp5 | 0.14 S | 0.11 S1 | . | 1.00 D | 3.48 D |
| ARMOR Armor | 0.005 S | 0.005 S | 0.18 S | 0.005 S | 0.005 S |
| PHYS Physical Damage | . | 2.80 S1 | 0.90 S1 | . | . |
| DPS Weapon DPS (main hand / two-hander) | . | 3.20 S1 | 2.60 S | . | . |
| cap HIT (% total) | above 17%: 0 S | above 8%: 0 S | above 8%: 0 S | . | . |
| cap EXP (% total) | . | above 6.5%: 0 S | above 6.5%: 0.97 D; above 16.5%: 0 D | . | . |
| cap DEF (skill) | . | . | above 440 skill: 0.25 G | . | . |
| off | STR AGI AP RAP HEAL FIRE FROST SHADOW HOLY EXP ARP DEF DODGE PARRY BLOCK BV | SP HEAL SDMG FIRE FROST SHADOW ARCANE NATURE HOLY SPEN DEF PARRY BLOCK BV | INT SPI SP HEAL SDMG FIRE FROST SHADOW ARCANE NATURE HOLY SPEN PARRY BLOCK BV MP5 | STR AGI AP RAP FIRE FROST SHADOW ARCANE NATURE HOLY HIT EXP ARP SPEN DEF DODGE PARRY BLOCK BV | STR AGI AP RAP FIRE FROST SHADOW ARCANE NATURE HOLY HIT EXP ARP SPEN DEF DODGE PARRY BLOCK BV |
| role | caster | melee | tank | healer | healer |

Notes on single cells:

- Balance INT 0.25 D: sim 0.23, the file says use 0.25
- Balance SPEN 1.25 G: review range 1.0 to 1.5; the file's 0.5 unsupported
- Feral cat ARP 0.12 S1: probably not on gear; kept
- Feral cat DPS 3.20 S1: sim 3.2; Naowh 8.6, timesaver 6.1 disagree
- Feral bear ARP 0.07 S1: probably not on gear; kept
- Restoration SPI 1.00 S: timesaver 1.0, Naowh 0.99, ForeverPlusPlus 0.9; Bloom heals for 100% of Spirit
- Restoration ARMOR 0.005 S: Naowh 0.005
- Restoration raid SPI 0.99 S: Naowh
- Restoration raid ARMOR 0.005 S: Naowh 0.005

## Changes from the three files

All 25 review findings, grouped by the review's own severity. Spec names are the entries in the Lua. No finding is left unapplied; the ones with no field in the Lua (13, 18, 19, 20, 24) are documented here only.

### High

1. **Units.** Everything is per rating point in main stat units. C's Rogue, Hunter and Druid per 1% columns are divided by `RATING_PER_PCT` (hit, haste, expertise by 10, crit by 14); B's Warlock haste and crit per 1% likewise. A was already per rating. Each converted cell is listed under Conversions.
2. **Tank Defense.** One shared set for every tank: DEF 0.75, DODGE 0.25, PARRY 0.20, DEF 0.25 past 440 skill (guess, unresolved). It replaces Warrior Defense 0.50, Paladin 0.55 and Bear 1.7 with 2.4 dodge per 1%. The Bear's 1.68 comes from `feralbear/ep.ts`; `HybridBearEp` in `feral_ep.ts` has 0.44 (3.8x apart inside one repo), so no Bear specific Defense is kept.
3. **Disc and Holy Priest.** The sim repo's healer presets (`ui/specs/priest/healer/presets.ts`: Disc single target crit 0.70, haste 0.15, Int 0.20, Spirit 0.15, mp5 0.40; Disc raid Int 0.20, Spirit 0.10, mp5 0.19; Holy single target crit 0.30, haste 0.50, Int 0.35, Spirit 0.30, mp5 0.60; Holy raid Int 0.30, Spirit 0.25, mp5 0.60) are a third family. Each healer now has two entries: a dungeon entry first (timesaver and repo presets) and a raid entry (Naowh, swingtimer and sixtysim). B's midpoint (Int 1.2 and 1.3, mp5 1.6 and 1.8) is gone. A's claim that no healer sim preset exists is withdrawn. The real value is uncertain by about 4x.

### Medium

4. **One Int and mp5 scale for all healers.** Dungeon INT 0.60, MP5 1.00 (the review's labelled compromise) and raid INT 2.60, MP5 3.48 for Holy Paladin, Resto Shaman, Resto Druid, Disc and Holy Priest. Only Spirit, crit and haste vary by spec (Spirit is genuinely spec dependent: Holy Spiritual Guidance, Druid Bloom, Paladin Reverence).
5. **Spell Piercing.** `W.SPEN_MIN = 6` is the shared breakpoint rule. Per spec: Elemental 1.81 (repo preset; A's 1.90 was a rounded range top), Enhancement 1.40 (repo 3.09 / 2.2), Retribution 0.30 (repo 0.66 to 0.84 / 2.4), Shadow 2.40 (finding 9), Balance 1.25 (guess, the middle of the review's 1.0 to 1.5; C's 0.5 had no source), Mage 2.00 (guess; the Arcane Subtlety talent supplies 15 free), Affliction 1.00, Demonology 1.00 and 1.50, Destruction 1.50 (guesses), Rogue 0.32, 0.10, 0.08 (repo). The stat is code `SPEN`, key `ITEM_MOD_SPELL_PENETRATION_SHORT`, one name for the three spellings in A, B and C. No spec is DoT-only, so none is zeroed; Affliction is the lowest caster weight because its DoTs get nothing.
6. **Parry cap.** Tank expertise has two steps: full weight below 6.5 percent, half weight from 6.5 to 16.5 percent (client table, MaxDPS), 0 above. 14 percent (Classic) is not used. Marked unresolved. Prot Warrior 1.00 / 0.50, Prot Paladin 1.15 / 0.58, Bear 1.94 / 0.97.
7. **Healing to spell damage.** `W.HEAL_TO_DAMAGE = 1 / 3` with the one rule for every damage spec: score the printed Spell Damage line, add healing / 3 only when the item prints healing and no damage line. Damage specs carry HEAL in `off` and no HEAL weight (A and C scored healing 0 with no rule), except Protection Paladin, which keeps timesaver's HEAL 0.15 and so has no HEAL in `off`. Shadow Priest's healing line is 0. Whether the item stat table carries the paired line is an open in game check.
8. **Shadow haste** 0.10 (guess; repo is -0.09, sixtysim +0.25, Naowh 0.68).
10. **Prot Paladin.** Naowh (Stamina = 1, simmed as Dwarf) is now a second family and each cell is the mean of A's timesaver based value and Naowh where both exist: Spell Power and Spell Damage 0.65 (0.50 and 0.79), Strength 0.35, Agility 0.42, weapon DPS 2.25 (1.5 and 3.0), Hit 1.05 (agree), Hit 8 to 17 percent 0.42, Expertise 1.15 and 0.58, Crit 0.47, Haste 0.33, AP 0.15, mp5 0.45, Armor 0.06 (agree). Holy damage is its own row, 0.45 (Naowh), additive on Spell Damage. Intellect drops from A's 0.15 guess to 0.05 (timesaver 0.05, Naowh 0.01). Defense, Dodge, Parry come from the shared tank set. Block 0.50 now has Naowh behind it (2.7 per 1% / 5 = 0.54).
21. **Elemental Spell Piercing** follows the breakpoint (finding 5). Without it a single 5 point piece would score about +9 Spell Power for something that does nothing below a total of 6.

### Low

9. **Shadow Spell Piercing** 2.40 (repo 2.49, sixtysim 2.66), with the 6 point breakpoint.
11. **Haste and expertise conversion** is client data, confirmed (foreverdb glossary, MaxDPS 71542, raiddex), not sim-only.
12. **Haste citation** moves to the foreverdb glossary and raiddex; foreverdb.net/stats lists hit 10 and crit 14 only.
13. **Level 61 and 62.** Not stored. A's 5.5/6 and 6/11 are dropped; the client table is melee 5/5.2/5.4/8 and spell 4/5/6/17 for +0 to +3 levels. Only the raid boss caps are in the Lua.
14. **Prot Warrior dodge and parry range** stated in full: sim Dodge 0.08 to 0.24, Parry 0.10 to 0.23 (the shared set sits inside both).
15. **Combat Rogue Physical Damage** 4.1 (repo 7.97 / 1.96 = 4.07); the 5.4 was the main hand DPS. Code `PHYS`, on 2 items.
16. **Armor Penetration** is kept at the file weights (A 0.10 to 0.22, C 0.07 to 0.21) and marked in the Lua as a stat that may not exist on gear: no item in the client carries it (foreverdiff, ForeverPlusPlus). A and C now agree.
17. **Holy damage** (`HOLY`) is marked unconfirmed on gear in the Lua: the foreverdiff stats page lists Shadow, Fire, Frost, Arcane and Nature school damage but no Holy line.
18. **Intellect per spell crit** (not used in the Lua, here for reference): Paladin 59.9, Hunter 60.6, Priest 59.5, Shaman 59.2, Mage 59.5, Warlock 60.6, Druid 59.9 (foreverdb.net/stats). B's 60.5 for the Warlock and A's 59 to 60 for the Shaman are replaced.
19. **Armor access** is confirmed from client data (wowforevercompass, undying, foreverdb): Priest, Mage, Warlock cloth only; Druid, Rogue cloth and leather; Hunter, Shaman mail from 40; Warrior, Paladin plate from 40. B's "Classic value, Forever unconfirmed" is withdrawn. Not stored in the Lua.
20. **Armor specialization** wording: there is no stat bonus for armor type; which type a class may wear is limited by the class table in 19.
22. **Wands** can carry Spell Power as an item stat: score it normally on SP and add the wand's DPS under `DPSRNG` (Shadow 3.00, Mage, Warlock, Disc 2.00, Holy Priest 1.00; all timesaver, single source).
23. **Ranged slot.** Warrior and Rogue ranged slot weapons are stats only (no `DPSRNG`). Hunter ranged slot DPS is `DPSRNG`. Hunter ammo and quiver DPS are not in any source: check in game.
24. **Resilience.** No code and weight 0 (raiddex lists 10 per 1%, foreverdiff lists no item). Confirm the key `ITEM_MOD_RESILIENCE_RATING_SHORT` never shows up on gear.
25. **Stamina** is 0.10 for every spec that is not a tank or a Warlock, and 0.20 for Warlocks (guesses). Stamina at 15 health per point above 20 (2026-12-01 hotfix) is used by all three files, unchanged.

### Changes beyond the review

- **Build variants as extra entries after the default of their tab:** `fury_2h`, `ret_holyshock`, `demo_shadow` (Demonology default is the Fire build), `destro_shadow` (Destruction default is the Incinerate build), `sv_melee` (Survival default is the weave). Each is the file's own second column; the addon cannot see the build, so the first entry wins for Auto.
- **Three weapon DPS codes** because the sources weigh main hand, off hand and ranged slot differently: `DPS`, `DPSOH`, `DPSRNG`. All read `ITEM_MOD_DAMAGE_PER_SECOND_SHORT`; the consumer picks the code by slot.
- **Extra top level fields** beyond the specified shape: `W.SPEN_MIN`, `ARP` in `RATING_PER_PCT`, and `pct2`, `over2`, `skill` inside `caps` (a second cap step, and the Defense skill cap).
- **Weight and off never overlap.** Feral cat keeps the sim's Intellect 0.08 and Spirit 0.03, so neither is in its off list (healing and Spell Power gear is still caught by SP, HEAL and SDMG). Protection Paladin keeps HEAL 0.15, so HEAL is not in its off list.
- **Extra stat code** `PHYS` (Physical Damage, 2 items, in the sims for Rogue, Cat and Bear).
- **Item keys** were checked against the client global dump the lint gate uses (the 16001 api dump): every `ITEM_MOD_*` spelling in `STAT_KEYS` exists there, including `ITEM_MOD_PHYSICAL_DAMAGE_DONE_SHORT` and `ITEM_MOD_EXTRA_ARMOR_SHORT`. That proves the strings exist, not that `C_Item.GetItemStats` returns them.
- **A cell that follows a note, not the table cell:** Balance Intellect 0.25 (C's table cell says 0.23, its note says use 0.25).
- **Fury two-hand Agility** keeps A's 0.86 (BiS preset 1.87 / 2.2 = 0.85; the pre-BiS set the file also used is not listed, so 0.86 is not contradicted).

## Conversions

Rule: per 1 percent value divided by `RATING_PER_PCT` (hit, haste, expertise 10; crit 14; dodge 12; parry 15; block 5), rounded half up to two decimals. The spec's main stat stays 1.00; A and C were already in main stat units, B's Mage, Warlock and Shadow numbers were already per rating except the Warlock crit and haste per 1% columns.

- Warrior Protection DODGE: 3.0 Stamina per 1% / 12 rating = 0.25
- Warrior Protection PARRY: 3.0 Stamina per 1% / 15 rating = 0.20
- Paladin Holy CRIT: 8 per 1% / 14 = 0.57
- Paladin Holy HASTE: 3 per 1% / 10 = 0.30
- Paladin Holy raid CRIT: mean of Naowh 23.5 per 1% / 14 = 1.68 and sixtysim 2.15 = 1.91
- Paladin Holy raid HASTE: mean of Naowh 19 per 1% / 10 = 1.90 and sixtysim 1.20 = 1.55
- Paladin Protection CRIT: mean of timesaver 0.43 and Naowh 7.2 per 1% / 14 = 0.51 = 0.47
- Paladin Protection HASTE: mean of timesaver 0.35 and Naowh 3.2 per 1% / 10 = 0.32 = 0.33
- Paladin Protection EXP: mean of timesaver 0.75 and Naowh 15.5 per 1% / 10 = 1.55 = 1.15
- Paladin Protection DODGE: 3.0 Stamina per 1% / 12 rating = 0.25
- Paladin Protection PARRY: 3.0 Stamina per 1% / 15 rating = 0.20
- Paladin Protection BLOCK: Naowh Block 2.7 per 1% / 5 = 0.54 = 0.50
- Hunter Beast Mastery CRIT: 12.2 per 1% / 14 = 0.87
- Hunter Beast Mastery HIT: 13.2 per 1% / 10 = 1.32
- Hunter Beast Mastery HASTE: 6 per 1% / 10 = 0.60
- Hunter Marksmanship CRIT: 12.2 per 1% / 14 = 0.87
- Hunter Marksmanship HIT: 13.2 per 1% / 10 = 1.32
- Hunter Marksmanship HASTE: 6 per 1% / 10 = 0.60
- Hunter Survival CRIT: 11.6 per 1% / 14 = 0.83
- Hunter Survival HIT: 14.3 per 1% / 10 = 1.43
- Hunter Survival HASTE: 5 per 1% / 10 = 0.50
- Hunter Survival EXP: 6 per 1% / 10 = 0.60
- Hunter Survival melee CRIT: 15.8 per 1% / 14 = 1.13
- Hunter Survival melee HIT: 23.2 per 1% / 10 = 2.32
- Hunter Survival melee HASTE: 8 per 1% / 10 = 0.80
- Hunter Survival melee EXP: 18 per 1% / 10 = 1.80
- Rogue Assassination CRIT: 13.7 per 1% / 14 = 0.98
- Rogue Assassination HIT: 13.6 per 1% / 10 = 1.36
- Rogue Assassination HASTE: 9.4 per 1% / 10 = 0.94
- Rogue Assassination EXP: 13.4 per 1% / 10 = 1.34
- Rogue Assassination DODGE: 0.5 per 1% at most / 12 = 0.04
- Rogue Combat CRIT: 12.1 per 1% / 14 = 0.86
- Rogue Combat HIT: 12.4 per 1% / 10 = 1.24
- Rogue Combat HASTE: 8.8 per 1% / 10 = 0.88
- Rogue Combat EXP: 13 per 1% / 10 = 1.30
- Rogue Combat DODGE: 0.5 per 1% at most / 12 = 0.04
- Rogue Subtlety CRIT: 11.8 per 1% / 14 = 0.84
- Rogue Subtlety HIT: 11 per 1% / 10 = 1.10
- Rogue Subtlety HASTE: 7.4 per 1% / 10 = 0.74
- Rogue Subtlety EXP: 12.5 per 1% / 10 = 1.25
- Rogue Subtlety DODGE: 0.5 per 1% at most / 12 = 0.04
- Priest Discipline CRIT: mean of timesaver 7 per 1% / 14 = 0.50 and repo Disc single target 0.70 = 0.60
- Priest Discipline raid CRIT: mean of Naowh 14.3 per 1% / 14 = 1.02 and swingtimer 17.3 per 1% / 14 = 1.24 = 1.13
- Priest Discipline raid HASTE: 21.3 per 1% / 10 = 2.13
- Priest Holy CRIT: mean of timesaver 6 per 1% / 14 = 0.43 and repo Holy single target 0.30 = 0.36
- Priest Holy raid CRIT: mean of Naowh 15.9 per 1% / 14 = 1.14 and swingtimer 11.8 per 1% / 14 = 0.84 = 0.99
- Priest Holy raid HASTE: 29 per 1% / 10 = 2.90
- Shaman Restoration CRIT: 10 per 1% / 14 = 0.71
- Shaman Restoration HASTE: 3 per 1% / 10 = 0.30
- Shaman Restoration raid CRIT: mean of Naowh 29.5 per 1% / 14 = 2.11 and sixtysim 0.93 = 1.52
- Shaman Restoration raid HASTE: mean of Naowh 17 per 1% / 10 = 1.70 and sixtysim 0.40 = 1.05
- Mage Arcane HASTE: Naowh 6.4 per 1% / 10 = 0.64
- Mage Fire HASTE: Naowh 8.4 per 1% / 10 = 0.84
- Mage Frost HASTE: Naowh 12.4 per 1% / 10 = 1.24, shaded = 1.00
- Warlock Affliction HASTE: 5 per 1% / 10 = 0.50
- Warlock Demonology CRIT: 8 per 1% / 14 = 0.57
- Warlock Demonology HASTE: 3.5 per 1% / 10 = 0.35
- Warlock Demonology Shadow CRIT: 12 per 1% / 14 = 0.86
- Warlock Demonology Shadow HASTE: 5 per 1% / 10 = 0.50
- Warlock Destruction CRIT: 10 per 1% / 14 = 0.71
- Warlock Destruction HASTE: 6 per 1% / 10 = 0.60
- Warlock Destruction Shadow Bolt CRIT: 10 per 1% / 14 = 0.71
- Warlock Destruction Shadow Bolt HASTE: 6 per 1% / 10 = 0.60
- Druid Balance CRIT: 10.1 per 1% / 14 = 0.72
- Druid Balance HIT: 11.5 per 1% / 10 = 1.15
- Druid Balance HASTE: 10 per 1% / 10 = 1.00
- Druid Feral cat CRIT: 11 per 1% / 14 = 0.79
- Druid Feral cat HIT: 8.5 per 1% / 10 = 0.85
- Druid Feral cat HASTE: 3.1 per 1% / 10 = 0.31
- Druid Feral cat EXP: 8.1 per 1% / 10 = 0.81
- Druid Feral bear CRIT: 4.4 per 1% / 14 = 0.31
- Druid Feral bear HIT: 6.6 per 1% / 10 = 0.66
- Druid Feral bear HASTE: 1.3 per 1% / 10 = 0.13
- Druid Feral bear EXP: 19.4 per 1% / 10 = 1.94
- Druid Feral bear DODGE: 3.0 Stamina per 1% / 12 rating = 0.25
- Druid Restoration CRIT: 10 per 1% / 14 = 0.71
- Druid Restoration HASTE: 3 per 1% / 10 = 0.30
- Druid Restoration raid CRIT: 9.8 per 1% / 14 = 0.70
- Druid Restoration raid HASTE: 12.8 per 1% / 10 = 1.28
- Rogue hit past 8 percent: 5 per 1% / 10 = 0.50 (Assassination, Combat), 3 per 1% / 10 = 0.30 (Subtlety); first step to 8 percent, then 0 above 27 percent.
- Hunter hit past 8 percent: 1, 1, 2, 3 per 1% / 10 = 0.10, 0.10, 0.20, 0.30 (BM, MM, Survival, Survival melee).
- Rogue Dodge: at most 0.5 per 1% / 12 = 0.04.
- Bear Expertise second step: 1.94 x 0.5 = 0.97 (the same half weight step as the Warrior).
- Prot Paladin: Naowh Hit 10.2 per 1% / 10 = 1.02, Expertise 15.5 per 1% / 10 = 1.55, Crit 7.2 per 1% / 14 = 0.51, Haste 3.2 per 1% / 10 = 0.32, Spell Hit 3.8 per 1% / 10 = 0.38 (the 8 to 17 percent step, mean with timesaver 0.45 = 0.42), Block 2.7 per 1% / 5 = 0.54.
- Healers: Naowh Haste per 1% / 10 (Disc 21.3, Holy 29, Paladin 19, Shaman 17, Druid 12.8) and Spell Crit per 1% / 14 (Disc 14.3, Holy 15.9, Paladin 23.5, Shaman 29.5, Druid 9.8), swingtimer Crit per 1% / 14 (Disc 17.3, Holy 11.8), timesaver Crit per 1% / 14 (Disc 7, Holy 6, Paladin 8, Shaman and Druid 10), ForeverPlusPlus Haste 3 per 1% / 10 = 0.30. The dungeon and raid crit and haste cells are the means shown in their notes.
- Fury two-hand, Ret Holy Shock and the other A cells: sim EP divided by Strength EP (2.2, or 2.4 for Retribution) as A did; no new arithmetic.

## Left out of the table on purpose

- **Leveling overrides.** Every file has below 60 rules (scale hit and crit by level / 60, Spirit and Intellect raised, Stamina raised, weapon DPS first). The shape holds one set of level 60 numbers, so none is carried. The addon applies none.
- **Gating that is not a stat:** weapon types (two daggers for Mutilate, a dagger main hand for Subtlety), two-handers for tanks, shields, armor type, totems, librams, idols.
- **Weapon skill** (9 items), **Feral Combat Skill** and **Feral Attack Power** (not on gear), flat **Health** and **Mana** (one test ring each), **resistances**, **Resilience**, **ammo**.
- **Talent specific adjustments:** Careful Aim (Hunter Intellect is the with-talent number, 0.15 without), Mental Dexterity (Enhancement Intellect is the 100 percent reading, 1.35 if Blizzard moves it to 150), Spiritual Guidance (Holy Priest Spirit, in the numbers), Nature's Reach (the hit cap uses the live percent).

## Guesses

- Warrior Arms: STA 0.10
- Warrior Fury: STA 0.10
- Warrior Fury two-hand: STA 0.10
- Warrior Protection: DEF 0.75, BLOCK 0.10, DEF past cap 0.25
- Paladin Holy: STA 0.10
- Paladin Holy raid: STA 0.10
- Paladin Protection: DEF 0.75, DEF past cap 0.25
- Paladin Retribution: STA 0.10
- Paladin Retribution Holy Shock: STA 0.10
- Hunter Beast Mastery: STR 0.05, STA 0.10, SPI 0.10, MP5 0.30, HIT past cap 0.10
- Hunter Marksmanship: STR 0.05, STA 0.10, SPI 0.10, MP5 0.30, HIT past cap 0.10
- Hunter Survival: STA 0.10, SPI 0.05, MP5 0.20, HIT past cap 0.20
- Hunter Survival melee: STA 0.10, SPI 0.05, MP5 0.20, HIT past cap 0.30
- Rogue Assassination: STA 0.10, DODGE 0.04, HIT past cap 0.50
- Rogue Combat: STA 0.10, DODGE 0.04, HIT past cap 0.50
- Rogue Subtlety: STA 0.10, DODGE 0.04, HIT past cap 0.30
- Priest Discipline: STA 0.10
- Priest Discipline raid: STA 0.10
- Priest Holy: STA 0.10, SDMG 0.10
- Priest Holy raid: STA 0.10, SDMG 0.10
- Priest Shadow: STA 0.10, SPI 0.10, HASTE 0.10, MP5 0.15
- Shaman Elemental: STA 0.10, SPI 0.10, MP5 0.30
- Shaman Enhancement: STA 0.10
- Shaman Restoration: STA 0.10
- Shaman Restoration raid: STA 0.10
- Mage Arcane: STA 0.10, FROST 0.10, ARCANE 0.80, SPEN 2.00
- Mage Fire: STA 0.10, SPEN 2.00
- Mage Frost: STA 0.10, FIRE 0.20, SPEN 2.00
- Warlock Affliction: STA 0.20, HASTE 0.50, SPEN 1.00, MP5 0.15
- Warlock Demonology: STA 0.20, SPEN 1.00, MP5 0.10
- Warlock Demonology Shadow: STA 0.20, HASTE 0.50, SPEN 1.50, MP5 0.10
- Warlock Destruction: STA 0.20, SPEN 1.50, MP5 0.15
- Warlock Destruction Shadow Bolt: STA 0.20, SPEN 1.50, MP5 0.15
- Druid Balance: STA 0.10, SPI 0.05, SPEN 1.25
- Druid Feral cat: STA 0.10
- Druid Feral bear: DEF 0.75, DEF past cap 0.25
- Druid Restoration: STA 0.10
- Druid Restoration raid: STA 0.10

Everything else is sourced (S, S1) or derived (D). Single source cells are the S1 tags in the tables.

## Open items

- `C_Item.GetItemStats` keys: one `/dump C_Item.GetItemStats(link)` on a spell item (does Spell Power come as SP, or as a damage plus healing pair?) and one on a weapon (does DPS come back?). Whether `ITEM_MOD_EXTRA_ARMOR_SHORT` is the bonus armor key.
- Whether plain Attack Power on Hunter gear is also ranged AP (Hunter RAP and AP rows assume the sim's separate treatment), and whether Careful Aim's Intellect counts as ranged AP.
- Parry cap, 14 percent or 16.5 percent. Tank Defense 0.5 to 1.0 per Stamina. Healer Int and mp5, dungeon against raid.
- Cat weapon DPS: sim 3.2, timesaver 6.1, Naowh 8.6, a 2.7x spread. The newest sim is used.
- Hunter hit cap 8 or 9 percent (one site says 9; everything else 8).
- Weights come from pre-raid and early raid gear sims and drift as raid tiers fill in. Source dating rule: sim preset numbers cite `wowsims/forever` at commit 784897e (2026-12-19) and the preset name; timesaver 2026-12-01 (rounded display values); Naowh 2026-12-02; sixtysim 2026-12-18; swingtimer 2026-12-19.

