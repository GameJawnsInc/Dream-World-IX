"""Nightly full-suite test gate for ff9mapkit -- runs the WHOLE pytest suite against master, once,
serially, in a dedicated permanently-provisioned worktree, and writes a machine-readable ledger.

Why this exists (see tools/nightly_gate.md for the full story + setup instructions):
  * The full suite is ~45 min serial and blows up to hours when several sessions run it
    concurrently (shared p0data*.bin I/O contention -- see memory project-ff9-test-suite-perf).
  * Protocol: sessions run only their domain's test files before merging to master; THIS script
    is the one place the full suite runs, nightly, with zero contention and nobody waiting on it.

Moving parts:
  * Gate worktree  (default C:\\gd\\ff9-test-gate)  -- detached checkout re-pointed at master each
    run; provisioned ONCE (templates + fixtures + .ff9mapkit-cache) and kept, so the worktree
    skip-trap (byte-level tests silently not collecting) can't produce a false green here.
  * State dir      (<main repo>\\.test-gate\\, gitignored) -- lock, ledger.jsonl (append-only run
    history), latest.json (most recent result -- what sessions read), runs/<ts>.log (full output).

Modes:
  py tools/nightly_gate.py                  # full gated run (what the scheduled task executes)
  py tools/nightly_gate.py --smoke          # everything EXCEPT the suite run (provision + collect check)
  py tools/nightly_gate.py --register-task  # create/refresh the Windows scheduled task (see --at)
  py tools/nightly_gate.py --unregister-task

The collect-count floor (--collect-floor) is the guard against the worktree skip-trap: if fewer
tests collect than the floor, provisioning is incomplete and the run ABORTS as 'collect-short'
instead of minting a false green.

A suite that ends with failures is not judged on that pass alone: each failed id is re-run ALONE
(one serial pytest per id, the way a triage did it by hand) before the verdict is written. What
fails again is 'red'; a night whose every failure passes alone is 'flaky' (see FLAKY_RESULT).
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

TASK_NAME = "FF9 nightly test gate"
DEFAULT_MAIN = Path(r"C:\gd\Dream-World-IX")
DEFAULT_GATE = Path(r"C:\gd\ff9-test-gate")
# The subset of .ff9mapkit-cache worth seeding from the main repo (per project-ff9-test-suite-perf;
# deploy/deploysnap are live deploy state and deliberately NOT copied into the gate).
CACHE_SEED = ["fields", "thumbs", "model_thumbs", "battlemap", "worldstock.json"]
# THE TIME BUDGET. Task Scheduler hard-kills the task at TASK_LIMIT_MIN -- and a kill there skips main()'s
# `finally`, so the night leaves NO ledger row at all (worse than a timeout row). The suite cap must therefore
# fit inside it with room for the pre-suite steps (collect ~1.5 min, measured up to 84 s) and the post-kill
# teardown + ledger write. 225 (was 180): the 2026-11-07 run reached 98% at 180 min, so it needed ~184; the
# suite has been growing ~250-290 s of wall per night since 2026-10-24 (nightly_gate.md, "The time budget").
TASK_LIMIT_MIN = 240
PRESUITE_BUDGET_MIN = 15
DEFAULT_TIMEOUT_MIN = 225
# THE SCHEDULER. xdist's default ``load`` hands a worker up to (pending / workers / 2) CONSECUTIVE tests and never takes
# them back, so a run of slow neighbours lands on one worker: on 2026-11-09 gw4 got the adjacent test_coop_world_{battle,
# follow,wait,walk} files (497 tests, ~12,250 s) and the whole night waited on it -- busy 12,397 s on gw4 against 5,033-
# 7,074 s on the other five. ``worksteal`` lets an idle worker take half of the busiest one's queue. Replaying that night's
# per-test times through both schedulers (the ``load`` replay reproduced every worker's busy time within 4 s) gives
# 12,397 s under ``load`` and 6,989 s under ``worksteal`` (nightly_gate.md, "The time budget").
DEFAULT_DIST = "worksteal"
# THE ALONE RE-RUN. The paced stand-in families (test_coop_world_*, test_harness*.py) race real-time waits, and under
# the suite's own `-n 6` load a few lose each night: 2026-11-10..20 ran ONE sha for eleven nights and a different 3-9
# ids went red each night; on 11-28 five of six reds passed alone 3 of 3. Every triage did the same thing by hand --
# re-run each failed id alone, watch it pass -- and a ledger that is red every morning stops carrying information. So
# the gate does that re-run itself, before it writes the verdict (nightly_gate.md, "A failure is re-run alone").
#: the verdict of a night whose EVERY first-pass failure passed alone. Not `green`: the suite did not pass as run, and
#: the row keeps the names (`flaky_ids`). Not `red`: nothing fails when run the way a triage would run it.
FLAKY_RESULT = "flaky"
#: the results that are a CLEAN full suite -- what the collect floor and the lint ratchet take as their baseline, and
#: what the skip ceiling and the lint ratchet go on to judge. A flake-only night counts: its collection is as whole as
#: a green night's, and a baseline that advanced only on plain green stopped advancing on 2026-11-01, so by 11-28 the
#: "self-ratcheting" floor sat at 85% of collection (15,133 of 17,787) -- the same rot by another road.
BASELINE_RESULTS = ("green", FLAKY_RESULT)
#: more first-pass failures than this is a broken night, not a flaky one: it stays `red` with NO re-run. The flake
#: nights of 2026-11-09..28 had 3-11; the 11-08 night that died red had 73.
RERUN_MAX_IDS = 20
#: the whole re-run's wall cap, in minutes. It is spent out of what the suite LEFT of its own cap, never on top of it
#: (:func:`rerun_budget_s`), so the task limit above is untouched. The 11-28 night's five flaky ids take ~350 s alone.
RERUN_BUDGET_MIN = 30
#: one id's cap alone, in minutes (the slowest single test took 671 s under the suite's full load on 2026-11-28)
RERUN_PER_ID_MIN = 15
#: an id is not STARTED with less than this many seconds of budget left: it would be killed mid-test and read as a
#: failure it never had the time to disprove. It is left in ``failed_ids`` as not re-run instead.
RERUN_MIN_START_S = 60


# ---- path resolution ------------------------------------------------------------------------------
def resolve_main_repo() -> Path:
    env = os.environ.get("FF9_MAIN_REPO")
    if env:
        return Path(env)
    # Derive from wherever this script lives: its repo's common git dir's parent is the main repo,
    # regardless of whether the script runs from the main repo, an agent worktree, or the gate.
    here = Path(__file__).resolve().parent
    try:
        out = subprocess.run(
            ["git", "-C", str(here), "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True, text=True, timeout=30)
        if out.returncode == 0:
            common = Path(out.stdout.strip())
            if common.name == ".git":
                return common.parent
    except OSError:
        pass
    return DEFAULT_MAIN


def gate_worktree() -> Path:
    return Path(os.environ.get("FF9_GATE_WORKTREE") or DEFAULT_GATE)


# ---- tiny infra -----------------------------------------------------------------------------------
class Log:
    """Append to the run log file AND echo to stdout."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.fh = open(path, "a", encoding="utf-8", errors="replace")
        self.path = path

    def __call__(self, msg: str) -> None:
        line = f"[{datetime.now():%H:%M:%S}] {msg}"
        print(line, flush=True)
        self.fh.write(line + "\n")
        self.fh.flush()


def pid_alive(pid: int) -> bool:
    """Windows-safe liveness probe. NEVER use os.kill(pid, 0) here -- on Windows that TERMINATES."""
    if os.name != "nt":                                   # POSIX: signal 0 only probes, it never kills there
        try:
            os.kill(int(pid), 0)
        except ProcessLookupError:
            return False
        except OSError:
            return True   # EPERM: exists but not ours -> alive, don't steal the lock
        return True
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    try:
        h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    except OSError:
        return True  # can't tell -> assume alive, don't steal the lock
    if h:
        ctypes.windll.kernel32.CloseHandle(h)
        return True
    return ctypes.get_last_error() == 5  # ERROR_ACCESS_DENIED -> exists but protected


def acquire_lock(lock: Path, log) -> bool:
    lock.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, json.dumps({"pid": os.getpid(), "started": datetime.now().isoformat()}).encode())
            os.close(fd)
            return True
        except FileExistsError:
            try:
                holder = json.loads(lock.read_text(encoding="utf-8", errors="replace"))
                pid = int(holder.get("pid", -1))
            except (ValueError, OSError):
                pid = -1
            if pid > 0 and pid_alive(pid):
                log(f"another gate run is in progress (pid {pid}, lock {lock}) -- exiting.")
                return False
            log(f"removing stale lock (pid {pid} not alive).")
            try:
                lock.unlink()
            except OSError:
                return False
    return False


def kill_tree(pid: int, log) -> None:
    """Kill ``pid`` AND every process under it. ``Popen.kill`` is TerminateProcess on the one child -- the ``py``
    launcher -- and the xdist workers below it outlived the 2026-11-08 kill by three minutes, still writing into the
    suite log and still counted as live pytest by benchguard. ``taskkill /T`` walks the parent-pid tree. (Windows
    only, like the gate; elsewhere the caller's own ``Popen.kill`` is all there is.)"""
    if os.name != "nt":
        return
    p = subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, text=True)
    log(f"taskkill /T /F /PID {pid}: rc={p.returncode} {(p.stdout or p.stderr).strip()[:300]}")


def run(cmd, log, cwd=None, env=None, timeout=None, tee_to=None, before_kill=None):
    """Run a child, streaming combined output to the run log (and optionally a separate file). On ``timeout`` the
    WHOLE process tree is killed (:func:`kill_tree`) and ``subprocess.TimeoutExpired`` is raised, as before.
    ``before_kill`` is called once the timeout has expired and BEFORE anything is killed: the last moment at which
    what the child has written is still its own account, not the kill's (:func:`file_size` is what main() takes)."""
    log(f"$ {' '.join(str(c) for c in cmd)}" + (f"   (cwd={cwd})" if cwd else ""))
    sink = open(tee_to, "a", encoding="utf-8", errors="replace") if tee_to else log.fh
    try:
        p = subprocess.Popen([str(c) for c in cmd], cwd=str(cwd) if cwd else None, env=env,
                             stdout=sink, stderr=subprocess.STDOUT)
        try:
            return p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            if before_kill is not None:
                before_kill()
            kill_tree(p.pid, log)
            p.kill()
            try:
                p.wait(timeout=60)
            except subprocess.TimeoutExpired:
                pass
            raise
    finally:
        if tee_to:
            sink.close()


def file_size(path: Path) -> int:
    """``path``'s size in bytes now; 0 when it does not exist (yet)."""
    try:
        return path.stat().st_size
    except OSError:
        return 0


def child_env() -> dict:
    """The suite's environment: inherit, but STRIP FF9MAPKIT_DATA -- it redirects both the template
    data dir AND the cache dir, and using it as a provisioning remedy is a documented foot-gun
    (writes land wherever it points). The gate worktree is provisioned for real instead."""
    env = dict(os.environ)
    env.pop("FF9MAPKIT_DATA", None)
    env["FF9MAPKIT_REQUIRE_INSTALL"] = "1"   # install-gated pins (test_guest_traversal_install.py) FAIL here, never skip
    return env


# ---- gate worktree management ---------------------------------------------------------------------
def ensure_gate_worktree(main: Path, gate: Path, log) -> None:
    if not (gate / ".git").exists():
        if gate.exists() and any(gate.iterdir()):
            raise SystemExit(f"{gate} exists but is not a git worktree -- move it aside or set FF9_GATE_WORKTREE.")
        log(f"creating gate worktree at {gate} (detached at master)")
        rc = run(["git", "-C", main, "worktree", "add", "--detach", gate, "master"], log)
        if rc != 0:
            raise SystemExit("git worktree add failed -- see log.")


def checkout_master(gate: Path, log) -> str:
    # --force: a crashed run may leave tracked-file dirt; ignored files (templates/fixtures/cache)
    # are never touched by checkout, so provisioning survives.
    rc = run(["git", "-C", gate, "checkout", "--force", "--detach", "master"], log)
    if rc != 0:
        raise SystemExit("checkout of master failed -- see log.")
    sha = subprocess.run(["git", "-C", str(gate), "rev-parse", "--short", "HEAD"],
                         capture_output=True, text=True).stdout.strip()
    log(f"gate worktree at master ({sha})")
    return sha


# ---- provisioning ---------------------------------------------------------------------------------
def templates_present(kit: Path) -> bool:
    p = subprocess.run([py_exe(), "-c", "from ff9mapkit import provision; print(provision.templates_present())"],
                       cwd=str(kit), env=child_env(), capture_output=True, text=True)
    return p.stdout.strip().endswith("True")


def provision(main: Path, gate: Path, log) -> None:
    kit = gate / "ff9mapkit"
    if not templates_present(kit):
        log("templates absent -- running extract-templates (reads YOUR install, read-only; one-time)")
        rc = run([py_exe(), "-m", "ff9mapkit", "extract-templates"], log, cwd=kit, env=child_env(),
                 timeout=1800)
        if rc != 0 or not templates_present(kit):
            raise SystemExit("extract-templates failed -- the gate cannot run without provisioning.")
    else:
        log("templates present")

    # Seed .ff9mapkit-cache from the main repo (a third asset set extract-templates does NOT build).
    gate_cache = kit / ".ff9mapkit-cache"
    main_cache = main / "ff9mapkit" / ".ff9mapkit-cache"
    if not gate_cache.is_dir() and main_cache.is_dir():
        log(f"seeding .ff9mapkit-cache from {main_cache}")
        gate_cache.mkdir(parents=True)
        for name in CACHE_SEED:
            src = main_cache / name
            if src.is_dir():
                shutil.copytree(src, gate_cache / name)
            elif src.is_file():
                shutil.copy2(src, gate_cache / name)


# ---- pytest ---------------------------------------------------------------------------------------
def py_exe() -> str:
    return shutil.which("py") or sys.executable


def xdist_available(kit: Path) -> bool:
    return subprocess.run([py_exe(), "-c", "import xdist"], cwd=str(kit), env=child_env(),
                          capture_output=True).returncode == 0


def collect_count(kit: Path, log, run_log: Path) -> tuple:
    """``(n, rc)`` -- the collected-test count AND the collect pass's exit code. The rc must reach the
    caller: a collection ERROR (a module that fails to import) leaves a count that clears the floor while
    part of the suite silently isn't in it -- counting alone reads that as healthy."""
    # Both trees explicitly (pytest ignores testpaths when cwd is not the rootdir); must match the suite
    # cmd below or the collect floor measures a different set than the run.
    rc = run([py_exe(), "-m", "pytest", "--collect-only", "-q", ".", str(kit.parent / "docsite")],
             log, cwd=kit, env=child_env(),
             timeout=1200, tee_to=run_log)
    tail = run_log.read_text(encoding="utf-8", errors="replace")[-4000:]
    m = re.findall(r"(\d+) tests? collected", tail)
    n = int(m[-1]) if m else 0
    log(f"collected {n} tests (pytest rc={rc})")
    return n, rc


def parse_ruff_count(text: str):
    """The finding count in a ``ruff check`` transcript: ``Found N error(s)`` -> N, ``All checks
    passed!`` -> 0, and None when ruff itself is absent (``No module named ruff``) or the transcript
    is unreadable -- the gate then records nothing and never reds a run over a missing linter."""
    if "No module named ruff" in text:
        return None
    m = re.findall(r"Found (\d+) errors?", text)
    if m:
        return int(m[-1])
    if "All checks passed" in text:
        return 0
    return None


def ruff_f_count(kit: Path, log, run_log: Path):
    """``ruff check --select F`` over the PACKAGE (ff9mapkit/ff9mapkit), as a count. Pyflakes only --
    undefined names, unused imports/variables, placeholder-less f-strings -- near pure-signal on 238k
    lines (the ``[tool.ruff]`` block in pyproject.toml says why style rules stay off). The count is a
    RATCHET, not a bar: the ledger's last full clean run is the baseline and only an INCREASE is a verdict
    (``lint-up``), so the 100-odd findings it was seeded with are frozen, not a to-do list. None when
    ruff is not installed (the [dev] extra ships it): logged, never a red run."""
    rc = run([py_exe(), "-m", "ruff", "check", "--select", "F", "--no-cache", "--output-format", "concise",
              "ff9mapkit"], log, cwd=kit, env=child_env(), timeout=600, tee_to=run_log)
    text = run_log.read_text(encoding="utf-8", errors="replace")[-4000:]
    n = parse_ruff_count(text)
    if n is None:
        log(f"ruff F: not measured (rc={rc}) -- ruff missing or failed; `py -m pip install ruff` (the "
            f"[dev] extra). The lint ratchet is skipped this run, never a verdict.")
    else:
        log(f"ruff F: {n} findings in ff9mapkit/ff9mapkit (pyflakes)")
    return n


def last_green_field(state: Path, key: str):
    """The most recent FULL CLEAN run's ``key`` from ``ledger.jsonl`` (None when no such row carries
    it). Clean is :data:`BASELINE_RESULTS`: green, or flaky -- a night whose every first-pass failure
    passed alone ran the whole collection, so it is as good a baseline as a green one. Narrowed/smoke
    rows and other results are not baselines -- a narrowed run's count reflects its filter, and a red
    run may have died before collecting everything. A clean row that PREDATES the key is skipped, not
    read as zero: a ratchet bootstraps from the first run that measured."""
    try:
        lines = (state / "ledger.jsonl").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    for ln in reversed(lines):
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if e.get("result") in BASELINE_RESULTS and e.get("mode") == "full" and isinstance(e.get(key), int):
            return e[key]
    return None


def last_green_collected(state: Path):
    """The last full clean run's ``collected`` -- the collect floor's baseline."""
    return last_green_field(state, "collected")


def effective_collect_floor(static_floor: int, state: Path, log) -> int:
    """The collect floor that actually guards: the static ``--collect-floor``, RATCHETED up to 98% of the
    last full clean run's own collection (green or flaky: BASELINE_RESULTS). The static default is a
    bootstrap value and it ROTS AS THE SUITE GROWS -- nightly_gate.md said 'raise it as collected rises'
    and nobody did: at 8418 collected the shipped 6500 admitted a 1900-test silent drop, four times the
    479-test worktree skip-trap this guard was BUILT for. Deriving from the gate's own ledger makes the doc's law self-enforcing. A deliberate
    suite shrink beyond 2% fails loud as collect-short; pass ``--no-dynamic-floor`` for that one run."""
    prev = last_green_collected(state)
    if prev is None:
        return static_floor
    dyn = int(prev * 0.98)
    if dyn > static_floor:
        log(f"collect floor: {dyn} (98% of the last full clean run's {prev}; static {static_floor} is the bootstrap)")
        return dyn
    return static_floor


def parse_summary(run_log: Path) -> dict:
    """The suite's counts. From pytest's final summary line when the tail has one (:func:`final_counts`): a sweep of
    the whole tail also reads a ``FAILED ... - AssertionError: got 3 errors`` line, and a count it invents there is a
    failure no list can name -- which holds a flake-only night red. The sweep stays as the fallback."""
    tail = run_log.read_text(encoding="utf-8", errors="replace")[-4000:]
    counts = final_counts(tail)
    if counts:
        return counts
    for n, word in re.findall(r"(\d+) (passed|failed|skipped|errors?|xfailed|xpassed|deselected)", tail):
        counts[word.rstrip("s") if word.startswith("error") else word] = int(n)
    return counts


# ---- the kill-proof results log (tools/gate_plugin/ff9_gate_results.py) --------------------------------
PLUGIN_DIR = Path(__file__).resolve().parent / "gate_plugin"
PLUGIN_NAME = "ff9_gate_results"
#: the most ids one ledger row names per kind; past it the row says how many it left out (``*_ids_total``)
MAX_IDS = 200
#: how many ``runs/*.results.jsonl`` to keep (~2 MB each at 16.5k tests)
KEEP_RESULTS = 30


def plugin_args(results: Path, env: dict, log):
    """The suite-command tokens that load the results plugin, with ``env``'s PYTHONPATH extended to reach it --
    or ``[]`` (logged) when the plugin file is missing, so an old checkout still runs, just without the log.

    ⚠ ONE token, ``--gate-results=PATH`` -- never ``--gate-results PATH``. An xdist worker sizes its rootdir before
    the plugin's option is registered, so a separate value reads as a positional path there: the worker's rootdir
    becomes the common ancestor of the tests and the log (for the nightly's gate + state dirs, ``C:\\gd``), and with
    a large ancestor the workers stalled in collection and ran nothing (measured 2026-11-08: 0 tests in 45 s)."""
    if not (PLUGIN_DIR / f"{PLUGIN_NAME}.py").is_file():
        log(f"!! results plugin missing ({PLUGIN_DIR}) -- a killed run will not name its failures")
        return []
    env["PYTHONPATH"] = os.pathsep.join(p for p in (str(PLUGIN_DIR), env.get("PYTHONPATH")) if p)
    return ["-p", PLUGIN_NAME, f"--gate-results={results}"]


def parse_results(path: Path, upto=None) -> dict:
    """Read a results log into ledger fields, counting REPORTS the way pytest's own summary line does: a failed call
    (or an xdist worker crash, phase ``???``) is ``failed``; a failed setup or teardown, or a collection error, is
    ``error``; ``completed`` is how many distinct tests reached an outcome; ``finished`` is False when the
    session-finish record never came -- the run was killed. ``slowest_files`` sums setup + call time per file, top 10;
    ``worker_busy_s`` sums it per xdist worker (a wide spread is a scheduling tail, not a slow suite). ``rootdir`` is
    what the ids are relative to (the start record's) and ``suite_collected`` is how many tests the session itself
    collected (the finish record's); both are absent on a log an older plugin wrote. Torn or non-JSON lines (a kill
    mid-write) are skipped. ``{}`` when the file is absent.

    ``upto`` reads only the first ``upto`` bytes: the log as it stood when a kill BEGAN. ``taskkill /T`` takes the
    workers before the xdist controller, and a controller that outlives its worker by a few milliseconds records the
    test that worker was merely RUNNING as a crash -- a ``???`` failed row for a test that had not failed (measured
    2026-11-28: the row lands 60 ms after the worker dies). A killed night has up to one such test per worker."""
    try:
        data = path.read_bytes()
    except OSError:
        return {}
    lines = (data if upto is None else data[:upto]).decode("utf-8", errors="replace").splitlines()
    counts, failed, errors, done, per_file, per_worker = {}, [], [], set(), {}, {}
    finished, rootdir, suite_collected = False, None, None
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(r, dict):
            continue
        if r.get("ev") == "finish":
            finished = True
            if isinstance(r.get("collected"), int):
                suite_collected = r["collected"]
            continue
        if r.get("ev") == "start":
            rootdir = r.get("rootdir") or rootdir
            continue
        nid, w, o = r.get("id"), r.get("w"), r.get("o")
        if not nid or not o:
            continue
        if w in ("call", "???"):
            kind = o
        elif o == "failed":                                    # setup / teardown / collect
            kind = "error"
        elif w == "setup":                                     # a skip (or xfail) decided before the call
            kind = o
        else:
            continue
        counts[kind] = counts.get(kind, 0) + 1
        if kind == "failed" and nid not in failed:
            failed.append(nid)
        elif kind == "error" and nid not in errors:
            errors.append(nid)
        if w in ("call", "setup", "???"):
            done.add(nid)
        f = nid.split("::")[0]
        spent = float(r.get("d") or 0) + float(r.get("s") or 0)
        per_file[f] = per_file.get(f, 0.0) + spent
        if r.get("wk"):
            per_worker[r["wk"]] = per_worker.get(r["wk"], 0.0) + spent
    out = dict(counts)
    out["completed"] = len(done)
    out["finished"] = finished
    out["failed_ids"] = failed[:MAX_IDS]
    out["error_ids"] = errors[:MAX_IDS]
    if len(failed) > MAX_IDS:
        out["failed_ids_total"] = len(failed)
    if len(errors) > MAX_IDS:
        out["error_ids_total"] = len(errors)
    out["slowest_files"] = [[f, round(s, 1)] for f, s in sorted(per_file.items(), key=lambda kv: -kv[1])[:10]]
    if per_worker:
        out["worker_busy_s"] = {k: round(v) for k, v in sorted(per_worker.items())}
    if rootdir:
        out["rootdir"] = rootdir
    if suite_collected is not None:
        out["suite_collected"] = suite_collected
    return out


def parse_short_summary(run_log: Path) -> dict:
    """The ``FAILED <id>`` / ``ERROR <id>`` lines of pytest's short test summary (``-rfE``) -- the names a COMPLETE run
    prints, the fallback when the results log is missing. A killed run printed none: that is what the log is for."""
    text = run_log.read_text(encoding="utf-8", errors="replace")
    cut = text.rfind("short test summary info")
    if cut < 0:
        return {}
    failed, errors = [], []
    for kind, nid in re.findall(r"^(FAILED|ERROR) (\S+)", text[cut:], re.M):
        (failed if kind == "FAILED" else errors).append(nid)
    return {"failed_ids": failed[:MAX_IDS], "error_ids": errors[:MAX_IDS]}


def prune_results(runs: Path, keep: int = KEEP_RESULTS) -> None:
    """Keep the newest ``keep`` results logs (names sort by their timestamp); the text logs stay forever."""
    for old in sorted(runs.glob("*.results.jsonl"))[:-keep]:
        try:
            old.unlink()
        except OSError:
            pass


# ---- the alone re-run: a failure that passes ALONE is a flake, not a red -------------------------------
_SUMMARY_LINE = re.compile(
    r"^.*\b\d+ (?:passed|failed|skipped|errors?|xfailed|xpassed|deselected)\b[^\n]* in \d[\d.]*s\b.*$", re.M)


def final_counts(text: str) -> dict:
    """The counts on pytest's LAST summary line in ``text`` (``1 passed, 2 warnings in 3.21s``), and that line only:
    ``parse_summary`` sweeps a whole tail for count words, which a traceback or a captured print can also hold.
    ``{}`` when the run printed no summary line at all -- it crashed, or it was killed."""
    lines = _SUMMARY_LINE.findall(text)
    if not lines:
        return {}
    counts = {}
    for n, word in re.findall(r"(\d+) (passed|failed|skipped|errors?|xfailed|xpassed|deselected)", lines[-1]):
        counts[word.rstrip("s") if word.startswith("error") else word] = int(n)
    return counts


def passed_alone(rc, counts: dict) -> bool:
    """Did one alone run PASS: exit code 0 AND a summary line that reads exactly ``1 passed`` -- one test ran, and it
    passed. The exit code alone would forgive too much: pytest exits 0 for a test that SKIPPED alone. A count other
    than one is not this failure's re-run: a failed CLASS collect carries an id (``file.py::TestC``) that selects the
    whole class, and five passes there say nothing about the error that was reported."""
    return rc == 0 and counts == {"passed": 1}


def node_arg(nid: str, roots):
    """The pytest argument that selects exactly the test ``nid``: its file made absolute under the first of ``roots``
    that holds it, plus the rest of the id. None when ``nid`` is not a test node (no ``::`` -- a module-level
    collection error names a whole FILE, and running a file is not re-running that failure) or when none of the
    roots holds its file. A None is never re-run, so it is never forgiven."""
    file_part, sep, rest = nid.partition("::")
    if not sep or not rest:
        return None
    for root in roots:
        if root and (Path(root) / file_part).is_file():
            return f"{Path(root) / file_part}::{rest}"
    return None


def rerun_budget_s(suite_started: float, timeout_min: float, now: float) -> float:
    """The seconds the alone re-run may spend: RERUN_BUDGET_MIN, or whatever the suite left of ITS cap if that is
    less. The re-run draws on the suite's ``--timeout-min``, never on top of it, so the whole run still ends inside
    DEFAULT_TIMEOUT_MIN + PRESUITE_BUDGET_MIN <= TASK_LIMIT_MIN and Task Scheduler never kills it before the ledger
    row is written. A suite that ran to its cap leaves nothing, and such a night stays red."""
    return max(0.0, min(RERUN_BUDGET_MIN * 60.0, suite_started + timeout_min * 60.0 - now))


def rerun_alone(ids, roots, kit: Path, log, rerun_log: Path, budget_s: float, runner=None, clock=time.time) -> dict:
    """Re-run each of ``ids`` ALONE: one pytest process per node id, serial, no xdist, from ``kit`` -- the command a
    triage types (``py -m pytest -q -p no:cacheprovider <node id>`` from ``ff9mapkit/``). Every child goes through
    :func:`run`, so an id that hangs is killed with its whole tree at its cap. All output lands in ``rerun_log``; the
    suite's own log is not touched, so each first-pass failure stays where it was printed.

    Returns ``{"passed", "failed", "timed_out", "not_run"}`` (lists of ids) and ``"seconds"``. Only ``passed`` is
    forgiven. ``not_run`` is an id that is not a test node, whose file was not found, or that the budget ran out on."""
    runner = runner or run
    out = {"passed": [], "failed": [], "timed_out": [], "not_run": []}
    t0 = clock()
    env = child_env()
    for nid in ids:
        arg = node_arg(nid, roots)
        left = t0 + budget_s - clock()
        if arg is None:
            out["not_run"].append(nid)
            log(f"   not re-run (not a test node, or its file is not under {[str(r) for r in roots if r]}): {nid}")
            continue
        if left < RERUN_MIN_START_S:
            out["not_run"].append(nid)
            log(f"   not re-run (the re-run budget is spent: {left:.0f} s left): {nid}")
            continue
        with open(rerun_log, "a", encoding="utf-8", errors="replace") as fh:
            fh.write(f"\n=== alone: {nid}\n")
        start = rerun_log.stat().st_size
        t1 = clock()
        try:
            rc = runner([py_exe(), "-m", "pytest", "-q", "-p", "no:cacheprovider", arg], log, cwd=kit, env=env,
                        timeout=min(RERUN_PER_ID_MIN * 60.0, left), tee_to=rerun_log)
        except subprocess.TimeoutExpired:
            out["timed_out"].append(nid)
            log(f"   TIMED OUT alone after {clock() - t1:.0f} s (killed): {nid}")
            continue
        with open(rerun_log, "rb") as fh:                      # this id's OWN output, never the id before it
            fh.seek(start)
            counts = final_counts(fh.read().decode("utf-8", errors="replace"))
        ok = passed_alone(rc, counts)
        out["passed" if ok else "failed"].append(nid)
        log(f"   {'passed alone' if ok else 'FAILED AGAIN alone'} ({clock() - t1:.0f} s, rc={rc}, {counts}): {nid}")
    out["seconds"] = round(clock() - t0, 1)
    return out


def rerun_failures(entry: dict, roots, kit: Path, log, rerun_log: Path, budget_s: float, runner=None) -> None:
    """Re-run a red suite's failures alone and fold the answer into its ledger row, in place.

    ``failed_ids`` / ``error_ids`` keep only what did NOT pass alone (it failed again, timed out, or was not re-run);
    what passed alone moves to ``flaky_ids``. ``failed`` / ``error`` stay the suite's own first-pass counts, and the
    first-pass tracebacks stay in the suite log. The row's ``result`` becomes :data:`FLAKY_RESULT` only when EVERY
    first-pass failure passed alone, every failure had a name, and the suite ran WHOLE (``completed`` reached
    ``suite_collected``) -- anything else leaves it ``red``.

    Three nights get no re-run and stay red as they are: no failure has a name (nothing to re-run is not "nothing
    failed"), more than RERUN_MAX_IDS failed (a broken night stays red quickly), or the suite left no time. A re-run
    that itself raises leaves the row as the first pass wrote it, red, with the reason in ``rerun``."""
    ids = []
    for nid in entry.get("failed_ids", []) + entry.get("error_ids", []):
        if nid not in ids:
            ids.append(nid)
    # a failure the summary line COUNTS but no list names can never be re-run, so it can never be forgiven either
    unnamed = sum(max(0, int(entry.get(n) or 0) - len(entry.get(k, [])))
                  for n, k in (("failed", "failed_ids"), ("error", "error_ids")))
    # THE WHOLE SUITE: xdist stops a session after workers * 4 worker deaths and still exits 1, with every test it
    # had not handed out never run. Those tests have no row and no name; if the few that crashed pass alone, the
    # night would read flaky over a suite that mostly did not run. So a flaky verdict needs the proof that every
    # collected test reached an outcome -- and no proof (an old plugin, no results log) is not a proof.
    ran, of = entry.get("completed"), entry.get("suite_collected")
    whole = isinstance(ran, int) and isinstance(of, int) and of > 0 and ran >= of
    why = None
    if not ids:
        why = "no-names"
    elif len(ids) > RERUN_MAX_IDS or "failed_ids_total" in entry or "error_ids_total" in entry:
        why = "over-cap"
    elif budget_s < RERUN_MIN_START_S:
        why = "no-time"
    if why:
        entry["rerun"] = {"skipped": why, "ids": len(ids), "max_ids": RERUN_MAX_IDS, "budget_s": round(budget_s)}
        log(f"no alone re-run ({why}): {len(ids)} named failure(s), cap {RERUN_MAX_IDS}, {budget_s:.0f} s of budget "
            f"-- the night stays red.")
        return
    log(f"re-running {len(ids)} failed id(s) ALONE, serial (budget {budget_s:.0f} s; output -> {rerun_log})")
    try:
        rr = rerun_alone(ids, roots, kit, log, rerun_log, budget_s, runner=runner)
    except Exception as exc:                                   # the re-run broke, not the suite: judge the first pass
        entry["rerun"] = {"skipped": "error", "ids": len(ids), "why": f"{type(exc).__name__}: {exc}"[:300]}
        log(f"!! the alone re-run itself failed ({entry['rerun']['why']}) -- the night stays red on its first pass.")
        return
    flaky = [nid for nid in ids if nid in rr["passed"]]
    for key in ("failed_ids", "error_ids"):
        kept = [nid for nid in entry.get(key, []) if nid not in flaky]
        if kept:
            entry[key] = kept
        else:
            entry.pop(key, None)
    if flaky:
        entry["flaky_ids"] = flaky
    entry["flaky_count"] = len(flaky)
    entry["rerun"] = {"ran": len(ids) - len(rr["not_run"]), "passed_alone": len(flaky),
                      "failed_again": len(rr["failed"]), "timed_out": len(rr["timed_out"]),
                      "not_run": len(rr["not_run"]), "seconds": rr["seconds"]}
    if unnamed:
        entry["rerun"]["unnamed"] = unnamed
    if not whole:
        known = isinstance(ran, int) and isinstance(of, int) and of > 0
        entry["rerun"]["never_ran"] = of - ran if known else "unknown"
    entry["rerun_log"] = str(rerun_log)
    if len(flaky) == len(ids) and not unnamed and whole:
        entry["result"] = FLAKY_RESULT
    log(f"alone re-run done in {rr['seconds']} s: {len(flaky)} of {len(ids)} passed alone"
        + (f", {unnamed} failure(s) had no name" if unnamed else "")
        + ("" if whole else f", the suite did not run whole ({ran} of {of} tests reached an outcome)")
        + f" -> {entry['result']}")


# ---- ledger ---------------------------------------------------------------------------------------
def run_mode(smoke: bool, pytest_args) -> str:
    """What kind of run this is, for the ledger. Only a ``full`` run is a suite VERDICT: a ``--pytest-args``
    run is ``narrowed`` (its green is the green of a subset -- one such run flipped the live ledger to
    skip-long on 2026-08-05 and had to be restored by hand), and ``smoke`` never runs the suite at all."""
    return "smoke" if smoke else ("narrowed" if pytest_args else "full")


def write_ledger(state: Path, entry: dict, log, update_latest: bool = True) -> None:
    """Append ``entry`` to ``ledger.jsonl`` always; refresh ``latest.json`` only when ``update_latest``.

    ``latest.json`` is what every session (and the post-merge hook) reads as THE suite state, so only a
    FULL run may write it -- a smoke or narrowed run overwriting it replaces a real verdict with a
    non-verdict that the hook then presents calmly. The write is staged + ``os.replace`` so a reader
    (the hook fires on every merge into master) can never observe it half-written."""
    entry = {"timestamp": datetime.now().isoformat(timespec="seconds"), **entry}
    with open(state / "ledger.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
    if update_latest:
        tmp = state / "latest.json.tmp"
        tmp.write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, state / "latest.json")
        log(f"ledger: {entry.get('result')} -> {state / 'latest.json'}")
    else:
        log(f"ledger: {entry.get('result')} (ledger.jsonl only -- a {entry.get('mode')} run is not a "
            f"full-suite verdict; latest.json keeps the last real one)")


# ---- scheduled task -------------------------------------------------------------------------------
def local_start_boundary(at: str, today=None) -> str:
    """The trigger's StartBoundary for a daily ``at`` (``HH:MM``) as LOCAL wall-clock time, with no UTC offset.
    ``New-ScheduledTaskTrigger -At`` writes the offset in force on the day it registers, and Task Scheduler then
    holds that UTC instant: a 04:00 registered in winter fires at 05:00 all summer. Without an offset the
    trigger follows local time, so it stays at ``at`` all year and stays clear of the JawnRPG nightly at 03:00."""
    t = datetime.strptime(at, "%H:%M").time()
    return datetime.combine(today or datetime.now().date(), t).isoformat(timespec="seconds")


def register_task(main: Path, gate: Path, at: str, log) -> None:
    ensure_gate_worktree(main, gate, log)
    checkout_master(gate, log)
    script = gate / "tools" / "nightly_gate.py"
    if not script.is_file():
        raise SystemExit(f"{script} not found -- merge the gate tooling to master first, then re-run.")
    ps = (
        f"$a = New-ScheduledTaskAction -Execute '{py_exe()}' -Argument '\"{script}\"';"
        f"$t = New-ScheduledTaskTrigger -Daily -At {at};"
        f"$t.StartBoundary = '{local_start_boundary(at)}';"
        f"$s = New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable "
        f"-ExecutionTimeLimit (New-TimeSpan -Minutes {TASK_LIMIT_MIN}) -MultipleInstances IgnoreNew;"
        f"Register-ScheduledTask -TaskName '{TASK_NAME}' -Action $a -Trigger $t -Settings $s -Force | Out-Null;"
        f"Write-Output 'registered'"
    )
    p = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    if p.returncode != 0 or "registered" not in p.stdout:
        raise SystemExit(f"task registration failed:\n{p.stdout}\n{p.stderr}")
    log(f"scheduled task '{TASK_NAME}' registered: daily at {at}, runs {script}")


def unregister_task(log) -> None:
    p = subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"Unregister-ScheduledTask -TaskName '{TASK_NAME}' -Confirm:$false"],
                       capture_output=True, text=True)
    log("task removed" if p.returncode == 0 else f"removal failed (already gone?):\n{p.stderr}")


# ---- main -----------------------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--smoke", action="store_true", help="provision + collect check only, no suite run")
    ap.add_argument("--workers", type=int, default=6, help="xdist workers (default 6; 0 = serial)")
    ap.add_argument("--dist", default=DEFAULT_DIST,
                    help=f"xdist scheduler (default {DEFAULT_DIST}: an idle worker takes half the busiest one's queue; "
                         f"xdist's own `load` never takes back a block of slow neighbours -- see DEFAULT_DIST). "
                         f"'' = xdist's default")
    ap.add_argument("--collect-floor", type=int, default=6500,
                    help="abort if fewer tests collect (the worktree skip-trap guard). This is the "
                         "BOOTSTRAP bound: each run ratchets the effective floor to 98%% of the last "
                         "full green's own collection, so suite growth cannot rot the guard")
    ap.add_argument("--no-dynamic-floor", action="store_true",
                    help="use only the static --collect-floor this run -- the deliberate escape hatch "
                         "after a legitimate suite SHRINK beyond 2%% (say why in the merge message)")
    ap.add_argument("--no-lint-ratchet", action="store_true",
                    help="record this run's ruff F count without judging it against the last full "
                         "green's -- the deliberate escape hatch for a one-run INCREASE (say why in "
                         "the merge message); the new count becomes the baseline")
    ap.add_argument("--skip-ceiling", type=int, default=48,
                    help="POST-run verdict (audit rec 18): a green run that SKIPPED more than this "
                         "is flagged skip-long (rc 1) -- the collect floor cannot see a module-level "
                         "skipif, which still COLLECTS the family it silences. The baseline skipped "
                         "count (32) + 16 of headroom, so a silenced family of 17+ trips it; "
                         "rationale in nightly_gate.md")
    ap.add_argument("--pytest-args", default=None,
                    help="extra tokens appended to the suite pytest command -- for narrowed "
                         "verification runs of the gate itself, never the nightly schedule")
    ap.add_argument("--timeout-min", type=float, default=DEFAULT_TIMEOUT_MIN,
                    help=f"suite hard timeout in minutes (default {DEFAULT_TIMEOUT_MIN}: the most the scheduled "
                         f"task's {TASK_LIMIT_MIN}-min limit leaves room for; fractions allowed, for a forced-kill "
                         f"check)")
    ap.add_argument("--register-task", action="store_true", help="create/refresh the scheduled task")
    ap.add_argument("--unregister-task", action="store_true", help="remove the scheduled task")
    ap.add_argument("--at", default="04:00", help="daily trigger time for --register-task (default 04:00)")
    args = ap.parse_args()

    main_repo = resolve_main_repo()
    gate = gate_worktree()
    state = main_repo / ".test-gate"
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    log = Log(state / "runs" / f"{ts}.log")
    log(f"main repo: {main_repo}   gate: {gate}   mode: "
        + ("register" if args.register_task else "unregister" if args.unregister_task
           else "smoke" if args.smoke else "full"))

    if args.unregister_task:
        unregister_task(log)
        return 0
    if args.register_task:
        register_task(main_repo, gate, args.at, log)
        return 0

    if args.timeout_min + PRESUITE_BUDGET_MIN > TASK_LIMIT_MIN:
        log(f"!! --timeout-min {args.timeout_min} + {PRESUITE_BUDGET_MIN} min of pre-suite budget exceeds the "
            f"scheduled task's {TASK_LIMIT_MIN}-min limit: under the task, Task Scheduler would kill this run before "
            f"it writes ANY ledger row. Fine for a manual run; for the task, raise TASK_LIMIT_MIN and re-register.")
    if not acquire_lock(state / "lock", log):
        return 0  # graceful: a run is already going; the scheduler also has IgnoreNew
    t0 = time.time()
    entry = {"result": "error", "mode": run_mode(args.smoke, args.pytest_args), "log": str(log.path)}
    try:
        # the post-merge hook is the ledger's delivery mechanism and it is NOT tracked by git -- if it
        # goes missing (fresh clone, pruned .git) every merge stops surfacing this ledger and nobody
        # notices the silence. The nightly run is the one place that can notice for them.
        hook = main_repo / ".git" / "hooks" / "post-merge"
        entry["hook"] = "present" if hook.is_file() else "missing"
        if entry["hook"] == "missing":
            log("!! .git/hooks/post-merge is MISSING in the main repo -- merges into master will not "
                "surface this ledger. Recreate it from tools/nightly_gate.md (hooks are untracked).")
        ensure_gate_worktree(main_repo, gate, log)
        entry["sha"] = checkout_master(gate, log)
        provision(main_repo, gate, log)

        kit = gate / "ff9mapkit"
        n, crc = collect_count(kit, log, log.path.with_suffix(".collect.log"))
        entry["collected"] = n
        if crc != 0:
            # a collection ERROR (an import-broken module) still leaves a floor-clearing count while
            # part of the suite silently isn't in it -- in --smoke mode nothing downstream would ever
            # surface that, so this used to mint smoke-ok over a broken collection.
            entry["result"] = "collect-error"
            log(f"ABORT: the collect pass exited rc={crc} (collection errors) -- read "
                f"{log.path.with_suffix('.collect.log')}. A count over an erroring collection is not "
                f"a healthy suite.")
            return 1
        floor = args.collect_floor if args.no_dynamic_floor else effective_collect_floor(args.collect_floor, state, log)
        entry["collect_floor"] = floor
        if n < floor:
            entry["result"] = "collect-short"
            log(f"ABORT: only {n} tests collected (< floor {floor}) -- provisioning is "
                f"incomplete; a run now would be the skip-trap's false green. See nightly_gate.md.")
            return 1
        # THE LINT RATCHET: pyflakes over the package, measured in every mode (cheap), judged only on
        # a green full run (below, beside the skip ceiling). None = ruff absent; recorded, never a verdict.
        entry["ruff_f"] = ruff_f_count(kit, log, log.path.with_suffix(".ruff.log"))
        if args.smoke:
            entry["result"] = "smoke-ok"
            log("smoke OK: worktree + provisioning + collection all healthy.")
            return 0

        cmd = [py_exe(), "-m", "pytest", "-q", "--durations=25"]
        workers = args.workers if args.workers and xdist_available(kit) else 0
        if workers and args.dist:
            # BEFORE the caller's --pytest-args: a narrowed run may still pick its own --dist (the last one wins)
            cmd += ["--dist", args.dist]
            entry["dist"] = args.dist
        if args.pytest_args:
            import shlex
            cmd += shlex.split(args.pytest_args)
        else:
            # A FULL run covers both trees; a narrowed run keeps whatever paths the caller gave it.
            cmd += [".", str(kit.parent / "docsite")]
        if workers:
            cmd += ["-n", str(workers)]
        entry["workers"] = workers or 1
        suite_log = log.path.with_suffix(".pytest.log")
        entry["suite_log"] = str(suite_log)
        # THE KILL-PROOF NAMES: a killed pytest prints no summary, so the 2026-11-08 timeout's 73 F marks had no
        # names. The plugin writes each test's outcome as it finishes; whatever finished before a kill is named.
        results = log.path.with_suffix(".results.jsonl")
        env = child_env()
        extra = plugin_args(results, env, log)
        cmd += extra
        if extra:
            entry["results_log"] = str(results)
        prune_results(results.parent)
        suite_t0 = time.time()
        cut = []                                               # the results log's size when the kill BEGAN
        try:
            rc = run(cmd, log, cwd=kit, env=env, timeout=args.timeout_min * 60, tee_to=suite_log,
                     before_kill=lambda: cut.append(file_size(results)))
        except subprocess.TimeoutExpired:
            entry["result"] = "timeout"
            entry["timeout_min"] = args.timeout_min
            # only what was written BEFORE the kill: the kill itself makes the controller record each in-flight
            # test as a crash, and a timeout row that names those sends its triage after tests that never failed
            got = parse_results(results, upto=cut[0] if cut else None)
            got.pop("rootdir", None)                           # the re-run's input, not a ledger field
            entry.update(got)
            log(f"suite exceeded {args.timeout_min} min -- killed after {got.get('completed', '?')} of "
                f"{entry.get('collected', '?')} tests ({ {k: got[k] for k in ('passed', 'failed', 'error') if k in got} }).")
            for nid in got.get("failed_ids", []) + got.get("error_ids", []):
                log(f"   not green before the kill: {nid}")
            return 1
        # A complete run: pytest's own summary line stays the authority for the COUNTS; the results log adds the
        # names (and the per-file profile). No names in it -> the short summary's FAILED/ERROR lines.
        got = parse_results(results)
        entry.update({k: got[k] for k in ("failed_ids", "error_ids", "failed_ids_total", "error_ids_total",
                                          "slowest_files", "worker_busy_s", "completed", "suite_collected") if got.get(k)})
        if not entry.get("failed_ids") and not entry.get("error_ids"):
            entry.update({k: v for k, v in parse_short_summary(suite_log).items() if v})
        entry.update(parse_summary(suite_log))
        entry["result"] = "green" if rc == 0 else "red" if rc == 1 else "error"
        entry["exit_code"] = rc
        for nid in entry.get("failed_ids", []) + entry.get("error_ids", []):
            log(f"   not green: {nid}")
        # THE ALONE RE-RUN: a suite that ended with failures (rc 1) is not judged on that pass. Each failed id is
        # run again, alone and serial; what fails again stays red, and a night whose every failure passes alone is
        # FLAKY_RESULT. A killed suite (above) and a pytest that did not end normally (rc >= 2) get no re-run. The
        # budget is what the suite left of its own cap, so the whole run still fits the scheduled task's limit.
        if entry["result"] == "red":
            rerun_failures(entry, [got.get("rootdir"), kit.parent, kit], kit, log, log.path.with_suffix(".rerun.log"),
                           rerun_budget_s(suite_t0, args.timeout_min, time.time()))
        clean = entry["result"] in BASELINE_RESULTS            # green, or every failure passed alone
        # THE SKIP CEILING (audit rec 18): the collect floor is structurally blind to a
        # module-level skipif -- a silenced family still COLLECTS, so 56 coastmorph tests
        # skipping en masse would read as a green ledger. A clean run that skipped more
        # than the ceiling gets its own verdict, and a non-green ledger trips the standing
        # RED LEDGER -> TRIAGE FIRST rule.
        if clean and entry.get("skipped", 0) > args.skip_ceiling:
            entry["result"] = "skip-long"
            log(f"SKIP CEILING: {entry['skipped']} skipped > ceiling {args.skip_ceiling} -- a "
                f"module-level skipif may be silencing a whole family; treat as NOT green "
                f"(see nightly_gate.md).")
            return 1
        # THE LINT RATCHET (scout F46): no linter or type checker gated this tree, so a new undefined
        # name -- a NameError waiting for its code path -- could land green. A from-zero clean run is
        # not the goal: the last full clean run's count is the baseline and only an INCREASE is a verdict,
        # so the pre-existing findings are frozen while every fix lowers the bar for free.
        # --no-lint-ratchet is the one-run escape hatch for a deliberate increase.
        if clean and isinstance(entry.get("ruff_f"), int):
            base = last_green_field(state, "ruff_f")
            entry["ruff_f_baseline"] = base
            if base is None:
                log(f"lint ratchet: {entry['ruff_f']} ruff F findings, no baseline yet (this run seeds it)")
            elif entry["ruff_f"] > base and not args.no_lint_ratchet:
                entry["result"] = "lint-up"
                log(f"LINT RATCHET: ruff F findings rose {base} -> {entry['ruff_f']} -- a merge since the "
                    f"last clean run added pyflakes findings (read {log.path.with_suffix('.ruff.log')}); "
                    f"treat as NOT green. --no-lint-ratchet for a deliberate one-run increase.")
                return 1
            else:
                log(f"lint ratchet: {entry['ruff_f']} ruff F findings (baseline {base})")
        log(f"suite done: {entry['result']} ({ {k: v for k, v in entry.items() if k in ('passed', 'failed', 'skipped', 'error', 'flaky_count')} })")
        return 0 if clean else rc                              # a flaky night is not a failed task run
    finally:
        entry["duration_s"] = round(time.time() - t0, 1)
        write_ledger(state, entry, log, update_latest=entry.get("mode") == "full")
        try:
            (state / "lock").unlink()
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main())
