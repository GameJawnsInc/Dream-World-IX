#!/usr/bin/env python3
# Move a WHOLE install onto a built Memoria: the full deploy set, backed up, all or nothing, reversible.
#
#   py tools/deploy_memoria_full.py plan    --game <install> [--clone C]     # read-only: what would change
#   py tools/deploy_memoria_full.py apply   --game <install> [--clone C]     # back up, copy, verify
#   py tools/deploy_memoria_full.py restore <backup-set>                     # put the install back, exactly
#
# WHY THIS EXISTS. tools/build_memoria.py deploys three engine DLLs and REFUSES an install on the other engine
# generation, on purpose: a Memoria base move also changes the data tables, the scripts, the shaders and the
# plugins the engine reads. This is the tool for that one step (and for any later full refresh).
#
# WHAT IT COPIES is upstream's own list, READ FROM THE CLONE (Memoria.MSBuild/DeploymentFileSet.cs): the same set
# the Memoria patcher packs and the solution-level Deploy task copies. Nothing here is a second copy of that list,
# so it cannot drift from the base it deploys. Kinds, as upstream defines them:
#   Folder       every file under Output/<src>, merged into <game>/<dst> (files only the install has are LEFT, as
#                the patcher leaves them; `plan` lists them as STALE so they are seen)
#   ManagedDll   one DLL to each arch's Managed folder, with a fresh .mdb regenerated beside it
#   File         one file ({PLATFORM} = each arch the install has)
#   InitialFile  copied only where the install has none (Memoria.ini, Settings.ini: the user's stay)
#
# THE LAWS:
#   * A full build first (studies/memoria-rebase/full_build.py). A source the list names and Output lacks REFUSES
#     the run, unless named with --allow-missing (say which, and why, in the commit that runs this).
#   * BACK UP FIRST, everything: each file about to be replaced is copied into the backup set with a manifest of
#     what existed and its sha256. `restore` deletes what the run created and puts every pre-image back.
#   * ALL OR NOTHING: every destination is probed for writing before the first copy (FF9 maps what it runs); a
#     failure midway rolls the run back from the pre-images.
#   * NEVER THROUGH A JUNCTION: an instance root links folders to the real install, and a copy into one would land
#     there. A destination under a reparse point refuses the whole run.
#   * THE LIVE INSTALL NEEDS SAYING SO: `apply` on the default Steam install wants --i-mean-the-live-install.
#   * NO MODERN-.NET ASSEMBLY INTO Managed: Output is ALSO the self-contained patcher's output folder, and its build
#     copies the .NET runtime's own System.*.dll over the engine's same-named references. A clean solution build on
#     2026-12-02 left a 16 KB stub where the engine's 970 KB System.Runtime.Serialization.dll had been, and the
#     deploy list sends that name to Managed (the engine keeps it for Newtonsoft.Json). The game's Mono cannot load
#     such a file, so one refuses the run. The engine project's own build puts the references back.
import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tools/ -- sibling imports
from restore_memoria_dll import BKP, GAME as LIVE_GAME

DEFAULT_CLONE = os.environ.get("MEMORIA_CLONE", r"C:\gd\FFIX\Memoria")
ARCHES = ("x64", "x86")
SET_FILE = os.path.join("Memoria.MSBuild", "DeploymentFileSet.cs")
MDB_TOOL = os.path.join("References", "pdb2mdb.exe")
DEF_RE = re.compile(r'new\s+DeploymentFileDefinition\(\s*DeploymentItemKind\.(\w+)\s*,\s*@"([^"]+)"\s*,\s*@"([^"]+)"\s*\)')
CORE_MARK = b".NETCoreApp"                        # the TargetFramework attribute of every modern-.NET assembly
RUN = subprocess.run                              # seam: tests monkeypatch this
_REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def deploy_set(clone):
    """[(kind, source relative to Output, destination relative to the game)] from the clone's own list: only the
    ``Files`` array (the special-effect plugin is a separate, opt-in definition upstream)."""
    text = open(os.path.join(clone, SET_FILE), encoding="utf-8-sig").read()
    m = re.search(r"\bFiles\s*=\s*\{(.*?)\n\s*\};", text, re.S)
    if not m:
        raise SystemExit(f"!!! cannot find the Files array in {SET_FILE}: the list changed shape -- read it before deploying")
    out = [(k, s.replace("\\", "/"), d.replace("\\", "/")) for k, s, d in DEF_RE.findall(m.group(1))]
    if not out:
        raise SystemExit(f"!!! {SET_FILE} parsed to an EMPTY list -- refusing to call that a deploy")
    return out


def foreign_runtime(path):
    """Is this assembly built for modern .NET (its TargetFramework attribute names .NETCoreApp)? See the laws."""
    with open(path, "rb") as f:
        return CORE_MARK in f.read()


def _is_reparse(path):
    try:
        return bool(os.lstat(path).st_file_attributes & _REPARSE)
    except (OSError, AttributeError):
        return os.path.islink(path)


def through_reparse(game, rel):
    """The first folder between ``game`` and ``rel`` that is a junction / symlink, or None."""
    cur = game
    for part in rel.split("/")[:-1]:
        cur = os.path.join(cur, part)
        if os.path.lexists(cur) and _is_reparse(cur):
            return cur
    return None


def build_plan(clone, game, runner=None, make_mdb=True):
    """Every (source file, destination relative to the game, kind) the run would copy, plus the list's sources that
    Output lacks. A ManagedDll gets its .mdb regenerated first (as upstream's task does), when the tool is there."""
    runner = runner or RUN
    output = os.path.join(clone, "Output")
    arches = [a for a in ARCHES if os.path.isdir(os.path.join(game, a))]
    copies, missing = [], []
    for kind, src, dst in deploy_set(clone):
        s = os.path.join(output, src)
        if kind == "Folder":
            if not os.path.isdir(s):
                missing.append(src + "/")
                continue
            for d, _dirs, files in os.walk(s):
                for name in sorted(files):
                    full = os.path.join(d, name)
                    rel = os.path.relpath(full, s).replace("\\", "/")
                    copies.append((full, f"{dst}/{rel}", kind))
            continue
        if not os.path.isfile(s):
            missing.append(src)
            continue
        if kind == "ManagedDll" and make_mdb:
            tool = os.path.join(clone, MDB_TOOL)
            if os.path.isfile(tool) and os.path.isfile(os.path.splitext(s)[0] + ".pdb"):
                runner([tool, s], capture_output=True, text=True, cwd=output)
        targets = [dst.replace("{PLATFORM}", a) for a in arches] if "{PLATFORM}" in dst else [dst]
        for t in targets:
            if kind == "InitialFile" and os.path.exists(os.path.join(game, t)):
                continue
            copies.append((s, t, kind))
            if kind == "ManagedDll" and os.path.isfile(s + ".mdb"):
                copies.append((s + ".mdb", t + ".mdb", kind))
    return copies, missing


def classify(copies, game):
    """(new, changed, same) lists of destinations relative to the game."""
    new, changed, same = [], [], []
    for src, rel, _kind in copies:
        dst = os.path.join(game, rel)
        if not os.path.isfile(dst):
            new.append(rel)
        elif os.path.getsize(dst) == os.path.getsize(src) and sha256(dst) == sha256(src):
            same.append(rel)
        else:
            changed.append(rel)
    return new, changed, same


def stale(clone, game, copies):
    """Files in the install under a deployed Folder that the build does not have: left alone, but worth seeing."""
    wanted = {rel.lower() for _s, rel, _k in copies}
    out = []
    for kind, src, dst in deploy_set(clone):
        built = os.path.join(clone, "Output", src)
        if kind != "Folder" or not os.path.isdir(built):
            continue
        # Only the sub-folders the BUILD populates: the install's StreamingAssets also holds the game's own archives,
        # backgrounds and movies, which no Memoria build has and which are not stale.
        for sub in sorted(os.listdir(built)):
            top = os.path.join(game, dst, sub)
            if not os.path.isdir(os.path.join(built, sub)) or not os.path.isdir(top) or _is_reparse(top):
                continue
            for d, dirs, files in os.walk(top):
                dirs[:] = [x for x in dirs if not _is_reparse(os.path.join(d, x))]
                for name in files:
                    rel = os.path.relpath(os.path.join(d, name), game).replace("\\", "/")
                    if rel.lower() not in wanted:
                        out.append(rel)
    return sorted(out)


def refusals(copies, missing, game, allow_missing=()):
    out = []
    if not os.path.isfile(os.path.join(game, "x64", "FF9.exe")):
        out.append(f"{game} is not an FF9 install (no x64\\FF9.exe)")
    for m in missing:
        if not any(a and a in m for a in allow_missing):
            out.append(f"Output lacks {m}, which the deploy list names (a full solution build makes it; or --allow-missing)")
    for src in sorted({s for s, rel, _k in copies if "/FF9_Data/Managed/" in rel and rel.lower().endswith(".dll")}):
        if foreign_runtime(src):
            out.append(f"Output has a modern-.NET {os.path.basename(src)} bound for Managed: the patcher's build wrote "
                       "its runtime copy over the engine's reference, and the game's Mono cannot load it. Rebuild the "
                       "engine project (py tools/build_memoria.py --no-deploy), then plan again")
    seen = set()
    for _src, rel, _kind in copies:
        hop = through_reparse(game, rel)
        if hop and hop not in seen:
            seen.add(hop)
            out.append(f"{hop} is a junction: a copy to {rel} would land wherever it points")
    for _src, rel, _kind in copies:
        dst = os.path.join(game, rel)
        if os.path.isfile(dst):
            try:
                with open(dst, "r+b"):
                    pass
            except OSError as e:
                out.append(f"{rel} cannot be written ({type(e).__name__}): is FF9 running from this install?")
    return out


def apply(copies, game, backup_dir, clone, log=print):
    """Back up every pre-image, copy, verify. Rolls back on any failure. Returns the backup set's path."""
    files = os.path.join(backup_dir, "files")
    os.makedirs(files, exist_ok=False)
    entries = []
    for _src, rel, _kind in copies:                     # 1. every pre-image, BEFORE the first write
        dst = os.path.join(game, rel)
        existed = os.path.isfile(dst)
        if existed:
            keep = os.path.join(files, rel)
            os.makedirs(os.path.dirname(keep), exist_ok=True)
            shutil.copy2(dst, keep)
        entries.append({"rel": rel, "existed": existed, "before": sha256(dst) if existed else None})
    manifest = {"kind": "ff9-install-move", "game": os.path.abspath(game), "clone": os.path.abspath(clone),
                "created": time.strftime("%Y-%m-%d %H:%M:%S"), "state": "backed-up", "entries": entries}
    path = os.path.join(backup_dir, "manifest.json")

    def save():
        with open(path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=1)

    save()
    done = 0
    try:
        for (src, rel, _kind), e in zip(copies, entries):   # 2. copy
            dst = os.path.join(game, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            done += 1
            e["after"] = sha256(dst)
            if e["after"] != sha256(src):
                raise OSError(f"{rel} did not arrive intact")
    except Exception as err:                                # 3. or put it all back
        log(f"!!! the copy failed at file {done + 1} of {len(copies)} ({err}); rolling back")
        manifest["state"] = "rolled-back"
        save()
        restore(backup_dir, log=log, only=done + 1)
        raise SystemExit(3)
    manifest["state"] = "applied"
    save()
    return backup_dir


def restore(backup_dir, log=print, only=None):
    """Put the install back from a backup set: delete what the run created, restore every pre-image, verify."""
    with open(os.path.join(backup_dir, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    game, bad = manifest["game"], []
    entries = manifest["entries"][:only] if only is not None else manifest["entries"]
    for e in entries:
        dst = os.path.join(game, e["rel"])
        if e["existed"]:
            shutil.copy2(os.path.join(backup_dir, "files", e["rel"]), dst)
            if sha256(dst) != e["before"]:
                bad.append(e["rel"])
        elif os.path.isfile(dst):
            os.remove(dst)
    log(f"restored {len(entries)} file(s) under {game}" + (f"; {len(bad)} did NOT verify: {bad[:5]}" if bad else "; all verified"))
    return not bad


def main(argv):
    ap = argparse.ArgumentParser(description="Move a whole install onto a built Memoria (upstream's full deploy set).")
    ap.add_argument("verb", choices=("plan", "apply", "restore"))
    ap.add_argument("backup_set", nargs="?", help="restore: the backup set's folder")
    ap.add_argument("--game", help="the install to move (required for plan / apply)")
    ap.add_argument("--clone", default=DEFAULT_CLONE, help="the Memoria source clone holding Output/")
    ap.add_argument("--backup-dir", default=BKP, help="where backup sets go")
    ap.add_argument("--allow-missing", action="append", default=[], metavar="TEXT",
                    help="accept a listed source Output lacks whose path contains TEXT (repeatable)")
    ap.add_argument("--i-mean-the-live-install", action="store_true")
    args = ap.parse_args(argv[1:])

    if args.verb == "restore":
        if not args.backup_set or not os.path.isfile(os.path.join(args.backup_set, "manifest.json")):
            print("!!! restore needs a backup set folder (the one `apply` printed)")
            return 2
        return 0 if restore(args.backup_set) else 3
    if not args.game:
        print("!!! --game is required: name the install. Nothing is assumed.")
        return 2
    game, clone = os.path.abspath(args.game), os.path.abspath(args.clone)
    copies, missing = build_plan(clone, game, make_mdb=(args.verb == "apply"))
    new, changed, same = classify(copies, game)
    left = stale(clone, game, copies)
    print(f"deploy set: {len(deploy_set(clone))} entries from {SET_FILE} -> {len(copies)} files")
    print(f"  {len(new)} new, {len(changed)} changed, {len(same)} already identical; "
          f"{len(left)} file(s) in the install's deployed folders that the build does not have (STALE, left alone)")
    for rel in left[:12]:
        print(f"      stale  {rel}")
    for m in missing:
        print(f"      MISSING from Output: {m}" + ("  (allowed)" if any(a and a in m for a in args.allow_missing) else ""))
    problems = refusals(copies, missing, game, args.allow_missing)
    for p in problems:
        print(f"  !! {p}")
    if args.verb == "plan":
        print("plan only: nothing was written." + (" It would be REFUSED as it stands." if problems else ""))
        return 2 if problems else 0
    if problems:
        print("!!! REFUSED. Nothing was written.")
        return 2
    if os.path.normcase(game) == os.path.normcase(os.path.abspath(LIVE_GAME)) and not args.i_mean_the_live_install:
        print("!!! REFUSED: that is the live Steam install. Every session shares it. Pass --i-mean-the-live-install.")
        return 2
    todo = [(s, r, k) for (s, r, k) in copies if r in set(new) | set(changed)]
    backup = os.path.join(args.backup_dir, "install-move-" + time.strftime("%Y%m%d-%H%M%S"))
    apply(todo, game, backup, clone)
    print(f"Done: {len(todo)} file(s) copied and verified. Backup set: {backup}")
    print(f"      put it back with: py tools/deploy_memoria_full.py restore \"{backup}\"")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
