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
local function TabSeats(seats, a, b, c)
    for _, key in ipairs({ "shaman", "paladin", "warrior", "druid", "hunter", "mage", "rogue", "warlock" }) do
        seats["classtab_" .. key] = a
    end
    for _, key in ipairs({ "shamanbuff", "warriorclap", "mageconjure", "ammo" }) do
        seats["classtab_" .. key] = b
    end
    seats.classtab_fivesecond = c
    return seats
end

-- The chat window's seat for a window `h` tall (its x stays at the shipped -923): the bottom edge of what the player sees stays
-- where it is today, so a shorter chat only gives back the space above it. Raw seat, centre anchored.
local CHAT_SHORT = { x = -923, y = -524 }     -- h 225: the visible top starts at screen y 1064 (GUESS, from the mockup)
local CHAT_MEDIUM = { x = -923, y = -492 }    -- h 289: the visible top starts at screen y 1000 (GUESS, from the mockup)

-- The raid grid, every size, with its top at screen y 1040 and its middle on the Gunsight (x 1274). GUESS.
local RAID_UNDER_CHARACTER = { cx = 1274, top = 1040 }

FS.LayoutPresetData = {
    {
        key = "stuwave", label = "STUwave", ship = true,
        tip = "Today's look: the Console hub holds the bars, with the quick keys, the class tabs and the pet bar riding on it. "
            .. "The chat, the class tabs and every frame the other layouts move go back to their own seats.",
        bars = "hub", hub = true,
    },
    {
        key = "healer", label = "Healer", ship = true,
        tip = "For healing. The raid grid sits under your character, bar 1 runs along the bottom and the other bars are one "
            .. "button wide columns on the screen edges that show on mouseover. Short chat, no quick keys, no class tabs, "
            .. "and the mana regen box on its own.",
        bars = "side", hub = false,
        pieces = { keys = "hidden" },
        tabs = { hide = "all", keep = { "fivesecond" } },
        settings = { ["chat.h"] = 225 },
        -- Side columns as built sit on the chat (left) and the tracker (right); stood 48 lower they clear both. The right
        -- column pair keeps the 6 px between columns and the 24 px edge margin of BarLayout.
        barSeats = {
            [2] = { right = 2536, top = 506 },
            [3] = { right = 2490, top = 506 },
            [4] = { left = 24, top = 506 },
        },
        seats = {
            chat = CHAT_SHORT,
            raid5 = RAID_UNDER_CHARACTER, raid10 = RAID_UNDER_CHARACTER, raid15 = RAID_UNDER_CHARACTER,
            raid20 = RAID_UNDER_CHARACTER, raid25 = RAID_UNDER_CHARACTER, raid40 = RAID_UNDER_CHARACTER,
            classtab_fivesecond = { x = 1580, y = 47 },     -- GUESS: the regen box right of bar 1
        },
    },
    {
        key = "compact", label = "Compact", ship = true,
        tip = "Everything low. One borderless row of bar 1, bars 2 and 3 fading in on mouseover or in combat, a short chat, "
            .. "and no quick keys or class tabs.",
        bars = "low", hub = false,
        pieces = { keys = "hidden" },
        tabs = { hide = "all" },
        settings = { ["chat.h"] = 225 },
        seats = { chat = CHAT_SHORT },
    },
    {
        key = "wings", label = "Wings", ship = true,
        tip = "Two plated blocks of bar buttons either side of your character, set low enough to clear the Gunsight rails. "
            .. "Your class tab is a mini strip above the left block. Short chat, no quick keys, no mana regen box.",
        bars = "split", hub = false,
        pieces = { keys = "hidden" },
        tabs = { look = "mini", hide = { "shamanbuff", "warriorclap", "mageconjure", "fivesecond" } },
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
        }, { x = 763, y = 422 }, { x = 1018, y = 422 }),     -- GUESS: the mini strip above the left block, the ammo tab beside it
    },
    {
        key = "classic", label = "Classic", ship = true,
        tip = "A familiar stacked arrangement: two rows of flat buttons always on, a third on mouseover or in combat, and "
            .. "nothing floating on them. No quick keys, class tabs or mana regen box, and a slightly shorter chat.",
        bars = "minimal", hub = false,
        pieces = { keys = "hidden" },
        tabs = { hide = "all" },
        settings = { ["chat.h"] = 289 },
        seats = { chat = CHAT_MEDIUM },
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
