#!/usr/bin/env python3
"""Runs the real Modules/Skins/DurabilityKnight.lua (with HudAlerts.lua, whose palette it wears) headless against a stock
DurabilityFrame and a mock gear set.

Pinned: the knight's art grid is the mockup's (hud-alerts-2026-11-12.html, section 6) and every piece is cut into rects that cover
exactly its cells, at the pixel positions the grid names; a piece takes its state from the worst of its slots (wrists join the
hands, the cloak the chest, the ranged slot the off hand), a worn piece is amber (under 50 percent), a low one pink (under 20),
a broken one pink with every crack, the figure hides while nothing is worn and shows with the first worn piece, the percent chip
reads the worst piece rounded down, the low and broken figure blinks and the broken edge breathes, a secret durability value is
skipped and never throws or is compared, the master switch hides the figure and gives the stock doll back, the two sub switches
turn the flicker and the percent off, the stock DurabilityFrame is held at alpha 0 (and written back to 0 when Blizzard sets it)
with no script, attribute or move written on it, the layout editor shows a worn sample, a pixel scale change keeps the plate at
56 x 72 physical pixels, and the colours follow the shared HUD palette live. The shared wear data (FS.DataBarDurability) is a stub
here with the same shape; databar-harness.py pins the real one. Run `python3 tools/durabilityknight-harness.py [--png debug/dk]`.
The mock is NOT the real client.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charskin_support import Harness  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MOCKUP = ROOT / "mockups" / "hud-alerts-2026-11-12.html"

# The mockup's KN rows, copied: the module's own copy is held against it here and against the page below when the page exists.
KN = [
    "........HHHH........", ".......HHHHHH.......", ".......HH..HH.......", ".......HHHHHH.......",
    "..SSSS.CCCCCC.SSSS..", "..SSSSCCCCCCCCSSSS..", "M..SS.CCCCCCCC.SS..O", "M.AAA.CCCCCCCC.AAA.O",
    "M.AAA.CCCCCCCC.AAA.O", "M.AAA.CCCCCCCC.AAA.O", "M.....CCCCCCCC.....O", "M.....CCCCCCCC.....O",
    "......WWWWWWWW......", "......LLLLLLLL......", "......LLL..LLL......", "......LLL..LLL......",
    "......LLL..LLL......", "......LLL..LLL......", ".....FFFF..FFFF.....", ".....FFFF..FFFF.....",
]
KN_LUA = "{" + ",".join("'" + row + "'" for row in KN) + "}"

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
local KN = @KN@
local function gear(map)
    GEAR = {}
    for slot, v in pairs(map) do GEAR[slot] = { 3, v[1], v[2] or 100 } end
    Fire('UPDATE_INVENTORY_DURABILITY')
end
local function rgb(c) return string.format('%.3f,%.3f,%.3f', c[1], c[2], c[3]) end
local function colorOf(t) return rgb(t.color) end
local function pieceColor(piece) return colorOf(S.cells[piece][1].tex) end
local function crackCount(piece)
    local n = 0
    for _, c in ipairs(S.cracks) do if c.piece == piece and c.tex.shown then n = n + 1 end end
    return n
end
local function ceil(x) return math.ceil(x - 1e-9) end
local function nodegrade() assert(#DEGRADED == 0, table.concat(DEGRADED, ' | ')) end
""".replace("@KN@", KN_LUA)

if MOCKUP.exists():
    page = MOCKUP.read_text(encoding="utf-8")
    start = page.index("const KN=[")
    rows = page[start + len("const KN=["):page.index("];", start)].replace("'", "").split(",")
    assert rows == KN, "the harness copy of KN is not the mockup's"

case("the art grid is the mockup's, and every piece is rects covering exactly its cells at the pixel positions the grid names", PRE + """
    assert(#DK.KN == 20, 'rows: ' .. #DK.KN)
    for i = 1, 20 do assert(DK.KN[i] == KN[i], 'row ' .. i .. ' differs: ' .. tostring(DK.KN[i])) end
    gear({ [5] = { 30 } })
    local covered, total = {}, 0
    for piece, letter in pairs(DK.LETTER) do
        assert(#S.cells[piece] > 0, piece .. ' has no rects')
        for _, r in ipairs(S.cells[piece]) do
            for row = r.row, r.row + r.rows - 1 do
                for col = r.col, r.col + r.cols - 1 do
                    assert(KN[row + 1]:sub(col + 1, col + 1) == letter, piece .. ' rect covers a cell of another piece at ' .. col .. ',' .. row)
                    local k = col .. ',' .. row
                    assert(not covered[k], 'cell drawn twice: ' .. k)
                    covered[k] = piece
                    total = total + 1
                end
            end
            Expect(r.tex, S.root, DK.PAD + r.col * DK.ART, DK.PAD + r.row * DK.ART, r.cols * DK.ART, r.rows * DK.ART, piece .. ' rect')
        end
    end
    local want = 0
    for row = 0, 19 do
        for col = 0, 19 do
            if KN[row + 1]:sub(col + 1, col + 1) ~= '.' then
                want = want + 1
                assert(covered[col .. ',' .. row], 'cell not drawn: ' .. col .. ',' .. row)
            end
        end
    end
    assert(total == want, total .. ' cells drawn, ' .. want .. ' in the grid')
    nodegrade()
""")

case("the plate is 28 x 36 art cells (56 x 72 physical pixels at the mockup scale) and the chip sits under the knight inside it", PRE + """
    assert(DK.ART == 2, 'the art cell is 2 physical pixels (the mockup 4 at 2 mock px per design px)')
    gear({ [5] = { 41 } })
    local W, Hh = Kit.SizePx(S.root)
    assert(W == 56 and Hh == 72, 'plate ' .. tostring(W) .. 'x' .. tostring(Hh))
    local kl, kt, kr, kb = Px(S.cells.head[1].tex, S.root)
    assert(Near(kl, 8 + 8 * 2) and Near(kt, 8), 'knight not at +8,+8')
    local cl, ct, cr, cb = Px(S.chip, S.root)
    assert(ct >= 8 + 20 * 2 and cb <= Hh - 2, 'chip outside the plate gap: ' .. ct .. ',' .. cb)
    assert(Near((cl + cr) / 2, W / 2, 0.51), 'chip off centre: ' .. (cl + cr) / 2)
    assert(math.floor(cr - cl + 0.5) % 4 == 0, 'chip width not a multiple of 4: ' .. (cr - cl))
    nodegrade()
""")

case("State: each piece takes the worst of its slots, a tier per piece, the overall tier and the worst percent", PRE + """
    gear({ [1] = { 100 }, [3] = { 41 }, [5] = { 100 }, [15] = { 12 }, [6] = { 100 }, [7] = { 100 }, [8] = { 100 },
           [9] = { 100 }, [10] = { 30 }, [16] = { 0 }, [17] = { 100 }, [18] = { 19 } })
    local st = DK.State()
    assert(st.show and st.tier == 'broken', 'overall: ' .. tostring(st.tier))
    assert(st.pieces.head == 'ok' and st.pieces.waist == 'ok' and st.pieces.legs == 'ok' and st.pieces.feet == 'ok', 'a sound piece is not ok')
    assert(st.pieces.shoulders == 'worn', 'shoulders: ' .. tostring(st.pieces.shoulders))
    assert(st.pieces.chest == 'low', 'the cloak (slot 15) did not join the chest: ' .. tostring(st.pieces.chest))
    assert(st.pieces.hands == 'worn', 'the wrists and hands are one piece: ' .. tostring(st.pieces.hands))
    assert(st.pieces.mh == 'broken', 'main hand: ' .. tostring(st.pieces.mh))
    assert(st.pieces.oh == 'low', 'the ranged slot did not join the off hand: ' .. tostring(st.pieces.oh))
    assert(Near(st.pct, 0), 'worst percent: ' .. tostring(st.pct))
    gear({ [1] = { 100 }, [3] = { 49.9 }, [5] = { 20 }, [7] = { 19.9 } })
    st = DK.State()
    assert(st.pieces.shoulders == 'worn' and st.pieces.chest == 'worn' and st.pieces.legs == 'low', 'edges: ' .. st.pieces.shoulders .. st.pieces.chest .. st.pieces.legs)
    assert(st.tier == 'low' and Near(st.pct, 19.9), 'tier ' .. st.tier .. ' pct ' .. tostring(st.pct))
    gear({ [1] = { 50 }, [3] = { 100 } })
    st = DK.State()
    assert(st.tier == 'ok' and not st.show and st.pieces.head == 'ok', 'exactly 50 percent is not worn')
    gear({})
    st = DK.State()
    assert(not st.show and st.tier == 'ok' and st.pct == nil, 'nothing equipped')
    nodegrade()
""")

case("paint: a worn piece is amber, a low or broken one pink, a sound one the dim body, and the edge and chip take the worst tier", PRE + """
    local sound
    gear({ [3] = { 41 }, [10] = { 41 }, [7] = { 41 } })
    sound = pieceColor('head')
    assert(sound ~= rgb(C.amber) and sound ~= rgb(C.pink), 'a sound piece wears a warning colour')
    assert(pieceColor('shoulders') == rgb(C.amber) and pieceColor('hands') == rgb(C.amber) and pieceColor('legs') == rgb(C.amber), 'worn is not amber')
    assert(pieceColor('chest') == sound and pieceColor('mh') == sound, 'a sound piece changed colour')
    local edge = S.plate.ring.vertex
    assert(rgb(edge) == rgb(C.amber), 'edge: ' .. rgb(edge))
    assert(rgb(S.pct.textColor) == rgb(C.amber), 'percent text: ' .. rgb(S.pct.textColor))
    assert(S.pct.text == '41%', 'percent: ' .. S.pct.text)
    gear({ [1] = { 17 }, [5] = { 17 }, [7] = { 41 }, [16] = { 41 } })
    assert(pieceColor('head') == rgb(C.pink) and pieceColor('chest') == rgb(C.pink), 'low is not pink')
    assert(pieceColor('legs') == rgb(C.amber) and pieceColor('mh') == rgb(C.amber), 'worn beside low is not amber')
    assert(rgb(S.plate.ring.vertex) == rgb(C.pink) and S.pct.text == '17%', 'low edge or percent: ' .. S.pct.text)
    gear({ [1] = { 0 }, [5] = { 0 }, [8] = { 0 }, [16] = { 0 }, [7] = { 41 } })
    assert(pieceColor('head') == rgb(C.pink) and pieceColor('feet') == rgb(C.pink) and pieceColor('mh') == rgb(C.pink), 'broken is not pink')
    assert(pieceColor('legs') == rgb(C.amber), 'worn legs')
    assert(S.pct.text == '0%', 'broken percent: ' .. S.pct.text)
    gear({ [3] = { 49.6 } })
    assert(S.pct.text == '49%', 'a worn piece must not read 50: ' .. S.pct.text)
    nodegrade()
""")

case("cracks: ink cells on real cells of the damaged pieces only, a third at worn, two thirds at low, all at broken", PRE + """
    for piece, list in pairs(DK.CRACKS) do
        assert(#list >= 3, piece .. ' has too few cracks: ' .. #list)
        for _, cell in ipairs(list) do
            assert(KN[cell[2] + 1]:sub(cell[1] + 1, cell[1] + 1) == DK.LETTER[piece], piece .. ' crack off its piece: ' .. cell[1] .. ',' .. cell[2])
        end
    end
    local N = #DK.CRACKS.chest
    gear({ [5] = { 41 } })
    assert(crackCount('chest') == ceil(N / 3), 'worn cracks: ' .. crackCount('chest') .. ' of ' .. N)
    assert(crackCount('head') == 0 and crackCount('legs') == 0, 'a sound piece is cracked')
    gear({ [5] = { 17 } })
    assert(crackCount('chest') == ceil(N * 2 / 3), 'low cracks: ' .. crackCount('chest'))
    gear({ [5] = { 0 } })
    assert(crackCount('chest') == N, 'broken cracks: ' .. crackCount('chest'))
    gear({ [5] = { 0 }, [1] = { 17 }, [3] = { 41 } })
    assert(crackCount('chest') == N and crackCount('head') == ceil(#DK.CRACKS.head * 2 / 3) and crackCount('shoulders') == ceil(#DK.CRACKS.shoulders / 3), 'cracks per piece')
    for _, c in ipairs(S.cracks) do
        if c.tex.shown then
            assert(colorOf(c.tex) == rgb(C.ink), 'a crack is not ink')
            Expect(c.tex, S.root, DK.PAD + c.col * DK.ART, DK.PAD + c.row * DK.ART, DK.ART, DK.ART, 'crack')
        end
    end
    gear({ [5] = { 100 }, [3] = { 41 } })
    assert(crackCount('chest') == 0, 'cracks stayed after a repair')
    nodegrade()
""")

case("show and hide: shown from the first worn piece, hidden when nothing is worn or nothing is equipped, hidden again after a repair", PRE + """
    gear({ [1] = { 100 }, [5] = { 100 } })
    assert(not S.root.shown, 'shown with sound gear')
    gear({ [1] = { 100 }, [5] = { 49 } })
    assert(S.root.shown, 'hidden with a worn piece')
    gear({ [1] = { 100 }, [5] = { 100 } })
    assert(not S.root.shown, 'still shown after a repair')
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
    __combat = true
    gear({ [5] = { 10 } })
    assert(S.root.shown, 'the figure did not follow a durability change in combat')
    __combat = false
    nodegrade()
""")

case("a secret durability value is skipped: no throw, no compare, no degrade, and the plain slots still count", PRE + """
    gear({ [5] = { 41 } })
    assert(S.root.shown)
    GEAR = { [5] = { 3, Secret(), Secret() }, [1] = { 3, 30, 100 } }
    Fire('UPDATE_INVENTORY_DURABILITY')
    local st = DK.State()
    assert(st.pieces.chest == 'ok', 'a secret slot counted: ' .. tostring(st.pieces.chest))
    assert(st.pieces.head == 'worn' and Near(st.pct, 30), 'the plain slot was lost')
    GEAR = { [5] = { 3, Secret(), 100 }, [1] = { 3, 100, Secret() } }
    Fire('UPDATE_INVENTORY_DURABILITY')
    st = DK.State()
    assert(not st.show, 'secret slots showed the figure')
    -- the guard is the knight's own too: a piece whose numbers arrive secret from the shared reader is not compared
    local real = FS.DataBarDurability.Pieces
    FS.DataBarDurability.Pieces = function() return { { slot = 5, name = 'x', cur = Secret(), max = Secret(), pct = Secret() }, { slot = 1, name = 'y', cur = 10, max = 100, pct = 10 } } end
    Fire('UPDATE_INVENTORY_DURABILITY')
    st = DK.State()
    assert(st.pieces.head == 'low' and st.pieces.chest == 'ok', 'a secret piece was not skipped: ' .. tostring(st.pieces.chest))
    -- a secret that still says it is a number (the real client's does): one compare would read it as a broken piece
    FS.DataBarDurability.Pieces = function() return { { slot = 5, name = 'x', cur = SECRET_NUMBER, max = 100, pct = SECRET_NUMBER } } end
    Fire('UPDATE_INVENTORY_DURABILITY')
    st = DK.State()
    assert(not st.show and st.pieces.chest == 'ok' and st.pct == nil, 'a secret number was compared: ' .. tostring(st.tier))
    assert(not S.root.shown, 'a secret number showed the figure')
    FS.DataBarDurability.Pieces = real
    nodegrade()
""")

case("the master switch hides the figure and gives the stock doll back, the sub switches turn the flicker and the percent off", PRE + """
    local cfg = FS.Config
    gear({ [5] = { 41 } })
    assert(S.root.shown and STOCK.alpha == 0 and DK.Held(), 'not up and held to begin with')
    -- percent off: the chip goes, the plate stays
    cfg.Set('hud.durability.percent', false)
    assert(S.root.shown and not S.chip.shown, 'percent switch')
    cfg.Set('hud.durability.percent', true)
    assert(S.chip.shown, 'percent switch back')
    -- flicker off: a low figure never blinks and a broken edge never glows
    gear({ [1] = { 0 } })
    assert(Kit.IsAnimating(S.figure, 'blink'), 'no blink while low or broken')
    cfg.Set('hud.durability.flash', false)
    assert(not Kit.IsAnimating(S.figure, 'blink') and S.figure.alpha == 1, 'blink with the switch off')
    assert(not Kit.IsAnimating(S.root, 'glow') and (not S.glow or S.glow.shown == false or (S.glow.vertex and S.glow.vertex[4] == 0)), 'glow with the switch off')
    cfg.Set('hud.durability.flash', true)
    assert(Kit.IsAnimating(S.figure, 'blink'), 'blink did not come back')
    -- master off
    cfg.Set('hud.durability', false)
    assert(not S.root.shown, 'figure shown with the master switch off')
    assert(STOCK.alpha == 1 and not DK.Held(), 'the stock doll was not given back: ' .. tostring(STOCK.alpha))
    assert(STOCK.mouse == true, 'the stock doll lost its mouse')
    assert(not Kit.IsAnimating(S.figure, 'blink'), 'blink kept running')
    gear({ [5] = { 5 } })
    assert(not S.root.shown and STOCK.alpha == 1, 'a durability event brought it back with the switch off')
    STOCK:SetAlpha(0.5)
    assert(STOCK.alpha == 0.5, 'the stock alpha is still forced with the switch off')
    STOCK:SetAlpha(1)
    cfg.Set('hud.durability', true)
    assert(S.root.shown and STOCK.alpha == 0 and DK.Held(), 'master back on: ' .. tostring(S.root.shown) .. ' ' .. tostring(STOCK.alpha))
    nodegrade()
""")

case("Blizzard's frame is held: alpha 0 whatever the gear, written back to 0 when Blizzard sets it, no script, attribute or move on it", PRE + """
    gear({ [1] = { 100 } })
    assert(STOCK.alpha == 0, 'the stock doll is not held while nothing is worn: ' .. tostring(STOCK.alpha))
    STOCK:SetAlpha(1)
    assert(STOCK.alpha == 0, 'held alpha not written back')
    for _, n in ipairs({ 'Head', 'Chest', 'Hands' }) do _G['Durability' .. n]:SetVertexColor(1, 0, 0, 1) end
    assert(STOCK.alpha == 0, 'a vertex colour lifted the hold')
    STOCK:Show()
    assert(STOCK.alpha == 0, 'Show lifted the hold')
    assert(STOCK.mouse == false, 'the stock doll still takes the mouse')
    assert(STOCK.shown == true, 'the stock doll was hidden (Hide on a managed frame is never ours)')
    assert(#STOCK.points == STOCK_POINTS and STOCK.points[1].x == STOCK_X and STOCK.points[1].y == STOCK_Y, 'the stock doll was moved')
    assert(STOCK.w == 60 and STOCK.h == 75, 'the stock doll was resized')
    nodegrade()
""")

case("blink and glow: a low figure blinks 1 and 0.25 in steps of 0.4 s, a broken edge breathes 0.55 down to 0.12, worn does neither", PRE + """
    gear({ [5] = { 41 } })
    assert(not Kit.IsAnimating(S.figure, 'blink') and S.figure.alpha == 1, 'worn blinks')
    assert(not Kit.IsAnimating(S.root, 'glow'), 'worn glows')
    gear({ [5] = { 17 } })
    assert(Kit.IsAnimating(S.figure, 'blink'), 'low does not blink')
    assert(not Kit.IsAnimating(S.root, 'glow'), 'low glows')
    local seen = {}
    for i = 1, 16 do Tick(0.1); seen[S.figure.alpha] = true end
    assert(seen[1] and seen[0.25], 'blink alphas: ' .. tostring(seen[1]) .. tostring(seen[0.25]))
    for a in pairs(seen) do assert(a == 1 or a == 0.25, 'blink alpha ' .. a) end
    gear({ [5] = { 0 } })
    assert(Kit.IsAnimating(S.figure, 'blink') and Kit.IsAnimating(S.root, 'glow'), 'broken needs both')
    assert(rgb(S.glow.vertex) == rgb(C.pink), 'glow colour ' .. rgb(S.glow.vertex))
    local lo, hi = 9, -9
    for i = 1, 40 do Tick(0.05); local a = S.glow.vertex[4]; lo, hi = math.min(lo, a), math.max(hi, a) end
    assert(hi <= 0.5501 and hi > 0.5, 'glow peak ' .. hi)
    assert(lo >= 0.1199 and lo < 0.2, 'glow floor ' .. lo)
    gear({ [5] = { 100 } })
    assert(not Kit.IsAnimating(S.figure, 'blink') and not Kit.IsAnimating(S.root, 'glow'), 'animations kept running after a repair')
    assert(S.figure.alpha == 1, 'the figure stayed dimmed: ' .. S.figure.alpha)
    nodegrade()
""")

case("the layout editor shows a worn sample over sound gear and takes it down again", PRE + """
    gear({ [5] = { 100 } })
    assert(not S.root.shown, 'shown before the editor')
    SetEditing(true)
    assert(S.root.shown, 'no sample while editing')
    assert(pieceColor('shoulders') == rgb(C.amber) and pieceColor('legs') == rgb(C.amber) and pieceColor('hands') == rgb(C.amber), 'the sample is not the worn one')
    assert(S.pct.text == '41%', 'sample percent ' .. S.pct.text)
    gear({ [5] = { 100 }, [1] = { 100 } })
    assert(S.root.shown and pieceColor('shoulders') == rgb(C.amber), 'a gear event replaced the sample')
    SetEditing(false)
    assert(not S.root.shown, 'sample stayed after the editor')
    gear({ [5] = { 10 } })
    SetEditing(true)
    assert(S.root.shown and pieceColor('shoulders') ~= rgb(C.pink), 'sample over worn gear')
    SetEditing(false)
    assert(S.root.shown and pieceColor('chest') == rgb(C.pink), 'real state not back after the editor')
    nodegrade()
""")

case("seat and rescale: the frame is seated by the layout entry 'durability', and a pixel scale change keeps the plate 56 x 72 physical pixels", PRE + """
    gear({ [5] = { 41 } })
    local rec = FS.Layout._applied[S.root]
    assert(rec and rec.id == 'durability', 'not seated by the durability entry')
    local L = FS.Layout.durability
    assert(L and L.noSize and L.w == 56 and L.h == 72, 'seat entry')
    assert(S.root:GetName() == 'ForeverSTUwaveDurability', 'frame name ' .. tostring(S.root:GetName()))
    PPU = 1.5
    Kit.Reseat()
    local W, Hh = Kit.SizePx(S.root)
    assert(W == 56 and Hh == 72, 'plate after a scale change: ' .. tostring(W) .. 'x' .. tostring(Hh))
    local r = S.cells.chest[1]
    Expect(r.tex, S.root, DK.PAD + r.col * DK.ART, DK.PAD + r.row * DK.ART, r.cols * DK.ART, r.rows * DK.ART, 'chest rect after a scale change')
    nodegrade()
""")

case("the tooltip is the game's own: title and the broken or breaking line, only while something is worn", PRE + """
    gear({ [5] = { 41 } })
    local enter = S.root.scripts.OnEnter
    assert(type(enter) == 'function', 'no tooltip script')
    enter(S.root)
    assert(GameTooltip.shown and GameTooltip.lines[1] == REPAIR_ARMOR_TOOLTIP_TITLE and GameTooltip.lines[2] == REPAIR_ARMOR_TOOLTIP_BREAKING, 'worn tooltip: ' .. table.concat(GameTooltip.lines, '|'))
    S.root.scripts.OnLeave(S.root)
    assert(not GameTooltip.shown, 'tooltip stayed')
    gear({ [5] = { 0 } })
    enter(S.root)
    assert(GameTooltip.lines[2] == REPAIR_ARMOR_TOOLTIP_BROKEN, 'broken tooltip: ' .. table.concat(GameTooltip.lines, '|'))
    S.root.scripts.OnLeave(S.root)
    nodegrade()
""")

case("the colours follow the HUD palette live: no hardcoded amber, pink or ink", PRE + """
    gear({ [3] = { 41 }, [5] = { 5 } })
    C.amber[1], C.amber[2], C.amber[3] = 0.1, 0.9, 0.2
    C.pink[1], C.pink[2], C.pink[3] = 0.9, 0.1, 0.8
    Fire('UPDATE_INVENTORY_DURABILITY')
    DK.Refresh(true)
    assert(pieceColor('shoulders') == rgb(C.amber), 'worn did not follow the palette: ' .. pieceColor('shoulders'))
    assert(pieceColor('chest') == rgb(C.pink), 'low did not follow the palette')
    assert(rgb(S.plate.ring.vertex) == rgb(C.pink), 'edge did not follow the palette')
    nodegrade()
""")

case("nothing is built while the gear is sound, and the three settings are declared, default on and neutrally worded", PRE + """
    assert(S.built == false and #S.root.children == 0, 'art built with sound gear')
    local count = 0
    for name, s in pairs(DK.SETTINGS) do
        count = count + 1
        assert(type(s.key) == 'string' and s.label and s.tip, name .. ' setting incomplete')
        assert(FS.Config.Get(s.key) == true, name .. ' default is not on')
        assert(not s.label:lower():find('bot') and not s.tip:lower():find('bot'), 'client-visible wording')
    end
    assert(count == 3, 'settings: ' .. count)
    nodegrade()
""")

SCENES = {
    "worn": """
        gear({ [3] = { 41 }, [10] = { 41 }, [7] = { 41 } })
        return DumpOps({ S.root })
    """,
    "low": """
        gear({ [1] = { 17 }, [5] = { 17 }, [7] = { 41 }, [16] = { 41 } })
        return DumpOps({ S.root })
    """,
    "broken": """
        gear({ [1] = { 0 }, [5] = { 0 }, [8] = { 0 }, [16] = { 0 }, [7] = { 41 } })
        return DumpOps({ S.root })
    """,
}
SCENES = {name: PRE + body for name, body in SCENES.items()}

if __name__ == "__main__":
    raise SystemExit(H.main("durability knight", SCENES))
