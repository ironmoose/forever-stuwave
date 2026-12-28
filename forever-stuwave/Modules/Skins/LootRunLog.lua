-- Forever STUwave: Run loot log
-- Who won what and who needed on what, for the whole run (mockups/loot-run-log-2026-12-28.html). FS.LootRunLog.
--
--   * The recorder: every drop the client's loot history reports (LOOT_HISTORY_UPDATE_DROP, C_LootHistory.GetSortedInfoForDrop) is
--     kept with each player's pick and roll, the winner, and whether a need was on gear the class can never use
--     (FS.LootRollWindow.CantUse). It runs whether or not the window is open and whether or not the roll cards are on.
--   * A run starts with the first roll in an instance. The same instance goes on being the same run (a wipe, a reload, a trip to
--     town) until it is reset, another instance has a roll, or GAP passes with no roll. Rolls outside an instance are a run of
--     their own. The last KEEP runs are saved, account wide, in ForeverSTUwaveDB.lootRuns, newest first.
--   * The window: the players, most needs first, with their need, greed, pass and win counts and the needs they could not use; the
--     items with the winner and the winning roll. An item clicked shows everyone's roll, a player clicked shows only what they
--     needed on. A menu in the title goes back to older runs. Dragged by its title, Escape closes it.
--   * Ways in: the loot key in the micro menu (setting loot.logKey), the LOG tab on the roll box, /fsloot. With loot.logAuto on it
--     opens by itself on leaving an instance that had rolls. /fsloot sample shows a made up run, never saved.

local _, FS = ...

local Theme, Kit, L, RW = FS.Theme, FS.ControlKit, FS.LootSkin, FS.LootRollWindow
if not (Theme and Kit and L and RW and L.C and type(_G.CreateFrame) == "function") then return end

local G = {}
FS.LootRunLog = G

local C, Config = L.C, FS.Config
local Plain, Try = Kit.Plain, Kit.Try

local KEEP, MOST, GAP = 20, 200, 3600     -- runs kept, rolls kept in one, seconds with no roll that end a run

G.SETTING_KEY = { key = "loot.logKey", default = true, label = "Key in the micro menu",
    tip = "A treasure chest key at the end of the micro menu opens and closes the run loot log." }
G.SETTING_AUTO = { key = "loot.logAuto", default = false, label = "Open when a run ends",
    tip = "The run loot log opens by itself when you leave a dungeon or raid that had loot rolls." }
if Config and Config.RegisterDefault then
    for _, def in ipairs({ G.SETTING_KEY, G.SETTING_AUTO }) do Config.RegisterDefault(def.key, def.default) end
end

-------------------------------------------------------------------------------
-- The recorder
-------------------------------------------------------------------------------

local sample          -- the made up run while /fsloot sample shows it
local shownRun        -- the run the window shows; nil: the newest

local function Now()
    local t = type(_G.time) == "function" and _G.time() or 0
    return type(t) == "number" and t or 0
end

local function Runs()
    if type(_G.ForeverSTUwaveDB) ~= "table" then return {} end
    local runs = _G.ForeverSTUwaveDB.lootRuns
    if type(runs) ~= "table" then
        runs = {}
        _G.ForeverSTUwaveDB.lootRuns = runs
    end
    return runs
end
G.Runs = Runs

-- Where the player is: a key for the place, its name, and whether it is an instance with loot rolls.
local function Place()
    local ok, name, kind, _, _, _, _, _, id = pcall(_G.GetInstanceInfo)
    name, kind, id = Plain(name), Plain(kind), Plain(id)
    if ok and (kind == "party" or kind == "raid") and type(name) == "string" then return kind .. ":" .. tostring(id or name), name, true end
    return "world", "Open world", false
end

local entered = {}    -- place key -> when the player came in, so a run's time starts at the door and not at the first roll

function G.Run(make)
    local runs, key, name = Runs(), Place()
    local now, run = Now(), runs[1]
    if run and run.key == key and not run.over and now - (run.last or 0) < GAP then return run end
    if not make then return nil end
    run = { key = key, name = name, start = entered[key] or now, last = now, rolls = {} }
    table.insert(runs, 1, run)
    while #runs > KEEP do table.remove(runs) end
    return run
end

local function NameOf(link)
    local name = type(link) == "string" and link:match("%[(.-)%]") or nil
    return name ~= "" and name or nil
end

local function ItemOf(link)
    local item = { link = link }
    local inst = (_G.C_Item and _G.C_Item.GetItemInfoInstant) or _G.GetItemInfoInstant
    local ok, _, _, _, equipLoc, icon, classID, subID = pcall(inst, link)
    if ok then item.equipLoc, item.icon, item.classID, item.subID = Plain(equipLoc), Plain(icon), Plain(classID), Plain(subID) end
    local info = (_G.C_Item and _G.C_Item.GetItemInfo) or _G.GetItemInfo
    local okI, name, _, quality = pcall(info, link)
    if okI then item.name, item.quality = Plain(name), Plain(quality) end
    return item
end

-- One drop as the history knows it now, onto its roll in the run: the history sends a drop many times (every pick, every roll).
function G.Take(id, drop)
    if type(drop) ~= "table" then return end
    local link = Plain(drop.itemHyperlink)
    if type(link) ~= "string" then return end
    local rows = RW.RowsOfDrop(drop)
    if #rows == 0 then return end
    local run = G.Run(true)
    local roll
    for i = #run.rolls, 1, -1 do
        local r = run.rolls[i]
        if r.id == id and r.link == link then roll = r break end
    end
    if not roll then
        if #run.rolls >= MOST then return end
        roll = { id = id, link = link }
        run.rolls[#run.rolls + 1] = roll
    end
    local item = ItemOf(link)
    roll.name = item.name or roll.name or NameOf(link)
    roll.quality, roll.icon = item.quality or roll.quality, item.icon or roll.icon
    roll.players = {}
    for i, r in ipairs(rows) do
        roll.players[i] = { name = r.name, class = r.class, pick = r.pick, roll = r.roll, won = r.won or nil, me = r.self or nil,
            bad = r.pick == "need" and RW.CantUse(item, r.class) or nil }
    end
    roll.passed = Plain(drop.allPassed) == true or nil
    run.last = Now()
    G.fresh = not (G.win and G.win:IsShown())
    G.Changed()
end

-- The counts of a run: one entry per player, the most needs first, then the most wins.
function G.Players(run)
    local list, by = {}, {}
    for _, roll in ipairs(run and run.rolls or {}) do
        for _, p in ipairs(roll.players or {}) do
            local e = by[p.name]
            if not e then
                e = { name = p.name, class = p.class, me = p.me, need = 0, greed = 0, pass = 0, won = 0, bad = 0, seen = 0 }
                by[p.name] = e
                list[#list + 1] = e
            end
            e.class = e.class or p.class
            e.seen = e.seen + 1
            if p.pick == "need" then e.need = e.need + 1
            elseif p.pick == "greed" or p.pick == "mog" then e.greed = e.greed + 1
            elseif p.pick == "pass" then e.pass = e.pass + 1 end
            if p.won then e.won = e.won + 1 end
            if p.bad then e.bad = e.bad + 1 end
        end
    end
    table.sort(list, function(a, b)
        if a.need ~= b.need then return a.need > b.need end
        if a.won ~= b.won then return a.won > b.won end
        return a.name < b.name
    end)
    return list
end

local function PlayerIn(roll, name)
    for _, p in ipairs(roll.players or {}) do if p.name == name then return p end end
end

local function WinnerOf(roll)
    for _, p in ipairs(roll.players or {}) do if p.won then return p end end
end

local RANK = { need = 1, mog = 2, greed = 3, wait = 4, pass = 5 }

-- The lines under the players: the items (newest last), and under an opened one everybody's roll.
function G.Lines(run, who, open)
    local lines = {}
    for i, roll in ipairs(run and run.rolls or {}) do
        local mine = who and PlayerIn(roll, who)
        if not who or (mine and mine.pick == "need") then
            lines[#lines + 1] = { roll = roll, at = i, mine = mine or nil }
            if open == i then
                local all = {}
                for k, p in ipairs(roll.players or {}) do all[k] = p end
                table.sort(all, function(a, b)
                    if RANK[a.pick] ~= RANK[b.pick] then return (RANK[a.pick] or 9) < (RANK[b.pick] or 9) end
                    if (a.roll or 0) ~= (b.roll or 0) then return (a.roll or 0) > (b.roll or 0) end
                    return a.name < b.name
                end)
                for _, p in ipairs(all) do lines[#lines + 1] = { player = p, at = i } end
            end
        end
    end
    return lines
end

-------------------------------------------------------------------------------
-- The window
-------------------------------------------------------------------------------

local LAY = {
    W = 500, CUT = 8, HEAD_H = 34, PAD = 8, COLS_H = 20, PLAYER_H = 25, PLAYERS = 8, SEC_H = 28, LINE_H = 26, LINES = 12, FOOT = 8,
    CELLS = 10, ICON = 20, ESTIMATE = 0.62,
}
G.LAY = LAY
-- the columns of the player table, from the window's left edge
local COL = { NAME = 18, NAME_W = 118, NEED = 138, NEED_W = 24, CELLS = 170, GREED = 292, PASS = 338, WON = 384, COUNT_W = 44, BAD_R = 18 }

local MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Fonts\\"
local FACE = { name = Theme.FONT_ORBITRON or MEDIA .. "FSDisplay-Bold.ttf", small = Theme.FONT_MONO or MEDIA .. "MononokiNerdFontMono-Bold.ttf",
    segment = MEDIA .. "FSSegment-Regular.ttf" }
local BLANK = "Interface\\Icons\\INV_Misc_QuestionMark"
local RED = Theme.COLOR_RED or { 1, 0.231, 0.306 }
local PICKS = { need = { "NEED", C.cyan }, greed = { "GREED", C.gold }, mog = { "MOG", C.gold }, pass = { "PASS", C.muted }, wait = { "...", C.muted } }

local faces = setmetatable({}, { __mode = "k" })
local function Face(fs)
    local f = faces[fs]
    Theme.SetFontChecked(fs, FACE[f.face], f.px * Kit.LAYOUT_SCALE / Kit.Ppu(f.host), "")
    if fs.SetShadowColor then fs:SetShadowColor(0, 0, 0, 0) end
end

local function Text(host, face, px, color, justify)
    local fs = host:CreateFontString(nil, "OVERLAY")
    faces[fs] = { face = face, px = px, host = host }
    Face(fs)
    if fs.SetWordWrap then fs:SetWordWrap(false) end
    if fs.SetJustifyH then fs:SetJustifyH(justify or "LEFT") end
    fs:SetTextColor(color[1], color[2], color[3], 1)
    fs:SetText("")
    return fs
end

local function Paint(fs, color) fs:SetTextColor(color[1], color[2], color[3], 1) end

-- Sets the text and answers its width in layout pixels (its own width comes off first: a set width answers cut).
local function Fit(fs, text)
    fs:SetText(text)
    fs:SetWidth(0)
    local w = Plain(Try(fs.GetStringWidth, fs))
    if type(w) ~= "number" or w <= 0 then return math.ceil(#text * faces[fs].px * LAY.ESTIMATE) end
    return math.ceil(w / Kit.U(faces[fs].host, 1)) + 1
end

local win, view = nil, { who = nil, open = nil, top = 0, ptop = 0 }
G.view = view

local function Edge(host, color, alpha)
    local e = {}
    for i = 1, 4 do e[i] = Kit.Rect(host, 0, 0, 1, 1, color, alpha or 1, "ARTWORK", 3) end
    return e
end
local function SeatEdge(e, w, h)
    Kit.Move(e[1], 0, 0, w, 1); Kit.Move(e[2], 0, h - 1, w, 1); Kit.Move(e[3], 0, 0, 1, h); Kit.Move(e[4], w - 1, 0, 1, h)
end
local function PaintEdge(e, color, alpha) for _, r in ipairs(e) do r:SetColorTexture(color[1], color[2], color[3], alpha or 1) end end

-- A small text button with a one pixel edge.
local function Button(host, onClick)
    local b = _G.CreateFrame("Button", nil, host)
    b.fill = Kit.Rect(b, 0, 0, 1, 1, C.ink, 1, "ARTWORK", 1)
    b.edge = Edge(b, C.line)
    b.text = Text(b, "small", 11, C.text, "CENTER")
    b:SetScript("OnClick", onClick)
    b.state = Kit.Track(b, function() PaintEdge(b.edge, b.state and b.state.hover and C.cyan or C.line) end)
    return b
end
-- `right` is where the button's right edge sits.
local function SeatButton(b, host, text, right, y, h)
    local w = Fit(b.text, text) + 14
    Kit.Place(b, host, right - w, y, w, h)
    Kit.Move(b.fill, 0, 0, w, h)
    SeatEdge(b.edge, w, h)
    Kit.Place(b.text, b, 0, 1, w, h - 2)
    return right - w
end

local function Tag(host, px)
    local t = { frame = _G.CreateFrame("Frame", nil, host) }
    if t.frame.EnableMouse then t.frame:EnableMouse(false) end
    local red = FS.LootRollSkin and FS.LootRollSkin.FILL and FS.LootRollSkin.FILL.red or C.ink
    t.fill = Kit.Rect(t.frame, 0, 0, 1, 1, red, 1, "ARTWORK", 1)
    t.edge = Edge(t.frame, RED)
    t.text = Text(t.frame, "small", px, RED, "CENTER")
    return t
end
-- Seats a red tag by its left edge, or by its right edge with `fromRight`.
local function SeatTag(t, host, text, x, y, h, fromRight)
    t.frame:SetShown(text ~= nil)
    if not text then return end
    local w = Fit(t.text, text) + 10
    Kit.Place(t.frame, host, fromRight and x - w or x, y, w, h)
    Kit.Move(t.fill, 0, 0, w, h)
    SeatEdge(t.edge, w, h)
    Kit.Place(t.text, t.frame, 0, 1, w, h - 2)
end

local function BuildPlayer(i)
    local b = _G.CreateFrame("Button", nil, win)
    local row = { btn = b, cells = {} }
    row.fill = Kit.Rect(b, 0, 0, LAY.W - 2 * LAY.PAD, LAY.PLAYER_H, C.white, i % 2 == 1 and 0.03 or 0, "BACKGROUND", 2)
    row.pick = Kit.Rect(b, 0, 0, LAY.W - 2 * LAY.PAD, LAY.PLAYER_H, C.cyan, 0.16, "BACKGROUND", 3)
    row.me = Kit.Rect(b, 0, 0, 2, LAY.PLAYER_H, C.pink, 1, "ARTWORK", 2)
    local x0 = -LAY.PAD
    row.name = Text(b, "name", 12, C.text)
    Kit.Place(row.name, b, COL.NAME + x0, 2, COL.NAME_W, LAY.PLAYER_H - 4)
    row.need = Text(b, "segment", 16, C.cyan, "RIGHT")
    Kit.Place(row.need, b, COL.NEED + x0, 2, COL.NEED_W, LAY.PLAYER_H - 4)
    for c = 1, LAY.CELLS do row.cells[c] = Kit.Rect(b, COL.CELLS + x0 + (c - 1) * 11, 9, 9, 8, C.off, 1, "ARTWORK", 1) end
    for _, k in ipairs({ "greed", "pass", "won" }) do
        row[k] = Text(b, "small", 12, k == "won" and C.gold or C.text, "CENTER")
        Kit.Place(row[k], b, COL[string.upper(k)] + x0, 2, COL.COUNT_W, LAY.PLAYER_H - 4)
    end
    row.bad = Tag(b, 10)
    b:SetScript("OnClick", function()
        view.who = view.who ~= row.who and row.who or nil
        view.open, view.top = nil, 0
        G.Refresh()
    end)
    row.state = Kit.Track(b, function() G.PaintPlayer(row) end)
    return row
end

function G.PaintPlayer(row)
    local on = row.who ~= nil and view.who == row.who
    local hot = row.state and row.state.hover
    row.pick:SetShown(on or hot == true)
    row.pick:SetAlpha(on and 1 or 0.45)
end

local function BuildLine()
    local b = _G.CreateFrame("Button", nil, win)
    local line = { btn = b }
    line.hot = Kit.Rect(b, 0, 0, LAY.W - 2 * LAY.PAD, LAY.LINE_H, C.white, 0.07, "BACKGROUND", 2)
    line.iconEdge = Kit.Rect(b, 6, 3, LAY.ICON, LAY.ICON, C.steel, 1, "ARTWORK", 1)
    line.icon = b:CreateTexture(nil, "ARTWORK", nil, 2)
    Kit.Place(line.icon, b, 7, 4, LAY.ICON - 2, LAY.ICON - 2)
    if line.icon.SetTexCoord then line.icon:SetTexCoord(0.07, 0.93, 0.07, 0.93) end
    line.stem = Kit.Rect(b, 38, 0, 1, LAY.LINE_H, C.line, 1, "ARTWORK", 1)
    line.name = Text(b, "name", 12, C.text)
    line.pick = Text(b, "small", 11, C.text)
    line.tag = Tag(b, 10)
    line.who = Text(b, "name", 11, C.text, "RIGHT")
    line.note = Text(b, "small", 11, C.muted, "RIGHT")
    line.num = Text(b, "segment", 16, C.gold, "RIGHT")
    b:SetScript("OnClick", function()
        local link = line.data and line.data.roll and line.data.roll.link
        if link and type(_G.IsModifiedClick) == "function" and Plain(Try(_G.IsModifiedClick)) then
            if type(_G.HandleModifiedItemClick) == "function" then pcall(_G.HandleModifiedItemClick, link) end
            return
        end
        if not line.data then return end
        view.open = view.open ~= line.data.at and line.data.at or nil
        G.Refresh()
    end)
    b:HookScript("OnEnter", function(self)
        local tip, link = _G.GameTooltip, line.data and line.data.roll and line.data.roll.link
        if type(tip) ~= "table" or not link or sample then return end
        pcall(tip.SetOwner, tip, self, "ANCHOR_RIGHT")
        pcall(tip.SetHyperlink, tip, link)
        pcall(tip.Show, tip)
    end)
    b:HookScript("OnLeave", function() if type(_G.GameTooltip) == "table" then pcall(_G.GameTooltip.Hide, _G.GameTooltip) end end)
    line.state = Kit.Track(b, function() line.hot:SetShown((line.state and line.state.hover) == true or line.opened == true) end)
    return line
end

local function ClassOf(token) return RW.ClassOf(token) end

local function PaintLine(line, data)
    line.data = data
    line.btn:SetShown(data ~= nil)
    if not data then return end
    local roll, p = data.roll, data.player
    local right, mid = LAY.W - 2 * LAY.PAD - 6, math.floor((LAY.LINE_H - 16) / 2)
    line.opened = roll ~= nil and view.open == data.at
    line.hot:SetShown(line.opened)
    line.icon:SetShown(roll ~= nil)
    line.iconEdge:SetShown(roll ~= nil)
    line.stem:SetShown(p ~= nil)
    line.pick:SetShown(p ~= nil)
    line.note:SetText("")
    line.who:SetText("")
    local num, x, bad = nil, 36, nil
    if roll then
        local q = L.Q[L.QualityOf(roll.quality)] or C.text
        line.icon:SetTexture(roll.icon or BLANK)
        line.iconEdge:SetColorTexture(q[1], q[2], q[3], 1)
        local won, mine = WinnerOf(roll), data.mine
        if mine then num, bad = mine.roll, mine.bad else num = won and won.roll end
        Kit.Place(line.num, line.btn, right - 26, mid, 26, 16)
        local at = right - 34
        if mine and mine.won then
            Kit.Place(line.who, line.btn, at - Fit(line.who, "WON"), mid, Fit(line.who, "WON"), 16)
            Paint(line.who, C.gold)
            at = at - Fit(line.who, "WON") - 6
        elseif won then
            local w = Fit(line.who, string.upper(won.name))
            Kit.Place(line.who, line.btn, at - w, mid, w, 16)
            Paint(line.who, ClassOf(won.class))
            at = at - w - 6
            if mine then
                local n = Fit(line.note, "LOST TO")
                Kit.Place(line.note, line.btn, at - n, mid, n, 16)
                at = at - n - 6
            end
        else
            local text = roll.passed and "EVERYONE PASSED" or "ROLLING"
            local n = Fit(line.note, text)
            Kit.Place(line.note, line.btn, at - n, mid, n, 16)
            at = at - n - 6
        end
        -- the name gets what is left of the line, the tag after it
        local room = at - x - (bad and 76 or 0)
        local w = math.min(Fit(line.name, roll.name or "?"), room)
        Kit.Place(line.name, line.btn, x, mid, w, 16)
        Paint(line.name, q)
        SeatTag(line.tag, line.btn, bad and "CAN'T USE" or nil, x + w + 8, mid, 16)
        line.num:SetTextColor(C.gold[1], C.gold[2], C.gold[3], 1)
    else
        local pick = PICKS[p.pick] or PICKS.wait
        num, bad = p.roll, p.bad
        line.name:SetText(string.upper(p.name))
        Kit.Place(line.name, line.btn, 48, mid, COL.NAME_W, 16)
        Paint(line.name, ClassOf(p.class))
        line.pick:SetText(pick[1])
        Kit.Place(line.pick, line.btn, 172, mid, 50, 16)
        Paint(line.pick, pick[2])
        SeatTag(line.tag, line.btn, bad and "CAN'T USE" or nil, 226, mid, 16)
        Kit.Place(line.num, line.btn, right - 26, mid, 26, 16)
        Paint(line.num, p.won and C.gold or C.muted)
    end
    line.num:SetText(num and tostring(num) or "")
end

local function Clamp(v, most) return math.max(0, math.min(v, math.max(0, most))) end

-- A thumb at the right edge of a list that does not fit; it only shows where you are, the wheel moves it.
local function PaintThumb(thumb, y, h, top, rows, total)
    thumb:SetShown(total > rows)
    if total <= rows then return end
    local size = math.max(12, math.floor(h * rows / total))
    Kit.Move(thumb, LAY.W - 5, y + math.floor((h - size) * top / (total - rows) + 0.5), 2, size)
end

local function Shown() return sample or shownRun or Runs()[1] end
G.Shown = Shown

local function When(run)
    local t = run.start or 0
    local ok, text = pcall(_G.date or function() return "" end, "%b %d %H:%M", t)
    return ok and text or ""
end

local function PickRun(run)
    shownRun, sample = run, nil
    view.who, view.open, view.top, view.ptop = nil, nil, 0, 0
    G.Refresh()
end

local function OpenMenu(anchor)
    local M = FS.MeterMenu
    if not M then return end
    local items = { { text = "RUNS", header = true } }
    for i, run in ipairs(Runs()) do
        items[#items + 1] = { text = i == 1 and "Latest run" or (run.name .. "  " .. When(run)), selected = Shown() == run,
            onClick = function() PickRun(run ~= Runs()[1] and run or nil) end }
    end
    if #items == 1 then items[2] = { text = "No runs yet", disabled = true } end
    M.Open(anchor, items)
end

local KEY_X, KEY_Y = "loot.logX", "loot.logY"       -- the top left corner, from the screen's bottom left, in UI units

local function SeatWindow()
    local x, y = Config and Config.Get(KEY_X), Config and Config.Get(KEY_Y)
    win:ClearAllPoints()
    if type(x) == "number" and type(y) == "number" then
        win:SetPoint("TOPLEFT", _G.UIParent, "BOTTOMLEFT", x, y)
    else
        win:SetPoint("TOP", _G.UIParent, "CENTER", 0, Kit.U(win, 300))
    end
end

local function Build()
    if win then return win end
    win = _G.CreateFrame("Frame", "ForeverSTUwaveLootLog", _G.UIParent)
    G.win = win
    win:Hide()
    if win.SetFrameStrata then win:SetFrameStrata("HIGH") end
    if win.SetClampedToScreen then win:SetClampedToScreen(true) end
    win:EnableMouse(true)
    win:SetMovable(true)
    win:SetSize(Kit.U(win, LAY.W), Kit.U(win, 300))
    win.plate = Kit.Plate(win, LAY.CUT, LAY.W, 300)
    Kit.PaintPlate(win.plate, C.ink, 0.96, C.violet, 1, 1)

    local bar = _G.CreateFrame("Frame", nil, win)
    win.bar = bar
    bar:EnableMouse(true)
    Kit.Place(bar, win, 0, 0, LAY.W, LAY.HEAD_H)
    bar:RegisterForDrag("LeftButton")
    bar:SetScript("OnDragStart", function() win:StartMoving() end)
    bar:SetScript("OnDragStop", function()
        win:StopMovingOrSizing()
        if win.SetUserPlaced then pcall(win.SetUserPlaced, win, false) end
        local x, y = Plain(Try(win.GetLeft, win)), Plain(Try(win.GetTop, win))
        if type(x) == "number" and type(y) == "number" and Config then
            Config.Set(KEY_X, x)
            Config.Set(KEY_Y, y)
        end
        SeatWindow()
    end)
    win.title = Text(bar, "name", 13, C.white)
    win.sub = Text(bar, "small", 11, C.muted)
    win.runs = Button(bar, function(self) OpenMenu(self) end)
    win.close = Button(bar, function() win:Hide() end)
    Kit.Rect(win, 1, LAY.HEAD_H - 1, LAY.W - 2, 1, C.line, 1, "ARTWORK", 2)

    win.heads = {}
    for _, h in ipairs({ { "PLAYER", COL.NAME, 90, "LEFT" }, { "NEEDED", COL.NEED + 6, 60, "LEFT" }, { "GREED", COL.GREED, COL.COUNT_W, "CENTER" },
        { "PASS", COL.PASS, COL.COUNT_W, "CENTER" }, { "WON", COL.WON, COL.COUNT_W, "CENTER" },
        { "CAN'T USE", LAY.W - COL.BAD_R - 66, 66, "RIGHT" } }) do
        local fs = Text(win, "small", 10, C.muted, h[4])
        fs:SetText(h[1])
        Kit.Place(fs, win, h[2], LAY.HEAD_H + 5, h[3], LAY.COLS_H - 6)
        win.heads[#win.heads + 1] = fs
    end
    win.players, win.lines = {}, {}
    for i = 1, LAY.PLAYERS do win.players[i] = BuildPlayer(i) end
    win.sec = _G.CreateFrame("Frame", nil, win)
    win.secTop = Kit.Rect(win.sec, 1, 0, LAY.W - 2, 1, C.line, 1, "ARTWORK", 2)
    win.secFoot = Kit.Rect(win.sec, 1, LAY.SEC_H - 1, LAY.W - 2, 1, C.line, 0.5, "ARTWORK", 2)
    win.label = Text(win.sec, "name", 11, C.text)
    win.all = Button(win.sec, function() view.who, view.open, view.top = nil, nil, 0; G.Refresh() end)
    for i = 1, LAY.LINES do win.lines[i] = BuildLine() end
    win.empty = Text(win, "small", 12, C.muted, "CENTER")
    win.thumb = Kit.Rect(win, 0, 0, 2, 10, C.cyan, 0.8, "OVERLAY", 3)
    win.pthumb = Kit.Rect(win, 0, 0, 2, 10, C.cyan, 0.8, "OVERLAY", 3)

    -- the wheel over the players scrolls the players (a raid), anywhere else the items
    if win.EnableMouseWheel then win:EnableMouseWheel(true) end
    win:SetScript("OnMouseWheel", function(_, delta)
        local over = false
        for _, row in ipairs(win.players) do
            if row.btn:IsShown() and row.btn.IsMouseOver and row.btn:IsMouseOver() then over = true end
        end
        if over then view.ptop = view.ptop - delta else view.top = view.top - delta * 2 end
        G.Refresh()
    end)
    win:SetScript("OnShow", function() G.fresh = false; G.Refresh(); G.Mark() end)
    win:SetScript("OnHide", function()
        sample = nil
        if FS.MeterMenu and FS.MeterMenu.IsOpen() then FS.MeterMenu.Close() end
    end)
    if type(_G.UISpecialFrames) == "table" then table.insert(_G.UISpecialFrames, "ForeverSTUwaveLootLog") end
    Kit.OnReseat(function()
        for fs in pairs(faces) do Face(fs) end
        SeatWindow()
        G.Refresh()
    end)
    SeatWindow()
    -- the key was there before the window it lights up for
    if FS.MicroBars and FS.MicroBars.WatchOwn then FS.MicroBars.WatchOwn("Loot") end
    return win
end

function G.Refresh()
    if not (win and win:IsShown()) then return end
    local run = Shown()
    local players = G.Players(run)
    local total = run and #run.rolls or 0

    -- the title: the place, how long and how many
    local left = 14
    local tw = math.min(Fit(win.title, run and string.upper(run.name or "?") or "LOOT LOG"), 220)
    Kit.Place(win.title, win.bar, left, 8, tw, 18)
    local x = SeatButton(win.close, win.bar, "X", LAY.W - 10, 8, 18)
    x = SeatButton(win.runs, win.bar, (sample and "SAMPLE" or (not shownRun or shownRun == Runs()[1]) and "LATEST" or string.upper(When(run))) .. " v", x - 6, 8, 18)
    local mins = run and math.max(1, math.floor(((run.last or 0) - (run.start or 0)) / 60 + 0.5)) or 0
    win.sub:SetText(run and ("%d min  %d roll%s"):format(mins, total, total == 1 and "" or "s") or "")
    Kit.Place(win.sub, win.bar, left + tw + 10, 9, math.max(10, x - left - tw - 16), 16)

    local rows = math.min(#players, LAY.PLAYERS)
    view.ptop = Clamp(view.ptop, #players - rows)
    local y = LAY.HEAD_H + LAY.COLS_H
    for i, row in ipairs(win.players) do
        local p = i <= rows and players[i + view.ptop] or nil
        row.who = p and p.name or nil
        row.btn:SetShown(p ~= nil)
        if p then
            Kit.Place(row.btn, win, LAY.PAD, y + (i - 1) * LAY.PLAYER_H, LAY.W - 2 * LAY.PAD, LAY.PLAYER_H)
            row.name:SetText(string.upper(p.name))
            Paint(row.name, ClassOf(p.class))
            row.need:SetText(tostring(p.need))
            -- the bar: needs as a share of the rolls this player was in for
            local lit = p.seen > 0 and math.floor(p.need / p.seen * LAY.CELLS + 0.5) or 0
            if p.need > 0 then lit = math.max(1, lit) end
            for c, cell in ipairs(row.cells) do
                local col = c <= lit and C.cyan or C.off
                cell:SetColorTexture(col[1], col[2], col[3], 1)
            end
            row.greed:SetText(tostring(p.greed)); row.pass:SetText(tostring(p.pass)); row.won:SetText(tostring(p.won))
            row.me:SetShown(p.me == true)
            SeatTag(row.bad, row.btn, p.bad > 0 and tostring(p.bad) or nil, LAY.W - LAY.PAD - COL.BAD_R, 4, 17, true)
            G.PaintPlayer(row)
        end
    end
    PaintThumb(win.pthumb, y, rows * LAY.PLAYER_H, view.ptop, rows, #players)
    for _, fs in ipairs(win.heads) do fs:SetShown(#players > 0) end
    y = #players > 0 and y + rows * LAY.PLAYER_H + 6 or LAY.HEAD_H

    local lines = G.Lines(run, view.who, view.open)
    win.sec:SetShown(total > 0)
    if total > 0 then
        Kit.Place(win.sec, win, 0, y, LAY.W, LAY.SEC_H)
        local count = total
        if view.who then
            count = 0
            for _, p in ipairs(players) do if p.name == view.who then count = p.need end end
        end
        win.label:SetText((view.who and string.upper(view.who) .. " NEEDED" or "ALL ROLLS") .. "  " .. count)
        Kit.Place(win.label, win.sec, 14, 6, 300, 16)
        win.all:SetShown(view.who ~= nil)
        if view.who then SeatButton(win.all, win.sec, "SHOW ALL", LAY.W - 14, 5, 18) end
        y = y + LAY.SEC_H + 6
    end
    local fit = math.min(#lines, LAY.LINES)
    view.top = Clamp(view.top, #lines - fit)
    for i, line in ipairs(win.lines) do
        Kit.Place(line.btn, win, LAY.PAD, y + (i - 1) * LAY.LINE_H, LAY.W - 2 * LAY.PAD, LAY.LINE_H)
        PaintLine(line, i <= fit and lines[i + view.top] or nil)
    end
    PaintThumb(win.thumb, y, fit * LAY.LINE_H, view.top, fit, #lines)
    y = y + fit * LAY.LINE_H
    local note = total == 0 and "No loot rolls yet. They show up here as your group rolls."
        or (#lines == 0 and "No needs in this run." or nil)
    win.empty:SetShown(note ~= nil)
    if note then
        win.empty:SetText(note)
        Kit.Place(win.empty, win, 10, y + 22, LAY.W - 20, 16)
        y = y + 60
    end
    win:SetSize(Kit.U(win, LAY.W), Kit.U(win, y + LAY.FOOT))
end

-------------------------------------------------------------------------------
-- Ways in
-------------------------------------------------------------------------------

function G.Toggle()
    if not G.started then return end
    Build()
    win:SetShown(not win:IsShown())
end

-- The dot on the micro menu key: rolls came in since the window was last open.
function G.Mark()
    local MB = FS.MicroBars
    if MB and MB.MarkOwn then MB.MarkOwn("Loot", G.fresh == true) end
end

function G.Changed()
    G.Mark()
    if win and win:IsShown() and not G.owed then
        G.owed = true
        Kit.Later(function() G.owed = false; G.Refresh() end)
    end
end

local function KeyTip()
    local run = Runs()[1]
    if not run then return "Run loot log", "Who won what, and who needed on what." end
    return "Run loot log", ("%s: %d roll%s"):format(run.name or "?", #run.rolls, #run.rolls == 1 and "" or "s")
end

-- LOG, a tab on the roll box's top right corner.
local function BuildTab()
    local box = RW.box
    if not box or G.tab then return end
    local tab = Button(box, G.Toggle)
    G.tab = tab
    local w, h = Fit(tab.text, "LOG") + 14, 17
    Kit.Place(tab, box, -10, 1, w, h, "BOTTOMRIGHT", "TOPRIGHT")
    Kit.Move(tab.fill, 0, 0, w, h)
    SeatEdge(tab.edge, w, h)
    Kit.Place(tab.text, tab, 0, 1, w, h - 2)
end

-------------------------------------------------------------------------------
-- The sample run
-------------------------------------------------------------------------------

function G.Sample()
    local who = { { "Gruk", "WARRIOR" }, { "Mira", "PRIEST" }, { "Tolwin", "HUNTER" }, { "Vexa", "MAGE" } }
    local me = Plain(Try(_G.UnitName, "player")) or "You"
    local _, class = Try(_G.UnitClass, "player")
    table.insert(who, 1, { me, Plain(class), true })
    local items = { { "Heavy Oak Helm", 3, 4 }, { "Rusty Mail Gloves", 2, 3 }, { "Silk Trimmed Robe", 2, 1 }, { "Hunter's Long Bow", 3 },
        { "Band of the Quiet Road", 2 }, { "Studded Leather Boots", 2, 2 }, { "Warden's Plate Belt", 3, 4 }, { "Cloak of Dusk", 2 } }
    local run = { name = "Sample run", start = 0, last = 47 * 60, rolls = {} }
    for i, it in ipairs(items) do
        local roll = { id = "s" .. i, name = it[1], quality = it[2], players = {} }
        local best
        for k, p in ipairs(who) do
            local pick = k == 2 and "need" or (i * k) % 5 == 1 and "need" or (i + k) % 3 == 0 and "greed" or "pass"
            local e = { name = p[1], class = p[2], me = p[3], pick = pick, roll = pick ~= "pass" and (i * 37 + k * 53) % 100 + 1 or nil }
            e.bad = pick == "need" and it[3] ~= nil and RW.CantUse({ classID = 4, subID = it[3] }, p[2]) or nil
            roll.players[k] = e
            if e.roll and (not best or (pick == "need" and best.pick ~= "need") or (pick == best.pick and e.roll > best.roll)) then best = e end
        end
        best.won = true
        run.rolls[i] = roll
    end
    return run
end

_G.SLASH_FSLOOT1 = "/fsloot"
if type(_G.SlashCmdList) == "table" then
    _G.SlashCmdList.FSLOOT = function(msg)
        if not G.started then
            if type(_G.print) == "function" then _G.print("|cff22e0ffSTUwave|r: the Loot module is off. Turn it on in /fsconfig, then reload.") end
            return
        end
        if type(msg) == "string" and msg:lower():find("sample") then
            Build()
            sample = G.Sample()
            view.who, view.open, view.top, view.ptop = nil, nil, 0, 0
            win:Show()
            G.Refresh()
            return
        end
        G.Toggle()
    end
end

-------------------------------------------------------------------------------
-- Events
-------------------------------------------------------------------------------

local was    -- the instance the player was in at the last zoning

function G.OnEvent(_, event, a, b)
    if event == "LOOT_HISTORY_UPDATE_DROP" then
        a, b = Plain(a), Plain(b)
        local lh = _G.C_LootHistory
        if a == nil or b == nil or not (lh and lh.GetSortedInfoForDrop) then return end
        local ok, drop = pcall(lh.GetSortedInfoForDrop, a, b)
        if ok then G.Take(tostring(a) .. ":" .. tostring(b), drop) end
    elseif event == "PLAYER_ENTERING_WORLD" then
        local key, _, inside = Place()
        if inside then
            if was ~= key then entered[key] = Now() end
            was = key
        elseif was then
            local run = Runs()[1]
            local mine = run and run.key == was and #run.rolls > 0 and Now() - (run.last or 0) < GAP
            was = nil
            if mine and Config and Config.Get(G.SETTING_AUTO.key) == true then
                Build()
                PickRun(nil)
                win:Show()
            end
        end
    elseif event == "CHAT_MSG_SYSTEM" then
        -- "Razorfen Kraul has been reset.": going back in is a new run
        local text, run = Plain(a), Runs()[1]
        local form = _G.INSTANCE_RESET_SUCCESS
        if type(text) == "string" and type(form) == "string" and run and type(run.name) == "string" and not run.over then
            local at, stop = form:find("%s", 1, true)
            if at and text == form:sub(1, at - 1) .. run.name .. form:sub(stop + 1) then run.over = true end
        end
    end
end

function G.Start()
    if G.started then return end
    G.started = true
    local events = _G.CreateFrame("Frame")
    G.events = events
    events:SetScript("OnEvent", G.OnEvent)
    for _, ev in ipairs({ "LOOT_HISTORY_UPDATE_DROP", "PLAYER_ENTERING_WORLD", "CHAT_MSG_SYSTEM" }) do pcall(events.RegisterEvent, events, ev) end
    BuildTab()
    local MB = FS.MicroBars
    if MB and MB.AddOwn then
        MB.AddOwn({ name = "Loot", order = 1, setting = G.SETTING_KEY.key, icon = "Interface\\Icons\\INV_Box_01", fam = "house_cyan",
            window = "ForeverSTUwaveLootLog", tip = KeyTip, click = G.Toggle })
    end
end

local MS = FS.ModuleSwitch
if MS and MS.WhenOn then MS.WhenOn("m.loot", G.Start) else G.Start() end
