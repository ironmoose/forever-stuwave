#!/usr/bin/env python3
"""Runs the real Modules/Nameplates/PlateInstance.lua against a small mock: friendly names only inside dungeons and raids, the
player's own value back outside, nothing written in combat, off with the setting or the nameplate module. NOT the client."""

import sys
from pathlib import Path

from lupa.luajit21 import LuaRuntime

SRC = (Path(__file__).resolve().parent.parent / "forever-stuwave/Modules/Nameplates/PlateInstance.lua").read_text(encoding="utf-8")
MOCK = r"""
CVAR, WRITES, KIND, COMBAT, SET, MODULE, CB = '0', 0, nil, false, {}, true, {}
C_CVar = { GetCVar = function() return CVAR end, SetCVar = function(_, v) assert(not COMBAT, 'written in combat') CVAR = v WRITES = WRITES + 1 end }
InCombatLockdown = function() return COMBAT end
IsInInstance = function() return KIND ~= nil, KIND or 'none' end
CreateFrame = function() return { RegisterEvent = function() end, SetScript = function(_, _, fn) EVENT = fn end } end
FS = { Config = { Get = function(k) if SET[k] == nil then return true end return SET[k] end, RegisterDefault = function() end,
    OnChange = function(k, fn) CB[k] = fn end },
    ModuleSwitch = { On = function(k) assert(k == 'm.np') return MODULE end, OnChange = function(k, fn) CB[k] = fn end } }
"""
CASES = {
    "on at a dungeon door, the old value back outside": """
        EVENT() assert(CVAR == '0' and WRITES == 0)
        KIND = 'party' EVENT() assert(CVAR == '1' and ForeverSTUwaveDB.plateNamesWas == '0')
        EVENT() assert(WRITES == 1)
        KIND = nil EVENT() assert(CVAR == '0' and ForeverSTUwaveDB.plateNamesWas == nil)
        KIND = 'pvp' EVENT() assert(CVAR == '0', 'a battleground is not a dungeon')""",
    "a player who already has it on keeps it": """
        CVAR = '1' KIND = 'raid' EVENT() KIND = nil EVENT() assert(CVAR == '1' and WRITES == 0)""",
    "combat waits": """
        KIND, COMBAT = 'party', true EVENT() assert(CVAR == '0') COMBAT = false EVENT() assert(CVAR == '1')""",
    "the setting and the module switch it off at once": """
        KIND = 'party' EVENT()
        SET['plates.instanceNames'] = false CB['plates.instanceNames']() assert(CVAR == '0')
        SET['plates.instanceNames'] = true CB['plates.instanceNames']() assert(CVAR == '1')
        MODULE = false CB['m.np']() assert(CVAR == '0')""",
    "a login outside after logging out inside": """
        CVAR, ForeverSTUwaveDB = '1', { plateNamesWas = '0' } EVENT() assert(CVAR == '0')""",
}
bad = 0
for name, body in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(MOCK)
    lua.globals().src = SRC
    try:
        lua.execute("loadstring(src, 'PlateInstance.lua')('forever-stuwave', FS)\n" + body)
        print("ok   ", name)
    except Exception as err:  # noqa: BLE001
        bad += 1
        print("FAIL ", name, "::", err)
print(f"{len(CASES) - bad}/{len(CASES)} plate instance checks passed")
sys.exit(1 if bad else 0)
