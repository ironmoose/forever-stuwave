-- Forever STUwave: ChatCore
-- Split out of the original Chat.lua (2026-09-23): the chat terminal's shared
-- namespace, frame-level/geometry constants, the FS.Chat state table every
-- other Chat* module reads and writes, and the functions that seat the
-- terminal chrome onto whichever chat window is currently selected
-- (DockedChatFrames, ActiveChatFrame, DockAnchorFrame, AnchorBackdrop,
-- SeatTerminalChrome).
--
-- FS.Chat IS THE FIX for a problem the single-file version solved with
-- forward-declared locals: a Lua local is invisible outside the file that
-- declares it, so a name one module defines and another module's closure
-- needs (DockedChatFrames, SeatScrollFurniture, ApplyWindowState,
-- ToggleWindowState, and every piece of shared UI state) cannot be a plain
-- local once the terminal is split across files. Every such name lives on
-- this table instead, assigned by whichever module owns it, and read back
-- through the table AT CALL TIME by everyone else -- never captured into a
-- consumer's own local -- so load order and definition order stop mattering.
-- ChatCore loads first (see forever-stuwave.toc) and owns this table's
-- creation, but ownership of individual fields is spread across every
-- Chat* module; see each module's own header for what it assigns.

local _, FS = ...
FS.Chat = FS.Chat or {}
local Chat = FS.Chat

-- Module power (Core/ModuleSwitch.lua). With the Chat switch off nothing of this module is built, hooked or listened for:
-- the game's own chat windows, tabs, edit boxes and message filters stay exactly as the game made them. Every entry point
-- another file can reach (the window state, the seat, the size, the line format, the commands) asks Chat.ModuleOff() first.
-- The tables and functions stay defined, so a reader that asks (the Chat page, the layout editor, the console key) gets an
-- answer and no error. Before this addon's ADDON_LOADED the switch is not known yet and reads as on.
local MS = FS.ModuleSwitch
function Chat.ModuleOff()
    return MS ~= nil and not MS.On("m.chat")
end

-------------------------------------------------------------------------------
-- Theme (shared chrome + palette; see Theme.lua for signatures)
-------------------------------------------------------------------------------

-------------------------------------------------------------------------------
-- Frame-level and geometry constants
--
-- Exported onto Chat.* wherever another module also needs them; every other
-- Chat* module reads those through the table (Chat.PAD_TOP, Chat.LEVEL_DOCK,
-- and so on) rather than aliasing them into a local of its own, for the same
-- reason the state table exists: this file's own locals are invisible
-- elsewhere.
-------------------------------------------------------------------------------

local MAX_CHAT_FRAMES = 10
Chat.MAX_CHAT_FRAMES = MAX_CHAT_FRAMES

-- Mockup .termbody padding is 6px 10px; the top additionally clears .termbar so
-- message lines never run underneath it, and the bottom clears the edit box.
local PAD_X = 10
-- Term bar (14) + tab strip (15) + a little breathing room. The strip lives
-- in this band ABOVE ChatFrame1, so adding it never resizes Blizzard's
-- message area.
-- The edit box sits INSIDE the terminal (the player's call), so the bottom padding
-- has to reserve its full height plus a little breathing room -- otherwise the
-- message text runs underneath it.
local EDITBOX_HEIGHT = 20
local EDITBOX_MARGIN = 4
local PAD_BOTTOM = EDITBOX_HEIGHT + EDITBOX_MARGIN * 2
Chat.EDITBOX_HEIGHT = EDITBOX_HEIGHT
Chat.EDITBOX_MARGIN = EDITBOX_MARGIN

-- Mock's .term shell background (#07031a), distinct from the shared
-- Theme.COLOR_BG (dark violet) used elsewhere in the addon; kept local here
-- rather than added to Theme.lua, which is outside this pass's file surface.
-- A picked theme binds it to its bar track (rgb in place at the swap, the .85 alpha kept); Synthwave keeps #07031a.
local function Bind(t, token)
    local T = FS.Theme
    if T and type(T.bound) == "table" and type(T.Bind) == "function" then return T.Bind(t, token) end
    return t
end
local COLOR_TERM_BG = Bind({ 0.027, 0.012, 0.102, 0.85 }, "COLOR_BAR_TRACK")
Chat.COLOR_TERM_BG = COLOR_TERM_BG

-- Mock's .termbar green status dot; a decorative one-off with no other
-- consumer, so (per Theme.lua's own convention for non-canonical values)
-- kept local instead of promoted to a shared design token. It is the terminal's neon (the maximise button, the friends tab's
-- lines, count and glow), the same green as the caret health token, so a picked theme binds it there.
local COLOR_TERM_GREEN = Bind({ 0.22, 1, 0.08, 1 }, "COLOR_CARET_HEALTH")
Chat.COLOR_TERM_GREEN = COLOR_TERM_GREEN

-- Existing shipped asset (see UnitFrames.lua's identical local declaration):
-- a radial soft-glow blob, ADD blend, full white with a cosine falloff. Used
-- here for the termbar status dots so "dot" and "glow" are one texture.
local GLOW_ROUND_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\glow_round.tga"
Chat.GLOW_ROUND_TEXTURE = GLOW_ROUND_TEXTURE

-- Existing shipped asset (see Minimap.lua's identical local declaration for
-- its own scanline overlay): a 4x4 tiling texture, one dark row over
-- transparent. SCANLINE_ALPHA is lower than 1 so the baked .30 row alpha
-- reads as a subtle scrim over the message area rather than a heavy stripe.
local SCANLINE_TEXTURE = "Interface\\AddOns\\forever-stuwave\\Media\\Textures\\scanline.tga"
local SCANLINE_ALPHA = 0.4
local SCANLINE_TILE_PX = 4
-- A decorative alpha through the theme (zero when its effect is off); Synthwave answers the value unchanged.
function Chat.FxA(name, a)
    local T = FS.Theme
    if T and T.FxA then return T.FxA(name, a) end
    return a
end
-- A glow alpha through the theme's glow strength (Shades draws a third of it); Synthwave answers the value unchanged.
function Chat.GlowA(a)
    local T = FS.Theme
    if T and T.GlowScaled then return T.GlowScaled(a) end
    return a
end
-- The social tab's neon raster (a scanline drawn lit): Minimalist keeps none, and Shades, which draws its scanlines thin, draws it
-- at that strength; every other theme answers the value unchanged, so its tab is as it always was.
function Chat.RasterA(a)
    local T = FS.Theme
    if T and T.minimal then return 0 end
    if T and T.fx and T.fx.glowScale and T.FxA then return T.FxA("scan", a) end
    return a
end
Chat.SCANLINE_TEXTURE = SCANLINE_TEXTURE
Chat.SCANLINE_ALPHA = SCANLINE_ALPHA
Chat.SCANLINE_TILE_PX = SCANLINE_TILE_PX

-- 14pt glyphs plus 4px above and below. The strip was 15 tall for a 9pt label
-- and had to grow with the font, or the pills clip.
local TAB_FONT_SIZE    = 14
local TAB_PAD_Y        = 4
local TERM_TABS_HEIGHT = TAB_FONT_SIZE + TAB_PAD_Y * 2
Chat.TAB_FONT_SIZE = TAB_FONT_SIZE
Chat.TERM_TABS_HEIGHT = TERM_TABS_HEIGHT

-- The title bar matches the tab strip rather than keeping its old 14. Two
-- stacked bands of different heights read as a mistake, and the tabs are the
-- one that has to be tall enough for their font -- so the title follows them.
local TERM_BAR_HEIGHT  = TERM_TABS_HEIGHT
Chat.TERM_BAR_HEIGHT = TERM_BAR_HEIGHT

-- Term bar + tab strip + PAD_X. The last term is the fix for "the height of
-- the actual chat logs needs some padding at the top. You have it going ALL
-- the way to teh cyan line" -- the band used to clear the chrome and stop, so
-- the first message sat flush against the tab strip's rule while the left and
-- right sides had 10px. Derived, not a magic number, so changing the font or
-- the strip height keeps the padding.
local PAD_TOP = TERM_BAR_HEIGHT + TERM_TABS_HEIGHT + PAD_X
Chat.PAD_TOP = PAD_TOP
Chat.PAD_X = PAD_X

-- Collapsed height of the panel: the term bar and nothing else.
local MIN_PANEL_EXTRA = 2

-- How far inside the panel's edge the term bar and the tab strip are seated. 1 px (the stroke) on every theme but the two iron
-- ones, whose plates draw a second frame line 3 px in (Core/ThemeMaterials.lua): there the rows start right inside that line,
-- so no tab or rule runs over it. The iron inset is 4 physical pixels, so it is measured in `frame`'s own units (the pieces are
-- baked, one texel per pixel at any UI scale). Read when the chrome is seated, never at file scope (the theme is applied at
-- ADDON_LOADED).
local CHROME_INSET = 1
local function ChromeInset(frame)
    local M = FS.ThemeMaterials
    if M and M.IsIron and M.IsIron() and M.IronInset then return M.IronInset(frame) end
    return CHROME_INSET
end
Chat.ChromeInset = ChromeInset
-- The alpha of the iron plates' own lines (the inner frame line and the console's inner lines): the rules and tab edges of the
-- terminal wear the same.
Chat.IRON_LINE_ALPHA = 0.9

-- Whether the iron plate is worn (see ChromeInset): the tab strip, the title row, the prompt and the corners take its lines.
function Chat.IsIron()
    local M = FS.ThemeMaterials
    return (M and M.IsIron and M.IsIron()) and true or false
end

-------------------------------------------------------------------------------
-- Draw order inside the terminal
--
-- These are OFFSETS from termPanel:GetFrameLevel(), not absolute levels.
-- Measured in game 2026-09-22: a child's level is clamped UP to its parent's,
-- so in the max state (container level 200, via the clamp) an absolute
-- LEVEL_BACKDROP of 1 read back as 200 -- our own fill landed above our own
-- chrome and chat text instead of below them. Every call site adds its
-- constant to the container's current level instead.
-------------------------------------------------------------------------------

local LEVEL_DOCK = 0         -- GeneralDockManager and its tabs, at the container's own level
-- 2 and not 1: measured in game in the max state, GeneralDockManager sits at
-- LEVEL_DOCK (the container's own level) and Blizzard re-levels its own dock
-- tabs to dockmgr+1 -- which lands exactly on a LEVEL_BACKDROP of 1, tying the
-- fill with the tabs. A tie is resolved by an engine rule we do not control,
-- and 3 of ChatFrame1Tab's 11 regions still showed through at that tie. 2
-- clears the tabs' dockmgr+1 outright instead of depending on the tie.
local LEVEL_BACKDROP = 2     -- the panel's fill, border and glow
local LEVEL_CHAT = 5         -- Blizzard's message frames, above the fill
local LEVEL_CHROME = 12      -- term bar, tab strip, edit box, prompt
Chat.LEVEL_DOCK = LEVEL_DOCK
Chat.LEVEL_BACKDROP = LEVEL_BACKDROP
Chat.LEVEL_CHAT = LEVEL_CHAT
Chat.LEVEL_CHROME = LEVEL_CHROME

-------------------------------------------------------------------------------
-- Shared mutable UI state
--
-- Every Chat* module reads and writes these through Chat.* directly -- never
-- into a local of its own -- because they are ASSIGNED at runtime (inside
-- Build/Apply functions called well after every file has finished loading),
-- not at file-load time, so a local captured at another module's file-top
-- would freeze on whatever this table held at that module's load, almost
-- always nil. A plain field access always sees the current value.
-------------------------------------------------------------------------------

Chat.skinnedChatFrames = {} -- every chat window skinned, docked or torn off
Chat.activeChatFrame = nil  -- which docked window is actually up (see ActiveChatFrame below)
Chat.windowState = "normal" -- "normal", "min" or "max"; persisted across reloads
Chat.termTabs = nil         -- the tab strip Frame (ChatTabs.BuildTermTabs)
Chat.socialTab = nil        -- the social tab Button (ChatTabs.BuildSocialTab)
Chat.termBar = nil          -- the term bar Frame (ChatTermBar.BuildTermBar)
Chat.minimiseButton = nil   -- term bar lamp (ChatTermBar.BuildTermBar)
Chat.maximiseButton = nil   -- term bar lamp (ChatTermBar.BuildTermBar)

-- The docked tab selected last session, and whether to force the comms tab, read ONCE from the saved table.
--
-- The saved table does not exist while the files load: the client hands ForeverSTUwaveDB over at this addon's ADDON_LOADED,
-- after every file ran, so a read at file scope is always nil (the tab was never restored and comms was forced at every
-- login). The read happens when Chat.ApplyDockState first runs (TakeSavedSelection, called at its top), which is after
-- the table arrived and BEFORE that same function saves the current selection back over the key: that save would
-- otherwise overwrite last session's value with Blizzard's login default (usually tab 1).
--
-- Chat.pendingSelectedTab is consumed and cleared by ApplyDockState's restore branch; nil means there was nothing to
-- restore or it already happened. Chat.pendingDefaultComms is the interim default (force the comms tab at login when no
-- tab was ever saved; a saved choice wins), consumed by ApplyDockState's one-shot block the same way.
Chat.pendingSelectedTab = nil
Chat.pendingDefaultComms = false
local selectionTaken = false
function Chat.TakeSavedSelection()
    if selectionTaken then return end
    selectionTaken = true
    local db = ForeverSTUwaveDB
    local saved = type(db) == "table" and db.chatSelectedTab or nil
    Chat.pendingSelectedTab = saved
    Chat.pendingDefaultComms = not saved
end

-------------------------------------------------------------------------------
-- THE CHAT TERMINAL COMPONENT.
--
-- One frame that owns every piece of chat: the backdrops, the term bar, the
-- tab strip, the social tab, the edit boxes, the prompt, and the Blizzard chat
-- windows and tabs themselves. The player's design: "like 'component chat
-- terminal' holds all things chat".
--
-- It exists because z-order was being maintained by hand in four places. The
-- pieces lived under three different parents -- UIParent for the chrome, the
-- chat frame for its backdrop, Blizzard's dock for the tabs -- so raising the
-- panel meant finding each one and setting its strata, and any piece missed
-- stayed behind. Inheritance does not help there: a frame that has had its own
-- strata set ignores its parent's.
--
-- Inside ONE container, strata is set once on the container and ordering
-- within it is done with frame LEVELS, which is what levels are for. That is
-- also how ElvUI does it (chat:SetParent(LeftChatPanel), the tabs with it, and
-- GeneralDockManager too).
--
-- Full-screen and mouse-transparent: it is a z-order and ownership container,
-- not a visible panel, and it must not eat clicks meant for the world.
-------------------------------------------------------------------------------

-- Made at this addon's ADDON_LOADED, and only while the Chat switch is on (see Chat.ModuleOff above): with it off there is no
-- terminal, Chat.termPanel and FS.chatTerminal stay nil, and nothing is reparented onto it.
local termPanel
function Chat.BuildTerminal()
    if termPanel then return termPanel end
    termPanel = CreateFrame("Frame", "ForeverSTUwaveChatTerminal", UIParent)
    termPanel:SetAllPoints(UIParent)
    termPanel:SetFrameStrata("LOW")
    termPanel:EnableMouse(false)
    Chat.termPanel = termPanel
    FS.chatTerminal = termPanel
    return termPanel
end
if MS then MS.WhenOn("m.chat", Chat.BuildTerminal) else Chat.BuildTerminal() end

-------------------------------------------------------------------------------
-- Shared line restyle point
--
-- ChatFormat restyles finished lines (channel tags, the speaker, the body
-- colour). This used to REPLACE frame.AddMessage with a Lua wrapper, and that
-- broke battlegrounds (2026-11-05): an addon-written AddMessage taints every
-- Blizzard caller, and inside a PvP match Blizzard's own code then handles
-- secret chat values on a tainted path. The visible symptom was the
-- battleground join batcher ("8 players have joined the battle") failing to
-- clear its list and reprinting it every five seconds.
--
-- So AddMessage is never assigned. A hooksecurefunc post-hook sees each line
-- after Blizzard added it (Blizzard's call stays secure), and the line is
-- rewritten in the history through the frame's own TransformMessages, which
-- ScrollingMessageFrameSecureMixin provides for exactly this: called from
-- addon code it runs as if untainted, and only our predicate and transform
-- closures run tainted. A secret line is never read, compared or rewritten.
-------------------------------------------------------------------------------

local lineHooks = setmetatable({}, { __mode = "k" })
local transformWarned = false

-- Registers `transform(text, r, g, b, id, accessID, typeID, event) -> text[, r, g, b]`
-- to run on every plain line added to `frame`. Several transforms on one frame
-- run in registration order, each on the previous one's result.
function Chat.WrapAddMessage(frame, transform)
    if not frame or type(transform) ~= "function" then return end
    if type(hooksecurefunc) ~= "function" or type(frame.AddMessage) ~= "function" then return end

    local entry = lineHooks[frame]
    if not entry then
        entry = { transforms = {} }
        lineHooks[frame] = entry
        hooksecurefunc(frame, "AddMessage", function(self, text, r, g, b, ...)
            if type(text) ~= "string" or FS.IsSecret(text) then return end
            if FS.IsSecret(r) or FS.IsSecret(g) or FS.IsSecret(b) then return end
            local out, nr, ng, nb = text, r, g, b
            for _, fn in ipairs(entry.transforms) do
                -- pcall each transform: a throwing one leaves the line as it was.
                local ok, t2, r2, g2, b2 = pcall(fn, out, nr, ng, nb, ...)
                if ok and type(t2) == "string" then
                    out = t2
                    if type(r2) == "number" and type(g2) == "number" and type(b2) == "number" then
                        nr, ng, nb = r2, g2, b2
                    end
                end
            end
            if out == text and nr == r and ng == g and nb == b then return end
            if type(self.TransformMessages) ~= "function" then return end
            -- Only lines still holding the untouched text match: earlier copies
            -- were rewritten when they arrived, so nothing is restyled twice.
            local function Match(message)
                if FS.IsSecret(message) then return false end
                return message == text
            end
            local function Rewrite(_, _, _, _, ...)
                return out, nr, ng, nb, ...
            end
            local ok = pcall(self.TransformMessages, self, Match, Rewrite)
            if not ok and not transformWarned then
                transformWarned = true
                if FS.LogDegradeOnce then
                    FS.LogDegradeOnce("chat_transform", "|cffff4488Forever STUwave|r: chat restyle unavailable, lines keep the stock look")
                end
            end
        end)
    end

    entry.transforms[#entry.transforms + 1] = transform
end

-------------------------------------------------------------------------------
-- Docked-frame queries
-------------------------------------------------------------------------------

-- The docked frames, in dock order, so our strip matches the order the player
-- actually arranged. Falls back to a shown-frame scan on a client where the
-- dock helpers are missing.
function Chat.DockedChatFrames()
    if type(FCFDock_GetChatFrames) == "function" and GeneralDockManager then
        local ok, frames = pcall(FCFDock_GetChatFrames, GeneralDockManager)
        if ok and type(frames) == "table" and #frames > 0 then
            return frames
        end
    end

    local list = {}
    for i = 1, Chat.MAX_CHAT_FRAMES do
        local frame = _G["ChatFrame" .. i]
        if not frame then break end
        if frame.IsShown and frame:IsShown() then
            list[#list + 1] = frame
        end
    end
    return list
end

-- Which docked window is actually up.
--
-- NOT SELECTED_CHAT_FRAME. Measured 2026-09-22: after switching to the Combat
-- Log that global still read ChatFrame1, while ChatFrame1 was shown=false and
-- ChatFrame2 shown=true. Trusting it is what left the chrome seated on the
-- hidden window and the active pill stuck on "general" after a swap.
-- Visibility is the state the dock actually maintains, so read that.
function Chat.ActiveChatFrame()
    for _, cf in ipairs(Chat.DockedChatFrames()) do
        if cf.IsShown and cf:IsShown() then return cf end
    end
    return Chat.activeChatFrame or SELECTED_CHAT_FRAME or ChatFrame1
end

-- The window the whole dock is sized from. Docked chat frames are NOT all the
-- same height on this client: measured 2026-09-22, ChatFrame1 is 310.8 and
-- ChatFrame2 (Combat Log) is 286.8, sharing a bottom edge and differing by 24
-- at the top. Anchoring each backdrop to its own frame therefore made the
-- panel visibly change height as you switched tabs, which is what the player saw
-- ("fix the combat tab so the bg stays the same height").
--
-- ChatFrame1 is the dock's primary and keeps a valid rect even while hidden
-- (measured: shown=false with top/bottom intact), so it can be the reference
-- for every docked window regardless of which one is up.
function Chat.DockAnchorFrame()
    return ChatFrame1
end

-- Anchors one window's backdrop. DOCKED windows all measure from the dock
-- anchor so the panel is the same rect whichever tab is selected; a torn-off
-- or undocked window has no dock to match and measures from itself.
function Chat.AnchorBackdrop(frame, backdrop)
    backdrop = backdrop or (frame and frame.fsBackdrop)
    if not (frame and backdrop) then return end

    local reference = Chat.DockAnchorFrame()
    local docked = false
    for _, cf in ipairs(Chat.DockedChatFrames()) do
        if cf == frame then docked = true break end
    end
    if not (docked and reference) then reference = frame end

    backdrop:ClearAllPoints()
    backdrop:SetPoint("TOPLEFT", reference, "TOPLEFT", -PAD_X, PAD_TOP)

    -- Minimised: the panel sits at the bottom of the screen, so collapsing
    -- toward the BOTTOM leaves the term bar where the chat was, rather than
    -- stranding it up where the panel's top edge used to be. Player: "when it
    -- minimizes it goes from the bottom up to the top instead of from the top
    -- down to the bottom." Anchoring the bottom to the chat frame the way the
    -- normal case does would keep the panel full height, because a hidden
    -- frame still reports the rect it had -- so the bottom is anchored to the
    -- reference instead, the same fixed offsets the normal branch's
    -- BOTTOMRIGHT anchor uses.
    --
    -- ClearAllPoints first: the shared TOPLEFT set above applies to every
    -- state, and a frame anchored on both TOP and BOTTOM with an explicit
    -- height is over-constrained -- WoW ignores the height and stretches
    -- between the anchors instead, which would leave minimise doing nothing.
    if Chat.windowState == "min" then
        backdrop:ClearAllPoints()
        backdrop:SetPoint("BOTTOMLEFT", reference, "BOTTOMLEFT", -PAD_X, -PAD_BOTTOM)
        backdrop:SetPoint("BOTTOMRIGHT", reference, "BOTTOMRIGHT", PAD_X, -PAD_BOTTOM)
        backdrop:SetHeight(TERM_BAR_HEIGHT + (Chat.IsIron() and 2 * ChromeInset(backdrop) or MIN_PANEL_EXTRA))
        return
    end

    -- Clear any explicit height left over from the collapsed branch above.
    -- SetHeight(0) is WoW's way of saying "no fixed height, derive it from the
    -- anchors" -- without it the panel keeps the term-bar height for one more
    -- layout pass after being restored, which reads as a restore that only
    -- half worked and then fixes itself on the next toggle.
    backdrop:SetHeight(0)
    backdrop:SetPoint("BOTTOMRIGHT", reference, "BOTTOMRIGHT", PAD_X, -PAD_BOTTOM)
end

-- Puts the term bar and the tab strip onto whichever docked window is currently
-- showing. Both are children of UIParent, so this is the only thing that ties
-- them to a chat frame, and re-running it on every selection change is what
-- makes them survive a switch to the Combat Log.
--
-- They sit in the band the backdrop reserves ABOVE the chat frame (PAD_TOP), so
-- nothing here moves or resizes Blizzard's frame or its message area.
function Chat.SeatTerminalChrome(frame)
    if not termPanel then return end
    local target = frame or Chat.activeChatFrame or Chat.ActiveChatFrame()
    local backdrop = target and target.fsBackdrop
    if not backdrop then return end

    -- LEVELS ONLY. Everything here lives in the chat terminal container now,
    -- so they all share its strata and the level is what decides order.
    --
    -- This used to compute a strata one step above the backdrop's, because the
    -- pieces lived under different parents and the dock raises whichever chat
    -- window is selected -- a level computed from a hidden window's backdrop
    -- lost to the visible one's, and the tab glyphs came out sheared in half
    -- by the other panel's top edge. Inside one container that cannot happen:
    -- the chrome is above every chat frame by a fixed margin, whichever one
    -- the dock raises.
    local level = termPanel:GetFrameLevel() + LEVEL_CHROME

    -- The edit box rides with the chrome, not with the chat window.
    --
    -- Its ">" prompt is the terminal's, and it was being buried by the panel
    -- whenever the box did not have focus: the client only raises the edit box
    -- on focus, so an unfocused prompt loses the z fight to the backdrop.
    -- Player: "the > needs to be brougth forward in front of the chat cyan
    -- border bg regardless if it is active or not." Seating it here makes that
    -- true by construction, focused or not, rather than depending on what the
    -- client happens to raise.
    local editBox = target.GetName and _G[(target:GetName() or "") .. "EditBox"]

    -- The prompt host rides with the chrome too, for the same reason the edit
    -- box does: it has to clear the backdrop whichever window the dock raises.
    local promptHost = editBox and editBox.fsChatPromptHost

    for _, chrome in ipairs({ Chat.termBar, Chat.termTabs, editBox, promptHost }) do
        if chrome then
            -- SetParent, every pass: Blizzard re-parents its edit box on dock
            -- changes, and a piece that has wandered out of the container is
            -- back to carrying its own strata.
            if chrome:GetParent() ~= termPanel then chrome:SetParent(termPanel) end
            if chrome.SetFrameLevel then chrome:SetFrameLevel(level) end
        end
    end

    -- Minimised, the term bar IS the collapsed panel, unless the console's Chat key is on screen: that key opens
    -- and closes the chat, so a minimised chat then draws nothing at all (playtest 2026-11-05).
    local key = _G.FSConsoleKeychat
    local gone = Chat.windowState == "min" and type(key) == "table" and type(key.IsVisible) == "function"
        and key:IsVisible() == true
    if backdrop.SetAlpha then backdrop:SetAlpha(gone and 0 or 1) end
    local inset = ChromeInset(backdrop)
    if Chat.termBar then
        Chat.termBar:ClearAllPoints()
        Chat.termBar:SetPoint("TOPLEFT", backdrop, "TOPLEFT", inset, -inset)
        Chat.termBar:SetPoint("TOPRIGHT", backdrop, "TOPRIGHT", -inset, -inset)
        Chat.termBar:SetShown(not gone)
    end

    -- Minimised collapses the panel down to the term bar alone, so the tab
    -- strip, the edit box and the prompt host all hide here. This is the
    -- single place that rule lives: ApplyDockState (which calls this) has
    -- five call sites plus the dock and tab-selection event hooks, and only
    -- one caller used to re-hide this chrome afterward, so a reload that
    -- restored "min" state still showed the strip the moment any other
    -- caller ran.
    local minimised = (Chat.windowState == "min")

    if Chat.termTabs then
        Chat.termTabs:ClearAllPoints()
        Chat.termTabs:SetPoint("TOPLEFT", backdrop, "TOPLEFT", inset, -(TERM_BAR_HEIGHT + inset))
        Chat.termTabs:SetPoint("TOPRIGHT", backdrop, "TOPRIGHT", -inset, -(TERM_BAR_HEIGHT + inset))
        Chat.termTabs:SetShown(not minimised)
    end

    if editBox then editBox:SetShown(not minimised) end
    if promptHost then promptHost:SetShown(not minimised) end

    -- Diagnostic handle. These are locals and the chrome's draw order is the
    -- thing most likely to be wrong about them, so expose enough to answer
    -- "what is actually on top" with a /dump instead of a redeploy.
    ForeverSTUwaveTermChrome = {
        bar = Chat.termBar, tabs = Chat.termTabs, backdrop = backdrop, target = target,
    }
end
