-- Forever STUwave: Gunsight HUD core (geometry root, anchor frames, piece registry).
--
-- The Gunsight HUD is the locked design in the design mockup: two vertical tapes either side of your character, info boxes
-- above them, a next-cast tile, soul shards, buff reminders, a DoT time axis on the enemy side,
-- proc posts and one horizon hairline. Later lanes build the pieces; THIS file
-- owns where they sit and how they switch on and off, so no lane re-derives a coordinate.
--
-- GEOMETRY. The mockup canvas is 2000 x 1125 image px and the design space is 2560 x 1440
-- (FS.Layout.DESIGN_W/H), so design = image * 1.28, and UI units = design * FS.Layout.Scale().
-- The character centre (the mockup's CX, CY) is the ROOT ORIGIN: the root frame is 0 x 0 and sits
-- (CX - W/2, -(CY - H/2)) * 1.28 = (-6.4, -86.4) design px from UIParent CENTER (Y up), plus a
-- saved nudge (/fsgun seat). Every anchor frame is a child of the root, seated by mockup image
-- coordinates, never by a hand-converted number. Nothing is positioned at file load (UIParent is
-- only 768 tall then); PLAYER_LOGIN and the FS.Layout rescale hook seat everything.
--
-- PIECES. Keys you, next, shard, buff, tgt, dot, prc, mybuffs (the party frames are not a piece: FS.PartyFrames
-- keeps their own switch, which works with the HUD off). RegisterPiece(key, {frame,
-- onShow, onHide}) hands a piece's frame to the registry; SetPiece(key, on, instant) fades it
-- (a 0.25 s Alpha AnimationGroup, never OnUpdate) and persists the state. The on/off state lives in
-- FS.Config (gunsight.enabled, gunsight.pieces.<key>), so it follows the active profile, and is
-- applied to a piece when it registers, or at init for pieces that registered before SavedVariables
-- existed. Only the seat stays in ForeverSTUwaveDB.gunsight. A PROTECTED piece frame is never
-- Show/Hidden or EnableMouse'd in combat (ADDON_ACTION_BLOCKED fires even inside a pcall): alpha
-- only, the rest reconciled on PLAYER_REGEN_ENABLED.
--
-- TARGET SIDE. Two areas (upper, lower) beside the target cast bar each hold one module id; the choice
-- is FS.Config (gunsight.target.upper / .lower) and GunsightAreas.lua draws it.
--
-- MASTER SWITCH (gunsight.enabled) APPLIES LIVE to what is built. IsEnabled() is what the builders saw at
-- login (what exists); the switch itself is read again on every change (the config window, /fsgun, a
-- profile switch). Off hides the whole HUD (the root, which every piece hangs from) and announces
-- IsActive() == false, so GunsightTape hands the casts back to Stack A; on shows it again and announces
-- true. The root is the parent of a protected button (the target of target tag), so in combat only its
-- alpha moves and the Show or Hide is owed to PLAYER_REGEN_ENABLED; a switch-on that cannot show the root
-- yet stays inactive (Stack A keeps casting) until it can. What was never built (a Gunsight that was off at
-- login) and what was never drawn (the classic combat HUD of a Gunsight that was on) cannot be made live:
-- NeedsReload() names that, for the config row's prompt.
--
-- INERT, NOT JUST INVISIBLE. A HUD switched off in combat is faded, not hidden (the Hide is owed to
-- PLAYER_REGEN_ENABLED), so its mouse-enabled children stay live until then. The one secure child, the target of
-- target button, cannot be changed in combat: for the rest of that fight it stays clickable (an accepted gap; its
-- alpha is 0 with the root, and the real Hide at regen takes its mouse). Every INSECURE handler under the root must
-- do nothing while IsActive() is false (GunsightMyBuffs' tooltip does; a new OnEnter, OnClick or tooltip under the
-- root must too). ReleasePiece and ResumePiece stand a piece's frame down while the HUD is off and take it back;
-- nothing calls them since the party frames left the piece list.
--
-- Slash: /fsgun [on | off | seat <dx> <dy> | piece <key> on|off | outlines]. Public surface (all
-- FS.Gunsight.*): ui, Point, root, anchors, G, RegisterPiece, SetPiece, IsPieceOn, OnPieceChanged,
-- OnReady, IsEnabled, IsActive, OnActiveChanged, NeedsReload, ShowMode, WantShown, RefreshVisibility, SHOW_SETTING, FADE_SETTING, SetSeat, Reseat, CONFIG_ENABLED, PieceConfigKey,
-- AREA_IDS, AreaFamily, GetArea, SetArea, OnAreaChanged. ReleasePiece and ResumePiece are still defined, but nothing
-- calls them.

local addonName, FS = ...

FS.Gunsight = FS.Gunsight or {}
local Gunsight = FS.Gunsight

-------------------------------------------------------------------------------
-- Constants (mockup name in the comment; gunsight-harness.py re-reads every one from the HTML)
-------------------------------------------------------------------------------

local GRID = 1.28                                   -- design px per image px (2560 / 2000)
local U = 1 / GRID                                  -- the mockup's U: addon units to image px

local W, H, CX, CY = 2000, 1125, 995, 630           -- W, H, CX, CY: canvas and character centre
local TOP, BOT, FR_T, FR_B = 508, 752, 500, 760     -- TOP, BOT (scale), FR_T, FR_B (tape frame)
local TL = { x0 = 796, x1 = 826 }                   -- TL: your tape
local TR = { x0 = 1164, x1 = 1194 }                 -- TR: target tape
local BOXL = { x = 724, y = 424, w = 114, h = 56 }  -- BOXL: your info box
-- BOXR: target info box. The v2 mockup draws it 114 wide; it is 20 image px wider to the right (approved 2026-10-09,
-- the design mockup): the left edge, the tape and the cast tile stay put. BOXL is unchanged.
local BOXR = { x = 1152, y = 424, w = 134, h = 56 }
local LBRK = 836                                    -- LBRK: left proc post x
local RBRK = 2 * CX - LBRK                          -- RBRK: right proc post x
local DOT_AX, DOT_END = 1239, 1387                  -- DOT_AX: DoT axis, DOT_END: lane end
local LANE = { 1283, 1312, 1341, 1370 }             -- LANE: DoT lane x
local NXT_S, NXT_PAD = 56, 10                       -- NXT.s, the gap left of BOXL (addon units)
local SH_SC, SH_W, SH_H, SH_G = 4, 10, 18, 4        -- SH_SC, SH_W, SH_H, SH_G (addon units)
local SH_DROP = 6                                   -- SH_Y = FR_B + 6*U (addon units)
local BUFF_S, BUFF_GAP = 24, 8                      -- drawBuff bs, and its 8*U drop under the shards
local HZ_PAD_L, HZ_PAD_R = 2, 12                    -- horizon: TL.x1 + 2 ... DOT_AX - 12
local PROC_BASE, PROC_GROW, PROC_TICK = 16, 54, 7   -- drawProc: half = 16 + q*54, tick 7 long

local AREA = { x = 1213, w = 202, h = 128, upperY = 500, lowerY = 632 }   -- emptySlot(500|632, 128): the two target side areas
-- My buffs flank plate. The mockup's buffs() draws it 164 x 56 with 24 px tiles (x0 = 498, y = 424); playtest on 2026-10-08
-- found that large. It is now sized from ONE tunable, MYB_TILE: the Target Debuffs row chip (dotsH chipIcon, 20 px). The width,
-- height, pitch, padding and time baseline all follow from it. The plate keeps the mockup's right edge (the gap short of the
-- next cast tile) and its vertical centre (the info boxes' band, where the next tile sits). Time text is the Target Debuffs
-- time size (dotsH txt, 13).
local MYB_FULL = { x = 498, y = 424, w = 164, h = 56 }                       -- buffs(): x0 = 498, w = 164, plate 424 + 56
local MYB_TILE = 20                                                          -- THE tunable: tile edge in image px
local MYB_MAX, MYB_GAP, MYB_PAD_X, MYB_PAD_Y = 4, 8, 6, 4                    -- tiles, gap between tiles, side and top padding
local MYB_LABEL_GAP, MYB_TEXT, MYB_CAP, MYB_PAD_BOTTOM = 3, 13, 0.72, 5      -- tile to time, time size, digit height / size, below the digits
local MYB_PITCH = MYB_TILE + MYB_GAP
local MYB_W = 2 * MYB_PAD_X + (MYB_MAX - 1) * MYB_PITCH + MYB_TILE
local MYB_TEXT_Y = MYB_PAD_Y + MYB_TILE + MYB_LABEL_GAP + MYB_CAP * MYB_TEXT  -- the time's baseline from the plate top
local MYB_H = MYB_TEXT_Y + MYB_PAD_BOTTOM
local MYBUFFS = {
    x = MYB_FULL.x + MYB_FULL.w - MYB_W, y = MYB_FULL.y + (MYB_FULL.h - MYB_H) / 2, w = MYB_W, h = MYB_H,
    tile = MYB_TILE, max = MYB_MAX, pitch = MYB_PITCH, padX = MYB_PAD_X, padY = MYB_PAD_Y,
    textSize = MYB_TEXT, textY = MYB_TEXT_Y,
}

local PIECE_KEYS = { "you", "next", "shard", "buff", "tgt", "dot", "prc", "mybuffs" }
local FADE_SECONDS = 0.25
local PREFIX = "|cffff4488Forever STUwave|r: gunsight: "

Gunsight.G = {
    GRID = GRID, U = U, W = W, H = H, CX = CX, CY = CY,
    TOP = TOP, BOT = BOT, FR_T = FR_T, FR_B = FR_B, TL = TL, TR = TR, BOXL = BOXL, BOXR = BOXR,
    LBRK = LBRK, RBRK = RBRK, DOT_AX = DOT_AX, DOT_END = DOT_END, LANE = LANE,
    NXT_S = NXT_S, NXT_PAD = NXT_PAD, SH_SC = SH_SC, SH_W = SH_W, SH_H = SH_H, SH_G = SH_G,
    SH_DROP = SH_DROP, BUFF_S = BUFF_S, BUFF_GAP = BUFF_GAP, HZ_PAD_L = HZ_PAD_L, HZ_PAD_R = HZ_PAD_R,
    PROC_BASE = PROC_BASE, PROC_GROW = PROC_GROW, PROC_TICK = PROC_TICK,
    AREA = AREA, MYBUFFS = MYBUFFS,
}
Gunsight.PIECES = PIECE_KEYS

-- Anchor rects in image px, top-left origin: { name, x, y, w, h }. The comment says where the
-- mockup draws it.
local SH_Y = FR_B + SH_DROP * U
local SH_ROW_W = SH_SC * SH_W * U + (SH_SC - 1) * SH_G * U
local NXT_PX = NXT_S * U
local BUFF_PX = BUFF_S * U
local PROC_W = 2 * PROC_TICK
local PROC_H = 2 * (PROC_BASE + PROC_GROW)

local ANCHOR_SPECS = {
    { "tapeL", TL.x0, FR_T, TL.x1 - TL.x0, FR_B - FR_T },                         -- your tape frame
    { "tapeR", TR.x0, FR_T, TR.x1 - TR.x0, FR_B - FR_T },                         -- target tape frame
    { "boxL", BOXL.x, BOXL.y, BOXL.w, BOXL.h },                                   -- your info box
    { "boxR", BOXR.x, BOXR.y, BOXR.w, BOXR.h },                                   -- target info box
    { "dotAxis", DOT_AX, TOP, DOT_END - DOT_AX, BOT - TOP },                      -- DoT axis to lane end
    { "next", BOXL.x - NXT_PAD * U - NXT_PX, BOXL.y + (BOXL.h - NXT_PX) / 2, NXT_PX, NXT_PX }, -- NXT tile
    { "shards", TL.x1 - SH_ROW_W, SH_Y, SH_ROW_W, SH_H * U },                     -- shard row, right aligned to TL
    { "buff", (TL.x0 + TL.x1) / 2 - BUFF_PX / 2, SH_Y + SH_H * U + BUFF_GAP * U, BUFF_PX, BUFF_PX }, -- buff tile
    { "procL", LBRK - PROC_W / 2, CY - PROC_H / 2, PROC_W, PROC_H },              -- left proc post, horizon centred
    { "procR", RBRK - PROC_W / 2, CY - PROC_H / 2, PROC_W, PROC_H },              -- right proc post
    { "horizon", TL.x1 + HZ_PAD_L, CY, (DOT_AX - HZ_PAD_R) - (TL.x1 + HZ_PAD_L), 0 }, -- horizon hairline
    { "areaU", AREA.x, AREA.upperY, AREA.w, AREA.h },                             -- target side upper area
    { "areaL", AREA.x, AREA.lowerY, AREA.w, AREA.h },                             -- target side lower area
    { "mybuffs", MYBUFFS.x, MYBUFFS.y, MYBUFFS.w, MYBUFFS.h },                    -- My buffs flank plate
}

-------------------------------------------------------------------------------
-- State
-------------------------------------------------------------------------------

local pieces = {}              -- key -> { key, frame, onShow, onHide, group, anim, deferred }
local pieceState = {}          -- key -> boolean, the live truth (saved at init, defaults on)
local earlySaves = {}          -- SetPiece calls made before SavedVariables existed
local changedCallbacks = {}
local readyCallbacks = {}
local logged = {}
local seat = { dx = 0, dy = 0 }
local pendingSeat                -- a SetSeat made before Init; Init applies it over the saved seat
local enabled = true        -- gunsight.enabled as the builders saw it at login: what was BUILT (never changes)
local masterOn = true       -- gunsight.enabled now (follows every change)
local active = false        -- built, on, and the root really shown: the Gunsight is the display
local masterOwed = false    -- the root's Show or Hide waits for PLAYER_REGEN_ENABLED
local activeCallbacks = {}
local inited, loggedIn, ready, outlinesOn = false, false, false, false

-- Module power (m.gs): off, Init never runs and nothing is built from it: no piece registers a frame (OnReady callbacks are
-- never run), IsEnabled and IsActive answer false so the stack A cast bars are the display, and the root and anchor frames
-- (empty, never shown, 30 files seat from them) stay the only things this file made. Read at ADDON_LOADED or later only.
local MS = FS.ModuleSwitch
local function Off() return MS ~= nil and not MS.On("m.gs") end
local root
local anchors = {}
local outlines = {}

for _, key in ipairs(PIECE_KEYS) do pieceState[key] = true end

local CFG_ENABLED = "gunsight.enabled"
local function PieceKey(key) return "gunsight.pieces." .. key end
FS.Config.RegisterDefault(CFG_ENABLED, true)
for _, key in ipairs(PIECE_KEYS) do FS.Config.RegisterDefault(PieceKey(key), true) end

local function IsKnownKey(key)
    for _, k in ipairs(PIECE_KEYS) do
        if k == key then return true end
    end
    return false
end

-- A degrade is logged once per key, to chat and to ForeverSTUwaveDB.degradeLog.
local function LogOnce(key, msg)
    if logged[key] then return end
    logged[key] = true
    if FS.LogDegradeOnce then
        pcall(FS.LogDegradeOnce, "gunsight_" .. key, PREFIX .. tostring(msg))
    end
end

local function Say(msg)
    print(PREFIX .. msg)
end

-------------------------------------------------------------------------------
-- Geo
-------------------------------------------------------------------------------

local function Scale()
    if FS.Layout and FS.Layout.Scale then return FS.Layout.Scale() end
    return 1
end

-- Image px (the mockup's canvas) to UI units at the current scale.
function Gunsight.ui(imagePx)
    return imagePx * GRID * Scale()
end

-- Seats `frame` so its `point` sits at mockup image coordinate (imgX, imgY), relative to the root.
function Gunsight.Point(frame, point, imgX, imgY)
    local k = GRID * Scale()
    frame:ClearAllPoints()
    frame:SetPoint(point, root, "CENTER", (imgX - CX) * k, -(imgY - CY) * k)
end

-- The root is the character centre: design offset (-6.4, -86.4) from UIParent CENTER, Y up.
local ROOT_DX = (CX - W / 2) * GRID
local ROOT_DY = -(CY - H / 2) * GRID

root = CreateFrame("Frame", "ForeverSTUwaveGunsight", UIParent)
root:SetFrameStrata("MEDIUM")
-- 1 x 1, not 0 x 0: a 0 x 0 frame has no rect on this client (GetCenter is nil), so every frame
-- anchored to it had no rect and nothing drew (measured live 2026-10-03). Children anchor to the
-- root's CENTER, so a 1 x 1 root moves no seat.
root:SetSize(1, 1)
Gunsight.root = root

for _, spec in ipairs(ANCHOR_SPECS) do
    local frame = CreateFrame("Frame", "ForeverSTUwaveGunsight_" .. spec[1], root)
    frame.gunsightSpec = spec
    anchors[spec[1]] = frame
end
Gunsight.anchors = anchors

-- Moving the root or an anchor in combat taints any protected frame hung from them (the target of target button), so a
-- reseat after the first one waits for PLAYER_REGEN_ENABLED. The first seat always runs: nothing protected hangs there yet.
local pendingReseat, seatedOnce = false, false

local function Reseat()
    if not loggedIn then return end
    if seatedOnce and type(InCombatLockdown) == "function" and InCombatLockdown() then
        pendingReseat = true
        return
    end
    pendingReseat, seatedOnce = false, true
    local scale = Scale()
    root:ClearAllPoints()
    root:SetPoint("CENTER", UIParent, "CENTER", (ROOT_DX + seat.dx) * scale, (ROOT_DY + seat.dy) * scale)
    for _, frame in pairs(anchors) do
        local spec = frame.gunsightSpec
        frame:SetSize(Gunsight.ui(spec[4]), Gunsight.ui(spec[5]))
        Gunsight.Point(frame, "TOPLEFT", spec[2], spec[3])
    end
end
Gunsight.Reseat = Reseat

if FS.Layout and FS.Layout.OnRescale then FS.Layout.OnRescale(Reseat) end

-------------------------------------------------------------------------------
-- Saved settings
-------------------------------------------------------------------------------

local function IsFiniteNumber(v)
    return type(v) == "number" and v == v and v > -1e9 and v < 1e9
end

-- ForeverSTUwaveDB.gunsight = { seat = { dx, dy } }. The older enabled and pieces fields are
-- moved onto FS.Config once and then removed.
local function NormalizedDB()
    if type(ForeverSTUwaveDB) ~= "table" then ForeverSTUwaveDB = {} end
    local db = ForeverSTUwaveDB.gunsight
    if type(db) ~= "table" then
        db = {}
        ForeverSTUwaveDB.gunsight = db
    end
    if type(db.seat) ~= "table" then db.seat = {} end
    if not IsFiniteNumber(db.seat.dx) then db.seat.dx = 0 end
    if not IsFiniteNumber(db.seat.dy) then db.seat.dy = 0 end
    return db
end

-- Copies the legacy enabled and pieces values into the active profile unless it already holds its own, then
-- drops them so the next load cannot import them again. A read-only Config keeps them for a later session.
local function MigrateLegacy(db)
    -- Setting a key to its current value changes nothing and answers whether settings are writable yet.
    if not FS.Config.Set(CFG_ENABLED, FS.Config.Get(CFG_ENABLED)) then return end
    if db.enabled == false and not FS.Config.IsStored(CFG_ENABLED) then FS.Config.Set(CFG_ENABLED, false) end
    if type(db.pieces) == "table" then
        -- "party" is no piece now, but FS.PartyFrames keeps its saved key: carry the legacy value there. As for every
        -- piece, a profile that holds the default on (stored as nothing) takes a legacy false, once.
        for _, key in ipairs({ "party", unpack(PIECE_KEYS) }) do
            local legacy = db.pieces[key]
            if type(legacy) == "boolean" and not FS.Config.IsStored(PieceKey(key)) then FS.Config.Set(PieceKey(key), legacy) end
        end
    end
    db.enabled, db.pieces = nil, nil
end

-------------------------------------------------------------------------------
-- Piece registry
-------------------------------------------------------------------------------

local function IsProtectedFrame(frame)
    if not frame.IsProtected then return false end
    local ok, value = pcall(frame.IsProtected, frame)
    return ok and value == true
end

-- What a piece's frame should look like: its saved state, or on while the piece is released (see ReleasePiece).
local function Wanted(piece)
    return piece.released == true or pieceState[piece.key] == true
end

local function RunHook(piece, name)
    local fn = piece[name]
    if not fn then return end
    local ok, err = pcall(fn, piece.key)
    if not ok then LogOnce("hook_" .. piece.key .. "_" .. name, piece.key .. " " .. name .. " failed: " .. tostring(err)) end
end

-- Puts the frame itself into the on or off look. In combat a protected frame gets ALPHA ONLY:
-- Show, Hide and EnableMouse are all blocked under lockdown (and raise ADDON_ACTION_BLOCKED even
-- inside a pcall), so `deferred` marks it for the PLAYER_REGEN_ENABLED pass, which does the real
-- Show/Hide. Mouse is never toggled: a hidden frame takes no mouse, and the invisible frame left
-- shown in combat stays clickable until the reconcile (that was already so, the old in combat
-- EnableMouse was blocked).
local function ApplyFrame(piece, on)
    local frame = piece.frame
    if piece.group then piece.group:Stop() end
    if IsProtectedFrame(frame) and InCombatLockdown() then
        frame:SetAlpha(on and 1 or 0)
        piece.deferred = true
        return
    end
    piece.deferred = false
    if on then
        frame:SetAlpha(1)
        frame:Show()
    else
        frame:Hide()
        frame:SetAlpha(0)
    end
end

-- The fade group is built once per piece. Its OnFinished lands the frame in the piece's CURRENT
-- state, so an interrupted fade or a flip mid fade can never strand it half way.
local function FadeGroup(piece)
    if piece.group then return piece.group, piece.anim end
    local group = piece.frame:CreateAnimationGroup()
    local anim = group:CreateAnimation("Alpha")
    anim:SetDuration(FADE_SECONDS)
    if anim.SetSmoothing then anim:SetSmoothing("IN_OUT") end
    if group.SetToFinalAlpha then group:SetToFinalAlpha(true) end
    group:SetScript("OnFinished", function()
        ApplyFrame(piece, Wanted(piece))
    end)
    piece.group, piece.anim = group, anim
    return group, anim
end

-- Fades from wherever the frame is now (a flip mid fade does not snap first). An animation group
-- never plays on a frame that is not VISIBLE (IsVisible, which counts every ancestor; IsShown is
-- only the frame's own flag), so OnFinished would never fire and the frame would be stranded:
-- under a hidden ancestor the frame snaps to the final state instead.
local function Fade(piece, on)
    local frame = piece.frame
    if piece.group then piece.group:Stop() end
    local from = frame:IsShown() and frame:GetAlpha() or 0
    if on then
        if not frame:IsShown() then
            frame:SetAlpha(0)
            frame:Show()
        end
    end
    if not frame:IsVisible() then
        ApplyFrame(piece, on)
        return
    end
    local group, anim = FadeGroup(piece)
    anim:SetFromAlpha(from)
    anim:SetToAlpha(on and 1 or 0)
    group:Play()
end

local function ApplyAndHook(piece, on, instant)
    if piece.released then return end   -- stood down: the state is kept, the frame is not driven (ReleasePiece)
    if instant or not piece.frame:IsVisible() and not on then
        ApplyFrame(piece, on)
    elseif IsProtectedFrame(piece.frame) and InCombatLockdown() then
        ApplyFrame(piece, on)
    else
        Fade(piece, on)
    end
    RunHook(piece, on and "onShow" or "onHide")
end

-- The FS.Config keys behind the master switch and each piece, for the config window.
Gunsight.CONFIG_ENABLED = CFG_ENABLED
Gunsight.PieceConfigKey = PieceKey

function Gunsight.IsPieceOn(key)
    return pieceState[key] == true
end

-- Stands a registered piece down: its frame is shown and opaque whatever its saved state, and the registry stops
-- driving it (SetPiece and profile switches still keep the state and announce it, but touch no frame and run no
-- hook). It was for a frame that is not the Gunsight's own while the Gunsight is switched off (the party frames);
-- nothing calls it now. A protected frame in combat takes alpha only and the Show waits for
-- PLAYER_REGEN_ENABLED. False for a piece nothing registered.
function Gunsight.ReleasePiece(key)
    local piece = pieces[key]
    if not piece then return false end
    piece.released = true
    if piece.group then piece.group:Stop() end
    ApplyFrame(piece, true)
    return true
end

-- Undoes ReleasePiece: the frame follows the saved state again (and its hook runs, as on a registration).
function Gunsight.ResumePiece(key)
    local piece = pieces[key]
    if not piece then return false end
    piece.released = nil
    if inited then
        local on = pieceState[key] == true
        ApplyFrame(piece, on)
        RunHook(piece, on and "onShow" or "onHide")
    end
    return true
end

function Gunsight.RegisterPiece(key, spec)
    if not IsKnownKey(key) then
        LogOnce("badkey_" .. tostring(key), "RegisterPiece: unknown piece key " .. tostring(key))
        return false
    end
    if type(spec) ~= "table" or type(spec.frame) ~= "table" then
        LogOnce("badspec_" .. key, "RegisterPiece(" .. key .. "): a spec needs a frame")
        return false
    end
    local old = pieces[key]
    if old and old.group then old.group:Stop() end
    local piece = { key = key, frame = spec.frame, onShow = spec.onShow, onHide = spec.onHide }
    pieces[key] = piece
    -- Before init the saved state does not exist yet; Init applies it to everything registered.
    if inited then
        local on = pieceState[key] == true
        ApplyFrame(piece, on)
        RunHook(piece, on and "onShow" or "onHide")
    end
    return piece
end

local function Notify(key, on)
    for _, fn in ipairs(changedCallbacks) do
        local ok, err = pcall(fn, key, on)
        if not ok then LogOnce("changed_callback", "an OnPieceChanged callback failed: " .. tostring(err)) end
    end
end

function Gunsight.SetPiece(key, on, instant)
    if not IsKnownKey(key) then return false end
    on = on and true or false
    local changed = pieceState[key] ~= on
    pieceState[key] = on
    if inited then
        -- Set before the OnChange hook can see a difference, so the hook does not apply it twice.
        if not FS.Config.Set(PieceKey(key), on) then
            pieceState[key] = not on
            return false
        end
    else
        earlySaves[key] = on
    end
    if not changed then return true end
    local piece = pieces[key]
    if piece and inited then ApplyAndHook(piece, on, instant) end
    Notify(key, on)
    return true
end

-- OnPieceChanged fires only for a change made after init (SetPiece). The state Init restores from
-- SavedVariables is NOT announced: a listener reads IsPieceOn(key) inside its OnReady callback for
-- the initial state, then follows OnPieceChanged from there.
function Gunsight.OnPieceChanged(fn)
    if type(fn) == "function" then changedCallbacks[#changedCallbacks + 1] = fn end
end

-- OnReady runs once, at PLAYER_LOGIN after Init (at once if that already happened). That is the
-- moment IsPieceOn(key) is final for every key, including pieces saved off.
function Gunsight.OnReady(fn)
    if type(fn) ~= "function" then return end
    if ready then
        local ok, err = pcall(fn)
        if not ok then LogOnce("ready_callback", "an OnReady callback failed: " .. tostring(err)) end
    else
        readyCallbacks[#readyCallbacks + 1] = fn
    end
end

-- What was built at login: true when the Gunsight HUD exists in this session. Builders read it once.
function Gunsight.IsEnabled()
    return enabled
end

-- True while the Gunsight HUD is the display: built, switched on, and its root really shown. False the
-- moment it is switched off (even in combat) and while a switch-on waits for combat to end.
function Gunsight.IsActive()
    return active
end

-- fn(active) runs when IsActive() changes after init (not for the state Init restores).
function Gunsight.OnActiveChanged(fn)
    if type(fn) == "function" then activeCallbacks[#activeCallbacks + 1] = fn end
end

-- nil when the switch matches what was built; otherwise the one line the config row shows next to its
-- Reload button: what only a reload can do.
function Gunsight.NeedsReload()
    if not inited or masterOn == enabled then return nil end
    if masterOn then return "Reload to build the Gunsight HUD" end
    return "Reload to restore the classic HUD"
end

function Gunsight.SetSeat(dx, dy)
    if not IsFiniteNumber(dx) or not IsFiniteNumber(dy) then return false end
    seat.dx, seat.dy = dx, dy
    if inited then
        local saved = ForeverSTUwaveDB.gunsight.seat
        saved.dx, saved.dy = dx, dy
    else
        pendingSeat = { dx = dx, dy = dy }
    end
    Reseat()
    return true
end

local function Init()
    if inited then return end
    local db = NormalizedDB()
    MigrateLegacy(db)
    for key, on in pairs(earlySaves) do FS.Config.Set(PieceKey(key), on) end
    earlySaves = {}
    enabled = FS.Config.Get(CFG_ENABLED) == true
    masterOn, active = enabled, enabled
    seat.dx, seat.dy = db.seat.dx, db.seat.dy
    if pendingSeat then
        seat.dx, seat.dy = pendingSeat.dx, pendingSeat.dy
        db.seat.dx, db.seat.dy = seat.dx, seat.dy
        pendingSeat = nil
    end
    for _, key in ipairs(PIECE_KEYS) do pieceState[key] = FS.Config.Get(PieceKey(key)) == true end
    inited = true
    if MS then MS.MarkBuilt("m.gs") end
    for _, key in ipairs(PIECE_KEYS) do
        local piece = pieces[key]
        if piece then
            ApplyFrame(piece, pieceState[key])
            RunHook(piece, pieceState[key] and "onShow" or "onHide")
        end
    end
end

-- A profile switch, reset or copy changes piece settings behind SetPiece's back; follow them like a
-- SetPiece. The master switch is followed live too (ApplyMaster, below).
for _, key in ipairs(PIECE_KEYS) do
    FS.Config.OnChange(PieceKey(key), function(new)
        local on = new == true
        if not inited or pieceState[key] == on then return end
        pieceState[key] = on
        local piece = pieces[key]
        if piece then ApplyAndHook(piece, on, false) end
        Notify(key, on)
    end)
end

-------------------------------------------------------------------------------
-- Target side areas
-------------------------------------------------------------------------------

local AREA_IDS = { "debuffsH", "debuffsV", "class", "cooldowns", "empty" }
local AREA_FAMILY = { debuffsH = "debuffs", debuffsV = "debuffs", class = "class", cooldowns = "cooldowns" }
local AREA_KEYS = { upper = "gunsight.target.upper", lower = "gunsight.target.lower" }
local AREA_DEFAULTS = { upper = "debuffsH", lower = "class" }
local areaCallbacks = {}
local areaBatch = false         -- a swap writes two keys and notifies once, after both

Gunsight.AREA_IDS = AREA_IDS
for which, key in pairs(AREA_KEYS) do FS.Config.RegisterDefault(key, AREA_DEFAULTS[which]) end

-- "debuffs" for both Target Debuffs modules, "class" for the Class Module, nil for Empty or an unknown id.
function Gunsight.AreaFamily(id)
    return AREA_FAMILY[id]
end

local function IsAreaId(id)
    for _, known in ipairs(AREA_IDS) do
        if known == id then return true end
    end
    return false
end

-- The module id the area shows ("upper" or "lower"); an unset or unknown stored value reads as the default.
function Gunsight.GetArea(which)
    local key = AREA_KEYS[which]
    if not key then return nil end
    local id = FS.Config.Get(key)
    if IsAreaId(id) then return id end
    return AREA_DEFAULTS[which]
end

local function NotifyArea(which)
    local id = Gunsight.GetArea(which)
    for _, fn in ipairs(areaCallbacks) do
        local ok, err = pcall(fn, which, id)
        if not ok then LogOnce("area_callback", "an OnAreaChanged callback failed: " .. tostring(err)) end
    end
end

-- Picking a module the other area already shows (Target Debuffs H and V count as one) gives the other
-- area this area's previous value. Returns false for an unknown area or id, or a read only Config.
function Gunsight.SetArea(which, id)
    local key = AREA_KEYS[which]
    if not key or not IsAreaId(id) then return false end
    local previous = Gunsight.GetArea(which)
    if previous == id then return true end
    local other = which == "upper" and "lower" or "upper"
    local family = AREA_FAMILY[id]
    areaBatch = true
    local ok = true
    if family and AREA_FAMILY[Gunsight.GetArea(other)] == family then
        ok = FS.Config.Set(AREA_KEYS[other], previous)
    end
    ok = ok and FS.Config.Set(key, id)
    areaBatch = false
    if ok then NotifyArea(which) end
    return ok
end

-- fn(which, id) runs after an area's module id changes (a pick, a swap, a profile switch or a reset).
function Gunsight.OnAreaChanged(fn)
    if type(fn) == "function" then areaCallbacks[#areaCallbacks + 1] = fn end
end

for which, key in pairs(AREA_KEYS) do
    FS.Config.OnChange(key, function()
        if not areaBatch then NotifyArea(which) end
    end)
end

-------------------------------------------------------------------------------
-- Target look
-------------------------------------------------------------------------------
-- How much of the target side shows. "full": the info box, the cast bar and the two areas, all while you have a target. The
-- other three are the small looks: only what the target casts, only while it casts (GunsightTargetCast.lua draws them; "bar"
-- keeps the cast bar of GunsightTape.lua, up for the length of the cast), with the box and its tags gone; the areas stay unless switched off. A Warrior
-- starts on "bar", every other class on "full". Without GunsightTargetCast.lua the look is always "full".

local LOOK_KEY = "gunsight.target.look"
local LOOK_AREAS_KEY = "gunsight.target.lookAreas"
local LOOKS = { full = true, bar = true, feet = true, tag = true }
local lookCallbacks = {}
local LOOK_DEFAULT = "full"
if type(UnitClass) == "function" then
    local ok, _, token = pcall(UnitClass, "player")
    if ok and not (FS.IsSecret and FS.IsSecret(token)) and token == "WARRIOR" then LOOK_DEFAULT = "bar" end
end
FS.Config.RegisterDefault(LOOK_KEY, LOOK_DEFAULT)
FS.Config.RegisterDefault(LOOK_AREAS_KEY, true)
Gunsight.LOOK_KEY, Gunsight.LOOK_AREAS_KEY = LOOK_KEY, LOOK_AREAS_KEY

function Gunsight.TargetLook()
    if not FS.GunsightTargetCast then return "full" end
    local look = FS.Config.Get(LOOK_KEY)
    return LOOKS[look] and look or LOOK_DEFAULT
end

-- The info box, its tags and its right click menu.
function Gunsight.TargetBoxOn() return Gunsight.TargetLook() == "full" end

function Gunsight.TargetAreasOn()
    return Gunsight.TargetLook() == "full" or FS.Config.Get(LOOK_AREAS_KEY) == true
end

-- fn() runs after the look, or whether the areas stay with a small look, changes.
function Gunsight.OnTargetLook(fn)
    if type(fn) == "function" then lookCallbacks[#lookCallbacks + 1] = fn end
end

-- Your own side's look. "full": the cast bar always up, the info box with it while you cast. The other three show only your cast,
-- only while you cast (GunsightPlayerCast.lua). The same default per class as the target's.
local YOU_LOOK_KEY = "gunsight.player.look"
local youCallbacks = {}
FS.Config.RegisterDefault(YOU_LOOK_KEY, LOOK_DEFAULT)
Gunsight.YOU_LOOK_KEY = YOU_LOOK_KEY

function Gunsight.PlayerLook()
    if not FS.GunsightPlayerCast then return "full" end
    local look = FS.Config.Get(YOU_LOOK_KEY)
    return LOOKS[look] and look or LOOK_DEFAULT
end

function Gunsight.OnPlayerLook(fn)
    if type(fn) == "function" then youCallbacks[#youCallbacks + 1] = fn end
end

FS.Config.OnChange(YOU_LOOK_KEY, function()
    for _, fn in ipairs(youCallbacks) do
        local ok, err = pcall(fn)
        if not ok then LogOnce("youlook_callback", "an OnPlayerLook callback failed: " .. tostring(err)) end
    end
end)

for _, key in ipairs({ LOOK_KEY, LOOK_AREAS_KEY }) do
    FS.Config.OnChange(key, function()
        for _, fn in ipairs(lookCallbacks) do
            local ok, err = pcall(fn)
            if not ok then LogOnce("look_callback", "an OnTargetLook callback failed: " .. tostring(err)) end
        end
    end)
end

-------------------------------------------------------------------------------
-- Master switch, live
-------------------------------------------------------------------------------

local function SetActive(now)
    if active == now then return end
    if now then
        -- The root was hidden: a piece that draws with an animation (a pulse) may have been stopped by it and
        -- redraws from its onShow hook, as when its own piece is switched on. Pieces that are off stay quiet.
        for _, key in ipairs(PIECE_KEYS) do
            local piece = pieces[key]
            if piece and pieceState[key] and not piece.released then RunHook(piece, "onShow") end
        end
    end
    active = now
    for _, fn in ipairs(activeCallbacks) do
        local ok, err = pcall(fn, now)
        if not ok then LogOnce("active_callback", "an OnActiveChanged callback failed: " .. tostring(err)) end
    end
end

-------------------------------------------------------------------------------
-- When it shows (GitHub #7)
-------------------------------------------------------------------------------
-- `gunsight.show` picks when the HUD is up: "always" (default, the HUD as it always was), "target" (in combat, with a
-- target, or casting) or "combat" (in combat or casting). Outside that it is drawn at `gunsight.fade` percent (default 0).
-- The HUD also comes up while the layout editor or the config window is open, so it can be placed and tuned, and stays up
-- LINGER seconds after the last reason went, so chained casts and the loot after a fight do not flicker it. All of it is
-- root alpha, except one thing: faded to 0 OUT OF combat the root is hidden for real, so the invisible secure click
-- catchers under it (the target menu, target of target, class module clicks) go with it. It comes back with a real Show
-- at PLAYER_REGEN_DISABLED, which runs before the lockdown starts. If the lockdown already holds there (unverified on this
-- client), the root cannot show: that fight the HUD is inactive and the casts go to the standard cast bars, exactly as a
-- master switch turned on in combat, and the Show waits for PLAYER_REGEN_ENABLED. A fade the rule asks for does NOT make
-- the HUD inactive: the casts stay on the Gunsight tapes, and a cast brings the HUD up.
local CFG_SHOW, CFG_FADE = "gunsight.show", "gunsight.fade"
local SHOW_MODES = { always = true, target = true, combat = true }
local LINGER = 1.5
FS.Config.RegisterDefault(CFG_SHOW, "always")
FS.Config.RegisterDefault(CFG_FADE, 0)
Gunsight.CONFIG_SHOW, Gunsight.CONFIG_FADE, Gunsight.SHOW_LINGER = CFG_SHOW, CFG_FADE, LINGER
Gunsight.SHOW_SETTING = {
    key = CFG_SHOW, label = "When it shows", default = "always",
    tip = "Always: the HUD stays up. Combat or target: it shows in combat, while you have a target, or while you cast. "
        .. "In combat: it shows in combat or while you cast. Outside those times it fades to the opacity below. "
        .. "It also shows while the layout editor or this window is open.",
    options = { { value = "always", text = "Always" }, { value = "target", text = "Combat or target" }, { value = "combat", text = "In combat" } },
}
Gunsight.FADE_SETTING = {
    key = CFG_FADE, label = "Faded opacity", default = 0, min = 0, max = 100, step = 5, unit = "%",
    tip = "How much of the HUD stays visible while it is faded. 0 hides it.",
}
local vis = { fighting = false, casting = false, lastWant = nil, editing = false, config = false, owed = false, timer = 0 }

function Gunsight.ShowMode()
    local v = FS.Config.Get(CFG_SHOW)
    if type(v) == "string" and SHOW_MODES[v] then return v end
    return "always"
end

local function FadeAlpha()
    local v = FS.Config.Get(CFG_FADE)
    if type(v) ~= "number" or v ~= v then return 0 end
    if v < 0 then v = 0 elseif v > 100 then v = 100 end
    return v / 100
end

local function Now()
    return type(GetTime) == "function" and GetTime() or 0
end

local function Casting()
    for _, fn in ipairs({ _G.UnitCastingInfo, _G.UnitChannelInfo }) do
        if type(fn) == "function" then
            local ok, name = pcall(fn, "player")
            if ok and name then return true end   -- a truth test: legal even on a secret string
        end
    end
    return vis.casting
end

local function HasTarget()
    if type(FS.GateTarget) == "function" then
        local ok, yes = pcall(FS.GateTarget)
        if ok then return yes == true end
    end
    if type(UnitExists) == "function" then
        local ok, yes = pcall(UnitExists, "target")
        return ok and yes == true
    end
    return false
end

-- The reasons to be up, now (no linger).
local function Reasons()
    local mode = Gunsight.ShowMode()
    if mode == "always" or vis.editing or vis.config then return true end
    if vis.fighting or (type(InCombatLockdown) == "function" and InCombatLockdown()) then return true end
    if Casting() then return true end
    return mode == "target" and HasTarget()
end

local ApplyMaster   -- forward: the linger timer re-runs it

-- True while the rule wants the HUD up, the linger included. When a linger is running it schedules one re-check at its end.
local function WantShown()
    local now = Now()
    if Reasons() then
        vis.lastWant = now
        return true
    end
    if vis.lastWant and now - vis.lastWant < LINGER then
        vis.timer = vis.timer + 1
        local token = vis.timer
        if C_Timer and type(C_Timer.After) == "function" then
            C_Timer.After(LINGER - (now - vis.lastWant) + 0.01, function()
                if token == vis.timer then ApplyMaster() end
            end)
        end
        return true
    end
    return false
end
Gunsight.WantShown = WantShown

-- The root comes back from a real Hide: an animated piece stopped by it redraws (SetActive does it for an inactive HUD).
local function RedrawPieces()
    for _, key in ipairs(PIECE_KEYS) do
        local piece = pieces[key]
        if piece and pieceState[key] and not piece.released then RunHook(piece, "onShow") end
    end
end

-- Puts the root (so the whole HUD) in the master switch's state, and, while on, in the state the When it shows rule asks
-- for. In combat the root, a parent of the protected target of target button, takes ALPHA ONLY: a hide is owed to
-- PLAYER_REGEN_ENABLED, and a show that needs a real Show waits for it too (inactive meanwhile, so the casts stay on
-- Stack A rather than on tapes nobody can see). A root still shown from an earlier off-in-combat comes straight back by alpha.
ApplyMaster = function()
    if not inited then return end
    masterOwed = false
    if not enabled then return end      -- nothing was built: nothing to show or hide
    local combat = type(InCombatLockdown) == "function" and InCombatLockdown()
    if masterOn then
        local want = WantShown()
        local alpha = want and 1 or FadeAlpha()
        if alpha <= 0 and not combat then
            -- Faded out of combat: hidden for real, so no invisible catcher takes a click. Still the display.
            if root:IsShown() then root:Hide() end
            root:SetAlpha(1)
            SetActive(true)
        elseif root:IsShown() then
            root:SetAlpha(alpha)
            SetActive(true)
        elseif combat then
            masterOwed = true
            -- An active HUD here was faded out of combat and the lockdown came first (see When it shows).
            if active then LogOnce("fade_lockdown", "the HUD could not come back at the start of combat; it shows after this fight") end
            SetActive(false)
        else
            root:SetAlpha(alpha)
            root:Show()
            if active then RedrawPieces() end
            SetActive(true)
        end
    else
        if combat then
            root:SetAlpha(0)
            masterOwed = root:IsShown()
        else
            root:Hide()
            root:SetAlpha(1)
        end
        SetActive(false)
    end
end

-- Re-reads the rule; a no-op until init, for a Gunsight never built, or while the master switch is off.
local function Revisit()
    if inited and enabled and masterOn then ApplyMaster() end
end
Gunsight.RefreshVisibility = Revisit

local WatchEvents
FS.Config.OnChange(CFG_SHOW, function()
    vis.lastWant = nil
    if vis.watching then WatchEvents() end
    Revisit()
end)
FS.Config.OnChange(CFG_FADE, function() Revisit() end)

local visEvents = CreateFrame("Frame")
local CAST_ON = { UNIT_SPELLCAST_START = true, UNIT_SPELLCAST_CHANNEL_START = true, UNIT_SPELLCAST_EMPOWER_START = true }
local CAST_EVENTS = {
    "UNIT_SPELLCAST_START", "UNIT_SPELLCAST_STOP", "UNIT_SPELLCAST_FAILED", "UNIT_SPELLCAST_INTERRUPTED",
    "UNIT_SPELLCAST_CHANNEL_START", "UNIT_SPELLCAST_CHANNEL_STOP", "UNIT_SPELLCAST_EMPOWER_START", "UNIT_SPELLCAST_EMPOWER_STOP",
}
-- The events follow the mode: none under "always" (the HUD as it was costs nothing), the fight start and the player's casts
-- under both fading modes, the target only under "target".
WatchEvents = function()
    local mode = Gunsight.ShowMode()
    local fading, target = mode ~= "always", mode == "target"
    if fading then visEvents:RegisterEvent("PLAYER_REGEN_DISABLED") else visEvents:UnregisterEvent("PLAYER_REGEN_DISABLED") end
    if target then visEvents:RegisterEvent("PLAYER_TARGET_CHANGED") else visEvents:UnregisterEvent("PLAYER_TARGET_CHANGED") end
    for _, e in ipairs(CAST_EVENTS) do
        if not fading then
            pcall(visEvents.UnregisterEvent, visEvents, e)
        elseif visEvents.RegisterUnitEvent then
            pcall(visEvents.RegisterUnitEvent, visEvents, e, "player")
        else
            pcall(visEvents.RegisterEvent, visEvents, e)
        end
    end
    if not fading then vis.casting, vis.fighting = false, false end
end

local function WatchVisibility()
    if vis.watching then return end
    vis.watching = true
    WatchEvents()
    visEvents:SetScript("OnEvent", function(_, event, unit)
        if event == "PLAYER_REGEN_DISABLED" then
            vis.fighting = true
        elseif event ~= "PLAYER_TARGET_CHANGED" then
            if unit ~= "player" then return end
            vis.casting = CAST_ON[event] == true
        end
        Revisit()
    end)
    if type(FS.OnTargetGate) == "function" then FS.OnTargetGate(function() Revisit() end) end
    local LE = FS.LayoutEdit
    if LE and type(LE.OnEditChanged) == "function" then
        LE.OnEditChanged(function(editing) vis.editing = editing == true; Revisit() end)
        if type(LE.IsEditing) == "function" then vis.editing = LE.IsEditing() == true end
    end
    local CW = FS.ConfigWindow
    if CW and type(CW.On) == "function" then
        CW.On("show", function() vis.config = true; Revisit() end)
        CW.On("hide", function() vis.config = false; Revisit() end)
    end
end

FS.Config.OnChange(CFG_ENABLED, function(new)
    if not inited then return end
    masterOn = new == true
    ApplyMaster()
end)

-- Out of combat again: finish whatever a protected frame could not do under lockdown.
local function Reconcile()
    vis.fighting = false
    if masterOwed then ApplyMaster() else Revisit() end
    for _, key in ipairs(PIECE_KEYS) do
        local piece = pieces[key]
        if piece and piece.deferred then ApplyFrame(piece, Wanted(piece)) end
    end
end

-------------------------------------------------------------------------------
-- Outlines
-------------------------------------------------------------------------------

local OUTLINE_COLORS = {
    { 1, 0.18, 0.59 }, { 0.13, 0.88, 1 }, { 0.66, 0.33, 0.97 }, { 1, 0.82, 0.25 }, { 0.22, 1, 0.08 }, { 1, 0.71, 0.28 },
}

local function BuildOutline(name, frame, color)
    local edges = {}
    local function edge(p1, p2, horizontal)
        local t = frame:CreateTexture(nil, "OVERLAY")
        t:SetColorTexture(color[1], color[2], color[3], 1)
        t:SetPoint(p1, frame, p1)
        t:SetPoint(p2, frame, p2)
        if horizontal then t:SetHeight(1) else t:SetWidth(1) end
        edges[#edges + 1] = t
    end
    edge("TOPLEFT", "TOPRIGHT", true)
    edge("BOTTOMLEFT", "BOTTOMRIGHT", true)
    edge("TOPLEFT", "BOTTOMLEFT", false)
    edge("TOPRIGHT", "BOTTOMRIGHT", false)
    local label
    local ok, made = pcall(frame.CreateFontString, frame, nil, "OVERLAY", "GameFontNormalSmall")
    if ok and made then
        label = made
        label:SetPoint("BOTTOMLEFT", frame, "TOPLEFT", 0, 2)
        label:SetText(name)
        label:SetTextColor(color[1], color[2], color[3], 1)
        edges[#edges + 1] = label
    end
    return edges
end

local function SetOutlines(on)
    outlinesOn = on
    local i = 0
    for _, spec in ipairs(ANCHOR_SPECS) do
        i = i + 1
        local name = spec[1]
        if on and not outlines[name] then
            outlines[name] = BuildOutline(name, anchors[name], OUTLINE_COLORS[(i - 1) % #OUTLINE_COLORS + 1])
        end
        for _, region in ipairs(outlines[name] or {}) do
            if on then region:Show() else region:Hide() end
        end
    end
end

-------------------------------------------------------------------------------
-- Events and the slash command
-------------------------------------------------------------------------------

local events = CreateFrame("Frame")
events:RegisterEvent("ADDON_LOADED")
events:RegisterEvent("PLAYER_LOGIN")
events:RegisterEvent("PLAYER_REGEN_ENABLED")
events:SetScript("OnEvent", function(_, event, arg1)
    if event == "ADDON_LOADED" then
        if arg1 == addonName then
            if Off() then enabled, masterOn = false, false else Init() end
        end
    elseif event == "PLAYER_LOGIN" then
        if Off() then
            enabled, masterOn = false, false
            return
        end
        Init()
        loggedIn = true
        Reseat()
        WatchVisibility()
        Revisit()
        if not ready then
            ready = true
            local list = readyCallbacks
            readyCallbacks = {}
            for _, fn in ipairs(list) do
                local ok, err = pcall(fn)
                if not ok then LogOnce("ready_callback", "an OnReady callback failed: " .. tostring(err)) end
            end
        end
    elseif event == "PLAYER_REGEN_ENABLED" then
        if pendingReseat then Reseat() end
        Reconcile()
    end
end)

local function PrintStatus()
    local parts = {}
    for _, key in ipairs(PIECE_KEYS) do
        parts[#parts + 1] = key .. " " .. (pieceState[key] and "on" or "off")
    end
    Say((FS.Config.Get(CFG_ENABLED) == true and "enabled" or "disabled") .. ", seat " .. seat.dx .. ", " .. seat.dy .. " (design px), outlines "
        .. (outlinesOn and "on" or "off"))
    Say("pieces: " .. table.concat(parts, ", "))
    Say("/fsgun on | off | seat <dx> <dy> | piece <key> on|off | outlines")
end

local function SetEnabled(on)
    if not FS.Config.Set(CFG_ENABLED, on) then
        Say("settings are read-only this session.")
        return
    end
    local note = Gunsight.NeedsReload()
    if note then
        Say((on and "enabled" or "disabled") .. "; " .. note:sub(1, 1):lower() .. note:sub(2) .. " (/reload).")
    else
        Say((on and "enabled" or "disabled") .. ".")
    end
end

SLASH_FSGUN1 = "/fsgun"
SlashCmdList["FSGUN"] = function(msg)
    if Off() then
        Say("the Gunsight HUD module is off; turn it on in /fsconfig (it takes a Reload UI).")
        return
    end
    local cmd, a, b = string.match(string.lower(tostring(msg or "")), "^%s*(%S*)%s*(%S*)%s*(%S*)")
    if cmd == "" then
        PrintStatus()
    elseif cmd == "on" then
        SetEnabled(true)
    elseif cmd == "off" then
        SetEnabled(false)
    elseif cmd == "seat" then
        if Gunsight.SetSeat(tonumber(a), tonumber(b)) then
            Say("seat " .. seat.dx .. ", " .. seat.dy .. " (design px, Y up).")
        else
            Say("usage: /fsgun seat <dx> <dy>  (numbers, design px, Y up)")
        end
    elseif cmd == "piece" then
        if a == "party" then
            Say("the party frames have their own switch: /fsparty show or /fsparty hide.")
        elseif not IsKnownKey(a) then
            Say("unknown piece '" .. a .. "'; keys: " .. table.concat(PIECE_KEYS, ", "))
        elseif b ~= "on" and b ~= "off" then
            Say("usage: /fsgun piece <key> on|off")
        else
            if Gunsight.SetPiece(a, b == "on") then
                Say(a .. " " .. b .. ".")
            else
                Say("settings are read-only this session.")
            end
        end
    elseif cmd == "outlines" then
        SetOutlines(not outlinesOn)
        Say("outlines " .. (outlinesOn and "on" or "off") .. ".")
    else
        Say("/fsgun on | off | seat <dx> <dy> | piece <key> on|off | outlines")
    end
end
