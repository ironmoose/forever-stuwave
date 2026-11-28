"""Shared helpers for tools/ironwindows-harness.py: run a window skin harness's scenes under a picked theme.

The window skin harnesses (tools/*skin-harness.py) mock the client and dump what a skin draws (charskin_support.DumpOps), but
they load Synthwave only. This puts the real Core/ThemeChromeData.lua, ThemeTokens.lua and ThemeMaterials.lua and a stub
Config into the same load, applies a theme pick right after the controls kit loads (so its Theme.OnRebind hook is registered)
and again after every file is loaded (so a colour table a skin registered at file scope is written too), then dumps the ops.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import charskin_support as CS  # noqa: E402

CONFIG_STUB = r"""
local _, FS = ...
local values, defaults = {}, {}
local C = {}
FS.Config = C
function C.RegisterDefault(k, v) defaults[k] = v end
function C.Get(k) local v = values[k]; if v == nil then v = defaults[k] end return v end
function C.Set(k, v) values[k] = v return true end
function C.EnsureLoaded() end
function C.PICK(id) values["theme.id"] = id values["theme.base"] = id end
"""

# every theme but Synthwave, in the order Core/ThemeTokens.lua lists them
PICKS = ("viking", "runestone", "shades", "ice", "fire", "mini")


def load_harness(name: str):
    """Imports tools/<name>.py as a module (the harness files are not importable by their dashed names)."""
    spec = importlib.util.spec_from_file_location(name.replace("-", "_") + "_iw", TOOLS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def with_pick(h, pick: str):
    """Rewires `h` (a charskin_support.Harness) to load the theme files and apply `pick` ("synth" applies nothing)."""
    h.sources["ZConfigStub"] = CONFIG_STUB
    h.sources["ThemeChromeData"] = CS.read("Core/ThemeChromeData.lua")
    h.sources["ThemeTokens"] = CS.read("Core/ThemeTokens.lua")
    h.sources["ThemeMaterials"] = CS.read("Core/ThemeMaterials.lua")
    h.sources["ZPick"] = (
        "local _, FS = ...\n"
        + ("FS.Config.PICK('%s')\n" % pick if pick != "synth" else "")
        + "FS.ThemeTokens.Apply()\nFS.Config = nil\n"
    )

    def load_line():
        extra = "".join(f", '{n}'" for n in h.extra_names)
        return (
            "local FS = Load({ 'Theme', 'Layout', 'ZConfigStub', 'ThemeChromeData', 'ThemeTokens', 'ThemeMaterials', 'HeldArt', "
            "'PanelSkins', 'ControlKit', 'ZPick', 'ItemSlotSkins', 'TabSkins' %s })\n" % extra
            + "FS.ThemeTokens.Apply()\n"
        )

    h.load_line = load_line
    return h


def ops_of(h, code: str) -> list[dict]:
    """The ops a scene draws, as plain dicts (colour arrays as lists)."""
    rt = h.runtime()
    ops = rt.execute(h.load_line() + "\nlocal function main()\n" + code + "\nend\nreturn main()")
    flat = []
    for i in range(1, len(ops) + 1):
        d = {}
        for k, v in dict(ops[i].items()).items():
            if hasattr(v, "__len__") and not isinstance(v, str):
                try:
                    d[k] = [v[j] for j in range(1, len(v) + 1)]
                except Exception:  # noqa: BLE001 - keep the raw value
                    d[k] = v
            else:
                d[k] = v
        flat.append(d)
    return flat


def hexof(rgba) -> str:
    return "#%02x%02x%02x" % tuple(int(max(0, min(1, rgba[i])) * 255 + 0.5) for i in range(3))


def scene_hash(ops: list[dict]) -> str:
    return hashlib.sha256(json.dumps(ops, sort_keys=True, default=str).encode()).hexdigest()[:16]


def harness_hash(h, scenes: dict[str, str]) -> str:
    """One hash over every scene of a harness, in scene order."""
    digest = hashlib.sha256()
    for name, code in scenes.items():
        digest.update(name.encode())
        digest.update(scene_hash(ops_of(h, code)).encode())
    return digest.hexdigest()[:16]
