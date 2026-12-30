#!/usr/bin/env python3
"""Runs the real chat files headless (the chat world of tools/themeiron_support.py) and checks the tab strip's own behaviour:

  * with no saved order the comms tab leads and the rest keep the dock's order; a saved order seats the tabs, an unknown one last
  * dragging a tab opens a gap where it would land, saves the order on release and never calls a dock function; up and down do nothing
  * the unread mark follows the client's own tab flash, never marks the open tab, goes when the tab is opened and has a switch
  * the whisper setting writes the client's option only when one is picked, and Game setting puts the old value back

A recording mock, NOT the client.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import themeiron_support as TI  # noqa: E402

EXTRA = r"""
local function window(i, name)
    local f = CreateFrame("ScrollingMessageFrame", "ChatFrame" .. i)
    function f:GetID() return i end
    f.shown, f.name, f.rect = false, name, { l = 100, t = 120, w = 510, h = 310 }
    local tab = CreateFrame("Button", "ChatFrame" .. i .. "Tab", UIParent)
    function tab:GetID() return i end
    return f
end
NAMES = { "General", "Combat Log", "Voice", "comms", "trade" }
DOCK = { ChatFrame1, ChatFrame2, window(4, "comms"), window(5, "trade") }
FCFDock_GetChatFrames = function() local t = {} for i, f in ipairs(DOCK) do t[i] = f end return t end
GetChatWindowInfo = function(id) return NAMES[id], 14 end
DOCKCALLS = 0
FCF_StartAlertFlash, FCF_StopAlertFlash = function() end, function() end
FCF_SelectDockFrame = function(cf) for _, f in ipairs(DOCK) do f.shown = f == cf end end
CVARS = { whisperMode = "popout" }
GetCVar = function(k) return CVARS[k] end
SetCVar = function(k, v) CVARS[k] = v return true end
hooksecurefunc = function(name, fn) local old = _G[name] _G[name] = function(...) old(...) fn(...) end end
CURSOR = 0
GetCursorPosition = function() return CURSOR, 0 end
function Order()
    local out = {}
    for _, p in ipairs(Chat.termTabs.pills) do if p.shown then out[#out + 1] = p.label.text end end
    return table.concat(out, " ")
end
function Pill(name) for _, p in ipairs(Chat.termTabs.pills) do if p.shown and p.label.text == name then return p end end end
function Left(p) return __rectOf(p).l - __rectOf(Chat.termTabs).l end
function DragTo(name, x)
    local p = Pill(name)
    CURSOR = __rectOf(p).l + 5
    p._scripts.OnDragStart(p)
    CURSOR = __rectOf(Chat.termTabs).l + x + 5
    p._scripts.OnUpdate(p)
    return p
end
"""


def world(pick="synthwave", db=""):
    lua = TI.chat_world(pick)
    lua.execute(EXTRA)
    lua.execute("ForeverSTUwaveDB = ForeverSTUwaveDB or {} " + db)
    lua.execute("local f = getmetatable(CreateFrame('Frame')).__index f.GetEffectiveScale = f.GetEffectiveScale or function() return 1 end "
                "f.RegisterForDrag = f.RegisterForDrag or function(self, b) self.drag = b end "
                "f.GetFrameLevel = f.GetFrameLevel or function(self) return self.level or 1 end")
    TI.build_chat(lua, TI.CHAT_RECT)
    lua.execute("Chat.HookTabSelection() Chat.ApplyDockState()")
    return lua


def order_case(pick):
    lua = world(pick)
    lua.execute("""
        assert(Order() == 'comms general combat log trade', Order())
        ForeverSTUwaveDB.chatTabOrder = { 'trade', 'general' }
        Chat.ApplyDockState()
        assert(Order() == 'trade general combat log comms', Order())
    """)


def drag_case(pick):
    lua = world(pick)
    lua.execute("""
        local general, log = Left(Pill('general')), Left(Pill('combat log'))
        local selected = 0
        hooksecurefunc('FCF_SelectDockFrame', function() selected = selected + 1 end)
        local p = DragTo('comms', 1000)
        assert(Left(Pill('general')) < general, 'the others did not close up')
        assert(Order() == 'comms general combat log trade', 'nothing is saved before the release')
        CURSOR = __rectOf(Chat.termTabs).l + Left(Pill('general')) + 40 + 5
        p._scripts.OnUpdate(p)
        assert(Left(Pill('combat log')) - Left(Pill('general')) > Pill('general').w, 'no gap')
        p._scripts.OnDragStop(p)
        assert(p._scripts.OnUpdate == nil, 'still dragging')
        assert(Order() == 'general comms combat log trade', Order())
        assert(table.concat(ForeverSTUwaveDB.chatTabOrder, ',') == 'general,comms,combat log,trade')
        assert(selected == 0, 'a drag picked a tab')
        assert(DOCK[1] == ChatFrame1 and DOCK[3].name == 'comms', 'the dock was reordered')
        for i = 2, 4 do assert(Left(Chat.termTabs.pills[i]) > Left(Chat.termTabs.pills[i - 1]), 'row not seated') end
    """)


def rebuild_case():
    world().execute("""
        local p = DragTo('comms', 1000)
        Chat.ApplyDockState()
        assert(Chat.pillDrag and Chat.pillDrag.pill == p, 'the rebuild dropped the drag')
        p._scripts.OnUpdate(p)
        p._scripts.OnDragStop(p)
        assert(Order() == 'general combat log trade comms', Order())
        -- hidden in the middle of a drag (the chat is minimised): it ends
        p = DragTo('trade', 0)
        p._scripts.OnHide(p)
        assert(Chat.pillDrag == nil and p._scripts.OnUpdate == nil)
    """)


def flick_case():
    world().execute("""
        -- a quick flick: the client calls it a drag only near its end, and no frame passes before the release
        local p = Pill('trade')
        CURSOR = __rectOf(p).l + 5
        p._scripts.OnMouseDown(p, 'LeftButton')
        CURSOR = __rectOf(Chat.termTabs).l + 5
        p._scripts.OnDragStart(p)
        p._scripts.OnDragStop(p)
        assert(Order():find('^trade'), 'the flick was lost: ' .. Order())
        assert(Chat.pillDrag == nil and p._scripts.OnUpdate == nil)
    """)


def unread_case():
    world().execute("""
        FCF_StartAlertFlash(DOCK[4])
        local p = Pill('trade')
        assert(p.pip and p.pip.shown, 'no mark')
        assert(Chat.activeChatFrame == DOCK[3], 'comms opens first')
        FCF_StartAlertFlash(DOCK[3])
        assert(not (Pill('comms').pip and Pill('comms').pip.shown), 'the open tab is marked')
        FS.Config.Set('chat.unread', false)
        assert(not p.pip.shown, 'the switch does nothing')
        FS.Config.Set('chat.unread', true)
        assert(p.pip.shown, 'the mark did not come back')
        FCF_SelectDockFrame(DOCK[4])
        assert(not Pill('trade').pip.shown and not Chat.unread[DOCK[4]], 'the mark stays on an opened tab')
        FCF_StartAlertFlash(DOCK[3]); FCF_StopAlertFlash(DOCK[3])
        assert(not Pill('comms').pip.shown, 'the client stopped its flash')
    """)


def whisper_case():
    world().execute("""
        assert(CVARS.whisperMode == 'popout', 'the option was written with nothing picked')
        FS.Config.Set('chat.whispers', 'inline')
        assert(CVARS.whisperMode == 'inline', CVARS.whisperMode)
        FS.Config.Set('chat.whispers', 'popout_and_inline')
        FS.Config.Set('chat.whispers', 'game')
        assert(CVARS.whisperMode == 'popout', 'the old value did not come back: ' .. CVARS.whisperMode)
        CVARS.whisperMode = 'inline'
        Chat.ApplyWhispers()
        assert(CVARS.whisperMode == 'inline', 'the game setting was fought')
    """)


CASES = [
    ("comms leads with nothing saved; a saved order seats the tabs", lambda: order_case("synthwave")),
    ("the same under an iron theme", lambda: order_case("viking")),
    ("a drag opens a gap, saves on release, and leaves the dock alone", lambda: drag_case("synthwave")),
    ("the same under an iron theme", lambda: drag_case("viking")),
    ("a rebuild keeps the drag, a hidden strip ends it", rebuild_case),
    ("a quick flick moves the tab", flick_case),
    ("the unread mark follows the client's flash and its switch", unread_case),
    ("the whisper setting writes the client's option and gives it back", whisper_case),
]

if __name__ == "__main__":
    bad = 0
    for name, fn in CASES:
        try:
            fn()
            print("ok   ", name)
        except Exception as err:  # noqa: BLE001
            bad += 1
            print("FAIL ", name, "::", err)
    print(f"{len(CASES) - bad}/{len(CASES)} chat tab checks passed")
    raise SystemExit(1 if bad else 0)
