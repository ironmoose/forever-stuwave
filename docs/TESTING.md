# Forever STUwave: beta testing

Use the [README installation and update instructions](../README.md). Close the game before deploying an update, and fully restart for newly added files, bindings or textures. The visible addon name is **Forever STUwave**; its folder is `forever-stuwave` and manifest is `forever-stuwave.toc`.

Judgement behavior and its HUD lane, Quick Keybind, and the current key label visuals have been checked in game. Seal/aura clicks, chamber expiry and no-seal states, the shoulder seam, and minimap placement on a new character's first login still need checks. Advanced Paladin level 10/20 rotation rules remain incomplete. The checklist below also helps catch regressions in checked features.

To run every check of the rebuilt settings window in one sitting, work down [Config rebuild client checks](#config-rebuild-client-checks); it is ordered by page.

## Report a bug: /fsbug

Inspect reports before posting them publicly. Use [GitHub issues](https://github.com/ironmoose/forever-stuwave/issues/new) or send the report directly to the maintainer. Include the build's version or Git commit when you know it.

Type this in chat the moment something looks wrong:

    /fsbug what you were doing and what looked wrong

The note is optional. A window opens with the report in it.

1. Click inside the window.
2. Press Ctrl+A, then Ctrl+C.
3. Paste into a new .txt file and send it to the maintainer.

It is safe to run in combat. Escape or the Close button closes the window.

Other commands:

- `/fsbug all` shows every stored report (the last 20 are kept).
- `/fsbug clear` deletes the stored reports.

## Beta 8.1: themes, small Gunsight looks and bag handles

Fully restart WoW first; this build adds new files.

1. **New themes:** /fsconfig, Theme page. Pick Classic, Keep and Tome in turn. Open the character window, bags, mail and a vendor under each: no piece from another theme, and no gaps at the corners.
2. **Your own theme:** start from any theme, change the frames, bars, floor and one color, and save it under a name. It gets a card. Type /reload: the same look comes back. Switch to another theme with a change you have not saved: it asks first.
3. **Share a theme:** copy its code, delete the theme, and bring it back from the code.
4. **Small Gunsight looks:** /fsconfig, Gunsight HUD, Target side and Player side. Try each look in a fight. Full puts the box back.
5. **Bags:** /fsedit, then drag the bags, the reagent bag and the keyring one at a time. Close and open them, then /reload: each opens where you left it. Use an item from each, in and out of a fight.
6. **Meters:** with a few classes in the group, every name and number reads, Priests included. Minimize linked windows: they stay joined.
7. **Gear durability:** point at it. The list names every piece with its percent.
8. **Shaman next spell and Warlock Decimation:** fight a few mobs. The suggested spell is one you can cast, and the Decimation alert shows when the target is low.
9. **Dungeon nameplates:** friendly plates show names only inside, and your own setting is back outside.

## Beta 8: meters, loot, vendors and moving windows

Fully restart WoW first; this build adds new files.

1. **Move windows:** drag the vendor, character, talents, mail and world map windows by the title bar. Close and reopen each: it opens where you left it. Right click the title bar: it goes back. In a fight the world map, talents, character and guild windows stay put, with no error.
2. **Meters:** the gear on a meter window, Test fight. Drag one window against another: they join, and Shift while dragging pulls one out. Click a player for the spells. After a real boss fight the segment menu lists it.
3. **Post to chat:** the gear, Post to chat, Party. The lines match the window.
4. **Loot rolls:** /fsconfig, Loot, Show practice rolls. In a group, each roll says if it is an upgrade, the button opens the rolls, and the winner shows at the end.
5. **Loot Log:** the chest key in the micro menu. After a run it lists the rolls, your items and your money.
6. **Vendor list:** search, each filter, Hide known, and buying one item and a stack.
7. **Addon list:** click a checkbox itself, not the row. The addon switches.
8. **World map in combat:** open it in a fight and click a quest pin. No "action blocked" message.

## Stutters and hitches

If the game stutters, a short sample shows when it happens and whether an addon is behind it.

1. Type `/fsperf` and play for 60 seconds the way that stutters (running around, fighting). Chat says "sample saved" when it is done.
2. Type `/fsbug stutter` and send the report as above. It carries the sample.

For addon detail, turn on CPU profiling first: `/fsperf on`, then `/reload`, then steps 1 and 2. Profiling slows the game a little, so type `/fsperf off` and `/reload` when you are done. It is off unless you turn it on.

## Minimap on a new character's first login

The minimap may sit in the wrong place on a character's very first login only.

1. Create a new character and log in. Do NOT type /reload.
2. Look at the minimap: it should sit in its usual seat at the top right.
3. Type `/fsbug minimap first login`, copy the window as above and send it to the maintainer, whether the minimap looked right or not.

The log is account wide: if another character already logged in with this build, send the /fsbug before your next login or /reload, or this login's log is lost.

Optional developer diagnostics: `/fscheck` records what this client exposes in and out of combat.

### Priest check (developer diagnostic)

Log in on a priest. This records what a priest UI could read on this client, out of combat and in combat, side by side. It only reads; it casts and clicks nothing.

1. Out of combat, type `/fscheck priest`. It saves an out-of-combat snapshot and starts logging.
2. Play normally for a few minutes: pull a mob (the in-combat snapshot saves about 4 seconds into the fight), cast and wand, drink, shield yourself and a party member if you have one, and kill a mob or two. Typing `/fscheck priest` again re-snapshots the state you are in, and keeps the logs. If you start it in combat, the out-of-combat snapshot follows when the fight ends.
   Run 2 setup: a party member in your group (the party1 rows are void without one), you holding Inner Fire and a Power Word: Shield (so Weakened Soul is up), Renew cast on the party member, and about 30 seconds idle after a mana cast (no casts, mana below max) so the mana regen window and the tick phase show up in the power log. Also target a mob in combat: the snapshot records its classification and level to see how durable it reads. The logs now carry `powerFrequent` sampled to about one entry a second (`total` is the raw event count, `sampledOut` what was skipped) and `powerOther` for non-mana power events; the power logs hold 300 entries (about five minutes of the sampled ones), the others 50; a cost call that returns nothing is read as a free spell (`costAssumption` in the saved meta); every spell id in the snapshot records the name the client resolves it to (`spellName`). The AuraContainer matrix is not part of this check.
3. `/fscheck priest off` stops the logging (it stops by itself after 20 minutes). Then `/reload` or log out to save.
4. Send the `fscheck.priest` table from `ForeverSTUwaveDB` in `WTF/Account/<id>/SavedVariables/forever-stuwave.lua`. It holds the account's settings too: strip those first.

The plain `/fscheck` run adds the same snapshot part to its own out-of-combat and in-combat snapshots when the character is a priest. `/fscheck reset` clears all of it.

### Shaman check (developer diagnostic)

Make a fresh Shaman and level it a little. This records what a Shaman totem bar could read and do on this client. Do it at level 4 or higher, once the first Earth totem (Stoneskin) is learned; the other elements and Call of the Elements / Totemic Recall come later, so run it again as you learn them. Whatever cannot be checked yet because a spell is not known is listed by name in the chat and in `checks.notRun`; it is skipped, not failed. The snapshot and the logs read Blizzard's totem state and never change Blizzard's frames, but the snapshot does write to two hidden throwaway frames of its own (a Cooldown and a StatusBar, handed the totem duration object to see whether the client accepts it), so it is not strictly read only. The totem button row below and `setslot` / `destroy` are the only things that click or call anything protected, and only when you type or click them. Recommended order: `/fscheck shaman` first (steps 1 and 2), then `buttons` (step 3).

1. Out of combat, drop an Earth totem (keep the totem in the bags), then type `/fscheck shaman`. It saves an out-of-combat snapshot (including a live totem), prints which spells it knows and which checks could not run, and starts 30 minutes of logging.
2. Fight a mob with the totem down (the in-combat snapshot saves about 4 seconds into the pull; the totem must still be up). Drop and let expire or dismiss a totem a couple of times; each `PLAYER_TOTEM_UPDATE` is logged with a readout. Typing `/fscheck shaman` again while it is logging re-snapshots the state you are in and keeps the logs; typing it after `off` or the timeout starts a fresh record (new snapshots and logs) but keeps the earlier strip, `setslot` and `destroy` runs. If a totem slot reads secret in combat the chat and `checks.notRun` say "N of 4 totem slots unreadable (secret)" instead of claiming no totem was down. If the native totem bar is on screen at your level, leave it there.
3. Out of combat, type `/fscheck shaman buttons`. A small purple "SHAMAN TOTEM BUTTONS (temporary)" appears just below screen centre, above the target cast bar, with three buttons: dismiss (left-click slot 1, right-click slot 2, shift-left-click slot 3, shift-right-click slot 4), a castsequence through your first two known totems (click it repeatedly; with only one totem known it repeats that one, for example Stoneskin twice; the sequence resets after 15 seconds or when you leave combat), and Totemic Recall once known. If the check is not logging (after `off` or the timeout) the command re-arms the logging over your saved record and never replaces it. With a totem down click the dismiss button for the slot it sits in (Earth should be slot 2, but that is one of the things this records), and click the castsequence button. Do it out of combat, then again in a fight (the strip stays clickable in combat; it cannot be built or changed there). Each click is logged with the totem state before and after and the events that followed. `/fscheck shaman buttons off` hides it, out of combat. In combat it can only fade the strip (alpha 0): the buttons stay clickable, invisible, until combat ends, and then they hide by themselves. The same holds for `/fscheck shaman off`, the 30 minute timeout and `/fscheck reset` typed or reached in combat.
4. If the native totem bar shows at your level, run `/fscheck shaman setslot` yourself in combat (it picks another known totem for the Earth slot, using the native bar button's own action id when that button exists, and puts the old one back when the slot held a plain spell). If the slot was empty, held something else or could not be read, or if only one totem is known so the pick is the current one (a no-op that only shows whether the call is blocked), nothing is restored and the chat line says so: when it says the slot was left changed, set it back by hand. The chat line prints first. If the client prints ADDON_ACTION_BLOCKED, that is the result; note it. `/fscheck shaman destroy` (optionally with a slot 1 to 4) calls `DestroyTotem` from addon code with a totem down; try it out of combat and once in combat the same way.
5. `/fscheck shaman off` stops the logging (it stops by itself after 30 minutes) and hides the strip out of combat; in combat the strip is only faded and hides when combat ends. Then `/reload` or log out to save.
6. Send the `fscheck.shaman` table from `ForeverSTUwaveDB` in `WTF/Account/<id>/SavedVariables/forever-stuwave.lua`. It holds the account's settings too: strip those first.

`/fscheck reset` clears it too.

### Reads check (developer diagnostic)

This records what a group, a bag, a cast bar and a pet let an addon read on this client: group threat, spell range, other units' cast information, profile string encoding, bag families, talent trees and roles, pet happiness and the stable list, weapon enchant timers and the aura container filters. It only reads, apart from two hidden throwaway frames of its own (a cast bar and an aura container) that it uses to test the duration object and the filters. Nothing runs until you type `/fscheck reads`; it registers four events (combat start and end, cast start, channel start) and drops them again when the run ends, is stopped or is reset. It never opens a panel or clicks anything.

Run 1, solo (any character, no group; a Hunter or Warlock with the pet out, a Shaman with a weapon imbue or a Rogue with a poison on makes the pet and weapon rows meaningful):

1. Out of combat, target something (a critter is fine) and type `/fscheck reads`. Chat says it saved the out of combat part (solo) and what is armed. Ten parts are saved at once.
2. Pull a mob. Samples come 4, 12 and 24 seconds into the fight. If a mob casts at you, or you target something that casts, the first 8 casts of target, focus, nameplates and bosses are recorded too, and three of them drive a throwaway cast bar to see whether the duration object is accepted.
3. When the fight ends chat says "done, /reload or log out to save". Type `/reload`. `/fscheck reads off` stops early, and a run stops itself after 30 minutes.
4. If you forget to start before the pull, type it in combat: it skips the out of combat part and samples 4, 12 and 24 seconds from that moment.

Run 2, in a group (the part that matters most for threat): join a party, or a raid if you can, with someone tanking. Out of combat, target the mob or the tank's target and type `/fscheck reads` (the mode is party for 2 to 5 members and raid above that; the solo record is kept, and only a second run in the same state replaces its own). Pull and fight for at least 24 seconds, keeping the mob targeted so member threat has a target to read, then `/reload`. A raid run records up to 40 raid units and the first 12 nameplates.

The results are in `ForeverSTUwaveDB.fscheck.reads` in `WTF/Account/<id>/SavedVariables/forever-stuwave.lua` (written on `/reload` or logout). It holds the account's settings too: strip those before sending. Values are stored as text: the plain value, `secret`, `nil`, `absent` (the API is missing) or `error: ...` (the call threw). How to read the parts:

- `threat`: `mobs.target / focus / nameplateN` is the player's threat on that mob and `members.player / party1..4 / raid1..40 / pet` is that member's threat on the target. Plain digits in the party or raid records mean a group Aggro % can be shown; `secret` in the combat samples but plain out of combat means in combat it must fall back to the status colour. `predicates` is what the game says should be secret; a `false` there next to a `secret` read is worth a note.
- `range`: boolean text in and out of combat means range checks may drive fades; `secret` in combat means they cannot.
- `encoding`: `equal = true` means a profile string survives serialize, compress, encode and back; `sizes.encode` is the characters a pasted string costs and `failedAt` names a step that broke.
- `bags`: `b0..b5` with `free` ("freeSlots,bagFamily"), `family` (bit mask: soul bag, ammo pouch, quiver), `name` and `slots`, plus `numBagSlots` and `reagentBagIndex`.
- `roles`: the talent trees, the talent art sheet names and the specs of every class, so the class to tree to role table can use real names.
- `casts`: plain name and times on other units mean a cast bar on a frame can show the spell name; `secret` there with `setTimerDuration = ok` means the bar can fill but cannot be labelled.
- `pet`: `infoHappiness` (plain digits mean the happiness dot can use them), `stable` (the pet list) and `callPet`.
- `weapon`: plain values in the combat samples mean poison and imbue timers can be read live (run it with an imbue or poison on).
- `auraFilters`: `accepted = ok` and `frames` above 0 on the party unit mean the engine's aura container takes that filter for party cells.

### Panels check (developer diagnostic)

This opens each of a few stock panels once, closes it again and saves whether the calls were allowed, out of combat and in combat. It runs only when you type `/fscheck panels`. It touches only the panels in its own list, closes what it opened and leaves alone a panel that was already open or whose state it cannot read.

1. Out of combat with no panel open, type `/fscheck panels`. Chat prints one line with every call's result. The record is `panels.ooc`.
2. Pull something, then type `/fscheck panels` in combat. The record is `panels.combat`. Some calls are expected to be blocked; the client may print an ADDON_ACTION_BLOCKED popup, which is itself the answer (the record keeps the error text). `leftOpen` must read "none" in both records.
3. `/reload`, then send the `fscheck.panels` table from the same file as above, settings stripped. `open = ok` with `shown = true` in combat means a click may open that panel in combat; an error text or `shown = false` means it has to wait until combat ends.

`/fscheck reset` clears every result, the reads and panels records included. Typing a plain `/fscheck` again keeps them.

## Paladin: seals, auras, Seal module, chat font

Use a Paladin that has learned at least one seal. Step 6 works on any class.

1. Install this build and do a FULL client restart, not /reload. This build
   adds new files (.toc lines, Bindings.xml, .tga images) that only load on
   a restart.
2. Seal and aura buttons, on the Console's top-left shoulder:
   - Top row is seals. Each seal you have learned shows, packed from the
     left. Slots for seals you have not learned stay hidden.
   - Bottom row is auras. They are your Paladin's forms. The active one is
     highlighted. Switch aura and check the highlight follows (needs two
     auras, skip otherwise).
   - Click a button: it casts. After you cast, the global cooldown sweep shows on the button,
     and a seal or aura with a cooldown of its own turns violet (see "Bags, action bars and stances").
   - If you turn the Console off (`/fsconsole off`), the buttons sit above
     the stance bar spot instead. Then `/fsconsole on` before step 4 (the
     switch waits for combat to end).
3. Quick Keybind (button names are Blizzard's wording and may vary):
   - Open Blizzard's Quick Keybind mode: Esc > Options > Keybindings, then the
     "Quick Keybind Mode" button.
   - Hover a seal button, press a key, then click Okay.
   - Leave the mode and press the key: it casts that seal.
   - Type /reload and press the key again: the binding is still there.
   - Check the labels: white text on dark backing, matching the action bars.
     Middle Mouse displays as `MM`; Mouse Button 4 as `MB4`, and so on.
     Modified labels stay compact, such as `C-MB4` and `S-MM`.
   - If Quick Keybind won't take, bind the key through Key Bindings > AddOns
     instead, and say so in your report.
   - Open Key Bindings > AddOns. The "Forever STUwave" header lists the seal
     names ("Seal of Righteousness" and so on).
   - Turn the "Cast on key down" option on, test, then turn it off and test
     again. It must be one cast per press either way. (Wording varies. It is
     in Options > Combat; some clients put it under Gameplay > Controls.)
   - Optional, needs a level-up: bind a key to a seal, then learn a new seal.
     The buttons repack, but the key still casts the same seal.
   - Aura keys use the game's own stance bindings, so learning a new aura can
     move a key to the neighbouring aura, the same as Blizzard's stance bar.
4. Seal module, in the Gunsight's upper or lower area (pick "Class Module" for
   an area in the config window; the "Seal module" section at the end of this
   file has the full check). It is the wax seal and the Judgement hammer:
   - Cast a seal: the wax seal takes the seal's colour and emblem and drains
     from the top down over 30 s, the seconds under it. Under 3 s an amber
     crack flickers across it. At expiry it is an amber dashed ring (pulsing
     in combat) with three dashes.
   - Cast Judgement: the hammer swings into the ground (flash, pillar of
     light, shockwaves, a shake), rises and refills from the pommel over the
     10 s cooldown, then breathes and glints when ready. The seal stays up.
   - Under Crusader, Light, Wisdom or Justice the target gets a glowing rune
     in the ground with a ring that drains over 40 s (10 s for Justice).
5. Look at the shoulder where it meets the Console's top line. It should look
   like part of the Console, with no notch and no bright seam.
6. Chat font. Chat text defaults to 14 pt. `/fschat size` prints the size and
   `/fschat size N` sets it (whole numbers, 10 to 24). A chat window where you
   picked a size earlier in Blizzard's font menu is left alone: use
   `/fschat size 14` to force it.
7. Send back: `/fsbug` with a note on what you were doing, sent as above, plus
   a screenshot of anything that looks off.

## Warrior: stance shoulder and stance keys

Use a Warrior with at least Battle Stance. Defensive and Berserker stance
slots stay empty until learned. Do a FULL client restart, not /reload.

1. Stance shoulder: with the Console on, the stances stand on the Console's
   top-left shoulder, the same place as the Paladin's seals, in the order
   Battle, Defensive, Berserker. A stance you have not learned leaves its
   slot empty. The block should look like part of the Console, with no seam.
2. Click a stance: it casts, and the active one is highlighted. Quick Keybind
   (Esc > Options > Keybindings) binds each stance button; the key follows the
   stance, not the slot.
3. Stance keys: bind a key to a stance, switch stance, `/reload` and zone
   through a loading screen. Each button shows ONE key label, never two drawn
   over each other. Report it with `/fsbug` if a second label
   returns, and say when it came back.
4. `/fsconsole off`: the stances go back to their own row (the old stance bar
   seat), `/fsconsole on` returns them to the shoulder. The switch waits for
   combat to end. `/fsedit` offers a box for the stance bar only while it is
   on its own row.
5. Other classes keep their stance bar as before (Druid forms, Rogue stealth).
6. Thunder Clap tab (level 6 and up): a one key tab stands 16 px right of the
   stances. Cyan ring when Thunder Clap is ready; a cast throws two outline
   shockwaves (cyan, then pink) with a flash, and the key fills violet for the
   6 second cooldown, flashing back to cyan at ready. Under 20 rage it reads
   RAGE in red; in Berserker Stance it goes grey and reads STANCE. The tab is a
   display only: clicking it does nothing. Addon tabs page, Warrior: "Thunder Clap
   tab" turns it off, "Shockwave motion" keeps it still. Note whether every
   other ability's global cooldown also starts a short fill on it.

## Shaman: totem tab

Use a Shaman who knows at least one totem (Stoneskin is level 4). This adds
new files (an addon file, key bindings and textures), so do a FULL client
restart, not /reload. If your Shaman has the Call of the Elements spell
(level 20), check the set drop too.

1. The tab: with the Console on, six buttons stand on the Console's top-left
   shoulder, the same place as the Paladin's seals: Fire, Earth, Water, Air,
   Set drop, Recall. Totems you cannot use yet show a dotted outline with the
   level they open at (Earth 4, Fire 10, Water 20, Air 30, Set drop and Recall
   20) and are dimmed. The tab should look like part of the Console, with no
   seam. Ghost Wolf is still on the stance bar.
2. Left click an element button: it drops the totem shown on the button. Right
   click it: that element's totem goes away at once. Shift-right click any
   element button: ALL your totems go away at once (try it in combat too).
   Hover for the reminder text, which mentions this.
3. Change totem: move the cursor onto an element button and a square piece
   with an up chevron appears just above it, rising a little over the tab's top
   edge while the tab outline grows a bump around it (a bump shoulder is wider
   on Fire, the leftmost button). It goes away, bump and all, when the cursor
   leaves the button and the piece (it must not flicker as you move from the
   button onto it; its click area is the piece itself, the full width of the
   button, and never reaches into the button face). The chevron glows when the
   cursor is on the piece, and points down while the list is open.
   Clicking anywhere on the button face must still drop, dismiss or show
   the tooltip, never open the list. Click the piece, or Alt-click the button
   (Alt-click must NOT drop a totem). A list of the totems you know for that
   element appears. Click one: the button now shows it and drops it. Try
   it in combat too: a pick made in combat is applied when the fight ends, and
   the button keeps showing the old totem until then. Alt-modified keybinds on
   the totem buttons (Alt, Alt+Shift, Alt+Ctrl) open this list instead of
   dropping a totem. Note if a pick ever does not stick (the button switching
   back, or a chat line saying the slot did not take the pick). Before you have
   Call of the Elements (under level 20) there is no totem bar to fill: the
   button casts the totem by name, a pick only takes effect out of combat, and
   no chat line is expected. Learning Call of the Elements, or a new totem,
   makes the tab try the totem bar once.
4. Log out and in: each element remembers its totem. Blizzard's own Totem Bar
   no longer shows: no floating totem button over the Console's third row and
   no yellow flyout arrow on hover, at level 4 or after learning Call of the
   Elements or a level. A pick made by Blizzard's own logic (for example when
   you learn a new totem) still reaches the tab. /fsbars blizz brings Blizzard's
   bars back, /fsbars fs hides them again.
5. Set drop (Call of the Elements, level 20): drops your set. At level 30,
   Shift-click drops the Call of the Ancestors set. Recall (level 20) takes
   your totems back.
6. Totem timer: with a totem down, its button fills with the element colour
   and drains. The cooldown swipe runs on the button after a drop. Report it
   with `/fsbug` if the timer never shows in combat.
7. Quick Keybind (Esc > Options > Keybindings) binds each of the six buttons.
   Bound keys show as the button's key label.
8. `/fsconsole off`: the tab goes back to sit above the stance bar, and
   `/fsconsole on` returns it to the shoulder. Other classes see no tab.
9. Two more cells sit at the right end of the tab: Preset 1 and Preset 2. They are checked in the next section.
10. When a totem goes away, an alert shows. It is checked in the section after the next one.

## Shaman: totem gone alert

Use a Shaman who knows at least two totems of different elements (Earth 4, Fire 10). This adds a file, so do a FULL client restart, not /reload. Nothing here has been seen in the game yet: the look, the seat and the timing are for you to judge, so say what feels wrong. `/fsconfig`, Addon tabs, Shaman has two new groups: "Remind me about" (Fire, Earth, Water, Air, all on) and "Alert" (Totem gone alert, with Centre callout, Totem button flare, Play a sound and Flash and glow under it).

1. Defaults: Totem gone alert on, Centre callout on, Totem button flare off, Play a sound on, Flash and glow on. Hover a row for its tip.
2. Drop Stoneskin or any totem, then walk away from it until it runs out, or let something kill it. A plate appears above your character: the totem name with GONE under or beside it, in the element's colour, three quick rings round it at the start, one sound. It holds for about 4 seconds, fades over about 2, and is gone. Say whether it is clearly noticeable without looking at the bars.
3. Drop the same totem again while the plate shows: the plate clears at once. Let two totems of different elements run out close together: two plates stack downward, the older one on top.
4. Dropping the same element again right after it expired, or replacing a totem with another of the same element, must NOT flash the plate. Say if you ever see it flash for a replaced totem.
5. These must stay silent: Totemic Recall (Recall button), Shift-right click on a totem button (dismiss all), a right click on one totem button, and a loading screen (zone in with totems down, or log in). Say if any of them flashes.
6. Turn off Centre callout and let a totem go: no plate. Turn on Totem button flare: the element's button floods with its colour, rings and a GONE flag, blinks for about 4 seconds, then stays steady until you drop the totem again. Try it in combat too: the flare must still appear, and clicking the button must still drop the totem.
7. Turn off Fire in "Remind me about" and let a Fire totem go: no alert for Fire, the other elements still alert. Turn off Play a sound: the plate shows with no sound. Turn off Flash and glow: no rings and no blinking, a steady border. Turn off Totem gone alert: nothing at all.
8. Change the theme (`/fsconfig`, Look): the plate and the flare follow its colours. Report with `/fsbug` if a loss in combat does not alert at all (the game may hide whether a totem stands during a fight), and say whether it alerts after the fight.

## Shaman: click a totem pole

Needs the Gunsight HUD with its Class Module shown (a target is needed for the poles to show) on a Shaman who knows at least one totem. This build adds a file: do a FULL client restart, not /reload.

1. Target anything. Left click anywhere on an open element's pole (the whole column, from above the crown to under the label, including a DROP head): it drops the totem the totem tab shows for that element, exactly as left clicking that tab button does. Click a pole whose totem already stands: it drops it again. Locked poles (dotted mold) do nothing.
2. Change the pick on the tab (cursor on the button, piece, list): the pole now drops the new pick. Try it in combat too: a pick made in combat applies when the fight ends, on the pole and on the tab alike.
3. Do it in combat as well: clicks on a pole must still cast. With no target the poles are gone and so is the click. Right drag over a pole should still turn the camera; if it does not, say so.
4. Move the Class Module to the other area (`/fsconfig`, Gunsight): the click follows the poles. Do it in combat: the click stays where it was until the fight ends. Turn the Gunsight off out of combat: the poles do nothing.

## Shaman: totem presets

Use a Shaman who knows at least two totems of different elements (Earth 4, Fire 10). Do a FULL client restart, not /reload. Two cells, Preset 1 (cyan outline) and Preset 2 (pink outline), stand at the right end of the totem tab. The tab is wider than before. Everything here also needs to be tried in combat where marked.

1. Unset cells: a character with no saved presets sees two dim, dashed cells with a "+" and the plate UNSET. A plain click on one does nothing.
2. Make a preset: Shift click an unset cell. It is made from the totems on the four totem buttons and its editor card opens. Press the cell once per totem: each press drops the next totem of the preset in drop order, the arcs of the dropped totems glow, the next arc is thick, and its icon replaces the number in the middle. A small step count (for example 2/4) shows above the cell while the steps run.
3. The steps start over after combat ends and after a few seconds without a press. Try the presses in combat: they must still drop totems. Not yet checked in game: that one click casts exactly one totem per press in combat. Report with `/fsbug` if a press drops the wrong totem or the same one twice.
4. A totem you cannot use yet shows as a dashed grey arc with its level; the step skips it. A preset with only locked totems steps nothing.
5. The editor card (Shift click a cell with a preset, or any keybind on the cell that includes Shift): a name box (up to 8 letters), a row of seven outline colour swatches (cyan, pink, violet, amber, green, red, white), four drop order rows, and CLEAR. Each drop order row is one button across its whole width: click it to pick that element's totem from a list of the totems you know, or "left out". The up and down arrows reorder the rows. Every change saves at once. CLEAR asks twice.
6. Pick a colour swatch: the cell's border, glow, underline and name plate take the colour at once. The colour belongs to the cell: clearing the preset keeps it.
7. Editing is shut in combat: the card closes when combat starts and refuses clicks. Choosing a colour is an edit too, and is refused in combat. Report it if the card stays open into a fight.
8. Name plates: the name sits on a small plate above each cell. Turn "Name plates" off in `/fsconfig` (Addon tabs, Shaman, Totem presets) and the plates go.
9. Preset 2 and Call of the Ancestors (level 30): with "Also on Call of the Ancestors" on, Preset 2's totems are also written into the Call of the Ancestors set, out of combat only. Casting that spell should drop them. Turning the setting off leaves the set as it is. Report with `/fsbug` if your normal Call of the Elements set changed.
10. `/fsconfig` has an on/off switch for Preset 1 and for Preset 2 (off hides the cell), each with a ? tip.
11. Migration: a character whose saved presets came from the earlier build (a dial with up to four presets) is moved once. The active preset becomes Preset 1, a second different preset becomes Preset 2, and the rest are kept aside, not deleted. Colours start cyan and pink. Check that your old presets are where you expect after the first login on this build.
12. Hover a cell: the tooltip explains the click and Shift click. Quick Keybind (Esc > Options > Keybindings, Forever STUwave) binds both cells; a bound key with Shift opens the editor and drops no totem.

## Shaman: imbue and shield tab

Use a Shaman who knows Rockbiter Weapon and, from level 8, Lightning Shield. This build adds new files and key bindings, so do a FULL client restart, not /reload. A second tab sits on the Console's top edge, to the right of the totem tab: two square tiles, IMBUE on the left and SHIELD on the right. Each tile wears the icon of the spell it casts. It follows the Console (`/fsconsole off` and `on`) and does not need a target. The old chips beside the target cast bar are gone.

1. With no imbue on your weapon the left tile shows the imbue icon dimmed and desaturated, with a red IMBUE word on a dark band across it. With no Lightning Shield the right tile does the same with SHIELD. Below level 8 the right tile is a dotted, dimmed mold with the level it opens at. A Shaman who knows no imbue yet sees no left tile.
2. Cast Rockbiter Weapon on your weapon (no target needed). The tile shows the Rockbiter icon in full colour with the minutes left, for example 59m, under a quiet gold underline. Switching to another imbue changes the icon to that spell.
3. Cast Lightning Shield. The right tile shows its icon with the number of orbs left. Get hit: the number goes down, and the tile goes red when the last orb is gone.
4. Under five minutes left on the imbue (or the shield), the underline and the time turn pink. Under one minute the time counts in seconds. Let it run out: the tile goes dim and red again.
5. Not yet checked in game: the combat state. The weapon imbue tile may not show it yet (the client keeps the imbue slot's shown state secret, so the tile may never trust it); the Lightning Shield half is expected to work. In combat the game itself draws your Lightning Shield and weapon enchant on the tab, so an expired shield or imbue still shows red until you recast. The "Buff tab combat state" switch in `/fsconfig` (Addon tabs, Shaman, Shaman buff tab) turns that off; off shows the last known state instead. Without it the shield count shows a "~" and a dashed underline (an estimate). A "?" on a dimmed tile means there is nothing to go on yet. Cast an imbue or the shield in the middle of a fight: the tile updates. Swapping a weapon in combat shows "?" until the fight ends.
6. Dual wield (two weapons): with imbues on both, the tile shows the one with less time left. With an imbue on only one weapon while the other hand holds a weapon, the tile shows the missing look until both are imbued. A shield or an empty off hand never triggers it.
7. With a Water Shield up instead of Lightning Shield, the right tile shows the Water Shield icon quietly (it does not nag).
8. Hover a tile: the border turns cyan and the tooltip names the spell, the time left and what a click does. Click the IMBUE tile: it casts the imbue it shows (the best one you know when none is up). Click the SHIELD tile: it casts Lightning Shield. Try the clicks in combat too. If a tile stops responding in combat, or a click does nothing, report it with `/fsbug`.
9. Quick Keybind (Esc > Options > Keybindings, Forever STUwave) binds both tiles; a bound key shows on the tile.
10. `/fsconsole off`: the tab sits right next to the totem tab. `/fsconsole on` returns both to the Console's top edge, with the Console line running unbroken between them. Clear your target (Escape): both tiles stay. Type `/reload` out of combat: the tiles come back with the right time. Report with `/fsbug` if a tile is wrong, and say what was on your weapon.
11. Other classes see no tab.

## Priest: the right side of the class module (Spirit Tap and Inner Fire)

Not yet checked in game. Mocked checks cover the layers, the setting, the proof and the combat rules; nothing here has been seen on the client. Design: the design mockup "Priest right slot" (2026-11-10), variant A. This build adds a texture (`priest_medallion.tga`) and a file in the `.toc`, so do a FULL client restart, not /reload. Use a Priest with a target selected (the class module only shows then), ideally one with the Spirit Tap talent and Inner Fire learned.

1. `/fsconfig`, Class modules page, Priest tab: "Show" with Auto, Spirit Tap and Inner Fire, Prayer of Mending and Nothing (one line under it says what the pick does), and "Pulse Inner Fire when it is missing". Auto is the default. Alone in the world with Auto, the right side of the module is two round medallions: Spirit Tap above (a plain skull in spirit green) and Inner Fire below (a flame shield in gold). Pick Prayer of Mending: the beads, heart and party strip come back, with L40 before you have learned it. Pick Nothing: nothing on the right. Changing it out of combat applies at once; changing it in combat applies when the fight ends.
2. Auto in a group: join a raid group, or enter a dungeon, with Prayer of Mending learned: the right side switches to Prayer of Mending. Without Prayer of Mending (a leveling Priest) it stays on the medallions. It never swaps in the middle of a fight; the change lands when combat ends.
3. Locked looks: before you learn Inner Fire (level 12) its medallion is a dotted rim and a dotted flame shield with L12 beside it. Without the Spirit Tap talent the Spirit Tap medallion is the same dotted look with no label.
4. Calm and the reminder: with Spirit Tap not active the skull medallion is a faint ghost with a dim skull. With Inner Fire not on you the flame shield medallion breathes amber (dashes, glyph and halo). Turn the reminder off and it goes calm and dim. Cast Inner Fire: the medallion lights in gold with its charge count to the right (it counts down as you are hit, in and out of combat). Report it if the amber stays on while Inner Fire is up, or the count never shows.
5. Spirit Tap: kill a mob that gives experience. The skull lights in spirit green with a breathing glow ring and the time left to its right (15 s counting down). After the fight, an amber ring breathes round it while the window is still open ("pull now"). Kill a grey mob: no buff, no ring. The ring never shows in combat.
6. In combat the lit looks stay as they were: no flash on a kill, the numbers still count. The numbers are the game's own text. Report anything that looks stale or wrong in combat.
7. Not yet checked in game (the engine route): that the lit cover and the numbers appear at all, sit exactly on the medallion, and disappear when the buff ends. `/reload` out of combat after a few minutes of play, then send the line `ForeverSTUwaveDB.gunsightPriestRight.line` (it names, for each medallion, whether it is armed and live, its alpha, failures, and each slot's shown flag, size and cover). Until a medallion is live the module draws a plain look without the number (the lit look when a plain read says the buff is up, the amber nudge when Inner Fire is absent, calm otherwise, and calm in combat).
8. Not drawn that the mockup has: the white flash on a kill, the glow ring in the Inner Fire reminder, and the optional drain ring and low Inner Fire look.

## Mana regen module

Use any class that uses mana (Priest, Mage, Warlock, Paladin, Shaman, Druid, Hunter). A Druid sees the tab in mana forms only. A full client restart is needed the first time. The module is a tab on the Console, seated after the class's own tab (in its place when the class has none). It is always there, needs no target, and has no click and no keybind. It is an estimate from your own casts, which its tooltips say.

1. At rest the tab is dim: a row of LED cells, a gauge of ten segments under it, and a rate line at the bottom (mana per second with a coloured bar and a small percent chip).
2. Spend mana (cast anything that costs mana). The cells count down from 5.0 in tenths behind a tilde, the gauge is amber and loses one segment every half second, and the tab flashes briefly at the cast. Hover the cells: the tooltip says regen is suspended.
3. At 0.0 the digits turn cyan, a bright band sweeps across, the cells flip to the word REGEN, the rim flashes once, and a few seconds later the tab fades back to its dim look. A new cast during the countdown restarts it.
4. The rate line: out of combat it shows your full mana per second. While the countdown runs it shows the casting rate. The chip shows the percent of the full rate that casting keeps (a talent such as Meditation); a hollow 0% means none, "--" means no reading. A dashed bar means the numbers on show were kept from before the fight.
5. Channelled spells are unverified: a channel that costs mana should hold the countdown at 5.0 until it ends, then run it down. A free cast from a proc (such as Clearcasting) can leave the countdown longer than the real window. Report anything else that looks wrong with `/fsbug`.
6. `/fsconfig` (Addon tabs, Mana regen): Mana regen module (off hides it), Regen pulse, Regen sound (off by default), Animate the tab (master), and one switch each for Cast flash, LED digit motion, Whole second pulse, Gauge flicker, Regen sweep, Regen tick pulse, Idle glow, and Kept and unreadable stutter. Each has a ? tip. Motion off keeps the tab still; only colours and numbers change.
7. Hide the interface (Alt+Z): nothing on the tab animates. Warriors and Rogues see no tab.
8. Druid: shift to cat form and the tab hides; shift back to caster form and it returns. Bear form hides it too.

## Icon style: Micro menu icons and Spell icons

The micro menu and the class tabs use the game's own icons, restyled while the game runs. No game art ships with the addon. `/fsconfig` has two switches, each Stock or Gradient: Micro menu on the Action bars page and Icon style (the class tab spell icons) on the Addon tabs page. A change repaints at once, with no reload.

1. Micro menu icons (default Stock): Stock shows the game's own icons in their own colours, upright, filling the whole slanted key with no gap at the two slanted sides and no cut corner. Gradient draws them in the STUwave colours. Character and Legacy have our own artwork and look the same in both.
2. Spell icons (default Gradient; the row appears once a class tab has drawn a spell icon): covers the Shaman buff tab and totem tab, Paladin seals and auras, and Warrior stances. Switch to Stock and the tiles show the game's own icons; Gradient restyles them.
3. Try both dropdowns in combat. The tiles must not show blank, and nothing should error. Report with `/fsbug` if an icon turns blank or the wrong shape.

## Bags, action bars and stances

1. Bag bar: hover a bag in the bag bar and its slots in the open bags highlight. The backpack slot has our own backpack icon.
2. Bag bar with no controller: the gamepad bag bar is hidden and does not cover Clean Up. It also hides in combat.
3. Bag slots: a slot holding an item has its icon cut along the ring at the top-left and bottom-right corners, with no grey square corner past the ring. An empty slot shows only the plate and the ring. Check the combined bags, a separate bag and the bank, and move an item out and back in.
4. Bag slot rings: a slot holding an item has its ring coloured by quality: grey for Poor, the usual violet for Common, then green, blue, a deep royal purple for Epic (clearly different from the violet), and orange and up. An empty slot keeps the violet ring. Check the combined bags, a separate bag and the bank, in combat too, and move an item out and back in.
5. Main bar: change stance or form, enter stealth, and mount a vehicle or enter a quest override bar, in combat too. The main bar follows and clicks on it work.
6. Stance bar: click the active form to cancel it (leave Druid form, drop stealth), like the stock bar.
7. Cooldown fill: cast a spell with a cooldown longer than the global cooldown. Its key turns violet over a dark
   tint, covering the whole key, with a bright line along the bottom edge of the violet. The edge rises as the
   cooldown runs and the violet is gone, with no line left at the top of the key, the moment the spell is ready.
   The global cooldown keeps the dark clock sweep and gives no violet to the other keys. Check it in combat
   too, on the Paladin seal and aura keys, the stance keys and the pet bar. Report with `/fsbug` if a key
   stays violet, never turns violet, or every key turns violet after each cast.

## Backgrounds and empty slots: /fsconfig, Look, Backgrounds

1. Open the page. All backgrounds reads 100%. With nothing touched, every plate looks exactly as it did before: the Console, the bars, chat, unit frames, the tracker, the bags.
2. Set All backgrounds to 50%. The dark fills go see-through everywhere at once (Console plate and tabs, the plate behind each bar and button, chat body and tabs, unit, party and raid frames, pet, data bar and XP bar, bag windows, tooltips and menus, nameplates). Borders, the glow, icons, text and the health, power and cast bars keep their full strength. Set it to 0%: the fills are gone and only the lines and text remain, still readable. Back to 100% restores the look.
3. This window and the layout editor stay solid at every value, so you can still read them at 0%.
4. Each part: open Each part, turn a part's own value on and set it to 20%. Only that part follows it; the rest follow All backgrounds. Turn its switch off and it follows All backgrounds again. Check it live, with the settings window open.
5. A frame's own Background opacity (Frames pages, Chat, Quest tracker) still works and multiplies with this page: a frame at 80% under All backgrounds 50% draws at 40%. Check one unit frame and the chat window.
6. Reload UI and relog: the values stay, and a profile switch brings the other profile's values with it.
7. Empty slots: with Empty slot opacity at its default 30%, every action button with no action draws faint (frame and fill together) and every filled button stays solid, on all bars. Drag a spell off a button: it fades to the empty look at once. Drag one onto an empty button: it turns solid at once. While a spell is on the cursor every slot shows solid; drop it or put it back and the empty ones fade again. Open the layout editor: every slot shows solid; close it and they fade.
8. Move Empty slot opacity to 0% and to 100%: the empty buttons vanish and then match the filled ones. In combat the buttons stay clickable and nothing flickers or hides when the page changes (shapeshift, stealth, a vehicle bar): the empty look follows the new page's actions.
9. A bar set to Hide empty slots (Action bars page) still draws nothing for its empty slots whatever this slider says, and a bar with the Borderless look shows no plate behind its buttons at any value.

## Layouts: /fsconfig, Look, Layouts

Not checked in the game yet. Every seat below was chosen on a mockup, so look at each one and move what is off in the layout editor.

1. Open the page, next to Backgrounds. Six layouts are listed: STUwave, Healer, Compact, Wings, Classic, Floating tabs. Hover the `?` of each: one plain line, no dashes. The page does not say Reload UI anywhere except to say none is needed.
2. STUwave on a fresh profile: click Apply and confirm. Nothing on screen moves (the Console, bars, tabs, chat and every frame stay as they were).
3. Healer: Apply and confirm. The raid grid sits under your character (Gunsight middle), bar 1 along the bottom, the other bars are one button wide columns on the screen edges (mouseover), the chat is shorter, there are no quick keys and no class tabs, and the mana regen box stands on its own right of bar 1. The columns clear the chat on the left and the quest tracker on the right. Join a raid (or use the raid sample in the layout editor) and check the grid.
4. Compact: one low borderless row, bars 2 and 3 fade in on mouseover or in combat, short chat, no class tabs.
5. Wings: two plated blocks either side of your character, below the Gunsight rails (no block on a rail), the class tab as a mini strip above the left block, short chat, no mana regen box. Shift into a stance (warrior) or check the stance bar: it clears the left block.
6. Classic: flat stacked rows, no class tabs, slightly shorter chat.
7. Floating tabs: no Console plate, flat rows, each class tab floats framed above the bars (totem tab, imbue and shield tab, mana regen box 16 units apart). Drag each in the layout editor.
8. Apply a second layout over the first: nothing of the first is left behind (a tab that was hidden is back, the chat height is the new one). A frame you moved by hand that no layout names stays where you put it.
9. Apply in combat: the page says "<name> applies when combat ends." and nothing changes until combat ends; then the layout lands by itself, with one chat line, and the note reads as before. Applying a second layout while one waits replaces the waiting one.
10. Reload UI and relog: the layout stays. Move a piece in the layout editor afterwards: it stays moved. Party, boss and pet frames are never switched off by a layout; they are only reseated.
11. Share: EXPORT with Layout chosen carries frame places only; import it on another profile and the frames land at the same places but the bars and class tabs do not follow (choose All for those). The Open layout editor button opens the editor.
12. Apply STUwave after any other layout: the Console, bars, class tabs and chat return to the look from before the page existed.

## Layout editor: /fsedit

Out of combat only. Close Blizzard Edit Mode first.

1. Type `/fsedit`. A cyan box with a name appears over each movable piece. The box's outline sits just outside the piece, with a small clear gap, so it never lies on the piece's own border (check the party frames, the player frame and the chat for a doubled border; report any). The Raid handles' labels ("Raid 25") sit above the box, off the grid's names.
2. Drag a box. On release the piece moves there and snaps to the grid.
3. Click a box, then press the arrow keys: 1 unit per press, Shift+arrow moves one grid step. (Keys that are not arrows or Esc should still reach the game; report it if movement keys stop working.)
4. Right-click a box: a menu opens at the cursor with the piece's name, Settings, Set position and Reset position. Reset position sends that piece back to its default seat. Esc or a click elsewhere closes the menu.
5. A small EDIT MODE panel with a DONE button sits top-centre while editing; grid step chips, a Show grid switch and a ? icon sit in it, with a RAID row of size chips under it (5 10 15 20 25 40). Each chip is one clean ring: the current size has a cyan ring, a cyan tint and a cyan label, the others a violet ring (check for a double border or an offset second ring; report any). DONE or Esc leaves; positions are already saved as you drop. Starting a fight leaves too and drops a drag in progress.
   The DONE bar can cover a box seated under it (buffs, minimap): a box is selected only by clicking it, so click its visible part, then use the arrow keys.
6. Check the minimap moves with its addon tray, the chat keeps its minimised and maximised states, and the pet panel (floating, not on the Console) follows the box.
7. `/reload`: every position holds. `/fsedit reset all`, then `/fsedit reset all confirm` puts everything back.
8. The Layout page of `/fsconfig` has the same controls: EDIT LAYOUT, snap on/off, Show grid, grid size 4/8/16/32, and Reset all positions, plus a Raid frames section (a preview size and MOVE RAID FRAMES; see Raid frames below). The Raid layout size is also on the Raid frames page, Style tab.
9. EDIT LAYOUT closes the settings window; DONE or Esc reopens it on the Layout page. Leaving after `/fsedit`, by a fight, or by Blizzard Edit Mode does not open it.
10. Grid: `/fsedit` shows cyan grid lines with a pink cross on the screen centre. Pick the player frame and the grid shifts to that piece's own corner lattice (the places it snaps to). Lines are one crisp pixel wide at your UI scale, and a step of 4 (about 1000 lines on a big screen) costs no frames.
11. Top panel: the chips 4, 8, 16 and 32 redraw the grid at once, the Show grid switch hides and shows the lines, and turning Snap to grid off on the Layout page hides the grid.
12. Drag a piece: it lands on a line, and the numbers in the position panel follow the drag.
13. Exact position: pick a piece and click into its X box, type a number and press Enter, and the piece moves exactly there. Esc puts the number back, Tab goes to the Y box. After Enter and Esc the keyboard returns to the game (the arrows nudge again and movement keys work), and Esc in a box does not leave edit mode.
14. The px and grid chips change the unit: 3 grid at step 8 is 24 px. Type `abc`: the box flashes pink and nothing moves. Type a huge number: the piece stops at the screen edge.
15. Right click a piece: the menu opens at the cursor. Settings opens `/fsconfig` on that piece's page with the row outlined, the window above the handles and edit mode still on; close the window and the handles are clickable again. Set position puts the cursor in the X box. Reset position sends the piece home. Esc closes the menu first.
16. The objectives tracker, a raid handle and the floating pet: right click and typed position on each (the tracker writes Blizzard's Edit Mode layout).
17. Chat corner: the chat handle has a small cyan corner. Drag it: the chat's top left stays and its size follows, and the Chat page's Width and Height sliders show the new size. Move a slider and the handle follows.
18. Look: the top panel, the menu and the position panel. Say what differs from what you expected.

## Durability knight: /fsconfig, Window skins, Alerts

Needs worn gear and Window skins on. Not yet checked in the game client; the mocked harness only proves the logic.

1. With every piece above 50%, no knight shows and the stock armor doll stays hidden.
2. Wear a piece down under 50% (or look after a fight in a dungeon): the knight and its percent chip appear left of the minimap tray, under the buffs and above the tracker. The worn piece is amber, the rest a dim violet. The chip reads the worst piece's percent (49% at 49.6, never 50%).
3. Under 20% the piece turns pink and cracks spread, the knight flickers; at 0 (broken) the whole piece cracks, the knight glows and flickers. Repair: the knight goes away and the stock doll does not return.
4. Cloak wear shows on the chest, wrists on the hands, a ranged weapon on the off hand.
5. Hover the knight: the game's own armor repair tooltip shows, with the broken wording when a piece is at 0 and the breaking soon wording otherwise. Report the exact text.
6. `/fsconfig`, Window skins, Alerts, Durability section: turn "Flicker and glow" off and the knight holds steady; turn "Percent chip" off and the chip goes; turn the knight off and the stock doll returns when something is worn. Turn it on again and the stock doll goes quiet again.
7. `/fsedit`: a "Durability knight" box appears with a worn sample knight under it even with sound gear. Drag it, set a position, right click and Reset position. DONE returns the real state (nothing with sound gear). Right click, Settings opens the Alerts tab with the Durability row outlined.
8. In combat: wear changes still update the knight. Report any stock doll flicker, a gap left in the column of frames right of the screen where the doll sat, or a taint error naming STUwave.
9. Window skins off: no knight, and the stock doll behaves as the game has it.
10. Switch themes: the knight's amber, pink and violet follow the theme palette. Say what differs from what you expected (this is a first pass at the plate's size).

## Moving the tooltip

Out of combat for the editing; the tooltip itself follows in combat too.

1. Type `/fsedit` and drag the Tooltip box (bottom right, above the control deck) somewhere else, then DONE.
2. Hover a unit, an item and an action button: the tooltip shows there, growing up and left from the box's bottom right corner.
3. Open `/fsconfig` and hover a `?` icon: its tooltip still shows beside its icon, not at the Tooltip box.
4. `/reload`: the Tooltip box and the tooltip stay where you put them.
5. In `/fsedit`, right click the Tooltip box and pick Reset position (or run `/fsedit reset all`, then `/fsedit reset all confirm`): the tooltip returns to the bottom right.

## Settings window: /fsconfig

Safe in combat. Esc, the X, or `/fsconfig` again closes it; with a menu or confirm box open, Esc closes only that. `/fsconfig profiles` opens a page directly.

1. Unit Frames, Frames tab: turn "Show player frame" off. The player frame goes invisible and click-through at once (in combat it waits until combat ends). Turn it on again, then do the same for the target frame, the focus frame and the boss frames.
2. Gunsight HUD: switch "Your cast bar" off, then on. The piece fades with the console key light following. Check each piece the same way: Your cast bar, Target cast bar, Target side areas, Soul shards, Proc posts, Buff reminders, and under Player side Next cast. The party frames are not a Gunsight piece; they have their own section below. `/fsgun piece shard off` must flip the same switch while the window is open.
3. Gunsight HUD master switch (not yet checked in game; mocked checks only): turn it off with a spell cast in progress. The whole Gunsight HUD disappears at once and the standard player and target cast bars (the pair below the character) take over, showing that cast. A "Reload to restore the classic HUD" line with a Reload button appears on the row; the classic combat HUD itself only returns after `/reload`. The Console's key tab on the right half of the top edge keeps one key, Party Frame: the HUD keys go with the HUD and the tab shrinks to that one key at the right end of the top edge, as tall as before. The party frames themselves do not change. In combat the HUD keys hide at once and the tab shrinks when combat ends. Turn it on: the HUD and its cast bars return and the standard pair goes quiet, and the tab grows back to the size it had, with its keys and the party key last. Never two player cast bars, never none. Repeat the toggle several times, and once during combat: in combat the HUD fades by alpha and the final hide lands when combat ends. Log in with the master switch off and turn it on: the row asks for a `/reload` to build the HUD, and until then the tab stays the one party key. `/fsedit` lists "Player cast bar" and "Target cast bar" handles only while the Gunsight is off. With the HUD off, the standard pair rides above the Console and the tabs standing on its top line: on a Shaman (totem, buff, Imbue / Shield and Mana regen tabs) cast a spell and the lower edge of the pair, the name tab under the player bar included, clears the tallest tab with a small gap, and the same on a Priest, where only the short party key tab stands, at the far right and not under the pair on its usual seat, so the pair does not lift for it (report it if it does). Switch the HUD on and off, change the shown keys, or learn a tab-bearing spell and cast again: the pair follows the new height (at once if it is on screen, otherwise from the next cast). A pair you moved in `/fsedit` stays where you put it. Casting at yourself (your own target) shows the target bar repeating that cast, as the stock target bar does; that is not a second player bar.
4. Profiles: type a name under "New profile". It is created and switched to. Switch between profiles with "Profile in use": every switch in the other pages and every Gunsight piece follows. "This character" shows your name and realm.
5. Rename and Delete: Rename is off on Default. Delete lists only profiles that are neither Default nor the active one, and asks before deleting. "Copy from..." and "Reset profile" also ask first.
6. Hover each small ? icon: the explanation shows in the addon's tooltip. No settings text mentions the word "tape".
7. After `/reload`, the profile and every switch you set are still in place.
8. Action bars page: turn "Background grid" off. The perspective grid at the bottom of the screen disappears at once, in or out of combat, and the action bars stay. Turn it on and it returns. Switch to a profile with the opposite setting and it follows. With `/fsbars blizz` it stays hidden whatever the switch says; `/fsbars fs` brings it back only if the switch is on.

## Config rebuild client checks

Not yet checked in game. The rebuilt `/fsconfig`, the pages it gained and the modules built with it were tested against mocked frames only, so every line below is a check for the real client. Run them in one sitting, top to bottom. The groups follow the window: the window itself, then each page in the order of the left column (Frames, Screen, Panels, General), then the in combat group frames check, the class tabs and the diagnostic runs. When something is off, note the group and the number, and run `/fsbug` right then if a line about an error printed. The looks (sizes, colours, spacing, glows) are judged by eye, so say what differs and not only pass or fail.

Setup: a group of two or more (a raid for the Raid frames lines), a Priest or another class that can remove a debuff, a Hunter with a pet, a Warlock with a demon, a Shaman, and a Druid, a Mage, a Rogue and a Warrior if you have them. Run each class line on that class only. Start from a `/reload` with the settings window closed. A few weak mobs or a dummy give you combat. Do a FULL client restart once first, not only `/reload`: this build adds files.

### 1. The window

1. Open `/fsconfig`. It opens at 960 by 640. The left column has four groups (Frames, Screen, Panels, General), pages have tabs across the top, a section header folds and unfolds its rows, and long sections run in two columns.
2. Drag the corner grip: the window stops at 780 by 560 and at 1600 by 1000. Close it, `/reload`, open it: same size and place. Shrink the game window, `/reload`: the window is still on screen.
3. Drag the window by its title strip, close, reopen, `/reload`: it comes back where you left it.
4. Change two settings on one page. A pink dot shows on each changed row, on its section, on its tab and on the page's row on the left, and a small reset arrow sits on each changed row. Hover a changed row's ? tip: it reads "Changed. Default: ..." with the default. Click one reset arrow: that row goes back and its dots clear.
5. Click a slider's number and type a value. Enter or Tab sets it, Esc puts it back, the up and down arrows step it and Shift with them steps by ten. Then click the world and check that movement keys work at once.
6. Addon tabs, Mana regen (a mana class): turn "Mana regen module" off. The rows under it dim, and their ? tips start with "Requires Mana regen module to be on."
7. Search. Click the box at the top (cyan edge, a `>` mark, "search settings"). Type `cast bar`, `totem`, `threat` and `mana regen` in turn and press Enter on each: the page and tab open, a folded section unfolds, and the row sits near the top with a cyan outline that fades in and stays until your next click. Esc once clears the text, twice leaves the box; a click elsewhere puts the list away.
8. Type one letter, click "changed only", clear the text: every row you changed, on every page, is listed. Search a setting that is off because another is: its row is dimmed with a badge and the footer says why. The first click in the box after a login must not make the window flicker or jump.
9. Footer. Flip a setting that needs a reload (Gunsight HUD master switch, or Show raid frames). RELOAD UI gets a pink count and a glow; hover it for the list; one click reloads (out of combat only: in combat the click prints a line and never reloads). Close the window with a change waiting: one chat line says so, and nothing else prints.
10. Change two settings on one page: RESET PAGE shows 2. Click it: a dialog asks. Enter and Esc keep your settings, RESET 2 puts them back. Other pages keep their changes.
11. Hover flash. Point at a setting row: after a moment the frame it changes is outlined on screen (cyan, with corner brackets), pulses twice, then holds; move off and it goes. Try Addon tabs, Mana regen, Regen pulse (the mana regen tab); "Show target frame" with no target (nothing draws and the ? says "Not on screen right now."); a Gunsight HUD piece; a Nameplates row with a target selected (the plate of your target outlines). Drag a size slider and the outline follows the frame. Do it once in combat: it still draws. Profiles, Window: turn "Flash frames on hover" off and hover again: nothing.
12. Fold arrows: a folded section shows a small violet right triangle, cyan under the mouse, inside the left margin and not cut off; an open section shows none until you point at its header. Dropdowns show a cyan down triangle, dimmed when the control is off. Look at your usual UI scale and one other.
13. Look: the window, the search box and its list, the footer buttons at rest, hover, pressed and disabled, the dots, the typed value box and the outline. Say what differs.

### 2. Frames: Unit Frames

1. Frames tab: turn Show player frame, Show target frame, Show focus frame and Show boss frames off in turn. The frame goes invisible and click-through at once (in combat it waits until combat ends) and returns when the switch is on.
2. Style tab: the preview shows the frame picked in its header (Player, Target, Focus, Boss), drawn by the real frame code. Pointing at a row turns that feature on in the preview for a moment. With every row at its default the real frames look exactly as before.
3. Bar style, Look: try each look (cut, laser, flat, LED, slant, chevron and the game's own) on the player frame. The tiled ones (LED, slant, chevron) must fill correctly from empty to full at a few heights, and the colours must stay right when you switch looks back and forth.
4. Height, Text, Text size, Text position and Text offset on the health and power bars change the real frame at once, in combat too.
5. Extras: Elite and rare mark (target a rare or an elite), Target of target, Combat icon, Portrait, Cast bar on the frame (target something casting: the spell name and time show; note if other units' casts show only the bar), PvP flag, Group leader crown (in a group).
6. Aggro, in a group with a mob on someone: Aggro status draws the ring (pink when a mob is on them, amber one step behind) and Aggro % the share. Say if the numbers stay blank in combat.

### 3. Frames: Party frames (in a party)

1. Frames tab: Show party frames follows the Console key and `/fsparty` both ways.
2. Style tab, sizes: Width 240 with a pet out (the pet slot and the dashes of a downed member follow); Height; health and power Height at a few values (the row and pet slot grow with them and the rows below move down; power Height 0 hides the power bar and the halo still hugs the health bar). A taller bar changed in combat may overhang the next row until combat ends.
3. Text: for health and for power try None, Percent, Number and Num + %, then Text size, Text position (left, centre, right) and Text offset. Background opacity at 0 and 100.
4. A healer who touched nothing still sees the percent. Pick Missing on Roles, Healer, Health text: the missing amount (a style like "-880") shows on a damaged member, gone at full health, with "Dead" still shown on a downed member. Roles, Healer, Health text and Style, Text change it; setting the Style Text greys the Roles row with its reason.
5. Markers: My heal over time (a square in the corner after your heal over time lands, held through a fight), Debuff border, Debuff markers (Ones I can remove or All, Magic, Curse, Poison, Disease) and Missing buff markers, with Marker size and Corner. Look at the markers over the health text.
6. Cleanse and missing buffs: Alert icons, Side, Icon size, Most icons per row, Debuffs you can cleanse and one switch per buff of your class. Try the right side and 32 px.
7. Aggro: off for a party that never touched it (no ring in a fight, as today). Turn Aggro status on: the ring and the share, as in Unit Frames 6.
8. Compare the preview with a real row.

### 4. Frames: Raid frames (in a raid)

1. Frames tab: Show raid frames. Off, the grid hides and the party frames return at once; a line offers a Reload UI to give the game's own raid frames back.
2. Style tab: the Raid layout picker in the preview header (5, 10, 15, 20, 25, 40) changes the preview and the layout editor's preview together. Layout section: Scale, Arrange (Group columns or Grid), Frames per row and Sort by (Group, Role, Class, Name) with a real roster.
3. Text format (Percent, Number) in a real raid, health and power Height, tiles at 11 or more members, Background opacity at 0 and 100, and Look on a raid of 10 or fewer (note whether a tiled look draws correctly on the small boxes).
4. Markers, Debuff border and the aggro ring and share, as in Party frames 5 and 7.
5. A member joining or leaving in combat changes the grid only when the fight ends.

### 5. Party and raid frames in combat

Debuffs you can remove, your heal over time and the debuff border show during a fight, drawn by the game itself. There are three modes. `engine` is the default and needs nothing typed. For `borrow`, type `/run ForeverSTUwaveDB.groupAuras={mode="borrow"}` then `/reload`. Back: `/run ForeverSTUwaveDB.groupAuras={mode="engine"}` then `/reload`. Off: `mode="off"`. Run the test once per mode, with a group (a party for the party half, a raid for the raid half), you a Priest (Magic and Disease) or any class that can dispel, and your own heal over time known. In the Party Style tab turn on My heal over time and Alert icons, in the Raid Style tab Debuff border and Debuff markers (Ones I can remove). For borrow in a party, the game's Edit Mode "Use Raid-Style Party Frames" must be on.

1. Out of combat: cast your heal over time on a member and have a cleansable debuff on someone. The display is the one you know (halo, tray icon, square), nothing doubled, and the game's own frames are invisible and unclickable.
2. Pull. Within a moment of a debuff landing in combat, `engine`: the party row shows the coloured outline round its bars and the debuff icon in the tray (a ring in the type colour); the raid cell shows the coloured edge and the type square. `borrow`: the debuff icon shows at the tray spot (party) or the cell's bottom edge (raid) and your heal over time as a small icon in the marker corner; the halo and edge stay the ones held from before the fight. Cleanse it and it clears. Cast your heal over time in combat: it shows and drops when it ends.
3. A missing buff tile still shows in combat next to, not over, the debuff icons.
4. Kill a member in combat: their pieces vanish. End the fight: the combat pieces go and the normal display returns with the real state. In `borrow` check that no icon is left floating where the game anchors it.
5. No Lua error. A member joining mid fight gets their pieces when the fight ends. Turning the switches (heal over time squares, Debuff border, tray) on and off in combat takes the pieces in and out.
6. Chat lines such as "aura container could not be built" or "no compact frame carries the aura icons" name the part that fell back. If the edge or squares never show but the tray does (`engine`), say which. If `engine` shows nothing for the party but `borrow` does, leave `borrow` set. Fast kill switch: `mode="off"` and `/reload`.

### 6. Frames: Pet bar

1. Hunter with a pet: Pet bar, Hunter tab, Happiness dot on: a dot between the name and LV, its colour following the pet's mood (it is off by default, and hidden for demons). Cast bar, Show Auto: the plate goes for a hunter pet and the health and mana widen (Wider) or leave the gap (Leave the gap).
2. Warlock with a demon: Show Auto keeps the plate; cast Firebolt and see the cast on the bar; the power rail is blue.
3. Float the bar (no Console drawn): Width, Health height and Power height change the panel at once. With the Console drawn those rows are greyed with their reason.
4. Rail heights and text sizes change live; in combat the rails change and the panel follows after combat. Background opacity moves the panel fill, floating and docked. The kind picker in the preview header switches Hunter pet and Warlock demon.

### 7. Frames: Nameplates

1. Every tab (Size, Text, Parts, Friendly) shows a preview of four plates. Drag Plate width and the bar heights and the plates follow; point at a row and the part it changes pulses.
2. In the game with plates up: width and heights change at once with no reload; power height 0 shrinks the plate and cast bar height 0 never shows the cast bar; Name size and Level move the name and the raid marker.
3. Health text None, Percent, Number and Num + % on enemies in combat (the numbers are shortened).
4. Friendly plates: Smaller on a friendly NPC and a duel opponent, Off, then back to Same as enemy.
5. Parts: STUwave nameplates, Quest marker, Auras row, Raid marker, combo points and Target mark each switch their part. Look at the aura icons over a long name.

### 8. Screen: Action bars, Addon tabs and Class modules

1. Action bars page: Background grid hides and shows the grid, and Micro menu (Stock or Gradient) repaints the micro menu at once.
2. Addon tabs page: the strip of nine classes opens on your own class. Mana regen, Ammo tab and Icon style (Stock or Gradient for the class tab spell icons) are above it; the class sections follow the strip. Pick other classes: their sections show, and classes with nothing yet show a short note.
3. Class modules, General tab, Module plate: turn Background off (the fill goes, the cyan ring and glow stay), then Border off (the plate goes), then back on one at a time, changing Opacity in between. The defaults look exactly like before.
4. Alert scale at 150, 50 and 200 with a Warrior Overpower or Revenge alert (or a Druid Clearcasting proc): the alert grows and shrinks about its own middle without moving. In `/fsedit` the preview at 200 reaches past its handle.
5. Priest tab: pick each of the four choices; the note under Show changes; the Pulse row hides for Prayer of Mending and Nothing. The four buttons fit at the minimum window width. Hunter tab: Low ammo warning at 0, 60 and 400 with the ammo tab and the quiver. Warlock tab: the four cue switches. Warrior tab: the master and its three sub rows.
6. Gunsight HUD page, Pieces and Target side tabs: every piece switch, the two area dropdowns and Target box tags work as in "Gunsight target side" and "Box tags" below.

### 9. Panels: Chat, Minimap, Bags, Quest tracker, Data bar, Window skins

1. Chat: Width 800 and Height 450 move the window at once and hold after `/reload`. Background opacity 40 lightens only the dark fill (text, tabs and the border stay solid); back at 85 it looks as before.
2. Chat line tint: guild, party and whisper lines are still tinted green, cyan and pink. Strength 30 and 4 are clearly stronger and fainter. Raid on (amber) bands a raid or raid warning line. Each colour changes its band at once.
3. Minimap: Width 300 with Height 200, then 400 by 200: say whether the map stretches or crops, and whether the key row, coordinates and tray stay put. Scale 75 and 150: keys, coordinates tag and tray grow with the map and its centre stays put (look at the right screen edge at 150). The quest timer under it follows the scale.
4. Bags: the page has one switch, Right click opens only that bag, on by default with a ? tip. Needs a quiver, an ammo pouch or a soul bag on the bag bar. Right click that bag's slot: only a window of its own opens (not the combined bag window), above the slot and titled with the bag's name, and the bar's open mark lights. Right click again closes it. The left click still does what it did. A normal bag shows no extra tooltip line and its right click is the stock click. Right click an item or an empty slot in the window: nothing happens and no error (these bags hold items that cannot be used). Left click picks up and drops, drag works, shift click links to chat. In combat: the right click on the slot opens the window when combat ends, and an open window still repaints. Turn combined bags off in the game's options: the right click is then the stock click. Turn the switch off: the stock click, at once.
5. Quest tracker: Opacity 60 fades the text with the panel; Background opacity 40 fades only the panel; Scale 150 and back to 100 keeps the corner in place, in the default seat and after a move in `/fsedit`. Width is greyed with its reason. Height is greyed until the tracker has been moved in `/fsedit`; then Height 600 resizes it at once (out of combat; in combat it applies when combat ends), the game's own Edit Mode layout named "STUwave" shows 600, and it stays after a relog.
6. Data bar: hide FPS and MS, move GOLD first, rename TIME to CLOCK: the bar follows each step with no reload. Type in a title box: the bar renames as you type. Enter, Tab and a click elsewhere keep the title and release the keyboard (movement keys work again); Esc puts back the title the box had when you clicked in. The first row's left arrow and the last row's right arrow are dim and do nothing; the arrows are clean triangles that light on hover and darken on press.
7. Data bar: turn REP and PROF on and click each segment; click DUR, TIME, GOLD and BAGS too. In combat nothing opens and the tooltip says "Opens after combat". Turn every segment off one by one: the last switch dims and its ? says why. Reset page puts switches, titles and order back. MEM and CPU are off by default.
8. Window skins, Windows tab, Panels: Professions panel is the same switch as `/fsprof`.

### 10. General: Roles, Profiles, Modules and Layout

1. Roles, solo then in a group: the pinned Your role bar has Auto, Tank, Healer, Melee and Ranged, Auto shows what it chose in cyan beside the label, and the tab and section tags (YOUR ROLE, and "<ROLE> ONLY" in amber) and the small cyan triangle after the tab of the role in use match it. Switch the bar and everything moves at once.
2. A character who never opened Roles keeps today's plate colours and no target dim (the colour, warn and range switches start off). Tank: turn Aggro colours on; plates are cyan when a mob is on you, amber when it is slipping and pink when it is not on you. Threat text, Aggro %, shows a percent on the plate (or stays hidden if the game withholds it in combat; note which). Lead shows the game's own lead number on a mob that is fighting you and nothing on a mob that is not; note what it reads alone and in a group. Let a mob go to someone else: a pink flash and a sound (each has its own off switch).
3. Healer: a mob turning to you flashes pink with a sound. Melee and Ranged, with their switches turned on: the amber flash as you near the tank's threat (Warn at), and the target's plate health bar dims when you are out of range. The party frames keep working when you switch the role.
4. Profiles, Window: Flash frames on hover. Share: EXPORT opens a box with the string selected; Ctrl+C copies all of it; All, Settings and Layout change the string and the line under it; DONE and Esc close. Your first export starts with `STUW1C` (the game's own encoding) or `STUW1L` (our own): say which.
5. On another character: IMPORT, Ctrl+V. One cyan line says what the string holds, the Save as name is filled in, and IMPORT AS NEW PROFILE lights. Import, then pick the new profile under Profile in use and compare settings and frame positions with the first character. A normal sentence pasted in, or a string with one letter changed, shows one pink reason ("Not a STUwave profile string", "Damaged string") and the button stays off. An import never writes over a profile and never switches to it.
6. A string made with a module off: tick "Also set which modules are on" on import (hover its ?: it names the modules the NEW profile starts with off). The import makes the profile and changes nothing in the profile you are in: the Reload UI count stays as it was. Import the same string once more with the box unticked: that profile has every module on. Switch to the first imported profile under Profile in use: see step 11. Profiles, Modules, ALL ON: with one module off, press it and the module comes back on, in the profile you are in only.
7. Modules. Every module page's row on the left has a power button, pink when on, with the ? mark to its left. Turn Cast bars off: its page is covered by an off card ("Cast bars is off."), the row dims, the Modules row gets a count chip of 1, and the Modules list shows a RELOAD chip on Cast bars. Turn it back on: the chips clear. Turn Cast bars off and use Reload UI: the game's own cast bars show.
8. Modules, one at a time, each turned off, Reload UI, then looked at with it on again afterwards (every module on, the default, must look and behave as before): Cast bars (the game's own player and target cast bars), Buffs and debuffs (the game's rows), Minimap (the round map and its buttons; with the quest tracker on and a timed quest, the timer drawer sits under the game's own map; a STUwave button sits on the map's rim and looks like the other addons' buttons (gold ring, dark disc, the STUwave logo, a glow on hover, the logo steps back a little while pressed): click opens the settings, drag it round the rim and it stays there after a Reload UI, hover shows a short tip, other addons' minimap buttons stay where they were; not yet checked in game), Quest tracker (the game's tracker, and `/fsedit` shows no tracker handle), Bags (the game's bags and bag bar), Window skins (the game's own windows, the tooltip where the game puts it, `/fsprof` unknown), Action bars (the game's bars, stance bar and micro menu; no Console and no tabs, and turning it off turns Addon tabs off with it after one question; the bag bar still shows if Bags is on), Addon tabs (no class tab on the Console; a Shaman keeps the game's totem bar; a Druid or Paladin gets the forms on the stance bar), Gunsight HUD (no HUD and no classic HUD, the standard cast bars show, the party, quests and chat keys are still on the Console, `/fsgun` and `/fshud on` say the module is off, and the Class modules page shows a note on every tab), Pet bar (with a pet out the game's own pet bar shows, the class tabs sit closer to the Console edge, `/fspet` says the module is off; the off card's ? says the game's pet unit frame belongs to Unit Frames). Unit frames, Party frames, Raid frames, Nameplates, Chat and Data bar have switches too: they act only in a build that gates those modules, so if one does nothing but show the off card, note it and move on.
9. Turn two modules off at once (any two of Action bars, Addon tabs, Gunsight HUD and Pet bar), Reload UI, then fight, shapeshift and summon a pet: no error.
10. Layout page (Edit mode): the grid, typed position and right click menu checks are in "Layout editor: /fsedit", items 10 to 18. Run them here.
11. Modules belong to the profile. Not yet checked in game (mocked checks only). Needs two profiles, here called A (in use) and B, and a client that was just restarted.
    1. In A turn Cast bars and Minimap off and Reload UI. Make B with NEW PROFILE: it starts with every module on (check the Modules list in B), and the Modules row of the nav shows no count chip. Switch to B: chat prints ONE line, "2 modules wait for a reload. Use Reload UI in /fsconfig." (the footer's wording), the Reload UI button lights up with a count of 2 and its tooltip lists Cast bars and Minimap, the Modules list shows a RELOAD chip on both, and the nav power buttons of Cast bars and Minimap are pink again at once. Nothing on screen changes yet: the game's own cast bars and minimap are still showing. Reload UI: our cast bars and minimap are back, no chat line, no count.
    2. Switch back to A (the session was built from B): the same single line, count 2, the two power buttons dim. Switch to B and back to A without a reload in between: B prints nothing and the count clears (B is what is built); A prints the line and shows 2 again. Reload UI in A: Cast bars and Minimap are the game's own, count 0.
    3. Turn Nameplates off in A (it applies at once) and leave it on in B. Switch A to B and back: the plates come and go at once, no reload, no line for them, and the STUwave nameplates row (Nameplates, Parts) shows the profile's own state each time. A profile where you had "STUwave nameplates" off before this build stays off.
    4. Copy from: in B, COPY FROM... A and confirm (the text names the module switches): B takes A's switches along with its settings and layout, so the count and the line follow the same rule. Reset (Put this profile back to the defaults): every module comes on, the same line for the modules that were off at login, and a profile whose modules all match what is built prints nothing.
    5. A new character on a profile it has never used, or the first login after updating: nothing waits and no line prints at login. If a line prints at every login for a character on a profile with modules off, note it: it means the character's profile is only known after the addon loaded.
    6. ALL ON (Profiles, Modules) in B turns every module of B on and leaves A's switches alone: switch to A and check.

### 11. Class tabs

Each tab stands on the Console, so the Console must be drawn (`/fsconsole on`); open Addon tabs, pick the class on the strip and read the section and its ? tips. Try the clicks in combat too.

1. Druid: the forms you know show in order Bear, Cat, Travel, Aquatic, Moonkin; click each and the shift happens; the ring follows the form you are in and goes dark in caster form. "Add a caster form button" gives a button that drops you out of a form; check its icon draws. With the tab on the stance bar must not draw the same forms a second time; with it off the stance bar draws them again. Switch the tab off and the block goes.
2. Hunter: expect no tab until you can call two or more pets. With two or more, one button per pet: click calls it, the ring follows the pet out, and Revive Pet and Dismiss Pet appear with their switches.
3. Mage, portals and teleports: teleports on the top row, portals on the bottom (teleports on the bottom with no portals); click one and it casts; the rune counts show on the buttons and dim at 0; try each of the three switches. Mage, food and water: two buttons that cast the highest rank, counts, the count switch, and the block sits right of the portals block.
4. Rogue: each poison button shows the best rank you carry; click a poison then Main hand or Off hand and check the poison goes on; time left and charges show on the weapon buttons; strip a poison and the weapon button pulses, apply one and it stops at once; switch the pulse off. In a fight the time may disappear if the client hides it: that is right, it must not show a wrong one. The weapon tooltip line looks like "Instant Poison VI (30 min)".
5. Warlock: a button for each demon you know; click summons; the ring follows the demon out and goes dark when it dies or is dismissed; a Soul Shard count on every demon that costs a shard (none on the Imp), dim at 0 shards. Check the Felguard button if you have it.
6. Shaman and Warrior: Totem presets, the Shaman buff tab and Thunder Clap tab switches on the same page work as in their own sections above.

### 12. Diagnostic runs

1. The reads check, solo then in a group, and the panels check out of combat then in combat: see "Reads check" and "Panels check" under Developer diagnostics at the top. Send the saved tables afterwards.

## Target bars and numbers: /fsconfig, Gunsight HUD, Target side

Not yet checked in game. Mocked checks cover the sizes, the secret-safe numbers and the combat rules, not how it looks. With every control left alone the target box has a taller health rule than before (11 px, was 6), a 4 px resource rule, the bars as wide as the old 120% setting drew them, and no numbers.

1. Target a mob. Drag "Health bar height" and "Resource bar height": the two rules under the unit name get thicker and thinner live, the resource rule always one step under the health rule. Dragging, the mouse wheel and clicking the track all work, and the number to the right of the slider follows. At the top of the range, check the rules do not touch the divider or the spell line badly.
2. "Bar width": the default 100% is as wide as the old 120% was; 50% is about half of that, and 150% stretches the rules to at most the box text width. Use a short and a long unit name. A width you had saved before this change converts once per profile to the same look (old 120 reads 100, old 150 reads 125).
3. Turn "Show numbers" on. A health number and a resource number appear inside the target box, on one row under the two rules (health at the left end, resource at the right end); the box grows upward to make room. Try "Current", "Current / max" and "Percent" (the choice is dimmed while Show numbers is off). Check them in combat on a hostile target, where the values are hidden by the game: they must still show and update, and `/fsbug` should report no error. Say if Percent stays blank in combat, for either number.
4. A target with no resource (a mob with no mana) shows only the health number.
5. Switch profile, then `/reload`: every control and the look hold per profile. Do it all once during combat: the bars are plain frames, so each change applies at once and nothing is blocked.
6. Reset to the starting look: health 11 px, resource 4 px, width 100%, numbers off.

## Gunsight target side: /fsconfig, Gunsight HUD, Target side

Not yet checked in game. Mocked checks cover which module sits in which area, the swap rule and the combat rules, not how it looks. Beside the target cast bar the horizon line splits two areas: upper (Target Debuffs Horizontal by default) and lower (Class Module by default). The design was a browser mockup of the Gunsight class modules (kept locally, not in this repository).

1. Open /fsconfig, Gunsight HUD, Target side tab. It starts with Target side (Upper area, Lower area), then Target box tags and Target health and resource; Player side is the next tab (Next cast only; My buffs is deferred to the next release). Each group header has a ? icon; Target side's says Target debuffs shows only the debuffs you applied and the Class Module shows your class's own resource.
2. Each area dropdown offers Target Debuffs Horizontal, Target Debuffs Vertical, Class Module, Empty, in that order. Pick Class Module for the upper area: the lower area takes Target Debuffs Horizontal at once (the swap), and both modules move on screen. Pick Target Debuffs Vertical for the lower area while the upper holds the Class Module: no swap, the lower area changes style.
3. Pick Empty for an area: nothing draws there, no outline either (only `/fsgun outlines` outlines the areas). Both areas Empty with the tags off should look like the box did before this change.
4. Switch "Target side areas" in the Pieces list off, or press the Console's key 6: both areas hide together. The key now shows for every class, including one with no class module yet (a Mage shows Target debuffs only).
5. With no target, or a friendly or dead one, the Target Debuffs area is hidden. With no target at all the Class Module hides too (its chips never float alone); a friendly or dead target keeps it. Retarget a hostile mob and everything returns.
6. Switch profile, then `/reload`: both dropdowns and the modules in the areas hold per profile. Do it once in combat: the areas are plain frames and nothing is blocked.
7. Class module plate (Class modules page, General tab, Module plate: the Background and Border switches and an Opacity slider with a ? icon, 0 to 100 percent in steps of 5, default 80; each switch off takes away the fill or the edge and glow, both off takes the plate away): with a hostile target, a dark plate with the party frame boxes' cut corner, cyan edge and soft glow sits behind the Class Module (compare it with a party box: same border), a few pixels larger than its area, and it reads on bright ground (Barrens daylight); the edge and glow never draw over the module's art. Drag the slider: the plate fades and firms live, with no reload. At 0 it is gone entirely. It follows the module to the other area, hides with no target, and never shows behind Target Debuffs or the Coming soon plate. Not yet checked in game; mocked checks only.

### Target debuffs: rows, axis, time and stacks

Not yet checked in game. Mocked checks cover the layout, the time text, the combat rules and the data rules, not how it looks or what this client reports in combat. It is available to every class and shows only debuffs you applied.

1. Horizontal: Warrior on a hostile mob, cast Rend and Sunder Armor. Each debuff gets a row (icon, time, drain bar), at most five rows. Time reads whole seconds above 3 s ("13s") and tenths below ("2.6", never wider than "13s", so it stops short of the bar); the bar drains 30 s to 0 and turns amber at 3 s or less. Sunder Armor shows "x2", "x3" as it stacks. A debuff that runs out leaves its row at once and the rows below move up, for every class (a Shaman's Flame Shock after its 12 s, a Priest's Shadow Word: Pain), when "Keep fallen-off debuffs as a reapply reminder" is off or you are out of combat. Cast it again and the row comes back with a white flash.
2. Vertical: pick Target Debuffs Vertical. The existing time axis shows compressed (about 3.7 px a second), 26 px right of the target cast bar, with TARGET DEBUFFS above it. A Priest or Warlock chip slides down toward the amber band and is gone when its DoT runs out.
3. In combat the numbers are an estimate: a cast that is resisted still counts, and refreshes that are not casts (a Rogue's poison procs, Deep Wounds) do not show until combat ends. A row with "?" has no known duration yet; it fills in after one fight on any mob with that debuff. Report a row that stays wrong after combat ends.
4. Reapply reminder: Gunsight HUD page, Target side tab, "Keep fallen-off debuffs as a reapply reminder" (on by default; its ? says what it does). In a fight, let a debuff of yours run out (Flame Shock, Rend): its row or chip stays with a red outline, no time and an empty bar track (the vertical chip rests at 0). Recast it and the normal row returns with the white flash. The red outline also goes when you change target, the target dies, the fight ends, or you switch the option off. Out of combat nothing is kept.
5. Paladin: with the Class Module (Seal) in an area, Judgement is not listed in Target debuffs; Holy Vengeance and Hammer of Justice are. Retarget: the list restarts for the new target.

### Class Module: shards, combo points and totem poles

Not yet checked in game. Mocked checks cover the layout and the events, not how it looks. Design: the Gunsight class modules mockup (kept locally), states A, B, D and F.

1. Warlock: target a hostile mob first (with no target the area hides and the shard count shows under your cast bar instead). The Class Module area then shows one shard glyph, the count and the caption SOUL SHARDS. At 0 shards the glyph is dim and the count reads 0. Create or delete a shard and the count follows.
2. Warlock: with the Class Module in an area and a hostile mob targeted, the count under your cast bar is gone; clear your target and it comes back there. Set both areas to Empty and the glyph and count return under your cast bar; at 0 shards they show a dim glyph and a muted 0.
3. Rogue: the Class Module area shows five yellow pips, the lit count and the caption COMBO POINTS. Build combo points on a hostile target and the pips and the count follow; with no target, or a friendly or dead one, the area stays empty. Report it if the pips never light (the combo events are unverified on this client).
4. Druid: the same combo display appears in cat form only. Shift to caster or bear form and it clears; report it if it stays up or never appears in cat form (the form check reads the power type and is unverified on this client).
5. Shaman: the Class Module shows four totem poles standing on a ground line, Fire (the wide pole), Earth, Water, Air. A pole loses a block as its totem runs down, its head sinks, and the last block turns amber. An element with no totem shows a dashed head and DROP; an element you have not opened yet is a dotted mold with its level; a totem you walked away from is a ghost pole marked FAR. The ground line is also a shock gauge: it charges as the shared shock cooldown runs and a bolt lights when you can cast one. Under the shock disc a fire disc with a pixel flame in it is Fire Nova (shown only while a Fire totem stands): its rim and flame fill as the cooldown runs, it breathes amber with embers drifting up and RDY under it when ready, and a cast throws a ring of fire. Clicking a pole is covered in "Shaman: click a totem pole".
6. Any other class: the Class Module shows a COMING SOON plate while you have a target.

## Gunsight buff reminders in combat (Priest, Warlock)

Not yet checked in game. Mocked checks cover the logic and the secret handling, not what the client really answers. Needs `/reload` after an update, and a mob to pull. The pink pulsing tile under the Gunsight HUD is the reminder; Buff reminders must be on in `/fsconfig`, Gunsight HUD page, Pieces tab.

1. Priest: with Power Word: Fortitude and Inner Fire both up, pull a mob. No pink tile shows. In the fight, right click Fortitude off your buff bar. Within about a tenth of a second a pink pulsing Fortitude tile appears; Inner Fire stays dark. Cast Fortitude on yourself again in the fight: the tile goes dark again.
2. Priest: right click Inner Fire off in the fight. Its tile appears, Fortitude's stays dark if it is up.
3. Warlock: with Demon Armor up, pull. No tile. Right click Demon Armor off in the fight: the pink tile appears. Cast it again: it goes dark.
4. Either class: start a fight with a buff missing (cancel Fortitude or Demon Armor before the pull). The tile is up from the pull and goes dark when you cast the buff in the fight.
5. After the fight, with all buffs up, nothing is shown. Start a second fight with every buff up: nothing shows until you remove one.
6. False alarm check: in a fight with every tracked buff up, let some other buff or debuff on you fall off (a consumable buff, a debuff timing out). The Fortitude, Inner Fire and Demon Armor tiles must stay dark while those buffs are up.
7. Report it if a tile shows for a buff that is up, or never shows when you remove a buff in a fight, or if any chat line from the combat HUD appears.
8. Known limits: a tile whose buff is up is invisible but still takes its place in the row, so a lone visible tile can sit about 15 px off centre; hovering the empty place can still show the spell tooltip. A buff that was up at the pull and whose slot does not match its real aura (checked out of combat) is not tracked in the fight; it then warns only if it was missing at the pull.

## Party frames: Console key, /fsparty, /fsconfig

Not yet checked in game. Mocked checks cover the switch, the key tab and the combat rules, not how it looks. The party frames are their own piece, not part of the Gunsight HUD: one saved switch per profile, the same with the HUD on or off. Be in a group so there are frames to see.

1. HUD on: the Console's last key is Party Frame (the green group key). Click it: the party frames hide and the key light goes out; click again: they return. Hover it: the tooltip opens toward the Console and stays on screen.
2. HUD off (`/fsgun off`, or the master switch in `/fsconfig`): the HUD keys go and the tab is the one Party Frame key at the right end of the top edge. The key still switches the frames, and the frames do not move or flicker when the HUD goes off or comes back. `/fsgun on` brings the keys back with Party Frame last (after a login with the HUD off it needs a `/reload` first).
3. `/fsparty hide`, then `/fsparty show`: each prints one line (`party frames: hidden` / `shown`), the frames follow, and the Console key light follows. Do it with the HUD on and again with it off.
4. `/fsconfig`, Party frames page, Frames tab: "Show party frames" follows the key and `/fsparty` both ways while the window is open, and is not dimmed when the Gunsight master switch is off. The row has a `?` icon; hover it.
5. Move: type `/fsedit`, drag the Party handle, then DONE or Esc: the frames sit where you dropped them. Right click the Party handle and pick Reset position to send them back.
6. Reset position: in `/fsedit` right click the Party handle and pick Reset position: the frames return to their default seat. In combat `/fsedit` refuses to start.
7. In combat: click the key (or `/fsparty hide`) with the frames up: they fade at once and the real hide lands when combat ends (the line says "settles when combat ends"). Clicking the frames while faded still targets until then. Switching on while they were hidden before the fight shows them when combat ends. Nothing prints an "action blocked" error.
8. Profiles: turn the party frames off in one profile and leave them on in another. Switching profile in `/fsconfig` moves the frames, the key light and the config switch together, with the HUD on and off.
9. `/reload` and a login: the frames come back as you left them. Do a `/reload` mid fight (or log in mid fight): the frames build when the fight ends and follow the saved switch; with the HUD off the tab is its full width until then and shrinks to the party key when the fight ends.

## Raid frames: /fsconfig

Not yet checked in game. Mocked checks cover the grid, the looks, the combat rules and the switch, not how it looks. The raid grid has its own switch, "Show raid frames" on the Raid frames page of `/fsconfig`, Frames tab (on by default, `raid.shown`). Join a raid (or convert a party to a raid) to see it.

1. Ten or fewer in the raid: one column per subgroup with members, five boxes down, your own group first with a pink "G" label, the others in violet. Each box shows the role letter (T cyan, H green, D red), the name in its class colour, a health rail and a thin mana line. Your own box has a short pink tick on its left. The grid sits on the seat of its size (see below), not on the party frames, and the party frames are gone.
2. Eleven or more: the boxes turn into taller tiles that fill from the bottom in the class colour, with the name centred in white and a hairline of mana at the foot. Groups that emptied leave no gap. Report how far the 40 member grid reaches to the right.
3. Left click a box: it targets that member. Right click: the unit menu opens.
4. A member below 35% health: the edge turns red and the percent shows in red. A dead or offline member: a dashed grey edge, DEAD or OFF, the box dimmed. A member out of range: the whole box fades.
5. As a class that can dispel (Priest, Shaman, Mage, Druid, Paladin), a member with a debuff you can remove gets an edge in that debuff's colour. It updates out of combat; in combat it can lag until the fight ends.
6. The game's raid frames do not show and cannot be clicked while ours are on. The raid manager tab at the left edge is still there.
7. Someone joins or leaves in combat: the grid changes size and look only when the fight ends (a new member's box can appear to the right until then). Nothing prints an "action blocked" error.
8. Turn "Show raid frames" off: the grid hides and the party frames come back at once; the row shows "Reload to restore the game's raid frames" with a Reload button. Reload: the game's raid frames are back. Turn it on again: ours return.
9. Leave the raid: the grid hides and the party frames show as before.

Moving the grid and the preview (not yet checked in game; mocked checks only). A `/reload` after updating is enough, no full restart:

10. Open the editor: `/fsedit`, or MOVE RAID FRAMES on the Layout page. A preview raid appears even when you are not in a raid, at the default seat of the size on show (10 until you pick another), with a cyan "Raid 10" handle outside it, its label above the box. The default seats are just left of the party frames' default place, with every size's right edge on the same line, so a bigger size grows leftward; none of them overlaps the party frames or the focus frame (report any overlap you see at the default UI scale). The panel's RAID row has 5, 10, 15, 20, 25 and 40, the current size selected. Click each size: 5 and 10 draw the mini boxes, 15 and up the tiles, in group columns of five with G1 and so on above them (G1 pink, the rest violet), and the handle swaps to that size's ("Raid 25"). The handle covers the preview exactly at every size. Report any difference in look between the preview and the real grid at the same size; there should be none.
11. The fake members: a spread of classes, roles and first names; your own box with the pink tick and your name; one member under 35% (red edge, red percent), one dead (DEAD, dashed edge), one offline (OFF), one out of range (faded). Even at size 5 each of those four shows.
12. Drag one size's handle elsewhere, then pick another size: the other size is still at its own default seat. Each size keeps its own place. Arrows and Shift+arrow nudge the size on show from where it sits. DONE or Esc. In a raid, the grid sits at the seat of the smallest size that fits the group (1 to 5 members use 5, 6 to 10 use 10, 11 to 15 use 15, 16 to 20 use 20, 21 to 25 use 25, 26 to 40 use 40), snapped to the grid, and the party frames never move it. `/reload`: every seat stays.
13. Right click a handle and pick Reset position, or press Reset all positions on the Layout page: that size (or every size) goes back to its default seat. The other sizes keep their seats.
14. In a raid, the preview takes the real grid's place on screen while the editor is up (the real grid is only made invisible) and the real grid is back when you leave, in its current look. Someone joins past a size's limit (10 to 11 members, for example): out of combat the grid moves to the next size's seat; in combat it stays until the fight ends. Start a fight with the editor up: it leaves, the preview goes, the real grid returns, and no "action blocked" error prints. The editor refuses to start in combat.
15. The preview size on the Layout page ("Preview size"), on the Raid frames page, Style tab ("Raid layout", in the preview header) and on the editor's panel are one setting: change one with the editor open and the others follow, and the handle changes with it. It survives `/reload`.

## Professions panel: /fsprof

Not yet checked in game. `/fsprof` shows or hides the panel and the choice survives `/reload`. The "Professions panel" switch on the Window skins page of `/fsconfig` (Windows tab, Panels) is the same setting, saved per profile. A hidden panel from before this update stays hidden once (it is copied into the active profile on first load, unless that profile already stores its own choice).

1. Click each profession row once (an Alchemy, Blacksmithing, Cooking or First Aid row, for example). That profession's window opens. Hovering a row names the profession and, on those rows, adds "Click to open".
2. A Mining row opens the Smelting window.
3. Herbalism, Skinning and Fishing rows do nothing when clicked: no window, no cast, no bobber. Their tooltip shows the name only. Unknown or non-English profession names are not clickable.
4. In combat, type `/fsprof`. It prints that the change applies after combat, the panel stays as it is, and it flips when combat ends. Learn or drop a profession in combat (if you can) and the rows catch up after combat.
5. `/reload` with the panel hidden: it stays hidden. A click opens the window once (it does not open and immediately close), with the action-button "on key down" option both on and off.
6. Open `/fsconfig`, Window skins, Windows tab: "Professions panel" shows the same state as the panel. Flip it, and `/fsprof` flips it back. In combat it waits until combat ends, like `/fsprof`.
7. Click the small pink glyph at the right end of the panel's title bar (hover: "Minimise"). The rows fold away and the panel collapses down: the title bar ends up where the panel's bottom edge was, like the chat's minimise. Hover again: "Restore"; click it and the full list grows back upward from the same bottom edge. `/fsprof` twice keeps the panel minimised. `/reload` keeps it minimised, and each profile keeps its own state.
8. In combat, click the glyph. It prints that the change applies after combat, the panel stays as it is, and it folds or unfolds when combat ends. Drag the panel in `/fsedit` while minimised: its bottom edge follows the drag and it stays minimised after Done.

## Nameplate quest icon

1. Accept a quest with kill or collect objectives and find its mobs: the "!" shows beside their names, and goes when the objective is done or the quest is turned in.
2. Collapse a zone header in the quest log; quest mobs under it should still show the !
3. Not yet checked in game: group with a player on the same quest and stand near them. The "!" shows on the quest mobs but never on the player's nameplate. (The quest API we call asks whether the given unit is on the quest, which is true for a player in your group, so players are now skipped before it is asked.)
4. Not yet checked in game: with Questie loaded and its nameplate icons turned on, our "!" is hidden and Questie's own icon sits centred just left of the name text (clear of the target chevrons beside the bar), on the same plate it marks. Target and untarget the mob: the icon stays seated (and follows the plate's scale change). With Questie's nameplate icons off, our "!" shows again.

## Nameplates: STUwave nameplates switch

Not yet checked in game. `/fsconfig`, Nameplates page, Parts tab (What shows): "STUwave nameplates" (on by default, `nameplates.enabled`, hover the `?` for the tip).

1. Turn it off with plates on screen: our bars, auras and "!" disappear at once and the game's own nameplates are back on every plate. Other addons' plate additions (Questie icons) are back where Questie puts them. A plate that comes into range afterwards also stays the game's own.
2. Turn it on: our plates come back on every plate in range without a `/reload`, including in combat.
3. Turn it off, `/reload`: it stays off and nothing of ours is built on plates. Turn it on again: plates build.

## Nameplate Target Mark: /stu targetmark

Not yet checked in game. An optional high-contrast mark above your current target's nameplate. Off by default; with it off the plates are unchanged.

Spec: three solid blocks side by side with no gaps, yellow (255,255,0), blue (0,0,255), yellow (255,255,0). Each block is 6 x 4 screen pixels, so the mark is 18 x 4 pixels at any plate scale (the size is re-measured from the plate's effective scale, so the selected-target and distance scaling do not resize it), centered horizontally on the plate and sitting above the name, raid marker and debuff rows. The colors are flat: no glow, transparency or theme tint, and the engine's plate fades (hidden-behind-geometry and distance alpha) do not dim or tint them. The blocks sit on their own frame well above the plate's bars and aura rows, in the topmost frame strata, so nothing covers them, including the Gunsight HUD and other windows. Only the plate of your current target shows it. The setting is saved per profile as `nameplates.targetMark`.

Commands: `/stu targetmark` toggles it, `/stu targetmark on` and `/stu targetmark off` set it, each printing the new state. `/fsplate targetmark [on|off]` does the same.

1. With the setting off, target a mob: no mark on any plate.
2. `/stu targetmark`: chat says "Target Mark on" and the mark shows above the target's plate. A plate that is not your target shows none.
3. Switch targets: the mark moves to the new target's plate. Clear the target: it goes.
4. Pull a mob so you are in combat, then switch targets and toggle the command. The mark follows and the command works in combat.
5. With the Gunsight HUD up, the mark is never hidden behind it. With a raid marker on the target and several debuffs on it, the mark stays clear of both, above them.
   Walk the target behind a wall or out to long range, and pick a nearer and a farther target: the mark stays 18 x 4 pixels at full brightness and the same yellow/blue on every plate.
6. `/stu targetmark off`: the mark goes at once. `/reload` after turning it on: it is still on.

## If the window does not open

Every report is also saved in the SavedVariables file. It is written on
`/reload` or logout. Send that file instead:

    World of Warcraft\_forever_\WTF\Account\<ACCOUNT>\SavedVariables\forever-stuwave.lua

`<ACCOUNT>` is your account folder name.

## The "error was thrown and logged" line

If you see this in chat:

    Forever STUwave: error was thrown and logged (/fsbug to report)

the addon hit a Lua error, caught it, and kept the game running. No Lua error
popup is shown for it. It prints at most once every 10 seconds, with `(x3)`
style counts if it repeated. Run `/fsbug` right then so the report includes it.
You do not need `/console scriptErrors 1` for any of this.

If chat says "error log full, /fserr clear", new errors are counted but not stored, so run /fsbug, send it, then /fserr clear.

That only covers Lua errors. Blizzard's own "forever-stuwave has been blocked
from an action only available to the Blizzard UI" popup can still appear, and
the same chat line prints when it does. Run `/fsbug` for that too.

Errors from other addons are not hidden. They are left to the game's normal
handling, which under the default settings may mean no popup at all.

## What to send

- The .txt from `/fsbug`, or the SavedVariables file.
- One line on what you were doing (target, combat or not, which frame).
- A screenshot only if the problem is how something looks.

The report holds your class, level, zone, addon list, settings and recent
errors. Share the focused report first; inspect any larger SavedVariables file
before sharing it. The SavedVariables file holds more: the addon's settings, its check
results and every stored report. Neither one holds chat text, and neither holds
your login or password.

## Seal module (Paladin class module, upper or lower area)

Needs a full client restart (new textures and a new file in the toc).
Pick the class module for the upper or lower Gunsight area in the config window, then check in BOTH areas:

1. The module fits the area: the wax seal on the left with its seconds under it, the hammer standing in a column of light on the right with its seconds under it once judged. Nothing spills over the area's edges, and the pixels are crisp (no blur).
2. Cast a seal: the wax takes the seal's colour and emblem (Righteousness hammer, Crusader cross, Command crown, Justice scales, Light open hand, Wisdom and Fury the sword in a swirl). It drains from the top down, a bright line at the level, the seconds counting down.
3. Under 3 s an amber crack flickers on the wax. At expiry: an amber dashed ring with three amber dashes, pulsing in combat, steady out of it.
4. Cast Judgement: the hammer flares, winds up and slams face first into the ground (white flash, pillar, rays, two shockwaves, cracks, a shake), the seal rings, then the hammer rises and fills with the seal's colour from the pommel up over 10 s. Say whether the slam starts the moment you cast (it can lag up to a fifth of a second).
5. Ready: one ring of light, then the hammer breathes, bobs and a glint crosses its head every couple of seconds.
6. Under Crusader, Light, Wisdom or Justice a rune burns into the ground with a ring that drains over 40 s (10 s for Justice); switch to an unjudged target and it goes. Under Righteousness, Fury or Command the rune flares on the blow and fades.
7. Turn on reduced motion: no shake, flash, bob, glint or motes; the slam still plays.
8. Move the module to the other area (and change the screen scale): it re-seats inside the new area.

## Box tags: level and class, health percent, target of target

Not yet checked in game. Mocked checks cover the seats, the secret-safe text and the combat rules, not how it looks. Design: the Gunsight class modules mockup (kept locally), states A to F. The three tags (Level and rank, Health percent, Target of target) are switches on the Gunsight HUD page, Target side tab, under Target box tags, all on by default.

1. Target a hostile elite: a small tag on the top edge, left of KICK, reads L plus the level in white and ELITE in gold. A normal mob shows only the level, a rare shows RARE, a boss BOSS, a skull-level mob `??`. Switch target and the tag follows; level up on a target dummy of another level and it updates.
2. A tag on the bottom edge, left, shows the target's health percent in green and follows hits and heals, in combat too (the value is hidden by the game there; say if it stays blank).
3. A tag on the bottom edge, right, shows just the name of the target's target in white, no "ToT" prefix. Click it: you target that unit. With no target of target the tag is invisible and does nothing. Say what happens if you click the empty spot (not verified in game).
4. In combat: the target of target tag fades in and out and changes its name as the mob switches target, and a click on it targets that unit, including a mob that only turned on you after the pull started. The button is always there (shown and clickable) while its switch is on, so only its fade changes in combat; `/fsbug` should report no blocked action. Changing the screen scale in combat takes effect when combat ends.
5. Turn each switch off: its tag goes at once and the others stay. Turn "Show numbers" on (Target bars): the box grows upward, KICK and the level tag ride the new top, and the bottom tags stay put.
6. Switch profile, then `/reload`: the three switches hold per profile.
7. Right click the target box (the unit frames off): the standard target menu opens (Invite, Inspect, Whisper, Trade, Follow, Set Focus), the same as on Blizzard's target frame. Left click and left drag over the box still target, click to move and turn the camera; the mouse wheel still zooms; the box's cast icon still shows its tooltip. With no target a right click over the empty spot does nothing and a right drag still turns the camera. With a target, a right drag that STARTS over the box does not turn the camera (the right button is the menu there; left and middle pass through): start the drag outside the box. Check that this is the only place it happens, and say if it bothers you in play. In combat: acquire a target after the pull starts and right click it; turn the Target piece off mid fight and the invisible box keeps taking right clicks until combat ends (the mouse cannot be switched in combat); `/fsbug` should report no blocked action. Not verified in game: that left clicks really pass through (if they do not, the button stays off and one chat line says the right click menu is off), and that the client hides the button with no target.

## Target bar numbers inside the box

Not yet checked in game. With numbers off the target box is exactly as before.

1. Turn "Show numbers" on: the box grows upward by about 9 px. Line 1, the rules, KICK and the level tag rise with the top edge; the divider, the spell line and the cast tile keep their place on screen. Health reads at the left end of the new row under the rules, the resource at the right end.
2. Change the rule heights: the box grows or shrinks to match. Turn numbers off: the box returns to exactly its old size and place.
3. Check "Current / max" with a large health pool: a long value is cut at the half row, not run into the other number. Say if it overlaps or looks too tight.
4. Toggle numbers during combat: the box grows at once and nothing is blocked.

## Gunsight: player class badge

Not yet checked in game. Mocked checks cover the seat, the tex coords per class, the secret-safe reads and the combat rules, not how it looks. Design: the player class icon mockup (kept locally), concept B, with the game's own round class icon instead of the mockup's drawn disc. A `/reload` applies it; no full restart is needed (no new file). Switch: "Player class icon" on the Gunsight HUD page, Target side tab, under Target box tags, on by default.

1. Target a player (a friendly one in town is enough): a small chamfered tile with the round class icon sits on the target box's top left corner, hanging out of the box, and the level tag is a little further right than usual. Try a few classes (a Priest, a Warlock, a Rogue, a Druid) and say if any icon is the wrong class or is cropped, stretched or square instead of round.
2. Target an NPC, a pet and a totem: no tile, and the level tag is exactly where it always was. Switch from a player to an NPC and back: the tile goes and returns with the right class at once, never the previous target's class.
3. The tile's outline follows the box: steel at rest, pink while the target casts something you can kick, red for INTERRUPTED, the same as the level tag. Judge whether its cut corner clears the target's name, with the box at both short and long names.
4. Right click the box and the tile: the unit menu opens, and clicking or dragging over the tile does nothing of its own (it takes no mouse). Left click still targets and turns the camera.
5. In combat: target a player after the pull starts (and a player who attacks you), then target a mob. Say whether the badge shows for a player in combat; the game may hide the class and the player flag there, and then no badge is the correct result (the level tag stays at its normal place). When the fight ends a hidden badge should appear within a moment. `/fsbug` should report no blocked action.
6. Turn the switch off: the tile goes at once and the level tag returns to its normal seat. Turn the Target piece or the Gunsight HUD off: the tile goes with the box. Change the screen scale: the tile and the level tag re-seat.

## My buffs: DEFERRED to the next release, skip these steps

The plate is hidden behind `FS.Features.myBuffs` (false by default, set at the top of `GunsightMyBuffs.lua`), and the My buffs row is not in /fsconfig. Do not test it this release; the steps stay for when the flag goes on. Nothing of it shows in game, and a saved "on" setting does nothing.

Not yet checked in game. Mocked checks cover the seats, the order, the pip rule and the combat rule, not how it looks. The plate sits outboard of the Next cast tile; the switch is My buffs under Player side. A buff you gave yourself has no pip; a buff cast by a party or raid member has a cyan pip.

1. With a few buffs up: a 164 px plate shows up to four of them as tiles with the time left under each (47m, 14s, 2h). Buffs without a timer show no time. The order is the order of the game's own buff row, not by time left.
2. Get a buff from a party member (for example Arcane Intellect from a mage): its tile gets a cyan pip at the top right. Your own buffs have none. If every buff shows a pip, or a party buff shows none, report it: the pip needs the buff's source, which the aura snapshot has to carry.
3. Enter combat with a short buff running: the times keep counting down (they are worked out from the stored end time), and a buff that runs out is dropped and the next one moves up. Report it if a new buff gained in combat does not appear until combat ends (expected: the list is frozen then).
4. Remove every buff: the plate disappears. Switch My buffs off: the plate goes; on, it returns.
5. Change the screen scale: the plate and its tiles re-seat.
