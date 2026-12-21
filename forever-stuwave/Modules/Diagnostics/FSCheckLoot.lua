-- Forever STUwave: /fscheck loot -- opt-in, read-only check of what group loot lets an addon read
--
-- Typed once before a group dungeon. It records into ForeverSTUwaveDB.fscheck.loot what the party roll board needs,
-- so the board is built on measured APIs instead of guessed ones:
--   meta     when, class, level, zone, group size, status, errors
--   apis     which loot, inspect, item, guild and addon message functions exist ("absent" for a missing one), and the
--            function names of the C_LootHistory, C_GuildInfo and C_PaperDollInfo tables
--   own      out of combat: your equipped links and item levels, and the equippable items in your bags (what the FOR YOU
--            line reads)
--   events   the first EVENT_CAP payloads of each roll, loot history, loot chat, inspect, inventory, roster and addon
--            message event; a roll start also reads GetLootRollItemInfo / GetLootRollItemLink; a loot history drop also
--            dumps C_LootHistory's sorted drop info (every player's pick and roll, if the client hands them out)
--   inspect  each party member once, the first time they are in inspect range out of combat (never while the inspect
--            window is open): NotifyInspect, then on INSPECT_READY the count of readable gear links and their levels
--   guild    the roster size and, where the client has them, the guild profession lists (GetNumGuildTradeSkill)
--   addon    one addon message sent to the party with a private prefix: the send result and whether it came back
-- `/fscheck loot` starts it (any time), again prints its status, `/fscheck loot off` stops it. It stops by itself after
-- TIMEOUT seconds. Read it after /reload or logout: SavedVariables/forever-stuwave.lua (ForeverSTUwaveDB.fscheck.loot).
--
-- Rules (the same as FSCheck.lua): nothing runs at load; every call is pcall'd; read-only (NotifyInspect is the one
-- request it makes, and the inspect window is never touched); a secret value is stored as the text "secret" and never
-- compared, concatenated or indexed; every event is dropped when the run ends.

local FS = select(2, ...)
if type(FS) ~= "table" then return end

local LT = { TIMEOUT = 7200, EVENT_CAP = 40, STR = 200, DEPTH = 4, KEYS = 40, TICK = 3, PREFIX = "FSLTCHK" }
FS.FSCheckLoot = LT
LT.runId = 0
LT.live = nil
LT.frame = nil
LT.seen = {}          -- GUIDs already asked for this run
LT.pending = nil      -- { guid, unit, at } of the one inspect in flight

LT.EVENTS = {
    "START_LOOT_ROLL", "CANCEL_LOOT_ROLL", "CANCEL_ALL_LOOT_ROLLS", "LOOT_ROLLS_COMPLETE", "CONFIRM_LOOT_ROLL",
    "LOOT_HISTORY_UPDATE_ENCOUNTER", "LOOT_HISTORY_UPDATE_DROP", "LOOT_HISTORY_CLEAR_HISTORY", "LOOT_HISTORY_GO_TO_ENCOUNTER",
    "LOOT_HISTORY_FULL_UPDATE", "LOOT_HISTORY_ROLL_COMPLETE", "LOOT_HISTORY_ROLL_CHANGED", "LOOT_HISTORY_AUTO_SHOW",
    "CHAT_MSG_LOOT", "CHAT_MSG_SYSTEM", "INSPECT_READY", "UNIT_INVENTORY_CHANGED", "PLAYER_EQUIPMENT_CHANGED",
    "GROUP_ROSTER_UPDATE", "GUILD_ROSTER_UPDATE", "GUILD_TRADESKILL_UPDATE", "CHAT_MSG_ADDON", "ENCOUNTER_END",
}
LT.APIS = {
    "GetLootRollItemInfo", "GetLootRollItemLink", "GetLootRollTimeLeft", "RollOnLoot", "GetActiveLootRollIDs",
    "NotifyInspect", "CanInspect", "ClearInspectPlayer", "CheckInteractDistance", "GetInventoryItemLink", "GetInspectSpecialization",
    "GetAverageItemLevel", "GetItemStats", "IsEquippableItem", "GetItemInfo", "IsInGuild", "UnitIsInMyGuild",
    "GetNumGuildMembers", "GetGuildRosterInfo", "GuildRoster", "GetNumGuildTradeSkill", "GetGuildTradeSkillInfo",
    "QueryGuildMembersForRecipe", "GetProfessions", "GetProfessionInfo", "RegisterAddonMessagePrefix", "SendAddonMessage",
}
LT.TABLES = { "C_LootHistory", "C_GuildInfo", "C_PaperDollInfo", "C_ChatInfo", "C_Item", "C_Container", "C_LootJournal" }
LT.SLOTS = { 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18 }

-- Values ----------------------------------------------------------------------------------------------------------

function LT.Secret(v)
    if type(issecretvalue) ~= "function" then return false end
    local ok, s = pcall(issecretvalue, v)
    return (not ok) or s == true
end

-- One value as storable data: plain strings (capped), numbers and booleans as they are, "secret" for a secret one,
-- tables walked to DEPTH (KEYS entries each), anything else as its type.
function LT.Val(v, depth)
    if LT.Secret(v) then return "secret" end
    local t = type(v)
    if t == "string" then return #v > LT.STR and (string.sub(v, 1, LT.STR) .. "...") or v end
    if t == "number" or t == "boolean" or t == "nil" then return v end
    if t ~= "table" then return "<" .. t .. ">" end
    depth = depth or 0
    if depth >= LT.DEPTH then return "<table>" end
    local out, n = {}, 0
    local ok = pcall(function()
        for k, x in pairs(v) do
            n = n + 1
            if n > LT.KEYS then out["..."] = "more"; break end
            local key = (type(k) == "string" or type(k) == "number") and not LT.Secret(k) and k or ("<key" .. n .. ">")
            out[key] = LT.Val(x, depth + 1)
        end
    end)
    if not ok then return "<unreadable table>" end
    return out
end

-- fn(...) under pcall, every return through Val: { "absent" } for a missing function, { "error: ..." } for a throw.
function LT.Call(fn, ...)
    if type(fn) ~= "function" then return { "absent" } end
    local res = { pcall(fn, ...) }
    if not res[1] then return { "error: " .. tostring(res[2]) } end
    local out = {}
    for i = 2, math.min(#res, 12) do out[i - 1] = LT.Val(res[i]) end
    return out
end

function LT.Path(name)
    local a, b = string.match(name, "^([%w_]+)%.([%w_]+)$")
    if a then return type(_G[a]) == "table" and _G[a][b] or nil end
    return _G[name]
end

function LT.Err(where, err)
    local live = LT.live
    if not live then return end
    live.meta.errors = live.meta.errors or {}
    if #live.meta.errors < 40 then live.meta.errors[#live.meta.errors + 1] = where .. ": " .. tostring(err) end
end

function LT.Say(text) print("fscheck: loot " .. text) end

-- Snapshots -------------------------------------------------------------------------------------------------------

function LT.Apis()
    local out = { fn = {}, tables = {} }
    for _, name in ipairs(LT.APIS) do
        local f = LT.Path(name)
        if f == nil and _G.C_ChatInfo and (name == "SendAddonMessage" or name == "RegisterAddonMessagePrefix") then
            f = _G.C_ChatInfo[name]
        end
        out.fn[name] = type(f) == "function" and "present" or "absent"
    end
    for _, tname in ipairs(LT.TABLES) do
        local t = _G[tname]
        if type(t) == "table" then
            local names = {}
            for k, v in pairs(t) do if type(v) == "function" then names[#names + 1] = k end end
            table.sort(names)
            out.tables[tname] = table.concat(names, ",")
        else
            out.tables[tname] = "absent"
        end
    end
    return out
end

function LT.ItemLevel(link)
    local c = _G.C_Item
    if type(link) ~= "string" then return nil end
    return LT.Call(c and c.GetDetailedItemLevelInfo or _G.GetDetailedItemLevelInfo, link)[1]
end

function LT.Own()
    local own = { worn = {}, bags = {}, avg = LT.Call(_G.GetAverageItemLevel) }
    for _, slot in ipairs(LT.SLOTS) do
        local link = LT.Call(_G.GetInventoryItemLink, "player", slot)[1]
        own.worn[slot] = { link = link, ilvl = LT.ItemLevel(link) }
    end
    local cont = _G.C_Container
    local equipLoc = function(link)
        local r = LT.Call(_G.C_Item and _G.C_Item.GetItemInfoInstant or _G.GetItemInfoInstant, link)
        return r[4]
    end
    if type(cont) == "table" then
        for bag = 0, 4 do
            local n = LT.Call(cont.GetContainerNumSlots, bag)[1]
            if type(n) == "number" then
                for slot = 1, n do
                    local link = LT.Call(cont.GetContainerItemLink, bag, slot)[1]
                    if type(link) == "string" then
                        local loc = equipLoc(link)
                        if type(loc) == "string" and loc ~= "" and #own.bags < 30 then
                            own.bags[#own.bags + 1] = { bag = bag, slot = slot, link = link, loc = loc, ilvl = LT.ItemLevel(link) }
                        end
                    end
                end
            end
        end
    end
    local first = own.worn[5] and own.worn[5].link or own.worn[1] and own.worn[1].link
    if type(first) == "string" then
        own.statsSample = LT.Call(_G.C_Item and _G.C_Item.GetItemStats or _G.GetItemStats, first)
    end
    own.professions = LT.Call(_G.GetProfessions)
    return own
end

-- Events ----------------------------------------------------------------------------------------------------------

function LT.Log(event, rec)
    local live = LT.live
    local list = live.events[event]
    if not list then list = {}; live.events[event] = list end
    live.counts[event] = (live.counts[event] or 0) + 1
    if #list >= LT.EVENT_CAP then return end
    rec.t = math.floor((GetTime() - live.meta.started) * 10) / 10
    rec.combat = InCombatLockdown and InCombatLockdown() or false
    list[#list + 1] = rec
end

function LT.OnEvent(event, ...)
    local args = { ... }
    local rec = { args = LT.Val(args) }
    local lh = _G.C_LootHistory
    if event == "START_LOOT_ROLL" then
        rec.info = LT.Call(_G.GetLootRollItemInfo, args[1])
        rec.link = LT.Call(_G.GetLootRollItemLink, args[1])[1]
        rec.party = LT.Party()
        -- the roll card as this client draws it: every region and child, half a second after it shows
        local rollID = args[1]
        C_Timer.After(0.5, function()
            local okW, errW = pcall(function()
                for i = 1, 4 do
                    local f = _G["GroupLootFrame" .. i]
                    if type(f) == "table" and f.rollID == rollID then
                        LT.live.cards = LT.live.cards or {}
                        if #LT.live.cards < 3 then LT.live.cards[#LT.live.cards + 1] = { frame = i, tree = LT.Walk(f, 3) } end
                    end
                end
            end)
            if not okW then LT.Err("walk", errW) end
        end)
    elseif event == "LOOT_HISTORY_UPDATE_DROP" and type(lh) == "table" then
        rec.sorted = LT.Call(lh.GetSortedInfoForDrop, args[1], args[2])
    elseif event == "LOOT_HISTORY_UPDATE_ENCOUNTER" and type(lh) == "table" then
        rec.drops = LT.Call(lh.GetSortedDropsForEncounter, args[1])
        rec.info = LT.Call(lh.GetInfoForEncounter, args[1])
    elseif event == "CHAT_MSG_ADDON" then
        local prefix = args[1]
        if LT.Secret(prefix) or prefix ~= LT.PREFIX then
            -- other addons' traffic: count the prefix only, never the text
            LT.live.addon.prefixes[LT.Secret(prefix) and "secret" or tostring(prefix)] = true
            return
        end
        LT.live.addon.received = LT.Val({ args[2], args[3], args[4] })
    elseif event == "INSPECT_READY" then
        rec.read = LT.InspectRead(args[1])
    elseif event == "GUILD_ROSTER_UPDATE" or event == "GUILD_TRADESKILL_UPDATE" then
        LT.Guild()
    elseif event == "CHAT_MSG_SYSTEM" then
        -- only roll lines ("X rolls 63 (1-100)") and loot lines matter; anything else is counted, not kept
        local text = args[1]
        if LT.Secret(text) then rec.args = "secret" elseif type(text) ~= "string" or not string.find(text, "%(1%-100%)") then return end
    end
    LT.Log(event, rec)
end

-- One line per region and child of `obj`, `depth` levels down: key, type, layer, shown, alpha, size, atlas or texture, text.
function LT.Walk(obj, depth, out, indent, keys)
    out, indent = out or {}, indent or ""
    if keys == nil then
        keys = {}
        for k, v in pairs(obj) do if type(k) == "string" and type(v) == "table" then keys[v] = k end end
    end
    local function Line(r)
        local t = LT.Call(r.GetObjectType, r)[1]
        local w, h = LT.Call(r.GetWidth, r)[1], LT.Call(r.GetHeight, r)[1]
        local parts = { indent .. tostring(keys[r] or LT.Call(r.GetName, r)[1] or "-"), tostring(t),
            "shown=" .. tostring(LT.Call(r.IsShown, r)[1]), "a=" .. tostring(LT.Call(r.GetAlpha, r)[1]),
            ("%sx%s"):format(tostring(type(w) == "number" and math.floor(w) or w), tostring(type(h) == "number" and math.floor(h) or h)) }
        if t == "Texture" then
            parts[#parts + 1] = "layer=" .. tostring(LT.Call(r.GetDrawLayer, r)[1])
            parts[#parts + 1] = "atlas=" .. tostring(LT.Call(r.GetAtlas, r)[1])
            parts[#parts + 1] = "tex=" .. tostring(LT.Call(r.GetTexture, r)[1])
        elseif t == "FontString" then
            local text = LT.Call(r.GetText, r)[1]
            parts[#parts + 1] = "text=" .. (LT.Secret(text) and "secret" or tostring(text))
        end
        if r.fsHeld or r.fsMine then parts[#parts + 1] = "ours" end
        out[#out + 1] = table.concat(parts, " ")
    end
    for _, r in ipairs({ obj:GetRegions() }) do if #out < 200 then Line(r) end end
    for _, c in ipairs({ obj:GetChildren() }) do
        if #out < 200 then
            Line(c)
            if depth > 1 then
                local sub = {}
                for k, v in pairs(c) do if type(k) == "string" and type(v) == "table" then sub[v] = k end end
                LT.Walk(c, depth - 1, out, indent .. "  ", sub)
            end
        end
    end
    return out
end

function LT.Party()
    local out = {}
    for i = 1, 4 do
        local u = "party" .. i
        if UnitExists(u) then
            out[u] = { name = LT.Val(UnitName(u)), class = LT.Val(select(2, UnitClass(u))), level = LT.Val(UnitLevel(u)),
                guild = LT.Call(_G.UnitIsInMyGuild, u)[1], near = LT.Call(_G.CheckInteractDistance, u, 1)[1] }
        end
    end
    return out
end

-- Inspect ---------------------------------------------------------------------------------------------------------

function LT.Tick(id)
    if id ~= LT.runId or not LT.live then return end
    local ok, err = pcall(LT.TryInspect)
    if not ok then LT.Err("tick", err) end
    if GetTime() - LT.live.meta.started > LT.TIMEOUT then LT.Stop("timeout"); return end
    C_Timer.After(LT.TICK, function() LT.Tick(id) end)
end

function LT.TryInspect()
    local live = LT.live
    if LT.pending and GetTime() - LT.pending.at < 6 then return end
    if LT.pending then
        live.inspect[#live.inspect + 1] = { unit = LT.pending.unit, result = "no INSPECT_READY in 6s" }
        LT.pending = nil
    end
    if InCombatLockdown() then return end
    local f = _G.InspectFrame
    if type(f) == "table" and f.IsShown and f:IsShown() then return end
    for i = 1, 4 do
        local u = "party" .. i
        local guid = UnitExists(u) and UnitGUID(u)
        if guid and not LT.Secret(guid) and not LT.seen[guid] then
            local near = LT.Call(_G.CheckInteractDistance, u, 1)[1]
            local can = LT.Call(_G.CanInspect, u)[1]
            if near == true and can == true then
                LT.seen[guid] = true
                local r = LT.Call(_G.NotifyInspect, u)
                LT.pending = { guid = guid, unit = u, at = GetTime() }
                live.meta.inspectsAsked = (live.meta.inspectsAsked or 0) + 1
                if r[1] ~= nil and r[1] ~= "absent" then live.meta.notifyReturn = r[1] end
                return
            elseif near == "secret" or can == "secret" then
                live.meta.inspectGateSecret = true
            end
        end
    end
end

function LT.InspectRead(guid)
    local p = LT.pending
    if not (p and not LT.Secret(guid) and guid == p.guid) then return "not ours" end
    LT.pending = nil
    local u, out = p.unit, { unit = p.unit, links = 0, levels = {} }
    for _, slot in ipairs(LT.SLOTS) do
        local link = LT.Call(_G.GetInventoryItemLink, u, slot)[1]
        if link == "secret" then
            out.secretLinks = (out.secretLinks or 0) + 1
        elseif type(link) == "string" then
            out.links = out.links + 1
            if slot == 3 or slot == 5 or slot == 7 or slot == 16 then out["link" .. slot] = link end
            out.levels[slot] = LT.ItemLevel(link)
        end
    end
    local pd = _G.C_PaperDollInfo
    out.inspectIlvl = LT.Call(pd and pd.GetInspectItemLevel, u)[1]
    out.spec = LT.Call(_G.GetInspectSpecialization, u)[1]
    local f = _G.InspectFrame
    if not (type(f) == "table" and f.IsShown and f:IsShown()) then LT.Call(_G.ClearInspectPlayer) end
    LT.live.inspect[#LT.live.inspect + 1] = out
    return "read"
end

-- Guild and addon messages ----------------------------------------------------------------------------------------

function LT.Guild()
    local live = LT.live
    local g = { inGuild = LT.Call(_G.IsInGuild)[1], members = LT.Call(_G.GetNumGuildMembers), skills = {} }
    local n = LT.Call(_G.GetNumGuildTradeSkill)[1]
    g.numTradeSkill = n
    if type(n) == "number" then
        for i = 1, math.min(n, 12) do g.skills[i] = LT.Call(_G.GetGuildTradeSkillInfo, i) end
    end
    g.firstMember = LT.Call(_G.GetGuildRosterInfo, 1)
    live.guild = g
end

function LT.AddonPing()
    local live = LT.live
    local chat = _G.C_ChatInfo
    local reg = chat and chat.RegisterAddonMessagePrefix or _G.RegisterAddonMessagePrefix
    local send = chat and chat.SendAddonMessage or _G.SendAddonMessage
    live.addon.register = LT.Call(reg, LT.PREFIX)[1]
    if IsInGroup and IsInGroup() then
        live.addon.channel = (LE_PARTY_CATEGORY_INSTANCE and IsInGroup(LE_PARTY_CATEGORY_INSTANCE) and "INSTANCE_CHAT") or "PARTY"
        live.addon.send = LT.Call(send, LT.PREFIX, "ping", live.addon.channel)
    else
        live.addon.send = "not in a group at start"
    end
end

-- Start / stop ----------------------------------------------------------------------------------------------------

function LT.Start()
    if LT.live then LT.Say(LT.StatusLine()); return end
    ForeverSTUwaveDB = ForeverSTUwaveDB or {}
    ForeverSTUwaveDB.fscheck = ForeverSTUwaveDB.fscheck or {}
    LT.runId = LT.runId + 1
    LT.seen, LT.pending = {}, nil
    local _, class = UnitClass("player")
    local live = {
        meta = { when = date and date("%Y-%m-%d %H:%M:%S") or "?", class = class, level = UnitLevel("player"),
            zone = LT.Val(GetRealZoneText and GetRealZoneText()), group = GetNumGroupMembers and GetNumGroupMembers() or 0,
            started = GetTime(), status = "running", build = LT.Val({ GetBuildInfo() }) },
        events = {}, counts = {}, inspect = {}, addon = { prefixes = {} },
    }
    ForeverSTUwaveDB.fscheck.loot = live
    LT.live = live
    local ok, err = pcall(function() live.apis = LT.Apis() end)
    if not ok then LT.Err("apis", err) end
    if InCombatLockdown() then live.own = "skipped: started in combat"
    else ok, err = pcall(function() live.own = LT.Own() end); if not ok then LT.Err("own", err) end end
    -- the first roll card's tree right away (it exists hidden), so the card's art is known before any roll
    if type(_G.GroupLootFrame1) == "table" then
        ok, err = pcall(function() live.cardIdle = LT.Walk(_G.GroupLootFrame1, 3) end); if not ok then LT.Err("walk", err) end
    end
    ok, err = pcall(LT.Guild); if not ok then LT.Err("guild", err) end
    if IsInGuild and IsInGuild() then
        local roster = _G.C_GuildInfo and _G.C_GuildInfo.GuildRoster or _G.GuildRoster
        LT.Call(roster)
    end
    LT.frame = LT.frame or CreateFrame("Frame")
    LT.frame:SetScript("OnEvent", function(_, event, ...)
        local okE, errE = pcall(LT.OnEvent, event, ...)
        if not okE then LT.Err(event, errE) end
    end)
    live.meta.unknownEvents = {}
    for _, e in ipairs(LT.EVENTS) do
        if not pcall(LT.frame.RegisterEvent, LT.frame, e) then live.meta.unknownEvents[#live.meta.unknownEvents + 1] = e end
    end
    ok, err = pcall(LT.AddonPing); if not ok then LT.Err("addon", err) end
    local id = LT.runId
    C_Timer.After(LT.TICK, function() LT.Tick(id) end)
    LT.Say("check running. Play the dungeon as normal, then /reload to save")
end

function LT.Stop(why)
    if not LT.live then LT.Say("not running"); return end
    LT.runId = LT.runId + 1
    if LT.frame then pcall(LT.frame.UnregisterAllEvents, LT.frame) end
    LT.live.meta.status = why or "stopped"
    LT.live.meta.ran = math.floor(GetTime() - LT.live.meta.started)
    LT.live = nil
    LT.Say(why == "timeout" and "check finished, /reload to save" or "check stopped, /reload to save")
end

function LT.StatusLine()
    local live, n = LT.live, 0
    for _, c in pairs(live.counts) do n = n + c end
    return string.format("running %ds: %d events, %d players read", math.floor(GetTime() - live.meta.started), n, #live.inspect)
end
