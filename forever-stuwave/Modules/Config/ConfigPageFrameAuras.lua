-- Forever STUwave: Style tab sections 05 Auras and 06 Cast bar (Unit Frames: Player, Target, Focus, Boss)
-- Rows only: the shared Style tab builder (ConfigPageBars.lua) draws them through Bars.AddSection, and the settings are the
-- bars.<frame>.<suffix> keys FrameAuras.lua and FrameCast.lua register. A row names its setting by suffix, so nothing here
-- is written per frame.

local _, FS = ...

local Bars = FS.ConfigBars
local FA = FS.FrameAuras
local FC = FS.FrameCast
if not (Bars and Bars.AddSection and FA and FC) then return end

local UNIT4 = { "player", "target", "focus", "boss" }
local CAST = { "target", "focus", "boss" }

-- Sits before the Aggro section, after Extras, so the tab reads: frame, bars, data, extras, auras, cast bar, aggro.
local function Section(title, tip, rows)
    local sec = { title = title, tip = tip, rows = rows }
    for i, existing in ipairs(Bars.SECTIONS) do
        if existing.title == "Aggro" then
            table.insert(Bars.SECTIONS, i, sec)
            return
        end
    end
    Bars.AddSection(sec)
end

local PLACE_TIP = "Below and above run along the frame; left and right run down its side. Debuffs sit nearest the frame, buffs after them on the same side."
local ROWS_TIP = "How many lines of icons. Auto keeps the usual limit."
local TIMER_TIP = "Number counts down in text. Sweep darkens the icon as it runs out. In a fight the game draws the numbers itself, so they stay live."

local function BlockRows(prefix, noun, extra)
    local show = prefix .. "Show"
    local need = "Show " .. noun
    local rows = {
        { kind = "sw", suffix = show, label = need, frames = UNIT4,
          tip = "Target and focus show both by default. Player and boss show nothing until you turn it on. In a fight the game draws these icons, so they keep updating." },
        { kind = "dd", suffix = prefix .. "Place", label = "Place", frames = UNIT4, options = FA.PLACES, sub = true, needs = show, nl = need,
          tip = PLACE_TIP },
        { kind = "sl", suffix = prefix .. "Size", label = "Icon size", frames = UNIT4, min = 12, max = 40, step = 1, unit = "px", sub = true,
          needs = show, nl = need },
        { kind = "dd", suffix = prefix .. "Rows", label = "Rows", frames = UNIT4, options = FA.ROWS, sub = true, needs = show, nl = need,
          tip = ROWS_TIP },
        { kind = "sw", suffix = prefix .. "Mine", label = "Only mine", frames = UNIT4, sub = true, needs = show, nl = need,
          tip = "Only the " .. noun .. " you cast." },
        { kind = "seg", suffix = prefix .. "Timer", label = "Timer", frames = UNIT4, options = FA.TIMERS, sub = true, needs = show, nl = need,
          tip = TIMER_TIP },
    }
    for _, row in ipairs(extra or {}) do rows[#rows + 1] = row end
    return rows
end

Section("Auras: debuffs", "Debuffs on the unit, per frame. The defaults are today's: target and focus below the frame at 24 px.",
    BlockRows("db", "debuffs", {
        { kind = "sw", suffix = "dbType", label = "Border by type", frames = UNIT4, sub = true, needs = "dbShow", nl = "Show debuffs",
          tip = "Colours each icon's border by its type: magic, curse, poison or disease. Your own debuffs lose their pink while this is on." },
    }))
Section("Auras: buffs", "Buffs on the unit, per frame. They stack behind the debuffs when both sit on the same side.",
    BlockRows("bf", "buffs"))

local CAST_NEED = "Cast bar on the frame"
Section("Cast bar", "How the cast bar looks on the frame. Turn the bar itself on under Extras. Any change from the defaults draws a new bar in place of the thin line.", {
    { kind = "dd", suffix = "castAttach", label = "Attach", frames = CAST, options = FC.ATTACH, needs = "cast", nl = CAST_NEED,
      tip = "Line is the thin bar under the frame. Name row puts the spell name where the unit's name is and turns the frame amber while it casts. Free is a bigger block above the frame that moves in the layout editor (target and focus)." },
    { kind = "sl", suffix = "castLineH", label = "Line height", frames = CAST, min = 2, max = 12, step = 1, unit = "px", sub = true,
      needs = "cast", nl = CAST_NEED, tip = "The thickness of the Line." },
    { kind = "sl", suffix = "castH", label = "Block height", frames = CAST, min = 12, max = 40, step = 1, unit = "px", sub = true,
      needs = "cast", nl = CAST_NEED, tip = "The height of the Free block." },
    { kind = "dd", suffix = "castLook", label = "Look", frames = CAST, options = FC.LOOKS, needs = "cast", nl = CAST_NEED,
      tip = "The fill of the bar: flat is today's, the others are the tiles the other bars wear." },
    { kind = "sw", suffix = "castIcon", label = "Spell icon", frames = CAST, needs = "cast", nl = CAST_NEED },
    { kind = "sw", suffix = "castTimer", label = "Timer", frames = CAST, needs = "cast", nl = CAST_NEED,
      tip = "The time left, with the total on the Free block. Needs a quick check in game: another unit's cast times may be hidden from addons." },
    { kind = "seg", suffix = "castNoInt", label = "Cannot interrupt", frames = CAST, options = FC.NOINT, needs = "cast", nl = CAST_NEED,
      tip = "Grey turns the bar grey for a cast you cannot interrupt. The game may hide that from addons in a fight; the bar then keeps its colour." },
})
