"""The nightly gate's own honesty (tools/nightly_gate.py) -- Lane C of the 2026-08 adversarial review.

The gate is the trust artifact every session reads before building on master, so its failure modes are
the systemic ones: a guard that rots as the suite grows, a non-verdict run overwriting the real verdict,
a collection error minting smoke-ok. These tests exercise the module's pure helpers directly (the script
has a real main() and imports clean); the orchestration is pinned by source asserts where execution would
need git + a provisioned worktree.
"""

import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("nightly_gate", REPO / "tools" / "nightly_gate.py")
ng = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ng)

_SRC = (REPO / "tools" / "nightly_gate.py").read_text(encoding="utf-8")


def _quiet(_msg):
    pass


def _ledger(state: Path, rows):
    state.mkdir(parents=True, exist_ok=True)
    (state / "ledger.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


# ---- the collect floor must ratchet with the suite (the guard that ROTTED) -------------------------
def test_effective_floor_ratchets_to_the_last_full_green(tmp_path):
    """THE ROT: the static default (6500) was seeded when the suite was ~6.9k and never raised while it
    grew to 8418 -- so the floor admitted a ~1900-test silent drop, 4x the 479-test worktree skip-trap it
    was BUILT to catch (nightly_gate.md's own 'raise it as collected rises' law, unenforced). The
    effective floor derives from the gate's own ledger: 98% of the last full green's collection."""
    _ledger(tmp_path, [
        {"result": "green", "mode": "full", "collected": 8418},
    ])
    assert ng.effective_collect_floor(6500, tmp_path, _quiet) == int(8418 * 0.98)


def test_effective_floor_ignores_non_baseline_rows(tmp_path):
    # narrowed runs collect their filter, smoke runs collect nothing new, red runs may have died early --
    # none is a baseline. Malformed lines are tolerated (the file is append-only across crashes).
    _ledger(tmp_path, [
        {"result": "green", "mode": "full", "collected": 8418},
        {"result": "red", "mode": "full", "collected": 9999},
        {"result": "green", "mode": "narrowed", "collected": 12},
        {"result": "smoke-ok", "mode": "smoke", "collected": 8500},
    ])
    (tmp_path / "ledger.jsonl").open("a", encoding="utf-8").write("{not json\n")
    assert ng.last_green_collected(tmp_path) == 8418


def test_a_flaky_night_is_a_baseline_and_a_red_one_is_not(tmp_path):
    """THE SAME ROT BY ANOTHER ROAD: the floor ratcheted on plain green only, and no night was green from 2026-11-02
    on, so by 11-28 it sat at 98% of an 11-01 collection -- 15,133 against 17,787 collected, 85%. A night whose every
    first-pass failure passed alone ran the whole collection, so it moves the floor and the lint baseline; a red night
    still does not."""
    assert ng.BASELINE_RESULTS == ("green", ng.FLAKY_RESULT)
    _ledger(tmp_path, [
        {"result": "green", "mode": "full", "collected": 15442, "ruff_f": 109},
        {"result": ng.FLAKY_RESULT, "mode": "full", "collected": 17787, "ruff_f": 104},
        {"result": "red", "mode": "full", "collected": 99999, "ruff_f": 1},
        {"result": ng.FLAKY_RESULT, "mode": "narrowed", "collected": 4, "ruff_f": 2},
    ])
    assert ng.last_green_collected(tmp_path) == 17787
    assert ng.last_green_field(tmp_path, "ruff_f") == 104
    assert ng.effective_collect_floor(6500, tmp_path, _quiet) == int(17787 * 0.98)


def test_effective_floor_falls_back_to_static(tmp_path):
    assert ng.effective_collect_floor(6500, tmp_path, _quiet) == 6500          # no ledger at all
    _ledger(tmp_path, [{"result": "green", "mode": "full", "collected": 6000}])
    assert ng.effective_collect_floor(6500, tmp_path, _quiet) == 6500          # dynamic below static


def test_main_wires_the_dynamic_floor_and_records_it():
    # the helper existing is not the guard -- main() must SPEND it, record the effective floor in the
    # ledger entry, and keep --no-dynamic-floor as the deliberate shrink escape hatch.
    assert "effective_collect_floor(args.collect_floor, state, log)" in _SRC
    assert 'entry["collect_floor"]' in _SRC
    assert "no_dynamic_floor" in _SRC


# ---- a collection ERROR must never mint a healthy verdict ------------------------------------------
def test_collect_error_aborts_before_the_floor_check():
    """A module that fails to import leaves a floor-clearing count while part of the suite silently is
    not in it. In --smoke mode nothing downstream would ever surface that (the old code logged the rc and
    dropped it -> smoke-ok over a broken collection)."""
    assert '"collect-error"' in _SRC
    assert _SRC.index('"collect-error"') < _SRC.index('"collect-short"'), \
        "the collect-error abort must run before the floor comparison"


# ---- latest.json is a VERDICT file: only full runs may write it ------------------------------------
def test_run_mode_classifies_narrowed_and_smoke():
    assert ng.run_mode(True, None) == "smoke"
    assert ng.run_mode(False, "-k foo") == "narrowed"
    assert ng.run_mode(False, None) == "full"


def test_smoke_and_narrowed_never_overwrite_latest(tmp_path):
    """THE LIVE INCIDENT (2026-08-05, nightly_gate.md): a narrowed verification run flipped latest.json
    to skip-long and had to be restored BY HAND. And a smoke run overwrote the last real verdict with
    smoke-ok -- which the post-merge hook presented as calmly as green. latest.json keeps the last FULL
    verdict; everything still lands in ledger.jsonl."""
    ng.write_ledger(tmp_path, {"result": "green", "mode": "full", "collected": 8418}, _quiet)
    ng.write_ledger(tmp_path, {"result": "smoke-ok", "mode": "smoke"}, _quiet, update_latest=False)
    ng.write_ledger(tmp_path, {"result": "skip-long", "mode": "narrowed"}, _quiet, update_latest=False)
    latest = json.loads((tmp_path / "latest.json").read_text(encoding="utf-8"))
    assert latest["result"] == "green" and latest["mode"] == "full"
    rows = [json.loads(ln) for ln in (tmp_path / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["result"] for r in rows] == ["green", "smoke-ok", "skip-long"]   # history keeps everything


def test_latest_json_write_is_staged_and_replaced(tmp_path):
    # the hook reads latest.json at every merge into master -- it must never observe a half-written file
    ng.write_ledger(tmp_path, {"result": "green", "mode": "full"}, _quiet)
    assert not (tmp_path / "latest.json.tmp").exists()
    assert "os.replace(tmp, state" in _SRC


def test_main_gates_latest_on_full_mode():
    assert 'update_latest=entry.get("mode") == "full"' in _SRC
    assert "run_mode(args.smoke, args.pytest_args)" in _SRC


def test_full_run_checks_the_hook_is_still_installed():
    # the hook is the ledger's delivery mechanism and is untracked -- its silent loss must be noticed
    assert '"post-merge"' in _SRC and 'entry["hook"]' in _SRC


# ---- the post-merge hook TEMPLATE (nightly_gate.md is its only backup -- hooks are untracked) ------
def _hook_template() -> str:
    md = (REPO / "tools" / "nightly_gate.md").read_text(encoding="utf-8")
    inside, lines = False, []
    for ln in md.splitlines():
        if ln.strip() == "```sh":
            inside = True
            continue
        if inside and ln.strip() == "```":
            break
        if inside:
            lines.append(ln)
    assert lines and lines[0].startswith("#!/bin/sh"), "the hook template sh fence has moved/vanished"
    return "\n".join(lines) + "\n"


def test_hook_template_is_valid_sh(tmp_path):
    import shutil as _sh
    import subprocess
    sh = _sh.which("sh")
    if sh is None:
        import pytest
        pytest.skip("no sh on PATH (Git Bash absent)")
    f = tmp_path / "post-merge"
    f.write_text(_hook_template(), encoding="utf-8", newline="\n")
    p = subprocess.run([sh, "-n", str(f)], capture_output=True, text=True)
    assert p.returncode == 0, f"the documented hook template does not parse: {p.stderr}"


def test_hook_template_judges_staleness_and_never_calms_smoke():
    """Lane C: (1) a green verdict DECAYS -- if the scheduled task silently dies, latest.json stays green
    forever and every merge reads yesterday's suite as today's, so the hook must judge the stamp's age;
    (2) smoke-ok is a NON-verdict and must never share green's calm one-liner (the old `green|smoke-ok)`
    branch presented an unknown suite state as healthy)."""
    t = _hook_template()
    assert "STALE" in t and "age_h" in t
    assert "green|smoke-ok)" not in t
    assert "SUITE HAS NOT RUN" in t


# ---- parse_summary (the counts the skip ceiling judges on) -----------------------------------------
def test_parse_summary_reads_the_final_pytest_line(tmp_path):
    log = tmp_path / "run.pytest.log"
    log.write_text("...\n1.23s call  test_x\n8395 passed, 23 skipped, 14 warnings in 979.60s\n",
                   encoding="utf-8")
    got = ng.parse_summary(log)
    assert got["passed"] == 8395 and got["skipped"] == 23
    log.write_text("2 failed, 8393 passed, 23 skipped, 1 error in 990.00s\n", encoding="utf-8")
    got = ng.parse_summary(log)
    assert got["failed"] == 2 and got["error"] == 1


# ---- the lint ratchet: the pyflakes count is frozen at the last full green; only an INCREASE judges ----
def test_parse_ruff_count_reads_the_three_transcript_shapes():
    assert ng.parse_ruff_count("cli.py:1738:16: F821 Undefined name `re`\nFound 109 errors.\n[*] 85 fixable") == 109
    assert ng.parse_ruff_count("Found 1 error.\n") == 1
    assert ng.parse_ruff_count("All checks passed!\n") == 0
    assert ng.parse_ruff_count("/usr/bin/python3: No module named ruff\n") is None   # absent = skipped, never red
    assert ng.parse_ruff_count("") is None


def test_lint_baseline_is_the_last_full_green_that_measured(tmp_path):
    # rows that PREDATE the field are skipped, not read as 0 -- the ratchet bootstraps from the first
    # run that measured; narrowed and red rows are not baselines, exactly as for the collect floor
    _ledger(tmp_path, [
        {"result": "green", "mode": "full", "collected": 8000},                  # predates ruff_f
        {"result": "green", "mode": "full", "collected": 8100, "ruff_f": 109},
        {"result": "green", "mode": "narrowed", "ruff_f": 5},
        {"result": "red", "mode": "full", "ruff_f": 90},
    ])
    assert ng.last_green_field(tmp_path, "ruff_f") == 109
    assert ng.last_green_field(tmp_path, "nothing") is None
    assert ng.last_green_collected(tmp_path) == 8100                             # the floor still reads its own


def test_main_wires_the_lint_ratchet_and_records_it():
    # measured in every mode, judged only on a green full run, with the deliberate one-run escape hatch
    assert 'entry["ruff_f"] = ruff_f_count(' in _SRC
    assert '"lint-up"' in _SRC
    assert "no_lint_ratchet" in _SRC
    assert _SRC.index('"lint-up"') > _SRC.index('"skip-long"'), \
        "the lint verdict sits beside the skip ceiling, after the suite -- never before it runs"


# ---- a KILLED run still names its failures (the 2026-11-07/08 timeouts named none) -------------------------
def _results(path: Path, rows, finish=None):
    lines = [json.dumps({"ev": "start", "pid": 1, "workers": 6})] + [json.dumps(r) for r in rows]
    if finish is not None:
        lines.append(json.dumps({"ev": "finish", "exitstatus": finish}))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_parse_results_counts_reports_the_way_pytest_does(tmp_path):
    """A failed call or an xdist worker crash (phase ``???``) is ``failed``; a failed setup/teardown or a collection
    error is ``error`` -- pytest's own summary-line arithmetic, so a killed run's counts read like a finished one's.
    No finish record = the run was killed; a torn last line (the kill landed mid-write) is skipped, not fatal."""
    p = tmp_path / "r.results.jsonl"
    _results(p, [
        {"id": "t/a.py::ok", "w": "call", "o": "passed", "d": 1.0, "s": 0.5},
        {"id": "t/a.py::bad", "w": "call", "o": "failed", "d": 2.0, "s": 0.0},
        {"id": "t/a.py::bad", "w": "teardown", "o": "failed", "d": 0.1},
        {"id": "t/b.py::fix", "w": "setup", "o": "failed", "d": 0.2},
        {"id": "t/b.py::skip", "w": "setup", "o": "skipped", "d": 0.0},
        {"id": "t/b.py::xf", "w": "call", "o": "xfailed", "d": 0.0, "s": 0.0},
        {"id": "t/c.py::hung", "w": "???", "o": "failed", "d": 0.0},
        {"id": "t/d.py", "w": "collect", "o": "failed"},
    ])
    with p.open("a", encoding="utf-8") as fh:
        fh.write('{"id": "t/e.py::torn", "w": "ca')
    got = ng.parse_results(p)
    assert (got["passed"], got["failed"], got["error"], got["skipped"], got["xfailed"]) == (1, 2, 3, 1, 1)
    assert got["failed_ids"] == ["t/a.py::bad", "t/c.py::hung"]
    assert got["error_ids"] == ["t/a.py::bad", "t/b.py::fix", "t/d.py"]
    assert got["finished"] is False and got["completed"] == 6
    assert got["slowest_files"][0] == ["t/a.py", 3.6]
    _results(p, [{"id": "t/a.py::ok", "w": "call", "o": "passed", "d": 1.0}], finish=0)
    assert ng.parse_results(p)["finished"] is True
    assert ng.parse_results(tmp_path / "absent.jsonl") == {}


def test_parse_results_caps_the_ids_and_says_how_many(tmp_path):
    p = tmp_path / "r.results.jsonl"
    _results(p, [{"id": f"t/a.py::f{i}", "w": "call", "o": "failed", "d": 0} for i in range(ng.MAX_IDS + 7)])
    got = ng.parse_results(p)
    assert len(got["failed_ids"]) == ng.MAX_IDS and got["failed_ids_total"] == ng.MAX_IDS + 7


def test_parse_short_summary_reads_a_complete_runs_names(tmp_path):
    # the fallback when the results log is absent: the shapes the 2026-11-03 red printed
    log = tmp_path / "run.pytest.log"
    log.write_text("....F [100%]\n=== short test summary info ===\n"
                   r"FAILED tests\test_coop_world_battle.py::test_the_solo_leg_is_green_on_the_s145_stand_in" "\n"
                   r"ERROR tests\test_x.py::test_y - RuntimeError: setup" "\n"
                   "1 failed, 1 error, 15550 passed in 9970.94s (2:46:10)\n", encoding="utf-8")
    got = ng.parse_short_summary(log)
    assert got["failed_ids"] == [r"tests\test_coop_world_battle.py::test_the_solo_leg_is_green_on_the_s145_stand_in"]
    assert got["error_ids"] == [r"tests\test_x.py::test_y"]
    log.write_text("....F [ 87%]\n", encoding="utf-8")                      # a killed run printed no summary
    assert ng.parse_short_summary(log) == {}


def test_prune_results_keeps_the_newest(tmp_path):
    for ts in ("20261101-030001", "20261102-030002", "20261103-030002"):
        (tmp_path / f"{ts}.results.jsonl").write_text("", encoding="utf-8")
        (tmp_path / f"{ts}.pytest.log").write_text("", encoding="utf-8")
    ng.prune_results(tmp_path, keep=2)
    assert sorted(p.name for p in tmp_path.glob("*.results.jsonl")) == [
        "20261102-030002.results.jsonl", "20261103-030002.results.jsonl"]
    assert len(list(tmp_path.glob("*.pytest.log"))) == 3                     # the text logs are never pruned


_STUB = '''
import os, time, pytest
def test_ok(): pass
def test_bad(): assert 0
@pytest.fixture
def boom(): raise RuntimeError("setup")
def test_setup_err(boom): pass
def test_hangs(request):
    open(os.environ["GATE_STUB_ROOT"], "w").write(str(request.config.rootpath))
    open(os.environ["GATE_STUB_PID"], "w").write(str(os.getpid()))
    time.sleep(600)
'''


def _stub_suite(tmp_path):
    """The stub suite in ``suite/`` and its results log in a SIBLING ``state/`` -- the nightly's own shape (the gate
    worktree's tests, the main repo's ``.test-gate/runs``), which is what exposed the two-token rootdir drift."""
    suite, state = tmp_path / "suite", tmp_path / "state"
    suite.mkdir()
    state.mkdir()
    (suite / "test_stub.py").write_text(_STUB, encoding="utf-8")
    env = dict(os.environ)
    env["GATE_STUB_PID"] = str(tmp_path / "worker.pid")
    env["GATE_STUB_ROOT"] = str(tmp_path / "worker.rootdir")
    results = state / "r.results.jsonl"
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(suite / "test_stub.py")]
    cmd += ng.plugin_args(results, env, _quiet)
    if importlib.util.find_spec("xdist") is not None:
        # the gate's shape (only the CONTROLLER writes); loadfile keeps the file's order, so the hang runs LAST
        cmd += ["-n", "2", "--dist", "loadfile"]
    return cmd, env, results, suite


def test_plugin_args_pass_the_log_path_as_one_token():
    """THE ROOTDIR DRIFT (found by the first forced-kill run through main(), 2026-11-08): ``--gate-results PATH`` as two
    tokens reads as a positional path in an xdist worker, whose rootdir then drifts to the common ancestor of the tests
    and the log -- for the nightly that is C:\\gd, and the workers stalled in collection: 0 tests ran in 45 s."""
    env = {}
    got = ng.plugin_args(Path("C:/state/runs/x.results.jsonl"), env, _quiet)
    assert got == ["-p", ng.PLUGIN_NAME, "--gate-results=" + str(Path("C:/state/runs/x.results.jsonl"))]
    assert env["PYTHONPATH"].split(os.pathsep)[0] == str(ng.PLUGIN_DIR)


def test_a_killed_suite_still_names_what_failed_before_the_kill(tmp_path):
    """THE PROOF, end to end: a real pytest (under xdist when it is installed, as the gate runs it) with the plugin
    loaded the gate's way, one test hanging, killed by the gate's own ``run`` timeout. The kill must still leave the
    failure and the setup error NAMED, report the run unfinished -- and take the hung worker down with it (the
    2026-11-08 workers outlived their kill by three minutes). The worker's rootdir must be the SUITE's, not the common
    ancestor of the suite and the log (the two-token drift)."""
    cmd, env, results, suite = _stub_suite(tmp_path)
    assert "-p" in cmd and ng.PLUGIN_NAME in cmd, "the plugin must load through -p, from PLUGIN_DIR on PYTHONPATH"
    lines, cut = [], []
    with pytest.raises(subprocess.TimeoutExpired):
        # cwd = the suite (no ini: pytest's rootdir is the common ancestor of cwd and the args), so a correct worker
        # roots at suite/ -- and the two-token drift roots it at tmp_path, the ancestor of the suite and the log
        ng.run(cmd, lines.append, cwd=suite, env=env, timeout=20, tee_to=tmp_path / "run.log",
               before_kill=lambda: cut.append(ng.file_size(results)))
    # read as main() reads a killed run: only what was written before the kill began (the race is its own test, below)
    assert len(cut) == 1 and cut[0] > 0
    got = ng.parse_results(results, upto=cut[0])
    assert got["finished"] is False
    assert got["failed_ids"] == ["test_stub.py::test_bad"], (got, (tmp_path / "run.log").read_text())
    assert got["error_ids"] == ["test_stub.py::test_setup_err"]
    assert got["passed"] == 1
    assert Path((tmp_path / "worker.rootdir").read_text()) == suite, "the worker's rootdir drifted off the suite"
    pid_file = tmp_path / "worker.pid"
    assert pid_file.is_file(), "the hanging test never started -- the kill proved nothing"
    pid = int(pid_file.read_text())
    deadline = time.time() + 10
    while ng.pid_alive(pid) and time.time() < deadline:
        time.sleep(0.2)
    assert not ng.pid_alive(pid), f"the hung test's process {pid} outlived the kill (orphaned worker)"


def test_parse_results_sums_each_workers_busy_time(tmp_path):
    # the tail witness: a wide spread between workers is scheduling, not a slow suite
    p = tmp_path / "r.results.jsonl"
    _results(p, [{"id": "t/a.py::x", "w": "call", "o": "passed", "d": 10.0, "s": 1.0, "wk": "gw0"},
                 {"id": "t/a.py::y", "w": "call", "o": "passed", "d": 4.0, "s": 0.0, "wk": "gw1"},
                 {"id": "t/a.py::z", "w": "call", "o": "passed", "d": 2.0, "s": 0.0, "wk": "gw1"}])
    assert ng.parse_results(p)["worker_busy_s"] == {"gw0": 11, "gw1": 6}


def test_the_suite_cap_fits_inside_the_scheduled_tasks_limit():
    """THE TIME BUDGET: Task Scheduler kills the task at its ExecutionTimeLimit, and a kill there skips main()'s
    finally -- the night leaves no ledger row at all. So the default cap plus the pre-suite budget must fit inside the
    limit the task is REGISTERED with, and the registration must read the same constant (raising one alone breaks it)."""
    assert ng.DEFAULT_TIMEOUT_MIN + ng.PRESUITE_BUDGET_MIN <= ng.TASK_LIMIT_MIN
    assert ng.DEFAULT_TIMEOUT_MIN > 184, "the 2026-11-07 run needed ~184 min (98% at the old 180 cap)"
    assert "New-TimeSpan -Minutes {TASK_LIMIT_MIN}" in _SRC and "New-TimeSpan -Hours" not in _SRC
    assert "default=DEFAULT_TIMEOUT_MIN" in _SRC


def test_the_trigger_is_local_wall_clock_time_not_a_fixed_utc_offset():
    """THE TRIGGER TIME: New-ScheduledTaskTrigger -At pins the UTC offset of the day it registers, so a 04:00 gate
    registered in winter fires at 05:00 all summer. register_task overwrites the StartBoundary with an offset-free
    local time, which Task Scheduler keeps at 04:00 all year -- after the JawnRPG nightly at 03:00."""
    from datetime import date
    assert ng.local_start_boundary("04:00", date(2026, 11, 27)) == "2026-11-27T04:00:00"
    assert ng.local_start_boundary("4:30", date(2026, 7, 4)) == "2026-07-04T04:30:00"
    with pytest.raises(ValueError):
        ng.local_start_boundary("4am", date(2026, 11, 27))
    assert "$t.StartBoundary = '{local_start_boundary(at)}'" in _SRC
    assert 'ap.add_argument("--at", default="04:00"' in _SRC


def test_the_suite_runs_under_worksteal_and_a_narrowed_run_can_override_it():
    """THE SCHEDULING TAIL (2026-11-09): xdist's default ``load`` handed gw4 the adjacent test_coop_world_* files as one
    consecutive block and never took them back -- gw4 busy 12,397 s, the other five 5,033-7,074 s, the night 3.5 h. A
    replay of that night's per-test times gives 6,989 s under ``worksteal``. main() must SPEND the default (a scheduler
    named only in argparse is a wish), record it in the ledger row, and put it BEFORE --pytest-args so a narrowed run's
    own --dist still wins."""
    assert ng.DEFAULT_DIST == "worksteal"
    assert "default=DEFAULT_DIST" in _SRC
    assert 'cmd += ["--dist", args.dist]' in _SRC and 'entry["dist"] = args.dist' in _SRC
    assert _SRC.index('cmd += ["--dist", args.dist]') < _SRC.index("cmd += shlex.split(args.pytest_args)"), \
        "--dist must precede the caller's --pytest-args, or a narrowed run could not pick its own scheduler"


@pytest.mark.skipif(importlib.util.find_spec("xdist") is None, reason="needs pytest-xdist")
def test_the_results_log_keeps_each_workers_time_under_worksteal(tmp_path):
    """The per-worker profile (``worker_busy_s``) is what showed the tail; it must survive the scheduler change. A real
    pytest under ``--dist worksteal`` with the plugin loaded the gate's way: every test is recorded with its worker."""
    suite, state = tmp_path / "suite", tmp_path / "state"
    suite.mkdir()
    state.mkdir()
    (suite / "test_ws.py").write_text(
        "import time, pytest\n@pytest.mark.parametrize('i', range(8))\ndef test_t(i): time.sleep(0.2)\n", encoding="utf-8")
    env = dict(os.environ)
    results = state / "r.results.jsonl"
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--dist", ng.DEFAULT_DIST, "-n", "2",
           str(suite / "test_ws.py")] + ng.plugin_args(results, env, _quiet)
    assert ng.run(cmd, _quiet, cwd=suite, env=env, timeout=120, tee_to=tmp_path / "run.log") == 0, \
        (tmp_path / "run.log").read_text(encoding="utf-8", errors="replace")
    got = ng.parse_results(results)
    assert got["finished"] is True and got["passed"] == 8 and got["completed"] == 8
    assert set(got["worker_busy_s"]) <= {"gw0", "gw1"} and sum(got["worker_busy_s"].values()) >= 1


def test_main_names_failures_on_both_paths():
    # the helpers existing is not the fix -- main() must load the plugin into the SUITE command, read the log in the
    # timeout branch (where the summary never printed), and also on a complete run
    assert "cmd += extra" in _SRC and "plugin_args(results, env, log)" in _SRC
    timeout_branch = _SRC[_SRC.index("except subprocess.TimeoutExpired:\n            entry[\"result\"] = \"timeout\""):]
    assert timeout_branch.index("parse_results(results, upto=cut[0] if cut else None)") < timeout_branch.index("return 1")
    assert "parse_short_summary(suite_log)" in _SRC
    assert "kill_tree(p.pid, log)" in _SRC


# ---- THE KILL WRITES ROWS OF ITS OWN: a killed run names what failed BEFORE the kill, not what was in flight -----------
def test_a_row_the_kill_itself_caused_is_not_in_the_killed_runs_names(tmp_path):
    """THE RACE (2026-11-28; it had redded this file's own kill test once in ten runs, and once in the 11-10 nightly).
    ``taskkill /T`` takes the xdist workers before the controller. A controller that outlives its worker by a few
    milliseconds sees a crashed worker and records the test it was RUNNING as failed -- a ``???`` row for a test that
    had not failed. On a real killed night that is up to one innocent test per worker in ``failed_ids``.

    Here the race is made certain instead of occasional: the pre-kill hook takes the cut, then kills the hung worker
    ALONE and waits for the controller to write its crash row. The whole log must show the innocent test as failed
    (or this test proved nothing); the log read up to the cut must not."""
    if importlib.util.find_spec("xdist") is None:
        pytest.skip("needs pytest-xdist: without workers there is no controller to outlive one")
    import signal
    cmd, env, results, suite = _stub_suite(tmp_path)
    cut, lines = [], []

    def before_kill():
        cut.append(ng.file_size(results))
        pid = int((tmp_path / "worker.pid").read_text())
        os.kill(pid, signal.SIGTERM if os.name == "nt" else signal.SIGKILL)   # on Windows SIGTERM is TerminateProcess
        deadline = time.time() + 20
        while '"???"' not in results.read_text(encoding="utf-8", errors="replace") and time.time() < deadline:
            time.sleep(0.05)

    with pytest.raises(subprocess.TimeoutExpired):
        ng.run(cmd, lines.append, cwd=suite, env=env, timeout=20, tee_to=tmp_path / "run.log", before_kill=before_kill)
    whole = ng.parse_results(results)
    assert "test_stub.py::test_hangs" in whole["failed_ids"], \
        ("the race did not reproduce -- the controller wrote no crash row, so this test proved nothing", whole)
    got = ng.parse_results(results, upto=cut[0])
    assert got["failed_ids"] == ["test_stub.py::test_bad"] and got["error_ids"] == ["test_stub.py::test_setup_err"]
    assert got["passed"] == 1 and got["failed"] == 1 and got["finished"] is False


def test_parse_results_reads_only_up_to_the_cut(tmp_path):
    # the cut is a BYTE offset, and a row the cut tears in half is skipped like any other torn line
    p = tmp_path / "r.results.jsonl"
    first = json.dumps({"id": "t/a.py::bad", "w": "call", "o": "failed", "d": 1.0}) + "\n"
    late = json.dumps({"id": "t/a.py::in_flight", "w": "???", "o": "failed", "d": 0.0}) + "\n"
    p.write_bytes((first + late + json.dumps({"ev": "finish", "exitstatus": 1, "collected": 2}) + "\n").encode("utf-8"))
    assert ng.parse_results(p)["failed_ids"] == ["t/a.py::bad", "t/a.py::in_flight"] and ng.parse_results(p)["finished"]
    for upto in (len(first.encode("utf-8")), len(first.encode("utf-8")) + 9):
        got = ng.parse_results(p, upto=upto)
        assert got["failed_ids"] == ["t/a.py::bad"] and got["finished"] is False and "suite_collected" not in got
    assert ng.parse_results(p, upto=0)["failed_ids"] == [] and ng.file_size(tmp_path / "absent") == 0


def test_run_takes_the_cut_before_it_kills_anything(tmp_path):
    """The hook must fire after the timeout and BEFORE the kill: called after, it measures the kill's own rows too.
    main() must pass it for the suite and read the killed run's log up to it."""
    events = []
    with pytest.raises(subprocess.TimeoutExpired):
        ng.run([sys.executable, "-c", "import time; time.sleep(60)"], events.append, timeout=1,
               tee_to=tmp_path / "run.log", before_kill=lambda: events.append("CUT"))
    assert events.count("CUT") == 1
    if os.name == "nt":
        assert events.index("CUT") < next(i for i, e in enumerate(events) if e.startswith("taskkill")), events
    src_run = _SRC[_SRC.index("def run(cmd, log"):_SRC.index("def file_size(")]
    assert src_run.index("before_kill()") < src_run.index("kill_tree(p.pid, log)") < src_run.index("p.kill()")
    assert "before_kill=lambda: cut.append(file_size(results)))" in _SRC


# ---- THE ALONE RE-RUN: a failure that passes alone is a flake, not a red (2026-11-28) ---------------------------------
# Eleven nights at one sha (ea72ef8b, 11-10..20) each showed a DIFFERENT red set; on 11-28 five of six reds passed alone
# 3 of 3. Every triage re-ran each failed id alone by hand and watched it pass. The gate now does that before it judges.
_CROWD_STUB = '''
import pytest
def _crowded(request):                     # true in the suite, false alone: the stand-in for "fails under load"
    return len(request.session.items) > 1
def test_ok(): pass
def test_flaky(request): assert not _crowded(request), "lost its race in the crowd"
@pytest.fixture
def shaky(request):
    if _crowded(request):
        raise RuntimeError("setup lost its race in the crowd")
def test_flaky_setup(shaky): pass
'''
_BAD_STUB = '''
def test_bad(): assert 0, "wrong every time"
'''
_SKIPS_ALONE_STUB = '''
import pytest
def test_ok(): pass
def test_skips_alone(request):
    if len(request.session.items) == 1:
        pytest.skip("not tonight")
    assert 0, "fails in the crowd"
'''


def _first_pass(tmp_path, source):
    """Run a stub suite ONCE the gate's way (the plugin loaded, xdist when installed) and build the row main() holds at
    that point: names from the results log, counts from pytest's summary line, ``result`` red. Returns
    ``(entry, roots, suite)``."""
    suite, state = tmp_path / "suite", tmp_path / "state"
    suite.mkdir()
    state.mkdir()
    (suite / "test_stub.py").write_text(source, encoding="utf-8")
    env = dict(os.environ)
    results, suite_log = state / "r.results.jsonl", state / "r.pytest.log"
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(suite / "test_stub.py")]
    cmd += ng.plugin_args(results, env, _quiet)
    if importlib.util.find_spec("xdist") is not None:
        cmd += ["-n", "2", "--dist", ng.DEFAULT_DIST]
    rc = ng.run(cmd, _quiet, cwd=suite, env=env, timeout=120, tee_to=suite_log)
    assert rc == 1, suite_log.read_text(encoding="utf-8", errors="replace")
    got = ng.parse_results(results)
    entry = {"result": "red", "exit_code": rc}
    entry.update({k: got[k] for k in ("failed_ids", "error_ids", "completed", "suite_collected") if got.get(k)})
    entry.update(ng.parse_summary(suite_log))
    return entry, [got.get("rootdir")], suite


def test_a_failure_that_passes_alone_is_flaky_and_the_night_is_not_red(tmp_path):
    """THE PROOF, with a real pytest at both ends: a test and a fixture that fail in the suite and pass alone. The
    re-run moves both to ``flaky_ids``, empties ``failed_ids`` / ``error_ids``, and the night reads FLAKY_RESULT, not
    red. The first-pass counts stay as pytest printed them, and the alone runs write their OWN log."""
    entry, roots, suite = _first_pass(tmp_path, _CROWD_STUB)
    assert entry["failed_ids"] == ["test_stub.py::test_flaky"] and entry["error_ids"] == ["test_stub.py::test_flaky_setup"]
    assert roots == [str(suite)], "the plugin's start record must carry the rootdir the ids are relative to"
    assert entry["suite_collected"] == entry["completed"] == 3, "the plugin's finish record must carry the collection"
    rerun_log = tmp_path / "state" / "r.rerun.log"
    ng.rerun_failures(entry, roots, suite, _quiet, rerun_log, 300)
    assert entry["result"] == ng.FLAKY_RESULT == "flaky"
    assert entry["flaky_ids"] == ["test_stub.py::test_flaky", "test_stub.py::test_flaky_setup"]
    assert entry["flaky_count"] == 2
    assert "failed_ids" not in entry and "error_ids" not in entry
    assert (entry["failed"], entry["error"]) == (1, 1), "the suite's own first-pass counts are history, not rewritten"
    assert entry["rerun"]["ran"] == 2 and entry["rerun"]["passed_alone"] == 2 and entry["rerun"]["failed_again"] == 0
    text = rerun_log.read_text(encoding="utf-8")
    assert entry["rerun_log"] == str(rerun_log) and text.count("=== alone: ") == 2 and text.count("1 passed") == 2


def test_a_failure_that_fails_again_alone_keeps_the_night_red(tmp_path):
    """One deterministic failure among the flakes: it stays in ``failed_ids`` and the night stays red, while the ids
    that passed alone are still named apart -- a triage reads one id, not three."""
    entry, roots, suite = _first_pass(tmp_path, _CROWD_STUB + _BAD_STUB)
    ng.rerun_failures(entry, roots, suite, _quiet, tmp_path / "state" / "r.rerun.log", 300)
    assert entry["result"] == "red"
    assert entry["failed_ids"] == ["test_stub.py::test_bad"] and "error_ids" not in entry
    assert entry["flaky_ids"] == ["test_stub.py::test_flaky", "test_stub.py::test_flaky_setup"]
    assert entry["rerun"]["failed_again"] == 1 and entry["rerun"]["passed_alone"] == 2


def test_a_test_that_skips_alone_did_not_pass_alone(tmp_path):
    """pytest exits 0 for a run that only SKIPPED. A failure is forgiven by a pass, never by an exit code."""
    entry, roots, suite = _first_pass(tmp_path, _SKIPS_ALONE_STUB)
    ng.rerun_failures(entry, roots, suite, _quiet, tmp_path / "state" / "r.rerun.log", 300)
    assert entry["result"] == "red" and entry["failed_ids"] == ["test_stub.py::test_skips_alone"]
    assert "flaky_ids" not in entry and entry["flaky_count"] == 0
    assert ng.passed_alone(0, {"skipped": 1}) is False
    assert ng.passed_alone(1, {"passed": 1}) is False and ng.passed_alone(0, {}) is False
    assert ng.passed_alone(0, {"passed": 1, "error": 1}) is False
    assert ng.passed_alone(0, {"passed": 1, "skipped": 1}) is False
    assert ng.passed_alone(0, {"passed": 1}) is True


def test_a_suite_that_did_not_run_whole_is_never_flaky(tmp_path):
    """THE EARLY SHUTDOWN: after workers * 4 worker deaths xdist stops the session and still exits 1, and every test
    it had not handed out never runs. Those tests have no row and no name. If the few that crashed pass alone, the
    night would read flaky -- and become the collect baseline -- over a suite that mostly did not run. A flaky verdict
    needs every collected test to have reached an outcome, and a row that cannot show it is not a proof."""
    entry, ids = _red_entry(tmp_path)
    entry.update(completed=40, suite_collected=17787)
    fake = _FakeRunner({"::test_": _PASS})
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", 1800, runner=fake)
    assert entry["result"] == "red" and entry["rerun"]["never_ran"] == 17747
    assert entry["flaky_ids"] == ids and entry["rerun"]["passed_alone"] == 2
    entry, ids = _red_entry(tmp_path)
    del entry["suite_collected"]                                             # an older plugin's log: no count
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", 1800, runner=fake)
    assert entry["result"] == "red" and entry["rerun"]["never_ran"] == "unknown"
    p = tmp_path / "r.results.jsonl"
    p.write_text(json.dumps({"id": "t/a.py::x", "w": "call", "o": "passed", "d": 1.0}) + "\n"
                 + json.dumps({"ev": "finish", "exitstatus": 1, "collected": 9}) + "\n", encoding="utf-8")
    assert ng.parse_results(p)["suite_collected"] == 9 and ng.parse_results(p)["completed"] == 1
    assert '"completed", "suite_collected") if got.get(k)})' in _SRC, "main() must put the count in the row"


def test_a_class_that_passes_whole_does_not_forgive_its_collect_error(tmp_path):
    """A failed CLASS collect is reported under ``file.py::TestC`` -- an id with ``::`` in it, which selects the whole
    class. Five passes there are not a re-run of the error. Passing alone is exactly one test, passed."""
    entry, _ = _red_entry(tmp_path, n=0, kind="error")
    entry.update(error_ids=["t/test_a.py::TestC"], error=1)
    fake = _FakeRunner({"::TestC": (0, "5 passed in 1.00s\n")})
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", 1800, runner=fake)
    assert entry["result"] == "red" and entry["error_ids"] == ["t/test_a.py::TestC"] and "flaky_ids" not in entry
    assert ng.passed_alone(0, {"passed": 5}) is False


def test_parse_summary_takes_its_counts_from_the_final_line(tmp_path):
    """A count the tail sweep invents is a failure no list names, and that holds a flake-only night red: a short
    summary line that SAYS '3 errors' must not become ``error: 3`` when pytest's own last line counts none."""
    log = tmp_path / "run.pytest.log"
    log.write_text("=== short test summary info ===\n"
                   "FAILED tests/test_x.py::test_y - AssertionError: the leg reported 3 errors and 2 skipped rows\n"
                   "1 failed, 17748 passed, 32 skipped, 1 xfailed in 8523.10s (2:22:03)\n", encoding="utf-8")
    assert ng.parse_summary(log) == {"failed": 1, "passed": 17748, "skipped": 32, "xfailed": 1}
    log.write_text("....F [ 87%]\n3 failed so far\n", encoding="utf-8")       # no final line: the old sweep
    assert ng.parse_summary(log) == {"failed": 3}


def test_final_counts_reads_only_the_last_summary_line():
    assert ng.final_counts(". [100%]\n1 passed in 0.01s\n") == {"passed": 1}
    assert ng.final_counts("==== 1 passed, 1 skipped, 2 warnings in 12.34s (0:00:12) ====\n") == {"passed": 1, "skipped": 1}
    # a traceback that SAYS "3 passed" is not a count; the last summary line is
    assert ng.final_counts("F\nE  assert 3 passed in 1.0s were promised\n1 failed in 0.10s\n") == {"failed": 1}
    assert ng.final_counts("no tests ran in 0.01s\n") == {} and ng.final_counts("") == {}


def test_node_arg_selects_one_test_and_refuses_a_whole_file(tmp_path):
    """An id is re-run only as ONE test. A collection error names a file, and running that file is not re-running the
    failure -- for a paced file it is also an hour. An id whose file is under no root is refused too: never forgiven."""
    (tmp_path / "t").mkdir()
    (tmp_path / "t" / "test_a.py").write_text("", encoding="utf-8")
    assert ng.node_arg("t/test_a.py::test_x[host-None]", [None, tmp_path / "elsewhere", tmp_path]) == \
        f"{tmp_path / 't' / 'test_a.py'}::test_x[host-None]"
    assert ng.node_arg("t/test_a.py::Klass::test_x", [tmp_path]).endswith("test_a.py::Klass::test_x")
    assert ng.node_arg("t/test_a.py", [tmp_path]) is None
    assert ng.node_arg("t/test_gone.py::test_x", [tmp_path]) is None
    assert ng.node_arg("t/test_a.py::test_x", [None, ""]) is None


class _FakeRunner:
    """Stands in for ``ng.run``: writes each id's alone output into the tee and returns its rc, or raises the timeout.
    ``script`` maps a substring of the node arg to ``(rc, output)`` or to ``"timeout"``."""

    def __init__(self, script, clock=None, cost=0.0):
        self.script, self.calls, self.clock, self.cost = script, [], clock, cost

    def __call__(self, cmd, log, cwd=None, env=None, timeout=None, tee_to=None):
        self.calls.append((cmd, timeout))
        if self.clock is not None:
            self.clock.t += self.cost
        for key, what in self.script.items():
            if key in cmd[-1]:
                if what == "timeout":
                    raise subprocess.TimeoutExpired(cmd, timeout)
                rc, text = what
                with open(tee_to, "a", encoding="utf-8") as fh:
                    fh.write(text)
                return rc
        raise AssertionError(f"unscripted alone run: {cmd[-1]}")


def _red_entry(tmp_path, n=2, kind="failed"):
    (tmp_path / "t").mkdir(exist_ok=True)
    (tmp_path / "t" / "test_a.py").write_text("", encoding="utf-8")
    ids = [f"t/test_a.py::test_{i}" for i in range(n)]
    # completed == suite_collected: the suite ran WHOLE (without that proof no night is flaky)
    return {"result": "red", f"{kind}_ids": list(ids), kind: n, "completed": n + 40, "suite_collected": n + 40}, ids


_PASS = (0, "1 passed in 1.00s\n")


def test_the_alone_command_is_the_one_a_triage_types(tmp_path):
    """One pytest per id, serial, NO xdist, from the kit dir, each under the gate's own tree-kill timeout."""
    entry, ids = _red_entry(tmp_path)
    fake = _FakeRunner({"::test_": _PASS})
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", 1800, runner=fake)
    assert entry["result"] == ng.FLAKY_RESULT
    assert len(fake.calls) == 2
    for (cmd, timeout), nid in zip(fake.calls, ids):
        assert cmd[1:6] == ["-m", "pytest", "-q", "-p", "no:cacheprovider"] and len(cmd) == 7
        assert cmd[6] == f"{tmp_path / 't' / 'test_a.py'}::{nid.split('::')[1]}"
        assert "-n" not in cmd and 0 < timeout <= ng.RERUN_PER_ID_MIN * 60
    assert "def rerun_alone(" in _SRC and "runner = runner or run\n" in _SRC, "the alone runs go through run(): tree-kill"


def test_no_names_is_not_nothing_failed(tmp_path):
    """THE VACUOUS PASS: 'every failed id passed alone' is true of an EMPTY list. A red suite with no names (the
    results log and the short summary both missing) has nothing to re-run, and that must leave it red."""
    entry = {"result": "red", "failed": 3}
    fake = _FakeRunner({})
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", 1800, runner=fake)
    assert entry["result"] == "red" and entry["rerun"]["skipped"] == "no-names" and not fake.calls
    assert "flaky_ids" not in entry and "flaky_count" not in entry


def test_a_failure_with_no_name_is_never_forgiven(tmp_path):
    """The summary line counts 3 failed and only 2 have names: both pass alone, and the night is still red -- the
    third was never re-run. The 2 that passed are still named apart."""
    entry, ids = _red_entry(tmp_path)
    entry["failed"] = 3
    fake = _FakeRunner({"::test_": _PASS})
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", 1800, runner=fake)
    assert entry["result"] == "red" and entry["rerun"]["unnamed"] == 1
    assert entry["flaky_ids"] == ids and "failed_ids" not in entry


def test_a_broken_night_gets_no_rerun_and_stays_red(tmp_path):
    """THE CAP: more failures than RERUN_MAX_IDS is a broken night, not a flaky one. It stays red at once, with no
    alone run at all -- as does a row whose names were capped at MAX_IDS."""
    entry, ids = _red_entry(tmp_path, n=ng.RERUN_MAX_IDS + 1)
    fake = _FakeRunner({"::test_": _PASS})
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", 1800, runner=fake)
    assert entry["result"] == "red" and entry["rerun"]["skipped"] == "over-cap" and not fake.calls
    assert entry["failed_ids"] == ids and "flaky_ids" not in entry
    entry, _ = _red_entry(tmp_path, n=2)
    entry["failed_ids_total"] = 500
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", 1800, runner=fake)
    assert entry["result"] == "red" and entry["rerun"]["skipped"] == "over-cap" and not fake.calls
    entry, _ = _red_entry(tmp_path, n=ng.RERUN_MAX_IDS)                      # AT the cap is still re-run
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", 1800, runner=fake)
    assert entry["result"] == ng.FLAKY_RESULT and len(fake.calls) == ng.RERUN_MAX_IDS


def test_the_rerun_spends_only_what_the_suite_left_of_its_cap(tmp_path):
    """THE TIME BUDGET holds with the re-run in it: the re-run is paid out of the suite's own --timeout-min, never on
    top, so DEFAULT_TIMEOUT_MIN + PRESUITE_BUDGET_MIN <= TASK_LIMIT_MIN still bounds the whole run. The 11-28 suite
    took 142 min of its 225, which leaves the full 30; a suite that ran to its cap leaves nothing and stays red."""
    cap = ng.DEFAULT_TIMEOUT_MIN
    assert ng.rerun_budget_s(1000.0, cap, 1000.0 + 142 * 60) == ng.RERUN_BUDGET_MIN * 60
    assert ng.rerun_budget_s(1000.0, cap, 1000.0 + (cap - 5) * 60) == 5 * 60
    assert ng.rerun_budget_s(1000.0, cap, 1000.0 + cap * 60) == 0
    assert ng.rerun_budget_s(1000.0, cap, 1000.0 + (cap + 3) * 60) == 0
    for used in range(0, cap + 1, 5):                       # suite + re-run never passes the suite's own cap
        assert used * 60 + ng.rerun_budget_s(0.0, cap, used * 60.0) <= cap * 60
    assert "rerun_budget_s(suite_t0, args.timeout_min, time.time())" in _SRC
    assert _SRC.index("suite_t0 = time.time()") < _SRC.index("rc = run(cmd, log, cwd=kit, env=env, timeout=args.timeout_min * 60")
    entry, ids = _red_entry(tmp_path)
    fake = _FakeRunner({"::test_": _PASS})
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", ng.RERUN_MIN_START_S - 1, runner=fake)
    assert entry["result"] == "red" and entry["rerun"]["skipped"] == "no-time" and not fake.calls


class _Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_an_id_the_budget_ran_out_on_stays_failed(tmp_path, monkeypatch):
    """The budget ends mid-list: the ids never started are NOT flaky. They stay failed as not re-run, the night stays
    red, and one id's cap is never more than the budget left."""
    entry, ids = _red_entry(tmp_path, n=3)
    clock = _Clock()
    fake = _FakeRunner({"::test_": _PASS}, clock=clock, cost=100.0)
    budget = 100.0 + ng.RERUN_MIN_START_S - 1
    rr = ng.rerun_alone(ids, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", budget, runner=fake, clock=clock)
    assert rr["passed"] == ids[:1] and rr["not_run"] == ids[1:] and len(fake.calls) == 1
    assert fake.calls[0][1] == budget
    monkeypatch.setattr(ng, "rerun_alone", lambda *a, **k: dict(rr))          # the judge, given that answer
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", budget)
    assert entry["result"] == "red" and entry["failed_ids"] == ids[1:] and entry["flaky_ids"] == ids[:1]
    assert entry["rerun"]["not_run"] == 2 and entry["rerun"]["ran"] == 1


def test_an_id_that_hangs_alone_is_killed_and_stays_failed(tmp_path):
    entry, ids = _red_entry(tmp_path)
    fake = _FakeRunner({"::test_0": "timeout", "::test_1": _PASS})
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", 1800, runner=fake)
    assert entry["result"] == "red" and entry["failed_ids"] == ids[:1] and entry["flaky_ids"] == ids[1:]
    assert entry["rerun"]["timed_out"] == 1


def test_a_silent_alone_run_never_borrows_the_last_ids_pass(tmp_path):
    """Every alone run appends to ONE log. An id whose run printed nothing (it crashed before pytest spoke) must be
    judged on its own bytes -- read from the tail of the file, it would inherit the '1 passed' of the id before it.
    rc 0 with no summary line is not a pass either."""
    entry, ids = _red_entry(tmp_path)
    fake = _FakeRunner({"::test_0": _PASS, "::test_1": (0, "")})
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", 1800, runner=fake)
    assert entry["result"] == "red" and entry["flaky_ids"] == ids[:1] and entry["failed_ids"] == ids[1:]


def test_a_rerun_that_breaks_leaves_the_first_pass_row_red(tmp_path):
    """The re-run must never cost more than its absence. If its own machinery raises (a log it cannot open, a launcher
    that is gone), the row is exactly what the first pass wrote -- red, every id still named -- plus the reason."""
    entry, ids = _red_entry(tmp_path)

    def broken(*a, **k):
        raise OSError("the launcher is gone")

    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", 1800, runner=broken)
    assert entry["result"] == "red" and entry["failed_ids"] == ids
    assert entry["rerun"]["skipped"] == "error" and "the launcher is gone" in entry["rerun"]["why"]
    assert "flaky_ids" not in entry and "flaky_count" not in entry


def test_an_id_that_is_not_a_test_node_is_not_rerun_and_not_forgiven(tmp_path):
    entry, ids = _red_entry(tmp_path, n=1, kind="error")
    entry["error_ids"].append("t/test_a.py")                                 # a collection error: a FILE
    entry["error"] = 2
    fake = _FakeRunner({"::test_0": _PASS})
    ng.rerun_failures(entry, [tmp_path], tmp_path, _quiet, tmp_path / "rerun.log", 1800, runner=fake)
    assert entry["result"] == "red" and entry["error_ids"] == ["t/test_a.py"] and entry["flaky_ids"] == ids
    assert entry["rerun"]["not_run"] == 1 and len(fake.calls) == 1


def test_main_reruns_only_a_suite_that_ended_with_failures():
    """The helpers existing is not the gate: main() must SPEND the re-run, on rc 1 only. A killed suite keeps its old
    row (names, no re-run: the timeout branch returns first), and the skip ceiling and the lint ratchet go on to judge
    a flaky night exactly as they judge a green one -- or a night that flakes would hide a silenced family."""
    call = _SRC.index("rerun_failures(entry, [got.get(\"rootdir\"), kit.parent, kit], kit, log")
    guard = _SRC.rindex('if entry["result"] == "red":', 0, call)
    assert call - guard < 60, "the re-run runs under the red (rc 1) guard, nowhere else"
    assert _SRC.count("rerun_failures(") == 2, "one definition, one call"
    timeout_branch = _SRC[_SRC.index("except subprocess.TimeoutExpired:\n            entry[\"result\"] = \"timeout\""):call]
    assert "return 1" in timeout_branch and "rerun_" not in timeout_branch
    assert _SRC.index('entry["result"] = "green" if rc == 0 else "red" if rc == 1 else "error"') < guard
    assert 'clean = entry["result"] in BASELINE_RESULTS' in _SRC
    assert 'if clean and entry.get("skipped", 0) > args.skip_ceiling:' in _SRC
    assert 'if clean and isinstance(entry.get("ruff_f"), int):' in _SRC
    assert "return 0 if clean else rc" in _SRC
    assert 'log.path.with_suffix(".rerun.log")' in _SRC, "the alone runs write their own log, never the suite's"


def test_parse_results_reads_the_rootdir_the_ids_are_relative_to(tmp_path):
    p = tmp_path / "r.results.jsonl"
    p.write_text(json.dumps({"ev": "start", "pid": 1, "workers": 6, "rootdir": "C:/gd/ff9-test-gate"}) + "\n"
                 + json.dumps({"id": "t/a.py::bad", "w": "call", "o": "failed", "d": 1.0}) + "\n", encoding="utf-8")
    assert ng.parse_results(p)["rootdir"] == "C:/gd/ff9-test-gate"
    _results(p, [{"id": "t/a.py::bad", "w": "call", "o": "failed", "d": 1.0}])   # an older plugin's log: no rootdir
    assert "rootdir" not in ng.parse_results(p)
    assert 'got.pop("rootdir", None)' in _SRC, "a timeout row is not given the re-run's input as a ledger field"


# ---- the hook READS the new verdict: a flaky night is a one-line note, never the red banner -------------------------
def _run_hook(tmp_path, row):
    """Run the documented hook for real: a throwaway git repo on ``master`` with ``row`` as its latest.json."""
    import shutil as _sh
    sh, git = _sh.which("sh"), _sh.which("git")
    if sh is None or git is None:
        pytest.skip("no sh / git on PATH")
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    subprocess.run([git, "init", "-q", str(repo)], check=True, capture_output=True)
    subprocess.run([git, "-C", str(repo), "symbolic-ref", "HEAD", "refs/heads/master"], check=True, capture_output=True)
    (repo / ".test-gate").mkdir()
    (repo / ".test-gate" / "latest.json").write_text(json.dumps(row, indent=2) + "\n", encoding="utf-8")
    hook = tmp_path / "post-merge"
    hook.write_text(_hook_template(), encoding="utf-8", newline="\n")
    p = subprocess.run([sh, str(hook)], cwd=str(repo), capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return p.stdout


def _stamp():
    from datetime import datetime
    return datetime.now().isoformat(timespec="seconds")


def test_the_hook_prints_a_flaky_night_as_a_short_note_naming_the_count(tmp_path):
    out = _run_hook(tmp_path, {"timestamp": _stamp(), "result": "flaky", "mode": "full", "flaky_count": 5,
                               "flaky_ids": ["a::b"], "failed": 5})
    assert "flaky" in out and "5 test(s)" in out and "no triage owed" in out
    assert "NOT GREEN" not in out and "!!" not in out and len(out.strip().splitlines()) == 1


def test_the_hook_still_banners_a_red_night_and_says_what_passed_alone(tmp_path):
    out = _run_hook(tmp_path, {"timestamp": _stamp(), "result": "red", "mode": "full", "flaky_count": 5,
                               "failed_ids": ["a::real"], "failed": 6})
    assert "THE NIGHTLY GATE IS NOT GREEN: result=red" in out and "TRIAGE BEFORE ANY" in out
    assert "RE-RAN each failure alone" in out and "5 other" in out and "did pass alone" in out
    assert "Nothing in this row was re-run alone" not in out


def test_the_hook_never_claims_a_rerun_that_did_not_happen(tmp_path):
    """THE BANNER MUST NOT LIE AT THE MOMENT OF TRIAGE. Found by running the new hook on the real 11-28 row, which an
    older script wrote: the banner said the gate had 'already re-run each failure alone' and it had not. The same was
    true of a capped night (``rerun.skipped``) and a killed suite. ``flaky_count`` is in a row only when the re-run
    really ran, so the banner keys on it -- and a re-run where NOTHING passed alone (count 0) still counts as one."""
    for name, row in (("legacy", {"result": "red", "failed_ids": ["a::b"], "failed": 6}),
                      ("capped", {"result": "red", "failed_ids": ["a::b"], "rerun": {"skipped": "over-cap", "ids": 73}}),
                      ("killed", {"result": "timeout", "failed_ids": ["a::b"], "finished": False})):
        out = _run_hook(tmp_path / name, {"timestamp": _stamp(), "mode": "full", **row})
        assert f"NOT GREEN: result={row['result']}" in out and "TRIAGE BEFORE ANY" in out, name
        assert "Nothing in this row was re-run alone" in out and "RE-RAN" not in out, name
    out = _run_hook(tmp_path / "none-passed", {"timestamp": _stamp(), "result": "red", "flaky_count": 0,
                                               "failed_ids": ["a::b"], "rerun": {"ran": 1, "passed_alone": 0}})
    assert "RE-RAN each failure alone" in out and "0 other" in out and "Nothing in this row" not in out


def test_the_hook_keeps_green_calm_and_every_other_result_loud(tmp_path):
    assert _run_hook(tmp_path / "g", {"timestamp": _stamp(), "result": "green"}).strip().startswith(
        "[test-gate] last nightly gate: green")
    out = _run_hook(tmp_path / "t", {"timestamp": _stamp(), "result": "lint-up", "ruff_f": 110})
    assert "NOT GREEN: result=lint-up" in out and "REVERT the" in out and out.count("!! ====") == 2
