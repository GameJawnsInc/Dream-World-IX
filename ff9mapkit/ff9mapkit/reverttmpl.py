"""The per-id deploy REVERT-script generator (extracted from ``tools/deploy_field.py`` so it is unit-testable).

A field deploy writes a small standalone Python script (``revert_deploy_<id>.py``) that undoes it, and a
subsequent deploy RUNS the prior revert as its prelude -- so this generated script is load-bearing for the
whole dev loop and it executes against the LIVE game install.

Security/robustness contract: every *data* value (paths, ids, names, the mod-folder) is injected as a
``repr()`` literal, NEVER interpolated raw into a string context. Raw interpolation was safe only by accident
-- ``deploy_field`` forces a sandbox name/id and Windows path rules happen to exclude quotes -- but it is a
code-generation-by-string-splicing pattern that becomes arbitrary-code-execution-on-revert the moment a
toml/mod-derived string reaches it. ``repr()`` closes that class outright: an odd character in a path or name
can no longer break, let alone escape, the generated script.

The ``*_revert_code`` arguments are the OPPOSITE: they are trusted Python fragments the caller generated for
the optional channels (start-state CSVs, BattlePatch, TextPatch, ForkDonorPatch) and are spliced in verbatim.
They begin with ``\\n`` + column-0 (unindented) code on purpose, so they dedent out of the ``for L in LANGS``
loop and run ONCE after it -- keep that splice position exactly.

The script acts on the GAME FOLDER the deploy wrote to (``game``), recorded as an absolute path. It used to call
``find_game_path()`` with no argument, so the undo of a ``--game X`` deploy edited the DEFAULT install -- and the
next deploy of that slot ran it. :func:`claim_prior_revert` is the prelude's half of the same rule: a slot's prior
revert runs only when it belongs to the game folder being deployed to.

The script imports the kit of the checkout that deployed it, and FALLS BACK to the kit beside ``backup_dir``
(the main repo's) when that checkout is gone -- a worktree is ephemeral, the deploy it left behind is not.

The dialogue ``.mes`` has TWO undo paths. A language whose live ``field/<block>.mes`` existed before the deploy
was backed up, and the revert restores that backup. A language the deploy wrote FRESH (``mes_fresh``: lang ->
sha256 of the bytes it wrote) has no backup, and the revert DELETES it -- but only while the live file still
holds exactly those bytes, so a later deploy into the same block keeps its own text. Leaving a fresh file in
place is not inert on a REAL FF9 block: FF9TextTool merges every folder's ``field/<block>.mes`` over the base
game per txid, so a leftover goes on overwriting that location's dialogue after the deploy that wrote it is gone.

THE ROOM ITSELF has two as well. The mod folder may have had it before, from a deploy of its whole campaign or journey:
then its script, scene, map settings and clip list come back from their backups, like its registration. And such a
deploy may have come AFTER this one. It replaced the folder, this deploy's work with it, so the script leaves everything
as it is: the backups are older than what is there. The folder's build record (``built_utc``) tells.
"""
from __future__ import annotations

import ast
import hashlib
import os
from pathlib import Path
from typing import NamedTuple


def _same_folder(a, b) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _default_install() -> "Path | None":
    """The install this machine resolves WITHOUT ``$FF9_GAME_PATH`` (the saved ``game_path``, else auto-detect:
    ``config.find_game_path``'s order minus the variable), or ``None``."""
    from . import config as C
    saved = C._read_user_config().get("game_path")
    if saved and Path(saved).is_dir():
        return Path(saved).resolve()
    for c in C._registry_candidates() + C._steam_library_candidates() + C._fallback_candidates():
        if C._is_ff9_root(c):
            return c.resolve()
    return None


class ActsOn(NamedTuple):
    """What a generated revert says it acts on; None for what an older one, or another script, does not say."""
    game: "Path | None"
    mod_folder: "str | None"
    room: "str | None"


def acts_on(script) -> ActsOn:
    """Read from the source of the script, which is never executed."""
    try:
        tree = ast.parse(Path(script).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError):
        tree = ast.Module(body=[], type_ignores=[])
    first = {}                                             # name -> the first argument of the call it is assigned
    for n in tree.body:
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Call) and n.value.args:
            first.setdefault(n.targets[0].id, n.value.args[0])

    def text(node):
        return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None

    game, live, room = text(first.get("_GAME")), first.get("live"), text(first.get("mc"))
    return ActsOn(Path(game) if game is not None else None, text(live.right) if isinstance(live, ast.BinOp) else None,
                  room.removeprefix("EVT_") if room is not None else None)


def revert_game(script) -> "tuple[Path | None, bool]":
    """``(game folder a generated revert belongs to, whether the script records it)``.

    A script from before the recorded path belongs to the DEFAULT install. ``$FF9_GAME_PATH`` does not decide that:
    it may name a test install for this one deploy, which then ran and overwrote the real install's only undo. Where
    nothing but the variable names an install, it is the default (``None`` when no install resolves at all)."""
    recorded = acts_on(script).game
    if recorded is not None:
        return recorded, True
    default = _default_install()
    if default is not None:
        return default, False
    from .config import ConfigError, find_game_path
    try:
        return find_game_path(), False
    except ConfigError:
        return None, False


def _scripts(reverts_dir, fid) -> "tuple[Path, list]":
    """``(the slot's revert, those that wait)``. The second kind belongs to another folder than the slot's last deploy
    and has no ``revert_deploy_*`` name, so nothing that looks up the slot's undo picks it up."""
    root = Path(reverts_dir)
    return root / f"revert_deploy_{int(fid)}.py", sorted(root.glob(f"kept_revert_{int(fid)}_*.py"))


def _kept_name(reverts_dir, fid, game, mod_folder) -> Path:
    where = os.path.normcase(os.path.realpath(game)) + (f"\0{mod_folder.lower()}" if mod_folder else "")
    return Path(reverts_dir) / f"kept_revert_{int(fid)}_{hashlib.sha256(where.encode('utf-8')).hexdigest()[:10]}.py"


def _elsewhere(script, mod_folder, room) -> bool:
    """Whether the revert acts on this very ``room`` in another mod folder, where it stays."""
    theirs = acts_on(script)
    return (theirs.room in room and None not in (theirs.mod_folder, mod_folder)
            and theirs.mod_folder.lower() != str(mod_folder).lower())


def _ours(script, game, mod_folder, room) -> bool:
    theirs = revert_game(script)[0]
    return theirs is not None and _same_folder(theirs, game) and not _elsewhere(script, mod_folder, room)


def find_prior_revert(reverts_dir, fid, game, *, mod_folder=None, room=()) -> "Path | None":
    """What :func:`claim_prior_revert` would hand out, with nothing moved."""
    main, kept = _scripts(reverts_dir, fid)
    if main.exists() and _ours(main, game, mod_folder, room):
        return main
    return next((k for k in kept if acts_on(k).game is not None and _ours(k, game, mod_folder, room)), None)


def claim_prior_revert(reverts_dir, fid, game, *, mod_folder=None, room=()) -> "Path | None":
    """The slot's prior revert, for a deploy into ``game`` to run as its prelude; ``None`` when there is none.

    The reverts dir is shared by every game folder. A revert that acts on another one is moved aside, neither run
    (it would edit an install this deploy was not pointed at) nor overwritten (it is that install's only undo). It
    comes back when a deploy targets its own folder again. A script with no recorded folder does not come back by
    itself: which folder it was written for is unknown.

    ``room`` = the name of a room that is deployed as itself, into ``mod_folder``, and behind it what the room was called
    before. Its last deploy into another mod folder of the same game is moved aside in the same way: that copy is no less
    the room, and the game may go back to it (a journey's folder is taken off the list again). Empty: a test slot, which
    has one copy."""
    main, _kept = _scripts(reverts_dir, fid)
    mine = find_prior_revert(reverts_dir, fid, game, mod_folder=mod_folder, room=room)
    if mine is not None and mine != main or mine is None and main.exists():
        if main.exists():
            theirs, recorded = revert_game(main)
            folder = acts_on(main).mod_folder
            kept = (_kept_name(reverts_dir, fid, theirs, folder) if recorded
                    else Path(reverts_dir) / f"kept_revert_{int(fid)}_unrecorded.py")
            os.replace(main, kept)
            print(f"note: {room[0]} is in the mod folder {folder} too. That copy stays, and its undo is kept as {kept}"
                  if theirs is not None and _same_folder(theirs, game) else
                  f"note: field {int(fid)}'s last deploy here went to another game folder ({theirs or 'not found'}), so "
                  f"its undo was not run. It is kept as {kept}")
        if mine is not None:
            os.replace(mine, main)
            mine = main
    return mine


def undo_in(reverts_dir, fid, mod_root) -> "Path | None":
    """The undo of field ``fid``'s last deploy into the mod folder ``mod_root`` (a directory), also while the slot's own
    belongs to another folder. A script that does not say where it acts counts for the slot."""
    mod_root = Path(mod_root)

    def there(script, unsaid):
        at = acts_on(script)
        return ((unsaid if at.mod_folder is None else at.mod_folder.lower() == mod_root.name.lower())
                and (at.game is None or _same_folder(at.game, mod_root.parent)))

    main, kept = _scripts(reverts_dir, fid)
    if main.is_file() and there(main, True):
        return main
    return next((k for k in kept if there(k, False)), None)


def build_revert_script(*, game, kit, backup_dir, stamp, mod_folder, fid, name, fbg, text_block, repo,
                        mint_ids=(), mint_anim_keys=(), mes_blocks=(), mes_fresh=None, scene_kept=None, built=None,
                        csv_revert_code="", bp_revert_code="", tp_revert_code="", fork_revert_code="") -> str:
    """Return the text of a field deploy's revert script. See the module docstring for the data-vs-code split.

    ``game`` is the resolved game folder the deploy wrote to (required: there is no safe default);
    ``kit`` / ``backup_dir`` / ``repo`` may be str or Path (coerced); ``fid`` / ``text_block`` are ints;
    ``mes_fresh`` maps each language whose ``.mes`` the deploy wrote with NO backup to the sha256 hex of the
    bytes it wrote (the revert deletes those files while they still match);
    ``scene_kept`` = the name in ``backup_dir`` of the scene that the folder had before (:func:`deploybackup.keep_folder`);
    ``built`` = the ``built_utc`` of the folder's build record at the deploy, None without one;
    the ``*_revert_code`` fragments are trusted generated code (spliced verbatim)."""
    game = str(game)
    kit = str(kit)
    backup_dir = str(Path(backup_dir))
    repo = None if repo is None else str(repo)        # None: an installed copy -- no checkout to name in the ledger
    fid = int(fid)
    text_block = int(text_block)
    _mint_ids_repr = repr(sorted(mint_ids))              # this deploy's minted GEO ids (drop their 3DModel lines)
    _mint_anim_keys_repr = repr(sorted(mint_anim_keys))   # this deploy's OWN 3DModelAnimation keys (drop only THESE)
    _mes_blocks_repr = repr(sorted(mes_blocks))            # this deploy's OWN registered text block(s)
    # lang -> sha256 hex of the .mes bytes this deploy wrote where nothing stood before (delete-if-unchanged)
    _mes_fresh_repr = repr({str(k): str(v) for k, v in sorted((mes_fresh or {}).items())})
    fid_str = str(fid)                                    # revert_dictionary_patch takes fid as a STRING
    evt_name = f"EVT_{name}"
    eb_stem = f"EVT_{name}.eb.bytes"
    note = f"revert_deploy_{fid}.py"
    void_msg = (f"nothing to undo: {mod_folder} was deployed as a whole after this deploy of {name}, and the room in it is "
                "that deploy's. Nothing was changed.")
    final_msg = ("reverted: DictionaryPatch (incl. mint 3DModel/3DModelAnimation) + dialogue (freshly written "
                 ".mes removed) + start-state CSVs + BattlePatch + TextPatch + ForkDonorPatch restored; ")
    gone_msg = f"{name} removed."
    back_msg = f"field {fid} is back as {mod_folder} had it before."
    trees_msg = " (staged Models//Animations/ trees and a [music] file's song left inert on disk)"
    return f'''#!/usr/bin/env python3
import contextlib, hashlib, sys, shutil
from pathlib import Path
# THE KIT THIS REVERT IMPORTS is the checkout that deployed it -- and a worktree is ephemeral. Once that one
# is removed a bare pin dies at `import ff9mapkit` before touching anything, and a redeploy of the slot (which
# runs this script as its prelude) is refused over a folder nothing was wrong with. So a pin that is gone
# falls back to the kit beside the backups: they root at the MAIN repo, which outlives every worktree.
_KIT = Path({kit!r})
if not (_KIT / "ff9mapkit").is_dir():
    _KIT = Path({backup_dir!r}).parent / "ff9mapkit"
sys.path.insert(0, str(_KIT))
from ff9mapkit.config import ModLayout, LANGS
from ff9mapkit.fsutil import atomic_write_text, locked_mod_folder, locked_sidecar
from ff9mapkit import dictpatch as _dp
from ff9mapkit import stamp as _stamp
from ff9mapkit import deploylog as _dlog   # NEEDED by the ledger call at the bottom -- a missing import here
#                                            NameErrors every generated revert, and a deploy RUNS the revert
#                                            as its prelude, so that would break deploying outright.
STAMP={stamp!r}; BK=Path({backup_dir!r}); _GAME=Path({game!r}); live=ModLayout(_GAME/{mod_folder!r})
# The folder this deploy wrote to, never one looked up now: gone means nothing to undo, not another install.
if not _GAME.is_dir():
    sys.exit(f"The game folder this deploy wrote to is gone: {{_GAME}}. Nothing was changed.")
# FOLDER LOCK (M8, folder THEN sidecar): <game>/<folder>.ff9lock -- OUTSIDE the folder, so a wholesale
# campaign/journey install (snapshot -> rmtree -> copytree) shares it: without it this revert's rewrites
# could land between that installer's snapshot and rmtree and be silently destroyed. An ExitStack, not a
# `with`, so the *_revert_code fragments keep their column-0 splice; a timeout PROPAGATES -- the traceback
# fails this revert loudly and the deploy prelude's checked exit code turns that into a loud abort.
_folder_lock = contextlib.ExitStack()
_folder_lock.enter_context(locked_mod_folder(live.root))
# A whole deploy since then has replaced the folder, and what this one wrote is gone with the old one: there is nothing to
# undo, and the backups are older than what is there. The room is then in that deploy's record, or not in the folder. (A
# hub's own folder is written over and not replaced: another room that was deployed into it is still this deploy's.)
_now=_stamp.read(live.root) or {{}}
_reg=live.dictionary_patch.read_text(encoding="utf-8-sig").splitlines() if live.dictionary_patch.exists() else []
if _now.get("built_utc")!={built!r} and (any(m.get("id")=={fid} for m in _now.get("members", []))
                               or not any(ln.split()[:2]==["FieldScene", {fid_str!r}] for ln in _reg)):
    print({void_msg!r})
    _folder_lock.close()
    sys.exit(0)
# surgical DictionaryPatch revert: drop THIS id's line + THIS deploy's OWN mint registrations (3DModel <mintId> by
# exact id and 3DModelAnimation <key> by exact key) from the CURRENT live file -- preserving any FOREIGN line another
# tool added into the SAME mod folder since this deploy (deploy_battle's "BattleScene <sceneid>", or a
# `model-anim-new` clip that merely SHARES a minted model's GEO block -- an exact-key drop leaves it be). Then
# restore this id's prior registration from the pre-deploy backup if it had one. A wholesale snapshot-restore (the
# old behavior) re-clobbered co-deployed lines; a GEO-BLOCK drop (the older-still behavior) wiped foreign clip lines
# like key 60001. (The staged Models//Animations/ FBX+clip trees are LEFT on disk -- inert once unregistered.)
_MINT_IDS=set({_mint_ids_repr}); _MINT_ANIM_KEYS=set({_mint_anim_keys_repr}); _MES_BLOCKS=set({_mes_blocks_repr})
_MES_FRESH={_mes_fresh_repr}   # lang -> sha256 of the .mes this deploy wrote where NO file stood (no backup exists)
_dpbak=BK/f"DictionaryPatch.txt.preDEPLOY.{{STAMP}}"
_bak=_dpbak.read_text(encoding="utf-8").splitlines() if _dpbak.exists() else []
# a MISSING live DictionaryPatch is EMPTY, not an error: a campaign deploy wholesale-replaces mod folders,
# and a deploy runs this script as its prelude -- crashing here would hard-block every redeploy of the slot
# (the prelude's exit code is checked) over a folder there is nothing left to revert in. The mkdir runs
# BEFORE the lock: the sidecar lockfile needs the folder to exist too.
live.dictionary_patch.parent.mkdir(parents=True, exist_ok=True)
# LOCKED read->merge->write: hold <DictionaryPatch>.lock across the window (the same fsutil.locked_sidecar
# the deploy scripts hold), or a concurrent deploy into this folder and this revert silently drop each
# other's lines. A lock TIMEOUT propagates: the traceback fails this script loudly, and a deploy running it
# as the prelude checks the exit code -- rewriting unlocked could drop a foreign FieldScene line for which
# NO backup exists.
with locked_sidecar(live.dictionary_patch):
    _dp_before=live.dictionary_patch.read_text(encoding="utf-8").splitlines() if live.dictionary_patch.exists() else []
    _dpkeep,_lost=_dp.revert_dictionary_patch(_dp_before, _bak, fid={fid_str!r}, model_ids=_MINT_IDS, anim_keys=_MINT_ANIM_KEYS, text_blocks=_MES_BLOCKS)
    # ATOMIC: at revert time this file is the ONLY copy of foreign lines added since the deploy -- a truncated
    # write here loses other sessions' registrations with no backup that contains them.
    atomic_write_text(live.dictionary_patch, "\\n".join(_dpkeep)+"\\n", newline="\\n")
for _dl in _lost:   # belt-and-suspenders: a foreign line this revert shouldn't have touched
    print(f"  !! WARNING: revert dropped a DictionaryPatch line it does not own: {{_dl}}")
# The room's own files: what this deploy wrote goes, and what stood there before comes back, with the registration.
def _back(p, label):
    if p.exists(): p.unlink()
    b=BK/f"{{label}}.preDEPLOY.{{STAMP}}"
    if b.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(b, p)
_SCENE={scene_kept!r}
shutil.rmtree(live.fieldmap_dir({fbg!r}), ignore_errors=True)
if _SCENE is not None and (BK/_SCENE).is_dir(): shutil.copytree(BK/_SCENE, live.fieldmap_dir({fbg!r}), dirs_exist_ok=True)
elif _SCENE is not None: print(f"  !! {{BK/_SCENE}} is gone, so the room has no picture: deploy its campaign or journey again")
mc=live.mapconfig_path({evt_name!r})
_back(mc, {evt_name + ".mapconfig"!r})
_back(live.eventanimation_path({evt_name!r}), {evt_name + ".eventanimation"!r})
for L in LANGS:
    _back(live.eb_path(L,{eb_stem!r}), L+{"-" + eb_stem!r})
    mb=BK/f"{{L}}-{text_block}.mes.preDEPLOY.{{STAMP}}"
    lm=live.mes_path(L,{text_block})
    if mb.exists():
        lm.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(mb, lm)
    elif L in _MES_FRESH and lm.exists():
        # written FRESH by this deploy, so there is no backup to restore -- delete it, or it keeps overwriting a
        # real block's dialogue for good. Only while it still holds OUR bytes: a later deploy into the same
        # block (which backed ours up) owns what is there now.
        if hashlib.sha256(lm.read_bytes()).hexdigest()==_MES_FRESH[L]: lm.unlink()
        else: print(f"  kept {{lm}}: it no longer holds this deploy's text (a later deploy rewrote it)"){csv_revert_code}{bp_revert_code}{tp_revert_code}{fork_revert_code}
_folder_lock.close()   # last live-folder write done -- the ledger below lives OUTSIDE the mod folder
_there=next((ln.split() for ln in _dpkeep if ln.split()[:2]==["FieldScene", {fid_str!r}]), None)   # the folder had the room before: it has it again
if _there and not live.eb_path("us",f"EVT_{{_there[4]}}.eb.bytes").exists():      # an older undo took its files out and left the line
    print(f"  !! {{_there[4]}} is registered in {{live.root.name}}, but its script is not there: deploy its campaign or journey again")
# Ledger: this id is now deliberately UNregistered, so `doctor` won't cry "lost registration" over it. Note a
# deploy runs the prior revert as its PRELUDE, so most 'retired' rows are immediately followed by a 'deployed'
# row -- last-event-wins makes that read correctly. This call only helps NEWLY generated reverts; the ~30 older
# scripts on disk emit nothing, which is exactly why deploylog.reconcile() (not this line) is the mechanism.
if not _there: _dlog.record(_GAME, _dlog.RETIRED, {fid}, {mod_folder!r}, checkout={repo!r}, note={note!r})
print({final_msg!r} + ({back_msg!r} if _there else {gone_msg!r}) + {trees_msg!r})
'''
