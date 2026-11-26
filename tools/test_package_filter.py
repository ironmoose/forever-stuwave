"""The release ZIP's file filter (tools/package-forever-stuwave.sh) ships Media/Textures subfolders, not just the top level."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = (ROOT / "tools/package-forever-stuwave.sh").read_text(encoding="utf-8")


def _filter() -> re.Pattern:
    m = re.search(r're\.fullmatch\(r"([^"]+)", p\)', SCRIPT)
    assert m, "the runtime path filter moved; update this test"
    return re.compile(m.group(1))


def test_a_nested_texture_is_shipped_and_other_files_still_are_not() -> None:
    rx = _filter()
    for path in ("forever-stuwave/Media/Textures/addon_icon.tga", "forever-stuwave/Media/Textures/profbar/alchemy_scene.tga",
                 "forever-stuwave/Media/Textures/themes/neon/frame.tga"):
        assert rx.fullmatch(path), path
    for path in ("forever-stuwave/Media/Textures/profbar/notes.md", "forever-stuwave/Media/Textures/profbar/a.png",
                 "forever-stuwave/Media/Textures/x.tga.bak", "mockups/Media/Textures/a.tga", "tools/assets/profbar/bake.py"):
        assert not rx.fullmatch(path), path


def test_every_committed_texture_in_a_subfolder_passes_the_filter() -> None:
    rx = _filter()
    files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "forever-stuwave/Media/Textures"], capture_output=True, text=True,
                           check=True).stdout.split()
    nested = [f for f in files if f.count("/") > 3 and f.endswith(".tga")]
    assert nested, "expected nested textures to be tracked"
    assert all(rx.fullmatch(f) for f in nested)
