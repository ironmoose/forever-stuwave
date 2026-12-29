-- Forever STUwave: Meters, posting to chat
-- FS.MeterPost: the "Post to chat" line of a meter window's gear. It lists where you can write (Say, your group, your guild, a whisper,
-- each channel you are in, another channel by name) and how many lines, and writes the window's meter and fight there as plain lines:
--
--   Damage Done, Gravelmaw (1:14)
--   1. Vexa 11.9K (161)
--
-- Only from a click, because the game wants one for Say and for channels, and all lines go out in that click. Only plain numbers: in a
-- fight they are secret and the lines are refused. The test fight's made up lines go to your own chat window and nowhere else.

local _, FS = ...

local D, W, Menu = FS.MeterData, FS.MeterWindow, FS.MeterMenu
if not (D and W and Menu) then return end
local Config = FS.Config

local P = {}
FS.MeterPost = P

P.SETTING_LINES = { key = "meters.postLines", default = 5 }
P.LINES = { { value = 3, text = "Top 3" }, { value = 5, text = "Top 5" }, { value = 10, text = "Top 10" } }
if Config and Config.RegisterDefault then Config.RegisterDefault(P.SETTING_LINES.key, P.SETTING_LINES.default) end

local MOST, CHANNELS = 255, 20
local WAIT = "The numbers can be posted once the fight is over."

local function Say(text)
    if type(_G.print) == "function" then _G.print("|cff22e0ffSTUwave|r: " .. text) end
end

local function Plain(v)
    if D.IsSecret(v) then return nil end
    return v
end

local function Ask(name, ...)
    local f = _G[name]
    if type(f) ~= "function" then return nil end
    local ok, a, b = pcall(f, ...)
    if not ok then return nil end
    return Plain(a), Plain(b)
end

local function Count()
    local n = Config and Config.Get and Config.Get(P.SETTING_LINES.key)
    for _, o in ipairs(P.LINES) do if o.value == n then return n end end
    return P.SETTING_LINES.default
end

-- The lines for a window, or nil and why not.
function P.Lines(win)
    local res = win:Data()
    if not res.ok then return nil, res.reason end
    if res.secret or D.InCombat() then return nil, WAIT end
    if res.note or #res.rows == 0 then return nil, "Nothing to post in this window." end
    local info = res.type
    local clock = D.ClockText(D.Clock(win.cfg.segment))
    local out = { (res.source and res.source .. ": " or "") .. D.TypeLabel(info) .. ", " .. W.SegmentName(win.cfg.segment)
        .. (clock ~= "" and " (" .. clock .. ")" or "") }
    for i = 1, math.min(#res.rows, Count()) do
        local row = res.rows[i]
        local text = i .. ". " .. row.name
        if row.share then
            text = ("%s %s (%d%%)"):format(text, D.Abbrev(row.total), row.share)
        elseif info.noSub and not info.deaths then
            text = text .. " " .. D.Abbrev(row.total)
        elseif not info.deaths then
            local first, second = row.total, row.per
            if info.per then first, second = second, first end
            text = ("%s %s (%s)"):format(text, D.Abbrev(first), D.Abbrev(second))
        end
        out[#out + 1] = text
    end
    for i, line in ipairs(out) do out[i] = line:gsub("|", ""):sub(1, MOST) end
    return out
end

-- Writes the window's lines to a chat type ("SAY", "PARTY", ..., "WHISPER" with a name, "CHANNEL" with a number).
function P.Send(win, kind, target)
    local lines, why = P.Lines(win)
    if not lines then
        Say(why)
        return false
    end
    if D.fake then
        Say("test fight, so only you see this:")
        for _, line in ipairs(lines) do _G.print(line) end
        return true
    end
    local chat = _G.C_ChatInfo
    if type(chat) == "table" and type(chat.InChatMessagingLockdown) == "function" and Plain(chat.InChatMessagingLockdown()) ~= false then
        Say("the game does not let addons write to chat right now.")
        return false
    end
    local send = type(chat) == "table" and chat.SendChatMessage or _G.SendChatMessage
    if type(send) ~= "function" then return false end
    for _, line in ipairs(lines) do
        if not pcall(send, line, kind, nil, target) then
            Say("the game refused the message.")
            return false
        end
    end
    return true
end

-- The full name: a first name alone is not enough where characters have a surname.
local function Ask2(fn, ...)
    local ok, v = pcall(fn, ...)
    if ok and not D.IsSecret(v) then return v end
end

local function AskWhisper(win)
    local name = Ask("UnitIsPlayer", "target") == true and Ask("UnitIsUnit", "target", "player") ~= true and (FS.GetFullUnitName and Ask2(FS.GetFullUnitName, "target") or Ask("UnitName", "target")) or ""
    Menu.Ask({ text = "Whisper it to", initial = type(name) == "string" and name or "", accept = "Post", onAccept = function(to)
        if to ~= "" then P.Send(win, "WHISPER", to) end
    end })
end

local function AskChannel(win)
    Menu.Ask({ text = "Post to the channel", initial = "", accept = "Post", onAccept = function(to)
        if to == "" then return end
        local id = Ask("GetChannelName", tonumber(to) or to)
        if type(id) ~= "number" or id <= 0 then return Say("you are not in a channel named " .. to .. ".") end
        P.Send(win, "CHANNEL", id)
    end })
end

local function Officer()
    local g = _G.C_GuildInfo
    if type(g) ~= "table" then return false end
    local f = g.CanSpeakInOfficerChat or g.IsGuildOfficer
    if type(f) ~= "function" then return false end
    local ok, yes = pcall(f)
    return ok and Plain(yes) == true
end

function P.Items(win)
    local items = {}
    local function add(it) items[#items + 1] = it end
    local function to(text, kind, on)
        if on then add({ text = text, onClick = function() P.Send(win, kind) end }) end
    end
    local lines, why = P.Lines(win)
    if not lines then return { { text = why, disabled = true } } end
    add({ text = "POST " .. lines[1]:upper(), header = true })
    to("Say", "SAY", true)
    to("Party", "PARTY", Ask("IsInGroup", 1) == true)
    to("Raid", "RAID", Ask("IsInRaid", 1) == true)
    to("Instance", "INSTANCE_CHAT", Ask("IsInGroup", 2) == true)
    to("Guild", "GUILD", Ask("IsInGuild") == true)
    to("Officer", "OFFICER", Ask("IsInGuild") == true and Officer())
    add({ text = "Whisper...", onClick = function() AskWhisper(win) end })
    add({ rule = true })
    add({ text = "YOUR CHANNELS", header = true })
    for i = 1, CHANNELS do
        local id, name = Ask("GetChannelName", i)
        if type(id) == "number" and id > 0 and type(name) == "string" then
            add({ text = id .. ". " .. name, onClick = function() P.Send(win, "CHANNEL", id) end })
        end
    end
    add({ text = "Other channel...", onClick = function() AskChannel(win) end })
    add({ rule = true })
    add(W.Step("Lines", P.LINES, Count(), function(v) Config.Set(P.SETTING_LINES.key, v) end, function() return P.Items(win) end))
    return items
end

function P.Open(win) Menu.Open(win.ui.gear, P.Items(win)) end
