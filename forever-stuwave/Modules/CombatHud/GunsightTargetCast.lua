-- Forever STUwave: the Gunsight's small target looks (Gunsight.TargetLook: "bar", "feet" and "tag").
--
-- For a player the target side gets in the way of (a tank): the info box, its tags and the areas are gone, and what the target
-- casts shows only while it casts. Drawn from the approved mockup (gunsight-minimal-target, options B, A and C), whose numbers
-- are design units: TOPLEFT origin, y down, times the layout scale.
--
--   bar    the target's own cast bar (GunsightTape.lua's, which shows it for the length of the cast) with the spell's icon,
--          name, time and the KICK tag or padlock on top of it, where the box was
--   feet   one bar under your character: icon, name, time, tag, and a row of chevrons that fills to the right
--   tag    a small tag at your shoulder: icon, name, time, tag, and a thin line under it that fills
--
-- "feet" and "tag" can be moved: the layout editor piece `targetcast` ("Target cast"), a place per look
-- (gunsight.target.feetX / feetY, tagX / tagY: the piece's centre from the middle of the screen, UI units; nil is the drawn place).
--
-- NOTHING HERE READS A CAST. GunsightTape.lua builds this over the target's bar table: every write CastBars makes to the icon, the
-- name and the timer goes to the box first and then here (Build returns the wrapped members), the strips join the bar's strip
-- proxy, and the two tone frames (pink = you can kick it, steel = you cannot) join the lists the interruptible flag drives through
-- SetAlphaFromBoolean. The name, the icon and the times may be secret: they are only ever handed to a setter. The time shown is
-- what is left, straight from the duration object. No OnUpdate and no event of its own.
--
-- The sample: while the config window holds its sample target up (FS.TargetPreviewOn) and nothing is cast, a made up cast shows.
--
-- UNVERIFIED IN GAME: the tile phase of the horizontal chevron strip, the white mark riding the fill's right edge, a strip put to a
-- still value after a timed cast (the sample).

local _, FS = ...

local Gunsight = FS.Gunsight
if type(Gunsight) ~= "table" or type(Gunsight.OnTargetLook) ~= "function" then return end

local Config = FS.Config
local G = Gunsight.G

local TargetCast = {}
FS.GunsightTargetCast = TargetCast

local C = {
    ICON_CROP = 0.08,
    TEXT_MIN = 7,
    -- the character centre in the mockup's crop is (344, 366.4); dx, dy: the piece's top left from it
    looks = {
        bar = {
            w = 182, h = 38, icon = { 0, 0, 32 }, name = { 40, 9, 96 }, time = { 40, 27 }, kick = { 82, 18 },
        },
        feet = {
            w = 320, h = 46, dx = -160, dy = 191.6, icon = { 0, 14, 32 }, name = { 40, 13, 186 }, time = { 230, 13 }, kick = { 272, 0 },
            plate = { 38, 24, 282, 22 }, run = { 46, 28, 266, 14 }, whiteTime = true,
        },
        tag = {
            w = 210, h = 48, dx = 216, dy = -148.4, icon = { 6, 5, 28 }, name = { 42, 14, 106 }, time = { 42, 30 }, kick = { 154, 10 },
            plate = { 0, 0, 210, 42 }, line = { 1, 44, 208, 4 },
        },
    },
    BAR_GAP = 2,                     -- the head's bottom over the cast bar's top
    NAME = 15, TIME = 15,            -- text sizes, design units
    KICK_W = 48, KICK_H = 20, KICK_TEXT = 14,
    PLATE_A = 0.82, TRACK_A = 0.2,
    PITCH = 11,                      -- chevron to chevron on the "feet" bar
    MARK_W = 3,                      -- the white mark at the fill's end
}
TargetCast.C = C

local PLACE = {
    feet = { x = "gunsight.target.feetX", y = "gunsight.target.feetY" },
    tag = { x = "gunsight.target.tagX", y = "gunsight.target.tagY" },
}
TargetCast.PLACE = PLACE

local WHITE = { 1, 1, 1, 1 }
local SAMPLE = { icon = 135812, name = "FLAME LASH", left = "1.2", fill = 0.55 }
local SIDES = { "pink", "steel" }

local live   -- the one built instance (the layout editor's provider reads it)

-- One design unit in UI units.
local function Unit() return Gunsight.ui(1) / G.GRID end

local function Place(region, parent, x, y, w, h)
    local k = Unit()
    region:ClearAllPoints()
    region:SetPoint("TOPLEFT", parent, "TOPLEFT", x * k, -y * k)
    if w then region:SetSize(w * k, h * k) end
end

local function Solid(parent, color, alpha, layer)
    local tex = parent:CreateTexture(nil, layer or "ARTWORK")
    tex:SetColorTexture(color[1], color[2], color[3], alpha or 1)
    if tex.SetSnapToPixelGrid then pcall(tex.SetSnapToPixelGrid, tex, true) end
    if tex.SetTexelSnappingBias then pcall(tex.SetTexelSnappingBias, tex, 0) end
    return tex
end

local function Fill(frame, parent)
    frame:SetPoint("TOPLEFT", parent, "TOPLEFT", 0, 0)
    frame:SetPoint("BOTTOMRIGHT", parent, "BOTTOMRIGHT", 0, 0)
end

-- A plate or its stroke: the small iron plate under the iron themes, the cut plate elsewhere (as the KICK tag does).
local function PlateFill(frame, color)
    local Theme, mats = FS.Theme, FS.ThemeMaterials
    if mats and mats.SmallFill then return mats.SmallFill(frame, color) end
    return Theme.AddCut2Texture(frame, Theme.SLICE_CUT2_FILL_TEXTURE, color, "BACKGROUND", 0)
end

local function PlateStroke(frame, color)
    local Theme, mats = FS.Theme, FS.ThemeMaterials
    if mats and mats.SmallOutline then return mats.SmallOutline(frame, color) end
    return Theme.AddCut2Texture(frame, Theme.SLICE_CUT2_OUTLINE_TEXTURE, color, "BORDER")
end

-- A StatusBar the cast's duration object times, with a white mark riding the end of its fill.
local function BuildStrip(parent, color, texture)
    local strip = CreateFrame("StatusBar", nil, parent)
    if texture then
        strip:SetStatusBarTexture(texture)
        local fill = strip:GetStatusBarTexture()
        if fill and fill.SetHorizTile then fill:SetHorizTile(true) end
        local dim = strip:CreateTexture(nil, "BACKGROUND")
        dim:SetTexture(texture)
        if dim.SetHorizTile then dim:SetHorizTile(true) end
        dim:SetAllPoints(strip)
        dim:SetVertexColor(color[1], color[2], color[3], C.TRACK_A)
        strip.dim = dim
    else
        strip:SetStatusBarTexture("Interface\\Buttons\\WHITE8X8")
        strip.dim = Solid(strip, WHITE, 0.15, "BACKGROUND")
        strip.dim:SetAllPoints(strip)
    end
    strip:SetStatusBarColor(color[1], color[2], color[3], 1)
    strip:SetMinMaxValues(0, 1)
    strip:SetValue(0)
    strip:Hide()
    local fill = strip:GetStatusBarTexture()
    if fill then
        strip.mark = Solid(strip, WHITE, 1, "OVERLAY")
        strip.mark:SetPoint("TOPRIGHT", fill, "TOPRIGHT", 0, 0)
        strip.mark:SetPoint("BOTTOMRIGHT", fill, "BOTTOMRIGHT", 0, 0)
    end
    return strip
end

-- One colour's copy of everything the interruptible flag tints: the icon's edge, the plate's stroke, the time, the strips and the
-- KICK tag (pink) or padlock (steel).
local function BuildTone(head, side, color, Parts)
    local tone = { color = color }
    local frame = CreateFrame("Frame", nil, head)
    Fill(frame, head)
    tone.frame = frame
    tone.edges = {}
    for i = 1, 4 do tone.edges[i] = Solid(frame, color, 1, "OVERLAY") end
    tone.stroke = CreateFrame("Frame", nil, frame)
    PlateStroke(tone.stroke, color)
    tone.time = frame:CreateFontString(nil, "OVERLAY")
    FS.Theme.ApplyMono(tone.time, C.TIME, color)
    tone.time:SetText("")
    tone.runHost = CreateFrame("Frame", nil, frame)
    Fill(tone.runHost, frame)
    tone.lineHost = CreateFrame("Frame", nil, frame)
    Fill(tone.lineHost, frame)
    tone.run = BuildStrip(tone.runHost, color, FS.Theme.CAST_CHEVRON_STRIP_TEXTURE)
    tone.line = BuildStrip(tone.lineHost, color)
    if side == "pink" then tone.kick = Parts.BuildKick(frame) else tone.lock = Parts.BuildPadlock(frame) end
    return tone
end

local function SeatEdges(edges, icon, px)
    for _, e in ipairs(edges) do e:ClearAllPoints() end
    edges[1]:SetPoint("TOPLEFT", icon, "TOPLEFT", 0, 0); edges[1]:SetPoint("TOPRIGHT", icon, "TOPRIGHT", 0, 0); edges[1]:SetHeight(px)
    edges[2]:SetPoint("BOTTOMLEFT", icon, "BOTTOMLEFT", 0, 0); edges[2]:SetPoint("BOTTOMRIGHT", icon, "BOTTOMRIGHT", 0, 0); edges[2]:SetHeight(px)
    edges[3]:SetPoint("TOPLEFT", icon, "TOPLEFT", 0, -px); edges[3]:SetPoint("BOTTOMLEFT", icon, "BOTTOMLEFT", 0, px); edges[3]:SetWidth(px)
    edges[4]:SetPoint("TOPRIGHT", icon, "TOPRIGHT", 0, -px); edges[4]:SetPoint("BOTTOMRIGHT", icon, "BOTTOMRIGHT", 0, px); edges[4]:SetWidth(px)
end

-- Seats a chevron strip on rect (design units) of host. One tile is two chevrons in 32 texels: the scale makes a chevron a whole
-- number of pixels.
local function SeatRun(run, host, rect, k, px)
    local pitch = math.max(1, math.floor(C.PITCH * k / px + 0.5)) * px
    local scale = 2 * pitch / FS.Theme.CAST_CHEVRON_STRIP_TILE_W
    run:SetScale(scale)
    run:ClearAllPoints()
    run:SetPoint("TOPLEFT", host, "TOPLEFT", rect[1] * k / scale, -rect[2] * k / scale)
    run:SetSize(math.floor(rect[3] * k / pitch) * pitch / scale, rect[4] * k / scale)
    if run.mark then run.mark:SetWidth(C.MARK_W * k / scale) end
end

local function FontSize(design) return math.max(C.TEXT_MIN, math.floor(design * Unit() + 0.5)) end

-- One physical pixel in the frame's units.
local function Pixel(frame)
    local ok, _, h = pcall(GetPhysicalScreenSize)
    local es = frame:GetEffectiveScale()
    if ok and type(h) == "number" and h > 0 and type(es) == "number" and es > 0 then return 768 / h / es end
    return 1
end

-- Where a movable look sits: its size and its centre from the middle of the screen, UI units. The saved place, else the drawn one.
local function SeatAt(def, place)
    local k = Unit()
    local w, h = def.w * k, def.h * k
    local x, y = Config.Get(place.x), Config.Get(place.y)
    if type(x) == "number" and type(y) == "number" and x == x and y == y then return x, y, w, h end
    local rx, ry = Gunsight.root:GetCenter()
    local ux, uy = UIParent:GetCenter()
    if not (rx and ux) then rx, ry, ux, uy = 0, 0, 0, 0 end
    return rx - ux + def.dx * k + w / 2, ry - uy - def.dy * k - h / 2, w, h
end

local function Seat(look) return SeatAt(C.looks[look], PLACE[look]) end

-- t: the target's bar (GunsightTape). members: the box's, wrapped here. Parts: GunsightTape's KICK tag and padlock builders.
function TargetCast.Build(t, members, Parts)
    local colors = FS.GunsightTape.colors
    local self = { tones = {}, strips = {}, live = false, sampling = false }

    local head = CreateFrame("Frame", "ForeverSTUwaveGunsightTargetCast", t.piece)
    head:SetSize(1, 1)
    head:Hide()
    self.frame = head
    local BG = colors.bg
    self.plate = CreateFrame("Frame", nil, head)
    PlateFill(self.plate, { BG[1], BG[2], BG[3], C.PLATE_A })
    self.iconBack = Solid(head, BG, 1, "BACKGROUND")
    self.icon = head:CreateTexture(nil, "ARTWORK")
    self.icon:SetTexCoord(C.ICON_CROP, 1 - C.ICON_CROP, C.ICON_CROP, 1 - C.ICON_CROP)
    self.iconBack:SetAllPoints(self.icon)
    for _, side in ipairs(SIDES) do
        local tone = BuildTone(head, side, colors[side], Parts)
        self.tones[side] = tone
        self.strips[#self.strips + 1] = tone.run
        self.strips[#self.strips + 1] = tone.line
    end
    -- Over the plates (both tone frames are children of the head), so the name is never under a stroke.
    local textHost = CreateFrame("Frame", nil, head)
    Fill(textHost, head)
    textHost:SetFrameLevel(head:GetFrameLevel() + 4)
    local name = textHost:CreateFontString(nil, "OVERLAY")
    FS.Theme.ApplyMono(name, C.NAME, WHITE)
    name:SetJustifyH("LEFT")
    if name.SetWordWrap then name:SetWordWrap(false) end
    name:SetText("")
    self.name = name
    local Boxes = FS.GunsightBoxes
    if Boxes and Boxes.NewTextLine then
        local line = Boxes.NewTextLine({ name }, C.NAME / G.GRID, 11, 8)
        line.colors[1] = WHITE
        line.wmax = C.looks.tag.name[3] * Unit()     -- a cast in the full look writes here before any Layout
        self.line = line
    end

    local function WriteName(text)
        if not (self.line and pcall(Boxes.WriteTextLine, self.line, text)) then name:SetText(text) end
    end
    local function WriteTime(fmt, value)
        for _, side in ipairs(SIDES) do self.tones[side].time:SetFormattedText(fmt, value) end
    end
    local function ClearTime()
        for _, side in ipairs(SIDES) do self.tones[side].time:SetText("") end
    end

    local function Look() return Gunsight.TargetLook() end
    local function Refresh() head:SetShown(Look() ~= "full" and (self.live or self.sampling)) end

    function self.IsUp() return self.live or self.sampling end

    function self.Layout()
        local look = Look()
        local def = C.looks[look]
        if not def then return end
        local k, px = Unit(), Pixel(head)
        head:ClearAllPoints()
        head:SetSize(def.w * k, def.h * k)
        if look == "bar" then
            head:SetPoint("BOTTOMLEFT", Gunsight.anchors.tapeR, "TOPLEFT", 0, C.BAR_GAP * k)
        else
            local x, y = Seat(look)
            head:SetPoint("CENTER", UIParent, "CENTER", x, y)
        end
        Place(self.icon, head, def.icon[1], def.icon[2], def.icon[3], def.icon[3])
        self.plate:SetShown(def.plate ~= nil)
        if def.plate then Place(self.plate, head, unpack(def.plate)) end
        name:ClearAllPoints()
        name:SetPoint("LEFT", head, "TOPLEFT", def.name[1] * k, -def.name[2] * k)
        name:SetWidth(def.name[3] * k)
        if self.line then
            self.line.wmax = def.name[3] * k
            Boxes.RefitTextLine(self.line)
        else
            FS.Theme.ApplyMono(name, FontSize(C.NAME), WHITE)
        end
        for _, side in ipairs(SIDES) do
            local tone = self.tones[side]
            SeatEdges(tone.edges, self.icon, px)
            tone.stroke:SetShown(def.plate ~= nil)
            if def.plate then Place(tone.stroke, head, unpack(def.plate)) end
            FS.Theme.ApplyMono(tone.time, FontSize(C.TIME), def.whiteTime and WHITE or tone.color)
            tone.time:ClearAllPoints()
            tone.time:SetPoint("LEFT", head, "TOPLEFT", def.time[1] * k, -def.time[2] * k)
            tone.runHost:SetShown(def.run ~= nil)
            tone.lineHost:SetShown(def.line ~= nil)
            if def.run then
                SeatRun(tone.run, tone.runHost, def.run, k, px)
            end
            if def.line then
                Place(tone.line, tone.lineHost, unpack(def.line))
                if tone.line.mark then tone.line.mark:SetWidth(C.MARK_W * k) end
            end
            if tone.kick then
                Place(tone.kick, head, def.kick[1], def.kick[2], C.KICK_W, C.KICK_H)
                FS.Theme.ApplyMono(tone.kick.label, FontSize(C.KICK_TEXT), tone.color)
            else
                Parts.LayoutPadlock(tone.lock, px)
                tone.lock:ClearAllPoints()
                tone.lock:SetPoint("RIGHT", head, "TOPLEFT", (def.kick[1] + C.KICK_W) * k, -(def.kick[2] + C.KICK_H / 2) * k)
            end
        end
    end

    function self.SetLive(on)
        self.live = on
        if on then self.sampling = false end
        Refresh()
    end

    -- The box's members, each write handed on to the head. A client that refuses a write here must never stop the box's.
    local icon, tabName, timer = {}, {}, {}
    function icon.SetTexture(_, tex)
        members.icon:SetTexture(tex)
        self.icon:SetTexture(tex)
    end
    if members.icon.SetSpell then
        function icon.SetSpell(_, ...) return members.icon:SetSpell(...) end
    end
    function tabName.SetText(_, text)
        members.tabName:SetText(text)
        WriteName(text)
    end
    function tabName.GetStringWidth() return members.tabName:GetStringWidth() end
    function timer.SetText(_, text)
        members.timer:SetText(text)
        ClearTime()
    end
    function timer.SetFormattedText(_, fmt, ...)
        members.timer:SetFormattedText(fmt, ...)
        local d = t.S and t.S.activeDuration
        if d and pcall(function() WriteTime("%.1f", d:GetRemainingDuration()) end) then return end
        ClearTime()
    end
    self.members = {
        icon = icon, tabName = tabName, timer = timer, tabTicks = members.tabTicks, onVerdict = members.onVerdict,
    }

    -- The made up cast. The shield puts it in the pink look; the sample's end puts everything back to rest.
    function self.SyncSample()
        local want = Look() ~= "full" and not self.live and type(FS.TargetPreviewOn) == "function" and FS.TargetPreviewOn() == true
        if want == self.sampling then return end
        self.sampling = want
        local strip = t.S and t.S.strip
        if want then
            self.icon:SetTexture(SAMPLE.icon)
            WriteName(SAMPLE.name)
            WriteTime("%s", SAMPLE.left)
            if self.shield and self.shield.SetAlphaFromBoolean then self.shield:SetAlphaFromBoolean(false, 1, 0) end
            if strip then
                strip:SetMinMaxValues(0, 1)
                strip:SetValue(SAMPLE.fill)
                strip:Show()
            end
        elseif not self.live then
            self.icon:SetTexture(nil)
            WriteName("")
            ClearTime()
            if self.shield then self.shield:SetAlpha(0) end
            if strip then strip:Hide() end
        end
        Refresh()
    end

    function self.Attach(shield) self.shield = shield end

    function self.Relook()
        self.Layout()
        self.SyncSample()
        Refresh()
    end

    self.Layout()
    live = self
    TargetCast.live = self
    return self
end

-------------------------------------------------------------------------------
-- The layout editor's piece: the two looks that are not tied to the cast bar
-------------------------------------------------------------------------------

local function Movable()
    local look = Gunsight.TargetLook()
    return live ~= nil and PLACE[look] ~= nil and look or nil
end

-- The provider of a piece with a place per look. movable() is the look that can move now, or nil; layout() seats it again.
local function MakeProvider(looks, places, movable, layout)
    local Provider = {}
    function Provider.Ready() return movable() ~= nil end
    function Provider.Rect()
        local look = movable()
        local sw, sh = UIParent:GetWidth(), UIParent:GetHeight()
        if not (look and sw and sh) then return nil end
        local x, y, w, h = SeatAt(looks[look], places[look])
        return sw / 2 + x - w / 2, sh / 2 + y + h / 2, w, h
    end
    function Provider.Offsets()
        local left, top, w = Provider.Rect()
        if not left then return nil end
        return left + w - UIParent:GetWidth(), top - UIParent:GetHeight()
    end
    function Provider.Move(x, y)
        local look = movable()
        if not look then return false, "not on screen" end
        local _, _, w, h = Provider.Rect()
        if not w then return false, "no screen size" end
        if not Config.Set(places[look].x, x + UIParent:GetWidth() / 2 - w / 2) then return false, "settings are read only" end
        Config.Set(places[look].y, y + UIParent:GetHeight() / 2 - h / 2)
        layout()
        return true
    end
    function Provider.Reset()
        local look = movable()
        if not look then return true end
        Config.Set(places[look].x, nil)
        Config.Set(places[look].y, nil)
        layout()
        return true
    end
    for _, place in pairs(places) do
        for _, key in pairs(place) do Config.OnChange(key, layout) end   -- a profile switch
    end
    return Provider
end

local Provider = MakeProvider(C.looks, PLACE, Movable, function() if live then live.Layout() end end)
TargetCast.Provider = Provider

-- What GunsightPlayerCast.lua draws your own cast's small looks with.
TargetCast.Kit = {
    Unit = Unit, Place = Place, Solid = Solid, Fill = Fill, PlateFill = PlateFill, PlateStroke = PlateStroke, BuildStrip = BuildStrip,
    SeatEdges = SeatEdges, FontSize = FontSize, Pixel = Pixel, SeatAt = SeatAt, MakeProvider = MakeProvider, SeatRun = SeatRun,
}

-- Core/LayoutEdit.lua loads after this file.
Gunsight.OnReady(function()
    local LE = FS.LayoutEdit
    if not (LE and LE.RegisterPiece) then return end
    LE.RegisterPiece({
        id = "targetcast", label = "Target cast", provider = Provider, page = "gunsight", tab = "target", row = Gunsight.LOOK_KEY,
        hiddenWhen = function() return Movable() == nil end,
    })
end)
