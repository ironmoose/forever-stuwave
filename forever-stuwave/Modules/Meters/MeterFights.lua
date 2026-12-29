-- Forever STUwave: Meters, the saved fights
-- FS.MeterFights keeps our own copy of each fight once it is over (the game drops its own at logout), in
-- ForeverSTUwaveDB.meterFights, newest first, the same for every character. Boss fights are never dropped; of the others the newest
-- `meters.keepFights` stay. A window shows one with the segment "fight:<n>"; MeterData.lua asks this file for it.
--
-- A copy is taken out of combat only, a moment after the numbers turn plain. A fight with one secret figure in it is left for the
-- next try, so a secret never gets near the saved variables. Kept: who, and per meter the totals and per second figures of the
-- first TOP rows, packed as text ("place in who:total:per second,..."). The spells are not: the game answers those until logout.
--
-- A fight is known by the game's own id plus the login it was seen in (`login`), because the ids start over at a new login.
-- A boss is known by the game's "(!)" before the name, or by the encounter that ended with that name, which also says kill or wipe.
--
-- Overall: a new instance starts it over (`meters.newInstance`: by itself, after a question, or never). While it covers just this
-- instance the whole run is kept as one entry too, which is how a battleground is kept (its single skirmishes are not).

local _, FS = ...

local D = FS.MeterData
if not D then return end
local MS, Config = FS.ModuleSwitch, FS.Config

local F = {}
FS.MeterFights = F

F.TOP = 40
F.RESUME = 1800          -- seconds away after which the same instance is a new run
F.TRIES = 6

F.SETTING_RESET = {
    key = "meters.newInstance", default = "reset", label = "Start Overall over",
    tip = "Overall adds every fight up. New instance: it starts from zero each time you enter another dungeon, raid or battleground. "
        .. "Ask: you are asked at the door. By hand: only when you press Reset overall. Your saved fights stay either way.",
    options = { { value = "reset", text = "New instance" }, { value = "ask", text = "Ask" }, { value = "hand", text = "By hand" } },
}
F.SETTING_KEEP = {
    key = "meters.keepFights", default = 30, min = 5, max = 100, step = 5, label = "Other fights to keep",
    tip = "How many fights that are not bosses stay saved. The oldest makes room for a new one. Boss fights are always kept.",
}
F.SETTING_TRASH = {
    key = "meters.keepTrash", default = true, label = "Keep other fights",
    tip = "Off, only boss fights and whole runs are saved. The game still lists the rest until you log out.",
}
if Config and Config.RegisterDefault then
    for _, def in ipairs({ F.SETTING_RESET, F.SETTING_KEEP, F.SETTING_TRASH }) do Config.RegisterDefault(def.key, def.default) end
end

local function Get(def)
    local v = Config and Config.Get and Config.Get(def.key)
    if v == nil then return def.default end
    return v
end

local function Now()
    local t = type(_G.time) == "function" and _G.time() or 0
    return type(t) == "number" and t or 0
end

local function Plain(v)
    if D.IsSecret(v) then return nil end
    return v
end

local function Fighting()
    return D.InCombat() or (type(_G.InCombatLockdown) == "function" and _G.InCombatLockdown() == true)
end

-- The saved table: { list = newest first, next = the next number, login = a mark for this login, place = where Overall started }.
local function Store()
    local db = _G.ForeverSTUwaveDB
    if type(db) ~= "table" then return nil end
    local s = db.meterFights
    if type(s) ~= "table" then
        s = {}
        db.meterFights = s
    end
    if type(s.list) ~= "table" then s.list = {} end
    if type(s.next) ~= "number" then s.next = 1 end
    if type(s.login) ~= "number" then s.login = 1 end
    return s
end

-------------------------------------------------------------------------------
-- Reading a saved fight
-------------------------------------------------------------------------------

-- The meters that share another one's figures.
local BASE = { dps = "damage", hps = "healing" }
local GONE = "This fight is no longer saved"

-- A saved fight's segment is "fight:<n>".
function F.Is(segment) return type(segment) == "string" and segment:find("^fight:%d+$") ~= nil end
local function Segment(fight) return "fight:" .. fight.n end

function F.Get(segment)
    local s = F.Is(segment) and Store()
    if not s then return nil end
    local n = tonumber(segment:match("%d+"))
    for _, fight in ipairs(s.list) do
        if fight.n == n then return fight end
    end
    return nil
end

-- The game's own id for a saved fight while it still has it (its spells can be asked for then), else nil.
function F.Live(fight)
    local s = Store()
    if not (fight and s and fight.gid and fight.login == s.login) or Fighting() then return nil end
    for _, session in ipairs(D.Sessions()) do
        if session.id == fight.gid then return fight.gid end
    end
    return nil
end

-- One meter of a saved fight in the shape of D.Read.
function F.Read(info, segment)
    local out = { type = info, segment = segment, rows = {}, ok = true, secret = false, max = 0, total = 0 }
    local fight = F.Get(segment)
    if not fight then
        out.note = GONE
        return out
    end
    local key = BASE[info.key] or info.key
    local packed = type(fight.rows) == "table" and fight.rows[key]
    for at, total, per in (type(packed) == "string" and packed or ""):gmatch("(%d+):(%d+):(%d+)") do
        local name, class, mine = tostring(fight.who[tonumber(at)] or ""):match("^(.*)|(%u*)|(%d)$")
        local row = { engine = #out.rows + 1, name = name or "?", class = class ~= "" and class or nil, mine = mine == "1",
            total = tonumber(total), per = tonumber(per) }
        row.key = info.per and row.per or row.total
        out.max = math.max(out.max, row.total)
        out.rows[row.engine] = row
    end
    if #out.rows == 0 then
        out.note = "Nothing recorded"
        return out
    end
    out.total = type(fight.sum) == "table" and tonumber(fight.sum[key]) or 0
    table.sort(out.rows, function(a, b)
        if a.key ~= b.key then return a.key > b.key end
        return a.engine < b.engine
    end)
    for i, row in ipairs(out.rows) do row.rank = i end
    return out
end

local function Age(at)
    local days = math.floor((Now() - (at or 0)) / 86400 + 0.25)
    if days <= 0 then return "" end
    return days == 1 and ", yesterday" or ", " .. days .. " days ago"
end

function F.Name(fight)
    return fight.name .. (fight.wipe and " (wipe)" or fight.run and (fight.pvp and " (whole battle)" or " (whole run)") or "")
end

-- What the menu lists, newest first: the bosses, then the others with the game's fights we hold no copy of in front.
-- Each is { id = the segment, name, duration }.
function F.List()
    local bosses, others, held = {}, {}, {}
    local s = not D.fake and Store()
    if s then
        for _, fight in ipairs(s.list) do
            local item = { id = Segment(fight), name = F.Name(fight) .. Age(fight.at), duration = fight.dur }
            table.insert(fight.boss and bosses or others, item)
            if fight.gid and fight.login == s.login then held[fight.gid] = true end
        end
        local gone = type(s.skipped) == "table" and s.skipped.login == s.login and s.skipped.hide
        for gid in pairs(type(gone) == "table" and gone or {}) do held[gid] = true end
    end
    local at = 1
    local sessions = D.Sessions()
    for i = #sessions, 1, -1 do
        if not held[sessions[i].id] then
            table.insert(others, at, sessions[i])
            at = at + 1
        end
    end
    return bosses, others
end

-- How many are saved: the bosses, the others.
function F.Count()
    local s, bosses = Store(), 0
    if not s then return 0, 0 end
    for _, fight in ipairs(s.list) do if fight.boss then bosses = bosses + 1 end end
    return bosses, #s.list - bosses
end

-------------------------------------------------------------------------------
-- Taking the copy
-------------------------------------------------------------------------------

-- What this login has seen and holds no copy of: the game's id -> the length it had. `hide`: cleared, so the menu leaves it out too.
local function Skipped(s)
    if type(s.skipped) ~= "table" or s.skipped.login ~= s.login then s.skipped = { login = s.login, hide = {} } end
    return s.skipped
end

-- Drops the fight at place i. The game may still have it, and it is not to come back at the next sweep.
local function Drop(s, i, hide)
    local fight = table.remove(s.list, i)
    if fight.gid and fight.login == s.login then
        Skipped(s)[fight.gid] = fight.dur or 0
        if hide then Skipped(s).hide[fight.gid] = true end
    end
end

local function Trim(s)
    local keep, n, i = tonumber(Get(F.SETTING_KEEP)) or F.SETTING_KEEP.default, 0, 1
    keep = math.max(F.SETTING_KEEP.min, math.min(F.SETTING_KEEP.max, keep))
    while i <= #s.list do
        if not s.list[i].boss then n = n + 1 end
        if not s.list[i].boss and n > keep then Drop(s, i) else i = i + 1 end
    end
end

local function Whole(v) return ("%.0f"):format(math.max(0, v)) end

-- Fills `fight` from the game's data for `segment`: true, false when something in it is still secret, nil when it is empty.
local function Copy(fight, segment)
    local who, seat, rows, sum = {}, {}, {}, {}
    for _, info in ipairs(D.TYPES) do
        if not info.threat and not BASE[info.key] then
            local res = D.Read(info.key, segment)
            if res.secret then return false end
            local list = {}
            for i, row in ipairs(res.rows) do
                -- your own row is kept however far down it stands
                if i <= F.TOP or row.mine then
                    local id = (row.name:gsub("|", "")) .. "|" .. (row.class or "") .. "|" .. (row.mine and 1 or 0)
                    if not seat[id] then
                        who[#who + 1] = id
                        seat[id] = #who
                    end
                    list[#list + 1] = seat[id] .. ":" .. Whole(row.total) .. ":" .. Whole(row.per)
                end
            end
            if #list > 0 then
                rows[info.key] = table.concat(list, ",")
                sum[info.key] = tonumber(Whole(res.total))
            end
        end
    end
    if #who == 0 then return nil end
    fight.who, fight.rows, fight.sum = who, rows, sum
    return true
end

local function Insert(s, fight)
    fight.n, s.next = s.next, s.next + 1
    table.insert(s.list, 1, fight)
end

local ended = {}         -- encounters that ended and have no fight yet, oldest first: { name, wipe, at }
local STALE = 120        -- seconds after which one is given up on

-- A name without the game's boss mark, and whether it had one.
local function BossName(name)
    local bare = name:match("^%(!%)%s*(.+)$")
    return bare or name, bare ~= nil
end

-- The same name; a part of it only for a fight the game itself marked as a boss (a whelp is not the boss it is named after).
local function Encounter(fight)
    for i = #ended, 1, -1 do if Now() - ended[i].at > STALE then table.remove(ended, i) end end
    for i, e in ipairs(ended) do
        if fight.name == e.name or fight.boss and (fight.name:find(e.name, 1, true) or e.name:find(fight.name, 1, true)) then
            fight.boss, fight.ended, fight.name, fight.wipe = true, true, e.name, e.wipe or nil
            table.remove(ended, i)
            return
        end
    end
end

local function SaveRun(s)
    local place = s.place
    if type(place) ~= "table" or not place.clean or place.out or not (place.pvp or (place.fights or 0) > 1) then return true end
    local run
    for _, fight in ipairs(s.list) do if fight.n == place.run then run = fight end end
    local copy = { name = place.name, run = true, pvp = place.pvp, at = Now(), dur = D.Clock("overall") }
    local ok = Copy(copy, "overall")
    if not ok then return ok == nil end
    if run then
        for k, v in pairs(copy) do run[k] = v end
    else
        Insert(s, copy)
        place.run = copy.n
    end
    return true
end

-- Copies what is new. False when a figure was still secret and it has to be tried again.
function F.Sweep()
    local s = Store()
    if not s or D.fake then return true end
    if Fighting() then return true end        -- the end of the fight asks again
    local done, changed = true, false
    local pvp = type(s.place) == "table" and s.place.pvp and not s.place.out and s.place.clean
    local known = {}
    for _, fight in ipairs(s.list) do
        if fight.gid and fight.login == s.login then known[fight.gid] = fight end
    end
    local skipped = Skipped(s)
    for _, session in ipairs(D.Sessions()) do
        local old = known[session.id]
        local dur = session.duration or 0
        if not (old and (old.dur or 0) == dur) and skipped[session.id] ~= dur then
            local fight = old or { gid = session.id, login = s.login, at = Now() }
            local name, boss = BossName(session.name)
            if not old then
                fight.name, fight.boss = name, boss or nil
                Encounter(fight)
            end
            if not fight.boss and (pvp or Get(F.SETTING_TRASH) == false) then
                skipped[session.id] = dur
                changed = true
            else
                local ok = Copy(fight, session.id)
                if ok then
                    fight.dur = dur
                    if not old then
                        Insert(s, fight)
                        if type(s.place) == "table" and not s.place.out then s.place.fights = (s.place.fights or 0) + 1 end
                    end
                    changed = true
                elseif ok == false then
                    done = false
                    if fight.ended and not old then table.insert(ended, 1, { name = fight.name, wipe = fight.wipe, at = Now() }) end
                else
                    skipped[session.id] = dur
                end
            end
        elseif old and #ended > 0 and not old.ended then
            Encounter(old)      -- the encounter ended after its fight was copied
        end
    end
    if changed then
        if not SaveRun(s) then done = false end
        Trim(s)
        D.Dirty()
    end
    return done
end

local waiting, tries = false, 0
local function Soon()
    if waiting or not (_G.C_Timer and _G.C_Timer.After) then return end
    waiting = true
    _G.C_Timer.After(D.REREAD + 0.25, function()
        waiting = false
        tries = F.Sweep() and 0 or tries + 1
        if tries > 0 and tries < F.TRIES then Soon() end
    end)
end

-------------------------------------------------------------------------------
-- Overall, clearing
-------------------------------------------------------------------------------

-- Starts the game's own data over (Overall and its fights). What is over is copied first. False in a fight, or while a figure
-- cannot be read yet (the group still fights): starting over then would lose it.
function F.Reset()
    local api = _G.C_DamageMeter
    if Fighting() or type(api) ~= "table" or type(api.ResetAllCombatSessions) ~= "function" then return false end
    if not F.Sweep() then return false end
    if not pcall(api.ResetAllCombatSessions) then return false end
    F.WasReset()
    D.Dirty()
    return true
end

-- The same from a button: a refusal says why.
function F.ResetNow()
    local ok = F.Reset()
    if not ok and type(_G.print) == "function" then
        _G.print("|cff22e0ffSTUwave|r: the meter can't start over while your group is fighting. Try again after the fight.")
    end
    return ok
end

-- The game's ids and Overall start again from nothing.
function F.WasReset()
    local s = Store()
    if not s then return end
    s.login = s.login + 1
    if type(s.place) == "table" then s.place.run, s.place.fights = nil, 0 end
    if FS.MeterWindow and FS.MeterWindow.LeaveGameFights then FS.MeterWindow.LeaveGameFights() end
end

-- Drops every saved fight that is not a boss (bosses: those instead).
function F.Clear(bosses)
    local s = Store()
    if not s then return end
    for i = #s.list, 1, -1 do
        if (s.list[i].boss == true) == (bosses == true) then Drop(s, i, true) end
    end
    D.Dirty()
end

-------------------------------------------------------------------------------
-- Instances
-------------------------------------------------------------------------------

local INSIDE = { party = true, raid = true, pvp = true, arena = true }

function F.Enter(login, reload)
    local s = Store()
    if not s then return end
    if login then
        s.login = s.login + 1
        if type(s.place) == "table" then s.place.run, s.place.fights = nil, 0 end     -- the game's Overall is empty again
    end
    local name, kind, id
    if type(_G.GetInstanceInfo) == "function" then
        local ok, a, b, _, _, _, _, _, h = pcall(_G.GetInstanceInfo)
        if ok then name, kind, id = Plain(a), Plain(b), Plain(h) end
    end
    local place = type(s.place) == "table" and s.place or nil
    if not (name and kind and INSIDE[kind]) then
        if place and not place.out then place.out = Now() end
        return
    end
    local key = kind .. ":" .. tostring(id or name)
    if place and place.key == key and (not place.out or (kind ~= "pvp" and kind ~= "arena" and Now() - place.out < F.RESUME)) then
        place.out = nil
        return
    end
    place = { key = key, name = name, pvp = (kind == "pvp" or kind == "arena") or nil, fights = 0 }
    local first = s.place == nil
    s.place = place
    -- a reload inside with nothing known of this instance (the addon was just installed): the run goes on as it is
    if reload and first then return end
    local how = Get(F.SETTING_RESET)
    if how == "reset" then
        place.clean = F.Reset() or nil
    elseif how == "ask" and #D.Sessions() > 0 and FS.MeterMenu and FS.MeterMenu.Ask then
        FS.MeterMenu.Ask({ text = "Start the Overall meter over for " .. name .. "?", accept = "Start over", cancel = "Keep it",
            onAccept = function() if s.place == place then place.clean = F.Reset() or nil end end })
    elseif how == "ask" then
        place.clean = true
    end
end

local EVENTS = { "DAMAGE_METER_COMBAT_SESSION_UPDATED", "DAMAGE_METER_CURRENT_SESSION_UPDATED", "DAMAGE_METER_RESET", "PLAYER_REGEN_ENABLED",
    "PLAYER_ENTERING_WORLD", "ENCOUNTER_END" }

function F.OnEvent(_, event, a, b, _, _, success)
    if event == "PLAYER_ENTERING_WORLD" then
        F.Enter(Plain(a) == true, Plain(b) == true)
    elseif event == "ENCOUNTER_END" then
        local name = Plain(b)
        if type(name) == "string" and name ~= "" then
            ended[#ended + 1] = { name = name, wipe = Plain(success) == 0, at = Now() }
            if #ended > 10 then table.remove(ended, 1) end
        end
    elseif event == "DAMAGE_METER_RESET" then
        if #D.Sessions() == 0 and not D.fake then F.WasReset() end
        return
    end
    if not D.InCombat() then Soon() end
end

local driver
function F.Start()
    if driver then return end
    driver = _G.CreateFrame("Frame")
    for _, e in ipairs(EVENTS) do pcall(driver.RegisterEvent, driver, e) end
    driver:SetScript("OnEvent", F.OnEvent)
    if Config and Config.OnChange then
        Config.OnChange(F.SETTING_KEEP.key, function()
            local s = Store()
            if s then Trim(s) end
        end)
    end
end

if MS and MS.WhenOn then MS.WhenOn("m.meters", F.Start) else F.Start() end
