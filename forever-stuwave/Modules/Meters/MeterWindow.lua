-- Forever STUwave: Meters, the windows
-- Our own meter windows in place of the game's, in the chat terminal's look: a near black ground in the cut panel chrome (a one
-- pixel cyan edge that follows the two chamfers), a title bar with a cyan wash and rule, and neon plate rows (the class ramp
-- cropped to the value, a gloss line, a rim, a pink tab on the left edge of the player's own row). Plain frames only: nothing here is secure, and the
-- windows keep working in combat.
--
--   * Any number of windows (MAX_WINDOWS); each is { id, meter, segment, w, h, x, y, min } in the profile's setting
--     meters.windows (the default is one Damage / Current window). The last window cannot be closed: turning the Meters module
--     off is how they all go, so the player is never left with no way back.
--   * The title bar: the meter name and a caret (click: the list of meters), the segment (click: Current, Overall, the saved
--     fights), the fight clock in amber, then + (a new window), - (minimize) and x (close). Drag the title to move the
--     window (any part of the window does), the corner grip to resize it, the padlock to hold it in place; /fsedit places it
--     too (each window is a layout editor piece). Dropped against another window it joins it into one panel ("Snapping" below).
--   * Minimized (cfg.min): the window shrinks to one of four looks that show only the player's own rank and figure for its
--     meter: a plate, a scoreboard, a chase of the player just ahead, or a HUD line (MeterMini.lua). The default look is the
--     profile's (meters.minLook); a window's own pick (cfg.minLook, from its gear) overrides it. A click on a minimized
--     window restores it; it can be dragged and keeps its place.
--   * The rows are a window onto the list: a pool of at most MAX_ROWS row frames shows the part the height has room for, the
--     wheel scrolls it, a thin thumb on the right shows where it is, and the foot reads "12-22 OF 40" and the total. With
--     "Always show my row" (default on) the player's own row sits pinned in the last slot while it is scrolled out of view.
--   * Secret values (MeterData.lua): in combat names, amounts and totals are secret, so a row hands them on to FontString:SetText
--     and SetFormattedText and StatusBar:SetMinMaxValues and SetValue only, through AbbreviateLargeNumbers; nothing here
--     compares, adds or joins one. The class and the own row flag are never secret.
--   * The game's meter being unavailable shows one row with the reason, never an empty window.
--   * The look is the profile's, the same for every window (W.LOOK, set on the Meters page in /fsconfig): the three text sizes,
--     the row height and gap, rank, class icon and fight clock on or off, the opacity of the ground. Each default is the look
--     the windows always had. A change applies at once (Config.OnChange re-seats every window); the values are read at run
--     time, never at file scope, and held to their range. What the right of a row shows (meters.numbers) is a default a
--     window's own pick from its gear overrides; a window with no pick follows the default.
--
-- Module power: m.meters off, nothing starts (the gate is at the foot of this file).

local _, FS = ...

local Theme, Kit, D = FS.Theme, FS.ControlKit, FS.MeterData
if not (Theme and Kit and D and type(_G.CreateFrame) == "function") then return end

local MS, Config, Menu = FS.ModuleSwitch, FS.Config, FS.MeterMenu
local Bind = Theme.Bind or function(t) return t end

local W = {}
FS.MeterWindow = W

-------------------------------------------------------------------------------
-- Settings
-------------------------------------------------------------------------------

W.SETTING_PIN = {
    key = "meters.pinMine", default = true, label = "Always show my row",
    tip = "Keeps your own row at the bottom of a meter window while the list is scrolled past it.",
}
W.SETTING_LIST = {
    key = "meters.windows", label = "Meter windows",
    default = { { id = 1, meter = "damage", segment = "current", w = 262, h = 208 } },
}
-- What the right of a row shows, for every window that has not picked its own from its gear.
W.SETTING_NUMBERS = {
    key = "meters.numbers", default = "both", label = "Show on the right",
    tip = "What the right of each row shows: both figures, only the total, or only the per second figure. A window's own pick "
        .. "from its gear overrides this for that window.",
    options = { { value = "both", text = "Both" }, { value = "total", text = "Total" }, { value = "per", text = "Per second" } },
}
-- How a minimized window looks, for every window that has not picked its own from its gear (the looks are in MeterMini.lua).
W.SETTING_MINLOOK = {
    key = "meters.minLook", default = "plate", label = "Minimized look",
    tip = "How a window looks once you minimize it, showing only your own rank and figure: Plate (a tab with your own row), "
        .. "Scoreboard (a rank badge, a pip for each player and a big figure), Chase (you and the player just ahead) or HUD line "
        .. "(one thin line). Click a minimized window to bring it back. A window's own pick from its gear overrides this "
        .. "for that window.",
    options = { { value = "plate", text = "Plate" }, { value = "scoreboard", text = "Scoreboard" }, { value = "chase", text = "Chase" },
        { value = "hud", text = "HUD line" } },
}
W.SETTING_SNAP = {
    key = "meters.snap", default = true, label = "Snap windows together",
    tip = "Drop a meter window against the edge of another one and the two join into one panel that moves as one. A cyan line "
        .. "shows where it will join. Hold Shift while you drag to pull a window out, or to drop it without joining.",
}
W.SETTING_SNAPDIST = {
    key = "meters.snapDistance", default = 12, min = 4, max = 40, step = 1, label = "Snap distance",
    tip = "How close two edges have to be before they join.",
}
W.SETTING_TIPS = {
    key = "meters.rowTips", default = true, label = "Tooltip on each row",
    tip = "Point at a player out of combat to see their total, share and top spells. Clicking a player lists every spell either way.",
}
W.SETTINGS = { D.SETTING_HIDE, W.SETTING_PIN, W.SETTING_TIPS, W.SETTING_NUMBERS, W.SETTING_MINLOOK, W.SETTING_SNAP, W.SETTING_SNAPDIST }
if Config and Config.RegisterDefault then
    Config.RegisterDefault(W.SETTING_PIN.key, W.SETTING_PIN.default)
    Config.RegisterDefault(W.SETTING_TIPS.key, W.SETTING_TIPS.default)
    Config.RegisterDefault(W.SETTING_LIST.key, W.SETTING_LIST.default)
    Config.RegisterDefault(W.SETTING_NUMBERS.key, W.SETTING_NUMBERS.default)
    Config.RegisterDefault(W.SETTING_MINLOOK.key, W.SETTING_MINLOOK.default)
    Config.RegisterDefault(W.SETTING_SNAP.key, W.SETTING_SNAP.default)
    Config.RegisterDefault(W.SETTING_SNAPDIST.key, W.SETTING_SNAPDIST.default)
end

-------------------------------------------------------------------------------
-- Layout, in physical pixels of the mockup (one mock pixel is one screen pixel)
-------------------------------------------------------------------------------

local LAY = {
    W = 262, H = 208, MIN_W = 150, MIN_H = 88, MAX_W = 700, MAX_H = 1200,
    TITLE_H = 21, SUB_H = 18, TITLE_L = 11, TITLE_R = 7, CARET_W = 8, CARET_H = 4, CARET_GAP = 4, GLYPH = 13, GLYPH_GAP = 2, CLOCK_W = 44,
    PAD_X = 5, PAD_TOP = 4, PAD_BOTTOM = 6, ROW_H = 18, GAP = 2, FOOT_H = 18, FOOT_X = 10,
    RANK_X = 3, RANK_W = 14, ICON = 13, ICON_GAP = 4, NAME_GAP = 5, VAL_R = 6,
    TEXT = 11, FOOT_TEXT = 10, THUMB_W = 3, THUMB_R = 1, GRIP = 14, DOT = 2,
    SEAT_R = 20, SEAT_B = 220, SEAT_STEP = 28, WHEEL = 2, MAX_ROWS = 40, MAX_WINDOWS = 10,
    CUT = 6, LINE_H = 2, MARK_W = 3, WASH_A = 0.16, RULE_A = 0.6, SCAN_TILE = 4,
}
W.LAY = LAY
W.TEST_ID = 900001      -- the test fight's saved fights have ids from here up (MeterTest.lua)

local MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
local SCANLINE = MEDIA .. "scanline.tga"
local FONT = Theme.FONT_MONO

local PINK = Theme.COLOR_HEALTH
local LINE = Theme.COLOR_BAR_BORDER
local MUTED = Theme.COLOR_MUTED
local WHITE = Theme.COLOR_TEXT_WHITE
local VIOLET = Theme.COLOR_BORDER
local AMBER = Theme.COLOR_AMBER
local DIS = Theme.COLOR_CTRL_DIS or { 0.361, 0.329, 0.502, 1 }
local INK = Bind({ 0.039, 0.016, 0.086, 1 }, "COLOR_BAR_TRACK")         -- the plate's ink well
local TERM_BG = Bind({ 0.027, 0.012, 0.102, 0.85 }, "COLOR_BAR_TRACK")   -- the chat terminal's ground
local DEFAULT_RAMP = { { 0.486, 0.227, 0.929 }, { 1, 0.18, 0.592 } }
local CLOCK_FMT = "TOTAL |cffffb648%s|r"

local function Round(v) return math.floor(v + 0.5) end
local function Round2(v) return math.floor(v * 100 + 0.5) / 100 end
local function Clamp(v, lo, hi)
    if v < lo then return lo elseif v > hi then return hi end
    return v
end

local function Iron()
    local m = FS.ThemeMaterials
    return m and type(m.IsIron) == "function" and m.IsIron() or false
end

-------------------------------------------------------------------------------
-- The look (the Meters page's Look tab)
-------------------------------------------------------------------------------

-- One entry per setting. `default` is the look the windows have always had (LAY above and the ground's own alpha), so nothing
-- moves until a slider does; min, max and step are the page's slider and the range a saved value is held to.
W.LOOK = {
    nameSize = { key = "meters.nameSize", default = LAY.TEXT, min = 8, max = 16, step = 1, label = "Name size",
        tip = "The size of the names and the rank numbers." },
    numberSize = { key = "meters.numberSize", default = LAY.TEXT, min = 8, max = 16, step = 1, label = "Number size",
        tip = "The size of the figures at the right of each row." },
    titleSize = { key = "meters.titleSize", default = LAY.TEXT, min = 8, max = 16, step = 1, label = "Title size",
        tip = "The size of the text in the title bar: the meter, the fight and the clock. The bar grows with it." },
    rowHeight = { key = "meters.rowHeight", default = LAY.ROW_H, min = 12, max = 30, step = 1, label = "Row height",
        tip = "How tall each row is. Taller rows leave room for fewer players before the list scrolls." },
    rowGap = { key = "meters.rowGap", default = LAY.GAP, min = 0, max = 8, step = 1, label = "Row gap",
        tip = "The space between one row and the next." },
    rank = { key = "meters.showRank", default = true, label = "Rank numbers",
        tip = "The place number at the left of each row." },
    icon = { key = "meters.showIcon", default = true, label = "Class icon",
        tip = "The class icon beside each name." },
    bgOpacity = { key = "meters.bgOpacity", default = math.floor(TERM_BG[4] * 100 + 0.5), min = 0, max = 100, step = 5,
        label = "Background opacity", tip = "How solid the dark ground behind the rows is. The border, the rows and the text stay solid." },
    clock = { key = "meters.showClock", default = true, label = "Fight clock",
        tip = "The running time of the fight in the title bar." },
}
if Config and Config.RegisterDefault then
    for _, def in pairs(W.LOOK) do Config.RegisterDefault(def.key, def.default) end
end

local function CleanNumbers(v)
    if v == "both" or v == "total" or v == "per" then return v end
    return nil
end

local function CleanMinLook(v)
    if v == "plate" or v == "scoreboard" or v == "chase" or v == "hud" then return v end
    return nil
end

-- The settings as the windows use them: numbers held to their range, anything else (a hand edit, an old file) read as the
-- default. Read when the module starts and again on every change, so a window never reads the profile while it paints.
local look
local function ReadLook()
    local out = {}
    for name, def in pairs(W.LOOK) do
        local v = Config and Config.Get(def.key)
        if def.min then
            if type(v) ~= "number" or v ~= v then v = def.default end
            out[name] = Clamp(Round(v), def.min, def.max)
        else
            if type(v) ~= "boolean" then v = def.default end
            out[name] = v
        end
    end
    out.numbers = CleanNumbers(Config and Config.Get(W.SETTING_NUMBERS.key)) or W.SETTING_NUMBERS.default
    out.minLook = CleanMinLook(Config and Config.Get(W.SETTING_MINLOOK.key)) or W.SETTING_MINLOOK.default
    look = out
    return out
end
local function Look() return look or ReadLook() end
function W.Look() return ReadLook() end

-- What follows from the text sizes and the row height, in pixels of the mockup.
local function TitleH(size) return math.max(LAY.TITLE_H, size + LAY.TITLE_H - LAY.TEXT) end
local function GlyphSize(size) return math.max(LAY.GLYPH, size + LAY.GLYPH - LAY.TEXT) end
local function ClockW(size) return Round(LAY.CLOCK_W * math.max(size, LAY.TEXT) / LAY.TEXT) end
local function RankW(size) return Round(LAY.RANK_W * size / LAY.TEXT) end
local function IconSize(rowH) return Clamp(LAY.ICON + rowH - LAY.ROW_H, 7, 40) end

-- The chamfer of the title bar's top left corner and the fill triangle that follows it (the skin's own cut corner).
local function CutCorner()
    local c = Theme.SnapCut and Theme.SnapCut(LAY.CUT) or 0
    if c > 0 and Theme.IsShaped and Theme.IsShaped() and Theme.CornerCut then c = Theme.CornerCut("TOPLEFT", c) end
    local path = c > 0 and Theme.FILL_CUT_TEXTURES and Theme.FILL_CUT_TEXTURES[c]
    return c, path
end

local function Tex(host, layer, sub, color, alpha)
    local t = host:CreateTexture(nil, layer, nil, sub)
    t:SetColorTexture(color[1], color[2], color[3], alpha or color[4] or 1)
    Kit.Snap(t)
    return t
end

-- Seats `obj` from the top of `host`: l and r pixels in from the sides, `top` down, h tall.
local function Span(obj, host, l, top, r, h)
    local k = Kit.LAYOUT_SCALE / Kit.Ppu(host)
    obj:ClearAllPoints()
    obj:SetPoint("TOPLEFT", host, "TOPLEFT", l * k, -top * k)
    obj:SetPoint("TOPRIGHT", host, "TOPRIGHT", -r * k, -top * k)
    obj:SetHeight(h * k)
end

-- Row text: the mono face with a one pixel outline (the plate sits behind it), re-sized when the pixel scale changes.
local faces = setmetatable({}, { __mode = "k" })

local function Face(fs)
    local f = faces[fs]
    if f then Theme.SetFontChecked(fs, FONT, f.px * Kit.LAYOUT_SCALE / Kit.Ppu(f.host), "OUTLINE") end
end

-- Sets a row text to a new size (nothing happens while it already has it).
local function Resize(fs, px)
    local f = faces[fs]
    if f and f.px ~= px then
        f.px = px
        Face(fs)
    end
end

local function Text(host, px, color, justify)
    local fs = host:CreateFontString(nil, "OVERLAY")
    faces[fs] = { px = px, host = host }
    Face(fs)
    if fs.SetWordWrap then fs:SetWordWrap(false) end
    fs:SetJustifyH(justify or "LEFT")
    fs:SetTextColor(color[1], color[2], color[3], color[4] or 1)
    fs:SetText("")
    return fs
end

local function RampOf(class)
    local skin = FS.DamageMeterSkin
    local ramps = skin and skin.RAMPS
    return class and ramps and ramps[class] or DEFAULT_RAMP
end

local function AtlasKnown(name)
    local api = _G.C_Texture
    if type(api) ~= "table" or type(api.GetAtlasInfo) ~= "function" then return true end
    local ok, info = pcall(api.GetAtlasInfo, name)
    return ok and info ~= nil
end

local function Tip(button, text)
    button:SetScript("OnEnter", function(self)
        if self.glyph then Kit.Recolor(self.glyph, Kit.HOT) end
        local tip = _G.GameTooltip
        if tip and tip.SetOwner then
            tip:SetOwner(self, "ANCHOR_BOTTOM")
            tip:SetText(type(text) == "function" and text() or text)
            tip:Show()
        end
    end)
    button:SetScript("OnLeave", function(self)
        if self.glyph then Kit.Recolor(self.glyph, MUTED) end
        local tip = _G.GameTooltip
        if tip and tip.Hide then tip:Hide() end
    end)
end

-- The width a text needs, in the host's pixels. A text seated at a width answers with the cut width ("..."), so the seat's
-- width comes off first; the caller seats it again.
local function TextWidth(fs, host)
    fs:SetWidth(0)
    return Round(fs:GetStringWidth() * Kit.Ppu(host))
end

local function PinWanted()
    return not Config or Config.Get(W.SETTING_PIN.key) ~= false
end

-- What MeterMini.lua (the minimized looks) draws with: the same helpers and colours as the rows, so a look is made of the same
-- parts as the window it stands in for.
W.Shared = {
    Text = Text, Tex = Tex, Resize = Resize, Tip = Tip, Look = Look, Round = Round, Clamp = Clamp, CutCorner = CutCorner,
    Iron = Iron, RampOf = RampOf, TextWidth = TextWidth,
    PINK = PINK, LINE = LINE, MUTED = MUTED, WHITE = WHITE, AMBER = AMBER, INK = INK,
}

-- The look of a minimized window (MeterMini.lua loads after this file; nil until it has).
local function Mini() return FS.MeterMini end

-------------------------------------------------------------------------------
-- The window object
-------------------------------------------------------------------------------

local Win = {}
Win.__index = Win

local windows, cache, order = {}, {}, {}   -- live by id, built by id (a closed window's frame is reused), live ids ascending
local saving = false

function W.Count() return #order end
function W.Get(id) return windows[id] end

-- The live windows, lowest id first.
function W.List()
    local list = {}
    for i, id in ipairs(order) do list[i] = windows[id] end
    return list
end

function W.Save()
    local list = {}
    for _, win in ipairs(W.List()) do
        local c = win.cfg
        list[#list + 1] = { id = win.id, meter = c.meter, segment = c.segment, w = c.w, h = c.h, x = c.x, y = c.y, min = c.min or nil,
            numbers = c.numbers, minLook = c.minLook, locked = c.locked or nil, group = c.group, at = c.at, axis = c.axis }
    end
    if not Config or not Config.Set then return end
    saving = true
    Config.Set(W.SETTING_LIST.key, list)
    saving = false
end

-- Every meter window and group panel is a child of one frame over the whole screen, so showing or hiding all of them is one call
-- and no window's own state changes. Hidden, nothing is read or painted; coming back reads everything again.
W.SETTING_SHOWN = { key = "meters.shown", default = true, label = "Show the meter windows",
    tip = "Hides or shows every meter window at once. The crossed swords key in the micro menu and /fsmeters do the same." }
W.SETTING_KEY = { key = "meters.microKey", default = true, label = "Key in the micro menu",
    tip = "A crossed swords key at the end of the micro menu hides and shows the meter windows." }
for _, def in ipairs({ W.SETTING_SHOWN, W.SETTING_KEY }) do
    if Config and Config.RegisterDefault then Config.RegisterDefault(def.key, def.default) end
end

local stage
function W.Shown() return not (Config and Config.Get and Config.Get(W.SETTING_SHOWN.key) == false) end

function W.Stage()
    if stage then return stage end
    stage = _G.CreateFrame("Frame", "ForeverSTUwaveMeters", _G.UIParent)
    stage:SetAllPoints(_G.UIParent)
    if stage.EnableMouse then stage:EnableMouse(false) end
    return stage
end

function W.ApplyShown()
    local on = W.Shown()
    W.Stage():SetShown(on)
    if on then W.RefreshAll() elseif FS.MeterMenu and FS.MeterMenu.IsOpen() then FS.MeterMenu.Close() end
end

function W.SetShown(on)
    if Config and Config.Set then Config.Set(W.SETTING_SHOWN.key, on == true) end
    W.ApplyShown()
end

function W.Toggle() W.SetShown(not W.Shown()) end

function W.RefreshAll()
    for _, win in ipairs(W.List()) do win:Refresh() end
end

-- The look settings changed (or another profile came in): read them again and lay every window out from them.
function W.ApplyLook()
    ReadLook()
    for _, win in ipairs(W.List()) do win:ApplyLook() end
end

-- Puts every window back in its default seat (size, meter and segment stay); answers how many it moved.
function W.ResetPositions()
    local list = W.List()
    if #list == 0 then return 0 end
    for _, win in ipairs(list) do
        win.cfg.x, win.cfg.y = nil, nil
        win.cfg.group, win.cfg.at, win.cfg.axis = nil, nil, nil
    end
    W.Regroup()
    W.Save()
    return #list
end

-- ---- the frame ---------------------------------------------------------------------------------------------------------

-- The padlock, the chain and the gear, in rects { x, y, w, h } on a 13 pixel box (drawn: the mono face has none of them). The padlock's third
-- rect is the leg of the shackle that is up while it is open.
local LOCK_ART = { { 4, 1, 5, 1 }, { 3, 2, 1, 4 }, { 9, 2, 1, 4 }, { 2, 6, 9, 5 } }
local LOCK_LEG = 3
-- The empty window's mark, a small bar chart: the height of each bar, and the room under it.
local MARK = { 7, 13, 10, 16 }
local MARK_W, MARK_GAP, MARK_H, MARK_ROOM = 4, 2, 16, 7
local CHAIN_ART = { { 1, 4, 5, 1 }, { 1, 8, 5, 1 }, { 0, 5, 1, 3 }, { 7, 4, 5, 1 }, { 7, 8, 5, 1 }, { 12, 5, 1, 3 }, { 4, 6, 5, 1 } }
local GEAR_ART = {
    { 5, 1, 3, 1 }, { 2, 2, 2, 1 }, { 5, 2, 3, 1 }, { 9, 2, 2, 1 }, { 2, 3, 9, 1 }, { 3, 4, 3, 1 },
    { 7, 4, 3, 1 }, { 1, 5, 4, 1 }, { 8, 5, 4, 1 }, { 1, 6, 3, 1 }, { 9, 6, 3, 1 }, { 1, 7, 4, 1 },
    { 8, 7, 4, 1 }, { 3, 8, 3, 1 }, { 7, 8, 3, 1 }, { 2, 9, 9, 1 }, { 2, 10, 2, 1 }, { 5, 10, 3, 1 },
    { 9, 10, 2, 1 }, { 5, 11, 3, 1 },
}

function Win:Build()
    local id, ui = self.id, {}
    self.ui, self.rows = ui, {}
    local f = _G.CreateFrame("Frame", "ForeverSTUwaveMeter" .. id, W.Stage())
    self.frame = f
    f:SetFrameStrata("MEDIUM")
    f:SetFrameLevel(5)   -- over the panel of a group (level 1)
    f:SetClampedToScreen(true)
    f:SetMovable(true)
    f:SetResizable(true)
    f:EnableMouse(true)
    f:EnableMouseWheel(true)
    f:SetScript("OnMouseWheel", function(_, delta) self:ScrollBy(delta > 0 and -LAY.WHEEL or LAY.WHEEL) end)
    f:SetScript("OnSizeChanged", function(_, w, h)
        if not self.sizing or type(w) ~= "number" then return end
        local ppu = Kit.Ppu(f)
        self.cfg.w = Clamp(Round(w * ppu), LAY.MIN_W, LAY.MAX_W)
        self.cfg.h = Clamp(Round(h * ppu), LAY.MIN_H, LAY.MAX_H)
        self:Layout(true)
        W.MatchGroup(self)
    end)
    self:Draggable(f)

    -- the ground, the cut edge and its glow; then the title bar's wash and rule, stepped in along the top left chamfer
    local fill, glow, border = Theme.AddPanelChrome(f, { fillColor = TERM_BG, accent = Kit.HOT, glowAlpha = Iron() and 0 or nil })
    ui.fill = fill
    ui.chrome = { fill, glow, border }   -- the box: the HUD line look puts it down
    if Iron() and f.GetRegions then      -- the iron plates lay more pieces over it (rim, frame line, corners): they go with the box
        ui.chrome = {}
        for _, r in ipairs({ f:GetRegions() }) do if r:IsShown() then ui.chrome[#ui.chrome + 1] = r end end
    end
    ui.titleSize = LAY.TEXT
    local c, tri = CutCorner()
    ui.cut = c
    local wash = {}
    if Iron() then
        wash.band = Tex(f, "BACKGROUND", 2, Kit.HOT, LAY.WASH_A)
    else
        if tri then
            wash.tri = f:CreateTexture(nil, "BACKGROUND", nil, 2)
            wash.tri:SetTexture(tri)
            wash.tri:SetVertexColor(Kit.HOT[1], Kit.HOT[2], Kit.HOT[3], LAY.WASH_A)
            wash.tri:SetTexCoord(0, c / 16, 0, c / 16)
            wash.run = Tex(f, "BACKGROUND", 2, Kit.HOT, LAY.WASH_A)
        else
            ui.cut = 0
        end
        wash.band = Tex(f, "BACKGROUND", 2, Kit.HOT, LAY.WASH_A)
    end
    wash.rule = Tex(f, "BACKGROUND", 3, Kit.HOT, LAY.RULE_A)
    ui.wash = wash
    ui.seam = Tex(f, "ARTWORK", 0, VIOLET, 0.8)   -- between two joined windows

    -- the title bar: the drag handle and the holder of the buttons
    local tb = _G.CreateFrame("Frame", nil, f)
    ui.titleBar = tb
    tb:EnableMouse(true)
    self:Draggable(tb)

    ui.typeBtn = _G.CreateFrame("Button", nil, tb)
    ui.typeBtn:SetScript("OnClick", function() if not self:WasDrag() then self:OpenTypeMenu() end end)
    self:Draggable(ui.typeBtn)
    ui.title = Kit.Label(ui.typeBtn, "", LAY.TEXT, Kit.HOT)
    ui.title:SetJustifyH("LEFT")
    ui.caret = {}
    for i = 1, LAY.CARET_H do
        ui.caret[i] = Kit.Rect(ui.typeBtn, 0, 0, LAY.CARET_W - 2 * (i - 1), 1, Kit.HOT, 1, "OVERLAY", 1)
    end
    ui.segBtn = _G.CreateFrame("Button", nil, tb)
    ui.segBtn:SetScript("OnClick", function() if not self:WasDrag() then self:OpenSegmentMenu() end end)
    self:Draggable(ui.segBtn)
    ui.segment = Kit.Label(ui.segBtn, "", LAY.TEXT, MUTED)
    ui.segment:SetJustifyH("LEFT")
    ui.clock = Kit.Label(tb, "", LAY.TEXT, AMBER)
    ui.clock:SetJustifyH("RIGHT")

    local function Glyph(key, char, tip, onClick)
        local b = _G.CreateFrame("Button", nil, tb)
        b.glyph = Kit.Label(b, char, LAY.TEXT, MUTED)
        b.glyph:ClearAllPoints()
        b.glyph:SetPoint("CENTER", b, "CENTER", 0, 0)
        b:SetScript("OnClick", onClick)
        Tip(b, tip)
        ui[key] = b
    end
    Glyph("gear", "", "Window options", function() self:OpenOptions() end)
    Glyph("min", "-", "Minimize", function() self:SetMinimized(not self.cfg.min) end)
    Glyph("close", "x", "Close", function() W.Close(self.id) end)
    Glyph("lock", "", function()
        return self.cfg.locked and "Locked. Click to unlock." or "Unlocked: drag the window to move it. Click to lock."
    end, function() self:SetLocked(not self.cfg.locked) end)
    Glyph("chain", "", "Unsnap this window (or drag it with Shift held)", function() W.Unlink(self) end)
    ui.lockArt, ui.chainArt, ui.gearArt = {}, {}, {}
    for i, r in ipairs(GEAR_ART) do ui.gearArt[i] = Kit.Rect(ui.gear, r[1], r[2], r[3], r[4], MUTED, 1, "OVERLAY", 1) end
    for i, r in ipairs(LOCK_ART) do ui.lockArt[i] = Kit.Rect(ui.lock, r[1], r[2], r[3], r[4], MUTED, 1, "OVERLAY", 1) end
    for i, r in ipairs(CHAIN_ART) do ui.chainArt[i] = Kit.Rect(ui.chain, r[1], r[2], r[3], r[4], Kit.HOT, 1, "OVERLAY", 1) end

    -- the body: rows, thumb, foot
    local body = _G.CreateFrame("Frame", nil, f)
    ui.body = body
    ui.scan = body:CreateTexture(nil, "BORDER", nil, -8)
    ui.scan:SetTexture(SCANLINE, "REPEAT", "REPEAT")
    ui.scan:SetAlpha(Theme.FxA and Theme.FxA("scan", 0.4) or 0.4)
    -- nothing to list: a small mark over a short line saying why
    ui.mark = {}
    for i in ipairs(MARK) do ui.mark[i] = Tex(body, "ARTWORK", 0, VIOLET, 1) end
    ui.empty = Text(body, Look().nameSize, MUTED, "CENTER")
    if ui.empty.SetWordWrap then ui.empty:SetWordWrap(true) end      -- the game's own reasons can be long
    ui.footRule = Tex(body, "ARTWORK", 0, LINE, 1)
    ui.footL = Kit.Label(body, "", LAY.FOOT_TEXT, MUTED)
    ui.footL:SetJustifyH("LEFT")
    ui.footR = Kit.Label(body, "", LAY.FOOT_TEXT, MUTED)
    ui.footR:SetJustifyH("RIGHT")
    ui.track = Tex(body, "ARTWORK", 1, INK, 1)
    ui.thumb = Tex(body, "ARTWORK", 2, Kit.HOT, 0.9)

    -- the corner grip
    local grip = _G.CreateFrame("Button", nil, f)
    ui.grip = grip
    ui.dots = {}
    for i, p in ipairs({ { 9, 9 }, { 5, 9 }, { 9, 5 } }) do
        ui.dots[i] = Kit.Rect(grip, p[1], p[2], LAY.DOT, LAY.DOT, DIS, 1, "OVERLAY", 1)
    end
    grip:SetScript("OnMouseDown", function(_, button)
        if button ~= "LeftButton" or self.cfg.locked then return end
        self:Pin()
        self.sizing = true
        f:StartSizing("BOTTOMRIGHT")
    end)
    grip:SetScript("OnMouseUp", function()
        if not self.sizing then return end
        f:StopMovingOrSizing()
        self.sizing = nil
        self:AfterSize()
    end)

    self.pinned = self:ListRow()
end

-- A row of the list: it drags the window like the rest of it, and a click goes into the player's spells (or back out).
function Win:ListRow()
    local row = self:NewRow()
    row:EnableMouse(true)
    self:Draggable(row)
    row.hover = Tex(row.bar, "OVERLAY", 5, WHITE, 0.12)
    row.hover:SetAllPoints(row)
    row.hover:Hide()
    row:SetScript("OnMouseUp", function() if not self:WasDrag() then self:RowClick(row) end end)
    row:SetScript("OnEnter", function() self:RowEnter(row) end)
    row:SetScript("OnLeave", function() self:RowLeave(row) end)
    row:SetScript("OnHide", function() self:RowLeave(row) end)
    return row
end

-- One row frame (in the window's body unless a parent is given): the ink well and rim, the bar (a dark class tint with a
-- bright class line along the foot of its fill), rank, icon, name, value.
function Win:NewRow(parent)
    local row = _G.CreateFrame("Frame", nil, parent or self.ui.body)
    row:EnableMouse(false)
    row.bg = Tex(row, "BACKGROUND", 0, INK, 1)
    row.bg:SetAllPoints(row)
    row.rim = {}
    for i = 1, 4 do row.rim[i] = Kit.Rect(row, 0, 0, 1, 1, LINE, 1, "OVERLAY", -2) end
    row.bar = _G.CreateFrame("StatusBar", nil, row)
    row.bar:SetStatusBarTexture(Theme.FLAT_TEXTURE)
    local fill = row.bar:GetStatusBarTexture()
    local k = Kit.LAYOUT_SCALE / Kit.Ppu(row)
    row.line = Tex(row.bar, "OVERLAY", -4, WHITE, 1)
    row.line:SetPoint("BOTTOMLEFT", fill, "BOTTOMLEFT", 0, 0)
    row.line:SetPoint("BOTTOMRIGHT", fill, "BOTTOMRIGHT", 0, 0)
    row.line:SetHeight(LAY.LINE_H * k)
    -- your own row's mark: a tab over the left edge, clear of the text
    row.mark = Kit.Rect(row.bar, -1, -1, LAY.MARK_W, 1, PINK, 1, "OVERLAY", 2)
    row.mark:Hide()
    local l = Look()
    row.rank = Text(row.bar, l.nameSize, WHITE, "LEFT")
    row.icon = row.bar:CreateTexture(nil, "OVERLAY", nil, 1)
    row.name = Text(row.bar, l.nameSize, WHITE, "LEFT")
    row.value = Text(row.bar, l.numberSize, WHITE, "RIGHT")
    row.shown = false
    row:Hide()
    return row
end

-- Seats a row frame in `host`, (x, y) pixels from its top left, `inner` wide and rowH tall. o: rank (the rank column takes
-- room), rankW (its width), icon (the icon column takes room), size (the name's text size), tail (a text between the name and
-- the figures, which the name gives way to).
function Win:PlaceRow(row, host, x0, y, inner, rowH, o)
    Kit.Place(row, host, x0, y, inner, rowH)
    Kit.Move(row.rim[1], 0, 0, inner, 1)
    Kit.Move(row.rim[2], 0, rowH - 1, inner, 1)
    Kit.Move(row.rim[3], 0, 0, 1, rowH)
    Kit.Move(row.rim[4], inner - 1, 0, 1, rowH)
    local bw, bh = inner - 2, rowH - 2
    Kit.Place(row.bar, row, 1, 1, bw, bh)
    Kit.Move(row.mark, -1, -1, LAY.MARK_W, rowH)
    row.barW, row.barH, row.tickAt = bw, bh, nil
    -- the rank, the icon and the name in a line: each takes its room only while it is shown
    local x = LAY.RANK_X
    local textH = math.max(bh - 2, o.size + 2)
    Kit.Place(row.rank, row.bar, x, math.floor((bh - textH) / 2), o.rankW, textH)
    if o.rank then x = x + o.rankW + LAY.ICON_GAP end
    local icon = IconSize(rowH)
    Kit.Place(row.icon, row.bar, x, math.floor((bh - icon) / 2), icon, icon)
    if o.icon then x = x + icon + LAY.NAME_GAP end
    -- the figures take the width their text needs (never cut, secret text included: the client sizes it), the name the rest
    local k = Kit.U(row.bar, 1)
    row.value:ClearAllPoints()
    row.value:SetPoint("RIGHT", row.bar, "RIGHT", -LAY.VAL_R * k, 0)
    if row.value.SetWidth then row.value:SetWidth(0) end
    row.name:ClearAllPoints()
    row.name:SetPoint("LEFT", row.bar, "LEFT", x * k, 0)
    local tail = row.value
    if o.tail then
        o.tail:ClearAllPoints()
        o.tail:SetPoint("RIGHT", row.value, "LEFT", -LAY.NAME_GAP * k, 0)
        if o.tail.SetWidth then o.tail:SetWidth(0) end
        tail = o.tail
    end
    row.name:SetPoint("RIGHT", tail, "LEFT", -LAY.NAME_GAP * k, 0)
    row.name:SetHeight(textH * k)
end

-- Lays one row out at slot i (1 is the top) for a window `w` pixels wide, from the look: the row's height and gap, whether the
-- rank and the icon take room, the text sizes.
function Win:SeatRow(row, slot, w)
    local l = Look()
    local y = LAY.PAD_TOP + (slot - 1) * (l.rowHeight + l.rowGap)
    self:PlaceRow(row, self.ui.body, LAY.PAD_X, y, w - 2 * LAY.PAD_X, l.rowHeight,
        { rank = l.rank, rankW = RankW(l.nameSize), icon = l.icon, size = l.nameSize })
    row.laid = w .. ":" .. slot
end

-- Every text of one row at the sizes the look gives it.
function Win:SizeRow(row)
    local l = Look()
    Resize(row.rank, l.nameSize)
    Resize(row.name, l.nameSize)
    Resize(row.value, l.numberSize)
end

-- ---- geometry ----------------------------------------------------------------------------------------------------------

-- (a window joined under another has a slim header)
function Win:TitleHeight()
    local size = Look().titleSize
    if self:Under() then return size + LAY.SUB_H - LAY.TEXT end
    local mats = FS.ThemeMaterials
    return TitleH(size) + (mats and mats.IsIron and Theme.materialsId == "classic" and 4 or 0)   -- Classic's rim is the widest: the title clears it
end

-- The window hangs under another one of its group.
function Win:Under() return self.prev ~= nil and self.cfg.axis ~= "h" end

-- The height the window stands at now, in pixels.
function Win:Height() return self:IsMini() and Mini().Height(self:MinLook(), self) or self.cfg.h end

-- The height of the part of the window under the title bar, in pixels.
function Win:BodyHeight() return self.cfg.h - self:TitleHeight() end

-- How many rows the height has room for (the pool never holds more than MAX_ROWS).
function Win:VisibleRows()
    local l = Look()
    local avail = self:BodyHeight() - LAY.PAD_TOP - LAY.FOOT_H - LAY.PAD_BOTTOM
    return Clamp(math.floor((avail + l.rowGap) / (l.rowHeight + l.rowGap)), 1, LAY.MAX_ROWS)
end

-- How many of those hold the list: one goes to the pinned own row while the list has scrolled off it.
function Win:ListSlots() return self.slots or self:VisibleRows() end
function Win:MaxOffset() return self.maxOffset or 0 end

-- ---- moving ------------------------------------------------------------------------------------------------------------

-- Makes a piece of the window a handle: the whole window drags from it, title texts included.
function Win:Draggable(piece)
    piece:RegisterForDrag("LeftButton")
    piece:SetScript("OnMouseDown", function() self.dragged = false end)
    piece:SetScript("OnDragStart", function() self:StartDrag() end)
    piece:SetScript("OnDragStop", function() self:StopDrag() end)
end

-- True once after a drag: the click that ends one is not a click.
function Win:WasDrag()
    local was = self.dragged
    self.dragged = false
    return was == true
end

local function ShiftDown() return type(_G.IsShiftKeyDown) == "function" and _G.IsShiftKeyDown() == true end

-- A joined window takes its whole group along (the others hang off the first one, so that one is what moves). Shift pulls the
-- window out first. A locked one stays.
function Win:StartDrag()
    self.dragged = true
    if self.cfg.locked then return end
    if self.cfg.group and ShiftDown() then W.Unlink(self, true) end
    local head = W.Members(self)[1]
    self.moving = head
    head:Pin()
    head.frame:StartMoving()
    W.WatchSnap(head)
end

function Win:StopDrag()
    local head = self.moving
    if not head then return end
    self.moving = nil
    head.frame:StopMovingOrSizing()
    head:Layout()
    W.WatchSnap(nil)
    local target, side = W.FindSnap(head)
    head:SavePosition()
    if target then W.Link(head, target, side) end
end

function Win:SetLocked(on)
    for _, win in ipairs(W.Members(self)) do
        win.cfg.locked = on and true or nil
        win:PaintLock()
    end
    W.Save()
end

function Win:PaintLock()
    local ui, locked = self.ui, self.cfg.locked == true
    local c = locked and Kit.HOT or MUTED
    for i, r in ipairs(ui.lockArt) do
        r:SetColorTexture(c[1], c[2], c[3], 1)
        r:SetShown(locked or i ~= LOCK_LEG)
    end
    ui.grip:SetShown(not locked and not self:IsMini())
    self:SeatTotal()
end

-- The total at the foot's right end, clear of the grip's dots while the grip shows.
function Win:SeatTotal()
    local ui = self.ui
    local inset = ui.grip:IsShown() and LAY.GRIP + 2 or LAY.FOOT_X
    Kit.Place(ui.footR, ui.body, -inset, self:BodyHeight() - LAY.FOOT_H + 4, math.floor(self.cfg.w / 2) - inset, LAY.FOOT_TEXT + 2,
        "TOPRIGHT", "TOPRIGHT")
end

function Win:Seat()
    local f, cfg = self.frame, self.cfg
    f:ClearAllPoints()
    -- a joined window hangs from the top left of the one before it, at the size that one is laid out to: the group's panel adds up
    -- the same numbers, so the windows cannot drift off it when a frame stands at another size
    local prev = self.prev
    if prev then
        local row = cfg.axis == "h"
        f:SetPoint("TOPLEFT", prev.frame, "TOPLEFT", row and Kit.U(f, prev.cfg.w) or 0, row and 0 or -Kit.U(f, prev:Height()))
        return
    end
    if type(cfg.x) == "number" and type(cfg.y) == "number" then
        f:SetPoint("TOPLEFT", _G.UIParent, "TOPLEFT", cfg.x, cfg.y)
    else
        local n = self.id - 1
        f:SetPoint("BOTTOMRIGHT", _G.UIParent, "BOTTOMRIGHT", -Kit.U(f, LAY.SEAT_R + LAY.SEAT_STEP * n), Kit.U(f, LAY.SEAT_B + LAY.SEAT_STEP * n))
    end
end

-- Anchors the window by its top left corner where it stands now (before the engine moves or sizes it).
function Win:Pin()
    local f = self.frame
    local left, top = f:GetLeft(), f:GetTop()
    if not (left and top) then return end
    f:ClearAllPoints()
    f:SetPoint("TOPLEFT", _G.UIParent, "BOTTOMLEFT", left, top)
end

function Win:SavePosition()
    if self.prev then
        self:Seat()
        W.Save()
        return
    end
    local f = self.frame
    local left, top = f:GetLeft(), f:GetTop()
    if not (left and top) then return end
    self.cfg.x = Round2(left - _G.UIParent:GetLeft())
    self.cfg.y = Round2(top - _G.UIParent:GetTop())
    self:Seat()
    W.Save()
end

function Win:AfterSize()
    local f = self.frame
    local ppu = Kit.Ppu(f)
    self.cfg.w = Clamp(Round(f:GetWidth() * ppu), LAY.MIN_W, LAY.MAX_W)
    self.cfg.h = Clamp(Round(f:GetHeight() * ppu), LAY.MIN_H, LAY.MAX_H)
    self:Layout()
    self:Refresh()
    W.MatchGroup(self)
    self:SavePosition()
end

function Win:SetSize(w, h)
    self.cfg.w = Clamp(Round(w), LAY.MIN_W, LAY.MAX_W)
    self.cfg.h = Clamp(Round(h), LAY.MIN_H, LAY.MAX_H)
    self:Layout()
    self:Refresh()
    W.MatchGroup(self)
    W.Save()
end

-- Lays the frame and everything on it out from cfg (skipSize: the engine is sizing the frame itself right now).
function Win:Layout(skipSize)
    local f, cfg, ui = self.frame, self.cfg, self.ui
    local tbh = self:TitleHeight()
    local mini = self:IsMini()
    local w, h = cfg.w, self:Height()
    -- a minimized look is lower than the smallest full window, and the engine may hold a frame to its bounds after a drag
    if f.SetResizeBounds then
        f:SetResizeBounds(Kit.U(f, LAY.MIN_W), Kit.U(f, math.min(LAY.MIN_H, h)), Kit.U(f, LAY.MAX_W), Kit.U(f, LAY.MAX_H))
    end
    if not skipSize then f:SetSize(Kit.U(f, w), Kit.U(f, h)) end
    local c, wash = ui.cut, ui.wash
    self:SizeTitle()
    self:PaintGround()
    self:ShowChrome(true)
    if cfg.group then W.LayPanel(cfg.group) end
    local under, inner = self:Under(), self.prev ~= nil
    if inner and cfg.axis == "h" then
        Kit.Place(ui.seam, f, 0, 4, 1, h - 8)
    elseif inner then
        Span(ui.seam, f, 6, 0, 6, 1)
    end
    ui.seam:SetShown(inner)
    if Iron() then
        local mats = FS.ThemeMaterials
        local px, py = mats.IronPad(f, 0, 8), mats.IronPad(f, 0, 5)
        Span(wash.band, f, px, py, px, tbh - 1 - py)
        Span(wash.rule, f, px, tbh - 1, px, 1)
    else
        if wash.tri then
            Kit.Place(wash.tri, f, 0, 0, c, c)
            Span(wash.run, f, inner and 0 or c, 0, 0, c)
        end
        Span(wash.band, f, 0, c, 0, tbh - 1 - c)
        Span(wash.rule, f, 1, tbh - 1, 1, 1)
    end
    Span(ui.titleBar, f, 0, 0, 0, tbh)
    self:LayoutTitle()
    -- a minimized window is its look alone: the title bar, its wash, the rows and the grip are down
    ui.titleBar:SetShown(not mini)
    for _, piece in pairs(wash) do piece:SetShown(not mini and not under) end
    if wash.tri and inner then wash.tri:Hide() end
    ui.body:SetShown(not mini)
    self:PaintLock()
    if mini then
        Mini().Layout(self)
        return
    elseif Mini() then
        Mini().Leave(self)
    end

    local bodyH = self:BodyHeight()
    Span(ui.body, f, 0, tbh, 0, bodyH)
    Span(ui.scan, ui.body, 1, 0, 1, math.max(1, bodyH - c))
    ui.scan:SetTexCoord(0, (w - 2) / LAY.SCAN_TILE, 0, math.max(1, bodyH - c) / LAY.SCAN_TILE)
    Span(ui.footRule, ui.body, 0, bodyH - LAY.FOOT_H, 0, 1)
    Kit.Place(ui.footL, ui.body, LAY.FOOT_X, bodyH - LAY.FOOT_H + 4, math.floor(w / 2) - LAY.FOOT_X, LAY.FOOT_TEXT + 2)
    self:SeatTotal()
    Kit.Place(ui.grip, f, 0, 0, LAY.GRIP, LAY.GRIP, "BOTTOMRIGHT", "BOTTOMRIGHT")
    for _, row in ipairs(self.rows) do row.laid = nil end
    self.pinned.laid = nil
    if self.data then self:Paint() end
end

-- The window's own box: down while it is part of a group (the group's panel stands in for it).
function Win:ShowChrome(on)
    for _, piece in ipairs(self.ui.chrome) do piece:SetShown(on and self.cfg.group == nil) end
end

-- The title bar's texts at the title size (nothing happens while they already have it).
function Win:SizeTitle()
    local ui, size = self.ui, Look().titleSize
    if ui.titleSize == size or not Kit.RestyleLabel then return end
    ui.titleSize = size
    Kit.RestyleLabel(ui.title, ui.typeBtn, size, Kit.HOT)
    Kit.RestyleLabel(ui.segment, ui.segBtn, size, MUTED)
    Kit.RestyleLabel(ui.clock, ui.titleBar, size, AMBER)
    for _, key in ipairs({ "min", "close" }) do Kit.RestyleLabel(ui[key].glyph, ui[key], size, MUTED) end
end

-- The ground's opacity: the alpha of its fill (the colour stays the theme's).
function Win:PaintGround()
    local fill = self.ui.fill
    if fill and fill.SetVertexColor then
        fill:SetVertexColor(TERM_BG[1], TERM_BG[2], TERM_BG[3], Look().bgOpacity / 100)
    end
end

-- The title bar's pieces: the meter name and caret, the segment, the clock, the three glyph buttons.
function Win:LayoutTitle()
    local ui, w, l = self.ui, self.cfg.w, Look()
    local size = l.titleSize
    local tbh = self:TitleHeight()
    local tb, y = ui.titleBar, 0
    local g = GlyphSize(size)
    local step = g + LAY.GLYPH_GAP
    local gy = math.floor((tbh - 1 - g) / 2)
    Kit.Place(ui.close, tb, -LAY.TITLE_R, gy, g, g, "TOPRIGHT", "TOPRIGHT")
    Kit.Place(ui.min, tb, -(LAY.TITLE_R + step), gy, g, g, "TOPRIGHT", "TOPRIGHT")
    Kit.Place(ui.gear, tb, -(LAY.TITLE_R + 2 * step), gy, g, g, "TOPRIGHT", "TOPRIGHT")
    -- the first window of a group (or one on its own) has the padlock, the ones joined to it the chain in its place
    local inner = self.prev ~= nil
    Kit.Place(ui.lock, tb, -(LAY.TITLE_R + 3 * step), gy, g, g, "TOPRIGHT", "TOPRIGHT")
    Kit.Place(ui.chain, tb, -(LAY.TITLE_R + 3 * step), gy, g, g, "TOPRIGHT", "TOPRIGHT")
    ui.lock:SetShown(not inner)
    ui.chain:SetShown(inner)
    local off = math.floor((g - LAY.GLYPH) / 2)
    for i, r in ipairs(ui.lockArt) do Kit.Move(r, LOCK_ART[i][1] + off, LOCK_ART[i][2] + off) end
    for i, r in ipairs(ui.gearArt) do Kit.Move(r, GEAR_ART[i][1] + off, GEAR_ART[i][2] + off, GEAR_ART[i][3], GEAR_ART[i][4]) end
    for i, r in ipairs(ui.chainArt) do Kit.Move(r, CHAIN_ART[i][1] + off, CHAIN_ART[i][2] + off) end
    local ty = math.floor((tbh - 1 - size) / 2)
    local clockRight = LAY.TITLE_R + 4 * step + 2
    local clockW = ClockW(size)
    Kit.Place(ui.clock, tb, -clockRight, ty, clockW, size + 2, "TOPRIGHT", "TOPRIGHT")
    local titleW = TextWidth(ui.title, tb)
    local typeW = titleW + LAY.CARET_GAP + LAY.CARET_W + 4
    Kit.Place(ui.typeBtn, tb, LAY.TITLE_L, y, typeW, tbh - 1)
    Kit.Place(ui.title, ui.typeBtn, 0, ty, titleW + 2, size + 2)
    local cy = math.floor((tbh - 1 - LAY.CARET_H) / 2)
    for i, r in ipairs(ui.caret) do
        Kit.Move(r, titleW + LAY.CARET_GAP + (i - 1), cy + i - 1, LAY.CARET_W - 2 * (i - 1), 1)
    end
    -- the segment takes what the clock leaves; with the clock off that is its room too
    local segX = LAY.TITLE_L + typeW + 6
    -- (threat has no clock, and a window too narrow for both drops it)
    local room = w - clockRight - 6 - segX
    local clock = l.clock and not D.TypeInfo(self.cfg.meter).threat and room - clockW >= 20
    ui.clock:SetShown(clock)
    local segW = math.max(1, room - (clock and clockW or 0))
    Kit.Place(ui.segBtn, tb, segX, y, segW, tbh - 1)
    Kit.Place(ui.segment, ui.segBtn, 0, ty, segW, size + 2)
end

-- ---- painting ----------------------------------------------------------------------------------------------------------

-- A segment in words: "Overall", "Current" or the fight's name.
function W.SegmentName(seg)
    local F = FS.MeterFights
    if seg == "overall" then return "Overall" end
    if F and F.Is(seg) then
        local fight = F.Get(seg)
        return fight and F.Name(fight) or "Not saved"
    end
    if type(seg) == "number" then
        for _, s in ipairs(D.Sessions()) do
            if s.id == seg then return s.name end
        end
        return "Combat " .. seg
    end
    return "Current"
end

function Win:PaintTitle()
    local ui, cfg = self.ui, self.cfg
    local info = D.TypeInfo(cfg.meter)
    if ui.title:GetText() ~= info.short then
        ui.title:SetText(info.short)
        self:LayoutTitle()
    end
    if info.threat then
        local res = self.data
        ui.segment:SetText(res and res.type == info and res.mob and res.mob:upper() or "TARGET")
        ui.clock:SetText("")
    else
        local text = W.SegmentName(cfg.segment)
        if self.detail then
            text = "< " .. self.detail.name
        elseif D.fake and cfg.segment ~= "overall" and not (type(cfg.segment) == "number" and cfg.segment >= W.TEST_ID) then
            text = "TEST"
        end
        ui.segment:SetText(text:upper())
        if Look().clock then ui.clock:SetText(D.ClockText(D.Clock(cfg.segment))) end
    end
    ui.close.glyph:SetAlpha(#order > 1 and 1 or 0.35)
end

-- What a row's bar is filled with, as (max, value): the deaths meter fills every bar, and a plain max of nothing counts as 1.
-- Both go to StatusBar:SetMinMaxValues and SetValue only, so a secret needs no reading.
function Win:BarValues(res, data)
    if res.type.deaths then return 1, 1 end
    local max = res.max
    if not D.IsSecret(max) and max <= 0 then max = 1 end
    return max, data.total
end

-- The figures a row shows on the right for `data`, as: whether there are two, the first, the second, and what the first is
-- ("total", "per", or "count" for a meter that has one figure). The meter's own lead figure comes first. Figures only travel
-- through here; a secret is never read.
function Win:Figures(info, data)
    if info.noSub then return false, data.total, nil, "count" end
    local numbers = self:Numbers()
    if numbers == "total" then return false, data.total, nil, "total" end
    if numbers == "per" then return false, data.per, nil, "per" end
    if info.per then return true, data.per, data.total, "per" end
    return true, data.total, data.per, "total"
end

-- The words before a threat row's percent: TANK on the unit holding aggro, and on your own row how close you are to pulling
-- (amber past the warn point). Plain values only: the threat read drops anything secret.
local TAG_TANK, TAG_PULL, TAG_WARN = "|cff22e0ffTANK|r  ", "|cff9a90c0%d%% OF PULL|r  ", "|cffffb648%d%% OF PULL|r  "
local function ThreatTag(data, res)
    if data.tanking then return TAG_TANK end
    if data.mine and res.pull and data.scaled then
        return ((res.warn and TAG_WARN or TAG_PULL)):format(math.floor(data.scaled + 0.5))
    end
    return ""
end

-- One row from a source: tint, line, rim, rank, icon, name, bar and value. Secret values only go to the setters made for them.
-- o (the minimized looks): rank and icon force the rank and the icon on or off in place of the look's switches, mark is put
-- before the rank, single shows the one figure the meter leads with.
function Win:SetRow(row, data, res, o)
    local info, look = res.type, Look()
    local showRank, showIcon = look.rank, look.icon
    if o then
        if o.rank ~= nil then showRank = o.rank end
        if o.icon ~= nil then showIcon = o.icon end
    end
    row:Show()
    row.shown = true
    row.mine = data.mine
    local ramp = RampOf(data.class)
    local tone = FS.DamageMeterSkin.Tones(ramp)
    if row.tone ~= tone then
        row.tone = tone
        row.line:SetColorTexture(tone.line[1], tone.line[2], tone.line[3], 1)
        local fill = row.bar:GetStatusBarTexture()
        if fill.SetGradient and type(_G.CreateColor) == "function" then
            fill:SetGradient("VERTICAL", _G.CreateColor(tone.foot[1], tone.foot[2], tone.foot[3], 1), _G.CreateColor(tone.top[1], tone.top[2], tone.top[3], 1))
        end
    end
    local rim = data.mine and res.warn and AMBER or tone.rim
    row.rimColor = rim
    row.bg:SetAlpha(1)
    row.line:Show()
    for _, r in ipairs(row.rim) do r:SetColorTexture(rim[1], rim[2], rim[3], 1) end
    row.mark:SetShown(data.mine and not res.warn and true or false)
    row.rank:SetText((o and o.mark or "") .. tostring(data.rank))
    row.rank:SetShown(showRank)
    if row.nameTone ~= tone then
        row.nameTone = tone
        row.name:SetTextColor(tone.text[1], tone.text[2], tone.text[3], 1)
    end
    row.name:SetText(data.name)
    local atlas = data.class and ("classicon-" .. data.class:lower())
    local iconKey = not showIcon and "none" or data.icon or info.noIcon and not data.class and "none" or (atlas and AtlasKnown(atlas)) and atlas or ramp
    if row.iconKey ~= iconKey then
        row.iconKey = iconKey
        if row.cropped then
            row.icon:SetTexCoord(0, 1, 0, 1)
            row.cropped = nil
        end
        if iconKey == "none" then
            row.icon:Hide()
        elseif iconKey == data.icon then
            row.icon:SetTexture(data.icon)
            row.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
            row.icon:SetVertexColor(1, 1, 1, 1)
            row.icon:Show()
            row.cropped = true
        elseif iconKey == atlas then
            row.icon:SetAtlas(atlas)
            row.icon:SetVertexColor(1, 1, 1, 1)
            row.icon:Show()
        else
            row.icon:SetColorTexture(ramp[2][1], ramp[2][2], ramp[2][3], 1)
            row.icon:Show()
        end
    end
    local max, value = self:BarValues(res, data)
    row.bar:SetMinMaxValues(0, max)
    row.bar:SetValue(value)
    self:PaintTick(row, res)
    if data.share then
        row.value:SetFormattedText("%s (%d%%)", D.Abbrev(data.total), data.share)
    elseif info.deaths then
        row.value:SetText("")
    elseif info.threat then
        row.value:SetFormattedText("%s%s", ThreatTag(data, res), D.FigureText(info, data.total))
    else
        local both, main, sub = self:Figures(info, data)
        if both and not (o and o.single) then
            row.value:SetFormattedText("%s (%s)", D.Abbrev(main), D.Abbrev(sub))
        else
            row.value:SetFormattedText("%s", D.Abbrev(main))
        end
    end
end

-- The amber pull tick on a threat bar: where you would pull aggro, on the bar's own scale (res.pull of res.max, both plain).
-- Hidden on every other meter, while you tank, and with the setting off.
function Win:PaintTick(row, res)
    local at
    if res.type.threat and res.pull and row.barW and D.ThreatLook().tick then
        at = Round(row.barW * math.min(1, res.pull / res.max))
        if at < 1 or at >= row.barW then at = nil end
    end
    if at == row.tickAt then return end
    row.tickAt = at
    if not at then
        if row.tick then row.tick:Hide() end
        return
    end
    if not row.tick then row.tick = Kit.Rect(row.bar, 0, 0, 1, 1, AMBER, 1, "OVERLAY", 3) end
    Kit.Place(row.tick, row.bar, at, 0, 1, row.barH)
    row.tick:Show()
end

-- A row that is only words: the reason the meter cannot be read, or that nothing is recorded yet.
function Win:SetNote(row, text)
    row:Show()
    row.shown = true
    row.mine = false
    -- no box round it: SetRow puts the rim and the ground back
    row.rimColor = nil
    for _, r in ipairs(row.rim) do r:SetColorTexture(LINE[1], LINE[2], LINE[3], 0) end
    row.bg:SetAlpha(0)
    row.line:Hide()
    row.mark:Hide()
    row.rank:SetText("")
    row.icon:Hide()
    row.iconKey, row.nameTone = nil, nil
    row.name:SetTextColor(MUTED[1], MUTED[2], MUTED[3], 1)
    row.name:SetText(text:upper())
    row.value:SetText("")
    row.bar:SetMinMaxValues(0, 1)
    row.bar:SetValue(0)
end

-- The empty window: `text` in the middle under the mark (no mark where it has no room), or neither (nil).
function Win:PaintEmpty(text)
    local ui, size = self.ui, Look().nameSize
    if not text and not self.emptyText then return end
    self.emptyText = text
    ui.empty:SetShown(text ~= nil)
    local room, w = self:BodyHeight() - LAY.FOOT_H, self.cfg.w - 2 * LAY.PAD_X
    local marked = text ~= nil and room >= MARK_H + MARK_ROOM + size + 12
    for _, bar in ipairs(ui.mark) do bar:SetShown(marked) end
    if not text then return end
    Resize(ui.empty, size)
    ui.empty:SetText(text:upper())
    if not marked then
        if ui.empty.SetJustifyV then ui.empty:SetJustifyV("MIDDLE") end
        Kit.Place(ui.empty, ui.body, LAY.PAD_X, 0, w, room)
        return
    end
    local top = math.floor((room - MARK_H - MARK_ROOM - size - 2) / 2)
    local x = LAY.PAD_X + math.floor((w - #MARK * (MARK_W + MARK_GAP) + MARK_GAP) / 2)
    for i, h in ipairs(MARK) do Kit.Place(ui.mark[i], ui.body, x + (i - 1) * (MARK_W + MARK_GAP), top + MARK_H - h, MARK_W, h) end
    local y = top + MARK_H + MARK_ROOM
    if ui.empty.SetJustifyV then ui.empty:SetJustifyV("TOP") end
    Kit.Place(ui.empty, ui.body, LAY.PAD_X, y, w, room - y)
end

function Win:RowCount() return self.shownRows or 0 end

function Win:Paint()
    local res, ui, cfg = self.data, self.ui, self.cfg
    if not res then return end
    if self:IsMini() then
        Mini().Paint(self, res)
        return
    end
    local V = self:VisibleRows()
    local list = res.ok and not res.note and res.rows or nil
    local n = list and #list or 0
    local own
    if list then
        for i, r in ipairs(list) do
            if r.mine then own = i break end
        end
    end
    -- the last slot goes to the pinned own row only while that row is scrolled out of view, else the list fills every slot
    local pinned = PinWanted() and own ~= nil and n > V and V > 1
    self.maxOffset = math.max(0, n - V + ((pinned and own <= n - V) and 1 or 0))
    self.offset = Clamp(self.offset or 0, 0, self.maxOffset)
    local offset = self.offset
    local reserve = pinned and (own <= offset or own > offset + V)
    local slots = V - (reserve and 1 or 0)
    self.n, self.slots, self.own, self.reserve = n, slots, own, reserve
    local w = cfg.w

    local shown = 0
    if list then
        shown = math.min(slots, n - offset)
        for i = 1, shown do
            local row = self.rows[i]
            if not row then
                row = self:ListRow()
                self.rows[i] = row
            end
            if row.laid ~= w .. ":" .. i then self:SeatRow(row, i, w) end
            self:SetRow(row, list[offset + i], res)
            row.data = list[offset + i]
        end
    else
        shown = 0
    end
    self:PaintEmpty(not list and (res.reason or res.note or "") or nil)
    for i = shown + 1, #self.rows do
        local row = self.rows[i]
        if row.shown then
            row:Hide()
            row.shown = false
        end
    end
    self.shownRows = shown

    -- the own row, pinned in the last slot while the list has scrolled off it
    local pin = self.pinned
    if reserve then
        if pin.laid ~= w .. ":" .. V then self:SeatRow(pin, V, w) end
        self:SetRow(pin, list[own], res)
        pin.data = list[own]
    elseif pin.shown then
        pin:Hide()
        pin.shown = false
    end

    -- the foot: where the window stands in the list, and the total
    if list and n > 0 then
        ui.footL:SetText(("%d-%d OF %d"):format(offset + 1, math.min(n, offset + slots), n))
        if res.type.deaths or res.type.threat then
            ui.footR:SetText("")
        else
            ui.footR:SetFormattedText(CLOCK_FMT, D.Abbrev(res.total))
        end
    else
        ui.footL:SetText("")
        ui.footR:SetText("")
    end

    -- the thumb
    local maxOff = self:MaxOffset()
    local trackH = self:BodyHeight() - LAY.PAD_TOP - LAY.FOOT_H - LAY.PAD_BOTTOM
    if maxOff > 0 and trackH > 10 then
        local thumbH = math.max(10, math.floor(trackH * slots / n))
        local x = w - LAY.THUMB_R - LAY.THUMB_W
        Kit.Place(ui.track, ui.body, x, LAY.PAD_TOP, LAY.THUMB_W, trackH)
        Kit.Place(ui.thumb, ui.body, x, LAY.PAD_TOP + math.floor((trackH - thumbH) * offset / maxOff), LAY.THUMB_W, thumbH)
        ui.track:Show()
        ui.thumb:Show()
    else
        ui.track:Hide()
        ui.thumb:Hide()
    end
end

-- What the window shows now: its meter's list, or the spells of the player it was clicked into. A fight, a minimized window and a
-- meter with no spells go back to the list.
function Win:Data()
    if self.detail and (D.InCombat() or self:IsMini() or not self:HasSpells()) then self:Leave() end
    if self.detail then return D.ReadSpells(self.cfg.meter, self.cfg.segment, self.detail) end
    return D.Read(self.cfg.meter, self.cfg.segment)
end

function Win:HasSpells()
    local info = D.TypeInfo(self.cfg.meter)
    return not info.threat and not info.deaths
end

function Win:Leave()
    if not self.detail then return end
    self.detail, self.offset = nil, self.listOffset or 0
end

-- ---- pointing at and clicking a row ----------------------------------------------------------------------------------------

-- The row of the list the mouse is on, when it can be asked about (its figures are plain).
function Win:RowData(row)
    local data, res = row.data, self.data
    if not (row.shown and data and res and not res.secret) or D.InCombat() then return nil end
    return data, res
end

function Win:RowClick(row)
    if self.detail then
        self:Leave()
    else
        local data = self:RowData(row)
        if not data or not self:HasSpells() then return end
        self.detail, self.listOffset, self.offset = data, self.offset, 0
    end
    self:RowLeave(row)
    self:Refresh()
end

function Win:RowLeave(row)
    if not row.hovered then return end
    row.hovered = nil
    row.hover:Hide()
    local tip = _G.GameTooltip
    if tip and tip.Hide then tip:Hide() end
end

local TIP_SPELLS = 5

function Win:RowEnter(row)
    row.hovered = true
    local data, res = self:RowData(row)
    if not data then return end
    row.hover:SetShown(self.detail ~= nil or self:HasSpells())
    local tip = _G.GameTooltip
    if not (tip and tip.SetOwner) or res.type.threat or Config and Config.Get(W.SETTING_TIPS.key) == false then return end
    local m, w = MUTED, WHITE
    local function Pair(a, b) tip:AddDoubleLine(a, b, m[1], m[2], m[3], w[1], w[2], w[3]) end
    tip:SetOwner(row, "ANCHOR_RIGHT")
    if self.detail and data.spell and tip.SetSpellByID then tip:SetSpellByID(data.spell) else tip:SetText(data.name) end
    if not res.type.deaths then
        Pair(D.TypeLabel(res.type), D.Abbrev(data.total))
        if not res.type.noSub and data.per > 0 then Pair("Per second", D.Abbrev(data.per)) end
        if res.total > 0 then Pair(self.detail and "Share of " .. self.detail.name or "Share", ("%.1f%%"):format(data.total * 100 / res.total)) end
    end
    if not self.detail and self:HasSpells() then
        local spells = D.ReadSpells(self.cfg.meter, self.cfg.segment, data)
        if not spells.note then
            tip:AddLine(" ")
            for i = 1, math.min(TIP_SPELLS, #spells.rows) do
                local s = spells.rows[i]
                tip:AddDoubleLine(s.name, ("%s (%d%%)"):format(D.Abbrev(s.total), s.share), w[1], w[2], w[3], w[1], w[2], w[3])
            end
            tip:AddLine("Click for all of it", Kit.HOT[1], Kit.HOT[2], Kit.HOT[3])
        end
    elseif self.detail then
        tip:AddLine("Click to go back", Kit.HOT[1], Kit.HOT[2], Kit.HOT[3])
    end
    tip:Show()
end

-- Reads the data again and draws it.
function Win:Refresh()
    if not self.cfg then return end
    self.data = self:Data()
    self:PaintTitle()
    self:Paint()
end

-- A setting of the look changed: every text to its size, every row seated again, the title bar and the body laid out, painted.
-- A minimized window is laid out too (its look), and its rows are seated when it opens again.
function Win:ApplyLook()
    for _, row in ipairs(self.rows) do
        self:SizeRow(row)
        row.laid = nil
    end
    self:SizeRow(self.pinned)
    self.pinned.laid = nil
    self:Layout()
    self:PaintTitle()
end

function Win:ScrollTo(offset)
    if self:IsMini() then return end
    self.offset = Clamp(Round(offset), 0, self:MaxOffset())
    self:Paint()
end

function Win:ScrollBy(rows)
    self:ScrollTo((self.offset or 0) + rows)
end

-- ---- what the player changes ---------------------------------------------------------------------------------------------

function Win:SetMeter(key)
    if D.TypeInfo(key).key ~= self.cfg.meter then
        self.cfg.meter = D.TypeInfo(key).key
        self:Leave()
        self.offset = 0
        W.Save()
    end
    self:Refresh()
end

-- What the right of each row shows: both figures (the meter's lead first), only the total, or only the per second figure. The
-- window's own pick when it has one, else the default on the Meters page.
function Win:Numbers()
    return CleanNumbers(self.cfg.numbers) or Look().numbers
end

-- The window's own pick; anything else (nil too) takes the pick back, so the window follows the default again.
function Win:SetNumbers(mode)
    mode = CleanNumbers(mode)
    if self.cfg.numbers ~= mode then
        self.cfg.numbers = mode
        W.Save()
    end
    self:Refresh()
end

function Win:SetSegment(seg)
    self:Leave()
    if seg ~= self.cfg.segment then
        self.cfg.segment = seg
        self.offset = 0
        W.Save()
    end
    self:Refresh()
end

function Win:SetMinimized(on)
    self.cfg.min = on and true or nil
    self:Layout()
    W.MatchGroup(self)
    self:Refresh()
    W.Save()
end

-- Whether the window shows as a minimized look right now.
function Win:IsMini()
    return self.cfg.min == true and Mini() ~= nil
end

-- How the window looks while it is minimized: its own pick when it has one, else the default on the Meters page.
function Win:MinLook()
    return CleanMinLook(self.cfg.minLook) or Look().minLook
end

-- The window's own pick; anything else (nil too) takes the pick back, so the window follows the default again.
function Win:SetMinLook(pick)
    pick = CleanMinLook(pick)
    if self.cfg.minLook ~= pick then
        self.cfg.minLook = pick
        W.Save()
    end
    if self:IsMini() then
        self:Layout()
        self:Refresh()
    end
end

function Win:AddSibling()
    W.Add({ w = self.cfg.w, h = self.cfg.h })
end

-- The meters, and nothing else: what a window does is behind the gear.
function Win:OpenTypeMenu()
    if not Menu then return end
    local items = {}
    for gi, group in ipairs(D.GROUPS) do
        if gi > 1 then items[#items + 1] = { rule = true } end
        if group ~= "THREAT" then items[#items + 1] = { text = group, header = true } end      -- one entry of the same name
        for _, info in ipairs(D.TYPES) do
            if info.group == group then
                items[#items + 1] = { text = D.TypeLabel(info), selected = info.key == self.cfg.meter,
                    onClick = function() self:SetMeter(info.key) end }
            end
        end
    end
    Menu.Open(self.ui.typeBtn, items)
end

-- One line that steps through its options (value and text) with each click, the menu staying open.
local function Step(text, options, now, pick, again)
    local at = 1
    for i, o in ipairs(options) do if o.value == now then at = i end end
    return { text = text, value = options[at].text, again = again, onClick = function() pick(options[at % #options + 1].value) end }
end

W.Step = Step      -- MeterPost.lua

local TESTS = { { value = "off", text = "Off" }, { value = "party", text = "Party of 5" }, { value = "raid", text = "Raid of 25" } }

function Win:Options()
    local items = {}
    local function again() return self:Options() end
    local function add(it) items[#items + 1] = it end
    if not D.TypeInfo(self.cfg.meter).noSub then
        add(Step("Numbers", W.SETTING_NUMBERS.options, self:Numbers(), function(v) self:SetNumbers(v) end, again))
    end
    add(Step("Minimized", W.SETTING_MINLOOK.options, self:MinLook(), function(v) self:SetMinLook(v) end, again))
    add({ rule = true })
    if FS.MeterPost and not D.TypeInfo(self.cfg.meter).threat then
        add({ text = "Post to chat...", onClick = function() FS.MeterPost.Open(self) end })
    end
    add({ text = "New window", disabled = #order >= LAY.MAX_WINDOWS, onClick = function() self:AddSibling() end })
    if #W.Members(self) < #order then
        add({ text = "Join into one panel", onClick = function() W.JoinAll(self) end })
    elseif #order > 1 then
        add({ text = "Split the panel", onClick = function() W.Split(self) end })
    end
    local T = FS.MeterTest
    if T then add(Step("Test fight", TESTS, T.Size(), T.Set, again)) end
    add({ rule = true })
    add({ text = "Hide the meters", onClick = function()
        W.SetShown(false)
        if type(_G.print) == "function" then
            _G.print("|cff22e0ffSTUwave|r: meters hidden. The crossed swords key by your bags brings them back, or the Meters page in /fsconfig.")
        end
    end })
    local CW = FS.ConfigWindow
    if CW and CW.Open then add({ text = "All settings", onClick = function() CW.Open("meters") end }) end
    return items
end

function Win:OpenOptions()
    if Menu then Menu.Open(self.ui.gear, self:Options()) end
end

function Win:OpenSegmentMenu()
    if not Menu then return end
    self.allFights = nil
    if D.TypeInfo(self.cfg.meter).threat then
        Menu.Open(self.ui.segBtn, { { text = "Threat follows your target", header = true } })
        return
    end
    if self.detail then      -- "< NAME": back to everyone
        self:Leave()
        return self:Refresh()
    end
    Menu.Open(self.ui.segBtn, self:Fights())
end

-- The longest a list of fights is before its "more" is clicked.
local FEW = 8

function Win:Fights()
    local seg = self.cfg.segment
    local F = FS.MeterFights
    local items = {
        { text = "Current", selected = seg == "current", onClick = function() self:SetSegment("current") end },
        { text = "Overall", selected = seg == "overall", onClick = function() self:SetSegment("overall") end },
    }
    local function add(it) items[#items + 1] = it end
    local function Section(key, title, list)
        if #list == 0 then return end
        add({ rule = true })
        add({ text = title, header = true })
        local all = self.allFights == key or #list <= FEW + 1
        for i = 1, all and #list or FEW do
            local s = list[i]
            add({ text = s.name, value = s.duration and D.ClockText(s.duration) or nil, selected = seg == s.id,
                onClick = function() self:SetSegment(s.id) end })
        end
        if not all then
            add({ text = "more...", value = tostring(#list - FEW), again = function() return self:Fights() end,
                onClick = function() self.allFights = key end })
        end
    end
    local bosses, others = F.List()
    if #bosses + #others == 0 then
        add({ rule = true })
        add({ text = "NO SAVED FIGHTS YET", header = true })
    end
    Section("bosses", "BOSSES", bosses)
    Section("others", "OTHER FIGHTS", others)
    if D.fake then return items end
    add({ rule = true })
    add({ text = "Reset overall", disabled = D.InCombat(), onClick = function()
        Menu.Ask({ text = "Start the Overall meter over? Your saved fights stay.", accept = "Start over", onAccept = function() F.ResetNow() end })
    end })
    if #bosses + #others > 0 then add({ text = "Clear saved fights", onClick = W.ClearFights }) end
    return items
end

-- Clears the fights that are not bosses, and asks before it touches those.
function W.ClearFights()
    local F = FS.MeterFights
    F.Clear(false)
    for _, win in ipairs(W.List()) do
        if F.Is(win.cfg.segment) and not F.Get(win.cfg.segment) then win:SetSegment("current") end
    end
    local bosses = F.Count()
    if bosses == 0 then return end
    Menu.Ask({ text = ("The other fights are cleared. Clear your %d boss fight%s too?"):format(bosses, bosses == 1 and "" or "s"),
        accept = "Clear them", cancel = "Keep them", onAccept = function() W.ClearBosses() end })
end

function W.ClearBosses()
    local F = FS.MeterFights
    F.Clear(true)
    for _, win in ipairs(W.List()) do
        if F.Is(win.cfg.segment) and not F.Get(win.cfg.segment) then win:SetSegment("current") end
    end
end

-------------------------------------------------------------------------------
-- Snapping: windows joined into one panel
-------------------------------------------------------------------------------
-- A group is a stack (axis "v") or a row ("h"): cfg.group is its number, cfg.at the place in it. The first window holds the
-- saved place and each other one hangs off the one before it (win.prev), so moving, sizing or minimizing one carries the rest.
-- A stack shares one width, a row one height. The group wears one box, a plain frame under its windows (W.panels).

local panels = {}
W.panels = panels

-- The windows of win's group, first to last (just itself on its own).
function W.Members(win)
    if not win.cfg.group then return { win } end
    local list = {}
    for _, w in ipairs(W.List()) do
        if w.cfg.group == win.cfg.group then list[#list + 1] = w end
    end
    table.sort(list, function(a, b)
        if a.cfg.at ~= b.cfg.at then return a.cfg.at < b.cfg.at end
        return a.id < b.id
    end)
    return list
end

-- The group's box in pixels: a stack adds the heights up, a row the widths.
local function GroupSize(list)
    local w, h = 0, 0
    local row = list[1].cfg.axis == "h"
    for _, win in ipairs(list) do
        local ww, wh = win.cfg.w, win:Height()
        if row then w, h = w + ww, math.max(h, wh) else w, h = math.max(w, ww), h + wh end
    end
    return w, h
end

local function Panel(group)
    local p = panels[group]
    if p then return p end
    p = _G.CreateFrame("Frame", nil, W.Stage())
    p:SetFrameStrata("MEDIUM")
    p:SetFrameLevel(1)
    p:EnableMouse(false)
    p.fill = Theme.AddPanelChrome(p, { fillColor = TERM_BG, accent = Kit.HOT, glowAlpha = Iron() and 0 or nil })
    panels[group] = p
    return p
end

function W.LayPanel(group)
    local first
    for _, win in ipairs(W.List()) do
        if win.cfg.group == group then first = win break end
    end
    if not first then return end
    local list = W.Members(first)
    if #list < 2 then return end
    local head, p = list[1].frame, Panel(group)
    local w, h = GroupSize(list)
    p:ClearAllPoints()
    p:SetPoint("TOPLEFT", head, "TOPLEFT", 0, 0)
    p:SetSize(Kit.U(p, w), Kit.U(p, h))
    for _, win in ipairs(list) do
        if win.prev then win:Seat() end
    end
    if p.fill and p.fill.SetVertexColor then p.fill:SetVertexColor(TERM_BG[1], TERM_BG[2], TERM_BG[3], Look().bgOpacity / 100) end
    p:Show()
    -- the whole group stays on the screen, not only the window that moves
    if head.SetClampRectInsets then
        head:SetClampRectInsets(0, Kit.U(head, w - list[1].cfg.w), 0, -Kit.U(head, h - list[1]:Height()))
    end
end

-- Works every group out again from the windows' own numbers and seats and lays out what changed. A group of one is no group.
function W.Regroup()
    for _, p in pairs(panels) do p:Hide() end
    local list, seen = W.List(), {}
    for _, win in ipairs(list) do
        local g = win.cfg.group
        if g and not seen[g] then
            seen[g] = true
            local members = W.Members(win)
            local first = members[1].cfg
            for i, m in ipairs(members) do
                m.prev = members[i - 1]
                m.cfg.at, m.cfg.axis = i, first.axis
                if first.axis == "h" then m.cfg.h = first.h else m.cfg.w = first.w end
            end
            if #members < 2 then first.group, first.at, first.axis = nil, nil, nil end
        elseif not g then
            win.prev = nil
        end
    end
    -- every window lets go first: two that trade places must never hang off each other
    for _, win in ipairs(list) do win.frame:ClearAllPoints() end
    for _, win in ipairs(list) do
        win.frame:SetClampedToScreen(win.prev == nil)
        if win.frame.SetClampRectInsets then win.frame:SetClampRectInsets(0, 0, 0, 0) end
        win:Seat()
    end
    for _, win in ipairs(list) do
        win:Layout()
        win:Refresh()
    end
end

-- A window of a group changed size: the others take the shared side.
function W.MatchGroup(win)
    if not win.cfg.group then return end
    for _, m in ipairs(W.Members(win)) do
        local key = m.cfg.axis == "h" and "h" or "w"
        if m ~= win and m.cfg[key] ~= win.cfg[key] then
            m.cfg[key] = win.cfg[key]
            m:Layout()
        end
    end
    W.LayPanel(win.cfg.group)
end

-- Writes down where a window stands, so it keeps its place when what it hangs from goes.
local function Here(win)
    local left, top = win.frame:GetLeft(), win.frame:GetTop()
    if not (left and top) then return end
    win.cfg.x = Round2(left - _G.UIParent:GetLeft())
    win.cfg.y = Round2(top - _G.UIParent:GetTop())
end

-- Takes one window out of its group. It steps aside by a snap's length so the two are seen to be apart (stay: it does not).
function W.Unlink(win, stay)
    if not win.cfg.group then return end
    for _, m in ipairs(W.Members(win)) do Here(m) end
    win.cfg.group, win.cfg.at, win.cfg.axis = nil, nil, nil
    if not stay and win.cfg.x then
        local d = Kit.U(win.frame, W.SETTING_SNAPDIST.max + 8)
        win.cfg.x, win.cfg.y = win.cfg.x + d, win.cfg.y - d
    end
    W.Regroup()
    W.Save()
end

-- Every window into this one's panel: under the last of it, or beside it when it is a row.
function W.JoinAll(win)
    for _, other in ipairs(W.List()) do
        if other ~= win and not (win.cfg.group and other.cfg.group == win.cfg.group) then
            local list = W.Members(win)
            W.Link(other, win, list[1].cfg.group and list[1].cfg.axis == "h" and "right" or "below")
        end
    end
end

-- Takes a panel apart; every window stays where it stands.
function W.Split(win)
    local list = W.Members(win)
    for i = #list, 2, -1 do W.Unlink(list[i], true) end
end

-- Joins the group of `win` to the group of `target` on that side of it ("above", "below", "left", "right").
function W.Link(win, target, side)
    local moving, there = W.Members(win), W.Members(target)
    local axis = (side == "left" or side == "right") and "h" or "v"
    local list, before = {}, side == "above" or side == "left"
    for _, m in ipairs(before and moving or there) do list[#list + 1] = m end
    for _, m in ipairs(before and there or moving) do list[#list + 1] = m end
    -- the ones already there keep their place, their size and their lock
    local anchor = there[1]
    Here(anchor)
    local x, y, w, h = anchor.cfg.x, anchor.cfg.y, anchor.cfg.w, anchor.cfg.h
    local locked = anchor.cfg.locked
    local mw, mh = GroupSize(moving)
    if not (x and y) then return end
    if side == "above" then y = y + Kit.U(anchor.frame, mh) elseif side == "left" then x = x - Kit.U(anchor.frame, mw) end
    local id = 1
    for _, m in ipairs(W.List()) do
        if m.cfg.group and m.cfg.group >= id then id = m.cfg.group + 1 end
    end
    if there[1].cfg.group then id = there[1].cfg.group end
    for i, m in ipairs(list) do
        m.cfg.group, m.cfg.at, m.cfg.axis, m.cfg.locked = id, i, axis, locked
        if axis == "h" then m.cfg.h = h else m.cfg.w = w end
    end
    list[1].cfg.x, list[1].cfg.y = Round2(x), Round2(y)
    W.Regroup()
    W.Save()
end

-- A group's box on the screen, in UIParent units: left, top, right, bottom.
local function Box(list)
    local l, t, r, b
    for _, m in ipairs(list) do
        local f = m.frame
        local fl, ft = f:GetLeft(), f:GetTop()
        if not (fl and ft) then return nil end
        local fr, fb = fl + f:GetWidth(), ft - f:GetHeight()
        l, t, r, b = math.min(l or fl, fl), math.max(t or ft, ft), math.max(r or fr, fr), math.min(b or fb, fb)
    end
    return l, t, r, b
end

-- Where the group of `win` would join if it were dropped now: a window of the other group and the side, plus the guide's line
-- (x, y, w, h from the bottom left of the screen). Stacks join end to end, rows side by side; a stack and a row do not mix.
function W.FindSnap(win)
    if Config and Config.Get(W.SETTING_SNAP.key) == false or ShiftDown() then return nil end
    local mine = W.Members(win)
    local l, t, r, b = Box(mine)
    if not l then return nil end
    local dist = Config and tonumber(Config.Get(W.SETTING_SNAPDIST.key)) or W.SETTING_SNAPDIST.default
    local best = Kit.U(win.frame, Clamp(dist, W.SETTING_SNAPDIST.min, W.SETTING_SNAPDIST.max))
    local axis = #mine > 1 and mine[1].cfg.axis or nil
    local target, side, line
    for _, other in ipairs(W.List()) do
        local list = W.Members(other)
        if list[1] == other and other ~= mine[1] then
            local ol, ot, o_r, ob = Box(list)
            local oaxis = #list > 1 and list[1].cfg.axis or nil
            local function Try(want, name, gap, x, y, w, h)
                gap = math.abs(gap)
                if gap <= best and (axis or want) == want and (oaxis or want) == want then
                    best, target, side, line = gap, other, name, { x, y, w, h }
                end
            end
            if ol and l < o_r and r > ol then
                Try("v", "below", t - ob, ol, ob, o_r - ol, 0)
                Try("v", "above", b - ot, ol, ot, o_r - ol, 0)
            end
            if ol and b < ot and t > ob then
                Try("h", "right", l - o_r, o_r, ob, 0, ot - ob)
                Try("h", "left", r - ol, ol, ob, 0, ot - ob)
            end
        end
    end
    return target, side, line
end

-- While a window is dragged a cyan line shows the edge it would join (nil: the drag is over).
local guide
function W.WatchSnap(win)
    if not guide then
        if not win then return end
        guide = _G.CreateFrame("Frame", nil, _G.UIParent)
        guide:SetFrameStrata("HIGH")
        guide:SetSize(1, 1)
        guide:SetPoint("BOTTOMLEFT", _G.UIParent, "BOTTOMLEFT", 0, 0)
        guide.line = Tex(guide, "OVERLAY", 7, Kit.HOT, 1)
        W.guide = guide
    end
    guide.line:Hide()
    if not win then
        guide:SetScript("OnUpdate", nil)
        guide:Hide()
        return
    end
    guide:Show()
    guide:SetScript("OnUpdate", function()
        local _, _, at = W.FindSnap(win)
        guide.line:SetShown(at ~= nil)
        if not at then return end
        local thick = Kit.U(guide, 2)
        guide.line:ClearAllPoints()
        guide.line:SetPoint("BOTTOMLEFT", _G.UIParent, "BOTTOMLEFT", at[1] - (at[3] == 0 and thick / 2 or 0), at[2] - (at[4] == 0 and thick / 2 or 0))
        guide.line:SetSize(math.max(at[3], thick), math.max(at[4], thick))
    end)
end

-------------------------------------------------------------------------------
-- The layout editor: each window is a piece
-------------------------------------------------------------------------------

local providers, registered = {}, {}

local function Provider(id)
    if providers[id] then return providers[id] end
    local P = {}
    local function Win_() return windows[id] end
    function P.Ready()
        local win = Win_()
        return win ~= nil and win.frame:IsShown() == true
    end
    function P.Rect()
        local win = Win_()
        if not win then return nil end
        local left, top = win.frame:GetLeft(), win.frame:GetTop()
        if not (left and top) then return nil end
        return left, top, win.frame:GetWidth(), win.frame:GetHeight()
    end
    function P.Offsets()
        local win = Win_()
        if not (win and win.frame:GetRight()) then return nil end
        return win.frame:GetRight() - _G.UIParent:GetRight(), win.frame:GetTop() - _G.UIParent:GetTop()
    end
    function P.Move(x, y)
        if _G.InCombatLockdown() then return false, "combat" end
        local win = Win_()
        if not win then return false, "closed" end
        local left = _G.UIParent:GetRight() + x - win.frame:GetWidth()
        local top = _G.UIParent:GetTop() + y
        if win.prev then
            -- a joined window takes its group along
            local head = W.Members(win)[1]
            left = left + head.frame:GetLeft() - win.frame:GetLeft()
            top = top + head.frame:GetTop() - win.frame:GetTop()
            win = head
        end
        win.cfg.x = Round2(left - _G.UIParent:GetLeft())
        win.cfg.y = Round2(top - _G.UIParent:GetTop())
        win:Seat()
        W.Save()
        return true
    end
    function P.Reset()
        if _G.InCombatLockdown() then return false, "combat" end
        local win = Win_()
        if not win then return false, "closed" end
        if win.cfg.group then W.Unlink(win, true) end
        win.cfg.x, win.cfg.y = nil, nil
        win:Seat()
        W.Save()
        return true
    end
    providers[id] = P
    return P
end

-- Core/LayoutEdit.lua loads after the modules; this runs once the addon has loaded, when it is there.
function W.RegisterPiece(id)
    local LE = FS.LayoutEdit
    if registered[id] or not (LE and LE.RegisterPiece) then return end
    registered[id] = true
    LE.RegisterPiece({
        id = "meters." .. id, label = "Meter window " .. id, provider = Provider(id),
        hiddenWhen = function() return windows[id] == nil or not W.Shown() end,
    })
end

-- The editor has no way to drop a piece, so a closed window's piece goes inert (Ready false, no handle) and serves the id again
-- when it is reopened; where the editor does learn to drop one, it is dropped.
local function DropPiece(id)
    local LE = FS.LayoutEdit
    if LE and type(LE.UnregisterPiece) == "function" then
        LE.UnregisterPiece("meters." .. id)
        registered[id] = nil
    end
end

-------------------------------------------------------------------------------
-- Opening, closing, loading
-------------------------------------------------------------------------------

local function Fresh(id)
    return { id = id, meter = "damage", segment = "current", w = LAY.W, h = LAY.H }
end

-- A segment a window can be on besides Current: Overall, one of the game's fights, one of ours.
local function GameHas(id)
    for _, s in ipairs(D.Sessions()) do if s.id == id then return true end end
    return false
end

local function KnownSegment(seg)
    return seg == "overall" or (type(seg) == "number" and GameHas(seg)) or (FS.MeterFights ~= nil and FS.MeterFights.Is(seg))
end

-- One saved entry made safe (a number where a number is meant, a known meter), or nil.
local function Sanitize(entry, taken)
    if type(entry) ~= "table" then return nil end
    local id = entry.id
    if type(id) ~= "number" or id ~= math.floor(id) or id < 1 or id > 99 or taken[id] then return nil end
    local seg = entry.segment
    if not KnownSegment(seg) or type(seg) == "number" and seg >= W.TEST_ID then seg = "current" end
    local out = {
        id = id, meter = D.TypeInfo(entry.meter).key, segment = seg,
        w = Clamp(type(entry.w) == "number" and Round(entry.w) or LAY.W, LAY.MIN_W, LAY.MAX_W),
        h = Clamp(type(entry.h) == "number" and Round(entry.h) or LAY.H, LAY.MIN_H, LAY.MAX_H),
        min = entry.min == true or nil,
        numbers = CleanNumbers(entry.numbers),
        minLook = CleanMinLook(entry.minLook),
    }
    if type(entry.x) == "number" and type(entry.y) == "number" then out.x, out.y = entry.x, entry.y end
    out.locked = entry.locked == true or nil
    if type(entry.group) == "number" and type(entry.at) == "number" then
        out.group, out.at, out.axis = entry.group, entry.at, entry.axis == "h" and "h" or "v"
    end
    return out
end

local function Insert(id)
    for _, v in ipairs(order) do
        if v == id then return end
    end
    order[#order + 1] = id
    table.sort(order)
end

-- Brings a window up from `entry` (building its frame the first time its id is used).
function W.Make(entry)
    local id = entry.id
    local win = cache[id]
    if not win then
        win = setmetatable({ id = id, offset = 0 }, Win)
        win:Build()
        cache[id] = win
    end
    win.cfg, win.offset, win.data, win.prev, win.detail = entry, 0, nil, nil, nil
    windows[id] = win
    Insert(id)
    win.frame:Show()
    win:Seat()
    win:Layout()
    win:Refresh()
    W.RegisterPiece(id)
    return win
end

local function Retire(win)
    win.frame:Hide()
    windows[win.id] = nil
    for i, id in ipairs(order) do
        if id == win.id then table.remove(order, i) break end
    end
end

-- A new window (the lowest free id); nil at the limit.
function W.Add(opts)
    if #order >= LAY.MAX_WINDOWS then return nil end
    local id = 1
    while windows[id] do id = id + 1 end
    local entry = Fresh(id)
    opts = opts or {}
    if opts.meter then entry.meter = D.TypeInfo(opts.meter).key end
    if KnownSegment(opts.segment) then entry.segment = opts.segment end
    if type(opts.w) == "number" then entry.w = Clamp(Round(opts.w), LAY.MIN_W, LAY.MAX_W) end
    if type(opts.h) == "number" then entry.h = Clamp(Round(opts.h), LAY.MIN_H, LAY.MAX_H) end
    local win = W.Make(entry)
    W.Save()
    if not W.Shown() then W.SetShown(true) end
    return win
end

-- The game dropped its fights and counts from 1 again: a window on one by number would come to show another fight.
function W.LeaveGameFights()
    for _, win in ipairs(W.List()) do
        local seg = win.cfg.segment
        if type(seg) == "number" and seg < W.TEST_ID then win:SetSegment("current") end
    end
end

-- Closes a window; false when it is the last one.
function W.Close(id)
    local win = windows[id]
    if not win or #order <= 1 then return false end
    if win.cfg.group then W.Unlink(win, true) end
    Retire(win)
    DropPiece(id)
    W.Save()
    W.RefreshAll()
    return true
end

-- Brings the windows up from the profile (at start, and when the profile changes).
function W.Load()
    for _, win in ipairs(W.List()) do Retire(win) end
    local list = Config and Config.Get(W.SETTING_LIST.key)
    local made, taken = 0, {}
    if type(list) == "table" then
        for i = 1, #list do
            if made >= LAY.MAX_WINDOWS then break end
            local entry = Sanitize(list[i], taken)
            if entry then
                taken[entry.id] = true
                W.Make(entry)
                made = made + 1
            end
        end
    end
    if made == 0 then W.Make(Fresh(1)) end
    W.Regroup()
end

local started = false
function W.Running() return started end

function W.Start()
    if started then return end
    started = true
    ReadLook()
    D.Subscribe(function() if W.Shown() then W.RefreshAll() end end)
    if Config and Config.OnChange then
        Config.OnChange(W.SETTING_PIN.key, W.RefreshAll)
        Config.OnChange(W.SETTING_SHOWN.key, W.ApplyShown)
        Config.OnChange(W.SETTING_NUMBERS.key, function()
            ReadLook()
            W.RefreshAll()
        end)
        for _, def in pairs(W.LOOK) do Config.OnChange(def.key, W.ApplyLook) end
        Config.OnChange(W.SETTING_MINLOOK.key, W.ApplyLook)
        Config.OnChange(W.SETTING_LIST.key, function()
            if not saving then W.Load() end
        end)
    end
    Kit.OnReseat(function()
        for fs in pairs(faces) do Face(fs) end
        for _, win in ipairs(W.List()) do win:Layout() end
    end)
    W.Load()
    W.ApplyShown()
    local MB = FS.MicroBars
    if MB and MB.AddOwn then
        MB.AddOwn({ name = "Meters", order = 2, setting = W.SETTING_KEY.key, icon = "Interface\\Icons\\Ability_DualWield", fam = "house_pink",
            window = "ForeverSTUwaveMeters", click = W.Toggle,
            tip = function() return "Damage meters", W.Shown() and "Click to hide them." or "Click to show them." end })
    end
end

_G.SLASH_FSMETERS1 = "/fsmeters"
if type(_G.SlashCmdList) == "table" then
    _G.SlashCmdList.FSMETERS = function(msg)
        if not started then return end
        msg = type(msg) == "string" and msg:lower() or ""
        if msg:find("test") and FS.MeterTest then return FS.MeterTest.Command(msg:find("raid") ~= nil) end
        W.Toggle()
    end
end

if MS and MS.WhenOn then
    MS.WhenOn("m.meters", W.Start)
else
    W.Start()
end
