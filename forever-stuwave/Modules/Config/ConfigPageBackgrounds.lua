-- Forever STUwave: Config page, Backgrounds
-- Look group, one tab. How see-through the dark fills behind the HUD are (Core/Backgrounds.lua): one setting for all of them,
-- an optional value of its own for each part, and how solid an empty action slot is (Modules/ActionBars/ActionBars.lua owns
-- that key). Only fills change; borders, glows, icons, text, bars and the floor grid stay as they are. The rule is printed in
-- the ? tips: a frame's own Background opacity times the part's percent.

local _, FS = ...

local CW = FS.ConfigWindow
local UI = CW.UI
local B = FS.Backgrounds
if not B then return end

local function BuildPage(content)
    UI.Section(content, {
        title = "Background opacity",
        tip = "How see-through the dark fills behind the HUD are. 100% is the look you have now. Only the fills change: borders, glows, icons, text, bars and the floor grid stay solid. A frame's own Background opacity setting still counts and multiplies with this one, so 80% on a frame under 50% here draws at 40%.",
    })
    UI.Slider(content, {
        label = "All backgrounds", key = B.GLOBAL_KEY, min = 0, max = 100, step = 5, fmt = "%d%%",
        tip = "The opacity of every background below that has no value of its own. 0% draws no fill at all, so the borders and text stand alone. This window and the layout editor always stay solid so they stay readable.",
    })

    UI.Section(content, {
        title = "Each part", fold = true,
        tip = "Give one part its own opacity. Turn its switch on and set the value; off, the part follows All backgrounds.",
    })
    for _, row in ipairs(B.SURFACES) do
        UI.Toggle(content, {
            label = row.label .. " (own value)", key = B.OwnKey(row.key),
            tip = row.tip .. " On: this part uses its own opacity below. Off: it follows All backgrounds.",
        })
        UI.Slider(content, {
            label = "Opacity", key = B.ValueKey(row.key), min = 0, max = 100, step = 5, fmt = "%d%%",
            sub = true, needs = B.OwnKey(row.key), nl = row.label .. " (own value)",
        })
    end

    local empty = FS.ActionBars and FS.ActionBars.EMPTY
    if empty then
        UI.Section(content, {
            title = "Empty slots",
            tip = "How solid an action button with nothing on it is, frame and fill both, on every bar.",
        })
        UI.Slider(content, {
            label = "Empty slot opacity", key = empty.key, min = empty.min, max = empty.max, step = empty.step, fmt = "%d%%",
            tip = "100% draws an empty slot as solid as a full one. A slot with an action is never changed, and every slot shows solid while you hold something on the cursor or the layout editor is open. A bar set to Hide empty slots draws nothing there whatever this says.",
        })
    end
end

CW.RegisterCategory({
    key = "backgrounds", label = "Backgrounds", group = "LOOK", order = 1,
    build = BuildPage,
})
