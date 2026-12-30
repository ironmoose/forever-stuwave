-- Forever STUwave: Cells (group 11 of the unit frame options), for the party rows and the raid cells
-- Four settings, each bars.party.<suffix> and bars.raid.<suffix>, each default equal to what the frames draw today:
--   roleStyle   "letter" (today's T, H, D) or "glyph" (a shield, a cross, a blade: role_glyph_*.tga, tinted by role)
--   dispelLook  "border" (today: the edge takes the dispel colour) or "wash" (the whole cell tints, border stays idle)
--   dispelMine  true (today: only a debuff type my class can remove) or false (any debuff with a dispel type)
--   oorAlpha    40 (today: the opacity of a member who is out of range, in percent)
-- It also holds the raid cells' incoming heal and shield segments (Cells.BuildIncoming, no setting of its own: the Roles page's
-- "Incoming heals" switch turns the heal one off, as on the party rows).
-- PartyFrames.lua and RaidFrames.lua call in here at the points named below; this file holds no secure frame and reads
-- no secret value. Range comes through the engine's boolean alpha setter (PartyFrames' ApplyRangeAlpha, which takes the
-- out of range opacity as its third argument), never a compare. Aura reads happen where they did (gated by
-- FS.AurasReadable()), so in a fight the wash holds the colour of the last read, like the border does.

local _, FS = ...

local Style = FS.FrameStyle
if not Style then return end

local Config = FS.Config
local Theme = FS.Theme
local IsSecret = FS.IsSecret or function() return false end

local Cells = {}
FS.GroupCells = Cells

Cells.FRAMES = { "party", "raid" }
Cells.DEFAULTS = { roleStyle = "letter", dispelLook = "border", dispelMine = true, oorAlpha = 40 }
Cells.ROLE_STYLES = { { "letter", "Letter" }, { "glyph", "Glyph" } }
Cells.DISPEL_LOOKS = { { "border", "Border" }, { "wash", "Wash" } }

for _, frame in ipairs(Cells.FRAMES) do
    local set = Style.DEFAULTS[frame]
    for suffix, value in pairs(Cells.DEFAULTS) do
        if set then set[suffix] = value end
        Config.RegisterDefault(Style.Key(frame, suffix), value)
    end
end

local TEX = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\"
Cells.GLYPHS = { TANK = TEX .. "role_glyph_tank.tga", HEALER = TEX .. "role_glyph_heal.tga", DAMAGER = TEX .. "role_glyph_dps.tga" }
Cells.GLYPH_SIZE = 7
Cells.WASH_ALPHA = 0.35   -- the mockup's colour-mix 35%

-------------------------------------------------------------------------------
-- Out of range
-------------------------------------------------------------------------------

-- The opacity of an out of range member, 0 to 1.
function Cells.OutAlpha(key)
    return Style.Number(key, "oorAlpha") / 100
end

-------------------------------------------------------------------------------
-- Role glyph
-------------------------------------------------------------------------------

local function HideGlyph(holder)
    if holder.glyph then holder.glyph:Hide() end
end
Cells.HideGlyph = HideGlyph

local function ShowGlyph(holder, host, anchor, point, role, color)
    local file = Cells.GLYPHS[role]
    if not file then HideGlyph(holder); return false end
    local g = holder.glyph
    if not g then
        g = host:CreateTexture(nil, "OVERLAY")
        g:SetSize(Cells.GLYPH_SIZE, Cells.GLYPH_SIZE)
        g:SetPoint(point, anchor, point, 0, 0)
        holder.glyph = g
        -- a down cell dims its text and pieces together (RaidFrames' parts.dimmed)
        if type(holder.dimmed) == "table" then holder.dimmed[#holder.dimmed + 1] = g end
    end
    g:SetTexture(file)
    g:SetVertexColor(color[1], color[2], color[3], 1)
    g:Show()
    return true
end

-- A raid cell: `parts.role` is the letter's font string. True when the glyph is drawn (the letter text is emptied).
function Cells.RaidRole(parts, role, color)
    if Style.Get("raid", "roleStyle") ~= "glyph" then HideGlyph(parts); return false end
    if not ShowGlyph(parts, parts.host or parts.frame, parts.role, "LEFT", role, color) then return false end
    parts.role:SetText("")
    return true
end

-- A party row: the glyph sits in the role tag where the letter was.
function Cells.PartyRole(row, role, color)
    if Style.Get("party", "roleStyle") ~= "glyph" then HideGlyph(row); return false end
    if not (row.roleTag and ShowGlyph(row, row.roleTag, row.roleTag, "CENTER", role, color)) then return false end
    row.roleLetter:SetText("")
    return true
end

-------------------------------------------------------------------------------
-- Dispel look
-------------------------------------------------------------------------------

-- The debuff a cell highlights: today the first one my class can remove; with "only what I can remove" off, that one
-- first and then the first debuff that has a dispel type at all.
function Cells.PickDispel(key, cleansable, harmful)
    if cleansable and cleansable[1] then return cleansable[1] end
    if Style.Get(key, "dispelMine") ~= false then return nil end
    for _, aura in ipairs(harmful or {}) do
        local kind = aura.dispelType
        if type(kind) == "string" and not IsSecret(kind) and kind ~= "" then return aura end
    end
    return nil
end

local function BuildWash(host, level, chamfer, small)
    local panel = CreateFrame("Frame", nil, host)
    panel:SetAllPoints(host)
    panel:SetFrameLevel(level)
    -- the iron themes: the plate's own fill (the small one on a raid cell), so the wash follows the stair
    local mats = FS.ThemeMaterials
    local tex = mats and mats.IronFill and mats.IronFill(panel, { 1, 1, 1, 1 }, nil, small and true or nil)
    if not tex then tex = Theme and Theme.AddCutSliceFill and Theme.AddCutSliceFill(panel, { 1, 1, 1, 1 }, chamfer) end
    if not (tex and type(tex.SetVertexColor) == "function") then
        tex = panel:CreateTexture(nil, "BACKGROUND")
        tex:SetTexture(Theme and Theme.FLAT_TEXTURE or "Interface\\Buttons\\WHITE8X8")
        tex:SetAllPoints(panel)
    end
    panel.tex = tex
    panel:Hide()
    return panel
end

-- Paints the wash of one cell or row when its look is "wash" (true), clears it otherwise (false). `owner.wash` is the
-- panel; `host`, `level` and `chamfer` build it the first time. A nil colour hides it.
function Cells.Wash(owner, key, color, host, level, chamfer, small)
    if Style.Get(key, "dispelLook") ~= "wash" then
        if owner.wash then owner.wash:Hide() end
        return false
    end
    local panel = owner.wash
    if not panel then
        if not host then return true end
        panel = BuildWash(host, level, chamfer, small)
        owner.wash = panel
    end
    if color then
        panel.tex:SetVertexColor(color[1], color[2], color[3], Cells.WASH_ALPHA)
        panel:Show()
    else
        panel:Hide()
    end
    return true
end

-------------------------------------------------------------------------------
-- Incoming heals and shields on a raid cell
-------------------------------------------------------------------------------

-- Two status bars riding the end of the health fill (heal, then shield), as the party rows have them (PartyFrames.lua
-- CreateOverlayBar, which says why they are sized by the room left and not by the whole bar). The amounts are secret, so they go
-- straight to the engine's setters and are never compared. `level` is the segments' frame level: the tile keeps them on the
-- health bar's own, under the ink that cuts its corners.
local HEAL_ALPHA, SHIELD_ALPHA = 0.92, 0.9

local function Segment(bar, tail, vertical, level)
    local seg = CreateFrame("StatusBar", nil, bar)
    if vertical then
        seg:SetPoint("LEFT", bar, "LEFT", 0, 0)
        seg:SetPoint("RIGHT", bar, "RIGHT", 0, 0)
        seg:SetPoint("BOTTOM", tail, "TOP", 0, 0)
        seg:SetPoint("TOP", bar, "TOP", 0, 0)
        seg:SetOrientation("VERTICAL")
    else
        seg:SetPoint("TOP", bar, "TOP", 0, 0)
        seg:SetPoint("BOTTOM", bar, "BOTTOM", 0, 0)
        seg:SetPoint("LEFT", tail, "RIGHT", 0, 0)
        seg:SetPoint("RIGHT", bar, "RIGHT", 0, 0)
    end
    seg:SetStatusBarTexture(Theme.FLAT_TEXTURE)
    seg:SetMinMaxValues(0, 1)
    seg:SetValue(0)
    seg:SetFrameLevel(level)
    return seg
end

function Cells.BuildIncoming(bar, vertical, level)
    local tail = bar:GetStatusBarTexture()
    local parts = {}
    if type(UnitGetIncomingHeals) == "function" then
        local c = Theme.COLOR_HEAL or Theme.COLOR_CARET_HEALTH
        parts.heal = Segment(bar, tail, vertical, level)
        parts.heal:SetStatusBarColor(c[1], c[2], c[3], HEAL_ALPHA)
        tail = parts.heal:GetStatusBarTexture()
    end
    if type(UnitGetTotalAbsorbs) == "function" then
        parts.shield = Segment(bar, tail, vertical, level)
        parts.shield:SetStatusBarColor(1, 1, 1, SHIELD_ALPHA)
        local tex = parts.shield:GetStatusBarTexture()
        tex:SetTexture(Theme.HATCH_TEXTURE, "REPEAT", "REPEAT")
        tex:SetHorizTile(true)
        tex:SetVertTile(true)
    end
    return parts
end

local function Fill(seg, read, unit, max)
    if not seg then return end
    local amount
    if read then
        local ok, got = pcall(read, unit)
        if ok then amount = got end
    end
    if not amount then amount, max = 0, 1 end
    seg:SetMinMaxValues(0, max)
    seg:SetValue(amount)
end

-- `max` nil (a dead or offline cell) empties both.
function Cells.PaintIncoming(parts, unit, max)
    if not parts then return end
    local heals = max and not (FS.Role and FS.Role.Disabled and FS.Role.Disabled("heal.incoming"))
    Fill(parts.heal, heals and UnitGetIncomingHeals, unit, max or 1)
    Fill(parts.shield, max and UnitGetTotalAbsorbs, unit, max or 1)
end
