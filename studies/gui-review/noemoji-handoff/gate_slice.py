"""The build slice at one commit, in the nightly gate's worktree (templates present) under its lock, on 2
workers so it stays light. No ledger row. The worktree goes back to master and the lock is released.

usage: py gate_slice.py <sha> <log-dir> <slice-files.txt>
"""
import importlib.util
import subprocess
import sys
import time
from pathlib import Path

SHA, OUT, FILES = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
OUT.mkdir(parents=True, exist_ok=True)
MAIN = Path(r"C:\gd\Dream-World-IX")
spec = importlib.util.spec_from_file_location("nightly_gate", MAIN / "tools" / "nightly_gate.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)
logf = (OUT / "slice.log").open("a", encoding="utf-8")


def log(msg):
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    logf.write(line + "\n")
    logf.flush()


gate = G.gate_worktree()
lock = MAIN / ".test-gate" / "lock"
if not G.acquire_lock(lock, log):
    log("ABORT: the gate lock is held by a live run")
    sys.exit(2)
rc = 99
try:
    r = subprocess.run(["git", "-C", str(gate), "checkout", "--force", "--detach", SHA], capture_output=True, text=True)
    head = subprocess.run(["git", "-C", str(gate), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    log(f"checkout {SHA[:8]}: rc={r.returncode} head={head[:8]}")
    if r.returncode or head != SHA:
        sys.exit(3)
    kit = gate / "ff9mapkit"
    if not G.templates_present(kit):
        log("ABORT: templates are not present in the gate worktree -- the slice would skip")
        sys.exit(4)
    files = [f.strip() for f in FILES.read_text(encoding="utf-8").splitlines() if f.strip()]
    missing = [f for f in files if not (kit / f).is_file()]
    if missing:
        log(f"ABORT: slice files missing at this commit: {missing}")
        sys.exit(6)
    cmd = [G.py_exe(), "-m", "pytest", "-q", "-p", "no:cacheprovider", "-n", "2", "-rfEs"] + files
    log(f"running the slice: {len(files)} files on 2 workers")
    t0 = time.time()
    with (OUT / "slice.pytest.log").open("w", encoding="utf-8") as fh:
        rc = subprocess.run(cmd, cwd=str(kit), env=G.child_env(), stdout=fh, stderr=subprocess.STDOUT).returncode
    log(f"pytest rc={rc} in {(time.time() - t0) / 60:.1f} min")
finally:
    r = subprocess.run(["git", "-C", str(gate), "checkout", "--force", "--detach", "master"], capture_output=True, text=True)
    log(f"gate worktree back to master: rc={r.returncode}")
    try:
        lock.unlink()
        log("lock released")
    except OSError as e:
        log(f"!! could not release the lock: {e}")
    log(f"DONE rc={rc}")
sys.exit(rc)
