#!/usr/bin/env python3
"""Link frames and the Party frame style pick (lane uf-c), run through the real FrameStyle.lua, FrameOptions.lua, FrameLink.lua and
PartyStyles.lua over the raid harness's mock client. Both are plain settings, so nothing here draws.

  * Link: picking a partner makes the pair (both keys), copies the picked frame's look onto the other, then a setting changed on
    either frame is written on the other; width is never mirrored; a reset follows; None lets both go;
  * one partner each: linking a frame that has a partner drops the old pair; linking to itself is no link;
  * Copy style and Reset this frame leave the link alone; a profile switch does not mirror;
  * Party style: each pick writes its party settings, STUwave cut corner puts them all back and stores nothing, a pick only
    touches the keys it lists, and an unknown stored value reads as the default;
  * the Style tab rows: the Party Style row and Link with exist, are wired and are listed for the right frames.

    python3 tools/framelink-harness.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


C = _load("raidcells_harness", "raidcells-harness.py")
R = C.R


def _rt():
    rt = C._client(0)
    return rt


def _get(rt, frame, suffix):
    return rt.eval(f"FS.FrameStyle.Get('{frame}', '{suffix}')")


def _set(rt, frame, suffix, value):
    rt.execute(f"FS.FrameStyle.Set('{frame}', '{suffix}', {value})")


def _check_link_pair_and_mirror() -> None:
    rt = _rt()
    assert _get(rt, "target", "link") == "none" and not rt.eval("FS.FrameLink.Get('target')")
    _set(rt, "target", "hpH", 22)
    _set(rt, "target", "w", 300)
    _set(rt, "target", "link", "'focus'")
    assert _get(rt, "focus", "link") == "target", "the other frame did not follow back"
    assert rt.eval("FS.FrameLink.Get('target')") == "focus" and rt.eval("FS.FrameLink.Get('focus')") == "target"
    assert _get(rt, "focus", "hpH") == 22, "linking did not copy the look"
    assert _get(rt, "focus", "w") == 190, "linking copied the width"
    _set(rt, "focus", "hpH", 30)
    assert _get(rt, "target", "hpH") == 30, "a change on the partner did not follow"
    _set(rt, "target", "hpFmt", "'percent'")
    assert _get(rt, "focus", "hpFmt") == "percent"
    _set(rt, "target", "w", 250)
    assert _get(rt, "focus", "w") == 190, "the width was mirrored"
    rt.execute("FS.FrameStyle.Reset('target', 'hpH')")
    assert _get(rt, "focus", "hpH") == 16 and not rt.eval("FS.FrameStyle.IsStored('focus', 'hpH')"), "a reset did not follow"
    # an unrelated frame stays out
    assert _get(rt, "boss", "hpFmt") == "number"
    _set(rt, "target", "link", "'none'")
    assert _get(rt, "focus", "link") == "none" and rt.eval("FS.FrameLink.Get('focus')") is None, "None left the other end linked"
    _set(rt, "target", "hpH", 12)
    assert _get(rt, "focus", "hpH") == 16, "an unlinked frame followed"
    R._assert_quiet(rt)


def _check_one_partner_each() -> None:
    rt = _rt()
    _set(rt, "target", "link", "'focus'")
    _set(rt, "player", "link", "'focus'")
    assert _get(rt, "focus", "link") == "player" and _get(rt, "player", "link") == "focus"
    assert _get(rt, "target", "link") == "none", "the old partner kept the link"
    _set(rt, "player", "alpha", 70)
    assert _get(rt, "focus", "alpha") == 70 and _get(rt, "target", "alpha") == 100
    _set(rt, "boss", "link", "'boss'")
    assert _get(rt, "boss", "link") == "none", "a frame linked to itself"
    R._assert_quiet(rt)


def _check_copy_and_reset_keep_link() -> None:
    rt = _rt()
    _set(rt, "target", "link", "'focus'")
    rt.execute("FS.FrameOptions.Copy('boss', 'target')")
    assert _get(rt, "target", "link") == "focus" and _get(rt, "focus", "link") == "target", "Copy style changed the link"
    rt.execute("FS.FrameOptions.ResetFrame('target')")
    assert _get(rt, "target", "link") == "focus", "Reset this frame dropped the link"
    R._assert_quiet(rt)


def _check_profile_switch_does_not_mirror() -> None:
    rt = _rt()
    _set(rt, "target", "link", "'focus'")
    _set(rt, "target", "hpH", 20)
    rt.execute("FS.Config.NewProfile('Other')")
    rt.execute("FS.Config.SetActiveProfile('Other')")
    assert _get(rt, "target", "link") == "none" and _get(rt, "target", "hpH") == 16, "the new profile kept the old settings"
    rt.execute("FS.Config.SetActiveProfile('Default')")
    assert _get(rt, "target", "hpH") == 20 and _get(rt, "focus", "hpH") == 20 and _get(rt, "focus", "link") == "target"
    R._assert_quiet(rt)


def _party_keys(rt):
    return {k: _get(rt, "party", k) for k in ("hpStyle", "mpStyle", "hpH", "mpH", "hpFmt", "mpFmt", "bgAlpha")}


def _check_party_styles() -> None:
    rt = _rt()
    today = _party_keys(rt)
    assert today["hpStyle"] == "laser" and today["hpH"] == 9 and today["mpH"] == 9, today
    assert _get(rt, "party", "frameStyle") == "og" and not rt.eval("FS.FrameStyle.IsStored('party', 'frameStyle')")
    _set(rt, "party", "frameStyle", "'minimal'")
    now = _party_keys(rt)
    assert now["hpH"] == 3 and now["mpH"] == 0 and now["hpFmt"] == "none" and now["bgAlpha"] == 0, now
    assert now["hpStyle"] == "flat" and now["mpStyle"] == "flat", now
    _set(rt, "party", "frameStyle", "'arcade'")
    now = _party_keys(rt)
    assert now["hpStyle"] == "led" and now["hpH"] == 12 and now["mpH"] == 5 and now["hpFmt"] == "number" and now["bgAlpha"] == 100, now
    assert rt.eval("FS.FrameStyle.IsStored('party', 'frameStyle')")
    _set(rt, "party", "frameStyle", "'fighting'")
    now = _party_keys(rt)
    assert now["hpStyle"] == "slant" and now["hpH"] == 14 and now["mpH"] == 6 and now["hpFmt"] == "percent", now   # a key it does not list: back to today
    _set(rt, "party", "alpha", 60)   # a key no pick writes is left alone
    _set(rt, "party", "frameStyle", "'og'")
    assert _party_keys(rt) == today, _party_keys(rt)
    assert _get(rt, "party", "alpha") == 60, "a pick touched a key it does not list"
    for suffix in ("hpStyle", "hpH", "mpH", "hpFmt", "bgAlpha", "frameStyle"):
        assert not rt.eval(f"FS.FrameStyle.IsStored('party', '{suffix}')"), f"{suffix} stayed stored after STUwave cut corner"
    # the unit frames' own pick is not a preset
    _set(rt, "target", "frameStyle", "'arcade'")
    assert _get(rt, "target", "hpH") == 16, "a unit frame's style pick wrote party-style settings"
    # an unknown stored value reads as the default
    _set(rt, "party", "frameStyle", "'nonsense'")
    assert rt.eval("FS.PartyStyles.Current()") == "og"
    R._assert_quiet(rt)


def _check_config_rows() -> None:
    rt = _rt()
    # the config page is not loaded in this runtime: the rows are patched into Bars.SECTIONS by ConfigPageParty.lua, checked
    # on the file itself so a rename of the row or of the section fails here
    page = (R.ADDON / "Modules/Config/ConfigPageParty.lua").read_text(encoding="utf-8")
    for text in ('suffix = "frameStyle"', 'frames = { "party" }', "options = styles.OPTIONS", 'suffix = "link"', "options = link.OPTIONS", "Bars.WIRED.party.frameStyle = true"):
        assert text in page, text
    bars = (R.ADDON / "Modules/Config/ConfigPageBars.lua").read_text(encoding="utf-8")
    assert 'kind = "copy"' in bars and 'frameStyle", label = "Style"' in bars, "the rows this lane patches next to moved"
    ids = [rt.eval("FS.PartyStyles.OPTIONS")[i][1] for i in (1, 2, 3, 4)]
    assert ids == ["og", "fighting", "arcade", "minimal"], ids
    R._assert_quiet(rt)


def main() -> int:
    cases = [
        ("link: pair, copy, mirror, reset, None", _check_link_pair_and_mirror),
        ("link: one partner each", _check_one_partner_each),
        ("link: Copy style and Reset this frame keep it", _check_copy_and_reset_keep_link),
        ("link: a profile switch does not mirror", _check_profile_switch_does_not_mirror),
        ("party style: each pick and the way back", _check_party_styles),
        ("style tab rows exist", _check_config_rows),
    ]
    failures = 0
    for label, fn in cases:
        try:
            fn()
            print(f"PASS  {label}")
        except Exception as exc:  # noqa: BLE001 - report every case
            failures += 1
            print(f"FAIL  {label}: {type(exc).__name__}: {exc}")
    print(f"{len(cases) - failures}/{len(cases)} link and party style checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
