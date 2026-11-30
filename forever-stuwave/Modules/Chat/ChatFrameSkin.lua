-- Forever STUwave: ChatFrameSkin
-- Split out of the original Chat.lua (2026-09-23): SkinChatFrame, the
-- per-frame wiring for one ChatFrameN's backdrop, edit box and scroll
-- furniture. It calls only ChatCore, ChatTermBar, ChatTabs and ChatEditBox
-- exports, all of which load before it (see forever-stuwave.toc); it loads
-- before ChatSlashCommands.lua, whose Apply() is what calls SkinChatFrame.
-- Reads/writes the shared FS.Chat state table; see ChatCore.lua's header for
-- why cross-module names live there instead of as locals.

local _, FS = ...
local Chat = FS.Chat

local SkinPanel = FS.Theme.SkinPanel
local AddRoundedFill = FS.Theme.AddRoundedFill
local COLOR_POWER = FS.ControlKit and FS.ControlKit.HOT or FS.Theme.COLOR_POWER -- cyan accent; the mock's "neon border" color for chat

-- Texels the message container is grown past the chat frame on each side so
-- ascenders and descenders are not clipped. ElvUI uses 3; our panel padding is
-- 10, so the text still cannot reach the border.
local TEXT_BLEED = 3

-------------------------------------------------------------------------------
-- Message font size
-------------------------------------------------------------------------------

-- Player: "lets also default the chat to 14pt". Blizzard's own default is
-- CHAT_FRAME_DEFAULT_FONT_SIZE (18), and a chat-cache size of 0 means "use
-- that", so left alone each window wore 18. ForeverSTUwaveDB.chatFontSize
-- (account-wide: per-character saved variables are discarded on this beta
-- client) overrides it; /fschat size N sets it.
Chat.DEFAULT_FONT_SIZE = 14
Chat.MIN_FONT_SIZE = 10
Chat.MAX_FONT_SIZE = 24

-- The saved size, or nil when there is none. Validated rather than trusted
-- (saved variables can hold anything); a bad value reads as no value.
function Chat.SavedFontSize()
    local saved = type(ForeverSTUwaveDB) == "table" and ForeverSTUwaveDB.chatFontSize
    if type(saved) == "number" and saved >= Chat.MIN_FONT_SIZE
        and saved <= Chat.MAX_FONT_SIZE and saved == math.floor(saved) then
        return saved
    end
end

-- The wanted size: the saved one, else the default.
function Chat.FontSize()
    return Chat.SavedFontSize() or Chat.DEFAULT_FONT_SIZE
end

-- Blizzard's stock size, and what a chat-cache size of 0 (never set) means.
local STOCK_FONT_SIZE = 18
-- Built-in windows are ChatFrame1..10 and own a chat-cache slot; a temporary
-- window (whisper, tear-off) has id 11+ and none.
local MAX_CACHED_WINDOW_ID = 10

-- Puts one chat MESSAGE frame at the wanted size, keeping the face and flags it
-- already has. Only the message frame: the edit box and the tab strip have their
-- own fonts and are not touched. Goes through Blizzard's own
-- FCF_SetChatWindowFontSize, which also writes the chat-cache
-- (SetChatWindowSize) so Blizzard's font menu and the next
-- UPDATE_CHAT_WINDOWS agree with what is shown; without it the same two writes
-- are made by hand. Writes nothing when the frame AND the cache already match,
-- which is also what ends any event loop. Returns true when it wrote.
--
-- With no SAVED size, the default only goes onto a window that has never been
-- sized: its chat-cache size is 0 (unset) or the stock 18 (what
-- FCF_ResetChatWindow leaves). Any other cached size is a choice made in
-- Blizzard's font menu, which fires no event of its own, so the next
-- UPDATE_CHAT_WINDOWS would otherwise revert it on every login. A saved size
-- (`/fschat size N`) is explicit and is enforced on every window. Where the
-- cache cannot be read (a temporary window, or no API) the frame's own size
-- is judged instead. The first apply is PLAYER_LOGIN. The table guard below
-- only protects against a future caller that runs before the saved variables
-- exist (a write then could be the wrong size); no current caller does.
function Chat.ApplyFontSize(frame)
    if type(ForeverSTUwaveDB) ~= "table" then return false end
    if not frame or not frame.GetFont or not frame.SetFont then return false end
    local want = Chat.FontSize()
    local face, size, flags = frame:GetFont()
    if not face or not size then return false end

    local id = frame.GetID and frame:GetID()
    local cacheable = id and id >= 1 and id <= MAX_CACHED_WINDOW_ID
    local cached
    if cacheable and type(GetChatWindowInfo) == "function" then
        local ok, _, cacheSize = pcall(GetChatWindowInfo, id)
        if ok then cached = cacheSize end
    end

    if not Chat.SavedFontSize() then
        local current = cached or math.floor(size + 0.5)
        if current ~= 0 and current ~= STOCK_FONT_SIZE then return false end
    end
    if math.abs(size - want) < 0.01 and (cached == nil or cached == want) then
        return false
    end

    if type(FCF_SetChatWindowFontSize) == "function"
        and pcall(FCF_SetChatWindowFontSize, nil, frame, want) then
        return true
    end
    pcall(frame.SetFont, frame, face, want, flags)
    if cacheable and type(SetChatWindowSize) == "function" then
        pcall(SetChatWindowSize, id, want)
    end
    return true
end

function Chat.ApplyAllFontSizes()
    for _, frame in ipairs(Chat.skinnedChatFrames or {}) do
        Chat.ApplyFontSize(frame)
    end
end

-------------------------------------------------------------------------------
-- Background opacity
-------------------------------------------------------------------------------

-- The Chat page's Background opacity (chat.bgAlpha, percent): the alpha of the panel's dark fill only. The text, the
-- tab strip, the term bar and the border keep their own alphas. 85 is today's fill (COLOR_TERM_BG's alpha), so an
-- untouched profile paints exactly what it did before.
Chat.BG = {
    key = "chat.bgAlpha", min = 0, max = 100, step = 1,
    default = math.floor(Chat.COLOR_TERM_BG[4] * 100 + 0.5),
}

-- The fill's alpha for the setting now; the colour's own alpha for the default or anything that is not a number.
local function BackgroundAlpha()
    local value
    if FS.Config and FS.Config.Get then
        local ok, stored = pcall(FS.Config.Get, Chat.BG.key)
        if ok then value = stored end
    end
    if type(value) ~= "number" or value ~= value or value == Chat.BG.default then return Chat.COLOR_TERM_BG[4] end
    return math.max(Chat.BG.min, math.min(Chat.BG.max, value)) / 100
end

-- Paints every skinned window's fill at the alpha now. Out of combat or in it: the backdrop is our own frame.
function Chat.ApplyBackground()
    local color = Chat.COLOR_TERM_BG
    local alpha = BackgroundAlpha()
    for _, frame in ipairs(Chat.skinnedChatFrames or {}) do
        local fill = frame.fsBackdropFill
        if fill and fill.SetVertexColor then fill:SetVertexColor(color[1], color[2], color[3], alpha) end
    end
end

if FS.Config and FS.Config.RegisterDefault then
    FS.Config.RegisterDefault(Chat.BG.key, Chat.BG.default)
    FS.Config.OnChange(Chat.BG.key, Chat.ApplyBackground)
end

-- The windows are skinned before the saved settings are readable: paint the fill again at login. Made at this addon's
-- ADDON_LOADED, and only while the Chat switch is on, so an off module listens for nothing.
local function WatchBackground()
    local backgroundWatcher = CreateFrame("Frame")
    backgroundWatcher:RegisterEvent("PLAYER_LOGIN")
    backgroundWatcher:SetScript("OnEvent", function() Chat.ApplyBackground() end)
end
local MS = FS.ModuleSwitch
if MS then MS.WhenOn("m.chat", WatchBackground) else WatchBackground() end

-- The fill texture of a backdrop skinned by Theme.SkinPanel: the first region of the chrome it returns.
local function FillOf(chrome)
    if type(chrome) ~= "table" then return nil end
    local want = FS.Theme.SLICE_FILL_TEXTURE
    for _, region in ipairs(chrome) do
        if want and region.GetTexture and region:GetTexture() == want then return region end
    end
    return chrome[1]
end

-------------------------------------------------------------------------------
-- Frame backdrop
-------------------------------------------------------------------------------

-- Backdrop + edit box for one ChatFrameN. Guarded by frame.fsChatSkin so
-- re-applying never stacks a second set of chrome textures. Tabs are not this
-- function's business any more: the terminal draws ONE strip for the whole
-- dock (BuildTermTabs), rather than one treatment per chat frame.
-- Seats the message container (see SkinChatFrame) and makes its height a
-- whole number of lines.
--
-- Player screenshot 2026-11-10: the top message showed only its lower half,
-- sliced flat just under the tab strip. Messages stack up from the container's
-- bottom, so whatever height is left over above the last whole line shows a
-- partial line cut through the middle. The container keeps its bottom bleed and
-- takes floor(height / line) lines, so the top edge always falls between two
-- lines. A line is the font size plus the frame's spacing (measured live: 14pt
-- at this UI scale pitches 21.75px, which is 14 units with no spacing).
-- Falls back to the plain bleed on both edges when either number is missing.
function Chat.SnapTextHost(frame)
    local host = frame and frame.fsTextHost
    if not host then return end
    host:ClearAllPoints()
    host:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", -TEXT_BLEED, -TEXT_BLEED)
    host:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", TEXT_BLEED, -TEXT_BLEED)

    local height = frame.GetHeight and frame:GetHeight()
    local size = frame.GetFont and select(2, frame:GetFont())
    local spacing = frame.GetSpacing and frame:GetSpacing() or 0
    local line = (type(size) == "number" and size or 0) + (type(spacing) == "number" and spacing or 0)
    if type(height) == "number" and height > 0 and line > 0 then
        host:SetHeight(math.max(1, math.floor((height + TEXT_BLEED * 2) / line)) * line)
    else
        host:SetPoint("TOPLEFT", frame, "TOPLEFT", -TEXT_BLEED, TEXT_BLEED)
    end
end

function Chat.SkinChatFrame(frame, index)
    if not frame or frame.fsChatSkin then return end

    -- Strip the chat frame's OWN art first. This is what was still hanging
    -- outside the panel after the scroll furniture was seated -- `/fschat
    -- spill` named them: a 581x320 background, two 8x8 corners and a 16x312
    -- right edge, all regions of ChatFrame1 itself, drawing at alpha 0.16 and
    -- reaching 5 to 9 units past the border.
    --
    -- They were missed because every previous pass looked at CHILD FRAMES.
    -- These are plain texture regions on the chat frame, with no name and no
    -- child to find them by, and 0.16 alpha is faint enough to read as a
    -- shadow rather than as Blizzard art nobody removed. ElvUI just calls
    -- frame:StripTextures() here for the same reason.
    --
    -- Safe before our own chrome goes on: everything we add lives on the
    -- backdrop CHILD or on the edit box, never on the chat frame's own
    -- regions, and StripBlizzardChrome's re-strip pass only re-hides what it
    -- hid the first time.
    if FS.Theme.StripBlizzardChrome then pcall(FS.Theme.StripBlizzardChrome, frame) end


    -- Give the message text room for its ascenders and descenders.
    --
    -- Player: "If the first line of chat has letters that go below the base
    -- like a g it gets cut off", and then the same at the top. Measured: the
    -- cut sits exactly at ChatFrame1's bottom edge, and the glyphs are flush
    -- to both ends.
    --
    -- The text is NOT drawn on the chat frame. It lives in FontStringContainer
    -- -- the anonymous 564x311 child that the frame walk kept turning up --
    -- and that container is sized EXACTLY to the chat frame, so a descender
    -- has nowhere to go and is clipped at the container's own edge.
    --
    -- Hence none of the obvious levers move it: growing the frame moves the
    -- container with it, SetClipsChildren(false) does not apply, and extra
    -- line spacing just spaces lines that are still flush. All three were
    -- tried on the live client and all three changed nothing.
    --
    -- Taken from ElvUI, which grows the container past the frame on every side
    -- (Chat.lua: FontStringContainer:SetPoint('TOPLEFT', -3, 3) and
    -- ('BOTTOMRIGHT', 3, -3)). The 3px lands inside our 10px panel padding, so
    -- the text still cannot reach the border.
    local textHost = frame.FontStringContainer
    if not textHost and frame.GetChildren then
        -- Feature-detected: the field is not guaranteed on this client, and
        -- the container is anonymous here, so fall back to the first child --
        -- which is what the walk showed it to be.
        local first = select(1, frame:GetChildren())
        if first and first.GetObjectType and first:GetObjectType() == "Frame" then
            textHost = first
        end
    end
    if textHost then
        frame.fsTextHost = textHost
        Chat.SnapTextHost(frame)
        -- Re-snap whenever the line height or the window height moves: a font
        -- size change (every path, FCF_SetChatWindowFontSize included, ends in
        -- SetFont) or a resize, maximise and restore.
        if type(hooksecurefunc) == "function" and frame.SetFont then
            hooksecurefunc(frame, "SetFont", Chat.SnapTextHost)
        end
        if frame.HookScript then
            frame:HookScript("OnSizeChanged", Chat.SnapTextHost)
        end
    end

    -- The chrome used to be drawn ON the ChatFrame itself, which put the border
    -- flush against the message text and let lines run under the term bar. WoW
    -- gives no way to inset a ChatFrame's text area, so instead the skin moves
    -- to a BACKDROP frame anchored OUTSIDE the chat frame: the border sits
    -- further out by exactly the padding we want, and the top inset reserves
    -- room for the term bar so messages never reach it.
    --
    -- Mockup: .termbody padding 6px 10px, .termbar its own row above it.
    local backdrop = CreateFrame("Frame", nil, Chat.termPanel)
    Chat.AnchorBackdrop(frame, backdrop)
    -- Behind the text, which lives on the chat frame itself.
    backdrop:SetFrameLevel(Chat.termPanel:GetFrameLevel() + Chat.LEVEL_BACKDROP)
    frame.fsBackdrop = backdrop

    if SkinPanel then
        -- The iron plates carry their own colours (the plate's line colour for the stroke, no glow), not the power colour the
        -- Synthwave terminal borrows for its neon edge.
        local iron = Chat.IsIron()
        -- A theme that asks for it (Fire: its power colour is a yellow, its line the orange of every other plate) draws the chat's
        -- border in its line colour too.
        local look = FS.Theme.look
        local line = iron or (look and look.chatEdge == "line")
        local edge = line and FS.Theme.COLOR_BORDER or COLOR_POWER
        local chrome = SkinPanel(backdrop, {
            -- Our own frame, built empty a few lines up: there is no Blizzard
            -- art on it to strip, and it draws its own scanline and term bar
            -- below, so both are off here.
            strip = false,
            scanline = false,
            fillColor = Chat.COLOR_TERM_BG,
            borderColor = edge,
            radius = FS.Theme.SLICE_MARGIN,
            borderThickness = 1,
            glowSize = 6,
            glowAlpha = iron and 0 or 0.3,
            kind = "chat",
            bg = "chat",
        })
        frame.fsBackdropFill = FillOf(chrome)

        -- Faint inner cyan tint layered on top of the near-black terminal
        -- fill, matching the mock's .term inner wash; same chamfer as the
        -- SkinPanel slice above (Theme.SLICE_MARGIN: 6 cut, 5 round), so the wash doesn't poke
        -- past its TOP-LEFT / BOTTOM-RIGHT cut corners.
        if AddRoundedFill then
            AddRoundedFill(backdrop, { edge[1], edge[2], edge[3], 0.04 }, FS.Theme.SLICE_MARGIN, "chat")
        end
    end

    -- Built once for the whole dock rather than per frame, and deliberately NOT
    -- gated on index 1 any more: the chrome has to exist regardless of which
    -- window happens to be skinned first, and it seats itself onto the selected
    -- one below.
    Chat.BuildTermBar()
    Chat.BuildTermTabs()
    Chat.BuildSocialTab()
    Chat.SkinTitleButtons()
    Chat.ApplyDockState()

    Chat.AddChatScanline(backdrop)

    -- Message body stays on Blizzard's default readable font FACE per the
    -- CLAUDE.md convention; SetFont(Mononoki) also fails on this frame's message
    -- fontstrings on this client, so forcing it would just hit the fallback.
    -- Only the SIZE is ours (Chat.ApplyFontSize, applied from PLAYER_LOGIN and
    -- the late-window path in ChatSlashCommands.lua, not while skinning).

    local editBox = _G["ChatFrame" .. index .. "EditBox"]
    Chat.HideBlizzardEditBoxArt(index)
    Chat.StyleEditBox(editBox)
    Chat.SeatEditBox(editBox, backdrop)
    Chat.HookEditBoxFocusGlow(editBox)
    Chat.ApplyEditBoxArrowKeys(editBox)
    Chat.SeatPrompt(editBox)

    Chat.SkinScrollButtons(index)

    -- Register the window. This table was declared and never filled, so both
    -- loops over it did nothing at all -- harmless while every backdrop was a
    -- child of its own chat frame and inherited that frame's visibility, and
    -- the moment the backdrops moved into the terminal it meant all ten drew
    -- at once. An empty table is a silent no-op, which is why a loop that had
    -- never run looked like working code.
    Chat.skinnedChatFrames[#Chat.skinnedChatFrames + 1] = frame
    Chat.ApplyBackground()

    frame.fsChatSkin = true
    Chat.SkinChatScrollBar(frame)
end
