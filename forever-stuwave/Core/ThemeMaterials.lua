-- Forever STUwave: ThemeMaterials
--
-- What a picked theme's plates are MADE of, drawn over the shape and colours Theme.lua and ThemeTokens.lua already give them
-- (mockups/theme-materials-2026-11-26.html, the PICKED sections):
--
--   Fire       a charred tile, heat rising from the foot of every plate, ember cracks, blade corner glints, a flickering
--              rim and embers drifting off the tops
--   Ice        1 px pixel art on navy: dotted rails, a dithered frost band at the foot, icicles under the bottom edges,
--              Fingers of Frost crystal clusters, the Hagalaz mark on the console tab, a glint sweep and falling snow
--   Viking     (Hearth iron) a thin double frame line, small corner brackets and, on the console tab, a RUNE BAND: the tab
--   Runestone  grows a tier above its top line and the runes sit carved in it above a hairline (Runestone: stone speckle,
--              red runes glowing softly)
--
-- Everything is a baked piece (Media/Textures/themes/<dir>/m_*.tga, tools/assets/generate_theme_materials.py): tiling fills,
-- nine-slice frames, small sprites, flat vertex tints and alpha fades. Particles are pooled textures with an animation group
-- each (engine side, nothing runs per frame); there are no masks and no blur. Every particle and animation has a switch
-- (Theme.fx.ember / snow / flick / shine / rune, the master Animations switch above them) and is never built when it is off.
-- Synthwave has no materials: every entry point answers at once, so the default look draws nothing extra.
--
-- The hooks: Theme.AddPanelChrome calls M.Plate for every skinned plate (the chat passes its kind through SkinPanel, the unit
-- frame calls it once) and Console.lua calls M.SeatConsole at the end of each seating. Numbers are design px under the
-- Console's `art` frame and UI units on a plate.
--
-- Background opacity (Core/Backgrounds.lua): the pieces that are part of a plate's FILL (the charred tile, the heat, the cracks,
-- the mist, the stone speckle) are tagged for the plate's own part, so a plate set to 0 percent loses them with its fill. The
-- rails, brackets, icicles, runes, glints and particles are borders and decoration and are never tagged.

local _, FS = ...

local Theme = FS.Theme or {}
local M = {}
FS.ThemeMaterials = M

local MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
local FROST_GLINT = MEDIA .. "mage_frost_glint.tga"   -- the Mage's own glint sprite, reused for the Ice sweep
local FROST_CLUSTER = MEDIA .. "mage_fingers.tga"     -- Fingers of Frost: the lit cluster is the top left 32 x 32 cell
-- The halo pieces the Fire rim flickers. Not gapHalo: the Console shows or hides that patch by its alpha (Console.lua
-- ApplyPatchAlpha), and a looping alpha animation on it lit the Console's top glow across the class shoulders (live 2026-11-29).
local HALO = { "haloTL", "haloTop", "haloTop2", "haloTabTop", "haloTR", "haloRight", "haloBR", "haloBottom", "haloBL", "haloLeft" }

-------------------------------------------------------------------------------
-- The pieces
-------------------------------------------------------------------------------

-- A small deterministic generator (the same recipe the mockup uses), so a plate's cracks and flakes land the same every login
-- and the global math.random is left alone.
local function Rng(seed)
    local state = seed % 4294967296
    return function()
        state = (state * 1664525 + 1013904223) % 4294967296
        return state / 4294967296
    end
end

-- The picked theme's chrome entry: the files its folder holds (Core/ThemeChromeData.lua).
local function Spec()
    local key = Theme.chromeKey or Theme.materialsId
    return FS.ThemeChrome and key and FS.ThemeChrome[key]
end

-- The path of material `name` (no extension) in the picked theme's folder, nil when the theme did not bake it.
local function File(name)
    local spec = Spec()
    if spec and spec.files[name .. ".tga"] then return MEDIA .. "themes\\" .. spec.dir .. "\\" .. name .. ".tga" end
end
M.File = File

local function On(name)
    return Theme.FxOn and Theme.FxOn(name) == true
end

-- A piece of the fill: it follows the Background opacity of `part` (nil or false: not tagged). Looked up at call time, as the
-- harness worlds that load Theme.lua alone have no Backgrounds.lua.
local function Fill(part, t)
    if part and Theme.BgTag then Theme.BgTag(part, t) end
    return t
end

local function Rgb(token, fallback)
    local c = Theme[token] or fallback
    return c[1], c[2], c[3]
end

-- Every material of a plate or the console is one of these, drawn through the same few calls.
local function Tex(host, layer, sub)
    local t = host:CreateTexture(nil, layer, nil, sub)
    if t.SetSnapToPixelGrid then t:SetSnapToPixelGrid(false) end
    return t
end

-- Theme.dye (Core/ThemeTokens.lua) is set when the colours worn are not the ones the frames' own pieces were painted in. A painted
-- piece then goes grey and takes the dye; `r, g, b, a` is the tint it wears in its own colours (white when left out).
local function Dye(t, r, g, b, a)
    local dye = Theme.dye
    if dye and t.SetDesaturated then
        t:SetDesaturated(true)
        t:SetVertexColor(dye[1], dye[2], dye[3], a or 1)
    elseif r then
        t:SetVertexColor(r, g, b, a or 1)
    end
end

-- A colour written out as numbers, as light as it was in the dye's hue: `c` itself when nothing is dyed.
function M.Dyed(c)
    local dye = Theme.dye
    if not dye then return c end
    local lum = 0.3 * c[1] + 0.59 * c[2] + 0.11 * c[3]
    return { dye[1] * lum, dye[2] * lum, dye[3] * lum, c[4] }
end

-- A tiling fill: horizontal and/or vertical repeats of a texture at its native size.
local function Tile(t, path, horiz, vert, filter)
    t:SetTexture(path, horiz and "REPEAT" or "CLAMP", vert and "REPEAT" or "CLAMP", filter)
    if horiz then t:SetHorizTile(true) end
    if vert then t:SetVertTile(true) end
end

local function Anchor2(t, host, x0, y0, x1, y1, fromBottom)
    -- TOPLEFT at (x0, -y0) and BOTTOMRIGHT at (-x1, y1) of the host (or BOTTOM based when fromBottom)
    t:ClearAllPoints()
    t:SetPoint("TOPLEFT", host, "TOPLEFT", x0, -y0)
    t:SetPoint("BOTTOMRIGHT", host, "BOTTOMRIGHT", -x1, y1)
end

-- A looping animation group on a region; `steps` is a list of { fromAlpha, toAlpha, seconds }.
local function AlphaLoop(region, steps)
    if not region.CreateAnimationGroup then return nil end
    local group = region:CreateAnimationGroup()
    group:SetLooping("REPEAT")
    for order, s in ipairs(steps) do
        local a = group:CreateAnimation("Alpha")
        a:SetFromAlpha(s[1])
        a:SetToAlpha(s[2])
        a:SetDuration(s[3])
        a:SetOrder(order)
    end
    group:Play()
    return group
end

-- A drifting particle: it rises (or falls) `dy` and drifts `dx` over `dur` seconds while its alpha comes up in the first
-- 15 % and goes out over the rest, then loops. `delay` spreads the pool out so nothing starts in step.
local function Drift(region, dx, dy, dur, delay)
    if not region.CreateAnimationGroup then return nil end
    local group = region:CreateAnimationGroup()
    group:SetLooping("REPEAT")
    local parts = { { 0.15, 0, 1 }, { 0.85, 1, 0 } }
    for order, p in ipairs(parts) do
        local move = group:CreateAnimation("Translation")
        move:SetOffset(dx * p[1], dy * p[1])
        move:SetDuration(dur * p[1])
        move:SetOrder(order)
        local fade = group:CreateAnimation("Alpha")
        fade:SetFromAlpha(p[2])
        fade:SetToAlpha(p[3])
        fade:SetDuration(dur * p[1])
        fade:SetOrder(order)
        if order == 1 and delay > 0 then
            move:SetStartDelay(delay)
            fade:SetStartDelay(delay)
        end
    end
    group:Play()
    return group
end

-- A pool of `def.count` particles over a span of `host` (x0..x1 at y, all in the host's own units). Each picks its sprite
-- cell, size, start, drift and time from a seeded generator. def: file, cells { { u0, u1, v0, v1, size } }, color {r,g,b},
-- count, x0, x1, y, rise {min, max}, drift, time {min, max}, dir (-1 up the screen, 1 down), seed.
local function Emit(host, def)
    local rng = Rng(def.seed)
    local pool = {}
    for i = 1, def.count do
        local t = Tex(host, def.layer or "OVERLAY", 6)
        t:SetTexture(def.file, "CLAMP", "CLAMP", "NEAREST")
        local cell = def.cells[1 + math.floor(rng() * #def.cells)]
        t:SetTexCoord(cell[1], cell[2], cell[3], cell[4])
        t:SetSize(cell[5], cell[5])
        t:SetBlendMode(def.blend or "ADD")
        Dye(t, def.color[1], def.color[2], def.color[3], 1)
        t:SetAlpha(0)
        local x = def.x0 + rng() * (def.x1 - def.x0)
        t:SetPoint("CENTER", host, "TOPLEFT", x, -def.y)
        local dur = def.time[1] + rng() * (def.time[2] - def.time[1])
        local rise = def.rise[1] + rng() * (def.rise[2] - def.rise[1])
        local drift = (rng() - 0.5) * def.drift
        local group = Drift(t, drift, -def.dir * rise, dur, rng() * dur)
        pool[i] = { tex = t, group = group, fx = rng() }
    end
    return pool
end

-- Moves a pool to a new span (the console re-seats): the same particles, new start points.
local function Respan(host, pool, def)
    local rng = Rng(def.seed + 977)
    for _, p in ipairs(pool) do
        p.tex:ClearAllPoints()
        p.tex:SetPoint("CENTER", host, "TOPLEFT", def.x0 + rng() * (def.x1 - def.x0), -def.y)
    end
end

-- The embers (Fire): 2 and 3 px cores with an orange glow, rising 50 to 70 px with a 26 px drift over 3.4 to 6.4 s.
local EMBER = {
    cells = { { 0, 0.5, 0, 1, 16 }, { 0.5, 1, 0, 1, 16 } },
    color = { 1, 1, 1 }, rise = { 50, 70 }, drift = 26, time = { 3.4, 6.4 }, dir = -1, blend = "ADD",
}
-- The snow (Ice): 1 px plus and 5 px star sprites falling 50 to 70 px with a 26 px drift over 3.4 to 6.4 s.
local SNOW = {
    cells = { { 0, 0.5, 0, 1, 8 }, { 0.5, 1, 0, 1, 8 } },
    color = { 1, 1, 1 }, rise = { 50, 70 }, drift = 26, time = { 3.4, 6.4 }, dir = 1, blend = "BLEND",
}

local function Copy(t, over)
    local out = {}
    for k, v in pairs(t) do out[k] = v end
    for k, v in pairs(over or {}) do out[k] = v end
    return out
end

-------------------------------------------------------------------------------
-- Plates (every skinned panel, the chat, the unit frame)
-------------------------------------------------------------------------------

-- The size class of a plate: how tall its cracks and heat are, how many particles it carries and how wide it is taken to be
-- for them (a frame that anchors itself reports no width yet when it is built). Fire's cracks are dimmed (`crackA`) and kept to a
-- short band on the plates that carry text; "plate" is the nameplate: a bar of about 25 units, so its heat and cracks are a few
-- units tall and it carries no embers (Ice reads the same numbers there as for a panel, as it always did).
local CLASS = {
    chat = { w = 510, heat = 72, heatA = 0.35, cracks = "m_cracks_s", crackH = 24, crackA = 0.4, embers = 14, snow = 12, icicle = "m_icicle_m", icicleH = 32 },
    unit = { w = 240, heat = 36, heatA = 0.6, cracks = "m_cracks_s", crackH = 32, crackA = 0.6, embers = 8, snow = 8, icicle = "m_icicle_s", icicleH = 16 },
    panel = { w = 300, heat = 48, heatA = 0.4, cracks = "m_cracks_s", crackH = 24, crackA = 0.45, embers = 6, snow = 6, icicle = "m_icicle_m", icicleH = 32 },
    plate = { w = 300, heat = 10, heatA = 0.7, cracks = "m_cracks_s", crackH = 12, crackA = 0.7, embers = 0, snow = 6, icicle = "m_icicle_m", icicleH = 32 },
}
M.CLASS = CLASS

-- Fire's numbers that are not per class: a plate shows its 16 px corner glints only from this size up (smaller plates, the
-- tooltip and the unit frames among them, read them as stray dots); the Console's cracks keep to its foot at this alpha; and the
-- colour the heat reaches at the foot of the Console (the corner cell the heat does not cover is tinted with it).
-- charA: the charred tile's strength on a plate (at full strength its blotches read as bubbles behind text, live 2026-11-29)
M.FIRE = { charA = 0.3, heatRow = { 1, 137 / 255, 42 / 255, 156 / 255 }, consoleCracks = "m_cracks_s", consoleCrackA = 0.55, heatFoot = { 1, 0.5, 0.15, 0.55 } }

local function CornerTexCoord(t, sx, sy)
    t:SetTexCoord(sx > 0 and 0 or 1, sx > 0 and 1 or 0, sy > 0 and 0 or 1, sy > 0 and 1 or 0)
end

-- The themes that wear Classic's frame, four rings one pixel wide round every plate and round the Console, each in its own corner,
-- metals and ground (tools/assets/generate_theme_materials.py bakes the rings):
--   side      how bright the lit ridge, the third ring and the inner lip run along a straight side, as shares of their tint (one
--             number, or one per channel): the values the baked corners' own sides carry
--   light     the ridge's tint (Classic: its line colour, half as bright again)
--   inset     how far in the ground's tile starts, clear of the corner
--   margin    the inner ring's slice margin, where its corner art is wider than M.FRAME_MARGIN
--   ink       the face of a text or close button;  key, press: a micro menu key's plate, at rest and held
M.FRAMED = {
    classic = { side = { 0.84, 1, 90 / 255 }, inset = 2, ink = { 0.43, 0.035, 0.02, 1 }, key = { 0.034, 0.034, 0.034 },
        press = { 0.43, 0.035, 0.02 } },
    keep = { side = { 0.85, 0.46, 0.2 }, light = { 0.700, 0.725, 0.770 }, inset = 2, margin = 12, ink = { 0.29, 0.18, 0.10, 1 },
        key = { 0.040, 0.040, 0.040 }, press = { 0.42, 0.07, 0.09 } },
    tome = { side = { { 0.16, 0.08, 0.10 }, { 0.15, 0.08, 0.13 }, 0.86 }, light = { 0.953, 0.843, 0.549 }, inset = 4, margin = 12,
        ink = { 0.35, 0.11, 0.10, 1 }, key = { 0.040, 0.040, 0.040 }, press = { 0.42, 0.13, 0.11 } },
}
function M.Framed()
    return M.FRAMED[Theme.materialsId or ""]
end

-- Whether the picked theme is one of the iron ones (Viking, Runestone, and the framed Classic, Keep and Tome): the plates with an inner frame line, which
-- anything that seats content inside a plate (the chat's title row, tab strip and prompt) has to clear.
function M.IsIron()
    local id = Theme.materialsId
    return id == "viking" or id == "runestone" or M.Framed() ~= nil
end

-- The lit ridge of a framed theme: its own tint, else the line colour half as bright again.
local function FrameLight()
    local own = not Theme.dye and M.Framed() and M.Framed().light
    if own then return own end
    local r, g, b = Rgb("COLOR_BORDER", { 1, 1, 1 })
    return { math.min(1, r * 1.5), math.min(1, g * 1.5), math.min(1, b * 1.5) }
end

-- A small decorative bloom (an LED's soft copy, a heal tip, a tick halo) the iron plates draw none of: muted under Viking and
-- Runestone, handed back untouched everywhere else (Theme.MuteGlow alone would also take Minimalist's and a Glow-off pick's, whose
-- blooms are not this pass's to change). A state mark (a dispel halo, a pet toggle's wash, a hover wash) is not routed here.
function M.MuteIronGlow(tex)
    if tex and M.IsIron() and Theme.MuteGlow then Theme.MuteGlow(tex) end
    return tex
end

-- Physical pixels from an iron plate's edge to the first free pixel inside its inner frame line: the stroke is 2 px, one pixel
-- is left clear and the line (m_frame2) is the pixel after that. A row, rule or strip seated this far in sits against the line
-- and never over it.
M.IRON_INSET_PX = 4

-- That inset in the UI units of `frame`. The baked pieces are nine-sliced and the engine draws their texels one physical pixel
-- each, whatever the UI scale, so the line is 3 pixels in at every scale and a seat measured in UI units would land on it
-- (below one pixel per unit) or leave a gap (above). 4 units at one pixel per unit.
function M.IronInset(frame)
    frame = frame or _G.UIParent
    local helpers = FS.FrameHelpers
    local ok, ppu = false, nil
    if helpers and helpers.PixelsPerUnit and frame then ok, ppu = pcall(helpers.PixelsPerUnit, frame) end
    if not ok or type(ppu) ~= "number" or ppu ~= ppu or ppu <= 0 then ppu = 1 end
    return M.IRON_INSET_PX / ppu
end

-- The nine-slice margins (texels) of the two plate pieces below (tools/assets/generate_theme_materials.py, FRAME_MARGIN and
-- CORNER_MARGIN). The stair of the inner line ends in column 9 and row 9, so the frame's corner cell must be 10 or its last
-- step sits in the stretched band and smears along the whole edge; the corner piece also keeps a short run of each side.
M.FRAME_MARGIN = 10
M.CORNER_MARGIN = 12

-- The outer stroke of a wide theme's plate (slice_cut2_border_c6.tga in the theme's folder: Viking, Runestone, Ice, and Fire's two
-- cut corners) is nine-sliced by Theme.AddPanelChrome at Theme.SLICE_MARGIN (6), but its stair ends in column 6, the first column of
-- the stretched band, which the engine smeared into a soft three pixel bar along each side from every corner. One more texel
-- keeps the whole stair in the corner cell (Theme.WideCorners, Theme.RingMargin).
M.BORDER_MARGIN = 7
-- `chamfer` (optional) is the step of a smaller stroke (M.PlateChamfer): its stair ends one column past its step, so the margin
-- is that one plus one. Nothing happens in a theme whose art stays inside its chamfer (Synthwave, Shades, Minimalist).
function M.SeatBorder(border, chamfer)
    if Theme.WideCorners and Theme.WideCorners() and border and Theme.ApplyNineSlice then
        Theme.ApplyNineSlice(border, chamfer and (chamfer + 1) or M.BORDER_MARGIN)
    end
end

-- The iron plate's fill and stroke for a frame that draws them itself (a unit frame, a party row box) instead of through
-- Theme.AddPanelChrome: one nine-sliced fill and one nine-sliced stroke at the plate's own stair, in the iron line colour, full
-- strength (the host's own alpha, or the Background opacity tag, is the only dimming). They answer nil off the iron themes, so a
-- caller keeps its own drawing there. `surface` is the Backgrounds part the fill belongs to (Core/Backgrounds.lua).
-- `small` (optional, true or a step) asks for the small plate the nameplates wear (M.PLATE_CHAMFER, a 2 pixel step, the baked
-- slice_cut2_fill_c2 / slice_cut2_border_c2 pair): the 6 pixel stair is wider than a raid cell's bars and a pet slot's whole
-- corner. The small plate has no frame line or corner pieces (Plate kind "plate" draws none), only the fill and the stroke.
local function SmallStep(small)
    if small == true then return M.PLATE_CHAMFER end
    return small
end

function M.IronFill(panel, color, surface, small)
    if not M.IsIron() or not panel or not Theme.AddSliceTexture then return nil end
    local step = SmallStep(small)
    local path = step and (MEDIA .. "slice_cut2_fill_c" .. step .. ".tga") or Theme.SLICE_FILL_TEXTURE
    local t = Theme.AddSliceTexture(panel, path, { color[1], color[2], color[3], color[4] or 1 }, "BACKGROUND", -2)
    if step then Theme.ApplyNineSlice(t, step) end
    if surface and Theme.BgTag then Theme.BgTag(surface, t) end
    return t
end

function M.IronStroke(panel, color, layer, small)
    if not M.IsIron() or not panel or not Theme.AddSliceTexture then return nil end
    local step = SmallStep(small)
    local path = step and (MEDIA .. "slice_cut2_border_c" .. step .. ".tga") or Theme.SLICE_BORDER_TEXTURE
    local t = Theme.AddSliceTexture(panel, path, { color[1], color[2], color[3], color[4] or 1 }, layer or "BORDER", 0)
    if step then Theme.ApplyNineSlice(t, step) end
    M.SeatBorder(t, step)
    return t
end

-- A skinned edge in the shape Theme.SkinButton hands back (frame.fsSkin.border.ring and frame.fsSkin.glow), for a caller that
-- retints a ring by state (the party row's target, dispel and low health edges, a raid cell's, an aggro ring): the iron stroke is
-- the ring, and the glow is an empty hidden region, because the iron plates have none. nil off the iron themes.
function M.IronEdge(frame, color, small)
    local ring = M.IronStroke(frame, color, nil, small)
    if not ring then return nil end
    local glow = frame:CreateTexture(nil, "BACKGROUND")
    glow:SetColorTexture(0, 0, 0, 0)
    glow:SetAllPoints(frame)
    glow:Hide()
    frame.fsSkin = { border = { ring = ring }, glow = glow }
    return frame.fsSkin
end

-- The plate face of an item slot under the iron themes: the small plate's step (M.PLATE_CHAMFER) instead of the 6 pixel stair, so a
-- 37 pixel gear slot is a crisp square with one step at each corner. Draws the face (slice_cut2_button_c2, nine-sliced at the step),
-- lists the slot for Core/ItemSlotSkins.lua so its quality ring wears the same step, and answers the step for the caller's own
-- ring (Theme.SkinCutButton chamfer). nil off the iron themes, and the caller draws the slot it always drew.
function M.IronSlot(button)
    if not M.IsIron() or not button or not Theme.AddSliceTexture then return nil end
    local step = M.PLATE_CHAMFER
    local slots = FS.ItemSlotSkins
    if slots and slots.steps then slots.steps[button] = step end
    local t = Theme.AddSliceTexture(button, MEDIA .. "slice_cut2_button_c" .. step .. ".tga", { 1, 1, 1, 1 }, "BACKGROUND", -8)
    Theme.ApplyNineSlice(t, step)
    return step
end

-- A well: the dark inset a scene or a model is seated in (the character window's model backdrop). Under the iron themes it is the
-- plate itself, the fill and the stroke in the iron line colour with the frame line and the stepped corners over them; the scene
-- inside stays IRON_WELL_INSET_PX clear of the line and the 6 pixel stair (8 + 8 is past the stair's 13). nil elsewhere.
M.IRON_WELL_INSET_PX = 8
function M.IronWell(frame, ink, alpha)
    if not M.IsIron() or not frame then return nil end
    local fill = M.IronFill(frame, { ink[1], ink[2], ink[3], alpha or 1 }, "panels")
    local stroke = M.IronStroke(frame, Theme.COLOR_BORDER)
    M.Plate(frame, nil, "panels")
    return { fill = fill, stroke = stroke }
end

-- `pad` (UI units, a content row's own side or top padding) raised to clear the plate's inner frame line: the larger of it and `px`
-- physical pixels (default the iron inset, 4) in the UI units of `frame`. A row whose corner lies inside the 6 pixel stair (within
-- 9 pixels of two edges) asks for more than the line's 4, as the stair's diagonal is 12 pixels from the corner along each side.
-- Off the iron themes it is `pad` untouched.
function M.IronPad(frame, pad, px)
    if not M.IsIron() then return pad end
    local inset = M.IronInset(frame) * ((px or M.IRON_INSET_PX) / M.IRON_INSET_PX)
    if inset > pad then return inset end
    return pad
end

-- The step of the stair on a plate too small for the iron one: a nameplate is 18 to 24 pixels tall, its fill is a plain rectangle
-- one pixel inside the stroke, and the client cannot clip a bar to a stair, so under the 6 pixel stair every corner would leave a
-- patch of fill (or of the opaque track colour that hides it) outside the stroke. A one pixel step is the biggest the bar's
-- inset still clears: the fill's corner pixel lands on the stroke. Ice steps all four corners in a stair too (6 pixels), so its
-- nameplates wear the same one pixel step. Nothing (the default stair) for any other theme.
M.PLATE_CHAMFER = 2
function M.PlateChamfer()
    -- Fire too: its blade corners left the cut erase as black wedges at a nameplate's ends (live 2026-11-29)
    if M.IsIron() or Theme.materialsId == "ice" or Theme.materialsId == "fire" then return M.PLATE_CHAMFER end
    return nil
end

-- The key plate of the iron themes. An action, stance, seal, shapeshift or totem button is a 36 pixel square, too small for the 6
-- pixel stair, so it wears the small plate (M.PLATE_CHAMFER: the face, the stroke and the washes baked at the 2 pixel step) and the
-- decorated corner pieces of the big plates: the plate line's one step stair 3 pixels in and the short run of each side
-- (m_key_corner, and its lit edge m_key_corner_hi), nine-sliced over the key at M.KEY_CORNER_MARGIN so the engine places them with
-- the stroke at any scale. The line itself is not drawn (it would cross the icon); the four corners stand over the icon's own
-- corners and finish the stroke. `face` is the module's own plate texture, re-pointed to the small step. Returns the step, and
-- nil off the iron themes, where the caller keeps the chrome it always drew and calls nothing else here.
M.KEY_CORNER_MARGIN = 8
function M.IronKey(button, face)
    if not M.IsIron() or not button or not button.CreateTexture or not Theme.ApplyNineSlice then return nil end
    local step = M.PLATE_CHAMFER
    local tex = Theme.Tex or function(path) return path end
    if face then
        face:SetTexture(tex(MEDIA .. "slice_cut2_button_c" .. step .. ".tga"))
        Theme.ApplyNineSlice(face, step)
    end
    if not button.fsKeyCorners then
        local function Corners(name, token, sub)
            local path = File(name)
            if not path then return nil end
            local t = Tex(button, "OVERLAY", sub)
            t:SetTexture(path, "CLAMP", "CLAMP", "NEAREST")
            Theme.ApplyNineSlice(t, M.KEY_CORNER_MARGIN)
            Anchor2(t, button, 0, 0, 0, 0)
            local r, g, b = Rgb(token, { 1, 1, 1 })
            t:SetVertexColor(r, g, b, 1)
            return t
        end
        button.fsKeyCorners = { Corners("m_key_corner", "COLOR_BORDER", 2), Corners("m_key_corner_hi", "COLOR_MENU_TEXT", 3) }
    end
    return step
end

-- A wash or pressed look a key tints (the cut fill shape, nine-sliced), at the key's small step: the step, or nil off the iron
-- themes with the region untouched.
function M.KeyShape(region)
    if not M.IsIron() or not region or not Theme.ApplyNineSlice then return nil end
    local step = M.PLATE_CHAMFER
    local tex = Theme.Tex or function(path) return path end
    region:SetTexture(tex(MEDIA .. "slice_cut2_fill_c" .. step .. ".tga"))
    Theme.ApplyNineSlice(region, step)
    return step
end

-- The plate of a small part (a tag, a tile or a tab on the Gunsight: 15 to 36 image px across), in one call each for its two halves.
-- A theme that steps all four corners in a stair (Viking, Runestone, Ice) wears the small plate: the 6 pixel stair is wider than a
-- 19 pixel tag's whole corner and drew a black octagon. The iron themes draw it as every other iron small plate (M.IronFill /
-- M.IronStroke, the heavy border); Ice draws its own baked fill and thin outline at the same 2 pixel step. Every other theme gets
-- the two corner cut set it always drew, so Synthwave is untouched. `color` tints the piece (a tone colour keeps its alpha),
-- `sublevel` is the cut fill's (0 unless given).
local function IceSmall()
    return Theme.materialsId == "ice" and Theme.AddSliceTexture and Theme.ApplyNineSlice
end

function M.SmallFill(frame, color, sublevel)
    if M.IsIron() then
        local t = M.IronFill(frame, color, nil, true)
        if t then return t end
    end
    if IceSmall() then
        local t = Theme.AddSliceTexture(frame, MEDIA .. "slice_cut2_fill_c" .. M.PLATE_CHAMFER .. ".tga", color, "BACKGROUND", sublevel or 0)
        Theme.ApplyNineSlice(t, M.PLATE_CHAMFER)
        return t
    end
    return Theme.AddCut2Texture(frame, Theme.SLICE_CUT2_FILL_TEXTURE, color, "BACKGROUND", sublevel or 0)
end

function M.SmallOutline(frame, color, layer)
    if M.IsIron() then
        local t = M.IronStroke(frame, color, layer or "BORDER", true)
        if t then return t end
    end
    if IceSmall() then
        local t = Theme.AddSliceTexture(frame, MEDIA .. "slice_cut2_outline_c" .. M.PLATE_CHAMFER .. ".tga", color, layer or "BORDER")
        Theme.ApplyNineSlice(t, Theme.RingMargin(M.PLATE_CHAMFER))
        return t
    end
    return Theme.AddCut2Texture(frame, Theme.SLICE_CUT2_OUTLINE_TEXTURE, color, layer or "BORDER")
end

local function IronPlate(frame, kind, part)
    local line = { Rgb("COLOR_BORDER", { 1, 1, 1 }) }
    local hi = { Rgb("COLOR_MENU_TEXT", { 1, 1, 1 }) }
    local edge = { Rgb("COLOR_BAR_BORDER", { 1, 1, 1 }) }
    local framed = M.Framed()
    if framed then hi = FrameLight() end
    local speckle = File("m_speckle")
    if speckle then
        local t = Fill(part, Tex(frame, "BACKGROUND", 0))
        Tile(t, speckle, true, true)
        local inset = framed and framed.inset or 1   -- (a square tile's corner clears a cut one from 2 pixels in)
        Anchor2(t, frame, inset, inset, inset, inset)
    end
    -- A nameplate (Theme.AddPanelChrome, chamfer) is a bar a pixel inside its stroke: the frame line and its corners would sit under
    -- the bars, and show only as bright blocks through the one pixel gap between the health bar and the power strip.
    if kind == "plate" then return end
    -- One nine-sliced piece over the whole plate: the corners keep their texels, the middle stretches.
    local function Sliced(name, sub, margin, color, alpha)
        local path = File(name)
        if not path then return end
        local t = Tex(frame, "ARTWORK", sub)
        t:SetTexture(path, "CLAMP", "CLAMP", "NEAREST")
        if Theme.ApplyNineSlice then Theme.ApplyNineSlice(t, margin) end
        Anchor2(t, frame, 0, 0, 0, 0)
        t:SetVertexColor(color[1], color[2], color[3], alpha)
    end
    Sliced("m_frame2", 2, framed and framed.margin or M.FRAME_MARGIN, edge, 0.9)
    -- The corners: the frame line's own corner texels in the bracket colour, and the lit edge of each in the accent. Nine-sliced
    -- at the plate's own rect like the line itself, so the engine places both the same way and a corner is the frame's own
    -- pixels at any size and UI scale (a fixed sprite laid at the corner stood a stair off the line wherever a unit is not a pixel).
    Sliced("m_corner", 3, M.CORNER_MARGIN, line, 1)
    Sliced("m_corner_hi", 4, M.CORNER_MARGIN, hi, 1)
end

-- A frame's width or height in its own units, nil when the client has none to give yet (a frame sized after its chrome is built
-- reports 0), when it is secret or when the call throws.
local function Extent(frame, method)
    local fn = frame[method]
    if type(fn) ~= "function" then return nil end
    local ok, v = pcall(fn, frame)
    if not ok or type(v) ~= "number" then return nil end
    if FS.IsSecret and FS.IsSecret(v) then return nil end
    if v ~= v or v <= 0 then return nil end
    return v
end

-- Runs `fn` after every size the frame takes (a post-hook, so nothing of the frame's own is replaced). Through
-- FS.ControlKit.HookScript (loaded later, looked up at call time): inside the world map a size script hook taints the map.
local function OnSize(frame, fn)
    local kit = FS.ControlKit
    if kit and kit.HookScript then kit.HookScript(frame, "OnSizeChanged", fn) return true end
    if type(frame.HookScript) == "function" then return (pcall(frame.HookScript, frame, "OnSizeChanged", fn)) end
    return false
end

local function FirePlate(frame, kind, part)
    local class = CLASS[kind] or CLASS.panel
    local c = Theme.SLICE_MARGIN or 6
    local char = File("m_char")
    -- The char is three pieces that leave out the two cut corners (top right, bottom left): one tile over the whole plate spilled
    -- a dark wedge past the stroke's diagonal (live 2026-11-29). Each piece's texcoords are its rect in the frame over the
    -- texture's 128 units (set in Fit), so the three read as one tiling at the native size, with no seam.
    local charPieces = {}
    if char then
        local function CharPiece(rel1, x1, y1, rel2, x2, y2, rect)
            local t = Fill(part, Tex(frame, "BACKGROUND", 0))
            t:SetTexture(char, "REPEAT", "REPEAT")
            Dye(t, 1, 1, 1, M.FIRE.charA)
            t:SetPoint("TOPLEFT", frame, rel1, x1, y1)
            t:SetPoint("BOTTOMRIGHT", frame, rel2, x2, y2)
            charPieces[#charPieces + 1] = { t = t, rect = rect }
        end
        -- rect(w, h) = left, top, right, bottom in frame units from the top left
        CharPiece("TOPLEFT", 1, -c, "BOTTOMRIGHT", -1, c, function(w, h) return 1, c, w - 1, h - c end)
        CharPiece("TOPLEFT", 1, -1, "TOPRIGHT", -c, -c, function(w) return 1, 1, w - c, c end)
        CharPiece("BOTTOMLEFT", c, c, "BOTTOMRIGHT", -1, 1, function(w, h) return c, h - c, w - 1, h - 1 end)
    end
    local heat, cracks, heatFoot
    local heatFile = File("m_heat")
    if heatFile then
        heat = Fill(part, Tex(frame, "BACKGROUND", 1))
        heat:SetTexture(heatFile)
        Dye(heat, 1, 1, 1, class.heatA or 1)
        -- edge to edge inside the stroke (inset c at the sides left dark bands down every panel, live 2026-11-29); it starts c
        -- above the foot so it stays out of the cut bottom left corner, and heatFoot carries the bottom c under the straight run
        heat:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", 1, c)
        heat:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -1, c)
        heatFoot = Fill(part, Tex(frame, "BACKGROUND", 1))
        heatFoot:SetTexture(heatFile)
        Dye(heatFoot, 1, 1, 1, class.heatA or 1)
        heatFoot:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", c, 1)
        heatFoot:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -1, 1)
        heatFoot:SetHeight(c - 1)
        heatFoot:SetTexCoord(0, 1, 1 - 1 / 64, 1)   -- the hottest row of the wash, the one its foot ends on
        -- The cut bottom left corner: the plate fill's own corner texels (columns 1 to 5, rows 26 to 30 of the 32 texel shape,
        -- inside its one texel stroke) in the colour of that hottest row, so the wash runs into the chamfer instead of leaving a
        -- dark square there (live 2026-11-29).
        local shape = Theme.SLICE_CUT2_FILL_TEXTURE and (Theme.Tex and Theme.Tex(Theme.SLICE_CUT2_FILL_TEXTURE) or Theme.SLICE_CUT2_FILL_TEXTURE)
        if shape then
            local hf = M.Dyed(M.FIRE.heatRow)
            local t = Fill(part, Tex(frame, "BACKGROUND", 1))
            t:SetTexture(shape, "CLAMP", "CLAMP", "NEAREST")
            t:SetTexCoord(1 / 32, (c) / 32, 1 - c / 32, 31 / 32)
            t:SetVertexColor(hf[1], hf[2], hf[3], hf[4] * (class.heatA or 1))
            t:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", 1, 1)
            t:SetSize(c - 1, c - 1)
        end
    end
    local cracksFile = File(class.cracks)
    if cracksFile then
        cracks = Fill(part, Tex(frame, "BACKGROUND", 2))
        Tile(cracks, cracksFile, true, false)
        -- dimmed with the vertex alpha (the Background opacity tag owns the texture's own alpha)
        Dye(cracks, 1, 1, 1, class.crackA or 1)
        cracks:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", c, 1)
        cracks:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -c, 1)
    end
    -- No corner glints on a plate: live they read as stray dots at the corners (2026-11-29). The Console keeps its own.
    -- The foot pieces never rise past the frame under them (its height less a unit of stroke at each end): seated now and again
    -- at every size the frame takes.
    local function Fit()
        local h = Extent(frame, "GetHeight")
        local room = h and math.max(1, h - 2)
        if heat then heat:SetHeight(math.max(1, (room and math.min(class.heat, room) or class.heat) - c + 1)) end
        if cracks then cracks:SetHeight(room and math.min(class.crackH, room) or class.crackH) end
        local w = Extent(frame, "GetWidth")
        if h and w then
            for _, piece in ipairs(charPieces) do
                local l, t, r, b = piece.rect(w, h)
                piece.t:SetTexCoord(l / 128, r / 128, t / 128, b / 128)
            end
        end
    end
    Fit()
    OnSize(frame, Fit)
    local pool
    if class.embers > 0 and On("ember") and File("m_ember") then
        pool = Emit(frame, Copy(EMBER, { file = File("m_ember"), count = class.embers, x0 = 8, x1 = class.w - 8, y = 2,
            seed = 11 + class.w, color = { 1, 1, 1 } }))
    end
    return pool
end

-- How big the Ice plates keep their materials. The icicles hang outside the plate's foot, so on a small frame they would be as
-- long as the frame is tall: none under ICICLE_MIN units of height, the small sprite (16) under ICICLE_FULL, the class's own
-- (32 for the chat and a panel) from there, which is never more than 45 percent of the plate. The frost band (MIST units, tiled
-- from 2 units above the foot) is cut to the plate. The snow starts 4 units under the top and falls 50 to 70 units (a fall is
-- cut to the plate, and a plate that cannot hold a fall of the length it was built for hides its snow), so it needs SNOW_MIN_H
-- of height and SNOW_MIN_W of width. A nameplate (kind "plate", 18 to 31 units tall and crowded with its neighbours) wears
-- neither icicles nor snow. A frame that cannot say its size yet (the client answers 0 while it anchors itself) gets the class's
-- own icicles and its snow when it is resized (OnSizeChanged); where the frame cannot be hooked the snow is built at the class's
-- own measures.
M.ICE = { ICICLE_MIN = 36, ICICLE_FULL = 72, SNOW_MIN_H = 40, SNOW_MIN_W = 48, MIST = 16 }

-- The plain width or height of a frame: nil while it is unknown (0, a secret value, a client without the call).
local function PlainSize(frame, method)
    local call = frame[method]
    if type(call) ~= "function" then return nil end
    local ok, v = pcall(call, frame)
    if not ok or type(v) ~= "number" or (FS.IsSecret and FS.IsSecret(v)) then return nil end
    if v ~= v or v <= 0 then return nil end
    return v
end

local function IcePlate(frame, kind, part)
    local class = CLASS[kind] or CLASS.panel
    local ice = M.ICE
    local nameplate = kind == "plate"
    local rail = File("m_rail")
    if rail then
        local cr, cg, cb = Rgb("COLOR_BORDER", { 1, 1, 1 })
        local bottom = Tex(frame, "ARTWORK", 2)
        Tile(bottom, rail, true, false, "NEAREST")
        bottom:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", 6, 3)
        bottom:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -6, 3)
        bottom:SetHeight(1)
        Dye(bottom, cr, cg, cb, 1)
        -- (no head rail on the chat: a dotted rail 40 down ran on from the tab strip to the right edge and read as a stray line,
        -- live 2026-11-29)
    end
    local mist
    if File("m_mist") then
        mist = Fill(part, Tex(frame, "BACKGROUND", 1))
        Tile(mist, File("m_mist"), true, false, "NEAREST")
        Dye(mist)
        mist:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", 3, 2)
        mist:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -3, 2)
        mist:SetHeight(ice.MIST)
    end
    local icicle
    if not nameplate and File(class.icicle) then
        icicle = Tex(frame, "ARTWORK", 1)
        Dye(icicle)
        icicle:SetPoint("TOPLEFT", frame, "BOTTOMLEFT", 4, 1)
        icicle:SetPoint("TOPRIGHT", frame, "BOTTOMRIGHT", -4, 1)
    end
    if kind == "chat" then
        local c = Tex(frame, "ARTWORK", 4)
        c:SetTexture(FROST_CLUSTER, "CLAMP", "CLAMP", "NEAREST")
        c:SetTexCoord(0, 0.5, 0, 0.5)
        Dye(c)
        c:SetSize(32, 32)
        c:SetPoint("BOTTOMRIGHT", frame, "TOPRIGHT", -34, -10)
    end

    -- the snow is one pool, built the first time the plate has room for it
    local snow = not nameplate and On("snow") and File("m_snow") and true or false
    local pool, poolDef, poolNeed, poolOn, icicleFile, hooked, mistGone, icicleGone
    local function SnowOn(on)
        if poolOn == on then return end
        poolOn = on
        for _, p in ipairs(pool) do
            p.tex:SetShown(on)
            if p.group then
                if on then p.group:Play() else p.group:Stop() end
            end
        end
    end

    -- Seats the materials that depend on the plate's size: when the plate is built and whenever it is resized.
    local function Fit()
        local h, w = PlainSize(frame, "GetHeight"), PlainSize(frame, "GetWidth")
        if mist then
            local tall = h and (math.floor(h) - 4) or ice.MIST
            if tall > ice.MIST then tall = ice.MIST end
            if tall >= 2 then
                mist:SetHeight(tall)
                if mistGone then mistGone = false mist:Show() end
            elseif not mistGone then
                mistGone = true
                mist:Hide()
            end
        end
        if icicle then
            local file, tall
            if not h or h >= ice.ICICLE_FULL then
                file, tall = File(class.icicle), class.icicleH
            elseif h >= ice.ICICLE_MIN then
                file, tall = File("m_icicle_s"), math.min(16, class.icicleH)
            end
            if file then
                if file ~= icicleFile then
                    Tile(icicle, file, true, false, "NEAREST")
                    icicleFile = file
                end
                icicle:SetHeight(tall)
                if icicleGone then icicleGone = false icicle:Show() end
            elseif not icicleGone then
                icicleGone = true
                icicle:Hide()
            end
        end
        if not snow then return end
        local room = not (h and h < ice.SNOW_MIN_H) and not (w and w < ice.SNOW_MIN_W)
        if room and not pool and not h and hooked then room = false end   -- the first resize builds it, at the real height
        if room and pool and h and h < poolNeed then room = false end
        local span = math.min(class.w, w or class.w) - 8
        if room and not pool then
            local def = Copy(SNOW, { file = File("m_snow"), count = class.snow, x0 = 8, x1 = span, y = 4, seed = 23 + class.w,
                color = { 0.78, 0.98, 1 } })
            if h then def.rise = { math.min(SNOW.rise[1], h - 2), math.min(SNOW.rise[2], h - 2) } end   -- ends at most 2 under the foot
            pool, poolDef, poolNeed, poolOn = Emit(frame, def), def, def.rise[2] + 2, true
        elseif room and span ~= poolDef.x1 then
            poolDef.x1 = span
            Respan(frame, pool, poolDef)
        end
        if pool then SnowOn(room) end
    end
    local function Safe()
        local ok, err = pcall(Fit)
        if not ok and FS.LogDegradeOnce then
            FS.LogDegradeOnce("thememat_ice_fit", "|cffff4488Forever STUwave|r: theme materials: " .. tostring(err))
        end
    end
    hooked = OnSize(frame, Safe)
    Fit()
    return pool
end

local PLATES = { fire = FirePlate, ice = IcePlate, viking = IronPlate, runestone = IronPlate, classic = IronPlate,
    keep = IronPlate, tome = IronPlate }

-- Draws the picked theme's materials on a plate (a frame with the panel chrome on it). kind: "chat", "unit" or "panel".
-- `part` is the Backgrounds part the plate's fill belongs to (false: its fill ignores the setting, so do the pieces of it); nil
-- takes the plate's kind. Built once per frame; Synthwave, Shades and Minimalist have none.
local KIND_PART = { chat = "chat", unit = "unit" }
function M.Plate(frame, kind, part)
    local build = PLATES[Theme.materialsId or ""]
    if not build or not frame or frame.fsMaterials or not frame.CreateTexture then return end
    frame.fsMaterials = true
    if part == nil then part = KIND_PART[kind] or "panels" end
    local ok, err = pcall(build, frame, kind or "panel", part)
    if not ok and FS.LogDegradeOnce then
        FS.LogDegradeOnce("thememat_plate", "|cffff4488Forever STUwave|r: theme materials: " .. tostring(err))
    end
end

-------------------------------------------------------------------------------
-- The Console
-------------------------------------------------------------------------------

-- The per console state: its pieces by name (made once, laid out again at every seating).
local state = { pieces = {}, pools = {}, groups = {} }
M.state = state

-- The Console's pieces that are its fill (they follow the Console part of the Background opacity setting).
local FILL_PIECES = { char = true, charTab = true, heat = true, heatSide = true, cracks = true, mist = true, speckleBody = true,
    speckleTab = true, cornerTL = true, cornerTR = true, cornerBL = true, cornerBR = true, sideTL = true, sideTR = true, sideBL = true,
    sideBR = true, underTL = true, underTR = true, underBL = true, underBR = true, fillTRs = true, fillTRc = true, fillBLs = true, fillBLc = true, speckleTRs = true }

local function Piece(art, key, layer, sub)
    local p = state.pieces[key]
    if not p then
        p = Tex(art, layer, sub)
        state.pieces[key] = p
        if FILL_PIECES[key] then Fill("console", p) end
    end
    return p
end

-- Seats a piece at x, y (design px under `art`, y down) and shows it.
local function PutOn(art, t, x, y, w, h)
    t:ClearAllPoints()
    t:SetPoint("TOPLEFT", art, "TOPLEFT", x, -y)
    t:SetSize(w, h)
    t:Show()
end

-- The rune colours: the body (with its alpha) and the glow hue.
local RUNES = {
    viking = { body = { 0.847, 0.698, 0.353, 0.56 }, glow = { 1, 0.812, 0.353 } },
    runestone = { body = { 0.824, 0.227, 0.259, 1 }, glow = { 1, 0.290, 0.322 } },
    -- Classic carves no runes: only its lit accent, the gold of its text
    classic = { glow = { 1, 0.820, 0 } },
    keep = { glow = { 1, 0.780, 0.360 } },
    tome = { glow = { 1, 0.870, 0.560 } },
}
-- A theme's own recipes for the control inks (Core/ControlKit.lua INKS): a framed theme's selected face is its red (the
-- game's buttons, crimson cloth, red leather).
M.INKS = {
    classic = { COLOR_CTRL_SEL = { "COLOR_BAR_TRACK", "COLOR_TARGET", 0.62 } },
    keep = { COLOR_CTRL_SEL = { "COLOR_BAR_TRACK", "COLOR_TARGET", 0.66 } },
    tome = { COLOR_CTRL_SEL = { "COLOR_BAR_TRACK", "COLOR_TARGET", 0.66 } },
}
M.RUNES = RUNES
-- The rune colours to draw with: the frames' own, or theirs in the highlight of the colours worn. nil off the iron themes.
function M.Rune()
    local own, dye = RUNES[Theme.materialsId or ""], Theme.runeDye
    if not own or not dye then return own end
    if M.dyedFrom ~= dye then
        local a = own.body and own.body[4] or 1
        M.dyedFrom, M.dyedRune = dye, { glow = dye, body = { dye[1] * 0.85, dye[2] * 0.85, dye[3] * 0.85, a } }
    end
    return M.dyedRune
end
M.RUNE_X = 10      -- design px from the diagonal's top end to the first rune
M.RUNE_END = 24    -- design px from the right edge to the last rune
M.BAND_ROWS = { hairline = 15, strip = 1 }

-- Where the rune band's pieces sit, from the layout alone (the harness checks them against the key lane and the borders).
function M.RuneBand(L)
    local band = L.band or 0
    if band <= 0 or not L.hasTab then return nil end
    local top = L.th + band
    local x0 = L.tx + top + M.RUNE_X
    local x1 = L.w - M.RUNE_END
    local count = math.floor((x1 - x0 - 6) / 14) + 1
    if count < 1 then return nil end
    local width = 2 + (count - 1) * 14 + 8
    return {
        x0 = x0, x1 = x0 + (count - 1) * 14 + 6, count = count, stripX = x0 - 2, stripW = width,
        stripY = -top + M.BAND_ROWS.strip, glyphTop = -top + M.BAND_ROWS.strip + 4, glyphBottom = -top + M.BAND_ROWS.strip + 12,
        hairY = -top + M.BAND_ROWS.hairline, hairX0 = L.tx + top + 6, hairX1 = L.w - 8,
    }
end

local function ShowBand(art, L, tintBody, tintGlow, glowOn)
    local rb = M.RuneBand(L)
    if not rb then return end
    local cut = Piece(art, "runesCut", "ARTWORK", 1)
    cut:SetTexture(File("m_runes_cut"), "CLAMP", "CLAMP", "NEAREST")
    cut:SetTexCoord(0, rb.stripW / 512, 0, 1)
    cut:SetVertexColor(1, 1, 1, 1)
    PutOn(art, cut, rb.stripX, rb.stripY, rb.stripW, 16)
    local body = Piece(art, "runes", "ARTWORK", 2)
    body:SetTexture(File("m_runes"), "CLAMP", "CLAMP", "NEAREST")
    body:SetTexCoord(0, rb.stripW / 512, 0, 1)
    body:SetVertexColor(tintBody[1], tintBody[2], tintBody[3], tintBody[4])
    PutOn(art, body, rb.stripX, rb.stripY, rb.stripW, 16)
    -- the hairline under the runes
    local hair = Piece(art, "hair", "ARTWORK", 1)
    local er, eg, eb = Rgb("COLOR_BAR_BORDER", { 1, 1, 1 })
    hair:SetColorTexture(er, eg, eb, 0.9)
    PutOn(art, hair, rb.hairX0, rb.hairY, rb.hairX1 - rb.hairX0, 1)
    -- the soft glow, three phases of every third rune
    local names = { "m_runes_glow_a", "m_runes_glow_b", "m_runes_glow_c" }
    -- a cycle of 3.4 s: up .25 -> 1 over 1.7 s, down again; each phase starts a third of a cycle later
    local PHASES = {
        { { 0.25, 1, 1.7 }, { 1, 0.25, 1.7 } },
        { { 0.75, 1, 0.57 }, { 1, 0.25, 1.7 }, { 0.25, 0.75, 1.13 } },
        { { 0.75, 0.25, 1.13 }, { 0.25, 1, 1.7 }, { 1, 0.75, 0.57 } },
    }
    for i, name in ipairs(names) do
        local key = "glow" .. i
        local g = state.pieces[key]
        if not glowOn then
            if g then g:Hide() end
        else
            g = Piece(art, key, "ARTWORK", 3)
            g:SetTexture(File(name), "CLAMP", "CLAMP", "NEAREST")
            g:SetBlendMode("ADD")
            g:SetTexCoord(0, rb.stripW / 512, 0, 1)
            g:SetVertexColor(tintGlow[1], tintGlow[2], tintGlow[3], 1)
            PutOn(art, g, rb.stripX, rb.stripY, rb.stripW, 16)
            if not state.groups[key] then state.groups[key] = AlphaLoop(g, PHASES[i]) end
        end
    end
end

-- The 45 degree rail of the tab (the baked foot carries its own halo, which a theme with no glow or a taller tab cannot use).
local function SeatRail(art, parts, L, top)
    local diag = File("m_diag")
    if not diag then return false end
    if parts.foot then parts.foot:Hide() end
    local rail = Piece(art, "rail", "BORDER", 1)
    rail:SetTexture(diag, "CLAMP", "CLAMP", "NEAREST")
    local r, g, b = Rgb("COLOR_BORDER", { 1, 1, 1 })
    rail:SetVertexColor(r, g, b, (FS.Console and FS.Console.OUTLINE_ALPHA) or 0.72)
    rail:SetTexCoord(0, top / 64, 1 - top / 64, 1)
    PutOn(art, rail, L.tx, -top, top, top)
    if parts.lineTabTop then
        parts.lineTabTop:ClearAllPoints()
        parts.lineTabTop:SetPoint("TOPLEFT", art, "TOPLEFT", L.tx + top, top)   -- (the tab's top edge is ABOVE the chassis: the offset is up)
        parts.lineTabTop:SetSize((L.w - 1) - (L.tx + top), 1)
        parts.lineTabTop:Show()
    end
    return true
end

-- A 1 px line or a 45 degree piece of the Viking inner frame, in the edge colour.
local function InnerLine(art, key, x, y, w, h, diag)
    local t = Piece(art, key, "ARTWORK", 0)
    local er, eg, eb = Rgb("COLOR_BAR_BORDER", { 1, 1, 1 })
    if diag then
        t:SetTexture(diag, "CLAMP", "CLAMP", "NEAREST")
        t:SetTexCoord(0, w / 64, 1 - h / 64, 1)
        t:SetVertexColor(er, eg, eb, 0.9)
    else
        t:SetColorTexture(er, eg, eb, 0.9)
    end
    PutOn(art, t, x, y, w, h)
end

local function IronConsole(art, parts, L, top, id)
    local W, H, cut, tx = L.w, L.h, L.cut, L.tx
    local lr, lg, lb = Rgb("COLOR_BORDER", { 1, 1, 1 })
    local ar, ag, ab = Rgb("COLOR_MENU_TEXT", { 1, 1, 1 })
    local diag = File("m_diag")
    -- no rivets: the screws give way to the corner brackets
    for _, s in ipairs(parts.screws or {}) do
        s.disc:Hide()
        s.slash:Hide()
    end
    -- the double frame line, 3 px inside the outline (clear of the silkscreen and the corners the brackets own)
    InnerLine(art, "inTop", cut + 3, 3, tx + 3 - (cut + 3), 1)
    InnerLine(art, "inLeft", 3, cut + 3, 1, H - M.CORNER_MARGIN - (cut + 3))
    InnerLine(art, "inBottom", M.CORNER_MARGIN, H - 4, W - cut - 3 - M.CORNER_MARGIN, 1)
    InnerLine(art, "inRight", W - 4, -top + M.CORNER_MARGIN, 1, (H - cut - 3) - (-top + M.CORNER_MARGIN))
    InnerLine(art, "inTabTop", tx + top + 3, -top + 3, W - M.CORNER_MARGIN - (tx + top + 3), 1)
    if diag then
        InnerLine(art, "inCutTL", 3, 3, cut, cut, diag)
        InnerLine(art, "inCutBR", W - cut - 3, H - cut - 3, cut, cut, diag)
        InnerLine(art, "inTab", tx + 3, -top + 3, top, top, diag)
    end
    -- The square corners (the tab's top right and the bottom left) wear the chat plate's corner: the frame line's own stair and the
    -- short runs of each side (m_corner, and its lit edge m_corner_hi), a 12 texel cell at the corner where the inner lines meet it.
    -- The two cut corners and the tab's slant are the same line drawn again in the bracket colour.
    if File("m_corner") then
        local n = M.CORNER_MARGIN
        local c = n / 32
        local function cell(key, name, sub, color, x, y, sx, sy)
            local t = Piece(art, key, "ARTWORK", sub)
            t:SetTexture(File(name), "CLAMP", "CLAMP", "NEAREST")
            t:SetTexCoord(sx > 0 and 0 or c, sx > 0 and c or 0, sy > 0 and 0 or c, sy > 0 and c or 0)
            t:SetVertexColor(color[1], color[2], color[3], 1)
            PutOn(art, t, x, y, n, n)
        end
        for _, s2 in ipairs({ { "brTR", W - n, -top, -1, 1 }, { "brBL", 0, H - n, 1, -1 } }) do
            cell(s2[1], "m_corner", 3, { lr, lg, lb }, s2[2], s2[3], s2[4], s2[5])
            cell(s2[1] .. "Hi", "m_corner_hi", 4, { ar, ag, ab }, s2[2], s2[3], s2[4], s2[5])
        end
        if diag then
            local function Bright(key, x, y, w, h)
                local t = Piece(art, key, "ARTWORK", 3)
                t:SetTexture(diag, "CLAMP", "CLAMP", "NEAREST")
                t:SetTexCoord(0, w / 64, 1 - h / 64, 1)
                t:SetVertexColor(lr, lg, lb, 1)
                PutOn(art, t, x, y, w, h)
            end
            Bright("brCutTL", 3, 3, cut, cut)
            Bright("brCutBR", W - cut - 3, H - cut - 3, cut, cut)
        end
    end
    -- The outer stroke wears the same stair at those two square corners: the plate's 6 pixel stair (slice_cut2_border_c6, the corner
    -- cell of its stroke), the straight lines starting where it ends, so the stroke is stepped outside the frame line's stair
    -- instead of square (a stair drawn only inside read as a second, doubled line).
    local stair = File("slice_cut2_border_c6")
    if stair then
        local n = M.BORDER_MARGIN
        local c = n / 32
        local alpha = (FS.Console and FS.Console.OUTLINE_ALPHA) or 0.72
        local function corner(key, x, y, sx, sy)
            local t = Piece(art, key, "BORDER", 2)
            t:SetTexture(stair, "CLAMP", "CLAMP", "NEAREST")
            t:SetTexCoord(sx > 0 and 0 or c, sx > 0 and c or 0, sy > 0 and 0 or c, sy > 0 and c or 0)
            t:SetVertexColor(lr, lg, lb, alpha)
            PutOn(art, t, x, y, n, n)
        end
        -- (the top right corner is the tab's: with no tab the chassis top line runs to it and it stays square)
        if L.hasTab then corner("stTR", W - n, -top, -1, 1) end
        corner("stBL", 0, H - n, 1, -1)
        local function line(part, x, y, w, h)
            if not part then return end
            part:ClearAllPoints()
            part:SetPoint("TOPLEFT", art, "TOPLEFT", x, -y)
            part:SetSize(w, h)
        end
        if L.hasTab then line(parts.lineRight, W - 1, -top + n, 1, (H - cut) + top - n) end
        line(parts.lineLeft, 0, cut, 1, H - cut - n)
        line(parts.lineBottom, n, H - 1, W - cut - n, 1)
        if parts.lineTabTop and L.hasTab then line(parts.lineTabTop, tx + top, -top, (W - n) - (tx + top), 1) end
        -- and the fill follows the stair: the square pieces stop short of the two corners, a strip and the fill's own stair cell (the
        -- corner cell of slice_cut2_fill) take their place, the chassis gradient sampled at their height
        local fillFile, con = File("slice_cut2_fill"), FS.Console
        local fromTop, toFoot = con and con.FILL_TOP, con and con.FILL_BOT
        if fillFile and fromTop and toFoot then
            local function shade(f)
                return fromTop[1] + (toFoot[1] - fromTop[1]) * f, fromTop[2] + (toFoot[2] - fromTop[2]) * f, fromTop[3] + (toFoot[3] - fromTop[3]) * f,
                    fromTop[4] + (toFoot[4] - fromTop[4]) * f
            end
            local function strip(key, x, y, w, h, f)
                local t = Piece(art, key, "BACKGROUND", -7)
                local r, g, b, a = shade(f)
                t:SetColorTexture(r, g, b, a)
                PutOn(art, t, x, y, w, h)
            end
            local function cell(key, x, y, sx, sy, f)
                local t = Piece(art, key, "BACKGROUND", -7)
                local r, g, b, a = shade(f)
                t:SetTexture(fillFile, "CLAMP", "CLAMP", "NEAREST")
                t:SetTexCoord(sx > 0 and 0 or c, sx > 0 and c or 0, sy > 0 and 0 or c, sy > 0 and c or 0)
                t:SetVertexColor(r, g, b, a)
                PutOn(art, t, x, y, n, n)
            end
            if L.hasTab then
                line(parts.tabFill, tx + top, -top, W - tx - top - n, top)
                strip("fillTRs", W - n, -top + n, n, top - n, 0)
                cell("fillTRc", W - n, -top, -1, 1, 0)
            end
            line(parts.fillBottom, n, H - cut, W - cut - n, cut)
            strip("fillBLs", 0, H - cut, n, cut - n, 1 - cut / H)
            cell("fillBLc", 0, H - n, 1, -1, 1 - n / 2 / H)
        end
    end
    -- Runestone's stone speckle over the plate
    local speckle = File("m_speckle")
    if speckle then
        local body = Piece(art, "speckleBody", "BACKGROUND", -6)
        Tile(body, speckle, true, true)
        PutOn(art, body, 0, cut, W, H - 2 * cut)
        local tab = Piece(art, "speckleTab", "BACKGROUND", -6)
        Tile(tab, speckle, true, true)
        -- (a stair at the tab's top right corner keeps the speckle off the cut-away corner: the tab stops short, a strip below the
        -- cell takes the last columns)
        local corner = File("slice_cut2_border_c6") and L.hasTab and M.BORDER_MARGIN or 0
        PutOn(art, tab, tx + top, -top, W - tx - top - corner, top)
        if corner > 0 then
            local strip = Piece(art, "speckleTRs", "BACKGROUND", -6)
            Tile(strip, speckle, true, true)
            PutOn(art, strip, W - corner, -top + corner, corner, top - corner)
        end
    end
    -- the rune band
    if L.band and L.band > 0 then
        local colors = M.Rune()
        if colors then ShowBand(art, L, colors.body, colors.glow, On("rune")) end
    end
end

local function FireConsole(art, parts, L, top)
    local W, H, cut, tx = L.w, L.h, L.cut, L.tx
    -- no screws: the dark slash of the bottom left one read as a notch cut into the corner
    for _, s in ipairs(parts.screws or {}) do
        s.disc:Hide()
        s.slash:Hide()
    end
    -- The tab's slant: the baked foot carries its halo at full strength, but the straight runs are at fx.haloScale, so the slant
    -- glowed brighter and wider than the rest of the rim (live 2026-12-16; the 11-29 add-on copy made it worse). The foot is
    -- drawn as its parts instead, each matched to the straight runs (live 2026-12-16, second look): the rail at the outline's
    -- alpha (the foot draws it at 1, the lines at Console.OUTLINE_ALPHA), the halo at the runs' strength and on their flicker,
    -- and the stub of the top edge as a solid line seated on the tab's top line (from the texture it landed on a half pixel,
    -- two dim rows where the top line is one crisp row, so the border read as missing after the slant).
    local foot, Con = parts.foot, FS.Console
    local railFile, haloFile = Con and Con.TEX and Con.TEX.footRail, Con and Con.TEX and Con.TEX.footHalo
    local slantHalo
    if L.hasTab and foot and foot:IsShown() and railFile and haloFile then
        local r, g, b = Rgb("COLOR_BORDER", { 1, 1, 1 })
        local lineA = Con.OUTLINE_ALPHA or 0.72
        local rail = Piece(art, "slantRail", "BORDER", 1)
        rail:SetTexture(railFile)
        rail:SetVertexColor(r, g, b, lineA)
        rail:ClearAllPoints()
        rail:SetAllPoints(foot)
        rail:Show()
        local top, pad = parts.lineTabTop, Con.FOOT_PAD
        if top and top:IsShown() and pad then
            local stub = Piece(art, "slantStub", "BORDER", 0)
            stub:SetColorTexture(r, g, b, lineA)
            stub:ClearAllPoints()
            stub:SetPoint("TOPRIGHT", top, "TOPLEFT")
            stub:SetPoint("BOTTOMRIGHT", top, "BOTTOMLEFT")
            stub:SetWidth(pad)
            stub:Show()
        end
        slantHalo = Piece(art, "slantHalo", "BACKGROUND", -8)
        slantHalo:SetTexture(haloFile)
        slantHalo:SetVertexColor(r, g, b, (Theme.fx and (Theme.fx.haloScale or Theme.fx.glowScale)) or 1)
        slantHalo:ClearAllPoints()
        slantHalo:SetAllPoints(foot)
        slantHalo:Show()
        foot:Hide()
    end
    local char = File("m_char")
    if char then
        local body = Piece(art, "char", "BACKGROUND", -6)
        Tile(body, char, true, true)
        Dye(body)
        PutOn(art, body, 0, cut, W, H - 2 * cut)
        local tab = Piece(art, "charTab", "BACKGROUND", -6)
        Tile(tab, char, true, true)
        Dye(tab)
        PutOn(art, tab, tx + top, -top, W - tx - top, top)
    end
    local heat = File("m_heat")
    if heat then
        local y0 = math.floor(H * 0.38)
        local full = Piece(art, "heat", "BACKGROUND", -5)
        full:SetTexture(heat)
        Dye(full)
        PutOn(art, full, 0, y0, W - cut, H - y0)
        local side = Piece(art, "heatSide", "BACKGROUND", -5)
        side:SetTexture(heat)
        Dye(side)
        side:SetTexCoord(0, 1, 0, (H - cut - y0) / (H - y0))
        PutOn(art, side, W - cut, y0, cut, H - cut - y0)
        -- The bottom right cut corner is the chassis fill's own cell, which the Console tints with its near black foot colour; the
        -- heat that lights the rest of the foot stops at the cut, so the cell read as a black triangle. It takes the colour the
        -- heat has at that height over the chassis foot.
        local base = (Theme.consoleFill and Theme.consoleFill.bottom) or (FS.Console and FS.Console.FILL_BOT)
        if parts.fillBR and base then
            local hf = M.Dyed(M.FIRE.heatFoot)
            local a = hf[4]
            parts.fillBR:SetVertexColor(hf[1] * a + base[1] * (1 - a), hf[2] * a + base[2] * (1 - a), hf[3] * a + base[3] * (1 - a), base[4] or 1)
        end
    end
    -- The cracks keep to the foot under the last row of keys (a band as tall as the strip below the field), dimmed: they ran up
    -- through the empty slots of the bottom row.
    local cracks = File(M.FIRE.consoleCracks)
    if cracks then
        local field = L.field
        local foot = field and (H - (field.y + field.h)) or 15
        foot = math.max(8, math.min(foot, 32))
        local t = Piece(art, "cracks", "BACKGROUND", -4)
        Tile(t, cracks, true, false)
        Dye(t, 1, 1, 1, M.FIRE.consoleCrackA)
        PutOn(art, t, 0, H - foot, W - cut, foot)
    end
    local glint = File("m_glint")
    if glint then
        -- the Console keeps its own cut corners (top left, bottom right): the glints sit on those
        for i, at in ipairs({ { cut / 2, cut / 2 }, { W - cut / 2, H - cut / 2 } }) do
            local t = Piece(art, "glint" .. i, "BORDER", 4)
            t:SetTexture(glint)
            Dye(t)
            t:SetBlendMode("ADD")
            PutOn(art, t, at[1] - 8, at[2] - 8, 16, 16)
        end
    end
    -- the flickering rim: the halo steps through 1 / .75 / .95 / .65 (0.2 s each)
    -- (the slant's halo steps with them: every loop is restarted together whenever one is made, so no piece runs out of phase,
    -- which read as a step in the glow where the slant meets the top run)
    if On("flick") then
        local steps = { { 1, 1, 0.2 }, { 0.75, 0.75, 0.2 }, { 0.95, 0.95, 0.2 }, { 0.65, 0.65, 0.2 } }
        local made = false
        for _, key in ipairs(HALO) do
            local p = parts[key]
            if p and not state.groups["flick" .. key] then
                state.groups["flick" .. key] = AlphaLoop(p, steps)
                made = true
            end
        end
        if slantHalo and not state.groups.flickSlant then
            state.groups.flickSlant = AlphaLoop(slantHalo, steps)
            made = true
        end
        if made then
            for _, key in ipairs(HALO) do
                local group = state.groups["flick" .. key]
                if group then group:Stop(); group:Play() end
            end
            if state.groups.flickSlant then state.groups.flickSlant:Stop(); state.groups.flickSlant:Play() end
            for _, group in pairs(state.flickers or {}) do group:Stop(); group:Play() end
        end
    end
    -- embers off the tab and the left side
    if On("ember") and File("m_ember") then
        local tabDef = Copy(EMBER, { file = File("m_ember"), count = 26, x0 = tx + top, x1 = W - 8, y = -top, seed = 41 })
        local sideDef = Copy(EMBER, { file = File("m_ember"), count = 14, x0 = 6, x1 = 60, y = 6, seed = 43 })
        if not state.pools.tab then
            state.pools.tab = Emit(art, tabDef)
            state.pools.side = Emit(art, sideDef)
        else
            Respan(art, state.pools.tab, tabDef)
        end
    end
end

local function IceConsole(art, parts, L, top)
    local W, H, cut, tx = L.w, L.h, L.cut, L.tx
    local cr, cg, cb = Rgb("COLOR_BORDER", { 1, 1, 1 })
    local rail = File("m_rail")
    if rail then
        local function Rail(key, x, y, w)
            local t = Piece(art, key, "ARTWORK", 2)
            Tile(t, rail, true, false, "NEAREST")
            Dye(t, cr, cg, cb, 1)
            PutOn(art, t, x, y, w, 1)
        end
        Rail("railBottom", 12, H - 4, W - 24)
        Rail("railTop", 106, 3, math.max(1, tx - 20 - 106))
        Rail("railTab", tx + 60, -top + 3, math.max(1, W - 30 - (tx + 60)))
    end
    local mist = File("m_mist")
    if mist then
        local t = Piece(art, "mist", "BACKGROUND", -5)
        Tile(t, mist, true, false, "NEAREST")
        Dye(t)
        PutOn(art, t, 0, H - 16, W - cut, 16)
    end
    local icicle = File("m_icicle_l")
    if icicle then
        local t = Piece(art, "icicles", "ARTWORK", 1)
        Tile(t, icicle, true, false, "NEAREST")
        Dye(t)
        PutOn(art, t, 4, H - 1, W - cut - 8, 32)
    end
    -- the Fingers of Frost clusters on the tab (the lit cluster stands in the top left 32 x 32 cell, 22 px, base at row 25)
    for i, x in ipairs({ tx + 34, W - 52 }) do
        local t = Piece(art, "crystal" .. i, "ARTWORK", 4)
        t:SetTexture(FROST_CLUSTER, "CLAMP", "CLAMP", "NEAREST")
        t:SetTexCoord(0, 0.5, 0, 0.5)
        Dye(t)
        PutOn(art, t, x - 15, -top - 25, 32, 32)
    end
    local hag = File("m_hagalaz")
    if hag then
        local t = Piece(art, "hagalaz", "ARTWORK", 4)
        t:SetTexture(hag, "CLAMP", "CLAMP", "NEAREST")
        Dye(t)
        PutOn(art, t, W - 21, -top + 2, 8, 8)
    end
    if On("shine") then
        if not state.clip then
            local clip = CreateFrame("Frame", nil, art)
            clip:EnableMouse(false)
            if clip.SetClipsChildren then clip:SetClipsChildren(true) end
            state.clip = clip
            local sweep = clip:CreateTexture(nil, "ARTWORK", nil, 3)
            sweep:SetTexture(FROST_GLINT)
            Dye(sweep)
            sweep:SetBlendMode("ADD")
            sweep:SetAlpha(0.45)
            sweep:SetSize(448, 194)
            state.sweep = sweep
        end
        local clip, sweep = state.clip, state.sweep
        clip:ClearAllPoints()
        clip:SetPoint("TOPLEFT", art, "TOPLEFT", 0, 0)
        clip:SetSize(W, H)
        clip:Show()
        sweep:ClearAllPoints()
        sweep:SetPoint("TOPLEFT", clip, "TOPLEFT", -448, -(H - 194) / 2)
        if not state.groups.sweep and sweep.CreateAnimationGroup then
            local g = sweep:CreateAnimationGroup()
            g:SetLooping("REPEAT")
            local move = g:CreateAnimation("Translation")
            move:SetOffset(W + 448, 0)
            move:SetDuration(12)
            if move.SetSmoothing then move:SetSmoothing("NONE") end
            g:Play()
            state.groups.sweep = g
        end
    elseif state.clip then
        state.clip:Hide()
    end
    if On("snow") and File("m_snow") then
        local tabDef = Copy(SNOW, { file = File("m_snow"), count = 16, x0 = tx + top, x1 = W - 8, y = -top, seed = 51, color = { 0.78, 0.98, 1 } })
        local sideDef = Copy(SNOW, { file = File("m_snow"), count = 12, x0 = 6, x1 = 100, y = 4, seed = 53, color = { 0.78, 0.98, 1 } })
        if not state.pools.snowTab then
            state.pools.snowTab = Emit(art, tabDef)
            state.pools.snowSide = Emit(art, sideDef)
        else
            Respan(art, state.pools.snowTab, tabDef)
        end
    end
end

-- Classic, Keep and Tome: the plate's own frame (four 1 px rings on one corner, see IronPlate) carried round the whole Console,
-- the tab's slant included. The Console's own thin outline, its two cut corners and its screws give way to it. The frame is
-- unbroken along the chassis top: a tab docked there stands on the rail.
local function FramedConsole(art, parts, L, top)
    local W, H, cut, tx = L.w, L.h, L.cut, L.tx
    for _, s in ipairs(parts.screws or {}) do
        s.disc:Hide()
        s.slash:Hide()
    end
    for _, key in ipairs({ "cornerTL", "cornerBR", "lineTop", "lineTop2", "gapLine", "lineLeft", "lineBottom", "lineRight", "lineTabTop",
        "foot", "fillTL", "fillBR" }) do
        if parts[key] then parts[key]:Hide() end
    end
    local line, edge, light = { Rgb("COLOR_BORDER", { 1, 1, 1 }) }, { Rgb("COLOR_BAR_BORDER", { 1, 1, 1 }) }, FrameLight()
    -- a straight run is the colour the baked corner's own side carries (M.FRAMED side)
    local function run(color, share)
        if type(share) == "number" then share = { share, share, share } end
        return { color[1] * share[1], color[2] * share[2], color[3] * share[3] }
    end
    local side = M.Framed().side
    local n = M.CORNER_MARGIN
    local c = n / 32
    local shoulder = L.hasTab and top or 0
    local rings = {
        { file = "slice_cut2_border_c6", color = line }, { file = "m_corner_hi", color = light, run = run(light, side[1]) },
        { file = "m_corner", color = line, run = run(line, side[2]) }, { file = "m_frame2", color = edge, run = run(edge, side[3]) },
    }
    -- a slant baked in its sides' own shades takes the plain tint; Classic's ridge is baked white
    local ridge = Theme.materialsId == "classic" and rings[2].run or light
    local function bar(key, color, x, y, w, h)
        local t = Piece(art, key, "ARTWORK", 3)
        t:SetColorTexture(color[1], color[2], color[3], 1)
        PutOn(art, t, x, y, w, h)
    end
    -- the four cut corners: { name, left, top, which way the art faces }
    local corners = { { "TL", 0, 0, 1, 1 }, { "TR", W, -shoulder, -1, 1 }, { "BL", 0, H, 1, -1 }, { "BR", W, H, -1, -1 } }
    for i, ring in ipairs(rings) do
        local k = i - 1
        for _, at in ipairs(corners) do
            local t = Piece(art, "ring" .. i .. at[1], "ARTWORK", 3)
            t:SetTexture(File(ring.file), "CLAMP", "CLAMP", "NEAREST")
            t:SetTexCoord(at[4] > 0 and 0 or c, at[4] > 0 and c or 0, at[5] > 0 and 0 or c, at[5] > 0 and c or 0)
            t:SetVertexColor(ring.color[1], ring.color[2], ring.color[3], 1)
            PutOn(art, t, at[4] > 0 and at[2] or at[2] - n, at[5] > 0 and at[3] or at[3] - n, n, n)
        end
        local slide = L.hasTab and k * (math.sqrt(2) - 1) or 0   -- where this ring turns onto the slant and off it again
        bar("runTop" .. i, ring.run or ring.color, n, k, (L.hasTab and tx + slide or W - n) - n, 1)
        if L.hasTab then bar("runTab" .. i, ring.run or ring.color, tx + top + slide, -top + k, W - n - (tx + top + slide), 1) end
        bar("runLeft" .. i, ring.run or ring.color, k, n, 1, H - 2 * n)
        bar("runRight" .. i, ring.run or ring.color, W - 1 - k, -shoulder + n, 1, H + shoulder - 2 * n)
        bar("runBottom" .. i, ring.run or ring.color, n, H - 1 - k, W - 2 * n, 1)
    end
    if L.hasTab then
        -- under the straight runs, which cover its two ends
        for _, s in ipairs({ { "m_slant_line", line }, { "m_slant_hi", ridge }, { "m_slant_edge", edge } }) do
            local t = Piece(art, s[1], "ARTWORK", 2)
            local size = top + 4
            t:SetTexture(File(s[1]), "CLAMP", "CLAMP")
            t:SetTexCoord(0, (size + 4) / 64, 1 - size / 64, 1)
            t:SetVertexColor(s[2][1], s[2][2], s[2][3], 1)
            PutOn(art, t, tx - 4, -top, size + 4, size)
        end
    end
    -- The fill: the Console's own pieces stop at the four corners, a cut cell and two plain strips fill each.
    local con = FS.Console
    local from, to = con and con.FILL_TOP, con and con.FILL_BOT
    local shape = File("slice_cut2_fill")
    if from and to and shape then
        local r = M.BORDER_MARGIN
        local rc = r / 32
        for _, at in ipairs(corners) do
            local name, sx, sy = at[1], at[4], at[5]
            local f = sy > 0 and (name == "TR" and L.hasTab and 0 or cut / 2 / H) or 1 - cut / 2 / H
            local function piece(key, x, y, w, h)
                local t = Piece(art, key .. name, "BACKGROUND", -7)
                PutOn(art, t, sx > 0 and at[2] + x or at[2] - x - w, sy > 0 and at[3] + y or at[3] - y - h, w, h)
                return t
            end
            local R, G, B, A = from[1] + (to[1] - from[1]) * f, from[2] + (to[2] - from[2]) * f, from[3] + (to[3] - from[3]) * f, from[4] + (to[4] - from[4]) * f
            local cell = piece("corner", 0, 0, r, r)
            cell:SetTexture(shape, "CLAMP", "CLAMP", "NEAREST")
            cell:SetTexCoord(sx > 0 and 0 or rc, sx > 0 and rc or 0, sy > 0 and 0 or rc, sy > 0 and rc or 0)
            cell:SetVertexColor(R, G, B, A)
            piece("side", r, 0, cut - r, r):SetColorTexture(R, G, B, A)
            piece("under", 0, r, cut, cut - r):SetColorTexture(R, G, B, A)
        end
        local function seat(part, x, y, w, h)
            if not part then return end
            part:ClearAllPoints()
            part:SetPoint("TOPLEFT", art, "TOPLEFT", x, -y)
            part:SetSize(w, h)
        end
        seat(parts.fillBottom, cut, H - cut, W - 2 * cut, cut)
        if L.hasTab then
            seat(parts.tabFill, tx + top, -top, W - cut - tx - top, top)
            local strip = Piece(art, "fillTRs", "BACKGROUND", -7)
            strip:SetColorTexture(from[1], from[2], from[3], from[4])
            PutOn(art, strip, W - cut, -top + cut, cut, top - cut)
        else
            seat(parts.fillTop, cut, 0, W - 2 * cut, cut)
        end
    end
    local stone = File("m_speckle")
    if stone then
        local body = Piece(art, "speckleBody", "BACKGROUND", -6)
        Tile(body, stone, true, true)
        PutOn(art, body, 2, 2, W - 4, H - 4)
        if L.hasTab then
            local tab = Piece(art, "speckleTab", "BACKGROUND", -6)
            Tile(tab, stone, true, true)
            PutOn(art, tab, tx + top, -top + 2, W - 2 - tx - top, top)
        end
    end
end

-- The face of a text or close button: the shared button ink, or a framed theme's own (the game's button red, oak, leather).
function M.ButtonInk()
    local framed = M.Framed()
    return framed and (Theme.buttonTint or framed.ink) or Theme.COLOR_BUTTON_INK
end

-- A framed theme's buttons wear a baked face over the plate: the metal bevel, the dark line and the glossy ground, in full colour
-- (tools/assets/generate_theme_materials.py, classic_button and framed_button). `margin` is its nine-slice margin; a plate `short` pixels tall or
-- less takes the small one.
M.BUTTON_ART = { big = { file = "m_button", margin = 12 }, small = { file = "m_button_s", margin = 6 }, short = 25 }

-- That face on `button`; nil under every other theme.
function M.ButtonArt(button)
    if not M.Framed() or not Theme.ApplyNineSlice then return nil end
    return { face = button:CreateTexture(nil, "ARTWORK", nil, -8) }
end

-- Points the face at the big or the small art for a plate `px` physical pixels tall.
function M.SizeButtonArt(art, px)
    local want = px <= M.BUTTON_ART.short and M.BUTTON_ART.small or M.BUTTON_ART.big
    if art.want == want then return end
    art.want = want
    art.face:SetTexture(Theme.Tex(MEDIA .. want.file .. ".tga"))
    Theme.ApplyNineSlice(art.face, want.margin)
end

-- `state` is the button's: normal, hover, pressed or disabled; each is how bright the art is drawn (it is baked at the hover's
-- brightness, so the resting face is a step under it) and its alpha.
M.BUTTON_LOOK = { normal = { 0.8, 1 }, hover = { 1, 1 }, pressed = { 0.55, 1 }, disabled = { 0.5, 0.75 } }
function M.PaintButtonArt(art, state)
    local look = M.BUTTON_LOOK[state] or M.BUTTON_LOOK.normal
    local k, tint = look[1], Theme.buttonTint
    if tint and art.face.SetDesaturation then
        -- the painted face goes grey, and the button colour is lifted by about what its grey takes away again
        local up = math.min(3.6, 1 / math.max(tint[1], tint[2], tint[3], 0.01))
        art.face:SetVertexColor(tint[1] * up * k, tint[2] * up * k, tint[3] * up * k, look[2])
        art.face:SetDesaturation(1)
        return
    end
    art.face:SetVertexColor(k, k, k, look[2])
    if art.face.SetDesaturation then art.face:SetDesaturation(state == "disabled" and 0.5 or 0) end
end

local CONSOLES = { fire = FireConsole, ice = IceConsole, viking = IronConsole, runestone = IronConsole,
    classic = FramedConsole, keep = FramedConsole, tome = FramedConsole }

-- The halo of a block that wears the Console's chassis look (the class shoulders, ClassShoulder.lua) flickers with the Console's
-- rim on a theme whose rim flickers (Fire), on the same steps and in phase: every rim loop restarts with it. The loop moves the region's alpha, which multiplies the vertex
-- alpha the halo already carries (the theme's halo strength), exactly as on the Console's halo pieces. Nothing happens with the
-- flick switch off.
local FLICK_STEPS = { { 1, 1, 0.2 }, { 0.75, 0.75, 0.2 }, { 0.95, 0.95, 0.2 }, { 0.65, 0.65, 0.2 } }
function M.FlickHalo(list)
    if not On("flick") or type(list) ~= "table" then return end
    local steps = FLICK_STEPS
    local made = false
    for _, tex in ipairs(list) do
        if type(tex) == "table" and not tex.fsFlick then
            tex.fsFlick = AlphaLoop(tex, steps)
            if tex.fsFlick then
                state.flickers = state.flickers or setmetatable({}, { __mode = "k" })
                state.flickers[tex] = tex.fsFlick
                made = true
            end
        end
    end
    if made then
        for key, group in pairs(state.groups) do
            if key:find("^flick") then group:Stop(); group:Play() end
        end
        for _, group in pairs(state.flickers) do group:Stop(); group:Play() end
    end
end


-- Seats the picked theme's materials on the Console, after Console.lua has seated its own pieces (Console.onSeat). `L` is the
-- layout (design px, y down from the chassis top left, the tab at negative y), `art` the design px frame and `parts` the
-- Console's pieces.
function M.SeatConsole(L, art, parts)
    local fx = Theme.fx or {}
    local id = Theme.materialsId or ""
    for _, piece in pairs(state.pieces) do piece:Hide() end
    -- the halo: gone with the glow switch, a fraction of itself for a theme that asks for it (Shades thins every glow, Fire only this one)
    local scale = fx.haloScale or fx.glowScale
    if fx.glow == false or scale then
        local r, g, b = Rgb("COLOR_BORDER", { 1, 1, 1 })
        for _, key in ipairs(HALO) do
            local p = parts[key]
            if p then
                if fx.glow == false then p:Hide() else p:SetVertexColor(r, g, b, scale) end
            end
        end
        -- the gap patch's halo (where the tabs dock) is the top halo too: hidden with it, never animated (see HALO)
        if fx.glow == false and parts.gapHalo then parts.gapHalo:Hide() end
    end
    local top = L.th + (L.band or 0)
    -- a tab whose rail is drawn by us: no baked halo (glow off) or a taller tab (the rune band)
    if L.hasTab and (fx.glow == false or (L.band or 0) > 0) then SeatRail(art, parts, L, top) end
    local build = CONSOLES[id]
    if build then
        local ok, err = pcall(build, art, parts, L, top, id)
        if not ok and FS.LogDegradeOnce then
            FS.LogDegradeOnce("thememat_console", "|cffff4488Forever STUwave|r: theme materials: " .. tostring(err))
        end
    end
end
