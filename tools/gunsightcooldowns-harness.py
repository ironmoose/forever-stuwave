#!/usr/bin/env python3
"""Runs the real GunsightCooldowns.lua (the Gunsight "Cooldowns" area module, the HOTLIST look of the design mockup
debug/cooldown-manager-mockup-2026-11-29, look C) headless on the Target debuffs harness world.

What is pinned here:

  * the seam: the module registers as "cooldowns", nothing is built before the areas call build, the area picker lists
    it, the real areas put it on the backing plate and hide it with no target;
  * the spell list: the spellbook's non passive spells the generated CooldownData lists with a cooldown at or over the
    minimum setting, one entry per name;
  * timing: out of combat the plain cooldown is exact and teaches the length; in combat (secret timing, plain isActive
    true) our own cast and the data's length time the row; a plain isActive false drops a row at once; a secret cast id
    is ignored; a shared category (the shocks) cools the other members;
  * drawing: at most four rows, soonest first, at the mockup's offsets; time text and a bar filling toward the READY
    mark, amber at 3 s or less; a spell that comes back moves to the strip, newest first, with a 0.35 s white pop that
    the flash setting turns off;
  * motion: one OnUpdate only while a row or a pop is live, stopped by onHide; a cast while hidden is still counted;
  * the config window sample, the generated data file, the toc order.

It is NOT the real client: the spellbook API's shape, whether isActive stays plain in combat on every spell, and how the
rows look at the live scales are in-game checks.

    python3 tools/gunsightcooldowns-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

try:
    from lupa.luajit21 import LuaError, LuaRuntime
except ImportError:
    sys.exit("lupa is missing; see parse-gate.py for the venv recipe.")

HERE = Path(__file__).resolve().parent
ADDON = HERE.parent / "forever-stuwave"
MODULE = ADDON / "Modules/CombatHud/GunsightCooldowns.lua"
DATA = ADDON / "Modules/CombatHud/CooldownData.lua"
CONFIGPAGE = ADDON / "Modules/Config/ConfigPageGunsight.lua"
TOC = ADDON / "forever-stuwave.toc"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dots = _load("gunsightdots_harness", "gunsightdots-harness.py")
tips = dots.tips

CASES: list[tuple[str, str]] = []


def case(name: str):
    def deco(body: str):
        CASES.append((name, body))
        return body
    return deco


# A small spellbook and client: id, name, data length (s), category or nil, passive.
PRELUDE = r"""
local K = 1.28
local RECT = { x = 1213, y = 500, w = 202, h = 128 }
local LOWER = { x = 1213, y = 632, w = 202, h = 128 }
local function near3(a, b, what) near(a, b, what, 1e-3) end

local function boom() error("secret value touched", 2) end
SECRETV = setmetatable({}, { __lt = boom, __le = boom, __add = boom, __sub = boom, __mul = boom, __div = boom,
    __concat = boom, __len = boom, __unm = boom, __index = boom, __call = boom, __eq = boom })

BOOK = {
    { id = 72, name = "Shield Bash", len = 12 },
    { id = 2687, name = "Bloodrage", len = 60 },
    { id = 676, name = "Disarm", len = 60 },
    { id = 5246, name = "Intimidating Shout", len = 180 },
    { id = 6572, name = "Revenge", len = 5 },
    { id = 100, name = "Charge", len = 15 },
    { id = 8042, name = "Earth Shock", len = 6, cat = 19 },
    { id = 8050, name = "Flame Shock", len = 6, cat = 19 },
    { id = 78, name = "Heroic Strike", len = nil },
    { id = 12296, name = "Anger Management", len = 30, passive = true },
    { id = 2457, name = "Battle Stance", len = 1 },
}
CDS = {}            -- id -> { start, dur } plain, or "secret", or nil (ready)
ACTIVE = {}         -- id -> isActive override (true / false / SECRETV)

local function bookWorld()
    local len, cat = {}, {}
    for _, s in ipairs(BOOK) do
        if s.len then len[s.id] = s.len end
        if s.cat then cat[s.id] = { s.cat, s.len } end
    end
    FS.CooldownData = { len = len, cat = cat, build = "test" }
    Enum = { SpellBookSpellBank = { Player = 0, Pet = 1 }, SpellBookItemType = { Spell = 1 } }
    C_SpellBook = {
        GetNumSpellBookSkillLines = function() return 1 end,
        GetSpellBookSkillLineInfo = function(i) return { itemIndexOffset = 0, numSpellBookItems = #BOOK, shouldHide = false, isGuild = false } end,
        GetSpellBookItemInfo = function(slot, bank)
            check(bank == 0, "the player bank")
            local s = BOOK[slot]
            return { spellID = s.id, actionID = s.id, itemType = 1, name = s.name, isPassive = s.passive == true, isOffSpec = false }
        end,
    }
    local names = {}
    for _, s in ipairs(BOOK) do names[s.id] = s.name end
    names[8044] = "Earth Shock"     -- a higher rank, cast by id
    C_Spell = {
        GetSpellName = function(id) return names[id] end,
        GetSpellTexture = function(id) return 100000 + id end,
        GetSpellCooldown = function(id)
            local c = CDS[id]
            local a = ACTIVE[id]
            if c == "secret" then return { startTime = SECRETV, duration = SECRETV, isActive = a == nil and true or a } end
            if c then return { startTime = c[1], duration = c[2], isActive = a == nil and (NOW < c[1] + c[2]) or a } end
            return { startTime = 0, duration = 0, isActive = a == nil and false or a }
        end,
    }
end

local function boot(opts)
    opts = opts or {}
    resetWorld()
    CDS, ACTIVE = {}, {}
    IN_COMBAT = opts.combat == true
    SetScreen(1440)
    ForeverSTUwaveDB = {}
    FS.IsSecret = function(v) return rawequal(v, SECRETV) end
    stubTheme_()
    loadSpellTips(HELPERS_SRC)
    if opts.realareas then assert(loadstring(HAS_TARGET_SRC, "@Theme.lua"))() end
    loadAddonFile(LAYOUT_SRC, "Core/Layout.lua")
    loadAddonFile(CONFIG_SRC, "Core/Config.lua")
    loadAddonFile(GUNSIGHT_SRC, "Modules/CombatHud/Gunsight.lua")
    MODULES = {}
    if opts.realareas then
        loadAddonFile(AREAS_SRC, "Modules/CombatHud/GunsightAreas.lua")
    else
        FS.GunsightAreas = {
            RegisterModule = function(id, spec) MODULES[id] = spec; return true end,
            AreaOf = function() return nil end,
            OnAreaChanged = function() end,
        }
    end
    UnitClass = function() return "Warrior", "WARRIOR" end
    TARGET_EXISTS = true
    UnitExists = function(u) return u == "target" and TARGET_EXISTS end
    bookWorld()
    loadAddonFile(MODULE_SRC, "Modules/CombatHud/GunsightCooldowns.lua")
    fire("ADDON_LOADED", "forever-stuwave")
    if opts.combat then IN_COMBAT = false end
    fire("PLAYER_LOGIN")
    IN_COMBAT = opts.combat == true
    return FS.GunsightCooldowns
end

local function mount(area, rect)
    local host = CreateFrame("Frame", "Host_cooldowns", FS.Gunsight.root)
    local spec = MODULES.cooldowns
    check(spec, "cooldowns is not registered")
    local frame = spec.build(host)
    spec.seat(rect or RECT)
    frame:Show()
    spec.onShow(area or "upper")
    return FS.GunsightCooldowns.module, spec
end

local function cast(id) fire("UNIT_SPELLCAST_SUCCEEDED", "player", "cast-guid", id) end
local function shownRows(m) local n = 0 for _, r in ipairs(m.rows) do if r.frame:IsShown() then n = n + 1 end end return n end
local function shownStrip(m) local n = 0 for _, c in ipairs(m.strip) do if c.frame:IsShown() then n = n + 1 end end return n end
local function step(total, dt) local t = 0 while t < total - 1e-9 do tick(dt) t = t + dt end end
"""


case("registers_cooldowns_and_builds_nothing_before_build")(r"""
local CD = boot()
check(MODULES.cooldowns, "the module registered as cooldowns")
for _, fn in ipairs({ "build", "seat", "onShow", "onHide" }) do check(type(MODULES.cooldowns[fn]) == "function", fn .. " is a function") end
check(type(MODULES.cooldowns.preview) == "table", "it offers the config window sample")
check(CD.registered == true, "registered reads true")
for _, f in ipairs(FRAMES) do check(f.name ~= "ForeverSTUwaveGunsightCooldowns", "built at load") end
local ids = {}
for _, id in ipairs(FS.Gunsight.AREA_IDS) do ids[id] = true end
check(ids.cooldowns, "the area picker lists cooldowns")
""")

case("the_list_is_the_books_data_spells_over_the_minimum")(r"""
local CD = boot()
local want = { ["Shield Bash"] = true, Bloodrage = true, Disarm = true, ["Intimidating Shout"] = true, Revenge = true,
    Charge = true, ["Earth Shock"] = true, ["Flame Shock"] = true }
for name in pairs(want) do check(CD.byName[name], name .. " is listed") end
check(not CD.byName["Heroic Strike"], "a spell without data is left out")
check(not CD.byName["Anger Management"], "a passive is left out")
check(not CD.byName["Battle Stance"], "a cooldown under the 4 s minimum is left out")
FS.Config.Set("gunsight.cooldowns.min", 13)
check(not CD.byName["Shield Bash"] and not CD.byName.Revenge and CD.byName.Charge, "the minimum setting rebuilds the list")
""")

case("out_of_combat_rows_are_exact_soonest_first_at_the_mockup_offsets")(r"""
local CD = boot()
local m = mount()
local L = CD.L
CDS[72] = { NOW - 4, 12 }          -- 8 s left
CDS[2687] = { NOW - 10, 60 }       -- 50 s
CDS[6572] = { NOW - 2.6, 5 }       -- 2.4 s
CDS[5246] = { NOW - 46, 180 }      -- 134 s
CDS[676] = { NOW - 1, 60 }         -- 59 s
CDS[100] = { NOW, 1.5 }            -- the global cooldown only
fire("SPELL_UPDATE_COOLDOWN")
check(isVisible(m.body), "the module shows")
check(shownRows(m) == 4, "four rows at most, got " .. shownRows(m))
local want = { { "Revenge", "2.4s" }, { "Shield Bash", "8s" }, { "Bloodrage", "50s" }, { "Disarm", "59s" } }
for i, w in ipairs(want) do
    local row = m.rows[i]
    check(row.of == w[1], "row " .. i .. " is " .. w[1] .. ", got " .. tostring(row.of))
    check(row.time.text == w[2], "row " .. i .. " time " .. w[2] .. ", got " .. tostring(row.time.text))
    check(row.name.text == string.upper(w[1]), "row " .. i .. " name in capitals")
    local cy = RECT.y + L.ROW_Y + L.ROW_PITCH * (i - 1)
    local cx, y = imgCenter(row.chip.frame)
    near3(cx, RECT.x + L.CHIP_DX + L.CHIP / 2, "row " .. i .. " chip x"); near3(y, cy, "row " .. i .. " chip y")
    near3(row.chip.frame:GetWidth(), L.CHIP * K, "chip size")
    local tl, ty = imgRect(row.time)
    near3(tl, RECT.x + L.TIME_DX, "time x"); near3(ty, cy, "time y")
    local bl, bt, bw, bh = imgRect(row.track)
    near3(bl, RECT.x + L.BAR_DX, "track x"); near3(bw, L.BAR_W, "track width"); near3(bt + bh / 2, cy, "track y")
    local mx = imgCenter(row.mark)
    near3(mx, RECT.x + L.BAR_DX + L.BAR_W, "the READY mark sits at the bar's end")
    check(row.chip.frame.icon.path == 100000 + CD.byName[w[1]].id, "row " .. i .. " wears the spell's icon")
end
local _, _, fw = imgRect(m.rows[2].fill)
near3(fw, L.BAR_W * (4 / 12), "the bar fills toward READY: 4 of 12 s gone")
check(m.rows[1].time.textColor[1] == CD.K.amber[1] and m.rows[2].time.textColor[1] == CD.K.white[1], "amber at 3 s or less, white above")
check(not CD.byName.Charge.cooling, "the global cooldown alone is not a row")
""")

case("in_combat_a_cast_is_timed_by_the_data_and_comes_back_with_a_pop")(r"""
local CD = boot()
local m = mount()
IN_COMBAT = true
fire("PLAYER_REGEN_DISABLED")
check(not isVisible(m.body), "nothing cooling, nothing shown")
cast(72)
CDS[72] = "secret"
check(shownRows(m) == 1 and m.rows[1].of == "Shield Bash", "the cast made a row")
check(m.rows[1].time.text == "12s", "12 s from the data, got " .. tostring(m.rows[1].time.text))
check(onUpdateFrames() >= 1, "a row ticks")
step(9.5, 0.05)
check(m.rows[1].time.text == "2.5s", "counts down in combat, got " .. tostring(m.rows[1].time.text))
check(m.rows[1].time.textColor[1] == CD.K.amber[1], "and turns amber")
step(2.6, 0.05)
check(shownRows(m) == 0, "the row leaves when the ledger runs out")
check(shownStrip(m) == 1 and m.strip[1].iconOf == "Shield Bash", "the spell sits in the READY strip")
check(m.strip[1].pop:IsShown(), "with the white pop")
step(0.4, 0.05)
check(not m.strip[1].pop:IsShown(), "the pop is gone after 0.35 s")
local ticking = false
for _, f in ipairs(FRAMES) do if f.scripts.OnUpdate then ticking = true end end
check(not ticking, "nothing ticks once still")
""")

case("a_plain_inactive_cooldown_drops_a_row_in_combat")(r"""
local CD = boot()
local m = mount()
IN_COMBAT = true
cast(2687)
CDS[2687] = "secret"
check(m.rows[1].of == "Bloodrage", "a row")
ACTIVE[2687] = false
step(0.2, 0.1)
check(shownRows(m) == 0, "a plain isActive false is ready, whatever the ledger says")
""")

case("secrets_are_never_compared")(r"""
local CD = boot()
local m = mount()
IN_COMBAT = true
cast(SECRETV)
check(shownRows(m) == 0, "a secret cast id is ignored")
cast(676)
CDS[676] = "secret"
ACTIVE[676] = SECRETV
step(0.3, 0.1)
check(m.rows[1].of == "Disarm" and m.rows[1].time.text == "60s", "a secret isActive leaves the ledger in charge")
check(next(DEGRADED) == nil, "no degrade: " .. tostring(next(DEGRADED)))
""")

case("a_shared_category_cools_its_other_members")(r"""
local CD = boot()
local m = mount()
IN_COMBAT = true
cast(8044)
CDS[8042], CDS[8050] = "secret", "secret"
check(shownRows(m) == 2, "Earth Shock (rank 2 by name) and Flame Shock, got " .. shownRows(m))
local names = { [m.rows[1].of] = true, [m.rows[2].of] = true }
check(names["Earth Shock"] and names["Flame Shock"], "both shocks")
""")

case("out_of_combat_learns_the_real_length")(r"""
local CD = boot()
local m = mount()
cast(72)
CDS[72] = { NOW, 10 }              -- a talent: 10 s, not the data's 12
fire("SPELL_UPDATE_COOLDOWN")
check(CD.byName["Shield Bash"].learned == 10, "the plain read taught 10 s")
IN_COMBAT = true
step(5, 0.1)
cast(72)
CDS[72] = "secret"
step(0.1, 0.1)
check(m.rows[1].time.text == "10s", "the next cast in combat uses it, got " .. tostring(m.rows[1].time.text))
""")

case("hidden_stops_the_ticker_and_keeps_the_ledger")(r"""
local CD = boot()
local m, spec = mount()
IN_COMBAT = true
cast(72)
CDS[72] = "secret"
spec.onHide("upper")
check(not m.ticking and not isVisible(m.body), "onHide stops and hides")
local ticking = false
for _, f in ipairs(FRAMES) do if f.scripts.OnUpdate then ticking = true end end
check(not ticking, "no OnUpdate while hidden")
cast(2687)
CDS[2687] = "secret"
tick(3)
spec.onShow("upper")
check(shownRows(m) == 2 and m.rows[1].of == "Shield Bash" and m.rows[1].time.text == "9s", "casts while hidden count")
""")

case("the_flash_setting_turns_the_pop_off")(r"""
local CD = boot()
local m = mount()
FS.Config.Set("gunsight.cooldowns.flash", false)
IN_COMBAT = true
cast(6572)
CDS[6572] = "secret"
step(5.2, 0.1)
check(shownStrip(m) == 1 and not m.strip[1].pop:IsShown(), "back, no pop")
""")

case("the_config_window_sample")(r"""
local CD = boot()
local m, spec = mount()
check(spec.preview.show("upper") == true, "the sample shows")
check(shownRows(m) == 3 and shownStrip(m) == 2, "three cooling, two back, got " .. shownRows(m) .. "/" .. shownStrip(m))
check(m.rows[1].of == "Strike", "soonest first")
spec.preview.hide()
check(shownRows(m) == 0 and shownStrip(m) == 0, "gone with the hover")
""")

case("the_real_areas_plate_it_and_hide_it_with_no_target")(r"""
boot({ realareas = true })
local Areas = FS.GunsightAreas
FS.Gunsight.SetArea("upper", "cooldowns")
check(Areas.AreaOf("cooldowns") == "upper", "the upper area holds Cooldowns, got " .. tostring(Areas.AreaOf("cooldowns")))
check(Areas.Plate("upper"):IsShown(), "it sits on the backing plate")
TARGET_EXISTS = false
fire("PLAYER_TARGET_CHANGED")
check(Areas.AreaOf("cooldowns", true) == nil, "no target hides it")
check(not FS.GunsightCooldowns.module.active, "and onHide fired")
TARGET_EXISTS = true
fire("PLAYER_TARGET_CHANGED")
check(FS.GunsightCooldowns.module.active, "a target brings it back")
check(next(DEGRADED) == nil, "no degrade: " .. tostring(next(DEGRADED)))
""")


def static_checks() -> list[tuple[str, str | None]]:
    out: list[tuple[str, str | None]] = []
    toc = [ln.strip() for ln in TOC.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    try:
        d = toc.index("Modules/CombatHud/CooldownData.lua")
        g = toc.index("Modules/CombatHud/GunsightCooldowns.lua")
        out.append(("toc_data_before_module", None if d < g else "CooldownData.lua must load before GunsightCooldowns.lua"))
        for dep in ("Modules/CombatHud/Gunsight.lua", "Modules/CombatHud/GunsightAreas.lua", "Core/FrameHelpers.lua"):
            out.append((f"toc_after_{Path(dep).stem}", None if toc.index(dep) < g else f"must load after {dep}"))
        c = toc.index("Modules/Config/ConfigPageGunsight.lua")
        out.append(("toc_before_config_page", None if g < c else "must load before ConfigPageGunsight.lua"))
    except ValueError as e:
        out.append(("toc_order", str(e)))
    raw = TOC.read_bytes()
    out.append(("toc_stays_crlf", None if raw.count(b"\r\n") == raw.count(b"\n") else "forever-stuwave.toc must stay CRLF"))
    data = DATA.read_text(encoding="utf-8")
    out.append(("data_is_generated", None if data.startswith("-- Generated by tools/assets/cooldown_data.py")
                else "CooldownData.lua must come from the generator"))
    body = [ln for ln in data.splitlines() if not ln.startswith("--")]
    bad = [ln for ln in body if re.search(r"[A-Za-z]", ln) and not re.match(r"^(local |\}|FS\.CooldownData)", ln)]
    out.append(("data_is_numbers_only", None if not bad else f"non numeric data lines: {bad[:3]}"))
    for sid, want in ((2687, "60"), (72, "12"), (5246, "180")):
        m = re.search(rf"\[{sid}\] = ([0-9.]+),", data)
        out.append((f"data_{sid}", None if m and m.group(1) == want else f"{sid} should be {want} s, got {m and m.group(1)}"))
    src = MODULE.read_text(encoding="utf-8")
    for pat in ("COMBAT_LOG_EVENT_UNFILTERED", "SecureActionButtonTemplate", "UIParent"):
        out.append((f"source_never_uses_{pat}", None if pat not in src else f"GunsightCooldowns.lua mentions {pat}"))
    page = CONFIGPAGE.read_text(encoding="utf-8")
    out.append(("config_page_labels_it", None if 'cooldowns = "Cooldowns"' in page else "the area picker has no label for it"))
    return out


def run_case(name: str, body: str) -> str | None:
    lua = LuaRuntime(unpack_returned_tuples=True, register_eval=False)
    lua.execute(dots.MOCK)
    g = lua.globals()
    g.HELPERS_SRC = tips.HELPERS.read_text(encoding="utf-8")
    g.LAYOUT_SRC = dots.LAYOUT.read_text(encoding="utf-8")
    g.CONFIG_SRC = dots.CONFIG.read_text(encoding="utf-8")
    g.GUNSIGHT_SRC = dots.GUNSIGHT.read_text(encoding="utf-8")
    g.AREAS_SRC = dots.AREAS.read_text(encoding="utf-8")
    g.MODULE_SRC = MODULE.read_text(encoding="utf-8")
    g.HAS_TARGET_SRC = dots._load_gunsight_harness().theme_target_rule_lua()
    try:
        lua.execute(PRELUDE + "\n" + body)
    except LuaError as e:
        return str(e)
    return None


def main() -> int:
    failures = 0
    for name, body in CASES:
        err = run_case(name, body)
        if err is None:
            print(f"ok    {name}")
        else:
            failures += 1
            print(f"FAIL  {name}\n      " + err.replace("\n", "\n      "))
    statics = static_checks()
    for name, err in statics:
        if err is None:
            print(f"ok    {name}")
        else:
            failures += 1
            print(f"FAIL  {name}\n      {err}")
    total = len(CASES) + len(statics)
    print(f"\n{total - failures}/{total} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
