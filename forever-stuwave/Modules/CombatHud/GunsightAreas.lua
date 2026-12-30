-- Forever STUwave: Gunsight target side areas (the dot piece) and the module registry that fills them.
--
-- Two host frames, upper and lower, hang off the dot piece frame at the areaU and areaL rects.
-- Modules register under "debuffsH", "debuffsV", "class", "classSoon" or "cooldowns" (the class module is chosen by class token)
-- and are built on first use. "classSoon" is the fallback for "class": the area shows it when the player's class has
-- no class module, so a class that later registers one stops showing it with no further change. A Target Debuffs
-- host follows FS.TargetTakesDots. VISIBILITY RULE: everything in these areas sits on the target side, so with no target
-- it is hidden like the target box and cast bar. A class module (and the coming soon plate) follows FS.HasTarget: the
-- host hides, and the module's onHide / onShow fire on that edge so it stops and restarts its events and OnUpdate (a
-- hidden host alone would leave them running). FS.HasTarget reads a secret or unreadable answer as "has one". A Target
-- Debuffs host hides on FS.TargetTakesDots with no hook, so the Hud ledger keeps running. A module that needs more
-- (a combo module also wants a hostile target) gates itself inside its own frame. No module is exempt; there is no
-- showWithoutTarget opt-in because no module has recorded approval to show with no target.
--
-- BACKING PLATE. Every area host carries one dark panel behind whatever it holds, so a class module reads on bright
-- ground. It wears the party frame boxes' look (PartyFrames BuildRowBox): COLOR_BG fill cut at the box's chamfer 6
-- (Theme.AddRoundedFill), and the cyan COLOR_POWER ring with its 0.5 glow (Theme.SkinButton). The fill, ring and glow
-- are textures of the plate frame itself, no child frame, so the ring and glow draw below every module frame too. It is
-- the host's own child at the host's frame level, below every module frame, sized to the area rect plus PLATE_PAD
-- image px on each side, and shown only while a real "class" module or "cooldowns" (not the coming soon plate, which has its own
-- look, and not Target Debuffs) is the occupant, so it hides with the host (no target, the dot piece off). Its
-- opacity is the Config setting SETTINGS.background (0 to 100 percent, 0 hides it): the plate frame's alpha, applied
-- live from Config.OnChange, so a change or a profile switch needs no reload and nothing here is protected.
-- Two more switches, SETTINGS.bg (the dark fill) and SETTINGS.border (the cyan ring and its glow), each default on, hide just
-- that part (the fill's textures and the ring and glow regions are plain regions of the plate, kept at build); with both off
-- the plate hides like opacity 0. The alert scale SETTINGS.alertScale (50 to 200 percent) is not drawn here: the pop up class
-- alerts (Warrior power-ups, Clearcasting) read it through Areas.AlertScale().
--
-- SAMPLE (Areas.Preview, for the config window). Pointing at the Upper or Lower area row in /fsconfig shows what the area holds:
-- the caller first turns the sample target on (FS.SetTargetPreview(true), which makes every gate here read "has a target", so
-- the host comes up), then Areas.Preview.Show(area). A module that registered a `preview = { show(area), hide() }` in its spec
-- (Target Debuffs: a made up list through its own drawing) is asked to show a sample in its area; a module with none (the class
-- modules, the coming soon plate) just draws what it draws, and the host being up is the preview. Never in a fight; it ends
-- with Preview.Hide, the sample target going off (combat starts through the gate) or the occupant changing. Nothing of the real
-- target, its data or any setting is touched.

local _, FS = ...

local Gunsight = FS.Gunsight
if not (Gunsight and Gunsight.G and Gunsight.RegisterPiece and Gunsight.GetArea and Gunsight.OnReady) then return end

FS.GunsightAreas = FS.GunsightAreas or {}
local Areas = FS.GunsightAreas

local G = Gunsight.G
local ui, Point = Gunsight.ui, Gunsight.Point

local PREFIX = "|cffff4488Forever STUwave|r: gunsight areas: "
local PLATE_PAD = 3        -- image px the backing plate reaches past the area rect on its outer sides
local PLATE_INNER_PAD = 1  -- on the side facing the other area: the areas are 4 apart, so two plates keep a 2 px gap, never overlap
local PLATE_CHAMFER = 6    -- the party frame box's BOX_CHAMFER: the fill's cut and the ring's
local PLATE_GLOW_ALPHA = 0.5   -- the party frame box's BOX_GLOW_ALPHA
local SETTINGS = {
    background = { key = "gunsight.classModule.background", default = 80, min = 0, max = 100, step = 5 },
    bg = { key = "gunsight.classModule.bg", default = true },
    border = { key = "gunsight.classModule.border", default = true },
    alertScale = { key = "gunsight.classModule.alertScale", default = 100, min = 50, max = 200, step = 5 },
}
Areas.SETTINGS = SETTINGS
Areas.PLATE_PAD = PLATE_PAD
Areas.PLATE_INNER_PAD = PLATE_INNER_PAD
Areas.ALERT_SCALE_KEY = SETTINGS.alertScale.key
if FS.Config and FS.Config.RegisterDefault then
    for _, def in pairs(SETTINGS) do FS.Config.RegisterDefault(def.key, def.default) end
end
local MODULE_IDS = { debuffsH = true, debuffsV = true, class = true, classSoon = true, cooldowns = true }
local GATED = { debuffsH = true, debuffsV = true }     -- hidden while FS.TargetTakesDots() is false
local NEEDS_TARGET = { class = true, classSoon = true, cooldowns = true }  -- hidden while FS.HasTarget() is false; onShow / onHide fire on the edge
local PLATED = { class = true, cooldowns = true }      -- the occupants that sit on the backing plate
local AREA_NAMES = { "upper", "lower" }

local records = {}        -- id -> record, for debuffsH, debuffsV, classSoon and cooldowns
local classRecords = {}   -- one record per class spec
local hosts = {}          -- area -> host frame (nil until built)
local rects = {}          -- area -> { x, y, w, h } in image px, one table reused for every seat call
local hostOn = {}         -- area -> whether the host is shown
local plates = {}         -- area -> the backing plate frame (nil until built, or without the Theme box helpers)
local plateOn = {}        -- area -> whether the plate is shown
local plateFills = {}     -- area -> the fill's textures (the regions Theme.AddRoundedFill made on the plate)
local plateRings = {}     -- area -> the ring and the glow (the regions Theme.SkinButton made on the plate)
local fillOn, ringOn = {}, {}   -- area -> whether that part is shown
local occupant = {}       -- area -> the record shown there
local previewOn = {}      -- area -> true while the config window is showing a sample there
local previewActive      -- true while any area has a sample asked for or a module's sample is up (so a health event costs nothing)
local changedCallbacks = {}
local pieceFrame, built, lastSnapshot, classToken

local function LogOnce(key, msg)
    if FS.LogDegradeOnce then pcall(FS.LogDegradeOnce, "gunsight_areas_" .. key, PREFIX .. tostring(msg)) end
end

local function Safe(key, fn, ...)
    local ok, err = pcall(fn, ...)
    if not ok then LogOnce(key, key .. " failed: " .. tostring(err)) end
    return ok
end

local function ClassToken()
    if classToken then return classToken end
    if type(UnitClass) ~= "function" then return nil end
    local ok, _, token = pcall(UnitClass, "player")
    if ok and not (FS.IsSecret and FS.IsSecret(token)) and type(token) == "string" and token ~= "" then
        classToken = token
    end
    return classToken
end

local function HasClass(record, token)
    for _, c in ipairs(record.classes) do
        if c == token then return true end
    end
    return false
end

-- The record that answers for a module id: the registered one, or for "class" the spec listing the player's class.
local function RecordFor(id)
    if id == "class" then
        local token = ClassToken()
        if not token then return nil end
        for _, record in ipairs(classRecords) do
            if HasClass(record, token) then return record end
        end
        return nil
    end
    return records[id]
end

-- The record an area set to this module id draws: RecordFor, or for "class" with a readable class token that no
-- class spec lists, the classSoon fallback. AreaOf deliberately skips the fallback (it answers "is a real module shown").
local function RecordToShow(id)
    local record = RecordFor(id)
    if record or id ~= "class" or not ClassToken() then return record end
    return records.classSoon
end

local function AllRecords()
    local list = {}
    for _, record in pairs(records) do list[#list + 1] = record end
    for _, record in ipairs(classRecords) do list[#list + 1] = record end
    return list
end

local function TakesTarget()
    if type(FS.TargetTakesDots) ~= "function" then return true end
    local ok, want = pcall(FS.TargetTakesDots)
    return not ok or want ~= false
end

-- FS.HasTarget reads a secret or unreadable UnitExists as "has one", so a guess never hides the plate.
local function HasTarget()
    if type(FS.HasTarget) ~= "function" then return true end
    local ok, has = pcall(FS.GateTarget or FS.HasTarget)
    return not ok or has ~= false
end

local function SeatHost(area)
    local rect = rects[area]
    Point(hosts[area], "TOPLEFT", rect.x, rect.y)
    hosts[area]:SetSize(ui(rect.w), ui(rect.h))
    local plate = plates[area]
    if plate then
        local top = area == "lower" and PLATE_INNER_PAD or PLATE_PAD
        local bottom = area == "upper" and PLATE_INNER_PAD or PLATE_PAD
        Point(plate, "TOPLEFT", rect.x - PLATE_PAD, rect.y - top)
        plate:SetSize(ui(rect.w + 2 * PLATE_PAD), ui(rect.h + top + bottom))
    end
end

-- The setting as a fraction of 1: a number clamped into its range, anything else (a string, NaN) the default.
local function PlateOpacity()
    local def = SETTINGS.background
    local v = FS.Config and FS.Config.Get and FS.Config.Get(def.key)
    if type(v) ~= "number" or v ~= v then v = def.default end
    return math.min(def.max, math.max(def.min, v)) / 100
end

-- A part switch: on unless the stored value is exactly false (a hand edited string or number reads as the default, on).
local function PlatePartOn(def)
    local v = FS.Config and FS.Config.Get and FS.Config.Get(def.key)
    return v ~= false
end

local function ShowRegions(list, on)
    for i = 1, #list do
        if on then list[i]:Show() else list[i]:Hide() end
    end
end

-- The alert scale as a fraction of 1 (0.5 to 2), for the pop up class alerts: a number clamped into its range, anything
-- else (a string, NaN) the default. Not drawn here; a module that scales an alert reads it on build, on a rescale and from
-- Config.OnChange(Areas.ALERT_SCALE_KEY).
function Areas.AlertScale()
    local def = SETTINGS.alertScale
    local v = FS.Config and FS.Config.Get and FS.Config.Get(def.key)
    if type(v) ~= "number" or v ~= v then v = def.default end
    return math.min(def.max, math.max(def.min, v)) / 100
end

-- Shows the plate behind a real class module at the setting's opacity, hides it for anything else, at 0 and with the
-- Background and Border switches both off. Each switch hides just its part: the fill, or the ring and its glow. Plain
-- frames and regions only, so it is legal in combat; run from Refresh (an occupant changed) and from the settings' OnChange.
local function ApplyPlates()
    if not built then return end
    local opacity = PlateOpacity()
    local bgOn, borderOn = PlatePartOn(SETTINGS.bg), PlatePartOn(SETTINGS.border)
    for _, area in ipairs(AREA_NAMES) do
        local plate = plates[area]
        if plate then
            local record = occupant[area]
            local want = opacity > 0 and record ~= nil and PLATED[record.id] == true and (bgOn or borderOn)
            if want then
                plate:SetAlpha(opacity)
                if fillOn[area] ~= bgOn then
                    fillOn[area] = bgOn
                    ShowRegions(plateFills[area], bgOn)
                end
                if ringOn[area] ~= borderOn then
                    ringOn[area] = borderOn
                    ShowRegions(plateRings[area], borderOn)
                end
            end
            if plateOn[area] ~= want then
                plateOn[area] = want
                if want then plate:Show() else plate:Hide() end
            end
        end
    end
end

local function SeatRecord(record)
    local seat = record.spec.seat
    if seat and record.shown then Safe("seat " .. record.id, seat, rects[record.shown]) end
end

local function SeatAll()
    for _, area in ipairs(AREA_NAMES) do SeatHost(area) end
    for _, record in ipairs(AllRecords()) do SeatRecord(record) end
end

-- A target gated record's onShow / onHide follow the host (record.live), not the area: they fire when the host comes up
-- or goes down, so a module with no target is stopped. Everything else fires them as it takes or leaves an area.
local function RunHook(record, name, area)
    local hook = record.spec[name]
    if hook then Safe(name .. " " .. record.id, hook, area) end
end

-- Runs on every target health event, so it allocates nothing (until a hook fires). Returns true when a target gated
-- record went up or down, so a listener that depends on "is the module on screen right now" can re-render.
local function ApplyHosts()
    local flipped = false
    local sideOn = Gunsight.TargetAreasOn == nil or Gunsight.TargetAreasOn()     -- a small target look has no areas
    for _, area in ipairs(AREA_NAMES) do
        local record = occupant[area]
        local want = record ~= nil and sideOn and (not GATED[record.id] or TakesTarget()) and (not NEEDS_TARGET[record.id] or HasTarget())
        if hostOn[area] ~= want then
            hostOn[area] = want
            if want then hosts[area]:Show() else hosts[area]:Hide() end
        end
        if record and NEEDS_TARGET[record.id] and record.live ~= want then
            record.live = want
            flipped = true
            RunHook(record, want and "onShow" or "onHide", area)
        end
    end
    return flipped
end

local function InCombat()
    return type(InCombatLockdown) == "function" and InCombatLockdown() == true
end

-- Puts a module's sample up where the config window asked for one and takes it down where it did not: the sample target must
-- be on (it is what lets the host show), the host up, and no fight. Runs from Refresh, from a gate edge and from Preview.
local function SyncPreview()
    if not previewActive then return end
    local gate = type(FS.TargetPreviewOn) == "function" and FS.TargetPreviewOn() == true and not InCombat()
    if not gate then
        for _, area in ipairs(AREA_NAMES) do previewOn[area] = nil end
    end
    local any = false
    for _, record in ipairs(AllRecords()) do
        local pv = record.spec.preview
        local area = record.shown
        local want = gate and area ~= nil and previewOn[area] == true and hostOn[area] == true
        if want then any = true end
        if pv and want and not record.sampling then
            record.sampling = true
            Safe("preview show " .. record.id, pv.show, area)
        elseif pv and not want and record.sampling then
            record.sampling = nil
            Safe("preview hide " .. record.id, pv.hide)
        end
    end
    if not any then
        for _, area in ipairs(AREA_NAMES) do if previewOn[area] then any = true end end
    end
    previewActive = any
end

local function HideRecord(record)
    local area = record.shown
    if not area then return end
    record.shown = nil
    occupant[area] = nil
    record.sampling = nil          -- the module's own onHide clears its sample
    if not NEEDS_TARGET[record.id] or record.live then RunHook(record, "onHide", area) end
    record.live = nil
    if record.frame then record.frame:Hide() end
end

local function ShowRecord(record, area)
    if not record.frame then
        if record.failed then return end
        local ok, frame = pcall(record.spec.build, hosts[area])
        if not (ok and type(frame) == "table") then
            record.failed = true
            LogOnce("build " .. record.id, "build " .. record.id .. " failed: " .. tostring(ok and "no frame returned" or frame))
            return
        end
        record.frame = frame
    end
    if record.frame:GetParent() ~= hosts[area] then record.frame:SetParent(hosts[area]) end
    record.shown = area
    occupant[area] = record
    SeatRecord(record)
    record.frame:Show()
    -- a target gated record starts from ApplyHosts, once its host is up
    if NEEDS_TARGET[record.id] then record.live = false else RunHook(record, "onShow", area) end
end

-- Which module id each area shows. The lower area yields when both name one family (one frame per module).
local function Wanted()
    local upper, lower = Gunsight.GetArea("upper"), Gunsight.GetArea("lower")
    local family = Gunsight.AreaFamily(lower)
    if family and family == Gunsight.AreaFamily(upper) then lower = nil end
    return { upper = upper, lower = lower }
end

local function Snapshot()
    local upper, lower = occupant.upper, occupant.lower
    return (upper and upper.id or "") .. "/" .. (lower and lower.id or "")
end

local function Refresh(force)
    if not built then return end
    local want = {}
    if Gunsight.IsPieceOn("dot") then
        local wanted = Wanted()
        for _, area in ipairs(AREA_NAMES) do
            local record = wanted[area] and RecordToShow(wanted[area])
            if record then want[record] = area end
        end
    end
    local list = AllRecords()
    for _, record in ipairs(list) do
        if record.shown and record.shown ~= want[record] then HideRecord(record) end
    end
    for _, record in ipairs(list) do
        if want[record] and record.shown ~= want[record] then ShowRecord(record, want[record]) end
    end
    local flipped = ApplyHosts()
    ApplyPlates()
    SyncPreview()
    local snapshot = Snapshot()
    local moved = snapshot ~= lastSnapshot
    if force or flipped or moved then
        lastSnapshot = snapshot
        -- a gate edge alone (no assignment moved) says "gate", so a listener that only cares about assignments can skip it
        local reason = (flipped and not force and not moved) and "gate" or nil
        for _, fn in ipairs(changedCallbacks) do Safe("OnAreaChanged callback", fn, reason) end
    end
end

-- spec = { build = function(host) return frame end, seat = function(rect), onShow = function(area),
-- onHide = function(area), classes = { "PALADIN" } }; classes is required for "class" only. "classSoon" takes the
-- same spec without classes.
function Areas.RegisterModule(id, spec)
    if not MODULE_IDS[id] then
        LogOnce("badid " .. tostring(id), "RegisterModule: unknown module id " .. tostring(id))
        return false
    end
    if type(spec) ~= "table" or type(spec.build) ~= "function" then
        LogOnce("badspec " .. id, "RegisterModule(" .. id .. "): a spec needs a build function")
        return false
    end
    local record = { id = id, spec = spec }
    if id == "class" then
        if type(spec.classes) ~= "table" or #spec.classes == 0 then
            LogOnce("badclasses", "RegisterModule(class): a spec needs a classes list")
            return false
        end
        record.classes = spec.classes
        for i = #classRecords, 1, -1 do
            local old = classRecords[i]
            for _, c in ipairs(spec.classes) do
                if HasClass(old, c) then
                    HideRecord(old)
                    table.remove(classRecords, i)
                    break
                end
            end
        end
        classRecords[#classRecords + 1] = record
    else
        if records[id] then HideRecord(records[id]) end
        records[id] = record
    end
    Refresh(false)
    return true
end

-- "upper", "lower", or nil when the module is not shown (not in an area, the dot piece off, or no spec for
-- this class). A host hidden for want of a target still reports its area, unless live is true: then the answer is nil
-- while the host is hidden, for a caller that draws something else when the module is not on screen.
function Areas.AreaOf(id, live)
    if not MODULE_IDS[id] then return nil end
    local record = RecordFor(id)
    local area = record and record.shown or nil
    if live and area and not hostOn[area] then return nil end
    return area
end

-- fn(reason) runs after an area assignment, a registration, the dot piece, or a class host's target gate changes what an area
-- shows. reason is "gate" when only a class host's target gate flipped (no area assignment moved), else nil.
function Areas.OnAreaChanged(fn)
    if type(fn) == "function" then changedCallbacks[#changedCallbacks + 1] = fn end
end

function Areas.Host(area)
    return hosts[area]
end

-- The backing plate frame of an area host (nil before the build, for an unknown area, or without Theme chrome).
function Areas.Plate(area)
    return plates[area]
end

if FS.Config and FS.Config.OnChange then
    for _, name in ipairs({ "background", "bg", "border" }) do FS.Config.OnChange(SETTINGS[name].key, ApplyPlates) end
end

Gunsight.OnAreaChanged(function() Refresh(true) end)
if Gunsight.OnTargetLook then Gunsight.OnTargetLook(function() Refresh(false) end) end

-- A gate edge of a class host tells the listeners; Refresh does the same itself, so it calls ApplyHosts directly.
local function OnTargetEvent()
    if ApplyHosts() then
        for _, fn in ipairs(changedCallbacks) do Safe("OnAreaChanged callback", fn, "gate") end
    end
    if previewActive then SyncPreview() end
end

-- The config window's sample of what an area holds (see the header). Show answers true when the area has something on screen
-- (a module's sample, or the module itself drawing under the sample target), false when it is empty, the dot piece is off,
-- the sample target is not on, or a fight is on. Hide(area) takes one area's down, Hide() both.
Areas.Preview = {}

function Areas.Preview.Show(area)
    if not built or (area ~= "upper" and area ~= "lower") then return false end
    local gate = type(FS.TargetPreviewOn) == "function" and FS.TargetPreviewOn() == true
    if not gate or InCombat() or not occupant[area] then return false end
    previewOn[area] = true
    previewActive = true
    SyncPreview()
    return hostOn[area] == true
end

function Areas.Preview.Hide(area)
    for _, name in ipairs(AREA_NAMES) do
        if area == nil or area == name then previewOn[name] = nil end
    end
    SyncPreview()
end

function Areas.Preview.IsShown(area)
    return previewOn[area] == true
end

-- One plate per host, made with the host (before any module frame, which the host's child level keeps above it). The
-- party box recipe on the plate frame itself: the fill is COLOR_BG's colour at full strength (the plate frame's alpha is
-- the setting, so the default 80 percent is COLOR_BG's own 0.80, and the ring and glow fade with it), the ring and glow
-- are SkinButton's OVERLAY textures. SkinButton's glow is seated on the plate by Theme.RegisterGlow, which anchors it to
-- the plate's corners, so SeatHost's resize and a hide or show carry it and a rescale reseats it.
local function BuildPlate(area)
    local Theme = FS.Theme
    if not (Theme and Theme.AddRoundedFill and Theme.SkinButton and Theme.COLOR_BG and Theme.COLOR_POWER) then
        LogOnce("plate", "Theme.AddRoundedFill or Theme.SkinButton is missing, the class module has no background plate")
        return
    end
    local host = hosts[area]
    local plate = CreateFrame("Frame", nil, host)
    local level = host:GetFrameLevel()
    if type(level) == "number" then plate:SetFrameLevel(level) end   -- a new child is host + 1, the level of a module frame
    local bg = Theme.COLOR_BG
    local fills, rings = {}, {}
    -- The iron themes (Viking, Runestone) draw their plate: the stair fill and one stroke in the line colour, no glow (the party
    -- frame box does the same). The two switches hide the same two parts, one texture each.
    local mats = FS.ThemeMaterials
    local ironFill = mats and mats.IsIron and mats.IsIron() and mats.IronFill and mats.IronFill(plate, { bg[1], bg[2], bg[3], 1 })
    if ironFill then
        fills[1] = ironFill
        local stroke = mats.IronStroke(plate, Theme.COLOR_BORDER)
        if stroke then rings[1] = stroke end
    else
        Theme.AddRoundedFill(plate, { bg[1], bg[2], bg[3], 1 }, PLATE_CHAMFER)
        -- the plate has no other region yet, so these are the fill's own textures: the Background switch hides them
        if plate.GetRegions then
            fills = { plate:GetRegions() }
            if #fills == 0 then LogOnce("fill", "the plate's fill has no regions to hide, the Background switch will do nothing") end
        end
        local skin = Theme.SkinButton(plate, { chamfer = PLATE_CHAMFER, glowAlpha = PLATE_GLOW_ALPHA, borderColor = Theme.COLOR_POWER })
        if skin and skin.glow then rings[#rings + 1] = skin.glow end
        if skin and skin.border and skin.border.ring then rings[#rings + 1] = skin.border.ring end
    end
    plateFills[area], plateRings[area] = fills, rings
    fillOn[area], ringOn[area] = true, true
    plate:Hide()
    plates[area] = plate
    plateOn[area] = false
end

local function BuildFrames()
    pieceFrame = CreateFrame("Frame", "ForeverSTUwaveGunsightTargetSide", Gunsight.root)
    pieceFrame:SetSize(1, 1)
    pieceFrame:SetPoint("CENTER", Gunsight.root, "CENTER", 0, 0)
    local names = { upper = "ForeverSTUwaveGunsightAreaUpper", lower = "ForeverSTUwaveGunsightAreaLower" }
    rects.upper = { x = G.AREA.x, y = G.AREA.upperY, w = G.AREA.w, h = G.AREA.h }
    rects.lower = { x = G.AREA.x, y = G.AREA.lowerY, w = G.AREA.w, h = G.AREA.h }
    for _, area in ipairs(AREA_NAMES) do
        hosts[area] = CreateFrame("Frame", names[area], pieceFrame)
        hosts[area]:Hide()
        hostOn[area] = false
        Safe("plate " .. area, BuildPlate, area)
    end
    local events = CreateFrame("Frame", nil, pieceFrame)
    events:RegisterEvent("PLAYER_TARGET_CHANGED")
    events:RegisterEvent("PLAYER_ENTERING_WORLD")
    events:SetScript("OnEvent", OnTargetEvent)
    if FS.OnTargetGate then FS.OnTargetGate(function() OnTargetEvent() end) end
    local unitEvents = CreateFrame("Frame", nil, pieceFrame)
    for _, name in ipairs({ "UNIT_HEALTH", "UNIT_FLAGS", "UNIT_FACTION" }) do
        if unitEvents.RegisterUnitEvent then pcall(unitEvents.RegisterUnitEvent, unitEvents, name, "target") end
    end
    unitEvents:SetScript("OnEvent", OnTargetEvent)
end

local function Build()
    if built or not Gunsight.IsEnabled() then return end
    if not Safe("build", BuildFrames) then return end
    Areas.frame = pieceFrame
    built = true
    SeatAll()
    if FS.Layout and FS.Layout.OnRescale then FS.Layout.OnRescale(SeatAll) end
    local function onPiece() Refresh(false) end
    Gunsight.RegisterPiece("dot", { frame = pieceFrame, onShow = onPiece, onHide = onPiece })
    Refresh(false)
end

Gunsight.OnReady(Build)
