-- Forever STUwave: Config page, Gunsight HUD
-- Three tabs: Pieces (the master switch and the pieces), Target side (areas, tags, the target box bars) and Player side.
-- The class module rows moved to the Class modules page. Keys are today's real ones (Gunsight.PieceConfigKey and the
-- module SETTINGS tables); a module that is absent just leaves its group out.

local _, FS = ...

local CW = FS.ConfigWindow
local UI = CW.UI
local Config = FS.Config

local PIECE_ORDER = { "you", "tgt", "dot", "prc", "buff", "shard" }
local PIECE_LABELS = {
    you = "Your cast bar", tgt = "Target cast bar", dot = "Target side areas",
    shard = "Soul shards", prc = "Proc posts", buff = "Buff reminders",
}
local AREA_LABELS = {
    debuffsH = "Target Debuffs Horizontal", debuffsV = "Target Debuffs Vertical", class = "Class Module", cooldowns = "Cooldowns",
    empty = "Empty",
}
local MASTER_LABEL = "Gunsight HUD"

local function AreaItems()
    local items = {}
    for i, id in ipairs(FS.Gunsight.AREA_IDS) do items[i] = { value = id, text = AREA_LABELS[id] } end
    return items
end

local function AreaDropdown(content, label, which)
    local Gunsight = FS.Gunsight
    UI.Dropdown(content, {
        label = label,
        get = function() return Gunsight.GetArea(which) end,
        text = function(id) return AREA_LABELS[id] end,
        items = AreaItems,
        set = function(id) Gunsight.SetArea(which, id) end,
        regKey = "gunsight.area." .. which,
    })
end

local CLASS_ICON_TIP = "Shows the target's class icon in a corner tile on the target box when the target is a player. "
    .. "Nothing is drawn for creatures, or when the game hides the class during combat."

local tabs = {
    { key = "pieces", label = "Pieces", build = function(content)
        local Gunsight = FS.Gunsight
        if not (Gunsight and Gunsight.PIECES) then return end
        UI.Section(content, { title = "Gunsight" })
        UI.Toggle(content, {
            label = MASTER_LABEL, key = Gunsight.CONFIG_ENABLED, master = true, reload = Gunsight.NeedsReload,
            tip = "Master switch for the whole HUD. Off hands the cast bars back to the standard ones at once. "
                .. "A Gunsight that was off at login, or the classic combat HUD, needs /reload.",
        })
        local show, fade = Gunsight.SHOW_SETTING, Gunsight.FADE_SETTING
        if show and fade then
            UI.Segmented(content, {
                label = show.label, key = show.key, tip = show.tip, options = show.options,
                needs = Gunsight.CONFIG_ENABLED, nl = MASTER_LABEL,
            })
            UI.Slider(content, {
                label = fade.label, key = fade.key, tip = fade.tip, min = fade.min, max = fade.max, step = fade.step, fmt = "%d%%",
                sub = true, needs = Gunsight.CONFIG_ENABLED, nl = MASTER_LABEL,
                enabled = function() return Gunsight.ShowMode() ~= "always" end,
                reason = "Only applies when When it shows is not Always.",
            })
        end
        UI.Section(content, { title = "Pieces", two = true })
        local known = {}
        for _, key in ipairs(Gunsight.PIECES) do known[key] = true end
        for _, key in ipairs(PIECE_ORDER) do
            if known[key] then
                UI.Toggle(content, {
                    label = PIECE_LABELS[key], key = Gunsight.PieceConfigKey(key),
                    needs = Gunsight.CONFIG_ENABLED, nl = MASTER_LABEL,
                })
            end
        end
    end },
    { key = "target", label = "Target side", build = function(content)
        local Gunsight = FS.Gunsight
        if not (Gunsight and Gunsight.PIECES) then return end
        if FS.GunsightTargetCast and Gunsight.LOOK_KEY then
            UI.Section(content, {
                title = "Target look",
                tip = "Full: the target box, its cast bar and the two areas. The other three show only what your target is casting, and "
                    .. "only while it casts, so nothing covers the enemies around you. Warriors start on Cast bar.",
            })
            UI.Segmented(content, {
                label = "Shows", key = Gunsight.LOOK_KEY,
                options = {
                    { value = "full", text = "Full" }, { value = "bar", text = "Cast bar" },
                    { value = "feet", text = "Under you" }, { value = "tag", text = "Small tag" },
                },
                tip = "Cast bar: the target cast bar at your side. Under you: a wide bar under your character. Small tag: a small plate "
                    .. "at your shoulder. Under you and Small tag can be moved in the layout editor (Target cast).",
            })
            UI.Toggle(content, {
                label = "Keep the target areas", key = Gunsight.LOOK_AREAS_KEY,
                enabled = function() return Gunsight.TargetLook() ~= "full" end, reason = "Full always shows the areas.",
                tip = "The two areas below (your debuffs, your class module) stay up beside a small look. Off, only the cast shows.",
            })
        end
        UI.Section(content, {
            title = "Target side",
            tip = "Target debuffs shows only the debuffs you applied. Class Module shows your class's own resource: soul shards, seals, combo points. "
                .. "Cooldowns shows your spells that are cooling.",
        })
        AreaDropdown(content, "Upper area", "upper")
        AreaDropdown(content, "Lower area", "lower")
        local Dots = FS.GunsightDots
        if Dots and Dots.SETTINGS and Dots.SETTINGS.keepFallen then
            UI.Toggle(content, {
                label = "Keep fallen-off debuffs as a reapply reminder", key = Dots.SETTINGS.keepFallen.key,
                tip = "When a debuff you applied runs out on your target during a fight, its row or chip stays with a red outline "
                    .. "as a reminder to apply it again. It clears when you reapply it, change target, or the fight ends.",
            })
        end
        local Cds = FS.GunsightCooldowns
        if Cds and Cds.SETTINGS then
            local S = Cds.SETTINGS
            UI.Section(content, {
                title = "Cooldowns area",
                tip = "Cooldowns lists your spells that are cooling, soonest back first, and the ones that just came back "
                    .. "in a strip on top. In combat the times are estimates from your own casts.",
            })
            UI.Slider(content, {
                label = "Shortest cooldown listed", key = S.min.key, min = S.min.min, max = S.min.max, step = S.min.step,
                fmt = "%d s", tip = "Spells with a shorter cooldown than this are left out.",
            })
            UI.Toggle(content, {
                label = "Flash a spell that comes back", key = S.flash.key,
                tip = "A short white flash on a spell's icon when it is ready again.",
            })
        end
        local Tags = FS.GunsightTags
        if Tags and Tags.SETTINGS then
            local T = Tags.SETTINGS
            UI.Section(content, { title = "Target box tags", tip = "Small tags on the target info box.", two = true })
            for _, tag in ipairs({
                { "Level and rank", "level" }, { "Player class icon", "classIcon", CLASS_ICON_TIP },
                { "Health percent", "health" }, { "Target of target", "tot" },
            }) do
                local setting = T[tag[2]]
                if setting and setting.key then UI.Toggle(content, { label = tag[1], key = setting.key, tip = tag[3] }) end
            end
        end
        local Boxes = FS.GunsightBoxes
        if Boxes and Boxes.SETTINGS then
            local B = Boxes.SETTINGS
            UI.Section(content, { title = "Target health and resource" })
            UI.Slider(content, {
                label = "Health bar height", key = B.hpHeight.key, min = B.hpHeight.min, max = B.hpHeight.max,
                step = B.hpHeight.step, fmt = "%d px",
            })
            UI.Slider(content, {
                label = "Resource bar height", key = B.powerHeight.key, min = B.powerHeight.min, max = B.powerHeight.max,
                step = B.powerHeight.step, fmt = "%d px",
            })
            UI.Slider(content, {
                label = "Bar width", key = B.width.key, min = B.width.min, max = B.width.max, step = B.width.step,
                fmt = "%d%%", tip = "Percent of the target name width.",
            })
            UI.Toggle(content, { label = "Show numbers", key = B.numbers.key })
            UI.Segmented(content, {
                label = "Number format", key = B.numberFormat.key, options = Boxes.NUMBER_FORMATS, sub = true,
                needs = B.numbers.key, nl = "Show numbers",
                enabled = function() return Config.Get(B.numbers.key) == true end,
            })
            UI.Slider(content, {
                label = "Number size", key = B.numberSize.key, min = B.numberSize.min, max = B.numberSize.max,
                step = B.numberSize.step, fmt = "%d px", sub = true, needs = B.numbers.key, nl = "Show numbers",
                enabled = function() return Config.Get(B.numbers.key) == true end,
                tip = "The box grows upward to fit. A value too long for its half steps down in size.",
            })
        end
    end },
    { key = "player", label = "Player side", build = function(content)
        local Gunsight = FS.Gunsight
        if not (Gunsight and Gunsight.PIECES) then return end
        -- My buffs is deferred to the next release behind FS.Features.myBuffs (set in GunsightMyBuffs.lua); off, it has no row.
        if FS.GunsightPlayerCast and Gunsight.YOU_LOOK_KEY then
            UI.Section(content, {
                title = "Your look",
                tip = "Full: your cast bar is always up and the box joins it while you cast. The other three show only your own cast, and "
                    .. "only while you cast. Warriors start on Cast bar.",
            })
            UI.Segmented(content, {
                label = "Shows", key = Gunsight.YOU_LOOK_KEY,
                options = {
                    { value = "full", text = "Full" }, { value = "bar", text = "Cast bar" },
                    { value = "feet", text = "Under you" }, { value = "tag", text = "Small tag" },
                },
                tip = "Cast bar: your cast bar in its usual place. Under you: a slim bar under your character, below the target's. Small "
                    .. "tag: a small plate at your left shoulder. Under you and Small tag can be moved in the layout editor (Your cast).",
            })
        end
        local myBuffs = FS.Features and FS.Features.myBuffs == true
        UI.Section(content, {
            title = "Player side",
            tip = myBuffs and "My buffs is the plate left of the next cast tile. Next cast is the tile for your next spell."
                or "Next cast is the tile for your next spell.",
        })
        if myBuffs then UI.Toggle(content, { label = "My buffs", key = Gunsight.PieceConfigKey("mybuffs") }) end
        UI.Toggle(content, { label = "Next cast", key = Gunsight.PieceConfigKey("next") })
    end },
}

CW.RegisterCategory({ key = "gunsight", label = "Gunsight HUD", group = "SCREEN", order = 1, tabs = tabs })
