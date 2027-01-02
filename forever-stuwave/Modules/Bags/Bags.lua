-- Forever STUwave: Bags
-- FIRST PASS reskin of the default bag UI: individual containers
-- (ContainerFrame1..ContainerFrame13, feature-detected -- NUM_CONTAINER_FRAMES
-- has varied across client revisions), the modern combined-bag frame
-- (ContainerFrameCombinedBags, confirmed present on interface 16001), and
-- BankFrame + BankPanel (both confirmed present). Every Blizzard name/function
-- is feature-detected; a missing name silently no-ops rather than erroring.
-- Item slots wear OUR plate only (the two-corner cut plate of the deck bag
-- slots and action buttons, plus its cut border); Blizzard's own slot art is
-- hidden and held hidden, a filled slot's square icon is cut at the two cut
-- corners by a panel-coloured wedge (no MaskTexture: it does not clip here), and
-- the border is tinted by the item's quality (Poor grey, Common and empty a dark violet).
-- The money line wears the data bar's GOLD look.
-- The bag windows (ContainerFrame1..13 and the combined bags) are redrawn as one window of our own (see "Window" below):
-- a header row (search field, sort key, close key), the item grid, a footer (slot count left, money right) and no
-- stock art; an EMPTY slot is covered by a dark well that follows the item API rather than the name of Blizzard's art.
-- Blizzard's GamepadBagBar (a child of the combined bags, same frame level as
-- the Clean Up button, a bag icon) is hidden while no controller is connected:
-- on a client with the GamePadEnable CVar on and nothing plugged in it drew over
-- the Clean Up (broom) button. C_GamePad missing, C_GamePad.IsEnabled() false or
-- an empty C_GamePad.GetAllDeviceIDs() all count as "no controller"; an API that
-- errors counts as a controller. It is
-- re-hidden whenever Blizzard shows it again (post-hooks on Show/SetShown and
-- OnShow, no method replaced), re-evaluated on GAME_PAD_CONNECTED/
-- DISCONNECTED/ACTIVE_CHANGED and PLAYER_ENTERING_WORLD, and left alone once a
-- controller is present (never forced back on: Blizzard shows it on its next
-- update). The bar is unprotected, so this works in combat too.
-- The GamePadEnable CVar is never touched; the sort button keeps its own click (only its art and place change).
-- UNVALIDATED in-game: no /fstack or visual check done yet.

local _, FS = ...

-------------------------------------------------------------------------------
-- Theme (shared chrome + palette; see Theme.lua for signatures)
-------------------------------------------------------------------------------

local SkinPanel = FS.Theme.SkinPanel
-- The cut border at chamfer 6, the same ring the action buttons and our plate use.
-- SkinButton is the fallback for a Theme without the alias.
local SkinCutButton = FS.Theme.SkinCutButton or FS.Theme.SkinButton

if not FS.PanelSkins.RequireExport(SkinPanel, "Bags.lua disabled: FS.Theme.SkinPanel missing") then return end

local MAX_CONTAINERS = 13 -- historical NUM_CONTAINER_FRAMES ceiling; loop skips gaps

-------------------------------------------------------------------------------
-- Item slots (container / combined-bag / bank item buttons)
-------------------------------------------------------------------------------

-- The 16001 globals dump has no ContainerFrameNItemN globals at all -- this
-- client's item slots are the retail pooled-button structure instead
-- (ContainerFrameMixin/BaseContainerFrameMixin/ContainerFrameItemButtonMixin/
-- ItemButtonMixin/ContainerFrameCombinedBags/BankPanel all present in the
-- dump). Corroborated via retail Blizzard_UIPanels_Game/ContainerFrame.lua and
-- BankFrame.lua (NOT 16001-dump-confirmed themselves, since mixin methods and
-- pooled-array fields aren't widgets).
--
-- Blizzard slot art, hidden and HELD hidden. What the player saw under our
-- violet border was Blizzard's own slot: the button's NormalTexture (the square
-- Interface\Buttons\UI-Quickslot2 frame, ItemButtonTemplate.xml), the combined
-- bag's `ItemSlotBackground` (UI-Bag-Components, made inside
-- ContainerFrameItemButtonMixin:Initialize, i.e. AFTER a first skin pass), the
-- bank slot's `Background` (BankPanelItemButtonMixin:UpdateBackgroundForBankType
-- re-points it with SetAtlas "bags-item-slot64" / "warband-bank-slot"), and the
-- brown winged EMPTY slot, which is none of those: a container slot has no
-- background region of its own, SetItemButtonTexture(nil) points the ICON at the
-- `emptyBackgroundAtlas` KeyValue ("bags-item-slot64",
-- ContainerFrameItemButtonTemplate) instead. So the first three are held at
-- alpha 0 and the icon is cleared when an empty-slot atlas lands on it (the
-- plate under it is what then shows).
--
-- A FILLED slot wears one more piece of Blizzard art, the button's `IconBorder`:
-- UpdateItems and BankPanelItemButtonMixin:Refresh call SetItemButtonQuality, which
-- shows it with Interface\Common\WhiteIconFrame (a square frame with rounded corners;
-- a relic item gets Interface\Artifacts\RelicIconFrame in the same region) and tints it
-- by quality (SetItemButtonBorder, SetItemButtonBorderVertexColor) for Common and up: the
-- qualities in BAG_ITEM_QUALITY_COLORS, Common (grey) first, so Poor (junk) gets none.
-- ColorManager.GetColorDataForBagItemQuality may swap in a colour the player overrode
-- (Blizzard_ItemButton/Mainline/ItemButtonTemplate.lua, Blizzard_Colors/Mainline/
-- ColorConstants.lua and ColorManager.lua, 12.1 source). An empty slot gets no border,
-- which is why only slots holding an item still showed Blizzard's frame, its rounded
-- corners reaching past the cut corners of our ring. So the region, whichever frame
-- texture it wears, is held at alpha 0 with the rest. Blizzard drives it with
-- Show/Hide, SetTexture and SetVertexColor, none of which touch alpha, so its shown state,
-- texture and colour stay Blizzard's; the one alpha write is ItemButtonMixin:SetAlpha
-- (Blizzard_ItemButton/Shared/ItemButtonTemplate.lua), which writes a button's alpha
-- through to the IconBorder, and the SetAlpha hook below re-zeros it. The quality colour is
-- therefore not drawn on an item slot; a treatment of our own for it is a design decision
-- that is not made here (the bag bar tints its edge for Uncommon and up, BagBar.lua).
--
-- What re-shows this art is a NEW region, not a write to a held one: the button's
-- SetNormalTexture/SetNormalAtlas can build a fresh normal texture (the money
-- buttons do after ClearNormalTexture) and Initialize builds `ItemSlotBackground`,
-- so those three methods get a post-hook that re-sweeps and holds whatever region
-- exists now. How a region is held (alpha 0 plus a SetAlpha post-hook) is FS.HeldArt,
-- shared with the close and text button skins: the 12.1
-- ContainerFrame/BankFrame/ItemButton source writes alpha on none of these regions
-- but the IconBorder (ItemButtonMixin:SetAlpha), so for the rest that hook is only a
-- guard against another writer. SetAtlas and SetTexture on
-- an existing region leave its alpha alone (Blizzard re-points the bank
-- `Background` with SetAtlas, UpdateBackgroundForBankType), so they are not hooked.
--
-- The new-item glows (NewItemTexture, BattlepayItemTexture, flash) and the quest border (IconQuestTexture) are square art
-- bigger than the slot, so they poked past the cut ring: they are held too (GLOW_FIELDS), their alpha animations stopped
-- when they start (an Alpha animation writes alpha in the engine, past the SetAlpha hook), and a quest item's ring is
-- amber instead (ReadSlotRing).
--
-- Deliberately NOT touched: IconOverlay/IconOverlay2, UpgradeIcon, JunkIcon, searchOverlay,
-- ItemContextOverlay, Cooldown, Count, the lock/desaturate state, the pushed and
-- highlight textures (interaction feedback) and ExtendedSlot (the
-- locked-until-secured marker, ContainerFrameItemButtonMixin:UpdateExtended).
local clearing = setmetatable({}, { __mode = "k" })  -- icon -> our own clear is in flight

-- State kept OFF Blizzard's frames: the open ADDON_ACTION_FORBIDDEN UseContainerItem report is blamed on this addon, so
-- nothing new is written as a field on an item button or a container (the fs* fields below are the older ones).
local bagSlots = setmetatable({}, { __mode = "k" })   -- item button -> true for a bag slot (the bank's are not)
local wells = setmetatable({}, { __mode = "k" })      -- item button -> its empty-slot well region
local insetIcons = setmetatable({}, { __mode = "k" }) -- item button -> true once its icon sits in the slot layer's inset box
local SlotIsEmpty                                      -- (button) -> true / false / nil, defined with the item reads below

local ART_FIELDS = { "NormalTexture", "ItemSlotBackground", "Background", "IconBorder" }
local ART_SETTERS = { "SetNormalTexture", "SetNormalAtlas", "Initialize" }
local EMPTY_SLOT_ATLASES = { ["bags-item-slot64"] = true, ["warband-bank-slot"] = true }

local HeldArt = FS.HeldArt
local HoldRegion, HoldNormalTexture, HookNormalSetters = HeldArt.Hold, HeldArt.HoldNormal, HeldArt.HookSetters

-- The iron themes' look (Viking, Runestone) as ItemSlotSkins.Iron answers it, { line, glow, text, ink, step }, or nil on every
-- other theme (and without the shared slot layer). Asked when a piece is built or painted, never at file scope: the theme is
-- only known from ADDON_LOADED on. Every iron branch below hangs on it, so the other themes draw exactly what they drew.
local function Iron()
    local slots = FS.ItemSlotSkins
    if slots and type(slots.Iron) == "function" then return slots.Iron() end
    return nil
end

-- A colour that a picked theme writes its own rgb into in place at the swap (Theme.Bind); Synthwave keeps the numbers. A copy,
-- so the shared table the Theme holds is not the one bound.
local function Bound(color, token)
    local copy = { color[1], color[2], color[3], color[4] }
    if type(FS.Theme.Bind) == "function" then FS.Theme.Bind(copy, token) end
    return copy
end
local AMBER = Bound(FS.Theme.COLOR_AMBER or { 1, 0.71, 0.28 }, "COLOR_GOLD")   -- a quest item's ring and its "!" mark

-- The slot's icon region by Blizzard's own lookup (GetItemButtonIconTexture in ItemButtonTemplate.lua): `Icon`, then `icon`, then
-- the global `<name>IconTexture`. Only the ItemButton intrinsic's `icon` was read before, so a template that names it `Icon`
-- (the other item button templates do) never had the empty-art clear or the corner and ring follow installed.
local function ItemIcon(button)
    if type(button) ~= "table" then return nil end
    local icon = button.Icon
    if type(icon) ~= "table" then icon = button.icon end
    if type(icon) ~= "table" and type(button.GetName) == "function" then
        local ok, name = pcall(button.GetName, button)
        if ok and type(name) == "string" then icon = _G[name .. "IconTexture"] end
    end
    if type(icon) == "table" then return icon end
    return nil
end

local GLOW_FIELDS = { "NewItemTexture", "BattlepayItemTexture", "flash", "IconQuestTexture" }
local GLOW_ANIMS = { "newitemglowAnim", "flashAnim" }
local stoppedAnims = setmetatable({}, { __mode = "k" })

local function SweepSlotArt(button)
    if not button then return end
    HoldNormalTexture(button)
    for _, field in ipairs(ART_FIELDS) do HoldRegion(button[field]) end
    for _, field in ipairs(GLOW_FIELDS) do HoldRegion(button[field]) end
    for _, field in ipairs(GLOW_ANIMS) do
        local anim = button[field]
        if type(anim) == "table" and type(anim.Stop) == "function" then
            pcall(anim.Stop, anim)
            if not stoppedAnims[anim] and type(hooksecurefunc) == "function"
                and pcall(hooksecurefunc, anim, "Play", function(self) pcall(self.Stop, self) end) then
                stoppedAnims[anim] = true
            end
        end
    end
end

-- True when `value` (an atlas name or a texture path) is the empty-slot art of this button.
local function IsEmptySlotArt(button, value)
    if type(value) ~= "string" then return false end
    return value == button.emptyBackgroundAtlas or value == button.emptyBackgroundTexture or EMPTY_SLOT_ATLASES[value] == true
end

local function ClearEmptyIcon(icon)
    if clearing[icon] then return end
    clearing[icon] = true
    pcall(icon.SetTexture, icon, nil)
    clearing[icon] = nil
end

-- An empty container slot's brown winged background IS the icon pointed at the
-- empty-slot atlas (see above), so a post-hook on the icon's own SetAtlas (and
-- SetTexture, for a template that uses `emptyBackgroundTexture`) clears it the
-- moment Blizzard puts it there; a real item texture is never touched.
local function HookEmptyIcon(button)
    local icon = ItemIcon(button)
    if not icon then return end

    if type(icon.GetAtlas) == "function" then
        local ok, atlas = pcall(icon.GetAtlas, icon)
        if ok and IsEmptySlotArt(button, atlas) then ClearEmptyIcon(icon) end
    end
    if type(hooksecurefunc) ~= "function" then return end
    if type(icon.SetAtlas) == "function" then
        pcall(hooksecurefunc, icon, "SetAtlas", function(self, atlas)
            if IsEmptySlotArt(button, atlas) then ClearEmptyIcon(self) end
        end)
    end
    if button.emptyBackgroundTexture ~= nil and type(icon.SetTexture) == "function" then
        pcall(hooksecurefunc, icon, "SetTexture", function(self, texture)
            if IsEmptySlotArt(button, texture) then ClearEmptyIcon(self) end
        end)
    end
end

-- Our plate under the icon: the two-corner cut plate the deck bag slots and the
-- action buttons wear (Theme.AddCut2Texture over slice_cut2_button.tga, TOP-LEFT
-- and BOTTOM-RIGHT chamfered, chamfer 6), BACKGROUND -8 as on the action buttons.
-- An empty slot shows just this and its ring. Without the Theme helper the slot
-- keeps its border and count and logs once.
local plateWarned = false
local function AddPlate(button)
    local Theme = FS.Theme
    if type(Theme.AddCut2Texture) ~= "function" or not Theme.SLICE_CUT2_BUTTON_TEXTURE then
        if not plateWarned then
            plateWarned = true
            FS.LogDegradeOnce("bags_plate", "Bags.lua: no slot plate, Theme.AddCut2Texture / SLICE_CUT2_BUTTON_TEXTURE missing")
        end
        return
    end
    local ok, plate = pcall(Theme.AddCut2Texture, button, Theme.SLICE_CUT2_BUTTON_TEXTURE, { 1, 1, 1, 1 }, "BACKGROUND", -8)
    if ok then
        button.fsBagPlate = plate
    elseif not plateWarned then
        plateWarned = true
        FS.LogDegradeOnce("bags_plate", "Bags.lua: slot plate failed: " .. tostring(plate))
    end
end

-- Icon corners: the cut that a mask would make.
--
-- A filled slot's icon is a SQUARE texture over the whole button, so its TOP-LEFT and BOTTOM-RIGHT corners
-- lie outside the cut of our plate and ring, and the icon art shows there as a pale square nub past the
-- ring. The obvious fix, a MaskTexture on the icon, does nothing on this client:
-- CreateMaskTexture and AddMaskTexture exist and clip nothing (verified in game 2026-09-17 with Blizzard's own
-- TempPortraitAlphaMask; see FILL_CORNER_TEXTURE in Theme.lua and SeatCutIcon in FrameHelpers.lua), and Lua
-- cannot tell a clipping mask from a dead one. So the cut is baked into art instead, the way the nameplate and
-- party bars erase their fill corners: ONE nine-sliced texture, the cut2 erase file (an opaque wedge in the two
-- cut corner slices and nothing else) in the panel colour, laid over the button's rect at the ring's own slice
-- margin so the engine draws its corner cells at the ring's scale. Its cut line sits 7.25 texels from the
-- corner, inside the ring's stroke (6.0 to 7.41), so none of the icon shows outside the cut and no gap shows
-- between stroke and icon. Theme.AddCut2Texture builds it, as it builds the plate.
--
-- Layer: OVERLAY -1. OVERLAY draws over the icon (ARTWORK); the ring (OVERLAY 1) stays on top of the wedge; the
-- glow (OVERLAY 0, ADD) also reaches into the cut triangle and must not be painted over.
--
-- The colour is Theme.COLOR_BG, the fill SkinPanel gives the bag windows, but opaque: that fill is 80% opaque,
-- so on a bright world behind the window the wedge reads a little darker than the panel around it.
-- An empty slot has no icon to cut, and an opaque wedge there would show as a dark triangle on the plate-less
-- corner, so the wedge is shown only while the icon holds an item. That follows the ICON, not a refresh
-- pass: the container path is SetShown then SetAtlas/SetTexture, the bank's is SetTexture then SetShown (an emptied
-- bank slot keeps its old texture and is just hidden), and BankPanelItemButtonMixin:Refresh also runs for a single
-- slot on ITEM_LOCK_CHANGED, outside the panel-wide refresh hooks. So the icon's five state setters get a
-- post-hook each (HookIconState, no method replaced), and every skin pass re-reads it as well.
--
-- All of it is our own region: nothing on the item button's secure side is touched, so it works in combat.
local ICON_CORNER_SUBLEVEL = -1
local ICON_STATE_METHODS = { "SetTexture", "SetAtlas", "SetShown", "Show", "Hide" }

-- One value off the icon; nil when the method is missing or throws.
local function ReadIcon(icon, method)
    if type(icon[method]) ~= "function" then return nil end
    local ok, value = pcall(icon[method], icon)
    if ok then return value end
    return nil
end

-- True while the slot's icon is shown and holds something other than the empty-slot art. A secret texture or
-- atlas is never compared or tested: it counts as an item.
local function IconArtIsAnItem(button, icon)
    if not ReadIcon(icon, "IsShown") then return false end
    local texture, atlas = ReadIcon(icon, "GetTexture"), ReadIcon(icon, "GetAtlas")
    if FS.IsSecret and (FS.IsSecret(texture) or FS.IsSecret(atlas)) then return true end
    if type(atlas) == "string" then return not IsEmptySlotArt(button, atlas) end
    return texture ~= nil and not IsEmptySlotArt(button, texture)
end

-- The art alone cannot tell an item from Blizzard's empty-slot art once the patch renames that art, so for a bag slot the
-- item API has the last word: a slot it reports empty never holds an item, whatever its icon shows.
local function IconHoldsItem(button)
    local icon = ItemIcon(button)
    if not icon then return false end
    if not IconArtIsAnItem(button, icon) then return false end
    return SlotIsEmpty(button) ~= true
end

local function SyncIconCorners(button)
    local corners = button.fsBagCorners
    -- An inset icon (DecorateSlot) has no corner past the cut. The wedge was opaque panel ink over a panel the world shows
    -- through, so it read as a black notch in every cut corner.
    if corners then corners:SetShown(not insetIcons[button] and IconHoldsItem(button)) end
end

local cornersWarned = false
local function WarnNoCorners(why)
    if cornersWarned then return end
    cornersWarned = true
    FS.LogDegradeOnce("bags_icon_corners", "Bags.lua: no icon corner cut, " .. why)
end

local function AddIconCorners(button)
    local Theme = FS.Theme
    local panel = Theme.COLOR_BG
    if type(Theme.AddCut2Texture) ~= "function" or not Theme.SLICE_CUT2_ERASE_TEXTURE or type(panel) ~= "table" then
        WarnNoCorners("Theme.AddCut2Texture / SLICE_CUT2_ERASE_TEXTURE / COLOR_BG missing")
        return
    end
    local ok, corners = pcall(Theme.AddCut2Texture, button, Theme.SLICE_CUT2_ERASE_TEXTURE,
        { panel[1], panel[2], panel[3], 1 }, "OVERLAY", ICON_CORNER_SUBLEVEL)
    if not ok then
        WarnNoCorners(tostring(corners))
        return
    end
    corners:Hide()
    button.fsBagCorners = corners
end

-------------------------------------------------------------------------------
-- Quality ring: the slot's outline, tinted by the item inside
-------------------------------------------------------------------------------

-- The ring (the cut outline Theme.SkinButton puts on every slot) takes the colour of the item's quality, so junk and
-- good items read apart at a glance. The default ring, on an empty or Common slot, is the dark violet
-- Theme.COLOR_BAG_RING (#5b2d9e; COLOR_BORDER on a Theme without it), dark enough that Blizzard's bright Epic purple
-- stands clear of it. Poor is grey; Uncommon, Rare, Epic, Legendary and up take Blizzard's bag colour for that
-- quality; an unknown quality and anything unreadable keep the default ring. Only the ring: the glow, the plate and
-- the icon are not touched. (BagBar.lua tints its slot edges the same way from Uncommon up.)
--
-- Colours: ColorManager.GetColorDataForBagItemQuality, the colours Blizzard's own item border used on these slots, and
-- the player's colour overrides come through it (12.1 ColorManager.lua). It has no Poor entry, so Poor reads
-- ColorManager.GetColorDataForItemQuality(0), also override-aware. A client without ColorManager falls back to the
-- ITEM_QUALITY_COLORS table BagBar.lua reads, and a client with neither keeps the default ring and logs once.
--
-- The quality is read per slot, not from Blizzard's border: C_Container.GetContainerItemInfo(bag, slot) for a container slot,
-- the `itemInfo` Blizzard just read for a bank slot (BankPanelItemButtonMixin:RefreshItemInfo). Both are plain
-- numbers on this API; a secret answer is never compared and keeps the default ring. The read happens on every skin
-- pass, which follows every UpdateItems and bank refresh, in combat too (bags are usable in combat, this API is not
-- restricted, and only our own ring region is written). The icon's state hooks re-apply the cached colour: an
-- icon that no longer holds an item drops it at once, without waiting for a pass.
local QUALITY_POOR, QUALITY_UNCOMMON = 0, 2   -- Enum.ItemQuality

local function BagIDOf(itemButton)
    if type(itemButton.GetBagID) ~= "function" then return nil end
    local ok, id = pcall(itemButton.GetBagID, itemButton)
    if not ok or type(id) ~= "number" or (FS.IsSecret and FS.IsSecret(id)) then return nil end
    return id
end

local function IsSecretValue(value)
    return FS.IsSecret and FS.IsSecret(value) and true or false
end

-- The item info of a slot, nil when there is none or it cannot be read plainly.
local function SlotItemInfo(button)
    local info = button.itemInfo -- a bank slot: Blizzard read it in Refresh
    if info == nil then
        if type(C_Container) ~= "table" or type(C_Container.GetContainerItemInfo) ~= "function" then return nil end
        local bag = BagIDOf(button)
        if not bag or type(button.GetID) ~= "function" then return nil end
        local okSlot, slot = pcall(button.GetID, button)
        if not okSlot or type(slot) ~= "number" or IsSecretValue(slot) then return nil end
        local ok, value = pcall(C_Container.GetContainerItemInfo, bag, slot)
        if not ok then return nil end
        info = value
    end
    if IsSecretValue(info) or type(info) ~= "table" then return nil end
    return info
end

-- True when the item API says this BAG slot holds nothing, false when it holds something, nil when that cannot be told (a
-- bank slot, no API, a secret answer). It reads (GetBagID, GetID) exactly as ContainerFrameMixin:UpdateItems does, so it
-- is the same answer Blizzard just painted from.
SlotIsEmpty = function(button)
    if not bagSlots[button] then return nil end
    if type(C_Container) ~= "table" or type(C_Container.GetContainerItemInfo) ~= "function" then return nil end
    local bag = BagIDOf(button)
    if not bag or type(button.GetID) ~= "function" then return nil end
    local okSlot, slot = pcall(button.GetID, button)
    if not okSlot or type(slot) ~= "number" or IsSecretValue(slot) then return nil end
    local ok, info = pcall(C_Container.GetContainerItemInfo, bag, slot)
    if not ok or IsSecretValue(info) then return nil end
    return info == nil
end

local qualityRingWarned = false

-- r, g, b of a quality colour table, nil unless all three are plain numbers.
local function ChannelsOf(color)
    if type(color) ~= "table" or IsSecretValue(color) then return nil end
    local r, g, b = color.r, color.g, color.b
    if type(r) ~= "number" or type(g) ~= "number" or type(b) ~= "number" then return nil end
    if IsSecretValue(r) or IsSecretValue(g) or IsSecretValue(b) then return nil end
    return r, g, b
end

local function QualityColorChannels(quality)
    local sourced = false
    if type(ColorManager) == "table" then
        local read = quality == QUALITY_POOR and ColorManager.GetColorDataForItemQuality or ColorManager.GetColorDataForBagItemQuality
        if type(read) == "function" then
            sourced = true
            local ok, color = pcall(read, quality)
            if ok then
                local r, g, b = ChannelsOf(color)
                if r then return r, g, b end
            end
        end
    end
    if type(ITEM_QUALITY_COLORS) == "table" then return ChannelsOf(ITEM_QUALITY_COLORS[quality]) end
    if not sourced and not qualityRingWarned then
        qualityRingWarned = true
        FS.LogDegradeOnce("bags_quality_ring", "Bags.lua: no item quality colours, slot rings keep the default colour")
    end
    return nil
end

-- r, g, b of the ring for an item quality; nil for the default ring.
local function QualityRingColor(quality)
    if type(quality) ~= "number" or IsSecretValue(quality) then return nil end
    if quality ~= QUALITY_POOR and quality < QUALITY_UNCOMMON then return nil end -- Common, and anything below Poor
    return QualityColorChannels(quality)
end

-- Reads the slot's item now and caches the ring colour it earns.
-- The slot's quest state (C_Container.GetContainerItemQuestInfo): isQuest when it holds a quest item, starts when the item
-- begins a quest not yet taken (the stock bag shows a "!" for it, TEXTURE_ITEM_QUEST_BANG on IconQuestTexture). Both false
-- when it cannot be read.
local function SlotQuestState(button)
    if not bagSlots[button] or type(C_Container) ~= "table" or type(C_Container.GetContainerItemQuestInfo) ~= "function" then
        return false, false
    end
    local bag = BagIDOf(button)
    if not bag or type(button.GetID) ~= "function" then return false, false end
    local okSlot, slot = pcall(button.GetID, button)
    if not okSlot or type(slot) ~= "number" or IsSecretValue(slot) then return false, false end
    local ok, quest = pcall(C_Container.GetContainerItemQuestInfo, bag, slot)
    if not ok or IsSecretValue(quest) or type(quest) ~= "table" then return false, false end
    local isQuest, questID, isActive = quest.isQuestItem, quest.questID, quest.isActive
    if IsSecretValue(isQuest) or IsSecretValue(questID) or IsSecretValue(isActive) then return false, false end
    local hasQuest = type(questID) == "number" and questID > 0
    return isQuest == true or hasQuest, hasQuest and not isActive
end

-- The quest-start mark: the stock "!" lives on IconQuestTexture, which is held (square art past the cut ring), so a
-- quest starter gets our own amber "!" in the slot's top-left corner instead. Kept off the button's fields (bangs).
local bangs = setmetatable({}, { __mode = "k" })
local function SyncQuestBang(button, starts)
    local bang = bangs[button]
    if not bang then
        if not starts or type(button.CreateFontString) ~= "function" then return end
        bang = button:CreateFontString(nil, "OVERLAY", nil, 7)
        if type(FS.Theme.ApplyFontGeneric) == "function" then
            FS.Theme.ApplyFontGeneric(bang, FS.Theme.FONT_MONO, 16, AMBER, "OUTLINE")
        else
            bang:SetFont(FS.Theme.FONT_MONO, 16, "OUTLINE")
        end
        bang:SetTextColor(AMBER[1], AMBER[2], AMBER[3], 1)
        bang:SetPoint("TOPLEFT", button, "TOPLEFT", 5, -3)
        bang:SetText("!")
        bangs[button] = bang
    end
    bang:SetShown(starts and IconHoldsItem(button) and true or false)
end

local function ReadSlotRing(button)
    local info = SlotItemInfo(button)
    local r, g, b = QualityRingColor(info and info.quality)
    local isQuest, starts = SlotQuestState(button)
    if isQuest then r, g, b = AMBER[1], AMBER[2], AMBER[3] end
    button.fsBagRingColor = r and { r, g, b } or nil
    SyncQuestBang(button, starts)
end

-- Writes the ring: the cached quality colour while the icon holds an item, else the default ring.
local function SyncSlotRing(button)
    local skin = button.fsSkin
    local ring = skin and skin.border and skin.border.ring
    if not ring then return end
    if not IconHoldsItem(button) then button.fsBagRingColor = nil end
    -- an empty or Common slot wears the iron line colour under the iron themes, the dark violet (Theme.COLOR_BAG_RING) elsewhere
    local iron = Iron()
    local color = button.fsBagRingColor or (iron and iron.line) or FS.Theme.COLOR_BAG_RING or FS.Theme.COLOR_BORDER
    if color then ring:SetVertexColor(color[1], color[2], color[3], 1) end
end

-- The empty-slot well. An empty bag slot's stock art is the ICON pointed at an atlas (emptyBackgroundAtlas, ItemButtonTemplate
-- SetItemButtonTexture_Base), and what the older code had was a name match on that atlas, installed per button once, on
-- the one `icon` key, with IconHoldsItem counting any unrecognised art as an item (so the wedge and ring then treated the
-- slot as filled). Why the pouch still showed in game could not be read offline (the release client's art is not in the
-- repo); each of those is a way for it to slip past, and none of them can fail a cover that follows the item API. The
-- well does not look at the art. It is the slot plate's own shape,
-- drawn over the icon (OVERLAY -3: above the icon, under the corner wedge, the glow and the ring) and shown exactly while
-- the item API says the slot is empty, so whatever Blizzard puts in an empty icon is covered, and that art is also cleared
-- off the icon (the same SetTexture(nil) the exact-name clear makes). Our own region only: nothing protected is touched.
local WELL_SUBLEVEL = -3

local wellWarned = false
-- `step` (the iron themes' small plate, 2) draws the well at that stair, the shape of the plate under it.
local function AddWell(button, step)
    if wells[button] ~= nil then return end   -- made, or failed once (false): never retried, so no orphan region per pass
    local Theme = FS.Theme
    if type(Theme.AddCut2Texture) ~= "function" or not Theme.SLICE_CUT2_BUTTON_TEXTURE then return end -- AddPlate logs it
    local ok, well
    if step then
        ok, well = pcall(function()
            local t = Theme.AddSliceTexture(button, "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\slice_cut2_button_c" .. step .. ".tga",
                { 1, 1, 1, 1 }, "OVERLAY", WELL_SUBLEVEL)
            Theme.ApplyNineSlice(t, step)
            return t
        end)
    else
        ok, well = pcall(Theme.AddCut2Texture, button, Theme.SLICE_CUT2_BUTTON_TEXTURE, { 1, 1, 1, 1 }, "OVERLAY", WELL_SUBLEVEL)
    end
    if not ok then
        wells[button] = false
        if not wellWarned then
            wellWarned = true
            FS.LogDegradeOnce("bags_well", "Bags.lua: no empty-slot well: " .. tostring(well))
        end
        return
    end
    well:Hide()
    wells[button] = well
end

-- Drops whatever art an emptied bag slot's icon still wears (an atlas or a texture; a secret one is left alone).
local function ClearIconArt(icon)
    if type(icon) ~= "table" then return end
    local atlas, texture = ReadIcon(icon, "GetAtlas"), ReadIcon(icon, "GetTexture")
    if IsSecretValue(atlas) or IsSecretValue(texture) then return end
    if atlas ~= nil or texture ~= nil then ClearEmptyIcon(icon) end
end

local function SyncWell(button)
    local well = wells[button]
    if not well then return end
    local empty = SlotIsEmpty(button) == true
    well:SetShown(empty)
    if empty then ClearIconArt(ItemIcon(button)) end
end

-- The shared item slot's layer (Core/ItemSlotSkins.lua: quality LED and 2 px edge, glint, hover brackets, cooldown drain, locked
-- tape) sits over this base skin and asks what the slot holds through this reader. The item API answers it fresh each time (the
-- lock state changes without any of the icon's art changing), never a cached ring colour; a quality or lock flag that cannot
-- be read plainly is the layer's to treat as unknown. The layer is absent from a build without the file (and from the Bags
-- harness), so every call here is a no-op then.
local function SlotDecorState(button)
    local info = SlotItemInfo(button)
    return { quality = info and info.quality, locked = info and info.isLocked, empty = not IconHoldsItem(button) }
end

local function DecorateSlot(button)
    local slotSkins = FS.ItemSlotSkins
    if slotSkins and slotSkins.Decorate and slotSkins.Decorate(button, SlotDecorState) and slotSkins.SeatIcon then
        -- the icon in the layer's inset box: its corners clear the cut, so the corner wedge is not shown under the layer
        slotSkins.SeatIcon(button, ItemIcon(button))
        insetIcons[button] = true
    end
end

local function RefreshSlotDecor(button)
    local slotSkins = FS.ItemSlotSkins
    if slotSkins and slotSkins.Refresh then slotSkins.Refresh(button) end
end

-- Everything that follows the icon: the well, the corner wedge, the ring and the shared slot layer.
local function SyncSlot(button)
    SyncWell(button)
    SyncIconCorners(button)
    SyncSlotRing(button)
    RefreshSlotDecor(button)
end

-- One post-hook per icon state setter (no method replaced), installed once per button.
-- Item icon art carries a light 1 to 2 px bevel of its own, which showed as a silver edge at the slot's two uncut
-- corners, inside our ring. The icon is cropped 7% a side as on the action bars; SetAtlas (the empty-slot art)
-- writes its own coords, so the crop goes back on after every texture or atlas the icon takes.
local ICON_CROP = { 0.07, 0.93, 0.07, 0.93 }
local function CropIcon(icon)
    if type(icon.SetTexCoord) == "function" then pcall(icon.SetTexCoord, icon, ICON_CROP[1], ICON_CROP[2], ICON_CROP[3], ICON_CROP[4]) end
end

local function HookIconState(button)
    local icon = ItemIcon(button)
    if not icon or type(hooksecurefunc) ~= "function" then return end
    CropIcon(icon)
    local function sync() CropIcon(icon); SyncSlot(button) end
    for _, method in ipairs(ICON_STATE_METHODS) do
        if type(icon[method]) == "function" then pcall(hooksecurefunc, icon, method, sync) end
    end
end

-- One-time per-button setup (the per-button guard below), same idempotency
-- shape as Loot.lua's fsLootRowSkinned: buttons are POOLED (a container's
-- `.Items` entries are reused across bag-content changes; BankPanel's
-- `itemButtonPool` reuses released buttons the same way), so a plain guard
-- field is correct rather than a per-scan rebuild. `button.Count` is confirmed
-- via ContainerFrameMixin:UpdateItems's own
-- `SetItemButtonCount(itemButton, itemCount)` call and
-- BankPanelItemButtonMixin:Refresh's identical call (ContainerFrame.lua line
-- ~1061, BankFrame.lua line ~536), and Blizzard_ItemButton's
-- ItemButtonTemplate.lua (`button.Count or _G[button:GetName().."Count"]`) --
-- the same native ItemButton widget Loot.lua's row.Item already skins, since
-- every item-slot template here (ContainerFrameItemButtonTemplate,
-- BankItemButtonTemplate) is `<ItemButton mixin="...">`, not a bespoke
-- Button. `.IconBorder` (the quality border, vertex-colored per-item by the
-- shared `SetItemButtonQuality`, called from both UpdateItems and
-- BankPanelItemButtonMixin:Refresh) is slot art too and is held hidden with the
-- rest (see above); our ring (Theme.SkinCutButton) is a separate OVERLAY layer
-- and the only border a slot wears. The slot art sweep runs on EVERY pass (it
-- only does work for a region it has not held yet), because a combined-bag slot
-- makes its ItemSlotBackground after our first pass.
--
-- The icon is NOT inset to the cut ring (FrameHelpers.SeatCutIcon is not
-- used), same decision as Loot.lua: icons are not inset to the cut ring. The icon
-- is a Blizzard region and the square IconQuestTexture (37 x 38) and
-- NewItemTexture over it would poke past the ring anyway, so moving only the icon
-- would detach them from the item by the inset instead of fixing the corners.
-- The icon keeps its full size; its two corners outside the cut are covered by the
-- wedge above (AddIconCorners). The icon hooks go in last so they sit after the empty-art clear.
local function SkinItemButton(button, isBagSlot)
    if not button then return end
    SweepSlotArt(button)
    if isBagSlot then bagSlots[button] = true end
    if not button.fsBagItemSkinned then
        button.fsBagItemSkinned = true

        HookNormalSetters(button, ART_SETTERS, SweepSlotArt)
        HookEmptyIcon(button)
        -- the iron themes' slot is the small plate (a 2 pixel step, the character window's gear slots): IronSlot draws the face and
        -- answers the step for the ring; its icon sits inset in the shared slot layer, so no corner wedge is needed
        local mats = FS.ThemeMaterials
        local step = mats and mats.IronSlot and mats.IronSlot(button)
        if not step then AddPlate(button) end
        if SkinCutButton then
            SkinCutButton(button, { count = button.Count, chamfer = step })
        end
        if not step then AddIconCorners(button) end
        if isBagSlot then AddWell(button, step) end
        HookIconState(button)
        DecorateSlot(button)
    end
    if isBagSlot and wells[button] == nil then
        local iron = Iron()
        AddWell(button, iron and iron.step)
    end
    ReadSlotRing(button)
    SyncSlot(button)
end

-- Calls fn(itemButton) for every currently-valid item button of a container or
-- the combined-bag frame: container.Items[1 .. size], the slots Blizzard's own
-- EnumerateValidItems walks.
--
-- Never call EnumerateValidItems (or GetBagSize) from here. GetBagSize fills
-- `self.size` itself when it is nil (a container frame never generated, or the
-- individual frames while the combined window is in use), so from addon code
-- that write lands under OUR taint. The stock item click reads the frame's
-- size, so a later right click on a bag item became ADDON_ACTION_FORBIDDEN
-- UseContainerItem (live 2026-11-18: the block-time sweep found
-- ContainerFrame1-6.size written by forever-stuwave). Reading the field is
-- harmless; a nil size means no valid slots yet, so nothing to visit.
local function EachContainerItem(container, fn)
    if type(container) ~= "table" or type(container.Items) ~= "table" then return end
    local size = rawget(container, "size")
    if type(size) ~= "number" then return end
    for i = 1, size do
        local itemButton = container.Items[i]
        if not itemButton then return end
        fn(itemButton)
    end
end

-------------------------------------------------------------------------------
-- Bag bar hover: light up the slots a bag covers
-------------------------------------------------------------------------------

-- Hovering a bag button in OUR bag bar (BagBar.lua) calls FS.BagHighlight.Set(bagID); the
-- item slots of that bag, in whichever bag window is open (the combined window or the
-- individual ones), wear a thin ring and glow in the hover colour. Leaving calls Clear.
--
-- Why this is not Blizzard's own highlight: the stock one is EventRegistry
-- "BagSlot.OnEnter", which only the STOCK bag buttons trigger (BaseBagSlotButtonMixin:
-- BagSlotOnEnter) and BagBar.lua dims those with mouse off, so it never fires; its
-- listener (ContainerFrameCombinedBagsMixin) exists in the combined window only, bails out
-- unless the stock bar is "expanded", and shows a Blizzard store-art texture (BagIndicator,
-- Interface\Store\store-item-highlight). Faking the event from addon code would run
-- Blizzard's callbacks under our taint. So this is our own pair of regions.
--
-- Only OUR regions on the item buttons are shown or hidden (a ring and a glow, made like
-- the cut border the slots already wear): no attribute, anchor, size, parent or Show/Hide
-- on an item button, which is secure. Texture show/hide is legal in combat.
--
-- The state is the bag ID, not a per-button flag: pooled item buttons are re-used for other
-- bags and (re)built while the window opens, so every UpdateItems pass re-applies it
-- (SyncItemHighlight from SkinContainerItems), and closing the window clears its slots.
local HIGHLIGHT_ALPHA_GLOW = 0.9
local highlightBag = nil              -- the bag ID being hovered, nil = none
local highlightFailed = false         -- Theme could not build the regions; logged once

-- The two regions, made once per button. Same cut2 set as the slot's border (chamfer 6):
-- the outline ring on top, the cut2 glow (ADD, hollow inside, hangs out by its pad) under it.
local function EnsureHighlight(itemButton)
    local hl = itemButton.fsBagHighlight
    if hl or highlightFailed then return hl end
    local Theme = FS.Theme
    -- the iron themes light the ring in the rune glow (their plates draw no neon), the others in the health colour
    local iron = Iron()
    local color = iron and iron.glow or Theme.COLOR_HEALTH or { 1, 0.18, 0.592 }
    -- a theme that draws no glow (the iron two, Minimalist, the Glow switch off) lights the ring alone; Shades thins the glow
    local glowOn = type(Theme.FxOn) ~= "function" or Theme.FxOn("glow")
    -- Each region is hidden the moment it exists, so a step that throws after it cannot leave a
    -- visible orphan on the slot. The ring is built here (what Theme.AddCut2Texture does) for the same reason.
    local ok, result = pcall(function()
        local glow
        if glowOn then
            local pad = Theme.SLICE_CUT2_GLOW_PAD
            glow = itemButton:CreateTexture(nil, "OVERLAY", nil, 2)
            glow:Hide()
            glow:SetTexture(Theme.SLICE_CUT2_GLOW_TEXTURE)
            Theme.ApplyNineSlice(glow, Theme.SLICE_CUT2_GLOW_MARGIN)
            glow:SetPoint("TOPLEFT", itemButton, "TOPLEFT", -pad, pad)
            glow:SetPoint("BOTTOMRIGHT", itemButton, "BOTTOMRIGHT", pad, -pad)
            glow:SetBlendMode("ADD")
            glow:SetVertexColor(color[1], color[2], color[3], Theme.GlowScaled and Theme.GlowScaled(HIGHLIGHT_ALPHA_GLOW) or HIGHLIGHT_ALPHA_GLOW)
        end
        local ring = itemButton:CreateTexture(nil, "OVERLAY", nil, 3)
        ring:Hide()
        if iron then
            -- the small plate's ring, at the step the slot's own ring wears
            ring:SetTexture((Theme.Cut2ButtonSet(iron.step)))
            Theme.ApplyNineSlice(ring, Theme.RingMargin(iron.step))
        else
            ring:SetTexture(Theme.SLICE_CUT2_OUTLINE_TEXTURE)
            Theme.ApplyNineSlice(ring, Theme.RingMargin(Theme.SLICE_CUT_MARGIN))
        end
        ring:SetPoint("TOPLEFT", itemButton, "TOPLEFT", 0, 0)
        ring:SetPoint("BOTTOMRIGHT", itemButton, "BOTTOMRIGHT", 0, 0)
        ring:SetVertexColor(color[1], color[2], color[3], color[4] or 1)
        return { glow = glow, ring = ring }
    end)
    if ok then
        itemButton.fsBagHighlight = result
        return result
    end
    highlightFailed = true
    FS.LogDegradeOnce("bags_hover_highlight", "Bags.lua: bag hover highlight unavailable: " .. tostring(result))
    return nil
end

-- Brings one item button in line with the hovered bag. `shown` is the owning window's state:
-- a closed window shows nothing. A button that never lit stays untouched while nothing is hovered.
local function SyncItemHighlight(itemButton, shown)
    if not itemButton then return end
    local hl = itemButton.fsBagHighlight
    if not hl and highlightBag == nil then return end
    local want = shown and highlightBag ~= nil and BagIDOf(itemButton) == highlightBag
    if want and not hl then hl = EnsureHighlight(itemButton) end
    if not hl then return end
    hl.ring:SetShown(want and true or false)
    if hl.glow then hl.glow:SetShown(want and true or false) end
end

local function ContainerShown(container)
    if type(container.IsShown) ~= "function" then return false end
    local ok, shown = pcall(container.IsShown, container)
    return ok and shown and true or false
end

local function SyncContainerHighlight(container)
    if not container then return end
    local shown = ContainerShown(container)
    EachContainerItem(container, function(itemButton) SyncItemHighlight(itemButton, shown) end)
end

-- One container that throws must not skip the others; logged once.
local syncFailureLogged = false
local function SafeSyncContainer(container)
    local ok, err = pcall(SyncContainerHighlight, container)
    if not ok and not syncFailureLogged then
        syncFailureLogged = true
        FS.LogDegradeOnce("bags_hover_sync", "Bags.lua: bag hover highlight sync failed: " .. tostring(err))
    end
end

local function SyncAllHighlights()
    for i = 1, MAX_CONTAINERS do
        SafeSyncContainer(_G["ContainerFrame" .. i])
    end
    SafeSyncContainer(_G["ContainerFrameCombinedBags"])
end

FS.BagHighlight = {
    -- bagID: Enum.BagIndex value of the hovered bag; anything that is not a number clears.
    Set = function(bagID)
        highlightBag = type(bagID) == "number" and bagID or nil
        SyncAllHighlights()
    end,
    Clear = function()
        highlightBag = nil
        SyncAllHighlights()
    end,
}

-- Skins every currently-valid item button on a container/combined-bag frame, and re-applies
-- the hover highlight to it (the window just opened or repopulated).
local RefreshWindow  -- (frame): lays the window out around the grid; defined with the window below

local function SkinContainerItems(container)
    local shown = container and ContainerShown(container) or false
    EachContainerItem(container, function(itemButton)
        SkinItemButton(itemButton, true)
        SyncItemHighlight(itemButton, shown)
    end)
    if container and RefreshWindow then RefreshWindow(container) end
end

-- Skins every currently-active item button on the bank panel. BankPanelMixin's
-- own `EnumerateValidItems` (confirmed via Blizzard_UIPanels_Game/BankFrame.lua)
-- is a DIFFERENT shape from the container one above: it returns
-- `self.itemButtonPool:EnumerateActive()`, a FramePool iterator yielding just
-- the button (no index), not `index, itemButton` -- so it gets its own loop
-- rather than reusing SkinContainerItems.
local function SkinBankItems(panel)
    if not panel or type(panel.EnumerateValidItems) ~= "function" then return end

    for itemButton in panel:EnumerateValidItems() do
        SkinItemButton(itemButton)
    end
end

-- Hooks a container's (or the bank panel's) item-repopulation method so newly
-- acquired/refreshed buttons get skinned without a separate rescan driver.
-- Per-INSTANCE hooksecurefunc, never on the shared mixin table: `mixin="..."`
-- in the owning template XML (ContainerFrameTemplate, the
-- ContainerFrameCombinedBags frame itself, BankPanelTemplate -- all confirmed
-- in their own .xml) copies each mixin function onto the FRAME INSTANCE at
-- creation time, so e.g. `ContainerFrame1.UpdateItems` is already its own
-- copied reference by the time this file runs; hooking `ContainerFrameMixin.UpdateItems`
-- (the shared table) afterward would hook a function no live frame instance
-- still points at. `frame.fsBagItemHooks`, a table keyed by method name (same
-- per-path-table idiom PanelSkins.lua's `ApplyGutsRows` retry guard uses),
-- since the bank panel needs two independently-guarded hooks on one frame.
local function HookItemRefresh(frame, methodName, skinFn)
    if not frame or type(frame[methodName]) ~= "function" then return end

    frame.fsBagItemHooks = frame.fsBagItemHooks or {}
    if frame.fsBagItemHooks[methodName] then return end
    frame.fsBagItemHooks[methodName] = true

    hooksecurefunc(frame, methodName, function(self)
        skinFn(self)
    end)
end

-------------------------------------------------------------------------------
-- Money line (the data bar's GOLD look on Blizzard's SmallMoneyFrame)
-------------------------------------------------------------------------------

-- The bag window's money line is a SmallMoneyFrame (ContainerMoneyFrameTemplate,
-- `MoneyFrame` on every container and on the combined bags frame; the bank's is
-- `BankPanel.MoneyFrame.MoneyDisplay`): Gold/Silver/CopperButton, each a Button
-- with a `Text` ButtonText and a coin NormalTexture (atlas coin-gold / silver /
-- copper). It is restyled in place, not replaced, so Blizzard keeps owning the
-- amounts, the leading-denomination collapse (a zero gold button is hidden) and
-- the click to pick money up: the coin atlas is held hidden, a glowing dot takes
-- its place, and the text gets the data bar's font and colour.
--
-- DUPLICATION: these numbers mirror DataBar.lua's GOLD segment (COIN_GOLD,
-- COIN_SILVER, COIN_COPPER, COIN_SIZE, COIN_TEXT_GAP, the `ApplyMono(text, 11,
-- color)` call and the glow_round.tga disc, drawn ADD). They are file-local
-- there and DataBar.lua loads after this file, so they cannot be read from it;
-- bags-harness.py parses them out of DataBar.lua and fails if they drift.
local COIN_GOLD   = Bound({ 1, 0.714, 0.282 }, "COLOR_GOLD")   -- --amber
local COIN_SILVER = { 0.78, 0.93, 1 }     -- pale cyan-white
local COIN_COPPER = { 1, 0.42, 0.55 }     -- warm pink
-- A picked theme has no Synthwave cyan-white or pink to spend: its gold is the gold token, its silver the muted token lifted
-- half way to white and its copper the health token half way to the gold, written in place at the swap (Synthwave keeps the
-- numbers above, and the data bar next door keeps its own).
if type(FS.Theme.OnRebind) == "function" then
    FS.Theme.OnRebind(function()
        local T = FS.Theme
        if T.COLOR_MUTED then COIN_SILVER[1], COIN_SILVER[2], COIN_SILVER[3] = T.MixRgb(T.COLOR_MUTED, { 1, 1, 1 }, 0.5) end
        if T.COLOR_HEALTH and T.COLOR_GOLD then COIN_COPPER[1], COIN_COPPER[2], COIN_COPPER[3] = T.MixRgb(T.COLOR_HEALTH, T.COLOR_GOLD, 0.5) end
    end)
end
local COIN_SIZE = 9
local COIN_FLAT = 4       -- the dot of a theme without glow: a flat square this many units across
local COIN_TEXT_GAP = 2
local COIN_FONT_SIZE = 11
local COIN_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\glow_round.tga"

local COIN_BUTTONS = {
    { field = "GoldButton", color = COIN_GOLD },
    { field = "SilverButton", color = COIN_SILVER },
    { field = "CopperButton", color = COIN_COPPER },
}

local function StyleCoinText(button, color)
    local text = button.Text
    if type(text) ~= "table" and type(button.GetFontString) == "function" then
        local ok, fontString = pcall(button.GetFontString, button)
        text = ok and fontString or nil
    end
    if type(text) ~= "table" or type(text.SetFont) ~= "function" then return nil end
    if FS.Theme.ApplyMono then pcall(FS.Theme.ApplyMono, text, COIN_FONT_SIZE, color) end
    return text
end

-- Colorblind mode (MoneyFrame.lua reads the `colorblindMode` CVar through
-- CVarCallbackRegistry:GetCVarValueBool, in every MoneyFrame_Update): Blizzard
-- clears the coin textures, sizes each button to its text with no coin gap and
-- prints g/s/c letters after the numbers, so a dot left of the number would sit on
-- the previous denomination's letter. The dots are hidden while it is on.
local function IsColorblind()
    local registry = _G["CVarCallbackRegistry"] -- read via _G, not in .luacheckrc's globals
    if type(registry) == "table" and type(registry.GetCVarValueBool) == "function" then
        local ok, on = pcall(registry.GetCVarValueBool, registry, "colorblindMode")
        if ok then return on == true end
    end
    if type(GetCVar) == "function" then
        local ok, value = pcall(GetCVar, "colorblindMode")
        if ok then return value == "1" end
    end
    return false
end

-- Our dot is an addon texture, so Hide/Show on it is safe. Re-evaluated from every
-- path Blizzard's update takes through the button (SetText runs on each
-- MoneyFrame_Update, which is also where a CVar change lands) and from the restyle
-- hooks below, so the dot follows the mode both ways.
local function SyncCoinDot(button)
    local dot = button.fsBagCoinDot
    if dot then dot:SetShown(not IsColorblind()) end
end

-- One coin button: coin atlas hidden and held, the text restyled and re-restyled
-- when Blizzard swaps the button's font object (SetMoneyFrameColor does), a dot
-- before the number. The dot is a texture ON the button, so a collapsed (hidden)
-- denomination takes its dot with it. The coin sits at the button's right and the
-- number right-aligned next to it, so the dot goes left of the number, into the
-- blank the hidden coin leaves behind the previous denomination.
local function StyleCoinButton(button, color)
    if type(button) ~= "table" or button.fsBagCoin then return end
    button.fsBagCoin = true

    HoldNormalTexture(button)
    HookNormalSetters(button, { "SetNormalTexture", "SetNormalAtlas" }, function(self)
        HoldNormalTexture(self)
        SyncCoinDot(self)
    end)

    local text = StyleCoinText(button, color)
    if type(hooksecurefunc) == "function" and type(button.SetNormalFontObject) == "function" then
        pcall(hooksecurefunc, button, "SetNormalFontObject", function(self)
            StyleCoinText(self, color)
            SyncCoinDot(self)
        end)
    end

    if text and type(button.CreateTexture) == "function" then
        local dot = button:CreateTexture(nil, "OVERLAY")
        local theme = FS.Theme
        if type(theme.FxOn) == "function" and not theme.FxOn("glow") then
            -- a theme that draws no glow (the iron two, Minimalist, the Glow switch off) marks the coin with a flat square
            dot:SetColorTexture(color[1], color[2], color[3], 1)
            dot:SetSize(COIN_FLAT, COIN_FLAT)
            if dot.SetSnapToPixelGrid then
                pcall(dot.SetSnapToPixelGrid, dot, true)
                if dot.SetTexelSnappingBias then pcall(dot.SetTexelSnappingBias, dot, 0) end
            end
        else
            dot:SetTexture(COIN_TEXTURE)
            dot:SetBlendMode("ADD")
            dot:SetVertexColor(color[1], color[2], color[3], 1)
            dot:SetSize(COIN_SIZE, COIN_SIZE)
        end
        dot:SetPoint("RIGHT", text, "LEFT", -COIN_TEXT_GAP, 0)
        button.fsBagCoinDot = dot
        SyncCoinDot(button)
        HookNormalSetters(button, { "SetText" }, SyncCoinDot)
    end
end

-- The SmallMoneyFrame behind a container/panel: `frame.MoneyFrame` itself on a
-- container, its `.MoneyDisplay` child on the bank panel's wrapper.
local function ResolveMoneyDisplay(frame)
    local money = type(frame) == "table" and frame.MoneyFrame
    if type(money) ~= "table" then return nil end
    if type(money.GoldButton) == "table" then return money end
    local display = money.MoneyDisplay
    if type(display) == "table" and type(display.GoldButton) == "table" then return display end
    return nil
end

-- True when the frame has a money line in the data bar look (already or now),
-- false when it has none to restyle, so the caller can fall back to the older
-- name-based font-only helper.
local function StyleBagMoney(frame)
    local display = ResolveMoneyDisplay(frame)
    if not display then return false end
    if display.fsBagMoney then return true end
    display.fsBagMoney = true
    for _, spec in ipairs(COIN_BUTTONS) do StyleCoinButton(display[spec.field], spec.color) end
    return true
end

-------------------------------------------------------------------------------
-- Window: header row, item grid, footer (the approved bag redesign)
-------------------------------------------------------------------------------

-- Design: mockups/minimap-bags-cleanup-2026-11-12.html, "BAGS // HEADER + LEFTOVER ART", the PROPOSED panel (drawn at 2x:
-- every number below is that mockup's pixels halved). From the top: the window edge, MARGIN, one header row (the search
-- field from the grid's left edge, the sort key and the close key ending on the grid's right edge), MARGIN, the item
-- grid, RULE_GAP, a one pixel violet rule, the footer line (slot count at the grid's left edge, money at its right
-- edge), the window edge FOOT_BELOW under the grid.
--
-- Blizzard keeps ~75 units above the grid for its own title, search box and buttons and anchors the grid to the money
-- frame, and neither can change without replacing container methods, so the window is OUR chrome frame, a child of the
-- container, sized around the MEASURED item grid (the window's top lies below the container's top, its bottom a little
-- under the container's bottom). What Blizzard owns and keeps (the search box, the sort button, the close button and the
-- money frame) is not replaced: the first three keep their scripts, get their stock art held invisible (FS.HeldArt) and
-- are re-anchored onto our rects after every Blizzard placement (the post-hook on UpdateItems already there runs after
-- ContainerFrameMixin:UpdateSearchBox in Update()); the money frame stays functional at alpha 0 while our own footer shows
-- the amount. Item buttons are never anchored to, resized or reparented, and every anchor of ours points at the container
-- or at our own frames, so a protected container is left alone in combat.
--
-- The watched-currency strip (BackpackTokenFrame, shown under the money line while a currency is on the backpack) is not in
-- the approved mockup; it was Blizzard's gold-edged box hanging off the window and over the footer. While it is shown the
-- window gets a row of its own for it under the footer (a cut plate of ours under it, the strip seated on the row the way the
-- search box is, its border art held, its counts in the footer's mono); with no strip the window is exactly the approved one.
-- Structure from the retail 12.1.0 Blizzard_TokenUI and ContainerFrame.lua (the 16001 dump has the frame, not its children).
--
-- Pixels: every edge is a whole screen pixel (a design value is rounded once, so equal values give equal pixel counts at
-- any UI scale); a key is the next EVEN pixel count up from its 17 units, so a glyph of even size centres exactly.
local METRICS = {
    MARGIN = 7,          -- window edge to the header row, the row to the grid, the window edge to the grid sides
    KEY = 17,            -- the sort and close keys, and the height of the search field
    KEY_GAP = 4,         -- sort key to close key
    SEARCH_GAP = 6,      -- search field to sort key
    CELL = 19,           -- the magnifier's cell at the left of the search field
    KEY_CHAMFER = 3,
    SEARCH_CHAMFER = 4,
    RULE_GAP = 7,        -- grid to the footer rule
    FOOT_BELOW = 27,     -- grid to the window's bottom edge
    FONT = 11,           -- the footer's mono size, the data bar's
    TOKEN_H = 17,        -- the watched-currency strip under the footer (its stock height); only while Blizzard shows it
    TOKEN_PAD = 13,      -- the stock strip's padding right of its last token: tokens sit 17 from its edge, their icon 4 past that
    -- The iron themes' plate has an inner frame line 3 pixels in and a 6 pixel stair at each corner, so content seats further in
    -- (opts.iron): every margin is at least IRON_MARGIN_PX physical pixels (past the line and the stair), and the footer is
    -- IRON_FOOT_PX under the grid so its text box ends 6 or more pixels above the bottom line instead of on it.
    -- The footer count and money sit IRON_TEXT_PX in from the plate's sides (further in than the grid, which reads as cramped
    -- against the frame line), and the footer is IRON_FOOT_PX tall so the text clears the rule and the bottom line by 8 or more.
    IRON_MARGIN_PX = 8,
    IRON_FOOT_PX = 44,
    IRON_TEXT_PX = 14,
    -- Ice and Fire draw a band along the foot of every plate (Ice's frost dots end 12 units up, Fire's heat has faded to under
    -- 40 % alpha by 19): the window grows by this many units below its footer (and the currency strip) so the count and money
    -- sit above the band. UI units, as the band is; a theme not listed here has no such band.
    FOOT_CLEAR = { ice = 12, fire = 18 },
}

-- The layout of one window in UI units, from the grid's size and the pixels per unit. Positions are from the chrome's top
-- left corner (x right, y down). opts.search / opts.sort: whether the header row has them (a bag without them has the
-- close key alone). opts.tokens: whether Blizzard's watched-currency strip is shown in this window (it gets a row of its
-- own under the footer). opts.foot: UI units of clearance added under the whole footer (METRICS.FOOT_CLEAR, for the plate
-- band of Ice and Fire); nothing above it moves. Pure: no frame is read or written.
local function ComputeLayout(gridWidth, gridHeight, es, opts)
    opts = opts or {}
    local function px(units) return math.floor(units * es + 0.5) end
    local function even(units)
        local n = math.max(2, math.ceil(units * es - 1e-6))
        if n % 2 == 1 then n = n + 1 end
        return n
    end
    local m, key = px(METRICS.MARGIN), even(METRICS.KEY)
    if opts.iron then m = math.max(m, METRICS.IRON_MARGIN_PX) end
    local keyGap, searchGap, cell = px(METRICS.KEY_GAP), px(METRICS.SEARCH_GAP), even(METRICS.CELL)
    local gw, gh = math.max(1, px(gridWidth)), math.max(1, px(gridHeight))

    local gridLeft, gridTop = m, m + key + m
    local gridRight, gridBottom = gridLeft + gw, gridTop + gh
    local width = gridRight + m
    local ruleY = gridBottom + px(METRICS.RULE_GAP)
    local footBottom = gridBottom + px(METRICS.FOOT_BELOW)
    if opts.iron then footBottom = math.max(footBottom, gridBottom + METRICS.IRON_FOOT_PX) end
    local height = footBottom
    local bandTop = ruleY + 1
    local centre = math.floor((bandTop + footBottom) / 2 + 0.5)
    -- the watched-currency strip: a row under the footer (the window grows by the strip and a margin under it). Blizzard's
    -- strip keeps 13 of padding right of its last token, so its frame ends that much less MARGIN past the plate: the tokens
    -- then end a margin inside the plate like everything else
    local tokens
    if opts.tokens then
        tokens = { x = gridLeft, y = footBottom, w = gw, h = px(METRICS.TOKEN_H), slack = px(METRICS.TOKEN_PAD) - m }
        height = footBottom + tokens.h + m
    end
    height = height + px(opts.foot or 0)

    local closeX = gridRight - key
    local out = {
        es = es, width = width, height = height,
        grid = { left = gridLeft, right = gridRight, top = gridTop, bottom = gridBottom },
        close = { x = closeX, y = m, w = key, h = key },
        rule = { x = gridLeft, y = ruleY, w = gw, h = 1 },
        band = { y = bandTop, h = footBottom - bandTop },
        count = { x = opts.iron and math.max(gridLeft, METRICS.IRON_TEXT_PX) or gridLeft, cy = centre },
        money = { right = opts.iron and math.min(gridRight, width - METRICS.IRON_TEXT_PX) or gridRight, cy = centre },
        tokens = tokens,
    }
    local rightEdge = closeX
    if opts.sort then
        local sortX = closeX - keyGap - key
        out.sort = { x = sortX, y = m, w = key, h = key }
        rightEdge = sortX
        if opts.search then
            local w = sortX - searchGap - gridLeft
            if w >= cell + px(8) then
                out.search = { x = gridLeft, y = m, w = w, h = key }
                out.cell = { x = gridLeft, y = m, w = cell, h = key }
            end
        end
    end
    -- every value above is a whole pixel count so far; back to units
    local function units(t)
        for k, v in pairs(t) do
            if type(v) == "table" then units(v) elseif type(v) == "number" and k ~= "es" then t[k] = v / es end
        end
    end
    units(out)
    return out
end

-- The clearance (UI units) the picked theme's plate band asks under the footer, 0 for every theme without one. Asked when a window
-- is laid out, never at file scope: the theme is only known from ADDON_LOADED on.
local function FootClear()
    return METRICS.FOOT_CLEAR[FS.Theme.materialsId or ""] or 0
end

-- The pixels per UI unit at `frame`; 1 when the client will not say.
local function PixelsPerUnit(frame)
    local helpers = FS.FrameHelpers
    if not (helpers and helpers.PixelsPerUnit) then return 1 end
    local ok, ppu = pcall(helpers.PixelsPerUnit, frame)
    if ok and type(ppu) == "number" and ppu > 0 and not IsSecretValue(ppu) then return ppu end
    return 1
end

local function RoundPx(units, es) return math.floor(units * es + 0.5) / es end

-- One frame's rect { left, right, top, bottom }, nil unless all four are plain numbers.
local function ReadRect(object)
    if type(object) ~= "table" then return nil end
    local function get(method)
        if type(object[method]) ~= "function" then return nil end
        local ok, value = pcall(object[method], object)
        if not ok or type(value) ~= "number" or IsSecretValue(value) then return nil end
        return value
    end
    local l, r, t, b = get("GetLeft"), get("GetRight"), get("GetTop"), get("GetBottom")
    if l and r and t and b then return { left = l, right = r, top = t, bottom = b } end
    return nil
end

-- The item grid's bounding rect, measured from the item buttons themselves (read only: a geometry read of a secure button
-- is allowed in combat, and nothing is ever anchored to one).
local function GridRect(container)
    local grid
    local ok = pcall(EachContainerItem, container, function(itemButton)
        local rect = ReadRect(itemButton)
        if not rect then return end
        if not grid then
            grid = { left = rect.left, right = rect.right, top = rect.top, bottom = rect.bottom }
        else
            grid.left, grid.right = math.min(grid.left, rect.left), math.max(grid.right, rect.right)
            grid.top, grid.bottom = math.max(grid.top, rect.top), math.min(grid.bottom, rect.bottom)
        end
    end)
    return ok and grid or nil
end

-- True when the frame is protected AND we are in combat: its anchors, and anything anchored to it, are off limits.
local function FrameLocked(frame)
    if not (InCombatLockdown and InCombatLockdown()) then return false end
    if type(frame.IsProtected) ~= "function" then return false end
    local ok, protected = pcall(frame.IsProtected, frame)
    return ok and protected and true or false
end

local function Snap(texture)
    if texture and texture.SetSnapToPixelGrid then
        pcall(texture.SetSnapToPixelGrid, texture, true)
        if texture.SetTexelSnappingBias then pcall(texture.SetTexelSnappingBias, texture, 0) end
    end
end

-- Glyphs: pixel cells { x, y, w, h [, colour] } on a grid of PHYSICAL pixels (like the close X of ButtonSkins), laid out
-- with an even bounding box so they centre exactly in an even-pixel slot.
local SORT_CELLS = {                 -- three stepped bars (long, medium, short) and a down arrow: 14 x 8
    { 0, 0, 8, 2, "bars" }, { 0, 3, 6, 2, "bars" }, { 0, 6, 4, 2, "bars" },
    { 11, 0, 1, 7, "arrow" },
    { 9, 5, 1, 1, "arrow" }, { 10, 6, 1, 1, "arrow" }, { 11, 7, 1, 1, "arrow" }, { 12, 6, 1, 1, "arrow" }, { 13, 5, 1, 1, "arrow" },
}
local SEARCH_CELLS = {               -- a lens and its handle: 10 x 10
    { 2, 0, 3, 1 }, { 2, 6, 3, 1 }, { 0, 2, 1, 3 }, { 6, 2, 1, 3 },
    { 1, 1, 1, 1 }, { 5, 1, 1, 1 }, { 1, 5, 1, 1 }, { 5, 5, 1, 1 },
    { 6, 6, 1, 1 }, { 7, 7, 1, 1 }, { 8, 8, 1, 1 }, { 9, 9, 1, 1 },
}
local X_FALLBACK = 6

local function CloseCells()
    local skins = FS.ButtonSkins
    local cells = {}
    local n = (skins and skins.X and skins.X.GLYPH) or X_FALLBACK
    local source = skins and skins.XCells and skins.XCells(n)
    if not source then
        source = {}
        for k = 0, n - 1 do source[#source + 1] = { k, k }; source[#source + 1] = { n - 1 - k, k } end
    end
    for _, c in ipairs(source) do cells[#cells + 1] = { c[1], c[2], 1, 1 } end
    return cells
end

-- Where each glyph's cells go, per plate. Plate state (hover, pressed, focus) is kept here, never on a Blizzard frame.
local windows = setmetatable({}, { __mode = "k" })   -- container -> its window pieces
local controlHooked = setmetatable({}, { __mode = "k" }) -- Blizzard control -> our state hooks are in
local controlsHeld = setmetatable({}, { __mode = "k" })  -- Blizzard control -> its art is held
local searchStyled = setmetatable({}, { __mode = "k" })  -- search box -> its fonts are set
local layoutPending = false                             -- a protected window was not laid out in combat

local windowWarned = false
local function WarnWindow(why)
    if windowWarned then return end
    windowWarned = true
    FS.LogDegradeOnce("bags_window", "Bags.lua: bag window not drawn, " .. why)
end

local function Mix(a, b, t)
    return { a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t }
end

local WHITE = { 1, 1, 1 }
local PLATE_STATES = {   -- glyph lift toward white, halo alpha
    normal  = { lift = 0,    halo = 0.12 },
    hover   = { lift = 0.12, halo = 0.45 },
    pressed = { lift = 0.40, halo = 0.30 },
}

-- One plate: our own frame with the cut ring (Theme.SkinButton at the plate's chamfer) and, for the search field, an ink
-- face. `colour` is the ring colour, `ringAlpha` its normal alpha.
local function NewPlate(chrome, colour, chamfer, ringAlpha, ink)
    local Theme = FS.Theme
    local plate = CreateFrame("Frame", nil, chrome)
    plate:SetFrameLevel(chrome:GetFrameLevel())
    local skin = Theme.SkinButton(plate, { borderColor = colour, chamfer = chamfer, cut = true, glowAlpha = PLATE_STATES.normal.halo })
    if not (skin and skin.border and skin.border.ring) then error("Theme.SkinButton gave no ring") end
    local face
    if ink then
        face = type(Theme.AddCutSliceFill) == "function" and Theme.AddCutSliceFill(plate, ink, chamfer) or nil
        if not face then
            face = plate:CreateTexture(nil, "BACKGROUND")
            face:SetAllPoints(plate)
            face:SetColorTexture(ink[1], ink[2], ink[3], ink[4] or 1)
        end
    end
    return { frame = plate, skin = skin, face = face, colour = colour, ringAlpha = ringAlpha, glyph = {}, state = {} }
end

local function PaintPlate(piece)
    local state = PLATE_STATES.pressed
    if not piece.state.pressed then state = (piece.state.hover and PLATE_STATES.hover) or PLATE_STATES.normal end
    local c = piece.colour
    local ring = piece.skin.border.ring
    local alpha = piece.ringAlpha
    if piece.focusRing and (piece.state.focus or piece.state.hover) then
        alpha = piece.state.focus and 1 or 0.8
        c = piece.focusColour or c   -- the iron themes take the rune glow here
    end
    ring:SetVertexColor(c[1], c[2], c[3], alpha)
    if piece.skin.glow then
        -- Shades' thinner glow (Theme.GlowScaled), as SkinButton's own glowAlpha already takes it
        local scaled = FS.Theme.GlowScaled
        piece.skin.glow:SetVertexColor(c[1], c[2], c[3], scaled and scaled(state.halo) or state.halo)
    end
    for _, t in ipairs(piece.glyph) do
        local base = t.base
        local g = Mix(base, WHITE, state.lift)
        t.texture:SetColorTexture(g[1], g[2], g[3], 1)
    end
end

-- Lays a glyph's cells in a slot of slotW x slotH physical pixels, its bounding box centred.
local function SeatGlyph(piece, host, cells, colours, slotW, slotH, es)
    local seatKey = slotW .. ":" .. slotH .. ":" .. es
    if piece.seatKey == seatKey then return end
    piece.seatKey = seatKey
    local minX, minY, maxX, maxY = math.huge, math.huge, -math.huge, -math.huge
    for _, c in ipairs(cells) do
        minX, minY = math.min(minX, c[1]), math.min(minY, c[2])
        maxX, maxY = math.max(maxX, c[1] + c[3]), math.max(maxY, c[2] + c[4])
    end
    local ox = math.floor((slotW - (maxX - minX)) / 2) - minX
    local oy = math.floor((slotH - (maxY - minY)) / 2) - minY
    local px = 1 / es
    for i, c in ipairs(cells) do
        local entry = piece.glyph[i]
        if not entry then
            local t = host:CreateTexture(nil, "OVERLAY", nil, 3)
            Snap(t)
            entry = { texture = t }
            piece.glyph[i] = entry
        end
        entry.base = colours[c[5] or "main"] or colours.main
        local t = entry.texture
        t:ClearAllPoints()
        t:SetSize(c[3] * px, c[4] * px)
        t:SetPoint("TOPLEFT", host, "TOPLEFT", (ox + c[1]) * px, -(oy + c[2]) * px)
        t:Show()
    end
    for i = #cells + 1, #piece.glyph do piece.glyph[i].texture:Hide() end
end

-- Hover / press / focus follow Blizzard's own control (a post-hook per script; nothing replaced), once per control. The
-- search box and the sort button are SHARED by the backpack and the combined window, so the hook looks up the window that
-- owns the control (its parent) when it fires, and paints that window's plate under `key`.
local function FollowControl(control, key, scripts)
    if type(control) ~= "table" or controlHooked[control] or type(control.HookScript) ~= "function" then return end
    controlHooked[control] = true
    for script, apply in pairs(scripts) do
        pcall(control.HookScript, control, script, function(self)
            local okParent, parent = pcall(self.GetParent, self)
            local win = okParent and windows[parent] or nil
            local piece = win and win[key]
            if piece then apply(piece.state); PaintPlate(piece) end
        end)
    end
end

local function HoldControl(control)
    if type(control) ~= "table" or controlsHeld[control] then return end
    controlsHeld[control] = true
    HeldArt.HoldButton(control)
end

local function MoneyAmountText(amount)
    if type(amount) ~= "number" or IsSecretValue(amount) or amount < 0 then return nil end
    amount = math.floor(amount)
    local gold, silver, copper = math.floor(amount / 10000), math.floor(amount / 100) % 100, amount % 100
    local function piece(color, text)
        return string.format("|cff%02x%02x%02x%s|r", math.floor(color[1] * 255 + 0.5), math.floor(color[2] * 255 + 0.5),
            math.floor(color[3] * 255 + 0.5), text)
    end
    local parts = {}
    if gold > 0 then parts[#parts + 1] = piece(COIN_GOLD, gold .. "g") end
    if gold > 0 or silver > 0 then parts[#parts + 1] = piece(COIN_SILVER, silver .. "s") end
    parts[#parts + 1] = piece(COIN_COPPER, copper .. "c")
    return table.concat(parts, " ")
end

-- Slots in use over slots, from the item API (the icon art when the API cannot say).
local function SlotCount(frame)
    local used, total = 0, 0
    pcall(EachContainerItem, frame, function(itemButton)
        total = total + 1
        local empty = SlotIsEmpty(itemButton)
        if empty == nil then
            if IconHoldsItem(itemButton) then used = used + 1 end
        elseif not empty then
            used = used + 1
        end
    end)
    return used, total
end

local function FrameShown(object)
    if type(object) ~= "table" or type(object.IsShown) ~= "function" then return false end
    local ok, shown = pcall(object.IsShown, object)
    return ok and shown and true or false
end

local function RefreshFooter(frame)
    local win = windows[frame]
    if not (win and win.count) then return end
    local used, total = SlotCount(frame)
    win.count:SetText(used .. "/" .. total)
    if win.hasMoney then
        local ok, amount = pcall(GetMoney)
        local text = ok and MoneyAmountText(amount) or nil
        if text then win.money:SetText(text) end
    end
end

-- The window's pieces, made once per container. Returns the pieces, or nil (with one log) when the Theme cannot draw it.
local function BuildWindow(frame)
    local Theme = FS.Theme
    if type(Theme.StripBlizzardChrome) ~= "function" or type(Theme.SkinButton) ~= "function" or type(frame.CreateFontString) ~= "function"
        or type(CreateFrame) ~= "function" then
        WarnWindow("Theme.StripBlizzardChrome / SkinButton missing")
        return nil
    end
    local chrome
    local ok, err = pcall(function()
        Theme.StripBlizzardChrome(frame)
        chrome = CreateFrame("Frame", nil, frame)
        chrome:SetFrameLevel(frame:GetFrameLevel())
        chrome:Hide()
        SkinPanel(chrome, { strip = false })

        local win = { chrome = chrome, state = {} }
        local ink = Theme.COLOR_BAR_TRACK or { 0.039, 0.016, 0.086, 1 }
        local cyan, violet, pink = Theme.COLOR_POWER or { 0.133, 0.878, 1, 1 }, Theme.COLOR_BORDER or { 0.659, 0.333, 0.969, 1 },
            Theme.COLOR_HEALTH or { 1, 0.18, 0.592, 1 }
        local muted = Theme.COLOR_MUTED or { 0.616, 0.577, 0.769, 1 }
        -- The iron themes: every ring in the plate's line colour (violet is that token), the sort arrow, the X and the focus ring
        -- in the rune glow, the slot count in the plate's text colour; the neon pair (cyan, pink) is not theirs.
        local iron = Iron()
        local searchRing, arrow, closeRing, closeGlyph, countColour = cyan, cyan, pink, pink, cyan
        if iron then searchRing, arrow, closeRing, closeGlyph, countColour = violet, iron.glow, violet, iron.glow, iron.text end

        win.search = NewPlate(chrome, searchRing, METRICS.SEARCH_CHAMFER, 0.55, ink)
        win.search.focusRing = true
        win.search.focusColour = iron and iron.glow or nil
        win.sort = NewPlate(chrome, violet, METRICS.KEY_CHAMFER, 1)
        win.close = NewPlate(chrome, closeRing, METRICS.KEY_CHAMFER, 1)
        win.tokens = NewPlate(chrome, violet, METRICS.SEARCH_CHAMFER, 0.55, ink)
        win.searchPlate, win.sortPlate, win.closePlate = win.search.frame, win.sort.frame, win.close.frame
        win.tokensPlate = win.tokens.frame
        win.searchPlate:Hide(); win.sortPlate:Hide(); win.closePlate:Hide(); win.tokensPlate:Hide()
        win.searchCell = CreateFrame("Frame", nil, win.searchPlate)
        win.searchCell:SetFrameLevel(win.searchPlate:GetFrameLevel())
        win.searchCell:SetPoint("TOPLEFT", win.searchPlate, "TOPLEFT", 0, 0)

        win.colours = {
            search = { main = muted }, sort = { bars = violet, arrow = arrow, main = violet }, close = { main = closeGlyph },
        }

        win.rule = chrome:CreateTexture(nil, "ARTWORK")
        win.rule:SetColorTexture(violet[1], violet[2], violet[3], iron and 0.55 or 0.40)
        Snap(win.rule)
        win.rule:Hide()
        if type(Theme.ApplyMono) == "function" then
            win.count = chrome:CreateFontString(nil, "OVERLAY")
            Theme.ApplyMono(win.count, METRICS.FONT, countColour)
            win.money = chrome:CreateFontString(nil, "OVERLAY")
            Theme.ApplyMono(win.money, METRICS.FONT, { 1, 1, 1 })
            win.count:Hide(); win.money:Hide()
        end

        -- Blizzard's own pieces that stay: their art goes, their scripts are untouched.
        local closeButton = frame.CloseButton
        if type(closeButton) == "table" then HoldControl(closeButton) end
        local portrait = frame.PortraitButton
        if type(portrait) == "table" then HoldRegion(portrait.Highlight) end
        HoldControl(_G["BagItemSearchBox"])
        HoldControl(_G["BagItemAutoSortButton"])

        local pointer = {
            OnEnter = function(st) st.hover = true end,
            OnLeave = function(st) st.hover, st.pressed = false, false end,
            OnMouseDown = function(st) st.pressed = true end,
            OnMouseUp = function(st) st.pressed = false end,
        }
        FollowControl(closeButton, "close", pointer)
        FollowControl(_G["BagItemAutoSortButton"], "sort", pointer)
        FollowControl(_G["BagItemSearchBox"], "search", {
            OnEnter = pointer.OnEnter, OnLeave = function(st) st.hover = false end,
            OnEditFocusGained = function(st) st.focus = true end, OnEditFocusLost = function(st) st.focus = false end,
        })
        windows[frame] = win
        for _, piece in ipairs({ win.search, win.sort, win.close, win.tokens }) do PaintPlate(piece) end
    end)
    if not ok then
        if chrome then pcall(chrome.Hide, chrome) end
        windows[frame] = nil
        WarnWindow(tostring(err))
        return nil
    end
    return windows[frame]
end

local function ControlOwned(control, frame)
    if type(control) ~= "table" or type(control.GetParent) ~= "function" then return false end
    local ok, parent = pcall(control.GetParent, control)
    return ok and parent == frame and FrameShown(control)
end

-- Puts one Blizzard control on a rect of the chrome (x, y from the chrome's top left; Blizzard may have anchored it
-- anywhere since). The control is an unprotected frame; the anchor points at our own chrome.
local function SeatControl(control, chrome, rect)
    if type(control) ~= "table" or not rect then return end
    control:ClearAllPoints()
    control:SetPoint("TOPLEFT", chrome, "TOPLEFT", rect.x, -rect.y)
    control:SetSize(rect.w, rect.h)
end

-- A window that no longer owns the shared search box and sort button (Blizzard re-parented them to another bag window) hides
-- the plates it drew for them.
local function DropLostPlates(frame, win)
    if win.searchPlate:IsShown() and not ControlOwned(_G["BagItemSearchBox"], frame) then win.searchPlate:Hide() end
    if win.sortPlate:IsShown() and not ControlOwned(_G["BagItemAutoSortButton"], frame) then win.sortPlate:Hide() end
    if win.tokensPlate:IsShown() and not ControlOwned(_G["BackpackTokenFrame"], frame) then win.tokensPlate:Hide() end
end

local function SeatPlate(piece, chrome, rect, shown)
    local f = piece.frame
    if not (rect and shown) then f:Hide(); return end
    f:ClearAllPoints()
    f:SetPoint("TOPLEFT", chrome, "TOPLEFT", rect.x, -rect.y)
    f:SetSize(rect.w, rect.h)
    f:Show()
end

-- The watched-currency strip (BackpackTokenFrame, one frame Blizzard moves between the bag windows): its border art (Left,
-- Middle, Right of the Border frame) is held, the counts of its pooled token buttons get the footer's mono face, and the
-- strip itself is seated on the window's own row like the search box is (Blizzard re-anchors it from UpdateCurrencyFrames,
-- which the container hooks below answer). The click and tooltip of each token stay Blizzard's.
local tokenHooked = setmetatable({}, { __mode = "k" })  -- strip -> its Update post-hook and art hold are in
local countStyled = setmetatable({}, { __mode = "k" })  -- token button -> its count font is set

local function StyleTokens(tracker)
    local tokens = type(tracker) == "table" and tracker.Tokens
    if type(tokens) ~= "table" or type(FS.Theme.ApplyMono) ~= "function" then return end
    for _, button in pairs(tokens) do
        local count = type(button) == "table" and button.Count
        if type(count) == "table" and not countStyled[count] then
            countStyled[count] = true
            pcall(FS.Theme.ApplyMono, count, METRICS.FONT, WHITE)
        end
    end
end

local function SkinTokens(tracker)
    if tokenHooked[tracker] then return end
    tokenHooked[tracker] = true
    local border = tracker.Border
    if type(border) == "table" then
        for _, field in ipairs({ "Left", "Middle", "Right" }) do HoldRegion(border[field]) end
    end
    if type(hooksecurefunc) == "function" and type(tracker.Update) == "function" then
        pcall(hooksecurefunc, tracker, "Update", StyleTokens)
    end
end

local function SeatTokens(tracker, chrome, rect)
    if type(tracker) ~= "table" or not rect then return end
    SkinTokens(tracker)
    tracker:ClearAllPoints()
    tracker:SetPoint("TOPLEFT", chrome, "TOPLEFT", rect.x, -rect.y)
    tracker:SetSize(rect.w + rect.slack, rect.h)
    StyleTokens(tracker)
end

local function ApplyWindow(frame, win)
    local es = PixelsPerUnit(frame)
    local rect, grid = ReadRect(frame), GridRect(frame)
    if not (rect and grid) then return end

    local searchBox, sortButton = _G["BagItemSearchBox"], _G["BagItemAutoSortButton"]
    local hasSearch, hasSort = ControlOwned(searchBox, frame), ControlOwned(sortButton, frame)
    local tracker = _G["BackpackTokenFrame"]
    local hasTokens = ControlOwned(tracker, frame)
    local lay = ComputeLayout(grid.right - grid.left, grid.top - grid.bottom, es,
        { search = hasSearch, sort = hasSort, tokens = hasTokens, iron = Iron() ~= nil, foot = FootClear() })
    win.layout = lay
    local chrome = win.chrome

    -- the chrome: its top left corner so that the grid lands on the layout's grid rect
    local dx = RoundPx(grid.left - lay.grid.left - rect.left, es)
    local dy = RoundPx(grid.top + lay.grid.top - rect.top, es)
    chrome:ClearAllPoints()
    chrome:SetPoint("TOPLEFT", frame, "TOPLEFT", dx, dy)
    chrome:SetSize(lay.width, lay.height)
    chrome:Show()

    local keyPx = math.floor(lay.close.w * es + 0.5)
    SeatPlate(win.close, chrome, lay.close, true)
    SeatPlate(win.sort, chrome, lay.sort, hasSort)
    SeatPlate(win.search, chrome, lay.search, hasSearch and lay.search ~= nil)
    SeatPlate(win.tokens, chrome, lay.tokens, hasTokens)
    if hasTokens then SeatTokens(tracker, chrome, lay.tokens) end
    SeatControl(frame.CloseButton, chrome, lay.close)
    if hasSort then SeatControl(sortButton, chrome, lay.sort) end
    if hasSearch and lay.search then
        SeatControl(searchBox, chrome, lay.search)
        local cellUnits = lay.cell.w
        if type(searchBox.SetTextInsets) == "function" then pcall(searchBox.SetTextInsets, searchBox, cellUnits, 20, 0, 0) end
        local hint = searchBox.Instructions
        if type(hint) == "table" and type(hint.SetPoint) == "function" then
            hint:ClearAllPoints()
            hint:SetPoint("BOTTOMRIGHT", searchBox, "BOTTOMRIGHT", -20, 0)
            hint:SetPoint("TOPLEFT", searchBox, "TOPLEFT", cellUnits, 0)
            if FS.Theme.ApplyMono and not searchStyled[searchBox] then
                searchStyled[searchBox] = true
                pcall(FS.Theme.ApplyMono, hint, METRICS.FONT, FS.Theme.COLOR_MUTED or { 0.616, 0.577, 0.769 })
                pcall(FS.Theme.ApplyMono, searchBox, METRICS.FONT, { 1, 1, 1 })
            end
        end
        win.searchCell:SetSize(lay.cell.w, lay.cell.h)
        SeatGlyph(win.search, win.searchCell, SEARCH_CELLS, win.colours.search, math.floor(lay.cell.w * es + 0.5), keyPx, es)
    end
    SeatGlyph(win.sort, win.sortPlate, SORT_CELLS, win.colours.sort, keyPx, keyPx, es)
    SeatGlyph(win.close, win.closePlate, CloseCells(), win.colours.close, keyPx, keyPx, es)
    for _, piece in ipairs({ win.search, win.sort, win.close }) do PaintPlate(piece) end

    -- the footer: rule, count at the grid's left edge, money at its right edge
    win.hasMoney = FrameShown(frame.MoneyFrame)
    win.rule:ClearAllPoints()
    win.rule:SetPoint("TOPLEFT", chrome, "TOPLEFT", lay.rule.x, -lay.rule.y)
    win.rule:SetSize(lay.rule.w, lay.rule.h)
    win.rule:Show()
    if win.count then
        win.count:ClearAllPoints()
        win.count:SetPoint("LEFT", chrome, "TOPLEFT", lay.count.x, -lay.count.cy)
        win.count:Show()
        win.money:ClearAllPoints()
        win.money:SetPoint("RIGHT", chrome, "TOPLEFT", lay.money.right, -lay.money.cy)
        win.money:SetShown(win.hasMoney)
        if win.hasMoney and type(frame.MoneyFrame.SetAlpha) == "function" then frame.MoneyFrame:SetAlpha(0) end
        RefreshFooter(frame)
    end

    for other, otherWin in pairs(windows) do
        if other ~= frame then DropLostPlates(other, otherWin) end
    end

    -- the container's own mouse rect shrinks to the visible window (the band above it is empty)
    if type(frame.SetHitRectInsets) == "function" then
        local l = math.max(0, dx)
        local t = math.max(0, -dy)
        local r = math.max(0, rect.right - (rect.left + dx + lay.width))
        local b = math.max(0, (rect.top + dy - lay.height) - rect.bottom)
        pcall(frame.SetHitRectInsets, frame, l, r, t, b)
    end
end

RefreshWindow = function(frame)
    local win = windows[frame]
    if not win then return end
    if FrameLocked(frame) then layoutPending = true; return end
    local ok, err = pcall(ApplyWindow, frame, win)
    if not ok then WarnWindow("layout failed: " .. tostring(err)) end
end

-- ContainerFrame_GenerateFrame runs the container's Update (our UpdateItems hook) BEFORE UpdateContainerFrameAnchors seats
-- the frame, so on a bag's first open the frame has no rect yet and ApplyWindow draws nothing. The backpack and the combined
-- window get a second pass from UpdateCurrencyFrames; a bag that opens alone (the reagent bag) has no such call and kept
-- its items on no window. So every shown window is laid out again once Blizzard has placed the frames.
local function RefreshShownWindows()
    for frame in pairs(windows) do
        if FrameShown(frame) then RefreshWindow(frame) end
    end
end
if type(hooksecurefunc) == "function" and type(_G["UpdateContainerFrameAnchors"]) == "function" then
    hooksecurefunc("UpdateContainerFrameAnchors", RefreshShownWindows)
end

-- Where the bags open: three places, each a handle in the layout editor. `bags` is the bags themselves (bags.windowX / windowY),
-- `reagent` the reagent bag (bags.reagentX / reagentY) and `keyring` (bags.keyringX / keyringY). A place is the window's bottom right
-- from the screen's bottom right in UI units; nil is the usual one: the client's corner for the bags, docked beside them for the
-- other two (further down). Blizzard hangs every bag window on the one before it, so of the bags only the first is seated, again
-- after each of its own passes, and a window that has its own place is taken out of that chain first. Seated through WindowMove's
-- snippet: a SetPoint of ours is the fallback in combat. The window list is read from the frames: asking
-- ContainerFrameSettingsManager for it would rebuild it under our taint.
do
    local Index = type(Enum) == "table" and type(Enum.BagIndex) == "table" and Enum.BagIndex or {}
    local Seat = {
        REAGENT = type(Index.ReagentBag) == "number" and Index.ReagentBag or 5,
        KEYRING = type(KEYRING_CONTAINER) == "number" and KEYRING_CONTAINER or type(Index.Keyring) == "number" and Index.Keyring or -2,
    }
    FS.BagSeat = Seat
    local Try = FS.ControlKit and FS.ControlKit.Try or function(fn, ...)
        if type(fn) ~= "function" then return nil end
        local ok, a, b, c, d, e = pcall(fn, ...)
        if ok then return a, b, c, d, e end
    end
    local GAP = 4        -- between two docked windows' handles, the dock's own gap

    local function Units(frame) return frame:GetEffectiveScale() / UIParent:GetEffectiveScale() end
    local function Container(i) return _G[i == 0 and "ContainerFrameCombinedBags" or "ContainerFrame" .. i] end
    local function IdOf(frame) return frame ~= Container(0) and Try(frame.GetID, frame) or nil end
    local function RelOf(frame) return (select(2, Try(frame.GetPoint, frame, 1))) end
    local function Special(frame)
        local id = IdOf(frame)
        return id == Seat.REAGENT and Seat.reagent or id == Seat.KEYRING and Seat.keyring or nil
    end
    local function StockWindow(id)
        for i = 1, MAX_CONTAINERS do
            local f = Container(i)
            if f and FrameShown(f) and IdOf(f) == id then return f end
        end
    end

    -- the shown bag window that hangs on the screen and not on another one; with `any`, a reagent bag or keyring that has no place
    -- of its own counts where no other window heads the chain
    local function First(any)
        local spare
        for i = 0, MAX_CONTAINERS do
            local f = Container(i)
            if f and FrameShown(f) then
                local rel = RelOf(f)
                if rel and (rel == UIParent or rel == f:GetParent()) then
                    local special = Special(f)
                    if not special then return f end
                    if not special.Saved() then spare = spare or f end
                end
            end
        end
        return any and spare or nil
    end

    -- one window's drawn plate (else the frame) in UI units
    local function Plate(frame)
        local win = windows[frame]
        local object = win and win.chrome and FrameShown(win.chrome) and win.chrome or frame
        local r = ReadRect(object)
        if not r then return nil end
        local k = Units(object)
        return { left = r.left * k, right = r.right * k, top = r.top * k, bottom = r.bottom * k }
    end

    -- the box round the windows that move with `frame`, in UI units: itself, and for the bags every window but the ones that have
    -- a place of their own
    local function Reach(frame, alone)
        local box
        local function add(f)
            local r = ReadRect(f)
            if not r then return end
            local k = Units(f)
            box = box or { left = math.huge, right = -math.huge, top = -math.huge, bottom = math.huge }
            box.left, box.right = math.min(box.left, r.left * k), math.max(box.right, r.right * k)
            box.top, box.bottom = math.max(box.top, r.top * k), math.min(box.bottom, r.bottom * k)
        end
        add(frame)
        for i = 0, alone and -1 or MAX_CONTAINERS do
            local f = Container(i)
            local special = f and Special(f)
            if f and FrameShown(f) and not (special and special.Saved()) then add(f) end
        end
        return box
    end

    local function Corner(frame)
        local r = ReadRect(frame)
        if not r then return nil end
        local k = Units(frame)
        return r.right * k - UIParent:GetWidth(), r.bottom * k
    end

    local function Put(frame, x, y)
        local k, es = Units(frame), PixelsPerUnit(frame)
        x, y = RoundPx(x / k, es), RoundPx(y / k, es)
        local WM = FS.WindowMove
        if WM and WM.Anchor and WM.Anchor(frame:GetName(), frame, "BOTTOMRIGHT", "BOTTOMRIGHT", x, y) then return end
        if FrameLocked(frame) then return end
        pcall(function()
            frame:ClearAllPoints()
            frame:SetPoint("BOTTOMRIGHT", UIParent, "BOTTOMRIGHT", x, y)
        end)
    end

    -- the client's own corner
    local function PutHome(frame)
        local ok, bars = pcall(function() return EditModeUtil:GetRightActionBarWidth() end)
        Put(frame, -(10 + (ok and type(bars) == "number" and bars or 0)), type(CONTAINER_OFFSET_Y) == "number" and CONTAINER_OFFSET_Y or 85)
    end

    -- what hangs on `frame` hangs on what `frame` hung on
    local function Unchain(frame)
        for i = 0, MAX_CONTAINERS do
            local f = Container(i)
            if f and f ~= frame and FrameShown(f) and RelOf(f) == frame and not FrameLocked(f) then
                pcall(function()
                    local point, rel, relPoint, x, y = frame:GetPoint(1)
                    f:ClearAllPoints()
                    f:SetPoint(point, rel, relPoint, x, y)
                end)
            end
        end
    end

    local function AfterMove()
        Seat.Refresh()
        if Seat.Redock then Seat.Redock() end
        RefreshShownWindows()
        -- the windows docked to the one that moved went with it, and so do their handles
        if FS.LayoutEdit and FS.LayoutEdit.RefreshHandles then FS.LayoutEdit.RefreshHandles() end
    end

    -- The drawn plate hangs past the client's own frame, and a place is the frame's corner: how far past (right and bottom), and the
    -- plate's size, are kept from the last time the window was open (ForeverSTUwaveDB.bagPlates), so that the handle of a shut
    -- window stands where its plate will. The numbers here are for a window that was never open.
    local HANG = { ["bags.windowX"] = { -3, -20 }, ["bags.keyringX"] = { -1, -35 } }
    local function Learn(key, frame)
        local win = windows[frame]
        if not (HANG[key] and win and win.chrome and FrameShown(win.chrome) and type(ForeverSTUwaveDB) == "table") then return end
        local plate, x, y = Plate(frame), Corner(frame)
        if not (plate and x) then return end
        local all = ForeverSTUwaveDB.bagPlates
        if type(all) ~= "table" then all = {} ForeverSTUwaveDB.bagPlates = all end
        local kept = all[key]
        if type(kept) ~= "table" then kept = {} all[key] = kept end
        kept[1], kept[2] = plate.right - UIParent:GetWidth() - x, plate.bottom - y
        kept[3], kept[4] = plate.right - plate.left, plate.top - plate.bottom
    end
    -- right, bottom, and the width and height where they are known
    local function Hang(key)
        local all = type(ForeverSTUwaveDB) == "table" and ForeverSTUwaveDB.bagPlates
        local kept = type(all) == "table" and all[key]
        if type(kept) == "table" and type(kept[1]) == "number" and type(kept[2]) == "number" then return unpack(kept, 1, 4) end
        local guess = HANG[key]
        if guess then return guess[1], guess[2] end
        return 0, 0
    end

    -- P: the place's provider for the layout editor. `find(any)` is its shown window, `shut()` its box (left, top, width, height)
    -- while there is none
    local function Place(P, keyX, keyY, find, shut, alone)
        function P.Saved()
            local x, y = FS.Config and FS.Config.Get(keyX), FS.Config and FS.Config.Get(keyY)
            if type(x) == "number" and type(y) == "number" then return x, y end
        end
        -- True when the window has a place of its own (and is seated there, if it is open)
        function P.Place()
            local x, y = P.Saved()
            if not x then return false end
            local frame = find(true)
            if not frame then return true end
            if alone then Unchain(frame) end
            Put(frame, x, y)
            -- a stack of bags taller than the room above it, or a window past an edge, is pushed back on the screen
            local box = Reach(frame, alone)
            if not box then return true end
            local w, h = UIParent:GetWidth(), UIParent:GetHeight()
            local dx = math.max(math.min(0, w - box.right), -box.left)
            local dy = math.max(math.min(0, h - box.top), -box.bottom)
            if math.abs(dx) > 0.5 or math.abs(dy) > 0.5 then Put(frame, x + dx, y + dy) end
            return true
        end
        function P.Rect()
            local frame = find()
            local r = frame and Plate(frame)
            if r then Learn(keyX, frame) end
            if r then return r.left, r.top, r.right - r.left, r.top - r.bottom end
            return shut()
        end
        function P.Learn()
            local frame = find()
            if frame then Learn(keyX, frame) end
        end
        function P.Offsets()
            local left, top, w = P.Rect()
            return left + w - UIParent:GetWidth(), top - UIParent:GetHeight()
        end
        function P.Move(x, y)
            local oldX, oldY = P.Offsets()
            local frame = find()
            local cx, cy
            if frame then cx, cy = Corner(frame) end
            if not cx then
                local _, top, _, h = P.Rect()
                local right, bottom = Hang(keyX)
                cx, cy = oldX - right, top - h - bottom
            end
            FS.Config.Set(keyX, cx + x - oldX)
            FS.Config.Set(keyY, cy + y - oldY)
            AfterMove()
            return true
        end
        -- the usual place at once for an open window, and from the next open for a shut one
        function P.Reset()
            FS.Config.Set(keyX, nil)
            FS.Config.Set(keyY, nil)
            local frame = find()
            if frame then PutHome(frame) end      -- a docked window is taken from there to its dock by AfterMove
            AfterMove()
            return true
        end
        return P
    end

    local function SizeOf(frame, w, h)      -- a window's last size in UI units, or a guess before its first open
        local ok, fw, fh = pcall(function() return frame:GetWidth() * Units(frame), frame:GetHeight() * Units(frame) end)
        if ok and fw > 50 and fh > 50 then return fw, fh end
        return w, h
    end

    Place(Seat, "bags.windowX", "bags.windowY", First, function()
        local right, bottom, w, h = Hang("bags.windowX")
        if not (w and h) then w, h = SizeOf(Container(0), 400, 420) end
        local x, y = Seat.Saved()
        if not x then x, y = -10, 85 end                  -- about where the client opens them
        x, y = x + right, y + bottom
        return UIParent:GetWidth() + x - w, y + h, w, h
    end)
    function Seat.Ready() return true end

    -- a window that docks left of `beside()`
    local function Docked(P, keyX, keyY, find, last, beside)
        return Place(P, keyX, keyY, find, function()
            local right, bottom, w, h = Hang(keyX)
            if not (w and h) then w, h = SizeOf(last(), 190, 170) end
            local x, y = P.Saved()
            if x then x, y = x + right, y + bottom end
            if x then return UIParent:GetWidth() + x - w, y + h, w, h end
            local left, top, _, bh = beside().Rect()
            return left - GAP - w, top - bh + h, w, h
        end, true)
    end

    local function OwnReagent()      -- our own reagent window (FS.SpecialBag), open or not
        local rec = FS.SpecialBag and FS.SpecialBag.Of(Seat.REAGENT)
        return rec and rec.frame
    end
    Seat.reagent = Docked({}, "bags.reagentX", "bags.reagentY", function()
        local rec = FS.SpecialBag and FS.SpecialBag.Of(Seat.REAGENT)
        return StockWindow(Seat.REAGENT) or (rec and rec.open and rec.frame) or nil
    end, OwnReagent, function() return Seat end)
    function Seat.reagent.Ready()
        local slots = Try(C_Container and C_Container.GetContainerNumSlots, Seat.REAGENT)
        return type(slots) == "number" and slots > 0
    end

    Seat.keyring = Docked({}, "bags.keyringX", "bags.keyringY", function() return StockWindow(Seat.KEYRING) end, function() end,
        function() return Seat.reagent.Ready() and not Seat.reagent.Saved() and Seat.reagent or Seat end)
    function Seat.keyring.Ready() return Try(C_ActionBar and C_ActionBar.ShouldShowKeyring) == true end

    -- after a pass of the client's: the two with places of their own leave the chain before the bags are seated
    local learning
    local function LearnAll()
        learning = nil
        Seat.Learn()
        Seat.keyring.Learn()
    end
    function Seat.Refresh()
        local reagent, keyring = Seat.reagent.Place(), Seat.keyring.Place()
        local bags = Seat.Place()
        if reagent or keyring or bags then RefreshShownWindows() end
        -- a window just opened has no plate yet
        if not learning and type(C_Timer) == "table" and type(C_Timer.After) == "function" then
            learning = true
            C_Timer.After(0, LearnAll)
        end
    end
    function Seat.Start()
        if type(hooksecurefunc) == "function" and type(_G["UpdateContainerFrameAnchors"]) == "function" then
            hooksecurefunc("UpdateContainerFrameAnchors", Seat.Refresh)
        end
        if FS.Config and FS.Config.OnProfileChange then FS.Config.OnProfileChange(AfterMove) end
        local LE = FS.LayoutEdit
        if LE and LE.RegisterPiece then
            LE.RegisterPiece({ id = "bagwindow", label = "Bags", provider = Seat, page = "bags", tab = "g" })
            LE.RegisterPiece({ id = "bagreagent", label = "Reagent bag", provider = Seat.reagent, page = "bags", tab = "g" })
            LE.RegisterPiece({ id = "bagkeyring", label = "Keyring", provider = Seat.keyring, page = "bags", tab = "g" })
        end
    end
end

FS.BagsWindow = {
    Of = function(frame) return windows[frame] end,
    Layout = ComputeLayout,
    METRICS = METRICS,
}

local windowEvents = CreateFrame("Frame")
for _, event in ipairs({ "PLAYER_MONEY", "PLAYER_REGEN_ENABLED" }) do pcall(windowEvents.RegisterEvent, windowEvents, event) end
windowEvents:SetScript("OnEvent", function(_, event)
    if event == "PLAYER_REGEN_ENABLED" then
        if not layoutPending then return end
        layoutPending = false
    end
    for frame in pairs(windows) do
        if event == "PLAYER_MONEY" then pcall(RefreshFooter, frame) else RefreshWindow(frame) end
    end
end)

-------------------------------------------------------------------------------
-- Panel skin (idempotent via frame.fsBagSkin)
-------------------------------------------------------------------------------

-- `windowed`: a bag window (ContainerFrame1..13, the combined bags) wears the window above; the bank keeps the panel skin
-- (and so does a bag window the Theme cannot draw).
local function SkinBagFrame(frame, windowed)
    if not frame or frame.fsBagSkin then return end

    if not (windowed == true and BuildWindow(frame)) then SkinPanel(frame) end
    if not StyleBagMoney(frame) then FS.PanelSkins.TryStyleMoney(frame) end

    frame.fsBagSkin = true
end

-- OnShow of a bag window: the skin once, the layout every time (the frame may have been resized or moved since).
local function ShowBagWindow(frame)
    SkinBagFrame(frame, true)
    RefreshWindow(frame)
end

-------------------------------------------------------------------------------
-- Individual containers (ContainerFrame1..ContainerFrame13)
-------------------------------------------------------------------------------

-- Containers are re-shown/re-laid-out constantly (bag toggles, slot count
-- changes); OnShow re-applies the skin, but SkinBagFrame's fsBagSkin guard
-- means every call after the first is a cheap no-op rather than a rebuild.
local function HookContainerShow(frame, onShow)
    if not frame or frame.fsBagShowHooked then return end
    frame:HookScript("OnShow", onShow or SkinBagFrame)
    frame.fsBagShowHooked = true
end

-- A window that closes while a bag is hovered drops its highlights (it is hidden, so
-- ContainerShown reads false); the hover state itself stays, so reopening it while the
-- mouse is still on the bag button lights the slots again. OnShow covers a window whose
-- UpdateItems ran while it was still hidden (the refresh then saw "closed"). HookScript,
-- nothing replaced.
local function HookContainerHide(frame)
    if not frame or frame.fsBagHideHooked then return end
    frame:HookScript("OnHide", SyncContainerHighlight)
    frame:HookScript("OnShow", SyncContainerHighlight)
    frame.fsBagHideHooked = true
end

-- Item-slot skinning is wired per container (not just ContainerFrame1): each
-- one gets its own immediate SkinContainerItems pass (covers a container
-- that's already open/populated when this file's Init runs) plus a
-- hooksecurefunc on its own `UpdateItems` (ContainerFrameMixin, confirmed via
-- ContainerFrame.lua -- called from `Update()` and `AddItemsForRefresh`'s
-- continuation, i.e. every real repopulation) so newly shown/rebuilt slots
-- get skinned too.
local function ApplyContainers()
    for i = 1, MAX_CONTAINERS do
        local frame = _G["ContainerFrame" .. i]
        if frame then
            SkinBagFrame(frame, true)
            HookContainerShow(frame, ShowBagWindow)
            HookContainerHide(frame)
            SkinContainerItems(frame)
            HookItemRefresh(frame, "UpdateItems", SkinContainerItems)
            HookItemRefresh(frame, "UpdateCurrencyFrames", RefreshWindow)
        end
    end
end

-------------------------------------------------------------------------------
-- Combined bags (modern retail feature; player can toggle combined/individual)
-------------------------------------------------------------------------------

local function ApplyCombinedBags()
    local frame = ContainerFrameCombinedBags
    if not frame then return end

    SkinBagFrame(frame, true)
    HookContainerShow(frame, ShowBagWindow)
    HookContainerHide(frame)
    SkinContainerItems(frame)
    HookItemRefresh(frame, "UpdateItems", SkinContainerItems)
    HookItemRefresh(frame, "UpdateCurrencyFrames", RefreshWindow)
end

-------------------------------------------------------------------------------
-- Bank
-------------------------------------------------------------------------------

-- BankFrame is the outer window (panel skin only, as before). BankPanel
-- (confirmed as its own top-level global in the 16001 dump, and reachable as
-- BankFrame.BankPanel via its parentKey, per Blizzard_UIPanels_Game/BankFrame.xml)
-- is the actual item-grid frame with the pooled item buttons -- a real bank
-- structure was confirmed from the dump plus retail source, so item slots are
-- skinned here rather than skipped. `GenerateItemSlotsForSelectedTab`
-- (rebuilds the pool -- covers first tab open, since BankPanelMixin:Clean
-- only calls this OR RefreshAllItemsForSelectedTab depending on whether slots
-- already exist, never both) and `RefreshAllItemsForSelectedTab` (re-applies
-- data to already-acquired buttons, e.g. a plain tab refresh) are both
-- hooked, since together they cover every path that can leave a button
-- unskinned.
local function ApplyBank()
    local frame = BankFrame
    if frame then
        SkinBagFrame(frame)
        HookContainerShow(frame)
    end

    local panel = _G["BankPanel"]
    if panel then
        StyleBagMoney(panel)
        SkinBankItems(panel)
        HookItemRefresh(panel, "GenerateItemSlotsForSelectedTab", SkinBankItems)
        HookItemRefresh(panel, "RefreshAllItemsForSelectedTab", SkinBankItems)
    end
end

-------------------------------------------------------------------------------
-- Gamepad bag bar (covers the Clean Up button when no controller is connected)
-------------------------------------------------------------------------------

-- GamepadBagBar is a plain (unprotected) frame parented to the combined bags. A
-- client with the GamePadEnable CVar on and no controller still shows it, on top
-- of BagItemAutoSortButton. Read through _G (not in .luacheckrc's globals) and
-- feature-detected: neither it nor C_GamePad exists on every build.
local gamepadHiddenByUs = false -- we hid it; cleared when a controller appears (Blizzard shows it then)

-- "No controller" is C_GamePad missing, gamepads disabled, or no device IDs. An
-- API that is there but errors is not proof either way, so any error counts as a
-- controller (Blizzard stays in charge).
local function HasController()
    local api = _G["C_GamePad"]
    if type(api) ~= "table" then return false end
    if type(api.IsEnabled) == "function" then
        local ok, enabled = pcall(api.IsEnabled)
        if not ok then return true end
        if not enabled then return false end
    end
    if type(api.GetAllDeviceIDs) == "function" then
        local ok, ids = pcall(api.GetAllDeviceIDs)
        if not ok then return true end
        if type(ids) == "table" and #ids == 0 then return false end
    end
    return true
end

local SyncGamepadBagBar

-- Post-hooks only, installed once per bar object: Blizzard's own Show/SetShown/
-- OnShow run untouched, then we re-hide if there is still no controller.
local function HookGamepadBagBar(bar)
    if bar.fsGamepadHooked then return end
    bar.fsGamepadHooked = true
    if type(hooksecurefunc) == "function" then
        if type(bar.Show) == "function" then pcall(hooksecurefunc, bar, "Show", SyncGamepadBagBar) end
        if type(bar.SetShown) == "function" then pcall(hooksecurefunc, bar, "SetShown", SyncGamepadBagBar) end
    end
    if type(bar.HookScript) == "function" then pcall(bar.HookScript, bar, "OnShow", SyncGamepadBagBar) end
end

SyncGamepadBagBar = function()
    local bar = _G["GamepadBagBar"]
    if type(bar) ~= "table" or type(bar.Hide) ~= "function" or type(bar.Show) ~= "function" then return end
    HookGamepadBagBar(bar)

    if not HasController() then
        local shown = true
        if type(bar.IsShown) == "function" then
            local ok, value = pcall(bar.IsShown, bar)
            shown = not ok or value
        end
        if shown then
            gamepadHiddenByUs = true
            pcall(bar.Hide, bar)
        end
    else
        gamepadHiddenByUs = false
    end
end

-- RegisterEvent throws on a name the client does not know, so each is its own pcall. Made with the build below, so with the
-- Bags switch off nothing watches the gamepad and the game's own bag bar is never hidden.
local function WatchGamepad()
    local gamepadEvents = CreateFrame("Frame")
    for _, event in ipairs({ "GAME_PAD_CONNECTED", "GAME_PAD_DISCONNECTED", "GAME_PAD_ACTIVE_CHANGED", "PLAYER_ENTERING_WORLD" }) do
        pcall(gamepadEvents.RegisterEvent, gamepadEvents, event)
    end
    gamepadEvents:SetScript("OnEvent", SyncGamepadBagBar)
end

-------------------------------------------------------------------------------
-- One bag alone: the single-bag window (FS.SpecialBag)
-------------------------------------------------------------------------------

-- The bag bar (BagBar.lua) gives a quiver, an ammo pouch or a soul bag a right click that opens THAT bag alone, and this is
-- the window it opens. With combined bags on, the stock click on bag 1 to 4 opens the one combined window and a special
-- bag has no stock window of its own to open, and the stock opener (ToggleBag, OpenBag, the container frame generator) is
-- the call that taints the container state, so a window of the game's own is out. This one is ours: a plain frame with a
-- SECURE item button per slot, built from the bag's own API (C_Container.GetContainerNumSlots, GetContainerItemInfo).
--
-- Item use is the secure path, not a script of ours: each button is a SecureActionButtonTemplate whose `type2` is "macro"
-- and `macrotext2` is "/use <bag> <slot>", so a right click runs the game's own /use inside the secure environment (which
-- ends in UseContainerItem), the way a stock slot's click does, in and out of combat. The "item" action type would do the
-- same, but it asks IsEquippableItem about the slot's link first, and an empty slot has none (the argument is not nilable);
-- /use goes straight to the bag and slot. The modified right clicks are the secure no-op (the empty string) and the left
-- button has no secure action, so what is left is a PostClick hook (insecure, after the secure step): the left click picks
-- up or drops through C_Container.PickupContainerItem, a modified click hands the link to HandleModifiedItemClick (chat
-- link, dress up). Nothing here calls a stock bag opener or UseContainerItem, and nothing clicks a stock button (a source
-- scan in tools/bags-harness.py pins both).
--
-- Not done, on purpose: no stack split (the stock split frame needs the stock item button), no new-item glow, no search,
-- sort or money (a one bag window has none), and no UISpecialFrames entry (Esc would Hide a protected frame in combat).
--
-- Combat: a window holding secure buttons is protected, and so is every frame anchored to it. Out of combat, the build, the
-- Show/Hide, the anchors, the sizes and the attributes happen; in combat a toggle is remembered and carried out at
-- PLAYER_REGEN_ENABLED, while an already open window still repaints (icon, count, lock, cooldown are regions) and the secure
-- right click still uses the item. Closing happens when the bag size changes or the bag leaves (checked on every bag event),
-- on the close key and on the game's own close all bags event.
--
-- Nothing is built until the Bags switch is on (StartSolo, from Start) and nothing until the first open; the table is
-- defined either way and answers "closed".
local StartSolo   -- assigned below, called by Start with the rest of the build

do
    local COLUMNS, CELL, GAP = 4, 37, 5          -- the stock individual bag window: 4 columns, 37 px slots, a 42 px pitch
    local LIFT, STACK_GAP = 8, 6                 -- window above its bag bar slot; a second window above the first
    local TITLES = { quiver = "Quiver", ammo = "Ammo pouch", shard = "Soul bag", reagent = "Reagents" }
    local DOCK_GAP = 4                           -- a docked window's right edge to the combined window's plate
    local NOOP_MODIFIERS = { "shift-", "ctrl-", "alt-", "alt-ctrl-", "alt-shift-", "ctrl-shift-", "alt-ctrl-shift-" }
    local EVENTS = { "BAG_UPDATE_DELAYED", "BAG_CONTAINER_UPDATE", "BAG_UPDATE_COOLDOWN", "ITEM_LOCK_CHANGED", "PLAYER_REGEN_ENABLED" }

    local windows = {}    -- bagID -> record { frame, buttons, n, kind, anchor, open, ... }, kept once built
    local order = {}      -- bag ids of the open windows, the lowest on screen first
    local pending = {}    -- bagID -> { open, kind, anchor }: a toggle made in combat, carried out at regen
    local built = false   -- the Bags switch is on and StartSolo ran

    local function Plain(value)
        if value == nil or IsSecretValue(value) then return nil end
        return value
    end

    local function InCombat() return InCombatLockdown and InCombatLockdown() and true or false end

    local function IsOpen(bagID)
        local rec = built and windows[bagID]
        return rec and rec.open == true or false
    end

    -- The bag's slot count, nil unless the client says a plain number (a bag that is gone answers 0).
    local function SlotCount(bagID)
        if type(C_Container) ~= "table" or type(C_Container.GetContainerNumSlots) ~= "function" then return nil end
        local ok, n = pcall(C_Container.GetContainerNumSlots, bagID)
        n = ok and Plain(n) or nil
        if type(n) ~= "number" or n < 1 or n > 64 then return nil end
        return n
    end

    local function BagTitle(bagID, kind)
        if type(C_Container) == "table" and type(C_Container.GetBagName) == "function" then
            local ok, name = pcall(C_Container.GetBagName, bagID)
            name = ok and Plain(name) or nil
            if type(name) == "string" and name ~= "" then return name end
        end
        return TITLES[kind] or "Bag"
    end

    local function ItemInfo(bagID, slot)
        if type(C_Container) ~= "table" or type(C_Container.GetContainerItemInfo) ~= "function" then return nil end
        local ok, info = pcall(C_Container.GetContainerItemInfo, bagID, slot)
        if not ok or type(Plain(info)) ~= "table" then return nil end
        return info
    end

    local function ItemLink(bagID, slot)
        if type(C_Container) ~= "table" or type(C_Container.GetContainerItemLink) ~= "function" then return nil end
        local ok, link = pcall(C_Container.GetContainerItemLink, bagID, slot)
        link = ok and Plain(link) or nil
        return type(link) == "string" and link or nil
    end

    local function Notify()
        local bar = FS.BagBar
        if bar and type(bar.RefreshOpen) == "function" then pcall(bar.RefreshOpen) end
    end

    ---------------------------------------------------------------------------
    -- A slot
    ---------------------------------------------------------------------------

    local function PickupItem(bagID, slot)
        if type(C_Container) == "table" and type(C_Container.PickupContainerItem) == "function" then
            pcall(C_Container.PickupContainerItem, bagID, slot)
        end
    end

    local function ModifiedClick()
        if type(IsModifiedClick) ~= "function" then return false end
        local ok, modified = pcall(IsModifiedClick)
        return ok and modified == true
    end

    -- After the secure step: the right click (item use) was the secure action already; everything else is ours.
    local function SlotPostClick(bagID, button, mouseButton)
        local slot = button:GetID()
        if ModifiedClick() then
            local link = ItemLink(bagID, slot)
            if link and type(HandleModifiedItemClick) == "function" then pcall(HandleModifiedItemClick, link) end
        elseif mouseButton == "LeftButton" then
            PickupItem(bagID, slot)
        end
    end

    local function BuildButton(rec, i)
        local bagID = rec.bagID
        -- Anonymous, and made out of combat only (a secure template; the window is protected from here on).
        local button = CreateFrame("Button", nil, rec.frame, "SecureActionButtonTemplate")
        button:SetID(i)
        button.GetBagID = function() return bagID end
        button:RegisterForClicks("AnyUp")
        button:RegisterForDrag("LeftButton")
        button.icon = button:CreateTexture(nil, "ARTWORK")
        button.icon:SetAllPoints(button)
        button.Count = button:CreateFontString(nil, "OVERLAY", "NumberFontNormal")
        button.Count:SetPoint("BOTTOMRIGHT", button, "BOTTOMRIGHT", -3, 3)
        local cooldown = CreateFrame("Cooldown", nil, button, "CooldownFrameTemplate")
        cooldown:SetAllPoints(button)
        button.Cooldown = cooldown

        button:SetAttribute("useOnKeyDown", false)
        button:SetAttribute("type2", "macro")
        button:SetAttribute("macrotext2", "/use " .. bagID .. " " .. i)
        for _, prefix in ipairs(NOOP_MODIFIERS) do button:SetAttribute(prefix .. "type2", "") end

        button:HookScript("PostClick", function(self, mouseButton) SlotPostClick(bagID, self, mouseButton) end)
        button:SetScript("OnDragStart", function(self) PickupItem(bagID, self:GetID()) end)
        button:SetScript("OnReceiveDrag", function(self) PickupItem(bagID, self:GetID()) end)
        button:SetScript("OnEnter", function(self)
            if type(GameTooltip) ~= "table" or type(GameTooltip.SetBagItem) ~= "function" then return end
            pcall(GameTooltip.SetOwner, GameTooltip, self, "ANCHOR_RIGHT")
            pcall(GameTooltip.SetBagItem, GameTooltip, bagID, self:GetID())
            pcall(GameTooltip.Show, GameTooltip)
        end)
        button:SetScript("OnLeave", function()
            if type(GameTooltip) == "table" and type(GameTooltip.Hide) == "function" then pcall(GameTooltip.Hide, GameTooltip) end
        end)
        SkinItemButton(button, true)
        return button
    end

    -- Regions only (icon, count, desaturation, cooldown, ring), so it is legal in combat. Returns whether the slot holds an item.
    local function RefreshButton(rec, button, slot)
        local info = ItemInfo(rec.bagID, slot)
        local texture = info and Plain(info.iconFileID) or nil
        local icon = button.icon
        icon:SetTexture(texture)
        icon:SetShown(texture ~= nil)
        icon:SetDesaturated(info ~= nil and Plain(info.isLocked) == true)
        local count = info and Plain(info.stackCount) or nil
        if type(count) == "number" and count > 1 then
            button.Count:SetText(tostring(count))
            button.Count:Show()
        else
            button.Count:SetText("")
            button.Count:Hide()
        end
        local cooldown = button.Cooldown
        if type(C_Container) == "table" and type(C_Container.GetContainerItemCooldown) == "function" then
            local ok, start, duration, enable = pcall(C_Container.GetContainerItemCooldown, rec.bagID, slot)
            start, duration, enable = Plain(start), Plain(duration), Plain(enable)
            if ok and type(start) == "number" and type(duration) == "number" then
                if duration > 0 and enable ~= 0 and enable ~= false then
                    cooldown:SetCooldown(start, duration)
                elseif type(cooldown.Clear) == "function" then
                    cooldown:Clear()
                end
            end
        end
        ReadSlotRing(button)
        SyncSlot(button)
        return info ~= nil
    end

    local function Refresh(rec)
        local used = 0
        for i = 1, rec.n do
            local ok, held = pcall(RefreshButton, rec, rec.buttons[i], i)
            if ok and held then used = used + 1 end
        end
        rec.count:SetText(used .. "/" .. rec.n)
        rec.title:SetText(BagTitle(rec.bagID, rec.kind))
    end

    ---------------------------------------------------------------------------
    -- The window
    ---------------------------------------------------------------------------

    local Close   -- (bagID) -> true when it closed now; in combat the close is remembered

    local function BuildWindow(bagID, kind)
        local Theme = FS.Theme
        if type(Theme.SkinButton) ~= "function" or type(CreateFrame) ~= "function" then
            WarnWindow("Theme.SkinButton missing for the single bag window")
            return nil
        end
        local rec
        local ok, err = pcall(function()
            local frame = CreateFrame("Frame", "ForeverSTUwaveSoloBag" .. bagID, UIParent)
            frame:SetFrameStrata("HIGH")
            frame:SetClampedToScreen(true)
            frame:EnableMouse(true)
            frame:Hide()
            SkinPanel(frame, { strip = false })
            rec = { bagID = bagID, kind = kind, frame = frame, buttons = {}, n = 0, open = false }

            local cyan, violet, pink = Theme.COLOR_POWER or { 0.133, 0.878, 1, 1 }, Theme.COLOR_BORDER or { 0.659, 0.333, 0.969, 1 },
                Theme.COLOR_HEALTH or { 1, 0.18, 0.592, 1 }
            -- the iron themes: the ring in the plate's line colour, the X in the rune glow, the count in the plate's text colour
            local iron = Iron()
            local closeRing, closeGlyph, countColour = pink, pink, cyan
            if iron then closeRing, closeGlyph, countColour = violet, iron.glow, iron.text end
            rec.title = frame:CreateFontString(nil, "OVERLAY")
            rec.count = frame:CreateFontString(nil, "OVERLAY")
            if type(Theme.ApplyMono) == "function" then
                Theme.ApplyMono(rec.title, METRICS.FONT, WHITE)
                Theme.ApplyMono(rec.count, METRICS.FONT, countColour)
            end
            rec.title:SetJustifyH("LEFT")
            rec.title:SetWordWrap(false)
            rec.rule = frame:CreateTexture(nil, "ARTWORK")
            rec.rule:SetColorTexture(violet[1], violet[2], violet[3], iron and 0.55 or 0.40)
            Snap(rec.rule)

            rec.close = NewPlate(frame, closeRing, METRICS.KEY_CHAMFER, 1)
            rec.closeColours = { main = closeGlyph }
            local key = CreateFrame("Button", nil, frame)
            key:SetScript("OnEnter", function() rec.close.state.hover = true; PaintPlate(rec.close) end)
            key:SetScript("OnLeave", function() rec.close.state.hover, rec.close.state.pressed = false, false; PaintPlate(rec.close) end)
            key:SetScript("OnMouseDown", function() rec.close.state.pressed = true; PaintPlate(rec.close) end)
            key:SetScript("OnMouseUp", function() rec.close.state.pressed = false; PaintPlate(rec.close) end)
            key:SetScript("OnClick", function() Close(bagID) end)
            rec.closeButton = key
            PaintPlate(rec.close)
        end)
        if not ok then
            if rec and rec.frame then pcall(rec.frame.Hide, rec.frame) end
            WarnWindow(tostring(err))
            return nil
        end
        return rec
    end

    -- Sizes the window for `n` slots and seats everything on it. Out of combat only: it sizes, anchors and shows protected frames.
    local function Layout(rec, n)
        local es = PixelsPerUnit(rec.frame)
        local frame = rec.frame
        local rows = math.ceil(n / COLUMNS)
        local gw, gh = COLUMNS * CELL + (COLUMNS - 1) * GAP, rows * CELL + (rows - 1) * GAP
        local lay = ComputeLayout(gw, gh, es, { iron = Iron() ~= nil, foot = FootClear() })
        rec.layout, rec.grid, rec.n = lay, { w = gw, h = gh }, n
        frame:SetSize(lay.width, lay.height)

        for i = #rec.buttons + 1, n do rec.buttons[i] = BuildButton(rec, i) end
        local cell = RoundPx(CELL, es)
        for i, button in ipairs(rec.buttons) do
            if i <= n then
                local col, row = (i - 1) % COLUMNS, math.floor((i - 1) / COLUMNS)
                button:ClearAllPoints()
                button:SetPoint("TOPLEFT", frame, "TOPLEFT", RoundPx(lay.grid.left + col * (CELL + GAP), es),
                    -RoundPx(lay.grid.top + row * (CELL + GAP), es))
                button:SetSize(cell, cell)
                button:Show()
            else
                button:Hide()
            end
        end

        local keyPx = math.floor(lay.close.w * es + 0.5)
        SeatPlate(rec.close, frame, lay.close, true)
        SeatGlyph(rec.close, rec.close.frame, CloseCells(), rec.closeColours, keyPx, keyPx, es)
        PaintPlate(rec.close)
        rec.closeButton:ClearAllPoints()
        rec.closeButton:SetPoint("TOPLEFT", frame, "TOPLEFT", lay.close.x, -lay.close.y)
        rec.closeButton:SetSize(lay.close.w, lay.close.h)

        rec.title:ClearAllPoints()
        rec.title:SetPoint("LEFT", frame, "TOPLEFT", lay.grid.left, -(lay.close.y + lay.close.h / 2))
        rec.title:SetWidth(math.max(8, lay.close.x - lay.grid.left - 4))
        rec.rule:ClearAllPoints()
        rec.rule:SetPoint("TOPLEFT", frame, "TOPLEFT", lay.rule.x, -lay.rule.y)
        rec.rule:SetSize(lay.rule.w, lay.rule.h)
        rec.count:ClearAllPoints()
        rec.count:SetPoint("LEFT", frame, "TOPLEFT", lay.count.x, -lay.count.cy)
    end

    -- A window docked to a host (the reagent bag on the combined window) sits left of the host's plate, the bottoms level. Anchored
    -- to the host frame itself (Blizzard's, which its own secure code moves), never to our chrome; the offsets are read out of
    -- combat when the window is placed. False when the window has no dock or the host is not on screen.
    local function DockTo(rec)
        if rec == windows[FS.BagSeat.REAGENT] and FS.BagSeat.reagent.Place() then return true end
        local host = rec.dock
        if not (host and FrameShown(host)) then return false end
        local hostRect = ReadRect(host)
        if not hostRect then return false end
        local win = FS.BagsWindow and FS.BagsWindow.Of(host)
        local plate = (win and win.chrome and FrameShown(win.chrome) and ReadRect(win.chrome)) or hostRect
        local es = PixelsPerUnit(rec.frame)
        -- A host with a place of its own (FS.BagSeat) has to be seated by us in a fight too, and this window's secure buttons
        -- would lock whatever it hangs on: there it takes the same spot on the screen instead.
        if FS.BagSeat.Saved() then
            local mine = rec.frame:GetEffectiveScale()
            local k, ui = host:GetEffectiveScale() / mine, UIParent:GetWidth() * UIParent:GetEffectiveScale() / mine
            rec.frame:SetPoint("BOTTOMRIGHT", UIParent, "BOTTOMRIGHT", RoundPx(plate.left * k - DOCK_GAP - ui, es), RoundPx(plate.bottom * k, es))
            return true
        end
        rec.frame:SetPoint("BOTTOMRIGHT", host, "BOTTOMLEFT", RoundPx(plate.left - hostRect.left - DOCK_GAP, es),
            RoundPx(plate.bottom - hostRect.bottom, es))
        return true
    end

    -- Every open window, the first above its own bag bar slot and each next one above the one before it. Out of combat only.
    local function PlaceAll()
        local previous
        for _, bagID in ipairs(order) do
            local rec = windows[bagID]
            rec.frame:ClearAllPoints()
            if not DockTo(rec) then
                if previous then
                    rec.frame:SetPoint("BOTTOM", previous, "TOP", 0, STACK_GAP)
                elseif rec.anchor then
                    rec.frame:SetPoint("BOTTOM", rec.anchor, "TOP", 0, LIFT)
                else
                    rec.frame:SetPoint("CENTER", UIParent, "CENTER", 0, 0)
                end
                previous = rec.frame
            end
        end
    end

    local function OpenNow(bagID, kind, anchor, dock)
        local n = SlotCount(bagID)
        if not n then return false end
        local rec = windows[bagID]
        if not rec then
            rec = BuildWindow(bagID, kind)
            if not rec then return false end
            windows[bagID] = rec
        end
        rec.kind = kind or rec.kind
        rec.anchor = anchor or rec.anchor
        -- a reopen with no dock (the bag bar key) keeps the dock while its host is still shown, so B still closes it
        if dock ~= nil then rec.dock = dock elseif rec.dock and not FrameShown(rec.dock) then rec.dock = nil end
        local laid, err = pcall(Layout, rec, n)
        if not laid then WarnWindow("layout failed: " .. tostring(err)); return false end
        if not rec.open then
            rec.open = true
            order[#order + 1] = bagID
        end
        PlaceAll()
        rec.frame:Show()
        Refresh(rec)
        Notify()
        return true
    end

    local function CloseNow(bagID)
        local rec = windows[bagID]
        if not (rec and rec.open) then return false end
        rec.open = false
        for i, id in ipairs(order) do
            if id == bagID then table.remove(order, i) break end
        end
        rec.frame:Hide()
        PlaceAll()
        Notify()
        return true
    end

    -- A toggle made in combat flips what is already asked for (two toggles cancel out) and waits for regen.
    local function Defer(bagID, open, kind, anchor, dock)
        local before = pending[bagID]
        if open == nil then
            if before then open = not before.open else open = not IsOpen(bagID) end
        end
        pending[bagID] = { open = open, kind = kind or (before and before.kind), anchor = anchor or (before and before.anchor),
            dock = dock or (before and before.dock) }
    end

    local function Toggle(bagID, kind, anchor, dock)
        if not built or type(bagID) ~= "number" or IsSecretValue(bagID) then return false end
        if InCombat() then Defer(bagID, nil, kind, anchor, dock) return false end
        if IsOpen(bagID) then return CloseNow(bagID) end
        return OpenNow(bagID, kind, anchor, dock)
    end

    Close = function(bagID)
        if not built then return false end
        if InCombat() then
            if IsOpen(bagID) then Defer(bagID, false) else pending[bagID] = nil end
            return false
        end
        pending[bagID] = nil
        return CloseNow(bagID)
    end

    local function CloseAll()
        local ids = {}
        for _, id in ipairs(order) do ids[#ids + 1] = id end
        for _, id in ipairs(ids) do Close(id) end
    end

    local function ApplyPending()
        local ids, queue = {}, pending
        pending = {}
        for id in pairs(queue) do ids[#ids + 1] = id end
        table.sort(ids)
        for _, id in ipairs(ids) do
            local want = queue[id]
            if want.open then
                if not IsOpen(id) then OpenNow(id, want.kind, want.anchor, want.dock) end
            elseif IsOpen(id) then
                CloseNow(id)
            end
        end
    end

    -- A bag that changed size or left (a swap, an unequip) has no window any more.
    local function CheckBags()
        local ids = {}
        for _, id in ipairs(order) do ids[#ids + 1] = id end
        for _, id in ipairs(ids) do
            local n = SlotCount(id)
            if n ~= windows[id].n then Close(id) end
        end
    end

    local function RefreshAll()
        for _, id in ipairs(order) do pcall(Refresh, windows[id]) end
    end

    local function OnEvent(_, event)
        if event == "PLAYER_REGEN_ENABLED" then
            ApplyPending()
            CheckBags()
        elseif event == "BAG_UPDATE_DELAYED" or event == "BAG_CONTAINER_UPDATE" then
            CheckBags()
        end
        RefreshAll()
    end

    FS.SpecialBag = {
        Toggle = Toggle,
        Open = function(bagID, kind, anchor, dock)
            if not built or type(bagID) ~= "number" or IsSecretValue(bagID) then return false end
            -- an open is an open: in combat it never flips a queued open into a close the way a toggle would
            if InCombat() then Defer(bagID, true, kind, anchor, dock) return false end
            if IsOpen(bagID) then
                -- already open from the bag bar: the combined window adopts it, so it docks and closes with B
                local rec = windows[bagID]
                if dock and rec and rec.dock ~= dock then rec.dock = dock; pcall(PlaceAll) end
                return true
            end
            return OpenNow(bagID, kind, anchor, dock)
        end,
        Close = Close,
        CloseAll = CloseAll,
        IsOpen = IsOpen,
        Of = function(bagID) return windows[bagID] end,
    }

    -- B (and the backpack key, and a vendor opening the bags) shows the combined window; the reagent bag opens with it, docked
    -- on its left, and closes with it. The stock window of the reagent bag is never asked for: its opener is the call that
    -- taints the container state (see above), so the reagent bag opens in this window of ours. Driven by the combined window's
    -- own OnShow / OnHide (HookScript: our handler runs after Blizzard's and taints nothing of theirs). In combat the open or
    -- the close waits for regen like every other toggle here.
    local REAGENT_BAG = FS.BagSeat.REAGENT
    -- The game opens its own reagent window too (the mailbox, the auction house and a vendor open every bag): while that one
    -- is up ours stays shut, or two reagent windows show (live 2026-12-02). Ours is never the one to yield the other way: the
    -- stock window's opener and closer are the calls that taint (see above).
    local Stock = {}   -- one local: this chunk is at Lua's 200 local limit
    function Stock.Frame(wanted)
        wanted = wanted or REAGENT_BAG
        for i = 1, MAX_CONTAINERS do
            local f = _G["ContainerFrame" .. i]
            if f and FrameShown(f) and type(f.GetID) == "function" then
                local ok, id = pcall(f.GetID, f)
                if ok and id == wanted then return f end
            end
        end
        return nil
    end
    function Stock.Shown() return Stock.Frame() ~= nil end

    -- The game's reagent window is stacked where Blizzard puts it, not beside the bags (live 2026-12-02). Out of combat it is
    -- seated where ours docks: its plate left of the combined window's plate, the bottoms level. A plain container frame, not a
    -- protected one; Blizzard re-anchors it in UpdateContainerFrameAnchors, and the hook below seats it again after that.
    function Stock.Seat()
        if InCombat() or FS.BagSeat.reagent.Place() then return end
        local f = Stock.Frame()
        local host = _G["ContainerFrameCombinedBags"]
        if not (f and host and FrameShown(host)) then return end
        local hostRect, fRect = ReadRect(host), ReadRect(f)
        if not (hostRect and fRect) then return end
        local bw = FS.BagsWindow
        local hw, fw = bw and bw.Of(host), bw and bw.Of(f)
        local plate = (hw and hw.chrome and FrameShown(hw.chrome) and ReadRect(hw.chrome)) or hostRect
        local fPlate = (fw and fw.chrome and FrameShown(fw.chrome) and ReadRect(fw.chrome)) or fRect
        local es = PixelsPerUnit(f)
        pcall(function()
            f:ClearAllPoints()
            f:SetPoint("BOTTOMRIGHT", host, "BOTTOMLEFT",
                RoundPx(plate.left - hostRect.left - DOCK_GAP + (fRect.right - fPlate.right), es),
                RoundPx(plate.bottom - hostRect.bottom - (fPlate.bottom - fRect.bottom), es))
        end)
    end

    -- The client puts the keyring right beside the combined window, where the reagent bag docks: it goes on that one's left, or
    -- keeps the place beside the bags while no reagent bag is open. Plates touch as everywhere here, bottoms level.
    function Stock.SeatKeyring()
        if FS.BagSeat.keyring.Place() then return end
        local f = Stock.Frame(FS.BagSeat.KEYRING)
        local host = _G["ContainerFrameCombinedBags"]
        if not (f and host and FrameShown(host)) or FrameLocked(f) then return end
        local rec = windows[REAGENT_BAG]
        local beside = Stock.Frame() or (rec and rec.dock == host and FrameShown(rec.frame) and rec.frame) or host
        if FS.BagSeat.reagent.Saved() then beside = host end
        local bw = FS.BagsWindow
        local function Rects(frame)      -- the frame's rect and its drawn plate's, in f's units
            local win = bw and bw.Of(frame)
            local drawn = win and win.chrome and FrameShown(win.chrome) and win.chrome or frame
            local out = {}
            for i, object in ipairs({ frame, drawn }) do
                local rect = ReadRect(object)
                if not rect then return nil end
                local k = object:GetEffectiveScale() / f:GetEffectiveScale()
                out[i] = { left = rect.left * k, right = rect.right * k, bottom = rect.bottom * k }
            end
            return out[1], out[2]
        end
        local ok, br, bp, fr, fp = pcall(function()
            local a, b = Rects(beside)
            local c, d = Rects(f)
            return a, b, c, d
        end)
        if not (ok and br and fr) then return end
        local es = PixelsPerUnit(f)
        pcall(function()
            f:ClearAllPoints()
            f:SetPoint("BOTTOMRIGHT", beside, "BOTTOMLEFT", RoundPx(bp.left - br.left - DOCK_GAP + (fr.right - fp.right), es),
                RoundPx(bp.bottom - br.bottom - (fp.bottom - fr.bottom), es))
        end)
    end
    FS.SpecialBag.StockShown = function(bagID) return bagID == REAGENT_BAG and Stock.Shown() end

    function Stock.SyncReagent()
        local host = _G["ContainerFrameCombinedBags"]
        if not (built and host) then return end
        if Stock.Shown() then
            if IsOpen(REAGENT_BAG) or pending[REAGENT_BAG] then Close(REAGENT_BAG) end
            Stock.Seat()
            if type(C_Timer) == "table" and type(C_Timer.After) == "function" then C_Timer.After(0, Stock.Seat) end
            return
        end
        if FrameShown(host) then
            if SlotCount(REAGENT_BAG) then FS.SpecialBag.Open(REAGENT_BAG, "reagent", nil, host) end
        else
            local rec = windows[REAGENT_BAG]
            if rec and rec.dock == host or (pending[REAGENT_BAG] and pending[REAGENT_BAG].dock == host) then
                Close(REAGENT_BAG)
            end
        end
    end

    -- and the keyring after it, again a frame later: a window just opened has no rect yet
    local function SyncReagent()
        Stock.SyncReagent()
        Stock.SeatKeyring()
        if type(C_Timer) == "table" and type(C_Timer.After) == "function" then C_Timer.After(0, Stock.SeatKeyring) end
    end

    -- the combined window moved (a bag added or removed changes its height, the stock anchors re-seat it): the dock follows
    local function ReplaceDocked()
        if not built then return end
        if not InCombat() then
            pcall(Stock.Seat)
            for _, id in ipairs(order) do
                if windows[id].dock then pcall(PlaceAll) break end
            end
        end
        pcall(Stock.SeatKeyring)
    end
    FS.BagSeat.Redock = ReplaceDocked

    StartSolo = function()
        built = true
        local host = _G["ContainerFrameCombinedBags"]
        if host and type(host.HookScript) == "function" then
            pcall(host.HookScript, host, "OnShow", function()
                pcall(SyncReagent)
                -- the combined window has no rect yet on its first OnShow: seat the dock again a frame later
                if type(C_Timer) == "table" and type(C_Timer.After) == "function" then C_Timer.After(0, ReplaceDocked) end
            end)
            pcall(host.HookScript, host, "OnHide", function() pcall(SyncReagent) end)
        end
        -- the game's own reagent window (any of the numbered container frames, the one whose id is the reagent bag)
        for i = 1, MAX_CONTAINERS do
            local f = _G["ContainerFrame" .. i]
            if f and type(f.HookScript) == "function" then
                pcall(f.HookScript, f, "OnShow", function() pcall(SyncReagent) end)
                pcall(f.HookScript, f, "OnHide", function() pcall(SyncReagent) end)
            end
        end
        if type(hooksecurefunc) == "function" and type(_G["UpdateContainerFrameAnchors"]) == "function" then
            hooksecurefunc("UpdateContainerFrameAnchors", ReplaceDocked)
        end
        local events = CreateFrame("Frame")
        for _, event in ipairs(EVENTS) do pcall(events.RegisterEvent, events, event) end
        events:SetScript("OnEvent", OnEvent)
        if type(EventRegistry) == "table" and type(EventRegistry.RegisterCallback) == "function" then
            pcall(EventRegistry.RegisterCallback, EventRegistry, "ContainerFrame.CloseAllBags", CloseAll, FS.SpecialBag)
        end
    end
end

-------------------------------------------------------------------------------
-- Init
-------------------------------------------------------------------------------

-- Bag/bank frames are plain non-secure frames, so none of this is
-- combat-illegal; deferred anyway for consistency with the rest of the
-- addon's Init pattern.
local function Apply()
    ApplyContainers()
    ApplyCombinedBags()
    ApplyBank()
    SyncGamepadBagBar()
end

-- Verifies every numbered container, the combined-bag frame, and the bank
-- frame picked up the panel skin. Unopened containers/bank correctly report
-- as skipped (frame not loaded yet) rather than missing.
local inspectEntries = {}
for i = 1, MAX_CONTAINERS do
    inspectEntries[#inspectEntries + 1] = { name = "ContainerFrame" .. i, guard = "fsBagSkin" }
end
inspectEntries[#inspectEntries + 1] = { name = "ContainerFrameCombinedBags", guard = "fsBagSkin" }
inspectEntries[#inspectEntries + 1] = { name = "BankFrame", guard = "fsBagSkin" }
FS.PanelSkins.RegisterInspect("Bags", inspectEntries)

-- Module power (Core/ModuleSwitch.lua): the skin, the window layout and the gamepad watch start only with the Bags switch
-- on. Off, the game's own bags, bank and bag bar are left exactly as the client draws them (FS.BagHighlight and
-- FS.BagsWindow stay defined and answer from an empty state).
local MS = FS.ModuleSwitch
local function Start()
    if MS then MS.MarkBuilt("m.bags") end
    WatchGamepad()
    FS.BagSeat.Start()       -- before StartSolo: the docked reagent bag follows where this seats the window
    StartSolo()
    FS.PanelSkins.DeferCombat(Apply, "m.bags")
end
if MS then MS.WhenOn("m.bags", Start) else Start() end
