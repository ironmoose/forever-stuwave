-- Forever STUwave: Party frame style pick
-- Player, target, focus and boss wear one of five whole frame styles (FrameStyles.lua). A party row is a 187 by 52 strip, not a
-- portrait frame, so its pick is four row looks, each a set of the party settings that are wired today: the bar look of both
-- rails, the rail heights, the health text and the background opacity. Picking one writes those settings (bars.party.*) and
-- remembers the pick in bars.party.frameStyle; picking STUwave cut corner (the default) puts them back to today's values.
-- Every written key is an ordinary party setting, so the row can still be tuned after the pick and nothing new is drawn:
-- PartyFrames.lua already applies each of them in combat (rails, text and fill) or after it (a bar height is a secure size).
--   og        STUwave cut corner: laser rails, 9 and 9 high, percent text, the box fill (today)
--   fighting  Fighting game: slant cell bars, a taller health bar, a denser box
--   arcade    Arcade readout: LED segment bars and the health number
--   minimal   Minimal line: a thin flat health line, no mana rail, no text, no box fill
-- Ring is not offered for a row: its round portrait with dashes needs a frame as tall as it is wide.
-- Written to the Style tab's Frame style row for Party only (ConfigPageParty.lua).

local _, FS = ...

local Style = FS.FrameStyle
if not Style then return end

local Config = FS.Config

local PartyStyles = {}
FS.PartyStyles = PartyStyles

PartyStyles.OPTIONS = {
    { "og", "STUwave cut corner" }, { "fighting", "Fighting game" }, { "arcade", "Arcade readout" }, { "minimal", "Minimal line" },
}

-- What each pick writes. A key a pick does not list goes back to its default, so switching between picks never leaves the
-- last one's value behind.
PartyStyles.PRESETS = {
    og = {},
    fighting = { hpStyle = "slant", mpStyle = "slant", hpH = 14, mpH = 6, bgAlpha = 90 },
    arcade = { hpStyle = "led", mpStyle = "led", hpH = 12, mpH = 5, hpFmt = "number", mpFmt = "none", bgAlpha = 100 },
    minimal = { hpStyle = "flat", mpStyle = "flat", hpH = 3, mpH = 0, hpFmt = "none", mpFmt = "none", bgAlpha = 0 },
}

PartyStyles.KEYS = { "hpStyle", "mpStyle", "hpH", "mpH", "hpFmt", "mpFmt", "bgAlpha" }

local function Known(id)
    return PartyStyles.PRESETS[id] ~= nil
end

-- The pick the party saved (an unknown value reads as the default).
function PartyStyles.Current()
    local id = Style.Get("party", "frameStyle")
    return Known(id) and id or "og"
end

-- Writes the settings of `id`. A bar look this client cannot draw is left as it was.
function PartyStyles.Apply(id)
    local preset = PartyStyles.PRESETS[id]
    if not preset then return false end
    for _, suffix in ipairs(PartyStyles.KEYS) do
        local value = preset[suffix]
        if value == nil then
            if Style.IsStored("party", suffix) then Style.Reset("party", suffix) end
        elseif (suffix ~= "hpStyle" and suffix ~= "mpStyle") or Style.LookAvailable(value, "party") then
            Style.Set("party", suffix, value)
        end
    end
    return true
end

local applying = false
Style.OnChange("party", function(suffix)
    if suffix ~= "frameStyle" or applying then return end
    -- a profile switch brings every key at once: the settings it brought are the ones to keep
    if Config.Reapplying and Config.Reapplying() then return end
    applying = true
    local ok, err = pcall(PartyStyles.Apply, PartyStyles.Current())
    applying = false
    if not ok and FS.Layout and FS.Layout.ForwardError then FS.Layout.ForwardError(err) end
end)
