-- Forever STUwave: your own side's small looks (Gunsight.PlayerLook: "bar", "feet" and "tag"), the target's (GunsightTargetCast.lua)
-- mirrored, in cyan. Only your cast shows, only while you cast. Numbers are the approved mockup's design units.
--
--   bar    your own cast bar (GunsightTape.lua's) for the length of the cast, with the icon, name and time on top of it
--   feet   one slim bar under your character, below the target's
--   tag    a small tag at your left shoulder with a thin line under it that fills from the right
--
-- "feet" and "tag" can be moved: the layout editor piece `playercast` ("Your cast"), a place per look.
--
-- Built over your bar table as the target's is: CastBars' writes to the icon, name and timer go to the box first and then here. Your
-- cast times are plain, so while the head shows its OnUpdate feeds the strip from the chevron run's own clock; a cast with secret
-- times is timed by the engine through the bar's strip proxy instead, and nothing here touches its value.
--
-- The sample: while the config window holds its sample target up and you cast nothing, a made up cast shows.

local _, FS = ...

local Gunsight = FS.Gunsight
local Kit = FS.GunsightTargetCast and FS.GunsightTargetCast.Kit
if not Kit or type(Gunsight.OnPlayerLook) ~= "function" then return end

local G = Gunsight.G
local Unit, Place, Solid, FontSize = Kit.Unit, Kit.Place, Kit.Solid, Kit.FontSize

local PlayerCast = {}
FS.GunsightPlayerCast = PlayerCast

local C = {
    ICON_CROP = 0.08,
    -- name, time: x (the left edge, or the right edge with `right`), the middle's y, and the name's width; dx, dy as the target's
    looks = {
        bar = {
            w = 182, h = 38, icon = { 150, 0, 32 }, name = { 142, 9, 142 }, time = { 142, 27 }, right = true,
        },
        feet = {
            w = 320, h = 40, dx = -160, dy = 251.6, icon = { 12, 0, 22 }, name = { 44, 31, 210 }, time = { 316, 31 }, timeRight = true,
            plate = { 38, 4, 282, 16 }, run = { 46, 7, 266, 10 }, text = 13,
        },
        tag = {
            w = 210, h = 48, dx = -426, dy = -148.4, icon = { 176, 5, 28 }, name = { 168, 14, 158 }, time = { 168, 30 }, right = true,
            plate = { 0, 0, 210, 42 }, line = { 1, 44, 208, 4 },
        },
    },
    BAR_GAP = 2, TEXT = 15, PLATE_A = 0.82, MARK_W = 3,
}
PlayerCast.C = C

local PLACE = {
    feet = { x = "gunsight.player.feetX", y = "gunsight.player.feetY" },
    tag = { x = "gunsight.player.tagX", y = "gunsight.player.tagY" },
}
PlayerCast.PLACE = PLACE

local WHITE = { 1, 1, 1, 1 }
local SAMPLE = { icon = 132340, name = "SLAM", left = "0.7", fill = 0.55 }

local live   -- the one built instance

-- t: your bar (GunsightTape). members: the box's, wrapped here.
function PlayerCast.Build(t, members)
    local colors = FS.GunsightTape.colors
    local CYAN, RED, BG = colors.cyan, FS.Theme.COLOR_RED or { 1, 0.2, 0.2 }, colors.bg
    local self = { strips = {}, live = false, sampling = false, stopped = false }

    local head = CreateFrame("Frame", "ForeverSTUwaveGunsightPlayerCast", t.piece)
    head:SetSize(1, 1)
    head:Hide()
    self.frame = head
    self.plate = CreateFrame("Frame", nil, head)
    Kit.PlateFill(self.plate, { BG[1], BG[2], BG[3], C.PLATE_A })
    Kit.PlateStroke(self.plate, CYAN)
    self.iconBack = Solid(head, BG, 1, "BACKGROUND")
    self.icon = head:CreateTexture(nil, "ARTWORK")
    self.icon:SetTexCoord(C.ICON_CROP, 1 - C.ICON_CROP, C.ICON_CROP, 1 - C.ICON_CROP)
    self.iconBack:SetAllPoints(self.icon)

    local over = CreateFrame("Frame", nil, head)
    Kit.Fill(over, head)
    over:SetFrameLevel(head:GetFrameLevel() + 4)
    self.edges = {}
    for i = 1, 4 do self.edges[i] = Solid(over, CYAN, 1, "OVERLAY") end
    self.runHost, self.lineHost = CreateFrame("Frame", nil, over), CreateFrame("Frame", nil, over)
    Kit.Fill(self.runHost, over)
    Kit.Fill(self.lineHost, over)
    local run = Kit.BuildStrip(self.runHost, CYAN, FS.Theme.CAST_CHEVRON_STRIP_TEXTURE)
    local line = Kit.BuildStrip(self.lineHost, CYAN)
    self.run, self.line = run, line
    self.strips[1], self.strips[2] = run, line
    -- The tag is the target's in a mirror, so its line fills from the right.
    if line.SetReverseFill then
        line:SetReverseFill(true)
        local fill = line:GetStatusBarTexture()
        if line.mark and fill then
            line.mark:ClearAllPoints()
            line.mark:SetPoint("TOPLEFT", fill, "TOPLEFT", 0, 0)
            line.mark:SetPoint("BOTTOMLEFT", fill, "BOTTOMLEFT", 0, 0)
        end
    end

    local name, time = over:CreateFontString(nil, "OVERLAY"), over:CreateFontString(nil, "OVERLAY")
    FS.Theme.ApplyMono(name, C.TEXT, WHITE)
    FS.Theme.ApplyMono(time, C.TEXT, CYAN)
    if name.SetWordWrap then name:SetWordWrap(false) end
    name:SetText("")
    time:SetText("")
    self.name, self.time = name, time
    local Boxes = FS.GunsightBoxes
    if Boxes and Boxes.NewTextLine then
        self.text = Boxes.NewTextLine({ name }, C.TEXT / G.GRID, 11, 8)
        self.text.colors[1] = WHITE
        self.text.wmax = C.looks.tag.name[3] * Unit()
    end

    local function WriteName(text, color)
        if self.text then self.text.colors[1] = color end
        if not (self.text and pcall(Boxes.WriteTextLine, self.text, text)) then name:SetText(text) end
        name:SetTextColor(color[1], color[2], color[3], 1)
    end

    local function SetFill(value)
        for _, strip in ipairs(self.strips) do
            strip:SetMinMaxValues(0, 1)
            strip:SetValue(value)
            strip:Show()
        end
    end

    -- The run's own clock: a cast fills, a channel empties, as the chevrons do. An interrupted cast stands where it stopped.
    local function Paint()
        local S = t.S
        if self.stopped or not self.live or not S or S.mode ~= "run" then return end
        local p = t.run:GetProgress()
        if S.channeling then p = 1 - p end
        run:SetValue(p)
        line:SetValue(p)
    end
    head:SetScript("OnUpdate", Paint)

    local function Refresh() head:SetShown(Gunsight.PlayerLook() ~= "full" and (self.live or self.sampling)) end

    function self.IsUp() return self.live or self.sampling end

    function self.Layout()
        local look = Gunsight.PlayerLook()
        local def = C.looks[look]
        if not def then return end
        local k, px = Unit(), Kit.Pixel(head)
        head:ClearAllPoints()
        head:SetSize(def.w * k, def.h * k)
        if look == "bar" then
            head:SetPoint("BOTTOMRIGHT", Gunsight.anchors.tapeL, "TOPRIGHT", 0, C.BAR_GAP * k)
        else
            local x, y = Kit.SeatAt(def, PLACE[look])
            head:SetPoint("CENTER", UIParent, "CENTER", x, y)
        end
        Place(self.icon, head, def.icon[1], def.icon[2], def.icon[3], def.icon[3])
        Kit.SeatEdges(self.edges, self.icon, px)
        self.plate:SetShown(def.plate ~= nil)
        if def.plate then Place(self.plate, head, unpack(def.plate)) end
        local size = def.text or C.TEXT
        local side, timeSide = def.right and "RIGHT" or "LEFT", (def.right or def.timeRight) and "RIGHT" or "LEFT"
        name:ClearAllPoints()
        name:SetJustifyH(side)
        name:SetPoint(side, head, "TOPLEFT", def.name[1] * k, -def.name[2] * k)
        name:SetWidth(def.name[3] * k)
        if self.text then
            self.text.baseImg, self.text.wmax = size / G.GRID, def.name[3] * k
            Boxes.RefitTextLine(self.text)
        else
            FS.Theme.ApplyMono(name, FontSize(size), WHITE)
        end
        FS.Theme.ApplyMono(time, FontSize(size), CYAN)
        time:ClearAllPoints()
        time:SetPoint(timeSide, head, "TOPLEFT", def.time[1] * k, -def.time[2] * k)
        self.runHost:SetShown(def.run ~= nil)
        self.lineHost:SetShown(def.line ~= nil)
        if def.run then Kit.SeatRun(run, self.runHost, def.run, k, px) end
        if def.line then
            Place(line, self.lineHost, unpack(def.line))
            if line.mark then line.mark:SetWidth(C.MARK_W * k) end
        end
    end

    function self.SetLive(on)
        self.live = on
        if on then
            self.sampling, self.stopped = false, false
            if t.S and t.S.mode == "run" then SetFill(t.S.channeling and 1 or 0); Paint() end
        end
        Refresh()
    end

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
        WriteName(text, WHITE)
    end
    function tabName.GetStringWidth() return members.tabName:GetStringWidth() end
    function timer.SetText(_, text)
        members.timer:SetText(text)
        time:SetText("")
    end
    -- What is left. In a run the writer hands over plain numbers: elapsed (a channel: remaining) and the total.
    function timer.SetFormattedText(_, fmt, a, b)
        members.timer:SetFormattedText(fmt, a, b)
        local S = t.S
        if S and S.mode == "run" then
            time:SetFormattedText("%.1f", S.channeling and a or b - a)
            return
        end
        local d = S and S.activeDuration
        if d and pcall(function() time:SetFormattedText("%.1f", d:GetRemainingDuration()) end) then return end
        time:SetText("")
    end
    self.members = {
        icon = icon, tabName = tabName, timer = timer, tabTicks = members.tabTicks,
        onVerdict = function(...)
            Paint()
            self.stopped = true
            WriteName("INTERRUPTED", RED)
            if members.onVerdict then members.onVerdict(...) end
        end,
    }

    function self.SyncSample()
        local want = Gunsight.PlayerLook() ~= "full" and not self.live and type(FS.TargetPreviewOn) == "function"
            and FS.TargetPreviewOn() == true
        if want == self.sampling then return end
        self.sampling = want
        if want then
            self.icon:SetTexture(SAMPLE.icon)
            WriteName(SAMPLE.name, WHITE)
            time:SetText(SAMPLE.left)
            SetFill(SAMPLE.fill)
        elseif not self.live then
            self.icon:SetTexture(nil)
            WriteName("", WHITE)
            time:SetText("")
            for _, strip in ipairs(self.strips) do strip:Hide() end
        end
        Refresh()
    end

    function self.Relook()
        self.Layout()
        self.SyncSample()
        Refresh()
    end

    self.Layout()
    live = self
    PlayerCast.live = self
    return self
end

-- The layout editor's piece: the two looks that are not tied to the cast bar.
local function Movable()
    local look = Gunsight.PlayerLook()
    return live ~= nil and PLACE[look] ~= nil and look or nil
end

local Provider = Kit.MakeProvider(C.looks, PLACE, Movable, function() if live then live.Layout() end end)
PlayerCast.Provider = Provider

-- Core/LayoutEdit.lua loads after this file.
Gunsight.OnReady(function()
    local LE = FS.LayoutEdit
    if not (LE and LE.RegisterPiece) then return end
    LE.RegisterPiece({
        id = "playercast", label = "Your cast", provider = Provider, page = "gunsight", tab = "player", row = Gunsight.YOU_LOOK_KEY,
        hiddenWhen = function() return Movable() == nil end,
    })
end)
