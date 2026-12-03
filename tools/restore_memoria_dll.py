#!/usr/bin/env python3
# Restore Memoria engine DLLs into the game's Managed folders (x64 + x86).
#
# WHY: Session 12 stood up a local Memoria build and deployed an edited Assembly-CSharp.dll.
# The Memoria build pipeline AUTO-DEPLOYS on build (the AfterBuild "Deploy" MSBuild task copies
# to the game), so there is no pristine original on disk -- the backups/ snapshots taken before
# each build are the only revert points.
#
# USAGE:
#   py tools/restore_memoria_dll.py <selector>   # restore the newest backup set matching <selector>
#
# The selector is REQUIRED: the old no-argument default ('baseline', the historical
# no-edits-rebuild set) pointed at a set that is GONE from backups/, so a bare run was a
# documented trap. A bare run now prints usage + the newest backups on disk and exits 2.
#
# The selector is a substring of the backup file name -- usually a timestamp like
# "20260722-095733". Backup names in backups/ come in several conventions, ALL matched here:
#   Assembly-CSharp.dll.<label-or-timestamp>        arch-neutral -> restored to BOTH arches
#   Assembly-CSharp.dll.x64.<timestamp>             arch-specific (old convention)
#   Assembly-CSharp.dll.<label>-x64.<timestamp>     arch-specific (labeled)
#   Assembly-CSharp.x64.dll.<timestamp>             arch-specific (current build-lane convention)
#   Assembly-CSharp.x64.dll.<label>.<timestamp>     the CANONICAL form tools/backup_memoria_dll.py
#                                                   writes (that script is the standard way to take
#                                                   the pre-build snapshot -- all 3 DLLs x 2 arches)
# An arch-specific backup restores only to its own Managed folder; per arch the newest match
# (by mtime) wins. If NOTHING matches, the script says so LOUDLY and exits non-zero -- it used
# to print "Done." after restoring zero files (found the hard way 2026-07-22, s47 review).
#
# To get the TRUE original Memoria install back, re-run the Memoria patcher
# (Memoria.Patcher.exe) against the game folder, or Steam "Verify integrity of game files"
# then re-patch.
#
# NEVER ACROSS ENGINE GENERATIONS (since the install moved to Memoria v2026.11.09, 2026-12-02): backups/ still
# holds years of DLL sets built on the OLD base, and one of those over the moved install is an old engine reading
# the new base's tables, scripts and plugins -- the mixed state tools/build_memoria.py refuses to create. A backup
# whose Assembly-CSharp.dll is of the other generation than the installed one REFUSES the whole restore. Going
# back across the move is a FULL restore: py tools/deploy_memoria_full.py restore <install-move set>.
# --across-generations overrides (for the one case where that full restore has already run).
#
# Close FF9 first: the running game memory-maps the DLLs, so the copy fails (WinError 1224).
import glob, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tools/ -- for repo_root (a spec-loaded run lacks it)
from repo_root import main_repo_root

# backups/ lives in the MAIN repo, resolved via git even from an agent worktree: a worktree-parked
# DLL snapshot evaporates with the tree while the game keeps the (possibly bad) build, and this
# script then finds nothing to restore (project-ff9-worktree-parked-backups). Falls back to this
# checkout's own backups/ when git cannot answer -- the pre-fix behavior.
BKP  = str(main_repo_root() / "backups")
GAME = r"C:/Program Files (x86)/Steam/steamapps/common/FINAL FANTASY IX"
ARCHES = ("x64", "x86")
MANAGED = {a: f"{GAME}/{a}/FF9_Data/Managed" for a in ARCHES}
DLLS = ["Assembly-CSharp.dll", "Memoria.Prime.dll", "UnityEngine.UI.dll"]
GENERATION_MARK = b"ElementSet" + bytes(1)        # a type Memoria v2026.11.09 added; build_memoria.py's own mark


def generation(path):
    """"new" for a Memoria v2026.11.09+ engine DLL, "old" for an earlier one, None when it cannot be read."""
    try:
        with open(path, "rb") as f:
            return "new" if GENERATION_MARK in f.read() else "old"
    except OSError:
        return None


def backup_arch(name):
    """Which arch a backup file is FOR: 'x64'/'x86' when the name carries that token, else None (= both)."""
    tokens = re.split(r"[._-]", name)
    for arch in ARCHES:
        if arch in tokens:
            return arch
    return None


def find_backups(dll, sel, bkp=BKP):
    """Backups of `dll` whose basename contains `sel`, newest (mtime) per arch.

    Returns {arch: path} with keys drawn from {'x64', 'x86', None}; None = arch-neutral.
    """
    stem, ext = os.path.splitext(dll)
    patterns = [dll + ".*"] + [f"{stem}.{arch}{ext}.*" for arch in ARCHES]
    paths = set()
    for pat in patterns:
        paths.update(glob.glob(os.path.join(bkp, pat)))
    by_arch = {}
    for p in sorted(paths, key=lambda p: (os.path.getmtime(p), os.path.basename(p))):
        if sel in os.path.basename(p):
            by_arch[backup_arch(os.path.basename(p))] = p  # later (newer) assignment wins
    return by_arch


def restore(sel, bkp=BKP, managed=MANAGED, across_generations=False):
    """Copy the newest matching backup of each DLL into each arch's Managed folder.

    Returns (restored, failed) copy counts. A DLL with no matching backup is reported and
    skipped (the backups/ tree has never held all three DLLs at once); a copy ERROR counts
    as failed.

    ALL-OR-NOTHING: every destination is probed for writability BEFORE the first copy. A
    running FF9 memory-maps only the arch it runs (usually x64), so a naive file-by-file
    restore would land the OTHER arch and then fail -- leaving a MIXED-version engine on
    disk, a state strictly worse than either side. If any destination is locked, nothing
    is copied.

    NEVER ACROSS ENGINE GENERATIONS (see the header): an engine DLL backup of the other generation than the
    installed one refuses the whole restore, unless ``across_generations``.
    """
    plan = []                                    # (dll, arch, src, dst)
    for dll in DLLS:
        by_arch = find_backups(dll, sel, bkp)
        if not by_arch:
            print(f"  !! no backup found for {dll} matching '{sel}' -- SKIPPED")
            continue
        for arch, mgd in managed.items():
            src = by_arch.get(arch) or by_arch.get(None)
            if not src:
                print(f"  !! {dll}: no {arch} or arch-neutral backup matching '{sel}' -- {arch} SKIPPED")
                continue
            plan.append((dll, arch, src, os.path.join(mgd, dll)))
    crossing = [(arch, generation(src), generation(dst)) for dll, arch, src, dst in plan
                if dll == DLLS[0] and os.path.isfile(dst) and generation(src) != generation(dst)]
    if crossing and not across_generations:
        for arch, have, live in crossing:
            print(f"  !! {DLLS[0]} [{arch}]: the backup is an {have.upper()}-generation engine, the install "
                  f"holds a {live.upper()}-generation one")
        print("  !! REFUSED, copying NOTHING: an engine DLL of one Memoria generation over the other's tables, "
              "scripts and plugins is a mixed install. To go back across the base move, restore the whole "
              "install: py tools/deploy_memoria_full.py restore <install-move set>.")
        return 0, len(crossing)
    locked = []
    for dll, arch, _src, dst in plan:            # pre-flight: probe every existing destination
        if os.path.exists(dst):
            try:
                with open(dst, "r+b"):
                    pass
            except OSError as e:
                print(f"  !! {dll} [{arch}]: destination LOCKED ({e}) -- is FF9 running?")
                locked.append(dll)
    if locked:
        print(f"  !! ALL-OR-NOTHING: {len(locked)} destination(s) locked -- copying NOTHING (a partial "
              "restore is a mixed-version engine, worse than either side). Close FF9 and re-run.")
        return 0, len(locked)
    restored = failed = 0
    for dll, arch, src, dst in plan:
        try:
            shutil.copy2(src, dst)
        except OSError as e:
            print(f"  !! {dll} [{arch}]: COPY FAILED ({e}) -- is FF9 running? Close it and re-run.")
            failed += 1
            continue
        print(f"  {dll:<22} [{arch}] <- {os.path.basename(src)}")
        restored += 1
    return restored, failed


def newest_backups(bkp=BKP, per_dll=2):
    """The newest few backup basenames per DLL -- shown when a selector matches nothing."""
    lines = []
    for dll in DLLS:
        cands = sorted(find_backups(dll, "", bkp).values(),
                       key=os.path.getmtime, reverse=True)[:per_dll]
        lines += [f"    {os.path.basename(c)}" for c in cands]
    return lines


def main(argv):
    if len(argv) < 2:
        # the old default ('baseline') named a set that is GONE from backups/ -- a bare run was a
        # documented trap that always ended in NOTHING RESTORED. Require the selector instead.
        print("USAGE: py tools/restore_memoria_dll.py <selector>   (usually the timestamp "
              "backup_memoria_dll.py printed)\nNewest backups on disk:")
        hints = newest_backups(BKP)
        print("\n".join(hints) if hints else "    (none at all)")
        return 2
    across = "--across-generations" in argv[1:]
    args = [a for a in argv[1:] if a != "--across-generations"]
    if not args:
        print("USAGE: py tools/restore_memoria_dll.py <selector> [--across-generations]")
        return 2
    sel = args[0]
    print(f"Restoring Memoria DLLs matching '{sel}' -> game Managed (x64 + x86)\n")
    restored, failed = restore(sel, BKP, MANAGED, across_generations=across)   # the globals, so tests can patch them
    if restored == 0 and failed == 0:
        print(f"\n!!! NOTHING RESTORED -- no backup in {os.path.abspath(BKP)} matches '{sel}'.")
        print("!!! The game's DLLs are UNCHANGED. Newest backups on disk:")
        hints = newest_backups(BKP)
        print("\n".join(hints) if hints else "    (none at all)")
        print("!!! For true stock, re-run Memoria.Patcher.exe against the game folder.")
        return 1
    if failed:
        print(f"\n!! PARTIAL: {restored} file(s) restored, {failed} FAILED. Close FF9 and re-run.")
        return 1
    print(f"\nDone: {restored} file(s) restored. Launch the game to test. "
          "(Edited build = run a fresh Memoria build to redeploy.)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
