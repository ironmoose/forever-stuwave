# WoW Forever loot weights: Rogue, Hunter, Druid (researched 2026-12-19)

Purpose: per spec stat weights for an addon that scores a loot drop (sum of item stats x weight). Numbers first, orders second.
Build context: Forever 1.60.1, client build 71542 (foreverdb extract of 2026-12-19). Raids opened Dec 9.
Re-verified from scratch against the 2026-11-03 notes in forever-field-guide/research/. Several of those notes are now out of date (see "Corrections to the Nov 3 notes").

## Tags used

- [S2] sourced, two or more independent sources agree on the order of magnitude.
- [S1] single source. Treat as provisional.
- [D] derived by me from sourced numbers. The derivation is shown.
- [G] guess. No source, reasoned estimate.
- "Classic value, Forever unconfirmed" is used where only a Classic number exists.

## Source key (dates are the page's own date)

- SIM = WoWSims Forever repo https://github.com/wowsims/forever (master commit 784897e, 2026-12-19, "Game 1.60.1.71542"). Files: ui/specs/rogue/dps/presets.ts, ui/specs/hunter/dps/presets.ts, ui/specs/druid/feral_ep.ts (last changed 2026-12-09), ui/specs/druid/feralbear/ep.ts (2026-12-09), ui/specs/druid/balance/presets.ts. Real sim-measured EP weights, per rating point, with AP = 1.0 (rogue) or Agility = 1.0 (hunter), measured on pre-raid gear and Wowhead raid talents. Same numbers copied by https://github.com/turlockmike/pawn-forever/blob/main/tools/sim_weights.lua (commit of 2026-12-08). The best source here. Restoration Druid has no sim weights.
- NAOWH = https://naowh.gg/forever/stat-weights (2026-12-02). Sim based weights per spec, main stat = 1.00, hit/crit/haste per 1%. Older sim run than SIM (small differences). Where a sim was already at the hit cap, hit keeps a halved or previous value.
- TS = https://timesaver.gg/guides/wow-forever/{rogue,hunter,druid}/{spec}/stats (pages dated 2026-12-04 to 2026-12-08, "Upgrade Finder weights dated 2026-12-01"). A boosting seller. Weights are hand set, not simmed. Treat as a cross check.
- FPP = https://github.com/xIGBClutchIx/ForeverPlusPlus/blob/main/docs/stat-weights.md (reviewed 2026-10-22, updated 2026-12-07). Another addon doing the same job. Hand derived from Classic mechanics, not simmed.
- FDB = https://foreverdb.net/stats/{rogue,hunter,druid} (client build 1.60.1.71542, extracted 2026-12-19). Client data. Conversions.
- ICY = https://www.icy-veins.com/wow-forever/{combat-rogue-melee-dps,assassination-rogue-melee-dps,subtlety-rogue-melee-dps,feral-druid-melee-dps-and-tank,balance-druid-ranged-dps,restoration-druid-healer}-pve-stat-priority (all "Last Updated Nov 4, 2026"). Orders only. Pre-launch text.
- CC = https://conquestcapped.com/guides/wow-forever/wow-forever-{assassination,subtlety}-rogue-stat-priority/ ("Updated 11 Dec 2026"). Orders and caps. Contains some Classic assumptions it admits are untested in game.
- METHOD = https://www.method.gg/wow-forever/class-guides/{spec}/bis-gear-and-stats (2026-11-29 to 2026-12-11). Rogue and hunter pages have orders only, no numbers. Feral tank page has an EP table (2026-12-11). Feral DPS page has conversions (2026-12-02).
- TAV = https://www.warcrafttavern.com/forever/guides/{rogue,hunter,druid}/ (undated, sidebar news Dec 17-18 2026). Armor and weapon proficiencies.
- BLIZ = Blizzard hotfix lists: https://worldofwarcraft.blizzard.com/en-us/news/24315281/wow-forever-hotfixes-december-15-2026 (covers Dec 1, 4, 7, 8, 10, 15, 16, 17, 18).
- DEST = https://www.destructoid.com/how-to-tell-if-your-wow-forever-gear-is-an-upgrade/ (2026-11-19, updated 2026-11-21).
- HSW = https://github.com/rwisdom/HSW-Forever (healer weights addon README, undated, data through 12 Nov hotfixes).

## 0. Facts that apply to all three classes

1. Specs are NOT renamed. Rogue: Assassination, Combat, Subtlety (TAV rogue page). Hunter: Beast Mastery, Marksmanship, Survival. Druid: Balance, Feral (cat DPS and bear tank), Restoration (TAV druid page). The Nov 2 Druid tree changes are live (Heart of the Wild moved to Restoration row 1, Berserk removed). Nov 3 notes saw the Rogue tree rework as "not yet shipped"; Dec guides (TS builds "16/35/0", "31/16/4", "9/21/21") now use Precision, Malice, Weapon Expertise, Boot Knife, Death Mark, so the rework is live.
2. Rogue DOES dual wield in Forever. Not a single Rogue source says otherwise. Evidence: dual wield auto attacks need about 27% hit vs a raid boss (FDB, ICY, FPP); Mutilate strikes with both weapons (TS Assassination, Dec 8 hotfix text "attacks with both weapons"); Dual Wield Specialization is a Combat talent (TAV: "now only has 2 ranks"); sim weights carry an off-hand DPS weight for all three Rogue specs (SIM). The "no dual wield" claim is true only for the specs where one source said so (Shaman). Hunters also learn Dual Wield at 20 (HP, from the Nov 3 notes); the sim uses a two-hander for melee Survival.
3. Ratings on gear: 10 hit rating = 1%, 14 crit rating = 1%, 10 haste rating = 1%, 10 expertise rating = 1%, 12 dodge rating = 1%, 15 parry rating = 1%, 5 block rating = 1%, at every level (FDB build 71542; FPP; SIM). [S2]
   OPEN: tooltips show percent ("Improves your chance to hit by 0.4%", Pyrewood Signet Ring, https://www.wowhead.com/forever/item=277210/pyrewood-signet-ring; forever-hub.com lists it as "+4 Hit Rating (0.4%)"). FPP says an in-game check of `C_Item.GetItemStats(link)` is still pending (expects ITEM_MOD_HIT_RATING_SHORT = 5 for a "+0.5%" item). HSW says tooltips word crit as "Improves your chance to get a critical strike by 1.0%" and haste as "Increases your attack speed and casting speed by 1%". The addon must verify once in game which unit GetItemStats returns, then use the weight tables below in per 1% units.
4. Hit, crit, haste are single stats shared by melee, ranged and spells (FPP citing Blizzard's panel; DEST; wowsims). Hit to never miss a level 63 boss: 8% melee and ranged, 17% spells, 27% dual wield white hits; 5% / 4% / 24% at your own level (FDB). TAV says "9% effective hit cap" for hunters at 300 weapon skill (undated); FDB, TS and ICY say 8%. Use 8%.
5. Expertise exists (10 rating = 1%). Raid boss dodge 6.5% (soft cap, enough from behind), parry 14% (front only) (ICY feral, METHOD feral tank). Very rare on gear: 8 items in build 71139 carry it (FPP item table). Haste is rarer still: 4 items. Hit is on 191 items, crit on 536, Attack Power on 285, Ranged Attack Power on only 20 (FPP, build 71139).
6. Stamina: 15 health per point above the first 20 since the Dec 1 hotfix (was 10). BLIZ Dec 1; confirmed by icy-veins.com news and warcrafttavern.com news of Dec 1. FDB's page still says 10 (client table, server side value not in client). Tauren Druids get +5% (10.5 before, so about 15.75 now) (TS Survival and Feral pages).
7. Intellect: 15 mana per point after the first 20; gives no melee stat. Spirit: regen only (Classic value, per point amount not in client).
8. Armor specialization is off (GearMatic changelog 2026-11-05: "armor specialization stays off"). Any class can wear any cloth, leather, mail, plate it is trained for.
9. Weapon DPS to AP: 14 AP = 1 weapon DPS (FDB). This is the raw conversion. The sim measures 1 weapon DPS at 4 to 10 Agility (see tables), so use the sim weights, not 14 AP, to price weapons.
10. Weapon speed: no source weighs it. Rogue builders use weapon damage with a fixed bonus (daggers normalised), Feral paws ignore speed (see Druid). Compare weapons by DPS, with type gating per spec.
11. December class tuning: Rogue poison, Eviscerate, Mutilate, Hemorrhage buffs (Dec 7); Hunter damage cuts (Dec 4); Bear dodge, armor, Lacerate buffs (Dec 7) (BLIZ). SIM weights are dated Dec 8-9 and include none of these as stat changes; none of them changes a stat conversion.

## Corrections to the 2026-11-03 notes

- Stamina is 15 per point, not 10 (Dec 1 hotfix). Old stat-math file says 10.
- Rogue Agility: 1 AP and 2 ranged AP. FDB build 71542 now lists "+2 ranged attack power" for Rogue and Hunter Agility. Hunter: 1 melee AP, 2 ranged AP, 1% crit per 52.9 Agi at 60 (was shown as speculation).
- The Rogue hit table "24% / 27% dual wield" is now supported by FDB (build 71542) and ICY (27% auto attack cap), not only "FDB general list".
- Weapon Expertise talent: 2/2 = 2% less dodge/parry (TS Rogue); Precision 3/3 = 3% hit, Dwarf +1% (CC, TS). Resolved. Pyrewood ring "+4 hit" is 4 rating = 0.4% (wowhead item page, in-game checked per FPP source "NaowhForever PR #137").
- Druid weapon DPS now matters (Feral paws use weapon DPS). The Nov 3 notes wrongly implied weapon speed or type matters; it does not (ICY feral, METHOD).

---

## 1. ROGUE

### 1.0 Shared Rogue facts

- Armor: cloth and leather from level 1. No shields, no relics (TAV rogue page).
- Weapons trainable: daggers, fist weapons, one-handed axes (new in Forever), one-handed maces, one-handed swords, bows, crossbows, guns, thrown. No two-handers (TAV rogue page, table garbled but one-handed axes listed; pawn-forever notes "Pawn 2.14.4 allows 1H Axes for Rogues on Forever").
- Stat conversions at level 60 (FDB build 71542): 1 Str = 1 AP. 1 Agi = 1 AP + 2 ranged AP + 2 armor + 1/29.0 % crit + dodge (1% per 14.5 Agi, TS and DEST, Classic value, Forever unconfirmed for dodge). 14 AP = 1 weapon DPS. Intellect: weapon skill gain only. Spirit: out of combat regen only.
- Agility per 1% crit by level (FDB, client): 10: 3.5, 20: 8.1, 30: 13.0, 40: 18.0, 50: 23.4, 60: 29.0. Full table 1 to 60 is on the FDB page.
- Hit: ability cap 8% vs raid boss, 5% vs own level, about 6% vs level 62 dungeon boss (CC). Precision 3/3 gives 3% (Dwarf +1%), so gear needs 5% (4% Dwarf). Shank cannot miss. Poisons use the spell table, 17% to never miss. Dual wield white hits 27%.
- Expertise: 6.5% dodge cap from behind. Weapon Expertise 2/2 gives 2% (TS), so gear needs about 4.5%. Front attacks can be parried: up to 14% (CC dungeon table). Only about 1.6% exists on pre-raid gear (CC Subtlety).
- Crit: melee crit 200%, poison crit 150% (TS, ICY). Crit from items raises poison crit, crit from Agility does not (TS).
- Haste: no extra Energy; faster auto attacks and more poison procs (TS). Haste multiplies Blade Flurry and Slice and Dice bonuses.
- Weapon skill: base 300 at level 60; soft cap 308 for glancing blows (TS, ICY). A weapon skill line sits on 9 items total in Forever (FPP item table), so it is not weighed.
- Intellect, Spirit: nothing for combat (FDB, TS, CC).

### 1.1 Rogue weight table (main stat = Agility = 1.00)

Primary numbers are SIM (master 2026-12-19), converted by me: EP per rating point in AP units, divided by the spec's Agility EP. Per 1% means rating weight x rating per percent (hit and expertise x10, crit x14, haste x10).
Raw SIM Rogue EP (AP = 1.0): Assassination Agi 2.06, Str 1.1, Crit 2.02/rating, Haste 1.93, Hit 2.8, Expertise 2.77, ArmorPen 0.4, SpellPiercing 0.65, MH DPS 8.44, OH DPS 4.16, Sta 0.01. Combat (Sinister Strike build) Agi 1.96, Str 1.1, Crit 1.70, Haste 1.72, Hit 2.42, Exp 2.55, ArmPen 0.41, SpPierce 0.19, MH 10.57, OH 2.93, Sta 0.01. Subtlety Agi 1.93, Str 1.1, Crit 1.63, Haste 1.43, Hit 2.12, Exp 2.42, ArmPen 0.33, SpPierce 0.16, MH 10.47, OH 2.27, Sta 0.01. Combat Backstab/dagger variant is within 3% of these (Agi 1.95, Crit 1.68, Hit 2.35, Exp 2.21, MH 10.18, OH 2.97).

| Stat (per point unless "per 1%") | Assassination | Combat | Subtlety | Tag |
|---|---|---|---|---|
| Agility | 1.00 | 1.00 | 1.00 | S2 (SIM, NAOWH, TS 1.9 AP) |
| Strength | 0.53 | 0.56 | 0.57 | S2 (SIM; NAOWH .57/.58/.62; TS .53; FPP .56) |
| Attack Power | 0.49 | 0.51 | 0.52 | S2 (SIM; NAOWH .52/.53/.56) |
| Ranged Attack Power | 0 | 0 | 0 | D (no Rogue ability uses it; Rogue ranged weapon slot is a stat stick) |
| Crit, per 1% | 13.7 | 12.1 | 11.8 | S2 (SIM; NAOWH 11.3/10.9/10.1; FPP 11/10/10 on a 0.5 AP scale = about 12; TS 14.2) |
| Hit, per 1%, below cap | 13.6 | 12.4 | 11.0 | S2 below the cap (SIM; FPP 11.1/12.8/11.6; NAOWH 7.6/8.5/7.2 is a halved capped value; TS 24.7 is high) |
| Hit, per 1%, past cap | 5 | 5 | 3 | G (see cap note) |
| Expertise, per 1% (to 6.5% behind boss) | 13.4 | 13.0 | 12.5 | S2 (SIM; NAOWH 13.6/12.3/10.8; FPP about 9) |
| Haste, per 1% | 9.4 | 8.8 | 7.4 | S2 for the number, but haste is on only 4 items so it rarely matters (SIM; NAOWH 7.6/7.3/8.8; FPP 7.8) |
| Main hand weapon DPS, per 1 DPS | 4.1 | 5.4 | 5.4 | S2 (SIM; NAOWH 7.5/7.2/5.3 older run; TS 7.4; FPP 7.8/8.1/8.7) |
| Off hand weapon DPS, per 1 DPS | 2.0 | 1.5 | 1.2 | S2 (SIM; TS 3.7 = half of MH; FPP 3.9/5.2/4.1) |
| Stamina | 0.10 | 0.10 | 0.10 | G (SIM .005 is a floor; NAOWH .1; TS .13; FPP .33). Use 0.1 at 60, 0.3 while leveling (see 1.4) |
| Armor (item armor, per point) | 0.005 | 0.005 | 0.005 | S2 (NAOWH; FPP .011; TS .005) |
| Armor Penetration (rating, if the stat appears) | 0.19 | 0.21 | 0.17 | S1 (SIM). Not in the build 71139 item stat list (FPP table), so likely dead. Weigh it if seen. |
| Spell Piercing (spell penetration) | 0.32 | 0.10 | 0.08 | S1 (SIM). On 24 items (FPP). Assassination uses poisons so it matters most. |
| Physical Damage (item stat, 2 items) | 5.1 | 5.4 | 3.5 | S1 (SIM) |
| Intellect, Spirit, Spell Power, Healing, Spell Damage, mp5 | 0 | 0 | 0 | S2 |
| Defense, Dodge, Parry, Block, Block Value | 0 | 0 | 0 | G. Rogue gets a little dodge from Agility. Weigh dodge rating at about 0.5 per 1% at most (guess) |
| Weapon skill (per point) | no weight | no weight | no weight | see 1.3 |

Check on the Agility row: Agility's weight should equal AP + crit part. Assassination: 0.485 (AP) + 13.7/29 (0.47) = 0.96, vs 1.00 from the sim. Combat: 0.51 + 12.1/29 (0.42) = 0.93. Close. [D]

Hit and expertise caps (apply as a clamp on the sum over worn gear plus talents, not per item):
- Hit cap 8% vs raid boss for abilities. Precision gives 3%, so count 5% of gear hit at full weight (4% for a Dwarf). Past the cap, hit still helps dual wield white hits (cap 27%) and poisons (17%). SIM weights are measured below the cap. Value past cap: Assassination 5, Combat 5, Subtlety 3 per 1% [G]. Derivation: white hits are roughly 35 to 45% of Rogue damage, so one point of white miss removed is worth about 0.4 of the same point below the cap, about 5 Agility at 13 per 1%. Poison share adds a little for Assassination. CC ranks Hit 8-17% above Agility for Assassination; TS Finder gives zero past 8%. Both are single hand-set sources, so I took the middle.
- Expertise: full weight until 6.5% total (Weapon Expertise talent 2% counts). Past 6.5% worth 0 from behind (CC, TS, ICY). In dungeons, mobs that face you can also parry, so keep full weight up to about 14% (CC dungeon table, ICY). [S2]
- Dungeon boss (level 62) hit cap is about 6%; trash at your own level needs 5% total. So 2% to 3% of gear hit is enough while leveling. [S1 CC, Classic table]

### 1.2 Role, weapons, order per Rogue spec

Assassination (melee DPS, poisons)
1. Role and gear: leather, two daggers (Mutilate needs two daggers; Backstab until 56 needs a dagger MH) (TS, ICY, Method "Venom" notes). MH matters most.
2. Order, sources:
   - CC (Dec 11): weapon damage > Hit to 8% > Expertise to 6.5% > Hit 8% to 17% > Agility > Crit > Str and AP > Stamina.
   - TS (Dec 5): Hit 8% > Expertise 6.5% > Weapon skill 308 > Hit 17% > Agility > Crit > Haste > Str > AP.
   - ICY (Nov 4): Expertise to 6.5% > Hit to 8% > Agility > Weapon damage > Crit.
   - METHOD (Dec 10): Weapon damage > Hit and Expertise > Agility > Crit > Str > Stamina.
   - Sim order (SIM): Hit, Expertise, Crit, Agility, then MH DPS 4.1 per DPS. Sources agree: weapon first, caps next, Agility, crit, Strength, Stamina.
3. Weights: table 1.1. Crit is worth more here: Seal Fate turns a Mutilate crit into extra combo points; Puncturing Wounds +15% crit on Mutilate (TS).
4. Leveling: dagger MH damage first, Backstab carries the build until 56 (TS). Level 31-60 build "31/16/4" (TS).
5. Not for this spec: two-handers (cannot equip), non-dagger MH for a Backstab or Mutilate build (type gating, not a weight), caster stats.

Combat (melee DPS, dual wield, Sinister Strike)
1. Role and gear: leather, two one-handers. Sinister Strike builds prefer slow non-daggers (METHOD "Venom" build: Persuader MH, Flurry Axe OH). Backstab variant needs a dagger MH. Hack and Slash at 5/5: sword or axe 5% extra attack proc; dagger or fist +5% crit; mace ignores 15% armor (TS). Pick the higher damage weapon first, bonus second.
2. Order: TS: Hit 8% > Expertise 6.5% > weapon skill 308 > Hit 17% > Agility > Crit > Haste > Str > AP. ICY: Expertise to 6.5% > Hit to 8% > Agility > Weapon damage > Crit. METHOD: Weapon damage > Hit and Expertise > Agility > Crit > Str > Stamina. SIM: Hit 12.4 and Expertise 13.0 per 1% top the per point list; MH DPS 5.4 per DPS.
3. Weights: table 1.1. Combat gets the largest weapon weights (SIM MH 10.57 AP, highest of the three).
4. Leveling: weapon damage first, "slow hard-hitting main hand is your biggest upgrade" (TS). Hit is the late addition.
5. Not for this spec: two-handers, daggers when a 1H sword or axe has clearly higher DPS and you run Sinister Strike.

Subtlety (melee DPS, bleeds and opener)
1. Role and gear: leather, MH dagger required (Ambush needs a dagger; Hemorrhage 210% weapon damage with a dagger vs 145% without since Dec 7; Ghostly Strike 180% vs 125%) (TS, BLIZ Dec 7). Off hand: fast dagger or any 1H.
2. Order: CC: MH weapon damage > Hit 8% = Expertise 6.5% > Agility > Crit > AP and Strength > Hit past 8% > Stamina. TS: Hit 8% > Expertise > weapon skill > Hit 17% > Agility > Crit > Haste > Str > AP. ICY: Weapon damage > Expertise > Hit > Weapon skill > Agility. METHOD stat text is copy of Combat page (marked as likely copied by my reading). SIM: MH DPS 5.4.
3. Weights: table 1.1. Attack Power is worth relatively more here: bleeds and Death Mark cap scale with AP (CC Subtlety). SIM AP 0.52, Str 0.57 are the highest of the three specs.
4. Leveling: MH dagger damage first; Ambush carries leveling (TS).
5. Not for this spec: non-dagger MH. Two-handers.

Items that are clearly NOT Rogue items: any Intellect, Spirit, Spell Power, Spell Healing, Spell Damage, mp5, Defense, Block, Block Value, Shield items; plate and mail; two-handed weapons; items marked for other classes ("Classes:" line).

### 1.3 Rogue open questions

- Weapon skill: sim cannot weigh it (FPP: "a weapon skill is worth a lot to the class that uses that weapon"). TAV hunter page: "5 weapon skill is roughly equivalent to 3% hit" vs bosses (Classic idea, Forever unconfirmed). Rogue guess: 1 skill point is about 0.6% hit-equivalent while below 308 on that weapon type. [G] Only 9 items carry it.
- Haste weights are sim numbers, but haste exists on 4 items. Weigh if present.
- SIM's off hand DPS weight is below MH. If OH is a different type than the Sinister build expects, ignore. [G]

### 1.4 Rogue leveling vs dungeon vs raid

- Leveling: weapon damage first (TS, HP in Nov 3 notes). Hit cap is 5% vs own level mobs, so hit past about 3% from gear is wasted until bosses. TS scales hit and crit weights by "bracket level / 60, brackets of 5 levels, min 5" [S1]. Pawn-forever multiplies Stamina, health and Hp5 by 3 and armor, Intellect, Spirit, mp5 by 2 below level 60 [S1]. For this addon: use Agi=1.00, Str .53 to .57, hit 13 per 1% only once it is 60-level equivalent; below 60 multiply hit and crit per-1% weights by (level / 60). [D from TS rule, since Agility-per-crit shrinks from 29 at 60 to 3.5 at 10 per FDB, so crit and Agility change value]. Compute Agility as: w_agi = w_AP x 1 + w_crit_per_pct / AgiPerCrit(level), using the FDB table. [D]
- Dungeons (level 60, level 62 bosses): Expertise counts double on mobs that face you, parry reach 14% (CC); Agility and crit move up on trash; Stamina worth more (CC). Hit needed is about 5 to 6%.
- Raid: caps first (8% hit, 6.5% expertise), then Agility, crit, Strength.

---

## 2. HUNTER

### 2.0 Shared Hunter facts

- Armor: cloth and leather at 1, mail from the class trainer at 40 (TAV hunter page). No shields. Plate: no.
- Weapons: bows, crossbows, guns, thrown; daggers, fist, staves; one-handed and two-handed axes and swords; polearms (learn from level 20) (TAV). Ranged weapon DPS is the core weight (see below). A Survival melee build uses a two-hander (sim, HP) and can weave.
- Stat conversions at 60 (FDB): 1 Agi = 1 melee AP + 2 ranged AP + 2 armor + 1/52.9 % crit + dodge (1% per 26.5 Agi per TS, Classic value). 1 Str = 1 melee AP. 1 Int = 15 mana + 1/60.6 % spell crit (no Hunter spell uses it). 1 Sta = 15 health (Dec 1). Spirit: mana regen (Spirit/5 + 15)/2 per second after 5 s of not spending mana (TS, Classic value); Bestial Discipline (BM), Rapid Recuperation (MM), Resourcefulness (SV) keep half of it while casting.
- Careful Aim 5/5 (Marksmanship, row 3): 100% of Intellect as Attack Power (TS, METHOD "converts 100% of Intellect into AP"). This is why Hunter Intellect is worth more than in Classic. TS says the talent text only says "Attack Power", and may count only as ranged AP (TS Survival page). All three Hunter builds in TS take it; METHOD gives two orders ("with Careful Aim: Agility = Intellect > Strength", "without: Agility > Strength > Intellect").
- Pet: inherits 100% of your crit chance, 10% of your highest AP, 30% of your armor, 2 health per Stamina; since Dec 8, pet hit comes from your Ranged Hit (BLIZ Dec 8; TS BM). So hit and crit have a bonus for pet specs. Do not add a separate pet weight.
- Hit: 8% vs raid boss (FDB, TS, ICY). TAV says "effective 9%" at 300 weapon skill. Surefooted (Survival) 3% hit. No hit talent in BM or MM builds (TS), all hit from gear (needs the full 8%).
- Plain "Attack Power" on a Hunter item: FPP reads the item table and believes it also counts as ranged AP (Hunter mail has it), but has not seen it on a sheet. SIM counts AP and RAP separately (Turret ignores AP). Treat as open.

### 2.1 Hunter weight table (main stat = Agility = 1.00)

Primary numbers are SIM, already in Agility units, no conversion. Per 1% = per rating x rating per percent.
Raw SIM (Agility = 1): Turret (BM and MM): Int 0.81, Spirit 0.21, RAP 0.34, ArmorPen 0.12, Hit 1.32/rating, Crit 0.87/rating, Haste 0.71/rating, mp5 0.66, ranged DPS 3.29. Weave (Survival default): Str 0.22, Int 0.44, Spirit 0.03, AP 0.2, RAP 0.19, ArmorPen 0.14, Hit 1.43, Crit 0.83, Haste 0.52, Expertise 0.64, mp5 0.1, MH DPS 2.93, ranged DPS 1.63. Melee (SV melee): Str 0.38, Int 0.69, AP 0.34, RAP 0.14, ArmorPen 0.15, Hit 2.32, Crit 1.13, Haste 0.83, Expertise 1.84, mp5 0.22, MH DPS 4.5, OH DPS 1.08, ranged DPS 0.23.
Sim notes: sets sit at the 8% cap and hit is measured with 20 rating taken off, so hit is the value below the cap. The sim says Beast Mastery deals more damage shooting from range (turret), and only Survival has a weave build; the sim's default Hunter rotation is the Survival weave.

| Stat | BM | MM | Survival (weave, default) | Survival (full melee) | Tag |
|---|---|---|---|---|---|
| Agility | 1.00 | 1.00 | 1.00 | 1.00 | S2 (SIM, NAOWH, TS 2.5 RAP) |
| Ranged Attack Power | 0.34 | 0.34 | 0.19 | 0.14 | S2 (SIM; NAOWH BM .34, MM .30, SV .20; FPP .37) |
| Attack Power (plain) | 0.10 | 0.10 | 0.20 | 0.34 | S1 for BM/MM (NAOWH .09 and .10; SIM turret 0); SIM for SV |
| Strength | 0.05 | 0.05 | 0.22 | 0.38 | BM/MM G (SIM none, NAOWH none for BM, .11 for MM; TS .08); SV SIM; NAOWH SV .17 |
| Intellect (with Careful Aim 5/5) | 0.55 | 0.55 | 0.45 | 0.69 | D (see below) |
| Intellect (without Careful Aim) | 0.15 | 0.15 | 0.15 | 0.15 | G (mana only) |
| Spirit | 0.10 | 0.10 | 0.05 | 0.05 | G (SIM .21 turret, .03 weave; NAOWH .05) |
| mp5 (per point) | 0.30 | 0.30 | 0.20 | 0.20 | G (SIM .66 turret, .1 weave, .22 melee; NAOWH BM .01, MM .21, SV .39) |
| Crit, per 1% | 12.2 | 12.2 | 11.6 | 15.8 | S2 (SIM; NAOWH 12.2/11.8/10.8; FPP 12 to 13 on a 1.35 Agi scale = about 9; TS 10.8) |
| Hit, per 1%, below cap | 13.2 | 13.2 | 14.3 | 23.2 | S2 (SIM; FPP 8.9 on Agi scale; TS 18.8; NAOWH halves it: 6.5/11.1/10.5) |
| Hit, per 1%, past cap | 1 | 1 | 2 | 3 | G (pets use your ranged hit; nothing else uses it) |
| Haste, per 1% | 6 | 6 | 5 | 8 | S2 for number, rare on gear (SIM 7.1/5.2/8.3; NAOWH 6/3.8/4.1; FPP 5.2) |
| Expertise, per 1% | 0 | 0 | 6 | 18 | SIM only for weave/melee (6.4 / 18.4); BM, MM 0 (Hunter ranged shots cannot be dodged by melee tables; NAOWH gives 3 to 4.5). G for BM/MM. |
| Ranged weapon DPS, per 1 DPS | 3.3 | 3.3 | 1.6 | 0.2 | S2 for BM/MM (SIM 3.29; NAOWH 3.1 to 3.6); SV SIM |
| Melee MH weapon DPS | 0 | 0 | 2.9 | 4.5 | SIM (BM/MM do not melee) |
| Melee OH weapon DPS | 0 | 0 | 0 | 1.1 | SIM |
| Stamina | 0.10 | 0.10 | 0.10 | 0.10 | G (NAOWH .1; TS .12; FPP .22). Higher while leveling. |
| Armor (per point) | 0.005 | 0.005 | 0.005 | 0.005 | S2 (NAOWH, TS .004) |
| Armor Penetration | 0.12 | 0.12 | 0.14 | 0.15 | S1 (SIM), not on gear per FPP table |
| Defense, dodge, parry, block | 0 | 0 | 0 | 0 | G |
| Spell Power, healing, spell crit | 0 | 0 | 0 | 0 | S2 |

Intellect derivation (with Careful Aim): 1 Int becomes 1 AP (TS, METHOD). In SIM turret units 1 RAP is 0.34 Agility, so 1 Int is 0.34 from AP plus mana. SIM puts Intellect at 0.81 with mp5 at .66 (mana is valued highly because the turret sim runs out of mana). NAOWH BM .37, MM .58, SV .67; TS 1.1 on its RAP scale = 0.44 Agi; FPP .28. I take 0.55 as the middle of the sources. Survival weave uses the SIM's 0.44. [D]. Does the AP from Careful Aim count as ranged AP? Open (TS).

Hit cap handling: gear hit is counted at full weight up to 8% (Survival: 5% from gear with Surefooted 3/3). Hunter Marksmanship and BM take no hit talent (TS), so the whole 8% must come from gear. If the addon reads Surefooted points, subtract them.

### 2.2 Role, weapons, order per Hunter spec

All three: ranged weapon matters most. SIM Turret gives 3.3 Agility per 1 ranged DPS (a bow with +5 DPS = 16.5 Agility). TS lists "1 ranged weapon DPS = 14 RAP" which is the raw rule (14 AP = 1 DPS). Ranged weapon speed: slower hits harder per shot (TS "slower weapons hit harder"), but DPS is the item stat.

Beast Mastery (ranged DPS with pet)
1. Role: ranged turret with pet. Mail from 40. Pre-raid BiS ranged (METHOD): Bloodseeker (world drop), Riphook alt.
2. Order, sources:
   - TS (Dec 9): Hit 8% > Crit > Haste > Agility > Intellect > Ranged AP > Spirit > Stamina (this is per 1% or per point as they appear on gear).
   - CC snippet (search result, not fetched in full): ranged weapon damage > Hit 8% (some use 9%) > Agility, crit. [S1, not read in full]
   - METHOD (Nov 29): with Careful Aim: Agility = Intellect > Strength; without: Agility > Strength > Intellect.
   - ICY (BM stat priority page not fetched, snippet only): crit, Agility, AP.
   - Sim (SIM): Ranged DPS 3.3, Hit 13.2 per 1%, Crit 12.2 per 1%, Agility 1, Int .81.
3. Weights: table 2.1 BM column. Crit gets a bonus from pet crit inheritance and Frenzy (TS).
4. Leveling: ranged weapon damage > hit (when you find it) > Agility > crit > Intellect, Spirit, Stamina (TS). Leveling BM follows HP's Nov 3 BM order (31/20 build).
5. Not for this spec: melee weapons (BM does not melee), Strength, Spirit-heavy casters gear, shields, Defense.

Marksmanship (ranged DPS, Lone Wolf, no pet)
1. Role: ranged. Same gear as BM. Uses more mana than BM so Intellect matters (mobalytics snippet, TS).
2. Order: TS (Dec 5) identical to BM. METHOD identical to BM.
3. Weights: table 2.1 MM column. Mortal Shots +30% crit damage at 5/5 (TS), so crit is a bit higher; NAOWH crit 11.8 and hit 11.1 are from MythicSim, not the WoWSims run. [S1 for the MM-specific differences]
4. Leveling: same as BM.
5. Not for this spec: melee weapons, Strength, mana-less stat sticks.

Survival (ranged plus melee weave)
1. Role: melee/ranged hybrid. Two-hander can out-damage dual wield (HP, Nov 3). The sim default is the "SV Weave": a two-hander plus a bow as a pair (the melee swing resets Auto Shot, "a slow two-hander only pays with a slow bow", SIM presets comments). A pure melee variant exists.
2. Order: TS (Dec 4): Hit 8% > Crit > Haste > Agility > Intellect > Strength > AP > Spirit > Stamina. METHOD as BM. Lightning Reflexes gives +15% Agility (TS).
3. Weights: table 2.1 Survival columns. Both melee and ranged weapons are weighed, so an Agility two-hander is not dead gear.
4. Leveling: Beast Mastery is the leveling spec in the Nov 3 notes; Survival is "slowest and hardest" (WFDB, Nov 3).
5. Not for this spec: shield items, spell stats.

Items clearly NOT Hunter items: Spell Power, Spell Healing, Spell Damage, Spirit-only stat sticks, Defense, Block, Strength-heavy plate items with no Agility, shields; wands. Ranged AP and Agility are the Hunter stats; plain Strength is almost worthless for BM and MM (TS: "1 melee AP only, so almost nothing for you").

### 2.3 Hunter open questions

- Whether a plain "+N Attack Power" line on Hunter gear is also ranged AP (FPP: believes yes; sim treats AP and RAP separately).
- 8% vs 9% hit cap (TAV 9%, rest 8%).
- Whether Careful Aim's Int to AP counts as ranged AP.
- mp5 and Spirit weights vary 0.01 to 0.66; the sim is unusually high because the turret sim runs out of mana.

---

## 3. DRUID

### 3.0 Shared Druid facts

- Armor: cloth and leather. Idols in the relic slot; no shields (TAV druid page).
- Weapons: daggers, fist, one-handed maces, two-handed maces, staves, polearms (level 20) (TAV). No swords, axes, bows, guns.
- Stat conversions at 60 (FDB): 1 Str = 2 AP (all forms). 1 Agi = 1 AP in Cat Form only (FDB, ICY, METHOD: "Agility: 0.05% crit, 0.05% dodge, 2 armor"); in Bear Form Agility gives crit, dodge, armor but no AP (ICY says "Cat Form"). Agi crit: 1% per 20.0 Agi at 60 (FDB). 1 Int = 15 mana + 1% spell crit per 59.9 Int at 60 (FDB). Sta 15 health (Dec 1), Tauren about 15.75.
- Forms: Predatory Strikes gives AP equal to 150% of your level in Cat and Bear (TS). Heart of the Wild: now in Restoration row 1 (Nov 2 tree change). TS Feral: "+10% Strength in Cat Form, +20% Stamina in Bear Form"; METHOD Feral Tank and Feral DPS agree; TS Resto: "+10% Intellect". So a pure Feral build with no Resto points does not have it. Pure Feral builds in TS (talent count "9/32/10" PvP) are mixed.
- Bear: item armor is multiplied by 4.6 in Dire Bear Form (METHOD, SIM comment: "Item armor scales by 4.6"). Armor weight in the sim uses this.
- Feral weapons: swing speed is fixed: Cat 1.0 s, Bear 2.5 s. Paw damage equals the equipped weapon's DPS added to base damage, so only weapon DPS counts, not speed, type, or damage range (ICY: "only really care about the DPS"; METHOD: "Paw damage = weapon DPS x 2.5" for bear, "x 1" for cat, "weapon speed and damage range don't matter"; SIM forms.go confirms the paw uses the weapon's table DPS and fixed swing speed). Weapon chance-on-hit effects fire from paw attacks (ICY). [S2]
- "Feral Attack Power" (weapon stat in Classic): SIM converts it 1:1 to AP in cat and bear form, but FPP's build 71139 item stat list has no Feral AP stat. Classic value, Forever unconfirmed.
- Bear: Defense 440 total (140 above base 300) removes crits from raid bosses (ICY: "need 140 Defense"; FDB: "440 Defense makes you immune to critical hits"). They agree: 440 total = 300 base + 140. Armor 75% cap needs 17,265 armor vs level 63 (ICY). Crushing blows cannot be removed (ICY, Classic mechanic).
- Hit 8% and expertise 6.5% / 14% (METHOD, ICY). Nature's Reach (Balance 2/2) says +4% hit; ICY says it counts for Feral and TS says unconfirmed in game for Cat attacks. Weigh gear hit to 8%, subtract nothing unless the player has Nature's Reach.
- Spec role and gear: all leather. Cat DPS and Bear tank wear mostly the same leather (hybrid sets); the sim presets "Hybrid" gear for both roles.

### 3.1 Feral Cat DPS (main stat: Agility = 1.00)

Raw SIM CatEp (feral_ep.ts, Dec 9): Str 0.5977, Agi 0.6774, Int 0.0512, Spirit 0.0214, AP 0.2448, Hit 0.5751/rating, Crit 0.5303/rating, Haste 0.2071/rating, ArmorPen 0.0826, Expertise 0.5498/rating, mp5 0.0717, Physical Damage 1.884, MH DPS 2.168, Feral Combat Skill 4.838 per point.

| Stat | Weight (Agi = 1.00) | Source and tag |
|---|---|---|
| Agility | 1.00 | S2 (SIM; NAOWH feral DPS 1.00; TS 2.3 on an AP scale) |
| Strength | 0.88 | S2 (SIM .5977/.6774; NAOWH .87; TS Str 2.0 AP, FPP Str 1.0 vs Agi 1.07 = .93) |
| Attack Power | 0.36 | S2 (SIM; NAOWH .36; TS 1.0 AP / 2.3 = .43) |
| Weapon DPS (per 1 DPS) | 3.2 | S1 for number. SIM 3.2 (2.168/.677); NAOWH 8.6 (Dec 2, older); TS 6.1 (14/2.3); METHOD cat page gives no EP. They disagree 2.5x. Use 3.2 (newest sim) and flag. [S1 plus conflict] |
| Crit, per 1% | 11.0 | S2 (SIM 10.96; NAOWH 11) |
| Hit, per 1%, below 8% | 8.5 | S2 (SIM 8.49; NAOWH 7.1; TS 12 = 28/2.3) |
| Hit, per 1%, past 8% | 0 | S2 (hard cap) |
| Expertise, per 1% to 6.5% | 8.1 | S2 (SIM; NAOWH 6.8) |
| Haste, per 1% | 3.1 | S2 (SIM; NAOWH 2.7). Haste on 4 items only |
| Intellect | 0.08 | S1 (SIM 0.0756). Mana for shifts and heals. TS 0.10 AP scale. |
| Spirit | 0.03 | S1 (SIM) |
| mp5 | 0.11 | S1 (SIM) |
| Stamina | 0.10 | G (NAOWH .1; TS .13; FPP .3) |
| Armor (per item armor point) | 0.005 | S2 (NAOWH .005; FPP .01) |
| Armor Penetration | 0.12 | S1 (SIM), probably not on gear |
| Feral Combat Skill (per point, if on gear) | 7.1 | S1 (SIM 4.838/.677). Not on gear in the item stat list. |
| Physical Damage (item stat) | 2.8 | S1 (SIM) |
| Spell Power, healing | 0 | S2 |

Form conversion check: Agi = 1 AP (cat) + crit 1/20 % x 11.0 = 0.55 = 0.55 + AP(.36) = 0.91, vs sim 1.00. [D, consistent]. Strength: 2 AP x 0.36 = 0.72, sim .88 (sim includes Kings and Heart of the Wild multiplier; Strength 2.2 AP with Kings, SIM comment). [D]

Cat order: TS (Dec 18 page, "speculative"): Crit > Hit 8% > expertise 6.5% > haste > Weapon DPS > Agility = Strength > AP > Int > Spirit > Stamina. ICY (Nov 4, "Feral DPS and Tank Threat"): Weapon DPS > Expertise (6.5 or 14%) > Hit 8% > Agility > Strength. METHOD (Dec 2): no ranked list. SIM per point: Agi .677 > Str .598 > Hit/Expertise per rating.
Leveling: TS "Stamina first when tanking", HotW. Questing Restoration is slow, gear Feral (TS Resto). While leveling, Agility and Strength with weapon DPS dominate, hit and expertise rare.

### 3.2 Feral Bear tank (main stat: Stamina = 1.00)

Raw SIM BearEp (feralbear/ep.ts, Dec 9, normalized by the sim to Strength and Armor units): Sta 1.1106, Str 0.4593, Agi 0.4398, AP 0.2088, Hit 0.7335/rating, Crit 0.3450/rating, Haste 0.1492/rating, ArmorPen 0.0730, Expertise 2.1490/rating, Defense rating 1.8706, Dodge rating 0.2225, Armor 0.2021, Bonus Armor 0.2021, Health 0.0521, Physical Damage 1.0469, MH DPS 2.9231, Feral Combat Skill 6.772. METHOD Feral Tank EP table (Dec 11) is a separate scale: Sta 0.87, Str 0.49, Agi 0.56, AP 0.22, Hit 6.82/1%, Crit 5.24/1%, Haste 4.41/1%, Expertise 20.2/1%, Weapon DPS 3.16, Defense rating 1.58, Dodge 1.78/1%, Armor 0.21, Health 0.05.

| Stat | Weight (Stamina = 1.00) | Source and tag |
|---|---|---|
| Stamina | 1.00 | S2 (SIM, METHOD) |
| Armor (item armor point; Dire Bear x4.6 already priced) | 0.18 | S2 (SIM .182; METHOD .21/.87 = .24; NAOWH .12; FPP .1). Raise if the addon scores base armor only. |
| Strength | 0.41 | S2 (SIM .414; METHOD .56; NAOWH 1.12; FPP .4) |
| Agility | 0.40 | S2 (SIM .396; METHOD .64; NAOWH .7; FPP .75) |
| Attack Power | 0.19 | S2 (SIM; METHOD .25; NAOWH .51; FPP .2) |
| Weapon DPS (per 1 DPS) | 2.6 | S2 (SIM 2.63; METHOD 3.6; NAOWH 10.2 older; FPP 0) |
| Defense (per point) | 1.7 | S2 for order (SIM 1.68/rating; METHOD 1.8; NAOWH 1.2; FPP 1.0). Valid to 440 total skill, worth about 1/3 above. [G for the "1/3 above"] |
| Dodge, per 1% | 2.4 | S2 (SIM .2225 x 12 / 1.11 = 2.4; METHOD 2.0; NAOWH 12 per 1% on a different scale; FPP 8) |
| Hit, per 1%, to 8% | 6.6 | S2 (SIM; METHOD 7.8 = 6.82/.87; NAOWH 19.3) |
| Expertise, per 1% (to 14%, soft cap 6.5%) | 19.4 | S2 (SIM; METHOD 23.2; NAOWH 38.2). Full value up to 14% when tanking facing bosses. |
| Crit, per 1% | 4.4 | S2 (SIM; METHOD 6.0; NAOWH 13; FPP 3) |
| Haste, per 1% | 1.3 | S1 for the number (SIM 1.34; METHOD 5.1). Haste exists on 4 items. |
| Health (per point) | 0.05 | S2 (SIM .047; METHOD .057). Stamina already includes health. Do not double count. |
| Intellect, Spirit | 0 | S1 (SIM .001) |
| Armor Penetration | 0.07 | S1 (SIM) |
| Physical Damage (item stat) | 0.9 | S1 (SIM) |
| Block, Parry, Block Value, shields | not usable | Druids cannot block or use shields |

Cap notes: Defense matters to 440 total (immune to crit); past that it still gives dodge and miss chance at 0.04% per point (ICY), so keep 0.3 of the weight. Armor soft cap: 75% reduction at 17,265 armor vs level 63 (ICY). Hit 8%, expertise to 14% (ICY, METHOD).
Order: ICY mitigation: Armor > Defense to 440 > Stamina > Agility > Dodge; threat: Weapon DPS > Expertise > Hit > Agility > Strength. TS: Stamina first when tanking (Heart of the Wild +20% Stamina). METHOD: Expertise, Hit, Crit offensive; Stamina and Armor strong defensively.
Role: tank. Leather with high armor; stats of choice Sta, armor, Str, then expertise and hit for threat. Bear paw damage uses weapon DPS x 2.5 (METHOD).
Dec 7 hotfix made Bear tougher (Natural Reaction 10% dodge at 5/5, Thick Hide 3/level, Lacerate 20% per stack) so dodge and armor from talents rise; no gear weights changed (BLIZ).
Not for bear: Intellect, Spirit, spell power, healing, weapons in the wrong type for the Druid.

### 3.3 Balance (main stat: Spell Power = 1.00)

Raw SIM balance DefaultEp (Pre-Raid BiS gear, druid/balance/presets.ts): Spell Damage 1.0, Arcane Damage 0.62, Nature Damage 0.38, Int 0.23, Spirit 0.02, Hit 1.15/rating, Crit 0.72/rating, Haste 1.0/rating, mp5 0.08. School damage lines are additive on top of Spell Damage for spells of that school. NAOWH (Dec 2): Sta .05, Int .15, mp5 .14, Nature .38, Arcane .62, Haste 10.7/1%, Hit 11.3/1%, Crit 8.5/1%.

| Stat | Weight (Spell Damage = 1.00) | Source and tag |
|---|---|---|
| Spell Power (item stat "damage and healing") | 1.00 | S2 |
| Spell Damage | 1.00 | S2 |
| Spell Healing (healing only line) | 0 | S2. A "+healing and +damage" line counts only its damage number. |
| Arcane Damage (extra, school) | 0.62 | S2 (SIM, NAOWH) |
| Nature Damage (extra, school) | 0.38 | S2 (SIM, NAOWH) |
| Hit, per 1%, below 17% total | 11.5 | S2 (SIM 11.5; NAOWH 11.3; FPP 10; TS 12). Nature's Reach 2/2 gives 4%, so 13% from gear. |
| Hit, per 1%, past 17% | 0 | S2 |
| Crit, per 1% | 10.1 | S2 (SIM 10.1; NAOWH 8.5; FPP 8; TS 8). Vengeance +100% crit damage bonus (TS), Nature's Majesty +4%. |
| Haste, per 1% | 10.0 | S1 for number (SIM; NAOWH 10.7). Haste on 4 items. FPP 6. Not scored by TS. |
| Intellect | 0.23 | S2 (SIM .23; NAOWH .15; TS .40; FPP .43). 15 mana + 1% crit per 59.9 at 60. Use 0.25. |
| Spirit | 0.05 | G (SIM .02; TS .25; FPP .3; NAOWH none). Reflection keeps 50% of regen (TS). Raise to 0.2 while leveling. |
| mp5 | 0.14 | S2 (SIM .08; NAOWH .14; TS 1.0; FPP .6). Wide spread. Use 0.14. |
| Stamina | 0.10 | G (NAOWH .05; TS .25; FPP .3) |
| Spell Penetration | 0.5 | G (TS ranks it 3rd, Finder leaves it unscored; FPP .8 x spell damage; derivation in FPP: one point is about one point of damage vs unresisted target, Classic rule, unconfirmed in play) |
| Armor | 0.005 | S2 |
| Strength, Agility, AP | 0 | S2 (no melee for Balance, TS) |
| Healing, Spell Damage vs Spell Power | see rows above | |

Role: ranged caster, leather and cloth (no stat bonus for armor type). Staff, dagger, mace, off-hand relics. Order (ICY Nov 4, with their warning "do not take this too seriously"): Hit to 17% > Crit > Spell Power > Intellect. TS (Dec 5, provisional): Hit 17% (13% from gear) > Spell damage > Spell penetration > Crit > Haste > Int > Spirit > Stamina. Eclipse rotation: a missed Wrath banks no Eclipse charges, which is why hit is first (TS).
Leveling: TS "Spirit and spell power first, because mana is what slows you down". Hit matters little before 60 (mobs of your level resist far less).
Not for Balance: Strength, Agility, AP, Defense, Block, healing-only lines, mp5-only gear if big spell power is the alternative.

### 3.4 Restoration (main stat: Healing = 1.00)

No sim weights exist (METHOD and wowsims restoration presets have none; GearMatic changelog: "Restoration Druid has no upstream weights yet"). Three addon/pricing sources disagree on mana stats by a factor of four, so this table is mostly [G] with a stated range.
- TS Upgrade Finder (Dec 1): Healing 1, Spell Power 1, Spirit 1, mp5 0.8, Int 0.4, Stamina 0.25, crit 10 per 1%, haste unscored, Armor 0.002.
- FPP (Oct, updated Dec 7): Healing 1, Spell Power 0.1 as healing (counts as healing too, 0.1 damage part), Spirit 0.9, Int 0.65, mp5 1.5, crit 3 per 1%, haste 3 per 1%, Stamina 0.2.
- NAOWH (Dec 2, "priced like Healer Stat Weights, as High Order Skyborne"): Healing 1, Spirit 0.99, Int 1.74, mp5 2.35, crit 9.8 per 1%, haste 12.8 per 1%, Stamina 0.05. Mana stats depend on the fight length setting (NAOWH 1.2.29 notes "Healer Mana works out Int and Spirit from their own mana, with a Fight Length setting").

| Stat | Weight (Healing = 1.00) | Source and tag |
|---|---|---|
| Healing (Spell Healing line) | 1.00 | S2 |
| Spell Power ("damage and healing") | 1.00 | S2 (TS, FPP). Healing power also gives spell power at 1/3 (ICY); spell damage on a healing item is worth 0.05 at most |
| Spell Damage (damage-only) | 0 | G (FPP .05 to .1 per school) |
| Spirit | 1.00 | S2 (TS 1.0, NAOWH .99, FPP .9). Bloom heals for 100% of your Spirit each time a Rejuvenation or Regrowth runs its full duration (TS talent data), Living Spirit +15%. Plus mana regen. |
| Intellect | 0.65 | G (range 0.4 to 1.74: TS .4, FPP .65, NAOWH 1.74). 15 mana + 1% crit per 59.9 Int; Heart of the Wild +10% Int. Worth more on short fights. |
| mp5 | 1.5 | G (range 0.8 to 2.35: TS .8, FPP 1.5, NAOWH 2.35) |
| Crit, per 1% (HoTs can crit in Forever) | 9.8 | S2 for TS and NAOWH (10 and 9.8); FPP 3 is the outlier. Improved Regrowth +50% crit on Regrowth, Nature's Majesty +4% (TS). |
| Haste, per 1% | 4 | G (NAOWH 12.8, FPP 3, TS unscored; ICY says haste is "very rare"; haste does not affect HoT ticks per ICY; HSW: not checked whether it speeds ticks) |
| Stamina | 0.2 | G (TS .25, FPP .2, NAOWH .05) |
| Armor | 0.005 | S2 |
| Strength, Agility, AP, hit, expertise, Defense | 0 | S2 |

Role: healer, leather and cloth. Order, ICY (Nov 4, "do not take too seriously"): Healing power > Intellect > Spirit > mp5 > crit. TS (Dec 5): Spell healing > Crit > Haste > Spirit > Intellect > mp5 > Stamina. The orders differ: ICY puts mana stats before crit, TS puts crit second. Leveling: TS "Spirit first, then spell healing, then Intellect" (Spirit weight rises from 0.4 to 1.0 at bracket 20, an odd detail in its finder).
Not for Resto: Strength, Agility, AP, hit, expertise, Defense.
OPEN: ICY said spell power coefficients (Rejuvenation 0.8, Regrowth 0, Healing Touch 0) which look like extraction errors on its page; do not rely on them.

---

## 4. Leveling notes (all three)

- Hit, crit weights per 1% should be scaled with level: TS multiplies by bracket level / 60 in 5 level brackets (minimum 5) [S1]. FDB shows Agility per crit grows 29 times from level 1 to 60 for Rogue (2.3 to 29), Hunter 4.6 to 52.9, Druid 4.9 to 20.0. So compute Agility weight dynamically: w_Agility = w_AP_from_Agility + w_crit_per_percent / AgiPerCrit(level) (+ ranged AP terms for Hunter). [D]
- Hit needed: 5% vs mobs of your level, so an item with hit is worth full weight only up to about 3% to 5% before 60 (spell hit 4%).
- Leveling gear rarely has hit or crit; weapon DPS is the main upgrade (TS rogue, hunter, druid leveling tables). Resto and Balance leveling: Spirit and spell power (TS).
- Stamina and armor matter more while leveling: pawn-forever multiplies Stamina, health, Hp5 by 3 and armor, Int, Spirit, mp5 by 2 below 60 [S1]. For this addon: Stamina 0.3 (Rogue, Hunter, Cat), 0.4 (casters) while leveling is a [G] that fits.
- Dec 1 hotfix: Stamina at 15 applies "above 20 Stamina", low level characters without that stamina benefit least (BLIZ).

## 5. Summary of stat-by-stat "clearly NOT" screens

- Rogue: Intellect, Spirit, Spell Power, healing, mp5, Defense, Block, shields, two-handers, mail/plate. Hunter: Spell Power, healing, Defense, Block, shields, plate, melee-only gear for BM and MM. Cat: Intellect, Spirit, spell power, healing, Defense, Block. Bear: spell stats, Int, Spirit. Balance: Str, Agi, AP, healing-only. Resto: Str, Agi, AP, hit, expertise.

## 6. Weights that are guesses or single source (what to check first)

Guesses [G]:
- Rogue: hit past cap (5/5/3), Stamina, dodge, weapon skill (0.6% hit per point), ranged AP 0.
- Hunter: plain AP for BM and MM (0.10), Strength for BM and MM (0.05), Intellect without Careful Aim (0.15), Spirit (0.1/0.05), mp5 (0.3/0.2), hit past cap, expertise for BM and MM (0), Stamina, haste for BM, MM (6), Defense.
- Cat: Stamina (0.10), weapon DPS conflict (3.2 sim vs 8.6 Naowh vs 6.1 TS).
- Bear: "past 440" Defense multiplier 0.3.
- Balance: Spirit (0.05), Stamina (0.10), Spell Penetration (0.5).
- Restoration: Intellect (0.65), mp5 (1.5), haste (4), Stamina (0.2), spell damage (0). Whole Restoration table is low confidence.
Single source [S1]:
- All SIM numbers are one origin (WoWSims) even when NAOWH and pawn-forever copy them; NAOWH and the 2 other hand-set tables (TS, FPP) corroborate order of magnitude only. Marked S2 where TS/FPP/NAOWH cluster near the sim.
- Cat and Bear weapon DPS, Cat Feral Combat Skill, Physical Damage, Armor Penetration, Spell Piercing (Rogue), Rogue OH DPS (SIM vs TS), Hunter melee/OH weights (SV only, from SIM), Hunter MM crit boost (NAOWH MythicSim), Hunter Int (wide spread .28 to .81).
- Haste values for all (SIM) while only 4 items carry haste.
- 1 ranged DPS = 3.3 Agility for Hunter is SIM plus NAOWH (3.1-3.6, MythicSim for MM/SV), TS and FPP say 5.6.

Open in-game checks needed before shipping (also listed by FPP): what `C_Item.GetItemStats` returns for hit and crit (rating or percent), whether plain AP on Hunter gear is ranged too, whether Nature's Reach hit applies to Feral, whether a Feral AP weapon line exists, Forever Stamina per point (15 after Dec 1 vs 10 in FDB), the Hunter hit cap (8% or 9%).
