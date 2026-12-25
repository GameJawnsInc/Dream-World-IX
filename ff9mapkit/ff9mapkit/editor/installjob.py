"""Install-to-game as ONE job: back up the live mod folder, THEN build into it.

``python -m ff9mapkit.editor.installjob --mod <folder> --backups <dir> --reverts <dir> -- build <field> ...``

The Build tab used to copy the whole live mod folder (~540 MB) on the UI thread BEFORE asking the shell to
start the build. A refused start (a job already running, e.g. F9 pressed mid-install) had still copied --
a torn picture of a folder the running install was writing -- and that copy replaced the good revert.
Now the snapshot is this job's FIRST step, so it only happens once the shell has committed to the job, it
runs off the UI thread, and it is COMPLETE before the first byte reaches the mod folder (the backup law,
Hard-Constraint §2). The build then runs in this same process, so the Output panel's Stop ends both.
After a build that worked, the folder is switched on in the game's mod list (:mod:`..modlist`).

A backup that cannot be completed stops the job before the build: nothing is installed, the folder is
unchanged, and the previous install's revert stays the newest one (it still describes the folder). The
refusal names the CAUSE -- another deploy holding the folder, a full disk, a path it may not write -- because
each has a different fix, and only a full disk is fixed by freeing space.
"""
from __future__ import annotations

import argparse
import errno
import shutil
import sys
from pathlib import Path

from . import jobs

#: Windows ERROR_DISK_FULL / ERROR_HANDLE_DISK_FULL -- a full disk, besides POSIX ENOSPC.
_DISK_FULL_WINERRORS = (112, 39)


def _gb(n: int) -> str:
    return f"{n / 1e9:.1f} GB" if n >= 1e8 else f"{n / 1e6:.0f} MB"


def _failure(e: OSError):
    """``(kind, detail)`` for a failed backup: ``"lock"`` (another deploy/revert holds the folder lock),
    ``"space"`` (the disk is full), ``"permission"`` (a file may not be read or written), else ``"other"``;
    ``detail`` is ONE short reason that names the failing file when it is known.

    ``shutil.copytree`` gathers per-file failures into one ``shutil.Error`` whose entries are
    ``(src, dst, str(error))`` -- the errno survives only as text there, so those are read by their
    ``[Errno N]`` / ``[WinError N]`` prefix, and ``detail`` is the first entry (``str()`` of the whole error
    is every failed file of a 500 MB folder)."""
    from .. import fsutil
    if isinstance(e, fsutil.FileLockTimeout):
        return "lock", str(e)
    if isinstance(e, shutil.Error) and e.args and isinstance(e.args[0], list):
        texts = [str(t[2]) for t in e.args[0] if isinstance(t, tuple) and len(t) == 3] or [str(e)[:300]]
        more = f" (and {len(texts) - 1} more files)" if len(texts) > 1 else ""
        full = [f"[Errno {errno.ENOSPC}]"] + [f"[WinError {w}]" for w in _DISK_FULL_WINERRORS]
        if any(m in t for t in texts for m in full):
            return "space", texts[0] + more
        denied = [t for t in texts if f"[Errno {errno.EACCES}]" in t or "[WinError 5]" in t]
        if denied:
            return "permission", denied[0] + more
        return "other", texts[0] + more
    detail = f"{type(e).__name__}: {e}"
    if e.errno == errno.ENOSPC or getattr(e, "winerror", None) in _DISK_FULL_WINERRORS:
        return "space", detail
    if isinstance(e, PermissionError):
        return "permission", detail
    return "other", detail


def waiting_text(mod) -> str:
    """What an install says while another deploy or revert holds ``mod``'s folder lock (the wait can last
    :data:`..fsutil.FOLDER_LOCK_TIMEOUT` seconds, so it says so instead of sitting silent). Shared by this
    job and the Tk editor's Build to game, so both front ends say it alike."""
    from .. import fsutil
    return (f"Waiting for another deploy or revert to finish with {mod} (up to "
            f"{fsutil.FOLDER_LOCK_TIMEOUT:g} s) ...")


def refusal(e: OSError, mod, backups):
    """``(kind, sentence)`` for a backup that could not be completed: the CAUSE (:func:`_failure`) and its
    fix, in one sentence. Shared by this job and the Tk editor's Build to game, so a lock held by another
    deploy is never reported there as a backup that "could not be written"."""
    from .. import fsutil
    kind, detail = _failure(e)
    unchanged = "nothing was installed -- the game folder is unchanged."
    if kind == "lock":
        return kind, (f"another deploy or revert kept {mod} locked for {fsutil.FOLDER_LOCK_TIMEOUT:g} s, so "
                      f"no backup was taken and {unchanged} Try again once it has finished.")
    if kind == "space":
        return kind, (f"the disk is full ({detail}), so the backup of {mod} could not be completed and "
                      f"{unchanged} Free some space and try again.")
    if kind == "permission":
        return kind, (f"permission denied ({detail}), so the backup of {mod} could not be written and "
                      f"{unchanged} Close any program using that file, or check that you may write to "
                      f"{backups}, then try again.")
    return kind, f"the backup of {mod} could not be written ({detail}), so {unchanged}"


def kept_lines(backups, name) -> list:
    """The disk the pre-install backups take -- they are never pruned (deleting a backup is the owner's
    call), so an install says how many there are, how big, and where; and names any INTERRUPTED copy a Stop
    left mid-backup, which the kept count does not include. Shared by this job and the Tk editor's Build to
    game (both add a whole-folder copy per install)."""
    lines = []
    count, total = jobs.install_snapshot_usage(backups, name)
    if count:
        lines.append(f"Pre-install backups kept for {name}: {count} ({_gb(total)}) in {backups}. They are never "
                     f"deleted automatically -- delete old ones yourself when you no longer need them.")
    partials, ptotal = jobs.interrupted_install_snapshots(backups, name)
    if partials:
        shown = ", ".join(str(p) for p in partials[:3])
        more = f" and {len(partials) - 3} more" if len(partials) > 3 else ""
        lines.append(f"Interrupted backup copies for {name}: {len(partials)} ({_gb(ptotal)}), left by an install "
                     f"that was stopped mid-backup: {shown}{more}. They are incomplete and no Revert uses them; "
                     f"they are never deleted automatically -- delete them yourself.")
    return lines


def _report_kept(backups, name) -> None:
    for line in kept_lines(backups, name):
        print(line, flush=True)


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

    def _waiting():
        print(waiting_text(mod), flush=True)

    try:
        snap, script = jobs.install_snapshot(mod, a.backups, a.reverts, on_wait=_waiting)
    except OSError as e:
        kind, sentence = refusal(e, mod, a.backups)
        print(f"error: {sentence}", flush=True)
        if kind == "space":
            _report_kept(a.backups, mod.name)
        return 3
    if snap is None:
        print(f"{mod} does not exist yet -- the install creates it, and Revert removes it again.", flush=True)
    else:
        print(f"Backed up to {snap}", flush=True)
    print(f"Undo script: {script}", flush=True)
    _report_kept(a.backups, mod.name)
    from ..cli import main as cli_main
    code = cli_main(build)
    if not code:
        for line in jobs.list_installed_folder(mod, script, a.backups):
            print(line, flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
