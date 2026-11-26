-- Forever STUwave: Config page, Party frames
-- Frames tab: the party frames' own switch (PartyFrames.lua). The Style tab is the shared style blocks (ConfigPageBars.lua).
-- Move and Reset position are not here: moving and resetting happen in the layout editor (/fsedit).

local _, FS = ...

local CW = FS.ConfigWindow
local UI = CW.UI

local TIP = "The party frames have their own switch. They follow it with the Gunsight HUD on or off, and the Party Frame key "
    .. "on the Console moves it too."

CW.RegisterCategory({
    key = "party", label = "Party frames", group = "FRAMES", order = 2,
    tabs = {
        { key = "frames", label = "Frames", build = function(content)
            local party = FS.PartyFrames
            UI.Section(content, { title = "Party frames" })
            if party and party.CONFIG_KEY then
                UI.Toggle(content, { label = "Show party frames", key = party.CONFIG_KEY, tip = TIP })
            end
        end },
        { key = "style", label = "Style", build = function(content)
            if FS.ConfigBars then
                FS.ConfigBars.BuildStyleTab(content, { page = "party", tab = "style", frames = { "party" },
                    previewTip = "A party row as it is drawn with the settings below. Pointing at a setting turns that feature on here for a moment." })
            end
        end },
    },
})

-- Two rows of the shared Style blocks that belong to this lane (ConfigPageBars.lua builds them like every other row): the
-- Party frame style pick, next to the unit frames' own, and Link with, under Copy from in the Copy style section.
do
    local Bars = FS.ConfigBars
    local styles, link = FS.PartyStyles, FS.FrameLink
    if Bars and Bars.SECTIONS then
        for _, sec in ipairs(Bars.SECTIONS) do
            for at, row in ipairs(sec.rows) do
                if styles and row.suffix == "frameStyle" and not row.partyStyle then
                    table.insert(sec.rows, at + 1, { kind = "dd", suffix = "frameStyle", label = "Style", frames = { "party" }, partyStyle = true,
                        options = styles.OPTIONS, available = "style",
                        tip = "Four looks for the party row. Picking one sets the bar looks, bar heights, health text and background opacity below; STUwave cut corner puts them back to today's. Ring is for the player, target, focus and boss frames, which are tall enough for it." })
                    if Bars.WIRED.party then Bars.WIRED.party.frameStyle = true end
                    break
                end
                if link and row.kind == "copy" and not row.linkAfter then
                    table.insert(sec.rows, at + 1, { kind = "dd", suffix = "link", label = "Link with", frames = sec.frames or { "player", "target", "focus", "boss" }, linkAfter = true,
                        options = link.OPTIONS,
                        tip = "Linked frames change together: a Style setting changed on one is changed on the other, until you set this back to None. Width stays each frame's own. Linking gives the other frame this frame's look." })
                    break
                end
            end
        end
    end
end
