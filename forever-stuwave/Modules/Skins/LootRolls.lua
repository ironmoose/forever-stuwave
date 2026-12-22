-- Forever STUwave: Loot rolls
-- The group loot roll frames (GroupLootFrame1 to 4, the toasts that ask need, greed or pass) and the roll history panel
-- (GroupLootHistoryFrame) restyled in place from the approved LOOT + GROUP mockup (mockups/loot-group-2026-11-12.html, sections 2
-- and 3), over the real tree (Blizzard_UIPanels_Game GroupLootFrame.xml: a 277 x 67 toast with Background, Border, IconFrame
-- (Icon, Count, Border), Name, NeedButton / GreedButton / TransmogButton / PassButton, a Timer StatusBar and NeedRollAnim;
-- Blizzard_FrameXML LootHistory.xml for the history). The kit it draws with (glyphs, cut card, item slot) is FS.LootSkin, Loot.lua.
--
--   * every roll frame is a cut card (ink face, violet edge) with a LEFT QUALITY RAIL (the quality of the item being rolled for);
--     the stock toast background and border art, the icon border and the stock bar are held;
--   * "the fuse": the Timer stays the stock bar (its values and its updates are untouched) and a lit fuse is drawn along the card's
--     foot from them: cyan, amber under 35 percent of the time, pink under 10 percent with a pink card edge, a bright head at the
--     burning tip;
--   * the four keys are cut keys over the stock buttons with a lit line under the picture: need a pixel art die and greed a pixel art
--     coin (full colour sprites of one baked atlas, see Sprite below), transmog a gold star and pass a pink cross (bitmap glyphs in
--     the key's colour); hover lights the edge, a roll the player cannot make (the stock code disables the button) goes steel and
--     loses its line (a sprite is desaturated and dimmed instead). Each hover also plays a one shot motion on the picture (the die
--     rattles, the coin flips, the cross stamps in), plain animation groups on a texture or a plain child frame. Clicks, tooltips and
--     the reason text stay stock;
--   * the icon wears the shared slot layer, the item name is mono on a white base so the stock quality tint shows.
--   * the advice line (FS.LootAdvice, LootAdvice.lua): under the name, a chip that says what the drop is for the player (UPGRADE +5,
--     BAG HAS BETTER, CAN'T USE, ...) and a short detail; hovering the chip says why in plain words and which key to press. The
--     key it suggests wears a pulsing ring in its colour and PICK in its colour sits at the end of the line. Off with the
--     "Loot roll advice" setting;
--   * the roll history panel: panel skin with a `stuwave://rolls` band, every row a card with the item slot layer and a quality rail,
--     the stock row art and timer art held, texts mono.
--
-- Skin only, as in Commerce.lua and Loot.lua: no SetScript, no SetAttribute, no reparent, no resize or re-anchor of a Blizzard
-- frame, post-hooks and alpha holds only.
--
-- Left out on purpose, because the mockup shows a display this client has no data for or a function the stock frame does not
-- have: the ballot pips (who has rolled and what), the disenchant key (no such button in the 12.1 XML), the sub line under the
-- name (bind text, "need: roll 1-100", the blocked reason: the stock tooltips already say it), the stamped result chip and the
-- seconds left (computed), the paused and passed card states, and on the history the dice line, the encounter switch and the legend.

local _, FS = ...

local Theme, HeldArt, PanelSkins, Kit, Char, G, L = FS.Theme, FS.HeldArt, FS.PanelSkins, FS.ControlKit, FS.CharacterSkin, FS.GroupSkin, FS.LootSkin
if not (Theme and HeldArt and Kit and PanelSkins and Char and G and L and L.Glyph and L.Card and L.ItemSlot) then return end

local R = {}
FS.LootRollSkin = R

local C = L.C
local Advice = FS.LootAdvice
local Plain, Try = Kit.Plain, Kit.Try
local Step = L.Step

local function Weak() return setmetatable({}, { __mode = "k" }) end
local S = { frames = Weak(), keys = Weak(), rows = Weak(), done = {} }
R.state = S

-------------------------------------------------------------------------------
-- Strip: a line along the foot of a frame that follows its width
-------------------------------------------------------------------------------

local strips = {}
Kit.OnReseat(function() for _, rec in ipairs(strips) do rec.apply() end end)

-- A bar `h` pixels tall, `bottom` pixels up from the foot of `host`, `left` and `right` pixels in from its sides.
local function Strip(host, color, alpha, layer, sub, left, right, bottom, h)
    local t = host:CreateTexture(nil, layer, nil, sub)
    t:SetColorTexture(color[1], color[2], color[3], alpha)
    local rec = {}
    function rec.apply()
        local u = Kit.U(host, 1)
        t:ClearAllPoints()
        t:SetPoint("BOTTOMLEFT", host, "BOTTOMLEFT", left * u, bottom * u)
        t:SetPoint("BOTTOMRIGHT", host, "BOTTOMRIGHT", -right * u, bottom * u)
        t:SetHeight(h * u)
    end
    strips[#strips + 1] = rec
    rec.apply()
    return t
end

-------------------------------------------------------------------------------
-- The keys
-------------------------------------------------------------------------------

local KEY = { SIZE = 24, CUT = 4, GLYPH_X = 4, GLYPH_Y = 2, GLYPH = 16, LED_Y = 20, ART_X = 3, ART_Y = 1 }

-- The sprites: ONE atlas, tools/assets/generate_loot_keys.py (the approved 18 x 18 pixel art, full colour, each in its own 32 texel
-- cell with a clear texel round it). `die` and `coin` are the top left texel of the sprite. One texel is one physical pixel, drawn
-- with nearest sampling and snapped to the pixel grid. The ink of both sprites fits a 16 x 16 box with a clear texel round it, so a
-- sprite sits one pixel up and left of the glyph box (ART_X and ART_Y against GLYPH_X and GLYPH_Y): the ink lands where the glyph's
-- did, centred across the 24 px key and clear of the line at LED_Y.
local ART = {
    FILE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\loot_keys.tga", W = 64, H = 32, SIZE = 18,
    die = { 1, 1 }, coin = { 33, 1 },
}

-- The hover motions, plain data. `rattle` (the die): the angles (degrees, counter clockwise) it rests at after each `step` seconds
-- and the pixels `hop` it lifts over the first two steps. `flip` (the coin): the horizontal scales it takes in turn, `step`
-- seconds each. `stamp` (the cross): the scale it drops in from, over `time` seconds. Each ends exactly at rest.
local MOTION = {
    rattle = { step = 0.08, turns = { -14, 12, -8, 5, 0 }, hop = 2 },
    flip = { step = 0.2, scales = { 0.15, 1 } },
    stamp = { time = 0.15, from = 1.6 },
}

local KEYS = {
    { key = "NeedButton", art = "die", motion = "rattle", color = C.cyan },
    { key = "GreedButton", art = "coin", motion = "flip", color = C.gold },
    { key = "TransmogButton", glyph = "star", color = C.gold },
    { key = "PassButton", glyph = "x", motion = "stamp", color = C.pink },
}

-- A roll key by its key name: on the card itself, or (as this client builds it) inside the card's LootButtonContainer.
local function Key(f, name)
    local b = f[name]
    if type(b) == "table" then return b end
    local box = f.LootButtonContainer
    return type(box) == "table" and type(box[name]) == "table" and box[name] or nil
end

-- A new animation of `kind` in `group`, in order `order`, lasting `seconds`; rotations and scales turn about the centre.
local function Anim(group, kind, order, seconds)
    local a = group:CreateAnimation(kind)
    a:SetOrder(order)
    a:SetDuration(seconds)
    if (kind == "Rotation" or kind == "Scale") and type(a.SetOrigin) == "function" then a:SetOrigin("CENTER", 0, 0) end
    return a
end

-- The die: five turns that sum to nothing (each step turns by the difference of two angles, because every step starts where the
-- one before it ended) and a hop of `hop` pixels up and back down over the first two. The group puts the texture back at rest
-- when it ends, and the steps are also back at rest, so it ends exactly where it started.
local function Rattle(tex, host)
    local m = MOTION.rattle
    local group = tex:CreateAnimationGroup()
    local at = 0
    for order, angle in ipairs(m.turns) do
        Anim(group, "Rotation", order, m.step):SetDegrees(angle - at)
        at = angle
    end
    local lift = Kit.U(host, m.hop)
    for order, dy in ipairs({ lift, -lift }) do
        local up = Anim(group, "Translation", order, m.step)
        up:SetOffset(0, dy)
        if up.SetSmoothing then up:SetSmoothing(order == 1 and "OUT" or "IN") end
    end
    return group
end

-- The coin: one pass through edge on, the width going 1 to 0.15 and back to 1.
local function Flip(tex)
    local m = MOTION.flip
    local group = tex:CreateAnimationGroup()
    local from = 1
    for order, to in ipairs(m.scales) do
        local a = Anim(group, "Scale", order, m.step)
        a:SetScaleFrom(from, 1)
        a:SetScaleTo(to, 1)
        if a.SetSmoothing then a:SetSmoothing(order == 1 and "IN" or "OUT") end
        from = to
    end
    return group
end

-- The cross: dropped in from `from` times its size while it fades up, a stamp. It is a plain frame holding the glyph's rects (a
-- region of a frame cannot be scaled as a group, a frame can).
local function Stamp(holder)
    local m = MOTION.stamp
    local group = holder:CreateAnimationGroup()
    local a = Anim(group, "Scale", 1, m.time)
    a:SetScaleFrom(m.from, m.from)
    a:SetScaleTo(1, 1)
    if a.SetSmoothing then a:SetSmoothing("OUT") end
    local fade = Anim(group, "Alpha", 1, m.time)
    fade:SetFromAlpha(0)
    fade:SetToAlpha(1)
    return group
end

local BUILD = { rattle = Rattle, flip = Flip, stamp = Stamp }

-- A motion group for `target`, or nil when this client lacks a call it needs (the key then keeps its still picture).
local function BuildMotion(name, target, host)
    if type(target.CreateAnimationGroup) ~= "function" then return nil end
    local ok, group = pcall(BUILD[name], target, host)
    return ok and group or nil
end

-- A sprite of the atlas at (x, y) physical pixels from the top left of `host`.
local function Sprite(host, which, x, y)
    local cell = ART[which]
    local t = host:CreateTexture(nil, "OVERLAY", nil, 5)
    t:SetTexture(ART.FILE, "CLAMP", "CLAMP", "NEAREST")
    t:SetTexCoord(cell[1] / ART.W, (cell[1] + ART.SIZE) / ART.W, cell[2] / ART.H, (cell[2] + ART.SIZE) / ART.H)
    Kit.Snap(t)
    Kit.Place(t, host, x, y, ART.SIZE, ART.SIZE)
    return t
end
R.Sprite = Sprite

local function PaintKey(btn)
    local k = S.keys[btn]
    if not k then return end
    local on = Kit.IsEnabled(btn)
    local hover = on and k.state and (k.state.hover or k.state.pressed)
    local col = on and k.color or C.steel
    Kit.PaintPlate(k.plate, hover and C.well or C.ink, on and (hover and 1 or 0.55) or 0.4,
        hover and col or (on and C.line or C.steel), on and 1 or 0.6, hover and 2 or 1)
    if k.art then
        -- full colour while the roll can be made; a roll that cannot is the same picture drained of colour and dimmed
        if type(k.art.SetDesaturated) == "function" then k.art:SetDesaturated(not on) end
        k.art:SetAlpha(on and 1 or 0.5)
    else
        k.glyph.Paint(col, on and 1 or 0.5)
    end
    k.led:SetColorTexture(col[1], col[2], col[3], hover and 1 or 0.7)
    k.led:SetShown(on)
end

-- Plays the key's motion from the top: once per pointer entry, never over one that is still running, never on a key the player
-- cannot press. The group moves a texture or a plain child frame, so it is as legal in combat as any other paint.
local function PlayMotion(btn)
    local k = S.keys[btn]
    local group = k and k.motion
    if not group or not Kit.IsEnabled(btn) then return end
    if type(group.IsPlaying) == "function" and group:IsPlaying() then return end
    group:Play()
end

local function SkinKey(btn, spec)
    if type(btn) ~= "table" or S.keys[btn] or type(btn.CreateTexture) ~= "function" then return end
    HeldArt.HoldButton(btn)
    local bw, bh = Kit.SizePx(btn)
    bw, bh = bw or 38, bh or 38
    local P = KEY.SIZE
    local x, y = math.floor((bw - P) / 2), math.floor((bh - P) / 2)
    local k = { color = spec.color, x = x, y = y }
    k.plate = Kit.Plate(btn, KEY.CUT, P, P)
    Kit.Place(k.plate.fill, btn, x, y, P, P)
    Kit.Place(k.plate.ring, btn, x, y, P, P)
    if k.plate.ring2 then Kit.Place(k.plate.ring2, btn, x + 1, y + 1, P - 2, P - 2) end
    if spec.art then
        k.art = Sprite(btn, spec.art, x + KEY.ART_X, y + KEY.ART_Y)
        k.motion = spec.motion and BuildMotion(spec.motion, k.art, btn)
    else
        -- the stamp scales the whole glyph, so its rects ride a plain child frame (no mouse, no script) seated on the glyph's box
        local host, gx, gy = btn, x + KEY.GLYPH_X, y + KEY.GLYPH_Y
        if spec.motion and type(_G.CreateFrame) == "function" then
            host = _G.CreateFrame("Frame", nil, btn)
            if type(host.EnableMouse) == "function" then host:EnableMouse(false) end
            Kit.Place(host, btn, gx, gy, KEY.GLYPH, KEY.GLYPH)
            gx, gy = 0, 0
        end
        k.glyph = L.Glyph(host, spec.glyph, gx, gy, spec.color, "OVERLAY", 5)
        k.motion = spec.motion and host ~= btn and BuildMotion(spec.motion, host, btn) or nil
    end
    k.led = Kit.Rect(btn, x + KEY.GLYPH_X, y + KEY.LED_Y, 16, 2, spec.color, 0.7, "OVERLAY", 5)
    S.keys[btn] = k
    k.state = Kit.Track(btn, PaintKey)
    if k.motion then Kit.HookScript(btn, "OnEnter", function() PlayMotion(btn) end) end
    PaintKey(btn)
end

-------------------------------------------------------------------------------
-- The advice line and the PICK ring
-------------------------------------------------------------------------------

-- In stock units: the chip row starts 42 down (the name text ends above it), starts 60 in; the need key's left edge is 76 in from the right.
-- In physical pixels: the chip text and height, its padding, the gaps, the ring's offset out from the key plate.
local ADV = { NAME_X = 60, NAME_BOTTOM = 42, KEYS_RIGHT = 76, TEXT = 10, H = 13, PAD = 4, GAP = 5, ROW_GAP = 1, CHAR = 6,
    RING = 2, PULSE = 0.6, PULSE_LOW = 0.3 }
local FILL = { green = { 0.039, 0.133, 0.078 }, amber = { 0.165, 0.118, 0.031 }, red = { 0.165, 0.039, 0.071 },
    steel = { 0.078, 0.063, 0.118 }, cyan = { 0.031, 0.118, 0.149 } }
local KEY_WORD = { need = "NEED", greed = "GREED" }

local function Hue(name) return C[name] or (name == "red" and (Theme.COLOR_RED or { 1, 0.231, 0.306 })) or C.text end

-- The width in physical pixels a mono label needs for its text: measured when the client can, else counted (mono glyphs).
local function TextPx(fs, host, text)
    local w = Plain(Try(fs.GetStringWidth, fs))
    if type(w) == "number" and w > 0 then return math.ceil(w * Kit.Ppu(host) / Kit.LAYOUT_SCALE) end
    return #text * ADV.CHAR
end

local function Outline(host, color)
    local t = {}
    for i = 1, 4 do t[i] = Kit.Rect(host, 0, 0, 1, 1, color, 1, "OVERLAY", 6) end
    return t
end

local function SeatOutline(t, w, h)
    Kit.Move(t[1], 0, 0, w, 1)
    Kit.Move(t[2], 0, h - 1, w, 1)
    Kit.Move(t[3], 0, 0, 1, h)
    Kit.Move(t[4], w - 1, 0, 1, h)
end

local function PaintOutline(t, color, alpha)
    for _, r in ipairs(t) do r:SetColorTexture(color[1], color[2], color[3], alpha or 1) end
end

local function ShowTip(chip)
    local adv = chip.fsAdvice
    local tip = _G.GameTooltip
    if not adv or type(tip) ~= "table" then return end
    local c = Hue(adv.color)
    pcall(tip.SetOwner, tip, chip, "ANCHOR_TOP")
    pcall(tip.SetText, tip, adv.text, c[1], c[2], c[3])
    if adv.detail then pcall(tip.AddLine, tip, adv.detail, C.muted[1], C.muted[2], C.muted[3]) end
    pcall(tip.AddLine, tip, adv.tip, 1, 1, 1, true)
    local k = adv.pick == "need" and C.cyan or C.gold
    pcall(tip.AddLine, tip, "Press " .. KEY_WORD[adv.pick] .. ".", k[1], k[2], k[3])
    if #Advice.Specs() > 1 then pcall(tip.AddLine, tip, "Right click: score for another spec.", C.muted[1], C.muted[2], C.muted[3]) end
    pcall(tip.Show, tip)
end

-- Right click on the chip: pick the spec the advice scores for (the same setting as the Loot page's "Advice for"). The
-- game's own context menu when the client has one, else the next spec in turn.
local function SetSpec(value)
    local key = Advice.SPEC_SETTING and Advice.SPEC_SETTING.key
    if key and FS.Config and FS.Config.Set then FS.Config.Set(key, value) end
end

local function SpecNow()
    local key = Advice.SPEC_SETTING and Advice.SPEC_SETTING.key
    return key and FS.Config and FS.Config.Get and FS.Config.Get(key) or "auto"
end

local function SpecMenu(chip, button)
    if button ~= "RightButton" then return end
    local items = Advice.SpecItems()
    if #items < 2 then return end
    local menu = _G.MenuUtil
    if type(menu) == "table" and type(menu.CreateContextMenu) == "function" then
        local ok = pcall(menu.CreateContextMenu, chip, function(_, root)
            root:CreateTitle("Advice for")
            for _, item in ipairs(items) do
                root:CreateRadio(item.text, function() return SpecNow() == item.value end, function() SetSpec(item.value) end)
            end
        end)
        if ok then return end
    end
    local now = SpecNow()
    for i, item in ipairs(items) do
        if item.value == now then SetSpec(items[i % #items + 1].value) return end
    end
    SetSpec(items[2].value)
end
R.SpecMenu = SpecMenu
R.ShowTip, R.FILL, R.Hue = ShowTip, FILL, Hue

local function HideTip(chip)
    local tip = _G.GameTooltip
    if type(tip) == "table" and Try(tip.IsOwned, tip, chip) then pcall(tip.Hide, tip) end
end
R.HideTip = HideTip

local function BuildAdvice(f, rec)
    if not (Advice and type(_G.CreateFrame) == "function") then return end
    local a = {}
    a.chip = _G.CreateFrame("Frame", nil, f)
    if type(a.chip.EnableMouse) == "function" then a.chip:EnableMouse(true) end
    a.chip:SetScript("OnEnter", ShowTip)
    a.chip:SetScript("OnLeave", HideTip)
    a.chip:SetScript("OnHide", HideTip)
    a.chip:SetScript("OnMouseUp", SpecMenu)
    Kit.Place(a.chip, f, 0, 0, 1, ADV.H)
    a.fill = Kit.Rect(a.chip, 0, 0, 1, ADV.H, C.ink, 1, "ARTWORK", 6)
    a.edge = Outline(a.chip, C.steel)
    a.text = Kit.Label(a.chip, "", ADV.TEXT, C.text)
    a.detail = Kit.Label(f, "", ADV.TEXT, C.text)
    a.pick = Kit.Label(f, "PICK", ADV.TEXT, C.cyan)
    if type(a.pick.SetJustifyH) == "function" then a.pick:SetJustifyH("RIGHT") end
    if type(a.detail.SetJustifyH) == "function" then a.detail:SetJustifyH("LEFT") end
    a.chip:Hide(); a.detail:Hide(); a.pick:Hide()
    rec.advice = a
end

-- A pulsing ring round a key's plate, built once per key on first use; nil when the client cannot animate.
local function Ring(btn)
    local k = S.keys[btn]
    if not k or type(_G.CreateFrame) ~= "function" then return nil end
    if k.ring then return k.ring end
    local P, R = KEY.SIZE, ADV.RING
    local holder = _G.CreateFrame("Frame", nil, btn)
    if type(holder.EnableMouse) == "function" then holder:EnableMouse(false) end
    Kit.Place(holder, btn, k.x - R, k.y - R, P + 2 * R, P + 2 * R)
    -- the key's own cut plate, R pixels bigger, face clear: an edge that follows the key's cut corners
    local ring = { holder = holder, plate = Kit.Plate(holder, KEY.CUT + R, P + 2 * R, P + 2 * R) }
    Kit.PaintPlate(ring.plate, C.ink, 0, k.color, 1, 1)
    if type(holder.CreateAnimationGroup) == "function" then
        local ok, group = pcall(function()
            local g = holder:CreateAnimationGroup()
            if g.SetLooping then g:SetLooping("BOUNCE") end
            local fade = g:CreateAnimation("Alpha")
            fade:SetDuration(ADV.PULSE)
            fade:SetFromAlpha(1)
            fade:SetToAlpha(ADV.PULSE_LOW)
            return g
        end)
        ring.pulse = ok and group or nil
    end
    holder:Hide()
    k.ring = ring
    return ring
end

local function SetRing(btn, on)
    local k = S.keys[btn]
    if not k then return end
    if not on and not k.ring then return end
    local ring = Ring(btn)
    if not ring then return end
    ring.holder:SetShown(on)
    if ring.pulse then
        if on and not Try(ring.pulse.IsPlaying, ring.pulse) then ring.pulse:Play()
        elseif not on then ring.pulse:Stop() end
    end
end

-- The key a pick lights: need, or greed (the transmog key stands in its place when the stock frame shows it instead).
local function PickKey(f, pick)
    if pick == "need" then return Key(f, "NeedButton") end
    local greed, mog = Key(f, "GreedButton"), Key(f, "TransmogButton")
    if type(greed) == "table" and not Plain(Try(greed.IsShown, greed)) and mog then
        return mog
    end
    return greed
end

-- The left edge, in the card's physical pixels, of the leftmost shown roll key, measured where the client lays the keys out;
-- nil when it cannot be measured (the stock offset is used then).
local function KeysLeft(f, ppu, W)
    local fl, fs = Plain(Try(f.GetLeft, f)), Plain(Try(f.GetEffectiveScale, f))
    if type(fl) ~= "number" or type(fs) ~= "number" or fs <= 0 then return nil end
    local best
    for _, spec in ipairs(KEYS) do
        local b = Key(f, spec.key)
        if b and Plain(Try(b.IsShown, b)) then
            local bl, bs = Plain(Try(b.GetLeft, b)), Plain(Try(b.GetEffectiveScale, b))
            if type(bl) == "number" and type(bs) == "number" then
                local x = math.floor((bl * bs - fl * fs) / fs * ppu + 0.5)
                if x > 0 and x < W and (not best or x < best) then best = x end
            end
        end
    end
    return best
end

local function PaintAdvice(f)
    local rec = S.frames[f]
    local a = rec and rec.advice
    if not a then return end
    local adv = Advice.For(f.rollID)
    local lit = adv and PickKey(f, adv.pick)
    if lit and not Kit.IsEnabled(lit) then lit = nil end
    for _, spec in ipairs(KEYS) do
        local b = Key(f, spec.key)
        if b then SetRing(b, b == lit) end
    end
    a.chip.fsAdvice = adv
    if not adv then
        a.chip:Hide(); a.detail:Hide(); a.pick:Hide()
        return
    end
    local ppu = Kit.Ppu(f)
    local x0 = math.floor(ADV.NAME_X * ppu + 0.5)
    local y0 = math.floor(ADV.NAME_BOTTOM * ppu + 0.5) + ADV.ROW_GAP
    local W = Kit.SizePx(f) or math.floor(277 * ppu + 0.5)
    local keysX = KeysLeft(f, ppu, W) or (W - math.floor(ADV.KEYS_RIGHT * ppu + 0.5))
    local hue = Hue(adv.color)
    a.text:SetText(adv.text)
    Kit.Recolor(a.text, hue)
    local cw = TextPx(a.text, f, adv.text) + 2 * ADV.PAD
    Kit.Move(a.chip, x0, y0, cw, ADV.H)
    Kit.Move(a.fill, 0, 0, cw, ADV.H)
    local fill = FILL[adv.color] or C.ink
    a.fill:SetColorTexture(fill[1], fill[2], fill[3], 1)
    SeatOutline(a.edge, cw, ADV.H)
    PaintOutline(a.edge, hue, 0.9)
    Kit.Place(a.text, a.chip, ADV.PAD, 1, cw - 2 * ADV.PAD, ADV.H - 1)
    a.chip:Show()
    -- the detail comes first: it runs from the chip to the keys; PICK, in the lit key's colour, ends just left of the keys
    -- only when the whole detail still fits beside it (the ring on the key marks the pick either way)
    local dx = x0 + cw + ADV.GAP
    local room = keysX - ADV.GAP - dx
    local pickW = lit and TextPx(a.pick, f, "PICK") or 0
    local detail = adv.detail
    local need = detail and TextPx(a.detail, f, detail) or 0
    local showPick = lit and (not detail or need + ADV.GAP + pickW <= room)
    if showPick then
        local kc = S.keys[lit] and S.keys[lit].color or C.cyan
        Kit.Recolor(a.pick, kc)
        Kit.Place(a.pick, f, keysX - ADV.GAP - pickW, y0 + 1, pickW, ADV.H - 1)
        a.pick:Show()
    else
        a.pick:Hide()
    end
    local dw = room - (showPick and (pickW + ADV.GAP) or 0)
    if detail and dw >= 3 * ADV.CHAR then
        -- cut to the room it has (mono glyphs), so it never runs under the keys
        local chars = math.floor(dw / ADV.CHAR)
        if #detail > chars then detail = detail:sub(1, math.max(1, chars - 2)) .. ".." end
        a.detail:SetText(detail)
        Kit.Place(a.detail, f, dx, y0 + 1, dw, ADV.H - 1)
        a.detail:Show()
    else
        a.detail:Hide()
    end
end
R.PaintAdvice = PaintAdvice

-------------------------------------------------------------------------------
-- The roll frames
-------------------------------------------------------------------------------

local FRAME_COUNT = 4
local FUSE = { MARGIN = 6, BOTTOM = 6, H = 4, AMBER = 0.35, PINK = 0.10 }

local function Fraction(timer)
    if type(timer) ~= "table" then return nil end
    local lo, hi = Try(timer.GetMinMaxValues, timer)
    local v = Try(timer.GetValue, timer)
    lo, hi, v = Plain(lo), Plain(hi), Plain(v)
    if type(lo) ~= "number" or type(hi) ~= "number" or type(v) ~= "number" or hi <= lo then return nil end
    return math.max(0, math.min(1, (v - lo) / (hi - lo)))
end

local function PaintFrame(f)
    local rec = S.frames[f]
    if not rec then return end
    local frac = Fraction(f.Timer) or 1
    local low = frac < FUSE.PINK
    local color = low and C.pink or (frac < FUSE.AMBER and C.amber or C.cyan)
    rec.fuse:SetColorTexture(color[1], color[2], color[3], 1)
    rec.head:SetColorTexture(color[1], color[2], color[3], 1)
    local W = Kit.SizePx(f) or 332
    local track = math.max(1, W - 2 * FUSE.MARGIN)
    local w = math.floor(track * frac + 0.5)
    Kit.Move(rec.fuse, FUSE.MARGIN, -FUSE.BOTTOM, w, FUSE.H)
    Kit.Move(rec.head, FUSE.MARGIN + math.max(0, w - 2), -(FUSE.BOTTOM - 1), 3, FUSE.H + 2)
    rec.head:SetShown(w > 0)
    rec.low = low
    Kit.PaintPlate(rec.plate, C.ink, 1, low and C.pink or C.violet, 1, 1)
end

-- What the frame is rolling for: the quality colour of the rail, read from the same call the stock frame fills itself from.
local function Refresh(f)
    local rec = S.frames[f]
    if not rec then return end
    local quality = 1
    if type(_G.GetLootRollItemInfo) == "function" and Plain(f.rollID) ~= nil then
        local ok, _, _, _, q = pcall(_G.GetLootRollItemInfo, f.rollID)
        if ok then quality = L.QualityOf(q) end
    end
    local color = L.Q[quality]
    rec.ledColor = color
    rec.led.Paint(color, 1)
    rec.band.Paint(color, 0.16)
    if type(f.IconFrame) == "table" then
        L.state.quality[f.IconFrame] = quality
        L.RefreshSlot(f.IconFrame)
    end
    for _, spec in ipairs(KEYS) do PaintKey(Key(f, spec.key)) end
    PaintFrame(f)
    PaintAdvice(f)
end

local function SkinFrame(f)
    if type(f) ~= "table" or S.frames[f] or type(f.CreateTexture) ~= "function" then return end
    -- the STUwave roll cards (LootRollWindow.lua) stand in for the stock toast: it is held out of sight, never skinned
    -- (LootRollWindow.lua loads after this file and holds the toasts itself; the setting is read here, as it reads it)
    local cfg = FS.Config
    if cfg and cfg.Get and cfg.Get("loot.rollWindow") ~= false then return end
    HeldArt.Hold(f.Background)
    HeldArt.Hold(f.Border)
    local icon = f.IconFrame
    local timer = f.Timer
    local rec = {}
    S.frames[f] = rec
    f.fsLootRollSkin = true
    rec.plate = L.Card(f, 6)
    rec.band = G.Bar(f, C.gold, 6, 6, 1)
    rec.led = G.Bar(f, C.gold, 2, 6, 1)
    if type(icon) == "table" then
        HeldArt.Hold(icon.Border)
        L.ItemSlot(icon)
    end
    G.Mono(f.Name, f, 11, C.white)
    if type(timer) == "table" then
        HeldArt.Hold(timer.Background)
        HeldArt.Hold(Try(timer.GetStatusBarTexture, timer))
        rec.track = Strip(f, C.violet, 0.18, "ARTWORK", 3, FUSE.MARGIN, FUSE.MARGIN, FUSE.BOTTOM, FUSE.H)
    end
    rec.fuse = Kit.Rect(f, FUSE.MARGIN, -FUSE.BOTTOM, 1, FUSE.H, C.cyan, 1, "ARTWORK", 4)
    Kit.Place(rec.fuse, f, FUSE.MARGIN, -FUSE.BOTTOM, 1, FUSE.H, "BOTTOMLEFT", "BOTTOMLEFT", f)
    rec.head = Kit.Rect(f, FUSE.MARGIN, -(FUSE.BOTTOM - 1), 3, FUSE.H + 2, C.cyan, 1, "ARTWORK", 5)
    Kit.Place(rec.head, f, FUSE.MARGIN, -(FUSE.BOTTOM - 1), 3, FUSE.H + 2, "BOTTOMLEFT", "BOTTOMLEFT", f)
    -- the fuse and the key colours move with the frame's own state
    for _, spec in ipairs(KEYS) do SkinKey(Key(f, spec.key), spec) end
    BuildAdvice(f, rec)
    if type(timer) == "table" then
        for _, method in ipairs({ "SetValue", "SetMinMaxValues" }) do
            Kit.HookFunc(timer, method, function() PaintFrame(f) end)
        end
    end
    Kit.HookScript(f, "OnShow", function() Refresh(f) end)
    Refresh(f)
end

-------------------------------------------------------------------------------
-- The roll history (GroupLootHistoryFrame)
-------------------------------------------------------------------------------

local HIST = { SKIN = { fillColor = Theme.COLOR_BG, accent = C.violet, title = "rolls" } }

-- The quality of the drop a history row shows, from the item link the stock Init was handed (nil when the client has not cached it).
local function DropQuality(drop)
    local link = type(drop) == "table" and Plain(drop.itemHyperlink) or nil
    local api = _G.C_Item
    if link == nil or type(api) ~= "table" or type(api.GetItemQualityByID) ~= "function" then return nil end
    local ok, q = pcall(api.GetItemQualityByID, link)
    return ok and Plain(q) or nil
end

local function PaintHistoryRow(row, drop)
    local rec = S.rows[row]
    if not rec then return end
    if drop ~= nil then rec.quality = DropQuality(drop) or rec.quality end
    local q = L.QualityOf(rec.quality)
    local color = L.Q[q]
    rec.ledColor = color
    rec.led.Paint(color, 1)
    rec.band.Paint(color, 0.18)
    local hover = rec.state and (rec.state.hover or rec.state.pressed)
    Kit.PaintPlate(rec.plate, C.ink, 1, hover and C.cyan or C.line, 1, 1)
    if type(row.Item) == "table" then
        L.state.quality[row.Item] = q
        L.RefreshSlot(row.Item)
    end
end

local function SkinHistoryRow(row)
    -- the "passed" header and spacer rows are plain frames with no item: only drop rows are cards
    if type(row) ~= "table" or S.rows[row] or type(row.CreateTexture) ~= "function" or type(row.ItemName) ~= "table" then return end
    local art = row.BackgroundArtFrame
    if type(art) == "table" then
        HeldArt.Hold(art.NameFrame)
        HeldArt.Hold(art.BorderFrame)
        G.HoldRegions(art)
    end
    local rec = {}
    S.rows[row] = rec
    rec.plate = L.Card(row, 4)
    rec.band = G.Bar(row, C.gold, 6, 8, 1)
    rec.led = G.Bar(row, C.gold, 2, 8, 1)
    if type(row.Item) == "table" then L.ItemSlot(row.Item) end
    G.Mono(row.ItemName, row, 11, C.white)
    for _, spec in ipairs({ { "WinningRollInfo", "WinningRoll", C.text }, { "PendingRollInfo", "CurrentWinnerText", C.muted },
        { "AllPassedInfo", "AllPassedText", C.pink } }) do
        local info = row[spec[1]]
        if type(info) == "table" then G.Mono(info[spec[2]], row, 11, spec[3]) end
    end
    rec.state = Kit.Track(row, function() PaintHistoryRow(row) end)
    Kit.HookFunc(row, "Init", function(_, drop) PaintHistoryRow(row, drop) end)
    PaintHistoryRow(row, row.dropInfo)
end

local function PaintGrip(btn)
    local g = S.grip
    if not g then return end
    local hover = g.state and (g.state.hover or g.state.pressed)
    local c = hover and C.cyan or C.violet
    for _, t in ipairs(g.rects) do t:SetColorTexture(c[1], c[2], c[3], 1) end
end

local function SkinGrip(btn)
    if type(btn) ~= "table" or S.grip or type(btn.CreateTexture) ~= "function" then return end
    HeldArt.HoldButton(btn)
    local bw, bh = Kit.SizePx(btn)
    bw, bh = bw or 38, bh or 14
    local x, y = math.floor((bw - 20) / 2), math.floor((bh - 6) / 2)
    S.grip = { rects = { Kit.Rect(btn, x, y, 20, 2, C.violet, 1, "OVERLAY", 4), Kit.Rect(btn, x + 4, y + 4, 12, 2, C.violet, 1, "OVERLAY", 4) } }
    S.grip.state = Kit.Track(btn, PaintGrip)
    PaintGrip(btn)
end

local function SkinHistory(win)
    if type(win) ~= "table" or S.done.history then return end
    S.done.history = true
    PanelSkins.SkinPanelCached(win, HIST.SKIN)
    PanelSkins.HookShowOnce(win, "fsLootHistoryShowHooked", function(self) PanelSkins.SkinPanelCached(self, HIST.SKIN) end)
    local timer = win.Timer
    if type(timer) == "table" then
        HeldArt.Hold(timer.Background)
        HeldArt.Hold(timer.Border)
        if type(timer.Fill) == "table" and type(timer.Fill.SetVertexColor) == "function" then
            pcall(timer.Fill.SetVertexColor, timer.Fill, C.cyan[1], C.cyan[2], C.cyan[3], 1)
        end
        Char.PaintBox(Char.Box(win, "BORDER", timer), C.ink, 1, C.dim, 1, 1)
    end
    SkinGrip(win.ResizeButton)
    PanelSkins.SweepOnShow(win)
    G.Rows(win.ScrollBox, function(row) Step("history.row", SkinHistoryRow, row) end)
end

-------------------------------------------------------------------------------
-- Drive
-------------------------------------------------------------------------------

-- The advice reads the bags, the worn gear and item data the client may not have cached yet: any of those changing repaints the
-- cards that are showing.
local function RepaintShown()
    for f in pairs(S.frames) do
        if Plain(Try(f.IsShown, f)) then PaintAdvice(f) end
    end
end
R.RepaintShown = RepaintShown

if Advice and type(_G.CreateFrame) == "function" then
    local watch = _G.CreateFrame("Frame")
    for _, ev in ipairs({ "BAG_UPDATE_DELAYED", "PLAYER_EQUIPMENT_CHANGED", "GET_ITEM_INFO_RECEIVED", "SKILL_LINES_CHANGED",
        "PLAYER_TALENT_UPDATE", "ACTIVE_TALENT_GROUP_CHANGED", "CHARACTER_POINTS_CHANGED", "COMBAT_RATING_UPDATE" }) do
        pcall(watch.RegisterEvent, watch, ev)
    end
    watch:SetScript("OnEvent", function() Kit.Later(RepaintShown) end)
    if FS.Config and FS.Config.OnChange then
        FS.Config.OnChange(Advice.SETTING.key, RepaintShown)
        if Advice.SPEC_SETTING then FS.Config.OnChange(Advice.SPEC_SETTING.key, RepaintShown) end
    end
end

local function Build()
    for i = 1, FRAME_COUNT do Step("frame" .. i, SkinFrame, G.Named("GroupLootFrame" .. i)) end
    Step("history", SkinHistory, G.Named("GroupLootHistoryFrame"))
end

local entries = {}
for i = 1, FRAME_COUNT do entries[i] = { name = "GroupLootFrame" .. i, guard = "fsLootRollSkin" } end
entries[#entries + 1] = { name = "GroupLootHistoryFrame", guard = "fsSkinCache" }
PanelSkins.RegisterInspect("LootRolls", entries)

-- The Loot module (its own power switch and /fsconfig page): the loot window, the roll cards and their advice.
local MS = FS.ModuleSwitch
if MS then MS.WhenOn("m.loot", function() MS.MarkBuilt("m.loot") end) end
PanelSkins.DeferCombat(Build, "m.loot")
PanelSkins.WatchAddonLoad(function() PanelSkins.DeferCombat(Build, "m.loot") end, nil, "m.loot")
