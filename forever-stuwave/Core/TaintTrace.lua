-- Taint trace: finds the first field a Blizzard window writes while its code runs under this addon's taint, and keeps the
-- calls that led there. Opt in, for one or more windows named by their global (/fstrace WorldMapFrame), saved per account
-- and armed on every login until /fstrace off. Results land in ForeverSTUwaveDB.taintTrace.log on the next /reload.
--
-- Why: the client's taint log (taintLog 2) names only GLOBAL reads, and a window's own code is usually tainted by a FIELD
-- it reads (a frame key, a mixin table), which that log never shows. issecurevariable(table, key) names the addon that
-- last wrote a field, so a post-hook on every method of the window tree can tell which method first wrote a key while
-- tainted, with the stack and the last calls before it. Two deep sweeps list every key an addon wrote in the tree: one
-- when the trace arms, one at the first tainted write; a key of ours in the first one that the window reads is the seed.
--
-- Diagnostic only: nothing is armed unless asked, every step is pcall'd and bounded, no secret is compared, no Blizzard
-- frame is written (hooksecurefunc only, which hands the caller back untainted).

local _, FS = ...

local T = {}
FS.TaintTrace = T

T.MAX_TABLES = 600        -- tables walked per root
T.MAX_HOOKS = 2500        -- methods hooked per root
T.MAX_DEPTH = 6           -- table and child frame depth from the root
T.MAX_EVENTS = 30         -- tainted writes kept
T.MAX_SWEEP = 200         -- addon-written keys kept per sweep
T.RING = 80               -- calls kept before each write
T.SKIP = { OnUpdate = true, GetParent = true }
-- Methods that only read: kept in the call ring, no key scan.
local function Reader(name)
    return name:match("^Get") or name:match("^Is") or name:match("^Has") or name:match("^Should") or name:match("^Can")
end

local function Secret(v)
    return type(issecretvalue) == "function" and issecretvalue(v) or false
end

local function Now()
    return (type(date) == "function" and date("%Y-%m-%d %H:%M:%S")) or "?"
end

local function Store()
    if type(ForeverSTUwaveDB) ~= "table" then return nil end
    local s = ForeverSTUwaveDB.taintTrace
    if type(s) ~= "table" then
        s = { roots = {} }
        ForeverSTUwaveDB.taintTrace = s
    end
    if type(s.roots) ~= "table" then s.roots = {} end
    return s
end

-- Insecure string keys of one table: key -> addon. Keys starting "fs" are this addon's own markers and are listed too,
-- apart, since Blizzard code never reads them but a pairs() walk would.
local function Insecure(t)
    local out = {}
    if type(t) ~= "table" or type(issecurevariable) ~= "function" then return out end
    local ok = pcall(function()
        for k in pairs(t) do
            if type(k) == "string" and not Secret(k) then
                local okv, secure, by = pcall(issecurevariable, t, k)
                if okv and secure == false then out[k] = tostring(by) end
            end
        end
    end)
    if not ok then return out end
    return out
end

-- Every table under the root: frame children and string keyed table fields, with a path for each.
-- A frame counts only when its parent chain reaches the root (a field can point at UIParent or another window); a plain
-- table (a pool, a mixin field) counts when it is reached from inside.
local function InRoot(t, root)
    if type(t.GetObjectType) ~= "function" then return true end
    for _ = 1, 40 do
        if t == root then return true end
        if type(t) ~= "table" or type(t.GetParent) ~= "function" then return false end
        local ok, parent = pcall(t.GetParent, t)
        if not ok then return false end
        t = parent
    end
    return false
end

local function Walk(root, rootName)
    local paths, order = {}, {}
    local function Visit(t, path, depth)
        if type(t) ~= "table" or paths[t] or #order >= T.MAX_TABLES or not InRoot(t, root) then return end
        paths[t] = path
        order[#order + 1] = t
        if depth >= T.MAX_DEPTH then return end
        pcall(function()
            for k, v in pairs(t) do
                if #order >= T.MAX_TABLES then return end
                if type(k) == "string" and k ~= "__index" and type(v) == "table" and not Secret(v) then
                    Visit(v, path .. "." .. k, depth + 1)
                end
            end
        end)
        if type(t.GetChildren) == "function" then
            local ok, kids = pcall(function() return { t:GetChildren() } end)
            if ok then
                for i, kid in ipairs(kids) do Visit(kid, path .. ":child" .. i, depth + 1) end
            end
        end
    end
    Visit(root, rootName, 0)
    return paths, order
end

local function Sweep(order, paths)
    local out = {}
    for _, t in ipairs(order) do
        for k, by in pairs(Insecure(t)) do
            if #out >= T.MAX_SWEEP then return out end
            out[#out + 1] = paths[t] .. "." .. k .. "=" .. by
        end
    end
    table.sort(out)
    return out
end

local armed = {}

function T.Arm(rootName)
    if armed[rootName] or type(hooksecurefunc) ~= "function" or type(issecurevariable) ~= "function" then return false end
    local root = _G[rootName]
    if type(root) ~= "table" then return false end
    armed[rootName] = true
    local s = Store()
    if not s then return false end
    s.log = type(s.log) == "table" and s.log or {}
    local rec = { root = rootName, armedAt = Now(), events = {}, hooks = 0, tables = 0 }
    s.log[rootName] = rec

    local paths, order = Walk(root, rootName)
    rec.tables = #order
    rec.atArm = Sweep(order, paths)
    local known = {}
    for _, t in ipairs(order) do known[t] = Insecure(t) end

    local ring, seq = {}, 0
    local function Note(t, method)
        seq = seq + 1
        ring[#ring + 1] = (paths[t] or "?") .. ":" .. method
        if #ring > T.RING then table.remove(ring, 1) end
        if #rec.events >= T.MAX_EVENTS or Reader(method) then return end
        local now = Insecure(t)
        local fresh, before = {}, known[t] or {}
        for k, by in pairs(now) do
            if before[k] == nil and k:sub(1, 2) ~= "fs" then fresh[#fresh + 1] = k .. "=" .. by end
        end
        known[t] = now
        if #fresh == 0 then return end
        table.sort(fresh)
        local okStack, stack = pcall(debugstack, 3, 40, 12)
        if not okStack or type(stack) ~= "string" or Secret(stack) then stack = "(stack unavailable)" end
        local ev = { seq = seq, at = Now(), call = (paths[t] or "?") .. ":" .. method, keys = table.concat(fresh, ", "),
            combat = (type(InCombatLockdown) == "function" and InCombatLockdown()) and true or false, stack = stack,
            ring = table.concat(ring, " > ") }
        rec.events[#rec.events + 1] = ev
        if #rec.events == 1 then rec.atFirst = Sweep(order, paths) end
    end

    for _, t in ipairs(order) do
        if rec.hooks >= T.MAX_HOOKS then break end
        local methods = {}
        pcall(function()
            for k, v in pairs(t) do
                if type(k) == "string" and type(v) == "function" and not T.SKIP[k] and k:sub(1, 2) ~= "fs" then
                    methods[#methods + 1] = k
                end
            end
        end)
        table.sort(methods)
        for _, m in ipairs(methods) do
            if rec.hooks >= T.MAX_HOOKS then break end
            if pcall(hooksecurefunc, t, m, function() pcall(Note, t, m) end) then rec.hooks = rec.hooks + 1 end
        end
    end
    return true
end

local function ArmAll()
    local s = Store()
    if not s then return end
    for name in pairs(s.roots) do pcall(T.Arm, name) end
end

local function Say(text)
    print("|cff22e0ffForever STUwave|r: " .. text)
end

SLASH_FSTRACE1 = "/fstrace"
SlashCmdList.FSTRACE = function(msg)
    local s = Store()
    if not s then return end
    local arg = type(msg) == "string" and msg:match("^%s*(%S+)") or nil
    if arg == "off" then
        s.roots = {}
        Say("trace off from the next /reload")
    elseif arg then
        s.roots[arg] = true
        local ok, done = pcall(T.Arm, arg)
        Say("trace on for " .. arg .. ((ok and done) and ", armed" or ", armed at the next /reload if it exists then"))
    else
        local names = {}
        for name in pairs(s.roots) do names[#names + 1] = name end
        Say("trace " .. (#names > 0 and table.concat(names, ", ") or "off"))
    end
end

-- Armed after login and again a little later, so a window built late (a load on demand addon) is found too.
local loader = CreateFrame("Frame")
loader:RegisterEvent("PLAYER_LOGIN")
loader:SetScript("OnEvent", function()
    pcall(ArmAll)
    if type(C_Timer) == "table" and type(C_Timer.After) == "function" then C_Timer.After(5, function() pcall(ArmAll) end) end
end)
