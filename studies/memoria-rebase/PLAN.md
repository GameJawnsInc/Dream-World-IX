# Rebasing the engine patch stack onto Memoria v2026.11.09

**Status:** the stack is re-cut, one commit per patch, onto the new base in a SEPARATE clone, and that tree compiles with
zero errors. **Nothing has run in-game. The pin has NOT moved**: `memoria-patches/`, `BASE_COMMIT`, the shared clone
`C:\gd\FFIX\Memoria` and the game install are all untouched.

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
- `build_shim.py` drops the two native project references so the C# compiles alone; `errs.py` counts build errors.

## Known gaps

1. **Not played.** Upstream rewrote `.eb` loading (`StartEvents()` takes no bytes; entries are merged per file) and the
   party/UID mapping (`player_link`, `SetupPartyUID`, sysvar 5). Forks, co-op dress and the 13th character sit on both.
2. **Silent breaks exist that a compiler cannot see.** Two were found by reading and are fixed in the port commit: the
   lighting rows became classes (`default(DMSMapChar)` is null), and light colours are pre-shifted at read (our ghost tint
   would have shifted twice). Expect more of this class.
3. **One port is a guess.** The world fingerprint hashed the merged script bytes (`map.evtPtr`, now gone); it hashes the
   entries end to end instead. Two peers stay comparable only if both run this engine.
4. **`s32`'s SPS offset hunk is dropped**, not ported: check whether a fork still needs its donor's SPS offsets.
5. **New hardcoded field gates are unwrapped**: Cleyra 1060 (four sites), `MainMenuUI` 2207, and two helpers that hide a
   field-id check (`IsBlankInField3009`, `IsActuallyTalkable`).
6. **Toolchain.** A real build needs a .NET 10 SDK (the SFX plugin project) and the MSVC v143 toolset (`SaXAudio.vcxproj`).
   Neither was installed when this was measured, hence the shim.
7. **`tools/build_memoria.py` assumes the old deploy.** Upstream moved the deploy out of the three projects it guards, so
   the backup gate, the no-deploy tripwire and the post-deploy hash check need a redesign. `s45`'s deploy gate goes too.
8. **Kit-side breaks on stock v2026.11.09, independent of this rebase: FIXED in the kit, not yet seen in a game.**
   - Ten of the 42 stock tables were reshaped (`csv_census.py`): renamed legend columns, grouped legends, one legend
     name with no cell behind it (`UseCondition`), and element / status cells turned from bitmasks into index lists.
     `ff9mapkit/csvlegend.py` reads either shape; the five readers go through it. `table_oracle.py` reads the real old
     and new tables through the kit: all 255 items and all 192 actions decode identically. Run with `--break` it shows
     what the kit did before: 246 of 255 items wrong, every action missing five columns.
   - Seven `BattlePatch.txt` fields changed from a bitmask to a set (the five enemy element fields, the enemy
     `Category`, an attack's `Elements`). `battlepatch.py` now has two dialects and `memoria.battlepatch_dialect`
     picks one from the install's engine DLL. The newer engine cannot be told an EMPTY set, so that is a build error.
   - **Still open:** an in-game check on a stock v2026.11.09 install. Not looked at: the other consumers the release
     notes name (`.seq` `ShiftWorld` in degrees, `[TXID=n]` in `.mes`, the custom-texture cache and hot reload).

## Next, in order

1. ~~Kit-side compatibility fixes (gap 8)~~ done in code; the in-game check on a stock v2026.11.09 install rides
   with step 3.
2. Install the toolchain; build the full solution, native projects included, without the shim.
3. Prove the rebased engine on a SEPARATE game copy (`tools/harness/instance.py`) so the shared install keeps working for
   every other session. Unverified: that an instance root can carry a different Memoria version end to end.
4. Re-run the harness-proven benches there; then owner playtests and the two-PC co-op proofs.
5. Land in one change: regenerate `memoria-patches/` from `rebased`, bump `BASE_COMMIT`, retire `s91`, name the port
   commit as a numbered patch, rework the build wrapper, move the shared clone and the install, cut a release.
