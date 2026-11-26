-- Forever STUwave: Pet bar polish (the settings and the pure numbers; no frames)
--
-- Four pieces of polish on the default pet bar look (mockups/pet-bar-polish-2026-11-25.html, options A to D), each ON by
-- default and each switchable, with every sub-part switchable too:
--   A  Portrait and type cue   chip (the pet's face), level badge, stance coloured chip edge, low health pulse, and the
--                              family and stance on the name row in place of "LV n"
--   B  Better health read      taller health bar (9), thin mana bar (5, no number), the health number left and big, the
--                              percent right, a gold tick at the low health line
--   C  Cast plate rework       spell name up front, the elapsed time big on the right, a 2 px fill line along the bottom
--   D  Button row              28 px buttons grouped commands | spells | stances, empty slots as dim pips, a marching
--                              autocast ring, a cooldown sweep and number, a stance underline, MANA under a spell you
--                              cannot pay for, the key text cut to its last character
-- A master switch off puts the whole piece back to today's look; a sub-part off puts back only that part. Keys are
-- pet.polish.<piece> (the master) and pet.polish.<piece>.<part>; Read answers the effective switch of each (master AND
-- part). Pointing at a switch in the config window turns it on for the preview for the moment (Style.hover), like the
-- layout pieces. The frames that draw each piece are in PetFrame.lua, PetCastBar.lua and PetActionBar.lua; this file is
-- the one place the numbers and the switches live, so a harness can read them without a frame.
--
-- Headless check: python3 tools/petpolish-harness.py

local _, FS = ...
FS.PetPolish = FS.PetPolish or {}
local PetPolish = FS.PetPolish

local Config = FS.Config

-------------------------------------------------------------------------------
-- Constants (design px). The mockup's optA..optD drawing code is the source.
-------------------------------------------------------------------------------

-- A
PetPolish.CHIP_GAP = 4          -- chip to the name row and rails (the mockup's 6 + 26 -> 36)
PetPolish.CHIP_MIN_BLOCK = 20   -- a status block shorter than this has no room for a chip
PetPolish.CHIP_MIN_RAIL = 60    -- the rails must keep at least this width beside the chip
PetPolish.BADGE_MIN_CHIP = 22   -- a chip smaller than this carries no level badge
PetPolish.BADGE_H = 10
PetPolish.BADGE_MIN_W = 11
PetPolish.BADGE_FONT = 8
PetPolish.TYPE_FONT = 7.5
-- B
PetPolish.HP_H = 9
PetPolish.MP_H = 5
PetPolish.NUMBER_FONT = 8
PetPolish.PERCENT_FONT = 7.5
PetPolish.NUMBER_MIN_H = 8      -- a health rail shorter than this keeps today's centred text
PetPolish.TICK_FRACTION = 0.35  -- the low health line (PetFrame.lua LOW_HP_FRACTION)
PetPolish.TICK_OVERHANG = 2     -- the tick stands this far above and below the rail
-- C
PetPolish.CAST_NAME_X = 28      -- the spell name's left edge (right of the 20 icon at 3)
PetPolish.CAST_NAME_Y = 2       -- name top
PetPolish.CAST_RUN_Y = 11       -- the chevron run's top
PetPolish.CAST_RUN_H = 12       -- the run is 12 high (14 today); it keeps its proportions
PetPolish.CAST_TIME_FONT = 11
PetPolish.CAST_TIME_W = 30      -- the big time's box, right aligned 6 in from the right edge
PetPolish.CAST_NAME_FONT = 8
PetPolish.CAST_LINE_H = 2
-- D
PetPolish.BTN = 28
PetPolish.BTN_GAP = 3           -- inside a group
PetPolish.GROUP_GAP = 17        -- between groups (the hairline sits in the middle)
-- the row when the buttons stay 30 px (Size off): 10 * 30 + 7 * 3 + 2 * 7 = 335 fits the 336 interior
PetPolish.BIG_GAP, PetPolish.BIG_GROUP_GAP = 3, 7
PetPolish.GROUPS = { 1, 1, 1, 2, 2, 2, 2, 3, 3, 3 }   -- commands | spells | stances (slots 1-3, 4-7, 8-10)
PetPolish.PIP = 6
PetPolish.KEY_FONT = 7
PetPolish.CD_FONT = 11
PetPolish.MARCH_STEP = 0.5      -- seconds per dash step of the marching autocast ring

-- The three stances (pet action slots 8 to 10) and the colour that marks each one.
PetPolish.STANCES = {
    { slot = 8, id = "passive", text = "PAS", token = "COLOR_MUTED" },
    { slot = 9, id = "defensive", text = "DEF", token = "COLOR_POWER" },
    { slot = 10, id = "aggressive", text = "AGG", token = "COLOR_HEALTH" },
}
PetPolish.STANCE_BY_SLOT = {}
for _, s in ipairs(PetPolish.STANCES) do PetPolish.STANCE_BY_SLOT[s.slot] = s end

-- Pieces and parts: id, then the part ids. Every key defaults to true (on).
PetPolish.PIECES = {
    { id = "a", parts = { "chip", "badge", "edge", "pulse", "type" } },
    { id = "b", parts = { "rails", "thinMana", "number", "percent", "tick" } },
    { id = "c", parts = { "name", "time", "line" } },
    { id = "d", parts = { "size", "groups", "pips", "march", "sweep", "stance", "mana", "key" } },
}

function PetPolish.Key(piece, part)
    if part then return "pet.polish." .. piece .. "." .. part end
    return "pet.polish." .. piece
end

if Config and Config.RegisterDefault then
    for _, piece in ipairs(PetPolish.PIECES) do
        Config.RegisterDefault(PetPolish.Key(piece.id), true)
        for _, part in ipairs(piece.parts) do Config.RegisterDefault(PetPolish.Key(piece.id, part), true) end
    end
end

-------------------------------------------------------------------------------
-- Reading
-------------------------------------------------------------------------------

-- One switch: on unless the profile holds false. The switch the pointer is on in the config window reads on.
local function Switch(key)
    local style = FS.FrameStyle
    if style and style.hover == key then return true end
    if not Config then return true end
    return Config.Get(key) ~= false
end

-- The effective switches as { a = { on, chip, ... }, b = ..., c = ..., d = ... }: a part reads on only while its piece
-- is on. `on` is the master itself.
function PetPolish.Read()
    local out = {}
    for _, piece in ipairs(PetPolish.PIECES) do
        local master = Switch(PetPolish.Key(piece.id))
        local t = { on = master }
        for _, part in ipairs(piece.parts) do
            t[part] = master and Switch(PetPolish.Key(piece.id, part)) or false
        end
        out[piece.id] = t
    end
    return out
end

-- Every key this file owns, for a change subscription.
function PetPolish.OwnKeys()
    local list = {}
    for _, piece in ipairs(PetPolish.PIECES) do
        list[#list + 1] = PetPolish.Key(piece.id)
        for _, part in ipairs(piece.parts) do list[#list + 1] = PetPolish.Key(piece.id, part) end
    end
    return list
end

-------------------------------------------------------------------------------
-- Numbers
-------------------------------------------------------------------------------

-- B: the health and mana rail heights. `hp` and `mp` are today's (or the player's stored) heights, `stored` says the
-- player set that rail's height on the Pet bar page (a stored height always wins), `docked` that the Console sets the
-- panel size: the block must stay as tall as today's 26 there, so the health bar only grows as far as the mana bar gives.
function PetPolish.Rails(b, hp, mp, storedHp, storedMp, docked)
    local nhp, nmp = hp, mp
    local pair = hp + mp
    if b.thinMana and mp > 0 and not storedMp then nmp = PetPolish.MP_H end
    if b.rails and not storedHp then nhp = PetPolish.HP_H end
    if docked and nhp + nmp > pair then nhp = math.max(hp, pair - nmp) end
    return nhp, nmp
end

-- A: whether the status block carries a chip. `h` is the block's height, `w` its width, `custom` the layout table from
-- PetLayout.Compute (nil for today's shape), `presetId` the id PetLayout.Match answers (a layout other than Today has its
-- own idea of the pieces and gets no chip of ours), `vertical` the bars stand up.
function PetPolish.ChipFits(a, h, w, custom, presetId, vertical)
    if not a.chip or vertical then return false end
    if custom and custom.chip then return false end   -- the layout's own portrait chip is the one polished
    if presetId and presetId ~= "today" then return false end
    return h >= PetPolish.CHIP_MIN_BLOCK and (w - h - PetPolish.CHIP_GAP) >= PetPolish.CHIP_MIN_RAIL
end

-- D: the x of each of the ten buttons in a row of `size` px buttons, with the gaps inside and between the groups when
-- `grouped` (`groupGap` wide, GROUP_GAP by default), else evenly at `gap`.  Returns the list and the row's width.
function PetPolish.ButtonXs(size, gap, grouped, groupGap)
    local xs, x = {}, 0
    groupGap = groupGap or PetPolish.GROUP_GAP
    for i = 1, #PetPolish.GROUPS do
        if i > 1 then
            x = x + size + ((grouped and PetPolish.GROUPS[i] ~= PetPolish.GROUPS[i - 1]) and groupGap or gap)
        end
        xs[i] = x
    end
    return xs, x + size
end

-- D: the group hairlines' x (the middle of each between-group gap) for the same row.
function PetPolish.HairlineXs(size, gap, groupGap)
    local xs = PetPolish.ButtonXs(size, gap, true, groupGap)
    local out = {}
    for i = 2, #xs do
        if PetPolish.GROUPS[i] ~= PetPolish.GROUPS[i - 1] then
            out[#out + 1] = xs[i - 1] + size + math.floor((xs[i] - xs[i - 1] - size) / 2)
        end
    end
    return out
end

-- D: the key text a button wears: the binding's last character ("S-1" gives "1"; "NUMPAD1" and mouse names stay whole
-- when they have no separator). `text` is a plain string.
function PetPolish.KeyDigit(text)
    if type(text) ~= "string" or text == "" then return "" end
    local bare = text
    while true do
        local rest = bare:match("^%a+%-(.+)$")
        if not rest then break end
        bare = rest
    end
    if #bare > 2 then return bare:sub(-1) end
    return bare
end

-- A: the stance of the pet from its ten slots. `isActive(slot)` returns the slot's plain active flag, or nil when it
-- cannot be read (a secret value); the answer is the STANCES entry or nil.
function PetPolish.StanceFrom(isActive)
    for _, s in ipairs(PetPolish.STANCES) do
        if isActive(s.slot) == true then return s end
    end
    return nil
end

-- A: a stand-in face for a pet whose portrait cannot be drawn: by creature family (English names the client answers for
-- the warlock pets), else by the owner's class token. Icon paths are stock client files.
PetPolish.FAMILY_ICONS = {
    Imp = "Interface\\Icons\\Spell_Shadow_SummonImp",
    Voidwalker = "Interface\\Icons\\Spell_Shadow_SummonVoidWalker",
    Succubus = "Interface\\Icons\\Spell_Shadow_SummonSuccubus",
    Felhunter = "Interface\\Icons\\Spell_Shadow_SummonFelHunter",
    Felguard = "Interface\\Icons\\Spell_Shadow_SummonFelGuard",
}
PetPolish.CLASS_ICONS = {
    HUNTER = "Interface\\Icons\\Ability_Hunter_BeastCall",
    WARLOCK = "Interface\\Icons\\Spell_Shadow_SummonImp",
    MAGE = "Interface\\Icons\\Spell_Frost_SummonWaterElemental",
}
PetPolish.GENERIC_ICON = "Interface\\Icons\\INV_Misc_QuestionMark"

function PetPolish.GlyphFor(family, classToken)
    if type(family) == "string" and PetPolish.FAMILY_ICONS[family] then return PetPolish.FAMILY_ICONS[family] end
    if type(classToken) == "string" and PetPolish.CLASS_ICONS[classToken] then return PetPolish.CLASS_ICONS[classToken] end
    return PetPolish.GENERIC_ICON
end

-- D: today's one row of ten (the 30 px slot of PetFrame.lua) under the Button row switches: the button size, the gaps, the
-- x of each button, the y of the row inside the 30 high slot and the group hairlines. `d` is Read().d.
function PetPolish.Row(d)
    local size = d.size and PetPolish.BTN or 30
    local gap, groupGap
    if d.groups then
        if d.size then gap, groupGap = PetPolish.BTN_GAP, PetPolish.GROUP_GAP
        else gap, groupGap = PetPolish.BIG_GAP, PetPolish.BIG_GROUP_GAP end
    else
        gap = 4
    end
    local xs, w = PetPolish.ButtonXs(size, gap, d.groups, groupGap)
    local row = { size = size, gap = gap, xs = xs, w = w, y = math.floor((30 - size) / 2), lines = {} }
    if d.groups then row.lines = PetPolish.HairlineXs(size, gap, groupGap) end
    return row
end
