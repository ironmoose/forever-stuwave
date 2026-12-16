-- Forever STUwave: flight map names and map art (TaxiFrame)
-- The fixed flight map shows bare markers, so finding a destination meant hovering every one. Two additions, each with its
-- own switch on /fsconfig, Window skins, Windows tab:
--
-- NAMES (`skins.taxiNames`): every shown node gets its short name (the part of TaxiNodeName before the comma) on a dark
-- plate beside its marker. The plates are laid out greedily, the current node first, then the reachable ones: each tries
-- right, left, above and below its marker and takes the spot that covers the fewest other markers and plates and stays
-- inside the map. They sit on our own mouse-disabled frame above the node buttons, so every click and tooltip is stock.
--
-- MAP ART (`skins.taxiMap`): the parchment is swapped for the continent's own world map art with the zone names on it. The
-- art is placed by FITTING, not by a table: C_TaxiMap.GetAllTaxiNodes(continent) gives each node in continent map space
-- and TaxiNodePosition(slot) gives the same node in flight map space, so a least squares fit per axis says where the
-- continent's art sits on the flight map. The fit needs three nodes that spread out on both axes and must land every node
-- within a few pixels; otherwise nothing changes and the parchment stays (and /fscheck taxi says why). The tiles are cropped
-- to the map by texture coordinates and drawn on TaxiRouteMap's BACKGROUND layer, under the stock route lines and buttons.
-- The parchment (TaxiFrame.InsetBg) is left alone: a dark sea fill on TaxiRouteMap covers it while the art shows, and
-- hiding the fill brings it straight back when the switch is turned off.
--
-- Skin only: no SetScript, no reparent, no re-anchor of a Blizzard frame; one OnShow post-hook on TaxiFrame.

local _, FS = ...

local Theme, PanelSkins, Kit, Q = FS.Theme, FS.PanelSkins, FS.ControlKit, FS.QuestSkin
if not (Theme and PanelSkins and Kit and Q and Q.colors and Q.Mono) then return end

local TA = {}
FS.TaxiAtlas = TA

local C = Q.colors
local Plain, Try = Kit.Plain, Kit.Try
local Config = FS.Config

TA.SETTINGS = {
    names = { key = "skins.taxiNames", default = true, label = "Flight map names",
        tip = "Shows the name of every flight point on the flight map, so you do not have to hover each one." },
    map = { key = "skins.taxiMap", default = true, label = "Flight map world art",
        tip = "Draws the continent's world map, with zone names, under the flight points in place of the parchment. "
            .. "Where the map cannot be lined up with the flight points the parchment stays." },
}
if Config and Config.RegisterDefault then
    for _, s in pairs(TA.SETTINGS) do Config.RegisterDefault(s.key, s.default) end
end

local function On(which)
    local s = TA.SETTINGS[which]
    if not (Config and Config.Get) then return s.default end
    local ok, v = pcall(Config.Get, s.key)
    if not ok or v == nil then return s.default end
    return v and true or false
end

local LOOK = {
    namePx = 11, zonePx = 12,
    padX = 3, padY = 1,             -- physical px of plate round the name
    gap = 13,                       -- physical px from a marker's centre to its plate
    marker = 11,                    -- physical px half size of a marker, for the layout
    plateAlpha = 0.82,
    artTint = 0.9,                  -- the art a touch darker so the plates and markers stay on top of it
    fitTolerance = 6,               -- flight map px a node may sit off the fitted art before the fit is refused
}
TA.LOOK = LOOK

local logged = {}
local function Step(name, fn, ...)
    local ok, err = pcall(fn, ...)
    if not ok and not logged[name] then
        logged[name] = true
        FS.LogDegradeOnce("taxiatlas:" .. name, ("|cffff4488Forever STUwave|r: flight map step '%s' failed: %s"):format(name, tostring(err)))
    end
    return ok
end

local S = { plates = {}, tiles = {}, zones = {}, last = {}, hooked = setmetatable({}, { __mode = "k" }) }
TA.state = S

-------------------------------------------------------------------------------
-- Names
-------------------------------------------------------------------------------

local function ShortName(index)
    local name = Plain(Try(_G.TaxiNodeName, index))
    if type(name) ~= "string" or name == "" then return nil end
    return (name:match("^([^,]+)") or name):gsub("%s+$", "")
end
TA.ShortName = ShortName

local function Overlay(map)
    if S.overlay then return S.overlay end
    local f = CreateFrame("Frame", nil, map)
    f:SetAllPoints(map)
    if f.EnableMouse then f:EnableMouse(false) end
    S.overlay = f
    return f
end

local function Plate(i)
    local p = S.plates[i]
    if p then return p end
    local host = S.overlay
    p = {}
    p.edge = host:CreateTexture(nil, "ARTWORK", nil, 1)
    p.fill = host:CreateTexture(nil, "ARTWORK", nil, 2)
    p.text = host:CreateFontString(nil, "OVERLAY")
    S.plates[i] = p
    return p
end

local function HidePlate(p)
    p.edge:Hide() p.fill:Hide() p.text:Hide()
end

local function Kind(index)
    local t = Plain(Try(_G.TaxiNodeGetType, index))
    if t == "CURRENT" then return "current" end
    if t == "REACHABLE" then return "reachable" end
    return "unreachable"
end

local function Overlaps(a, b)
    local w = math.min(a.r, b.r) - math.max(a.l, b.l)
    local h = math.min(a.t, b.t) - math.max(a.b, b.b)
    if w <= 0 or h <= 0 then return 0 end
    return w * h
end

-- Pure layout, in physical pixels with y up from the map's bottom left: nodes = { { x, y, w, h, prio } }, returns the
-- chosen rect per node. Kept free of frames so the harness can drive it.
function TA.Layout(nodes, mapW, mapH)
    local g, m = LOOK.gap, LOOK.marker
    local taken = {}
    for _, n in ipairs(nodes) do
        taken[#taken + 1] = { l = n.x - m, r = n.x + m, b = n.y - m, t = n.y + m, marker = n }
    end
    local order = {}
    for i, n in ipairs(nodes) do order[i] = i end
    table.sort(order, function(a, b)
        local pa, pb = nodes[a].prio or 9, nodes[b].prio or 9
        if pa ~= pb then return pa < pb end
        return a < b
    end)
    local out = {}
    for _, i in ipairs(order) do
        local n = nodes[i]
        local w, h = n.w, n.h
        local spots = {
            { l = n.x + g, b = n.y - math.floor(h / 2) },
            { l = n.x - g - w, b = n.y - math.floor(h / 2) },
            { l = n.x - math.floor(w / 2), b = n.y + g - 2 },
            { l = n.x - math.floor(w / 2), b = n.y - g + 2 - h },
        }
        local best, bestScore
        for k, s in ipairs(spots) do
            local rect = { l = s.l, r = s.l + w, b = s.b, t = s.b + h }
            local score = k * 0.01
            for _, o in ipairs(taken) do
                if o.marker ~= n then score = score + Overlaps(rect, o) end
            end
            local outside = w * h - Overlaps(rect, { l = 0, r = mapW, b = 0, t = mapH })
            score = score + outside * 4
            if not bestScore or score < bestScore then best, bestScore = rect, score end
        end
        out[i] = best
        taken[#taken + 1] = best
    end
    return out
end

local function PaintPlate(p, rect, ppu, kind, hover)
    local host = S.overlay
    local k = 1 / ppu
    local color = (kind == "current" and C.pink) or (kind == "reachable" and C.text) or C.muted
    if hover then color = C.cyan end
    local edge = (kind == "current" and C.pink) or (hover and C.cyan) or C.dim
    local function Seat(t, inset)
        t:ClearAllPoints()
        t:SetPoint("BOTTOMLEFT", host, "BOTTOMLEFT", (rect.l + inset) * k, (rect.b + inset) * k)
        t:SetSize((rect.r - rect.l - 2 * inset) * k, (rect.t - rect.b - 2 * inset) * k)
        t:Show()
    end
    p.edge:SetColorTexture(edge[1], edge[2], edge[3], 0.9)
    Seat(p.edge, 0)
    p.fill:SetColorTexture(C.ink[1], C.ink[2], C.ink[3], LOOK.plateAlpha)
    Seat(p.fill, 1)
    p.text:SetTextColor(color[1], color[2], color[3], 1)
    p.text:ClearAllPoints()
    p.text:SetPoint("CENTER", host, "BOTTOMLEFT", (rect.l + rect.r) / 2 * k, (rect.b + rect.t) / 2 * k)
    p.text:Show()
end

function TA.RefreshNames()
    local map = _G.TaxiRouteMap
    if type(map) ~= "table" then return end
    local host = Overlay(map)
    for _, p in pairs(S.plates) do HidePlate(p) end
    S.last.names = 0
    if not On("names") or not (_G.TaxiFrame and _G.TaxiFrame:IsShown()) then return end
    local count = Plain(Try(_G.NumTaxiNodes))
    if type(count) ~= "number" then return end
    local ppu = Kit.Ppu(host)
    local left, bottom = Plain(Try(host.GetLeft, host)), Plain(Try(host.GetBottom, host))
    local mw, mh = Plain(Try(host.GetWidth, host)), Plain(Try(host.GetHeight, host))
    if type(left) ~= "number" or type(bottom) ~= "number" or type(mw) ~= "number" or type(mh) ~= "number" then return end
    local level = Plain(Try(map.GetFrameLevel, map)) or 1
    local nodes, plates = {}, {}
    for i = 1, count do
        local button = _G["TaxiButton" .. i]
        local name = ShortName(i)
        if type(button) == "table" and button:IsShown() and name then
            local bl = Plain(Try(button.GetFrameLevel, button))
            if type(bl) == "number" and bl >= level then level = bl end
            local cx, cy = button:GetCenter()
            local scale = button:GetEffectiveScale() / host:GetEffectiveScale()
            if type(cx) == "number" and type(cy) == "number" then
                local p = Plate(#nodes + 1)
                Q.Mono(p.text, host, LOOK.namePx, C.text)
                p.text:SetText(name)
                local tw = math.ceil((p.text:GetStringWidth() or 0) * ppu)
                local th = math.ceil((p.text:GetStringHeight() or 0) * ppu)
                local kind = Kind(i)
                nodes[#nodes + 1] = {
                    x = math.floor((cx * scale - left) * ppu + 0.5), y = math.floor((cy * scale - bottom) * ppu + 0.5),
                    w = tw + 2 * LOOK.padX + 2, h = th + 2 * LOOK.padY + 2,
                    prio = (kind == "current" and 1) or (kind == "reachable" and 2) or 3,
                    kind = kind, button = button,
                }
                plates[#nodes] = p
            end
        end
    end
    host:SetFrameLevel(level + 2)
    local rects = TA.Layout(nodes, math.floor(mw * ppu), math.floor(mh * ppu))
    for i, n in ipairs(nodes) do
        PaintPlate(plates[i], rects[i], ppu, n.kind, n.button:IsMouseOver())
        plates[i].node, plates[i].rect = n, rects[i]
        if not S.hooked[n.button] then
            S.hooked[n.button] = true
            Kit.HookScript(n.button, "OnEnter", function() TA.RepaintHover() end)
            Kit.HookScript(n.button, "OnLeave", function() TA.RepaintHover() end)
        end
    end
    S.last.names = #nodes
end

-------------------------------------------------------------------------------
-- Map art
-------------------------------------------------------------------------------

local function Continent()
    local id = Plain(Try(C_Map and C_Map.GetBestMapForUnit, "player"))
    local cont = _G.Enum and _G.Enum.UIMapType and _G.Enum.UIMapType.Continent or 2
    for _ = 1, 8 do
        if type(id) ~= "number" then return nil end
        local info = Try(C_Map.GetMapInfo, id)
        if type(info) ~= "table" then return nil end
        if info.mapType == cont then return id end
        id = info.parentMapID
    end
    return nil
end

-- Least squares per axis: flight map x = ax * map u + bx (and y likewise), from the nodes both APIs know. Returns the fit
-- and the worst miss in flight map px, or nil and a reason.
function TA.Fit(pairsList, w, h)
    local n = #pairsList
    if n < 3 then return nil, ("only %d nodes to fit"):format(n) end
    local function Axis(ui, ti)
        local su, st, suu, sut = 0, 0, 0, 0
        for _, p in ipairs(pairsList) do
            su, st = su + p[ui], st + p[ti]
            suu, sut = suu + p[ui] * p[ui], sut + p[ui] * p[ti]
        end
        local d = n * suu - su * su
        if math.abs(d) < 1e-9 then return nil end
        local a = (n * sut - su * st) / d
        return a, (st - a * su) / n
    end
    local ax, bx = Axis(1, 3)
    local ay, by = Axis(2, 4)
    if not ax or not ay or ax <= 0 or ay <= 0 then return nil, "nodes do not spread on both axes" end
    local worst = 0
    for _, p in ipairs(pairsList) do
        local dx, dy = (ax * p[1] + bx - p[3]) * w, (ay * p[2] + by - p[4]) * h
        worst = math.max(worst, math.sqrt(dx * dx + dy * dy))
    end
    return { ax = ax, bx = bx, ay = ay, by = by, worst = worst }
end

local function FitPairs(mapID)
    local list = {}
    local nodes = Try(C_TaxiMap and C_TaxiMap.GetAllTaxiNodes, mapID)
    if type(nodes) ~= "table" then return list end
    for _, node in ipairs(nodes) do
        local slot = Plain(node.slotIndex)
        local pos = node.position
        local u, v = pos and Plain(pos.x), pos and Plain(pos.y)
        if type(slot) == "number" and type(u) == "number" and type(v) == "number" and not node.isMapLayerTransition then
            -- Plain passes one value on, so each coordinate is checked on its own (live 2026-12-16: a single
            -- Plain(Try(...)) dropped y and left the fit with no nodes)
            local x, y = Try(_G.TaxiNodePosition, slot)
            x, y = Plain(x), Plain(y)
            if type(x) == "number" and type(y) == "number" and (x ~= 0 or y ~= 0) then
                list[#list + 1] = { u, v, x, y, name = node.name }
            end
        end
    end
    return list
end
TA.FitPairs = FitPairs

local function HideArt()
    for _, t in ipairs(S.tiles) do t:Hide() end
    for _, z in ipairs(S.zones) do z:Hide() end
    if S.sea then S.sea:Hide() end
end

local function Tile(i, map)
    local t = S.tiles[i]
    if not t then
        t = map:CreateTexture(nil, "BACKGROUND", nil, 1)
        S.tiles[i] = t
    end
    return t
end

local function Zone(i, map)
    local z = S.zones[i]
    if not z then
        z = map:CreateFontString(nil, "BORDER")
        S.zones[i] = z
    end
    return z
end

function TA.RefreshArt()
    local map, win = _G.TaxiRouteMap, _G.TaxiFrame
    if type(map) ~= "table" or type(win) ~= "table" then return end
    HideArt()
    S.last.art = "off"
    if not On("map") or not win:IsShown() then return end
    if not (C_Map and C_Map.GetMapArtLayers and C_Map.GetMapArtLayerTextures and C_TaxiMap) then
        S.last.art = "map art API missing" return
    end
    local mapID = Continent()
    if not mapID then S.last.art = "no continent for the player" return end
    local w, h = Plain(Try(map.GetWidth, map)), Plain(Try(map.GetHeight, map))
    if type(w) ~= "number" or type(h) ~= "number" or w <= 0 or h <= 0 then S.last.art = "map has no size" return end
    local pairsList = FitPairs(mapID)
    local fit, why = TA.Fit(pairsList, w, h)
    S.last.mapID, S.last.pairs, S.last.fit = mapID, #pairsList, fit
    if not fit then S.last.art = why return end
    if fit.worst > LOOK.fitTolerance then S.last.art = ("fit misses by %.1f px"):format(fit.worst) return end
    local layers = Try(C_Map.GetMapArtLayers, mapID)
    local layer = type(layers) == "table" and layers[1]
    local textures = Try(C_Map.GetMapArtLayerTextures, mapID, 1)
    if type(layer) ~= "table" or type(textures) ~= "table" then S.last.art = "no art layer" return end
    local LW, LH, TW, TH = layer.layerWidth, layer.layerHeight, layer.tileWidth, layer.tileHeight
    if not (LW and LH and TW and TH and LW > 0 and LH > 0) then S.last.art = "art layer has no size" return end
    local cols, rows = math.ceil(LW / TW), math.ceil(LH / TH)
    -- the art's rect on the map, in map units from the TOP left (TaxiNodePosition y runs down from the top)
    local artL, artT, artW, artH = fit.bx * w, fit.by * h, fit.ax * w, fit.ay * h
    local tint = LOOK.artTint
    local n = 0
    for col = 1, cols do
        for row = 1, rows do
            local file = textures[(row - 1) * cols + col]
            -- this tile's part of the layer (the last row and column run past it), in layer px
            local u0, v0 = (col - 1) * TW, (row - 1) * TH
            local u1, v1 = math.min(u0 + TW, LW), math.min(v0 + TH, LH)
            -- to map units, then cropped to the map
            local l, r = artL + u0 / LW * artW, artL + u1 / LW * artW
            local t, b = artT + v0 / LH * artH, artT + v1 / LH * artH
            local cl, cr, ct, cb = math.max(l, 0), math.min(r, w), math.max(t, 0), math.min(b, h)
            if file and cr > cl and cb > ct then
                n = n + 1
                local tex = Tile(n, map)
                tex:SetTexture(file, nil, nil, "TRILINEAR")
                local fx0 = (u0 + (cl - l) / (r - l) * (u1 - u0) - u0) / TW
                local fx1 = (u0 + (cr - l) / (r - l) * (u1 - u0) - u0) / TW
                local fy0 = (v0 + (ct - t) / (b - t) * (v1 - v0) - v0) / TH
                local fy1 = (v0 + (cb - t) / (b - t) * (v1 - v0) - v0) / TH
                tex:SetTexCoord(fx0, fx1, fy0, fy1)
                tex:ClearAllPoints()
                tex:SetPoint("TOPLEFT", map, "TOPLEFT", cl, -ct)
                tex:SetSize(cr - cl, cb - ct)
                tex:SetVertexColor(tint, tint, tint, 1)
                tex:Show()
            end
        end
    end
    if n == 0 then S.last.art = "no tile landed on the map" return end
    if not S.sea then
        S.sea = map:CreateTexture(nil, "BACKGROUND", nil, 0)
        S.sea:SetAllPoints(map)
    end
    S.sea:SetColorTexture(C.ink[1], C.ink[2], C.ink[3], 1)
    S.sea:Show()
    -- zone names at the middle of each zone's rect on the continent
    local zones = Try(C_Map.GetMapChildrenInfo, mapID, _G.Enum and _G.Enum.UIMapType and _G.Enum.UIMapType.Zone or 3, false)
    local z = 0
    if type(zones) == "table" then
        for _, info in ipairs(zones) do
            local minX, maxX, minY, maxY = Try(C_Map.GetMapRectOnMap, info.mapID, mapID)
            minX, maxX, minY, maxY = Plain(minX), Plain(maxX), Plain(minY), Plain(maxY)
            if type(minX) == "number" and type(maxY) == "number" and type(info.name) == "string" then
                local x = artL + (minX + maxX) / 2 * artW
                local y = artT + (minY + maxY) / 2 * artH
                if x > 0 and x < w and y > 0 and y < h then
                    z = z + 1
                    local fs = Zone(z, map)
                    Q.Mono(fs, map, LOOK.zonePx, C.text)
                    fs:SetTextColor(1, 0.95, 0.85, 0.7)
                    fs:SetText(info.name)
                    fs:ClearAllPoints()
                    fs:SetPoint("CENTER", map, "TOPLEFT", math.floor(x + 0.5), -math.floor(y + 0.5))
                    fs:Show()
                end
            end
        end
    end
    S.last.art = ("drawn: %d tiles, %d zones, fit within %.1f px"):format(n, z, fit.worst)
end

-------------------------------------------------------------------------------
-- Drive
-------------------------------------------------------------------------------

function TA.Refresh()
    Step("art", TA.RefreshArt)
    Step("names", TA.RefreshNames)
end

local function RepaintHover()
    if not S.overlay then return end
    local ppu = Kit.Ppu(S.overlay)
    for _, p in pairs(S.plates) do
        if p.node and p.rect and p.text:IsShown() then
            Step("hover", PaintPlate, p, p.rect, ppu, p.node.kind, p.node.button:IsMouseOver())
        end
    end
end
TA.RepaintHover = RepaintHover

local function Build()
    local win = _G.TaxiFrame
    if type(win) ~= "table" or S.built then return end
    S.built = true
    -- after the stock OnShow placed the buttons, and once more next frame when their rects have settled
    Kit.HookScript(win, "OnShow", function()
        TA.Refresh()
        if C_Timer and C_Timer.After then C_Timer.After(0, TA.Refresh) end
    end)
    if Config and Config.OnChange then
        for _, s in pairs(TA.SETTINGS) do Config.OnChange(s.key, TA.Refresh) end
    end
    if win:IsShown() then TA.Refresh() end
end

PanelSkins.DeferCombat(Build)
