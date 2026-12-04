#!/usr/bin/env python3
"""Run standalone parse/lint gates, mocked Lua harnesses and Python tests."""

import os
import re
import signal
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

# Browser mockups are local and untracked. Several harnesses compare the addon with a mockup.
# A clean export has no mockups/, so FS_MOCKUPS_DIR can name a directory to link in for the run.
# With no mockups/ and no FS_MOCKUPS_DIR (a public clone) those harnesses are skipped and counted;
# with either present, a missing mockup file is a real failure.
MISSING_MOCKUP = re.compile(r"No such file or directory: '([^']*[/\\]mockups[/\\][^']*)'")
MOCKUPS_ENV = "FS_MOCKUPS_DIR"

# Harnesses that take 15 s or more (measured 2026-12-03); the rest finish in a few seconds.
SLOW_FIRST = {"moduleswitch-harness.py", "ironlast-harness.py", "ironfinal-harness.py", "themeiron-harness.py"}


def missing_mockup(output: str) -> str | None:
    """The mockup path a harness failed to open, or None when the failure is something else."""
    match = MISSING_MOCKUP.search(output)
    if match and not Path(match.group(1)).exists():
        return match.group(1)
    return None


def link_mockups() -> None:
    """Symlink ROOT/mockups to $FS_MOCKUPS_DIR when mockups/ is absent."""
    link = ROOT / "mockups"
    source = os.environ.get(MOCKUPS_ENV)
    if link.exists() or link.is_symlink() or not source or not Path(source).is_dir():
        return
    link.symlink_to(Path(source).resolve(), target_is_directory=True)


def unlink_mockups() -> None:
    """Remove ROOT/mockups only when it is a symlink that resolves to $FS_MOCKUPS_DIR."""
    link = ROOT / "mockups"
    source = os.environ.get(MOCKUPS_ENV)
    if source and link.is_symlink() and link.resolve() == Path(source).resolve():
        link.unlink()


def main() -> int:
    """Run every gate, harness and the Python tests; nonzero when any of them failed."""
    source = os.environ.get(MOCKUPS_ENV)
    if source and not Path(source).is_dir():
        print(f"{MOCKUPS_ENV} is set to {source!r}, which is not an existing directory")
        return 2
    # A link that was already there is the caller's own: only a link made below is removed.
    own_link = not ((ROOT / "mockups").exists() or (ROOT / "mockups").is_symlink())
    # SIGTERM raises SystemExit so the finally block below still removes the link; the handler
    # goes in first so no signal can arrive between creating the link and the try.
    previous = signal.signal(signal.SIGTERM, lambda signum, frame: sys.exit(128 + signum))
    try:
        link_mockups()
        return run_all()
    finally:
        signal.signal(signal.SIGTERM, previous)
        if own_link:
            unlink_mockups()


def run_all() -> int:
    """Run every gate in parallel; failures and skipped harnesses are reported at the end.

    Nothing here shares an output file (harnesses write only to their own temp dirs), so the
    gates, ~100 harnesses and pytest (itself spread over cores by xdist) run side by side.
    Output is printed per command as each one finishes, never interleaved. After the first
    failure no new command starts; the ones already running finish and are reported.
    """
    can_skip = not (ROOT / "mockups").exists() and not os.environ.get(MOCKUPS_ENV)
    # pytest is the longest single job, so it goes in first.
    commands = [[sys.executable, "-m", "pytest", "-q", "-n", "5"]]
    commands += [
        [sys.executable, str(HERE / "private-name-gate.py")],
        [sys.executable, str(HERE / "parse-gate.py")],
        [sys.executable, str(HERE / "lua-lint.py"), "--fail-on", "high"],
    ]
    # The longest harnesses go first so none of them starts last and sets the wall time.
    harnesses = sorted(HERE.glob("*-harness.py"), key=lambda p: (p.name not in SLOW_FIRST, p.name))
    commands.extend([sys.executable, str(path)] for path in harnesses)
    failed = threading.Event()

    def run(command: list[str]):
        if failed.is_set():
            return command, None
        result = subprocess.run(
            command, cwd=ROOT, check=False, text=True, errors="replace",
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        return command, result

    skipped, failures, not_run = 0, [], 0
    with ThreadPoolExecutor(max_workers=min(10, os.cpu_count() or 4)) as pool:
        futures = [pool.submit(run, c) for c in commands]
        try:
            for future in as_completed(futures):
                command, result = future.result()
                if result is None:
                    not_run += 1
                    continue
                print("Ran", " ".join(command), flush=True)
                sys.stdout.write(result.stdout)
                if not result.returncode:
                    continue
                absent = missing_mockup(result.stdout)
                if can_skip and absent and command[1].endswith("-harness.py"):
                    print(f"SKIPPED {Path(command[1]).name}: mockup not present ({absent})", flush=True)
                    skipped += 1
                    continue
                failures.append((command, result.returncode))
                failed.set()
        except BaseException:
            # SIGTERM arrives as SystemExit: start nothing new so the pool only waits on running jobs.
            failed.set()
            raise
    if skipped:
        print(f"{skipped} harnesses SKIPPED (no mockups/; set {MOCKUPS_ENV} for full coverage)", flush=True)
    if failures:
        for command, code in failures:
            print(f"FAILED (exit {code}): {' '.join(command)}", flush=True)
        if not_run:
            print(f"{not_run} commands not started after the first failure", flush=True)
        return failures[0][1]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
