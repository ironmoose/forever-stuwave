-- Forever STUwave: Link frames (the Link part of group 12, Copy style)
-- Two of the four unit frames (player, target, focus, boss) can be linked: bars.<frame>.link names the frame it follows
-- ("none" by default). Linking copies the picked frame's look onto the other (FrameOptions.Copy: width and position stay),
-- and from then on a Style setting changed on either frame is written to the other too, until the link is set to None.
-- Width is each frame's own and is never mirrored. One partner per frame: linking a frame that already has a partner drops
-- the old pair. The link key is not a look setting, so Copy style and Reset this frame leave it alone (it is registered as a
-- Config default only, not in Style.DEFAULTS).
-- Plain settings only: nothing here reads a unit or draws a piece, so it needs no combat guard.

local _, FS = ...

local Style = FS.FrameStyle
if not Style then return end

local Config = FS.Config

local Link = {}
FS.FrameLink = Link

Link.FRAMES = { "player", "target", "focus", "boss" }
Link.OPTIONS = { { "none", "None" }, { "player", "Player" }, { "target", "Target" }, { "focus", "Focus" }, { "boss", "Boss" } }
local SKIP = { w = true, link = true }   -- geometry stays with its frame; the link itself is not mirrored

local function IsUnit(frame)
    for _, id in ipairs(Link.FRAMES) do
        if id == frame then return true end
    end
    return false
end

for _, frame in ipairs(Link.FRAMES) do Config.RegisterDefault(Style.Key(frame, "link"), "none") end

-- The frame `frame` follows, or nil.
function Link.Get(frame)
    if not IsUnit(frame) then return nil end
    local other = Style.Get(frame, "link")
    if other == frame or not IsUnit(other) then return nil end
    return other
end

local syncing = false

local function Fail(err)
    if FS.Layout and FS.Layout.ForwardError then FS.Layout.ForwardError(err) end
end

-- Links `frame` with `other` (nil or "none" unlinks). The pair is made by the key's change hook below.
function Link.Set(frame, other)
    if not IsUnit(frame) then return false end
    if other == nil or other == frame or not IsUnit(other) then other = "none" end
    return Style.Set(frame, "link", other)
end

-- A look setting changed on one frame follows on its partner.
Config.OnAnyChange(function(key, new)
    if syncing or type(key) ~= "string" then return end
    local frame, suffix = key:match("^bars%.(%a+)%.(.+)$")
    if not frame or SKIP[suffix] or not IsUnit(frame) then return end
    if Config.Reapplying and Config.Reapplying() then return end   -- a profile brought both frames' keys already
    local other = Link.Get(frame)
    if not other or Link.Get(other) ~= frame then return end
    syncing = true
    local ok, err = pcall(function()
        if new == nil then Style.Reset(other, suffix) else Style.Set(other, suffix, new) end
    end)
    syncing = false
    if not ok then Fail(err) end
end)

-- Picking a partner on the Style tab writes bars.<frame>.link; this makes the pair: the old partners are let go, the new
-- partner follows back and takes the picked frame's look.
for _, frame in ipairs(Link.FRAMES) do
    Config.OnChange(Style.Key(frame, "link"), function(new, old)
        if syncing or (Config.Reapplying and Config.Reapplying()) then return end
        syncing = true
        local ok, err = pcall(function()
            if IsUnit(old) and old ~= frame and Style.Get(old, "link") == frame then Style.Reset(old, "link") end
            if IsUnit(new) and new ~= frame then
                local third = Style.Get(new, "link")
                if IsUnit(third) and third ~= frame and Style.Get(third, "link") == new then Style.Reset(third, "link") end
                Style.Set(new, "link", frame)
                local options = FS.FrameOptions
                if options and options.Copy then options.Copy(frame, new) end   -- the frame picked gives the look
            elseif new ~= "none" then
                Style.Reset(frame, "link")
            end
        end)
        syncing = false
        if not ok then Fail(err) end
    end)
end
