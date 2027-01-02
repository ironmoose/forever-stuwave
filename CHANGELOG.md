# Changelog

## 1.0.0-beta.8.1 (2027-01-02)

Three new themes (Classic, Keep and Tome), a Theme page where you mix and save your own, smaller looks for the Gunsight, a next spell for Shamans, and the STUwave look on many more windows. This release adds new files: fully restart WoW after updating.

### New
- New theme: Classic. Bronze frames with small cut corners, dark leather, gold text, red buttons and shiny bars, over a stone hall floor, like the game's own windows. Pick it on the Theme page.
- Two more themes: Keep and Tome. Keep is dark oak boards in an iron strap with riveted corners, over flagstones with a crimson runner. Tome is oxblood leather in a gold double line with scooped corners and gold fittings, over a gold lattice. Pick them on the Theme page.
- Make your own themes: start from any theme and mix. Wear another theme's colors, frames, bars or floor, set the panel opacity and the glow and scanline strength, and change any of 14 colors, from health bars to the experience bar. Frames and bars come in their own theme's colors, or Colors paints everything in one theme's, runes, frost, embers and buttons too. The card shows each change. Save it under a name and it gets its own card, on every character; update, delete or share it with a code. Switching away from changes you have not saved asks first. This replaces Your colors; colors you had set are kept, as changes you can now save.
- Theme page: smaller theme cards, five to a row, are now the one place to pick a theme, with a ring on the picked one. Everything about themes is on one page; the bar look and the glow, scanline, floor and motion switches fold away at the bottom.
- Target side of the Gunsight, new "Shows" choice (Gunsight HUD, Target side): Full as before, or only what your target is casting while it casts, as the cast bar at your side, a wide bar under you or a small tag at your shoulder. The last two can be moved in the layout editor. Warriors start on Cast bar; pick Full for the target box. The two areas (debuffs, class module) stay up either way, with a switch to hide them.
- Your own side of the Gunsight has the same small looks as the target side (Gunsight HUD, Player side, "Your look"): only your cast bar while you cast, a slim bar under your character, or a small tag at your left shoulder. Warriors start on the cast bar; every other class keeps the full look.
- Shamans get a Next Cast suggestion: a lost totem again (for the elements ticked in "Remind me about"), then Flame Shock, Stormstrike, Lightning Bolt at 5 Maelstrom Weapon, Earth Shock, Fire Nova, and Lightning Shield out of combat.
- Demonology Warlocks get a pop up alert for Decimation: a violet EXECUTE when your target is low, then a green SOUL FIRE with a 10 second bar, as a slim bar or in 8-bit style, with its own switches and movable in the layout editor.
- Paladin next spell: judges the Crusader on elites and swaps back, uses Seal of Command with a slow weapon, Exorcism on undead and demons, and Consecration on two or more mobs.
- Raid frames show incoming heals and shields on the health bar, like the party frames.
- Layout editor: the bags, the reagent bag and the keyring each have a handle. Drag one and it opens there from then on. The reagent bag and the keyring stay beside the bags until you move them; reset one to put it back.
- Chat tabs: drag or flick a tab left or right to move it, a small mark shows a whisper you have not read, and a Whispers option (/fsconfig, Chat) picks where whispers go.
- New Reduced motion switch (Theme page): no shakes, spins, pulses or sparks in the class modules and action keys.
- Gunsight target box: a Number size slider for the health and resource numbers.

### More windows in the STUwave look
- The Legacy window is skinned: the reward track, the challenges and the tree.
- Auction house: the category, results, sell and buy areas are skinned.
- Professions: the overview page, the recipe categories, the detail pane and the side tabs are skinned, and each profession shows its own living skill bar; your two main professions have it on the overview too.
- Collections: the side tabs, the pet page backdrop and turn buttons, the toy count and the Appearances page are skinned.
- Group finder: the category and activity names, the Who list with its search button, Filter button and scroll bar, and the browser's refresh and gear buttons are skinned.
- Battleground scoreboard and end of match window: the game's metal frame, gold title and stone header strip are gone, and short column headings such as Kills are no longer cut off.
- Flag carrier frames wear the STUwave plate, edged pink for a Horde carrier and cyan for an Alliance one.
- The battleground score rows at the top of the screen use the theme's font and accent.
- Menus that open from another menu (chat tab, Font Size) now wear the STUwave look too, and ticks, radio dots, arrows and the hover strip in every menu lose the gold.
- The macro window: the doubled heading is gone, and the macro slots, the picked macro, the text box and the labels wear the skin.
- The game's HUD Edit Mode window and its dialogs are skinned.
- Social: recent allies are cards like your friends.
- Options window tooltips wear the STUwave border.
- The Mind Control keys (the spell and the release key) wear the theme.

### Changes
- Damage meters: rows are dark with a class tint, the name in the class color and a bright class line along the bottom that shows the amount, so every class reads (a Priest was white on white). Your row wears a small pink tab in place of the pink box.
- Gear durability, Equalizer look: the worst piece is named in readable text in place of nine tiny letters, and pointing at any durability look lists every piece with its percent. A worn wand or bracers is named as itself.
- Friendly nameplates in dungeons and raids show as names only, and your own setting comes back when you leave (Nameplates page, Friendly).
- Nameplates: with a target, every other nameplate now fades so yours stands out. The fade was there but could stay off. Set how much under Nameplates, Parts, Other plates.
- The keyring opens to the left of the reagent bag. It used to open behind it.
- Auction house: the picked category loses its gold glow, and the big item icon on the buy and sell pages wears the same slot as your bags.
- Buttons on the Theme page say what they do when you point at them.

### Fixes
- Battlegrounds: enemy players show their class again. The Gunsight target box and the target and focus frames draw the class icon, and names on nameplates and those frames wear the class color.
- Damage meters: linked windows stay on their shared panel when they are minimized, and the threat meter shows full names.
- Snapped or minimized damage meters no longer draw leftover frame pieces inside the group under Viking, Runestone, Classic, Keep and Tome.
- A collapsed meter line at the edge of a joined panel has room inside the iron frame, so its tab no longer runs into the border.
- Changing one color of a theme no longer shifts its other colors.
- The hunter pet happiness dot shows again (Pet page, off by default).
- The dressing room no longer has a black box beside it.
- The world refresh notice and its arrow sit above the chat window, so their clicks land.
- Popups: the money boxes keep all four lines and the caret no longer sits on the edge, and a popup that asks about an item shows it in a skinned slot.
- Dialog window: an option too long for one line gets a taller button that holds both lines. The text used to run over the button's edges.
- Fonts: the segment numbers no longer stay in the game's own font, with a "SetFont failed" line in chat, when a window first needs them long after login.
- Bank: the bag slots, the page tabs and the slot price wear the skin.
- Vendor: the Buyback tab is a list like the Merchant tab: twelve places, your last sale on top.

## 1.0.0-beta.8 (2026-12-29)

Our own damage, healing and threat meters, loot roll cards that say if a drop is an upgrade, a Loot Log for the whole run, a vendor list with search and filters, and game windows you can move. This release adds new files: fully restart WoW after updating.

### New
- Meters: our own damage, healing and threat windows, in place of the game's meter. Open up to ten, drag them from anywhere, lock them with the padlock, and drop one against another to join them into one panel. Hold Shift while dragging, or click the chain, to pull one out.
  - Point at a player for their top spells, or click for all of them (out of combat).
  - Finished fights are saved, boss fights always. Pick one from the segment menu, and post any of them to say, party, guild, a whisper or a channel from the gear.
  - Threat: everyone's threat on your target as a percent of the tank's, a line on each bar at the point where you would pull, and a warning when you get close. The warning sound is off until you turn it on.
  - Four minimized looks, text sizes, row height and opacity (/fsconfig, Meters). The gear on each window has its options and a test fight, so you can set them up without a group.
- Loot roll cards: every open roll sits in one small box at the side of the screen. Each card says whether the drop is an upgrade for your spec and why, and a button opens who needed, greeded or passed. Drag the box to move it. Font and size are yours to pick (/fsconfig, Loot), and Show practice rolls lets you try it alone.
- Loot Log: who needed on what for the whole run, what each person won, needs on items their class can't use, plus the items and money you picked up. It keeps your last 20 instance runs and works solo. Open it from the chest key in the micro menu or the LOG tab on the roll box.
- Vendor list: a vendor's stock is one scrolling list with search, filters (Usable, Recipes, Gear, Food, Reagents), Hide known, My class and sorting. It marks what you already know or can't use yet, and shows the price of one when a stack is sold.
- Move windows: drag the game's windows by the title bar and they open there from then on. Right click the title bar to put one back, or put them all back at once (/fsconfig, Window skins, Windows tab). The world map, talents, character and guild windows stay put during a fight.
- Loot and Meters each have a module switch of their own on the Modules page.
- Target marker on nameplates: gold chevrons beside your target's plate. Pick chevrons, arrows or none, and the colour (/fsconfig, Plates, Parts). Other plates dim while you have a target.
- Data bar: a LVL segment with the kills and time left to your next level, in two looks. It starts off (/fsconfig, Data bar).
- The micro menu has a key for the Loot Log and one that shows or hides the meters. Each has a switch.
- The loot window and the game's toasts can be moved in the layout editor (/fsedit).

### Changes
- XP bar: under a theme you picked, the filled part uses that theme's own colour, so it reads apart from the empty part.
- Need and greed keys have a pixel art die and coin.
- Questie's icon on a nameplate sits beside the name.
- Settings buttons that are greyed out say why.

### Fixes
- World map: opening the map in combat no longer blocks its quest pins.
- Addon list: clicking the checkbox now switches the addon on or off. Before, only the row did.
- Layout editor: the outlines for the chat window and the action bars match what is on screen.
- Friends window: the invite key greys out when the game won't allow an invite.
- Auctionator: the money boxes on its sell tab keep their outline.

## 1.0.0-beta.7.3 (2026-12-18)

Flight point names and the world map on the flight map, a neon friends list, layouts that keep your own settings, and fixes for talents in combat, the mail corners, the book window, the chat friends count and enemy class icons in battlegrounds.

### New
- Flight map: every flight point shows its name, and the continent's world map is drawn under the points in place of the parchment. Each has its own switch (/fsconfig, Window skins, Windows tab: Flight map names, Flight map world art). Where the map cannot be lined up with the points the parchment stays.
- Friends window: each friend is a card with a presence light and a heartbeat trace (fast when online, slow when away, flat when busy, dotted with a last online meter when offline), a level chip and a hover outline. The colours follow the theme.

### Changes
- Screen layouts no longer reset or overwrite a look setting you set yourself. Each layout keeps its own copy of what it sets, per profile, so switching back to a layout brings it back as you left it.
- Fire theme: the Console's slanted edge and its halo match the straight edges, and the class tabs' halo flickers with the Console rim.

### Fixes
- Talents opened in combat showed the stock talent window. The skin now applies at once; only the spellbook cards wait for the fight to end.
- Mail window: the cut top corner of the header (top left under Synthwave, top right under Fire) now draws a clean border line like the other corners.
- Book window: later pages came back on parchment, and the page keys now sit in one row with the page number between them.
- Friends window: the Battle.net band and its menu key sit inside the window.
- Chat: when your online friends count gained a digit (9 to 10), the count slid under the first chat tab. The tabs now move over.
- Target frame: in battlegrounds an enemy player's class icon drew every class icon at once, tiny. The game hides their class there, so the icon is now left off.
- Flight map: the zone names are gone; they overlapped into a mess.

## 1.0.0-beta.7.2 (2026-12-15)

The Gunsight HUD can hide or fade out of combat, tooltips can follow the mouse, a PvP countdown on the player frame, bigger flight map markers, a Floor switch, reworked screen layouts, a durability figure, a totem gone alert for Shamans, and the friends window and group finder lose their stock shells.

### New
- When it shows (/fsconfig, Gunsight, Pieces tab, under the master switch): Always (as before), Combat or target (in combat, while you have a target, or while you cast) or In combat. Outside that the HUD fades to Faded opacity, 0 to 100% (0 hides it). It stays up 1.5 s after the last reason so chained casts and loot do not flicker it, and it shows while the layout editor or the settings window is open. (#7)
- Tooltip position (/fsconfig, Window skins, Windows tab): Corner (the tooltip box, as before), Mouse (every tooltip that would go to the corner follows the mouse) or World on mouse (only tooltips for things in the world follow the mouse; frames keep the corner). (#4)
- PvP countdown on the player frame: after you leave a contested area, the PVP tag counts down the minutes and seconds until the flag drops. It shows only while that timer runs, and has its own switch (on for the player frame). The PvP tag is now on by default. (#5)
- Floor switch (/fsconfig, Theme page): turns off the picture behind the action bars (the grid, the rune floor, the lava, the frozen lake) under any theme. The same switch as Background grid on the Action bars page. (#3)
- Screen layouts reworked: Healer puts the party and raid frames straight under your character with a second row of heals, the tank and target's target beside the group and side columns for bars 3 and 4. Compact really is compact: smaller bars, frames, chat, minimap and quest list in three tight rows. Wings sets two mirrored blocks of smaller keys beside the Gunsight rails with bars 3 and 4 under them and the bottom of the screen clear. Classic is the original game's arrangement: two stacked rows at the bottom, side bars on the right, party on the left. Floating (renamed from Floating tabs) is see-through glass with the bars hidden until combat or the mouse.
- Friends window: the window O opens on this client is now skinned like the others, with card rows and a presence light per friend, band headers and the side tabs of the group finder.
- Durability figure (/fsconfig, Window skins, Alerts tab, Durability section): replaces the stock armor doll with one of five looks, picked under Look. Doll (an outline figure whose parts take the colour of their worst slot), Equalizer (the default, one bar per armor slot), Card (a list of the worst pieces with their percent and a REPAIR chip when something is broken), Shield (one shield that fills and cracks as the worst piece wears) and Ring (a segmented ring round the worst percent). Amber under 50%, pink under 20% or broken. It shows only while some gear is worn, as the stock doll does. Switches: Gear durability (off gives the stock doll back), Blink and glow (pink parts blink and a broken piece glows) and Percent. Move it in the layout editor as "Durability"; it hangs from its top right corner, so a wider look grows left, away from the minimap, and the editor shows a worn sample. Hovering it shows the game's own repair lines. It follows the theme colours.
- Totem gone alert for Shamans (/fsconfig, Addon tabs, Shaman, Alert): when a totem is killed or runs out, a plate above your character names it with GONE in the element's colour, with a sound, and fades after a few seconds. Dropping it again clears it at once. A Totem button flare (off by default) marks the element's totem button instead, steady until you drop it again. Totemic Recall, a dismissal and a loading screen stay silent. "Remind me about" picks which elements alert, and the sound and the flash each have their own switch.

### Fixes
- Theme page: picking Minimalist (or any theme other than Synthwave) and then setting your own colours snapped the theme back to Synthwave when the Neon box had focus. The Neon box now writes nothing under another theme. (#3)
- Flight map: the flight point markers are larger and have a dark halo, so they stand out on every theme, Viking included. (#6)
- Group finder: the gold metal frame, portrait ring and stone backdrops still showed under the skin. They are cleared, the role rings follow the theme, and the side tabs match the character window's tabs.

## 1.0.0-beta.7.1 (2026-12-02)

Four fixes: Viking and Runestone unit frame padding, one reagent window at a time, full map coordinates, and the warrior's Thunder Clap tab.

### Fixes
- Viking and Runestone unit frames: the bottom bar (the power bar, or the health bar with no power bar) sat on the frame line. The frame keeps 8 units under its last bar, like the sides, and is 3 taller. Every other theme is unchanged.
- The reagent bag slot on the bag bar (combined bags on): a click opened the game's own reagent window on top of the docked one, so two showed. Both buttons now open or close the docked window, and an item on the cursor still goes into the bag. The mailbox, the auction house and a vendor open the game's own reagent window with every bag; the docked one now stays shut while that one is up, so only one shows, and it sits on the left of the bags like the docked one.
- World map coordinates: the cursor and player boxes cut the numbers short ("41.9,...") and the game's own coordinates showed again behind them. The boxes now size to the text and the game's text stays hidden.
- Screen layouts (Healer, Compact, Wings, Classic, Floating tabs): a warrior's Thunder Clap tab stood on top of the ammo tab. It now takes the spot the mana regen box has for other classes.

## 1.0.0-beta.7 (2026-12-01)

Every theme gets its own materials and colours all the way into windows, bags and the mail, with a Neon slider for Synthwave, a Cooldowns area for the Gunsight, six whole screen layouts, one Backgrounds opacity, an aggro border on nameplates and the reagent bag docked with your bags.

### New
- Cooldowns area for the Gunsight (/fsconfig, Gunsight, Target, upper or lower area): your own spells that are cooling down, soonest first, with a strip of what is ready.
- Neon slider for Synthwave (/fsconfig, Theme page), 0 to 100 with a live preview card. 100 is Synthwave as it ships, 0 is the old Shades look, and colours, glow and scanlines blend at every step between. Shades leaves the theme picker; a profile that picked it keeps the same look as Neon 0.
- The reagent bag opens with the combined bags (B), docked on their left, and closes with them.
- Viking and Runestone floor: carved knotwork in place of the loose stones. Twisted rope runs along the horizon and along the front, with a channel of glowing runes and small diamond studs between them, in gold for Viking and red for Runestone.
- Aggro border on enemy nameplates (/fsconfig, Roles, an Aggro border section on every tab, off by default). A band around the outside of a plate in the colour its health bar already wears for your threat (your role's colours, or the plate's own aggro colour when those are off), so you see who a mob is on from the edge of the plate and not only from the fill. It sits between two dark lines, one just outside the plate's border and one outside the band, so it never runs into the border and glow of your target (the cyan border of the target is also the tank's "on me" colour) and stays clear of a bar of the same hue. It keeps full strength on a plate that is dimmed because it is not your target. Border thickness is 1 to 5 px, 3 by default. A soft glow in the band's colour sits just outside it (Border glow, on by default, and off with the theme's Glow switch too). A plate with no threat colour (a mob that is not fighting you), a tapped mob and a friendly plate get none. The corners follow the plate's own cut corners under every theme.
- Aggro ring settings (/fsconfig, the Style tab of Player, Target, Focus, Boss, Party and Raid, Aggro section): Border thickness, 1 to 6 px, drawn inward from the frame's edge so a thick ring is never clipped by the frame and a neighbouring row never covers it; Aggro % side, Left or Right (not on the player frame); Aggro % size, 6 to 24 px. The defaults are the look you have now: 2 px on the player, target, focus and boss frames and 1 px on party and raid, the percent on the right at 10 px (8 px on party and raid).
- Layouts page (/fsconfig, Look group): six whole screen layouts to try and then change in the layout editor. STUwave is today's look and changes nothing on a default profile. Healer (side columns, the raid grid under your character, short chat), Compact (low and tight), Wings (two blocks either side of your character, clear of the Gunsight rails), Classic (stacked flat rows) and Floating tabs (no plate, every class tab floating framed). Each one asks first, sets the action bars, the class tabs, the chat size and the places of the frames it names, and needs no Reload UI. Applied in combat, it waits until combat ends. The page points at Profiles, Share: choose Layout to send just the frame places.
- Backgrounds page (/fsconfig, Look group): one Background opacity for every dark fill behind the HUD, 0 to 100%. 100% is the look you have now. Only fills change; borders, glows, icons, text, bars and the floor grid stay solid. Give any of nine parts its own value (Console, Action bars, Chat, Unit frames, Party and raid, Pet, Data bar and XP bar, Bags and panels, Quest tracker), or let it follow the global one. A frame's own Background opacity (Unit frames, Party, Raid, Pet, Chat, Quest tracker) still counts and multiplies with it. The settings window and the layout editor always stay solid.
- Empty slot opacity (Backgrounds page, Empty slots): an action button with nothing on it now draws at 30% by default, frame and fill both, on every bar. It rises to solid while you drag something and while the layout editor is open, follows a drag on or off at once, works in combat, and a bar set to Hide empty slots still draws nothing there. Set it to 100% for the old solid look.
- Theme materials (/fsconfig, Theme page): every theme now has its own look on the Console, the chat window, the unit frames and the panels, drawn from baked textures. Minimalist is flat Tokyo Night with 1 px hairlines and cut corners (a Square corners switch squares them). Shades keeps the Synthwave shapes in a muted palette. Fire has a charred plate with ember cracks, heat along the plate feet, blade corners and a flickering rim. Ice has crisp pixel art on navy with dotted rails, frost crystal clusters on the Console tab and chat header, icicles and a dithered frost band. Viking has two colourways, Hearth iron (bronze with faint gold runes) and Runestone (charcoal stone with red glowing runes), each with a thin double frame, corner brackets and a rune band carved along the top of the Console tab (the tab grows 8 px). Synthwave looks exactly as it did. Every moving part has its own switch on the Theme page: Embers, Flicker (Fire), Snow, Glint sweep (Ice), Rune glow (Viking and Runestone), plus Square corners (Minimalist). Themes apply on Reload UI.

### Fixes
- Fixed in a full review: the empty slot opacity follows a page change, a form or a vehicle bar; the pet bar no longer stays hidden after STUwave minimal when the hub is turned back on; the Class tabs and Mana regen Hidden switches (which did nothing) are gone; an old /fsconsole off now shows on the Show hub switch; the full health fade, the ring and the low health wash no longer switch off for the session after the preview or an empty target; both Gunsight areas set to Cooldowns follow the swap rule; the reagent bag keeps its dock when reopened from the bag bar and docks when B opens the bags around it; a profile saved as Shades keeps Neon 0 when the Synthwave card is clicked.
- Gunsight: with both target areas set to plated modules (Cooldowns above, the class module below), their backing plates overlapped. They now keep a 2 px gap.
- Viking and Runestone bags: the footer count and money sit 14 pixels in and the footer is 44 tall, so the numbers clear the frame line.
- Viking and Runestone pill bars: no erased corners and no rail bloom. Party and raid threat share follows your target's threat list.
- Fire: the char and heat follow the cut corners, with a glow on the slant. Ice: the rail along the chat header is gone.
- Party frames, Style tab: the Data rows (Show name, Name size and offset, Class icon and its offset, Level with its size and offset, Role tag, LOW tag) and the Extras rows (Pet slot, Portrait, PvP flag, Group leader crown) were greyed and did nothing; they now change the party row and its preview. Icon size, Raid marker and Marker offset still show greyed for the party frames.
- Viking and Runestone chat window: the tab strip (user count, General, Combat Log) now sits inside the frame lines and wears the plate's own iron edge colour and line weight, like the Console tab, instead of Synthwave red tab art. Tabs are plain straight cells that share the rules, lit tab bright, idle tab muted.
- Viking and Runestone corners: the frame brackets sit exactly on the frame line as one crisp pixel stepped corner, with no soft glow blob. The inset is four physical screen pixels at any UI scale. This also redraws the inner frame line on every Viking and Runestone plate (unit frames, panels) with crisp mirrored art.
- Viking and Runestone chat prompt: the ">" caret sits inside the frame line with the same padding as the text, and the title bar rule and label take the iron colours.
- Viking and Runestone micro menu keys and minimap: the small menu keys are crisp pixel stepped slants with a one pixel ring in the iron line colour, the minimap body is the iron plate with stepped corners and the map face steps its top corners to match, and the pet dock outline takes the iron line colour. New texture files, so this needs a full client restart, not just Reload UI.
- Ice nameplates and small plates: the black boxes at the four corners of a nameplate are gone (the plate takes the same small 1 px step as Viking and Runestone), and a nameplate no longer hangs icicles or drops snow onto its neighbours. Elsewhere the icicles, the frost band and the snow now fit the plate: no icicles under a small frame, short ones on a medium one, the full ones from a window up, a frost band that never rises past the plate and snow that falls and drifts inside it. A frame that is resized fits them again. Synthwave and every other theme draw exactly as before.
- Viking and Runestone nameplates: the black boxes at all four corners are gone. The plate takes a small 1 px step at each corner, so no fill pokes outside the stroke and the fill follows the stroke's inner corner. Synthwave and every other theme draw exactly as before.
- Viking and Runestone unit frames, party rows, panels and the Console: the same crisp plate as the chat. The frame line is a solid iron stroke with stepped corners and no glow, contents sit clear of the line and the corner steps, and the Console's square corners take the chat's corner cells. Synthwave and every other theme draw exactly as before.
- Viking and Runestone raid cells, the party pet slot, the character window (model well and gear slots), the damage meter header and scanlines, the XP tooltip, the data bar meters and every panel band: the same crisp plate. Small cells use the 2 pixel step with no corner erase, glow or soft border, dispel washes, aggro rings and down dashes follow it, and the model scene sits clear of the frame line. Synthwave and every other theme draw exactly as before.
- Viking and Runestone mail window (the inbox, the open letter and the send form): the same crisp plate as the other windows. The header, the letter cards, the pager, the keys, the money wells and the send form sit clear of the frame line. Tabs, keys, chips and cards are small stepped plates with a one pixel ring in the iron line colour, and the lit tab and the unread dots take the rune glow (gold for Viking, red for Runestone) in place of the pink and cyan neon. The close X is the one the other iron windows wear. Synthwave draws exactly as before.
- Shades, Ice, Fire and Minimalist mail window: the purple panel, card and well fills, the lavender text, the cyan accent and the pink lit tab and unread dots now follow the theme's own colours, so the window is charred in Fire, navy in Ice and Tokyo Night in Minimalist instead of Synthwave violet. Fire's hint line under an open letter is lighter, so it reads over the heat at the foot of the plate. Synthwave draws exactly as before.
- Window insides under Viking, Runestone, Shades, Ice, Fire and Minimalist: the quest, merchant, talent, reputation, currency, inspect, friends, guild, guild bank, calendar, achievement, collection, PvP, group finder, settings and /fsconfig windows no longer keep Synthwave's violet, pink and cyan inside their own plates. Rows, cards, wells, tabs, selection faces, rules and labels are drawn from the picked theme's colors, and hover and selection use its accent (Viking and Runestone: the bronze or stone, and the rune glow). Synthwave draws exactly as before.
- Viking and Runestone bags, single bag windows, bag bar and item slots: the window is the iron plate with stepped corners, and the search field, sort and close keys, item grid, footer rule, slot count (17/54) and money line sit inside the frame line and clear of the corner steps at any UI scale. Item slots and bag bar slots take the character window's small plate with a one pixel ring in the iron line colour, a flat dark well and no glow. The pointer, an open bag, a drop target and a pressed bag key light in the rune glow (gold for Viking, red for Runestone) instead of cyan or pink, with no wash over the slot, and the close X, sort arrow, search focus and bag bar LED use it too. The coin dots in the money line are flat squares. Item quality colours are unchanged. Synthwave draws exactly as before.
- Shades, Ice, Fire and Minimalist bags, bag bar and item slots: the leftover Synthwave purple, pink and cyan (coin colours, cooldown and lock edges, the bag bar fill and count, search focus) now follow the theme's own colours. A theme without glow (Minimalist, or the Glow switch off) draws flat dots and rings in place of additive glows, and Shades thins them like the rest of its glows. The bank's item slots and money line follow the same colours.
- Ice and Fire bag windows: the footer count and money (and the watched currency strip) sit above the frost band along the foot of the Ice plate and above the brightest part of the Fire heat, instead of being drawn over it. The window is 12 (Ice) or 18 (Fire) units taller under the footer; every other theme keeps the footer it had.
- Viking and Runestone game menu (Esc), console keys, tutorial tips, Battle.net toast and world refresh notice: the menu buttons are iron plates in the theme's own ground with stepped corners, a one pixel ring in the iron line colour and no glow, the label in the iron text colour, and the danger buttons (Log Out, Exit Game) told apart by a red label instead of a neon ring. The close keys, tips, toast and notice lose their pink and cyan neon and stray glow. The other themes keep the rings and ground they have, and Synthwave draws exactly as before.
- Viking and Runestone class tabs (Console tabs, Thunder Clap, shaman buffs, mana regen) and the Loss of Control alert: one iron stroke with stepped corners, no red glow ring around the RAGE tab, no blue strip under the tab, and the alert's plate, icon well and tick ring in the iron look with flat ticks (new texture file, so this needs a full client restart).
- Viking and Runestone cast bars (player, target and pet), loot rows and roll keys, alerts (item and money toasts, breath timers, the vehicle exit key) and the instance difficulty banner: the small iron plate with one stroke in the iron line colour and no neon accent. Shades, Ice, Fire and Minimalist follow their own colours on these too, with no Synthwave violet, pink, cyan or amber left on them.
- Viking and Runestone minimap, pet panel and bug report window, and every other theme on the same pieces: the minimap body, the pet panel and the bug report wear the plate's inner frame line with its corner cells, the minimap key row and tray slab stand clear of the stair and the line, and the Nameplates page preview plates wear the small iron plate. The glows these pieces drew in every theme (the map sheen, the blip and mail halos, the Gunsight frame line glows, the tape bursts, the combo pip halos, the plate preview halo) are off wherever the theme's Glow switch is off and thinner under Shades. Colours they kept from Synthwave (the bug report copy box, the plate preview, the combo pips, the data bar tooltip, the minimap rule, a pressed button in the layout editor) now follow the picked theme. Synthwave draws exactly as before.
- Last iron corner pass, every theme: the docked class shoulders draw one unbroken stepped stroke at their top left under Viking, Runestone and Ice (it was two strokes side by side), the stroke rings of Ice, Fire, Viking and Runestone (cast bars, loot rows, alerts, party boxes, panels, console keys, text buttons, auras) keep their whole corner so no chunky cap is smeared along the side, Viking and Runestone text buttons ring in the iron line colour with no halo (the halo is a third in Shades), the iron plates are one stroke with no inner ring, the console keys' amber (procs and quests) is the theme's gold in a picked theme, and the party and raid rail glow is a third in Shades instead of a bright blob. Synthwave draws exactly as before.
- Viking and Runestone pet panel: the portrait chip and the end buttons no longer sit in the stepped corner cells or on the frame line. The panel is 2 px wider and 3 px taller under these two themes (the dock chrome follows), the chip is the small iron plate with a one stroke edge that still turns red when the pet is low, and the ten pet buttons wear the same small key plate as every other bar. Every other theme keeps the 348 by 68 panel exactly.
- Gunsight panels and tags: the target info box, the two tapes, the cast tile, the KICK tab, the proc icon plates and the My buffs panel no longer keep Synthwave's violet fill under Shades, Ice, Fire, Minimalist, Viking and Runestone; they take the theme's own dark. Under Viking, Runestone and Ice the level, health and target of target tags, the class badge, the cast tile and the KICK tab are small stepped plates (a 2 pixel step) instead of black octagons, still outlined in the box's pink, steel or red; the proc icon ring keeps its whole corner. Under Viking and Runestone the class module plate is the iron plate in the line colour with no cyan glow. Synthwave draws exactly as before.
- Every theme, last pass: the class shoulder's halo follows the corner under Ice (it showed bare terrain in the stair's notches) and Fire (it painted a lit triangle over the square corner); the CAST tab is a small iron plate under Viking and Runestone, not a slanted tab; the chunky corner ears on Ice's small plates (mail keys, the message box, cargo slots, bag slots and their highlight) are gone because a plate's ring is sliced past the whole of its corner under every stair and blade theme; the layout editor's pet handle is the size of the pet panel (350 by 71 under Viking and Runestone); the pet panel's iron insets are physical pixels, so they hold at any screen height; the layout editor's DONE button is the small stepped plate under Viking, Runestone and Ice; and the Shades party box glow is a third of the plain one like the rest of its glows. Synthwave draws exactly as before. New texture, so this needs a full client restart.
- Every theme, ring and glow follow-up: the outlines of the combat HUD tiles, the shaman module's head plate, the buff and mana regen chips, the minimap outline, the aggro rings and the XP tooltip border are sliced past the whole of their corner under Ice, Fire, Viking and Runestone, so no bright ear sticks out of a small plate there; and under Shades the halos of the Thunder Clap, buff and mana regen tabs, the ammo tab, the totem keys, the bag keys, the pet panel (its dock halo and its red low health edge), the raid cell edges, the tracker keys and the Gunsight dots are a third of the plain strength like the rest of its glows. Synthwave draws exactly as before.
- Fire, live fixes: the heat wash reaches both sides of every panel (it stopped 6 px short and left dark bands), and it and the charred tile are softer so they no longer read as an orange slab and bubbles behind text; the corner glint dots are gone from panels; nameplates take the small corner step (no black wedges at their ends); the Console's slant by the key tab no longer draws a dark box; the Console's top glow no longer runs across the class shoulder tabs (the rim flicker lit the gap patch under them); and the damage meter border is the theme's orange line. Synthwave draws exactly as before.
- Fire theme review (ember): nameplates have their own small heat and cracks that stay inside the plate, with no embers and no corner glints, instead of flames towering over a 25 px plate. On every Fire plate the heat and cracks now also stay inside the frame after a resize. Cracks are dimmer and shorter so they stay off chat lines and tooltip text, and the Console keeps them to a short band along its foot. Corner glints show only on large plates (the Console, the chat window, big panels), not on small ones like the tooltip. The Console's screws are gone (they left a dark notch at the bottom left), its bottom right corner is heat orange instead of a black triangle, and its outer halo is half as strong. The chat border is the theme's orange line like the Console and tooltip. No new textures.
- Friendly colour (nameplates and unit frames): friendly health now uses a green that reads as friendly in every theme. Viking, Runestone and Ice drew it salmon, salmon and white, and Fire cream. Synthwave, Shades and Minimalist keep their colours. It is its own theme colour, so Your colors gets a green too.
- Fire totem presets: the two preset cells follow the theme (amber and red) until you pick a colour for them, and a colour you picked stays. The other themes keep cyan and pink.
- Minimalist and Shades, glow and motion review: Minimalist now draws no glow and no motion anywhere. The cast bars (player, pet, target tapes) play their calm run with no caret glow, no burst and no outline flare, the laser rail loses the lit dot at its tip, and the incoming heal edge, the party dispel halo (the box edge still takes the dispel colour), the raid cell tick halo and the Console screw heads are gone; the chat social tab keeps no lit scanlines. Shades draws every glow at its own third strength: the cast bar caret glow, burst, lock in and hold glows, the class icon halo, the incoming heal edge, the dispel halo, the raid tick halo, the XP bar head glow and its chase, the chat tab and social tab glows and the prompt caret glow. Synthwave and every other theme draw exactly as before.
- Viking and Runestone review pass: the AddOns list checkboxes under Runestone were red (the rune glow, which reads as an error); a lit box now wears the plate's own line and the accent, and a failed addon row and a Reload tag keep the one red every theme has. The pet dock chrome is made again at the new size after a resolution or UI scale change (its iron insets are physical pixels, so the rim fell short of the panel or past it). The small additive glows the iron plates draw none of (the ammo tab LED, the heal tips on the player, target and party bars, the raid tick halo, the shaman head glow, the config power button) are muted. The minimap, data bar and XP bar rails and tooltip, tracker, chat tabs, prompt header and bar, damage meter, loot, alerts, popups, instance banner and bug report no longer draw their rules, key text and labels in the mana blue: they take the iron accent (pale stone in Runestone, bronze in Viking). Bar fills keep the mana blue. Synthwave and every other theme draw exactly as before.
- Viking and Runestone party rows with a flat, LED, slant, chevron or stock bar look: the bars sat 2.7 pixels from the plate's inner frame line, so an LED strip ran against the bottom lines and the corner foot. The pair now sits 9 physical pixels in (4 clear of the line, the room the sides have) and the row is that much taller; the laser rails keep their room. The class tile ring takes the iron line instead of the mana blue, and the power type tints are the plate palette's own muted red (rage), gold (energy) and soft green (hunter pet happiness) in place of crimson, pure yellow and neon green. Synthwave and every other theme draw exactly as before.

## 1.0.0-beta.6 (2026-11-25)

A rebuilt /fsconfig with search, tabs and a power button for every module, a page for nearly every frame, six new class tabs, and a better layout editor.

### New
- /fsconfig, rebuilt:
  - Pages sit in four groups down the left (Frames, Screen, Panels, General), and most have tabs across the top. Sections fold shut and long ones run in two columns.
  - Search box at the top: type part of a setting's name or its ? tip and press Enter. The page opens, the section unfolds and the row is outlined. "changed only" lists everything you have changed from the default, on every page.
  - A pink dot marks what you changed, on the row, its section, its tab and its page, with a small reset arrow on the row. The row's ? tip names the default.
  - Drag the corner to resize the window (780 by 560 up to 1600 by 1000). Its size and place are remembered.
  - Click a slider's number to type a value: Enter or Tab sets it, Esc puts it back.
  - A setting that needs another one is dimmed, and its ? says which to turn on.
  - Footer: Reload UI (with a count of what is waiting for it), Reset page (asks first, only touches the page you are on) and Close.
  - Point at a setting and the frame it changes is outlined on screen. Profiles, Window has a switch to turn that off.
  - A power button on every module's row on the left, and a Modules page that lists them all. Off, the game's own frame or window takes over after a Reload UI; Nameplates turns off at once. Profiles has an ALL ON button for the profile you are in.
  - Which modules are on belongs to the profile. A new profile starts with every module on, Copy from brings the other profile's switches along, and Reset turns every module on. Switching, copying or resetting a profile that turns a module on or off prints one line in chat saying how many modules wait for a reload; the Reload UI button in /fsconfig counts them and lights up. A profile that had "STUwave nameplates" turned off keeps it off.
  - Profiles: Export this profile makes a string you can copy, and Import a profile reads one into a new profile. It never writes over a profile you have. An export can hold your settings, your frame positions or both, and it carries which modules are on; Import can give the new profile those module switches (a box in the dialog, off unless you tick it).
  - Footer: EDIT LAYOUT opens the layout editor, and Done brings you back to the page you were on.
  - Hidden frames still show while you point at their settings: a sample party, raid, pet, player, target, focus or boss frame at its place, sample debuffs in the Gunsight's upper and lower areas, and sample Next cast, Soul shard and buff reminder tiles. Class alerts and proc markers play on a loop at their real timing, with a Test button in their section to tune the scale. A class with no alert of its own tests a STAY RAD sample.
  - A PROFILE picker at the top right of the window swaps the profile in use from any page. It lists your profiles and does what Profiles, Profile in use does, so a profile that turns modules on or off lights Reload UI and says so once in chat. New, copy, rename, delete and reset stay on the Profiles page.
- Pages and tabs for what had no settings before:
  - Unit Frames: hand the player, target, focus or boss frame back to the game one at a time (STUwave frames, then Reload UI), without turning off party, raid or the Gunsight. Show or hide the focus and boss frames, and a Style tab for player, target, focus and boss: bar looks (cut, laser, flat, LED, slant, chevron or the game's own), bar heights, text formats, elite and rare mark, target of target, combat icon, portrait, a cast bar on the frame, PvP flag, leader crown and an aggro ring.
  - Party frames and Raid frames: a Style tab each, with a preview. Width, bar heights and looks, text formats, background opacity, markers for your heals over time and for debuffs you can remove, an aggro ring with the share of threat (off until you turn it on), and (party) a tray of cleansable debuffs and missing buffs. Raid frames also get Scale, Group columns or Grid, Frames per row and Sort by.
  - Pet bar: Style, Hunter and Warlock tabs. Size, text, looks, background opacity, a cast bar for the pet, Wider or Leave the gap when the cast bar is hidden, and a Hunter happiness dot.
  - Nameplates: Size, Text, Parts and Friendly tabs, each with a preview of the plates. Plate width, health, power and cast bar heights, name size, level, health text, quest marker, auras row, raid marker, and friendly plates as the same as enemy, smaller or off.
  - Roles: tabs for Tank, Healer, Melee and Ranged. Auto picks your role from your group role, then your talents, then your class. Turn on threat colours for your role's plates, with optional Aggro % or Lead text, an alert when you lose aggro (tank) or a mob turns to you (healer), a warning when you near the tank's threat (melee, ranged) and a dim for a target out of range. Each alert and sound has an off switch.
  - Class modules: Background and Border switches for the module plate, Opacity, and an Alert scale for the Warrior and Druid alerts. A tab per class: Priest Show, Hunter low ammo warning, the four Warlock cues, the three Warrior alerts.
  - Addon tabs: every class tab on one page, with a strip of the nine classes.
  - Chat: window width and height, background opacity, line tint strength, a switch and colour for each kind of line, and a Raid kind.
  - Minimap: width, height and scale. Quest tracker: scale, opacity, background opacity and Height. Bags: a switch for the bag bar's right click.
- Six new class tabs on the Console, beside the ones you have:
  - Druid: the forms you know (Bear, Cat, Travel, Aquatic, Moonkin), the one you are in lit, and an optional caster form button.
  - Hunter: one button for each pet you can call, with optional Revive Pet and Dismiss Pet. It shows once you can call two or more pets.
  - Mage: a portals and teleports tab with rune counts, and a food and water tab with the count you carry.
  - Rogue: a button for each poison, then Main hand or Off hand to apply it, the time left and charges on each weapon, and a pulse when a hand has none.
  - Warlock: a summon demon tab, the demon you have out lit, and Soul Shard counts.
- Layout editor (/fsedit):
  - A grid shows while you edit, lined up with where a piece snaps. A Show grid switch sits in the top panel and on the Layout page.
  - Pick a piece and its X and Y show in boxes. Type an exact position (px or grid steps) and press Enter.
  - Right click a piece for a menu: Settings (opens that piece's page), Set position and Reset position.
  - The chat has a corner handle that resizes it, and the Chat page's Width and Height follow.
- Data bar page: choose which segments show, reorder them with the arrows and rename each one (up to 10 letters). New REP and PROF segments. Click DUR, GOLD, REP, TIME, PROF or BAGS on the bar to open its window (after combat).
- Bags: right click a quiver, ammo pouch or soul bag in the bag bar to open only that bag, in a window of its own.
- Party and raid frames keep showing debuffs you can remove, your heal over time markers and the debuff border during a fight.

### Changes
- Right click on a piece in /fsedit opens a menu. Reset position is in it; it no longer resets at once. The panel on top reads EDIT MODE.
- Settings moved to the page of the thing they change. The mana regen effects sit inside the Mana regen section. Mana regen, Ammo tab, Icon style (spell icons), the Thunder Clap tab, Totem presets and the Shaman buff tab are on Addon tabs. Background grid and the micro menu icon style are on Action bars. Professions panel is on Window skins. STUwave nameplates is on Nameplates, Parts. Show party frames and Show raid frames are on their own pages.
- The Move and Reset position rows for the party and raid frames are gone from their pages. Use /fsedit, or EDIT LAYOUT on the Layout page.
- Priest: "Right side shows" is now Show on Class modules, Priest, with Auto, Spirit Tap and Inner Fire, Prayer of Mending and Nothing. The Inner Fire reminder reads "Pulse Inner Fire when it is missing".
- The Class module background slider is now Opacity on Class modules, General, next to the Background and Border switches.
- A healer can show missing health ("-880") on the party frames instead of the percent: Roles, Healer, Health text, or Party frames, Style, Text.
- Plate threat colours can follow your role (off until you turn them on under Roles). A tank sees cyan on you, amber slipping and pink off you; damage dealers see pink on you, amber close and cyan safe.
- The settings window opens larger (960 by 640).
- The data bar's MEM and CPU segments start off. Turn them on under Data bar.
- Quest tracker Height sets the height of the tracker in the game's Edit Mode layout, so move it once in /fsedit first. Width stays fixed.

### Fixes
- Slant, chevron and LED bar looks fill the bar instead of smearing.
- Laser bars: the glowing point grows with the bar height on party, raid and pet frames.
- Shaman buff tab: the shield tile keeps tracking in a fight, and the imbue tile follows an imbue you cancel mid fight (or shows it cannot tell, never a stale one).
- What you hide with the quick keys (quest tracker, chat) and the chat tab you were on stay that way after a reload.
- Nameplate Aggro % and Lead no longer read 0% on mobs that are not fighting you.
- Pet cast bar: the timer fits whole.
- A few notices that only meant something to us no longer print in chat.
- Druid: with the shapeshift tab on, the stance bar no longer draws the same forms a second time.
- The quest timer drawer under the minimap follows the minimap's scale, and sits under the game's own map when ours is off.
- With the Minimap module off, the STU key is not lost: a STUwave button sits on the rim of the game's own minimap, drawn like every other addon's button (the game's gold ring and dark disc around the STUwave logo). Click it to open the settings, drag it round the rim to move it (the place is saved in the profile). Other addons' minimap buttons stay where they were.

## 1.0.0-beta.5.2 (2026-11-24)

Smoother frames while moving, a Forever STUwave button in the game menu, and a way to send a stutter report.

### New
- Game menu: a Forever STUwave button sits right above AddOns. One click closes the menu and opens /fsconfig.
- /fsperf: if the game still stutters, type `/fsperf`, play for a minute, then `/fsbug stutter` and send the report. It saves the slow frames and what fired in them. `/fsperf on` (then /reload) adds per addon CPU detail; `/fsperf off` (then /reload) turns it back off. It is off by default. See docs/TESTING.md.

### Fixes
- Fewer stutters every few seconds while running around. The data bar was reading addon memory every second and the CPU rate every frame, and each read was a felt hitch; it now reads memory every 5 minutes and the CPU rate every 10 seconds.
- Fewer stutters on busy events: action bars, nameplates, unit frames, the Shaman shock discs and every class module now fold bursts of the same event into one pass per frame and skip repeat work.
- Priest: targeting a party member no longer doubles every shield and Mending update.
- Priest: the Inner Fire medallion arms again (it threw "Font not set" for some players).
- Prayer of Mending keeps tracking on a friend outside your party.
- Quest rewards: the Experience label stays light on the dark panel.

## 1.0.0-beta.5.1.1 (2026-11-23)

Two small fixes: tooltips over the stance and seal buttons, and the text cursor in search boxes.

### Fixes
- Warrior stance and Paladin seal and aura tooltips now open above the button, like the Thunder Clap tab's, instead of in the far corner of the screen.
- The block cursor in edit and search boxes (Auctionator's search box among them) now sits where you click or arrow to, instead of staying at the start of the line.

## 1.0.0-beta.5.1 (2026-11-21)

A Help page with pictures, an ammo counter, quest timers that work again, and STUwave checks on the quest tracker.

### New
- Ammo tab: Warriors, Hunters and Rogues carrying a bow, crossbow or gun get an LED counter on the Console showing the arrows or bullets left, in the same style as the mana regen tab: a big four digit count with an arrow or bullet beside it. It turns amber at the low ammo count and pink when you are out. Each part can be switched off on the Unit Frames page.
- The addon list shows the STU logo beside Forever STUwave.
- Help page: each class module is now a picture of the module with numbered pins and arrows pointing at every part, and the numbered lines under it. Classes sit on a row of tabs that opens on your own class, and the Druid forms and Mage specs get their own tabs inside.

### Fixes
- The open quest tracker shows the quest count again: "quests (12/40)" on the quests heading, not only on the collapsed bar.
- A finished quest objective gets a cyan STUwave check (amber when the quest is ready to turn in) in place of the game's green one, which sat on top of the tracker's line.
- Quest timers show in the LED drawer under the minimap again. This client reads timers from each quest's time limit, so the drawer had found none and left the game's own timer box up; it now also shows the quest's name and its full time limit on the gauge.
- The quest timer drawer moves down below the minimap's addon tray while the tray is open, instead of sitting under it.

## 1.0.0-beta.5 (2026-11-20)

A new Warlock module, a Help page, mail subjects that fill themselves, and a Revenge fix.

### New
- Warlock: the Grimoire replaces the Binding Circle. Your demon's pact book lights up from the bottom with its health and goes dark with rising smoke when no demon is out. Five crystals hold your soul shards. The book acts out one prompt at a time: lightning for BOLT (Shadow Trance), burning pages for FIRE (Decimation), blood for TAP, souls streaming in for REAPING (Drain Soul), and rings of light for SUMMON.
- Help page in /fsconfig: the commands, then what every piece of each class module means. It opens on your own class and any class can be picked. The ? beside your class module on the Gunsight page shows the same lines.
- Mail: the subject fills itself with the first attached item (and its stack count), or with the gold you are sending. It never writes over a subject you typed.

### Fixes
- Warrior: blocking no longer lights the Revenge alert while Revenge is on cooldown. The alert waits for the cooldown, and Overpower and Victory Rush get the same check.
- The Druid explanation now matches the Bear and Cat form modules.

## 1.0.0-beta.4 (2026-11-20)

Class modules for Druid, Rogue and Warlock, a reworked character window, talent scenes, and the STUwave look on almost every game window.

### New
- Class modules beside the Gunsight for the last three classes:
  - Druid: one look per form. In caster form a bramble wreath times your Thorns, and a flower over it shows your heals over time: the rose is Rejuvenation and counts down as a clockwise sweep, the seven petals and the leaves are Regrowth and a petal falls on each heal, with the seconds left beside the wreath. The flower follows the friend you target, or you. In Bear form a roaring bear head tracks Demoralizing Roar. In Cat form a lion paw rakes your combo points into a hide, with a gold FINISH at five. A Clearcasting alert above the character shows the free cast for your form (Maul, Shred or a spell) and drains over 15 s, amber for the last 3.
  - Rogue: a dagger fan for combo points, a Slice and Dice rail and an energy rail. Combo pips also show under the target plate and on the target nameplate.
  - Warlock: the Binding Circle for shards, your demon and one cue.
- Warrior: power up alerts for Overpower, Revenge and Victory Rush, with strike windows under the helms, and a Thunder Clap tab beside the stances.
- Class modules hide parts you have not learned yet. A ? on the Gunsight page explains each class.
- Character window rework: name, race, class and level in one row, a model well with a backdrop from your main talent tree, a glyph per page in the header, a side pane toggle, item level, durability and repair chips, and every page (reputation ladders, currency caps, skills, PvP, statistics) restyled.
- Talents: an animated scene behind every talent tree, three per class.
- Inspect: item level difference on each slot and in the footer.
- Window skins: bags, bank, guild bank, mail, vendor, auction house (Auctionator tabs too), quests, gossip, trainer, professions, trade, loot and rolls, world map, flight map, calendar, achievements, collections, settings, keybindings, addon list, social, guild, LFG, PvP, dressing room and more.
- Reputation: hovering a faction shows its numbers in the middle of the ladder.
- Dialog text plays fast by default; normal or instant on the Unit Frames page.
- Gossip and quest rows show new, in progress and ready chips.
- Minimap: one panel with lit keys, the STU key in place of the gear, an addon tray and a coordinate tag.
- Micro bar: keys, gaps and the edges are evenly spaced, and the row end keys follow the slant.
- Chat key: the first five times you minimise chat, its tip says where chat went.

### Fixes
- Opening the character window no longer gets slower each time.
- Using an item from your bags after a bank visit is no longer blocked.
- Opening the bank from a banker's chat no longer taints the bank.
- Quest reward tooltips show again, and rewards keep their quality colour.
- Lower memory use from weapon tooltip reads and the XP bar.

### Known issues
- The Druid, Rogue and Warlock modules are new and lightly tested in game. Reports welcome.

## 1.0.0-beta.3 (2026-11-10)

A new Paladin module, our own raid frames, a damage meter skin, and chat and data bar polish.

### New
- Paladin: the class module is redrawn. The left side is a wax seal with your active seal's emblem pressed in; the wax drains from the top as the seal runs out and cracks amber in its last 3 seconds. The right side is a holy warhammer that is your Judgement cooldown: it fills with the seal's colour from the pommel up while a soft column of light charges it, glows and breathes when ready, and slams face first into the ground when you judge (flash, pillar of light, shockwaves, debris). A rune burns into the ground for as long as your Judgement lasts on the target.
- Raid frames: our own raid grid, in the party seat by default, with its own movable seat in the layout editor and a preview grid while editing.
- Priest: Spirit Tap and Inner Fire medallions on the right side of the class module, with a setting.
- Shaman: Fire Nova gets its own flame disc under the shock disc, counting down its cooldown.
- Damage meter: the game's damage meter wears the STUwave panel, with gauge rows coloured per class.
- Chat: guild, party and whisper lines get a faint band in their tag colour. A switch turns it off.
- Data bar: hover DUR for each equipped piece's durability, and GOLD for the gold on every character.
- Character snapshot: an account-wide snapshot of each character (gear with stats, bags and bank, professions, quests, currencies, reputations) for tools outside the game. See docs/EXPORT.md. Settings, Profiles, Saved data turns it off.

### Fixes
- Raid target markers show on nameplates again.
- The chat window fits whole lines, so the top message is never cut in half.
- The game's taint log is turned on at login, so a blocked action can be traced from the log.

### Known issues
- Using an item from your bags is sometimes still blocked with "forever-stuwave has been blocked from an action". Use the item from an action bar until this is fixed.
- The Paladin module is new and lightly tested in game. Reports welcome.

## 1.0.0-beta.2 (2026-11-08)

Class modules for four more classes, Questie support, and a round of minimap and HUD polish.

### New
- Class modules beside the Gunsight for Warrior, Priest, Mage and Hunter:
  - Warrior: a roaring helm with a rune ring for Battle Shout and Demoralizing Shout. A missing shout in combat or on an attackable target pulses its runes and glows the helm amber. Left click a helm to shout.
  - Priest: a round frost shield follows your Power Word: Shield (absorb light, Weakened Soul rim, click to shield), with Prayer of Mending beads and a party strip for the shields you keep on others.
  - Mage: a spec piece (Frost snowflake with Fingers of Frost, Arcane sigil with Arcane Blast stacks, Fire flame with Scorch stacks and the Fire Blast comet) and a ward for Ice Barrier or Mana Shield, click to cast.
  - Hunter: a lock-on scope with the auto shot swing on its rim, a gold plant zone for the last half second of the swing, range bands around your target, and a trap tracker.
- Class module background: a dark plate with the party box border behind the class module, so it reads on bright ground. "Class module background" on the Gunsight HUD page sets its opacity; 0 turns it off.
- Questie support:
  - Questie's quest tracker wears the STUwave panel (turn on its background in Questie's tracker options), and "STUwave" is offered in Questie's font pickers.
  - Questie's quest icon shows beside the STUwave target frame, and on STUwave nameplates it sits just left of the health bar. Our own "!" steps aside while Questie's nameplate icons are on.
  - The layout editor leaves the tracker alone while Questie's tracker is in use.
- "STUwave nameplates" switch (Unit Frames, Nameplates): turn our plates off to use the game's own. Applies live.
- A Settings key on the minimap opens the STUwave settings window.
- Hover the time on the data bar to see local and realm time.

### Changes
- Shaman: the shock tracker is a carved rune disc with a lightning rune, raised level with the totem heads. The zig-zag line under the poles is gone.
- The minimap shows coordinates only, in the bezel row beside the keys. The time lives on the data bar.

### Fixes
- The nameplate quest "!" no longer shows on players who share your quest.
- The quest timer keeps the game's own timer when the drawer has nothing to show.
- Tracker quest markers no longer blow up during the add animation.
- The error log records every blocked action with the addon blamed.

### Known issues
- Using an item from your bags is sometimes blocked with "forever-stuwave has been blocked from an action". Use the item from an action bar until this is fixed.
- The Hunter, Mage and Priest modules are new and lightly tested in game. Reports welcome.

## 1.0.0-beta.1 (2026-11-05)

First build for the WoW Forever release client. Beta until 1.0, which ships with the CurseForge listing.

### Release client
- Targets the release client: the `_forever_` folder and `Wow.exe`, interface 16001.
- Panel skins skip forbidden frames, so login no longer throws on one.
- The Shaman buff tab no longer warns "a combat state slot cannot be located" at login with no weapon imbue up.
- Reloads go through a secure `/reload` button, since this client blocks reloads started by addon code. The settings window's Reload button works again; `/fsreload` now points you to `/reload`.

### New
- Character snapshot: a silent per-character record (level, stats, professions, talents) in the `ForeverSTUwaveExport` saved variable, with an off switch. See [docs/EXPORT.md](docs/EXPORT.md).
- After a level up, an optional "Reload to save" button writes the snapshot to disk. It is off by default; turn it on with "Reload button after level up" on the Profiles page.
- The objectives tracker moves in the layout editor (`/fsedit`, or Layout in settings). The position is saved in Blizzard's Edit Mode layout; if a preset layout (Modern or Classic) is active, the first move copies it to an account layout named "STUwave".
- Two new keys on the console's shoulder: Quests opens or collapses the quest tracker, Chat opens or minimises the chat. While a key is on screen, its closed tracker or chat draws nothing at all. Both keys stay with the HUD off.
- Nameplate quest marker: an amber "!" on a mob your quests need, including classic quests the game's own check misses.

### Skins
- Close and text buttons: one STUwave X and one text button style across panels, popups, the Game Menu and the Looking For Group window.
- A shared scroll bar skin on every skinned panel.
- Looking For Group window skin.
- Cooldowns draw as a violet fill that recedes upward.
- Bag slots are ringed by item quality, with a dark violet ring on empty and Common slots.
- Quest timers hang under the minimap as a STUwave drawer: an LED countdown and a draining gauge per timer, cyan, then amber under a minute and pink under 15 seconds. The game's own timer window is hidden while it is on (switch: "Quest timer under the minimap").
- An opened mail letter gets its own panel instead of floating as bare text.
- The group finder eye sits beside the minimap on a STUwave key, drawn as our own neon eye that pulses while you are queued.
- The loss of control alert (stuns, fears, silences) is the Gunsight jam: target brackets snap closed on the spell icon, a ring of ticks runs down with the effect, and the word and seconds sit centred on a plate under it. The colour follows the effect type. The snap in has its own switch.
- Objectives tracker: one STUwave header reading the quest count, "quests (12/20)", with the chat's minus to collapse it; collapsed, it is a small bar you click anywhere to open. STUwave quest markers with hover and pressed looks.
- The "World refresh in N Minutes" notice is a STUwave panel.
- Tutorial tips and the Battle.net friend toast are STUwave panels.

### Fixes
- Buff reminders show when a buff is removed in combat.
- Target Debuffs can keep a fallen-off debuff as a red reapply reminder (on by default).
- The character snapshot keeps the last real stats when a logout or reload reads them all as 0.
- Long quest text in the map's quest log no longer shows through the rewards box.
- Chatting in a battleground no longer throws an error or repeats "players have joined the battle". Inside a match the chat tags fall back to the game's own look.
- The target's health and power bars no longer come up short under a long name.
- Player names and class badges on the unit frames no longer throw errors in a battleground.

### Known issues
- A bag item clicked in combat was blocked once (ADDON_ACTION_FORBIDDEN on UseContainerItem). The cause is not found yet. Keep potions on an action bar.
- The spellbook and the character window still show stock Blizzard art (the spellbook title is also cut off). Skins for both are next.
