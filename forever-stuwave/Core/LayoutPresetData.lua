-- Forever STUwave: Layout preset data
-- FS.LayoutPresetData: the whole screen layouts the Layouts page of /fsconfig offers (Core/LayoutPresets.lua is the engine that
-- applies them). A preset is DATA: adding one is adding a table here, nothing else. Everything is in design px (2560 x 1440).
--
--   key, label, tip   the id, the name on the page and its one line `?` description (no dashes, plain words)
--   ship              false keeps a preset out of the page while it stays in this file and applies by key; absent is true
--   bars              a built bar preset (BarLayout.PRESETS): hub, low, split, side or minimal; absent is hub
--   hub               true or false after the bar preset has run; absent leaves what the bar preset wrote
--   pieces            { keys = "hidden" }: where the hub's pieces go while it is off (BarLayout.PIECES)
--   tabs              the class tabs (ClassTabs.lua): hide = "all" or a list of tab keys, keep = a list left out of hide, detach =
--                     "all" or a list, look = framed | buttons | mini for every detached tab, looks = { [key] = look }
--   settings          { [key] = value }: plain settings, each key must have a registered default of the same type
--   barSeats          { [n] = spec }: where bar n stands, for a bar the bar preset turns on
--   seats             { [id] = spec }: where a frame stands (the ids of FS.Layout and the loose class tabs `classtab_<key>`)
--
-- A seat spec is either { x = , y = } (the layout entry's own numbers, what /fsedit saves) or a rect in screen px counted from the
-- top left of the 2560 x 1440 screen: one of left, cx, right with one of top, cy, bottom (the frame's own size, from its layout
-- entry, does the rest). The chat takes the raw form, because its size is a setting the entry only follows afterwards.
--
-- Owned: the engine puts back to the default every setting and seat any preset here names (and every bar, piece and class tab
-- setting) before it applies one, so applying a layout over another one leaves nothing of the first. A setting or a seat no preset
-- names is the player's and is never touched. Optional frames (party, boss, focus, pet, stance bar) are never switched off here;
-- they appear on their own in a group or an encounter, so a preset only seats them.
--
-- Every number marked GUESS below is a seat chosen on the mockup (mockups/ui-layouts-v2-2026-11-26.html), not measured in the
-- game. Move a piece in /fsedit and it is yours.

local _, FS = ...

-- Where the class tabs stand in a layout that seats them: the first tab of a class (a), a class's second tab and the ammo tab
-- (b) and the mana regen box (c), each a raw BOTTOMLEFT seat. Only one class's tabs exist at a time, so they share the slots.
-- The warrior is the one class with a second tab AND ammo, so its Thunder Clap tab takes the regen box's seat (a warrior has
-- no regen box); on b it stood on top of the ammo tab.
local function TabSeats(seats, a, b, c)
    for _, key in ipairs({ "shaman", "paladin", "warrior", "druid", "hunter", "mage", "rogue", "warlock" }) do
        seats["classtab_" .. key] = a
    end
    for _, key in ipairs({ "shamanbuff", "mageconjure", "ammo" }) do
        seats["classtab_" .. key] = b
    end
    seats.classtab_warriorclap = c
    seats.classtab_fivesecond = c
    return seats
end

-- The chat window's seat for a window `h` tall (its x stays at the shipped -923): the bottom edge of what the player sees stays
-- where it is today, so a shorter chat only gives back the space above it. Raw seat, centre anchored.
local CHAT_SHORT = { x = -923, y = -524 }     -- h 225: the visible top starts at screen y 1064 (GUESS, from the mockup)
local CHAT_MEDIUM = { x = -923, y = -492 }    -- h 289: the visible top starts at screen y 1000 (GUESS, from the mockup)

-- Healer: the group, party stack and raid grid alike, straight under the Gunsight (its rails end at screen y 978), its middle
-- on the character (x 1280), so health, target and group are one glance (the ElvUI healer idea: the group frames move in to the
-- lower middle). The party stack (294 tall) ends at 1274, just above bar 2. GUESS.
local GROUP_UNDER_CHARACTER = { cx = 1280, top = 980 }

FS.LayoutPresetData = {
    {
        key = "stuwave", label = "STUwave", ship = true,
        tip = "Today's look: the Console hub holds the bars, with the quick keys, the class tabs and the pet bar riding on it. "
            .. "The chat, the class tabs and every frame the other layouts move go back to their own seats.",
        bars = "hub", hub = true,
    },
    {
        key = "healer", label = "Healer", ship = true,
        tip = "Built for healing, everything a healer watches in one glance at the middle of the screen. Your party and raid "
            .. "frames sit right under your character, bars 1 and 2 are two rows straight under them for your heals, the tank "
            .. "(your focus) and your target's target sit left of the group and your class tabs with the mana regen box right "
            .. "of it. Bars 3 and 4 are one button wide columns on the screen edges that show on mouseover. Short chat, no "
            .. "quick keys. Turn any class tab off on the Class tabs page.",
        bars = "side", hub = false,
        pieces = { keys = "hidden" },
        tabs = { detach = "all", look = "framed" },
        settings = {
            ["chat.h"] = 225,     -- short: the full chat reaches up into the left column
            -- bar 2 is a second always on row like bar 1 (the side preset made it a mouseover column)
            ["actionbars.bar.2.per"] = 12, ["actionbars.bar.2.edge"] = "B", ["actionbars.bar.2.size"] = 44,
            ["actionbars.bar.2.idle"] = true, ["actionbars.bar.2.combat"] = true,
        },
        -- Bar 1 stands at the bottom (its top at screen y 1328, left edge x 994); bar 2 one row above it. The columns stood 48
        -- lower than built clear the chat (left) and the tracker (right); bar 3 takes the outer right edge bar 2 left.
        barSeats = {
            [2] = { left = 994, top = 1280 },
            [3] = { right = 2536, top = 506 },
            [4] = { left = 24, top = 506 },
        },
        -- GUESS: the class tabs right of the group (clear of the 485 wide raid grid, which ends at x 1523): the first tab with
        -- its bottom at screen y 1120, the second tab and the mana regen box one row under it.
        seats = TabSeats({
            chat = CHAT_SHORT,
            party = GROUP_UNDER_CHARACTER,
            raid5 = GROUP_UNDER_CHARACTER, raid10 = GROUP_UNDER_CHARACTER, raid15 = GROUP_UNDER_CHARACTER,
            raid20 = GROUP_UNDER_CHARACTER, raid25 = GROUP_UNDER_CHARACTER, raid40 = GROUP_UNDER_CHARACTER,
            -- the tank side, left of the group (clear of the raid grid's left edge at x 1037): target's target, then focus
            tot = { right = 1030, top = 980 },
            focus = { right = 1030, top = 1044 },
        }, { x = 1530, y = 320 }, { x = 1530, y = 265 }, { x = 1650, y = 265 }),
    },
    {
        key = "compact", label = "Compact", ship = true,
        tip = "Everything smaller. Three tight rows of small borderless buttons at the bottom (bars 1 and 2 always on, bar 3 "
            .. "on mouseover or in combat), slimmer party, raid and target frames, a smaller chat, minimap and quest list, no "
            .. "quick keys, and your class tabs as mini strips just above the bars. Turn any tab off on the Class tabs page.",
        bars = "low", hub = false,
        pieces = { keys = "hidden" },
        tabs = { detach = "all", look = "mini" },
        settings = {
            -- the bars: 36 px buttons, 3 apart (Low and tight builds 48 and 4), bar 2 always up
            ["actionbars.bar.1.size"] = 36, ["actionbars.bar.1.gap"] = 3,
            ["actionbars.bar.2.size"] = 36, ["actionbars.bar.2.gap"] = 3, ["actionbars.bar.2.idle"] = true,
            ["actionbars.bar.3.size"] = 36, ["actionbars.bar.3.gap"] = 3,
            -- a smaller chat window, its bottom left corner where the full one's is
            ["chat.w"] = 560, ["chat.h"] = 190,
            -- slimmer frames (defaults: party 187 wide, 9 + 9 bars; target and player 260, 16 + 16; focus 190; boss 210)
            ["bars.party.w"] = 150, ["bars.party.hpH"] = 7, ["bars.party.mpH"] = 5, ["bars.party.nameSize"] = 9,
            ["bars.party.hpTs"] = 11, ["bars.party.iconSize"] = 13, ["bars.party.levelSize"] = 7.5,
            ["bars.player.w"] = 210, ["bars.player.hpH"] = 12, ["bars.player.mpH"] = 8,
            ["bars.target.w"] = 210, ["bars.target.hpH"] = 12, ["bars.target.mpH"] = 8,
            ["bars.focus.w"] = 160, ["bars.focus.hpH"] = 12, ["bars.focus.mpH"] = 8,
            ["bars.boss.w"] = 170, ["bars.boss.hpH"] = 12, ["bars.boss.mpH"] = 8,
            ["raid.scale"] = 85,
            ["minimap.scale"] = 80,
            ["tracker.scale"] = 85,
        },
        -- the bars' left edge is x 1047.5 (12 buttons of 36 and 11 gaps of 3, centred on x 1280); the mini strips stand on
        -- one row 6 px above the third bar (its top at screen y 1256): the totems (349.6 x 28 / 38 = 258 wide), then the imbue tab, then the regen box
        -- (it has no mini look and keeps its size). GUESS, from the harness rects.
        seats = TabSeats({ chat = { x = -981.5, y = -541.5 } }, { x = 1047.5, y = 190 }, { x = 1310, y = 190 }, { x = 1390, y = 190 }),
    },
    {
        key = "wings", label = "Wings", ship = true,
        tip = "Two plated blocks of bar buttons either side of your character, set low enough to clear the Gunsight rails. "
            .. "Your class tabs float as mini strips above the blocks; turn any of them off on the Class tabs page. Short chat, no quick keys.",
        bars = "split", hub = false,
        pieces = { keys = "hidden" },
        tabs = { detach = "all", look = "mini" },
        settings = { ["chat.h"] = 225 },
        -- Split as built stands bar 1 on the left rail; both blocks dragged to screen y 1030 stand under it (the rails end at 978).
        -- The right block at x 1406 is the mirror of the left (GUESS).
        barSeats = {
            [1] = { left = 763, top = 1030 },
            [2] = { left = 1406, top = 1030 },
        },
        seats = TabSeats({
            chat = CHAT_SHORT,
            -- the stance bar (x 1120 to 1440, y 1128 to 1166) would sit under the left block's right end; stood just below it
            stance = { cx = 1280, top = 1172 },     -- GUESS
        }, { x = 763, y = 422 }, { x = 1018, y = 422 }, { x = 1701, y = 418 }),     -- GUESS: the mini strips above the left
        -- block, the regen box above the right block's right end (clear of the Gunsight right rail)
    },
    {
        key = "classic", label = "Classic", ship = true,
        tip = "A familiar stacked arrangement: two rows of flat buttons always on, a third on mouseover or in combat, and "
            .. "no plate. No quick keys, a slightly shorter chat, and your class tabs as plain buttons above the bars; turn any of "
            .. "them off on the Class tabs page.",
        bars = "minimal", hub = false,
        pieces = { keys = "hidden" },
        tabs = { detach = "all", look = "buttons" },
        settings = { ["chat.h"] = 289 },
        seats = TabSeats({ chat = CHAT_MEDIUM }, { x = 1018, y = 225 }, { x = 1374, y = 225 }, { x = 1471, y = 225 }),     -- GUESS
    },
    {
        key = "floating", label = "Floating tabs", ship = true,
        tip = "No plate at all: flat bar rows, and every class tab floats by itself as a framed strip above them (totems, "
            .. "imbue and shield, mana regen). Move each one in the layout editor.",
        bars = "minimal", hub = false,
        pieces = { keys = "hidden" },
        tabs = { detach = "all", look = "framed" },
        settings = { ["chat.h"] = 289 },
        -- Seats chosen on the mockup (GUESS): the totem tab (349.6 wide) above bar 1, the imbue and shield tab (92.8 wide) and
        -- the regen box one 16 px gap apart to its right, on the half pixel the layout saves to.
        seats = TabSeats({ chat = CHAT_MEDIUM }, { x = 1018, y = 225 }, { x = 1383.5, y = 225 }, { x = 1492.5, y = 225 }),
    },
}
