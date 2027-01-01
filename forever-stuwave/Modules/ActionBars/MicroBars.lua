-- Forever STUwave: Micro Menu keys
--
-- The micro menu is a row of slanted synthwave "keys" in the control deck. Each
-- key is one of Blizzard's own micro buttons, seated into FS.Deck.microSlot and
-- left as the click target, with our own keycap, glyph and LED drawn on a child
-- frame above all of Blizzard's art.
--
-- Why cover instead of restyle: a micro button's behaviour is Blizzard C code
-- bound to that frame (open the spellbook, the collections journal, the store),
-- with no attribute equivalent, so the buttons stay. Their art is a different
-- story. Blizzard rewrites normal/pushed/highlight/flash/portrait regions on
-- every state change, and restyling them lost to it (the talents button showed
-- stock art on hover and click). So the overlay draws the whole key and the
-- button's own art is only kept INVISIBLE (TameButtonArt, alpha 0, re-asserted
-- from post-hooks): the plate is a leaning parallelogram, so its two corner
-- triangles are transparent and would show Blizzard's art through them. The
-- keys nest (each overlaps its neighbour's box by the lean, see Pitch), so the
-- deck chassis shows through those triangles, as in the mockup. Full rationale
-- in CLAUDE.md.
--
-- Rules the code below keeps:
--   * Blizzard's own art stays invisible without touching the button: its big
--     fade fields get alpha 0, its own texture regions (normal, pushed, disabled,
--     highlight, portrait) are faded and held there by post-hooks on each region's
--     SetAlpha and on the button's atlas/texture setters, and its flash regions
--     (UIFrameFlash owns their alpha) are hidden by vertex colour alpha.
--   * the button itself is never SetAlpha'd or SetScript'd (Blizzard writes its
--     alpha on enable/disable and owns its handlers); we only HookScript and
--     hooksecurefunc. The overlay ignores the button's alpha (a disabled button
--     is 0.5), so the disabled look is painted by us.
--   * every overlay frame is EnableMouse(false). The Mainline tooltip gate asks
--     IsMouseMotionFocus, so a mouse-enabled child would kill the tooltip.
--   * reparenting, sizing and anchoring happen out of combat only (except the LFG eye, see PlaceQueueEye); combat sets
--     applyPending and PLAYER_REGEN_ENABLED finishes the job.
--   * MicroMenuContainer is left alone (it owns the LFG eye and the level-up
--     handlers that refresh the buttons); only MicroMenu is dimmed.

local _, FS = ...

local Bind = (FS.Theme and FS.Theme.Bind) or function(t) return t end
if not FS.PanelSkins.RequireExport(FS.Layout, "MicroBars.lua disabled: FS.Layout missing") then return end

local MEDIA = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
local TEX_PLATE = MEDIA .. "cell_slant.tga"
local TEX_EDGE = MEDIA .. "deck_key_slant_outline.tga"
local TEX_GLOW = MEDIA .. "cell_slant_glow.tga"
local TEX_LED = MEDIA .. "deck_led.tga"
local TEX_DOT = MEDIA .. "glow_round.tga"
local ART_DIR = MEDIA .. "glyphart_"

-- Design px defaults, replaced at Apply by FS.Deck's own numbers when present.
local KEY_W, KEY_H, KEY_GAP = 34, 26, 4
-- cell_slant.tga's lean as a fraction of the key width (11 of its 32 px, the
-- generator's SLANT 0.34); the keys nest by this much.
local LEAN_FRAC = 0.34

local LED_W, LED_H = 20, 5
local LED_X, LED_Y = -4, 1      -- LED rides the slanted bottom edge, left of centre
local PIP_SIZE = 7              -- active dot above the key
local PIP_X, PIP_Y = 5, 3
local FLASH_PIP_SIZE = 9        -- notification dot, top right
local FLASH_PIP_X, FLASH_PIP_Y = -6, -3
local HOVER_GLOW_W, HOVER_GLOW_H = 1.45, 1.7   -- of the key; cell_slant_glow's core is about 69% x 62%
local FLASH_GLOW_W, FLASH_GLOW_H = 1.3, 1.45

-- Overlay frame level above its button. Blizzard's NotificationOverlay child sits
-- at button + 100, so 120 keeps our key (and the fx/flash hosts above it) on top.
local OV_LEVEL = 120
local OV_SPAN = 20                -- the fx and flash hosts sit within this above the overlay; the help ticket clears it

-- LFG eye placement: gap left of the deck chassis (design px) and its frame level
-- above the chassis, which has to clear the keys' overlays.
local EYE_GAP = 8
local EYE_LEVEL = OV_LEVEL + 80

local PLATE_NORMAL = { 0.078, 0.039, 0.141, 0.95 }    -- #140a24
local PLATE_PRESSED = { 0.227, 0.059, 0.165, 0.95 }   -- #3a0f2a
local function Framed()
    local mats = FS.ThemeMaterials
    return mats and mats.Framed and mats.Framed()
end
if FS.Theme and FS.Theme.OnRebind then   -- the framed themes' keys are black, as their cover below, and press in their own red; no other theme moves them
    FS.Theme.OnRebind(function()
        local framed = Framed()
        local tint = FS.Theme.buttonTint
        if not framed then
            if tint then PLATE_NORMAL[1], PLATE_NORMAL[2], PLATE_NORMAL[3] = tint[1], tint[2], tint[3] end
            return
        end
        local press = FS.ThemeMaterials.Dyed(framed.press)
        for i = 1, 3 do PLATE_NORMAL[i], PLATE_PRESSED[i] = framed.key[i], press[i] end
    end)
end

local CYAN = Bind({ 0.133, 0.878, 1.0 }, "COLOR_POWER")     -- #22e0ff
-- #7C3AED; every third key wears it as its edge, so a picked theme binds it to its line colour (the plates stay as they are: the
-- baked key cover is the plate colour, a second plate colour would show as two triangles per key)
local VIOLET = Bind({ 0.486, 0.227, 0.929 }, "COLOR_BORDER")
local PINK = Bind({ 1.0, 0.180, 0.592 }, "COLOR_HEALTH")     -- #ff2e97
local ACCENTS = { CYAN, VIOLET, PINK }

-- The glyph is full colour, so these multiply it (vertex colour) instead of tinting a white mask: idle is a touch calm
-- (a few percent darker, slightly cool), hover, active and pressed are the glyph as styled (the hover glow behind the
-- key is the lift), disabled is desaturated and dimmer rather than a heavy dark multiply.
local GLYPH_TINT = {
    idle = { 0.93, 0.91, 0.97, 1 },
    hot = { 1, 1, 1, 1 },
    off = { 0.78, 0.76, 0.86, 0.7, desaturate = true },
}

-- The baked art's key shape (34 x 26 design px, tools/assets/synthwave_icons.py KEY_W, KEY_H): its slanted
-- outline sits in the central band of rows of the square texture, whatever size the key is drawn at, so the crop
-- is this fixed band and the texture is stretched to the key (a key narrower than 34 squashes the art sideways,
-- the slant stays on the plate). Only the two keys drawn from our own hand drawn shapes use baked art.
local BAKED_W, BAKED_H = 34, 26
local BAKED_PAD = (1 - BAKED_H / BAKED_W) / 2
-- The glyph's draw sublevel (ARTWORK): the chain needs IconStyle.TOP_OFFSET + 1 above it for its overlays and the cover,
-- all under the key's ring (ARTWORK 0); -8 is the lowest sublevel there is.
local GLYPH_SUBLEVEL = -6
-- The cover's shape, column by column: the first and last row of iconcover_key.tga (128 x 128) where the key's inside is (alpha
-- at most 128), -1 for a column with no inside. Read from the shipped texture; tools/microbars-harness.py checks it still matches.
-- The row ends draw their art in strips along these (StripEnds).
local COVER_TEX = 128
local SLANT_TOP = {
    -1, -1, -1, -1, -1, -1, 117, 115, 112, 108, 106, 105, 102, 97, 95, 93, 91, 86, 83, 81, 80, 76, 72, 70, 69, 65, 61, 59, 57, 55, 50, 47,
    46, 44, 40, 37, 35, 33, 29, 25, 23, 21, 18, 14, 12, 11, 9, 8, 7, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6,
    6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6,
    6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 7, 7, 8, -1, -1, -1, -1, -1, -1,
}
local SLANT_BOT = {
    -1, -1, -1, -1, -1, -1, 119, 120, 120, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121,
    121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121,
    121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 121, 120, 119, 118, 116, 115, 113, 109, 106, 104, 102, 98, 94, 92, 90, 87, 83, 81,
    80, 77, 72, 70, 68, 66, 62, 58, 57, 55, 51, 47, 46, 44, 41, 36, 34, 32, 30, 25, 22, 21, 19, 15, 12, 10, -1, -1, -1, -1, -1, -1,
}
-- The first column whose inside reaches the top row (6), and the first whose inside stops short of the bottom row (121): left of
-- the one the top-left triangle is outside, right of the other the bottom-right one.
local SLANT_LEFT_END, SLANT_RIGHT_START = 50, 79


local function Round(v)
    return math.floor(v + 0.5)
end

-- Pixel crisp: the icon pieces sit on whole physical pixels (SizeKey) and are snapped to the pixel grid with no texel bias,
-- as the other STUwave textures are, so the engine catches any float drift in the anchor chain; where the client has the calls.
local function Crisp(tex)
    if tex.SetSnapToPixelGrid then pcall(tex.SetSnapToPixelGrid, tex, true) end
    if tex.SetTexelSnappingBias then pcall(tex.SetTexelSnappingBias, tex, 0) end
    return tex
end

-- UI units per physical pixel at `frame` (PixelUtil's factor over the frame's effective scale), or nil when the client will
-- not say; then a key's pieces are placed on whole UI units instead.
local function PixelUnit(frame)
    local factor
    local pixelUtil, physical = _G.PixelUtil, _G.GetPhysicalScreenSize
    if type(pixelUtil) == "table" and type(pixelUtil.GetPixelToUIUnitFactor) == "function" then
        local ok, v = pcall(pixelUtil.GetPixelToUIUnitFactor)
        if ok then factor = v end
    elseif type(physical) == "function" then
        local ok, _, h = pcall(physical)
        if ok and type(h) == "number" and not FS.IsSecret(h) and h > 0 then factor = 768 / h end
    end
    if type(factor) ~= "number" or FS.IsSecret(factor) or factor ~= factor or factor <= 0 or factor == math.huge then return nil end
    local scale = 1
    if frame and frame.GetEffectiveScale then
        local ok, v = pcall(frame.GetEffectiveScale, frame)
        if ok and type(v) == "number" and not FS.IsSecret(v) and v > 0 and v < math.huge then scale = v end
    end
    return factor / scale
end

local LATENCY_GREEN = { 0.224, 1.0, 0.078 }   -- #39ff14
local LATENCY_YELLOW = { 1.0, 0.882, 0.302 }
local LATENCY_RED = { 1.0, 0.302, 0.302 }

-- Button name (minus "MicroButton") to glyph file. Mainline and Classic names
-- both appear because this client ships both families.
local GLYPHS = {
    Character = "character", Profession = "professions", Spellbook = "spellbook",
    PlayerSpells = "spellbook", Talent = "talents", Legacy = "legacy",
    QuestLog = "questlog", Guild = "guild", LFD = "lfd", LFG = "lfd",
    Collections = "collections", Help = "help", Store = "store", MainMenu = "mainmenu",
    Achievement = "achievement", EJ = "ej", Housing = "housing",
    PVP = "pvp", Socials = "socials", WorldMap = "worldmap",
}
local GLYPH_GENERIC = "help"

-- What a glyph name draws. Two keys wear OUR OWN baked art, glyphart_<name>.tga (Character's fallback and Legacy: a hand
-- drawn shape on the STUwave gradient with the key's slanted shape baked into its alpha). Every other key draws the GAME's
-- own texture and restyles it live (FS.IconStyle: desaturated, an ADD copy, our MOD ramp, an ADD lift), so no art of the
-- game's is shipped. FS.IconStyleData (generated by tools/assets/synthwave_icons.py --gen-runtime) holds, per glyph, the
-- texture (a file id, or for the class icons a path), the texcoord window of it, the colour family and the boost.
-- Every glyph is an UPRIGHT plain rectangle over the key's inside (the cover's columns, full height): a MaskTexture does not
-- clip on this client, so our cover texture (iconcover_key.tga, the plate colour wherever the key's slanted shape is not)
-- sits over it and under the ring and trims the two outside triangles along the slant. The key leans /, so a narrower
-- rectangle would leave two wedges of the plate without art; the rectangle spans the whole inside instead and the picture
-- is zoomed to fill it: the window of the texture has the rectangle's aspect (cropped at the texture's edge where the
-- glyph's own part of it is too narrow, never stretched), which the generator works out.
--
-- Character wears the class icon of the player (UnitClass's file token, read when the key is built); PvP the faction's
-- emblem. Anything else, and anything the data lacks, falls back to the person glyph.
local OWN_ART = { character = true, legacy = true }

local function IsText(value)
    return type(value) == "string" and not FS.IsSecret(value)
end

-- The spec of a glyph name: { kind = "baked", file } or { kind = "runtime", file, coords, size, limit, zoom, fam, boost }.
-- `faction` is UnitFactionGroup("player") and `class` UnitClass's token; anything that is not a plain string (nil,
-- "Neutral", a secret value, a name nobody drew) gets the free emblem, the person glyph or the generic glyph. Pure, so the
-- harness can walk every name.
local function GlyphSpec(name, faction, class)
    local data = FS.IconStyleData
    local entry
    if data then
        if name == "pvp" then
            entry = data.pvp and (IsText(faction) and data.pvp[faction] or data.pvp.other)
        elseif name == "character" then
            entry = IsText(class) and data.class and data.class[class] or nil
        elseif not OWN_ART[name] then
            entry = data.micro and (data.micro[name] or data.micro[GLYPH_GENERIC])
        end
    end
    if entry then
        return { kind = "runtime", file = entry.file, coords = entry.coords, size = entry.size, limit = entry.limit, zoom = entry.zoom, fam = entry.fam, boost = entry.boost }
    end
    return { kind = "baked", file = ART_DIR .. (OWN_ART[name] and name or "character") .. ".tga" }
end

local function PlayerFaction()
    if type(UnitFactionGroup) ~= "function" then return nil end
    local ok, faction = pcall(UnitFactionGroup, "player")
    if ok and IsText(faction) then return faction end
    return nil
end

local function PlayerClass()
    if type(UnitClass) ~= "function" then return nil end
    local ok, _, token = pcall(UnitClass, "player")
    if ok and IsText(token) then return token end
    return nil
end

-- Window frames whose visibility mirrors a button's "open" state, as a fallback
-- beside SetButtonState. Only one-to-one mappings: PlayerSpellsFrame hosts both
-- the spellbook and talents, so it would light both keys and is left out.
-- Store and WorldMap matter on the Classic family: its UpdateMicroButtons only
-- refreshes those two while the button's parent is MicroMenuContainer, which
-- ours no longer is, so their state comes from the window instead.
local WINDOW_FRAMES = {
    Character = { "CharacterFrame" },
    Spellbook = { "SpellBookFrame" },
    Talent = { "TalentFrame", "PlayerTalentFrame" },
    QuestLog = { "QuestLogFrame" },
    Guild = { "GuildFrame", "CommunitiesFrame" },
    Collections = { "CollectionsJournal" },
    Achievement = { "AchievementFrame" },
    EJ = { "EncounterJournal" },
    Profession = { "ProfessionsBookFrame" },
    MainMenu = { "GameMenuFrame" },
    Store = { "StoreFrame" },
    WorldMap = { "WorldMapFrame" },
    Socials = { "FriendsFrame" },
}

-- Micro buttons, left to right, shown or not. Filled in place by DeriveMicroOrder
-- on first Apply from MicroMenu's own children (Blizzard's game-rule filter and
-- order); one table identity, because the inspect list is refilled from it. Which
-- of them are laid out is decided per reseat by IsShown, since Blizzard shows and
-- hides some (Help, Talent, Housing) after the list is built.
local MICRO_ORDER = {}

-- Blizzard's Camelot candidate order, used only when MicroMenu yields nothing.
-- Global existence is not membership here: this client defines both families.
local MICRO_FALLBACK = {
    "Character", "Profession", "Spellbook", "PlayerSpells", "Talent", "Legacy",
    "Achievement", "QuestLog", "Housing", "Guild", "LFD", "Collections", "EJ",
    "Help", "Store", "MainMenu",
}

-- State keyed by button, never stored on Blizzard's tables.
local keys = setmetatable({}, { __mode = "k" })
local keyList = {}
local pulseState = setmetatable({}, { __mode = "k" })
local pulseToken = setmetatable({}, { __mode = "k" })   -- latest pulse per button, so a stale timer cannot clear a newer pulse

-- Set when a reseat, build or eye placement was blocked by combat lockdown.
local applyPending = false

-- Set while SeatAndStyle runs, so the show/hide hooks its own reparenting can
-- trigger do not start a nested reseat. Assigned below, used by InstallHooks.
local seating = false
local OnShownChanged

local warned = {}
local function Degrade(tag, msg)
    if warned[tag] then return end
    warned[tag] = true
    if FS.LogDegradeOnce then
        FS.LogDegradeOnce("microbars-" .. tag, "|cffff4488Forever STUwave|r: " .. msg)
    end
end

local function Scale()
    return FS.Layout.Scale and FS.Layout.Scale() or 1
end

local function BaseName(name)
    return (name:gsub("MicroButton$", ""))
end

-- A forbidden frame (StoreMicroButton and StoreFrame on this client) throws on
-- every method call from addon code except IsForbidden, which every frame has
-- and is safe to ask. A throw there counts as forbidden. Such a frame is skipped
-- outright: no key, no hooks, no reparent, no layout slot, no chat line.
local function IsForbidden(frame)
    if type(frame) ~= "table" or type(frame.IsForbidden) ~= "function" then return false end
    local ok, forbidden = pcall(frame.IsForbidden, frame)
    return not ok or forbidden == true
end

-------------------------------------------------------------------------------
-- Derived list
-------------------------------------------------------------------------------

-- Keys of our own at the end of the row (MB.AddOwn): plain buttons named like the game's, so the seating, the overlay and the
-- hooks treat them as any other key. The buttons are made when the row is (never with the Action bars module off).
local own, ownOf = {}, {}     -- the declared keys, and button name -> its declaration

local function OwnShown(o)
    return not (o.setting and FS.Config and FS.Config.Get and FS.Config.Get(o.setting) == false)
end

local function BuildOwn(o)
    if o.button then return end
    local name = "ForeverSTUwave" .. o.name .. "MicroButton"
    local b = CreateFrame("Button", name, UIParent)
    o.button, ownOf[name] = b, o
    b:SetSize(KEY_W, KEY_H)
    if b.RegisterForClicks then b:RegisterForClicks("LeftButtonUp") end
    local function Tip(self)
        local tip = _G.GameTooltip
        if not tip then return end
        local title, line = o.tip()
        tip:SetOwner(self, "ANCHOR_TOP", 0, 8)
        tip:SetText(title, 1, 1, 1)
        if line then tip:AddLine(line, nil, nil, nil, true) end
        tip:Show()
    end
    b:SetScript("OnEnter", Tip)
    -- the click can change what the tip says, so one that is up is written again
    b:SetScript("OnClick", function(self)
        o.click()
        local tip = _G.GameTooltip
        if tip and tip.IsOwned and tip:IsOwned(self) then Tip(self) end
    end)
    b:SetScript("OnLeave", function() if _G.GameTooltip then _G.GameTooltip:Hide() end end)
    b:SetShown(OwnShown(o))
    MICRO_ORDER[#MICRO_ORDER + 1] = name
    if o.setting and FS.Config and FS.Config.OnChange then
        FS.Config.OnChange(o.setting, function() b:SetShown(OwnShown(o)) end)
    end
end

local microInspect = {}

local function SyncInspect(names)
    for i = #microInspect, 1, -1 do microInspect[i] = nil end
    for _, name in ipairs(names) do
        microInspect[#microInspect + 1] = { name = name, guard = "fsMicroKey" }
    end
end

local microDerived = false

-- Runs once, before any reparent: afterwards the buttons are no longer
-- MicroMenu children, so every later reseat reuses the cached list. Shown state
-- is ignored on purpose: a child is a real micro button when Blizzard's own
-- AddButton gave it a layoutIndex (the game-rule filter already ran), and a
-- button hidden now (Help, Talent, Housing) can be shown later, so every one
-- gets a key and the layout picks the shown ones per reseat.
local function DeriveMicroOrder()
    if microDerived then return end
    microDerived = true

    local found = {}
    local menu = _G.MicroMenu
    if menu and type(menu.GetChildren) == "function" then
        pcall(function()
            for _, child in ipairs({ menu:GetChildren() }) do
                local ok, name, index = pcall(function()
                    if IsForbidden(child) then return nil end
                    return child:GetName(), child.layoutIndex
                end)
                if ok and not FS.IsSecret(name) and not FS.IsSecret(index)
                    and type(name) == "string" and type(index) == "number"
                    and name:find("MicroButton$")
                then
                    found[#found + 1] = { name = name, index = index }
                end
            end
        end)
    end

    table.sort(found, function(a, b)
        if a.index ~= b.index then return a.index < b.index end
        return a.name < b.name
    end)

    for _, entry in ipairs(found) do
        MICRO_ORDER[#MICRO_ORDER + 1] = entry.name
    end

    if #MICRO_ORDER == 0 then
        for _, base in ipairs(MICRO_FALLBACK) do
            local name = base .. "MicroButton"
            if _G[name] and not IsForbidden(_G[name]) then MICRO_ORDER[#MICRO_ORDER + 1] = name end
        end
        Degrade("list-fallback", "MicroMenu children unavailable, micro bar using Blizzard's default button order")
    end

    SyncInspect(MICRO_ORDER)
    for _, o in ipairs(own) do BuildOwn(o) end
end

-------------------------------------------------------------------------------
-- Visual state
-------------------------------------------------------------------------------

-- Pure: flags in, a description of every layer out. Painting is separate so the
-- state table can be checked without a renderer.
local function ComputeVisual(f, accent, ledTint)
    local v = {
        plate = PLATE_NORMAL,
        edgeColor = accent, edgeA = 0.35,
        glyph = GLYPH_TINT.idle, glyphA = 1, glyphDesat = false,
        glowColor = accent, glowA = 0,
        ledColor = ledTint or accent, ledA = 0.6,
        pip = false, flash = false,
    }

    v.mark = f.mark == true
    if f.disabled then
        v.glyph, v.glyphA, v.glyphDesat = GLYPH_TINT.off, GLYPH_TINT.off[4], GLYPH_TINT.off.desaturate == true
        v.edgeA = 0.15
        v.ledA = 0
    else
        if f.active then
            v.edgeA = 1
            v.ledA = 1
            v.glyph = GLYPH_TINT.hot
            v.pip = true
        end
        if f.hover then
            v.edgeA = math.max(v.edgeA, 0.9)
            v.glowA = 0.5
            v.glyph = GLYPH_TINT.hot
            v.ledA = 1
        end
        if f.pressed then
            v.plate = PLATE_PRESSED
            v.edgeColor, v.edgeA = PINK, 1
            v.glyph = GLYPH_TINT.hot
            v.glowColor, v.glowA = PINK, 0.35
            v.ledColor, v.ledA = PINK, 1
        end
    end

    -- the iron themes: the key's one texel ring is the plate's line colour at full strength (a dim, accent coloured ring is
    -- Synthwave's); a pressed key keeps its pink
    local mats = FS.ThemeMaterials
    if mats and mats.IsIron and mats.IsIron() and not f.pressed and FS.Theme and FS.Theme.COLOR_BORDER then
        v.edgeColor, v.edgeA = FS.Theme.COLOR_BORDER, f.disabled and 0.5 or 1
    end

    -- A pulse is the button asking to be opened; once it is open it stops.
    v.flash = (f.flash and not f.active) and true or false
    return v
end

local function Tint(tex, c, a)
    tex:SetVertexColor(c[1], c[2], c[3], a or c[4] or 1)
end

-- The micro menu's icon style (the setting icons.microstyle): "stock" (the default) shows the game's own textures in their own
-- colours, upright and cut to the key by the cover; "gradient" restyles them live (FS.IconStyle). Our own baked keys
-- (Legacy, the person glyph) are not the game's and look the same in both.
local STYLE_SETTING = {
    key = "icons.microstyle", default = "stock", label = "Micro menu icons",
    tip = "Stock shows the game's own icons. Gradient draws the micro menu icons in the STUwave colours.",
}
local STYLES = { "stock", "gradient" }
local WHITE = { 1, 1, 1, 1 }

if FS.Config and FS.Config.RegisterDefault then
    FS.Config.RegisterDefault(STYLE_SETTING.key, STYLE_SETTING.default)
end

-- "stock" unless the setting says "gradient"; any other value, or no Config, is the default. Read from Config when the
-- file loads, at login and whenever the setting changes (below), never per paint.
local function ReadStyle()
    local config = FS.Config
    local value = config and config.Get and config.Get(STYLE_SETTING.key)
    if value == "gradient" then return "gradient" end
    return "stock"
end

local style = ReadStyle()

-- Cached: it changes only after the OnChange callback below or at login, so every write of the setting must go through
-- Config.Set (a raw write to the saved table would leave this stale).
local function Style()
    return style
end

-- The window { l, r, t, b } of a runtime glyph's texture to show in a rectangle of `aspect` (width over height): the data's
-- window has the nominal key's aspect; when the layout makes the keys narrower the window narrows to match, at the same
-- height and centre, so the picture is never squeezed sideways. It stays inside the glyph's own part of the texture (`limit`:
-- a button frame or a neighbouring atlas cell must never show); a width that would not fit there shrinks the height instead.
-- Without an aspect (before the key is sized) the data's window is used as it is. Pure, so the harness can walk every glyph.
local function FitWindow(spec, aspect)
    local c, size, limit = spec.coords, spec.size, spec.limit
    if type(aspect) ~= "number" or aspect ~= aspect or aspect <= 0 or aspect == math.huge or not (size and limit) then
        return c[1], c[2], c[3], c[4]
    end
    local tw, th = size[1], size[2]
    local h = (c[4] - c[3]) * th
    local w = aspect * h
    local limitW = (limit[2] - limit[1]) * tw
    if w > limitW then
        w = limitW
        h = w / aspect
    end
    local cx, cy = (c[1] + c[2]) / 2 * tw, (c[3] + c[4]) / 2 * th
    cx = math.min(math.max(cx, limit[1] * tw + w / 2), limit[2] * tw - w / 2)
    cy = math.min(math.max(cy, limit[3] * th + h / 2), limit[4] * th - h / 2)
    return (cx - w / 2) / tw, (cx + w / 2) / tw, (cy - h / 2) / th, (cy + h / 2) / th
end

-- A glyph's window and the aspect it is drawn at. Most glyphs fill their rectangle: FitWindow's window, no drawn aspect (nil).
-- A spec with a `zoom` in (0, 1] shows more of the picture instead: the window is as wide as the fill window but its height
-- grows from the fill window's (zoom 0, the close-up crop) to the glyph's whole part of the texture (zoom 1, `limit`), centred
-- the same and kept inside the limit; the picture is then drawn in a narrower rectangle of its own aspect (the third result,
-- width over height) so nothing is stretched. `drawAspect` is the aspect of the rectangle as it was snapped to pixels: the
-- window's width follows it at the same height. Pure, so the harness can walk every glyph.
local function GlyphView(spec, aspect, drawAspect)
    local l, r, t, b = FitWindow(spec, aspect)
    local zoom, size, limit = spec.zoom, spec.size, spec.limit
    if type(zoom) ~= "number" or zoom ~= zoom or zoom <= 0 or not (size and limit)
        or type(aspect) ~= "number" or aspect ~= aspect or aspect <= 0 or aspect == math.huge then
        return l, r, t, b, nil
    end
    local tw, th = size[1], size[2]
    local w, h = (r - l) * tw, (b - t) * th
    h = h + math.min(zoom, 1) * ((limit[4] - limit[3]) * th - h)
    local own = w / h
    if type(drawAspect) == "number" and drawAspect == drawAspect and drawAspect > 0 and drawAspect < math.huge then
        w = drawAspect * h
        local limitW = (limit[2] - limit[1]) * tw
        if w > limitW then   -- a snapped rectangle a hair wider than the window's own aspect: a hair less height, never stretched
            w = limitW
            h = w / drawAspect
        end
    end
    local cx, cy = (l + r) / 2 * tw, (spec.coords[3] + spec.coords[4]) / 2 * th
    cx = math.min(math.max(cx, limit[1] * tw + w / 2), limit[2] * tw - w / 2)
    cy = math.min(math.max(cy, limit[3] * th + h / 2), limit[4] * th - h / 2)
    return (cx - w / 2) / tw, (cx + w / 2) / tw, (cy - h / 2) / th, (cy + h / 2) / th, own
end

-- Writes a runtime key's window to the glyph and to its ADD copy, which must show the same one (texture writes only).
-- The keys at the two ends of the row. A key's art is an upright rectangle and the cover paints the plate colour over the two
-- triangles outside the slant; between keys a neighbour sits over them, but at the row ends they showed as dark wedges on the
-- deck (live 2026-11-19). On the first key the columns of the top-left triangle, on the last those of the bottom-right one, are
-- drawn as one physical pixel wide strips of the art instead, each only as tall as the key's inside in that column, and the
-- cover is cropped to the rest: the art is whole and the corner is empty. Under the stock micro style only (the gradient look's
-- overlays are not stripped; those ends keep the cover). Our own textures on our overlay, so legal in combat.
local function StripEnds(key)
    local g = key.geo
    if not g then return end
    key.strips = key.strips or {}
    local strips, used = key.strips, 0
    local on = key.rowEnd ~= nil and key.spec.kind == "runtime" and Style() == "stock" and g.px ~= nil
    key.stripStyle = Style()
    local l, r, t, b = GlyphView(key.spec, key.aspect, key.drawAspect)
    local function Place(tex, x0, y0, x1, y1)
        tex:ClearAllPoints()
        tex:SetPoint("TOPLEFT", key.ov, "TOPLEFT", x0, -y0)
        tex:SetPoint("BOTTOMRIGHT", key.ov, "BOTTOMRIGHT", -(g.w - x1), g.h - y1)
    end
    local cl, cr = g.left, g.w - g.right          -- the cover's span
    local gx0, gx1 = g.gl, g.w - g.gr               -- the art's span
    local a0, a1 = gx0, gx1                         -- the part of the art drawn whole
    local cu0, cu1 = 0, 1
    if on then
        local px, cw, ch = g.px, cl and (cr - cl), g.bottom - g.top
        local function U(x) return l + (x - gx0) / (gx1 - gx0) * (r - l) end
        local function V(y) return t + (y - g.top) / ch * (b - t) end
        local function Snap(v) return Round(v / px) * px end
        local function Strip(x)
            local col = math.floor((x + px / 2 - g.left) / cw * COVER_TEX)
            local top, low = SLANT_TOP[col + 1], SLANT_BOT[col + 1]
            if not top or top < 0 then return end
            local y0, y1 = Snap(g.top + top / COVER_TEX * ch), Snap(g.top + (low + 1) / COVER_TEX * ch)
            local x0, x1 = math.max(x, gx0), math.min(x + px, gx1)
            if x1 <= x0 or y1 <= y0 then return end
            used = used + 1
            local s = strips[used]
            if not s then
                s = Crisp(key.fx:CreateTexture(nil, "ARTWORK", nil, GLYPH_SUBLEVEL))
                strips[used] = s
            end
            s:SetTexture(key.spec.file)
            Place(s, x0, y0, x1, y1)
            s:SetTexCoord(U(x0), U(x1), V(y0), V(y1))
            s:Show()
        end
        if key.rowEnd == "first" or key.rowEnd == "both" then
            local cut = Snap(g.left + SLANT_LEFT_END / COVER_TEX * cw)
            for x = Snap(g.left), cut - px / 2, px do Strip(x) end
            cu0, a0 = (cut - g.left) / cw, math.max(a0, cut)
            cl = cut
        end
        if key.rowEnd == "last" or key.rowEnd == "both" then
            local cut = Snap(g.left + SLANT_RIGHT_START / COVER_TEX * cw)
            for x = cut, g.w - g.right - px / 2, px do Strip(x) end
            cu1, a1 = (cut - g.left) / cw, math.min(a1, cut)
            cr = cut
        end
        if a1 > a0 then
            Place(key.glyph, a0, g.top, a1, g.bottom)
            key.glyph:SetTexCoord(U(a0), U(a1), t, b)
        end
    else
        Place(key.glyph, gx0, g.top, gx1, g.bottom)
        key.glyph:SetTexCoord(l, r, t, b)
    end
    if key.cover then
        key.cover:SetTexCoord(cu0, cu1, 0, 1)
        Place(key.cover, cl, g.top, cr, g.bottom)
    end
    for i = used + 1, #strips do strips[i]:Hide() end
    key.stripCount = used
    if key.stripPaint then
        local p = key.stripPaint
        for i = 1, used do
            Tint(strips[i], p[1], p[2])
            strips[i]:SetDesaturated(p[3])
        end
    end
end

local function SetWindow(key)
    if key.spec.kind ~= "runtime" then return end
    local l, r, t, b = GlyphView(key.spec, key.aspect, key.drawAspect)
    key.glyph:SetTexCoord(l, r, t, b)
    if key.chain then key.chain.boost:SetTexCoord(l, r, t, b) end
    StripEnds(key)
end

local function Paint(key, v)
    Tint(key.plate, v.plate)
    Tint(key.edge, v.edgeColor, v.edgeA)
    local runtime = key.spec.kind == "runtime" and key.chain
    if runtime and Style() == "stock" then
        -- the game's own colours: untinted, grey only when the key is disabled (that is state, not style)
        FS.IconStyle.Release(key.chain)
        local tint = v.glyphDesat and v.glyph or WHITE
        Tint(key.glyph, tint, v.glyphA)
        key.glyph:SetDesaturated(v.glyphDesat)
        -- the end strips wear what the art wears
        key.stripPaint = { tint, v.glyphA, v.glyphDesat }
        if key.stripStyle ~= "stock" then StripEnds(key) end
        for i = 1, key.stripCount or 0 do
            Tint(key.strips[i], tint, v.glyphA)
            key.strips[i]:SetDesaturated(v.glyphDesat)
        end
    elseif runtime then
        key.stripPaint = nil
        if key.stripStyle == "stock" then StripEnds(key) end
        Tint(key.glyph, v.glyph, v.glyphA)
        -- the game's texture wears a look: the base stays grey, the ramp supplies the colour (grey too when disabled)
        if not key.chain.active then
            FS.IconStyle.Dress(key.chain, key.spec.file, nil, key.spec)
            -- Dress writes no coords, so the ADD copy should keep its window; this guards against a client that resets
            -- texcoords on SetTexture (not confirmable offline)
            SetWindow(key)
        end
        key.glyph:SetDesaturated(true)
        -- a disabled key (dimmed and grey) drops the MOD ramp as a dimmed spell tile does: the ramp ignores alpha
        FS.IconStyle.Sync(key.chain, { r = v.glyph[1], g = v.glyph[2], b = v.glyph[3], a = v.glyphA, desat = v.glyphDesat, shown = true,
            noMod = v.glyphA < 1 or v.glyphDesat })
    else
        Tint(key.glyph, v.glyph, v.glyphA)
        key.glyph:SetDesaturated(v.glyphDesat)
    end
    Tint(key.hoverGlow, v.glowColor, v.glowA)
    key.hoverGlow:SetShown(v.glowA > 0)
    Tint(key.led, v.ledColor, v.ledA)
    key.led:SetShown(v.ledA > 0)
    key.pip:SetShown(v.pip)
    if v.mark and not key.mark then
        -- a still dot in the corner: something new behind this key (only our own keys ask for it)
        local s = key.scale or 1
        key.mark = key.fx:CreateTexture(nil, "OVERLAY", nil, 3)
        key.mark:SetTexture(TEX_DOT)
        key.mark:SetBlendMode("ADD")
        Tint(key.mark, PINK, 1)
        key.mark:SetSize(FLASH_PIP_SIZE * s, FLASH_PIP_SIZE * s)
        key.mark:SetPoint("CENTER", key.ov, "TOPRIGHT", FLASH_PIP_X * s, FLASH_PIP_Y * s)
    end
    if key.mark then key.mark:SetShown(v.mark) end

    if v.flash then
        key.flashHost:Show()
        if not key.pulsing then
            key.pulsing = true
            if key.pulse then key.pulse:Play() end
        end
    else
        if key.pulsing then
            key.pulsing = false
            if key.pulse then key.pulse:Stop() end
        end
        key.flashHost:Hide()
    end
end

local function ApplyKeyState(key)
    if not key.plate then return end
    Paint(key, ComputeVisual(key.flags, key.accent, key.ledTint))
end

local function SetFlag(key, name, value)
    value = value and true or false
    if key.flags[name] == value then return end
    key.flags[name] = value
    ApplyKeyState(key)
end

-------------------------------------------------------------------------------
-- Key construction
-------------------------------------------------------------------------------

-- `keyW` is the design width the layout settled on (KEY_W, or less when more keys
-- are shown than the slot holds); the overlay itself follows its button.
local function SizeKey(key, s, keyW)
    key.scale, key.keyW = s, keyW
    local w, h = (keyW or KEY_W) * s, KEY_H * s

    if key.spec.kind == "runtime" then
        -- The glyph and the cover are rectangles of the key's full height over the key's inside (the cover's columns), the
        -- cover over the glyph. Edges on whole physical pixels where the client says what one is.
        local data = FS.IconStyleData
        local px = PixelUnit(key.ov)
        local function Edge(v)
            if px then return Round(v / px) * px end
            return Round(v)
        end
        local cover = data.cover
        -- the height too: the top edge is the key's own, the bottom one is moved so the rectangle is a whole number of pixels
        local top, bottom = Edge(0), Edge(h)
        local function PlaceAt(tex, left, right)   -- the offsets of its two corners from the key's left and right edges
            tex:ClearAllPoints()
            tex:SetPoint("TOPLEFT", key.ov, "TOPLEFT", left, -top)
            tex:SetPoint("BOTTOMRIGHT", key.ov, "BOTTOMRIGHT", -right, h - bottom)
        end
        local left, right = Edge(cover.x0 * w), Edge((1 - cover.x1) * w)
        PlaceAt(key.cover, left, right)
        key.geo = { left = left, right = right, top = top, bottom = bottom, w = w, h = h, px = px }
        -- the rectangle as drawn (snapped edges): the glyph's window is refitted to its aspect, so a key the layout made
        -- narrower is not squeezed sideways
        local rw = w - left - right
        local rh = bottom - top
        key.aspect = rh > 0 and rw / rh or nil
        key.drawAspect = nil   -- defensive: a key re-sized as a spec without a zoom must not keep the last spec's drawn aspect
        -- a zoomed-out glyph shows more of the picture in a narrower rectangle of its own aspect, centred in the inside
        -- (the plate shows at the two sides); the others fill it
        local own = select(5, GlyphView(key.spec, key.aspect))
        if own and rh > 0 then
            local gw = Round(math.min(own * rh, rw) / (px or 1)) * (px or 1)
            local gl = Edge(left + (rw - gw) / 2)
            left, right = gl, Edge(w - gl - gw)
            key.drawAspect = (w - left - right) / rh
        end
        PlaceAt(key.glyph, left, right)
        key.geo.gl, key.geo.gr = left, right
        SetWindow(key)
    else
        -- The art covers the key: the square baked texture is stretched to the key's size and cropped (texcoords) to
        -- the fixed central band of rows that holds the key's slanted shape (BAKED_PAD), so the shape always lands on
        -- the plate and the overflow is cut. The ring over it hides any rounding at the edge.
        key.glyph:SetTexCoord(0, 1, BAKED_PAD, 1 - BAKED_PAD)
        key.glyph:SetSize(w, h)
        key.glyph:ClearAllPoints()
        key.glyph:SetPoint("CENTER", key.ov, "CENTER", 0, 0)
    end

    key.hoverGlow:SetSize(w * HOVER_GLOW_W, h * HOVER_GLOW_H)
    key.hoverGlow:ClearAllPoints()
    key.hoverGlow:SetPoint("CENTER", key.ov, "CENTER", 0, 0)

    key.flashGlow:SetSize(w * FLASH_GLOW_W, h * FLASH_GLOW_H)
    key.flashGlow:ClearAllPoints()
    key.flashGlow:SetPoint("CENTER", key.ov, "CENTER", 0, 0)

    key.led:SetSize(LED_W * s, LED_H * s)
    key.led:ClearAllPoints()
    key.led:SetPoint("BOTTOM", key.ov, "BOTTOM", LED_X * s, LED_Y * s)

    key.pip:SetSize(PIP_SIZE * s, PIP_SIZE * s)
    key.pip:ClearAllPoints()
    key.pip:SetPoint("CENTER", key.ov, "TOP", PIP_X * s, PIP_Y * s)

    key.flashPip:SetSize(FLASH_PIP_SIZE * s, FLASH_PIP_SIZE * s)
    key.flashPip:ClearAllPoints()
    key.flashPip:SetPoint("CENTER", key.ov, "TOPRIGHT", FLASH_PIP_X * s, FLASH_PIP_Y * s)
end

-- Points a key's glyph at a spec: the game's texture with its chain and cover (built the first time a key needs them),
-- or our own baked art with those released. Texture writes and, the first time, texture creation on our own overlay frame;
-- run at build and again when the player's class or faction turns out to have been unknown at build time.
local function ApplySpec(key, spec)
    key.spec = spec
    key.glyph:SetTexture(spec.file)
    if spec.kind ~= "runtime" then
        if key.chain then FS.IconStyle.Release(key.chain) end
        if key.cover then key.cover:Hide() end
        return
    end
    local data, fx = FS.IconStyleData, key.fx
    if not key.chain then
        key.cover = Crisp(fx:CreateTexture(nil, "ARTWORK", nil, GLYPH_SUBLEVEL + FS.IconStyle.TOP_OFFSET + 1))
        key.cover:SetTexture(MEDIA .. data.cover.file)
        -- the baked cover is violet black: a plain black under the framed themes, the plate's own shade there
        if Framed() and key.cover.SetDesaturated then key.cover:SetDesaturated(true) end
        -- the ramp and the lift span the cover's rectangle, the ADD copy follows the glyph
        key.chain = FS.IconStyle.NewChain(key.glyph, fx, "ARTWORK", GLYPH_SUBLEVEL, key.cover)
        for _, tex in ipairs({ key.chain.boost, key.chain.mod, key.chain.lift }) do Crisp(tex) end
    end
    key.cover:Show()
    if not FS.IconStyle.Dress(key.chain, spec.file, nil, spec) then
        error("no ramp for family " .. tostring(spec.fam))
    end
    SetWindow(key)
end

-- Creates the overlay frames and textures. Frames are created with the mouse
-- already off; the plate sits on `ov` (nothing under it: the triangles outside
-- the parallelogram are transparent so the deck shows through), everything lit
-- sits on `fx`, one level higher, so a neighbour's glow is not cut by this key's
-- plate.
local function PopulateKey(key, button, spec)
    local ov = key.ov
    ov:SetAllPoints(button)

    -- the theme's own key art where it bakes one (the iron themes: the same leaning shape as one texel steps and a one texel ring,
    -- drawn with the nearest filter so the stairs stay crisp); Synthwave and every other theme get the files they always got
    local T = FS.Theme
    local mats = FS.ThemeMaterials
    local iron = mats and mats.IsIron and mats.IsIron() or false
    local function Art(path) return (T and T.Tex and T.Tex(path)) or path end
    local function SetArt(tex, path)
        if iron then tex:SetTexture(Art(path), nil, nil, "NEAREST") else tex:SetTexture(Art(path)) end
    end
    key.plate = ov:CreateTexture(nil, "ARTWORK", nil, 0)
    SetArt(key.plate, TEX_PLATE)
    key.plate:SetAllPoints(ov)

    local fx = CreateFrame("Frame", nil, ov)
    fx:EnableMouse(false)
    fx:SetFrameLevel(ov:GetFrameLevel() + 5)
    fx:SetAllPoints(ov)
    key.fx = fx

    key.hoverGlow = fx:CreateTexture(nil, "BACKGROUND", nil, 0)
    key.hoverGlow:SetTexture(TEX_GLOW)
    if FS.Theme and FS.Theme.MuteGlow then FS.Theme.MuteGlow(key.hoverGlow) end
    key.hoverGlow:SetBlendMode("ADD")

    key.edge = fx:CreateTexture(nil, "ARTWORK", nil, 0)
    SetArt(key.edge, TEX_EDGE)
    key.edge:SetAllPoints(ov)

    -- Under the edge (ARTWORK 0), so the key's ring still draws over the icon; the LED and pip stay above. The glyph
    -- and its overlays take the lowest sublevels (GLYPH_SUBLEVEL up, the cover last), the ring is above them
    -- all. No MaskTexture here: it does not clip on this client (Theme.lua, FILL_CORNER_TEXTURE). Baked art carries the
    -- key's slanted shape in its alpha; the game's textures get the cover over them (SizeKey).
    key.glyph = Crisp(fx:CreateTexture(nil, "ARTWORK", nil, GLYPH_SUBLEVEL))
    ApplySpec(key, spec)

    key.led = fx:CreateTexture(nil, "OVERLAY", nil, 1)
    key.led:SetTexture(TEX_LED)

    key.pip = fx:CreateTexture(nil, "OVERLAY", nil, 2)
    key.pip:SetTexture(TEX_DOT)
    key.pip:SetBlendMode("ADD")
    Tint(key.pip, key.accent, 1)

    -- Notification layers live on their own host so one alpha animation pulses
    -- the glow and the dot together.
    local flashHost = CreateFrame("Frame", nil, fx)
    flashHost:EnableMouse(false)
    flashHost:SetFrameLevel(fx:GetFrameLevel() + 1)
    flashHost:SetAllPoints(ov)
    flashHost:Hide()
    key.flashHost = flashHost

    key.flashGlow = flashHost:CreateTexture(nil, "BACKGROUND", nil, 0)
    key.flashGlow:SetTexture(TEX_GLOW)
    if FS.Theme and FS.Theme.MuteGlow then FS.Theme.MuteGlow(key.flashGlow) end
    key.flashGlow:SetBlendMode("ADD")
    Tint(key.flashGlow, PINK, 0.8)

    key.flashPip = flashHost:CreateTexture(nil, "OVERLAY", nil, 3)
    key.flashPip:SetTexture(TEX_DOT)
    key.flashPip:SetBlendMode("ADD")
    Tint(key.flashPip, PINK, 1)

    if flashHost.CreateAnimationGroup then
        local group = flashHost:CreateAnimationGroup()
        group:SetLooping("BOUNCE")
        local alpha = group:CreateAnimation("Alpha")
        alpha:SetFromAlpha(0.3)
        alpha:SetToAlpha(1)
        alpha:SetDuration(0.8)
        alpha:SetSmoothing("IN_OUT")
        key.pulse = group
    end

    SizeKey(key, Scale(), KEY_W)
end

-- Latency tint for the main-menu key's LED, only while that button is shown.
local function LatencyColor(ms)
    if ms < 100 then return LATENCY_GREEN end
    if ms < 250 then return LATENCY_YELLOW end
    return LATENCY_RED
end

local function RefreshLatency(key)
    if type(GetNetStats) ~= "function" then return end
    local ok, _, _, home = pcall(GetNetStats)
    if not ok or FS.IsSecret(home) or type(home) ~= "number" then return end
    local color = LatencyColor(home)
    if key.ledTint ~= color then
        key.ledTint = color
        ApplyKeyState(key)
    end
end

local function StartLatency(key)
    if key.ticker or not (C_Timer and C_Timer.NewTicker) then return end
    RefreshLatency(key)
    key.ticker = C_Timer.NewTicker(5, function() RefreshLatency(key) end)
end

local function StopLatency(key)
    if key.ticker then
        key.ticker:Cancel()
        key.ticker = nil
    end
end

-- Calls cb whenever `region` is shown or hidden. A Frame also gets its script
-- hooks, since a parent's show cascades without calling the Lua :Show().
local function WatchShown(region, cb)
    if type(hooksecurefunc) ~= "function" then return end
    for _, method in ipairs({ "Show", "Hide", "SetShown" }) do
        if type(region[method]) == "function" then
            pcall(hooksecurefunc, region, method, cb)
        end
    end
    if region.HookScript and region.HasScript then
        for _, script in ipairs({ "OnShow", "OnHide" }) do
            if region:HasScript(script) then pcall(region.HookScript, region, script, cb) end
        end
    end
end

local function WindowOpen(key)
    for _, name in ipairs(key.windows) do
        local frame = _G[name]
        if frame and not IsForbidden(frame) and frame.IsShown and frame:IsShown() then return true end
    end
    return false
end

-- Open means the button is held pushed (SetButtonState "PUSHED", lock) or its
-- window is up.
local function RefreshActive(key)
    local f = key.flags
    SetFlag(key, "active", f.pushedLock or f.window)
end

local function SyncWindow(key)
    key.flags.window = WindowOpen(key)
    RefreshActive(key)
end

-- Frames can be load-on-demand, so this runs at build and on ADDON_LOADED.
-- Returns true when it hooked a window it had not hooked before.
local function HookWindows(key)
    local hookedNew = false
    for _, name in ipairs(key.windows) do
        local frame = _G[name]
        if frame and not key.windowHooked[name] and not IsForbidden(frame) and frame.HookScript then
            -- the kit keeps a script hook off the world map, where one taints the quest pins it makes in combat
            local kit = FS.ControlKit
            local hook = kit and kit.HookScript or function(f, script, fn) f:HookScript(script, fn) end
            local ok = pcall(function()
                hook(frame, "OnShow", function() SyncWindow(key) end)
                hook(frame, "OnHide", function() SyncWindow(key) end)
            end)
            if ok then
                key.windowHooked[name] = true
                hookedNew = true
            end
        end
    end
    key.flags.window = WindowOpen(key)
    return hookedNew
end

-- Keeps GameTooltip above the deck: the deck is at the screen bottom, and
-- Blizzard anchors micro tooltips to the button's right.
local function ReanchorTooltip(button)
    local tip = _G.GameTooltip
    if not tip or not tip.IsOwned then return end
    local ok, owned = pcall(tip.IsOwned, tip, button)
    if not ok or owned ~= true then return end
    if type(tip.SetAnchorType) == "function" then
        if pcall(tip.SetAnchorType, tip, "ANCHOR_TOP", 0, 8) then return end
    end
    pcall(function()
        tip:ClearAllPoints()
        tip:SetPoint("BOTTOM", button, "TOP", 0, 8)
    end)
end

local function InstallHooks(key, button)
    button:HookScript("OnEnter", function(self)
        SetFlag(key, "hover", true)
        ReanchorTooltip(self)
    end)
    button:HookScript("OnLeave", function()
        SetFlag(key, "pressed", false)
        SetFlag(key, "hover", false)
    end)
    button:HookScript("OnMouseDown", function() SetFlag(key, "pressed", true) end)
    button:HookScript("OnMouseUp", function() SetFlag(key, "pressed", false) end)

    -- Enable and disable fire the handlers even for a disabled button's motion
    -- scripts, and IsEnabled is the source of truth either way.
    local function SyncEnabled()
        local ok, enabled = pcall(button.IsEnabled, button)
        if ok then SetFlag(key, "disabled", enabled == false) end
    end
    pcall(button.HookScript, button, "OnEnable", SyncEnabled)
    pcall(button.HookScript, button, "OnDisable", SyncEnabled)
    SyncEnabled()

    button:HookScript("OnHide", function()
        key.flags.hover, key.flags.pressed = false, false
        ApplyKeyState(key)
        OnShownChanged()
    end)
    -- Blizzard shows and hides some buttons after the bar is built; the layout
    -- only counts shown ones, so it has to follow.
    button:HookScript("OnShow", function() OnShownChanged() end)

    -- Blizzard re-anchors the tooltip to ANCHOR_RIGHT on every enable, disable and
    -- hover re-evaluation, and the main menu button's OnUpdate re-runs the
    -- performance tooltip (default anchor) while hovered. Each snaps it off our
    -- ANCHOR_TOP placement, so each is hooked to put it back. Once per button.
    if type(hooksecurefunc) == "function" and type(button.EvaluateTooltipVisibility) == "function" then
        pcall(hooksecurefunc, button, "EvaluateTooltipVisibility", function() ReanchorTooltip(button) end)
    end

    if type(hooksecurefunc) == "function" and type(button.SetButtonState) == "function" then
        pcall(hooksecurefunc, button, "SetButtonState", function(_, state, lock)
            if state == "PUSHED" and lock then
                key.flags.pushedLock = true
            elseif state == "NORMAL" then
                key.flags.pushedLock = false
            end
            RefreshActive(key)
        end)
    end
    if type(button.GetButtonState) == "function" then
        local ok, state = pcall(button.GetButtonState, button)
        if ok and state == "PUSHED" then key.flags.pushedLock = true end
    end

    HookWindows(key)
    RefreshActive(key)

    -- Flash is a Lua-driven pulse (MicroButtonPulse, hooked below) or, on
    -- Mainline-style buttons, a shown NotificationOverlay.
    key.syncFlash = function()
        local on = pulseState[button] == true
        local overlay = button.NotificationOverlay
        if overlay and type(overlay.IsShown) == "function" then
            on = on or overlay:IsShown() == true
        end
        SetFlag(key, "flash", on)
    end
    if button.NotificationOverlay then
        pcall(WatchShown, button.NotificationOverlay, key.syncFlash)
    end
    key.syncFlash()

    if key.baseName == "MainMenu" then
        button:HookScript("OnShow", function() StartLatency(key) end)
        button:HookScript("OnHide", function() StopLatency(key) end)
        if button:IsVisible() then StartLatency(key) end
    end
end

-- Blizzard art bigger than the 34x26 key pokes out past the overlay: the
-- atlas-sized Background and PushedBackground (~32x41), the Character button's
-- portrait shadows, the main menu button's performance bar (19x39, 2 below) and,
-- on Mainline, the NotificationOverlay bell (6 above the key). Blizzard only
-- Shows and Hides these, never SetAlpha, so alpha 0 sticks. IsShown ignores
-- alpha, so the NotificationOverlay still reads shown, which syncFlash relies on.
local FADE_FIELDS = { "Background", "PushedBackground", "Shadow", "PushedShadow", "MainMenuBarPerformanceBar" }
-- The flash regions are the exception: UIFrameFlash writes their alpha every
-- frame (FlashContent atlas-sized on Mainline, Classic's Flash 64x64), so alpha
-- cannot hold them. They are pinned to the button's own rect (so an atlas-sized
-- one cannot spill past the key) and hidden through their vertex colour alpha
-- instead (HideFlashRegion), which UIFrameFlash never writes; our own flashHost
-- (flashGlow + flashPip) paints the pulse. Without the vertex hide they would
-- show in the plate's transparent corner triangles for the whole pulse.
local PIN_FIELDS = { "FlashContent", "Flash" }

-- The button's OWN texture regions are the other half: the plate is a leaning
-- parallelogram with transparent corner triangles, so the button's normal,
-- pushed, disabled and highlight textures (and the Character portrait, the guild
-- emblem) would show through them. Unlike the fields above, Blizzard WRITES
-- these regions' alpha (MainMenuBarMicroButtonMixin:OnEnter/OnLeave toggle the
-- normal texture, SetPushed/SetNormal the highlight's) and re-points them with
-- Set<State>Atlas on state changes (LoadMicroButtonTextures, the main menu
-- button's latency art), so alpha 0 alone does not stick. Two re-assertions:
-- a post-hook on each region's own SetAlpha (whoever writes it, it ends at 0),
-- and post-hooks on the button's atlas/texture setters, which can create a
-- region that did not exist at build time. The button itself is never touched.
-- The flash regions are NOT in this set: UIFrameFlash owns their alpha (above).
-- Mainline buttons also inherit QuickKeybindButtonTemplate's
-- QuickKeybindHighlightTexture (shown only in quick-keybind mode, alpha written
-- by Blizzard_QuickKeybind); it is a direct Texture region, so this sweep fades
-- it too. That costs nothing: the cue would sit under our plate anyway (the
-- overlay is a frame above the button), so the sweep deliberately does not
-- exclude it and keybind mode shows no highlight on the keys.
local ART_ACCESSORS = { "GetNormalTexture", "GetPushedTexture", "GetDisabledTexture", "GetHighlightTexture" }
local ART_SETTERS = {
    "SetNormalAtlas", "SetPushedAtlas", "SetDisabledAtlas", "SetHighlightAtlas",
    "SetNormalTexture", "SetPushedTexture", "SetDisabledTexture", "SetHighlightTexture",
}
local FLASH_FIELDS = { "FlashContent", "Flash", "FlashBorder" }

local artRegions = setmetatable({}, { __mode = "k" })   -- region -> its SetAlpha is hooked
local artButtons = setmetatable({}, { __mode = "k" })   -- button -> its setters are hooked
-- region -> true while our own SetAlpha(0) on it runs. Per region, never one
-- shared flag: Blizzard code can SetAlpha a DIFFERENT region from inside this
-- one's write, and that nested write must still be zeroed by its own hook.
local fading = setmetatable({}, { __mode = "k" })

local function ZeroRegion(region)
    if fading[region] then return end
    fading[region] = true
    pcall(region.SetAlpha, region, 0)
    fading[region] = nil
end

-- Hide a flash region by vertex colour alpha (UIFrameFlash writes the region's
-- alpha, not its vertex colour). Every field is a Texture in the 12.1 source
-- (FlashBorder, FlashContent, Classic Flash); a Frame would get its Texture
-- regions instead.
local function HideFlashRegion(region)
    if type(region) ~= "table" then return end
    if type(region.SetVertexColor) == "function" then
        pcall(region.SetVertexColor, region, 1, 1, 1, 0)
    elseif type(region.GetRegions) == "function" then
        local ok, kids = pcall(function() return { region:GetRegions() } end)
        if ok then
            for _, kid in ipairs(kids) do
                if type(kid) == "table" and type(kid.SetVertexColor) == "function" then
                    pcall(kid.SetVertexColor, kid, 1, 1, 1, 0)
                end
            end
        end
    end
end

local function FadeRegion(region)
    if type(region) ~= "table" or type(region.SetAlpha) ~= "function" then return end
    ZeroRegion(region)
    if not artRegions[region] and type(hooksecurefunc) == "function" then
        if pcall(hooksecurefunc, region, "SetAlpha", ZeroRegion) then artRegions[region] = true end
    end
end

local function IsTexture(region)
    if type(region) ~= "table" or type(region.GetObjectType) ~= "function" then return false end
    local ok, kind = pcall(region.GetObjectType, region)
    return ok and kind == "Texture"
end

-- Every direct Texture region of the button except the ones with their own
-- handling (the fade fields, the flash regions), plus whatever the state
-- accessors return (a region SetNormalAtlas just made may not be listed yet).
local function FadeButtonRegions(button)
    local skip = {}
    for _, list in ipairs({ FADE_FIELDS, FLASH_FIELDS }) do
        for _, field in ipairs(list) do
            local region = button[field]
            if type(region) == "table" then skip[region] = true end
        end
    end
    for _, accessor in ipairs(ART_ACCESSORS) do
        if type(button[accessor]) == "function" then
            local ok, region = pcall(button[accessor], button)
            if ok and not skip[region] then FadeRegion(region) end
        end
    end
    if type(button.GetRegions) == "function" then
        local ok, regions = pcall(function() return { button:GetRegions() } end)
        if ok then
            for _, region in ipairs(regions) do
                if IsTexture(region) and not skip[region] then FadeRegion(region) end
            end
        end
    end
end

local function TameButtonArt(button)
    for _, field in ipairs(FADE_FIELDS) do
        local region = button[field]
        if type(region) == "table" and region.SetAlpha then pcall(region.SetAlpha, region, 0) end
    end
    local notify = button.NotificationOverlay
    if type(notify) == "table" and notify.SetAlpha then pcall(notify.SetAlpha, notify, 0) end
    for _, field in ipairs(PIN_FIELDS) do
        local region = button[field]
        if type(region) == "table" and region.SetAllPoints then
            pcall(function()
                region:ClearAllPoints()
                region:SetAllPoints(button)
            end)
        end
    end

    for _, field in ipairs(FLASH_FIELDS) do HideFlashRegion(button[field]) end

    FadeButtonRegions(button)
    if not artButtons[button] and type(hooksecurefunc) == "function" then
        artButtons[button] = true
        for _, method in ipairs(ART_SETTERS) do
            if type(button[method]) == "function" then
                pcall(hooksecurefunc, button, method, function() FadeButtonRegions(button) end)
            end
        end
    end
end

local function EnsureKey(button, index)
    local existing = keys[button]
    if existing then return existing end

    local name = button:GetName() or ""
    local base = BaseName(name)
    local glyphName = GLYPHS[base] or GLYPH_GENERIC
    local o = ownOf[name]
    local spec = o and o.spec or GlyphSpec(glyphName, PlayerFaction(), PlayerClass())

    local ov = CreateFrame("Frame", nil, button)
    ov:EnableMouse(false)
    ov:SetFrameLevel(button:GetFrameLevel() + OV_LEVEL)
    -- Mainline OnDisable does button:SetAlpha(0.5), which would turn a disabled
    -- key translucent; the disabled look is painted in ComputeVisual instead. The
    -- chain above the button (slot, deck) is never faded by alpha, only shown or
    -- hidden, and visibility still cascades to an ignore-parent-alpha child.
    if ov.SetIgnoreParentAlpha then ov:SetIgnoreParentAlpha(true) end

    local key = {
        button = button, ov = ov, baseName = base, glyphName = glyphName,
        accent = ACCENTS[(index - 1) % #ACCENTS + 1],
        windows = o and { o.window } or WINDOW_FRAMES[base] or {}, windowHooked = {}, own = o,
        flags = { flash = pulseState[button] == true, mark = o and o.mark == true or false },
    }

    local ok, err = pcall(PopulateKey, key, button, spec)
    if not ok then
        -- A half-built overlay would cover the button with nothing on it.
        ov:Hide()
        Degrade("key-build-" .. name, ("micro key for %s failed to build, leaving Blizzard's art: %s"):format(name, tostring(err)))
        return nil
    end

    -- Only now that the overlay exists: faded art with no key over it would leave
    -- the button blank.
    pcall(TameButtonArt, button)

    keys[button] = key
    keyList[#keyList + 1] = key
    -- /fsinspect skins guard; the only field this file assigns on a Blizzard frame.
    -- hooksecurefunc on a method (SetButtonState, EvaluateTooltipVisibility, the
    -- eye's UpdatePosition), on Show/Hide/SetShown, on the art setters (TameButtonArt)
    -- and on an art region's SetAlpha also leaves a wrapper in that field, which the
    -- engine writes, not our code.
    button.fsMicroKey = true

    local hooked, herr = pcall(InstallHooks, key, button)
    if not hooked then
        Degrade("key-hooks-" .. name, ("micro key for %s: state hooks failed: %s"):format(name, tostring(herr)))
    end
    ApplyKeyState(key)
    return key
end

-- UnitClass and UnitFactionGroup can answer nothing while the keys are built (the client is still loading the player in):
-- the Character key then wears the person glyph and PvP the free emblem. Looked at again when the player is in the world,
-- out of combat, a key whose spec turns out different is dressed again.
local function RefreshSpecs()
    local faction, class = PlayerFaction(), PlayerClass()
    for _, key in ipairs(keyList) do
        local spec = key.own and key.spec or GlyphSpec(key.glyphName, faction, class)
        if key.glyph and (spec.kind ~= key.spec.kind or spec.file ~= key.spec.file) then
            local ok, err = pcall(ApplySpec, key, spec)
            if ok then
                pcall(SizeKey, key, key.scale or Scale(), key.keyW or KEY_W)
                ApplyKeyState(key)
            else
                Degrade("key-spec-" .. key.baseName, ("micro key %s: could not change its icon: %s"):format(key.baseName, tostring(err)))
            end
        end
    end
end

-------------------------------------------------------------------------------
-- Seating
-------------------------------------------------------------------------------

local fallbackSlot

-- FS.Deck.microSlot normally. If the deck never loaded the row still has to
-- exist, so a bare container is made at the bottom centre.
local function GetSlot()
    local deck = FS.Deck
    if deck and deck.microSlot then
        KEY_W = deck.KEY_W or KEY_W
        KEY_H = deck.KEY_H or KEY_H
        KEY_GAP = deck.KEY_GAP or KEY_GAP
        LEAN_FRAC = deck.LEAN_FRAC or LEAN_FRAC
        return deck.microSlot, false
    end

    Degrade("no-deck", "FS.Deck missing, micro keys using a standalone container")
    if not fallbackSlot then
        fallbackSlot = CreateFrame("Frame", "ForeverSTUwaveMicroBar", UIParent)
        fallbackSlot:SetFrameStrata("LOW")
    end
    return fallbackSlot, true
end

-- Every micro button, in order, whether or not it is currently shown.
local function SeatedButtons()
    local list = {}
    for _, name in ipairs(MICRO_ORDER) do
        local button = _G[name]
        if button and button.SetParent and not IsForbidden(button) then list[#list + 1] = button end
    end
    return list
end

-- Blizzard's own layout leaves hidden buttons out, and so does ours.
local function ShownButtons(buttons)
    local list = {}
    for _, button in ipairs(buttons) do
        local ok, shown = pcall(button.IsShown, button)
        if ok and not FS.IsSecret(shown) and shown == true then list[#list + 1] = button end
    end
    return list
end

-- The keys nest: each leaning key overlaps its neighbour's box by the lean, so
-- the step from one key's centre to the next is the key width minus the lean,
-- plus the gap measured between the leaning edges (the mockup's PITCH = (KW -
-- LEAN) + 3). This is the ONE place that formula lives; the layout, the
-- standalone container's size and Deck.lua's slot width (its own copy of the
-- same arithmetic, rounded up) all agree on it. keyW and gap scale together
-- (the lean is a fraction of keyW), so a shrunk row keeps its shape.
local function Pitch(keyW, gap)
    return keyW * (1 - LEAN_FRAC) + gap
end

-- Natural width of `count` nested keys: one full key plus a pitch for each other.
local function RowWidth(count, keyW, gap)
    if count <= 0 then return 0 end
    keyW, gap = keyW or KEY_W, gap or KEY_GAP
    return keyW + (count - 1) * Pitch(keyW, gap)
end

-- The width (design px) the keys are laid out in. With FS.Deck it is the shown
-- keys' natural width, capped at the deck's own maximum (more keys than the deck
-- holds shrink instead of overflowing); FitDeck makes the slot that wide, so the
-- keys fill it with no empty run. The standalone container is sized to its keys,
-- so it never shrinks. A deck without SetMicroWidth keeps its fixed slot and the
-- keys fill what it has.
local function LayoutWidth(slot, natural, s)
    if slot == fallbackSlot then return natural end
    local deck = FS.Deck
    if deck and deck.SetMicroWidth and type(deck.MICRO_W_MAX) == "number" then
        return math.min(natural, deck.MICRO_W_MAX)
    end
    local w = slot:GetWidth()
    if type(w) == "number" and not FS.IsSecret(w) and w > 0 and s > 0 then return w / s end
    return natural
end

-- Tells the deck how wide its micro slot has to be for `count` shown keys. The
-- deck resizes its chassis with it, leftward (its right edge is fixed). Called
-- from the same reseat that seats the keys, so out of combat only and the deck
-- width and the keys always agree. No FS.Deck: nothing to tell (standalone). No
-- shown key (login, before Blizzard shows its buttons): the deck keeps its width
-- rather than collapsing to nothing for a moment.
local function FitDeck(count)
    local deck = FS.Deck
    if count > 0 and deck and deck.SetMicroWidth then deck.SetMicroWidth(RowWidth(count)) end
end

-- Width of each key, the screen offset of each key's centre from the slot's
-- centre, and the gap, for `count` shown keys. The keys sit right-aligned in the
-- slot, the rightmost box flush with the slot's right edge, against the divider
-- that separates it from the bag bar (Deck.lua puts the micro slot on the left
-- and the divider on its right). The slot is as wide as the keys need, so the
-- leftmost box is flush with its left edge too; more keys than the slot can hold
-- shrink, gaps and lean included, by one common factor instead of overflowing.
local function KeyLayout(slot, count, s)
    local natural = RowWidth(count)
    local slotW = LayoutWidth(slot, natural, s)

    local f = (natural > slotW and natural > 0) and slotW / natural or 1
    local keyW, gap = KEY_W * f, KEY_GAP * f
    local pitch = Pitch(keyW, gap)
    local offsets = {}
    for i = 1, count do
        offsets[i] = (slotW / 2 - keyW / 2 - (count - i) * pitch) * s
    end
    return keyW, offsets, gap
end

-- Known limit: the hit rect is an axis-aligned box, so its vertical edges cut
-- across the slanted plates. A click on a key's top-right or bottom-left corner
-- (the part of the plate that lies past the cut) lands on its neighbour's rect.
-- The inset below only makes the rects tile at mid height; no rectangle can
-- follow a parallelogram.
--
-- Hit rect inset per side. Neighbouring boxes overlap by w - pitch = lean - gap
-- (design px), so the rectangles would fight over the strip where two leaning
-- plates sit side by side. The gap between two plates is the same at every
-- height (their edges are parallel), and at mid height the gap's middle lies
-- (lean - gap) / 2 inside each box's near edge: A's right edge is at w - lean / 2,
-- B's left edge at pitch + lean / 2 = w - lean / 2 + gap, so the middle is at
-- w - lean / 2 + gap / 2 and A's inset is w - that = (lean - gap) / 2. With that
-- inset on both sides A's hit rect ends where B's begins, with neither an
-- overlap nor an uncovered strip. Screen units.
local function HitInset(keyW, gap, s)
    return math.max((keyW * LEAN_FRAC - gap) / 2, 0) * s
end

local function SeatPositionOk(button, slot, offset, s, keyW)
    if button:GetParent() ~= slot then return false end
    local point, relativeTo, relPoint, x = button:GetPoint(1)
    if point ~= "CENTER" or relativeTo ~= slot or relPoint ~= "CENTER" then return false end
    if type(x) ~= "number" or math.abs(x - offset) > 1 then return false end
    local w, h = button:GetWidth(), button:GetHeight()
    if type(w) ~= "number" or type(h) ~= "number" then return false end
    return math.abs(w - keyW * s) < 1 and math.abs(h - KEY_H * s) < 1
end

-- True when any shown button left the slot, lost its anchor, moved or was
-- resized, or the shown set changed what its place should be. Reads only; safe in
-- combat.
local function Drifted()
    if #keyList == 0 then return false end
    local slot = (FS.Deck and FS.Deck.microSlot) or fallbackSlot
    if not slot then return false end
    local s = Scale()
    local list = ShownButtons(SeatedButtons())
    local deck = FS.Deck
    if #list > 0 and deck and deck.SetMicroWidth and deck.GetMicroWidth and type(deck.MICRO_W_MAX) == "number" then
        -- The deck's micro slot has to be as wide as the shown keys need (FitDeck
        -- leaves it alone when no key is shown).
        local want = math.min(RowWidth(#list), deck.MICRO_W_MAX)
        if math.abs(deck.GetMicroWidth() - want) > 1e-6 then return true end
    end
    local keyW, offsets = KeyLayout(slot, #list, s)
    for i, button in ipairs(list) do
        if keys[button] and not SeatPositionOk(button, slot, offsets[i], s, keyW) then return true end
    end
    return false
end

-- MicroMenu is dimmed rather than Hide()'d (a Hide plus hook taints Blizzard's
-- secure layout path), and only MicroMenu. MicroMenuContainer is left alone: it
-- parents the LFG eye (QueueStatusButton), which a dim or mouse sweep would make
-- invisible and unclickable, and it registers PLAYER_LEVEL_UP and
-- TRIAL_STATUS_UPDATE to refresh the buttons, which UnregisterAllEvents would
-- cut. MicroMenu itself registers no events, so no DimBlizzardFrame here. Runs
-- after the buttons have left it; the child sweep catches any that did not.
local function HideBlizzardMenu()
    local menu = _G.MicroMenu
    if not menu then return end
    local ok = pcall(function()
        menu:SetAlpha(0)
        if menu.EnableMouse then menu:EnableMouse(false) end
        for _, child in ipairs({ menu:GetChildren() }) do
            if not IsForbidden(child) and child.EnableMouse then child:EnableMouse(false) end
        end
    end)
    if not ok then Degrade("dim-MicroMenu", "could not dim MicroMenu") end
end

local eyeBusy = false

-- A STUwave key plate under the eye's own animated art: the two-corner cut fill, ring and glow of the minimap's
-- keys, drawn on the eye's BACKGROUND so the eye itself stays on top. Built once.
local function PlateQueueEye(eye)
    if eye.fsEyePlate or not eye.CreateTexture then return end
    local T = FS.Theme
    local glow = T.AddCut2Texture(eye, T.SLICE_CUT2_GLOW_TEXTURE, { CYAN[1], CYAN[2], CYAN[3], 0.35 }, "BACKGROUND", -8,
        -T.SLICE_CUT2_GLOW_PAD)
    local fill = T.AddCut2Texture(eye, T.SLICE_CUT2_FILL_TEXTURE, PLATE_NORMAL, "BACKGROUND", -7)
    local ring = T.AddCut2Texture(eye, T.SLICE_CUT2_OUTLINE_TEXTURE, CYAN, "BACKGROUND", -6)
    eye.fsEyePlate = { glow = glow, fill = fill, ring = ring }

    -- Our own eye. Blizzard's is a flipbook with its round bezel baked into every frame, so it cannot sit on this
    -- plate without that bezel (player, 2026-11-05: "we need our own icon or remove the border"). Its Eye frame is
    -- held at alpha 0 (a SetAlpha post-hook puts it back to 0 if Blizzard writes it), and a cyan lid with a pink
    -- pupil (tools/assets/generate_queue_eye.py) breathes on a loop while the eye shows, i.e. while queued. The
    -- button itself (click, tooltip, the queue pop's highlight pulse) stays Blizzard's.
    local stock = eye.Eye
    if stock and stock.SetAlpha then
        stock:SetAlpha(0)
        if hooksecurefunc then
            local zeroing = false
            hooksecurefunc(stock, "SetAlpha", function(self)
                if zeroing then return end
                zeroing = true; self:SetAlpha(0); zeroing = false
            end)
        end
    end
    local mark = CreateFrame("Frame", nil, eye)
    mark:SetAllPoints(eye)
    mark:EnableMouse(false)
    local lid = mark:CreateTexture(nil, "ARTWORK")
    lid:SetTexture(MEDIA .. "queue_eye_lid.tga")
    lid:SetPoint("CENTER", eye, "CENTER", 0, 0)
    lid:SetSize(eye:GetWidth() * 0.86, eye:GetHeight() * 0.86)
    lid:SetVertexColor(CYAN[1], CYAN[2], CYAN[3], 1)
    local pupil = mark:CreateTexture(nil, "OVERLAY")
    pupil:SetTexture(MEDIA .. "queue_eye_pupil.tga")
    pupil:SetAllPoints(lid)
    pupil:SetVertexColor(PINK[1], PINK[2], PINK[3], 1)
    eye.fsEyePlate.lid, eye.fsEyePlate.pupil = lid, pupil
    if mark.CreateAnimationGroup then
        local breathe = mark:CreateAnimationGroup()
        breathe:SetLooping("BOUNCE")
        local fade = breathe:CreateAnimation("Alpha")
        fade:SetFromAlpha(1)
        fade:SetToAlpha(0.45)
        fade:SetDuration(1.1)
        fade:SetSmoothing("IN_OUT")
        if T.MuteAnim then T.MuteAnim(breathe, "anim") end
        breathe:Play()
        eye.fsEyePlate.breathe = breathe
    end
end

-- Blizzard anchors the LFG eye to MicroMenu, which is now an empty frame in the bottom right corner. The eye sits
-- up by the minimap instead (playtest 2026-11-05): a key just left of the minimap's control strip (search,
-- calendar, mail, coords), scaled to the strip's height, on a STUwave key plate. Before the minimap has built its
-- strip it falls back to the old seat beside the deck. Runs from the eye's own UpdatePosition post-hook, which
-- Blizzard calls on every MicroMenu layout; it never calls UpdatePosition itself, and eyeBusy covers any re-entry.
-- No combat gate: QueueStatusButton is unprotected and Blizzard's own UpdatePosition re-anchors it in combat, so
-- the post-hook must re-place it in combat too.
local function PlaceQueueEye()
    local eye = _G.QueueStatusButton
    local bezel = _G.Minimap and _G.Minimap.fsBezel
    local chassis = FS.Deck and FS.Deck.frame
    if not eye or not (bezel or chassis) or eyeBusy then return end

    eyeBusy = true
    local ok = pcall(function()
        if bezel then
            PlateQueueEye(eye)
            local h = eye:GetHeight()
            local want = bezel:GetHeight() * bezel:GetEffectiveScale()
            local parentScale = eye:GetParent() and eye:GetParent():GetEffectiveScale() or 1
            if type(h) == "number" and h > 0 and want > 0 and parentScale > 0 then
                local scale = want / (h * parentScale)
                if math.abs((eye:GetScale() or 1) - scale) > 0.001 then eye:SetScale(scale) end
            end
            eye:ClearAllPoints()
            eye:SetPoint("RIGHT", bezel, "LEFT", -EYE_GAP * Scale() / eye:GetScale(), 0)
            if eye:GetFrameStrata() ~= bezel:GetFrameStrata() then eye:SetFrameStrata(bezel:GetFrameStrata()) end
            local level = bezel:GetFrameLevel() + 10
            if eye:GetFrameLevel() ~= level then eye:SetFrameLevel(level) end
        else
            local scale = eye:GetScale()
            if type(scale) ~= "number" or scale <= 0 then scale = 1 end
            eye:ClearAllPoints()
            eye:SetPoint("RIGHT", chassis, "LEFT", -EYE_GAP * Scale() / scale, 0)
            if eye:GetFrameStrata() ~= "HIGH" then eye:SetFrameStrata("HIGH") end
            local level = chassis:GetFrameLevel() + EYE_LEVEL
            if eye:GetFrameLevel() ~= level then eye:SetFrameLevel(level) end
        end
    end)
    eyeBusy = false
    if not ok then Degrade("eye", "could not seat the LFG eye by the minimap") end
end

-- The web ticket button is a child of the Character button, one level above it,
-- so it would sit under that key's overlay. Blizzard's anchor for it now gets a
-- nil relativeTo (its edge button is no longer a MicroMenu child), which should
-- fall back to its parent, the Character button (UNVERIFIED in game), so the
-- anchor stays as it was and only the level needs lifting.
local function RaiseHelpTicket()
    local ticket = _G.HelpOpenWebTicketButton
    local charKey = _G.CharacterMicroButton and keys[_G.CharacterMicroButton]
    if not ticket or not charKey then return end
    pcall(function()
        local want = charKey.ov:GetFrameLevel() + OV_SPAN
        if ticket:GetFrameLevel() < want then ticket:SetFrameLevel(want) end
    end)
end

local lastReseatAt = -math.huge

-- Parents, anchors and sizes every micro button, shown or not, and builds
-- missing keys. Only shown buttons take a place in the row; a hidden one parks
-- at the slot centre until it is shown and the layout is rerun.
local function SeatButtons(buttons, shown, slot, s, keyW, offsets, gap)
    local place = {}
    for i, button in ipairs(shown) do place[button] = i end

    local placed = 0
    for i, button in ipairs(buttons) do
        local ok, err = pcall(function()
            if button:GetParent() ~= slot then button:SetParent(slot) end
            button:ClearAllPoints()
            button:SetPoint("CENTER", slot, "CENTER", place[button] and offsets[place[button]] or 0, 0)
            button:SetSize(keyW * s, KEY_H * s)
            if button.SetHitRectInsets then
                local inset = HitInset(keyW, gap, s)
                button:SetHitRectInsets(inset, inset, 0, 0)
            end
            if button.IsMouseEnabled and not button:IsMouseEnabled() then
                button:EnableMouse(true)
            end
        end)
        if ok then
            placed = placed + 1
            local key = EnsureKey(button, i)
            if key then
                local at, n = place[button], #shown
                key.rowEnd = at and ((at == 1 and at == n and "both") or (at == 1 and "first") or (at == n and "last")) or nil
                SizeKey(key, s, keyW)
            end
        else
            Degrade("seat-" .. (button:GetName() or i), "could not seat a micro button: " .. tostring(err))
        end
    end
    return placed
end

-- Seats every micro button into the slot, builds missing keys, resizes all of
-- them. Idempotent; the post-hook, rescale and regen paths all end here.
local function SeatAndStyle()
    local slot, standalone = GetSlot()
    local s = Scale()
    local buttons = SeatedButtons()
    if #buttons == 0 then return 0 end

    lastReseatAt = GetTime()

    local shown = ShownButtons(buttons)
    FitDeck(#shown)
    local keyW, offsets, gap = KeyLayout(slot, #shown, s)

    if standalone then
        slot:SetSize(RowWidth(math.max(#shown, 1)) * s, KEY_H * s)
        slot:ClearAllPoints()
        slot:SetPoint("BOTTOM", UIParent, "BOTTOM", 0, 40 * s)
        slot:Show()
    end

    seating = true
    local ok, placed = pcall(SeatButtons, buttons, shown, slot, s, keyW, offsets, gap)
    seating = false
    if not ok then
        Degrade("seat-all", "micro bar seating failed: " .. tostring(placed))
        return 0
    end

    if placed > 0 then
        HideBlizzardMenu()
        PlaceQueueEye()
        RaiseHelpTicket()
    end
    return placed
end

-------------------------------------------------------------------------------
-- Reseat scheduling
-------------------------------------------------------------------------------

-- Blizzard re-lays-out MicroMenu after our handlers run, and a synchronous
-- reseat gets undone. Passes at 0 and 0.15s force a reseat, 0.5 and 1.0s only
-- verify. Coalesced to one schedule per frame; a newer generation supersedes
-- older passes, and pendingForce keeps an owed forced pass alive across
-- supersession so an event burst cannot starve it.
local RESEAT_SETTLE = 0.25
local RESEAT_DELAYS = { 0, 0.15, 0.5, 1.0 }
local RESEAT_VERIFY_FROM = 0.5
local reseatGen, lastScheduleAt, pendingForce = 0, nil, false

local function ReseatMicro(onlyIfDrifted)
    if InCombatLockdown() then
        applyPending = true
        return
    end
    if onlyIfDrifted and not Drifted() then return end
    SeatAndStyle()
end

-- A micro button was shown or hidden (Blizzard does this for Help, Talent and
-- Housing after the bar is built): the shown set is what gets laid out, so rerun
-- the layout if it no longer matches. Drifted notices the new set, a no-op
-- otherwise, so the show/hide churn Blizzard causes costs only a few reads.
OnShownChanged = function()
    if seating then return end
    ReseatMicro(true)
end

local function ScheduleReseat()
    if InCombatLockdown() then
        applyPending = true
        return
    end
    if not (C_Timer and C_Timer.After) then
        ReseatMicro()
        return
    end

    local now = GetTime()
    if now == lastScheduleAt then return end
    lastScheduleAt = now

    reseatGen = reseatGen + 1
    pendingForce = true
    local gen = reseatGen
    for _, delay in ipairs(RESEAT_DELAYS) do
        C_Timer.After(delay, function()
            local current = gen == reseatGen
            if delay >= RESEAT_VERIFY_FROM then
                if current then ReseatMicro(true) end
            elseif current or (pendingForce and GetTime() - lastReseatAt >= RESEAT_SETTLE) then
                pendingForce = false
                ReseatMicro()
            end
        end)
    end
end

-- Settle window: our own reseat can make Blizzard queue a Layout, which would
-- reschedule forever. The verify passes catch anything dropped here.
local function OnBlizzardLayout()
    if InCombatLockdown() then
        applyPending = true
        return
    end
    if GetTime() - lastReseatAt < RESEAT_SETTLE then return end
    ScheduleReseat()
end

-- Hooks on the cause: MicroMenu and its container re-Layout for edit mode,
-- input-device and resolution changes. Post-hooks cannot taint the caller. No
-- SetParent hook (our own SetParent would loop into it); Drifted covers
-- re-parents. Tracked per target so one missing at login is hooked later.
local hooked = {}
local HOOK_TARGETS = {
    { name = "MicroMenu", method = "Layout" },
    { name = "MicroMenu", method = "Show" },
    { name = "MicroMenuContainer", method = "Layout" },
    { name = "MicroMenuContainer", method = "Show" },
}

local eyeHooked = false

local function InstallReseatHooks()
    if type(hooksecurefunc) ~= "function" then return end
    for _, target in ipairs(HOOK_TARGETS) do
        local id = target.name .. ":" .. target.method
        local frame = _G[target.name]
        if not hooked[id] and frame and type(frame[target.method]) == "function" then
            if pcall(hooksecurefunc, frame, target.method, OnBlizzardLayout) then
                hooked[id] = true
            end
        end
    end

    -- MicroMenu:Layout calls the eye's UpdatePosition, which re-anchors it to
    -- MicroMenu; the post-hook puts it back by the minimap. The eye also shows when a
    -- queue starts, which may be the first time the minimap strip exists, so OnShow seats it too.
    local eye = _G.QueueStatusButton
    if not eyeHooked and eye and type(eye.UpdatePosition) == "function" then
        if pcall(hooksecurefunc, eye, "UpdatePosition", PlaceQueueEye) then
            eyeHooked = true
            if eye.HookScript then eye:HookScript("OnShow", PlaceQueueEye) end
            PlaceQueueEye()
        end
    end
end

-- Flash state for a micro button. Mainline drives the flash with
-- MicroButtonPulse(button, duration); Classic's talent level-up uses
-- SetButtonPulse(button, duration, rate) and stops with a duration of 0 or
-- ButtonPulse_StopPulse. A timed pulse ends on its own with no Stop call (the
-- flash region just stops), so a duration schedules ONE bounded timer that
-- clears the state; the token keeps a stale timer from clearing a newer pulse.
local function IsMicroButton(button)
    if type(button) ~= "table" then return false end
    if keys[button] or pulseState[button] ~= nil then return true end
    if type(button.GetName) ~= "function" then return false end
    local ok, name = pcall(button.GetName, button)
    return ok and not FS.IsSecret(name) and type(name) == "string" and name:find("MicroButton$") ~= nil
end

local function SetPulse(button, on, duration)
    if not IsMicroButton(button) then return end
    local token = (pulseToken[button] or 0) + 1
    pulseToken[button] = token
    pulseState[button] = on or nil
    local key = keys[button]
    if key and key.syncFlash then key.syncFlash() end

    if on and type(duration) == "number" and not FS.IsSecret(duration) and duration > 0
        and C_Timer and C_Timer.After
    then
        C_Timer.After(duration, function()
            if pulseToken[button] ~= token then return end
            pulseState[button] = nil
            local current = keys[button]
            if current and current.syncFlash then current.syncFlash() end
        end)
    end
end

-- Global functions hooked once each, retried while any is missing (a
-- load-on-demand Blizzard addon can define one after login).
local GLOBAL_HOOKS = {
    -- Blizzard's MicroButtonPulse returns early while micro button alerts are
    -- locked off (MainMenuMicroButton_AreAlertsEnabled() false), so no flash runs.
    { name = "MicroButtonPulse", fn = function(button, duration)
        local enabled = _G.MainMenuMicroButton_AreAlertsEnabled
        if type(enabled) == "function" and not enabled() then return end
        SetPulse(button, true, duration)
    end },
    { name = "MicroButtonPulseStop", fn = function(button) SetPulse(button, false) end },
    { name = "SetButtonPulse", fn = function(button, duration)
        SetPulse(button, type(duration) == "number" and not FS.IsSecret(duration) and duration > 0, duration)
    end },
    { name = "ButtonPulse_StopPulse", fn = function(button) SetPulse(button, false) end },
    -- The main menu button's OnUpdate re-runs this every interval while hovered,
    -- and its default anchor snaps the tooltip off our placement.
    { name = "MainMenuBarPerformanceBarFrame_OnEnter", fn = function(button) ReanchorTooltip(button) end },
}
local globalsLeft = #GLOBAL_HOOKS

local function InstallGlobalHooks()
    if globalsLeft == 0 or type(hooksecurefunc) ~= "function" then return end
    for _, entry in ipairs(GLOBAL_HOOKS) do
        if not entry.done and type(_G[entry.name]) == "function" then
            if pcall(hooksecurefunc, entry.name, entry.fn) then
                entry.done = true
                globalsLeft = globalsLeft - 1
            end
        end
    end
end

-------------------------------------------------------------------------------
-- Init
-------------------------------------------------------------------------------

local function Apply()
    if InCombatLockdown() then
        applyPending = true
        return
    end
    applyPending = false

    -- Derive before any reparent, while MicroMenu still owns its buttons.
    DeriveMicroOrder()
    SeatAndStyle()
    InstallReseatHooks()
end

-- PLAYER_LOGIN, not file scope: UIParent is not fully sized during load (see
-- Theme.lua's FS.Layout notes). The rescale callback re-seats and resizes.
local events = CreateFrame("Frame")
events:RegisterEvent("PLAYER_LOGIN")
events:SetScript("OnEvent", function(self, event, arg1)
    if event == "ADDON_LOADED" then
        -- Only a Blizzard addon can bring in a window frame, a hook target or the
        -- ticket button, and each load costs a handful of lookups at most.
        if type(arg1) ~= "string" or not arg1:find("^Blizzard_") then return end
        for _, key in ipairs(keyList) do
            local ok, hookedNew = pcall(HookWindows, key)
            if ok and hookedNew then RefreshActive(key) end
        end
        InstallReseatHooks()
        InstallGlobalHooks()
        if not InCombatLockdown() then RaiseHelpTicket() else applyPending = true end
        return
    end

    if event ~= "PLAYER_LOGIN" then
        if event == "PLAYER_ENTERING_WORLD" and not InCombatLockdown() then pcall(RefreshSpecs) end
        if applyPending and not InCombatLockdown() then Apply() end
        InstallReseatHooks()
        ScheduleReseat()
        return
    end

    self:UnregisterEvent("PLAYER_LOGIN")
    -- Module power: the micro bar is part of the Action bars module; off, the stock micro menu is left alone (nothing
    -- is hooked, dimmed or reparented, and no event is listened for).
    local MS = FS.ModuleSwitch
    if MS and not MS.On("m.ab") then return end
    for _, e in ipairs({ "PLAYER_REGEN_ENABLED", "PLAYER_ENTERING_WORLD", "ADDON_LOADED" }) do
        pcall(self.RegisterEvent, self, e)
    end
    InstallGlobalHooks()
    style = ReadStyle()
    Apply()

    if FS.Layout.OnRescale then
        -- The deck's own rescale defers to PLAYER_REGEN_ENABLED too (Deck.lua's
        -- ApplyOrDefer: its bag slots are secure buttons, so the chassis is
        -- protected), as does this key reseat, so after an in-combat UI scale or
        -- window change both keep their old geometry until combat ends. Deliberate:
        -- it keeps Blizzard button reparenting and resizing out of combat. The
        -- deck's WIDTH follows the shown key count only from the reseat (FitDeck
        -- in SeatAndStyle), so it never changes ahead of the keys.
        FS.Layout.OnRescale(function()
            if InCombatLockdown() then
                applyPending = true
                return
            end
            SeatAndStyle()
        end)
    end
end)

-- A change of the style repaints every key: texture writes only, legal in combat.
if FS.Config and FS.Config.OnChange then
    FS.Config.OnChange(STYLE_SETTING.key, function()
        style = ReadStyle()
        for _, key in ipairs(keyList) do pcall(ApplyKeyState, key) end
    end)
end

-- Declares a key of ours: { name, order, icon (a texture path), fam (a colour family of IconStyleData), window (the frame whose
-- being open lights the key), setting (a config key, false hides it), tip() -> title, line, click() }.
local function AddOwn(o)
    o.spec = { kind = "runtime", file = o.icon, coords = { 0.07, 0.93, 0.15, 0.85 }, size = { 64, 64 }, limit = { 0.07, 0.93, 0.07, 0.93 },
        fam = o.fam, boost = 0.2, zoom = 0.5 }
    own[#own + 1] = o
    table.sort(own, function(a, b) return a.order < b.order end)
    if microDerived then
        BuildOwn(o)
        ScheduleReseat()
    end
end

-- The still dot on a key of ours, on or off.
local function MarkOwn(name, on)
    for _, o in ipairs(own) do
        if o.name == name then
            o.mark = on == true
            local key = o.button and keys[o.button]
            if key then SetFlag(key, "mark", on) end
        end
    end
end

-- The window of a key of ours was built after the key: follow it from here on.
local function WatchOwn(name)
    for _, o in ipairs(own) do
        local key = o.name == name and o.button and keys[o.button]
        if key and HookWindows(key) then RefreshActive(key) end
    end
end

-- Exported for the headless smoke test, the settings page and /dump.
FS.MicroBars = {
    SETTING = STYLE_SETTING, STYLES = STYLES, Style = Style, FitWindow = FitWindow, GlyphView = GlyphView,
    keys = keyList, ComputeVisual = ComputeVisual, Apply = Apply,
    AddOwn = AddOwn, MarkOwn = MarkOwn, WatchOwn = WatchOwn,
    KeyLayout = KeyLayout, Pitch = Pitch, RowWidth = RowWidth,
    Glyphs = GLYPHS, GlyphGeneric = GLYPH_GENERIC, GlyphSpec = GlyphSpec,
}

-- Verifies the micro buttons actually landed in the deck and picked up their
-- key overlay. Entries fill in at Apply.
FS.PanelSkins.RegisterInspect("MicroMenu", microInspect)
