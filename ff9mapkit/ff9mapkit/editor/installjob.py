"""Install-to-game as ONE job: back up the live mod folder, THEN build into it.

``python -m ff9mapkit.editor.installjob --mod <folder> --backups <dir> --reverts <dir> -- build <field> ...``

The Build tab used to copy the whole live mod folder (~540 MB) on the UI thread BEFORE asking the shell to
start the build. A refused start (a job already running, e.g. F9 pressed mid-install) had still copied --
a torn picture of a folder the running install was writing -- and that copy replaced the good revert.
Now the snapshot is this job's FIRST step, so it only happens once the shell has committed to the job, it
runs off the UI thread, and it is COMPLETE before the first byte reaches the mod folder (the backup law,
Hard-Constraint §2). The build then runs in this same process, so the Output panel's Stop ends both.

A backup that cannot be completed stops the job before the build: nothing is installed, the folder is
unchanged, and the previous install's revert stays the newest one (it still describes the folder).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import jobs


def _gb(n: int) -> str:
    return f"{n / 1e9:.1f} GB" if n >= 1e8 else f"{n / 1e6:.0f} MB"


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" not in argv:
        print("error: installjob needs '-- <ff9mapkit build args>' after its own options", flush=True)
        return 2
    cut = argv.index("--")
    ap = argparse.ArgumentParser(prog="installjob")
    ap.add_argument("--mod", required=True)
    ap.add_argument("--backups", required=True)
    ap.add_argument("--reverts", required=True)
    a = ap.parse_args(argv[:cut])
    build = argv[cut + 1:]
    mod = Path(a.mod)
    print(f"Backing up {mod} before the install (the whole folder) ...", flush=True)
    try:
        snap, script = jobs.install_snapshot(mod, a.backups, a.reverts)
    except OSError as e:
        print(f"error: the backup of {mod} could not be written ({type(e).__name__}: {e}), so nothing was "
              f"installed -- the game folder is unchanged. Free some space (earlier pre-install backups are "
              f"in {a.backups}) and try again.", flush=True)
        return 3
    if snap is None:
        print(f"{mod} does not exist yet -- the install creates it, and Revert removes it again.", flush=True)
    else:
        print(f"Backed up to {snap}", flush=True)
    print(f"Undo script: {script}", flush=True)
    count, total = jobs.install_snapshot_usage(a.backups, mod.name)
    if count:
        print(f"Pre-install backups kept for {mod.name}: {count} ({_gb(total)}) in {a.backups}. They are never "
              f"deleted automatically -- delete old ones yourself when you no longer need them.", flush=True)
    from ..cli import main as cli_main
    return cli_main(build)


if __name__ == "__main__":
    raise SystemExit(main())
