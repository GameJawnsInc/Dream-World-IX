---
name: building-the-memoria-engine
description: Build and patch the local custom Memoria engine -- a rare, DANGEROUS workflow. Confirm a DLL rebuild is truly needed before starting (most tasks need none), then build via `py tools/build_memoria.py` -- it enforces the pre-build DLL backup, the exact msbuild flags, an all-or-nothing copy of the engine DLLs and post-deploy sha verification (a bare `Memoria.sln` build copies the WHOLE output tree over the live install). Use when the user rebuilds `Assembly-CSharp.dll`, adds/edits a memoria-patch (the `memoria-patches/` stack), works on the fork-donor remap suite (sweeping a hardcoded `fldMapNo` in its four forms -- `==` compare, local alias, name-key, lookup-arg -- via `EffectiveFieldId`/`EffectiveFieldName`/`FieldLocationName`), moves an install onto a new Memoria base (`deploy_memoria_full`), or runs `verify_fork_gates` / `restore_memoria_dll`. Covers the MSBuild recipe (`/p:SolutionDir=C:\gd\FFIX\Memoria\` trailing slash required, add new `.cs` to the csproj), version-match commit `c716e1fa` (Memoria v2026.11.09), the fork-gate census, and why forked fields require the bundle while novel fields run on stock. For deploying mod content (not engine code) see `deploying-ff9-mods`; for USING the fork gates see `forking-ff9-fields`.
---

> Thin router — link the canonical doc (Layer 3) and the memory recipe (Layer 2); do NOT recopy opcode tables, TOML schemas, or coast laws — those live once in docs/ and memory/ and would rot if forked here.

# Building the Memoria Engine

## STOP -- confirm a DLL change is truly required

Most tasks need NO engine rebuild. A novel field (from-scratch or BG-borrow) runs on **stock
Memoria**; mod CONTENT — fields, campaigns, battles, models, audio, items — deploys without
touching the DLL (see the `deploying-ff9-mods` skill). Only an **engine-code** change needs a
rebuild: editing/adding a `memoria-patches/` patch, wrapping a new fork gate, an debug-menu
feature. If it is not certain the change is engine-side, STOP and ask the user before
proceeding. A DLL change also requires a full game **relaunch** (~ reload is not enough) and
a human playtest — the agent cannot see the running game.

## Build through the wrapper — `py tools/build_memoria.py [--label L]`

On this base (Memoria v2026.11.09) **building the engine project copies nothing into the game**: upstream removed
the per-project `AfterBuild` deploy. The wrapper does the deploy ITSELF and is the enforcement call site for the laws
that used to be procedural:

- it **refuses to build until the full 3x2 pre-build snapshot exists** (via `backup_memoria_dll.py`);
- it invokes msbuild with the exact mandated flags as a **list-args subprocess** (no shell, so immune to the
  bash/MSYS `/t:` mangling), always with **`-p:SolutionDir=<clone>\`** (the trailing backslash is load-bearing:
  without it the machine's .NET v4.0 mscorlib leaks in, `CS1703`/`CS0433`) and always with **`-p:CI=true`**;
- it **refuses to build at all** when any project in the reference closure carries a Deploy task that `CI=true`
  does not switch off, and when Build Tools has no .NET SDK resolver (the build would hang);
- it **copies the three engine DLLs (and a fresh `.mdb` each) to both arches, ALL OR NOTHING** (every destination
  is probed first: a running FF9 blocks the run instead of leaving a mixed install), then verifies Output sha256 ==
  both arches' live copies;
- it **refuses to copy across engine generations**: an install still on the older base needs the full deploy set.

`--no-deploy` = compile-check only: build, copy nothing, then all 12 live DLL + `.mdb` files are sha-compared around
the build; any drift exits 4 and keeps the drifted DLLs' pre-run bytes for `restore_memoria_dll.py`. It also reports
the shared clone's in-flight edit count first: a build deploys other sessions' edits too. Tests:
`ff9mapkit/tests/test_build_memoria.py`.

Every build is **stamped** (s173): the DLL's ProductVersion reads `DWIX <version> (<top patch>) on Memoria <base>`,
and the Memoria launcher shows it as a badge. `--dwix-version` defaults to `dev`; **a release bundle build passes its
kit version** (`--dwix-version 1.0.0b23`), or the shipped badge says "dev build". The wrapper prints whether the
stamp landed in the built DLL. The launcher half is built alone, never through the solution:
`Memoria.Launcher.csproj` with `-p:CI=true -p:BuildProjectReferences=false` (its references are build-order only, and
building them rebuilds `Assembly-CSharp` without the stamp).

**NEVER build `Memoria.sln` bare.** Its solution-level deploy (`Memoria.Launcher`, `Memoria.Patcher`) copies the
WHOLE `Output` tree over the live install — `StreamingAssets`, `FF9_Data`, both arches' DLLs, the launcher, the
plugins — and `CI=true` is the only off switch. For a whole-solution build use
`studies/memoria-rebase/full_build.py [--clone <dir>]` (it passes the switch and fingerprints the install before
and after).

**`Output` holds two runtimes' files under the same names.** The self-contained patcher builds into `Output` too,
and its build copies the .NET runtime's own `System.Core.dll` and `System.Runtime.Serialization.dll` over the
engine's references. The second is on the deploy list for the game's Managed folder, and Mono cannot load it.
`full_build.py` ends with the engine project alone, which copies the references back, and
`deploy_memoria_full.py` refuses a Managed-bound DLL built for modern .NET. Never ship the `Memoria.Patcher.exe`
a solution build packs without that check.

**Moving an install onto a new base** is `py tools/deploy_memoria_full.py plan|apply|restore`: upstream's full
deploy list read from the clone, backed up with a manifest, all or nothing, reversible. `plan` is read-only.
Moving a CLONE that carries the stack as uncommitted changes is `studies/memoria-rebase/move_clone.py
check|backup|move|verify|restore`. How the 2026-12-02 move ran, and its backup sets: `studies/memoria-rebase/PLAN.md`.

The toolchain this base needs: the .NET 10 SDK, MSVC v143, the .NET Framework 4.8 targeting pack + SDK, and Build
Tools' own ".NET SDK" component (the MSBuild SDK resolver). New `.cs` files must be added to the csproj
`<Compile Include>`. The raw msbuild recipe, one-time References setup, and every known gotcha:
[`references/build-recipe.md`](references/build-recipe.md).

## Version-match c716e1fa (Memoria v2026.11.09)

The stack is cut against upstream **`c716e1fa`** (`v2026.11.09` plus its hotfix), pinned in
`memoria-patches/BASE_COMMIT` (`git checkout c716e1fa` in `C:\gd\FFIX\Memoria\`, then apply the patches).
Building from a different HEAD drifts the engine against the rest of the install's Memoria files. How the stack was
moved here from `6b8bb2d5`, and how to move it again: `studies/memoria-rebase/PLAN.md` (`recut.py`, then
`land_patches.py`). Detail: [`references/build-recipe.md`](references/build-recipe.md).

## The four-form fldMapNo sweep + levers

Any engine behavior hardcoded on a real `fldMapNo` (or FBG name) is LOST on a custom-id fork.
A fork-gate sweep must cover FOUR forms — a `== N` compare, a local alias
(`Int16 mapNo = fldMapNo`), a NAME key, and a lookup ARGUMENT — each fixed by the matching
lever: `EffectiveFieldId` (s23/s24/s29/s30), `EffectiveFieldName` (s31/s32),
`FieldLocationName` (s33). s34 = the overworld loose-mesh override; s35 = the overlay-texture
cache. Lever map, lessons, and the `ForkDonorPatch.txt` linchpin:
[`references/fork-gate-census.md`](references/fork-gate-census.md); the per-site census lives
in `ff9mapkit/docs/FORK_IDGATE_MAP.md`.

## The verification harness

`py tools/verify_fork_gates.py` bakes each s29 gate's seed + observability verdict (`--list`
= the table; `--emit <field>` = a per-target fork+deploy+~ playbook). The remap only fires
when the deploy emitted `ForkDonorPatch.txt` (`<forkId> <donorRealId>` lines, read at launch).
Method + findings: memory `project-ff9-fork-verification-harness`.

## Restore / revert

- `py tools/restore_memoria_dll.py <selector>` — copies the newest backup set whose name
  contains `<selector>` back into both Managed folders. `<selector>` = the timestamp
  `backup_memoria_dll.py` / `build_memoria.py` printed for YOUR pre-build snapshot — it is
  REQUIRED (a bare run prints usage + the newest backups and exits 2; the old no-arg default
  chased the long-gone `baseline` set). Run from the MAIN repo (`backups/` lives there).
- It **refuses a backup of the other engine generation** (`--across-generations` overrides): `backups/` holds
  years of DLL sets from before the move to Memoria v2026.11.09, and one of those over the moved install is an old
  engine on new tables, scripts and plugins. Back across the base move is the FULL restore,
  `py tools/deploy_memoria_full.py restore <install-move set>`. `tools/build_saxaudio.py` is retired on the new
  base for the same reason (its plugin is older than the base's own).
- The restore is **ALL-OR-NOTHING**: every destination is probed before the first copy, so a
  running FF9 (which memory-maps only the arch it runs) can no longer produce a half-restored
  mixed-version engine — it refuses and says to close the game.
- TRUE stock = re-run the Memoria patcher (`Memoria.Patcher.exe`).

## Engine-independence split

A NOVEL field runs on stock Memoria; a FORKED field REQUIRES the custom bundle (stock +
s23–s33 + the debug menu) — without it a fork loses the id-gated engine behaviors (Dante's
off-mesh exemption, narrow-map width, the fake-battle return, the softlock fixes). The shipped
faithful-opening therefore ships our custom Memoria (`dwix-custom-memoria-*.zip` = the dev
engine). Canonical statement + install paths: `ff9mapkit/docs/ENGINE.md`.

## Additional resources

- `ff9mapkit/docs/ENGINE.md` — stock vs custom engine, the three install paths, upstreaming.
- `ff9mapkit/docs/FORK_IDGATE_MAP.md` — the per-site fork-gate census + verification ledger.
- `memoria-patches/` + `memoria-patches/README.md` — every patch file and its status.
- Memory (read on demand): [[project-ff9-memoria-build]] — the full build recipe + gotchas;
  [[project-ff9-doeventcode-fork-gates]] — the four gate classes + the suite's origin story;
  [[project-ff9-fork-verification-harness]] — the harness method + verdicts.
