-- Forever STUwave: PlateInstance
-- Friendly nameplates in dungeons and raids. The client keeps those plates to itself (C_NamePlate gives an addon none of them), so
-- ours never goes on and the game's own bar would show there. The game can draw them as names only: this turns that option on at the
-- door of a dungeon or raid and puts the player's own value back on the way out. Setting plates.instanceNames, on. An option of the
-- client can not be written in combat, so a change in a fight waits for its end.

local _, FS = ...

local Names = {
    key = "plates.instanceNames", cvar = "nameplateShowOnlyNameForFriendlyPlayerUnits",
    label = "Names only in dungeons",
}
FS.PlateInstance = Names

local function Wanted()
    local config, switch = FS.Config, FS.ModuleSwitch
    if switch and switch.On and not switch.On("m.np") then return false end
    if config and config.Get and config.Get(Names.key) == false then return false end
    if type(IsInInstance) ~= "function" then return false end
    local inside, kind = IsInInstance()
    return inside == true and (kind == "party" or kind == "raid")
end

function Names.Apply()
    if type(InCombatLockdown) == "function" and InCombatLockdown() then return end
    local get, set = C_CVar and C_CVar.GetCVar or GetCVar, C_CVar and C_CVar.SetCVar or SetCVar
    if type(get) ~= "function" or type(set) ~= "function" then return end
    local ok, now = pcall(get, Names.cvar)
    if not ok or type(now) ~= "string" then return end
    ForeverSTUwaveDB = ForeverSTUwaveDB or {}
    local db = ForeverSTUwaveDB
    if Wanted() then
        if now ~= "1" then
            if db.plateNamesWas == nil then db.plateNamesWas = now end
            pcall(set, Names.cvar, "1")
        end
    elseif db.plateNamesWas ~= nil then
        -- only what was taken is put back: a player who changed it meanwhile keeps their own
        if now == "1" then pcall(set, Names.cvar, db.plateNamesWas) end
        db.plateNamesWas = nil
    end
end

if FS.Config and FS.Config.RegisterDefault then
    FS.Config.RegisterDefault(Names.key, true)
    FS.Config.OnChange(Names.key, Names.Apply)
end

if FS.ModuleSwitch and FS.ModuleSwitch.OnChange then FS.ModuleSwitch.OnChange("m.np", function() Names.Apply() end) end

local watch = CreateFrame("Frame")
for _, event in ipairs({ "PLAYER_ENTERING_WORLD", "PLAYER_REGEN_ENABLED" }) do watch:RegisterEvent(event) end
watch:SetScript("OnEvent", Names.Apply)
