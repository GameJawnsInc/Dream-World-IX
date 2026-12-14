# Dream World IX — Windows installer (uv bootstrap)

A small `DreamWorldIX-Setup.exe` that removes the friction a new user can't avoid: **installing
Python and pip-installing the toolkit.** After the install it runs `ff9mapkit setup`, which finds the
user's FF9 install, remembers it, and extracts the base templates from it. Those templates come from the
user's own legally-owned copy, so this installer ships **zero** game bytes. If setup can't find FF9,
the user finishes the job later in the Workspace: the **Settings** button (the sliders icon) ▸
**Setup & health…**.

## Why a bootstrap, not a frozen `.exe`

This installer **redistributes nothing but its own files**. It installs [`uv`](https://docs.astral.sh/uv/)
and then runs:

```
uv tool install --python 3.12 ff9mapkit[gui,assets,save]
```

`uv` fetches a managed CPython **and every dependency from PyPI onto the user's machine** — exactly like
a normal `pip install`. Two launchers land on `PATH`:

| Command | What it is |
|---|---|
| `ff9mapkit` | the CLI (everything works headless) |
| `ff9mapkit-workspace` | the PySide6 Workspace GUI (console-less; Start-Menu shortcut) |

Because the project never *ships* the dependency binaries, the two licensing obligations that would
otherwise apply never attach to this distribution:

- **Qt / PySide6 (LGPLv3)** — no relink/source-offer duty, because we don't bundle Qt. (The `gui` extra
  is pinned to `PySide6-Essentials`, so no GPL-only Qt module is ever involved either.)
- **FMOD** — UnityPy transitively pulls `fmod_toolkit`, which bundles proprietary FMOD binaries. Here the
  user's own `uv` fetches it from PyPI, so we redistribute nothing. *(A frozen build that baked deps in
  would have to exclude the FMOD libs — see `tools/gen_third_party_notices.py`.)*

A frozen single-folder build is still possible later (PyInstaller `--onedir` + this same Inno script) if
an offline, no-internet-on-first-run installer is ever needed — but it inherits all of the above
obligations and ~100 MB of size, so the bootstrap is the recommended default.

## Building it

1. Install **Inno Setup 6** — <https://jrsoftware.org/isdl.php>.
2. *(Optional, recommended)* generate the bundled notices file:
   ```powershell
   py -m pip install pip-licenses
   py -m pip install ".\ff9mapkit[gui,assets,save]"
   py tools\gen_third_party_notices.py -o installer\THIRD-PARTY-NOTICES.txt
   ```
3. Copy the engine bundle in as **`installer\dwix-engine.zip`** (gitignored):
   ```powershell
   Copy-Item C:\gd\dwix-custom-memoria-<ver>.zip installer\dwix-engine.zip
   ```
   Without it, the installer still compiles, but its **Install the Memoria engine patches** option does
   nothing. A stale copy ships an old engine to every installer user, so refresh it at every release.
   How to build the bundle itself: [`RELEASE.md`](../RELEASE.md) §4.
4. Compile:
   ```powershell
   & "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\ff9mapkit.iss
   ```
   Output: `installer\Output\DreamWorldIX-Setup.exe`.

## Files

| File | Role |
|---|---|
| `ff9mapkit.iss` | the Inno Setup script (metadata, license page, shortcuts, runs the bootstrap) |
| `bootstrap.ps1` | install/uninstall logic: ensure `uv`, `uv tool install/uninstall ff9mapkit[…]` |
| `THIRD-PARTY-NOTICES.txt` | *(generated)* aggregated dependency licenses; bundled if present |
| `dwix-engine.zip` | *(copied in, gitignored)* the engine bundle `dwix-custom-memoria-<ver>.zip` under a fixed name; bundled if present, and installed by the engine-patches option |
| `..\ff9mapkit\ff9mapkit\workspace\dreamworldix.ico` | the Setup and Start-Menu icon, the same file as the Workspace window icon (source art: `icon\`) |

## Notes / caveats

- **The engine-patches option.** When it's ticked and `dwix-engine.zip` was bundled, setup installs the
  bundle into the user's Memoria and backs up the originals first. It refuses to install over a Memoria
  older than v2026.11.09, the version the patches are built on, and leaves the game unchanged. The
  Finished page reports what actually happened: either the patches are installed, or they aren't and it
  says why (no Memoria, Memoria too old, or the install failed). The user can add them later in the
  Workspace: **Settings** ▸ **Setup & health…** ▸ **Install engine patches…**.

- **Internet required on first run** (uv downloads CPython + wheels). An offline variant would need a
  pre-seeded wheelhouse — not wired here.
- **SmartScreen**: an unsigned `setup.exe` shows an "unknown publisher" warning until it builds download
  reputation. As of 2026, *no* certificate (incl. EV) bypasses this instantly; cheapest own-identity
  signing is Azure Artifact Signing (~$10/mo), or free via SignPath Foundation (publisher shows as
  "SignPath Foundation"). See memory `project-ff9-installer-packaging`.
- **VC++ runtime**: uv's managed CPython needs `vcruntime140.dll` (present on virtually all current
  Windows; UnityPy needs it too). The bootstrap notes this if a launch ever fails.
- **Uninstall** removes the `ff9mapkit` tool via `uv tool uninstall`; `uv` itself and any managed CPython
  are left in place (they may be shared). Remove uv with `uv self uninstall`.
