# Viewing a stock summon cast in Blender

**Status:** R0 BUILT (the quad fix, the view frame, the integer GTE, the view-only fence; gate `view_gates.py g0` PASS on 6 creatures, its control FAILS). R1 BUILT (`ff9mapkit/sfxhost/`: the study host carried in, `kit_host_parity.py` KP1 372/372 equal, KP2 rolls 1-3 9/9 vs `raster.run`, KP3 controls differ, study `hx_gates` 9/9 and `rx_gates` 19/19 untouched; fill census: only ef390 changes under 0x00FF). R2 BUILT (`summon-view make|capture|export`, the `.ff9cast` capture with its f13 self-check, the cast camera, the add-on's Import Cast 0.9.33; gate `view_gates.py g2` PASS on ef227/186/179/038/381 + Blender 5.1, every control FAILS). R3 BUILT (the creature in the cast: capture minor 1 -- summon/bones/prims tables + the container; the drawn gate, in-arena AND new by address or motion counter; the chained bake with a measured per-bone flight fallback; the one-tick-late hide mask keyed by Import Cast 0.9.34; gate `view_gates.py g3` on six creatures + Blender on four, every control and sensitivity check FAILS; adversarially reviewed: 16 findings fixed, then a verification round's 11 more). HANDEDNESS CONFIRMED: the owner's blind picks against in-game stills, 3 of 3 (frames 220/260/300); a five-agent blind panel with mirrored controls, unanimous; see "The handedness verdict" under R3. R4 BUILT (the Summons tab's View in Blender card: Export cast / Open folder / Choose + Default folder through the shell's job runner; the Stop path proven on Windows; docs current; see "As built (R4)"); OWNER-CONFIRMED: the owner imported Bahamut's cast in Blender and reported "camera follows well". R5 BUILT, in three gated steps: R5a BUILT (capture minor 2: the arena, the eff slots and their in-memory GEOMs, the whole VRAM log and its DLL-free replay; gate `view_gates.py g5` PASS on nine effects, every control fails or is n/a; see "As built (R5a)"); R5b BUILT (the placement: the join, the arena split, identification, the claims, THE CONTINUITY LAW's tracks, the untextured prop nodes and the validated `props` block; `make` / `capture` / `export` record and write the props by default, `--no-props` leaves them out; gate `view_gates.py g5` PASS on nine effects with Blender 5.1 -- every control and mutation fails, and BLENDER-P's own control; the gates and Blender found six export defects, each fixed under a named law with a CI test; adversarially reviewed at every step, the final review's 11 findings fixed; see "As built (R5b)"; the owner's first look, on Bahamut in Material view: "props grey as expected", which checks only that the props show, not each draw's placement); R5c BUILT (the look: each prop face wears the texture page, uv, stored colour and blend class the game drew it with, read off its exact packets, then the per-draw fade and the fold; Import Cast 0.9.36 rebuilds Memoria's blends under Raw + Non-Color; `--no-look` writes R5b's cast byte for byte; gate `view_gates.py g5` PASS on nine effects with Blender 5.1 -- every look part passes or is n/a natively, every control fails, holds run-level or is CI-only, BLENDER-R renders Memoria's equations; see "As built (R5c)"; OWNER-CHECKED at S7 on Bahamut, Phoenix and Ramuh in Blender: "they look good", before the fade and the fold, which the owner has not seen yet). R6-R9 PLANNED. The owner answered "Yes, plan it", "Yes, start R0", "Yes, start R1", "Yes, start R2", "Yes, start R3" (recommended defaults), "go R4" and "go R5". Decisions 4-7 are taken (7: the per-user default folder); 1 (the raster carry's provenance ruling, before R6) and 8-11 are still open.

**R1 deviations from the text below, measured:** (a) the pin table's `host` sub-dict holds only the seed RVA -- each later rung adds the RVAs it spends, measured and fenced then, rather than R1 pinning prototype numbers nothing reads; (b) KP3's caster control runs on ef179, because ef227 plays the same stream for either caster; (c) the host has a `refused` verdict (exit 64 + a tagged stderr line) so a host-side refusal is never reported as a plugin crash.
**Arc home:** `studies/summon-viewing-export/`.
**Viewing only:** nothing here goes back into the game.
**Evidence:** the survey's prototypes, renders and numbers are LOCAL ONLY (decoded stock art), under
`C:\gd\SCRATCH\summon-transplant\viewing-probe\` (lane folders, `-verify` folders, `critic\`, and every script in
`_scripts\`). Survey run `wf_d189b71b-e5b`; this plan was chosen by run `wf_d3ced92c-3ff` (4 scouts, 3 competing plans, 1 judge).

## Why (measured)

The viewing survey ran 13 agents, with an adversarial verifier on every lane. It found that no part of a stock cast is out of reach. Most parts, though, need the user's own `FF9SpecialEffectPlugin.dll` run headless.

| Part | Without the DLL | With the host |
|---|---|---|
| Camera | a sketch only: look direction right on 65% of frames, full camera right on 26% | exact per-frame M/H, ~1 px typical (2-6 px on ~7% of close-ups) |
| Flight | none | native per-bone matrices, bit-identical across rolls on ef227 (rebuilding from anchor∘clip-FK fails on Madeen, Ark and Shiva) |
| Props | ~303 GEOMs via static `so` bindings | per-draw arena matrices: 82-93% of draws identified (~62% on Leviathan/Odin), 93.5-99.7% of faces |
| Particles | none | a screen plate (faithful), or a 3D lift that is exact only from the game's viewpoint |
| Animated textures | texanim, which the PC never shows (VRAM static on 401/401 frames) | scroll phase, plus render-target and blur sequences |

The survey also found three bugs in what already ships:

1. **Mirror.** The summon glb is a left-right MIRROR of the game. det M.R = +0.997, and the kit negates Y only.
2. **Bowtie.** `summons/build.py:257` splits textured quads as (0,2,3), which bowties them: 83/83 quads on ef227 and 578/578 on ef186. (Fixed in R0.)
3. **Inside-out.** Creature glbs are inside-out (ef038 signed volume -2.43 and -1.72). The cause is the PSX inward front-face convention (on ef227, 0.986 of on-screen right-hand-inward faces match a drawn primitive, against 0.082 of the others), not the mirror. The survey's "2470/2470 disagree with NORMAL" is an artifact: these glbs carry no NORMAL (`build.py:259`).

Today the kit holds only the pin table (`sfxplugin.py:26-46`). The host is study code:
- `studies/custom-summons/headless/sfx_host.py`: 1,053 lines, stdlib only;
- `raster.py`: 1,766 lines, numpy.

At least 14 study scripts import them by path.

## Decisions this plan asks for

1. **raster.py MOVES, as a carry, at R6 only.**
   - **What moves:** about 1,190 lines into `summons/view/raster.py`. That is `raster.py:61-1206` (constants, `play_settings`, `KeyState`, `TextureCache` with its trackers, `FrameBuilder`, `Renderer`, `RasterHost`) and `:1330-1371` (`save_png`, `visible_cells`, `cell_cluts`, `source_book`).
   - **What stays in the study:** `run` (`:1223`; it loads the DLL in-process at `:1239-1240`), `mesh_summary`, and everything from `:1388` on.
   - **Why:** plates, the render target and the REFRESH-law decode all need it. A ~300-line minimal port would lose both the plate and the render target.
   - **PRECONDITION: your provenance ruling.** `SFXRender.cs`, `PSXTextureMgr.cs` and `SFXKey.cs` sit in Memoria's `Assembly-CSharp/` tree. That tree is decompiled game C# that Memoria's contributors edited:
     - the files carry decompiler-style casts;
     - they came in with `492a4786` "New Engine";
     - they are under MIT (c) 2017 Albeoris.
   - **Precedent:** the kit already ports plugin functions (`summons/container.py:127`) and cites SFXKey rules (`summons/render_target.py:6-12`). A line-for-line renderer on PyPI is a step up in scale.
   - **If you say no:** R0-R5 still ship.
2. **The host is a CARRY with a parity board, not a move behind shims.**
   - **Precedent:** master's `summons/mips.py` ("THIS IS A CARRY, NOT A REWRITE"), held equal to its study by `tier-w/retime_kit_parity.py`.
   - **Why not shims:** shims would silently disconnect three study tools:
     - `seed_probe.py:97` (`H.request_for = ...`);
     - `rx_gates.py:128` (`R.play_settings = ...`, inside a child code string);
     - master's `retime_kit_headless.py`, which patches `ctypes.CDLL` and calls `_child_main`.
   - **Cost:** about 2,000 duplicated lines, held equal by two parity boards. Shims can come at R9, at your word.
3. **The provenance scope widens.** `PROVENANCE.md:153-155` says the engine probes read "Never the per-bone skeletal array". This export bakes every bone matrix into a LOCAL glb, the same class as `summon-export`'s decoded clips. The first commit that loads a DLL adds a PROVENANCE section stating three things:
   - **The plugin:** it is the user's own. It is staged locally, run in a throwaway child, and never committed, file-patched or redistributed.
   - **Runtime writes:** there are exactly two, made only on the re-hashed pinned x64 build:
     - the seed word, only when `--roll` ≠ 0;
     - R7's hide mask, which is the write the s58 drive already makes.
   - **Output:** it goes only through `summons.export.assert_local_only` (`export.py:74-100`).
4. **The view frame is proper: (x,-y,-z)·0.01 (Rx180, det +1), for `summon-view` only.**
   - **How:** precondition with diag(1,1,-1), keep the triangle order, and reuse the unchanged emitter. This also turns the inward PSX faces outward.
   - **Untouched:**
     - the shared converters (`models/gltf.py:33-46`);
     - `summon-export`;
     - `summon-rig-ref`, whose rig must stay bit-identical (`skin_thomas.py:7`);
     - both summon-import routes.
   - **Guard:** view glbs carry `asset.extras {ff9_frame:"psx_view", view_only:true}`. `import_gltf` (`gltf.py:545`) and `parse_gltf_animations` (`models/anim.py:143`) refuse them.
5. **R0 changes the bytes `summon-export` ships** (the bowtie fix). The legacy inside-out winding stays as it is: summon-import's in-game culling is unmeasured, and the rule is one change per test.
6. **The plugin cache goes OUTSIDE any git tree**, at `provision._user_dir("cache")/sfxplugin/<sha12>` (`provision.py:61-72`). On Windows that is `%LOCALAPPDATA%\ff9mapkit\cache`. The alternative, `provision.cache_dir()`, is a gitignored folder INSIDE a checkout (`provision.py:97-107`), and gitignore is not a gate.
7. **The default output for public users.** `export.DEFAULT_OUT_DIR` is `C:/gd/SCRATCH/summon-transplant` for every Windows user (`export.py:45-46`). Recommended: `summon-view` defaults to a per-user `.../ff9mapkit/summon-view/ef###_r<roll>_<caster>/`. summon-export's own default was since moved to the per-user `%LOCALAPPDATA%\ff9mapkit\summons` (`FF9MAPKIT_SUMMON_DIR` overrides; an existing SCRATCH folder is still used).
8. **`make` defaults to camera + creature + props.** That capture is under ~10 MB; camera plus creature alone is under 1 MB. Plates, the 3D lift and texture tracks are opt-in, because one ef227 plate run took 163 s and wrote 35 MB.
9. **Texanim:** offer it behind `--texanim` ("authored intent, not shown on PC"), or not at all?
10. **The capture's VRAM fill.** The study host starts from zeros (`sfx_host.py:214`). Memoria's `RasterHost` fills 0x00FF (`raster.py:1169-1170`), which is what the RX gates were calibrated on. Recommended: 0x00FF for captures, zeros only for parity. R1 measures the difference.
11. **The Workspace card at R4.** Recommended: yes. It is small, and R1's Job Object makes Stop safe.

## Architecture: capture once, export with pure functions

Only one step needs the DLL: play the effect and record what it emits. Everything after that is a pure function of (capture, container). So the export side is tested on Linux CI with synthetic captures, and `summon-view export` runs on any OS.

| Module (`ff9mapkit/ff9mapkit/`) | Job | DLL | ~Lines | Rung |
|---|---|---|---|---|
| `sfxplugin.py` | x64 `host` sub-dict of measured RVAs; stays a literal dict, because the study loads it by path (`:8-9`) | no | +30 | R1 |
| `sfxhost/__init__.py` | a docstring and NO imports (going through `summons/__init__.py:27` would cost each child ~96 ms) | no | 20 | R1 |
| `sfxhost/core.py` | CARRY of `sfx_host.py:104-606`, plus `classify`, `h_changes`, `creature_window` | no | 650 | R1 |
| `sfxhost/memory.py` | reader seam (ReadProcessMemory, or a test buffer); `PinnedImage` re-hashes the loaded module before ANY pinned read or write | no | 230 | R1 |
| `sfxhost/stepper.py` | THE frame loop; replaces `sfx_host.py:699-775`, `raster.py:1239-1319` and five prototypes; takes `request_fn=`, `vram_fill=`, `roll=` | yes | 270 | R1 |
| `sfxhost/{stage,child}.py` | locate, hash, refuse, copy; the `-I` bootstrap, stdin container, PROGRESS relay, timeout, Job Object | yes | 430 | R1 |
| `sfxhost/capture.py` | `.ff9cast` writer, reader and self-checks (stdlib) | no | 440 | R2+ |
| `summons/view/{frame,gte,camera,glb,manifest}.py` | conventions, integer GTE, camera B, cast assembler, `view.json` | no | 950 | R0/R2 |
| `summons/view/{creature,props}.py` | drawn gate + native bake; arena split, GEOM identification, bindings | no | 900 | R3/R5 |
| `summons/view/{raster,replay,plates,textures}.py` | raster carry, replay, plates and lift, scroll tracks (numpy, imported lazily) | no | 2,150 | R6-R8 |
| `models/gltf.py`, `models/anim.py` | `build_model_gltf` split out of `emit_model_gltf` (byte-identical); view_only refusal | no | 40 | R0 |
| `cli.py`; `blender/ff9mapkit_blender/{castplan,summon_ops}.py` | the verb; a bpy-free plan + the Import Summon Cast operator | no | 510 | R2+ |

**The verb, `summon-view {capture,export,make}`.**
- **The action is a POSITIONAL CHOICE, not a nested subparser.** `test_cli_game_flag.py:19-36` walks only top-level parsers, so this is what keeps `--game` (`default=argparse.SUPPRESS`) fenced.
- **Placement:** the handler goes after `_cmd_summon_rig_ref` (`cli.py:2793-2813`). The parser goes after `sr` (`:10041`, or `:10149` on master).
- **Hands off:** the owned regions (`:3025` on, `:10122` on) and master's retime blocks are not touched.

**The child.**
- **Launch:** it runs as `sys.executable -I -c <bootstrap>`. The bootstrap inserts the PARENT's package root and asserts `ff9mapkit.__file__`. A plain `-I` relaunch, as at `sfx_host.py:891`, would silently import an installed kit.
- **Input:** the container arrives over stdin. There is no SCRATCH `_in` copy (`sfx_host.py:880-885`).
- **Dependencies:** stdlib only.
- **Output:** tables go to a work dir that carries the parent's local-only marker. The parent then dedups the uploads, assembles the `.ff9cast`, and runs the numpy writers.

**Reuse is read-only, through public functions only:**
- `rescore.read_stock_effect` (`rescore.py:289`);
- reskin's `so_record` (`:365`), `scenery_pages` (`:1419`), `id9_pages` (`:1509`) and `chunk_tag` (`:980`);
- never `_s32` or `_u16`.

## The capture file `<ef>_r<roll>_<caster>.ff9cast`

The capture is a stdlib zip (ZIP_DEFLATED) of `manifest.json` plus fixed-record little-endian tables. Both `struct` and `np.frombuffer` can read the tables. It holds no PNGs and no meshes.

`manifest.json` records:
- schema `ff9mapkit.sfxcast`, major 1;
- the ef, plus the container's sha256 and source;
- the plugin's sha256 and its pin keys;
- roll, caster, `vram_fill`, the frameIndex list and `parts`;
- for each run (full and hidden): outcome, `ended_at` and host errors;
- the self-checks and the kit version.

| Table | Contents |
|---|---|
| `camera` | M, H, OFX, OFY, the view pointer, and the 13 floats `SFX_UpdateCamera` returns |
| `summon` / `bones` | active, the `rec+0x54` counter, hide u32, anchor, bones-in-arena / raw 32-byte MATRIX × bones, on active frames |
| `prims` | frame, otz, arena offset, code, len, body |
| `effslots` / `geom_sigs` | eff-slot rows / encoded address → signature bytes and pool hash (joined to the container offline) |
| `arena` | per tick: start, cursor, gap offsets and bytes; creature blocks are stored by reference into `bones` |
| `vram_ops` / `uploads` | seq, frame, phase (play/update/late/walk/camera), kind, args, data ref / raw bytes only for loads not in the container |
| `hidden` | a keep-bitmask over the full run's prims, plus the raw frames that fail the subsequence check |

- **Versioning:** a new table keeps major 1. A changed record bumps the major, and an unknown major is refused.
- **Reuse:** a capture is reused while the container sha, plugin sha and schema all match.
- **Size, on ef227:** camera plus creature is under 1 MB; the full set is about 9-11 MB. Ark is 3-4x that.

## Conventions, locked once

All of these live in `summons/view/frame.py`, shared by every writer and gate.

- **Frame:** E = Rx180·0.01. Quaternions map (x,y,z,w)→(-x,-y,z,w), then pass through `_cquat`; together that is conjugation by Rx180.
- **Time:** t = frameIndex/15, so a Blender frame equals a plugin frameIndex. BattleTPS=15 is read from source; it was not timed in game. The repeated last row is dropped, and keys strictly increase.
- **One animation, animation 0:** Blender 5.1 mutes all the others.
  - STEP keys on a shared input.
  - It carries the camera TRS, the yfov pointer, the flight, the prop draws and the texture offsets. No clips.
  - It declares `KHR_animation_pointer`, `KHR_texture_transform` and `KHR_materials_unlit`.
- **Camera B:**
  - rotation: the SVD of Rx180·Rᵀ·Rx180;
  - position: the exact optical centre -R⁻¹t, from the raw fp12 R;
  - projection: yfov 2·atan(120/H), aspect 4/3, 320x240, cropped to rows 0-220.

  The re-anchor construction is rejected: it is 248 px off at p99 at 10-20k units, against camera B's 0.23 px.
- **Integer GTE reference:** LR/LT `>>12`; q = min((H<<16)//SZ, 0x1FFFF); SX/SY clamped to ±1024.
- **Drawn gate:** the bones pointer lies in this tick's arena half, and every bone matrix is finite. The 2% "fresh" rule is retired: it dropped 209 of Leviathan's 244 visible ticks.
- **Edge cases:**
  - a singular-bone tick hides the creature (ef227 f128);
  - an all-zero M holds the previous camera and is flagged (ef381 f422);
  - nothing is ever annotated from `rec+0x54`-1.
- **Defaults:** roll 0, the player caster, one roll per export. Between rolls, the camera differs on 79 ef227 frames; the flight does not.

## The rung ladder

Each rung is one or more commits and ends green on its domain tests.

There are two kinds of test:
- **Linux CI tests:** synthetic and kit-authored only.
- **Install-gated proofs:** run in `studies/summon-viewing-export/view_gates.py` (or the parity board), in the MAIN repo, never in pytest. They exit 0 (pass), 1 (a gate failed) or 2 (an input is missing, never a skip).

Every gate scores the WRITTEN artifact and names a control that must fail.

### R0: the shipped bugs and the view frame, DLL-free [S-M]

**Goal:** fix what every cast glb would inherit, and fence view files off from every round-trip importer.

**Deliverables:**
- One `_quad_fan(c)` helper, (0,1,2)+(1,3,2), used by both `_mesh_tris` (`build.py:169-175`) and `_adapt_meshes_textured` (`:254-257`). `repaint.py` is owned elsewhere and already uses the Z fan.
- `summons/view/frame.py` and `gte.py`.
- In `gltf.py`:
  - `build_model_gltf` split out of `emit_model_gltf` (`gltf.py:160`);
  - the view_only refusals;
  - the `gltf.py:9` docstring scoped to Unity-side data;
  - the stale `:308` comment fixed.
- A CHANGELOG "Fixed" entry that also corrects `CHANGELOG.md:5727`, this PLAN, and one CLAUDE.md §10 line.

**Proof (CI):**
- **The FT4 test** runs first on the unfixed line, where it must FAIL. It checks:
  - tris == [[0,1,2],[1,3,2]];
  - same-sign UV areas;
  - single coverage;
  - that `_mesh_tris` agrees.
- **A PSX-wound tetrahedron** exports with positive volume and vertices == (x,-y,-z)·0.01. Control: the legacy path gives negative volume.
- **Byte pins:** sha256 pins, taken before the split, of `emit_model_gltf` and of the UNTEXTURED `export_summon_glb` and `export_rig_ref` paths are unchanged after it. The textured path changes by design.

**Proof (install-gated):** 83/83 ef227 FT4 pairs share UV winding. Control: the old fan's 0/83.

**Owner check:** re-open Ramuh and Bahamut beside the old exports.

**How it fails:** a committed golden. None exists: no `.glb` is tracked, and `adapt_model` has two callers (`export.py:203`, `:233`).

**Files:**
- `summons/build.py`, `summons/view/{__init__,frame,gte}.py`, `models/gltf.py`, `models/anim.py`;
- tests: `test_summons_texture.py`, a new `test_summon_view_frame.py`, `test_model_gltf.py`, `test_model_anim.py`, `test_bone_labels.py`, `test_summons_export.py`;
- `CHANGELOG.md`, `CLAUDE.md`.

### R1: the host carried into the kit, proven equal to the study [L]

**Goal:** the kit stages the user's plugin, plays a container in a child it can kill, and reproduces the study host's census row exactly. The study files are not touched.

**Deliverables:**
- **`sfxhost/`.**
- **`stage.py`:**
  - x64 layout only (`sfx_host.py:630-634` also takes an arch-unchecked path);
  - a re-hash on every run (`resolve_bin`, `:667-674`, goes stale);
  - refusals worded like `deploy.py:1990-2021`: non-win32, 32-bit Python, an unpinned sha, and a missing CRT (skipped silently today, `:650-654`);
  - an explicit game path.
- **A KILL_ON_JOB_CLOSE Job Object,** because the Workspace's Stop kills only the direct child (`shell.py:9850-9855`).
- **An x64 `host` sub-dict in `sfxplugin.py`.** Each key is noted "headless-measured, not cast in game". The values come from `probe_native.py:35-42` and `sfx_host.py:185`:
  - seed `0x3231DC`;
  - effarr `0x220230` / 0x30;
  - psxctx `0x66C68` (+0x24 cursor, +0x14 view);
  - arena_src `0x66C60` (+0x4074);
  - kseg0 `0x5789D8` / `0x5789E0`;
  - region_ctx `0x576A10`;
  - scratchpad `0x5789E8`;
  - `rec+0x54`;
  - DATA `+0x08` / `+0x10` / `+0x40` / `+0x70`.
- **In the same commit:**
  - the tripwire gains `.dll`, `.ff9cast`, `ff9specialeffectplugin`, `msvcr120`, `msvcp120` and `ef\d{3}.bytes` classes, plus "no `.dll` in package-data";
  - decision 3's PROVENANCE section;
  - `sfxplugin.py:8-9` names the kit host.

**Proof (install-gated, `kit_host_parity.py`, whole corpus, roll 0, player, zero fill):**
- **KP1:** outcome, `stream_sha256`, `h_changes`, `creature_window` and `prim_frames` are equal on N/N. The timeout class is classified identically.
- **KP2:** rolls 1-3 on ef227, ef186 and ef179.
- **KP3 (control):** the legacy request (flgs=0) and `caster=enemy` must DIFFER on ef227.
- **KP4:** the untouched `hx_gates.py` stays 8/8, and `rx_gates.py --battery` stays 306/306.
- **Fill census:** which streams change under 0x00FF.

**How it fails:**
- a carried line drifts;
- a hook moves (reads must stay after the walk and before `SFX_UpdateCamera`, `sfx_host.py:753-756`);
- the `-I` child imports an installed kit.

**Tests (CI):**
- **`test_sfxhost.py`:**
  - ports `headless/test_sfx_host.py:35-358`;
  - a fake plugin (SFX_* callables, the CFUNCTYPE callback, a ~6 MB `_handle` buffer at the pinned RVAs) drives the loop order, the reads, and the seed and hide writes;
  - a `PinnedImage` mismatch leaves the buffer byte-identical;
  - a decoy root is refused;
  - `classify` runs on stub children.
- **`test_sfxhost_stage.py`,** on a tmp fake install under `_no_real_install` (`tests/test_worldforest.py:42-48`):
  - every refusal fires;
  - staging is idempotent;
  - a missing explicit game raises;
  - Windows only: the Job Object kills a sleeping grandchild.
- **`test_summon_deploy.py:381-424`** stays green.

**Files:**
- `sfxplugin.py`, `sfxhost/*`, `tests/test_sfxhost*.py`, `test_provenance_tripwire.py`;
- `docs/PROVENANCE.md`, `CHANGELOG.md`;
- `studies/custom-summons/headless/kit_host_parity.py`.

### R2: the capture file, the exact camera, the first Blender import [M]

**Goal:** `ff9mapkit summon-view make --ef 227` writes `ef227_cast.glb` plus `.view.json`. The add-on then opens it at 15 fps, over the full range, at 320x240, through the game's own camera.

**Deliverables:**
- **`capture.py` schema 1,** with the camera table and the f13 self-check.
- **`view/camera.py`, and `glb.py` v0:** the camera node, animation 0, the yfov pointer, the stamp.
- **`manifest.py`:** stdlib, vendored into the add-on via `VENDORED_EXTRA`, with a `test_vendor_sync.py` row.
- **The verb:**
  - every write goes through `assert_local_only`;
  - one PROGRESS line per stage (`shell.py:9846` otherwise says "no output for Ns");
  - exit codes 0/1/2;
  - `--from FILE` takes an edited container.
- **The add-on (`castplan.py`, `summon_ops.py`):**
  - sets fps 15, the frame range, 320x240, the border and the Standard view transform BEFORE `import_scene.gltf` (built: Standard, not Raw -- glTF imports base-colour textures as sRGB, which Raw would show linear and dark; R7's display-space particle blending revisits this per material, not by switching the scene);
  - makes the cast camera active;
  - with no export present, reports and copies `ff9mapkit summon-view make --ef N`;
  - is wired through `__init__.py:27-33`, a box after "3D Model" (`ui.py:238-244`), permissions and `sync_version`.

**Proof (install-gated):**
- **G2a (as built):** points at 300-20,000 units in front of the plugin's camera are projected through the camera read back from the WRITTEN glb (each track through its channel) and through the plugin's EXACT float projection: p99 ≤ 0.25 px and max ≤ 0.5 px (measured over 5 casts: p99 0.13-0.16, max ≤ 0.20). The integer GTE is a DISCLOSED reference, not the gate: ~1.0 px median, p99 2.1-2.5 px, and a near-camera clamp tail (36 px on Ark ef381) -- the integer pipeline's always-floor truncation adds a ~0.8 px bias no float camera can remove, so the planned "≤1 px on ≥99% vs the integer GTE" was unmeetable (30-41% of points). Controls that must fail, and do on every cast: OFX+1, H±1, the previous frame's camera, t=f/30. The re-anchor control was dropped (the kit never implements that construction). Degenerate/mirrored frames are excluded from scoring and must HOLD the previous key, noted (Ark ef381 f422).
- **G2b:** `SFX_UpdateCamera`'s floats equal the NEXT row's M+H on 100% of frames (ef227: 561/561). Control: the same row.
- **G2c:** two ef227 captures are byte-identical.
- **G2d:** the lint passes.
- **Local Blender 5.1:** keys are CONSTANT on integer frames. Control: a stock import shows 449/561 non-integer frames and a 1-250 range.

**Tests (CI):**
- **`test_sfxcast_capture.py`:** a round trip; an unknown major is refused; the f13 check fails on a shifted row.
- **`test_summon_view.py`:**
  - camera B against the GTE on a synthetic orbit, with the controls;
  - parsing, the `--game` fence, and the guard (every written file passed through it);
  - export runs with `sys.platform` patched to linux, and capture there exits 2.
- **`blender/tests/test_castplan.py`.**

**Files:**
- `sfxhost/capture.py`, `summons/view/*`, `cli.py`;
- the add-on's castplan, summon_ops, bridge, ui, `__init__` and manifest, plus `build_addon.py`;
- `tests/_sfxcast_synth.py` and the tests above;
- `view_gates.py`.

### R3: the creature's real flight, and the chirality verdict [M]

**Goal:** the cast glb carries the textured creature exactly where the plugin drew it, with front faces out, and the owner confirms the handedness against the game.

**Deliverables:**
- **Tables:** `summon`, `bones` and `prims`.
- **`creature.py`:**
  - the drawn gate;
  - a native bake onto one non-joint flight node: anchor TRS with a negative uniform scale on mirrored ticks (ef227 153-177);
  - bone locals solved against the composed parent (`bake_flight_glb.py:156-165`);
  - scale 0 while the creature is not drawn;
  - Madeen's sheared root orthonormalised, with its children re-solved;
  - `doubleSided: false`, set post-build, since `gltf.py:261` hard-codes True.
- **Per-mesh hide** (Ramuh's mesh 0, 156 rows): a `view.json` track that the importer keys. `KHR_node_visibility` is tried but not relied on.
- **Disclosures:** Fenrir's second copy; Bahamut's wings come out brown; GTE saturation; no widescreen, battle background or actors.

**Proof (install-gated):**
- **G3a:** the WRITTEN glb's skinned vertices equal native bone × vertex within 0.3% of span, on every drawn tick of ef038/179/186/227/251/381. Control: the anchor∘clip-FK rebuild fails on ef038 and ef251.
- **G3b:** faces seen through the written camera match captured prims within 1 px: ≥98% on ef227, ≥95% on ef186. Controls:
  - the pose 6 ticks earlier scores ≤11%;
  - the legacy diag(1,-1,1) frame scores IoU ≤0.7.
- **G3c:** matched faces are CCW-front at the NATIVE front-class share, not a round number. Re-derive the threshold at R3: of ef227's drawn (matched) faces only 0.753 are front-class (0.921 without screen-degenerate faces), so "≥95%" would fail correct output (R0 review). Control: the legacy frame with a mirror camera must sit far below it.
- **G3d:** the drawn gate agrees with projection on ≥98% of ticks (Leviathan has ~244). Control: fresh() gives 35/244 and FAILS.

**OWNER, BLIND CHIRALITY:**
1. The agent renders three frameIndex values of an asymmetric Bahamut pose. Each is shown beside its mirror, in random X/Y order.
2. The owner casts Bahamut, or the harness casts it log-only on a scratch bench and then closes the game. The owner picks the side that matches.
3. If the owner picks the mirror, STOP. The frame is one function: fix it, then re-run the R2-R3 gates.

**Tests (CI),** on a synthetic 3-bone capture:
- the read-back bake equals the native matrices;
- the sheared root's children are exact;
- a singular tick gets scale 0;
- a mirrored tick has det < 0;
- `doubleSided` is false only in view output.

**Files:** `sfxhost/{capture,memory}.py`, `summons/view/{creature,glb}.py`, `tests/test_summon_view.py`, `view_gates.py`, `SUMMONS.md`, `CHANGELOG.md`.

**As built (R3), and where measurement moved the plan:**
- **The drawn gate: in this tick's arena AND new.** "In this tick's arena" alone passed garbage blocks on Bahamut 416-516 (all even frames): the arena halves alternate, so a block composed two ticks ago lies inside this tick's range again. "New" means the block's address moved since the last tick (the stepper compares addresses, which never leave the child), OR the motion counter changed to a non-zero value. The review found the address test alone misses a real draw at the same address after one skipped tick (Ark f786, counter 24 -> 1, 11/11 faces on its primitives; f1002, 45 -> 4). The counter must land non-zero: Madeen's motion restarting without a draw reads 13 -> 0 over a garbage block (f373). It is a MOTION-FRAME counter, extra evidence and not a per-draw tick: it holds on many draws (313 of Ark's 607), so a same-address redraw with the counter held is still missed. One is measured (Ark f1378, nothing on screen). G3d measures the gate against projection on every scorable tick of all six creatures, with two controls: the retired fresh() rule fails, and every tick the in-arena test alone would admit (Bahamut 51) puts nothing on a primitive or holds a garbage block.
- **Capture minor 1:** `summon` (one row per camera row: active, counter, hide, anchor, the gate's evidence), `bones` (every block read, stale ones included, so G3d can project them), opt-in `prims`, and `container.bin` (the export needs nothing else). New `host` pins: `rec_counter`, `data_anchor`, the arena source and rebase, the PSX context cursor, the address decoder. The capture identity covers those and the seed word a roll writes. A build pinned without them makes a camera-only cast instead of being refused.
- **The bake: each joint's local is solved against its parent's COMPOSED written world**, parent = FF9 parent, unless the chain is materially off (above ROUGH_LIMIT of the creature's scale) and hanging it from the flight halves that. Both options are measured over the same ticks: those drawn at least ROUGH_SCALE of full size, since fp12 rounding decides the rest (Bahamut f129, at 0.015, moved two bones on noise before the review). The hierarchy is static, so the choice is per cast. Two measurements forced this instead of either pure layout:
  - *A flat skeleton fails Leviathan:* the plugin composes non-uniform per-bone scale down the chain, so its WORLD matrices are sheared (0.052 off orthogonal) while its chained locals are clean (0.005). Flat: 0.94% of the posed span; chained: 0.41%, the fp12 floor at its 0.125 scale. G3a gates flat >= 1.5x the cast on Leviathan.
  - *A pure chain fails Madeen:* "the sheared root" is bone 0 holding junk words on 199-209 (column norms near 8, a root 4e6 units away). It carries no vertex, and its children are clean in the world. Chained against it they break (24% of the rest span). The vote hangs bones 1 and 73, and only those, from the flight.
  - Each local is written as rotation x axis scale (exact for orthogonal columns, mirrors included).
  - A parent THIN on any axis -- squashed to a plane, a line or a point, or within 8 fp12 steps of it -- no longer moves its branch for the whole cast or hides the creature (review findings). The parent's live axes come from a Jacobi eigen-decomposition of A^T A. The child's local is solved there and completed along the thin axes by orthogonality of its columns, nearest the previous local: Levenberg-Marquardt with step acceptance, multi-started from the previous local, the closed-form pair and the one-parameter-family shapes. Between 8 and 64 steps, the plain inverse is also tried and the closer of the two is kept.
  - The verification round broke the first completion (an undamped Gauss-Newton that fell into a 2-cycle, 9% of the creature's size on an all-flat cast). Now: an all-flat 399-tick cast stays under 0.0013 of the rest span, and 4000 random flat-parent fits (mirrors included, the previous pose up to the rest pose) are all at the rounding floor (max 0.0019 of the creature's scale). What stays off is the child's integer-rounded offset, which a plane cannot carry.
- **Blender keeps it:** the importer's default bone heuristic turns each edit bone by a signed axis permutation, so a non-uniform scale survives; the deepest common ancestor of a skin's joints becomes the armature OBJECT, so the flight node is the armature object (its negative and zero scales are object scales).
- **The hide mask:** bit i hides mesh i (Ramuh 0x1 -> mesh 0 at 10% matched, 0x6 -> meshes 1-2), ONE TICK LATE. The program writes the mask after the creature's draw, so tick n draws with the mask recorded on tick n-1: recorded 0x6 on f91 with meshes 1-2 still fully drawn, hidden from f92; recorded 0 on f103, drawn again from f104. The first G3d run caught it at f103. Blender 5.1 has no `KHR_node_visibility`, so it is a `mesh_visibility` track in the `.view.json` that Import Cast keys (add-on 0.9.34). Blender does not evaluate a hidden object, so the Blender check skips a mesh on its hidden frames (the first run read a stale Ramuh mesh 0 at f205: "83%").
- **Gate definitions, re-derived on the data and hardened by the review** (`gate_creature.py`):
  - THE VERTEX MAP. Every written vertex is matched to the container pool vertex whose bind position the MODEL gives it, on the same bone. Pool vertices on one bone at one position form a class, and every face corner must be covered. The first gates rebuilt the "plugin vertex" from the written file itself, so a shifted POSITION or a wrong JOINTS_0 cancelled out. Now each of those mutations fails the gate, as do a reversed index buffer and a broken show/hide track.
  - G3a is scored against the creature's REST span. Leviathan is drawn at 0.125 scale for most of its cast, where one fp12 step is already 0.2% of an element, so the posed span would grade rounding.
  - G3b's candidates are the faces the PLUGIN drew (its integer projection on a captured primitive). Against every face the float camera "sees", 93% match: the plugin also culls by depth and the near plane and saturates. Within 1 px, Bahamut and Ark land 99.4%, Ramuh 97% and Madeen 98%, but Shiva 86% and Leviathan 90%. Their misses sit near the camera (median depth ~500), where the integer GTE truncates 2-3 px (R2's p99 2.1-2.5 px floor). Within 2 px every creature is at least 98.5%. The gate keeps the plan's 1-px thresholds (ef227 98%, ef186 95%) and adds 2 px >= 98% for all.
  - G3c reads the WRITTEN index buffer. Each written triangle's orientation is compared with the native class of the same triangle, and triangles with a native cross under 4 px^2 are left out: the disagreements are thin triangles the integer rounding flips (Leviathan 0.979 / 0.988 / 0.995 / 0.998 at 2 / 4 / 8 / 16 px^2). The first control (the legacy frame through a mirror camera) was algebraically 1 - agree and is gone. The reversed index buffer is reported as a SENSITIVITY check, not as corroboration.
  - SHOW/HIDE: on every key, the written flight shows the creature exactly where the plugin drew it. The written per-mesh track hides a mesh exactly where the mask recorded on the previous tick has its bit; the delay is restated in the gate, not taken from the kit.
  - CONNECTIVITY (verification round): the written index triangles must join exactly the container's triangles, as class sets. Without it, 30% dropped triangles, 10% scrambled ones, or JOINTS_0 swapped on the ~100 vertex pairs that coincide at rest on different bones passed every gate; each now fails.
- **Chirality sheet:** `chirality.py make` renders five frames (180/220/260/300/380) through the written camera in Blender and seals the X/Y order. It refuses a frame the cast does not show, or one within 5/255 of its own mirror. `chirality.py reveal --picks` takes X, Y or `?`: a `?` is INCONCLUSIVE, never confirmed, and a guesser confirms 1 time in 32.

**The handedness verdict: CONFIRMED.** The view frame matches the game; `summons/view/frame.py` needs no fix.
- **The live watch was too weak an instrument.** The harness cast Bahamut on bench 30301 (deployed, cast, reverted, game closed) and the owner watched. Bahamut spins, and each frame is on screen for a fraction of a second. The owner called 2 of 5 rows at low confidence (180 X, 380 Y), and both were the cast; the other three were `?`, so the result was INCONCLUSIVE. Their first look at the sheet alone ("the right column" for all five) would have been STOP on frame 180.
- **`chirality.py stills`, the stronger instrument.** It puts each frame's in-game moment (three harness screenshots) above the render and its mirror. The owner's blind picks on frames 220/260/300 were X, Y, Y: 3 of 3 on the cast, a guess 1 time in 8. Across both sheets the owner committed to five frames, all on the cast, and never picked the mirror.
- **Timing comes from the camera cuts, not the pictures.** The probe log records the game camera on every effect frame, and a cut shows as a sudden scene change between two shots. The cuts pin the effect start to t0 = 3.36-3.43 s of the run: the five clearest cuts land on changes ranked 1, 8, 9, 11 and 20 of 165. A first fit that correlated renders with screenshots landed 0.47 s late (a 7% margin), on stills after a cut. One t0 at 15 frames per second places cuts from f128 to f553 on scene changes, 28 s apart.
- **A blind agent panel calibrated the sheet.** Five agents saw an 8-row set: frames 180/220/260/300 plus a twin of each whose stills are mirrored, shuffled, HUD masked. All five picked identically on every row, almost all at high confidence, and every row agreed with the export. Because the twins are recognisable, that is four independent judgments: 1 in 16 for a guesser, not the 1 in 256 the tool first printed.
- **The leak review** (image forensics plus code) found no cue that tells the original tile from its flip: the backgrounds are flat, the dither does not repeat, the labels are identical, and the tiles are exact mirrors. It did find six ways the tool could mislead, all fixed:
  - the odds now count distinct frames;
  - a twin keeps its real row's sides, so a fixed-letter or original-favouring viewer fails one row of the pair;
  - `--controls` forces `--shuffle` and `--mask-hud`;
  - a frame whose camera shot holds no still is refused;
  - a set is rewritten whole;
  - a rival timing peak at any distance, a plateau wider than one shot interval, and a uniform (flash or fade) shot no longer pass silently.
  One caveat stays documented: the viewer must not see `efNNN/renders`.
- **Second check, by the agent before either reveal:** frame-matched screenshots favoured the export on all four legible frames; frame 380 falls in the white Mega Flare flash in game.

### R4: one click from the Summons tab, plus the docs (first shippable milestone) [M]

**Goal:** pick a summon in the Workspace, click Export cast, import it in Blender, and watch it play. Every doc, skill and catalog is current.

**Deliverables:**
- **A new `widgets.section("View in Blender")` card,** after `_camera_box` (`summonsdoc.py:411`):
  - it stays out of "Spec and build", because that row's count is fenced at `test_workspace_summons.py:844-852` and `spec_box` hides when an effect has no palette rows;
  - `view_argv()` and `run_view()` go through `self._run`, not `_ACTIONS` (`:52`);
  - it adds an `_ask_view_folder` seam beside `:1188`, and shares `_set_jobs_busy` (`:1284`);
  - the job subject never says "deploy" (`shell.py:9875`);
  - it is disabled on non-win32, with no I/O at construction;
  - it gets an Open folder button, and the `:22-26` docstring is restated.
- **gui_snap:** a `view` state in `tools/gui_snap.py` (`SUMMON_STATES`, `:1842`).
- **Docs:**
  - `SUMMONS.md` (`:44-47`, `:346`, provenance, the reuse table, a new section);
  - `FEATURES.md:132-134`, `README.md:67`, `what-can-i-do.md`, `blender/README.md`;
  - `authoring-ff9-battles/SKILL.md`, with its frontmatter verified by PARSING;
  - `workspace-map.md`;
  - the memory `project-ff9-custom-summons.md` (a surgical edit) and its index line.

**Proof:**
- gui_snap renders `view`, and the PNG is READ.
- The shell call-site fence (`test_workspace_summons.py:869-894`) reaches the real `run_job`.
- The owner clicks through on Bahamut.

**How it fails:** a mechanism that no call site spends, I/O at construction, or a Stop that orphans the child.

**Tests (CI),** in `test_workspace_summons.py`:
- argv with and without seams;
- the dialog seam, stubbed in `_answer_dialogs` (`:97-104`);
- shared busy state, the subject, no construction I/O, and a11y;
- `:336-345` still holds.

`uiharvest` is untouched, since `forms.py` does not change.

**Files:** `summonsdoc.py`, `tools/gui_snap.py`, `tests/test_workspace_summons.py`, and the docs, skill and memory listed above.

**As built (R4), and where review moved the plan:**
- **The card** (`summonsdoc._view_box`, below Camera shots and outside Spec and build) has four buttons:
  - **Export cast** runs `summon-view make --ef N` through `self._run`, the shell's `run_job`. `--from` and `--out` appear only from a seam or the folder choice. The subject reads "Summon view — export the ef### cast" and never says "deploy".
  - **Open folder** opens only when THIS effect's `<run>_cast.glb` exists. A chosen folder is shared by every effect and always exists (the dialog picks existing ones), so the first cut's folder check could never say "export first".
  - **Choose folder…** sets `--out`.
  - **Default folder** appears after a choice and goes back to the seam's folder.
- **One job at a time with the five reskin buttons:** `_set_jobs_busy` calls `_sync_view_buttons`, which grey Export and the folder choice. Open folder does not wait. Off Windows, every button stays greyed whatever the busy state.
- **The platform gate is `sys.platform` only** (`_view_platform_ok`, looked up by name). `sfxhost.stage.platform_refusal()` asks `platform.machine()`, which can run a WMI query: I/O this tab must not spend uninvited. The CLI makes the full check and reports its refusal.
- **No I/O uninvited, measured:** a test spies on `Path.exists/is_dir/is_file/stat` under the pinned per-user folder. Picking, retheming and a whole job cycle make no look; Open folder makes the only one, which also calibrates the spy.
- **Status lines carry their effect.** A finished line about another effect is cleared on a pick; a running job's line stays, since it names its effect. A job that finishes while another effect is shown names its folder instead of the Open folder button.
- **Stop:**
  - The stop flag is read when the job ENDS. The shell resets it at each launch, so a read at the click would report the previous job's Stop.
  - The shell now passes `was_stopped=lambda: bool(self._stopped)`, as it does for TraceDoc.
  - **The Stop path is proven** (`test_sfxhost::test_the_job_kills_the_host_when_the_workspace_stops_the_cli`). A stand-in CLI launches a stub host through the real launcher and is TerminateProcess'd, the way QProcess.kill works; the host dies with it. The control (no job) survives.
  - Until R4 only the timeout path was tested.
- **`rewire` (the tests' and gui_snap's seam swap) now also swaps the shell's runner for the recording `_Runner`** and pins `view_out` into scratch. Left live, a click from a snap would have started the real CLI. The shell fence asserts `sd._run == win.run_job` before it rewires.
- **Proof:**
  - `gui_snap summons:view` was rendered and READ in dark/100 and light/150, mid-export and exported.
  - 60 tab tests pass. A 20-mutation sweep over the card and the shell wiring is caught 20/20; one survivor in the first run (the running job's effect not cleared at the end) got its assertion.
  - Three review lenses (lifecycle, the GUI laws, can-the-tests-fail) found 17 items. Every one is fixed except one below.
- **Owed:** the owner's click-through on Bahamut.
- **Fixed after R4, at the owner's word:** the review's pre-existing shell gap. `run_job` connected only `QProcess.finished`, and a program that FAILS TO START emits only `errorOccurred(FailedToStart)`, so the job never ended and every tab stayed busy until restart. `shell._proc_error` now ends such a job through `_proc_done` (exit -1, "Could not start …"). It answers FailedToStart alone: the Stop kill also emits an error, then `finished`. Fenced by a real-QProcess missing-program test and a real-Stop end-once test in `test_workspace_jobloop.py`; four mutations are all caught.

### R5: the set: props placed per draw and textured (no raster) [L]

**Goal:** every identified prop draw stands where the plugin put it on every tick, wearing its real texture where a binding is known, with coverage stated per effect.

**Deliverables:**
- **Tables:** `effslots`, `geom_sigs`, `arena`, `vram_ops` and `uploads`, tagged by frame and phase. (`probe_native` tagged everything frame -1.)
- **`props.py`, placement:**
  - the arena split: the last matrix in a gap owns the prims that follow it, with a block size per candidate GEOM's bone count (`find_mats` shattered 19-bone props);
  - candidate order: active slots first, then every GEOM;
  - twins told apart by pool hash;
  - each draw matched to the nearest draw of the previous tick.
- **Bindings,** in this order:
  1. static `so` (via the public reskin API);
  2. host ties;
  3. stage-2 ties.

  The PRED-first undercount is fixed, and never-drawn faces are flagged.
- **Mesh data:** COLOR_0 and a blend class in extras. Texels are decoded from the replayed stdlib `Vram`.
- **The add-on** rebuilds ADD, SUB and semi-transparent materials.
- **Reports:** the view pointer per tick (gap 9). Ramuh's disc, 35 px off, is disclosed.

**Proof (install-gated):**
- **G5a:** 100% of prim pointers lie in [start, cursor]. Control: the other half scores ~0%.
- **G5b:** the replayed `Vram` sha equals the child's on every frame of ef211/227/429. Control: drop the MOVE ops.
- **G5c:** prop front faces match ≥99% on ef227 and ≥97% on ef186. Controls: a 4 px nudge scores ≤1%; the matrix from 6 ticks earlier scores ≤3%.
- **G5d:** the manifest's coverage equals the board's own count. Leviathan/Odin (~62%) are disclosed.
- **G5e:** no prim is claimed twice.
- **G5f:** `so`-bound texels equal the replayed decode. Control: the CLUT shifted by one row.
- **Owner check:** Bahamut, Phoenix and Ramuh with their sets.

**Tests (CI),** on synthetic GEOMs (`test_summons_build._synthetic_geom_blob`):
- a 19-bone block yields ONE draw;
- 3 draws per tick;
- binding precedence;
- the 4/8/15bpp decode.

**Files:** `sfxhost/{capture,memory}.py`, `summons/view/{props,glb,manifest}.py`, the add-on, the tests, `view_gates.py`.

**R5 is built in three steps, each one gated:**
- **R5a, the capture:** everything the run must record for the props, recorded and proven whole. No export change.
- **R5b, the placement:** props.py splits the arena into draws, names each draw's GEOM, claims its packets, and puts the props in the glb (G5c, G5e).
- **R5c, the look:** bindings, texels from the replayed VRAM, the blend classes, the add-on's materials, and the coverage report (G5d, G5f, the owner check).

**As built (R5a), and where the survey and review moved the plan:**
- **Capture schema minor 2,** written only by a props run (`stepper.play(props=True)`, `cast.capture_effect(props=True)`). It adds eight tables, all or none:
  - `arena`: per row, the tick's arena start as an RVA, the cursor as an offset from it, and the view word before the update and after the walk. Each is None where unread.
  - `prim_off`: every kept primitive's offset in its tick's arena.
  - `gaps`: the arena bytes no returned packet covers. The draws' matrix blocks live here.
  - `effslots`: every active slot, every row. It holds shade / drawoff / slice, the parent bone, the GEOM address and its index into `geoms`, the anchor, and the last-draw matrix (`m`, always read where it points; `m_off`, its arena offset when it lies there).
  - `geoms`: each distinct in-memory GEOM: header, vertex pool, vertices per mesh.
  - `vram_ops` + `uploads`: every VRAM write with its order, row and phase. A load that is a slice of the container keeps only its offset; any other load's bytes go to `uploads` once.
  - `vram_sha`: the host's VRAM sha256 at each tick's end.
  - A minor-1 capture still reads, but is not reused: the next export makes the capture again, once.
- **`geom_sigs` became in-memory GEOM records.** A header signature cannot tell twins apart, and Shiva ANIMATES its prop pools, so the record keeps the pool itself. R5b must place the pool the slot drew, not the container's.
- **The vertices-per-bone pointer is relocated in memory too** (818 live pointers, none relative). `memory._rel` follows both of the loader's forms; a 0 pointer is no pointer.
- **A last-draw matrix inside this tick's arena is NOT proof of a draw this tick.** The halves alternate, so a block from two ticks back lands there too: 8-71% of the in-arena matrices overlapped a packet this tick returned. Both values are kept; R5b accepts a matrix as this tick's only inside one of this tick's gaps.
- **The VRAM log** (`sfxhost/vramlog.py`) is a `core.Host` subclass: the carried host does the write first, then the log notes it. A load's bytes are copied inside the callback, the one moment the plugin's buffer is valid. `screenshot` is a DR_MOVE from the screen area, which the loop skips and so does the replay. The row is the stepper's tick, never the plugin's frameIndex (the last row repeats it).
- **`summons/view/vram.replay`** rebuilds the VRAM tick by tick from the fill and the log, with no DLL. It follows the host's own rules: a write with no width or height writes nothing, and a store writes nothing.
- **Bounds:**
  - The arena start is used only inside the plugin image, and the cursor only within `ARENA_MAX` (4 MiB; Leviathan's measured maximum is 118,332 bytes).
  - A GEOM is followed only within 128 bones, 64 meshes, 65,535 vertices per mesh and 1 MiB of pool; Odin's 97-bone creature is the largest bone count seen.
  - What `read` refuses, `build` refuses too: a gap or a slot matrix past its tick's cursor, a slot field wider than its column, a VRAM write larger than VRAM, a log row past the run.
  - No address leaves the child: a host error's address is blanked.
- **Proof:**
  - **G5 PASS on nine effects** (`view_gates.py g5 --recapture`, ef211/227/429/186/179/038/251/261/381):
    - **G5a:** 5,536,277 of 5,536,277 packets lie whole (head and body) inside their own tick's arena, with no tick unread. Control: placed in the other half, 0 of them land inside.
    - **G5b:** the replay equals the run's VRAM on 5,392 of 5,392 frames. Control: dropping the moves diverges on every effect that moves; Odin (ef261) moves nothing, so its control is n/a, never a pass.
    - **The GEOM reads:** every effect has slots drawing a GEOM, and every one of the 409 in-memory GEOMs joins a container GEOM's header.
  - **KP1** (`kit_host_parity.py kp1 --only 211,227,429,186,179,38`): 6/6 equal. A default run is still the study's.
  - **The gate caught a review fix's regression.** Bounding the cursor as `0 < cursor - start` turned every tick that drew nothing (cursor AT the start) into an unread one: Bahamut's first ten and last fifty, 74 of Carbuncle's 144. An empty arena is offset 0, not None; a test now pins it.
  - **Tests:** 209 in the five summon-view files. An 18-mutation sweep over the new reads, the stepper, the log, the capture bounds, the replay and the child's scrub is caught 18/18.
  - **Review:** four lenses (format, memory reads, prior art, can-the-tests-fail) found 14 defects and a list of test gaps; every one is fixed.
- **Measured for R5b:**
  - **Twins down to the pool:** ef211 has 2 GEOMs whose pool matches more than one container GEOM, Ark (ef381) 4, Shiva (ef038) 14. The bytes cannot tell those apart; the slot must.
  - **Animated pools:** 214 of Shiva's 242 in-memory GEOMs match NO container pool. R5b places the pool the slot drew.
  - Every live prop GEOM is 1 bone / 1 mesh, with at most 420 vertices.
  - The view word holds one value per cast, and never moves inside a tick.
  - Ark, the longest cast, captures with props in 23-25 s (32.6 MB).

**As built (R5b): every identified prop draw stands where the plugin put it, on every key -- gated on the written cast and in Blender.**
- **What R5b ships.**
  - `summons/view/props.py` (stdlib): the JOIN of every in-memory GEOM record to one container GEOM (409 of 409 on the nine); EXPLODED records by the corner law, drawn a tick late (Shiva: 207 of its 214 exploded draws place the record of t-1); the ARENA SPLIT into heads (slot links, strict scan matrices, multi-bone blocks), the creature's block excluded by reference, the packets before a tick's first head left in `pre`; tiered IDENTIFICATION (T1 the head's linked slots ... T5 every record; accepted at evidence >= 3 and front share >= 0.5); packet CLAIMS (`Draw.ties`, R5c's binding seam); misses in four classes; TRACKS; `attach`.
  - In the cast glb, under a root `ff9_cast_props`: one node per track (`ff9_prop_<geom>_<k>`), untextured grey, a culled and a no-cull primitive, one-hot morph targets for exploded families, change-only STEP keys on each channel's own input, hidden at scale 0; `_mirrored` meshes; THE TWIN LAW's vertex copies.
  - The validated `props` block in `.view.json` (identification, claims, misses, disclosures), vendored; add-on 0.9.35.
  - The CLI: `make` / `capture` record the props and `export` writes them, `--no-props` leaves them out; one props line after an export.
  - The gates: `gate_props.py` (G5c, G5e, their controls and mutations) and BLENDER-P (`blender_cast_check.py`, `blender_props.py`, Blender 5.1), all run by `view_gates.py g5`.

  | Identification (the written sidecars) | ef211 | ef227 | ef429 | ef186 | ef179 | ef038 | ef251 | ef261 | Ark |
  |---|---|---|---|---|---|---|---|---|---|
  | identified / draws with packets | 514 / 518 | 1,638 / 1,672 | 58 / 58 | 344 / 385 | 501 / 629 | 787 / 828 | 5,639 / 5,738 | 151 / 204 | 10,155 / 11,168 |
  | share | 99.2% | 98.0% | 100% | 89.4% | 79.7% | 95.0% | 98.3% | 74.0% | 90.9% |
  | T1 / T2 / T3 / T5 | 344 / 170 / 0 / 0 | 753 / 882 / 2 / 1 | 57 / 0 / 0 / 1 | 344 / 0 / 0 / 0 | 480 / 18 / 2 / 1 | 601 / 92 / 94 / 0 | 3,767 / 1,170 / 702 / 0 | 151 / 0 / 0 / 0 | 6,057 / 3,043 / 948 / 107 |
  | links overruled by the packets | 1 | 2 | 0 | 0 | 1 | 0 | 42 | 0 | 107 |
  | nodes written | 13 | 37 | 1 | 9 | 19 | 45 | 103 | 7 | 167 |

- **The laws added against the design**, each with its measured basis:
  - THE TIE ORDER (S4b): a face ties the packet nearest summed over its corners, an equal one the lowest ARENA offset -- never the capture's listing order. The nine place identically with prims and offsets shuffled (9 of 9).
  - THE CONTINUITY LAW (S5): a linked draw continues its slot's track; the rest take the family's previous-key tracks by nearest 3D translation (greedy), leftovers the lowest free index. Arena order differs from nearest on 41 / 177 (ef227), 59 / 310 (ef251) and 104 / 791 (Ark) transitions, its p95 jump 1,140 / 2,788 / 1,426 against nearest's 957 / 528 / 273.
  - THE MIRROR LAW (S6): a mirrored draw rides a track of its own, wearing its family's mesh wound the other way -- glTF fronts a negative determinant's clockwise faces, the plugin culls on screen winding. Written plain, 1 of 75 (ef186) and 0 of 226 (Ark) of their triangles agreed with the game; now 74 / 74 and 226 / 226.
  - THE DECOMPOSITION LAW (S6): the pose is the POLAR rotation (stdlib Jacobi, numpy's SVD polar within 1.4e-14), not Gram-Schmidt, which put the shear on the smaller columns: 25 ef251 node-keys failed G5c-v at 0.48% of the span (now 0.242% worst), ef211's G5e-c read 0.9806 (now 0.99964).
  - THE RANK's front share (S6): within a tier, front share breaks the tie after claims and evidence (4 ef251 draws move).
  - THE PARTIAL LAW (S6): an unlinked partial winner yields to a later tier's candidate that claims and evidences at least as much at a strictly higher front share. Shiva's 402 doubled faces (G5e-p) go to 0; 'stacked' 63 -> 1.
  - THE WHOLE CHALLENGE (S6 review): any winner leaving a packet of its window unclaimed yields to a later tier's whole candidate (front 1.0) that claims and evidences strictly more. Ark's 23 wrong-GEOM survivors (the subset 0x132d50 inside 0x119b4c; the links 0x85e78 and 0x870c0) go to 0; 43 Ark draws move.
  - THE TWIN LAW (S7): a triangle whose vertex set its primitive already used is written on copies of its vertices. Blender's importer (`Mesh.validate`) dropped 487 of Ark's 23,509 node triangles, each a reversed twin; now 23,509 of 23,509.
  - THE FOLD SPLIT (S6 review, gate): a culled quad a viewer shows by its second triangle alone (the first back, or collapsed on screen) is one the plugin decides on the first: set aside, scored apart, its share <= `G5C_FOLD_MAX` 10%. ef261's 75 folds (none drawn) would put its G5c-p at 93.96%.
  - THE MUTATION FILL (S7; order-free at S8, gate): a mutation every mutation effect leaves n/a runs on the first other effect where it applies; `g5` gates the mutation effects first, so `--ef 381,38,227` passes as the default order does.
- **S8's gate hardening** (the S6 / S7 verifiers' open items):
  - G5c-p now scores the NO-CULL quads a viewer shows by their second triangle alone (the first collapsed on screen; the game draws them whole): +35 / 15 / 74 / 14 / 191 / 139 / 7,708 candidates on ef227 / 429 / 186 / 179 / 038 / 251 / Ark, all on a packet at 1 px but 29 of Ark's (largest 1,547 px^2). G5c-p moves by at most 0.004 pp (Ark 99.881 -> 99.877%); the culled fold split is unchanged. Through the controls: ef038's nudge 0.052 -> 0.067%, Ark's f1438 DOUBLED swap now fails G5c-p's rate (6 -> 5 DOUBLED).
  - THE READING (`mesh_reading`): a mesh at its GEOM's corner total is exploded by count unless the GEOM has twin faces (Ark's 16 only), where the written mesh decides against the container -- the corner expansion (vertex for vertex, triangles on one face's corners) or the pool then THE TWIN LAW's copies -- else it is REFUSED (exit 2, named). A plain mesh's morph target matches a record on its pool part, each copy moving with its vertex. On the nine every reading equals the count's (ef038's 7 exploded), none refused.
  - THE KEY-TIME TOLERANCE: a key is on an integer frame within max(1e-4, 4 float32 steps of its time) frames. Through float32 seconds and a float32 frame, a fixed 1e-4 fails integer keys from frame 1,925 (153 of 6,000); the nine end by frame 1,746.
  - BLENDER-P's per-run CONTROL (`view_gates.BLENDER_CONTROL`): the first Blender effect's cast with every prop triangle reversed, imported beside its faithful sidecar and judged against the faithful payload, must fail the polygons; passing fails the run (exit 1), never running is n/a (exit 2).
  - A camera-only cast (ef429: its capture holds no creature) is checked as such in Blender: no armature, no creature mesh.
  - CI: the S6 verifier's six unpinned sub-terms and every rule above are pinned; 35 gate mutants on copies of the study files, 35 caught (study tests 130).
- **The R5b review's fixes** (each with a test that fails without it):
  - THE ARMATURE LAW (kit): a multi-bone track node's STATIC scale is 1, not 0. Blender 5.1's importer puts the prop's armature object there and divides each bone's length by its largest static scale: a static 0 failed Import Cast for the whole cast (ZeroDivisionError, `imp/node.py`), reproduced on two synthetic two-bone casts and gone after (both FINISHED; every key's world vertices equal glTF's, the hidden keys at world scale 0). A viewer that does not play the cast shows such a prop at its first draw.
  - THE MIRROR LAW is ONE-bone (kit and gate): a multi-bone draw with a mirrored bone stays on its track, on the plain winding -- the mirror is in the joints, the skinned mesh object's det stays +1.0 in Blender, so a rewound skin showed 0 of 8 of the faces the game drew; now 8 of 8 on both keys, in Blender too. The gate fronts a skinned node by its mesh node's determinant, never a joint's. Disclosed per cast.
  - THE SHARED SETS (gate, G5c-map): every container triangle must be named by a written one of its own -- on a position set faces share (THE TWIN LAW's pairs) by its oriented cycle under the mesh's rule, an exploded one by its corners' indices. Before, Ark's 876 twin triangles were named by none, G5c-o skipped them and G5c-p read the gate's own corners: the review's Ark rewrite with every pair one-sided, and its ef038 rewrite with 286 / 572 shard triangles on other shards' corners, passed every gate. Now they fail G5c-map (876 = 438 `shared_winding` + 438 `face_unnamed`; 572 and 1,144 `tri_off_corners` + `face_unnamed`), while the nine written casts name every written triangle (Ark 13,830 of 13,830), 0 failures.
  - A REFUSED mesh excuses only its own consequences: its draws are set apart from G5e-c, a part it leaves with nothing to score passes vacuously, and any other failure beside it fails the effect (exit 1); an n/a effect is never a PASS row nor `passed` in `g5_props.json`.
  - A camera-only cast (ef429) is checked in Blender by the SCENE's mesh objects (`other_meshes`: none but the props'), not by the payload's empty mesh list, which could not fail.
  - A placement with no track writes `ff9_cast_props` without `children` (glTF: at least one item), its sidecar saying the cast holds no prop.
  - Docs: SUMMONS.md's summary box and FEATURES.md said the props were not in the cast; Ramuh's disc is placed on 4 frames (24 more draws not identified), not "not placed"; PROVENANCE.md now names what a props capture reads; the CHANGELOG's Blender coverage is the nine; props.py's measured numbers are the shipped code's (tick-wide 9,128 / 29,139, Ark 107 links overruled).
- **Proof** (`view_gates.py g5`: the default nine, Blender on, the g5 captures reused, never recaptured): **G5 PASS, exit 0, in 547 s** (after the R5b review's fixes; S8's run: 556 s). R5a's G5a / G5b / GEOM reads pass on all nine; all 17 controls and mutations exercised; G5c-map 0 failures, G5e-p deficit 0 (worst key 0), G5e-x 0 double / outside / creature / pre, and no taller turned face kept, on all nine; every written triangle named by G5c-map (Ark's 876 twin triangles too, now scored by G5c-o: 715,941 -> 730,426 triangles, 99.627 -> 99.619%; every other number and verdict equals S8's run, and the written ef038 / ef227 / Ark casts are byte-identical to S8's). Log `r5b/g5_proof_final_fix0.log` (S8's `r5b/g5_proof_final.log`), JSON `r5b/g5_props.json` (S8's `r5b/g5_props_s8.json`).

  | Gate (bar) | ef211 | ef227 | ef429 | ef186 | ef179 | ef038 | ef251 | ef261 | Ark | thinnest margin |
  |---|---|---|---|---|---|---|---|---|---|---|
  | G5c-p 1 px (227 >= 99, 186 >= 97, all >= 96%) | 99.995 | 99.909 | 100 | 99.838 | 98.580 | 100 | 99.918 | 100 | 99.877 | ef227 +0.91 pp |
  | G5c-p 2 px (>= 97%) | 100 | 99.967 | 100 | 100 | 99.751 | 100 | 99.863 | 100 | 99.932 | ef179 +2.75 pp |
  | divergent (<= 10%) | 0.48 | 0.27 | 0 | 0.87 | 0.42 | 1.24 | 3.84 | 0.85 | 0.76 | ef251 -6.16 pp |
  | fold split (<= 10%) | 0 | 0.01 | 0 | 0.59 | 0.01 | 0.39 | 2.52 | 5.99 | 0.17 | ef261 -4.01 pp |
  | no-cull by the second triangle, on a packet (disclosed) | 0 | 35 / 35 | 15 / 15 | 74 / 74 | 14 / 14 | 191 / 191 | 139 / 139 | 0 | 7,679 / 7,708 | - |
  | G5c-k min (>= 0.30) | 1 | 0.842 | 1 | 1 | 0.814 | 1 | 0.750 | 1 | 0.483 | Ark +0.183 |
  | G5c-o (>= 98%) | 99.947 | 99.940 | 99.506 | 99.868 | 99.864 | 99.670 | 99.696 | 100 | 99.619 | ef429 +1.51 pp |
  | THE MIRROR LAW, o_m (>= 98%) | - | - | - | 74 / 74 | - | - | - | - | 226 / 226 | ef186: 2 misses fail |
  | G5c-v worst (<= 0.3% of the span; all found) | 0.035 | 0.035 | 0 | 0.004 | 0.005 | 0.084 | 0.242 | 0 | 0.190 | ef251 -0.058 pp |
  | G5e-c (>= 99%) | 99.964 | 99.646 | 100 | 100 | 100 | 100 | 99.572 | 100 | 99.959 | ef251 +0.57 pp |
  | flip split (tallest px, <= 2) | 2 (0.36) | 3 (0.24) | 0 | 95 (0.89) | 4 (0.53) | 217 (0.64) | 1,239 (0.95) | 4 (0.81) | 2,146 (1.05) | Ark 0.95 px |
  | R5b seconds (export / all) | 4.5 / 12.0 | 8.3 / 82.0 | 0.1 / 0.5 | 3.1 / 34.6 | 7.7 / 25.2 | 4.2 / 61.6 | 13.2 / 66.1 | 5.3 / 9.3 | 36.9 / 154.0 | |

  | Control (bar; each must fail) | ef211 | ef227 | ef429 | ef186 | ef179 | ef038 | ef251 | ef261 | Ark | nearest the bar |
  |---|---|---|---|---|---|---|---|---|---|---|
  | nudge 4 px (<= 1%) / aliased (n/a over 20%) | 0 / 0.01 | 0 / 0.39 | 0 / 0 | 0.006 / 0.14 | 0.069 / 4.56 | 0.067 / 0.13 | 0.008 / 1.43 | 0 / 0 | 0.006 / 1.40 | ef179 0.069% |
  | stale-6 (<= 3%) | 0 | 0 | 0 | 0 | 0 | 0.226 | 0.019 | 0 | 0.005 | ef038 0.226% |
  | G5c-v stale (<= 3%) | 0 / 429 | 0 / 1,387 | 0 / 52 | 0 / 175 | 0 / 62 | 2 / 197 | 0 / 4,713 | 0 / 106 | 157 / 6,229 | Ark 2.52% |
  | retired link, last drawn (<= 1%) | 0 / 7,825 | 0 / 2,214 | n/a | 0 / 8,695 | 61 / 41,371 | 0 / 30,664 | 0 / 17,455 | 0 / 1,164 | 0 / 31,352 | ef179 0.15% |
  | wrong-GEOM survivors (0) | 0 / 178 | 0 / 1,205 | n/a | 0 / 177 | 0 / 247 | 0 / 430 | 0 / 3,129 | 0 / 59 | 0 / 6,812 | - |
  | ... doubled / clustered / indistinct (disclosed) | 0 / 0 / 40 | 0 / 0 / 265 | n/a | 0 / 0 / 17 | 0 / 0 / 25 | 0 / 0 / 241 | 0 / 0 / 2,439 | 0 / 0 / 70 | 5 / 1 / 2,394 | - |
  | tick-wide doubles (> 0 on 038 / 186 / Ark) | 96 | 95 | 0 | 150 | 0 | 9,128 | 612 | 17 | 29,139 | - |

  The retired links read AS READ hit 0 of 2,210 / 918 / 18,848 faces (ef179 / 038 / 251; none in view elsewhere). The mutations (ef227 / ef186 / ef038) each fail their named part: `reversed_indices` G5c-o 0.060 / 0.132 / 0.330% (<= 5%); `duplicated_node` G5e-p 217 / 258 / 426 (worst key 29 / 62 / 140); `mirror_unwound` o_m 0 / 74 and G5c-k 0.123 on ef186 (n/a on 227 and 038); `weights_late` G5c-p 76.58% on ef038 (n/a on 227 and 186); `second_reversed` drops the fold split to 0 on all three and fails G5c-o (88.83 / 75.88 / 95.03%), G5c-p only on ef186 (87.02%, where a culled quad's back half comes into view: ef227 fails o; ef038 o and e_p; ef186 k, o, o_m and p); `negated_scale`, `position_shifted`, `sibling_mesh`, `triangles_dropped`, `keys_late` and `forced_hidden` fail on all three (`keys_late` G5c-p 8.34 / 57.88 / 54.83%).

  | BLENDER-P (Blender 5.1, Import Cast) | ef211 | ef227 | ef429 | ef186 | ef179 | ef038 | ef251 | ef261 | Ark |
  |---|---|---|---|---|---|---|---|---|---|
  | `ff9_prop_` objects = written nodes | 13 | 37 | 1 | 9 | 19 | 45 | 103 | 7 | 167 |
  | vertices: Blender = the importer's (written) | 722 | 2,272 | 80 | 1,452 (1,448) | 3,487 | 3,182 | 5,037 | 268 | 15,112 |
  | triangles kept as written (0 reversed, invented, dropped) | 1,100 | 3,204 | 144 | 2,514 | 5,106 | 2,956 | 7,544 | 310 | 23,509 |
  | prop keys, CONSTANT on their own slots, 0 off integer | 5,560 | 17,460 | 610 | 2,490 | 2,470 | 6,570 | 59,120 | 1,720 | 77,500 |
  | swept node-keys, hidden / shown, all as written | 5,739 / 514 | 19,119 / 1,638 | 85 / 58 | 2,797 / 344 | 10,025 / 501 | 17,708 / 787 | 55,028 / 5,639 | 3,692 / 151 | 281,427 / 10,155 |
  | MIRRORED det < 0 / FLATTENED det 0 | 0 / 0 | 0 / 93 | 0 / 0 | 2 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 13 / 1 |
  | shape keys (exploded nodes): keys, one-hot | - | - | - | - | - | 10,362 (7), 2,877 / 2,877 | - | - | - |
  | world samples, worst of the posed span (<= 1e-4) | 68, 3.5e-7 | 195, 2.8e-7 | 5, 3.9e-9 | 47, 3.9e-7 | 95, 2.1e-7 | 230, 4.8e-7 | 547, 3.0e-7 | 35, 1.5e-10 | 872, 4.6e-7 |
  | creature worst, of the rest span (G3, <= 0.3%) | 0.034% | 0.054% | none written | 0.063% | 0.049% | 0.026% | 0.056% | 0.065% | 0.070% |
  | camera projection p99 (G2, <= 0.5 px) | 0.105 | 0.122 | 0.114 | 0.140 | 0.122 | 0.122 | 0.122 | 0.122 | 0.139 |
  | Blender (s) | 7.9 | 9.7 | 2.6 | 6.6 | 8.2 | 7.4 | 11.7 | 8.3 | 18.0 |

  ef186's importer count is 4 over the written vertices: a vertex its culled and no-cull primitives share is appended once per primitive. BLENDER-P's CONTROL ran on ef227: `reversed_indices` read back 0 kept, 3,204 of 3,204 reversed, failing the polygons and nothing else (+10.2 s of the run).
- **Disclosures.**
  - THE FOLD is a viewer limitation, both halves. The culled half G5c-p sets aside: ef261 75 folds (up to 3,293 px^2, none drawn), ef251 14 folds and 2,991 collapsed (1,036 drawn), Ark 5 and 818 (438 drawn). The drawn half G5c-o counts: ef261 90 / 1,033, ef251 147 / 38,297, Ark 356 / 74,515. No static winding or sidedness follows a decision the plugin takes on a triangle the viewer culls; double-sided would show every culled fold whole.
  - 'stacked' (same tick, GEOM and matrix) is ef038 1 and Ark 47, not the design's 184 / 116 (export-first's placement; no definition reproduces them).
  - Unidentified draws with packets per effect: the identification table's balance (Ark 1,013, ef179 128, ef261 53; Ramuh's disc 0x890c4 on ef186, 24 of its 41). They and the packets left in `pre` and windows are disclosed in each sidecar.
  - Ark's 5 DOUBLED and 1 CLUSTERED wrong-GEOM swaps (f229-231) are counted apart: a doubled face the cast writes once is indistinct from a wrong GEOM on the written side.
  - Multi-bone props are split, identified, exported and gated in CI, and imported in Blender 5.1 on two synthetic casts only: none draws on the nine. BLENDER-P cannot read one yet -- Blender names a skinned prop's ARMATURE for the node and its mesh object for the MESH, so its objects check would count the node missing; on a camera-only cast the creature check would also count its armature and the importer's bone-shape `Icosphere` (false reds, never a silent pass).
  - The g3 folders for ef179 / 038 / 251 / 381 still hold minor-1 captures: `view_gates g3` there recaptures.
  - Thin margins to watch: ef227's G5c-p pin +0.91 pp, ef251's G5c-v 0.242% of 0.3%, Ark's G5c-k 0.483, ef251's G5e-c 99.572%, Ark's G5c-v stale 2.52% of 3%, ef261's fold split 5.99% of 10%, ef186's o_m (74 of 74: two misses fail it).
  - Timing varies with machine load: this run 547 s with Blender (S8's 556 s) (S6's nine without Blender 849 s, on a shared machine).
- **R5c owes (the look):** bindings through `Draw.ties`; texels from the replayed VRAM (`summons/view/vram.replay`); the blend classes and COLOR_0; per-GEOM cull from packet evidence (~~ef186 0x2b850 has packets for 359 of its 4,661 back-class faces~~ RETRACTED by R5c: 0 of those ties are exact, and 254 of 261 tie front-class packets; no GEOM flips to double-sided, and G5c-b enforces the per-face rule); the add-on's materials; a per-key remedy for THE FOLD (e.g. collapsing a culled quad's second triangle on the keys the plugin culled it); G5d (coverage) and G5f (texels); the owner's check.

**As built (R5c): every identified prop wears the look the game drew it with -- its texture page and palette, uv, stored colour and the blend class Memoria draws, then the per-draw fade and the fold -- gated on the written cast and in Blender; owner-checked at S7 ("they look good").** The step record below this section (the owner decisions, S7's expectations and verdict, S8, S9 and the review's fixes) holds each step's own numbers.
- **What R5c ships.**
  - `summons/view/look.py` (new). The PLAN, `look.plan` -> `LookPlan`: per written face what it wears, per binding its page decoded once, the counts, guards and disclosures 1-15, the fade's runs and the fold plan. The WRITER, `PropLook`, spent through `props.Look`'s seam. It ports Memoria's SFX batching rule (SFXRender / SFXKey / SFXMesh), THE WALK STATE and `PLAY_PARAM` (SFX.cs, stamped `Memoria@6b8bb2d5`) under Memoria's MIT notice (decision 1).
  - `texture.vram_page_rgba` and `texture.memoria_rgba` (THE PAGE IMAGE, THE MEMORIA CODEC).
  - `props.py`: the widened `Look` seam (`begin` / `attributes` / `fold`, `LookRefusal`), THE FIRST-KEY LAW, and the fold's copies and targets. With the default `Look()` the bytes are R5b's.
  - The sidecar's props version 2 (`manifest.PROPS_VERSIONS` (1, 2)): the validated `look` block, `with_polys` / `written` / `off_keys` required, THE GAMMA CAST's `view_transform`, and the look's disclosures in place of R5b's placeholder line.
  - The CLI: the look on by default, `--no-look` (R5b's cast byte for byte), one look line after an export; a look refusal is a `CastError` naming `--no-look`.
  - Add-on 0.9.36: `castplan` (the look plan, THE GAMMA CAST, `material_recipe`, `fade_keys` / `fade_targets`), `summon_ops` rebuilding each look material by ADDING nodes, THE DEPTH LAW, the fade's keys with THE DEPSGRAPH TAG, and the vendored validator.
  - `LICENSES/Memoria.txt` in pyproject's `license-files`; PROVENANCE.md's `PLAY_PARAM` row, both Memoria ports named, and where the props' page images go (the user's machine only); the tripwire holding every self-declared Memoria port to the notice.
  - The gates: `gate_look.py` (THE INSTRUMENT, the native populations, G5g-bind / uv / class / colour / colour-p / fade / grey / dev, G5f, G5f-anim, G5c-b, G5d-a / b / c, G5h, THE GATE'S OWN CAST, LOOK_CONTROL, `CI_ONLY`, the run-level controls); `gate_props.py`'s THE EVIDENCE READING, `MeshMap.corner_vertex` and THE FOLD READING; BLENDER-P's look parts (`blender_look.py`), THE v1 CHECK and BLENDER-R (`blender_render.py`, `blender_render_run.py`); `view_gates.py g5` and `g5look`.
- **The laws, as designed:** THE EXACT-TIE LAW, THE MODAL LAW, THE DRAWN-CLASS LAW with THE WALK STATE, THE SUB LAW, THE GREY LAW, THE PAGE IMAGE, THE MEMORIA CODEC, THE REFERENCE-FRAME LAW, THE STORED COLOUR with THE ARITY RULE, THE SCALE, THE CUTOUT, THE GAMMA CAST (decision 2), THE KNEE and THE MIP (both disclosed), THE FIRST-KEY LAW and THE EVIDENCE READING. Their measured basis:
  - The kit's drawn class equals FrameBuilder's on every claimed prop packet of the nine (Ark 686,685 textured and 35,643 untextured). The packet's own class disagrees on 1,005 / 6,204 / 6,671 packets (ef227 / ef038 / Ark), the gap-word reading on 4,135 of ef227's 8,641 untextured ones. `PLAY_PARAM` equals raster's settings on ids 0..510 (511 differs by SFX.Play's Fire__Multi clamp, transcribed).
  - No face is SUB-modal on the nine: THE SUB LAW's branch runs in CI and BLENDER-R only. The off-modal SUB face-draws are drawn additive and disclosed (ef227 536 on 160 faces, Ark 25,804 on 832).
  - Every 15bpp face is GENERATED (it samples the render target): 64 / 72 / 143 / 64 faces, 4,522 / 4,176 / 9,295 / 2,956 face-draws on ef227 / ef429 / ef251 / Ark. BLUR, depth 3 and READS_VRAM: 0.
  - Every reference decode equals raster's at its row (68 images), and the replayed VRAM's sha equals the run's on every row.
  - THE FIRST-KEY LAW's vertex growth per cast 366 -> 670 / 1,126 -> 1,329 / 80 -> 80 / 1,448 -> 2,178 / 2,851 -> 4,156 / 2,902 -> 3,960 / 2,286 -> 3,286 / 268 -> 498 / 8,310 -> 13,008 (S3, before the fold's copies).
  - THE EVIDENCE READING reads every mesh of the nine as R5b's count did (ef038's 7 exploded, none refused).
- **The laws the real bytes added or moved** (each a measured deviation from the design, kept with its basis):
  - **THE GATE-EXACT FALLBACK and THE ALIAS RULE** (S1, both sides). A face with no exact tie whose integer corners nonetheless equal a packet of its draw's row takes its look from that packet, unless it is an ALIAS: a single-sided face whose screen winding is back, which the plugin culls, so the packet at its corners is another face's. The gate's native populations count these faces (S1: ef227 138, ef186 448, ef179 335, ef038 52, ef251 242, ef261 23, Ark 994); G5g-grey (a) fails a writer that leaves one the game drew exactly unbound. The writer binds Ark's 23 (`faces.fallback`). **THE OWN-WINDOW RULE** (review): one packet per face-draw, its own draw window's first. Ark 0x119b4c face 165 now wears its own textured OPA packet (page 0x98, CLUT 0x3f80), not 0x132d50's untextured ADD127 one; `face_draws.fallback` 33 -> 29.
  - **THE COLLAPSED-DRAW RULE** (S4). A face-draw that draws no pixel (the GTE clamp folds it onto one point) vouches for a face's modal only when the face has no live face-draw. It moves one face on the nine, Ark 0x113c30 face 19, off the 15bpp page it was drawn on collapsed, so Ark writes the gate's 64 15bpp faces. Collapsed exact face-draws: 984 / 375 / 0 / 300 / 828 / 264 / 1,729 / 0 / 23,829.
  - **THE SIGHTINGS** (S5). A binding's span, face-draws and frozen count are taken over every face-draw where the game drew its page at a wearing face's corners (the whole row, as the gate reads it), not over the exact ties alone: Ark's 0097_3d80 / 0097_3d40 start at frame 226, not 228 / 230. **THE FLAG RULE**'s count (no-cull faces the viewer shows back where the game drew nothing): ef179 234, ef251 11, Ark 63.
  - **THE BLIND INTERVAL** (gate, S5; its native ceiling at the review). The gate is blind to some face-draws the writer sees, so G5f-anim holds the sidecar's frozen count between the gate's own and the gate's plus its blind face-draws (1% slack), and the sidecar's face-draws under THE NATIVE CEILING (shown node-keys whose row draws the page, times their wearing faces). Its controls: frozen zeroed, every face-draw frozen, face-draws doubled.
  - **THE DRAWN-END RULE** (gate, S5's review). A declared span end past the gate's own must fall on a row that draws the page: the binding-blind writer's ef211 0019_3d08 [47, 152] fails.
  - **THE DEPTH LAW and THE DITHER** (S6's review). Textured OPA renders DITHERED. S6 first built it BLENDED (EEVEE's DITHERED renders a cut-out edge's fractional alpha as noise); on the real casts BLENDED sorted whole props by origin and hid them behind an opaque backdrop (Ark f291 60,776 / f1164 185,539 / f1455 94,228 px, ef251 f99 32,027), all gone under DITHERED. Its price is THE DITHER (disclosure 9, on every cast with textured opaque faces), measured on BLENDER-R's ramp / cutout cells (EEVEE 5.1.1, filter 0):

    | EEVEE samples | worst (ramp / cutout) | p99 | worst channel mean | render s |
    |---|---|---|---|---|
    | 16 | 0.089 / 0.069 | 0.059 / 0.049 | 0.0002 / 0.0001 | 2.2 |
    | **64** (Blender's default; gated) | **0.0269 / 0.0231** | **0.0162 / 0.0140** | **0.0004 / 0.0004** | 2.2 |
    | 256 | 0.025 / 0.024 | 0.021 / 0.022 | 0.0023 / 0.0046 | 2.9 |
    | 1024 | 0.072 / 0.075 | 0.071 / 0.073 | 0.021 / 0.033 | 6.1 |

    The dither does not settle with samples. BLENDER-R holds the 64-sample render's dithered pixels to `DITHER_BAR` 0.04 and their mean to `DITHER_BIAS_BAR` 2e-3; every other pixel stays within 2e-3 at every count.
  - **THE EQUATION RENDER** (BLENDER-R). The same scene with textured OPA switched to BLENDED holds the dithered pixels to 2e-3 too (the add-on's graph IS Memoria's alpha-over) on every cell but THE OCCLUSION CELLS, which it must fail. Its truth needs **THE FILTER PRECISION** (the GPU's 1/256 sub-texel weights): exact float weights put 597 ramp pixels over, worst 0.0028.
  - **THE OCCLUSION CELLS** (BLENDER-R). A third prop whose origin and bounds sort behind the cells' prop while its two faces lie in front of them: the occluder (textured OPA), which only a depth buffer shows in front, and the glow (untextured ADD127), which only an opaque pass drawn before every blend leaves lit. Controls: textured OPA BLENDED (the occluder 0.69 off), and BLENDED with the transparent depth prepass (exact and occluding, but it paints the glow over, 0.23 off, as it erased Ark f1455's explosion).
  - **THE FADE LAW, as built** (S8). Keys 315 / 1,205 / 55 / 117 / 57 / 168 / 678 / 7 / 3,111. The six-keys-earlier control is judged across the run: ef251's sparse fade fell 9.52 pp under its pin, not the design's 10 pp (>= 10 pp on ef227 / 186 / 038 / 211 / Ark).
  - **THE FOLD WEIGHT LAW, as built** (S9). Fold targets 0 / 7 / 0 / 33 / 8 / 18 / 470 / 19 / 330, equal to [F]'s, at most 70 on one mesh, nothing refused. A multi-bone quad whose c1 and c3 sit on two bones is refused as well (CI only). On the gate side: THE ALIAS COUNT for G5h's drawn test (contested quad-keys set apart: ef186 44, ef038 878, ef251 4,117, Ark 867); quad-keys off the PSX plane or on the GTE clamp set apart; the look's instrument leaves out a fold quad shown by its second triangle alone (THE ALIAS RULE); G5c-o reads a fold triangle's winding at rest; the `weights_late` mutation shifts snapshot weights only.
  - **THE DEPSGRAPH TAG** (review). The add-on `update_tag()`s every object holding `ff9_fade` after its last write. Untagged, the view layer's evaluated copies never received the property, and Material Preview / Rendered drew every look prop black or invisible (ef227 37 of 37 objects missing it -> 0). BLENDER-P's fade part reads the evaluated copies, calibrated each session by a probe object.
  - **A quad's second triangle is held to its first** (review, gate): the same material (or its `|fold` twin) and the first's c1 / c2 TEXCOORD_0 / COLOR_0, else the face is `split`; G5c-map compares every attribute of one vertex buffer.
- **R5c retracts** R5b's note above that ef186 0x2b850 "has packets for 359 of its 4,661 back-class faces": 0 of those ties are exact, and 254 of the 261 tie front-class packets. No GEOM flips to double-sided, and G5c-b now enforces the per-face rule.
- **Proof, the final run** (`view_gates.py g5`: the default nine, Blender 5.1 on, the g5 captures reused, never recaptured, at 723b0f47): **G5 PASS, exit 0, in 990 s**. Every look number, verdict, written glb and sidecar equals the review's run (1,009 s) on the nine. Log `build/S10/g5/g5.log`, JSON `g5_look.json` / `g5_props.json` / `blender_look.json`, the table `summary.log` (`build/` is the R5c scratchpad's).

  | Gate (bar) | ef211 | ef227 | ef429 | ef186 | ef179 | ef038 | ef251 | ef261 | Ark | thinnest margin |
  |---|---|---|---|---|---|---|---|---|---|---|
  | G5c-p 1 px / 2 px (R5b's bars) | 99.995 / 100 | 99.909 / 99.967 | 100 / 100 | 99.813 / 100 | 98.580 / 99.751 | 100 / 100 | 99.892 / 99.864 | 100 / 100 | 99.877 / 99.932 | ef227 +0.91 pp |
  | instrument: exact share of the G5c-p candidates (pin: G1 - 1 pp) | 99.975 | 98.283 | 100 | 99.381 | 93.785 | 99.925 | 97.787 | 100 | 99.403 | +1.0 pp each, by construction |
  | G5g-bind (>= 99.5%) | 99.836 | 100 | n/a | 100 | 100 | 100 | 100 | 100 | 99.957 | ef211 +0.34 pp |
  | G5g-uv (>= 99.5%) | 99.836 | 100 | n/a | 100 | 99.968 | 100 | 99.971 | 100 | 99.988 | ef211 +0.34 pp |
  | G5g-class (>= 96%) | 100 | 98.908 | n/a | 100 | 100 | 99.845 | 100 | 100 | 96.808 | Ark +0.81 pp |
  | G5g-colour (100%) | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | - |
  | G5g-colour-p (its pin: share - 3 pp at S1) | 71.587 (68.59) | 97.133 (94.13) | n/a | 85.800 (82.80) | 95.012 (92.01) | 98.498 (95.50) | 94.464 (91.46) | 100 (97.00) | 83.396 (80.40) | +3.0 pp each, by construction |
  | G5g-fade (the colour-p pin) | 71.422 | 97.158 | n/a | 85.784 | 94.855 | 98.540 | 94.286 | 100 | 82.019 | Ark +1.62 pp |
  | G5g-grey / G5g-dev | n/a / pass | pass / pass | pass / pass | pass / pass | pass / pass | pass / pass | pass / pass | pass / pass | pass / pass | - |
  | G5f: images judged (n/a) / G5f-anim | 5 / pass | 7 / pass | n/a / n/a | 7 (1) / pass | 10 / pass | 3 / pass | 7 / pass | 2 / pass | 26 / pass | - |
  | G5c-b (<= 0.1%) | 0 | n/a | n/a | 0 | 0 | 0.051 | 0 | 0 | 0 | ef038 0.049 pp |
  | G5d-a / b / c | pass | pass | pass | pass | pass | pass | pass | pass | pass | - |
  | G5h (100%): quad-keys scored (contested, set apart) | n/a | 218 (0) | n/a | 735 (44) | 87 (0) | 314 (878) | 21,362 (4,117) | 262 (0) | 18,209 (867) | - |
  | BLENDER-P look parts held (of 8; the rest n/a) | 7 | 8 | 6 | 8 | 8 | 8 | 8 | 8 | 8 | - |
  | export s in the run / its --no-look re-export s | 7.8 / 4.5 | 11.5 / 7.1 | 0.2 / 0.1 | 6.2 / 3.1 | 17.3 / 6.5 | 7.7 / 3.7 | 21.1 / 11.4 | 6.4 / 5.0 | 69.7 / 33.4 | |
  | Import Cast s (0.9.36): the look cast / R5b's grey cast | 0.50 / 0.49 | 0.63 / 0.59 | 0.16 / 0.16 | 0.52 / 0.42 | 0.54 / 0.50 | 0.49 / 0.45 | 0.91 / 0.66 | 0.60 / 0.58 | 1.27 / 0.85 | |
  | glb MB, look (R5b's) | 2.13 (1.99) | 2.91 (2.60) | 0.02 (0.01) | 1.92 (1.54) | 2.50 (2.12) | 2.75 (2.38) | 4.21 (3.01) | 2.65 (2.53) | 7.71 (4.63) | |

  | The look written (the final run's casts) | ef211 | ef227 | ef429 | ef186 | ef179 | ef038 | ef251 | ef261 | Ark |
  |---|---|---|---|---|---|---|---|---|---|
  | page images / look materials (textured; fold twins) | 5 / 5 (5; 0) | 7 / 14 (8; 2) | 0 / 1 (0; 0) | 8 / 18 (12; 4) | 10 / 13 (12; 1) | 3 / 6 (5; 1) | 7 / 13 (10; 4) | 2 / 5 (3; 2) | 26 / 51 (41; 12) |
  | faces vram / none / unbound (inexact-only) / 15bpp | 586 / 0 / 0 / 0 | 552 / 272 / 0 / 64 | 0 / 0 / 0 / 72 | 1,083 / 137 / 232 / 0 | 3,254 / 0 / 38 / 0 | 1,757 / 0 / 605 / 0 | 2,128 / 0 / 164 (6) / 143 | 143 / 0 / 22 / 0 | 7,306 / 702 / 1,094 (158) / 64 |
  | textured face-draws shown frozen (55.3% overall) | 94.9% | 18.7% | - | 71.0% | 43.6% | 78.3% | 9.7% | 0% | 66.4% |
  | fade keys / nodes | 315 / 13 | 1,205 / 37 | 55 / 1 | 117 / 9 | 57 / 19 | 168 / 45 | 678 / 103 | 7 / 7 | 3,111 / 167 |
  | fold quads / targets / weighted tracks | 0 | 7 / 7 / 2 | 0 | 32 / 33 / 3 | 8 / 8 / 1 | 18 / 18 / 6 | 470 / 470 / 70 | 19 / 19 / 7 | 330 / 330 / 40 |
  | view transform / disclosures | Raw / 15 | Raw / 20 | Standard / 3 | Raw / 18 | Raw / 18 | Raw / 17 | Raw / 17 | Raw / 13 | Raw / 25 |

  - **Every control is exercised.** Each of the 37 other look controls fails on at least one effect; the three `CI_ONLY` controls (`G5g-class.sub_swapped`, `vscale_raw_as_mod`, `alpha_cut_005_as_0295`) are each named in `test_gate_look.CI_CASES` and run there. The run-level controls: the pool shift fails on six effects (holds on ef186 and ef179), the packet's own class on ef038 (holds on ef227 and Ark), the six-keys-earlier fade on five (holds on ef251). LOOK_CONTROL (ef186's `--no-look` cast) fails every named look part and passes G5c-b and G5d-a. BLENDER-P's five look controls (`clut_image`, `blend_swap`, `colour_strip`, `fade_late`, `fold_late`) each fail their part; THE v1 CHECK holds on ef227 and its forced-Non-Color control fails; BLENDER-R passes (worst cell 0.00058 against 2e-3) and its 11 controls fail. R5b's 17 controls and mutations are exercised as before.
  - **`--no-look` re-exports equal R5b's stored 18 files byte for byte** (glb and sidecar, nine effects), still props version 1 with no look.
  - R5b's G5c / G5e numbers move only where S9 named it: G5c-p's new fold candidates (1 px ef186 99.838 -> 99.813%, ef251 99.918 -> 99.892%; without them equal), div / flip / wound_off / k_n and the R5b controls' populations with them (every control still fails), the fold split and THE FOLD's drawn half.
- **Margins, the thin ones named.**
  - G5g-class on Ark: 96.808% against the 96% bar (+0.81 pp); the design measured 96.870%.
  - G5g-fade against its pin: Ark 82.02% / 80.40% (+1.62 pp), ef211 +2.83 pp, ef179 +2.85 pp. The kit takes k over every exact tie, the gate over its own instrument: on Ark the share is 1.38 pp under the gate's own anchor.
  - G5g-bind and G5g-uv on ef211: 99.836% against 99.5% (+0.34 pp).
  - The instrument sits 1 pp over its pin everywhere by construction (G1 - 1 pp); ef179's is the lowest share, 93.79% (the gate blind to 6.2% of its candidates).
  - The six-keys-earlier fade control on ef251: 9.52 pp under the pin, HOLDS (run-level).
  - G5c-b on ef038: 0.051% against 0.1%.
  - THE DITHER at 64 samples: worst 0.0269 of 0.04, mean 0.0004 of 0.002.
  - The fold pins (the fold split's set-aside quads 0 / 0 / 0 / 4 / 2 / 2 / 50 / 0 / 72, the drawn half's culled quads 0 but Ark 2) are regression pins at S9's exact counts: any move fails the run.
  - R5b's margins carry unchanged: ef227's G5c-p pin +0.91 pp, ef251's G5c-v 0.242% of 0.3%, Ark's G5c-k 0.483, ef251's G5e-c 99.572%, Ark's G5c-v stale 2.52% of 3%, ef186's o_m 74 of 74.
- **The price list** (the design's), as built:
  - **ADOPTED and built:** exact ties; the modal per face; the drawn class (the owner's word, decision 1); whole-page RGBA; the stored COLOR_0; the fade's runs (S8); R1, the fold (S9); 15bpp grey on every route, named via render_target (the READS_VRAM decode dropped); THE SUB LAW without keyed runs (CI-only on the nine); Raw (decision 2); props v2; `--no-look`.
  - **REJECTED, and still so:** part-mate and so-as-writer (nothing native can falsify them); the coincident re-pair (moves 0-3 face-draws); a binding-aware tie order (flips 0 modals); look states and UV states; THE MODAL DECODE (2.6% more face-draws right); crops and atlas; the per-face fade; a KHR_animation_pointer fade; the whole-quad fold; the sliver collapse; per-GEOM double-sided (0 exact); the face-mean LOOK gate; the gate's native head recount; Closest interpolation to dodge THE MIP.
  - **DEFERRED:** indexed PNG; per-key texel versions; the compositor's SUB; KHR_materials_unlit; an exact float `_FF9_COLOR`; S11, the static-so placement audit (decision 4, the owner's call).
- **What the later rungs now owe** (the design's "Left to R8"):
  - **R6:** 15bpp GENERATED faces (the render target, not VRAM), the stale-decode law, the 8-bit per-mesh clamp and blend-family draw order; the READS_VRAM / MIXED 15bpp decode (0 such face-draws on the nine). `LICENSES/Memoria.txt` already ships: R6 reuses it.
  - **R7:** the exact SUB (the compositor's two layers, Ark's 312 sub-last face-draws); the unidentified windows' textured packets (disclosure 12: 528 / 1,610 / 0 / 2,082 / 4,917 / 258 / 685 / 5,511 / 280); a NATIVE recount of `with_polys` (G5d-b is a carry pin).
  - **R8:** animated texels (frozen on 94.9 / 18.7 / - / 71.0 / 43.6 / 78.3 / 9.7 / 0 / 66.4% of the face-draws); look states (per-draw binding / class switching, UV animation, flash states) and with them the off-modal SUB face-draws hidden on their own keys (ef227 536, Ark 25,804); per-draw colour beyond one k.
  - **Later, if the owner asks:** THE KNEE's per-vertex saturation (Ark 48,052 / ef251 24,196 face-draws over 16/255); THE MIP's mip-less sampling (1.4-14.3% of textured prop pixels); smaller glbs (sparse fold accessors, indexed PNG).
- **Open.**
  - The owner has not seen the fade or the fold: the `r5c-owner` casts predate S8, S9 and THE DEPSGRAPH TAG. The next look needs re-exported casts and the rebuilt 0.9.36 zip.
  - Contested quad-keys are set apart, not scored (ef186 44, ef038 878, ef251 4,117, Ark 867): there the writer follows Draw.ties (THE TIE ORDER), which the gate cannot check by geometry. G5h's native B half over-counts (no claim reading); it only decides G5h's n/a.
  - R1's leftover is disclosed, not fixed: shown / nothing ef227 0 / 27, ef186 17 / 58, ef038 15 / 20, ef251 808 / 582, Ark 71 / 192.
  - The glb grows with the fold (ef251 +25%, Ark +24%): one dense target accessor per fold quad.
  - Multi-bone props, their fade and their fold, are CI-only (and BLENDER-R's synthetic two-bone prop): none draws on the nine.
  - THE SUB LAW's SUB-modal branch, the raw vertex scale, the 0.05 cut (`col_threshold`) and the 15bpp BLUR / VRAM / MIXED routes have empty native populations on the nine: CI and BLENDER-R are their only exercise.

**The R5c step record** (each step's notes as it landed; where they differ, "As built (R5c)" above is the shipped state):
- **R5c owner decisions** (asked at the design's S1, with two synthetic Blender renders of five additive blends):
  - 1, the Memoria port (the drawn-class batching rule, the E1 walk state, the PLAY_PARAM table): the owner chose "Port with MIT notice". `look.py` names its sources and carries Memoria's MIT notice ((c) 2017 Albeoris); `LICENSES/Memoria.txt` ships, listed in pyproject's `license-files`; PROVENANCE.md gets a row for `look.PLAY_PARAM`, stamped `Memoria@6b8bb2d5`.
  - 2, the view: the owner chose "Raw + Non-Color". A look cast with at least one look material imports under Raw with its images Non-Color (THE GAMMA CAST); every other cast imports as under 0.9.35. The owner's textured check (S7) confirms it on real casts.
  - 3 (shipping without the fade or the fold) is asked only if either is cut. 4 (the optional static-so audit, S11) is not run unless the owner asks.
- **R5c S7, the owner's textured check: expectations written BEFORE the owner looks.** S1-S6 are built, each adversarially reviewed; `view_gates.py g5` with Blender passes on the nine (exit 0). The casts are `C:\gd\SCRATCH\summon-transplant\viewing-probe\r5c-owner\ef###\` with add-on 0.9.36 beside them, exported from the g5 captures. The fade (S8) and the fold (S9) are NOT in them yet.
  - **All three:**
    - Import Cast switches the view to Raw and marks the images Non-Color (decision 2). Does the creature still read as it did under Standard?
    - Additive props only ever brighten what is behind them.
    - Textured opaque props render DITHERED (THE DEPTH LAW: blended sorting hid whole props), so their cut-out edges are grainy: noise up to ~0.03 at F12's 64 samples, grainier in the viewport's 16.
    - Without the fade, colours are the stored colour: the game's per-draw fade (Bahamut 1,379 of 1,638 node-keys) is absent.
    - THE KNEE and THE MIP are viewer differences that no add-on setting can remove.
  - **Bahamut (ef227):**
    - 7 page images; bindings 100%.
    - 18.7% of textured face-draws drew other texels than the page's frame, shown frozen.
    - GEOM 0xbe030's 64 faces are grey: 15bpp, they sample the render target (R6).
    - No face is hidden for SUB. Its 536 SUB face-draws sit on 160 untextured faces that mostly draw additive, so on those keys the viewer ADDS light where the game subtracts from the battle scene.
    - THE KNEE on 1,720 of 16,172 textured gouraud face-draws.
    - 260 textured opaque faces dither.
  - **Phoenix (ef211):**
    - 5 page images; its fire pages animate, so 94.9% of textured face-draws show another tick's fire: static fire (R8).
    - Row 151 wears its twin's texture (a misfit draw).
    - THE MIP: 9.53% of its textured prop pixels are minified in the game, softer in Blender.
  - **Ramuh (ef186):**
    - 8 page images; 71.0% frozen.
    - The disc 0x890c4 is mostly unidentified (R5b), so it is absent; 232 never-drawn faces stay grey ("unbound").
    - 676 textured opaque faces dither.
    - Frame 233's staff shaft against the glow sphere is the depth case worth the eye.
  - **The owner's verdict** on the three casts in Blender with add-on 0.9.36: "they look good". This is the look's oracle for S1-S6, and it keeps decision 2 (Raw + Non-Color) on real casts. The owner reported no item-by-item answer: the creature under Raw and Ramuh's frame-233 depth case were passed as part of the whole, not singled out.
- **R5c S8, the fade (THE FADE LAW): BUILT.** `look.plan(..., fade=True)`, the export's default: per shown draw k = the median of packet / stored over its exact ties' channels whose stored value is >= 16 (both sides at the face's corners), permille = round(1000 k) clamped 0..4000, a draw with no qualifying channel holding its node's previous k (1000 at its first); change-only `[frame, permille]` runs per node in `props.look.fade`, keyed by the node's stamped name (the validator: a prop node of the cast, change-only). Add-on 0.9.36 (rebuilt) keys them CONSTANT on each node's rendering mesh object and multiplies `ff9_fade` into the vertex factor.
  - Keys on the nine 315 / 1,205 / 55 / 117 / 57 / 168 / 678 / 7 / 3,111 ([C] 295 / 1,205 / 55 / 116 / 51 / 168 / 665 / 7 / 3,082). The kit's own fit (disclosure 7: look face-draws within one byte on every channel at their draw's written k) 50.9 / 94.2 / - / 86.5 / 96.9 / 96.8 / 91.2 / 100 / 72.6%.
  - G5g-fade (the written colour times the sidecar's k, as Blender evaluates the CONSTANT keys) 71.42 / 97.16 / n/a / 85.78 / 94.86 / 98.54 / 94.29 / 100 / 82.02% against the G5g-colour-p pins 68.59 / 94.13 / - / 82.80 / 92.01 / 95.50 / 91.46 / 97.00 / 80.40. k = 1 fails on ef211 / 227 / 186 / 038 / 251 / Ark and is n/a natively on ef179 (8.3% of face-draws moved) and ef261 (0%), as designed.
  - **Deviation, measured:** the six-keys-earlier control falls 9.52 pp under ef251's pin (81.94% against 91.46%; 12.34 pp under its own share; a sparse fade, 625 of 5,639 node-keys, 19.4% of face-draws moved), not the design's 10 pp. Its 10 pp margin is now judged across the run, as the pool shift's is (>= 10 pp on ef227 / 186 / 038 / 211 / Ark); on every effect it is scored it must still fall under the pin (between the two it HOLDS, reported).
  - BLENDER-P's fade part exact on the nine (every look mesh object holds `ff9_fade`; each run's rendering objects keyed CONSTANT, evaluating to the runs; no stray curve), its per-run control (the sidecar's runs one key late) failing it. BLENDER-R's two-bone prop, drawn on the key before too with runs 1000 -> 500: k 0.5 within 0.0004 on the fade key, k 1 within 0.0004 on the key before; the fade keyed on its ARMATURE fails (61,212 px over, worst 0.42).
  - Every S6 number otherwise unchanged; the look glbs byte-identical to S6's, `--no-look` to R5b's 18 files. The casts in `r5c-owner` predate the fade.
- **R5c S9, the fold (THE FOLD WEIGHT LAW): BUILT.** `look.plan(..., fold=True)`, the export's default. Through the kit's integer GTE, a culled quad in view with an A event (untied; its second triangle front by >= 2, its first back or edge-on) or a B event (tied; its second triangle back by >= 2) on any shown key of a track of its family mesh (family, mirrored) is a fold quad. `props._family_mesh` writes its second triangle on its material's double-sided `|fold` twin, on a copy c3' of c3 with c3's attributes, and one POSITION target `fold_q<face>` (on every primitive) moves c3' onto c1. Each track keys the weight STEP: 1 where the draw does not tie the quad, 0 where it does; hidden keys hold. No fold is planned in an exploded family, in one whose mesh carries snapshot targets, or for a quad whose c1 and c3 sit on two bones: those are refused, counted in `props.look.fold` and disclosed (disclosure 11). `_family_mesh` names any fold handed to one directly.
  - Fold targets on the nine 0 / 7 / 0 / 33 / 8 / 18 / 470 / 19 / 330, equal to [F]'s. At most 70 on one mesh (Ark), 25 on ef251. Nothing refused. ef186 folds 32 faces with 33 targets: one face folds on both its plain and its mirrored mesh. R1's leftover (quad-draws tied while the kit's first triangle is back or edge-on) is disclosed: ef227 27, ef186 75, ef038 35, ef251 1,390 (724 edge-on), Ark 263 (186 edge-on).
  - The cost: glb ef251 3.36 -> 4.21 MB, Ark 6.22 -> 7.71 MB (one dense target accessor per fold quad). Export time is unchanged within noise (Ark 109 s). Blender's Import Cast takes ef251 0.86 -> 1.1 s and Ark 1.31 -> 1.54 s. Blender gives each weighted node its own mesh copy (ef251 38 -> 80 meshes, Ark 72 -> 87). Fold shape keys: 897 on ef251, 680 on Ark, all CONSTANT. The add-on is unchanged: the glTF importer already keys STEP morph weights CONSTANT.
  - **gate_props' fold reading.** A mesh whose every target moves one copy from a culled quad's c3 onto its c1, used only by that face's second triangle, is read as folds. G5c-map stays at 0 failures on the nine; its new failure kinds `fold_unmatched`, `fold_single_sided` and `fold_repeated` are all 0. The fold split now sets aside 0 / 4 / 2 / 2 / 50 / 0 / 72 non-fold quads (from 5 / 96 / 3 / 99 / 3,005 / 75 / 823; ef227 / 186 / 179 / 038 / 251 / 261 / Ark). THE FOLD's drawn half (o_folded) falls from 13 / 4 / 10 / 147 / 90 / 391 to 0 / 0 / 0 / 0 / 0 / 2 (ef186 / 179 / 038 / 251 / 261 / Ark); Ark's 2 are non-fold quads.
  - **New G5c-p candidates.** G5c-p now scores the fold quads a viewer shows by their second triangle alone (R1's leftover): ef186 61 (57 hit at 1 px), ef038 66 (66), ef251 1,103 (1,073; all at 2 px), Ark 329 (329). ef186's 1 px rate moves 99.838 -> 99.813% and ef251's 99.918 -> 99.892%. Without them both equal S8's exactly (`p1_before_fold`). div, flip, wound_off and k_n (node-keys with >= 8 candidates) move with the new candidates and stay within their bars. The R5b controls read the larger populations and every one still fails. Every other G5c / G5e number equals S8's.
  - **G5h 100%** on ef227 / 186 / 179 / 038 / 251 / 261 / Ark: 218 / 735 / 87 / 314 / 21,362 / 262 / 18,209 scored quad-keys. It is n/a on ef211 and ef429 (nothing to fold). Each control fails: weights one key late on all seven, inverted on all seven, the fold triangle single-sided on ef261 (65.6%) and Ark.
  - **Deviation, measured: the design's bare drawn test** (any packet within 1 px) read ef038 at 53.4% (319 of 684 quad-keys off), ef251 at 99.988% and Ark at 99.80%. Three things defeat it:
    - Shiva's culled crystal (GEOM 0x79af8) sits exactly on its no-cull twin of another GEOM (0x79178), which the plugin draws whatever its winding.
    - A draw stacked at the same matrix shares one packet (ef038 row 246).
    - Two faces of one GEOM fall within a pixel of one packet, where the kit's and the gate's projections differ by a pixel (ef251).

    THE ALIAS COUNT replaces it. A quad is DRAWN where its spot holds more packets than the other written faces within 1 px of them. Where the spot holds no more, the quad-key is CONTESTED and set apart: ef038 878, ef251 4,117, Ark 867, ef186 44. Quad-keys off the PSX plane or with a corner on the GTE clamp are also set apart; this covers Ark's 14 huge off-screen faces the kit tied.
  - **Deviation, measured: the instrument.** The look's instrument leaves out a fold quad shown by its second triangle alone (THE ALIAS RULE: its first triangle single-sided and back). With those quads in, ef038's G5f failed: image 009a_3d40's modal flipped to its twin's CLUT 3dc0. Look parts also moved on ef186 / 038 / 251 / Ark. With them out, every look part and control equals S8's on the nine.
  - **Deviation, measured: G5c-o.** G5c-o reads a fold triangle's winding at rest. Scored collapsed instead, it disagreed with the twins' packets: ef038 -129, ef251 -61, Ark -236. At rest it equals S8's.
  - **The `weights_late` mutation** now shifts snapshot weights only; G5h's own control covers fold weights.
  - **BLENDER-P's fold part** is exact on the seven (7 / 33 / 8 / 108 / 897 / 19 / 680 fold shape keys keyed CONSTANT at the written keys). Its per-run control (fold weights one key late, on ef227) fails it. The props weights sweep reads fold weights value for value.
  - `view_gates.py g5` with Blender: **G5 PASS, exit 0, 1,325 s**. `--no-look` stays byte-identical to R5b's 18 files. The ef211 and ef429 look glbs are byte-identical to S8's.
  - The owner has not looked at the fold. The casts in `r5c-owner` predate it.
- **R5c review fixes: the final review's 10 confirmed findings, all fixed.** Each has a CI test that fails on the code before the fix. Scripts and logs are in `build/review/`.
  - **Blocker, THE DEPSGRAPH TAG (add-on 0.9.36, rebuilt).** `apply_look` set `ff9_fade` by item access, and `keyframe_insert` on an object the glTF import had already animated added no relation. So the view layer's evaluated copies, which the viewport draws, never got the property, and every look material read 0. In Material Preview and Rendered the opaque props drew black and the additive ones vanished; an F12 render builds a fresh depsgraph, so it was right. The add-on now calls `update_tag()` on every object holding the property after its last write.
    - Measured on S9's casts, headless: evaluated copies missing the property, ef227 37/37 and ef429 1/1 before, 0/37 and 0/1 after.
    - The refuter's interactive viewport probe (no `-b`; `render.opengl` through the cast camera, Material Preview) on ef227, as imported: sum_rgb 11,938.9 / 22,486.4 at f120 / f300 before, 33,590.2 / 43,604.4 after. Those equal the after-tag draw, and the textured rock backdrop shows instead of black.
    - BLENDER-P's fade part now reads the view layer's evaluated copies: every object holding `ff9_fade` must hold it there, and each run target's copy must carry its runs' value at up to 16 sampled run frames. The instrument calibrates itself in each session: a probe object given the property by item access must be missing it until `update_tag()`, and present after.
  - **THE OWN-WINDOW RULE (look.py).** THE GATE-EXACT FALLBACK took every packet in the whole row at a face's corners, so another GEOM's coincident packet could win on its arena offset, and a draw was counted once per packet. It now takes ONE packet per face-draw: its own draw window's first where the window holds one, else the row's first. Ark (0x119b4c face 165, a textured FT3) now wears its own packet 0xa9a0 (page 0x98, CLUT 0x3f80, OPA) instead of 0x132d50's untextured ADD127 G3 packet. Ark's `face_draws.fallback` 33 -> 29, `off_modal_fallback` 4 / 0 / 4 -> 0 / 0 / 0; `faces.fallback` stays 23, and no other effect has a fallback face.
  - **Disclosure 11's leftover clause** said every leftover quad-draw showed its second triangle alone. It now says how many do: a fold quad's two-sided twin with area, or another quad's single-sided triangle front. The rest show nothing. Shown / nothing: ef227 0 / 27, ef186 17 / 58, ef038 15 / 20, ef251 808 / 582, Ark 71 / 192; these are the refuter's numbers. The plan counts them (`counts["fold"]["leftover_shown"]` / `["leftover_nothing"]`); the sidecar schema is unchanged.
  - **The Memoria cites** now match revision 6b8bb2d5. The SFXRender.cs cites had followed the local working tree, which carries the s48 probe: one extra line before Add, seven from Add on. All 46 SFXRender.cs lines were re-checked by content. The SFX.Play bit reads are at SFX.cs:1958-1959 (PLAY_BITS 1946-1959, Play 1937-1959).
  - **The gates.**
    - **A quad's second triangle is held to its first.** It must use the same material (a fold quad's `|fold` twin, equal in all but name, sidedness and `ff9_fold`), and its c1 / c2 copies must carry the first triangle's TEXCOORD_0 / COLOR_0. Otherwise the face is written `split`, which is scored like a face with no look material. The reviewer's attacks on ef261 now fail: second triangles moved to another page or to grey (G5g-bind 290 / 1,167), and c1 / c2 re-pointed (8 look parts fail).
    - **G5c-map's one vertex buffer** now compares every attribute. With TEXCOORD_0 / COLOR_0 of their own on 24 primitives, G5c-map gets 7 failures.
    - **G5h's n/a is native.** With no fold quad written, G5h is n/a only where the gate itself finds no quad-key a culling viewer splits from the game. There are two kinds: shown by the second triangle alone (the fold split), and drawn whole with the second triangle back on a single-sided primitive. S8's fold-dropped ef261 cast now FAILS G5h. THE GATE'S OWN CAST, built on the grey mesh, leaves G5h n/a, because G5h judges a writer's fold.
    - **The fold pins.** The fold split's set-aside count and G5c-o's half-culled drawn quads are pinned per real effect at S9's measured counts: 0 / 0 / 0 / 4 / 2 / 2 / 50 / 0 / 72 and 0 everywhere except Ark 2. `view_gates g5` holds the run to them.
    - **THE BLIND INTERVAL has a native ceiling.** The ceiling is the shown node-keys whose row draws the page, times their wearing faces. It bounds the sidecar's face-draws and the blind ones; a new control, `G5f-anim.draws_doubled`, must fail it. The reviewer's ef211 attacks (doubled; x3 with frozen = the true count) now FAIL on every image.
    - **R5b's stored casts are read, never written.** `view_gates g5` writes `gate_props.G5_OUT` (`viewing-probe/r5c`), and `baseline_guard` refuses any folder in R5b's, in `props_one`, `g5` and `g5look`'s JSON.
  - **PROVENANCE.** `models/fbx_validate.py`, a port of Memoria's FbxAsciiReader since before R5c, now carries Memoria's MIT notice. PROVENANCE.md names both ports, and the tripwire holds every module that calls itself a Memoria port to the notice.
  - **G5h's native evidence on the nine** (quad-keys split / drawn whole with the second triangle back, over the quads not written as folds): ef211 and ef429 0 / 0, so they stay n/a. The folded casts keep a residual: ef227 0 / 144, ef186 4 / 345, ef179 2 / 315, ef038 2 / 184, ef251 50 / 340, ef261 0 / 25, Ark 72 / 4,436. The B half over-counts because the gate reads no claim and a co-located face's packet counts too. It only decides G5h's n/a.
  - `view_gates.py g5` with Blender, `--out build/review/g5`: **G5 PASS, exit 0, 1,009 s**. BLENDER-P's fade part finds every evaluated copy holding `ff9_fade` and following its runs: 37/37, 9/9, 45/45, 13/13, 1/1, 19/19, 103/103, 7/7, 167/167, calibrated on each. Every fold pin holds at its value.
    - The look glbs are byte-identical to S9's except Ark (face 165's material).
    - The sidecars differ from S9's only in disclosure 11's text on the five casts with a leftover. Ark's also moves with face 165: `faces` vram +1 / none -1, page 0098_3f80's face-draws, the fallback and off-modal counts, and the disclosures that quote them.
    - `--no-look` is byte-identical to R5b's stored 18 files, and those are still props v1 with no look.
    - `g5look` on R5b's stored grey casts (read only, its JSON in `build/review/g5look`): **PASS, exit 0, 258 s**. THE GATE'S OWN CAST passes every part on the nine, with G5h n/a.
- **R5c, the owner's fade and fold look: expectations written BEFORE the owner looks.** The casts are `C:\gd\SCRATCH\summon-transplant\viewing-probe\r5c-owner-fadefold\ef###\`, copied sha-checked from the final run's (`build/S10/g5`, code 723b0f47; every later commit is docs), with the REBUILT add-on 0.9.36 beside them (equal to HEAD's add-on source, 18 of 18 files). Bahamut again as the reference the owner knows; Madeen and Ark because they carry the most fade and fold.
  - **Reinstall the add-on first.** The S7 zip in `r5c-owner` has the same version number but predates THE DEPSGRAPH TAG: on these casts it draws every look prop black (opaque) or not at all (additive) in Material Preview and Rendered, while F12 looks right. Reinstall from this folder's zip, then restart Blender.
  - **All three:**
    - The fade: in S7's casts every prop shone at its stored colour; now each prop dims and brightens per draw as the game's own fade does (one brightness per prop per key, on its mesh object's `ff9_fade` custom property, which follows the timeline when scrubbed). Bahamut 1,205 keys on 37 props, Madeen 678 on 103, Ark 3,111 on 167.
    - The fold: where the game culled a quad the viewer would still have shown half of, that half now collapses on the keys the game drew none of it; where the game drew a quad whole, the half Blender would have culled now shows. Bahamut has 7 fold quads (hard to spot), Madeen 470, Ark 330: fewer stray shards on their prop sheets.
    - Unchanged from S7 (still viewer differences, owed later): THE KNEE, THE MIP, frozen animated texels (R8), the grey 15bpp faces (R6), SUB face-draws drawn additive, and the dither on textured opaque edges.
    - R1's leftover is disclosed, not fixed: where the kit's first triangle is back or edge-on the viewer shows nothing (Madeen 582 quad-draws, Ark 192, Bahamut 27), mostly under 2 px².
  - **Where the fade moves most** (the densest 30 frames of fade changes): Bahamut f271-f300 (283 changes), Madeen f343-f372 (306), Ark f539-f568 (660). Bahamut's f58-f100 is a clean single example: prop 0x29e14 ramps in from half brightness, prop 0x2ba28 flickers between about 0.13 and 1.0.
- **R5c, the owner's first fade and fold pass: two add-on fixes (0.9.37).** Bahamut and Madeen imported and played. The owner saw "Shadow buffer full" slow the viewport for short stretches, most in Madeen and for a few frames on Bahamut just before the beam. Ark failed inside the glTF importer (ZeroDivisionError: a bone length divided by an armature's largest scale, 0).
  - **Ark was not the kit's file.** At 21:18, seven minutes after staging, Blender's glTF exporter had written Bahamut's open scene over Ark's `.glb` (generator `Khronos glTF Blender I/O v5.1.19`, Bahamut's 37 prop nodes, the flight armature's static scale 0; the sidecar untouched). The kit's cast (sha1 87efdb55) is restored and imports (167 props, 680 fold shape keys); the overwritten file sits beside it as `.overwritten-by-blender-export`.
  - **THE CAST'S OWN FILE.** Import Cast now refuses, before any import, a `.glb` whose `asset.generator` is not `ff9mapkit summon-view` or whose `asset.extras.ff9_effect` is not its sidecar's, naming what wrote it (`castplan.check_cast_glb`). The overwritten Ark file is refused with that message.
  - **THE SHADOW SWITCH.** EEVEE (5.1.1, `eevee_shadow.cc`) tags shadow pages over the whole bounding box of every alpha-blended object and warns "Shadow buffer full" once the pages in use pass the pool; with `use_shadows` off it shrinks the pool to nothing, gives lights no shadow and tags nothing. A gamma cast (the same condition as Raw) now turns EEVEE's shadows off, kept in the import's snapshot so a cancelled import restores them; every other cast, Carbuncle's all-grey one included, leaves them alone. The warning is viewport-only (an F12 render, even at 6x size, printed nothing), so the owner's next look is its proof.
  - **Proof.** Add-on tests 228 passed (7 new; 6 run failing first, the report line's written after). BLENDER-R alone through the built 0.9.37: pass, worst cell 0.000575, all 11 controls fail as before. An import sweep of the 18 stored casts (the final run's nine, R5b's nine) through the built 0.9.37: 18 FINISHED; the 8 gamma casts turn shadows off, Carbuncle's and R5b's nine leave them on; nothing refused. Not re-run: the full `view_gates.py g5` with Blender. Its BLENDER-P imports pass the new check too, but no part scores the scene's shadows, and its mutated casts keep the kit's asset block (`_gltf_io` rewrites the glTF whole).
  - The owner's look at the fade and the fold is still owed: the same three casts, now with the 0.9.37 zip in `r5c-owner-fadefold`.
- **R5c, the owner's fade and fold verdict** (Bahamut, Madeen, Ark with add-on 0.9.37): "overall things are good". OWNER-CHECKED, the fade and the fold with the textures. One defect PARKED for a later pass, the owner's call ("not too concerned"):
  - **Ark: faces missing near the beginning on the big black-and-white orb backdrop.** Not yet investigated, so nothing is known about which prop it is or why. Leads from Ark's own disclosures, none checked against the orb: R1's leftover (192 quad-draws where the viewer shows nothing), 1,468 prop matrices that emitted no polygon, 280 textured packets in windows R5b never identified (disclosure 12), the fold split's 72 set-aside quads, 1,094 never-exact faces kept grey (grey, not missing, unless hidden). First step for the pass: name the orb's node(s) and frames, then read which of these it falls under.

### R6: the raster carry, with replay proven equal to the live run [L], after decision 1's ruling

**Goal:** replaying a capture through the kit's carried renderer reproduces the study's `raster.run` frame for frame, with no DLL.

**Deliverables:**
- **`summons/view/raster.py`,** with the carry docstring and Memoria's MIT notice.
- **`LICENSES/Memoria.txt`,** added to `license-files` (today `pyproject.toml:12` lists only `LICENSE`).
- **`replay.py`:** mirrors `RasterHost`'s bookkeeping (`raster.py:1169-1206`) in seq and phase order, then runs `FrameBuilder.build` and `Renderer.render`. The renderer and settings come in as parameters, never as module globals.
- **Default fill:** captures default to 0x00FF.

**Proof (install-gated, `kit_host_parity.py --raster`):**
- **Parity:** on ≥12 effects (ef038/179/186/211/227/381/407/429…), replay's screen and render-target hashes equal `raster.run`'s on EVERY frame.
- **Controls:** a dropped load op diverges; REFRESH turned off differs on the 12 stale GEOMs.
- **Study gates:** `rx_gates --battery` stays 306/306.
- **Disclosed:** the unported specials (`raster.py:99-101`).

**Tests (CI, numpy importorskip):** a port of `test_raster.py:69-366` and `:391-404`, plus replay == a direct render.

**Files:** `summons/view/{raster,replay}.py`, `sfxhost/stepper.py`, `LICENSES/Memoria.txt`, `pyproject.toml`, the tests, `kit_host_parity.py`.

### R7: particles: plates, the render target, the opt-in 3D lift [M]

**Goal:** the effect's particles can be viewed over the creature and props. The faithful form is a plate. The 3D form is opt-in and has the props removed.

**Deliverables:**
- **The hidden run:** a second fresh child on the same roll. Its `pre_update` writes 0xFFFFFFFF to SummonData+`pin["data_hide_mask"]`. (The prototype hard-coded +0x20 at `particles/pdump.py:258`.) The result is stored as a keep-bitmask under the FULL pad-word mask.
- **`plates.py`:**
  - premultiplied RGBA plus a SUB plate, as opt-in `Renderer` channels rather than a forked `_tri`;
  - render-target sequences;
  - `--parts particles3d`, which lifts view=((x-OFX)·otz/H,(y-OFY)·otz/H,otz) to world=R⁻¹(view-t), minus the prims inside identified GEOM draws.
- **The add-on:** a camera-locked plate plane, `Image.source='SEQUENCE'`, Raw.

**Proof (install-gated):**
- **G7a:** the hidden stream is an in-order subsequence on 562/562 frames (ef227), 412/412 (ef038) and 555/555 (ef179), with camera and bones identical across the runs. Control: a partial pad mask fails 43 ef179 frames.
- **G7b:** plate MAE against the replayed screen. Control: the mirrored plate must exceed it. IoU is banned, because it reads 1.0 on a mirrored ef179.
- **G7c:** the lift keeps 0 prims inside prop draws and reprojects within 0.5 px. Control: unfiltered, 15-55% on ef227.
- **Disclosed:** particle depth is good only to ±25%.

**Tests (CI):** the keep-mask and pad-mask logic, plate channels on synthetic quads, and the lift filter with its control.

**Files:** `sfxhost/{stepper,capture}.py`, `summons/view/{plates,raster,manifest}.py`, the add-on, the tests, `view_gates.py`.

### R8: animated textures [M]

**Goal:** scrolling and flipbook surfaces move as the game shows them, inside the one cast animation.

**Deliverables (`textures.py`):**
- a static band plus a per-frame `KHR_texture_transform` offset in animation 0, taken from the held decode;
- the CLUT from `cell_cluts` (`raster.py:1349`);
- TILES as a tile plus a 2D offset;
- pre-blit and decelerating phases;
- a sequence fallback for band-straddling faces and for 15bpp render-target and blur reads;
- `--texanim`, per decision 9.

**Proof (install-gated):** G8: texels equal the held decode on ef004/407/429 (TILES 107/107). Control: a page-overlap CLUT is wrong on 16384/16384 px of ef407.

**Tests (CI):** a synthetic scroll band (constant and decelerating phase, tiles), and the CLUT rule with the overlap control.

**Files:** `summons/view/{textures,glb,manifest}.py`, the tests, `view_gates.py`.

### R9: (your call) study consolidation into shims [M]

**Goal:** end the two-copy drift without moving any calibrated board.

**Deliverables:** the study's `sfx_host.py` and `raster.py` become shims over the kit.
- They keep their CLIs, the `_child` relaunch, the SCRATCH defaults, the census folders (`tier-w/census_dirs.py:41-57`) and the underscore names.
- They pass their module-global `request_for` and `play_settings` into `request_fn=` and `settings_fn=` at call time.

**Proof (install-gated):**
- Before and after: census rows are equal, `hx_gates` stays 8/8, `rx_gates` stays 306/306, and `seed_probe` still calibrates.
- Control: a shim without the seam breaks `seed_probe`. Show it once, then revert.

**Files:** `studies/custom-summons/headless/{sfx_host,raster,test_sfx_host,test_raster}.py` and its README; `sfxhost/stepper.py`; `summons/view/raster.py`.

## Test discipline (every rung)

- **No kit pytest touches the real install, real prefs, real SCRATCH stagings or the real DLL.**
  - `assert_local_only` calls `find_game_path()` (`export.py:93-94`), so tests must pin it.
  - Real-DLL proofs live only in the main-repo gate scripts. A green worktree run proves nothing about them.
- **Separate commands:** kit summon tests and headless/tier-w study tests run as SEPARATE pytest commands. The nightly gate owns the full suite.
- **Fixtures** are synthetic and kit-authored. Goldens are scalars or sha256. No stock prim or VRAM trace is ever committed.
- **Linux CI** already has numpy (`release.yml:70`, `.[dev,save,assets]`). No Windows call may run at import time.
- **Rebase onto master before R1.** The retime merge shifts `cli.py` by ~108 lines, so insert by anchor, not by line number.

## Out of scope

- **The game itself:** any round trip into the game, any deploy, any write to the install.
- **Frame and import paths:**
  - the shared negate-Y converters;
  - summon-export's and rig-ref's frame and winding;
  - both summon-import routes. The `.glb` route's possible per-bone Y-reflection is flagged to its owner.
- **Owned code:** no refactoring of the reskin/rescore/retime CLI blocks, `_add_summon_edit_args`, `rescore.py`, `reskin.py`, `repaint.py` or `retime*.py`.
- **Other routes:** `cam_eval.py` and any DLL-free camera sketch; the op-22 so-less join; MIPS emulation.
- **Platforms:** unpinned plugin builds, and capture on Linux or macOS (export does work there).
- **Not modelled:** the battle background, actor rigs, widescreen +35, the `.seq` layer, and unions over rolls.
- **Separate bugs:** the `summons/camera.py` FRAME_MASK and Position-packing bugs, and the Shiva clip residual.
- **Unity-side chirality:** field and battle exports. Memoria source says they are not mirrored; one Steiner sword-hand game_snap would settle it.
- **Upstream:** any upstream Memoria PR.

## Open questions

- **Wing colour:** Bahamut's wings come out brown instead of purple, and Ramuh's beard has alpha holes. Is that dropped FT4 rgb modulation, or the CLUT? It is the first thing the owner will see at R3; compare against the replayed prims at R6.
- **Mesh hide:** does Blender 5.1 honour `KHR_node_visibility` on a skinned mesh?
- **Fenrir:** is ef226's second copy an extra creature-GEOM draw that R5 finds? Does the hide mask remove it?
- **Ramuh's disc:** is there a second view matrix within one tick? PsxCtx+0x14 is read after the walk; R5 reports it.
- **Ark ef381:** set the timeout from R5's measurement.
- **Pace:** does the 15 fps timeline match a real cast? Measured at R3: one start time at 15 frames per second lands Bahamut's camera cuts from f128 to f553 on scene changes in a real cast, 28 s apart. A 1% rate error would drift about one shot interval over that span. The owner's eye has not judged the feel yet.

## How this plan was chosen

Each plan was scored 1-10 on five criteria:
- **a:** value the owner sees early;
- **b:** low risk of a silently wrong export;
- **c:** Linux-CI testability without SE bytes or the DLL;
- **d:** respect for the standing constraints;
- **e:** realistic effort.

| Plan | a | b | c | d | e | Total | Why |
|---|---|---|---|---|---|---|---|
| Value-first (R0-R6) | 9 | 6 | 8 | 7 | 5 | 35 | A flying cast at R1, but R1 bundles host, capture, camera, creature, add-on and docs. It keeps the public `C:/gd/SCRATCH` default and treats the raster port as attribution only |
| Risk-first (V0-V8) | 4 | 9 | 9 | 8 | 6 | 36 | The strongest controls, and the only plan to raise the decompiled-code question. But an in-game A/B comes before any code, the creature waits until V5, and its install-gated pytest reads the real install |
| Architecture-first (R0-R9) | 6 | 8 | 9 | 8 | 7 | 38 | THE SPINE: the capture/export split, one `.ff9cast`, a no-import `sfxhost/`, the VRAM-fill census, and the catches on the public default and the licence. But no Blender import until R4 |

**Grafted onto the spine:**
- **From value-first:**
  - the importer moved up to R2, and the Workspace card to R4;
  - the legacy-frame falsifier;
  - the R0 owner re-look;
  - capture reuse.
- **From risk-first:**
  - a named control on every gate;
  - the R6 provenance precondition, checked against Memoria's own history;
  - the cache outside any git tree;
  - the blind X/Y chirality check;
  - the tripwire and PROVENANCE changes in the first commit that loads a DLL.

**Corrected while judging:**
- The verb's action is a positional choice, because `test_cli_game_flag.py` walks only top-level parsers.
- No kit pytest reads the real install.