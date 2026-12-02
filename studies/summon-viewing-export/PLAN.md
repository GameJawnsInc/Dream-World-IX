# Viewing a stock summon cast in Blender

**Status:** R0 BUILT (the quad fix, the view frame, the integer GTE, the view-only fence; gate `view_gates.py g0` PASS on 6 creatures, its control FAILS). R1 BUILT (`ff9mapkit/sfxhost/`: the study host carried in, `kit_host_parity.py` KP1 372/372 equal, KP2 rolls 1-3 9/9 vs `raster.run`, KP3 controls differ, study `hx_gates` 9/9 and `rx_gates` 19/19 untouched; fill census: only ef390 changes under 0x00FF). R2 BUILT (`summon-view make|capture|export`, the `.ff9cast` capture with its f13 self-check, the cast camera, the add-on's Import Cast 0.9.33; gate `view_gates.py g2` PASS on ef227/186/179/038/381 + Blender 5.1, every control FAILS). R3 BUILT (the creature in the cast: capture minor 1 -- summon/bones/prims tables + the container; the drawn gate, in-arena AND new by address or motion counter; the chained bake with a measured per-bone flight fallback; the one-tick-late hide mask keyed by Import Cast 0.9.34; gate `view_gates.py g3` on six creatures + Blender on four, every control and sensitivity check FAILS; adversarially reviewed: 16 findings fixed, then a verification round's 11 more). HANDEDNESS CONFIRMED: the owner's blind picks against in-game stills, 3 of 3 (frames 220/260/300); a five-agent blind panel with mirrored controls, unanimous; see "The handedness verdict" under R3. R4 BUILT (the Summons tab's View in Blender card: Export cast / Open folder / Choose + Default folder through the shell's job runner; the Stop path proven on Windows; docs current; see "As built (R4)"); the owner's click-through on Bahamut is next. R5 IN PROGRESS, in three gated steps: R5a BUILT (capture minor 2: the arena, the eff slots and their in-memory GEOMs, the whole VRAM log and its DLL-free replay; gate `view_gates.py g5` PASS on nine effects, every control fails or is n/a; see "As built (R5a)"); R5b (placement) IN PROGRESS: S1-S6 BUILT (the join, the split, identification, the export, and the gates: `view_gates.py g5` PASS on nine effects, every control fails; adversarially reviewed: THE MIRROR LAW gated, the flip split winding-free and bounded, the wrong-GEOM bar back to 0 with a fifth export defect fixed, THE WHOLE CHALLENGE; see "As built (R5b)"), S7 BUILT (BLENDER-P: the written casts imported by the add-on in Blender 5.1 and checked against the written file, every key frame of every prop node; Blender broke one premise -- `Mesh.validate` dropped Ark's 487 two-sided twins -- and the export now writes them on copies, THE TWIN LAW; see "As built (R5b S7)"), S8 BUILT (the CLI records and writes the props by default, `--no-props` leaves them out, one props line after an export; SUMMONS.md, the CHANGELOG, the skill line, add-on 0.9.35; two verifier CI gaps pinned; see "As built (R5b S8)"), then R5c (the look). R6-R9 PLANNED. The owner answered "Yes, plan it", "Yes, start R0", "Yes, start R1", "Yes, start R2", "Yes, start R3" (recommended defaults), "go R4" and "go R5". Decisions 4-7 are taken (7: the per-user default folder); 1 (the raster carry's provenance ruling, before R6) and 8-11 are still open.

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
7. **The default output for public users.** `export.DEFAULT_OUT_DIR` is `C:/gd/SCRATCH/summon-transplant` for every Windows user (`export.py:45-46`). Recommended: `summon-view` defaults to a per-user `.../ff9mapkit/summon-view/ef###_r<roll>_<caster>/`. summon-export's own default is flagged here, not changed.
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

**As built (R5b, through S6: the gates G5c / G5e, and the adversarial review's fixes), and where the gates moved the export:**
- **`gate_props.py` holds G5c / G5e, run by `view_gates.py g5`.**
  - **What the gates read:** the WRITTEN glb (each prop node evaluated from its own channels, STEP, its morph weights applied), the written camera, and the RAW capture, through the gate's own readers: the container's GEOMs, each row's packets, the raw gap windows. Only G5e-x and G5e-c read the export's `Placement`, and only to audit its claims.
  - **How `g5` runs:** it exports each cast with props through the CLI's own `export_cast`, from the g5 capture. It NEVER captures: a run that finds no reusable capture is an input missing (exit 2) until `--recapture`.
  - **Where the mutations run:** the written-file mutations run on ef227, ef038 and ef186 (`--mutations`). The per-effect results are written to `g5_props.json` beside the casts.
  - **A run must exercise every control.** One effect may leave a control n/a (ef429 draws one prop: no sibling to swap, no retired link). A run that never exercises a control, or a mutation when mutations run, is n/a (exit 2), never a pass.
- **The gates found five export defects. Each is fixed in `props.py` with a CI test:**
  - **THE MIRROR LAW.** glTF treats a node's CLOCKWISE triangles as front faces where its world determinant is negative, but the plugin culls on the screen winding alone. A mirrored draw written plain therefore showed the faces the game culls: ef186's G5c-k was 0.12 on a mirrored key, and G5c-o on mirrored node-keys was 1 of 75. Every track holding a mirrored draw also held plain ones, so mirrored draws now go on tracks of their own, wearing the family's mesh wound the other way. After the fix, 74 of 75 (ef186) and 226 of 226 (Ark) agree, and 74 of 74 once G5c-o scores only the packets a face owns; ef186 writes 9 nodes.
  - **THE DECOMPOSITION LAW.** An integer matrix's columns are never quite orthogonal. Gram-Schmidt (`axis_decompose`, largest column first) put the whole shear on the smaller columns, so 25 ef251 node-keys failed G5c-v at 0.48% of the posed span, and ef211's G5e-c read 0.9806. The pose is now the POLAR rotation (stdlib Jacobi, equal to numpy's SVD polar within 1.4e-14), which halves the worst decomposition error on every effect. Of three exact readings of a mirror, the kit keeps the one nearest the identity.
  - **THE RANK's third key and THE PARTIAL LAW.** G5e-p read 402 doubled faces on Shiva (36 on one key). Shiva draws 0x79af8 before the linked copies of 0x79178 and of itself, so that head's T2 offered 0x79178 alone, which claimed 0x79af8's packets at front share 0.5. Two rules fix it:
    - Within a tier, front share now breaks ties on claims and evidence. Measured: 4 ef251 draws change.
    - An UNLINKED partial winner is challenged by the later tiers. A candidate that claims and evidences at least as much, at a strictly higher front share, takes the draw. Measured against S5: ef038 62 draws change ('stacked' falls from 63 to 1), ef251 8 and Ark 7, and none elsewhere; identified holds on all nine.
    - Challenging LINKED partial winners the same way would move 77 Madeen draws and 5 Leviathan draws off their own slot's GEOM; a link yields only to THE WHOLE CHALLENGE.
  - **THE WHOLE CHALLENGE (the review).** S6 held the wrong-GEOM control to 1% because Ark had 30 survivors of 6,813. The review showed they were not a gate limit: 23 were the export's. A SUBSET sibling was written where its superset was drawn: 0x132d50 (whole, T2) on a window of 105 packets of which it claimed 9, where 0x119b4c (T3) claims 45 at front 1.0 (31 draws, f1158-1188); and the links 0x85e78 and 0x870c0 (front 0.50-0.65) where 0x8679c and 0x879e4 claim 21-30 at 1.0 (11 draws, f272-286). Now ANY winner that leaves a packet of its window unclaimed yields to a later tier's candidate that is whole (front 1.0) and claims AND evidences strictly more; a lone slot's record taken outright at EARLY_FRONT is exempt. A winner claiming its whole window is never challenged, which is an exact prune.
    - Measured: Ark 43 draws change (31 + 11 + one 0x132000 -> 0x1319e4), 'stacked' 78 -> 47, claims +1,329 packets; the eight others none; identified and G5e-x hold. Madeen's 748 partial links are untouched: none has a whole rival claiming more. Ark writes 167 nodes.
    - The cost is in the noise: place() back to back on a shared machine, Ark 59-88 s off and 64-78 s on.
- **The gates' own definitions, each forced by a real-data reading rather than a threshold:**
  - **G5c-o** scores each written triangle against the packet's class OF THAT TRIANGLE: `c0 c1 c2`, or a quad's `c1 c3 c2`. Scored on the face's first triangle only, ef261 (90 folded of 1,033) read 0.9591. THE FOLD's drawn half -- a quad drawn whole whose second triangle a culling viewer hides -- is counted here and disclosed.
  - **G5c-o scores a face only against a packet it OWNS (the second review).** No other written face at that key may lie nearer the packet: by Chebyshev distance, then by the L1 sum over the corners. THE MIRROR LAW's one disagreement on ef186 (f285) was instrument noise: a culled face whose own packet the game never drew lay 1 px off its neighbour's drawn packet on five corner words, the neighbour's own face 1 px off on one. Ownership gives that packet to the neighbour, and THE MIRROR LAW reads 74 of 74.
  - **THE FOLD SPLIT (the second review).** The plugin culls a quad on its first triangle `c0 c1 c2`, and the GPU then draws `c1 c3 c2` unculled; a viewer culls each triangle on its own. G5c-p took a face's candidacy from its first written triangle only, so a culled quad the viewer shows by its SECOND triangle was never scored. That happens two ways:
    - a FOLD: the first triangle back, the second front. ef261 has 75 (median 224 px², 31 of at least 1,000 px², the largest 3,293 px²), and the game drew none of them;
    - a first triangle COLLAPSED on screen (edge-on or far), the second front: ef251 has 2,991. The plugin's integer cross decides those: on ef251, 796 of 800 with a cross > 0 were drawn and 1,872 of 2,088 with a cross of 0 were culled. 756 of those faces come from 4 GEOM faces whose first triangle is under 2 native units tall; the rest are first triangles seen edge-on.
    - Counted as candidates, ef261's G5c-p falls to 93.96%, under its bar. The faces are the viewer's, not the export's: no static winding or sidedness follows a decision taken on a triangle the viewer does not show. Making such GEOMs double-sided (the R5c remedy S6 suggested) would show every culled fold WHOLE, which is worse; that suggestion is withdrawn.
    - G5c-p's candidates are now the faces whose first OR second written triangle the viewer shows. Those shown by the second ALONE, where the plugin decides on a first triangle the viewer hides or that is collapsed, are set aside, scored apart and disclosed (count, kind, how many the game drew anyway, the largest). Their share is held to `G5C_FOLD_MAX` = 10% of the candidates: measured ef261 5.99%, ef251 2.53%, every other effect at most 0.59%.
    - The split is GEOMETRY-CHECKED: the float camera's class of `c1 c3 c2` must be front, and an informative first triangle must be back. A wrongly wound half therefore stays a candidate and misses. The new mutation `second_reversed` (each culled quad's second triangle wound the other way) fails G5c-p on ef227, ef038 and ef186.
  - **THE MIRROR LAW's own bar (the review).** S6 reported mirrored node-keys apart with no bar, and re-introducing the defect passed every verdict. Their triangles now count in G5c-o AND under their own bar, `o_m`, at G5c-o's 0.98. The `mirror_unwound` mutation (the file S5 wrote: each mirrored mesh wound back the plain way) fails it on ef186 (1/75 at S6, 0/74 under packet ownership) and G5c-k (0.123); exporting with `mirrored()` false fails the same on ef186 and Ark (0/226, G5c-k 0).
  - **THE FLIP SPLIT (the review).** It sets aside a culled face whose INTEGER screen class differs from the FLOAT camera's at the same corners, so a sliver that a one-pixel shift tips over. S6 compared against the viewer's front, which reads the written winding, so it set aside exactly the faces a wrongly wound node shows. It is now winding-free (`flip_split` takes no winding) and bounded: a face at most 2 px tall (|cross| over its longest edge). Measured, every flipped candidate within the position tolerance is at most 1.047 px tall (Ark); 0 taller faces turn on the nine. Ark's 0x203cd0 and 0x207f80 lie on 0x20105c's no-cull twin face; 168 of Ark's G5e-p sets were these. G5e-p groups only the faces left after the split.
  - **G5e-p** subtracts what each contributor owes ALONE: the creature's own part (which the design already excluded), and each node's own faces that coincide at a distance (5 on Leviathan's far grid).
  - **Aliasing in every control is decided by PACKET.** A perturbed face that hits only packets the key's written faces already hit is no test. The first, geometric reading (within 1 px of a written face) let through a far Madeen node whose faces all lie within 2 px.
  - **The wrong-GEOM control** aliases against the node's OWN packets only. Madeen's overlapping families are indistinct from the written side and are counted apart. Shiva's co-located shards land on another node's packets, which G5e-p catches (425 of 430 swaps).
  - **Wrong-GEOM survivors are held to 0, the design's bar (the review).** A swap past G5c-p and G5e-p that adds no G5e-p deficit is classed: DOUBLED when every hit beyond its own packets lands on another node's packets (a doubled face the cast writes once), CLUSTERED when no face of it lands ALONE on packets no written face hits (tiny faces with 4-9 packets within 1 px). Both are counted apart and disclosed, as INDISTINCT is. Calibrated on Ark: the S6 cast leaves 23 survivors (the subset and link draws above, 1-10 lone faces each) and the fixed cast none; the same 6 DOUBLED (f229-231, f1438) and 1 CLUSTERED (f229) appear on both. The classes are one function (`wrong_class`), each branch unit-tested, and so are `_lone` and `view_gates`' survivor bar and run-level n/a (the second review found mutants of all three surviving CI).
  - **G5c-v's stale control** moves only the TRS. A morph under a still matrix is no test: Shiva had 174 such node-keys among its 357 'moved'.
  - **The retired-link control** reads a link two ways: AS READ (packet words now: 0 of the nine's retired pointers hold a strict matrix) and AS LAST DRAWN in a gap. The second reading lands on Leviathan's flipbook siblings unless alias-excluded (1,155 of 42,465 faces).
  - **G5c-map and G5e-c also check what a node shows.** G5c-map adds "each node is shown on exactly its `ff9_draws` keys". G5e-c adds "no written draw left with no claim re-found". A shown key forced hidden fails both.
- **Proof** (`view_gates.py g5 --ef 211,227,429,186,179,38,251,261,381`, the g5 captures reused, never recaptured): **G5 PASS, exit 0, in 849 s** after the second review, on a machine shared with other jobs (S6's first fix: 897 s). R5a's G5a / G5b / GEOM reads still PASS on all nine; every control and every mutation was exercised on some effect (17 of 17). The export did not change: G5c-p, G5c-k, G5c-v, G5e and every control read as before; G5c-o and THE MIRROR LAW moved with packet ownership, and THE FOLD SPLIT is new.

  | Gate (bar) | ef211 | ef227 | ef429 | ef186 | ef179 | ef038 | ef251 | ef261 | Ark |
  |---|---|---|---|---|---|---|---|---|---|
  | G5c-p 1 px (227 ≥ 99, 186 ≥ 97, all ≥ 96%) | 99.995 | 99.909 | 100 | 99.837 | 98.579 | 100 | 99.918 | 100 | 99.881 |
  | G5c-p 2 px (≥ 97%) | 100 | 99.967 | 100 | 100 | 99.750 | 100 | 99.863 | 100 | 99.932 |
  | divergent (≤ 10%) | 0.48 | 0.27 | 0 | 0.87 | 0.42 | 1.25 | 3.84 | 0.85 | 0.78 |
  | fold split (≤ 10%) | 0 | 0.01 | 0 | 0.59 | 0.01 | 0.39 | 2.53 | 5.99 | 0.17 |
  | fold split: folds / collapsed (drawn anyway) | 0 / 0 | 0 / 5 (0) | 0 / 0 | 5 / 91 (58) | 2 / 1 (0) | 1 / 98 (98) | 14 / 2,991 (1,036) | 75 / 0 (0) | 5 / 818 (438) |
  | fold split: largest second triangle (px²) | - | 30.5 | - | 10.5 | 13 | 15 | 314 | 3,293 | 170 |
  | G5c-k min (≥ 0.30) | 1.000 | 0.842 | 1.000 | 1.000 | 0.814 | 1.000 | 0.750 | 1.000 | 0.483 |
  | G5c-o (≥ 98%) | 99.947 | 99.940 | 99.506 | 99.868 | 99.864 | 99.670 | 99.696 | 100 | 99.627 |
  | THE MIRROR LAW, G5c-o (≥ 98%) | none | none | none | 74/74 | none | none | none | none | 226/226 |
  | THE FOLD's drawn half (G5c-o, disclosed) | 0/0 | 0/9,443 | 0/0 | 13/6,001 | 4/21,230 | 10/689 | 147/38,297 | 90/1,033 | 356/74,515 |
  | G5c-v worst (≤ 0.3% of span) | 0.035 | 0.035 | 0 | 0.004 | 0.005 | 0.084 | 0.242 | 0 | 0.190 |
  | G5e-c (≥ 99%) | 99.964 | 99.646 | 100 | 100 | 100 | 100 | 99.572 | 100 | 99.959 |
  | G5e-p deficit / worst key | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
  | flip split (tallest, px) | 2 (0.36) | 3 (0.24) | 0 | 95 (0.89) | 4 (0.53) | 217 (0.64) | 1239 (0.95) | 4 (0.81) | 2146 (1.05) |
  | nudge (≤ 1%) / aliased | 0 / 0.01 | 0 / 0.39 | 0 / 0 | 0.006 / 0.14 | 0.069 / 4.56 | 0.052 / 0.11 | 0.008 / 1.43 | 0 / 0 | 0.006 / 1.38 |
  | stale-6 (≤ 3%) | 0 | 0 | 0 | 0 | 0 | 0.231 | 0.019 | 0 | 0.005 |
  | G5c-v stale (≤ 3%) | 0/429 | 0/1387 | 0/52 | 0/175 | 0/62 | 2/197 | 0/4713 | 0/106 | 157/6229 |
  | retired, last drawn (≤ 1%) | 0/7825 | 0/2214 | n/a | 0/8695 | 61/41371 | 0/30664 | 0/17455 | 0/1164 | 0/31352 |
  | wrong GEOM survivors (0) | 0/178 | 0/1205 | n/a | 0/177 | 0/247 | 0/430 | 0/3129 | 0/59 | 0/6809 |
  | wrong GEOM doubled / clustered / indistinct | 0/0/40 | 0/0/265 | n/a | 0/0/17 | 0/0/25 | 0/0/241 | 0/0/2439 | 0/0/70 | 6/1/2397 |
  | tick-wide doubles (> 0 on 038/186/Ark) | 96 | 95 | 0 | 150 | 0 | 9128 | 612 | 17 | 29139 |
  | nodes written | 13 | 37 | 1 | 9 | 19 | 45 | 103 | 7 | 167 |
  | gated in (s) | 28.6 | 152.0 | 0.9 | 90.7 | 44.4 | 87.8 | 126.0 | 17.3 | 275.6 |

- **The thinnest margins:**
  - G5c-v: ef251 0.242% against 0.3%. Under Gram-Schmidt it was 0.48%: 25 node-keys failed.
  - THE MIRROR LAW's bar: ef186 74/74 against 0.98 (two disagreements would fail it; the regression reads 0/74).
  - G5c-k: Ark 0.483 against 0.30.
  - G5e-c: ef251 0.9957 and ef227 0.9965 against 0.99.
  - G5c-o: ef429 0.9951 against 0.98 (one node; packet ownership leaves it as it was).
  - THE FOLD SPLIT: ef261 5.99% against 10%.
  - G5c-v stale: Ark 157/6229 = 2.5% against 3% (repeated copies on one row).
- **G5e-x:** 0 double / outside / creature / pre on all nine. Every mutation on ef227, ef038 and ef186 fails its named part (`weights_late` has nothing to mutate on 227 and 186, `mirror_unwound` on 227 and 038). The reversed index buffer gives G5c-o 0.060% / 0.330% / 0.132% (ef227 / ef038 / ef186), the duplicated node a G5e-p deficit of 217 / 426 / 258, and `mirror_unwound` THE MIRROR LAW's G5c-o 0/74 with G5c-k 0.123 on ef186. `second_reversed` drops the fold split to 0 on all three (it never grows) and fails G5c-o (88.83% / 95.03% / 75.88%); G5c-p falls only where a culled quad's back half comes into view (ef186 86.97%; ef227 and ef038 show none).

**As built (R5b S7: BLENDER-P, the written props imported by the add-on in Blender 5.1):**
- **The check.** `view_gates.py g5` (Blender on by default; `--no-blender` skips it) imports each WRITTEN cast through the add-on's Import Cast and judges, on that one file, G2's camera (15 fps, the frame range, every key of the shared layered action CONSTANT on integer frames, the lens keys, projection p99 ≤ 0.5 px, the plain-import control differs), G3's creature (the armature by name, worst ≤ 0.3% of the rest span, the hide keys), and the props -- BLENDER-P. `gate_props.blender_payload` says what the written props are, read by `PropsWritten` (each channel on its own input, STEP), in Blender's coordinates and THE IMPORTER'S ORDER (`importer_order`: `merge_vertices` is off by default, so each primitive appends the vertices its indices use, ascending). `blender_cast_check.py` reads what Blender made into arrays, and `blender_props.py` (bpy-free) tallies and judges them:
  - THE OBJECTS: one `ff9_prop_` MESH object per written node, by its stamped name; none missing, none extra.
  - THE VERTICES: Blender's count equals the importer's (no weld, no drop), each vertex's rest position exact.
  - THE WINDING: every Blender polygon is a written triangle wound the same way; a written triangle may be missing only if degenerate.
  - THE KEYS: each node's own slot keeps each channel's OWN written key count, CONSTANT, on integer frames, and so do the shape keys, one curve per target.
  - THE SWEEP: at EVERY key frame, every node is hidden (scale 0) exactly where written, its determinant's sign is the written one (MIRRORED < 0, FLATTENED 0), and its shape-key values are one-hot on the written target.
  - THE WORLD: at sampled keys per node (shown keys spread over its run, its distinct morph targets, a flattened key, the hidden keys around and inside its run), the evaluated world vertices are within 1e-4 of the posed span of the written ones.
- **THE TWIN LAW (`props.py`, the one premise Blender broke).** A GEOM may hold a two-sided surface as PAIRS of single-sided faces on the same vertices, one turned each way: Ark has 434 such culled triangles on 16 GEOMs (487 over its 167 nodes), the other eight effects none. The importer calls `Mesh.validate`, which deletes a polygon whose vertex set another polygon already has. Written on shared vertices, Blender kept 23,022 of Ark's 23,509 node triangles; the 487 it dropped were each the reversed twin of one it kept, so those surfaces showed from one side only. Now a triangle whose vertices an earlier triangle of its primitive already uses is written on COPIES of them (the n-th repeat on the n-th copies, so a twin quad's two triangles stay joined): Ark writes 628 copies (8,310 -> 8,938 prop vertices), and Blender keeps 23,509 of 23,509. The gates read faces by position, so no G5 number moved (below). CI: `test_a_two_sided_pair_of_single_sided_faces_keeps_both_on_copies_of_their_vertices` (fails with the law removed); the study tests restate `Mesh.validate`'s rule on the written twin cast.
- **THE MUTATION FILL (`view_gates.py`).** A run whose mutation effects leave a mutation n/a on each (`mirror_unwound` needs a mirrored node; ef227 and ef038 draw none) now tries it alone on the effects after the run's last mutation effect, until one applies. Before this, `g5 --ef 38,227,381` could only exit 2. Ark applies it: THE MIRROR LAW's G5c-o reads 0/226.
- **Calibrated: the instrument fails a broken export.** Each gate mutation of a written cast was imported in Blender and judged against the FAITHFUL file's payload. On ef038, 10 of 10 that apply fail: `reversed_indices` and `second_reversed` the polygons (2,956 / 126 reversed); `negated_scale` det, keys and world; `position_shifted` vertices and world; `triangles_dropped` polygons, vertices and world; `keys_late` det, hidden, weights and world; `forced_hidden` det, hidden, keys and world; `weights_late` shape keys, weights and world; `duplicated_node` the objects (46/45); `sibling_mesh` stops Blender's import (a weights channel on a mesh without targets), a failed run. On Ark, `mirror_unwound` fails the polygons (136 reversed). The Ark cast written before THE TWIN LAW fails the polygons (487 twins).
- **Proof** (`view_gates.py g5 --ef 38,227,381`, the g5 captures reused): **G5 PASS, exit 0, in 857 s**, Blender included; every control and every mutation exercised on some effect (17 of 17; `mirror_unwound` through the fill on Ark: 0/226, G5c-k 0). Every G5c / G5e number equals S6's except Ark's stale-6 denominator: 5,765 -> 5,763 moved node-keys, because the median vertex motion now counts the twin copies (the control still fails, at 0.005%).

  | BLENDER-P | ef038 | ef227 | Ark |
  |---|---|---|---|
  | `ff9_prop_` objects / written nodes | 45 / 45 | 37 / 37 | 167 / 167 |
  | vertices: Blender = the importer's = written | 3,182 | 2,272 | 15,112 |
  | rest positions, worst (of the span) | 9.3e-9 | 3.7e-9 | 2.4e-8 |
  | triangles kept as written / written (0 reversed, invented or dropped) | 2,956 / 2,956 | 3,204 / 3,204 | 23,509 / 23,509 (487 twins dropped before THE TWIN LAW) |
  | prop keys on their own slots, all CONSTANT, 0 off integer, 0 counts off | 6,570 | 17,460 | 77,500 |
  | shape-key keys (7 exploded nodes) | 10,362 | none | none |
  | the sweep: key frames x nodes | 411 x 45 = 18,495 | 561 x 37 = 20,757 | 1,746 x 167 = 291,582 |
  | hidden at scale 0 / shown not | 17,708 / 787, all | 19,119 / 1,638, all | 281,427 / 10,155, all |
  | det > 0 / MIRRORED < 0 / FLATTENED 0 | 787 / 0 / 0 | 1,545 / 0 / 93 | 10,141 / 13 / 1 |
  | shape keys one-hot on the written target | 2,877 / 2,877 | none | none |
  | world samples (hidden / morph / mirrored / flattened / plain) | 230 (93 / 28 / 0 / 0 / 109) | 195 (84 / 0 / 0 / 20 / 91) | 872 (388 / 0 / 7 / 1 / 476) |
  | world worst, of the posed span (bar 1e-4) | 4.8e-7 | 2.8e-7 | 4.6e-7 |
  | creature worst, of the rest span (G3's bar 0.3%) | 0.026% | 0.054% | 0.070% |
  | camera projection p99 / max (G2's bar 0.5 px) | 0.122 / 0.126 | 0.122 / 0.126 | 0.139 / 0.144 |
  | Blender (s) | 15.0 | 17.0 | 40.9 |

- **What S7 confirms of the design's premises:** one object per node; a node with animated weights gets its own mesh (each exploded node reads its own shape keys); STEP imports CONSTANT, per-node inputs are kept (no node's channel count changed, so nothing was resampled onto a shared input); exploded corners stay apart (`merge_vertices` off: the count is the importer's, and the morph keys move the corners as written); a MIRRORED key's determinant is negative and a FLATTENED key's is 0; the polar TRS rebuilds the draw within 4.8e-7 of the span. The weld rule the design read in the importer's source applies only when `merge_vertices` is on; Import Cast leaves it off.

**As built (R5b S8: the CLI's defaults, the docs, add-on 0.9.35):**
- **The CLI.** `make` and `capture` ask `cast.capture_effect` for the props unless `--no-props`; whether a plugin build CAN record them stays `capture_effect`'s decision alone (`props_pinned`: it downgrades with a note), and a CLI test fails if the CLI consults it. `export`, and `make`'s export, pass `props=not --no-props` to `export_cast`. The capture's summary line ends `; props recorded` / `; props not recorded [(--no-props)]`; after an export the CLI prints ONE props line from `export_cast`'s summary (which gained `with_polys` and the `disclosures` count): nodes, GEOM families, draws shown, identified of the draws that emitted polygons, disclosures -- else `off (--no-props)` or `none -- the capture holds no prop tables`.
- **`cast.props_note` names the way out.** A plugin build with no measured prop offsets: no command (`make` would capture the same again). An older capture, or one made without props: `remake_command`'s `make`, which captures again by itself (a capture without the tables never matches a props run).
- **The Workspace's *Export cast*** runs `make --ef N`, so it records the props now; no Workspace code changed. The R5b diff (`e194db92..`) touches no `editor/forms.py`, so `docsite/uiharvest.py` need not run; docsite's CLI pages introspect the parser at build time.
- **Two verifier CI gaps, pinned** (each mutant exec'd into its live module, the repo files untouched; before -> after over the kit's summon-view tests):
  - The S5 verifier's six, re-derived on the S6/S7 code. A (`ff9_decomp_max` never recorded, so the ROUGH disclosure never fires): live -> caught by a sheared draw. B (a flattened draw counted MIRRORED): its site moved into `mirrored()` at S6, where the TRS test already catches it (the tracks split on it); the count site in `manifest_block` (`det <= 0`, two forms) was live -> caught by a column-flattened draw. H (a dead ROW read as a flattened axis): live -> caught by a flattened matrix turned so no row is dead. O (the summary's nodes as families): already caught since THE MIRROR LAW (2 nodes of 1 family), now by the CLI line too. E (the props' channels prepended): live -> caught by the animation-prefix test, with and without the creature. C (rule 2's ties against arena order), and its sibling (ties to the higher node): live -> caught.
  - The S7 verifier's two: `copies_no_morph` and `copies_bone0`, live -> caught. THE TWIN LAW never copies on an EXPLODED family (each face has corners of its own: pinned), so the copies-with-targets case is a PLAIN family whose drawn pool moves (a slot naming a record whose pool is not the container's), tested so; the multi-bone copies also land where the plugin drew them.
- **Proof** (`python -m ff9mapkit summon-view export` from the worktree, read-only on the g5 captures, to `r5b/cli/`): ef227 `37 node(s) of 14 GEOM famil(ies) showing 1638 draw(s); identified 1638 of the 1672`, 7 disclosures; ef038 `45 node(s) of 35 ... showing 787 draw(s); identified 787 of the 823`, 6 disclosures; Ark `167 node(s) of 70 ... identified 10155 of the 11120`, 9 disclosures -- each node count S7's. With `--no-props` each cast holds no `ff9_prop_` node, no root and no `props` block. Export wall time with / without props: ef227 16.0 / 10.6 s, ef038 8.7 / 5.0 s, Ark 57.4 / 10.4 s.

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