#!/usr/bin/env python3
"""Live regression pass over the running client, for use before a release.

Opens the windows behind the micro menu, game menu, minimap and chat strip with real mouse clicks,
screenshots each page, hovers the bars and the data bar for tooltips, then reloads and reads the saved
error log. It answers four things by itself:

  * did every window open, and close again (the screen has to change where the window sits),
  * did every page switch (a page that looks like the one before it is reported),
  * did every tooltip show,
  * did our error log gain anything since the last reload.

How a window LOOKS is for a person: the contact sheets (sheet-*.png) are made for that. `--against DIR`
sets every picture beside the one from an earlier run.

    uv run --extra fsdev python tools/livecheck.py
    uv run --extra fsdev python tools/livecheck.py --list
    uv run --extra fsdev python tools/livecheck.py --only social,lfg --no-reload
    uv run --extra fsdev python tools/livecheck.py --steps click:1895,1384 wait:1 shot:character

Before it runs: a character standing still in a city, out of combat, every window closed, nobody at the
keyboard. It refuses while somebody is playing; `--force` skips that, only after a handover. The pass
opens, hovers and closes; it has no step that buys, sells, sends, queues, accepts or fights. The only
text it types is /reload.

Click points are pixels of a 2560x1440 client with the default layout. Linux only (see tools/fsdev.py).
Output goes to debug/livecheck/<date-time>/, untracked: other players' names and chat are in the
pictures. Exit 0 = no finding, 1 = findings, 2 = refused or could not run.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fsdev  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
W, H = 2560, 1440
Region = tuple[int, int, int, int]      # x, y, width, height
FULL: Region = (0, 0, W, H)
LEFT: Region = (0, 100, 1300, 960)      # where the game docks its left windows
MIDDLE: Region = (400, 60, 1700, 1000)
PARK = "move:1900,900"                  # the pointer rests here, over nothing

MICRO_Y = 1384
MICRO = {"character": 1895, "professions": 1921, "spellbook": 1948, "talents": 1975, "legacy": 2001,
         "quests": 2028, "guild": 2054, "lfg": 2081, "collections": 2107, "lootlog": 2187}


def scene(opens: list[str], pages: list[str], close: list[str], region: Region, optional: bool = False) -> dict:
    """A page is "name|step|step": the steps lead to it from the page before it, then it is captured."""
    return {"open": opens, "pages": pages, "close": close, "region": region, "optional": optional}


def micro(name: str, *pages: str, region: Region = LEFT) -> dict:
    """A window whose micro menu button opens and closes it."""
    at = f"click:{MICRO[name]},{MICRO_Y}"
    return scene([at, "wait:1.3"], list(pages), [at, "wait:0.6"], region)


def menu(y: int, *pages: str, region: Region = MIDDLE, optional: bool = False) -> dict:
    """A window behind a game menu button."""
    return scene(["menu", f"click:1280,{y}", "wait:1.3"], list(pages), ["clear"], region, optional)


SCENES: dict[str, dict] = {
    "character": micro("character", "gear"),
    "professions": micro("professions", "overview"),
    "spellbook": micro("spellbook", "book"),
    "talents": micro("talents", "trees", region=(500, 100, 1600, 960)),
    "legacy": micro("legacy", "track"),
    "quests": micro("quests", "log"),
    "guild": micro("guild", "guild", region=(0, 0, 1400, 800)),
    "lfg": micro("lfg", "first|click:600,245", "second|click:600,312", "third|click:600,380"),
    "collections": micro("collections", "first|click:865,246", "second|click:865,314", "third|click:865,382",
                         "fourth|click:865,450"),
    "lootlog": micro("lootlog", "log", region=(60, 580, 540, 200)),
    "social": scene(["click:60,1109", "wait:1.2"],
                    ["first|click:542,320", "second|click:542,388", "third|click:542,455", "fourth|click:542,522"],
                    ["click:542,320", "click:60,1109", "wait:0.6"], (0, 100, 700, 860)),
    "calendar": scene(["click:2323,274", "wait:1.2"], ["month"], ["clear"], LEFT),
    "tracking": scene(["click:2298,274", "wait:0.8"], ["menu"], ["clear"], (2030, 285, 260, 340)),
    "chatmenu": scene(["click:711,1083", "wait:0.8"], ["menu"], ["clear"], (690, 1080, 240, 330)),
    "tabmenu": scene(["rclick:144,1109", "wait:0.8"], ["menu"], ["clear"], (140, 1105, 320, 330)),
    "gamemenu": scene(["menu"], ["menu"], ["clear"], (1120, 410, 320, 620)),
    "options": menu(498, "options"),
    "config": menu(608, "config"),
    "addons": menu(652, "list", region=(900, 130, 760, 680)),
    "macros": menu(782, "macros", region=LEFT),
    # The game's own Edit Mode can log an error of its own when an addon is loaded, so only on request.
    "editmode": menu(695, "panel", optional=True),
}

CORNER: Region = (2100, 1080, 460, 270)
HOVERS: dict[str, tuple[str, Region]] = {
    "bar-main": ("845,1209", CORNER), "bar-second": ("803,1255", CORNER), "bar-side": ("1494,1255", CORNER),
    "durability": ("1100,1428", (960, 1140, 320, 270)), "gold": ("2150,1428", (2000, 1100, 320, 310)),
}

# A dark window over a dark room changes the picture very little, so a small step in any colour counts.
STEP = 12
OPEN_SHARE, TIP_SHARE, PAGE_SHARE = 0.10, 0.03, 0.01
CLOSED_PART = 0.5       # closed: under this part of what opening it changed


# ---- Pure helpers (tools/test_livecheck.py) ----------------------------------------------------------

def changed(before: Image.Image, after: Image.Image) -> float:
    """Share of the area that differs clearly between two pictures of one size, 0 to 1."""
    small = (max(1, before.width // 4), max(1, before.height // 4))
    red, green, blue = ImageChops.difference(before, after).split()
    histogram = ImageChops.lighter(ImageChops.lighter(red, green), blue).resize(small).histogram()
    return sum(histogram[STEP:]) / sum(histogram)


def menu_visible(strip: Image.Image) -> bool:
    """The game menu's first button: a cyan ring and label where the world is otherwise (Classic: gold on red)."""
    px = strip.tobytes()
    cyan = gold = red = 0
    for i in range(0, len(px), 3):
        r, g, b = px[i], px[i + 1], px[i + 2]
        cyan += r < 90 and g > 150 and b > 170
        gold += r > 200 and 150 < g < 225 and b < 70
        red += 70 < r < 160 and g < 40 and b < 40
    return cyan > 60 or (gold > 60 and red > 1500)


def logged_errors(text: str) -> dict[str, int] | None:
    """Message to count from the saved error log; None when the file does not hold the log at all."""
    block = re.search(r"^ForeverSTUwaveErrorLog = \{\n(.*?)^\}$", text, re.S | re.M)
    if not block:
        return None
    out: dict[str, int] = {}
    for entry in re.split(r"^\},.*$", block.group(1), flags=re.M):
        message = re.search(r'^\["message"\] = "((?:[^"\\]|\\.)*)"', entry, re.M)
        count = re.search(r'^\["count"\] = (\d+)', entry, re.M)
        if message:
            out[message.group(1)] = out.get(message.group(1), 0) + (int(count.group(1)) if count else 1)
    return out


def new_errors(before: dict[str, int], after: dict[str, int]) -> list[str]:
    """Errors that are new, or that fired again, between two reads of the log."""
    return [f"{message[:300]} (x{n - before.get(message, 0)})" for message, n in after.items()
            if n > before.get(message, 0)]


def sheet(paths: list[Path], out: Path, columns: int, width: int) -> None:
    images = [Image.open(p).convert("RGB") for p in paths]
    images = [i.resize((width, max(1, i.height * width // i.width))) for i in images]
    rows = [images[i:i + columns] for i in range(0, len(images), columns)]
    page = Image.new("RGB", (width * min(columns, len(images)), sum(max(i.height for i in row) for row in rows)))
    y = 0
    for row in rows:
        for x, image in enumerate(row):
            page.paste(image, (x * width, y))
        y += max(i.height for i in row)
    page.save(out)


def side_by_side(new: Path, old: Path) -> int:
    """Old left, new right, for every picture both runs have."""
    names = [p.name for p in sorted(new.glob("*.png")) if not p.name.startswith(("sheet-", "compare-"))]
    both = [n for n in names if (old / n).exists()]
    for name in both:
        sheet([old / name, new / name], new / f"compare-{name}", columns=2, width=1100)
    return len(both)


# ---- The client --------------------------------------------------------------------------------------

class Client:
    """One capture stream, one mouse and one keyboard for the whole run."""

    def __init__(self, hwnd: int, origin: tuple[int, int], out: Path) -> None:
        self.hwnd, self.out = hwnd, out
        self.ox, self.oy = origin

    def __enter__(self) -> Client:
        fsdev._focus_point = (self.ox + 320, self.oy + 1150)    # the chat frame: a click there does nothing
        fsdev.focus(self.hwnd)
        self.stream = fsdev._linux_screen_capture()
        self.capture = self.stream.__enter__()
        self.mouse = fsdev._linux_abs_mouse()
        self.mouse.open()
        time.sleep(0.3)
        self.keys = fsdev._linux_kbd()
        return self

    def __exit__(self, *exc) -> None:
        self.mouse.close()
        self.stream.__exit__(*exc)

    def grab(self, region: Region = FULL) -> Image.Image:
        """A fresh picture. The stream runs a frame or two behind, so the first ones are thrown away."""
        x, y, w, h = region
        for pause in (0.12, 0.05):
            self.capture.capture_region(self.ox + x, self.oy + y, w, h)
            time.sleep(pause)
        frame = self.capture.capture_region(self.ox + x, self.oy + y, w, h)
        return Image.frombytes("RGB", (w, h), frame.tobytes(), "raw", "BGRX")

    def save(self, image: Image.Image, name: str) -> Path:
        path = self.out / f"{name}.png"
        image.save(path)
        return path

    def press(self, chord: str) -> None:
        names = chord.split("+")
        for name in names:
            self.keys.key_down(name)
            time.sleep(0.05)
        for name in reversed(names):
            self.keys.key_up(name)
            time.sleep(0.03)
        time.sleep(0.12)

    def open_menu(self) -> None:
        """Escape closes what is open first, so press until the game menu itself is on screen."""
        for _ in range(4):
            if menu_visible(self.grab((1160, 480, 240, 40))):
                return
            self.press("esc")
            time.sleep(0.7)
        raise RuntimeError("the game menu did not open")

    def step(self, text: str) -> None:
        verb, _, value = text.partition(":")
        if verb in ("move", "click", "rclick"):
            x, y = (int(v) for v in value.split(","))
            self.mouse.move_abs(self.ox + x, self.oy + y)
            time.sleep(0.12)
            if verb != "move":
                button = "left" if verb == "click" else "right"
                self.mouse.press(button)
                time.sleep(0.07)
                self.mouse.release(button)
                time.sleep(0.15)
        elif verb == "drag":            # from, then to: in small steps, or the client sees no drag
            x1, y1, x2, y2 = (int(v) for v in value.split(","))
            self.mouse.move_abs(self.ox + x1, self.oy + y1)
            time.sleep(0.15)
            self.mouse.press("left")
            try:
                for i in range(1, 13):
                    self.mouse.move_abs(self.ox + x1 + (x2 - x1) * i // 12, self.oy + y1 + (y2 - y1) * i // 12)
                    time.sleep(0.03)
                time.sleep(0.1)
            finally:
                self.mouse.release("left")
            time.sleep(0.2)
        elif verb == "key":
            self.press(value)
        elif verb == "wait":
            time.sleep(float(value))
        elif verb == "menu":
            self.open_menu()
        elif verb == "clear":           # with the game menu up, nothing else is open
            self.open_menu()
            self.press("esc")
            time.sleep(0.6)
        elif verb == "cmd":
            fsdev.send_slash(self.hwnd, value)
        elif verb == "shot":
            name, _, crop = value.partition("@")
            self.save(self.grab(tuple(int(v) for v in crop.split(",")) if crop else FULL), name)
        else:
            raise ValueError(f"unknown step: {text}")


def run_scene(client: Client, name: str, spec: dict) -> list[str]:
    region, findings, shots = spec["region"], [], []
    client.step(PARK)
    before = client.grab(region)
    for step in spec["open"]:
        client.step(step)
    if (opened := changed(before, client.grab(region))) < OPEN_SHARE:
        client.save(client.grab(), f"{name}-not-open")
        client.step("clear")
        return [f"{name}: did not open ({opened:.0%} of its area changed)"]
    last = None
    for page in spec["pages"]:
        label, *steps = page.split("|")
        for step in steps:
            client.step(step)
        time.sleep(0.6)
        picture = client.grab(region)
        if last is not None and changed(last, picture) < PAGE_SHARE:
            findings.append(f"{name}: page {label} looks the same as the page before it")
        last = picture
        shots.append(client.save(picture, f"{name}-{label}"))
    for step in spec["close"]:
        client.step(step)
    client.step(PARK)
    time.sleep(0.3)
    # "clear" ends on the game menu, which only comes up with everything else shut: nothing to measure.
    if spec["close"] != ["clear"] and (share := changed(before, client.grab(region))) > opened * CLOSED_PART:
        findings.append(f"{name}: may still be open ({share:.0%} of its area differs from before)")
        client.save(client.grab(), f"{name}-not-closed")
        client.step("clear")
    sheet(shots, client.out / f"sheet-{name}.png", columns=3, width=860)
    return findings


def run_hovers(client: Client) -> list[str]:
    findings, shots = [], []
    for name, (point, region) in HOVERS.items():
        client.step(PARK)
        time.sleep(0.4)
        before = client.grab(region)
        client.step(f"move:{point}")
        time.sleep(0.6)
        after = client.grab(region)
        shots.append(client.save(after, f"tip-{name}"))
        if changed(before, after) < TIP_SHARE:
            findings.append(f"tooltip {name}: nothing showed on hover")
    sheet(shots, client.out / "sheet-tooltips.png", columns=4, width=460)
    return findings


def check_errors(client: Client) -> list[str]:
    """Reload (the log only reaches the disk then) and compare it with what was on the disk before."""
    # Account wide only: a stale per character file can lie next to it, and its log is always empty.
    files = list(fsdev.WTF_ACCOUNTS.glob("*/SavedVariables/forever-stuwave.lua"))
    if not files:
        return ["error log: no account wide saved file, so errors were NOT checked"]
    path = max(files, key=lambda p: p.stat().st_mtime)
    before = logged_errors(path.read_text(encoding="utf-8", errors="replace")) or {}
    stamp = path.stat().st_mtime
    client.step("cmd:/reload")
    deadline = time.time() + 45
    while path.stat().st_mtime <= stamp:
        if time.time() > deadline:
            return ["error log: the reload never wrote the saved file, so errors were NOT checked"]
        time.sleep(0.5)
    time.sleep(1.5)
    after = logged_errors(path.read_text(encoding="utf-8", errors="replace"))
    if after is None:
        return ["error log: missing from the saved file, so errors were NOT checked"]
    return [f"error log: {line}" for line in new_errors(before, after)]


def default_origin() -> tuple[int, int]:
    """The client sits centred on the desktop."""
    size = subprocess.run(["xdotool", "getdisplaygeometry"], capture_output=True, text=True, check=True).stdout
    return max(0, (int(size.split()[0]) - W) // 2), 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", help="comma separated scenes, 'tooltips' among them")
    parser.add_argument("--list", action="store_true", help="name the scenes and stop")
    parser.add_argument("--steps", nargs="+", help="run these steps instead of the scenes")
    parser.add_argument("--no-reload", action="store_true", help="skip the closing /reload and the error log")
    parser.add_argument("--against", type=Path, help="folder of an earlier run, for side by side pictures")
    parser.add_argument("--origin", help="X,Y of the client on the desktop (default: centred)")
    parser.add_argument("--force", action="store_true", help="skip the somebody-is-playing check; only after a handover")
    args = parser.parse_args()

    if args.list:
        print("\n".join([n + (" (only on request)" if s["optional"] else "") for n, s in SCENES.items()] + ["tooltips"]))
        return 0
    wanted = args.only.split(",") if args.only else [n for n, s in SCENES.items() if not s["optional"]] + ["tooltips"]
    if unknown := [n for n in wanted if n not in SCENES and n != "tooltips"]:
        print("unknown scene: " + ", ".join(unknown))
        return 2
    if args.against and not args.against.is_dir():
        print(f"no such folder: {args.against}")
        return 2

    hwnd = fsdev.find_wow_window()
    if not args.force and fsdev.user_is_playing(hwnd):
        print("REFUSED: somebody is playing. Ask for the client first.")
        return 2
    origin = tuple(int(v) for v in args.origin.split(",")) if args.origin else default_origin()
    out = ROOT / "debug" / "livecheck" / time.strftime("%Y-%m-%d-%H%M%S")
    out.mkdir(parents=True)

    started, findings = time.time(), []
    with Client(hwnd, origin, out) as client:
        if args.steps:
            for step in args.steps:
                client.step(step)
            print(f"pictures in {out}")
            return 0
        client.step("clear")
        for name in wanted:
            print(f"  {name}", flush=True)
            try:
                findings += run_hovers(client) if name == "tooltips" else run_scene(client, name, SCENES[name])
            except RuntimeError as exc:
                findings.append(f"{name}: {exc}")
        if not args.no_reload:
            findings += check_errors(client)

    if args.against:
        print(f"{side_by_side(out, args.against)} pictures set beside {args.against}")
    print(f"{len(wanted)} scenes in {time.time() - started:.0f} s, pictures in {out}")
    for finding in findings:
        print("  FINDING " + finding)
    if not findings:
        print("No findings" + (" (error log not checked)" if args.no_reload else "") + ". Now look at the sheets.")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
