# Data bars

The strip pinned to the bottom of the screen: the data bar (time, gold, rested, FPS, latency, durability, bag slots, optional reputation and professions) with the XP bar stacked flush on top of it. Together they are "one console strip, split in two"; the control deck stands on the XP bar.

## Key Files
- `DataBar.lua` -- `ForeverSTUwaveDataBar` (height `Segments.BAR_HEIGHT`, 20), the segment list, `FS.DataBarSegments` (the door the Data bar page uses), the gold record other characters read.
- `XPBar.lua` -- `ForeverSTUwaveXPBar` (docked on the data bar), the look variants (`FS.xpVariants`, `/fsxp`), the stock bar hide, `FS.xpBarHeight()` (the saved look's height).

## Profession icons (the PROF segment)
- The PROF segment shows one cell per profession (primaries first, then Cooking, Fishing, First Aid): the profession's own icon (`GetProfessionInfo` icon, crop 0.07..0.93, `BAR_HEIGHT - 4` square) and its skill number. All of it lives in the `PROF` table in `DataBar.lua` (the file is near the parse gate's file scope local limit, so new helpers go in that table, not new locals).
- Each icon is a `SecureActionButtonTemplate` button parented to the segment. Crafts and Mining are `type="spell"` (Mining casts Smelting); Herbalism, Skinning, Fishing and any unknown skill set no type and open the professions book from `PostClick` through `OpenWindow` (`ToggleProfessionsBook`, then `ToggleSpellBook(BOOKTYPE_PROFESSION)`, then `ToggleCharacter("SkillFrame")`). The segment itself no longer opens anything for PROF.
- Combat: attributes, shown state and positions change out of combat only. A changed set in combat is held in `state.pending` (or `state.seatPending` for a layout move) and replayed from `BindSecureClicks` on `PLAYER_REGEN_ENABLED`; the skill numbers keep updating live.
- Hover: `PROF` cells set `segment.hover` and show the segment tooltip through `ShowProfTooltip`; leaving or hiding a cell releases it. The XP bar follows its tooltip only while `IsMouseOver` says the pointer is on the bar (`PointerOn` in `XPBar.lua`), and releases it on hide.
- `tools/databar-harness.py` (icons, secure attributes, combat deferral, hover), `tools/xpbar-harness.py` (hover) and `tools/databarpage-harness.py` (the config preview shows the same icons and numbers) cover it.

## Durability data
- `FS.DataBarDurability` (`DataBar.lua`) is the one reader of equipped-gear wear: `WARN` (50), `LOW` (20), `SLOT_NAMES` and `Pieces()` (a list of `{ slot, name, cur, max, pct }`, secret or empty slots skipped). The DUR segment's value and tooltip and the durability figure (`Modules/Skins/DurabilityKnight.lua`, the stock armor doll's replacement, five looks) both read it, so the thresholds stay in one place. It is defined at file scope, so it exists whether or not the bar is built.
- `tools/databar-harness.py` pins the export; `tools/durabilityknight-harness.py` covers the durability figure.

## Module power
One switch, `m.data` (`Core/ModuleSwitch.lua`; the store and the gate shape are in `Modules/Config/CLAUDE.md` "Module power"), covers both bars. Decision (B5d): there is no separate XP bar switch, the XP bar is built to stand on the data bar and is drawn as its second half, so keeping it alone would leave a 20 unit hole under it and make the XP bar impossible to turn off. Off, neither bar exists and the game's own XP and reputation tracking bar is left as the game has it.
- Start: each file makes its login frame from `MS.WhenOn("m.data", Start)` (the data bar's first, so its PLAYER_LOGIN seat still comes before the XP bar's). `MS.MarkBuilt("m.data")` at the end of the data bar's `Init`. `HideBlizzardBars` (`UnregisterAllEvents`, `Hide` and an OnShow re-hide on `StatusTrackingBarManager` and its two containers) runs only from that login handler, so off never runs it.
- Stays defined while off: `FS.DataBarSegments` (the order, the segment switches, the titles and `Segments.BAR_HEIGHT`), `FS.DataBarDurability` (see Durability data), `FS.xpVariants`, `FS.xpBarHeight()`. `/fsxp` says the module is off and saves nothing. The gold segment's record of this character's gold stops with the bar (nothing listens for `PLAYER_MONEY` while off).
- The control deck must not move (`Deck.lua`, `AnchorChassis`): with the module off it anchors to the screen bottom right at the height the two bars made, the data bar's height plus `FS.xpBarHeight()` (32 with the default look), at the same distance from the right edge, and reports nothing. With it on the chassis stands on the XP bar's top right as before; because both bars now start at ADDON_LOADED, after the deck's own file scope login handler, that handler's first try finds no XP bar and the retry a frame later seats it (the retry was written for an XP bar that is late).
- `tools/moduleswitch-harness.py` (B5d rows): the data bar off and on, the deck's seat on and off for the default and a saved look, and the listening of both files.
