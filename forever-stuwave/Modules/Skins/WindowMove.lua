-- Forever STUwave: moving the game's windows
-- Drag a window by its title bar and it opens there from then on; a right click on the title bar gives it back to the game.
-- One GLOBAL_MOUSE_DOWN listener finds the window under the cursor, so a window nobody moves is never touched: its SetPoint is
-- post-hooked (the client seats its windows again on every open) only once it has a place of its own.
--
-- A window is seated from a secure snippet, never by a SetPoint, StartMoving or SetMovable of ours: those taint the window, and
-- the world map and the guild list hand secret values to their children. Secure seating is refused in combat. There a plain
-- window is seated with a plain SetPoint, and a protected or careful one waits for the end of the fight.
-- The loot window (Loot.lua), the bags and our own windows have their own places.

local _, FS = ...

local Kit, PanelSkins, Config = FS.ControlKit, FS.PanelSkins, FS.Config
if not (Kit and Kit.Try and Kit.HookFunc and PanelSkins and Config) then return end
local Try = Kit.Try

local WM = { places = {}, attached = {} }
FS.WindowMove = WM

WM.SETTING = { key = "windows.move", default = true, label = "Move windows",
    tip = "Drag any of the game's windows by its title bar. It opens where you left it from then on. Right click the title bar "
        .. "to put that window back. The world map, talents, character and guild windows stay put during a fight." }
WM.KEY = "windows.places"      -- { [window name] = "x,y" }: the top left from the screen's bottom left, in the window's own units
Config.RegisterDefault(WM.SETTING.key, WM.SETTING.default)
Config.RegisterDefault(WM.KEY, {})

local BAND = 26                -- the title bar's height
local KEEP = 60                -- how much of a window's width always stays on the screen
local START = 4                -- cursor travel before a press is a drag, in screen pixels

-- true: seated from the secure snippet only, so never in combat
local WINDOWS = {
    CharacterFrame = true, PlayerSpellsFrame = true, WorldMapFrame = true, CommunitiesFrame = true, SettingsPanel = true,
    MacroFrame = true, ProfessionsFrame = true, LFGParentFrame = true, CollectionsJournal = true,
    MerchantFrame = false, MailFrame = false, OpenMailFrame = false, BankFrame = false, GuildBankFrame = false, TradeFrame = false,
    QuestFrame = false, GossipFrame = false, QuestLogPopupDetailFrame = false, ItemTextFrame = false, FriendsFrame = false,
    SocialUIFrame = false, ChannelFrame = false, AddonList = false, TimeManagerFrame = false, TaxiFrame = false,
    FlightMapFrame = false, GuildRegistrarFrame = false, GuildControlUI = false, PetitionFrame = false, TabardFrame = false,
    DressUpFrame = false, InspectFrame = false, ClassTrainerFrame = false, AuctionHouseFrame = false, CalendarFrame = false,
    AchievementFrame = false, ChatConfigFrame = false, HelpFrame = false, ItemSocketingFrame = false, PetStableFrame = false,
    PVPMatchScoreboard = false, PVPMatchResults = false,
}
WM.WINDOWS = WINDOWS

-- What takes its own clicks: a press on one of these is never a drag of the window under it
local CONTROLS = { Button = true, CheckButton = true, EditBox = true, Slider = true, ScrollBar = true, DropdownButton = true,
    ItemButton = true, ColorSelect = true }

local function Enabled() return Config.Get(WM.SETTING.key) ~= false end
local function InCombat() return type(_G.InCombatLockdown) == "function" and _G.InCombatLockdown() == true end
local function Num(v) return type(v) == "number" and not (FS.IsSecret and FS.IsSecret(v)) end

-------------------------------------------------------------------------------
-- Seating
-------------------------------------------------------------------------------

local seater
local SNIPPET = [[
    local f = self:GetFrameRef("window")
    if not f then return end
    f:ClearAllPoints()
    f:SetPoint(self:GetAttribute("p"), self:GetParent(), self:GetAttribute("rp"), self:GetAttribute("x"), self:GetAttribute("y"))
]]

local function Careful(name, win) return WINDOWS[name] == true or Try(win.IsProtected, win) == true end

local seating = false
local function Anchor(name, win, point, relPoint, x, y)
    local fight = InCombat()
    if fight and Careful(name, win) then return false end
    seating = true
    local ok
    if fight then
        ok = pcall(win.ClearAllPoints, win) and pcall(win.SetPoint, win, point, _G.UIParent, relPoint, x, y)
    else
        ok = pcall(function()
            seater = seater or _G.CreateFrame("Frame", nil, _G.UIParent, "SecureHandlerBaseTemplate")
            seater:SetFrameRef("window", win)
            seater:SetAttribute("p", point)
            seater:SetAttribute("rp", relPoint)
            seater:SetAttribute("x", x)
            seater:SetAttribute("y", y)
            seater:Execute(SNIPPET)
        end)
    end
    seating = false
    return ok
end
WM.Anchor = Anchor      -- the bags seat themselves with it (Bags.lua)

-- The world map filling the screen is not a window to move.
local function Full(win) return type(win.IsMaximized) == "function" and Try(win.IsMaximized, win) == true end

-- A top left held to the screen, so the title bar can always be reached.
local function Held(win, x, y)
    local ui = _G.UIParent
    local k = Try(ui.GetEffectiveScale, ui) / Try(win.GetEffectiveScale, win)
    local sw, sh, w = ui:GetWidth() * k, ui:GetHeight() * k, win:GetWidth()
    return math.max(KEEP - w, math.min(sw - KEEP, x)), math.max(BAND, math.min(sh, y))
end

local function Saved(name)
    local all = Config.Get(WM.KEY)
    local text = type(all) == "table" and all[name]
    if type(text) ~= "string" then return nil end
    local x, y = text:match("^(%-?[%d%.]+),(%-?[%d%.]+)$")
    return tonumber(x), tonumber(y)
end

local function Save(name, x, y)
    local all = {}
    for k, v in pairs(Config.Get(WM.KEY) or {}) do all[k] = v end
    all[name] = x and string.format("%.1f,%.1f", x, y) or nil
    Config.Set(WM.KEY, all)
end

local drag
local function Place(name, win)
    if not Enabled() or (drag and drag.win == win) or Full(win) then return end
    local x, y = Saved(name)
    if not x then return end
    local ok, hx, hy = pcall(Held, win, x, y)
    if ok then Anchor(name, win, "TOPLEFT", "BOTTOMLEFT", hx, hy) end
end

local function TopLeft(win)
    local x, y = Try(win.GetLeft, win), Try(win.GetTop, win)
    if Num(x) and Num(y) then return x, y end
end

-- From here on the window keeps its place when the client seats it again. The client's own last anchor is kept for the way back.
local function Attach(name, win)
    if WM.attached[name] then return end
    WM.attached[name] = { win = win, home = Try(function() return { win:GetPoint(1) } end) or {} }
    Kit.HookFunc(win, "SetPoint", function(_, ...)
        if seating then return end
        WM.attached[name].home = { ... }
        Place(name, win)
    end)
    -- a window with a drag bar of the game's own is moved by the game: its new place is kept too
    Kit.HookFunc(win, "StopMovingOrSizing", function()
        if not Enabled() or Full(win) then return end
        local x, y = TopLeft(win)
        if x then Save(name, x, y) end
    end)
    Try(win.HookScript, win, "OnShow", function() Place(name, win) end)
end

local function PlaceAll()
    local all = Config.Get(WM.KEY)
    if not Enabled() or type(all) ~= "table" then return end
    for name in pairs(all) do
        local win = WINDOWS[name] ~= nil and _G[name]
        if type(win) == "table" then
            Attach(name, win)
            Place(name, win)
        end
    end
end
WM.PlaceAll = PlaceAll

-- Back to the client's own seat: its last anchor when that is the screen, else the next time it opens.
local function Home(name)
    local rec = WM.attached[name]
    if not rec then return end
    local point, rel, relPoint, x, y = unpack(rec.home, 1, 5)
    if type(point) == "string" and (rel == nil or rel == _G.UIParent or rel == "UIParent") and Num(x) and Num(y) then
        Anchor(name, rec.win, point, relPoint or point, x, y)
    end
end

function WM.Reset(name)
    Save(name, nil)
    Home(name)
end

function WM.ResetAll()
    Config.Set(WM.KEY, {})
    for name in pairs(WM.attached) do Home(name) end
end

function WM.Count()
    local n = 0
    for _ in pairs(Config.Get(WM.KEY) or {}) do n = n + 1 end
    return n
end

-------------------------------------------------------------------------------
-- The drag
-------------------------------------------------------------------------------

-- The window whose title bar is under the cursor, or nil; and whether the game drags that spot itself.
local function UnderCursor()
    local foci = type(_G.GetMouseFoci) == "function" and Try(_G.GetMouseFoci) or nil
    local at = type(foci) == "table" and foci[1] or nil
    if type(at) ~= "table" or Try(at.IsForbidden, at) ~= false or CONTROLS[Kit.TypeOf(at) or ""] then return nil end
    local own = Try(at.GetScript, at, "OnDragStart") ~= nil
    for _ = 1, 12 do
        if type(at) ~= "table" or Try(at.IsForbidden, at) ~= false then return nil end
        local name = Try(at.GetName, at)
        if type(name) == "string" and WINDOWS[name] ~= nil and _G[name] == at then
            local _, cy = _G.GetCursorPosition()
            local top, scale = Try(at.GetTop, at), Try(at.GetEffectiveScale, at)
            if not (Num(top) and Num(scale) and Num(cy)) or cy < (top - BAND) * scale then return nil end
            return name, at, own
        end
        at = Try(at.GetParent, at)
    end
end

local mover = _G.CreateFrame("Frame")
mover:Hide()

local function Stop()
    mover:Hide()
    local d = drag
    drag = nil
    if d and d.x then Save(d.name, d.x, d.y) end
end

mover:SetScript("OnUpdate", function()
    local d = drag
    if not d then mover:Hide() return end
    if not _G.IsMouseButtonDown("LeftButton") or Try(d.win.IsVisible, d.win) ~= true then Stop() return end
    if InCombat() and Careful(d.name, d.win) then Stop() return end
    local cx, cy = _G.GetCursorPosition()
    if not d.x and math.abs(cx - d.cx) < START and math.abs(cy - d.cy) < START then return end
    local scale = d.win:GetEffectiveScale()
    local x, y = Held(d.win, d.left + (cx - d.cx) / scale, d.top + (cy - d.cy) / scale)
    if x == d.x and y == d.y then return end
    if not d.x then Attach(d.name, d.win) end
    if Anchor(d.name, d.win, "TOPLEFT", "BOTTOMLEFT", x, y) then d.x, d.y = x, y else Stop() end
end)

local function Press(button)
    if drag or not Enabled() or (button ~= "LeftButton" and button ~= "RightButton") then return end
    local name, win, own = UnderCursor()
    if not name or Full(win) then return end
    if button == "RightButton" then
        if Saved(name) then WM.Reset(name) end
        return
    end
    if own then Attach(name, win) return end
    if InCombat() and Careful(name, win) then return end
    local left, top = TopLeft(win)
    if not left then return end
    local cx, cy = _G.GetCursorPosition()
    drag = { name = name, win = win, left = left, top = top, cx = cx, cy = cy }
    mover:Show()
end

-------------------------------------------------------------------------------
-- Init
-------------------------------------------------------------------------------

PanelSkins.DeferCombat(function()
    local events = _G.CreateFrame("Frame")
    events:SetScript("OnEvent", function(_, event, button)
        if event == "GLOBAL_MOUSE_DOWN" then Press(button) else PlaceAll() end
    end)
    local function Listen()
        if Enabled() then events:RegisterEvent("GLOBAL_MOUSE_DOWN") else events:UnregisterEvent("GLOBAL_MOUSE_DOWN") end
    end
    events:RegisterEvent("PLAYER_REGEN_ENABLED")
    Listen()
    PlaceAll()
    Config.OnChange(WM.SETTING.key, function()
        Listen()
        if Enabled() then PlaceAll() else for name in pairs(WM.attached) do Home(name) end end
    end)
    -- another profile: its places, and the client's own for the rest
    Config.OnProfileChange(function()
        for name in pairs(WM.attached) do if not Saved(name) then Home(name) end end
        PlaceAll()
    end)
end)
PanelSkins.WatchAddonLoad(PlaceAll)
