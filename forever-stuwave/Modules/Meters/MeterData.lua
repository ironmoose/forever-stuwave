-- Forever STUwave: Meters, the data layer
-- FS.MeterData reads the game's combat numbers (C_DamageMeter) for the meter windows in MeterWindow.lua and tells them when to
-- draw again. It holds no windows and draws nothing.
--
-- What it reads. A meter type (damage, dps, healing, hps, absorbs, interrupts, dispels, damage taken, avoidable damage taken,
-- deaths, enemy damage taken) over a segment: the current fight, the overall data, or one of the saved fights by id. Each read
-- answers { ok, reason, note, rows, max, total, secret, type }, one row per source: { rank, name, class, mine, total, per, key }.
--
-- SECRET VALUES. In combat the names, amounts, per second figures and totals are secret: they cannot be compared, added,
-- concatenated, indexed or used as a key, only handed on to the setters the client built for them (FontString:SetText and
-- SetFormattedText, StatusBar:SetMinMaxValues and SetValue, AbbreviateLargeNumbers). So a read never does arithmetic on a value
-- it has not checked with FS.IsSecret first. The class (classFilename) and isLocalPlayer are never secret. The engine hands the
-- sources over sorted, largest first, and that order is kept: rank is the index. Out of combat every amount is plain and the
-- rows are sorted here (by the amount the type shows), so a saved fight reads in the right order even when the engine's is
-- not. One secret amount anywhere in a read keeps the engine's order for the whole list.
--
-- The spells behind a row are D.ReadSpells (out of combat). Fights that are over are kept by MeterFights.lua and read through
-- D.Read and D.Clock like the others, with the segment "fight:<n>".
--
-- Threat is our own read, not the game's meter: see "Threat" below. It has no segments and follows your target.
--
-- When the game's meter is not there (no C_DamageMeter, or IsDamageMeterAvailable says no) a read answers ok = false and a
-- reason, which the window shows as its one row; nothing recorded yet answers ok with a note.
--
-- Refresh. Event driven: the game's session events and the combat events mark the data dirty, and the one hidden driver frame
-- runs an OnUpdate only until the owed refresh has gone out (at most one every THROTTLE seconds); nothing runs while idle. In
-- a fight a one second tick keeps the clock moving; the numbers are read again REREAD seconds after combat ends, when they
-- turn plain.
--
-- The game's own meter. With the setting "Hide the game's own meter" (default on) its CVar is set to 0, out of combat only (a
-- change made in a fight waits for it to end); the value it had is kept in the saved variables and put back when the setting
-- goes off. None of Blizzard's frames is hidden, moved or reparented.
--
-- Module power (Core/ModuleSwitch.lua): m.meters off, nothing starts: no frame, no event, no CVar. The API tables below stay
-- defined either way.

local _, FS = ...

local MS = FS.ModuleSwitch
local Config = FS.Config

local D = {}
FS.MeterData = D

D.THROTTLE = 0.25
D.REREAD = 0.5
D.CVAR = "damageMeterEnabled"

D.SETTING_HIDE = {
    key = "meters.hideStock", default = true, label = "Hide the game's own meter",
    tip = "Turns the game's own damage meter off while the STUwave meter windows are on. Turning this off puts it back "
        .. "the way it was. If the Meters module itself is turned off, the game's meter stays as it was left; turn it "
        .. "back on in the game's own options.",
}
if Config and Config.RegisterDefault then Config.RegisterDefault(D.SETTING_HIDE.key, D.SETTING_HIDE.default) end

local NO_METER = "This client has no damage meter."
local NO_ANSWER = "The damage meter did not answer."
local NOTHING, WAITING = "Nothing recorded", "Waiting for a fight"

-------------------------------------------------------------------------------
-- The meter types
-------------------------------------------------------------------------------

-- key: what a window saves; enum: the name in Enum.DamageMeterType; short: the title; label: the menu entry (the game's own
-- word where it has one); per: the per second figure leads; noSub: no second figure; deaths: one entry per death, no figure.
D.TYPES = {
    { key = "damage", enum = "DamageDone", short = "DAMAGE", label = "Damage Done", global = "DAMAGE_METER_TYPE_DAMAGE_DONE", group = "DAMAGE" },
    { key = "dps", enum = "Dps", short = "DPS", label = "DPS", global = "DAMAGE_METER_TYPE_DPS", group = "DAMAGE", per = true },
    { key = "taken", enum = "DamageTaken", short = "TAKEN", label = "Damage Taken", global = "DAMAGE_METER_TYPE_DAMAGE_TAKEN", group = "DAMAGE" },
    { key = "avoidable", enum = "AvoidableDamageTaken", short = "AVOIDABLE", label = "Avoidable Damage Taken",
        global = "DAMAGE_METER_TYPE_AVOIDABLE_DAMAGE_TAKEN", group = "DAMAGE" },
    { key = "enemy", enum = "EnemyDamageTaken", short = "ENEMY TAKEN", label = "Enemy Damage Taken",
        global = "DAMAGE_METER_TYPE_ENEMY_DAMAGE_TAKEN", group = "DAMAGE", noIcon = true },
    { key = "healing", enum = "HealingDone", short = "HEALING", label = "Healing Done", global = "DAMAGE_METER_TYPE_HEALING_DONE", group = "HEALING" },
    { key = "hps", enum = "Hps", short = "HPS", label = "HPS", global = "DAMAGE_METER_TYPE_HPS", group = "HEALING", per = true },
    { key = "absorbs", enum = "Absorbs", short = "ABSORBS", label = "Absorbs", global = "DAMAGE_METER_TYPE_ABSORBS", group = "HEALING" },
    { key = "interrupts", enum = "Interrupts", short = "INTERRUPTS", label = "Interrupts", global = "DAMAGE_METER_TYPE_INTERRUPTS",
        group = "ACTIONS", noSub = true },
    { key = "dispels", enum = "Dispels", short = "DISPELS", label = "Dispels", global = "DAMAGE_METER_TYPE_DISPELS", group = "ACTIONS", noSub = true },
    { key = "deaths", enum = "Deaths", short = "DEATHS", label = "Deaths", global = "DAMAGE_METER_TYPE_DEATHS", group = "ACTIONS",
        noSub = true, deaths = true },
    { key = "threat", short = "THREAT", label = "Threat", group = "THREAT", noSub = true, threat = true, pct = true },
}
D.GROUPS = { "DAMAGE", "HEALING", "ACTIONS", "THREAT" }

local BY_KEY = {}
for _, t in ipairs(D.TYPES) do BY_KEY[t.key] = t end

-- The type for a saved key (damage when the key is unknown).
function D.TypeInfo(key)
    return BY_KEY[key] or BY_KEY.damage
end

-- The menu word for a type: the game's own where it ships one.
function D.TypeLabel(info)
    local g = info.global and _G[info.global]
    if type(g) == "string" and g ~= "" and not (FS.IsSecret and FS.IsSecret(g)) then return g end
    return info.label
end

-------------------------------------------------------------------------------
-- Secret safe helpers
-------------------------------------------------------------------------------

local function IsSecret(v)
    local f = FS.IsSecret
    if f then return f(v) and true or false end
    if type(_G.issecretvalue) == "function" then return _G.issecretvalue(v) and true or false end
    return false
end
D.IsSecret = IsSecret

local function PlainNumber(v)
    if IsSecret(v) then return nil end
    if type(v) == "number" then return v end
    return nil
end

local inCombat, combatStart = false, nil

local function Now()
    if type(_G.GetTime) == "function" then return _G.GetTime() end
    return 0
end

local function Forward(err)
    local L = FS.Layout
    if L and L.ForwardError then
        L.ForwardError(err)
    elseif type(_G.geterrorhandler) == "function" then
        _G.geterrorhandler()(err)
    end
end

-- A figure the way the game writes it (12.3K, 1.31M). A secret goes through the client's own function and stays secret.
function D.Abbrev(v)
    if type(_G.AbbreviateLargeNumbers) == "function" then return _G.AbbreviateLargeNumbers(v) end
    if IsSecret(v) then return v end
    if type(v) ~= "number" then return "" end
    if v >= 1e6 then return ("%.2fM"):format(v / 1e6) end
    if v >= 1e3 then return ("%.1fK"):format(v / 1e3) end
    return ("%d"):format(v)
end

-- A row's figure as text: a percent for the threat meter, else the short form above. A secret goes to D.Abbrev.
function D.FigureText(info, v)
    if info and info.pct and not IsSecret(v) and type(v) == "number" then return ("%d%%"):format(math.floor(v + 0.5)) end
    return D.Abbrev(v)
end

-- Seconds as 1:42 (1:02:03 past an hour); "" for what is not a number.
function D.ClockText(sec)
    if type(sec) ~= "number" or sec < 0 then return "" end
    sec = math.floor(sec)
    if sec >= 3600 then return ("%d:%02d:%02d"):format(math.floor(sec / 3600), math.floor(sec / 60) % 60, sec % 60) end
    return ("%d:%02d"):format(math.floor(sec / 60), sec % 60)
end

-------------------------------------------------------------------------------
-- Reading
-------------------------------------------------------------------------------

-- true, or false and the reason the game's meter cannot be read.
function D.Available()
    local api = _G.C_DamageMeter
    local enum = _G.Enum
    if type(api) ~= "table" or type(enum) ~= "table" or type(enum.DamageMeterType) ~= "table"
        or type(enum.DamageMeterSessionType) ~= "table" then
        return false, NO_METER
    end
    if type(api.IsDamageMeterAvailable) ~= "function" then return true end
    local ok, available, reason = pcall(api.IsDamageMeterAvailable)
    if not ok then return false, NO_ANSWER end
    if IsSecret(available) or available ~= false then return true end
    if type(reason) == "string" and not IsSecret(reason) and reason ~= "" then
        return false, "Damage meter unavailable: " .. reason
    end
    return false, "Damage meter unavailable."
end

local function SessionTypeId(segment)
    local enum = _G.Enum and _G.Enum.DamageMeterSessionType
    if type(enum) ~= "table" then return nil end
    return segment == "overall" and enum.Overall or enum.Current
end

-- The saved fights the game keeps: { { id, name, duration } } in the game's order (a nameless one is "Combat <id>").
function D.Sessions()
    if D.fake then return D.fake.Sessions() end
    local out = {}
    local api = _G.C_DamageMeter
    if type(api) ~= "table" or type(api.GetAvailableCombatSessions) ~= "function" then return out end
    local ok, list = pcall(api.GetAvailableCombatSessions)
    if not ok or type(list) ~= "table" then return out end
    for _, s in ipairs(list) do
        if type(s) == "table" then
            local id = PlainNumber(s.sessionID)
            if id then
                local name = s.name
                if IsSecret(name) or type(name) ~= "string" or name == "" then name = "Combat " .. id end
                out[#out + 1] = { id = id, name = name, duration = PlainNumber(s.durationSeconds) }
            end
        end
    end
    return out
end

-- A figure the engine did not give reads as 0 and a name it did not give as "?"; a secret stays exactly as it is, so what a
-- window is handed never needs a nil check (which would be a comparison).
local function Figure(v)
    if IsSecret(v) or type(v) == "number" then return v end
    return 0
end

local function Label(v)
    if IsSecret(v) or type(v) == "string" then return v end
    return "?"
end

-- Who a row is, to ask for its spells with: a plain value of that kind, or nil (secret in a fight).
local function PlainId(v, kind)
    if IsSecret(v) or type(v) ~= kind then return nil end
    return v
end

-- The amount a type's rows are ranked by.
local function KeyOf(info, row)
    if info.per then return row.per end
    return row.total
end

-- One read: see the header. `segment` is "current", "overall" or a saved fight's id.
function D.Read(meterKey, segment)
    local info = D.TypeInfo(meterKey)
    if info.threat then return D.ReadThreat(info) end
    if D.fake then return D.fake.Read(info, segment) end      -- the test fight (MeterTest.lua)
    -- a saved fight: the game's own while it still has it (its rows can be asked for their spells), else our copy
    local F = FS.MeterFights
    if F and F.Is(segment) then
        local live = F.Live(F.Get(segment))
        if live then
            local out = D.Read(meterKey, live)
            if out.ok and not out.secret and not out.note then return out end
        end
        return F.Read(info, segment)
    end
    local out = { type = info, segment = segment, rows = {}, ok = false, secret = false }
    local ok, why = D.Available()
    if not ok then
        out.reason = why
        return out
    end
    local api = _G.C_DamageMeter
    local typeId = _G.Enum.DamageMeterType[info.enum]
    if typeId == nil then
        out.reason = NO_METER
        return out
    end
    local called, session
    if type(segment) == "number" then
        called, session = pcall(api.GetCombatSessionFromID, segment, typeId)
    else
        called, session = pcall(api.GetCombatSessionFromType, SessionTypeId(segment), typeId)
    end
    if not called then
        out.reason = NO_ANSWER
        return out
    end
    out.ok = true
    local sources = type(session) == "table" and session.combatSources or nil
    if type(sources) ~= "table" or #sources == 0 then
        out.note = segment == "current" and WAITING or NOTHING
        return out
    end
    local sortable = true
    for i, src in ipairs(sources) do
        if type(src) == "table" then
            local class, mine = src.classFilename, src.isLocalPlayer
            if IsSecret(class) or type(class) ~= "string" then class = nil end
            if IsSecret(mine) then mine = false end
            local row = { engine = i, name = Label(src.name), class = class, mine = mine == true, total = Figure(src.totalAmount),
                per = Figure(src.amountPerSecond), guid = PlainId(src.sourceGUID, "string"), npc = PlainId(src.sourceCreatureID, "number") }
            if IsSecret(row.name) or IsSecret(row.total) or IsSecret(row.per) then out.secret = true end
            local key = KeyOf(info, row)
            if IsSecret(key) or type(key) ~= "number" then
                sortable = false
            else
                row.key = key
            end
            out.rows[#out.rows + 1] = row
        end
    end
    out.max, out.total = Figure(session.maxAmount), Figure(session.totalAmount)
    if IsSecret(out.max) or IsSecret(out.total) then out.secret = true end
    if sortable and not out.secret then
        table.sort(out.rows, function(a, b)
            if a.key ~= b.key then return a.key > b.key end
            return a.engine < b.engine
        end)
        if out.max == 0 and out.rows[1] then out.max = out.rows[1].total end
    end
    for i, row in ipairs(out.rows) do row.rank = i end
    return out
end

-- The spells behind one row (`src`, a row of D.Read), largest first, in the shape of D.Read: each row has icon, spell (its id) and
-- share (whole percent of the row's total). Enemy damage taken lists the players who did it instead. Out of combat only: the game
-- takes no secret for who is asked about, and the shares are sums.
D.NO_SPELLS = "The game keeps spells until you log out"
function D.ReadSpells(meterKey, segment, src)
    local info = D.TypeInfo(meterKey)
    local out = { type = info, segment = segment, rows = {}, ok = true, secret = false, max = 0, total = 0, source = src.name, spells = true }
    if D.fake then
        D.fake.Spells(info, segment, src, out)
    else
        local F = FS.MeterFights
        if F and F.Is(segment) then segment = F.Live(F.Get(segment)) end
        local api, enum = _G.C_DamageMeter, _G.Enum and _G.Enum.DamageMeterType
        local ok, session
        if segment and type(api) == "table" and type(enum) == "table" and (src.guid or src.npc) and not inCombat then
            local typeId = enum[info.enum]
            if type(segment) == "number" then
                ok, session = pcall(api.GetCombatSessionSourceFromID, segment, typeId, src.guid, src.npc)
            else
                ok, session = pcall(api.GetCombatSessionSourceFromType, SessionTypeId(segment), typeId, src.guid, src.npc)
            end
        end
        if ok and type(session) == "table" and type(session.combatSpells) == "table" then D.AddSpells(info, out, session.combatSpells, src) end
    end
    if #out.rows == 0 then
        out.note = D.NO_SPELLS
        return out
    end
    for _, row in ipairs(out.rows) do
        row.key = row.total
        out.total, out.max = out.total + row.total, math.max(out.max, row.total)
    end
    table.sort(out.rows, function(a, b)
        if a.key ~= b.key then return a.key > b.key end
        return a.engine < b.engine
    end)
    for i, row in ipairs(out.rows) do
        row.rank, row.mine = i, false
        row.share = out.total > 0 and math.floor(row.total * 100 / out.total + 0.5) or 0
    end
    return out
end

local function SpellInfo(id)
    local api = _G.C_Spell
    if type(api) ~= "table" or not id then return nil end
    local _, name = pcall(api.GetSpellName, id)
    local _, icon = pcall(api.GetSpellTexture, id)
    if IsSecret(name) or type(name) ~= "string" then name = nil end
    if IsSecret(icon) or (type(icon) ~= "number" and type(icon) ~= "string") then icon = nil end
    return name, icon
end

-- Rows from the game's list of spells; the same name twice (ranks of a spell, one player's many spells on a mob) is one row.
function D.AddSpells(info, out, spells, src)
    local seen = {}
    for _, s in ipairs(spells) do
        local total, id = PlainNumber(s.totalAmount), PlainNumber(s.spellID)
        if total and total > 0 then
            local by = type(s.combatSpellDetails) == "table" and s.combatSpellDetails or nil
            local name, icon = SpellInfo(id)
            local class = src.class
            local creature = PlainId(s.creatureName, "string")
            if info.key == "enemy" and by and PlainId(by.unitName, "string") then
                name, icon, id, class = by.unitName, nil, nil, PlainId(by.unitClassFilename, "string")
            else
                name = name or creature or "?"
                if creature and creature ~= "" and creature ~= name then name = name .. " (" .. creature .. ")" end
            end
            local row = seen[name]
            if not row then
                row = { engine = #out.rows + 1, name = name, icon = icon, spell = id, class = class, total = 0, per = 0 }
                seen[name] = row
                out.rows[row.engine] = row
            end
            row.total, row.per = row.total + total, row.per + (PlainNumber(s.amountPerSecond) or 0)
        end
    end
end

-------------------------------------------------------------------------------
-- Threat
-------------------------------------------------------------------------------
-- The mob is your target when you can attack it, else what your target is fighting (a healer on the tank). One
-- UnitDetailedThreatSituation per group token (player and pet, party1-4 and their pets, or raid1-40 and theirs) against it.
-- Forever hands these back plain; a value that comes back secret anyway drops that unit, so nothing here ever computes on
-- one. A row's figure is its threat as a percent of the tank's (the unit holding aggro is 100; with nobody of the group on
-- it, of the highest). Your pull line (the API's scaled percent is your threat against it: 100 pulls) is put in the same
-- units as `pull`, and `max` runs past it, so a bar and the pull tick share one scale. `mine.scaled` is your percent of pull.

D.THREAT = {
    tick = { key = "meters.threatTick", default = true, label = "Pull tick on each bar",
        tip = "A thin amber line on every threat bar at the point where you would pull aggro." },
    warn = { key = "meters.threatWarn", default = true, label = "Ease off warning",
        tip = "Your threat row turns amber once you pass the warn point, and shows how close you are to pulling." },
    warnAt = { key = "meters.threatWarnAt", default = 80, min = 50, max = 100, step = 5, label = "Warn at",
        tip = "The percent of your pull line where the warning starts." },
    sound = { key = "meters.threatSound", default = false, label = "Warning sound",
        tip = "Plays a short sound once each time you cross the warn point." },
}
if Config and Config.RegisterDefault then
    for _, def in pairs(D.THREAT) do Config.RegisterDefault(def.key, def.default) end
end

local NO_TARGET = "No target"
local NO_THREAT = "No threat yet"
local HIDDEN = "Threat is hidden here"

local THREAT_UNITS = { solo = { { "player" }, { "pet", "player" } }, party = { { "player" }, { "pet", "player" } }, raid = {} }
for i = 1, 4 do
    local t = THREAT_UNITS.party
    t[#t + 1] = { "party" .. i }
    t[#t + 1] = { "partypet" .. i, "party" .. i }
end
for i = 1, 40 do
    local t = THREAT_UNITS.raid
    t[#t + 1] = { "raid" .. i }
    t[#t + 1] = { "raidpet" .. i, "raid" .. i }
end

local function Call(name, ...)
    local f = _G[name]
    if type(f) ~= "function" then return nil end
    local ok, a, b, c, d, e = pcall(f, ...)
    if not ok then return nil end
    return a, b, c, d, e
end

local function Yes(v) return not IsSecret(v) and v == true end

local function PlainText(v)
    if IsSecret(v) or type(v) ~= "string" or v == "" then return nil end
    return v
end

-- The mob whose threat is shown, or nil.
function D.ThreatMob()
    if Yes(Call("UnitExists", "target")) and Yes(Call("UnitCanAttack", "player", "target")) then return "target" end
    if Yes(Call("UnitExists", "targettarget")) and Yes(Call("UnitCanAttack", "player", "targettarget")) then return "targettarget" end
    return nil
end

local warned = false

local function Warn(info, me)
    local cfg = D.ThreatLook()
    local over = me ~= nil and not me.tanking and cfg.warn and me.scaled >= cfg.warnAt
    if over and not warned and cfg.sound and type(_G.PlaySound) == "function" then
        local kit = _G.SOUNDKIT
        pcall(_G.PlaySound, type(kit) == "table" and kit.RAID_WARNING or 8959, "Master")
    end
    warned = over and true or false
    return over
end

local look
-- The threat settings, read once and again on a change (never while painting).
function D.ThreatLook()
    if look then return look end
    local function get(def)
        local v = Config and Config.Get and Config.Get(def.key)
        if v == nil then v = def.default end
        return v
    end
    local at = tonumber(get(D.THREAT.warnAt)) or D.THREAT.warnAt.default
    at = math.max(D.THREAT.warnAt.min, math.min(D.THREAT.warnAt.max, math.floor(at + 0.5)))
    look = { tick = get(D.THREAT.tick) ~= false, warn = get(D.THREAT.warn) ~= false, warnAt = at, sound = get(D.THREAT.sound) == true }
    return look
end

-- The name with the surname, as the game's own meter data gives it (UnitName is the first name only).
local function ThreatName(unit)
    local full = FS.GetFullUnitName and PlainText(FS.GetFullUnitName(unit))
    if full and full ~= "" then return full end
    return PlainText(Call("UnitName", unit)) or "?"
end

function D.ReadThreat(info)
    info = info or D.TypeInfo("threat")
    local out = { type = info, segment = "threat", rows = {}, ok = true, secret = false, max = 100, total = 0 }
    if D.fake then
        D.fake.Threat(out)
        return D.RankThreat(info, out)
    end
    local mob = D.ThreatMob()
    if not mob then
        warned = false
        out.note = NO_TARGET
        return out
    end
    out.mob = PlainText(Call("UnitName", mob))
    local list = Yes(Call("IsInRaid")) and THREAT_UNITS.raid or THREAT_UNITS.party
    local hidden = false
    local rows = out.rows
    for i, pair in ipairs(list) do
        local unit, owner = pair[1], pair[2]
        if Yes(Call("UnitExists", unit)) then
            local tanking, _, scaled, _, raw = Call("UnitDetailedThreatSituation", unit, mob)
            if IsSecret(tanking) or IsSecret(scaled) or IsSecret(raw) then
                hidden = true
            elseif type(raw) == "number" and raw > 0 then
                local _, class = Call("UnitClass", owner or unit)
                local row = { engine = i, unit = unit, name = ThreatName(unit), class = PlainText(class),
                    mine = unit == "player" or Yes(Call("UnitIsUnit", unit, "player")), tanking = tanking == true, raw = raw,
                    scaled = type(scaled) == "number" and scaled or 0, pet = owner ~= nil, per = 0 }
                rows[#rows + 1] = row
            end
        end
    end
    if #rows == 0 then
        warned = false
        out.note = hidden and HIDDEN or NO_THREAT
        return out
    end
    return D.RankThreat(info, out)
end

-- The gathered rows (plain raw and scaled threat) as percents of the tank's, in order, with your pull line and the warning.
function D.RankThreat(info, out)
    local rows, me, tankRaw, topRaw = out.rows, nil, nil, 0
    for _, row in ipairs(rows) do
        if row.mine then me = row end
        if row.tanking then tankRaw = row.raw end
        if row.raw > topRaw then topRaw = row.raw end
    end
    local ref = tankRaw or topRaw
    for _, row in ipairs(rows) do
        row.total = row.tanking and 100 or row.raw * 100 / ref
        row.key = row.raw
    end
    table.sort(rows, function(a, b)
        if a.raw ~= b.raw then return a.raw > b.raw end
        return a.engine < b.engine
    end)
    local max = 100
    for i, row in ipairs(rows) do
        row.rank = i
        if row.total > max then max = row.total end
    end
    if me and not me.tanking and me.scaled > 0 then
        out.pull = me.raw * 100 / me.scaled * 100 / ref
        -- the scale runs a little past the line, so its tick sits inside the bars
        if out.pull * 1.15 > max then max = out.pull * 1.15 end
    end
    out.max, out.mine = max, me
    out.warn = Warn(info, me)
    return out
end

-------------------------------------------------------------------------------
-- The fight clock
-------------------------------------------------------------------------------

function D.InCombat() return inCombat end

-- Seconds the segment has run: our own count while a fight is on (the game's is secret then), else the game's.
function D.Clock(segment)
    if segment == "threat" then return nil end
    if D.fake then return D.fake.Clock(segment) end
    if segment == "current" and inCombat and combatStart then return math.max(0, Now() - combatStart) end
    local F = FS.MeterFights
    if F and F.Is(segment) then
        local fight = F.Get(segment)
        return fight and fight.dur
    end
    if type(segment) == "number" then
        for _, s in ipairs(D.Sessions()) do
            if s.id == segment then return s.duration end
        end
        return nil
    end
    local api = _G.C_DamageMeter
    if type(api) ~= "table" or type(api.GetSessionDurationSeconds) ~= "function" then return nil end
    local st = SessionTypeId(segment)
    if st == nil then return nil end
    local ok, v = pcall(api.GetSessionDurationSeconds, st)
    if not ok then return nil end
    return PlainNumber(v)
end

-------------------------------------------------------------------------------
-- Refresh: dirty, throttled, one OnUpdate only while a refresh is owed
-------------------------------------------------------------------------------

local listeners = {}
local driver, pending, acc, ticker = nil, false, 0, nil

function D.Subscribe(fn)
    if type(fn) ~= "function" then return end
    for _, f in ipairs(listeners) do
        if f == fn then return end
    end
    listeners[#listeners + 1] = fn
end

function D.Unsubscribe(fn)
    for i, f in ipairs(listeners) do
        if f == fn then table.remove(listeners, i) return end
    end
end

local function Announce()
    local list = {}
    for i, fn in ipairs(listeners) do list[i] = fn end
    for _, fn in ipairs(list) do
        local ok, err = pcall(fn)
        if not ok then Forward(err) end
    end
end

local function Pump(self, elapsed)
    acc = acc + elapsed
    if acc < D.THROTTLE then return end
    self:SetScript("OnUpdate", nil)
    pending = false
    Announce()
end

-- Marks the data as changed: the windows are told once the throttle has run out.
function D.Dirty()
    if pending or not driver then return end
    pending, acc = true, 0
    driver:SetScript("OnUpdate", Pump)
end

local function StartTick()
    if ticker or not (_G.C_Timer and _G.C_Timer.NewTicker) then return end
    ticker = _G.C_Timer.NewTicker(1, D.Dirty)
end

local function StopTick()
    if ticker then ticker:Cancel() end
    ticker = nil
end

-------------------------------------------------------------------------------
-- The game's own meter
-------------------------------------------------------------------------------

-- Hides or restores the game's meter to match the setting. Out of combat only; a change in a fight is applied when it ends.
function D.ApplyStock()
    if not driver then return end
    if type(_G.InCombatLockdown) == "function" and _G.InCombatLockdown() then return end
    if type(_G.GetCVar) ~= "function" or type(_G.SetCVar) ~= "function" then return end
    local current = _G.GetCVar(D.CVAR)
    if current == nil then return end
    local want = not Config or Config.Get(D.SETTING_HIDE.key) ~= false
    local db = _G.ForeverSTUwaveDB
    if want then
        if current ~= "0" then
            if type(db) == "table" and db.metersStockWas == nil then db.metersStockWas = current end
            pcall(_G.SetCVar, D.CVAR, "0")
        end
    elseif type(db) == "table" and db.metersStockWas ~= nil then
        -- put back only what we took: a player who turned it on again themselves is left alone
        if current == "0" then pcall(_G.SetCVar, D.CVAR, db.metersStockWas) end
        db.metersStockWas = nil
    end
end

-------------------------------------------------------------------------------
-- Start
-------------------------------------------------------------------------------

local EVENTS = { "DAMAGE_METER_COMBAT_SESSION_UPDATED", "DAMAGE_METER_CURRENT_SESSION_UPDATED", "DAMAGE_METER_RESET",
    "PLAYER_REGEN_DISABLED", "PLAYER_REGEN_ENABLED", "PLAYER_ENTERING_WORLD", "UNIT_THREAT_LIST_UPDATE",
    "UNIT_THREAT_SITUATION_UPDATE", "PLAYER_TARGET_CHANGED", "GROUP_ROSTER_UPDATE", "UNIT_PET" }

local function OnEvent(_, event)
    if event == "PLAYER_REGEN_DISABLED" then
        inCombat, combatStart = true, Now()
        if D.fake then FS.MeterTest.Stop("meter test off, a real fight started.") end
        StartTick()
    elseif event == "PLAYER_REGEN_ENABLED" then
        inCombat = false
        StopTick()
        D.ApplyStock()
        -- the numbers turn plain a moment after the fight ends: read them again then
        if _G.C_Timer and _G.C_Timer.After then _G.C_Timer.After(D.REREAD, D.Dirty) end
    end
    D.Dirty()
end

function D.Start()
    if driver then return end
    driver = _G.CreateFrame("Frame")
    for _, e in ipairs(EVENTS) do pcall(driver.RegisterEvent, driver, e) end
    driver:SetScript("OnEvent", OnEvent)
    if type(_G.InCombatLockdown) == "function" and _G.InCombatLockdown() then
        inCombat, combatStart = true, Now()
        StartTick()
    end
    if Config and Config.OnChange then
        Config.OnChange(D.SETTING_HIDE.key, function() D.ApplyStock() end)
        for _, def in pairs(D.THREAT) do
            Config.OnChange(def.key, function()
                look = nil
                D.Dirty()
            end)
        end
    end
    D.ApplyStock()
end

if MS and MS.WhenOn then
    MS.WhenOn("m.meters", function()
        D.Start()
        MS.MarkBuilt("m.meters")
    end)
else
    D.Start()
end
