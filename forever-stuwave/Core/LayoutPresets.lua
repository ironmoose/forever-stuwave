-- Forever STUwave: Layout presets
-- FS.LayoutPresets applies one of the whole screen layouts in Core/LayoutPresetData.lua (the table: adding a layout is adding a
-- table there, nothing here changes). The Layouts page of /fsconfig lists them (Modules/Config/ConfigPageLayouts.lua); a layout
-- is then customised in /fsedit like any other.
--
-- A layout is written through the paths that already exist, so /fsedit, the layout export and every module that listens see
-- it as if the player had done it by hand: a built bar preset (BarLayout.ApplyPreset), the hub switch, the pieces' modes
-- (BarLayout.SetPiece), the class tab settings (tabs.show, tabs.detach, tabs.look), plain settings (Config.Set), a bar's seat
-- (actionbars.bar.<n>.x and .y) and frame seats (FS.Layout.SetOverride, which is what the layout-only export carries).
--
-- Apply, in this order:
--   1. everything any layout owns is saved as the copy of the layout in use, then every seat any layout names goes back to its
--      shipped seat and every setting any layout owns to its default: this is what makes STUwave a no-op on a default profile
--      and what lets one layout replace another without leftovers. Keys nobody names are the player's, shared by every layout,
--      and stay. (The per-layout copies: see "EACH LAYOUT KEEPS ITS OWN COPY" below.)
--   2. the layout's saved copy when it has one; else the player's base look, then the bar preset, the hub switch, the pieces,
--      the class tabs, the settings, the bar seats, the frame seats.
--   3. when a seat moved, the applied frames are seated again and the chat is asked to re-seat itself (what Reset all positions
--      does in the layout editor).
-- Nothing is read from health or power. Nothing here is a secure call: the secure parts (bars, class tab hosts) follow the
-- settings through their own modules, which already hold their changes in combat.
--
-- COMBAT: Apply in combat queues the layout and returns "queued"; PLAYER_REGEN_ENABLED applies it. A second request replaces it,
-- Cancel or a profile change drops it (it was meant for the profile that was in use). Nothing is written while it waits.
--
-- Reload: none. Every key written here already takes effect live through its own module (bars, tabs and chat re-seat at once).
-- Not applied: the objectives tracker (a Blizzard Edit Mode system, see Modules/Tracker/TrackerSeat.lua) and the player and
-- target corner seats (raw UI units). A layout export carries frame seats only; bars, tabs and the hub are settings.

local _, FS = ...

local LP = FS.LayoutPresets or {}
FS.LayoutPresets = LP

local PREFIX = "|cff22e0ffstuwave://layouts|r  "

local pending                 -- the key of the layout waiting for combat to end
local applying = false
local listeners = {}

local function Say(text) print(PREFIX .. text) end

local function Forward(err)
    if FS.Layout and FS.Layout.ForwardError then FS.Layout.ForwardError(err) end
end

local function Finite(v) return type(v) == "number" and v - v == 0 end

local function Data()
    local data = FS.LayoutPresetData
    return type(data) == "table" and data or {}
end

-- Words the player reads: a string, one line, no em or en dash.
local function Plain(text)
    return type(text) == "string" and text ~= "" and not text:find("[\r\n]") and not text:find("\226\128[\147\148]")
end

local function Notify()
    for _, fn in ipairs(listeners) do
        local ok, err = pcall(fn)
        if not ok then Forward(err) end
    end
end

local function TabList()
    local tabs = FS.ClassTabs
    return type(tabs) == "table" and type(tabs.LIST) == "table" and tabs.LIST or {}
end

-------------------------------------------------------------------------------
-- The table
-------------------------------------------------------------------------------

-- The layouts the page lists: every table with a key whose `ship` is not false, in table order.
function LP.List()
    local list = {}
    for _, preset in ipairs(Data()) do
        if type(preset) == "table" and type(preset.key) == "string" and preset.ship ~= false then list[#list + 1] = preset end
    end
    return list
end

-- Any layout by key, listed or not.
function LP.Get(key)
    if type(key) ~= "string" then return nil end
    for _, preset in ipairs(Data()) do
        if type(preset) == "table" and preset.key == key then return preset end
    end
end

-- What a layout may own: { settings = sorted keys, seats = sorted ids }. Read from the table each time, so a layout added at
-- run time is owned from then on.
function LP.OwnedKeys()
    local settings, seen, frame = {}, {}, {}
    local function add(key)
        if type(key) == "string" and not seen[key] then
            seen[key] = true
            settings[#settings + 1] = key
        end
    end
    local bars = FS.BarLayout
    if bars then
        for n = 1, bars.MAX_BARS do
            add(bars.Key(n, "on")); add(bars.Key(n, "x")); add(bars.Key(n, "y"))
            for field in pairs(bars.FIELD_DEFAULT) do add(bars.Key(n, field)) end
        end
        for _, piece in ipairs(bars.PIECES) do add("actionbars.piece." .. piece) end
    end
    add("actionbars.piece.keys.x"); add("actionbars.piece.keys.y"); add("actionbars.hub")
    add("tabs.look")
    for _, tab in ipairs(TabList()) do
        add(tab.showKey); add(tab.detachKey); add(tab.lookKey)
    end
    local structural = {}
    for key in pairs(seen) do structural[key] = true end
    local seats, seatSeen = {}, {}
    for _, preset in ipairs(Data()) do
        if type(preset) == "table" then
            for key in pairs(type(preset.settings) == "table" and preset.settings or {}) do
                add(key)
                if not structural[key] then frame[key] = true end
            end
            for id in pairs(type(preset.seats) == "table" and preset.seats or {}) do
                if type(id) == "string" and not seatSeen[id] then
                    seatSeen[id] = true
                    seats[#seats + 1] = id
                end
            end
        end
    end
    table.sort(settings)
    table.sort(seats)
    local look = {}
    for key in pairs(frame) do look[#look + 1] = key end
    table.sort(look)
    return { settings = settings, seats = seats, look = look, structural = structural }
end

-------------------------------------------------------------------------------
-- Seats
-------------------------------------------------------------------------------

local function DesignSize()
    local layout = FS.Layout
    return (layout and layout.DESIGN_W) or 2560, (layout and layout.DESIGN_H) or 1440
end

-- What a spec says: { x, y } (raw) or one of left, cx, right with one of top, cy, bottom (screen px from the top left).
-- Returns "raw", "screen" or nil and a problem.
local function SpecKind(spec)
    if type(spec) ~= "table" then return nil, "a seat is not a table" end
    local raw = spec.x ~= nil or spec.y ~= nil
    local h = (spec.left ~= nil and 1 or 0) + (spec.cx ~= nil and 1 or 0) + (spec.right ~= nil and 1 or 0)
    local v = (spec.top ~= nil and 1 or 0) + (spec.cy ~= nil and 1 or 0) + (spec.bottom ~= nil and 1 or 0)
    if raw then
        if h + v > 0 then return nil, "a seat is either x and y or a screen rect, not both" end
        if not (Finite(spec.x) and Finite(spec.y)) then return nil, "x and y must both be numbers" end
        return "raw"
    end
    if h ~= 1 or v ~= 1 then return nil, "a screen rect needs exactly one of left, cx, right and one of top, cy, bottom" end
    for _, field in ipairs({ "left", "cx", "right", "top", "cy", "bottom" }) do
        if spec[field] ~= nil and not Finite(spec[field]) then return nil, field .. " must be a number" end
    end
    return "screen"
end

-- A frame's top left in screen px for a screen spec of a w x h frame.
local function ScreenCorner(spec, w, h)
    local left = spec.left or (spec.cx and spec.cx - w / 2) or (spec.right and spec.right - w)
    local top = spec.top or (spec.cy and spec.cy - h / 2) or (spec.bottom and spec.bottom - h)
    return left, top
end

-- The layout entry's own x and y for a screen rect, by how the entry is anchored (design px, Y up from the centre).
local ANCHORS = {
    ["CENTER|CENTER"] = function(left, top, w, h, W, H) return left + w / 2 - W / 2, H / 2 - (top + h / 2) end,
    ["TOPLEFT|CENTER"] = function(left, top, _, _, W, H) return left - W / 2, H / 2 - top end,
    ["BOTTOMLEFT|BOTTOMLEFT"] = function(left, top, _, h, _, H) return left, H - (top + h) end,
    ["TOPLEFT|TOPLEFT"] = function(left, top) return left, -top end,
}

-- x, y for frame seat `id`, or nil and a problem.
local function SeatXY(id, spec)
    local layout = FS.Layout
    local entry = layout and layout[id]
    if type(entry) ~= "table" or not Finite(entry.x) or not Finite(entry.y) then return nil, "no frame seat " .. tostring(id) end
    local kind, problem = SpecKind(spec)
    if not kind then return nil, problem end
    if kind == "raw" then return spec.x, spec.y end
    if entry.unscaled then return nil, id .. " is seated in raw UI units, give it x and y" end
    local anchor = ANCHORS[tostring(entry.point) .. "|" .. tostring(entry.relPoint)]
    if not (anchor and Finite(entry.w) and Finite(entry.h)) then return nil, id .. " cannot be placed by a screen rect, give it x and y" end
    local W, H = DesignSize()
    local left, top = ScreenCorner(spec, entry.w, entry.h)
    return anchor(left, top, entry.w, entry.h, W, H)
end

-- The live x and y of every id, joined: what changed is told by comparing two of these.
local function SeatPrint(ids)
    local parts = {}
    for _, id in ipairs(ids) do
        local entry = FS.Layout and FS.Layout[id]
        if type(entry) == "table" then parts[#parts + 1] = ("%s=%.3f,%.3f"):format(id, entry.x or 0, entry.y or 0) end
    end
    return table.concat(parts, ";")
end

-------------------------------------------------------------------------------
-- Checking a layout
-------------------------------------------------------------------------------

local function KnownTab(key)
    local tabs = FS.ClassTabs
    return type(tabs) == "table" and type(tabs.BY_KEY) == "table" and tabs.BY_KEY[key] ~= nil
end

local function ValidLook(look, allowEmpty)
    if allowEmpty and look == "" then return true end
    local tabs = FS.ClassTabs
    for _, known in ipairs(type(tabs) == "table" and tabs.LOOKS or {}) do
        if known == look then return true end
    end
    return false
end

-- A list of tab keys or the word "all": returns a problem, or nil.
local function TabKeysProblem(name, value)
    if value == "all" then return nil end
    if type(value) ~= "table" then return name .. " must be \"all\" or a list of tab keys" end
    for _, key in ipairs(value) do
        if not KnownTab(key) then return name .. " names an unknown tab " .. tostring(key) end
    end
end

-- Returns nil when `preset` can be applied, else the first problem as one line.
function LP.Validate(preset)
    if type(preset) ~= "table" then return "a layout is not a table" end
    if type(preset.key) ~= "string" or not preset.key:match("^[%w_]+$") then return "a layout has no usable key" end
    local name = preset.key
    local function bad(text) return name .. ": " .. text end
    if not Plain(preset.label) then return bad("the label is missing or is not plain text") end
    if not Plain(preset.tip) then return bad("the tip is missing or is not plain text") end
    if preset.ship ~= nil and type(preset.ship) ~= "boolean" then return bad("ship must be true or false") end
    if preset.hub ~= nil and type(preset.hub) ~= "boolean" then return bad("hub must be true or false") end
    local bars = FS.BarLayout
    if preset.bars ~= nil then
        local found = false
        for _, built in ipairs(bars and bars.PRESETS or {}) do
            if built.key == preset.bars then found = true end
        end
        if not found then return bad("there is no bar preset " .. tostring(preset.bars)) end
    end
    if preset.pieces ~= nil then
        if type(preset.pieces) ~= "table" then return bad("pieces must be a table") end
        for piece, mode in pairs(preset.pieces) do
            local known = false
            for _, p in ipairs(bars and bars.PIECES or {}) do
                if p == piece then known = true end
            end
            if not known then return bad("there is no piece " .. tostring(piece)) end
            if mode ~= "own" and mode ~= "hidden" then return bad("a piece is own or hidden") end
        end
    end
    local tabs = preset.tabs
    if tabs ~= nil then
        if type(tabs) ~= "table" then return bad("tabs must be a table") end
        for _, field in ipairs({ "hide", "detach" }) do
            if tabs[field] ~= nil then
                local problem = TabKeysProblem(field, tabs[field])
                if problem then return bad(problem) end
            end
        end
        if tabs.keep ~= nil then
            if type(tabs.keep) ~= "table" then return bad("keep must be a list of tab keys") end
            local problem = TabKeysProblem("keep", tabs.keep)
            if problem then return bad(problem) end
        end
        if tabs.look ~= nil and not ValidLook(tabs.look, false) then return bad("tabs.look is not a look") end
        if tabs.looks ~= nil then
            if type(tabs.looks) ~= "table" then return bad("looks must be a table") end
            for key, look in pairs(tabs.looks) do
                if not KnownTab(key) then return bad("looks names an unknown tab " .. tostring(key)) end
                if not ValidLook(look, true) then return bad("looks has a value that is not a look") end
            end
        end
    end
    if preset.settings ~= nil then
        if type(preset.settings) ~= "table" then return bad("settings must be a table") end
        for key, value in pairs(preset.settings) do
            local default = type(key) == "string" and FS.Config and FS.Config.GetDefault(key) or nil
            if default == nil then return bad("the setting " .. tostring(key) .. " has no registered default") end
            if type(value) ~= type(default) or (type(value) == "number" and not Finite(value)) then
                return bad("the setting " .. key .. " must be a " .. type(default))
            end
        end
    end
    if preset.barSeats ~= nil then
        if type(preset.barSeats) ~= "table" then return bad("barSeats must be a table") end
        for n, spec in pairs(preset.barSeats) do
            if type(n) ~= "number" or n ~= math.floor(n) or n < 1 or n > (bars and bars.MAX_BARS or 8) then
                return bad("barSeats names a bar that does not exist")
            end
            local kind, problem = SpecKind(spec)
            if kind ~= "screen" then return bad("bar " .. n .. ": " .. (problem or "a bar seat is a screen rect")) end
        end
    end
    if preset.seats ~= nil then
        if type(preset.seats) ~= "table" then return bad("seats must be a table") end
        for id, spec in pairs(preset.seats) do
            if type(id) ~= "string" or id:sub(1, 1) == "_" then return bad("seats names something that is not a frame") end
            local x, problem = SeatXY(id, spec)
            if x == nil then return bad(problem) end
        end
    end
    return nil
end

-------------------------------------------------------------------------------
-- Writing a layout
-------------------------------------------------------------------------------

local function SetOf(list)
    local set = {}
    for _, key in ipairs(type(list) == "table" and list or {}) do set[key] = true end
    return set
end

local function ApplyTabs(spec)
    local tabs = FS.ClassTabs
    if type(spec) ~= "table" or type(tabs) ~= "table" then return end
    local Config = FS.Config
    local function each(value, fn)
        if value == "all" then
            for _, tab in ipairs(tabs.LIST) do fn(tab) end
        elseif type(value) == "table" then
            for _, key in ipairs(value) do
                if tabs.BY_KEY[key] then fn(tabs.BY_KEY[key]) end
            end
        end
    end
    if spec.look ~= nil then Config.Set("tabs.look", spec.look) end
    local keep = SetOf(spec.keep)
    each(spec.hide, function(tab)
        if tab.canHide and not keep[tab.key] then Config.Set(tab.showKey, false) end
    end)
    each(spec.detach, function(tab) Config.Set(tab.detachKey, true) end)
    for key, look in pairs(type(spec.looks) == "table" and spec.looks or {}) do
        if tabs.BY_KEY[key] then Config.Set(tabs.BY_KEY[key].lookKey, look) end
    end
end

-- A bar's seat from a screen rect: x and y settings in UI units from the screen's top right, the same convention /fsedit's
-- bar handles use (BarLayout.Seats). The bar's size comes from its own settings, so the bar preset has run first.
local function ApplyBarSeats(map)
    local bars = FS.BarLayout
    if type(map) ~= "table" or not bars then return end
    local unit = FS.Layout.Scale()
    local W = bars.ScreenSize()
    for n, spec in pairs(map) do
        local dims = bars.Dims(bars.Bar(n))
        local left, top = ScreenCorner(spec, dims.w / unit, dims.h / unit)
        bars.Set(n, "x", bars.Snap(left * unit + dims.w - W))
        bars.Set(n, "y", bars.Snap(-top * unit))
    end
end

local function Reseat()
    local layout = FS.Layout
    local ok, err = pcall(layout.ReseatAll)
    if not ok then Forward(err) end
    local chat = FS.Chat
    if chat and type(chat.ReassertPrimaryChat) == "function" then
        ok, err = pcall(chat.ReassertPrimaryChat)
        if not ok then Forward(err) end
    end
    local edit = FS.LayoutEdit
    if edit and type(edit.IsEditing) == "function" and edit.IsEditing() and type(edit.RefreshHandles) == "function" then
        ok, err = pcall(edit.RefreshHandles)
        if not ok then Forward(err) end
    end
end

-- EACH LAYOUT KEEPS ITS OWN COPY, per profile. Everything a layout owns (the bar, piece and class tab settings, the look
-- settings any layout names, every seat any layout names) is saved under the layout in use when the player switches away
-- (`layouts.saved[key]`), and comes back exactly when they switch to it again. So a tweak made on Compact stays Compact's, and
-- STUwave comes back as the player left it. A layout never seen before starts from its own table: its named look settings
-- take its values, and every look setting it does not name takes the STUwave copy's value (the player's base look, which no
-- layout's leftovers can reach). Applying the layout already in use starts it over from its table, dropping its tweaks.
-- `layouts.current` is the layout in use; a profile that never applied one is on STUwave.
local SAVED, CURRENT, BASE = "layouts.saved", "layouts.current", "stuwave"
if FS.Config and FS.Config.RegisterDefault then
    FS.Config.RegisterDefault(SAVED, false)
    FS.Config.RegisterDefault(CURRENT, BASE)
end

-- The key of the layout in use on this profile.
function LP.Current()
    local key = FS.Config and FS.Config.Get(CURRENT)
    return LP.Get(key) and key or BASE
end

-- True when the layout `key` has a saved copy on this profile (switching to it brings the player's tweaks back).
function LP.HasSaved(key)
    local saved = FS.Config and FS.Config.Get(SAVED)
    return type(saved) == "table" and type(saved[key]) == "table"
end

local function Saved()
    local held, copy = FS.Config.Get(SAVED), {}
    if type(held) == "table" then
        for key, snap in pairs(held) do
            if type(snap) == "table" then copy[key] = snap end
        end
    end
    return copy
end

-- What the profile holds for everything a layout owns: { s = stored settings, f = seats off their shipped place }.
local function Capture(owned)
    local Config, layout = FS.Config, FS.Layout
    local snap = { s = {}, f = {} }
    for _, key in ipairs(owned.settings) do
        if Config.IsStored(key) then
            local value = Config.Get(key)
            if type(value) ~= "table" then snap.s[key] = value end
        end
    end
    for _, id in ipairs(owned.seats) do
        local entry = layout[id]
        if layout.IsOverridden(id) and type(entry) == "table" then snap.f[id] = { x = entry.x, y = entry.y } end
    end
    return snap
end

local function Run(preset)
    local Config, layout, bars = FS.Config, FS.Layout, FS.BarLayout
    local owned = LP.OwnedKeys()
    local before = SeatPrint(owned.seats)
    local current = LP.Current()
    local saved = Saved()
    local live = Capture(owned)
    if current ~= preset.key then saved[current] = live end
    local back = current ~= preset.key and saved[preset.key] or nil
    -- the player's base look: STUwave's copy, or what is live when STUwave is the one in use
    local base = (current == BASE and live) or saved[BASE] or { s = {}, f = {} }
    for _, id in ipairs(owned.seats) do layout.ClearOverride(id) end
    for _, key in ipairs(owned.settings) do Config.Set(key, nil) end
    local refused
    if back then
        for key, value in pairs(back.s or {}) do Config.Set(key, value) end
        -- a module that follows the bars may have written a key while the copy went in (the hub switch); the copy wins
        for _, key in ipairs(owned.settings) do
            if back.s[key] == nil and Config.IsStored(key) then Config.Set(key, nil) end
        end
        for id, xy in pairs(back.f or {}) do
            if not (type(xy) == "table" and layout.SetOverride(id, xy.x, xy.y)) then refused = id end
        end
    else
        for _, key in ipairs(owned.look) do
            if base.s[key] ~= nil then Config.Set(key, base.s[key]) end
        end
        if bars then
            bars.ApplyPreset(preset.bars or "hub")
            if preset.hub ~= nil then Config.Set("actionbars.hub", preset.hub) end
            for piece, mode in pairs(preset.pieces or {}) do bars.SetPiece(piece, mode) end
        end
        ApplyTabs(preset.tabs)
        for key, value in pairs(preset.settings or {}) do Config.Set(key, value) end
        ApplyBarSeats(preset.barSeats)
        for id, spec in pairs(preset.seats or {}) do
            local x, y = SeatXY(id, spec)
            if not (x and layout.SetOverride(id, x, y)) then refused = id end
        end
    end
    saved[preset.key] = nil   -- the live profile is this layout's copy now; it is saved again when the player switches away
    Config.Set(SAVED, next(saved) and saved or nil)
    Config.Set(CURRENT, preset.key)
    if SeatPrint(owned.seats) ~= before then Reseat() end
    if refused then error("layout " .. preset.key .. ": could not save the seat of " .. tostring(refused), 0) end
end

local events = CreateFrame("Frame")

local function Finish(preset)
    applying = true
    local ok, err = pcall(Run, preset)
    applying = false
    if pending then
        pending = nil
        events:UnregisterEvent("PLAYER_REGEN_ENABLED")
    end
    if not ok then
        Forward(err)
        Notify()
        return false, "the layout could not be applied; the error is in the error log"
    end
    Say(preset.label .. " layout applied.")
    Notify()
    return true
end

-------------------------------------------------------------------------------
-- Applying, and waiting for combat
-------------------------------------------------------------------------------

-- Applies the layout `key`. Returns true; "queued" while combat holds it back; or false and a reason.
function LP.Apply(key)
    local preset = LP.Get(key)
    if not preset then return false, "there is no layout called " .. tostring(key) end
    local problem = LP.Validate(preset)
    if problem then return false, problem end
    local Config = FS.Config
    if not Config or Config.IsReadOnly() then return false, "settings are read-only this session" end
    if applying then return false, "a layout is being applied" end
    if InCombatLockdown() then
        pending = preset.key
        events:RegisterEvent("PLAYER_REGEN_ENABLED")
        Say(preset.label .. " layout applies when combat ends.")
        Notify()
        return "queued"
    end
    return Finish(preset)
end

-- The key of the layout waiting for combat to end, or nil.
function LP.Pending()
    return pending
end

-- Drops a waiting layout.
function LP.Cancel()
    if not pending then return end
    pending = nil
    events:UnregisterEvent("PLAYER_REGEN_ENABLED")
    Notify()
end

-- fn() runs after a layout applied, queued or was dropped (the page repaints from it).
function LP.OnChanged(fn)
    if type(fn) == "function" then listeners[#listeners + 1] = fn end
end

events:SetScript("OnEvent", function(_, event)
    if event ~= "PLAYER_REGEN_ENABLED" or not pending or InCombatLockdown() then return end
    local preset = LP.Get(pending)
    if not preset then
        LP.Cancel()
        return
    end
    Finish(preset)
end)

-- The layout was meant for the profile that was in use when it was asked for.
if FS.Config and FS.Config.OnProfileChange then
    FS.Config.OnProfileChange(function() LP.Cancel() end)
end
