"""Test scratch files go to the disk, not to /tmp, which is memory on many Linux systems.

A full run writes over a gigabyte (the install tests build whole client folders). A TMPDIR set by the caller wins.
"""
import os
import sys
import tempfile
from pathlib import Path

if sys.platform == "linux" and not os.environ.get("TMPDIR"):
    scratch = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "forever-stuwave"
    scratch.mkdir(parents=True, exist_ok=True)
    os.environ["TMPDIR"] = str(scratch)
    tempfile.tempdir = None
