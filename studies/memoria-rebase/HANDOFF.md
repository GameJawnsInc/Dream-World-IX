# Handoff: the move onto Memoria v2026.11.09 (CLOSED: it ran on 2026-12-02)

This note handed the approved move to a fresh session. That session ran it the same night. Nothing here is owed
any more; the record is in `PLAN.md`:

- **"The move, as it ran"**: every step with its result, the three backup sets, and the way back.
- **"What the move found"**: seven findings, among them a build hazard the handoff did not know about (the
  patcher's build overwrites an engine reference in `Output`) and the guards added for it.

## What is still owed after the move

1. **A human launch.** Nobody has played this engine. Every bench compares it with the old one on what the bench
   looks at; upstream's own changes (sound, pacing, menus, summons, movies) are what no bench looked at.
2. **The two-PC co-op proofs**: a real second machine and a real network.
3. Teaching the kit the four new script opcodes and three expression functions, and reading the rest of the
   release notes' format changes (`PLAN.md`, gap 8).
4. A new engine bundle and a release. Separate, and confirm-first: the published bundle is still the old base's.

## If something is wrong with the moved engine

The way back is three commands, written out in `PLAN.md` under "The move, as it ran". Do the install first, then
the clone, then revert the merge on master. Do NOT restore an engine DLL set from `backups/` that predates the
move onto the moved install: those are old-base DLLs, and the restore tools refuse them for that reason.

## Traps worth keeping from this arc

- A bare `Memoria.sln` build copies the whole `Output` tree over the live install. Build the engine with
  `py tools/build_memoria.py`, and the whole solution only with `studies/memoria-rebase/full_build.py`.
- `Output` is also the self-contained patcher's output folder, so a solution build leaves modern-.NET stubs under
  engine reference names there. `full_build.py` puts them back; `deploy_memoria_full.py` refuses one.
- Bash heredocs collapse backslashes; write Windows paths with the Write tool.
- Repeat a side of an A/B before believing a difference. At the move the core suite's `flee_check` failed once
  on the live install: its roll is 2 percent a second against a party that dies in about 49 seconds, and it
  passed three of four repeats. The scenario now slows the fight while it holds, and the runner can leave the
  Game Over screen that a lost fight ends on (`PLAN.md`, "The move, as it ran").
- The VS Installer needs the owner's UAC click and fails with 8006 while idle MSBuild workers live.
- Never `play.py --instance` at an engine root; never `git stash`; always `--id` to `deploy_field.py`.
- NEVER open a PR to upstream `Albeoris/Memoria`.
