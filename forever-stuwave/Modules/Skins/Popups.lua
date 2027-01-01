-- Forever STUwave: Popups
-- FIRST PASS synthwave PANEL skin for system popups/menus: StaticPopup1..4
-- (feature-detected, StaticPopup1 confirmed present at login on interface
-- 16001), GameMenuFrame (the ESC menu), ReadyCheckFrame/RolePollPopup/the LFG
-- invite popup (all feature-detected; group-invite prompts route through
-- StaticPopup on this client so a dedicated invite frame may not exist), and
-- TutorialFrame (feature-detected; skipped cleanly if this client's help
-- system uses a different frame name). UIDropDownMenu list frames are
-- deliberately out of scope (Blizzard rebuilds them constantly).

local _, FS = ...

-------------------------------------------------------------------------------
-- Theme (shared chrome + palette; see Theme.lua for signatures)
-------------------------------------------------------------------------------

local SkinPanel = FS.Theme.SkinPanel
local COLOR_BG = FS.Theme.COLOR_BG
local COLOR_BORDER = FS.Theme.COLOR_BORDER

if not FS.PanelSkins.RequireExport(SkinPanel, "Popups.lua disabled: FS.Theme.SkinPanel missing") then return end

-------------------------------------------------------------------------------
-- Target list
-------------------------------------------------------------------------------

-- Global frame name; StaticPopup1 is confirmed present at login (interface
-- 16001), the rest of this list is feature-detected the same way Panels.lua
-- treats its load-on-demand entries.
local POPUP_FRAMES = {
    { name = "StaticPopup1" },
    { name = "StaticPopup2" },
    { name = "StaticPopup3" },
    { name = "StaticPopup4" },
    -- The Game Menu (Esc): Blizzard's gold inner Border and its gold Header plate are child frames, which
    -- the panel's art sweep never reaches, so they are hidden by name; a taller title band stands in for
    -- the plate (the menu keeps 48 units of padding above its first button for it); `menu` skins its
    -- buttons (below).
    { name = "GameMenuFrame", title = "menu", bandHeight = 30, menu = true,
      hide = { { name = "GameMenuFrame.Border" }, { name = "GameMenuFrame.Header" } } },
    { name = "ReadyCheckFrame" },
    { name = "RolePollPopup" },
    { name = "LFGInvitePopup" },
    { name = "TutorialFrame" },
}

-- StaticPopup button globals follow the <name>ButtonN convention; up to 4
-- buttons per popup on this client.
local STATIC_POPUP_BUTTON_COUNT = 4

-------------------------------------------------------------------------------
-- Game Menu buttons
-------------------------------------------------------------------------------

-- SKIN ONLY. The eight buttons are Blizzard's own and several run secure-adjacent flows (Log Out, Exit Game,
-- Options): they are pooled (MainMenuFrameMixin builds them with CreateFramePool, and InitButtons re-sets
-- the whole list up on every show), their OnClick closures are Blizzard's, and nothing here ever replaces,
-- re-parents, re-anchors or SetScripts one. FS.ButtonSkins.SkinTextButton adds textures and font objects and
-- post-hooks, with its state in weak tables, so a recycled button is never tainted by a field of ours.
--
-- Accent by what the button says: Return to Game is cyan, Log Out and Exit Game pink, the rest violet. The
-- pool hands the same button a different label as the list changes, so the accent is re-read on every
-- InitButtons. A client without the pool falls back to the named GameMenuButton* globals.
local MENU_ACCENT_BY_TEXT = { LOG_OUT = "pink", EXIT_GAME = "pink", RETURN_TO_GAME = "cyan" } -- global string names
local MENU_ACCENT_BY_NAME = { GameMenuButtonLogout = "pink", GameMenuButtonQuit = "pink", GameMenuButtonContinue = "cyan" }
local MENU_BUTTON_NAMES = {
    "GameMenuButtonHelp", "GameMenuButtonWhatsNew", "GameMenuButtonStore", "GameMenuButtonOptions",
    "GameMenuButtonSettings", "GameMenuButtonUIOptions", "GameMenuButtonKeybindings", "GameMenuButtonMacros",
    "GameMenuButtonAddons", "GameMenuButtonEditMode", "GameMenuButtonRatings", "GameMenuButtonLogout",
    "GameMenuButtonQuit", "GameMenuButtonContinue",
}

local function MenuAccent(frame, button, name)
    local text = button.GetText and button:GetText()
    if type(text) == "string" and not (FS.IsSecret and FS.IsSecret(text)) then
        for globalName, accent in pairs(MENU_ACCENT_BY_TEXT) do
            if _G[globalName] == text then return accent end
        end
        -- the logout button reads "Camp" or "Log Out" by situation (GameMenuFrameMixin:GetLogoutText)
        if type(frame.GetLogoutText) == "function" then
            local ok, logout = pcall(frame.GetLogoutText, frame)
            if ok and logout == text then return "pink" end
        end
    end
    return MENU_ACCENT_BY_NAME[name or ""] or "violet"
end

-------------------------------------------------------------------------------
-- The buttons under the picked themes
-------------------------------------------------------------------------------

-- Core/ButtonSkins.lua draws every text button and close button as an indigo ink face (Theme.COLOR_BUTTON_INK, which no theme
-- remaps) with a ring and halo in an accent: the Synthwave button. A picked theme has its own ground (its bar track colour), so
-- the face is re-dressed here from the pieces Core made: the face in that ground, its hover and press wash still toward the ring.
-- Viking and Runestone (no glow, one iron line colour) go further on a text button: the ring always the iron line colour and
-- sliced one texel past its step (the stair riser stays in the corner and does not smear along the edge), the label in the iron
-- text colours, the danger and primary buttons told apart by their text and not by a neon ring. Nothing of Blizzard's is touched:
-- only the textures and font objects the skin added. Synthwave returns at the first line.
local function IronOn()
    local m = FS.ThemeMaterials
    return m and type(m.IsIron) == "function" and m.IsIron() or false
end

local function Picked()
    local id = FS.Theme.themeId
    return type(id) == "string" and id ~= "synth"
end

-- The alpha a stock flash or halo (the tip arrow's glow, the toast's and the notice's flash) is tinted with: the strength the picked
-- theme draws glows at, none when it draws none. An animation fades these regions in and out by their own alpha, so the tint alpha
-- is what holds them clear; Synthwave keeps the number it always had.
local function GlowAlpha(a)
    local Theme = FS.Theme
    if Theme.FxOn and not Theme.FxOn("glow") then return 0 end
    return Theme.GlowScaled and Theme.GlowScaled(a) or a
end

local IRON_LABEL = { violet = "COLOR_MENU_TEXT", cyan = "COLOR_GOLD", pink = "COLOR_HEALTH" }
-- The token a button's label wears. The framed themes' buttons are coloured (red, oak, leather), and the health
-- colour is unreadable on them: gold like the rest.
local function LabelToken(kind)
    local mats = FS.ThemeMaterials
    if kind == "pink" and mats and mats.Framed and mats.Framed() then return "COLOR_MENU_TEXT" end
    return IRON_LABEL[kind] or "COLOR_MENU_TEXT"
end
local IRON_LIFT = { hover = 0.12 }              -- the label lift of the hover state (Core/ButtonSkins.lua STATES)
local ironFonts = {}

local function Lifted(c, k)
    return { c[1] + (1 - c[1]) * k, c[2] + (1 - c[2]) * k, c[3] + (1 - c[3]) * k }
end

-- Our own font objects (accent x size): the engine swaps a button's text between its normal, highlight and disabled font objects.
local function IronFonts(kind, size)
    local key = kind .. ":" .. size
    if ironFonts[key] then return ironFonts[key] end
    local Theme = FS.Theme
    local base = Theme[LabelToken(kind)] or Theme.COLOR_MENU_TEXT
    local function make(suffix, lift, alpha)
        if type(CreateFont) ~= "function" then return nil end
        local ok, object = pcall(CreateFont, "ForeverSTUwaveIronText" .. kind .. size .. suffix)
        if not ok or not object then return nil end
        pcall(object.SetFont, object, Theme.FONT_MONO, size, "")
        local c = Lifted(base, lift)
        pcall(object.SetTextColor, object, c[1], c[2], c[3], alpha)
        pcall(object.SetShadowColor, object, 0, 0, 0, 0)
        return object
    end
    local set = { normal = make("", 0, 1), highlight = make("Hover", IRON_LIFT.hover, 1), disabled = make("Off", 0, 0.4) }
    ironFonts[key] = set
    return set
end

-- The ring colour a button's face washes toward: a text button's accent colour, a close button's ring.
local function RingOf(p)
    return p.accentColor or (p.iron and p.iron.ring) or p.accent or FS.Theme.COLOR_HEALTH
end

-- The ink Core paints a face from, and the ground it is moved to here: the bar track, or the theme's own button colour (Classic).
local function FaceInks()
    local Theme, mats = FS.Theme, FS.ThemeMaterials
    local ink = mats and mats.ButtonInk and mats.ButtonInk() or Theme.COLOR_BUTTON_INK
    return ink, ink ~= Theme.COLOR_BUTTON_INK and ink or Theme.COLOR_BAR_TRACK
end

-- The face colour Core paints is the ink mixed toward the ring by the state's wash: that wash, recovered, applied to the ground.
local function Grounded(p, r, g, b)
    local ink, ground = FaceInks()
    local ring = RingOf(p)
    local wash, best = 0, 0
    for i, v in ipairs({ r, g, b }) do
        local d = ring[i] - ink[i]
        if math.abs(d) > best then best, wash = math.abs(d), (v - ink[i]) / d end
    end
    wash = math.max(0, math.min(1, wash))
    return ground[1] + (ring[1] - ground[1]) * wash, ground[2] + (ring[2] - ground[2]) * wash, ground[3] + (ring[3] - ground[3]) * wash
end

-- Wraps the face's colour setters once; paints the normal look now (Core painted the ink before this ran).
local function GroundFace(p)
    if p.groundFace or not p.face then return end
    p.groundFace = true
    for _, method in ipairs({ "SetVertexColor", "SetColorTexture" }) do
        local set = p.face[method]
        if type(set) == "function" then
            p.face[method] = function(self, r, g, b, a)
                local nr, ng, nb = Grounded(p, r, g, b)
                return set(self, nr, ng, nb, a)
            end
        end
    end
    if not (p.hover or p.pressed) then
        local ink = FaceInks()
        p.face[p.flat and "SetColorTexture" or "SetVertexColor"](p.face, ink[1], ink[2], ink[3], 1)
    end
end

local function IronText(button, p)
    local Theme = FS.Theme
    local kind = IRON_LABEL[p.accent] and p.accent or "violet"
    p.accentColor = Theme.COLOR_BORDER
    p.label = Theme[LabelToken(kind)]
    local size = p.size or 11
    if p.ironKind ~= kind or p.ironSize ~= size then
        p.ironKind, p.ironSize = kind, size
        local fonts = IronFonts(kind, size)
        if fonts.normal and fonts.highlight and fonts.disabled then
            if button.SetNormalFontObject then button:SetNormalFontObject(fonts.normal) end
            if button.SetHighlightFontObject then button:SetHighlightFontObject(fonts.highlight) end
            if button.SetDisabledFontObject then button:SetDisabledFontObject(fonts.disabled) end
        elseif p.fs then
            Theme.ApplyMono(p.fs, size, p.label)
        end
    end
    if not (p.hover or p.pressed) then
        p.ring:SetVertexColor(p.accentColor[1], p.accentColor[2], p.accentColor[3], 0.70)
        if p.fs then p.fs:SetTextColor(p.label[1], p.label[2], p.label[3], 1) end
    end
end

local function DressText(button)
    if not Picked() then return end
    local skins = FS.ButtonSkins
    local p = skins and skins.Parts and skins.Parts(button)
    if not (p and p.face and p.ring and p.accentColor) then return end
    if IronOn() then IronText(button, p) end
    GroundFace(p)
end

-- Core's text button, dressed for the picked theme.
local function SkinText(button, opts)
    local skin = FS.ButtonSkins and FS.ButtonSkins.SkinTextButton
    if not skin then return nil end
    local p = skin(button, opts)
    DressText(button)
    return p
end

-- Core's close button, its face grounded for the picked theme.
local function SkinClose(button, opts)
    local skins = FS.ButtonSkins
    local p = skins and skins.SkinCloseButton and skins.SkinCloseButton(button, opts)
    if p and Picked() then GroundFace(p) end
    return p
end

local function SkinMenuButtons(frame, rehook)
    local skin = SkinText
    if not (FS.ButtonSkins and FS.ButtonSkins.SkinTextButton) then return end
    local motion = rehook and FS.ButtonSkins.RehookMotion
    local seen = {}
    local pool = frame.buttonPool
    if type(pool) == "table" and type(pool.EnumerateActive) == "function" then
        pcall(function()
            for button in pool:EnumerateActive() do
                if not seen[button] then
                    seen[button] = true
                    local had = FS.ButtonSkins.Parts(button) ~= nil
                    skin(button, { accent = MenuAccent(frame, button) })
                    if motion and had then motion(button) end
                end
            end
        end)
    end
    for _, name in ipairs(MENU_BUTTON_NAMES) do
        local button = _G[name]
        if type(button) == "table" and not seen[button] then
            seen[button] = true
            skin(button, { accent = MenuAccent(frame, button, name) })
        end
    end
end

local menuHooked = setmetatable({}, { __mode = "k" }) -- frame -> its InitButtons / OnShow hooks are in

-- Re-skins after Blizzard re-sets the list up (InitButtons, from OnShow and on store events), and on show
-- for a client whose menu has no InitButtons.
local function HookMenuButtons(frame)
    if menuHooked[frame] then return end
    menuHooked[frame] = true
    -- InitButtons re-adds every button through AddButton, which SetScripts OnEnter/OnLeave and so drops our hover
    -- hooks: that pass puts them back. OnShow only skins (a client whose menu has no InitButtons).
    local function again() SkinMenuButtons(frame, true) end
    if type(hooksecurefunc) == "function" and type(frame.InitButtons) == "function" then
        pcall(hooksecurefunc, frame, "InitButtons", again)
    end
    if type(frame.HookScript) == "function" then pcall(frame.HookScript, frame, "OnShow", function() SkinMenuButtons(frame) end) end
end

-------------------------------------------------------------------------------
-- Skin pass
-------------------------------------------------------------------------------

-- Applies SkinPanel (and, for StaticPopups, a STUwave text button on each ButtonN) to one
-- entry's frame if present; guarded by frame.fsPopupSkin so the OnShow re-hook
-- and repeated login-time rescans never stack a second set of chrome
-- textures. Missing frames (feature-detected, e.g. no LFG invite popup or a
-- differently-named tutorial system on this client) are skipped silently.
local function SkinOne(entry)
    local frame = _G[entry.name]
    if not frame or frame.fsPopupSkin then return end

    SkinPanel(frame, {
        fillColor = COLOR_BG,
        borderColor = COLOR_BORDER,
        title = entry.title,
        bandHeight = entry.bandHeight,
    })
    frame.fsPopupSkin = true

    if entry.hide then FS.PanelSkins.HideNamed(entry.hide) end
    if entry.menu then
        SkinMenuButtons(frame)
        HookMenuButtons(frame)
    end

    local skinText = FS.ButtonSkins and FS.ButtonSkins.SkinTextButton and SkinText
    if skinText and entry.name:match("^StaticPopup%d$") then
        for i = 1, STATIC_POPUP_BUTTON_COUNT do
            local button = _G[entry.name .. "Button" .. i]
            if button then
                skinText(button)
            end
        end
        -- The fifth button (ExtraButton, id 5: the report / alternate action under the separator). StaticPopupButtonTemplate has
        -- state textures only, so the shape sweep below never reaches it; found by its global or its parentKey.
        local extra = _G[entry.name .. "ExtraButton"] or frame.ExtraButton
        if type(extra) == "table" and not (FS.ButtonSkins.Parts and FS.ButtonSkins.Parts(extra)) then
            skinText(extra)
        end
    end

    -- The other popups' stock text buttons (the ready check's, the role poll's Accept, the LFG invite's) by shape,
    -- after the named ones above so a hand-set accent is kept. The Game Menu's pooled buttons are skinned above.
    if not entry.menu then FS.PanelSkins.SweepOnShow(frame) end
end

-------------------------------------------------------------------------------
-- Init + OnShow re-apply
-------------------------------------------------------------------------------

-- Forward-declared so the driver's onWatch closure below captures this as a
-- local upvalue rather than a not-yet-declared global -- the same ordering
-- trap MicroBars.lua's ReseatBags and IssueReporter.lua's xAtAddonLoaded
-- comments document.
local ApplyAndHook

-- Re-scans on PLAYER_ENTERING_WORLD (covers ReadyCheckFrame/RolePollPopup
-- login timing) and whenever a Blizzard_* module loads (covers a load-on-
-- demand LFG/tutorial frame, if this client has one under a different name).
-- Wired through ApplyAndHook (Apply + HookShowRescan) rather than the plain
-- scan, so a newly-appeared frame also gets its OnShow re-hook.
local ScanAndSkin, _ = FS.PanelSkins.CreateSkinDriver({
    entries = POPUP_FRAMES,
    skinEntry = SkinOne,
    onWatch = function() ApplyAndHook() end,
})

FS.PanelSkins.RegisterInspectFromList("Popups", POPUP_FRAMES, "fsPopupSkin", "name")

-- None of these frames are secure, so none of this is combat-illegal;
-- deferred anyway for consistency with the rest of the addon's Init pattern.
local function Apply()
    ScanAndSkin()
end

-- StaticPopups are a pooled/reused set of fixed frames (StaticPopup1..4);
-- Blizzard re-shows the same frame with new text/buttons rather than creating
-- a fresh one, so a login-time skin covers every future dialog. The OnShow
-- hook below is a cheap belt-and-suspenders re-apply (SkinOne is idempotent
-- via fsPopupSkin) rather than a functional requirement.
local function HookShowRescan()
    for _, entry in ipairs(POPUP_FRAMES) do
        local frame = _G[entry.name]
        if frame and frame.HookScript and not frame.fsPopupShowHook then
            frame:HookScript("OnShow", ScanAndSkin)
            frame.fsPopupShowHook = true
        end
    end
end

ApplyAndHook = function()
    Apply()
    HookShowRescan()
end

FS.PanelSkins.DeferCombat(ApplyAndHook)


-------------------------------------------------------------------------------
-- Tutorial tips (HelpTip: "Visit the Toy Box to view your toy collection.")
-------------------------------------------------------------------------------

-- HelpTip (Blizzard_SharedXML/HelpTip.lua) draws every tutorial callout from one frame pool of
-- HelpTipTemplate frames: a GlowBoxTemplate box (a yellow gradient BG plus Glow* and Shadow* edge pieces),
-- an Arrow frame (Arrow + Glow textures, rotated by the mixin), a CloseButton whose art is a Texture child
-- re-atlased on every press, and an OkayButton. The mixin sets text, size, anchors and the arrow rotation;
-- it never touches those regions' alpha or colour, so hiding and retinting them holds across reuse.
-- Pooled frames are skinned once each, tracked here (nothing is written onto Blizzard's frames).
local tipSkinned = setmetatable({}, { __mode = "k" })
local TIP_ART = {
    "BG", "GlowTopLeft", "GlowTopRight", "GlowBottomLeft", "GlowBottomRight", "GlowTop", "GlowBottom",
    "GlowLeft", "GlowRight", "ShadowTopLeft", "ShadowTopRight", "ShadowBottomLeft", "ShadowBottomRight",
    "ShadowTop", "ShadowBottom", "ShadowLeft", "ShadowRight",
}

-- The tint of an arrow, a flash and a notice line: the power colour, and the iron themes' own accent (the kit's HOT role)
local function Accent()
    local kit = FS.ControlKit
    return kit and kit.HOT or FS.Theme.COLOR_POWER
end

local function TintArrowPiece(texture, alpha)
    if not (texture and texture.SetVertexColor) then return end
    local c = Accent()
    if texture.SetDesaturated then texture:SetDesaturated(true) end
    texture:SetVertexColor(c[1], c[2], c[3], alpha)
end

local function SkinTip(frame)
    if type(frame) ~= "table" or tipSkinned[frame] or type(frame.CreateTexture) ~= "function" then return end
    tipSkinned[frame] = true
    local Theme = FS.Theme
    for _, key in ipairs(TIP_ART) do
        local region = frame[key]
        if region and region.SetAlpha then region:SetAlpha(0) end
    end
    if Theme.AddPanelChrome then
        Theme.AddPanelChrome(frame, { accent = Theme.COLOR_POWER, fillColor = Theme.COLOR_BG, glowAlpha = 0.35 })
    end
    local arrow = frame.Arrow
    if arrow then
        TintArrowPiece(arrow.Arrow, 1)
        TintArrowPiece(arrow.Glow, GlowAlpha(0.5))
    end
    if frame.Text and Theme.ApplyFontGeneric and frame.Text.GetFont then
        local path, size = frame.Text:GetFont()
        Theme.ApplyFontGeneric(frame.Text, path, size or 12, Theme.COLOR_TEXT_PARCHMENT, "")
    end
    local skins = FS.ButtonSkins
    local close = frame.CloseButton
    if skins and skins.SkinCloseButton and close then
        if close.Texture and close.Texture.SetAlpha then close.Texture:SetAlpha(0) end
        SkinClose(close, { anchor = frame })
    end
    if skins and skins.SkinTextButton and frame.OkayButton then
        SkinText(frame.OkayButton, { accent = "cyan" })
    end
end

local function SkinActiveTips()
    local pool = _G.HelpTip and _G.HelpTip.framePool
    if not (pool and pool.EnumerateActive) then return end
    for frame in pool:EnumerateActive() do
        local ok = pcall(SkinTip, frame)
        if not ok then tipSkinned[frame] = true end
    end
end

-- Module power: the hook on the game's tutorial tips and the first pass start only with the Window skins switch on.
FS.PanelSkins.WhenSkinsOn(function()
    if type(_G.HelpTip) == "table" and type(_G.HelpTip.Show) == "function" and type(hooksecurefunc) == "function" then
        hooksecurefunc(_G.HelpTip, "Show", SkinActiveTips)
        SkinActiveTips()
    end
end)


-------------------------------------------------------------------------------
-- Battle.net toast ("<friend> has come online" above the chat)
-------------------------------------------------------------------------------

-- BNToastFrame (Blizzard_BNet/BNet.xml) is a SocialToastTemplate: a BackdropTemplate box (BACKDROP_TOAST_12_12),
-- a gold additive flash texture `glow` that an AnimationGroup fades in and out on show, and a CloseButton with
-- Normal/Pushed/Highlight textures. Nothing in the BNet code re-applies the backdrop, so clearing its colours
-- holds. The flash is driven by an Alpha animation (alpha is the animation's to set), so it is recoloured, not
-- hidden.
local toastSkinned = false
local SeatChatAlerts -- defined below; the toast's OnShow reseats its container

local function SkinBNToast()
    local frame = _G.BNToastFrame
    if toastSkinned or type(frame) ~= "table" or type(frame.CreateTexture) ~= "function" then return end
    toastSkinned = true
    if frame.HookScript then
        frame:HookScript("OnShow", function() if SeatChatAlerts then pcall(SeatChatAlerts) end end)
    end
    local Theme = FS.Theme
    if frame.SetBackdropColor then pcall(frame.SetBackdropColor, frame, 0, 0, 0, 0) end
    if frame.SetBackdropBorderColor then pcall(frame.SetBackdropBorderColor, frame, 0, 0, 0, 0) end
    if Theme.AddPanelChrome then
        Theme.AddPanelChrome(frame, { accent = Theme.COLOR_POWER, fillColor = Theme.COLOR_BG, glowAlpha = 0.35 })
    end
    local flash = frame.glow
    if flash and flash.SetVertexColor then
        if flash.SetDesaturated then flash:SetDesaturated(true) end
        local c = Accent()
        flash:SetVertexColor(c[1], c[2], c[3], GlowAlpha(1))
    end
    local skins = FS.ButtonSkins
    if skins and skins.SkinCloseButton and frame.CloseButton then
        SkinClose(frame.CloseButton, { anchor = frame })
    end
end

-- ChatAlertFrame holds the toast (and the world refresh notice). Stock anchors it once, on load, 27 px above
-- ChatFrame1's button frame, which leaves it flush against the screen edge and nearly touching our chat panel.
-- Seat it on the STUwave chat backdrop instead: left edges aligned, a clear gap above the panel's glow. Nothing
-- in the stock code re-anchors it, so one seat holds; it is redone on each toast show in case the chat rebuilt.
local ALERT_GAP = 12

function SeatChatAlerts()
    local alerts = _G.ChatAlertFrame
    local chat = _G.DEFAULT_CHAT_FRAME or _G.ChatFrame1
    local panel = type(chat) == "table" and chat.fsBackdrop
    if type(alerts) ~= "table" or type(alerts.SetPoint) ~= "function" or type(panel) ~= "table" then return end
    alerts:ClearAllPoints()
    alerts:SetPoint("BOTTOMLEFT", panel, "TOPLEFT", 0, ALERT_GAP)
end

-- Module power: the chat alert seat and the toast skin start only with the Window skins switch on.
FS.PanelSkins.WhenSkinsOn(function()
    local seatWatch = CreateFrame("Frame")
    seatWatch:RegisterEvent("PLAYER_ENTERING_WORLD")
    seatWatch:SetScript("OnEvent", function() pcall(SeatChatAlerts) end)
    pcall(SkinBNToast)
    if not toastSkinned then
        local toastWatch = CreateFrame("Frame")
        toastWatch:RegisterEvent("PLAYER_ENTERING_WORLD")
        toastWatch:RegisterEvent("ADDON_LOADED")
        toastWatch:SetScript("OnEvent", function(self)
            pcall(SkinBNToast)
            if toastSkinned then self:UnregisterAllEvents() end
        end)
    end
end)


-------------------------------------------------------------------------------
-- World refresh notice ("World refresh in N Minutes" above the chat)
-------------------------------------------------------------------------------

-- ShardTransferImminentFrame (Blizzard_SocialToast, SocialToast.xml): a button anchored over ChatAlertFrame, a nine-slice of texture regions
-- (Center, TopEdge, ...), a flash texture ShardTransferImminentFrameGlowFrame with a fade-in animation, its text
-- ShardTransferImminentFrameText, and a separate ShardTransferImminentMinimizeButton (the arrow beside it). Its own
-- art is held at alpha 0 and the STUwave panel chrome drawn over it; the flash is recoloured cyan (alpha is its
-- animation's). Its click, anchors and show state stay Blizzard's.
local shardSkinned = false

local function SkinShardNotice()
    local frame = _G.ShardTransferImminentFrame
    if shardSkinned or type(frame) ~= "table" or type(frame.CreateTexture) ~= "function" then return end
    shardSkinned = true
    local Theme = FS.Theme
    local flash = _G.ShardTransferImminentFrameGlowFrame
    if FS.HeldArt then
        local keep = flash and { [flash] = true } or nil
        FS.HeldArt.HoldButton(frame, keep)
        local nine = frame.NineSlice
        if type(nine) == "table" and nine.GetRegions then
            for _, region in ipairs({ nine:GetRegions() }) do FS.HeldArt.Hold(region) end
        end
    end
    if Theme.AddPanelChrome then
        Theme.AddPanelChrome(frame, { accent = Theme.COLOR_POWER, fillColor = Theme.COLOR_BG, glowAlpha = 0.35 })
    end
    if flash and flash.SetVertexColor then
        if flash.SetDesaturated then flash:SetDesaturated(true) end
        local c = Accent()
        flash:SetVertexColor(c[1], c[2], c[3], GlowAlpha(1))
    end
    local text = _G.ShardTransferImminentFrameText
    if text and Theme.ApplyMono and text.GetFont then
        local _, size = text:GetFont()
        Theme.ApplyMono(text, size or 12, Accent())
    end
    local arrow = _G.ShardTransferImminentMinimizeButton
    if arrow and Theme.SkinButton then pcall(Theme.SkinButton, arrow) end
    -- The pair hangs over the chat window in the LOW strata, right where our chat title bar and its keys are, and those took the
    -- click. The arrow folds the notice away and brings it back; a click on the notice opens the big Refresh Now popup.
    for _, piece in ipairs({ frame, arrow or false }) do
        if piece and piece.SetFrameStrata then pcall(piece.SetFrameStrata, piece, "HIGH") end
    end
end

-- Module power: the world refresh notice skin starts only with the Window skins switch on.
FS.PanelSkins.WhenSkinsOn(function()
    pcall(SkinShardNotice)
    if not shardSkinned then
        local shardWatch = CreateFrame("Frame")
        shardWatch:RegisterEvent("PLAYER_ENTERING_WORLD")
        shardWatch:RegisterEvent("ADDON_LOADED")
        shardWatch:SetScript("OnEvent", function(self)
            pcall(SkinShardNotice)
            if shardSkinned then self:UnregisterAllEvents() end
        end)
    end
end)
