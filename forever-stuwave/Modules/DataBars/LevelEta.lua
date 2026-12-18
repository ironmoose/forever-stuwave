-- Forever STUwave: Data bar, LVL segment numbers
-- How far the player is from the next level, worked out from the XP of recent kills. This file is the figures only (the
-- samples, the estimate, the time text, the look setting); DataBar.lua draws them (its ETA table) and shows the tooltip.
-- It loads before DataBar.lua and fills FS.DataBarEta.
--
-- A kill is a CHAT_MSG_COMBAT_XP_GAIN message that starts like COMBATLOG_XPGAIN_FIRSTPERSON ("%s dies, you gain %d
-- experience."); the rested and group bonus texts that follow it share the start. Quest turn ins and the like read
-- "You gain %d experience." and are not kills. A message the addon cannot read (the global is missing, or the text is a
-- secret value) falls back to the next PLAYER_XP_UPDATE: its UnitXP change is taken as the kill, which cannot tell a
-- quest from a kill. Samples live for the session only (a ring of { at, xp }, timestamps from GetTime()).

local _, FS = ...

local Eta = {
    LOOK_KEY = "databar.eta.look",
    LOOK_DEFAULT = "tally",
    LOOKS = { "tally", "counter" },
    ROW_MAX = 20,        -- the most skulls (or lit cells) drawn; over this the tally folds to one skull and a count
    AVG_KILLS = 3,       -- kills left is worked out from the XP of this many of the latest kills
    WINDOW = 900,        -- seconds of kills the pace is worked out over
    RECENT = 180,        -- seconds: the recent pace, and how long without a kill counts as a stop
    MIN_SPAN = 60,       -- seconds: the shortest span the pace is divided by, so one kill does not read as a flood
    DROP_BELOW = 0.6,    -- the recent pace under this share of the window's pace is a drop
    HOURS_MAX = 9,       -- the time past this many hours reads ">9h"
    RING_MAX = 300,      -- samples kept
    CLAIM_WINDOW = 3,    -- seconds a message and an XP change have to find each other in
    EVENTS = { CHAT_MSG_COMBAT_XP_GAIN = true, PLAYER_XP_UPDATE = true, PLAYER_LEVEL_UP = true },
    kills = {},          -- { at, xp }, oldest first
    sync = {},           -- the last UnitXP and UnitXPMax read, for the fallback; the XP change waiting for a message; a message waiting for one
}
FS.DataBarEta = Eta

if FS.Config and FS.Config.RegisterDefault then
    FS.Config.RegisterDefault(Eta.LOOK_KEY, Eta.LOOK_DEFAULT)
end

local function IsPlain(v)
    return type(v) == "number" and not (FS.IsSecret and FS.IsSecret(v))
end

function Eta.Now()
    return type(GetTime) == "function" and GetTime() or 0
end

-- "tally" or "counter"; anything else a hand edited save holds reads as the default.
function Eta.Look()
    local config = FS.Config
    local value = config and config.Get and config.Get(Eta.LOOK_KEY)
    for _, look in ipairs(Eta.LOOKS) do
        if value == look then return look end
    end
    return Eta.LOOK_DEFAULT
end

-------------------------------------------------------------------------------
-- The XP message
-------------------------------------------------------------------------------

-- A Lua pattern for the start of a message made from a game format string: magic characters escaped, %s as (.-), %d as
-- (%d+), numbered forms (%1$s) as the same. Answers the pattern and which capture is the number, or nil when the format
-- has no number to read. There is no end anchor: the bonus texts come after.
function Eta.BuildPattern(format)
    if type(format) ~= "string" or format == "" then return nil end
    local parts, captures, numberAt, pos = {}, 0, nil, 1
    while pos <= #format do
        local from, to, kind = format:find("^%%%d*%$?([sd])", pos)
        if from then
            captures = captures + 1
            if kind == "d" then
                numberAt = numberAt or captures
                parts[#parts + 1] = "(%d+)"
            else
                parts[#parts + 1] = "(.-)"
            end
            pos = to + 1
        elseif format:sub(pos, pos + 1) == "%%" then
            parts[#parts + 1] = "%%"
            pos = pos + 2
        else
            local ch = format:sub(pos, pos)
            parts[#parts + 1] = ch:find("^[%^%$%(%)%%%.%[%]%*%+%-%?]") and ("%" .. ch) or ch
            pos = pos + 1
        end
    end
    if not numberAt then return nil end
    return "^" .. table.concat(parts), numberAt
end

-- The kill pattern from this client's own wording, built once.
function Eta.Pattern()
    local format = _G.COMBATLOG_XPGAIN_FIRSTPERSON
    if Eta.patternFor ~= format then
        Eta.patternFor = format
        Eta.pattern, Eta.numberAt = Eta.BuildPattern(format)
    end
    return Eta.pattern, Eta.numberAt
end

-- "kill" and the XP, "other" (a message that is not a kill), or "unreadable" (a secret message, no message text, or no
-- wording to match it against). A secret string is never indexed or matched.
function Eta.ParseKill(message)
    if FS.IsSecret and FS.IsSecret(message) then return "unreadable" end
    if type(message) ~= "string" then return "unreadable" end
    local pattern, at = Eta.Pattern()
    if not pattern then return "unreadable" end
    local ok, first, second, third = pcall(string.match, message, pattern)
    if not ok then return "unreadable" end
    local caught
    if at == 1 then caught = first elseif at == 2 then caught = second else caught = third end
    local xp = caught and tonumber(caught)
    if xp and xp > 0 then return "kill", xp end
    return "other"
end

-------------------------------------------------------------------------------
-- Samples
-------------------------------------------------------------------------------

-- One kill. Samples past the pace window go, but the latest AVG_KILLS stay whatever their age
-- (kills left needs them), and never more than RING_MAX.
function Eta.AddKill(xp, now)
    local kills = Eta.kills
    kills[#kills + 1] = { at = now, xp = xp }
    while #kills > Eta.AVG_KILLS and (#kills > Eta.RING_MAX or now - kills[1].at > Eta.WINDOW) do
        table.remove(kills, 1)
    end
end

function Eta.Reset()
    Eta.kills = {}
    Eta.sync = {}
end

-- UnitXP and UnitXPMax as plain numbers, or nil when the client lacks them or answers a secret.
function Eta.ReadXP()
    if type(UnitXP) ~= "function" or type(UnitXPMax) ~= "function" then return nil end
    local cur, max = UnitXP("player"), UnitXPMax("player")
    if not (IsPlain(cur) and IsPlain(max)) then return nil end
    return cur, max
end

-- The XP now, remembered so a later PLAYER_XP_UPDATE has something to measure its change from.
function Eta.Baseline()
    Eta.sync.xp, Eta.sync.max = Eta.ReadXP()
end

-- The fallback. A message that cannot be read arms it (or takes an XP change that already came); the next PLAYER_XP_UPDATE
-- is then the kill. A readable message of either kind settles any XP change near it, so a quest turn in never becomes one.
function Eta.OnChat(message, now)
    local sync = Eta.sync
    local kind, xp = Eta.ParseKill(message)
    if kind == "kill" then
        sync.armedAt, sync.change = nil, nil
        Eta.AddKill(xp, now)
        return true
    elseif kind == "other" then
        sync.armedAt, sync.change = nil, nil
        return false
    end
    local change = sync.change
    if change and now - change.at <= Eta.CLAIM_WINDOW then
        sync.change = nil
        Eta.AddKill(change.xp, now)
        return true
    end
    sync.armedAt = now
    return false
end

function Eta.OnXPUpdate(now)
    local sync = Eta.sync
    local cur, max = Eta.ReadXP()
    local last, lastMax = sync.xp, sync.max
    sync.xp, sync.max = cur, max
    if not (cur and last) then return false end
    local delta = cur - last
    if delta < 0 then delta = delta + (lastMax or 0) end   -- a level up: the old level's XP was spent
    if delta <= 0 then return false end
    if sync.armedAt and now - sync.armedAt <= Eta.CLAIM_WINDOW then
        sync.armedAt = nil
        Eta.AddKill(delta, now)
        return true
    end
    sync.change = { xp = delta, at = now }
    return false
end

-- One event of the segment. True when it added a kill.
function Eta.OnEvent(event, ...)
    if event == "CHAT_MSG_COMBAT_XP_GAIN" then
        return Eta.OnChat((...), Eta.Now())
    elseif event == "PLAYER_XP_UPDATE" then
        local unit = ...
        if unit ~= nil and not (FS.IsSecret and FS.IsSecret(unit)) and unit ~= "player" then return false end
        return Eta.OnXPUpdate(Eta.Now())
    end
    return false
end

-------------------------------------------------------------------------------
-- The estimate
-------------------------------------------------------------------------------

-- "38m" under an hour, "1h02" from an hour, ">9h" past HOURS_MAX hours; nil for a time that is not a number.
function Eta.FormatTime(seconds)
    if not IsPlain(seconds) or seconds ~= seconds or seconds == math.huge or seconds < 0 then return nil end
    local minutes = math.max(1, math.ceil(seconds / 60))
    if minutes > Eta.HOURS_MAX * 60 then return ">" .. Eta.HOURS_MAX .. "h" end
    if minutes < 60 then return ("%dm"):format(minutes) end
    return ("%dh%02d"):format(math.floor(minutes / 60), minutes % 60)
end

local function XPDisabled()
    if type(IsXPUserDisabled) ~= "function" then return false end
    local off = IsXPUserDisabled()
    if FS.IsSecret and FS.IsSecret(off) then return false end
    return off == true
end

-- At the top level: no XP to the next one, or the client says so.
local function AtMax(max)
    if IsPlain(max) and max <= 0 then return true end
    if type(IsPlayerAtEffectiveMaxLevel) == "function" then
        local at = IsPlayerAtEffectiveMaxLevel()
        if not (FS.IsSecret and FS.IsSecret(at)) and at == true then return true end
    end
    if type(GetMaxPlayerLevel) == "function" and type(UnitLevel) == "function" then
        local top, level = GetMaxPlayerLevel(), UnitLevel("player")
        if IsPlain(top) and IsPlain(level) and top > 0 and level >= top then return true end
    end
    return false
end

-- The pace: XP a second over the kills of the last WINDOW seconds (the span since the first of them, at least MIN_SPAN),
-- and whether it has dropped: no kill for RECENT seconds, or, once the samples cover RECENT seconds, the last RECENT
-- seconds under DROP_BELOW of it. Answers nil, true when no kill is inside the window.
local function Pace(now)
    local kills = Eta.kills
    local sum, recentSum, first = 0, 0, nil
    for i = #kills, 1, -1 do
        local age = now - kills[i].at
        if age > Eta.WINDOW then break end
        sum = sum + kills[i].xp
        if age <= Eta.RECENT then recentSum = recentSum + kills[i].xp end
        first = kills[i].at
    end
    local stopped = #kills > 0 and now - kills[#kills].at >= Eta.RECENT
    if not first then return nil, stopped end
    local rate = sum / math.max(now - first, Eta.MIN_SPAN)
    local covered = now - first >= Eta.RECENT
    return rate, stopped or (covered and recentSum / Eta.RECENT < Eta.DROP_BELOW * rate)
end

-- What the segment shows now, as a fresh table:
--   mode       "ready" (the figures below), "none" (no kill seen yet), "max" (no level left), "off" (XP gain is
--              turned off) or "unknown" (the client gave no readable XP)
--   remaining  XP to the next level
--   killsLeft  that over the average XP of the last AVG_KILLS kills, rounded up (0 when nothing is left)
--   avg        that average
--   perHour    XP an hour at the pace, and seconds / time the level takes at it; nil with no kill in the window
--   dropped    the pace has dropped (see Pace)
function Eta.Estimate(now)
    now = now or Eta.Now()
    local cur, max = Eta.ReadXP()
    if AtMax(max) then return { mode = "max" } end
    if not cur then return { mode = "unknown" } end
    if XPDisabled() then return { mode = "off" } end
    local kills = Eta.kills
    local count = #kills
    if count == 0 then return { mode = "none" } end

    local from = math.max(1, count - Eta.AVG_KILLS + 1)
    local sum = 0
    for i = from, count do sum = sum + kills[i].xp end
    local avg = sum / (count - from + 1)
    local remaining = math.max(max - cur, 0)
    local est = { mode = "ready", remaining = remaining, avg = avg, killsLeft = math.ceil(remaining / avg) }
    local rate, dropped = Pace(now)
    est.dropped = dropped
    if rate and rate > 0 then
        est.perHour = rate * 3600
        est.seconds = remaining / rate
        est.time = Eta.FormatTime(est.seconds)
    end
    return est
end
