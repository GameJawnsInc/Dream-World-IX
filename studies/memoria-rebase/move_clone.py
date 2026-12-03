"""Move the SHARED Memoria clone from the old base to the new one, with the whole old state kept first.

    py move_clone.py check   [--kit K] [--clone C]              read-only: is the clone what the move expects?
    py move_clone.py backup  [--kit K] [--clone C] [--backup-dir D]   keep the old working tree whole (prints the set)
    py move_clone.py move    <backup-set> [--kit K] [--clone C] fetch the base, check it out, apply the stack, verify
    py move_clone.py verify  [--kit K] [--clone C]              the clone holds the stack, by tree hash and by bytes
    py move_clone.py restore <backup-set> [--clone C]           put the old base and the old stack back, exactly

The shared clone carries the patch stack as UNCOMMITTED working-tree changes on a detached base commit, and every
session builds from it. The move swaps the base under that working tree:

* ``backup`` keeps three things in ``<main repo>/backups/memoria-clone-oldstack-<ts>/``: ``tracked.patch`` (``git
  diff --binary``), a raw copy of every modified and every untracked stack file under ``files/``, and a manifest
  (HEAD, each file's sha256, the tree the working tree hashes to). The raw copies are the restore; the patch is the
  readable record. No ``git stash``: the stash stack is shared by every worktree.
* ``move`` refuses unless the clone still equals the backup's manifest, then fetches the base from the spike clone
  (local, no network), checks it out detached with ``--force``, removes ONLY the untracked files the manifest
  names (``backups/`` and anything else stays), applies ``<kit>/memoria-patches`` in the replay tool's order with
  plain ``git apply --binary``, and runs ``verify``. Before any of that it PARKS the old base's build output
  (``Output/`` and every project's ``obj/`` and ``bin/``, all git-ignored) in the backup set: the install-move tool
  copies whole folders out of ``Output/``, so a file an old build left there would ride into the game.
* ``verify`` is two independent checks against the spike clone's ``rebased``: the working tree staged in a
  temporary index hashes to ``rebased``'s TREE, and every file the stack changes is BYTE-equal to ``rebased``'s
  Windows checkout. ``References/Memoria.MSBuild.dll`` is taken from HEAD for the hash: the build rewrites it.

Nothing here builds, and nothing here touches a game install.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SPIKE = Path("C:/gd/FFIX/Memoria-spike")
CLONE = Path("C:/gd/FFIX/Memoria")
MAIN = Path("C:/gd/Dream-World-IX")
OLD_BASE = "6b8bb2d505cd9aef8847080edb7b4e7d345ea2fa"
BASE_REF, TIP = "rel-hotfix", "rebased"
BUILD_REWRITES = "References/Memoria.MSBuild.dll"
KEEP_UNTRACKED = ("backups/", "build-logs/")          # never the stack's, never removed
BUSY = ("MSBuild.exe", "VBCSCompiler.exe", "FF9.exe", "FF9_Launcher.exe", "Memoria.Launcher.exe")


def git(*a, cwd, check=True, input=None, env=None):
    r = subprocess.run(["git", *a], cwd=str(cwd), capture_output=True, input=input, env=env, check=False)
    if check and r.returncode != 0:
        raise SystemExit(f"!!! git {' '.join(a)} (in {cwd}): {r.stderr.decode('utf-8', 'replace')[:800]}")
    return r


def out(*a, cwd, **kw):
    return git(*a, cwd=cwd, **kw).stdout.decode("utf-8", "replace").strip()


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def busy():
    """Names of running processes that build from the clone or run the game."""
    r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, check=False)
    names = {line.split('","')[0].strip('"') for line in r.stdout.splitlines() if line}
    return sorted(n for n in BUSY if n in names)


def state(clone):
    """(modified tracked files, deleted tracked files, untracked stack files) of the clone's working tree."""
    mod, gone = [], []
    for line in out("diff", "--no-renames", "--name-status", "HEAD", cwd=clone).splitlines():
        st, f = line.split(None, 1)
        (gone if st == "D" else mod).append(f)
    untracked = [f for f in out("ls-files", "--others", "--exclude-standard", cwd=clone).splitlines()
                 if not f.startswith(KEEP_UNTRACKED)]
    return sorted(mod), sorted(gone), sorted(untracked)


def build_state(clone):
    """The git-ignored build output in the clone: ``Output`` and each project's ``obj`` / ``bin`` folder."""
    dirs = out("ls-files", "--others", "--ignored", "--exclude-standard", "--directory", cwd=clone).splitlines()
    return sorted(d.rstrip("/") for d in dirs if d == "Output/" or d.endswith(("/obj/", "/bin/")))


def park(clone, dirs, dest):
    """Move each of ``dirs`` out of the clone into ``dest`` (same volume: a rename), keeping its relative path."""
    for d in dirs:
        dst = dest / d
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(clone / d), str(dst))


def work_tree(clone, *, build_file_from_head=False):
    """The tree the clone's working tree hashes to (tracked changes + untracked, less KEEP_UNTRACKED)."""
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git("read-tree", "HEAD", cwd=clone, env=env)
        # a folder the base's own .gitignore already ignores must NOT be named: git refuses an ignored pathspec
        # (the new base ignores backups/, the old one does not)
        keep = [k.rstrip("/") for k in KEEP_UNTRACKED
                if git("check-ignore", "-q", k.rstrip("/"), cwd=clone, check=False).returncode != 0]
        git("add", "-A", "--", ".", *[f":(exclude){k}" for k in keep], cwd=clone, env=env)
        if build_file_from_head:
            git("reset", "-q", "HEAD", "--", BUILD_REWRITES, cwd=clone, env=env)
        return out("write-tree", cwd=clone, env=env)


def load_replay(kit):
    sys.path.insert(0, str(kit / "tools"))
    import memoria_stack_replay as R
    assert Path(R.__file__).resolve().is_relative_to(kit.resolve()), R.__file__
    return R


def new_base(kit):
    R = load_replay(kit)
    short = R.base_commit()
    full = out("rev-parse", f"{BASE_REF}^{{commit}}", cwd=SPIKE)
    if not full.startswith(short):
        raise SystemExit(f"!!! {kit}/memoria-patches/BASE_COMMIT is {short}, the spike clone's {BASE_REF} is "
                         f"{full[:12]}: this kit tree does not carry the stack for that base")
    return R, full


def cmd_check(a):
    head = out("rev-parse", "HEAD", cwd=a.clone)
    mod, gone, untracked = state(a.clone)
    print(f"clone {a.clone}: HEAD {head[:12]}, {len(mod)} modified, {len(gone)} deleted, {len(untracked)} untracked "
          f"stack files, autocrlf={out('config', 'core.autocrlf', cwd=a.clone, check=False)!r}")
    print(f"busy processes: {busy() or 'none'}")
    R, full = new_base(a.kit)
    order = [n for n in R.stack() if n not in R.DEAD]
    print(f"kit {a.kit}: base {full[:12]}, {len(order)} live patches; spike {TIP} tree "
          f"{out('rev-parse', TIP + '^{tree}', cwd=SPIKE)[:12]}")
    return 0


def cmd_backup(a):
    head = out("rev-parse", "HEAD", cwd=a.clone)
    if busy():
        raise SystemExit(f"!!! refusing while {busy()} run")
    mod, gone, untracked = state(a.clone)
    dest = a.backup_dir / f"memoria-clone-oldstack-{time.strftime('%Y%m%d-%H%M%S')}"
    (dest / "files").mkdir(parents=True)
    (dest / "tracked.patch").write_bytes(git("diff", "--binary", "HEAD", cwd=a.clone).stdout)
    files = {}
    for f in mod + untracked:
        src, dst = a.clone / f, dest / "files" / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        files[f] = sha256(src)
        if sha256(dst) != files[f]:
            raise SystemExit(f"!!! the copy of {f} does not match its source")
    manifest = {"clone": str(a.clone), "head": head, "tree": work_tree(a.clone), "modified": mod, "deleted": gone,
                "untracked": untracked, "sha256": files, "autocrlf": out("config", "core.autocrlf", cwd=a.clone, check=False)}
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    # the patch must say the same thing as the copies: applied to HEAD's index it gives the tracked half of the tree
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git("read-tree", "HEAD", cwd=a.clone, env=env)
        git("apply", "--cached", "--binary", "--whitespace=nowarn", str(dest / "tracked.patch"), cwd=a.clone, env=env)
        from_patch = out("write-tree", cwd=a.clone, env=env)
        git("read-tree", "HEAD", cwd=a.clone, env=env)
        git("add", "-u", cwd=a.clone, env=env)
        from_tree = out("write-tree", cwd=a.clone, env=env)
    ok = from_patch == from_tree
    print(f"backup set {dest}")
    print(f"  HEAD {head[:12]}; {len(mod)} modified + {len(untracked)} untracked copied and sha-checked; "
          f"{len(gone)} deleted; working tree hashes to {manifest['tree'][:12]}")
    print(f"  tracked.patch applied to HEAD gives tree {from_patch[:12]}; the working tree's tracked half is "
          f"{from_tree[:12]}: {'SAME' if ok else 'MISMATCH'}")
    return 0 if ok else 2


def same_as_manifest(clone, man):
    if out("rev-parse", "HEAD", cwd=clone) != man["head"]:
        return "HEAD moved since the backup"
    mod, gone, untracked = state(clone)
    if (mod, gone, untracked) != (man["modified"], man["deleted"], man["untracked"]):
        return "the set of changed files differs from the backup"
    bad = [f for f in mod + untracked if sha256(clone / f) != man["sha256"][f]]
    return f"{len(bad)} files changed since the backup: {bad[:5]}" if bad else None


def cmd_move(a):
    man = json.loads((a.backup_set / "manifest.json").read_text(encoding="utf-8"))
    why = same_as_manifest(a.clone, man)
    if why:
        raise SystemExit(f"!!! refusing: {why}. Another session edited the engine; take a new backup and look first")
    if busy():
        raise SystemExit(f"!!! refusing while {busy()} run")
    R, full = new_base(a.kit)
    order = [n for n in R.stack() if n not in R.DEAD]
    parked = build_state(a.clone)
    (a.backup_set / "build-state.json").write_text(json.dumps(parked), encoding="utf-8")
    park(a.clone, parked, a.backup_set / "build-state")
    print(f"old build output parked in the backup set: {parked or 'none'}")
    git("fetch", "--no-tags", str(SPIKE), BASE_REF, cwd=a.clone)
    got = out("rev-parse", "FETCH_HEAD^{commit}", cwd=a.clone)
    if got != full:
        raise SystemExit(f"!!! fetched {got[:12]}, wanted {full[:12]}")
    git("checkout", "--force", "--detach", full, cwd=a.clone)
    removed = 0
    for f in man["untracked"]:                                  # only what the backup holds, only if still untracked
        if out("ls-files", "--others", "--exclude-standard", "--", f, cwd=a.clone):
            (a.clone / f).unlink()
            removed += 1
    for f in sorted(man["untracked"], reverse=True):            # the folders they leave empty
        d = (a.clone / f).parent
        while d != a.clone and d.is_dir() and not any(d.iterdir()):
            d.rmdir()
            d = d.parent
    stray = [f for f in out("ls-files", "--others", "--exclude-standard", cwd=a.clone).splitlines()
             if not f.startswith(KEEP_UNTRACKED)]
    dirty = out("status", "--porcelain", "--untracked-files=no", cwd=a.clone)
    if stray or dirty:
        raise SystemExit(f"!!! the base is not clean before the stack goes on: untracked {stray[:8]} / {dirty[:400]}")
    print(f"clone at {full[:12]} (detached), clean; {removed} old untracked stack files removed")
    for i, n in enumerate(order, 1):
        r = git("apply", "--binary", "--whitespace=nowarn", "-p1", "-", cwd=a.clone, check=False,
                input=(R.PATCHES / n).read_bytes())
        if r.returncode != 0:
            raise SystemExit(f"!!! patch {i} of {len(order)} did not apply: {n}\n{r.stderr.decode('utf-8', 'replace')[:800]}\n"
                             f"    the way back: py move_clone.py restore {a.backup_set}")
    print(f"{len(order)} of {len(order)} patches applied in the replay tool's order")
    return cmd_verify(a)


def cmd_verify(a):
    want = out("rev-parse", f"{TIP}^{{tree}}", cwd=SPIKE)
    head = out("rev-parse", "HEAD", cwd=a.clone)
    base = out("rev-parse", f"{BASE_REF}^{{commit}}", cwd=SPIKE)
    have = work_tree(a.clone, build_file_from_head=True)
    files = out("diff", "--no-renames", "--name-only", BASE_REF, TIP, cwd=SPIKE).split()
    diff = []
    for f in files:
        r = git("-c", "core.autocrlf=true", "cat-file", "--filters", f"--path={f}", f"{TIP}:{f}", cwd=SPIKE, check=False)
        p = a.clone / f
        if (p.read_bytes() if p.is_file() else None) != (r.stdout if r.returncode == 0 else None):
            diff.append(f)
    a_ok, b_ok, h_ok = have == want, not diff, head == base
    print(f"HEAD {head[:12]}: {'the new base' if h_ok else 'NOT the new base ' + base[:12]}")
    print(f"A  the working tree hashes to {have[:12]}; {TIP} is {want[:12]}: {'EXACT' if a_ok else 'MISMATCH'}")
    print(f"B  {len(files) - len(diff)} of {len(files)} stack files BYTE-equal to {TIP}'s Windows checkout: "
          f"{'OK' if b_ok else 'MISMATCH'}")
    for f in diff[:10]:
        print(f"     DIFF {f}")
    return 0 if a_ok and b_ok and h_ok else 2


def cmd_restore(a):
    man = json.loads((a.backup_set / "manifest.json").read_text(encoding="utf-8"))
    if busy():
        raise SystemExit(f"!!! refusing while {busy()} run")
    git("checkout", "--force", "--detach", man["head"], cwd=a.clone)
    for f in out("ls-files", "--others", "--exclude-standard", cwd=a.clone).splitlines():
        if not f.startswith(KEEP_UNTRACKED):
            (a.clone / f).unlink()
    for f in man["modified"] + man["untracked"]:
        dst = a.clone / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(a.backup_set / "files" / f, dst)
    for f in man["deleted"]:
        (a.clone / f).unlink(missing_ok=True)
    state_file = a.backup_set / "build-state.json"
    if state_file.is_file():                                    # the old build output back; the newer one kept aside
        park(a.clone, build_state(a.clone), a.backup_set / f"build-state-replaced-{time.strftime('%Y%m%d-%H%M%S')}")
        parked = json.loads(state_file.read_text(encoding="utf-8"))
        for d in parked:
            (a.clone / d).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(a.backup_set / "build-state" / d), str(a.clone / d))
        state_file.unlink()
        print(f"old build output put back: {parked or 'none'}")
    why = same_as_manifest(a.clone, man)
    tree = work_tree(a.clone)
    ok = why is None and tree == man["tree"]
    print(f"clone back at {man['head'][:12]}; working tree hashes to {tree[:12]} (backup: {man['tree'][:12]}): "
          f"{'EXACT' if ok else 'MISMATCH ' + str(why)}")
    return 0 if ok else 2


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("verb", choices=("check", "backup", "move", "verify", "restore"))
    ap.add_argument("backup_set", nargs="?", type=Path)
    ap.add_argument("--kit", type=Path, default=MAIN, help="the kit tree whose memoria-patches/ is the stack")
    ap.add_argument("--clone", type=Path, default=CLONE)
    ap.add_argument("--backup-dir", type=Path, default=MAIN / "backups", help="backup: where the set goes")
    a = ap.parse_args()
    if a.verb in ("move", "restore") and not (a.backup_set and (a.backup_set / "manifest.json").is_file()):
        ap.error(f"{a.verb} needs the backup set's folder")
    return {"check": cmd_check, "backup": cmd_backup, "move": cmd_move, "verify": cmd_verify,
            "restore": cmd_restore}[a.verb](a)


if __name__ == "__main__":
    sys.exit(main())
