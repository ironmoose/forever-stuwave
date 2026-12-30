-- Forever STUwave: Frame cast bar
-- Option group 06 Cast bar of the unit frames (target, focus, boss). Today's bar is the 4 px amber line FrameExtras.lua draws
-- under a frame that has "Cast bar on the frame" on. This file adds how that bar attaches and looks:
--   Attach   Line (today, under the frame), Name row (the spell name takes over the name row and the frame turns amber while
--            it casts) or Free (a bigger block above the frame that can be moved in the layout editor)
--   Look     Flat (today), Chevron (the real chevron cast bar engine, Core/ChevronCastBar.lua, while the cast times are
--            readable; the chevron tile run from the duration object while they are hidden), LED segments or Slant cells
--   Height   the line's thickness, and the free block's height
--   Spell icon, Timer, and grey for a cast that cannot be interrupted.
-- At the defaults this file draws nothing and today's line stays untouched (pixel identical). As soon as any of these is set
-- the line is hidden by alpha and this file's own bar draws instead.
--
-- Secret value limits. Another unit's cast numbers may be secret (UnitCastingInfo is SecretWhenUnitSpellCastRestricted), so the fill
-- never touches them: UnitCastingDuration / UnitChannelDuration hand back a duration object that goes straight to
-- StatusBar:SetTimerDuration. The spell name and the not interruptible flag may be secret: the name goes only to SetText and
-- SetFormattedText, the flag only to SetAlphaFromBoolean. The timer text asks the duration object for its numbers and hands
-- them to SetFormattedText. Without those APIs the bar shows full with the name (the line's own fallback). UNVERIFIED in
-- game: see debug/lanes-2026-11-26/uf-b.md.

local _, FS = ...

local Style = FS.FrameStyle
if not Style then return end
local Extras = FS.FrameExtras
local Config = FS.Config
local IsSecret = FS.IsSecret or function() return false end

local Cast = {}
FS.FrameCast = Cast

Cast.FRAMES = { "target", "focus", "boss" }
Cast.ATTACH = { { "line", "Line" }, { "name", "Name row" }, { "free", "Free" } }
Cast.LOOKS = { { "flat", "Flat" }, { "chevron", "Chevron" }, { "led", "LED segments" }, { "slant", "Slant cells" } }
Cast.NOINT = { { "same", "Same colour" }, { "grey", "Grey" } }

local AMBER = { 1, 0.7137, 0.2824 }
-- The ground of the cast block (#0a0416 at .85): the bar track token's rgb for a picked theme (bound, written in place at the swap).
local BACK = (type(FS.Theme) == "table" and type(FS.Theme.bound) == "table" and type(FS.Theme.Bind) == "function")
    and FS.Theme.Bind({ 0.039, 0.016, 0.086 }, "COLOR_BAR_TRACK") or { 0.039, 0.016, 0.086 }
local GREY = { 0.62, 0.62, 0.66 }
local LINE_TODAY = 4

local function Is(list, value)
    for _, item in ipairs(list) do if item[1] == value then return true end end
    return false
end

-------------------------------------------------------------------------------
-- Defaults and reading
-------------------------------------------------------------------------------

local DEFAULTS = { castAttach = "line", castLook = "flat", castLineH = LINE_TODAY, castH = 18, castIcon = false,
    castTimer = false, castNoInt = "same" }

for _, frame in ipairs(Cast.FRAMES) do
    for suffix, value in pairs(DEFAULTS) do
        Config.RegisterDefault(Style.Key(frame, suffix), value)
        local set = Style.DEFAULTS and Style.DEFAULTS[frame]
        if set then set[suffix] = value end
    end
end
for _, frame in ipairs({ "target", "focus", "boss" }) do
    Config.RegisterDefault("ufcast." .. frame .. ".x", 0)
    Config.RegisterDefault("ufcast." .. frame .. ".y", 0)
end

local function Num(key, suffix, lo, hi)
    local v = Style.Get(key, suffix)
    if type(v) ~= "number" or IsSecret(v) then v = DEFAULTS[suffix] end
    return math.max(lo, math.min(hi, math.floor(v + 0.5)))
end

-- The cast settings of a frame key, read as plain values.
function Cast.Read(key)
    local attach, look, noInt = Style.Get(key, "castAttach"), Style.Get(key, "castLook"), Style.Get(key, "castNoInt")
    if not Is(Cast.ATTACH, attach) then attach = "line" end
    if not Is(Cast.LOOKS, look) then look = "flat" end
    if not Is(Cast.NOINT, noInt) then noInt = "same" end
    return {
        on = Style.Get(key, "cast") == true,
        attach = attach, look = look, noInt = noInt,
        lineH = Num(key, "castLineH", 2, 12), height = Num(key, "castH", 12, 40),
        icon = Style.Get(key, "castIcon") == true, timer = Style.Get(key, "castTimer") == true,
    }
end

-- True when this file draws the bar (any setting off today's line); false leaves FrameExtras' line alone.
function Cast.Custom(key)
    local c = Cast.Read(key)
    return c.on and (c.attach ~= "line" or c.look ~= "flat" or c.icon or c.timer or c.noInt ~= "same" or c.lineH ~= LINE_TODAY)
end

-- Where the free block sits when it has not been moved: above the frame, as wide as the frame.
function Cast.FreeSeat(key)
    return Config.IsStored("ufcast." .. tostring(key) .. ".x") or Config.IsStored("ufcast." .. tostring(key) .. ".y")
end

-------------------------------------------------------------------------------
-- The widget (built on first use, on the frame's plain visual child)
-------------------------------------------------------------------------------

local FONT = FS.Theme and FS.Theme.FONT_ORBITRON or "Fonts\\FRIZQT__.TTF"

local function NewText(parent, size)
    local fs = parent:CreateFontString(nil, "OVERLAY")
    if not pcall(fs.SetFont, fs, FONT, size, "") then pcall(fs.SetFont, fs, "Fonts\\FRIZQT__.TTF", size, "") end
    return fs
end

local function Build(f)
    local w = {}
    local root = CreateFrame("Frame", nil, f.visual)
    root:SetFrameLevel((f.visual:GetFrameLevel() or 1) + 4)
    w.root = root
    w.bar = CreateFrame("StatusBar", nil, root)
    w.bar:SetStatusBarTexture(FS.Theme and FS.Theme.FLAT_TEXTURE or "Interface\\Buttons\\WHITE8X8")
    w.bar:SetStatusBarColor(AMBER[1], AMBER[2], AMBER[3], 1)
    w.bar:SetMinMaxValues(0, 1)
    w.bar:SetValue(0)
    w.back = root:CreateTexture(nil, "BACKGROUND")
    w.back:SetColorTexture(BACK[1], BACK[2], BACK[3], 0.85)
    w.icon = root:CreateTexture(nil, "ARTWORK")
    w.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
    w.grey = root:CreateTexture(nil, "OVERLAY")
    w.grey:SetColorTexture(GREY[1], GREY[2], GREY[3], 0.85)
    w.grey:SetAlpha(0)
    w.name = NewText(root, 9)
    w.timer = NewText(root, 9)
    w.wash = root:CreateTexture(nil, "BACKGROUND", nil, -1)
    w.wash:SetColorTexture(AMBER[1], AMBER[2], AMBER[3], 0.14)
    w.wash:SetAllPoints(f.visual)
    w.wash:Hide()
    root:Hide()
    f.fsCast = w
    return w
end

-- The chevron engine's run, built on first use over the bar. nil when the engine is missing or refuses to build.
local function EnsureRun(w)
    if w.run ~= nil then return w.run or nil end
    w.run = false
    local E = FS.ChevronCastBar
    if E and E.Create then
        local ok, run = pcall(E.Create, w.root, {
            points = { { "TOPLEFT", w.bar, "TOPLEFT", 0, 0 }, { "BOTTOMRIGHT", w.bar, "BOTTOMRIGHT", 0, 0 } }, seedSalt = 11,
        })
        if ok and run then
            w.run = run
            if run.frame and run.frame.SetFrameLevel then run.frame:SetFrameLevel((w.bar:GetFrameLevel() or 1) + 2) end
        end
    end
    return w.run or nil
end

local function StopRun(w)
    if w.run then pcall(w.run.Stop, w.run) end
    if w.bar then w.bar:SetAlpha(1) end
end

local function SetLook(w, look)
    if w.look == look then return end
    w.look = look
    local tex = w.bar:GetStatusBarTexture()
    if not tex then return end
    local tiles = FS.FrameHelpers and FS.FrameHelpers.BAR_LOOK_TILES
    local tile = tiles and tiles[look]
    if tile then
        tex:SetTexture(tile, "REPEAT", "CLAMP")
    else
        tex:SetTexture(FS.Theme and FS.Theme.FLAT_TEXTURE or "Interface\\Buttons\\WHITE8X8", "CLAMP", "CLAMP")
    end
    if tex.SetHorizTile then tex:SetHorizTile(tile ~= nil) end
end

-- Seats the pieces for the attach mode: returns nothing, only places regions. Plain geometry from the settings.
local function Seat(f, w, c, key)
    local root, bar = w.root, w.bar
    SetLook(w, c.look)
    root:ClearAllPoints(); bar:ClearAllPoints(); w.icon:ClearAllPoints(); w.grey:ClearAllPoints(); w.back:ClearAllPoints()
    w.name:ClearAllPoints(); w.timer:ClearAllPoints()
    local visual = f.visual
    if c.attach == "name" then
        root:SetAllPoints(visual)
        bar:Hide(); w.back:Hide(); w.icon:Hide()
        w.grey:SetAllPoints(visual)
        local row = f.name
        w.name:SetPoint("LEFT", row, "LEFT", 0, 0)
        w.name:SetPoint("RIGHT", row, "RIGHT", 0, 0)
        w.name:SetJustifyH("LEFT")
        w.timer:Hide()
        return
    end
    bar:Show(); w.back:Show()
    local barH = c.attach == "free" and c.height or c.lineH
    local iconSize = c.attach == "free" and c.height + 4 or 12
    if c.attach == "free" then
        local x, y = Config.Get("ufcast." .. key .. ".x"), Config.Get("ufcast." .. key .. ".y")
        local moved = Cast.FreeSeat(key)
        root:SetHeight(math.max(barH, iconSize))
        if moved then
            root:SetWidth(Style.Number(key, "w"))
            -- boss blocks stack down from the handle, one block and a gap apart, in boss order
            local at = 0
            if key == "boss" then
                for i, other in ipairs(FS.boss or {}) do if other == f then at = i - 1 end end
            end
            root:SetPoint("TOPRIGHT", UIParent, "TOPRIGHT", x, y - at * (math.max(barH, iconSize) + 4))
        else
            root:SetPoint("BOTTOMLEFT", visual, "TOPLEFT", 0, 6)
            root:SetPoint("BOTTOMRIGHT", visual, "TOPRIGHT", 0, 6)
        end
        w.icon:SetSize(iconSize, iconSize)
        w.icon:SetPoint("LEFT", root, "LEFT", 0, 0)
        bar:SetPoint("LEFT", root, "LEFT", c.icon and iconSize + 4 or 0, 0)
        bar:SetPoint("RIGHT", root, "RIGHT", 0, 0)
        bar:SetHeight(barH)
        w.name:SetPoint("LEFT", bar, "LEFT", 4, 0)
        w.name:SetJustifyH("LEFT")
        w.timer:SetPoint("RIGHT", bar, "RIGHT", -4, 0)
    else
        root:SetPoint("TOPLEFT", visual, "BOTTOMLEFT", 6, -3)
        root:SetPoint("TOPRIGHT", visual, "BOTTOMRIGHT", -6, -3)
        root:SetHeight(barH)
        bar:SetAllPoints(root)
        w.icon:SetSize(12, 12)
        w.icon:SetPoint("TOPLEFT", bar, "BOTTOMLEFT", 0, -1)
        w.name:SetPoint("TOPLEFT", bar, "BOTTOMLEFT", c.icon and 15 or 0, -1)
        w.name:SetJustifyH("LEFT")
        w.timer:SetPoint("TOPRIGHT", bar, "BOTTOMRIGHT", 0, -1)
    end
    w.back:SetAllPoints(bar)
    w.grey:SetAllPoints(bar)
    if c.look == "chevron" and EnsureRun(w) then
        local width = Style.Number(key, "w") - (c.attach == "free" and (c.icon and iconSize + 4 or 0) or 12)
        if w.runW ~= width or w.runH ~= barH then
            w.runW, w.runH = width, barH
            pcall(w.run.Layout, w.run, width, barH)
        end
    end
    w.icon:SetShown(c.icon)
    w.timer:SetShown(c.timer)
end

-------------------------------------------------------------------------------
-- What the unit is casting right now (secret safe)
-------------------------------------------------------------------------------

local function TimerEnums()
    local e = _G.Enum
    if type(e) ~= "table" then return nil, nil, nil end
    local dirs, interps = e.StatusBarTimerDirection, e.StatusBarInterpolation
    return type(dirs) == "table" and dirs.ElapsedTime or nil, type(dirs) == "table" and dirs.RemainingTime or nil,
        type(interps) == "table" and interps.Immediate or nil
end

-- name, texture, notInterruptible, durationObject, channel, plainStart, plainEnd. A name of nil means nothing is cast.
local function Read(unit)
    local channel = false
    -- UnitCastingInfo: name, displayName, texture, startMs, endMs, isTradeskill, castID, notInterruptible
    local ok, name, _, tex, startMs, endMs, _, _, notInt = pcall(UnitCastingInfo, unit)
    if not (ok and name) then
        -- UnitChannelInfo: name, displayName, texture, startMs, endMs, isTradeskill, notInterruptible
        local ok2, cname, _, ctex, cstart, cend, _, cni = pcall(UnitChannelInfo, unit)
        if not (ok2 and cname) then return nil end
        name, tex, startMs, endMs, notInt, channel = cname, ctex, cstart, cend, cni, true
    end
    local dur
    local getter = channel and _G.UnitChannelDuration or _G.UnitCastingDuration
    if type(getter) == "function" then
        local okd, d = pcall(getter, unit)
        if okd and d ~= nil then dur = d end
    end
    return name, tex, notInt, dur, channel, startMs, endMs
end
Cast.Read_ = Read

local function ShowGrey(w, c, notInt)
    local grey = w.grey
    if c.noInt ~= "grey" then grey:SetAlpha(0); return end
    if IsSecret(notInt) then
        if type(grey.SetAlphaFromBoolean) == "function" then
            pcall(grey.SetAlphaFromBoolean, grey, notInt, 0.85, 0)
        else
            grey:SetAlpha(0)
        end
    else
        grey:SetAlpha(notInt == true and 0.85 or 0)
    end
end

local function Stop(f, w)
    w.active = false
    w.root:Hide()
    w.wash:Hide()
    w.root:SetScript("OnUpdate", nil)
    StopRun(w)
    if f.name then f.name:SetAlpha(1) end
end

-- Draws the current cast of the frame's unit on the widget.
function Cast.Refresh(f)
    local key = f.styleKey
    local w = f.fsCast
    local custom = key and Cast.Custom(key)
    local x = f.extras
    if x and x.cast then x.cast:SetAlpha(custom and 0 or 1) end   -- today's line gives way (alpha only: its own code shows and hides it)
    if not custom then
        if w then Stop(f, w) end
        return
    end
    w = w or Build(f)
    local c = Cast.Read(key)
    Seat(f, w, c, key)
    local unit = f.unit
    if not unit or not UnitExists(unit) then Stop(f, w); return end
    local name, tex, notInt, dur, channel, startMs, endMs = Read(unit)
    if not name then Stop(f, w); return end

    w.active = true
    w.root:Show()
    ShowGrey(w, c, notInt)
    if c.icon and c.attach ~= "name" then pcall(w.icon.SetTexture, w.icon, tex) end

    if c.attach == "name" then
        StopRun(w)
        w.wash:Show()
        f.name:SetAlpha(0)
        w.name:SetTextColor(AMBER[1], AMBER[2], AMBER[3], 1)
    else
        w.wash:Hide()
        w.name:SetTextColor(1, 1, 1, 1)
        -- the fill: the engine runs it from the duration object; plain times are the fallback, and a full bar the last one
        local elapsed, remaining, interp = TimerEnums()
        local filled = false
        -- Chevron look with readable times: the real chevron bar runs the cast and stands in for the fill.
        local plainTimes = type(startMs) == "number" and type(endMs) == "number" and not IsSecret(startMs)
            and not IsSecret(endMs) and endMs > startMs
        local run = c.look == "chevron" and plainTimes and EnsureRun(w) or nil
        if run then
            local okRun
            if run.IsBusy and run:IsBusy() and run.channel == channel and run.UpdateTimes then
                okRun = pcall(run.UpdateTimes, run, startMs / 1000, endMs / 1000)
            else
                okRun = pcall(run.StartCast, run, startMs / 1000, endMs / 1000, channel)
            end
            if okRun then
                w.bar:SetAlpha(0)
                filled = true
                w.plain = false
                w.engineRun = true
            end
        end
        if not filled then StopRun(w); w.engineRun = false end
        if filled then
            -- nothing more to fill
        elseif dur ~= nil and type(w.bar.SetTimerDuration) == "function" and interp ~= nil then
            local direction = channel and remaining or elapsed
            if direction ~= nil then filled = pcall(w.bar.SetTimerDuration, w.bar, dur, interp, direction) end
        end
        if not filled then
            if type(startMs) == "number" and type(endMs) == "number" and not IsSecret(startMs) and not IsSecret(endMs)
                and endMs > startMs then
                w.bar:SetMinMaxValues(startMs, endMs)
                w.bar:SetValue(GetTime() * 1000)
                w.plain = true
            else
                w.bar:SetMinMaxValues(0, 1); w.bar:SetValue(1)
                w.plain = false
            end
        else
            w.plain = false
        end
    end

    local label = c.attach == "name"
    w.dur, w.channel, w.nameValue = dur, channel, name
    if not label then w.name:SetText(name) end
    w.showTimer = c.timer
    w.nameMode = label
    local function Tick()
        if w.plain then pcall(w.bar.SetValue, w.bar, GetTime() * 1000) end
        if not w.showTimer then
            if label then w.name:SetText(w.nameValue) end
            return
        end
        local d = w.dur
        if d ~= nil and type(d.GetRemainingDuration) == "function" then
            local okr, rem = pcall(d.GetRemainingDuration, d)
            if okr then
                if label then
                    pcall(w.name.SetFormattedText, w.name, "%s  %.1f", w.nameValue, rem)
                else
                    local okt, total = pcall(d.GetTotalDuration, d)
                    if okt and c.attach == "free" then
                        pcall(w.timer.SetFormattedText, w.timer, "%.1f / %.1f", rem, total)
                    else
                        pcall(w.timer.SetFormattedText, w.timer, "%.1f", rem)
                    end
                end
                return
            end
        end
        if label then w.name:SetText(w.nameValue) else w.timer:SetText("") end
    end
    Tick()
    w.since = 0
    if w.showTimer or w.plain then
        w.root:SetScript("OnUpdate", function(_, elapsedTime)
            w.since = w.since + elapsedTime
            if w.since < 0.05 then return end
            w.since = 0
            Tick()
        end)
    else
        w.root:SetScript("OnUpdate", nil)
    end
end

-- A still sample for the Style tab's preview frame.
function Cast.Preview(f)
    local key = f.styleKey
    local w = f.fsCast
    local custom = key and Cast.Custom(key)
    local x = f.extras
    if x and x.cast then x.cast:SetAlpha(custom and 0 or 1) end
    if not custom then
        if w then Stop(f, w) end
        return
    end
    w = w or Build(f)
    local c = Cast.Read(key)
    Seat(f, w, c, key)
    w.root:Show()
    w.root:SetScript("OnUpdate", nil)
    StopRun(w)
    ShowGrey(w, c, false)
    w.plain = false
    w.bar:SetMinMaxValues(0, 1); w.bar:SetValue(0.6)
    if c.icon and c.attach ~= "name" then w.icon:SetTexture("Interface\\Icons\\Spell_Nature_Lightning") end
    if c.attach == "name" then
        w.wash:Show()
        w.name:SetTextColor(AMBER[1], AMBER[2], AMBER[3], 1)
        w.name:SetText(c.timer and "Lightning Bolt  1.1" or "Lightning Bolt")
        if f.name then f.name:SetAlpha(0) end
    else
        w.wash:Hide()
        w.name:SetTextColor(1, 1, 1, 1)
        w.name:SetText("Lightning Bolt")
        w.timer:SetText(c.attach == "free" and "1.1 / 1.5" or "1.1")
        if f.name then f.name:SetAlpha(1) end
    end
end

-------------------------------------------------------------------------------
-- Hooks: the frame's own extras update and the cast events
-------------------------------------------------------------------------------

if Extras then
    local update, preview = Extras.Update, Extras.Preview
    if update then
        Extras.Update = function(f)
            update(f)
            if f.styleKey and not f.preview then pcall(Cast.Refresh, f) end
        end
    end
    if preview then
        Extras.Preview = function(f)
            preview(f)
            pcall(Cast.Preview, f)
        end
    end
end

local EVENTS = {
    "UNIT_SPELLCAST_START", "UNIT_SPELLCAST_STOP", "UNIT_SPELLCAST_FAILED", "UNIT_SPELLCAST_INTERRUPTED",
    "UNIT_SPELLCAST_DELAYED", "UNIT_SPELLCAST_CHANNEL_START", "UNIT_SPELLCAST_CHANNEL_STOP", "UNIT_SPELLCAST_CHANNEL_UPDATE",
    "UNIT_SPELLCAST_INTERRUPTIBLE", "UNIT_SPELLCAST_NOT_INTERRUPTIBLE",
}

local function Frames()
    local out = {}
    for _, key in ipairs(Cast.FRAMES) do
        if key == "boss" then
            for _, f in ipairs(FS.boss or {}) do out[#out + 1] = f end
        elseif FS[key] then
            out[#out + 1] = FS[key]
        end
    end
    return out
end

local function RefreshAll()
    for _, f in ipairs(Frames()) do pcall(Cast.Refresh, f) end
end
Cast.RefreshAll = RefreshAll

local started = false
function Cast.Start()
    if started then return end
    started = true
    for _, f in ipairs(Frames()) do
        local ev = CreateFrame("Frame")
        for _, e in ipairs(EVENTS) do pcall(ev.RegisterUnitEvent, ev, e, f.unit) end
        ev:SetScript("OnEvent", function() pcall(Cast.Refresh, f) end)
        f.fsCastEvents = ev
    end
    local gen = CreateFrame("Frame")
    for _, e in ipairs({ "PLAYER_TARGET_CHANGED", "PLAYER_FOCUS_CHANGED", "INSTANCE_ENCOUNTER_ENGAGE_UNIT" }) do
        pcall(gen.RegisterEvent, gen, e)
    end
    gen:SetScript("OnEvent", RefreshAll)
    for _, key in ipairs(Cast.FRAMES) do
        Style.OnChange(key, function(suffix)
            if type(suffix) == "string" and (suffix:match("^cast") or suffix == "w" or suffix == "hpH" or suffix == "mpH") then
                RefreshAll()
            end
        end)
    end
    RefreshAll()
end

-- Layout editor: the free block of the target, focus and boss frames moves like any other piece (one handle for the boss stack).
local function Provider(key)
    local P = {}
    local function Widget() local f = key == "boss" and FS.boss and FS.boss[1] or FS[key]; return f and f.fsCast end
    function P.Ready()
        local w = Widget()
        local c = Cast.Read(key)
        return w ~= nil and c.on and c.attach == "free"
    end
    function P.Rect()
        local w = Widget()
        if not w then return nil end
        local left, top, width, height = w.root:GetLeft(), w.root:GetTop(), w.root:GetWidth(), w.root:GetHeight()
        if not (left and top) then return nil end
        return left, top, width, height
    end
    function P.Offsets()
        local w = Widget()
        if not (w and w.root:GetRight()) then return nil end
        return w.root:GetRight() - UIParent:GetRight(), w.root:GetTop() - UIParent:GetTop()
    end
    function P.Move(x, y)
        if InCombatLockdown() then return false, "combat" end
        Config.Set("ufcast." .. key .. ".x", x)
        Config.Set("ufcast." .. key .. ".y", y)
        RefreshAll()
        return true
    end
    function P.Reset()
        if InCombatLockdown() then return false, "combat" end
        Config.Set("ufcast." .. key .. ".x", nil)
        Config.Set("ufcast." .. key .. ".y", nil)
        RefreshAll()
        return true
    end
    return P
end
-- Core/LayoutEdit.lua loads after the modules, so the pieces register at login when it was not there yet.
local registered = false
local function RegisterPieces()
    local LE = FS.LayoutEdit
    if registered or not (LE and LE.RegisterPiece) then return end
    registered = true
    for _, key in ipairs({ "target", "focus", "boss" }) do
        LE.RegisterPiece({ id = "ufcast." .. key, label = (key == "boss" and "Boss" or key == "target" and "Target" or "Focus") .. " cast bar",
            provider = Provider(key), page = "unit", tab = "bars" })
    end
end
Cast.RegisterPieces = RegisterPieces
RegisterPieces()
if not registered then
    local login = CreateFrame("Frame")
    login:RegisterEvent("PLAYER_LOGIN")
    login:SetScript("OnEvent", function(self) self:UnregisterAllEvents(); RegisterPieces() end)
end

if FS.ModuleSwitch then
    FS.ModuleSwitch.WhenOn("m.uf", function() Cast.Start() end)
else
    Cast.Start()
end
