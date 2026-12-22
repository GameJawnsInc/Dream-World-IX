# The nightly test gate — full-suite runs on master, off the critical path

The full `ff9mapkit` pytest suite took ~45 min serial when the gate was built. By 2026-11 it took
**3.5 h at `-n 6`**, most of it a scheduling tail; `--dist worksteal` is predicted to bring it to
about 2 h (see "The time budget"). It degrades further when several
sessions run it concurrently (every install-gated test re-reads the same shared
`StreamingAssets/p0data*.bin` bundles; the OS file cache thrashes — see memory
`project-ff9-test-suite-perf`). The gate replaces "every session tails itself with a full run" with:

- **Sessions run only their domain's test files** before merging to master (seconds–minutes).
- **The full suite runs once per night, on master, alone** — in a dedicated pre-provisioned
  worktree, with a lockfile so two full runs can never overlap.
- **Sessions read the result** from a small JSON ledger instead of re-running anything.
- **Exception:** a diff touching the byte-level fork/graft/content core (the ~15 install-gated
  test files listed in `project-ff9-test-suite-perf`) runs the full suite itself *pre*-merge —
  that is the code where a green subset means the least.

A red morning ledger means one of yesterday's merges broke something: each was a small branch
that already passed its targeted tests, so bisect with the relevant subset. The gate re-runs each
failure alone before it writes that verdict, so a test that only lost a timing race under the
suite's load does not make the night red (see "A failure is re-run alone before the verdict").

## Moving parts

| Piece | Where | What |
|---|---|---|
| Runner | `tools/nightly_gate.py` | the whole gate: worktree mgmt, provisioning, lock, run, ledger |
| Results plugin | `tools/gate_plugin/ff9_gate_results.py` | writes each test's outcome as it finishes, so a killed run still names its failures |
| Gate worktree | `C:\gd\ff9-test-gate` | detached checkout, re-pointed at `master` every run; provisioned once and kept |
| State dir | `C:\gd\Dream-World-IX\.test-gate\` (gitignored) | `lock` · `ledger.jsonl` (history) · `latest.json` (read this) · `runs/*.log` · `runs/*.rerun.log` (the alone re-runs) · `runs/*.results.jsonl` (newest 30 kept) |
| Scheduled task | Task Scheduler: **"FF9 nightly test gate"** | fires **04:00 local time** all year (the trigger has no UTC offset, so daylight saving does not move it), after the **"JawnRPG nightly"** at 03:00, which runs under an hour. Wakes the machine, skips overlaps, **4 h limit** |

The gate worktree lives **outside** `.claude\worktrees\` on purpose — it is infrastructure, not an
agent session, and must never be pruned with them. It stays permanently provisioned (templates +
fixtures + `.ff9mapkit-cache` are gitignored, so `checkout --force` never touches them), which is
what defuses the **worktree skip-trap** (a fresh worktree silently fails to collect ~479 byte-level
tests and reports green anyway). Belt-and-braces, the runner also **aborts as `collect-short`** if
fewer tests collect than the floor — which **self-ratchets to 98% of the last full green run's own
collection** (the static `--collect-floor`, default 6500, is only the bootstrap; the old fixed floor
rotted as the suite grew until it admitted a drop 4× the trap it was built for). A collection that
exits non-zero (an import-broken module) aborts as **`collect-error`** — the count alone would clear
the floor while part of the suite silently isn't in it.

## Reading results

`C:\gd\Dream-World-IX\.test-gate\latest.json`:

```json
{
  "timestamp": "2026-08-04T04:41:12",
  "result": "green",            // green | flaky | red | error | timeout | collect-short | collect-error | skip-long | lint-up
  "mode": "full",
  "sha": "8cbc39e6",            // the master commit that was tested
  "collected": 6947,
  "ruff_f": 109, "ruff_f_baseline": 109,   // pyflakes findings in the package: a RATCHET (only an increase is a verdict)
  "workers": 6,
  "dist": "worksteal",          // the xdist scheduler (--dist; absent on rows before 2026-11-09, which ran xdist's `load`)
  "passed": 6947, "skipped": 15,   // with "failed" / "error": the SUITE's own counts, as pytest printed them
  "failed_ids": ["ff9mapkit/tests/test_x.py::test_y"],   // failed in the suite and did NOT pass re-run alone; error_ids for setup/teardown errors
  "flaky_ids": ["ff9mapkit/tests/test_z.py::test_w"],    // failed in the suite, PASSED re-run alone
  "flaky_count": 1,             // how many (the hook reads this); absent when there was no re-run
  "rerun": {"ran": 2, "passed_alone": 1, "failed_again": 1, "timed_out": 0, "not_run": 0, "seconds": 71.3},
                                // or {"skipped": "over-cap" | "no-time" | "no-names" | "error", ...}: no re-run, the night stays red
  "completed": 6962,            // tests that reached an outcome (the results log's count)
  "suite_collected": 6962,      // tests the suite's own session collected; less "completed" = tests that never ran
  "slowest_files": [["ff9mapkit/tests/test_harness_netsync.py", 9123.4], ...],   // setup+call seconds, top 10
  "worker_busy_s": {"gw0": 10210, "gw1": 9874, ...},     // per-worker seconds: a wide spread is a scheduling tail
  "duration_s": 1130.4,
  "log": "...runs\\<ts>.log",   // the gate's own narration
  "suite_log": "...runs\\<ts>.pytest.log",  // full pytest output, incl. --durations=25 profiling and every first-pass traceback
  "rerun_log": "...runs\\<ts>.rerun.log",   // the alone re-runs' output, one "=== alone: <id>" block each
  "results_log": "...runs\\<ts>.results.jsonl"  // one JSON line per finished test (see below)
}
```

| `result` | Means | Triage owed |
|---|---|---|
| `green` | every test passed in the full run | no |
| `flaky` | some tests failed in the full run and **every one passed when re-run alone** | no |
| `red` | at least one failure did not pass alone, or the failures were not re-run (`rerun.skipped`) | **yes** |
| anything else | the suite did not finish, did not collect, or tripped the skip ceiling or the lint ratchet | **yes** |

A `timeout` row also carries `timeout_min`, `finished: false`, and the counts and ids of everything that
finished before the kill.

**`latest.json` is a VERDICT file: only a FULL run writes it.** A `--smoke` or narrowed
(`--pytest-args`) run appends to `ledger.jsonl` only — the 2026-08-05 incident (a narrowed
verification run flipped `latest.json` to `skip-long`, restored by hand) is why. So `latest.json`
always answers "what did the whole suite last say", never "what did somebody's subset say".

`ledger.jsonl` is the same shape, one line per run, append-only — grep it for trends. For profiling,
read the ledger row's `slowest_files` and `worker_busy_s` first, then the run's `*.results.jsonl`
(every test's setup+call time). The `--durations=25` block at the end of each `*.pytest.log` shows
only the 25 slowest tests, about 14% of the work on 2026-11-03, and a killed run never prints it.

## A killed run still names its failures

A killed pytest never prints its summary, so the 2026-11-07 and 11-08 timeouts left 5 and 73 `F`
marks in their progress lines and not one name. The suite command now loads
`tools/gate_plugin/ff9_gate_results.py` (`-p ff9_gate_results --gate-results=<runs>\<ts>.results.jsonl`,
with that directory on `PYTHONPATH`). The xdist **controller** writes one JSON line per finished test
and flushes each one. On a timeout the gate reads that file and writes the counts, `failed_ids` and
`error_ids` into the ledger row. A complete run gets the same names, with pytest's summary line still
the authority for the counts, and falls back to the `FAILED`/`ERROR` lines of the short summary if the
results log is missing.

- **The `=` is load-bearing.** Always pass `--gate-results=PATH` as one token, never as two tokens.
  An xdist worker sizes its rootdir before the plugin registers the option, so it reads a separate
  value as a positional path. The worker's rootdir then becomes the common ancestor of the tests and
  the log, which for the nightly is `C:\gd`. The first forced-kill run through `main()` caught this:
  the workers stalled in collection and 0 tests ran in 45 s. `test_nightly_gate.py` pins both the
  token shape and the worker's rootdir.
- **A timeout kills the whole tree** with `taskkill /T /F`. `Popen.kill` killed only the `py` launcher.
  On 2026-11-08 the xdist workers kept writing the suite log for three more minutes and kept tripping
  benchguard.
- **The kill writes rows of its own, and a `timeout` row does not read them.** `taskkill /T` takes the
  xdist workers before the controller. A controller that outlives its worker by a few milliseconds sees
  a crashed worker and records the test it was only *running* as failed: a `???` row for a test that
  had not failed (measured 2026-11-28: the row lands 60 ms after the worker dies). So the gate notes the
  results log's size when the timeout expires, before it kills anything, and reads a killed run's names
  only up to there. Without that a killed night could name up to one innocent test per worker. The race
  redded the gate's own kill test about once in ten runs, and once in the 11-10 nightly;
  `test_nightly_gate.py` now forces it (kills the hung worker alone, waits for the crash row) and checks
  the cut leaves that row out.
- Proven 2026-11-08: a narrowed run on a stub suite with `--timeout-min 0.75` was killed and its ledger
  row named the one failure and the one setup error (`finished: false`). Do the same to re-check:
  `--pytest-args "<stub dir>/test_x.py --dist loadfile" --workers 2 --timeout-min 0.75`. A narrowed row
  writes `ledger.jsonl` only.

## A failure is re-run alone before the verdict

The paced stand-in tests race real-time waits, and under the suite's own `-n 6` load a few lose each
night. From 11-10 to 11-20 the gate ran one sha eleven times and a different 3 to 9 tests failed each
night. Each triage re-ran the failures alone by hand and watched them pass (the 11-09, 11-27 and 11-28
notes under "What else the numbers say"). A ledger that is red every morning stops carrying
information, so the gate now does that re-run itself.

When the suite ends with failures or setup errors (pytest exit code 1), the gate runs each failed id
again on its own: one pytest process per node id, serial, no xdist, from `ff9mapkit/` in the gate
worktree. It is the command a triage types, `py -m pytest -q -p no:cacheprovider <node id>`. Then it
writes the verdict:

| After the re-run | `result` | The row |
|---|---|---|
| Any id did not pass alone | `red` | that id stays in `failed_ids` / `error_ids`; the ids that passed alone are in `flaky_ids` |
| Every id passed alone | `flaky` | `flaky_ids` names them all; `failed_ids` / `error_ids` are absent |

- **`flaky` is not `red`.** It does not trip the triage rule, and the hook prints one line with the
  count instead of the banner. It is not `green` either: the suite did not pass as run, and the names
  stay in the row.
- **Passed alone means one test ran and it passed.** Exit code 0, and a summary line that reads exactly
  `1 passed`. A test that skips alone has not passed. A re-run that hangs is killed with its whole
  process tree at its cap and stays failed.
- **Only a test node is re-run.** A collection error names a file, and the gate does not run a whole
  file to forgive it. That id stays in `error_ids`. A class that failed to collect has an id that
  selects the whole class; several passes there are not one, so it is not forgiven either.
- **The suite must have run whole.** xdist stops a session after (workers × 4) worker deaths and still
  exits with code 1, and the tests it had not handed out never run. They have no row and no name. So
  a night is `flaky` only if every collected test reached an outcome (`completed` = `suite_collected`).
  If not, the night stays red and `rerun.never_ran` says how many tests did not run.
- **`failed` and `error` stay the suite's own counts**, as pytest printed them for the full run. The
  first-pass tracebacks stay in `suite_log`. The alone runs write `rerun_log`.
- **A flaky night is a baseline.** The collect floor and the lint ratchet take their baseline from the
  last full run that was `green` or `flaky`, and the skip ceiling and the lint ratchet judge a flaky
  night as they judge a green one. A flaky night ran the whole collection. A baseline that moved only
  on plain green had not moved since 11-01: on 11-28 the floor was 15,133 against 17,787 collected, 85%.
- **Caps keep a broken night red, and quick.** There is no re-run, and `rerun.skipped` says why, when:
  - `over-cap`: more than 20 ids failed (`RERUN_MAX_IDS`). The flake nights of 11-09 to 11-28 had 3 to
    11; the 11-08 night that died red had 73.
  - `no-time`: the suite left under a minute of its cap. The re-run gets 30 minutes
    (`RERUN_BUDGET_MIN`) or what the suite left of `--timeout-min`, whichever is less, so the whole run
    still fits the task limit ("The time budget"). One id gets at most 15 minutes (`RERUN_PER_ID_MIN`).
    An id the budget ran out on stays failed (`rerun.not_run`).
  - `no-names`: the suite failed and no failure has a name, so there is nothing to re-run.
  - `error`: the re-run itself broke (`rerun.why`). The row is what the first pass wrote.

  A failure that pytest counted and no list names keeps the night red as well (`rerun.unnamed`).
- **A killed suite gets no re-run.** A `timeout` row is as before. So is an `error` row (pytest exit
  code 2 or more).
- **What passing alone cannot tell you.** A test that fails only after a certain neighbour (an order
  dependence) also passes alone, so it reads as flaky. An id that is in `flaky_ids` most nights is a
  bug in that test: widen its bound or fix its isolation. To count them over the full runs:

  ```bash
  py -c "import json,collections as c;n=c.Counter(i for l in open(r'C:\gd\Dream-World-IX\.test-gate\ledger.jsonl',encoding='utf-8') if l.strip().endswith('}') for r in [json.loads(l)] if r.get('mode')=='full' for i in r.get('flaky_ids',[]));print(*n.most_common(15),sep='\n')"
  ```
- Proven 2026-11-28 with three narrowed runs on stub suites (rows in `ledger.jsonl`, `mode: narrowed`).
  A suite whose two failures pass alone read `flaky`, with both in `flaky_ids`. The same suite plus one
  test that always fails read `red`, with that one id in `failed_ids` and the other two in `flaky_ids`.
  A suite with a hanging test at `--timeout-min 0.75` read `timeout`, with its failure and its setup
  error named and no re-run. With the re-run call removed from `main()`, the first suite read `red`.
  To re-check: a stub test that fails in a crowd and passes alone is
  `assert len(request.session.items) == 1`; run it with
  `--pytest-args "<stub dir>/test_x.py" --workers 2` (forward slashes in the path).

## The time budget

Task Scheduler kills the task at its **4 h** `ExecutionTimeLimit`. That kill skips `main()`'s
`finally`, so the night leaves **no ledger row at all**. The suite cap therefore lives inside it:
`DEFAULT_TIMEOUT_MIN` (225) + `PRESUITE_BUDGET_MIN` (15) ≤ `TASK_LIMIT_MIN` (240), and a test pins
this. `--register-task` reads the same constant. To raise the cap, raise `TASK_LIMIT_MIN` too, merge,
and re-register. A run started by hand is not under the limit; the gate warns when the two disagree.

**The alone re-run is paid out of the suite's cap, not on top of it.** Its budget is 30 minutes or
what the suite left of `--timeout-min`, whichever is less (`rerun_budget_s`; a test pins it). The
11-28 suite took 142 of its 225 minutes, so the re-run had its full 30; that night's five flaky ids
take about 350 s alone. A suite that runs to its cap leaves no re-run and stays red.

**Why 225, from the ledger (all `-n 6`):**

| Night | Collected | Wall |
|---|---|---|
| 10-08 … 10-19 | 11.6k–13.1k | 2,168–2,842 s |
| 10-24 | 14,275 | 7,097 s |
| 11-03 | 15,628 | 10,003 s |
| 11-07 | 16,302 | killed at 98% at the 180 cap, so it needed ~184 min |
| 11-08 | 16,535 | killed at 87% with 73 `F` marks (a red-heavy night runs longer) |
| 11-09 | 16,729 | 12,425 s suite, complete: the first night with a results log (below) |

Collection grew 26% from 10-15 to 11-03 while wall time grew 4.4×. The new tests cost far more than the
old ones: the co-op stand-in families (`test_harness_netsync.py`, `test_coop_*.py`) run 150–550 s each.
Since 10-24 wall time has grown about 250–290 s a night. 225 was set as a stopgap, the most the 4 h
task allows. **The scheduler change below is the structural fix.**

**The overrun was the scheduler, not the work (2026-11-09).** The first complete results log:

| | |
|---|---|
| Total setup + call time | 41,315 worker-s, so a perfect `-n 6` split is 6,886 s |
| `worker_busy_s` | gw4 **12,397**; gw1 7,074; gw3 6,714; gw0 5,060; gw5 5,035; gw2 5,033 |
| Suite wall | 12,425 s, which is gw4 |

xdist's default `--dist load` refills a worker with up to (pending ÷ workers ÷ 2) **consecutive** tests
and never takes them back (`xdist/scheduler/load.py`, `check_schedule`). The co-op files sort next to
each other, so gw4 got `test_coop_world_{battle,follow,wait,walk}` as one block: 497 tests, ~12,250 s.
The other five workers sat idle for the last 1.5–2 h. **The gate now runs `--dist worksteal`**
(`DEFAULT_DIST`, `--dist` to override; recorded in the row as `dist`). Under it, an idle worker takes
half the busiest worker's queue.

- **Replayed, and the replay is calibrated.** A port of xdist 3.8's `load` and `worksteal` schedulers
  fed that night's per-test times. Its `load` replay reproduces every worker's busy time within 4 s.
  The same tests under `worksteal` finish in **6,989 s against 12,397 s** (−44%, about 1 h 30 min).
- **Measured on the paced families.** A narrowed run took every 4th test of the paced families (1,070
  tests) at `-n 6` with worksteal. The six workers were busy 1,380–1,484 s, against the 2.5× spread
  above. Per-test times matched the nightly's (ratio 0.98), so spreading the paced tests across all
  six workers costs them nothing.
- Any scheduler that splits a module can run a test without its predecessor. One such order bug
  surfaced: `test_coop_tab.py::test_start_hosting_after_the_cli_cure_keeps_the_fresh_code` fails alone
  and passes only after `test_no_bare_background_sheet_on_any_widget`. If it reds a night, it is that
  bug, not a regression.

**What else the numbers say:**

- **Contention is not what drives the overruns.** Measured alone on 2026-11-08, the s139 stand-in leg
  took 497 s against 533 s in the 11-03 gate, about 7%. Night-to-night variance is real, though: 10-28
  ran 5,394 s while its neighbours ran 7,993 and 8,685. The window is now 03:00 to about 06:47. The
  gate holds its lock that whole time, so benches started before then are refused.
- **The two slowest tests are a test-hygiene bug, not slow tests.**
  `test_workspace_encounters.py::test_the_help_badge_keeps_its_glyph_at_150` takes 0.22 s alone and
  took 878 s in the gate. `test_the_library_sidebar_never_scrolls_sideways_under_the_app_sheet` takes
  0.14 s alone and took 740 s. Both call `QApplication.setStyleSheet` app-wide, which repolishes every
  widget that earlier GUI tests left alive in that xdist worker. Fix the test or its cleanup (a Workspace
  task). A slice does not help, because each worker still accumulates its share of leaked widgets.
- **No higher-`-n` slice for the paced families: measured, no-go (2026-11-09).** The paced families are
  every file that runs a real-time fake game, not only `test_harness_netsync.py` + `test_coop_*.py`
  (23,289 s, 56% of the night). `test_harness.py`, `test_world_coop_harness.py` and
  `test_world_diorama_harness.py` are paced too, and with them the families are 34,666 s, **84%**. The
  rest of the suite needs only ~1,360 s of wall at `-n 6`. The "0.47 cpu-s per wall-s, half sleep"
  figure counted one process, not the children each stand-in spawns. The machine-wide counter
  (`typeperf \Processor(_Total)`) tells a different story. Two narrowed worksteal runs of the same
  every-4th-test subset (1,070 tests):

  | | `-n 6` | `-n 12` |
  |---|---|---|
  | Wall | 1,514 s | 1,104 s (−27%) |
  | Per-test time | — | ×1.37 (heavy-test median ×1.43) |
  | CPU, mean / p90 (6 cores, 12 threads) | 75% / 87% | 93% / 100% |
  | Failures | 1 (the `test_coop_tab` order bug) | 7: that bug + **6 timing flakes** |

  The paced tests are not half asleep: six of them already hold the box at 75%, and twelve saturate
  it. Replayed for the whole night, a `-n 12` paced slice after a `-n 6` rest would save ~25 min over
  worksteal alone. It would cost ~24 timing flakes a night (6 in a quarter-sample), and a ledger that
  is red every morning defeats the gate. `-n 8` was not measured: `-n 6` already peaks at 87%, so it
  would sit at the same knee. Re-open this only if worksteal nights near the cap again, and measure the
  knee then (`-n 7`, `-n 8`, the same subset method).
- **The 11-09 reds were load flakes plus one deployed-state red.** All 11 were re-run alone on clean
  master. Ten passed, all paced timing tests: `test_coop_world_battle` ×4, `test_harness` ×3,
  `test_coop_world_walk_t2`, `_t2_b`, and one `test_harness_netsync` test. The eleventh,
  `test_worldview3d.py::test_gpu_matches_the_committed_bench_cameras`, read 0 tris: it reads Path D's
  disc-9 bench from the install, and `FF9CustomMap-world` has held only `Disc1` and `Disc4` since
  11-08 16:00.
- **The 11-10 to 11-20 reds were load flakes too, with no merge to blame.** All 11 nights ran the same
  sha (`ea72ef8b`) and a different set went red each night, so no merge could be the cause. Triaged
  11-27 on clean master `2c845c38`. The 11-20 ledger's 3 reds and the 3 other co-op reds from a full run
  that day were re-run alone, and 22 of 23 runs passed. The one red was `test_a_cold_return_at_the_spawn_still_reds_place`'s camera row, read
  0.048 deg against a 0.05 tolerance. The only test red every night, `test_s166t2_the_duo_walks_on_distance_*`,
  passes alone. Under load its walk stops at 20.8-24.8 u, which clears the row's own floor of 20 but misses
  the test's tighter "stops at 25" bound. The scheduled task was found **Disabled** after its 11-20 run, so
  `latest.json` stays red and stale until it is re-enabled.
- **The 11-28 reds were one stale generated file plus five load flakes.** The first run since 11-20 covered 24
  merges (`ea72ef8b`..`7452552d`). `test_tutorial_system.py::test_form_inventory_is_fresh_against_the_live_specs`
  was real: `editor/forms.py` gained the footstep fields (`1365f57a`) and the `[[surface]]` form (`0700489c`), and
  neither merge re-ran `py docsite/uiharvest.py`. Regenerated in `480bf218`. **A change to `forms.py` re-runs the
  harvester before it merges**; no domain test file catches it, only the docsite one. The other five each passed
  alone 3 of 3 on `7452552d` in the gate worktree: the two `test_s166b_w3b_a_role_flip_*` cases (a 10 s landing wait
  on a test that takes 8.5 s alone; also red on 11-09, 11-10 and 11-15), `test_s166t2_roam_old_on_a0b_and_the_seam_fault`,
  `test_o4_drive_paced_policy_lands_in_its_band` (raw 78 against a band floor of 79) and
  `test_music_is_judged_on_the_sound_instances_through_each_legs_own_call_site[held]`.
- **The 12-02 reds were load flakes, with no merge to blame.** 29 failed on `40f26d80` (the summon R5b merge) and
  the gate did not re-run them (`rerun.skipped` over-cap, more than 20). Each was re-run alone, serially, on
  `40f26d80` in the gate worktree: 29 of 29 passed (7 s to 353 s each). All are the paced co-op / harness family
  (`test_coop_world_battle`, `_walk`, `_walk_t2(_b)`, `_wait`, `_follow`, `test_coop_field_swap_timing_bench`,
  `test_harness`, one `test_harness_netsync`) that went red 14-15 deep the two nights before. R5b's merge
  brought only `summons/view/` and `cli.py`'s summon-view verbs, and no failing test file imports `summons`.

**On red — whose job is the fix?** The gate only detects; the responsibility rule is
**first-reader triages**: the first session of the day that reads a red ledger must triage
*before doing anything else on master* — triage is not optional and not deferrable to "someone
else," because a red that everyone skips silently becomes the ambient state.

A **`flaky`** ledger asks nothing of the first reader: every failure passed when the gate re-ran it
alone. Triage starts at `red` (and at every other non-green result).

1. Read `failed_ids` / `error_ids` in the row. On a `red` row the gate has already re-run each of them
   alone on the same commit, and they did not pass, so they are not load flakes. Leave `flaky_ids`
   alone: those passed. If the row has `rerun.skipped` there was no re-run (too many failures, or no
   time left), so re-run the failing test on clean master yourself first. A test that fails alone
   with no local changes → suspect *deployed-state* preconditions (the shared mod folders another
   session wiped; see `project-ff9-test-suite-perf` §DEPLOYED-STATE) before suspecting any merge.
2. Genuinely red → bisect yesterday's merges with the failing file only (each was a small branch
   that already passed its targeted tests — this is minutes, not hours).
3. Culprit found → **fix it if small or in your domain; otherwise REVERT the culprit merge on
   master and report** (failing test, culprit, revert noted) so the human routes the re-land to a
   domain session. Revert-first because master is shared: every hour it stays red, other sessions
   build on a broken base and the next nightly can't tell old red from new red.

The sessions that *caused* a red are usually closed by morning — sessions are ephemeral, so
author-pays degenerates to "the human points a session at it." First-reader-triages is the rule
that keeps red from being nobody's problem.

## Merge-time enforcement — the post-merge hook

CLAUDE.md telling sessions to read the ledger is advisory; the hook makes it automatic at the one
moment it matters. `.git/hooks/post-merge` in the **main repo** prints the gate state after every
merge **into master** (a one-liner when green; a one-liner naming the count when `flaky`; a loud
multi-line banner for every other result, which says whether the gate re-ran the failures alone
and how many passed) — the text
lands in the merging session's command output, so no session can merge without seeing it. Hooks
live in the shared `.git`, so every worktree and account inherits it with zero per-session setup.
It is warning-only by design: a fast-forward merge (the common case here) fires no blockable hook,
and post-merge cannot abort — but for agent sessions, pushed text at merge time is effectively
binding, because the protocol instruction arrives in-context the moment it applies.

⚠ **Hooks are NOT tracked by git.** If `.git/hooks/post-merge` goes missing (fresh clone, pruned
`.git`), recreate it with this exact content and `chmod +x`:

```sh
#!/bin/sh
# ff9-test-gate awareness hook -- after any merge INTO master, surface the nightly gate
# ledger loudly so no session can merge without seeing the suite state. Warning-only by
# design (post-merge cannot block; a fast-forward merge fires no blockable hook), but the
# text lands in the merging session's output at exactly the moment the protocol applies.
# NOT tracked by git -- recreate from tools/nightly_gate.md if missing.
[ "$(git symbolic-ref --short -q HEAD)" = "master" ] || exit 0
ledger="$(git rev-parse --path-format=absolute --git-common-dir)/../.test-gate/latest.json"
if [ ! -f "$ledger" ]; then
    echo "[test-gate] no ledger yet ($ledger) -- the nightly gate has not run"
    exit 0
fi
result=$(sed -n 's/.*"result": *"\([^"]*\)".*/\1/p' "$ledger" | head -1)
stamp=$(sed -n 's/.*"timestamp": *"\([^"]*\)".*/\1/p' "$ledger" | head -1)
# how many of the full run's failures PASSED when the gate re-ran them alone (absent: no re-run)
flaky=$(sed -n 's/.*"flaky_count": *\([0-9][0-9]*\).*/\1/p' "$ledger" | head -1)
# A green VERDICT decays: if the scheduled task silently dies (logged out at 04:00 for days,
# task disabled by an update), latest.json stays green forever and every merge reads
# yesterday's suite as today's. GNU date (Git Bash) parses the ISO stamp; if it cannot,
# the age stays unknown and we stay calm rather than cry wolf.
age_h=""
if [ -n "$stamp" ]; then
    then_s=$(date -d "$stamp" +%s 2>/dev/null)
    [ -n "$then_s" ] && age_h=$(( ($(date +%s) - then_s) / 3600 ))
fi
if [ -n "$age_h" ] && [ "$age_h" -gt 48 ]; then
    cat <<EOF
!! =====================================================================
!! [test-gate] THE LEDGER IS STALE: the last entry ($result) is ${age_h}h
!! old. The nightly gate has NOT run for over 2 days -- its verdict is
!! HISTORY, not the state of master. Check Task Scheduler ('FF9 nightly
!! test gate'; were you logged out at 04:00?), or run
!! tools/nightly_gate.py by hand now.
!! Ledger: $ledger
!! =====================================================================
EOF
    exit 0
fi
case "$result" in
    green)
        echo "[test-gate] last nightly gate: green ($stamp)"
        ;;
    flaky)
        # every failure of the full run passed when the gate re-ran it ALONE: load flakes, not a red
        echo "[test-gate] last nightly gate: flaky ($stamp) -- ${flaky:-?} test(s) failed in the full run and passed re-run alone; no triage owed (flaky_ids in $ledger)"
        ;;
    smoke-ok)
        # a legacy latest.json only -- smoke runs no longer write the verdict file
        echo "[test-gate] last ledger entry is smoke-ok ($stamp) -- provisioning only, the SUITE HAS NOT RUN"
        ;;
    *)
        cat <<EOF
!! =====================================================================
!! [test-gate] THE NIGHTLY GATE IS NOT GREEN: result=$result ($stamp)
!! You just merged into master on top of a failing/unknown suite state.
!! PROTOCOL (CLAUDE.md / tools/nightly_gate.md) -- TRIAGE BEFORE ANY
!! FURTHER MASTER WORK.
EOF
        # flaky_count is in the row only when the gate really re-ran the failures alone. A capped
        # night (rerun.skipped), a killed suite, and a row an older script wrote have none.
        if [ -n "$flaky" ]; then
            cat <<EOF
!! The gate RE-RAN each failure alone: what is left in failed_ids /
!! error_ids did not pass alone, so it is not a load flake. $flaky other
!! failure(s) did pass alone (flaky_ids): not yours to triage.
EOF
        else
            cat <<EOF
!! Nothing in this row was re-run alone (no flaky_count): if it names
!! failed tests, re-run one on clean master first -- it may be a load
!! flake.
EOF
        fi
        cat <<EOF
!! Rule out a deployed-state false red, bisect yesterday's merges with
!! the failing file, fix if small/in-domain, otherwise REVERT the
!! culprit merge and report. Never build on a red master silently.
!! Ledger: $ledger
!! =====================================================================
EOF
        ;;
esac
exit 0
```

## Setup from scratch

Everything is idempotent; re-running any step is safe.

1. **Prerequisites:** the `py` launcher on PATH; the dev deps installed (`pytest` + `pytest-xdist`
   — the kit's `dev` extra); the FF9 install present (provisioning reads it, read-only).
2. **Make sure master has the gate tooling** (`tools/nightly_gate.py` merged).
3. **Create + provision + verify the gate worktree** (one command — creates the worktree if
   missing, checks out master, runs `extract-templates` if needed, seeds `.ff9mapkit-cache` from
   the main repo, and proves the collection count clears the floor):

   ```bash
   py C:\gd\Dream-World-IX\tools\nightly_gate.py --smoke
   ```

   First run takes a few minutes (template extraction). Expect `smoke OK` and a
   `smoke-ok` row in `ledger.jsonl` (`latest.json` stays untouched — it holds full-suite
   verdicts only, so it won't exist until the first real nightly).
4. **Register the scheduled task** (defaults to daily 04:00):

   ```bash
   py C:\gd\Dream-World-IX\tools\nightly_gate.py --register-task
   ```

   The task runs the **gate worktree's** copy (`C:\gd\ff9-test-gate\tools\nightly_gate.py`), so the
   main repo's checked-out branch never matters. ⚠ That copy is whatever the **last** run checked
   out: a run loads its script *before* it re-points the worktree at master, so a merged gate change
   would first take effect the night after next. After merging a gate change, run `--smoke` once.
   It re-points the gate worktree at master, so tonight's run loads the new script.
5. **Optional first full run now** (instead of waiting for tonight):

   ```bash
   py C:\gd\Dream-World-IX\tools\nightly_gate.py
   ```

## Adjusting things

- **Run time:** re-register with `--register-task --at 03:30` (or edit the trigger in Task
  Scheduler → "FF9 nightly test gate"). The trigger keeps a fixed UTC offset, so it moves an hour
  when the clocks change. The cap and the task limit are covered in "The time budget".
- **Workers:** the task runs the script's defaults: `-n 6` with `--dist worksteal`. Don't raise `-n`.
  The paced families that are 84% of the suite already hold the 6-core box at 75% CPU at `-n 6`, and
  at `-n 12` they saturate it and grow timing flakes ("The time budget"). Don't go back to xdist's
  `load` either: it parks a block of slow neighbours on one worker. To change permanently, edit
  `--workers`' or `DEFAULT_DIST`'s default in the script and merge; the gate picks it up the next
  night. A narrowed run can pass its own `--dist` in `--pytest-args`; the last one wins. Falls back to
  serial automatically if xdist is missing.
- **Re-run caps:** `RERUN_MAX_IDS` (20), `RERUN_BUDGET_MIN` (30) and `RERUN_PER_ID_MIN` (15) in the
  script. Raise the id cap only from the ledger: read how many ids the flake nights really have. Do
  not raise it to turn one red night flaky.
- **Collect floor:** self-maintaining since Lane C (2026-08-23): the effective floor is 98% of the
  last full clean run's own `collected` (the ledger is the baseline; clean is `green` or `flaky`),
  with the static `--collect-floor` as the bootstrap bound. The old rule here ("raise the default as the suite grows") was never
  executed and the fixed floor rotted to 77% of collection — do not reintroduce a manual number.
  A **deliberate** suite shrink beyond 2% will abort `collect-short`; run once with
  `--no-dynamic-floor` and say why in the merge message.
- **Skip ceiling** (`--skip-ceiling`, default 48 — audit rec 18): the floor is structurally BLIND
  to a module-level `skipif`, which still *collects* the family it silences — 56 coastmorph tests
  skipping en masse would read as a green ledger. A green or flaky run whose `skipped` exceeds the
  ceiling gets the verdict `skip-long` (rc 1), which trips the standing RED-LEDGER-TRIAGE rule.
  **The ceiling is the baseline `skipped` plus 16 of headroom**, so fixture-gated churn has room
  while any silenced family of 17 or more trips it. It was first seeded at 32 (~2× the 16 skips of
  2026-08-04) and re-seeded to 48 on 2026-11-09, when the baseline had reached 32: 31 skips outside
  the coop matrix below, plus 1 from the retired V-shore GPU bench, which skips by name since
  7f495bd5. Re-seed as baseline + 16, not 2×: doubling a 32 baseline would let a 32-test family hide.
  **A matrix skip is removed, not absorbed by raising the ceiling.** A parametrize combination
  that does not apply should not be generated at all. From 2026-11-02, 45 such skips
  in `test_coop_world_follow.py` (a fault family on a walk or duo leg that does not carry it) pushed
  every full run to 75-76 skipped, so a zero-failure night still read `skip-long`; that file now
  parametrizes over `T2_FAULT_REDS` / `DUO_FAULT_REDS` themselves. `test_opcodes_settextvar_expr.py`'s
  6 `Null.SByte` skips are the same shape, if the margin is needed again. If `skipped` legitimately
  climbs within ~8 of the ceiling, re-seed as baseline + 16. Do **not** raise it to make a
  `skip-long` pass without reading WHICH tests skipped in the pytest log first. Proven live
  2026-08-05: a narrowed run (`--pytest-args`, verification only) with `--skip-ceiling 0` flipped
  the ledger to `skip-long` (state restored after).
- **Lint ratchet** (`--no-lint-ratchet` to bypass for one run): `ruff check --select F` (pyflakes
  only — undefined names, unused imports/variables; style rules stay off, see `[tool.ruff]` in
  `ff9mapkit/pyproject.toml`) over the package, recorded as `ruff_f` in every run. A green or flaky
  full run whose count EXCEEDS the last full clean run's gets the verdict `lint-up` (rc 1) and trips
  the RED-LEDGER-TRIAGE rule. The count is a ratchet, not a bar: the ~109 findings it was seeded with are
  frozen, not a to-do list, and every fix lowers the baseline for free. ruff absent → measured as
  nothing and skipped, never red (the `[dev]` extra installs it).
- **Paths:** env overrides `FF9_MAIN_REPO` and `FF9_GATE_WORKTREE` (set them in the task's action
  if you move things). State always lives at `<main repo>\.test-gate\`.
- **Remove:** `py ...\nightly_gate.py --unregister-task`, then optionally
  `git -C C:\gd\Dream-World-IX worktree remove C:\gd\ff9-test-gate` and delete `.test-gate\`.

## Troubleshooting

- **No ledger entry this morning** → the task didn't run. It runs with your interactive login
  token: if you were fully **logged out** (not just locked/asleep) at 04:00 it cannot start.
  `-StartWhenAvailable` re-runs it on the next login/wake. Check Task Scheduler → task history.
- **`flaky`** → nothing to triage: every failure of the full run passed when re-run alone. Read
  `flaky_ids` only to see whether the same test is there most nights; that test needs a wider bound
  or better isolation ("A failure is re-run alone before the verdict" has the counting one-liner).
- **`red` with `rerun.skipped`** → the failures were NOT re-run, so some may still be load flakes.
  `over-cap` means more than 20 failed: look for one shared cause (a broken import, a wiped mod
  folder) before reading them one by one. `no-time` means the suite ran close to its cap: read
  "The time budget". `no-names` means the results log and pytest's short summary are both missing:
  read the suite log. `error` means the re-run code itself raised: `rerun.why` has the exception, and
  that is a gate bug to fix.
- **`red` with `rerun.never_ran`** → part of the suite did not run: pytest exited before every
  collected test reached an outcome. Look for crashed workers in the suite log (`worker 'gw3' crashed`)
  and fix that first. The ids that passed alone are still in `flaky_ids`.
- **`red`, and the test passes when you run it** → read its block in the row's `rerun_log` first. The
  gate ran it alone on the same commit and it did not pass there. A test that failed alone at 06:00
  and passes for you is either a deployed-state red (the mod folders changed since) or a test that
  flakes with no load at all; say which in the triage note.
- **The files a failed test left** (a fake install, its `states-final.jsonl`) → under
  `%TEMP%\ff9t-xxxxxxxx`, and the suite log's last lines name the folder. Every run's temp folder is
  its own (`ff9mapkit/_run_temp.py`) and is emptied when the run ends, except what the failed test
  files made; that goes after three days, and so does what a killed run left.
- **`collect-short`** → provisioning regressed (a new gitignored asset class, like the
  stolen-ember sidecars were). Run `--smoke`, read its log; usually `extract-templates` in the
  gate worktree fixes it. Do **not** lower the floor to make it pass.
- **`lint-up`** → a merge since the last green added a pyflakes finding (the `.ruff.log` beside the
  run log names it — often an unused import, sometimes an undefined name, which is a `NameError`
  waiting for its code path). Fix it; do **not** pass `--no-lint-ratchet` to make it pass without
  reading which finding rose.
- **A red that goes away when an ignored leftover is deleted** is a test reading the checkout, not
  the code, so fix the test's rule. The 2026-09-23 case was a `__pycache__`-only
  `ff9mapkit/ff9mapkit/tests/` left behind by the test-tree move. `test_provenance_tripwire` now
  counts a leaked package only where `.py` files exist, because a wheel ships modules only (checked
  with a real wheel build). Do **not** add a `git clean` or a tree sweep to the gate. The gate's
  ignored files ARE its provisioning, and every dev checkout keeps the same leftover and would stay red.
- **Stale lock** (`lock` present, no run live) → the runner detects a dead PID and steals it
  automatically; delete `.test-gate\lock` by hand only if it somehow persists.
- **`timeout`** → read the row's `failed_ids`/`error_ids` first. A red-heavy night runs longer, so
  triage those. Then compare `completed` with `collected`. Before blaming the suite's size, read a
  complete night's `worker_busy_s`: one worker far above the rest is a scheduling tail. 11-09's
  12,397 s against ~5–7k s was the `load` scheduler parking a block of slow neighbours. If the workers
  are even and the run was still close, the suite has outgrown the cap: read "The time budget" before
  raising anything. Contention was measured at about 7% on the heaviest test family, so don't blame
  contention without numbers.
- **The task must never run concurrently with itself or a manual run** — it doesn't: the task is
  registered `IgnoreNew` and the runner exits gracefully when the lock is held.
- **A live game bench refuses to start while the lock is held** — `tools/play.py` and
  `tools/harness/duo.py` exit 2 (`tools/harness/benchguard.py`), and so on any live pytest
  process. The s159 law is NEVER BENCH UNDER A RUNNING TEST SUITE: on 2026-10-30, under the
  gate's `-n 6`, the s164 regression benches ran at 30 fps and went red on a correct engine.
- **Never run `py -m pytest -n N` under bash `timeout`** (a session's own domain run included).
  `timeout` kills the launcher but orphans the xdist workers, which keep the stdout pipe open,
  so a `| tail` never returns. The orphans also keep loading the machine, and every bench
  refuses until they are killed. Send the output to a log file instead:
  `py -m pytest -q -n 6 <files> > run.log 2>&1`, then read the log. benchguard's refusal names
  every live pytest pid and its command line, which is how you find an orphan.
