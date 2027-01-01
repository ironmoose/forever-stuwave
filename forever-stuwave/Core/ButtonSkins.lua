-- Forever STUwave: ButtonSkins
-- The STUwave close button (a 6 x 6 pixel X on a small cut plate) and, below it, the text button, drawn
-- ON Blizzard's own buttons. Blizzard's art is held invisible (FS.HeldArt); the plate, ring, halo and
-- glyph are textures added to the button, and its label's font objects are our own.
--
-- Skin only. Nothing here writes a script handler, an attribute or the enabled state, so every button
-- keeps its own click path (Log Out, Exit Game and Options among them); the one geometry write, the
-- X's size and seat, is skipped for a protected button in combat. State is kept in weak-keyed tables,
-- never as fields on a Blizzard frame, so a pooled button that is recycled in a secure call chain is not
-- tainted by a field we wrote.
--
-- One state vocabulary for both (the ConfigWindow convention, the console keys' halo): hover washes the
-- face 16% toward the ring colour and takes the ring to full alpha, pressed washes 32%, disabled is the
-- whole piece at 0.4 and takes no hover or press. Design study: the close-button mockup of 2026-10-21.

local _, FS = ...
local Theme = FS.Theme

local ButtonSkins = {}
FS.ButtonSkins = ButtonSkins

local MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
local GLOW_ROUND_TEXTURE = MEDIA .. "glow_round.tga"

local WHITE = { 1, 1, 1, 1 }

-- The close button, in UI units (the glyph is in physical pixels): a 14 x 14 plate with a 3 unit chamfer at
-- the two cut corners, seated 5 in and 3 down from the panel's top-right corner so it sits inside the border
-- and inside the 18 unit title band, a hit rect 3 wider each side and below and 2 above, and a 6 x 6 pixel X.
local X = {
    PLATE = 14, CHAMFER = 3, GLYPH = 6, SEAT_R = 5, SEAT_T = 3, DISC = 12, GAP = 4,
    HIT = { -3, -3, -2, -3 },
    -- Under the iron themes (Viking, Runestone) the plate's double frame line runs 3 px in from the edge, where the
    -- default seat put the X right on it: the X sits IRON_SEAT_PX physical pixels in from the top and the right instead,
    -- clear of the line and its corner stair, with an iron ring (the theme's line colour), no halo and a rune coloured glyph.
    IRON_SEAT_PX = 7,
    -- A text button this tall or shorter wears the small step plate under the stair themes (SkinTextButton).
    SHORT_STAIR_H = 24,
}
ButtonSkins.X = X

-- Per state: ring alpha, halo alpha, face wash toward the ring colour, label/glyph lift toward white,
-- glow behind the glyph, and the alpha the whole piece is drawn at.
local STATES = {
    normal   = { ring = 0.70, halo = 0.35, wash = 0,    lift = 0,    glow = 0,    al = 1 },
    hover    = { ring = 1.00, halo = 0.70, wash = 0.16, lift = 0.12, glow = 0.45, al = 1 },
    pressed  = { ring = 1.00, halo = 0.50, wash = 0.32, lift = 0.40, glow = 0.30, al = 1 },
    disabled = { ring = 0.70, halo = 0,    wash = 0,    lift = 0,    glow = 0,    al = 0.4 },
}

-- The ring, face and halo are nine-sliced files, and the engine draws a sliced file's texels one PHYSICAL pixel
-- each (the ring is one pixel and the chamfer three whatever a frame's scale), while an anchor offset is in UI
-- units. Theme.SkinButton puts the halo 4 units past the ring, which is 4 texels only at one pixel per unit; at
-- the player's 1.2 the four texel falloff starts 0.8 px out, leaving a dark pixel between ring and halo that
-- reads as a second ring around a small plate (the X). The halo is therefore seated in pixels, HALO_PX past
-- the ring, and a text button's plate is inset TEXT_INSET_PX inside the button so the halos of stacked buttons
-- (the Game Menu's) leave a gap; a plate never gets smaller than MIN_PLATE_PX tall.
local HALO_PX = Theme.SLICE_CUT2_GLOW_PAD or 4
local TEXT_INSET_PX = 3
local MIN_PLATE_PX = 12

local parts = setmetatable({}, { __mode = "k" })  -- button -> its skin pieces and state

function ButtonSkins.Parts(button)
    return parts[button]
end

local function Mix(a, b, t)
    return { a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t }
end

-- The state a button is drawn in. A disabled button takes no hover or press (motion scripts still fire on one).
local function StateName(button, p)
    if type(button.IsEnabled) == "function" and not button:IsEnabled() then return "disabled" end
    if p.pressed then return "pressed" end
    if p.hover then return "hover" end
    return "normal"
end

-------------------------------------------------------------------------------
-- Pixels
-------------------------------------------------------------------------------

-- Physical pixels per UI unit at `frame`; 1 when the client will not say.
local function PixelsPerUnit(frame)
    local helpers = FS.FrameHelpers
    local ppu = helpers and helpers.PixelsPerUnit and helpers.PixelsPerUnit(frame)
    if type(ppu) == "number" and ppu > 0 then return ppu end
    return 1
end

-- An even pixel count for `units`, so a glyph of even size centres on a pixel edge.
local function EvenPixels(units, es)
    local n = math.max(2, math.ceil(units * es - 1e-6))
    if n % 2 == 1 then n = n + 1 end
    return n
end

local function RoundPx(units, es)
    return math.floor(units * es + 0.5) / es
end

local function Snap(texture)
    if texture and texture.SetSnapToPixelGrid then
        pcall(texture.SetSnapToPixelGrid, texture, true)
        if texture.SetTexelSnappingBias then pcall(texture.SetTexelSnappingBias, texture, 0) end
    end
end

-- The close X: two one pixel diagonals of an even n x n square (they never share a pixel). { x, y } cells
-- from the glyph's top left.
function ButtonSkins.XCells(n)
    local cells = {}
    for k = 0, n - 1 do
        cells[#cells + 1] = { k, k }
        cells[#cells + 1] = { n - 1 - k, k }
    end
    return cells
end

-- The other glyphs of the plate, on the same 6 x 6 pixel grid and the same one pixel cells: a MINUS (a 6 x 2 bar, for a
-- button that collapses something) and a PLUS (a two pixel cross, for one that expands it again).
function ButtonSkins.GlyphCells(kind)
    if kind == "max" then
        -- a window: 6 x 6 outline with a 2 px title bar
        local cells = {}
        for x = 0, 5 do
            cells[#cells + 1] = { x, 0 }; cells[#cells + 1] = { x, 1 }; cells[#cells + 1] = { x, 5 }
        end
        for y = 2, 4 do cells[#cells + 1] = { 0, y }; cells[#cells + 1] = { 5, y } end
        return cells
    end
    if kind == "minus" or kind == "plus" then
        local cells = {}
        for x = 0, 5 do cells[#cells + 1] = { x, 2 }; cells[#cells + 1] = { x, 3 } end
        if kind == "plus" then
            for _, y in ipairs({ 0, 1, 4, 5 }) do cells[#cells + 1] = { 2, y }; cells[#cells + 1] = { 3, y } end
        end
        return cells
    end
    return ButtonSkins.XCells(X.GLYPH)
end

-- True when the button is protected AND we are in combat: its size, anchors and hit rect are off limits.
local function Locked(button)
    if not (InCombatLockdown and InCombatLockdown()) then return false end
    if type(button.IsProtected) ~= "function" then return false end
    local ok, protected = pcall(button.IsProtected, button)
    return ok and protected and true or false
end

-------------------------------------------------------------------------------
-- Hooks shared by both skins
-------------------------------------------------------------------------------

-- Post-hooks the scripts a button's look follows. HookScript throws for a script the object does not have,
-- so each is its own pcall; the primary handlers (Blizzard's OnClick above all) are never replaced.
local function HookScripts(button, p, paint, onShow)
    -- Through FS.ControlKit.HookScript (loaded later, looked up at call time): inside the world map the show and enable
    -- scripts become method post-hooks, so they cannot taint the map's own steps.
    local function hook(script, fn)
        local kit = FS.ControlKit
        if kit and kit.HookScript then kit.HookScript(button, script, fn)
        elseif type(button.HookScript) == "function" then pcall(button.HookScript, button, script, fn) end
    end
    hook("OnEnter", function(self) p.hover = true; paint(self) end)
    hook("OnLeave", function(self) p.hover, p.pressed = false, false; paint(self) end)
    hook("OnMouseDown", function(self) p.pressed = true; paint(self) end)
    hook("OnMouseUp", function(self) p.pressed = false; paint(self) end)
    hook("OnHide", function() p.hover, p.pressed = false, false end)
    hook("OnShow", function(self) if onShow then onShow(self) end; paint(self) end)
    hook("OnEnable", paint)
    hook("OnDisable", paint)
end

-- The textures an earlier Theme.SkinButton call drew on a button (ring and glow): not Blizzard's, so not held.
local function OwnPieces(button)
    local keep = {}
    local skin = button.fsSkin
    if type(skin) == "table" then
        if skin.glow then keep[skin.glow] = true end
        if skin.border and skin.border.ring then keep[skin.border.ring] = true end
    end
    return keep
end

-- The colour a button's face starts from: the theme's own (Core/ThemeMaterials.lua), else the shared button ink.
local function FaceInk()
    local materials = FS.ThemeMaterials
    return materials and materials.ButtonInk and materials.ButtonInk() or Theme.COLOR_BUTTON_INK
end

-- Ring, halo and face of a button at chamfer `c`: the Theme.SkinButton ring and glow (reused when an earlier
-- call drew them) plus a cut slice fill under them. Returns skin, face, flatFace.
local function BuildPlate(button, accent, chamfer)
    local skin = Theme.SkinButton(button, { borderColor = accent, chamfer = chamfer, glowAlpha = STATES.normal.halo })
    skin.managed = true -- SeatPlate seats the halo (inset and pixels), not Theme's own re-seat
    local face = Theme.AddCutSliceFill(button, FaceInk(), chamfer)
    local flat = false
    if not face then
        -- "round" corners, or a client that cannot slice a texture: a flat fill is what is left
        face = button:CreateTexture(nil, "BACKGROUND")
        face:SetAllPoints(button)
        flat = true
    end
    return skin, face, flat
end

local function Place(region, button, d)
    region:ClearAllPoints()
    region:SetPoint("TOPLEFT", button, "TOPLEFT", d, -d)
    region:SetPoint("BOTTOMRIGHT", button, "BOTTOMRIGHT", -d, d)
end

-- Seats the face and ring p.inset physical pixels inside `button` and the halo HALO_PX past the ring. Only our
-- own textures are anchored, so this is safe on a protected button in combat.
local function SeatPlate(button, p, es)
    local inset = p.inset / es
    Place(p.face, button, inset)
    Place(p.ring, button, inset)
    Place(p.halo, button, inset - HALO_PX / es)
    if p.art then
        Place(p.art.face, button, inset)
        FS.ThemeMaterials.SizeButtonArt(p.art, (button:GetHeight() or 0) * es - 2 * p.inset)
    end
    p.plateEs = es
end

local function PaintPlate(p, accent, S)
    if p.art then   -- the baked face (the framed themes) stands in for the plate's fill and ring
        local state = "normal"
        for name, look in pairs(STATES) do if look == S then state = name end end
        FS.ThemeMaterials.PaintButtonArt(p.art, state)
        p.face:SetAlpha(0)
        p.ring:SetAlpha(0)
    end
    local face = Mix(FaceInk(), accent, S.wash)
    if p.flat then
        p.face:SetColorTexture(face[1], face[2], face[3], S.al)
    else
        p.face:SetVertexColor(face[1], face[2], face[3], S.al)
    end
    p.ring:SetVertexColor(accent[1], accent[2], accent[3], S.ring * S.al)
    -- no halo on an iron plate (the X and the text button set p.iron); a theme with a thin glow draws it thin (Shades: a third), and
    -- one with the glow off has the halo muted by Theme.MuteGlow already. Synthwave's number passes through unchanged.
    local halo = p.iron and 0 or Theme.GlowScaled(S.halo * S.al)
    p.halo:SetVertexColor(accent[1], accent[2], accent[3], halo)
end

-------------------------------------------------------------------------------
-- The close button (the X)
-------------------------------------------------------------------------------

local function PaintX(button)
    local p = parts[button]
    if not p then return end
    local S = STATES[StateName(button, p)]
    local pink = p.accent or Theme.COLOR_HEALTH
    if p.iron then
        PaintPlate(p, p.iron.ring, S)
        p.halo:SetVertexColor(0, 0, 0, 0)
        pink = p.iron.glyph
    else
        PaintPlate(p, pink, S)
    end
    local g = Mix(pink, WHITE, S.lift)
    for i = 1, #p.glyph do p.glyph[i]:SetColorTexture(g[1], g[2], g[3], S.al) end
    p.disc:SetVertexColor(pink[1], pink[2], pink[3], S.glow * S.al)
    p.disc:SetShown(S.glow > 0)
end

-- Size, seat and glyph. The size and seat are skipped for a protected button in combat; the glyph is then
-- centred on whatever size the button has.
local function SeatX(button, p)
    local es = PixelsPerUnit(button)
    if not Locked(button) and p.es ~= es then
        local size = EvenPixels(X.PLATE, es) / es
        button:SetSize(size, size)
        button:ClearAllPoints()
        if p.beside then
            button:SetPoint("RIGHT", p.beside, "LEFT", -RoundPx(X.GAP, es), 0)
        elseif p.iron then
            button:SetPoint("TOPRIGHT", p.anchor, "TOPRIGHT", -X.IRON_SEAT_PX / es, -X.IRON_SEAT_PX / es)
        else
            button:SetPoint("TOPRIGHT", p.anchor, "TOPRIGHT", -RoundPx(X.SEAT_R, es), -RoundPx(X.SEAT_T, es))
        end
        if button.SetHitRectInsets then button:SetHitRectInsets(X.HIT[1], X.HIT[2], X.HIT[3], X.HIT[4]) end
        p.es = es
    end
    if p.plateEs ~= es then SeatPlate(button, p, es) end
    local bw = math.floor((button:GetWidth() or 0) * es + 0.5)
    local bh = math.floor((button:GetHeight() or 0) * es + 0.5)
    local key = bw .. ":" .. bh .. ":" .. es .. ":" .. p.kind
    if p.glyphKey == key then return end
    p.glyphKey = key
    local px = 1 / es
    local mx, my = math.floor((bw - X.GLYPH) / 2), math.floor((bh - X.GLYPH) / 2)
    local cells = ButtonSkins.GlyphCells(p.kind)
    for i, cell in ipairs(cells) do
        local t = p.glyph[i]
        if not t then
            t = button:CreateTexture(nil, "OVERLAY", nil, 3)
            Snap(t)
            p.glyph[i] = t
        end
        t:ClearAllPoints()
        t:SetSize(px, px)
        t:SetPoint("TOPLEFT", button, "TOPLEFT", (mx + cell[1]) * px, -(my + cell[2]) * px)
        t:Show()
    end
    for i = #cells + 1, #p.glyph do p.glyph[i]:Hide() end
end

-- Skins an icon-only close button as the STUwave X: its Blizzard art held hidden, a 14 unit cut plate with a
-- pink ring and halo, a 6 x 6 pixel X. opts.anchor is the frame it is seated to (default its parent).
-- opts.glyph is "x" (default), "minus", "plus" or "max" (see SetGlyph). opts.accent replaces the pink (a window's size toggle
-- is cyan); opts.beside seats the button just left of that frame (the close button) instead of the top right corner. Idempotent; returns the skin pieces ({ face, ring,
-- halo, disc, glyph }).
function ButtonSkins.SkinCloseButton(button, opts)
    if type(button) ~= "table" or type(button.CreateTexture) ~= "function" then return nil end
    if parts[button] then return parts[button] end
    opts = opts or {}

    if FS.HeldArt then FS.HeldArt.HoldButton(button, OwnPieces(button)) end

    local p = { hover = false, pressed = false, glyph = {}, inset = 0, kind = opts.glyph or "x" }
    parts[button] = p
    p.anchor = opts.anchor or (button.GetParent and button:GetParent()) or UIParent
    p.accent, p.beside = opts.accent, opts.beside
    -- the iron themes' look (X.IRON_SEAT_PX); a theme change takes a reload, so it is read once here
    local materials = FS.ThemeMaterials
    if materials and type(materials.IsIron) == "function" and materials.IsIron() then
        local rune = materials.RUNES and materials.RUNES[Theme.materialsId]
        p.iron = { ring = Theme.COLOR_BORDER or WHITE, glyph = opts.accent or (rune and rune.glow) or Theme.COLOR_HEALTH }
    end

    local skin, face, flat = BuildPlate(button, opts.accent or Theme.COLOR_HEALTH, X.CHAMFER)
    p.face, p.flat, p.halo, p.ring = face, flat, skin.glow, skin.border.ring
    p.art = materials and materials.ButtonArt and materials.ButtonArt(button) or nil

    p.disc = button:CreateTexture(nil, "OVERLAY", nil, 2)
    p.disc:SetTexture(GLOW_ROUND_TEXTURE)
    p.disc:SetBlendMode("ADD")
    if Theme.MuteGlow then Theme.MuteGlow(p.disc) end
    p.disc:SetSize(X.DISC, X.DISC)
    p.disc:SetPoint("CENTER", button, "CENTER", 0, 0)

    SeatX(button, p) -- makes and seats the glyph cells
    PaintX(button)
    HookScripts(button, p, PaintX, function(self) SeatX(self, p) end)
    return p
end

-- Switches a skinned plate's glyph to "x", "minus" or "plus" (a collapse button follows its state with it). Our
-- own textures only.
function ButtonSkins.SetGlyph(button, kind)
    local p = parts[button]
    if not p or p.kind == kind or not p.disc then return end
    p.kind = kind
    SeatX(button, p)
    PaintX(button)
end

-- A new close button on `parent`, seated top right, calling `onClick` (the parent's own Hide, usually).
function ButtonSkins.NewCloseButton(parent, onClick)
    local button = CreateFrame("Button", nil, parent)
    if button.RegisterForClicks then button:RegisterForClicks("LeftButtonUp") end
    if onClick then button:SetScript("OnClick", onClick) end
    ButtonSkins.SkinCloseButton(button, { anchor = parent })
    return button
end

-------------------------------------------------------------------------------
-- The text button
-------------------------------------------------------------------------------

-- Ring colour and label colour per accent. Violet is the default; cyan marks the primary action of a
-- dialog, pink a warning one (Log Out, Exit Game, Defaults). The face is the same ink in all three.
local ACCENTS = {
    violet = { ring = "COLOR_BORDER", label = "COLOR_POWER", name = "Violet" },
    cyan   = { ring = "COLOR_POWER",  label = "COLOR_POWER", name = "Cyan" },
    pink   = { ring = "COLOR_HEALTH", label = "COLOR_HEALTH", name = "Pink" },
}

-- The colour a token names. The controls kit's accent roles stand in for the power and health tokens (the same colours in every
-- theme but Viking and Runestone, whose chrome wears its accent and its rune glow and not the blue and red of the bars), so a
-- text button reads like the close button beside it. Looked up at use: the kit loads after this file.
local ROLE = { COLOR_POWER = "HOT", COLOR_HEALTH = "ON" }
local function AccentColor(token)
    local kit = FS.ControlKit
    return (ROLE[token] and kit and kit[ROLE[token]]) or Theme[token]
end

local function AccentOf(name)
    local a = ACCENTS[name] or ACCENTS.violet
    return (ACCENTS[name] and name) or "violet", AccentColor(a.ring), AccentColor(a.label), a.name
end

-- Our own font objects for a label (accent x size): the engine swaps a button's text between its normal,
-- highlight and disabled font objects as it is entered, left, enabled and disabled, so a colour set on the
-- font string alone would be undone on the next state change. Shared by every button of that accent and size.
local fontSets = {}

local function LabelFontSet(accent, size)
    local key = accent .. ":" .. size
    if fontSets[key] then return fontSets[key] end
    local _, _, label, cap = AccentOf(accent)
    local function make(suffix, lift, alpha)
        if type(CreateFont) ~= "function" then return nil end
        local ok, object = pcall(CreateFont, "ForeverSTUwaveTextButton" .. cap .. size .. suffix)
        if not ok or not object then return nil end
        pcall(object.SetFont, object, Theme.FONT_MONO, size, "")
        local c = Mix(label, WHITE, lift)
        pcall(object.SetTextColor, object, c[1], c[2], c[3], alpha)
        pcall(object.SetShadowColor, object, 0, 0, 0, 0)
        return object
    end
    local set = {
        normal = make("", STATES.normal.lift, STATES.normal.al),
        highlight = make("Hover", STATES.hover.lift, STATES.hover.al),
        disabled = make("Off", STATES.disabled.lift, STATES.disabled.al),
    }
    fontSets[key] = set
    return set
end

local function PaintText(button)
    local p = parts[button]
    if not p then return end
    local S = STATES[StateName(button, p)]
    PaintPlate(p, p.accentColor, S)
    if p.fs then
        local c = Mix(p.label, WHITE, S.lift)
        p.fs:SetTextColor(c[1], c[2], c[3], S.al)
    end
end

-- The plate's inset for a button of this height (physical pixels): TEXT_INSET_PX, less on a short button so the
-- plate keeps MIN_PLATE_PX; 0 while the button has no height yet.
local function TextInset(button, es)
    local h = math.floor((button:GetHeight() or 0) * es + 0.5)
    return math.max(0, math.min(TEXT_INSET_PX, math.floor((h - MIN_PLATE_PX) / 2)))
end

-- Seats the plate, again when the pixel scale or the button's height has changed (cheap otherwise).
local function SeatText(button)
    local p = parts[button]
    if not p then return end
    local es = PixelsPerUnit(button)
    local inset = TextInset(button, es)
    if p.plateEs == es and p.inset == inset then return end
    p.inset = inset
    SeatPlate(button, p, es)
end

local function PaintAndSeatText(button)
    SeatText(button)
    PaintText(button)
end

-- Puts a skinned text button's hover hooks back after Blizzard replaced its OnEnter/OnLeave with SetScript, which
-- drops every HookScript on them. The Game Menu does that on every open (MainMenuFrameMixin:AddButton SetScripts both,
-- to nil or a tooltip, on each pooled button), so its buttons lost their hover. Run it after the replacing call.
function ButtonSkins.RehookMotion(button)
    local p = parts[button]
    if not p or type(button.HookScript) ~= "function" then return end
    p.hover, p.pressed = false, false
    -- Only when the scripts were really replaced since our last hook: a HookScript changes what GetScript returns, so the
    -- same functions as after our last hook mean our hooks are still on them and another pair would stack.
    local enter = type(button.GetScript) == "function" and button:GetScript("OnEnter")
    local leave = type(button.GetScript) == "function" and button:GetScript("OnLeave")
    if not (p.motionEnter and enter == p.motionEnter and leave == p.motionLeave) then
        pcall(button.HookScript, button, "OnEnter", function(self) p.hover = true; PaintText(self) end)
        pcall(button.HookScript, button, "OnLeave", function(self) p.hover, p.pressed = false, false; PaintText(self) end)
        if type(button.GetScript) == "function" then
            p.motionEnter, p.motionLeave = button:GetScript("OnEnter"), button:GetScript("OnLeave")
        end
    end
    PaintText(button)
end

-- Points a button's three label font objects at the accent's set.
local function SetLabelFonts(button, p)
    local set = LabelFontSet(p.accent, p.size)
    if not (set.normal and set.highlight and set.disabled) then
        if p.fs then Theme.ApplyMono(p.fs, p.size, p.label) end -- no font objects here: style the font string itself
        return
    end
    if button.SetNormalFontObject then button:SetNormalFontObject(set.normal) end
    if button.SetHighlightFontObject then button:SetHighlightFontObject(set.highlight) end
    if button.SetDisabledFontObject then button:SetDisabledFontObject(set.disabled) end
end

-- Skins a labelled Blizzard button as the STUwave text button: its Blizzard art held hidden, an ink cut plate
-- with a ring and halo in the accent, our font for the label. opts.accent is "violet" (default), "cyan" or
-- "pink"; opts.size the label size (default 11, 13 on a button 30 units or taller). Skinning again only
-- changes the accent. Never writes the button's text, size, anchors, scripts or enabled state.
function ButtonSkins.SkinTextButton(button, opts)
    if type(button) ~= "table" or type(button.CreateTexture) ~= "function" then return nil end
    opts = opts or {}
    local accent, ring, label = AccentOf(opts.accent)
    -- the iron themes ring every text button in the theme's line colour with no halo; the accent is told by the label (Core
    -- keeps the accent's own ring in every other theme)
    local materials = FS.ThemeMaterials
    local iron = materials and type(materials.IsIron) == "function" and materials.IsIron() or false
    if iron then ring = Theme.COLOR_BORDER end

    local p = parts[button]
    if p then
        if p.accent ~= accent then
            p.accent, p.accentColor, p.label = accent, ring, label
            SetLabelFonts(button, p)
            PaintText(button)
        end
        return p
    end

    if FS.HeldArt then FS.HeldArt.HoldButton(button, OwnPieces(button)) end

    local height = button.GetHeight and button:GetHeight() or 0
    p = { hover = false, pressed = false, glyph = {}, accent = accent, accentColor = ring, label = label,
        size = opts.size or ((height or 0) >= 30 and 13 or 11), iron = iron or nil }
    parts[button] = p
    p.fs = type(button.GetFontString) == "function" and button:GetFontString() or nil

    local chamfer = opts.chamfer or Theme.CutSize(height) or X.CHAMFER
    -- the stair themes (Viking, Runestone, Ice) step every corner 6 pixels and a little past: on a button this short (the layout
    -- editor's DONE, 18 to 24 tall) that is a notch the size of the button's corner, so it wears the small step plate they use for
    -- every other short plate. Every other theme, and a caller that names its own chamfer, keeps what it had.
    local kind = Theme.shapeKind   -- (the framed themes' short buttons are nearly square too)
    local steps = kind == "stair" or kind == "bevel" or kind == "scoop"
    if not opts.chamfer and steps and height > 0 and height <= X.SHORT_STAIR_H and materials and materials.PLATE_CHAMFER then
        chamfer = materials.PLATE_CHAMFER
    end
    if chamfer < 2 then chamfer = Theme.CUT_SIZES[1] end
    local skin, face, flat = BuildPlate(button, ring, chamfer)
    p.face, p.flat, p.halo = face, flat, skin.glow
    p.ring = skin.border.ring
    p.art = materials and materials.ButtonArt and materials.ButtonArt(button) or nil
    SetLabelFonts(button, p)
    p.inset = 0
    PaintAndSeatText(button)
    HookScripts(button, p, PaintAndSeatText)
    return p
end

-------------------------------------------------------------------------------
-- Which button of a panel is the X
-------------------------------------------------------------------------------

local function IsButton(obj)
    if type(obj) ~= "table" or type(obj.GetObjectType) ~= "function" or type(obj.HookScript) ~= "function" then
        return false
    end
    local ok, kind = pcall(obj.GetObjectType, obj)
    return ok and kind == "Button"
end

-- A button with a label is a text button, whatever it is called: Blizzard's SettingsPanel.CloseButton is the
-- bottom "Close" button, its real X is ClosePanelButton.
local function HasLabel(button)
    local function labelled(text)
        if text == nil then return false end
        if FS.IsSecret and FS.IsSecret(text) then return true end
        return type(text) == "string" and text ~= ""
    end
    if type(button.GetText) == "function" and labelled(button:GetText()) then return true end
    local fs = type(button.GetFontString) == "function" and button:GetFontString()
    return (fs and type(fs.GetText) == "function" and labelled(fs:GetText())) or false
end

-- The close-type buttons of `frame`, each { button, kind = "x" | "text" }: ClosePanelButton, CloseButton, the
-- border frame's CloseButton and the <Name>CloseButton / <Name>ClosePanelButton globals, a button reachable
-- two ways listed once.
function ButtonSkins.ResolveCloseButtons(frame)
    local out, seen = {}, {}
    if type(frame) ~= "table" then return out end
    local function add(button)
        if IsButton(button) and not seen[button] then
            seen[button] = true
            out[#out + 1] = { button = button, kind = HasLabel(button) and "text" or "x" }
        end
    end
    add(frame.ClosePanelButton)
    add(frame.CloseButton)
    if type(frame.BorderFrame) == "table" then add(frame.BorderFrame.CloseButton) end
    local name = type(frame.GetName) == "function" and frame:GetName()
    if type(name) == "string" and name ~= "" then
        add(_G[name .. "CloseButton"])
        add(_G[name .. "ClosePanelButton"])
    end
    return out
end

-- Skins the close controls of a panel: the icon-only X as the STUwave X seated to the panel, a labelled
-- Close as a text button. Called by Theme.SkinPanel.
function ButtonSkins.SkinFrameClose(frame)
    for _, found in ipairs(ButtonSkins.ResolveCloseButtons(frame)) do
        if found.kind == "x" then
            ButtonSkins.SkinCloseButton(found.button, { anchor = frame })
        elseif ButtonSkins.SkinTextButton then
            ButtonSkins.SkinTextButton(found.button)
        end
    end
end
