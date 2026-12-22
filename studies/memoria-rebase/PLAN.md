# Rebasing the engine patch stack onto Memoria v2026.11.09

**Status: the pin has MOVED (2026-12-02).** `memoria-patches/`, `BASE_COMMIT`, the shared clone `C:\gd\FFIX\Memoria`
and the live game install are all on Memoria v2026.11.09 (`c716e1fa`) with the re-cut stack on it, and
`tools/build_memoria.py` is the everyday engine build again. The core harness suite passes on the live install: 16
of 16 in one run on 2026-12-03, after two harness fixes (on the night of the move it took repeats; see "The move, as
it ran"). **No human has played it, and the two-PC co-op proofs are still owed.** What ran, the backup sets and the way back are in that section. The sections
before it are the record of how the re-cut was made and proven BEFORE the move, on a separate clone and a
separate game copy; where they say the pin has not moved, they speak from before 2026-12-02.

## Why

Upstream tagged `v2026.11.09`, 120 commits past our pin `6b8bb2d5`, plus one hotfix (`c716e1fa`, the release notes'
"Patch 1"). The owner's reason to move: staying on a July 2025 base would lose compatibility with other mods that use new
Memoria features. The new base is `c716e1fa`.

## Where it lives

`C:\gd\FFIX\Memoria-spike` (a clone, not a worktree of the shared one):

| Branch | What it is |
|---|---|
| `dwix-stack` | the 125 live patches as one commit each on the OLD base; matches the live clone on 128 of 128 files |
| `spike` | `dwix-stack` merged with the release in one merge (the first measurement) |
| `rebased` | **the result**: 125 patches cherry-picked in order onto `c716e1fa`, then one port commit |
| `rebased-build` | `rebased` plus a compile-only shim (never part of the stack) |

## Numbers

| Measure | Value |
|---|---|
| Patches that re-seat with no conflict | 99 of 125 |
| Patches needing a resolution | 26 (51 conflict regions, every one resolved by a named rule in `recut.py`) |
| Patches that are EMPTY on the new base | 1: `s91` (upstream removed the per-project deploy it gated) |
| Hunks dropped | 1: `s32`'s edit to `FieldMapSPSExtraOffset.cs` (upstream deleted the file) |
| Compile errors after re-seating | 36 in 8 files, all fixed in one final commit (`fix1.py`, 37 edits) |
| Compile errors on `rebased` | 0 |
| Patch-file round trip (`emit_check.py`) | 126 files apply in order to the base and reproduce `rebased` exactly |
| Full solution build (`full_build.py`) | 0 errors, 27 warnings; every project in `Memoria.sln`, both C++ projects and the NativeAOT plugin |
| Install files changed by that build | 0 of 16,660 fingerprinted |
| First boot, bare game (`engine_root.py boot`) | title, New Game, clean quit; 0 exceptions in either log |
| First boot, all 7 mod folders, bench 30801 | warp, 1014 u walked, lit frame with NPCs; 0 exceptions |
| Install + mod-folder files changed by the two boots | 0 of 16,660 and 0 of 6,831 |
| Core harness suite, rebased engine | 15 of 15 scenarios, 95 of 95 checks, 514 s |
| Core harness suite, current engine (control, same day) | 15 of 15, 95 of 95, 539 s |
| Fork probe, 11 Dali forks, rebased vs current | 0 differences (after a repeat on each side) |
| Install files changed by all the bench runs | 0 of 16,660 |
| World probe, rebased vs current | world loads, 207 of 208 heights equal, walks at 4 spots, return to a field |
| Two-game co-op smoke | 13 of 13 on both engines, twice each |
| Five co-op benches past pairing | 231 of 231 checks on both engines |
| Story trace, stock 552 vs its fork | 8 of 8 on both; 120 of 120 raw rows identical across engines |

The compile fixes sit in ONE port commit, not folded into the patches they belong to: folding them into early patches made
later patches conflict with the fix.

## The scripts (run from this folder)

- `rebase_probe.py` measures a merge against any upstream ref and names the patches inside each conflict.
- `vanished_ids.py` lists upstream identifiers our code uses that no longer exist (a compile-break proxy).
- `spike_setup.py` builds `dwix-stack` from `memoria-patches/` and calibrates it against the live clone.
- `recut.py <new-base>` is the rebase: cherry-pick, rule-based resolution, then the port commit. It stops at the first
  region no rule accepts. Re-run it whenever the live stack gains a patch.
- `emit_check.py` proves the result survives as patch files.
- `csv_census.py <old> <new>` lists what changed in every stock data table; `table_oracle.py <old> <new> <dir>` reads
  both sets through the kit's readers and requires the same facts (`--break` proves it can fail).
- `full_build.py [--clone <dir>]` builds the whole solution with the deploy switched off and proves the install did
  not move (see "Building on this base"); it ends with the engine project alone, so `Output` is fit to deploy (see
  "What the move found", 1). `build_shim.py` is the older C#-only route (it drops the two native project
  references); `errs.py` counts build errors.
- `move_clone.py check|backup|move|verify|restore` moves a clone that carries the stack as uncommitted changes from
  one base to the other and back: the old working tree kept whole first, the old build output parked, the result
  proven against `rebased` by tree hash and by bytes.

- `engine_root.py ensure|verify|boot|play|teardown` is the game copy that owns its engine (see "Running it");
  `play` passes a scenario or `--suite` through to `tools/play.py` on that copy, `duo` does the same for
  `tools/harness/duo.py` with both roles on it, and `coop_batch.py` runs the co-op bench list on either engine. `fork_probe.py` is the fork A/B.

## Building on this base

**A plain build of `Memoria.sln` copies the whole `Output` tree over the live game install**: `StreamingAssets`,
`FF9_Data`, the Managed DLLs of both arches, the launcher, the audio plugins. Two targets do it (`Memoria.Launcher`'s
`AfterBuild`, `Memoria.Patcher`'s `MemoriaPatcherDeployOutput`) and the build property `CI=true` is the only off switch.
`full_build.py` always passes it, fingerprints the install before and after, and exits 4 on any difference.

What this machine needed, all from Microsoft (winget and the Visual Studio Installer):

| Piece | Why |
|---|---|
| .NET SDK 10 (`Microsoft.DotNet.SDK.10`) | the SFX plugin targets `net10.0`; the patcher and its tests are SDK-style |
| MSVC v143, `Microsoft.VisualStudio.Component.VC.14.44.17.14.x86.x64` | `SaXAudio.vcxproj` and `Memoria.Injection.vcxproj` pin that toolset |
| `Microsoft.Net.Component.4.8.TargetingPack` + `.4.8.SDK` | the launcher, the Steam fix tool and the build tasks target .NET Framework 4.8 |
| `Microsoft.NetCore.Component.SDK` | gives Build Tools' MSBuild the .NET SDK resolver; a winget SDK alone is not found |

Three traps met on the way, each now guarded in `full_build.py`:

- **No SDK resolver looks like a hang, not an error.** Restore loads an SDK-style project with its SDK imports missing,
  `ProjectDir` comes out empty, and the patcher's glob under `$(ProjectDir)` walks the whole drive (minutes, 1.7 GB, no
  output). Pointing `MSBuildSDKsPath` at the SDK by hand is not a way round: it fails inside the SDK's own tasks.
- **Idle MSBuild and compiler workers block the Visual Studio Installer** (exit 8006). The wrapper leaves none.
- **The NativeAOT link step runs a bare `vswhere.exe`**, so the Visual Studio Installer folder must be on `PATH`.

## Running it

An ordinary instance root junctions the engine's folders to the install, so it cannot hold a second engine version.
`engine_root.py` builds one that can, at `C:/gd/ff9-inst/rebased`: 5.7 GB of real copies (the game's archives, and
everything upstream's deploy list installs, taken from the build alone) plus junctions for the big shared folders. It
keeps the instance tool's claim, armed launch, parked `[Netsync]` and teardown. `--mods` links the install's mod
folders and keeps its `FolderNames`; without it the root runs the bare game.
**Both roots (`rebased`, `rebased-guest`) were DELETED on 2026-12-19 to free disk (the move is done); `engine_parser_oracle.py`
and the eb-container plan's case read them, so rebuild one with `engine_root.py` first.** Each held 14 junctions into the live install:
unlink them non-recursively before deleting a root, or a recursive delete empties the live mod folders. Drive it only through `boot` (a plain
`play.py --instance` refuses the root, by design). Tear it down ONLY with `engine_root.py teardown`.

What the two boots showed, and no more than this: the harness agent answers on protocol 5, saves are sandboxed, the
title and New Game work, the debug warp reaches a custom field through the rewritten `.eb` loader, the player walks
the same 1014 u the old engine walks there, the room renders lit with its NPCs, our `ForkDonorPatch` reader runs, the
v143 `SaXAudio` initialises, and the mod's Scripts DLL loads. **Not exercised:** any fork, any battle, the world map,
dialogue, the party/UID mapping, co-op, and whether the mod's Scripts DLL (compiled against the OLD engine) still
BINDS when a battle calls it.

## The benches (2026-12-01)

Every bench ran TWICE: on the rebased engine (`engine_root.py play --mods -- ...`) and on the current engine through an
ordinary instance root (`play.py --instance C:/gd/ff9-inst/host`), same mods, same day. The control is what makes a
result mean anything; two things would have been misread without it.

- **Core suite** (`studies/test-harness/suites/core.toml`): 15 of 15 on both. It covers the harness protocol and save
  sandbox, movement, story flags, rendered dialogue and choices, menus, four battle scenarios (observe, play a fight
  to its end, the command cursor, flee), a scripted cutscene and a gateway crossing. The two engine logs differ only
  in the version stamp, the parked session code, and four "asset not found" notices the old engine prints and the new
  one does not.
- **`Exception: Failed to load embaded resources`** appears five times in Unity's log on the rebased engine, and five
  times on the current one. It is not the rebase's.
- **Fork probe** (`fork_probe.py`): warp into each of the eleven deployed Dali forks (30831-30841), record the field,
  control, the player's position, every object the engine publishes and any open text, walk if control is given.
  Both engines agree on all of it: eight hand over control and walk, 30835 opens the Mayor's dialogue with the same
  text, 30840 and 30841 show the same stock "Error Env Play()" window at scenario zero.
- **One difference appeared and was the instrument's.** The first control run ended 30838's walk one movement tick
  (60 units) short. The rebased engine reproduced itself exactly on a repeat, and a second control run matched the
  rebased engine on all eleven forks: the current engine differs from ITSELF by a tick there. A single A/B pair would
  have reported it as a regression; repeat a side before believing a difference.

- **World probe** (`world_probe.py`, through the Farshore landing bench 6603, deployed for this into
  `FF9CustomMap-world`; revert with `tools/scroll_out/revert_deploy_6603.py`). Both engines: the bench's exit loads
  world 9011 at the same point, a 208-point grid of teleports reads the same ground height at 207 points, the player
  walks in all four directions at the same four inland spots, and the world-to-field warp returns to bench 30801
  with control. Zero exceptions on either side. Encounters are switched off (the first control run walked into one).
- **The one height that differs is upstream's own change.** At (800, -896) both control runs read 0.0 and the rebased
  engine reads 2.8. Upstream now retries the ground hit up to ten times at a RANDOM offset of up to one unit when no
  polygon lies under the exact point, where the old code left the height at zero. The rebased side was not repeated;
  the cause is read from the diff. Worth remembering for co-op: two peers standing on such a crack are no longer
  seated identically.
- **Routes that do NOT reach the world from story state zero** (current engine): Ice Cavern/Exit (311) leads into
  312's cutscene and no later warp gets control back; the Marsh entrance (650) fires its exit and fades to a black
  screen where the world never loads, unexplained. `world_exits.py` lists the 63 stock fields with a walk-in exit.
- **The bench lands in the SEA.** 6603's exit arrives at (68, -444), where the west-seam continent stood before the
  world reset; a walker there cannot move. The probe teleports to land. Anything else that walks out of 6603 needs
  the same, or a new arrival point.

- **Two-game co-op smoke** (`tools/harness/duo.py --smoke`; on the rebased engine `engine_root.py duo --mods -- --smoke`,
  host from `C:/gd/ff9-inst/rebased`, guest from `rebased-guest`). 13 of 13 on both engines, twice each: private
  relay and bridges up, each game takes its role from its own ini, both connect, the guest pairs on field 250, each
  side spawns the other's ghost, the state mirror arms, and the guest reads the host's story byte. Zero exceptions.
  One log line changed order between the first pair of runs (the guest's pairing autosave: declined once then
  written, versus written at once); the repeat showed the rebased engine doing both, so it is timing.

- **Five co-op benches past pairing** (`coop_batch.py control|rebased`), the same check counts on both engines:

  | Bench | Games | Checks, current | Checks, rebased |
  |---|---|---|---|
  | dialogue authority (`coop_dialogue_authority.py`, 30801) | 1 | 147 of 147 | 147 of 147 |
  | talk relay (`coop_talk_relay.py`, 30801) | 1 | 28 of 28 | 28 of 28 |
  | battle + diorama, probe P4 (`multi-instance/duo_p4.py`) | 2 | 17 of 17 | 17 of 17 |
  | session edges (`coop_session_edges_duo.py`) | 2 | 20 of 20 | 20 of 20 |
  | world follow (`coop_world_follow.py`) | 2 | 19 of 19 | 19 of 19 |

  One `NullReferenceException` in `SmoothFrameUpdater_Battle.Apply` showed in a rebased guest's Unity log and not in
  the control's. It is not the rebase's: the same stack is in 46 archived runs on the current engine, and neither
  upstream's release nor our stack touches that file.

- **Story trace, the null pair** (`studies/story-trace/rung2_trace.py`): stock Lindblum 552 against its verbatim fork
  30830, three runs a side in one launch, every script write joined to its store instruction in the bytes that side
  ran. 8 of 8 on both engines with the same figures: 39 fork rows all mapped to donor 552, 0 join failures, 11 matched
  keys, STOCK ONLY and FORK ONLY both empty. Across the engines the raw traces are the SAME 120 rows in the same
  order once the frame and tick counters are dropped, 78 of them script writes carrying an instruction offset. This
  is the check on gap 3's neighbour: upstream rewrote how scripts are stored, and our tracer still names the same
  instruction for every write.

Also not run: the longer story-trace sessions (the Dali tour, the opening), the other fifty-odd co-op scenarios, the summon and Fort Condor benches, and a human at the
controls.

## The landing branch

`claude/memoria-rebase-landing` (local, NOT merged, NOT pushed) carries the kit-side half of the landing. **It must
not reach master before the shared clone and the install move**: a tree with its `memoria-patches/` cannot build the
engine every other session runs.

Done on it, by `land_patches.py <kit-root>`:

- **A patch that did not need to change does not change.** 93 of the 125 patches are kept byte for byte: applied as
  stored to a Windows checkout of the state before them, they give exactly the re-cut commit. Inside the other 32,
  each file section is kept the same way and only the sections that no longer say the truth are rewritten (47
  sections, 9 of them the port patch), by the replay tool's own emitter in the folder's house form. The folder
  differs from the old-base one in 34 files and about 1,400 lines.
- `s91` retired (empty on the new base); the port commit is `s169-rebase-port-v2026.11.09.patch`; `BASE_COMMIT` is
  `c716e1fa`. The port takes the next free number at regeneration time: if the old-base stack gains a patch first,
  re-run `recut.py` and then this, and it moves up.
- Verified three ways: the 125 files in the replay tool's order rebuild `rebased`'s tree exactly (same tree hash);
  plain `git apply --binary` on a Windows checkout of the new base applies all 125 with every touched file
  byte-equal to `rebased`'s checkout; and the patches name all 124 files the stack changes.
- **Two traps met.** Rewriting every patch from raw blob diffs failed about twenty tests that quote patches hunk by
  hunk, which is what led to keeping originals. And some older patches are BARE (sections start at `--- a/...`, no
  `diff --git`): one git-style section among them made the replay tool's splitter fold the kept sections into
  their neighbours, so `s65` silently lost three files. Only the exact-tree check noticed; the third check exists
  because the second one could not.
- **Kit tests that read the folder** (30 files, about 2,530 tests): one test needed a real change
  (`test_the_s141_hooks_sit_where_the_audit_says` now quotes the ported lighting code, since upstream rewrote
  `fldmcf`), and the `s91` test became "no patch carries the old lever". Everything else passes.
- **Eleven fake-game failures were load, not the patches.** `test_coop_world_walk.py` and
  `test_coop_world_battle.py` failed 11 tests in the first run and a partly DIFFERENT 8 when run alone at `-n 6`;
  the four that failed both times pass when run serially (49 s). They are real-time tests on a machine other
  sessions were loading.

- **`tools/build_memoria.py` is rewritten for this base.** Building the engine project copies nothing into the
  game there, so the wrapper deploys ITSELF: always `-p:CI=true`; refuses to build, in either mode, when a project
  in the reference closure carries a Deploy that CI does not switch off; refuses without the .NET SDK resolver;
  regenerates a `.mdb` per DLL, then copies the three engine DLLs to every arch ALL OR NOTHING (each destination
  probed first); refuses to copy across engine generations. Its tests: 20 pass, 1 skips until the shared clone
  moves; each new safety test fails when its protection is removed. Run for real: a compile check against the
  rebased clone left all 12 live engine files unchanged, and a full build + deploy + verify was aimed at the
  rebased game copy (6 files, verified, the live install untouched).

- **`tools/deploy_memoria_full.py plan|apply|restore` moves a WHOLE install.** It copies upstream's full deploy
  set, read from the clone's own `Memoria.MSBuild/DeploymentFileSet.cs` (27 entries, about 1,430 files), backs up
  every pre-image with a manifest first, probes every destination before the first copy, rolls back on a failure
  midway, refuses to write through a junction, refuses a listed source the build lacks unless it is named, and
  wants `--i-mean-the-live-install` for the Steam install. 8 tests; each protection fails its test when removed.
- **Rehearsed for real on an old-base game copy** (`engine_root.py ensure --from-install`: the install's own files,
  none shared). 49 files copied and verified. By CONTENT the result holds all 1,535 files of a clean new-base copy,
  none missing or different. It boots with its 40 leftover old files in place (37 are the old script-compiler
  binaries): harness checks pass, 1014 u walked, a lit frame, no exceptions. `restore` put 1,547 of 1,547 old-base
  files back byte for byte and left nothing behind. The copy is torn down again.
- **The live install was only ever PLANNED, read-only:** 10 new and 47 changed files of 1,427, with 1,370 already
  identical and 45 left-alone leftovers. While a game was running from it, the same plan named the three plugin
  files it had locked and said it would be refused.
- **Two entries of upstream's list are not produced where the list expects them**, and the rehearsal named both
  with `--allow-missing`: `Launcher/Memoria.SteamFix.exe` (it builds to `Launcher/net48/`, gap 9) and
  `Launcher/ZstdSharp.dll`. Neither is read by the engine; both belong to the launcher. Not checked: whether
  upstream's own release has them.

## The move, step by step (the plan as written before it ran; "The move, as it ran" is what happened)

Every other session shares the clone and the install, so pick a moment when none is building or playing.

1. Merge `claude/memoria-rebase-landing` to master (the full kit suite passed on master + the branch on
   2026-12-01, see "The landing branch"; re-run it if either side has changed since).
2. Bring the shared clone `C:\gd\FFIX\Memoria` to `c716e1fa` and apply `memoria-patches/` in the replay tool's
   order (plain `git apply --binary`; `land_patches.py --verify-only` is the check that the files are the stack).
3. `py studies/memoria-rebase/full_build.py` pointed at that clone: the WHOLE solution, deploy switched off, the
   install fingerprinted before and after.
4. `py tools/deploy_memoria_full.py plan --game <install> --clone <clone>`, read it, then `apply` with
   `--i-mean-the-live-install` (and `--allow-missing` for the two launcher files, if still absent). It prints the
   backup set and the `restore` line.
5. Launch once, by hand. Then `py tools/build_memoria.py` is the everyday engine build again (it refuses an
   old-base install, so it will only work after step 4).
6. Rebuild any mod whose `BattlePatch.txt` sets an element or category field (none deployed today), cut the
   engine bundle and a release.

Way back at any point after step 4: `py tools/deploy_memoria_full.py restore <backup set>`, then the old clone
state.

- **The docs say v2026.11.09** (on the branch): `memoria-patches/README.md` has a section on the base; the
  `building-the-memoria-engine` skill describes the wrapper that deploys itself, the bare-solution trap, the
  toolchain and the install-move tool; `ENGINE.md` tells users to install Memoria v2026.11.09 first; the kit's own
  `memoria.BASE_COMMIT` / `BASE_COMMIT_DATE` (the install-time notice) moved with the pin. The replay tool's
  `DEFAULT_FILES` needed nothing: it is a 72-file subset for diagnosis, and every entry is still named by a patch.
- **The kit's engine-derived tables are valid on the new base.** All ten generated ones (script opcodes, effect
  names, the two animation databases, field table, field text, model alias, model db, battle scenes, the narrow-map
  list) regenerate from the rebased source with NO change but the stamp line. Of the hand-written ones, the
  expression operators (123), the variable sources and types, and the battle-unit member selectors are identical
  between the bases.
- **The script additions: the kit knows them now (2026-12-03), offline only.** Upstream added four script opcodes
  and three expression functions. `disasm`, `eb-src` / `eb-asm`, the linter and the battle-AI view name them, and a
  script using all seven round-trips byte for byte (`tests/test_eb_memoria_2026_11.py`). **No script using any of
  them has been run in a game.** The standing round-trip gate over the install, run after the change
  (`eb-src --verify-all`, about 21 minutes): 9753 of 9753 binaries byte-exact, 73 `raw=` entries, which is the
  stock baseline.

  | Engine name | Kit name | Id | Operands (each 3 bytes, or an expression) |
  |---|---|---|---|
  | `MCF_DEFAULT` | `SetDefaultFieldLight` | `0x11F` | kind (1 default light, 2 ladder light), r, g, b, shadow intensity, shadow scale |
  | `MCF_FLOOR` | `SetWalkpathLight` | `0x120` | walkpath index, r, g, b, shadow intensity, shadow scale |
  | `MCF_MODEL` | `SetModelLight` | `0x121` | model id (-1 = every model), r, g, b, shadow intensity, shadow scale |
  | `ELEMENT_AFFINITY` | `ChangeElementalAffinity` | `0x122` | target unit(s), kind (0 immune, 1 absorb, 2 half, 3 weak, 4 boosted), element, add or remove; does nothing outside battle |
  | `CATEGORY_KILL_COUNT` | `B_CATEGORY_KILL_COUNT` | flex 23 | enemy category; returns the kills counted for it |
  | `MODEL_KILL_COUNT` | `B_MODEL_KILL_COUNT` | flex 24 | model id; returns the kills counted for it |
  | `ABILITY_USE_COUNT` | `B_ABILITY_USE_COUNT` | flex 25 | active ability id; returns how often it was used |

  - **Why the generator missed the four.** Memoria's own opcodes are not in the engine's static operand tables, so
    `eb/_regen_optables.py` carried them as a dict typed by hand, and nothing compared that dict with the engine's
    opcode enum. The run was clean and the tables stayed at 287. The generator now reads the enum
    (`EBin.event_code_binary`) for the numbering and counts each custom opcode's operand reads in its own
    `DoEventCode` case; it stops on a member with no case, a read inside a branch, a read that is not 3 bytes, a read
    after a `return`, or a case with no name. The tables hold 291 opcodes. `tests/test_regen_optables.py` compares
    the clone with the committed table, and checks that the table's stamp is the pinned base.
  - **A second miss, left alone:** opcode `0xDF` (`OVAL`, "SetObjectOvalRatio") has always come out unnamed, because
    its case comment is doubled (`//  // 0xDF, ...`). Naming it changes the `op_DF` spelling that committed study
    sources use (`studies/custom-vehicle/`), so it is its own change.
  - **The three functions get names; the other 20 non-vector functions still print as `flex(id,argc)`**, as before.
    `flex(23,1)` still assembles, so source written before the names stays valid.
  - **The co-op press analysis moved with the enum.** `eb/pressclosure.py` treats every code past the enum as a
    yield; that line was `0x11F` and is `0x123` now, and the four new opcodes do not yield (each case returns 0).
    They are in no effect bucket, so a guest-local closure holding one is refused, as any unknown opcode is. The
    engine's opcode class table (`NetSyncGuestLocalTable.OpClass`, 288 rows) is unchanged: no DLL change.
- **The system-variable selector: nothing was added, and one value changed.** `GetSysvar` has the same cases on both
  bases. Sysvar 5 (`GetScriptCharacter`) used to return the sender's place among the last nine script entries
  (0 to 8), or -1 with no sender. It now returns the `player_link` of the sender's entry, or of the entry that is
  running when there is no sender: a `CharacterId`, 255 for an entry linked to no character. For a stock-format file
  the first eight player entries give the same 0 to 7; the ninth gave 8 and gives 11 (Beatrix). The kit has no
  table for this selector (`B_SYSVAR[5]` prints as a number, like every sysvar), it emits no read of sysvar 5, and
  the read is still pure, so `exprsem.IMPURE_SYSVARS` stands. The `VariableSource`, `VariableType` and `op_binary`
  enums are identical between the bases.
- **Found on the way, NOT done (each is its own piece of work):**
  - ~~**A new `.eb` container version.**~~ **Done 2026-12-03, offline: `studies/eb-container/PLAN.md`.** Header
    byte 2 is a format version (stock is 2, in all 9753 stock binaries and every loose script on this machine).
    Version 3: a `mode` byte follows, a file with a non-zero mode (an append file) has no 124-byte name block, each
    entry row starts with `memoria_id` (int32), the player link (int32) and `append_mode` (byte), and entry offsets
    count from the end of the table. Several script files for one field are merged entry by entry
    (`EventEngineUtils.SetupEventData`). Hades Workshop 0.52+ writes it. The kit used to keep that byte as an
    opaque value: a whole version-3 script parsed as a stock file with 0 entries and the editors wrote into it
    without an error. Now `EbScript` and every editor refuse such a file by name, and `eb-src` / `eb-asm` /
    `disasm` read it and round-trip it byte for byte. The reading is held to the engine's own compiled loader
    (`studies/eb-container/engine_oracle.py`, 24 of 24 cases); no file in the layout was found, and none was
    loaded by a game. One more thing that check showed: a stock-layout file whose byte 2 is 0 or 1 (no real file,
    but about thirty test modules' hand-built fixtures) is NOT loaded by this engine, which reads the stock rows
    only when the byte is exactly 2. The kit still reads those fixtures, and `eb-src` says so on the line.
    The kit writes the stock format, which the engine still reads.
  - **Three more Memoria variables:** `TOTAL_BATTLE_COUNT` (11), `TOTAL_ESCAPE_COUNT` (12), `CURRENT_LANGUAGE` (13),
    read as `Null.SBit[n]` like the other eleven. The kit prints them as numbers, as it always has.
  - **The completion journal's "no script can read this" list is out of date on this base.** `journal.py` marks the
    battle count, the escape count and kills by category as unreadable without a DLL change
    (`_EB_ABSENT_EXTRA_COUNTER`), and says there are 11 Memoria variables. The two variables above and
    `B_CATEGORY_KILL_COUNT` read exactly those. Nothing was changed there.
    **Done since (2026-12-03):** those three rows read in-game, the stale statements are rewritten, and the
    offline reader takes the `kills_per_category` save layout this base writes in place of the eight
    `*_no` leaves (found while doing it). Deployed to bench 30801 and proven in the game by the test
    harness (22 of 22); the owner has not looked at the page. Record:
    `studies/completion-journal/PLAN.md`, "Memoria v2026.11.09 — three more rows read in-game".

- **The full kit suite passes on master + the branch (2026-12-01, 21:06 to 00:10).** Run the way the nightly gate
  runs it: its lock, its provisioned worktree `C:\gd\ff9-test-gate`, its command (`-n 6 --dist worksteal`, both
  trees), no ledger row. The commit under test was `bba81b1d`, a test-only merge of master `b268af58` with the
  branch tip `8adbc10a` (on no branch; the two merge with no conflict, and master had not touched the engine side
  since the branch was cut). 18,542 collected (floor 18,073): **18,494 passed, 32 skipped, 1 xfailed, 15 failed
  on the first pass, and all 15 pass when re-run alone.** The 15 are the fake-game co-op timing family
  (`test_coop_world_battle` / `_walk` / `_walk_t2` / `_follow`, one `test_harness`, one `test_harness_netsync`);
  the same night's nightly on master had 14 of the same family. Against that nightly: the only new skip is
  `test_the_shared_clone_cannot_deploy_by_itself` (on purpose, until the shared clone moves) and the only tests
  gone are the five old wrapper tests the rewrite replaced. Not a quiet machine: another session ran a small
  test job at the start. **This result is for those two commits; if master gains an engine patch or the branch
  changes before the move, re-run** (the driver is ~100 lines over `tools/nightly_gate.py`'s own functions: take
  the lock, check out the commit detached in the gate worktree, `provision`, `collect_count`, the suite with the
  results plugin and an ABSOLUTE `--gate-results=` path, `rerun_alone` with a budget large enough for every
  failure (the gate's 30 minutes covered 12 of 15), put the worktree back, release the lock).

## The move, as it ran (2026-12-02)

One session, no other dwix session working, no game or build running. The order differed from the plan in one
way: master was merged LAST, after the engine was proven on the live install, so master never claimed a pin the
machine did not have. The tools resolve `backups/` to the main repo from any worktree, which is what allowed it.

| Step | What ran | Result |
|---|---|---|
| The red nightly first | the 29 failures of the 2026-12-02 nightly, each alone on master, by the gate's own `rerun_alone` | 29 of 29 pass alone: load, no culprit |
| Dry run of the patches | the landing branch merged into a worktree branch; `land_patches.py --verify-only` there | tree EXACT; 124 of 124 files byte-equal |
| Rehearsal | `move_clone.py` backup, move, verify, restore on a throwaway clone in the shared clone's state | exact both ways; one changed byte turns verify red |
| Shared clone | `move_clone.py backup`, then `move` | HEAD `c716e1fa`; 125 of 125 patches; tree `7c869a79121e` EXACT; 124 of 124 byte-equal |
| Build | `full_build.py --clone C:/gd/FFIX/Memoria` | 0 errors; 16,661 install files unchanged; the clone still the base + the stack |
| Install | `deploy_memoria_full.py apply` with `--i-mean-the-live-install` and the two `--allow-missing` | 10 new + 47 changed copied and verified; 1,370 already identical |
| Everyday build | `py tools/build_memoria.py` | built, 12 files deployed, 6 of 6 hashes verified |
| Boot | `play.py --smoke`, then the core suite, on the LIVE install | smoke 2 of 2; the suite: see below |
| Kit tests | the tests that read the clone, the engine tools, and the install's data tables | see "What the move found", 3 and 4 |

**The backup sets, all under `C:\gd\Dream-World-IX\backups\`:**

- `memoria-clone-oldstack-20261202-224214`: the shared clone's old working tree (a `git diff --binary`, a raw copy
  of all 128 stack files, a manifest) and its old build output.
- `install-move-20261202-231040`: every install file the move replaced, with a manifest.
- `memoria-move-20261202`: the build logs, the triage logs, the harness reports and both engine logs of the runs
  below.

**The way back, in this order:** `py tools/deploy_memoria_full.py restore
"C:\gd\Dream-World-IX\backups\install-move-20261202-231040"` (the install), then `py
studies/memoria-rebase/move_clone.py restore
C:/gd/Dream-World-IX/backups/memoria-clone-oldstack-20261202-224214` (the clone, exact by tree hash), then revert
the merge on master. The engine DLL sets under `backups/` taken before the move are old-base DLLs: the restore
tools refuse them on the moved install (found 2 below).

**The core suite on the live install.** One run of the suite: 12 scenarios pass, `flee_check` fails, and the last
two never ran, because the fight ended in a defeat and the runner cannot leave the Game Over screen. The two that
never ran pass alone (`cutscene_check` 4 of 4, `gateway_check` 3 of 3). `flee_check` passes 3 of 4 repeats.
Both engine logs of the suite run hold no exception.

**The flee failure is the scenario's own odds, not the engine.** Scene 67 is a level-5 Goblin against a level-1
Zidane alone. The escape roll is `200 / enemy level * player level / 16` = 2 percent, once per unbroken second of
holding, and not while the enemy acts; Zidane dies after about 49 seconds. That is roughly four defeats in ten
runs before a roll lands, on either engine (the code is the same on both bases, and the engine showed the hold
registered throughout). Five runs on the live install: three escapes, two defeats. The scenario's own message
said a red was "a gate, not luck"; that held only for a party that survives its three windows.

**Both halves were fixed the next day (2026-12-03), in the harness, with no engine change.**

- *The scenario's odds.* The roll's second is a real second and the fight runs on game time, so `flee_check` now
  runs the fight at a tenth speed while the flee keys are held (`timescale 0.1`, back to 1 the moment the roll
  wins) and sizes its number of holds from the published levels. Six runs on the live install: six escapes, after
  holds of 1, 11, 19, 64, 79 and 83 seconds. The three long ones outlast the 49 seconds he lives at full speed,
  and he ended them with 66 to 83 of his 105 HP.
- *The runner's dead end.* The Game Over screen answers Confirm and nothing else, measured by the new scenario
  `gameover_reach.py`: Cancel no, the soft reset no, one Confirm reaches the title in under two seconds. The
  recovery ladder has a rung for it (`Session.leave_game_over`), which presses only against a fresh GameOver read
  because the title answers Confirm too. The fake game models the screen, and four tests fail when the rung, the
  model or the rung's own state test is removed. `gameover_reach` is the core suite's sixteenth member.
- *Then the whole suite, once:* 16 of 16 on the live install in a single run of 660 seconds.

### What the move found

1. **`Output` is shared with the self-contained patcher, and its build overwrites engine files there.** A clean
   solution build left a 16 KB .NET 8 stub where the engine's 970 KB `System.Runtime.Serialization.dll` had been
   (and the same for `System.Core.dll`): `Memoria.Patcher` is self-contained and builds into `Output`, so the .NET
   runtime's own `System.*.dll` land on the engine's references of the same names. Upstream's deploy list sends
   `System.Runtime.Serialization.dll` to the game's Managed folder (the engine project keeps it "for
   Newtonsoft.Json"), and the game's Mono cannot load a modern-.NET file. The spike clone never showed it because
   an engine-only build had run there after the solution build; the comparison of the two `Output` trees did.
   Now: `deploy_memoria_full.py` refuses a Managed-bound DLL built for modern .NET, and `full_build.py` ends by
   building the engine project alone, which copies the references back, and exits 5 if a stub is still on the
   deploy list. **The `Memoria.Patcher.exe` such a build packs carries the stub: never ship that file.** Not
   checked: whether upstream's own release does.
2. **Old-generation backups became a hazard.** `backups/` holds years of engine DLL sets built on the old base,
   and one of them over the moved install is an old engine on new tables, scripts and plugins.
   `restore_memoria_dll.py` and `memoria_upstream_check.py restore` now refuse a backup of the other generation
   (`--across-generations` overrides), and `build_saxaudio.py` refuses to install or restore on a v2026.11.09
   install, whose own SaXAudio is three audio fixes newer than that tool's pinned commit (`--older-plugin`
   overrides). The leak fix that tool existed for is in the new base.
3. **Kit tests read the shared clone's source, and they pass on the new base.** Seven test files open files
   under `C:\gd\FFIX\Memoria` directly; the full-suite run on the landing branch had read the OLD clone. Run after
   the clone moved: 128 passed, none skipped. `test_the_shared_clone_cannot_deploy_by_itself` runs now (it
   skipped until the clone moved) and passes.
4. **Two kit tests read the install's data tables the old way; the kit itself was right.** Twenty test files
   over the table readers: 743 passed before the install moved, 741 after. Both failures were the tests' own
   decoding (an `Items.csv` read without its table name, so the new legend's cell-less `UseCondition` shifted
   every character column; an element cell compared with the mask `4` where the new file writes `Thunder(2)`).
   The kit's emitted rows were checked cell by cell and are correct in the new shape. Both tests read either
   shape now. A wider batch of 26 content-building test files then passed 1,183 with no failure.
5. **The old shared clone was exactly the recorded stack.** All 128 files equal `dwix-stack`: 124 byte for byte,
   three by line endings only, one by a UTF-8 BOM. Nothing in flight was lost.
6. **`ZstdSharp.dll` is a dead entry in upstream's list.** No binary the build produces names it (the launcher's
   SharpCompress 0.48.1 does not reference it). `Memoria.SteamFix.exe` still builds to `Launcher/net48/`; the
   install keeps the one it had.
7. **The live install runs with co-op enabled as host** (the owner's `Memoria.ini`), so the suite also exercised
   the leader guard and the transition intents there; the game copies had that section parked.

Still to do, in order:

1. ~~The move~~ done 2026-12-02.
2. A human launch, and the two-PC co-op proofs: nobody has played this engine, and no bench stands in for a second
   machine and a real network. Upstream's own changes (sound, pacing, menus, summons, movies) are what no bench
   looked at.
3. ~~Teach the kit the new opcodes and expression functions~~ done 2026-12-03, offline (see "The script
   additions" above; no script using them has run in a game). ~~The new `.eb` container version that work
   found~~ done 2026-12-03, offline (`studies/eb-container/PLAN.md`; no file in that layout has been loaded by
   a game). Still open here: the release notes' other format changes (gap 8).
4. A new engine bundle and a release (confirm-first, separate): the published bundle is still the old base's, and
   a bundle cut from this install only fits a Memoria v2026.11.09 game.

## Known gaps

1. **Bench-proven on a narrow slice, never played** (see "The benches"). Upstream rewrote `.eb` loading (`StartEvents()` takes no bytes; entries are merged per file) and the
   party/UID mapping (`player_link`, `SetupPartyUID`, sysvar 5). Forks, co-op dress and the 13th character sit on both.
   Sysvar 5 was not added: its return value changed (see "The system-variable selector" above).
2. **Silent breaks exist that a compiler cannot see.** Two were found by reading and are fixed in the port commit: the
   lighting rows became classes (`default(DMSMapChar)` is null), and light colours are pre-shifted at read (our ghost tint
   would have shifted twice). Expect more of this class.
3. **One port is a guess.** The world fingerprint hashed the merged script bytes (`map.evtPtr`, now gone); it hashes the
   entries end to end instead. Two peers stay comparable only if both run this engine.
4. **`s32`'s SPS offset hunk is dropped**, not ported: check whether a fork still needs its donor's SPS offsets.
5. **New hardcoded field gates are unwrapped**: Cleyra 1060 (four sites), `MainMenuUI` 2207, and two helpers that hide a
   field-id check (`IsBlankInField3009`, `IsActuallyTalkable`).
6. ~~Toolchain~~ installed; see "Building on this base". The launcher tests upstream's workflow runs were NOT run.
7. ~~`tools/build_memoria.py` assumes the old deploy~~ rewritten on the landing branch and run for real on the live
   install at the move (see "The landing branch"). What it replaced: upstream moved the deploy out of the three projects it guards and
   into two solution-level targets that copy far more (the whole `Output` tree), so the backup gate, the no-deploy
   tripwire and the post-deploy hash check need a redesign around `CI=true`. `s45`'s deploy gate goes too.
   `full_build.py` is the working model for the no-deploy half.
8. **Kit-side breaks on stock v2026.11.09, independent of this rebase: FIXED in the kit, not yet seen in a game.**
   - Ten of the 42 stock tables were reshaped (`csv_census.py`): renamed legend columns, grouped legends, one legend
     name with no cell behind it (`UseCondition`), and element / status cells turned from bitmasks into index lists.
     `ff9mapkit/csvlegend.py` reads either shape; the five readers go through it. `table_oracle.py` reads the real old
     and new tables through the kit: all 255 items and all 192 actions decode identically. Run with `--break` it shows
     what the kit did before: 246 of 255 items wrong, every action missing five columns.
   - Seven `BattlePatch.txt` fields changed from a bitmask to a set (the five enemy element fields, the enemy
     `Category`, an attack's `Elements`). `battlepatch.py` now has two dialects and `memoria.battlepatch_dialect`
     picks one from the install's engine DLL. The newer engine cannot be told an EMPTY set, so that is a build error.
   - **Checked against the engine's own parsers (`engine_parser_oracle.py`), not in a running stock game.** It loads
     a built `Assembly-CSharp.dll` and feeds the kit's output to `ElementSet.TryParse`, `EnemyCategorySet.TryParse`
     and `BattleStatusEntry.ParseElementList`: all 765 strings (every non-empty mask, three shapes) come back as the
     mask the kit meant, in the engine's own bit values. With `--break` (the bare number the kit wrote before) the
     same parser gets 0 of 255 right: a `1` reads as Ice. The DLL is the rebased build, and that is stock for this
     code: `git log rel-hotfix..rebased` is empty for the table readers, both set types and the string parser.
   - **Why not a stock game copy:** unmodified Memoria has no harness agent to drive it, and an FF9 started outside
     Steam without our armed patch asks Steam to relaunch, which starts the REAL install.
   - **Not run through the engine:** the status list cells, and whole table rows under the renamed legends (the
     kit's READ side of those is proven by `table_oracle.py`; its WRITE side for them is not).
   - **Nothing deployed needs a rebuild for this:** no `BattlePatch.txt` in the live mod folders sets an element or
     category field today. Any mod that does is specific to one engine generation and must be rebuilt at the landing.
   - Not looked at: the other consumers the release notes name (`.seq` `ShiftWorld` in degrees, `[TXID=n]` in `.mes`,
     the custom-texture cache and hot reload).
9. **The Steam fix tool builds to `Output/Launcher/net48/`**, but the deploy list expects it in `Output/Launcher/`. Not
   checked: whether upstream's own release build has the same gap, or packs it another way.
10. **`Output` holds two runtimes' files under the same names** (found at the move; "What the move found", 1). The
    guards cover our own deploy and our own full build. A bare upstream build, and the patcher it packs, are not
    covered: anything cut from `Output` for other people needs the same check first.
11. **The published engine bundle is still the old base's.** A bundle or installer cut from this install fits only
    a game on Memoria v2026.11.09, and `ENGINE.md` already tells users to install that release first.

## Next, in order

1. ~~Kit-side compatibility fixes (gap 8)~~ done in code; the in-game check on a stock v2026.11.09 install rides
   with step 3.
2. ~~Install the toolchain; build the full solution, native projects included, without the shim~~ done.
3. ~~Prove the rebased engine boots on a SEPARATE game copy~~ done (`engine_root.py`); an instance root CAN carry a
   different Memoria version end to end. The kit's in-game check on STOCK v2026.11.09 is still owed (this root runs
   OUR rebased engine, and its mods were built for the old one).
4. ~~The core suite, a fork A/B, a world-map A/B, the co-op pairing smoke and five co-op benches there~~ done, all
   equal to the current engine bar one height that is upstream's own change; the story-trace null pair matches row
   for row. Still owed (the pin moved without them, on the owner's call): owner playtests and the two-PC proofs (a
   real second machine and a real network, which no bench here stands in for). The kit's write side is checked against the
   engine's own parsers (gap 8).
5. ~~Land in one change~~ done 2026-12-02 ("The move, as it ran"): `memoria-patches/` regenerated, `BASE_COMMIT`
   bumped, `s91` retired, the port commit numbered, the build wrapper reworked, the shared clone and the install
   moved. Not done, and a separate confirm-first step: cutting a release.
