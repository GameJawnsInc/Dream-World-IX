# Releasing Dream World IX

Maintainer runbook for cutting a public release of **Dream World IX** (the `ff9mapkit` toolkit). Each
release is `v1.0.0bN`, an annotated tag on `master`.

**Most of it is automated.** Pushing a `v*` tag runs
[`.github/workflows/release.yml`](.github/workflows/release.yml), which:

1. builds the wheel + sdist, runs `twine check`, and smoke-installs the wheel in a clean venv;
2. runs the test suite on a bare Ubuntu runner (no FF9 install, no PySide6);
3. checks that the tag equals the `ff9mapkit/pyproject.toml` version, and refuses a mismatch;
4. generates `THIRD-PARTY-NOTICES.txt` on Windows;
5. creates a **draft** GitHub Release with the wheel, sdist and notices attached;
6. publishes to **PyPI** through Trusted Publishing, when the repository variable `PUBLISH_TO_PYPI` is
   `'true'`. The `pypi` environment has a required reviewer, so this job waits for an
   **Approve and deploy** click on the Actions run.

The release and PyPI jobs run only if the build, test and version-check jobs pass. A manual run from the
Actions tab builds and tests but never publishes.

> ⚠ **PyPI is irreversible.** A version published to PyPI can never be uploaded again, even after you
> delete it. Treat the tag push as the point of no return, and the PyPI approval click as the last
> chance to stop. If CI fails after the tag is pushed, nothing was published: fix the problem on
> `master` and cut the **next** beta number. Don't move a pushed tag.

**What CI does not do:** the Windows installer, the engine bundle, the Blender add-on zip, and the
release text. You build those and attach them to the draft (steps 4–7).

---

## 1. Bump the versions

The kit's version lives in three files, kept in lockstep:

| File | Field |
|---|---|
| `ff9mapkit/pyproject.toml` | `[project] version` (CI checks the tag against this) |
| `ff9mapkit/ff9mapkit/__init__.py` | `__version__` |
| `installer/ff9mapkit.iss` | `#define MyAppVersion` |

The **Blender add-on** has its own version (`0.9.x`). If the add-on changed since the last release, bump
`VERSION` in `ff9mapkit/blender/build_addon.py`, its single source. The build script writes that number into
`blender_manifest.toml` and `bl_info` in `__init__.py`, so don't edit those two by hand.

## 2. Write the release text

- `release-notes/RELEASE_NOTES_<ver>.md`: follow the previous file's structure. Keep it concise and
  fact-check every claim against the code.
- `ff9mapkit/CHANGELOG.md`: turn `[Unreleased]` into a `[<ver>]` section, and backfill anything the notes
  mention that has no entry yet.

## 3. Check before you tag

- `cd ff9mapkit && py -m build && py -m twine check dist/*` must both pass (`dist/` is gitignored).
- **Bare-box risks.** The CI runner has no FF9 install and no PySide6, so a test that needs either one
  without a guard fails only there, and only at tag time. Before tagging, run a `--collect-only` pass with a
  small pytest plugin that blocks `PySide6` imports. If you can, also run the suite once on Linux (a
  `python:3.12` container, as a non-root user).
- Read the nightly gate's ledger (`.test-gate/latest.json` in the main repo). Don't tag a red `master`.
- The provenance tripwire (`ff9mapkit/tests/test_provenance_tripwire.py`) must pass. See
  [`ff9mapkit/docs/PROVENANCE.md`](ff9mapkit/docs/PROVENANCE.md).

## 4. Build the engine bundle (`dwix-custom-memoria-<ver>.zip`)

Forked fields, custom overworld content, bench flags and co-op need it. [`ENGINE.md`](ff9mapkit/docs/ENGINE.md)
sends users to the Releases page for it. If the engine changed since the last release, rebuild it. If not,
you can reuse the previous bundle, but fingerprint it first (below).

- **Build from a proof worktree, never the live dev clone.** The shared clone (`C:\gd\FFIX\Memoria`) can hold
  another session's uncaptured work. Add a detached worktree of the clone at the pinned base
  (`memoria-patches/BASE_COMMIT`, Memoria v2026.11.09). Apply the live patch set in
  `tools/memoria_stack_replay.py`'s order with `git apply --binary`. The authoritative per-patch status is
  [`memoria-patches/README.md`](memoria-patches/README.md).
- **Compile** with `py tools/build_memoria.py --no-deploy --clone <proof-dir> --dwix-version <ver>`. Without
  `--dwix-version`, the stamp reads `dev`, and so does every user's launcher badge. `--no-deploy` copies
  nothing, and it fails loudly if a live engine file changes anyway.
- **Build the launcher alone**: `Memoria.Launcher` with `-p:CI=true -p:BuildProjectReferences=false`. It ships
  in the zip as `FF9_Launcher.exe`. A plain `Memoria.sln` build copies the whole output tree over the game.
- **Assemble the zip**: the three managed DLLs (`Assembly-CSharp.dll`, `Memoria.Prime.dll`,
  `UnityEngine.UI.dll`), `FF9_Launcher.exe`, `INSTALL.txt`, `LICENSE-Memoria.txt`, Memoria's
  `THIRD-PARTY-NOTICES.md` and `Licenses/7-Zip/*`. **Refresh `INSTALL.txt`** (the version line and the patch
  range) every time. A copied `INSTALL.txt` describes the wrong engine.
- **Fingerprint it.** `ff9mapkit.memoria.read_engine_stamp(<bundle Assembly-CSharp.dll>)` must name this
  version and the last patch you meant to ship. Never zip the DLL the game is running; it can carry
  unreleased work. Check that the zip holds **no game bytes**.

## 5. Build the installer (`DreamWorldIX-Setup.exe`)

1. Copy the engine bundle in as **`installer\dwix-engine.zip`** (gitignored). Without it, the installer's
   "Install the Memoria engine patches" option does nothing. A stale copy ships the old engine to every
   installer user.
2. *(Optional)* Generate `installer\THIRD-PARTY-NOTICES.txt` (see [`installer/README.md`](installer/README.md)).
3. Compile: `& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\ff9mapkit.iss`. The output is
   `installer\Output\DreamWorldIX-Setup.exe`.

## 6. Build the Blender add-on zip (`ff9mapkit_blender-<addon-ver>.zip`)

`py ff9mapkit/blender/build_addon.py` writes `ff9mapkit/blender/dist/ff9mapkit_blender-<addon-ver>.zip`. It
also re-syncs the vendored scene modules and the version. The [add-on README](ff9mapkit/blender/README.md)
tells users to download this zip from Releases. **Attach it to every release**, even when the add-on
version didn't change, so the latest release always carries one.

## 7. Tag, push, publish

1. Commit the bump: `git commit -m "chore(release): bump to <ver> — <summary>"`.
2. Tag: `git tag -a v<ver> -m "Dream World IX <ver> — <summary>"`. A tag that never left your machine can
   still be deleted and redone.
3. Push: `git push origin master --follow-tags`. CI starts. The test job is long.
4. If CI is green, **approve the PyPI job**, then check it landed: `pip index versions ff9mapkit --pre`.
   Without `--pre`, a beta doesn't show.
5. Open the **draft** release and attach **`DreamWorldIX-Setup.exe`**, **`dwix-custom-memoria-<ver>.zip`** and
   **`ff9mapkit_blender-<addon-ver>.zip`**. CI already attached the wheel, sdist and notices.
6. Replace the generated body with the notes. CI fills it with only a compare link:
   `gh release edit v<ver> --repo GameJawnsInc/Dream-World-IX --notes-file release-notes/RELEASE_NOTES_<ver>.md`.
   Then **Publish**.
7. Housekeeping: update the "Latest release" line and the version line in the root `CLAUDE.md`.

---

## Notes

- **Asset names are load-bearing.** README, SETUP, ENGINE.md and the add-on README name
  `DreamWorldIX-Setup.exe`, `dwix-custom-memoria-*.zip` and `ff9mapkit_blender-*.zip`. If you rename one,
  update them all.
- **Engine honesty.** The shipped engine is the live `memoria-patches/` stack. Keep its README's per-patch
  status and the user-facing summary in [`ff9mapkit/docs/ENGINE.md`](ff9mapkit/docs/ENGINE.md) accurate.
- **History (one-time, done).** Before the first public push (`1.0.0b1`), the repo was cloned from the
  private archive and the clone's history was scrubbed of Square-Enix-derived blobs with `git filter-repo`.
  The scrubbed clone became the public repo and the original stays private. That doesn't need repeating:
  the provenance tripwire now keeps new game bytes out of the repo.
