-- Forever STUwave: Error log
--
-- Captures Lua errors to SavedVariables so they can be read off disk instead of
-- transcribed out of screenshots of the error frame. Added 2026-09-20 after a
-- debugging round where every iteration cost a screenshot, a retype and a guess
-- -- the error frame truncates long stacks, and the interesting frame is
-- usually the one that got cut.
--
-- Loads FIRST in the .toc (before Theme.lua and every component) so it is
-- already installed when the rest of the addon runs and can catch load-time
-- errors from our own files.
--
-- Reading it: /reload or log out (SavedVariables only flush then), then read
--   WTF/Account/<id>/SavedVariables/forever-stuwave.lua
--
-- Slash commands: /fserr        summarise what has been captured
--                 /fserr clear  wipe the log

local addonName, FS = ...

-- Declared in the .toc as an account-wide SavedVariable (## SavedVariables, not
-- SavedVariablesPerCharacter, which this client never restores). Intentionally
-- global: that is the only way the client persists it.
--
-- Reset per session rather than accumulated. SavedVariables are written when
-- the UI unloads, so the file always holds exactly the session that just
-- ended -- which is what a dev loop wants. Carrying entries forward instead
-- made a stale error from an older build sit at the top of the file and look
-- like a live one, which cost two debugging rounds.
--
-- The wipe MUST happen in ADDON_LOADED, not here in the main chunk. The client
-- executes an addon's Lua files FIRST and only then injects the saved globals
-- over the top, so a main-chunk assignment is silently overwritten by the
-- restored table -- which is exactly what kept resurrecting the stale entry.
ForeverSTUwaveErrorLog = ForeverSTUwaveErrorLog or {}

-- A single bad update path can throw every frame, so cap the stored count and
-- deduplicate by message. Without this a 60fps error would fill the file with
-- thousands of identical entries and push out the first (most useful) one.
local MAX_ENTRIES = 80
-- Other addons' errors are kept too (they were always logged here), but capped
-- separately so a noisy neighbour cannot fill the log and bury ours.
local MAX_FOREIGN = 30
local byMessage = {}
local foreignStored = 0

-- Entries recorded before ADDON_LOADED. The client restores the saved table
-- OVER the global after our files have run, so anything logged while loading
-- (the errors a tester most needs) lives in a table that is about to be
-- discarded. They are kept here and put back in ADDON_LOADED.
local preLoad = {}
local preDegrade = {}   -- LogDegradeOnce entries made while our files loaded, written at ADDON_LOADED
local loaded = false

local PREFIX = "|cff22e0ffForever STUwave|r"
local CHAT_INTERVAL = 10

local function Secret(v)
    local fn = _G.issecretvalue
    if type(fn) ~= "function" then return false end
    local ok, r = pcall(fn, v)
    if not ok then return true end
    return r ~= false
end

-- The raw debugstack text, or nil when it cannot be had or cannot be trusted. Level 1 is pcall (the
-- direct caller of debugstack), then whoever called pcall, then up through this file's handler
-- frames to the frame that raised the error, so the innermost real frames come first once our own
-- are skipped. A secret result is never read.
local function RawStack()
    local ok, text = pcall(debugstack, 1, 24, 0)
    if not ok or type(text) ~= "string" or Secret(text) then return nil end
    return text
end

-- The stack with our own handler frames removed, so a stack that only passes through this file is
-- not mistaken for one that touches the addon. Builds a table and a string, so it runs only when an
-- entry is actually stored (see Record), never per throw.
local function FilterStack(raw)
    if not raw then return nil end
    local kept = {}
    for line in raw:gmatch("[^\n]+") do
        if not line:find("ErrorLog.lua", 1, true) then kept[#kept + 1] = line end
    end
    return table.concat(kept, "\n")
end

local function FirstFrame(raw)
    if not raw then return "" end
    for line in raw:gmatch("[^\n]+") do
        if not line:find("ErrorLog.lua", 1, true) then return line end
    end
    return ""
end

-- How many of the innermost real frames may carry our name for a foreign looking error to count as
-- ours. Any frame anywhere in the stack is too loose: a foreign hook that runs nested under a
-- Blizzard call we made has our frame deep below it, and swallowing that error hides somebody else's
-- bug. Six covers Blizzard code we called (a chain of its own helper frames, then ours). The stack
-- only decides for a message that does not name another addon (see NamesOtherAddon), which is what
-- keeps the wider window from swallowing a foreign hook's error.
local INNERMOST = 6

-- Case-insensitive form of a literal, as a Lua pattern, built once at load: the client's path casing
-- is not guaranteed, and lowercasing every message instead would allocate a string per throw of a
-- noisy addon.
local function CI(s)
    return (s:gsub("%a", function(c) return "[" .. c:lower() .. c:upper() .. "]" end):gsub("[^%w%[%]]", "%%%0"))
end

-- Anchored on the separator or quote BEFORE our folder name, not on `AddOns/`: the client cuts a long
-- chunk path to `...` plus its last ~52 characters (`...ddOns/<us>/LongName.lua:12:`), and a string
-- chunk is `[string "<us>/X.lua"]`. The trailing separator keeps a `<us>X/` lookalike out.
local OWN_PATH = "[/\\\"]" .. CI(addonName) .. "[/\\]"
local OWN_BARE = "^" .. CI(addonName) .. "[/\\]"
local OWN_TAINT = "'" .. CI(addonName) .. "'"
local OTHER_FOLDER = CI("AddOns") .. "[/\\][^/\\]+[/\\]"
local TAINT_OPEN = CI("tainted by") .. " '"
local BLIZZARD_PREFIX = "^" .. CI("Blizzard_")

-- True when the message names OUR addon in an anchored form: a path inside our folder
-- (`/<us>/`, `\<us>\` or `"<us>/`, so a client-truncated `...ddOns/<us>/` and `[string "<us>/X.lua"]`
-- count too), a bare chunk name at the start (`<us>/File.lua`) or a taint
-- report naming us (`tainted by '<us>'`, `AddOn '<us>'`). A bare substring is not enough: another
-- addon whose folder starts with our name, or a foreign message that only mentions our global
-- (`ForeverSTUwaveDB`), would be swallowed as ours.
local function NamesUs(err)
    return err:find(OWN_PATH) ~= nil or err:find(OWN_BARE) ~= nil or err:find(OWN_TAINT) ~= nil
end

-- True when the message itself names an addon that is not ours: a path inside another addon's
-- folder (`AddOns/<other>/` or `AddOns\<other>\`) or a taint report (`tainted by '<other>'`), matched
-- case-insensitively. Blizzard's own folders (`Blizzard_*`) are not another addon: Blizzard code we
-- called is exactly what the stack check exists for. Position arithmetic only, no strings or tables
-- built: this runs on every throw of a noisy addon. Our own name is handled before this (Classify).
local function NamesOtherAddon(err)
    local pos = 1
    while true do
        local s, e = err:find(OTHER_FOLDER, pos)
        if not s then break end
        if not err:find(BLIZZARD_PREFIX, s + 7) then return true end
        pos = e + 1
    end
    pos = 1
    while true do
        local _, e = err:find(TAINT_OPEN, pos)
        if not e then break end
        if not err:find(BLIZZARD_PREFIX, e + 1) then return true end
        pos = e + 1
    end
    return false
end

-- True when one of the first INNERMOST non-[C], non-ErrorLog frames names our addon. Walks the text
-- with find() positions and builds no strings or tables: it can run on every throw of a noisy addon.
local function OursByStack(raw)
    local pos, len, seen = 1, #raw, 0
    while pos <= len and seen < INNERMOST do
        local eol = raw:find("\n", pos, true) or (len + 1)
        if eol > pos and not raw:find("^%[C%]", pos) then
            local own = raw:find("ErrorLog.lua", pos, true)
            if not (own and own < eol) then
                seen = seen + 1
                -- Anchored to our folder, like NamesUs: a bare substring would count a
                -- `ForeverSTUwaveX` frame. A frame may also start with the bare chunk name
                -- (`<us>/File.lua`); OWN_BARE is `^`-anchored, so with `pos` it matches only here.
                local hit = raw:find(OWN_PATH, pos)
                if (hit and hit < eol) or raw:find(OWN_BARE, pos) then return true end
            end
        end
        pos = eol + 1
    end
    return false
end

local function Combat()
    local fn = _G.InCombatLockdown
    if type(fn) ~= "function" then return false end
    local ok, r = pcall(fn)
    return ok and r == true
end

local function Stamp() return date("%Y-%m-%d %H:%M:%S") end

-- Returns the entry, or nil when it was a repeat or could not be stored. A second result of true
-- means an error of ours was dropped because the log is full.
local function Record(err, stackOverride, ours, plainKey)
    err = tostring(err or "")

    -- A Lua runtime message embeds file:line, which already pins the site. A
    -- bare message (error("boom", 0), a library's own text) does not, so those
    -- also key on the first stack line; the stack is only built for them.
    -- `stack` is the RAW debugstack text (or nil); it is filtered only when stored.
    local key = err
    local stack = stackOverride
    if not plainKey and not err:find(":%d+:") then
        -- Somebody else's bare message that cannot be stored anyway (log full, or the foreign cap
        -- reached): do not build a key for it. Only its repeat count is lost.
        if not ours and (#ForeverSTUwaveErrorLog >= MAX_ENTRIES or foreignStored >= MAX_FOREIGN) then
            return nil
        end
        stack = stack or RawStack()
        key = err .. "\n" .. FirstFrame(stack)
    end

    local existing = byMessage[key]
    if existing then
        existing.count = existing.count + 1
        -- lastSeen at most once a second. date() builds a fresh string every
        -- call, and a bad update path throws at frame rate -- the player's combat
        -- pull produced 89 throws, each one allocating a timestamp nobody
        -- reads, on top of whatever the error itself allocated. Cheap to fix
        -- and the log is no less useful to the second.
        local now = GetTime and GetTime() or 0
        if now - (existing.lastStampAt or 0) >= 1 then
            existing.lastStampAt = now
            existing.lastSeen = Stamp()
        end
        return nil
    end

    if #ForeverSTUwaveErrorLog >= MAX_ENTRIES then return nil, ours and true or false end
    if not ours then
        if foreignStored >= MAX_FOREIGN then return nil end
        foreignStored = foreignStored + 1
    end

    local entry = {
        message = err,
        stack = FilterStack(stack or RawStack()) or "(stack unavailable)",
        firstSeen = Stamp(),
        lastSeen = Stamp(),
        time = time(),
        count = 1,
        combat = Combat(),
        ours = ours and true or false,
        key = key,
    }

    byMessage[key] = entry
    ForeverSTUwaveErrorLog[#ForeverSTUwaveErrorLog + 1] = entry
    if not loaded then preLoad[#preLoad + 1] = entry end
    return entry
end

-- One chat line per ~10 seconds however hard an error loops, with a count of
-- everything it stands for. print() is the cheap path; this never builds a
-- string except when it actually speaks.
local lastChatAt, lastFullAt
local pending = 0
local function Announce(text)
    local ok, now = pcall(GetTime)
    if not ok or type(now) ~= "number" then now = 0 end
    if text then
        -- The "log full" line has its own throttle and its own (absent) count: sharing the standard
        -- one let a standard line silence it, and dropped errors inflated the next (xN).
        if lastFullAt and now - lastFullAt < CHAT_INTERVAL then return end
        lastFullAt = now
        print(PREFIX .. text)
        return
    end
    pending = pending + 1
    if lastChatAt and now - lastChatAt < CHAT_INTERVAL then return end
    lastChatAt = now
    local n = pending
    pending = 0
    local line = PREFIX .. ": error was thrown and logged (/fsbug to report)"
    if n > 1 then line = line .. " (x" .. n .. ")" end
    print(line)
end

-- Verdict cache: message -> true, ONLY for POSITIONED messages (file:line in the text) that the
-- stack proved to be ours. A looping error of ours would otherwise pay for a debugstack on every
-- throw. A "not ours" verdict is never cached, and neither is anything decided without a stack: the
-- same Blizzard message can be thrown on a foreign path and then on one of ours, and a cached false
-- would hide the second. A bare message is never cached either: its text says nothing about where
-- it was thrown.
local verdicts = {}
local verdictCount = 0
local VERDICT_CAP = 100

-- Returns ours, rawStack. `rawStack` is only set when it had to be built to decide.
--   * our name in the message (a path inside the addon, or a taint report naming it): ours;
--   * another addon's folder or taint report in the message: foreign, no stack needed;
--   * otherwise the innermost INNERMOST real stack frames decide (see OursByStack). That runs even
--     with the log full: an error of ours must never reach the popup path just because nothing can
--     be stored (Handle counts it as dropped and says so).
local function Classify(err)
    if NamesUs(err) then return true end
    -- Known narrow gap: a cached true outlives the stack that proved it, so the identical positioned
    -- message thrown later from a foreign path is still read as ours until the cache is wiped.
    if verdicts[err] then return true end
    if NamesOtherAddon(err) then return false end
    local stack = RawStack()
    local ours = stack ~= nil and OursByStack(stack)
    if ours and err:find(":%d+:") then
        if verdictCount >= VERDICT_CAP then
            wipe(verdicts)
            verdictCount = 0
        end
        verdicts[err] = true
        verdictCount = verdictCount + 1
    end
    return ours, stack
end

-- Returns true when the error was ours and has been logged. Never throws.
local function Handle(err)
    if type(err) ~= "string" then
        if Secret(err) then return false end
        local ok, text = pcall(tostring, err)
        if not ok then return false end
        err = text
    elseif Secret(err) then
        return false
    end

    local ours, stack = Classify(err)
    local ok, _, dropped = pcall(Record, err, stack, ours)
    if ours then
        if ok then
            if dropped then
                FS.ErrorLogDropped = (FS.ErrorLogDropped or 0) + 1
                pcall(Announce, ": error log full, /fserr clear")
            else
                pcall(Announce)
            end
        end
        return ok
    end
    return false
end

-- Both calls are pcall'd: if a client build ever restricts or removes the error handler API the
-- addon still loads, it just stops capturing (and /fserr shows an empty log).
local okPrev, previousHandler = pcall(geterrorhandler)
if not okPrev then previousHandler = nil end
-- The handler that was installed when this file loaded: Blizzard's, or an error addon that loads
-- before us (!BugGrabber normally does). Never replaced, so a later re-wrap cannot orphan it.
local baseHandler = previousHandler
local wrapper
local busy = false
local inBase = false

-- Our own errors are logged and NOT forwarded: the previous handler is what
-- raises the Blizzard error popup, and the point is to not interrupt play.
-- Everything else goes to it untouched. ForeverSTUwaveDB.errorPassthrough
-- forwards ours as well, for when the popup is wanted back.
--
-- `busy` cuts a handler cycle: an error addon that wraps whatever handler is
-- current when it loads can end up with us as its previous while it is ours,
-- and without this one throw would recurse forever.
-- On re-entry the error has already been through Handle once (a foreign one is what got forwarded
-- here), so nothing is logged again. But swallowing it would orphan the base handler whenever the
-- re-install wrapped an addon that chains back into us (we are its previous AND it is ours), so
-- anything that is not ours is handed straight to the base handler. `inBase` cuts the cycle if the
-- base handler itself ever leads back here.
local function ForwardOnReentry(err)
    -- The outer call already handed this error to the previous handler, and that handler is the one
    -- that chained back into us: forwarding again would deliver it twice.
    if baseHandler == previousHandler then return end
    if type(err) == "string" and not Secret(err) and NamesUs(err) then
        local db = _G.ForeverSTUwaveDB
        if not (type(db) == "table" and db.errorPassthrough == true) then return end
    end
    inBase = true
    local ok, r = pcall(baseHandler, err)
    inBase = false
    if ok then return r end
end

wrapper = function(err)
    if busy then
        if inBase or not baseHandler or baseHandler == wrapper then return end
        local ok, r = pcall(ForwardOnReentry, err)
        inBase = false
        if ok then return r end
        return
    end
    busy = true
    local okHandle, handled = pcall(Handle, err)
    local forward = not (okHandle and handled)
    if not forward then
        local db = _G.ForeverSTUwaveDB
        forward = type(db) == "table" and db.errorPassthrough == true
    end
    local result
    if forward and previousHandler then
        local ok, r = pcall(previousHandler, err)
        if ok then result = r end
    end
    busy = false
    return result
end

pcall(seterrorhandler, wrapper)

-- BugGrabber / BugSack or another error addon may install its handler after
-- ours. Re-check once at login and once shortly after: if the current handler
-- is not ours, wrap it (it becomes the previous one) so we still see errors and
-- it still sees everything we do not swallow. Only ever twice, never a loop.
local function EnsureInstalled()
    local ok, current = pcall(geterrorhandler)
    if ok and current ~= wrapper and type(current) == "function" then
        previousHandler = current
        pcall(seterrorhandler, wrapper)
    end
end

-- The client's taint log (Logs/taint.log) is the only thing that names WHICH of
-- our writes made a protected call fail, and the client drops the taintLog CVar
-- on restart, so a block that happens before someone remembers to type
-- /console taintLog 2 is lost (2026-11-10: three bag-click blocks at the bank, no
-- log). Level 2 names the tainted variable read before the block. It is OPT-IN:
-- set on every login only while ForeverSTUwaveDB.taintLog is true
-- (/run ForeverSTUwaveDB.taintLog=true, then /reload), because level 2 has the
-- client write a line for every tainted read all through play, a hitch source
-- (2026-11-24: about 1000 lines in 8 minutes). The readback is kept in
-- ForeverSTUwaveDB.taintLogCVar so a client that refuses the write shows it.
-- tools/taint-watch.py copies the file off disk before a /reload truncates it.
local function EnableTaintLog()
    if type(ForeverSTUwaveDB) ~= "table" or ForeverSTUwaveDB.taintLog ~= true then return end
    local set = (C_CVar and C_CVar.SetCVar) or SetCVar
    local get = (C_CVar and C_CVar.GetCVar) or GetCVar
    if type(set) ~= "function" then return end
    local ok = pcall(set, "taintLog", "2")
    local okGet, value = false, nil
    if type(get) == "function" then okGet, value = pcall(get, "taintLog") end
    ForeverSTUwaveDB.taintLogCVar = (ok and "set" or "refused") .. " read=" .. tostring(okGet and value or "?")
end

local installFrame = CreateFrame("Frame")
installFrame:RegisterEvent("PLAYER_LOGIN")
installFrame:SetScript("OnEvent", function(self)
    self:UnregisterEvent("PLAYER_LOGIN")
    pcall(EnableTaintLog)
    pcall(EnsureInstalled)
    if C_Timer and C_Timer.After then C_Timer.After(5, function() pcall(EnsureInstalled) end) end
end)

-------------------------------------------------------------------------------
-- Blocked protected-action capture
-------------------------------------------------------------------------------

-- The "ForeverSTUwave has been blocked from an action only available to the
-- Blizzard UI" popup (ADDON_ACTION_FORBIDDEN) and the one-shot chat line for
-- ADDON_ACTION_BLOCKED are not Lua errors, so the error handler above never
-- sees them and nothing recorded WHICH protected function was blocked. The
-- client fires both events with the offending addon name and function name, so
-- log those through the same Record path (same dedupe by message, same 80 cap,
-- same lastSeen throttle) and announce them with the same throttled chat line.
--
-- Blizzard's own forbidden popup is raised by the client itself and is not
-- something an addon can suppress without touching protected state, so it is
-- left alone; this only makes sure the cause is written down.
--
-- Every block is recorded, with the addon the client blamed. Ours are kept as
-- ours; anyone else's (another addon, or a /run or macro line) counts against the
-- foreign cap. Live 2026-11-07: the stock "Interface action failed because of an
-- AddOn" line showed while this log stayed empty, so filtering to our name left a
-- block with no record of what or who. A secret argument is ignored rather than
-- compared. The message carries only the function and addon name so repeats of
-- the same block dedupe into one counted entry. The short stack goes in the
-- entry's stack field instead: it can sometimes show the tainting caller, and
-- is bounded (12 frames) and pcall'd because it is diagnostic only and this
-- handler must never throw into the client's event dispatch.
-- The bag click block (UseContainerItem from ContainerFrameItemButton_OnClick) never shows in the
-- client's taint.log (live 2026-11-11: two captures, no container line), so the log cannot say who
-- tainted the click. issecurevariable(table, key) names the addon that last wrote a field: sweep the
-- stock bag frames and their item buttons for fields an addon wrote and keep the newest sweep on the
-- entry as `taint` ("ContainerFrame1.Items[3].foo=addon; ..."). Diagnostic only: bounded, pcall'd,
-- runs only on that one block, reads no secret.
-- Keys starting "fs" are this addon's own markers on stock frames (fsBagSkin, fsSweepHook ...): written by us on purpose and
-- never read by Blizzard code, so they are left out; they used to fill the whole cap and hide the field that mattered.
local TAINT_SWEEP_MAX = 120
local function SweepTable(out, label, t)
    if type(t) ~= "table" then return end
    for k in pairs(t) do
        if #out >= TAINT_SWEEP_MAX then return end
        if type(k) == "string" and k:sub(1, 2) ~= "fs" then
            local ok, secure, by = pcall(issecurevariable, t, k)
            if ok and secure == false then out[#out + 1] = label .. "." .. k .. "=" .. tostring(by) end
        end
    end
end

local function BagTaintSweep()
    if type(issecurevariable) ~= "function" then return "(issecurevariable unavailable)" end
    local out = {}
    local function Frame(name)
        local f = _G[name]
        if type(f) ~= "table" then return end
        SweepTable(out, name, f)
        local items = rawget(f, "Items")
        if type(items) == "table" then
            for i = 1, #items do SweepTable(out, name .. ".Items[" .. i .. "]", items[i]) end
        end
    end
    for i = 1, 13 do Frame("ContainerFrame" .. i) end
    Frame("ContainerFrameCombinedBags")
    for _, g in ipairs({ "ContainerFrameItemButton_OnClick", "UseContainerItem", "ContainerFrameUtil_GetShownFrameForID" }) do
        local ok, secure, by = pcall(issecurevariable, g)
        if ok and secure == false then out[#out + 1] = g .. "=" .. tostring(by) end
    end
    if #out == 0 then return "(no addon-written field on the bag frames or their buttons)" end
    return table.concat(out, "; ")
end

-- The bank open block (PurchaseBankTab from the Camelot BankFrame's OnShow, live 2026-11-12): the taint log names
-- forever-stuwave but no read, so the same field sweep runs over the bank frames, their tabs and children, and the
-- interaction manager that shows them.
local function BankTaintSweep()
    if type(issecurevariable) ~= "function" then return "(issecurevariable unavailable)" end
    local out = {}
    local function Sweep(label, t, depth)
        if type(t) ~= "table" or #out >= TAINT_SWEEP_MAX then return end
        SweepTable(out, label, t)
        if depth <= 0 then return end
        for k, v in pairs(t) do
            if type(k) == "string" and type(v) == "table" and k ~= "__index" and #out < TAINT_SWEEP_MAX then
                Sweep(label .. "." .. k, v, depth - 1)
            end
        end
    end
    for _, name in ipairs({ "BankFrame", "BankPanel", "AccountBankPanel", "PlayerInteractionFrameManager" }) do
        local f = _G[name]
        Sweep(name, f, 1)
        local pool = type(f) == "table" and rawget(f, "bankTabPool") or nil
        if type(pool) == "table" and type(pool.EnumerateActive) == "function" then
            pcall(function()
                local i = 0
                for tab in pool:EnumerateActive() do i = i + 1; Sweep(name .. ".tab" .. i, tab, 0) end
            end)
        end
    end
    local popup = _G.StaticPopup1
    Sweep("StaticPopup1", popup, 0)
    for _, g in ipairs({ "PurchaseBankTab", "BankFrame", "BankPanel", "ShowUIPanel", "UIPanelWindows" }) do
        local ok, secure, by = pcall(issecurevariable, g)
        if ok and secure == false then out[#out + 1] = g .. "=" .. tostring(by) end
    end
    if #out == 0 then return "(no addon-written field on the bank frames)" end
    return table.concat(out, "; ")
end

-- The world map pin block (SetPassThroughButtons from MapCanvasPinMixin:CheckMouseButtonPassthrough, a quest pin acquired by
-- QuestDataProvider in combat, blamed on this addon, live 2026-12-02). secureexecuterange runs each data provider from a
-- clean state, so the taint has to come from what AcquirePin reads: the map's own fields (pinPools, ScrollContainer), a
-- pool or pin made under our taint, or a mixin method replaced by an addon. This names every addon-written field there.
local function MapTaintSweep()
    if type(issecurevariable) ~= "function" then return "(issecurevariable unavailable)" end
    local out = {}
    local map = _G.WorldMapFrame
    if type(map) == "table" then
        SweepTable(out, "WorldMapFrame", map)
        SweepTable(out, "WorldMapFrame.ScrollContainer", rawget(map, "ScrollContainer"))
        local pools = rawget(map, "pinPools")
        SweepTable(out, "WorldMapFrame.pinPools", pools)
        if type(pools) == "table" then
            for template, pool in pairs(pools) do
                if #out >= TAINT_SWEEP_MAX then break end
                local label = "pool[" .. tostring(template) .. "]"
                SweepTable(out, label, pool)
                if type(pool) == "table" and type(pool.EnumerateActive) == "function" then
                    pcall(function()
                        local i = 0
                        for pin in pool:EnumerateActive() do
                            i = i + 1
                            if i > 4 or #out >= TAINT_SWEEP_MAX then break end
                            SweepTable(out, label .. ".pin" .. i, pin)
                        end
                    end)
                end
            end
        end
        local providers = rawget(map, "dataProviders")
        if type(providers) == "table" then
            local i = 0
            for provider in pairs(providers) do
                i = i + 1
                if #out >= TAINT_SWEEP_MAX then break end
                SweepTable(out, "provider" .. i, provider)
            end
        end
    end
    for _, name in ipairs({ "MapCanvasMixin", "MapCanvasPinMixin", "MapCanvasDataProviderMixin", "QuestDataProviderMixin",
        "QuestPinMixin", "WorldMapMixin" }) do
        SweepTable(out, name, _G[name])
    end
    for _, g in ipairs({ "WorldMapFrame", "CreateFramePool", "secureexecuterange", "QuestMapFrame_UpdateAll" }) do
        local ok, secure, by = pcall(issecurevariable, g)
        if ok and secure == false then out[#out + 1] = "_G." .. g .. "=" .. tostring(by) end
    end
    if #out == 0 then return "(no addon-written field on the world map, its pools, pins, providers or mixins)" end
    return table.concat(out, "; ")
end

local function OnActionBlocked(event, blockedAddon, blockedFunc)
    if Secret(blockedAddon) or Secret(blockedFunc) then return end
    local ours = blockedAddon == addonName
    local msg = event .. ": " .. tostring(blockedFunc)
    if not ours then msg = msg .. " (blamed on " .. tostring(blockedAddon) .. ")" end
    local sweeper = (tostring(blockedFunc):find("UseContainerItem", 1, true) and BagTaintSweep)
        or (tostring(blockedFunc):find("BankTab", 1, true) and BankTaintSweep)
        or (tostring(blockedFunc):find("SetPassThroughButtons", 1, true) and MapTaintSweep) or nil
    if sweeper then
        local okSweep, sweep = pcall(sweeper)
        local after = function()
            local e = byMessage[msg]
            if e then e.taint = okSweep and sweep or ("(sweep failed: " .. tostring(sweep) .. ")") end
        end
        -- Record below creates or bumps the entry; stamp the sweep onto it once it exists.
        local okRec = pcall(function()
            if byMessage[msg] or #ForeverSTUwaveErrorLog >= MAX_ENTRIES then
                Record(msg, nil, ours, true)
            else
                -- the map block's cause sits at the far end of a long Blizzard chain, so keep its outer frames too
                local ok, s = pcall(debugstack, 2, 12, sweeper == MapTaintSweep and 14 or 0)
                if not ok or type(s) ~= "string" or Secret(s) then s = "(stack unavailable)" end
                Record(msg, s, ours, true)
            end
        end)
        pcall(after)
        if okRec and ours then pcall(Announce) end
        return
    end
    -- A repeat (or a full log) never uses a stack, so skip building one.
    if byMessage[msg] or #ForeverSTUwaveErrorLog >= MAX_ENTRIES then
        Record(msg, nil, ours, true)
    else
        local ok, s = pcall(debugstack, 2, 12, 0)
        -- Always pass a string: a nil would make Record fall back to its own
        -- stack call. A secret result is never read.
        if not ok or type(s) ~= "string" or Secret(s) then s = "(stack unavailable)" end
        Record(msg, s, ours, true)
    end
    -- Only our own blocks earn the chat line; the client already prints its own for everyone's.
    if ours then pcall(Announce) end
end

local blockedFrame = CreateFrame("Frame")
-- Feature-detected: RegisterEvent errors on an event name the client does not
-- know, and a failure here must not stop the rest of the addon loading.
pcall(blockedFrame.RegisterEvent, blockedFrame, "ADDON_ACTION_BLOCKED")
pcall(blockedFrame.RegisterEvent, blockedFrame, "ADDON_ACTION_FORBIDDEN")
blockedFrame:SetScript("OnEvent", function(_, event, blockedAddon, blockedFunc)
    pcall(OnActionBlocked, event, blockedAddon, blockedFunc)
end)

-- Bank taint tracer (2026-11-14). The bag click block reads BankPanel.bankType (BankFrameTemplates.lua:869, live
-- taint.log) and the block-time sweep found BankPanel.bankType and .purchasedBankTabData last written under this
-- addon's taint. Nothing of ours writes either field, so some Blizzard code that sets them ran on a call chain our code
-- tainted. A post-hook on each BankPanel method that writes them checks the field right after it runs, and the first
-- time it turns insecure the call stack is kept in ForeverSTUwaveDB.bankTaintTrace (the stack names the caller that
-- ran the setter). Diagnostic only: hooksecurefunc post-hooks, pcall'd, a bounded stack, no secret read, writes
-- nothing on a Blizzard frame.
local BANK_TRACE_METHODS = { "SetBankType", "FetchPurchasedBankTabData", "RefreshBankPanel", "RefreshBankTabs", "Reset",
    "OnShow", "SelectTab", "OnNewBankTabSelected", "GenerateItemSlotsForSelectedTab", "RefreshAllItemsForSelectedTab" }
local bankTraced = {}
local function TraceBankField(method, field)
    local panel = _G.BankPanel
    if bankTraced[field] or type(panel) ~= "table" or type(issecurevariable) ~= "function" then return end
    local ok, secure, by = pcall(issecurevariable, panel, field)
    if not ok or secure ~= false then return end
    bankTraced[field] = true
    local okStack, stack = pcall(debugstack, 3, 60, 20) -- deep: 20 frames stopped at SetUIPanel (2026-11-14), short of the origin
    if not okStack or type(stack) ~= "string" or Secret(stack) then stack = "(stack unavailable)" end
    if type(ForeverSTUwaveDB) ~= "table" then return end
    ForeverSTUwaveDB.bankTaintTrace = ForeverSTUwaveDB.bankTaintTrace or {}
    ForeverSTUwaveDB.bankTaintTrace[field] = {
        method = method, by = tostring(by), when = (type(date) == "function" and date("%Y-%m-%d %H:%M:%S")) or "?",
        combat = (type(InCombatLockdown) == "function" and InCombatLockdown()) and true or false, stack = stack,
    }
    pcall(FS.TaintScan, "bank " .. field .. " insecure after " .. tostring(method))
end
local function InstallBankTracer()
    local panel = _G.BankPanel
    if type(panel) ~= "table" or type(hooksecurefunc) ~= "function" then return false end
    for _, method in ipairs(BANK_TRACE_METHODS) do
        if type(panel[method]) == "function" then
            pcall(hooksecurefunc, panel, method, function()
                pcall(TraceBankField, method, "bankType")
                pcall(TraceBankField, method, "purchasedBankTabData")
            end)
        end
    end
    if type(panel.HookScript) == "function" then
        pcall(panel.HookScript, panel, "OnShow", function()
            pcall(TraceBankField, "OnShow script", "bankType")
            pcall(TraceBankField, "OnShow script", "purchasedBankTabData")
        end)
    end
    return true
end
-- A wide taint scan (/fstaintscan, and once at the first insecure bank field): every string key an addon wrote, outside our fs
-- markers, on the tables the bank open and bag click chains read: the bank frames and their mixins, the interaction manager,
-- the panel manager's tables and the bag frames, two levels deep, plus the globals those chains call. Kept in
-- ForeverSTUwaveDB.taintScan (saved on /reload). Diagnostic only, bounded, pcall'd.
local SCAN_ROOTS = { "BankFrame", "BankPanel", "AccountBankPanel", "BankFrameMixin", "BankPanelMixin", "BankPanelTabMixin",
    "BankPanelItemButtonMixin", "BankPanelSystemMixin", "PlayerInteractionFrameManager", "PlayerInteractionFrameManagerMixin",
    "UIPanelWindows", "UIParent", "ContainerFrameCombinedBags", "ContainerFrame1", "ContainerFrameSettingsManager",
    "ContainerFrameMixin", "BaseContainerFrameMixin", "ContainerFrameItemButtonMixin", "ItemButtonMixin", "EventRegistry" }
local SCAN_GLOBALS = { "ShowUIPanel", "HideUIPanel", "SetUIPanel", "CloseSpecialWindows", "CloseAllWindows", "CloseWindows",
    "UpdateUIPanelPositions", "GetUIPanel", "OpenAllBags", "CloseAllBags", "ToggleAllBags", "OpenBag", "CloseBag",
    "ContainerFrameItemButton_OnClick", "ContainerFrame_GenerateFrame", "IsBagOpen", "BankFrame_Open", "ToggleBackpack",
    "OpenBackpack", "UISpecialFrames", "BankFrame", "BankPanel" }
function FS.TaintScan(reason)
    if type(issecurevariable) ~= "function" then return "(issecurevariable unavailable)" end
    local out, seen = {}, {}
    local function Walk(label, t, depth)
        if type(t) ~= "table" or seen[t] or #out >= TAINT_SWEEP_MAX then return end
        seen[t] = true
        SweepTable(out, label, t)
        if depth <= 0 then return end
        for k, v in pairs(t) do
            if #out >= TAINT_SWEEP_MAX then return end
            if type(k) == "string" and k:sub(1, 2) ~= "fs" and k ~= "__index" and type(v) == "table" then
                Walk(label .. "." .. k, v, depth - 1)
            end
        end
    end
    for _, name in ipairs(SCAN_ROOTS) do pcall(Walk, name, _G[name], name == "UIParent" and 0 or 2) end
    for _, g in ipairs(SCAN_GLOBALS) do
        local ok, secure, by = pcall(issecurevariable, g)
        if ok and secure == false then out[#out + 1] = "_G." .. g .. "=" .. tostring(by) end
    end
    local text = #out == 0 and "(nothing insecure)" or table.concat(out, "; ")
    if type(ForeverSTUwaveDB) == "table" then
        ForeverSTUwaveDB.taintScan = ForeverSTUwaveDB.taintScan or {}
        local list = ForeverSTUwaveDB.taintScan
        list[#list + 1] = { why = tostring(reason or "manual"), when = (type(date) == "function" and date("%Y-%m-%d %H:%M:%S")) or "?",
            n = #out, scan = text }
        while #list > 6 do table.remove(list, 1) end
    end
    return text, #out
end
SLASH_FSTAINTSCAN1 = "/fstaintscan"
SlashCmdList.FSTAINTSCAN = function()
    local ok, _, n = pcall(FS.TaintScan, "manual")
    print("|cff22e0ffForever STUwave|r: taint scan " .. (ok and ("saved, " .. tostring(n) .. " entries") or "failed"))
end

-- Bag settings tracer (2026-11-18): the scan found ContainerFrameSettingsManager.isUsingCombinedBags written under this
-- addon's taint; the bag and bank code read it, which taints the bank open and then the bag click. Only
-- SetUsingCombinedBags writes it, so a post-hook keeps the stack of every call made while the field turned insecure.
do
    local mgr = _G.ContainerFrameSettingsManager
    if type(mgr) == "table" and type(mgr.SetUsingCombinedBags) == "function" and type(hooksecurefunc) == "function" then
        pcall(hooksecurefunc, mgr, "SetUsingCombinedBags", function()
            if type(issecurevariable) ~= "function" then return end
            local ok, secure, by = pcall(issecurevariable, mgr, "isUsingCombinedBags")
            if not ok then return end
            local okStack, stack = pcall(debugstack, 2, 60, 20)
            if not okStack or type(stack) ~= "string" or Secret(stack) then stack = "(stack unavailable)" end
            ForeverSTUwaveDB = ForeverSTUwaveDB or {}
            local list = ForeverSTUwaveDB.combinedBagsTrace or {}
            ForeverSTUwaveDB.combinedBagsTrace = list
            list[#list + 1] = { secure = secure and true or false, by = tostring(by), stack = stack,
                when = (type(date) == "function" and date("%Y-%m-%d %H:%M:%S")) or "?" }
            while #list > 8 do table.remove(list, 1) end
        end)
    end
end

-- World map tracer: the pin block in combat comes from the map's zoom and scroll fields (ScrollContainer.targetScale and the
-- scroll extents) being written under this addon's taint some time before the fight. A plain map open (the M key, a tracker
-- click) leaves them secure, so a post-hook on each method that writes them keeps the stack of the first call that left
-- targetScale insecure. One record per session, the newest four sessions kept.
local function InstallMapTracer()
    local map = _G.WorldMapFrame
    local sc = type(map) == "table" and rawget(map, "ScrollContainer") or nil
    if type(sc) ~= "table" or type(hooksecurefunc) ~= "function" or type(issecurevariable) ~= "function" then return false end
    local tripped = false
    local function Check(method)
        if tripped then return end
        local ok, secure, by = pcall(issecurevariable, sc, "targetScale")
        if not ok or secure ~= false then return end
        tripped = true
        local okStack, stack = pcall(debugstack, 2, 60, 20)
        if not okStack or type(stack) ~= "string" or Secret(stack) then stack = "(stack unavailable)" end
        ForeverSTUwaveDB = ForeverSTUwaveDB or {}
        local list = ForeverSTUwaveDB.mapTaintTrace or {}
        ForeverSTUwaveDB.mapTaintTrace = list
        list[#list + 1] = { method = method, by = tostring(by), stack = stack,
            combat = (type(InCombatLockdown) == "function" and InCombatLockdown()) and true or false,
            when = (type(date) == "function" and date("%Y-%m-%d %H:%M:%S")) or "?" }
        while #list > 4 do table.remove(list, 1) end
    end
    -- The pin pools: a pool made under this addon's taint taints every pin acquired from it, so the first acquire that
    -- finds its pool written by this addon keeps the stack (one record per session, apart from the scroll one).
    local poolTripped = false
    local function CheckPool(_, template)
        if poolTripped or type(template) ~= "string" then return end
        local pools = rawget(map, "pinPools")
        if type(pools) ~= "table" then return end
        local ok, secure, by = pcall(issecurevariable, pools, template)
        if not ok or secure ~= false or by ~= addonName then return end
        poolTripped = true
        local okStack, stack = pcall(debugstack, 2, 60, 20)
        if not okStack or type(stack) ~= "string" or Secret(stack) then stack = "(stack unavailable)" end
        ForeverSTUwaveDB = ForeverSTUwaveDB or {}
        local list = ForeverSTUwaveDB.mapTaintTrace or {}
        ForeverSTUwaveDB.mapTaintTrace = list
        list[#list + 1] = { method = "pool:" .. template, by = tostring(by), stack = stack,
            combat = (type(InCombatLockdown) == "function" and InCombatLockdown()) and true or false,
            when = (type(date) == "function" and date("%Y-%m-%d %H:%M:%S")) or "?" }
        while #list > 6 do table.remove(list, 1) end
    end
    local hooked = false
    if type(map.AcquirePin) == "function" then pcall(hooksecurefunc, map, "AcquirePin", CheckPool) end
    for _, method in ipairs({ "SetZoomTarget", "SetPanTarget", "CalculateScrollExtents", "ResetZoom", "ZoomIn", "ZoomOut",
        "OnCanvasSizeChanged", "SetCanvasSize", "InstantPanAndZoom", "SetNormalizedZoom" }) do
        if type(sc[method]) == "function" and pcall(hooksecurefunc, sc, method, function() Check(method) end) then hooked = true end
    end
    return hooked
end

local mapTraceFrame = CreateFrame("Frame")
mapTraceFrame:RegisterEvent("PLAYER_LOGIN")
mapTraceFrame:RegisterEvent("ADDON_LOADED")
mapTraceFrame:SetScript("OnEvent", function(self)
    local ok, hooked = pcall(InstallMapTracer)
    if ok and hooked then self:UnregisterAllEvents() end
end)

local bankTraceFrame = CreateFrame("Frame")
bankTraceFrame:RegisterEvent("PLAYER_LOGIN")
bankTraceFrame:SetScript("OnEvent", function(self)
    if type(ForeverSTUwaveDB) == "table" then ForeverSTUwaveDB.bankTaintTrace = nil end
    if pcall(InstallBankTracer) then self:UnregisterAllEvents() end
end)

-------------------------------------------------------------------------------
-- Shared warn-once-and-persist helper
-------------------------------------------------------------------------------

-- Several modules print a warning exactly once per session when they degrade
-- gracefully instead of erroring (a missing API, an unexpected region count, a
-- missing export). That chat line scrolls away and is gone -- same problem
-- Diagnostics.lua's /fsfont solved for font-load failures by also writing to
-- ForeverSTUwaveDB, which survives past the chat frame and can be read off
-- disk after a /reload. This is that same fix, shared, so every degrade site
-- routes its existing chat print through one place instead of duplicating the
-- SavedVariables plumbing per call site.
--
-- Callers keep their OWN once-per-session guard exactly as before (a boolean
-- upvalue, checked before ever calling this) -- this function does not decide
-- whether to print, only how the print is also persisted. `key` identifies the
-- degrade site (stable across calls, e.g. "nilslicemargins"); calling this
-- more than once for the same key just overwrites that key's record, so it is
-- safe to call every time the caller's own guard lets it through.
function FS.LogDegradeOnce(key, msg)
    if DEFAULT_CHAT_FRAME and DEFAULT_CHAT_FRAME.AddMessage then
        DEFAULT_CHAT_FRAME:AddMessage(msg)
    else
        print(msg)
    end

    -- Before ADDON_LOADED the saved table has not arrived, and one made here would be replaced by it, so the entry waits
    -- in preDegrade and is written when the table lands (see the ADDON_LOADED handler).
    local entry = { msg = msg, time = time() }
    if not loaded then
        preDegrade[key] = entry
        return
    end
    ForeverSTUwaveDB = ForeverSTUwaveDB or {}
    ForeverSTUwaveDB.degradeLog = ForeverSTUwaveDB.degradeLog or {}
    ForeverSTUwaveDB.degradeLog[key] = entry
end

-- The same record as LogDegradeOnce, with no chat line: for a failure the player cannot act on, kept on disk (after a
-- /reload) for whoever reads the degrade log. Never creates the database, never raises.
function FS.LogQuiet(key, msg)
    local db = ForeverSTUwaveDB
    if type(db) ~= "table" then return end
    pcall(function()
        if type(db.degradeLog) ~= "table" then db.degradeLog = {} end
        db.degradeLog[key] = { msg = tostring(msg), time = time() }
    end)
end

SLASH_FSERR1 = "/fserr"
SlashCmdList["FSERR"] = function(msg)
    msg = (msg or ""):lower():gsub("%s", "")

    if msg == "clear" then
        wipe(ForeverSTUwaveErrorLog)
        wipe(byMessage)
        wipe(preLoad)
        foreignStored = 0
        FS.ErrorLogDropped = 0
        print("|cff22e0ffForever STUwave|r: error log cleared.")
        return
    end

    local total = #ForeverSTUwaveErrorLog
    if total == 0 then
        print("|cff22e0ffForever STUwave|r: no errors captured.")
        return
    end

    print(("|cff22e0ffForever STUwave|r: %d distinct error(s) captured."):format(total))
    if (FS.ErrorLogDropped or 0) > 0 then
        print(("|cff22e0ffForever STUwave|r: log full, %d error(s) of ours not stored. /fserr clear."):format(FS.ErrorLogDropped))
    end
    for i = 1, math.min(total, 5) do
        local entry = ForeverSTUwaveErrorLog[i]
        print(("  %d) x%d  %s"):format(i, entry.count, entry.message))
    end
    print("|cff22e0ffForever STUwave|r: /reload to flush them to SavedVariables.")
end

-------------------------------------------------------------------------------
-- Guarded reload
-------------------------------------------------------------------------------

-- ReloadUI and C_UI.Reload are protected on the release client (1.60.1): a call from addon code is
-- ADDON_ACTION_BLOCKED (live 2026-11-04, from an OnClick). A slash handler or /run is addon code too,
-- so neither can reload either. Only a reload the secure macro path runs gets through, so the addon owns ONE secure button that runs /reload and every
-- reload it offers goes through it:
--
--   * `/click ForeverSTUwaveReload` (the dev tooling's guarded reload): /click is a secure command. An
--     attribute driver sets the action to "none" in combat (secure snippets do not run on this client, but
--     RegisterAttributeDriver is C-side and works, see ActionBars.lua), and PreClick drops it while moving.
--     A typed `/click [nocombat] ...` did not run on the live client (2026-11-05), so the guard is on the button.
--   * a Reload button in our own UI: the secure button is laid over it on hover (SecureReload.Cover),
--     so the player's click lands on the secure button. It is never anchored to the button it covers
--     (a protected frame anchored to ours would lock that frame in combat); it sits on UIParent at the
--     same screen rect, and hides when the pointer leaves, the covered button hides, or combat starts.
--
-- The guard exists because a reload opens the chat box and captures the keyboard. Firing one mid-fight
-- cost the player their only healing potion; firing one mid-run is its own problem.

local RELOAD_NAME = "ForeverSTUwaveReload"
local SecureReload = { NAME = RELOAD_NAME, CLICK = "/click " .. RELOAD_NAME }
FS.SecureReload = SecureReload
local reloadButton, covering, lastRefusal = nil, nil, 0
local coverMiss, buildMiss, lastCovered = nil, nil, nil   -- why the last Cover did not take, and why the button could not be made

local function Say(text) print("|cff22e0ffForever STUwave|r: " .. text) end

local function Moving()
    local fn = _G.GetUnitSpeed
    if type(fn) ~= "function" then return true end
    local ok, moving = pcall(function() return fn("player") > 0 end)
    return not ok or moving == true
end

-- Why a reload cannot run right now, or nil when it can.
local function Refusal()
    if Combat() then return "in combat" end
    if Moving() then return "moving" end
    return nil
end
SecureReload.Refusal = Refusal

-- PreClick fires on both edges of a mouse click; one line per refusal is enough.
local function Refuse(why)
    local now = type(GetTime) == "function" and GetTime() or 0
    if now - lastRefusal < 1 then return end
    lastRefusal = now
    Say("reload refused -- " .. why .. ".")
end

local function Uncover()
    if not reloadButton or Combat() then return end
    reloadButton:Hide()
end
SecureReload.Uncover = Uncover

local function Build()
    local b = CreateFrame("Button", RELOAD_NAME, UIParent, "SecureActionButtonTemplate")
    b:SetFrameStrata("FULLSCREEN_DIALOG")
    b:SetSize(1, 1)
    b:EnableMouse(true)
    b:SetPoint("CENTER", UIParent, "CENTER", 0, 0)
    -- Up only, and pinned there: /click sends an up click, and a mouse click must not run twice.
    b:RegisterForClicks("LeftButtonUp")
    b:SetAttribute("useOnKeyDown", false)
    b:SetAttribute("type", "macro")
    b:SetAttribute("macrotext", "/reload")
    -- In combat the attribute driver holds the action at "none" (no handler, so the click does nothing).
    -- Out of combat an insecure PreClick may still set attributes, so a refusal clears the action for this
    -- click and a clear one puts it back.
    if type(RegisterAttributeDriver) == "function" then
        RegisterAttributeDriver(b, "type", "[combat] none; macro")
    end
    b:SetScript("PreClick", function(self)
        if Combat() then Refuse("in combat") return end
        local why = Refusal()
        self:SetAttribute("type", not why and "macro" or nil)
        if why then Refuse(why) end
    end)
    b:SetScript("OnLeave", function(self)
        local target = covering
        Uncover()
        if target then
            local leave = target.GetScript and target:GetScript("OnLeave")
            if leave then pcall(leave, target) end
        end
    end)
    b:SetScript("OnHide", function() covering = nil end)
    b:Hide()
    return b
end

-- Built at load, or after combat when the UI was loaded in combat (a secure frame cannot be made then).
local function Ensure()
    if reloadButton then return reloadButton end
    if Combat() or type(CreateFrame) ~= "function" then return nil end
    local ok, b = pcall(Build)
    if ok then reloadButton = b else buildMiss = tostring(b) end
    return reloadButton
end
function SecureReload.Button() return Ensure() end

-- Lays the secure button over `target` (one of our own Reload buttons) for as long as the pointer is on
-- it. Returns true when it is in place. Out of combat only.
function SecureReload.Cover(target)
    -- Not laid over our buttons any more: their own click calls ReloadUI (see Explain). Kept so old callers still load.
    return false
end

function SecureReload.Covering() return covering end

-- A Reload button of ours is clicked without the cover on it (in combat, or the cover could not be
-- placed): say why nothing happened instead of doing nothing.
function SecureReload.Explain()
    -- Called from the click of one of our own Reload buttons. WoW Forever lets addon code reload inside a click or a
    -- keypress, never from an event or a timer, and only when the reload is asked for first in that click (the same
    -- finding EllesmereUI ships with). So ReloadUI comes before anything else here. Combat is still refused: a reload
    -- mid-fight costs the fight.
    if Combat() then Refuse("in combat") return end
    local reload = _G.ReloadUI or (C_UI and C_UI.Reload)
    if type(reload) == "function" then
        reload()
        return
    end
    Refuse("type /reload")
end

local reloadEvents = CreateFrame("Frame")
reloadEvents:RegisterEvent("PLAYER_LOGIN")
reloadEvents:RegisterEvent("PLAYER_REGEN_ENABLED")
-- Fires before the lockdown starts, so the cover can still be hidden.
reloadEvents:RegisterEvent("PLAYER_REGEN_DISABLED")
reloadEvents:SetScript("OnEvent", function(_, event)
    if event == "PLAYER_REGEN_DISABLED" then
        if reloadButton then reloadButton:Hide() end
    else
        Ensure()
    end
end)
Ensure()

-- /fsreload: kept so the old habit gets an answer. It cannot reload (addon code cannot), so it says how.
SLASH_FSRELOAD1 = "/fsreload"
SlashCmdList["FSRELOAD"] = function()
    -- A slash command runs inside the Enter keypress, so it may reload.
    SecureReload.Explain()
end

-------------------------------------------------------------------------------
-- Memory diagnostic
-------------------------------------------------------------------------------

-- The player watched FS MEM climb and asked whether we are leaking. The data bar
-- cannot answer that on its own: GetAddOnMemoryUsage reports memory ATTRIBUTED
-- to the addon that has not been collected yet, so it climbs for every addon
-- between garbage collections and drops when one runs. A rising number is
-- ordinary churn until proven otherwise.
--
-- What separates churn from a leak is the RETAINED figure -- what survives a
-- full collection. This command forces one and reports both, plus the change
-- since the last time it was run, so two calls a few minutes apart settle it:
--   retained flat, live climbing  -> churn, look at allocation rate
--   retained climbing             -> a real leak, something is being held
--
-- collectgarbage("collect") stalls a frame, which is why this is a manual
-- command and not something the data bar does on a timer.
local lastRetained, lastAt

SLASH_FSMEM1 = "/fsmem"
SlashCmdList["FSMEM"] = function()
    if not (UpdateAddOnMemoryUsage and GetAddOnMemoryUsage) then
        print("|cff22e0ffForever STUwave|r: memory APIs unavailable on this client.")
        return
    end

    UpdateAddOnMemoryUsage()
    local live = GetAddOnMemoryUsage(addonName) or 0
    local heapLive = collectgarbage("count")

    collectgarbage("collect")
    UpdateAddOnMemoryUsage()
    local retained = GetAddOnMemoryUsage(addonName) or 0
    local heapRetained = collectgarbage("count")

    print(("|cff22e0ffForever STUwave|r: live %.0fK -> retained %.0fK after GC (UI heap %.0fK -> %.0fK)")
        :format(live, retained, heapLive, heapRetained))

    local now = GetTime and GetTime() or 0
    if lastRetained then
        local delta = retained - lastRetained
        local minutes = (now - lastAt) / 60
        print(("  retained change since last check: %+.0fK over %.1f min (%+.0fK/min)")
            :format(delta, minutes, minutes > 0 and delta / minutes or 0))
        print("  flat retained = churn, not a leak. Climbing retained = a real leak.")
    else
        print("  baseline recorded -- run /fsmem again in a few minutes to see the trend.")
    end

    lastRetained, lastAt = retained, now

    ForeverSTUwaveMemDiag = ForeverSTUwaveMemDiag or {}
    ForeverSTUwaveMemDiag[#ForeverSTUwaveMemDiag + 1] = {
        at = date("%Y-%m-%d %H:%M:%S"),
        live = live,
        retained = retained,
        heapLive = heapLive,
        heapRetained = heapRetained,
    }
end

-------------------------------------------------------------------------------
-- Allocation sample
-------------------------------------------------------------------------------

-- /fsmem says whether the live figure is churn; this says WHERE the churn comes from. It finds our frames (walking the FS
-- namespace, then their children), wraps each one's OnUpdate and OnEvent with a counter of the Lua heap growth inside the
-- call, stops the collector for SECONDS so nothing is freed mid sample, then restores every script it still owns and prints
-- the top sources. "other" is our growth outside any wrapped script: timers, hooks on stock functions, frames not reached.
--
-- Skipped: protected and forbidden frames (a script set from addon code would taint them) and named frames that are not
-- ours. Wrapping is only for the sample; a /reload afterwards returns every script to its original state.
-- The result also lands in ForeverSTUwaveDB.allocSample (on disk after /reload).
local SAMPLE_SECONDS = 15

-- A debug name can come back as a secret string (nameplates): no method calls or conversion on it, use the address instead.
local function PlainName(f, getter)
    local ok, v = pcall(getter, f)
    if not ok or type(v) ~= "string" then return nil end
    if type(issecretvalue) == "function" and issecretvalue(v) then return nil end
    return v
end
local sampling = false

local function OursByName(f)
    local ok, name = pcall(f.GetName, f)
    if not ok then return false end
    if name == nil then return true end
    return type(name) == "string" and (name:find("^ForeverSTU") or name:find("^FS")) ~= nil
end

local function IsWidget(v)
    return type(v) == "table" and type(rawget(v, 0)) == "userdata" and type(v.GetObjectType) == "function"
end

local function Wrappable(f)
    if type(f.HasScript) ~= "function" then return false end
    local okF, forbidden = pcall(function() return f.IsForbidden and f:IsForbidden() end)
    if not okF or forbidden then return false end
    local okP, protected = pcall(function() return f.IsProtected and f:IsProtected() end)
    if not okP or protected then return false end
    return OursByName(f)
end

local function CollectFrames()
    local found, order = {}, {}
    local seen, budget = {}, 200000
    local function addFrame(f, label)
        if found[f] then return end
        if not Wrappable(f) then return end
        found[f] = label
        order[#order + 1] = f
        local ok, kids = pcall(function() return { f:GetChildren() } end)
        if ok then
            for i = 1, #kids do
                if IsWidget(kids[i]) then addFrame(kids[i], label .. ">" .. i) end
            end
        end
    end
    local function walk(t, path, depth)
        if seen[t] or depth > 7 or budget <= 0 then return end
        seen[t] = true
        if t == _G.ForeverSTUwaveDB or t == _G.ForeverSTUwaveExport or t == _G.ForeverSTUwaveErrorLog then return end
        for k, v in pairs(t) do
            budget = budget - 1
            if budget <= 0 then return end
            if type(v) == "table" then
                local key = type(k) == "string" and k or ("[" .. tostring(k) .. "]")
                if IsWidget(v) then
                    if v.HasScript then addFrame(v, path .. "." .. key) end
                elseif getmetatable(v) == nil or type(getmetatable(v)) == "table" then
                    walk(v, path .. "." .. key, depth + 1)
                end
            end
        end
    end
    walk(FS, "FS", 0)
    return found, order
end

-- "/fsalloc all": every frame in the UI with an OnUpdate or OnEvent script, ours or not, labelled by its debug name (with
-- "FS " in front when the namespace walk reaches it), event handlers split per event. Wrapping a stock frame's script taints
-- it, so /reload after this mode.
local function CollectAllScripted()
    local ours = CollectFrames()
    local found, order = {}, {}
    local f = EnumerateFrames and EnumerateFrames()
    local lastNamed = "?"   -- frames enumerate in creation order: the last named one before an anonymous frame says whose it is
    while f do
        local gname = PlainName(f, f.GetName)
        if gname then lastNamed = gname end
        local okF, bad = pcall(function() return f:IsForbidden() or f:IsProtected() end)
        if okF and not bad then
            local okU, up = pcall(f.GetScript, f, "OnUpdate")
            local okE, ev = pcall(f.GetScript, f, "OnEvent")
            if (okU and type(up) == "function") or (okE and type(ev) == "function") then
                local name = PlainName(f, f.GetDebugName) or tostring(f)
                if not gname then name = name .. " (after " .. lastNamed .. ")" end
                found[f] = ours[f] and ("FS " .. ours[f]) or name
                order[#order + 1] = f
            end
        end
        f = EnumerateFrames(f)
    end
    return found, order
end

-- "/fsalloc owners [EVENT ...]": settles whose an anonymous frame is. Calls each frame's OnUpdate once (and its OnEvent once
-- for each named event it is registered for) with the collector stopped, and keeps the calls where OUR attributed memory grew:
-- the client charges an allocation to the addon that owns the running function. Calling stock handlers taints them: /reload
-- after.
local function Owners(events)
    local tag = "|cff22e0ffForever STUwave|r: "
    local G, U, M = collectgarbage, UpdateAddOnMemoryUsage, GetAddOnMemoryUsage
    local rows = {}
    local function try(f, label, fn, ...)
        U()
        local a, h = M(addonName) or 0, G("count")
        pcall(fn, f, ...)
        U()
        local ours, heap = (M(addonName) or 0) - a, G("count") - h
        if ours > 0.05 or heap > 2 then rows[#rows + 1] = { label = label, ours = ours, heap = heap } end
    end
    G("collect")
    G("stop")
    local okScan, scanErr = pcall(function()
    local f = EnumerateFrames and EnumerateFrames()
    while f do
        local okF, bad = pcall(function() return f:IsForbidden() or f:IsProtected() end)
        if okF and not bad then
            local name = PlainName(f, f.GetDebugName) or tostring(f)
            local okP, p = pcall(f.GetParent, f)
            local parent = okP and type(p) == "table" and PlainName(p, p.GetDebugName)
            if parent and not name:find(parent, 1, true) then name = name .. " in " .. parent end
            local okU, up = pcall(f.GetScript, f, "OnUpdate")
            if okU and type(up) == "function" then try(f, name .. ":OnUpdate", up, 0.016) end
            local okE, ev = pcall(f.GetScript, f, "OnEvent")
            if okE and type(ev) == "function" then
                for _, event in ipairs(events) do
                    local okR, reg = pcall(f.IsEventRegistered, f, event)
                    if okR and reg then try(f, name .. " " .. event, ev, event) end
                end
            end
        end
        f = EnumerateFrames(f)
    end
    end)
    G("restart")
    if not okScan then print(tag .. "owner scan failed: " .. tostring(scanErr)) end
    table.sort(rows, function(a, b) return a.ours > b.ours end)
    print(tag .. ("one call each, ours / whole UI (%d rows):"):format(#rows))
    for i = 1, math.min(#rows, 14) do
        print(("  %.1fK / %.1fK  %s"):format(rows[i].ours, rows[i].heap, rows[i].label))
    end
    if type(ForeverSTUwaveDB) == "table" then ForeverSTUwaveDB.allocOwners = { at = date("%Y-%m-%d %H:%M:%S"), rows = rows } end
end

-- The handler never throws: a slash handler that throws leaves its arguments in the chat box as a Say draft.
-- "/fsalloc fn Path.To.Function [number ...]": calls FS.Path.To.Function(numbers...) once with the collector stopped and
-- prints the Lua heap it grew by, to price one step of a refresh.
local function PriceFn(msg)
    local tag = "|cff22e0ffForever STUwave|r: "
    local path = msg:match("^%s*fn%s+([%w_%.]+)")
    local fn = FS
    for part in (path or ""):gmatch("[^%.]+") do fn = type(fn) == "table" and fn[part] or nil end
    if type(fn) ~= "function" then print(tag .. "no function FS." .. tostring(path)) return end
    local args = {}
    for n in msg:gsub("^%s*fn%s+[%w_%.]+", ""):gmatch("%-?[%d%.]+") do args[#args + 1] = tonumber(n) end
    collectgarbage("collect")
    collectgarbage("stop")
    local before = collectgarbage("count")
    local ok, err = pcall(fn, unpack(args))
    local grew = collectgarbage("count") - before
    collectgarbage("restart")
    print(tag .. ("FS.%s: %.2fK%s"):format(path, grew, ok and "" or (" (threw: " .. tostring(err) .. ")")))
end

local function Alloc(msg)
    if type(msg) == "string" and msg:find("^%s*fn%s") then return PriceFn(msg) end
    if type(msg) == "string" and msg:find("^%s*owners") then
        local events = {}
        for word in msg:gmatch("[%u_]+") do events[#events + 1] = word end
        return Owners(events)
    end
    local everyFrame = type(msg) == "string" and msg:find("all") ~= nil
    local tag = "|cff22e0ffForever STUwave|r: "
    if sampling then print(tag .. "a sample is already running.") return end
    if not (C_Timer and C_Timer.After and UpdateAddOnMemoryUsage and GetAddOnMemoryUsage) then
        print(tag .. "sampling APIs unavailable on this client.")
        return
    end
    local found, order
    if everyFrame then found, order = CollectAllScripted() else found, order = CollectFrames() end
    local kb, calls, wrapped, originals = {}, {}, {}, {}
    local count = collectgarbage
    for _, f in ipairs(order) do
        for _, script in ipairs({ "OnUpdate", "OnEvent" }) do
            local okHas, has = pcall(f.HasScript, f, script)
            local orig = okHas and has and f:GetScript(script)
            if type(orig) == "function" then
                local label = found[f] .. ":" .. script
                if script == "OnUpdate" then kb[label], calls[label] = 0, 0 end
                local w
                if script == "OnEvent" then
                    -- one row per event; the row key is made once per event, outside the measured span
                    local keys = {}
                    w = function(self, event, ...)
                        local before = count("count")
                        orig(self, event, ...)
                        local grew = count("count") - before
                        local key = keys[event]
                        if not key then
                            key = label .. " " .. tostring(event)
                            keys[event] = key
                            kb[key], calls[key] = 0, 0
                        end
                        kb[key] = kb[key] + grew
                        calls[key] = calls[key] + 1
                    end
                else
                    w = function(...)
                        local before = count("count")
                        orig(...)
                        kb[label] = kb[label] + (count("count") - before)
                        calls[label] = calls[label] + 1
                    end
                end
                if pcall(f.SetScript, f, script, w) then
                    wrapped[#wrapped + 1] = { f = f, script = script, w = w, orig = orig }
                end
            end
        end
    end
    sampling = true
    collectgarbage("collect")
    collectgarbage("stop")
    UpdateAddOnMemoryUsage()
    local fsStart, heapStart = GetAddOnMemoryUsage(addonName) or 0, collectgarbage("count")
    print(tag .. ("sampling %d scripts on %d frames for %ds..."):format(#wrapped, #order, SAMPLE_SECONDS))
    C_Timer.After(SAMPLE_SECONDS, function()
        local ok, err = pcall(function()
            UpdateAddOnMemoryUsage()
            local fsGrew = (GetAddOnMemoryUsage(addonName) or 0) - fsStart
            local heapGrew = collectgarbage("count") - heapStart
            for _, r in ipairs(wrapped) do
                if r.f:GetScript(r.script) == r.w then r.f:SetScript(r.script, r.orig) end
            end
            local rows, attributed = {}, 0
            for label, v in pairs(kb) do
                attributed = attributed + v
                if v > 0 then rows[#rows + 1] = { label = label, kb = v, calls = calls[label] } end
            end
            table.sort(rows, function(a, b) return a.kb > b.kb end)
            print(tag .. ("ours %.0fK in %ds (%.1fK/s), whole UI %.0fK; in wrapped scripts %.0fK, other %.0fK")
                :format(fsGrew, SAMPLE_SECONDS, fsGrew / SAMPLE_SECONDS, heapGrew, attributed, fsGrew - attributed))
            local saved = {
                at = date("%Y-%m-%d %H:%M:%S"), seconds = SAMPLE_SECONDS, ours = fsGrew, heap = heapGrew,
                attributed = attributed, scripts = #wrapped, frames = #order, top = {},
            }
            for i = 1, math.min(#rows, 25) do
                local r = rows[i]
                if i <= 14 then print(("  %.1fK/s  %s  (%d calls)"):format(r.kb / SAMPLE_SECONDS, r.label, r.calls)) end
                saved.top[i] = { label = r.label, kb = r.kb, calls = r.calls }
            end
            if type(ForeverSTUwaveDB) == "table" then ForeverSTUwaveDB.allocSample = saved end
        end)
        collectgarbage("restart")
        sampling = false
        if not ok then print(tag .. "sample failed: " .. tostring(err)) end
    end)
end

SLASH_FSALLOC1 = "/fsalloc"
SlashCmdList["FSALLOC"] = function(msg)
    local ok, err = pcall(Alloc, msg)
    if not ok then
        collectgarbage("restart")
        sampling = false
        print("|cff22e0ffForever STUwave|r: sample failed: " .. tostring(err))
    end
end

-------------------------------------------------------------------------------
-- Secure-snippet check
-------------------------------------------------------------------------------

-- Settles, with observable evidence rather than inference, whether this client
-- can compile a NEW restricted closure at addon-load time.
--
-- Why this exists: RegisterStateDriver on our action bars fails inside
-- BuildRestrictedClosure (RestrictedExecution.lua:79, which calls
-- loadstring_untainted). Reading `type(loadstring_untainted)` from /run proves
-- nothing, because that runs in the tainted environment after the global may
-- have been captured into a local and removed from _G. And a bare Execute()
-- proves nothing either, because SecureHandlerExecute only queues the body via
-- an attribute -- the print fires whether or not the snippet ever ran.
--
-- So: run a snippet whose ONLY job is to leave a value behind, then read that
-- value back. If it comes back, snippets compile. If not, they do not.
-- The result is stored in ForeverSTUwaveDB.snippet, which reaches disk with the rest of the account-wide
-- store (a bare global would not: only the names declared in the .toc are saved).
local function Check()
    local result = {
        when = date("%Y-%m-%d %H:%M:%S"),
        loadstringUntainted = type(loadstring_untainted),
        loadstring = type(loadstring),
    }

    local frame = CreateFrame("Frame", "ForeverSTUwaveSnippetHeader", UIParent, "SecureHandlerStateTemplate")
    result.isProtected = tostring(frame:IsProtected())
    result.explicitlyProtected = tostring(select(2, frame:IsProtected()))

    -- 1. Does a brand-new Execute body compile and actually run?
    local ok, err = pcall(function()
        frame:Execute([[ self:SetAttribute("fscheck", "ran") ]])
    end)
    result.executeCallOk = tostring(ok)
    result.executeError = ok and "" or tostring(err)
    result.executeSideEffect = tostring(frame:GetAttribute("fscheck"))

    -- 2. Does a state driver install without throwing? This is the exact call
    --    that fails in ActionBars.lua, reduced to the smallest possible body.
    --    A driver runs its snippet on a later frame, so the side effect is read again after a moment, and once more in the
    --    first fight: the snippet leaves the state it was called with, "calm" or "fight".
    local ok2, err2 = pcall(function()
        frame:SetAttribute("_onstate-check", [[ self:SetAttribute("fscheck2", newstate) ]])
        RegisterStateDriver(frame, "check", "[combat] fight; calm")
    end)
    result.stateDriverOk = tostring(ok2)
    result.stateDriverError = ok2 and "" or tostring(err2)
    result.stateDriverSideEffect = tostring(frame:GetAttribute("fscheck2"))

    -- 3. Does re-running a body Blizzard ALREADY compiled work? If a previously
    --    seen body succeeds while a new one fails, the factory cache is warm
    --    from load and the compiler itself is unavailable now -- which would
    --    explain why Blizzard's own UI works and ours does not.
    local ok3 = pcall(function()
        frame:Execute([[ self:SetAttribute("fscheck", "ran") ]])
    end)
    result.executeRepeatOk = tostring(ok3)

    ForeverSTUwaveDB = ForeverSTUwaveDB or {}
    ForeverSTUwaveDB.snippet = result

    local function ReadLater(field, seconds)
        if not (C_Timer and C_Timer.After) then return end
        C_Timer.After(seconds, function()
            result[field .. "Execute"] = tostring(frame:GetAttribute("fscheck"))
            result[field .. "State"] = tostring(frame:GetAttribute("fscheck2"))
        end)
    end
    ReadLater("later", 2)
    local fight = CreateFrame("Frame")
    fight:RegisterEvent("PLAYER_REGEN_DISABLED")
    fight:SetScript("OnEvent", function(self)
        self:UnregisterEvent("PLAYER_REGEN_DISABLED")
        ReadLater("fight", 1)
    end)
end

local checkFrame = CreateFrame("Frame")
checkFrame:RegisterEvent("ADDON_LOADED")
checkFrame:RegisterEvent("PLAYER_LOGIN")
checkFrame:SetScript("OnEvent", function(self, event, loadedAddon)
    if event == "ADDON_LOADED" then
        if loadedAddon ~= addonName then return end
        self:UnregisterEvent("ADDON_LOADED")
        -- Saved globals have landed by now, so this wipe actually sticks.
        wipe(ForeverSTUwaveErrorLog)
        wipe(byMessage)
        foreignStored = 0
        -- Put back what was logged while our files loaded (see preLoad).
        for _, entry in ipairs(preLoad) do
            ForeverSTUwaveErrorLog[#ForeverSTUwaveErrorLog + 1] = entry
            byMessage[entry.key or entry.message] = entry
            if not entry.ours then foreignStored = foreignStored + 1 end
        end
        wipe(preLoad)
        if next(preDegrade) then
            ForeverSTUwaveDB = ForeverSTUwaveDB or {}
            ForeverSTUwaveDB.degradeLog = ForeverSTUwaveDB.degradeLog or {}
            for key, entry in pairs(preDegrade) do ForeverSTUwaveDB.degradeLog[key] = entry end
            wipe(preDegrade)
        end
        loaded = true
        return
    end

    self:UnregisterEvent("PLAYER_LOGIN")

    -- Measured HERE, on PLAYER_LOGIN, not at file scope: the client restores
    -- saved globals AFTER an addon's files run, so anything assigned during
    -- load is silently clobbered by last session's value. That is what kept
    -- the grid diagnostic looking stale.
    ForeverSTUwaveScaleDiag = {
        when = date("%H:%M:%S"),
        uiParentW = UIParent:GetWidth(),
        uiParentH = UIParent:GetHeight(),
        uiParentScale = UIParent:GetScale(),
        uiParentEffScale = UIParent:GetEffectiveScale(),
        screenW = GetScreenWidth and GetScreenWidth() or -1,
        screenH = GetScreenHeight and GetScreenHeight() or -1,
        uiScaleCVar = tostring(GetCVar and GetCVar("uiScale")),
        layoutScale = (FS.Layout and FS.Layout.Scale) and FS.Layout.Scale() or -1,
        gridW = FSActionGrid and FSActionGrid:GetWidth() or -1,
        gridLeft = FSActionGrid and FSActionGrid:GetLeft() or -1,
        gridBottom = FSActionGrid and FSActionGrid:GetBottom() or -1,
        stackW = FSActionBarStack and FSActionBarStack:GetWidth() or -1,
    }
end)

-- The check answered its question on 2026-09-20 (snippets do not execute here)
-- and its two deliberate failures were popping the error frame on every login,
-- so it no longer runs automatically. /fssnippet re-runs it if the client ever
-- changes and the answer needs re-checking. It had another slash name until FSCheck.lua
-- (the in-game check) took /fscheck; this one is /fssnippet now.
SLASH_FSSNIPPET1 = "/fssnippet"
SlashCmdList["FSSNIPPET"] = function()
    pcall(Check)
    print("|cff22e0ffForever STUwave|r: check run; /reload to flush it to SavedVariables.")
end

-------------------------------------------------------------------------------
-- Single secure-button test  (/fsbtn)
-------------------------------------------------------------------------------

-- The smallest possible test of the ONLY remaining action-bar design, before
-- anything gets built on top of it.
--
-- The check above proved secure SNIPPETS never execute on this client, which
-- rules out LibActionButton: its buttons receive their type/action attributes
-- inside the UpdateState snippet, so they would stay permanently empty.
--
-- What is untested is whether a plain SecureActionButtonTemplate whose
-- attributes are set DIRECTLY from Lua still casts. That path involves no
-- restricted closure at all -- the click handling is C-side -- so it should be
-- unaffected. "Should be" is exactly the kind of claim that cost this project
-- an evening, so: one button, clicked by a human, before 72 more get built.
--
-- /fsbtn  puts a button in the middle of the screen bound to action slot 1
--         (the first slot of the main bar). Click it. If it casts what slot 1
--         holds, the design works and the rebuild is straightforward.
local testButton

SLASH_FSBTN1 = "/fsbtn"
SlashCmdList["FSBTN"] = function()
    if InCombatLockdown() then
        print("|cff22e0ffForever STUwave|r: out of combat only.")
        return
    end

    if not testButton then
        testButton = CreateFrame(
            "CheckButton", "FSTestSecureButton", UIParent,
            "ActionButtonTemplate, SecureActionButtonTemplate"
        )
        testButton:SetSize(64, 64)
        testButton:SetPoint("CENTER", UIParent, "CENTER", 0, 120)
        testButton:RegisterForClicks("AnyUp", "AnyDown")
    end

    -- Set directly, no snippet anywhere in the path.
    testButton:SetAttribute("type", "action")
    testButton:SetAttribute("action", 1)

    -- Paint it by hand: without LibActionButton nothing else will.
    local texture = GetActionTexture and GetActionTexture(1)
    if texture and testButton.icon then
        testButton.icon:SetTexture(texture)
    end

    testButton:Show()

    print("|cff22e0ffForever STUwave|r: test button up, centre screen, bound to "
        .. "action slot 1. Click it -- does it cast what is in slot 1?")
    print(("|cff22e0ffForever STUwave|r: slot 1 texture = %s"):format(tostring(texture)))
end
