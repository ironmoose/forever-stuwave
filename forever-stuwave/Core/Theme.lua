-- Forever STUwave: Theme
-- Shared chrome primitives (font application, outer glow, rounded fill,
-- gradient border) and the palette/radius/texture constants they read,
-- extracted out of UnitFrames.lua so future component skins (CastBars,
-- Buffs, ActionBars) can reuse the same chrome without duplicating it.
-- Exposed on FS.Theme; loaded before any file that consumes it (see .toc).

local _, FS = ...
FS.Theme = FS.Theme or {}
local Theme = FS.Theme

-------------------------------------------------------------------------------
-- Palette
-------------------------------------------------------------------------------

-- Read directly inside ApplyFontGeneric as the default text color.
Theme.COLOR_TEXT_WHITE = { 1, 1, 1, 1 }

-- Canonical palette (locked design doc), shared so every component module
-- (UnitFrames, CastBars, Buffs, ActionBars, ...) reuses one definition
-- instead of re-declaring the hex values locally.
Theme.COLOR_BG         = { 0.102, 0.063, 0.145, 0.80 } -- #1a1025 @ 80%
-- Gunsight HUD panel fill (mockup pChromeCm: rgba(13,6,32) at .55 x .85). Lighter and far
-- more transparent than COLOR_BG so the scene shows through; the pet panel fill uses it (the party panel draws none).
Theme.COLOR_HUD_SCRIM  = { 0.051, 0.024, 0.125, 0.4675 } -- #0d0620 @ 46.75%
Theme.COLOR_BORDER     = { 0.659, 0.333, 0.969, 1 }    -- #a855f7
-- Epic item quality on BagBar.lua's bag slot edges: a deep royal purple, because Blizzard's Epic #a335ee sits almost
-- on COLOR_BORDER (about 12 apart in CIE Lab, this one about 20) and so would not read as a different quality. 2.4:1
-- against COLOR_BG.
Theme.COLOR_EPIC_RING  = { 0x6a / 255, 0x1f / 255, 0xd1 / 255, 1 } -- #6a1fd1
-- The outline of an empty or Common bag item slot (Bags.lua): a dark violet, so every quality ring, Blizzard's bright
-- Epic purple most of all, reads apart from it (the bag quality rings mockup, option E1).
Theme.COLOR_BAG_RING   = { 0x5b / 255, 0x2d / 255, 0x9e / 255, 1 } -- #5b2d9e

-- Dispel-type colours, one palette for every aura ring and halo (Buffs, PartyFrames): the
-- DebuffTypeColor global does not exist on 16001. Magic #3FC7EB, Curse #A335EE, Disease #A0522D,
-- Poison #40BF40.
Theme.DISPEL_COLORS = {
    Magic   = { 0.247, 0.780, 0.922, 1 },
    Curse   = { 0.639, 0.208, 0.933, 1 },
    Disease = { 0.627, 0.322, 0.176, 1 },
    Poison  = { 0.251, 0.749, 0.251, 1 },
}
Theme.COLOR_BAR_TRACK  = { 0.039, 0.016, 0.086, 1 }    -- #0a0416 (bar bg)
Theme.COLOR_BAR_BORDER = { 0.227, 0.129, 0.408, 1 }    -- #3a2168 (--line, 1px bar border)
Theme.COLOR_BUTTON_INK = { 0.090, 0.047, 0.165, 1 }     -- #170c2a, the face of a close or text button (ConfigWindow's ink)
Theme.COLOR_HEALTH     = { 1, 0.180, 0.592, 1 }        -- #ff2e97
-- COLOR_POWER is the second line colour: lit edges, rules and labels. The power bars themselves are COLOR_MANA, so a theme or a
-- player can move one without the other.
Theme.COLOR_POWER      = { 0.133, 0.878, 1, 1 }        -- #22e0ff
Theme.COLOR_MANA       = { 0.133, 0.878, 1, 1 }        -- #22e0ff
-- Leading-edge caret colors (locked mockup values), passed as the `color`
-- argument to FrameHelpers.CreateCaret, which tints its 3px pulsing line by
-- it. UnitFrames.lua and the nameplate bars in Nameplates.lua consume
-- these tokens.
Theme.COLOR_CARET_HEALTH = { 0.224, 1, 0.078, 1 }      -- #39ff14
Theme.COLOR_CARET_POWER  = { 1, 0.302, 0.847, 1 }      -- #ff4dd8
-- The fill of a friendly unit's bar (the unit frames and the nameplates). It is its own token, not the health caret: a theme's
-- caret is any light colour (cream under Fire, white under Ice) and a friendly bar must read green in every theme.
Theme.COLOR_FRIEND = { 0.224, 1, 0.078, 1 }            -- #39ff14

-- Incoming-heal overlay color (UnitFrames.lua). Aliases COLOR_CARET_HEALTH
-- (same #39ff14 the mockup's --green uses), no new hex.
Theme.COLOR_HEAL = Theme.COLOR_CARET_HEALTH

-- Nameplate cast bar, Nameplates.lua's only consumer so far.
-- Interruptible aliases the existing power cyan (same #22e0ff, no new hex);
-- non-interruptible is steel grey, the same triple Nameplates.lua's
-- local COLOR_BAR_TAPPED already uses for "not yours to touch" fills.
Theme.COLOR_CAST_INTERRUPTIBLE = Theme.COLOR_POWER
Theme.COLOR_CAST_NO_INTERRUPT  = { 0.42, 0.42, 0.45, 1 }

-- Menus.lua's item text: aliases the existing power cyan (same #22e0ff, no
-- new hex), replacing Blizzard's NORMAL_FONT_COLOR gold in menu item text.
Theme.COLOR_MENU_TEXT = Theme.COLOR_POWER

-- Gunsight HUD tokens (the design mockup, :root custom properties of the same
-- names; gunsight-harness.py reads the mockup and fails if these drift). CombatHud.lua's local
-- gold/warm fallbacks carry the same triples and defer to these when present.
Theme.COLOR_GOLD  = { 1, 0.8235, 0.2471, 1 }           -- #ffd23f --gold
Theme.COLOR_STEEL = { 0.5529, 0.5765, 0.6510, 1 }      -- #8d93a6 --steel
Theme.COLOR_SILVER = { 0.8, 0.8078, 0.8431, 1 }         -- #ccced7 steel mixed 55% to white (the rare level icon tint; the design mockup)
Theme.COLOR_AMBER = { 1, 0.7137, 0.2824, 1 }           -- #ffb648 --amber
Theme.COLOR_WARM  = { 1, 0.2392, 0.1216, 1 }           -- #ff3d1f --warm
Theme.COLOR_RED   = { 1, 0.2314, 0.3059, 1 }           -- #ff3b4e --red
Theme.COLOR_MUTED = { 0.6157, 0.5765, 0.7686, 1 }      -- #9d93c4 --muted (the party pet column's PET label)
-- Blizzard's own action feedback tints (ActionBars.lua UpdateUsable; the Shaman totem and buff tabs use the same pair):
-- out of mana is blue, otherwise unusable is grey, out of range is red.
Theme.COLOR_UNUSABLE = { 0.4, 0.4, 0.4 }
Theme.COLOR_OOM = { 0.5, 0.5, 1.0 }
Theme.COLOR_OUT_OF_RANGE = { 0.8, 0.1, 0.1 }
-- The four totem elements (the Gunsight Shaman poles, the design mockup EL; the totem tab uses the same hexes)
Theme.COLOR_TOTEM = {
    fire  = { 1, 0.3529, 0.2353, 1 },                   -- #ff5a3c
    earth = { 0.6588, 0.8784, 0.3882, 1 },              -- #a8e063
    water = { 0.2902, 0.6588, 1, 1 },                   -- #4aa8ff
    air   = { 0.8863, 0.8314, 1, 1 },                   -- #e2d4ff
}
-- The party row edge of the unit the player has targeted (PartyFrames ApplyBoxEdge). An electric
-- indigo-violet, deliberately bluer than COLOR_BORDER (#a855f7, hue 271) and the Curse dispel
-- colour (#A335EE / #9933FF, hue 276-280), and far from the pinks (COLOR_HEALTH, caret power).
Theme.COLOR_TARGET = { 0.4157, 0.2980, 1, 1 }           -- #6a4cff
-- The shared controls kit's inks (mockups/shared-controls-2026-11-12.html), the ones the palette above does not have: an idle
-- control is ink with a dim violet edge, hover takes the edge to cyan, on / selected is pink on the pink wash, disabled is dim on
-- the darkest ink. FS.ControlKit and the control skins read these, never a literal.
Theme.COLOR_CTRL_INK      = { 0x07 / 255, 0x03 / 255, 0x0e / 255, 1 } -- #07030e idle face
Theme.COLOR_CTRL_DIM      = { 0x4b / 255, 0x2a / 255, 0x86 / 255, 1 } -- #4b2a86 idle edge
Theme.COLOR_CTRL_SEL      = { 0x2a / 255, 0x0f / 255, 0x2e / 255, 1 } -- #2a0f2e on / selected face
Theme.COLOR_CTRL_CELL     = { 0x25 / 255, 0x15 / 255, 0x4a / 255, 1 } -- #25154a an unlit cast bar cell
Theme.COLOR_CTRL_DIS      = { 0x5c / 255, 0x54 / 255, 0x80 / 255, 1 } -- #5c5480 disabled text and mark
Theme.COLOR_CTRL_DISFILL  = { 0x0a / 255, 0x06 / 255, 0x14 / 255, 1 } -- #0a0614 disabled face
Theme.COLOR_CTRL_DISEDGE  = { 0x2a / 255, 0x18 / 255, 0x46 / 255, 1 } -- #2a1846 disabled edge
Theme.COLOR_CTRL_WELL     = { 0x1c / 255, 0x10 / 255, 0x30 / 255, 1 } -- #1c1030 an item well
Theme.COLOR_CTRL_BAND     = { 0x1a / 255, 0x0d / 255, 0x2c / 255, 1 } -- #1a0d2c a header band
Theme.COLOR_CTRL_TEXT     = { 0xe9 / 255, 0xe2 / 255, 1, 1 }          -- #e9e2ff a control's own text
Theme.COLOR_CTRL_HAIR     = { 0x3a / 255, 0x21 / 255, 0x68 / 255, 1 } -- #3a2168 the rule between a field's prompt cell and its text
Theme.COLOR_CTRL_HINT     = { 0x6c / 255, 0x63 / 255, 0x96 / 255, 1 } -- #6c6396 a field's placeholder text
-- Item quality as the shared item slot draws it (the shared controls mockup, section 6): the LED under the icon, and the 2 px edge
-- from Uncommon up. Indexed by Enum.ItemQuality. Common is the bag slot ring and Epic the bag bar's deep purple; Rare is brighter
-- than Blizzard's blue on purpose, for a dark panel. Anything above Legendary reads as Legendary.
Theme.COLOR_QUALITY = {
    [0] = { 0x9d / 255, 0x9d / 255, 0x9d / 255, 1 }, -- Poor #9d9d9d
    [1] = Theme.COLOR_BAG_RING,                      -- Common #5b2d9e
    [2] = { 0x1e / 255, 1, 0, 1 },                   -- Uncommon #1eff00
    [3] = { 0x2f / 255, 0x8c / 255, 1, 1 },          -- Rare #2f8cff
    [4] = Theme.COLOR_EPIC_RING,                     -- Epic #6a1fd1
    [5] = { 1, 0x80 / 255, 0, 1 },                   -- Legendary #ff8000
}

-------------------------------------------------------------------------------
-- Radii
-------------------------------------------------------------------------------

Theme.PANEL_RADIUS = 6 -- locked mockup corner radius (--radius); default for AddGradientBorder

-- Default uniform inset between a pill bar's shell and its neon fill StatusBar.
-- Contract: equals the chrome border thickness (1), in the same unscaled units
-- the border is drawn in. Callers must not scale it independently of the border.
Theme.BAR_FILL_INSET = 1

-- Canonical component radii (locked design doc), passed as call-site
-- arguments to the chrome helpers above.
Theme.LEVEL_RADIUS = 3 -- mock: level chip radius = radius * 0.55 (~3.3)

-- FrameLevel margin above a StatusBar's level for fill-corner mask hosts and
-- text hosts. Must clear both the heal/absorb overlay bars (bar+1) and the
-- caret host (bar+2, see FrameHelpers.lua's CreateCaret comment).
Theme.BAR_CORNER_MASK_LEVEL = 5

-------------------------------------------------------------------------------
-- Cut corners (chamfer) vs rounded
-------------------------------------------------------------------------------

-- Temporary A/B flag for the cut-corner migration (notes/cut-corners-inventory-
-- 2026-10-02.md). "cut" is the default and what ships: EVERY rectangle or square is
-- cut at TOP-LEFT and BOTTOM-RIGHT only, TOP-RIGHT and BOTTOM-LEFT stay square.
-- "round" runs the old disc/arc code path untouched. The composed-piece
-- primitives below (AddRoundedFill, AddGradientBorder, AddOuterGlow, AddCornerMask,
-- AddFillCorners, AddLeadingEdgeCorners) read it at CALL time. Delete the flag and the
-- round branches when the rounded set is retired.
Theme.CHROME_CORNERS = "cut"

-- Baked chamfer sizes in texels. Each size is its own media file because a piece is
-- drawn at native texels and never rescaled (a 64 texel triangle scaled to 3-6 px aliases).
Theme.CUT_SIZES = { 2, 3, 4, 6 }
local CUT_MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
-- Every cut piece is a 16x16 canvas with the piece at the top-left, so a piece of
-- chamfer c is sampled with SetTexCoord(0, c/16, 0, c/16) at the top-left corner and
-- SetTexCoord(c/16, 0, c/16, 0) at the bottom-right (flipped both ways).
local CUT_PIECE_CANVAS = 16

Theme.FILL_CUT_TEXTURES = {}
Theme.ANTI_CUT_TEXTURES = {}
Theme.ANTI_CUT_BR_TEXTURES = {}  -- anti_cut flipped into the BOTTOM-RIGHT of the canvas (StatusBar fills)
Theme.BORDER_CUT_TEXTURES = {}  -- [c][thickness]; thickness 2 is baked for c = 6 only
for _, c in ipairs(Theme.CUT_SIZES) do
    Theme.FILL_CUT_TEXTURES[c] = CUT_MEDIA .. "fill_cut_c" .. c .. ".tga"
    Theme.ANTI_CUT_TEXTURES[c] = CUT_MEDIA .. "anti_cut_c" .. c .. ".tga"
    Theme.ANTI_CUT_BR_TEXTURES[c] = CUT_MEDIA .. "anti_cut_br_c" .. c .. ".tga"
    Theme.BORDER_CUT_TEXTURES[c] = { [1] = CUT_MEDIA .. "border_cut_c" .. c .. "_t1.tga" }
end
Theme.BORDER_CUT_TEXTURES[6][2] = CUT_MEDIA .. "border_cut_c6_t2.tga"
-- One halo piece baked at chamfer:reach = 6:8 and stretched whole, the way
-- GLOW_CORNER_ROUND_TEXTURE is reused at other ratios.
Theme.GLOW_CORNER_CUT_TEXTURE = CUT_MEDIA .. "glow_corner_cut.tga"

-- Largest baked chamfer <= `requested`. 0 (square) for a request of 0 or less; a
-- positive request under 2 still gets the smallest piece, so a caller that asked for a
-- cut never silently gets none.
function Theme.SnapCut(requested)
    if not requested or requested <= 0 then return 0 end
    local best = Theme.CUT_SIZES[1]
    for _, c in ipairs(Theme.CUT_SIZES) do
        if c <= requested then best = c end
    end
    return best
end

local function SnapForHeight(h, divisor)
    if not h then return 0 end
    local want = math.min(math.max(math.floor(h / divisor), 2), 6, math.floor(h / 2))
    if want < 2 then return 0 end -- nothing in the baked set fits this short a plate
    return Theme.SnapCut(want)
end

-- Chamfer for a panel, frame, bar, plate or chip of height `h`: the largest baked size
-- <= clamp(floor(h / 3), 2, 6), also <= floor(h / 2) so the two cut corners never
-- meet. 0 (square) when h < 4. 16 -> 4, 18 or 24 -> 6, 9 -> 3, 5 -> 2.
function Theme.CutSize(h)
    return SnapForHeight(h, 3)
end

-- Same rule at h / 5 for square icon buttons, so the icon inset ceil(c / 2) keeps the
-- icon corner on the cut line. 36 and up -> 6, 24 -> 4, 18 -> 3.
function Theme.CutSizeIcon(h)
    return SnapForHeight(h, 5)
end

-- Border ring and glow textures of the two-corner button set at chamfer `c` (snapped to
-- the baked sizes, never 0), plus the chamfer actually used. c = 6 is the original
-- byte-stable pair (the SLICE_CUT2_OUTLINE / SLICE_CUT2_GLOW constants, which the action
-- bars pin);
-- 2, 3 and 4 add a _c<N> suffix. The ring's slice margin is c, the glow's is 4 + c.
function Theme.Cut2ButtonSet(c)
    c = Theme.SnapCut(c)
    if c == 0 then c = Theme.CUT_SIZES[1] end
    if c == 6 then return Theme.SLICE_CUT2_OUTLINE_TEXTURE, Theme.SLICE_CUT2_GLOW_TEXTURE, c end
    local base = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut2_"
    local tex = Theme.Tex or function(path) return path end
    return tex(base .. "outline_c" .. c .. ".tga"), tex(base .. "glow_c" .. c .. ".tga"), c
end

-- Whether the picked theme's baked stroke art (slice_cut2_outline and slice_cut2_border, any chamfer) leaves the straight edge one
-- texel past its chamfer: Viking, Runestone and Ice step every corner in a stair that ends a column and a row late, and Fire's
-- blade does the same at its two cut corners, and Classic's soft 45 degree cut at all four (Keep and Tome
-- share its frame code, and its margin). Synthwave, Shades and Minimalist stay inside c.
function Theme.WideCorners()
    local id = Theme.materialsId
    return id == "viking" or id == "runestone" or id == "ice" or id == "fire" or id == "classic" or id == "keep" or id == "tome"
end

-- The slice margin of a baked stroke ring of chamfer c. The engine draws a sliced file's texels one physical pixel each, and a
-- column of art past the margin is stretched along the whole edge (the chunky corner cap), so a wide theme's ring is sliced one
-- texel past its chamfer. Every other theme, Synthwave first, keeps c exactly. Fills, buttons and glows stay inside c: not for them.
function Theme.RingMargin(c)
    if c and Theme.WideCorners() then return c + 1 end
    return c
end

-- Texcoords (L, R, T, B) of a cut piece of chamfer c at any of the four corners (the file is baked top-left).
local function CutCoords(corner, c)
    local k = c / CUT_PIECE_CANVAS
    if corner == "TOPLEFT" then return 0, k, 0, k end
    if corner == "TOPRIGHT" then return k, 0, 0, k end
    if corner == "BOTTOMLEFT" then return 0, k, k, 0 end
    return k, 0, k, 0
end

-- The chrome shape of the picked theme (Core/ThemeTokens.lua sets Theme.shapeKind): the share of the chamfer each corner
-- takes, 0 = square. "cut" is Synthwave's (and Shades'): the original two corner code below runs for it and for nothing else.
-- Blade is the mirror (TOP-RIGHT and BOTTOM-LEFT), Crystal cuts the other pair at half size, Stair steps all four and Scoop
-- hollows all four (each has its own baked pieces; a diagonal one flips to any corner, so Blade, Bevel (all four) and Crystal use the Synthwave files), None is square.
Theme.shapeKind = "cut"
Theme.SHAPE_CORNERS = {
    cut = { TOPLEFT = 1, BOTTOMRIGHT = 1, TOPRIGHT = 0, BOTTOMLEFT = 0 },
    blade = { TOPLEFT = 0, BOTTOMRIGHT = 0, TOPRIGHT = 1, BOTTOMLEFT = 1 },
    stair = { TOPLEFT = 1, BOTTOMRIGHT = 1, TOPRIGHT = 1, BOTTOMLEFT = 1 },
    bevel = { TOPLEFT = 1, BOTTOMRIGHT = 1, TOPRIGHT = 1, BOTTOMLEFT = 1 },
    scoop = { TOPLEFT = 1, BOTTOMRIGHT = 1, TOPRIGHT = 1, BOTTOMLEFT = 1 },
    crystal = { TOPLEFT = 1, BOTTOMRIGHT = 1, TOPRIGHT = 0.5, BOTTOMLEFT = 0.5 },
    none = { TOPLEFT = 0, BOTTOMRIGHT = 0, TOPRIGHT = 0, BOTTOMLEFT = 0 },
}

-- The (snapped) chamfer `corner` takes when the plate's chamfer is `c`; 0 for a square corner.
function Theme.CornerCut(corner, c)
    local shape = Theme.SHAPE_CORNERS[Theme.shapeKind] or Theme.SHAPE_CORNERS.cut
    local share = shape[corner] or 0
    if share <= 0 or not c or c <= 0 then return 0 end
    return Theme.SnapCut(math.floor(c * share))
end

-- True when the picked shape is not Synthwave's two corner cut, so the per corner code below runs instead.
function Theme.IsShaped()
    return Theme.shapeKind ~= "cut"
end

Theme.CORNER_NAMES = { "TOPLEFT", "TOPRIGHT", "BOTTOMLEFT", "BOTTOMRIGHT" }

-- The four chamfers of a plate whose chamfer is `c`.
function Theme.ShapeCuts(c)
    local cuts = {}
    for _, corner in ipairs(Theme.CORNER_NAMES) do cuts[corner] = Theme.CornerCut(corner, c) end
    return cuts
end

-------------------------------------------------------------------------------
-- Fonts / textures
-------------------------------------------------------------------------------

-- Bold Mononoki; see ApplyMono for the no-outline/no-shadow rendering rationale.
Theme.FONT_MONO = "Interface\\AddOns\\forever-stuwave\\Media\\Fonts\\MononokiNerdFontMono-Bold.ttf"
-- Display face for name-row/level-chip headings (UnitFrames, PartyFrames,
-- DataBar); canonical here so every consumer shares one definition.
--
-- This is Orbitron, but it must NOT be Orbitron-VF.ttf: WoW's renderer refuses
-- VARIABLE fonts, so every SetFont on the VF failed and ApplyFontGeneric's
-- readback quietly fell back to FRIZQT. The headings were never Orbitron at
-- all. FSDisplay-Bold.ttf is that same face pinned at wght=700 by
-- fonts/make_display_font.py, renamed because "Orbitron" is an OFL Reserved
-- Font Name and a pinned instance is a Modified Version.
Theme.FONT_ORBITRON = "Interface\\AddOns\\forever-stuwave\\Media\\Fonts\\FSDisplay-Bold.ttf"

-- Hand the engine each bundled font file as early as possible (file load), through
-- a font object nothing draws with. On a COLD client start the first SetFont on an
-- addon-bundled file can miss: the same file applies fine after /reload or a
-- relog (see the retry window above Theme.ApplyFontGeneric). Whether this preload
-- is enough is unverified on the client; it costs one font object per face and
-- the retry window is what actually guarantees the real font ends up on screen.
-- The objects are kept in a local so nothing collects them; the globals only
-- exist because CreateFont requires a name. Feature-detected and pcall'd: a
-- client without CreateFont, or one that rejects the call, must not break Theme
-- load.
local fontPreloads = {}
local function PreloadFont(name, path)
    if type(CreateFont) ~= "function" then return end
    pcall(function()
        local object = CreateFont("ForeverSTUwavePreload" .. name)
        object:SetFont(path, 12, "")
        fontPreloads[name] = object
    end)
end
PreloadFont("Mono", Theme.FONT_MONO)
PreloadFont("Display", Theme.FONT_ORBITRON)
Theme.FLAT_TEXTURE = "Interface\\Buttons\\WHITE8x8" -- flat statusbar fill, shared by every bar-style component
Theme.GLOW_EDGE_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\glow_edge.tga"
Theme.GLOW_CORNER_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\glow_corner.tga"
Theme.GLOW_CORNER_ROUND_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\glow_corner_round.tga"
-- Filled quarter-disc for the panel fill's rounded corners. Used INSTEAD of a
-- MaskTexture: CreateMaskTexture/AddMaskTexture exist on this interface-16001
-- client but do not actually clip (confirmed in-game, even with Blizzard's own
-- TempPortraitAlphaMask). Fixed-size corner pieces (not a stretched
-- rounded-rect texture) keep the fill aligned to the border/glow arcs at both
-- panel heights.
Theme.FILL_CORNER_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\fill_corner.tga"
-- Inverse of FILL_CORNER_TEXTURE: opaque outside the rounding arc, transparent
-- inside it, same top-left orientation. Used by AddCornerMask to overpaint a
-- StatusBar fill's square corners with track color, since a nine-slice fill
-- would round the FILL's own straight runs too (it's a bar, not a panel) and
-- MaskTexture does not clip on this client (see above).
Theme.ANTI_CORNER_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\anti_corner.tga"
Theme.BORDER_RAIL_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\border_rail.tga"
Theme.BORDER_CORNER_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\border_corner.tga"
-- Tiled 45-degree diagonal-stripe hatch (light gray/white on transparent),
-- UnitFrames.lua's absorb/shield overlay fill. See media/generate_hatch.py.
Theme.HATCH_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\hatch.tga"
-- Gunsight level tag icons (tools/assets/generate_level_icons.py). Crown, star and skull are white with the shape in alpha:
-- tint with SetVertexColor (COLOR_GOLD, COLOR_SILVER, COLOR_RED). The rare elite file has its colours baked in: draw it untinted.
Theme.LEVEL_CROWN_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\level_crown.tga"
Theme.LEVEL_STAR_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\level_star.tga"
Theme.LEVEL_CROWN_STAR_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\level_crown_star.tga"
Theme.LEVEL_SKULL_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\level_skull.tga"
-- The ring of the target of target plate's reticle (tools/assets/generate_reticle_ring.py): white, the shape in alpha, tinted with SetVertexColor.
Theme.RETICLE_RING_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\reticle_ring.tga"

-- NINE-SLICE chrome. One texture per element, corners drawn from it at native
-- texel resolution by the engine, straight runs stretched.
--
-- This supersedes the rails-plus-corner-quads construction above for anything
-- SMALL. That construction has no way to guarantee the rail end and the arc
-- quad meet, and at action-button size (a 4px radius on a ~22px button) they
-- did not: a pixel dump of a close-up showed two near-black pixels of the
-- button's own ground showing through the elbow, with the surviving three
-- border pixels forming a hard unantialiased staircase. Nine-slicing cannot
-- produce that seam, because there is only one quad-set and the engine emits
-- it.
--
-- SLICE_MARGIN must equal RADIUS in media/generate_slice_chrome.py, so the
-- corner slice holds exactly the arc; change the two together.
--
-- Under Theme.CHROME_CORNERS == "cut" (the default) these panel constants point at the
-- two-corner cut set instead (top-left and bottom-right chamfer 6, margin 6, glow margin
-- 10), so every SkinPanel / AddPanelChrome caller, the nameplate plate chrome, the XP
-- tooltip and the glow under BagBar / CastBars / PetCastBar gets the cut shape with no
-- caller edit. The constants resolve once, when this file LOADS (callers read them as
-- plain fields), so flipping the flag means editing the Theme.CHROME_CORNERS line near
-- the top of this file, not setting it at runtime; the composed primitives (AddRoundedFill
-- and friends) still read it per call.
-- The border is slice_cut2_border_c6 (1.0 stroke), NOT slice_cut2_outline: the outline's
-- 1.5 stroke leaks a faint line into the edge slice on a panel.
local CUT_PANEL = Theme.CHROME_CORNERS == "cut"
-- (Each constant is a self-contained single line on purpose: the headless harnesses
-- evaluate them one by one out of this file.)
Theme.SLICE_FILL_TEXTURE = Theme.CHROME_CORNERS == "cut" and "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut2_fill.tga" or "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_fill.tga"
Theme.SLICE_BUTTON_TEXTURE = Theme.CHROME_CORNERS == "cut" and "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut2_button.tga" or "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_button.tga"
Theme.SLICE_BORDER_TEXTURE = Theme.CHROME_CORNERS == "cut" and "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut2_border_c6.tga" or "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_border.tga"
Theme.SLICE_MARGIN = Theme.CHROME_CORNERS == "cut" and 6 or 5

-- Outer glow, same idea one layer out: the shape is the rounded rect inset by
-- SLICE_GLOW_PAD from the texture edge, alpha falling off outward over those
-- texels and HOLLOW inside. Drawn on a region overhanging the frame by
-- SLICE_GLOW_PAD on every side, so the shape boundary lands exactly on the
-- frame's own rounded edge.
--
-- Its margin is PAD + RADIUS, because the corner slice has to contain the arc
-- AND its halo. All three numbers live in media/generate_slice_chrome.py;
-- change them together. (Under "cut": slice_cut2_glow, margin PAD + 6 = 10.)
Theme.SLICE_GLOW_TEXTURE = Theme.CHROME_CORNERS == "cut" and "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut2_glow.tga" or "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_glow.tga"
Theme.SLICE_GLOW_PAD = 4
Theme.SLICE_GLOW_MARGIN = Theme.CHROME_CORNERS == "cut" and 10 or 9

-- Cut-corner (chamfered) outline: same nine-slice idiom as the rounded slice textures
-- above, but the corner shape baked into media/generate_cut_corner_outline.py is a
-- straight 45-degree cut instead of an arc. Locked design's "outline / cut corners"
-- backdrop -- thin stroke, hollow interior, no fill, no corner brackets, no drag-handle
-- dashes. First consumer: the pet container (Phase 2, not yet built).
--
-- SLICE_CUT_MARGIN must equal CHAMFER in generate_cut_corner_outline.py, the same
-- contract as SLICE_MARGIN/RADIUS above; change the two together. Its value (6) differs
-- from SLICE_MARGIN (5) on purpose -- the pet mockup's corner-radius family reads ~6px at
-- the design's 2560x1440 reference scale -- so it needs its own margin constant and the
-- two-call ApplyNineSlice override pattern SLICE_GLOW_MARGIN already uses below.
Theme.SLICE_CUT_OUTLINE_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut_outline.tga"
-- Solid companion to the outline: same chamfered outer shape, full coverage inside, so a
-- tinted fill sits flush under the stroke with no gap.
Theme.SLICE_CUT_FILL_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut_fill.tga"
Theme.SLICE_CUT_MARGIN = 6   -- tune alongside CHAMFER in the generator; the player will check vs the artifact

-- Two-corner cut ("cut2"): only TOP-LEFT and BOTTOM-RIGHT are chamfered, TOP-RIGHT and
-- BOTTOM-LEFT stay square. The locked pet-slot plate shape, now the look of the action,
-- pet and stance bar buttons (the four-corner set above stays BagBar's). Generated by
-- the same media/generate_cut_corner_outline.py from the same CHAMFER, so it takes the
-- SAME margin (SLICE_CUT_MARGIN); there is deliberately no separate cut2 chamfer
-- constant, so retuning CHAMFER moves both sets together.
--   SLICE_CUT2_BUTTON_TEXTURE  the action-button plate: #241640 -> #160c2b gradient baked
--                              into RGB (a gradient cannot be applied to a nine-slice at
--                              runtime without banding), tint white to keep it
--   SLICE_CUT2_FILL_TEXTURE    plain white shape, for tinted/ADD washes (hover highlight)
--   SLICE_CUT2_OUTLINE_TEXTURE thin 1 texel stroke, the action button's border weight
--   SLICE_CUT2_GLOW_TEXTURE    outer glow, hollow inside, same idiom as SLICE_GLOW_*
--   MASK_CUT2_SQUARE_TEXTURE   64x64 alpha mask for icons and the cooldown swipe; its
--                              chamfer is a FRACTION of the texture (MASK_CHAMFER_FRACTION
--                              in the generator), tuned for a ~35px icon. UNUSED while
--                              masks do not clip on this client (see AddCornerMask).
-- SLICE_CUT2_GLOW_MARGIN = pad + chamfer, the same rule as SLICE_GLOW_MARGIN; all of
-- these numbers live in the generator and move together.
Theme.SLICE_CUT2_BUTTON_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut2_button.tga"
Theme.SLICE_CUT2_FILL_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut2_fill.tga"
Theme.SLICE_CUT2_OUTLINE_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut2_outline.tga"
Theme.SLICE_CUT2_GLOW_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut2_glow.tga"
Theme.SLICE_CUT2_GLOW_PAD = 4
Theme.SLICE_CUT2_GLOW_MARGIN = Theme.SLICE_CUT2_GLOW_PAD + Theme.SLICE_CUT_MARGIN
Theme.MASK_CUT2_SQUARE_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\mask_cut2_square.tga"

-- Cast bar chevrons (media/generate_cast_chevron.py, locked look in
-- the design mockup, card H). All five are white RGB
-- with the shape in alpha, drawn POINTING RIGHT; mirror them with SetTexCoord (swap
-- the U ends) for channels and tint with SetVertexColor.
--   CAST_CHEVRON_FILL_TEXTURE     64x64, one solid chevron segment
--   CAST_CHEVRON_OUTLINE_TEXTURE  64x64, hollow stroke of the same chevron (caret core)
--   CAST_CHEVRON_GLOW_TEXTURE     128x128, soft halo of the outline for ADD blend, tinted
--                                 cyan. The chevron box sits centred, so there are
--                                 CAST_CHEVRON_GLOW_PAD (32) texels of halo on every side:
--                                 draw it (1 + 2 * CAST_CHEVRON_GLOW_PAD_FRACTION) = 2x the
--                                 chevron's on-screen size, centred on it.
--   CAST_CHEVRON_BURST_TEXTURE    128x128, solid chevron plus soft glow edge (lock-in
--                                 burst glyph), same centred box and pad as the glow
--   CAST_CHEVRON_STRIP_TEXTURE    32x16, 2 chevrons, tiles seamlessly (secret-timing
--                                 fallback: StatusBar fill texture with SetHorizTile).
--                                 SetHorizTile repeats it at CAST_CHEVRON_STRIP_TILE_W
--                                 pixels; the strip uses a fatter arm than the segments
--                                 (see the generator), so it is a fallback look.
-- Geometry: a chevron is h tall and h wide (ASPECT 1), 45 degree arms. The gap between
-- neighbouring chevrons is 3 of an 18 high player run (1/6); the pet run uses 2 of 10.
Theme.CAST_CHEVRON_FILL_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\cast_chevron_fill.tga"
Theme.CAST_CHEVRON_OUTLINE_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\cast_chevron_outline.tga"
Theme.CAST_CHEVRON_GLOW_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\cast_chevron_glow.tga"
Theme.CAST_CHEVRON_BURST_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\cast_chevron_burst.tga"
Theme.CAST_CHEVRON_STRIP_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\cast_chevron_strip.tga"
Theme.CAST_CHEVRON_ASPECT = 1                  -- chevron width / height
Theme.CAST_CHEVRON_GAP_FRACTION = 1 / 6        -- gap between chevrons / chevron width (player run)
Theme.CAST_CHEVRON_GLOW_PAD = 32               -- texels of halo around the 64 texel chevron box
Theme.CAST_CHEVRON_GLOW_PAD_FRACTION = 0.5     -- the same pad as a fraction of the chevron box
Theme.CAST_CHEVRON_STRIP_TILE_W = 32           -- strip texture width in pixels (SetHorizTile period)
Theme.CAST_CHEVRON_STRIP_TILE_H = 16

-------------------------------------------------------------------------------
-- Per theme textures (Core/ThemeTokens.lua fills these in; Synthwave never touches them)
-------------------------------------------------------------------------------

-- The fill of a health or power bar. Synthwave's is the flat white the bar colour tints; a theme with its own (planks, shards,
-- a heat ramp) swaps the path and says whether the engine tiles it (SetHorizTile) or stretches it over the bar.
Theme.BAR_FILL_TEXTURE = Theme.FLAT_TEXTURE
Theme.BAR_FILL_TILE = false
-- A bar look every bar wears unless its frame picked its own ("theme" is each theme's own fill; the others are the names
-- FrameHelpers.SetBarLook takes).
Theme.barLook = "theme"
-- { [file name under Media/Textures] = themed path }: a theme that bakes its own chrome sets it, nil otherwise.
Theme.texMap = nil
local TEX_PREFIX = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
-- The named textures a module asks for, each the Theme field that holds today's file (a themed path once a theme swapped it).
Theme.TEX_SLOTS = {
    barFill = "BAR_FILL_TEXTURE", panelFill = "SLICE_FILL_TEXTURE", panelButton = "SLICE_BUTTON_TEXTURE",
    panelBorder = "SLICE_BORDER_TEXTURE", panelGlow = "SLICE_GLOW_TEXTURE", plateFill = "SLICE_CUT2_FILL_TEXTURE",
    plateButton = "SLICE_CUT2_BUTTON_TEXTURE", plateOutline = "SLICE_CUT2_OUTLINE_TEXTURE",
    plateGlow = "SLICE_CUT2_GLOW_TEXTURE", castFill = "CAST_CHEVRON_FILL_TEXTURE",
    castOutline = "CAST_CHEVRON_OUTLINE_TEXTURE", castGlow = "CAST_CHEVRON_GLOW_TEXTURE",
    castBurst = "CAST_CHEVRON_BURST_TEXTURE", castStrip = "CAST_CHEVRON_STRIP_TEXTURE",
}

-- Theme.Tex("barFill" | "panelFill" | ...) is the texture of that slot for the picked theme; Theme.Tex(path) is a Media
-- texture path with the picked theme's file in its place when the theme baked one under the same name, else the path as it was.
-- Synthwave answers today's exact files either way.
function Theme.Tex(key)
    local field = Theme.TEX_SLOTS[key]
    if field then return Theme[field] end
    local map = Theme.texMap
    if map and type(key) == "string" and key:sub(1, #TEX_PREFIX) == TEX_PREFIX then
        local hit = map[key:sub(#TEX_PREFIX + 1)]
        if hit then return hit end
    end
    return key
end

-- The chrome of the picked theme as one table: its shape and the nine-slice set with the margins that go with it.
function Theme.Chrome()
    local look = Theme.look
    return {
        shape = look and look.shape and look.shape.kind or "cut",
        look = look,
        fill = Theme.SLICE_FILL_TEXTURE, button = Theme.SLICE_BUTTON_TEXTURE, border = Theme.SLICE_BORDER_TEXTURE,
        glow = Theme.SLICE_GLOW_TEXTURE, margin = Theme.SLICE_MARGIN, glowPad = Theme.SLICE_GLOW_PAD,
        glowMargin = Theme.SLICE_GLOW_MARGIN, barFill = Theme.BAR_FILL_TEXTURE, barFillTile = Theme.BAR_FILL_TILE,
        castStrip = Theme.CAST_CHEVRON_STRIP_TEXTURE,
    }
end

-- Shared with Chat.lua's terminal scrim: a 4x4 tiling texture, one dark row
-- over transparent. Tiled, never stretched -- stretching it resamples the row
-- into grey mush at any size the panel happens to be.
Theme.SCANLINE_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\scanline.tga"
Theme.SCANLINE_ALPHA = 0.25   -- lower than the chat terminal's .4: a panel is
                              -- something you read, not something you glance at
-- What the picked theme keeps lit (Core/ThemeTokens.lua replaces this table at load, before any module builds). The
-- defaults here are the Synthwave look with everything on, so a read is never nil. A module that draws a glow, a scanline or
-- a decorative animation asks Theme.FxOn("glow" | "scan" | "caret" | ...) and draws nothing when it answers false;
-- Theme.minimal is true for Minimalist (and a custom set based on it), which keeps none of them.
Theme.minimal = false
Theme.fx = { glow = true, scan = true, anim = true, caret = true, march = true, glint = true, blink = true }
function Theme.FxOn(name)
    local fx = Theme.fx
    return fx ~= nil and fx[name] == true
end
-- An alpha a module draws a decorative piece at, answered through the theme: zero when the effect is off (Minimalist, or its
-- switch), the same value when it is on. "scan" also follows the theme's own scanline strength (SCANLINE_ALPHA over the
-- Synthwave .25, exactly 1 there). Synthwave returns `a` untouched, so the default look is identical.
local SYNTH_SCAN_ALPHA = 0.25
function Theme.FxA(name, a)
    if not Theme.FxOn(name) then return 0 end
    if name == "scan" and Theme.SCANLINE_ALPHA ~= SYNTH_SCAN_ALPHA then return a * (Theme.SCANLINE_ALPHA / SYNTH_SCAN_ALPHA) end
    return a
end
Theme.PANEL_HEADER_H = 18     -- terminal title band, sized to the mono 10pt label

-- Both methods were confirmed present on this client (interface 16001) by live
-- check, along with Enum.UITextureSliceMode.Stretched == 0 -- feature-detected
-- anyway, so a client without them degrades to a plain stretched rounded rect
-- (slightly soft corners) rather than erroring.
--
-- Warned once per session, not once per texture: a client missing this API
-- fails identically on every call, so repeating the message would just be
-- noise. Mirrors the warnedFontPaths pattern later in this file.
local warnedNoSliceMargins = false

function Theme.ApplyNineSlice(texture, margin)
    if not (texture and texture.SetTextureSliceMargins) then
        if not warnedNoSliceMargins then
            warnedNoSliceMargins = true
            local msg = "|cffff4488Forever STUwave|r: SetTextureSliceMargins unavailable, degrading " ..
                "nine-slice chrome to a stretched rounded rect"
            FS.LogDegradeOnce("nilslicemargins", msg)
        end
        return false
    end
    margin = margin or Theme.SLICE_MARGIN
    texture:SetTextureSliceMargins(margin, margin, margin, margin)
    if texture.SetTextureSliceMode and Enum and Enum.UITextureSliceMode then
        texture:SetTextureSliceMode(Enum.UITextureSliceMode.Stretched)
    end
    return true
end

-- One nine-sliced texture covering `frame`, at the given draw layer/sublevel.
-- `path` picks which of the three above; `color` tints it (the button texture
-- carries its own baked gradient, so tint it white to keep that).
function Theme.AddSliceTexture(frame, path, color, layer, sublevel, inset)
    local texture = frame:CreateTexture(nil, layer or "BACKGROUND", nil, sublevel)
    -- a mixed theme's button face: the plain fill in its own colour (Theme.buttonTint, set by Core/ThemeTokens.lua)
    local tint = Theme.buttonTint
    if tint and type(path) == "string" and path:find("slice_cut2_button", 1, true) then
        color = { tint[1], tint[2], tint[3], color and color[4] or 1 }
    end
    if Theme.Tex then path = Theme.Tex(path) end
    texture:SetTexture(path)
    Theme.ApplyNineSlice(texture)
    inset = inset or 0
    texture:SetPoint("TOPLEFT", frame, "TOPLEFT", inset, -inset)
    texture:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -inset, inset)
    if color then
        texture:SetVertexColor(color[1], color[2], color[3], color[4] or 1)
    end
    return texture
end

-- Applies the cut-corner outline primitive (see SLICE_CUT_OUTLINE_TEXTURE above) to
-- `frame`: a thin cyan stroke with chamfered corners, no fill. Default color is
-- Theme.COLOR_POWER per the locked design ("outline = thin cyan border"). Stroke
-- thickness is baked into the texture at generation time (THICKNESS in
-- generate_cut_corner_outline.py), not a runtime parameter -- the same tradeoff
-- AddSliceTexture's own border ring (slice_border.tga) already makes, since a nine-slice
-- alpha shape can't be rescaled at runtime without redrawing it. Returns the texture
-- handle so a caller can retint it later via SetVertexColor.
function Theme.AddCutCornerOutline(frame, color, layer, sublevel, inset)
    color = color or Theme.COLOR_POWER
    local texture = Theme.AddSliceTexture(frame, Theme.SLICE_CUT_OUTLINE_TEXTURE, color, layer or "BORDER", sublevel, inset)
    Theme.ApplyNineSlice(texture, Theme.SLICE_CUT_MARGIN)
    return texture
end

-- One nine-sliced texture of the two-corner cut set (SLICE_CUT2_*) covering `frame`:
-- AddSliceTexture with the chamfer margin, since the default rounded margin (5) would
-- slice the 6 texel chamfer wrongly. `path` is one of the SLICE_CUT2_*_TEXTURE
-- constants, `color` tints it.
-- A glow region the picked theme does not draw (Minimalist, or its Glow switch off): hidden, and its setters keep it hidden, so
-- a module that later colours, fades or shows it per state cannot bring it back. A region seen with the glow on is returned
-- untouched, which is every Synthwave call. Plain regions only (a Texture is never protected), so it is legal in combat.
function Theme.MuteGlow(tex)
    if not tex or Theme.FxOn("glow") or tex.fsGlowMuted then return tex end
    tex.fsGlowMuted = true
    local setColor, setAlpha = tex.SetVertexColor, tex.SetAlpha
    if tex.SetVertexColor then tex.SetVertexColor = function(self, r, g, b) setColor(self, r, g, b, 0) end end
    if tex.SetAlpha then tex.SetAlpha = function(self) setAlpha(self, 0) end end
    if tex.Show then tex.Show = function() end end
    if tex.SetShown then tex.SetShown = function() end end
    if tex.Hide then tex:Hide() end
    return tex
end

-- MuteGlow for a piece that only Minimalist drops: the heal marker, a rail tip, a dispel halo. A glowless theme such as Viking
-- or Runestone, and a theme with its glow switch off, keep the piece as they always drew it (those pieces carry a state cue
-- there); Minimalist keeps the state in its flat edge and fill instead.
function Theme.MuteMinimal(tex)
    if not Theme.minimal then return tex end
    return Theme.MuteGlow(tex)
end

-- A colour a module wrote out as numbers at file scope (its own copy of a Synthwave token). The swap runs at ADDON_LOADED,
-- after every file has run, so a copy would keep Synthwave's values; a bound copy is listed here and written in place with the
-- token's rgb at the swap (its own alpha kept). Synthwave rewrites nothing, so the default is exact. Returns the table, so it
-- reads `local RAIL = Bind({ 0.133, 0.878, 1, 0.8 }, "COLOR_POWER")`.
Theme.bound = {}
-- A file that loads before this one (Nameplates) queues its tables on FS.themeBindQueue; they join the list here.
for _, entry in ipairs(FS.themeBindQueue or {}) do Theme.bound[#Theme.bound + 1] = entry end
function Theme.Bind(tbl, token)
    Theme.bound[#Theme.bound + 1] = { tbl, token }
    return tbl
end
-- A colour that is a MIX of tokens (a plate gradient, a dimmed glyph) cannot be bound to one. Its module registers a function
-- that rewrites its own tables in place from the picked tokens; RebindColors runs it after the bound tables are written, for a
-- picked theme only. Synthwave never runs RebindColors, so the default keeps the literals the module holds. A function that
-- throws is reported and skipped, so one bad site cannot stop the swap.
Theme.rebindHooks = {}
function Theme.OnRebind(fn)
    if type(fn) == "function" then Theme.rebindHooks[#Theme.rebindHooks + 1] = fn end
end
-- r, g, b of `a` mixed toward `b` by t (0 is a, 1 is b); both are { r, g, b } tables.
function Theme.MixRgb(a, b, t)
    return a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t
end
function Theme.RebindColors()
    for _, entry in ipairs(Theme.bound) do
        local src = Theme[entry[2]]
        if type(src) == "table" then entry[1][1], entry[1][2], entry[1][3] = src[1], src[2], src[3] end
    end
    for _, fn in ipairs(Theme.rebindHooks) do
        local ok, err = pcall(fn)
        if not ok and FS.Layout and FS.Layout.ForwardError then FS.Layout.ForwardError(err) end
    end
end

-- The Gunsight panel scrim (the pet and deck fills, the totem piece ground) is a dark violet; a picked theme wants its own dark.
-- Bound to the bar track, its alpha kept; Synthwave keeps #0d0620.
Theme.Bind(Theme.COLOR_HUD_SCRIM, "COLOR_BAR_TRACK")
Theme.Bind(Theme.COLOR_BUTTON_INK, "COLOR_BAR_TRACK")   -- the close and text button face follows the picked theme
-- The empty and Common bag slot ring (#5b2d9e, also item quality Common) is a dark violet so the quality rings read apart from it;
-- a picked theme wants its own dark edge there. The quality colours above Common (Epic included) are item identity and stay.
Theme.Bind(Theme.COLOR_BAG_RING, "COLOR_BAR_BORDER")

-- A decorative animation group the picked theme does not play (the same flags FxOn answers): Play does nothing, so the region
-- rests at its static alpha. A group seen with its effect on is returned untouched, which is every Synthwave call. Functional
-- pulses (low health, an alert, a spell ready) must not go through this.
function Theme.MuteAnim(group, name)
    if not group or Theme.FxOn(name) then return group end
    group.Play = function() end
    group.Restart = function() end
    if group.Stop then group:Stop() end
    return group
end

function Theme.AddCut2Texture(frame, path, color, layer, sublevel, inset)
    local texture = Theme.AddSliceTexture(frame, path, color, layer, sublevel, inset)
    local margin = Theme.SLICE_CUT_MARGIN
    -- a stroke ring keeps the whole corner of a wide theme's art (Theme.RingMargin); the fill, button and glow files do not need it
    if type(path) == "string" and (path:find("slice_cut2_outline", 1, true) or path:find("slice_cut2_border", 1, true)) then
        margin = Theme.RingMargin(margin)
    end
    Theme.ApplyNineSlice(texture, margin)
    if path == Theme.SLICE_CUT2_GLOW_TEXTURE and Theme.MuteGlow then Theme.MuteGlow(texture) end
    return texture
end

-- The plate of an LED readout well (the mana regen and ammo tabs): `wellTexture` is the baked violet gradient, drawn white for
-- Synthwave exactly as before. A gradient cannot be re-tinted, so a picked theme draws its own two corner fill (its shape, the
-- one the rim next to it is cut to) flat in its plate colour instead.
function Theme.AddWellPlate(frame, wellTexture, layer, sublevel)
    local id = Theme.themeId
    if id == nil or id == "synth" then
        return Theme.AddCut2Texture(frame, wellTexture, { 1, 1, 1, 1 }, layer, sublevel)
    end
    local bg = Theme.COLOR_BG
    return Theme.AddCut2Texture(frame, Theme.SLICE_CUT2_FILL_TEXTURE, { bg[1], bg[2], bg[3], bg[4] or 1 }, layer, sublevel)
end

-------------------------------------------------------------------------------
-- Secret-value guard
-------------------------------------------------------------------------------

-- Secret values: tainted addon code may store/pass secret values to
-- whitelisted engine setters, but may not compare, do arithmetic on, index,
-- or boolean-test them. Shared here so UnitFrames/PartyFrames/CastBars need
-- only one feature-detected check instead of duplicating it per file.
local HAS_ISSECRETVALUE = type(issecretvalue) == "function"
function FS.IsSecret(v)
    return HAS_ISSECRETVALUE and issecretvalue(v)
end

-- True while the player has a target. The one rule every Gunsight visibility layer shares (tape, boxes,
-- dots, horizon): a secret UnitExists answer, or a client without UnitExists, reads as "has one" so the
-- piece stays shown; the answer goes to FS.IsSecret before anything else touches it, never truth-tested.
function FS.HasTarget()
    if type(UnitExists) ~= "function" then return true end
    local exists = UnitExists("target")
    if FS.IsSecret(exists) then return true end
    return exists and true or false
end

-- Target side preview (the /fsconfig hover on a Gunsight target row). While it is on, the NON-SECURE Gunsight gates (the
-- target tape, info box, areas and horizon, all through FS.GateTarget) read "has a target" so the real pieces draw at their
-- seats, with the sample below standing in for the unit's readings. FS.HasTarget itself never reads it (the protected
-- target of target button and everything secure keep the real answer). It cannot be turned on in combat, and combat
-- starting turns it off. Each gate registers its re-read with FS.OnTargetGate.
local targetPreview = false
local gateFns = {}
local previewWatch
FS.TARGET_SAMPLE = { name = "Hans Gruber", level = "22", hp = 7200, hpMax = 10000, mp = 3200, mpMax = 5000 }

function FS.OnTargetGate(fn)
    if type(fn) == "function" then gateFns[#gateFns + 1] = fn end
end

function FS.TargetPreviewOn()
    return targetPreview
end

-- True when the player has a target, or the preview is up: the answer for a gate that is not secure.
function FS.GateTarget()
    return targetPreview or FS.HasTarget()
end

-- True when the readings should be the sample (preview up and no real target).
function FS.TargetSampleOn()
    if not targetPreview then return false end
    if type(UnitExists) ~= "function" then return true end
    local exists = UnitExists("target")
    if FS.IsSecret(exists) then return false end
    return not exists
end

function FS.SetTargetPreview(on)
    on = on == true
    if on == targetPreview then return true end
    if on and type(InCombatLockdown) == "function" and InCombatLockdown() then return false end
    targetPreview = on
    if on and not previewWatch and type(CreateFrame) == "function" then
        -- made on first use (not at load): combat starting turns the preview off
        previewWatch = CreateFrame("Frame")
        if previewWatch.RegisterEvent then pcall(previewWatch.RegisterEvent, previewWatch, "PLAYER_REGEN_DISABLED") end
        previewWatch:SetScript("OnEvent", function() FS.SetTargetPreview(false) end)
    end
    for _, fn in ipairs(gateFns) do pcall(fn) end
    return true
end


-- true or false from a PLAIN answer of a unit predicate, nil when it cannot be read: a missing API, a throw,
-- a secret (checked before anything else touches it) or an odd type. The legacy forms read 1 as true, nil as false.
local function PlainFlag(fn, ...)
    if type(fn) ~= "function" then return nil end
    local ok, v = pcall(fn, ...)
    if not ok then return nil end
    if FS.IsSecret(v) then return nil end
    if v == nil then return false end
    if type(v) == "boolean" then return v end
    if type(v) == "number" then return v ~= 0 end
    return nil
end

-- Can a DoT of ours be on the target? The rule the DoT scale (GunsightDots) and the horizon's dot segment
-- (GunsightFrame) share. No target, a dead one (UnitIsDeadOrGhost, so an enemy ghost counts) and an
-- unattackable one (a friendly NPC) say no; anything unreadable says yes, so a piece is never hidden on a guess.
-- HudLogic keeps its own HasAttackableTarget on purpose, see the comment there.
function FS.TargetTakesDots()
    if targetPreview then return true end
    if not FS.HasTarget() then return false end
    if PlainFlag(UnitIsDeadOrGhost, "target") == true then return false end
    if PlainFlag(UnitCanAttack, "player", "target") == false then return false end
    return true
end

-- Aura reads are refused outright -- not handed back secret, REFUSED with an
-- error -- while addon-tainted code runs under combat lockdown. Gated on
-- InCombatLockdown specifically, not on being in combat: measured across a
-- fight, auras read fine at the combat-start instant (already
-- UnitAffectingCombat, not yet locked down) and again the moment lockdown
-- cleared, and were refused throughout the middle.
--
-- Callers MUST check this before scanning. A refused pcall still builds its
-- refusal string, and that is not free: the player's FS MEM readout climbed to
-- 9.2M in a single session, which is ~30 of those long messages a second from
-- five party rows scanning on a ticker. Skipping the scan and holding the last
-- known display costs nothing and shows the same thing.
--
-- Fails closed: readable only when lockdown is off AND the client does not say auras
-- are secret. C_Secrets.ShouldAurasBeSecret() can still answer true for a moment after
-- lockdown ends, and a refused read is the expensive thing to avoid, so that answer
-- holds the gate shut. A throw, a secret or any non-boolean answer also reads as not
-- readable. Only a client without the API is decided by the lockdown test alone. Same
-- rule as HudLogic.lua's AurasReadable. (The Buffs row no longer depends on this gate to
-- SHOW auras: the engine's AuraContainer draws them in combat, and the gate only guards
-- the out-of-combat snapshot reads and the legacy rows.)
function FS.AurasReadable()
    if InCombatLockdown() then return false end
    local api = C_Secrets and C_Secrets.ShouldAurasBeSecret
    if type(api) ~= "function" then return true end
    local ok, secret = pcall(api)
    if not ok or FS.IsSecret(secret) or type(secret) ~= "boolean" then return false end
    return secret == false
end

-- FS.AurasReadable can still answer "secret" for a moment after PLAYER_REGEN_ENABLED, so a
-- module that refreshes once at regen can find the gate shut and stay stale until some later
-- aura change. FS.OnAurasReadable(fn) is the shared fix: when reads were NOT possible at regen,
-- one chain looks again a few times (AURAS_RETRY_DELAY apart, at most AURAS_RETRY_LIMIT) and
-- runs every registered fn once the first time they are. Readable at regen: nothing runs,
-- the modules' own regen refresh has already read. A newer regen retires an older chain
-- (generation check); combat starting again just burns the remaining attempts, since the gate
-- stays shut in lockdown. A throwing fn goes to the error handler and does not stop the rest.
do
    local AURAS_RETRY_DELAY = 0.5
    local AURAS_RETRY_LIMIT = 3
    local callbacks = {}
    local generation = 0
    local regenFrame

    local function RunCallbacks()
        for i = 1, #callbacks do
            local ok, err = pcall(callbacks[i])
            if not ok and type(geterrorhandler) == "function" then
                geterrorhandler()(err)
            end
        end
    end

    local function Retry(attempt, forGeneration)
        if type(C_Timer) ~= "table" or type(C_Timer.After) ~= "function" then return end
        C_Timer.After(AURAS_RETRY_DELAY, function()
            if forGeneration ~= generation then return end
            local ok, readable = pcall(FS.AurasReadable)
            if ok and readable then
                RunCallbacks()
            elseif attempt < AURAS_RETRY_LIMIT then
                Retry(attempt + 1, forGeneration)
            end
        end)
    end

    function FS.OnAurasReadable(fn)
        callbacks[#callbacks + 1] = fn
        if regenFrame then return end
        regenFrame = CreateFrame("Frame")
        regenFrame:RegisterEvent("PLAYER_REGEN_ENABLED")
        regenFrame:SetScript("OnEvent", function()
            generation = generation + 1
            local ok, readable = pcall(FS.AurasReadable)
            if not (ok and readable) then Retry(1, generation) end
        end)
    end
end
-- END aura readiness
-- ^ buffs-harness.py loads the block from `function FS.AurasReadable()` to this marker as TEXT,
-- found by those two anchors (the nameplate and partyframes harnesses mock it instead). Keep both
-- anchors in place and the block self-contained (it may use only FS and engine globals).

-------------------------------------------------------------------------------
-- Parchment text
-------------------------------------------------------------------------------

-- Blizzard's panel text is DARK ON PURPOSE: gossip, quest text, books and mail
-- are drawn on a light parchment background, so their font objects are black or
-- near-black. StripBlizzardChrome hides that parchment and SkinPanel puts a
-- near-black panel behind it instead, which leaves the text unreadable --
-- Player, 2026-09-22, on an innkeeper: "dialogue for the inkeeper is blanked
-- out but the icons" render fine. Icons are textures and survive; the text is
-- still there, just black on black.
--
-- Retinting the shared FONT OBJECT rather than walking FontStrings is the
-- robust half of this. A FontString inherits its object's colour, so one write
-- covers every panel using it AND survives Blizzard repopulating the text,
-- which a one-shot sweep over existing FontStrings does not.
Theme.COLOR_TEXT_PARCHMENT = { 0.749, 0.914, 0.839 } -- #bfe9d6, the terminal body colour

-- Candidates read off the 16001 globals dump (every `widget:Font` whose name
-- mentions black / quest / itemtext / mail), NOT invented. A name that does not
-- exist is skipped, so this list is safe to carry across clients.
local PARCHMENT_FONTS = {
    "GameFontBlack", "GameFontBlackMedium", "GameFontBlackSmall",
    "GameFontBlackSmall2", "GameFontBlackTiny", "GameFontBlackTiny2",
    "GameFontNormalHugeBlack",
    "ItemTextFontNormal", "MailFont_Large", "MailTextFontNormal",
    "InvoiceTextFontNormal", "InvoiceFont_Med", "InvoiceFont_Small",
    "InvoiceTextFontSmall", "GameFontDarkGraySmall",
    "QuestFont", "QuestFontLeft", "QuestFontNormalSmall",
    "QuestFontNormalLarge", "QuestFontNormalHuge", "QuestFontHighlightHuge",
    "QuestFont_30", "QuestFont_39", "QuestFont_Large", "QuestFont_Huge",
    "QuestFont_Enormous", "QuestFont_Super_Huge",
    "QuestFont_Shadow_Small", "QuestFont_Shadow_Huge",
    "QuestFont_Shadow_Enormous", "QuestFont_Shadow_Super_Huge",
    "QuestMapRewardsFont", "QuestTitleFont", "QuestTitleFontBlackShadow",
    "QuestDifficulty_Header", "QuestDifficulty_Standard",
}

-- Perceived brightness. Only genuinely DARK objects are retinted, so anything
-- Blizzard already ships light (a highlight, a difficulty colour) is left as it
-- is rather than flattened into one colour. This also makes the whole pass
-- idempotent for free: a retinted object is no longer dark.
local function Luma(r, g, b)
    return 0.2126 * (r or 0) + 0.7152 * (g or 0) + 0.0722 * (b or 0)
end

local DARK_TEXT_LUMA = 0.35

-- Luma alone misreads a saturated state color as dark: RED_FONT_COLOR
-- (1, .125, .125) has luma ~0.31, below DARK_TEXT_LUMA, so a caller gating on
-- luma alone would permanently overwrite "can't learn"/"can't afford" red
-- with mint on every repaint (a hooked retint re-asserts on every SetTextColor
-- call, so this isn't a one-time miscolor -- it never lets the red back in).
-- Genuine dark parchment ink (black, Blizzard's 0.2 gray, QuestFont-style dark
-- brown) has every channel low; a state color always has at least one bright
-- channel, so this also requires the brightest channel to be under 0.5.
local function IsDarkText(r, g, b)
    return Luma(r, g, b) < DARK_TEXT_LUMA and math.max(r or 0, g or 0, b or 0) < 0.5
end

-- Exported for PanelSkins.lua's panel-guts retint helper (RetintDarkText),
-- which needs this file's own dark-text gate outside its own chunk; local
-- aliases above are kept so LightenParchmentFonts/RestoreParchmentFonts below
-- are unchanged.
Theme.Luma = Luma
Theme.DARK_TEXT_LUMA = DARK_TEXT_LUMA
Theme.IsDarkText = IsDarkText

Theme.parchmentFontsRetinted = Theme.parchmentFontsRetinted or {}

function Theme.LightenParchmentFonts()
    local c = Theme.COLOR_TEXT_PARCHMENT
    local done = Theme.parchmentFontsRetinted

    for _, name in ipairs(PARCHMENT_FONTS) do
        local font = _G[name]
        if font and not done[name] and font.GetTextColor and font.SetTextColor then
            local ok, r, g, b = pcall(font.GetTextColor, font)
            if ok and r and IsDarkText(r, g, b) then
                -- Record what it was, so this is reversible without a /reload.
                done[name] = { r, g, b }
                pcall(font.SetTextColor, font, c[1], c[2], c[3])
            end
        end
    end
end

function Theme.RestoreParchmentFonts()
    for name, rgb in pairs(Theme.parchmentFontsRetinted) do
        local font = _G[name]
        if font and font.SetTextColor then
            pcall(font.SetTextColor, font, rgb[1], rgb[2], rgb[3])
        end
    end
    Theme.parchmentFontsRetinted = {}
end

-------------------------------------------------------------------------------
-- Font application
-------------------------------------------------------------------------------

-- Paths already reported as failed, so the warning below prints once per font
-- rather than once per fontstring per update pass.
local warnedFontPaths = {}

-- Compares two font paths tolerantly: the client may hand back a different
-- slash style or case than the one we passed in, and a false mismatch here
-- would trigger the fallback on a perfectly good font.
local function SameFontPath(a, b)
    if not a or not b then return false end
    a = tostring(a):lower():gsub("/", "\\")
    b = tostring(b):lower():gsub("/", "\\")
    return a == b
end

-- Exported for Diagnostics.lua's /fsfont: a separate .lua file is a separate
-- chunk and cannot see this local, only a FS.Theme.* table field.
Theme.SameFontPath = SameFontPath

-- Fontstrings whose bundled font did not read back, waiting for a retry. Keyed by
-- the fontstring (weak, so a discarded one is not kept alive) and holding the
-- LAST style asked for, so a later ApplyFontGeneric on the same fontstring
-- replaces the entry instead of being overridden by a stale retry.
local pendingFonts = setmetatable({}, { __mode = "k" })
local fontRetry = { started = false, sawWorld = false, timerDone = false, settled = false }

local function WarnFontFailed(path, keptFace)
    if warnedFontPaths[path] then return end
    warnedFontPaths[path] = true
    -- A real failure. Say so: the silent version of this fallback cost a
    -- full in-game verification cycle by making a failure look like it worked.
    local outcome = keptFace and "keeping the current font" or "using fallback"
    local msg = "|cffff4488Forever STUwave|r: SetFont failed for " .. tostring(path) .. ", " .. outcome
    if DEFAULT_CHAT_FRAME and DEFAULT_CHAT_FRAME.AddMessage then
        DEFAULT_CHAT_FRAME:AddMessage(msg)
    else
        print(msg)
    end
end

local function ApplyFallbackFont(fontString, size, flags)
    local defaultFont, defaultSize
    if GameFontNormal and GameFontNormal.GetFont then defaultFont, defaultSize = GameFontNormal:GetFont() end
    fontString:SetFont(defaultFont or "Fonts\\FRIZQT__.TTF", size or defaultSize, flags)
end

-- Do NOT branch on SetFont's return value. It is a boolean on a FontString
-- but a FontInstance FRAME (e.g. ChatFrame1) returns nothing at all, so
-- `if not ok` fired on a SUCCESSFUL call and the fallback overwrote
-- our font with FRIZQT. Measured on interface 16001: chat went ARIALN ->
-- FRIZQT and never to Mononoki because of exactly this. Read it back
-- instead, which is true for every widget type.
local function FontReadsBack(fontString, path)
    local applied = fontString.GetFont and fontString:GetFont()
    return SameFontPath(applied, path)
end

local fontEvents -- the listener frame; made at Theme load, below

local function CloseFontEvents()
    if fontEvents then
        fontEvents:UnregisterEvent("PLAYER_LOGIN")
        fontEvents:UnregisterEvent("PLAYER_ENTERING_WORLD")
    end
end

-- Listeners told when a retry puts a bundled font on a fontstring that missed it (a cold start): a module that measured its
-- text in the fallback face fits it again. Each runs under pcall, so one cannot stop the retry or the others.
local fontLandedListeners = {}

function Theme.OnFontLanded(fn)
    if type(fn) == "function" then fontLandedListeners[#fontLandedListeners + 1] = fn end
end

local function RetryOneFont(fontString, pending, finalPass)
    fontString:SetFont(pending.path, pending.size, pending.flags)
    if FontReadsBack(fontString, pending.path) then
        pendingFonts[fontString] = nil
        for _, fn in ipairs(fontLandedListeners) do pcall(fn, fontString) end
        return
    end
    if not pending.keepFace then ApplyFallbackFont(fontString, pending.size, pending.flags) end
    if finalPass then
        pendingFonts[fontString] = nil
        WarnFontFailed(pending.path, pending.keepFace)
    end
end

-- Retry the fontstrings that missed. Until the window closes, a miss keeps the
-- fallback (so text stays drawable) and stays queued; on the final pass a
-- fontstring that still misses is a genuine failure: warn, once per path.
-- Each entry runs under pcall so one hostile fontstring cannot skip the rest or
-- the settled bookkeeping. The keys are snapshotted first because a SetFont hook
-- may call ApplyFontGeneric, which adds a key to pendingFonts, and adding a key
-- during pairs() is undefined in Lua 5.1; a plain-Lua test cannot catch that, so
-- the snapshot stays on this comment's authority. On the final pass `settled` is
-- set BEFORE the loop: anything a hook queues meanwhile then opens a
-- window of its own in SetFontChecked, instead of landing in a queue that is
-- never retried again.
local function RetryPendingFonts()
    -- Not in combat: a fontstring of a secure frame cannot take a font write there, and the pcall below would read that as a
    -- genuine miss. The pass waits for PLAYER_REGEN_ENABLED, with the window (its flags and events) left as it is.
    if fontEvents and InCombatLockdown and InCombatLockdown() then
        fontEvents:RegisterEvent("PLAYER_REGEN_ENABLED")
        return
    end
    local finalPass = fontRetry.sawWorld and fontRetry.timerDone
    if finalPass then fontRetry.settled = true end
    local snapshot = {}
    for fontString in pairs(pendingFonts) do snapshot[#snapshot + 1] = fontString end
    for _, fontString in ipairs(snapshot) do
        local pending = pendingFonts[fontString]
        if pending and not pcall(RetryOneFont, fontString, pending, finalPass) and finalPass then
            pendingFonts[fontString] = nil
            WarnFontFailed(pending.path, pending.keepFace)
        end
    end
    if finalPass then CloseFontEvents() end
end

-- Opens the retry window on the first miss; healthy fonts never get here, so a
-- good start queues no timer. A cold-start miss on a bundled font has been
-- reported to clear later in the session and not to be fixed by waiting for
-- any single login event, so retry at PLAYER_LOGIN, at PLAYER_ENTERING_WORLD
-- and on timers, and call the font failed only once BOTH the world has been
-- entered and the last timer has run (a long loading screen must not end the
-- window early). IsLoggedIn() is no stand-in for "in the world": it is true
-- from PLAYER_LOGIN, before PLAYER_ENTERING_WORLD. fontRetry.sawWorld is set
-- by the listener below, which has been registered since Theme load, so a
-- window opened after the world was entered already knows it.
local function OpenFontRetryWindow()
    if fontRetry.started then return end
    fontRetry.started = true
    fontRetry.timerDone = not (C_Timer and C_Timer.After)
    if C_Timer and C_Timer.After then
        C_Timer.After(0, RetryPendingFonts)
        C_Timer.After(2, RetryPendingFonts)
        C_Timer.After(5, function()
            fontRetry.timerDone = true
            RetryPendingFonts()
        end)
    end
end

-- Registered at file load, not on the first miss: a miss made inside the
-- PLAYER_LOGIN dispatch could not be sure to receive that same event if it
-- registered then, and it is the only way to learn the world was entered before
-- any miss happened. With nothing queued it drops its events at the first world
-- entry (sawWorld stays recorded), so a clean start leaves no listener behind.
if type(CreateFrame) == "function" then
    fontEvents = CreateFrame("Frame")
    fontEvents:RegisterEvent("PLAYER_LOGIN")
    fontEvents:RegisterEvent("PLAYER_ENTERING_WORLD")
    fontEvents:SetScript("OnEvent", function(_, event)
        if event == "PLAYER_REGEN_ENABLED" then
            fontEvents:UnregisterEvent("PLAYER_REGEN_ENABLED")
            if fontRetry.started then RetryPendingFonts() end
            return
        end
        if event == "PLAYER_ENTERING_WORLD" then fontRetry.sawWorld = true end
        if fontRetry.started then
            RetryPendingFonts()
        elseif fontRetry.sawWorld then
            CloseFontEvents()
        end
    end)
end

-- SetFont + readback + the cold-start retry, for any font owner (FontString or
-- Font object). Returns true when the font took at once. On a miss the owner
-- wears the default font while it waits (text stays drawable), unless keepFace:
-- then it keeps whatever face it already had, which suits a shared Font object
-- whose own face is acceptable until the bundled one loads.
function Theme.SetFontChecked(fontString, path, size, flags, keepFace)
    fontString:SetFont(path, size, flags)
    if FontReadsBack(fontString, path) then
        pendingFonts[fontString] = nil
        return true
    end
    if not keepFace then ApplyFallbackFont(fontString, size, flags) end
    -- The client can miss a good font file the first time it is asked for, however late in the session that is (a window opened an
    -- hour in, seen live), so a first miss always gets a retry window. A font already reported as failed does not open another.
    if fontRetry.settled and not warnedFontPaths[path] and C_Timer and C_Timer.After then
        fontRetry.settled, fontRetry.started = false, false
    end
    if fontRetry.settled then
        WarnFontFailed(path, keepFace)
    else
        pendingFonts[fontString] = { path = path, size = size, flags = flags, keepFace = keepFace and true or nil }
        OpenFontRetryWindow()
    end
    return false
end

function Theme.ApplyFontGeneric(fontString, path, size, color, flags)
    if flags == nil then flags = "OUTLINE" end

    -- On a cold client start the engine may not have loaded a bundled font file
    -- yet, so the readback can miss for a perfectly good font. SetFontChecked does
    -- not lock the fontstring to the fallback for the whole session on one miss:
    -- it keeps the fallback for now and retries. A font that still
    -- misses when the window closes is a real failure and is reported once.
    Theme.SetFontChecked(fontString, path, size, flags)
    local c = color or Theme.COLOR_TEXT_WHITE
    fontString:SetTextColor(c[1], c[2], c[3], c[4] or 1)
    fontString:SetShadowColor(0, 0, 0, 1)
    fontString:SetShadowOffset(1, -1)
end

function Theme.ApplyMono(fontString, size, color)
    -- Plain glyphs: no OUTLINE (renders unevenly on this font) and no shadow --
    -- the user judged this cleanest in-game. Contrast on the brightest bars is
    -- deferred for beta tuning.
    Theme.ApplyFontGeneric(fontString, Theme.FONT_MONO, size, color, "")
    fontString:SetShadowColor(0, 0, 0, 0)
end

-------------------------------------------------------------------------------
-- Outer glow / rounded fill / gradient border
-------------------------------------------------------------------------------

-- A theme that wants a thinner glow (Shades, about a third) carries Theme.fx.glowScale; every other theme leaves it nil
-- and the alpha passes through untouched.
function Theme.GlowScaled(alpha)
    local scale = Theme.fx and Theme.fx.glowScale
    if scale and alpha then return alpha * scale end
    return alpha
end

-- Outward, border-following halo (CSS box-shadow model): four glow_edge.tga
-- strips fade straight out from each edge plus four corner pieces, all OUTSIDE
-- the frame so the interior is never filled. `radius` selects the corner
-- shape and MUST match the frame's own corner radius:
--   radius == 0 (square frame, e.g. the level badge): edge strips run flush
--     corner-to-corner; corners are radial glow_corner.tga quads blooming from
--     the square corner point. The corner texture shares the edges' quadratic
--     falloff so the corner has no "X" seam.
--   radius >  0 (rounded frame, e.g. the panel): edge strips are inset by
--     `radius` so they cover only the straight run; corners are quarter-annulus
--     glow_corner_round.tga pieces that hug the rounded border arc. Without
--     this the glow traces the SQUARE frame corner and pokes a nub past the
--     rounded border (the "square corners over a round panel" bug).
-- The bright end (texture v=0, alpha 255) always faces the border.
--
-- Under Theme.CHROME_CORNERS == "cut" a radius > 0 is instead the REQUESTED CHAMFER
-- (snapped to the baked set) and only TOP-LEFT and BOTTOM-RIGHT are cut: those two
-- corners take one glow_corner_cut.tga piece each (same box and flip layout as the
-- annulus, the texture is baked at chamfer:size 6:8 and stretched whole), the other two
-- are the plain square glow_corner.tga bloom, and the strips are inset by the chamfer
-- only at the cut ends. Radius 0 stays fully square in either mode.
function Theme.AddOuterGlow(frame, r, g, b, size, alpha, radius)
    if Theme.fx and Theme.fx.glow == false then alpha = 0 end
    alpha = Theme.GlowScaled(alpha)
    local rad = radius or 0 -- 0 = square corners (level badge); >0 = rounded (panel)
    local cut = Theme.CHROME_CORNERS == "cut" and rad > 0
    if cut then rad = Theme.SnapCut(rad) end
    -- Per-end strip insets: all four equal under "round", only the cut corners' ends
    -- under "cut" (the square TOP-RIGHT / BOTTOM-LEFT ends run flush to the corner).
    local insetTL, insetTR, insetBL, insetBR = rad, rad, rad, rad
    local shaped
    if cut and Theme.IsShaped and Theme.IsShaped() then
        shaped = Theme.ShapeCuts(rad)
        insetTL, insetTR, insetBL, insetBR = shaped.TOPLEFT, shaped.TOPRIGHT, shaped.BOTTOMLEFT, shaped.BOTTOMRIGHT
    elseif cut then
        insetTR, insetBL = 0, 0
    end

    -- Edge strips are INSET by `rad` at their ends so they cover only the
    -- straight portion of a rounded frame (for rad=0 this is flush, the
    -- square case). Each strip's bright edge (texture v=0) faces the panel.
    local top = frame:CreateTexture(nil, "BACKGROUND")
    top:SetTexture(Theme.GLOW_EDGE_TEXTURE)
    top:SetPoint("BOTTOMLEFT", frame, "TOPLEFT", insetTL, 0)
    top:SetPoint("BOTTOMRIGHT", frame, "TOPRIGHT", -insetTR, 0)
    top:SetHeight(size)
    top:SetTexCoord(0, 1, 0, 0, 1, 1, 1, 0)
    top:SetBlendMode("ADD")
    top:SetVertexColor(r, g, b, alpha)

    local bottom = frame:CreateTexture(nil, "BACKGROUND")
    bottom:SetTexture(Theme.GLOW_EDGE_TEXTURE)
    bottom:SetPoint("TOPLEFT", frame, "BOTTOMLEFT", insetBL, 0)
    bottom:SetPoint("TOPRIGHT", frame, "BOTTOMRIGHT", -insetBR, 0)
    bottom:SetHeight(size)
    bottom:SetBlendMode("ADD")
    bottom:SetVertexColor(r, g, b, alpha)

    -- Left/right: gradient rotated 90 degrees (alpha varies along x).
    local left = frame:CreateTexture(nil, "BACKGROUND")
    left:SetTexture(Theme.GLOW_EDGE_TEXTURE)
    left:SetPoint("TOPRIGHT", frame, "TOPLEFT", 0, -insetTL)
    left:SetPoint("BOTTOMRIGHT", frame, "BOTTOMLEFT", 0, insetBL)
    left:SetWidth(size)
    left:SetTexCoord(0, 1, 0, 1, 0, 0, 0, 0)
    left:SetBlendMode("ADD")
    left:SetVertexColor(r, g, b, alpha)

    local right = frame:CreateTexture(nil, "BACKGROUND")
    right:SetTexture(Theme.GLOW_EDGE_TEXTURE)
    right:SetPoint("TOPLEFT", frame, "TOPRIGHT", 0, -insetTR)
    right:SetPoint("BOTTOMLEFT", frame, "BOTTOMRIGHT", 0, insetBR)
    right:SetWidth(size)
    right:SetTexCoord(0, 0, 0, 0, 0, 1, 0, 1)
    right:SetBlendMode("ADD")
    right:SetVertexColor(r, g, b, alpha)

    if shaped then
        -- a shape with its own corners: a cut halo piece where the corner is cut, the radial bloom where it is square
        local ownPoint = { TOPLEFT = "BOTTOMRIGHT", TOPRIGHT = "BOTTOMLEFT", BOTTOMLEFT = "TOPRIGHT", BOTTOMRIGHT = "TOPLEFT" }
        local flips = {
            TOPLEFT = { 1, -1, 0, 1, 0, 1 }, TOPRIGHT = { -1, -1, 1, 0, 0, 1 },
            BOTTOMLEFT = { 1, 1, 0, 1, 1, 0 }, BOTTOMRIGHT = { -1, 1, 1, 0, 1, 0 },
        }
        local radial = {
            TOPLEFT = { 0, 0, 0, 0.5, 0.5, 0, 0.5, 0.5 }, TOPRIGHT = { 0.5, 0, 0.5, 0.5, 1, 0, 1, 0.5 },
            BOTTOMLEFT = { 0, 0.5, 0, 1, 0.5, 0.5, 0.5, 1 }, BOTTOMRIGHT = { 0.5, 0.5, 0.5, 1, 1, 0.5, 1, 1 },
        }
        for _, name in ipairs(Theme.CORNER_NAMES) do
            local k = shaped[name]
            local corner = frame:CreateTexture(nil, "BACKGROUND")
            if k > 0 then
                local f = flips[name]
                corner:SetTexture(Theme.GLOW_CORNER_CUT_TEXTURE)
                corner:SetSize(k + size, k + size)
                corner:SetPoint(ownPoint[name], frame, name, f[1] * k, f[2] * k)
                corner:SetTexCoord(f[3], f[4], f[5], f[6])
            else
                local q = radial[name]
                corner:SetTexture(Theme.GLOW_CORNER_TEXTURE)
                corner:SetSize(size, size)
                corner:SetPoint(ownPoint[name], frame, name, 0, 0)
                corner:SetTexCoord(q[1], q[2], q[3], q[4], q[5], q[6], q[7], q[8])
            end
            corner:SetBlendMode("ADD")
            corner:SetVertexColor(r, g, b, alpha)
        end
    elseif cut then
        local box = rad + size
        local pieces = {
            -- own point, frame corner, offset x, offset y, texcoord L,R,T,B
            { "BOTTOMRIGHT", "TOPLEFT",      rad, -rad, 0, 1, 0, 1 },
            { "TOPLEFT",     "BOTTOMRIGHT", -rad,  rad, 1, 0, 1, 0 },
        }
        for _, c in ipairs(pieces) do
            local corner = frame:CreateTexture(nil, "BACKGROUND")
            corner:SetTexture(Theme.GLOW_CORNER_CUT_TEXTURE)
            corner:SetSize(box, box)
            corner:SetPoint(c[1], frame, c[2], c[3], c[4])
            corner:SetTexCoord(c[5], c[6], c[7], c[8])
            corner:SetBlendMode("ADD")
            corner:SetVertexColor(r, g, b, alpha)
        end
        -- The square corners: the radial glow_corner.tga bloom, quadrants as in the
        -- square case below.
        local squares = {
            { "BOTTOMLEFT", "TOPRIGHT",   0.5, 0,   0.5, 0.5, 1,   0,   1,   0.5 },
            { "TOPRIGHT",   "BOTTOMLEFT", 0,   0.5, 0,   1,   0.5, 0.5, 0.5, 1   },
        }
        for _, c in ipairs(squares) do
            local corner = frame:CreateTexture(nil, "BACKGROUND")
            corner:SetTexture(Theme.GLOW_CORNER_TEXTURE)
            corner:SetSize(size, size)
            corner:SetPoint(c[1], frame, c[2], 0, 0)
            corner:SetTexCoord(c[3], c[4], c[5], c[6], c[7], c[8], c[9], c[10])
            corner:SetBlendMode("ADD")
            corner:SetVertexColor(r, g, b, alpha)
        end
    elseif rad > 0 then
        -- Rounded corners: a quarter-annulus halo (glow_corner_round.tga) that
        -- hugs the rounded border arc. Each box is (rad+size) square with its
        -- INNER point (the arc center) pinned `rad` inside the frame corner;
        -- the 4-arg SetTexCoord flips reuse the top-left-baked texture. This
        -- is what stops the glow from tracing the SQUARE frame corner and
        -- poking a square nub past the rounded border.
        local box = rad + size
        local corners = {
            -- own point, frame corner, offset x, offset y, texcoord L,R,T,B
            { "BOTTOMRIGHT", "TOPLEFT",      rad, -rad, 0, 1, 0, 1 },
            { "BOTTOMLEFT",  "TOPRIGHT",    -rad, -rad, 1, 0, 0, 1 },
            { "TOPRIGHT",    "BOTTOMLEFT",   rad,  rad, 0, 1, 1, 0 },
            { "TOPLEFT",     "BOTTOMRIGHT", -rad,  rad, 1, 0, 1, 0 },
        }
        for _, c in ipairs(corners) do
            local corner = frame:CreateTexture(nil, "BACKGROUND")
            corner:SetTexture(Theme.GLOW_CORNER_ROUND_TEXTURE)
            corner:SetSize(box, box)
            corner:SetPoint(c[1], frame, c[2], c[3], c[4])
            corner:SetTexCoord(c[5], c[6], c[7], c[8])
            corner:SetBlendMode("ADD")
            corner:SetVertexColor(r, g, b, alpha)
        end
    else
        -- Square corners: radial glow_corner.tga quads whose center (0.5,0.5)
        -- pins to the frame corner. 8-arg SetTexCoord selects the quadrant.
        local corners = {
            { "BOTTOMRIGHT", "TOPLEFT",     0,   0,    0,   0.5,  0.5, 0,    0.5, 0.5 },
            { "BOTTOMLEFT",  "TOPRIGHT",    0.5, 0,    0.5, 0.5,  1,   0,    1,   0.5 },
            { "TOPRIGHT",    "BOTTOMLEFT",  0,   0.5,  0,   1,    0.5, 0.5,  0.5, 1   },
            { "TOPLEFT",     "BOTTOMRIGHT", 0.5, 0.5,  0.5, 1,    1,   0.5,  1,   1   },
        }
        for _, c in ipairs(corners) do
            local corner = frame:CreateTexture(nil, "BACKGROUND")
            corner:SetTexture(Theme.GLOW_CORNER_TEXTURE)
            corner:SetSize(size, size)
            corner:SetPoint(c[1], frame, c[2], 0, 0)
            corner:SetTexCoord(c[3], c[4], c[5], c[6], c[7], c[8], c[9], c[10])
            corner:SetBlendMode("ADD")
            corner:SetVertexColor(r, g, b, alpha)
        end
    end
end

-- Rounded-rect background fill, radius `rad`, as a 9-slice of flat-color rects
-- (center + 4 edges) plus four fill_corner.tga quarter-discs at the corners.
-- The pieces tile without overlapping, so the translucent fill stays a uniform
-- alpha (overlapping translucent rects would darken the seams), and the corner
-- discs are FIXED size so they align with the border/glow arcs at both panel
-- heights (a single stretched rounded-rect fill misaligns on the short frame).
-- Sublevel -8 is the lowest BACKGROUND sublevel available, forcing every fill
-- piece behind anything else in this frame's BACKGROUND layer (in particular
-- Blizzard's own panel parchment/text on skinned Blizzard frames, which sit
-- at BACKGROUND with no explicit sublevel and were otherwise being washed out).
local FILL_SUBLEVEL = -8

-- own point, frame corner, 4-arg SetTexCoord flip (L, R, T, B). Shared by
-- AddRoundedFill (fill_corner.tga) and AddCornerMask (anti_corner.tga) below,
-- since both textures are baked in the same top-left orientation.
local CORNER_TEXCOORDS = {
    { "TOPLEFT",     "TOPLEFT",     0, 1, 0, 1 },
    { "TOPRIGHT",    "TOPRIGHT",    1, 0, 0, 1 },
    { "BOTTOMLEFT",  "BOTTOMLEFT",  0, 1, 1, 0 },
    { "BOTTOMRIGHT", "BOTTOMRIGHT", 1, 0, 1, 0 },
}

-- Under Theme.CHROME_CORNERS == "cut" `rad` is the REQUESTED CHAMFER (snapped to the baked
-- set) and only TOP-LEFT and BOTTOM-RIGHT are cut: three flat rects (a top run from the
-- cut to the square TOP-RIGHT corner, a full-width middle band, a bottom run from the
-- square BOTTOM-LEFT corner to the cut) plus a fill_cut_c{c} triangle at each cut corner,
-- five regions that tile without overlap so the translucent fill keeps one alpha. rad 0
-- stays on the plain path below in either mode.
-- `surface` (optional) names the Backgrounds part the fill belongs to (Core/Backgrounds.lua): every piece is tagged for it, so
-- that part's Background opacity reaches the fill. Left out, nothing is tagged and the fill is drawn exactly as before.
function Theme.AddRoundedFill(panel, color, rad, surface)
    local r, g, b, a = color[1], color[2], color[3], color[4] or 1
    local function fillTexture()
        local t = panel:CreateTexture(nil, "BACKGROUND")
        if surface and Theme.BgTag then Theme.BgTag(surface, t) end
        return t
    end

    if Theme.CHROME_CORNERS == "cut" and rad > 0 and Theme.IsShaped and Theme.IsShaped() then
        local cuts = Theme.ShapeCuts(Theme.SnapCut(rad))
        local function rect()
            local t = fillTexture()
            t:SetDrawLayer("BACKGROUND", FILL_SUBLEVEL)
            t:SetColorTexture(r, g, b, a)
            return t
        end
        local topBand = math.max(cuts.TOPLEFT, cuts.TOPRIGHT)
        local bottomBand = math.max(cuts.BOTTOMLEFT, cuts.BOTTOMRIGHT)
        -- a full width middle band, a run along each end band between its cut corners, and under a corner smaller than its
        -- band a flat block of the corner's width, so the pieces tile without overlap
        local middle = rect()
        middle:SetPoint("TOPLEFT", panel, "TOPLEFT", 0, -topBand)
        middle:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", 0, bottomBand)
        if topBand > 0 then
            local top = rect()
            top:SetPoint("TOPLEFT", panel, "TOPLEFT", cuts.TOPLEFT, 0)
            top:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -cuts.TOPRIGHT, 0)
            top:SetHeight(topBand)
        end
        if bottomBand > 0 then
            local bottom = rect()
            bottom:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", cuts.BOTTOMLEFT, 0)
            bottom:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -cuts.BOTTOMRIGHT, 0)
            bottom:SetHeight(bottomBand)
        end
        for _, corner in ipairs(Theme.CORNER_NAMES) do
            local k = cuts[corner]
            if k > 0 then
                local t = fillTexture()
                t:SetDrawLayer("BACKGROUND", FILL_SUBLEVEL)
                t:SetTexture(Theme.FILL_CUT_TEXTURES[k])
                t:SetVertexColor(r, g, b, a)
                t:SetSize(k, k)
                t:SetPoint(corner, panel, corner, 0, 0)
                t:SetTexCoord(CutCoords(corner, k))
                local band = (corner == "TOPLEFT" or corner == "TOPRIGHT") and topBand or bottomBand
                if k < band then
                    local block = rect()
                    local up = (corner == "TOPLEFT" or corner == "TOPRIGHT") and -k or k
                    block:SetPoint(corner, panel, corner, 0, up)
                    block:SetSize(k, band - k)
                end
            end
        end
        return
    end

    if Theme.CHROME_CORNERS == "cut" and rad > 0 then
        local c = Theme.SnapCut(rad)
        local function cutRect()
            local t = fillTexture()
            t:SetDrawLayer("BACKGROUND", FILL_SUBLEVEL)
            t:SetColorTexture(r, g, b, a)
            return t
        end

        local top = cutRect()
        top:SetPoint("TOPLEFT", panel, "TOPLEFT", c, 0)
        top:SetPoint("TOPRIGHT", panel, "TOPRIGHT", 0, 0)
        top:SetHeight(c)

        local middle = cutRect()
        middle:SetPoint("TOPLEFT", panel, "TOPLEFT", 0, -c)
        middle:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", 0, c)

        local bottom = cutRect()
        bottom:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", 0, 0)
        bottom:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -c, 0)
        bottom:SetHeight(c)

        for _, corner in ipairs({ "TOPLEFT", "BOTTOMRIGHT" }) do
            local t = fillTexture()
            t:SetDrawLayer("BACKGROUND", FILL_SUBLEVEL)
            t:SetTexture(Theme.FILL_CUT_TEXTURES[c])
            t:SetVertexColor(r, g, b, a)
            t:SetSize(c, c)
            t:SetPoint(corner, panel, corner, 0, 0)
            t:SetTexCoord(CutCoords(corner, c))
        end
        return
    end

    local function rect()
        local t = fillTexture()
        t:SetDrawLayer("BACKGROUND", FILL_SUBLEVEL)
        t:SetColorTexture(r, g, b, a)
        return t
    end

    local center = rect()
    center:SetPoint("TOPLEFT", panel, "TOPLEFT", rad, -rad)
    center:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -rad, rad)

    local top = rect()
    top:SetPoint("TOPLEFT", panel, "TOPLEFT", rad, 0)
    top:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -rad, 0)
    top:SetHeight(rad)

    local bottom = rect()
    bottom:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", rad, 0)
    bottom:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -rad, 0)
    bottom:SetHeight(rad)

    local left = rect()
    left:SetPoint("TOPLEFT", panel, "TOPLEFT", 0, -rad)
    left:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", 0, rad)
    left:SetWidth(rad)

    local right = rect()
    right:SetPoint("TOPRIGHT", panel, "TOPRIGHT", 0, -rad)
    right:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", 0, rad)
    right:SetWidth(rad)

    for _, c in ipairs(CORNER_TEXCOORDS) do
        local t = fillTexture()
        t:SetDrawLayer("BACKGROUND", FILL_SUBLEVEL)
        t:SetTexture(Theme.FILL_CORNER_TEXTURE)
        t:SetVertexColor(r, g, b, a)
        t:SetSize(rad, rad)
        t:SetPoint(c[1], panel, c[2], 0, 0)
        t:SetTexCoord(c[3], c[4], c[5], c[6])
    end
end

-- The AddRoundedFill cut fill as ONE nine-slice (slice_cut2_fill_c{c}, margin c) over `panel`,
-- for a fill that sits under a NINE-SLICED stroke on the same rect (the party pet box under its
-- c4 SkinButton ring). AddRoundedFill's fill_cut triangles are sized in UI units, the stroke is
-- drawn at the engine's own texel-to-pixel ratio, so their cut lines only meet at one ratio;
-- sliced from the same rect at the same margin the fill, the ring and AddCutFillErase scale
-- together. At one texel per unit the pixels are AddRoundedFill's: the file's two corner cells are
-- the fill_cut piece, everything else opaque, and the colour, alpha, layer and sublevel are the
-- same. Returns the texture, or nil under "round", for a radius of 0 or when the client cannot
-- slice a texture (the stretched file would draw as one blob; the unsliced texture is hidden), so
-- the caller keeps AddRoundedFill.
-- `surface` (optional) tags the fill for that Backgrounds part, as in AddRoundedFill.
function Theme.AddCutSliceFill(panel, color, radius, surface)
    if Theme.CHROME_CORNERS ~= "cut" or not radius or radius <= 0 then return nil end
    local c = Theme.SnapCut(radius)
    local file = c == 6 and Theme.SLICE_CUT2_FILL_TEXTURE
        or (Theme.Tex or function(path) return path end)(CUT_MEDIA .. "slice_cut2_fill_c" .. c .. ".tga")
    local t = panel:CreateTexture(nil, "BACKGROUND")
    t:SetDrawLayer("BACKGROUND", FILL_SUBLEVEL)
    t:SetTexture(file)
    if not Theme.ApplyNineSlice(t, c) then
        t:SetShown(false)
        return nil
    end
    t:SetVertexColor(color[1], color[2], color[3], color[4] or 1)
    t:SetPoint("TOPLEFT", panel, "TOPLEFT", 0, 0)
    t:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", 0, 0)
    if surface and Theme.BgTag then Theme.BgTag(surface, t) end
    return t
end

-- Overpaints a StatusBar fill's square corners with `color` (normally
-- Theme.COLOR_BAR_TRACK, the color already behind the fill) so the fill
-- reads as rounded without clipping it: Theme.ANTI_CORNER_TEXTURE is opaque
-- outside the rounding arc (hides the fill's true square corner) and
-- transparent inside it (lets the fill's own rounded silhouette show
-- through). `host` is the frame the quads are created on -- its FrameLevel
-- is what has to sit above the fill and anything drawn on top of it, not the
-- draw layer chosen here; `anchorFrame` supplies the four corner points
-- (the fill's own rect, not the shell's -- the shell's corners are
-- transparent outside ITS arc, so track color placed there would draw a
-- square notch instead of a round one). Static geometry only: never reads a
-- bar's value, so it is safe on units where health/power are secret.
--
-- Under Theme.CHROME_CORNERS == "cut" `radius` is the requested chamfer (snapped to the
-- baked set) and the quads are anti_cut_c{c} erase triangles at TOP-LEFT and
-- BOTTOM-RIGHT only (leg c - 0.586, baked for a 1 unit fill inset); TOP-RIGHT and
-- BOTTOM-LEFT get no erase quad, so there are two quads, not four.
function Theme.AddCornerMask(host, anchorFrame, color, radius)
    local r, g, b, a = color[1], color[2], color[3], color[4] or 1
    local quads = {}
    if Theme.CHROME_CORNERS == "cut" and radius > 0 and Theme.IsShaped and Theme.IsShaped() then
        local cuts = Theme.ShapeCuts(Theme.SnapCut(radius))
        for _, corner in ipairs(Theme.CORNER_NAMES) do
            local k = cuts[corner]
            if k > 0 then
                local t = host:CreateTexture(nil, "BACKGROUND")
                t:SetTexture(Theme.ANTI_CUT_TEXTURES[k])
                t:SetVertexColor(r, g, b, a)
                t:SetSize(k, k)
                t:SetPoint(corner, anchorFrame, corner, 0, 0)
                t:SetTexCoord(CutCoords(corner, k))
                t.fsCutCorner = corner
                quads[#quads + 1] = t
            end
        end
        return quads
    end
    if Theme.CHROME_CORNERS == "cut" and radius > 0 then
        local c = Theme.SnapCut(radius)
        for _, corner in ipairs({ "TOPLEFT", "BOTTOMRIGHT" }) do
            local t = host:CreateTexture(nil, "BACKGROUND")
            t:SetTexture(Theme.ANTI_CUT_TEXTURES[c])
            t:SetVertexColor(r, g, b, a)
            t:SetSize(c, c)
            t:SetPoint(corner, anchorFrame, corner, 0, 0)
            t:SetTexCoord(CutCoords(corner, c))
            t.fsCutCorner = corner
            quads[#quads + 1] = t
        end
        return quads
    end
    for _, c in ipairs(CORNER_TEXCOORDS) do
        local t = host:CreateTexture(nil, "BACKGROUND")
        t:SetTexture(Theme.ANTI_CORNER_TEXTURE)
        t:SetVertexColor(r, g, b, a)
        t:SetSize(radius, radius)
        t:SetPoint(c[1], anchorFrame, c[2], 0, 0)
        t:SetTexCoord(c[3], c[4], c[5], c[6])
        quads[#quads + 1] = t
    end
    return quads
end

-- Resize handle shared by AddFillCorners and AddLeadingEdgeCorners. Cut quads (tagged
-- with `fsCutCorner` by AddCornerMask / AddLeadingEdgeCorners) swap to the anti_cut file
-- of the snapped chamfer and re-sample its canvas; round quads only resize.
local function CornerQuadHandle(quads)
    return {
        quads = quads,
        SetRadius = function(radius)
            for _, t in ipairs(quads) do
                local corner = t.fsCutCorner
                if corner then
                    local c = Theme.SnapCut(radius)
                    if Theme.IsShaped and Theme.IsShaped() then c = Theme.CornerCut(corner, c) end
                    -- c == 0 hides the quad (the round path shrinks to 0x0); c > 0 shows it again.
                    t:SetShown(c > 0)
                    if c > 0 then
                        t:SetTexture(Theme.ANTI_CUT_TEXTURES[c])
                        t:SetSize(c, c)
                        t:SetTexCoord(CutCoords(corner, c))
                    end
                else
                    t:SetSize(radius, radius)
                end
            end
        end,
    }
end

-- Erases a StatusBar fill's four static corners (the bar rect's corners) with
-- opaque track color via AddCornerMask; `eraseColor`'s alpha is forced to 1 so
-- the fill cannot bleed through. These quads only matter near a full bar, the
-- moving right end is AddLeadingEdgeCorners' job. Returns { quads, SetRadius }.
function Theme.AddFillCorners(host, anchorFrame, eraseColor, radius)
    local quads = Theme.AddCornerMask(host, anchorFrame, { eraseColor[1], eraseColor[2], eraseColor[3], 1 }, radius)
    return CornerQuadHandle(quads)
end

-- Cut-corner erase for a fill drawn inside a NINE-SLICED plate stroke (the nameplate).
-- AddFillCorners' anti_cut quads are sized in the host frame's units, but the plate's
-- stroke is a nine-slice, whose corner is drawn at the engine's own texel-to-pixel ratio:
-- the two only agree at one scale, and elsewhere the opaque wedge overshoots the stroke's
-- diagonal and leaves a dark triangle between stroke and fill (live 2026-10-04). Here the
-- wedge is a nine-slice too (slice_cut2_erase_c6, same margin as slice_cut2_border_c6) laid
-- over the same rect as the stroke, `plateFrame` (the plate root), so the engine draws the
-- wedge's corner cells at exactly the stroke's scale: the cut line sits the same fraction of
-- a stroke width from the stroke's diagonal at any plate scale, whatever the bar inset (a bar-
-- rect version was only right for a bar inset of 1.0 to 1.9 slice texels and failed again
-- at stacked plate-scale CVars). The texture sits on a child frame of `host`, the bar's
-- SetClipsChildren mask, so the bar rect clips it: it is built for the plate corners but
-- only the part inside the bar is drawn. Both cut corners are in the file; the power strip
-- shows only the plate's BOTTOM-RIGHT because its rect does not contain the top-left, and a
-- health bar loses the BOTTOM-RIGHT one when the power strip grows the plate below it. The
-- file is baked with its cut line at the stroke's inner edge (chamfer + sqrt 2 texels from the
-- corner) less 0.16 texel (generate_cut_pieces.py, erase_hypotenuse(c)). `eraseColor` is the
-- caller's choice of opaque colour (alpha forced to 1): the track colour for the nameplate, the box
-- fill's rgb for the party pet column.
-- Returns { texture, frame } under Theme.CHROME_CORNERS == "cut", or nil under "round" or
-- when the client cannot slice a texture (the stretched file would draw huge wedges): the
-- caller then falls back to AddFillCorners. A frame and a texture cannot be destroyed, so the
-- first failed attempt hides them; the failure is latched (ApplyNineSlice's own flag, also set
-- by the stroke built just before) so no later bar builds anything.
Theme.SLICE_CUT2_ERASE_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut2_erase_c6.tga"
-- Baked erase file per chamfer (the nine-slice margin is the chamfer, as for the ring/stroke
-- it pairs with: c6 the plate border, c4 the Cut2ButtonSet(4) outline). The c6 entry is the
-- constant above.
Theme.SLICE_CUT2_ERASE_TEXTURES = {
    [4] = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut2_erase_c4.tga",
    [6] = Theme.SLICE_CUT2_ERASE_TEXTURE,
}
-- `chamfer` (optional, default Theme.SLICE_MARGIN, the plate border's own 6) picks the
-- file and the slice margin of the stroke being matched: pass the chamfer of the nine-sliced
-- ring the fill sits inside (the party pet column's SkinButton ring is c4). A chamfer with no
-- baked file returns nil without building anything, so the caller takes its fallback.
function Theme.AddCutFillErase(host, plateFrame, eraseColor, chamfer)
    if Theme.CHROME_CORNERS ~= "cut" or warnedNoSliceMargins then return nil end
    local margin = chamfer or Theme.SLICE_MARGIN
    local file = Theme.SLICE_CUT2_ERASE_TEXTURES[margin]
    if not file then return nil end
    -- The erase wedge is baked for each theme's shape (swapped by file name); a shape that baked none falls to the caller's
    -- AddFillCorners, which follows the shape piece by piece.
    local themed = Theme.Tex and Theme.Tex(file) or file
    if Theme.IsShaped and Theme.IsShaped() and themed == file then return nil end
    file = themed
    local clip = CreateFrame("Frame", nil, host)
    clip:SetAllPoints(host)
    clip:SetFrameLevel(host:GetFrameLevel())
    local texture = clip:CreateTexture(nil, "BACKGROUND")
    texture:SetTexture(file)
    if not Theme.ApplyNineSlice(texture, margin) then
        texture:SetShown(false)
        clip:SetShown(false)
        return nil
    end
    texture:SetVertexColor(eraseColor[1], eraseColor[2], eraseColor[3], 1)
    texture:SetPoint("TOPLEFT", plateFrame, "TOPLEFT", 0, 0)
    texture:SetPoint("BOTTOMRIGHT", plateFrame, "BOTTOMRIGHT", 0, 0)
    return { texture = texture, frame = clip }
end

-- A BOTTOM-RIGHT cut-corner erase that the CALLER can open and close with no secret read:
-- a StatusBar (16 x 16 units at the anchor's BOTTOM-RIGHT corner, the anti_cut canvas at one
-- unit per texel) whose fill IS anti_cut_br_c{c}. Its value gates the wedge: at 0 the fill is
-- sub-pixel wide and draws nothing, at 1 or above the whole canvas shows. The nameplate feeds
-- it the power strip's own SetValue (the sizer's, a secret max clamped by the setter), so the
-- health bar's mid-plate chamfer exists exactly while the plate grows a power strip below it
-- (a mana-type unit with no pool shows the strip but does not grow the plate, so a plain
-- power-type test cannot decide it). No texcoord is set: the engine owns a fill's texcoords,
-- which is why the BOTTOM-RIGHT triangle is baked into the file. `c` is snapped to the baked
-- set; returns the StatusBar, or nil under round. The sizer range (-0.001, 1) keeps an empty
-- fill a sub-pixel nonzero so the region always has a rect.
function Theme.AddGatedCutCorner(host, anchorFrame, eraseColor, c)
    if Theme.CHROME_CORNERS ~= "cut" then return nil end
    -- the wedge is the BOTTOM-RIGHT cut; a shape with no cut there (Blade, Minimalist) has nothing to open and close
    if Theme.IsShaped and Theme.IsShaped() and Theme.CornerCut("BOTTOMRIGHT", Theme.SnapCut(c)) <= 0 then return nil end
    c = Theme.SnapCut(c)
    if c == 0 then c = Theme.CUT_SIZES[1] end
    local bar = CreateFrame("StatusBar", nil, host)
    -- A throw partway through would leave a half-built child under the mask, drawing whatever
    -- the engine paints for it; hide it and rethrow so the caller's fallback runs.
    local ok, err = pcall(function()
        bar:SetFrameLevel(host:GetFrameLevel())
        bar:SetSize(CUT_PIECE_CANVAS, CUT_PIECE_CANVAS)
        bar:SetPoint("BOTTOMRIGHT", anchorFrame, "BOTTOMRIGHT", 0, 0)
        bar:SetStatusBarTexture(Theme.ANTI_CUT_BR_TEXTURES[c])
        bar:GetStatusBarTexture():SetVertexColor(eraseColor[1], eraseColor[2], eraseColor[3], 1)
        bar:SetMinMaxValues(-0.001, 1)
        bar:SetValue(0)
    end)
    if not ok then
        pcall(bar.SetShown, bar, false)
        error(err, 0)
    end
    return bar
end

-- Rounds the moving right end of a StatusBar fill with two opaque erase quads
-- anchored to `bar:GetStatusBarTexture()`'s TOPRIGHT/BOTTOMRIGHT, so the engine
-- moves them and Lua never reads the (possibly secret) value. The quads live on
-- a child Frame of `host` (same level), and `host` must SetClipsChildren, which
-- clips child frames only, so a fill narrower than `radius` cannot spill them
-- past the bar's left edge. Returns { quads, SetRadius }. Under
-- Theme.CHROME_CORNERS == "cut" only the BOTTOM-RIGHT corner is cut (one anti_cut quad;
-- the TOP-RIGHT end stays square).
function Theme.AddLeadingEdgeCorners(host, bar, color, radius)
    local fillTexture = bar:GetStatusBarTexture()
    local clipChild = CreateFrame("Frame", nil, host)
    clipChild:SetAllPoints(host)
    clipChild:SetFrameLevel(host:GetFrameLevel())
    local quads = {}
    if Theme.CHROME_CORNERS == "cut" and radius > 0 and Theme.IsShaped and Theme.IsShaped() then
        local cuts = Theme.ShapeCuts(Theme.SnapCut(radius))
        for _, corner in ipairs({ "TOPRIGHT", "BOTTOMRIGHT" }) do
            local k = cuts[corner]
            if k > 0 then
                local t = clipChild:CreateTexture(nil, "BACKGROUND")
                t:SetTexture(Theme.ANTI_CUT_TEXTURES[k])
                t:SetVertexColor(color[1], color[2], color[3], 1)
                t:SetSize(k, k)
                t:SetPoint(corner, fillTexture, corner, 0, 0)
                t:SetTexCoord(CutCoords(corner, k))
                t.fsCutCorner = corner
                quads[#quads + 1] = t
            end
        end
        return CornerQuadHandle(quads)
    end
    if Theme.CHROME_CORNERS == "cut" and radius > 0 then
        local c = Theme.SnapCut(radius)
        local t = clipChild:CreateTexture(nil, "BACKGROUND")
        t:SetTexture(Theme.ANTI_CUT_TEXTURES[c])
        t:SetVertexColor(color[1], color[2], color[3], 1)
        t:SetSize(c, c)
        t:SetPoint("BOTTOMRIGHT", fillTexture, "BOTTOMRIGHT", 0, 0)
        t:SetTexCoord(CutCoords("BOTTOMRIGHT", c))
        t.fsCutCorner = "BOTTOMRIGHT"
        quads[1] = t
        return CornerQuadHandle(quads)
    end
    for _, c in ipairs(CORNER_TEXCOORDS) do
        if c[1] == "TOPRIGHT" or c[1] == "BOTTOMRIGHT" then
            local t = clipChild:CreateTexture(nil, "BACKGROUND")
            t:SetTexture(Theme.ANTI_CORNER_TEXTURE)
            t:SetVertexColor(color[1], color[2], color[3], 1)
            t:SetSize(radius, radius)
            t:SetPoint(c[1], fillTexture, c[2], 0, 0)
            t:SetTexCoord(c[3], c[4], c[5], c[6])
            quads[#quads + 1] = t
        end
    end
    return CornerQuadHandle(quads)
end

-- Pill end caps for a StatusBar whose own rect is the pill's straight middle
-- (inset by `radius` each side). Each cap is two FILL_CORNER_TEXTURE quarter
-- discs, `radius` wide and `fillHeight / 2` tall, opaque side facing outward:
-- the left cap sits against the bar's left edge, the right cap rides
-- `bar:GetStatusBarTexture()`'s right edge, so the engine moves it and Lua
-- never reads the (possibly secret) value. Returns { textures, tip,
-- SetColor(r, g, b, a), SetDesaturated(bool), SetRadius(r, fillH),
-- SetShown(bool) }; `tip` is a Frame spanning the right cap, so its RIGHT
-- edge is the fill's visible tip.
local CAP_PIECES = {
    { "TOPLEFT",     "TOPRIGHT",    "TOPLEFT",     false },
    { "BOTTOMLEFT",  "BOTTOMRIGHT", "BOTTOMLEFT",  false },
    { "TOPRIGHT",    "TOPRIGHT",    "TOPRIGHT",    true },
    { "BOTTOMRIGHT", "BOTTOMRIGHT", "BOTTOMRIGHT", true },
}

function Theme.AddPillCaps(parent, bar, color, radius, fillHeight)
    local host = CreateFrame("Frame", nil, parent)
    host:SetAllPoints(parent)
    host:SetFrameLevel(bar:GetFrameLevel())

    local fillTexture = bar:GetStatusBarTexture()
    local tip = CreateFrame("Frame", nil, host)
    tip:SetPoint("TOPLEFT", fillTexture, "TOPRIGHT", 0, 0)
    tip:SetPoint("BOTTOMLEFT", fillTexture, "BOTTOMRIGHT", 0, 0)
    tip:SetWidth(radius)

    local texCoords = {}
    for _, c in ipairs(CORNER_TEXCOORDS) do
        texCoords[c[1]] = c
    end

    local textures = {}
    for _, piece in ipairs(CAP_PIECES) do
        local corner, ownPoint, relPoint, onTip = piece[1], piece[2], piece[3], piece[4]
        local c = texCoords[corner]
        local t = host:CreateTexture(nil, "ARTWORK")
        t:SetTexture(Theme.FILL_CORNER_TEXTURE)
        t:SetVertexColor(color[1], color[2], color[3], color[4] or 1)
        t:SetSize(radius, fillHeight / 2)
        t:SetPoint(ownPoint, onTip and tip or bar, relPoint, 0, 0)
        t:SetTexCoord(c[3], c[4], c[5], c[6])
        textures[#textures + 1] = t
    end

    return {
        textures = textures,
        tip = tip,
        SetColor = function(r, g, b, a)
            for _, t in ipairs(textures) do
                t:SetVertexColor(r, g, b, a or 1)
            end
        end,
        SetDesaturated = function(desaturated)
            for _, t in ipairs(textures) do
                if t.SetDesaturated then t:SetDesaturated(desaturated) end
            end
        end,
        SetRadius = function(newRadius, newFillHeight)
            tip:SetWidth(newRadius)
            for _, t in ipairs(textures) do
                t:SetSize(newRadius, newFillHeight / 2)
            end
        end,
        SetShown = function(shown)
            host:SetShown(shown)
        end,
    }
end

-- Cut variant of AddPillCaps (nothing calls it yet; DataBar's meter swaps to it
-- explicitly, it is NOT behind Theme.CHROME_CORNERS). Same arguments and same returned
-- handle, but `radius` is the requested chamfer (snapped to the baked set) and `fillHeight`
-- the full bar height. Only TOP-LEFT and BOTTOM-RIGHT are cut, so each cap is a
-- fill_cut_c{c} triangle at the cut corner plus a flat `radius` x (fillHeight - c)
-- rectangle for the square half: the left cap sits against the bar's left edge
-- (triangle on top), the right cap rides the fill tip (triangle at the bottom). All four
-- pieces are COLORED textures, so a translucent track still shows through them, and
-- SetColor / SetDesaturated keep working on every piece.
function Theme.AddCutPillCaps(parent, bar, color, radius, fillHeight)
    local host = CreateFrame("Frame", nil, parent)
    host:SetAllPoints(parent)
    host:SetFrameLevel(bar:GetFrameLevel())

    local c = Theme.SnapCut(radius)
    local fillTexture = bar:GetStatusBarTexture()
    local tip = CreateFrame("Frame", nil, host)
    tip:SetPoint("TOPLEFT", fillTexture, "TOPRIGHT", 0, 0)
    tip:SetPoint("BOTTOMLEFT", fillTexture, "BOTTOMRIGHT", 0, 0)
    tip:SetWidth(c)

    -- A picked shape other than the two corner cut (Blade, Stair, Crystal, Minimalist): each cap is a column of `c` x the bar
    -- height drawn from flat rects, with a fill_cut triangle and the rect beside it in every corner that is cut (the share of
    -- the chamfer Theme.CornerCut gives it); a square corner is just the column. Synthwave never takes this branch.
    if Theme.IsShaped and Theme.IsShaped() then
        local textures = {}
        local function rectPiece()
            local t = host:CreateTexture(nil, "ARTWORK")
            t:SetVertexColor(color[1], color[2], color[3], color[4] or 1)
            textures[#textures + 1] = t
            return t
        end
        local leftCol = CreateFrame("Frame", nil, host)
        leftCol:SetPoint("TOPRIGHT", bar, "TOPLEFT", 0, 0)
        leftCol:SetPoint("BOTTOMRIGHT", bar, "BOTTOMLEFT", 0, 0)
        leftCol:SetWidth(c)
        local sides = {
            { col = leftCol, outer = "LEFT", inner = "RIGHT" },
            { col = tip, outer = "RIGHT", inner = "LEFT" },
        }
        for _, side in ipairs(sides) do
            side.mid = rectPiece()
            for _, v in ipairs({ "TOP", "BOTTOM" }) do
                side[v] = { tri = rectPiece(), inner = rectPiece(), corner = v .. side.outer }
            end
        end
        local function layout(newChamfer, newFillHeight)
            local size = Theme.SnapCut(newChamfer)
            tip:SetWidth(size)
            leftCol:SetWidth(size)
            for _, side in ipairs(sides) do
                local kT = Theme.CornerCut("TOP" .. side.outer, size)
                local kB = Theme.CornerCut("BOTTOM" .. side.outer, size)
                side.mid:ClearAllPoints()
                side.mid:SetPoint("TOPLEFT", side.col, "TOPLEFT", 0, -kT)
                side.mid:SetPoint("BOTTOMRIGHT", side.col, "BOTTOMRIGHT", 0, kB)
                side.mid:SetTexture(Theme.FLAT_TEXTURE)
                for _, v in ipairs({ "TOP", "BOTTOM" }) do
                    local part, k = side[v], v == "TOP" and kT or kB
                    part.tri:ClearAllPoints()
                    part.inner:ClearAllPoints()
                    part.tri:SetShown(k > 0)
                    part.inner:SetShown(k > 0 and size > k)
                    if k > 0 then
                        part.tri:SetTexture(Theme.FILL_CUT_TEXTURES[k])
                        part.tri:SetSize(k, k)
                        part.tri:SetPoint(part.corner, side.col, part.corner, 0, 0)
                        part.tri:SetTexCoord(CutCoords(part.corner, k))
                        part.inner:SetTexture(Theme.FLAT_TEXTURE)
                        part.inner:SetSize(math.max(size - k, 0.01), k)
                        part.inner:SetPoint(v .. side.inner, side.col, v .. side.inner, 0, 0)
                    end
                end
            end
        end
        layout(c, fillHeight)
        return {
            textures = textures,
            tip = tip,
            SetColor = function(r, g, b, a)
                for _, t in ipairs(textures) do t:SetVertexColor(r, g, b, a or 1) end
            end,
            SetDesaturated = function(desaturated)
                for _, t in ipairs(textures) do
                    if t.SetDesaturated then t:SetDesaturated(desaturated) end
                end
            end,
            SetRadius = function(newRadius, newFillHeight) layout(newRadius, newFillHeight) end,
            SetShown = function(shown) host:SetShown(shown) end,
        }
    end

    local textures = {}
    local function piece(ownPoint, relFrame, relPoint)
        local t = host:CreateTexture(nil, "ARTWORK")
        t:SetVertexColor(color[1], color[2], color[3], color[4] or 1)
        t:SetPoint(ownPoint, relFrame, relPoint, 0, 0)
        textures[#textures + 1] = t
        return t
    end
    local leftTri = piece("TOPRIGHT", bar, "TOPLEFT")
    local leftRect = piece("BOTTOMRIGHT", bar, "BOTTOMLEFT")
    local rightRect = piece("TOPRIGHT", tip, "TOPRIGHT")
    local rightTri = piece("BOTTOMRIGHT", tip, "BOTTOMRIGHT")

    local function layout(newChamfer, newFillHeight)
        local size = Theme.SnapCut(newChamfer)
        local rest = math.max(newFillHeight - size, 0.01)
        tip:SetWidth(size)
        for _, tri in ipairs({ leftTri, rightTri }) do
            tri:SetTexture(Theme.FILL_CUT_TEXTURES[size])
            tri:SetSize(size, size)
        end
        leftTri:SetTexCoord(CutCoords("TOPLEFT", size))
        rightTri:SetTexCoord(CutCoords("BOTTOMRIGHT", size))
        for _, rect in ipairs({ leftRect, rightRect }) do
            rect:SetTexture(Theme.FLAT_TEXTURE)
            rect:SetSize(size, rest)
        end
    end
    layout(c, fillHeight)

    return {
        textures = textures,
        tip = tip,
        SetColor = function(r, g, b, a)
            for _, t in ipairs(textures) do
                t:SetVertexColor(r, g, b, a or 1)
            end
        end,
        SetDesaturated = function(desaturated)
            for _, t in ipairs(textures) do
                if t.SetDesaturated then t:SetDesaturated(desaturated) end
            end
        end,
        SetRadius = function(newRadius, newFillHeight)
            layout(newRadius, newFillHeight)
        end,
        SetShown = function(shown)
            host:SetShown(shown)
        end,
    }
end

-- Panel border, rounded corners (radius PANEL_RADIUS): a 9-slice outline of
-- four straight edges plus four rounded corner arcs. Solid at the bottom
-- fading to ~31% alpha at the top. The top/bottom edges are flat
-- ColorTextures and the left/right rails carry the vertical fade as
-- border_rail.tga (a baked alpha ramp, since SetGradient does not render on
-- this client); all four are INSET by the radius at their ends so they meet
-- the arcs tangentially. Each rail is anchored top+bottom so it STRETCHES to
-- the panel's current height -- unlike the old fixed-height segment stack,
-- which was sized to a hardcoded PANEL_HEIGHT and overhung the bottom by one
-- bar whenever the panel shrank to hide the power bar (any no-power target).
-- The four arcs reuse border_corner.tga (top-left orientation) with an H/V
-- SetTexCoord flip each; top corners take the faded top alpha, bottom corners
-- solid.
--
-- Under Theme.CHROME_CORNERS == "cut" `radius` is the requested chamfer (snapped to the
-- baked set) and only TOP-LEFT and BOTTOM-RIGHT are cut: a border_cut_c{c}_t{t} diagonal
-- stroke at each (top piece 0.31 alpha, bottom piece solid, same fade), the straight runs
-- inset by the chamfer only at the cut ends and tucked under each other at the square
-- TOP-RIGHT / BOTTOM-LEFT corners so the stroke never double-draws there. Six regions,
-- not eight. Thickness 2 has a baked stroke only for c = 6; smaller chamfers fall back to
-- the 1.0 stroke piece.
function Theme.AddGradientBorder(panel, color, thickness, radius)
    local r, g, b, a = color[1], color[2], color[3], color[4] or 1
    local alphaTop = a * 0.31
    local rad = radius or Theme.PANEL_RADIUS

    if Theme.CHROME_CORNERS == "cut" and rad > 0 and Theme.IsShaped and Theme.IsShaped() then
        local cuts = Theme.ShapeCuts(Theme.SnapCut(rad))
        local function run(layer, tex, alpha)
            local t = panel:CreateTexture(nil, "BORDER")
            if tex then t:SetTexture(tex) end
            return t
        end
        -- straight runs between the cut corners; a square end tucks the rail under the top and bottom runs
        local top = run()
        top:SetPoint("TOPLEFT", panel, "TOPLEFT", cuts.TOPLEFT, 0)
        top:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -cuts.TOPRIGHT, 0)
        top:SetHeight(thickness)
        top:SetColorTexture(r, g, b, alphaTop)

        local bottom = run()
        bottom:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", cuts.BOTTOMLEFT, 0)
        bottom:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -cuts.BOTTOMRIGHT, 0)
        bottom:SetHeight(thickness)
        bottom:SetColorTexture(r, g, b, a)

        local function rail(side, topCut, bottomCut)
            local t = run(nil, Theme.BORDER_RAIL_TEXTURE)
            local from = topCut > 0 and topCut or thickness
            local to = bottomCut > 0 and bottomCut or thickness
            t:SetPoint("TOP" .. side, panel, "TOP" .. side, 0, -from)
            t:SetPoint("BOTTOM" .. side, panel, "BOTTOM" .. side, 0, to)
            t:SetWidth(thickness)
            t:SetVertexColor(r, g, b, a)
        end
        rail("LEFT", cuts.TOPLEFT, cuts.BOTTOMLEFT)
        rail("RIGHT", cuts.TOPRIGHT, cuts.BOTTOMRIGHT)

        for _, corner in ipairs(Theme.CORNER_NAMES) do
            local k = cuts[corner]
            if k > 0 then
                local file = Theme.BORDER_CUT_TEXTURES[k][thickness >= 2 and 2 or 1] or Theme.BORDER_CUT_TEXTURES[k][1]
                local stroke = panel:CreateTexture(nil, "BORDER")
                stroke:SetTexture(file)
                stroke:SetSize(k, k)
                stroke:SetPoint(corner, panel, corner, 0, 0)
                stroke:SetTexCoord(CutCoords(corner, k))
                stroke:SetVertexColor(r, g, b, (corner == "TOPLEFT" or corner == "TOPRIGHT") and alphaTop or a)
            end
        end
        return
    end

    if Theme.CHROME_CORNERS == "cut" and rad > 0 then
        local c = Theme.SnapCut(rad)
        local top = panel:CreateTexture(nil, "BORDER")
        top:SetPoint("TOPLEFT", panel, "TOPLEFT", c, 0)
        top:SetPoint("TOPRIGHT", panel, "TOPRIGHT", 0, 0)
        top:SetHeight(thickness)
        top:SetColorTexture(r, g, b, alphaTop)

        local bottom = panel:CreateTexture(nil, "BORDER")
        bottom:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", 0, 0)
        bottom:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -c, 0)
        bottom:SetHeight(thickness)
        bottom:SetColorTexture(r, g, b, a)

        local leftRail = panel:CreateTexture(nil, "BORDER")
        leftRail:SetTexture(Theme.BORDER_RAIL_TEXTURE)
        leftRail:SetPoint("TOPLEFT", panel, "TOPLEFT", 0, -c)
        leftRail:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", 0, thickness)
        leftRail:SetWidth(thickness)
        leftRail:SetVertexColor(r, g, b, a)

        local rightRail = panel:CreateTexture(nil, "BORDER")
        rightRail:SetTexture(Theme.BORDER_RAIL_TEXTURE)
        rightRail:SetPoint("TOPRIGHT", panel, "TOPRIGHT", 0, -thickness)
        rightRail:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", 0, c)
        rightRail:SetWidth(thickness)
        rightRail:SetVertexColor(r, g, b, a)

        local file = Theme.BORDER_CUT_TEXTURES[c][thickness >= 2 and 2 or 1]
            or Theme.BORDER_CUT_TEXTURES[c][1]
        local strokes = {
            { "TOPLEFT",     alphaTop },
            { "BOTTOMRIGHT", a },
        }
        for _, s in ipairs(strokes) do
            local stroke = panel:CreateTexture(nil, "BORDER")
            stroke:SetTexture(file)
            stroke:SetSize(c, c)
            stroke:SetPoint(s[1], panel, s[1], 0, 0)
            stroke:SetTexCoord(CutCoords(s[1], c))
            stroke:SetVertexColor(r, g, b, s[2])
        end
        return
    end

    local top = panel:CreateTexture(nil, "BORDER")
    top:SetPoint("TOPLEFT", panel, "TOPLEFT", rad, 0)
    top:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -rad, 0)
    top:SetHeight(thickness)
    top:SetColorTexture(r, g, b, alphaTop)

    local bottom = panel:CreateTexture(nil, "BORDER")
    bottom:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", rad, 0)
    bottom:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -rad, 0)
    bottom:SetHeight(thickness)
    bottom:SetColorTexture(r, g, b, a)

    -- border_rail.tga already ramps alpha 0.31 -> 1.0 top -> bottom; tint it
    -- the border color at full alpha (the texture supplies the fade).
    local leftRail = panel:CreateTexture(nil, "BORDER")
    leftRail:SetTexture(Theme.BORDER_RAIL_TEXTURE)
    leftRail:SetPoint("TOPLEFT", panel, "TOPLEFT", 0, -rad)
    leftRail:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", 0, rad)
    leftRail:SetWidth(thickness)
    leftRail:SetVertexColor(r, g, b, a)

    local rightRail = panel:CreateTexture(nil, "BORDER")
    rightRail:SetTexture(Theme.BORDER_RAIL_TEXTURE)
    rightRail:SetPoint("TOPRIGHT", panel, "TOPRIGHT", 0, -rad)
    rightRail:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", 0, rad)
    rightRail:SetWidth(thickness)
    rightRail:SetVertexColor(r, g, b, a)

    -- A square border has no corner arcs. Some clients resolve SetSize(0, 0)
    -- to the texture's native 64x64 size instead of making it invisible; the
    -- four resulting arcs covered the minimap with large blue crescents.
    if rad <= 0 then return end

    -- Corner arcs. Each entry: the arc's own point pinned to the frame corner,
    -- the frame corner, the 4-arg SetTexCoord flip (L, R, T, B), and the tint
    -- alpha for that corner's vertical position.
    local corners = {
        { "TOPLEFT",     "TOPLEFT",     0, 1, 0, 1, alphaTop },
        { "TOPRIGHT",    "TOPRIGHT",    1, 0, 0, 1, alphaTop },
        { "BOTTOMLEFT",  "BOTTOMLEFT",  0, 1, 1, 0, a },
        { "BOTTOMRIGHT", "BOTTOMRIGHT", 1, 0, 1, 0, a },
    }
    for _, c in ipairs(corners) do
        local arc = panel:CreateTexture(nil, "BORDER")
        arc:SetTexture(Theme.BORDER_CORNER_TEXTURE)
        arc:SetSize(rad, rad)
        arc:SetPoint(c[1], panel, c[2], 0, 0)
        arc:SetTexCoord(c[3], c[4], c[5], c[6])
        arc:SetVertexColor(r, g, b, c[7])
    end
end

-------------------------------------------------------------------------------
-- Generic Blizzard-frame skinning
-------------------------------------------------------------------------------

-- Blizzard sub-objects that carry a panel's own chrome. Hidden by name as well
-- as by region sweep, because on a modern client most of a panel's art hangs off
-- the frame as child OBJECTS (NineSlice is a whole frame of textures) rather
-- than as regions of the frame itself.
local BLIZZARD_CHROME = {
    "NineSlice", "Bg", "BG", "Background", "TitleBg", "TitleContainer",
    "TopTileStreaks", "TopBorder", "BottomBorder", "LeftBorder", "RightBorder",
    "PortraitContainer", "PortraitFrame", "portrait", "PortraitOverlay",
}

-- Insets carry a second, nested set of the same art.
local BLIZZARD_INSETS = { "Inset", "InsetFrame", "ScrollFrameInset", "ListInset" }

-- THE STEP THAT WAS MISSING, and the reason every panel skin has been invisible.
--
-- SkinPanel used to draw our chrome onto a Blizzard frame and leave that frame's
-- own art alone, which gives exactly two outcomes and this project has now shipped
-- both. Drawing over the top washed out Blizzard's text (the player reported it on the
-- gossip dialog). The fix for that pushed our fill to BACKGROUND sublevel -8,
-- explicitly "behind Blizzard's own panel textures" -- which are OPAQUE, so from
-- then on the skin rendered underneath them and every panel looked stock.
--
-- Both symptoms are one missing step. Blizzard's art has to go first; then our
-- chrome can sit at a normal layer where it is both visible AND behind the text.
--
-- Deliberately NOT recursive. A child sweep would take item icons, spell icons,
-- money frames and every button's art with it. Only the frame's own regions and
-- the named chrome objects above.
function Theme.StripBlizzardChrome(frame, preserveTexture)
    if not frame then return end

    -- Re-strip pass: hide exactly what was hidden the first time and nothing
    -- else. A second blanket sweep would hide OUR chrome too, since by then it
    -- is also a texture region of this frame -- the panel would skin itself
    -- once and then erase itself on the next open.
    if frame.fsStripped then
        for _, obj in ipairs(frame.fsStripped) do
            if obj.Hide then pcall(obj.Hide, obj) end
        end
        return
    end

    local hidden = {}
    frame.fsStripped = hidden

    -- HIDE ONLY, never SetTexture(nil). Clearing the texture would also work and
    -- would survive a Blizzard re-Show, but it is destructive: the art cannot be
    -- put back without a /reload, and a panel that breaks is then hard to even
    -- look at. Hiding is reversible, and the OnShow re-strip below covers the
    -- re-Show case anyway.
    local function hide(obj)
        if not obj or obj == preserveTexture then return end
        if obj.Hide then pcall(obj.Hide, obj) end
        hidden[#hidden + 1] = obj
    end

    for _, region in ipairs({ frame:GetRegions() }) do
        if region ~= preserveTexture and region.GetObjectType and region:GetObjectType() == "Texture" then
            hide(region)
        end
    end

    for _, key in ipairs(BLIZZARD_CHROME) do
        hide(frame[key])
    end

    for _, key in ipairs(BLIZZARD_INSETS) do
        local inset = frame[key]
        if inset then
            hide(inset.Bg)
            hide(inset.NineSlice)
            if inset.GetRegions then
                for _, region in ipairs({ inset:GetRegions() }) do
                    if region.GetObjectType and region:GetObjectType() == "Texture" then
                        hide(region)
                    end
                end
            end
        end
    end

    -- Blizzard re-asserts its art when a panel is shown again, so one pass at
    -- skin time is not enough. The re-strip above is a handful of Hide calls on
    -- already-hidden regions, and it is what keeps a panel from reverting to
    -- stock the second time it is opened.
    if frame.HookScript and not frame.fsStripHooked then
        frame.fsStripHooked = true
        -- through the kit: inside the world map a script hook becomes a method post-hook (Kit.HookScript says why)
        local kit = FS.ControlKit
        if kit and kit.HookScript then kit.HookScript(frame, "OnShow", Theme.StripBlizzardChrome)
        else frame:HookScript("OnShow", Theme.StripBlizzardChrome) end
    end
end

-- Skins a Blizzard panel's close controls to match: the icon-only X becomes the STUwave close button (a
-- pink pixel X on a small cut plate seated inside the corner) and a labelled "Close" becomes a STUwave text
-- button. FS.ButtonSkins (Core/ButtonSkins.lua) owns the how; it loads after this file, so it is looked up
-- when called.
function Theme.SkinCloseButton(frame)
    local skins = FS.ButtonSkins
    if skins and frame then skins.SkinFrameClose(frame) end
end

-- The panel chrome stack, extracted from SkinPanel so the nameplate plate and the XP
-- tooltip can share one call site: nine-sliced fill (furthest back), an additive glow
-- overhanging the frame by SLICE_GLOW_PAD physical pixels (Theme.RegisterGlow; just in front of it, so it reads as light
-- coming off the panel rather than a halo behind it), then the 1px border. The shape comes
-- from the SLICE_* constants (two-corner cut under "cut", rounded under "round"), so this
-- function never names a corner. Returns fill, glow, border so a caller can retint them.
--
-- opts (all optional): fillColor (default COLOR_BG, alpha default 0.92), accent (glow and
-- border colour, default COLOR_BORDER), glowAlpha (default 0.30), bg (the Backgrounds part the fill belongs to, see
-- Core/Backgrounds.lua: default "panels"; false keeps the fill out of the opacity setting, for a window that must stay readable),
-- kind ("chat", "unit" or the default panel: the size class of the picked theme's materials, Core/ThemeMaterials.lua),
-- chamfer (the step of a plate too small for the theme's own, one of the baked set under "cut" corners: the fill and the border
-- of that step in place of the default ones; nil, and every call of any other theme, draws what it always drew).
function Theme.AddPanelChrome(frame, opts)
    opts = opts or {}
    local fillColor = opts.fillColor or Theme.COLOR_BG
    local accent = opts.accent or Theme.COLOR_BORDER
    -- the iron themes' plates all wear the one iron line colour (a nameplate, which retints its stroke itself, keeps its own)
    if not opts.chamfer and FS.ThemeMaterials and FS.ThemeMaterials.IsIron and FS.ThemeMaterials.IsIron() then
        accent = Theme.COLOR_BORDER
    end
    local glowAlpha = (Theme.fx and Theme.fx.glow == false) and 0 or (opts.glowAlpha or 0.30)
    glowAlpha = Theme.GlowScaled(glowAlpha)

    local chamfer = opts.chamfer
    if chamfer and Theme.CHROME_CORNERS == "cut" then chamfer = Theme.SnapCut(chamfer) else chamfer = nil end
    if chamfer == Theme.SLICE_MARGIN then chamfer = nil end
    local fillFile = chamfer and (CUT_MEDIA .. "slice_cut2_fill_c" .. chamfer .. ".tga") or Theme.SLICE_FILL_TEXTURE
    local borderFile = chamfer and (CUT_MEDIA .. "slice_cut2_border_c" .. chamfer .. ".tga") or Theme.SLICE_BORDER_TEXTURE

    local fill = Theme.AddSliceTexture(frame, fillFile,
        { fillColor[1], fillColor[2], fillColor[3], fillColor[4] or 0.92 },
        "BACKGROUND", -2)
    if chamfer then Theme.ApplyNineSlice(fill, chamfer) end
    local part = opts.bg
    if part == nil then part = "panels" end
    if part and Theme.BgTag then Theme.BgTag(part, fill) end

    local glow = Theme.AddSliceTexture(frame, Theme.SLICE_GLOW_TEXTURE,
        { accent[1], accent[2], accent[3], glowAlpha },
        "BACKGROUND", -1)
    Theme.ApplyNineSlice(glow, Theme.SLICE_GLOW_MARGIN)
    glow:SetBlendMode("ADD")
    Theme.RegisterGlow(glow, frame, Theme.SLICE_GLOW_PAD)

    local border = Theme.AddSliceTexture(frame, borderFile,
        { accent[1], accent[2], accent[3], 1 }, "BORDER", 0)
    if chamfer then Theme.ApplyNineSlice(border, chamfer) end
    -- an iron stroke is sliced one texel wider (Core/ThemeMaterials.lua, M.BORDER_MARGIN); every other theme keeps its margin
    if FS.ThemeMaterials and FS.ThemeMaterials.SeatBorder then FS.ThemeMaterials.SeatBorder(border, chamfer) end

    -- the picked theme's materials over the plate (Core/ThemeMaterials.lua; nothing for Synthwave)
    -- (a chamfered plate is a nameplate: the kind "plate", which the iron themes draw no frame line on)
    if FS.ThemeMaterials then FS.ThemeMaterials.Plate(frame, opts.kind or (chamfer and "plate") or nil, part) end

    return fill, glow, border
end

-- Turns a Blizzard panel into a synthwave terminal window, using the same
-- vocabulary as the XP bar's tooltip: nine-sliced fill, an additive glow that
-- spills past the edge, a 1px neon border, a tinted header band with a rule
-- under it, and a `stuwave://` title in mono.
--
-- opts:
--   title      header label; the band and rule are only drawn when given
--   accent     header/border colour (default violet COLOR_BORDER)
--   strip      false to skip the Blizzard-art sweep, for frames we built
--              ourselves and which therefore have no art to strip
--   preserveTexture  one direct texture region to keep through the art sweep
--   scanline   false to skip the CRT scrim
--   bandHeight title band height in units (default Theme.PANEL_HEADER_H; the Game Menu's is taller, to fill
--              the padding Blizzard keeps for its header)
--   radius / fillColor / borderColor / glowSize / glowAlpha as before
--   bg         the Backgrounds part the fill belongs to (default "panels"; false = stays opaque), see AddPanelChrome
--
-- Returns the list of chrome regions created, as before.
-- Inset of a panel's title band, rule and scanline from the frame edge: ceil(c / 2) under
-- the cut corners so their TOP-LEFT and BOTTOM-RIGHT corners land on the chamfer line,
-- 2 under "round". SkinPanel and every hand-built title band (XPBar tooltip, Professions,
-- Tracker) use this one number.
function Theme.PanelBandInset()
    local base = CUT_PANEL and math.ceil(Theme.SLICE_MARGIN / 2) or 2
    -- the iron plates draw their frame line 4 physical pixels in: every band, rule and scrim built from this one number sits
    -- against it and not over it (the tracker, the professions window, the group popups and the XP tooltip all call this)
    local m = FS.ThemeMaterials
    if m and m.IsIron and m.IsIron() and m.IronInset then return math.max(base, m.IronInset()) end
    return base
end

function Theme.SkinPanel(frame, opts)
    if not frame then return nil end
    opts = opts or {}

    local accent = opts.accent or opts.borderColor or Theme.COLOR_BORDER
    local materials = FS.ThemeMaterials
    local iron = materials and materials.IsIron and materials.IsIron() or false
    if iron then accent = Theme.COLOR_BORDER end

    if opts.strip ~= false then
        Theme.StripBlizzardChrome(frame, opts.preserveTexture)
        Theme.SkinCloseButton(frame)
    end

    local before = select("#", frame:GetRegions())

    Theme.AddPanelChrome(frame, {
        fillColor = opts.fillColor, accent = accent, glowAlpha = opts.glowAlpha, bg = opts.bg, kind = opts.kind })

    -- Scanline, band and rule sit ceil(c / 2) inside the edge so their TOP-LEFT and
    -- BOTTOM-RIGHT corners land on the chamfer line instead of poking past the cut
    -- (c = 6 -> 3; the old 2 was a rounded-corner number). Under "round" it stays 2.
    local inset = Theme.PanelBandInset()
    -- an iron plate's inner frame line sits 3 pixels in: the scanline, band and rule seat clear of it
    if iron and materials.IronInset then inset = math.max(inset, materials.IronInset(frame)) end

    if opts.scanline ~= false then
        -- Tiled rather than stretched: a stretched scanline texture resamples
        -- into grey mush at any size the panel happens to be.
        local scan = frame:CreateTexture(nil, "ARTWORK", nil, 7)
        scan:SetTexture(Theme.SCANLINE_TEXTURE, "REPEAT", "REPEAT")
        scan:SetHorizTile(true)
        scan:SetVertTile(true)
        scan:SetAlpha(Theme.SCANLINE_ALPHA)
        scan:SetPoint("TOPLEFT", frame, "TOPLEFT", inset, -inset)
        scan:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -inset, inset)
    end

    if opts.title then
        local band = frame:CreateTexture(nil, "ARTWORK")
        band:SetColorTexture(accent[1], accent[2], accent[3], 0.08)
        band:SetPoint("TOPLEFT", frame, "TOPLEFT", inset, -inset)
        band:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -inset, -inset)
        band:SetHeight(opts.bandHeight or Theme.PANEL_HEADER_H)

        local rule = frame:CreateTexture(nil, "ARTWORK")
        rule:SetColorTexture(accent[1], accent[2], accent[3], 0.30)
        rule:SetPoint("TOPLEFT", band, "BOTTOMLEFT", 0, 0)
        rule:SetPoint("TOPRIGHT", band, "BOTTOMRIGHT", 0, 0)
        rule:SetHeight(1)

        local label = frame:CreateFontString(nil, "OVERLAY")
        Theme.ApplyMono(label, 10, accent)
        label:SetPoint("LEFT", band, "LEFT", 10, 0)
        label:SetText("stuwave://" .. opts.title)
        frame.fsPanelTitle = label
    end

    local allRegions = { frame:GetRegions() }
    local chrome = {}
    for i = before + 1, #allRegions do
        chrome[#chrome + 1] = allRegions[i]
    end
    return chrome
end

-- Gives a square icon button (action button, bag slot, aura icon) a thin
-- neon border (two-corner cut, top-left and bottom-right, under the default
-- Theme.CHROME_CORNERS == "cut"; rounded under "round") plus a subtle outer glow, both created on OVERLAY so
-- they always draw above the button's own icon/count and never touch its
-- parent, size, or attributes -- safe on secure buttons. Idempotent via
-- `button.fsSkin`: a second call skips border/glow creation and reuses the
-- stored overlay. opts may pass `count`/`hotkey`/`name` FontString refs to
-- restyle to plain Mononoki, since Blizzard's button templates vary too
-- widely to guess region names generically.
-- The halo is a nine-sliced file whose texels the engine draws one PHYSICAL pixel each (the ring is one pixel and the
-- chamfer c pixels however a frame is scaled), while an anchor offset is in UI units. So the halo's `pad` texel falloff
-- only meets the ring when its region reaches `pad` pixels past the button: pad / pixels-per-unit units. At one pixel
-- per unit that is `pad` (what every call used to write); at the player's 1.2 the old offset put the falloff 0.8 px out,
-- a dark pixel between ring and halo (it read as a second ring around a small plate). FS.FrameHelpers loads after this
-- file, so it is looked up when a button is skinned; a client that will not say gives one pixel per unit.
Theme.glowSeats = setmetatable({}, { __mode = "k" }) -- glow region -> { anchor, pad (texels), skin }

-- Seats `glow` on `anchor` so it overhangs it by `pad` physical pixels, for the pixel scale the anchor has now.
function Theme.SeatGlow(glow, anchor, pad)
    local helpers = FS.FrameHelpers
    local ok, ppu = false, nil
    if helpers and helpers.PixelsPerUnit then ok, ppu = pcall(helpers.PixelsPerUnit, anchor) end
    if not ok or type(ppu) ~= "number" or ppu ~= ppu or ppu <= 0 then ppu = 1 end
    local units = pad / ppu
    if glow.ClearAllPoints then glow:ClearAllPoints() end
    glow:SetPoint("TOPLEFT", anchor, "TOPLEFT", -units, units)
    glow:SetPoint("BOTTOMRIGHT", anchor, "BOTTOMRIGHT", units, -units)
end

-- Seats a glow now and again whenever the pixel scale changes. `skin` (optional) is a button skin: one that seats its
-- own halo (`skin.managed`, ButtonSkins') is left to its owner. Used by SkinButton, AddPanelChrome (the panel glow)
-- and the Quick Keybind highlight.
function Theme.RegisterGlow(glow, anchor, pad, skin)
    Theme.SeatGlow(glow, anchor, pad)
    Theme.glowSeats[glow] = { anchor = anchor, pad = pad, skin = skin }
    Theme.ListenForScale()
end

-- Seats every registered glow again for the pixel scale it has now (the UI scale or the resolution changed, or the
-- glow was seated before its scale settled). A glow whose anchor is protected is not touched in combat: it is seated
-- at PLAYER_REGEN_ENABLED.
function Theme.ReseatGlows()
    local combat = InCombatLockdown and InCombatLockdown()
    for glow, entry in pairs(Theme.glowSeats) do
        local anchor = entry.anchor
        if not (entry.skin and entry.skin.managed) then
            local locked = false
            if combat and type(anchor.CanChangeProtectedState) == "function" then
                local ok, can = pcall(anchor.CanChangeProtectedState, anchor)
                locked = ok and can == false
            elseif combat and type(anchor.IsProtected) == "function" then
                local ok, protected = pcall(anchor.IsProtected, anchor)
                locked = ok and protected and true or false
            end
            if locked then
                Theme.glowsPending = true
            else
                pcall(Theme.SeatGlow, glow, anchor, entry.pad)
            end
        end
    end
end

-- Made with the first registered glow, not at file load (the font retry listener above is the one frame Theme makes at load).
function Theme.ListenForScale()
    if Theme.glowEvents or type(CreateFrame) ~= "function" then return end
    local frame = CreateFrame("Frame")
    Theme.glowEvents = frame
    frame:RegisterEvent("PLAYER_ENTERING_WORLD")
    frame:RegisterEvent("UI_SCALE_CHANGED")
    frame:RegisterEvent("DISPLAY_SIZE_CHANGED")
    frame:RegisterEvent("PLAYER_REGEN_ENABLED")
    frame:SetScript("OnEvent", function(_, event)
        if event == "PLAYER_REGEN_ENABLED" then
            if not Theme.glowsPending then return end
            Theme.glowsPending = false
        end
        Theme.ReseatGlows()
    end)
end

function Theme.SkinButton(button, opts)
    if not button then return nil end
    opts = opts or {}

    local skin = button.fsSkin
    if not skin then
        local color = opts.borderColor or Theme.COLOR_BORDER
        local r, g, b = color[1], color[2], color[3]
        -- opts.radius / opts.borderThickness are still accepted (every call
        -- site passes them) but no longer read: the border is one nine-sliced
        -- ring whose radius and thickness live in slice_border.tga. Honouring
        -- them would mean scaling the corner slice, which is exactly the
        -- resampling that made the old arcs staircase.
        local glowAlpha = (Theme.fx and Theme.fx.glow == false) and 0 or (opts.glowAlpha or 0.35)
        glowAlpha = Theme.GlowScaled(glowAlpha)

        skin = {}

        -- Outer glow: ONE nine-sliced texture, not four edge strips plus four
        -- corner quads.
        --
        -- Those strips were flush to the button's SQUARE edge, so nothing ever
        -- covered the area the rounded corner cuts away. Reading the pixels of
        -- a button corner shows it plainly -- the arc curves correctly, the
        -- halo (164d59) stops at the square edge, and between them sits the bar
        -- panel with no glow over it:
        --
        --     row 6:  22e0ff ... 22bddd 1f93b1 | 0c0b0e 0c0b0e | 164d59
        --     row 7:              237699 22afcf | 0d0c0e        | 174e59
        --
        -- That dark notch in all four corners is what the player kept reporting as
        -- "the corners are still not correct", through several rounds of me
        -- looking at the border instead. A single texture whose shape IS the
        -- rounded rect cannot leave that gap.
        --
        -- opts.glowSize is no longer read: the falloff distance is baked into
        -- the texture (SLICE_GLOW_PAD), and scaling a nine-slice corner is
        -- exactly the resampling this whole approach exists to avoid.
        --
        -- opts.glowTexture / opts.glowPad / opts.glowMargin / opts.borderTexture /
        -- opts.borderMargin still override the default shape with another nine-slice
        -- set, and the result always lands in skin.glow / skin.border.ring, which Buffs
        -- and TargetAuras read to retint.
        --
        -- With no texture opts the default is the two-corner cut set (what
        -- SkinCutButton used to pass), its chamfer chosen by Theme.CutSizeIcon(button
        -- height) when the height is already known, else 6: a baked size per chamfer
        -- (Theme.Cut2ButtonSet), margin c on the ring and 4 + c on the glow. The chosen
        -- chamfer is stored as skin.chamfer so FrameHelpers.SeatCutIcon can inset the
        -- icon by ceil(c / 2). Region count is unchanged (glow + ring): nameplate aura
        -- buttons are engine-built, so no child frames and no extra regions here.
        -- Under "round" the default is the old rounded pair, unless opts.cut asks for cut
        -- (SkinCutButton does, so the action bars keep their shape in the A/B).
        local cut = opts.cut or Theme.CHROME_CORNERS == "cut"
        local ringTexture, ringMargin = opts.borderTexture, opts.borderMargin
        local glowTexture, glowPad, glowMargin = opts.glowTexture, opts.glowPad, opts.glowMargin
        if cut then
            local h = button.GetHeight and button:GetHeight()
            local c = opts.chamfer or ((h and h > 0) and Theme.CutSizeIcon(h)) or 6
            local ringPath, glowPath
            ringPath, glowPath, c = Theme.Cut2ButtonSet(c)
            skin.chamfer = c
            ringTexture = ringTexture or ringPath
            ringMargin = ringMargin or (opts.borderTexture and c or Theme.RingMargin(c))
            glowTexture = glowTexture or glowPath
            glowPad = glowPad or Theme.SLICE_CUT2_GLOW_PAD
            glowMargin = glowMargin or (Theme.SLICE_CUT2_GLOW_PAD + c)
        end
        local pad = glowPad or Theme.SLICE_GLOW_PAD
        local glow = button:CreateTexture(nil, "OVERLAY", nil, 0)
        glow:SetTexture(glowTexture or Theme.SLICE_GLOW_TEXTURE)
        Theme.ApplyNineSlice(glow, glowMargin or Theme.SLICE_GLOW_MARGIN)
        glow:SetBlendMode("ADD")
        glow:SetVertexColor(r, g, b, glowAlpha)

        skin.glow = glow
        Theme.RegisterGlow(glow, button, pad, skin)
        if Theme.MuteGlow then Theme.MuteGlow(glow) end

        -- Rounded border: ONE nine-sliced ring (slice_border.tga), not four
        -- rails plus four corner quads.
        --
        -- The old construction is what the player kept seeing as "corners popping
        -- out". Dumping the pixels under the player's close-up showed the failure
        -- exactly: the left rail ended at one row, the arc quad started two
        -- rows later, and the button's near-black ground (111015) showed
        -- through the gap; the three border pixels that did land were a hard
        -- staircase, because a 64x64 arc drawn into a 4x4 quad has nothing
        -- left to interpolate.
        --
        -- A sliced ring cannot have that seam: one texture, corners emitted by
        -- the engine at native texel resolution with the antialiasing baked in
        -- at generation time. It also drops this from nine regions to one,
        -- which matters at 72 action buttons.
        --
        local ring = Theme.AddSliceTexture(
            button, ringTexture or Theme.SLICE_BORDER_TEXTURE, { r, g, b, 1 }, "OVERLAY", 1)
        if ringMargin then Theme.ApplyNineSlice(ring, ringMargin) end
        -- fsFlat false: Buffs.lua's TintAuraBorder reads this to decide between
        -- SetColorTexture (flat rails) and SetVertexColor (file textures). A
        -- sliced file texture wants the latter, which falsy already selects.
        ring.fsFlat = false
        skin.border = { ring = ring }


        button.fsSkin = skin
    end

    if opts.count then
        local _, size = opts.count:GetFont()
        Theme.ApplyMono(opts.count, size or 11)
    end
    if opts.hotkey then
        local _, size = opts.hotkey:GetFont()
        Theme.ApplyMono(opts.hotkey, size or 11)
    end
    if opts.name then
        local _, size = opts.name:GetFont()
        Theme.ApplyMono(opts.name, size or 11)
    end

    return skin
end

-- Alias kept for the action, pet and stance bars: SkinButton's default look IS the
-- two-corner cut set now, so this only differs under Theme.CHROME_CORNERS == "round",
-- where it still forces the cut shape (opts.cut) so those bars do not change in the A/B.
-- Delete with the flag.
--
-- It also pins the chamfer to Theme.SLICE_CUT_MARGIN (6) unless the caller passes one:
-- those bars hard-code a c = 6 plate, hover wash and hover glow, so a ring derived from
-- the button height (c = 4 under 30px) would not fit them. opts is copied, never mutated.
function Theme.SkinCutButton(button, opts)
    local o = {}
    for k, v in pairs(opts or {}) do o[k] = v end
    o.cut = true
    o.chamfer = o.chamfer or Theme.SLICE_CUT_MARGIN
    return Theme.SkinButton(button, o)
end

-- Restyles a Blizzard MoneyFrame/SmallMoneyFrame's gold/silver/copper text to
-- plain Mononoki + white. Assumes the standard `<name>GoldButtonText` /
-- `SilverButtonText` / `CopperButtonText` naming (verify in-game, since
-- older/simplified layouts can omit one). Missing regions are skipped rather
-- than erroring.
function Theme.StyleMoney(moneyFrame)
    if not moneyFrame then return end
    local name = moneyFrame.GetName and moneyFrame:GetName()
    if not name then return end

    local suffixes = { "GoldButtonText", "SilverButtonText", "CopperButtonText" }
    for _, suffix in ipairs(suffixes) do
        local fs = _G[name .. suffix]
        if fs and fs.SetFont then
            local _, size = fs:GetFont()
            Theme.ApplyMono(fs, size or 12, Theme.COLOR_TEXT_WHITE)
        end
    end
end
