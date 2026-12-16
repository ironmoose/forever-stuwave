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
        tip = "Everything mirrors round your character and the bottom of the screen stays clear. Each side is a wing: bar 1 "
            .. "with bar 3 under it on the left, bar 2 with bar 4 under it on the right (bars 3 and 4 show on mouseover or in "
            .. "combat), your party above the left wing and your focus and target's target above the right. Your class tabs "
            .. "float as mini strips under your character, between the wings. Short chat, no quick keys.",
        bars = "split", hub = false,
        pieces = { keys = "hidden" },
        tabs = { detach = "all", look = "mini" },
        settings = {
            ["chat.h"] = 225,
            -- the wings: 44 px keys in two rows of six (Split builds 60), and a smaller pair of rows under each
            ["actionbars.bar.1.size"] = 44, ["actionbars.bar.1.gap"] = 4,
            ["actionbars.bar.2.size"] = 44, ["actionbars.bar.2.gap"] = 4,
            ["actionbars.bar.3.on"] = true, ["actionbars.bar.4.on"] = true,
            ["actionbars.bar.3.size"] = 34, ["actionbars.bar.3.gap"] = 4, ["actionbars.bar.3.per"] = 6,
            ["actionbars.bar.4.size"] = 34, ["actionbars.bar.4.gap"] = 4, ["actionbars.bar.4.per"] = 6,
            ["actionbars.bar.3.idle"] = false, ["actionbars.bar.4.idle"] = false,
            ["actionbars.bar.3.plate"] = false, ["actionbars.bar.4.plate"] = false,
        },
        -- The Gunsight rails run x 1010 to 1064 (left) and 1496 to 1550 (right), y 636 to 978. Each wing stands just outside
        -- its rail, level with the rails' lower half; its small rows hang under it, centred on it. GUESS, from the harness.
        barSeats = {
            [1] = { right = 1000, top = 870 },
            [2] = { left = 1560, top = 870 },
            [3] = { cx = 858, top = 982 },
            [4] = { cx = 1702, top = 982 },
        },
        seats = TabSeats({
            chat = CHAT_SHORT,
            party = { right = 1000, bottom = 856 },     -- above the left wing
            focus = { left = 1560, bottom = 856 },      -- above the right wing, target's target on top of it
            tot = { left = 1560, bottom = 784 },
            stance = { cx = 1280, top = 1052 },         -- under the tab row
        }, { x = 1064, y = 400 }, { x = 1326.5, y = 400 }, { x = 1406.5, y = 400 }),     -- GUESS: the mini strips centred
        -- under the character, their bottoms at screen y 1040
    },
    {
        key = "classic", label = "Classic", ship = true,
        tip = "The layout of the original game. Your frame and your target's frame in the top left corner, your party and "
            .. "raid frames down the left side under them, two rows of bars at the bottom centre with your class tabs as "
            .. "plain buttons above them, two always on bar columns on the right edge, the chat in the bottom left, the "
            .. "minimap and quest list in the top right. No quick keys.",
        bars = "side", hub = false,
        pieces = { keys = "hidden" },
        tabs = { detach = "all", look = "buttons" },
        settings = {
            ["chat.h"] = 289,
            -- bars 1 and 2: two rows of 40 px flat keys at the bottom centre, both always up
            ["actionbars.bar.1.size"] = 40, ["actionbars.bar.1.look"] = "minimal",
            ["actionbars.bar.2.size"] = 40, ["actionbars.bar.2.look"] = "minimal", ["actionbars.bar.2.per"] = 12,
            ["actionbars.bar.2.edge"] = "B", ["actionbars.bar.2.idle"] = true, ["actionbars.bar.2.combat"] = true,
            -- bars 3 and 4: the two right edge columns, always up as they were
            ["actionbars.bar.3.look"] = "minimal", ["actionbars.bar.3.idle"] = true, ["actionbars.bar.3.combat"] = true,
            ["actionbars.bar.4.look"] = "minimal", ["actionbars.bar.4.idle"] = true, ["actionbars.bar.4.combat"] = true,
            ["actionbars.bar.4.edge"] = "R",
        },
        -- The columns stand under the quest list (its bottom at screen y 498), the outer one on the screen edge.
        barSeats = {
            [1] = { cx = 1280, top = 1332 },
            [2] = { cx = 1280, top = 1288 },
            [3] = { right = 2536, top = 506 },
            [4] = { right = 2490, top = 506 },
        },
        -- The player and target corners are already the original game's (top left). Party and raid go down the left side
        -- under them; the class tab buttons stand on bar 2's left edge. GUESS.
        seats = TabSeats({
            chat = CHAT_MEDIUM,
            party = { left = 20, top = 200 },
            raid5 = { left = 20, top = 200 }, raid10 = { left = 20, top = 200 }, raid15 = { left = 20, top = 200 },
            raid20 = { left = 20, top = 200 }, raid25 = { left = 20, top = 200 }, raid40 = { left = 20, top = 200 },
        }, { x = 1018, y = 158 }, { x = 1374, y = 158 }, { x = 1471, y = 158 }),
    },
    {
        key = "floating", label = "Floating", ship = true,
        tip = "A see-through interface that gets out of the way. Every background drops to glass (40%), the chat and the "
            .. "quest list fade back, and the three flat bar rows stay hidden until you fight or point at them, so the world "
            .. "shows through. Your class tabs float on their own as framed strips above the bars; move each one in the "
            .. "layout editor.",
        bars = "minimal", hub = false,
        pieces = { keys = "hidden" },
        tabs = { detach = "all", look = "framed" },
        settings = {
            ["chat.h"] = 289,
            ["bg.all"] = 40,                -- every background part at 40% unless the player gave a part its own value
            ["chat.bgAlpha"] = 30,
            ["tracker.alpha"] = 70,
            -- every bar row out of sight until combat or the mouse (the minimal preset keeps bars 1 and 2 up)
            ["actionbars.bar.1.idle"] = false, ["actionbars.bar.2.idle"] = false,
        },
        -- Seats chosen on the mockup (GUESS): the totem tab (349.6 wide) above bar 1, the imbue and shield tab (92.8 wide) and
        -- the regen box one 16 px gap apart to its right, on the half pixel the layout saves to.
        seats = TabSeats({ chat = CHAT_MEDIUM }, { x = 1018, y = 225 }, { x = 1383.5, y = 225 }, { x = 1492.5, y = 225 }),
    },
}
