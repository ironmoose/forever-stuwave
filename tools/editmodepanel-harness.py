#!/usr/bin/env python3
"""Runs the real Modules/Skins/EditModePanel.lua headless against a mock EditModeManagerFrame (tools/charskin_support.py), its keys
taken from Blizzard_EditMode of the live client.

Pinned: the stock border, the list frame and the divider are held; the chrome sits on the Border frame and the window itself gets NO
new region (it sizes itself to every region it holds); no script hook lands on the window, its show is followed by post-hooks; the check
boxes, buttons and dropdown are skinned and keep their clicks; a setting handed out later is met; a client without the window stays
quiet. The mock is NOT the client.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charskin_support import Harness  # noqa: E402

BLIZZARD = r"""
local blz, tex, fstring = BLZ.blz, BLZ.tex, BLZ.fstring
local build = BuildBlizzard
local GOLD = { 1, 0.82, 0, 1 }

function EM_Check(parent, label, y)
    local f = blz("Frame", nil, parent, 225, 32, "TOPLEFT", 10, y)
    local b = blz("CheckButton", nil, f, 32, 32, "LEFT", 0, 0)
    f.Button = b
    b.NormalTexture, b.CheckedTexture = tex(b, nil, "ARTWORK"), tex(b, nil, "OVERLAY")
    b.GetNormalTexture = function(self) return self.NormalTexture end
    b.GetCheckedTexture = function(self) return self.CheckedTexture end
    b.scripts.OnClick = function() end
    f.Label = fstring(f, nil, label, 14, { 1, 1, 1, 1 })
    return f
end
local function window(name)
    local w = blz("Frame", name, UIParent, 510, 300, "TOP", 0, -100)
    w.shown = false
    w.Title = fstring(w, nil, "HUD Edit Mode", 16, { 1, 1, 1, 1 })
    w.Border = blz("Frame", nil, w, 510, 300, "TOPLEFT", 0, 0)
    w.Border.ignoreInLayout = true
    for _ = 1, 9 do tex(w.Border, nil, "BORDER") end
    return w
end

function BuildBlizzard()
    build()
    for _, n in ipairs({ "EditModeManagerFrame", "EditModeSystemSettingsDialog" }) do _G[n] = nil end
    if EM_NONE then return end
    local w = window("EditModeManagerFrame")
    w.LayoutLabel = fstring(w, nil, "Layout:", 12, GOLD)
    w.ShowGridCheckButton = EM_Check(w, "Show Grid", -60)
    w.SaveChangesButton = blz("Button", nil, w, 200, 22, "BOTTOMRIGHT", -10, 10)
    for _, k in ipairs({ "Left", "Middle", "Right" }) do w.SaveChangesButton[k] = tex(w.SaveChangesButton, nil, "BACKGROUND") end
    w.SaveChangesButton.fs = fstring(w.SaveChangesButton, nil, "Save", 12, GOLD)
    w.SaveChangesButton.scripts.OnClick = function() end
    local a = blz("Frame", nil, w, 490, 200, "TOPLEFT", 10, -90); w.AccountSettings = a
    a.SettingsContainer = blz("Frame", nil, a, 470, 160, "TOPLEFT", 0, 0)
    a.SettingsContainer.BorderArt = blz("Frame", nil, a.SettingsContainer, 470, 160, "TOPLEFT", 0, 0)
    for _ = 1, 8 do tex(a.SettingsContainer.BorderArt, nil, "BORDER") end
    a.SettingsContainer.CastBar = EM_Check(a.SettingsContainer, "Cast Bar", -10)
    a.Expander = blz("Frame", nil, a, 330, 30, "BOTTOM", 0, 0)
    a.Expander.Divider = tex(a.Expander, nil, "ARTWORK")
    local d = window("EditModeSystemSettingsDialog")
    d.Settings = blz("Frame", nil, d, 400, 200, "TOPLEFT", 0, -30)
    d.UpdateDialog = function() end
    EM_BEFORE = { w = #{ w:GetRegions() }, d = #{ d:GetRegions() } }
end
"""

H = Harness({"ButtonSkins": "Core/ButtonSkins.lua", "FieldSkins": "Core/FieldSkins.lua", "CheckSkins": "Core/CheckSkins.lua",
             "Character": "Modules/Skins/Character.lua", "GroupKit": "Modules/Skins/GroupKit.lua",
             "EditModePanel": "Modules/Skins/EditModePanel.lua"}, BLIZZARD)
case = H.case
OPEN = "Fire('PLAYER_ENTERING_WORLD'); FlushTimers()"

case("the stock border, the list frame and the divider are held; the chrome is on the Border frame", f"""
    {OPEN}
    local w = EditModeManagerFrame
    local held, ours = 0, 0
    for _, r in ipairs({{ w.Border:GetRegions() }}) do if r.alpha == 0 then held = held + 1 else ours = ours + 1 end end
    assert(held >= 9 and ours >= 2, 'border: held ' .. held .. ', ours ' .. ours)
    local art = w.AccountSettings.SettingsContainer.BorderArt
    held = 0
    for _, r in ipairs({{ art:GetRegions() }}) do if r.alpha == 0 then held = held + 1 end end
    assert(held >= 8, 'list frame kept')
    assert(w.AccountSettings.Expander.Divider.alpha == 0, 'divider kept')
    assert(w.LayoutLabel.fontPath ~= 'stock.ttf', 'gold label')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("the windows size themselves to their regions, so none is added and none carries a layout key of ours", f"""
    {OPEN}
    assert(#{{ EditModeManagerFrame:GetRegions() }} == EM_BEFORE.w, 'a region was added to the window')
    assert(#{{ EditModeSystemSettingsDialog:GetRegions() }} == EM_BEFORE.d, 'a region was added to the dialog')
    for _, r in ipairs({{ EditModeManagerFrame:GetRegions() }}) do assert(r.ignoreInLayout == nil and r.layoutIndex == nil, 'layout key written') end
""")

case("no show, hide or size script of ours is on the window or its controls", f"""
    {OPEN}
    local w = EditModeManagerFrame
    for _, f in ipairs({{ w, w.ShowGridCheckButton, w.ShowGridCheckButton.Button, w.SaveChangesButton, w.AccountSettings.SettingsContainer }}) do
        for _, script in ipairs({{ 'OnShow', 'OnHide', 'OnSizeChanged' }}) do
            assert(f.scripts[script] == nil and not (f.hooks and f.hooks[script]), script .. ' hooked')
        end
    end
""")

case("the check boxes and buttons are skinned and keep their clicks; a setting handed out later is met", f"""
    {OPEN}
    local w, Kit = EditModeManagerFrame, FS.ControlKit
    for _, b in ipairs({{ w.ShowGridCheckButton.Button, w.AccountSettings.SettingsContainer.CastBar.Button }}) do
        local spec = Kit.Classify(b)
        assert(spec and spec.parts(b), 'check box not skinned')
        assert(b.scripts.OnClick, 'click lost')
    end
    assert(FS.ButtonSkins.Parts(w.SaveChangesButton) and w.SaveChangesButton.scripts.OnClick, 'save key')
    local d = EditModeSystemSettingsDialog
    local late = EM_Check(d.Settings, 'Hide In Combat', 0)
    d:Show(); d:UpdateDialog(); FlushTimers()
    assert(Kit.Classify(late.Button).parts(late.Button), 'late setting not met')
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
""")

case("a client without the window stays quiet", f"""
    EM_NONE = true; Reset()
    {OPEN}
    assert(#DEGRADED == 0, table.concat(DEGRADED, '\\n'))
    EM_NONE = nil
""")

SCENES = {"editmode": f"{OPEN}; EditModeManagerFrame:Show(); FlushTimers(); return DumpOps({{ EditModeManagerFrame }})"}

if __name__ == "__main__":
    raise SystemExit(H.main("edit mode panel", SCENES))
