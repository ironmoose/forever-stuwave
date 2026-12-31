#!/usr/bin/env python3
"""Runs the real Modules/Skins/DurabilityKnight.lua (with HudAlerts.lua, whose palette it wears) headless against a stock
DurabilityFrame and a mock gear set.

Pinned: a piece takes its state and its percent from the worst of its slots (wrists join the hands, the cloak the chest, the
ranged slot the off hand); each of the five looks (doll, equalizer, card, shield, ring; mockups/durability-2026-12-04.html) builds
at the mockup's size with no degrade and paints a sound piece cyan or dim, a worn one amber, a low one pink and a broken one pink;
the equalizer lights a piece's cells to its percent, the card lists the damaged pieces worst first (four at most) and adds REPAIR
when one is broken, the shield fills to the worst percent and cracks when low, the ring covers every pixel once with nine pieces
in order; the look setting switches the look live and only one look's frame shows; the figure hides while nothing is under half;
low and broken pieces blink and a broken plate breathes; a secret durability value is skipped and never compared; the master
switch hides the figure and gives the stock doll back, the sub switches turn the blink and the percent off; the stock
DurabilityFrame is held at alpha 0 with no script, attribute or move written on it; the layout editor shows a worn sample; the
seat is the top right corner and a pixel scale change keeps each look's size; the colours follow the HUD palette live. The shared
wear data (FS.DataBarDurability) is a stub here with the same shape; databar-harness.py pins the real one. Run
`python3 tools/durabilityknight-harness.py [--png debug/dk]`. The mock is NOT the real client.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charskin_support import Harness  # noqa: E402

BLIZZARD = r"""
local blz, tex, fstring = BLZ.blz, BLZ.tex, BLZ.fstring

NOW = 100
function GetTime() return NOW end
-- one frame of the shared animation ticker (the Kit makes one hidden frame with one OnUpdate)
function Tick(dt)
    NOW = NOW + dt
    for _, o in ipairs(ALL) do
        if o.scripts.OnUpdate and not o.blizz then o.scripts.OnUpdate(o, dt) end
    end
end

-- Theme.lua owns FS.IsSecret and asks the client's issecretvalue; the mock's secret is a table marked __secret, and the number
-- SECRET_NUMBER stands in for a secret that still reports type "number" (the real client's does), which only an explicit guard catches
SECRET_NUMBER = -777
function issecretvalue(v) return (type(v) == "table" and v.__secret == true) or v == SECRET_NUMBER end

REPAIR_ARMOR_TOOLTIP_TITLE = "Your armor is damaged"
REPAIR_ARMOR_TOOLTIP_BROKEN = "Some of your armor is broken"
REPAIR_ARMOR_TOOLTIP_BREAKING = "Some of your armor is wearing out"
GameTooltip = { lines = {}, shown = false }
function GameTooltip:SetOwner(o) self.owner, self.lines, self.shown = o, {}, false end
function GameTooltip:SetText(t) self.lines[#self.lines + 1] = t end
function GameTooltip:AddLine(t) self.lines[#self.lines + 1] = t end
function GameTooltip:AddDoubleLine(a, b) self.lines[#self.lines + 1] = a .. ' ' .. b end
function GameTooltip:GetOwner() return self.owner end
function GameTooltip:Show() self.shown = true end
function GameTooltip:Hide() self.shown = false end

-- The shared pieces the knight finds when the real addon runs, in place of Config.lua, LayoutEdit.lua and DataBar.lua: a config
-- store with the real shape (RegisterDefault, Get, Set, OnChange), a layout editor that records who listens, and the wear data
-- with the thresholds and slot walk of DataBar.lua (databar-harness.py pins the real ones). FS is made by Load, so the seed rides
-- on the first write of the global.
STORE, DEFAULTS, CALLBACKS, EDIT_FNS, EDITING = {}, {}, {}, {}, false
setmetatable(_G, { __newindex = function(t, k, v)
    rawset(t, k, v)
    if k ~= "FS" or type(v) ~= "table" then return end
    setmetatable(_G, nil)
    v.Config = {
        RegisterDefault = function(key, value) DEFAULTS[key] = value end,
        Get = function(key) local x = STORE[key]; if x == nil then return DEFAULTS[key] end return x end,
        Set = function(key, value)
            local old = STORE[key]; if old == nil then old = DEFAULTS[key] end
            STORE[key] = value
            local new = value; if new == nil then new = DEFAULTS[key] end
            if old ~= new then for _, fn in ipairs(CALLBACKS[key] or {}) do fn(new, old, key) end end
        end,
        OnChange = function(key, fn) CALLBACKS[key] = CALLBACKS[key] or {}; table.insert(CALLBACKS[key], fn) end,
    }
    v.LayoutEdit = {
        OnEditChanged = function(fn) EDIT_FNS[#EDIT_FNS + 1] = fn end,
        IsEditing = function() return EDITING end,
    }
    v.DataBarDurability = {
        WARN = 50, LOW = 20,
        Pieces = function()
            local out = {}
            for slot = 1, 19 do
                local cur, max = GetInventoryItemDurability(slot)
                if cur and max and not FS.IsSecret(cur) and not FS.IsSecret(max) and max > 0 then
                    out[#out + 1] = { slot = slot, name = "Slot " .. slot, cur = cur, max = max, pct = cur / max * 100 }
                end
            end
            return out
        end,
    }
end })
function SetEditing(on)
    EDITING = on
    for _, fn in ipairs(EDIT_FNS) do fn(on) end
end

-- Blizzard_DurabilityFrame: 60 x 75, strata LOW, an Edit Mode managed frame that shows its regions by alert status. The doll
-- is shown here, as it is while something is worn.
local build = BuildBlizzard
function BuildBlizzard()
    STOCK = blz("Frame", "DurabilityFrame", UIParent, 60, 75, "TOPRIGHT", -20, -200)
    STOCK.shown = true
    STOCK.mouse = true
    function STOCK:IsMouseEnabled() return self.mouse == true end
    STOCK.scripts.OnEnter = function() end
    STOCK.scripts.OnLeave = function() end
    for _, n in ipairs({ "Head", "Shoulders", "Chest", "Waist", "Legs", "Feet", "Wrists", "Hands", "Weapon", "Shield", "Ranged" }) do
        local t = tex(STOCK, "Durability" .. n, "ARTWORK")
        t.vertex = { 1, 0.82, 0.18, 1 }
    end
    STOCK_POINTS = #STOCK.points
    STOCK_X, STOCK_Y = STOCK.points[1].x, STOCK.points[1].y
    GEAR = {}
    EDITING = false
end
"""

H = Harness({"HudAlerts": "Modules/Skins/HudAlerts.lua", "DurabilityKnight": "Modules/Skins/DurabilityKnight.lua"}, BLIZZARD)
case = H.case

PRE = """
local DK = FS.DurabilityKnight
assert(DK, 'FS.DurabilityKnight is missing')
local S = DK.state
local C = FS.HudAlerts.C
local Kit = FS.ControlKit
local cfg = FS.Config
local function gear(map)
    GEAR = {}
    for slot, v in pairs(map) do GEAR[slot] = { 3, v[1], v[2] or 100 } end
    Fire('UPDATE_INVENTORY_DURABILITY')
end
local function style(name) cfg.Set('hud.durability.style', name) end
local function rgb(c) return string.format('%.3f,%.3f,%.3f', c[1], c[2], c[3]) end
local function colorOf(t) return rgb(t.color) end
local function look() return S.looks[DK.Style()] end
local function nodegrade() assert(#DEGRADED == 0, table.concat(DEGRADED, ' | ')) end
-- worn: chest 42, legs 47; low adds feet 31 and a chest at 17; broken puts the chest at 0 and the feet at 12
local WORN = { [1] = { 80 }, [3] = { 71 }, [5] = { 42 }, [10] = { 88 }, [6] = { 64 }, [7] = { 47 }, [8] = { 69 }, [16] = { 58 }, [17] = { 93 } }
local LOW = { [1] = { 63 }, [3] = { 55 }, [5] = { 17 }, [10] = { 72 }, [6] = { 49 }, [7] = { 44 }, [8] = { 31 }, [16] = { 66 }, [17] = { 80 } }
local BROKEN = { [1] = { 55 }, [3] = { 41 }, [5] = { 0 }, [10] = { 60 }, [6] = { 38 }, [7] = { 38 }, [8] = { 12 }, [16] = { 52 }, [17] = { 70 } }
"""

case("State: each piece takes the worst of its slots, a tier and a percent per piece, the overall tier, the worst percent and its piece", PRE + """
    gear({ [1] = { 100 }, [3] = { 41 }, [5] = { 100 }, [15] = { 12 }, [6] = { 100 }, [7] = { 100 }, [8] = { 100 },
           [9] = { 100 }, [10] = { 30 }, [16] = { 0 }, [17] = { 100 }, [18] = { 19 } })
    local st = DK.State()
    assert(st.show and st.tier == 'broken', 'overall: ' .. tostring(st.tier))
    assert(st.pieces.head == 'ok' and st.pieces.waist == 'ok' and st.pieces.legs == 'ok' and st.pieces.feet == 'ok', 'a sound piece is not ok')
    assert(st.pieces.shoulders == 'worn' and Near(st.pcts.shoulders, 41), 'shoulders')
    assert(st.pieces.chest == 'low' and Near(st.pcts.chest, 12), 'the cloak (slot 15) did not join the chest')
    assert(st.pieces.hands == 'worn' and Near(st.pcts.hands, 30), 'the wrists and hands are one piece')
    assert(st.pieces.mh == 'broken' and st.pcts.mh == 0, 'main hand')
    assert(st.pieces.oh == 'low' and Near(st.pcts.oh, 19), 'the ranged slot did not join the off hand')
    assert(Near(st.pct, 0) and st.worst == 'mh', 'worst: ' .. tostring(st.pct) .. ' ' .. tostring(st.worst))
    gear({ [1] = { 100 }, [3] = { 49.9 }, [5] = { 20 }, [7] = { 19.9 } })
    st = DK.State()
    assert(st.pieces.shoulders == 'worn' and st.pieces.chest == 'worn' and st.pieces.legs == 'low', 'edges')
    assert(st.tier == 'low' and Near(st.pct, 19.9) and st.worst == 'legs', 'tier ' .. st.tier)
    gear({ [1] = { 50 }, [3] = { 100 } })
    st = DK.State()
    assert(st.tier == 'ok' and not st.show, 'exactly 50 percent is not worn')
    gear({})
    st = DK.State()
    assert(not st.show and st.pct == nil and st.worst == nil, 'nothing equipped')
    nodegrade()
""")

case("every look builds at the mockup's size, seated by the top right corner, and only the picked look's frame shows", PRE + """
    local want = { doll = { 50, 74 }, eq = { 82, 78 }, shield = { 44, 66 }, ring = { 60, 74 } }
    assert(DK.Style() == 'eq', 'the default look is not the equalizer: ' .. DK.Style())
    gear(WORN)
    for _, name in ipairs(DK.STYLES) do
        style(name)
        assert(S.root.shown, name .. ' not shown')
        local W, Hh = Kit.SizePx(S.root)
        local w, h = DK.SizeOf(name, DK.State())
        assert(W == w and Hh == h, name .. ' size ' .. tostring(W) .. 'x' .. tostring(Hh) .. ' want ' .. w .. 'x' .. h)
        if want[name] then assert(w == want[name][1] and h == want[name][2], name .. ' is not the mockup size') end
        for other, l in pairs(S.looks) do assert(l.frame.shown == (other == name), other .. ' frame shown with ' .. name) end
    end
    local L = FS.Layout.durability
    assert(L.point == 'TOPRIGHT' and L.relPoint == 'CENTER' and L.noSize, 'seat entry')
    assert(L.x + 0 == 983 and L.y + 0 == 433, 'seat moved')
    assert(FS.Layout._applied[S.root] and FS.Layout._applied[S.root].id == 'durability', 'not seated by the durability entry')
    nodegrade()
""")

case("doll: a sound piece is a cyan outline over glass, a worn one fills amber, a low one pink, a broken one goes hollow pink", PRE + """
    style('doll')
    gear(BROKEN)
    local L = look()
    local head = L.parts.head[1]
    assert(colorOf(head.fill) == rgb(C.cyan) and head.fill.color[4] < 0.2, 'sound glass')
    assert(head.edges[1].shown ~= false and colorOf(head.edges[1]) == rgb(C.cyan), 'sound outline')
    local sh = L.parts.shoulders[1]
    assert(colorOf(sh.fill) == rgb(C.amber) and sh.fill.color[4] == 1 and sh.edges[1].shown == false, 'worn fill')
    local feet = L.parts.feet[1]
    assert(colorOf(feet.fill) == rgb(C.pink), 'low fill')
    local chest = L.parts.chest[1]
    assert(colorOf(chest.fill) == rgb(C.ink) and colorOf(chest.edges[1]) == rgb(C.pink) and chest.edges[1].shown ~= false, 'broken is not hollow pink')
    assert(L.chipText.text == '0%' and rgb(L.chipText.textColor) == rgb(C.pink), 'chip ' .. tostring(L.chipText.text))
    for piece, list in pairs(DK.DOLL_PARTS) do
        for _, r in ipairs(list) do assert(r[1] >= 1 and r[2] >= 1 and r[1] + r[3] <= 49 and r[2] + r[4] <= 58, piece .. ' leaves the plate or meets the chip') end
    end
    nodegrade()
""")

case("equalizer: a piece's column lights ceil(percent / 10) cells in its colour, the worst piece's tick lights, the percent reads the worst", PRE + """
    style('eq')
    gear(LOW)
    local L = look()
    local function lit(piece)
        local n = 0
        for _, cell in ipairs(L.cols[piece]) do if colorOf(cell) ~= rgb(C.cell) then n = n + 1 end end
        return n
    end
    assert(lit('chest') == 2 and colorOf(L.cols.chest[1]) == rgb(C.pink), 'chest 17: ' .. lit('chest'))
    assert(lit('feet') == 4 and colorOf(L.cols.feet[1]) == rgb(C.amber), 'feet 31: ' .. lit('feet'))
    assert(lit('head') == 7 and colorOf(L.cols.head[1]) == rgb(C.cyan), 'head 63: ' .. lit('head'))
    assert(lit('waist') == 5 and colorOf(L.cols.waist[1]) == rgb(C.amber), 'waist 49')
    assert(colorOf(L.ticks.chest) == rgb(C.pink) and colorOf(L.ticks.feet) == rgb(C.dim), 'ticks')
    assert(L.pct.text == '17%' and rgb(L.pct.textColor) == rgb(C.pink), 'percent ' .. tostring(L.pct.text))
    assert(L.name.text == 'CHEST' and rgb(L.name.textColor) == rgb(C.pink), 'the worst piece is not named: ' .. tostring(L.name.text))
    assert(L.letters == nil, 'single letters under the columns')
    -- the cells run bottom up: cell 1 is the lowest
    local _, t1 = Px(L.cols.head[1], S.root)
    local _, t10 = Px(L.cols.head[10], S.root)
    assert(t1 > t10, 'cell 1 is not at the bottom')
    gear(BROKEN)
    assert(lit('chest') == 1 and colorOf(L.cols.chest[1]) == rgb(C.pink), 'a broken column keeps one pink cell')
    nodegrade()
""")

case("card: the damaged pieces, worst first, four at most, by name with a bar to their percent; REPAIR shows when one is broken", PRE + """
    style('card')
    gear(WORN)
    local L = look()
    assert(L.rows[1].name.text == 'chest' and L.rows[2].name.text == 'legs' and L.rows[3].name.shown == false, 'worn rows')
    assert(L.rows[1].pct.text == '42%' and rgb(L.rows[1].name.textColor) == rgb(C.amber), 'chest row')
    local l, t, r, b = Px(L.rows[1].bar, S.root)
    assert(Near(r - l, math.floor(34 * 0.42 + 0.5)), 'bar width ' .. (r - l))
    assert(L.chip.shown == false, 'REPAIR without a broken piece')
    local _, h2 = Kit.SizePx(S.root)
    gear(BROKEN)
    local names = {}
    for i = 1, 4 do names[i] = L.rows[i].name.text end
    assert(table.concat(names, ',') == 'chest,feet,legs,waist', 'broken rows: ' .. table.concat(names, ','))
    assert(rgb(L.rows[1].name.textColor) == rgb(C.pink) and L.rows[1].bar.shown == false, 'a 0 bar draws nothing')
    assert(L.chip.shown and L.chipText.text == 'REPAIR', 'no REPAIR chip')
    local _, h4 = Kit.SizePx(S.root)
    assert(h2 == 22 + 2 * 15 + 6 and h4 == 22 + 4 * 15 + 18, 'card heights ' .. h2 .. ' ' .. h4)
    local cl, ct, cr, cb = Px(L.chip, S.root)
    assert(cb <= h4 - 2 and ct >= 22 + 4 * 15 - 2, 'chip off the card foot')
    nodegrade()
""")

case("shield: the bands fill to the worst percent in its colour, a crack shows under a fifth, the edge takes the tier", PRE + """
    style('shield')
    gear(WORN)
    local L = look()
    local n = #DK.SHIELD.BANDS
    local function lit()
        local k = 0
        for _, b in ipairs(L.bands) do if colorOf(b) ~= rgb(C.cell) then k = k + 1 end end
        return k
    end
    assert(lit() == math.ceil(n * 0.42 - 1e-9) and colorOf(L.bands[1]) == rgb(C.amber), 'worn fill ' .. lit() .. ' of ' .. n)
    for _, c in ipairs(L.crack) do assert(c.shown == false, 'cracked while worn') end
    assert(colorOf(L.edge[1]) == rgb(C.amber), 'edge')
    -- band 1 is the bottom one
    local _, t1 = Px(L.bands[1], S.root)
    local _, tn = Px(L.bands[n], S.root)
    assert(t1 > tn, 'band 1 is not at the bottom')
    gear(LOW)
    assert(lit() == math.ceil(n * 0.17 - 1e-9) and colorOf(L.bands[1]) == rgb(C.pink), 'low fill')
    assert(L.crack[1].shown ~= false, 'no crack while low')
    gear(BROKEN)
    assert(lit() == 0 and colorOf(L.edge[1]) == rgb(C.pink), 'broken is not empty pink')
    -- every band sits inside the crest's edge on its rows
    for _, b in ipairs(DK.SHIELD.BANDS) do
        for y = b.y, b.y + 1 do
            local lo, hi = DK.SHIELD.Span(y)
            assert(b.x >= lo + 2 and b.x + b.w <= hi - 2, 'band at ' .. b.y .. ' crosses the edge')
        end
    end
    nodegrade()
""")

case("ring: every ring pixel is drawn exactly once, nine pieces clockwise from the head at the top, broken pieces hollow pink", PRE + """
    style('ring')
    local R = DK.RING
    local seen, W = {}, R.w
    for _, r in ipairs(R.RECTS) do
        for y = r.y, r.y + r.h - 1 do
            for x = r.x, r.x + r.w - 1 do
                local k = y * W + x
                assert(not seen[k], 'pixel drawn twice ' .. x .. ',' .. y)
                assert(R.SEG[k] and DK.ORDER[R.SEG[k]] == r.piece, 'rect pixel off its piece at ' .. x .. ',' .. y)
                seen[k] = true
            end
        end
    end
    for k in pairs(R.SEG) do assert(seen[k], 'ring pixel not drawn ' .. k) end
    -- the head's pixels sit top right of centre, the off hand's top left: clockwise from twelve o'clock
    local function centroid(piece)
        local sx, sy, n = 0, 0, 0
        for k, i in pairs(R.SEG) do if DK.ORDER[i] == piece then sx, sy, n = sx + k % W, sy + math.floor(k / W), n + 1 end end
        return sx / n, sy / n, n
    end
    local hx, hy, hn = centroid('head')
    local ox, oy = centroid('oh')
    local lx, ly = centroid('legs')
    assert(hx > R.cx and hy < R.cy and ox < R.cx and oy < R.cy and ly > R.cy, 'pieces not clockwise from the top')
    assert(hn > 40, 'head segment too small: ' .. hn)
    gear(BROKEN)
    local L = look()
    local edge, body
    for _, s in ipairs(L.segs.chest) do if s.edge then edge = s else body = s end end
    assert(edge and body and colorOf(edge.tex) == rgb(C.pink) and colorOf(body.tex) == rgb(C.ink), 'broken chest is not hollow pink')
    assert(colorOf(L.segs.head[1].tex) == rgb(C.cell), 'a sound piece is lit')
    assert(colorOf(L.segs.legs[1].tex) == rgb(C.amber), 'worn legs')
    assert(L.pct.text == '0%' and L.chipText.text == 'CH', 'centre or chip: ' .. tostring(L.pct.text) .. ' ' .. tostring(L.chipText.text))
    nodegrade()
""")

case("show and hide: shown from the first piece under half, hidden when nothing is or nothing is equipped, hidden after a repair", PRE + """
    for _, name in ipairs(DK.STYLES) do
        style(name)
        gear({ [1] = { 100 }, [5] = { 100 } })
        assert(not S.root.shown, name .. ' shown with sound gear')
        gear({ [1] = { 100 }, [5] = { 49 } })
        assert(S.root.shown, name .. ' hidden with a worn piece')
        gear({ [1] = { 100 }, [5] = { 100 } })
        assert(not S.root.shown, name .. ' still shown after a repair')
    end
    gear({ [5] = { 0 } })
    assert(S.root.shown, 'hidden with a broken piece')
    gear({})
    assert(not S.root.shown, 'shown with nothing equipped')
    gear({ [16] = { 5 } })
    Fire('PLAYER_EQUIPMENT_CHANGED', 16)
    assert(S.root.shown, 'a swap event did not refresh')
    GEAR = {}
    Fire('PLAYER_EQUIPMENT_CHANGED', 16)
    assert(not S.root.shown, 'the swap to nothing did not hide it')
    nodegrade()
""")

case("a secret durability value is skipped: no throw, no compare, no degrade, and the plain slots still count", PRE + """
    gear({ [5] = { 41 } })
    GEAR = { [5] = { 3, Secret(), Secret() }, [1] = { 3, 30, 100 } }
    Fire('UPDATE_INVENTORY_DURABILITY')
    local st = DK.State()
    assert(st.pieces.chest == 'ok' and st.pcts.chest == nil, 'a secret slot counted')
    assert(st.pieces.head == 'worn' and Near(st.pct, 30), 'the plain slot was lost')
    local real = FS.DataBarDurability.Pieces
    FS.DataBarDurability.Pieces = function() return { { slot = 5, name = 'x', cur = SECRET_NUMBER, max = 100, pct = SECRET_NUMBER } } end
    for _, name in ipairs(DK.STYLES) do
        style(name)
        Fire('UPDATE_INVENTORY_DURABILITY')
        st = DK.State()
        assert(not st.show and st.pct == nil and not S.root.shown, name .. ': a secret number was compared')
    end
    FS.DataBarDurability.Pieces = real
    nodegrade()
""")

case("the master switch hides the figure and gives the stock doll back, the sub switches turn the blink and the percent off", PRE + """
    style('eq')
    gear(LOW)
    assert(S.root.shown and STOCK.alpha == 0 and DK.Held(), 'not up and held to begin with')
    cfg.Set('hud.durability.percent', false)
    assert(S.root.shown and look().pct.shown == false, 'percent switch')
    cfg.Set('hud.durability.percent', true)
    assert(look().pct.shown ~= false, 'percent switch back')
    assert(Kit.IsAnimating(S.root, 'blink'), 'no blink while low')
    cfg.Set('hud.durability.flash', false)
    assert(not Kit.IsAnimating(S.root, 'blink'), 'blink with the switch off')
    for _, cell in ipairs(look().cols.chest) do assert((cell.alpha or 1) == 1, 'a cell stayed dimmed') end
    cfg.Set('hud.durability.flash', true)
    assert(Kit.IsAnimating(S.root, 'blink'), 'blink did not come back')
    cfg.Set('hud.durability', false)
    assert(not S.root.shown and STOCK.alpha == 1 and not DK.Held() and STOCK.mouse == true, 'the stock doll was not given back')
    assert(not Kit.IsAnimating(S.root, 'blink'), 'blink kept running')
    gear({ [5] = { 5 } })
    assert(not S.root.shown and STOCK.alpha == 1, 'a durability event brought it back with the switch off')
    cfg.Set('hud.durability', true)
    assert(S.root.shown and STOCK.alpha == 0 and DK.Held(), 'master back on')
    nodegrade()
""")

case("Blizzard's frame is held: alpha 0 whatever the gear, written back to 0 when Blizzard sets it, no script, attribute or move on it", PRE + """
    gear({ [1] = { 100 } })
    assert(STOCK.alpha == 0, 'the stock doll is not held while nothing is worn')
    STOCK:SetAlpha(1)
    assert(STOCK.alpha == 0, 'held alpha not written back')
    STOCK:Show()
    assert(STOCK.alpha == 0 and STOCK.mouse == false and STOCK.shown == true, 'hold lifted, mouse kept, or hidden')
    assert(#STOCK.points == STOCK_POINTS and STOCK.points[1].x == STOCK_X and STOCK.points[1].y == STOCK_Y, 'the stock doll was moved')
    assert(STOCK.w == 60 and STOCK.h == 75, 'the stock doll was resized')
    nodegrade()
""")

case("blink and glow: low and broken pieces blink 1 and 0.25 in half seconds, a broken plate breathes .55 to .12, worn does neither", PRE + """
    for _, name in ipairs({ 'doll', 'eq', 'card', 'shield', 'ring' }) do
        style(name)
        gear(WORN)
        assert(not Kit.IsAnimating(S.root, 'blink') and not Kit.IsAnimating(S.root, 'glow'), name .. ': worn animates')
        gear(LOW)
        assert(Kit.IsAnimating(S.root, 'blink') and #S.blinkers > 0, name .. ': low does not blink')
        local seen = {}
        for i = 1, 20 do Tick(0.1); seen[S.blinkers[1].alpha] = true end
        assert(seen[1] and seen[0.25], name .. ': blink alphas')
        gear(BROKEN)
        if look().glow then
            assert(Kit.IsAnimating(S.root, 'glow'), name .. ': broken does not glow')
            local lo, hi = 9, -9
            for i = 1, 40 do Tick(0.05); local a = look().glow.vertex[4]; lo, hi = math.min(lo, a), math.max(hi, a) end
            assert(hi <= 0.5501 and hi > 0.5 and lo >= 0.1199 and lo < 0.2, name .. ': glow ' .. lo .. '..' .. hi)
        end
        local held = S.blinkers
        gear({ [5] = { 100 } })
        assert(not Kit.IsAnimating(S.root, 'blink') and not Kit.IsAnimating(S.root, 'glow'), name .. ': animations kept running after a repair')
        for _, r in ipairs(held) do assert((r.alpha or 1) == 1, name .. ': a region stayed dimmed') end
    end
    nodegrade()
""")

case("the layout editor shows a worn sample over sound gear and takes it down again", PRE + """
    style('card')
    gear({ [5] = { 100 } })
    assert(not S.root.shown, 'shown before the editor')
    SetEditing(true)
    assert(S.root.shown and look().rows[1].name.text == 'chest' and look().rows[1].pct.text == '42%', 'no worn sample while editing')
    gear({ [5] = { 100 }, [1] = { 100 } })
    assert(S.root.shown and look().rows[1].name.text == 'chest', 'a gear event replaced the sample')
    SetEditing(false)
    assert(not S.root.shown, 'sample stayed after the editor')
    gear({ [8] = { 10 } })
    SetEditing(true)
    assert(look().rows[1].name.text == 'chest', 'sample over worn gear')
    SetEditing(false)
    assert(S.root.shown and look().rows[1].name.text == 'feet', 'real state not back after the editor')
    nodegrade()
""")

case("rescale: a pixel scale change keeps each look's size and its parts on their pixels", PRE + """
    gear(LOW)
    PPU = 1.5
    Kit.Reseat()
    for _, name in ipairs(DK.STYLES) do
        style(name)
        local W, Hh = Kit.SizePx(S.root)
        local w, h = DK.SizeOf(name, DK.State())
        assert(W == w and Hh == h, name .. ' after a scale change: ' .. tostring(W) .. 'x' .. tostring(Hh))
    end
    style('eq')
    local x = 6
    Expect(look().cols.head[1], S.root, x, DK.EQ.top + 9 * 4, 6, 3, 'eq cell after a scale change')
    nodegrade()
""")

case("the tooltip is the game's own: title and the broken or breaking line, only while something is under half", PRE + """
    gear({ [1] = { 80 }, [17] = { 45 } })
    S.root.scripts.OnEnter(S.root)
    assert(GameTooltip.lines[3] == 'Head 80%' and GameTooltip.lines[4] == 'Off hand 45%' and #GameTooltip.lines == 4,
        'worn pieces not listed: ' .. table.concat(GameTooltip.lines, ' | '))
    gear({ [5] = { 41 } })
    local enter = S.root.scripts.OnEnter
    enter(S.root)
    assert(GameTooltip.shown and GameTooltip.lines[1] == REPAIR_ARMOR_TOOLTIP_TITLE and GameTooltip.lines[2] == REPAIR_ARMOR_TOOLTIP_BREAKING, 'worn tooltip')
    S.root.scripts.OnLeave(S.root)
    assert(not GameTooltip.shown, 'tooltip stayed')
    gear({ [5] = { 0 } })
    enter(S.root)
    assert(GameTooltip.lines[2] == REPAIR_ARMOR_TOOLTIP_BROKEN, 'broken tooltip')
    S.root.scripts.OnLeave(S.root)
    nodegrade()
""")

case("a wand, bracers or a cloak is named as itself, never as the piece whose column it shares", PRE + """
    gear({ [1] = { 80 }, [18] = { 45 } })
    style('eq')
    assert(look().name.text == 'RANGED', 'a worn wand reads ' .. tostring(look().name.text))
    style('card')
    assert(look().rows[1].name.text == 'ranged', 'card: ' .. tostring(look().rows[1].name.text))
    S.root.scripts.OnEnter(S.root)
    assert(GameTooltip.lines[4] == 'Ranged 45%' and #GameTooltip.lines == 4, table.concat(GameTooltip.lines, ' | '))
    style('eq')
    gear({ [17] = { 45 }, [18] = { 90 } })
    assert(look().name.text == 'OFF HAND', 'a worn off hand reads ' .. tostring(look().name.text))
    gear({ [17] = { 90 }, [18] = { 45 } })
    assert(look().name.text == 'RANGED', 'the name did not follow the worn slot')
    gear({ [9] = { 30 }, [10] = { 60 } })
    assert(look().name.text == 'WRISTS', 'worn bracers read ' .. tostring(look().name.text))
    S.root.scripts.OnEnter(S.root)
    assert(GameTooltip.lines[3] == 'Wrists 30%' and GameTooltip.lines[4] == 'Hands 60%', table.concat(GameTooltip.lines, ' | '))
    nodegrade()
""")

case("the colours follow the HUD palette live: no hardcoded amber, pink, cyan or ink", PRE + """
    gear(LOW)
    C.amber[1], C.amber[2], C.amber[3] = 0.1, 0.9, 0.2
    C.pink[1], C.pink[2], C.pink[3] = 0.9, 0.1, 0.8
    C.cyan[1], C.cyan[2], C.cyan[3] = 0.3, 0.3, 0.9
    style('doll')
    DK.Refresh(true)
    assert(colorOf(look().parts.feet[1].fill) == rgb(C.amber) and colorOf(look().parts.chest[1].fill) == rgb(C.pink), 'doll')
    assert(colorOf(look().parts.head[1].edges[1]) == rgb(C.cyan), 'doll outline')
    style('eq')
    DK.Refresh(true)
    assert(colorOf(look().cols.chest[1]) == rgb(C.pink) and colorOf(look().cols.head[1]) == rgb(C.cyan), 'eq')
    nodegrade()
""")

case("nothing is built while the gear is sound, and the four settings are declared, default on (the look the equalizer), neutrally worded", PRE + """
    assert(next(S.looks) == nil, 'a look was built with sound gear')
    local count = 0
    for name, s in pairs(DK.SETTINGS) do
        count = count + 1
        assert(type(s.key) == 'string' and s.label and s.tip, name .. ' setting incomplete')
        assert(not s.label:lower():find('bot') and not s.tip:lower():find('bot'), 'client-visible wording')
    end
    assert(count == 4, 'settings: ' .. count)
    assert(cfg.Get('hud.durability') == true and cfg.Get('hud.durability.flash') == true and cfg.Get('hud.durability.percent') == true, 'defaults')
    assert(cfg.Get('hud.durability.style') == 'eq', 'default look')
    style('nonsense')
    assert(DK.Style() == 'eq', 'an unknown look is not the default')
    nodegrade()
""")

SCENES = {}
for look in ("doll", "eq", "card", "shield", "ring"):
    for state in ("WORN", "LOW", "BROKEN"):
        SCENES[f"{look}-{state.lower()}"] = PRE + f"""
        style('{look}')
        gear({state})
        return DumpOps({{ S.root }})
    """

if __name__ == "__main__":
    raise SystemExit(H.main("durability figure", SCENES))
