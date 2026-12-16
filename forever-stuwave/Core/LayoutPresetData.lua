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
-- lower middle). The party stack (294 tall) ends at 1274, just above the class tab row. GUESS.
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
        tip = "For healing. Your party and raid frames sit right under your character, so the group, your target and you are "
            .. "one glance. Bar 1 runs along the bottom and the other bars are one button wide columns on the screen edges that "
            .. "show on mouseover. Short chat and no quick keys. Your class tabs float as framed strips just above bar 1; turn any of them off "
            .. "on the Class tabs page.",
        bars = "side", hub = false,
        pieces = { keys = "hidden" },
        tabs = { detach = "all", look = "framed" },
        settings = { ["chat.h"] = 225 },     -- short: the full chat reaches up into the left column
        -- Side columns as built sit on the chat (left) and the tracker (right); stood 48 lower they clear both. The right
        -- column pair keeps the 6 px between columns and the 24 px edge margin of BarLayout.
        barSeats = {
            [2] = { right = 2536, top = 506 },
            [3] = { right = 2490, top = 506 },
            [4] = { left = 24, top = 506 },
        },
        -- GUESS: the tabs in one row 8 px above bar 1 (its top at screen y 1328), from its left edge (x 994), so they clear the
        -- party stack above them.
        seats = TabSeats({
            chat = CHAT_SHORT,
            party = GROUP_UNDER_CHARACTER,
            raid5 = GROUP_UNDER_CHARACTER, raid10 = GROUP_UNDER_CHARACTER, raid15 = GROUP_UNDER_CHARACTER,
            raid20 = GROUP_UNDER_CHARACTER, raid25 = GROUP_UNDER_CHARACTER, raid40 = GROUP_UNDER_CHARACTER,
        }, { x = 994, y = 120 }, { x = 1359.5, y = 120 }, { x = 1468.5, y = 120 }),
    },
    {
        key = "compact", label = "Compact", ship = true,
        tip = "Everything low. One borderless row of bar 1, bars 2 and 3 fading in on mouseover or in combat, a short chat, "
            .. "and no quick keys. Your class tabs float as framed strips above the bars; turn any of them off on the Class tabs page.",
        bars = "low", hub = false,
        pieces = { keys = "hidden" },
        tabs = { detach = "all", look = "framed" },
        settings = { ["chat.h"] = 225 },
        -- GUESS: one row 8 px above the third bar (its top at screen y 1220), starting at the bars' left edge (x 970).
        seats = TabSeats({ chat = CHAT_SHORT }, { x = 970, y = 228 }, { x = 1335.5, y = 228 }, { x = 1444.5, y = 228 }),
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
