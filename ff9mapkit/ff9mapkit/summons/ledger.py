r"""THE WRITE LEDGER for the summon EDIT lanes -- every write a build performs, plus the revert that
undoes exactly those writes and nothing else.

A summon reskin or rescore writes a whole-container override into a mod folder. That is a destructive
act against shared state (one FF9 install, several mod folders, several concurrent sessions), and the
lane's characteristic failure is SILENCE: ``SFX.Play`` passes ``suppressMissingError = true``, so a
misresolved or half-written override logs nothing at all and the stock effect simply plays. "Nothing
changed" is therefore the symptom of every mistake, which is why this ledger exists and why every rule
below is enforced here rather than trusted to each call site.

THE RULES
---------
1. **A pre-existing file is BACKED UP before it is overwritten**, and the backup path is recorded.
2. **A newly created file records ``None``**, so the revert DELETES it rather than restoring a file
   that never existed.
3. **Every write is READ BACK and compared.** A write that did not land is exactly the silent failure
   this lane cannot afford; :class:`LedgerError` is raised the moment the readback disagrees.
4. **A ``ModFileList.txt`` is APPENDED TO, never CREATED.** ``TryFindAssetInModOnDisc`` TRUSTS such a
   list and never calls ``File.Exists``, so a folder that has one hides every file the list omits --
   and creating one would therefore make every OTHER file in that folder invisible at a stroke.
5. **The emitted revert script is ``--root``-rebasable.** Every destination under the mod root is
   recorded relative to it, so the same plan can undo the same writes in a DIFFERENT folder (a sandbox
   rehearsal, a re-pinned deploy target). A script that can only undo itself in the one absolute
   directory it was born in is a script nobody can safely rehearse.
6. **A revert acts on a file only when it is the file its own deploy wrote.** Each container write
   records the sha256 it wrote, and the revert reads the live file before it restores or deletes.
   Two deploys of one file stack (a camera edit composed over a live reskin), and each has its own
   revert: run out of order, the lower one used to DELETE the upper one's container, and a spent
   one run again copied its backup back in -- an override nobody deployed, with no revert left for
   it. A file that is already what it was before the deploy is reported as reverted; one that is
   neither is left as it stands, named, and the script exits 1. ``--force`` is the old behaviour.
7. **A redeploy keeps the first deploy's backup.** Deploy, adjust, deploy again is the ordinary way to
   tune an edit, and each deploy replaces the one revert script of its lane. So when the file a deploy
   replaces is the very file that script would have undone, :meth:`Ledger.write_revert_script` takes
   the old plan's backup (or its "there was none") and one revert goes back to before the FIRST
   deploy. A revert that ran leaves ``<script>.reverted`` beside the script: a spent plan is history,
   and nothing is carried from it. Any other file in between is somebody else's and is backed up and
   restored as itself.

RELATIONSHIP TO ``summons/deploy.py``
-------------------------------------
``deploy.py`` carries its own ``_Ledger`` (the ``[[summon]]`` transplant lane's, shipped and proven).
This one is a strict SUPERSET of it: same backup/readback/record posture, plus ``mod_root`` tracking,
the ``rel`` per-entry rebase key, ``add_list_line``/``list_rel`` and the ``--root`` revert template.
``deploy.py`` is deliberately NOT changed to import this module -- that lane is deployed and cast-proven
and a promotion is not the moment to re-plumb it. This note is the cross-reference so the duplication is
a KNOWN one with a stated direction (if the two ever converge, this is the superset to converge on), not
a silent fork somebody discovers later.

PROVENANCE: this module writes only caller-supplied bytes to caller-supplied paths. It embeds no game
data and resolves no path of its own -- the local-only / repo / install guards live with the lanes that
choose the destination.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import List, Optional

__all__ = ["LedgerError", "Ledger", "REVERT_TEMPLATE", "SPENT_SUFFIX"]

#: appended to a revert script's name for the note it leaves once it has run (rule 7). The template
#: spells it out too, because the script imports nothing of the kit.
SPENT_SUFFIX = ".reverted"


def _spent_note(script: Path) -> Path:
    return script.with_name(script.name + SPENT_SUFFIX)


def _standing_plan(script: Path) -> Optional[dict]:
    """The plan inside an earlier deploy's revert script, or ``None`` when there is nothing to carry:
    no script, one that has already run, or one this module cannot read. ``None`` only means the new
    deploy backs up what it finds, so a script that cannot be read is never an error."""
    try:
        if _spent_note(script).exists():
            return None
        m = re.search(r"^PLAN = json\.loads\((.*)\)$", script.read_text(encoding="utf-8"), re.M)
        plan = json.loads(ast.literal_eval(m.group(1))) if m else None
    except (OSError, ValueError, SyntaxError):
        return None
    return plan if isinstance(plan, dict) else None


def _file_sha(path) -> Optional[str]:
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def _same_path(a, b) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


class LedgerError(RuntimeError):
    """Raised when a write did not land as written (the readback disagrees) -- the silent-failure guard."""


class Ledger:
    """Accumulates every write of one build and renders the revert that undoes exactly those writes."""

    def __init__(self, backup_dir, mod_root=None):
        self.backup_dir = Path(backup_dir)
        #: the mod folder every recorded destination lives under. Recorded so the emitted revert
        #: script can take ``--root`` and undo the same writes in a DIFFERENT folder instead of being
        #: welded to the one absolute path it was born in. ``None`` is legitimate: a lane whose writes
        #: straddle a mod folder AND a staging-only sibling records absolute paths only, because a
        #: HALF-rebased revert would be worse than an un-rebasable one.
        self.mod_root = Path(mod_root) if mod_root is not None else None
        self.stamp = time.strftime("%Y%m%d-%H%M%S")
        self.files: List[dict] = []
        self.list_line: Optional[str] = None
        self.list_path: Optional[str] = None
        self.list_rel: Optional[str] = None

    def _rel(self, path) -> Optional[str]:
        """``path`` expressed relative to the mod root, or ``None`` when it is not under it.

        ``None`` is the honest answer, not a fallback: a file outside the mod root cannot be rebased by
        ``--root``, so the script keeps its absolute path and says so. An escaping ``../`` is rejected
        HERE rather than at either call site -- a relative path that climbs out of the root would let a
        later ``--root`` resolve into a file the caller never named.
        """
        if self.mod_root is None:
            return None
        try:
            rel = Path(os.path.relpath(Path(path).resolve(),
                                       self.mod_root.resolve())).as_posix()
        except (ValueError, OSError):                            # pragma: no cover - another drive
            return None
        return None if (rel == ".." or rel.startswith("../")) else rel

    def _record(self, dest, backup, sha256: Optional[str] = None) -> None:
        entry = {"dest": str(dest), "backup": str(backup) if backup else None,
                 "rel": self._rel(dest)}
        if sha256:
            #: what this ledger wrote there (rule 6): the revert acts only on that file
            entry["sha256"] = sha256
        self.files.append(entry)

    def write_bytes(self, dest, data: bytes) -> str:
        """Back up (if it exists), write atomically, READ BACK, record. Returns the sha256 written."""
        from .. import fsutil
        dest = Path(dest)
        backup = None
        if dest.exists():
            # never onto an existing backup: the stamp is one second wide and shared by every file
            # this ledger writes (`fsutil.backup_copy`)
            backup = fsutil.backup_copy(dest, self.backup_dir,
                                        "%s.pre-%s" % (dest.name, self.stamp))
        dest.parent.mkdir(parents=True, exist_ok=True)
        fsutil.atomic_write_bytes(dest, data)
        if dest.read_bytes() != data:                            # pragma: no cover
            raise LedgerError("write verification failed at %s -- readback != what we wrote" % dest)
        sha = hashlib.sha256(data).hexdigest()
        self._record(dest, backup, sha)
        return sha

    def add_list_line(self, list_path, line: str) -> bool:
        """Append ``line`` to an EXISTING ``ModFileList.txt``; return whether it was added.

        NEVER creates one (rule 4). Returns ``False`` both when there is no list and when the line is
        already present -- an idempotent no-op, so re-running a build cannot grow the file.
        """
        from .. import fsutil
        lp = Path(list_path)
        if not lp.exists():
            return False
        lines = lp.read_text(encoding="utf-8").splitlines()
        if any(l.strip().lower() == line for l in lines):
            return False
        backup = fsutil.backup_copy(lp, self.backup_dir, "%s.pre-%s" % (lp.name, self.stamp))
        lines.append(line)
        fsutil.atomic_write_text(lp, "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        self.list_line, self.list_path = line, str(lp)
        self.list_rel = self._rel(lp)
        self._record(lp, backup)
        return True

    def revert_plan(self) -> dict:
        return {"files": self.files, "list_line": self.list_line, "list_path": self.list_path,
                "list_rel": self.list_rel,
                "mod_root": str(self.mod_root) if self.mod_root is not None else ""}

    def _carried(self, files: List[dict], script: Path) -> List[dict]:
        """``files`` with the ORIGINAL backup wherever this deploy replaced its own lane's last one
        (rule 7). The backup taken a moment ago is the live file as it was, so its hash says whose
        file that was."""
        prior = _standing_plan(script)
        # A ModFileList line belongs to the plan that added it, and a half-carried plan would remove
        # the file and keep the line: such a plan is left alone whole. (Deploys refuse such a folder.)
        if not prior or prior.get("list_line"):
            return files
        out = []
        for e in files:
            was = next((p for p in prior.get("files") or [] if _same_path(p["dest"], e["dest"])), None)
            if (was and was.get("sha256") and e["backup"] and _file_sha(e["backup"]) == was["sha256"]
                    and (was.get("backup") is None or Path(was["backup"]).is_file())):
                e = dict(e, backup=was.get("backup"))
            out.append(e)
        return out

    def write_revert_script(self, out_dir, name: str,
                            prefix: str = "revert_summon_camera") -> Path:
        """Render :data:`REVERT_TEMPLATE` with this ledger's plan -> ``<out_dir>/<prefix>_<name>.py``.

        The plan is injected as ``repr(json.dumps(plan))`` -- a Python literal wrapping a JSON document
        -- so no path, quote or backslash in a recorded name can break out of the template.

        A script of the same name is an earlier deploy's, and it is replaced: see rule 7.
        """
        from .. import fsutil
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        p = out_dir / ("%s_%s.py" % (prefix, name))
        plan = self.revert_plan()
        plan["files"] = self._carried(plan["files"], p)
        script = REVERT_TEMPLATE.replace("__PLAN__", repr(json.dumps(plan, indent=2)))
        fsutil.atomic_write_text(p, script, encoding="utf-8", newline="\n")
        _spent_note(p).unlink(missing_ok=True)       # the new plan has not run yet
        return p


REVERT_TEMPLATE = '''#!/usr/bin/env python3
"""Auto-generated revert for a summon container override -- stdlib only, no ff9mapkit import.

Restores each backed-up file, deletes each file the build newly created, and drops the ModFileList
line it added.

    py revert_summon_camera_<ef>.py [--root <mod folder>] [--dry-run] [--force]

IT ACTS ON A FILE ONLY WHEN THAT FILE IS THE ONE THIS DEPLOY WROTE (its sha256 is in the plan).
  * the file is what was there before this deploy, or absent when nothing was: ALREADY REVERTED.
    Nothing is written, and that is not a failure -- run this as often as you like.
  * the file is anything else: NOT REVERTED.  A later deploy of the same file was laid over this one
    (revert that one first: its own revert puts this deploy's file back), or the whole stack is
    already gone.  It is left exactly as it stands and this script exits 1.
``--force`` restores or deletes whatever is there, as this script did before it checked.

``--root`` re-targets every path the plan recorded UNDER the mod root it was staged into. The staged
root is the DEFAULT, so the zero-argument invocation is byte-for-byte the original behaviour. It exists
because a script that can only undo itself in the one absolute directory it was born in is un-rehearsable,
and rehearsing a revert in a sandbox before pointing it at a real mod folder is the whole point of
shipping one.

Paths the plan recorded OUTSIDE the mod root -- the backups, which live in the staging WORK dir -- stay
absolute and are never rebased: a backup is staging-side state, not mod-folder state.
"""
import hashlib, json, shutil, sys
from pathlib import Path

PLAN = json.loads(__PLAN__)


REBASABLE = any(e.get("rel") for e in PLAN["files"]) or bool(PLAN.get("list_rel"))


def parse_argv(argv):
    root, explicit, dry, force, rest = PLAN.get("mod_root") or "", False, False, False, []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--root":
            if i + 1 >= len(argv):
                print("FAIL: --root needs a directory"); raise SystemExit(2)
            root, explicit = argv[i + 1], True; i += 2; continue
        if a.startswith("--root="):
            root, explicit = a.split("=", 1)[1], True; i += 1; continue
        if a == "--dry-run":
            dry = True; i += 1; continue
        if a == "--force":
            force = True; i += 1; continue
        if a in ("-h", "--help"):
            print(__doc__); raise SystemExit(0)
        rest.append(a); i += 1
    if rest:
        print(f"FAIL: unexpected argument(s): {' '.join(rest)}"); raise SystemExit(2)
    # A plan built by a ledger that was given no mod root records ONLY absolute paths, so --root has
    # nothing to rebase.  Refuse it loudly rather than accepting a flag that does nothing: silently
    # ignoring --root would let a caller believe they had re-targeted a revert that in fact still
    # points at the original folder -- a partial or wrong-folder revert is worse than no revert.
    if explicit and not REBASABLE:
        print("FAIL: --root has nothing to rebase -- this plan records no mod-root-relative path "
              "(it was staged without a mod root, so every path in it is absolute).")
        raise SystemExit(2)
    if REBASABLE and not root:
        print("FAIL: this plan records mod-root-relative paths but no mod root -- pass "
              "--root <mod folder>")
        raise SystemExit(2)
    return (Path(root) if root else None), dry, force


ROOT, DRY, FORCE = parse_argv(sys.argv[1:])


def sha_of(path):
    """sha256 of a file, or None when there is none."""
    path = Path(path)
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def standing(dest, entry):
    """What the live file is to this deploy: "ours" (the bytes it wrote -- or a plan from before the
    sha was recorded, which cannot tell), "reverted" (already what was there before), or the reason
    it is neither."""
    wrote = entry.get("sha256")
    if not wrote or FORCE:
        return "ours", []
    have, backup = sha_of(dest), entry.get("backup")
    if have == wrote:
        return "ours", []
    before = sha_of(backup) if backup else None
    if have == before:
        return "reverted", ["absent, as it was before this deploy" if have is None
                            else "the file this deploy replaced"]
    if have is None:
        return "foreign", [
            "it is absent, and this deploy wrote sha256 %s... over a file that was there before"
            % wrote[:12],
            "(kept at %s)." % backup,
            "This deploy's file has been taken out and so has the one before it: nothing was put back.",
            "To restore that earlier file anyway: --force"]
    return "foreign", [
        "it is not the file this deploy wrote (it is sha256 %s..., this deploy wrote %s...)."
        % (have[:12], wrote[:12]),
        "Something replaced it afterwards: a later deploy of the same file, laid over this one.",
        "Revert that one first -- its own revert puts this deploy's file back -- then run this again.",
        "To act on the file as it stands anyway: --force"]


def target(entry):
    """Where to restore to: rebased under ROOT when the plan recorded a mod-root-relative path,
    else the absolute path the write actually landed at (which --root cannot honestly rebase)."""
    rel = entry.get("rel")
    return (ROOT / rel) if (rel and ROOT is not None) else Path(entry["dest"])


list_path = (ROOT / PLAN["list_rel"]) if (PLAN.get("list_rel") and ROOT is not None) \\
    else Path(PLAN.get("list_path") or "")
if PLAN.get("list_line") and PLAN.get("list_path") and list_path.exists():
    kept = [ln for ln in list_path.read_text(encoding="utf-8").splitlines()
            if ln.strip().lower() != PLAN["list_line"]]
    if DRY:
        print(f"would drop ModFileList line: {PLAN['list_line']}  ({list_path})")
    else:
        list_path.write_text("\\n".join(kept) + ("\\n" if kept else ""),
                             encoding="utf-8", newline="\\n")
        print(f"dropped ModFileList line: {PLAN['list_line']}")

stop = ROOT.resolve() if (ROOT is not None and ROOT.exists()) else None
left = 0
for entry in PLAN["files"]:
    dest, backup = target(entry), entry.get("backup")
    whose, why = standing(dest, entry)
    if whose == "reverted":
        print(f"already reverted: {dest} ({why[0]})")
        continue
    if whose == "foreign":
        left += 1
        print(f"NOT REVERTED: {dest}")
        for line in why:
            print(f"  {line}")
        continue
    if backup and Path(backup).exists():
        if DRY:
            print(f"would restore {dest} <- {Path(backup).name}")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(backup, dest)
        print(f"restored {dest} <- {Path(backup).name}")
    elif dest.exists():
        if DRY:
            print(f"would delete  {dest}")
            continue
        dest.unlink()
        print(f"deleted  {dest}")
        parent = dest.parent
        while parent.exists() and parent.name and not any(parent.iterdir()):
            if stop is not None and parent.resolve() == stop:
                break                      # never prune the mod folder the caller pointed us at
            parent.rmdir()
            parent = parent.parent
if left:
    print(f"summon override revert INCOMPLETE -- {left} file(s) left as they stand"
          + (" (dry run -- nothing written)." if DRY else "."))
    raise SystemExit(1)
if not DRY and (ROOT is None or ROOT.resolve() == Path(PLAN["mod_root"]).resolve()):
    # this plan is spent: the next deploy must not take its backup for the original
    try:
        Path(__file__ + ".reverted").write_text("this revert has run\\n", encoding="utf-8")
    except OSError:
        pass
print("dry run -- nothing written." if DRY else "summon override revert complete.")
'''


#: the study lanes (and their tests) name this class ``_Ledger``; it was private only while it lived in
#: one study script. The public name is :class:`Ledger`.
_Ledger = Ledger
#: the study name for :data:`REVERT_TEMPLATE`.
_REVERT_TEMPLATE = REVERT_TEMPLATE
