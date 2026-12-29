-- Forever STUwave: Meters, the test fight
-- FS.MeterTest: made up fighters in the player's own meter windows, to set the windows up and try every meter without a group.
--
--   The gear of a meter window or the Meters page; or
--   /fsmeters test         a party of five; again to stop
--   /fsmeters test raid    twenty five
--
-- While it runs, FS.MeterData answers Read, Spells, Sessions, Clock and the threat list from here (D.fake), in the shape of the real ones, so
-- the windows, the pinned row, scrolling, the minimized looks and the threat warning are the real code. The segment text says TEST.
-- The fight is a function of the time alone: it runs LENGTH seconds, then starts again. A real fight ends the test at once, and
-- nothing of it is saved: its saved fights have ids from FIRST up, and a window left on one goes back to Current.

local _, FS = ...

local D, W = FS.MeterData, FS.MeterWindow
if not (D and W) then return end

local T = {}
FS.MeterTest = T

local LENGTH, PARTY, RAID, FIRST = 90, 5, 25, W.TEST_ID
local PULL = 1.1      -- threat over the tank's that pulls

-- name, class, and what each does a second: damage, healing, damage taken
local CAST = {
    { "Brakka", "WARRIOR", 92, 0, 210 }, { "Mirelle", "PRIEST", 24, 168, 22 }, { "Tolwin", "HUNTER", 148, 0, 14 },
    { "Vexa", "MAGE", 161, 0, 26 }, { "Durnok", "SHAMAN", 126, 38, 31 }, { "Selka", "ROGUE", 154, 0, 38 }, { "Oric", "PALADIN", 71, 121, 45 },
    { "Nymsa", "DRUID", 88, 104, 24 }, { "Garrin", "WARLOCK", 143, 9, 29 }, { "Hulda", "WARRIOR", 139, 0, 52 },
    { "Pim", "ROGUE", 147, 0, 33 }, { "Ysolde", "PRIEST", 31, 152, 18 },
}
local MOBS = { "Rockhide Brute", "Tunnel Stalker", "Emberkin Adept" }
local SAVED = { { "Gravelmaw", 74 }, { "Tunnel Stalker", 31 }, { "The Hollow King", 142 } }

local cast, startedAt, ticker = nil, 0, nil

local function Now() return type(_G.GetTime) == "function" and _G.GetTime() or 0 end

local function Me()
    local name = type(_G.UnitName) == "function" and _G.UnitName("player")
    local class = type(_G.UnitClass) == "function" and select(2, _G.UnitClass("player"))
    if D.IsSecret(name) or type(name) ~= "string" then name = "You" end
    if D.IsSecret(class) or type(class) ~= "string" then class = nil end
    return { name, class, 137, 12, 34, mine = true }
end

local function Fill(n)
    cast = { Me() }
    for i = 1, n - 1 do
        local c = CAST[(i - 1) % #CAST + 1]
        local round = math.floor((i - 1) / #CAST)
        local k = 1 - round * 0.17 - (round > 0 and i * 0.004 or 0)
        cast[i + 1] = { c[1] .. (round > 0 and (round == 1 and "a" or "o") or ""), c[2], c[3] * k, c[4] * k, c[5] * k }
    end
end

-- How much of a steady `rate` is done after t seconds. It runs ahead and behind, so the rows change places, and never falls.
local function Done(rate, t, i, salt)
    local f = 0.21 + ((i * 7 + salt * 3) % 5) * 0.03
    return math.floor(rate * math.max(0, t + 0.85 / f * (math.sin(t * f + i * 1.7 + salt) - math.sin(i * 1.7 + salt))))
end

local COLUMN = { damage = 3, dps = 3, healing = 4, hps = 4, taken = 5 }

local function Amount(key, c, i, t)
    local col = COLUMN[key]
    if col then return Done(c[col], t, i, col) end
    if key == "avoidable" then return math.floor(Done(c[5], t, i, 6) * ((i % 3) * 0.08)) end
    if key == "absorbs" then return c[2] == "PRIEST" and Done(41, t, i, 7) or 0 end
    if key == "interrupts" then return (c[2] == "ROGUE" or c[2] == "SHAMAN" or c[2] == "MAGE" or c.mine) and math.floor(t / (13 + i * 2)) or 0 end
    if key == "dispels" then return (c[2] == "PRIEST" or c[2] == "PALADIN" or c.mine) and math.floor(t / (17 + i)) or 0 end
    return 0
end

local function Elapsed() return (Now() - startedAt) % LENGTH end

-- The length of a segment's fights: one, or for Overall every saved one and this. A window left on one of the player's own saved
-- fights plays the running test like Current, and shows that fight again once the test stops.
local function Spans(segment)
    local saved = type(segment) == "number" and SAVED[segment - FIRST + 1]
    if saved then return { saved[2] } end
    local out = { Elapsed() }
    if segment == "overall" then for _, s in ipairs(SAVED) do out[#out + 1] = s[2] end end
    return out
end

local fake = {}

function fake.Clock(segment)
    local sum = 0
    for _, s in ipairs(Spans(segment)) do sum = sum + s end
    return sum
end

function fake.Sessions()
    local out = {}
    for i, s in ipairs(SAVED) do out[i] = { id = FIRST + i - 1, name = s[1], duration = s[2] } end
    return out
end

function fake.Read(info, segment)
    local out = { type = info, segment = segment, rows = {}, ok = true, secret = false, max = 0, total = 0 }
    local spans, seconds = Spans(segment), math.max(1, fake.Clock(segment))
    local function Add(name, class, mine, total)
        local row = { engine = #out.rows + 1, name = name, class = class, mine = mine == true, total = total, per = total / seconds }
        row.key = info.per and row.per or row.total
        out.rows[#out.rows + 1] = row
        out.total = out.total + row.total
        out.max = math.max(out.max, row.total)      -- like the game's: the amounts, on a per second meter too
    end
    if info.deaths then
        for i, c in ipairs(cast) do
            if i % 4 == 0 and seconds > 20 + i then Add(c[1], c[2], c.mine, 0) end
        end
    elseif info.key == "enemy" then
        for i, name in ipairs(MOBS) do
            local sum = 0
            for _, t in ipairs(spans) do sum = sum + Done(#cast * 110 / (i + 1), t, i, 9) end
            if sum > 0 then Add(name, nil, false, sum) end
        end
    else
        for i, c in ipairs(cast) do
            local sum = 0
            for _, t in ipairs(spans) do sum = sum + Amount(info.key, c, i, t) end
            if sum > 0 then Add(c[1], c[2], c.mine, sum) end
        end
    end
    if #out.rows == 0 then
        out.note = "Nothing recorded"
        return out
    end
    table.sort(out.rows, function(a, b)
        if a.key ~= b.key then return a.key > b.key end
        return a.engine < b.engine
    end)
    for i, row in ipairs(out.rows) do row.rank = i end
    return out
end

-- What a fighter used, by what it does: name, icon, share of its total.
local SPELLS = {
    hit = { { "Heavy Strike", "Ability_Warrior_SavageBlow", 0.38 }, { "Auto Attack", "INV_Sword_04", 0.27 }, { "Deep Cut", "Ability_Gouge", 0.18 },
        { "Shock Wave", "Spell_Nature_EarthShock", 0.12 }, { "Thrown Dynamite", "INV_Misc_Bomb_06", 0.05 } },
    heal = { { "Long Heal", "Spell_Holy_Heal", 0.52 }, { "Quick Heal", "Spell_Holy_FlashHeal", 0.24 }, { "Lasting Heal", "Spell_Holy_Renew", 0.2 },
        { "Healing Potion", "INV_Potion_51", 0.04 } },
}

function fake.Spells(info, segment, src, out)
    if info.key == "enemy" then
        for i, c in ipairs(cast) do out.rows[i] = { engine = i, name = c[1], class = c[2], total = math.floor(src.total * c[3] / 1000), per = 0 } end
        return
    end
    if info.noSub then
        out.rows[1] = { engine = 1, name = info.key == "dispels" and "Cleansing Touch" or "Sharp Kick", class = src.class, total = src.total, per = 0 }
        return
    end
    for i, s in ipairs(info.group == "HEALING" and SPELLS.heal or SPELLS.hit) do
        local total = math.floor((src.total or 0) * s[3])
        if total > 0 then out.rows[#out.rows + 1] = { engine = i, name = s[1], icon = "Interface\\Icons\\" .. s[2], class = src.class, total = total, per = 0 } end
    end
end

-- The tank holds it; the player climbs to just under the pull and backs off again, twice a fight.
function fake.Threat(out)
    local t = Elapsed()
    local tank = 400 + t * 310
    local wave = 0.5 - 0.5 * math.cos(t * 2 * math.pi / (LENGTH / 2))
    out.mob = MOBS[1]
    for i, c in ipairs(cast) do
        local tanking = i == 2
        local share = tanking and 1 or c.mine and (0.45 + 0.6 * wave) or math.max(0.05, 0.86 - i * 0.05 + 0.06 * math.sin(t * 0.3 + i))
        out.rows[#out.rows + 1] = { engine = i, unit = "test" .. i, name = c[1], class = c[2], mine = c.mine == true, tanking = tanking,
            raw = tank * share, scaled = tanking and 100 or share / PULL * 100, pet = false, per = 0 }
    end
end

local function Say(text)
    if type(_G.print) == "function" then _G.print("|cff22e0ffSTUwave|r: " .. text) end
end

function T.Running() return D.fake ~= nil end

-- "off", "party" or "raid", and the same as a pick.
function T.Size() return not D.fake and "off" or #cast > PARTY and "raid" or "party" end
function T.Set(size)
    if size == "off" then T.Stop() else T.Start(size == "raid") end
end

function T.Stop(why)
    if not D.fake then return end
    D.fake = nil
    if ticker then ticker:Cancel() end
    ticker = nil
    for _, win in ipairs(W.List()) do
        if type(win.cfg.segment) == "number" and win.cfg.segment >= FIRST then win:SetSegment("current") end
    end
    W.RefreshAll()
    Say(why or "meter test off.")
end

function T.Start(raid)
    if not W.Running() then return end
    if D.InCombat() then return Say("the meter test waits until you are out of combat.") end
    Fill(raid and RAID or PARTY)
    startedAt = Now()
    D.fake = fake
    if ticker then ticker:Cancel() end
    ticker = _G.C_Timer and _G.C_Timer.NewTicker and _G.C_Timer.NewTicker(0.5, D.Dirty) or nil
    if not W.Shown() then W.SetShown(true) end
    W.RefreshAll()
    Say("meter test on, " .. #cast .. " made up fighters. The gear on a meter window stops it; so does a real fight.")
end

function T.Command(raid)
    if D.fake and not raid then return T.Stop() end
    T.Start(raid)
end
