-- Forever STUwave: the shared style blocks for the frame Style tabs (Unit Frames, Party frames, Raid frames, Pet bar).
-- One table of sections (Bars.SECTIONS) is built by one function (Bars.BuildStyleTab) for every page: a row names its
-- setting by suffix (bars.<frame>.<suffix>, see FrameStyle.lua), its label, tip and range, and the frames it shows on, so
-- a frame page only says which frames it has. Rows hide by frame, never by copy; a section whose rows are all hidden for the
-- picked frame does not draw. The preview band at the top draws the picked frame with the real frame code
-- (FS.UnitFrames.NewPreview) or a page's own preview function (Bars.RegisterFrame), and follows every setting.
--
-- Pending the owner's review: every visual here follows the prototype (mockups/config-window-2026-11-25.html).

local _, FS = ...

local CW = FS.ConfigWindow
local UI = CW.UI
local I = CW.I
local S = CW.Spec
local C = CW.C
local Config = FS.Config
local Style = FS.FrameStyle
if not Style then return end   -- without the frame style module there is nothing to set (the pages leave their Style tab empty)

local Bars = {}
FS.ConfigBars = Bars

-------------------------------------------------------------------------------
-- Frames: Bars.RegisterFrame{ key, label, preview = function(stage, key) -> { frame, Restyle } }
-------------------------------------------------------------------------------

Bars.frames = {}

function Bars.RegisterFrame(def)
    if type(def) ~= "table" or type(def.key) ~= "string" then return false end
    Bars.frames[def.key] = def
    return true
end

for _, key in ipairs({ "player", "target", "focus", "boss" }) do
    Bars.RegisterFrame({
        key = key, label = Style.LABELS[key],
        preview = function(stage)
            local unitFrames = FS.UnitFrames
            if not (unitFrames and unitFrames.NewPreview) then return nil end
            local f = unitFrames.NewPreview(stage, key)
            return { frame = f, Restyle = f.Restyle }
        end,
    })
end

Bars.RegisterFrame({
    key = "raid", label = "Raid",
    preview = function(stage)
        local raid = FS.RaidFrames
        if not (raid and raid.NewStylePreview) then return nil end
        return raid.NewStylePreview(stage)
    end,
})
Bars.RegisterFrame({
    key = "party", label = "Party",
    preview = function(stage)
        local party = FS.PartyFrames
        if not (party and party.NewStylePreview) then return nil end
        return party.NewStylePreview(stage)
    end,
})

local UNIT4 = { "player", "target", "focus", "boss" }
local ALL = { "player", "target", "focus", "boss", "party", "raid", "pet" }

local function Is(list, key)
    for _, v in ipairs(list) do if v == key then return true end end
    return false
end

-- Every frame except the ones named.
local function Except(...)
    local out, skip = {}, { ... }
    for _, key in ipairs(ALL) do
        if not Is(skip, key) then out[#out + 1] = key end
    end
    return out
end

-------------------------------------------------------------------------------
-- The rows. kind: slider (sl), toggle (sw), segmented (seg), dropdown (dd), swatch, note.
-- frames: the frames it shows on (all when nil). needs / nl: the switch it depends on (a suffix) and its label.
-- Ranges: lim = { unit4 = {min, max, step}, other = {...} } for sliders whose range differs by frame family.
-------------------------------------------------------------------------------

local FMT_TIP_UNAVAILABLE = "Percent and Num + % need the percent read this client does not offer here; the frame keeps the number."

local function FormatOptions(list, kind)
    local out = {}
    for _, item in ipairs(list) do
        local needsPercent = item[1] == "percent" or item[1] == "both"
        if not needsPercent or Style.PercentAvailable(kind) then out[#out + 1] = { value = item[1], text = item[2] } end
    end
    return out
end

local function OptionList(list)
    local out = {}
    for i, item in ipairs(list) do out[i] = { value = item[1], text = item[2] } end
    return out
end

local CORNERS = { { "topleft", "Top left" }, { "topright", "Top right" }, { "bottomleft", "Bottom left" }, { "bottomright", "Bottom right" } }
local GROUP = { "party", "raid" }

-- The player's own party buffs, one switch each (PartyFrames' PARTY_BUFFS, saved where /fsparty buff saves them).
local function PlayerClassToken()
    if type(UnitClass) ~= "function" then return nil end
    local ok, _, token = pcall(UnitClass, "player")
    return ok and type(token) == "string" and token or nil
end

-- The aggro swatch's pink is the frames' own (FrameExtras.PINK, bound to the health token): a bound copy follows the theme.
local AGGRO_PINK = { 1, 0.180, 0.592 }
do
    local T = FS.Theme
    if T and type(T.bound) == "table" and type(T.Bind) == "function" then T.Bind(AGGRO_PINK, "COLOR_HEALTH") end
end

local function DispelSwatches()
    local colors = FS.Theme and FS.Theme.DISPEL_COLORS or {}
    local out = {}
    for _, kind in ipairs({ "Magic", "Curse", "Poison", "Disease" }) do
        local c = colors[kind]
        if c then out[#out + 1] = { { c[1], c[2], c[3] }, kind:lower() } end
    end
    return out
end

local function BuffRows()
    local shared = FS.PartyFrames and FS.PartyFrames.shared
    local out = {}
    if not (shared and shared.PARTY_BUFFS) then return out end
    for _, class in ipairs({ "PRIEST", "MAGE", "DRUID" }) do
        for _, buff in ipairs(shared.PARTY_BUFFS[class] or {}) do
            out[#out + 1] = { kind = "pbuff", buff = buff, class = class, label = buff.spell, frames = { "party" }, sub = true,
                needs = "alertBuffs", nl = "Missing buffs" }
        end
    end
    return out
end

local STYLE_NOT_OG = "The picked frame style draws this itself."

Bars.SECTIONS = {
    { title = "Frame style", frames = UNIT4, tip = "The whole look of the frame. The cut corner frame is today's; the others change how the pieces sit. Player and target are separate frames in every style: move each one in the layout editor.", rows = {
        { kind = "dd", suffix = "frameStyle", label = "Style", frames = UNIT4, options = Style.FRAME_STYLES, available = "style",
          tip = "STUwave cut corner is today's frame. Fighting game: portrait box, tapered bars, name plate. Ring: dashes around a round portrait. Arcade readout: block bars and seven segment numbers. Minimal line: a name, a number and a thin line." },
        { kind = "sw", suffix = "fgTrail", label = "Damage trail", frames = UNIT4, styles = { "fighting" },
          tip = "An amber strip behind the health fill that drains slowly after a hit." },
        { kind = "seg", suffix = "arBg", label = "Background", frames = UNIT4, styles = { "arcade" }, options = Style.ARCADE_BACKGROUNDS,
          tip = "Bezel is the full arcade cabinet frame. Panel only is a dark plate, Glass a see-through one, None shows only the blocks and numbers." },
        { kind = "sl", suffix = "arBgAlpha", label = "Background opacity", frames = UNIT4, styles = { "arcade" }, min = 0, max = 100, step = 5, unit = "%",
          sub = true, notWhen = { "arBg", "none" }, nl = "a Background other than None",
          tip = "Only the plate behind the readout. The lit blocks and the numbers stay at full brightness." },
        { kind = "sw", suffix = "arShadow", label = "Text shadow", frames = UNIT4, styles = { "arcade" },
          tip = "A dark edge on the numbers and labels so they read over a busy background." },
        { kind = "sw", suffix = "mlPower", label = "Power line", frames = UNIT4, styles = { "minimal" },
          tip = "A thinner line under the health line, coloured by what the unit uses: mana cyan, rage red, energy yellow." },
        { kind = "sl", suffix = "mlThick", label = "Thickness", frames = UNIT4, styles = { "minimal" }, min = 2, max = 6, step = 1, unit = "px", sub = true,
          tip = "The health line. The power line is a little thinner." },
    } },
    { title = "Frame", tip = "The whole frame. Height grows or shrinks the health bar; the data row and power bar keep their size.", rows = {
        { kind = "sl", suffix = "w", label = "Width", min = 60, max = 400, step = 2, unit = "px", combat = true,
          tip = "Every frame has its own width and height." },
        { kind = "sl", suffix = "fh", og = true, label = "Height", step = 1, unit = "px", combat = true, derived = true },
        { kind = "sl", suffix = "alpha", label = "Opacity", min = 10, max = 100, step = 5, unit = "%",
          tip = "The whole frame: background, bars and text." },
        { kind = "sl", suffix = "bgAlpha", og = true, label = "Background opacity", min = 0, max = 100, step = 5, unit = "%",
          tip = "Only the dark fill behind the bars. 0 shows the bars and text with nothing behind them." },
        { kind = "sw", suffix = "glow", og = true, label = "Border glow", frames = Except("raid"), tip = "The soft violet glow around the frame." },
        { kind = "sl", suffix = "glowAmt", og = true, label = "Glow strength", frames = Except("raid"), min = 10, max = 100 + 100, step = 10,
          unit = "%", sub = true, needs = "glow", nl = "Border glow" },
    } },
    { title = "Shape", frames = UNIT4, tip = "The shape of the frame. Tall and Corners belong to the STUwave cut corner style; Mirror works in every style.", rows = {
        { kind = "seg", suffix = "layout", og = true, label = "Layout", frames = UNIT4, options = Style.LAYOUTS,
          tip = "Stacked is today's frame. Tall is a 100 by 190 column with the health and power bars running up. A tall frame resizes the frame itself, so a change in a fight applies after it." },
        { kind = "seg", suffix = "corners", og = true, label = "Corners", frames = UNIT4, options = Style.CORNERS,
          tip = "Cut is today's plate. Slant cuts the two corners deeper, Square has none." },
        { kind = "seg", suffix = "mirror", label = "Mirror", frames = UNIT4, options = Style.MIRRORS,
          tip = "Auto keeps the frame's own side: the player faces right, the others face left. Off and On force a side." },
    } },
    { title = "Health bar", rows = {
        { kind = "dd", suffix = "hpStyle", og = true, label = "Bar style", frames = Except("raid"), looks = true,
          tip = "The bar looks STUwave already draws elsewhere: cut corner (player and target today), laser rail (party today), flat, LED segments (mana regen and quest timer), slant cells (XP bar), chevron (cast bars) and Blizzard's stock bar." },
        { kind = "seg", suffix = "raidLook", label = "Look", frames = { "raid" }, options = { { "auto", "Auto" }, { "boxes", "Mini boxes" }, { "tiles", "Tiles" } },
          tip = "Auto is today: mini boxes with a health rail at 10 players or fewer, tiles that fill from the bottom in a bigger raid. The Raid layout picker above the preview shows each." },
        { kind = "seg", suffix = "raidFmt", label = "Text", frames = { "raid" }, options = Style.RAID_TEXT_FORMATS,
          tip = "Low only shows the percent in red at 35% health or less, as today." },
        { kind = "sl", suffix = "hpH", og = true, label = "Height", min = 2, max = 60, step = 1, unit = "px", combat = true,
          tip = "Changes the frame height with it." },
        { kind = "seg", suffix = "hpFmt", label = "Text", frames = Except("raid"), formats = "text", kind2 = "health",
          tip = "On the party frames a healer can also pick this on the Roles page. A pick made here wins over it." },
        { kind = "sl", suffix = "hpTs", label = "Text size", lim = { unit4 = { 6, 20, 0.5 }, other = { 5, 20, 0.5 } }, unit = "px", sub = true },
        { kind = "seg", suffix = "hpTa", label = "Text position", frames = Except("raid"), options = Style.TEXT_POSITIONS, sub = true,
          tip = "Where the text sits on the bar. Offset then nudges it left or right." },
        { kind = "sl", suffix = "hpTx", label = "Text offset", min = -60, max = 60, step = 1, unit = "px", sub = true,
          tip = "Below 0 moves the text left, above 0 moves it right." },
    } },
    { title = "Power bar", rows = {
        { kind = "dd", suffix = "mpStyle", og = true, label = "Bar style", frames = Except("raid"), looks = true, tip = "Its own pick, so the power bar can differ from the health bar." },
        { kind = "sl", suffix = "mpH", og = true, label = "Height", min = 0, max = 40, step = 1, unit = "px", combat = true,
          tip = "0 hides the power bar. Changes the frame height with it." },
        { kind = "seg", suffix = "mpFmt", label = "Text", frames = Except("raid"), formats = "text", kind2 = "power" },
        { kind = "sl", suffix = "mpTs", label = "Text size", frames = Except("raid"), lim = { unit4 = { 6, 20, 0.5 }, other = { 5, 20, 0.5 } }, unit = "px", sub = true },
        { kind = "seg", suffix = "mpTa", label = "Text position", frames = Except("raid"), options = Style.TEXT_POSITIONS, sub = true,
          tip = "Where the text sits on the bar. Offset then nudges it left or right." },
        { kind = "sl", suffix = "mpTx", label = "Text offset", frames = Except("raid"), min = -60, max = 60, step = 1, unit = "px", sub = true,
          tip = "Below 0 moves the text left, above 0 moves it right." },
        { kind = "seg", suffix = "mpPos", og = true, label = "Position", frames = UNIT4, options = Style.POWER_POSITIONS,
          tip = "Under is today's bar. Line is a thin bar inside the bottom of the health bar and Side a strip at the frame's edge; both take no height of their own. A tall frame always puts it beside the health bar." },
        { kind = "sl", suffix = "mpThick", og = true, label = "Thickness", frames = UNIT4, min = 2, max = 14, step = 1, unit = "px", sub = true,
          notWhen = { "mpPos", "under" }, nl = "a Position other than Under", tip = "The line's height or the strip's width." },
        { kind = "seg", suffix = "mpColor", og = true, label = "Colour", frames = UNIT4, options = Style.POWER_COLORS,
          tip = "By type colours the bar by what the unit uses: mana blue, rage red, energy yellow." },
        { kind = "seg", suffix = "mpOnly", og = true, label = "Only for", frames = UNIT4, options = Style.POWER_ONLY,
          tip = "Mana users hides the bar on units that use rage, energy and the rest. Me shows it on your own frame only." },
    } },
    { title = "Colours", frames = UNIT4, tip = "How the health fill is coloured. STUwave is today's colour.", rows = {
        { kind = "dd", suffix = "hpColor", label = "Health colour", frames = UNIT4, options = FS.FrameOptions and FS.FrameOptions.HP_COLORS or { { "default", "STUwave" } },
          tip = "Class uses the unit's class colour, Reaction is green friendly, yellow neutral and red hostile. Gradient runs from red at empty through yellow to green at full; the game picks the colour. A unit with no class or reaction keeps the STUwave colour." },
    } },
    { title = "Text tags", frames = UNIT4, tip = "Where the health number sits, and how the name and an info line read.", rows = {
        { kind = "seg", suffix = "hpWhere", og = true, label = "Health number", frames = UNIT4, options = Style.HP_WHERES,
          tip = "On bar is today. Big puts the number in a band of its own above the bar. Name bar moves the name onto the bar, with the number on the right. Tall frames keep it on the bar." },
        { kind = "sl", suffix = "hpBig", og = true, label = "Number size", frames = UNIT4, min = 14, max = 48, step = 1, unit = "px", sub = true,
          only = { "hpWhere", "big" }, nl = "Health number set to Big" },
        { kind = "seg", suffix = "tagL", og = true, label = "Left", frames = UNIT4, options = Style.TAG_LEFT, sub = true,
          only = { "hpWhere", "namebar" }, nl = "Health number set to Name bar", tip = "What sits at the left end of the health bar." },
        { kind = "seg", suffix = "tagR", og = true, label = "Right", frames = UNIT4, options = Style.TAG_RIGHT, sub = true,
          only = { "hpWhere", "namebar" }, nl = "Health number set to Name bar", tip = "What sits at the right end of the health bar." },
        { kind = "dd", suffix = "nameColor", label = "Name colour", frames = UNIT4, options = Style.NAME_COLORS,
          tip = "Default is today: the player's surname in cyan, other units by reaction. Class uses the unit's class colour, Reaction green, yellow or red. A unit with no class or reaction keeps white." },
        { kind = "seg", suffix = "nameCase", label = "Name case", frames = UNIT4, options = Style.NAME_CASES },
        { kind = "seg", suffix = "infoLine", label = "Info line", frames = UNIT4, options = Style.INFO_LINES,
          tip = "A small line above the frame: the unit's class, or its creature type." },
    } },
    { title = "Effects", frames = UNIT4, tip = "Loud on purpose: alerts you can see in the corner of your eye. The low health wash is an engine curve over the health percent.", rows = {
        { kind = "dd", suffix = "threatFx", label = "Aggro look", frames = UNIT4, options = Style.THREAT_FX, needs = "threat", nl = "Aggro status",
          tip = "How the aggro border draws: a plain border (today), a border that breathes, or corner brackets." },
        { kind = "seg", suffix = "lowFx", label = "Low health", frames = UNIT4, options = Style.LOW_FX,
          tip = "A red wash and border over the frame that pulses while health is under the chosen percent." },
        { kind = "sl", suffix = "lowAt", label = "Below", frames = UNIT4, min = 5, max = 60, step = 5, unit = "%", sub = true,
          notWhen = { "lowFx", "off" }, nl = "Low health" },
        { kind = "sw", suffix = "execTick", label = "Execute tick", frames = UNIT4,
          tip = "A thin white line on the health bar at a fixed percent, for finishing blows. It is a mark at a place you pick; it does not follow health." },
        { kind = "sl", suffix = "execAt", label = "Tick at", frames = UNIT4, min = 5, max = 60, step = 5, unit = "%", sub = true,
          needs = "execTick", nl = "Execute tick" },
        { kind = "sw", suffix = "arrows", label = "Target arrows", frames = { "player", "focus", "boss" },
          tip = "A cyan ring and two arrows on this frame while it is the unit you are targeting." },
    } },
    { title = "Fade", frames = UNIT4, tip = "Dims the whole frame when it is not needed. Every part dims together.", rows = {
        { kind = "dd", suffix = "fade", label = "Fade", frames = UNIT4, options = FS.FrameOptions and FS.FrameOptions.FADES or { { "off", "Off" } },
          tip = "At full health dims the frame while the unit is unhurt. Out of combat dims it until you fight." },
        { kind = "sl", suffix = "fadeAmt", label = "Faded opacity", frames = UNIT4, min = 0, max = 100, step = 5, unit = "%", sub = true,
          notWhen = { "fade", "off" }, nl = "a Fade other than Off", tip = "How much of the frame's opacity is left while it is faded." },
    } },
    { title = "Copy style", frames = UNIT4, tip = "Copies the look of another frame onto this one, or puts this frame back to its defaults. Sizes stay as they are.", rows = {
        { kind = "copy", label = "Copy from", frames = UNIT4,
          tip = "Pick a frame to give this one its look: style, bars, colours, text and extras. Its width and height are left alone." },
        { kind = "reset", label = "Reset this frame", frames = UNIT4,
          tip = "Every setting of this frame goes back to its default." },
    } },
    { title = "Data", rows = {
        { kind = "sw", suffix = "name", label = "Show name", tip = "Off leaves only the bars, for small frames." },
        { kind = "sl", suffix = "nameSize", label = "Name size", lim = { unit4 = { 10, 20, 1 }, other = { 6, 20, 0.5 } }, unit = "px",
          needs = "name", nl = "Show name", tip = "The name text. The data row grows with the biggest part on it." },
        { kind = "sl", suffix = "nameX", label = "Name offset", min = -60, max = 60, step = 1, unit = "px", sub = true, needs = "name",
          nl = "Show name", tip = "Below 0 moves it left, above 0 moves it right." },
        { kind = "sw", suffix = "classIcon", label = "Class icon", frames = Except("raid", "pet"),
          tip = "Always on your own frame and on other players. Creatures never show one." },
        { kind = "sl", suffix = "iconSize", label = "Icon size", frames = Except("raid", "pet"), min = 12, max = 28, step = 1, unit = "px",
          sub = true, needs = "classIcon", nl = "Class icon" },
        { kind = "sl", suffix = "iconX", label = "Icon offset", frames = Except("raid", "pet"), min = -60, max = 60, step = 1, unit = "px",
          sub = true, needs = "classIcon", nl = "Class icon", tip = "Below 0 moves it left, above 0 moves it right." },
        { kind = "sw", suffix = "level", label = "Level", frames = Except("raid") },
        { kind = "sl", suffix = "levelSize", label = "Level size", frames = Except("raid"), lim = { unit4 = { 8, 14, 1 }, other = { 6, 14, 0.5 } },
          unit = "px", sub = true, needs = "level", nl = "Level" },
        { kind = "sl", suffix = "levelX", label = "Level offset", frames = Except("raid"), min = -60, max = 60, step = 1, unit = "px", sub = true,
          needs = "level", nl = "Level", tip = "Below 0 moves it left, above 0 moves it right." },
        { kind = "sw", suffix = "role", label = "Role tag", frames = { "party", "raid" }, tip = "The T, H or D tag after the class tile. Hidden when no role is set." },
        { kind = "sw", suffix = "lowTag", label = "LOW tag", frames = { "party" }, tip = "A red LOW tag on the name row at 35% health or less." },
        { kind = "sw", suffix = "raidMark", label = "Raid marker", frames = Except("raid", "pet"), tip = "The skull, star and the rest, when someone marks the unit." },
        { kind = "sl", suffix = "markX", label = "Marker offset", frames = Except("raid", "pet"), min = -60, max = 60, step = 1, unit = "px", sub = true,
          needs = "raidMark", nl = "Raid marker", tip = "Below 0 moves it left, above 0 moves it right." },
        { kind = "sw", suffix = "resting", label = "Resting icon", frames = { "player" }, tip = "The Zzz on your class icon in an inn or a city." },
    } },
    { title = "Extras", tip = "Small parts a frame can wear. Each is off until you turn it on.", rows = {
        { kind = "sw", suffix = "elite", label = "Elite and rare mark", frames = { "target", "focus", "boss" },
          tip = "The gold elite or silver rare level icon the Gunsight target box already draws, on the level chip." },
        { kind = "sw", suffix = "tot", label = "Target of target", frames = { "target", "focus", "boss" },
          tip = "A line under the frame with who this unit is targeting. The Gunsight target box already reads it." },
        { kind = "sw", suffix = "combat", label = "Combat icon", frames = { "player" },
          tip = "Crossed swords on the name row while you are in combat." },
        { kind = "sw", suffix = "pet", label = "Pet slot", frames = { "party" },
          tip = "The narrow slot beside each row with that member's pet health. Dashed and empty when they have no pet." },
        { kind = "sw", suffix = "portrait", label = "Portrait", frames = { "player", "target", "focus", "party", "boss" },
          tip = "A face portrait in the class icon spot, at the icon size. Creatures get one too." },
        { kind = "seg", suffix = "ptStyle", og = true, label = "Portrait look", frames = UNIT4, options = Style.PORTRAIT_STYLES, sub = true,
          needs = "portrait", nl = "Portrait",
          tip = "Face is the unit's face. Mosaic lays a block grid over it. Glyph is the class icon instead of a face." },
        { kind = "seg", suffix = "ptPlace", og = true, label = "Portrait place", frames = UNIT4, options = Style.PORTRAIT_PLACES, sub = true,
          needs = "portrait", nl = "Portrait",
          tip = "In row is today's spot. Slab is a full height block beside the bars. Hanging sits outside the frame. A tall frame keeps it in the row." },
        { kind = "sl", suffix = "ptSize", og = true, label = "Portrait size", frames = UNIT4, min = 24, max = 80, step = 2, unit = "px", sub = true,
          needs = "portrait", nl = "Portrait", tip = "The slab's width, or the hanging portrait's width and height." },
        { kind = "seg", suffix = "ptRing", og = true, label = "Portrait ring", frames = UNIT4, options = Style.PORTRAIT_RINGS, sub = true,
          needs = "portrait", nl = "Portrait", tip = "A thin ring around the portrait in the unit's class or reaction colour, or violet." },
        { kind = "sw", suffix = "cast", label = "Cast bar on the frame", frames = { "target", "focus", "boss" },
          tip = "A thin cast bar under the frame with the spell name. Another unit's cast times may be hidden from addons." },
        { kind = "sw", suffix = "pvp", label = "PvP flag", frames = { "player", "target", "focus", "party" },
          tip = "A small PVP tag on the name row when the unit is flagged. On your own frame it counts down the minutes until you drop the flag." },
        { kind = "sw", suffix = "pvpTimer", label = "PvP countdown", frames = { "player" },
          tip = "After you leave a contested area, a PVP tag with the minutes and seconds until you drop the flag. Shows only while that timer runs, even with PvP flag off." },
        { kind = "sw", suffix = "leader", label = "Group leader crown", frames = { "player", "party" },
          tip = "A small crown on the leader of your group." },
    } },
    { title = "Aggro", tip = "Who a mob is attacking, and how close you are to pulling it. Read live in combat: on this client the threat numbers are not hidden from addons.", rows = {
        { kind = "sw", suffix = "threat", label = "Aggro status", frames = Except("pet"),
          tip = "Target, focus and boss: the border goes orange as you near the top of that mob's threat, pink when it turns to you. Player: pink while any mob is on you. Party and raid: pink on whoever a mob is attacking." },
        { kind = "swatch", label = "Colours", frames = Except("pet"), sub = true, needs = "threat", nl = "Aggro status",
          colors = { { { 1, 0.7137, 0.2824 }, "close" }, { AGGRO_PINK, "has aggro" } } },
        { kind = "sl", suffix = "threatW", label = "Border thickness", frames = Except("pet"), min = 1, max = 6, step = 1, unit = "px",
          sub = true, needs = "threat", nl = "Aggro status",
          tip = "How thick the aggro border is, drawn inward from the frame's edge. 2 on the player, target, focus and boss frames and 1 on party and raid is the look you have now. Raise it to see at a glance who a mob is on." },
        { kind = "sw", suffix = "threatPct", label = "Aggro %", frames = Except("pet", "player"), sub = true, needs = "threat", nl = "Aggro status",
          tip = "Share of the mob's threat, 100 means it is on them. Target, focus and boss: yours on that mob. Party and raid: each member's on your target." },
        { kind = "sl", suffix = "threatX", label = "Aggro % offset", frames = Except("pet", "player"), min = -60, max = 60, step = 1, unit = "px",
          sub = true, needs = "threatPct", nl = "Aggro %", tip = "Below 0 moves it left, above 0 moves it right." },
        { kind = "seg", suffix = "threatSide", label = "Aggro % side", frames = Except("pet", "player"), sub = true, needs = "threatPct", nl = "Aggro %",
          options = { { "left", "Left" }, { "right", "Right" } },
          tip = "Which side of the frame the percent sits on. Right is where it is now; Left moves it to the other corner, clear of whatever covers the right one. The offset above still nudges it." },
        { kind = "sl", suffix = "threatSize", label = "Aggro % size", frames = Except("pet", "player"), min = 6, max = 24, step = 1, unit = "px",
          sub = true, needs = "threatPct", nl = "Aggro %",
          tip = "Text size of the percent. 10 on the target, focus and boss frames and 8 on party and raid is the size you have now." },
    } },
    { title = "Markers", tip = "Small coloured squares in a corner of each frame. Auras can only be read out of combat on this client: in a fight the markers hold what they showed when it started, until the fight ends.", rows = {
        { kind = "sw", suffix = "mkHot", label = "My heal over time", frames = GROUP,
          tip = "One square per heal over time you cast on them, in that spell's colour. Only yours." },
        { kind = "sw", suffix = "dispelEdge", label = "Debuff border", frames = { "raid" },
          tip = "The frame border takes the colour of a debuff you can remove, as today." },
        { kind = "sw", suffix = "mkDebuff", label = "Debuff markers", frames = { "raid" },
          tip = "One square per debuff type on them. Party shows these as icons beside the row instead (Cleanse and missing buffs)." },
        { kind = "seg", suffix = "mkDebuffWho", label = "Show", frames = { "raid" }, sub = true, needs = "mkDebuff", nl = "Debuff markers",
          options = { { "mine", "Ones I can remove" }, { "all", "All" } } },
        { kind = "sw", suffix = "mkMagic", label = "Magic", frames = { "raid" }, sub = true, needs = "mkDebuff", nl = "Debuff markers" },
        { kind = "sw", suffix = "mkCurse", label = "Curse", frames = { "raid" }, sub = true, needs = "mkDebuff", nl = "Debuff markers" },
        { kind = "sw", suffix = "mkPoison", label = "Poison", frames = { "raid" }, sub = true, needs = "mkDebuff", nl = "Debuff markers" },
        { kind = "sw", suffix = "mkDisease", label = "Disease", frames = { "raid" }, sub = true, needs = "mkDebuff", nl = "Debuff markers" },
        { kind = "swatch", label = "Colours", frames = { "raid" }, sub = true, needs = "mkDebuff", nl = "Debuff markers", colors = DispelSwatches() },
        { kind = "sw", suffix = "mkBuff", label = "Missing buff markers", frames = { "raid" },
          tip = "A dim red square when they are missing a buff you can cast. A buff that is up never shows, whoever cast it." },
        { kind = "sl", suffix = "mkSize", label = "Marker size", frames = GROUP, min = 3, max = 12, step = 1, unit = "px" },
        { kind = "seg", suffix = "mkPos", label = "Corner", frames = GROUP, options = CORNERS },
    } },
    { title = "Cleanse and missing buffs", tip = "Icons beside each party row: debuffs you can cleanse first, then buffs you can cast that the member is missing. They sit outside the frames so nothing moves when they come and go.", rows = {
        { kind = "sw", suffix = "alerts", label = "Alert icons", frames = { "party" } },
        { kind = "seg", suffix = "alertSide", label = "Side", frames = { "party" }, sub = true, needs = "alerts", nl = "Alert icons",
          options = { { "left", "Left" }, { "right", "Right" } },
          tip = "Left by default: with the Gunsight HUD on, the right side runs into the cast bar." },
        { kind = "sl", suffix = "alertSize", label = "Icon size", frames = { "party" }, min = 14, max = 32, step = 1, unit = "px", sub = true,
          needs = "alerts", nl = "Alert icons" },
        { kind = "sl", suffix = "alertMax", label = "Most icons per row", frames = { "party" }, min = 1, max = 5, step = 1, sub = true,
          needs = "alerts", nl = "Alert icons" },
        { kind = "sw", suffix = "alertCleanse", label = "Debuffs you can cleanse", frames = { "party" }, sub = true, needs = "alerts", nl = "Alert icons",
          tip = "Ringed in the dispel colour: magic blue, curse purple, poison green, disease brown. Only types your class can remove." },
        { kind = "sw", suffix = "alertBuffs", label = "Missing buffs", frames = { "party" }, sub = true, needs = "alerts", nl = "Alert icons",
          tip = "Dim red icon of the buff, only for buffs you know. A buff that is up never shows, whoever cast it." },
    } },
}
for _, buffRow in ipairs(BuffRows()) do
    table.insert(Bars.SECTIONS[#Bars.SECTIONS].rows, buffRow)
end

-- What a frame's rows already change on the live frame. Unit frames apply every row; the party, raid and pet frames list
-- theirs, and the rest show greyed with a reason instead of doing nothing silently.
Bars.WIRED = {
    raid = { w = true, alpha = true, nameSize = true, role = true, raidLook = true, raidFmt = true, hpH = true, mpH = true,
             hpTs = true, bgAlpha = true, threat = true, threatPct = true, threatX = true, threatW = true, threatSide = true,
             threatSize = true, mkHot = true, dispelEdge = true,
             mkDebuff = true, mkDebuffWho = true, mkMagic = true, mkCurse = true, mkPoison = true, mkDisease = true,
             mkBuff = true, mkSize = true, mkPos = true },
    party = { alpha = true, w = true, hpStyle = true, mpStyle = true, bgAlpha = true, threat = true, threatPct = true,
              threatX = true, threatW = true, threatSide = true, threatSize = true, mkHot = true, mkSize = true, mkPos = true, alerts = true, alertSide = true, alertSize = true,
              alertMax = true, alertCleanse = true, alertBuffs = true,
              name = true, nameSize = true, nameX = true, classIcon = true, iconX = true, level = true, levelSize = true, levelX = true,
              role = true, lowTag = true, pet = true, portrait = true, pvp = true, leader = true, hpH = true, mpH = true, hpFmt = true, hpTs = true,
              hpTa = true, hpTx = true, mpFmt = true, mpTs = true, mpTa = true, mpTx = true },
    pet = {},
}
local NOT_WIRED = "This setting is not applied to this frame yet."
function Bars.IsWired(frame, suffix)
    local set = Bars.WIRED[frame]
    return set == nil or set[suffix] == true
end

-------------------------------------------------------------------------------
-- Row building
-------------------------------------------------------------------------------

local function RowShown(row, frame)
    if not (row.frames == nil or Is(row.frames, frame)) then return false end
    if row.styles and not Is(row.styles, Style.Get(frame, "frameStyle")) then return false end
    return true
end

local function SectionShown(sec, frame)
    for _, row in ipairs(sec.rows) do
        if RowShown(row, frame) then return true end
    end
    return false
end

local function Family(frame)
    return Is(UNIT4, frame) and "unit4" or "other"
end

local function Limits(row, frame)
    if row.lim then
        local lim = row.lim[Family(frame)]
        return lim[1], lim[2], lim[3]
    end
    if row.derived then
        local lo, hi = Style.HeightRange(frame)
        return lo, hi, row.step
    end
    return row.min, row.max, row.step
end

local function UnitFormat(row)
    if row.unit == "%" then return "%s%%" end
    if row.unit then return "%s " .. row.unit end
    return "%s"
end

-- Builds one row of a section for the page described by ctx (ctx.frame() is the picked frame key).
local function BuildRow(content, row, ctx)
    local suffix = row.suffix
    local function frame() return ctx.frame() end
    local entry = {
        label = row.label, tip = row.tip, sub = row.sub, regKey = suffix and ("bars." .. suffix) or nil,
        when = function() return RowShown(row, frame()) end,
        isChanged = function() return Style.IsStored(frame(), row.derived and "hpH" or suffix) end,
        reset = function() Style.Reset(frame(), row.derived and "hpH" or suffix) end,
    }
    if row.needs or row.og or row.notWhen or row.only or Bars.WIRED[ctx.firstFrame] ~= nil or ctx.firstFrame ~= frame() then
        local needsReason = row.needs and ("Requires |cffffffff" .. (row.nl or row.needs) .. "|r to be on.") or nil
        entry.enabled = function()
            if row.suffix and not Bars.IsWired(frame(), row.derived and "hpH" or row.suffix) then entry.reason = NOT_WIRED; return false end
            if row.needs and Style.Get(frame(), row.needs) ~= true then entry.reason = needsReason; return false end
            if row.og and Is(UNIT4, frame()) and Style.Get(frame(), "frameStyle") ~= "og" then entry.reason = STYLE_NOT_OG; return false end
            if row.only and Style.Get(frame(), row.only[1]) ~= row.only[2] then
                entry.reason = "Requires |cffffffff" .. (row.nl or row.only[1]) .. "|r."
                return false
            end
            if row.notWhen and Style.Get(frame(), row.notWhen[1]) == row.notWhen[2] then
                entry.reason = "Requires |cffffffff" .. (row.nl or row.notWhen[1]) .. "|r."
                return false
            end
            return true
        end
        entry.reason = needsReason or NOT_WIRED
    end
    if row.derived then
        entry.get = function() return Style.FrameHeight(frame()) end
        entry.set = function(value) return Style.SetFrameHeight(frame(), value) end
    else
        entry.get = function() return Style.Get(frame(), suffix) end
        entry.set = function(value) return Style.Set(frame(), suffix, value) end
    end

    if row.kind == "pbuff" then
        -- one of the player's own party buffs: the switch /fsparty buff saves, applied to the tray at once
        local shared, buff = FS.PartyFrames.shared, row.buff
        entry.regKey = "pbuff." .. buff.key
        entry.when = function() return RowShown(row, frame()) and PlayerClassToken() == row.class end
        entry.get = function() return shared.BuffEnabled(buff) end
        entry.set = function(value) return shared.SetBuff(buff.key, value) end
        entry.isChanged = function()
            local saved = shared.SavedBuffValue(buff)
            return saved ~= nil and saved ~= buff.default
        end
        entry.reset = function() shared.SetBuff(buff.key, nil) end
        return UI.Toggle(content, entry)
    end
    if row.kind == "copy" or row.kind == "reset" then
        local options = FS.FrameOptions
        local function when() return RowShown(row, frame()) and options ~= nil end
        if row.kind == "reset" then
            return UI.Button(content, { label = row.label, tip = row.tip, text = "Reset", warn = true, when = when,
                confirm = function() return "Put every setting of the " .. (Style.LABELS[frame()] or frame()) .. " frame back to its default?" end,
                onClick = function() if options then options.ResetFrame(frame()) end end })
        end
        return UI.Dropdown(content, { label = row.label, tip = row.tip, when = when,
            items = function()
                local out = {}
                for _, id in ipairs(UNIT4) do
                    if id ~= frame() then out[#out + 1] = { value = id, text = Style.LABELS[id] or id } end
                end
                return out
            end,
            text = function() return "Choose a frame" end,
            get = function() return nil end,
            set = function(value) if options and value then options.Copy(value, frame()) end return true end })
    end
    if row.kind == "swatch" then
        return UI.Swatch(content, { label = row.label, sub = row.sub, colors = row.colors, tip = row.tip,
            when = entry.when, enabled = entry.enabled, reason = entry.reason })
    end
    local built
    if row.kind == "sw" then
        built = UI.Toggle(content, entry)
    elseif row.kind == "sl" then
        local lo, hi, step = Limits(row, ctx.firstFrame)
        entry.min, entry.max, entry.step, entry.fmt = lo, hi, step, UnitFormat(row)
        built = UI.Slider(content, entry)
    elseif row.kind == "seg" then
        if row.formats then
            entry.options = FormatOptions(Style.TEXT_FORMATS, row.kind2)
            if not Style.PercentAvailable(row.kind2) then
                entry.tip = (row.tip and (row.tip .. "\n") or "") .. FMT_TIP_UNAVAILABLE
            end
        else
            entry.options = OptionList(row.options)
        end
        built = UI.Segmented(content, entry)
    elseif row.kind == "dd" then
        if row.options then
            entry.items = function()
                local out = {}
                for _, item in ipairs(row.options) do
                    local styles = FS.FrameStyles
                    if row.available ~= "style" or not styles or styles.Available(item[1]) then out[#out + 1] = { value = item[1], text = item[2] } end
                end
                return out
            end
            entry.text = function(value)
                for _, item in ipairs(row.options) do if item[1] == value then return item[2] end end
                return tostring(value)
            end
        else
            entry.items = function() return Bars.LookItems(frame(), suffix) end
            entry.text = function(value) return Bars.LookLabel(value) end
        end
        built = UI.Dropdown(content, entry)
    end
    if built and row.combat and built.fsEntry then
        -- a secure size waits out combat: the tip says so while it is true
        local record = built.fsEntry
        local base = record.opts.tip
        I.TrackState(function()
            local inCombat = type(InCombatLockdown) == "function" and InCombatLockdown()
            record.opts.tip = (base and (base .. "\n") or "") .. "Applies after combat." .. ""
            if not inCombat then record.opts.tip = base end
            if record.opts.tip then
                if not built.fsHelp then
                    built.fsHelp = UI.HelpIcon(built, "")
                    built.fsHelp:SetPoint("LEFT", built.fsLabel, "RIGHT", S.Q_GAP, 0)
                end
                I.RefreshTip(built)
            end
        end)
    end
    return built
end

local function LookName(value)
    for _, item in ipairs(Style.BAR_STYLES) do
        if item[1] == value then return item[2] end
    end
    return tostring(value)
end
Bars.LookLabel = LookName

-- The looks a frame's bar offers: every look whose builder exists (FrameHelpers.CreateBarLook, ticket C1d).
function Bars.LookItems(frame, _)
    local out = {}
    for _, item in ipairs(Style.BAR_STYLES) do
        if Style.LookAvailable(item[1], frame) then out[#out + 1] = { value = item[1], text = item[2] } end
    end
    return out
end

-- Section builders other lanes' tickets add after the shared ones (extras, aggro, markers, alert tray): each is
-- { title, tip, rows } like SECTIONS, appended in order.
function Bars.AddSection(sec)
    Bars.SECTIONS[#Bars.SECTIONS + 1] = sec
end

-------------------------------------------------------------------------------
-- The preview band
-------------------------------------------------------------------------------

local BAND_H = 168       -- header row plus the stage
local HEAD_H = 28
local STAGE_PAD = 12

local function PickerButton(parent, label)
    local b = I.MakeButton(parent, { height = S.SEG_H, ring = C.line, textColor = C.muted, chamfer = 4, size = S.TEXT, glow = 0, text = label })
    b:SetWidth(S.Snap(b.fsLabel:GetStringWidth() + 2 * S.SEG_PAD_X))
    return b
end
Bars.PickerButton = PickerButton

-- Paints a picker button as picked or not.
function Bars.MarkPicker(b, selected)
    b.fsSelected = selected
    if selected then
        I.Restyle(b, C.cyan, C.cyan, I.Mix(C.ink, C.cyan, 0.2), 0.5)
    else
        I.Restyle(b, C.line, C.muted, C.ink, 0)
    end
end

-- hover: the row the pointer is on turns its feature on in the preview for the moment
local active = nil     -- the preview of the tab on screen: { page, tab, redraw = fn(override) }

CW.On("rowEnter", function(entry)
    if not (active and entry.page == active.page and entry.tab == active.tab) then return end
    local suffix = type(entry.key) == "string" and entry.key:match("^bars%.(.+)$")
    if suffix and entry.kind == "switch" then active.redraw({ suffix = suffix, value = true }) end
    -- a switch of another page's own (Bars.HOVER, e.g. the pet bar's pieces) turns on through Style.hover
    if not suffix and entry.kind == "switch" and Bars.HOVER and Bars.HOVER[entry.key] then active.redraw({ hover = entry.key }) end
end)
CW.On("rowLeave", function(entry)
    if active and entry.page == active.page and entry.tab == active.tab then active.redraw(nil) end
end)

-- spec: { page, tab, frames = { keys }, header = function(band, ctx) }
-- Builds the preview band, then every section of Bars.SECTIONS for the frames of the page.
function Bars.BuildStyleTab(content, spec)
    local frames = spec.frames
    local ctx = { firstFrame = frames[1], page = spec.page, tab = spec.tab }
    function ctx.frame()
        if #frames == 1 then return frames[1] end
        local picked = Config.Get("bars.module")
        if Is(frames, picked) then return picked end
        return frames[1]
    end

    local band = UI.Band(content, BAND_H)
    local stage
    local previews = {}
    local picker = {}
    if band then
        local title = I.Label(band, "PREVIEW", S.TEXT, C.violet)
        title:SetPoint("TOPLEFT", band, "TOPLEFT", 0, -6)
        local help = UI.HelpIcon(band, spec.previewTip or "The frame as it is drawn with the settings below. Pointing at a setting turns that feature on here for a moment.")
        help:SetPoint("LEFT", title, "RIGHT", S.Q_GAP, 0)
        if #frames > 1 then
            local prev
            for _, key in ipairs(frames) do
                local b = PickerButton(band, Style.LABELS[key])
                if prev then b:SetPoint("LEFT", prev, "RIGHT", S.SEG_GAP, 0) else b:SetPoint("LEFT", help, "RIGHT", S.CTL_GAP * 2, 0) end
                b:SetScript("OnClick", function()
                    Config.Set("bars.module", key)
                    CW.RefreshAll()
                end)
                picker[key] = b
                prev = b
            end
        end
        if spec.header then spec.header(band, ctx, title, help) end
        stage = CreateFrame("Frame", nil, band)
        stage:SetPoint("TOPLEFT", band, "TOPLEFT", 0, -HEAD_H)
        stage:SetPoint("BOTTOMRIGHT", band, "BOTTOMRIGHT", 0, 0)
    end

    local override = nil
    local function Redraw(with)
        override = with
        if not stage then return end
        local key = ctx.frame()
        local def = Bars.frames[key]
        if not previews[key] and def and def.preview then
            previews[key] = def.preview(stage, key) or false
        end
        for other, p in pairs(previews) do
            if p and other ~= key then p.frame:Hide() end
        end
        local p = previews[key]
        if not p then return end
        Style.override = override and override.suffix and { frame = key, suffix = override.suffix, value = override.value } or nil
        Style.hover = override and override.hover or nil
        local ok, err = pcall(p.Restyle)
        Style.override = nil
        Style.hover = nil
        if not ok then I.Forward(err) end
        local w, h = p.frame:GetWidth(), p.frame:GetHeight()
        local room = BAND_H - HEAD_H - 2 * STAGE_PAD
        local scale = (h and h > room) and (room / h) or 1
        p.frame:SetScale(scale)
        p.frame:ClearAllPoints()
        p.frame:SetPoint("CENTER", stage, "CENTER", 0, 0)
        p.frame:Show()
    end
    if band then
        active = { page = spec.page, tab = spec.tab, redraw = Redraw }
        CW.On("select", function(page, tab)
            if page == spec.page and tab == spec.tab then active = { page = spec.page, tab = spec.tab, redraw = Redraw } end
        end)
        I.Track(function()
            local key = ctx.frame()
            for k, b in pairs(picker) do
                local selected = k == key
                b.fsSelected = selected
                if selected then
                    I.Restyle(b, C.cyan, C.cyan, I.Mix(C.ink, C.cyan, 0.2), 0.5)
                else
                    I.Restyle(b, C.line, C.muted, C.ink, 0)
                end
            end
            Redraw(override)
        end)
    end

    if spec.before then spec.before(content, ctx) end
    for _, sec in ipairs(Bars.SECTIONS) do
        UI.Section(content, {
            title = sec.title, tip = sec.tip,
            when = function() return SectionShown(sec, ctx.frame()) end,
        })
        for _, row in ipairs(sec.rows) do
            BuildRow(content, row, ctx)
        end
    end
    return ctx
end
