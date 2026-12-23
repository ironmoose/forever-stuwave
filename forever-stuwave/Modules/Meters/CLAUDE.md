# Meters

Our own damage and healing meter windows, drawn from `C_DamageMeter`. Module switch `m.meters` (Meters); off, nothing is built or registered and the API tables stay defined.

## Key Files
- `MeterData.lua` (`FS.MeterData`) -- the data layer. `D.Read(meterKey, segment)` returns `{ type, segment, rows, ok, secret, reason, note, max, total }`; each row is `{ engine, name, class, mine, total, per, key, rank }`. Mid combat names, amounts and totals are SECRET values: the engine hands the sources over largest first and the layer keeps that order (rank = index) and never compares, adds, indexes or joins one; out of combat they are plain and sorted here. `classFilename` and `isLocalPlayer` are never secret. Events (`DAMAGE_METER_*`, `PLAYER_REGEN_*`, `PLAYER_ENTERING_WORLD`) set a dirty flag; one OnUpdate runs only while dirty (0.25 s throttle); the data is read again 0.5 s after combat ends. The game's own meter is hidden by `SetCVar("damageMeterEnabled", "0")` (setting `meters.hideStock`, default on), out of combat only; `C_DamageMeter` keeps answering with it off. The prior CVar value is kept in `ForeverSTUwaveDB.metersStockWas`. Turning the module off does not give the game's meter back.
- `MeterMenu.lua` (`FS.MeterMenu`) -- the one pick list (meter types, segments): `Open(anchor, items)`, `Close()`, `Choose(i)`. Plain frames.
- `MeterWindow.lua` (`FS.MeterWindow`) -- the windows. List in the profile setting `meters.windows` (`{ id, meter, segment, w, h, x, y, min }`, up to ten; the last one cannot be closed). Each window is a layout editor piece `meters.<id>`; the editor cannot drop a piece, so a closed window's provider goes inert and `UnregisterPiece` is called where it exists. Rows: pool of at most 40, wheel scroll, a thumb, foot "A-B OF N"; `meters.pinMine` (default on) pins the player's own row in the last slot while it is scrolled out of view.

## Rules
- In combat a secret goes only to `FontString:SetText` / `SetFormattedText`, `StatusBar:SetMinMaxValues` / `SetValue` and `AbbreviateLargeNumbers`. Nothing here may test, compare or concatenate one; `D.Read` turns a missing figure into a plain 0 so the window needs no nil check.
- The chrome is `Theme.AddPanelChrome` plus a title wash and rule; the row plate recipe follows `Modules/Skins/DamageMeter.lua` (class ramps from `FS.DamageMeterSkin.RAMPS`). The chamfer snaps to the baked set, so the cut is 6 px.
- The profile codec only carries flat tables for a table valued setting, so `meters.windows` is not part of a shared or exported profile.
- Harness `tools/meters-harness.py` (a mocked world with tripwire secrets); `tools/moduleswitch-harness.py` has the gate rows.
