# Agent guidance

This is the canonical Forever STUwave source repository. Read [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for setup, checks, packaging, and optional client tooling.

- Work directly on `main`. Use a branch from `main` only when another agent is editing this repository concurrently; coordinate ownership first. Do not push, publish, or merge without a user request.
- Run `uv sync`, then `uv run python tools/check.py` for the complete parse/lint, Lua harness, and Python test suite. Run appropriate focused checks while editing. Keep client observations distinct from mocked checks.
- Before cutting a release, also run `tools/livecheck.py` on the real client and look at its pictures (docs/DEVELOPMENT.md, "Live check before a release"). It drives the client, so it needs a handover first.
- Runtime source lives in `forever-stuwave/`; generators live in `tools/assets/`, and documentation lives in `docs/`.
- Preserve `forever-stuwave` as the installed folder and addon identity, `forever-stuwave.toc` as the manifest, and `ForeverSTUwave` as the global/frame/SavedVariables prefix. Texture paths rely on the folder name.
- Share addon state through `local _, FS = ...`. Preserve `.toc` order: `ErrorLog.lua` loads first; `Modules/Nameplates/Nameplates.lua` loads before `Theme.lua` and reads theme exports at runtime.
- Use `Theme.lua` for shared visual tokens and chrome helpers, and `Layout.lua` for geometry. Consume existing definitions instead of duplicating them.
- Guard secret values before arithmetic, comparison, indexing, formatting, concatenation, or conversion. Feature-detect APIs and retain unavailable data as unavailable.
- Defer protected frame and binding changes during combat. Reuse established secure button and combat deferral patterns.
- Describe support from shipped code and recorded client evidence. Paladin seals, auras, the Seal module (the wax seal and the Judgement hammer) are implemented; advanced level 10/20 rotation work remains incomplete. A shared `FS.PlayerClass` override is future work.
- Commit reviewed source and checks before making a tester ZIP: packaging reads committed HEAD. Deploy only when client changes are authorized; use the runtime staging scripts rather than copying a development tree over an installed addon.
- Keep public files free of private machine paths, account dumps, credentials, and private project identifiers. Mockups stay local and untracked (`mockups/` is git-ignored). Check a clean export with `FS_MOCKUPS_DIR=<checkout>/mockups uv run python tools/check.py` so the mockup harnesses run instead of being skipped. Label gameplay captures with their actual dates and classes.
- Preserve MIT and third-party notices. Fonts remain under OFL, and borrowed game imagery is not project-owned.
