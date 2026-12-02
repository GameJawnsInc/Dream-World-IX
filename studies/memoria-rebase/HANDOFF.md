# Handoff: carrying out the move onto Memoria v2026.11.09

Written 2026-12-02 for a fresh session, after the owner said "Start the move" and then "wait" because the summon
session was busy. **The owner has approved the move.** Start once they say the summon session is finished, or once
you can see nothing else is building, testing or playing (checks below). Nothing of the move has run yet.

Read `PLAN.md` here first, especially "The landing branch" and "The move, step by step". This note adds the
exact state, the preconditions, and three things the plan does not say.

## Where things stand

| Thing | State |
|---|---|
| `claude/memoria-rebase-landing` | tip `8adbc10a`, 8 local commits, NOT merged, NOT pushed. Holds the new `memoria-patches/` (base `c716e1fa`, `s91` retired, port `s169-rebase-port-v2026.11.09`), the rewritten `tools/build_memoria.py`, the new `tools/deploy_memoria_full.py`, docs, `memoria.BASE_COMMIT` |
| master | `c1caa392` when this was written (it gained only the summon R5b merge `40f26d80` and study docs since the suite run; nothing engine-side, and the landing branch still merges with no conflict). Still the OLD pin `6b8bb2d5` |
| Full kit suite | PASSED on master `b268af58` + landing `8adbc10a` (18,494 passed, 32 skipped, 15 timing flakes all green alone). Master has gained only study docs since. Re-run if master gains a `memoria-patches/` change or an engine-side tool change before you merge (`git diff --stat b268af58 master -- memoria-patches tools ff9mapkit/ff9mapkit/memoria.py`) |
| Shared clone `C:\gd\FFIX\Memoria` | HEAD `6b8bb2d5`, the old stack applied as UNCOMMITTED working-tree changes (88 modified, 13 untracked + an untracked `backups/` folder of July DLLs and snapshots). Checked 2026-12-02 read-only: 128 of 128 stack files equal the old stack (one differs only by a UTF-8 BOM). No other session's in-flight edits. It does NOT have commit `c716e1fa` yet |
| Spike clone `C:\gd\FFIX\Memoria-spike` | branch `rebased` = `17323fe7`, tree `7c869a79121e`; tag `rel-hotfix` = `c716e1fa`; `Output/` holds a full build of `rebased` |
| Live install | untouched except field 6603 + `MessageFile 6603` in `FF9CustomMap-world` (revert: `tools/scroll_out/revert_deploy_6603.py`) |
| Game copies | `C:\gd\ff9-inst\rebased` and `rebased-guest` (own the rebased engine), `host` and `guest` (ordinary). Tear down ONLY with `engine_root.py teardown` / the instance tool, never a recursive delete |

## First: the nightly ledger is RED (owed before any master work)

The 2026-12-02 04:00 nightly on master `40f26d80` went `red`: 18,691 passed, **29 failed**, and the gate did NOT
re-run them alone (`rerun.skipped = over-cap`, more than 20). All 29 are the fake-game co-op / harness timing
family (`test_coop_world_battle`, `_walk`, `_walk_t2(_b)`, `_wait`, `_follow`, `test_coop_field_swap_timing_bench`,
`test_harness`, one `test_harness_netsync`), the same family that flaked 14-15 deep the two nights before. By the
brief's rule, triage it first: re-run each failed id ALONE on master (list in `.test-gate/latest.json`
`failed_ids`; serial, `py -m pytest -q -p no:cacheprovider <id>` from `ff9mapkit/` in the gate worktree or the
main repo). All green alone = load, no culprit; say so to the owner. Anything red alone: bisect the merges of
2026-12-01 (the summon R5b merge `40f26d80` is the only code merge since the last flaky night). The memoria-rebase
merges on master are study docs only and cannot cause these.

## Before starting: is the machine free?

All of these must hold. The clone and the install are shared by every session.

1. No FF9 process (`FF9.exe`, `FF9_Launcher.exe`, `Memoria.Launcher.exe`); the owner's own game counts.
2. No MSBuild / VBCSCompiler, and no live pytest (benchguard refuses benches anyway). No
   `C:\gd\Dream-World-IX\.test-gate\lock`. Not between 03:45 and 06:15 (the nightly gate runs at 04:00).
3. The shared clone still looks as above: `git -C C:\gd\FFIX\Memoria status --short | wc -l` about 101 plus
   `backups/`, HEAD `6b8bb2d5`. If its working tree changed, another session edited the engine: STOP and ask; the
   stack may need re-cutting (`recut.py`, then `land_patches.py`).
4. `git -C C:\gd\Dream-World-IX branch --show-current` says `master` and its status is clean.
5. Tell the owner a game window will open for the boot check (step 5), and do not open one while their game runs.

## The steps (the plan's six, with what it leaves out)

1. **Merge the landing branch** into master from the main repo: `git -C C:\gd\Dream-World-IX merge --no-ff
   claude/memoria-rebase-landing`. Do it right before step 2, not hours ahead: from this moment master's patches
   cannot build the engine other sessions run until step 2 is done.
2. **Move the shared clone.** First keep the old state whole, without `git stash` (the stash is shared):
   `git -C C:\gd\FFIX\Memoria diff --binary > <main repo>\backups\memoria-clone-oldstack-<ts>.patch`, and copy
   the 13 untracked stack files beside it. Then fetch the base from the spike clone (local, no network):
   `git -C C:\gd\FFIX\Memoria fetch C:\gd\FFIX\Memoria-spike rel-hotfix` then check out `c716e1fa` detached with
   a clean tree (`checkout --force`, and remove only the 13 untracked STACK files; leave `backups/` alone). Apply
   `memoria-patches/` in the replay tool's order with plain `git apply --binary` (order: `stack()` in
   `tools/memoria_stack_replay.py`, which skips `DEAD`). The clone has `core.autocrlf=true`, same as the clone the
   apply was verified on. **Check: the working tree must hash to `7c869a79121e`** (stage it in a temporary index,
   `GIT_INDEX_FILE=<tmp> git add -A -- . ':!backups' ':!Output' ...` then `write-tree`), or compare by content
   against `git -C C:\gd\FFIX\Memoria-spike archive rebased`. `land_patches.py --verify-only` proves the FILES
   are the stack, not that the clone holds them.
3. **Build.** ⚠ `studies/memoria-rebase/full_build.py` is HARDWIRED to the spike clone (`SPIKE`, branch `rebased`);
   it has no `--clone`. Either add one (it refuses unless the branch is `rebased`; relax that to "HEAD is
   `c716e1fa` plus the stack" for the shared clone), or build in the shared clone with the same flags by hand
   (`-p:CI=true -nr:false -p:UseSharedCompilation=false`, never a bare `Memoria.sln` build, which copies the whole
   `Output` tree over the live install). The shared clone's `References/` was set up for the old base: compare it
   with the spike's before building. Fallback if the build fights you: the spike's `Output/` is a full build of
   the identical tree; `deploy_memoria_full.py --clone C:\gd\FFIX\Memoria-spike` can install from it, and the
   shared clone only has to build for everyday `build_memoria.py` use afterwards.
4. **Move the install.** `py tools/deploy_memoria_full.py plan --game "C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX" --clone <clone>`,
   read it (last read-only plan: 10 new + 47 changed of 1,427; it names any locked file), then `apply` with the
   same arguments plus `--i-mean-the-live-install` and, if still absent, `--allow-missing Memoria.SteamFix.exe
   --allow-missing ZstdSharp.dll`. It prints the backup set and the restore line: write both into `PLAN.md`.
5. **Boot check, unattended.** `py tools/play.py --suite studies/test-harness/suites/core.toml` (the LIVE
   install; `--smoke` first if you want the short self-test); expect 15/15 as on the game copy. Then
   `py tools/build_memoria.py` once (a real build + deploy of the three engine DLLs: it refuses to deploy across
   engine generations, so it could not run before step 4) and check its sha verification passes. Its one skipped test, `test_the_shared_clone_cannot_deploy_by_itself`, should now run
   and pass: `py -m pytest -q ff9mapkit/tests/test_build_memoria.py` from `ff9mapkit/`.
6. **Afterwards:** update `PLAN.md`, the brief's §10 line ("pin MOVED"), and the memory note
   `project-ff9-memoria-rebase-spike-2026-11`; tell the owner a human launch is still owed (nobody has played
   this engine) and that the two-PC co-op proofs are still owed. Cutting a new engine bundle or a release is a
   separate, confirm-first step. Push nothing without asking.

**Way back** at any point after step 4: `py tools/deploy_memoria_full.py restore <backup set>`, then put the shared
clone back on `6b8bb2d5` and `git apply --binary` the saved old-stack patch plus the untracked files, then revert the
merge on master (`git revert -m 1 <merge>`).

## Traps met in this arc (each cost time once)

- Bash heredocs collapse backslashes; write Windows paths and `\r\n` with the Write tool or `chr()`.
- A relative `--gate-results=` path broke the first full-suite launch; anything run with another cwd needs absolute paths.
- The VS Installer needs the owner's UAC click and fails with 8006 while idle MSBuild workers live.
- Repeat a side of an A/B before believing a difference: the current engine once differed from itself.
- Never `play.py --instance` at an engine root; never `git stash`; always `--id` to `deploy_field.py`.
- NEVER open a PR to upstream `Albeoris/Memoria`.
